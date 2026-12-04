# Vòng đời và nơi tồn tại của từng loại dữ liệu nhạy cảm

Trong OAuth 2.0 và OpenID Connect (OIDC), một lần đăng nhập hoặc cấp quyền tạo ra nhiều loại dữ liệu: authorization code, `state`, `nonce`, PKCE verifier, access token, ID token, refresh token và session cookie. Chúng thường xuất hiện trong cùng một quy trình nhưng có mục đích, thời gian tồn tại, nơi lưu trữ và cách thu hồi khác nhau.

Quản lý đúng vòng đời các dữ liệu này là phần cốt lõi của bảo mật IAM. OAuth 2.0 cấp quyền truy cập tài nguyên; OIDC bổ sung kết quả xác thực danh tính. Ứng dụng web, SPA, mobile và dịch vụ cần biết dữ liệu nào được phép đi qua trình duyệt, dữ liệu nào chỉ nên tồn tại ở phía máy chủ, dữ liệu nào cần lưu tạm và dữ liệu nào phải được bảo vệ như một credential lâu dài.

Nguyên tắc xuyên suốt là **chỉ tạo, truyền, lưu và giữ dữ liệu trong thời gian cần thiết cho mục đích đã định**. Không phải mọi giá trị trong luồng OAuth/OIDC đều là token hoặc credential, nhưng ngay cả giá trị dùng một lần như authorization code và `state` cũng có thể gây rủi ro nếu bị lộ hoặc bị thay đổi.

## 1. Nhìn toàn bộ dữ liệu trong một giao dịch OAuth/OIDC

Một giao dịch Authorization Code + PKCE thường có các thành phần:

- **Client:** ứng dụng bắt đầu yêu cầu đăng nhập hoặc truy cập tài nguyên.
- **Authorization Server / OpenID Provider (AS/OP):** xác thực người dùng, xử lý consent và phát hành code/token.
- **Resource Server:** API nhận access token và bảo vệ tài nguyên.
- **Trình duyệt hoặc user-agent:** chuyển người dùng đến AS và quay lại client.
- **Kho phiên và kho bí mật:** lưu session, token hoặc credential ở phía tin cậy khi kiến trúc yêu cầu.

Trong giao dịch, client tạo các giá trị ngẫu nhiên để chống giả mạo và gắn phản hồi với yêu cầu ban đầu. AS phát hành code, sau đó client đổi code lấy token. Client xác minh ID token để hoàn tất đăng nhập; access token được dùng khi gọi API; refresh token có thể được dùng để xin access token mới. Ứng dụng thường tạo phiên cục bộ riêng để duy trì trạng thái đăng nhập.

```mermaid
sequenceDiagram
    participant B as Trình duyệt / User-agent
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>C: Tạo state, nonce, code_verifier
    C->>B: Chuyển hướng với state, nonce, code_challenge
    B->>AS: Authorization request
    AS->>B: Đăng nhập / consent
    B->>AS: Hoàn tất xác thực
    AS->>B: Redirect với authorization code và state
    B->>C: Callback
    C->>C: Kiểm tra state, lấy code_verifier
    C->>AS: Đổi code + code_verifier
    AS-->>C: ID token, access token, có thể có refresh token
    C->>C: Xác minh ID token, tạo phiên ứng dụng
    C->>API: Gửi access token
    API->>API: Xác minh token và quyền
    API-->>C: Kết quả API
```

Sơ đồ cho thấy các giá trị không cùng tồn tại ở một nơi. `state`, `nonce`, code challenge và authorization code đi qua trình duyệt trong một phần của quy trình; PKCE verifier thường được giữ trong client; token được trả qua token endpoint; session cookie được dùng để duy trì phiên ứng dụng. Vị trí chính xác phụ thuộc client có backend hay chạy trực tiếp trong trình duyệt.

## 2. Phân loại dữ liệu và mức độ nhạy cảm

