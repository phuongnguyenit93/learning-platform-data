# Phân biệt hết hạn logic với thời điểm thu hồi bộ nhớ

> **Chương:** TTL và hết hạn  
> **Module:** `DATA_CACHING`

## 1. Một key đã hết TTL có còn chiếm RAM không?

Giả sử dịch vụ danh mục lưu sản phẩm vào cache với thời gian sống (**time to live – TTL**) 30 giây. Sau giây thứ 30, ứng dụng đọc lại key và nhận kết quả **cache miss**. Có thể kết luận cache đã giải phóng ngay bộ nhớ của entry đó không?

**Không nhất thiết.** Hai sự kiện cần phân biệt:

1. **Hết hạn logic (logical expiration):** theo chính sách TTL, entry không còn hợp lệ để phục vụ một lượt đọc bình thường.
2. **Thu hồi vật lý (physical removal / memory reclamation):** cấu trúc cache thật sự loại bỏ entry, giải phóng tham chiếu hoặc vùng nhớ để có thể tái sử dụng. Quá trình này có thể xảy ra sau thời điểm hết hạn logic.

Trên JVM còn có một lớp nữa: khi Caffeine đã loại entry, đối tượng Java chỉ **có thể được garbage collector thu gom** nếu không còn tham chiếu nào khác. Ngay cả khi GC giải phóng object, JVM chưa chắc trả RAM về hệ điều hành ngay. Với Redis, bộ nhớ key được giải phóng về allocator khi entry bị xóa, nhưng chỉ số RSS của tiến trình cũng có thể giảm chậm hơn vì allocator giữ lại trang nhớ để tái sử dụng.

Trong module **DATA_CACHING**, bài toán là giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Khi thực hành cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis và Spring Cache, ta phải hiểu rõ **TTL điều khiển tính hợp lệ của dữ liệu, còn dung lượng thực chịu ảnh hưởng của lịch dọn dẹp, số lượng key, kích thước entry và cách quản lý bộ nhớ của provider**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định chính xác khác biệt giữa **hết hạn**, **xóa entry**, **eviction** và **RAM thực tế được trả lại**.
- Giải thích cơ chế hết hạn thụ động/chủ động của Redis và cơ chế bảo trì của Caffeine.
- Dự đoán tác động của entry hết hạn tới hit rate, độ trễ, tải nguồn, bộ nhớ và thời gian chạy GC.
- Đặt cấu hình TTL, giới hạn dung lượng và kế hoạch cleanup phù hợp thay vì dùng TTL như một cơ chế giới hạn bộ nhớ tuyệt đối.
- Thiết kế phép thử để phân biệt “đọc không thấy key” với “cache đã thu hồi phần lớn bộ nhớ”.

## 2. Bốn mốc khác nhau trong vòng đời một entry

Hãy xét một entry được nạp tại thời điểm `t0` và có TTL 30 giây.

| Mốc | Ý nghĩa | Điều ứng dụng cần hiểu |
| --- | --- | --- |
| **T0 – Ghi cache** | Provider nhận key, value và chính sách hết hạn | Entry bắt đầu có thể phục vụ các lượt hit |
| **T1 – Hết hạn logic** | Đồng hồ/chính sách của provider cho biết entry không còn hợp lệ | Đọc bình thường phải xử lý như miss; không tự suy ra bộ nhớ đã được xóa |
| **T2 – Loại entry khỏi cấu trúc cache** | Provider thực hiện dọn dẹp thụ động, chủ động hoặc bảo trì | Key và value có thể thôi chiếm chỗ trong cấu trúc cache |
| **T3 – Bộ nhớ được tái sử dụng hoặc trả về hệ điều hành** | JVM GC/allocator và hệ điều hành xử lý tài nguyên | Bộ nhớ sử dụng theo từng metric có thể thay đổi vào thời điểm khác T2 |

Các mốc **T1, T2 và T3 không bắt buộc trùng nhau**. Độ chênh khác nhau giữa provider, phiên bản, tải, cấu hình và tình trạng hệ thống.

```mermaid
flowchart LR
    A[T0: Nạp key] --> B[T1: Hết hạn logic]
    B --> C[T2: Dọn entry khỏi cache]
    C --> D[T3: Bộ nhớ có thể tái sử dụng hoặc trả về OS]
    B --> E[Đọc thông thường: cache miss]
```

**Ví dụ minh họa, không phải lịch dọn dẹp cố định:**

```text
12:00:00  Cache lưu product:P42 với TTL 30s
12:00:20  Đọc key: hit nếu entry chưa bị loại bởi nguyên nhân khác
12:00:30  Key đạt hạn logic
12:00:31  Đọc key: miss; một provider có thể tiện thể xóa key
12:00:35  Dọn dẹp nền/bảo trì có thể loại các entry quá hạn chưa ai đọc
12:00:40+ JVM/allocator/OS có thể vẫn giữ vùng nhớ để tái sử dụng
```

