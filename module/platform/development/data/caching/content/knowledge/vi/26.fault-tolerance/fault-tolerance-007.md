# Phục vụ bản cũ khi lỗi với giới hạn nghiệp vụ rõ ràng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **dữ liệu còn mới**, **đã quá mốc làm mới mềm**, **được phép phục vụ cũ khi có lỗi** và **đã vượt hạn dùng cứng**.
- Xác định vì sao `serve stale on error` là **quyết định nghiệp vụ có điều kiện**, không phải một câu lệnh `catch (Exception) { return cache; }`.
- Phân loại lỗi transient (timeout, quá tải, mất kết nối) với kết quả nghiệp vụ có thẩm quyền (NOT_FOUND, bị thu hồi, hết hiệu lực, không đủ tồn kho).
- Thiết kế chính sách freshness gồm `softRefreshAt`, `hardExpiresAt`, `businessValidUntil`, `requiredVersion`, tenant và authorization scope.
- So sánh **stale-if-error**, **stale-while-revalidate**, Caffeine `refreshAfterWrite`, Redis TTL và HTTP `Cache-Control: stale-if-error`.
- Bảo vệ nguồn khi cache/supplier lỗi bằng single-flight, timeout, bounded retry, bulkhead, circuit breaker, backpressure và giới hạn stale.
- Triển khai một read coordinator trong Java/Spring với Caffeine/Redis, có phân biệt fail-open/fail-closed theo đường đọc; kiểm thử race, failover, replica lag và version guard.
- Đo stale serve rate, độ tuổi bản sao, tỷ lệ từ chối vì hard deadline/quyền, cache outage, source p99 và tác động đến độ chính xác nghiệp vụ.

## 1. Stale fallback giúp chịu lỗi, nhưng không thể miễn trừ tính đúng

Trong module **DATA_CACHING**, cache được thiết kế để giảm độ trễ và tải nguồn, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**. Caffeine trong JVM, Redis dùng chung và Spring Cache có thể tăng khả dụng khi nguồn dữ liệu bị chậm hoặc tạm mất kết nối. Nhưng nếu mọi dữ liệu cũ đều được trả một cách vô điều kiện, hệ thống có thể chuyển từ “có lỗi tạm thời” thành “đưa ra quyết định sai”.

Ví dụ một Catalog API:

```text
10:00:00  Database trả mô tả sản phẩm version 17.
10:00:01  Caffeine/Redis lưu snapshot version 17.
10:02:00  Database gặp timeout, request cần xem mô tả.
10:02:01  API có thể trả v17 nếu policy cho phép stale tối đa 5 phút.
```

Nhưng đối với thao tác thanh toán:

```text
10:00:00  Cache hiển thị tồn kho = 1.
10:00:30  Người khác reserve sản phẩm cuối.
10:02:00  Inventory source timeout.
10:02:01  Không được xác nhận đơn mới chỉ vì cache vẫn báo 1.
```

**Nguyên tắc trung tâm:** bản cũ có thể được dùng để **hiển thị thông tin không mang cam kết**, nhưng mọi thao tác cần bất biến (reserve hàng, chốt giá, ghi nợ, cấp quyền) phải tuân theo quyết định của **nguồn có thẩm quyền** hoặc hợp đồng nhất quán cụ thể đã được chứng minh.

### Hai cách phản ứng với lỗi

| Đường xử lý | Khi source lỗi | Khi nào hợp lý? |
| --- | --- | --- |
| **Fail gracefully / serve stale** | Trả snapshot cũ, ghi nhận degraded và độ tuổi | Nội dung mô tả, đề xuất, thống kê tham khảo có ngân sách stale rõ |
| **Fail closed / no stale** | Từ chối, chờ/tra cứu trạng thái hoặc trả lỗi có kiểm soát | Xác nhận tồn kho, thanh toán, quyền bị thu hồi, quota, chứng từ cần đúng |

Việc fail closed **không nhất thiết phải là HTTP 500**: có thể là 409, 423, 429, 503 hoặc trạng thái “đang xử lý” theo contract. Điều không được phép là **báo một giao dịch đã được chấp nhận mà không có bằng chứng từ nguồn**.

## 2. Trước khi bật stale, phải định nghĩa “lỗi” là gì

Một response không phải dữ liệu mới **không nhất thiết** là lỗi kỹ thuật.

| Kết quả gọi nguồn | Có phải lỗi transient? | Có thể serve stale không? |
| --- | --- | --- |
| Kết nối timeout, reset, network partition | Có thể | Chỉ nếu policy, deadline, version và quyền vẫn đạt |
| Source trả 503 do quá tải | Có thể | Có, với dữ liệu được phép stale và ngân sách hữu hạn |
| Circuit breaker đang open | Trạng thái giảm tải sau lỗi trước đó | Có thể với bản cũ hợp lệ; không cố gọi nguồn vô hạn |
| Redis unavailable nhưng database còn tốt | Lỗi cache layer | Thử đường nguồn có bulkhead; không tự áp mọi fallback |
| Database trả `NOT_FOUND` có thẩm quyền | Không, đó là kết quả nghiệp vụ | **Không** dùng bản cũ để làm sống lại resource đã xóa |
| Source trả 403 do quyền bị thu hồi | Không, là quyết định security | **Không** phục vụ cached response đã mất quyền |
| Quote hết hạn hoặc inventory hết hàng | Không, là điều kiện domain | Không đổi từ chối thành chấp nhận dựa trên cache |
| Parser/serializer/schema error | Thường là lỗi dữ liệu/code | Không che bằng stale vô điều kiện; điều tra và cảnh báo |
| Cache value checksum sai hoặc deserialize thất bại | Dữ liệu cache không đáng tin | Reject entry và xử lý theo chính sách nguồn |
| Khách gửi tham số không hợp lệ (400) | Không | Không thay bằng bản cache của request cũ |
| Redis replica bị lag hoặc failover mất version marker | Trạng thái cache có thể không đáng tin | Không dùng stale cho đường đòi version/monotonic guarantee |

### Kết quả nghiệp vụ khác exception kỹ thuật

Một method `loadProduct(id)` nên có cách biểu diễn rõ `Found`, `NotFound`, `Forbidden` và `TemporaryFailure`. Nếu mọi trường hợp đều ném `RuntimeException` rồi controller fallback về cache, một quyết định xóa sản phẩm có thể bị che bởi dữ liệu cũ.

**Không bắt tất cả exception để serve stale.** Chỉ whitelist loại lỗi đã được phân tích là **có thể phục hồi**, và phân biệt timeout sau commit ở đường command — một kết quả có thể **không rõ**, không phải dấu hiệu lệnh chưa thực hiện.

## 3. Ba mốc tuổi và một giới hạn nghiệp vụ

Một cache entry nên mang đủ metadata để trả lời “còn phục vụ được không?”:

```text
ProductSnapshot:
    sourceVersion       = 17
    sourceLoadedAt      = 10:00:00
    softRefreshAt       = 10:01:00
    hardExpiresAt       = 10:05:00
    businessValidUntil  = 10:20:00
    tenantId            = t9
    schemaVersion       = 3
```

Các trường có ý nghĩa khác nhau:

| Mốc | Vai trò | Sau mốc thì sao? |
| --- | --- | --- |
| `sourceLoadedAt` | Lúc snapshot được lấy/kiểm chứng từ nguồn theo quy ước | Tính tuổi; không tự chứng minh sourceVersion mới nhất |
| `softRefreshAt` | Mốc nên làm mới | Có thể phục vụ cũ trong cửa sổ cho phép, đồng thời refresh |
| `hardExpiresAt` | Hạn cuối của bản sao theo freshness policy | **Không được phục vụ** entry ở/qua mốc này |
| `businessValidUntil` | Hạn nghiệp vụ độc lập: quote, license, announcement | **Không được vượt**, ngay cả khi TTL cache còn |
| `minimumVersion` (từ caller/session) | Version thấp nhất request chấp nhận | Entry dưới mốc phải bị từ chối dù còn TTL |

**Giới hạn sử dụng thực tế** thường là:

\[
T_{\text{allowed}}=\min(T_{\text{hard}},T_{\text{business}}).
\]

Thời điểm `now` phải **nhỏ hơn** hạn này, không chỉ nhỏ hơn hay bằng. Trường hợp business yêu cầu validity theo ngày/thời điểm đặc biệt, cần định nghĩa rõ timezone, đồng hồ, độ lệch và inclusive/exclusive boundary. Đối với dữ liệu liên quan tiền/giấy phép, có thể phải sử dụng mốc do nguồn có thẩm quyền xác nhận, không tin đồng hồ của một JVM đơn lẻ.

### Ví dụ đọc tại các thời điểm

```text
softRefreshAt  = 10:01:00
hardExpiresAt  = 10:05:00
validUntil     = 10:04:00

10:00:30  FRESH: có thể trả snapshot bình thường.
10:01:30  SOFT_STALE: có thể refresh, có thể trả cũ nếu policy cho phép.
10:03:00  SOURCE_FAILURE: stale-if-error có thể trả cũ nếu còn đủ điều kiện.
10:04:00  BUSINESS_EXPIRED: từ chối dù cache hardExpiresAt là 10:05.
10:05:00  HARD_EXPIRED: từ chối trong mọi trường hợp.
```

