# Authorization Code trong OAuth 2.0

**Chương:** Mô hình OAuth2  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Authorization Code** là một luồng cấp quyền của OAuth 2.0, trong đó ứng dụng (OAuth Client) đưa người dùng tới Authorization Server để xác thực và chấp thuận phạm vi truy cập, sau đó nhận một **authorization code ngắn hạn, chỉ dùng một lần**. Client đổi code tại token endpoint để lấy access token. Với thiết kế hiện đại, luồng này nên đi cùng **Proof Key for Code Exchange (PKCE)** để ràng buộc authorization code với chính yêu cầu khởi tạo luồng.

Điều quan trọng với mô-đun opaque token: **Authorization Code là cách *lấy* access token; opaque token là một cách *biểu diễn* access token**. Sau khi code được đổi, Authorization Server có thể phát hành opaque access token hoặc access token tự chứa như JWT. Việc Resource Server xác minh opaque token bằng **introspection** là bước tiếp theo, độc lập với việc Client đã nhận token bằng luồng nào.

## 1. Bài toán Authorization Code giải quyết

Hãy xét một ứng dụng quản lý đơn hàng cần gọi `orders-api` thay mặt nhân viên. Nếu ứng dụng yêu cầu người dùng đưa mật khẩu trực tiếp cho mình, ứng dụng có thể nhìn thấy thông tin đăng nhập và khó hỗ trợ đăng nhập đa yếu tố hay chính sách xác thực tập trung. Nếu access token được trả về trực tiếp qua URL chuyển hướng của trình duyệt, token có nguy cơ xuất hiện ở những nơi không mong muốn như lịch sử duyệt web, log, hoặc quá trình xử lý redirect.

Authorization Code giải quyết bằng **hai chặng có vai trò khác nhau**:

1. **Chặng qua trình duyệt (front channel):** Client chuyển người dùng đến Authorization Server. Sau đăng nhập/chấp thuận, Authorization Server chuyển trình duyệt về Client kèm **code**, không phải access token.
2. **Chặng đổi token (token endpoint):** Client gửi code cùng bằng chứng PKCE và, với confidential client, thông tin xác thực client. Authorization Server kiểm tra rồi mới trả access token.

Code vẫn là thông tin nhạy cảm: một kẻ tấn công có được code có thể cố đổi nó lấy token. Vì vậy, thiết kế cần **code chỉ dùng một lần, tồn tại ngắn, ràng buộc với client/redirect URI, PKCE và kiểm tra `state`**. Luồng này giảm đáng kể việc đưa access token qua URL redirect, nhưng không tự động bảo vệ token khỏi mọi kiểu đánh cắp về sau.

### Phân biệt các giá trị thường bị nhầm lẫn

| Giá trị | Dùng để làm gì? | Ai thường nhận và sử dụng? |
|---|---|---|
| **Authorization code** | Bằng chứng tạm thời để đổi lấy token; ngắn hạn, dùng một lần. | Client nhận qua redirect rồi gửi đến token endpoint. |
| **Access token** | Đại diện quyền được cấp để gọi tài nguyên; có thời hạn và giới hạn quyền. | Client gửi đến Resource Server. |
| **Opaque access token** | Access token dạng chuỗi không tự biểu lộ claims; AS quản lý trạng thái có thẩm quyền. | Client chuyển như một bearer token; RS thường gọi introspection. |
| **Refresh token** | Xin access token mới theo chính sách AS; có thể không được cấp. | Client lưu và sử dụng tại token endpoint, không gửi cho API. |
| **ID token (OpenID Connect)** | Thông tin xác thực danh tính người dùng theo OIDC. | OIDC Client kiểm tra và sử dụng theo giao thức OIDC; không dùng thay access token để gọi API. |

OAuth 2.0 chủ yếu là **ủy quyền truy cập**. Để chuẩn hóa chức năng *đăng nhập* và danh tính người dùng, thường sử dụng lớp **OpenID Connect (OIDC)** bên trên OAuth 2.0.

## 2. Vai trò và kênh giao tiếp

| Vai trò | Ví dụ | Trách nhiệm |
|---|---|---|
| Resource Owner | Nhân viên sử dụng hệ thống. | Đăng nhập và, khi được yêu cầu, chấp thuận quyền truy cập. |
| Client | Web backend, ứng dụng di động hoặc SPA. | Bắt đầu luồng, lưu trạng thái giao dịch, đổi code lấy token và gọi API. |
| Authorization Server (AS) | `auth.example.test` | Xác thực người dùng, kiểm tra yêu cầu, phát code và token, quản lý quyền/token. |
| Resource Server (RS) | `orders-api` | Chỉ chấp nhận token phù hợp với tài nguyên và quyền của endpoint; áp dụng chính sách nghiệp vụ. |