Lưu ý: entry cũng có thể bị **eviction trước T1** khi cache quá tải dung lượng, hoặc bị **invalidation trước T1** vì dữ liệu nguồn thay đổi. Vì vậy một key biến mất không có nghĩa nó đã chạm TTL.

## 3. Phân biệt expiration, eviction, invalidation và memory reclamation

| Khái niệm | Tác nhân/chính sách | Câu hỏi trả lời | Hệ quả với đường đọc |
| --- | --- | --- | --- |
| **Expiration – hết hạn** | TTL, expire-after-write/access hoặc chính sách theo thời gian | Dữ liệu còn hợp lệ về mặt thời gian không? | Khi quá hạn, lookup thông thường phải miss hoặc đi qua chính sách stale riêng |
| **Eviction – loại vì sức chứa** | Giới hạn size/weight/memory và thuật toán thay thế | Cache cần nhường chỗ cho entry khác không? | Có thể miss dù entry còn tươi và chưa hết TTL |
| **Invalidation – vô hiệu hóa chủ động** | Lệnh xóa, event thay đổi dữ liệu, phiên bản dữ liệu | Có cần ngừng dùng bản cũ ngay vì nguồn đã đổi không? | Lookup kế tiếp phải tải mới hoặc đi theo đường đọc đã thiết kế |
| **Physical removal – xóa entry** | Dọn dẹp khi truy cập, tác vụ nền, maintenance hoặc xóa trực tiếp | Entry còn nằm trong cấu trúc cache không? | Có thể làm giảm số entry đang lưu và giải phóng vùng nhớ dùng bởi entry |
| **Memory reclamation – thu hồi bộ nhớ** | GC, allocator, runtime/hệ điều hành | RAM đã được tái sử dụng hoặc trả về OS chưa? | Không đồng nghĩa với việc lookup còn thấy entry |

Ví dụ: `product:P42` có TTL 10 phút nhưng Caffeine đạt `maximumSize` và loại key này sau 20 giây. Đây là **eviction**, không phải expiration. Ngược lại, Redis có thể còn giữ trong cấu trúc lưu trữ một key đã quá TTL cho tới khi bị dọn; lookup vẫn không được trả giá trị cũ theo semantics TTL thông thường. Hai tình huống có chỉ số và biện pháp xử lý khác nhau.

### 3.1. Hết hạn logic không đồng nghĩa với độ mới

Một bản ghi có thể **cũ từ trước khi TTL kết thúc**. Ví dụ cache nạp giá 100.000 đồng lúc 12:00:00, DB đổi giá thành 120.000 đồng lúc 12:00:01 nhưng chưa có invalidation. Cache tiếp tục trả giá 100.000 đồng cho tới khi entry hết hạn hoặc bị xóa chủ động.

Vì vậy:

- **TTL** kiểm soát thời gian một bản cache được phép tồn tại theo chính sách.
- **Freshness** đo mức độ phản hồi phản ánh phiên bản nguồn mới nhất.
- **Consistency/correctness** quyết định bản cũ có thể dùng cho mục đích cụ thể hay không.

Đối với trang xem sản phẩm, bản chậm cập nhật vài giây có thể chấp nhận được; đối với bước chốt giao dịch, giá hay tồn kho thường phải được xác minh tại nguồn có thẩm quyền.

## 4. Redis: hết hạn thụ động và hết hạn chủ động

Redis lưu thời điểm hết hạn của key. Khi thời điểm đã qua, key được coi là không còn hợp lệ theo chính sách expiration. Nhưng Redis **không nhất thiết có một timer riêng cho từng key để xóa vật lý chính xác tại giây hết hạn**.

### 4.1. Passive expiration: dọn khi truy cập

Khi một lệnh truy cập key có thông tin hết hạn, Redis có thể phát hiện key đã quá hạn, xóa key rồi xử lý như không tồn tại. Ví dụ:

```redis
SET catalog:P42 "{\"price\":100000}" EX 30
GET catalog:P42
TTL catalog:P42
```

Nếu key chưa hết hạn, `GET` trả giá trị và `TTL` trả số giây còn lại xấp xỉ. Sau khi quá TTL, `GET` phải không trả giá trị cũ; thao tác này có thể đồng thời làm Redis xóa entry hết hạn khỏi cấu trúc lưu trữ.

**Tình huống quan trọng:** một key đã hết TTL nhưng không còn được truy cập có thể chưa bị xóa bởi con đường thụ động. Do đó không nên kỳ vọng bộ nhớ của tất cả key hết hạn giảm ngay khi đồng hồ vượt mốc TTL.

### 4.2. Active expiration: Redis dọn nền

