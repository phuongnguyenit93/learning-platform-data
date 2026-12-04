# UserInfo endpoint và access token phù hợp

## Mục tiêu bài học

Sau bài học, người học có thể giải thích UserInfo endpoint trong OpenID Connect (OIDC), tìm endpoint từ cấu hình provider đáng tin cậy, gọi endpoint bằng access token phù hợp, hiểu scope ảnh hưởng đến các claim được trả về, kiểm tra claim `sub` khớp với ID token và xử lý lỗi mà không làm lộ token hoặc dữ liệu cá nhân.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## UserInfo endpoint là gì?

UserInfo endpoint là một protected resource do OpenID Provider (OP) cung cấp theo OIDC. Client gọi endpoint này bằng **access token** hợp lệ để lấy các claim về người dùng đã xác thực. Những claim có thể gồm tên, email, ảnh đại diện, ngôn ngữ hoặc các thuộc tính hồ sơ khác mà provider được phép chia sẻ.

UserInfo endpoint tách việc lấy thông tin hồ sơ khỏi ID token. ID token là bằng chứng xác thực dành cho OIDC client; UserInfo là một endpoint riêng, được bảo vệ bằng access token. Client chỉ nên gọi UserInfo khi cần thêm claim cho chức năng cụ thể, thay vì mặc định phải gọi sau mọi lần đăng nhập.

| Thành phần | Vai trò | Cách sử dụng |
|---|---|---|
| Authorization endpoint | Tiếp nhận authorization request và tương tác đăng nhập/consent. | User agent được chuyển hướng đến đây. |
| Token endpoint | Đổi authorization code hoặc grant phù hợp lấy token. | Client gửi yêu cầu qua HTTPS để nhận access token và có thể nhận ID token/refresh token. |
| UserInfo endpoint | Trả claim về người dùng theo quyền được cấp. | Client gửi access token trong header `Authorization`. |
| Resource API nghiệp vụ | Cung cấp tài nguyên của ứng dụng như hóa đơn, lịch hoặc hồ sơ khách hàng. | Client gửi access token được cấp cho API và API kiểm tra quyền nghiệp vụ. |

UserInfo endpoint không phải token endpoint và cũng không phải API nghiệp vụ của ứng dụng. Nó trả dữ liệu về chủ thể OIDC theo phạm vi được cấp, không tự cấp quyền đọc hoặc sửa tài nguyên nghiệp vụ.

## Tìm UserInfo endpoint từ metadata đáng tin cậy

Client cần lấy địa chỉ UserInfo endpoint từ cấu hình OIDC của issuer đã được tin cậy, thường thông qua OpenID Provider Configuration (Discovery). Metadata có trường `userinfo_endpoint` chứa URL của endpoint.

