# Authorization code grant: cấp opaque access token an toàn trong OAuth 2.0

**Authorization code grant** là luồng cấp quyền trong OAuth 2.0, trong đó **client trước tiên nhận một authorization code ngắn hạn qua trình duyệt**, sau đó đổi code tại **token endpoint** của Authorization Server (AS) để lấy access token. Khi hệ thống sử dụng **opaque access token**, token vừa được phát hành chỉ là một giá trị đại diện khó đoán; Resource Server (RS) sẽ cần một cơ chế xác minh đáng tin cậy, điển hình là **OAuth 2.0 Token Introspection** theo RFC 7662.

Bài thuộc chương **Token issuance** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là hiểu chính xác các bước **phát hành token** bằng authorization code grant, ranh giới giữa authorization code và access token, cách dùng **PKCE**, `state`, `redirect_uri`, `scope`, `audience`, cũng như cách liên kết token với thời hạn, thu hồi, caching và khả năng chịu lỗi ở Resource Server.

> **Điểm quan trọng:** Authorization code grant quy định **cách client lấy access token**; còn việc token mang định dạng **opaque hay JWT** là quyết định phát hành và xác minh của hệ thống. Hai khái niệm này là hai chiều thiết kế khác nhau.

## 1. Authorization code grant giải quyết bài toán gì?

Một ứng dụng muốn gọi API thay mặt người dùng không nên thu thập mật khẩu của người dùng rồi đưa nó trực tiếp đến API. Với authorization code grant, việc đăng nhập và chấp thuận quyền truy cập, nếu cần, diễn ra qua **Authorization Server**. Client nhận một **authorization code** tại redirect URI đã đăng ký, rồi trao đổi code lấy token trên kênh phù hợp.

Các giá trị chính trong luồng:

| Giá trị | Được tạo và dùng ở đâu? | Dùng để làm gì? |
|---|---|---|
| **Authorization code** | AS trả về qua redirect đến client; client gửi lại token endpoint | Bằng chứng tạm thời cho lần trao đổi lấy token; **ngắn hạn, một lần dùng** |
| **Access token** | AS cấp qua token endpoint; client gửi tới RS | Cho phép RS xử lý request theo phạm vi được cấp và chính sách của RS |
| **Refresh token** (nếu cấp) | AS cấp cho client; client gửi đến token endpoint | Xin access token mới theo chính sách; thường **không gửi đến RS** |
| **ID token** (chỉ khi triển khai OpenID Connect phù hợp) | AS/OpenID Provider cấp cho client | Chứa thông tin xác thực người dùng cho client; **không dùng như access token API** |
| **`state`** | Client sinh trước khi redirect; AS trả lại không đổi | Liên kết authorization response với giao dịch do client khởi tạo, giảm rủi ro CSRF/response injection |
| **`code_verifier` và `code_challenge`** | Client tạo; challenge gửi ở authorization request, verifier gửi khi đổi code | **PKCE** ràng buộc code với client đã khởi tạo giao dịch |

**Authorization code không phải access token.** Nó không được mang vào `Authorization: Bearer` để gọi API. Một authorization code có thể là chuỗi opaque, nhưng việc code khó đọc không làm nó thành opaque *access token*. Mỗi loại có mục đích, nơi tiêu thụ, thời hạn và quy tắc bảo vệ riêng.

### Vì sao không cấp access token trực tiếp qua browser redirect?

Authorization code chuyển việc nhận token ra khỏi **front-channel** (URL điều hướng trình duyệt) sang **token endpoint**. Nhờ đó access token không cần được đặt trong URL callback. Tuy nhiên, code vẫn có thể bị chặn hoặc bị chèn; **PKCE, kiểm tra `state`, redirect URI và xác thực client** vẫn cần thiết.

Các yêu cầu bảo mật hiện đại ưu tiên authorization code flow với PKCE, thay vì các mô hình đưa access token trực tiếp ra fragment của redirect như **implicit grant**.

## 2. Các vai trò và đường truyền trong một lần phát hành

Giả sử người dùng của ứng dụng đặt hàng muốn đọc lịch sử đơn hàng qua `Orders API`.

| Thành phần | Trách nhiệm |
|---|---|
| **Resource Owner** | Người dùng có tài nguyên và, khi thích hợp, cấp phép cho client |
| **OAuth Client** | Bắt đầu authorization request, lưu ngữ cảnh giao dịch, nhận code và đổi token |
| **User-Agent (trình duyệt)** | Chuyển hướng người dùng giữa client và AS; là front-channel cần phòng ngừa rò rỉ |
| **Authorization Server** | Xác thực/ủy quyền, phát hành code; kiểm tra code và phát hành token, lưu metadata |
| **Resource Server (Orders API)** | Nhận access token, kiểm tra hiệu lực và thực thi phân quyền cho tài nguyên |

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Chọn xem lịch sử đơn hàng
    C->>C: Sinh state, code_verifier và code_challenge
    C-->>B: Chuyển hướng đến AS /authorize
    B->>AS: Authorization request + PKCE challenge
    AS->>U: Đăng nhập và chấp thuận nếu cần
    AS-->>B: Redirect về callback kèm code, state
    B->>C: GET /oauth/callback?code=...&state=...
    C->>C: Kiểm tra state và ngữ cảnh giao dịch
    C->>AS: POST /token với code và code_verifier
    AS->>AS: Kiểm tra code, PKCE, client, redirect_uri
    AS-->>C: Opaque access token (+ refresh token nếu cấp)
    C->>RS: GET /orders + Bearer access token
    RS->>AS: Introspection khi chưa có cache còn hạn
    AS-->>RS: active và metadata được phép công bố
    RS->>RS: Kiểm tra aud, scope, thời hạn, quyền dữ liệu
    RS-->>C: Dữ liệu hoặc lỗi truy cập
