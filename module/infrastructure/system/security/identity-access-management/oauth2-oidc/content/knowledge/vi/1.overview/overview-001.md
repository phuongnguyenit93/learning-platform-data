# OAuth 2.0 là gì và bài toán ủy quyền truy cập

OAuth 2.0 là một framework ủy quyền cho phép ứng dụng truy cập có giới hạn vào tài nguyên được bảo vệ thông qua token. Nhờ đó, người dùng có thể cấp cho một ứng dụng quyền đọc lịch, xem hồ sơ hoặc tải tệp mà không phải chia sẻ mật khẩu tài khoản của mình với ứng dụng đó. Quyền được cấp có thể giới hạn theo phạm vi, thời hạn và tài nguyên; người dùng hoặc hệ thống cũng có thể thu hồi quyền khi không còn cần thiết.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, đồng thời áp dụng các cơ chế này cho ứng dụng web, mobile và dịch vụ. Các khái niệm trong bài được trình bày ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc một ngôn ngữ lập trình hay framework cụ thể.

## 1. Bài toán ủy quyền mà OAuth 2.0 giải quyết

Giả sử người dùng có dữ liệu lịch trên một dịch vụ. Họ muốn dùng một ứng dụng lập kế hoạch để đọc các sự kiện sắp tới và đề xuất thời gian họp. Ứng dụng lập kế hoạch cần quyền truy cập lịch, nhưng không nên yêu cầu người dùng cung cấp mật khẩu của tài khoản lịch.

Nếu người dùng đưa mật khẩu cho ứng dụng, ứng dụng có thể có quyền rộng hơn nhu cầu thực tế: đọc dữ liệu khác, thay đổi cài đặt hoặc truy cập lại sau này. Người dùng khó giới hạn quyền, khó biết ứng dụng đã làm gì và thường phải đổi mật khẩu để chặn ứng dụng. Cách làm này cũng khiến ứng dụng bên thứ ba phải tiếp nhận và bảo vệ thông tin đăng nhập có giá trị cao.

OAuth 2.0 giải quyết bài toán bằng cách tách việc đăng nhập tài khoản khỏi việc cấp quyền truy cập tài nguyên:

- Người dùng đăng nhập tại hệ thống có trách nhiệm quản lý tài khoản và quyền truy cập.
- Người dùng xem và chấp thuận những quyền mà ứng dụng yêu cầu, nếu cần consent.
- Ứng dụng nhận một access token đại diện cho quyền đã được cấp.
- Ứng dụng gửi token đến API đang bảo vệ tài nguyên. API kiểm tra token và chỉ trả về dữ liệu hoặc thực hiện thao tác nằm trong quyền cho phép.

Ví dụ, người dùng có thể cấp `calendar.events.read` để ứng dụng xem sự kiện, nhưng không cấp `calendar.events.write` để ứng dụng sửa hoặc xóa sự kiện. Tên scope trong ví dụ chỉ minh họa; mỗi nhà cung cấp định nghĩa các scope và ý nghĩa cụ thể của chúng.

OAuth 2.0 vì vậy hỗ trợ **ủy quyền có giới hạn và có thể thu hồi**. Framework xác định cách client nhận quyền và sử dụng token, nhưng không quyết định thay API rằng một người dùng có được phép đọc mọi bản ghi hay không. API vẫn phải kiểm tra quyền trên từng tài nguyên theo chính sách của hệ thống.

## 2. OAuth 2.0 là framework ủy quyền

OAuth 2.0 được đặc tả trong RFC 6749 với mục tiêu cho phép một ứng dụng khách (client) có được quyền truy cập giới hạn vào một dịch vụ HTTP được bảo vệ. Quyền có thể được cấp thay mặt chủ sở hữu tài nguyên hoặc theo quyền của chính ứng dụng, tùy loại luồng cấp quyền.

OAuth 2.0 là một framework, không phải một sản phẩm đăng nhập hoàn chỉnh. Nó mô tả các vai trò, thông điệp, endpoint và cách trao đổi thông tin cấp quyền. Nhà cung cấp vẫn cần triển khai giao diện đăng nhập, chính sách consent, cách quản lý tài khoản, định dạng token, thời hạn token và quy tắc kiểm tra quyền phù hợp với hệ thống của mình.