Ví dụ một phần metadata Discovery:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/jwks"
}
```

Các URL trên chỉ là dữ liệu minh họa. Client cần:

1. Bắt đầu từ issuer được cấu hình hoặc đăng ký rõ ràng, không lấy issuer tùy ý từ input không tin cậy.
2. Lấy metadata từ endpoint Discovery tương ứng và kiểm tra trường `issuer` khớp chính xác issuer mong đợi.
3. Đọc `userinfo_endpoint` từ metadata đã xác minh và yêu cầu HTTPS trong môi trường triển khai.
4. Lưu endpoint cùng cấu hình của đúng issuer/client để tránh dùng nhầm endpoint giữa các provider.
5. Cập nhật metadata và khóa theo quy trình có kiểm soát; không để dữ liệu từ issuer khác ghi đè cấu hình hiện tại.

Không tự ghép URL UserInfo bằng cách đoán đường dẫn như `/userinfo` nếu metadata đã cung cấp endpoint. Cũng không nhận URL UserInfo từ tham số do người dùng kiểm soát, vì điều đó có thể dẫn đến SSRF hoặc gửi access token đến máy chủ của kẻ tấn công.

## Access token nào phù hợp để gọi UserInfo?

Client phải gửi **access token được cấp cho giao dịch OIDC** và được OP chấp nhận tại UserInfo endpoint. Trong yêu cầu OIDC, authorization request cần có scope `openid`; các scope bổ sung như `profile` và `email` xác định nhóm claim hồ sơ mà client muốn truy cập.

Access token có thể là JWT hoặc opaque token. Client không được giả định có thể giải mã hoặc tự xác minh mọi access token. OP chịu trách nhiệm kiểm tra token tại UserInfo endpoint theo cơ chế của họ, chẳng hạn tra cứu trạng thái token, kiểm tra chữ ký hoặc các ràng buộc của token.

Các điểm cần phân biệt:

- **Access token:** dùng để gọi UserInfo endpoint hoặc resource server phù hợp với token và quyền được cấp.
- **ID token:** dùng cho client xác minh kết quả xác thực OIDC; không gửi ID token thay access token đến UserInfo.
- **Refresh token:** dùng tại token endpoint để xin access token mới; không gửi đến UserInfo.
- **Authorization code:** mã tạm thời để đổi token; không dùng gọi UserInfo hoặc API.

Nếu provider ràng buộc access token với resource hoặc audience cụ thể, client phải dùng đúng token được cấp cho UserInfo resource theo cấu hình của provider. Không chuyển tiếp token của API nghiệp vụ sang UserInfo hoặc ngược lại khi hai tài nguyên có ràng buộc riêng.

## Scope quyết định claim có thể được trả về

Scope là các quyền hoặc nhóm claim mà client yêu cầu. Với OIDC, `openid` là scope bắt buộc để yêu cầu xác thực OIDC; các scope hồ sơ phổ biến gồm:

| Scope | Nhóm claim có thể được trả về | Ví dụ |
|---|---|---|
| `openid` | Claim nhận diện chủ thể và thông tin xác thực theo OIDC. | `sub` và các claim liên quan đến danh tính. |
| `profile` | Claim hồ sơ chuẩn. | `name`, `given_name`, `family_name`, `picture`, `locale`, `preferred_username`. |
| `email` | Claim email. | `email`, `email_verified`. |
| `address` | Claim địa chỉ theo cấu trúc OIDC. | `address`. |
| `phone` | Claim số điện thoại. | `phone_number`, `phone_number_verified`. |

Việc yêu cầu scope không bảo đảm provider sẽ trả mọi claim trong nhóm đó. Dữ liệu có thể không tồn tại, người dùng có thể không đồng ý chia sẻ hoặc provider có chính sách giới hạn. Client cần xử lý claim vắng mặt một cách có chủ đích và chỉ yêu cầu scope cần thiết.

Ví dụ authorization request:

```text
response_type=code
client_id=calendar-client
scope=openid profile email
```

Yêu cầu này cho biết client muốn thực hiện OIDC và cần claim hồ sơ/email. Nó không tự cấp quyền truy cập lịch. Nếu client còn cần gọi API lịch, cần scope API phù hợp theo hợp đồng với authorization server và resource server.

## Luồng gọi UserInfo endpoint

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    C->>OP: Authorization request với openid và scope cần thiết
    OP-->>C: Authorization response
    C->>OP: Đổi code tại token endpoint
    OP-->>C: Access token và ID token
    C->>C: Xác minh ID token
    C->>UI: GET UserInfo với Bearer access token
    UI->>OP: Kiểm tra access token và quyền
    UI-->>C: UserInfo claims, gồm sub
    C->>C: So khớp UserInfo sub với ID token sub
    C-->>C: Sử dụng claim đã xác minh theo mục đích
```

Quy trình điển hình:

1. Client thực hiện Authorization Code Flow (với PKCE theo loại client) và yêu cầu scope OIDC phù hợp.
2. Client nhận token tại token endpoint. Nếu dùng OIDC, client xác minh ID token trước khi tin các claim xác thực.
3. Khi cần thêm thông tin hồ sơ, client lấy `userinfo_endpoint` từ metadata của issuer đã tin cậy.
4. Client gửi access token trong header `Authorization` đến endpoint đó qua HTTPS.
5. OP kiểm tra access token và xác định các claim mà client được phép nhận.
6. UserInfo endpoint trả phản hồi chứa các claim, trong đó `sub` là claim bắt buộc.
7. Client xác nhận `sub` trong UserInfo khớp chính xác với `sub` trong ID token đã xác minh.
8. Client chỉ sử dụng các claim phù hợp với mục đích đã công bố và lưu giữ dữ liệu theo chính sách quyền riêng tư.

Client không cần gọi UserInfo nếu ID token đã chứa đủ claim cần thiết và không có nhu cầu lấy dữ liệu cập nhật. Nếu gọi, việc so khớp `sub` là bước bắt buộc để bảo đảm phản hồi thuộc cùng chủ thể với phiên xác thực hiện tại.

## Gửi access token trong header Authorization

Với bearer access token, cách phổ biến là gửi token trong header `Authorization`:

```http
GET /userinfo HTTP/1.1
Host: identity.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
```

Ví dụ trên dùng token giả định. OIDC UserInfo endpoint hỗ trợ HTTP GET và POST; cách GET với header Bearer thường dễ quan sát và triển khai. Nếu dùng POST, client vẫn phải tuân thủ phương thức và định dạng mà endpoint hỗ trợ, đồng thời gửi token theo cơ chế bearer được quy định.

