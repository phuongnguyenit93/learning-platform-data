# OpenID Connect ở mức khái niệm xác thực danh tính

## 1. Cần xác thực người dùng, không chỉ cho phép gọi API

Một doanh nghiệp có cổng quản trị đơn hàng và một dịch vụ API giao vận. Người dùng mở cổng quản trị, bấm **Đăng nhập**, sau đó muốn xem các đơn thuộc tổ chức mình. Có ít nhất hai câu hỏi khác nhau:

1. **Ai đang đăng nhập vào cổng?** Ứng dụng cần một kết quả xác thực danh tính đáng tin cậy.
2. **Người đó được phép xem hoặc sửa đơn nào?** API và hệ thống nghiệp vụ cần kiểm tra quyền trên từng tài nguyên.

Nếu tự xây “đăng nhập” bằng cách gửi tên đăng nhập/mật khẩu đến mọi API, hệ thống sẽ phải giải quyết nhiều vấn đề khó: lưu mật khẩu, xác minh danh tính, đa yếu tố, quản lý phiên, thu hồi quyền, đăng nhập một lần (SSO), liên kết tài khoản và xử lý nguy cơ đánh cắp thông tin bí mật.

**OpenID Connect (OIDC)** giải quyết phần trọng tâm của bài toán đầu: nó là **lớp định danh/xác thực dựa trên OAuth 2.0**, giúp một ứng dụng nhận thông tin có thể kiểm chứng về **sự kiện xác thực người dùng** từ một **OpenID Provider** đáng tin cậy. Điều đó không đồng nghĩa OIDC tự quyết định quyền xem mọi đơn hàng.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là một **hợp đồng giao tiếp giữa các hệ thống**. Vì vậy, khi tích hợp OIDC, cần hiểu đủ những yếu tố hai bên phải thống nhất: **bên phát hành danh tính, ứng dụng khách, redirect URI, ID Token, kiểm chứng token, phiên ứng dụng, API access token, mã lỗi, bảo mật và khả năng tương thích**.

**Ý chính:** OIDC cho ứng dụng biết **ai vừa được xác thực và bởi nhà cung cấp nào**, còn **authorization** quyết định ứng dụng hoặc API được làm gì với tài nguyên.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích quan hệ giữa **OAuth 2.0**, **OpenID Connect**, **authentication** và **authorization**.
- Phân biệt vai trò **OpenID Provider (OP)**, **Relying Party (RP)**, người dùng và API.
- Hiểu **ID Token** và các claim như `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`.
- Mô tả luồng **Authorization Code + PKCE** ở mức khái niệm và mục đích của `state`, `nonce`, `code_verifier`.
- Biết tại sao **ID Token không được dùng như Access Token để cấp quyền gọi API**.
- Xác định các bước kiểm chứng danh tính, bảo vệ phiên, quản lý secret và xử lý lỗi.
- Đưa OIDC vào hợp đồng tích hợp bằng sơ đồ, ví dụ HTTP, kiểm thử và checklist.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identification** | Người dùng tuyên bố là ai? | Nhập địa chỉ email hoặc tên tài khoản |
| **Authentication** | Bên tin cậy đã xác minh danh tính đó bằng cách nào? | Đăng nhập với mật khẩu và yếu tố bổ sung tại nhà cung cấp danh tính |
| **Authorization** | Danh tính/bên gọi có quyền thực hiện thao tác không? | Chỉ quản trị viên kho A được duyệt xuất kho A |
| **Session management** | Ứng dụng duy trì trạng thái đăng nhập thế nào sau xác thực? | Cookie phiên an toàn gắn với browser |

Một tài khoản đăng nhập thành công **không tự động được phép đọc tất cả tài nguyên**. Ví dụ, người dùng đã xác thực bằng OIDC có thể chỉ được quyền xem các đơn của tenant A. Server API vẫn phải kiểm tra quyền truy cập theo **identity, tenant, resource và action**.

### 2.1. OIDC trả lời điều gì?

OIDC cung cấp một giao thức để ứng dụng yêu cầu người dùng được xác thực tại **OpenID Provider**, nhận và kiểm tra **ID Token** cùng các thông tin nhận dạng phù hợp, từ đó tạo hoặc tiếp tục phiên ứng dụng.

Trong cách gọi OIDC:

- **End-User:** người dùng cần xác thực.
- **OpenID Provider (OP):** hệ thống xác thực và phát hành token danh tính.
- **Relying Party (RP):** ứng dụng tin vào kết quả xác thực từ OP sau khi kiểm tra đầy đủ; trong OAuth 2.0, RP đồng thời là một loại **client**.
- **Authorization Server (AS):** thành phần OAuth phát hành token; OP triển khai chức năng phù hợp của AS cùng khả năng OIDC.
- **Resource Server / API:** dịch vụ tài nguyên bảo vệ bằng access token hoặc cơ chế cấp quyền phù hợp.

Trong nhiều hệ thống, OP và Authorization Server là cùng sản phẩm triển khai; nhưng **ứng dụng đăng nhập** và **API nghiệp vụ** vẫn phải xử lý trách nhiệm riêng.

### 2.2. Sơ đồ kiến trúc

~~~mermaid
flowchart LR
    U["Người dùng / trình duyệt"] --> RP["Cổng đơn hàng (Relying Party)"]
    RP -->|"Chuyển hướng đăng nhập"| OP["OpenID Provider"]
    U -->|"Xác thực trực tiếp tại OP"| OP
    OP -->|"Authorization code qua redirect"| RP
    RP -->|"Đổi code ở token endpoint"| OP
    OP -->|"ID Token và token phù hợp"| RP
    RP -->|"Phiên ứng dụng đã thiết lập"| U
    RP -->|"Access token / cơ chế API phù hợp"| API["Orders API"]
    API --> DB[("Dữ liệu có phân quyền")]
~~~

Đường mũi tên giản lược ý tưởng, **không có nghĩa OP gửi authorization code trực tiếp từ máy chủ OP sang backend RP mà không qua browser**. Với luồng đăng nhập web phổ biến, OP chuyển hướng **user agent** đến `redirect_uri` đã đăng ký; ứng dụng nhận code tại callback rồi đổi code qua kết nối back-channel.

## 3. OIDC khác OAuth 2.0, API key và phiên ứng dụng ở đâu?

### 3.1. OAuth 2.0: cơ chế cấp quyền truy cập

OAuth 2.0 là một framework **ủy quyền**: client có thể nhận access token để truy cập một **resource server** theo phạm vi được cấp và chính sách của hệ thống.

Ví dụ client được cấp quyền gọi:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access-token-for-orders-api>
~~~

Access token giúp API quyết định liệu request đã có quyền truy cập thích hợp hay chưa. **OAuth 2.0 thuần túy không định nghĩa một tiêu chuẩn ID Token để ứng dụng khách chứng minh người dùng đã được đăng nhập.**

### 3.2. OIDC: bổ sung lớp xác thực danh tính

OIDC đặt các quy ước bổ sung lên OAuth 2.0, đặc biệt là:

- Scope **`openid`** cho yêu cầu xác thực OIDC.
- **ID Token** chứa các claim về người dùng được xác thực và ngữ cảnh phát hành.
- Cách xác minh kết quả đăng nhập thông qua issuer, audience, chữ ký và thời gian.
- Các chuẩn hỗ trợ như **Discovery**, **UserInfo** và những claim định danh.

**Phân biệt quan trọng:** OIDC sử dụng OAuth 2.0 làm nền tảng, nhưng **Access Token và ID Token có mục tiêu, người nhận và quy trình kiểm tra khác nhau**.

### 3.3. API key và client credentials không tự là xác thực người dùng

API key thường xác định **ứng dụng hoặc tích hợp**, không đủ chứng minh danh tính của một người đang đăng nhập. Tương tự, OAuth 2.0 **Client Credentials grant** thường dùng khi một dịch vụ gọi dịch vụ khác **không có người dùng tương tác**.

Ví dụ service xử lý hàng đợi gọi Orders API bằng access token cấp cho workload là **machine-to-machine authorization**; không nhất thiết phải có OIDC ID Token vì không có End-User đang đăng nhập.

| Cơ chế | Đối tượng chính | Kết quả | Hợp khi nào |
| --- | --- | --- | --- |
| **OIDC** | Người dùng đăng nhập vào client/RP | ID Token và thông tin xác thực, có thể kèm Access Token | Cổng quản trị, website, mobile app cần login |
| **OAuth 2.0** | Client truy cập tài nguyên được bảo vệ | Access Token | Ủy quyền gọi API |
| **API key** | Ứng dụng/tích hợp theo hợp đồng | Khóa nhận diện và/hoặc cấp quyền tùy API | Trường hợp tích hợp phù hợp, thường cần kiểm soát chặt |
| **Session cookie** | Phiên đăng nhập tại ứng dụng | Mã phiên gửi qua cookie | Duy trì đăng nhập sau khi xác thực |
| **Client credentials** | Workload/service | Access Token cho service | Server-to-server không cần End-User |

