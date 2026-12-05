# Khác nhau về validation giữa opaque access token và JWT

Trong OAuth 2.0, Resource Server nhận **access token** từ client để quyết định có cho phép một yêu cầu truy cập API hay không. Hai lựa chọn phổ biến là **opaque access token** và **JWT access token**. Điểm khác biệt lớn nhất nằm ở **nguồn chứng cứ để xác minh token**:

- **Opaque token:** Resource Server thường phải hỏi Authorization Server qua **introspection** (RFC 7662), hoặc sử dụng cơ chế tra cứu trạng thái đáng tin cậy do hệ thống thiết kế.
- **JWT access token được ký (JWS):** Resource Server có thể xác minh **chữ ký mật mã và claims** bằng các khóa tin cậy ngay tại API; thường không cần gọi Authorization Server mỗi request.

Sự khác nhau này ảnh hưởng tới độ trễ, khả năng chịu lỗi, scope, audience, thời hạn, thu hồi và caching. Nhưng với cả hai, **token được xác minh hợp lệ chưa có nghĩa client được làm mọi thao tác**: Resource Server còn phải kiểm tra quyền trên đối tượng dữ liệu cụ thể.

> **Giới hạn phạm vi:** JWT là định dạng dữ liệu theo RFC 7519, có thể được ký (JWS), mã hóa (JWE) hoặc lồng nhau. Bài này so sánh **opaque access token** với **JWT access token dạng JWS ký số** — hình thức thường dùng khi Resource Server xác minh cục bộ. Nếu dùng JWT mã hóa, cần thêm bước giải mã/xác minh mật mã phù hợp.

## 1. Hiểu đúng validation và authorization

Ví dụ Orders API nhận lời gọi:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
```

Resource Server cần xử lý **hai lớp kiểm tra**.

**Token validation** trả lời: token do hệ thống đáng tin phát hành chứ? Có còn hiệu lực? Có dành cho Orders API không (**audience**)? Có hết hạn, chưa đến thời điểm dùng hoặc đã bị thu hồi không? Token đại diện cho **subject**, **client** và **scope** nào? Chữ ký, thuật toán và khóa ký có đúng không nếu đó là JWT?

**Request authorization** trả lời: scope có `orders.read` không? Chủ thể có được xem chính đơn hàng `ord-123` không? Tenant, tổ chức, ACL, quan hệ sở hữu và chính sách nghiệp vụ có cho phép không?

Dù `active: true` (opaque) hay chữ ký đúng (JWT), yêu cầu vẫn phải bị từ chối nếu **audience sai**, **thiếu scope** hoặc **không có quyền trên đơn hàng**.

## 2. Opaque token được validate như thế nào?

Một opaque token là chuỗi mà **client và Resource Server không thể dựa vào định dạng của nó để tự đọc các quyền được cấp**:

```text
opq_7b2e9C4vQmL0n9...random...
```

Chuỗi này có thể là mã ngẫu nhiên tham chiếu đến bản ghi ở Authorization Server hoặc có cấu trúc bí mật do nhà phát hành quản lý. **Không suy đoán claims bằng cách Base64-decode hoặc cắt chuỗi.** Việc token có tiền tố đặc biệt, dấu chấm hay cấu trúc giống JWT không xác định tính hợp lệ.

### 2.1. Introspection: hỏi nguồn có thẩm quyền

Khi Resource Server và Authorization Server là các thành phần tách biệt, OAuth 2.0 Token Introspection (RFC 7662) cung cấp giao diện chuẩn để hỏi trạng thái và metadata token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>AS: POST /introspect (RS xác thực với AS)
    AS->>AS: Kiểm tra token và chính sách
    AS-->>RS: active + metadata khi được phép
    RS->>RS: Kiểm tra aud/scope/quyền đối tượng
    alt Thỏa tất cả điều kiện
        RS-->>C: 200 OK
    else Không thỏa
        RS-->>C: 401 / 403 / lỗi theo chính sách
    end
```

