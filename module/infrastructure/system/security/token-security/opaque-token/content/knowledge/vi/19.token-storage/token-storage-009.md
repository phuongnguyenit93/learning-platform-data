# Phân vùng token store cho opaque access token: thiết kế, định tuyến và tính nhất quán

**Phân vùng token store** (*token-store partitioning*) là cách chia dữ liệu token thành các phần nhỏ theo quy tắc có thể xác định, để Authorization Server (AS) tra cứu, phát hành, thu hồi và dọn dẹp token hiệu quả khi tải tăng. Với **opaque access token**, token mà client nắm giữ chỉ là một **bearer secret không tự mô tả**: các thông tin như **scope, audience, thời hạn, trạng thái thu hồi** được quản lý ở phía AS. Resource Server (RS) thường cần **OAuth 2.0 Token Introspection (RFC 7662)** để kiểm tra hiệu lực token và nhận metadata.

Khi kho lưu trữ có hàng triệu token, một bảng hoặc một node có thể trở thành điểm nghẽn. Tuy nhiên, phân vùng sai có thể nghiêm trọng hơn việc chậm truy vấn: **introspection đọc bản sao cũ có thể chấp nhận token đã thu hồi**; chọn sai shard có thể trả nhầm metadata; một sự cố kết nối có thể bị ứng dụng diễn giải thành `active: true` và tạo lỗ hổng xác thực.

Bài thuộc chương **Token storage** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung tập trung vào kiến trúc phân vùng/sharding **không làm suy yếu an toàn của opaque token**, đặc biệt là tra cứu theo token, thu hồi, TTL, cache, nhiều tenant/vùng triển khai và khả năng chịu lỗi.

> **Nguyên tắc:** phân vùng phải là **chi tiết nội bộ của hệ thống xác minh**. Client vẫn gửi **cùng một token raw**; RS không được quyết định quyền dựa trên shard, tiền tố, định dạng token hoặc cache chưa được xác minh. Khi không thể xác minh tin cậy, **không cấp quyền**.

## 1. Vì sao cần phân vùng token store?

Một hệ thống OAuth 2.0 phát hành opaque token có nhiều hoạt động khác nhau:

| Hoạt động | Kiểu truy cập kho | Yêu cầu then chốt |
| --- | --- | --- |
| **Issue access token** | Ghi bản ghi mới với lookup key, client, scope, audience, expiry | Ghi thành công **trước khi** trả token raw cho client |
| **Introspection** | Tra cứu **chính xác** bản ghi theo token/fingerprint | Độ trễ thấp; tránh chấp nhận token đã revoked/expired |
| **Revocation** | Tìm token và thay đổi trạng thái hoặc ghi tombstone | Có hiệu lực bền vững, đúng thứ tự, không bị “hồi sinh” sau failover |
| **Refresh / token rotation** | Xác minh refresh grant, cập nhật token family, cấp token mới | Chống reuse và race; thường cần giao dịch nhất quán |
| **Cleanup expired tokens** | Tìm/xóa hoặc lưu trữ bản ghi quá hạn | Không làm nghẽn introspection hoặc làm mất audit cần giữ |
| **Incident response** | Vô hiệu hóa nhiều token theo client/user/tenant/session | Có chỉ mục hoặc cơ chế policy để không phải quét mọi shard trên đường request |

Các mục tiêu thường là: giảm kích thước index mỗi node, tăng throughput, hạn chế điểm nóng, cô lập sự cố, giữ dữ liệu đúng khu vực và phân phối việc dọn dữ liệu hết hạn. **Tăng số shard không tự động tăng độ an toàn**: nó làm xuất hiện định tuyến, rebalancing, độ trễ replica và tính nhất quán nhiều node.

Không phải hệ thống nào cũng cần sharding. Với quy mô nhỏ, một database có index tốt, read/write capacity hợp lý, TTL và giám sát có thể đơn giản và tin cậy hơn nhiều.

## 2. Phân biệt partition, shard, replica và region

| Khái niệm | Ý nghĩa | Ví dụ | Điều không nên nhầm |
| --- | --- | --- | --- |
| **Partition trong DB** | Chia một bảng logic thành nhiều partition theo key | PostgreSQL `PARTITION BY HASH(lookup_key)` | Có thể vẫn nằm trên **một instance**, không phải tự động scale-out |
| **Shard** | Chia dữ liệu lên nhiều database/node độc lập | 256 logical buckets được ánh xạ lên 8 cụm DB | Cần routing, giao dịch/backup/failover cho từng shard |
| **Replica** | Bản sao của cùng tập dữ liệu | Primary + read replica cho shard 3 | Replica không chia nhỏ dữ liệu; có thể bị replication lag |
| **Region** | Ranh giới địa lý/tuân thủ/hạ tầng | APAC và EU | Một region có nhiều shard/replica; routing phải bảo vệ data residency |
| **Cache introspection** | Bản sao tạm thời kết quả xác minh tại RS/gateway | TTL vài giây theo chính sách rủi ro | **Không phải nguồn trạng thái cuối cùng** và không làm thay thế token store |

Một hệ thống có thể kết hợp nhiều lớp:

```text
Resource Servers
      |
      v
Introspection API (AS) -- routing directory / shard map
      |
      +-- shard A: partition 0..31 -> primary + replica(s)
      +-- shard B: partition 32..63 -> primary + replica(s)
      +-- shard C: partition 64..95 -> primary + replica(s)
      |
      +-- audit / events / revocation propagation
```

Số lượng bucket và shard là **ví dụ**, không có chuẩn OAuth quy định. Trước khi chọn kiến trúc, cần hiểu những yêu cầu **độ trễ xác minh, thu hồi, lưu trữ, tuân thủ và độ sẵn sàng**.

## 3. Đầu vào định tuyến: RS chỉ có opaque token, không có tenant đáng tin

Tình huống cốt lõi của token store là **lookup bằng token**. RS nhận:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

RS không thể đọc `tenant_id` hoặc thời điểm phát hành từ chuỗi opaque token theo một chuẩn chung. Nó cũng **không được tin** `X-Tenant-ID`, `X-Shard`, `resource` hoặc tham số do client khai để quyết định **nơi lưu token** hay **token đó có hiệu lực**.

Vì vậy, cần giải đáp:

- **AS chọn đúng shard khi chỉ nhận raw token bằng cách nào?**
- **Làm sao lookup chính xác mà không ghi raw bearer secret vào database/log?**
- **Nếu AS có nhiều issuer, namespace và token format, làm sao không trộn kết quả?**
- **Nếu định tuyến thất bại, làm sao phân biệt token không tồn tại với lỗi kết nối?**

