# Phục vụ bản cũ trong khi làm mới khi nghiệp vụ cho phép

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách **stale-while-revalidate (SWR)** giảm số request đồng thời truy cập nguồn khi cache cần làm mới, và vì sao nó chỉ phù hợp với một số loại dữ liệu.
- Phân biệt bản sao **còn mới**, **đến thời điểm nên làm mới**, **hết hạn cứng**, **đã bị invalidation** và **chưa từng có dữ liệu**.
- Xác định hợp đồng nghiệp vụ về thời gian được phép trả bản cũ; không nhầm tính sẵn sàng với tính đúng đắn.
- Thiết kế đường đọc trả stale nhanh, kích hoạt **một refresh có giới hạn theo key** và không gia hạn vô ý thời hạn của dữ liệu cũ khi refresh thất bại.
- Kết hợp Caffeine, Redis và Spring Cache với soft/hard TTL, single-flight, retry/backoff, version và invalidation hậu commit.
- Kiểm thử cache stampede, stale refill, lỗi nguồn, nhiều instance và các trường hợp phải **fail closed** thay vì trả dữ liệu cũ.
- Đo được độ trễ p95/p99, tải nguồn, tỷ lệ stale, tuổi dữ liệu, hiệu quả refresh và lượng bộ nhớ cache sử dụng.

## 1. Vì sao phục vụ bản cũ có thể chống dồn tải?

Trong module **DATA_CACHING**, cache tồn tại để giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Khi một cache key rất nóng hết hạn, hàng nghìn request có thể cùng nhìn thấy **miss** và đổ vào database. Hiện tượng ấy được gọi là **cache stampede** hoặc *thundering herd*.

Giả sử endpoint `GET /catalog/products/42` nhận 5.000 request/giây. Mỗi lần tải từ database mất trung bình 400 ms. Nếu nhiều request cùng cache miss và **mỗi request tự đọc nguồn**, số tác vụ nguồn đang chạy theo ước lượng dòng ổn định có thể là:

\[
5\,000\ \text{request/s} \times 0{,}4\ \text{s}
= 2\,000\ \text{request đang tải nguồn}
\]

Đây là **ước lượng minh họa**, không phải số liệu dự báo cố định; giới hạn kết nối, arrival burst và thời gian phản hồi khi quá tải còn làm kết quả xấu hơn. Một cache vốn giúp database nhẹ có thể trở thành nguyên nhân làm database quá tải đúng thời điểm key hết hạn.

Với **stale-while-revalidate**, nếu entry cũ vẫn còn nằm trong cửa sổ cho phép, API có thể:

1. **Trả ngay bản đang có** cho request, không bắt mọi request cùng chờ nguồn.
2. **Kích hoạt một công việc refresh** cho key đó ở nền; nhiều request không tạo nhiều refresh độc lập.
3. Khi nguồn trả giá trị mới hợp lệ, **thay bản sao** và cập nhật mốc thời gian của lần tải thành công.
4. Nếu refresh lỗi, giữ bản cũ **chỉ đến giới hạn được nghiệp vụ chấp thuận**; không tự kéo dài vô hạn.

```mermaid
sequenceDiagram
    participant U1 as Request 1
    participant U2 as Request 2
    participant A as API
    participant C as Cache
    participant R as Refresh coordinator
    participant D as Nguồn dữ liệu
    U1->>A: GET product 42
    A->>C: GET + kiểm tra mốc
    C-->>A: Đã qua soft, chưa hard
    A-->>U1: Trả bản cũ được phép
    A->>R: Schedule refresh key 42
    U2->>A: GET product 42
    A->>C: GET
    C-->>A: Cùng bản stale hợp lệ
    A-->>U2: Trả ngay
    A->>R: Yêu cầu refresh cùng key
    Note over R: Gộp thành một tác vụ
    R->>D: Đọc dữ liệu mới
    D-->>R: Bản có version mới
    R->>C: Ghi bản mới có kiểm soát
```

**SWR là kỹ thuật giảm tải và tail latency ở đường đọc**, không phải bảo đảm mọi response là bản mới nhất. Cần nêu rõ **khi nào bản cũ còn được phép dùng**. Nếu không có yêu cầu nghiệp vụ này, đơn giản hóa sang “cứ stale thì trả” là nguy hiểm.

## 2. Điều kiện quan trọng nhất: nghiệp vụ cho phép dữ liệu cũ đến đâu?

Không phải dữ liệu nào cũng có thể phục vụ stale. Hãy phân loại theo **tác hại của một quyết định dựa trên dữ liệu cũ**, thay vì chỉ theo thời gian nguồn phản hồi:

| Dữ liệu/đường đọc | Có thể dùng SWR? | Điều kiện hoặc cách thay thế |
| --- | --- | --- |
| Bài viết hướng dẫn, mô tả sản phẩm | Thường có | Chấp nhận nội dung cập nhật chậm trong một khoảng giới hạn |
| Số lượt xem, thống kê tổng hợp | Thường có | Hiển thị “cập nhật gần đây”, không dùng làm quyết định giao dịch |
| Danh mục sản phẩm không nhạy cảm | Có thể | Định nghĩa mức stale, invalidation khi thay đổi quan trọng |
| Giá chỉ để tham khảo trên trang | Có điều kiện | Thông báo tính tham khảo; **Checkout** vẫn kiểm tra giá tại Pricing có thẩm quyền |
| Giá chốt đơn và thuế phải tính | Không dựa trên bản SWR | Kiểm tra và tính bằng nguồn có bảo đảm đúng tại thời điểm quyết định |
| Tồn kho để đặt giữ hàng | Không dựa trên bản SWR | Thao tác giữ chỗ nguyên tử tại nguồn Inventory |
| Số dư để chuyển tiền | Không | Giao dịch/ledger nguồn có thẩm quyền |
| Quyền truy cập vừa bị thu hồi | Thường không thể chấp nhận stale | Quyết định quyền theo chính sách bảo mật và nguồn có thẩm quyền |
| Trạng thái bảo trì/an toàn cần hiệu lực tức thì | Thường không | Cơ chế phát hiện/điều khiển có bảo đảm phù hợp |

Ví dụ trang bán hàng có thể hiển thị “còn 5 sản phẩm” với độ trễ ngắn, nhưng request đặt hàng **không được dùng con số đó để trừ tồn kho**. Ngược lại, không nên trả phiên bản quyền cũ khi quyền truy cập đã bị thu hồi theo yêu cầu có hiệu lực ngay.

### Viết hợp đồng stale có thể kiểm chứng

Thay vì ghi “dùng cache cho nhanh”, hãy phát biểu cụ thể:

> “Dữ liệu mô tả sản phẩm được phép trả bản đã qua ngưỡng refresh trong tối đa 5 phút tính từ **lần tải nguồn thành công**, miễn là không có sự kiện invalidation bắt buộc. Khi vượt mốc cứng, không trả bản cũ dù Catalog đang lỗi.”

Hợp đồng như vậy cần thêm: phiên bản nguồn nào được coi là hợp lệ, đường đọc có được lấy từ read replica trễ hay không, điều kiện khi dữ liệu bị xóa và ai quyết định trường hợp ngoại lệ. **Tuổi entry kể từ lúc cache được ghi** không luôn bằng **độ cũ so với commit nguồn**.

## 3. Phân biệt fresh, stale hợp lệ và hết hạn cứng

Một mô hình dễ triển khai sử dụng hai mốc được tính từ một lần nạp thành công:

- **Soft TTL:** ngưỡng nên bắt đầu refresh, ví dụ 60 giây.
- **Hard TTL:** giới hạn cuối cùng để trả phiên bản hiện có, ví dụ 300 giây.

Giả sử tải dữ liệu hợp lệ lúc **10:00:00**:

| Thời điểm | Trạng thái | Hành vi |
| --- | --- | --- |
| 10:00:20 | Fresh | Trả cache bình thường; không cần refresh |
| 10:01:01 | Qua soft, trước hard | Trả stale nếu hợp đồng cho phép và thử schedule một refresh |
| 10:01:02 | Refresh đang chạy | Các request khác tiếp tục trả stale; không mở thêm lượt tải trùng |
| 10:01:04 | Refresh thành công | Trả phiên bản mới cho lượt sau; tính soft/hard từ lần nạp mới theo chính sách |
| 10:04:59 nếu chưa refresh thành công | Qua soft, trước hard | Có thể trả stale trong giới hạn nghiệp vụ |
| 10:05:00 nếu chưa refresh thành công | Đến hard | **Không trả bản cũ**; miss/đọc nguồn theo hợp đồng |

```text
10:00                     10:01                           10:05
  |-------------------------|--------------------------------|
  | FRESH                   | STALE-ELIGIBLE                 | HARD-EXPIRED
  | Trả cache               | Trả bản cũ + 1 refresh         | Không trả bản cũ
```

Hai điều quan trọng:

1. **Refresh thất bại không được cập nhật `loadedAt` hoặc kéo dài `hardExpiresAt`** của bản cũ chỉ vì worker vừa thử truy vấn.
2. **Hard TTL là một giới hạn đã được định nghĩa**; nếu nghiệp vụ muốn mở rộng stale-if-error khi nguồn lỗi, phải ghi thành một chính sách/hạn cứng khác rõ ràng, không âm thầm thay đổi hợp đồng.

Một số hệ thống dùng **TTL vật lý** để xóa key khi hết hạn cứng, đồng thời lưu `softExpiresAt` trong value. Khi Redis đã xóa key vật lý, không còn bản stale để trả; muốn sử dụng stale-if-error ngoài TTL vật lý thì phải thiết kế một kho/ranh giới riêng, cân nhắc rủi ro và bảo mật.

## 4. SWR không đồng nghĩa với stale-if-error hoặc cache-aside thông thường

| Kỹ thuật | Điều xảy ra khi request tới | Khi nguồn lỗi | Mục tiêu chính |
| --- | --- | --- | --- |
| **Cache-aside với một TTL** | Hit thì trả; miss thì đọc nguồn | Miss có thể thất bại | Đơn giản, giảm các lần truy vấn lặp |
| **Stale-while-revalidate** | Qua soft nhưng chưa hard: trả bản cũ, làm mới nền | Có thể giữ bản cũ đến hard nếu hợp đồng cho phép | Giảm request phải chờ khi đến ngưỡng refresh |
| **Stale-if-error** | Khi tải mới bị lỗi, cho phép bản cũ trong cửa sổ lỗi đã định nghĩa | Trả bản cũ đến giới hạn được duyệt | Duy trì khả dụng khi nguồn lỗi |
| **Refresh-ahead** | Chủ động làm mới trước khi đến hạn, có thể theo dự báo/chu kỳ | Cần retry và backoff | Giảm miss của key nóng trước khi hết hard |
| **Single-flight/request coalescing** | Chỉ một hoặc ít lượt tải cho cùng key | Những request chờ có thể timeout cùng nhau | Chống nhiều lượt đọc nguồn cùng lúc |

SWR và single-flight thường được kết hợp, nhưng **không thay thế nhau**. SWR giảm số request *phải đợi* dữ liệu mới; nếu mỗi request nhìn thấy stale đều mở một refresh, database vẫn chịu stampede. Single-flight giảm lượt tải song song nhưng nếu cache đã mất entry, những request khác vẫn có thể phải **chờ** worker tải.

## 5. Thiết kế luồng đọc theo trạng thái

Một envelope cho mỗi key có thể chứa:

```text
CachedEnvelope<T>
  value
  sourceVersion              // nếu nguồn có phiên bản có thứ tự
  loadedAt                   // lần tải nguồn thành công
  softExpiresAt
  hardExpiresAt
  businessValidUntil         // nếu có hạn nghiệp vụ tuyệt đối
```

Đường đọc phải quyết định theo **ngữ cảnh nghiệp vụ**:

```mermaid
flowchart TD
    A[GET key] --> B{Có bản sao?}
    B -->|Không| L[Load đồng bộ có single-flight]
    B -->|Có| V{Bị invalidation bắt buộc / hết hiệu lực nghiệp vụ?}
    V -->|Có| L
    V -->|Không| H{Đến hardExpiresAt?}
    H -->|Có| L
    H -->|Không| S{Đến softExpiresAt?}
    S -->|Không| F[Trả bản fresh]
    S -->|Có| P{Nghiệp vụ cho phép stale?}
    P -->|Có| R[Trả stale; schedule 1 refresh]
    P -->|Không| L
    L --> N{Nguồn trả bản hợp lệ?}
    N -->|Có| U[Cache có kiểm soát; trả bản mới]
    N -->|Không| E[Trả lỗi/fallback đã duyệt; không tự dùng bản quá hard]
```

Đây là logic **tại điểm đọc**. Trường hợp đã bị invalidation bắt buộc khác với “tuổi entry đã qua soft”: một bản đã biết không hợp lệ **không nên được phục vụ như stale hợp lệ** chỉ để đạt p99 tốt.

### Pseudocode độc lập provider