**Confidential client** có thể giữ an toàn thông tin xác thực client, điển hình là ứng dụng có backend. **Public client** như ứng dụng di động hoặc JavaScript chạy trong trình duyệt không thể giữ bí mật client secret đáng tin cậy. Cả hai có thể dùng Authorization Code với PKCE, nhưng cách xác thực client và cách lưu token khác nhau.

Ví dụ tiếp theo dùng **web application có backend** làm Client để thể hiện rõ chặng đổi code tại server. Với SPA hoặc ứng dụng di động, client vẫn sử dụng PKCE nhưng **không nhúng client secret vào mã chạy trên thiết bị người dùng**.

## 3. Toàn bộ luồng Authorization Code + PKCE

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as OAuth Client (backend)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    U->>B: Mở trang đơn hàng
    B->>C: Bắt đầu yêu cầu cấp quyền
    C->>C: Tạo state, code_verifier và code_challenge
    C-->>B: Redirect đến /authorize (scope, state, challenge)
    B->>AS: GET /authorize
    AS->>U: Đăng nhập và xác nhận quyền nếu cần
    AS-->>B: Redirect về callback?code=...&state=...
    B->>C: Gọi callback có code và state
    C->>C: Đối chiếu state và giao dịch đã tạo
    C->>AS: POST /token với code, code_verifier, xác thực client
    AS->>AS: Kiểm code, redirect_uri, client và PKCE
    AS-->>C: access_token (ví dụ opaque), expires_in, scope
    C->>RS: GET /orders + Bearer access_token
    RS->>AS: Introspect opaque access token
    AS-->>RS: active, aud, scope, exp, sub...
    RS->>RS: Kiểm quyền và chính sách nghiệp vụ
    RS-->>C: Dữ liệu đơn hàng nếu được phép
    C-->>B: Kết quả ứng dụng
```

**Điểm chuyển giao quan trọng:** browser chỉ mang authorization code về callback; token được trao qua token endpoint dùng kết nối HTTPS. Ở mô hình backend, Client giữ access token phía server. Trong mô hình SPA, mã JavaScript có thể nhận token từ token endpoint trực tiếp; PKCE không làm token tự động "vô hình" đối với JavaScript của ứng dụng.

## 4. Từng bước triển khai có kiểm soát

### Bước 0: Đăng ký client và cấu hình

Trước khi chạy luồng, Client cần được đăng ký với AS:

- `client_id` định danh Client; **không phải bí mật**.
- Một hoặc nhiều `redirect_uri` đã đăng ký chính xác, ví dụ `https://app.example.test/oauth/callback`.
- Danh sách grant/response type được cho phép; ở đây là `authorization_code` và `response_type=code`.
- Phương thức xác thực client tại token endpoint: client secret, private key hoặc cơ chế khác nếu là confidential client; public client thường không có bí mật này.
- Cấu hình endpoint `authorization`, `token`, issuer đáng tin cậy và chính sách scope/audience của AS.

Không lấy endpoint bằng cách ghép chuỗi tùy ý từ đầu vào người dùng. Với hệ thống hỗ trợ discovery, Client có thể dùng metadata AS đã được kiểm tra để thiết lập endpoint. Client không được chấp nhận redirect URI tùy ý chỉ vì URL trông giống tên miền hợp lệ.

### Bước 1: Tạo state và PKCE cho *mỗi lượt cấp quyền*

Client sinh:

- **`state`:** chuỗi ngẫu nhiên khó đoán, liên kết với phiên hoặc giao dịch cấp quyền. Sau redirect, Client so sánh với giá trị đã lưu để chống giả mạo luồng và xử lý nhầm callback.
- **`code_verifier`:** chuỗi ngẫu nhiên đủ entropy, dài từ **43 đến 128 ký tự** theo tập ký tự hợp lệ của RFC 7636; chỉ Client giữ để dùng lúc đổi code.
- **`code_challenge`:** kết quả tính từ verifier, thường bằng `BASE64URL(SHA256(ASCII(code_verifier)))`, bỏ ký tự padding `=`. Phương thức là **`S256`**.

