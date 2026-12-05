# Giới hạn thời gian dùng để chống replay trong hệ thống opaque token

> **Chương:** Replay protection  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách **giới hạn thời gian được phép sử dụng token, bằng chứng sở hữu khóa và request** để giảm nguy cơ **replay attack** trong OAuth 2.0. Phân biệt thời hạn của **opaque access token** với **refresh token**, **DPoP proof**, **server nonce**, **replay cache** và **idempotency record**; biết thiết kế xác minh thời gian, clock skew, introspection caching, revocation, ràng buộc người gửi và khả năng chịu lỗi mà không hiểu sai rằng “token ngắn hạn” đồng nghĩa “token chỉ dùng một lần”.

## 1. Vấn đề: token bị phát lại trong thời gian còn hợp lệ

**Replay attack** xảy ra khi một credential, thông điệp hoặc bằng chứng đã từng hợp lệ bị gửi lại để thực hiện yêu cầu không được mong muốn. Với **Bearer access token**, người có được giá trị token có thể thử trình token tới Resource Server (RS) trong phạm vi hiệu lực và quyền của nó.

Giả sử Authorization Server (AS) cấp opaque access token:

~~~text
issued_at = 09:00:00
expires_at = 09:15:00
scope = orders:read
audience = orders-api
type = Bearer
~~~

Client gửi:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Nếu attacker đánh cắp chuỗi token tại **09:02**, attacker có thể thử gửi cùng token nhiều lần trước **09:15**. Thời hạn 15 phút **giới hạn cửa sổ sử dụng**, nhưng **không ngăn hoàn toàn replay bên trong cửa sổ đó**.

**Cần ghi nhớ ba kết luận:**

1. **Expiration giới hạn thời gian**, không tự giới hạn **số lần** dùng access token.
2. **Short-lived Bearer token** vẫn bị replay được nếu người khác lấy được nó khi còn active.
3. Chống replay hiệu quả thường phải kết hợp **TTL hợp lý, sender constraint, one-time semantics khi phù hợp, revocation, scope/audience và xác minh trạng thái tươi**.

### 1.1. Vì sao opaque token không miễn nhiễm replay?

Một opaque access token thường là chuỗi ngẫu nhiên khó đoán, không mang claims có thể tự giải mã tại RS. Độ ngẫu nhiên cao làm attacker khó **đoán token chưa biết**, nhưng khi đã lấy được **nguyên chuỗi**, attacker không còn phải đoán.

~~~text
Token entropy mạnh    -> chống đoán giá trị token
TLS                    -> bảo vệ trên đường truyền
Expiration             -> giới hạn thời gian còn dùng
Audience + scope       -> giới hạn API và quyền
Sender constraint      -> yêu cầu thêm bằng chứng sở hữu khóa
Revocation             -> vô hiệu hóa trước hạn
Replay detection       -> phát hiện giá trị/proof đã dùng
~~~

Mỗi lớp bảo vệ một rủi ro khác nhau. **Không dùng độ dài token thay thế kiểm tra hạn hoặc chống phát lại.**

### 1.2. “Giới hạn thời gian dùng” nghĩa là gì?

Trong bài này, thuật ngữ gồm nhiều cấp:

- **Cửa sổ hợp lệ của access token:** từ khi token có hiệu lực theo chính sách tới mốc **exp/expires_at**, có thể bị cắt ngắn bởi revocation.
- **Cửa sổ chấp nhận bằng chứng theo request:** ví dụ DPoP proof có thời điểm **iat** và yêu cầu độ mới.
- **Thời hạn server nonce:** server chỉ công nhận nonce trong khoảng, ngữ cảnh hoặc quy tắc đã đặt.
- **Thời hạn lưu trạng thái chống replay:** cache giữ **jti/nonce/request ID đã dùng** đủ lâu để phát hiện trình lại.
- **Cửa sổ idempotency:** hệ thống ghi nhận một thao tác nghiệp vụ đã xử lý, để retry không nhân đôi tác động.

Những loại thời gian này **không bằng nhau** và **không được dùng một biến TTL duy nhất cho tất cả**.

## 2. Phân biệt replay, expiration, revocation và rotation

| Khái niệm | Điều nó làm | Điều nó không tự làm |
|---|---|---|
| **Replay** | Gửi lại token/proof/request đã có | Không nhất thiết là token đã hết hạn |
| **Access token expiration** | Làm token không còn hợp lệ tại mốc thời gian | Không chặn replay trước mốc đó |
| **Revocation** | Vô hiệu hóa token/grant trước hạn theo policy | Không đảm bảo mọi RS biết ngay nếu cache stale |
| **Refresh token rotation** | Thay refresh token đã dùng bằng phiên bản mới, đánh dấu token cũ không còn hợp lệ | Không mặc định làm mọi access token cũ bị revoke |
| **DPoP proof freshness** | Giới hạn độ tuổi/thời điểm bằng chứng ký cho request | Một mình iat không đảm bảo proof chỉ dùng một lần |
| **DPoP jti uniqueness** | Phát hiện proof identifier bị dùng lại trong ngữ cảnh phù hợp | Không thay kiểm tra chữ ký, htm, htu, ath |
| **Sender-constrained token** | Ràng buộc quyền dùng token với khóa/chứng thư | Không cứu được khi cả token và khóa bị chiếm |
| **Idempotency** | Không nhân đôi tác động nghiệp vụ của retry | Không thay xác thực/ủy quyền API |
| **Introspection caching** | Giảm lượt RS hỏi AS | Có thể làm kết quả active/revocation cũ trong TTL |
| **Record TTL** | Quản lý việc giữ/xóa state trong database | Không là bằng chứng token active |

**Replay detection** và **idempotency** có liên hệ nhưng không đồng nhất. Một request hợp lệ được retry do mạng lỗi có thể không phải tấn công, nhưng hệ thống vẫn cần tránh thực hiện thanh toán hai lần.

### 2.1. Token time window khác one-time token

Một access token Bearer thường dùng cho **nhiều HTTP requests** trong vòng đời của nó:

~~~text
AT-1, active từ 09:00 tới 09:15:
  09:01 GET /orders/1
  09:03 GET /orders/2
  09:06 GET /orders/3
  ...
~~~

Việc RS thấy lại **AT-1** không mặc nhiên là replay nguy hiểm; có thể là Client hợp lệ dùng lại access token.

Ngược lại, **authorization code** có quy tắc single-use; một **refresh token đã rotate** cũng không được dùng lần thứ hai trong cơ chế rotation. Với DPoP, **proof jti** phải có tính duy nhất trong phạm vi kiểm tra, dù **access token** có thể được dùng cho nhiều requests với các proof khác nhau.

### 2.2. Các lớp state cần được quản lý độc lập

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Access token + optional proof"| R["Resource Server"]
    R -->|"Introspection token"| A["Authorization Server"]
    A --> T[("Opaque token state")]
    R --> J[("Replay proof cache")]
    R --> I[("Business idempotency store")]
    A --> F[("Refresh token family")]
    R -->|"Quyết định quyền/tác động"| O["Protected API"]
~~~

**Token state**, **proof replay cache** và **business idempotency store** có thể có TTL và mức nhất quán khác nhau. Không đặt chúng thành một cấu trúc rồi dùng chung hạn mà không có mô hình bảo mật.

## 3. Cửa sổ replay của Bearer access token

Giả sử token có lifetime **L** giây, bị lộ tại thời điểm **t_leak**, hết hạn ở **t_exp**.

Cửa sổ còn lại theo expiration:

\[
T_{\text{remaining}} = \max(0,\; t_{\text{exp}} - t_{\text{leak}})
\]

Nếu không có revocation hoặc sender constraint, token có thể bị attacker dùng trong khoảng còn lại, miễn là các điều kiện audience, scope và quyền tài nguyên phù hợp.

### 3.1. Ví dụ

~~~text
09:00  Token AT-1 được cấp, exp=09:15.
09:02  AT-1 bị lộ qua một request log.
09:03  Attacker dùng AT-1 gọi orders-api.
09:04  Attacker lặp lại request.
09:07  Security team phát hiện sự cố.
09:08  AS revoke AT-1.
09:08+ RS mới kiểm tra trạng thái, hoặc cache bị invalidation.
09:15  AT-1 hết hạn dù không có revoke.
~~~

Nếu AS revoke thành công lúc 09:08 nhưng RS còn cache active=true tới 09:08:15, có thể tồn tại **cửa sổ trạng thái cũ**. Thiết kế phải đo và giới hạn độ trễ đó.

### 3.2. Rút ngắn TTL giảm gì?

Với cùng phạm vi quyền và giả định token có thể lộ ngay sau cấp:

| Lifetime ví dụ | Cửa sổ tối đa theo expiration nếu lộ ngay |
|---|---:|
| 1 phút | Gần 1 phút |
| 5 phút | Gần 5 phút |
| 15 phút | Gần 15 phút |
| 60 phút | Gần 60 phút |

**Không có giá trị bắt buộc của OAuth cho mọi ứng dụng.** TTL ngắn giảm một giới hạn thời gian; nó không đảm bảo giảm xác suất token bị lộ, không thu hồi token tức thì và không ngăn attacker đang kiểm soát Client xin token mới.

### 3.3. Không dùng TTL quá ngắn thay thiết kế an toàn

Nếu token chỉ sống 30 giây nhưng:

- Client làm rò token liên tục qua log.
- AS phát token mới không giới hạn scope.
- RS chấp nhận token sai audience.
- Refresh token bị lộ và được dùng không kiểm soát.
- Client không có retry/backoff hoặc single-flight.

thì hệ thống vẫn có thể bị tấn công hoặc thường xuyên quá tải.

**Chọn TTL theo threat model, tác động nếu credential bị lộ, khả năng thu hồi và tải vận hành.**

