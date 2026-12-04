# Vì sao không chia sẻ mật khẩu người dùng với ứng dụng bên thứ ba

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vì sao một ứng dụng không nên yêu cầu mật khẩu của tài khoản thuộc dịch vụ khác; phân biệt việc đăng nhập với việc cấp quyền truy cập dữ liệu; mô tả cách OAuth 2.0 và OpenID Connect (OIDC) giúp người dùng cấp quyền mà không tiết lộ mật khẩu; và nhận diện những điểm cần kiểm tra khi kết nối một ứng dụng bên thứ ba.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module này xây dựng kiến thức bảo mật định danh và quản lý quyền truy cập: phân biệt OAuth 2.0 cho ủy quyền với OIDC cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi quyền, cũng như phòng vệ khi triển khai cho ứng dụng web, mobile và dịch vụ. Các khái niệm trong bài áp dụng ở mức hệ thống và giao thức, không phụ thuộc một ngôn ngữ lập trình hay framework cụ thể.

## Tình huống: một ứng dụng muốn đọc dữ liệu từ tài khoản của bạn

Hãy tưởng tượng bạn dùng một ứng dụng lập lịch để xem các sự kiện trong lịch trực tuyến. Ứng dụng đề nghị bạn nhập địa chỉ email và mật khẩu của tài khoản lịch vào một biểu mẫu do chính ứng dụng đó cung cấp.

Khi làm vậy, bạn đã giao thông tin đăng nhập cho một bên khác. Ứng dụng có thể lưu mật khẩu, ghi nó vào log, gửi nó đến máy chủ khác, hoặc để lộ nó khi hệ thống bị xâm nhập. Bạn cũng khó giới hạn ứng dụng chỉ được đọc lịch: nếu mật khẩu cho phép truy cập email, tệp hoặc thông tin cá nhân khác, ứng dụng có thể có khả năng truy cập rộng hơn nhu cầu ban đầu.

Thiết kế an toàn hơn là ứng dụng chuyển bạn đến trang đăng nhập chính thức của nhà cung cấp tài khoản. Bạn xác thực trực tiếp tại đó. Sau khi bạn xem và chấp thuận các quyền được yêu cầu, nhà cung cấp gửi lại cho ứng dụng một mã ủy quyền hoặc token có phạm vi và mục đích xác định. Ứng dụng nhận quyền cần thiết mà không nhận mật khẩu của bạn.

Đây là ý tưởng cốt lõi của ủy quyền có ủy quyền (delegated authorization): chủ tài nguyên cho phép một ứng dụng thay mặt mình thực hiện một số hành động giới hạn, trong khi vẫn giữ thông tin xác thực chính dưới quyền kiểm soát của nhà cung cấp danh tính.

## Vì sao chia sẻ mật khẩu tạo ra rủi ro

### 1. Mật khẩu trao quyền quá rộng

Mật khẩu thường dùng để mở một tài khoản, không được thiết kế để biểu diễn một quyền nhỏ như “chỉ đọc danh sách sự kiện”. Khi bên thứ ba giữ mật khẩu, quyền mà bên đó có thể sử dụng thường gần với quyền của chính người dùng trong tài khoản.

Ví dụ, một ứng dụng chỉ cần đọc lịch nhưng được cung cấp mật khẩu của tài khoản có cả email và kho tệp. Nếu ứng dụng hoặc máy chủ của nó bị xâm nhập, kẻ tấn công có thể tìm cách truy cập những dữ liệu khác mà tài khoản cho phép. Việc giới hạn quyền theo nhu cầu trở nên khó khăn.

### 2. Mật khẩu có thể bị lưu trữ hoặc phát tán

Ứng dụng bên thứ ba có thể lưu mật khẩu trong cơ sở dữ liệu, tệp cấu hình, log lỗi, hệ thống theo dõi sự cố hoặc bản sao lưu. Nhân viên hay dịch vụ khác trong hệ thống cũng có thể vô tình tiếp cận dữ liệu đó. Một lỗ hổng ở ứng dụng bên thứ ba vì thế có thể làm lộ thông tin đăng nhập của tài khoản gốc.

Ngay cả khi nhà phát triển tuyên bố không lưu mật khẩu, người dùng thường không có cách độc lập để xác minh toàn bộ đường đi của dữ liệu. Việc phải tin một bên khác xử lý an toàn mật khẩu chính làm tăng đáng kể phạm vi tin cậy.