| Dữ liệu | Mục đích | Tính chất bảo mật | Vòng đời thường gặp |
|---|---|---|---|
| `client_id` | Định danh ứng dụng đã đăng ký | Thường là thông tin công khai, không phải secret | Theo vòng đời client registration |
| `client_secret` / khóa riêng / chứng thư | Xác thực confidential client | Credential có giá trị cao; phải giữ ở môi trường tin cậy | Dài hạn hơn token, có hạn/rotation/revocation |
| `state` | Gắn callback với yêu cầu đăng nhập đã khởi tạo, chống CSRF/login CSRF | Giá trị ngẫu nhiên cần khó đoán và không được chấp nhận nếu sai | Một giao dịch, ngắn hạn, xóa sau callback |
| `nonce` | Gắn ID token với yêu cầu OIDC | Giá trị ngẫu nhiên cần khó đoán và phải đối chiếu | Một giao dịch xác thực, ngắn hạn |
| `code_verifier` | Chứng minh bên đổi code nắm giữ bí mật của giao dịch PKCE | Bí mật tạm thời của một giao dịch | Từ lúc bắt đầu đến khi đổi code hoặc giao dịch hết hạn |
| `code_challenge` | Giá trị dẫn xuất từ verifier, gửi trong authorization request | Không cần giữ bí mật như verifier; vẫn phải gắn đúng giao dịch | Một giao dịch, tồn tại cùng authorization code |
| Authorization code | Mã trung gian để đổi token | Dữ liệu nhạy cảm dùng một lần, thời hạn ngắn | Từ lúc AS phát hành đến khi đổi hoặc hết hạn |
| Access token | Cấp quyền truy cập resource server | Credential truy cập; bearer token có thể bị dùng bởi người sở hữu | Thời hạn tương đối ngắn; có thể bị thu hồi tùy cơ chế |
| ID token | Bằng chứng xác thực cho OIDC client | Chứa claim danh tính; cần bảo vệ khỏi lộ hoặc sửa đổi | Dùng để xác minh kết quả đăng nhập; có `exp` |
| Refresh token | Xin access token mới | Credential có giá trị cao, có thể duy trì truy cập lâu dài | Dài hơn access token; cần rotation/thu hồi theo chính sách |
| Session ID / session cookie | Tham chiếu phiên đăng nhập của ứng dụng | Ai sở hữu giá trị hợp lệ có thể chiếm phiên | Theo timeout, logout và chính sách phiên |
| Scope | Mô tả quyền được yêu cầu/cấp | Không phải secret; có thể tiết lộ mô hình quyền | Theo yêu cầu và token/consent |
| Claims / UserInfo | Thông tin về chủ thể và phiên | Có thể chứa dữ liệu cá nhân hoặc nhạy cảm | Theo token/response và chính sách lưu dữ liệu |

Không nên gộp mọi giá trị thành một khái niệm “token”. `client_secret` xác thực client; authorization code dùng để đổi token; access token cấp quyền cho API; ID token cung cấp kết quả xác thực; refresh token xin token mới; session cookie duy trì phiên ứng dụng. Mỗi loại có bên nhận và quy tắc kiểm tra riêng.

## 3. Vòng đời của một giao dịch đăng nhập

### Khởi tạo giao dịch

Khi người dùng chọn đăng nhập, client tạo một giao dịch mới và sinh các giá trị ngẫu nhiên:

- `state`: liên kết phản hồi callback với yêu cầu ban đầu.
- `nonce`: liên kết ID token nhận được với yêu cầu xác thực OIDC.
- `code_verifier`: bí mật ngẫu nhiên dùng cho PKCE.
- `code_challenge`: giá trị dẫn xuất từ verifier, thường dùng phương thức `S256`.

Client cần lưu trạng thái giao dịch ở nơi có thể truy xuất khi callback quay về. Giao dịch nên có thời hạn ngắn, được gắn với phiên hoặc ngữ cảnh người dùng khởi tạo và được đánh dấu đã sử dụng sau khi hoàn tất. Nếu người dùng mở nhiều tab đăng nhập cùng lúc, mỗi giao dịch phải có định danh và dữ liệu riêng để không nhầm verifier, nonce hoặc state giữa các tab.

Ví dụ về dữ liệu giao dịch phía client:

```json
{
  "transaction_id": "opaque-random-id",
  "state_hash_or_value": "random-state-value",
  "nonce": "random-nonce-value",
  "code_verifier": "high-entropy-temporary-value",
  "created_at": "2026-12-04T09:00:00Z",
  "expires_at": "2026-12-04T09:05:00Z",
  "used": false
}
```

Đây là ví dụ cấu trúc khái niệm. Không nên lưu giá trị thật trong log hoặc tài liệu chia sẻ; cách lưu cụ thể phụ thuộc kiến trúc client và mức độ bảo vệ của kho dữ liệu.

### Chuyển hướng và callback

Client chuyển trình duyệt đến authorization endpoint với `client_id`, `redirect_uri`, scope có `openid`, `response_type=code`, `state`, `nonce` và PKCE challenge. Các giá trị này có thể xuất hiện trong URL điều hướng, vì vậy không đặt secret, verifier, access token hoặc refresh token vào authorization URL.

Khi AS chuyển trình duyệt về callback, client cần:

1. Xác định giao dịch đang chờ dựa trên `state` trả về.
2. So sánh chính xác `state` với giá trị đã lưu; từ chối callback thiếu hoặc sai state.
3. Kiểm tra giao dịch chưa hết hạn và chưa được dùng.
4. Xử lý lỗi OAuth nếu có; không tiếp tục đổi code khi AS trả `access_denied` hoặc lỗi khác.
5. Lấy authorization code và verifier thuộc đúng giao dịch.
6. Đánh dấu giao dịch đã tiêu thụ hoặc vô hiệu hóa ngay khi bắt đầu xử lý theo cơ chế chống xử lý lặp.

Không tin callback chỉ vì nó đến đúng URL. Kẻ tấn công có thể cố gửi callback giả, phát lại phản hồi cũ hoặc gắn code của một giao dịch khác. `state`, PKCE, thời hạn và kiểm soát giao dịch đồng thời giúp bảo vệ bước này.