Một điểm quan trọng là **OAuth 2.0 không tự định nghĩa giao thức xác thực danh tính người dùng**. Việc người dùng đã đăng nhập vào hệ thống cấp quyền không có nghĩa access token là bằng chứng chuẩn hóa để một ứng dụng khác kết luận người đó là ai. Khi ứng dụng cần xác thực người dùng, OpenID Connect (OIDC) bổ sung một lớp nhận dạng trên nền OAuth 2.0 và cung cấp ID token cho mục đích đó. Sự khác biệt này sẽ được dùng xuyên suốt module.

## 3. Các vai trò trong một hệ thống OAuth 2.0

Một triển khai OAuth 2.0 thường có bốn vai trò chính:

| Vai trò | Trách nhiệm | Ví dụ trong bài toán lịch |
|---|---|---|
| **Resource Owner** (chủ sở hữu tài nguyên) | Có quyền cấp quyền truy cập vào tài nguyên được bảo vệ. Trong trường hợp phổ biến, đây là người dùng cuối. | Người sở hữu tài khoản và dữ liệu lịch. |
| **Client** (ứng dụng khách) | Yêu cầu quyền truy cập và sử dụng token để gọi API. | Ứng dụng lập kế hoạch. |
| **Authorization Server** (máy chủ ủy quyền) | Xử lý yêu cầu cấp quyền, áp dụng chính sách đăng nhập và consent, sau đó phát hành token. | Dịch vụ quản lý tài khoản và cấp token. |
| **Resource Server** (máy chủ tài nguyên) | Lưu trữ hoặc cung cấp API cho tài nguyên được bảo vệ; kiểm tra access token trước khi xử lý yêu cầu. | API lịch trả về các sự kiện. |

Authorization Server và Resource Server là hai vai trò logic. Chúng có thể do hai hệ thống riêng triển khai hoặc cùng thuộc một nhà cung cấp. Dù được triển khai thế nào, cần phân biệt nơi phát hành token với nơi nhận token và quyết định có cho phép truy cập tài nguyên hay không.

Trình duyệt hoặc ứng dụng hệ thống thường đóng vai trò **user-agent**: nó đưa người dùng đến trang cấp quyền và chuyển hướng trở lại ứng dụng sau khi quá trình cấp quyền hoàn tất. User-agent hỗ trợ luồng tương tác nhưng không thay thế các vai trò OAuth nêu trên.

### Client công khai và client bí mật

OAuth phân biệt client dựa trên khả năng giữ bí mật thông tin xác thực của chính client:

- **Confidential client** có môi trường phía máy chủ đủ khả năng bảo vệ thông tin xác thực, chẳng hạn một ứng dụng web có backend do tổ chức vận hành. Client có thể xác thực với Authorization Server tại token endpoint bằng thông tin xác thực được bảo vệ.
- **Public client** không thể bảo vệ một bí mật cố định trước người sử dụng hoặc bên có thể kiểm tra ứng dụng, chẳng hạn ứng dụng chạy trong trình duyệt hoặc ứng dụng native cài trên thiết bị người dùng. Không được xem một `client_secret` nhúng trong mã ứng dụng là bí mật an toàn.

`client_id` là mã định danh của client và thường không phải bí mật. `client_secret`, nếu được dùng, là thông tin xác thực của confidential client; nó không phải mật khẩu của người dùng và không chứng minh danh tính người dùng cuối. PKCE giúp bảo vệ luồng authorization code cho cả public client và confidential client.

## 4. Những thành phần thường gặp