Redis còn chạy cơ chế expiration chủ động để kiểm tra và xóa các key quá hạn ngay cả khi ứng dụng không truy cập chúng. Công việc nền này dùng thuật toán theo chu kỳ và có ngân sách xử lý để cân bằng việc giải phóng bộ nhớ với độ trễ phục vụ lệnh.

- Khi có ít key hết hạn hoặc hệ thống có đủ thời gian dọn, phần lớn key quá hạn có thể được xóa khá nhanh.
- Khi lượng key hết hạn rất lớn hoặc tải cao, việc dọn có thể diễn ra trong nhiều lượt; bộ nhớ có thể chưa giảm tức thì.
- Không nên dự đoán chính xác `T2 = T1 + 1 giây` hoặc dùng một khoảng trễ cố định cho mọi Redis phiên bản và workload.

**Redis bảo đảm ngữ nghĩa hết hạn ở đường truy cập thông thường, nhưng thời điểm bộ nhớ của mọi key quá hạn được giải phóng không phải một deadline cứng do TTL thiết lập.**

```mermaid
flowchart TD
    A[Key đạt thời điểm hết hạn logic] --> B{Có truy cập key?}
    B -- Có --> C[Redis phát hiện quá hạn và xóa thụ động]
    B -- Chưa --> D[Key có thể còn trong cấu trúc lưu]
    D --> E[Chu kỳ expiration chủ động quét và xóa]
    C --> F[Bộ nhớ entry được giải phóng về allocator]
    E --> F
    F --> G[RSS có thể còn giữ trang nhớ để tái sử dụng]
```

### 4.3. Đọc `TTL` và `PTTL` đúng cách

Thử trong môi trường phát triển:

```redis
SET lesson:ttl "demo" EX 15
TTL lesson:ttl
PTTL lesson:ttl
GET lesson:ttl
```

Ý nghĩa các kết quả thông dụng:

| Kết quả | Diễn giải |
| --- | --- |
| `TTL key = n` với `n ≥ 0` | Key còn hạn khoảng `n` giây |
| `PTTL key = n` với `n ≥ 0` | Key còn hạn khoảng `n` mili giây |
| `TTL key = -1` | Key tồn tại nhưng **không có expiration** |
| `TTL key = -2` | Key **không tồn tại theo kết quả lookup**, gồm trường hợp đã quá hạn |

Kết quả `-2` **không chứng minh** entry đã được xóa vật lý từ đúng thời điểm TTL kết thúc. Bản thân lệnh kiểm tra có thể kích hoạt đường dọn thụ động, nên thử nghiệm nhằm đo “key hết hạn nhưng chưa bị dọn” không nên chỉ dựa vào việc liên tục `GET`/`TTL` cùng key.

### 4.4. Redis không gia hạn TTL bằng `GET` thông thường

`SET key value EX 30` đặt thời hạn cho key. Một lần `GET` bình thường không tự kéo dài TTL. Nếu muốn sliding expiration, ứng dụng phải thiết kế cơ chế gia hạn, ví dụ dùng `GETEX` với tùy chọn đặt lại expiration trên Redis hỗ trợ, hoặc lệnh tương đương được đồng bộ đúng cách.

Lưu ý thao tác ghi lại một key có thể thay đổi hoặc xóa TTL cũ tùy loại lệnh và tùy chọn. Ví dụ ghi đè bằng `SET` thông thường sẽ loại bỏ expiration hiện có, trừ khi dùng tùy chọn giữ thời hạn phù hợp. Khi một số key bị quên TTL vì code ghi, bộ nhớ có thể tăng lâu dài dù hệ thống tưởng rằng “mọi bản ghi đều tự hết hạn”.

### 4.5. Redis `expired_keys` không giống `evicted_keys`

Trong `INFO stats`, số lượng key hết hạn đã bị xóa và số lượng key bị loại do thiếu dung lượng là **hai nhóm hiện tượng khác nhau**:

- `expired_keys` phản ánh hoạt động xóa key hết hạn; không phải số key đang chờ dọn và không phải số lần ứng dụng nhận miss.
- `evicted_keys` phản ánh key bị evict khi Redis xử lý áp lực bộ nhớ theo chính sách `maxmemory-policy`.

Hệ thống có thể có nhiều entry đã hết hạn đang chờ cleanup trong khi số lượng key evicted vẫn thấp. Ngược lại, eviction cao dù TTL còn dài báo hiệu working set lớn hơn dung lượng hoặc cách phân phối key không phù hợp.

## 5. Caffeine: entry hết hạn có thể chờ chu kỳ bảo trì

Caffeine là cache **trong bộ nhớ của từng JVM**. Các chính sách thời gian thường gặp:

- `expireAfterWrite(Duration)`: thời hạn tính từ lần tạo hoặc ghi/thay thế entry gần nhất; lượt đọc hit không tự gia hạn.
- `expireAfterAccess(Duration)`: thời hạn tính từ lần truy cập gần nhất theo ngữ nghĩa của provider; dữ liệu được truy cập thường xuyên có thể giữ lâu hơn.
- `expireAfter(Expiry)`: TTL động theo key/value và vòng đời entry nếu cần mức tùy biến cao hơn.

Khi entry được đánh giá là đã hết hạn, nó **không được trả như một hit hợp lệ** qua thao tác đọc cache thông thường. Tuy nhiên, Caffeine có thể thực hiện việc loại bỏ vật lý trong các lượt bảo trì: ghi, một số lượt đọc, `cleanUp()` hoặc tác vụ được lên lịch khi có cấu hình `Scheduler`.

Việc expiration và maintenance được điều phối để tránh gây quá nhiều overhead cho mỗi request. Vì thế thời điểm entry hết hạn logic và lúc cấu trúc cache giảm số lượng entry có thể khác nhau.

### 5.1. Ví dụ cấu hình Caffeine

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;

import java.time.Duration;

Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .scheduler(Scheduler.systemScheduler())
    .recordStats()
    .build();
