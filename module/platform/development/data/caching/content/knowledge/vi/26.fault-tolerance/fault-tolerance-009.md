# Xử lý dữ liệu cache hỏng hoặc không giải mã được

## 1. Một cache HIT nhưng dữ liệu không dùng được: vấn đề thực tế

Trong chương **Khả năng chịu lỗi** của **DATA_CACHING**, cache nhằm giảm độ trễ và tải nguồn dữ liệu, nhưng mục tiêu ấy chỉ có ý nghĩa khi **tính đúng đắn, độ mới và dung lượng** được kiểm soát. Dữ liệu trong cache không phải lúc nào cũng đọc được: một key Redis có thể chứa JSON bị cắt cụt, DTO theo schema cũ, ciphertext không còn giải mã được hoặc payload đúng cú pháp nhưng sai tenant. Trong JVM, một object cache cũng có thể là sai kiểu hoặc bị mutate ngoài ý muốn.

Giả sử ứng dụng đang triển khai phiên bản mới:

~~~text
JVM A chạy v1:
  SET productCard::t17:42 = {"id":42,"price":129000}

JVM B chạy v2:
  cần {"id":42,"priceMinorUnits":129000,"currency":"VND"}

JVM B GET Redis key cũ:
  GET -> bytes tồn tại
  deserialize -> lỗi vì thiếu field / type/schema không tương thích
~~~

Trên phương diện Redis, đây là **GET thành công**; ở tầng ứng dụng, đây là **cache entry không dùng được**. Nếu code cứ retry GET hoặc xem exception như lỗi DB, API có thể trả 500 liên tục. Nếu code bắt mọi exception và trả null, lỗi dữ liệu có thể bị che; nếu tự động `DEL` mọi key lỗi, một tiến trình chậm có thể **xóa entry hợp lệ vừa được tiến trình khác sửa lại**.

Một luồng khác:

~~~text
Redis GET key -> bytes có mặt
Decode/decrypt -> FAIL
Ứng dụng đánh dấu CACHE_CORRUPT
Chỉ thử repair an toàn, có version/identity guard
Có thể fallback sang nguồn chính thức trong budget
Chỉ cache lại nếu dữ liệu nguồn đủ mới và ghi được an toàn
Nếu không xác minh: trả lỗi rõ hoặc fail closed
~~~

**Nguyên tắc:** cache chỉ là bản sao có thể tái tạo nếu nghiệp vụ đã xác nhận như vậy; dữ liệu hỏng không được “chữa” bằng cách đoán nội dung hoặc trả cho người dùng. Phải phân biệt lỗi cache với lỗi nguồn chính thức và lỗi bảo mật.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại cache MISS, expiration, stale, malformed bytes, schema mismatch, deserialize/decrypt failure, lỗi Redis transport và sự cố quyền truy cập.
2. Thiết kế định dạng value có `schemaVersion`, `typeId`, thời điểm, tenant scope và checksum/authentication metadata phù hợp.
3. Giải quyết lỗi cache GET của **Spring Cache, Redis và Caffeine** mà không che lỗi business method.
4. Khôi phục cache bằng targeted invalidation, reload từ nguồn, quota giới hạn và **compare-and-delete** để tránh xóa bản mới.
5. Lập kế hoạch rolling deploy và di trú serializer/schema mà không khiến toàn bộ key hot cùng MISS.
6. Đảm bảo payload lạ không dẫn đến deserialization gadget, decompression bomb, cross-tenant leak hay mất an toàn mã hóa.
7. Kiểm thử corruption, key rotation, concurrent writer, stale-fill, Redis outage và DB/source outage.
8. Đo lỗi cache riêng theo region/codec, DB load, p95/p99, stale-read và thời gian phục hồi.

## 2. Phân loại đúng hiện tượng trước khi quyết định xử lý

### 2.1. Sáu trạng thái đọc khác nhau

| Trạng thái | Redis/cache response | Ý nghĩa | Phản ứng cơ bản |
| --- | --- | --- | --- |
| `HIT_VALID` | Có value, giải mã/validate đạt | Có thể dùng nếu freshness và scope đạt | Trả value |
| `MISS` | Không có key/entry | Chưa cache, bị evict, bị xóa hoặc hết hạn | Nạp nguồn có giới hạn |
| `HIT_STALE` | Có value hợp lệ nhưng quá hạn nghiệp vụ | Dữ liệu cũ, **không phải malformed** | Revalidate/reload; stale fallback chỉ khi được phép |
| `HIT_CORRUPT` | Có bytes nhưng parse, decrypt, checksum hoặc schema validation lỗi | Entry không tin cậy hoặc không dùng được | Cách ly/repair, không trả thẳng |
| `CACHE_IO_ERROR` | Redis timeout, auth/TLS/network/connection error | Chưa biết key có tồn tại hay không | Circuit breaker, bounded fallback/fail |
| `SOURCE_ERROR` | Cache MISS/corrupt rồi DB/vendor bị lỗi | Nguồn chính thức không khả dụng | Chọn fail/fallback theo contract; không bịa dữ liệu |

`HIT_STALE` và `HIT_CORRUPT` có thể cùng tồn tại, nhưng không nên gộp. Một value stale có thể được phép sử dụng trong `stale-if-error` nếu hợp lệ và đủ an toàn; **value không giải mã được không có nội dung đáng tin để phục vụ stale**.

### 2.2. Bảng chẩn đoán theo lớp hỏng

| Tầng | Hiện tượng | Ví dụ | Phép kiểm |
| --- | --- | --- | --- |
| Storage bytes | Value bị cắt/trùng/chứa bytes không hợp lệ | JSON thiếu dấu đóng | Đọc raw bytes có kiểm soát, so checksum |
| Serialization | Sai data format | App mới đọc Java native blob cũ như JSON | Kiểm `serializerId`, content type, schema |
| DTO/schema | Field/enum/type thay đổi | `price` thành `priceMinorUnits` | Kiểm version, validator, migration |
| Compression | Codec hoặc dữ liệu nén lỗi | Gzip stream truncated | Giải nén có giới hạn size/ratio |
| Encryption | Sai `keyId`, tag, nonce hoặc ciphertext | AES-GCM authentication fail | Xác nhận KMS/key rotation, AAD, không trả plaintext |
| Semantic | Bytes parse được nhưng vi phạm nghiệp vụ | Giá âm, currency trống, revision quá cũ | Validate invariant, scope và freshness |
| Cache key | Key trỏ tới value của context khác | Tenant t17 nhận dữ liệu t18 | Kiểm prefix/key dimensions, lập sự cố bảo mật |
| Transport | Lỗi giao tiếp, không phải value | Redis timeout, TLS handshake fail | Connection/client/Redis metrics |
| Concurrency | Loader cũ ghi sau invalidate | Rev10 hồi sinh sau rev11 | Trace generation/revision và CAS |
| Runtime/JVM | Caffeine chứa wrong type hoặc mutable value | `ClassCastException` ở consumer | Generic/type contract, defensive copy |

Một exception ở deserializer **chưa chứng minh** bytes đã “hỏng vật lý”: có thể đúng chuẩn của **schema khác**, một key bị collision, cấu hình codec của một JVM sai hoặc deployment lệch phiên bản. Điều tra nguyên nhân trước khi purge rộng.

### 2.3. Các lỗi không được đánh đồng

~~~text
Redis GET trả nil:
    MISS, không có payload để parse.

Redis GET trả bytes:
    Có entry, cần kiểm byte length, codec, version, decrypt,
    deserialize, validate tenant/revision/freshness.

Redis GET timeout:
    Không có kết luận HIT/MISS; không mặc định DEL.

Spring method body ném BusinessException:
    Lỗi nghiệp vụ/nguồn, không tự gán là lỗi cache value.

Caffeine GET trả object sai loại:
    Lỗi hợp đồng kiểu/truy cập, không mặc định lỗi serialization.
~~~

Một handler quá rộng như `catch (Exception e) { return null; }` có thể biến **lỗi phân quyền, schema hoặc source** thành một cache MISS giả, khiến hệ gọi DB liên tục và che mất nguyên nhân.

### 2.4. Hư hỏng value khác Redis mất toàn bộ cache

- **Một key lỗi:** có thể target repair hoặc evict có điều kiện cho đúng key.
- **Một cache region lỗi:** có thể do đổi serializer/schema hoặc rollout phân mảnh phiên bản.
- **Mọi key lỗi:** cần nghi **config chung, dependency upgrade, key management, lớp mã hóa hoặc client deployment**, không lập tức xóa toàn bộ Redis.
- **Redis server không trả lời:** là vấn đề availability/transport, chưa có bằng chứng payload hỏng.
- **Dữ liệu có dấu hiệu bị sửa trái phép:** phân loại **security incident**, cách ly và điều tra trước khi auto-heal làm mất bằng chứng.

## 3. Thiết kế chính sách theo mức độ đúng đắn của dữ liệu

### 3.1. Bản sao có thể tái tạo và state không được mất

| Value được lưu | Có thể bỏ đi và nạp lại? | Nếu decode fail | Ghi chú |
| --- | --- | --- | --- |
| Public product card | Thường có | Bỏ qua cache, reload trong budget | Không trả thông tin sai locale |
| Search result/list DTO | Có, với source authoritative | Reload và targeted repair | Cần đúng tenant/filter |
| Bản dịch hoặc reference data | Có điều kiện | Reload theo version và TTL | Có thể stale có giới hạn |
| Authorization decision | Không được tùy tiện dùng stale | Fail closed hoặc xác minh nguồn | Quyền vừa thu hồi cần hiệu lực |
| Checkout price/inventory reservation | Không tự tin vào cache | Gọi nguồn authoritative/fail | Không dùng corrupted hoặc stale |
| Session/idempotency marker | **Không** thể coi là cache phụ trợ | Incident, fail theo hợp đồng | Xóa có thể gây thực thi nghiệp vụ lặp |
| One-time token/cryptographic state | Không tự “repair” bằng guess | Fail closed, điều tra | Giữ retention/forensic nếu cần |

**Khác biệt then chốt:** với `ProductCard` chỉ dùng hiển thị, reload từ DB có thể hợp lý; với idempotency record, “xóa key hỏng rồi thử lại” có thể khiến một giao dịch thanh toán bị tạo **hai lần**.
Khi nguồn bên ngoài trả `Cache-Control: no-store` hoặc hợp đồng cấm lưu dữ liệu, không được xem payload hỏng là lý do để override chính sách và ghi lại nội dung vào cache; quyền lưu và retention phải được kiểm tra trước repair.

### 3.2. Quy tắc xử lý lỗi theo dữ liệu, không theo exception class duy nhất

Ví dụ với sản phẩm hiển thị:

~~~text
GET Redis -> deserialize fail
    -> log lỗi có redaction và metric CACHE_CORRUPT
    -> enqueue repair có điều kiện / quarantine theo policy
    -> load authoritative ProductCard nếu trong budget
    -> validate fetched revision/tenant/schema
    -> guarded repopulate nếu không có writer mới hơn
    -> trả DTO nếu hợp đồng cho phép

Nếu DB cũng lỗi:
    -> không tự trả corrupted bytes
    -> cân nhắc fallback từ một bản lưu khác đã được xác thực
       và chưa vượt stale bound; nếu không có thì trả lỗi
~~~

Ví dụ với quyền truy cập:

~~~text
GET cached authorization -> decode fail
    -> không coi là ALLOW
    -> xác minh quyền từ nguồn authoritative
    -> nếu không thể xác minh: fail closed
    -> không lưu quyền ALLOW được suy đoán