Không được “nạp lại từ Redis vào Caffeine” rồi reset `sourceLoadedAt` như vừa đọc nguồn chuẩn. Làm vậy có thể kéo dài tuổi thật qua nhiều tầng mà không có xác minh mới.

## 4. State machine của một cache entry

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> FRESH: Source load thành công
    FRESH --> SOFT_STALE: Đến softRefreshAt
    SOFT_STALE --> FRESH: Refresh thành công với version hợp lệ
    SOFT_STALE --> DEGRADED_STALE: Source transient failure + policy cho phép
    DEGRADED_STALE --> FRESH: Refresh/validation thành công
    SOFT_STALE --> HARD_INVALID: Đến hard/business deadline
    DEGRADED_STALE --> HARD_INVALID: Đến hard/business deadline
    FRESH --> REVOKED: Invalidation/permission/domain event
    SOFT_STALE --> REVOKED: Invalidation có thẩm quyền
    DEGRADED_STALE --> REVOKED: Invalidation có thẩm quyền
    REVOKED --> ABSENT: Evict / tombstone
    HARD_INVALID --> ABSENT: Reject / evict
```

Đây là **logic sử dụng**, không nhất thiết là state thật được Caffeine hoặc Redis lưu. Một entry có thể vẫn tồn tại về mặt vật lý sau hard deadline để hỗ trợ đối soát hoặc debug, nhưng **read coordinator bắt buộc từ chối phục vụ** nếu đã `HARD_INVALID`.

Không có đường hợp lệ `REVOKED → DEGRADED_STALE`: một sự kiện thu hồi đã được nguồn xác nhận không được “hoàn tác” chỉ vì lần refresh tiếp theo bị lỗi.

### Phân biệt lỗi đã biết và điều không biết

Nếu event xóa dữ liệu hoặc revoke chưa đến consumer, một cached entry có thể trông hợp lệ theo metadata nhưng trên thực tế đã bị thu hồi. Do đó với dữ liệu cần **revoke ngay lập tức**, bản cache **không thể là căn cứ cuối cùng**; hãy hỏi authoritative authorization/domain owner hoặc áp một cơ chế version/fence đáng tin theo hợp đồng.

## 5. Ma trận dữ liệu được phép stale

Một policy phải được chủ sở hữu nghiệp vụ xác nhận, không suy ra từ việc cache có TTL.

| Loại dữ liệu | Phục vụ stale khi source lỗi? | Hạn bắt buộc |
| --- | --- | --- |
| Mô tả sản phẩm đã công khai | Thường có thể | Hard deadline; không trả sản phẩm đã unpublish nếu phải ngừng ngay |
| Tin tức cũ, hướng dẫn, FAQ | Có thể | Ngày hết hiệu lực hoặc nội dung đã rút |
| Dashboard thống kê tổng hợp | Có thể, phải gắn mốc cập nhật | Cửa sổ staleness và dấu “dữ liệu cập nhật lúc...” |
| Đề xuất sản phẩm | Có thể | Không quảng bá item bị cấm/xóa; giới hạn tuổi recommendation |
| Chỉ số lượt xem/xếp hạng | Thường được | Không dùng làm cơ sở thanh toán/quyền |
| Giá niêm yết tham khảo | Có thể với nhãn tham khảo | Giá chốt/quote từ Pricing owner |
| Tồn kho tham khảo | Có thể hiển thị trong giới hạn | Đặt hàng phải reserve tại Inventory owner |
| Trạng thái đơn hàng cho UI | Tùy contract, thường chỉ stale ngắn | Không coi trạng thái stale là xác nhận tiền đã thanh toán |
| Số dư hoặc trạng thái thanh toán | Rất hạn chế cho display, phải rõ tuổi | Debit/credit, settlement phải từ Ledger/Payment owner |
| Role, entitlement, session revocation | Không dùng stale cho hành động nhạy cảm | Authorization tại điểm quyết định |
| Quota voucher, rate limit có ràng buộc | Không dùng stale để cấp thêm suất | Conditional decrement/owner guard |
| Dữ liệu yêu cầu xóa theo policy pháp lý | Không | Không phục hồi bản đã xóa/không được giữ |

Hai route cùng đọc một record có thể có policy khác nhau:

```text
GET /catalog/products/42
    -> Có thể dùng stale description trong 3 phút.

POST /checkout/confirm
    -> Không lấy cached price/stock hint làm quyết định.
    -> Pricing + Inventory/Order owners kiểm tra có điều kiện.
```

“Stale được phép cho GET” **không đồng nghĩa** mọi request GET đều an toàn: một API GET trả entitlement hiện hành hoặc bí mật cá nhân vẫn phải tuân thủ quyền và độ mới nghiêm ngặt.

## 6. Stale-if-error khác stale-while-revalidate

Hai chiến lược thường bị nhập làm một:

| Tiêu chí | **Stale-if-error (SIE)** | **Stale-while-revalidate (SWR)** |
| --- | --- | --- |
| Trigger chính | Gọi nguồn/refresh thất bại vì lỗi được phép fallback | Entry qua soft refresh threshold, có thể phục vụ cũ khi refresh nền |
| Có cần lỗi nguồn đã xảy ra? | **Có** theo policy SIE | **Không**, có thể chủ động trả cũ khi refresh đang chạy |
| Request có chờ nguồn? | Thường có thử gọi nguồn với timeout/budget | Thường không chờ hoặc chỉ chờ bounded |
| Benefit | Duy trì availability khi upstream gặp lỗi | Giảm latency và dồn tải khi bản cần làm mới |
| Rủi ro | Che sự cố và kéo dài stale nếu thiếu hard cap | Trả cũ ngay cả khi nguồn khỏe, nếu không giới hạn |
| Điều kiện bắt buộc | Hard/business deadline, lỗi whitelist, version và quyền | Các điều kiện ấy + refresh orchestration/budget |

### Timeline SIE

```text
T0   Cache snapshot v17, soft=60s, hard=300s.
T70  Reader thấy soft-stale, thử refresh đồng bộ có deadline 100ms.
T70+100ms Source timeout được phân loại transient.
T70+101ms Policy cho stale-if-error, v17 còn trong hard deadline.
T70+102ms Trả v17 kèm dấu degraded/age thích hợp.
T301 Entry vượt hard deadline, mọi fallback phải từ chối.
```

### Timeline SWR

```text
T0   Snapshot v17, soft=60s, hard=300s.
T70  Reader nhận v17 ngay, kích hoạt async refresh (single-flight).
T71  Refresh thành công v18, ghi sau khi version guard PASS.
T72  Reader tiếp theo có thể nhận v18.
T301 Nếu không có refresh thành công, không trả v17 nữa.
```

Một hệ thống có thể kết hợp cả hai: SWR để giảm latency bình thường, SIE khi nguồn lỗi. Nhưng khi **refresh không thành công quá hard deadline**, cache phải fail/defer theo contract, không biến `refreshAfterWrite` thành giấy phép phục vụ stale vô hạn.

## 7. Stale chỉ được dùng khi không có tín hiệu nguồn phủ định

Một nguyên tắc an toàn là phân loại phản hồi nguồn thành:

```text
SourceOutcome:
    FOUND(value, sourceVersion, businessValidity)
    NOT_FOUND(resourceAbsent)
    FORBIDDEN/REVOKED
    INVALID_BUSINESS_STATE
    TRANSIENT_FAILURE(timeout, unavailable, overload)
    PERMANENT_FAILURE(schemaInvalid, unsupported, corrupt)
```

Khi đã nhận `NOT_FOUND` có thẩm quyền cho một resource bị xóa, không được fallback về bản cũ có chứa resource ấy. Khi nhận `FORBIDDEN` hoặc revoke, **không dùng cached grant** để lật ngược quyết định.

Đừng xếp mọi 404 vào cùng một nhóm: một `404` ở gateway do định tuyến lỗi khác với `NotFound` domain đã được xác nhận. Cần chuẩn hóa contract và error classifier theo hệ thống.

### Lỗi nguồn có thể không có nghĩa “dữ liệu cũ vẫn hợp lệ”

Khi Inventory server timeout sau một giao dịch ghi, **trạng thái commit của lệnh có thể chưa rõ**. Nếu client retry lệnh mà đổi idempotency key, có thể trừ tồn hai lần. Stale response ở read path **không giúp kết luận** write command đã thành công hay thất bại.

SIE là chiến lược đọc có điều kiện; **không áp SIE để tự xác nhận command**.

## 8. Phân biệt lỗi nguồn và lỗi cache

Hai nhánh lỗi có bản chất khác:

```mermaid
flowchart TD
    R[Request đọc] --> C{Cache sẵn dùng và entry hợp lệ?}
    C -->|Fresh hit| F[Trả fresh]
    C -->|Stale candidate| P[Kiểm tra policy + hard/business/permission/version]
    C -->|Miss hoặc cache lỗi| S[Thử nguồn với bulkhead/deadline]
    P -->|Không hợp lệ| S
    P -->|Hợp lệ; cần xác minh| S
    S -->|Found mới| U[Validate version + cache put + trả mới]
    S -->|Authoritative not found/revoke| N[Invalidate + xử lý domain]
    S -->|Transient error| D{Có eligible stale candidate?}
    D -->|Có| T[Trả stale + đánh dấu degraded]
    D -->|Không| E[Trả lỗi/bận với giới hạn]