```

Sơ đồ biểu diễn một **web client** có backend nhận callback, nhưng các nguyên tắc cũng áp dụng cho native app hoặc public client có thay đổi phù hợp trong xử lý callback và xác thực client.

**Hai kênh phải phân biệt:**

1. **Front-channel:** browser chuyển hướng đến `/authorize` rồi về callback với `code`, `state`. Không nên gửi access token qua kênh này.
2. **Back-channel/token request:** client gọi `/token` qua TLS, gửi code và `code_verifier`; nếu là confidential client còn xác thực chính mình.

## 3. Chuẩn bị một authorization request an toàn

Trước khi redirect người dùng, client cần có thông tin đăng ký và trạng thái giao dịch:

- `client_id` được AS cấp; `redirect_uri` được đăng ký chính xác.
- `scope` dự kiến xin, ví dụ `orders:read`, theo nguyên tắc tối thiểu.
- `state` ngẫu nhiên, khó đoán, gắn với giao dịch người dùng và kiểm tra khi callback.
- `code_verifier` PKCE có entropy cao, giữ tại client; `code_challenge` là biến đổi một chiều của verifier.
- Định danh AS/issuer dự kiến, để không nhận response từ một AS khác trong hệ thống đa nhà cung cấp.
- Nếu AS hỗ trợ **resource indicators** (RFC 8707), client có thể chỉ rõ tài nguyên mục tiêu qua `resource`; AS quyết định audience được cấp theo chính sách.

Ví dụ authorization request dùng phương thức **PKCE S256**:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&scope=orders%3Aread&state=st_2MdfA9Qp6X...&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

Phần `state` và code trong ví dụ là giá trị minh họa; hệ thống thật phải tạo `state` độc lập, khó đoán cho từng giao dịch. Các tham số quan trọng:

| Tham số | Mục đích | Kiểm tra |
|---|---|---|
| `response_type=code` | Yêu cầu authorization code | AS chỉ cho kiểu response phù hợp client và chính sách |
| `client_id` | Xác định ứng dụng yêu cầu quyền | Client phải được đăng ký |
| `redirect_uri` | Địa chỉ nhận authorization response | AS so khớp với URI đã đăng ký; tránh wildcard/open redirect |
| `scope` | Phạm vi quyền yêu cầu | AS có thể từ chối hoặc giới hạn phạm vi được cấp |
| `state` | Ràng buộc callback với request | Client so sánh **chính xác** với giá trị đã lưu |
| `code_challenge` | Giá trị dẫn xuất từ verifier | AS lưu/bind với authorization code |
| `code_challenge_method=S256` | Cách tạo challenge | Ưu tiên/áp dụng S256 theo chính sách bảo mật hiện đại |
| `resource` (tùy chọn) | Tài nguyên đích khi AS hỗ trợ RFC 8707 | Cần khớp yêu cầu AS, chính sách audience và request token liên quan |

### PKCE: bằng chứng client giữ một bí mật giao dịch

Client sinh `code_verifier` ngẫu nhiên, đủ dài và khó đoán, rồi tạo:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Trong công thức, `BASE64URL` không có dấu đệm `=`. Ví dụ chuẩn của RFC 7636:

```text
code_verifier  = dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
code_challenge = E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
code_challenge_method = S256
```

Client gửi **challenge** khi bắt đầu request nhưng giữ **verifier** để gửi khi đổi code. AS chỉ phát token nếu verifier ở token request tạo ra đúng challenge đã gắn với code. Nếu kẻ tấn công lấy được code từ callback nhưng không có verifier, việc đổi code thường sẽ thất bại.

**PKCE cần cho public clients và nên dùng cả với confidential clients.** Đặc biệt không dùng cách `plain` chỉ để đơn giản hóa nếu S256 được hỗ trợ. PKCE không thay thế mọi kiểm tra khác: phải kiểm tra `state`/ràng buộc giao dịch, redirect URI, client, issuer và chính sách AS.

## 4. Authorization Server xác thực và cấp authorization code

Khi nhận authorization request, AS không phát code ngay chỉ vì có `client_id` hợp lệ. Nó thực hiện những công việc thích hợp:

1. **Kiểm tra request:** `client_id`, `response_type`, `redirect_uri`, PKCE và tham số liên quan phải hợp lệ.
2. **Xác thực Resource Owner** khi luồng yêu cầu tương tác người dùng; AS quản lý phiên của chính mình.
3. **Đánh giá quyền:** kiểm tra client có được yêu cầu các scope/resource không; lấy sự chấp thuận khi cần hoặc dựa vào chính sách ủy quyền đã có.
4. **Giới hạn quyền cấp:** AS có thể cấp ít scope hơn yêu cầu, không cấp quyền vượt mức người dùng/client được phép.
5. **Phát hành code:** code khó đoán, thời hạn ngắn, một lần sử dụng, gắn với `client_id`, `redirect_uri`, PKCE challenge và ngữ cảnh ủy quyền.
6. **Redirect về URI đã xác thực:** AS gửi code và `state` nguyên vẹn nếu request hợp lệ; tránh chuyển hướng tùy ý đến URI không đăng ký.

Đây là ví dụ response sau khi người dùng hoàn tất việc ủy quyền:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/oauth/callback?code=cd_m7PkT2V6...&state=st_2MdfA9Qp6X...
Cache-Control: no-store
```

