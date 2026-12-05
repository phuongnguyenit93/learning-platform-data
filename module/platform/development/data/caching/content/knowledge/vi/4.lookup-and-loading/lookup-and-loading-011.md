# Thiết kế đường đi khi bỏ qua cache hoặc buộc đọc nguồn

> **Module:** DATA_CACHING · **Chương:** Tra cứu và nạp
>
> Mục tiêu của cache là giảm độ trễ và tải nguồn dữ liệu, nhưng đôi khi một yêu cầu **phải đi thẳng đến nguồn có thẩm quyền**, kể cả khi cache đang có dữ liệu. Thiết kế đường đi này giúp kiểm soát tính đúng đắn và độ mới; đổi lại hệ thống phải quản lý chi phí truy vấn, ảnh hưởng lên các tầng cache và tải đột biến. Bài học đặt việc bỏ qua cache trong cùng bức tranh với cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis, Spring Cache và đo lường vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cache-first**, **bypass cache**, **force source read**, **refresh cache**, **invalidation** và **disable cache**.
2. Thiết kế luồng đọc có chính sách tường minh, không lẫn việc bỏ qua cache với việc ghi đè hoặc xóa cache.
3. Xác định ranh giới “nguồn có thẩm quyền” và các điều kiện để một lần đọc thực sự đáp ứng yêu cầu độ mới, nhất quán.
4. Xử lý timeout, lỗi nguồn, tải tăng, cache nhiều tầng, các request đồng thời và race giữa lượt đọc với cập nhật dữ liệu.
5. Tích hợp luồng đọc trực tiếp bằng Java/Spring Cache, đánh giá tác động trên Caffeine/Redis và xây dựng bộ kiểm thử, chỉ số theo dõi.

## 2. Bỏ qua cache có nghĩa chính xác là gì?

Giả sử trang sản phẩm thường đọc qua cache. Người quản trị vừa cập nhật tên sản phẩm và muốn kiểm tra kết quả mới nhất. Có nhiều hành động dễ bị gọi chung là “refresh”, nhưng chúng **không tương đương**.

| Hành động | Đọc cache trước? | Đọc nguồn? | Thay đổi cache? | Mục đích |
| --- | --- | --- | --- | --- |
| **Cache-first** | Có | Chỉ khi miss/không dùng được | Thường ghi sau miss | Đường đọc nhanh mặc định |
| **Source-only / bypass read** | Không | Có | **Không** trong chính sách thuần source-only | Trả dữ liệu từ nguồn cho một yêu cầu |
| **Force read + refresh cache** | Không | Có | Có, theo chính sách ghi mới an toàn | Vừa trả kết quả nguồn vừa cập nhật cache cho lượt sau |
| **Force read + invalidate cache** | Không | Có | Xóa/đánh dấu không hợp lệ khóa liên quan | Đọc nguồn hiện tại; buộc các lượt sau nạp lại |
| **Invalidate-only** | Không cần | Không cần ngay | Xóa/đánh dấu không hợp lệ | Loại bản đã biết là lỗi thời |
| **Disable cache** | Không | Thường có | Dừng dùng cache trong một phạm vi/khoảng thời gian | Chuyển tạm thời toàn bộ đường đọc ra nguồn |

Một lần **bypass** không nhất thiết làm mọi request khác nhận dữ liệu mới. Ví dụ request A đọc trực tiếp DB nhưng không đụng Redis; request B ngay sau đó vẫn có thể nhận giá trị cũ từ Redis đến khi TTL hết hoặc được invalidation.

Ngược lại, **invalidate** chỉ loại bỏ bản cache; nó không tự chứng minh request hiện tại đã đọc được dữ liệu mới hoặc đã sửa xong dữ liệu ở nguồn.

Vì vậy hãy đặt tên chính sách rõ: `CACHE_FIRST`, `SOURCE_ONLY`, `SOURCE_AND_REFRESH` thay vì một cờ `force=true` không giải thích liệu cache có bị ghi/xóa hay không.

### Bỏ qua cache khác với “tắt TTL”

TTL là thời hạn sử dụng bản cache; đặt TTL bằng 0 hoặc xóa key trước khi đọc không nhất thiết là đường bypass tốt. Xóa một key dùng chung chỉ để phục vụ **một** yêu cầu source-only có thể khiến hàng nghìn request khác cùng miss, gây cache stampede. Khi yêu cầu chỉ muốn đọc nguồn, hãy **bỏ qua bước lookup** trong luồng của chính yêu cầu đó và giữ nguyên cache, trừ khi nghiệp vụ thật sự cần invalidation.

## 3. Luồng quyết định cho một request

Để đường đọc nhất quán, quyết định chính sách cần được thực hiện **sau bước xác thực quyền và chuẩn hóa đầu vào**. Chính sách phải đến từ cấu hình đáng tin cậy, luồng nghiệp vụ hoặc quyền quản trị phù hợp; không mặc định tin một query param bất kỳ do người gọi tự gửi.