```text
code_verifier   = chuỗi bí mật ngẫu nhiên riêng cho giao dịch
code_challenge  = BASE64URL(SHA256(ASCII(code_verifier)))
challenge_method = S256
```

Không dùng lại một `code_verifier` cố định giữa các giao dịch. Với web backend, lưu verifier và state ở **session phía server** hoặc một kho trạng thái được bảo vệ. Không ghi verifier, authorization code, access token hoặc client secret vào log.

### Bước 2: Chuyển người dùng tới authorization endpoint

Ví dụ yêu cầu đã được định dạng để dễ đọc:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=RANDOM_STATE&code_challenge=BASE64URL_SHA256_VERIFIER&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

| Tham số | Ý nghĩa |
|---|---|
| `response_type=code` | Yêu cầu Authorization Code flow. |
| `client_id` | Client đã đăng ký ở AS. |
| `redirect_uri` | Callback được đăng ký và được AS kiểm tra. |
| `scope=orders:read` | Quyền truy cập được Client yêu cầu; AS có thể cấp phạm vi hẹp hơn. |
| `state` | Ràng buộc phản hồi với giao dịch khởi tạo; kiểm tra khi quay về. |
| `code_challenge`, `code_challenge_method=S256` | Ràng buộc code với verifier riêng của Client. |

Các giá trị `RANDOM_STATE` và `BASE64URL_SHA256_VERIFIER` chỉ là chỗ giữ chỗ minh họa; khi chạy thật phải sinh giá trị hợp lệ mới cho mỗi giao dịch.

**Audience không mặc định là `scope`.** OAuth 2.0 định nghĩa scope, nhưng cách yêu cầu token cho API đích tùy hợp đồng AS; nếu AS hỗ trợ **Resource Indicators (RFC 8707)**, Client có thể gửi tham số `resource`, ví dụ `https://orders.example.test`, để chỉ rõ tài nguyên đích. Không tự thêm `audience` vào mọi URL với giả định đó là tham số OAuth 2.0 phổ quát.

### Bước 3: AS xác thực và trả authorization code

AS xác thực người dùng theo chính sách (mật khẩu, SSO, MFA, v.v.), kiểm tra Client, redirect URI và quyền truy cập; có thể yêu cầu màn hình đồng ý. Khi thành công, AS chuyển browser về URL callback:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=CODE_9x7y2&state=RANDOM_STATE
```

Client phải đối chiếu `state` với giá trị gắn với session/giao dịch vừa tạo. Nếu không khớp, thiếu hoặc đã dùng, **dừng luồng và không đổi code**. Với Client giao tiếp với nhiều AS, cần chống **authorization server mix-up** bằng cách gắn giao dịch với đúng AS/issuer và kiểm tra thông tin issuer theo giao thức được hỗ trợ, ví dụ RFC 9207.

Authorization code là một bí mật tạm thời. Callback nên tránh đưa code vào nội dung HTML, log, analytics hoặc request sang bên thứ ba; sau khi xử lý, chuyển hướng tới URL sạch để giảm nguy cơ lộ code qua lịch sử, liên kết hoặc referrer.

### Bước 4: Client đổi code tại token endpoint

Backend gửi HTTP POST tới endpoint đã cấu hình. Ví dụ confidential client dùng HTTP Basic để xác thực client và gửi `code_verifier` trong form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-duoc-ma-hoa-base64>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_9x7y2&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&code_verifier=VERIFIER_DA_LUU
```

Ví dụ dùng placeholder, không phải cặp `code_verifier` / `code_challenge` có thể thực thi. **AS phải tính lại challenge** từ verifier và so sánh với challenge gắn vào code ban đầu; đồng thời kiểm tra client, redirect URI, thời hạn code và việc code đã được dùng chưa.

Ở public client, request thường có `client_id` trong body nhưng **không dùng client secret nhúng trong ứng dụng**. PKCE **không thay thế** xác thực client đối với confidential client; và client secret **không thay thế** PKCE.

Nếu tất cả kiểm tra thành công, AS có thể trả opaque access token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_tk_R7nQ8b5Kp2x9...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Ở đây `access_token` là opaque: Client không thể tự giải mã chuỗi để đọc `scope`, `sub`, `aud` hoặc `exp`. `expires_in=600` biểu thị thời gian hiệu lực tính bằng giây kể từ khi phản hồi được tạo. AS có thể cấp `refresh_token` theo chính sách, nhưng **không bắt buộc** chỉ vì Client dùng Authorization Code.

