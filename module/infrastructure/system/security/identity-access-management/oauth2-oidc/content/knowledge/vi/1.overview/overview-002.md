# OpenID Connect là gì và lớp xác thực bổ sung trên OAuth

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Tổng quan**. Phạm vi của module là:

> Phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token và ID token. Học xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật dùng chung cho nhiều nền tảng. Các cơ chế trong bài được trình bày ở mức giao thức và có thể áp dụng cho ứng dụng web, ứng dụng di động, ứng dụng một trang và dịch vụ; không giới hạn vào Java, Spring hay Spring Security.

Sau bài học, người học có thể giải thích vì sao OAuth 2.0 không tự định nghĩa một giao thức đăng nhập hoàn chỉnh, mô tả cách OpenID Connect (OIDC) bổ sung lớp nhận dạng và xác thực, phân biệt ID token với access token, và nhận diện các bước chính để một ứng dụng tin cậy kết quả xác thực.

## OAuth 2.0 giải quyết việc gì?

OAuth 2.0 là framework ủy quyền. Nó cho phép một ứng dụng (client) nhận quyền truy cập có giới hạn vào tài nguyên được bảo vệ, thường thay mặt người dùng, mà không cần người dùng cung cấp mật khẩu của mình cho ứng dụng đó.

Ví dụ, người dùng cho một ứng dụng lịch truy cập danh sách sự kiện trong tài khoản của họ. Ứng dụng lịch chuyển người dùng đến máy chủ ủy quyền để đăng nhập và chấp thuận quyền truy cập. Sau đó, ứng dụng nhận một **access token** và gửi token này đến API lịch (resource server). API kiểm tra token và quyết định yêu cầu có được phép hay không.

OAuth tập trung trả lời câu hỏi **“client được phép làm gì với tài nguyên nào?”**. Nó định nghĩa các vai trò, cách cấp quyền và cách client nhận thông tin xác thực để gọi tài nguyên. Bản thân OAuth 2.0 không chuẩn hóa cách client xác định danh tính người dùng cuối, không quy định một định dạng ID token, và không định nghĩa đầy đủ quy trình đăng nhập để ứng dụng có thể dùng kết quả đó làm danh tính phiên.

Vì vậy, không thể chỉ nhìn thấy một access token rồi kết luận người dùng nào đã đăng nhập. Access token có thể là chuỗi opaque hoặc token có cấu trúc như JWT; nó có thể đại diện cho quyền của client, quyền được ủy quyền của người dùng hoặc một chủ thể khác tùy cách hệ thống thiết kế. Ngay cả khi access token chứa claim giống thông tin người dùng, ý nghĩa và cách sử dụng của nó vẫn phụ thuộc vào hợp đồng giữa issuer và API nhận token.

## OpenID Connect bổ sung lớp xác thực như thế nào?

OpenID Connect là một lớp nhận dạng (identity layer) được xây dựng trên OAuth 2.0. OIDC tái sử dụng các cơ chế điều hướng, cấp authorization code và trao đổi token của OAuth, đồng thời bổ sung quy tắc chuẩn để client yêu cầu và nhận thông tin xác thực về người dùng.

Khi client yêu cầu scope `openid`, yêu cầu OAuth trở thành một yêu cầu OIDC. Sau khi người dùng xác thực tại OpenID Provider (OP), client có thể nhận **ID token**. ID token là một JWT chứa các claim xác nhận sự kiện xác thực và định danh chủ thể theo issuer, chẳng hạn `iss`, `sub`, `aud`, `exp` và `iat`. OIDC cũng định nghĩa cách lấy thông tin người dùng qua UserInfo endpoint và cách khám phá cấu hình của provider.

Các vai trò thường gặp:

- **End-user**: người dùng thực hiện đăng nhập và có thể chấp thuận việc chia sẻ thông tin hoặc quyền truy cập.
- **OpenID Provider (OP)**: hệ thống xác thực người dùng và phát hành kết quả OIDC. Trong nhiều triển khai, OP cũng là authorization server của OAuth.
- **Relying Party (RP)**: ứng dụng dựa vào kết quả xác thực từ OP; trong OIDC, đây chính là client.
- **Resource server**: API bảo vệ dữ liệu hoặc chức năng và kiểm tra access token trước khi phục vụ yêu cầu.

OIDC không thay thế OAuth. Hai giao thức giải quyết hai câu hỏi liên quan nhưng khác nhau:

| Khía cạnh | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Mục tiêu chính | Ủy quyền truy cập tài nguyên | Xác thực và cung cấp thông tin định danh cho client |
| Câu hỏi | Client được phép truy cập gì? | Người dùng đã được OP xác thực là chủ thể nào? |
| Thông tin token tiêu biểu | Access token | ID token; thường đồng thời có access token |
| Nơi tiêu thụ token | Resource server/API tiêu thụ access token | RP/client xác minh ID token; API tiêu thụ access token |
| Phạm vi | Scope mô tả quyền truy cập | Scope `openid` kích hoạt OIDC; các scope khác yêu cầu nhóm claim hoặc quyền bổ sung |

Một phiên đăng nhập OIDC thường đồng thời tạo ra một phiên ứng dụng và có thể cấp access token để gọi API. Hai việc này cần được quản lý riêng: phiên ứng dụng xác định trạng thái đăng nhập tại client, còn access token thể hiện quyền truy cập mà resource server chấp nhận.

## Các thành phần OIDC quan trọng

### ID token và các claim

ID token là bằng chứng có cấu trúc về kết quả xác thực mà OP gửi cho RP. Nó thường được mã hóa dưới dạng JWT gồm header, payload và chữ ký. Payload chứa các claim. Một số claim cốt lõi:

| Claim | Ý nghĩa |
|---|---|
| `iss` | Issuer phát hành token; RP phải đối chiếu chính xác với issuer đáng tin cậy đã cấu hình. |
| `sub` | Định danh chủ thể do issuer cấp. Đây là khóa định danh phù hợp để liên kết tài khoản trong phạm vi issuer. |
| `aud` | Đối tượng nhận token; với ID token, phải bao gồm client ID của RP. |
| `exp` | Thời điểm hết hạn, tính theo Unix time. |
| `iat` | Thời điểm phát hành. |
| `nonce` | Giá trị ràng buộc phản hồi với yêu cầu xác thực ban đầu khi client đã gửi nonce. |
| `auth_time` | Thời điểm người dùng được xác thực, nếu được yêu cầu hoặc provider cung cấp. |
| `email`, `email_verified` | Email và trạng thái xác minh email, nếu được yêu cầu và được provider cung cấp. |

`sub` có ý nghĩa trong phạm vi issuer. Vì vậy, khi lưu tài khoản liên kết từ nhiều provider, ứng dụng nên dùng cặp `(iss, sub)` làm định danh bên ngoài. Email có thể thay đổi, có thể được dùng lại hoặc có chính sách xác minh khác nhau; không nên mặc định email là khóa định danh ổn định duy nhất.

ID token dành cho RP/client để xác minh kết quả xác thực. Không dùng ID token làm access token để gọi API. API phải kiểm tra access token theo hợp đồng của chính API và issuer, bao gồm audience, scope hoặc quyền cần thiết.

### Access token và UserInfo

Access token là thông tin xác thực được gửi đến resource server để truy cập tài nguyên. Token có thể là opaque hoặc JWT; client không nên tự suy đoán định dạng hay giải mã token để quyết định quyền. Resource server mới là bên có trách nhiệm xác minh token theo cấu hình tin cậy của nó.

OIDC định nghĩa UserInfo endpoint để RP lấy thêm claim về người dùng bằng cách gửi access token hợp lệ. Khi dùng endpoint này, RP cần kiểm tra claim `sub` trong phản hồi khớp với `sub` của ID token đã xác minh. UserInfo có thể trả về ít claim hơn những gì client yêu cầu, tùy consent, chính sách provider và dữ liệu sẵn có.

### Scope và claim

Scope là các giá trị client gửi trong yêu cầu authorization để nêu phạm vi thông tin hoặc quyền mà client cần. OIDC yêu cầu scope `openid`; thiếu scope này thì yêu cầu không phải là yêu cầu OIDC.

Các scope OIDC thường gặp gồm:

- `profile`: yêu cầu nhóm claim hồ sơ như tên hiển thị hoặc ảnh đại diện.
- `email`: yêu cầu claim email và có thể cả `email_verified`.
- `address`: yêu cầu thông tin địa chỉ.
- `phone`: yêu cầu thông tin số điện thoại.
- `offline_access`: yêu cầu quyền nhận refresh token để duy trì quyền truy cập khi người dùng không hiện diện; provider có thể yêu cầu consent hoặc điều kiện bổ sung.

