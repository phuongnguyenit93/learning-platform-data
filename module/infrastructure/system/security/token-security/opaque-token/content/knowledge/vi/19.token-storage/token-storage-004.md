# Key-value token store: lưu trữ và xác minh opaque token an toàn

Trong OAuth 2.0, **Authorization Server (AS)** phát hành access token để client gọi **Resource Server (RS)**. Nếu access token có dạng **opaque**, chuỗi mà client cầm thường chỉ là một bí mật ngẫu nhiên không chứa claims cho RS tự đọc. AS cần một cơ chế quản lý trạng thái để trả lời những câu hỏi như: token này có tồn tại không, còn thời hạn không, được cấp cho client nào, có scope và audience gì, đã bị thu hồi chưa?

Một lựa chọn phổ biến là **key-value token store**: lưu một bản ghi metadata theo **khóa tra cứu được dẫn xuất từ token**. Khi RS gửi token đến **introspection endpoint** theo RFC 7662, AS tính khóa tra cứu tương ứng, lấy bản ghi và kiểm tra các điều kiện hiện hành trước khi trả `active` cùng metadata được phép công bố.

Một token store tốt không chỉ cần thao tác `GET` nhanh. Nó phải **giữ bí mật bearer token, phát hành nguyên tử, giới hạn thời hạn, thu hồi đúng, ngăn refresh token replay, nhất quán khi nhiều AS instance cùng truy cập và có cách xử lý an toàn khi kho dữ liệu gặp sự cố**. Bài học thuộc chương **Token storage** này trình bày mô hình dữ liệu, Redis như ví dụ key-value store, các thuật toán vòng đời token, trade-off nhất quán/khả dụng, bảo mật và bộ kiểm thử triển khai.

## 1. Key-value token store là gì?

**Key-value store** lưu dữ liệu dưới dạng một khóa duy nhất gắn với một giá trị. Trong hệ thống opaque token:

```text
key:
  "at:v3:<HMAC-SHA-256-cua-opaque-access-token>"

value:
  {
    "kind": "access_token",
    "client_id": "orders-portal",
    "sub": "user-123",
    "audiences": ["orders-api"],
    "scopes": ["orders:read"],
    "issued_at": 1796461200,
    "expires_at": 1796461800,
    "status": "ACTIVE",
    "grant_id": "grant-456",
    "issued_epoch": 7
  }
```

Đây là **schema minh họa**, không phải một format bắt buộc của OAuth 2.0. Khóa có thể là HMAC/fingerprint hoặc định danh bí mật được ánh xạ, còn giá trị có thể được lưu dưới dạng JSON, Redis Hash, record nhị phân hoặc document.

Khi AS nhận đúng token, nó:

1. Tính khóa tương ứng bằng thuật toán và key version đã được cấu hình.
2. Tìm bản ghi trong store.
3. Kiểm tra trạng thái, hạn dùng, client/grant và chính sách cần thiết.
4. Chỉ sau đó mới trả metadata cho bên introspection được phép.

**Có bản ghi trong store không đồng nghĩa token hợp lệ.** Một record còn tồn tại có thể mang `status=REVOKED` hoặc có `expires_at` trong quá khứ.

### 1.1. Vì sao key-value phù hợp với opaque token?

Một luồng xác minh opaque token thường truy xuất theo **đúng một khóa**, không cần tìm kiếm toàn văn hay join phức tạp:

```text
opaque_token -> protected_lookup_key -> token_record -> policy -> introspection
```

Các key-value store như Redis hoặc dịch vụ KV/document có truy cập theo khóa chính có thể đáp ứng độ trễ thấp. Tuy vậy, **khả năng truy cập nhanh không thay thế tính bền vững, tính nhất quán và kiểm soát quyền**. Với token có tác động bảo mật lớn, AS phải chọn một hệ lưu trữ có đặc tính phù hợp cho phát hành/thu hồi.

### 1.2. Phân biệt token store và cache introspection

| Thành phần | Vai trò | Ai thường quản lý? | Điểm cần lưu ý |
|---|---|---|---|
| **Token store** | Lưu trạng thái/metadata token được AS phát hành | Authorization Server | Có thể là nguồn dữ liệu chính; cần hỗ trợ lifecycle, revoke, audit, durability |
| **Grant/client store** | Lưu authorization grant, trạng thái client, phiên, security epoch | AS/Identity Platform | Có thể nằm ở DB khác; thay đổi trạng thái có thể làm token mất hiệu lực |
| **Introspection cache tại RS** | Lưu tạm **kết quả AS đã xác minh** để giảm round-trip | Resource Server/Gateway | Có TTL riêng; có thể làm trễ thu hồi |
| **CDN/HTTP cache** | Cache phản hồi HTTP theo policy | Gateway/Proxy | Không được vô tình cache/chia sẻ credential hoặc phản hồi introspection nhạy cảm |

Đặc biệt, **Redis không tự động là “token store” chỉ vì hệ thống có Redis**. Redis có thể là cache trước database bền vững, hoặc là nơi giữ record chính. Cách chọn này ảnh hưởng mạnh đến mất dữ liệu, thu hồi và recovery.

## 2. Mô hình tổng thể với Authorization Server và Resource Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant K as Key-value Token Store
    participant G as Client / Grant State
    participant R as Resource Server
    C->>A: POST /token với grant hợp lệ
    A->>G: Xác minh client, grant, scope, audience
    G-->>A: Điều kiện và quyền cho phép
    A->>A: CSPRNG tạo opaque AT1, tính HMAC lookup key
    A->>K: SET token metadata + TTL có kiểm soát
    K-->>A: Ghi thành công
    A-->>C: access_token=AT1, token_type=Bearer
    C->>R: Authorization: Bearer AT1
    R->>A: POST /introspect, token=AT1
    A->>A: Xác thực và phân quyền caller introspection
    A->>K: GET theo HMAC(AT1)
    K-->>A: Token record
    A->>G: Kiểm tra grant/client state khi policy yêu cầu
    G-->>A: Trạng thái hiện tại
    A-->>R: active=true, aud, scope, exp...
    R->>R: Kiểm tra audience, scope, thời hạn và quyền dữ liệu
    R-->>C: Cho phép hoặc từ chối