```

`ProductView` là kiểu dữ liệu của ứng dụng. `Scheduler.systemScheduler()` dùng cơ chế scheduler phù hợp trên các JDK hỗ trợ (thông thường JDK 9 trở lên) để giúp Caffeine lên lịch bảo trì expiration **kịp thời hơn**. Đây là biện pháp cải thiện tính đúng lúc của cleanup, **không phải cam kết sẽ xóa đúng nanosecond TTL và cũng không ép JVM trả heap về hệ điều hành**.

Nếu không có scheduler, Caffeine vẫn xử lý expiration trong quá trình bảo trì bình thường. Không nên đánh giá provider bằng giả định “không scheduler thì cache sẽ trả entry hết hạn”.

### 5.2. `getIfPresent()` và `estimatedSize()` trả lời hai câu khác nhau

Giả sử một entry có TTL 5 giây và ứng dụng không truy cập nó trong 10 giây:

```java
ProductView product = products.getIfPresent("P42");
long entries = products.estimatedSize();
```

- `getIfPresent("P42")` phản ánh khả năng **trả một entry hợp lệ**; nếu đã hết hạn, kết quả là cache miss.
- `estimatedSize()` là ước lượng số entry đang được giữ trong cấu trúc, có thể bao gồm entry hết hạn chưa được maintenance loại bỏ và có thể chênh do hoạt động đồng thời.

Vì thế không được lấy `estimatedSize()` rồi suy ra “tất cả entry đều còn tươi”, hoặc lấy một lần miss rồi kết luận Caffeine đã thu hồi hết bộ nhớ của object đó.

### 5.3. `cleanUp()`, GC và bộ nhớ tiến trình

`cache.cleanUp()` yêu cầu cache thực hiện các tác vụ bảo trì đang chờ, gồm cleanup entry đã hết hạn. Đây là công cụ hữu ích trong kiểm thử và một số quy trình vận hành đặc thù, nhưng **không nên gọi sau từng request để ép giải phóng RAM** vì thêm chi phí CPU/đồng bộ không cần thiết.

Sau khi entry bị xóa khỏi Caffeine:

1. Cache thôi giữ tham chiếu trực tiếp đến key/value theo entry đó.
2. Nếu đối tượng còn được service khác, thread, queue hoặc biến tĩnh tham chiếu, nó vẫn sống.
3. Nếu không còn tham chiếu mạnh, object trở thành đối tượng **đủ điều kiện để GC thu gom**, không phải “được thu gom ngay”.
4. JVM có thể giữ committed heap để tái sử dụng, khiến RSS không giảm tương ứng.

Đánh giá nên kết hợp `estimatedSize`, allocation rate, live heap sau GC trong môi trường đo kiểm, GC pause và RSS; mỗi chỉ số đo một phần khác nhau của quá trình.

## 6. Spring Cache không quy định một cơ chế dọn bộ nhớ duy nhất

Trong Spring, annotation `@Cacheable` và `@CacheEvict` chỉ thể hiện thao tác cache ở cấp phương thức. **TTL và cách giải phóng bộ nhớ do cache provider/CacheManager quyết định**.

```java
@Cacheable(cacheNames = "catalogProducts", key = "#productId")
public ProductView loadProduct(String productId) {
    return repository.readProduct(productId);
}
```

Với `CaffeineCacheManager`, `catalogProducts` có thể dùng `expireAfterWrite` hoặc `expireAfterAccess`; bảo trì và GC diễn ra trong JVM. Với `RedisCacheManager`, TTL thường được áp dụng vào key Redis và physical cleanup đi theo Redis passive/active expiration.

Các hệ quả:

- Cùng một `@Cacheable` nhưng **hit latency, quy tắc hết hạn, footprint và eviction khác nhau** giữa Caffeine và Redis.
- `@CacheEvict` chủ động invalidation một key hoặc vùng cache theo cấu hình; đây không phải một chứng nhận bộ nhớ RSS đã giảm.
- Trên nhiều instance dùng Caffeine local, mỗi JVM giữ entry và lịch maintenance riêng; entry hết hạn logic ở instance A không có nghĩa instance B đã vật lý xóa dữ liệu hoặc cùng version.
- Một thiết kế hai tầng (Caffeine L1 + Redis L2) có **hai thời hạn và hai cơ chế thu hồi**; phải đo cả hai.

Không nên ghi yêu cầu “dùng Spring Cache là TTL chắc chắn trả lại RAM sau 30 giây” vì abstraction không mang bảo đảm đó.

## 7. Ước lượng dung lượng: TTL không phải giới hạn bộ nhớ

Một ước lượng đơn giản cho workload phát sinh key mới tương đối đều và không có truy cập lại:

```text
Số entry đang còn hạn kỳ vọng ≈ tốc độ sinh key mới × TTL
Dung lượng payload kỳ vọng ≈ số entry còn hạn × kích thước payload/entry
```

Đây chỉ là mô hình sơ bộ: không gồm key, metadata, overhead provider, entry đã hết hạn nhưng chưa bị xóa, eviction, replica, GC và sự biến thiên về kích thước.

**Ví dụ minh họa:** hệ thống nạp 500 key khác nhau mỗi giây, TTL 60 giây, mỗi entry chiếm thực đo trung bình 2 KB trong cấu trúc cache:

```text
Entry còn hạn (ước tính): 500 × 60 = 30.000 entry
Dung lượng entry: 30.000 × 2 KB ≈ 60 MB
```

60 MB **không phải đỉnh RAM cần cấp**. Khi có burst, các entry quá hạn chờ cleanup, bộ nhớ allocator và các tác vụ đồng thời, mức sử dụng thực tế có thể cao hơn. Nếu hệ thống lưu cùng dữ liệu trên bốn JVM Caffeine, footprint có thể nhân theo số instance; Redis còn có overhead riêng và có thể cần tài nguyên replication/persistence.

### 7.1. Cần cả TTL và giới hạn sức chứa

| Công cụ | Giới hạn sức chứa | Quan hệ với TTL |
| --- | --- | --- |
| Caffeine | `maximumSize` hoặc `maximumWeight` + `weigher` | Entry còn hạn cũng có thể bị eviction nếu sức chứa đầy |
| Redis | `maxmemory` và `maxmemory-policy` | Khi đạt ngưỡng, Redis có thể evict key đủ điều kiện hoặc từ chối thao tác ghi tùy policy |
| Spring Cache | Phụ thuộc provider | Annotation không tự cấp giới hạn byte/entry cho mọi implementation |

`maximumWeight` của Caffeine áp dụng **trọng số do `weigher` cung cấp**, không mặc định là số byte heap thực. `maxmemory` của Redis cũng không đồng nghĩa với “toàn bộ RAM vật lý có thể dùng an toàn”; cần headroom cho client buffer, replication, fragmentation, hệ điều hành và các tiến trình khác.

Một cache dùng TTL 10 phút nhưng không giới hạn cardinality có thể tạo hàng triệu key trước khi entry đầu tiên hết hạn. Ngược lại, cache có giới hạn nhỏ có thể eviction liên tục, làm miss và tải nguồn tăng dù TTL được đặt rất dài.

### 7.2. Vì sao Redis `used_memory` và RSS khác nhau?

Khi Redis xóa key và giải phóng object về allocator, `used_memory` có thể giảm. Nhưng allocator có thể giữ trang nhớ để cấp phát cho key mới; vì vậy `used_memory_rss` hoặc RSS của tiến trình không nhất thiết giảm cùng lúc. Chênh lệch cũng chịu ảnh hưởng của fragmentation và bộ nhớ không nằm trong payload key.

Không kết luận Redis “không xóa key hết hạn” chỉ vì biểu đồ RSS giữ nguyên sau một lượt expiration. Hãy đối chiếu metric cấp key/allocator/tiến trình và một thử nghiệm có kiểm soát. Tương tự, sau GC trong JVM, RSS có thể vẫn cao dù live heap giảm.

## 8. Khi expiration tạo cache miss: tác động đến độ trễ và nguồn

Hết hạn logic làm entry không còn phục vụ hit bình thường. Nếu key đó được truy cập trở lại, ứng dụng phải đi theo chiến lược cache-aside/read-through để nạp nguồn. **Thời điểm physical cleanup không quyết định số lần đọc nguồn**: một entry quá TTL đã phải miss dù bytes của nó chưa được giải phóng.

Ví dụ API nhận 2.000 request/giây với hit rate ổn định 95%, mỗi miss đọc DB một lần:

```text
Nguồn ở trạng thái bình thường:
Origin QPS ≈ 2.000 × (1 − 0,95) = 100