## 4. Các mốc thời gian trong OAuth cần hiểu đúng

| Trường / giá trị | Nơi xuất hiện | Ý nghĩa |
|---|---|---|
| **issued_at** | State AS, metadata tùy chọn | Token được phát hành lúc nào |
| **expires_at** | State AS | Mốc tuyệt đối token hết hạn |
| **expires_in** | Token endpoint response | Số giây sống được AS thông báo |
| **exp** | Introspection metadata nếu AS trả | Unix epoch seconds token hết hạn |
| **iat** | Introspection metadata tùy chọn; DPoP proof có iat | Thời điểm phát hành token hoặc proof, tùy ngữ cảnh |
| **nbf** | Metadata/token profile tùy chọn | Mốc chưa được sử dụng trước đó |
| **revoked_at** | State AS | Token bị vô hiệu hóa trước hạn khi policy thực thi |
| **DPoP nonce** | AS/RS challenge và proof | Giá trị server cấp để ràng buộc tính mới/ngữ cảnh |
| **jti** | DPoP proof | Định danh proof dùng chống replay |
| **replay_seen_until** | Replay cache nội bộ | Giữ bằng chứng đã thấy đến khi nào |
| **idempotency_expires_at** | Business store | Hết thời hạn lưu kết quả thao tác trùng |

### 4.1. expires_in không phải exp

Ví dụ:

~~~text
now_epoch_seconds = 1893488400
expires_in        = 900
expires_at        = 1893489300
~~~

**expires_in** là khoảng thời gian 900 giây; **exp** là mốc Unix 1893489300. Nếu đưa **exp** vào Redis như TTL tương đối, key có thể tồn tại hàng chục năm. Nếu xem **900** là epoch timestamp, token bị coi hết hạn từ lâu.

### 4.2. Tại đúng mốc exp

~~~text
now < exp      -> chưa hết hạn theo điều kiện thời gian
now >= exp     -> hết hạn theo điều kiện thời gian
~~~

Ví dụ:

~~~text
exp = 1893489300

now = 1893489299 -> còn trước hạn
now = 1893489300 -> đã hết hạn
now = 1893489301 -> đã hết hạn
~~~

Không viết **now <= exp** khi chính sách là hết hạn đúng tại exp. Nếu profile dùng leeway do clock skew, nó phải được kiểm soát và tài liệu hóa; không ngầm mở rộng thời gian token được chấp nhận.

### 4.3. Timezone, epoch và clock precision

- Dùng UTC/Unix epoch để biểu diễn mốc tuyệt đối.
- Mô tả rõ giây, milliseconds và nanoseconds nếu có.
- Đảm bảo kiểu số nguyên và timestamp không overflow.
- Dùng clock sync đáng tin cậy ở AS, RS, database và Gateway.
- Không suy đơn vị bằng cách đếm số chữ số trong giá trị không tin cậy.
- Nếu API dùng Python, Java hay JavaScript, chuẩn hóa conversion một lần tại boundary.

## 5. Luồng xác minh opaque token có hạn thời gian

Một Resource Server nhận Bearer access token rồi kiểm tra trạng thái qua AS.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    participant S as Token state

    C->>R: Bearer opaque access token
    R->>R: Kiểm tra header/định dạng/transport
    R->>A: HTTPS introspection + RS authentication
    A->>S: Tra token digest, status, expires_at
    S-->>A: Metadata và trạng thái
    A->>A: Kiểm tra now < expires_at và policy
    A-->>R: active, exp, scope, aud (khi được phép)
    R->>R: Kiểm tra active, token class, audience, scope, exp
    R->>R: Kiểm tra sender proof nếu có, quyền dữ liệu
    R-->>C: Cho phép hoặc từ chối
~~~

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), một response có thể là:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**active** là trường bắt buộc; **exp, aud, scope** là metadata tùy chọn theo chuẩn nhưng có thể được hợp đồng AS–RS yêu cầu. Một RS có yêu cầu nghiêm ngặt có thể từ chối response thiếu exp hoặc chỉ dựa vào bảo đảm tương đương đã được AS thực thi.

### 5.1. AS không chỉ kiểm tra record tồn tại

~~~python
# KHÔNG ĐỦ:
record = token_store.find(token_digest)
if record:
    return {"active": True}
~~~

Một record có thể:

- Đã hết hạn nhưng cleanup chưa chạy.
- Đã revoked trước exp.
- Có grant/Client không còn được phép.
- Thuộc loại credential khác access token.
- Không được phép tiết lộ hoặc sử dụng bởi RS đang hỏi.

~~~python
# MÃ GIẢ MINH HỌA:
def is_logically_active_access_token(record, now):
    return (
        record is not None
        and record.token_class == "access_token"
        and record.status == "active"
        and now < record.expires_at
        and grant_policy_valid(record)
    )
~~~

Dù hàm trả True, AS và RS vẫn phải kiểm tra **ngữ cảnh caller, audience và scope** theo hợp đồng.

### 5.2. Missing exp không đồng nghĩa token vĩnh viễn

AS có thể không công bố exp trong introspection; không vì thế mà RS tự đặt:

~~~text
exp = now + 24 hours
~~~

RS cần policy rõ: yêu cầu AS cung cấp exp, introspect mới mỗi request hoặc dùng cache rất ngắn dựa trên bảo đảm thời hạn và trạng thái của AS.

### 5.3. TTL bản ghi không quyết định active

~~~text
token expires_at:   09:15:00
token record purge: 09:20:00

09:16:00: record còn, token phải inactive.
~~~

TTL lưu trữ phục vụ dọn dữ liệu/retention; nó **không kéo dài thời gian được dùng**.

## 6. Tại sao token ngắn hạn không phải cơ chế chống replay một lần?

Một Bearer token có **exp=09:15** vẫn có thể được dùng tại:

~~~text
09:01 GET /orders/1
09:02 GET /orders/1
09:03 GET /orders/1
...
~~~

Đây có thể là hành vi bình thường, ví dụ màn hình được tải lại. Nếu RS cấm **mọi token được nhìn thấy lần hai**, phần lớn API OAuth sẽ không hoạt động như thiết kế.

Muốn bảo vệ một thao tác chỉ được xảy ra một lần, cần xác định **đối tượng nào là one-time**:

| Đối tượng | Có thường được dùng lại? | Chống lặp phù hợp |
|---|---|---|
| Bearer access token | Có, trong lifetime | Expiration, scope/aud, sender constraint khi cần |
| Refresh token khi dùng rotation | Không sau lần refresh thành công | State USED, family, reuse detection |
| Authorization code | Không sau khi đổi thành công | Single-use atomic, Client binding, PKCE |
| DPoP proof với jti cụ thể | Không được chấp nhận lặp trong ngữ cảnh bảo vệ | Proof freshness + replay cache |
| Business transfer request | Có thể retry do mạng lỗi, nhưng không nhân đôi tác động | Idempotency key + transaction unique |
| Server nonce | Tùy protocol: có thể dùng một hoặc nhiều lần trong thời gian hợp lệ | Nonce policy + proof jti/one-time state |

**Không chọn “đánh dấu access token đã dùng” làm cách chung để chống replay ở OAuth Resource API** trừ khi kiến trúc thực sự định nghĩa access token là single-use với mọi tác động vận hành đã được đánh giá.

## 7. Giới hạn thời gian dùng ở tầng truyền tải

**TLS/HTTPS** giúp bảo vệ credential khỏi nghe lén và sửa đổi trên đoạn kết nối đã xác minh. Tuy nhiên, một kẻ đã lấy token từ log hoặc endpoint có thể tạo một kết nối TLS mới hợp lệ tới RS.

### 7.1. Ba kết nối quan trọng

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS: token request/response"| A["Authorization Server"]
    C -->|"HTTPS: access token"| R["Resource Server"]
    R -->|"HTTPS + caller authentication: introspection"| A
~~~

Cần bảo vệ:

1. **Client–AS:** Client authentication, authorization code, refresh token và token response.
2. **Client–RS:** Authorization header chứa access token.
3. **RS–AS:** opaque token đang được introspect và credential của RS.

Tắt xác minh chứng thư hoặc chuyển HTTPS về HTTP khi AS lỗi **không phải phương pháp để duy trì khả năng sử dụng token**.

### 7.2. Token trong URL nguy hiểm ngay cả với TLS

Không truyền:

~~~http
GET /orders?access_token=<OPAQUE_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

URL có thể bị ghi trong logs, history, analytics, tracing và link sharing. Với Resource API Bearer, ưu tiên:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_TOKEN>
~~~

Không log Authorization header, token endpoint response hoặc body introspection.

### 7.3. TTL và TLS giải quyết hai câu hỏi

- TLS: **Credential có bị đọc/sửa khi đang truyền không?**
- TTL: **Credential có còn được chấp nhận tại thời điểm này không?**

Nếu token bị lộ trước đó, một kết nối HTTPS mới không ngăn attacker trình lại nó. Muốn giảm replay từ bên không có khóa, xem xét **sender-constrained access token**.

## 8. Sender-constrained token: giảm rủi ro replay khi token bị lộ

**Sender constraint** buộc người gọi chứng minh quyền sở hữu khóa/chứng thư gắn với token. Với OAuth, hai cơ chế nổi bật là:

- **mTLS certificate-bound access token** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)).
- **DPoP-bound access token** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)).

### 8.1. mTLS-bound opaque access token

AS có thể ràng buộc token với chứng thư Client; introspection có thể công bố metadata:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "cnf": {
    "x5t#S256": "CERTIFICATE_THUMBPRINT_BASE64URL"
  }
}
~~~

RS cần xác minh:

1. Token còn active, đúng audience/scope/expiration.
2. Chứng thư Client được trình trên kết nối đã xác thực.
3. Thumbprint chứng thư khớp binding do AS phát hành.

Token bị lấy cắp **nhưng private key/chứng thư tương ứng không bị lộ** sẽ khó được trình hợp lệ từ máy khác.

**Tuy nhiên**, nếu attacker chiếm cả private key hoặc endpoint thực, mTLS binding không giải quyết mọi nguy cơ. Thời hạn token vẫn cần được giới hạn hợp lý.

### 8.2. DPoP-bound opaque access token

DPoP dùng JWT proof ký cho request. Access token vẫn có thể là **opaque reference token**; RS lấy binding key từ metadata AS rồi xác minh proof.

Ví dụ Resource API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

DPoP proof có thông tin như:

~~~json
{
  "jti": "c6e8b5d4-7b13-40f0-8ba9-3e0b7d82b6aa",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<BASE64URL_SHA256_ACCESS_TOKEN>"
}
~~~

**Đây là payload minh họa**; proof thực phải có protected header/JWK thích hợp và được ký. **ath** trong resource request ràng buộc proof với access token bằng hash; không được sao chép giá trị placeholder làm proof thật.

DPoP giúp ngăn người chỉ lấy access token nhưng **không có private key** sử dụng được token trong profile yêu cầu proof. Đồng thời, RS kiểm tra **iat/jti** để chống proof cũ hoặc proof bị dùng lại.

### 8.3. Sender constraint không thay kiểm tra quyền

Một proof ký đúng từ Client vẫn không cho phép:

- Token hết hạn.
- Token đã revoked.
- Token sai audience.
- Scope không đủ.
- Truy cập bản ghi/tenant ngoài quyền.

**Chống replay và authorization là hai điều kiện đồng thời**, không chọn một trong hai.

## 9. DPoP proof có giới hạn thời gian dùng ra sao?

Theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), DPoP proof chứa **iat** (issued at) để server kiểm tra độ mới. Server định nghĩa **cửa sổ chấp nhận hợp lý** và có thể dùng **server-provided nonce** khi cần.

Ví dụ một chính sách nội bộ:

~~~text
server_now = 09:03:00 UTC

DPoP proof accepted iat:
  Không quá 90 giây trong quá khứ.
  Không quá 5 giây trong tương lai.

proof.iat = 09:02:30 -> có thể qua kiểm tra thời gian
proof.iat = 09:00:00 -> quá cũ
proof.iat = 09:04:00 -> quá xa tương lai
~~~

**90 giây và 5 giây chỉ là ví dụ**, không phải cửa sổ bắt buộc theo RFC. Chọn dựa trên clock skew, network latency, khả năng chống replay, chính sách nonce và mức rủi ro API.

### 9.1. Không nhầm iat của proof với exp của token

~~~text
Access token:
  exp = 09:15:00

DPoP proof cho request #1:
  iat = 09:03:00
  jti = proof-1

DPoP proof cho request #2:
  iat = 09:03:10
  jti = proof-2
~~~

Một access token có thể còn 12 phút nhưng proof từ 20 phút trước vẫn phải bị từ chối nếu ngoài cửa sổ.

Ngược lại, proof vừa ký **không thể hồi sinh access token đã hết hạn**.

### 9.2. Vì sao iat một mình chưa đủ?

Attacker có thể phát lại **cùng một proof** nhiều lần trong cửa sổ 90 giây, nếu server chỉ kiểm tra:

~~~text
abs(server_now - proof.iat) <= 90 seconds
~~~

Mọi bản sao vẫn có iat hợp lệ. Vì vậy, cần kiểm tra **jti không được dùng lại** trong phạm vi phù hợp với proof và sender key.

### 9.3. Chọn cửa sổ theo threat model

Cửa sổ chấp nhận dài:

- Dễ tương thích với Client có clock lệch hoặc mạng chậm.
- Nhưng làm proof bị đánh cắp có thêm thời gian để thử replay nếu cache chống replay lỗi.

Cửa sổ ngắn:

- Giới hạn độ tuổi proof.
- Nhưng dễ gây từ chối với đồng hồ lệch, offline queue hoặc request có độ trễ lớn.

Có thể cân nhắc **DPoP server nonce** để giảm phụ thuộc clock của Client và tăng kiểm soát freshness, nhưng vẫn phải thực hiện những kiểm tra khác.

## 10. jti và bộ nhớ phát hiện proof đã dùng

**jti** là identifier của DPoP proof. Một proof được ký đúng nhưng có jti đã được chấp nhận trong ngữ cảnh bảo vệ thì việc gửi lại proof có thể là replay.

Một replay cache khái niệm:

~~~text
proof_key = HMAC(cache_secret,
  key_thumbprint || issuer_or_trust_domain || server_context || jti)

replay_cache.put_if_absent(
  key = proof_key,
  expires_at = proof_acceptance_end
)
~~~

Phải dùng cách ghép dữ liệu **không nhập nhằng**, và thiết kế cache key theo profile DPoP/RS cụ thể. Thông tin như **public key thumbprint, jti, ngữ cảnh issuer/RS và cửa sổ chấp nhận** cần được ràng buộc tin cậy.

### 10.1. Vì sao phải put-if-absent nguyên tử?

Thiết kế sai:

~~~python
if not cache.exists(proof_key):
    cache.put(proof_key, True)
    allow()
~~~

Hai request đồng thời có thể cùng thấy cache miss rồi cả hai được chấp nhận.

Cần một thao tác **atomic insert-if-absent / unique constraint / CAS** ở ranh giới thống nhất:

~~~python
if not cache.atomic_mark_seen_if_absent(
    proof_key, expires_at=replay_window_end
):
    return reject("replayed_dpop_proof")
~~~

**Kiểm tra độ mới + ghi dấu đã dùng phải chống race**. Không coi một mutex trong một process đủ khi nhiều RS instances hoặc regions chia sẻ traffic.

### 10.2. TTL replay cache phải phủ đủ cửa sổ chấp nhận

Ví dụ:

~~~text
Proof iat:             09:00:00
Server accepts proof:  tới 09:01:30 theo policy
First accepted:        09:00:10

Replay-cache expiry phải đủ bảo vệ
tới khi proof không còn được chấp nhận,
không chỉ 5 giây sau lần đầu nhìn thấy.
~~~

Nếu xóa jti sau 5 giây nhưng proof vẫn được phép tới 09:01:30, attacker có thể replay vào 09:00:20.

**Một nguyên tắc:** giữ used-proof marker **ít nhất tới thời điểm proof không còn được chấp nhận theo policy**, cộng biên cần thiết cho phân phối/đồng hồ nếu có. Mỗi implementation phải tính rõ cửa sổ và ngữ cảnh.

### 10.3. Cửa sổ proof khác TTL của access token

Một AT có TTL 15 phút, nhưng DPoP proof chỉ hợp lệ trong vài chục giây đến vài phút tùy chính sách. **Không giữ replay marker mãi bằng TTL AT khi không cần**, cũng không xóa nó trước khi proof hết cửa sổ.

Các TTL nên độc lập:

~~~yaml
token_validation:
  access_token_max_ttl_seconds: 900
  introspection_positive_cache_ttl_seconds: 20

dpop_validation:
  max_proof_age_seconds: 90
  allowed_future_skew_seconds: 5
  used_proof_marker_ttl_policy: "until_not_acceptable"
~~~

Cấu hình này chỉ minh họa ý tưởng, **không phải schema chuẩn của một framework**.

### 10.4. Dữ liệu replay state phải đáng tin

- Marker không cần chứa raw DPoP JWT hay access token.
- Hạn chế quyền đọc/ghi/xóa state.
- Không cho phép Client chỉ định khóa cache, TTL hoặc namespace.
- Giới hạn số proof được gửi để tránh memory exhaustion.
- Nếu cache hết chỗ hoặc không ghi được marker bắt buộc, phải có chính sách **không chấp nhận proof chưa được bảo vệ chống replay**, thay vì bỏ kiểm tra.

## 11. DPoP: các kiểm tra không được bỏ sót

Một quy trình xác minh DPoP tại RS không thể chỉ hỏi “jti mới hay cũ?”. Cần ít nhất những nhóm kiểm tra phù hợp profile:

| Điều kiện | Mục tiêu bảo vệ |
|---|---|
| **Chữ ký proof JWT hợp lệ** | Bằng chứng thực sự do chủ private key tạo |
| **Public key/JWK header hợp lệ** | Không chấp nhận thuật toán/key không được phép |
| **typ / JWT profile đúng** | Không nhầm JWT khác thành DPoP proof |
| **htm = HTTP method thực** | Proof của GET không dùng để thực hiện POST |
| **htu khớp target URI** | Proof dành cho endpoint đích, không dùng sai nơi |
| **iat trong cửa sổ** | Proof không quá cũ hoặc quá xa tương lai |
| **jti chưa dùng lại** | Chống replay cùng proof |
| **ath đúng với access token** | Proof không bị gắn sang access token khác |
| **Key binding cnf.jkt** | Key của proof khớp access token đã cấp |
| **nonce nếu server yêu cầu** | Bảo vệ tính mới/ngữ cảnh theo nonce policy |
| **Token active/exp/aud/scope** | Kiểm tra quyền OAuth độc lập |
| **Domain authorization** | Chủ thể được phép thực hiện thao tác với đối tượng |

### 11.1. htu và URL ở phía sau Gateway

DPoP **htu** biểu diễn HTTP target URI **không gồm query và fragment** theo cơ chế RFC 9449. Nếu RS ở sau API Gateway, backend có thể thấy:

~~~text
External: https://api.example.vn/orders/123
Internal: http://orders-service:8080/orders/123
~~~