### 3. Mật khẩu khó thu hồi theo từng ứng dụng

Giả sử bạn ngừng sử dụng ứng dụng lập lịch. Nếu ứng dụng từng biết mật khẩu, bạn có thể phải đổi mật khẩu tài khoản chính để chắc chắn ứng dụng không tiếp tục dùng thông tin cũ. Việc đổi mật khẩu ảnh hưởng đến các thiết bị và ứng dụng khác, đồng thời có thể vẫn cần kiểm tra và kết thúc những phiên đã đăng nhập.

Với quyền được cấp riêng cho từng ứng dụng, bạn có thể thu hồi quyền của ứng dụng lập lịch tại trang quản lý kết nối của nhà cung cấp. Những ứng dụng khác vẫn có thể tiếp tục hoạt động theo quyền riêng của chúng. Khả năng thu hồi token và phiên phụ thuộc cách nhà cung cấp triển khai, nhưng mô hình cấp quyền riêng lẻ tạo ra điểm kiểm soát rõ ràng hơn.

### 4. Mật khẩu làm suy yếu các biện pháp xác thực

Khi ứng dụng bên thứ ba thu thập mật khẩu, người dùng khó biết mình đang nhập mật khẩu vào đúng trang đăng nhập hay vào một trang giả mạo. Đây là một hình thức có thể bị lợi dụng trong tấn công phishing.

Việc chia sẻ mật khẩu cũng có thể làm phức tạp các biện pháp như xác thực đa yếu tố (MFA), passkey, phát hiện đăng nhập bất thường và chính sách đăng nhập theo thiết bị. Nhà cung cấp danh tính không còn kiểm soát đầy đủ điểm mà người dùng nhập thông tin xác thực nếu bên thứ ba tự dựng biểu mẫu đăng nhập.

### 5. Mật khẩu có thể được dùng lại ở nhiều dịch vụ

Một số người dùng tái sử dụng mật khẩu trên nhiều trang. Nếu ứng dụng bên thứ ba làm lộ mật khẩu, kẻ tấn công có thể thử dùng cùng thông tin đó ở các dịch vụ khác. Đây là rủi ro credential stuffing. Mật khẩu của tài khoản chính vì thế có thể gây hậu quả vượt ra ngoài một tích hợp đơn lẻ.

## OAuth 2.0 và OpenID Connect giải quyết vấn đề như thế nào?

OAuth 2.0 là một khung ủy quyền. Nó cho phép ứng dụng khách (client) nhận quyền truy cập giới hạn vào tài nguyên được bảo vệ, thường thông qua một access token. OAuth 2.0 tự nó không phải giao thức xác thực người dùng và không định nghĩa rằng một access token luôn cho biết danh tính người dùng.

OpenID Connect xây dựng trên OAuth 2.0 để bổ sung lớp xác thực. Khi client cần biết người dùng đã đăng nhập là ai, OIDC có thể cung cấp ID token chứa các claim về phiên xác thực và chủ thể (subject). Vì vậy:

- **OAuth 2.0 trả lời:** ứng dụng được phép làm gì với tài nguyên?
- **OpenID Connect trả lời:** người dùng đã xác thực là ai, trong ngữ cảnh client nào?

Hai mục đích có liên quan nhưng không thể hoán đổi. Không nên dùng access token như bằng chứng danh tính cho client, cũng không nên gửi ID token đến API như thể nó là access token.

### Các thành phần tham gia

| Thành phần | Vai trò |
|---|---|
| Resource owner | Người dùng sở hữu dữ liệu hoặc có quyền quyết định việc cấp quyền. |
| Client | Ứng dụng muốn truy cập tài nguyên thay mặt người dùng. |
| Authorization server | Máy chủ xác thực người dùng, xử lý yêu cầu cấp quyền và phát hành mã hoặc token. Trong hệ thống OIDC, đây thường là OpenID Provider (OP). |
| Resource server | API hoặc dịch vụ lưu trữ tài nguyên và kiểm tra access token trước khi cho phép truy cập. |
| User agent | Trình duyệt hoặc tác nhân tương tác mà người dùng sử dụng để đăng nhập và chấp thuận quyền. |

Trong thực tế, authorization server và resource server có thể do cùng một nhà cung cấp vận hành hoặc là các hệ thống riêng biệt.