Nếu một đợt expiration làm hit rate giảm còn 60%:
Origin QPS ≈ 2.000 × (1 − 0,60) = 800
```

Trong mô hình đơn giản, tải nguồn tăng từ 100 lên 800 QPS, tức **8 lần**, trong khi dữ liệu “đã hết hạn hợp lệ”. Nếu nhiều request cùng miss một hot key, tải có thể còn tăng theo số request đồng thời, trừ khi có cơ chế gộp loader.

### 8.1. Expiration và cache stampede

TTL giống nhau cho nhiều key được nạp cùng lúc có thể làm các key hết hạn theo cụm. Chống stampede bằng:

- **TTL jitter:** phân tán thời điểm hết hạn của các key khác nhau, nhưng không bảo vệ một key cực nóng bị miss đồng thời.
- **Single-flight/request coalescing:** một loader cho các request đang chờ cùng key; scope phải đúng (một JVM hoặc nhiều instance).
- **Refresh-ahead:** làm mới hot key trước khi hết hạn theo giới hạn QPS nền.
- **Giới hạn concurrency và timeout nguồn:** ngăn hàng nghìn miss làm cạn connection pool.
- **Stale có giới hạn:** chỉ phục vụ bản cũ nếu hợp đồng nghiệp vụ cho phép, với soft/hard TTL và dấu hiệu stale rõ ràng.

Không nên tăng TTL chỉ để giấu spike latency mà bỏ qua yêu cầu độ mới. TTL dài có thể giảm miss nhưng làm giá trị cũ tồn tại lâu hơn và tăng working set.

### 8.2. Khác biệt giữa “hết hạn” và stale-while-revalidate

Hành vi expiration tiêu chuẩn của Redis/Caffeine không có nghĩa “sau TTL vẫn tự động trả bản cũ”. Muốn **stale-while-revalidate** hoặc **stale-if-error**, ứng dụng cần giữ bản stale trong cấu trúc dữ liệu/thời gian được phép và quy định rõ:

1. **Soft TTL:** mốc bắt đầu cần refresh.
2. **Hard TTL:** mốc tuyệt đối không còn được phục vụ bản stale.
3. **Loader/refresh worker:** ai chịu trách nhiệm lấy phiên bản mới và tránh refresh trùng.
4. **Hợp đồng đọc:** endpoint nào chấp nhận stale, endpoint nào phải đọc nguồn có thẩm quyền.

Nếu Redis đã xóa vật lý key do TTL, không thể kỳ vọng `GET` lấy lại bản cũ. Nếu Caffeine đã expiration entry, API `getIfPresent` cũng không mặc định trả stale. Cần thiết kế lưu giữ riêng hoặc dùng cơ chế refresh phù hợp.

## 9. Đo và kiểm thử: phải đặt đúng câu hỏi cho từng chỉ số

### 9.1. Bộ chỉ số vận hành cần đặt cạnh nhau

| Câu hỏi | Redis | Caffeine/JVM | Ý nghĩa |
| --- | --- | --- | --- |
| Có bao nhiêu request hit/miss? | Metric từ client/app hoặc `INFO stats` phù hợp | `cache.stats()` sau `recordStats()` | Hiệu quả đường đọc, không trực tiếp đo RAM được thu hồi |
| Có bao nhiêu key bị expiration? | `INFO stats` → `expired_keys` | Quan sát removal listener với nguyên nhân `EXPIRED` hoặc metric tự xây dựng | Số entry thực sự đã bị xóa do expiry, không phải tổng số key quá hạn tại thời điểm |
| Có eviction vì thiếu sức chứa? | `evicted_keys` | `evictionCount` / removal causes | Đánh giá giới hạn memory/weight và working set |
| Cache đang giữ bao nhiêu dữ liệu? | `INFO memory` → `used_memory` và các metric memory liên quan | `estimatedSize`, weigher, heap metrics | Footprint cấp provider; không phải toàn bộ RAM thực tế của hệ thống |
| RAM của tiến trình ra sao? | `used_memory_rss`/RSS, fragmentation | JVM live/committed heap, GC, process RSS | Có thể khác footprint entry do allocator/runtime |
| Sau hết hạn, có nạp lại tốn kém? | Origin QPS, client miss, latency | Loader count, load time p95/p99 | Tác động tới nguồn và latency |

**Cẩn trọng khi đo:** `GET`, `TTL` hoặc `MEMORY USAGE` với một key có thể chạm vào đường kiểm tra expiration và làm thay đổi đối tượng đang đo. Không nên suy từ việc hỏi trạng thái key sau TTL mà khẳng định key đã được Redis dọn **trước khi** câu hỏi được gửi.

### 9.2. Thí nghiệm Redis: phân biệt “không thấy” và “RAM giảm”

Trên một Redis test **riêng**, không phải hệ thống production:

1. Ghi một nhóm key có TTL ngắn và một nhóm key đối chứng không hết hạn; ghi số entry, kích thước và tốc độ ghi.
2. Đo `INFO memory` và `INFO stats` trước khi các key hết hạn.
3. Ngừng truy cập các key thử nghiệm; theo dõi metric tổng qua nhiều thời điểm sau TTL, tránh `GET` từng key khi mục tiêu là quan sát cleanup nền.
4. Sau đó truy cập một mẫu key để xác nhận không còn được trả như hit; ghi nhận ảnh hưởng của các lệnh truy cập tới cleanup thụ động.
5. So sánh `expired_keys`, `used_memory`, RSS/fragmentation qua thời gian. Thực hiện vài lần với các mức tải khác nhau.

Kết quả mong đợi ở mức **ngữ nghĩa**: key quá hạn không được trả như dữ liệu hợp lệ; thời điểm giảm `used_memory` và RSS có thể không đồng bộ. Không có một con số thời gian thu hồi cố định cho mọi workload.

### 9.3. Thí nghiệm Caffeine bằng đồng hồ kiểm thử

Để tránh `Thread.sleep` dài và tạo kiểm thử ổn định, có thể cấp `Ticker` giả lập thời gian:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong timeNanos = new AtomicLong();
Ticker ticker = timeNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(5))
    .maximumSize(100)
    .build();

cache.put("k", "v");
assert "v".equals(cache.getIfPresent("k"));

// Giả lập thời gian đã qua TTL, không chờ đồng hồ thật.
timeNanos.addAndGet(TimeUnit.SECONDS.toNanos(6));
assert cache.getIfPresent("k") == null;  // Hết hạn logic: miss.

cache.cleanUp();                         // Yêu cầu bảo trì.
assert cache.estimatedSize() == 0;       // Kiểm tra cấu trúc sau cleanup.
```

