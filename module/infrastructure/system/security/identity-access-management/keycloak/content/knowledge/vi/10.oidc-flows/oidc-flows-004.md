# Đổi authorization code tại token endpoint

Trong Authorization Code Flow, Keycloak không trả toàn bộ token cho ứng dụng ngay trong callback đăng nhập thông thường. Callback mang một authorization code ngắn hạn. Ứng dụng dùng code đó cùng các bằng chứng cần thiết để yêu cầu token tại token endpoint.

Bước trao đổi này nối kết kết quả đăng nhập ở trình duyệt với client đã bắt đầu giao dịch. Nó phải ràng buộc đúng **issuer, client, redirect URI, authorization code và PKCE verifier nếu luồng sử dụng PKCE**, đồng thời xác thực confidential client theo phương thức đăng ký.

Bài này hướng dẫn xây dựng request đúng, kiểm tra response, xử lý code dùng một lần và chẩn đoán lỗi mà không chuyển sang những luồng kém phù hợp để né lỗi cấu hình.

## 1. Authorization code đại diện cho điều gì?

Authorization code là một giá trị do authorization server cấp sau khi những điều kiện của bước cấp phép tương ứng đã được đáp ứng. Nó không phải access token, ID token hoặc mật khẩu của người dùng.

Ứng dụng phải coi code là một giá trị opaque: nhận, bảo vệ và gửi tới đúng token endpoint theo giao thức. Không phân tích cấu trúc bên trong code để suy ra danh tính, quyền hoặc trạng thái phiên.

Các đặc tính quan trọng:

- Có thời hạn ngắn theo cấu hình server.
- Gắn với client và ngữ cảnh cấp phép.
- Có các ràng buộc như redirect URI và PKCE theo giao dịch.
- Chỉ được sử dụng thành công một lần theo cơ chế authorization code.
- Không nên xuất hiện trong log, ticket, ảnh chụp hoặc request gửi cho bên thứ ba.

Một code bị lộ vẫn là bằng chứng nhạy cảm dù nó ngắn hạn. PKCE và client authentication giúp bảo vệ những ràng buộc nhất định, không làm việc phát tán code trở nên vô hại.

## 2. Vị trí của bước trao đổi trong luồng

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant C as Client ứng dụng
    participant K as Keycloak
    participant A as API
    C->>C: Tạo transaction, state, nonce và PKCE theo hồ sơ
    B->>K: Authorization request
    K->>K: Xác thực người dùng, MFA/consent khi áp dụng
    K-->>B: Chuyển về callback với code và state
    B->>C: Gọi callback
    C->>C: Kiểm tra transaction và issuer mong đợi
    C->>K: POST token endpoint với code và bằng chứng cần thiết
    K->>K: Kiểm tra client, code và các ràng buộc
    K-->>C: Token response hoặc lỗi
    C->>C: Xác minh kết quả OIDC và tạo phiên ứng dụng
    C->>A: Gọi API bằng access token phù hợp