```

Nếu **Redis lỗi**, ta có thể còn một **Caffeine L1 stale candidate** để serve theo policy. Nếu cả Redis và L1 đều không có bản sao, nguồn có thể được gọi qua bounded fallback. Nếu nguồn cũng lỗi, **không được giả có stale**.

Nếu Redis tự báo timeout khi GET, chưa biết response/entry thực sự ra sao; không coi timeout đó là chứng cứ dữ liệu đang ở version mới hay cũ. Với lỗi deserialize hoặc checksum, loại entry không đáng tin và đo `cache_corrupt_total`.

## 9. Thiết kế metadata cho một cached snapshot

Một value tự chứa nên tách data và policy metadata:

```java
public record ProductKey(
    String tenantId,
    String locale,
    long productId
) {}

public record ProductView(
    long id,
    String title,
    String description
) {}

public record ProductSnapshot(
    String tenantId,
    String locale,
    ProductView value,
    long sourceVersion,
    Instant sourceLoadedAt,
    Instant softRefreshAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {}

public record ReadPolicy(
    boolean allowSoftStale,
    boolean allowStaleIfError,
    long minimumSourceVersion
) {}
```

Giữ giá trị cache **bất biến** giúp tránh Caffeine giữ một object reference bị request khác sửa tùy ý. Khi chuyển L2 Redis → L1 Caffeine, mang toàn bộ deadlines và version theo value, không tạo lại `sourceLoadedAt`/`hardExpiresAt` từ “thời điểm GET Redis”.

### Điều kiện đọc một snapshot

```java
static boolean usable(
        ProductSnapshot s,
        ProductKey key,
        ReadPolicy policy,
        Instant now) {
    return s != null
        && s.tenantId().equals(key.tenantId())
        && s.locale().equals(key.locale())
        && s.value().id() == key.productId()
        && s.sourceVersion() >= policy.minimumSourceVersion()
        && now.isBefore(s.hardExpiresAt())
        && now.isBefore(s.businessValidUntil());
}
```

`usable` là **điều kiện tối thiểu cho một public catalog snapshot**, không phải hàm kiểm tra authorization toàn năng. Nếu value phụ thuộc user/role/permission, cần scope đầy đủ và một bước kiểm tra quyền **đủ mới theo contract** trước khi trả entry. Không được đặt authorization chỉ trong body method `@Cacheable` vì cache hit có thể bỏ qua body.

Thời gian so sánh lấy từ `Clock` có thể inject trong Spring/test. Nếu tính đúng đòi mốc thời gian tin cậy cao, không được giả đồng hồ host luôn chính xác; cần source-issued validity và chiến lược drift phù hợp.

## 10. Caffeine expiration và refresh không phải business validity

Caffeine có các chính sách như:

- `expireAfterWrite`: entry đủ tuổi được xem là đã hết hiệu lực trong cache, không còn trả qua lookup hợp lệ.
- `expireAfterAccess`: hạn tuổi theo lần truy cập; nếu dùng nó cho business freshness mà cứ hit là kéo dài tuổi, có thể giữ bản cũ trái policy.
- `refreshAfterWrite` trên loading cache: khi entry đủ tuổi và được truy cập, có thể kích hoạt refresh bất đồng bộ và tiếp tục trả bản cũ trong lúc load theo semantics của cache implementation.
- `maximumSize` / `maximumWeight`: quản lý dung lượng, không định nghĩa tính đúng.

### Một hiểu lầm nghiêm trọng

```java
LoadingCache<ProductKey, ProductSnapshot> near =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(1))
        .expireAfterWrite(Duration.ofMinutes(5))
        .build(loader);
```

Mẫu này chỉ minh họa policy vật lý của Caffeine: **không đủ** để áp hard business deadline từ nguồn. Nếu loader refresh thất bại, Caffeine có thể giữ bản cũ theo semantics refresh, nhưng ứng dụng vẫn cần kiểm tra `ProductSnapshot.businessValidUntil` và `hardExpiresAt` **trước khi phục vụ**.

Nếu cấu hình `expireAfterWrite=60s` trong khi policy muốn giữ stale candidate tới hard=300s, entry có thể bị loại khỏi Caffeine trước khi fallback cần nó. Ngược lại, cấu hình retention vật lý 10 phút **không cho phép trả entry quá hard=5 phút**.

### Retention khác eligibility

Một cache có thể giữ entry vật lý lâu hơn để hỗ trợ stale fallback trong cửa sổ được phép, nhưng ứng dụng phải có **logical eligibility check** độc lập:

```text
cache physical retention = 7 phút
softRefreshAt = 1 phút
hardExpiresAt = 5 phút

1–5 phút: Có thể serve stale nếu policy và lỗi cho phép.
5–7 phút: Value có thể còn ở RAM nhưng MUST NOT serve.
Sau 7 phút: Cache có thể evict vật lý vì capacity/TTL.
```

Không dựa vào retention dài để giữ dữ liệu cá nhân bị yêu cầu xóa: với dữ liệu cấm lưu sau revoke/erasure, cần chính sách loại bỏ/kiểm toán phù hợp, không giữ “để phòng khi có lỗi”.

## 11. Redis TTL: không tự hiểu soft và hard deadline

Redis `EX/PX` điều khiển thời gian entry tồn tại trong Redis:

```redis
SET catalog:{tenant9:product42}:vi "<serialized-snapshot>" PX 420000
```

Redis có thể giữ bytes tới 7 phút trong ví dụ, nhưng **application vẫn phải kiểm tra** snapshot hard=5 phút và business validity. Redis không tự hiểu `softRefreshAt` hoặc `sourceVersion` nằm trong JSON/DTO, trừ khi bạn lập trình check/CAS theo yêu cầu.

### Tránh reset TTL theo mỗi lượt đọc

`EXPIRE key 420` sau mọi hit hoặc copy một Redis value vào Caffeine với TTL đủ mới có thể vô tình gia hạn bản cũ. Physical TTL nên phản ánh **retention budget**, còn business freshness phải được giữ trong envelope và không trượt theo GET.

### Redis failover và replication lag

Redis thường dùng replication bất đồng bộ; một primary ACK `SET`/invalidation/version floor có thể failover trước khi replica nhận đầy đủ. Khi một replica được promote, một số trạng thái cache có thể lùi/mất. Nếu stale serve phụ thuộc version floor để từ chối version cũ, cần:

- Định nghĩa failure model; không xem Redis là authoritative ledger.
- Reconciliation với sourceVersion/generation đáng tin.
- Fail closed hoặc bypass cache cho request yêu cầu độ mới mạnh khi metadata không đáng tin.
- Giới hạn stale ngay cả lúc Redis unavailable.

Một Redis Lua script có thể atomic **trên node/slot phù hợp** nhưng không tạo atomic transaction với database nguồn hoặc Caffeine tại các JVM khác.

## 12. Spring @Cacheable không tự hỗ trợ stale-on-error theo domain policy

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #id"
)
public ProductView read(String tenantId, long id) {
    return repository.load(tenantId, id);
}
```

Annotation đơn giản này có thể giúp giảm query DB. Nhưng mặc định nó không mô tả:

- Mốc `softRefreshAt`, `hardExpiresAt` và `businessValidUntil` riêng của value.
- Loại upstream error nào được phép fallback.
- Permission/tenant scope và minimum sourceVersion tại mỗi hit.
- Stale response có cần ghi dấu degraded/age hay không.
- Refresh single-flight với source bulkhead và retry budget.
- Cách chọn giữa Caffeine L1, Redis L2 và source dưới failure.

Vì vậy, nếu nhu cầu là **serve stale có điều kiện nghiệp vụ**, nên có một **read coordinator hoặc cache decorator** kiểm tra eligibility độc lập với cơ chế lookup mặc định. `@Cacheable` vẫn có thể dùng ở một tầng thấp hơn nếu contract và advice ordering được kiểm soát, nhưng không dùng `@Cacheable` như bộ máy tự xác định mọi trường hợp stale hợp lệ.

### Self-invocation và transaction advice

Trong Spring AOP proxy mode thông thường, lời gọi nội bộ `this.cachedMethod()` có thể bypass `@Cacheable`; tương tự với `@Transactional`. Cache advice có thể trả hit trước khi method/transaction advice chạy tùy order. Không đặt authorization bắt buộc hoặc side effect nghiệp vụ **chỉ trong body một method có thể bị bypass khi hit**.

## 13. Read coordinator: chọn fresh, SWR, SIE hay từ chối

Để biểu diễn chính sách rõ ràng, có thể tách:

```text
HTTP Controller
     |
     v
Authorize + resolve tenant + ReadPolicy
     |
     v
CatalogReadCoordinator
     |           \
     v            \----> Single-flight background refresh
 Caffeine L1                 |
     |                       v
     v                    Source/bulkhead
 Redis L2
     |
     v
 Source Catalog owner
```