### Đổi authorization code

Client gửi code đến token endpoint qua HTTPS cùng `code_verifier`, `redirect_uri` và thông tin client theo yêu cầu. AS xác minh code chưa hết hạn, chưa dùng, thuộc đúng client/redirect URI và PKCE verifier khớp challenge. Confidential client còn phải xác thực bằng phương thức đã đăng ký.

Nếu thành công, AS trả ID token, access token và có thể cả refresh token. Authorization code không còn được dùng lại. Client không nên giữ code lâu hơn thời gian cần thiết; sau khi đổi thành công hoặc giao dịch thất bại, cần xóa dữ liệu giao dịch và không ghi code vào log.

### Xác minh ID token và tạo phiên ứng dụng

Client xác minh ID token theo OIDC, gồm chữ ký, issuer (`iss`), audience (`aud`), thời hạn (`exp`), thời điểm phát hành (`iat`) và `nonce` nếu đã gửi. Tùy luồng và yêu cầu, còn cần kiểm tra `azp`, `auth_time` hoặc các claim liên quan.

Sau khi xác minh, ứng dụng tạo phiên đăng nhập riêng. Với web app có backend, backend tạo session ID mới và gửi cookie được bảo vệ về trình duyệt. Với SPA hoặc mobile, ứng dụng duy trì trạng thái đăng nhập theo kiến trúc đã chọn và bảo vệ token/refresh token theo nền tảng. Việc tạo phiên ứng dụng không có nghĩa phiên IdP hoặc token API sẽ có cùng thời hạn.

## 4. Vòng đời từng loại dữ liệu

### `state`: liên kết yêu cầu và phản hồi

`state` là giá trị do client tạo trước khi chuyển hướng. Khi callback quay lại, client kiểm tra state để xác định phản hồi có thuộc yêu cầu đang chờ hay không. Giá trị nên được tạo ngẫu nhiên, đủ khó đoán, dùng riêng cho mỗi giao dịch và có thời hạn ngắn.

`state` không phải access token và không cấp quyền gọi API. Tuy nhiên, nếu state bị đoán hoặc kiểm tra sai, kẻ tấn công có thể lợi dụng callback để gây CSRF hoặc login CSRF. Lưu state cùng dữ liệu giao dịch ở phía server là lựa chọn phù hợp cho web app có backend; public client cần lưu tạm an toàn trong ngữ cảnh ứng dụng và liên kết nó với giao dịch tương ứng.

Sau khi callback được xử lý, xóa state và dữ liệu giao dịch. Không tái sử dụng cùng state cho nhiều lần đăng nhập hoặc nhiều tab.

### `nonce`: liên kết ID token với yêu cầu xác thực

`nonce` được client tạo và gửi trong OIDC authorization request. OP đưa nonce vào ID token; client kiểm tra giá trị trả về có khớp với giao dịch đã khởi tạo hay không. Điều này giúp ngăn việc phát lại hoặc gắn một ID token cũ vào giao dịch mới.

Nonce phải ngẫu nhiên, riêng cho mỗi giao dịch và chỉ được chấp nhận một lần trong ngữ cảnh đó. Nó cần được giữ đến khi ID token được xác minh rồi xóa. `nonce` không thay thế `state`: state kiểm tra phản hồi authorization ở callback, còn nonce kiểm tra ID token.

### PKCE verifier và challenge

`code_verifier` là chuỗi ngẫu nhiên có entropy cao do client tạo. Client tính `code_challenge` từ verifier, thường theo `S256`, rồi gửi challenge qua authorization request. Khi đổi code, client gửi verifier đến token endpoint để AS so sánh.

Verifier là bí mật tạm thời của một giao dịch; challenge không cần giữ bí mật như verifier. Verifier phải tồn tại từ lúc tạo yêu cầu đến lúc đổi code, sau đó xóa. Nếu giao dịch hết hạn hoặc bị hủy, verifier phải bị loại bỏ. Không lưu verifier trong URL, analytics hoặc log. Trong backend client, lưu verifier cùng giao dịch phía server; trong public client, giữ trong vùng lưu tạm phù hợp và tránh để script không liên quan truy cập.

PKCE bảo vệ code khỏi bị đổi bởi bên chỉ lấy được code mà không có verifier. Nó không thay thế xác minh state, nonce, client authentication hoặc bảo vệ token sau khi nhận.

### Authorization code

Authorization code là mã do AS cấp sau khi người dùng xác thực và/hoặc chấp thuận yêu cầu. Code được chuyển qua callback và dùng để đổi token tại token endpoint. Code thường:

- Có thời hạn ngắn.
- Chỉ dùng một lần; AS từ chối code đã dùng hoặc hết hạn.
- Gắn với client ID và redirect URI đã đăng ký.
- Được ràng buộc với PKCE challenge nếu client dùng PKCE.
- Không được gửi đến resource server hoặc dùng như bearer token.