Resource Server gửi token đến endpoint đã cấu hình trước, qua HTTPS; endpoint này phải xác thực và phân quyền caller theo chính sách Authorization Server:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <credentials-of-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7b2e9C4vQmL0n9...random...
```

Ví dụ phản hồi:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Theo RFC 7662, trường **`active` là bắt buộc** trong phản hồi introspection thành công. Những trường khác như `sub`, `aud`, `exp`, `scope` phụ thuộc cấu hình và hợp đồng tích hợp; không được mặc định chúng luôn được trả về.

- **`active: true`:** Authorization Server xác nhận token đang hoạt động theo ngữ cảnh được kiểm tra. Đây **chưa phải** quyết định cho phép mọi API call.
- **`aud`:** token phải dành cho Orders API, không phải chỉ một API bất kỳ của cùng hệ thống.
- **`scope`:** API phải kiểm tra có `orders.read` khi đọc đơn hàng.
- **`sub` và `client_id`:** xác định ngữ cảnh chủ thể/client để áp dụng phân quyền.
- **`exp`:** thời điểm hết hạn dưới dạng Unix timestamp tính bằng **giây**; nếu có phải tính cả ràng buộc thời gian và chính sách cache.

Token không hợp lệ, không hoạt động hoặc không được phép tiết lộ thông tin thường cho kết quả:

```json
{"active": false}
```

Không nên đoán lý do cụ thể từ `active: false`: token có thể hết hạn, bị thu hồi, không tồn tại, hoặc không hợp lệ trong ngữ cảnh caller. **HTTP 200 từ introspection không đồng nghĩa token hợp lệ**; phải kiểm tra trường `active`.

Nếu hệ thống yêu cầu một metadata để phân quyền nhưng phản hồi introspection không có và cũng không có nguồn đáng tin thay thế, **phải từ chối**, không suy diễn “được phép”.

### 2.2. Opaque có bắt buộc introspection không?

**Không bắt buộc ở mọi kiến trúc.** Resource Server có thể có cơ chế tra cứu trạng thái token nội bộ đáng tin cậy; hoặc API Gateway xác minh rồi truyền ngữ cảnh tin cậy theo giao thức đã kiểm soát. Tuy vậy, **không thể chỉ nhìn chuỗi opaque token rồi tự chứng minh nó còn hiệu lực**. Dù triển khai bằng HTTP introspection hay cơ chế riêng, phải có nguồn xác nhận trạng thái đáng tin và đường truyền/ngữ cảnh được bảo vệ.

## 3. JWT access token được validate như thế nào?

JWT access token được ký theo JWS compact thường có dạng:

```text
base64url(header).base64url(payload).base64url(signature)
```

Header minh họa:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-2026-12"
}
```

Payload minh họa:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "token-id-example-001"
}
```

Các ví dụ trên **không phải JWT có chữ ký thật**. `typ: at+jwt` là kiểu thường dùng trong profile JWT access token của RFC 9068; RFC này cũng có các quy tắc claim/profile cần được Resource Server tuân thủ nếu hệ thống áp dụng.

**Cảnh báo:** Base64URL decoding chỉ đọc dữ liệu, **không chứng minh tính toàn vẹn**. Bất kỳ ai cũng có thể tự tạo một payload JSON với scope `admin`; API chỉ được tin payload sau khi xác minh chữ ký và các điều kiện liên quan.

### 3.1. Luồng xác minh local

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server / JWKS
    C->>RS: GET /orders/ord-123 + Bearer signed JWT
    RS->>RS: Parse header/payload dưới dạng chưa tin cậy
    opt Chưa có public key phù hợp
        RS->>AS: Lấy JWKS từ endpoint đã cấu hình
        AS-->>RS: Public keys
    end
    RS->>RS: Verify JWS signature
    RS->>RS: Validate typ/iss/aud/exp/nbf/profile
    RS->>RS: Validate scope + quyền trên ord-123
    RS-->>C: 200 OK hoặc lỗi phù hợp
```

Các bước cần thiết:

1. **Xác định loại token và issuer được tin.** API phải biết mình chấp nhận JWT access token nào, theo profile nào. Không chấp nhận token chỉ vì nó có ba đoạn phân cách bởi dấu chấm.
2. **Parse có giới hạn và không tin dữ liệu ban đầu.** Kiểm soát kích thước, cấu trúc, độ phức tạp claim.
3. **Cho phép đúng thuật toán và nguồn khóa.** Cấu hình danh sách `alg` được chấp nhận (ví dụ RS256 khi hệ thống dùng RSA). `kid` chỉ là gợi ý tìm khóa **trong tập khóa tin cậy**, không phải bằng chứng để tin nguồn khóa khác.
4. **Verify chữ ký JWS bằng khóa phù hợp.** Khóa thường được lấy từ **JWKS URL đã cấu hình** của issuer, có thể cache; phải ràng buộc khóa với issuer/thuật toán đúng.
5. **Validate claims bắt buộc.** Đối chiếu chính xác `iss`, `aud` của API, `exp`, `nbf` nếu có, `iat` và những điều kiện profile yêu cầu. Cho phép clock skew nhỏ có giới hạn nếu chính sách quy định.
6. **Validate token type/profile.** Không dùng ID token của OpenID Connect như access token; nếu áp dụng RFC 9068 cần kiểm tra `typ` và bộ quy tắc của profile đó.
7. **Validate quyền truy cập.** Scope phải đủ, sau đó đối chiếu chủ thể/client/tenant và quyền trên đối tượng API.

### 3.2. Những claims cần hiểu chính xác

| Claim / thuộc tính | Kiểm tra cần thực hiện | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Chữ ký JWS** | Verify bằng khóa và thuật toán tin cậy | Tin payload bị sửa |
| **`iss`** | Khớp chính xác issuer cấu hình | Tin token từ issuer lạ |
| **`aud`** | Có audience của **đúng API** | Token của API khác dùng chéo |
| **`exp`** | Chưa hết hạn | Dùng token đã hết hạn |
| **`nbf`** | Nếu có, đã đến thời điểm token có hiệu lực | Dùng token quá sớm |
| **`iat`** | Kiểm tra theo profile, quy tắc tuổi token/độ lệch thời gian | Nhận metadata thời gian bất thường |
| **`typ`** | Khớp loại access token yêu cầu | Nhầm ID token, JWT loại khác |
| **`scope`** | Đủ quyền thao tác | Chấp nhận quyền vượt phạm vi |
| **`sub` / `client_id`** | Diễn giải theo luồng OAuth, kiểm tra quyền tài nguyên | Gán nhầm người dùng/client |

Theo RFC 7519, `aud` có thể là **chuỗi** hoặc **mảng chuỗi**. Không kiểm tra audience bằng tiền tố URL hoặc phép contains mơ hồ. `sub` trong luồng Client Credentials có thể đại diện cho client, không có nghĩa token nào cũng đại diện một người dùng đăng nhập.

**JWT có thể xác minh chữ ký offline nhưng không thể suy ra trạng thái quyền mới nhất** chỉ từ payload đã ký. Ví dụ user mất quyền trên đơn hàng sau khi token được phát hành; API vẫn phải áp dụng chính sách hiện tại ở nơi cần thiết.

### 3.3. Các lỗi crypto và trust phổ biến

- Chấp nhận `alg: none`, hoặc chỉ gọi hàm “decode JWT” rồi tin claims.
- Để token quyết định thuật toán tùy ý, dẫn đến nhầm giữa khóa bất đối xứng và khóa HMAC.
- Tự tải khóa từ `jku`/`x5u` hoặc URL lấy từ token mà không ràng buộc trust configuration.
- Gặp `kid` không tìm được thì bỏ qua verify hoặc tin khóa không thuộc issuer.
- Không kiểm tra `iss`, `aud`, token type dù chữ ký hợp lệ.

Dùng thư viện JWT đáng tin và cấu hình phía server cho **issuer, thuật toán, JWKS URL, profile và audience**. Tuân thủ hướng dẫn JWT Best Current Practices (RFC 8725); đừng tự xây dựng thuật toán xác minh chữ ký.

## 4. So sánh trực tiếp