Một ứng dụng có thể dùng **OIDC để đăng nhập**, **cookie bảo vệ phiên web**, và **OAuth access token để gọi API**. Ba việc đó không mâu thuẫn mà phục vụ các lớp khác nhau.

## 4. ID Token là gì và vì sao không phải “mật khẩu dạng JWT”?

**ID Token** là token bảo mật chứa các claim về việc xác thực End-User, do OP phát hành cho **Relying Party/client**. Trong OIDC Core, ID Token được biểu diễn bằng **JSON Web Token (JWT)** với cấu trúc và kiểm tra mật mã phù hợp.

Một JWT có ba phần ngăn bằng dấu chấm:

~~~text
<base64url-header>.<base64url-payload>.<base64url-signature>
~~~

Chỉ là sơ đồ cấu trúc: **không phải token thật**. Header và payload được mã hóa Base64URL để chuyên chở dữ liệu, **không đồng nghĩa được mã hóa bí mật**. Với JWT có chữ ký mà không được mã hóa thêm, bất kỳ ai nắm token cũng có thể đọc được claim bên trong.

### 4.1. Ví dụ nội dung claim của ID Token

~~~json
{
  "iss": "https://login.example.net",
  "sub": "user-7f82",
  "aud": "orders-portal-web",
  "exp": 1795800000,
  "iat": 1795796400,
  "nonce": "nonce-session-42",
  "name": "Nguyễn An",
  "email": "an@example.net",
  "email_verified": true
}
~~~

Đây là **payload minh họa đã giải mã để học tập**, không phải một JWT đã được ký và không được dùng làm bằng chứng xác thực.

| Claim | Ý nghĩa khái niệm | Bước kiểm tra/điểm cần nhớ |
| --- | --- | --- |
| `iss` | Issuer: OP đã phát hành ID Token | Phải khớp chính xác issuer mà RP tin cậy và đã cấu hình |
| `sub` | Subject identifier của người dùng tại issuer | Dùng để nhận diện tài khoản cùng `iss`; không mặc định là email |
| `aud` | Audience: client mà token hướng tới | Phải bao gồm `client_id` của RP; có thể là chuỗi hoặc mảng |
| `exp` | Thời điểm token hết hạn | Phải chưa hết hạn theo chính sách kiểm tra thời gian |
| `iat` | Thời điểm phát hành | Kiểm tra tính hợp lý/tuổi token theo policy khi cần |
| `nonce` | Giá trị ràng buộc với yêu cầu đăng nhập nếu RP gửi nonce | Nếu request có nonce, phải đối chiếu ID Token với giá trị đã lưu |
| `auth_time` | Thời điểm End-User được OP xác thực | Quan trọng khi yêu cầu xác thực gần đây/step-up |
| `azp` | Authorized party trong tình huống có nhiều audience/phạm vi liên quan | Phải xử lý theo quy tắc validation của OIDC |
| `name` | Tên hiển thị | Có thể thiếu/đổi, không phải khóa định danh bất biến |
| `email` | Địa chỉ email được OP công bố | Có thể đổi, có thể không duy nhất toàn cục |
| `email_verified` | Trạng thái xác minh email mà OP công bố | Không phải bằng chứng người dùng có quyền trong ứng dụng |

Tùy request scope và chính sách OP, các claim hiển thị như `name` và `email` có thể **không xuất hiện**. RP không được coi chúng là bắt buộc nếu hợp đồng với OP chưa bảo đảm.

### 4.2. Vì sao ID Token không phải Access Token?

**ID Token hướng đến RP/client** để RP kiểm tra sự kiện xác thực và xác định người dùng. **Access Token hướng đến resource server/API** để API quyết định quyền truy cập theo hợp đồng cấp quyền.

~~~text
ID Token:
    OP -> RP/client
    Mục tiêu: kết quả xác thực End-User
    Audience điển hình: client_id

Access Token:
    Authorization Server -> client -> API
    Mục tiêu: truy cập tài nguyên được bảo vệ
    Audience/phạm vi: phù hợp resource server
~~~

Đừng gửi:

~~~http
GET /v1/orders HTTP/1.1
Authorization: Bearer <id-token>
~~~

rồi giả định Orders API sẽ chấp nhận. API nên **chỉ chấp nhận access token phù hợp audience và chính sách resource server**, không dùng ID Token làm quyền gọi API.

Ngược lại, RP **không thể xác thực đăng nhập chỉ bằng cách giải mã một access token và đọc `sub`**: access token có thể là chuỗi opaque hoặc có claim cho mục tiêu khác; OIDC quy định kiểm chứng ID Token.

### 4.3. Đọc được claim không có nghĩa claim đáng tin

Đoạn payload JSON hoặc JWT đã Base64URL-decode **chưa được tin cậy**. RP phải kiểm tra chữ ký, issuer, audience, thời hạn và những ràng buộc cần thiết trước khi coi nó là ID Token hợp lệ. Không được sử dụng `email`, `sub`, `roles` hoặc `tenant` từ payload chưa kiểm chứng để tạo phiên hoặc phân quyền.

## 5. Luồng đăng nhập khuyến nghị: Authorization Code + PKCE

Đối với ứng dụng web hiện đại, SPA và ứng dụng mobile, hướng tiếp cận phổ biến và an toàn là **OIDC Authorization Code Flow**, kết hợp **Proof Key for Code Exchange (PKCE)**.

Mục tiêu của luồng là không chuyển ID Token hoặc Access Token trực tiếp trên front-channel thông qua URL redirect. Thay vào đó:

1. RP tạo yêu cầu đăng nhập và **giá trị ngẫu nhiên** để ràng buộc request.
2. Browser đến OP qua authorization endpoint.
3. Người dùng xác thực tại OP.
4. OP chuyển browser về `redirect_uri` với **authorization code**.
5. RP dùng code và thông tin ràng buộc để gọi token endpoint qua kết nối back-channel.
6. RP nhận ID Token, xác minh đầy đủ và tạo phiên ứng dụng.
7. Access Token, nếu được cấp, được sử dụng theo mục đích gọi API/UserInfo riêng.

### 5.1. Sơ đồ trình tự

~~~mermaid
sequenceDiagram
    participant U as Browser / End-User
    participant RP as Orders Portal (RP)
    participant OP as OpenID Provider
    participant API as Orders API
    U->>RP: Mở trang cần đăng nhập
    RP-->>U: Redirect đến authorization endpoint + state, nonce, PKCE
    U->>OP: Điều hướng đăng nhập
    OP->>U: Xác thực End-User, có thể yêu cầu MFA
    OP-->>U: Redirect về RP với code + state
    U->>RP: GET callback?code=...&state=...
    RP->>RP: Kiểm tra state, đúng redirect và phiên bắt đầu login
    RP->>OP: POST token endpoint + code + code_verifier
    OP-->>RP: ID Token và các token theo grant
    RP->>RP: Validate ID Token, tạo session
    RP-->>U: Cookie phiên an toàn / trang đã đăng nhập
    RP->>API: Gọi API bằng access token phù hợp
    API-->>RP: Dữ liệu được phân quyền
~~~

**Ghi chú:** sơ đồ mô tả một ứng dụng web có backend đổi code. Với SPA/mobile, nơi đổi code và cách quản lý token có thể khác; vẫn phải bảo vệ code verifier, kiểm chứng và làm đúng các ràng buộc của client type. Không mặc định web SPA có thể giữ một **client secret** bí mật như backend server.

### 5.2. Bước 1 — Tạo yêu cầu đăng nhập

RP tạo các giá trị mới cho **mỗi login transaction**:

- `state`: chuỗi ngẫu nhiên, gắn với phiên/transaction để chống login CSRF và đối chiếu callback.
- `nonce`: chuỗi ngẫu nhiên để ràng buộc kết quả xác thực với login request.
- `code_verifier`: giá trị entropy cao được giữ ở RP/client trong transaction.
- `code_challenge`: giá trị dẫn xuất từ `code_verifier` theo PKCE, thông thường `S256`.

Với `S256`, công thức khái niệm là:

~~~text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Không dùng chuỗi `"1234"` hoặc timestamp làm verifier/nonce/state thật. Chúng cần được tạo ngẫu nhiên, bảo quản đúng vòng đời và gắn với đúng lần đăng nhập.

### 5.3. Bước 2 — Browser chuyển hướng đến OP

Ví dụ HTTP request đến authorization endpoint (các giá trị trong dấu ngoặc chỉ là placeholder):

~~~http
GET /authorize?response_type=code&client_id=orders-portal-web&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&scope=openid%20profile%20email&state=<random-state>&nonce=<random-nonce>&code_challenge=<s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.net
~~~