Đây là đoạn minh họa cho một bài test chạy với assertion được bật hoặc nên chuyển sang `assertEquals`/`assertNull` của test framework thực tế. `Ticker` kiểm soát thời gian logic của Caffeine, không điều khiển đồng hồ GC hoặc lượng RSS của JVM. Không dùng `System.gc()` để thay cho bằng chứng rằng một entry đã được dọn; GC không có deadline và có thể gây nhiễu phép đo.

### 9.4. Ma trận kiểm thử tối thiểu

| Tình huống | Điều cần xác minh |
| --- | --- |
| Entry chưa đến TTL | Lookup trả hit; không gọi nguồn khi dữ liệu hợp lệ |
| Entry vừa qua TTL | Lookup không trả entry cũ theo đường bình thường; có miss/load theo hợp đồng |
| Không đọc key sau khi hết hạn | Quan sát metric cleanup; không giả định RAM giảm tức thì |
| Vừa hết TTL nhưng đã bị eviction trước đó | Phân biệt removal cause để không đổ lỗi mọi miss cho TTL |
| Nhiều key hết hạn cùng thời điểm | Đo p95/p99, QPS nguồn, số loader đồng thời và CPU cleanup |
| Caffeine L1 và Redis L2 có TTL khác nhau | Xác nhận L1 miss và L2 hit/miss đúng; không để L1 trả bản vượt ngân sách độ mới |
| Provider/instance restart | Kiểm tra cold cache, prewarm và origin burst |
| Cache đầy bộ nhớ | Kiểm tra giới hạn size/weight/`maxmemory` và eviction policy |
| Có invalidation sau ghi | Key hết hạn/xóa đúng theo thay đổi nguồn, không chỉ dựa vào TTL |

## 10. Các sai lầm thường gặp

**Sai lầm 1: “TTL 30 giây nghĩa là đúng 30 giây RAM sẽ được trả lại.”** TTL đặt mốc logic; cleanup và GC/allocator có lịch riêng. Muốn giới hạn bộ nhớ cần `maximumSize`/`maximumWeight` hoặc `maxmemory` cùng headroom và metric.

**Sai lầm 2: “Redis `GET` trả nil nghĩa là key đã được dọn từ trước.”** Chính lệnh đọc có thể kích hoạt xóa thụ động; không suy ra thời điểm physical deletion bằng một lần GET.

**Sai lầm 3: “`estimatedSize` của Caffeine là số entry còn tươi.”** Giá trị này ước tính số entry còn trong cấu trúc, có thể chưa phản ánh cleanup tức thời.