~~~

### 3.3. Cần phân biệt ba hạn khác nhau

1. **Freshness limit:** dữ liệu phải mới tới mức nào so với commit/update nguồn.
2. **Cache residency:** được phép giữ bao lâu trong RAM/Redis và backups.
3. **Failure fallback bound:** nếu nguồn lỗi, một bản stale **đã được xác thực và được phép** có thể còn phục vụ thêm bao lâu.

Một value bị lỗi authentication tag, checksum hoặc tenant validation **không thể trở thành stale-allowed** chỉ vì vừa được cache 3 giây trước.

### 3.4. Cách phân loại severity trong vận hành

- `P0/P1`: cross-tenant leak, authorization bypass, data bị sửa trái phép, corrupted payment/idempotency state.
- `P1/P2`: nhiều region deserialize fail đồng loạt, DB/source quá tải do fallback, lượng 5xx cao.
- `P2/P3`: vài key public DTO sai schema, reload có giới hạn và không vi phạm freshness.
- `Informational`: entry cũ bị loại đúng chính sách trong rolling migration, chưa ảnh hưởng user/SLO.

Mức severity thực tế phụ thuộc tổ chức. Không kích hoạt auto-purge diện rộng trước khi biết có làm mất khả năng khôi phục dữ liệu hoặc forensic evidence hay không.

## 4. Nguyên nhân thường gặp và nguyên tắc điều tra root cause

### 4.1. Schema rollout không đồng bộ giữa ứng dụng và cache

~~~mermaid
sequenceDiagram
    participant A as Spring App v1
    participant C as Redis
    participant B as Spring App v2
    A->>C: SET key with v1 DTO bytes
    B->>C: GET same key
    C-->>B: Bytes v1
    B->>B: Decode with v2 DTO/schema
    Note over B: Failed required field / incompatible enum
~~~

Khi một key dùng chung giữa v1/v2, chuyện “v2 deserialize fail” có thể là **version compatibility**. Xóa tất cả key có thể làm giảm lỗi tạm thời nhưng tạo cache MISS storm; nếu v1 còn phục vụ, nó có thể lại ghi bytes cũ vào cùng namespace.

### 4.2. Cùng key nhưng serializer khác nhau

Một JVM dùng Java native serialization, JVM khác dùng Jackson JSON, hoặc một nơi lưu gzip và nơi kia đọc như plaintext JSON. Đường đi:

~~~text
Key namespace = svc:cache:productCard::42
Writer A serializer = Java binary
Reader B serializer = JSON
Result = decode failure despite Redis GET success
~~~

Kiểm tra **cache name, prefix, schema version, key serializer và value serializer** ở mọi instance. Không đủ để hai bên cùng kết nối Redis host.

### 4.3. Bytes sai do thao tác hoặc hạ tầng

Có thể gặp ghi nhầm key bằng CLI, manual repair, pipeline bug, payload bị truncate khi đóng gói, write path khác vô tình overwrite value hoặc lỗi storage rất hiếm. Redis `GET` không tự biết value có phải JSON hợp lệ hay không. Hãy đối chiếu writer IDs/trace/cách ghi trước khi quy kết Redis làm hỏng bytes.

### 4.4. Key management và cryptographic mismatch

Nếu payload được mã hóa ở tầng ứng dụng, lỗi có thể vì:

- `keyId` trỏ đến KMS key đã bị thu hồi/xóa hoặc chưa provision ở node mới.
- AEAD authentication tag không hợp lệ do ciphertext/AAD/nonce mismatch.
- Hai JVM dùng encryption context hoặc tenant AAD khác nhau.
- Key rotation làm app mới không đọc được ciphertext của key cũ.
- Decompression/parse được thực hiện sai thứ tự đối với encrypted-compressed body.

**Authentication failure** phải được xem là dữ liệu không tin cậy hoặc mismatch key/context; không bao giờ “thử giải mã kiểu kém an toàn”, bỏ qua tag, hoặc trả bytes một phần.

### 4.5. Value parse được nhưng không còn đúng nghiệp vụ

~~~json
{
  "tenantId": "t18",
  "productId": 42,
  "currency": "VND",
  "priceMinorUnits": -1,
  "revision": 10
}
~~~

Nếu caller đang ở tenant t17, JSON hợp lệ nhưng **không an toàn**. Kiểm tra business invariant như positive/valid amount, enum allowlist, revision monotonicity, tenant/account ID, timezone/locale, schema version và output shape sau decode. Những lỗi này cần được phân loại `CACHE_INVALID_SEMANTIC` hoặc security breach tùy tính chất, không chỉ “cache hit”.

### 4.6. Không quy một ClassCastException thành corruption ngay

Trong Caffeine, sai generic type hoặc key collision có thể làm consumer cast nhầm; dữ liệu có thể vẫn là object hợp lệ của một module khác. Cần xem cache key type, cache name và loader path trước khi chọn xóa key. Trong Hibernate, cache entity/collection region có giao thức riêng; không dùng manual JSON repair cho internal Hibernate cache entry.

## 5. Thiết kế value envelope: version, codec và kiểm tra toàn vẹn

### 5.1. Giá trị cần hợp đồng định dạng rõ ràng

Với DTO đơn giản, typed JSON serializer và namespace version có thể đủ. Khi nhiều JVM/phiên bản cùng ghi/đọc, hoặc có mã hóa/nén, nên định nghĩa **cache value envelope** với type ID, schema version, scope, dữ liệu nguồn và thông tin codec.

Ví dụ cấu trúc logic:

~~~json
{
  "format": "json",
  "schemaVersion": 4,
  "typeId": "ProductCard",
  "tenantScope": "t17",
  "resourceId": "product:42",
  "sourceRevision": 11,
  "fetchedAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:01:00Z",
  "payload": {
    "productId": 42,
    "name": "Bàn phím",
    "currency": "VND",
    "priceMinorUnits": 129000
  }
}
~~~

Dạng trên chỉ minh họa. Với payload binary, envelope có thể gồm magic bytes, `codecId`, `schemaVersion`, length, `keyId`, nonce, authentication tag và body. Mọi writer và reader phải đồng ý format contract; không chọn deserializer theo một type name tùy ý do payload không tin cậy tự đưa vào.

### 5.2. Phân biệt version của schema, dữ liệu và khóa mã hóa

| Trường | Nghĩa | Không phải |
| --- | --- | --- |
| `schemaVersion` | Version biểu diễn DTO/cache entry | Dữ liệu mới nhất |
| `sourceRevision` | Version được nguồn chính thức xác nhận | Codec version |
| `typeId` | Kiểu value được phép trong region | Class name được load tùy ý |
| `tenantScope` | Scope dùng để kiểm tra sau decode | Nguồn phân quyền duy nhất |
| `fetchedAt` | Thời điểm fetch nguồn | Cam kết nguồn chưa đổi |
| `freshUntil` | Giới hạn phục vụ value như fresh | TTL retention bắt buộc |
| `codecId` | JSON/CBOR/Protobuf + compression | Schema business |
| `keyId` | Khóa dùng mã hóa/authenticate | OAuth token của caller |
| `checksum/tag` | Phát hiện sửa đổi bytes hoặc chứng thực | Giấy phép sử dụng data |

**Schema version không phải business revision.** Một DTO schema v4 có thể chứa Product rev10 đã stale, còn DTO v3 có thể chứa rev11 mới hơn.

### 5.3. Không tin tenantScope trong payload như một quyền truy cập

Để tránh lộ dữ liệu chéo tenant:

1. Xác thực request, lấy **trusted tenant ID** từ security context.
2. Tạo key canonical với tenant, resource, projection, locale/currency khi cần.
3. Đọc raw bytes, kiểm envelope và giải mã theo codec allowlist.
4. Validate `tenantScope`/resource/key semantics và business invariants.
5. Chỉ trả value khi **authorization, schema và freshness** đều đạt.

Nếu mã hóa bằng AEAD, có thể đưa context của tenant, key namespace và schema vào **associated authenticated data (AAD)**. Không tin metadata plaintext không được xác thực để ra quyết định phân quyền.

### 5.4. Checksum khác xác thực chống giả mạo

Checksum hoặc hash không có khóa giúp phát hiện **lỗi ngẫu nhiên** nếu cơ chế lưu và kiểm đúng, nhưng kẻ có quyền sửa payload cũng có thể sửa checksum. Dữ liệu cần chống sửa giả nên dùng AEAD/HMAC với key management hợp lệ.

**Một lỗi AEAD authentication tag là không giải mã được một cách đáng tin**; tuyệt đối không bỏ qua tag rồi thử parse plaintext. Không tự phát minh cryptographic scheme; sử dụng thư viện đã được rà soát, quản lý nonce, key rotation, AAD và tiêu chí thất bại.

### 5.5. Thứ tự pipeline mã hóa/giải mã

Nếu writer:

~~~text
Typed domain DTO
   -> JSON serialize
   -> compression (nếu được phép)
   -> AEAD encryption (nếu được yêu cầu)
   -> Redis bytes
~~~

thì reader:

~~~text
Redis bytes
   -> size/format/magic/version/codec allowlist
   -> decrypt và verify AEAD tag (nếu encrypted)
   -> decompress với bound
   -> typed JSON parse với limits
   -> business/tenant/revision validation
   -> Validated domain DTO
~~~

Không giải nén ciphertext, không deserialize trước khi xác thực nếu payload được mã hóa, không tự chuyển sang codec yếu khi decrypt fail. Metadata nhạy cảm phải có chính sách encryption/redaction tương ứng.

### 5.6. Đặt giới hạn tài nguyên trước khi parse

Một value nhỏ bị nén có thể bung thành gigabytes. JSON có thể chứa recursion sâu hoặc mảng hàng triệu phần tử. Vì vậy giới hạn:

~~~text
maxRawBytes          = 256 KiB (minh họa)
maxDecompressedBytes = 1 MiB (minh họa)
maxCompressionRatio  = 32x (minh họa)
maxJsonDepth         = theo DTO và parser
maxArrayElements     = theo DTO
maxStringLength      = theo DTO
decodeCpuBudget      = theo request latency budget
~~~

Các ngưỡng chỉ để học, không phải production defaults. Redis `maxmemory` không bảo vệ một request deserialize value rất lớn khỏi heap pressure hoặc decompression bomb.

### 5.7. Phân loại failure rõ thay vì chỉ có "deserialize exception"

~~~text
CACHE_UNSUPPORTED_SCHEMA
CACHE_UNKNOWN_CODEC_OR_TYPE
CACHE_MALFORMED_BYTES
CACHE_CHECKSUM_MISMATCH
CACHE_DECRYPT_OR_AUTHENTICATION_FAILED
CACHE_SCHEMA_INVALID
CACHE_TENANT_SCOPE_VIOLATION
CACHE_REVISION_TOO_OLD
CACHE_VALUE_SIZE_LIMIT
~~~

Các tên trên là **loại lỗi ứng dụng**, không phải Redis error codes. Tách riêng giúp chọn repair, alert, key rotation hoặc xử lý security incident. Không tự động xóa mọi entry có `schemaVersion` cao hơn reader: đó có thể là entry hợp lệ do JVM mới hơn vừa ghi trong rolling deploy.

## 6. Luồng đọc an toàn và chính sách reload

### 6.1. Flow từ cache tới nguồn chính thức