```

Token store nằm phía **Authorization Server** và không bắt buộc mở trực tiếp cho Resource Server. Trong mô hình chuẩn, RS gọi **introspection endpoint được xác thực**, để AS kiểm soát ai được xem metadata và cách đánh giá `active`.

### Tại sao không cho mọi Resource Server đọc trực tiếp KV?

Đọc trực tiếp có thể làm API:

- Phụ thuộc vào schema nội bộ và quyền truy cập database nhạy cảm.
- Bỏ sót trạng thái grant, client disabled, security epoch hoặc sender constraint.
- Không thống nhất cách kiểm tra expiration/revocation giữa các dịch vụ.
- Khó giới hạn metadata được lộ cho từng Resource Server.
- Tăng phạm vi ảnh hưởng khi credential truy cập KV bị lộ.

Nếu một kiến trúc cho RS tra cứu trực tiếp, đó phải là **cơ chế xác minh được thiết kế riêng** có hợp đồng, quyền truy cập, đồng bộ trạng thái và kiểm thử chặt chẽ; không tự coi việc đọc được Redis key là đã hoàn thành OAuth token validation.

## 3. Chọn khóa tra cứu: tuyệt đối tránh lưu token thô tùy tiện

Opaque bearer token là **credential**. Nếu database lưu nguyên chuỗi access token ở field hoặc Redis key, người đọc được dữ liệu có thể mang token đó đến API và sử dụng nếu token còn hoạt động.

Một chiến lược là:

```text
opaque_secret = CSPRNG(32 byte)
access_token = Base64URL_no_padding(opaque_secret)
lookup_key = "at:v3:" + hex(
    HMAC_SHA256(server_hmac_key, "access-token:" || access_token)
)
```

Với 32 byte CSPRNG đúng cách, phần secret có **256 bit entropy**. Base64URL **chỉ thay đổi biểu diễn**, không tạo entropy. Tiền tố `at:v3:` dùng để phân loại và quản lý phiên bản khóa tra cứu; tiền tố không phải phần bí mật bổ sung.

### 3.1. Tại sao dùng HMAC?

- AS có thể tra cứu cùng token một cách xác định.
- Store không cần giữ nguyên bearer token ở key hoặc value.
- Bí mật HMAC nằm trong hệ quản lý khóa/secret phía AS, tách khỏi quyền đọc token store.
- Phần `"access-token:"` tạo **domain separation**, tránh dùng cùng một input/khóa một cách nhập nhằng cho access token, refresh token hoặc credential khác.

Với **token ngẫu nhiên entropy cao**, băm mật mã không khóa cũng có thể là lựa chọn trong một số mô hình. HMAC cung cấp thêm lớp phân tách bằng khóa server và cần **chính sách key rotation**. Không dùng logic này để thiết kế lưu **mật khẩu người dùng**: mật khẩu thường có entropy thấp và cần password hashing chuyên dụng.

### 3.2. HMAC key và lookup-key rotation

Khi thay `server_hmac_key`, giá trị HMAC của **token đã phát hành** cũng đổi. Nếu AS chỉ tính HMAC bằng khóa mới, nó có thể không tìm thấy bản ghi token cũ.

Các hướng thiết kế:

1. Gắn **key version** với định dạng token hoặc metadata lookup để biết khóa nào cần dùng, nhưng không tiết lộ HMAC key.
2. Trong thời gian chuyển đổi, cho phép AS tính lookup key bằng **một tập khóa cũ được kiểm soát** đến khi các token tương ứng hết hạn.
3. Chuyển đổi index/record an toàn nếu có thể; sau đó hủy khóa cũ theo kế hoạch.
4. Dùng **domain separation** khác nhau cho access token và refresh token.
5. Kiểm toán việc sử dụng khóa cũ và bảo vệ khóa khỏi log, config plaintext hoặc quyền truy cập chung với KV store.

Không lặp vô hạn qua hàng trăm khóa hay duy trì khóa cũ vĩnh viễn. **Thời hạn hỗ trợ khóa cũ phải gắn với vòng đời credential** và kế hoạch thu hồi.

### 3.3. Token ID công khai và secret ngẫu nhiên

Một thiết kế khác có thể phát hành token dạng:

```text
at_<public-token-id>.<random-secret>
```

AS tra cứu record bằng `public-token-id` và so sánh **fingerprint của phần secret** bằng cơ chế an toàn. Khi đó `public-token-id` chỉ là định danh; **không được tính vào entropy bí mật**, và API không được chấp nhận token chỉ vì tìm thấy ID. Nếu có nhiều thành phần/tenant, cần ngăn truy xuất token ngoài ngữ cảnh và tránh lộ metadata qua ID enumeration.

Trong cả hai cách, **secret phải được tạo từ CSPRNG**. Không ghép timestamp, user ID, bộ đếm rồi hash để giả lập secret không thể đoán.

## 4. Thiết kế value: metadata nào nên được lưu?

Một access-token record thực tế có thể gồm:

| Thuộc tính | Ví dụ | Vai trò |
|---|---|---|
| `kind` | `access_token` | Ngăn nhầm access token với refresh token |
| `client_id` | `orders-portal` | Client được cấp token |
| `subject_id` | `user-123` hoặc service subject | Chủ thể của grant |
| `grant_id` | `grant-456` | Liên kết authorization grant nếu có |
| `audiences` | `["orders-api"]` | Resource Server được phép chấp nhận |
| `scopes` | `["orders:read"]` | Phạm vi quyền gắn với token |
| `issued_at` | Unix seconds | Thời điểm phát hành |
| `expires_at` | Unix seconds | Mốc hết hạn tuyệt đối |
| `status` | `ACTIVE` / `REVOKED` | Trạng thái credential |
| `issued_epoch` | `7` | Phiên bản chính sách client/grant phục vụ vô hiệu hóa tập token |
| `sender_binding` | `cnf.jkt` hoặc certificate thumbprint | Ràng buộc DPoP/mTLS nếu áp dụng |
| `schema_version` | `3` | Đọc/ghi record khi có migration |
| `created_by_grant_type` | `authorization_code` | Phân tích/audit nội bộ khi cần |

**Đây là gợi ý schema**, không phải tập trường bắt buộc của RFC 7662. Trường `scope` trong **introspection response** thường là string space-delimited; ở KV store nội bộ có thể là mảng string. Khi trả response, AS chuyển đổi theo **hợp đồng giao thức** chứ không cho RS nhìn thấy tùy ý cấu trúc nội bộ.

### 4.1. Access token record và refresh token record cần phân biệt

Refresh token thường có mục đích và vòng đời khác:

| Đặc điểm | Access token | Refresh token |
|---|---|---|
| Nơi sử dụng | Resource Server/API | Token endpoint của AS |
| Thời hạn | Thường ngắn hơn | Thường dài hơn, tùy client/policy |
| Metadata đặc thù | Audience, scope, exp, sender binding | Client/grant, family ID, rotation generation, absolute expiry, consumed/revoked |
| Khi bị sao chép | Có thể gọi API đến khi hết hạn/thu hồi | Có thể xin AT mới nếu không có ràng buộc/replay protection |
| Hành động thu hồi | Làm introspection trả inactive theo policy | Chặn refresh; có thể ảnh hưởng cả token family/grant |

Không chấp nhận refresh token ở Resource Server chỉ vì cả hai được lưu trong cùng một KV store. Nên tách **namespace, khóa HMAC và logic validation** cho từng loại.

## 5. Chọn loại KV store: Redis, managed KV hay nguồn dữ liệu chính?

Không có một sản phẩm lưu trữ tối ưu cho mọi hệ thống. Quyết định phụ thuộc vào **SLO độ trễ, tính bền vững, phân tán, cơ chế giao dịch, mức thu hồi và ngân sách vận hành**.

| Lựa chọn | Điểm mạnh | Rủi ro/giới hạn cần đánh giá |
|---|---|---|
| Redis trong bộ nhớ | Độ trễ thấp, TTL native, thao tác nguyên tử theo khóa, script/transaction | Eviction, durability/restart/failover, consistency replica/cluster |
| Managed key-value/document DB | Durability, scale và vận hành được dịch vụ quản lý hỗ trợ | Chi phí request, read consistency, TTL cleanup có thể bất đồng bộ |
| Relational DB với unique index theo fingerprint | Transaction nhiều bảng, audit/grant join dễ quản lý | Tải introspection lớn cần tối ưu/caching, scaling |
| Redis cache trước database bền vững | Độ trễ thấp và có nguồn record chính bền vững | Cache invalidation, read-after-write, race khi revoke |
| Dịch vụ token-state riêng | Tập trung policy, kiểm soát caller và cache | Một dependency mạng, phải thiết kế availability và hạn quyền |

**TTL của một managed KV store không nhất thiết xóa record tức thì tại mốc `exp`.** Dù record chưa bị dọn khỏi storage, AS vẫn phải tự kiểm tra `expires_at` trước khi trả `active:true`.

### 5.1. Khi Redis là source of truth

Nếu Redis là nơi **duy nhất** giữ token/grant state, mất record có thể làm token hợp lệ trở thành không được nhận diện. Đây thường là **fail closed về bảo mật**, nhưng có thể gây sự cố đăng nhập hàng loạt hoặc không thể thu hồi đúng hạn sau failover.

Cần thiết kế:

- Persistence/replication theo yêu cầu recovery.
- `maxmemory-policy` phù hợp; tránh eviction tự động của record token còn sống.
- Theo dõi write acknowledgment và failover consistency.
- Backup/restore có thể dẫn tới **hồi sinh token đã revoke** nếu khôi phục snapshot cũ.
- Quy trình kiểm thử restart, failover và thu hồi trong lúc replication chậm.

Với hệ yêu cầu không được hồi sinh token sau thu hồi, chỉ dùng một bản snapshot Redis cũ làm nguồn duy nhất có thể **không đáp ứng** tiêu chí. Có thể cần log bất biến, revocation epoch hoặc một nguồn bền vững hơn cho trạng thái an ninh.

### 5.2. Redis chỉ là cache trước database chính

Khi database bền vững là nguồn tin cậy:

```text
AS introspection
  -> Redis cache hit còn hạn? -> đọc metadata đã kiểm chứng
  -> cache miss? -> DB primary / token-state service
  -> xác minh trạng thái -> trả response và cache có TTL