| Thành phần | Ý nghĩa |
|---|---|
| **Authorization endpoint** | Endpoint nhận yêu cầu cấp quyền, thường được mở qua trình duyệt để người dùng đăng nhập và chấp thuận quyền. |
| **Token endpoint** | Endpoint nhận authorization code hoặc refresh token để phát hành token. |
| **Redirect URI** | Địa chỉ đã đăng ký mà Authorization Server chuyển trình duyệt trở lại sau khi xử lý yêu cầu. |
| **Authorization code** | Mã dùng ngắn hạn, thường chỉ dùng một lần, để client đổi lấy token tại token endpoint. Đây chưa phải access token. |
| **Access token** | Thông tin xác thực đại diện cho quyền truy cập được cấp; client gửi token này đến Resource Server. |
| **Refresh token** | Thông tin xác thực được dùng tại token endpoint để xin access token mới khi được phép. Nó không dùng để gọi API tài nguyên. |
| **Scope** | Tập quyền mà client yêu cầu hoặc được cấp, thường biểu diễn dưới dạng các chuỗi cách nhau bằng dấu cách trong yêu cầu OAuth. |
| **Consent** | Quyết định chấp thuận hoặc từ chối việc cấp các quyền được yêu cầu. Chính sách có thể yêu cầu consent của người dùng hoặc cho phép bỏ qua trong một số trường hợp. |
| **State** | Giá trị ngẫu nhiên do client tạo để liên kết yêu cầu bắt đầu với phản hồi quay về, đồng thời hỗ trợ phòng vệ CSRF trong luồng chuyển hướng. |
| **PKCE** | Cơ chế ràng buộc authorization code với client đã khởi tạo yêu cầu, bằng cặp `code_verifier` và `code_challenge`. |

Access token có thể là chuỗi opaque mà Resource Server cần tra cứu hoặc là token có cấu trúc, chẳng hạn JWT. OAuth 2.0 không bắt buộc mọi access token phải là JWT. Client nên coi token là dữ liệu không thể tự diễn giải trừ khi hợp đồng của nhà cung cấp quy định rõ; Resource Server mới là bên có trách nhiệm xác minh token theo cách triển khai.

## 5. Luồng Authorization Code và vai trò của PKCE

Với ứng dụng có người dùng tương tác, **Authorization Code** là luồng phổ biến. Ứng dụng đưa người dùng đến Authorization Server, nhận authorization code qua redirect URI, rồi đổi code tại token endpoint để lấy token. Việc trao đổi code ở token endpoint giúp access token không phải đi qua URL chuyển hướng của trình duyệt.

PKCE (Proof Key for Code Exchange, RFC 7636) bổ sung một bằng chứng chỉ client khởi tạo yêu cầu mới có thể đổi authorization code. Cơ chế này đặc biệt quan trọng với public client, nơi không thể dựa vào client secret được nhúng trong ứng dụng để bảo vệ việc đổi code.

Một lượt Authorization Code có PKCE diễn ra ở mức khái niệm như sau:

1. Client tạo một `code_verifier` ngẫu nhiên, đủ độ khó đoán. Từ giá trị này, client tính `code_challenge`, thông thường bằng phép biến đổi SHA-256 rồi mã hóa Base64 URL-safe không padding. Client cũng tạo một giá trị `state` ngẫu nhiên để liên kết phản hồi với yêu cầu ban đầu.
2. Client chuyển trình duyệt đến authorization endpoint với các tham số như `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge` và `code_challenge_method=S256`.
3. Authorization Server xử lý yêu cầu, xác minh người dùng bằng cơ chế đăng nhập của mình và áp dụng chính sách cấp quyền. Nếu cần, người dùng được hiển thị màn hình consent để chấp thuận hoặc từ chối các scope.
4. Nếu yêu cầu được chấp thuận, Authorization Server chuyển hướng trình duyệt về redirect URI đã đăng ký, kèm authorization code và giá trị `state` ban đầu. Client kiểm tra `state` nhận được có khớp với yêu cầu đang chờ hay không.
5. Client gửi authorization code, `code_verifier` và thông tin cần thiết đến token endpoint. Confidential client còn xác thực bằng cơ chế dành cho client tại endpoint này.
6. Authorization Server kiểm tra code còn hiệu lực, chưa được sử dụng, thuộc về client và redirect URI tương ứng, đồng thời kiểm tra `code_verifier` có khớp với `code_challenge` đã nhận trước đó hay không. Nếu hợp lệ, server phát hành access token và có thể phát hành refresh token.
7. Client gửi access token đến Resource Server khi gọi API. Resource Server xác minh token, kiểm tra scope và các chính sách quyền liên quan trước khi trả dữ liệu hoặc thực hiện thao tác.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server

    U->>C: Chọn kết nối tài khoản
    C->>C: Tạo state và PKCE verifier/challenge
    C->>B: Mở authorization endpoint
    B->>AS: Yêu cầu cấp quyền kèm scope, state, challenge
    AS->>U: Đăng nhập và consent nếu cần
    AS-->>B: Redirect URI kèm authorization code và state
    B-->>C: Chuyển phản hồi về client
    C->>C: Kiểm tra state
    C->>AS: Đổi code kèm code_verifier tại token endpoint
    AS-->>C: Access token và refresh token nếu được cấp
    C->>RS: Gọi API với Bearer access token
    RS->>RS: Xác minh token và quyền trên tài nguyên
    RS-->>C: Trả kết quả được phép truy cập