~~~mermaid
flowchart TD
    R["Request đã qua xác thực"] --> K["Canonical key + trusted scope"]
    K --> G{"Cache GET"}
    G -- MISS --> S["Source load trong budget"]
    G -- "I/O ERROR" --> E["Circuit breaker / bounded bypass hoặc fail"]
    G -- "Có bytes" --> D{"Decode + validate"}
    D -- "HIT_VALID" --> H["Trả value đủ mới"]
    D -- "HIT_STALE" --> F["Revalidate hoặc stale-policy"]
    D -- "HIT_CORRUPT" --> Q["Ghi metric, quarantine/repair có điều kiện"]
    Q --> S
    S --> V{"Nguồn hợp lệ, đủ mới, đúng scope?"}
    V -- Có --> P["Guarded repopulate"]
    P --> A["Trả value theo contract"]
    V -- Không --> X["Trả lỗi/fail closed"]
~~~

**Đừng biến `CACHE_IO_ERROR` thành cache MISS**, vì khi Redis timeout bạn chưa biết key có tồn tại hay không. Và **đừng biến `HIT_CORRUPT` thành stale hợp lệ**: không có validated DTO để trả.

### 6.2. Dùng kiểu kết quả tường minh

Một API cache adapter tự thiết kế có thể trả:

~~~java
public sealed interface CacheLookup<T>
    permits CacheHit, CacheMiss, CacheCorrupt, CacheUnavailable {}

public record CacheHit<T>(
    T value, long revision, Instant freshUntil
) implements CacheLookup<T> {}

public record CacheMiss<T>() implements CacheLookup<T> {}

public record CacheCorrupt<T>(
    CacheCorruptionKind kind, String redactedKeyFingerprint
) implements CacheLookup<T> {}

public record CacheUnavailable<T>(
    CacheAccessFailureKind kind
) implements CacheLookup<T> {}
~~~

Đây là **hợp đồng minh họa**, không phải Spring Cache API sẵn có. Không kèm raw payload hoặc exception message chứa PII/secret vào metrics, logs và tracing labels.

### 6.3. Anti-pattern: catch-all rồi query DB

~~~java
try {
    return cache.get(key, ProductCard.class);
} catch (Exception ignored) {
    return repository.load(productId);
}
~~~

Cách này có thể che lỗi authorization/business logic, khiến outage Redis chuyển thành DB stampede và giữ key hỏng mãi. Thay vào đó, phân loại lỗi tại **GET/codec boundary**, chỉ fallback khi nguồn đủ budget và freshness/security contract cho phép.

### 6.4. Repair là một state machine

~~~text
CLEAN:
    value đọc được, đúng schema/scope và freshness.

SUSPECT:
    detect invalid/corrupt cache entry, không phục vụ value đó.

REPAIRING:
    một loader có quyền repair trong quota, đồng bộ generation.

RECOVERED:
    entry đã thay hợp lệ hoặc key trở lại MISS sạch.

QUARANTINED:
    evidence/entry đáng ngờ được bảo vệ, chưa cho tự dùng lại.
~~~

Không cần bắt buộc lưu từng state bằng một Redis key riêng. Điều quan trọng là **không retry vô hạn trên cùng bytes hỏng**, không tự động dọn evidence khi nghi tampering và không để repair job cũ xóa data mới.

### 6.5. Khi nào phải fail thay vì reload?

- Value là idempotency/transaction state **không thể tái tạo**.
- Bản cache nghi chứa data của tenant khác hoặc bị giả mạo.
- Source authoritative không khả dụng hoặc load vượt source budget.
- Cần xác thực quyền nhưng security service đang lỗi.
- Không có way chứng minh revision nguồn đáp ứng required minimum.
- Cache chứa data có ràng buộc retention/forensic cần bảo tồn để điều tra.

Trong những trường hợp đó, trả lỗi có kiểm soát, fail closed hoặc bắt đầu incident workflow là lựa chọn an toàn hơn việc **tự dựng DTO mặc định** cho khách hàng.

## 7. Spring Cache, RedisCacheManager và CacheErrorHandler

### 7.1. Lỗi decode thường phát sinh khi Cache.get

~~~mermaid
sequenceDiagram
    participant API as Controller
    participant PX as Spring cache proxy
    participant RC as RedisCacheManager
    participant SER as Value serializer
    participant DB as Authoritative DB
    API->>PX: Invoke @Cacheable method
    PX->>RC: GET logical key
    RC->>SER: Deserialize Redis bytes
    SER-->>RC: SerializationException
    RC-->>PX: Cache GET failed
    Note over PX: CacheErrorHandler: fail hay bypass
    PX->>DB: Nếu cho bypass: execute method body
    DB-->>PX: Validated DTO
    PX->>RC: Cache.put (có thể lỗi)
    PX-->>API: Value hoặc error theo policy
~~~

Đây là mô hình tổng quát; hành vi chính xác của cache interceptor, cách exception được wrap và lúc gọi error handler tùy phiên bản **Spring Framework/Spring Data Redis**. Nếu ứng dụng gọi `Cache.get` **trực tiếp** ngoài annotation hoặc decode trong method body, một `CacheErrorHandler` cấu hình cho annotation interceptor **không mặc định bắt tất cả lỗi đó**.

### 7.2. Cấu hình serializer theo cache name/type

~~~java
@Configuration
@EnableCaching
public class ProductCacheConfiguration {

    @Bean("productCacheManager")
    RedisCacheManager productCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration cfg =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(2))
                .computePrefixWith(
                    name -> "shop:cache:v4:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", cfg))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Ví dụ phù hợp với các version Spring Data Redis có constructor/DSL tương ứng; cần imports, DTO và connection configuration. **Typed JSON serializer không đọc được mọi bytes cũ chỉ vì nó biết class mới**. Khi schema v3/v4 không tương thích, phải có migration, dual reader hoặc namespace mới. Không bật deserialization polymorphic không giới hạn từ dữ liệu không tin cậy chỉ để giải lỗi.

### 7.3. @Cacheable có thể bỏ qua toàn bộ method body trên HIT

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1"
    )
    public ProductCard getCard(String trustedTenant, long productId) {
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

Khi Redis GET HIT/deserialize thành công, `repository.loadCard` không chạy. Vì vậy:

- Authorization không được chỉ đặt trong method body nếu cache HIT có thể bỏ qua.
- Product ID và trusted tenant phải tách key khi result phụ thuộc tenant.
- Nếu cache GET lỗi, application phải quyết định bypass hay fail theo policy.
- `unless` chỉ có ý nghĩa với result sau method execution; nó **không tự sửa bytes cache đã hỏng**.
- Self-invocation trong một bean có thể bypass Spring proxy và gây test misleading.

### 7.4. Cấu hình CacheErrorHandler một cách có chọn lọc

Spring Cache cung cấp `CacheErrorHandler` cho lỗi operations như `GET`, `PUT`, `EVICT`, `CLEAR`. Một policy minh họa:

~~~java
// Sơ đồ API, phần phân loại lỗi/repair cần ứng dụng tự triển khai.
@Configuration
@EnableCaching
public class CacheFailureConfiguration implements CachingConfigurer {

    private final CacheRepairScheduler repairScheduler;

    public CacheFailureConfiguration(
            CacheRepairScheduler repairScheduler) {
        this.repairScheduler = repairScheduler;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new SimpleCacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException error, Cache cache, Object key) {

                if (CacheFailures.isRecognizedDecodeFailure(error)) {
                    repairScheduler.scheduleBounded(
                        cache.getName(), key);
                    // Trả về bình thường: proxy có thể nạp từ nguồn,
                    // tùy Spring cache invocation semantics/version.
                    return;
                }

                throw error;
            }

            // Với PUT/EVICT/CLEAR giữ default propagation,
            // trừ khi một policy đã chứng minh an toàn hơn.
        };
    }
}
~~~

`CacheRepairScheduler` và `CacheFailures` là **thành phần do ứng dụng phải triển khai**, không phải Spring API có sẵn. Cần imports và kiểm tra `SimpleCacheErrorHandler`/`CachingConfigurer` của version được dùng. Với Spring Cache annotation integration, `CachingConfigurer#errorHandler` là cách khai báo error handler; không nên giả định chỉ tạo một bean tùy ý sẽ luôn được interceptor chọn trong mọi cấu hình.

**Lưu ý độ an toàn:**

- Chỉ return bình thường cho loại lỗi GET đã nhận dạng và có fallback capacity.
- Gửi repair bất đồng bộ có thể thất bại; không được tuyên bố key đã xóa.
- `CacheFailures` phải xem cause chain theo client/serializer version, không bắt mọi exception.
- `PUT` lỗi có thể được bỏ qua trong một read-only cache khi nguồn đã trả value đúng **và** policy cho phép, nhưng mặc định propagate khiến lỗi hiện ra.
- **Không âm thầm nuốt `EVICT`** sau DB commit hay revoke: người dùng có thể tiếp tục nhận stale value.
- Handler này không thay circuit breaker/source rate limiter cho các instance cùng sử dụng DB.

### 7.5. Nếu cần repair bytes hỏng, phải đi dưới abstraction

Khi `RedisCache` không giải mã được, Cache API mức cao có thể chỉ ném exception, không trả **raw bytes của entry** cho caller. Muốn compare-and-delete an toàn, adapter cần đọc raw Redis key/value theo serializer configuration hoặc sử dụng một tầng cache riêng quản lý codec/envelope.

`Cache.evict(logicalKey)` hữu ích khi xác định chắc key cần xóa và race được xử lý, nhưng **evict không có điều kiện** có thể xóa bản mới đã được tiến trình khác sửa. Khi correctness quan trọng, đừng để exception handler tự động gọi `cache.evict(key)` ngay mà chưa xét concurrency.

### 7.6. Không dùng một handler toàn cục làm vô hiệu hóa mọi kiểm soát

Nếu cùng Spring app có cache ProductCard có thể tái tạo, cache permission và idempotency state, một handler “mọi lỗi GET đều ignore, PUT/EVICT/CLEAR đều ignore” là nguy hiểm. Thiết kế theo **cache name/data class và operation**, hoặc tách managers/adapters khi chính sách khác nhau.

## 8. Caffeine L1, Redis L2 và lỗi cache không giống nhau

### 8.1. Caffeine lưu object trong JVM, không deserialize trên mỗi HIT

Với Caffeine in-process:

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

ProductCard value = local.getIfPresent(
    new ProductKey("t17", 42L));
~~~

L1 Caffeine thông thường giữ Java objects, nên không phát sinh JSON deserialize mỗi lần HIT. Nhưng có những lỗi khác:

- Value được mutate sau cache put → đối tượng đã cache thay đổi ngoài ý muốn.
- Consumer ép kiểu sai do raw type/generic misuse hoặc region collision.
- Loader bất đồng bộ hoàn thành với DTO chưa được validate.
- Cached object chứa lazy ORM proxy tham chiếu Session đã đóng.
- Cache key bỏ tenant/locale khiến dùng sai entity/DTO.
- GC/heap pressure khiến hiệu năng sụp dù value không corrupt bytes.

Dùng immutable DTO/record, typed keys, validate lúc populate và tránh cache trực tiếp mutable ORM entity. Không coi một `ClassCastException` trong business code là bằng chứng Redis bytes bị hỏng.

### 8.2. Hai tầng có thể che nhau

~~~text
L1 Caffeine HIT:
   Không đọc Redis L2; một key Redis lỗi có thể chưa lộ.

L1 MISS -> Redis GET:
   Redis value corrupt -> decoder error.

Redis đã được repair:
   JVM khác vẫn có L1 value cũ nếu invalidation bị mất.