```text
get(key, policy):
    e = cache.get(key)
    now = authoritativeClock.now()

    if e == null:
        return singleFlightLoadAndStore(key, policy)

    if policy.mustInvalidate(e) or now >= effectiveHardDeadline(e):
        return singleFlightLoadAndStore(key, policy)

    if now < e.softExpiresAt:
        return e.value

    if !policy.mayServeStale(key, e):
        return singleFlightLoadAndStore(key, policy)

    scheduleRefreshOnce(key, e.sourceVersion, withBackoff=true)
    return e.value

onRefreshSuccess(key, result):
    validate(result)   # quyền, source version, nguồn đủ mới
    candidate = envelope(
        result,
        loadedAt = now(),
        softExpiresAt = now() + softTtl,
        hardExpiresAt = min(now() + hardTtl, businessValidUntil(result))
    )
    conditionalPutIfCurrentGenerationAndVersion(key, candidate)

onRefreshFailure(key, cause):
    recordFailureAndBackoff(key, cause)
    # KHÔNG thay loadedAt/hardExpiresAt của entry cũ
```

Đây là **pseudocode thiết kế**, không phải chương trình đã đủ mọi cơ chế đồng thời. Khi triển khai cần quyết định riêng cho entry **không tìm thấy**, dữ liệu bị xóa, ghi cache thất bại, phiên bản nguồn không tăng, kiểm soát deadline, giới hạn bộ nhớ và hủy refresh khi process dừng.

## 6. Một refresh theo key: single-flight là bắt buộc khi key nóng

Nếu 2.000 request đồng thời đọc key qua soft TTL, tác dụng mong muốn là:

```text
Request 1 ─┐
Request 2 ─┼──> cache stale ──> trả ngay
Request N ─┘
                |
                +-- chỉ một refresh(key) đang chạy
                        |
                        +--> nguồn dữ liệu
                        +--> cập nhật cache an toàn
```

Phải có một trạng thái **in-flight refresh theo key**:

- Khi chưa có refresh, request đầu tiên trở thành người kích hoạt.
- Khi đã có refresh, request tiếp theo không tạo công việc thứ hai; chúng vẫn có thể dùng bản stale nếu còn hợp lệ.
- Khi refresh thành công hoặc lỗi, gỡ trạng thái in-flight và cập nhật retry/backoff phù hợp.
- Nếu refresh bị treo, cần timeout hoặc cơ chế phục hồi để không giữ trạng thái *refresh đang chạy* mãi.
- Nếu có nhiều key, cần **giới hạn tổng concurrency và kích thước queue** để một đợt soft expiry không khiến mọi key cùng tải nguồn.

**Single-flight local chỉ có hiệu lực trong một JVM.** Khi hệ thống chạy A, B, C cùng dùng Redis, mỗi instance có thể tự tạo một refresh cho cùng key. Điều đó vẫn tốt hơn hàng nghìn refresh, nhưng không bảo đảm chỉ một refresh **toàn cụm**.

### Khi cache đã hard-expired thì sao?

SWR chỉ giúp khi còn một bản sao được phép phục vụ. Nếu key chưa từng được nạp, bị eviction do thiếu bộ nhớ, đã qua hard TTL hoặc bị invalidation bắt buộc, **không có bản stale hợp lệ** để trả. Request phải chờ một đường tải có kiểm soát, chuyển sang fallback được nghiệp vụ phê duyệt hoặc trả lỗi.

Sử dụng single-flight, timeout, admission, prefetch có chọn lọc và backpressure vẫn quan trọng ở đường này. Không được “cứu latency” bằng cách trả bản cũ trái chính sách.

## 7. Caffeine: refreshAfterWrite giúp giảm chờ ở lượt đọc

Caffeine là cache trong JVM. Với `LoadingCache` có loader, `refreshAfterWrite` có thể làm entry đủ điều kiện refresh sau một khoảng thời gian kể từ lúc được ghi; khi được truy cập, việc refresh có thể chạy bất đồng bộ để lượt đọc hiện tại nhận value đang có.

Một ví dụ tối giản:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(30_000)
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build(key -> productRepository.load(key.tenantId(), key.productId()));

