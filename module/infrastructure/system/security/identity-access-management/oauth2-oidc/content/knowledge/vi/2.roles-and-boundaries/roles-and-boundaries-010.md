# Phân biệt bằng chứng danh tính, quyền được cấp và phiên ứng dụng

Trong một hệ thống dùng OAuth 2.0 và OpenID Connect (OIDC), ba câu hỏi bảo mật thường xuất hiện cùng lúc nhưng cần được trả lời riêng: **người dùng là ai và đã xác thực với nhà cung cấp danh tính chưa; ứng dụng được phép làm gì; và ứng dụng có đang duy trì một phiên đăng nhập hay không?** Bằng chứng xác thực, quyền truy cập và phiên ứng dụng liên quan với nhau, nhưng chúng có mục đích, nơi sử dụng và vòng đời khác nhau.

OAuth 2.0 là khung ủy quyền: nó cho phép một client nhận quyền truy cập có giới hạn vào tài nguyên. OIDC bổ sung lớp xác thực danh tính trên OAuth 2.0 và định nghĩa ID token để client biết kết quả xác thực do OpenID Provider (OP) đưa ra. Trong một kiến trúc điển hình, OP cũng đóng vai trò authorization server; API đóng vai trò resource server; còn ứng dụng web hoặc mobile là client, thường được gọi là Relying Party (RP) khi dùng OIDC.

## Ba khái niệm trả lời ba câu hỏi khác nhau

| Khái niệm | Câu hỏi được trả lời | Thành phần sử dụng chính | Ví dụ |
|---|---|---|---|
| Bằng chứng danh tính — ID token | OP đã xác thực chủ thể nào cho client này? | OIDC client/RP | ID token xác nhận subject `user-123` tại issuer đã cấu hình |
| Quyền được cấp — access token và scope | Client được phép gọi API nào, với quyền gì? | Resource server/API | Access token cho phép đọc sự kiện lịch trong phạm vi đã cấp |
| Phiên ứng dụng — application session | Ứng dụng có đang duy trì trạng thái đăng nhập của người dùng trên ứng dụng này không? | Chính ứng dụng/RP | Cookie phiên ánh xạ đến phiên đăng nhập đang còn hiệu lực ở backend |

Một người có thể đã xác thực thành công với OP nhưng client chưa có quyền gọi một API cụ thể. Client có thể đang có một phiên ứng dụng hợp lệ trong khi access token đã hết hạn. Ngược lại, một access token dịch vụ có thể hợp lệ dù không có người dùng nào đăng nhập vào giao diện. Vì vậy, không thể suy ra một trạng thái từ trạng thái còn lại.

## ID token: kết quả xác thực dành cho client

ID token là một token do OP phát hành cho OIDC client, mang các claim về kết quả xác thực và chủ thể đã được xác thực. Nó cho client biết issuer nào đã xác thực, subject là ai theo không gian định danh của issuer và token được phát hành cho client nào. ID token thường là JWT được ký.

Một ID token có thể chứa các claim tiêu chuẩn như:

- `iss`: issuer đã phát hành token. Client phải đối chiếu chính xác với issuer mà mình tin cậy.
- `sub`: định danh subject do issuer cấp. Đây là định danh chính để liên kết tài khoản trong phạm vi issuer; không nên mặc định email hoặc tên hiển thị là định danh ổn định và duy nhất.
- `aud`: audience, thường bao gồm client ID của RP nhận ID token.
- `exp`: thời điểm hết hạn; token không còn hợp lệ sau thời điểm này.
- `iat`: thời điểm token được phát hành.
- `nonce`: giá trị ràng buộc phản hồi xác thực với yêu cầu đăng nhập ban đầu khi client đã gửi nonce. Client phải kiểm tra giá trị này theo yêu cầu OIDC.

Tùy yêu cầu và chính sách, token còn có thể chứa `auth_time`, `acr`, `amr`, `name`, `email` hoặc các claim khác. Sự hiện diện của một claim không tự động bảo đảm mức độ xác thực mạnh. Ví dụ, nếu ứng dụng cần xác thực gần đây hoặc xác thực đa yếu tố, nó phải yêu cầu và kiểm tra các thông tin phù hợp theo chính sách của OP; không thể suy ra điều đó chỉ từ việc ID token tồn tại.