Cách thường phù hợp cho lookup theo access token là **hash-based partitioning**: cùng một raw token cùng phiên bản routing key luôn ánh xạ tới một bucket cố định. Tenant/client/subject có thể được lưu trong metadata rồi **kiểm tra sau lookup**.

## 4. Chọn khóa phân vùng: so sánh các chiến lược

| Partition key | Điểm mạnh | Rủi ro/giới hạn | Khi cân nhắc |
| --- | --- | --- | --- |
| **Hash của token lookup key** | Trải dữ liệu khá đều với token ngẫu nhiên; tìm token bằng exact-match | Phải quản lý hash/key, shard map và reshard | Phù hợp luồng introspection đọc theo token |
| **Tenant ID** | Cô lập tenant, vận hành/backup/quy định dữ liệu theo tenant | Introspection có thể **chưa biết tenant** từ opaque token; tenant lớn tạo hot shard | Khi có directory/token handle được AS xác minh trước, hoặc workflow tenant-aware đáng tin |
| **Client ID** | Dễ quản trị theo ứng dụng | Không suy được client từ raw token; client lớn tạo hot partition | Một số index hoặc kho lifecycle theo client, không phải mặc định cho mọi introspection |
| **Issue/expiry time** | Dễ drop partition cũ và quản lý retention | Opaque token không cho biết timestamp khi lookup; có thể phải tra nhiều partition | Kho sự kiện, audit hoặc tầng cleanup theo thời gian |
| **Region/issuer** | Cách ly vùng, issuer, chính sách lưu trữ | Cross-region request, failover và data residency phức tạp | Khi issuer/địa chỉ endpoint đã được xác định từ cấu hình tin cậy |
| **Random shard tại issuance** | Phân bố ghi đơn giản | Introspection **không biết** token nằm ở đâu nếu thiếu directory/handle | Chỉ khi thiết kế cơ chế mapping đáng tin và ổn định |

### Cạm bẫy: partition theo tenant khi token không tự mang tenant

Nếu RS gọi introspection bằng raw token và AS cần tenant ID để tìm shard, AS **không thể tin tenant ID do client tự gửi**. Nếu tin sai, một caller có thể ép introspection truy cập shard khác, gây lẫn dữ liệu hoặc tạo oracle dò token.

Các lựa chọn an toàn hơn:

1. Dùng lookup hash token **toàn cục trong phạm vi issuer** để tìm metadata, sau đó xác minh tenant và ràng buộc audience/scope.
2. Dùng **directory có kiểm soát** ánh xạ token handle/fingerprint sang shard, với quyền truy cập, tính nhất quán và SLA rõ ràng.
3. Nếu token có **routing prefix** do AS phát hành, coi prefix là **hints không bí mật**, không phải bằng chứng token hợp lệ; sau khi route vẫn phải kiểm tra bản ghi và HMAC, hạn, trạng thái.

Tenant isolation vẫn có thể áp dụng ở tầng dữ liệu/quyền truy cập sau lookup. **Không lấy hiệu năng định tuyến làm lý do bỏ qua xác thực tenant.**

## 5. Luồng phát hành và introspection qua nhiều shard

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant AS as AS / token endpoint
    participant R as Token router
    participant S as Token shard
    participant RS as Resource Server
    C->>AS: Grant hợp lệ + scope/resource
    AS->>AS: Xác thực grant/client, quyết định aud, scope, TTL
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>R: Tính fingerprint + logical bucket
    R->>S: INSERT metadata vào shard đích
    S-->>AS: Commit thành công
    AS-->>C: access_token (raw), token_type=Bearer
    C->>RS: Authorization: Bearer T1
    RS->>AS: Introspect T1 (RS tự xác thực)
    AS->>R: Tính cùng fingerprint + logical bucket
    R->>S: Tra cứu chính xác và kiểm tra trạng thái
    S-->>AS: Record + policy state
    AS-->>RS: active, aud, scope, exp theo quyền caller
    RS->>RS: Kiểm audience, scope, quyền tài nguyên
    RS-->>C: Kết quả
```

**Điểm quan trọng:** router được thực thi **bên trong ranh giới tin cậy của AS** hoặc hạ tầng được AS bảo vệ. Client không được cung cấp shard ID có thẩm quyền; RS cũng không cần biết shard vật lý của token.

Nếu ghi vào shard thất bại, **AS không được trả token thành công** với bản ghi không thể introspect. Nếu shard tạm thời không sẵn sàng khi RS introspect, **không giả lập `active: false` hoặc `active: true`**: đó là lỗi xác minh/khả dụng cần được phân biệt.

## 6. Lookup key và hash routing mà không lưu raw token

Opaque bearer token phải có **entropy đủ mạnh**: một cách triển khai là 32 byte ngẫu nhiên từ **CSPRNG** và biểu diễn bằng base64url. Đừng dùng số thứ tự, user ID, timestamp hoặc hàm random không an toàn để sinh token.

Một phương án lưu trữ:

```text
raw_token        = token bí mật client nhận, chỉ tồn tại tạm khi xử lý
lookup_key       = HMAC-SHA256(lookup_secret, issuer_id || separator || raw_token)
routing_digest   = HMAC-SHA256(routing_secret, issuer_id || separator || raw_token)
logical_bucket   = integer(routing_digest) mod số lượng logical bucket cố định
physical_shard   = shard_map[issuer_id, logical_bucket]
metadata         = client_id, subject, aud, scope, exp, revoked_at, ...
```

Hai khóa **lookup** và **routing** nên tách biệt theo mục đích và được bảo vệ trong secret manager/HSM phù hợp. Không công bố raw token, các khóa hoặc HMAC lookup trong log/metric. Prefix/metadata của opaque token nếu có không thay thế kiểm tra token raw thực tế.

**Vì sao HMAC?** HMAC cho phép tra cứu bằng fingerprint ổn định trong khi database không cần lưu nguyên bearer credential. Khi token được sinh ngẫu nhiên mật mã đủ mạnh, SHA-256 thuần cũng có thể làm lookup key về mặt chống đoán, nhưng HMAC thêm một bí mật riêng trước nguy cơ lộ kho dữ liệu và giúp kiểm soát liên kết định danh. Điều này **không thay thế** mã hóa lưu trữ, kiểm soát quyền hoặc TLS.

### Mã Python minh họa định tuyến theo logical bucket

```python
import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class TokenLocation:
    bucket: int
    lookup_key_hex: str