ProductView view = cache.get(new ProductKey("tenant-9", 42L));
```

Trong ví dụ, `ProductKey` và `ProductView` là kiểu của ứng dụng. Sự khác nhau giữa hai cấu hình:

- `refreshAfterWrite(60 giây)`: khi entry đủ tuổi và có **lượt truy cập**, nó đủ điều kiện làm mới; không có cam kết mọi entry tự refresh đúng giây thứ 60.
- `expireAfterWrite(5 phút)`: giới hạn tuổi entry theo chính sách expiration của Caffeine kể từ lần ghi tương ứng; sau khi hết hạn, đường đọc không tiếp tục coi bản đó là hit.
- `maximumSize`: giới hạn số entry, nhưng **không** phải byte RAM; eviction có thể loại key trước hard expiry.
- `recordStats`: hỗ trợ hit/miss/load/eviction; không tự cho biết value có lệch version nguồn hay không.

**Cần kiểm chứng phiên bản và hợp đồng stale thật:** Caffeine giữ bản cũ khi refresh đang chạy hoặc refresh thất bại trong phạm vi cấu hình, nhưng **không tự biết** rằng Pricing vừa thu hồi giá trị, rằng quyền đọc đã bị thay đổi, hoặc rằng replica trả sourceVersion thấp hơn. Với dữ liệu quan trọng, hãy đặt kiểm tra nghiệp vụ/phiên bản **ngoài** hoặc **bên trong loader** phù hợp và dùng invalidation khi nguồn commit.

### Không dùng expireAfterAccess để đặt tuổi cứng

`expireAfterAccess` đếm lại thời hạn sau mỗi lần truy cập. Một key nóng có thể được đọc liên tục và tồn tại lâu hơn nhiều so với tuổi dữ liệu cho phép nếu chỉ có expiration trượt. Khi nghiệp vụ nói “mỗi bản nạp tối đa 5 phút”, phải dùng cơ chế theo thời điểm ghi/lần tải thành công hoặc metadata deadline riêng; không chỉ thay `expireAfterWrite` bằng `expireAfterAccess`.

### Lưu ý với Spring Cache + Caffeine

Spring `@Cacheable` có thể làm việc với Caffeine thông qua `CacheManager`, nhưng không tự suy ra soft/hard TTL từ annotation. Để dùng refresh semantics của Caffeine một cách đầy đủ, phải xác nhận cấu hình có **CacheLoader thích hợp** và cách Spring adapter truy cập loading cache. Nếu chỉ đặt một Caffeine cache không có loader và dùng `@Cacheable` để nạp method, đừng mặc định refreshAfterWrite sẽ thực hiện bất đồng bộ đúng như mong muốn.

## 8. Redis: lưu envelope và điều phối refresh giữa nhiều instance

Redis hỗ trợ TTL **vật lý** cho key như `SET ... EX` hoặc `PEXPIRE`. Với SWR tự thiết kế, một cách triển khai là lưu metadata mềm/cứng trong value, rồi đặt thời hạn cứng ở Redis.

```json
{
  "value": {
    "productId": 42,
    "name": "Balo du lịch",
    "price": 320000
  },
  "sourceVersion": 29,
  "loadedAtEpochMs": 1790000000000,
  "softExpiresAtEpochMs": 1790000060000,
  "hardExpiresAtEpochMs": 1790000300000
}
```

Khi tải nguồn thành công, có thể ghi:

```redis
SET catalog:v3:t9:42 "<serialized-envelope>" EX 300
```

**Đây là ví dụ cú pháp và hình thức value**, không phải thao tác có sẵn để Redis tự chạy refresh. Ứng dụng cần:

1. `GET` key; nếu miss hoặc đã qua deadline cứng, không trả bản cũ.
2. Nếu entry chưa đến soft, trả ngay.
3. Nếu qua soft nhưng chưa hard và nghiệp vụ cho phép, trả stale rồi kích hoạt refresh có điều phối.
4. Khi refresh thành công, kiểm tra phiên bản/generation, ghi value mới và TTL mới trong một quy trình phù hợp.
5. Nếu refresh lỗi, **không chạy `EXPIRE` để kéo dài TTL** cho bản cũ.

Phải cân nhắc việc đồng hồ khác nhau giữa các instance, thời gian serialize/truyền mạng và Redis expiry. Khi cần một **hard deadline tuyệt đối**, ứng dụng nên kiểm tra timestamp của envelope bên cạnh TTL provider. Với nguồn không có version đáng tin cậy, không được coi `loadedAtEpochMs` mới là bằng chứng value đã theo kịp commit.

### Redis lease chỉ giảm refresh trùng, không quyết định tính đúng

Một cách điều phối là chỉ một instance giành quyền refresh qua key khóa:

```redis
SET refresh-lock:catalog:t9:42 "<random-owner-token>" NX PX 5000
```

Các instance không giành được khóa có thể **tiếp tục trả stale hợp lệ**; không mở thêm refresh. Sau khi refresh hoàn tất, owner phải release khóa bằng **compare-and-delete nguyên tử** để không xóa khóa của worker mới nếu lease cũ hết hạn.

Nhưng:

- TTL 5 giây chỉ giới hạn lease; worker bị pause 10 giây có thể tiếp tục tải rồi `SET` value cũ sau khi instance khác đã refresh.
- Gia hạn khóa giúp giảm xác suất hết lease, không ngăn hoàn toàn worker stale do pause/network partition.
- Nguồn mới commit và phát invalidation có thể xảy ra trong lúc refresh; lock refresh **không phải** lock giao dịch với database.
- Redis failover/replication có thể ảnh hưởng trạng thái lock; phải xác định failure model và không tuyên bố “chỉ một worker toàn cụm” vô điều kiện.

Vì thế, quyền ghi value khi refresh phải được kiểm tra bằng **sourceVersion, generation hoặc fencing ở nơi nhận ghi** theo mức nhất quán yêu cầu; không chỉ dựa trên việc worker từng lấy được lock.

## 9. Spring Cache: khi nào cần lớp orchestration riêng?

Spring Cache abstraction đơn giản hóa `@Cacheable`, `@CacheEvict`, `@CachePut` và `CacheManager`. Nhưng annotation `@Cacheable` thông thường không tự mang ngữ nghĩa:

> “Nếu quá soft TTL nhưng chưa quá hard TTL, hãy trả bản cũ ngay, sau đó schedule một background refresh có giới hạn, retry/backoff và chống nạp lùi version.”

Nếu cần chính sách ấy cho Redis nhiều instance hoặc cho những endpoint có hợp đồng stale khác nhau, một **service orchestration tường minh** thường dễ kiểm soát hơn:

```java
@Service
public class CatalogFacade {
    private final StaleAwareCatalogCache cache;
    private final CatalogRepository repository;
    private final RefreshScheduler refreshScheduler;

    public CatalogFacade(
            StaleAwareCatalogCache cache,
            CatalogRepository repository,
            RefreshScheduler refreshScheduler) {
        this.cache = cache;
        this.repository = repository;
        this.refreshScheduler = refreshScheduler;
    }

    public ProductView getDetail(ProductKey key) {
        CachedProduct entry = cache.get(key);
        Instant now = Instant.now();

        if (entry == null || entry.isHardExpired(now)
                || entry.isInvalidated()) {
            return refreshScheduler.loadRequired(key, repository);
        }

        if (entry.isSoftExpired(now)) {
            refreshScheduler.scheduleOnce(key, entry.sourceVersion(),
                                         repository);
            return entry.value(); // chỉ dùng với endpoint cho phép stale
        }
        return entry.value();
    }
}
```

Các interface `StaleAwareCatalogCache`, `CatalogRepository`, `RefreshScheduler`, `ProductKey`, `CachedProduct` là abstraction giả định; ví dụ chỉ thể hiện **vị trí đặt các quyết định**, không phải ứng dụng chạy độc lập. Triển khai thực tế phải:

- Phân biệt endpoint **được phép stale** với endpoint bắt buộc dữ liệu mới/nguồn có thẩm quyền; đoạn code trên chỉ dành cho nhánh được phép.
- Cho `loadRequired` dùng single-flight và timeout, không trả bản đã hard-expired khi nguồn lỗi trái hợp đồng.
- Bảo đảm `scheduleOnce` chỉ một công việc có giới hạn theo key và không mở queue vô hạn.
- Kiểm soát ghi refresh theo version/generation, tránh worker cũ ghi đè.
- Có TTL/eviction/admission theo provider, không cache tất cả query hay response quá lớn.
- Thiết kế khi process restart: task refresh trong RAM có thể mất; một request mới phải có thể kích hoạt lại.

Nếu dùng `@Async` để schedule, phải hiểu transaction context và proxy boundary; chạy method bất đồng bộ trong cùng class không mặc nhiên đi qua Spring proxy. Không nên tạo thread không giới hạn theo request.

## 10. Sự kiện invalidation có quyền ưu tiên hơn bản stale

SWR dựa trên giả thiết **bản cũ vẫn được phép phục vụ trong một cửa sổ tuổi**. Một thay đổi ở nguồn có thể phá giả thiết đó.

Giả sử:

1. Cache chứa `product42.version=18`, chưa quá hard.
2. Reader R nhận entry cũ, bắt đầu refresh.
3. Writer cập nhật tên/giá ở database và commit `version=19`.
4. Invalidator xóa key hoặc chuyển namespace generation.
5. R hoàn thành việc đọc **version=18** và cố `SET` cache trở lại.

Nếu R không kiểm tra version/generation, cache có thể bị nạp lại bản cũ **sau invalidation**.

```mermaid
sequenceDiagram
    participant R as Refresh R
    participant D as Nguồn chuẩn
    participant W as Writer
    participant C as Cache
    R->>D: SELECT product42
    D-->>R: v18
    Note over R: Delay trước khi put
    W->>D: UPDATE + COMMIT v19
    W->>C: EVICT key / bump generation
    R->>C: SET key=v18 (nếu thiếu kiểm soát)
    Note over C: Stale refill race
