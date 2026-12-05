# Phân biệt tra cứu đồng bộ với nạp dữ liệu bất đồng bộ

> **Chương:** Tra cứu và nạp  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Chọn cách tra cứu cache và nạp dữ liệu để giảm độ trễ, giảm tải nguồn, kiểm soát tính đúng đắn, độ mới và tài nguyên vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tra cứu đồng bộ** (synchronous lookup) với **nạp dữ liệu bất đồng bộ** (asynchronous loading), và nhận ra chúng là hai quyết định có liên quan nhưng không hoàn toàn đối lập.
2. Theo dõi hành vi của một request tại các trạng thái **cache hit, cache miss, đang nạp, nạp thành công, nạp lỗi**.
3. Chọn giữa việc **chờ dữ liệu mới**, **trả dữ liệu cũ có kiểm soát** và **nạp trước** tùy theo hợp đồng độ mới của nghiệp vụ.
4. Sử dụng `LoadingCache` và `AsyncLoadingCache` trong Caffeine ở mức nguyên lý, đồng thời hiểu các giới hạn khi tích hợp Redis và Spring Cache.
5. Thiết kế giới hạn đồng thời, timeout, chống cache stampede, invalidation và phép đo hiệu quả cho luồng nạp bất đồng bộ.

## 1. Hai thuật ngữ mô tả hai phần khác nhau của luồng dữ liệu

**Tra cứu cache (lookup)** là hành động tìm xem có giá trị tương ứng với một cache key hay không. **Nạp dữ liệu (load)** là hành động lấy hoặc tạo giá trị từ nguồn có thẩm quyền khi dữ liệu chưa có hoặc không còn dùng được.

- **Tra cứu đồng bộ:** lời gọi tra cứu trả kết quả/không có kết quả trực tiếp cho luồng gọi; nếu API kết hợp tra cứu và load đồng bộ, luồng gọi sẽ đợi load xong khi miss.
- **Nạp bất đồng bộ:** công việc lấy/tính dữ liệu có thể diễn ra ngoài luồng gọi và được biểu diễn bằng `CompletableFuture`, `CompletionStage`, `Mono` hoặc một cơ chế tương đương; kết quả chưa nhất thiết có ngay.

Điều thường gây nhầm lẫn là *lookup* và *load* không đồng nghĩa. Ví dụ, bạn có thể tra cứu cache trong bộ nhớ **rất nhanh và đồng bộ**, sau đó khởi tạo một task **bất đồng bộ** để nạp dữ liệu nếu miss. Ngược lại, một API đọc Redis qua client bất đồng bộ không mặc nhiên có cơ chế nạp dữ liệu từ database khi miss.

### Hai trục thiết kế nên xét riêng

| Trục | Khả năng 1 | Khả năng 2 | Ý nghĩa |
| --- | --- | --- | --- |
| API tra cứu | Trả kết quả trực tiếp | Trả `Future`/reactive type | Cách caller nhận giá trị hoặc kết quả sẽ đến sau |
| Cách nạp khi miss | Chạy trên luồng gọi | Chạy trên executor/luồng khác hoặc I/O bất đồng bộ | Nơi thực hiện công việc lấy/tính dữ liệu |
| Cách phản hồi request | Chờ kết quả mới | Trả stale/placeholder hoặc kết quả có sẵn | Quyết định về tính đúng đắn và UX |
| Vị trí cache | Trong cùng JVM | Qua mạng như Redis | Chi phí lookup và khả năng chia sẻ giữa instance |

Một method trả `CompletableFuture<T>` chưa đủ để khẳng định toàn bộ I/O bên dưới là non-blocking: nếu method chạy JDBC đồng bộ trong thread pool riêng, thao tác vẫn **blocking**, chỉ là không chặn trực tiếp thread gọi ban đầu.

## 2. Cache hit và cache miss quyết định luồng thực thi

Giả sử API `GET /catalog/categories?tenant=t-42&locale=vi-VN` cần danh mục từ database. Có ba tình huống:

1. **Hit:** cache chứa giá trị hợp lệ. Ứng dụng đọc và trả về theo key, không cần đọc nguồn.
2. **Miss:** cache chưa có giá trị. Ứng dụng phải đọc nguồn hoặc quyết định chưa thể trả kết quả.
3. **Đang nạp:** một request trước đã bắt đầu tải cùng key nhưng chưa hoàn tất. Ứng dụng có thể dùng chung công việc đang chạy hoặc khởi tạo thêm công việc trùng lặp nếu không có cơ chế phối hợp.

Hai kiểu luồng cơ bản:

```mermaid
flowchart TD
    A["Request theo key"] --> B{"Cache hit?"}
    B -- "Có" --> C["Trả giá trị hợp lệ"]
    B -- "Không" --> D{"Chính sách trên miss?"}
    D -- "Nạp đồng bộ" --> E["Caller thực hiện/chờ load"]
    E --> F["Lưu cache, trả kết quả"]
    D -- "Nạp bất đồng bộ" --> G["Khởi tạo/dùng chung Future"]
    G --> H{"Caller cần dữ liệu mới ngay?"}
    H -- "Có" --> I["Await Future theo timeout"]
    I --> F
    H -- "Không, được phép stale" --> J["Trả stale/fallback theo hợp đồng"]
    G --> K["Load hoàn tất và cập nhật cache"]
```

**Quan trọng:** nếu caller vẫn `await` dữ liệu trên miss, asynchronous loading có thể cải thiện khả năng sử dụng thread nhưng **không làm biến mất thời gian DB/API** mà người dùng phải chờ. Chỉ khi phục vụ giá trị cũ/placeholder, chia giai đoạn phản hồi hoặc nạp sớm, thời gian nhận phản hồi mới có thể giảm; lúc đó cần làm rõ chất lượng và độ mới của dữ liệu trả về.

## 3. Tra cứu và nạp đồng bộ hoạt động thế nào?

Với mô hình **cache-aside đồng bộ**:

```text
Request thread
  |
  +-- cache.get(key)
        |
        +-- HIT  -> trả giá trị
        |
        +-- MISS -> gọi database/API hoặc tính toán
                    -> cache.put(key, value)
                    -> trả giá trị
```

Nếu nguồn phản hồi 180 ms, request thread có thể phải đợi phần lớn khoảng thời gian này. Khi cache hit, chi phí có thể rất nhỏ với cache cục bộ; khi miss, độ trễ thường gần với thời gian nguồn cộng chi phí lookup/ghi cache.

### Khi cách đồng bộ phù hợp

- Công việc nạp nhanh và ổn định, hiếm khi miss hoặc số request đồng thời thấp.
- API phải trả giá trị mới và chấp nhận chờ.
- Hệ thống có đủ tài nguyên thread/connection; cách xử lý tuần tự dễ hiểu, dễ kiểm tra lỗi.
- Luồng nghiệp vụ có yêu cầu mạnh về tính đúng đắn, cần đọc nguồn có thẩm quyền thay vì trả stale.

### Rủi ro cần hiểu

- Khi cache lạnh hoặc nhiều key hết hạn cùng lúc, nhiều request có thể cùng bị giữ tại nguồn.
- Nếu số lượng thread request hoặc connection pool hữu hạn, thời gian chờ có thể làm tăng hàng đợi và timeout.
- Một implementation `get-if-missing -> load -> put` tự viết có thể khiến nhiều request miss cùng key và cùng gọi nguồn; đây là một dạng **cache stampede**. Cần cơ chế phối hợp nạp (single-flight) nếu key nóng và load tốn kém.

Đồng bộ không đồng nghĩa với “kém hiệu quả”: với cache hit cao, thao tác đơn giản và tải nằm trong khả năng phục vụ, đây có thể là lựa chọn dễ vận hành nhất.

## 4. Nạp bất đồng bộ hoạt động thế nào?

Một API nạp bất đồng bộ thường trả về một đối tượng đại diện cho kết quả tương lai:

```text
Request thread
  |
  +-- asyncCache.get(key)
        |
        +-- HIT: Future đã hoàn tất hoặc có thể hoàn tất ngay
        |
        +-- MISS: tạo/tìm Future đang nạp
                       |
                       +-- executor / async DB client / async HTTP client
                       +-- hoàn tất thành công hoặc thất bại
```

Caller có thể đăng ký callback/tiếp tục xử lý thay vì giữ chặt request thread trong lúc chờ:

```java
CompletableFuture<ProductDto> pending = asyncCache.get(key);

return pending.thenApply(product ->
    new ProductResponse(product.id(), product.name())
);
```

Đoạn code chỉ minh họa: `asyncCache` và các kiểu DTO do ứng dụng cung cấp. Nếu caller ngay sau đó gọi `pending.join()` hoặc `pending.get()` trên request thread, luồng gọi vẫn bị chặn. Khi dùng web framework hỗ trợ completion bất đồng bộ, có thể trả `CompletableFuture` ra ranh giới controller để framework quản lý phản hồi khi hoàn tất.

### Lợi ích thực sự

- Giảm thời gian **giữ thread gọi** trong lúc chờ I/O nếu toàn bộ đường xử lý không chặn ở bước tiếp theo.
- Hỗ trợ ghép nhiều công việc độc lập khi dữ liệu đều cần cho một response.
- Tạo cơ hội phối hợp nhiều caller cùng một key qua một Future đang nạp (nếu cache/provider bảo đảm hành vi này).
- Phù hợp với refresh/prefetch và các luồng cho phép trả stale có giới hạn.

### Chi phí thực sự