```

Authorization code có thời hạn ngắn và phải được sử dụng một lần. PKCE làm cho việc đánh cắp riêng authorization code không đủ để đổi lấy token nếu kẻ tấn công không có `code_verifier`. PKCE không thay thế các biện pháp bảo vệ khác: client vẫn cần kiểm tra `state`, dùng HTTPS, đăng ký redirect URI chặt chẽ và bảo vệ token sau khi nhận được.

## 6. Scope và nguyên tắc cấp quyền tối thiểu

Scope mô tả loại quyền client muốn có. Ví dụ, một API có thể định nghĩa các scope:

| Scope minh họa | Khả năng được yêu cầu |
|---|---|
| `profile.read` | Đọc một số thông tin hồ sơ. |
| `calendar.events.read` | Đọc sự kiện lịch. |
| `calendar.events.write` | Tạo hoặc cập nhật sự kiện lịch. |
| `files.read` | Đọc tệp trong phạm vi được chính sách cho phép. |

Scope không phải danh sách quyền phổ quát do OAuth áp đặt. Authorization Server và Resource Server phải thống nhất ý nghĩa của từng scope. Một scope rộng như `files.*` có thể bao gồm nhiều thao tác hơn scope đọc cụ thể; vì vậy client nên yêu cầu đúng quyền cần thiết cho tính năng đang thực hiện.

Nguyên tắc **least privilege** (đặc quyền tối thiểu) yêu cầu chỉ cấp quyền nhỏ nhất đủ để hoàn thành công việc. Nếu ứng dụng chỉ cần xem lịch, không nên yêu cầu quyền sửa lịch. Nếu tính năng chỉ cần truy cập một tập tài nguyên, hệ thống nên giới hạn phạm vi tài nguyên tương ứng khi có thể.

Scope cũng không thay thế kiểm tra quyền ở tầng nghiệp vụ. Một token có `files.read` không nhất thiết cho phép đọc mọi tệp. Resource Server vẫn phải kiểm tra chủ sở hữu, tenant, quan hệ chia sẻ, trạng thái tài nguyên và các quy tắc truy cập khác. Có thể hiểu scope là một lớp giới hạn quyền ở cấp API, còn chính sách nghiệp vụ quyết định quyền cụ thể trên từng đối tượng.

## 7. Access token, refresh token và vòng đời quyền truy cập

### Access token

Access token là thông tin xác thực client gửi đến Resource Server, thường qua HTTP header:

```http
GET /api/calendar/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Với token dạng Bearer, bên nào nắm giữ token đều có thể thử sử dụng token trong giới hạn quyền và thời hạn của nó. Vì vậy, token cần được truyền qua TLS, không đặt trong query string của URL, không ghi vào log, không đưa vào mã nguồn hoặc kho lưu trữ công khai. Ứng dụng phải chọn nơi lưu trữ phù hợp với mô hình đe dọa của web, mobile hoặc backend.

Resource Server cần xác minh token trước khi xử lý yêu cầu. Với JWT, việc xác minh thường bao gồm kiểm tra chữ ký bằng khóa tin cậy, issuer, audience, thời hạn và các claim liên quan. Với token opaque, Resource Server có thể dùng cơ chế introspection hoặc cơ chế tra cứu được nhà cung cấp hỗ trợ. Chỉ giải mã payload JWT không chứng minh token hợp lệ; nội dung phải được xác minh bằng thuật toán và khóa tin cậy.