Code có thể xuất hiện trong query string của callback. Vì vậy, cần hạn chế log URL, tránh tài nguyên bên thứ ba trên trang callback, dùng chính sách `Referrer-Policy` phù hợp và chuyển người dùng sang URL sạch sau khi xử lý. HTTPS bảo vệ đường truyền nhưng không ngăn code xuất hiện trong browser history hoặc log phía ứng dụng nếu ghi toàn bộ URL.

### Access token

Access token là credential cho phép client truy cập resource server trong phạm vi quyền và audience đã được AS cấp. Client gửi token thường qua header:

```http
Authorization: Bearer <access_token>
```

Với bearer token, bên sở hữu token có thể dùng nó cho đến khi token hết hạn hoặc bị vô hiệu hóa theo cơ chế của hệ thống. Vì vậy:

- Giữ token trong bộ nhớ hoặc kho lưu trữ an toàn phù hợp với kiến trúc.
- Không đưa token vào URL, query string, log, crash report hoặc công cụ phân tích.
- Chỉ gửi token đến API có audience phù hợp qua HTTPS.
- Không chia sẻ token giữa các ứng dụng hoặc tenant ngoài thiết kế.
- Dùng access token thời hạn ngắn theo chính sách và giới hạn scope.

Access token có thể là opaque token hoặc JWT. Nếu JWT được xác minh cục bộ, resource server kiểm tra chữ ký, issuer, audience, thời hạn và quyền. Việc thu hồi refresh token không nhất thiết làm JWT access token đang tồn tại mất hiệu lực ngay; API có thể tiếp tục chấp nhận đến `exp` nếu không có introspection, denylist hoặc cơ chế trạng thái khác.

### ID token

ID token là JWT do OpenID Provider phát hành để client OIDC xác minh kết quả xác thực. Nó thường chứa `iss`, `sub`, `aud`, `exp`, `iat` và có thể có `nonce`, `auth_time`, `acr`, `amr` hoặc claim hồ sơ.

ID token dành cho client có `client_id` phù hợp. Client phải xác minh chữ ký và các claim theo OIDC trước khi dùng nó để tạo phiên hoặc xác định chủ thể. Không gửi ID token đến API như access token; API cần access token được phát hành cho audience của API.

ID token có thể chứa dữ liệu cá nhân như tên hoặc email. Chỉ lưu claim thực sự cần thiết, giới hạn người truy cập và áp dụng chính sách lưu giữ dữ liệu. Không mặc định email là định danh bất biến; liên kết tài khoản nên dựa trên cặp issuer và subject (`iss`, `sub`) theo chính sách của hệ thống.

### Refresh token

Refresh token cho phép client xin access token mới mà không cần yêu cầu người dùng xác thực lại ngay. Nó có thể tồn tại lâu hơn access token và do đó là credential có giá trị cao. Refresh token chỉ được gửi đến token endpoint của AS; không gửi đến API tài nguyên.

Quản lý refresh token cần:

- Chỉ nhận và lưu khi client, grant và chính sách cho phép.
- Bảo vệ ở phía server hoặc kho lưu trữ an toàn của nền tảng; tránh nơi JavaScript tùy ý đọc được.
- Dùng rotation khi AS hỗ trợ: mỗi lần refresh, token cũ bị vô hiệu hóa và token mới được cấp.
- Phát hiện việc dùng lại refresh token đã bị thay thế; có thể thu hồi token family và yêu cầu đăng nhập lại.
- Giới hạn thời hạn, scope, client và ngữ cảnh sử dụng.
- Thu hồi khi người dùng đăng xuất, client bị xâm phạm, thiết bị mất hoặc consent bị rút theo chính sách.

Không phải mọi provider đều có cùng hành vi rotation hoặc thu hồi token. Client cần hiểu chính xác chính sách của provider và xử lý trường hợp refresh thất bại mà không lặp vô hạn.

### Session ID và session cookie

Sau khi xác thực thành công, ứng dụng web thường tạo session ID ngẫu nhiên và gửi nó trong cookie. Cookie thường chỉ chứa một định danh opaque; dữ liệu phiên nằm trong kho session phía server. Ai sở hữu session ID hợp lệ có thể được coi là phiên đã đăng nhập, nên session ID cũng là một credential.

Cookie phiên nên dùng `Secure`, `HttpOnly` và `SameSite` phù hợp. Đổi session ID sau đăng nhập, xác thực lại hoặc nâng quyền để tránh session fixation. Áp dụng idle timeout, absolute timeout, thu hồi phía server và xóa cookie khi logout. Cookie được trình duyệt tự động gửi nên vẫn cần chống CSRF; `HttpOnly` giảm khả năng JavaScript đọc cookie nhưng không loại bỏ khả năng script độc hại thực hiện hành động trong phiên.

Phiên tại ứng dụng, phiên tại IdP và vòng đời access/refresh token là các trạng thái riêng. Xóa cookie ứng dụng không tự động kết thúc phiên SSO tại IdP; thu hồi refresh token cũng không tự động xóa cookie phiên ở mọi ứng dụng.