```mermaid
flowchart TD
    A["Nhận request"] --> B["Xác thực / phân quyền / chuẩn hóa tham số"]
    B --> C{"Chính sách đọc?"}
    C -->|CACHE_FIRST| D["GET cache theo key đúng scope"]
    D --> E{"Hit hợp lệ và đủ mới?"}
    E -->|Có| F["Trả value cache"]
    E -->|Không| G["Đọc nguồn theo mức nhất quán yêu cầu"]
    C -->|SOURCE_ONLY| H["Không đọc cache"]
    H --> I["Đọc nguồn theo mức nhất quán yêu cầu"]
    I --> J["Trả snapshot nguồn, không sửa cache"]
    C -->|SOURCE_AND_REFRESH| K["Không dùng giá trị cache làm kết quả"]
    K --> L["Đọc nguồn theo mức nhất quán yêu cầu"]
    L --> M["Ghi mới có kiểm soát revision / race"]
    M --> N["Trả snapshot nguồn"]
    G --> O{"Kết quả có thể cache?"}
    O -->|Có| P["SET kèm TTL, giới hạn dung lượng"]
    O -->|Không| Q["Trả hoặc xử lý lỗi theo chính sách"]
    P --> Q
```

Phần **“đọc nguồn”** trong sơ đồ vẫn phải xử lý bốn loại kết quả: thành công, không tồn tại, không đủ quyền, và lỗi tạm thời. Không được coi timeout, HTTP 500 hoặc replica chưa cập nhật là bằng chứng đối tượng không tồn tại. Những tình huống này sẽ được giải thích kỹ ở phần sau.

### Pseudocode độc lập công nghệ

```text
read(request, principal, mode):
    authorize(principal, request)
    normalized = normalize(request)
    key = makeKey(normalized, principal.authorizedScope)

    if mode == CACHE_FIRST:
        cached = cache.get(key)
        if cached.validFor(principal, normalized, freshnessPolicy):
            return cached.value

    fresh = source.read(normalized, requiredConsistency(mode))
    validateSourceResult(fresh, principal)

    if mode == SOURCE_ONLY:
        return fresh

    if mode == SOURCE_AND_REFRESH:
        if isCacheable(fresh):
            publishIfStillCurrent(key, fresh, ttl)
        return fresh

    # CACHE_FIRST và bị miss
    if isCacheable(fresh):
        publishIfStillCurrent(key, fresh, ttl)
    return fresh
```

Đây là mô hình thiết kế; các hàm `publishIfStillCurrent`, `validFor` và `requiredConsistency` cần được hiện thực theo hệ thống. Đặc biệt, thao tác ghi cache sau một lần đọc nguồn có thể chịu race với một thao tác cập nhật đồng thời. Không nên thay thế `publishIfStillCurrent` bằng một lệnh SET mù quáng nếu hợp đồng độ mới đòi hỏi bảo vệ phiên bản.

## 4. Khi nào nên chủ động đọc trực tiếp nguồn?

### 4.1. Các quyết định nghiệp vụ cần độ chính xác hiện hành

Ví dụ điển hình:

- **Chốt đơn hàng, giữ tồn kho cuối cùng:** hiển thị số tồn kho có thể dùng cache, nhưng bước xác nhận phải kiểm tra và ghi tại nguồn có thẩm quyền bằng thao tác nguyên tử/giao dịch phù hợp.
- **Trừ tiền hoặc kiểm tra điều kiện thanh toán:** số dư từng hiển thị trên màn hình không thể làm chứng cứ đủ tiền ở thời điểm commit.
- **Quyền truy cập vừa bị thu hồi:** nếu chính sách yêu cầu thu hồi có hiệu lực ngay, không được dựa vào bản cache của quyền cũ nếu chưa có cơ chế vô hiệu hóa nhất quán.
- **Đọc ngay sau thao tác ghi có yêu cầu read-your-writes:** cần chọn đường đọc đảm bảo nhìn thấy commit vừa thực hiện, không đơn thuần kiểm tra TTL.

Từ khóa ở đây là **“yêu cầu nhất quán tại thời điểm nào?”**. Trả dữ liệu vừa đọc ở nguồn là một bước, nhưng một phép đọc đơn lẻ không thay thế transaction, conditional update hoặc quản lý đồng thời đối với hành động ghi.

### 4.2. Vận hành, xác minh và xử lý nghi ngờ cache lỗi

Trong môi trường phát triển hoặc công cụ quản trị, một lượt source-only giúp so sánh:

```text
Value từ cache:  productId=982, revision=17, title="Cũ"
Value từ nguồn: productId=982, revision=18, title="Mới"
```

Nếu giá trị nguồn có revision mới hơn, có thể cần xử lý invalidation, sự kiện cập nhật bị trễ hoặc TTL sai. Nhưng nút “đọc từ nguồn” phục vụ kiểm tra **không nên tự động xóa mọi cache** vì có thể gây tăng miss ngoài dự kiến.