```

Với SPA, phần client thực hiện token request có thể chạy trong trình duyệt. Với backend/BFF, token request được thực hiện trên máy chủ. Hai kiến trúc có cách giữ credential và token khác nhau, nhưng các ràng buộc giao thức vẫn cần đúng.

Token endpoint không phải trang đăng nhập để hiển thị cho người dùng. Nó nhận request giao thức và trả dữ liệu tương ứng, thường là JSON.

## 3. Chuẩn bị trước khi nhận callback

Khi bắt đầu đăng nhập, client nên lưu một transaction có thời hạn và gắn với ngữ cảnh trình duyệt phù hợp:

```text
expected issuer
client ID
redirect URI đã dùng
giá trị state
nonce nếu luồng sử dụng
PKCE verifier nếu luồng sử dụng
thời điểm tạo và thời hạn transaction
trạng thái: pending / processing / completed / failed
```

Các giá trị ngẫu nhiên phải được tạo bằng nguồn phù hợp cho mục đích bảo mật. Không dùng một verifier cố định cho mọi người dùng hoặc một state chỉ chứa username dễ đoán.

Expected issuer và token endpoint phải đến từ cấu hình/discovery đã tin cậy. Không nhận một URL token endpoint tùy ý từ callback để quyết định nơi gửi code, secret hoặc assertion.

### Kiểm tra callback trước khi đổi code

Trước khi gọi token endpoint:

1. Xác định transaction bằng cơ chế đã thiết kế.
2. Kiểm tra state và sự gắn kết với transaction/trình duyệt tương ứng.
3. Kiểm tra transaction còn hiệu lực và chưa hoàn tất hoặc bị xử lý trái phép lần nữa.
4. Xử lý error response nếu Keycloak trả lỗi cấp phép thay vì code.
5. Xác nhận issuer trong response khi giao thức/hồ sơ sử dụng cơ chế đó.
6. Lấy code và dữ liệu đã lưu để xây dựng token request.

Không tiếp tục đổi code khi state thiếu, sai hoặc transaction không xác định chỉ để “thử xem token endpoint có chấp nhận không”. Đây là ranh giới của luồng đăng nhập, không chỉ là kiểm tra giao diện.

## 4. Xác định đúng token endpoint và client

Với realm ví dụ `workforce`, token endpoint có thể là:

```text
https://identity.example.test/realms/workforce/protocol/openid-connect/token
```

Ứng dụng nên lấy endpoint từ metadata OIDC của issuer đã được xác nhận, thay vì ghép URL từ đầu vào không tin cậy.

Các điểm cần đối chiếu:

| Giá trị | Ý nghĩa |
|---|---|
| Issuer | Realm/bên phát hành đã bắt đầu giao dịch |
| Client ID | Client tham gia authorization request |
| Internal client ID | Định danh quản trị, không dùng thay `client_id` giao thức |
| Redirect URI | Callback đã gắn với giao dịch |
| Authenticator | Phương thức xác thực client được đăng ký |

Một code của realm A không được đem đổi tùy ý ở realm B. Một code cấp cho client A không trở thành code của client B vì cả hai do cùng đội vận hành.

## 5. Request của public client dùng PKCE

Public client không có shared secret tĩnh mà nó có thể bảo vệ đáng tin cậy. Với Authorization Code cùng PKCE, token request mang `client_id`, code và verifier của giao dịch.

```http
POST /realms/workforce/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=portal-spa&code=<authorization-code-da-form-encode>&redirect_uri=https%3A%2F%2Fportal.example.test%2Foidc%2Fcallback&code_verifier=<pkce-verifier-da-form-encode>
```

Ví dụ sử dụng placeholder, không phải request có thể chạy ngay. Thư viện form encoding phải xử lý đúng từng giá trị; tránh nối chuỗi thủ công làm ký tự `+`, `&` hoặc `%` bị hiểu sai hay bị mã hóa hai lần.

Các tham số có trách nhiệm khác nhau:

| Tham số | Mục đích |
|---|---|
| `grant_type=authorization_code` | Chọn bước trao đổi authorization code |
| `client_id` | Nhận diện public client đang trao đổi |
| `code` | Giá trị được nhận từ callback hợp lệ |
| `redirect_uri` | Ràng buộc về callback theo giao dịch và yêu cầu giao thức |
| `code_verifier` | Chứng minh sở hữu verifier tương ứng challenge đã gửi trước đó |

Không nhúng client secret vào SPA để làm request này trông giống confidential client.

## 6. PKCE được kiểm tra như thế nào?

Với phương thức S256:

```text
code_challenge = BASE64URL_WITHOUT_PADDING(SHA256(ASCII(code_verifier)))
```

Challenge được gửi ở authorization request. Verifier được giữ lại và gửi ở token request.

Verifier cần tuân thủ yêu cầu định dạng và entropy của PKCE. Một cách tạo phổ biến là lấy byte ngẫu nhiên đủ mạnh rồi mã hóa base64url không padding để tạo chuỗi hợp lệ; không dùng chuỗi tùy ý quá ngắn hoặc dữ liệu có thể đoán.

Những lỗi thường gặp:

- Gửi lại challenge thay vì verifier.
- Tạo verifier mới tại callback thay vì dùng verifier đã lưu.
- Mất transaction do reload, cookie hoặc thay đổi host.
- Dùng nhầm verifier của một tab/transaction khác.
- Dùng base64 thông thường hoặc phép biến đổi khác S256 đã khai báo.
- Chia sẻ một verifier cố định giữa nhiều lần đăng nhập.

PKCE không yêu cầu gửi private key hoặc client secret. Nó cũng không thay client authentication khi một confidential client cần xác thực theo cấu hình.

Không tự hạ cấp sang `plain` hoặc bỏ PKCE khi kiểm tra thất bại. Cần sửa việc tạo, lưu và sử dụng đúng verifier.

## 7. Request của confidential client

Một backend có khả năng giữ credential phải xác thực client theo phương thức đã đăng ký. PKCE, nếu được yêu cầu hoặc sử dụng, vẫn được kiểm tra song song.

Ví dụ dùng client secret qua HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <giá trị do thư viện OAuth tạo từ credential client>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code-da-form-encode>&redirect_uri=https%3A%2F%2Fportal.example.test%2Foidc%2Fcallback&code_verifier=<pkce-verifier-da-form-encode>
```