```

Tuy nhiên, thay đổi revoke ở DB **không tự xóa** metadata cũ trong Redis. Cần invalidation, TTL hoặc version checks. Việc “có DB chính” không tự làm cache luôn nhất quán.

## 6. Phát hành access token: ghi trước, trả sau

Khi AS cấp opaque access token, một quy trình an toàn là:

1. Xác thực/định danh client theo grant; kiểm tra trạng thái client.
2. Xác minh grant, consent và các ràng buộc PKCE/client credentials/refresh theo loại grant.
3. Xác định **scope, audience, TTL và sender constraint thực sự được cấp**.
4. Sinh secret mới bằng CSPRNG có entropy mạnh; ví dụ 32 byte.
5. Tính lookup key HMAC/fingerprint và dựng metadata.
6. **Ghi token record với TTL và điều kiện duy nhất** vào KV store.
7. Bảo đảm sự kiện cấp token được ghi nhất quán với trạng thái grant/client theo chính sách.
8. Chỉ sau khi việc lưu thành công mới trả `access_token` cho client.

Nếu bước lưu thất bại, AS **không nên trả token như thể nó đã được phát hành**, bởi Resource Server introspect ngay sẽ không tìm thấy token. Nếu đã lưu thành công nhưng response cho client bị mất, sẽ có một token không được client nhận; nó cần được TTL dọn dẹp và không được log raw token để “khôi phục”.

### 6.1. Nguyên tắc atomic write

Với Redis, có thể ghi một record string cùng TTL trong **một lệnh**:

```redis
SET at:v3:<fingerprint> <serialized-record> NX EX 600
```

Trong ví dụ:

- `NX` yêu cầu chỉ ghi nếu key **chưa tồn tại**, tránh vô tình ghi đè token khác.
- `EX 600` gắn thời hạn 600 giây cùng thao tác ghi.
- Dữ liệu record **không được chứa raw bearer token**.
- Nếu lệnh không thành công vì key đã tồn tại, AS cần sinh secret/token mới và thử lại theo giới hạn được kiểm soát.

Đây là lệnh **minh họa**; `<fingerprint>` và `<serialized-record>` là placeholder, không phải giá trị Redis có thể chạy nguyên văn. Trong production cần xác định policy durability, độ trễ commit và an toàn khi AS/Redis lỗi.

### 6.2. Race giữa issue và disable client

Giả sử AS kiểm tra `client.status=ENABLED` rồi, trước lúc ghi token, quản trị viên disable client. Nếu AS không kiểm tra/đồng bộ ở thời điểm quyết định phát hành, một token mới có thể được cấp **sau sự kiện disable**.

Các cách giải quyết tùy kiến trúc:

- Cùng một cơ sở dữ liệu/giao dịch: serialize kiểm tra client và token issuance.
- Dùng **version/security epoch**: ghi `issued_epoch` và yêu cầu phiên bản còn phù hợp khi introspection.
- Dùng compare-and-swap hoặc một nguồn state có linearizable read/transaction nếu yêu cầu chặt.
- Nếu client/grant state và KV token store nằm ở **hai hệ khác nhau**, đừng giả định một lệnh Redis đơn lẻ tạo được transaction xuyên hệ; cần mô hình consistency rõ.

**Atomic SET không tự chứng minh toàn bộ OAuth issuance là atomic.** Nó chỉ đảm bảo tính nguyên tử của lần ghi KV được hỗ trợ, không của mọi kiểm tra ngoài store.

## 7. TTL: cơ chế dọn record, không thay thế kiểm tra hạn dùng

Nhiều KV store hỗ trợ **time-to-live (TTL)** để tự xóa key đã hết thời hạn. Với access token TTL ngắn, tính năng này giúp tránh tích tụ record không còn cần thiết.

Giả sử AS cấp token lúc `issued_at` và quy định lifetime `600` giây:

```text
issued_at  = 1796461200
expires_at = 1796461800
ttl        = 600 seconds
```

Ở AS:

```text
active = record_exists
         AND record.status == ACTIVE
         AND now < record.expires_at
         AND grant_and_client_policy_valid
         AND other_effective_state_checks
```

**Hệ quả quan trọng:** record còn tồn tại trong store **sau** `expires_at` không làm token còn hợp lệ. Ngược lại, nếu record bị xóa sớm do eviction/sự cố, AS có thể không xác minh được token từng được cấp; tùy mô hình, điều này dẫn đến token bị từ chối.

### 7.1. TTL tương đối và hết hạn tuyệt đối

Redis hỗ trợ cách đặt TTL tương đối (`EX`/`PX`) và hết hạn tuyệt đối (`EXAT`/`PXAT`) tùy phiên bản:

```redis
SET at:v3:<fingerprint> <serialized-record> NX EX 600
SET at:v3:<fingerprint> <serialized-record> NX EXAT <expires_at_unix_seconds>
```

**Chọn một trong hai**, không chạy liên tiếp như một quy trình. Với TTL tương đối, độ trễ giữa thời điểm tính `expires_at` và thời điểm commit có thể làm key tồn tại lâu hơn mốc `exp`; vì vậy **AS phải kiểm tra `expires_at` tuyệt đối**. Khi dùng EXAT, cần đồng bộ đồng hồ và xử lý trường hợp hạn đã qua.

### 7.2. TTL của access token khác TTL của refresh token

Refresh token có thể cần lưu lâu hơn AT; thời hạn có thể kết hợp:

- **Absolute expiration:** hết hiệu lực vĩnh viễn tại một mốc.
- **Idle expiration:** hết hiệu lực nếu không sử dụng trong khoảng thời gian được định nghĩa.
- **Rotation family lifetime:** không kéo dài vô hạn chỉ vì RT liên tục được đổi.
- **Tombstone retention:** cần giữ bằng chứng RT đã consumed/revoked để phát hiện replay.

Nếu xóa RT cũ ngay khi rotation mà **không giữ dấu vết sử dụng**, AS có thể không phân biệt được “token chưa từng tồn tại” với “token đã bị dùng lại”, làm giảm khả năng phát hiện replay của một số thiết kế rotation.

### 7.3. Khi nào nên giữ tombstone sau revoke?

Một bản ghi tombstone có thể chỉ chứa **fingerprint, family ID, trạng thái revoked/consumed và mốc hết hạn**, không giữ raw token. Thời gian giữ tùy:

- Thời hạn còn lại của credential/family.
- Cửa sổ cần phát hiện replay hoặc audit.
- Chính sách dữ liệu cá nhân và retention.
- Khả năng ngăn token đã thu hồi bị hồi sinh từ backup/re-enablement.

Không mặc định giữ vô hạn mọi token đã hết hạn; retention là một quyết định bảo mật và vận hành.

## 8. Introspection đọc token store như thế nào?

Đối với opaque token, RS gọi endpoint introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

AS phải:

1. **Xác thực và phân quyền** Resource Server/caller của introspection.
2. Nhận token từ form body; `token_type_hint` chỉ là gợi ý không đủ làm bằng chứng.
3. Tính lookup key an toàn và tìm bản ghi trong KV.
4. Kiểm tra trạng thái, `expires_at`, client/grant và các policy cần thiết.
5. Giới hạn metadata công bố theo quyền caller và audience.
6. Trả `active` boolean, cộng metadata nếu phù hợp.

### 8.1. Phản hồi khi token active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "iat": 1796461200,
  "exp": 1796461800
}
```

`active:true` không thay kiểm tra ở Resource Server:

- `aud` phải phù hợp API đích.
- `scope` phải đủ quyền endpoint.
- `exp` và token type/sender constraint phải phù hợp chính sách.
- Subject/client phải được phép đọc/ghi **đối tượng cụ thể** và đúng tenant.

### 8.2. Khi key không tồn tại hoặc token không hoạt động

```json
{"active": false}
```

Đây là dạng kết quả bình thường theo RFC 7662 nếu token không hoạt động, không được nhận diện hoặc caller không nên nhận metadata chi tiết. AS không phải tiết lộ token đã từng tồn tại, bị revoke hay thuộc client nào.

**Phân biệt bắt buộc:** một `GET` KV trả “không có key” khác với **KV timeout/connection error**. Không nên bắt mọi exception thành `active:false` như thể AS đã xác minh chắc chắn token không tồn tại.

### 8.3. Pseudocode trả lời introspection