Caffeine được clear:
   Nhiều JVM đồng thời xuống Redis/DB, có thể stampede.
~~~

Bởi vậy cần metrics theo **tier**, coherence gate/invalidation khi có L1 và chiến lược phục hồi không làm mọi node cùng nạp từ nguồn.

### 8.3. Khi gặp L2 corrupt, không nhất thiết clear toàn bộ L1

Nếu một key L2 bị corrupt nhưng L1 đang giữ **một DTO đã được validate và còn fresh**, policy có thể cho phép dùng L1; tuy nhiên phải kiểm revision/scope và bảo đảm chưa có invalidation mà L1 bỏ lỡ. Với key nhạy cảm, cần bypass cả hai tầng hoặc dùng revision watermark từ nguồn có thẩm quyền.

Không được lấy value L1 cũ **chỉ vì** Redis decode fail: đó là stale-if-error, chỉ được phép khi có absolute stale bound và bản L1 đã được chứng thực.

### 8.4. Hibernate L2 không tự sửa bằng RedisCacheManager

Hibernate second-level cache có region formats và concurrency contracts của `SessionFactory`/RegionFactory; nó khác Spring `RedisCacheManager`. Nếu Hibernate entity region bị incompatibility sau version rollout, xử lý theo **provider migration/eviction APIs** và transaction semantics; không giải mã Redis key tùy tiện như ProductCard JSON của Spring.

### 8.5. Bảo vệ nguồn khi L1/L2 cùng lỗi

Một lỗi serializer shared ở Redis có thể ảnh hưởng mọi JVM, dẫn đến hàng nghìn requests cùng fallback DB. Hạn chế bằng:

- Global/source concurrency limit, admission control và request deadline.
- Single-flight per-key tại mỗi JVM và coordination distributed khi cần.
- Không cache corruption marker vô hạn hoặc negative cache 5xx để che sự cố.
- Không preload toàn bộ key để sửa nhanh trước khi đo source headroom.
- Read-path fallback có circuit breaker và fail-fast khi source quá tải.

Một **cấu hình Spring Cache ngắn** không thay được những controls vận hành này.

## 9. Targeted repair an toàn: tránh xóa nhầm entry mới

### 9.1. GET lỗi rồi DEL có thể xóa dữ liệu hợp lệ

~~~mermaid
sequenceDiagram
    participant A as JVM A thấy X hỏng
    participant C as Redis
    participant B as JVM B repair
    A->>C: GET key -> corrupt bytes X
    B->>C: SET key = valid rev12 bytes Y
    A->>C: DEL key không điều kiện
    Note over C: Bản Y hợp lệ bị xóa nhầm
~~~

Một reader chỉ biết bytes X bị hỏng **tại thời điểm đã GET**, không có bằng chứng key vẫn chứa X khi hành động. Redis `DEL` không kiểm dữ liệu hiện tại, nên một recovery job chậm có thể xóa bản mới đã được node khác sửa.

### 9.2. Compare-and-delete nguyên tử trong Redis

Lua script minh họa:

~~~lua
-- KEYS[1]: physical Redis key
-- ARGV[1]: exact raw bytes của entry hỏng vừa đọc
local current = redis.call('GET', KEYS[1])

if current and current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end

return 0
~~~

Chỉ xóa khi key vẫn chứa **exact bytes X**. Nếu node khác thay bằng Y, script không xóa. Redis thực thi script atomically với các lệnh Redis khác trên node xử lý key.

Lưu ý:

- `ARGV[1]` phải giữ **binary bytes không mất mát**, không phải exception message, JSON text đã reserialize hoặc UTF-8 decode thay đổi dữ liệu.
- Nếu key đã hết TTL, return 0 là hợp lệ.
- Nếu key là Redis type khác string, `GET` có thể báo `WRONGTYPE`; xử lý riêng thay vì coi là corruption đã sửa.
- Không log raw bytes/PII/credentials để làm so sánh.
- Lua một key đơn giản; với multi-key compare/version trong Redis Cluster phải tuân thủ hash slot constraints.

### 9.3. Compare value chưa phải identity của writer generation

Nếu X→Y→X, so bytes X tại thời điểm cuối vẫn match. Nếu X thực sự hỏng, xóa nó có thể hợp lệ cho performance cache. Nhưng để biết **một bản ghi được ghi bởi writer generation nào**, cần generation/epoch hoặc phiên bản có nghĩa và được cập nhật nguyên tử.

Giữ payload lớn để truyền lại làm CAS-delete tăng bandwidth/memory. Có thể so một opaque token/revision được lưu nguyên tử cùng value, nhưng **checksum không có khóa không phải chứng thực chống giả mạo**. Không dùng digest khi muốn tránh collision/downgrade mà chưa đánh giá contract.

### 9.4. Xóa hỏng và reload từ nguồn là hai trách nhiệm khác

~~~text
1. Redis GET trả bytes X; decoder xác nhận corrupt.
2. Ghi metric, enqueue repair bounded; không trả X.
3. CAS-DEL nếu current vẫn == X.
4. Load authoritative source trong quota/deadline.
5. Validate tenant, schema, freshness, revision.
6. Guarded PUT nếu cache generation chưa bị writer thay.
7. Nếu put bị từ chối, re-read/revalidate và chọn response.
8. Không retry vô hạn khi cả cache và source đều lỗi.
~~~

**CAS-DEL bảo vệ thao tác xóa**, không bảo vệ việc một loader cũ ghi `rev10` sau khi writer đã commit `rev11`. Vì vậy cần một guard khác ở cache PUT.

### 9.5. Guarded put theo generation và revision

~~~text
product:{t17:42}:generation = 8
product:{t17:42}:requiredRevision = 11
product:{t17:42}:value = ProductCard rev11
~~~

Loader đọc `generation=8` trước khi gọi DB/source. Nếu event invalidation tăng generation thành 9, loader chỉ được put nếu generation vẫn 8 **và** loaded revision đáp ứng required revision. Check và PUT phải atomic tại nơi dùng chung (ví dụ script đúng khóa/hash slot trong Redis Cluster).

~~~text
observedGeneration = readGeneration(resourceKey)
loaded = loadFromAuthoritativeSource()

atomic:
    if generation == observedGeneration
       and loaded.revision >= minimumRequiredRevision:
        cache.value = loaded
        ACCEPT
    else:
        REJECT
~~~

Revision phải có trật tự đáng tin theo hợp đồng nguồn. DB replica có thể lag và trả rev10 sau commit rev11; ngay cả loader mới bắt đầu sau event cũng phải kiểm source revision.

### 9.6. Put bị từ chối không bảo đảm response đã đúng

Loader có thể đã nhận rev10; guarded PUT từ chối nhưng Java object rev10 vẫn có trong memory và API có thể trả rev10. Nếu endpoint **không cho stale**, cần revalidate/refetch hoặc fail theo policy **trước khi trả cho caller**.

### 9.7. Những trường hợp không nên auto-delete

- AEAD tag không hợp lệ, nghi payload tampering/key compromise.
- Transaction/idempotency/session state không thể tái tạo.
- Old reader không hiểu schema mới đang được writer khác dùng.
- Chưa xác minh physical key, cache region hoặc namespace.
- Phải bảo tồn evidence để điều tra security/compliance.
- Recovery từ source có thể gây overload nghiêm trọng, cần kế hoạch dần dần.

Tùy tình huống, **quarantine/bypass tạm thời, rollback reader hoặc chặn dùng cache** an toàn hơn xóa hàng loạt key.

## 10. Rolling deploy và di trú schema không gây deserialize storm

### 10.1. Một key dùng chung có thể bị hai phiên bản giành ghi

~~~text
Deployment:
  30% JVM dùng ProductCard schema v3
  70% JVM dùng ProductCard schema v4
  Redis vẫn có key productCard::t17:42
~~~

Writer v4 ghi payload schema v4; reader v3 không đọc được và tự xóa key; writer v3 ghi lại schema v3 rồi reader v4 lại lỗi. Hai nhóm JVM có thể liên tục xóa/ghi cùng key. Đây là **lỗi protocol tương thích**, không phải chứng cứ Redis làm hỏng vật lý.

### 10.2. Phương án A: namespace versioned

~~~text
shop:cache:v3:productCard::t17:42
shop:cache:v4:productCard::t17:42
~~~

Ưu điểm:

- Reader/writer v3 không đụng format v4.
- Rollback dễ: v3 vẫn có cache region riêng.
- Có thể retire v3 theo TTL, retention hoặc kế hoạch dọn key.

Đánh đổi:

- Cold MISS/warmup sau khi chuyển namespace.
- Tốn RAM tạm thời khi v3/v4 cùng tồn tại.
- Writer thay DB phải invalidate **mọi namespace còn phục vụ** hoặc dùng revision policy đáng tin.
- Cần source concurrency/rate budget cho đợt cache warming.

**Versioned namespace chỉ tách định dạng**, không tự làm mọi value mới về mặt nghiệp vụ.
Đây là một lựa chọn **schema migration** có kiểm soát: tách cache keyspace theo codec/schema version rồi thay đổi readers, writers và invalidation cùng kế hoạch.

### 10.3. Phương án B: dual reader với decoder registry hữu hạn

~~~text
Reader v4:
    schema v4 -> decode v4.
    schema v3 -> decode v3, migrate sang DTO v4 có validation.
    unknown version -> UNSUPPORTED_SCHEMA, không đoán.
~~~

Nếu hỗ trợ mapping đáng tin, reader mới có thể dùng entry schema cũ. Nhưng:

- Mỗi version dùng **codec allowlist** và size limit.
- Không bỏ field có ý nghĩa hoặc tự đặt default làm sai nghiệp vụ.
- Không deserialize class tùy ý từ type metadata.
- Không xóa unknown **future schema** mà node mới hơn vẫn cần.
- Phải có hạn kết thúc support v3 và test rollback.
- Ghi metric `decode_version{schema,region}` với label hữu hạn.

### 10.4. Phương án C: đọc cũ, ghi mới và di trú dần

Reader v4 có thể đọc v3, rồi chuyển kết quả sang **namespace v4** khi đủ budget; không ghi đè v3 khi các JVM v3 vẫn cần nó.

~~~text
GET v4 key
    HIT valid -> use
    MISS -> try read v3
        v3 valid and compatible -> migrate to v4, return
        v3 missing/unsupported -> source load, put v4
~~~

Migration phải tránh stale-fill: nếu DB đã commit revision mới hơn, không dùng v3 snapshot dù decode được. Không dual-write mọi key nếu chưa có invalidation cho cả hai namespaces và provider compatibility.

### 10.5. Ma trận triển khai

| Reader | Bytes v3 | Bytes v4 | Hành động |
| --- | --- | --- | --- |
| v3 | Hợp lệ | Không nhất thiết đọc được | Đặt ở namespace v3 |
| v4 chỉ hiểu v4 | Không đọc được | Hợp lệ | Namespace v4 hoặc migration |
| v4 dual-reader | Có thể migrate | Hợp lệ | Validate revision/schema/scope |
| v5 trong tương lai | Tùy thiết kế | Tùy thiết kế | Không mặc định xóa unknown bytes |

Đo `CACHE_UNSUPPORTED_SCHEMA` theo app release, serializer version và cache region. Nếu lỗi chỉ ở app bản cũ, **rollback/route traffic/cập nhật reader** có thể đúng hơn việc xóa cache.

### 10.6. Chuẩn bị trước khi deploy