Công cụ so sánh phải giới hạn quyền, không ghi log toàn bộ dữ liệu nhạy cảm và chỉ phát ra metadata cần thiết như revision, source route, thời điểm quan sát và nguyên nhân sai lệch.

### 4.3. Lần đọc có độ mới vượt khả năng của cache hiện tại

Ví dụ dashboard sử dụng dữ liệu cũ tối đa năm phút, nhưng thao tác “xuất báo cáo đối soát lúc 17:00” phải dùng snapshot đã chốt cho kỳ báo cáo. Đường báo cáo nên đọc từ nguồn/snapshot có thẩm quyền, **không lấy kết quả cache dashboard**, ngay cả khi nó chưa hết TTL.

Ngược lại, mỗi lần người dùng mở trang thông tin công khai không cần một lần truy vấn DB mới. Dùng source-only cho mọi request sẽ triệt tiêu mục tiêu giảm tải của cache.

### 4.4. Giai đoạn chuyển đổi schema hoặc điều tra bug

Nếu payload cache đã được xác định sai schema hoặc có nguy cơ lỗi tính đúng đắn, một feature flag có thể **vô hiệu đường cache** cho nhóm truy vấn hoặc traffic nhỏ trong lúc sửa lỗi. Phải chuẩn bị giới hạn tải và cơ chế khôi phục vì bỏ qua cache toàn cục có thể làm tăng mạnh QPS đến nguồn.

## 5. Đọc nguồn không đồng nghĩa “đọc dữ liệu mới nhất”

Trong hệ thống thực tế, “nguồn” có thể là primary DB, read replica, search index hoặc API upstream. Các nguồn này có những mức độ nhất quán khác nhau.

| Đường đọc | Có bypass Redis/Caffeine? | Có chắc nhìn thấy commit mới nhất? |
| --- | --- | --- |
| Đọc qua repository trỏ tới **read replica** | Có thể có | **Không chắc** nếu replica đồng bộ trễ |
| Đọc **primary DB** sau khi ghi đã commit | Có thể có | Thường phù hợp read-after-write trên cùng dữ liệu, nhưng còn phụ thuộc isolation, route và logic truy vấn |
| Đọc **search index** sau ghi DB | Có thể có | Không chắc nếu indexing bất đồng bộ |
| Gọi API upstream có cache riêng | Có thể đã bỏ local Redis | Không chắc; upstream có thể trả snapshot cũ |
| Đọc trong transaction có snapshot/isolation riêng | Có thể có | Không nhất thiết quan sát được commit diễn ra sau khi snapshot được tạo |

Nếu yêu cầu là **read-your-writes**, cần biết commit đã hoàn tất chưa, request đọc có đi đúng nguồn hay không, và tầng ORM/driver/upstream có giữ trạng thái cũ không. Với replica, đôi khi phải route lượt đọc quan trọng sang primary hoặc dùng cơ chế đảm bảo replica đã bắt kịp một mốc commit/revision.

Nếu yêu cầu là **linearizable read** hoặc quyết định giao dịch mạnh, phải dùng cơ chế nhất quán phù hợp của hệ thống lưu trữ. Đặt `bypassCache=true` không tự tạo bảo đảm linearizability.

**Ví dụ thời gian:** Request cập nhật phiên bản 21 vào primary lúc 10:00:00 và commit. Replica mới bắt kịp lúc 10:00:02. Một request “force source” lúc 10:00:01 mà đi vào replica vẫn có thể nhận version 20. Cần chỉ rõ *source nào* trong hợp đồng API.

## 6. Thiết kế API và quyền sử dụng đường bypass

Một API có thể nhận một chính sách có kiểu, nhưng cần phân quyền người gọi:

```http
GET /catalog/products/982
Accept: application/json

GET /internal/catalog/products/982?readMode=SOURCE_ONLY
Authorization: Bearer <authorized-admin-token>
```

Đây là ví dụ thiết kế; không yêu cầu mọi hệ thống tạo endpoint quản trị riêng. Điểm quan trọng là:

1. **Cấu hình mặc định = CACHE_FIRST** cho luồng phù hợp; chỉ những tình huống được xác định mới dùng source-only.
2. **Không dùng query param để bỏ qua kiểm soát truy cập.** Admin có thể được phép yêu cầu source-only, nhưng vẫn phải được kiểm tra quyền xem nội dung.
3. **Rate limit và quota** riêng cho đường source-only/refresh nhằm bảo vệ database hoặc API upstream.
4. **Ghi nhận lý do** khi dùng chế độ đặc biệt: xác minh sau ghi, đối soát, thao tác quản trị, chẩn đoán; không ghi token vào log.
5. **Phân biệt hai ý định**: “trả dữ liệu mới cho request này” và “làm mới cache cho các request khác”.

Khi cache nhiều tầng, cờ ở application chỉ chắc chắn bypass những tầng mà application điều khiển. Nếu có CDN, browser cache, reverse proxy hoặc cache riêng ở upstream, muốn thật sự kiểm tra nguồn cần xem cấu hình toàn tuyến. Đừng coi header HTTP `Cache-Control` tự động điều khiển Caffeine/Redis trong service.