**Code có tính nhạy cảm.** Dù code chưa phải access token, không nên để code bị đưa vào log, referrer, analytics hay URL redirect tiếp theo. Client nên xử lý callback và chuyển về trang ứng dụng không còn code trong URL; AS cần cấu hình chặn open redirect và so khớp redirect URI nghiêm ngặt.

### Mô hình dữ liệu của một authorization code

AS có thể lưu bản ghi dạng sau (mang tính khái niệm):

```yaml
authorization_code_record:
  code_fingerprint: "hmac-of-code-handle"
  client_id: "orders-web"
  redirect_uri: "https://app.example.com/oauth/callback"
  pkce_challenge: "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
  pkce_method: "S256"
  principal: "user-123"
  authorized_scopes: ["orders:read"]
  requested_resource: "https://api.example.com/orders"
  expires_at: "short-lived-expiration"
  redeemed: false
```

Đây không phải schema chuẩn hay yêu cầu lưu nguyên văn mọi trường như thế. AS có thể lưu nội bộ theo cách khác, miễn áp dụng đúng ràng buộc giao dịch và chống đổi code trái phép. Trường fingerprint minh họa cách hạn chế lưu trực tiếp code.

### Ngăn dùng lại authorization code

Authorization code phải **một lần sử dụng**. Việc đổi code nên có thao tác đánh dấu tiêu thụ **nguyên tử**, tránh hai yêu cầu song song cùng đổi một code thành công. Khi thấy code đã bị dùng lại, AS phải từ chối; các chính sách bảo mật có thể yêu cầu thu hồi token đã cấp từ code khi nghi ngờ replay.

Code còn hạn nhưng đã dùng **vẫn không được đổi lần thứ hai**.

## 5. Client nhận callback và đổi code lấy token

Khi trình duyệt quay về callback, client kiểm tra:

- Có đúng giao dịch đang chờ không; `state` có khớp giá trị đã lưu không?
- Callback có được nhận ở đúng redirect URI của client không?
- Có tham số `error` báo người dùng hoặc AS từ chối không?
- Nếu hệ thống dùng nhiều AS, authorization response có liên kết được với đúng issuer khởi tạo không? Có thể áp dụng cơ chế định danh issuer như RFC 9207 khi phù hợp.
- `code_verifier` tương ứng với challenge của giao dịch có còn được lưu an toàn không?

Sau khi callback hợp lệ, client đổi code bằng request **back-channel**. Ví dụ với **confidential web client** đã đăng ký cách xác thực `client_secret_basic`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-confidential-client>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=cd_m7PkT2V6...&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

Đối với **public client** (như native app và nhiều ứng dụng chạy trong browser), client **không có client secret đáng tin cậy**. Token request cần `client_id` và PKCE cùng các điều kiện mà AS yêu cầu; không nhúng secret cố định vào mã public. Để dùng được với confidential client, cần giữ credential **phía backend/secret manager**, không đưa vào JavaScript chạy trên trình duyệt.

### AS kiểm tra gì tại token endpoint?

| Kiểm tra | Điều kiện an toàn |
|---|---|
| `grant_type` | Phải là `authorization_code` đối với luồng này |
| Client identity | Cùng client đã được cấp code; confidential client xác thực theo phương thức đăng ký |
| Code tồn tại, còn hạn | Code hợp lệ, chưa hết hạn và chưa bị sử dụng |
| Redirect URI | Khớp URI được dùng trong authorization request khi áp dụng; tuân thủ ràng buộc đăng ký |
| PKCE | `BASE64URL(SHA256(ASCII(code_verifier)))` khớp `code_challenge` lưu cùng code |
| Quyền và resource | Không vượt quá scope/audience đã được AS cho phép |
| Chống replay | Chỉ một lần token exchange thành công cho một code |

Nếu vi phạm, AS phải **không cấp token** và trả lỗi phù hợp như `invalid_grant` hoặc `invalid_client` theo tình huống. Việc kiểm tra code/PKCE/redirect URI **không thể giao cho Resource Server**, bởi RS chỉ nhận access token ở bước sau.

## 6. AS phát hành opaque access token