- Test matrix **writer version × reader version**.
- Test `null`/negative marker/enum/optional fields và default behavior.
- Pin dependency-compatible ObjectMapper, modules và value serializer settings.
- Kiểm schema/version của encrypted envelope và các `keyId` cần được hỗ trợ.
- Kiểm namespace version và key prefix ở cả Redis/Caffeine.
- Đo source headroom khi một phần key v4 còn cold.
- Giới hạn refresh/prewarm, tránh stampede và Redis memory doubling ngoài budget.
- Test commit/invalidation cả v3/v4, cũng như rollback có thể đọc key cũ.
- Có kế hoạch giữ/dọn region cũ theo retention và security policy.

**Không coi unknown schema là corrupt và DEL ngay trên mọi JVM:** điều đó có thể tạo evict storm giữa two app releases.

## 11. Mã hóa cache value, key rotation và an toàn deserialization

### 11.1. Không phải mọi cache cần mã hóa ở tầng ứng dụng

Redis có thể được đặt trong private network với TLS/ACL và storage encryption của hạ tầng. Nếu application cần encrypt payload vì threat model/PII/tenant isolation, cần **codec có keyId và policy rotate**. Đừng tự thêm encryption rồi làm giảm khả năng đọc sau deploy mà không có kế hoạch.

### 11.2. Key rotation an toàn khi giá trị có TTL dài

~~~text
T0: Writer v1 encrypts với keyId=k1.
T1: Writer v2 bắt đầu dùng keyId=k2 để tạo entry mới.
T2: Readers vẫn có k1 và k2 (đúng quyền), đọc entry cũ.
T3: Dần dần re-encrypt hoặc để k1 entries hết hạn.
T4: Chỉ retire k1 sau khi xác minh không còn dữ liệu cần đọc
    theo retention/backup/rolling deploy policy.
~~~

Nếu KMS key k1 bị **compromise** hoặc phải revoke ngay, việc còn giữ k1 cho cache vì hit rate không phải quyết định an toàn. Phải ưu tiên security response, invalidation và fail closed theo chính sách. Với cache tái tạo được, **bỏ old encrypted entry rồi fetch lại authoritative source** có thể an toàn hơn cố dùng key bị thu hồi.

### 11.3. Lỗi decrypt không phải lúc nào là tampering

Có thể là:

- Sai encryption key do environment/tenant mapping.
- KeyId chưa được provision ở node vừa deploy.
- KMS timeout/unavailable, **không phải ciphertext invalid**.
- AEAD tag mismatch do AAD khác, raw ciphertext bị thay hoặc key sai.
- Ciphertext bị cắt, nonce/format thiếu.
- Old app thiếu thuật toán/provider mới.

Phân loại `KEY_UNAVAILABLE`, `KMS_IO_ERROR`, `UNSUPPORTED_KEY_ID` khác `AUTHENTICATION_TAG_FAILED`. **Không tự xóa key khi KMS timeout**; khi KMS phục hồi entry cũ có thể đọc được bình thường.

### 11.4. AEAD tag phải được xác minh trước khi dùng plaintext

Với AES-GCM hoặc AEAD tương đương, chỉ dùng plaintext khi decrypt và tag verification thành công. Không parse một phần plaintext ra DTO khi tag fail, không downgrade sang “legacy no-encryption” nếu bytes đã khai báo format encrypted nhưng bị lỗi.

Khi sử dụng AAD, những chiều như tenant, region, schema version và key identity cần được xây từ **trusted context**, không từ header do caller tùy chỉnh. Mã hóa không tự giải quyết authorization; caller vẫn cần quyền trước cache HIT.

### 11.5. Deserialization từ cache cũng phải là một trust boundary

Một Redis endpoint chia sẻ giữa nhiều services, lỗi ACL, hoặc key bị ghi thủ công có thể đưa bytes không mong đợi vào JVM. Các biện pháp:

- Tránh Java native deserialization cho bytes không tin cậy.
- Không bật Jackson default typing mở cho mọi subtype/class.
- Dùng typed DTO/record và deserializer có **allowlisted types**, không chọn class qua `Class.forName` từ payload.
- Ràng buộc JSON depth, string/array sizes và byte limits.
- Validate enums, currency, tenant, resource, revision và business invariants.
- Không log token/PII trong exception message hoặc raw payload.
- Phân vùng Redis/ACL theo ứng dụng khi có nhiều writers.
- Đảm bảo Quarantine raw samples có retention và RBAC, không thành kho chứa PII vô hạn.
- Nếu repair/fallback cần gọi lại nguồn, không lấy URL hoặc host trực tiếp từ bytes cache không tin cậy: đó là nguy cơ **SSRF**; dùng endpoint được cấu hình và allowlist.

### 11.6. “Decode được” vẫn có thể bị poisoning

Một payload như:

~~~json
{
  "tenantId": "t18",
  "productId": 42,
  "currency": "USD",
  "priceMinorUnits": 999,
  "revision": 11
}
~~~

là JSON hợp lệ, nhưng không tương đương kết quả được phép trả cho tenant t17. Validate **semantic scope** và resource identity sau deserialize. Nếu mismatch, ưu tiên security incident, không chỉ tự xóa key rồi cho rằng đã sửa xong lỗi phân quyền.

### 11.7. KMS/key failure có thể tạo cache-miss storm giả

Nếu tất cả Redis values đều encrypted nhưng KMS chậm/không khả dụng, hàng nghìn GET có thể bị fail-decrypt. Nếu code tự xem mọi lỗi là corrupt rồi DELETE + reload, hệ có thể phá cache hợp lệ và gây DB/source overload.

Policy phù hợp: circuit breaker cho KMS, phân biệt `KMS_UNAVAILABLE` với `AUTH_TAG_INVALID`, không xóa trong outage, bounded authoritative fallback/fail closed, và một đường phục hồi sau khi key service hoạt động lại.

## 12. Fallback và bảo vệ nguồn khi cache hỏng hàng loạt

### 12.1. Đừng để một serializer bug thành DB outage

~~~text
T0: 20 JVM, 10.000 GET request/giây, Redis HIT 95%.
T1: Một deployment đổi serializer không tương thích.
T2: 80% Redis GET có bytes nhưng decode fail.
T3: Mỗi request lỗi gọi DB không giới hạn.
T4: DB connection pool cạn, API p99 và 5xx tăng.
~~~

Hệ thống có thể hỏng nặng hơn khi có cache so với không cache vì **mọi caller đồng thời đổ về nguồn**. Một `CacheErrorHandler` “ignore GET decode error” chỉ là **cho phép đi tiếp**, không phải bảo đảm tính sẵn sàng. Phải ghép với **source bulkhead, rate limiter, circuit breaker và deadline**.

### 12.2. Phân biệt lỗi hệ thống và lỗi chỉ một key

| Tín hiệu | Giả thuyết | Hướng đầu tiên |
| --- | --- | --- |
| Một key malformed, các key khác bình thường | Manual bad write hoặc payload riêng | Targeted repair sau validate |
| Mọi key cùng region lỗi sau deploy | Codec/schema incompatibility | Rollback/cách ly namespace, không purge ồ ạt |
| Lỗi tập trung ở một JVM | Node config/serializer/KMS khác | Cách ly node, so version/secret/config |
| Mọi region trên mọi JVM lỗi | KMS/Redis outage hoặc shared config | Điều tra infrastructure, hạn fallback |
| Một tenant lỗi, tenant khác bình thường | Auth scope/keyId/tenant serializer mismatch | Bảo vệ tenant isolation |
| Lỗi chỉ trên values mới | Writer serialization/format bug | Stop writer, versioned rollback |
| Key càng mới càng lỗi, CAS repair thất bại liên tục | Concurrent writer tạo bytes hỏng | Sửa writer, đừng retry xóa |
| DB QPS tăng sau cache clear | Stampede/cold-start | Stop broad purge, source limiter |

Các giả thuyết không phải kết luận. Cần kết hợp traces, phiên bản ứng dụng, histogram errors và source revision để định hướng điều tra.

### 12.3. Giới hạn tải nguồn ở cả ba mức

1. **Per-key single-flight:** nhiều thread cùng JVM/key chờ một loader, không nạp lặp.
2. **Per-service/per-tenant concurrency limit:** giới hạn tổng số key đang nạp từ nguồn trong một JVM.
3. **Global quota/shared limiter:** khi nhiều JVM cùng chịu chung DB pool hoặc vendor quota, tránh mỗi JVM tự dùng toàn bộ ngân sách.
Khi nhiều request đồng thời nạp lại một hot key hoặc cả vùng cache lỗi, đây là **cache stampede**. Single-flight theo một key không đủ nếu hàng nghìn key khác nhau cùng lỗi; phải có cả global source budget.

~~~text
if cache corrupt:
    attempt repair scheduling once/key/fingerprint

if sourceLimiter.acquireBeforeDeadline():
    sourceResult = load()
    validate + guarded put
else:
    return controlled error / valid stale fallback if permitted

always:
    release permit in finally
    do not cache timeout or 5xx as a valid ProductCard
~~~

Pseudo-code không phải Spring API sẵn có. Nếu rate limiter bị fail-open trên mọi JVM trong outage, nó có thể không còn bảo vệ DB; cần định nghĩa behavior của limiter failure tùy nghiệp vụ.

### 12.4. Deadline bao trùm cả cache, decode và nguồn

Ví dụ request có budget 200 ms:

~~~text
Request total budget: 200 ms
  Redis GET + network: <= 15 ms
  Decode/validate: <= 10 ms
  Repair scheduling: nonblocking, <= 2 ms
  DB/source load: <= 120 ms nếu còn budget
  Response serialization: phần còn lại
~~~

Các mốc minh họa, không phải cấu hình đề xuất chung. Không retry Redis GET 5 lần × 300 ms rồi query DB 1 giây trong API có SLO p99 200 ms. Queue wait, fallback, retry, source connection acquisition và response build đều chiếm deadline.

### 12.5. Stale-if-error chỉ dành cho value đã kiểm chứng

~~~text
Bản A: decode valid, sourceRevision=10, freshUntil qua rồi,
       staleUntil vẫn còn, endpoint cho phép stale.
       -> có thể dùng sau khi source lỗi theo policy.

Bản B: JSON parse failed hoặc AEAD tag failed.
       -> không có validated domain value để serve stale.

Bản C: schema valid nhưng tenant t18, caller tenant t17.
       -> security violation; tuyệt đối không serve.

Bản D: đã được validate trước đó ở L1, vẫn đủ scope,
       nhưng có webhook revoke/revision bắt buộc.
       -> không dùng nếu không đáp ứng required revision.
~~~

Không tạo “đường đặc biệt khi lỗi” bỏ qua authorization hoặc tăng stale window vô hạn. Nếu endpoint cần giá chính thức/permission hiện hành, fail closed hoặc authoritative source read là hợp đồng đúng.

### 12.6. Repair queue phải bounded và idempotent

Một số phương án:

~~~text
Repair job identity:
    cacheName + canonicalKeyFingerprint + observedBytesFingerprint
    + schemaVersion + detectionWindow

Queue policy:
    dedupe per key
    max backlog + backpressure
    retry with exponential backoff and jitter
    bounded attempts + dead-letter/reconciliation
    no concurrent repair storm for same key
    checkpoint only after durable required steps
~~~

Nếu job lưu raw value để compare-and-delete, phải xem đó là **dữ liệu nhạy cảm** có retention/ACL/encryption phù hợp. Một job cũ có thể được thực thi sau khi key đã được repair; nó phải kiểm current state trước khi delete/put, không giả định event đến đúng thứ tự.

### 12.7. Không negative-cache lỗi decoder như NOT_FOUND