Các nguyên tắc:

- Chỉ gửi token qua HTTPS.
- Không đưa access token vào query string, URL, fragment hoặc nội dung log.
- Không gửi token trong cookie hoặc header tùy biến nếu provider yêu cầu cơ chế Bearer chuẩn.
- Không gửi ID token hoặc refresh token đến UserInfo.
- Không gửi token đến endpoint do input không tin cậy cung cấp.
- Không tự động thử lại vô hạn khi token bị từ chối.

Bearer token là thông tin xác thực của người sở hữu token. Nếu token bị lộ, người khác có thể sử dụng nó trong phạm vi và thời hạn được cấp. Vì vậy, cần bảo vệ token ở cả client, proxy, hệ thống quan sát và log.

## Ví dụ UserInfo response

Một phản hồi JSON có thể trông như sau:

```json
{
  "sub": "user-82a1",
  "name": "Trần Minh Anh",
  "given_name": "Minh Anh",
  "email": "minhanh@example.net",
  "email_verified": true,
  "picture": "https://identity.example.com/photos/user-82a1"
}
```

Đây là dữ liệu minh họa, không phải cấu trúc cố định cho mọi provider. Claim `sub` bắt buộc phải có trong phản hồi UserInfo. Các claim khác chỉ xuất hiện khi provider có dữ liệu, scope/claims request cho phép và chính sách chia sẻ đáp ứng yêu cầu.

Client cần phân biệt:

- `sub` xác định chủ thể trong phạm vi issuer.
- `name` và `picture` chủ yếu phục vụ hiển thị.
- `email` là địa chỉ liên hệ; không nên dùng thay định danh ổn định.
- `email_verified` cho biết trạng thái xác minh email do provider báo cáo; cần kiểm tra riêng nếu nghiệp vụ yêu cầu email đã xác minh.

Nếu phản hồi thiếu `email` hoặc `picture`, không nên coi đó là lỗi xác thực nếu chức năng không yêu cầu các claim này. Nếu phản hồi thiếu `sub`, sai định dạng hoặc `sub` không khớp ID token, client phải từ chối dùng phản hồi cho phiên hiện tại.

## Kiểm tra `sub` giữa UserInfo và ID token

OIDC yêu cầu UserInfo response chứa claim `sub`. Client phải xác nhận giá trị này giống hệt `sub` trong ID token đã xác minh. Kiểm tra này liên kết dữ liệu UserInfo với đúng chủ thể của phiên xác thực.

Ví dụ:

```text
ID token đã xác minh:
  iss = https://identity.example.com
  sub = user-82a1

UserInfo response:
  sub = user-82a1

Kết quả: cùng subject, có thể tiếp tục kiểm tra và sử dụng claim.
```

Trường hợp không khớp:

```text
ID token sub = user-82a1
UserInfo sub  = user-993b

Kết quả: từ chối phản hồi UserInfo cho phiên hiện tại.
```

Không tự động liên kết hai tài khoản dựa trên email giống nhau hoặc tên giống nhau khi `sub` không khớp. Sự không khớp có thể chỉ ra token sai issuer, token bị sử dụng nhầm, lỗi cấu hình hoặc một vấn đề bảo mật cần điều tra.

## UserInfo response dạng JSON hoặc JWT

Phản hồi UserInfo thường là JSON. OIDC cũng cho phép OP cấu hình phản hồi được ký và/hoặc mã hóa theo các thuật toán đã thương lượng trong metadata và đăng ký client.

- Nếu phản hồi là JSON thông thường qua TLS, client kiểm tra cấu trúc, `sub` và ràng buộc với ID token theo OIDC.
- Nếu provider trả UserInfo dạng JWT đã ký, client phải xác minh chữ ký và các điều kiện liên quan bằng khóa của issuer tin cậy trước khi sử dụng claim.
- Nếu phản hồi được mã hóa, client phải xử lý theo thuật toán và khóa đã đăng ký/đàm phán; không tự giải mã theo cấu hình tùy ý.

Client không được giả định UserInfo luôn là JWT hoặc luôn có chữ ký riêng. Hãy dựa vào metadata và cấu hình client/provider. Dù định dạng nào, vẫn phải kiểm tra `sub` khớp với ID token đã xác minh.

## Xử lý lỗi khi gọi UserInfo

UserInfo endpoint có thể từ chối yêu cầu nếu access token không hợp lệ, hết hạn, bị thu hồi, không có scope cần thiết hoặc không được cấp cho endpoint đó.