Khi token exchange hợp lệ, AS có thể trả token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_b6L7uG8mR0D4wT9...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rft_G2q6Vx9..."
}
```

**Các giá trị trên là minh họa.** `expires_in` tính bằng **giây** từ thời điểm cấp response; ở đây 600 giây là 10 phút. `refresh_token` **không bắt buộc**: AS chỉ phát refresh token khi chính sách, loại client, yêu cầu cấp quyền và cơ chế bảo vệ cho phép. Token response cho client cần được bảo vệ qua TLS, không cache công khai và không ghi token trong log.

Nếu AS **không cấp** refresh token, response có thể hoàn toàn không có trường `refresh_token`. Nếu scope cấp khác scope yêu cầu, client cần đọc thông tin scope thực tế đã được cấp theo OAuth token response; không suy luận client luôn được toàn bộ scope đã xin.

### Chuỗi opaque access token được tạo thế nào?

Một triển khai thường sinh một **token handle có entropy cao** bằng CSPRNG, rồi liên kết với bản ghi trạng thái và metadata tại AS. Có thể lưu **HMAC/fingerprint của token** làm khóa tra cứu, tránh lưu raw bearer token không cần thiết.

Ví dụ bảng dữ liệu nội bộ (không phải response cho client hoặc chuẩn bắt buộc):

| Thuộc tính bản ghi | Giá trị minh họa | Mục đích |
|---|---|---|
| Fingerprint token | `HMAC(token)` | Tra cứu handle mà không cần lưu raw token |
| `client_id` | `orders-web` | Liên hệ token với client được cấp |
| `sub` | `user-123` | Chủ thể được cấp quyền |
| `scope` | `orders:read` | Quyền đã được AS cho phép |
| `aud` / resource | `https://api.example.com/orders` | Ràng buộc nơi sử dụng token |
| `issued_at`, `expires_at` | Mốc phát hành, hết hạn | Xác định thời hạn token |
| `revoked` | `false` | Theo dõi trạng thái vô hiệu hóa trước hạn |
| Phiên/grant | Tham chiếu ủy quyền | Áp dụng chính sách thu hồi theo phiên hoặc client |

**Opaque token không có định dạng chuỗi chuẩn bắt buộc.** Prefix `opq_` trong ví dụ chỉ giúp đọc tài liệu. RS không được coi chuỗi có prefix đúng là token hợp lệ, hoặc cố giải mã những bit bên trong để tự quyết định quyền.

Với hệ thống phát hành nhiều audience, AS phải tránh cấp token có phạm vi quá rộng. **Access token cho Orders API không mặc nhiên được dùng ở Billing API.** Nếu hỗ trợ RFC 8707, `resource` là một cách để client chỉ định resource mục tiêu; nếu không, audience vẫn phải được AS xác định theo hợp đồng và chính sách của hệ thống.

## 7. Từ cấp token đến xác minh tại Resource Server

Sau khi nhận access token, client gọi Orders API:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_b6L7uG8mR0D4wT9...
```

Vì access token **opaque đối với Resource Server**, API không thể lấy `sub`, `scope`, `aud` hay `exp` từ chuỗi token bằng một thao tác giải mã tin cậy. Thay vào đó, RS gọi introspection endpoint đã cấu hình của AS, ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_b6L7uG8mR0D4wT9...&token_type_hint=access_token
```

AS xác thực và cấp quyền cho RS đang hỏi; nếu token đang hoạt động trong ngữ cảnh kiểm tra và metadata được phép công bố, AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000,
  "token_type": "Bearer"
}
```

Đây là **ví dụ**. Theo RFC 7662, `active` là trường quan trọng cốt lõi; `scope`, `sub`, `aud`, `exp`, `iss` và các metadata khác là **tùy chọn tùy AS/chính sách**. Nếu RS cần thông tin để kiểm tra audience hoặc scope nhưng AS không cung cấp hay không có bảo đảm tương đương theo hợp đồng, RS **không được tự chấp nhận token**.

### RS kiểm tra theo những tầng nào?

1. **Hiệu lực và nguồn tin cậy:** response đến từ đúng AS đã cấu hình, `active` là boolean `true`, issuer/tenant hợp lệ và các điều kiện thời gian thỏa mãn.
2. **Audience:** token được cấp cho **Orders API**, không phải Billing API hay một resource khác.
3. **Scope:** endpoint `GET /orders/ord-42` cần `orders:read` và token có đúng scope đó.
4. **Quyền dữ liệu:** `user-123` hoặc client tương ứng có được đọc **đơn hàng `ord-42` cụ thể** không?

```mermaid
flowchart TD
    A["Resource Server nhận Bearer token"] --> B{"Token được AS xác minh đang active?"}
    B -- Không --> X["Từ chối token"]
    B -- Có --> C{"Đúng issuer/tenant và audience?"}
    C -- Không --> Y["Từ chối"]
    C -- Có --> D{"Đủ scope cho endpoint?"}
    D -- Không --> Z["403 insufficient_scope"]
    D -- Có --> E{"Có quyền trên bản ghi?"}
    E -- Không --> F["403/404 theo chính sách"]
    E -- Có --> G["Cho phép trả dữ liệu"]