| Tiêu chí | Opaque access token | JWT access token ký số (JWS) |
| --- | --- | --- |
| **Căn cứ xác minh** | Kết quả introspection hoặc tra cứu trạng thái đáng tin | Chữ ký mật mã và claims đã xác minh |
| **Lấy thông tin token** | Metadata được AS/nguồn có thẩm quyền trả về | Claims được bảo vệ trong token |
| **Gọi AS trên mỗi request** | Thường cần nếu không cache | Thường không cần nếu có khóa tin cậy |
| **Cập nhật trạng thái thu hồi** | Thấy ở introspection mới, trễ nếu cache | Không tự biết chỉ qua verify chữ ký/`exp` |
| **Check audience và scope** | Từ metadata hoặc quy tắc tin cậy khác | Từ claims đã verify |
| **Kiểm tra thời hạn** | AS phản ánh qua `active`; có thể kèm `exp` | RS kiểm tra `exp` và claims thời gian |
| **Độ trễ bình thường** | Có chi phí tra cứu (trừ khi cache) | Chủ yếu là verify local |
| **Tính sẵn sàng** | Phụ thuộc dịch vụ introspection/trạng thái | Phụ thuộc bộ khóa tin cậy; JWKS có thể cache |
| **Rủi ro sai sót** | Bỏ qua `active`, tin cache quá hạn, thiếu metadata | Bỏ qua chữ ký, issuer, audience, algorithm, token type |
| **Thông tin hiển thị trong token** | Không có claims công khai theo hợp đồng | Payload JWS đọc được, dù đã ký |
| **Thu hồi trước hạn** | Thường thuận lợi khi trạng thái tập trung | Cần cơ chế bổ sung như denylist/introspection/event |

Không thể xếp hạng “an toàn tuyệt đối” chỉ dựa vào loại token. Cả hai đều cần TLS, bảo vệ Bearer token, quyền tối thiểu, hạn sử dụng, chính sách thu hồi và kiểm tra truy cập đối tượng.

## 5. Hai mẫu validation tương đương về chính sách

Giả sử cả hai loại token đều phải thỏa **audience** `https://api.orders.example`, scope `orders.read` và quyền đọc đơn `ord-123`.

### 5.1. Opaque token: hỏi trạng thái trước

```text
function validateOpaque(token, orderId):
    if token missing or malformed: reject 401

    result = introspectSecurelyOrReadValidCache(token)
    if result unavailable: deny; do not assume valid
    if result.active is not exactly true: reject 401

    if audience cannot be confirmed for Orders API: reject 401
    if subject or scope metadata required but unavailable: reject 401

    if "orders.read" not in result.scope: reject 403
    if not canReadOrder(result.sub, result.client_id, orderId):
        reject per resource access policy

    allow
```

**Đừng nhầm HTTP 200 của introspection với `active: true`.** Nếu phản hồi thiếu thông tin quyết định, API cần fail closed hoặc một nguồn xác minh tương đương được thiết kế trước.

### 5.2. JWT: verify rồi kiểm tra claims

```text
function validateJwt(token, orderId):
    if token missing, malformed or too large: reject 401

    if header.alg or header.typ violates configured profile: reject 401
    key = selectKeyFromTrustedIssuerJwks(header.kid)
    if key unavailable: deny; never skip signature check

    claims = verifyJws(token, key, allowedAlgorithms)
    if signature invalid: reject 401

    if claims.iss != configuredIssuer: reject 401
    if configuredOrdersAudience not in claims.aud: reject 401
    if exp expired or nbf not yet valid: reject 401
    if required claim/profile checks fail: reject 401

    if "orders.read" not in claims.scope: reject 403
    if not canReadOrder(claims.sub, claims.client_id, orderId):
        reject per resource access policy

    allow
```

Đây là **pseudocode diễn đạt thứ tự kiểm tra**. Mã thực tế cần thư viện JWT chuyên dụng và cấu hình profile chi tiết; không tự viết phần crypto.

