# Retention metadata

## 1. Retention metadata là gì trong hệ thống opaque access token?

**Metadata retention** là chính sách quyết định **những thông tin đi kèm token cần được giữ ở đâu, vì mục đích gì, trong bao lâu và xóa/giảm khả năng nhận diện như thế nào khi hết nhu cầu**. Đây là bài toán riêng tư và quản trị dữ liệu, nhưng ảnh hưởng trực tiếp đến hoạt động xác thực, thu hồi token, điều tra sự cố và tính sẵn sàng của hệ thống.

Trong OAuth 2.0, một **opaque access token** thường là chuỗi khó đoán. Client không cần hiểu cấu trúc nội bộ; Resource Server (RS) thường xác minh token qua **Authorization Server (AS)** bằng **token introspection** theo RFC 7662. AS có thể gắn token với metadata như:

- Định danh **chủ thể** (user hoặc service principal) và **OAuth client**.
- **Scope** đã cấp, **audience/resource** được phép truy cập, **issuer**.
- Thời điểm phát hành `iat`, chưa có hiệu lực trước `nbf`, hết hạn `exp`.
- Trạng thái `active`, `revoked_at` và thông tin grant/token family.
- DPoP/mTLS **sender-binding metadata** nếu có.
- Thông tin vận hành và phát hiện gian lận như IP, user-agent, thiết bị, phiên, vùng triển khai.

**Không phải mọi trường đều phải tồn tại hoặc được trả về cho RS.** RFC 7662 yêu cầu trường Boolean `active` trong phản hồi introspection thành công; nhiều metadata khác là tùy chọn theo chuẩn và cần hợp đồng cụ thể giữa AS–RS.

Một quyết định sai có thể xảy ra theo hai chiều:

1. **Giữ quá lâu:** dữ liệu về hoạt động người dùng, scope, quan hệ client/thiết bị, token fingerprint hoặc logs tồn tại sau khi không còn lý do chính đáng, làm tăng rủi ro lộ lọt và theo dõi.
2. **Xóa quá sớm:** AS không còn đủ trạng thái để trả introspection nhất quán, không ngăn token đã thu hồi bị “hồi sinh” khi restore backup, mất bằng chứng điều tra hoặc không đáp ứng thời hạn lưu giữ bắt buộc theo quy định áp dụng.

**Mục tiêu:** chỉ thu thập metadata cần thiết, tách dữ liệu **phải còn để xác minh** khỏi dữ liệu **chỉ giữ để audit**, áp dụng thời hạn và quyền truy cập theo mục đích, rồi chứng minh vòng đời xóa thực sự hoạt động.

Bài nằm trong chương **Privacy** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, liên hệ với phân biệt opaque/JWT, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi.

### 1.1. Đừng nhầm bốn loại “thời hạn”

| Khái niệm | Ví dụ minh họa | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Token lifetime** | Access token hết hạn sau 15 phút | Token còn được RS chấp nhận đến khi nào? |
| **Introspection cache TTL** | RS giữ `active:true` tối đa 15 giây | RS được dùng kết quả xác minh cũ bao lâu? |
| **Metadata retention** | AS lưu state/tombstone theo policy riêng | Hệ thống còn giữ metadata gắn token bao lâu? |
| **Audit/log retention** | Audit sự kiện ở kho có quyền xem hạn chế | Cần chứng cứ vận hành/an ninh trong bao lâu? |

Không có quy tắc “metadata retention = `expires_in`”. Token đã hết hạn có thể không cần nằm ở **online token lookup**, trong khi một **revocation tombstone** hoặc security audit được giữ có giới hạn để chống trạng thái cũ và điều tra. Ngược lại, một request log chứa raw token không trở nên được phép lưu chỉ vì token có TTL 15 phút.

### 1.2. Một câu hỏi trung tâm

Đối với **mỗi field, mỗi bản sao, mỗi hệ thống lưu**, hãy hỏi:

> Nếu xóa field này ngay bây giờ, chức năng bảo mật hoặc nghĩa vụ cụ thể nào sẽ hỏng? Nếu chưa thể trả lời, tại sao vẫn cần giữ nó?

Không lấy lý do chung “để debug sau này” làm ngoại lệ tự động cho retention vô thời hạn.

## 2. Vòng đời metadata từ phát hành đến xóa

Sơ đồ sau chỉ là **kiến trúc ví dụ** cho opaque reference token dùng Token Store. Một số AS quản lý trạng thái theo cấu trúc khác; OAuth không bắt buộc một kiểu database.

~~~mermaid
flowchart TD
    G[Client được cấp grant] --> ISSUE[AS phát opaque access token]
    ISSUE --> ONLINE[(Online Token Store)]
    ONLINE --> INTR[Introspection theo RS caller]
    INTR --> CACHE[(RS positive cache ngắn hạn)]
    CACHE --> AUTH[Scope + audience + ACL]
    ONLINE --> REVOKE[Expired / revoked / grant disabled]
    REVOKE --> CLEAN[Cleanup online state / tombstone theo policy]
    ISSUE --> AUDIT[(Audit sự kiện tối thiểu)]
    REVOKE --> AUDIT
    ONLINE --> BACKUP[(Backup / DR)]
    AUDIT --> ARCH[(Audit archive với retention riêng)]
    CLEAN --> VERIFY[Xác minh xóa / không hồi sinh token]
    BACKUP --> VERIFY
    ARCH --> VERIFY
~~~

### 2.1. Từng giai đoạn tạo ra dữ liệu gì?

| Giai đoạn | Metadata chính | Điểm riêng tư quan trọng |
| --- | --- | --- |
| **Grant/consent** | Client ID, chủ thể, scopes/resources, thời điểm grant | Không thu thông tin người dùng ngoài mục đích authorization |
| **Issue token** | Handle lookup, issuer, scope, aud, timestamps, binding | Không cần lưu raw token trong logs; scope/aud có thể tiết lộ quyền nhạy cảm |
| **Use token** | RS request ID, kết quả authorization | Tránh lưu Bearer token/IP/body không cần thiết ở mọi hop |
| **Introspection** | `active` và tập metadata RS được phép biết | Không trả mọi field từ AS database theo mặc định |
| **Caching** | Bản sao metadata tại RS/gateway | TTL ngắn, bảo vệ cache và không dùng quá `exp` |
| **Revocation** | `revoked_at`, token/grant ID, version, event | Giữ đủ trạng thái ngăn token cũ quay lại active |
| **Expiration** | `exp`, kết quả cleanup | Xóa state không còn cần nhưng kiểm soát replication/restore |
| **Audit/IR** | Event type, time, reason, request ID, verified principal | Tách khỏi online token state, role và retention riêng |
| **Backup/archive** | Snapshot và bản sao event | Có lịch loại bỏ, mã hóa, access controls và restore test |

**Không nên sao chép toàn bộ token record sang audit** “cho tiện”. Audit thường chỉ cần một ID nội bộ không dùng làm credential, loại sự kiện, timestamp và các trường cần thiết để giải thích quyết định.

## 3. Phân loại metadata: tất cả không có cùng mức nhạy cảm

| Metadata hoặc dữ liệu | Mục đích hợp lý | Rủi ro khi lưu/tiết lộ |
| --- | --- | --- |
| **Raw access token** | Trình token cho RS; có thể cần tra lookup trong bộ nhớ AS | Là credential; lộ có thể bị sử dụng lại |
| **Lookup key của token** | Tìm bản ghi trạng thái | Nếu thiết kế yếu có thể hỗ trợ dò token; cũng là correlator |
| **Internal token ID** | Quản lý revoke/cache/audit | Có thể liên kết hoạt động theo token, tùy thiết kế |
| **`sub`** | Quyền chủ thể hoặc audit | Theo dõi/correlation người dùng qua nhiều API |
| **`client_id`** | Ràng buộc grant, kiểm toán client | Tiết lộ tổ chức, ứng dụng/quan hệ truy cập |
| **`scope`** | Quyết định quyền theo API | Tiết lộ khả năng/role nhạy cảm |
| **`aud`** | Chỉ định RS nhận token | Tiết lộ topology và ứng dụng người dùng truy cập |
| **`iss`** | Xác định AS đáng tin | Có thể tiết lộ tenant/realm/identity provider |
| **`iat`/`nbf`/`exp`** | Giới hạn thời gian | Cho phép suy đoán thời điểm hoạt động/phiên |
| **`revoked_at`, grant ID** | Thu hồi, chống token reuse/rollback | Liên kết sự kiện an ninh với người dùng |
| **`cnf.jkt`, `cnf.x5t#S256`** | DPoP/mTLS binding | Có thể là định danh khóa/chứng chỉ ổn định |
| **IP, user-agent, device ID** | Security anomaly detection nếu có mục đích | Theo dõi thiết bị/vị trí và nhận dạng gián tiếp |
| **Response introspection** | RS kiểm tra token | Có thể sao chép `sub`, scope/aud và metadata qua nhiều RS |
| **Audit/correlation event** | Incident response | Dữ liệu lịch sử hành vi, có thể nhạy cảm ngay cả khi token hết hạn |

### 3.1. Nhạy cảm không chỉ là secret

**Token value** có thể là credential phải giữ bí mật tuyệt đối. Trong khi đó `sub` hoặc `aud` không nhất thiết là bí mật dùng để đăng nhập, nhưng vẫn có thể là **dữ liệu cá nhân hoặc dữ liệu quan hệ truy cập nhạy cảm**.

Chẳng hạn, chỉ cần biết một pseudonymous subject đã sử dụng đồng thời API tài chính và chăm sóc sức khỏe có thể tiết lộ hành vi hoặc lợi ích riêng tư dù không biết tên thật. Vì vậy:

- **Credential secrecy:** không log/công bố access/refresh token.
- **Personal data minimization:** không phân phát/giữ metadata liên quan chủ thể quá nhu cầu.
- **Access control:** chỉ AS và RS caller có thẩm quyền đọc đúng phần họ cần.
- **Retention:** dữ liệu có ngày hết nhu cầu riêng, không áp một TTL cho tất cả.

### 3.2. Pseudonymization khác anonymization

Một `sub="user-42"` được thay bằng `"usr_8a1..."` **không mặc định là dữ liệu ẩn danh**. Nếu AS còn bảng ánh xạ, hoặc có thể ghép với logs khác để nhận diện người dùng, đây là dữ liệu **được giả danh** (pseudonymized), vẫn cần kiểm soát riêng tư.

Plain SHA-256 của user ID hoặc token cũng không tự bảo đảm anonymization. Với user ID ít entropy, attacker có thể thử các giá trị ứng viên. Nếu cần correlation, có thể dùng ID theo từng RS hoặc HMAC được thiết kế; phải quản lý khóa, miền định danh và retention.