```

**Token đã được phát hành thành công không phải điều kiện đủ để đọc mọi tài nguyên.** AS cấp quyền ở phạm vi OAuth; RS vẫn là nơi kiểm tra phân quyền nghiệp vụ, ownership, ACL và tenant.

## 8. Thời hạn, vòng đời và thu hồi token đã cấp

Luồng phát hành cần xác định **vòng đời của từng loại giá trị**:

| Giá trị | Đặc tính | Nơi dùng |
|---|---|---|
| Authorization code | **Ngắn hạn, một lần sử dụng**; bind với client, redirect URI, PKCE | Chỉ token endpoint |
| Opaque access token | Thời hạn tùy chính sách; có thể bị thu hồi sớm | Resource Server |
| Refresh token (nếu cấp) | Thường sống lâu hơn, bị ràng buộc với client/grant; cần biện pháp chống đánh cắp/replay | Chỉ token endpoint |
| Phiên người dùng tại AS | Có thời hạn/chính sách độc lập | Quy trình ủy quyền và xác thực người dùng |

AS quyết định thời hạn access token phù hợp mức độ rủi ro, nhu cầu tải và trải nghiệm. Access token sống ngắn giảm khoảng thời gian dùng được nếu bị lộ, nhưng làm client cần xin hoặc làm mới token thường xuyên hơn. Việc **thu hồi refresh token** có làm các access token đã phát hành không hợp lệ ngay hay không **phụ thuộc chính sách AS**; không suy luận tự động từ một thao tác đăng xuất.

### Khi người dùng bị khóa hoặc token bị thu hồi

Nếu access token bị AS đánh dấu thu hồi, lần introspection tiếp theo có thể trả:

```json
{"active": false}
```

RS phải từ chối token. Nhưng nếu RS cache kết quả `active: true`, trạng thái thu hồi có thể **chưa được thấy ngay**. Tốc độ thu hồi tại RS phụ thuộc TTL cache, sự kiện invalidation và độ trễ đồng bộ AS.

Ví dụ giả định:

```text
10:00:00  RS introspect -> active: true; cache 30 giây
10:00:08  AS thu hồi access token
10:00:18  RS có thể dùng cache active còn hạn
10:00:30  Cache hết TTL
10:00:31  RS introspect lại -> active: false
```

Khi đó RS có thể tiếp tục nhận token đã thu hồi khoảng **23 giây** sau quyết định ở AS. Để đạt yêu cầu thu hồi nghiêm ngặt, TTL và cơ chế đồng bộ/invalidation phải được đo trên toàn bộ hệ thống.

### Refresh token và các loại client

Nếu cấp refresh token cho **public client**, cần phương án phát hiện chống phát lại, điển hình là **refresh token rotation** hoặc **sender-constraining** theo chính sách bảo mật hiện đại. Refresh token phải ràng buộc với client và scope/resource đã cấp, được bảo vệ tại nơi lưu trữ; token endpoint phải từ chối refresh token bị thu hồi, hết hạn hoặc bị phát lại theo thiết kế.

Confidential client cũng phải bảo vệ refresh token ở backend và không nhúng vào frontend. Không dùng refresh token trực tiếp tại Resource Server.

## 9. Caching và tính sẵn sàng sau khi token được cấp

**Token issuance** xảy ra ở AS, nhưng hành vi của RS trong suốt thời gian token được sử dụng quyết định token có được chấp nhận đúng lúc hay không. Với opaque token, introspection là một phụ thuộc trực tuyến khi RS chưa có kết quả xác minh còn hiệu lực.

### Nguyên tắc cache introspection

- Cache `active: true` chỉ trong **TTL được phép** và không kéo dài quá `exp` nếu mốc này được biết và đáng tin cậy.
- Cache key phải phân biệt **AS/issuer, tenant, ngữ cảnh RS và quyền introspection**, không dùng kết quả của token ở Orders API để cấp quyền cho Billing API.
- Không log raw bearer token; dùng fingerprint/HMAC bảo vệ phù hợp nếu cần khóa cache hoặc correlation.
- Nếu cache `active: false`, chỉ cache rất ngắn theo chính sách; **không lưu timeout hoặc HTTP 5xx như kết quả token không hoạt động**.
- Cache trạng thái token không thay thế kiểm tra quyền theo dữ liệu nghiệp vụ có thể thay đổi độc lập.
- Không tự sử dụng cache **quá TTL** khi AS lỗi, trừ khi có chính sách chấp nhận rủi ro cụ thể, giới hạn rõ và được kiểm chứng.

### Xử lý lỗi của AS

| Tình huống | Nhận định | Quyết định ở RS |
|---|---|---|
| `active: true`, cache/response hợp lệ | Có trạng thái token đáng tin cậy | Kiểm tra audience, scope, quyền nghiệp vụ |
| `active: false` | Token không được xác nhận hoạt động | Từ chối |
| HTTP `401` từ introspection endpoint | RS xác thực với AS sai | Không cấp quyền; báo lỗi cấu hình/phụ thuộc |
| AS timeout hoặc HTTP `5xx`, cache miss | **Không có bằng chứng xác minh mới** | Mặc định **fail closed**, trả lỗi dịch vụ phù hợp |
| AS timeout nhưng cache còn hạn | Metadata đã xác minh còn giá trị theo chính sách | Có thể dùng cache, tiếp tục kiểm tra đầy đủ quyền |
| Response sai schema hoặc thiếu trường bắt buộc | Không có kết quả đủ tin cậy | Không cấp quyền |

**Fail closed** không có nghĩa lỗi kết nối AS luôn là HTTP 401 cho client. `401 Unauthorized` thường dành cho token không hợp lệ; `403 Forbidden` thường dùng cho thiếu scope/quyền; `503 Service Unavailable` có thể phù hợp với lỗi phụ thuộc tạm thời. Phân loại đúng giúp không tạo sự cố đăng xuất giả khi AS quá tải.

Để RS và AS vận hành ổn định, cần timeout, retry giới hạn, circuit breaker, connection pooling, kiểm soát burst, đo p95/p99 introspection và giám sát thời gian phát hiện thu hồi. Một vòng lặp retry không giới hạn trong token request hay introspection có thể làm AS quá tải nặng hơn.

## 10. Các kiểu client và cách dùng authorization code grant

Authorization code grant không chỉ dành cho một ứng dụng web truyền thống. Điều quan trọng là **client có thể giữ bí mật hay không**, callback được bảo vệ ra sao và token lưu ở đâu.

| Kiểu client | Đặc điểm | Yêu cầu chính |
|---|---|---|
| **Web backend / confidential client** | Server có thể bảo vệ credential và nhận callback | Xác thực client tại token endpoint, PKCE, kiểm tra state, bảo vệ cookie phiên và token backend |
| **Native app** | Chương trình phân phối tới thiết bị người dùng, không giữ được secret an toàn | Public client + PKCE, dùng browser ngoài phù hợp, đăng ký callback an toàn, không nhúng client secret |
| **Single-page application (SPA)** | Mã chạy trong browser, không giữ client secret | Public client + PKCE; giảm thiểu rủi ro XSS và lưu token; cân nhắc mô hình Backend for Frontend |
| **Backend for Frontend (BFF)** | Backend thực hiện flow/token exchange, browser chủ yếu giữ session cookie được bảo vệ | Backend giữ access/refresh token, bảo vệ phiên và chống CSRF; giảm việc token nằm trong JS phía browser |

**Client secret đặt trong JavaScript của SPA hoặc mã ứng dụng native không chứng minh client là confidential.** Tên biến `CLIENT_SECRET` không làm cho secret phân phối đến người dùng trở thành bí mật. PKCE là cơ chế ràng buộc code cần thiết, nhưng các lớp bảo vệ nơi lưu token, chống XSS, redirect URI và session vẫn phải được triển khai.

### Authorization code grant khác login OpenID Connect thế nào?

**OAuth 2.0 authorization code grant** trả lời bài toán **client nhận quyền gọi resource server**. **OpenID Connect (OIDC)** bổ sung lớp **xác thực người dùng cho client**, thường qua `openid` scope và **ID token**. Một OIDC code flow có thể trả ID token cùng access token; client phải xác minh ID token theo quy định OIDC và **không gửi ID token làm Bearer access token tới API**.

Không suy luận OAuth access token tự nó là thông tin xác thực đăng nhập của ứng dụng. Nếu cần biết người dùng đã đăng nhập và danh tính đăng nhập, phải thiết kế luồng xác thực tương ứng.

## 11. Những nguy cơ và cách bảo vệ quy trình cấp token

Authorization code grant có nhiều điểm tương tác với browser, redirect và token endpoint. Bảo vệ từng điểm sẽ tạo nên một luồng end-to-end an toàn:

| Nguy cơ | Ví dụ | Kiểm soát |
|---|---|---|
| **Code interception** | Authorization code bị lấy ở callback hoặc từ một handler khác | PKCE S256, code một lần/ngắn hạn, đăng ký redirect URI chặt chẽ |
| **Login CSRF / unsolicited callback** | Client bị ép tiếp nhận response không thuộc giao dịch do mình khởi tạo | `state` khó đoán, ràng buộc phiên và kiểm tra đúng giá trị; quản lý transaction |
| **Authorization server mix-up** | Client nhận response từ AS khác dự kiến trong hệ thống nhiều AS | Gắn phiên với issuer dự kiến, xác minh issuer response khi hỗ trợ, dùng token endpoint đúng AS |
| **Open redirect** | Kẻ tấn công khiến code gửi tới URL do họ điều khiển | URI đăng ký chính xác; không chấp nhận redirect tùy ý/wildcard |
| **Code replay** | Cùng code được dùng hai lần | Code một lần dùng, thao tác tiêu thụ nguyên tử, phát hiện bất thường |
| **PKCE downgrade** | Chuyển từ S256 sang cơ chế yếu hơn hoặc bỏ PKCE | AS yêu cầu PKCE S256 theo chính sách; bind challenge với code |
| **Client impersonation** | Credential confidential client lộ hoặc public app giả dùng secret | Xác thực client đúng phương thức; rotation; không nhúng secret trong public app |
| **Token leakage** | Access/refresh token lọt qua URL, log, browser storage hoặc XSS | TLS, giảm lộ token, bảo vệ lưu trữ, redaction, cân nhắc BFF |
| **Overbroad scope/audience** | Client lấy token dùng được cho quá nhiều API | Scope tối thiểu, ràng buộc resource/audience, chính sách AS và RS |
| **Token replay** | Người khác dùng bearer token đã bị đánh cắp | TLS, thời hạn ngắn, thu hồi; có thể dùng sender-constrained token như mTLS/DPoP |
| **Lỗi AS hoặc DB token** | Endpoint phát hành/introspection quá tải | Giới hạn tải, retry kiểm soát, bảo vệ kho trạng thái, monitoring, fail closed |
| **Cross-tenant access** | Token tenant A được RS tenant B chấp nhận | Ràng buộc issuer/tenant/audience, phân quyền tài nguyên, tách ngữ cảnh cache |

**Chú ý:** PKCE ngăn kẻ chỉ có code đổi token trái phép, nhưng không xóa rủi ro từ **client hoàn toàn bị chiếm quyền**, XSS có thể truy cập verifier hoặc token, hoặc redirect URI/callback cấu hình sai. Các lớp bảo vệ này bổ sung nhau.

## 12. Một tình huống đầy đủ: xem đơn hàng của người dùng

Giả sử sản phẩm có:

- Web client `https://app.example.com` với callback `https://app.example.com/oauth/callback`.
- AS `https://auth.example.com`.
- RS `https://api.example.com/orders`.
- Người dùng `user-123` muốn xem đơn hàng `ord-42`.
- Client xin `orders:read`, AS dự kiến cấp một **opaque access token** 10 phút.