Thư viện cần xử lý quy tắc mã hóa của phương thức OAuth. Base64 trong Basic không mã hóa bảo mật dữ liệu; HTTPS vẫn cần thiết.

Nếu client đăng ký một phương thức khác, request phải phù hợp phương thức đó:

| Phương thức | Bằng chứng tương ứng |
|---|---|
| Client secret qua phương thức được cho phép | Shared secret theo hợp đồng |
| private_key_jwt | Client assertion được ký với private key đã đăng ký |
| X.509/mTLS theo hồ sơ | Bằng chứng chứng thư/khóa qua cơ chế TLS và ánh xạ tin cậy |

Không đồng thời thử nhiều phương thức xác thực trong cùng request như một cách dự phòng. Không tự chuyển từ private key sang secret nếu policy yêu cầu private key nhưng request đang lỗi.

Secret đúng không làm code sai trở thành hợp lệ. Client assertion đúng cũng không bỏ qua redirect URI hoặc PKCE.

## 8. Ràng buộc redirect URI phải giữ nguyên

Token request cần gửi redirect URI đúng theo yêu cầu của giao dịch, đặc biệt phải khớp giá trị đã dùng khi authorization request có tham số đó.

Các khác biệt sau có thể là giá trị khác:

```text
https://portal.example.test/oidc/callback
https://portal.example.test/oidc/callback/
http://portal.example.test/oidc/callback
https://portal.example.test:8443/oidc/callback
```

Không đổi callback ở bước token để chuyển kết quả sang một URL thuận tiện hơn. Nếu cần quay người dùng tới trang nghiệp vụ sau đăng nhập, quản lý đích điều hướng đó riêng bằng cơ chế an toàn của ứng dụng.

Valid Redirect URIs trong Keycloak quyết định tập callback được chấp nhận tại bước phù hợp. Nó không cho phép token request chọn tùy ý một callback khác với transaction chỉ vì cả hai đều nằm trong danh sách.

Dùng lại giá trị đã lưu thay vì tái dựng từ Host header hoặc request callback không được kiểm soát. Sau reverse proxy, việc suy ra scheme/host sai thường gây mismatch; cần sửa cấu hình URL công khai và proxy trust phù hợp.

## 9. Scope của code đã được xác lập từ bước cấp phép

Authorization code gắn với phạm vi đã được yêu cầu và chấp nhận trong luồng cấp phép. Không thêm tùy ý `scope=admin` hoặc tên role ở token request để tự nâng quyền.

Nếu một chức năng mới cần optional client scope chưa được cấp cho luồng, ứng dụng phải dùng cơ chế cấp phép phù hợp và kiểm chứng theo thiết kế. Token endpoint không phải màn hình chọn lại mọi quyền sau khi đã có code.