Giải nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| `response_type=code` | Chọn authorization code flow |
| `client_id` | ID ứng dụng RP được đăng ký với OP |
| `redirect_uri` | URI callback đã đăng ký và được OP kiểm tra |
| `scope=openid` | Biểu thị yêu cầu OIDC; `profile`/`email` xin nhóm claim bổ sung |
| `state` | Liên kết callback với login transaction |
| `nonce` | Ràng buộc ID Token với yêu cầu xác thực |
| `code_challenge`, `code_challenge_method=S256` | Ngăn bên cầm code bị đánh cắp dễ đổi được code nếu không có verifier |

Các tham số trên là ví dụ khái niệm. Khi xây URL, client cần dùng **URI/query builder** đúng chuẩn, percent-encode giá trị phù hợp, không chèn token/secret vào log. OP phải kiểm tra `client_id` và redirect URI theo chính sách đăng ký, tránh cho chuyển hướng đến một URL tùy ý.

### 5.4. Bước 3 — OP xác thực người dùng

OP hiển thị giao diện đăng nhập hoặc sử dụng phiên SSO đã có, có thể áp dụng MFA, điều kiện rủi ro và chính sách tổ chức. **RP không cần nhận mật khẩu người dùng**, và lý tưởng cũng không truy cập các secret dùng để người dùng xác thực tại OP.

Việc OP sử dụng MFA hay một yếu tố xác thực cụ thể **phụ thuộc chính sách và claim**, không thể suy ra chỉ vì ứng dụng dùng OIDC.

### 5.5. Bước 4 — OP redirect về callback

Sau một lần xác thực thành công và các bước cần thiết, browser được chuyển hướng về callback đã đăng ký:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oidc/callback?code=<short-lived-code>&state=<random-state>
~~~

**Authorization code** có thời hạn ngắn, được ràng buộc với client/redirect và không nên tái sử dụng. RP phải kiểm tra `state` khớp login transaction ban đầu **trước khi đổi code**.

Không coi code chỉ vì xuất hiện trong callback là bằng chứng người dùng hợp lệ. Code cần được trao đổi và ID Token nhận được phải được kiểm chứng.

### 5.6. Bước 5 — Đổi code qua token endpoint

Backend RP có thể gửi:

~~~http
POST /token HTTP/1.1
Host: login.example.net
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-portal-web&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
~~~

Với **confidential client**, OP còn yêu cầu client authentication bằng cơ chế phù hợp đã đăng ký (ví dụ private-key based client authentication hoặc client secret theo policy). **Không đưa client secret vào browser bundle.** Với public client, PKCE đặc biệt quan trọng vì client không thể giữ secret nhúng vào ứng dụng như một bí mật thực sự.

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "<signed-id-token>"
}
~~~

Đây là **biểu diễn giả định**, không chứa token thật. `expires_in` mô tả thời gian hiệu lực của access token theo định nghĩa OAuth; **không phải thời hạn của phiên web**. ID Token có claim `exp` riêng.

### 5.7. Bước 6 — Kiểm chứng và tạo phiên RP

Sau khi nhận token, RP:

1. Kiểm tra ID Token từ **đúng OP đã khởi tạo luồng**.
2. Xác minh chữ ký, `iss`, `aud`, `exp`, `iat` và các điều kiện bắt buộc khác.
3. Đối chiếu `nonce` nếu đã gửi, cùng các claim liên quan theo cấu hình.
4. Ánh xạ `iss + sub` đến tài khoản nội bộ hoặc quy trình tạo tài khoản được phép.
5. Khởi tạo **phiên ứng dụng** với quyền được tính từ chính sách và nguồn đáng tin.
6. Chuyển browser đến màn hình đích, không để code hoặc token nằm trong URL điều hướng sau đăng nhập.

Chỉ sau bước xác minh RP mới có thể coi login transaction đã thành công.

## 6. State, nonce và PKCE bảo vệ ba rủi ro khác nhau

Ba cơ chế này thường xuất hiện cùng nhau, nhưng không thay thế nhau.

| Giá trị | Gửi ở đâu? | RP dùng để làm gì? | Rủi ro chính được giảm |
| --- | --- | --- | --- |
| **`state`** | Authorization request; được trả về callback | So khớp với giao dịch đăng nhập đã khởi tạo, gắn với browser/session | Login CSRF, response gắn nhầm transaction |
| **`nonce`** | Authorization request; phải được kiểm tra trong ID Token nếu đã gửi | Liên kết ID Token với yêu cầu xác thực cụ thể | Replay/token substitution trong login context |
| **`code_verifier`** | Chỉ giữ ở client/RP và gửi cho token endpoint | Chứng minh bên đổi code biết bí mật tạm thời tạo ra `code_challenge` | Bên lấy trộm code không tự đổi được code |
| **`code_challenge`** | Authorization request | OP ghi nhận ràng buộc với verifier | Hỗ trợ PKCE, không phải secret |
| **Client authentication** | Token endpoint tùy loại client | Xác thực chính ứng dụng confidential | Giảm nguy cơ một client giả mạo confidential client |

### 6.1. State phải gắn với phiên đang đăng nhập

Nếu attacker gửi cho browser nạn nhân một callback chứa code của tài khoản attacker, một RP kiểm tra `state` sai có thể đăng nhập browser nạn nhân vào tài khoản attacker. Đây là một dạng **login CSRF**, có thể làm người dùng gửi dữ liệu vào tài khoản sai.

`state` không chỉ là tham số “có mặt là đủ”: RP phải lưu giá trị kỳ vọng an toàn, gắn transaction, so khớp chính xác và sử dụng một lần khi phù hợp.

### 6.2. Nonce không phải CSRF token dùng cho mọi form

`nonce` gắn **ID Token** với yêu cầu xác thực. Nó khác với CSRF token mà ứng dụng web dùng để bảo vệ các biểu mẫu/POST trên **phiên cookie** sau khi đã đăng nhập.

Nếu RP dùng `state` đúng nhưng không kiểm tra nonce đã gửi, vẫn có thể thiếu một lớp phòng vệ trước token replay/substitution tùy luồng và threat model.

### 6.3. PKCE không cấp quyền truy cập API

PKCE giúp bảo vệ **trao đổi authorization code**. Nó không thay việc xác thực ID Token, kiểm tra audience của access token hay authorization trên Orders API.

Với luồng đăng nhập mới, **Authorization Code + PKCE (S256)** là lựa chọn thực dụng để tránh nhiều rủi ro của các luồng đưa token qua front-channel; không sử dụng implicit flow chỉ vì ví dụ cũ trên Internet làm như vậy.

## 7. Discovery và JWKS: biết tin nhà cung cấp nào và khóa nào

RP không nên đoán endpoint hoặc tùy ý chấp nhận issuer trong token. OIDC Discovery cung cấp metadata cho một OP đã được RP lựa chọn và tin cậy.

Ví dụ:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: login.example.net
Accept: application/json
~~~

Response minh họa rút gọn:

~~~json
{
  "issuer": "https://login.example.net",
  "authorization_endpoint": "https://login.example.net/authorize",
  "token_endpoint": "https://login.example.net/token",
  "userinfo_endpoint": "https://login.example.net/userinfo",
  "jwks_uri": "https://login.example.net/keys",
  "response_types_supported": ["code"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

**Discovery giúp cấu hình**, nhưng không có nghĩa RP nên chấp nhận một OP bất kỳ do request người dùng cung cấp. Danh sách issuer, endpoint và điều kiện tin cậy phải được quản lý theo chính sách. Với issuer có path, URL discovery có quy tắc riêng của chuẩn; ví dụ trên dùng issuer gốc để đơn giản.

### 7.1. JWKS là gì?

**JSON Web Key Set (JWKS)** là tập khóa công khai được OP công bố để RP kiểm tra chữ ký token khi sử dụng thuật toán bất đối xứng phù hợp.

~~~http
GET /keys HTTP/1.1
Host: login.example.net
Accept: application/json
~~~

Response minh họa về cấu trúc, không dùng như khóa thật:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-11",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

RP phải lấy khóa từ **nguồn JWKS đã cấu hình cho issuer đáng tin**, chọn khóa/thuật toán theo chính sách và xác minh chữ ký bằng thư viện mật mã chuẩn. Không chấp nhận một URL JWKS tùy ý do JWT header hoặc input không tin cậy dẫn tới.

### 7.2. Quay vòng khóa

OP có thể **rotate signing keys**, khiến `kid` của token mới khác `kid` đã cache. RP nên:

- Cache metadata/JWKS theo chính sách phù hợp, có giới hạn thời gian.
- Làm mới khóa khi có `kid` mới từ issuer đáng tin, tránh gửi request tải khóa vô hạn cho mỗi token giả.
- Không vô hiệu hóa chữ ký chỉ vì khóa không tìm thấy.
- Hỗ trợ giai đoạn chồng lấn khóa cũ/mới theo chính sách của OP.
- Theo dõi lỗi xác minh sau thay đổi cấu hình và có biện pháp phục hồi an toàn.

**Khóa công khai của OP không phải secret**; secret của client và private keys cần bảo vệ khác hẳn. Tuy nhiên endpoint/metadata dùng để lấy khóa vẫn phải tin cậy về **nguồn**.

## 8. Xác minh ID Token: những điều RP phải kiểm tra

Một ID Token **chỉ được tin cậy sau khi xác minh** theo OIDC, JWT và cấu hình provider. Không dùng cách `base64Decode(payload)` rồi nhận `email` là đủ.

### 8.1. Checklist xác minh ở mức khái niệm

1. **Đúng issuer:** claim `iss` phải khớp issuer OP được RP tin cậy cho transaction này.
2. **Đúng audience:** `aud` phải chứa `client_id` của RP; nếu token có nhiều audience, xử lý `azp` và quy tắc OIDC liên quan.
3. **Chữ ký hợp lệ:** xác minh bằng khóa/thuật toán được cấu hình tin cậy. Không cho JWT tự chọn `alg=none` hoặc một thuật toán yếu để vượt kiểm tra.
4. **Chưa hết hạn:** `exp` hợp lệ so với đồng hồ hiện tại, chỉ áp dụng clock skew nhỏ theo policy khi cần.
5. **`iat` hợp lý:** ghi nhận thời gian phát hành và giới hạn tuổi token theo policy khi phù hợp.
6. **`nonce` khớp:** nếu đã gửi nonce ở authorization request, giá trị trong ID Token phải khớp giá trị đã gắn với transaction.
7. **Các claim bổ sung:** `auth_time`, `acr`, `amr` và những yêu cầu cụ thể của RP được kiểm tra nếu hợp đồng yêu cầu.
8. **Đúng ngữ cảnh client và response:** token phải gắn với authorization flow hiện tại, không được thay bằng token cho ứng dụng khác.
9. **Đúng loại token:** không dùng access token thay ID Token để xác minh OIDC login.
10. **Không dùng claim chưa xác thực** để phân quyền hoặc ánh xạ người dùng.

### 8.2. Một vài tình huống phải từ chối

| Tình huống | Hành động RP |
| --- | --- |
| Chữ ký ID Token không hợp lệ | Từ chối xác thực, không tạo session |
| `iss` trỏ sang issuer chưa tin cậy | Từ chối; không tự “khám phá rồi tin” issuer mới |
| `aud` là client khác | Từ chối, tránh token substitution |
| `exp` đã qua | Từ chối theo chính sách thời gian |
| `nonce` không khớp request đang xử lý | Từ chối, điều tra login transaction |
| `sub` thiếu hoặc không hợp lệ | Từ chối ID Token |
| Không tìm được khóa ký trong JWKS đáng tin | Không bỏ qua chữ ký; xử lý làm mới khóa có giới hạn |
| OP trả token khi RP đã hủy login transaction | Từ chối kết quả không gắn với phiên còn hợp lệ |

**Không nên tự cài đặt xác minh JWT bằng string parsing hoặc regex.** Dùng thư viện OIDC/OAuth được duy trì, cấu hình chính xác issuer, client ID, thuật toán, redirect URI và kiểm thử dữ liệu đầu vào không tin cậy.

### 8.3. exp của ID Token không phải quyền vĩnh viễn của phiên

`exp` là thời hạn hiệu lực token dùng trong ngữ cảnh xác minh. Sau khi RP xác minh thành công và tạo session ứng dụng, **thời hạn session** cần được quản lý bằng chính sách riêng (idle timeout, absolute timeout, đăng xuất, thu hồi quyền).

Một ID Token còn hạn không bảo đảm người dùng vẫn còn quyền truy cập tài nguyên; một ID Token hết hạn cũng không tự chứng minh tất cả phiên RP đã được đóng. **Session management, token validation và authorization có vòng đời khác nhau.**

## 9. Scope, claim và UserInfo: xin thông tin vừa đủ

Các scope thường thấy trong OIDC:

| Scope | Mục đích khái niệm | Lưu ý |
| --- | --- | --- |
| **`openid`** | Chỉ định yêu cầu xác thực OIDC | Cần có cho yêu cầu OpenID Connect |
| **`profile`** | Xin các claim hồ sơ phổ biến | Không bảo đảm tất cả claim đều hiện diện |
| **`email`** | Xin thông tin email và trạng thái xác minh khi có | Email không phải định danh bất biến hoặc quyền |
| **`address`** | Xin thông tin địa chỉ | Có thể bị giới hạn bởi consent/policy |
| **`phone`** | Xin claim số điện thoại | Không tự bảo đảm số luôn có hoặc đã xác minh |
| **`offline_access`** | Xin khả năng truy cập khi người dùng không hiện diện, nếu provider/policy cho phép | Không tự bảo đảm được cấp refresh token |

Một ví dụ login đủ tối thiểu có thể chỉ cần:

~~~text
scope=openid
~~~

Nếu cổng muốn hiển thị tên và email, nó có thể yêu cầu thêm `profile email` theo chính sách và nhu cầu thực. **Nguyên tắc tối thiểu hóa dữ liệu:** không xin địa chỉ hoặc số điện thoại chỉ vì hệ thống hỗ trợ.

### 9.1. UserInfo Endpoint

Nếu OP hỗ trợ, RP có thể gọi **UserInfo Endpoint** bằng **Access Token phù hợp** sau khi xác thực:

~~~http
GET /userinfo HTTP/1.1
Host: login.example.net
Authorization: Bearer <access-token-for-userinfo>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sub": "user-7f82",
  "name": "Nguyễn An",
  "email": "an@example.net",
  "email_verified": true
}
~~~

RP cần **so khớp chính xác `sub` trong UserInfo với `sub` của ID Token đã được kiểm chứng** cho cùng login context. Nếu không khớp, không được gộp dữ liệu hồ sơ của hai người dùng.

### 9.2. ID Token và UserInfo không phải nguồn quyền nghiệp vụ mặc định

Claim `email_verified: true` chỉ nói rằng OP khẳng định trạng thái xác minh email theo quy tắc của nó. Điều đó **không cho phép** người dùng xem đơn của tenant khác.

Tương tự, claim `name` chỉ là dữ liệu hiển thị, không nên dùng làm khóa tài khoản. Scope `profile` không đồng nghĩa với quyền `orders:write`; authorization của Orders API là một hợp đồng khác.

### 9.3. Có nên đưa roles/groups vào token?

Một số provider có claim tùy biến cho **roles**, **groups**, **tenant** hoặc chính sách. Nếu ứng dụng dựa vào đó, phải xác minh:

- Ai phát hành và có thẩm quyền đối với claim này?
- Claim dành cho **RP** hay **API**?
- Nó có thể cũ khi quyền bị thu hồi không?
- Mã vai trò có ý nghĩa trong tenant nào?
- Độ dài nhóm/quyền có làm token tăng kích thước không?
- Khi provider đổi schema, client xử lý tương thích thế nào?

**Không có quy tắc OIDC Core nào nói mọi ID Token đều phải chứa roles hoặc groups tiêu chuẩn.** Hợp đồng phân quyền phải được thiết kế rõ ràng.

## 10. Nhận diện người dùng bền vững bằng issuer + subject

Một lỗi tích hợp phổ biến là dùng `email` làm khóa tài khoản duy nhất:

~~~text
accounts[email] -> internalUser
~~~

Điều này dễ gặp vấn đề:

- Người dùng có thể đổi email.
- Email có thể được tái sử dụng hoặc chuyển quyền sở hữu.
- Hai nhà cung cấp danh tính có thể công bố cùng một email.
- Provider có thể không trả email hoặc `email_verified=false`.
- Một người có nhiều tài khoản/tenant nhưng cùng email.

Với OIDC, khóa định danh đáng tin cậy hơn thường là **cặp `iss + sub`**:

~~~json
{
  "externalIdentity": {
    "issuer": "https://login.example.net",
    "subject": "user-7f82"
  },
  "internalUserId": "usr-301"
}
~~~

**`sub` cần được hiểu trong phạm vi issuer.** Hai provider khác nhau có thể phát hành cùng chuỗi `sub` cho hai người khác nhau. Vì vậy dùng `sub` đơn lẻ làm khóa trên một hệ thống nhiều issuer là không đủ.

### 10.1. Public subject và pairwise subject

OIDC hỗ trợ nhiều kiểu subject identifier, trong đó **public** và **pairwise** có mục đích riêng về quyền riêng tư/liên kết tài khoản. Với pairwise, cùng End-User có thể nhận **subject khác nhau giữa những RP thuộc các phạm vi sector khác nhau**.

Không suy ra “cùng email thì chắc chắn cùng `sub`” hoặc “`sub` có thể dùng để theo dõi người dùng xuyên mọi RP”. OP và RP phải tuân theo chính sách subject đã đăng ký và mục tiêu bảo vệ quyền riêng tư.

### 10.2. Account linking phải có quy trình bảo vệ

Nếu cổng cho phép liên kết tài khoản đăng nhập từ OP A với OP B, không tự động gộp chỉ vì hai ID Token có `email` giống nhau. Việc liên kết cần **bằng chứng kiểm soát tài khoản phù hợp**, xác thực lại khi cần và kiểm tra rủi ro takeover.

### 10.3. Multi-tenant: người dùng là ai không tự xác định tenant nào

Một nhân viên có thể thuộc nhiều tổ chức. Login bằng OIDC chỉ giúp nhận diện người dùng; cổng phải quyết định **ngữ cảnh tenant đang hoạt động** và API kiểm tra quyền trên tài nguyên thuộc tenant đó.

Request:

~~~http
GET /v1/tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

không trở nên hợp lệ chỉ vì người dùng đã đăng nhập bằng OIDC. API phải bảo đảm token/quyền thực sự cho phép đọc đơn của `tenant-b` và từng tài nguyên theo chính sách.

## 11. Phiên ứng dụng, SSO và đăng xuất là chuyện riêng của token

Một lợi ích lớn của OIDC là có thể hỗ trợ **Single Sign-On (SSO)**: nhiều RP sử dụng một OP đáng tin, và người dùng có thể được xác thực lại bằng phiên có sẵn ở OP theo chính sách.

Nhưng không nên coi **đăng nhập OP**, **đăng nhập RP** và **quyền sử dụng API** là một phiên duy nhất:

~~~text
Phiên OP:      người dùng đã xác thực tại identity provider
Phiên RP:      cổng quản trị giữ session riêng sau khi kiểm chứng ID Token
Access Token:  quyền gọi một API theo grant/scope và thời hạn riêng
Refresh Token: nếu được cấp, hỗ trợ lấy token mới theo chính sách
~~~

### 11.1. Cookie phiên an toàn ở ứng dụng web

Sau khi xác thực thành công, một web RP có backend thường thiết lập session cookie an toàn:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Ví dụ minh họa; cookie thực phải đáp ứng các quy tắc và mục tiêu của ứng dụng. Những thuộc tính quan trọng:

- **`Secure`**: cookie chỉ được gửi qua kênh an toàn theo quy tắc trình duyệt.
- **`HttpOnly`**: script phía browser không đọc trực tiếp giá trị cookie.
- **`SameSite`**: góp phần giảm một số tình huống cross-site request, nhưng không thay mọi biện pháp CSRF.
- **`__Host-` prefix**: tăng ràng buộc thuộc tính/path/host theo quy tắc cookie khi được hỗ trợ.
- **Session ID opaque**: không đưa claim nhạy cảm hoặc token thô vào cookie theo cách không được bảo vệ.

Không nên đưa ID Token/Access Token vào URL, analytics, referrer hoặc local storage theo thói quen. Với ứng dụng web, mô hình **Backend for Frontend (BFF)** giúp giữ token nhạy cảm ở backend và browser chỉ giữ session cookie, khi kiến trúc phù hợp.

### 11.2. Đăng xuất RP không luôn đăng xuất OP

Khi người dùng bấm “Đăng xuất” khỏi cổng:

1. RP nên vô hiệu phiên ứng dụng của mình.
2. Cần xử lý token được RP lưu theo chính sách.
3. Nếu yêu cầu đăng xuất SSO ở OP hoặc các RP liên quan, phải dùng cơ chế logout được **provider và RP hỗ trợ**.
4. API/resource server vẫn áp dụng kiểm tra token và quyền độc lập.

Không mặc định chỉ xóa cookie RP sẽ thu hồi mọi access token đã phát hành hoặc kết thúc phiên đăng nhập ở mọi ứng dụng khác.

### 11.3. Thời điểm làm mới phiên và quyền

Một ID Token hợp lệ tại thời điểm login không bảo đảm tài khoản luôn hoạt động. Cổng có thể cần **reauthentication**, kiểm tra trạng thái tài khoản/tenant và chính sách timeout. API có thể sử dụng access token ngắn hạn hoặc kiểm tra quyền động theo yêu cầu.

Nếu quyền thu hồi giữa phiên, thiết kế phải xác định **độ trễ chấp nhận được** trước khi quyền đó ngừng có tác dụng.

## 12. Xác thực người dùng không đồng nghĩa xác thực service-to-service

Giả sử Orders Portal và Logistics API chạy trong backend:

~~~text
Người dùng --OIDC login--> Orders Portal
Orders Portal --API authorization--> Orders API
Job đồng bộ đêm --workload credential--> Logistics API
~~~

Trong bước login, RP nhận **ID Token** cho người dùng. Trong bước gọi API, resource server cần **Access Token đúng audience**, hoặc cơ chế xác thực/cấp quyền phù hợp với môi trường. Trong job đồng bộ đêm, có thể **không có End-User**, nên dùng client credentials hoặc workload identity theo hợp đồng.

### 12.1. Chuyển tiếp danh tính người dùng sang API như thế nào?

Nếu API cần kiểm tra quyền thay mặt người dùng, kiến trúc có thể dùng một **Access Token dành cho API**, được cấp thông qua luồng OAuth thích hợp. API xác minh issuer, audience, thời hạn, scopes/claims hoặc introspection theo chính sách.

Không “tái sử dụng ID Token như Access Token” để tiết kiệm một bước thiết kế. ID Token có `aud` dành cho RP và khái niệm quyền khác; nếu API chấp nhận token không đúng audience, có nguy cơ **confused deputy** hoặc token substitution.

### 12.2. Access Token có thể opaque hoặc JWT

Không được mặc định mọi access token đều là JWT có thể giải mã. Nhà phát hành có thể dùng:

- **Opaque access token**: API kiểm tra bằng introspection hoặc cơ chế được tích hợp.
- **JWT access token**: API tự kiểm tra chữ ký, issuer, audience, thời hạn và claim/phạm vi phù hợp.

Hợp đồng API cần nêu **đúng cách validation cho access token**, khác với quy tắc RP kiểm chứng ID Token OIDC.

### 12.3. 401 và 403 ở resource server

Ví dụ API bị gọi mà không có access token hợp lệ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-access-token",
  "title": "Không thể xác thực bên gọi",
  "status": 401
}
~~~