Controller phải xác định request nào được phép dùng public stale snapshot. Read coordinator không được biến một cached `CustomerPrivateView` thành public data chỉ vì một exception.

### Một mẫu Java/Spring minh họa điều kiện

```java
public record CatalogReadResult(
    ProductView value,
    long sourceVersion,
    boolean servedStale,
    Instant sourceLoadedAt
) {}

@Service
public class CatalogReadCoordinator {
    private final Cache<ProductKey, ProductSnapshot> near;
    private final CatalogSource source;
    private final CatalogRefreshScheduler refresh;
    private final Clock clock;

    public CatalogReadCoordinator(
            Cache<ProductKey, ProductSnapshot> near,
            CatalogSource source,
            CatalogRefreshScheduler refresh,
            Clock clock) {
        this.near = near;
        this.source = source;
        this.refresh = refresh;
        this.clock = clock;
    }

    public CatalogReadResult read(
            ProductKey key, ReadPolicy policy) {
        Instant now = clock.instant();
        ProductSnapshot cached = near.getIfPresent(key);
        boolean eligible = usable(cached, key, policy, now);

        if (eligible && now.isBefore(cached.softRefreshAt())) {
            return response(cached, false);
        }

        // SWR chỉ dành cho đường đọc có policy stale rõ ràng.
        if (eligible && policy.allowSoftStale()) {
            refresh.requestOnce(key); // bounded, coalesced, không block
            return response(cached, true);
        }

        try {
            // load có timeout/bulkhead; Found/NotFound/Forbidden phân biệt.
            ProductSnapshot newer = source.loadSnapshot(key);
            if (!usable(newer, key, policy, clock.instant())) {
                throw new UnusableSourceSnapshotException();
            }
            near.put(key, newer); // thực tế cần version guard khi race.
            return response(newer, false);
        } catch (TransientCatalogUnavailableException failure) {
            // Dùng thời gian MỚI: deadline có thể hết khi đang timeout.
            if (policy.allowStaleIfError()
                    && usable(cached, key, policy, clock.instant())) {
                return response(cached, true);
            }
            throw new CatalogTemporarilyUnavailableException(failure);
        }
    }

    private static CatalogReadResult response(
            ProductSnapshot value, boolean stale) {
        return new CatalogReadResult(
            value.value(), value.sourceVersion(),
            stale, value.sourceLoadedAt());
    }
}
```

**Phạm vi và các abstraction giả định:** `CatalogSource`, `CatalogRefreshScheduler`, các exception, imports và `Cache` là thành phần do ứng dụng triển khai. `source.loadSnapshot` phải phân biệt **NotFound/Forbidden** với **TransientUnavailable**, không ném mọi lỗi thành một loại transient. Đây là ví dụ thiết kế flow, **chưa phải implementation hoàn chỉnh** của concurrent CAS, L2 Redis, authentication hay async executor.

Điểm đúng trọng tâm:

1. Một cached candidate phải qua `usable` trước khi được trả.
2. Soft stale chỉ trả ngay khi `allowSoftStale` thực sự được phê duyệt.
3. SIE chỉ được dùng khi đã nhận lỗi **được whitelist**.
4. Sau khi timeout, phải đọc lại `clock.instant()`; entry có thể đã chạm hard/business deadline trong lúc chờ.
5. Nếu source trả kết quả phủ định có thẩm quyền, flow phải xử lý riêng, không chạy vào `catch Transient...`.
6. `near.put` thực tế cần **version/generation guard** để tránh loader cũ ghi lùi; bài trình bày chi tiết ở phần sau.
7. Ví dụ là **public catalog**; các quyết định entitlement/checkout không dùng coordinator này làm nguồn chấp nhận lệnh.

### Không được mặc nhiên “refresh thất bại = ghi lại bản cũ với TTL mới”

Trong fail branch, **không gọi `near.put(key, cached)` chỉ để gia hạn TTL**. Gia hạn theo mỗi lỗi làm stale sống qua nhiều khoảng hard deadline. Nếu cần giữ candidate vật lý qua lỗi, retention phải được thiết kế từ đầu; **quyền phục vụ vẫn chấm dứt ở hard/business deadline**.

## 14. Predicate cần chặt hơn khi có scope và policy

`usable` trong phần trước minh họa kiểm tra tenant, ID, version, hai deadline. Một hệ thống đa tenant/cá nhân hóa cần thêm những điều kiện:

```text
eligible(snapshot, request, now):
    snapshot != null
    trustedTenant(request) == snapshot.tenantId
    resourceId/locale/currency/schema match request
    now < min(hardExpiresAt, businessValidUntil)
    sourceVersion >= request.minimumVersion
    no known revocation/tombstone superseding snapshot
    caller authorized under required freshness policy
    snapshot is integrity-checked/decodable
    endpoint permits stale for this field/use case
```

Không đưa cached `role=ADMIN` vào cùng predicate rồi cho phép nó tự xác nhận chính nó vẫn còn hiệu lực. Nếu quyền bị thu hồi phải có hiệu lực ngay, việc xác minh quyền cần **nguồn security có thẩm quyền** hoặc một cơ chế revocation/version đáng tin đáp ứng contract.

### Một bản sao dùng được cho người này nhưng không cho người khác

```text
Admin quản lý catalog:
    POST unpublish product
    -> phải kiểm tra quyền hiện hành; không dùng cached grant stale.

Khách xem trang:
    GET product description public
    -> có thể nhận bản stale theo chính sách nếu chưa có tín hiệu thu hồi.

Khách thanh toán:
    POST checkout
    -> tồn kho và quote giá xác nhận từ nguồn sở hữu.
```

Cùng một `ProductSnapshot` không đủ để ra ba quyết định. **Use-case policy nằm ngoài cache value** và được áp lại khi nhận mỗi request.

## 15. Bảng quyết định theo tuổi và nguyên nhân lỗi

Giả sử một snapshot public với soft 1 phút, hard 5 phút, business validity 10 phút, không có revocation và minimumVersion đáp ứng:

| Tuổi entry | Source hoạt động? | Policy | Hành động |
| --- | --- | --- | --- |
| 30 giây | Không cần gọi | Cho cache fresh | Trả fresh |
| 90 giây | Khỏe | Cho SWR | Trả cũ + refresh bounded |
| 90 giây | Khỏe | Không cho SWR | Load source; trả mới nếu hợp lệ |
| 90 giây | Timeout | Cho SIE | Trả stale + degraded marker |
| 90 giây | Timeout | Không cho SIE | Trả lỗi/defer |
| 90 giây | `NOT_FOUND` có thẩm quyền | Bất kỳ | Invalidate, không phục hồi entry |
| 90 giây | `FORBIDDEN` có thẩm quyền | Bất kỳ | Từ chối, không phục hồi entry |
| 6 phút | Timeout | Cho SIE | **Từ chối** vì quá hard deadline |
| 90 giây | Timeout | `minimumVersion` cao hơn entry | **Từ chối** dù chưa hard-expired |
| 90 giây | Timeout | Business validUntil đã qua | **Từ chối** |
| 90 giây | Cache bytes không đáng tin | Cho SIE | **Từ chối** entry, có thể thử nguồn |

Điểm quan trọng là “source lỗi” chỉ là **một điều kiện**, không phải điều kiện đủ. Hãy viết predicate đủ chặt rồi test bảng quyết định bằng fake clock và lỗi có kiểu.

## 16. Không cache kết quả lỗi theo kiểu vô hạn

**Negative caching** (cache NOT_FOUND, EMPTY, permission denial) có semantics khác với serve stale. Một 404 đã được nguồn xác nhận có thể được cache **trong thời hạn ngắn và với scope đúng** nếu tạo mới record không cần xuất hiện tức thời. Nhưng khi cache NOT_FOUND hết hạn và source lỗi, không được tự suy ra:

- “Resource vẫn không tồn tại” là kết quả có thẩm quyền mới.
- Hoặc “Resource từng tồn tại trong positive cache nên trả lại” là hợp lệ.

Một resource có thể vừa được xóa, ẩn, tạo lại hoặc chuyển quyền. **Positive và negative states đều cần version/validity policy**; với dữ liệu nhạy cảm, không dùng negative/positive stale để vượt security decision.

### Tránh biến 5xx thành 200 bí mật

Nếu serve stale có chủ đích, response status có thể vẫn là `200 OK` vì body hợp lệ cho use case, nhưng hệ thống phải ghi nhận **degraded/stale serve** trong telemetry. Không xóa dấu vết sự cố khỏi SLO:

- `source_timeout_total` vẫn tăng.
- `stale_if_error_served_total` tăng.
- `stale_age_seconds` được đo.
- `source_recovery_lag` theo dõi thời gian sau lỗi.

Đội vận hành không được kết luận source khỏe chỉ vì HTTP 2xx vẫn 99,99%.

## 17. Multi-level caching khi Redis bị lỗi

Hệ thống nhiều instance:

```text
App A: Caffeine L1 A (candidate v17)
App B: Caffeine L1 B (candidate v17)
App C: Caffeine L1 C (candidate v17)
            \      |      /
               Redis L2
                  |
         Catalog source/database
```