### Lưu ý về Cache-Control trong HTTP

Trong ngữ cảnh **HTTP cache**:

- `Cache-Control: no-cache` cho phép lưu nhưng yêu cầu **revalidate** với origin trước khi dùng một bản đã lưu; tên gọi dễ gây hiểu nhầm rằng không được cache.
- `Cache-Control: no-store` hướng dẫn cache không lưu response/request theo ngữ nghĩa HTTP áp dụng; nó không tự xóa những bản sao đã được lưu trước đó.
- Các chỉ thị phía **request** và **response** có vai trò khác nhau; hành vi thực tế còn tùy cấu hình CDN, proxy, trình duyệt và cách hệ thống xử lý.

Những header này **không tự thực thi chính sách DB read** bên trong ứng dụng. Định nghĩa hợp đồng source-only của service tách bạch với điều khiển HTTP cache.

## 7. Cài đặt với Spring Cache: tách hai đường đọc

Một cách dễ hiểu và dễ kiểm chứng là tách method đọc qua cache ra bean riêng, còn method source-only gọi trực tiếp repository. Ví dụ Java 17 và Spring (các kiểu `ProductRepository`, `AccessPolicy` và `Caller` được giả định là thành phần có sẵn):

```java
// ProductView.java
public record ProductView(
        long tenantId,
        long productId,
        long revision,
        String title
) {}
```

```java
// CachedProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productViews",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductView read(long tenantId, long productId) {
        return repository.readFromPrimary(tenantId, productId);
    }
}
```

```java
// ProductReadFacade.java
import org.springframework.stereotype.Service;

enum ReadMode { CACHE_FIRST, SOURCE_ONLY }

@Service
public class ProductReadFacade {
    private final CachedProductReader cached;
    private final ProductRepository repository;
    private final AccessPolicy access;

    public ProductReadFacade(
            CachedProductReader cached,
            ProductRepository repository,
            AccessPolicy access
    ) {
        this.cached = cached;
        this.repository = repository;
        this.access = access;
    }

    public ProductView read(Caller caller, long productId, ReadMode mode) {
        // Tenant và quyền đến từ ngữ cảnh đã xác thực.
        long tenantId = access.requireProductRead(caller, productId);

        return switch (mode) {
            case CACHE_FIRST -> cached.read(tenantId, productId);
            case SOURCE_ONLY ->
                    repository.readFromPrimary(tenantId, productId);
        };
    }
}
```

**Vì sao tách bean?** Spring Cache với proxy-based AOP thường chỉ chặn các lời gọi đi qua proxy. Gọi một method `@Cacheable` trực tiếp từ method khác trong **cùng bean** có thể bỏ qua annotation vì self-invocation. Tách `CachedProductReader` và `ProductReadFacade` giúp hai đường đi rõ ràng, đồng thời bảo đảm request ở chế độ source-only **không tra cũng không ghi** cache Spring ở lớp này.

Ví dụ chỉ minh họa luồng chính, cần:

- Bật `@EnableCaching` và cấu hình `CacheManager` dùng Caffeine hoặc Redis với TTL, kích thước và serializer phù hợp.
- Tách file Java theo các `public` type, cung cấp repository/access policy thật; kiểm tra routing đến primary và transaction semantics nếu yêu cầu đọc nhất quán.
- Định nghĩa key chuẩn và đủ ngữ cảnh; ví dụ dùng hai ID số nguyên đã xác thực nên việc ghép `tenantId:productId` không nhập nhằng, nhưng nếu thêm string từ người dùng thì cần encoder phù hợp.
- Xác định chính sách không tìm thấy, null caching và ngoại lệ; hiểu cách provider hỗ trợ `sync = true`. Với Caffeine, coalescing chỉ trong mỗi instance; không suy ra có khóa phân tán giữa nhiều instance Redis.
- Không dùng chính sách source-only để vượt bước `access.requireProductRead`.

### Có nên dùng `@CacheEvict` khi force read?

**Không mặc định.** Source-only trong ví dụ là một lần đọc độc lập, không xóa cache. Nếu người quản trị xác nhận cache cũ, hãy tạo một thao tác invalidation có chủ đích sau khi bảo đảm dữ liệu nguồn và phạm vi key đúng. Nếu chỉ gọi `cache.evict` ở local Caffeine, các instance khác vẫn có thể giữ bản cũ.

Một endpoint “refresh” cần ngữ nghĩa riêng: đọc nguồn, xác định revision, ghi hoặc làm mất hiệu lực các bản sao đúng phạm vi. Nó không thể được bảo đảm chỉ bằng cách thêm `@CacheEvict` vô điều kiện trước mọi lượt source-only.

## 8. Redis và Caffeine: tác động theo từng phạm vi