**Bước 1 — Khởi tạo.** Client tạo `state` và PKCE verifier/challenge rồi redirect browser tới AS với `response_type=code`, đúng `client_id`, `redirect_uri`, `scope` và challenge.

**Bước 2 — Ủy quyền.** AS xác thực người dùng, kiểm tra client/resource/scope và cấp authorization code chỉ dùng một lần. Browser được redirect về callback có `code`, `state`.

**Bước 3 — Đổi code.** Client so sánh `state`, kiểm tra AS đúng dự kiến rồi gọi token endpoint qua TLS, gửi code và verifier. AS kiểm tra client, redirect URI, PKCE và tình trạng code.

**Bước 4 — Phát hành.** AS sinh opaque access token ngẫu nhiên, liên kết với `user-123`, `orders:read`, audience Orders API và thời hạn 10 phút. Client nhận token response qua kênh phù hợp.

**Bước 5 — Gọi API.** Client gửi Bearer token đến Orders API. RS introspect qua AS hoặc đọc cache còn hạn, kiểm tra `active`, audience, scope và thời hạn.

**Bước 6 — Kiểm tra nghiệp vụ.** Orders API xác minh `ord-42` thuộc user/tenant được phép. Nếu token hợp lệ mà user không có quyền trên `ord-42`, RS vẫn từ chối.