Dù token có role/scope, kết quả cuối cùng vẫn phụ thuộc:

- Role hiệu lực của chủ thể.
- Role scope mappings và client scopes áp dụng.
- Protocol mappers.
- Audience và Client Policies liên quan.
- Quyết định tại API nhận token.

Client authentication chỉ chứng minh client. Nó không tự cấp thêm role cho người dùng hoặc service account.

## 10. Xử lý token response

Một response thành công có thể có dạng:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "<refresh-token>",
  "refresh_expires_in": 1800,
  "id_token": "<id-token>",
  "scope": "openid profile billing-read"
}
```

Các thời hạn chỉ là ví dụ, không phải mặc định Keycloak. Tập field thực tế phụ thuộc luồng, cấu hình, scope và việc refresh token/ID token được phát hành.

### Phân biệt mục đích token

| Giá trị | Mục đích |
|---|---|
| Access token | Gọi API theo audience và quyền được cấp |
| ID token | Client OIDC xác minh kết quả đăng nhập |
| Refresh token | Xin token mới theo điều kiện của luồng/phiên |
| `expires_in` | Thông tin thời gian sống tương đối của access token theo response |
| `scope` | Phạm vi được phản ánh trong response theo cấu hình/giao thức |

Không coi mọi token là một JWT có thể giải mã theo cùng schema. Không dùng ID token để gọi API thay access token. Không gửi refresh token đến API nghiệp vụ.

### Chưa tạo phiên đăng nhập chỉ vì HTTP thành công

Client OIDC phải xác minh ID token theo thư viện và hồ sơ phù hợp:

- Issuer khớp expected issuer của transaction.
- Chữ ký/thuật toán theo nguồn khóa đã tin cậy.
- Audience dành cho đúng client và authorized party khi áp dụng.
- Thời hạn và các điều kiện thời gian tương ứng.
- Nonce khớp transaction khi được sử dụng.
- Những yêu cầu bổ sung của luồng/hồ sơ.

Nếu có claim hash hoặc những điều kiện OIDC liên quan, xử lý theo giao thức và thư viện phù hợp. Không tự viết một bước chỉ decode payload rồi tin `sub`.

Chỉ sau khi xác minh thành công mới thiết lập danh tính và phiên ứng dụng. Việc xoay định danh phiên ứng dụng và lưu cookie/token phải theo mô hình bảo vệ phiên của hệ thống.

## 11. API vẫn cần tự xác minh access token

Token endpoint trả thành công không phải bằng chứng rằng một API bất kỳ nên chấp nhận token đó.

API phải kiểm tra theo hợp đồng:

```text
issuer được phép
chữ ký/nguồn xác minh đúng cho loại token
hạn sử dụng và điều kiện hồ sơ
audience dành cho API
role/scope đúng namespace
phạm vi tenant và tài nguyên
điều kiện nghiệp vụ
```

`azp` có thể nhận diện client trong ngữ cảnh phát hành, nhưng không thay audience. Role của một client khác cũng không tự là quyền của API hiện tại.

Một người dùng hoàn thành MFA và nhận token vẫn có thể không được duyệt hóa đơn khác tenant hoặc do chính mình lập. Bước trao đổi code không thay thế phân quyền tài nguyên.

## 12. Code dùng một lần và vấn đề retry

Trình duyệt có thể tải lại callback, người dùng bấm Back hoặc hai request gần nhau cùng xử lý một transaction. Nếu cả hai đều gửi code đến token endpoint, lần dùng lại sẽ không phải một giao dịch trao đổi độc lập hợp lệ.

Client nên kiểm soát trạng thái transaction để tránh xử lý đồng thời:

```text
pending -> processing -> completed
                     -> failed