### Refresh token

Refresh token cho phép client yêu cầu access token mới mà không buộc người dùng thực hiện lại toàn bộ quy trình cấp quyền mỗi lần access token hết hạn. Client chỉ gửi refresh token đến token endpoint. Refresh token thường có giá trị cao và thời hạn dài hơn access token, do đó cần được bảo vệ nghiêm ngặt hơn.

Authorization Server có thể áp dụng refresh token rotation: mỗi lần refresh thành công, server cấp refresh token mới và vô hiệu hóa token cũ. Nếu token cũ bị sử dụng lại, server có thể phát hiện dấu hiệu token đã bị sao chép và thu hồi chuỗi token liên quan theo chính sách. Một số hệ thống còn ràng buộc token với client hoặc khóa của thiết bị để giảm khả năng token bị dùng ở nơi khác.

### Consent, hết hạn và thu hồi

Consent là quyết định về việc ứng dụng được yêu cầu những quyền nào. Consent nên diễn đạt rõ ứng dụng muốn làm gì và người dùng đang cấp quyền nào. Consent không thay thế kiểm tra quyền của Resource Server, cũng không có nghĩa ứng dụng được quyền giữ token vô thời hạn.

Quyền truy cập có thể kết thúc khi access token hết hạn, refresh token bị thu hồi, người dùng gỡ quyền đã cấp, client bị vô hiệu hóa hoặc chính sách bảo mật thay đổi. OAuth có cơ chế token revocation được đặc tả trong RFC 7009; cách và tốc độ một Resource Server nhận biết việc thu hồi phụ thuộc vào loại token và kiến trúc triển khai. Thời hạn access token ngắn giúp giới hạn khoảng thời gian token bị lộ có thể bị lạm dụng, trong khi cơ chế thu hồi và kiểm tra trạng thái hỗ trợ xử lý sớm hơn khi cần.

## 8. OAuth 2.0 khác OpenID Connect như thế nào?

OAuth 2.0 trả lời câu hỏi: **Ứng dụng được phép truy cập tài nguyên nào và với phạm vi quyền gì?** OpenID Connect trả lời câu hỏi: **Người dùng đã xác thực là ai trong ngữ cảnh của nhà cung cấp danh tính?**

OIDC xây dựng trên OAuth 2.0 và bổ sung quy tắc xác thực, các scope và ID token. Khi yêu cầu OIDC, client sử dụng scope `openid`; Authorization Server có thể phát hành ID token cùng với access token theo luồng tương ứng.

| Khía cạnh | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Mục tiêu chính | Ủy quyền truy cập tài nguyên. | Xác thực người dùng và truyền thông tin về kết quả xác thực. |
| Token thường được nhắc đến | Access token; có thể có refresh token. | ID token, thường đi cùng access token. |
| Bên nhận token | Resource Server nhận access token để bảo vệ API. | OIDC client (Relying Party) nhận và xác minh ID token. |
| Câu hỏi được giải quyết | Client được phép làm gì? | Người dùng đã đăng nhập là ai? |

ID token thường là JWT chứa các claim như `iss` (issuer), `sub` (định danh chủ thể trong phạm vi issuer), `aud` (đối tượng nhận), `iat` (thời điểm phát hành) và `exp` (thời điểm hết hạn). Tùy yêu cầu, ID token còn có thể chứa `nonce` để client liên kết token với yêu cầu xác thực ban đầu. OIDC client phải xác minh chữ ký, issuer, audience, thời hạn và nonce theo đặc tả.

Không dùng ID token thay access token để gọi API. ID token được phát hành cho OIDC client nhằm cung cấp thông tin xác thực; access token được phát hành để Resource Server chấp nhận yêu cầu truy cập. Ngược lại, cũng không nên lấy một access token OAuth bất kỳ rồi suy luận danh tính người dùng từ nội dung của nó. Nếu ứng dụng cần cả đăng nhập và gọi API, cần triển khai OIDC cho xác thực và dùng access token đúng audience cho API.

## 9. Các luồng cấp quyền thường gặp

OAuth 2.0 có nhiều loại grant để phù hợp với bối cảnh sử dụng. Việc chọn luồng phải dựa trên loại client, có hay không có người dùng tương tác và khả năng bảo vệ thông tin xác thực.