Với Bearer theo RFC 6750, token thiếu/sai/đã hết hạn thường dẫn tới **401 Unauthorized** kèm `WWW-Authenticate: Bearer`; token đã xác thực nhưng thiếu scope thường là **403 Forbidden** với `insufficient_scope`. Khi từ chối vì quyền đối với bản ghi, API có thể dùng 403 hoặc 404 nếu chính sách yêu cầu che giấu sự tồn tại của tài nguyên. Khi hệ thống xác minh tạm thời không khả dụng, có thể trả lỗi dịch vụ phù hợp nhưng **không cấp quyền truy cập**.

## 6. Khác nhau khi token bị thu hồi

**Hết hạn (`exp`)** là thời điểm đã định trước mà token ngừng dùng được. **Thu hồi** là hành động vô hiệu hóa token trước hạn, chẳng hạn khi người dùng rút quyền, tài khoản bị khóa hoặc quản trị viên xử lý sự cố.

### 6.1. Opaque token: kiểm tra mới có thể thấy thu hồi sớm

Nếu Authorization Server đánh dấu token không hoạt động, lần introspection mới sẽ trả `active: false` (hoặc kết quả không cho phép tương đương). Điều này hỗ trợ kiểm soát trạng thái tập trung.

Nhưng nếu Resource Server đã cache `active: true` trong 60 giây, token bị thu hồi ngay sau đó **có thể vẫn được chấp nhận đến khi cache hết hạn**. Muốn yêu cầu thu hồi hiệu lực nhanh hơn cần giảm TTL, bỏ cache cho thao tác nhạy cảm hoặc chủ động invalidation.

### 6.2. JWT: chữ ký đúng không cho biết tình trạng thu hồi

JWT được ký đúng, chưa hết hạn vẫn có thể qua xác minh offline **dù grant đã bị thu hồi tại Authorization Server**. Những chiến lược bổ sung gồm:

- **Access token sống ngắn** để giới hạn thời gian rủi ro.
- **Denylist** theo `jti` hoặc session ID, có cơ chế kiểm tra ở Resource Server.
- **Token introspection cho JWT** nếu Authorization Server hỗ trợ và API cần trạng thái hiện tại.
- **Sự kiện thu hồi / phiên bản chính sách / thay đổi quyền** với cơ chế đồng bộ nhất quán.
- **Đánh giá lại quyền tài nguyên** tại API trong mỗi yêu cầu hoặc theo chính sách đã xác định.

JWT **vẫn có thể thu hồi** nếu triển khai thêm cơ chế phù hợp. Vấn đề là **xác minh chữ ký và `exp` một mình không kiểm tra được thu hồi trước hạn**.

## 7. Caching và khả năng chịu lỗi

### 7.1. Cache introspection cho opaque token

Introspection trực tiếp cho từng request tăng tải Authorization Server và độ trễ. Cache phản hồi giúp giảm tải nhưng tạo **khoảng trễ chấp nhận token bị thu hồi**.

Một số nguyên tắc:

1. Chỉ cache kết quả từ nguồn tin cậy. Cache key có thể sử dụng **hash của token** kèm namespace issuer/resource server; tránh ghi token Bearer nguyên văn vào log/metrics.
2. Dùng TTL ngắn phù hợp yêu cầu thu hồi; nếu có `exp`, **không giữ cache vượt thời hạn token**.
3. Công thức giới hạn thông dụng: `TTL = max(0, min(maxCacheTTL, exp - now))` (với sai số đồng hồ đã tính đến). Nếu metadata không có `exp`, vẫn phải đặt TTL tối đa hữu hạn.
4. Metadata introspection có thể phụ thuộc ngữ cảnh caller; không tái sử dụng kết quả của Resource Server A cho Resource Server B nếu không chứng minh được điều đó an toàn.
5. Khi AS timeout, có thể dùng cache **còn hạn** nếu chính sách cho phép. Cache đã quá hạn hoặc token chưa từng được xác minh **không đủ để cấp quyền**.
6. Tác vụ đặc biệt nhạy cảm có thể cần introspection mới hoặc cơ chế xóa cache chủ động để đáp ứng mục tiêu thu hồi.

Ví dụ: Token còn 20 giây mới hết hạn, nhưng `maxCacheTTL` đặt 60 giây thì entry không được tồn tại theo nghĩa “hợp lệ” quá 20 giây đó.