Client chỉ nên tin ID token sau khi xác minh theo OIDC: kiểm tra chữ ký bằng khóa công khai phù hợp được công bố qua metadata/JWKS của issuer đáng tin cậy; kiểm tra `iss`, `aud`, thời hạn và các điều kiện liên quan; kiểm tra `nonce` nếu đã gửi; và áp dụng quy tắc `azp` khi trường hợp nhiều audience yêu cầu. Client cũng phải giới hạn thuật toán ký được chấp nhận theo cấu hình an toàn, không chọn thuật toán tùy ý từ token.

ID token là bằng chứng xác thực dành cho client. Nó không phải credential để gọi resource server. API không nên chấp nhận ID token thay cho access token, kể cả khi chữ ký của ID token hợp lệ, vì audience và mục đích của nó khác. Một ID token hợp lệ chứng minh kết quả xác thực trong ngữ cảnh OIDC được xác định; nó không tự cấp quyền đọc hoặc sửa dữ liệu.

## Access token: quyền truy cập dành cho API

Access token là credential mà client gửi đến resource server để yêu cầu truy cập tài nguyên. Token gắn với quyền đã được authorization server cấp, thường được giới hạn bởi scope, audience, thời hạn, client và ngữ cảnh ủy quyền. Nó có thể đại diện cho quyền được người dùng ủy quyền hoặc quyền của chính client, tùy grant type và chính sách.

Access token có thể là JWT hoặc opaque token:

- Với JWT, resource server thường xác minh chữ ký, issuer, audience, thời hạn và các claim liên quan theo hợp đồng tin cậy với authorization server.
- Với opaque token, resource server có thể dùng introspection hoặc cơ chế kiểm tra được hệ thống quy định để biết token còn hiệu lực và quyền tương ứng.

Sau khi xác minh token, API vẫn cần kiểm tra scope và quyền trên tài nguyên cụ thể. Scope `calendar.events.read` có thể cho phép thao tác đọc sự kiện nói chung, nhưng không nhất thiết cho phép đọc mọi lịch của mọi người dùng. Quyền truy cập đối tượng, tenant, quan hệ sở hữu và chính sách nghiệp vụ vẫn phải được kiểm tra ở resource server.

Một access token không nhất thiết chứng minh người dùng đã đăng nhập tương tác. Trong luồng Client Credentials, token có thể đại diện cho chính client hoặc một workload/service identity. Khi đó có thể không có người dùng cuối, ID token hay consent tương tác trong lần cấp token đó. Ngay cả với token được cấp sau luồng có người dùng, API nên dựa vào access token và chính sách resource server, không dùng ID token như một cách thay thế.

Client gửi access token đến resource server qua kênh bảo vệ, thường trong header `Authorization: Bearer ...` qua TLS. Không nên đưa token vào URL, log, thông báo lỗi hoặc nơi có thể bị ghi lại ngoài ý muốn. Token là bí mật mang quyền: ai lấy được bearer token có thể thử sử dụng token trong giới hạn hiệu lực và chính sách của hệ thống.

## Phiên ứng dụng: trạng thái đăng nhập do ứng dụng quản lý

Phiên ứng dụng là trạng thái mà một ứng dụng duy trì sau khi đã xác thực người dùng và quyết định tạo phiên đăng nhập cục bộ. Phiên có thể chứa hoặc tham chiếu đến subject đã xác thực, thời điểm đăng nhập, mức xác thực, quyền ứng dụng và thông tin cần thiết để tiếp tục các yêu cầu. Ứng dụng thường nhận diện phiên bằng session ID ngẫu nhiên trong cookie hoặc bằng cơ chế lưu trữ bảo mật phù hợp với nền tảng.

Phiên của RP không đồng nhất với phiên đăng nhập SSO tại OP. OP có thể duy trì phiên riêng để người dùng đăng nhập một lần rồi truy cập nhiều client. Khi RP xác minh ID token thành công, RP có thể tạo phiên cục bộ của riêng mình. Hai phiên này có vòng đời và cơ chế kết thúc riêng: người dùng đăng xuất khỏi một ứng dụng chưa chắc đã đăng xuất khỏi OP hoặc các ứng dụng khác.

Với ứng dụng web có backend, một thiết kế phổ biến là cookie chỉ mang session ID không thể đoán; backend giữ trạng thái phiên và có thể lưu access token/refresh token ở phía máy chủ. Cookie phiên cần các thuộc tính phù hợp như `Secure`, `HttpOnly` và `SameSite`; ứng dụng cũng cần biện pháp chống CSRF phù hợp với cách xác thực request. Khi đăng xuất, backend vô hiệu hóa phiên phía máy chủ và xóa cookie ở trình duyệt.