## Luồng kết nối điển hình: Authorization Code với PKCE

Với ứng dụng web hiện đại và ứng dụng mobile, một lựa chọn phổ biến là Authorization Code Flow kết hợp Proof Key for Code Exchange (PKCE). Luồng này giúp client nhận token mà không phải thu thập mật khẩu người dùng. PKCE đặc biệt quan trọng với public client, chẳng hạn ứng dụng mobile hoặc ứng dụng chạy trong trình duyệt, nơi không thể giữ bí mật client secret một cách đáng tin cậy.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Ứng dụng (Client)
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>C: Chọn kết nối tài khoản
    C->>C: Tạo code_verifier và code_challenge
    C->>AS: Chuyển hướng yêu cầu authorize, scope, state, code_challenge
    AS->>U: Hiển thị trang đăng nhập chính thức
    U->>AS: Xác thực (có thể dùng MFA/passkey)
    AS->>U: Hiển thị quyền cần cấp (consent)
    U->>AS: Chấp thuận hoặc từ chối
    AS->>C: Chuyển hướng về redirect_uri với authorization code và state
    C->>AS: Đổi code kèm code_verifier tại token endpoint
    AS->>C: Trả access token và, khi dùng OIDC, ID token
    C->>API: Gọi API bằng access token
    API->>C: Trả dữ liệu được phép truy cập