**Sai lầm 4: “Chỉ cần `cache.cleanUp()` là JVM lập tức giảm RSS.”** Cleanup loại tham chiếu; GC và committed heap là các lớp độc lập.

**Sai lầm 5: “Key không hết hạn nghĩa là Redis chắc chắn đang không dọn.”** Redis có thể evict vì `maxmemory`, ứng dụng có thể xóa bằng `DEL` hoặc dữ liệu bị thay thế. Cần phân biệt removal cause.

**Sai lầm 6: “Muốn có sliding expiration chỉ việc đọc key.”** Với Redis `GET` thường không gia hạn TTL; phải có thao tác gia hạn rõ ràng. Với Caffeine `expireAfterAccess` có ngữ nghĩa khác `expireAfterWrite`.

**Sai lầm 7: “Tăng TTL vừa giảm tải nguồn vừa giải phóng RAM.”** TTL dài có thể giảm miss nhưng thường giữ nhiều entry hơn; phải đánh đổi độ mới, tải nguồn và bộ nhớ.

**Sai lầm 8: “Spring Cache quyết định khi nào key bị xóa vật lý.”** Provider mới quyết định lịch expiration, eviction và quản lý bộ nhớ; annotation chỉ điều phối thao tác.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Redis lưu 100.000 key với TTL 60 giây. Sau đúng 60 giây, có được khẳng định bộ nhớ của tất cả key đã được giải phóng không?

*Gợi ý:* Không. Entry đã quá hạn logic; passive và active expiration loại chúng theo lịch truy cập/dọn dẹp, còn RSS có thể giữ trang nhớ sau khi key bị xóa.

**Câu 2.** Một `Caffeine Cache` có `expireAfterWrite(5s)`. Sau 7 giây, `getIfPresent("A")` trả `null` nhưng `estimatedSize()` chưa giảm như kỳ vọng. Đây có phải lỗi TTL không?

*Gợi ý:* Chưa chắc. Lookup phản ánh expiration logic; maintenance và `estimatedSize` là các cơ chế đo khác. Kiểm tra `cleanUp()` trong test và so sánh số entry sau bảo trì.

**Câu 3.** Redis `TTL product:42` trả `-1`. Điều gì đang xảy ra?

*Gợi ý:* Key tồn tại nhưng không có TTL. Kiểm tra đường ghi có `SET` làm mất expiration hay không và giới hạn sức chứa đang áp dụng.

**Câu 4.** Một sản phẩm chưa hết TTL nhưng Caffeine đã loại khỏi cache do vượt `maximumSize`. Tên đúng của hiện tượng này là gì?

*Gợi ý:* Eviction vì sức chứa, không phải expiration.

**Câu 5.** Vì sao không nên chỉ theo dõi `used_memory_rss` để kết luận Redis dọn key hết hạn nhanh hay chậm?

*Gợi ý:* RSS còn chịu ảnh hưởng allocator và fragmentation; hãy đối chiếu `used_memory`, `expired_keys`, `evicted_keys` cùng thử nghiệm có kiểm soát.

**Câu 6.** Một API 2.000 RPS có hit rate giảm từ 95% xuống 60% vì rất nhiều entry hết hạn đồng thời. Trong mô hình mỗi miss gọi DB đúng một lần, QPS nguồn ước tính tăng bao nhiêu?

*Gợi ý:* Từ khoảng 100 QPS lên 800 QPS, tức tăng 8 lần trước khi tính retry, refresh và stampede.

**Câu 7.** Tại sao gọi `cleanUp()` sau từng request không phải giải pháp hợp lý để kiểm soát RAM trong Caffeine?

*Gợi ý:* Tăng overhead CPU/đồng bộ, không ép GC hoặc OS trả RAM; nên dựa vào cấu hình giới hạn dung lượng và maintenance thích hợp, đo trên workload thật.

## Ghi nhớ

**Hết hạn logic trả lời “entry này có còn được phép phục vụ?”; thu hồi bộ nhớ trả lời “entry và vùng nhớ của nó đã được loại bỏ hoặc tái sử dụng chưa?”.** Hai sự kiện này có thể diễn ra ở các thời điểm khác nhau. Redis sử dụng expiration thụ động khi truy cập và chủ động ở nền; Caffeine sử dụng bảo trì theo thao tác, `cleanUp()` hoặc scheduler, sau đó JVM còn quản lý GC/heap. Spring Cache kế thừa ngữ nghĩa của provider. Vì vậy hãy kết hợp **TTL với giới hạn size/memory, eviction policy, invalidation và chống cache stampede**, đồng thời đo riêng hit/miss, expired/evicted entries, `used_memory`, RSS, heap/GC, độ mới và tải nguồn. Cách đó mới giúp thiết kế cache giảm độ trễ mà vẫn kiểm soát đúng đắn và dung lượng trong vận hành.