```

Việc khóa/đánh dấu processing cần phù hợp với kiến trúc nhiều replica. Chỉ một biến trong bộ nhớ của một process có thể không đủ nếu callback đi tới nhiều instance.

### Khi response bị mất

Một tình huống khó là Keycloak đã dùng code và phát hành response nhưng kết nối bị ngắt trước khi client nhận được.

Không thể mặc định code chưa được dùng. Retry mù quáng cùng code có thể nhận lỗi dùng lại; cơ chế server còn có thể có phản ứng bảo mật bổ sung theo triển khai.

Cách xử lý cần phân biệt:

- Lỗi được biết là xảy ra trước khi request được gửi.
- Lỗi có trạng thái xử lý không xác định.
- Lỗi giao thức rõ ràng như code hết hạn, sai verifier hoặc đã dùng.

Dùng thư viện có hành vi retry phù hợp, giới hạn lần thử và không lặp lại mãi một `invalid_grant`. Khi không thể khôi phục an toàn, bắt đầu một giao dịch cấp phép mới theo trải nghiệm ứng dụng đã thiết kế.

Không lưu code lâu dài để thử lại sau hoặc dùng nó như credential gọi API.

## 13. Phân biệt lỗi theo lớp

| Lỗi/triệu chứng | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| `invalid_request` | Thiếu/trùng tham số, form encoding hoặc request không hợp lệ |
| `invalid_client` | Client ID/realm sai, method không khớp, credential sai hoặc không được chấp nhận |
| `unauthorized_client` | Client không được phép dùng grant/luồng tương ứng |
| `unsupported_grant_type` | Giá trị grant không đúng hoặc không được hỗ trợ |
| `invalid_grant` | Code hết hạn/đã dùng, sai ràng buộc client/redirect/PKCE hoặc điều kiện grant khác |
| Response HTML hoặc redirect đăng nhập | Có thể gọi sai endpoint hoặc proxy can thiệp |
| Backend thành công, browser lỗi | Có thể do CORS hoặc chính sách trình duyệt ở đường gọi trực tiếp |

Mã lỗi và status cụ thể phải đọc theo response của phiên bản/ngữ cảnh, không coi bảng là danh sách nguyên nhân duy nhất.

### Trình tự chẩn đoán `invalid_grant`

1. Code có đến từ transaction đúng issuer/client không?
2. Code có còn trong thời hạn và chưa dùng thành công không?
3. Có hai callback đang xử lý song song không?
4. Redirect URI có đúng giá trị đã dùng không?
5. PKCE verifier có phải giá trị ban đầu của transaction không?
6. Giá trị form có bị mã hóa sai hoặc hai lần không?
7. Phiên/ngữ cảnh grant có thay đổi theo điều kiện server không?

Không regenerate client secret để chữa mọi `invalid_grant`. Nếu secret đúng nhưng verifier sai, thay secret vừa không sửa nguyên nhân vừa gây tác động tới consumer khác.

### Khi PKCE hoặc policy từ chối

Sửa request và cách lưu transaction. Không bật Direct Access Grants, bỏ PKCE hoặc mở rộng redirect URI để tránh kiểm tra của Authorization Code Flow.

## 14. Cấu hình Keycloak cần đối chiếu

Với client OIDC dùng code flow, kiểm tra:

- Đúng realm và protocol.
- Standard Flow hoặc cấu hình luồng code tương ứng được bật.
- Client authentication bật/tắt theo đúng public/confidential client và method được chọn.
- Valid Redirect URIs đúng callback.
- Yêu cầu PKCE theo client/hồ sơ/Client Policies phù hợp.
- Client scopes và mapper đáp ứng hợp đồng token.
- Role/scope/audience của API được thiết kế riêng.
- URL công khai, discovery và proxy configuration nhất quán.

Tên mục có thể khác theo phiên bản. Việc bật luồng code không yêu cầu bật thêm mọi loại grant khác.

Nếu client dùng secret/private key/chứng thư, kiểm tra phiên bản credential trên toàn bộ replica. Lỗi sau rotation có thể chỉ xảy ra ở những instance chưa nạp cấu hình mới.

## 15. Ranh giới browser, CORS và lưu token

### SPA gọi trực tiếp

Token request cross-origin từ browser chịu CORS. Cấu hình Web Origins phải phù hợp client và endpoint. Request form thông thường có thể không cần preflight nếu không có yếu tố làm phát sinh preflight; không thấy OPTIONS không chứng minh CORS không áp dụng.

CORS không thay code, PKCE hoặc bảo vệ token khỏi XSS. Không đưa secret vào frontend để chữa lỗi CORS hoặc `invalid_client`.

### Backend/BFF đổi code

Request máy chủ đến token endpoint không chịu cơ chế CORS của trình duyệt. Frontend có thể dùng phiên ứng dụng, còn token/credential được giữ ở backend theo kiến trúc.

Cookie phiên cần bảo vệ phù hợp như Secure, HttpOnly, SameSite và cơ chế CSRF cho những thao tác liên quan. Những cờ này không thay việc xác minh token response.

### Callback không nên là nơi phát tán code

Hạn chế nội dung và tài nguyên bên thứ ba trên callback trong lúc URL còn mang code. Làm sạch URL hoặc điều hướng sang trang ứng dụng sau khi xử lý theo thiết kế.

Kiểm tra access log, tracing và công cụ theo dõi lỗi có ghi toàn bộ query/body hay không. Authorization code và verifier không nên nằm trong dữ liệu chẩn đoán được chia sẻ rộng.

## 16. Audit và dữ liệu cần quan sát

Thông tin hữu ích gồm:

```text
transaction/correlation ID do ứng dụng quản lý
issuer và client ID
bước xử lý hiện tại
thời điểm và độ trễ token request
kết quả và mã lỗi đã lọc
phiên bản credential nếu liên quan
```

Không ghi:

- Authorization code nguyên vẹn.
- PKCE verifier.
- Client secret, private key hoặc client assertion.
- Access token, ID token, refresh token.
- Toàn bộ Authorization header hoặc form token request.

Error description từ bên ngoài cần được xử lý an toàn trước khi hiển thị hoặc ghi nhận. Không phản chiếu nguyên nội dung vào HTML hay thông báo cho người dùng.

Đối với sự cố, liên kết log ứng dụng với user/admin events và log Keycloak theo thông tin thực sự được phát hành. Không giả định một ID correlation tự động có mặt ở mọi nguồn nếu chưa triển khai cơ chế truyền/liên kết.

## 17. Ma trận kiểm chứng trao đổi code

| Trường hợp | Kết quả mong đợi |
|---|---|
| Code đúng, transaction đúng, bằng chứng hợp lệ | Nhận response và xác minh thành công |
| Code của client khác | Không được đổi như code của client hiện tại |
| Token endpoint thuộc realm khác | Không chấp nhận sai ngữ cảnh |
| Sai redirect URI | Bị từ chối theo ràng buộc giao dịch |
| Thiếu hoặc sai verifier khi PKCE bắt buộc | Bị từ chối |
| Secret đúng nhưng verifier sai | Không được bỏ qua PKCE |
| Verifier đúng nhưng confidential client xác thực sai | Không được bỏ qua client authentication |
| Code đã dùng hoặc hết hạn | Không được dùng lại như giao dịch mới |
| Hai callback cùng xử lý | Client ngăn trao đổi trùng, không tạo trạng thái đăng nhập mâu thuẫn |
| Mất response sau khi gửi | Có hành vi khôi phục an toàn, không retry vô hạn |
| HTTP thành công nhưng ID token sai issuer/audience/nonce | Không tạo phiên đăng nhập hợp lệ |
| Access token đúng nhưng API sai audience/tenant | API từ chối theo phạm vi |
| Token response thiếu field ứng dụng bắt buộc | Không âm thầm sử dụng dữ liệu khác thay thế |
| Callback và lỗi được quan sát | Không để lộ code, verifier hoặc token |

Đổi authorization code là bước xác nhận các ràng buộc của giao dịch đã bắt đầu. Một tích hợp hoàn chỉnh phải gửi đúng request, xác minh đúng response và giữ nguyên ranh giới giữa đăng nhập, thông tin xác thực client, token và quyền tại API.