**Bước 7 — Thu hồi.** Khi AS thu hồi access token, lượt introspection mới có thể trả `active: false`. Nếu RS đang cache kết quả dương, thời gian phát hiện phụ thuộc TTL và invalidation đã được thiết kế.

### Các ranh giới kiểm tra theo từng bước

| Bước | Phải chứng minh điều gì? | Bên chịu trách nhiệm |
|---|---|---|
| Đăng ký ứng dụng | `client_id` và redirect URI hợp lệ | AS |
| Authorization request | Quyền, scope, resource và sự chấp thuận phù hợp | AS |
| Callback | `state` và giao dịch/issuer chính xác | Client |
| Token exchange | Code còn hạn/chưa dùng; client, PKCE, redirect URI đúng | AS |
| Token issuance | Token ngẫu nhiên, thời hạn/scope/audience đủ chặt | AS |
| API request | Token còn hoạt động, đúng audience/scope | RS + AS introspection |
| Tài nguyên cụ thể | Chủ thể/client có quyền trên dữ liệu được yêu cầu | RS |
| Thu hồi và lỗi | RS phát hiện thay đổi trong giới hạn chính sách, không tự cấp quyền khi chưa xác minh | AS + RS |

## 13. Lỗi thường gặp và cách phân biệt

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Authorization code cũng chính là access token.” | Code chỉ dùng ở token endpoint để **lấy** token; access token mới được dùng tại RS |
| “Authorization code grant luôn cấp JWT.” | Grant và định dạng token độc lập; AS có thể cấp opaque access token |
| “Confidential client có secret thì không cần PKCE.” | PKCE vẫn là lớp bảo vệ code interception quan trọng và nên được triển khai |
| “Cứ có callback `code` là đổi được token.” | Client phải kiểm tra `state`/giao dịch; AS kiểm tra code, PKCE, client, redirect URI |
| “Client xin scope nào thì được scope đó.” | AS có thể giới hạn hoặc từ chối; client và RS phải sử dụng scope thực tế đã được cấp |
| “Có `active: true` là đọc được mọi đơn hàng.” | RS còn kiểm tra audience, scope, quyền trên tài nguyên và tenant |
| “Logout luôn hủy ngay mọi access token.” | Cơ chế thu hồi phụ thuộc AS; cache RS có thể trì hoãn phát hiện |
| “Refresh token mang tới API sẽ nhận dữ liệu.” | Refresh token dùng với AS/token endpoint, không dùng thay access token |
| “AS timeout thì token chắc chắn đã hết hạn.” | Timeout là lỗi xác minh; không phải trạng thái token |
| “Opaque không thể bị đánh cắp vì không đọc được.” | Bearer token vẫn là bí mật; ai sở hữu có thể thử dùng khi còn hiệu lực |
| “JWT có chữ ký hợp lệ là được mọi RS chấp nhận.” | Mỗi RS vẫn kiểm tra issuer, audience, scope, thời gian và phân quyền nghiệp vụ |