Nếu token hợp lệ nhưng người gọi **không có quyền** xem đơn, API có thể trả **403 Forbidden** (hoặc trong một số trường hợp 404 để tránh tiết lộ tài nguyên).

**401/403 của API là kết quả kiểm tra access token và quyền trên API**, không phải trực tiếp là kết quả OP đã đăng nhập End-User thành công hay chưa.

## 13. Bảo vệ secret và token trong tích hợp OIDC

Dù OIDC giúp RP không tự thu mật khẩu người dùng, ứng dụng vẫn có các **secret và token khác** cần bảo vệ.

| Thông tin | Bảo vệ thế nào? | Vì sao? |
| --- | --- | --- |
| **Client secret** của confidential client | Secret manager, phân quyền hẹp, rotation, không đưa vào frontend | Có thể giúp giả mạo client ở token endpoint |
| **Private key** của cơ chế client authentication | Kho khóa/HSM phù hợp, rotation, không xuất log | Bằng chứng mật mã của client |
| **Authorization code** | Chỉ dùng ngắn hạn/một lần, bảo vệ callback, tránh URL/log leak | Có thể bị khai thác nếu đi kèm điều kiện khác |
| **PKCE code verifier** | Giá trị entropy cao, gắn đúng transaction, giữ bí mật ngắn hạn | Bảo vệ trao đổi code |
| **ID Token** | Không log/chia sẻ, validate trước khi tin | Chứa thông tin định danh và kết quả xác thực |
| **Access Token** | Bảo vệ như bearer credential, tránh URL/log | Có thể cho phép gọi API |
| **Refresh Token** | Lưu an toàn, rotation/revocation theo provider | Có thể lấy access token mới trong thời gian dài hơn |
| **Session cookie** | Secure, HttpOnly, SameSite và policy phù hợp | Giữ phiên đăng nhập của ứng dụng |
| **state/nonce** | Ngẫu nhiên, gắn transaction, kiểm tra rồi hết hiệu lực | Chống gắn nhầm và phát lại |

### 13.1. HTTPS và redirect URI

OIDC phụ thuộc lớn vào tính toàn vẹn và bí mật của các trao đổi. Cần dùng **HTTPS/TLS** cho OP, token endpoint, callback sản xuất và API; tuân thủ những ngoại lệ vòng lặp local development khi chuẩn/policy cho phép thay vì mở redirect tùy tiện.