Token response phải được truyền qua HTTPS và bảo vệ khỏi cache không phù hợp. Client không hiển thị bearer token trong URL, log hoặc dữ liệu phân tích. Trường hợp dùng web backend, token có thể được lưu ở phía server và trình duyệt sử dụng session cookie được bảo vệ; ứng dụng vẫn phải chống CSRF/XSS theo mô hình triển khai.

### Bước 5: Gọi API bằng access token

Client gửi opaque token cho Resource Server qua Authorization header:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_tk_R7nQ8b5Kp2x9...
```

Resource Server **không kiểm "chữ ký JWT"** vì chuỗi này không phải JWT. Thay vào đó, theo chính sách hệ thống, RS hỏi AS qua **token introspection** (RFC 7662):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opa_tk_R7nQ8b5Kp2x9...&token_type_hint=access_token
```

Một phản hồi minh họa khi token đang hoạt động:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Trường `active` là trọng tâm của introspection; những trường còn lại phụ thuộc AS và hợp đồng với RS. RS cần:

1. Chỉ chấp nhận `active: true` từ introspection endpoint đáng tin cậy; `active: false` đồng nghĩa không chấp nhận token.
2. Kiểm tra token còn thời hạn, đáp ứng ràng buộc `audience` của `orders-api` và có scope `orders:read`. Nếu chính sách bắt buộc `aud` nhưng phản hồi thiếu, không được tự giả định token dành cho API này.
3. Kiểm tra quyền nghiệp vụ: người dùng có quyền xem **đơn hàng cụ thể** hay không; scope không thay thế phân quyền theo dữ liệu.

**Client nhận access token, còn Resource Server chịu trách nhiệm xác minh token.** Không coi việc Client đã hoàn tất Authorization Code flow là bằng chứng đủ để RS tin tưởng mọi yêu cầu về sau.

## 5. PKCE, state và client authentication bảo vệ những rủi ro khác nhau

| Rủi ro | Biện pháp chính | Giải thích |
|---|---|---|
| Kẻ tấn công lấy được authorization code khi redirect. | **PKCE S256** | Không có `code_verifier` gốc, kẻ tấn công khó đổi code lấy token. |
| Callback được đưa vào trình duyệt cho một giao dịch khác. | **`state` + ràng buộc session** | Client đối chiếu callback với giao dịch chính nó khởi tạo. |
| Redirect token/code sang tên miền không được tin cậy. | **Kiểm tra `redirect_uri` chính xác** | AS chỉ chuyển hướng đến callback đã đăng ký theo chính sách. |
| Kẻ tấn công giả làm confidential client tại token endpoint. | **Client authentication** | AS kiểm tra danh tính và phương thức xác thực client đã đăng ký. |
| Client gửi code đến nhầm Authorization Server. | **Ràng buộc issuer/AS** | Giao dịch gắn với AS chính xác, chống nhầm lẫn giữa nhiều AS. |
| Code cũ bị dùng lại. | **Code ngắn hạn, dùng một lần** | AS từ chối code hết hạn hoặc đã đổi. |
| Access token bị đánh cắp sau khi cấp. | **Bảo vệ bearer token, thời hạn ngắn, thu hồi và sender-constraining khi cần** | PKCE bảo vệ việc đổi code, không ràng buộc mặc định access token vào thiết bị. |

### PKCE hoạt động với một ví dụ có thể tự kiểm tra

RFC 7636 đưa ví dụ test vector cho phương thức `S256`:

```text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge (S256):
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

Client gửi **challenge** trong yêu cầu `/authorize`, sau đó gửi **verifier** tại `/token`. AS giữ phép ràng buộc này và chỉ phát token nếu chứng minh khớp. Client không chuyển verifier trong yêu cầu qua trình duyệt tới authorization endpoint.

### `state` và `nonce` có giống nhau không?

Không. `state` thuộc cơ chế tương quan request/response của OAuth 2.0 và giúp bảo vệ callback trước CSRF. `nonce` chủ yếu dùng trong **OpenID Connect** để ràng buộc ID token với yêu cầu xác thực, hạn chế replay theo ngữ cảnh OIDC. Authorization Code dùng cho OAuth 2.0 thuần túy **không bắt buộc có `nonce`**, còn khi dùng OIDC phải tuân thủ đúng các quy tắc OIDC tương ứng.

## 6. Vòng đời token sau Authorization Code

Authorization Code hoàn thành tại thời điểm AS cấp token. Từ đây hệ thống chuyển sang bài toán **quản lý access token**:

| Mối quan tâm | Cách xử lý với opaque access token |
|---|---|
| Hết hạn | AS quản lý thời hạn; RS dựa trên trạng thái introspection và thông tin hạn nếu được cung cấp. |
| Thu hồi | AS làm token không còn hiệu lực; những lần introspection mới có thể trả `active: false`. |
| Scope | RS kiểm tra phạm vi quyền được AS cấp, không chỉ phạm vi Client từng yêu cầu. |
| Audience | RS xác minh token đúng API đích, tránh dùng token của API khác. |
| Cache introspection | TTL phải được giới hạn bởi thời hạn token và chính sách thu hồi; cache cũ có thể làm chậm hiệu lực thu hồi. |
| AS gặp sự cố | RS không tự coi token là hợp lệ khi introspection timeout; áp dụng **fail closed** hoặc một chính sách dùng cache còn hạn đã được kiểm soát. |
| Làm mới token | Nếu AS cấp refresh token, Client sử dụng theo chính sách AS; refresh token không được gửi tới RS và phải được bảo vệ nghiêm ngặt. |

Ví dụ: AS cấp opaque access token sống 10 phút, RS cache kết quả `active: true` trong 20 giây. Nếu AS thu hồi token ngay sau khi kết quả được cache, RS có thể tiếp tục chấp nhận token gần 20 giây nữa, trừ khi có cơ chế vô hiệu hóa cache. Vì vậy, yêu cầu "thu hồi tức thì" cần được cụ thể hóa bằng mức độ trễ thu hồi chấp nhận được.

Nếu hệ thống cấp refresh token cho public client, cần áp dụng biện pháp bảo vệ mạnh theo chính sách và hướng dẫn bảo mật hiện hành, chẳng hạn **refresh token rotation** hoặc token ràng buộc người gửi. Việc có refresh token không làm access token cũ được tin tưởng vô hạn.

## 7. Các lỗi cần xử lý đúng

OAuth Client và Resource Server không nên gộp mọi lỗi thành "token không hợp lệ":

| Thời điểm | Tình huống | Xử lý điển hình |
|---|---|---|
| Authorization endpoint | Người dùng từ chối quyền; AS trả `error=access_denied` khi có thể redirect an toàn. | Hiển thị việc truy cập bị từ chối; không tự động lặp lại vòng xin quyền vô hạn. |
| Callback | `state` sai, thiếu hoặc đã dùng. | Dừng ngay giao dịch; không đổi code. |
| Token endpoint | Code hết hạn, đã dùng lại, sai redirect URI hoặc `code_verifier` không khớp; thường `invalid_grant`. | Hủy giao dịch và khởi tạo lại đăng nhập/cấp quyền khi phù hợp. |
| Token endpoint | Confidential client xác thực thất bại; thường `invalid_client`. | Kiểm tra cấu hình và bí mật client ở backend; không chuyển bí mật về browser. |
| Token endpoint | Scope không hợp lệ hoặc không được cho phép; có thể `invalid_scope`. | Sửa yêu cầu cấp quyền theo chính sách AS. |
| Introspection endpoint | AS trả `active: false`. | RS từ chối token theo chính sách bearer token, thường 401. |
| Introspection endpoint | Timeout, lỗi HTTP, phản hồi JSON không hợp lệ hoặc RS bị từ chối quyền introspect. | RS không cấp quyền theo phỏng đoán; phản hồi phù hợp lỗi phụ thuộc, ví dụ 503. |
| Resource Server | Token đang hoạt động nhưng thiếu scope hoặc bị chính sách nghiệp vụ chặn. | Thường 403; trả lỗi theo RFC 6750 và chính sách API. |

Không hiển thị authorization code, access token, refresh token, client secret hoặc `code_verifier` trong thông báo lỗi. Log cần thông tin tương quan giao dịch không nhạy cảm, loại lỗi và mức độ trễ, thay vì chuỗi token thật.

## 8. Những lựa chọn triển khai thường gặp

**Ứng dụng web có backend (confidential client):** backend tạo `state` và PKCE, xử lý callback, đổi code bằng client authentication và giữ token ở phía server. Browser dùng session cookie có thuộc tính bảo vệ phù hợp. Cách này giúp hạn chế việc đưa access token trực tiếp tới mã JavaScript chạy trên trình duyệt, nhưng backend vẫn phải xử lý session, CSRF, XSS và quyền truy cập.

**Single Page Application (public client):** SPA có thể dùng Authorization Code + PKCE với token endpoint hỗ trợ public client và chính sách CORS thích hợp. SPA không thể giữ client secret trong bộ mã nguồn phân phối tới người dùng. Mã JavaScript có thể nhận access token, vì vậy nguy cơ XSS và cách lưu token cần được xem xét kỹ. Một mô hình BFF (Backend for Frontend) có thể chuyển việc giữ token sang backend nếu kiến trúc cho phép.

**Ứng dụng di động (public client):** dùng Authorization Code + PKCE qua trình duyệt hệ thống hoặc cơ chế tương đương được khuyến nghị, rồi quay về ứng dụng bằng redirect URI được đăng ký. Không đưa mật khẩu vào WebView nhúng tùy ý hoặc gắn bí mật client cố định trong gói ứng dụng.

**Trao đổi service-to-service không có người dùng:** thường dùng grant **Client Credentials** nếu phù hợp; không cần tạo một luồng Authorization Code với redirect trình duyệt. Token cuối cùng của Client Credentials vẫn có thể là opaque và RS vẫn có thể introspect nó.

**Implicit flow:** cơ chế cũ có thể đưa access token qua front channel; theo thực hành bảo mật OAuth hiện đại, Authorization Code + PKCE là lựa chọn ưu tiên cho các Client có thể sử dụng luồng này.

## 9. Kịch bản tổng hợp: từ cấp code đến cho phép đọc đơn hàng

Giả sử Client `orders-web` cần đọc danh sách đơn hàng. Một thiết kế đáp ứng yêu cầu bảo mật có thể diễn ra như sau:

1. Client tạo `state` và PKCE `S256` mới, rồi yêu cầu `response_type=code` và `scope=orders:read` tại AS đáng tin cậy. Nếu AS hỗ trợ resource indicator, yêu cầu token dành cho `orders-api`.
2. Người dùng xác thực tại AS. AS cấp code ngắn hạn cho đúng client và callback đã đăng ký.
3. Client kiểm `state`, đổi code kèm verifier qua HTTPS. AS từ chối code hết hạn, đã dùng lại, sai callback hoặc sai PKCE.
4. AS cấp opaque access token có thời hạn và scope được phê duyệt. Client giữ an toàn và gửi token trong `Authorization: Bearer` khi gọi `orders-api`.
5. RS introspect token; kiểm tra `active`, `aud`, `scope`, thời hạn và quyền trên từng đơn hàng. Token dành cho `payments-api` không thể dùng để gọi `orders-api` dù đang `active: true`.
6. Khi tài khoản bị khóa, AS vô hiệu hóa các token liên quan. RS ngừng chấp nhận khi có trạng thái mới, theo giới hạn độ trễ cache đã thiết kế.

**Câu hỏi tự kiểm tra:** Nếu một authorization code đã được đổi thành công, kẻ tấn công lấy lại chính code đó có thể dùng tiếp không? **Không:** AS phải từ chối dùng lại code. Nếu kẻ tấn công đánh cắp *access token* sau khi code đã được đổi, PKCE có tự chặn việc dùng bearer token đó không? **Không:** cần các biện pháp bảo vệ và thu hồi access token tương ứng.

## 10. Ghi nhớ

- **Authorization Code + PKCE** là luồng cấp quyền phổ biến cho ứng dụng có người dùng và redirect; không đồng nghĩa với một định dạng access token cụ thể.
- **Code, access token, refresh token và ID token** có mục đích khác nhau. Không dùng code gọi API; không dùng ID token thay access token.
- **`state` bảo vệ ràng buộc callback**, **PKCE bảo vệ thao tác đổi code**, **client authentication xác thực confidential client**, còn **redirect URI chính xác** hạn chế chuyển hướng sai đích. Các biện pháp bổ trợ nhau.
- Authorization Server có thể phát hành **opaque access token** sau khi Client đổi code; **Resource Server introspect token** rồi kiểm tra `active`, audience, scope và quyền nghiệp vụ.
- Thiết kế đầy đủ phải tính tới thời hạn token, thu hồi, cache introspection, lỗi AS và nguy cơ bearer token bị đánh cắp.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