```text
introspect(request):
    caller = authenticate_and_authorize_caller(request)
    if not caller.allowed:
        return HTTP_401_OR_OTHER_ENDPOINT_AUTH_ERROR

    token = read_required_form_field(request, "token")
    if token malformed:
        return REQUEST_ERROR

    fingerprint = HMAC_SHA256(protected_lookup_key, "access-token:" + token)
    try:
        record = kv.get("at:v3:" + hex(fingerprint))
    catch store_unavailable:
        return SERVICE_UNAVAILABLE  # Không tự kết luận token inactive.

    if record missing:
        return HTTP_200_JSON({"active": false})
    if record.kind != "access_token":
        return HTTP_200_JSON({"active": false})
    if record.status != ACTIVE or now >= record.expires_at:
        return HTTP_200_JSON({"active": false})
    if not current_grant_client_and_epoch_policy_valid(record):
        return HTTP_200_JSON({"active": false})
    if not caller_may_introspect_this_token(caller, record):
        return HTTP_200_JSON({"active": false})

    return HTTP_200_JSON({
        "active": true,
        "client_id": record.client_id,
        "sub": record.subject_if_applicable,
        "aud": record.audiences,
        "scope": join_space_delimited(record.scopes),
        "exp": record.expires_at,
        "iat": record.issued_at
    })
```

AS có thể có loại token khác cùng dùng introspection, nhưng cần **namespace/lookup policy và loại credential** rõ ràng, không để refresh token được trả như một access token.

## 9. Thu hồi opaque access token trong KV store

**Revocation** làm token không còn được chấp nhận trước mốc hết hạn dự kiến. Với KV, có hai chiến lược cơ bản:

### 9.1. Xóa key

```redis
DEL at:v3:<fingerprint>
```

Sau khi xóa thành công ở nguồn trạng thái mà AS sử dụng, introspection mới có thể không còn tìm thấy token và trả `active:false`.

Ưu điểm: đơn giản, không cần giữ record đã revoked. Hạn chế:

- Không giữ đủ thông tin nội bộ để điều tra hoặc chặn token cũ hồi sinh từ backup.
- Nếu cần phân biệt revoke với chưa từng tồn tại, phải có audit/tombstone riêng.
- Nếu replication/read path chưa thấy `DEL`, một AS instance vẫn có thể đọc stale `ACTIVE`.
- Cache introspection tại RS có thể tiếp tục giữ `active:true` trong TTL còn lại.

### 9.2. Đánh dấu record đã bị thu hồi

```text
record.status = REVOKED
record.revoked_at = now
record.revocation_reason = "admin_action"
```

Sau đó introspection kiểm tra `record.status` trước khi công bố `active`. Cách này có thể giúp audit, nhưng **không được làm mất TTL/retention** khi cập nhật Hash hoặc value. Nếu cập nhật metadata bằng cách ghi đè `SET` mà quên TTL, record có thể tồn tại không giới hạn.

### 9.3. Thu hồi tập token theo client/grant

Chỉ dùng key theo fingerprint thì thao tác `GET token` rất nhanh, nhưng **khó tìm tất cả token của một client hoặc grant**. Khi cần “revoke mọi token của client X”, có thể chọn:

1. **Reverse index**: lưu ánh xạ `client_id -> tập fingerprint` hoặc `grant_id -> tập fingerprint`; giữ index đồng bộ và có TTL/cleanup.
2. **Security epoch/version**: token lưu `issued_epoch`, AS đọc epoch hiện tại của client/grant và vô hiệu token phiên bản cũ.
3. **Grant-state gating**: introspection kiểm tra grant bị revoke hay chưa.
4. **Event-driven invalidation**: phát sự kiện tới cache/AS instance, kèm trạng thái nguồn kiểm tra đáng tin.

Không nên chạy `KEYS at:*` trên Redis production chỉ để tìm token một client: quét không gian key lớn có thể làm tăng tải/độ trễ, và tên key chưa chắc chứa `client_id`. Nếu dùng index phụ, phải xem **tính nguyên tử và consistency** của cập nhật record + index.

## 10. Refresh token rotation và atomic compare-and-swap

**Refresh token** không dùng để gọi API; client gửi nó tới token endpoint để xin access token mới. Vì refresh token thường sống lâu, nguy cơ bị đánh cắp và dùng lại quan trọng hơn. OAuth 2.0 Security BCP (RFC 9700) yêu cầu public client sử dụng **refresh token rotation hoặc sender-constrained refresh token** để phát hiện/giảm rủi ro replay.

### 10.1. State machine minh họa

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Phát hành RT1
    ACTIVE --> CONSUMED: Refresh hợp lệ và rotation
    ACTIVE --> REVOKED: Admin / grant revoke
    ACTIVE --> EXPIRED: Hết hạn
    CONSUMED --> REPLAY_DETECTED: RT1 bị gửi lại
    REPLAY_DETECTED --> [*]: Vô hiệu family theo policy
    REVOKED --> [*]
    EXPIRED --> [*]
```

Một RT family record có thể gồm:

```json
{
  "family_id": "family-123",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "generation": 8,
  "current_refresh_fingerprint": "<HMAC-of-RT8>",
  "status": "ACTIVE",
  "absolute_expires_at": 1799000000,
  "issued_epoch": 7
}
```

**Không** dùng một record `current_refresh_token` dạng raw token để so sánh. Nên lưu fingerprint/metadata, bảo vệ khóa HMAC và có cơ chế chống reuse.

### 10.2. Vì sao cần atomic rotation?

Giả sử hai request dùng cùng `RT1` đến AS gần đồng thời:

```text
Request A: kiểm tra RT1 ACTIVE
Request B: kiểm tra RT1 ACTIVE
Request A: cấp RT2 + AT2
Request B: cấp RT3 + AT3
```

Nếu chỉ có `GET` rồi `SET` độc lập, cả hai có thể thành công. Điều này phá vỡ tính **single-use** của refresh token và khiến replay khó phát hiện.

Một quy trình atomic cần:

1. Kiểm tra RT1 khớp fingerprint/`generation` hiện tại và chưa `CONSUMED`.
2. Kiểm tra client, grant, absolute expiry và các điều kiện rotation.
3. Đánh dấu RT1 `CONSUMED` và lưu RT2/generation mới **trong cùng transaction hoặc bước compare-and-swap đáng tin**.
4. Phát hành AT mới theo grant/scope/audience, với cơ chế thống nhất trạng thái.
5. Nếu RT1 được dùng lại sau đó, đánh giá replay và thu hồi family/grant theo policy.

### 10.3. Redis atomicity và Redis Cluster

Redis có thể hỗ trợ Lua script hoặc thao tác transaction/compare-and-set tùy mô hình triển khai. Nếu rotation cần tác động lên nhiều key trong **Redis Cluster**, các key phải thỏa điều kiện cùng **hash slot** để script/transaction đa key hoạt động như dự kiến. Có thể thiết kế namespace có **hash tag theo family ID** khi phù hợp, nhưng cần kiểm tra cân bằng tải và nguy cơ hotspot.

Đừng giả định một script Redis tạo transaction nguyên tử qua **Redis + SQL + Kafka**. Nếu client/grant ở hệ khác, phải xác định đâu là **nguồn quyết định vòng đời RT** và cách phục hồi khi thao tác đa hệ thống thất bại một phần.

### 10.4. Giữ trạng thái RT cũ để nhận biết replay

Nếu RT1 đã `CONSUMED` mà record bị xóa ngay, AS có thể không còn bằng chứng RT1 từng được dùng. Cân nhắc giữ tombstone/fingerprint trong **cửa sổ phát hiện replay** phù hợp với lifetime của RT family và policy. Khi phát hiện reuse, AS có thể revoke toàn bộ family và yêu cầu client cấp quyền/xác thực lại.

## 11. Index phụ, bulk revoke và dữ liệu nhiều tenant

KV tối ưu tra cứu **một khóa**, nhưng vận hành thường cần những câu hỏi:

- Client `orders-portal` hiện có bao nhiêu token đang active?
- Thu hồi tất cả token phát hành từ `grant-456` bằng cách nào?
- Tenant A bị offboard, làm sao chặn token của mọi client thuộc tenant đó?
- Có cần liệt kê token đang active để audit không?

### 11.1. Reverse index

Một ý tưởng:

```text
at:v3:<fingerprint>           -> token metadata
idx:client:<client-id>        -> set of token fingerprints
idx:grant:<grant-id>          -> set of token fingerprints
```

Ưu điểm: tìm token liên quan nhanh hơn so với quét toàn store. Đánh đổi:

- Cần giữ **index nhất quán** với tạo/xóa token.
- Token đã hết TTL có thể để lại fingerprint trong index nếu không có cleanup.
- Index chứa quan hệ client/grant nhạy cảm, cần kiểm soát truy cập/retention.
- Cập nhật đa key cần atomicity/transaction hoặc cơ chế bù lỗi.

Nếu không cần liệt kê chính xác từng token và chỉ muốn **khóa toàn bộ token trước một sự kiện**, security epoch/grant-state gating có thể đơn giản hơn.

### 11.2. Multi-tenancy

Không đặt tenant ID do client tự khai vào key rồi dùng nó làm bằng chứng quyền. Khi introspection, AS cần đọc tenant/client/grant từ **metadata đã xác minh** và kiểm tra caller/Resource Server được phép biết gì.

Một token thuộc tenant A không tự có quyền trên dữ liệu tenant B dù cùng scope. Resource Server vẫn cần **object-level/tenant authorization** sau khi nhận metadata từ AS.

### 11.3. Không dùng một namespace cho mọi credential

Nên tách:

```text
at:<version>:<fingerprint>   // access token
rt:<version>:<fingerprint>   // refresh token
grant:<grant-id>             // authorization grant state
client:<client-id>           // client status / security epoch
```

Cách đặt tên chỉ là minh họa. **Đừng dùng cùng HMAC domain cho AT và RT** nếu muốn giảm khả năng token confusion. Nếu lưu chung một KV cluster, cần quyền truy cập hạn chế theo service/namespace và không để app nghiệp vụ sửa token state tùy ý.

## 12. Client disabled, grant revoked và security epoch

AS có thể có trạng thái client/grant ở một nguồn riêng. Khi một client bị disable hoặc grant bị revoke, **access token đã phát hành không tự mất hiệu lực** nếu AS không liên kết trạng thái đó vào quyết định introspection.

Ví dụ:

```text
client.security_epoch = 8
token.issued_epoch     = 7
token.status           = ACTIVE
token.expires_at       > now