- Quản lý Future, exception, timeout, cancellation và propagation của context.
- Cần thread pool, queue hoặc async client có giới hạn phù hợp; bắn task không giới hạn có thể làm DB quá tải.
- Dễ tạo lỗi cập nhật thứ tự: giá trị load từ snapshot cũ có thể hoàn tất sau một lần invalidation.
- Cần biết ai sẽ dùng kết quả và phải trả gì khi load thất bại.

Bất đồng bộ là mô hình **tổ chức công việc**, không bảo đảm dữ liệu mới, không tự tăng hit rate và cũng không tự giảm tải nguồn khi mọi key đều miss.

## 5. Bảng so sánh theo tiêu chí vận hành

| Tiêu chí | Tra cứu/nạp đồng bộ | Nạp bất đồng bộ |
| --- | --- | --- |
| Giá trị khi hit | Thường trả trực tiếp | Có thể nhận Future đã hoàn tất; cách giao tiếp tùy API |
| Khi miss | Caller đợi công việc nạp | Nhận Future/task; có thể đợi, compose hoặc trả stale |
| Request thread | Có thể bị giữ đến khi load xong | Có thể được trả lại cho framework nếu pipeline được thiết kế không chặn |
| Độ trễ miss tới dữ liệu mới | Phụ thuộc chi phí nguồn | Vẫn phụ thuộc chi phí nguồn; còn overhead lập lịch |
| Xử lý lỗi | Throw hoặc trả lỗi trực tiếp | Future thất bại; phải xử lý tại biên bất đồng bộ |
| Đồng thời nhiều miss | Cần tránh tải nguồn trùng lặp | Có thể chia sẻ in-flight Future; cần xác minh phạm vi chia sẻ |
| Dễ quan sát/debug | Luồng gọi thẳng, stack trace dễ theo dõi | Cần trace xuyên task, đo queue time và lỗi khi hoàn tất |
| Rủi ro riêng | Giữ nhiều thread và connection khi nguồn chậm | Queue backlog, thiếu giới hạn đồng thời, callback lỗi, load chạy quá hạn |
| Khi phù hợp | Load nhanh, tải vừa, yêu cầu trả ngay dữ liệu mới | I/O chậm, nhiều request đồng thời, ghép nhiều công việc hoặc refresh/prefetch |

Các con số hiệu năng chỉ có ý nghĩa khi đo với workload và nguồn dữ liệu tương đương. Việc một request chờ qua Future không làm một truy vấn vốn mất 200 ms trở thành 2 ms.

## 6. Ví dụ thực hành với Caffeine LoadingCache

Trong Caffeine, `LoadingCache<K,V>` cho phép gắn loader vào thao tác lấy giá trị. Ví dụ Java minh họa:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public class CategoryService {
    private final CategoryRepository repository;
    private final LoadingCache<CategoryKey, CategoryDto> categories;

    public CategoryService(CategoryRepository repository) {
        this.repository = repository;
        this.categories = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build(key -> repository.loadCategory(key));
    }

    public CategoryDto get(CategoryKey key) {
        return categories.get(key);
    }
}
```

`CategoryRepository`, `CategoryKey` và `CategoryDto` là các kiểu giả định của ứng dụng; ví dụ không phải toàn bộ ứng dụng có thể biên dịch độc lập.

Diễn biến:

1. `categories.get(key)` được gọi.
2. Nếu đã có giá trị hợp lệ, trả kết quả đã lưu.
3. Nếu chưa có, loader gọi repository để nạp.
4. Khi hoàn tất, giá trị được lưu và trả về nếu hợp lệ theo quy tắc của cache.

Caffeine hỗ trợ cơ chế tải kết hợp với cache để phối hợp một số lời gọi cùng key tại một instance; **không** suy ra có single-flight giữa nhiều JVM. Một loader thất bại phải được xử lý ở ranh giới service và không được âm thầm biến lỗi nguồn thành một giá trị hợp lệ.

Nếu dữ liệu cập nhật trước khi TTL hết, còn cần invalidation chính xác. TTL 10 phút trong ví dụ là giá trị minh họa, **không phải TTL đề xuất cho mọi danh mục**.

## 7. Ví dụ thực hành với Caffeine AsyncLoadingCache

`AsyncLoadingCache<K,V>` phục vụ mô hình trả về `CompletableFuture<V>`; ứng dụng có thể đợi theo cách bất đồng bộ.

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class AsyncCategoryService {
    private final AsyncLoadingCache<CategoryKey, CategoryDto> categories;

    public AsyncCategoryService(
        CategoryRepository repository,
        Executor boundedIoExecutor
    ) {
        this.categories = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .executor(boundedIoExecutor)
            .recordStats()
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadCategory(key), executor
                )
            );
    }

    public CompletableFuture<CategoryDto> get(CategoryKey key) {
        return categories.get(key);
    }
}
```

**Phân tích đúng tính chất ví dụ:**