Nếu backend so proof với URL nội bộ thay vì URI bên ngoài đã được xác thực tại boundary, có thể từ chối sai hoặc mở đường xác minh nhầm.

**Nguồn xác định external URI phải đáng tin**, không chỉ dùng Host/X-Forwarded-* do Client tự khai. Gateway và backend cần thống nhất nơi xác minh DPoP proof và bảo vệ forwarded headers.

### 11.2. htm và request method

Nếu proof được ký cho:

~~~text
htm = GET
htu = https://api.example.vn/orders/123
~~~

nó không được dùng để:

~~~text
POST https://api.example.vn/orders/123/cancel
~~~

Ngay cả khi access token có scope rộng, **proof không phù hợp request phải bị từ chối**.

### 11.3. ath và opaque access token

Trong Resource Request dùng DPoP access token, **ath** là Base64url encoding của SHA-256 hash của access token được trình.

~~~text
ath = BASE64URL(SHA256(ASCII(access_token_value)))
~~~

Hash ở đây dùng để liên kết proof với **token cụ thể**, không phải để RS “giải mã” opaque token. RS vẫn introspect token để lấy active, scope, audience, exp và binding metadata.

### 11.4. Không hạ cấp DPoP thành Bearer

Một token được cấp **ràng buộc DPoP** nhưng proof thiếu/sai không nên được RS tự xử lý như Bearer token chỉ vì introspection trả active=true.

**Sender binding là điều kiện xác thực bắt buộc của token được ràng buộc**, không phải tùy chọn có thể bỏ qua khi proof validation bị lỗi.

## 12. Nonce của server: dùng thời gian thế nào?

**Server nonce** là giá trị do AS hoặc RS phát hành để Client đưa vào proof kế tiếp theo yêu cầu. Với DPoP, nonce cho phép server áp chính sách freshness do chính server kiểm soát.

### 12.1. Minh họa trao đổi

~~~mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant R as Resource Server
    C->>R: Request DPoP proof thiếu nonce cần thiết
    R-->>C: DPoP-Nonce + lỗi/challenge phù hợp
    C->>C: Tạo proof mới: htm, htu, iat, jti, ath, nonce
    C->>R: Request với proof mới và nonce
    R->>R: Kiểm tra chữ ký, binding, nonce, iat, jti
    R-->>C: Kết quả nếu được phép
~~~

**Dạng response và lỗi chính xác phải tuân RFC 9449 cùng loại endpoint**. Ví dụ sequence chỉ nhấn mạnh challenge/response.

### 12.2. Nonce phải được quản lý có chính sách

Một thiết kế nonce cần quyết định:

- Nonce được tạo ngẫu nhiên hay bằng cấu trúc được xác thực?
- Có ràng buộc server/trust domain, Client/key hoặc thời gian không?
- Hạn chấp nhận là bao lâu?
- Nonce có được dùng cho nhiều proof khác nhau hay chỉ một proof?
- Cần lưu server state hay dùng nonce có kiểm tra bằng mật mã?
- Khi rotate nonce, cần chấp nhận đồng thời mấy thế hệ để tránh lỗi do race?
- Từ chối nonce sai và trả challenge mới thế nào?

**Nonce không tự đồng nghĩa one-time use**. Một số profile có thể chấp nhận nonce dùng cho nhiều requests trong một khoảng thời gian; **jti uniqueness** vẫn cần thiết để ngăn replay cùng proof.

### 12.3. Nonce và clock skew

Server nonce có thể giúp giảm phụ thuộc vào đồng hồ chính xác của Client, theo cách RFC 9449 mô tả. Nhưng nếu hệ thống vẫn kiểm tra iat bằng cửa sổ thời gian, phải áp chính sách clock tương ứng.

**Không cho phép iat bất kỳ chỉ vì nonce có mặt**, trừ khi đã có profile xác minh server-controlled freshness phù hợp và được triển khai đúng.

### 12.4. Không trộn nonce giữa endpoint

Nonce do **AS** cấp cho token endpoint và nonce do **RS** cấp cho Resource API có thể thuộc các miền tin cậy khác nhau.

Không mặc định nonce được cấp từ một endpoint sẽ hợp lệ cho mọi endpoint, host hoặc tenant. Cấu hình Client phải theo dõi ngữ cảnh challenge thay vì chỉ giữ một nonce toàn cục.

## 13. Giới hạn thời gian của refresh token rotation

Một **refresh token** thường tồn tại lâu hơn access token và được dùng tại AS token endpoint để xin access token mới. Nếu triển khai **refresh token rotation**:

~~~text
R1 ACTIVE
  -> Client refresh thành công
  -> R1 USED
  -> AS cấp R2 ACTIVE

Client hoặc attacker dùng lại R1:
  -> AS phát hiện token đã USED
  -> từ chối và áp chính sách reuse detection
~~~

### 13.1. Thời hạn chỉ là một điều kiện

Một refresh token còn trước exp vẫn có thể bị từ chối vì:

- Đã được dùng/rotate.
- Grant bị thu hồi.
- Family bị invalidated.
- Client không khớp.
- Sender constraint sai.
- Idle timeout hoặc absolute family cap đã qua.

**Không kiểm tra refresh token chỉ bằng exp hoặc record TTL.**

### 13.2. Giới hạn inactivity và absolute family lifetime

Một chính sách minh họa:

~~~text
Access token lifetime:        15 phút
Refresh token idle timeout:   7 ngày
Refresh family absolute cap:  30 ngày
~~~

Rotation liên tục **không được tự kéo dài family vượt absolute cap** nếu chính sách đã đặt trần. Thời hạn idle có thể được cập nhật khi refresh hợp lệ, nhưng luôn phải xét hạn tuyệt đối và quyền grant.

### 13.3. Reuse detection phải được bảo vệ khỏi race

Hai requests dùng R1 gần đồng thời:

~~~text
Request A reads R1 ACTIVE
Request B reads R1 ACTIVE
A creates R2-A
B creates R2-B
~~~

Nếu AS không dùng transaction/CAS/locking nhất quán, cả hai có thể tạo token hợp lệ độc lập. **Rotation phải có thao tác tiêu thụ R1 một lần, nguyên tử trên cùng family state**.

### 13.4. Token cũ đã USED có thể cần được giữ

Nếu AS xóa hẳn record của R1 ngay, một lần trình lại R1 chỉ còn là lookup miss; AS có thể mất thông tin nó đã từng thuộc family nào.

Để phát hiện reuse, cần lineage hoặc tombstone **đủ lâu theo replay-detection policy**, khác với TTL của access token.

## 14. Giới hạn thời gian không thay one-time authorization code

**Authorization code** trong Authorization Code Flow được cấp với thời hạn ngắn và chỉ được đổi một lần tại token endpoint.

Một code có thể:

~~~text
issued_at = 09:00:00
expires_at = 09:02:00
state = UNUSED
~~~

Request A đổi code thành công lúc 09:00:10 → code trở thành **USED**. Request B dùng lại lúc 09:00:11 phải bị từ chối, dù chưa tới expires_at.

Cần kiểm tra:

- Client ID và redirect URI binding.
- PKCE verifier/challenge khi áp dụng.
- Code TTL/expiration.
- Single-use atomically.
- Reuse response theo profile.
- Không log code trong hệ thống.

**Short code lifetime không thay atomic single-use.** Đây là một trường hợp replay protection khác với access token Bearer bình thường.

## 15. Idempotency bảo vệ thao tác nghiệp vụ khỏi retry trùng

Giả sử access token còn hợp lệ và Client thực hiện chuyển tiền:

~~~http
POST /payments/transfer HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Idempotency-Key: transfer-req-7f2e
Content-Type: application/json

{"to":"account-b","amount":500000,"currency":"VND"}
~~~

Nếu Client không nhận response, nó có thể retry cùng request. Không có idempotency, hệ thống có nguy cơ **thực hiện giao dịch hai lần**, dù token và TLS đều đúng.

### 15.1. Phân biệt idempotency với chống replay credential

- **Token replay:** kẻ khác dùng lại access token hoặc proof để tự gửi yêu cầu.
- **Business replay:** cùng hành động nghiệp vụ bị lặp, có thể từ Client hợp lệ do retry.
- **Idempotency:** API nhận diện cùng thao tác đã xử lý và không nhân đôi side effect.

**Cần cả authorization và idempotency**, không dùng idempotency key thay Bearer/DPoP proof.

### 15.2. Idempotency record nên gắn với ngữ cảnh

Một cấu trúc minh họa:

~~~yaml
idempotency_record:
  key: "transfer-req-7f2e"
  actor_or_client_id: "user-42"
  tenant_id: "tenant-a"
  operation: "POST /payments/transfer"
  normalized_request_digest: "<SHA256_OF_CANONICAL_REQUEST>"
  status: "completed"
  result_reference: "transfer-9842"
  first_seen_at: "2030-01-01T09:03:00Z"
  expires_at: "2030-01-02T09:03:00Z"
~~~

**Không dùng một Idempotency-Key do Client khai làm quyền truy cập một kết quả của chủ thể khác**. Server phải ràng buộc key với Client, principal/tenant, endpoint, nội dung/semantics của request và chính sách quyền.

### 15.3. Atomic business commit

Cần đảm bảo:

~~~text
Nếu chưa có operation key:
  Ghi nhận operation và thực hiện nghiệp vụ atomically
  Lưu kết quả/dấu vết hoàn thành

Nếu đã có key với cùng nội dung và cùng security context:
  Trả kết quả đã xử lý hoặc trạng thái đã biết
  KHÔNG tạo side effect thứ hai

Nếu key đã dùng với payload khác:
  Từ chối conflict
~~~

Thao tác cụ thể phụ thuộc database, queue và giao thức API. **Chỉ cache response HTTP trong memory của một instance không đủ** nếu backend nhiều node hoặc có crash.