```

Các bước chính:

1. **Client khởi tạo yêu cầu.** Ứng dụng tạo một `code_verifier` ngẫu nhiên, đủ độ dài theo đặc tả PKCE, rồi tính `code_challenge` (thường dùng phương thức `S256`). Ứng dụng cũng tạo giá trị `state` khó đoán để liên kết phản hồi với yêu cầu đã khởi tạo.
2. **Người dùng được chuyển đến authorization server.** Yêu cầu thường có `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state` và thông tin PKCE. Nếu dùng OIDC, yêu cầu có thêm scope `openid` và thường có `nonce`.
3. **Người dùng đăng nhập tại nhà cung cấp.** Mật khẩu, passkey hoặc yếu tố xác thực khác được nhập tại trang đáng tin cậy của nhà cung cấp. Client không nhận thông tin xác thực này.
4. **Người dùng xem và quyết định consent.** Authorization server có thể hiển thị tên ứng dụng và các quyền được yêu cầu, ví dụ đọc lịch hoặc xem thông tin hồ sơ. Người dùng có thể chấp thuận hoặc từ chối theo chính sách của nhà cung cấp.
5. **Authorization server trả authorization code.** Trình duyệt được chuyển về `redirect_uri` đã đăng ký cùng mã ủy quyền và `state`. Client phải kiểm tra `state` khớp với yêu cầu ban đầu. Authorization code có thời hạn ngắn, chỉ dùng một lần và gắn với client cùng redirect URI theo quy tắc của giao thức.
6. **Client đổi code lấy token.** Client gửi authorization code và `code_verifier` đến token endpoint. Authorization server kiểm tra PKCE: giá trị verifier phải khớp với challenge đã nhận ở bước đầu. Điều này làm cho kẻ chỉ chặn được authorization code khó có thể tự đổi code đó lấy token.
7. **Client sử dụng quyền được cấp.** Client gửi access token đến resource server theo cách API yêu cầu. Resource server xác minh token và kiểm tra quyền trước khi trả dữ liệu.

Trong OIDC, `nonce` được client tạo và gửi trong yêu cầu xác thực. Client cần kiểm tra nonce trong ID token để liên kết token với yêu cầu đăng nhập ban đầu và giảm nguy cơ phát lại token trong sai ngữ cảnh. `state` và `nonce` phục vụ những mục đích liên quan nhưng khác nhau: `state` liên kết phản hồi OAuth với giao dịch trình duyệt; `nonce` liên kết ID token với yêu cầu OIDC.

## Scope và token: quyền có giới hạn thay cho mật khẩu

### Scope biểu diễn phạm vi quyền

`scope` cho biết client đang yêu cầu loại quyền nào. Ví dụ minh họa:

```text
openid profile calendar.read
```

Trong ví dụ này, `openid` yêu cầu một luồng OIDC; `profile` yêu cầu một số thông tin hồ sơ theo định nghĩa của nhà cung cấp; `calendar.read` là scope ví dụ do API lịch định nghĩa để đọc dữ liệu lịch. Tên và ý nghĩa scope cụ thể phụ thuộc hệ thống.

Client nên yêu cầu quyền tối thiểu cần cho tính năng đang cung cấp. Nếu chỉ cần hiển thị sự kiện, ứng dụng không nên yêu cầu quyền sửa hoặc xóa lịch. Nhà cung cấp có thể cấp ít quyền hơn yêu cầu ban đầu, nên client và API cần xử lý đúng quyền thực tế được cấp.

### Phân biệt access token và ID token

| Token | Mục đích | Bên sử dụng chính | Cần chú ý |
|---|---|---|---|
| Access token | Cho phép gọi resource server trong phạm vi được cấp. | Client gửi đến API; API kiểm tra token. | Audience phải phù hợp với API; quyền và thời hạn phải được kiểm tra. Có thể là token dạng opaque hoặc JWT. |
| ID token | Mang thông tin về kết quả xác thực người dùng cho client trong OIDC. | Client nhận và xác minh. | `aud` phải bao gồm client ID; kiểm tra chữ ký, issuer, thời hạn và nonce khi có. Không dùng ID token thay access token để gọi API. |
| Refresh token | Cho phép client xin access token mới theo chính sách của authorization server. | Client gửi đến token endpoint. | Thường có vòng đời dài hơn access token; cần bảo vệ chặt, có thể áp dụng rotation và phát hiện tái sử dụng. |

Access token thường là bearer token: bất kỳ ai có được token đều có thể thử sử dụng nó trong phạm vi và thời hạn mà token cho phép, trừ khi hệ thống áp dụng cơ chế ràng buộc người gửi (sender-constrained). Vì vậy, token cũng là dữ liệu nhạy cảm. OAuth không loại bỏ nhu cầu bảo vệ bí mật; nó thay việc chia sẻ mật khẩu tài khoản chính bằng việc cấp và quản lý thông tin ủy quyền có giới hạn.

## Consent, phiên và thu hồi quyền

Consent là quyết định của người dùng cho phép một client truy cập một số tài nguyên hoặc thực hiện một số hành động. Giao diện consent nên nêu rõ ứng dụng nào yêu cầu quyền gì, mục đích sử dụng và mức độ truy cập. Người dùng nên có khả năng từ chối nếu quyền yêu cầu vượt quá chức năng họ muốn dùng.

Sau khi được cấp quyền, client có thể duy trì phiên riêng để người dùng tiếp tục sử dụng ứng dụng. Phiên đăng nhập của client, phiên đăng nhập tại nhà cung cấp danh tính và thời hạn của token là các khái niệm khác nhau. Đăng xuất khỏi một ứng dụng không nhất thiết kết thúc phiên ở nhà cung cấp; ngược lại, kết thúc phiên ở nhà cung cấp cũng không bảo đảm mọi phiên hoặc token ở các dịch vụ khác lập tức bị vô hiệu hóa. Hệ thống cần xác định rõ hành vi đăng xuất và đăng xuất một lần (single logout) nếu hỗ trợ.

Khi người dùng ngắt kết nối ứng dụng, nhà cung cấp có thể hỗ trợ thu hồi grant hoặc token thông qua giao diện quản lý tài khoản hay revocation endpoint. Client cũng cần xóa token đã lưu khi người dùng ngắt kết nối hoặc đăng xuất theo chính sách của ứng dụng. Với refresh token rotation, mỗi lần làm mới có thể phát hành refresh token mới và vô hiệu hóa token cũ; việc phát hiện token cũ bị sử dụng lại có thể dẫn đến thu hồi cả nhóm token liên quan.

Thu hồi quyền ngăn việc tiếp tục sử dụng thông tin ủy quyền theo cơ chế của nhà cung cấp, nhưng không thể tự xóa dữ liệu mà ứng dụng đã đọc hoặc sao chép trước đó. Người dùng vẫn cần xem chính sách lưu trữ và xóa dữ liệu của ứng dụng.

## Các biện pháp bảo vệ quan trọng

- **Chỉ nhập thông tin đăng nhập tại trang xác thực đáng tin cậy.** Kiểm tra tên miền và kết nối HTTPS. Cảnh giác với ứng dụng yêu cầu nhập mật khẩu của dịch vụ khác trực tiếp vào biểu mẫu của nó.
- **Dùng Authorization Code Flow với PKCE.** Không dựa vào luồng truyền mật khẩu người dùng cho ứng dụng. Resource Owner Password Credentials grant (thường gọi là password grant) không phù hợp với thiết kế đăng nhập hiện đại và không được khuyến nghị cho hệ thống mới.
- **Kiểm tra redirect URI nghiêm ngặt.** Authorization server chỉ chuyển phản hồi về URI đã đăng ký phù hợp; client không dùng redirect URI do đầu vào không tin cậy tùy ý cung cấp.
- **Kiểm tra `state`, PKCE và `nonce`.** Xác minh `state` khi nhận phản hồi; hoàn tất đổi code với đúng verifier; kiểm tra `nonce` trong ID token khi sử dụng OIDC.
- **Xác minh token đúng ngữ cảnh.** Với JWT, kiểm tra chữ ký bằng khóa tin cậy, `iss`, `aud`, `exp` và các claim cần thiết. Chỉ chấp nhận thuật toán và issuer được cấu hình rõ ràng. Với opaque token, resource server có thể dùng introspection hoặc cơ chế xác minh do authorization server cung cấp. Không chỉ giải mã JWT rồi tin các claim.
- **Bảo vệ token khi lưu và truyền.** Dùng HTTPS; hạn chế đưa token vào URL, log, thông báo lỗi hoặc dữ liệu phân tích. Lưu token ở vị trí phù hợp với nền tảng và mô hình đe dọa. Trên web, cần thiết kế cookie phiên với các thuộc tính bảo vệ thích hợp như `Secure`, `HttpOnly` và `SameSite`; tránh lưu token dài hạn trong nơi JavaScript không đáng tin có thể đọc. Trên mobile, dùng vùng lưu trữ bảo mật do hệ điều hành cung cấp khi phù hợp.
- **Giới hạn quyền và thời hạn.** Yêu cầu scope tối thiểu, đặt thời hạn access token hợp lý, quản lý refresh token cẩn thận và thu hồi khi có dấu hiệu xâm nhập hoặc khi người dùng ngắt kết nối.
- **Bảo vệ client và phiên.** Dùng biện pháp chống CSRF phù hợp với mô hình ứng dụng, quản lý cookie và phiên an toàn, xoay vòng thông tin xác thực của client khi cần, và không nhúng client secret vào ứng dụng mobile hoặc mã chạy công khai trong trình duyệt.
- **Giám sát và phản ứng.** Ghi nhận sự kiện cấp quyền, làm mới và thu hồi ở mức cần thiết nhưng không ghi token hay mật khẩu. Phát hiện việc sử dụng token bất thường và có quy trình thu hồi, thông báo, điều tra.

## Áp dụng theo loại ứng dụng

| Loại ứng dụng | Cách triển khai thường gặp | Điểm cần lưu ý |
|---|---|---|
| Web có backend | Backend điều phối Authorization Code Flow; trình duyệt được chuyển đến authorization server; backend đổi code và quản lý phiên. | Bảo vệ cookie phiên, CSRF, redirect URI và token ở phía máy chủ. Không đưa token nhạy cảm vào URL hoặc log. |
| Ứng dụng một trang (SPA) | Dùng Authorization Code Flow với PKCE qua trình duyệt. | Mã phía trình duyệt là public client; không thể giữ client secret an toàn. Giảm khả năng token bị JavaScript độc hại lấy cắp bằng cách hạn chế nơi lưu và thời gian tồn tại. |
| Ứng dụng mobile | Dùng trình duyệt hệ thống để đăng nhập và Authorization Code Flow với PKCE. | Tránh thu thập mật khẩu trong màn hình đăng nhập tự xây dựng hoặc nhúng webview không đáng tin. Đăng ký và kiểm tra redirect URI của ứng dụng cẩn thận. |
| Dịch vụ nền giữa các hệ thống | Khi không có người dùng trực tiếp, có thể dùng mô hình client credentials nếu phù hợp với quan hệ tin cậy và chính sách API. | Đây là quyền của ứng dụng/dịch vụ, không phải quyền được cấp thay mặt một người dùng. Bảo vệ thông tin xác thực của workload và giới hạn audience, scope. |

OAuth 2.0 cung cấp nhiều grant type cho những bối cảnh khác nhau. Không nên chọn luồng chỉ vì nó dễ triển khai; cần xét loại client, sự hiện diện của người dùng, khả năng bảo vệ bí mật và hướng dẫn bảo mật hiện hành của nhà cung cấp. Với đăng nhập người dùng trong web và mobile, Authorization Code Flow với PKCE là lựa chọn phổ biến.

## Ví dụ: kết nối ứng dụng đọc lịch

Giả sử ứng dụng Lịch A chỉ cần hiển thị các sự kiện sắp tới từ tài khoản B.

**Cách làm rủi ro:** A hiển thị biểu mẫu yêu cầu email và mật khẩu của B. A nhận được mật khẩu có thể đăng nhập như người dùng, và người dùng không dễ biết A đã lưu gì hoặc có thể truy cập những dữ liệu nào khác.

**Cách làm theo OAuth 2.0/OIDC:** A chuyển người dùng đến nhà cung cấp B. Người dùng đăng nhập tại trang của B, xem yêu cầu quyền đọc lịch và chấp thuận. A nhận authorization code, đổi code bằng PKCE để lấy access token có scope đọc lịch; nếu có nhu cầu xác thực bằng OIDC, A cũng nhận và xác minh ID token. Khi gọi API lịch, A gửi access token. Người dùng có thể vào phần quản lý ứng dụng đã kết nối của B để thu hồi quyền của A.

Kết quả là A có quyền phục vụ tính năng đã được cấp mà không cần biết mật khẩu của B. Nếu A bị xâm nhập, phạm vi ảnh hưởng từ token có thể được giới hạn theo scope, audience và thời hạn. Người dùng cũng có một quyền kết nối riêng để quản lý và thu hồi.

## Những hiểu lầm thường gặp

**“Có access token thì ứng dụng đã biết chắc người dùng là ai.”** Không đúng. Access token dành cho resource server và có thể không chứa danh tính người dùng theo cách client có thể dựa vào. Khi cần xác thực người dùng, dùng OIDC và xác minh ID token theo quy tắc.

**“Dùng OAuth thì không còn bí mật nào cần bảo vệ.”** Không đúng. Authorization code, access token, refresh token, cookie phiên và khóa của client đều cần được bảo vệ. OAuth thay đổi cách cấp quyền và giới hạn quyền; nó không làm token trở nên vô hại.

**“Người dùng đã bấm đồng ý thì ứng dụng có thể yêu cầu mọi quyền.”** Không đúng. Consent phải gắn với các scope cụ thể, và ứng dụng chỉ nên yêu cầu quyền cần thiết. Người dùng cần có thông tin đủ rõ để đưa ra quyết định.

**“Thu hồi quyền sẽ xóa dữ liệu ứng dụng đã lấy.”** Không đúng. Thu hồi có thể ngăn truy cập tiếp theo bằng grant hoặc token, nhưng dữ liệu đã sao chép trước đó cần được xử lý theo chính sách lưu trữ và xóa dữ liệu riêng.

**“Chỉ cần kiểm tra chữ ký JWT là đủ.”** Không đúng. Chữ ký hợp lệ không có nghĩa token dành cho đúng API hoặc đúng client. Cần kiểm tra issuer, audience, thời hạn, thuật toán được phép và các claim theo ngữ cảnh sử dụng.

## Tự kiểm tra

1. Vì sao việc nhập mật khẩu tài khoản email vào một ứng dụng lịch bên thứ ba tạo ra rủi ro lớn hơn việc cấp một scope chỉ đọc lịch?
2. OAuth 2.0 và OpenID Connect khác nhau ở mục tiêu nào? Khi nào client cần ID token?
3. PKCE bảo vệ bước đổi authorization code như thế nào?
4. Vì sao access token không nên được xem là bằng chứng xác thực danh tính cho client?
5. Người dùng thu hồi quyền của ứng dụng thì điều gì có thể dừng lại, và điều gì không tự động biến mất?

Khi đánh giá một tích hợp, hãy kiểm tra xem người dùng có được chuyển đến đúng nhà cung cấp để đăng nhập hay không, ứng dụng yêu cầu những scope nào, luồng có PKCE và kiểm tra phản hồi đầy đủ không, token được bảo vệ ra sao, và người dùng có thể xem hoặc thu hồi quyền đã cấp ở đâu. Nếu một ứng dụng yêu cầu bạn giao mật khẩu của dịch vụ khác trực tiếp cho nó, hãy dừng lại và xác minh với nhà cung cấp dịch vụ trước khi tiếp tục.