- `repository.loadCategory(key)` ở đây giả định là một lời gọi đồng bộ. `supplyAsync` chuyển thao tác blocking sang thread của `boundedIoExecutor`; nó **không biến JDBC thành I/O non-blocking**.
- Executor cần được cấu hình với số worker/queue hữu hạn, chính sách quá tải có chủ ý và phù hợp connection pool DB; không tạo thread mới cho mỗi request.
- Lời gọi `get()` trả Future nhanh ở nhiều trường hợp, nhưng thời gian để có **giá trị mới** vẫn phải đợi repository nếu miss.
- Nếu Future được trả lên controller/framework thích hợp, request thread không cần chặn trong lúc chờ. Nếu gọi `join()` ngay, lợi ích giải phóng thread gần như bị mất.
- Việc chia sẻ một Future đang nạp theo key phụ thuộc API/provider và phạm vi cache; trong ví dụ, nó chỉ áp dụng trong một instance.
- Cần xử lý kết quả không tồn tại theo hợp đồng rõ ràng, thay vì mặc định cache `null` hay giữ lỗi làm kết quả vĩnh viễn.

Ví dụ cách tiếp tục xử lý mà không chặn:

```java
public CompletableFuture<CategoryView> getView(CategoryKey key) {
    return categories.get(key)
        .thenApply(category -> new CategoryView(
            category.id(),
            category.displayName()
        ));
}
```

Chạy tiếp một tác vụ CPU nặng trong `thenApply` có thể chiếm luồng hoàn tất Future; nếu cần tách tài nguyên xử lý, hãy chọn executor và cách compose phù hợp.

## 8. Khi nào caller vẫn phải đợi?

Có ít nhất ba hợp đồng API hợp lệ cho cache miss, nhưng phải lựa chọn dựa vào nghiệp vụ:

| Cách phản hồi miss | Caller nhận gì? | Phù hợp với | Điều phải kiểm soát |
| --- | --- | --- | --- |
| **Wait for fresh** | Đợi load thành công hoặc lỗi/timeout | Giá, quyền truy cập, dữ liệu bắt buộc chính xác | Độ trễ, timeout, tải nguồn, single-flight |
| **Stale while revalidate** | Giá trị cũ trong giới hạn đã cho; load mới chạy sau | Danh mục, gợi ý, nội dung hiển thị cho phép cũ | Tuổi dữ liệu, lỗi refresh, không trả stale quá hạn |
| **Prefetch/warm-up** | Có cơ hội hit trước khi request đến | Hot key đã biết, tải dự báo được | Chi phí nạp trước, bản dữ liệu mới, giới hạn đồng thời |

### 8.1. Chờ dữ liệu mới (wait for fresh)

Dù dùng Future, endpoint chỉ trả khi load xong:

```text
request -> cache miss -> start async load -> await -> response
```

Có thể cải thiện throughput của web layer nhờ giải phóng thread lúc chờ, nhưng p95 latency của request miss vẫn chứa độ trễ nguồn. Chọn cách này khi stale không được chấp nhận.

### 8.2. Trả stale và refresh có kiểm soát

Nếu nghiệp vụ cho phép dữ liệu cũ trong tối đa 60 giây, ứng dụng có thể trả entry cũ và đồng thời refresh. Tuy nhiên cần phân biệt **expire** và **refresh**:

- Entry hết hạn có thể không còn giá trị để trả. Một cache miss lạnh thường không có stale sẵn.
- Cơ chế refresh có thể trả giá trị cũ khi refresh chạy, theo chính sách/provider; phải biết giá trị cũ tối đa được tồn tại bao lâu.
- Nếu nguồn lỗi, giữ stale mãi mãi không đáp ứng freshness contract.

Với Caffeine, `refreshAfterWrite` có thể phục vụ kiểu làm mới sau khoảng thời gian đã cấu hình khi entry được truy cập; cơ chế này không tự đảm bảo rằng entry được làm mới chính xác ở thời điểm đó nếu không có truy cập, cũng không thay thế một giới hạn tuổi dữ liệu cũ nghiêm ngặt. Khi kết hợp expiry và refresh, phải xác minh hành vi provider thực tế.

### 8.3. Nạp trước (prefetch)

Hệ thống có thể nạp cache cho các tenant/locale có nhiều lượt đọc sau khi triển khai hoặc khi sự kiện cập nhật phát sinh. Cần biết danh sách key hợp lý và giới hạn tốc độ nạp để prefetch không biến thành một đợt truy vấn DB tốn kém.

**Điểm cần nhớ:** nạp bất đồng bộ chỉ là **cơ chế thực thi**. Quyết định trả fresh, stale, placeholder hay lỗi là **hợp đồng nghiệp vụ**.

## 9. Timeout, lỗi và cancellation

Khi nạp đồng bộ, lỗi thường được ném ra theo call stack. Khi nạp bất đồng bộ, lỗi có thể xuất hiện lúc Future hoàn tất, thậm chí sau khi HTTP request đã timeout.