| Phạm vi | Khi bypass điều gì xảy ra? | Khi muốn refresh cho những request khác |
| --- | --- | --- |
| **Caffeine trong instance A** | Request ở A có thể đọc DB trực tiếp, nhưng entry Caffeine vẫn tồn tại | Phải cập nhật/invalidate entry ở A; nếu có B/C thì cần truyền sự kiện hoặc chính sách TTL trên từng node |
| **Redis dùng chung** | Request bỏ bước GET Redis; các request khác vẫn có thể hit Redis | Có thể ghi/invalidate key dùng chung, nhưng phải chống race và kiểm soát TTL |
| **L1 Caffeine + L2 Redis** | Chỉ bypass L1 vẫn có thể lấy dữ liệu cũ ở L2 | Nếu cần nguồn thật, bỏ qua **cả L1 và L2**; refresh/invalidate phải xử lý cả hai tầng |
| **HTTP/CDN + ứng dụng** | Bypass cache ứng dụng không tác động đến bản đang lưu ở edge hoặc browser | Cần thiết kế kiểm soát HTTP cache và purge/revalidate khi phù hợp |

```mermaid
flowchart LR
    R["Request source-only"] --> A["API auth"]
    A -. "Bỏ qua L1" .-> L1["Caffeine L1"]
    A -. "Bỏ qua L2" .-> L2["Redis L2"]
    A --> D["Nguồn được chỉ định"]
    D --> O["Trả snapshot, không tự ghi vào L1/L2"]
```

Với một hệ thống nhiều tầng, việc “đọc nguồn” phải là hợp đồng đi qua **đúng những tầng có thể giữ bản sao**, không phải chỉ thêm cờ ở tầng API đầu tiên. Cũng cần lưu ý repository/ORM hoặc upstream có cache nội bộ; nếu điều đó ảnh hưởng tính đúng đắn, cần xác định chính sách tương ứng.

## 9. Force read và refresh gặp race như thế nào?

Giả sử nguồn có revision tăng đơn điệu; cache hiện lưu version 7. Hai luồng chạy đồng thời:

```mermaid
sequenceDiagram
    participant R as Reader force-refresh
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>D: SELECT product
    D-->>R: Version 7
    W->>D: UPDATE product = version 8, COMMIT
    W->>C: DEL key
    R->>C: SET key = version 7
    Note over C: Cache lại chứa dữ liệu cũ
```

Vấn đề này xảy ra ngay cả khi writer có invalidation sau commit: một reader đã đọc snapshot cũ có thể ghi nó **sau** lần xóa cache. Nếu source-only không ghi gì, riêng request này không tạo ra race ghi ngược. Vì vậy **SOURCE_ONLY an toàn về mặt không làm bẩn cache hơn một “force-refresh” ghi mù quáng**, dù nó vẫn cần đọc đúng nguồn để bảo đảm dữ liệu trả về.

### Các phương án thiết kế

**Phương án A — Chỉ source-only, không ghi cache.** Hợp với thao tác kiểm tra hoặc quyết định độc lập; tránh tranh chấp ghi cache. Nhược điểm là request sau vẫn có thể hit bản cũ, nên cần invalidation riêng nếu muốn cập nhật toàn hệ thống.

**Phương án B — Invalidate sau một sự kiện cập nhật đã commit.** Thích hợp khi hệ thống chấp nhận một khoảng stale hữu hạn và có TTL hỗ trợ. Phải xét các writer/reader trễ và tác động ở nhiều node; lệnh DEL một lần không loại trừ race như sơ đồ.

**Phương án C — Versioned key hoặc invalidation epoch.** Ví dụ dùng khóa `product:982:rev:8`, với revision hiện hành được kiểm tra từ nơi đáng tin. Reader nạp revision 7 chỉ ghi `rev:7`, không ghi đè bản `rev:8`. Tuy nhiên, reader phải xác định **revision nào được phép phục vụ** trước khi trả. Nếu nó tiếp tục dùng `rev:7` chỉ vì key đó còn tồn tại thì lỗi độ mới vẫn còn.

**Phương án D — Ghi cache có điều kiện theo revision/fencing.** Dùng thao tác nguyên tử phía cache để không ghi đè revision mới bằng revision cũ; bảo đảm nguồn cung cấp revision tăng đơn điệu. So sánh revision với **value đang tồn tại** chưa đủ nếu writer đã xóa key, khiến không còn revision mới để so. Cần một revision fence/tombstone hoặc mốc version đáng tin khi bảo đảm nghiêm ngặt.

**Phương án E — Đọc trực tiếp tại thời điểm giao dịch.** Với chốt hàng, chuyển tiền, kiểm tra quyền cần hiệu lực ngay, không dùng một lần refresh cache để thay thế điều kiện transaction hoặc cập nhật nguyên tử tại nguồn.

### Điểm kiểm soát quan trọng

Nếu người dùng vừa chỉnh sửa nội dung và muốn đọc ngay kết quả mới:

1. Chỉ cho đọc sau khi thao tác ghi đã **commit thành công**.
2. Chỉ định nguồn đáp ứng read-your-writes (thường là primary hoặc nguồn có cơ chế theo dõi mốc commit).
3. Trả về revision hoặc mốc thời gian quan sát để dễ xác minh.
4. Nếu đồng thời muốn làm mới cache, dùng quy trình publish/invalidation có bảo vệ race và lan truyền tới các tầng liên quan.

Không biến bước 4 thành điều kiện ngầm của bước 2 nếu mục tiêu chỉ là trả giá trị mới cho một request.

## 10. Kiểm soát tải khi nhiều request buộc đọc nguồn

Khi bypass, **hit rate trên các request đó bằng 0 theo thiết kế**. Số request đi thẳng vào nguồn có thể tăng đột ngột, nhất là khi chức năng “Làm mới” xuất hiện trong giao diện hoặc feature flag vô hiệu cache cho toàn bộ traffic.

Giả sử API nhận 2.000 request/giây với hit rate 90%. Nếu mọi miss gọi nguồn một lần, tải đọc nguồn từ nhánh cache này khoảng 200 request/giây. Nếu bật source-only cho toàn bộ traffic, tải có thể tăng lên gần **2.000 request/giây**: gấp khoảng 10 lần trong mô hình đơn giản, chưa kể request dồn đột ngột, retry hay nguồn có cache riêng.

Do đó cần:

- **Giới hạn ai được force-read** và chỉ sử dụng cho thao tác cần thiết.
- **Rate limit/quota** theo user, tenant và loại request, nhất là công cụ quản trị có khả năng quét hàng loạt.
- **Timeout và concurrency limit** bảo vệ connection pool của DB/API upstream.
- **Tổ chức lại truy vấn** bằng batching hoặc chọn lọc các bản ghi thật sự cần đọc; không quét toàn bảng để “làm nóng” cache một cách vô hạn.
- **Không retry ồ ạt** khi nguồn đã quá tải; dùng backoff, jitter và retry budget nếu thao tác an toàn để thử lại.
- **Circuit breaker/bulkhead** khi phù hợp; chính sách khi nguồn không sẵn sàng phải rõ ràng.

Trong một số luồng quan trọng, trả lỗi tạm thời có kiểm soát có thể tốt hơn cố phục vụ mọi request rồi làm cạn nguồn, dẫn đến lỗi lan rộng.

### Source-only có nên fallback về cache khi nguồn lỗi?

Phải quyết định theo hợp đồng:

| Yêu cầu | Nguồn lỗi | Có thể dùng cache cũ? |
| --- | --- | --- |
| Đối soát tài chính cần số liệu đã chốt | Timeout | **Không**; trả lỗi/thử lại có kiểm soát theo nghiệp vụ |
| Trang giới thiệu công khai cho phép stale tối đa 10 phút | Timeout | **Có thể** nếu snapshot còn trong giới hạn, đã qua kiểm tra quyền và hệ thống đánh dấu là fallback stale |
| Thu hồi quyền truy cập phải có hiệu lực ngay | Không xác minh được trạng thái quyền | **Không** nên dùng quyền cho phép đã cache như nguồn tin cậy |
| Giao diện quản trị đang kiểm tra vì nghi cache cũ | Timeout | **Không trình bày cache như kết quả đọc nguồn**; có thể hiển thị cache riêng kèm nhãn rõ |

Nếu bật stale fallback, đó là **chính sách khác SOURCE_ONLY thuần túy**. Cần báo hiệu cho tầng gọi biết kết quả từ cache, tuổi bản sao và lý do dùng fallback. Không lặng lẽ trả dữ liệu cũ dưới nhãn “đã buộc đọc nguồn”.

## 11. Invalidation và vòng đời cache sau khi bypass

Ba lựa chọn thường bị trộn:

| Sau lần đọc nguồn | Hành vi | Hệ quả |
| --- | --- | --- |
| **Không sửa cache** | Giữ entry hiện tại, kể cả nếu còn cũ | Đường kiểm tra không gây miss diện rộng; request thường có thể vẫn dùng bản cũ |
| **Invalidate key liên quan** | Xóa/bỏ hiệu lực value ở cache | Lượt đọc sau nạp lại, có nguy cơ nhiều request miss đồng thời |
| **Refresh value có bảo vệ revision** | Cập nhật snapshot cache dùng chung | Giảm miss tiếp theo; phải kiểm soát writer/reader trễ và schema/TTL |

Trong thiết kế cache-aside, sự kiện **nguồn cập nhật thành công** thường là điểm thích hợp để phát invalidation, không phải việc một người mở màn hình. Nếu cần tính nhất quán khi phát sự kiện bất đồng bộ, xem xét outbox hoặc cơ chế giao nhận có retry/idempotency, theo dõi độ trễ invalidation.

Với Caffeine, thao tác trên một node không xóa entry ở node khác. Với Redis, các instance đọc chung một key có thể quan sát cùng sự thay đổi Redis, nhưng các tầng L1/HTTP cache vẫn cần xử lý riêng.