Scope không bảo đảm mọi claim tương ứng sẽ luôn xuất hiện. Provider có thể không có dữ liệu, người dùng có thể từ chối chia sẻ, hoặc chính sách có thể giới hạn phản hồi. Ngoài các scope chuẩn của OIDC, hệ thống còn có thể dùng scope riêng như `orders.read` hoặc `calendar.events` cho quyền truy cập API. Những scope API này không đồng nghĩa với claim danh tính.

## Luồng đăng nhập OIDC Authorization Code

Với ứng dụng web, SPA và ứng dụng native hiện đại, luồng Authorization Code là lựa chọn nền tảng phổ biến. Client đưa người dùng đến OP qua trình duyệt, nhận authorization code qua redirect URI, rồi đổi code lấy token tại token endpoint. Với client công khai như SPA hoặc ứng dụng di động, cần dùng PKCE để ràng buộc code với client đã khởi tạo yêu cầu.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Ứng dụng (RP)
    participant P as OpenID Provider
    participant A as API (Resource Server)
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>U: Chuyển hướng đến authorization endpoint
    U->>P: Yêu cầu đăng nhập với scope=openid
    P->>U: Xác thực người dùng và xử lý consent
    P->>U: Redirect về RP với authorization code và state
    U->>C: Chuyển authorization code và state
    C->>C: Kiểm tra state
    C->>P: Gửi code, redirect_uri và PKCE verifier đến token endpoint
    P->>C: Trả ID token, access token và có thể refresh token
    C->>C: Xác minh ID token và tạo phiên ứng dụng
    C->>A: Gửi access token khi gọi API
    A->>A: Xác minh token và quyền truy cập