def locate_token(
    raw_token: str,
    *,
    issuer_id: str,
    lookup_secret: bytes,
    routing_secret: bytes,
    bucket_count: int = 256,
) -> TokenLocation:
    if not raw_token or not issuer_id:
        raise ValueError("token and issuer are required")
    if bucket_count <= 0:
        raise ValueError("invalid bucket count")

    # Không normalize token: mỗi byte thuộc bearer secret đều có ý nghĩa.
    token_bytes = issuer_id.encode("utf-8") + b"\x00" + raw_token.encode("utf-8")

    lookup = hmac.new(lookup_secret, token_bytes, hashlib.sha256).digest()
    routing = hmac.new(routing_secret, token_bytes, hashlib.sha256).digest()
    bucket = int.from_bytes(routing[:8], byteorder="big") % bucket_count

    return TokenLocation(bucket=bucket, lookup_key_hex=lookup.hex())


# Key được cấp từ secret manager trong triển khai thật.
# shard_map[issuer_id][result.bucket] -> kết nối shard vật lý.
# Tuyệt đối không log raw_token, lookup_key_hex hoặc các secret.
```

Đây là **minh họa thuật toán cho application-level sharding**, chưa có triển khai DB, network, xác thực caller, giới hạn input, đánh giá key-rotation, độ bền giao dịch hoặc kiểm soát lỗi. `bucket_count=256` là lựa chọn ví dụ; tăng/giảm modulo trực tiếp có thể **di chuyển phần lớn token**. Hãy giữ số logical bucket ổn định và ánh xạ lại bucket tới shard vật lý qua **shard map có version**.

**Không nhầm** thuật toán Python này với **hash partitioning nội bộ của PostgreSQL**: PostgreSQL có hàm phân vùng riêng, không dùng cùng HMAC/modulo phía ứng dụng. Chọn **một cơ chế routing có định nghĩa rõ** cho mỗi tầng; không tự tính “partition số 3” rồi giả định tương ứng `PARTITION BY HASH` trong PostgreSQL.

## 7. Hash partition trong PostgreSQL: ví dụ một database

Nếu trước mắt chưa cần nhiều database độc lập, có thể chia **một bảng logic** thành các partition hash theo fingerprint.

```sql
-- Ví dụ minh họa, không chứa credential thật.
CREATE TABLE token_state (
    lookup_key      text PRIMARY KEY,
    issuer_id       text NOT NULL,
    client_id       text NOT NULL,
    subject_id      text,
    audiences       text[] NOT NULL,
    scopes          text[] NOT NULL,
    issued_at       timestamptz NOT NULL,
    expires_at      timestamptz NOT NULL,
    revoked_at      timestamptz,
    admin_state     text NOT NULL DEFAULT 'active',
    state_version   bigint NOT NULL DEFAULT 1,
    CHECK (expires_at > issued_at),
    CHECK (admin_state IN ('active', 'suspended', 'revoked'))
) PARTITION BY HASH (lookup_key);

CREATE TABLE token_state_p0 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 0);
CREATE TABLE token_state_p1 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 1);
CREATE TABLE token_state_p2 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 2);
CREATE TABLE token_state_p3 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 3);
CREATE TABLE token_state_p4 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 4);
CREATE TABLE token_state_p5 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 5);
CREATE TABLE token_state_p6 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 6);
CREATE TABLE token_state_p7 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 7);

-- Chỉ mục phục vụ job cleanup; đánh giá chi phí ghi và VACUUM thực tế.
CREATE INDEX token_state_exp_idx ON token_state (expires_at);
```

Truy vấn introspection cần lookup **chính xác** theo `lookup_key`:

```sql
SELECT issuer_id, client_id, subject_id,
       audiences, scopes, expires_at, revoked_at,
       admin_state, state_version
FROM token_state
WHERE lookup_key = :lookup_key;
```

Tham số phải được **bind** bởi thư viện DB; không nối raw token hoặc lookup key vào câu SQL. PostgreSQL có thể **partition-prune** khi biết giá trị partition key; hãy kiểm tra kế hoạch thực thi cho các dạng prepared statement và phiên bản DB đang vận hành.

**Giới hạn:** hash partition trong một instance chủ yếu giúp quản lý/index/phân vùng dữ liệu; không tự tạo nhiều server vật lý, cũng không tự giải quyết giới hạn I/O của máy chủ. Nên benchmark `EXPLAIN`, p95/p99 latency và contention trước khi tuyên bố nhanh hơn một bảng có index tốt.

### Dọn token hết hạn

Hash partition **không dễ drop toàn bộ token cũ** theo thời gian như time partition. Job cleanup có thể xóa **theo batch** trên từng partition, kết hợp `expires_at` và chính sách retention, để tránh transaction lớn làm nghẽn introspection. Nếu ưu tiên drop partition theo ngày, có thể cần cấu trúc thời gian **phụ trợ** cho audit/expiry hoặc mô hình kết hợp — nhưng không đánh đổi lookup theo token thành quét mọi partition.

## 8. Application-level sharding: logical bucket và shard map

Khi một DB instance không đủ capacity, có thể phân tách token store thành các **shard vật lý**. Một pattern hữu ích là hai bước:

```text
Token raw
   -> HMAC routing digest
   -> logical bucket [0..255], ổn định
   -> shard map phiên bản 12:
        bucket 0..63    -> shard-A
        bucket 64..127  -> shard-B
        bucket 128..191 -> shard-C
        bucket 192..255 -> shard-D
   -> truy vấn exact-match lookup_key trong shard đích