Một corrupted cache entry không chứng minh resource không tồn tại. Không lưu marker `NOT_FOUND` 5 phút chỉ vì deserializer fail hoặc DB đang timeout. Negative caching chỉ dành cho **kết luận nghiệp vụ từ nguồn đủ tin cậy**, với TTL và scope riêng, không thay error handling.

### 12.8. Redis unavailable và value corrupt cần hai circuit breakers/metrics

Nếu Redis connection timeout, mở breaker cache có thể hợp lý để giảm lệnh vô ích. Nếu Redis vẫn GET nhanh nhưng nhiều payload v4 không đọc được ở JVM v3, breaker Redis network **không chữa compatibility**.

Tách các counters và hành động:

~~~text
cache_io_error -> kết nối, timeout, Redis availability
cache_decode_error -> serializer, payload bytes
cache_schema_unsupported -> reader/writer compatibility
cache_scope_violation -> security
source_fallback_rejected -> capacity protection
source_failure -> DB/vendor chính thức
~~~

Một dashboard gom tất cả thành `cache_miss` sẽ che nguyên nhân và dễ dẫn tới giải pháp sai như tăng TTL hoặc nâng Redis RAM.

## 13. Observability, triage và các chỉ số phải đo cùng nhau

### 13.1. Ma trận đo lường

| Nhóm | Metric có ích | Phạm vi nên giới hạn |
| --- | --- | --- |
| GET cache | HIT/MISS/IO_ERROR/DECODE_ERROR theo cache name | Không dùng raw key làm label |
| Codec | Decode failures theo `codecId`/schema version | Version có tập hữu hạn |
| Corruption | Checksum/tag/schema/scope failures | Không log raw ciphertext/plaintext |
| Recovery | Repair attempts, success, CAS mismatches, retries | Phân biệt targeted vs broad |
| Runtime | Redis GET/SET/DEL latency và timeout | Client side và Redis server |
| App response | HTTP 5xx, p50/p95/p99, deadline exceeded | Tính cả request lỗi |
| Source | DB queries/s, pool wait, p99 | Phát hiện fallback storm |
| Cache memory | Redis used_memory/RSS, eviction/expiration | Không quy hết decode fail cho memory |
| Caffeine | L1 HIT/MISS, heap usage, GC pause | Per-JVM |
| Freshness | Revision mismatch, age-at-serve, stale violations | Tính từ nguồn chính thức khi có signal |
| Security | Tenant/scope mismatch count, keyId anomalies | Ưu tiên incident |
| Deploy | Reader/writer build and codec version | Dò lỗi theo release |
| Reconciliation | Queue backlog, oldest corrupt age, repair lag | Xem độ dài sự cố |

Nếu Redis có `keyspace_hits` cao nhưng Spring deserialize fail, **Redis server HIT khác application-valid HIT**. Nên đo tách:
- Raw Redis GET hit.
- Application decode/validation success.
- Valid result đáp ứng freshness/security và thật sự được trả.

### 13.2. Công thức hit rate có ý nghĩa

~~~text
valid_cache_hit_rate
   = number_of_valid_and_accepted_cache_hits
     / number_of_cache_lookup_attempts

corrupt_hit_rate
   = number_of_gets_returning_invalid_payload
     / number_of_gets_returning_bytes

source_fallback_rate
   = source_loads_triggered_by_cache_issue
     / overall_source_loads
~~~

Công thức chỉ hữu ích khi counters có **scope/outcome và window** nhất quán, không đếm đôi một request có retry. Hệ có Redis + Caffeine nên đo riêng từng tier. Một byte HIT nhưng không giải mã được **không được đếm là business cache HIT thành công**.

### 13.3. Error fingerprints không chứa PII

Thay vì log:

~~~text
ERROR corrupt key=customer:nguyenvana@example.test
value={"token":"secret","address":"..."}
~~~

ghi:

~~~text
WARN cache_decode_failure
  cacheName=productCard
  codecVersion=4
  errorKind=CACHE_SCHEMA_INVALID
  keyFingerprint=HMAC_digest_truncated
  appBuild=release-2026-12
  payloadSizeBytes=812
  retryDecision=bounded_source_fallback
~~~

`keyFingerprint` cần dùng phương pháp không vô tình lộ PII qua dictionary attack; với key có entropy thấp/nhạy cảm, HMAC có secret quản lý đúng tốt hơn hash trần. Không dùng full fingerprint làm Prometheus label có cardinality vô hạn; đưa vào protected trace/log nếu được phép.

### 13.4. Alert theo tác động thay vì chỉ một exception

Các alert hữu ích:

- Decode failure rate tăng mạnh sau deploy, đặc biệt > một cache region.
- Ứng dụng mới lỗi, ứng dụng cũ vẫn đọc được cùng keyspace.
- KMS key unavailable hoặc AEAD tag failures tăng.
- Targeted repair CAS failure tăng, nghi concurrent writer mismatch.
- Bounded source fallback bị từ chối nhiều, DB pool wait hoặc QPS tăng.
- API p99/5xx error budget xấu đi do decode path.
- Stale-read violations, security scope mismatch hoặc corruption ở state không thể tái tạo.
- Repair queue lag lâu, oldest corrupted key age vượt thời hạn vận hành.

Không coi **0 decode errors** là điều kiện duy nhất để tuyên bố khắc phục: nếu hệ bỏ qua cache hoàn toàn, lỗi decode có thể giảm nhưng DB QPS và latency tăng. Cần kiểm đủ correctness, source load và API availability.

### 13.5. Làm thế nào phân biệt lỗi hàng loạt do rollout?

Tương quan theo:

~~~text
Cache region: productCard
Writer appBuild: v4
Reader appBuild: v3
Schema in envelope: 4
Reader maximum supported schema: 3
First failure: đúng mốc bắt đầu canary rollout
Redis GET latency: bình thường
DB/source QPS: tăng vì fallback
~~~

Khả năng cao là **incompatible reader**, không phải network Redis lỗi. Hành động có thể là roll forward reader, tách namespace hoặc dừng writer mới; **tăng Redis memory** không giải quyết mismatch.

### 13.6. Đừng lấy trung bình p99 giữa các JVM

Một node đang lỗi codec có thể p99 rất xấu, 19 node còn lại bình thường. Nếu lấy trung bình p99 từng node, bạn che được đuôi phân bố request chung. Dùng histogram/raw observations trên cùng route/status/workload, báo riêng node/build affected và failed requests.

### 13.7. Giới hạn dữ liệu điều tra

Việc giữ raw corrupted bytes để forensic có thể hữu ích nhưng tạo risk về PII/secret/license. Nếu cần:

- Quarantine ở nơi có access controls và encryption.
- Chỉ giữ mẫu tối thiểu, TTL retention và data-owner approval.
- Không gửi payload tới hệ telemetry công khai hoặc paste vào ticket thiếu bảo mật.
- Theo dõi người truy cập evidence và deletion policy.
- Với suspected tampering, bảo tồn evidence trước broad cleanup theo incident procedure.

**Repair tự động và điều tra an ninh không phải cùng một quy trình**; đừng thiết kế auto-heal xóa mọi dấu vết của cuộc tấn công tiềm năng.

## 14. Kiểm thử tích hợp: chủ động tạo dữ liệu hỏng và buộc xảy ra race

### 14.1. Unit test codec và integration test cache khác nhau

| Lớp kiểm thử | Xác minh | Không tự chứng minh |
| --- | --- | --- |
| Unit test `CacheValueCodec` | Version/format/schema/scope/limits/decrypt handling | Redis key prefix, Spring proxy |
| Spring `@Cacheable` integration | CacheErrorHandler, GET/PUT, source load | Redis network/Cluster nếu chỉ dùng fake |
| Redis/Testcontainers | Raw value corruption, TTL, wrong type, serialization | Multi-JVM concurrency nếu chỉ một context |
| Two-process integration | Shared Redis, CAS-delete và guarded put | Full production load |
| Fault/chaos staging | Redis outage, KMS outage, source failure, rolling deploy | Production SLO nếu traffic chưa đại diện |
| Security tests | Cross-tenant, malformed payload, untrusted type metadata | Authorization policy nếu chỉ mock everything |

Không dùng `MapCache` fake để kết luận Redis Lua script atomic hoặc Redis Cluster multi-key operation an toàn. Ngược lại, unit test codec có thể dùng bytes tự tạo mà không cần Redis, giúp bắt lỗi mapping rẻ và lặp lại được.

### 14.2. Codec test nên bao phủ happy path và failure path

~~~text
valid v4 JSON -> decode ProductCard v4 thành công.
valid v3 JSON + explicit migration -> mapping v4 hợp lệ.
unknown schema v5 -> UNSUPPORTED_SCHEMA, không auto-DEL.
truncated JSON -> MALFORMED_BYTES.
missing required currency -> SCHEMA_INVALID.
invalid enum hoặc price âm -> SEMANTIC_INVALID.
payload tenant t18 với trusted tenant t17 -> SCOPE_VIOLATION.
wrong typeId trong productCard region -> TYPE_MISMATCH.
raw bytes vượt maxRawBytes -> RESOURCE_LIMIT.
compressed payload bung vượt maxDecompressedBytes -> RESOURCE_LIMIT.
AEAD tag invalid -> AUTHENTICATION_FAILED, không trả partial plaintext.
KMS timeout -> KMS_UNAVAILABLE, không tự coi ciphertext hỏng.
old keyId hợp lệ trong rotation window -> decode thành công.
keyId đã revoked -> fail closed hoặc chính sách chuyên biệt.
~~~

Một decoder nên xử lý **tất cả bytes** từ cache như input có thể không hợp lệ. Test giới hạn CPU/heap/nesting bằng payload nhỏ có thể tạo amplification, tránh dùng dữ liệu PII thật hoặc bí mật thật làm test fixture.

### 14.3. Testcontainers Redis: tạo một key chứa JSON lỗi

Ví dụ khung với Redis Testcontainers và Spring Boot; cần imports, bean `ProductQueryService`, repository mock/fake và policy `CacheErrorHandler` đã cấu hình.

~~~java
@Testcontainers
@SpringBootTest
class CorruptRedisCacheIntegrationTest {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate rawRedis;
    @Autowired ProductQueryService query;

    @Test
    void corruptJsonDoesNotBecomeSuccessfulCacheHit() {
        String physicalKey =
            "shop:cache:v4:productCard::t17:42";

        // Đây là Redis test cô lập, KHÔNG phải production Redis.
        rawRedis.opsForValue().set(
            physicalKey, "{broken-json",
            Duration.ofSeconds(30));

        // Policy 1 (strict): expect decode exception.
        // Policy 2 (explicit fallback): expect source load,
        // rồi cached result valid. Chọn MỘT policy theo thiết kế.
        // Test outcome, source call count và corrupt metric.
    }
}
~~~

Image tag minh họa một Redis test version cố định, không phải tuyên bố bản mới nhất. **StringRedisTemplate** trong ví dụ inject bytes UTF-8 được qua serializer string; với blob binary/encrypted, dùng byte-oriented test writer để không phá payload một cách vô ý. Test phải có **các assertions thực tế** theo một policy được chọn, không coi skeleton có comment là test đầy đủ.

### 14.4. Test @Cacheable và CacheErrorHandler qua Spring proxy

Một scenario chuẩn:

~~~text
1. Seed key productCard::t17:42 với malformed bytes.
2. Reset repository read counter và cache error metrics.
3. Gọi ProductQueryService qua Spring bean, không dùng new.
4. Nếu policy ignore GET decode error:
     repository được gọi đúng một lần, không flood;
     response có DTO nguồn đã xác thực;
     repair queue có job hoặc entry được sửa an toàn.