```

### Cách giảm rủi ro

| Cơ chế | Lợi ích | Giới hạn |
| --- | --- | --- |
| **Source version** trong cache | Phân biệt v18 và v19 | Không biết v19 nếu key vừa bị evict và không có watermark khác |
| **Compare-and-set tại cache** | Tránh ghi đè value mới hơn đang tồn tại | Không đủ nếu key trống sau invalidation |
| **Minimum-version marker/tombstone** | Giữ mốc tối thiểu mà refill phải đạt | Marker cần TTL/độ bền và atomicity phù hợp |
| **Namespace generation** | Loader cũ chỉ put vào key thế hệ cũ | Reader mới phải lấy con trỏ thế hệ đúng; không để pointer quay lùi |
| **Đọc nguồn có thẩm quyền** | Tránh bản replica quá cũ khi cần version mới | Tăng tải/latency, cần quy tắc timeout |
| **Bỏ cache ở quyết định quan trọng** | Không chốt nghiệp vụ bằng bản có thể stale | Không còn lợi ích cache ở đúng quyết định ấy |

Với `@CacheEvict`, đảm bảo invalidation xảy ra **sau commit** hoặc qua outbox/CDC theo hợp đồng. Lệnh evict chỉ xóa bản sao ở provider nhận lệnh, không tự đồng bộ mọi Caffeine instance. **SWR không thay thế chiến lược invalidation**.

## 11. Nếu nguồn bị lỗi liên tục, cần hành vi rõ ở từng mốc

Giả sử nguồn Catalog bắt đầu timeout lúc 10:01, trong khi entry được nạp lúc 10:00 và hard deadline là 10:05.

| Trạng thái | Nguồn gặp lỗi | Cách xử lý phù hợp với hợp đồng SWR |
| --- | --- | --- |
| Cache fresh | Lỗi | Có thể trả cache mà không cần thử nguồn |
| Qua soft, chưa hard | Lỗi tạm thời | Có thể trả stale và retry refresh **có backoff** |
| Qua hard | Lỗi kéo dài | Không trả bản quá hard; chuyển fallback được duyệt hoặc trả lỗi |
| Key bị invalidation bắt buộc | Lỗi | Không tái sử dụng bản đã bị tuyên bố không hợp lệ |
| Key chưa từng được nạp | Lỗi | Không có stale để dùng; trả lỗi/fallback khác |
| Cache store mất kết nối | Nguồn có thể đọc | Load nguồn có giới hạn hoặc fail theo hợp đồng |

### Quy tắc retry

Nếu một key đã qua soft TTL và mỗi request đều thử refresh, chỉ riêng lỗi nguồn có thể gây retry storm. Hãy duy trì `nextRefreshAttemptAt` **tách khỏi** `loadedAt` và `hardExpiresAt`:

```text
onRefreshFailure(key):
    attempts += 1
    nextAttemptAt = now + boundedExponentialBackoffWithJitter(attempts)
    # Giữ nguyên loadedAt / hardExpiresAt của value cũ.

onRequestForSoftExpiredEntry(key):
    if refreshNotInFlight and now >= nextAttemptAt:
        scheduleOneRefresh(key)
    if now < hardExpiresAt and policyAllowsStale:
        serveStale()
    else:
        loadOrFailAccordingToContract()