```

Khi cần thêm shard E, hệ thống có thể **chuyển từng bucket đã chọn** từ shard cũ sang shard mới và cập nhật mapping có kiểm soát; **không phải đổi raw token** hay thay toàn bộ hàm hash.

Các yêu cầu của shard map:

1. **Có version**, được phân phối qua nguồn cấu hình/directory đáng tin cậy; tất cả AS node biết cách route giống nhau.
2. Có trạng thái **moving / cutover** rõ ràng để tránh ghi một nơi, đọc nơi khác trong quá trình di chuyển.
3. Không cho client hoặc RS tùy ý đổi shard map thông qua request header/query.
4. Có cảnh báo khi route tới shard lỗi, mapping cũ hoặc lookup sai; không fallback “thử mọi shard” vô hạn.
5. Có quy trình rollback/migration và **kiểm thử revocation** trong khi chuyển bucket.

Nếu không có đủ thông tin định tuyến tin cậy, một request introspection không được tự đoán “token không tồn tại” chỉ vì tra shard sai. **Sai route và mất kết nối là lỗi hạ tầng, không phải kết luận token inactive.**

## 9. Key rotation, đổi số bucket và thay đổi format token

Hai khóa HMAC được dùng ở ví dụ trước ảnh hưởng trực tiếp đến **nơi tìm token** và **khóa tra cứu**. Thay khóa mà không có kế hoạch sẽ làm token còn hạn trở nên “mất tích”.

| Thay đổi | Điều có thể xảy ra | Cách xử lý cần thiết |
| --- | --- | --- |
| **Đổi lookup HMAC secret** | Cùng raw token cho fingerprint mới, không tìm bản ghi cũ | Version hóa key, migration hoặc thử **tập key version còn hiệu lực** có giới hạn theo chính sách |
| **Đổi routing HMAC secret** | Cùng raw token có thể chuyển logical bucket | Migration/routing tương thích với token cũ trước khi bỏ key |
| **Đổi bucket_count bằng modulo mới** | Phần lớn token đổi bucket | Dùng virtual buckets ổn định và đổi shard map thay vì modulo trực tiếp |
| **Đổi định dạng opaque token** | Client và gateway có thể có validator cũ | Chạy song song phiên bản format hợp lệ, không giả định prefix là chứng cứ |
| **Đổi issuer hoặc khu vực AS** | Mapping token → issuer/shard có thể không còn hợp lệ | Có chiến lược issuer isolation, relocation và trust boundary rõ ràng |

Nếu token **không chứa thông tin key version**, AS có thể phải tính lookup/routing candidate cho một tập nhỏ các key version đang hỗ trợ trong thời gian chuyển tiếp. Việc này cần **giới hạn số phiên bản, số shard lookup, timeout và rate-limit** để không thành amplification DoS. Một prefix version do AS phát hành có thể giảm chi phí, nhưng prefix **không phải bằng chứng hợp lệ**: AS vẫn phải xác minh token raw.

Với access token sống ngắn, một chiến lược có thể là giữ key version cũ đến khi **mọi token được cấp bằng version đó chắc chắn đã hết hạn**, cộng khoảng an toàn và chính sách vận hành. **Không đổi khóa rồi xóa dữ liệu/token đang còn hiệu lực**, trừ khi đó là hành động vô hiệu hóa chủ động được phê duyệt.

## 10. Introspection: phân biệt token inactive với shard unavailable

Introspection endpoint theo RFC 7662 nhận token trong **form body**, còn bên gọi RS được AS **xác thực và phân quyền**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

AS phải xác thực caller trước khi tiết lộ metadata, sau đó route token tới shard đáng tin. Với token đang hoạt động và RS được phép, AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Theo RFC 7662, `active` là thuộc tính cốt lõi; các metadata khác là tùy chọn theo hợp đồng AS–RS. RS không được tin một request chỉ vì HTTP 200 từ introspection; nó phải kiểm tra **`active: true`, audience, scope, thời hạn và quyền tài nguyên**.

### Phân loại kết quả sau khi phân vùng

| Tình huống tại AS | Có đủ cơ sở đưa ra trạng thái token không? | Hành vi phù hợp |
| --- | --- | --- |
| Lookup đúng shard và không có bản ghi | **Có**, nếu shard phản ánh trạng thái tin cậy và không có mapping lệch | Trả `{"active": false}` |
| Có bản ghi nhưng token đã hết hạn/thu hồi/bị đình chỉ theo policy | **Có** | Trả `{"active": false}` |
| Có bản ghi active, caller được phép và đủ metadata | **Có** | Trả `active: true` với metadata được phép công bố |
| Kết nối shard timeout / lỗi storage | **Không** | Trả lỗi hạ tầng phù hợp; không tự gán token inactive |
| Shard map đang lỗi/không nhất quán | **Không** | Xử lý lỗi routing và cảnh báo; không “thử đại” shard |
| Replica chưa chắc cập nhật thu hồi mới | **Không chắc** | Đọc từ nguồn có consistency theo SLO bảo mật hoặc dùng cơ chế kiểm tra trạng thái bổ sung |
| RS caller không có quyền introspect | **Không được công bố** | Từ chối caller; không dùng endpoint làm công cụ dò token |

Với introspection, `active: false` thường không kèm lý do chi tiết để tránh lộ việc token có tồn tại hay không. **Lỗi storage không phải `active: false` theo nghĩa giao thức**. Nếu shard lỗi nhưng AS giả trả inactive, RS có thể từ chối an toàn về truy cập, song hệ thống sẽ chẩn đoán sai outage thành token hỏng; nếu giả trả active thì **fail-open**, nguy hiểm hơn.

## 11. Thu hồi token trong kho phân vùng

Thu hồi một opaque token thường là thao tác cập nhật đúng bản ghi trên **shard của token**. Ví dụ minh họa (đã có xác thực quyền yêu cầu revoke):

```sql
UPDATE token_state
SET revoked_at = CURRENT_TIMESTAMP,
    admin_state = 'revoked',
    state_version = state_version + 1
WHERE lookup_key = :lookup_key
  AND revoked_at IS NULL;