### Ba tình huống khác nhau

**L2 Redis lỗi, L1 còn candidate:** A có thể phục vụ v17 nếu policy stale cho phép, entry không qua deadline và không có requiredVersion cao hơn. Nhưng B/C có thể có snapshot khác tuổi; phải kiểm tra **độc lập ở từng JVM**.

**L2 Redis lỗi, L1 miss:** A có thể gọi source qua timeout/bulkhead. Nếu source khỏe, dựng snapshot mới và ghi L1; Redis put có thể bị bỏ qua hoặc retry không đồng bộ. Không áp catch-all để biến source `NOT_FOUND` thành cache hit.

**L2 Redis khỏe nhưng source lỗi:** Redis có thể đang giữ v17; nếu soft-stale nhưng chưa hard, coordinator có thể serve stale từ L2 sau khi kiểm tra metadata. Nếu source trả revoke/not-found có thẩm quyền, phải invalidate theo chính sách.

### Điều gì xảy ra khi L1 mất liên lạc với invalidation?

Redis DEL ở instance A **không tự xóa** Caffeine L1 của B. Nếu B offline hoặc bỏ lỡ pub/sub, B có thể giữ v17 đến TTL. Với mô tả công khai có staleness budget, đây có thể là một rủi ro được chấp nhận; với quyền/tồn kho, không dùng L1 này làm quyết định cuối.

Để tăng bảo đảm:

- Fan-out invalidation bền hơn hoặc reconciliation khi reconnect.
- Version/generation floor được kiểm tra khi cần.
- TTL L1 ngắn hơn/không vượt hard deadline của snapshot.
- Có khả năng **bypass L1** khi request yêu cầu version mới.
- Thống kê lệch version giữa L1/L2/source.

Không tạo cảm giác “global consistency” chỉ vì tất cả ứng dụng dùng chung một Redis cluster.

## 18. Bảo vệ nguồn khi hàng nghìn request cùng stale

Một hot key hết soft TTL có thể bị 5.000 request cùng đọc. Nếu mỗi request đều gọi source “để thử trước khi SIE”, nguồn vốn đang quá tải sẽ bị **đánh thêm 5.000 lần**.

```text
T0  product:42 qua softRefreshAt
T1  5.000 readers thấy candidate stale
T2  Nếu 5.000 refresh cùng lúc: source timeout nặng hơn
T3  Nếu có single-flight: 1 refresh leader/key ở một JVM
T4  Các request khác trả stale hợp lệ hoặc chờ budget hữu hạn
```

### Các lớp bảo vệ cần phối hợp

1. **Single-flight tại L1:** gộp refresh cho cùng key trong một JVM; không bảo đảm gộp toàn cụm.
2. **Bounded refresh executor:** giới hạn task đang chạy và queue; không tự tạo một thread vô hạn cho mỗi cache miss.
3. **Source bulkhead/semaphore:** giới hạn kết nối/truy vấn tới nguồn; cache outage không được làm sập nguồn.
4. **Timeout và deadline:** giới hạn thời gian chờ; expired deadline không được kéo dài do retry.
5. **Retry budget + exponential backoff + jitter:** lỗi transient có thể retry có giới hạn, không retry vô hạn.
6. **Circuit breaker:** giảm lặp request đến nguồn đã được xác định đang lỗi; open breaker không có nghĩa dữ liệu cache tự hợp lệ.
7. **TTL jitter:** tránh hàng nghìn hot keys expire cùng một giây.
8. **Admission + maxSize/maxWeight:** tránh cache pollution làm evict hot candidate ngay lúc cần.
9. **Queue/backpressure/fail fast:** khi không còn stale hợp lệ và source bị giới hạn, trả lỗi có kiểm soát.

### Circuit breaker không phải công tắc “được phép trả stale”

Một breaker open cho biết các lần gọi nguồn trước không thành công theo threshold. Nếu entry đã quá hard deadline hoặc quyền bị revoke, **không được phục vụ** chỉ vì breaker open. Predicate eligibility vẫn là nguồn quyết định có cho dùng cache candidate hay không.

### Distributed lock cũng có giới hạn

Redis lease có thể giúp nhiều JVM tránh refresh cùng hot key, nhưng:

- Lease hết hạn khi leader GC pause/network partition, có thể có nhiều loader hoạt động.
- Redis failover có thể ảnh hưởng lock state theo replication model.
- Chỉ chờ lock không đủ khi holder chết; cần bounded wait và fallback.
- Lock không tự ngăn loader cũ ghi version cũ sau một invalidation mới.

Nếu correctness cần, dùng **version/generation guard ở cache sink**; distributed lock là công cụ giảm tải, không thay invariant.

## 19. Phân biệt nguồn khó truy cập với nguồn trả dữ liệu cũ

Một read replica có thể trả thành công `200`/SQL row nhưng chưa replay commit mới. Đây không phải timeout:

```text
T0  Primary source: product v17
T1  Writer COMMIT v18 lên primary
T2  Replica còn v17
T3  Refresh đọc replica thành công v17
T4  Nếu gọi T3 là "refresh success", cache có thể giữ v17 lâu hơn
```

Nếu request yêu cầu `minimumVersion=18`, **candidate từ replica v17 không đạt** dù SQL thành công. Cần:

- So sourceVersion hoặc commit position theo source contract.
- Chờ replica catch up có deadline, hoặc route primary/source đủ mới.
- Không put v17 vào key đã có floor v18.
- Nếu không đạt version trước timeout, trả lỗi/defer hoặc sử dụng bản v18 hợp lệ nếu đã có.

**Đừng dùng SIE để hạ minimumVersion**: một client đã thấy v18 không được âm thầm nhận v17 chỉ vì database replica lag. Với các API thuần eventual consistency, có thể chấp nhận stale theo policy riêng; hợp đồng phải rõ ở interface.

## 20. HTTP Cache-Control: stale-if-error là một tầng khác

HTTP cache có thể nằm **trước Spring application**:

```text
Browser HTTP cache
    |
    v
CDN/shared HTTP cache
    |
    v
Spring API → Caffeine → Redis → Catalog source
```

Một phản hồi công khai có thể khai báo:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=120
ETag: W/"catalog-42-vi-v17"
Content-Type: application/json

{"id":42,"title":"Bàn làm việc"}
```

Một HTTP cache có hỗ trợ `stale-if-error` có thể phục vụ stored response đã stale trong một khoảng được chỉ định khi origin gặp lỗi phù hợp. Nhưng:

- **Không phải mọi browser/CDN** đều hỗ trợ cùng policy hoặc vendor rules như nhau.
- `stale-if-error` ở HTTP cache là hành vi của **browser/proxy/CDN**, không gọi `cache.evict` trong Redis.
- `max-age`/`s-maxage`, `Age` và thời gian đã lưu phải được xét; không reset tuổi HTTP response mỗi lần chuyển tầng.
- Không được dùng cơ chế này để chia sẻ response có Authorization/cookie/PII sai scope; dùng `private/no-store` phù hợp.
- Business hard deadline/permission có thể nghiêm ngặt hơn số giây HTTP cache được phép stale; phải cấu hình response để **không vượt contract**.
- Những ràng buộc khác như `must-revalidate`, `no-cache`, `no-store` và provider overrides cần được đánh giá theo HTTP semantics thực tế, không tự mặc định directive này luôn thắng tất cả.

### Không nhân hai cửa sổ stale một cách vô thức

Giả sử Spring trả v17 dù từ Redis stale 4 phút; response HTTP lại có `max-age=60, stale-if-error=120`. CDN có thể tiếp tục giữ representation ấy thêm một thời gian. **Độ tuổi nguồn thực tế của response lớn hơn tuổi HTTP response tại CDN**.

Hãy gắn sourceLoadedAt/hard deadline trong domain representation và **giới hạn HTTP freshness** sao cho không vượt business validity. Nếu Spring đang trả fallback stale, có thể chọn `Cache-Control: no-store` cho response degraded để CDN không lưu mới và kéo dài một bản đã gần hard deadline.

## 21. Degraded response nên được quan sát thế nào?

Đường đọc public Catalog có thể trả 200 với một header do ứng dụng định nghĩa:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
X-Data-Freshness: stale-if-error
X-Data-Age-Seconds: 145
Content-Type: application/json

{"id":42,"title":"Bàn làm việc","sourceVersion":17}
```

Đây là **ví dụ application-defined**, không phải các header chuẩn HTTP bắt buộc. Nếu có PII, token, account data hoặc tenant-specific details, không vô tình tiết lộ sourceVersion/age trong headers công khai. `no-store` trên response degraded giảm nguy cơ cache trung gian **lưu thêm** bản stale mới; nó **không buộc một browser xóa mọi stored response đã có**.

Với dashboard có ý nghĩa nghiệp vụ, UI nên hiển thị:

> Số liệu được cập nhật lần cuối lúc 10:00. Hiện không thể làm mới; một số thay đổi gần đây có thể chưa được phản ánh.

Không nên hiển thị “Đang trực tuyến — dữ liệu mới nhất” khi service cố ý trả stale fallback.