Redirect URI phải **được đăng ký và so khớp đúng chính sách** tại OP. Không chấp nhận open redirect trên RP hoặc redirect URI chứa URL do người gọi tùy ý kiểm soát. Một callback bị chuyển đến website attacker có thể làm lộ authorization code hoặc trạng thái giao dịch.

### 13.2. Không đưa token vào URL hay log

URL thường đi qua history, reverse proxy, analytics, referrer, nhật ký truy cập và công cụ hỗ trợ. Tránh:

~~~text
https://portal.example.com/dashboard?id_token=<jwt>
https://portal.example.com/orders?access_token=<token>
~~~

Dùng cookie/session hoặc headers/body ở đúng kênh theo giao thức. Khi ghi log, ưu tiên **request ID/correlation ID**, tên issuer/client không bí mật, trạng thái và mã lỗi; che hoặc loại bỏ code, access token, refresh token, ID Token và secret.

### 13.3. Giới hạn dữ liệu cá nhân

Claim `name`, `email`, `phone_number`, `address` và nhóm có thể là dữ liệu cá nhân. Chỉ lưu và xử lý theo mục đích cụ thể, vòng đời, chính sách truy cập và yêu cầu bảo vệ dữ liệu của tổ chức. Không công bố trực tiếp payload token trong thông báo lỗi hoặc giao diện hỗ trợ.

## 14. Đảm bảo mức xác thực khi cần: auth_time, acr, amr

Không phải mọi lần đăng nhập OIDC có cùng mức bảo đảm. Ví dụ, cổng quản trị có thể yêu cầu xác thực lại gần đây hoặc một mức xác thực mạnh hơn trước khi cho phép phê duyệt lệnh thanh toán.

Các claim liên quan:

- **`auth_time`**: thời điểm người dùng được xác thực tại OP.
- **`acr`**: *Authentication Context Class Reference*, cho biết lớp/ngữ cảnh xác thực theo quy ước được hỗ trợ.
- **`amr`**: *Authentication Methods References*, một danh sách phương thức xác thực được ghi nhận, theo những định danh được hệ thống công bố.

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://login.example.net",
  "sub": "user-7f82",
  "aud": "orders-portal-web",
  "exp": 1795800000,
  "iat": 1795796400,
  "auth_time": 1795796300,
  "acr": "urn:example:assurance:strong",
  "amr": ["pwd", "otp"]
}
~~~

`acr` trong ví dụ là giá trị riêng do tổ chức định nghĩa, **không phải chuẩn toàn cầu bảo đảm MFA**. RP chỉ được đưa ra quyết định khi hiểu chính sách phát hành và ý nghĩa claim từ OP đáng tin.

### 14.1. max_age và yêu cầu xác thực gần đây

OIDC hỗ trợ tham số `max_age` để RP yêu cầu người dùng được xác thực trong khoảng thời gian gần đây theo đơn vị giây. Khi `max_age` được yêu cầu theo OIDC, ID Token cần có `auth_time` để RP kiểm chứng.

Ví dụ một thao tác nhạy cảm yêu cầu lần xác thực không quá 5 phút:

~~~text
max_age=300
~~~

RP không nên tự coi `iat` (thời điểm token được phát hành) là tương đương `auth_time` (thời điểm người dùng được OP xác thực). Một token mới có thể được cấp từ phiên SSO cũ nếu chính sách cho phép.

### 14.2. MFA và step-up không chỉ là kiểm tra một chuỗi

Một yêu cầu “phải có MFA” cần được quy định qua **chính sách assurance rõ ràng**, tín hiệu từ OP và hành động kiểm tra ở RP. Chỉ thấy `amr` chứa một chuỗi không đủ nếu RP không biết provider dùng giá trị đó theo định nghĩa nào và có áp dụng cho session/transaction hiện tại hay không.

## 15. Lỗi của OIDC khác với lỗi quyền của API nghiệp vụ

Trong tích hợp thực tế có nhiều điểm thất bại:

1. **Authorization request:** người dùng từ chối, state sai hoặc OP yêu cầu tương tác.
2. **Token exchange:** code hết hạn, dùng lại, verifier sai hoặc client authentication thất bại.
3. **ID Token validation:** chữ ký, issuer, audience, thời hạn, nonce sai.
4. **UserInfo:** access token không hợp lệ, lỗi mạng hoặc sub không khớp.
5. **Ứng dụng RP:** liên kết tài khoản không hợp lệ, người dùng nội bộ bị khóa, session không tạo được.
6. **Resource server:** access token không dành cho API hoặc caller không đủ quyền.

Các lỗi này phải được phân biệt để client biết **người dùng cần đăng nhập lại**, **hệ thống cần sửa cấu hình**, hay **API từ chối quyền hợp lệ**.

### 15.1. Người dùng từ chối hoặc hủy đăng nhập

OP có thể chuyển browser về redirect URI với OAuth/OIDC error parameters:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oidc/callback?error=access_denied&state=<original-state>
~~~

RP phải **so khớp state** ngay cả với error response phù hợp, hiển thị thông báo an toàn và không tạo session từ login thất bại. Không giả định mọi lỗi đến từ OP đều là HTTP response JSON.

### 15.2. Authorization code không hợp lệ

Token endpoint có thể trả lỗi OAuth:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant",
  "error_description": "Authorization code không hợp lệ hoặc đã hết hạn."
}
~~~

Ví dụ thông điệp là minh họa. Nếu code đã dùng một lần hoặc PKCE verifier sai, **không retry vô hạn cùng code**. RP thường cần **bắt đầu một login transaction mới** hoặc sửa cấu hình sai.

### 15.3. ID Token verification thất bại

Đây là **lỗi an toàn xác thực**: RP không được “cho đăng nhập tạm” bằng cách bỏ kiểm tra chữ ký, `aud` hoặc `nonce`. Có thể hiển thị một thông báo chung và ghi log sự cố ở mức an toàn. Với JWKS chưa cập nhật do key rotation, có thể refresh từ issuer tin cậy theo chính sách rồi kiểm tra lại; không tải tùy tiện từ nguồn không tin cậy.

### 15.4. API trả 401 hoặc 403 sau khi người dùng đã đăng nhập

Người dùng đăng nhập OIDC thành công **không bảo đảm** access token dành cho Orders API còn hạn, có đúng audience, hoặc có đủ quyền. RP cần xử lý riêng nhánh **lấy access token hợp lệ** và **thiếu quyền tài nguyên**.

| Trường hợp | Diễn giải | Hành động nên làm |
| --- | --- | --- |
| `access_denied` khi login | Người dùng/OP không cấp yêu cầu | Không tạo session; cho người dùng xử lý phù hợp |
| `invalid_grant` tại token endpoint | Code/verifier/redirect không hợp lệ hoặc code hết hạn | Không lặp code cũ; kiểm tra luồng hoặc login lại |
| `invalid_client` | Client authentication/cấu hình sai | Sửa cấu hình/secret, không bắt người dùng nhập lại vô ích |
| Chữ ký/issuer/audience ID Token sai | Không thể tin kết quả xác thực | Từ chối session và điều tra |
| UserInfo `sub` khác ID Token | Dữ liệu danh tính không nhất quán | Từ chối kết hợp thông tin |
| API 401 | Access token thiếu/hết hạn/không hợp lệ | Xin token API hợp lệ theo quy trình, retry có giới hạn khi phù hợp |
| API 403 | Token/danh tính thiếu quyền trên tài nguyên | Dừng và xử lý quyền, không refresh mù |
| OP tạm không sẵn sàng | Lỗi hạ tầng | Retry kỹ thuật có giới hạn ở bước an toàn; không lặp code dùng một lần |

**Không gửi lại mật khẩu hoặc token của người dùng vào error response** để thuận tiện debug. Error contract của RP và API có thể dùng Problem Details, nhưng **authorization/token endpoint của OP tuân theo lỗi của OAuth/OIDC**, không nhất thiết cùng JSON lỗi API nghiệp vụ.

## 16. Mẫu thiết kế hợp đồng khi Portal dùng OIDC còn Orders API dùng OAuth

### 16.1. Những hợp đồng cần khai báo

| Kết nối | Cần thống nhất |
| --- | --- |
| **RP ↔ OP** | Issuer, client ID, client type, redirect URI, scope, authorization/token endpoints, JWKS, thuật toán, PKCE, client authentication |
| **Browser ↔ RP** | Redirect login, callback, session cookie, CSRF, timeout, logout, lỗi hiển thị |
| **RP ↔ Orders API** | Access token audience, scopes/permissions, resource authorization, HTTP status, Error Contract |
| **OP ↔ API** | Cách API kiểm tra access token, issuer, public keys hoặc introspection, claim semantics |
| **RP ↔ dữ liệu nội bộ** | Mapping `iss+sub`, tenant, vai trò, vòng đời tài khoản, kiểm tra quyền |
| **Vận hành** | Rotation keys/secrets, monitoring, log redaction, clock skew, availability và incident response |