## 14. Bài tự kiểm tra

**Câu 1.** Client nhận `code=cd_123` từ callback, nhưng `state` không trùng giao dịch đang chờ. Có nên gửi code tới token endpoint không?

**Đáp án:** Không. Client phải từ chối response không khớp giao dịch, không tiếp tục đổi code. Cần giám sát và xử lý lỗi theo chính sách chống CSRF/response injection.

**Câu 2.** Kẻ tấn công lấy được code trên callback, nhưng không biết `code_verifier` của giao dịch dùng PKCE S256. Điều gì xảy ra?

**Đáp án:** AS sẽ không đổi code thành token nếu verifier thiếu hoặc không khớp challenge đã lưu. Các điều kiện khác như client và redirect URI vẫn cần kiểm tra đầy đủ.

**Câu 3.** Client xin `orders:read orders:write`, nhưng AS chỉ cấp `orders:read`. Token có được gọi endpoint sửa đơn hàng không?

**Đáp án:** Không. RS phải kiểm tra scope thực tế của token, không tin danh sách scope client đã *xin*. Endpoint sửa yêu cầu quyền tương ứng như `orders:write`.

**Câu 4.** AS phát hành opaque access token cho Orders API. Billing API introspect token và nhận `active: true`. Billing API có nên cấp quyền không?

**Đáp án:** Không dựa vào `active` đơn lẻ. Token không dành cho Billing API nên bị từ chối khi kiểm tra audience; scope và quyền dữ liệu cũng phải phù hợp.

**Câu 5.** Sau khi access token bị thu hồi, RS tiếp tục chấp nhận token từ cache dương trong 45 giây. Có phải AS phát hành token sai?

**Đáp án:** Chưa đủ căn cứ kết luận như vậy. Cửa sổ chấp nhận trạng thái cũ là hệ quả cache và đồng bộ; phải xem TTL, giới hạn phát hiện thu hồi mà hệ thống cam kết và chính sách invalidation.

**Câu 6.** AS trả HTTP 503 khi RS gọi introspection và cache token đã hết hạn. RS có thể dùng trạng thái `active: true` của hôm trước để tiếp tục phục vụ không?

**Đáp án:** Mặc định **không**. RS không có bằng chứng còn hiệu lực, phải fail closed và trả lỗi dịch vụ phù hợp. Dùng dữ liệu stale chỉ được phép theo chính sách rủi ro đặc biệt, có giới hạn rõ.

## 15. Checklist khi triển khai authorization code grant với opaque token

- [ ] Client đã đăng ký `client_id`, redirect URI chính xác và loại client đúng thực tế.
- [ ] Authorization request dùng **`response_type=code`**, scope tối thiểu, audience/resource đúng chính sách.
- [ ] `state` được sinh ngẫu nhiên, lưu theo giao dịch và kiểm tra chính xác tại callback.
- [ ] PKCE **S256** được sử dụng và ràng buộc với code; verifier được giữ an toàn.
- [ ] AS kiểm tra client, redirect URI, code còn hạn, code chưa dùng và PKCE trước khi cấp token.
- [ ] Authorization code ngắn hạn, một lần dùng, có thao tác tiêu thụ chống race/replay.
- [ ] Confidential client giữ credential phía backend; public client không nhúng secret giả bảo mật.
- [ ] AS phát hành opaque access token với entropy đủ cao; metadata gồm phạm vi, audience, thời hạn và trạng thái theo hợp đồng.
- [ ] Refresh token, nếu cấp, có chính sách lưu trữ, rotation/sender-constraining khi cần và thu hồi rõ ràng.
- [ ] Access token không xuất hiện trong callback URL, log, URL truy vấn, metric label hoặc exception.
- [ ] RS xác minh token qua AS/introspection tin cậy, kiểm tra `active`, issuer/tenant, audience, scope và quyền trên bản ghi.
- [ ] Cache introspection có TTL giới hạn, không vượt `exp`, tách nguồn AS/tenant/ngữ cảnh.
- [ ] AS lỗi, token bị thu hồi, code bị replay, sai `state`/PKCE/redirect URI được kiểm thử riêng.
- [ ] Có giám sát issuance, token exchange errors, introspection, độ trễ thu hồi và quy trình đổi credential.

## Ghi nhớ

**Authorization code grant là quy trình client nhận access token qua một authorization code ngắn hạn, một lần sử dụng, được bảo vệ bởi PKCE và các kiểm tra giao dịch/redirect/client.** AS đánh giá quyền và phát hành token; nếu phát hành **opaque access token**, nó quản lý trạng thái và metadata để RS xác minh qua introspection. **Resource Server** vẫn phải kiểm tra `audience`, `scope`, thời hạn và phân quyền theo tài nguyên. Việc phát hành token an toàn chỉ hoàn chỉnh khi vòng đời thu hồi, TTL cache và hành vi khi AS không khả dụng đã được thiết kế rõ.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252); [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207).