## 4. RFC 7662: metadata nào nên trả cho Resource Server?

RFC 7662 cho RS được xác thực và phân quyền hỏi AS về trạng thái token. Ví dụ request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Phản hồi **minh họa tối thiểu** cho token đang hoạt động tại Orders:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "sub": "orders-user-pseudonym-7"
}
~~~

**`active` là bắt buộc trong phản hồi thành công**; các field như `scope`, `sub`, `aud`, `iss`, `exp` **tùy chọn theo RFC**, nhưng hợp đồng AS–RS có thể yêu cầu một số field để bảo đảm xác minh. **Không trả tất cả metadata chỉ vì AS đang lưu chúng.**

### 4.1. Privacy by minimization theo RFC 7662

RFC 7662 có một mục **Privacy Considerations** riêng: introspection response có thể chứa thông tin nhạy cảm như user identifier; cần ngăn lộ tới bên không được phép. AS có thể sử dụng **định danh opaque theo từng dịch vụ** và **bỏ những field không cần thiết**. Xem [RFC 7662, Mục 5](https://www.rfc-editor.org/rfc/rfc7662#section-5).

Ứng dụng thực tế:

~~~text
Token state tại AS:
  subject_global_id = person-987654
  client_id = shop-web
  granted_scopes = orders.read, payments.refund, profile.email
  audience = Orders, Payments
  email = hidden@example.test       # Nếu AS cần lưu theo mục đích khác
  device_risk_score = restricted_internal

Orders RS introspection:
  active = true
  sub = orders-subject-8a1
  scope = orders.read
  aud = Orders
  exp = token-exp

Không trả:
  email, payments.refund, device_risk_score, user_global_id
~~~

Ví dụ là **chính sách minh họa**, không phải response format bắt buộc. Nếu AS lọc scopes theo RS caller, phải duy trì **tính đúng của authorization** và rõ hợp đồng của `aud`/`scope`; không diễn giải một field không có thành quyền mặc định.

### 4.2. `active:false` không nên lộ thêm metadata

Khi token không tồn tại, expired, revoked hoặc AS không được phép tiết lộ thông tin cho caller, mẫu trả:

~~~json
{"active": false}
~~~

Theo RFC 7662, phản hồi inactive **SHOULD NOT** chứa claims ngoài `active:false` để tránh lộ trạng thái nội bộ. Đừng trả kèm email, subject, device, reason chi tiết hoặc grant history trong response public chỉ để debug. Xem [RFC 7662, Mục 4](https://www.rfc-editor.org/rfc/rfc7662#section-4).

Audit nội bộ có thể ghi reason code ở kênh có phân quyền, **không dùng introspection endpoint làm API tra cứu profile người dùng**.

### 4.3. Context theo RS caller

Giả sử AS cấp token cho **Orders**, còn Payments nhận được chuỗi token đó do một client sai hoặc lộ credential:

~~~text
Orders RS authenticated caller:
    AS may return active=true + minimal Orders scope.

Payments RS authenticated caller:
    AS may return active=false or a contract-defined
    response that does not authorize Payments.
~~~

RFC 7662 **cho phép AS phản hồi khác nhau theo protected resource**. Tuy nhiên hành vi lọc audience/caller **không tự bật ở mọi AS**; RS phải thực thi audience và issuer contract đáng tin, không dựa vào tên token.

### 4.4. Giới hạn metadata bổ sung qua introspection extensions

Nếu RS gửi thêm IP client, device score hoặc context request qua một extension introspection riêng, việc đó **tạo thêm dữ liệu cần quản lý retention và privacy** ở AS. Cần định nghĩa mục đích, cần thiết, độ chính xác, quyền truy cập và thời hạn cho chính các field mở rộng; không gộp mọi context request vào Token Store.

## 5. Bài toán mục đích: ai cần dữ liệu nào để làm gì?

**Định nghĩa mục đích trước khi chọn thời hạn**. Một thiết kế có thể có các tập dữ liệu độc lập:

| Purpose | Trường tối thiểu ví dụ | Người/hệ thống được truy cập | Điểm kết thúc mục đích |
| --- | --- | --- | --- |
| **Online token validation** | Lookup key, active state, issuer, scope, audience, exp, binding | AS/introspection service | Khi token không thể được chấp nhận, sau consistency safety |
| **Revocation enforcement** | Token/grant ID, revoked state/version/tombstone | AS, replication, authorized RS cache events | Khi mọi bản sao và token liên quan không thể hồi sinh |
| **RS authorization** | `active`, aud/scope, principal ID cần cho ACL, exp | RS đúng audience | Khi cache hết TTL hoặc request kết thúc |
| **Session/grant management** | Grant ID, client, chủ thể, scopes/resources, trạng thái | AS consent/session service | Khi grant chấm dứt và nghĩa vụ retention hoàn thành |
| **Security audit** | Event time/type, verified IDs, decision/reason | Security/audit role | Theo retention audit được phê duyệt |
| **Fraud/anomaly analysis** | Tín hiệu tối thiểu đã được phê duyệt | Restricted risk analytics | Khi cửa sổ điều tra/mô hình hết nhu cầu |
| **Operational metrics** | Route template, status, latency, result category | SRE/observability | Theo SLA/telemetry retention |
| **Backup/DR** | Snapshot/token state hoặc log kiểm soát | DR automation/admin | Khi snapshot hết hiệu lực và khả năng restore không cần bản cũ |

Nếu một field phục vụ hai mục đích, có thể cần **hai hình thức lưu khác nhau**: online record chứa metadata để xác thực; audit record chỉ chứa ID/sự kiện tối thiểu. Tránh sao chép toàn bộ online record sang mọi data sink.

### 5.1. Phân tách quyền truy cập cùng với retention

Thời hạn lưu ngắn không đủ nếu có quá nhiều người được xem metadata. Ví dụ database Token Store có thể được mã hóa và retention 15 phút, nhưng một nhà cung cấp APM đã ghi `sub`/scope/device/IP và giữ 90 ngày với nhiều tài khoản đọc.

Một chính sách retention tốt cần **inventory mọi bản sao**, gồm:

- Online AS Token Store và grants DB.
- Replica, redis caches, authorization decision caches.
- RS local/distributed introspection caches.
- Gateway/auth proxy caches.
- Audit logs, access logs, tracing, metrics, SIEM.
- Analytics lake, exports, customer support và incident tickets.
- Backups, snapshots, disaster recovery, immutable archives.

**Không có “retention toàn hệ thống = 30 ngày”** nếu mỗi hệ thống sao chép dữ liệu có retention khác nhau.

## 6. Retention matrix: gắn từng bản ghi với mục đích và thời hạn

Một **retention schedule** hiệu quả không chỉ ghi “xóa sau N ngày”. Nó nên mô tả:

1. **Dataset/field** đang giữ.
2. **Owner** chịu trách nhiệm.
3. **Mục đích** và điều kiện có quyền xử lý.
4. **Mốc bắt đầu** tính retention.
5. **Điều kiện kết thúc hoặc TTL**.
6. **Bản sao** và backup/export còn giữ.
7. **Hành động khi hết hạn**: xóa, chuyển archive, tổng hợp, pseudonymize hay giữ theo legal hold hợp lệ.
8. **Bằng chứng kiểm tra**: job metrics, số lượng record, quá hạn, access logs, restore drill.

### 6.1. Bảng minh họa, không phải thời hạn chuẩn

| Dataset | Retention ví dụ trong một hệ thống giả định | Tại sao | Sau khi hết nhu cầu |
| --- | --- | --- | --- |
| **Access token online state** | Đến `exp` + cửa sổ consistency được duyệt | Introspection, expiration/revocation | Xóa/đánh dấu inactive; đảm bảo stale replica không phục hồi |
| **Refresh token/grant online state** | Đến khi refresh/grant chấm dứt theo policy | Refresh rotation, reauthorization | Dọn active state và family/tombstone phù hợp |
| **Revocation tombstone** | Đến khi token liên quan không thể được chấp nhận/khôi phục, cộng DR safety | Không hồi sinh token từ state cũ | Compaction/anonymization sau kiểm chứng |
| **RS positive introspection cache** | Ví dụ tối đa 10 giây, không vượt `exp` | Giảm round-trip AS | Evict/expire, không đưa vào analytics |
| **RS negative cache** | Rất ngắn hoặc không cache, theo contract | Giảm request token invalid lặp | Evict, không coi timeout là token inactive |
| **Request telemetry** | Ví dụ 7 ngày nếu đáp ứng vận hành | Latency, error rates, correlation | Xóa/tổng hợp theo route, không chứa token |
| **Security audit** | Ví dụ 60 ngày nếu đủ nhu cầu IR và hợp lệ theo quy định áp dụng | Điều tra sự kiện an ninh | Xóa hoặc archive giới hạn nếu được phép |
| **Backup snapshots** | Ví dụ chu kỳ 14 ngày với chính sách DR cụ thể | Restore service, chống mất dữ liệu | Delete snapshot và khóa truy cập đúng lịch |
| **Aggregated metrics** | Theo mục đích SLO đã duyệt | Xu hướng, capacity | Tổng hợp không còn ID cá nhân hoặc xóa |

**Các con số trong bảng là ví dụ thiết kế, không phải thời hạn bắt buộc của OAuth, RFC 7662 hay luật riêng tư.** Giá trị thật tùy loại dữ liệu, lĩnh vực, nghĩa vụ pháp lý, xác suất khôi phục từ snapshot, yêu cầu incident response, SLA và đánh giá riêng tư.

### 6.2. Hai mốc bắt đầu retention thường bị lẫn

Một record có thể có:

~~~text
issued_at        = 10:00
expires_at       = 10:15
revoked_at       = 10:07
audit_event_at   = 10:07
deleted_at       = 10:20   # ví dụ cleanup online
~~~

Nếu token bị revoke lúc 10:07, **authorization phải ngừng theo trạng thái revoke**, không chờ đến 10:15. Nhưng việc **xóa metadata online** vào lúc 10:07 chưa chắc đúng nếu còn replica/caches hoặc grant family cần quản lý.

Ngược lại, audit event “token revoked” có thể được tính retention **từ lúc sự kiện xảy ra** (10:07), không phải từ `issued_at` (10:00), tùy retention schedule.

### 6.3. Dùng hạn theo sự kiện và hạn tuyệt đối

Có hai loại quy tắc:

- **Time-to-live:** xóa sau thời gian xác định kể từ khi tạo/sự kiện.
- **Event-based retention:** chỉ xóa khi một điều kiện được thỏa, ví dụ “sau khi token hết hạn *và* mọi RS cache đã quá hạn *và* replication/restore safety window kết thúc”.

Với bảo mật phân tán, **event-based condition** thường chính xác hơn một TTL cố định duy nhất; nhưng phải thiết kế job có cách kiểm chứng điều kiện, không giữ vô thời hạn vì “chưa chắc replica đã ổn”.

## 7. Xác định hạn cho online Token Store

Một kiến trúc opaque reference token đơn giản:

~~~text
raw_token = random_opaque_handle(secure_random_bytes)
lookup_key = keyed_hash(secret_for_token_lookup, raw_token)

TokenStore[lookup_key] = {
    token_id: "tok-7f2",
    issuer_id: "commerce-as",
    subject_ref: "principal-42",
    client_id: "shop-web",
    grant_id: "grant-19",
    granted_scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: 1893455100,
    expires_at: 1893456000,
    revoked_at: null,
    state_version: 8
}
~~~

Đây là **schema minh họa**, không phải định dạng OAuth. Token Store có thể dùng HMAC, random lookup key, salted/peppered hash hoặc cơ chế khác phù hợp entropy và threat model; **AS không bắt buộc lưu raw token dưới dạng có thể truy xuất** để xác minh.

### 7.1. Vì sao không nên dùng plaintext token làm database key có thể tra cứu?

Nếu log database, truy vấn APM, admin UI hoặc một bản export lộ toàn bộ raw access tokens, người đọc dữ liệu có thể trình token tới RS khi còn active.

Một **lookup key không thể dùng như Bearer credential** giảm thiểu rủi ro khi Token Store bị xem trái phép, dù metadata vẫn có thể là dữ liệu riêng tư.

Một lựa chọn:

~~~text
lookup_key = HMAC_SHA256(secret_lookup_key, raw_access_token)
~~~

HMAC không tự làm database an toàn. Còn cần:

- Bảo vệ khóa HMAC tách khỏi DB.
- Kiểm soát quyền đọc/write và backups.
- Không đưa raw token vào query logs hoặc traces.
- Lập kế hoạch rotate khóa lookup nếu AS còn token chưa hết hạn.
- Đánh giá collision/entropy, giới hạn input và so sánh an toàn theo thiết kế.

Nếu rotate HMAC key mà không có giai đoạn migration, AS có thể **không tìm được token hợp lệ**, làm gián đoạn introspection. Không thay khóa lookup mà chưa xét online token lifetime.

### 7.2. Dọn bản ghi sau expiration

Mô hình:

~~~text
if token is active and now < exp:
    retain_online_state_needed_for_introspection()

if token is expired or revoked:
    deny_for_authentication_immediately()
    schedule_cleanup_according_to_consistency_and_legal_policy()
~~~

Đọc không tìm thấy token có thể dẫn tới `active:false`, nhưng cần bảo đảm **không có bản sao cũ có thể ghi lại state active**. Cleanup phải kết hợp version/tombstone/replication semantics với backup restore.

### 7.3. Không xóa grant còn hoạt động theo hạn access token

Một grant có thể phát hành nhiều access tokens trong vài giờ hoặc ngày tùy policy, trong khi mỗi access token chỉ sống 10 phút. Xóa record grant vì **access token A1 đã hết hạn** có thể:

- Làm hỏng refresh flow hợp lệ.
- Mất khả năng revoke các token dựa trên grant.
- Xóa nhầm consent preference của user.
- Mất dấu refresh-token rotation/reuse events cần thiết.

**Grant lifecycle khác access token lifecycle.** Phải có retention schedule riêng cho refresh token/grant/family.

## 8. Revocation tombstone: vì sao đôi khi phải giữ một ít state sau hạn?

Một **tombstone** là dấu trạng thái cho biết một token/grant đã bị vô hiệu, thường kèm version hoặc thời điểm. Nó giúp ngăn bản ghi cũ từ replica, cache hoặc backup **hồi sinh token đã revoked**.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát token
    Active --> Expired: now đạt exp
    Active --> Revoked: revoked_at được commit
    Expired --> CleanupEligible: hết safety window phù hợp
    Revoked --> CleanupEligible: không còn khả năng nhận token bị thu hồi
    CleanupEligible --> MinimalAudit: chỉ giữ audit tối thiểu nếu cần
    CleanupEligible --> Deleted: không còn mục đích hợp lệ
    MinimalAudit --> Deleted: retention audit kết thúc
    Deleted --> [*]
~~~

### 8.1. State monotonic và version

Ví dụ:

~~~text
Token T1 active version=8.
AS-A revoke T1 -> version=9, state=REVOKED.
AS-B replica còn version=8.

Đúng:
  consumer chỉ chấp nhận version >= known version.
  stale version=8 không ghi đè REVOKED version=9.

Sai:
  "last write wins" không có version/ordering phù hợp
  -> token T1 có thể thành ACTIVE trở lại.
~~~

Giữ tombstone có chi phí riêng tư: nó là bằng chứng lịch sử về việc một credential tồn tại và bị thu hồi. Nên lưu **ít field nhất** cần chống hồi sinh: token/grant ID không dùng được làm credential, issuer/tenant context, revoked version, expiry horizon và các metadata routing thiết yếu.

### 8.2. Cửa sổ retention của tombstone

Không có quy tắc chung:

~~~text
tombstone_retention = 90 days
~~~

cho mọi hệ thống. Thay vào đó, đặt câu hỏi:

1. Token cuối cùng có thể được chấp nhận tới khi nào (`exp`/clock uncertainty)?
2. Replication và event queues có thể trễ tối đa bao lâu?
3. Cache của gateway/RS có TTL tối đa bao nhiêu và có invalidation không?
4. Backup/snapshot **cũ nhất còn được phép restore** có thể tái xuất state active nào?
5. Có *revocation journal* và restore reconciliation chống rollback state không?
6. Cần audit đã được phê duyệt trong thời gian nào?

Nếu token không bao giờ được chấp nhận sau `exp` và mọi reader tuân được quy tắc, online tombstone có thể đủ ngắn. Nếu backup restore vẫn có nguy cơ đưa state cũ trở lại, cần **restore guard/journal** hoặc retention phù hợp, không chỉ xóa tombstone để tiết kiệm dung lượng.

### 8.3. Đừng giữ toàn bộ subject profile làm tombstone

Một tombstone không cần mặc định chứa email, IP lịch sử, user-agent, scopes của mọi grant hoặc device risk score.

~~~json
{
  "token_id": "tok-7f2",
  "issuer_id": "commerce-as",
  "state": "REVOKED",
  "state_version": 9,
  "expires_at": 1893456000
}
~~~

Schema trên chỉ là ví dụ; dữ liệu issuer/grant có thể cần được giữ theo ranh giới tenant. Có thể **compaction** nhiều sự kiện thành một trạng thái bị revoke có version, nhưng phải bảo đảm audit và event consistency theo hợp đồng.

## 9. Caching introspection: retention rất ngắn vẫn có ý nghĩa riêng tư

RS thường cache response introspection tích cực để giảm tải AS. Tuy nhiên response có thể mang `sub`, scope/audience, issuer, thời gian và binding: **cache này cũng là bản sao dữ liệu liên quan người dùng**.

### 9.1. Giới hạn TTL theo RFC 7662 và `exp`

RFC 7662 cho phép cache introspection nhưng cảnh báo dữ liệu trở nên cũ khi token bị revoked; nếu response có `exp`, **không được cache quá thời điểm `exp`**. Xem [RFC 7662, Mục 4](https://www.rfc-editor.org/rfc/rfc7662#section-4).

Một chính sách ví dụ:

\[
TTL_{\text{cache}}=\max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

Trong đó `δ` là safety margin theo clock/latency. Ví dụ:

~~~text
max_positive_ttl = 20 seconds
time_until_exp  = 9 seconds
safety_margin   = 2 seconds

effective_ttl = max(0, min(20, 9 - 2))
              = 7 seconds
~~~

**TTL dương tối đa là 7 giây** ở ví dụ, không phải 20. Đồng hồ AS/RS cần được đồng bộ; safety margin 2 giây **không bù được** RS chạy chậm 30 giây.

Nếu không có `exp` trong response (tùy chọn theo RFC), RS cần chính sách TTL hợp đồng rõ hoặc không cache; **không tự chọn retention vô hạn** chỉ vì `active:true`.

### 9.2. Cache key gắn bối cảnh và tránh lộ token

~~~text
key = (
    trusted_issuer,
    authenticated_rs_caller,
    expected_audience,
    HMAC_SHA256(local_cache_key_secret, raw_access_token)
)
~~~

Đây là **gợi ý thiết kế**, không phải field/thuật toán RFC bắt buộc. Đặc biệt:

- Không dùng raw Bearer token làm **metric label**, log line hoặc debug cache key.
- Không share cache decision giữa issuer/RS caller/audience khác.
- Bảo vệ metadata nằm trong cache bằng memory/security access controls.
- Nếu cache lưu `sub` pseudonym, phải tính cả cache trong inventory của dữ liệu cá nhân.
- Cache hit không **gia hạn TTL kiểu sliding** nếu không có một lần xác minh mới.

### 9.3. Dọn cache khi revoke, không dùng timeout thành false

AS trả `active:false` nghĩa token không được xác minh là active. Nếu AS timeout/HTTP 5xx, đó là **lỗi hạ tầng**, không phải response `active:false`.

~~~text
on_introspection_timeout():
    if valid_cached_entry_for_same_context_and_hard_ttl():
        proceed_under_approved_cache_policy()
    else:
        fail_closed_verification_unavailable()
~~~

Không “giữ metadata cũ thêm 24 giờ để chịu lỗi AS”. Cách đó vừa **tăng retention không cần thiết** vừa có thể **tiếp tục chấp nhận token revoked**.

### 9.4. Cache dương và cache âm có mục đích khác nhau

**Positive cache** chứa metadata của một token đã xác minh và có thể bao gồm subject/scope. **Negative cache** thường chỉ cần lưu dấu *không active* rất ngắn để giảm tải, tránh lộ thông tin nội bộ. Với negative cache cần cân nhắc token mới chưa đồng bộ giữa các AS replica; không cache lỗi AS thành `active:false`.

Nếu có push invalidation, cần chống race trong đó một response introspection `active:true` được tạo trước revoke nhưng tới RS **sau** sự kiện revoke rồi bị cache lại. Generation/tombstone có thể giúp chống stale reinsert. Privacy cleanup và revocation consistency cần được kiểm thử cùng nhau.

## 10. Retention ở logs, traces và security audit

Một AS lưu metadata trong Token Store ngắn hạn nhưng APM ghi toàn bộ introspection response có thể khiến **user ID và scope tồn tại lâu hơn rất nhiều** ở một hệ thống khác.

### 10.1. Không log raw credential

Các dữ liệu phải tránh ghi raw:

- `Authorization: Bearer <access_token>`.
- `Authorization: Basic <rs-credential>` ở introspection.
- Form field `token`, `refresh_token`, `client_secret`, authorization `code`.
- DPoP proof JWT và private key.
- Cookies/session identifiers và full URL có token trong query/path.

Sự khác nhau giữa opaque và JWT **không thay đổi nguyên tắc này**. Opaque token bị lộ vẫn có thể được trình lại; JWS JWT còn có thể lộ payload claims.

### 10.2. Log kết quả và thời gian thay vì profile

Ví dụ:

~~~json
{
  "event": "oauth.introspection.completed",
  "issuer_id": "commerce-as",
  "resource_server": "orders-api",
  "result": "inactive",
  "duration_ms": 18,
  "request_id": "req-55",
  "status_code": 200
}
~~~

Không cần log `sub`, `aud`, toàn bộ scope, email hoặc raw token để biết introspection đang có lỗi hay không. Nếu audit đặc thù cần principal ID, dùng **một pipeline riêng được phân quyền** thay vì nâng cấp mọi access log thành kho định danh người dùng.

### 10.3. Retention audit không phải retention cache

Một tổ chức có thể chọn:

- RS cache `active:true` vài giây.
- Access log có request ID và route trong vài ngày.
- Security audit record giữ lâu hơn để điều tra theo mục đích/luật áp dụng.

Điều này **có thể hợp lý** nếu dữ liệu được thu thập đúng mục đích và truy cập giới hạn. Ngược lại, không nên giữ toàn bộ introspection payload trong security audit chỉ vì “audit cần dài hạn”.

### 10.4. Traces và analytics cũng là bản sao metadata

OpenTelemetry/APM có thể chứa `url.full`, request/response headers, exception attributes hoặc user/device IDs theo cấu hình. Kiểm tra **source instrumentation, collector, exporter, backend, dashboard và các bản xuất**. Chỉ che ở UI không có nghĩa dữ liệu không nằm ở storage gốc.

Sự kiện có retention dài nên ưu tiên **số đếm/tổng hợp** theo API/status/region thay vì event-level identity nếu không còn nhu cầu điều tra cá thể.

## 11. Backup, replica và disaster recovery: dữ liệu được xóa ở đâu?

Xóa một row trong Token Store **không đồng nghĩa mọi bản sao đã biến mất**:

~~~text
Online AS primary     -> cleanup row
Read replica          -> chờ replication
Cache Redis           -> có thể giữ bản sao tới TTL
Snapshot mỗi ngày     -> chứa row ở thời điểm tạo
Object storage backup -> có lifecycle riêng
Disaster recovery     -> có thể restore snapshot cũ
Audit export          -> có record sự kiện riêng
~~~

### 11.1. Xóa ở primary trước hay backup trước?

Một hệ thống thông thường có thể xóa/hủy quyền truy cập tại **online primary** trước, lan theo replication, còn backup xử lý bằng retention lifecycle đã phê duyệt. Tuy nhiên, phải tính đến **khả năng bản ghi cũ quay trở lại sau restore**.

Nếu backup tạo trước khi token bị revoke và restore thay thế Token Store mà không replay revocation journal, token cũ có thể xuất hiện lại như `active:true`.

Phương án bảo vệ:

1. Lưu **monotonic revocation state hoặc journal** an toàn, bền vững theo runbook.
2. Khi restore, **reconcile** mọi revoked/expired state trước khi phục vụ introspection.
3. Không đưa AS replica vừa restore vào load balancer nếu chưa xác minh state.
4. Test token đã revoked trong cả môi trường một region và multi-region.
5. Gắn backup retention với khả năng restore và TTL của token; không giữ snapshot vô thời hạn nếu không có mục đích.

### 11.2. Đừng trộn backup retention với legal hold

**Backup vì DR** phục vụ khả năng phục hồi; **legal hold** hoặc nghĩa vụ lưu trữ có thể phục vụ mục đích khác. Phải quản lý khác nhau:

- Backup phải có ngày hết hạn, mã hóa, quyền restore và kiểm tra khôi phục.
- Legal hold nếu có phải được cấp thẩm quyền, **phạm vi hẹp**, lý do và ngày review; không tự động ngăn mọi dữ liệu hết hạn được xóa.
- Không “giữ cả Token Store mãi mãi” vì lo một incident nào đó trong tương lai.
- Khi hết legal hold và không còn căn cứ giữ, dữ liệu cần quay lại vòng đời xóa bình thường.

### 11.3. Crypto-erasure và khóa mã hóa

Trong một số kiến trúc, **hủy khóa giải mã** có thể khiến bản mã lưu trong snapshot không còn đọc được (*crypto-erasure*). Đây là khả năng thiết kế, không tự chứng minh dữ liệu đã bị xóa:

- Có còn bản sao khóa trong KMS, backup, host memory hoặc recovery vault không?
- Một khóa chung có đang mã hóa dữ liệu của **nhiều chủ thể khác nhau** không?
- Có plaintext copy trong logs/search indexes/exports không?
- Quy định áp dụng có chấp nhận phương pháp đó trong bối cảnh cụ thể không?

**Không hứa xóa cá nhân bằng cách hủy khóa toàn Token Store** khi khóa đó vẫn cần cho các token hợp lệ khác.

### 11.4. TTL snapshot không phải TTL dữ liệu bên trong

Một snapshot 30 ngày có thể chứa token hết hạn sau 10 phút. Snapshot không làm token **còn hiệu lực** tới 30 ngày; nhưng nó vẫn chứa metadata về chủ thể trong 30 ngày, trừ khi xử lý theo biện pháp phù hợp.

Vì vậy phải đo **thời gian hiện diện của dữ liệu** ở backup, không đánh đồng với khả năng dùng token làm credential.

## 12. Quyền riêng tư, yêu cầu xóa dữ liệu và nghĩa vụ lưu giữ

Trong nhiều quy định về bảo vệ dữ liệu, các nguyên tắc thường có **mục đích rõ ràng, tối thiểu hóa dữ liệu và giới hạn thời gian lưu**. Ví dụ, GDPR của EU tại **Điều 5(1)(c) và 5(1)(e)** quy định nguyên tắc data minimization và storage limitation khi GDPR có phạm vi áp dụng.

**Không có một số ngày lưu metadata OAuth bắt buộc chung cho mọi quốc gia và mọi doanh nghiệp.** Cần xác định quy định có hiệu lực cho lĩnh vực, khu vực, cơ sở xử lý dữ liệu, nghĩa vụ hợp đồng và nhu cầu an ninh cụ thể; việc đưa ví dụ GDPR **không có nghĩa hệ thống nào cũng chịu GDPR**.

### 12.1. Metadata nào có thể là dữ liệu cá nhân?

Tùy bối cảnh:

- `sub`/user ID liên kết tới người dùng.
- IP address, device identifier hoặc session/correlation ID.
- `client_id` khi nó tiết lộ quan hệ một người với ứng dụng.
- Scopes, audience và thời gian truy cập suy ra hành vi.
- Token ID/HMAC fingerprint nếu có thể ghép với người dùng qua lookup table.
- Event revoke, lý do compromise hoặc security incident history.

Pseudonymization có thể **giảm rủi ro lộ trực tiếp** nhưng không mặc định miễn mọi nghĩa vụ privacy khi có thể tái định danh.

### 12.2. Yêu cầu xóa hoặc hạn chế xử lý

Một request “xóa dữ liệu liên quan tài khoản” có thể ảnh hưởng:

1. **AS online user/grant state** — có cần revoke tokens trước không?
2. **RS caches** — có dữ liệu cá nhân liên quan `sub` không, còn TTL bao lâu?
3. **Audit/history** — dữ liệu nào cần giữ có căn cứ hợp lệ, cái nào có thể xóa/giả danh?
4. **Backups/archives** — có thể xóa trực tiếp hay phải bảo vệ đến lifecycle expiry?
5. **Analytics/logs** — có token metadata hoặc user identifiers được sao chép không?
6. **Downstream systems** — các RS khác có bản sao được AS phân phối không?

**Không phải yêu cầu xóa nào cũng có nghĩa “xóa ngay mọi security audit”**, cũng không có nghĩa “audit luôn được giữ mãi”. Xác định căn cứ và nghĩa vụ theo quy định áp dụng, hạn chế trường dữ liệu retained và ghi lại quyết định được phê duyệt.

### 12.3. Đừng tạo tài khoản không còn tồn tại nhưng token vẫn active

Khi xóa/disable principal hoặc grant, cần bảo đảm RS **không tiếp tục chấp nhận token đại diện chủ thể đã bị vô hiệu** theo policy.

Một trình tự an toàn:

~~~text
receive_authorized_deletion_or_deactivation_request()
verify_caller_and_scope_of_requested_action()
revoke_or_disable_affected_grants_and_tokens()
verify_introspection_and_cache_invalidation_policy()
apply_data_deletion_or_pseudonymization_plan_by_dataset()
retain_only_audit_fields_with_valid_purpose_and_retention()
record_completion_without_copying_sensitive_payload()
~~~

Đây là **pseudocode nghiệp vụ**, không thay tư vấn pháp lý hoặc contract AS. Cần xác định token nào bị ảnh hưởng bởi deactivation và thời gian propagation; không giả định xóa user DB row tự động revoke mọi access token ngay.

### 12.4. User-facing transparency

Với dịch vụ có nghĩa vụ giải thích việc xử lý dữ liệu, tài liệu nên phân biệt:

- Metadata phục vụ xác thực/ủy quyền.
- Security logs và audit.
- Thời hạn lưu và tiêu chí kết thúc.
- Nhà cung cấp/xử lý phụ trợ nhận telemetry nếu có.
- Phạm vi xóa và những exception hợp lệ.

Không công bố số retention tùy tiện khi hệ thống backup/exports thực tế có lịch khác. Chính sách phải **khớp triển khai kỹ thuật và kiểm chứng được**.

## 13. Liên vùng và ranh giới dữ liệu khi introspection

Opaque token có lợi ích: RS không cần tự đọc payload token để lấy thông tin. Nhưng **mỗi lần introspection lại gửi token tới AS** và có thể tạo metadata mới ở cả hai đầu.

### 13.1. Cấp đúng lượng dữ liệu cho đúng vùng

Ví dụ:

~~~text
Region A:
  AS lưu global user ID, grant, device-risk metadata.

Region B:
  Orders RS chỉ cần pseudonymous subject,
  orders.read scope và aud=Orders để kiểm tra ACL.
~~~

Một policy hợp lý có thể trả **service-specific subject ID** thay vì global ID và **không gửi device risk score** sang Orders nếu RS không cần. Tuy nhiên:

- AS phải giữ mapping đáng tin và quản lý lifecycle của mapping.
- RS cần lookup/ACL có khả năng hoạt động khi chỉ biết pseudonymous ID.
- Khi user/deletion request đến, mapping phải hỗ trợ tìm các bản sao liên quan mà không phải export toàn bộ profile.
- Đường truyền cross-region, vendor logs và snapshots phải được xem xét theo các nghĩa vụ riêng tư có hiệu lực.

### 13.2. Audience là ranh giới cả quyền lẫn privacy

Nếu token được cấp cho Orders, Payments RS không nên nhận toàn bộ metadata của token chỉ vì biết chuỗi Bearer. Cần:

1. Xác thực RS caller tại introspection endpoint.
2. Phân quyền caller theo issuer/tenant/resource.
3. Trả metadata cần thiết cho endpoint đúng audience.
4. Giới hạn scope, subject và các fields bổ sung.
5. Không tái sử dụng **introspection cache của Orders** cho Payments.

**Không cho một RS học danh sách toàn bộ những API người dùng được phép sử dụng** nếu nó chỉ cần biết quyền của chính mình.

### 13.3. Cross-border transfers và data residency

Một AS tập trung và nhiều RS ở các region khác nhau có thể dẫn tới metadata/subject IDs được truyền qua biên giới. Cần inventory:

- Region nào lưu online Token Store, RS caches, SIEM/traces, backups.
- Metadata nào được trả qua introspection tới RS nước khác.
- Nhà cung cấp log/APM hoặc hỗ trợ từ xa có quyền đọc.
- Cơ chế pháp lý/hợp đồng thích hợp **nếu** quy định về chuyển dữ liệu xuyên biên giới áp dụng.

Không kết luận rằng *opaque token không mang claims* nghĩa là **không có truyền dữ liệu cá nhân**: response introspection có thể chứa `sub`, scope và metadata khác.

## 14. Kỹ thuật giảm nhận diện: service-specific subject và data separation

Một AS có thể lưu global principal ID nội bộ nhưng trả một định danh khác theo audience/RS:

~~~text
Global principal: user-42
Orders identifier: orders-pseud-73f
Payments identifier: payments-pseud-18c

Orders RS sees: orders-pseud-73f
Payments RS sees: payments-pseud-18c
~~~

Điều này **giảm khả năng các RS ghép dữ liệu bằng cùng subject identifier**. Nhưng nếu cả hai hệ thống có IP/device logs trùng nhau, hoặc một bên truy cập bảng mapping, vẫn có khả năng correlation.

### 14.1. Tạo identifier theo hợp đồng

Một lựa chọn kỹ thuật:

~~~text
service_subject_id = encode(
    HMAC_SHA256(
        secret_for_pairwise_identifiers,
        "pairwise-sub-v1" || issuer || sector_or_rs_id || global_user_id
    )
)
~~~

Đây là **mẫu minh họa**. Thực tế cần chuẩn hóa domain separation, encoding có length prefix hoặc delimiter không nhập nhằng, key security/rotation và tuân hợp đồng nhận diện. Không coi đây là cách bắt buộc của RFC 7662; một hệ thống có thể dùng mapping random IDs được bảo vệ thay thế.

### 14.2. Xóa một định danh có thể cần xóa mapping

Giả sử Orders RS chỉ lưu `orders-pseud-73f`. Khi có yêu cầu xóa thông tin của user-42, AS vẫn cần xác định được mapping giữa user-42 và Orders pseudonym **trong giai đoạn xử lý được phép**.

Nếu AS xóa mapping quá sớm, việc tìm các RS caches/audit liên quan có thể khó hơn. Nếu giữ mapping vô hạn “phòng khi cần”, lại tăng rủi ro privacy.

Thiết kế cần một **vòng đời riêng cho mapping**, phục vụ data-subject workflow và xóa đúng lúc sau khi yêu cầu hoàn tất và các nghĩa vụ còn lại đã được giải quyết.

### 14.3. HMAC fingerprint không phải chứng nhận không nhận dạng

Một fingerprint được tạo bằng HMAC từ token có thể là **pseudonymous tracking handle**. Nếu security audit service giữ khóa và có thể tra token↔user, fingerprint vẫn mang khả năng liên kết. Vì vậy áp dụng:

- Purpose limitation cho fingerprint.
- Access controls tách khỏi log readers.
- TTL/retention và key rotation.
- Không dùng fingerprint làm token để truy cập tài nguyên.
- Không gửi fingerprints sang vendor analytics nếu không thực sự cần.

## 15. Data lifecycle và khả năng kiểm toán: làm sao chứng minh đã xóa?

Một “DELETE FROM tokens WHERE expires_at < now” chạy một lần chưa đủ để khẳng định hệ thống đáp ứng retention:

- Query có bỏ sót partition/table nào không?
- Có legal hold được phê duyệt riêng không?
- Job có bị retry/fail giữa chừng không?
- Có record chứa token còn active nhưng `expires_at` sai kiểu hoặc null không?
- Replica/backup/search index đã nhận thay đổi chưa?
- Restore snapshot có tái nhập bản ghi cũ không?

### 15.1. State machine cho cleanup job

~~~mermaid
flowchart TD
    S[Scheduled cleanup] --> E[Identify retention-eligible records]
    E --> V{Check token/grant/tombstone policy}
    V -->|Not eligible| KEEP[Keep until next evaluation]
    V -->|Eligible| Q[Quarantine / soft delete if required]
    Q --> DEL[Delete / compact online state]
    DEL --> REP[Verify replica and cache state]
    REP --> AUD[Record aggregate audit of cleanup]
    AUD --> DR[Restore guard / backup lifecycle verification]
    DR --> DONE[Complete with measured evidence]
~~~

**Soft delete** không tự giải quyết privacy nếu record vẫn truy cập bình thường. Nếu dùng soft delete cho an toàn vận hành, phải có hạn xóa vật lý hoặc giảm dữ liệu và quyền đọc; không để soft-delete rows thành storage vô hạn.

### 15.2. Pseudocode cleanup có kiểm soát

~~~text
function retention_cleanup(now):
    policy = approved_retention_policy_version()

    for batch in token_store.find_candidates(
            expired_before=now, batch_size=bounded_batch_size):

        for record in batch:
            if record.in_legal_hold_or_authorized_security_retention:
                continue_with_restricted_access_and_review_date()
            if record.grant_still_requires_state:
                preserve_minimum_grant_metadata()
            if replicas_or_restore_can_resurrect_active_state(record):
                retain_minimal_version_or_tombstone_guard()
            else:
                delete_online_token_record_and_unneeded_fields(record)

        commit_batch_idempotently()
        emit_aggregate_cleanup_metrics_without_raw_token()

    verify_replication_and_snapshot_policies()
~~~

**Đây là pseudocode**. Không có một API tiêu chuẩn cho AS cleanup; triển khai thực tế phải dùng transaction, pagination/cursor, rate limiting, lease/concurrency và permissions phù hợp, tránh làm Token Store quá tải hoặc xóa nhầm dữ liệu không đủ điều kiện.

### 15.3. Audit của tác vụ xóa không được sao chép dữ liệu vừa xóa

Một event an toàn:

~~~json
{
  "event": "token_metadata_retention_cleanup",
  "policy_version": "privacy-retention-v3",
  "dataset": "access_token_online_state",
  "deleted_count": 1834,
  "retained_tombstone_count": 19,
  "duration_ms": 420,
  "job_run_id": "cleanup-2026-12-05-01",
  "result": "success"
}
~~~

Không cần log mỗi raw token, email hoặc user ID để chứng minh đã chạy cleanup. Nếu cần chứng minh xóa một bản ghi cá thể, có thể lưu **audit reference có kiểm soát** ở kho riêng với retention tối thiểu, không đưa vào broad telemetry.

### 15.4. Kiểm chứng tính bất biến của quyết định revoke

Test restore:

~~~text
1. Issue opaque token T1, exp ở tương lai.
2. Tạo snapshot Token Store khi T1 active.
3. Revoke T1, xác nhận introspection active=false.
4. Chạy cleanup theo policy, giữ guard/journal cần thiết.
5. Restore snapshot cũ vào môi trường cách ly.
6. Reconcile revocation journal trước khi phục vụ request.
7. Introspect T1 -> active=false.
8. Không được đưa T1 vào đường phục vụ như active.
~~~

Nếu bước 7 trả `active:true`, retention/backup policy **chưa đúng về bảo mật**, dù bản xóa online đã chạy thành công.

## 16. Thiết kế lưu trữ metadata ở AS: tách online state khỏi audit

Một schema quan hệ minh họa:

~~~sql
-- Chỉ là lược đồ giáo dục; KHÔNG phải schema OAuth chuẩn.
CREATE TABLE access_token_state (
    token_id          VARCHAR(64) PRIMARY KEY,
    issuer_id         VARCHAR(128) NOT NULL,
    token_lookup_key  VARBINARY(32) NOT NULL UNIQUE,
    subject_ref       VARCHAR(128),
    client_id         VARCHAR(128) NOT NULL,
    grant_id          VARCHAR(128),
    scopes_json       TEXT NOT NULL,
    audiences_json    TEXT NOT NULL,
    issued_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at        TIMESTAMP WITH TIME ZONE,
    state_version     BIGINT NOT NULL
);

CREATE TABLE token_revocation_guard (
    token_id          VARCHAR(64) PRIMARY KEY,
    issuer_id         VARCHAR(128) NOT NULL,
    state_version     BIGINT NOT NULL,
    expired_horizon   TIMESTAMP WITH TIME ZONE NOT NULL,
    cleanup_eligible_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE security_audit_event (
    audit_event_id    VARCHAR(64) PRIMARY KEY,
    event_type        VARCHAR(64) NOT NULL,
    occurred_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_ref         VARCHAR(128),
    resource_ref      VARCHAR(128),
    reason_code       VARCHAR(64),
    retention_until   TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

Đây là **schema khái niệm**, không phải DDL portable chạy nguyên dạng trên mọi hệ quản trị. Ví dụ `VARBINARY` có cú pháp khác nhau theo PostgreSQL/MySQL/SQL Server, JSON columns/indexes, encryption và constraints cần chỉnh theo công nghệ. Hệ thống thực tế cần chỉ mục/partition, foreign keys và chiến lược giao dịch bảo đảm state.

**Chủ ý tách ba mục đích:**

- `access_token_state`: phục vụ introspection và quyền đang còn hiệu lực.
- `token_revocation_guard`: ngăn rollback/replay trạng thái cũ với **ít dữ liệu hơn**, retention riêng.
- `security_audit_event`: lưu event và thời hạn theo mục đích điều tra, không chứa raw token.

### 16.1. Không cần sao chép email/IP vào mọi row

Token Store thường chỉ cần `subject_ref` ổn định trong phạm vi được phép. Email, profile, địa chỉ liên lạc có thể được quản lý ở user/profile service với quyền và retention riêng.

Khi RS cần email cho một chức năng cụ thể, không nên thêm email vào **mọi introspection response** cho mọi API chỉ vì một endpoint cần hiển thị nó. Cân nhắc userinfo/profile endpoint được phân quyền hoặc token claims tối thiểu theo đúng contract.

### 16.2. Tách version và retention policy

Một tổ chức có thể lưu `retention_until` **được tính khi tạo event**, nhưng khi policy thay đổi phải xem:

- Có được áp policy mới cho record cũ không?
- Có legal hold/contract/incident preservation khác không?
- Có **policy_version** để giải thích quyết định hiện tại không?
- Có kiểm thử khi rút ngắn retention để tránh xóa nhầm?

Không lấy `retention_until` do client gửi làm nguồn quyết định xóa AS metadata. Chính sách này thuộc **server governance**, không phải claim do OAuth client tự ý chọn.

### 16.3. SQL cleanup an toàn hơn qua bước ứng dụng

Ví dụ một query **chỉ chọn ứng viên**:

~~~sql
-- PostgreSQL-style example. Chưa được phép xóa ngay khi chỉ đạt điều kiện này.
SELECT token_id, issuer_id, expires_at, state_version
FROM access_token_state
WHERE expires_at < CURRENT_TIMESTAMP
ORDER BY expires_at
LIMIT 500;
~~~

Đây mới là các record **ứng viên hết hạn**, chưa xét replication guard, grant relation, legal hold hay DR horizon. Một lệnh `DELETE` thẳng theo query có thể hợp lệ **chỉ khi** kiến trúc đã bảo đảm các điều kiện còn lại.

### 16.4. Ưu tiên partition TTL theo thực tế workload

Với hàng triệu token/ngày, xóa từng row có thể gây locking, transaction log lớn hoặc làm chậm introspection. Có thể cân nhắc:

- Partition theo expiry windows.
- Batched cleanup có cursor và rate limits.
- Token record compaction sau khi hết hạn.
- Primary/replica health gates.
- Lịch backup/restore tương thích cleanup.

**Không chọn partition drop chỉ vì nhanh** nếu nó chứa lẫn state còn hoạt động, tombstones còn cần hoặc audit thuộc retention khác. Phân vùng phải khớp đời sống của dữ liệu.

## 17. Spring Security Resource Server: giữ metadata tối thiểu

Spring Boot có thể cấu hình OAuth 2.0 Resource Server dùng opaque introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Đây là cấu hình cơ bản, giả định AS hỗ trợ client authentication tương ứng. Credential introspection là secret của **RS → AS**, phải được lưu qua secret manager/runtime configuration, không đưa vào repository hoặc log.

### 17.1. Kiểm tra quyền khác lưu metadata

Ví dụ:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

Ví dụ cần imports/dependencies đúng phiên bản Spring Security. Việc framework dùng introspection và chuyển scope thành authorities **không đòi hỏi ứng dụng lưu nguyên introspection response vào database hoặc logs**.

**Đừng nhầm:** Principal tồn tại **trong bộ nhớ request** để kiểm tra authorization là một việc, còn việc persist principal vào log, cache, audit hoặc analytics là quyết định retention riêng. Nếu framework có cache introspection do ứng dụng thêm vào, phải kiểm soát TTL và metadata.

### 17.2. Chỉ đưa trường cần thiết vào authorization context

Mã giả cho một **wrapper introspector**:

~~~text
function privacy_aware_introspector(raw_access_token):
    response = trusted_delegate_introspector.introspect(raw_access_token)
    require response.active is Boolean true
    require trusted_issuer_and_expected_audience_contract(response)
    require authorized_scopes_and_token_time_policy(response)
    require sender_constraint_if_required(response)

    principal = {
        subject_ref_for_this_rs: select_authorized_subject(response),
        authorities: map_only_allowed_scopes(response),
        expiry: verified_token_expiry_or_contract(response),
        issuer: trusted_issuer_identifier(response)
    }

    # Không giữ IP/device score, email, raw token, all_grant_scopes
    # nếu endpoint không cần chúng để quyết định quyền.
    return principal
~~~

Đây là **pseudocode**, không phải API Java compilable. Nếu AS chỉ trả metadata theo hợp đồng caller-bound introspection, RS vẫn phải chứng minh issuer/audience đúng. **Không tự bỏ field bắt buộc về bảo mật** dưới danh nghĩa privacy minimization.

### 17.3. Cache chính kết quả xác minh đã tối thiểu hóa

~~~text
validated = privacy_aware_introspector(token)
ttl = bound_ttl_by_policy_and_exp(validated)
key = HMAC_SHA256(local_secret, issuer + rs_caller + aud + token)

cache.put(
    key,
    validated_minimal_principal,
    hard_ttl=ttl
)
~~~

Đây cũng là pseudocode: toán tử nối chuỗi cần encoding không nhập nhằng, context binding đáng tin, replay/lookup key protection và hard-expiry enforcement.

Ưu tiên cache **principal/authorities cần thiết**, không cache toàn bộ body introspection nếu có email/device/IP không dùng. Nếu metadata sender-binding `cnf` là bắt buộc, nó **phải được giữ đủ** để validator ràng buộc DPoP/mTLS đúng token.

### 17.4. Ví dụ structured audit tối thiểu

~~~java
logger.info(
    "authz outcome={} route={} reason={} requestId={}",
    authorizationOutcome, trustedRouteTemplate,
    approvedReasonCode, safeRequestId
);
~~~

Không log `Authentication.getCredentials()`, raw `Authorization` header, nguyên object `OAuth2AuthenticatedPrincipal` hoặc toàn bộ attributes map.

**Audit an ninh cần định danh verified caller** có thể ghi vào một pipeline riêng, nhưng phải giới hạn ai được xem và mục đích/thời hạn. Không đẩy mọi principal attribute vào APM trên mọi request.

## 18. Đánh đổi: retention dài giúp điều tra, nhưng làm tăng phạm vi sự cố

Không nên đánh giá retention chỉ theo dung lượng storage.

### 18.1. Giá trị của lưu dài hơn

- Có khả năng điều tra token leakage được phát hiện muộn.
- Có evidence cho audit/compliance khi quy định áp dụng.
- Có thể phân tích lạm dụng refresh token hoặc replay pattern trong khoảng cho phép.
- Hỗ trợ phát hiện sự cố lặp lại theo client/service.

### 18.2. Chi phí và rủi ro của lưu dài hơn

- Nhiều lịch sử sử dụng API và principal IDs bị lộ nếu SIEM/backup bị xâm nhập.
- Dữ liệu từ nhiều ứng dụng có thể được ghép thành hồ sơ hành vi.
- Nhiều bản sao dẫn tới khó thực hiện privacy request và retention cleanup.
- Tăng yêu cầu IAM, encryption, incident response, data residency và vendor governance.
- Nguy cơ logs chứa raw credential sống sót lâu dù credential đã expire.

### 18.3. Thay đổi đơn vị lưu trữ

Thay vì giữ 1 triệu event-level introspection records với `sub` và scope chi tiết trong 180 ngày, có thể:

1. Giữ **event-level audit cần thiết** trong khoảng ngắn được duyệt.
2. Sau đó lưu **aggregate metrics** theo ngày/service/result.
3. Xóa hoặc pseudonymize subject mapping theo policy.
4. Không đưa token value vào cả hai loại dữ liệu.

Việc tổng hợp chỉ được coi là giảm khả năng định danh nếu đầu ra thật sự khó quy về cá nhân; nhóm quá nhỏ hoặc thuộc tính hiếm có thể vẫn nhận diện được.

### 18.4. Không tối ưu privacy bằng cách bỏ kiểm soát an ninh

Anti-pattern:

~~~text
"Để không lưu metadata người dùng, AS không cần lưu
revoked token state; sau khi người dùng bấm logout,
RS tự chấp nhận token đến exp."
~~~

Đây không phải kết quả privacy tốt nếu threat model yêu cầu thu hồi trước hạn. Hướng đúng là **giữ metadata tối thiểu nhưng đủ để revoke an toàn**, và chỉ xóa khi các điều kiện an ninh/consistency được thỏa.

## 19. Case study: Orders API và Payments API dùng chung Authorization Server

### 19.1. Bối cảnh

Hệ thống:

- AS `https://auth.example.com` phát opaque access token.
- Orders RS với audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- Payments RS với audience `https://api.example.com/payments`, scope `payments.charge`.
- Client `shop-web` dùng Authorization Code + PKCE.
- Token Store online, Redis cache introspection, Security Audit service và log collector/SIEM.
- Có hai region, Token Store primary ở Region A và replica ở Region B.

Các thời hạn tiếp theo chỉ là **ví dụ để phân tích**:

~~~text
Access token lifetime      = 15 phút
Orders positive cache TTL  = tối đa 15 giây
Payments positive cache    = tắt cho giao dịch nhạy cảm
Audit event-level retention= 30 ngày
Backup retention           = 14 ngày
~~~

Không phải chuẩn OAuth hoặc mức phù hợp mọi công ty.

### A. Metadata tại AS có global ID, nhưng Orders chỉ cần pseudonym

AS record:

~~~json
{
  "subject_ref": "user-42",
  "client_id": "shop-web",
  "scope": ["orders.read", "payments.charge"],
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/payments"
  ],
  "expires_at": 1893456000
}
~~~

Orders chỉ cần `orders-sub-7`, `orders.read`, `aud=Orders` và `exp` cho việc xác minh/ACL. AS có thể dùng caller-bound introspection policy để trả metadata ít hơn, không tiết lộ scope Payments hoặc global subject ID.

**Lợi ích:** ngay cả khi Orders RS cache/log bị lộ, dữ liệu liên quan tài khoản và quyền ở Payments không bị tự động phơi bày. **Điều kiện:** Orders vẫn phải kiểm tra quyền bản ghi bằng pseudonymous subject.

### B. RS cache giữ quá hạn token

Orders cache `active:true` trong 60 giây, nhưng token chỉ còn 8 giây đến `exp`.

**Sai:** entry sống 60 giây khiến RS có thể chấp nhận token quá hạn.

**Đúng:** hard TTL tối đa `exp-now-margin`, ví dụ 6 giây với margin 2 giây, đồng thời bảo vệ cached metadata khỏi logging/export.

### C. Revoke trước hạn và tombstone bị xóa quá sớm

Token T1 active, AS-A revoke và tăng version. Cleanup xóa ngay mọi dấu revoked; AS-B còn active version cũ, replication/restore đưa state cũ vào AS.

**Hậu quả:** token có thể “hồi sinh” hoặc AS replica trả active stale.

**Giải pháp:** version/tombstone đủ retention, replication barrier và restore guard, nhưng lưu ít field và xóa sau khi token không còn khả năng được chấp nhận.

### D. APM vô tình giữ toàn bộ introspection response

Application RS không lưu `sub` vào DB, nhưng tracing ghi:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"]
}
~~~

Nhà cung cấp APM giữ sự kiện 90 ngày, trong khi retention Token Store chỉ 20 phút. **Retention toàn bộ hệ thống không phải 20 phút.**

**Sửa:** bỏ body response khỏi traces; log result category/latency, kiểm soát vendor exports và retention hiện hữu.

### E. Yêu cầu xóa tài khoản

User yêu cầu xóa tài khoản theo chính sách dịch vụ. AS cần revoke token/grants, xác định retention audit hợp lệ, xóa mapping profile/RS caches sau các điều kiện liên quan và bảo vệ backup lifecycle.

**Không** xóa email trong user DB rồi tuyên bố hoàn tất nếu SIEM giữ user ID có thể liên kết hoặc bản backup có profile cũ mà chưa được xử lý theo policy.

### F. Restore snapshot chứa T1 active

Sau sự cố database, AS restore snapshot trước lúc token T1 bị revoke. Nếu không replay revocation journal, T1 xuất hiện active trong Token Store.

**Sửa:** restore isolation, apply revoked versions, kiểm tra expiration, sau đó mới cho phép introspection phục vụ production. Privacy retention và authentication consistency **phải được kiểm thử đồng thời**.

### G. Retention audit tăng để điều tra sự cố

Đội bảo mật muốn giữ logs 365 ngày để điều tra mọi sự cố muộn. Nhưng logs chứa IP, subject ID, route chi tiết, token fingerprint, thậm chí email.

**Đánh đổi:** giữ lâu hơn có thể hỗ trợ một số điều tra, nhưng tăng rủi ro liên kết hành vi và lộ dữ liệu. Nên thử **event-level retention ngắn hơn, aggregate dài hơn, chỉ một số event high-risk được giữ theo căn cứ riêng** thay vì tăng tất cả logs.

### H. Security audit cần chứng minh một lần revoke

Để chứng minh AS đã xử lý revoke, audit có thể lưu:

~~~json
{
  "event": "token.revoked",
  "token_id": "tok-7f2",
  "issuer": "commerce-as",
  "occurred_at": "2026-12-05T03:00:00Z",
  "reason_code": "USER_WITHDRAWN_CONSENT"
}
~~~

Không cần lưu raw token, toàn bộ scope, email, client IP và profile trong event này. Token ID vẫn là correlator cần access control, không phải public identifier.

### 19.2. Bài học của case study

**Retention tốt** không nhất thiết ngắn nhất cho mọi bản ghi; nó **đúng mục đích, giới hạn dữ liệu, thời hạn có căn cứ, có thể kiểm chứng cleanup và không phá revocation/DR**.

## 20. Observability: đo tuổi dữ liệu mà không tạo thêm dữ liệu nhạy cảm

Một chính sách được phê duyệt nhưng không có monitoring có thể trở thành chính sách “chỉ nằm trên giấy”. Nên đo cả **khả năng dọn đúng hạn** và **mức độ còn an toàn của hệ thống xác minh**.

### 20.1. Metrics đề xuất

| Metric minh họa | Diễn giải | Cảnh báo khi |
| --- | --- | --- |
| `token_metadata_online_rows` | Số record online theo trạng thái/issuer | Tăng bất thường không phù hợp QPS issuance |
| `token_metadata_oldest_expired_age_seconds` | Tuổi lớn nhất của record hết hạn chưa cleanup | Quá retention policy/safety window |
| `token_metadata_cleanup_lag_seconds` | Thời gian sau khi eligible đến lúc xóa | Batch/job bị trễ hoặc lỗi |
| `token_metadata_cleanup_deleted_count` | Số rows đã xóa theo dataset và job | Không đổi lâu dù có candidates |
| `revocation_guard_retained_count` | Tombstones còn giữ để chặn hồi sinh | Tăng bất thường hoặc xóa trước horizon |
| `revocation_restore_violation_count` | Token đã revoked nhưng test restore có thể active | **Bất kỳ giá trị dương nào** cần điều tra |
| `introspection_response_fields_by_rs` | Bộ field AS trả theo RS profile | Trả thêm field nhạy cảm ngoài allowlist |
| `introspection_positive_cache_age_seconds` | Tuổi của cache decision tại RS | Quá TTL/`exp` |
| `introspection_cache_invalidation_lag_seconds` | Thời gian từ revoke đến RS evict | Không đạt SLO propagation |
| `audit_retention_overdue_rows` | Audit events quá `retention_until` chưa xử lý | Khác 0 vượt grace policy |
| `backup_snapshot_over_retention_count` | Snapshots giữ quá hạn | Có orphan backup/export |
| `privacy_erasure_backlog` | Yêu cầu xóa chưa hoàn tất | Tăng/trễ SLA đã phê duyệt |
| `telemetry_sensitive_field_detected_count` | Canary/secret scanner phát hiện credential/metadata ngoài schema | Bất kỳ rò token nào |

Các tên trên là **gợi ý metrics ứng dụng**, không phải yêu cầu RFC. Không đưa raw token, user email, `sub` hoặc fingerprint thành label Prometheus. Với issuer/client/region labels cũng cần giới hạn cardinality và privacy.

### 20.2. Cleanup lag khác “token đã expired”

Giả sử:

~~~text
10:00:00  Token phát hành, exp=10:15:00.
10:15:00  AS bắt đầu coi token inactive.
10:30:00  Cleanup job xóa online row.
~~~

Token **không active từ 10:15** nếu AS thực thi expiry đúng. Metadata online được giữ thêm 15 phút đến 10:30; đây là **cleanup lag/retention khoảng bảo vệ** cần lý do, không phải token lifetime kéo dài.

Nếu RS cache `active:true` đến 10:45, đó là **lỗi authorization**, khác với việc AS giữ record đã expired. Cần metric/test riêng cho hai vấn đề.

### 20.3. SLO ví dụ có thể đo

~~~text
Online token metadata cleanup:
  99.9% eligible rows processed within 1 hour.

Revocation:
  99.9% affected RS reject revoked tokens
  for new requests within a measured target.

Audit:
  100% records with elapsed retention and no valid hold
  are scheduled for deletion within defined operations window.

Backups:
  No snapshot older than approved backup lifecycle remains
  outside documented exceptions.
~~~

Đây là **mẫu đặt SLO**, không phải giá trị pháp lý hoặc đặc tả chuẩn. Một SLO kỹ thuật không thay nghĩa vụ xóa theo quy định áp dụng; phải so khớp các mốc cụ thể với data governance.

### 20.4. Đánh giá thay đổi policy

Khi rút ngắn retention 90 ngày xuống 30 ngày, đừng lập tức xóa mọi dữ liệu bằng một migration không review. Nên:

1. Inventory dataset/copies và xác định mục đích không còn cần.
2. Review căn cứ retention và ngoại lệ được phê duyệt.
3. Dry-run số record sẽ bị ảnh hưởng.
4. Đánh giá backup/DR, audit/incident dependencies.
5. Triển khai cleanup theo batches/transaction, có rollback plan **không hồi sinh token đã revoked**.
6. Đo deletion success và kiểm tra bản sao/exports.
7. Cập nhật privacy notice, runbook và monitoring nếu cần.

**Rollback cleanup** khác rollback code: không nên restore dữ liệu cá nhân đã được xóa hợp lệ chỉ vì một bản phát hành phần mềm bị lỗi. Cần phân biệt quyền restore, mục đích và hạn xử lý.

## 21. Ma trận kiểm thử metadata retention và privacy

| Kiểm thử | Đầu vào/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Issue opaque access token | AS cấp token `T1` | Online state tối thiểu đủ xác minh, không log raw token |
| Token đang active | `now < exp`, grant hợp lệ | Introspection active theo policy |
| Token đạt `exp` | `now = exp` | AS không coi active chỉ vì row chưa xóa |
| Token đã expired nhưng row còn | Cleanup job chưa chạy | RS vẫn từ chối token theo expiry |
| Cleanup trước `exp` | Job tính nhầm cutoff | Không xóa active state ngoài chính sách |
| Cleanup ngay sau `exp` | Replica chưa đồng bộ | Không cho stale state hồi sinh token |
| Revoked token còn `exp` tương lai | `revoked_at` đã commit | Introspection mới inactive |
| Revoke duplicate | Event lặp | Không reset revoked_at/version |
| Tombstone hết hạn lưu | Đã qua safety horizon | Có thể cleanup theo policy |
| Tombstone xóa quá sớm | Replica active version cũ | Test phát hiện nguy cơ resurrect |
| Restore snapshot trước revoke | T1 ở snapshot active | Reconcile revocation, T1 vẫn inactive |
| Token Store replica lag | AS-B còn state cũ | Không cam kết consistency sai; có guard/policy |
| Multi-region cache | RS-A/B có TTL khác nhau | Không vượt hard TTL hoặc `exp` |
| Introspection có `exp` | Token gần hết hạn | Cache TTL <= thời gian tới exp |
| Introspection không có `exp` | Hợp đồng RS yêu cầu exp | Không tự cache vô hạn |
| Introspection `active:false` | Token unknown/revoked | Chỉ trả `active:false` theo policy, không lộ sub/email |
| Introspection caller không xác thực | Không có RS credentials | AS không tiết lộ metadata |
| RS caller sai audience | Orders token hỏi từ Payments | Không có quyền/metadata ngoài policy |
| Scope filtering theo RS | Token có Orders và Payments scopes | Orders chỉ thấy field/quyền cần thiết |
| `sub` global không cần thiết | Orders yêu cầu introspect | Service-specific subject ID nếu contract hỗ trợ |
| RS cần binding DPoP | Token có `cnf.jkt` | Binding được giữ để xác minh, không xóa nhầm |
| RS không cần email | AS record có email | Không trả email trong Orders response |
| RS không cần IP | AS có signal IP cho fraud | Không thêm IP vào introspection response |
| Cached metadata chứa sub | RS evicts entry | Không giữ bản sao trong cache debug/stale snapshots ngoài policy |
| Cache key raw token | Cache logs/metrics bật | Không xuất credential thô |
| Cache positive kéo dài khi outage | AS timeout | Không gia hạn beyond TTL |
| AS timeout | Không còn cache hợp lệ | RS fail closed, không coi active=true |
| HMAC lookup secret rotate | Token còn sống | Không mất khả năng lookup ngoài plan |
| HMAC pseudonym rotate | Mapping còn cần cho ACL | Có migration/reauthorization đúng contract |
| Audit event có raw token | Logging vô tình serialize request | Test canary phát hiện, redaction tại source |
| Audit event chỉ có reason | `TOKEN_REVOKED` | Đủ điều tra theo scope, không chứa profile thừa |
| Audit quá retention | Không có valid hold | Cleanup theo policy |
| Audit có valid legal hold | Exception được phê duyệt | Access hạn chế, review và xóa sau hold |
| Backup vượt retention | Snapshot orphan | Phát hiện/loại bỏ theo lifecycle |
| Backup còn token cũ | Snapshot vẫn chứa T1 | Storage được bảo vệ, restore không cấp lại quyền |
| Tracing ghi full response | OTel/APM có `sub`/scope | Filter/drop fields, kiểm tra sink thực tế |
| Log client secret | AS token endpoint debug | Không có credential trong logs |
| User deletion request | Principal/grants active | Revoke/disable đúng phạm vi trước cleanup |
| User deletion và audit cần giữ | Retention được phê duyệt | Giữ tối thiểu trường hợp lệ, không mặc định toàn bộ |
| Cross-region introspection | AS A → RS B | Chỉ dữ liệu cần thiết và đáp ứng policy nơi áp dụng |
| SDK test với token giả | Canary vào query/header/body | Không xuất token vào logs/APM |
| Policy retention được cập nhật | Rút ngắn thời hạn | Dry-run, review, apply và verify copies |
| Query cleanup có race | Token refresh/revoke đồng thời | Transaction/locking/version không xóa sai |
| Job cleanup bị crash giữa batch | Retry lần sau | Idempotent, không xóa nhầm hoặc ghi raw token |
| Nhiều grants cùng subject | Xóa một token | Không xóa nhầm grants còn hợp lệ khác |
| Profile service xóa user | Token Store/grant còn record | Authorization/erasure workflow nhất quán |
| Pseudonym được dùng qua 2 RS | IDs pairwise | Không phát global subject ID ngoài contract |
| Analytics aggregate sau retention | Không còn event-level IDs | Không còn khả năng nhận dạng trái policy |
| Metrics cleanup theo user ID | Label `sub` | Không tạo metric cardinality/privacy leak |

**Ưu tiên kiểm thử:** response introspection không tiết lộ metadata sai audience; cache không vượt `exp`; không hồi sinh token từ replica/backup; xóa audit quá retention; và dữ liệu cá nhân không bị sao chép vô hạn qua logs/analytics.

### 21.1. Test theo mốc thời gian

~~~text
Given T1:
    issued_at=10:00
    expires_at=10:15
    cleanup_eligible_at=10:30

At 10:14:59:
    token may be active if all other policy checks pass

At 10:15:00:
    introspection active=false, regardless of row presence

At 10:20:00:
    expired row can remain temporarily under documented retention
    but must not authorize API access

At 10:30:01:
    cleanup candidate is eligible, subject to
    replica/restore/hold guards
~~~

Không chỉnh system clock của production để chạy test; inject mock Clock/fixed time trong AS logic và sử dụng staging isolation cho integration/restore.

### 21.2. Test không còn metadata trong các nơi không cần

Không chỉ test database chính. Một test hoàn chỉnh có thể:

~~~text
1. Create synthetic user + token in staging.
2. Exercise token issuance/introspection/revocation.
3. Wait for safe test retention/cleanup boundaries.
4. Inspect assigned staging AS store, RS cache, gateway,
   traces, SIEM, analytics exports and test backups.
5. Assert each dataset contains only allowed fields
   and only for its approved retention interval.
6. Restore a test snapshot and confirm revoked token
   cannot become active again.
7. Record anonymized/pass-fail evidence.
~~~

Khi không có quyền đọc một vendor sink, ghi rõ **khoảng trống kiểm chứng**; đừng coi không thấy dữ liệu trên dashboard là bằng chứng storage không chứa.

## 22. Checklist production về retention metadata

### 22.1. Phân loại và mục đích

1. **Inventory:** Có danh sách mọi bản sao token state, introspection response, audit/log/cache/backup?
2. **Data classification:** Raw token được coi là credential; subject/scope/aud/device/IP có privacy classification?
3. **Purpose limitation:** Mỗi dataset/field có mục đích rõ, owner và retention rule?
4. **Data minimization:** AS không lưu metadata chỉ để “phòng trường hợp sẽ cần”?
5. **Opaque/JWT:** Không dựa vào định dạng opaque để coi metadata/logging an toàn?
6. **Pseudonymization:** Có hiểu pseudonymous ID/HMAC fingerprint vẫn có khả năng liên kết?
7. **Pairwise IDs:** Nếu cần, AS giới hạn subject identifiers theo RS và bảo vệ mapping?

### 22.2. Authorization Server, Resource Server và introspection

8. **Token lifecycle:** Online record có `issued_at/expires_at/revoked_at` đúng ngữ nghĩa và timezone?
9. **Grant lifecycle:** Refresh/grant/family retention tách khỏi access token lifetime?
10. **RFC 7662:** RS caller xác thực, chỉ nhận metadata cần thiết, `active:false` không lộ claims thừa?
11. **Issuer/audience:** Dù giảm metadata, RS vẫn có đủ bảo đảm kiểm tra issuer, audience, scope và ACL?
12. **Sender binding:** Nếu token DPoP/mTLS-bound, RS vẫn nhận `cnf` đáng tin để verify?
13. **Caching:** Hard TTL không vượt `exp` và không gia hạn vô hạn khi AS outage?
14. **Cache privacy:** Cache key không chứa raw token có thể log, cache value không giữ full profile thừa?
15. **No cross-caller reuse:** Kết quả introspection không bị chia sẻ sai tenant/RS/audience?
16. **Fail closed:** AS timeout/invalid metadata không bị diễn giải thành token active?

### 22.3. Revocation, cleanup và DR

17. **Revocation:** Token đã revoked không trở lại active vì cleanup, replication hoặc restore?
18. **Tombstones:** Chỉ giữ minimal revoked ID/version đủ safety horizon, không giữ subject profile thừa?
19. **Cleanup job:** Có idempotent batches, transaction/safety guards và metrics?
20. **Policy changes:** Có dry-run khi rút ngắn retention và review legal hold/DR?
21. **Backup lifecycle:** Có lịch snapshots, encryption, restore guard và data-copy inventory?
22. **Data subject workflows:** Yêu cầu xóa/hạn chế xử lý có propagation tới AS, RS, SIEM, vendors và backups theo policy?
23. **Legal review:** Có kiểm tra quy định/căn cứ liên quan chứ không áp số retention ví dụ làm luật?
24. **Restore testing:** Có test snapshot trước revoke để chứng minh T1 vẫn inactive sau restore?

### 22.4. Observability và kiểm chứng

25. **Logs:** Không ghi raw Authorization, introspection body, token/refresh/client secret?
26. **APM:** Header/query/body/exception attributes được lọc; không chỉ ẩn tại UI?
27. **Audit:** Chỉ lưu verified IDs/event/reason cần thiết, quyền truy cập và retention riêng?
28. **Analytics:** Có aggregate khi không còn cần event-level user metadata?
29. **Metrics:** Không dùng user ID, raw token, fingerprint làm labels phổ biến?
30. **Cleanup evidence:** Có báo cáo expired row age, overdue records, job errors, backup policy exceptions?
31. **Canary tests:** Có kiểm tra mọi log sink/cache sau khi phát hành token tổng hợp?
32. **Access governance:** Ai được đọc Token Store, audit, snapshot, exports và mappings?
33. **Incidents:** Có runbook khi metadata bị lộ, bao gồm revoke token, hạn chế log access và điều tra bản sao?
34. **Ownership:** Có người chịu trách nhiệm policy version, retention exceptions, review và xóa đúng hạn?

## 23. Kết luận

**Retention metadata** của opaque access token là việc thiết kế **vòng đời dữ liệu bảo mật** có thể kiểm chứng, không phải chỉ thêm một TTL vào database.

Một thiết kế cân bằng cần:

- AS giữ **metadata tối thiểu đủ xác minh** token, grant và thu hồi; không log raw credential.
- Introspection chỉ trả **những field RS caller cần và được phép biết**, tách subject identity theo dịch vụ nếu phù hợp.
- RS giữ kết quả introspection trong **hard TTL ngắn, không vượt `exp`**, không chia sẻ cache qua issuer/audience sai.
- Tombstone/version và DR guard tồn tại **đủ lâu để ngăn token đã revoked hồi sinh**, nhưng không giữ toàn bộ profile người dùng.
- Logs, audit, analytics, backups và exports có **mục đích, quyền truy cập, retention, cleanup riêng** và được kiểm thử.
- Mọi quyết định lưu/xóa dựa trên **threat model, mục đích và nghĩa vụ áp dụng**, không nhầm token lifetime với data retention và không áp một số ngày mặc định cho mọi hệ thống.

**Nguyên tắc cuối cùng:** chỉ giữ **đúng dữ liệu, đúng đối tượng được phép, đúng mục đích, đúng thời gian**; đồng thời bảo đảm việc giảm dữ liệu **không phá tính đúng của authorization, revocation hoặc restore**.

## Tài liệu chuẩn và tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token issuance, grant, access/refresh token và cách xử lý token response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, rủi ro lộ credential và cách truyền token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): trường `active`, metadata, caller filtering, caching/`exp` và Mục 5 về privacy.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và quan hệ token/grant.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth, refresh-token rotation, sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender binding với chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof và key binding.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims để đối chiếu với opaque token.
- [EU GDPR — Regulation (EU) 2016/679, Article 5](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/): các nguyên tắc data minimization và storage limitation **khi GDPR áp dụng**; không ấn định retention OAuth cụ thể.
- [OWASP Cheat Sheet Series — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): lưu logs an toàn, tránh credentials và log injection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): tích hợp opaque token introspection.