**Thiếu bất kỳ phần nào vẫn có thể tạo lỗi tích hợp** dù trình duyệt hiển thị “Đăng nhập thành công”.

### 16.2. OpenAPI mô tả bảo vệ API bằng access token

Đoạn OpenAPI 3.1 dưới đây **minh họa OAuth access token cho API**, không cố mô tả toàn bộ luồng đăng nhập OIDC:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://login.example.net/authorize
          tokenUrl: https://login.example.net/token
          scopes:
            orders:read: Đọc đơn hàng được phép
            orders:write: Thay đổi đơn hàng được phép
paths:
  /v1/orders:
    get:
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          description: Danh sách đơn trong phạm vi quyền
        "401":
          description: Access token không hợp lệ
        "403":
          description: Không đủ quyền trên tài nguyên
~~~

Đây là ví dụ rút gọn; khi triển khai cần đảm bảo URI, scopes và cơ chế phát hành thực sự tồn tại. **Scope `orders:read` không phải scope OIDC tiêu chuẩn** và không phải quyền tự động có sau `openid`; đây là phạm vi API do hệ thống định nghĩa.

OpenAPI security scheme có thể mô tả yêu cầu access token, nhưng **không tự thay** cấu hình OIDC Discovery, ID Token validation, cookie/session hoặc phân quyền từng đơn của RP và resource server.

## 17. Tình huống xuyên suốt: nhân viên kho đăng nhập và duyệt đơn

Giả sử công ty vận hành Portal để nhân viên các kho đăng nhập. OP của tổ chức chịu trách nhiệm xác thực; Portal chịu trách nhiệm phiên web; Orders API chịu trách nhiệm dữ liệu đơn hàng.

### 17.1. Hợp đồng minh họa

- **Issuer:** `https://login.example.net`.
- **RP client ID:** `orders-portal-web`.
- **Redirect URI:** `https://portal.example.com/oidc/callback`.
- **Login flow:** Authorization Code + PKCE S256, có state và nonce riêng cho transaction.
- **Subject key:** `iss + sub` gắn với `internalUserId`.
- **Phiên Portal:** cookie an toàn; session timeout và logout theo policy.
- **Orders API:** access token dành cho API và quyền `orders:read` theo chính sách.
- **Tenant/kho:** được kiểm tra tại Orders API trên mỗi request.
- **Thao tác phê duyệt nhạy cảm:** có thể yêu cầu xác thực lại hoặc mức assurance phù hợp.
- **Mọi token/secret:** không ghi log, có quản lý vòng đời và rotation.

Đây là **hợp đồng học tập**, không phải cấu hình thực tế của nhà cung cấp nào.

### 17.2. Luồng đúng

1. Nhân viên mở `/orders` trên Portal, chưa có session.
2. Portal tạo `state`, `nonce`, PKCE verifier/challenge và redirect browser đến OP.
3. OP xác thực nhân viên bằng chính sách tổ chức.
4. Browser về callback với code, state; RP kiểm tra state.
5. RP đổi code, nhận ID Token; kiểm chứng chữ ký, `iss`, `aud`, `exp`, `nonce`.
6. RP lấy `iss+sub` tìm tài khoản nội bộ `usr-301`, xác định kho/tenant theo nguồn đáng tin.
7. RP tạo session cookie; **không trả ID Token cho Orders API**.
8. Khi nhân viên xem đơn, Portal dùng cơ chế API access token phù hợp; Orders API xác minh token và quyền trên từng đơn.
9. Nếu người dùng chỉ có quyền kho A, request kho B nhận 403 hoặc 404 theo chính sách.
10. Khi đăng xuất, RP đóng session và thực hiện các bước logout/revocation được hỗ trợ nếu hợp đồng yêu cầu.

### 17.3. Hai tình huống tưởng giống nhưng khác bản chất

**Tình huống A — đăng nhập không hợp lệ:** ID Token có `aud` của ứng dụng khác. Portal **không được tạo session** dù token có chữ ký hợp lệ của cùng OP.

**Tình huống B — đăng nhập thành công nhưng không có quyền:** ID Token hợp lệ, nhân viên có session, nhưng Orders API trả 403 cho đơn thuộc kho B. Portal **không nên tự động cho qua** chỉ vì người dùng đã đăng nhập OIDC.

Hai tình huống có thể đều được người dùng mô tả “không xem được đơn”, nhưng thứ cần sửa khác nhau: **validation/cấu hình xác thực** so với **authorization nghiệp vụ**.

### 17.4. Metadata và log để điều tra

Những giá trị có thể ghi an toàn theo policy gồm: correlation ID, request ID, issuer/client ID đã cấu hình, lỗi `invalid_grant`, lỗi audience mismatch ở dạng tổng quát, kết quả mapping tài khoản nội bộ và mã lỗi API.

**Không log toàn bộ ID Token, Access Token, authorization code, refresh token, client secret, cookie phiên hoặc thông tin mật khẩu.** Nếu cần truy vết lỗi claim, dùng dữ liệu tối thiểu đã che và kiểm soát quyền truy cập log.

## 18. Ma trận kiểm thử OIDC và ranh giới an toàn

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `openid` và code flow hợp lệ | RP xác minh ID Token rồi tạo session đúng người |
| `state` không khớp | Từ chối callback, không đổi code tùy tiện |
| `nonce` trong ID Token không khớp | Từ chối đăng nhập |
| PKCE `code_verifier` sai | Token exchange thất bại, không tạo session |
| Authorization code đã dùng lại | Không phát hành session mới từ code cũ |
| Redirect URI khác đăng ký | OP từ chối hoặc không cho chuyển hướng |
| ID Token `iss` là provider không được tin | RP từ chối |
| ID Token `aud` là client khác | RP từ chối |
| ID Token hết `exp` | RP từ chối theo policy |
| JWT dùng `alg=none` trái cấu hình | RP từ chối, không bỏ chữ ký |
| JWKS key rotation | RP làm mới khóa từ issuer đáng tin theo policy, vẫn xác minh |
| UserInfo `sub` khác ID Token | Không gộp hồ sơ |
| ID Token không có email | RP xử lý theo policy, không tự đặt `sub=email` |
| Email của user thay đổi | Mapping `iss+sub` vẫn đúng theo chính sách |
| Hai issuer có cùng `sub` | Không nhập thành một tài khoản |
| Đăng nhập đúng nhưng gọi API bằng ID Token | API từ chối vì token không đúng mục đích/audience |
| Access token hợp lệ nhưng thiếu scope/quyền | API trả 403 hoặc kết quả phù hợp theo policy |
| Cookie phiên bị xóa | RP yêu cầu xác thực lại theo chính sách |
| Người dùng logout RP | Session RP vô hiệu; không tự giả định mọi token/provider session đã bị thu hồi |
| `max_age` yêu cầu xác thực gần | RP kiểm tra `auth_time` và yêu cầu reauthentication khi cần |
| Lỗi OP `invalid_grant` | Không retry vô hạn cùng authorization code |
| Token/secret xuất hiện trong URL hoặc log | Kiểm thử bảo mật phải phát hiện và loại bỏ |
| Các request có tenant khác nhau | API kiểm tra quyền từng tài nguyên, không tin mỗi `sub` |

Khi xây kiểm thử, nên có cả **đường thành công và các tình huống cố ý sai**, nhất là issuer, audience, nonce, key rotation, session fixation và phân quyền.

## 19. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “OAuth 2.0 chính là giao thức đăng nhập chuẩn.” | OAuth là framework ủy quyền; OIDC bổ sung lớp xác thực danh tính |
| “Đăng nhập bằng OIDC là API tự cho toàn quyền.” | OIDC xác thực người dùng; API vẫn phải authorization theo tài nguyên |
| “ID Token và Access Token chỉ khác tên.” | Mục tiêu, audience và quy tắc kiểm tra khác nhau |
| “JWT đọc được payload tức là đã xác minh token.” | Phải kiểm tra chữ ký, issuer, audience, thời gian và điều kiện khác |
| “Token có `email` thì dùng email làm primary key vĩnh viễn.” | Dùng `iss+sub` làm nền tảng mapping; email có thể đổi |
| “Cùng `sub` ở mọi OP là một người.” | Subject có phạm vi issuer; hai OP khác nhau có thể trùng chuỗi |
| “State, nonce, PKCE là một.” | Chúng bảo vệ những khía cạnh khác nhau của luồng |
| “Có PKCE thì bỏ qua ID Token validation.” | PKCE chỉ bảo vệ trao đổi code, không thay xác minh danh tính |
| “Mọi ứng dụng phải có client secret nhúng trong mã frontend.” | Public client không giữ được secret nhúng; dùng PKCE và mô hình phù hợp |
| “Có `openid profile email` chắc chắn được trả mọi claim.” | Claim phụ thuộc provider, consent và policy |
| “`email_verified=true` nghĩa là có quyền xem tất cả đơn.” | Không phải bằng chứng quyền nghiệp vụ |
| “Mọi JWT là ID Token.” | JWT là định dạng; JWT access token hoặc token khác có mục đích riêng |
| “Mọi access token đều là JWT.” | Access token có thể opaque và được kiểm tra qua cơ chế khác |
| “Dùng SSO nghĩa là mọi ứng dụng có chung một session.” | OP, RP và API có vòng đời phiên/token khác nhau |
| “Xóa cookie RP là đã logout khỏi mọi hệ thống.” | Còn cần xử lý logout/revocation theo provider và kiến trúc |
| “ID Token còn hạn thì nhân viên còn quyền.” | Quyền có thể bị thu hồi hoặc thay đổi giữa phiên |
| “Key `kid` lạ thì tắt xác minh để tránh lỗi.” | Phải làm mới khóa từ issuer đáng tin hoặc từ chối |
| “OP tự động quyết định tenant và từng đơn cho API.” | Authorization phải rõ ở tầng resource/application |
| “MFA được bảo đảm chỉ vì ứng dụng dùng OIDC.” | Phải xem policy, ngữ cảnh và claim assurance phù hợp |
| “Có thể cho phép callback redirect đến URL tùy ý.” | Phải đăng ký và xác minh redirect URI để tránh lộ code |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Người dùng đăng nhập qua OP; Portal nhận ID Token hợp lệ. Điều đó có nghĩa Orders API phải cho phép xem mọi đơn không?