### Bảo vệ SLO và cảnh báo

Nếu API trả 200 từ stale 99,99% số lượt khi DB down, HTTP success rate trông rất đẹp nhưng hệ thống vẫn **đang ở degraded mode**. Theo dõi riêng `source_unavailable`, `stale_served`, `stale_age`, `hard_expired_rejected` và thời gian breaker open; không che outage khỏi on-call.

## 22. Version floor, generation và stale refill dưới lỗi

Một race nổi bật xảy ra khi source vừa hồi phục hoặc event invalidation đến trễ:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Source database
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET product key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: v17
    Note over R: Loader pause trước PUT
    W->>DB: COMMIT v18
    W->>C: Advance minVersion=18; evict payload
    R->>C: Thử PUT v17
    C-->>R: REJECT (candidate < version floor)
```

Nếu writer chỉ `DEL payload`, R có thể PUT v17 vào key rỗng **sau khi event v18 đã được xử lý**. Version floor/tombstone tồn tại **độc lập với payload** hoặc generation key giúp cache sink từ chối stale refill.

### Điều kiện bảo đảm

- Candidate có sourceVersion/generation đáng tin từ nguồn.
- Invalidation event mang version/generation từ commit, không tự phát số theo thứ tự nhận event.
- Check-and-put thực hiện **nguyên tử tại sink** (ví dụ Redis Lua cùng slot) hoặc có protocol tương đương.
- Event lặp hoặc đảo thứ tự phải xử lý idempotent; v17 đến sau v18 không được hạ floor.
- Floor không được tự hết hạn trước khi old loaders có thể ghi; hoặc phải có generation protocol bền.
- Redis failover/replica lag có thể làm mất floor; cần reconcile hoặc fail closed khi guarantee cần mạnh.

Nếu dùng Caffeine L1, check Redis floor tại mọi hit sẽ tăng latency; có thể dùng event/generation cache với TTL/freshness contract, nhưng với request yêu cầu current version, phải bypass L1 hoặc xác minh floor tại nơi đủ tin cậy.

## 23. Sau commit và outbox: biết lúc nào bản cũ phải ngừng phục vụ

Một writer cập nhật Catalog:

```text
T0  Database product version 17.
T1  Writer BEGIN, sửa thành v18.
T2  Writer COMMIT v18.
T3  Event v18 đưa tới cache consumers.
T4  Redis + Caffeine invalidated hoặc nâng generation.
T5  CDN/browser hết fresh hoặc được purge/revalidate nếu cần.
```

Trong khoảng T2–T5, cache có thể vẫn trả v17 nếu hợp đồng eventual consistency cho phép. Nhưng nếu một event **unpublish/revoke** mang hiệu lực tức thì, trả v17 có thể không còn được phép ngay sau T2; use case đó cần cơ chế xác minh tại source hoặc guard mạnh hơn TTL.

### @TransactionalEventListener có ích nhưng không bền qua crash

```java
public record ProductChanged(
    String tenantId,
    long productId,
    long sourceVersion
) {}

@Component
public class ProductCacheInvalidator {
    private final ProductCacheInvalidation cache;

    public ProductCacheInvalidator(ProductCacheInvalidation cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        cache.advanceVersionAndInvalidate(
            event.tenantId(),
            event.productId(),
            event.sourceVersion());
    }
}
```

Event được publish trong transaction Spring tương ứng có thể được listener xử lý **sau khi transaction commit thành công**. Tuy nhiên callback trong RAM có thể mất nếu process chết sau commit, và một Redis failure sau commit **không rollback database**. Nếu bài toán yêu cầu giữ bền **ý định invalidation**, transactional outbox ghi event cùng transaction nguồn rồi consumer phát lại với idempotency.

### Outbox cũng không giải quyết mọi freshness

- Event có thể đến trễ hoặc lặp; consumer xử lý theo event ID/version.
- Consumer A nhận v19 trước v18 phải không hạ version floor.
- Tất cả Caffeine L1 không tự đồng bộ nếu chỉ Redis được invalidate.
- HTTP CDN và browser còn policy/TTL riêng.
- Outbox giữ bền sự kiện, **không** tạo transaction nguyên tử giữa database–Redis–CDN.
- Nếu cache fallback đang phục vụ stale tại lúc event revocation đến, phải dừng phục vụ ngay theo policy nguồn.

Điều đáng nhớ: **serve stale** là quyết định đọc ở **thời điểm request**, còn **invalidation** là một tín hiệu cho biết bản sao có thể đã mất hiệu lực. Cần xét cả hai, không chỉ TTL vật lý.

## 24. Lỗi sau commit khác lỗi của một truy vấn đọc

Khi một command trả timeout sau khi đã gửi tới nguồn:

```text
POST /checkout
    |
    v
Order owner có thể đã COMMIT
    |
    v
Response/ACK bị mất
    |
    v
Client thấy timeout nhưng outcome = UNKNOWN
```

Đường xử lý đúng là dùng **operation ID/idempotency key**, hỏi lại trạng thái tại nguồn có thẩm quyền hoặc qua reconciliation. Không được:

- Đọc cached “stock còn 1” rồi kết luận order chưa được tạo.
- Tự thực hiện lại payment bằng một request ID mới.
- Trả `SUCCEEDED` dựa trên một cached result trước đó không khớp operation ID.
- Phục vụ stale entitlement để cấp quyền thực hiện lại một thao tác nhạy cảm.

Stale-if-error **chỉ là chiến lược dự phòng cho đọc được phép stale**. Nó không “khôi phục” transaction đã xảy ra, không giải quyết exactly-once và không thay idempotency.

## 25. Ngân sách lỗi, độ mới và tải nguồn phải được lượng hóa

Một chính sách hữu ích có ít nhất bốn ngân sách:

1. **Freshness budget:** bản sao được cũ tối đa bao nhiêu giây/phút?
2. **Latency budget:** request được chờ nguồn bao lâu trước fallback hoặc fail?
3. **Source capacity budget:** tối đa bao nhiêu refresh/DB reads mỗi giây khi cache lỗi?
4. **Error budget:** bao nhiêu request phải fail/degraded được chấp nhận theo SLO?

Ví dụ minh họa **Catalog public**, không phải TTL áp dụng chung:

```text
softRefreshAfter = 60 seconds
maxServeStaleAge = 300 seconds
originAttemptTimeout = 150 milliseconds
originRefreshConcurrencyPerInstance = 10
retryBudget = 1 bounded retry for explicitly safe read
allowStaleWhen = transient timeout/503/open breaker
neverStaleWhen = revoked/unpublished/forbidden/hard expired
```

Nếu 150 ms vẫn nằm trong yêu cầu API p99, service có thể thử nguồn rồi fallback. Nếu API cần p99 30 ms, đường SWR có thể hợp lý hơn cho thông tin public, nhưng vẫn cần refresh nền và hard cap. Không dùng 150 ms và 300 giây như “cấu hình đúng” cho một tài khoản ngân hàng hay chương trình khuyến mãi.

### Tính tải nguồn có tính điều kiện

Giả sử có 10.000 read requests/giây:

- L1 Caffeine valid hit: 60% trên API reads.
- Redis L2 valid hit: 75% **trên L1 miss**.
- Một request đến nguồn dùng 1 query, chưa tính refresh/retry.

Khi khỏe:

\[
\begin{aligned}
R_{\mathrm{L1miss}} &=10{,}000(1-0.60)=4{,}000,\\
R_{\mathrm{source}} &=4{,}000(1-0.75)=1{,}000.
\end{aligned}
\]

Nếu Redis down nhưng L1 vẫn giữ 60% hit, **nỗ lực gọi nguồn có thể tăng tới 4.000/giây** nếu mỗi L1 miss bypass tới nguồn. Nếu L1 cold đồng thời, nó có thể tăng tới 10.000/giây — chưa kể retry. Đó là lý do cần source bulkhead, coalescing, backpressure và khả năng fail fast khi không có stale hợp lệ.

### Serve stale không phải lúc nào cũng giảm tải

Nếu mỗi request soft-stale vẫn khởi chạy một background refresh độc lập, 10.000 cached hits có thể tạo 10.000 origin calls! Một stale-serve thiết kế sai vừa tăng độ cũ vừa **không tiết kiệm** tải nguồn. Cần đo `refresh_started`, `refresh_coalesced`, `refresh_failed` và `origin_qps`, không chỉ `cache_hit_ratio`.

## 26. Capacity và vòng đời bản sao khi outage kéo dài

Giữ stale candidate vật lý đến hard deadline có chi phí:

- Caffeine L1 ở 12 JVM có thể giữ 12 bản của cùng value, tốn heap/GC.
- Redis retention dài hơn làm tăng memory, eviction và replication traffic.
- Khi outage dài, nhiều entry cùng hết hard deadline, nguồn hồi phục có thể gặp **thundering herd**.
- Nếu dữ liệu bị revoke/erasure, giữ bản vật lý lâu hơn có thể trái policy compliance.
- Server restart làm mất L1 stale candidate, nên khả năng fallback **không đồng đều** giữa instances.

### Retention budget không thể vượt policy lưu giữ

Giả sử một DTO 50 KiB được cache 200.000 keys trong Redis:

\[
M_{\mathrm{payload}}\approx 50\ \mathrm{KiB}\times200{,}000
  =9.54\ \mathrm{GiB}.
\]

Đây chỉ là **raw payload estimate**: 50 KiB × 200.000 = 10.000.000 KiB ≈ 9,54 GiB (1 GiB = 1.048.576 KiB). Redis còn metadata, allocator overhead, replication, fragmentation, key bytes và peak headroom. Vì vậy cần đo value size thực, dự trù memory ngoài payload và kiểm soát admission.

Không kéo dài Redis TTL chỉ để tăng “khả năng chịu lỗi” nếu chi phí hoặc rủi ro giữ dữ liệu nhạy cảm không cho phép. Một số namespace nên **fail closed** hoặc trả thông báo unavailable thay vì đầu tư stale retention dài.

## 27. Kiểm thử với đồng hồ giả và ranh giới inclusive/exclusive

Thay vì dùng `Thread.sleep` khó tái hiện, hãy inject `Clock` để test các mốc:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-05T10:04:59Z"),
    ZoneOffset.UTC);

ProductSnapshot snapshot = new ProductSnapshot(
    "t9",
    "vi",
    new ProductView(42L, "Bàn", "Mô tả"),
    17L,
    Instant.parse("2026-12-05T10:00:00Z"),
    Instant.parse("2026-12-05T10:01:00Z"),
    Instant.parse("2026-12-05T10:05:00Z"),
    Instant.parse("2026-12-05T10:10:00Z"));

ReadPolicy publicPolicy = new ReadPolicy(true, true, 17L);
ProductKey key = new ProductKey("t9", "vi", 42L);

assertTrue(usable(snapshot, key, publicPolicy,
    fixedClock.instant())); // 10:04:59 < 10:05:00

assertFalse(usable(snapshot, key, publicPolicy,
    Instant.parse("2026-12-05T10:05:00Z")));
```