| Tình huống | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|
| `401 Unauthorized` | Thiếu token, token hết hạn, không hợp lệ hoặc không được chấp nhận. | Kiểm tra phản hồi; nếu token hết hạn và refresh token còn hợp lệ, có thể refresh theo chính sách rồi thử lại một lần có kiểm soát. |
| `403 Forbidden` | Token được nhận diện nhưng không đủ quyền hoặc bị policy từ chối. | Không lặp refresh vô hạn; kiểm tra scope/consent và yêu cầu quyền mới qua authorization flow nếu cần. |
| `invalid_token` | Bearer token không hợp lệ theo cơ chế bảo vệ endpoint. | Không dùng token đó; xử lý refresh hoặc yêu cầu đăng nhập lại tùy trạng thái. |
| `insufficient_scope` | Quyền trong access token không đáp ứng yêu cầu. | Chỉ yêu cầu scope bổ sung nếu có nhu cầu nghiệp vụ và consent phù hợp. |
| Lỗi mạng hoặc `5xx` | Endpoint hoặc kết nối tạm thời gặp sự cố. | Retry có giới hạn, backoff và jitter; không ghi token vào log. |
| Phản hồi thiếu `sub` hoặc `sub` không khớp | Phản hồi không đáp ứng ràng buộc danh tính OIDC. | Từ chối phản hồi, không gắn claim vào phiên và ghi sự kiện bảo mật an toàn. |

Mã HTTP và nội dung lỗi cụ thể có thể phụ thuộc provider. Client nên tuân theo hợp đồng endpoint và không suy đoán nguyên nhân chỉ từ status code. Không tự giảm scope, bỏ kiểm tra `sub` hoặc chấp nhận phản hồi lỗi như dữ liệu hợp lệ.

## UserInfo và consent

Việc gọi UserInfo phải nằm trong phạm vi quyền mà người dùng đã cấp và provider cho phép. Client nên yêu cầu scope tối thiểu:

- Chỉ cần định danh OIDC: yêu cầu `openid`.
- Cần tên hoặc ảnh đại diện: cân nhắc `profile`.
- Cần email: yêu cầu `email` và kiểm tra `email_verified` nếu nghiệp vụ cần email đã xác minh.
- Cần địa chỉ hoặc số điện thoại: chỉ yêu cầu `address` hoặc `phone` khi chức năng thực sự cần.

Không yêu cầu tất cả scope để tiện cho khả năng phát triển về sau. Consent phải giúp người dùng hiểu ứng dụng cần dữ liệu nào và dùng vào mục đích gì. Nếu cần quyền mới, client thực hiện authorization request phù hợp; refresh token không tự mở rộng scope đã cấp.

Ứng dụng cũng cần cho người dùng biết cách ngắt kết nối hoặc thu hồi quyền. Khi người dùng thu hồi consent, client dừng sử dụng token liên quan, xóa dữ liệu/credential theo chính sách và gọi revocation endpoint nếu provider hỗ trợ.

## Bảo vệ dữ liệu nhận từ UserInfo

UserInfo có thể chứa dữ liệu cá nhân. Sau khi nhận phản hồi, ứng dụng cần bảo vệ cả đường truyền, bộ nhớ, nơi lưu trữ và cách dữ liệu được sử dụng.

- Chỉ yêu cầu claim cần cho chức năng hiện tại.
- Chỉ gọi endpoint lấy từ metadata của issuer đã tin cậy.
- Xác minh TLS và không theo redirect tùy tiện khi gửi bearer token.
- Không ghi access token, response đầy đủ hoặc dữ liệu cá nhân không cần thiết vào log/telemetry.
- Giới hạn quyền đọc dữ liệu hồ sơ trong ứng dụng và thời gian lưu giữ.
- Encode dữ liệu theo ngữ cảnh khi hiển thị; không chèn claim trực tiếp vào HTML.
- Không dùng claim profile làm căn cứ cấp quyền nghiệp vụ nếu chưa có nguồn và policy có thẩm quyền.
- Khi cần cập nhật thông tin, xác định rõ thời điểm gọi UserInfo và cách xử lý dữ liệu cũ; không giả định claim trong phiên luôn mới nhất.

Với ứng dụng web có backend, backend thường gọi UserInfo và chỉ gửi các trường cần thiết đến trình duyệt qua phiên ứng dụng. Với SPA hoặc mobile, nếu client gọi trực tiếp, cần bảo vệ access token trong môi trường chạy và hạn chế khả năng mã độc hoặc script bên thứ ba truy cập token.

## Ví dụ: ứng dụng lịch lấy thông tin hồ sơ