```

Đây không phải toàn bộ **OAuth 2.0 Token Revocation endpoint (RFC 7009)**; AS phải xử lý xác thực client, quyền revoke và phạm vi ảnh hưởng theo giao thức/chính sách trước khi cập nhật. Câu SQL chỉ thể hiện ý tưởng thay đổi trạng thái.

**Tính đúng đắn cần bảo đảm:**

- **Revoke là chuyển trạng thái một chiều** với cùng bearer token trong chính sách thông thường; không cho lệnh resume/đồng bộ muộn hồi sinh token đã revoke.
- Nếu AS nhiều replica, kết quả revoke phải được nhìn thấy theo **SLO thu hồi**. Đọc replica có replication lag có thể thấy bản ghi `active` đã cũ.
- Nếu một shard chuyển chỗ, lệnh revoke không được rơi vào shard cũ trong khi introspection đọc shard mới thiếu cập nhật. Dùng version/CAS, log sự kiện và kiểm tra tính nhất quán trong cutover.
- Nếu thao tác revoke bị timeout, phải phân biệt **“commit chưa rõ”** với **“chắc chắn thất bại”**; retry idempotent hoặc đọc lại theo nguồn tin cậy để giải quyết.
- **Token hết hạn** có thể bị xóa sau retention; bản ghi không tồn tại tại đúng shard không được coi là active.

### Tại sao tombstone có thể cần thiết?

Nếu một bản ghi revoke bị **xóa quá sớm** trong khi hệ thống vẫn có replica/migration snapshot cũ, dữ liệu cũ có thể xuất hiện trở lại sau restore hoặc rebalancing. Có thể sử dụng **tombstone revocation**, phiên bản trạng thái đơn điệu hoặc **revocation event log** bền vững để bảo đảm bản ghi cũ không được phục hồi như active.

Mức giữ tombstone phải gắn với **thời hạn token, độ trễ replication, thời gian backup/restore và chính sách retention**, không giữ vô hạn một cách không kiểm soát.

## 12. Replica lag, đa vùng và khả năng thu hồi nhanh

Đối với đường introspection, replication lag là một vấn đề **an ninh**, không chỉ là vấn đề hiệu năng.

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Security operator
    participant P as Token store primary
    participant RR as Read replica
    participant RS as Resource Server
    participant AS as AS introspection
    Admin->>P: Revoke T1 (commit)
    Note over P,RR: Replication có thể trễ
    RS->>AS: Introspect T1
    AS->>RR: Đọc trạng thái từ replica
    RR-->>AS: Trả bản ghi cũ: active
    Note over AS: Nguy cơ thông báo active=true sai thời điểm
    AS-->>RS: active=true (nếu tin replica cũ)
    Note over P,RR: Replica sau đó nhận update revocation
```

Không có một chiến lược duy nhất cho mọi hệ thống, nhưng cần **nói rõ consistency contract**:

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Đọc primary/linearizable store** | Hạn chế dùng trạng thái cũ sau commit | Tăng tải/độ trễ và phụ thuộc leader |
| **Read replica với lag được giám sát** | Tăng công suất đọc | Thu hồi có thể chậm; cần giới hạn lag và fallback an toàn |
| **Revocation denylist/epoch đồng bộ nhanh** | Bổ sung khả năng chặn token dù record replica cũ | Tăng vận hành/consistency cho chính denylist |
| **Push invalidation đến RS** | Rút ngắn cache staleness | Sự kiện có thể chậm/mất; cần reconnect/replay/version |
| **TTL token/cache ngắn** | Giảm khoảng thời gian một token còn hữu dụng | Thêm tải AS/token endpoint, không đảm bảo tức thời |

Nếu system yêu cầu “revoke có hiệu lực sau tối đa N giây”, cần đo **từ thời điểm revoke commit** đến **lần chấp nhận token muộn nhất ở RS**. Con số đó bao gồm **replication lag + introspection latency + cache TTL/invalidation + chênh đồng hồ**, không chỉ thời gian ghi `revoked_at`.

### Multi-region và data residency

Với nhiều region, lựa chọn lưu token theo vùng có thể gắn với issuer, tenant hoặc các quy định về dữ liệu cá nhân. Tuy nhiên:

1. Region đích phải được xác định từ **cấu hình AS/issuer, metadata đã xác minh hoặc routing directory tin cậy**, không từ một header client tự khai.
2. Cross-region failover phải bảo toàn khả năng **tra trạng thái mới nhất của revoke**, không tự chấp nhận replica cũ vì region chính lỗi.
3. Metadata như `sub`, client, tenant, scope, audience và audit có thể là dữ liệu nhạy cảm; replication/backup xuyên biên giới cần tuân thủ chính sách dữ liệu áp dụng.
4. Issuer và endpoint introspection phải được tin cậy tách biệt; không dùng chung token store giữa môi trường staging và production mà thiếu namespace/quyền cách ly.

## 13. Cache introspection: thêm một tầng dữ liệu cũ ngoài shard

Ngay cả khi AS đọc shard có consistency tốt, RS có thể đã **cache `active: true`** từ lần introspection trước. Vì vậy cần phân biệt:

| Tầng | Nơi dữ liệu có thể cũ | Cách giảm rủi ro |
| --- | --- | --- |
| Token store primary | Giao dịch chưa commit hoặc lỗi ghi | Commit trước token response; transition có điều kiện |
| Read replica | Replication lag | Read consistency phù hợp, lag thresholds và fallback |
| AS lookup/cache | Cache nội bộ chứa record cũ | TTL/invalidation gắn trạng thái revoke |
| RS introspection cache | Kết quả `active: true` còn hạn sau revoke | TTL ngắn theo rủi ro, invalidation nếu cần |
| Shard map cache | Bucket mới đã chuyển shard nhưng node dùng map cũ | Map version, migration states, refresh và kiểm tra lẫn nhau |

Cache key cần ràng buộc **token fingerprint, issuer/AS và ngữ cảnh caller/resource** khi AS lọc introspection theo RS. Không để cache của `orders-api` bị dùng như kết quả xác thực cho `billing-api`. RS luôn kiểm tra audience và scope theo request, kể cả trên cache hit.

Khi AS timeout:

- **Có cache còn TTL và đúng policy:** RS có thể sử dụng đúng phạm vi cache đã được phê duyệt, rồi kiểm tra quyền nghiệp vụ.
- **Cache hết TTL hoặc không tồn tại:** RS **không cấp quyền**; có thể trả `503` vì hạ tầng xác minh không sẵn sàng.
- **Không được âm thầm kéo dài TTL** hoặc coi `active: false` và `timeout` là một loại event.

TTL ví dụ 5 hoặc 20 giây không phải mức khuyến nghị chung; cấu hình phải xuất phát từ **SLO thu hồi và rủi ro dữ liệu**.

## 14. Expiration, TTL, garbage collection và backup

Mỗi opaque access token nên có thời hạn hiệu lực được AS quyết định. **Hết hạn** là điều kiện logic được kiểm tra khi introspect, không phụ thuộc việc job cleanup đã xóa record hay chưa:

```text
effective_active =
    token_exists
    AND not_revoked
    AND administrative_state_allows
    AND now < expires_at
    AND client/subject/grant_policy_allows
    AND caller_authorized_to_inspect
```

Đây là **biểu thức khái niệm**, không phải thay thế toàn bộ logic RFC 7662. AS có thể trả `active: false` nếu token không được phép công bố trạng thái cho caller, và RS vẫn phải kiểm tra aud/scope/quyền.

### Phân vùng theo hash có làm cleanup nhanh hơn không?