Nên định nghĩa rõ:

1. **Thời hạn của request:** caller sẽ đợi tối đa bao lâu để có kết quả?
2. **Thời hạn của công việc nạp:** DB/API nguồn có timeout riêng không?
3. **Xử lý khi quá hạn:** trả lỗi, fallback có giới hạn, hoặc tiếp tục nạp cho những caller khác?
4. **Lỗi nào có thể retry:** phân biệt timeout tạm thời với lỗi nghiệp vụ như “không tìm thấy” hoặc “không có quyền”.
5. **Điều gì xảy ra sau cancellation:** việc caller hủy Future không nhất thiết dừng truy vấn DB đang chạy hay những request đang dùng chung Future.

Ví dụ xử lý ở tầng service:

```java
public CompletableFuture<CategoryDto> getChecked(CategoryKey key) {
    return categories.get(key)
        .thenApply(category -> {
            if (category == null) {
                throw new IllegalStateException("Category unavailable");
            }
            return category;
        });
}
```

Ví dụ chỉ kiểm tra dữ liệu sau khi load, **chưa đặt deadline**. Trong hệ thống thực, phải dùng timeout ở client/database và một deadline ở ranh giới request, rồi mapping lỗi rõ ràng. Không dùng `orTimeout(...)` lên một Future đang chia sẻ một cách thiếu cân nhắc: tác động lên cùng Future có thể ảnh hưởng các caller khác. Có thể tạo một Future phụ thuộc cho từng request và áp timeout ở lớp chờ riêng.

Không nên cache lỗi tạm thời vô thời hạn. Nếu cần **negative caching** (ví dụ “không tìm thấy sản phẩm”), hãy quy định loại kết quả được cache, TTL ngắn/được đo và cách invalidation khi bản ghi xuất hiện. Không cache lỗi phân quyền như kết quả dùng chung giữa các người dùng nếu key không phân vùng đầy đủ.

## 10. Cache stampede: async không tự loại bỏ tải trùng lặp

Giả sử một hot key có 1.000 request đến trong một giây và cache vừa hết hạn. Nếu mỗi request đều khởi động một task gọi DB:

- Số request thread có thể giảm thời gian bị chặn.
- Nhưng nguồn dữ liệu vẫn có thể bị **1.000 truy vấn trùng nhau** dồn vào cùng lúc.
- Executor queue sẽ dài; timeout tăng và cache có thể nạp muộn so với lúc giá trị đã đổi.

Cần phối hợp nhiều miss cùng key thành một công việc **single-flight**:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Async cache
    participant DB as Nguồn dữ liệu
    A->>C: get(key)
    C->>DB: load(key) một lần
    B->>C: get(key)
    C-->>B: cùng in-flight Future
    DB-->>C: kết quả
    C-->>A: Future hoàn tất
    C-->>B: Future hoàn tất
```

Các cache loader phù hợp có thể phối hợp lời gọi cùng key **trong cùng một instance**. Đối với nhiều replica sử dụng Redis, việc mỗi replica đều miss và truy vấn DB là khả năng vẫn xảy ra; cần xem xét single-flight phân tán, khóa có thời hạn kèm xử lý fencing/version thích hợp, rate limit, refresh có điều tiết hoặc chịu tải nguồn được tính toán trước.

Một distributed lock đơn giản không tự bảo đảm tính đúng đắn: worker có thể quá thời hạn giữ lock rồi tiếp tục ghi; muốn ngăn dữ liệu cũ ghi đè cần version/check, và test thứ tự hoàn tất.

### Giới hạn đồng thời quan trọng như single-flight

Single-flight ngăn trùng **cùng key**, nhưng không giải quyết 10.000 key khác nhau cùng miss. Vì thế cần:

- Executor và queue có giới hạn.
- Giới hạn số load đang chạy; có thể theo tenant, nhóm dữ liệu hoặc nguồn phụ thuộc.
- Deadline/timeout ở tầng DB/API.
- Chiến lược từ chối hoặc giảm tải có kiểm soát khi đã đầy.
- Theo dõi số pending load, thời gian chờ queue và tỷ lệ timeout.

Đặc biệt, không để một cache miss chờ tương lai vô thời hạn làm đầy bộ nhớ và kết nối.

## 11. Invalidation và race giữa những lần nạp

Một tình huống thường gặp:

1. Request A miss và bắt đầu load phiên bản `v1`.
2. Request B cập nhật nguồn lên `v2` rồi invalidate cache.
3. A hoàn tất muộn và ghi `v1` vào cache.
4. Request C nhận dữ liệu cũ dù B đã commit thành công.

Vấn đề này có thể xảy ra với **cả sync và async**, nhưng bất đồng bộ khiến số công việc đang bay (in-flight) và thứ tự hoàn tất khó kiểm soát hơn.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Cache as Cache
    participant DB as DB
    participant B as Writer B
    A->>Cache: miss key K
    Cache->>DB: đọc v1
    B->>DB: commit v2
    B->>Cache: invalidate K
    DB-->>Cache: kết quả v1 hoàn tất muộn
    Note over Cache: Nếu ghi mù quáng, v1 quay lại cache
```