### 7.2. Cache JWKS cho JWT

JWT dạng JWS cho phép Resource Server lưu **public keys** của issuer tin cậy, thường thông qua JWKS endpoint đã cấu hình:

- Chỉ tải khóa từ nguồn tin cậy; không đọc URL tải khóa tùy ý trong header token.
- `kid` giúp chọn khóa trong bộ khóa đã tin cậy. `kid` lạ **không được** biến thành chấp nhận token mà không verify.
- Chuẩn bị **key rotation**: khóa mới, khóa cũ còn token chưa hết hạn và trường hợp khóa bị lộ cần ngừng tin cậy.
- Giới hạn retry và refresh JWKS để tránh attacker tạo nhiều token với `kid` ngẫu nhiên buộc API liên tục gọi endpoint.
- Khi JWKS lỗi nhưng API có khóa cũ **vẫn được chính sách cho phép tin cậy**, có thể tiếp tục verify các token dùng khóa đó. Nếu chưa có khóa thích hợp, từ chối.

**Cache public key không phải cache quyết định phân quyền**. Trên mỗi request, Resource Server vẫn cần kiểm tra chữ ký, hạn dùng, audience, scope và quyền tài nguyên tương ứng.

### 7.3. Bảng tình huống lỗi

| Tình huống | Opaque token | JWT ký số |
| --- | --- | --- |
| AS introspection timeout | Chỉ dùng cache còn hạn nếu chính sách cho phép; nếu không phải từ chối | Không ảnh hưởng đến validate offline thông thường |
| AS lỗi, token chưa từng được kiểm tra | Không có bằng chứng token hợp lệ: từ chối | Có thể verify nếu đã có khóa tin cậy |
| JWKS endpoint lỗi | Thường không tác động tới introspection | Có thể dùng khóa cached còn được tin; thiếu khóa phải từ chối |
| Issuer xoay khóa mới | AS thường xử lý nội bộ trước khi trả metadata | Có thể cần tải JWKS mới và xử lý `kid` lạ |
| Token bị thu hồi ngay sau khi cache | Có thể chấp nhận đến hết TTL | Có thể chấp nhận đến `exp` nếu chỉ verify offline |

Cần đặt timeout, giới hạn retry, circuit breaker, đồng bộ đồng hồ và theo dõi tỉ lệ lỗi. **Fail closed** nghĩa là khi không thể xác minh điều kiện bắt buộc, hệ thống không mặc định cho phép. Điều này không bắt buộc mọi lỗi dependency đều phản hồi 401; tùy nguyên nhân có thể trả lỗi dịch vụ phù hợp nhưng vẫn không cấp quyền.

## 8. Ví dụ: token còn hiệu lực nhưng sai audience