Policy: token.issued_epoch == client.security_epoch
Kết quả: active=false (epoch không khớp).
```

Điều này giúp ngăn token cũ “sống lại” khi client được re-enable. Tuy nhiên, **không có quy tắc epoch bắt buộc trong RFC 7662**; đó là một thiết kế để thực thi chính sách thu hồi.

### 12.1. Hệ quả của read replica và cache trạng thái

Nếu AS đọc token record ở primary nhưng client epoch ở replica chậm, nó có thể:

- Chấp nhận token vừa bị disable vì replica vẫn báo `ENABLED`.
- Từ chối token mới hợp lệ vì replica chưa biết epoch mới.

Do đó, phải ghi rõ consistency level cho các loại kiểm tra. Khi yêu cầu khóa token khẩn cấp, **eventual consistency không có giới hạn** có thể không đáp ứng SLO; cần đường đọc mạnh hơn hoặc invalidation/coordination được thiết kế.

### 12.2. Race khi re-enable

Nếu AS chỉ kiểm tra `client.status == ENABLED` khi introspection, một token chưa hết hạn có thể trở lại `active:true` khi client được re-enable. Với sự cố lộ credential, phải dùng revoke/tombstone/epoch không đảo ngược hoặc một policy tương đương.

Không xóa trạng thái revoke chỉ để “mở khóa client” nếu yêu cầu bảo mật là **chỉ token mới được phát hành sau recovery mới hợp lệ**.

## 13. Tính bền vững và failure modes của token store

Key-value token store là một phần của **đường xác thực**, nên lỗi dữ liệu ở đây tác động trực tiếp đến cả bảo mật và availability.

### 13.1. Các tình huống cần thiết kế trước

| Sự cố | Tác động | Cách xử lý an toàn |
|---|---|---|
| KV không sẵn sàng khi phát hành | Không thể lưu token mới | Không trả token thành công; lỗi dịch vụ có giám sát |
| KV timeout trong introspection | AS chưa có kết quả trạng thái | Không tự trả `active:true`; phân biệt lỗi dịch vụ với token không tồn tại |
| Key không tồn tại | Không tìm thấy record token | AS có thể trả `active:false` theo contract |
| Record hỏng/không đúng schema | Không thể đánh giá trạng thái đáng tin | Từ chối an toàn và báo lỗi dữ liệu; không bỏ qua field |
| Eviction record còn active | Token hợp lệ bị mất record | Fail closed nhưng ảnh hưởng availability; điều chỉnh memory/eviction |
| Replica chậm sau revoke | Token cũ có thể được xem như active | Dùng read consistency/invalidation phù hợp với SLO |
| Restore snapshot cũ | Có nguy cơ **hồi sinh trạng thái token đã revoke** | Revocation log/epoch bền vững, kiểm tra restore trước khi phục vụ |
| Expiry cleanup trễ | Record hết hạn vẫn tồn tại vật lý | Luôn so `expires_at` tuyệt đối |
| TTL đặt sai/lost TTL | Record còn mãi trong store | Có cảnh báo TTL và kiểm tra `expires_at` độc lập |
| HMAC key bị mất | AS không tìm được token cũ | Recovery key có kiểm soát hoặc chấp nhận vô hiệu token theo policy |
| HMAC key bị lộ | Có thể giảm an toàn của fingerprint/index | Rotate, điều tra ảnh hưởng, kiểm tra quyền truy cập dữ liệu liên quan |

### 13.2. Read durability và revocation consistency

Trong một hệ phân tán, “lệnh SET/DEL trả thành công” chưa chắc có cùng ý nghĩa với “mọi replica/region đã quan sát thay đổi”. AS cần chọn:

- **RPO/RTO** phù hợp cho token store.
- Chính sách read-after-write cho token mới phát hành.
- Yêu cầu read consistency sau revoke/disable.
- Cơ chế chống phục hồi trạng thái cũ khi failover/restore.
- Quy trình đo **revocation-to-denial latency** tại API thật, gồm cả RS cache.

Không thể đạt “thu hồi tức thì toàn cầu” chỉ bằng một thao tác `DEL` ở một node khi hệ thống còn replica, cache và request đang thực thi. Yêu cầu về độ trễ phải được diễn đạt thành **SLO có kiểm thử**.

### 13.3. Memory pressure và eviction

Đối với Redis là nguồn token-state, eviction im lặng có thể làm token bị mất record. Điều đó **không nên biến thành tự chấp nhận token**; thông thường nó khiến token không thể được xác minh. Nhưng số lượng người dùng bị ảnh hưởng có thể lớn.

Các biện pháp:

- Capacity planning dựa trên token issuance rate × token lifetime × kích thước record/index.
- Cấu hình policy eviction phù hợp, ví dụ cân nhắc `noeviction` với nguồn token-state quan trọng và xử lý lỗi ghi khi hết bộ nhớ.
- Giám sát memory fragmentation, TTL distribution, số key và evictions.
- Dự phòng trước khi đạt memory ceiling; không tự tăng TTL hoặc xóa trạng thái revoke để giảm tải.
- Kiểm thử lượng token lớn với các đợt refresh/revoke đồng thời.

`noeviction` là một **lựa chọn cấu hình**, không phải bảo đảm không có lỗi: khi hết bộ nhớ, lệnh ghi có thể bị từ chối và AS phải xử lý như **không phát hành token thành công**.

## 14. Key-value store và bảo vệ dữ liệu

### 14.1. Threat model

| Kẻ tấn công hoặc sai sót | Điều có thể xảy ra | Biện pháp |
|---|---|---|
| Đọc được KV snapshot | Thấy metadata client, scope, subject, grant | Hạn quyền, encryption at rest, tối thiểu hóa dữ liệu, token fingerprint |
| Đọc raw token từ log | Có thể replay bearer token | Redact Authorization/header/form token ở mọi tầng |
| Có quyền sửa token record | Có thể nâng scope/audience hoặc đổi `REVOKED` thành `ACTIVE` | RBAC/ACL cho KV, integrity monitoring, tách quyền ghi |
| Có credential Redis trong app nghiệp vụ | App có thể đọc/sửa token-state trực tiếp | Chỉ AS/token service được phép truy cập |
| Lộ HMAC key + KV data | Tăng khả năng suy diễn/khai thác lookup | Secret manager, rotation, incident response |
| Gửi token đến endpoint introspection giả | Rò bearer credential | Endpoint allowlist/metadata issuer tin cậy, TLS verification, chống SSRF |
| Restore dữ liệu cũ | Token revoked có thể hoạt động lại | Audit/epoch và restore procedure bảo toàn trạng thái vô hiệu |
| Lạm dụng introspection nhiều token ngẫu nhiên | KV chịu tải lớn và tăng chi phí | Rate limit, quota, bounds, monitoring và auth caller |

### 14.2. Bảo vệ kết nối và quyền truy cập

- Dùng TLS giữa AS và KV store khi qua mạng; xác minh đúng máy chủ/certificate.
- Giới hạn network access và quyền đọc/ghi theo thành phần.
- Không để Redis lộ ra Internet công cộng chỉ vì đã bật password.
- Quản lý secret truy cập KV, HMAC key và client introspection credential ở hệ bí mật tách biệt khi có thể.
- Bật audit/giám sát thao tác nhạy cảm nhưng **không ghi raw access/refresh token**.
- Kiểm soát sao lưu và quyền restore vì backup token-state chứa dữ liệu bảo mật.
- Hạn chế dữ liệu người dùng trong record: chỉ lưu những gì thực sự cần để xét policy.

### 14.3. Fingerprint không thay thế token secret mạnh

Nếu secret được tạo từ user ID/timestamp dễ đoán, HMAC lookup có thể giúp che chuỗi trong store nhưng không khiến bearer token ngoài client trở nên không thể đoán. Token mới nên được sinh bằng **CSPRNG có entropy cao**; HMAC chỉ là một lớp bảo vệ và tra cứu bổ sung.

## 15. Mẫu Python minh họa: opaque token + Redis key-value

Đoạn mã dưới đây minh họa **nguyên tắc sinh token, tính lookup key HMAC, lưu có TTL và đọc để introspect**. Nó **không phải một Authorization Server hoàn chỉnh**: chưa triển khai OAuth grant validation, client authentication, grant/client state, revocation xuyên hệ, DPoP/mTLS, audit và retry/failover.

```python
import base64
import hashlib
import hmac
import json
import secrets
import time