Chính sách TTL và eviction vẫn áp dụng: bản cũ có thể được loại bỏ khi hết hạn hoặc thiếu chỗ, nhưng TTL **không phải một cơ chế cập nhật tức thì**, còn eviction không bảo đảm tính đúng đắn. Những khác biệt này cần được nêu rõ trong hợp đồng độ mới.

## 12. Đo đúng hiệu quả và sự an toàn

Đường source-only thường được dùng ít hơn cache-first. Vì vậy phải **tách metric theo read mode**, nếu không mức hit rate chung giảm có thể bị hiểu sai như cache thiết kế kém.

| Chỉ số | Cách theo dõi | Ý nghĩa |
| --- | --- | --- |
| `read_requests{mode}` | Số request CACHE_FIRST/SOURCE_ONLY/REFRESH theo service | Phát hiện force-read bị lạm dụng |
| `cache_hits / cache_misses` | Chỉ thống kê trên lượt thực sự tra cache | Không tính source-only là miss cache |
| `source_reads{reason}` | Số lượt đọc nguồn vì miss, bypass, validation hoặc refresh | Đánh giá tải thêm do mỗi chính sách |
| p50/p95/p99 theo mode | Độ trễ toàn request, DB/API source và cache lookup | Biết mức “phí độ mới” của bypass |
| DB QPS, CPU, connection pool | Theo tải bình thường và khi bật source-only | Đo tác động đến nguồn dữ liệu |
| `freshness_lag` và `revision_gap` | Chênh lệch bản cache và nguồn ở mẫu được phép so sánh | Kiểm tra TTL/invalidation có đáp ứng SLA độ mới |
| `refresh_conflicts / stale_write_prevented` | Lượt bị từ chối ghi cache vì revision cũ | Đánh giá hiệu quả kiểm soát race |
| Errors/timeouts/fallbacks | Tách lỗi cache, lỗi nguồn, decode lỗi, source-only timeout | Tránh che giấu lỗi nguồn bằng cache |

Không gắn toàn bộ cache key, token hoặc dữ liệu người dùng vào nhãn metric. Những nhãn đó vừa làm bùng nổ cardinality vừa có thể lộ dữ liệu nhạy cảm.

### Bài đo minh họa

API sản phẩm có baseline p95 35 ms và nguồn phục vụ 150 request/giây khi cache-first. Bật nút source-only cho 2% request quản trị, p95 riêng nhánh source-only là 48 ms; nguồn tăng lên 190 request/giây. Đây là **số giả định**, chỉ để minh họa cách đọc kết quả:

- p95 toàn API có thể ít đổi do chỉ 2% lượt được buộc đọc nguồn.
- QPS nguồn tăng 40 request/giây có thể đáng kể khi DB gần giới hạn.
- Cần xác minh source-only thật sự trả revision mới hơn khi nguồn thay đổi, thay vì chỉ đo tốc độ.
- Nếu 2% source-only có thao tác kiểm tra đắt hơn bình thường, tải nguồn tăng không nhất thiết đúng bằng 2% request; phải đo thực tế.

Một triển khai tốt cần đáp ứng đồng thời **độ đúng/độ mới**, **sức chịu tải nguồn** và **khả năng giải thích kết quả đọc**.

## 13. Kiểm thử đường bypass, refresh và sự cố

| Kịch bản | Kỳ vọng kiểm thử |
| --- | --- |
| Cache có version 7, primary có version 8; request `CACHE_FIRST` | Theo hợp đồng TTL/invalidation, có thể đọc 7 nếu còn hợp lệ; ghi nhận thời điểm quan sát |
| Cùng dữ liệu, request `SOURCE_ONLY` | Không gọi GET/SET cache ứng dụng, trả version 8 từ primary |
| Source-only khi cache đã hết hạn | Vẫn không truy cập cache; trả kết quả từ nguồn |
| Request không có quyền truy cập nhưng yêu cầu bypass | Bị từ chối theo chính sách quyền trước khi trả dữ liệu |
| Đọc source-only nhưng repository trỏ replica trễ | Test phát hiện version cũ; sửa routing/hợp đồng nhất quán |
| Redis gặp lỗi, source-only | Không phụ thuộc Redis ở đoạn đường chủ động bỏ qua; những thành phần phụ trợ còn lại phải được kiểm tra |
| Source timeout, source-only strict | Trả lỗi tạm thời đúng bản chất; không bí mật trả cache cũ |
| Nhiều request đồng thời chọn source-only | Tải được giới hạn theo budget, không làm cạn pool kết nối |
| Writer commit version 8, reader cũ có version 7 rồi refresh | Version 7 không được ghi đè/được công bố như bản mới |
| Cache nhiều tầng L1/L2; source-only | Bỏ qua đúng mọi tầng thuộc phạm vi yêu cầu, không dùng snapshot cũ của L2 |
| Invalidation ở một instance Caffeine | Các instance khác xử lý theo cơ chế đồng bộ hoặc TTL đã định nghĩa |
| Thay đổi schema/serializer khi rollout | Refresh không ghi payload mà reader đang phục vụ không giải mã được |