**Trả lời:** Không. OIDC xác thực danh tính đối với RP; API phải kiểm tra access token, scope/quyền và từng tài nguyên/tenant.

**Câu 2.** Tại sao `aud` của ID Token quan trọng?

**Trả lời:** Nó xác định client mà ID Token hướng đến. Token dành cho một ứng dụng khác không được chấp nhận để tạo session RP này, dù chữ ký và issuer hợp lệ.

**Câu 3.** `state`, `nonce` và PKCE `code_verifier` có thay thế nhau không?

**Trả lời:** Không. State giúp gắn callback với login transaction, nonce gắn ID Token với request xác thực, và verifier chứng minh bên đổi code là client đã khởi tạo PKCE.

**Câu 4.** Vì sao không dùng `email` làm khóa external identity duy nhất?

**Trả lời:** Email có thể thay đổi, tái sử dụng hoặc giống giữa các OP; khóa bền hơn là cặp `issuer + subject` sau xác minh, đi kèm chính sách liên kết tài khoản.

**Câu 5.** Một JWT có `iss` và `sub` hợp lý nhưng không có chữ ký hợp lệ. Có thể tạo session không?

**Trả lời:** Không. Claim chưa được xác minh không đáng tin; phải từ chối và không dùng làm danh tính.

**Câu 6.** Portal muốn gọi Orders API; nên gửi ID Token hay Access Token?

**Trả lời:** Access Token đúng audience/mục đích và quyền cho Orders API. ID Token dùng cho RP xác minh sự kiện xác thực người dùng.

**Câu 7.** Browser SPA có thể giấu một `client_secret` trong JavaScript bundle không?

**Trả lời:** Không. Người dùng/attacker có thể xem bundle; SPA là public client về khả năng giữ bí mật. Cần dùng code flow + PKCE và kiến trúc lưu token phù hợp.

**Câu 8.** Access token hết hạn nhưng người dùng vẫn có cookie session RP. Có tự động đồng nghĩa session RP hết hạn không?

**Trả lời:** Không. Access token và session RP có vòng đời riêng. RP có thể cần lấy token mới theo policy hoặc yêu cầu đăng nhập lại; không tự trộn hai thời hạn.

**Câu 9.** Token endpoint trả `invalid_grant` vì authorization code đã dùng. Có nên retry cùng code 20 lần?

**Trả lời:** Không. Code thường dùng một lần; cần khởi động giao dịch đăng nhập mới hoặc sửa vấn đề luồng/config.

**Câu 10.** Có claim `amr: ["pwd","otp"]` là có thể tự công bố “đạt mọi chuẩn MFA” không?

**Trả lời:** Không. Phải hiểu chính sách provider, định nghĩa claim và mức assurance RP yêu cầu; OIDC không tự áp cùng một bảo đảm cho mọi OP.

## 21. Checklist tích hợp OpenID Connect an toàn và tương thích

- [ ] **Mục đích rõ ràng:** OIDC dùng để xác thực End-User; authorization trên API được thiết kế riêng.
- [ ] **Issuer và OP được tin cậy** được cấu hình/chọn theo policy, không lấy tùy ý từ request không tin cậy.
- [ ] **Client ID, loại client và redirect URI** được đăng ký và kiểm tra đúng.
- [ ] **Authorization Code + PKCE S256** được áp dụng theo loại ứng dụng và yêu cầu an toàn.
- [ ] **State, nonce, code verifier** đủ ngẫu nhiên, gắn login transaction và kiểm tra đúng.
- [ ] **Scope `openid`** có mặt; các scope/claim bổ sung chỉ được xin khi cần.
- [ ] **Code exchange** dùng đúng token endpoint và client authentication phù hợp, không lộ secret.
- [ ] **ID Token validation** gồm chữ ký, issuer, audience, exp, nonce và các quy tắc liên quan.
- [ ] **JWKS và key rotation** chỉ dùng nguồn tin cậy, cache/refresh có giới hạn.
- [ ] **Không gửi ID Token làm Access Token** đến API nghiệp vụ.
- [ ] **API validate access token** đúng issuer, audience, lifetime, scope và quyền tài nguyên.
- [ ] **UserInfo `sub` được so khớp** với ID Token nếu dùng UserInfo.
- [ ] **Mapping tài khoản dùng `iss+sub`**, không lấy email làm định danh toàn cục.
- [ ] **Account linking và multi-tenant** có quy trình kiểm tra quyền và bằng chứng phù hợp.
- [ ] **Session web** dùng cookie Secure/HttpOnly/SameSite, chống CSRF và có TTL/logout rõ ràng.
- [ ] **Client secret, refresh token và private key** được quản lý theo vòng đời/rotation, không lộ frontend/log.
- [ ] **HTTPS/TLS** bảo vệ các trao đổi; redirect URI và callback không tạo open redirect.
- [ ] **Logout, SSO, token revocation và quyền bị thu hồi** có chính sách vòng đời riêng.
- [ ] Với thao tác nhạy cảm, **max_age/auth_time/acr/amr** được hiểu theo assurance policy rõ ràng.
- [ ] **Error contract** phân biệt hủy login, token endpoint error, ID Token validation và API 401/403.
- [ ] **OpenAPI**, metadata provider, quyền API và ví dụ HTTP nhất quán với triển khai.
- [ ] **Kiểm thử** issuer/audience sai, replay, state/nonce sai, PKCE sai, key rotation, UserInfo mismatch và tenant access.
- [ ] Mọi thay đổi **issuer, keys, algorithm, claim schema, scope hoặc session policy** đều được đánh giá về tương thích và an toàn.

## 22. Kết luận

**OpenID Connect giúp một ứng dụng xác thực người dùng bằng cách tin vào một OpenID Provider đã được cấu hình và kiểm chứng đầy đủ.** Trọng tâm của OIDC là **ID Token** cùng giao thức đảm bảo kết quả xác thực gắn với client và login transaction. OAuth 2.0 cung cấp nền tảng trao đổi token và cấp quyền truy cập, nhưng **OIDC authentication không thay thế authorization của API**.

Trong một tích hợp đáng tin, RP phải dùng luồng thích hợp như **Authorization Code + PKCE**, kiểm tra **state, nonce, chữ ký, issuer, audience và thời hạn ID Token**; ánh xạ danh tính bằng **`iss+sub`**; bảo vệ **session, secret và token**; đồng thời để resource server kiểm tra **access token và quyền từng tài nguyên**.

Những điểm này tạo thành **hợp đồng giao tiếp** giữa ứng dụng, provider và API, giúp hệ thống mở rộng từ một cổng đăng nhập đơn giản sang đa tenant, SSO, nhiều ứng dụng và đối tác mà không đánh đồng “đã đăng nhập” với “được làm mọi việc”.

**Tài liệu tham khảo định hướng:** *OpenID Connect Core 1.0* (Authentication và ID Token Validation); *OpenID Connect Discovery 1.0*; RFC 6749 (*OAuth 2.0 Authorization Framework*); RFC 7636 (*PKCE*); RFC 7519 (*JSON Web Token*); RFC 7517 (*JSON Web Key*); RFC 8414 (*OAuth 2.0 Authorization Server Metadata*); RFC 6750 (*Bearer Token Usage*); OpenAPI Specification 3.1. Các URI, issuer, token, claims, chính sách và error response trong bài là ví dụ học tập, không phải cấu hình mặc định của một hệ thống hay nhà cung cấp thật.