Với SPA hoặc ứng dụng mobile, cách giữ trạng thái khác nhau theo kiến trúc. Public client nên dùng Authorization Code với PKCE. Ứng dụng mobile có thể dùng vùng lưu trữ bảo mật do hệ điều hành cung cấp cho thông tin nhạy cảm. SPA cần hạn chế nơi lưu token có thể bị JavaScript đọc và cân nhắc mô hình backend-for-frontend khi phù hợp. Dù chọn cách nào, session state của giao diện vẫn là trạng thái do ứng dụng quản lý; nó không biến ID token thành access token hoặc ngược lại.

Phiên ứng dụng có thể còn hiệu lực sau khi access token hết hạn. Khi cần, client có thể dùng refresh token theo chính sách để xin access token mới mà người dùng không phải đăng nhập lại ngay. Refresh token là credential để lấy token mới, không phải bằng chứng danh tính mới và cũng không phải session ID. Việc refresh thành công không thay thế việc kiểm tra trạng thái phiên, chính sách tái xác thực hoặc quyền truy cập của resource server.

## Luồng điển hình: đăng nhập OIDC rồi gọi API

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant RP as Ứng dụng / RP
    participant OP as OpenID Provider
    participant API as Resource server
    U->>RP: Chọn đăng nhập
    RP->>OP: Authorization request (scope openid, state, nonce, PKCE)
    OP->>U: Xác thực người dùng và xử lý consent khi cần
    U->>OP: Hoàn tất xác thực
    OP-->>RP: Authorization code
    RP->>OP: Đổi code kèm PKCE verifier
    OP-->>RP: ID token và access token
    RP->>RP: Xác minh ID token
    RP->>RP: Tạo phiên ứng dụng cục bộ
    RP->>API: Gọi API với access token
    API->>API: Xác minh token, scope và quyền trên tài nguyên
    API-->>RP: Dữ liệu hoặc từ chối
    RP-->>U: Hiển thị kết quả