Đây là một **đoạn test minh họa**, imports/test framework và cách lấy `usable` cần điều chỉnh theo code thực tế. Một test khác phải đặt `businessValidUntil` sớm hơn hard; một test đặt `minimumVersion=18` để từ chối v17 dù còn 4 phút. Test timeout xảy ra sát `hardExpiresAt` phải kiểm tra **sau** timeout để không trả entry vừa hết hạn.

### Không chỉ kiểm tra số lượng lỗi

Một test “source fail → response HTTP 200” là **chưa đủ**. Cần assert:

- Response thật sự từ version được cho phép.
- Không trả data bị revoke/unpublished.
- Không vượt hard/business deadline.
- Không lộ dữ liệu tenant/role khác.
- Nguồn không bị retry/stampede quá ngân sách.
- Logs/metrics ghi nhận degraded, kể cả khi status 200.

## 28. Ma trận chaos và integration test

| Test | Kịch bản | Kết quả PASS |
| --- | --- | --- |
| Fresh hit | Cache candidate v17 còn trước softAt | Không gọi source; trả fresh hợp lệ |
| Soft stale + SWR | Qua softAt, source khỏe | Trả stale nếu được phép, refresh bounded rồi lên version mới |
| SIE transient | Source 503/timeout, entry trong hard | Trả stale chỉ theo policy, metric degraded tăng |
| SIE disabled | Cùng lỗi nhưng route không cho stale | Fail/defer, không “lách” policy |
| Hard boundary | Time = hardExpiresAt | Không trả stale, kể cả source timeout |
| Business deadline | Quote `validUntil` đã qua trước hardAt | Không dùng quote đã hết hiệu lực |
| Version floor | `minVersion=18`, candidate v17 | Không trả v17 |
| Cross-tenant | Request t10 nhưng candidate t9 | Reject; không lộ dữ liệu |
| Source 404 | Resource bị xóa có thẩm quyền | Không fallback positive cache |
| Source revoke | Quyền hoặc product bị thu hồi | Không phục vụ stale; audit theo policy |
| Corrupted value | Redis deserialize/checksum sai | Reject entry, không dùng làm fallback |
| Redis GET timeout | L2 unavailable, L1 còn | L1 stale hợp lệ có thể phục vụ; fail closed nếu không có |
| Redis + L1 miss | Không có candidate, source unavailable | Trả lỗi/defer bounded; không tạo value giả |
| L1 restart | Một JVM mất stale candidate | Hành vi khác instances vẫn đáp ứng contract |
| Replica lag | Source replica v17, primary v18 | Read cần v18 không chấp nhận v17 |
| Stale refill | Reader v17 put sau writer invalidation v18 | CAS/generation từ chối bản cũ |
| Out-of-order events | Event v19 rồi v18 | Floor không bị hạ |
| Redis failover | Marker v18 bị mất theo failure model | Reconcile/fail closed khi cần strong guarantee |
| Cache stampede | 5.000 requests cùng soft-stale key | Origin calls bounded; refresh coalesced |
| Breaker open | Origin error rate cao | Chỉ entry eligible được phục vụ; hard-expired fail |
| Retry burst | Nhiều retry ngay sau timeout | Tổng query không vượt retry budget |
| HTTP CDN stale | Cache HTTP thêm lifetime riêng | Không vượt business deadline |
| Payment unknown | PSP đã xử lý nhưng ACK mất | Không dùng stale để kết luận; tra operation id |
| Permission revoke | Cached role cũ nhưng authority đã thu hồi | Sensitive command không được chấp nhận |
| Long outage | Source down lâu hơn mọi hard TTL | Stale serve chấm dứt; API chuyển degraded/unavailable |
| Recovery | Source hồi phục version mới | Refresh lên version mới, không giữ stale vô hạn |

### Kế hoạch fault injection

1. Dùng proxy mạng/test doubles để inject timeout, 503, connection reset và latency tăng dần vào **read source**.
2. Dùng fake clock và controllable executor/latch để giữ loader cũ trước khi cache put.
3. Test Redis availability riêng với source availability; không gộp mọi lỗi thành một exception.
4. Dùng đúng database/transaction semantics khi test commit/outbox/invalidation.
5. Khi mô phỏng quyền, dùng chính sách revoke tại source và xác minh không có stale authorization bypass.
6. Chạy soak test outage dài qua ít nhất một hard deadline và một chu kỳ recovery.
7. Đo API p99, CPU/DB QPS, queue depth, stale age và wrong-version responses; không chỉ test HTTP status.

Không cần tạo thêm nguồn dữ liệu giả để “mô phỏng chính xác” nếu test setup không có authoritative version; hãy định nghĩa nguồn version/clock rõ rồi mới lập assertion.

## 29. Observability: phải đo được “trả cũ vì lỗi”

| Metric hoặc trace attribute | Ý nghĩa |
| --- | --- |
| `cache_fresh_served_total` | Bao nhiêu request trả fresh |
| `cache_soft_stale_served_total` | Bao nhiêu request trả stale do SWR |
| `cache_stale_if_error_served_total` | Bao nhiêu request fallback vì lỗi source |
| `cache_stale_age_seconds` | Phân bố tuổi snapshot đã phục vụ |
| `cache_hard_expired_rejected_total` | Bao nhiêu bản đã quá hard và bị từ chối |
| `cache_business_expired_rejected_total` | Bao nhiêu bản quá `validUntil` |
| `cache_version_floor_rejected_total` | Bao nhiêu candidate dưới requiredVersion |
| `cache_auth_scope_rejected_total` | Bao nhiêu entry lệch tenant/permission |
| `cache_corrupt_entry_total` | Bao nhiêu value không tin cậy |
| `source_read_timeout_total` / `source_5xx_total` | Upstream đang lỗi như thế nào |
| `source_read_latency_p95/p99` | Nguồn chậm có đang kéo API latency? |
| `source_bulkhead_rejected_total` | Có request bị giới hạn để bảo vệ nguồn |
| `source_circuit_breaker_open_seconds` | Breaker mở bao lâu |
| `refresh_started_total` / `refresh_coalesced_total` | Single-flight có giảm refresh trùng không |
| `refresh_failure_total` / `refresh_success_total` | Làm mới có phục hồi được không |
| `source_sql_qps` / `origin_connection_pool_wait` | Stale strategy có bảo vệ DB thật không |
| `redis_get_timeout_total` / `redis_memory_used` | L2 lỗi/retention có tốn chi phí không |
| `l1_eviction_total` / `jvm_gc_pause_p99` | Giữ stale L1 có gây memory pressure không |
| `invalidation_lag_ms` / `outbox_oldest_age` | Sau commit, cache biết version mới chậm bao lâu |
| `http_response_p95/p99` / `http_error_rate` | Người dùng thấy latency/error nào |

### Không để stale fallback che outage

Theo dõi một SLO **freshness riêng**:

\[
\mathrm{StaleServeRate}=
\frac{\mathrm{requests\ served\ stale}}
{\mathrm{requests\ eligible\ for\ this\ policy}}.
\]

Mẫu số **không phải toàn bộ API traffic** nếu các endpoint nhạy cảm hoàn toàn cấm stale. Một hệ thống có 200 OK rất cao nhưng stale p99 age chạm hard deadline liên tục vẫn cần cảnh báo.