### 15.4. TTL idempotency không phải TTL DPoP

Một giao dịch thanh toán có thể cần giữ dấu vết trùng lâu hơn cửa sổ chấp nhận DPoP proof. Nếu idempotency record bị xóa quá sớm, một request được retry hợp lệ sau mất kết nối có thể lặp tác động.

**Chọn idempotency retention theo thời gian retry và bất biến nghiệp vụ**, không theo access token TTL hoặc jti cache TTL.

## 16. Request dài, streaming và thời điểm kiểm tra hạn

Một request có thể bắt đầu khi token còn hạn, nhưng kết thúc sau exp.

~~~text
09:14:50  Client bắt đầu upload; token exp=09:15.
09:14:51  RS xác minh token active.
09:15:30  Upload hoàn tất.
09:15:31  Backend chuẩn bị commit dữ liệu.
~~~

Cần định nghĩa **kiểm tra quyền tại thời điểm nào**:

1. **Khi bắt đầu request:** phù hợp một số API xử lý nhanh.
2. **Trước hành động có side effect lớn:** recheck quyền/phiên/điều kiện khi cần.
3. **Định kỳ trong streaming/WebSocket:** yêu cầu reauthentication hoặc ngắt phiên theo policy.
4. **Khi job chạy nền:** không coi access token được kiểm tra lúc tạo job là giấy phép vô thời hạn.

### 16.1. Không áp một quy tắc cho mọi request

Việc “token hết hạn ở giữa request” không có một cách xử lý duy nhất do OAuth 2.0 áp đặt cho mọi Resource API.

Một API đọc ngắn có thể xác minh đầu request; giao dịch tài chính có thể yêu cầu kiểm tra trạng thái trước commit và kiểm soát idempotency; stream dài có thể cần cơ chế refresh/reauthorize được định nghĩa rõ.

**Policy phải tường minh và kiểm thử được**, không tự suy rằng exp chỉ có ý nghĩa lúc TCP connection bắt đầu.

### 16.2. Không để long-running job dùng một Bearer token mãi

Một batch chạy nhiều giờ không nhất thiết cần access token sống nhiều giờ:

~~~text
Scheduler/client identity
  -> xin access token ngắn hạn đúng audience/scope
  -> thực hiện phần công việc được phép
  -> xin token mới khi cần theo grant hợp lệ
  -> dừng khi grant bị thu hồi hoặc policy không cho phép
~~~

Đối với hệ thống cần đại diện người dùng, việc xin mới token phải giữ đúng quyền ủy quyền và actor/subject; không tự chuyển sang client_credentials với quyền rộng hơn nếu hành động cần delegated permission.

## 17. Clock skew và giới hạn sai lệch thời gian

Các server không phải lúc nào có đồng hồ giống hệt. **Clock skew** có thể khiến RS từ chối token/proof quá sớm hoặc chấp nhận muộn.

### 17.1. Ba loại clock

~~~text
Authorization Server clock -> issued_at / expires_at
Resource Server clock      -> kiểm tra now < exp, proof.iat
Client clock               -> tạo DPoP proof.iat và refresh schedule
~~~

Bên cạnh đó, database/Redis có thể có clock cho TTL riêng. **Không nhất thiết mọi đồng hồ có cùng độ chính xác**.

### 17.2. Leeway cần kiểm soát

Ví dụ chính sách proof:

~~~text
now - proof.iat <= max_age_seconds
proof.iat - now <= max_future_skew_seconds
~~~

Trong triển khai thực tế, cần xác định **biên bao gồm/không bao gồm**, kiểu dữ liệu, giới hạn range và behavior tại chính mốc biên.

Với access token exp, một leeway dương sau exp sẽ mở rộng cửa sổ token có thể được chấp nhận. Nếu áp dụng, phải có lý do, giới hạn cụ thể và hiểu nguy cơ replay tăng.

### 17.3. Đừng tự tăng leeway khi gặp lỗi

Thiết kế nguy hiểm:

~~~text
DPoP iat quá cũ?
  -> tăng max_age từ 90 giây lên 1 giờ.

Access token hết hạn?
  -> cho phép thêm 10 phút để tránh lỗi người dùng.
~~~

Tăng cửa sổ mà không đánh giá rủi ro làm suy yếu replay protection. Cần khắc phục clock sync, latency, request queueing hoặc khả năng Client tạo proof mới.

### 17.4. Seconds, milliseconds và integer overflow

~~~text
proof.iat_seconds = 1893488460
client_now_ms     = 1893488460000
~~~

Nếu so trực tiếp 1893488460000 với 1893488460, kết quả sai nghiêm trọng. Normalize theo schema, từ chối kiểu dữ liệu không hợp lệ và dùng integer đủ rộng.

## 18. Chọn thời gian chấp nhận DPoP proof theo chính sách

Không nên chọn “một phút” chỉ vì dễ nhớ. Hãy xét:

- Độ chính xác đồng hồ Client/RS/AS.
- Độ trễ mạng và queue ở edge/RS.
- Tần suất request và khả năng sinh proof mới.
- Có hay không server nonce.
- Khả năng duy trì replay cache **nguyên tử trên mọi RS instance**.
- Mức nhạy cảm của scope/resource.
- Rủi ro proof bị lộ từ Client hoặc logger.
- Quy tắc retry và hành vi Client khi request không nhận response.

### 18.1. Ví dụ ma trận chính sách

| Profile minh họa | Cửa sổ proof iat | Thời gian tương lai cho phép | Mục tiêu |
|---|---:|---:|---|
| API nội bộ latency thấp | 60 giây | 5 giây | Freshness cao, đồng hồ được quản lý tốt |
| API công khai đa vùng | 120 giây | 10 giây | Chịu skew/latency trong phạm vi đã đo |
| API nhạy cảm có nonce | Theo nonce và profile | Theo policy | Server kiểm soát tính mới chặt hơn |
| Mobile ở mạng chập chờn | Xác định từ telemetry | Theo policy | Tránh proof quá cũ từ offline queue |

**Tất cả con số chỉ là ứng viên ví dụ**, không phải yêu cầu RFC hoặc khuyến nghị dùng nguyên trạng. Nếu proof quá cũ, Client có thể tạo proof mới khi thực hiện request mới; đừng gửi proof ký sẵn nằm trong hàng đợi quá lâu.

### 18.2. Cửa sổ ngắn nhưng cache replay lỗi vẫn nguy hiểm

Giả sử proof hợp lệ 60 giây mà RS lưu jti marker chỉ 5 giây. Attacker vẫn có thể replay trước khi proof hết thời hạn.

Ngược lại, cache marker đủ lâu nhưng không được chia sẻ giữa hai RS instances vẫn có thể cho cùng proof qua hai node khác nhau.

**Độ mới và phát hiện đã dùng phải cùng đúng.**

## 19. Pseudocode xác minh opaque DPoP token có time/replay protection

Đây là pseudocode nhằm làm rõ thứ tự các điều kiện, **không phải mã production hay OAuth library hoàn chỉnh**.

~~~python
def validate_dpop_request(request, now_epoch_seconds):
    # HTTPS, trusted route/external URI đã được xác lập.
    if not trusted_https_context(request):
        return reject(400, "secure_transport_required")

    token = parse_dpop_authorization_token(request)
    proof_jwt = parse_single_dpop_header(request)

    if token is None or proof_jwt is None:
        return reject(401, "invalid_token")

    # Không tự coi bearer token là DPoP-bound token.
    info = trusted_as_introspection_or_valid_cache(token)
    if info.is_infrastructure_error:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audience(info.get("aud")):
        return reject(401, "invalid_token")

    # Xác minh profile và chữ ký proof JWT, key/JWK và protected header.
    proof, public_key_thumbprint = verify_dpop_jwt_signature_and_header(
        proof_jwt
    )
    if proof is None:
        return reject(401, "invalid_dpop_proof")

    if public_key_thumbprint != verified_cnf_jkt(info):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htm") != trusted_http_method(request):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htu") != trusted_external_uri_without_query_fragment(request):
        return reject(401, "invalid_dpop_proof")

    if not valid_access_token_hash_binding(proof.get("ath"), token):
        return reject(401, "invalid_dpop_proof")

    iat = proof.get("iat")
    if type(iat) is not int:
        return reject(401, "invalid_dpop_proof")

    max_age = 90
    allowed_future_skew = 5
    if iat < now_epoch_seconds - max_age:
        return reject(401, "invalid_dpop_proof")
    if iat > now_epoch_seconds + allowed_future_skew:
        return reject(401, "invalid_dpop_proof")

    if not valid_server_nonce_if_required(proof, request):
        return challenge_with_dpop_nonce()

    if not valid_bounded_jti(proof.get("jti")):
        return reject(401, "invalid_dpop_proof")

    replay_key = make_secure_replay_key(
        public_key_thumbprint,
        proof["jti"],
        trusted_resource_context(request),
    )
    replay_expiration = determine_end_of_proof_acceptance(
        iat=iat,
        now=now_epoch_seconds,
        max_age=max_age,
        allowed_future_skew=allowed_future_skew,
        nonce_policy=trusted_nonce_policy(),
    )

    try:
        first_use = replay_store.put_if_absent_atomically(
            replay_key, expires_at=replay_expiration
        )
    except ReplayStoreUnavailable:
        return reject(503, "proof_validation_unavailable")

    if not first_use:
        return reject(401, "replayed_dpop_proof")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    return authorize_order_and_respond(request, trusted_principal(info))
~~~

**Các lưu ý bắt buộc khi chuyển thành production code:**