Khi test đường ghi cache có điều kiện, nên tạo tình huống đồng thời **có kiểm soát** để tái hiện thứ tự: reader đọc bản cũ → writer commit bản mới → invalidation → reader cố ghi bản cũ. Nếu chỉ test hai request tuần tự, nhiều lỗi stale-write race sẽ không xuất hiện.

## 14. Tình huống thực hành

### Tình huống A — Quản trị viên vừa sửa nội dung

Một quản trị viên sửa mô tả khóa học rồi nhấn “Xem bản vừa lưu”. Ứng dụng có Caffeine L1 và Redis L2, TTL mỗi tầng khác nhau.

**Đề xuất:** Chờ commit thành công, đọc từ nguồn bảo đảm read-your-writes, trả revision cho màn hình. Nếu mục tiêu chỉ xác minh, SOURCE_ONLY bỏ qua cả L1/L2 là đủ cho yêu cầu này. Nếu mọi người dùng cũng phải thấy thay đổi đúng hạn, cần thêm invalidation/refresh cho các tầng sau commit, có theo dõi độ trễ cập nhật.

### Tình huống B — Nút “Làm mới” gây quá tải DB

Trang báo cáo có nút refresh. Nhiều người bấm liên tục, mỗi lần chạy truy vấn tổng hợp tốn vài giây.

**Đề xuất:** Kiểm tra xem người dùng muốn đọc snapshot báo cáo mới hay thật sự cần chạy lại truy vấn nguồn. Cân nhắc hạn chế số lần refresh, coalescing theo tham số/phiên bản, chạy tổng hợp theo batch và hiển thị thời điểm cập nhật. Nếu chỉ cần dữ liệu trễ một phút, cache-first hoặc refresh theo lịch có thể phù hợp hơn source-only cho mọi cú nhấn.

### Tình huống C — Đối soát số dư với cache Redis

Màn hình hiển thị số dư gần đúng bằng cache, nhưng bước chuyển tiền yêu cầu kiểm tra số dư hiện hành.

**Đề xuất:** Không dùng bản cache để quyết định chuyển tiền. Bước quyết định phải sử dụng quy trình đọc/ghi tại nguồn với giao dịch/điều kiện đồng thời phù hợp; source-only đơn lẻ trước khi commit cũng không đủ vì số dư có thể đổi ngay sau phép đọc.

### Tình huống D — Refresh vô tình làm dữ liệu cũ sống lâu hơn

Reader A đọc version 5 từ nguồn, bị chậm trước khi ghi cache. Writer B cập nhật version 6, đã invalidate. A tiếp tục SET version 5 với TTL mới 5 phút.

**Đề xuất:** Phân tích stale-write race; tách source-only khỏi publish, chỉ refresh khi có bảo đảm revision hoặc fence phù hợp. TTL không sửa lỗi ghi ngược; một TTL dài còn khiến sai lệch kéo dài hơn.

## 15. Checklist trước khi cung cấp đường “buộc đọc nguồn”

- [ ] Đã định nghĩa rõ **SOURCE_ONLY**, **SOURCE_AND_REFRESH** và **invalidate**; biết chế độ nào được ghi/xóa cache.
- [ ] Mặc định dùng cache-first khi có lợi, chỉ bypass cho luồng thật sự cần độ mới hoặc chẩn đoán.
- [ ] Kiểm tra quyền truy cập trước mọi đường đọc, đặc biệt với tenant, dữ liệu cá nhân và quyền thu hồi.
- [ ] Chỉ rõ “nguồn” là primary, replica, index hay upstream; mức nhất quán có đáp ứng nhu cầu không.
- [ ] Bỏ qua đúng các tầng L1/L2/CDN liên quan và không giả định HTTP header tự bypass ứng dụng.
- [ ] Không xóa cache dùng chung chỉ để đáp ứng một lần source-only, trừ khi thật sự muốn invalidation.
- [ ] Ghi cache sau force-read bằng cơ chế có kiểm soát revision/race, tránh stale write và schema không tương thích.
- [ ] Đã đặt rate limit, timeout, concurrency limit và retry budget để bảo vệ nguồn.
- [ ] Có chính sách rõ khi nguồn lỗi; không trả bản cũ dưới nhãn “đã đọc nguồn”.
- [ ] Đã đo số request theo mode, tải nguồn, p95/p99, revision gap, lỗi và chi phí vận hành.
- [ ] Đã kiểm thử đọc sau commit, replica lag, lỗi Redis, stale-write race và nhiều request đồng thời.

**Ghi nhớ:** Bỏ qua cache là một **quyết định cho đường đọc của request**, còn refresh và invalidation là **thay đổi trạng thái cache cho các request sau**. Hãy xác định đúng nguồn và hợp đồng độ mới trước, rồi chọn cơ chế đọc và ghi cache phù hợp để giữ được tính đúng đắn mà không gây quá tải hệ thống.