| Luồng | Trường hợp phù hợp | Điểm cần nhớ |
|---|---|---|
| **Authorization Code + PKCE** | Ứng dụng web, mobile và các client có người dùng tương tác. | Là lựa chọn mặc định cho phần lớn ứng dụng người dùng; PKCE bảo vệ quá trình đổi authorization code. |
| **Client Credentials** | Dịch vụ gọi API bằng quyền của chính client, không đại diện cho người dùng cuối. | Client phải có khả năng bảo vệ thông tin xác thực; quyền cần giới hạn theo danh tính dịch vụ và chính sách API. |
| **Device Authorization** | Thiết bị có giao diện nhập liệu hạn chế, chẳng hạn thiết bị cần hiển thị mã để người dùng hoàn tất cấp quyền trên một thiết bị khác. | Thiết bị không thu thập mật khẩu người dùng; phải tuân thủ giới hạn thời gian và tần suất polling. |
| **Refresh Token** | Client đã được cấp refresh token cần xin access token mới. | Đây là cách làm mới quyền truy cập tại token endpoint, không phải cách đăng nhập người dùng mới. |

Các cách làm cũ như **Implicit Grant** và **Resource Owner Password Credentials Grant** không phù hợp với thực hành bảo mật hiện nay. RFC 9700 (OAuth 2.0 Security Best Current Practice) khuyến nghị tránh Implicit Grant và nêu rõ không sử dụng Resource Owner Password Credentials Grant. Ứng dụng mới nên ưu tiên Authorization Code với PKCE khi có người dùng tương tác.

## 10. Nguyên tắc bảo vệ khi triển khai OAuth 2.0

OAuth 2.0 giúp chuẩn hóa việc cấp quyền, nhưng triển khai sai vẫn có thể làm lộ token hoặc cho phép cấp quyền nhầm. Những nguyên tắc nền tảng gồm:

1. **Dùng HTTPS cho các endpoint và redirect phù hợp.** Không truyền authorization code, access token hoặc refresh token qua kết nối không được bảo vệ.
2. **Ưu tiên Authorization Code + PKCE với `S256`.** Tạo verifier ngẫu nhiên cho mỗi giao dịch và giữ verifier ở phía client khởi tạo yêu cầu.
3. **Kiểm tra `state` và phản hồi callback.** Chỉ chấp nhận phản hồi khớp với giao dịch đang chờ; không tin các tham số redirect đến một cách mù quáng.
4. **Đăng ký và so khớp redirect URI chặt chẽ.** Tránh redirect URI quá rộng hoặc endpoint chuyển hướng có thể bị lợi dụng để đưa code/token đến nơi không mong muốn.
5. **Yêu cầu scope tối thiểu.** Chỉ yêu cầu quyền phục vụ chức năng hiện tại và giải thích rõ quyền đó với người dùng.
6. **Ràng buộc token với đúng API.** Resource Server cần kiểm tra audience hoặc định danh tài nguyên phù hợp, cùng issuer, chữ ký/trạng thái và thời hạn token.
7. **Bảo vệ token theo vòng đời.** Giới hạn thời hạn access token, bảo vệ refresh token, cân nhắc rotation hoặc ràng buộc token với client, và hỗ trợ thu hồi khi cần.
8. **Không đưa token vào URL hoặc log.** URL có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, hệ thống phân tích và header giới thiệu; token phải được truyền theo cơ chế được thiết kế cho mục đích xác thực API.
9. **Kiểm tra quyền ở tầng tài nguyên.** Scope hợp lệ không tự động cấp quyền với mọi bản ghi; API cần kiểm tra quyền sở hữu, tenant và chính sách nghiệp vụ.
10. **Tách xác thực khỏi ủy quyền.** Dùng OIDC khi cần xác thực danh tính; dùng access token để gọi đúng Resource Server và không xem hai loại token là có thể thay thế nhau.

Các nguyên tắc này áp dụng cho web, mobile và dịch vụ. Cách lưu token hoặc bảo vệ phiên sẽ khác nhau theo nền tảng, nhưng ranh giới tin cậy, kiểm tra token, scope tối thiểu và quản lý vòng đời quyền truy cập vẫn phải được giữ nhất quán.