- Đoạn mã chọn **policy require exp và aud** dù RFC 7662 cho phép thiếu metadata đó.
- **iat** của proof có thể được bảo vệ theo policy nonce khác; ví dụ minh họa một chính sách độ mới bằng thời gian.
- DPoP cần xác minh đầy đủ JWT profile, signing algorithm, public JWK, key binding và trường hợp challenge theo RFC 9449.
- **htm/htu** phải lấy từ request đáng tin, đặc biệt khi có Gateway/rewrite/proxy.
- **ath** bắt buộc đúng theo ngữ cảnh Resource Request trình DPoP access token.
- Replay key và expiration cần bao phủ chính xác ngữ cảnh kiểm tra proof; không tự ghép chuỗi dễ collision.
- Marker có thể được ghi sau khi xác minh cryptographic/structural hợp lệ để giảm DoS; quyết định nào cần atomic và thứ tự side effect phải được thiết kế theo policy.
- **Bất kỳ lỗi replay store bắt buộc nào cũng không được biến thành “tạm bỏ kiểm tra jti”**.
- DPoP không thay thế **business idempotency**. Request có proof mới vẫn có thể lặp hành động nghiệp vụ nếu không có kiểm soát riêng.

## 20. Pseudocode AS phát hành opaque access token ngắn hạn

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = authenticate_and_validate_grant(request)

    scopes, audiences = authorize_scope_and_resource(
        client=client,
        grant=grant,
        requested_scopes=request.scopes,
        requested_resources=request.resources,
    )

    lifetime_seconds = choose_lifetime_by_risk(
        client=client,
        grant=grant,
        scopes=scopes,
        audiences=audiences,
    )
    if lifetime_seconds <= 0:
        return oauth_error("invalid_request")

    # Token random không thay thế expiration, revocation và sender binding.
    raw_token = csprng_opaque_token(entropy_bits=256)
    token_digest = protected_lookup_digest(raw_token)

    token_record = {
        "digest": token_digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "scopes": scopes,
        "audiences": audiences,
        "issued_at": now_epoch_seconds,
        "expires_at": now_epoch_seconds + lifetime_seconds,
        "status": "active",
        "sender_binding": grant.sender_binding_if_any,
    }

    # Ghi đủ nhất quán trước khi trả token, có thời hạn lưu record riêng.
    token_store.insert_atomically(token_record)

    return oauth_token_response(
        access_token=raw_token,
        token_type=grant.token_type,
        expires_in=lifetime_seconds,
        no_store=True,
    )
~~~

**Token TTL do AS quyết định**, không lấy expires_in tùy ý do Client khai. Nếu token ràng buộc mTLS/DPoP, AS phải thật sự ghi binding vào state và RS phải xác minh proof; không chỉ thêm một cờ “sender_bound=true”.

### 20.1. Một token mới không tự gia hạn token cũ

Khi Client refresh và nhận AT-B, AT-A vẫn có mốc exp/trạng thái riêng. Nó có thể còn active tới exp hoặc bị revoke theo policy.

**Không coi phát hành token mới là bảo đảm token cũ đã hết quyền** trừ khi AS thực thi chính sách thay thế/revoke rõ ràng.

## 21. Replay cache phân tán: consistency quan trọng hơn chỉ số TTL

Một hệ thống nhiều Resource Servers:

~~~text
                  +--> RS node A --+
Client / Attacker -+                +--> Shared replay state
                  +--> RS node B --+
~~~

Giả sử cùng DPoP proof được gửi đồng thời đến A và B.

Nếu mỗi node chỉ có in-memory cache:

~~~text
Node A: jti chưa thấy -> chấp nhận
Node B: jti chưa thấy -> chấp nhận
~~~

Đây là lỗi chống replay. Cần một cơ chế lưu trạng thái phù hợp với phạm vi proof được phép sử dụng.

### 21.1. Các lựa chọn kiến trúc

- **Shared atomic cache** với insert-if-absent và expiration.
- **Database unique constraint** theo proof key/acceptance window khi phù hợp tải.
- **Partition/affinity** đưa cùng key tới một authority xác minh, nếu routing và failover có bảo đảm.
- **Nonce/replay state service** chuyên biệt khi yêu cầu phân phối nhiều region hoặc trust domain.

Không có giải pháp miễn phí giữa consistency, availability, latency và chi phí. Đặc biệt **multi-region eventual consistency** không tự bảo đảm một jti chỉ được chấp nhận một lần.

### 21.2. Race trong lưu marker

~~~mermaid
sequenceDiagram
    participant X as Attacker/Client
    participant A as RS A
    participant B as RS B
    participant S as Atomic Replay Store
    X->>A: DPoP proof jti=J1
    X->>B: DPoP proof jti=J1
    A->>S: put_if_absent(J1)
    B->>S: put_if_absent(J1)
    S-->>A: inserted=true
    S-->>B: inserted=false
    A-->>X: Có thể tiếp tục xét quyền
    B-->>X: Từ chối proof replay
~~~

Nếu hai node dùng store độc lập mà không có single authority hoặc cơ chế đồng bộ phù hợp, cả hai có thể nhận inserted=true.

### 21.3. TTL key và eviction

Không nhầm:

- **Expiration:** xóa marker khi đã qua replay acceptance window.
- **Eviction:** store xóa marker sớm vì thiếu bộ nhớ.
- **Outage:** không đọc/ghi được marker.
- **Replication lag:** node khác chưa thấy marker.

Nếu eviction xóa marker trước hạn, proof cũ có thể được chấp nhận lần hai. Cần capacity planning, memory policy và giám sát không để replay state bị mất âm thầm.

### 21.4. AS và RS replay cache khác nhau

DPoP proof dùng tại **token endpoint** và tại **Resource Server** có ngữ cảnh khác nhau. AS và RS có thể có replay store riêng, nhưng mỗi store phải bao phủ đầy đủ phạm vi của các endpoints mình bảo vệ.

Không mặc định một record jti tại orders-api có thể được dùng như bằng chứng cho payments-api hoặc ngược lại; phải thiết kế namespace và trust domain đúng.

## 22. Revocation và độ trễ của introspection cache

Opaque access token có lợi thế AS có thể cập nhật trạng thái trước expiration. Nhưng RS có thể cache introspection để giảm độ trễ.

### 22.1. Timeline

~~~text
09:00:00  AS cấp AT-1, exp=09:15:00.
09:04:55  RS introspect AT-1: active=true.
09:04:55  RS cache active trong tối đa 20 giây.
09:05:00  AS revoke AT-1.
09:05:01  Một request tới RS có thể còn được cache cho qua.
09:05:15  Cache hết TTL, RS introspect lại.
09:05:15  AS trả active=false, RS từ chối.
~~~

Đây là ví dụ; độ trễ thực phụ thuộc lúc cache được tạo, replica và cơ chế invalidation.

### 22.2. Công thức TTL cache tích cực

Khi introspection trả exp:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_by_resource_policy,
        remaining - clock_safety_margin
    )
)
~~~

**Không cache active=true vượt exp**. Trên mỗi cache hit, vẫn phải kiểm tra thời gian hiện tại và các yêu cầu scope/audience/tenant của request.

### 22.3. Cache theo đúng ngữ cảnh

Một cache key khái niệm:

~~~text
HMAC(cache_secret, raw_access_token)
+ trusted_issuer_id
+ resource_server_audience
+ tenant_or_policy_context
~~~

Phải ghép các phần không nhập nhằng. Kết quả active=true cho **orders-api** không phải bằng chứng token được dùng ở **payments-api**.

### 22.4. Introspection cache không thay replay cache

- **Introspection cache:** nhớ token active/metadata.
- **Replay cache:** nhớ DPoP proof jti đã chấp nhận.
- **Idempotency store:** nhớ thao tác nghiệp vụ đã được xử lý.

Một token có thể được introspection cache hit hợp lệ nhưng DPoP proof lại đã bị dùng; **RS vẫn phải từ chối proof replay**.

## 23. Khi AS hoặc replay store không khả dụng

Các lỗi cần phân loại:

| Lỗi | Hệ thống biết gì? | Xử lý an toàn |
|---|---|---|
| **AS trả active=false** | Token không được AS xác nhận active | RS từ chối |
| **AS trả active=true có đủ metadata** | Có dữ liệu để xét quyền | RS kiểm tra exp/aud/scope/sender |
| **Introspection timeout / 5xx** | Không có kết luận mới | Cache đã xác minh còn hạn theo policy hoặc fail closed |
| **RS credential introspection sai** | Caller RS không được xác thực/cho phép | Sửa cấu hình, không coi token user expired |
| **TLS chứng thư AS sai** | Không tin được endpoint | Không gửi token/credential, fail closed |
| **Replay store không ghi được marker** | Không chứng minh proof chưa dùng trong phạm vi cần | Không bypass chống replay |
| **Replay marker đã tồn tại** | Proof jti đã được chấp nhận trong ngữ cảnh | Từ chối proof |
| **Business store không thể ghi idempotency** | Không đảm bảo side effect chỉ xảy ra một lần | Không thực thi thao tác nhạy cảm không kiểm soát |

### 23.1. Fail closed không đồng nghĩa 401 cho mọi lỗi

Một lỗi hạ tầng có thể dẫn tới:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

Trái lại, token thật sự không được chấp nhận tại Resource API có thể dẫn tới:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Đối với DPoP, mã lỗi và WWW-Authenticate challenge có quy tắc riêng theo RFC 9449; không tự áp Bearer scheme cho mọi DPoP error.

**Điều cốt lõi:** không cấp quyền khi thiếu bằng chứng hợp lệ, đồng thời phân biệt lỗi chính sách/credential với lỗi upstream.

### 23.2. Bảo vệ chống DoS

Một attacker có thể gửi hàng triệu token/proof giả để làm đầy replay store. Hệ thống nên:

- Kiểm tra cấu trúc/kích thước trước khi lưu state.
- Xác minh chữ ký và các điều kiện cần trước khi ghi marker tốn tài nguyên.
- Giới hạn rate theo client/key/nguồn phù hợp.
- Giới hạn kích thước jti, iat, JWT header và payload.
- Đặt TTL marker có giới hạn trên.
- Giám sát throughput, memory và quota.

Không bỏ qua replay protection để giải quyết DoS; cần thiết kế capacity và admission control phù hợp.

## 24. Ví dụ tổng hợp: opaque DPoP token cho API thanh toán

### 24.1. Bối cảnh

~~~text
AS:                  https://auth.example.vn
RS:                  payments-api
Client:              payment-web
Access token format: opaque reference
Access token TTL:    5 phút (ví dụ)
Token type:          DPoP-bound
Required scope:      payments:initiate
Replay policy:       kiểm tra iat + jti + nonce khi yêu cầu
Business policy:     idempotency theo transfer operation
~~~

### 24.2. Client xin token

AS xác thực Client/grant theo profile; Client trình proof để AS gắn key tương ứng với access token được phát hành. AS lưu metadata:

~~~yaml
opaque_token_state:
  lookup_key: "<HMAC_TOKEN_DIGEST>"
  client_id: "payment-web"
  aud: ["payments-api"]
  scope: "payments:initiate"
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:05:00Z"
  status: "active"
  cnf:
    jkt: "<PUBLIC_KEY_JWK_THUMBPRINT>"
~~~

### 24.3. Client gọi API lần đầu

~~~http
POST /payments/transfer HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JTI_A>
Idempotency-Key: business-transfer-9842
Content-Type: application/json

{"to":"account-42","amount":500000,"currency":"VND"}
~~~

RS:

1. Xác thực token qua AS/introspection và policy.
2. Kiểm tra token còn thời gian, đúng audience, scope.
3. Xác minh DPoP proof signature, htm/htu, ath, key binding.
4. Kiểm tra iat/jti/nonce theo policy.
5. Ghi jti đã dùng bằng cơ chế atomic.
6. Kiểm tra quyền đối tượng, tenant và quy tắc tài chính.
7. Ghi idempotency/side effect nguyên tử.

### 24.4. Attacker phát lại y nguyên

Attacker gửi lại cùng token và **cùng proof JTI_A**:

~~~text
Token exp chưa tới:            CÓ
DPoP proof iat vẫn trong hạn: CÓ
Proof signature đúng:          CÓ
JTI_A đã được ghi trong cache: CÓ

=> RS từ chối proof replay.
~~~

**Dấu thời gian đơn độc chưa đủ**; chính marker jti đã dùng giúp phát hiện replay cùng proof trong cửa sổ.

### 24.5. Client retry hợp lệ sau timeout

Client tạo DPoP proof **mới** với jti khác để retry. Khi đó:

- Proof mới có thể hợp lệ về mặt mật mã.
- Token vẫn còn active và có quyền.
- Nhưng giao dịch **business-transfer-9842** đã hoàn tất lần đầu.

**Idempotency** đảm bảo không chuyển tiền lần hai và trả kết quả/trạng thái theo hợp đồng. **Một DPoP proof mới không chứng minh đây là giao dịch mới**.

### 24.6. Token hết hạn sau đó

Tại **09:05:00**, token bị từ chối theo expiration dù Client tạo proof mới, jti chưa dùng và nonce đúng. Muốn tiếp tục, Client phải xin access token mới theo grant hợp lệ.

## 25. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| **TTL ngắn = token one-time** | Bỏ qua replay trong lifetime | Phân biệt Bearer reuse với one-time proof/credential |
| **Chỉ kiểm tra access token còn tồn tại** | Token expired/revoked vẫn active | Logical exp + status/grant policy |
| **Introspection cache TTL bằng lifetime** | Revocation được thấy quá chậm | TTL bounded theo exp và revocation budget |
| **Chỉ kiểm tra DPoP iat, bỏ jti** | Replay proof trong cùng cửa sổ | Atomic replay marker |
| **Marker jti hết hạn trước proof** | Proof được chấp nhận lại | Marker TTL phủ đến khi proof không hợp lệ |
| **Replay cache in-memory riêng từng node** | Replay qua nhiều RS nodes | Shared authority/atomic mechanism |
| **GET rồi SET không atomic** | Hai request cùng được qua | Atomic insert-if-absent/CAS |
| **Nonce có mặt = one-time tự động** | Chấp nhận proof trùng jti | Nonce policy + replay detection |
| **DPoP htm/htu không kiểm tra** | Proof cho API khác được dùng lại | Verify method/target URI |
| **Bỏ qua ath** | Proof có thể bị gắn sai token | Verify hash binding |
| **Không kiểm tra cnf.jkt** | Proof của khóa không liên quan token | Check AS-issued key binding |
| **Fallback DPoP thành Bearer** | Bỏ proof-of-possession | Không downgrade |
| **Tin X-Forwarded-Proto/Host do Client gửi** | So htu sai hoặc bị giả | Trusted Gateway metadata |
| **Token đúng audience nhưng sai scope** | Vượt quyền thao tác | Authorization độc lập |
| **Token đúng scope nhưng sai tenant** | BOLA/IDOR | Domain ownership check |
| **Cho token sống thêm vô hạn vì skew** | Mở rộng replay window | Đồng bộ clock, leeway có giới hạn |
| **Nhầm milliseconds và seconds** | Token/proof sống quá lâu | Schema/validation chặt |
| **Giữ raw token trong logs** | Kẻ khác có credential để replay | Redaction + incident response |
| **Dùng proof mới để retry payment nhưng không có idempotency** | Nhân đôi side effect | Idempotency + transaction |
| **Dùng idempotency key thay OAuth auth** | Khách lạ truy cập kết quả người khác | Bind principal/tenant/request |
| **Refresh token USED vẫn được dùng trong grace mở** | Replay của RT bị đánh cắp | Rotation/reuse detection nghiêm |
| **Không giữ lineage RT** | Không phát hiện reuse token cũ | Family/tombstone phù hợp |
| **AS outage cho phép token chưa xác minh** | Fail open | Chỉ dùng cache hợp lệ hoặc từ chối |
| **Replay store lỗi thì bỏ qua jti** | Proof giả/replay được qua | Fail closed và giám sát |
| **Chấp nhận token qua URL query** | Credential bị lộ ở logs/history | Authorization header trên TLS |

## 26. Ma trận kiểm thử giới hạn thời gian dùng và replay

| Tình huống | Kết quả mong đợi |
|---|---|
| Bearer token đúng, now < exp, active=true | Qua kiểm tra thời gian; xét quyền tiếp |
| **now = exp** | Từ chối |
| now > exp | Từ chối |
| Token revoked trước exp | Từ chối khi RS nhận trạng thái mới |
| AS cleanup chưa xóa record expired | Vẫn active=false |
| Token có TTL ngắn nhưng bị replay trước exp | Có thể bị dùng nếu chỉ là Bearer; phải có lớp bảo vệ bổ sung |
| Token sai audience nhưng còn hạn | Từ chối |
| Token thiếu scope nhưng còn hạn | Từ chối operation |
| Token đúng scope nhưng sai tenant | Từ chối theo domain policy |
| Introspection thiếu exp khi RS require exp | Từ chối theo hợp đồng |
| Introspection cache còn key nhưng now >= exp | Từ chối |
| Cache TTL lớn hơn remaining token lifetime | TTL bị giới hạn |
| AS introspection timeout, cache hết hạn | Fail closed, lỗi hạ tầng |
| AS introspection 401 vì RS credential | Không suy token user expired |
| DPoP proof iat quá cũ | Từ chối proof |
| DPoP proof iat quá xa tương lai | Từ chối proof |
| DPoP proof iat trong cửa sổ, jti chưa thấy | Có thể qua bước replay |
| DPoP proof iat trong cửa sổ, jti đã thấy | Từ chối proof replay |
| Hai requests cùng jti vào một RS | Tối đa một atomic insertion thành công |
| Hai requests cùng jti qua hai RS nodes | Không chấp nhận trùng trong trust boundary |
| Replay store eviction marker trước hạn | Test phát hiện nguy cơ chấp nhận lại |
| Replay store unavailable | Không bỏ kiểm tra chống replay |
| Proof có chữ ký sai | Từ chối |
| Proof ký đúng nhưng htm sai | Từ chối |
| Proof ký đúng nhưng htu sai | Từ chối |
| Proxy làm external URI bị sai | Xác minh trusted metadata, không tin header Client |
| Proof có ath không khớp access token | Từ chối |
| Proof key không khớp cnf.jkt | Từ chối |
| Nonce bắt buộc nhưng thiếu/sai | Challenge/từ chối theo RFC/profile |
| Nonce còn hạn nhưng jti đã dùng | Từ chối proof replay |
| AS nonce được gửi nhầm sang RS context khác | Từ chối nếu không thuộc policy |
| DPoP token được gửi dưới Bearer scheme | Không hạ cấp sender binding |
| mTLS-bound token trình sai certificate | Từ chối |
| mTLS-bound token đúng cert nhưng exp quá hạn | Từ chối |
| Refresh token đã USED, còn trước expiration | Không refresh; reuse policy |
| Refresh token rotation hai request đồng thời | Tối đa một rotation thành công |
| Refresh family vượt absolute lifetime | Không cấp credential mới từ family |
| Authorization code đã đổi, vẫn còn trước exp | Không đổi lần hai |
| Retry chuyển tiền với cùng idempotency key/payload/actor | Không nhân đôi transfer |
| Retry cùng key nhưng payload khác | Conflict/từ chối |
| Retry key của user khác | Không lộ kết quả hoặc quyền |
| Retry thanh toán với DPoP jti mới | Auth hợp lệ không được làm double charge |
| Streaming request vượt exp | Hành vi theo policy tái xác thực/commit |
| Client mất kết nối trước response | Xử lý retry an toàn, không tự mở replay window |
| Token xuất hiện trong proxy logs | Redaction test phát hiện và ứng cứu |
| DPoP iat gửi milliseconds | Phát hiện schema/đơn vị sai |
| Clock skew vượt policy | Không nới hạn vô kiểm soát |
| Multi-region failover mất replay marker | Không âm thầm cho replay, cảnh báo và xử lý |