# redis_client: kết nối Redis đã bật xác thực/TLS, cấu hình ngoài code.
# hmac_key: 32+ bytes từ secret manager, không hard-code trong source.

def lookup_key(access_token: str, hmac_key: bytes) -> str:
    digest = hmac.new(
        hmac_key,
        ("access-token:" + access_token).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return "at:v3:" + digest

def issue_access_token(
    redis_client,
    hmac_key: bytes,
    client_id: str,
    subject_id: str,
    audiences: list[str],
    scopes: list[str],
    lifetime_seconds: int = 600,
) -> str:
    # Precondition: OAuth client, grant, resource, scope, consent
    # and sender-binding policy have already been validated.
    if lifetime_seconds <= 0:
        raise ValueError("Token lifetime must be positive")

    for _attempt in range(3):
        raw = secrets.token_bytes(32)  # 256-bit CSPRNG output
        token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
        now = int(time.time())
        exp = now + lifetime_seconds
        record = {
            "kind": "access_token",
            "client_id": client_id,
            "sub": subject_id,
            "audiences": audiences,
            "scopes": scopes,
            "issued_at": now,
            "expires_at": exp,
            "status": "ACTIVE",
            "schema_version": 3,
        }
        # SET with NX + EX is one atomic KV write in Redis.
        stored = redis_client.set(
            lookup_key(token, hmac_key),
            json.dumps(record, separators=(",", ":")),
            nx=True,
            ex=lifetime_seconds,
        )
        if stored:
            return token  # Only return after storage succeeds.
    raise RuntimeError("Could not allocate a unique token")

def read_token_record(redis_client, hmac_key: bytes, token: str):
    # Redis connection errors must propagate as service failures:
    # DO NOT turn them into {"active": False}.
    raw_record = redis_client.get(lookup_key(token, hmac_key))
    if raw_record is None:
        return None
    return json.loads(raw_record)

def record_is_temporally_active(record: dict) -> bool:
    # Only a partial token-state check, not a full OAuth decision.
    return (
        record.get("kind") == "access_token"
        and record.get("status") == "ACTIVE"
        and isinstance(record.get("expires_at"), int)
        and int(time.time()) < record["expires_at"]
    )
```

Ví dụ trên dùng các kiểu `list[str]` của Python 3.9+. Trong production, **không trả token trước khi đã xác minh mọi điều kiện OAuth và commit theo consistency contract**; đồng thời cần xử lý:

- Redis timeout, failover và durability acknowledgment.
- Schema JSON lỗi, dữ liệu vượt giới hạn, unknown key version.
- Client/grant revoke, client disabled, security epoch và quyền của caller introspection.
- Ràng buộc sender-constrained token và tính nguyên tử refresh rotation.
- TTL chính xác theo thời gian commit, clock drift và token record exp.
- Không xuất raw token ra log/trace/debug/metrics.

### 15.1. Vì sao không bắt exception rồi trả inactive?

Sai:

```python
try:
    record = redis_client.get(key)
except Exception:
    return {"active": False}  # Che giấu lỗi KV thành token invalid.
```

Đúng hơn: phân biệt **key không tồn tại** với **lỗi kho lưu trữ**. Với lỗi timeout/availability, AS trả lỗi dịch vụ có giám sát, còn Resource Server xử lý theo cache còn hạn hoặc fail closed. Không nhận token chưa xác minh, nhưng cũng không biến outage thành kết luận giả “token chắc chắn bị revoke”.

## 16. Phát hành và thu hồi khi có nhiều AS instance

Khi hai AS instance cùng đọc/ghi KV:

- **Token uniqueness:** `SET NX` hoặc unique constraint, không ghi đè record khi trùng key.
- **Issuance visibility:** RS introspect token mới ngay sau phát hành phải đọc được record đã commit.
- **Refresh single-use:** hai AS instance không được cùng đổi một RT thành hai RT mới hợp lệ.
- **Revocation visibility:** kết quả `active:false` sau revoke phải đạt consistency/SLO đặt ra.
- **Client/grant updates:** không chấp nhận token bị vô hiệu ở registry chỉ vì local cache của một node còn cũ.

### 16.1. Multi-region và eventual consistency

Sử dụng KV multi-region với eventual replication có thể tạo trạng thái trái nhau:

```text
Region A: revoke AT1
Region B: vẫn còn record AT1=ACTIVE vài giây
Client gọi RS ở region B -> introspection có nguy cơ active=true
```

Nếu yêu cầu thu hồi nghiêm ngặt, thiết kế phải giới hạn read staleness, dùng nguồn trạng thái có consistency phù hợp hoặc cơ chế invalidation/epoch global. Không chỉ tăng TTL hoặc hứa “eventual consistency sẽ tự ổn”.

### 16.2. Kiểm thử restoration và hồi sinh token

Đây là kịch bản ít được kiểm thử:

```text
10:00  Backup token store: AT1 ACTIVE
10:05  Admin REVOKE AT1
10:06  Store gặp lỗi, phục hồi từ backup 10:00
10:07  AT1 có thể lại có status ACTIVE nếu chỉ đọc backup
```

Phải có quy trình phục hồi **bảo toàn thông tin revoke** hoặc bảo đảm token cũ không được chấp nhận sau restore. Ví dụ: durable revocation journal, security epoch từ nguồn an toàn, rotate signing/lookup context theo chính sách hoặc invalidate tập token bị ảnh hưởng. Mỗi cách đều có đánh đổi availability và phạm vi đăng xuất.

## 17. Tính toán dung lượng và độ trễ

Giả sử AS phát hành **2.000 access token/giây**, TTL trung bình **600 giây**, và tốc độ phát hành ổn định. Số token đang sống ở mức xấp xỉ:

```text
active_records ≈ issuance_rate × average_lifetime
               ≈ 2,000 × 600
               ≈ 1,200,000 records
```

Nếu mỗi record metadata, key, index và overhead tiêu tốn trung bình **1 KiB trong bộ nhớ theo phép ước lượng**, lượng lưu trữ nội dung token đang hoạt động khoảng **1,2 GiB**, chưa tính replication, fragmentation, secondary index, tombstone, backup và dự phòng tăng trưởng.

Đây là phép tính lập kế hoạch sơ bộ, **không phải kích thước Redis thực tế của từng record**. Cần đo bằng tải mô phỏng, profile memory thực tế và số lượng key/index theo schema đã chọn.

### 17.1. Tối ưu latency nhưng không đánh đổi xác minh

- Dùng connection pooling giữa AS và KV.
- Batch có kiểm soát cho các thao tác quản trị; không batch vô hạn token introspection của người dùng.
- Tách truy vấn token-state khỏi các tác vụ analytics/listing nặng.
- Giới hạn concurrency, timeout và retry có backoff/jitter.
- Cache introspection ở RS trong TTL hợp lệ, có invalidation khi chính sách yêu cầu.
- Cân nhắc partition/shard theo workload nếu cần, nhưng tránh hot key của client/grant có lưu lượng lớn.

### 17.2. Công thức cache dương ở Resource Server

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - now))
```

Nếu token còn 4 giây đến `exp` và policy cache 15 giây, không cache positive response quá 4 giây. Nếu AS không trả `exp`, RS cần TTL chặt độc lập hoặc từ chối theo contract. Cache key nên ràng buộc token/issuer/RS/policy; không đặt raw token trong log hoặc dashboard.

**TTL cache introspection là yếu tố khác TTL token record ở KV.** Thu hồi ở token store có thể đã có hiệu lực, nhưng RS vẫn chấp nhận kết quả `active:true` đã cache trong phần TTL còn lại. Cần đo **revocation-to-denial latency** end-to-end.

## 18. Sự cố hệ thống: fail closed nhưng phân loại lỗi rõ ràng

| Nơi phát sinh lỗi | Trạng thái thực tế | Hành động phù hợp |
|---|---|---|
| AS phát hành mà KV ghi lỗi | Chưa có token record đã commit | Không trả token như thành công; lỗi dịch vụ |
| AS introspect và KV trả key missing | Không tìm thấy token | Có thể `200 {"active":false}` |
| AS introspect và KV timeout | Trạng thái không biết, không có bằng chứng xác minh mới | Trả lỗi dịch vụ, giám sát |
| RS gọi introspection, AS trả `200 {"active":false}` | Token không đang hoạt động theo AS | RS từ chối, thường 401 |
| RS gọi introspection, AS trả HTTP 401 | Credential introspection của RS không được AS xác thực | Lỗi tích hợp/credential RS; không coi user token bị revoke |
| RS gọi introspection, AS trả 5xx/timeout | Không có kết quả xác minh mới | Cache dương còn hạn theo policy hoặc fail closed, ví dụ 503 |
| AS trả `active:true` | Token đang hoạt động theo AS | RS vẫn phải kiểm tra aud/scope/exp/sender proof/quyền |
| Record ở KV sai schema | Không thể đánh giá an toàn | Không mặc định active; audit và cách ly lỗi |

**Fail closed không đồng nghĩa luôn trả 401.** Khi chưa thể xác minh vì KV/AS outage, một lỗi dịch vụ như **503** có thể phản ánh đúng nguyên nhân hơn, tránh khiến client xóa credential hoặc ép người dùng đăng nhập lại.

## 19. Tình huống thực tế: Orders API và hệ thống thanh toán

Một nền tảng có:

- **Orders Portal:** client dùng OAuth Authorization Code + PKCE.
- **Authorization Server:** phát hành opaque token, lưu metadata trong key-value token store.
- **Orders API:** nhận token với `aud=orders-api`, yêu cầu `scope=orders:read` hoặc `orders:write`.
- **Payments API:** audience riêng `payments-api`, scope riêng `payments:create`.

AS phát hành token `AT1` cho Orders Portal:

```json
{
  "kind": "access_token",
  "client_id": "orders-portal",
  "sub": "employee-100",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

Client gửi `AT1` qua `Authorization: Bearer ...`. Orders API gọi introspection, AS đọc KV và trả `active:true` cùng metadata.

| Sự kiện | Đường kiểm tra | Kết quả đúng |
|---|---|---|
| Client đọc đơn hàng của tenant được phép | KV record active, đúng aud/scope, đúng quyền object | Cho phép |
| Client ghi đơn hàng với `AT1` | KV record chỉ có `orders:read` | 403 `insufficient_scope` khi phù hợp |
| Client gọi Payments API với `AT1` | `aud` không chứa `payments-api` | Từ chối token sai đích |
| Admin revoke `AT1` | KV xóa/đánh dấu revoked; introspection mới inactive | API từ chối sau cache TTL/invalidation |
| Redis key hết TTL đúng lúc introspect | Không tìm thấy record và không có nguồn hợp lệ khác | `active:false` |
| Redis timeout khi introspect | Không xác minh được trạng thái | Không cấp quyền mặc định; lỗi dịch vụ |
| Client bị disable | AS kiểm tra policy client/grant/epoch | Token cũ được xét theo chính sách đã chọn, không suy đoán |
| AS failover đọc replica cũ | Có thể thấy state trước revoke | Cần consistency/invalidation đúng SLO |
| Restore backup trước revoke | Record cũ có thể quay lại ACTIVE | Phải có phương án ngăn token hồi sinh |

### 19.1. Quy trình ứng cứu khi lộ bearer token

1. Xác định ảnh hưởng và token/grant/client liên quan qua fingerprint, không phát tán raw token.
2. Thu hồi token hoặc grant; nếu cần khóa cả client, tăng security epoch/disable theo policy.
3. Xác nhận **nguồn KV** đã ghi nhận trạng thái mới.
4. Invalidate cache introspection/gateway nếu có cơ chế hỗ trợ.
5. Kiểm tra thực tế từ nhiều Resource Server/region: request dùng token cũ phải bị từ chối trong mục tiêu thời gian.
6. Kiểm tra RT family/replay, xoay secret/khóa nếu bị ảnh hưởng.
7. Giữ audit tối thiểu cần thiết và lập kế hoạch khôi phục không làm token đã thu hồi sống lại.

## 20. Ma trận kiểm thử key-value token store

Một hệ thống token-state cần có cả **unit test**, **integration test**, **load test** và **failure-injection test**. Những ca test tối thiểu:

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| Sinh AT mới | CSPRNG, client/grant hợp lệ | Secret mới khó đoán, record được lưu trước response |
| Chống ghi trùng | Hai issuance trùng lookup key | Unique/NX từ chối ghi đè, phát hành lại an toàn |
| Ghi lỗi | KV không nhận `SET` | Không trả access token thành công |
| Truy xuất token mới | Ngay sau issuance | Introspection từ AS instance khác tìm thấy token theo consistency contract |
| HMAC lookup | Token đúng vs sai một ký tự | Chỉ token đúng tìm được record |
| Raw token redaction | Xem Redis key/backup/log | Không xuất raw bearer token |
| Token hết hạn | `now >= expires_at` | Inactive dù key chưa bị TTL cleanup |
| Key bị xóa do TTL | Không có record | Inactive theo contract |
| TTL bị mất sau update | Metadata vẫn có `expires_at` | Không chấp nhận quá hạn, cảnh báo TTL |
| Revoke bằng DEL | Key bị xóa | Introspection mới inactive; kiểm tra propagation |
| Revoke bằng status | `status=REVOKED` | Introspection inactive dù record còn trong store |
| Token RT dùng ở RS | Refresh token được gửi như Bearer AT | Không chấp nhận sai loại |
| RT rotation đồng thời | Hai request cùng dùng RT1 | Chỉ một lần đổi thành công theo single-use policy |
| RT reuse | RT1 đã consumed được gửi lại | Phát hiện replay/thu hồi family theo policy |
| Bulk revoke grant | Grant chuyển REVOKED | Tất cả token liên quan inactive theo policy, không cần quét key không giới hạn |
| Client disabled | Client epoch tăng | Token issued_epoch cũ inactive khi chính sách yêu cầu |
| Re-enable client | Client mở lại sau incident | Token cũ không hồi sinh nếu yêu cầu irreversible revoke |
| Sai scope/audience | KV record active nhưng quyền khác | RS từ chối sau introspection |
| Metadata sai schema | Record thiếu `kind`, `expires_at` hoặc kiểu dữ liệu lỗi | Không cấp quyền theo suy đoán |
| KV timeout | Lỗi kết nối tới Redis | Phân biệt service error với `active:false` |
| AS failover/replica lag | Revoke ở node A, introspect node B | Đo giới hạn trễ trạng thái, không vi phạm SLO |
| Redis eviction | Memory pressure, policy eviction | Fail closed và cảnh báo, không tự active |
| Restore snapshot cũ | Revoke xảy ra sau backup | Token revoked không trở lại active theo recovery design |
| Cache RS dương | Token revoke trước cache hết TTL | Đo độ trễ và invalidation chính xác |
| HMAC key rotation | Token còn hạn dưới key version cũ | Lookup đúng trong thời gian hỗ trợ, hết policy thì vô hiệu |
| Multi-tenant isolation | Token tenant A gọi object tenant B | RS từ chối dù scope chung |
| Stress introspection | QPS tăng đột biến | Latency, memory, error rate trong SLO; không bỏ auth |

### Metrics nên thu thập

- Số token/giây cấp mới, expired, revoked và số record đang tồn tại.
- Tỷ lệ `SET/GET/DEL` thành công, timeout, retry, latency p95/p99.
- Số key không có TTL, số record schema-invalid, unique collision, Redis evictions.
- Memory, CPU, replication lag, failover events và keyspace size.
- Introspection `active:true/false`, lỗi credential caller, `5xx` và cache hit/miss.
- Refresh token reuse và số RT family bị thu hồi.
- Revocation-to-denial latency qua từng Resource Server và region.
- HMAC key-version usage và cảnh báo truy cập bất thường vào token store.

**Không ghi raw token, refresh token, client secret hoặc HMAC key** vào metric labels/tracing. Dùng fingerprint, mã sự kiện và metadata không nhạy cảm theo quyền truy cập.

## 21. Những hiểu lầm cần tránh

**“Redis `GET` ra record là token hợp lệ.”** Sai. Phải kiểm tra `status`, `expires_at`, client/grant policy và các điều kiện hiệu lực khác.

**“Xóa Redis key là token biến mất ngay khỏi mọi API.”** Không hoàn toàn. Replica/region và introspection cache ở RS có thể còn trạng thái cũ trong một khoảng thời gian.

**“Key-value store là cache nên mất dữ liệu không ảnh hưởng.”** Sai nếu đó là **nguồn trạng thái duy nhất** của token/grant. Mất key có thể gây đăng xuất hàng loạt hoặc phá giả định về thu hồi/recovery.

**“TTL của Redis tự động thực hiện toàn bộ token expiration.”** Sai. AS vẫn phải kiểm tra `expires_at`; TTL là cơ chế dọn dẹp và có khác biệt theo sản phẩm lưu trữ.

**“Đặt raw bearer token làm Redis key giúp lookup đơn giản nên an toàn.”** Không nên. Key có thể lộ qua log, monitoring, backup hoặc quyền đọc KV; có thể dùng HMAC/fingerprint thay thế.

**“Hash token là đủ, nguồn ngẫu nhiên nào cũng được.”** Sai. CSPRNG và entropy của secret vẫn quyết định khả năng đoán token.

**“Một lệnh SET là transaction toàn bộ OAuth issuance.”** Sai. Client/grant state, event và KV có thể ở các hệ khác; cần consistency model rõ.

**“Refresh token rotation chỉ cần đổi string rồi xóa RT cũ.”** Không đủ. Cần bảo đảm single-use, chống race và lưu thông tin phát hiện replay theo chính sách.

**“Dùng `KEYS *` để revoke mọi token của client trên production.”** Nguy hiểm vì chi phí quét lớn và không giải quyết chính xác dữ liệu đa index; nên có thiết kế bulk revocation.

**“Restore snapshot Redis luôn phục hồi an toàn.”** Sai. Snapshot cũ có thể làm trạng thái revoke biến mất; cần recovery design chống token hồi sinh.

**“AS timeout thì introspection trả `active:false` là đúng.”** Không phải kết luận chuẩn về token; cần phân biệt **không xác minh được** với **token không hoạt động**.

**“Token còn `active:true` là đủ quyền ở mọi API.”** Sai. RS vẫn phải kiểm tra audience, scope, thời hạn, sender binding và quyền trên dữ liệu.

**“Có HMAC key thì có thể cho ứng dụng nghiệp vụ đọc trực tiếp token KV.”** Không nên. Quyền truy cập token-state phải được giới hạn, và AS/introspection có nhiệm vụ áp dụng chính sách công bố metadata.

## 22. Checklist thiết kế và vận hành

1. **Định nghĩa nguồn trạng thái:** KV là primary hay cache; chỉ rõ RPO/RTO và consistency contract.
2. **Dùng CSPRNG** phát hành opaque AT/RT có entropy đủ cao; không biến user ID/timestamp thành secret.
3. **Tính fingerprint/HMAC lookup key** thay vì lưu bearer token thô, bảo vệ HMAC key ở secret manager.
4. **Tách namespace/logic AT và RT**, có domain separation và key-version rotation rõ.
5. **Lưu metadata tối thiểu**: loại token, client, grant, subject, audience, scope, exp, trạng thái và sender binding khi cần.
6. **Commit token record trước khi trả token**; dùng unique/NX và xử lý lỗi ghi an toàn.
7. **Giữ consistency với client/grant state**, ngăn phát hành khi client disabled hoặc grant revoked.
8. **Dùng TTL đúng**, nhưng luôn so `expires_at` tuyệt đối; không dựa vào cleanup của KV để quyết định active.
9. **Định nghĩa revocation**: DEL, revoked flag, tombstone, epoch và thời gian propagation.
10. **Thiết kế bulk revoke** bằng reverse index hoặc grant/client epoch; tránh full scan production.
11. **Rotation RT nguyên tử**, xử lý concurrent refresh và replay/tombstone.
12. **Bảo vệ storage**: TLS, network ACL, hạn quyền, backup, encryption và log redaction.
13. **Introspection phân biệt lỗi KV** với token missing/expired, không trả active giả.
14. **Resource Server kiểm tra scope/audience/expiry và quyền nghiệp vụ**, không đọc raw KV khi không có hợp đồng.
15. **Cache introspection có TTL giới hạn**, không vượt `exp`, hỗ trợ thu hồi/invalidation phù hợp.
16. **Thiết kế failover/replica consistency**, kiểm thử read-after-write và revocation-to-denial.
17. **Đánh giá Redis eviction và durability** nếu Redis là source of truth; bảo đảm memory headroom.
18. **Kiểm thử restore chống hồi sinh token**, đặc biệt sau revoke/client disabled/security epoch.
19. **Giám sát QPS, latency, memory, expiry, rotation/replay và SLO thu hồi** mà không log raw token.
20. **Tài liệu hóa các trade-off** giữa tốc độ, tính bền vững, độ trễ thu hồi và phạm vi ảnh hưởng khi lỗi.

## 23. Kết luận

**Key-value token store** là một cách lưu metadata và trạng thái hiệu quả cho **opaque access token** trong OAuth 2.0. Mô hình căn bản là **secret ngẫu nhiên từ CSPRNG → khóa tra cứu được bảo vệ → token metadata trong KV → kiểm tra hiệu lực tại Authorization Server → introspection → Resource Server áp dụng audience, scope và quyền nghiệp vụ**.

Một thiết kế an toàn cần hơn thao tác `SET/GET/DEL` nhanh: **không lưu raw bearer token tùy tiện, commit trước khi phát hành, kiểm tra `expires_at` độc lập với TTL, thu hồi có tính nhất quán, refresh token rotation nguyên tử, xử lý cache và failover, ngăn token hồi sinh từ backup và fail closed khi không thể xác minh**. Khi các điều kiện này được thỏa thuận bằng chính sách, triển khai và kiểm thử đầu-cuối, KV store mới trở thành nền tảng tin cậy cho vòng đời opaque token.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 7519 (JWT claims — để đối chiếu với opaque token), RFC 8705 (OAuth 2.0 Mutual-TLS), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), tài liệu chính thức Redis về `SET`, `EXPIRE`, transactions, persistence, eviction và Redis Cluster.