## 11. Ví dụ tổng hợp: ứng dụng lập kế hoạch đọc lịch

Một ứng dụng lập kế hoạch muốn hiển thị các cuộc hẹn sắp tới của người dùng. Thiết kế có thể diễn ra như sau:

1. Ứng dụng đăng ký với nhà cung cấp lịch và khai báo redirect URI hợp lệ.
2. Khi người dùng chọn kết nối lịch, ứng dụng tạo `state` và cặp PKCE, sau đó yêu cầu scope chỉ đọc sự kiện.
3. Người dùng đăng nhập tại Authorization Server và xem consent. Nếu chấp thuận, server trả authorization code qua redirect URI.
4. Ứng dụng kiểm tra `state`, gửi code cùng `code_verifier` đến token endpoint và nhận access token.
5. Ứng dụng gửi access token đến API lịch. API xác minh token, kiểm tra scope đọc và xác nhận người dùng có quyền xem các sự kiện được yêu cầu.
6. Khi access token hết hạn, ứng dụng có thể dùng refresh token nếu đã được cấp và vẫn còn hiệu lực. Nếu người dùng gỡ quyền kết nối, ứng dụng phải ngừng sử dụng token và xử lý việc xóa thông tin xác thực đã lưu theo chính sách.

Trong thiết kế này, ứng dụng không cần biết mật khẩu tài khoản lịch. Authorization Server chịu trách nhiệm cấp quyền; client chịu trách nhiệm bảo vệ thông tin xác thực mà nó nhận; Resource Server chịu trách nhiệm xác minh token và thực thi chính sách truy cập. Nếu ứng dụng còn cần hiển thị danh tính người dùng đã đăng nhập trong chính ứng dụng, nó cần dùng OIDC và xác minh ID token riêng theo quy tắc OIDC.

## 12. Những nhầm lẫn cần tránh

- **“OAuth 2.0 là đăng nhập.”** OAuth 2.0 là framework ủy quyền. OIDC mới bổ sung lớp xác thực danh tính.
- **“Có access token nghĩa là biết chắc người dùng là ai.”** Access token đại diện cho quyền truy cập; định dạng và claim của nó phụ thuộc hệ thống, không tự tạo ra một hợp đồng xác thực người dùng.
- **“Mọi token đều là JWT.”** Access token có thể opaque hoặc có cấu trúc. Client không được giả định định dạng nếu nhà cung cấp không cam kết.
- **“Scope cho phép truy cập mọi tài nguyên.”** Scope chỉ là một phần của quyết định cấp quyền; Resource Server vẫn kiểm tra quyền trên từng tài nguyên.
- **“Client secret có thể nhúng trong ứng dụng mobile hoặc frontend.”** Mã ứng dụng public có thể bị kiểm tra và trích xuất; không thể bảo vệ một bí mật cố định trong môi trường đó.
- **“Refresh token dùng để gọi API.”** Refresh token chỉ gửi đến token endpoint để xin access token mới; API tài nguyên nhận access token.
- **“PKCE thay thế mọi biện pháp bảo vệ khác.”** PKCE bảo vệ việc đổi authorization code; redirect URI, state, HTTPS, xác minh token và bảo vệ phiên vẫn cần thiết.

## 13. Ghi nhớ

OAuth 2.0 cho phép client nhận quyền truy cập giới hạn vào API thông qua access token, giúp người dùng ủy quyền mà không phải chia sẻ mật khẩu với ứng dụng. Mô hình gồm Resource Owner, Client, Authorization Server và Resource Server; scope diễn tả phạm vi quyền, authorization code là mã trung gian để lấy token, còn PKCE ràng buộc việc đổi code với client đã khởi tạo giao dịch. Access token được dùng tại Resource Server, refresh token được dùng tại token endpoint và cả hai phải được bảo vệ theo vòng đời của chúng. Khi cần xác thực người dùng, hãy dùng OpenID Connect và ID token đúng mục đích.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 8628 — *OAuth 2.0 Device Authorization Grant*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — đặc tả lớp xác thực trên OAuth 2.0.