### 26.1. Test mốc biên với fake clock

~~~text
token_exp = 1893489300
proof_iat = 1893488460

Token:
  now = token_exp - 1 -> chưa hết hạn
  now = token_exp     -> hết hạn
  now = token_exp + 1 -> hết hạn

DPoP proof age policy (ví dụ 90 giây):
  now = proof_iat + 89 -> trong cửa sổ
  now = proof_iat + 90 -> xét đúng inclusive policy
  now = proof_iat + 91 -> ngoài cửa sổ
~~~

Sử dụng **fake clock** để kiểm tra biên, không dùng sleep ngẫu nhiên và không dựa vào wall-clock của máy developer.

### 26.2. Test concurrency DPoP

~~~text
Given:
  Proof P has valid signature, binding, htm, htu, ath.
  P.iat is within accepted time window.
  P.jti = J-42 has never been seen.

Run:
  100 concurrent requests, all presenting proof P.
  Route requests across several RS instances.

Expect:
  At most one proof replay marker insertion succeeds
  in the protected replay domain.
  Other identical proofs are rejected.
  No forbidden business side effect occurs.
~~~

Nếu test chỉ chạy trên một RS process với memory map, nó chưa chứng minh khả năng chống replay trên deployment nhiều node.

### 26.3. Test expiration và revocation

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as RS
    participant A as AS

    C->>R: Token AT, proof J1
    R->>A: Introspection AT
    A-->>R: active=true, exp=T
    R->>R: Xác minh proof và ghi J1
    Note over A: AT bị revoked trước T
    C->>R: Token AT, proof J2 mới
    R->>R: Kiểm tra cache status còn TTL
    Note over R: Sau cache expiry/invalidation
    R->>A: Introspection AT lại
    A-->>R: active=false
    R-->>C: Từ chối
~~~

**Proof mới không làm token đã revoked thành hợp lệ**. Nếu RS vẫn có cache active trước revocation, cửa sổ stale phải được giới hạn theo policy.

## 27. Checklist triển khai giới hạn thời gian dùng

- [ ] Xác định đúng **đối tượng bị replay**: access token, refresh token, proof hay business request.
- [ ] Không coi Bearer access token hết hạn sớm là token one-time.
- [ ] AS cấp access token TTL theo rủi ro, scope, audience và Client/grant.
- [ ] AS lưu expires_at tuyệt đối; introspection kiểm tra logical expiration.
- [ ] RS không chấp nhận token khi **now >= exp** theo policy thời gian.
- [ ] Phân biệt **expires_in**, **exp**, **iat** và record TTL.
- [ ] Nếu introspection thiếu exp, có hợp đồng xử lý rõ, không mặc định vĩnh viễn.
- [ ] RS kiểm tra active, token class, audience, scope và domain authorization.
- [ ] Positive introspection cache TTL không vượt remaining lifetime.
- [ ] Revocation latency và cache stale window được đo, theo dõi.
- [ ] Khi AS unavailable mà không có cache đã xác minh còn hạn, fail closed.
- [ ] Tất cả luồng mang credential dùng TLS có xác minh endpoint.
- [ ] Không đưa token vào URL, log, trace hoặc exception.
- [ ] Khi cần chống replay Bearer mạnh, đánh giá DPoP/mTLS-bound access token.
- [ ] Không hạ cấp sender-constrained token thành Bearer khi proof sai.
- [ ] DPoP proof được xác minh chữ ký/JWK/header/profile.
- [ ] Kiểm tra DPoP htm, htu và ath với request/token thực.
- [ ] Kiểm tra key thumbprint khớp binding do AS cấp.
- [ ] Kiểm tra proof iat và future skew theo policy được duyệt.
- [ ] Nếu có DPoP nonce, áp đúng issuer/server context và freshness policy.
- [ ] Nonce hợp lệ không thay thế jti replay detection khi cần.
- [ ] Replay cache dùng atomic insert-if-absent hoặc bảo đảm tương đương.
- [ ] Replay marker sống ít nhất qua toàn bộ proof acceptance window.
- [ ] Multi-node/region không để cùng jti được chấp nhận tại nhiều nơi.
- [ ] Store bị outage/eviction không khiến RS bỏ qua kiểm tra replay.
- [ ] Refresh token rotation có state USED, family và reuse detection.
- [ ] Authorization code được tiêu thụ một lần atomically.
- [ ] Business POST nhạy cảm có idempotency gắn principal, tenant và nội dung.
- [ ] Retention của idempotency record theo nghiệp vụ, không theo DPoP proof TTL.
- [ ] Long request, streaming và job có chính sách kiểm tra lại quyền.
- [ ] Đồng bộ clock và kiểm thử seconds/milliseconds.
- [ ] Có cảnh báo replay spikes, jti conflicts, nonce errors, revocation lag.
- [ ] Kiểm thử mốc biên, concurrency, failover và sự cố hạ tầng.

## 28. Câu hỏi ôn tập

1. **Giới hạn thời gian dùng** có đồng nghĩa **chống replay một lần** không?
2. Vì sao Bearer access token có TTL 1 phút vẫn có thể bị replay trước exp?
3. Opaque token có entropy cao bảo vệ điều gì, và không bảo vệ điều gì?
4. Expiration, revocation và refresh token rotation khác nhau thế nào?
5. Vì sao access token có thể dùng nhiều lần nhưng authorization code lại single-use?
6. Trong introspection, active và exp có vai trò gì?
7. Nếu introspection response thiếu exp, RS có được coi token không có hạn không?
8. Record TTL trong Redis có thể thay expires_at logic không?
9. Vì sao một access token bị lộ qua log vẫn có thể được sử dụng qua kết nối HTTPS mới?
10. Sender constraint ngăn rủi ro gì khi chỉ lộ access token mà không lộ private key?
11. DPoP proof chứa **iat** dùng làm gì?
12. Vì sao kiểm tra iat trong cửa sổ 90 giây chưa đủ để ngăn cùng proof bị gửi lại?
13. **jti** và replay cache chống điều gì?
14. Vì sao replay cache phải ghi marker **atomic**?
15. TTL của jti marker nên liên quan thế nào đến thời gian proof còn được chấp nhận?
16. Nonce do server cấp có phải lúc nào cũng one-time không?
17. AS nonce và RS nonce có thể tự dùng thay nhau không?
18. Vì sao DPoP phải kiểm tra htm và htu, không chỉ chữ ký?
19. **ath** liên kết DPoP proof với token thế nào?
20. **cnf.jkt** trong metadata opaque access token dùng để kiểm tra điều gì?
21. Vì sao DPoP-bound token không được fallback thành Bearer?
22. Chứng thư mTLS đã đúng có cho phép token hết hạn được sử dụng không?
23. Nếu hai RS nodes dùng replay cache in-memory riêng, nguy cơ gì xảy ra?
24. Redis eviction marker jti trước hạn khác expiration đúng hạn ở điểm nào?
25. Khi replay store unavailable, vì sao không nên cho proof qua mà không kiểm tra?
26. Nếu AS revoke token nhưng RS còn positive cache active, giới hạn thời gian nào liên quan?
27. Một Client retry chuyển tiền bằng DPoP proof mới có thể làm giao dịch xảy ra hai lần không?
28. Vì sao idempotency key phải được ràng buộc với principal/tenant/payload?
29. Refresh token còn trước exp nhưng đã USED có được refresh lần nữa không?
30. Một request bắt đầu trước access token exp nhưng commit sau exp cần chính sách gì?
31. Clock skew và leeway có thể mở rộng cửa sổ replay ra sao?
32. Vì sao kiểm thử now=exp quan trọng?
33. Những metric nào cho thấy proof replay hoặc refresh token reuse gia tăng?
34. Làm thế nào để phân biệt lỗi AS timeout với token đã bị xác nhận inactive?
35. Những điều kiện tối thiểu nào cần thỏa trước khi RS cho phép một thao tác nhạy cảm?

**Ghi nhớ:** **Giới hạn thời gian dùng** làm giảm khoảng thời gian credential hoặc bằng chứng có thể được chấp nhận, nhưng **không tự bảo đảm một token/proof chỉ dùng một lần**. Với **opaque Bearer access token**, AS quản lý expiration và revocation; RS xác minh qua introspection, kiểm tra exp/scope/audience và tránh cache active quá lâu. Với **DPoP**, phải kết hợp **signature, key binding, htm/htu, ath, iat, jti và nonce khi yêu cầu**; replay store cần **atomic và retention đủ cửa sổ**. Với **refresh token rotation** và **authorization code**, cần one-time state. Với **thao tác nghiệp vụ**, cần **idempotency** độc lập. TLS, thời hạn ngắn, sender constraint, revocation và fail closed phối hợp thành chiến lược chống replay nhiều lớp.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grant, access token, refresh token, expires_in và quy tắc authorization code.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng Bearer token, bảo vệ chống lộ và replay.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, exp, scope, audience và bảo vệ introspection endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa token trước expiration.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraint dựa trên chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, jti, iat, htm/htu, ath, nonce và token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): chống replay refresh token, rotation và các kiểm soát bảo mật OAuth.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): ý nghĩa iat, exp và các mốc thời gian của JWT.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ authorization code bằng PKCE.