### Client secret, khóa riêng và chứng thư

Confidential client có thể dùng `client_secret`, `private_key_jwt` hoặc mTLS theo cấu hình AS. Các credential này thường có vòng đời dài hơn authorization code và cần lưu trong secret manager hoặc kho khóa. Chúng không được gửi đến trình duyệt, nhúng vào SPA hoặc gói cài đặt mobile.

Credential client cần chủ sở hữu, phạm vi sử dụng, thời hạn, quy trình xoay và thu hồi. Nếu bị lộ, phải thay/thu hồi tại AS và đánh giá các token đã được phát hành trong thời gian phơi nhiễm. Xóa secret khỏi file hoặc repository không làm secret cũ mất hiệu lực.

### Scope và claims

Scope mô tả quyền client yêu cầu hoặc được cấp; scope không phải secret. Tuy nhiên, danh sách scope có thể tiết lộ chức năng và quyền của hệ thống nên vẫn cần tránh công bố không cần thiết trong log công khai. Scope cần tối thiểu và API phải kiểm tra quyền trên tài nguyên cụ thể.

Claims là dữ liệu về chủ thể, client hoặc phiên. Claim có thể chứa thông tin cá nhân và không nên được lưu lâu hơn mục đích nghiệp vụ. Một access token có thể chứa scope/claim, nhưng không nên giả định mọi provider dùng cùng định dạng hoặc tên claim.

## 5. Dữ liệu tồn tại ở đâu theo từng kiến trúc?

Vị trí lưu trữ cần dựa trên khả năng kiểm soát môi trường thực thi. Web app có backend có thể giữ token phía server; SPA chạy trong trình duyệt không có vùng bí mật tuyệt đối; mobile có kho lưu trữ bảo vệ bởi hệ điều hành; dịch vụ nền có thể dùng secret manager hoặc workload identity.

### Web app có backend

Với web app có backend, backend thường là confidential client. Trình duyệt chỉ giữ cookie phiên; backend lưu trạng thái giao dịch OAuth, token và client credential ở phía server.

| Dữ liệu | Nơi lưu phù hợp | Ghi chú |
|---|---|---|
| `state`, `nonce`, PKCE verifier | Kho giao dịch/session phía server, gắn với trình duyệt và giao dịch | TTL ngắn; xóa sau callback hoặc timeout |
| Authorization code | Chỉ xử lý tạm tại callback/backend | Đổi ngay; không ghi log hoặc lưu lâu |
| Access token | Bộ nhớ hoặc kho token phía server, mã hóa khi cần lưu bền | Chỉ backend/service cần dùng mới được truy cập |
| Refresh token | Kho token phía server hoặc secret/token store có kiểm soát | Mã hóa, giới hạn quyền, rotation và thu hồi |
| Client secret/private key | Secret manager hoặc HSM/kho khóa | Không gửi xuống trình duyệt |
| Session ID | Cookie trình duyệt; dữ liệu phiên trong server-side session store | Cookie Secure, HttpOnly, SameSite; xoay ID |
| ID token/claims | Xác minh tại backend; chỉ lưu claim cần thiết | Tránh lưu toàn bộ token nếu không cần |

Mô hình Backend for Frontend (BFF) giữ access token và refresh token ở phía server; trình duyệt gọi BFF bằng cookie phiên. BFF giảm việc token xuất hiện trong JavaScript nhưng vẫn phải chống CSRF, XSS và kiểm soát quyền trên từng request.

### Ứng dụng một trang (SPA)

SPA là public client vì mã JavaScript chạy trong trình duyệt. Không có cách đáng tin cậy để giấu client secret trong bundle, source map, cấu hình frontend hoặc biến môi trường được đóng gói khi build.

Nếu SPA gọi API trực tiếp:

- Dùng Authorization Code + PKCE; không nhúng client secret.
- Giữ state, nonce và verifier tạm thời cho từng giao dịch; xóa sau callback.
- Hạn chế thời gian access token nằm trong bộ nhớ và chỉ gửi đến API đúng audience.
- Tránh lưu access token hoặc refresh token trong `localStorage` nếu có lựa chọn an toàn hơn; JavaScript cùng origin có thể đọc chúng khi XSS xảy ra.
- Nếu buộc phải dùng persistent browser storage, đánh giá rõ rủi ro XSS, quyền truy cập origin và thời gian tồn tại; không coi mã hóa bằng khóa có sẵn trong JavaScript là bảo vệ thực sự.
- Dùng CSP, output encoding, dependency hygiene và giảm script bên thứ ba để hạn chế XSS.

Một SPA có thể giữ access token trong bộ nhớ, nhưng token có thể mất khi tải lại trang và cần quy trình đăng nhập/refresh phù hợp. Việc giữ refresh token trong trình duyệt làm tăng tác động nếu token bị đánh cắp; cần theo hướng dẫn provider và cân nhắc BFF.