Hash partition giúp **phân phối lookup** nhưng khó loại bỏ “tất cả bản ghi quá hạn tháng trước” bằng một `DROP PARTITION`. Các lựa chọn:

- **Batch delete theo `expires_at`** ở từng partition/shard, giám sát lock, I/O, WAL/replication lag và vacuum.
- **Expiry index / scheduler** quản lý bản ghi sắp hết hạn, không dùng làm nguồn active/inactive cuối cùng nếu job chậm.
- **Tầng audit/event time-partitioned riêng**: có thể drop dữ liệu theo thời gian sau retention mà không tác động đường lookup token.
- **Thiết kế kết hợp** khi có lý do rõ ràng, nhưng bảo đảm introspection vẫn biết partition cần tìm, không quét tất cả partition time-range.

**Không xóa record chỉ vì `expires_at` đã qua mà bỏ qua retention, bằng chứng audit, token family hoặc nhu cầu chống replay.** Mặt khác, giữ vô hạn mọi token cũng làm tăng rủi ro dữ liệu và chi phí.

### Restore từ backup có thể “hồi sinh” token?

Có. Nếu khôi phục một bản snapshot **trước thời điểm revoke** mà chưa replay các event trạng thái mới, shard có thể chứa bản ghi `active` cũ. Trước khi mở lại introspection, cần có bước **reconcile/replay revocation**, kiểm tra version/epoch và giới hạn khả năng cấp quyền từ dữ liệu chưa chắc mới. Backup phải được thử nghiệm phục hồi như **một bài kiểm tra an ninh**, không chỉ kiểm tra DB lên được.

## 15. Refresh token family và giao dịch xuyên shard

Access token và **refresh token** là hai loại credential với trách nhiệm khác nhau. RS dùng **access token**; refresh token chỉ nên được dùng tại token endpoint và được AS kiểm soát.

Một luồng refresh rotation có thể cần thực hiện **nguyên tử**:

1. Xác minh refresh token R1 còn hợp lệ, đúng client/grant, chưa bị sử dụng trước đó.
2. Đánh dấu R1 đã dùng/đã đổi và cập nhật **token family** theo policy chống reuse.
3. Tạo refresh token R2 khi rotation được áp dụng và access token T2 với scope/audience/TTL hợp lệ.
4. Ghi trạng thái bền vững trước khi trả credential mới.

Nếu R1, token family và T2 nằm trên **những shard khác nhau**, một transaction DB cục bộ **không tự bảo đảm atomicity xuyên shard**. Có thể:

| Cách tổ chức | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Collocate refresh family và trạng thái rotation theo `grant_id` | Dễ bảo đảm single-use và concurrency cho refresh | Lookup theo raw refresh token có thể cần directory đáng tin |
| Dùng transaction phân tán được hỗ trợ/đánh giá | Có thể bảo toàn atomicity giữa kho | Phức tạp, tăng độ trễ, phải hiểu failure modes |
| State machine/outbox/idempotent workflow | Phù hợp kiến trúc phân tán lớn | Cần định nghĩa rõ recovery, trạng thái trung gian và chống cấp trùng |
| Giữ access token store sharded nhưng refresh family trong kho riêng mạnh nhất quán | Tách luồng đọc access token và luồng mutation refresh | Thêm một thành phần quản trị và quan hệ khóa ngoại logic |

**Không coi HMAC lookup của access token và refresh token là cùng một mục đích**. Phân vùng, vòng đời, quyền truy cập và chính sách lưu trữ của refresh token thường cần kiểm soát riêng, vì lộ refresh token có thể dẫn tới nhiều access token mới.

## 16. Tính toán năng lực và phát hiện hot partition

Có thể ước tính sơ bộ số bản ghi cần giữ:

```text
N ≈ issue_rate_tokens_per_second × (token_lifetime_seconds + retention_seconds)
```

Ví dụ **100 access token/giây**, token sống **15 phút (900 giây)** và còn giữ bản ghi **60 phút (3.600 giây)** sau khi hết hạn:

```text
N ≈ 100 × (900 + 3600)
  ≈ 450.000 bản ghi đang nằm trong token store
```

Nếu trung bình mỗi bản ghi + phần lưu trữ ước lượng là 1 KiB, dung lượng logic khoảng **440 MiB**, **chưa** tính index, WAL, replica, backup, tombstone, phân mảnh và chi phí DB engine. Số 1 KiB là giả định minh họa; cần đo bằng dữ liệu thực.

Với **10.000 API requests/giây** và cache hit introspection tại RS là **90%**, trong mô hình một introspection trên mỗi cache miss và không gộp request, AS có thể nhận khoảng:

```text
introspection_qps ≈ 10.000 × (1 - 0,90) = 1.000/giây
```

Con số thực tế còn phụ thuộc concurrency, cache policy, refresh, single-flight, nhiều audience và request khác; **không** dùng phép ước lượng này thay load test.

### Chỉ số nên theo dõi

- `token_store_lookup_duration_seconds` theo shard, outcome, issuer category đã kiểm soát.
- `token_store_reads_total`, `writes_total`, `revocations_total`, `timeouts_total`.
- Số token còn hạn/quá hạn, dung lượng và index size **theo logical bucket và physical shard**.
- p95/p99 latency, queue depth, lock contention, replication lag, replica replay delay.
- `shard_map_version`, tỷ lệ route sai, bucket đang moving và thời gian reshard.
- `introspection_active_false_total`, lỗi AS unavailable và RS cache hit/miss.
- Độ trễ từ **revoke commit → lần RS chấp nhận cuối**, so với SLO đã phê duyệt.

Đừng dùng raw token, lookup HMAC, email, subject hoặc token ID làm metric label. Những giá trị này vừa nhạy cảm vừa tạo cardinality cực lớn. Với audit, dùng **event/correlation ID** và định danh bản ghi được bảo vệ khi thật sự cần.

### Tại sao hash tốt vẫn có hot shard?

Hash token ngẫu nhiên giúp **phân bố bản ghi** khá đều, nhưng workload có thể bị lệch do:

- Một số token được introspect lặp lại cực nhiều; **read hotspot theo token** khác với số bản ghi trên shard.
- Một shard có phần cứng/index/replica yếu hoặc đang chạy cleanup.
- Client có vòng retry không giới hạn khi AS lỗi, tạo traffic amplification.
- Thu hồi hàng loạt hoặc migration khiến một số bucket chịu tải bất thường.