Authorization Server phát hành token được đánh dấu đang hoạt động:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.billing.example",
  "sub": "user-42"
}
```

Orders API **phải từ chối** vì token dành cho **Billing API**, dù `active: true` và có `orders.read`. Nếu các trường tương tự nằm trong JWT có chữ ký đúng, kết luận vẫn vậy: **chữ ký hợp lệ không thay thế kiểm tra audience**.

Một tình huống khác: token có đúng audience, scope và thời hạn, nhưng `user-42` chỉ được đọc `ord-123` còn request muốn đọc `ord-999`. API vẫn phải kiểm tra quyền dữ liệu và từ chối `ord-999`. Scope là giới hạn loại thao tác; **không mặc định cấp quyền trên mọi bản ghi**.

## 9. Kiểm thử validation để tránh bỏ sót

| Đầu vào | Kết quả đúng | Áp dụng |
| --- | --- | --- |
| Thiếu token hoặc sai định dạng | Từ chối | Cả hai |
| Introspection trả HTTP 200 nhưng `active: false` | Từ chối | Opaque |
| Introspection thiếu `active` | Từ chối | Opaque |
| Introspection timeout, không có cache hợp lệ | Không cấp quyền | Opaque |
| JWT bị chỉnh payload nhưng giữ chữ ký cũ | Từ chối | JWT |
| JWT `alg` ngoài danh sách cho phép hoặc `kid` không tin cậy | Từ chối | JWT |
| JWT chữ ký hợp lệ nhưng `iss` sai | Từ chối | JWT |
| JWT chữ ký hợp lệ nhưng `exp` đã hết | Từ chối | JWT |
| Token hợp lệ nhưng `aud` của API khác | Từ chối | Cả hai |
| Token hợp lệ nhưng thiếu `orders.read` | Từ chối thao tác đọc | Cả hai |
| Token hợp lệ nhưng thiếu quyền vào bản ghi | Từ chối | Cả hai |
| Thu hồi token khi cache introspection còn hạn | Đo độ trễ thu hồi theo TTL/chính sách | Opaque |
| Thu hồi JWT ở AS khi RS chỉ verify offline | Có thể tiếp tục qua validation cục bộ tới `exp`; cần cơ chế thu hồi bổ sung | JWT |

Ngoài kết quả pass/fail, hệ thống nên đo **p95/p99 latency validation**, số lần introspection, lỗi phụ thuộc Authorization Server, tốc độ đồng bộ khóa và **thời gian từ thu hồi tới lúc Resource Server từ chối token**. Đây là các chỉ tiêu thể hiện rõ chi phí vận hành của mỗi cách validation.

## 10. Khi nào lựa chọn cơ chế nào?

**Opaque token với introspection** phù hợp nếu cần trạng thái tập trung, thu hồi thường xuyên, hạn chế để lộ metadata trong chuỗi token và chấp nhận thiết kế thêm cache, timeout, khả năng chịu lỗi của Authorization Server.

**JWT access token ký số** phù hợp khi nhiều Resource Server cần xác minh cục bộ nhanh, có quy trình quản lý public key/JWKS tốt và có thể chấp nhận thời gian sống ngắn hoặc đã thiết kế cơ chế xử lý thu hồi trước hạn.

Hai cơ chế **có thể kết hợp**: API verify JWT offline nhưng introspect thêm cho thao tác nhạy cảm; hoặc dùng opaque token với tra cứu trạng thái nội bộ thay vì gọi HTTP qua mạng. Điều quan trọng không phải “chuỗi trông như thế nào” mà là **API có nguồn tin cậy nào để xác minh token và trạng thái quyền tại thời điểm xử lý request**.

### Hợp đồng bảo mật nên thống nhất giữa AS và RS

1. Kiểu access token và profile, phân biệt rõ **access token** với **ID token**.
2. Issuer tin cậy, audience chính xác của từng API, scope và cách ánh xạ thành quyền nghiệp vụ.
3. Cách validation: introspection endpoint + xác thực RS + metadata bắt buộc, hoặc thuật toán ký + JWKS + các kiểm tra claims/profile.
4. Thời hạn token, độ lệch đồng hồ, chiến lược thu hồi, SLA hiệu lực thu hồi và TTL cache.
5. Hành vi khi AS/JWKS lỗi: timeout, giới hạn retry, cache fallback đúng chính sách và quy tắc fail closed.
6. Theo dõi sự cố, key rotation, nguyên nhân từ chối; **không ghi nguyên văn Bearer token** vào log, URL hoặc tracing.

Với **opaque token**, validation thường dựa vào **trạng thái có thẩm quyền được tra cứu**. Với **JWT ký số**, validation thường dựa vào **chữ ký và claims đã xác minh tại Resource Server**. Dù chọn cách nào, kiểm tra **audience, scope, thời hạn và quyền trên tài nguyên** vẫn luôn là yêu cầu bắt buộc để thiết kế hệ thống xác thực access token an toàn.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** các vai trò và luồng OAuth 2.0.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token, lỗi `invalid_token` và `insufficient_scope`.
- **RFC 7519 — JSON Web Token (JWT):** cấu trúc và claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, các metadata và bảo vệ introspection endpoint.
- **RFC 8725 — JSON Web Token Best Current Practices:** xác minh JWT, thuật toán, nguồn khóa và nhầm loại token.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** quy tắc profile JWT access token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các yêu cầu bảo mật OAuth 2.0.