Các cách xử lý tùy yêu cầu độ mới:

- **Version hóa key:** cache theo `entityId + revision` hoặc `rulesVersion`; sau cập nhật, request mới phải đọc đúng revision hiện hành.
- **Kiểm tra version trước khi publish:** chỉ ghi cache nếu bản load vẫn tương ứng thế hệ dữ liệu hiện tại.
- **Vô hiệu hóa sau transaction commit:** sự kiện thay đổi phải được phát ở thời điểm và mức độ tin cậy phù hợp.
- **Thử nghiệm race:** tạo chủ động các trường hợp load hoàn tất trước/sau update, mất event, nhiều instance, retry và timeout.

Không giả định rằng `invalidate(key)` một lần tự động ngăn mọi Future đang chạy ghi lại giá trị cũ. Tùy provider, hành vi này có thể khác và cần kiểm tra theo API sử dụng.

## 12. Spring Cache và Redis: làm rõ tầng bất đồng bộ nào

Trong Spring, `@Cacheable` mô tả cơ chế cache cho lời gọi method. Cách lookup/load được thực hiện phụ thuộc kiểu trả về, phiên bản Spring và cache provider. Một method đồng bộ trả DTO thường dẫn tới luồng caller chờ việc nạp khi cache miss.

```java
@Cacheable(cacheNames = "product-details", key = "#productId")
public ProductDto getProduct(String productId) {
    return repository.findById(productId);
}
```

Đoạn mã trên là minh họa tối giản; nếu dữ liệu khác theo tenant hoặc locale, key phải có các trường đó. Quy tắc invalidation và kiểm tra quyền vẫn cần được thiết kế.

### Method trả CompletableFuture có đồng nghĩa async cache?

Không mặc định. Có ít nhất ba phần phải kiểm tra:

1. Framework có biết cách cache kết quả của kiểu trả về bất đồng bộ theo phiên bản đang dùng không?
2. `CacheManager` và cache provider có hỗ trợ thao tác truy xuất bất đồng bộ như cần thiết không?
3. Loader bên dưới có thực sự không chặn hay chỉ chạy blocking call trong thread pool?

Các bản Spring Cache mới có khả năng hỗ trợ kiểu trả về bất đồng bộ với giới hạn và điều kiện theo provider; khi chọn cách này cần xác minh tài liệu và hành vi của **đúng phiên bản**. Không mặc định rằng chỉ cần ghép `@Async` và `@Cacheable` là đã có single-flight, không blocking hoặc đã có cơ chế invalidation chính xác. Thứ tự proxy/aspect và cấu hình executor có thể thay đổi hành vi.

### Redis và async I/O

Redis là cache dùng chung qua mạng. Một async Redis client có thể trả future/reactive publisher mà không giữ thread trong lúc chờ phản hồi mạng. Tuy nhiên:

- **Đọc Redis bất đồng bộ** chỉ là cách thực hiện lookup cache.
- Nếu Redis miss rồi service gọi database blocking trên request thread thì **load vẫn đồng bộ**.
- Nếu service nạp bằng worker pool hoặc driver bất đồng bộ thì **load mới bất đồng bộ** theo thiết kế.
- Nhiều instance sử dụng cùng Redis không tự chia sẻ một Future nạp tại tầng application.

Mô hình chọn theo yêu cầu:

| Nhu cầu | Caffeine | Redis / Spring |
| --- | --- | --- |
| Lookup nội bộ JVM rất nhanh | `Cache`/`LoadingCache` | Không phải mục tiêu chính của Redis từ xa |
| Load trả Future trong cùng instance | `AsyncLoadingCache` | Cần wiring với service/provider phù hợp |
| Cache chung giữa nhiều replica | Mỗi replica có cache riêng nếu chỉ dùng Caffeine | Redis là lựa chọn chia sẻ được, nhưng có chi phí mạng |
| Tích hợp với logic nghiệp vụ | Gọi API Caffeine trực tiếp hoặc qua adapter | `@Cacheable` và `CacheManager` tùy khả năng provider |
| Chống trùng load giữa replica | Không tự bảo đảm | Redis không tự bảo đảm khi chỉ GET/SET; cần thiết kế bổ sung |

Chọn công cụ sau khi đã xác định yêu cầu phục vụ dữ liệu mới/cũ, concurrency, topology và khả năng quan sát.

## 13. So sánh số liệu: giảm chặn thread khác giảm latency

Giả sử nhóm dữ liệu có:

- Tỷ lệ hit `h = 90%`.
- Cache hit mất 2 ms.
- Cache miss phải đọc nguồn 200 ms; bỏ qua một số overhead để đơn giản hóa.