### Những biểu đồ nên có

- Time series `source error rate` đối chiếu `SIE serve rate`.
- Heatmap `stale_age` theo cache namespace, endpoint class và lỗi nguồn.
- `hard_expired_rejected` đối chiếu `source unavailable` để biết mức suy giảm.
- Refresh queue depth/in-flight, coalesced count và source QPS.
- L1/L2 cache valid hit và evictions so với heap/Redis memory.
- Commit→invalidation lag, version mismatches và event backlog.
- API p95/p99, error rate cùng tỷ lệ response bị đánh dấu degraded.

Không đưa raw user ID, bearer token, cache key hay PII làm label cardinality vô hạn. Dùng outcome, endpoint class, namespace, tier, instance/shard và error class; log/trace chi tiết có kiểm soát, lấy mẫu theo sự kiện.

## 30. Bài tập thực hành: Catalog chịu lỗi nhưng Checkout phải đúng

Một ứng dụng thương mại có **8 Spring instances**, Caffeine L1 từng JVM, Redis L2 và PostgreSQL Catalog/Inventory. CDN đặt trước API. Catalog mô tả sản phẩm public có thể stale tối đa **5 phút**; bản tin khuyến mãi có `validUntil` riêng. Checkout không được bán vượt tồn hoặc chốt giá đã hết hiệu lực.

Hiện trạng:

```text
10:00:00  Catalog source trả product 42 version 17.
           softRefreshAt = 10:01:00
           hardExpiresAt = 10:05:00
           businessValidUntil = 10:04:00

10:01:30  Redis và Caffeine đều có v17.
           Catalog source timeout 300 ms.

10:02:00  Redis gặp network partition.
           Caffeine A còn v17, Caffeine B vừa restart.

10:03:00  Writer unpublish product 42 và COMMIT version 18.
           Event invalidation đang chờ trong outbox.

10:03:30  Replica còn version 17, primary version 18.

10:04:00  businessValidUntil của bản v17 kết thúc.
10:05:00  hardExpiresAt của bản v17 kết thúc.
```

**Yêu cầu:**

1. Phân biệt hai use case `GET /catalog/products/42` và `POST /checkout`: đường nào có thể serve stale, đường nào bắt buộc dùng nguồn?
2. Nếu source timeout tại 10:01:30, Caffeine A có thể trả v17 không? Những điều kiện nào cần đúng ngoài TTL?
3. Nếu B vừa restart và không có L1 entry trong khi Redis partition, B được phép “tự tạo” bản stale không?
4. Nếu source trả `NOT_FOUND` do product bị unpublish, vì sao không fallback v17?
5. Với event unpublish bị chậm trong outbox, liệu **TTL** một mình có đáp ứng yêu cầu dừng hiển thị ngay không?
6. Phân biệt `softRefreshAt=10:01`, `businessValidUntil=10:04`, `hardExpiresAt=10:05`. Lúc 10:04:00 có thể trả v17 không?
7. Request cần `minimumVersion=18` nhưng replica trả v17. Cần đọc primary/chờ hay được hạ minimumVersion?
8. Nếu loader v17 put sau event version 18, mô tả version floor/generation/CAS tại Redis.
9. Khi source phục hồi, cách nào ngăn 8 JVM refresh cùng hot key quá nhiều lần?
10. Nếu Redis down làm số nỗ lực gọi source tăng từ 1.000 lên 4.000 query/giây, đề xuất bulkhead, retry budget và fail-fast.
11. So sánh `stale-if-error` trong Spring coordinator với `Cache-Control: stale-if-error` tại CDN. Vì sao có thể cộng dồn tuổi nguồn?
12. Thiết kế HTTP headers/telemetry khi trả stale 200, không để CDN kéo dài bản đã quá deadline.
13. Xây dựng bảng kiểm thử với fake clock tại 10:03:59, 10:04:00 và 10:05:00.
14. Nếu Inventory source timeout sau reserve commit, vì sao không suy “chưa mua” từ stale stock hint? Nêu vai trò operation ID/idempotency.
15. Liệt kê metric cần cảnh báo khi source lỗi liên tục nhưng phần lớn API vẫn HTTP 200 stale.

### Gợi ý lời giải

- **10:01:30**: có thể serve v17 cho public Catalog khi chưa có revoke, scope đúng, value tin cậy, hard/business deadlines và minimumVersion còn hợp lệ; ghi nhận degraded.
- **B không có entry**: không có stale candidate để dùng; phải có bounded source fallback hoặc trả lỗi phù hợp.
- **Unpublish có hiệu lực ngay**: bắt buộc kiểm tra source/fence có guarantee tương ứng, không dựa vào eventual outbox + TTL nếu contract là zero stale.
- **10:04:00**: `now` đã bằng businessValidUntil; từ chối v17 ngay cả khi hardExpiresAt còn một phút.
- **Replica v17 dưới minVersion=18**: không được dùng; chờ/đọc nguồn đủ mới hoặc fail/defer.
- **Checkout**: conditional transaction, quote và quyền tại authoritative owner; không dùng cache hint để chấp nhận.
- **CDN**: max-age/SIE window không được vượt domain validity; đánh dấu degraded và tránh cache lại fallback gần hard deadline.

## 31. Checklist trước khi triển khai

- [ ] Đã định nghĩa dữ liệu nào được phép stale và use case nào **không bao giờ** được serve stale.
- [ ] Nguồn có thẩm quyền cho tồn kho, giá, số dư, quota và quyền được xác định.
- [ ] Cache stale chỉ hỗ trợ **đường đọc** được phép, không xác nhận command/side effect.
- [ ] Có sourceLoadedAt, softRefreshAt, hardExpiresAt, businessValidUntil và minimumVersion theo nhu cầu.
- [ ] Predicate eligibility kiểm tra mọi hard deadline sau timeout/refresh, không chỉ trước đó.
- [ ] Không reset tuổi nguồn khi copy L2 Redis → L1 Caffeine hoặc khi trả HTTP response.
- [ ] Đã phân biệt SWR (chủ động refresh) và SIE (fallback sau lỗi).
- [ ] Chỉ transient/network/overload errors đã whitelist mới kích hoạt SIE.
- [ ] `NOT_FOUND`, `FORBIDDEN`, revoke và trạng thái nghiệp vụ không bị đổi thành stale success.
- [ ] Cache key bao gồm tenant, locale, permission scope và schema theo use case.
- [ ] Đối với quyền thu hồi ngay, không dùng cached grant như nguồn quyết định.
- [ ] Caffeine physical expiry/refresh có policy rõ; logical hard deadline được kiểm tra riêng.
- [ ] Redis TTL mang retention budget, không là bằng chứng business validity.
- [ ] L1 nhiều JVM có event/TTL/reconciliation; Redis DEL không tự invalidate tất cả L1.
- [ ] Redis replication/failover và nguồn replica lag không làm mốc version hạ xuống âm thầm.
- [ ] Có version floor/generation/CAS chống loader cũ put sau invalidation.
- [ ] Khi event revocation tới, bản stale bị từ chối theo business policy.
- [ ] Có transaction-aware invalidation/outbox khi yêu cầu giữ bền event sau commit.
- [ ] Source retry có deadline, exponential backoff/jitter và ngân sách rõ.
- [ ] Có per-key single-flight, bounded executor, circuit breaker và source bulkhead.
- [ ] Không có Redis hoặc L1 candidate thì không “bịa” stale response.
- [ ] HTTP Cache-Control/stale-if-error/stale-while-revalidate không kéo dài dữ liệu quá hard/business deadline.
- [ ] Response degraded có metadata/telemetry rõ nhưng không rò thông tin nhạy cảm.
- [ ] Cache failure không làm nguồn chịu 10x QPS không giới hạn.
- [ ] Đã test bằng fake clock, load test, injection lỗi, replica lag, failover và recovery.
- [ ] Có alert stale age, SIE serve rate, hard expired rejects, source errors, refresh backlog, p99 và error budget.

## Kết luận

**Phục vụ bản cũ khi lỗi là một khả năng chịu lỗi có ranh giới, không phải quyền trả mọi dữ liệu đã hết hạn.** Với DATA_CACHING dùng Caffeine, Redis và Spring Cache, một snapshot có thể được phục vụ khi source tạm thời không khả dụng **chỉ nếu** use case cho phép, bản sao chưa vượt hard/business deadline, đúng tenant/quyền/version và chưa bị tín hiệu nguồn phủ định. Stale-if-error phải được phân biệt với stale-while-revalidate; TTL vật lý, Redis failover, HTTP cache và refresh bất đồng bộ không tự tạo bảo đảm nhất quán. Hãy giữ bất biến giao dịch tại nguồn có thẩm quyền, bảo vệ đường đọc bằng deadline/version guard và bảo vệ nguồn bằng single-flight, bulkhead, retry budget. Cuối cùng, đo riêng số lượt **đã trả stale vì lỗi**, độ tuổi và ảnh hưởng thực tế tới correctness, thay vì để một tỷ lệ HTTP 200 cao che khuất hệ thống đang suy giảm.