5. Gọi lại sau repair:
     HIT valid; repository counter không tăng.
6. Nếu policy strict:
     propagated exception đúng loại và không có data leak.
7. Kiểm GET error count khác MISS count.
~~~

Test riêng `CacheErrorHandler` khi lỗi cache PUT, EVICT và CLEAR. Đặc biệt, **EVICT thất bại sau DB commit** không được âm thầm coi là success nếu yêu cầu freshness chặt.

### 14.5. Test compare-and-delete khi một writer khác đã sửa

~~~text
Initial: Redis key = corrupt bytes X.

Thread A:
    GET X; decoder xác nhận corrupt.
    signal seenCorrupt.
    wait continueRepair.

Thread B:
    wait seenCorrupt.
    SET same key = valid bytes Y (rev12).
    signal continueRepair.

Thread A:
    execute compare-and-delete(key, expected=X).

Expected:
    result == 0.
    GET key vẫn là Y, decode thành công.
~~~

Một case đối chứng:

~~~text
Initial: Redis key = corrupt bytes X.
Không có writer khác.
compare-and-delete(key, expected=X) -> result == 1.
Redis GET key -> nil.
~~~

Dùng `CountDownLatch`/barrier với timeout thay vì `Thread.sleep` ngẫu nhiên. `DEL` vô điều kiện ở case thứ nhất sẽ phá test, đúng mục đích phát hiện race. Script dùng binary bytes chính xác, không so JSON tái serialize.

### 14.6. Test stale-fill với generation guard

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Pseudocode trong test adapter:
long epoch = coordinator.readGeneration("t17", 42L);

ProductCard rev10 = fakeSource.loadRevision(42L, 10);
loadedOld.countDown();

if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean stored = coordinator.putIfGenerationMatches(
    "t17", 42L, epoch, rev10);
~~~

Thread điều phối đợi `loadedOld`, commit rev11 và advance generation, rồi mở `allowPut`. Kỳ vọng `stored=false` và response sau không đọc rev10 ngoài freshness contract. `coordinator` là abstraction tự xây, **không phải API có sẵn của RedisCacheManager**. Nếu policy yêu cầu response luôn mới, test phải xác nhận loader không trả rev10 khi put bị reject.

### 14.7. Fault injection theo thành phần

| Sự cố | Cách test | Kỳ vọng |
| --- | --- | --- |
| Redis GET timeout | Network proxy chặn kết nối test | CACHE_IO_ERROR, bounded fallback/fail |
| Redis SET OOM | Redis test `noeviction` và memory pressure | Không báo put success giả |
| Key sai Redis type | Seed list/hash vào key kỳ vọng string | WRONGTYPE được phân loại, không DELETE mù |
| JSON v3 vs reader v4 | Seed payload cũ/rollout hai clients | Migration hoặc namespace isolation |
| Unknown future schema | Seed v5, reader v4 | Không tự xóa valid future-version entry |
| KMS unavailable | Fake KMS timeout | Không coi ciphertext hỏng |
| AEAD tag mismatch | Flip bit trong ciphertext test | Fail integrity, không trả plaintext |
| Decompression bomb | Small compressed payload bounded | Bị chặn trước OOM |
| DB down + corrupt value | Fake source timeout | Không trả corrupt/placeholder giả |
| Source replica lag | Loader đọc rev10, required rev11 | Không repopulate rev10 |
| 20 JVM decode cùng lỗi | Multi-process load | DB/source QPS trong budget |
| Expired key | Đợi TTL hết theo kiểm thử có timeout | MISS, không đếm là corrupt |
| Cache null/negative marker | Seed marker hợp lệ | Không nhầm 404 và decode failure |
| Tenant mismatch | Seed t18 under t17 key | Không trả value, security metric |
| Post-commit EVICT error | Simulate Redis write fail | Durable retry/incident theo policy |

Không inject `FLUSHALL`, `CONFIG SET maxmemory`, network partition hay malformed critical state vào Redis production hoặc shared environment. Dùng sandbox với secrets giả, controlled traffic và rollback.

### 14.8. Test two-instance và rolling schema compatibility

Một phép thử có hai JVM độc lập:

~~~text
JVM A (v3) và JVM B (v4) dùng chung Redis:
    A ghi ProductCard v3.
    B đọc với policy migration hoặc prefix v4.
    A không được xóa key v4 của B.
    B rollback/roll forward theo plan mà không làm key thrash.

Sau khi key bị corrupt:
    hai JVM cùng phát hiện trong khoảng ngắn.
    chỉ repair attempts được phép chạy trong budget.
    CAS-delete không xóa value vừa được node kia sửa.
    source fallback QPS ổn định.
~~~

Một `@SpringBootTest` với hai threads cùng JVM **không** chứng minh multi-process behavior, nhất là khi còn Caffeine L1 hoặc process-local single-flight. Test phải tách connection factories, Spring contexts/processes và giả lập deploy skew đúng mục tiêu.

### 14.9. Đánh giá kết quả không chỉ bằng test pass

Ngoài assertions, ghi:

- Percent requests với `HIT_VALID`/`CACHE_CORRUPT`/`CACHE_IO_ERROR`.
- DB/source load peak khi lỗi xảy ra, số lần duplicate load.
- p95/p99 và 5xx, timeout trước/giữa/sau sự cố.
- Repair queue max lag, CAS delete success/mismatch rate.
- Stale read/scope violations.
- Redis memory và JVM heap/GC ở payload bất thường.
- Số key cần migrate, RAM peak khi hai namespaces cùng tồn tại.
- Quy trình rollback có dừng writers lỗi và phục hồi cache an toàn không?

Một bài test chỉ assert `redis.delete(key)==true` chưa đủ: nó có thể “thành công” bằng cách xóa luôn bản mới hợp lệ.

## 15. Runbook: xử lý sự cố dữ liệu cache không giải mã được

### 15.1. Bước 0 — Bảo vệ dữ liệu và quyền truy cập

Khi phát hiện `CACHE_SCOPE_VIOLATION`, AEAD tag fail bất thường, hoặc hỏng idempotency/payment/authorization state:

1. Ngừng phục vụ value đáng ngờ; fail closed nếu chính sách yêu cầu.
2. Cô lập writer/reader nghi vấn hoặc điều tiết đường cache bị ảnh hưởng.
3. Bảo toàn evidence trong kênh điều tra có kiểm soát.
4. Kiểm Redis ACL, key management, codec config và quyền các ứng dụng.
5. Không tự động purge mọi key trước khi xác định incident/security scope.

Không đánh đổi sự an toàn để lấy cache hit rate. Với một ProductCard công khai có thể tái tạo, mức độ xử lý có thể nhẹ hơn nhưng vẫn phải tuân thủ nguồn chính thức và phạm vi truy cập.

### 15.2. Bước 1 — Xác định tầng phát sinh lỗi

~~~mermaid
flowchart TD
    A["API lỗi hoặc trả sai value"] --> B{"Lỗi ở tier nào?"}
    B -- "Caffeine L1" --> C["Key/type/mutable object/local loader"]
    B -- "Redis/Spring Cache" --> D{"Redis GET có bytes?"}
    B -- "Hibernate L2" --> H["RegionFactory/provider-specific diagnostics"]
    D -- "Không, timeout" --> I["Network/Redis/KMS availability, không xóa key"]
    D -- "Có, decode fail" --> F["Codec/schema/version/authentication"]
    F --> V{"Reader không tương thích hay value hỏng?"}
    V -- "Reader version" --> R["Fix release hoặc namespace"]
    V -- "Một key hỏng" --> P["CAS-targeted repair"]
    V -- "Nhiều key/security" --> Q["Incident/quarantine, stop bad writer"]
~~~

Một `@Cacheable` Spring HIT có thể không chạy ORM; một Caffeine L1 HIT có thể không gọi Redis. Vì vậy đừng bắt đầu bằng `FLUSHALL` khi chưa biết dữ liệu bị hỏng ở tầng nào.

### 15.3. Bước 2 — Điều tra phạm vi và mốc thời gian

- Lỗi ở một key, một cache name, một tenant, một JVM hay toàn cluster?
- Redis GET thành công, timeout hay trả `WRONGTYPE`?
- Lỗi thuộc JSON schema, binary codec, unknown enum, KMS timeout hay invalid AEAD tag?
- Có rollout serializer/schema version hoặc rotate encryption key đúng mốc lỗi không?
- Writer/reader mỗi JVM có cùng `codecId`, key prefix, DTO type và serializer config không?
- Source DB/vendor còn khả dụng không? Có nguồn đọc đủ mới và được phép không?
- Error count có chỉ xuất hiện ở reader cũ khi writer mới ghi schema mới không?
- Cache key có chứa đủ tenant, locale, currency và permission scope?
- Repair jobs có đang chạy trùng nhiều lần, vượt source QPS hoặc làm mất bản mới?
- Có cần bảo tồn raw bytes để forensic và ràng buộc retention/PII không?

### 15.4. Bước 3 — Giảm tác động trước khi khôi phục

1. Hạn chế/rollback writer đang tạo value hỏng; giữ reader tương thích cho key đã lưu.
2. Nếu KMS outage, không xóa ciphertext hợp lệ; áp breaker/fallback hợp lệ.
3. Nếu Redis transport lỗi, điều tra network/connection thay vì repair serializer.
4. Giới hạn source fallback, retry, cache warming và in-flight repair jobs.
5. Tránh clear toàn namespace; thao tác rộng có thể tạo DB stampede.
6. Với state không thể tái tạo, dùng business recovery/ledger/incident workflow.
7. Đặt timeout và source budget rõ theo endpoint; không retry vô hạn.

### 15.5. Bước 4 — Chọn cơ chế xử lý đúng nguyên nhân

| Nguyên nhân | Hướng xử lý | Điều cần tránh |
| --- | --- | --- |
| Một JSON value truncated | CAS-delete exact raw bytes, reload bounded | DEL mù sau GET cũ |
| Schema mới không tương thích reader cũ | Route reader đúng version, namespace v4 | Reader cũ xóa mọi key v4 |
| Node bị sai serializer | Fix config, cách ly writer node | Purge Redis để che lỗi config |
| KMS keyId thiếu | Provision/rotate theo policy | Bypass AEAD tag |
| KMS timeout | Fail hoặc fallback bounded; giữ ciphertext | Coi mọi value encrypted là corrupt |
| Tenant mismatch | Security incident, sửa key/auth, targeted invalidate | Trả cross-tenant value |
| Bad writer liên tục ghi bytes hỏng | Dừng writer, rollback | Lặp xóa và warmup vô hạn |
| Redis OOM/eviction | Capacity/admission limits | Kéo TTL của stale data vô hạn |
| DB revision mới hơn cache | Guarded refresh từ nguồn đủ mới | Trả data cũ vì deserialize được |
| Idempotency record hỏng | Business recovery có audit | Xóa record rồi chạy lại giao dịch |

### 15.6. Bước 5 — Xác minh phục hồi