```

Trong Authorization Code Flow, `openid` trong scope yêu cầu OIDC; `state` giúp ràng buộc phản hồi với yêu cầu do client khởi tạo và chống CSRF trong luồng chuyển hướng; `nonce` ràng buộc ID token với yêu cầu xác thực; PKCE ràng buộc việc đổi authorization code với client đã khởi tạo giao dịch. Sau khi nhận token, RP xác minh ID token trước khi tạo phiên đăng nhập cục bộ. Khi gọi API, RP sử dụng access token dành cho resource server.

Luồng trên tách rõ hai lần kiểm tra: RP xác minh bằng chứng xác thực để quyết định có tạo phiên ứng dụng hay không; resource server xác minh access token và quyền để quyết định có phục vụ yêu cầu API hay không. Một bước thành công không thay thế bước còn lại.

## Vòng đời và đăng xuất: kết thúc đúng trạng thái

Một hệ thống có thể đồng thời có phiên OP, phiên RP và access token/refresh token. Các trạng thái này không tự động hết hiệu lực cùng lúc. Khi người dùng đăng xuất khỏi ứng dụng, RP nên vô hiệu hóa phiên cục bộ và xóa cookie hoặc credential phiên tương ứng. Nếu sản phẩm yêu cầu đăng xuất khỏi SSO, RP có thể điều hướng đến cơ chế kết thúc phiên của OP hoặc dùng các cơ chế OIDC logout được hỗ trợ. Hỗ trợ và tác động của logout phụ thuộc cấu hình OP và client.

Thu hồi token là một hành động khác với kết thúc phiên ứng dụng. Client hoặc hệ thống có thể yêu cầu authorization server thu hồi refresh token hoặc access token qua cơ chế revocation khi được hỗ trợ. Với JWT access token tự chứa, resource server có thể tiếp tục chấp nhận token cho đến khi hết hạn nếu không có cơ chế thu hồi hoặc kiểm tra trạng thái bổ sung. Vì vậy, thời hạn token ngắn, bảo vệ refresh token, rotation, phát hiện tái sử dụng và kiểm tra trạng thái phiên là những phần quan trọng của thiết kế.

Khi cần chấm dứt quyền truy cập khẩn cấp, hệ thống phải xác định rõ cần kết thúc trạng thái nào: phiên RP, phiên SSO tại OP, refresh token, access token hay tất cả các trạng thái liên quan. Chỉ xóa cookie ở trình duyệt không thu hồi token đã bị sao chép. Chỉ thu hồi refresh token cũng không nhất thiết lập tức vô hiệu hóa access token tự chứa đã phát hành. Quy trình logout và incident response cần xử lý đúng từng lớp theo khả năng của hệ thống.

## Ví dụ: ứng dụng quản lý công việc

Mai đăng nhập vào ứng dụng quản lý công việc bằng tài khoản của một nhà cung cấp danh tính. Ứng dụng là RP; nhà cung cấp là OP; API công việc là resource server.

1. OP xác thực Mai và trả authorization code cho ứng dụng qua luồng Authorization Code với PKCE.
2. Ứng dụng đổi code lấy ID token và access token. Ứng dụng xác minh ID token, đặc biệt là issuer, audience, chữ ký, thời hạn và nonce.
3. Dựa trên subject đã xác minh, ứng dụng tạo phiên riêng. Trình duyệt giữ cookie phiên an toàn; backend ánh xạ cookie đến phiên của Mai.
4. Khi Mai xem danh sách công việc, backend gửi access token đến API. API xác minh token, scope đọc công việc và quyền của Mai đối với workspace được yêu cầu.
5. Nếu access token hết hạn nhưng phiên ứng dụng vẫn hợp lệ, backend có thể dùng refresh token theo chính sách để lấy access token mới. API vẫn kiểm tra token mới ở mỗi yêu cầu.
6. Khi Mai đăng xuất, ứng dụng kết thúc phiên cục bộ. Nếu cần đăng xuất SSO hoặc thu hồi token, hệ thống thực hiện thêm các thao tác tương ứng với OP và authorization server.

Nếu access token bị lộ, kẻ tấn công có thể thử gọi API trong giới hạn token dù Mai đã đóng trình duyệt. Nếu cookie phiên bị lộ, kẻ tấn công có thể thử chiếm phiên RP dù access token đang được giữ ở backend. Hai rủi ro cần biện pháp bảo vệ riêng: bảo vệ token, cookie và phiên; giới hạn quyền; phát hiện bất thường; thu hồi hoặc vô hiệu hóa trạng thái phù hợp.

## Những nhầm lẫn cần tránh

- **Dùng ID token gọi API:** sai mục đích và thường sai audience. API cần access token dành cho chính resource server.
- **Dùng access token làm bằng chứng đăng nhập cho giao diện:** access token có mục đích ủy quyền; định dạng và claim không nhất thiết cung cấp bằng chứng xác thực phù hợp cho RP.
- **Cho rằng có token là có phiên ứng dụng:** token có thể tồn tại mà ứng dụng chưa tạo phiên cục bộ, hoặc phiên đã bị kết thúc.
- **Cho rằng phiên ứng dụng còn hiệu lực thì mọi API đều được phép:** API vẫn phải xác minh access token, scope và quyền trên tài nguyên.
- **Cho rằng đăng xuất đồng nghĩa thu hồi mọi token:** kết thúc cookie/phiên cục bộ, kết thúc SSO và thu hồi token là các thao tác khác nhau.
- **Cho rằng mọi access token đều gắn với người dùng:** token từ Client Credentials có thể đại diện cho client hoặc dịch vụ.
- **Dùng email làm khóa định danh duy nhất:** nên liên kết danh tính bằng cặp issuer và subject (`iss`, `sub`) theo mô hình định danh của OP.

Các ranh giới này có hiệu lực với ứng dụng web, SPA, mobile và dịch vụ. Framework có thể hỗ trợ xử lý giao thức, nhưng mỗi thành phần vẫn phải sử dụng đúng loại credential và chịu trách nhiệm cho phiên hoặc tài nguyên mà nó quản lý.

## Tự kiểm tra

1. Vì sao ID token phù hợp để RP xác minh kết quả đăng nhập nhưng không phù hợp để gọi API?
2. Một access token có scope đọc dữ liệu hợp lệ. Vì sao resource server vẫn cần kiểm tra quyền trên workspace hoặc bản ghi cụ thể?
3. Người dùng đã đăng xuất khỏi ứng dụng web nhưng một access token bị sao chép vẫn chưa hết hạn. Điều gì đã kết thúc và điều gì có thể vẫn còn hiệu lực?
4. Trong Client Credentials, access token có thể đại diện cho ai hoặc thành phần nào nếu không có người dùng cuối?
5. Hãy phân biệt việc xóa cookie phiên, kết thúc phiên SSO tại OP và thu hồi refresh token.

Người học nắm vững chủ đề khi có thể xác định đúng loại credential cho từng thành phần, giải thích được vì sao xác thực, ủy quyền và quản lý phiên phải được kiểm tra riêng, đồng thời mô tả được cách kết thúc từng trạng thái khi đăng xuất hoặc xử lý sự cố.