### Ứng dụng di động

Ứng dụng mobile cũng là public client. Dùng trình duyệt hệ thống hoặc user-agent phù hợp với hướng dẫn nền tảng, Authorization Code + PKCE và redirect URI được xác minh. Không nhúng client secret vào gói cài đặt.

- Giữ state, nonce và PKCE verifier trong vùng lưu tạm của giao dịch; xóa khi hoàn tất hoặc hủy.
- Giữ access token trong bộ nhớ khi có thể; tránh ghi vào log, clipboard hoặc file thông thường.
- Nếu cần lưu refresh token, dùng kho bảo mật của hệ điều hành như Keychain/Keystore hoặc cơ chế tương đương, với quyền truy cập phù hợp.
- Bảo vệ dữ liệu backup, thiết bị đã root/jailbreak và khả năng trích xuất dữ liệu khi thiết bị bị mất.
- Khi logout hoặc phát hiện thiết bị mất, xóa token cục bộ và thu hồi token/phiên phía server nếu provider hỗ trợ.

### Dịch vụ nền và máy-với-máy

Dịch vụ nền thường dùng Client Credentials hoặc cơ chế workload identity. Credential xác thực client được lấy từ secret manager, HSM hoặc hệ thống danh tính workload; không hardcode trong source code, image hoặc file cấu hình chung.

Access token có thể được giữ trong bộ nhớ hoặc cache ngắn hạn gắn với audience/scope; refresh token thường không cần cho Client Credentials, vì dịch vụ có thể xin token mới bằng cách xác thực lại client. Nếu provider có chính sách khác, cần tuân theo hợp đồng đã đăng ký. Dịch vụ không nên chia sẻ token cache giữa các workload có quyền khác nhau.

## 6. Kênh truyền và các vị trí dễ rò rỉ

### URL và browser history

Authorization request và callback thường dùng URL. Vì vậy, các tham số như `state`, `nonce`, `code_challenge` và authorization code có thể xuất hiện trong lịch sử trình duyệt, proxy log, log truy cập web hoặc công cụ analytics nếu cấu hình không cẩn thận. Không đưa access token, refresh token, client secret hoặc PKCE verifier vào URL.

Trên callback page, hạn chế tải script, pixel, ảnh hoặc nội dung từ bên thứ ba trước khi xử lý code. Cấu hình `Referrer-Policy` phù hợp, không ghi query string vào analytics, và chuyển hướng đến URL sạch sau khi hoàn tất callback khi kiến trúc cho phép.

### HTTP header và body

Access token thường được gửi trong header `Authorization`. Client credential có thể được gửi theo phương thức xác thực tại token endpoint; refresh token được gửi trong body của token request. Các request/response này cần HTTPS và không được ghi toàn bộ vào log.

Không gửi bearer token qua query parameter. URL thường bị lưu trong browser history, reverse proxy, telemetry và referrer. Nếu một API buộc phải hỗ trợ cách truyền đặc biệt, cần đánh giá rủi ro và tuân thủ tiêu chuẩn liên quan; mặc định nên dùng Authorization header.

### Log, telemetry và crash report

Các hệ thống observability thường thu thập URL, header, body, exception, trace và dữ liệu người dùng. Cần cấu hình redaction cho `Authorization`, `Cookie`, `Set-Cookie`, `client_secret`, `code`, `code_verifier`, `access_token`, `id_token`, `refresh_token` và các trường nhạy cảm tương tự. Có thể ghi client ID, correlation ID, trạng thái lỗi và loại endpoint để điều tra mà không ghi giá trị bí mật.

### Bộ nhớ, file tạm và backup

Dữ liệu trong bộ nhớ có thể xuất hiện trong core dump, heap dump hoặc crash report. File tạm, cache đĩa, snapshot và backup có thể giữ token lâu hơn dự kiến. Hạn chế quyền đọc, mã hóa dữ liệu lưu bền, đặt TTL, xóa dữ liệu khi hết vòng đời và kiểm tra chính sách backup/retention.

## 7. Thời hạn, gia hạn và thu hồi

Các dữ liệu nhạy cảm có vòng đời khác nhau. Bảng dưới đây mô tả cách xử lý phổ biến; thời hạn thực tế phải theo cấu hình AS, client và chính sách tổ chức.

| Dữ liệu | Thời hạn | Cách kết thúc vòng đời |
|---|---|---|
| `state`, `nonce`, verifier | Một giao dịch, thường vài phút | Xóa sau callback thành công/thất bại hoặc khi giao dịch hết hạn |
| Authorization code | Ngắn, dùng một lần | AS đánh dấu đã dùng hoặc hết hạn; client xóa bản tạm |
| Access token | Thường ngắn hơn refresh token | Hết `exp`; có thể thu hồi hoặc kiểm tra trạng thái tùy loại token |
| ID token | Theo `exp` trong token | Hết hạn; client không dùng nó làm access token |
| Refresh token | Có thể dài hơn access token | Rotation, hết hạn, revocation, logout hoặc chính sách rủi ro |
| Session cookie/ID | Theo idle timeout và absolute timeout | Xóa cookie và vô hiệu hóa session phía server |
| Client secret/khóa/chứng thư | Theo chính sách credential | Rotation, thu hồi hoặc hủy khóa/chứng thư |
| Claims/UserInfo | Theo mục đích nghiệp vụ | Xóa hoặc ẩn danh theo chính sách lưu giữ dữ liệu |