```

Các bước chính:

1. **Đăng ký client.** Client đăng ký với OP, khai báo loại client và redirect URI chính xác. Ứng dụng phía máy chủ có thể là confidential client và xác thực tại token endpoint bằng thông tin xác thực được cấp. SPA và ứng dụng native là public client: mã chạy trên thiết bị người dùng không thể giữ an toàn một client secret dùng chung.
2. **Tạo yêu cầu xác thực.** Client tạo `state` ngẫu nhiên, `nonce` ngẫu nhiên và cặp PKCE gồm `code_verifier` cùng `code_challenge`. Client chuyển hướng trình duyệt đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, `scope=openid` cùng các scope cần thiết, `state`, `nonce`, `code_challenge` và `code_challenge_method=S256`.
3. **Xác thực và consent.** OP xác thực người dùng theo chính sách của nó, có thể áp dụng MFA hoặc kiểm tra thêm ngữ cảnh. Nếu yêu cầu quyền chia sẻ dữ liệu, OP có thể hiển thị màn hình consent. Người dùng có thể chấp thuận, từ chối hoặc chỉ cấp một phần quyền tùy provider.
4. **Nhận authorization code.** OP chuyển trình duyệt về redirect URI đã đăng ký kèm code và state. Client so sánh state nhận được với giá trị đã lưu cho yêu cầu tương ứng. Code có thời hạn ngắn, chỉ dùng một lần và được ràng buộc với client cùng redirect URI theo quy tắc của giao thức.
5. **Đổi code lấy token.** Client gửi code, redirect URI và `code_verifier` đến token endpoint. OP kiểm tra PKCE bằng cách tính challenge từ verifier và so sánh với challenge ban đầu. Confidential client còn thực hiện xác thực client theo phương thức đã đăng ký. Nếu hợp lệ, OP trả token.
6. **Xác minh ID token.** RP kiểm tra chữ ký, issuer, audience, thời hạn và các ràng buộc của yêu cầu như nonce. Chỉ sau khi xác minh thành công, RP mới dùng các claim được phép để thiết lập danh tính đăng nhập.
7. **Tạo phiên và gọi API.** RP tạo phiên ứng dụng theo chính sách riêng. Khi cần truy cập API, client gửi access token qua kênh được bảo vệ; resource server tự xác minh token và quyền trước khi trả dữ liệu.

Yêu cầu authorization minh họa có thể chứa các tham số sau (giá trị chỉ là chỗ giữ chỗ, không phải URL dùng trực tiếp):

```text
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20email&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256
```

`state`, `nonce` và PKCE có mục đích khác nhau. `state` liên kết phản hồi redirect với yêu cầu do client khởi tạo và giúp chống CSRF. `nonce` liên kết ID token với yêu cầu xác thực, giúp phát hiện phản hồi bị phát lại hoặc bị tráo. PKCE ràng buộc authorization code với bên nắm giữ `code_verifier`, giúp ngăn kẻ chặn được code đổi code thành token. Một cơ chế không thay thế hai cơ chế còn lại.

## Xác minh ID token trước khi tin cậy danh tính

ID token là JWT đã ký, nhưng việc giải mã payload chỉ cho thấy nội dung token; nó không chứng minh token hợp lệ. RP cần xác minh token bằng thư viện JWT/OIDC đáng tin cậy và cấu hình issuer đã được thiết lập trước. Không chọn issuer chỉ dựa trên dữ liệu do trình duyệt gửi về.

Các kiểm tra cốt lõi gồm:

- **Chữ ký:** lấy khóa công khai phù hợp từ JWKS endpoint của issuer đáng tin cậy; kiểm tra chữ ký bằng thuật toán được provider công bố và client cho phép. Không chấp nhận thuật toán tùy tiện theo header token, không bỏ qua chữ ký hoặc tự hạ cấp sang `none`.
- **Issuer (`iss`):** phải khớp chính xác issuer mà client đã cấu hình và tin cậy. Không chấp nhận token từ issuer khác chỉ vì chữ ký có thể được xác minh bằng một khóa nào đó.
- **Audience (`aud`):** phải bao gồm client ID của RP. Nếu có nhiều audience, kiểm tra thêm `azp` (authorized party) theo yêu cầu của OIDC.
- **Thời hạn:** kiểm tra `exp`; kiểm tra `iat` và các giới hạn thời gian hợp lý theo chính sách. Có thể áp dụng clock skew nhỏ, có kiểm soát.
- **Nonce:** nếu yêu cầu gửi nonce, giá trị trong ID token phải khớp với nonce đã lưu cho đúng phiên đăng nhập và phải được tiêu thụ một lần.
- **Ngữ cảnh xác thực:** nếu ứng dụng yêu cầu xác thực mới bằng `max_age`, cần kiểm tra `auth_time`; nếu chính sách yêu cầu mức bảo đảm cụ thể, cần đánh giá các claim như `acr` hoặc `amr` khi provider hỗ trợ.
- **Liên kết UserInfo:** nếu gọi UserInfo endpoint, kiểm tra `sub` trong phản hồi khớp với `sub` đã xác minh trong ID token.

Thông tin discovery của OIDC Provider thường được công bố tại đường dẫn `/.well-known/openid-configuration` gắn với issuer. Tài liệu này cho biết các endpoint và metadata như issuer, authorization endpoint, token endpoint, JWKS URI, thuật toán ký được hỗ trợ và UserInfo endpoint nếu có. Client cần lấy metadata qua HTTPS từ issuer được tin cậy, kiểm tra issuer trong metadata và quản lý việc cập nhật khóa công khai khi provider xoay vòng khóa. Không lấy JWKS từ một URL tùy ý được nhúng trong token.

Một payload minh họa có thể trông như sau:

```json
{
  "iss": "https://identity.example",
  "sub": "user-8f31",
  "aud": "web-client-123",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-0S6_WzA2Mj"
}
```

Đây chỉ là payload minh họa. Các giá trị trong JSON không có giá trị chứng minh nếu chưa xác minh chữ ký và toàn bộ claim theo ngữ cảnh yêu cầu. Ứng dụng không nên tự viết thuật toán xác minh token bằng cách tách chuỗi JWT và so sánh vài trường.

## Áp dụng theo loại ứng dụng

| Loại ứng dụng | Cách triển khai thường dùng | Điểm cần chú ý |
|---|---|---|
| Web có backend | Backend hoạt động như confidential client, thực hiện code exchange và giữ token ở phía máy chủ. Trình duyệt nhận cookie phiên ứng dụng. | Cookie nên có `Secure`, `HttpOnly` và chính sách `SameSite` phù hợp; bảo vệ các thao tác thay đổi trạng thái khỏi CSRF; không đưa token vào URL hoặc HTML. |
| SPA chạy trong trình duyệt | Authorization Code + PKCE; cân nhắc mô hình Backend-for-Frontend (BFF) để backend giữ token và trình duyệt chỉ giữ cookie phiên. | Không nhúng client secret vào JavaScript. Giảm thời gian và phạm vi token tồn tại trong bộ nhớ trình duyệt; chống XSS vì mã độc chạy cùng origin có thể thao tác phiên hoặc lấy token mà ứng dụng truy cập được. |
| Ứng dụng native/mobile | Authorization Code + PKCE qua trình duyệt hệ thống hoặc user-agent bên ngoài ứng dụng. | Không dùng WebView nhúng để thu thập mật khẩu. Dùng redirect URI được ràng buộc với ứng dụng, ưu tiên Universal Links/App Links khi phù hợp, và lưu thông tin nhạy cảm bằng kho lưu trữ an toàn của hệ điều hành. |
| Dịch vụ gọi dịch vụ | OAuth Client Credentials thường phù hợp khi không có người dùng cuối tham gia. | Đây là ủy quyền giữa các workload; thông thường không có đăng nhập người dùng và không cần ID token OIDC. Nếu cần danh tính người dùng, phải thiết kế luồng truyền ngữ cảnh người dùng riêng và kiểm soát audience/quyền rõ ràng. |

Trong web và mobile, client thường tạo phiên cục bộ sau khi xác minh ID token. Phiên này có vòng đời, cookie hoặc cơ chế lưu trữ riêng. Việc OP còn phiên đăng nhập không có nghĩa mọi RP đều còn phiên; đăng xuất khỏi một ứng dụng cũng không mặc nhiên đăng xuất người dùng khỏi tất cả ứng dụng khác.

## Consent, refresh, thu hồi và phiên đăng nhập

Consent là quyết định cho phép client nhận một số thông tin hoặc quyền. Ứng dụng nên yêu cầu đúng scope cần thiết, giải thích mục đích dễ hiểu và xử lý trường hợp người dùng từ chối hoặc provider chỉ cấp một phần quyền. Không nên coi việc đã đăng nhập là đồng nghĩa người dùng đã đồng ý mọi quyền API.

Refresh token cho phép client xin access token mới mà không cần yêu cầu người dùng thực hiện lại toàn bộ luồng tương tác. Refresh token có giá trị cao vì thường sống lâu hơn access token. Với public client, provider nên áp dụng refresh token rotation hoặc cơ chế ràng buộc người gửi tương đương, phát hiện việc tái sử dụng token cũ và thu hồi chuỗi token liên quan khi phát hiện bất thường. Client phải lưu refresh token an toàn, giới hạn quyền và xử lý lỗi refresh bằng cách yêu cầu đăng nhập lại khi cần.

Thu hồi token (token revocation) có thể được cung cấp qua revocation endpoint theo cơ chế OAuth. Thu hồi refresh token thường ngăn việc cấp access token mới; tác động tức thời lên access token đã phát hành còn phụ thuộc cách resource server kiểm tra token, thời hạn token và cơ chế thu hồi của hệ thống. Với JWT được kiểm tra hoàn toàn offline, API có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có cơ chế kiểm tra trạng thái bổ sung.

Đăng xuất cần xử lý ít nhất phiên cục bộ của RP: hủy session phía máy chủ, xóa cookie hoặc credential cục bộ và thu hồi token khi chính sách yêu cầu. Nếu muốn kết thúc cả phiên tại OP, RP có thể dùng cơ chế logout được provider hỗ trợ, chẳng hạn RP-Initiated Logout. Khả năng đăng xuất đồng thời khỏi nhiều ứng dụng phụ thuộc cấu hình và hỗ trợ của OP; không nên giả định rằng xóa cookie tại một RP sẽ kết thúc phiên SSO ở nơi khác.

## Các lỗi bảo mật thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Phòng vệ |
|---|---|---|
| Dùng access token như bằng chứng đăng nhập hoặc dùng ID token để gọi API | Nhầm mục đích token, chấp nhận sai audience hoặc quyền | Dùng ID token tại RP để xác minh đăng nhập; dùng access token tại đúng resource server. Kiểm tra audience và scope theo từng nơi tiêu thụ. |
| Không kiểm tra `state` hoặc `nonce` | Phản hồi có thể bị gắn vào phiên khác, bị giả mạo hoặc phát lại | Tạo giá trị ngẫu nhiên khó đoán cho từng yêu cầu, lưu gắn với phiên và kiểm tra chính xác khi callback. |
| Không dùng PKCE hoặc dùng verifier yếu | Kẻ chặn authorization code có thể đổi code lấy token | Dùng PKCE với `S256`, tạo verifier ngẫu nhiên đủ mạnh và giữ verifier bí mật đến lúc đổi code. |
| Redirect URI quá rộng hoặc cho phép open redirect | Code hoặc kết quả xác thực có thể bị chuyển đến nơi do kẻ tấn công kiểm soát | Đăng ký và so khớp redirect URI chính xác; không xây callback từ dữ liệu không tin cậy; loại bỏ open redirect. |
| Chấp nhận token mà không xác minh issuer, audience, chữ ký hoặc thời hạn | Token từ hệ thống khác hoặc token giả/hết hạn có thể được chấp nhận | Dùng cấu hình issuer tin cậy, JWKS tương ứng và thư viện chuẩn; kiểm tra đầy đủ claim theo OIDC. |
| Chỉ giải mã JWT rồi tin payload | Kẻ tấn công có thể sửa payload mà ứng dụng không phát hiện | Luôn xác minh chữ ký và claim; không coi việc decode là validation. |
| Lộ token trong URL, log, analytics hoặc kho lưu trữ dễ truy cập | Token bị đánh cắp và tái sử dụng | Dùng HTTPS, không ghi token vào log, tránh query string, giới hạn quyền truy cập và thời gian lưu, bảo vệ kho lưu trữ. |
| Dùng email làm định danh tài khoản duy nhất | Tài khoản có thể bị liên kết nhầm khi email đổi hoặc được cấp lại | Dùng `(iss, sub)` làm khóa định danh từ OIDC; chỉ cập nhật email theo chính sách xác minh rõ ràng. |
| Nhúng client secret trong SPA hoặc ứng dụng mobile | Secret có thể bị trích xuất từ mã hoặc thiết bị | Xem SPA/mobile là public client; không dựa vào secret nhúng, dùng PKCE và cân nhắc BFF cho SPA. |

Ngoài các lỗi trên, RP cần chống login CSRF, kiểm tra phản hồi đúng transaction đang chờ, bảo vệ callback và cookie phiên, giới hạn thời gian sống của token, và theo dõi sự kiện đăng nhập bất thường. API cần kiểm tra quyền ở mỗi yêu cầu; việc người dùng đã đăng nhập không tự động cho phép họ truy cập mọi tài nguyên.

## Tình huống tổng hợp

Một ứng dụng quản lý công việc muốn cho người dùng đăng nhập bằng tài khoản của một nhà cung cấp danh tính và đọc danh sách dự án qua API.

1. Ứng dụng đăng ký redirect URI HTTPS và dùng Authorization Code + PKCE. Nó yêu cầu `openid profile` để xác thực và các scope API tối thiểu như `projects.read` để đọc dự án.
2. Người dùng xác thực tại OP. Sau consent, OP trả authorization code về callback cùng state. Ứng dụng kiểm tra state và đổi code với PKCE verifier.
3. Ứng dụng xác minh ID token: chữ ký bằng khóa của issuer tin cậy, `iss` chính xác, `aud` chứa client ID, `exp` còn hiệu lực và `nonce` khớp. Ứng dụng dùng `(iss, sub)` để tìm hoặc tạo liên kết tài khoản.
4. Ứng dụng tạo phiên riêng. Khi cần đọc dự án, nó gửi access token đến API. API xác minh token, kiểm tra audience dành cho API và quyền `projects.read` trước khi trả dữ liệu.
5. Khi người dùng đăng xuất, ứng dụng hủy phiên cục bộ và xử lý token theo chính sách. Nếu refresh token bị thu hồi, ứng dụng không tiếp tục dùng nó để xin access token mới và có thể yêu cầu người dùng xác thực lại.

Tình huống này cho thấy OIDC giúp ứng dụng nhận biết người dùng đã được xác thực bởi issuer nào và định danh người dùng ra sao; OAuth cung cấp cơ chế ủy quyền để ứng dụng gọi API. Hai kết quả cần được xác minh và sử dụng đúng vai trò.

## Ghi nhớ

- OAuth 2.0 là framework ủy quyền; access token dành cho resource server để kiểm soát truy cập.
- OpenID Connect bổ sung lớp xác thực và nhận dạng trên OAuth 2.0. Scope `openid` kích hoạt yêu cầu OIDC và ID token mang kết quả xác thực cho RP.
- ID token và access token có audience, mục đích và nơi tiêu thụ khác nhau. Không dùng thay thế cho nhau.
- Authorization Code + PKCE là luồng nền tảng phù hợp cho web, SPA và ứng dụng native hiện đại. `state`, `nonce` và PKCE bảo vệ các mối đe dọa khác nhau.
- RP phải xác minh chữ ký và claim của ID token trước khi tạo phiên; API phải tự xác minh access token và quyền ở mỗi yêu cầu.
- Consent, phiên ứng dụng, phiên tại OP, refresh token và thu hồi token có vòng đời liên quan nhưng không đồng nhất.