Biện pháp gồm cache xác minh **có TTL hợp lệ**, single-flight, rate-limit, batch cleanup, capacity balancing, tăng shard phù hợp và load test bằng phân phối truy cập thực tế; không coi hash uniform là bảo đảm QPS uniform.

## 17. Khi một shard lỗi: quyết định lỗi nào là an toàn?

| Tình huống | Điều có thể biết | Hành vi AS/RS phù hợp |
| --- | --- | --- |
| Shard đúng trả record active và policy hợp lệ | Đã xác minh ở nguồn tin cậy | AS có thể trả `active: true`; RS kiểm aud/scope/quyền |
| Shard đúng trả “not found” nhất quán | Token không có bản ghi hợp lệ ở nguồn đó | AS có thể trả `active: false` |
| Shard unavailable/timeout | Không biết token active hay revoked | AS trả lỗi hạ tầng; RS không cấp quyền nếu thiếu cache hợp lệ |
| Shard map lệch version khi đang move | Chưa biết bản ghi có đang ở nơi khác | Không tuyên bố inactive cho tới khi route nhất quán; repair/retry giới hạn |
| Read replica trễ revoke | Có nguy cơ record active cũ | Ưu tiên nguồn consistency phù hợp, kiểm tra lag và denylist |
| Lỗi audit sink nhưng token store hoạt động | Quyết định token có thể hợp lệ, nhưng bằng chứng audit thiếu | Thực thi policy audit-outbox/backpressure, không bỏ kiểm tra token |
| Kết quả introspection cache còn TTL | Có metadata từ lần xác minh trước | RS dùng trong giới hạn policy; kiểm tra audience/scope/quyền tiếp |
| Cache hết TTL, shard vẫn lỗi | Không còn căn cứ xác minh được phê duyệt | RS từ chối, có thể `503`; không kéo dài cache ngầm |

**Đường xử lý lỗi phải phân biệt availability với authentication.** Một `503` do introspection không sẵn sàng không có nghĩa token sai; một `401 invalid_token` do `active: false` không có nghĩa database lỗi. Phân biệt giúp client retry có giới hạn và nhóm vận hành điều tra đúng vấn đề.

## 18. Reshard an toàn khi hệ thống đang chạy

Chuyển một logical bucket từ shard A sang B phải được coi là **thay đổi dữ liệu có trạng thái**, không chỉ sửa một dòng cấu hình:

1. **Chuẩn bị:** ghi nhận bucket, version shard map, capacity B và điểm rollback; kiểm tra backup, encryption, quyền dịch vụ, network ACL.
2. **Snapshot/backfill:** sao chép bản ghi token và trạng thái quan trọng (revoked, expired, version), xác minh checksum/count theo bucket mà **không xuất raw token**.
3. **Bắt kịp ghi mới:** dùng change stream/dual-write có cơ chế idempotent và thứ tự rõ ràng; không để revoke trên A mất khi B nhận snapshot cũ.
4. **Đồng bộ phiên bản:** đảm bảo B có trạng thái tối thiểu mới như A; kiểm tra `state_version`/watermark trước cutover.
5. **Cutover có kiểm soát:** cập nhật shard map version cho các AS instance; route/retry phải nhất quán khi có node chưa cập nhật.
6. **Quan sát:** theo dõi lookup miss bất thường, p95 introspection, revoke propagation, issuance errors và sự khác biệt active/inactive giữa nguồn.
7. **Rollback:** có thể quay về route cũ **mà không mất revocation hoặc token đã cấp trong thời gian chuyển**; cần sự kiện bù/đồng bộ hai chiều theo kế hoạch.
8. **Dọn shard cũ:** chỉ xóa bản sao sau khi hoàn tất quan sát, xác minh và retention; không xóa “vì thấy traffic đã giảm”.

**Thử nghiệm quan trọng:** trong lúc backfill, thu hồi token T1; sau cutover, introspection T1 **không được trả `active: true`** chỉ vì B còn snapshot trước thời điểm revoke. Cùng lúc, token T2 vừa phát hành phải được introspect chính xác, tránh lỗi “đã trả token nhưng không tìm được”.

## 19. Tình huống xuyên suốt: phát hành, introspection, thu hồi, failover

Giả sử AS quản lý opaque token cho `orders-api`, có **256 logical bucket** ánh xạ lên **4 physical shard**, dùng lookup fingerprint HMAC, TTL token **15 phút**. RS cache kết quả introspection tối đa **10 giây** theo chính sách giả định.

| Mốc | Sự kiện | Nơi xảy ra | Điều kiện an toàn |
| --- | --- | --- | --- |
| **09:00:00** | AS phát hành T1, `aud=orders-api`, `scope=orders.read` | AS tính bucket 73, shard B; commit record | Trả raw token **chỉ sau khi commit** |
| **09:00:02** | RS introspect T1 | AS route bucket 73 đến B | `active: true` từ nguồn tin cậy; RS kiểm audience/scope/quyền |
| **09:02:00** | Bộ phận bảo mật thu hồi T1 | Ghi revoke trên B, phát invalidation | Không để revoke bị mất khi replica/region chậm |
| **09:02:03** | Client dùng T1 lần nữa | RS có thể còn cache xác minh cũ | Chỉ xử lý theo TTL/invalidation đã phê duyệt và quyền hiện tại |
| **09:02:11** | RS introspect lại | AS đọc B với consistency thích hợp | `active: false`; RS từ chối `401` |
| **09:05:00** | Shard B lỗi | AS không lấy được record mới | **Không** suy ra token inactive/active; RS không fail-open |
| **09:07:00** | B được khôi phục bằng snapshot | Recovery/replay revocation | Không mở traffic trước khi áp dụng revoke của T1 |
| **09:15:00** | T1 hết hạn theo TTL gốc | Điều kiện thời gian tại AS | Dù còn record, token không còn active |

**Điểm cần rút ra:** việc chia shard không đổi định dạng opaque token, scope, audience hoặc nội dung Bearer header. Hệ thống phải giữ một chuỗi bằng chứng xuyên suốt: **issuance đã commit → lookup đúng shard → trạng thái mới đủ tin cậy → RS xác minh và phân quyền**.