### Hết hạn không giống thu hồi

Hết hạn là thời điểm dữ liệu không còn hợp lệ theo thời gian được quy định. Thu hồi là hành động chủ động làm mất hiệu lực trước khi hết hạn. Một JWT access token được xác minh cục bộ có thể vẫn hợp lệ đến `exp` sau khi refresh token bị thu hồi. Nếu cần thu hồi nhanh, hệ thống có thể dùng opaque token với introspection, denylist, token version hoặc một cơ chế kiểm tra trạng thái phù hợp.

### Refresh token rotation

Khi AS hỗ trợ rotation, mỗi lần dùng refresh token, client nhận refresh token mới và token cũ bị vô hiệu hóa. Nếu token cũ được sử dụng lại, AS có thể coi đó là dấu hiệu token đã bị sao chép và thu hồi cả token family. Client cần lưu token mới một cách nguyên tử để tránh nhiều request đồng thời dùng cùng token cũ.

Nếu nhiều tab hoặc instance cùng refresh, có thể xảy ra race condition: một request đổi token thành công, request khác dùng token cũ và kích hoạt phát hiện reuse. Cần đồng bộ thao tác refresh theo phiên/token family, cập nhật token mới nhất an toàn và xử lý lỗi yêu cầu xác thực lại.

### Logout và thu hồi

Logout có thể gồm nhiều hành động: xóa phiên cục bộ, xóa cookie, kết thúc phiên tại IdP, thu hồi refresh token và xử lý access token đã phát hành. Các hành động này không tự động đồng bộ. Ứng dụng cần nêu rõ phạm vi logout và thực hiện các endpoint/cơ chế mà provider hỗ trợ.

## 8. Rủi ro theo loại dữ liệu

| Rủi ro | Dữ liệu có thể bị ảnh hưởng | Biện pháp phòng vệ |
|---|---|---|
| Authorization code interception | Authorization code | PKCE, HTTPS, code ngắn hạn/dùng một lần, redirect URI chính xác |
| CSRF/login CSRF | State, callback, phiên ứng dụng | State ngẫu nhiên, ràng buộc giao dịch và cookie phù hợp |
| Replay ID token | ID token, nonce | Kiểm tra nonce, issuer, audience, thời hạn và chữ ký |
| Token theft | Access token, refresh token, session ID | Lưu trữ an toàn, HTTPS, giảm thời hạn, rotation/revocation |
| XSS | Token và dữ liệu phiên mà JavaScript truy cập được | CSP, output encoding, giảm quyền truy cập token, cân nhắc BFF |
| Session fixation | Session ID | Đổi session ID sau đăng nhập/nâng quyền, timeout và thu hồi phía server |
| Token substitution/confusion | ID token và access token | Kiểm tra loại token, audience, issuer và ngữ cảnh sử dụng |
| Secret leakage | Client secret, private key, chứng thư | Secret manager/HSM, quét secret, audit và rotation khẩn cấp |
| Log/URL leakage | Code, token, cookie, verifier | Redaction, không đưa token vào URL, làm sạch callback và log |
| Refresh token reuse | Refresh token family | Rotation, phát hiện reuse, thu hồi family và xác thực lại |

Một token hợp lệ về chữ ký vẫn có thể bị đánh cắp. Một session cookie hợp lệ vẫn có thể bị sử dụng từ thiết bị khác nếu bị lộ. Do đó, xác minh mật mã phải đi cùng bảo vệ nơi lưu trữ, truyền tải, quyền truy cập và hành vi phiên.

## 9. Xử lý khi dữ liệu bị lộ

Khi nghi ngờ dữ liệu nhạy cảm bị lộ, cần xác định đúng loại dữ liệu trước khi thu hồi. Biện pháp cho `client_secret` khác với access token, refresh token hoặc session ID.

1. **Phân loại:** xác định loại dữ liệu, client, user, issuer, audience, scope, thời điểm phát hành và nơi lộ.
2. **Cô lập:** hạn chế truy cập log, file, thiết bị hoặc workload bị xâm phạm; chặn đường phát tán tiếp tục.
3. **Thu hồi:** revoke refresh token/token family, vô hiệu hóa session, xoay client credential hoặc xử lý khóa/chứng thư theo loại sự cố.
4. **Đánh giá access token:** kiểm tra token đã cấp và khả năng API vẫn chấp nhận đến khi hết hạn; dùng introspection/denylist nếu hệ thống hỗ trợ.
5. **Điều tra:** rà soát token issuance, API access, secret manager audit, session events và các thay đổi cấu hình.
6. **Khôi phục:** phát hành credential mới, đăng nhập lại hoặc cấp lại token theo quy trình tin cậy; xác nhận dữ liệu cũ không còn được chấp nhận.
7. **Phòng tái diễn:** sửa nơi lưu trữ, quyền truy cập, log redaction, TTL, rotation và cảnh báo.