Thời gian phản hồi trung bình xấp xỉ nếu request **luôn đợi dữ liệu mới**:

\[
E[T] \approx 0{,}9 \times 2 + 0{,}1 \times 200 = 21{,}8\ \text{ms}
\]

Với async load mà caller vẫn await trên miss, thời gian phản hồi trung bình có thể vẫn gần 21,8 ms; còn có chi phí scheduling và queue. Lợi ích tiềm năng nằm ở việc request thread không phải bị giữ trong giai đoạn chờ, qua đó tăng khả năng tiếp nhận các request khác trong giới hạn hệ thống.

Nếu dùng **trả stale rồi làm mới**, thời gian đáp ứng của request có stale sẵn có thể gần thời gian cache hit, nhưng kết quả cũ chỉ hợp lệ trong giới hạn nghiệp vụ đã định. Trường hợp cold miss không có stale, nên thường vẫn cần đợi hoặc xử lý bằng một response khác được đặc tả rõ.

Khi đánh giá, phải phân biệt:

| Chỉ số | Phản ánh điều gì? |
| --- | --- |
| Cache hit rate | Mức tái sử dụng entry |
| End-to-end p50/p95/p99 | Thời gian người dùng đợi response |
| Loader latency | Thời gian DB/API/phép tính để tạo dữ liệu |
| Queue wait | Thời gian task đợi executor cho phép chạy |
| In-flight loads | Công việc nạp đang chạy hoặc chờ |
| Requests / nguồn | Số lần gọi DB/upstream thực tế |
| Thread utilization | Số thread bị giữ/chờ và mức sử dụng CPU |
| Stale-served count/age | Bao nhiêu lần trả dữ liệu cũ và cũ bao lâu |
| Load errors/timeouts | Độ tin cậy khi miss/refresh |
| Memory/eviction | Dung lượng và chi phí cache |

Không suy luận p95 từ công thức trung bình. Cần thử tải thực tế với tập hot key, cold start, tải tăng đột ngột, nhiều key cùng hết hạn, nguồn chậm và lỗi từng phần.

## 14. Quy trình chọn kiến trúc cho một endpoint

Lấy ví dụ endpoint hiển thị đề xuất sản phẩm. Kết quả từ một dịch vụ gợi ý có thể mất 150–500 ms; nhiều người dùng có thể nhận các kết quả khác nhau.

1. **Xác định key chính xác:** theo tenant, user segment hoặc user ID nếu nội dung thực sự cá nhân hóa; thêm locale, model version và đầu vào có nghĩa.
2. **Đo tái sử dụng:** nếu mỗi user chỉ đọc một lần, async load không tạo thêm hit rate. Cân nhắc cache phần dữ liệu chung hoặc tính trước nhóm phổ biến.
3. **Ghi freshness contract:** gợi ý có thể cũ 2 phút hay thay đổi ngay khi có giao dịch?
4. **Chọn hành vi hit/miss:** hit trả ngay; miss đợi Future, trả fallback an toàn hoặc giai đoạn hóa response theo nhu cầu UI.
5. **Chọn nơi load:** nếu upstream có HTTP client bất đồng bộ, tránh chặn thread; nếu là JDBC blocking, dùng executor hữu hạn tương thích DB pool.
6. **Thiết kế concurrency:** chia sẻ in-flight load cùng key, giới hạn tổng số load khác key, tránh dồn miss vào upstream.
7. **Đảm bảo cập nhật:** khi modelVersion hoặc dữ liệu nguồn thay đổi, key mới/invalidation phải ngăn kết quả cũ dùng sai phiên bản.
8. **Đo và so sánh:** latency người dùng, throughput, thread, queue, nguồn, lỗi, lượng stale và bộ nhớ ở cùng mẫu tải.

Quyết định có thể khác cho từng phần trong một response: metadata ổn định đọc đồng bộ từ Caffeine; đề xuất tính toán nạp bất đồng bộ; các quyết định thanh toán/tồn kho được xác minh từ nguồn có thẩm quyền.

## 15. Những lỗi triển khai hay gặp

- **Nhầm async với nhanh hơn:** request miss vẫn chờ nguồn nếu cần dữ liệu mới.
- **Tạo Future rồi gọi `join()` ngay:** vẫn block thread, thêm overhead quản lý async.
- **Đẩy mọi JDBC call vào pool vô hạn:** giảm block request thread nhưng tạo backlog và làm DB quá tải.
- **Không phối hợp miss cùng key:** hàng trăm task giống nhau cùng gọi nguồn.
- **Tin rằng Redis chia sẻ Future giữa JVM:** cache phân tán có chung dữ liệu đã lưu, không tự phối hợp mọi quá trình tính/nạp chưa hoàn tất.
- **Trả stale không có giới hạn:** khi nguồn hỏng, giá trị cũ có thể tồn tại quá hạn nghiệp vụ.
- **Không xử lý lỗi Future:** callback ném lỗi, timeout hoặc cancellation có thể biến thành response treo hoặc không có log hữu ích.
- **Invalidate sai thời điểm:** Future cũ hoàn tất muộn và tái đưa dữ liệu cũ vào cache.
- **Cache kết quả thiếu key:** bỏ tenant/locale/permission/modelVersion dẫn tới kết quả không thuộc request.
- **Chỉ đo hit rate:** bỏ sót queue wait, p99 latency, áp lực DB và lượng dữ liệu cũ được phục vụ.