## 20. Ma trận kiểm thử token store phân vùng

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Phát hành 10.000 token ngẫu nhiên, tính bucket lặp lại | Token giống nhau luôn route tới cùng bucket trong cùng key version |
| Token mới có fingerprint trùng ngoài dự kiến | AS không trả hai credential với trạng thái bị đè; kiểm tra uniqueness/collision handling |
| Introspect T1 vừa cấp ngay lập tức | Tìm được bản ghi đã commit, không bị false inactive do replica lag |
| T1 revoked rồi RS introspect | `active: false` từ nguồn trạng thái đủ mới theo SLO |
| T1 expired nhưng cleanup chưa chạy | `active: false` vì kiểm tra `expires_at` |
| Shard đúng không có record | Trả inactive nếu trạng thái đọc là nhất quán |
| Shard đúng timeout | Không trả active/false giả; lỗi phụ thuộc được ghi nhận |
| Shard map version lệch | Không route nhầm thành false inactive hoặc accept sai metadata |
| HMAC lookup/routing key đổi trong lúc token cũ còn hạn | Old/new key version có chiến lược tương thích đã kiểm thử |
| Modulo/bucket mapping thay đổi | Không mất token trong migration, không lookup sai |
| Token đã revoked trên A, bucket chuyển sang B | B vẫn nhận trạng thái revoked |
| Token mới cấp trong lúc dual-write/backfill | Đọc được trên route mới và cũ theo kế hoạch chuyển đổi |
| Replica đọc bản ghi trước revoke | Hệ thống nhận biết lag và không chấp nhận ngoài SLO |
| Restore snapshot trước revocation | Reconcile/replay event trước khi phục vụ introspection |
| AS bị mất một region | Failover không làm token bị hồi sinh hoặc vi phạm data residency |
| Tenant header giả dẫn tới shard khác | Không thay được routing có thẩm quyền hoặc metadata |
| Một token bị introspect với QPS rất cao | Rate-limit/single-flight/caching giảm hotspot, không fail-open |
| RS cache active rồi token bị revoke | Độ trễ từ chối bị giới hạn theo policy cache/invalidation |
| Token có audience cho API A được gửi tới B | B từ chối dù AS từng công nhận token active |
| Token scope đúng nhưng subject không có quyền với tenant | RS từ chối do object-level authorization |
| Log, metric, error tracker ở mọi shard | Không chứa raw token, refresh token, Basic credential hoặc secret HMAC |

Nên kiểm tra các tình huống này bằng **credential giả của môi trường thử nghiệm**, tránh dùng token production trong test/snapshot. Khi chạy chaos test, phải có chính sách quyền và môi trường rõ ràng; không gây gián đoạn hạ tầng thật ngoài phạm vi cho phép.

## 21. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist thiết kế:**

- Chọn partition key từ **access pattern thật**: introspection thường tra theo token/fingerprint, không theo user/tenant do client khai.
- Phân biệt DB partition với **physical sharding, replica và region**, không kỳ vọng partition một instance tự tạo scale-out.
- Raw opaque token được sinh bằng CSPRNG và **không lưu/log như plaintext credential** khi không cần; lookup key/HMAC được bảo vệ.
- Router và shard map do AS kiểm soát, có version, logical buckets ổn định và quy trình reshard có rollback.
- Issuance **commit metadata trước token response**; introspection không chấp nhận false inactive vì replica/route chưa cập nhật.
- Token store giữ scope, audience, expiry, revoked state, client/subject/grant policy nhất quán theo token.
- Introspection caller được xác thực/phân quyền; RS chỉ tin `active` và metadata từ AS/cơ chế xác minh tin cậy.
- Revocation có consistency/SLO rõ, không để read replica, cache, migration hoặc restore **hồi sinh token**.
- TTL và cleanup tách biệt: **quá hạn luôn bị từ chối** dù bản ghi chưa xóa; retention/audit được tôn trọng.
- Refresh token family có chiến lược transaction/reuse detection **không bị phá bởi cross-shard mutation**.
- AS và RS phân biệt `inactive`, **timeout/unavailable** và thiếu scope/sai audience; không fail-open khi shard lỗi.
- Cache introspection có TTL, issuer/caller/audience context và cơ chế invalidation theo yêu cầu thu hồi.
- Có dashboard QPS, latency, hot bucket, shard map version, replication lag, revocation delay, cleanup backlog và bảo vệ dữ liệu log.
- Kiểm thử gồm key rotation, reshard giữa revoke, failover, restore snapshot, tenant spoofing và cache stale.

**Câu hỏi tự kiểm tra:**

1. Vì sao phân vùng theo `tenant_id` do client gửi có thể nguy hiểm khi introspect opaque token?
2. Hash partition trong PostgreSQL khác application-level sharding qua nhiều DB như thế nào?
3. Vì sao đổi `bucket_count` bằng phép modulo có thể khiến token còn hạn “mất tích”?
4. HMAC lookup key có vai trò gì; vì sao không đưa raw token hoặc fingerprint vào metric label?
5. Nếu AS đã commit revoke nhưng introspection đọc read replica trễ, RS có thể mắc lỗi gì?
6. Khi shard timeout, AS có nên trả `{"active": false}` không? Phân biệt với token không tồn tại tại shard tin cậy.
7. Vì sao restore snapshot trước thời điểm revoke có thể hồi sinh một token và làm sao phòng tránh?
8. Token store có `expires_at` rồi, vì sao vẫn cần kiểm tra expiry mỗi khi introspect dù cleanup chạy hằng giờ?
9. Vì sao refresh token rotation có thể gặp vấn đề atomicity nếu dữ liệu token family nằm trên nhiều shard?
10. Trong quá trình reshard, cần đảm bảo điều gì với token vừa được cấp và token vừa bị thu hồi?

**Ghi nhớ:** phân vùng token store là lựa chọn **lưu trữ và định tuyến nội bộ**, không biến opaque token thành một token tự mô tả. Kiến trúc tốt thường dùng **tra cứu chính xác theo fingerprint**, logical bucket ổn định và shard map được bảo vệ; giữ trạng thái token **nhất quán qua phát hành, introspection và thu hồi**; tách vai trò của replica, cache, TTL và region. Khi AS không thể xác minh do shard/routing/replication lỗi, **không được cấp quyền mặc định**. Chỉ khi RS có bằng chứng token còn hoạt động, đúng audience, đủ scope và quyền tài nguyên thì request mới được chấp nhận.

**Tài liệu chuẩn tham khảo:** RFC 6749 (*The OAuth 2.0 Authorization Framework*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 7009 (*OAuth 2.0 Token Revocation*); RFC 7662 (*OAuth 2.0 Token Introspection*); RFC 8707 (*Resource Indicators for OAuth 2.0*); RFC 9700 (*Best Current Practice for OAuth 2.0 Security*).