Ví dụ, nếu access token bị lộ, thu hồi refresh token không nhất thiết làm access token đó mất hiệu lực ngay. Nếu refresh token bị lộ, cần thu hồi token hoặc token family và đánh giá access token được cấp từ nó. Nếu session cookie bị lộ, cần vô hiệu hóa session phía server và đổi session ID; chỉ xóa cookie trên trình duyệt của người dùng không làm bản sao cookie của kẻ tấn công mất hiệu lực.

## 10. Ví dụ tổng hợp: người dùng đăng nhập cổng học tập

Một người học mở cổng học tập bằng tài khoản tổ chức:

1. Cổng tạo `state`, `nonce`, PKCE verifier và challenge; backend lưu giao dịch có TTL ngắn.
2. Trình duyệt được chuyển đến IdP với authorization request. URL chỉ chứa các tham số cần thiết, không chứa secret hoặc token.
3. IdP xác thực người dùng và chuyển trình duyệt về callback với authorization code và state.
4. Backend đối chiếu state, lấy verifier và đổi code qua token endpoint.
5. Backend xác minh ID token, đặc biệt `iss`, `aud`, `exp`, chữ ký và nonce; sau đó xóa dữ liệu giao dịch.
6. Backend tạo session ID mới, lưu phiên phía server và gửi cookie `Secure`, `HttpOnly`, `SameSite` phù hợp về trình duyệt.
7. Khi người học mở danh sách khóa học, backend dùng access token có audience và scope phù hợp để gọi API.
8. Khi access token hết hạn, backend dùng refresh token nếu được cấp; token mới được lưu an toàn và token cũ được xử lý theo chính sách rotation.
9. Khi logout, backend vô hiệu hóa phiên cục bộ, xóa cookie và thực hiện thu hồi/logout liên quan theo chính sách provider.

Trong ví dụ này, trình duyệt chỉ cần giữ session cookie. Backend quản lý giao dịch OAuth, token và credential. Nếu ứng dụng được xây dựng thành SPA hoặc mobile, nơi lưu state, verifier và token sẽ khác, nhưng nguyên tắc thời hạn ngắn, quyền tối thiểu và xóa dữ liệu sau khi dùng vẫn giữ nguyên.

## 11. Nguyên tắc thiết kế và kiểm tra triển khai

- Phân loại rõ dữ liệu định danh, dữ liệu giao dịch, credential, token và session identifier.
- Mỗi giao dịch có `state`, `nonce`, PKCE verifier riêng; đặt TTL và xóa sau khi hoàn tất.
- Authorization code phải được đổi một lần, trong thời gian ngắn, đúng client/redirect URI và PKCE.
- Access token chỉ gửi đến API có audience phù hợp; không dùng ID token thay access token.
- ID token chỉ được client OIDC xác minh; kiểm tra chữ ký, issuer, audience, thời hạn và nonce.
- Refresh token được bảo vệ như credential có giá trị cao; ưu tiên rotation và xử lý reuse.
- Session ID được xoay sau đăng nhập/nâng quyền; cookie có Secure, HttpOnly và SameSite phù hợp.
- Client secret/khóa riêng chỉ tồn tại ở confidential client và hệ thống quản lý bí mật; không nhúng vào SPA/mobile.
- Không lưu token, code, verifier, cookie hoặc secret trong URL, log, analytics, crash report hay ticket.
- Đặt thời hạn và quy trình thu hồi riêng cho phiên IdP, phiên ứng dụng, access token, refresh token và client credential.
- Kiểm tra hành vi khi logout, refresh đồng thời, provider lỗi, token bị lộ và thiết bị bị mất.
- Xác định rõ dữ liệu nào được backup, mã hóa, giữ lại và xóa theo chính sách lưu giữ.

## 12. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** vai trò, authorization code, access token và refresh token.
- **Proof Key for Code Exchange – RFC 7636:** vòng đời và cách dùng PKCE verifier/challenge.
- **OpenID Connect Core 1.0:** ID token, nonce, claims và xác minh kết quả xác thực.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token tại authorization server.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ code, token, redirect và refresh token.
- **OAuth 2.0 for Native Apps – RFC 8252:** áp dụng OAuth cho ứng dụng di động/native.

Thời hạn token, cách lưu trữ và khả năng thu hồi phụ thuộc provider, loại client và kiến trúc ứng dụng. Trước khi triển khai, cần kiểm tra hành vi thực tế của AS, xác định chủ sở hữu từng loại dữ liệu và thử cả luồng bình thường lẫn các tình huống lỗi, logout, refresh đồng thời và rò rỉ credential.