```

Backoff giúp bảo vệ nguồn đang lỗi, nhưng **không cho phép vượt hard deadline**. Nếu API có cơ chế stale-if-error riêng sau hard, thời hạn và trường hợp sử dụng phải được ghi rõ bởi chủ dữ liệu; đừng để retry tự động quyết định chính sách dữ liệu.

## 12. Giảm dồn tải trên toàn hệ thống, không chỉ một key

SWR có thể biến một lần cache miss đồng bộ thành refresh nền, nhưng cũng có thể **chuyển cơn bão từ hard expiry sang soft expiry** nếu nhiều key đến mốc cùng lúc.

Các biện pháp nên kết hợp:

1. **Single-flight theo key:** gộp nhiều request cùng key trong JVM, và nếu cần giữa các instance.
2. **Global concurrency limit:** đặt trần tổng tác vụ refresh trên mỗi instance và/hoặc toàn hệ thống.
3. **Queue bounded:** khi queue đầy, có thể bỏ qua refresh của entry còn stale hợp lệ; không bỏ qua các thao tác nghiệp vụ quan trọng.
4. **TTL jitter:** phân tán thời điểm đủ điều kiện refresh/hết hạn trong giới hạn nghiệp vụ.
5. **Admission:** chỉ giữ key có khả năng được đọc lại, hạn chế kết quả tìm kiếm một lần hoặc response quá lớn.
6. **Warm-up có chọn lọc:** trước một đợt deploy hoặc chuyển cache generation, chỉ nạp key hot dự đoán có nhu cầu thật.
7. **Circuit breaker/backoff:** khi nguồn quá tải, hạn chế refresh nền; không liên tục thử lại ở mọi request.
8. **Theo dõi nguồn:** ưu tiên bảo vệ p95/p99 của API và năng lực database, không chỉ tăng cache hit ratio.

### Ví dụ tính ngân sách refresh

Có 12.000 key nóng và mỗi key có soft threshold khoảng 120 giây. Nếu tất cả key thường xuyên được đọc và refresh hoàn tất:

\[
\frac{12\,000}{120} \approx 100\ \text{refresh/giây}
\]

Nếu mỗi refresh mất 200 ms, số tác vụ đang chạy theo ước lượng trung bình là khoảng:

\[
100\ \text{refresh/giây} \times 0{,}2\ \text{s}
=20\ \text{tác vụ đồng thời}
\]

Con số trên chỉ để **sizing sơ bộ**. Khi khởi động lại đồng loạt, mọi key có thể hết soft TTL cùng thời điểm và tạo đỉnh cao hơn nhiều. Cần jitter, queue bounded, giới hạn QPS và thử tải thật. Nếu toàn cụm có nhiều instance refresh trùng key, 100 refresh/s theo số key duy nhất **không còn phản ánh** tổng truy vấn nguồn.

## 13. So sánh ba cách triển khai ở môi trường nhiều instance

| Cách | Cơ chế | Khi nào đáng dùng | Vấn đề còn lại |
| --- | --- | --- | --- |
| **Caffeine local + LoadingCache refresh** | Mỗi JVM tự refresh khi truy cập entry đủ tuổi | Mỗi instance có working set riêng, chấp nhận tải refresh trùng giữa instance | Không tự đồng bộ L1 giữa các JVM; GC pause/loader stale |
| **Redis value envelope + refresh coordinator** | Dùng chung value và metadata; lease/single-flight giúp gộp refresh | Nhiều instance cùng đọc key nóng, cần giảm tải nguồn | Lease hết hạn, failover, version/generation, thiết kế cleanup |
| **Caffeine L1 + Redis L2** | L1 hit nhanh, L2 chia sẻ dữ liệu, coordinator giữ refresh | Độ trễ nội bộ cần thấp và tải Redis lớn | Hai tầng có TTL/invalidation riêng; L1 cũ có thể che L2 mới |

Với cache hai tầng, **không đủ** chỉ refresh Redis. Nếu Caffeine L1 còn entry cũ và được đọc trước Redis, người dùng vẫn thấy bản cũ. Để làm đúng hợp đồng:

- Cấu hình L1 TTL/refresh phù hợp với mức stale cho phép.
- Phát invalidation hoặc generation update tới L1 khi nguồn thay đổi.
- Kiểm tra sourceVersion của bản đang phục vụ khi nghiệp vụ có watermark.
- Khi instance mất pub/sub hoặc khởi động lại, đối soát version/generation với nguồn đáng tin cậy.
- Không để một entry ở L1 được gia hạn bằng việc đọc lại **bản stale từ L2** mà hệ thống không biết tuổi nguồn.

Đối với Redis Cluster, cân nhắc hash slot cho lock/value và hotspot của key rất nóng; đừng dồn mọi key vào cùng một slot chỉ để đơn giản hóa lock. Bản sao Redis replica cũng có replication lag; nếu đọc từ replica, một refresh “thành công” có thể thực ra lấy value cũ hơn bản đã được primary nhận.

## 14. Phân biệt tình huống bị xóa, không tồn tại và lỗi nguồn

Một response `404` từ nguồn có thể biểu thị **đối tượng đã bị xóa**, **đối tượng chưa tồn tại** hoặc **replica chưa kịp nhận bản mới**. Không nên coi tất cả trường hợp là một lỗi có thể dùng stale:

| Kết quả khi refresh | Ý nghĩa có thể | Hành động cần cân nhắc |
| --- | --- | --- |
| Đọc version mới hợp lệ | Nguồn đã cập nhật | Ghi cache có kiểm soát, đặt mốc mới |
| Timeout/5xx | Không biết dữ liệu mới là gì | Có thể giữ stale trước hard, retry với backoff |
| 404 từ nguồn có thẩm quyền | Đối tượng không tồn tại hoặc đã xóa | Invalidate value cũ, dùng tombstone/negative cache theo hợp đồng |
| 404 từ replica trễ | Chưa đủ chứng cứ đối tượng đã bị xóa | Kiểm tra nguồn đáng tin cậy trước khi thay bản đang có |
| Version đọc được thấp hơn mốc yêu cầu | Nguồn đọc đang trễ hoặc dữ liệu không đúng snapshot | Không ghi lùi cache; đợi/đổi nguồn có giới hạn |
| Lỗi phân quyền hoặc thu hồi quyền | Bản sao trước đây không còn được phép dùng | Không dùng stale để vượt qua quyết định quyền |

**Negative caching** cần TTL, key và invalidation riêng: có thể cache `NOT_FOUND` để tránh truy vấn lặp, nhưng không cache lỗi nguồn thành `NOT_FOUND`, và phải xóa negative entry khi dữ liệu được tạo. SWR với value đã bị xóa cần được thiết kế thận trọng vì “trả bản cũ cho đến hard” có thể là hành vi sai.

## 15. Đánh đổi độ trễ, độ mới và dung lượng

SWR đem lại lợi ích rõ ở p99 của request được trả stale, nhưng người dùng có thể nhận bản không mới nhất. Đồng thời, giữ entry stale đủ lâu để refresh có cơ hội hoàn tất cũng **chiếm bộ nhớ**.

| Lựa chọn | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Soft TTL ngắn | Chủ động làm mới thường xuyên | Tăng QPS/CPU nguồn và số tác vụ refresh |
| Soft TTL dài | Ít refresh nền | Dữ liệu ở cache có thể lâu được cập nhật nếu thiếu invalidation |
| Hard TTL dài | Duy trì khả dụng khi nguồn lỗi ngắn | Mở rộng tuổi tối đa của bản được phép phục vụ; chiếm RAM lâu |
| Hard TTL ngắn | Giảm cửa sổ stale theo tuổi entry | Cache miss/timeout và stampede dễ xuất hiện hơn |
| Giữ stale ở L1 và L2 | Hit nhanh kể cả khi Redis/network chậm | Dễ có hai bản stale với độ tuổi khác nhau; khó invalidation |
| Refresh rất mạnh | Bản cache thường được cập nhật sớm | Nguy cơ làm nguồn quá tải, nhất là lúc một loạt key soft-expire |

**Không có TTL “tối ưu chung”.** Chính sách phải phụ thuộc độ trễ nguồn, tần suất cập nhật, hit distribution, mức chấp nhận stale và giới hạn bộ nhớ theo tenant/cache name. Một value 20 MiB ít được đọc lại có thể không đáng giữ để phục vụ stale, dù truy vấn nguồn rất đắt.

Điều quan trọng nữa: hard TTL theo tuổi lần tải thành công **không tự chứng minh dữ liệu so với nguồn chỉ trễ tối đa hard TTL**. Nếu nạp từ replica cũ hoặc event invalidation bị mất, entry vừa refresh vẫn có thể là bản thấp hơn sourceVersion hợp lệ. Với SLO độ mới thực sự, nên đo version mismatch và commit-to-invalidation lag.

## 16. Bảng lỗi và hành vi nên kiểm chứng

| Tình huống | Hành vi đường đọc mong muốn | Rủi ro nếu không xử lý |
| --- | --- | --- |
| Một hot key qua soft TTL | Trả stale hợp lệ, schedule một refresh | Mọi request tạo truy vấn nguồn |
| Refresh đang chạy | Request khác trả stale hợp lệ hoặc dùng shared future | Duplicate refresh/queue bùng nổ |
| Refresh thất bại | Backoff, giữ deadline cũ | TTL vô tình được gia hạn mãi |
| Đến hard TTL, nguồn lỗi | Fail theo chính sách hoặc fallback được phê duyệt | Phục vụ bản quá hard không giới hạn |
| Cache không có key lần đầu | Load có single-flight | “Stale” không tồn tại nhưng API vẫn giả có dữ liệu |
| Key bị invalidation bắt buộc | Không trả bản cũ bị loại theo hợp đồng | Dữ liệu sai vẫn xuất hiện để cải thiện latency |
| Reader refresh cũ bị pause | Worker cũ không ghi lùi value sau invalidation | Stale refill làm cache bị nhiễm lại |
| Redis lease hết hạn | Worker mới được phép nhận lease; sink vẫn bảo vệ version | Worker cũ ghi sau worker mới |
| Caffeine ở instance B còn cũ | Invalidation/generation hoặc TTL L1 bảo đảm hợp đồng | L1 hit cũ che Redis mới |
| Replay event sau commit | Xử lý lặp và thứ tự an toàn | Refresh payload cũ ghi đè payload mới |
| Replica chậm | Chỉ ghi cache nếu đạt version hợp lệ | “Refresh thành công” nhưng dữ liệu lùi |
| Burst nhiều key | Global concurrency cap, jitter, bounded queue | Refresh nền làm sập nguồn |

**Đọc stale là một lựa chọn nghiệp vụ có điều kiện, không phải đường thoát mặc định khi mọi biện pháp chống stampede thất bại.** Trong test, cần cả tình huống **được phép stale** và **bị cấm stale** để tránh chỉ tối ưu p99.

## 17. Quan sát và SLO phù hợp

Những metric nên có:

| Metric | Điều đo | Khi tăng bất thường |
| --- | --- | --- |
| `cache_fresh_hit_ratio` | Tỷ lệ request hit trước soft TTL | Thấp có thể do TTL mềm ngắn hoặc churn |
| `cache_stale_serve_ratio` | Tỷ lệ request được phục vụ trong cửa sổ SWR | Nguồn/refresh chậm, soft TTL quá ngắn hoặc lỗi kéo dài |
| `refresh_attempts/success/failure` | Số lần và kết quả làm mới | Retry storm, loader lỗi hoặc source version không đạt |
| `refresh_inflight` / `refresh_queue_depth` | Concurrency và hàng đợi làm mới | Thiếu capacity hoặc quá nhiều key mềm hết hạn |
| `refresh_coalesced_requests` | Bao nhiêu request không tạo thêm refresh | Hiệu quả single-flight theo key |
| `refresh_latency_p95/p99` | Tail latency của tải nền | Cửa sổ soft–hard có đủ dài không? |
| `hard_expiry_miss_total` | Request tới khi không còn stale được phép | Cần warm-up, giảm load latency hoặc chỉnh chính sách |
| `source_qps` / `source_latency_p95/p99` | Áp lực do refresh/miss lên nguồn | SWR có thực sự bảo vệ nguồn? |
| `stale_age_at_serve_ms` | Tuổi từ lần tải thành công của bản vừa trả | Có vượt hard deadline không? |
| `source_version_mismatch_rate` | Tỷ lệ mẫu cache có version thấp hơn nguồn chuẩn | Invalidation/race/replica lag |
| `commit_to_invalidation_lag_ms` | Trễ từ commit nguồn tới khi bản cũ không còn hợp lệ | Outbox/consumer/multi-instance gặp vấn đề |
| `cache_memory_used` / `eviction_rate` | Dung lượng giữ entry stale và churn | Hạn bộ nhớ, admission hoặc TTL chưa phù hợp |

**Tách hai loại độ cũ:**

- **Tuổi bản sao**: tính từ `loadedAt` của lần tải thành công.
- **Độ lệch so với nguồn chuẩn**: cần sourceVersion/timestamp commit đáng tin cậy hoặc đối soát mẫu.

Một entry vừa được nạp 2 giây trước vẫn có thể chứa version cũ do read replica trễ. Vì vậy không nên tuyên bố “dữ liệu không cũ quá 5 phút so với database” chỉ từ cấu hình Redis `EX 300`.

Khi theo dõi metric, không nên dùng toàn bộ key/productId/userId làm nhãn vì cardinality cao và nguy cơ lộ dữ liệu. Dùng cache name, nhóm tenant có giới hạn, lý do refresh và trace lấy mẫu.

### SLO minh họa

Một trang danh mục có thể chọn:

- `p99` latency đường đọc nằm dưới ngưỡng đo thực tế ở giai đoạn tải cao.
- Tỷ lệ refresh thành công và `p99 refresh latency` đủ để phần lớn key nóng được làm mới trước hard expiry.
- **Không trả entry đã quá hardExpiresAt** ở đường SWR.
- Độ trễ invalidation từ thay đổi nguồn nằm trong ngưỡng nghiệp vụ cho phép.
- Tỷ lệ version mismatch và cache-write-regression không vượt ngưỡng đã xác định.

Những ngưỡng cần được quyết định theo dữ liệu và trách nhiệm sản phẩm, không sao chép mặc định 60/300 giây từ ví dụ.

## 18. Kiểm thử bằng fault injection và workload thật

Để chứng minh SWR chống dồn tải, cần kiểm thử cả **tốc độ** và **tính đúng**:

1. **Hot key qua soft TTL:** tạo 2.000 request đồng thời, xác minh phần lớn nhận stale hợp lệ nhanh và chỉ một refresh trong phạm vi điều phối.
2. **Cold miss:** xóa key hoàn toàn rồi gửi 2.000 request; xác minh single-flight/giới hạn load và không trả stale không tồn tại.
3. **Hard expiry:** entry đạt hard deadline trong khi nguồn timeout; bảo đảm không trả bản quá hard.
4. **Refresh failure:** gây 5xx liên tục; kiểm tra retry backoff, `loadedAt` không thay đổi và nguồn không bị retry storm.
5. **Refresh rất chậm:** đặt delay dài hơn cửa sổ soft–hard; xác định request nào được trả stale, request nào phải chờ/lỗi.
6. **Reader refill race:** reader lấy v7, writer commit v8 và invalidation, reader put trễ; kiểm tra version/generation guard.
7. **Lease expiry:** worker A nhận refresh lease, pause quá TTL, B hoàn tất refresh, A tiếp tục; không ghi đè bản mới.
8. **Đảo thứ tự event:** nhận v9 trước v8; consumer không dùng value v8 để refresh lùi cache.
9. **Read replica lag:** replica v7, primary v8; refresh không được coi v7 là “mới hơn” khi cần v8.
10. **Caffeine nhiều instance:** A có v8, B còn v7; xác minh đường đọc tại B đáp ứng độ mới đã cam kết.
11. **TTL jitter và hàng loạt key:** làm ấm nhiều key cùng lúc rồi chờ qua soft; đo concurrency và source QPS.
12. **Queue quá tải:** chặn nguồn, làm đầy refresh queue; hệ thống không cấp thread vô hạn hoặc làm cạn RAM.
13. **Invalidation bắt buộc:** tạo event xóa/thu hồi thông tin; endpoint không lợi dụng SWR để trả bản đã bị loại.
14. **Ngữ cảnh quyền khác nhau:** tenant/user khác không thể đọc nhầm bản cũ do cache key thiếu thành phần phân biệt.
15. **Eviction trước hard:** đưa nhiều key lạnh làm key nóng bị evict; kiểm tra đường cold miss được xử lý đúng.

### Bài test minh họa

```text
Given:
    key product42 = version 7
    loadedAt = 10:00:00
    softExpiresAt = 10:01:00
    hardExpiresAt = 10:05:00
    staleAllowed = true