Một ứng dụng lịch cần đăng nhập người dùng và hiển thị tên cùng email ở góc màn hình. Client thực hiện Authorization Code Flow với PKCE, yêu cầu `scope=openid profile email`. Sau khi đổi code, client xác minh ID token và lấy `userinfo_endpoint` từ metadata của issuer.

Khi cần hiển thị thông tin hồ sơ, client gửi access token đến UserInfo endpoint qua HTTPS. Provider kiểm tra token và trả `sub`, `name`, `email` cùng `email_verified` nếu dữ liệu và quyền cho phép. Client so khớp `sub` với ID token đã xác minh, sau đó chỉ lưu tên và email cần cho phiên hiện tại.

Ứng dụng không gửi ID token đến UserInfo, không dùng email làm khóa tài khoản và không dùng `profile` để cấp quyền đọc/sửa lịch. Nếu người dùng không cấp `email`, ứng dụng vẫn có thể hoạt động bằng định danh OIDC và hiển thị tên nếu claim đó được cung cấp.

## Những hiểu lầm thường gặp

**“UserInfo endpoint nhận ID token.”** Không đúng. UserInfo được bảo vệ bằng access token. ID token dành cho client xác minh kết quả xác thực.

**“Access token luôn là JWT nên client có thể giải mã để lấy profile.”** Không đúng. Access token có thể opaque; client nên dùng UserInfo endpoint theo OIDC thay vì tự giả định định dạng token.

**“Yêu cầu `profile` bảo đảm nhận đủ mọi claim hồ sơ.”** Không đúng. Provider có thể không có dữ liệu hoặc không chia sẻ một số claim. Client cần xử lý claim thiếu.

**“Chỉ cần UserInfo trả email là có thể dùng email làm định danh.”** Không đúng. Dùng `(iss, sub)` để liên kết chủ thể; email có thể thay đổi hoặc được tái sử dụng.

**“Nếu UserInfo trả dữ liệu thì không cần so khớp subject.”** Không đúng. Client phải kiểm tra `sub` trong UserInfo trùng khớp với `sub` của ID token đã xác minh.

**“Có access token là được gọi mọi API của provider.”** Không đúng. Token có phạm vi và ràng buộc cụ thể; UserInfo và API nghiệp vụ có thể yêu cầu token/resource/scope khác nhau.

## Checklist trước khi gọi UserInfo

- Issuer đã được cấu hình và xác minh từ nguồn tin cậy chưa?
- `userinfo_endpoint` có được lấy từ metadata của đúng issuer không?
- Endpoint có sử dụng HTTPS không?
- Access token có được cấp từ giao dịch OIDC có scope `openid` và được endpoint chấp nhận không?
- Token có được gửi trong header `Authorization: Bearer` không?
- Client có tránh gửi ID token, refresh token hoặc authorization code đến UserInfo không?
- Scope có tối thiểu theo claim cần thiết không?
- Phản hồi có chứa `sub` và `sub` có khớp với ID token đã xác minh không?
- Nếu phản hồi là JWT ký/mã hóa, client có xử lý theo metadata và cấu hình đã đăng ký không?
- Lỗi token, thiếu scope và lỗi mạng có được xử lý riêng, không retry vô hạn không?
- Token và claim cá nhân có bị loại khỏi URL, log và telemetry không?
- Ứng dụng có giới hạn dữ liệu lưu trữ và có cách xử lý consent/revocation không?

## Tự kiểm tra

1. UserInfo endpoint khác token endpoint và resource API nghiệp vụ ở điểm nào?
2. Vì sao client phải dùng access token thay cho ID token khi gọi UserInfo?
3. Client tìm `userinfo_endpoint` từ đâu và cần kiểm tra những gì trước khi gọi?
4. Scope `openid`, `profile` và `email` ảnh hưởng đến yêu cầu claim như thế nào?
5. Vì sao claim `sub` trong UserInfo phải khớp với `sub` trong ID token đã xác minh?
6. Access token opaque khác JWT ở điểm nào và vì sao client không nên giả định định dạng?
7. Nếu UserInfo trả `403` do thiếu scope, client nên xử lý thế nào?
8. Những biện pháp nào giúp bảo vệ access token và dữ liệu cá nhân khi gọi UserInfo?

Khi tích hợp UserInfo, hãy lấy endpoint từ metadata của issuer tin cậy, gửi access token phù hợp qua HTTPS, yêu cầu đúng scope và kiểm tra `sub` khớp với ID token đã xác minh. Chỉ sử dụng các claim cần thiết cho mục đích đã công bố, bảo vệ token và dữ liệu hồ sơ trong toàn bộ vòng đời, đồng thời tôn trọng consent và khả năng thu hồi quyền của người dùng.