## 16. Bài thực hành và gợi ý đối chiếu

Một dịch vụ có ba nguồn dữ liệu:

| Luồng | Đặc điểm | Hợp đồng nghiệp vụ |
| --- | --- | --- |
| **A. Mã quốc gia** | 80.000 reads/ngày, 200 key, nguồn mất 15 ms | Cho phép cũ tối đa 24 giờ |
| **B. Ước tính gợi ý** | 40.000 reads/ngày, 2.000 key, upstream mất 300 ms | Cho phép cũ tối đa 30 giây; nếu chưa có dữ liệu phải trả lỗi rõ ràng hoặc fallback được chấp thuận |
| **C. Kiểm tra hạn mức thanh toán** | 20.000 reads/ngày, dữ liệu thay đổi thường xuyên | Mọi quyết định thanh toán phải dựa trên trạng thái có thẩm quyền hiện tại |

**Câu hỏi:**

1. Với A, tại sao lookup và nạp đồng bộ bằng Caffeine có thể đã đủ? Khi nào cần refresh?
2. Với B, async load giúp gì cho request thread? Nếu caller phải đợi dữ liệu mới, điều gì vẫn quyết định latency?
3. Làm sao ngăn B gửi hàng trăm request upstream cùng key khi cache lạnh?
4. Với C, có nên dùng stale-while-revalidate để quyết định thanh toán không? Vì sao?
5. Hãy chọn ít nhất sáu metric để đánh giá hiệu quả và tính đúng đắn khi thử nghiệm B.

**Gợi ý đối chiếu:**

- **A:** key ít, đọc lặp, nguồn khá nhanh; `LoadingCache` với TTL/invalidation phù hợp có thể đơn giản và hiệu quả. Cơ chế refresh chỉ cần nếu cold miss/độ trễ nguồn đáng kể hoặc nghiệp vụ yêu cầu làm mới theo nhịp cụ thể.
- **B:** `AsyncLoadingCache` hoặc tích hợp async upstream giúp giải phóng luồng chờ, cho phép compose công việc; thời gian để có dữ liệu mới vẫn chịu chi phí upstream. Phải dùng in-flight deduplication, bounded concurrency và timeout. Trả stale chỉ trong 30 giây nếu được nghiệp vụ chấp nhận.
- **C:** cache có thể phục vụ các thông tin hiển thị không quyết định, nhưng không được dùng một bản stale thay cho việc xác minh hạn mức tại nguồn có thẩm quyền trong quyết định thanh toán.
- **Metric của B:** hit/miss, số lần gọi upstream, load latency, queue wait, in-flight loads, p95/p99 request latency, timeout/errors, số kết quả stale và tuổi stale, bộ nhớ/eviction. Cần kiểm thử cả khi upstream chậm/lỗi và khi modelVersion thay đổi.

### Bài tập thiết kế luồng xử lý

Vẽ luồng cho `GET /recommendations` khi có request thứ hai đến cùng key trong lúc request đầu đang load. Chỉ rõ:

- Request thứ hai dùng chung Future nào.
- Ai quyết định deadline của từng request và xử lý timeout.
- Hệ thống xử lý thế nào nếu kết quả thuộc model version cũ hoàn tất muộn.
- Khi nào cache được phép trả stale và dữ liệu cũ tối đa được bao lâu.

Một thiết kế tốt phải trả lời được cả **thời điểm có dữ liệu**, **giới hạn tải nguồn**, và **mức độ đúng đắn của giá trị được phục vụ**.

## Kết luận

**Tra cứu đồng bộ** mô tả cách gọi và nhận kết quả trong luồng thực thi; **nạp bất đồng bộ** mô tả cách thực hiện hoặc chờ công việc tạo dữ liệu khi miss. Chúng có thể kết hợp trong cùng một hệ thống. Bất đồng bộ giúp tổ chức tài nguyên và phối hợp công việc, nhưng không tự làm dữ liệu mới xuất hiện nhanh hơn, không tự xử lý cache stampede và không thay thế TTL, invalidation hay hợp đồng độ mới.

Khi thiết kế với Caffeine, Redis và Spring Cache, hãy chọn hành vi hit/miss trước, rồi thiết kế cache key, loại loader, chính sách chờ/stale, giới hạn đồng thời, xử lý lỗi và đo vận hành. Đó là cách giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