When:
    At 10:01:30, 1000 requests GET product42 concurrently
Then:
    All served responses must pass policy and be version >= requiredFloor
    Requests may receive version 7 inside the allowed stale window
    Refresh attempts for the same key are coalesced within scope
    loadedAt/hardExpiresAt are not advanced by a failed refresh
    At or after 10:05:00, no response may serve that old envelope
```

Một test riêng phải chặn refresh R ở giữa **read source** và **put cache**, cho writer commit version 8 rồi invalidate trước khi R tiếp tục. Nếu chỉ kiểm tra request tuần tự trong trường hợp thành công, sẽ bỏ sót race quan trọng nhất.

## 19. Bài tập thực hành: danh mục đang bị dồn tải

Một Product API chạy bốn instance Java, mỗi instance dùng Caffeine L1, Redis L2 dùng chung. Catalog database là nguồn chuẩn; một read replica có thể trễ tới 10 giây. Một sản phẩm hot nhận **3.000 request/giây**. Thời gian tải dữ liệu từ Catalog p95 là **300 ms**. Đối với **mô tả sản phẩm**, nghiệp vụ cho phép stale trước hard TTL 5 phút, với soft TTL 60 giây. **Giá chốt đơn** và **quyền truy cập** không được dùng stale.

**Yêu cầu:**

1. Mô tả cache stampede nếu tất cả request cùng miss một key hot. Ước lượng số lượt tải đồng thời không có coalescing theo công thức `RPS × latency` và giải thích giới hạn ước lượng.
2. Vẽ luồng stale-while-revalidate: request nào nhận bản cũ, request nào schedule refresh và khi nào bản mới có hiệu lực.
3. Thiết kế `CachedEnvelope` với `sourceVersion`, `softExpiresAt`, `hardExpiresAt` và điều kiện hết hiệu lực nghiệp vụ.
4. Với 4 instance, **single-flight Caffeine local** có bảo đảm chỉ một refresh toàn cụm không? Nếu không, chọn cách điều phối Redis phù hợp và nói rõ giới hạn lease.
5. Nếu refresh lỗi liên tục trong 6 phút, mô tả response tại phút thứ 2, phút thứ 4 và sau phút thứ 5 khi không có lần nạp thành công mới.
6. Nếu writer commit version 8 và evict Redis, nhưng reader R đang giữ bản v7 rồi put sau evict, hãy đề xuất hai biện pháp ngăn ghi lùi.
7. Nếu refresh lấy v7 từ replica sau khi primary đã commit v8, vì sao việc đặt lại TTL từ lần refresh vừa hoàn tất không chứng minh dữ liệu mới?
8. Cho biết tại sao endpoint Checkout và API quyết định quyền không được dùng cùng chính sách stale với trang danh mục.
9. Lập bộ metric tối thiểu gồm stale serve ratio, refresh coalescing, hard expiry miss, origin QPS/p99, version mismatch và bộ nhớ L1/L2.
10. Tạo kịch bản test mô phỏng 10.000 key đồng loạt qua soft TTL; đề xuất global concurrency limit, retry backoff và TTL jitter.

**Gợi ý tính toán:** `3.000 request/giây × 0,3 giây ≈ 900` lượt tải đồng thời nếu mọi request đều tự truy cập nguồn trong mô hình dòng ổn định đơn giản. SWR + single-flight có thể giảm rất mạnh số lượt tải cho **key đang còn bản stale hợp lệ**, nhưng không giải quyết hoàn toàn cold miss, nguồn replica trễ hoặc invalidation sau commit.

## 20. Checklist thiết kế trước khi triển khai

- [ ] Đã xác định endpoint/loại dữ liệu nào được phép stale và những quyết định nào bắt buộc đọc nguồn đủ mới.
- [ ] Có soft TTL, hard TTL và mốc hiệu lực nghiệp vụ tách biệt; refresh thất bại không kéo dài hard TTL.
- [ ] Phân biệt cache miss, soft-expired, hard-expired, invalidation bắt buộc và negative entry.
- [ ] SWR chỉ trả stale khi **bản hiện có vẫn được phép dùng** theo chính sách và watermark phiên bản.
- [ ] Single-flight giới hạn refresh theo key, có timeout, backoff, bounded queue và tổng concurrency limit.
- [ ] Nếu nhiều instance, đã xác định phạm vi coalescing và giới hạn thực tế của Redis lease.
- [ ] Refresh cũ không ghi lùi version sau khi writer commit/invalidate; có guard/generation đáng tin cậy.
- [ ] Caffeine `refreshAfterWrite` và `expireAfterWrite` được cấu hình/kiểm thử với loader thích hợp.
- [ ] Redis TTL vật lý đi cùng metadata soft/hard nếu dùng custom SWR, không gia hạn TTL khi refresh lỗi.
- [ ] Spring Cache abstraction không bị hiểu nhầm là đã tự có stale-while-revalidate phức tạp.
- [ ] L1/L2, Redis Cluster, replica lag và cache key theo tenant/quyền đều đã được tính đến.
- [ ] Có TTL jitter, admission, warm-up có chọn lọc và kiểm soát bộ nhớ để ngăn dồn tải diện rộng.
- [ ] Đã kiểm tra timeout, nguồn lỗi kéo dài, hard expiry, failover, cold miss và invalidation bắt buộc.
- [ ] Theo dõi fresh hit, stale serve, refresh latency/failure, source QPS, API p95/p99, version mismatch, invalidation lag và memory.

## Kết luận

**Phục vụ bản cũ trong khi làm mới** là một cách giảm cache stampede hiệu quả khi **nghiệp vụ cho phép độ trễ cập nhật có giới hạn**: request đọc nhanh từ bản sao còn hợp lệ trong cửa sổ stale, còn một tác vụ nền làm mới dữ liệu theo key. Nhưng SWR không tự bảo đảm tính đúng khi nguồn thay đổi, cũng không thay thế hard expiration, invalidation, kiểm soát phiên bản và transaction của nguồn chuẩn. Kết hợp soft/hard TTL, single-flight, backoff, Caffeine/Redis/Spring Cache có cấu hình đúng và kiểm thử race giúp giảm độ trễ, giảm tải nguồn trong khi vẫn kiểm soát độ mới, độ bền và dung lượng cache.