- Các key lỗi trước đây đã trở thành HIT_VALID hoặc MISS sạch.
- Reader v3/v4 trong rolling deploy đều tuân thủ compatibility contract.
- `CACHE_VALUE_DECODE` giảm mà **DB/source QPS không vượt ngân sách**.
- API p95/p99, 5xx, timeout và rate-limit trở về mức SLO.
- Repair queue backlog/lag giảm, CAS mismatch được giải thích.
- Không có stale reads ngoài freshness bound hoặc cross-tenant violations.
- KMS old/new keyIds hoạt động theo rotation window; không có invalid tag bị bỏ qua.
- Có kiểm thử writer mới commit và loader cũ không stale-fill sau repair.
- Đợi ít nhất chu kỳ TTL/refresh liên quan trước khi đóng incident khi phù hợp.

### 15.7. Bảng triệu chứng nhanh

| Triệu chứng | Giả thuyết | Kiểm tra |
| --- | --- | --- |
| Redis có bytes nhưng API 500 | Decode/schema failure | Serializer và bytes metadata |
| Mọi key lỗi sau deploy | Codec incompatibility | Reader × writer build matrix |
| Một tenant lỗi | Scope/keyId mapping sai | Trusted tenant context |
| KMS timeout làm decoder lỗi | Phân loại lỗi sai | KMS availability |
| Key sửa xong lại lỗi | Bad writer tiếp tục chạy | Theo dõi SET origin/version |
| Lỗi PUT nhưng source GET tốt | Redis OOM/serialization | Redis error replies |
| DB queries bùng nổ | Fallback không giới hạn | Loader count, pool wait |
| Caffeine trả stale | L1 chưa nhận invalidation | Coherence state và revision |
| Repair xóa bản mới | TOCTOU không compare-delete | Latch race test |
| DTO parse hợp lệ nhưng giá sai | Thiếu semantic validator | Currency/tenant/revision |
| HIT cao nhưng data stale | Hit metric đếm sai | Valid-hit và freshness |
| Logs lộ plaintext | Logging thiếu redaction | RBAC/retention controls |

### 15.8. Postmortem cần đánh giá correctness và hiệu năng

~~~text
Timeline:
    rollout, first decode failure, impact, mitigation, recovery.

Root cause:
    writer v4 ghi payload JSON vào namespace reader v3.

Blast radius:
    affected cache regions, tenants, endpoints, JVM builds.

Customer impact:
    errors, stale responses, authorization/scope risk.

Load impact:
    fallback DB QPS, p99, Redis/KMS behavior, eviction.

Why missed:
    absent codec compatibility tests, no canary metrics.

Recovery:
    namespace isolation, bounded reload, CAS delete, rollback.

Prevention:
    dual-reader strategy, source limiter, alerts, secure samples.
~~~

Một sự cố cache được khắc phục không chỉ khi deserialize exception hết xuất hiện, mà còn khi **dữ liệu phục vụ đúng, hệ nguồn ổn định và không che sự cố quyền truy cập**.

## 16. Bài thực hành tổng hợp: phục hồi ProductCard cache có dữ liệu hỏng

### 16.1. Bối cảnh

Một Spring Boot API chạy ba JVM, dùng Caffeine L1 (tùy chọn) và Redis L2 cho kết quả hiển thị sản phẩm. DB là nguồn chính thức; dữ liệu phải được cô lập theo tenant. Có hai phiên bản ứng dụng chạy đồng thời trong một rolling deploy.

~~~text
ProductCard(
    trustedTenantId,
    productId,
    locale,
    currency,
    priceMinorUnits,
    sourceRevision
)

GET   /products/{id}/card?locale=vi-VN&currency=VND
PATCH /products/{id}/price

Redis namespaces:
    shop:cache:v3:productCard::...
    shop:cache:v4:productCard::...
~~~

Một số key trong Redis chứa JSON v3, một số chứa DTO v4; một key bị cắt cụt trong lúc ghi thủ công, một key encrypted bằng `keyId` cũ. Writer đã commit Product42 rev11 trong khi một loader ở JVM B đang giữ snapshot rev10.

### 16.2. Ràng buộc nghiệp vụ và vận hành

- ProductCard chỉ phục vụ **hiển thị**, không được dùng làm giá chốt thanh toán.
- Tenant t17 không bao giờ được nhận value của t18.
- TTL/freshness phải có hợp đồng rõ; không dùng entry stale vô hạn.
- Một key hỏng có thể xóa và nạp lại **khi đã xác nhận nó là cache phụ trợ**.
- Idempotency/payment/permission state không được tự xóa theo cùng chính sách.
- Redis outage, KMS outage, schema incompatibility và malformed bytes phải có metrics khác nhau.
- Nhiều JVM không được dồn load DB vượt hạn mức khi repair.
- Lỗi codec không được vô tình làm exception business method thành cache miss.
- Trong rolling deploy, reader cũ không được xóa entry hợp lệ của reader mới.

### 16.3. Các nhiệm vụ cụ thể

1. **Định nghĩa cache contract:** source of truth, TTL, stale budget, retention, quyền cache và data classes không được tự repair.
2. **Canonical key:** tenant, product ID, locale, currency, projection và schema namespace; không chứa access token hay PII thô.
3. **Value envelope:** `schemaVersion`, `typeId`, `sourceRevision`, `tenantScope`, `fetchedAt/freshUntil`, codec ID và optional encryption `keyId`.
4. **Decoder:** typed JSON parser, validation của required fields, enum, currency, giá, tenant, resource và revision.
5. **Resource bounds:** raw/decompressed size, ratio, nesting và deadline; tạo một test nén nhỏ nhưng phình lớn.
6. **Lớp Spring:** tạo RedisCacheManager typed serializer, prefix versioned và CacheErrorHandler chính sách theo region/operation.
7. **Error taxonomy:** phân biệt MISS, expiry, IO timeout, malformed bytes, unsupported schema, KMS unavailable, auth tag failure, semantic invalidity.
8. **Targeted repair:** dùng exact raw bytes CAS-delete bằng Lua; đảm bảo writer mới thay entry không bị xóa.
9. **Guarded refill:** kết hợp generation/required revision để từ chối loader rev10 ghi sau commit rev11.
10. **Response correctness:** nếu put bị reject, read path revalidate hoặc fail, không tự trả stale rev10.
11. **Source protection:** rate limiter/bulkhead và single-flight theo key, test 100 requests cùng key lỗi và 100 keys khác nhau.
12. **Key rotation:** mã hóa thử với k1/k2; KMS timeout phải khác AEAD authentication tag fail.
13. **Compatibility:** triển khai v3/v4 song song, kiểm namespace và migration không tạo purge loop.
14. **L1 consistency:** sửa Redis key xong, Caffeine ở JVM khác không phục vụ revision sai ngoài bound.
15. **Security:** test wrong tenant payload, untrusted polymorphic metadata và không log raw JSON.
16. **Fault injection:** Redis timeout, SET OOM, wrong Redis type, corrupted JSON, unknown schema v5, DB outage.
17. **Runbook:** viết quy trình khẩn cấp khi một key lỗi và khi toàn bộ region lỗi sau deploy.
18. **Báo cáo:** chứng minh không có data leak, không có invalid data served và DB QPS/latency trong budget.

### 16.4. Bảng kết quả cần điền bằng số đo thật

| Metric | Không cache | Redis HIT hợp lệ | Redis corrupt + recovery | Redis + Caffeine L1 |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo | Đo |
| API errors/timeouts | Đo | Đo | Đo | Đo |
| DB read QPS/p99 | Đo | Đo | Đo | Đo |
| Application-valid HIT | Không áp dụng | Đo | Đo | Đo theo tier |
| Redis raw GET HIT/MISS | Không áp dụng | Đo | Đo | Đo |
| Decode/schema/integrity failures | Không áp dụng | Đo | Đo | Đo |
| Cache network/IO errors | Không áp dụng | Đo | Đo | Đo |
| Repair attempts/CAS mismatches | Không áp dụng | Đo | Đo | Đo |
| Source fallback rejected | Không áp dụng | Đo | Đo | Đo |
| Redis memory/eviction | Không áp dụng | Đo | Đo | Đo |
| JVM heap/GC | Đo | Đo | Đo | Đo |
| Stale/tenant scope violations | Đo | Đo | Đo | Đo |
| Repair lag/oldest corrupted entry | Không áp dụng | Đo | Đo | Đo |

Không điền giả kết quả. Chạy trên Redis cô lập và dùng hai process khi thử concurrency đa JVM. So sánh trên cùng offered load, key distribution, TTL và DB capacity; không bỏ request lỗi khỏi đánh giá p99/availability.

### 16.5. Câu hỏi tự đánh giá

- Redis GET trả bytes nhưng deserialize fail khác Redis MISS thế nào?
- TTL expiration hay memory eviction có đồng nghĩa corrupted entry không?
- Value parse thành DTO nhưng thuộc tenant khác có phải HIT_VALID không?
- `schemaVersion` và `sourceRevision` có thể khác nhau như thế nào?
- Vì sao raw size và decompressed size đều phải giới hạn?
- Checksum không có khóa có bảo đảm authenticity của payload không?
- AEAD tag fail thì có thể parse một phần plaintext không?
- KMS timeout có chứng minh ciphertext bị hỏng và cần DEL không?
- Đổi DTO field/enum trong rolling deploy có tạo “corruption giả” không?
- Typed JSON serializer có đọc được mọi legacy entry không?
- Vì sao không nên bật deserialization polymorphic không giới hạn?
- Spring `CacheErrorHandler` có tự xóa key hỏng khi GET exception bị ignore không?
- `@Cacheable` HIT có chạy method body hay authorization bên trong không?
- Vì sao một error handler global không nên nuốt tất cả lỗi EVICT?
- Caffeine local HIT có JSON deserialize mỗi lần như Redis không?
- Repair Redis L2 có tự refresh Caffeine L1 của JVM khác không?
- Vì sao `GET X; DEL key` là thao tác có race?
- Lua compare-and-delete cần so với **bytes chính xác nào**?
- CAS-delete bảo vệ xóa key nhưng có ngăn stale-fill từ loader cũ không?
- Guarded put bị từ chối thì API có thể vẫn trả object stale không?
- Vì sao unknown schema v5 không nên bị reader v4 tự xóa ngay?
- KMS outage diện rộng có thể biến thành DB outage bằng cơ chế nào?
- Source fallback cần những giới hạn nào khi có 20 JVM?
- Corrupted value có đủ điều kiện phục vụ `stale-if-error` không?
- Khi DB không khả dụng, endpoint quyết định quyền truy cập phải làm gì?
- Chỉ số nào phân biệt Redis raw HIT và application-valid HIT?
- `@SpringBootTest` một JVM có đủ chứng minh distributed repair/race safety không?
- Những bằng chứng nào xác nhận cache đã được khôi phục **mà không làm mất tính đúng đắn**?

**Kết luận:** Trong **Khả năng chịu lỗi**, xử lý **dữ liệu cache hỏng hoặc không giải mã được** bắt đầu bằng việc phân biệt **MISS, stale, malformed value, schema incompatibility, cache I/O error và lỗi nguồn**. Value cần được kiểm tra version, codec, scope, revision, giới hạn bytes và cryptographic integrity trước khi phục vụ. Với cache có thể tái tạo, targeted repair phải có **compare-and-delete** để không xóa bản mới, **generation/revision guarded put** để chặn stale-fill và **bounded source fallback** để tránh DB stampede. Không xóa mù key, không ignore mọi exception và không phục vụ corrupted/cross-tenant ciphertext. Spring Cache, Caffeine và Redis cung cấp công cụ nhưng không tự bảo đảm safety xuyên nhiều JVM hay key rotation. Đo **application-valid HIT, decode failures, source QPS, API p95/p99, repair lag, memory và freshness** đồng thời để DATA_CACHING giảm độ trễ và tải nguồn mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**.
