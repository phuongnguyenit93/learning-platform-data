# Refresh token và khả năng nhận access token mới

## Mục tiêu bài học

Sau bài học, người học có thể giải thích refresh token dùng để làm gì, mô tả cách client đổi refresh token lấy access token mới, phân biệt vòng đời của access token với refresh token và phiên đăng nhập, nhận biết refresh token rotation và phát hiện tái sử dụng, cũng như lựa chọn cách lưu trữ, thu hồi và xử lý lỗi an toàn cho ứng dụng web, mobile và dịch vụ.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module tập trung vào bảo mật định danh và quản lý quyền truy cập: phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cùng các biện pháp phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Vì sao cần refresh token?

Access token cho phép client gọi resource server trong phạm vi quyền và thời hạn được cấp. Vì access token là thông tin nhạy cảm, nhà cung cấp thường đặt thời hạn sử dụng tương đối ngắn để giới hạn khoảng thời gian token bị đánh cắp có thể bị lạm dụng.

Nếu access token hết hạn sau một khoảng thời gian ngắn, người dùng không nên phải đăng nhập và chấp thuận lại mỗi lần ứng dụng cần tiếp tục truy cập tài nguyên. **Refresh token** giải quyết vấn đề này: client gửi refresh token đến token endpoint của authorization server để xin access token mới theo grant đã được cấp.

Refresh token không phải token dùng để gọi API. Nó là thông tin xác thực được gửi đến authorization server, thường qua back-channel HTTPS, để tiếp tục một quyền đã được cấp trước đó. Resource server không nên nhận refresh token và client không được gửi nó trong header `Authorization` khi gọi API.

## Phân biệt access token, refresh token và ID token

| Loại token | Mục đích | Nơi gửi/được sử dụng | Vòng đời và lưu ý |
|---|---|---|---|
| Access token | Cấp quyền truy cập tài nguyên trong phạm vi và audience xác định. | Client gửi đến resource server/API theo cơ chế API yêu cầu. | Thường có thời hạn ngắn hơn refresh token. Có thể là JWT hoặc opaque token. |
| Refresh token | Xin access token mới theo grant đã được cấp. | Client gửi đến token endpoint của authorization server. | Có thể sống lâu hơn access token nhưng vẫn có thể hết hạn, bị thu hồi hoặc bị ràng buộc với client/thiết bị. Cần bảo vệ rất chặt. |
| ID token | Mang thông tin về kết quả xác thực người dùng trong OIDC. | Client nhận và xác minh theo quy tắc OIDC. | Không dùng để gọi API và không dùng thay refresh token. Làm mới access token không đồng nghĩa với việc ID token cũ được gia hạn. |

Access token và refresh token phục vụ hai vai trò khác nhau trong OAuth 2.0. ID token thuộc lớp xác thực OIDC. Việc một client nhận được refresh token không có nghĩa client được xác thực người dùng mới hoặc được phép mở rộng quyền đã cấp.

Refresh token thường là chuỗi opaque, nhưng định dạng cụ thể phụ thuộc authorization server. Client nên coi nó là bí mật ngay cả khi không thể giải mã hoặc đọc nội dung. Không dựa vào việc token có dạng JWT hay chuỗi ngẫu nhiên để quyết định mức độ nhạy cảm.

## Luồng đổi refresh token lấy access token mới

Sau khi người dùng đăng nhập và cấp quyền, authorization server có thể phát hành access token cùng refresh token. Khi access token hết hạn hoặc gần hết hạn, client thực hiện refresh grant tại token endpoint.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>API: Gọi API bằng access token
    API-->>C: Token hết hạn (ví dụ HTTP 401)
    C->>AS: POST token endpoint với grant_type=refresh_token
    AS->>AS: Kiểm tra refresh token, client và grant
    AS-->>C: Access token mới, có thể kèm refresh token mới
    C->>C: Cập nhật token được lưu
    C->>API: Gọi lại API bằng access token mới
    API-->>C: Trả tài nguyên nếu token hợp lệ
```

Các bước điển hình:

1. **Nhận token ban đầu.** Sau Authorization Code Flow hoặc grant phù hợp, client nhận access token. Authorization server có thể cấp thêm refresh token tùy chính sách, loại client, scope, consent và cấu hình provider.
2. **Theo dõi access token.** Client biết thời hạn token qua trường `expires_in` trong phản hồi token hoặc thông tin thời hạn do hệ thống quản lý. Nếu access token là JWT, claim `exp` có thể cung cấp thời điểm hết hạn, nhưng client vẫn phải tuân theo hợp đồng của authorization server và API.
3. **Gửi yêu cầu refresh.** Client gửi `grant_type=refresh_token` cùng refresh token đến token endpoint qua HTTPS. Confidential client xác thực theo phương thức đã đăng ký; public client không gửi client secret nhúng trong ứng dụng.
4. **Authorization server kiểm tra.** Server kiểm tra token có tồn tại, còn hiệu lực, chưa bị thu hồi, thuộc grant phù hợp và được dùng bởi client đúng theo chính sách. Server có thể kiểm tra thêm sender constraint, scope hoặc resource được phép.
5. **Nhận phản hồi.** Nếu hợp lệ, server phát hành access token mới và có thể phát hành refresh token mới. Client phải tuân theo quy tắc thay thế token nếu server thực hiện rotation.
6. **Cập nhật và tiếp tục.** Client lưu access token mới và refresh token mới nếu được cấp, sau đó gọi lại API bằng access token mới. Không gửi refresh token đến resource server.

## Cấu trúc yêu cầu và phản hồi

Yêu cầu refresh token thường dùng `application/x-www-form-urlencoded`:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_VALUE
```

Header `Authorization` trong ví dụ chỉ áp dụng cho confidential client đã đăng ký phương thức `client_secret_basic`; giá trị minh họa không phải thông tin xác thực thực. Public client không có client secret để gửi. Tùy cấu hình, client có thể cần gửi thêm `scope` để yêu cầu phạm vi hẹp hơn hoặc thông tin về resource theo cơ chế provider hỗ trợ.

Phản hồi thành công có thể có dạng:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "NEW_REFRESH_TOKEN",
  "scope": "calendar.read"
}
```

Các trường trong ví dụ là dữ liệu giả định. `expires_in` cho biết thời hạn access token theo giây. `scope` phản ánh phạm vi được cấp nếu server trả trường này. `refresh_token` mới có thể xuất hiện khi authorization server áp dụng rotation hoặc chính sách cấp lại token.

Theo OAuth 2.0, nếu server phát hành refresh token mới trong phản hồi refresh, client phải bỏ refresh token cũ và thay bằng token mới. Nếu phản hồi không có `refresh_token` mới, client tiếp tục dùng token cũ theo chính sách server; không tự xóa hoặc tự tạo token mới. Cần đọc chính xác hợp đồng của provider và xử lý trường hợp phản hồi thành công nhưng không có token mới.

## Quyền được cấp khi refresh

Refresh token đại diện cho một grant đã được authorization server cấp. Nó không phải cách để client tự mở rộng quyền. Client chỉ có thể yêu cầu phạm vi phù hợp với grant ban đầu và chính sách của server.

- Nếu client không gửi `scope` trong yêu cầu refresh, server thường áp dụng phạm vi gắn với refresh token/grant theo quy tắc OAuth và chính sách provider.
- Nếu client gửi `scope`, phạm vi yêu cầu phải nằm trong phạm vi đã được resource owner cấp trước đó. Client có thể yêu cầu phạm vi hẹp hơn khi chỉ còn cần một phần quyền.
- Client không được dùng refresh token để tự thêm scope mới hoặc xin quyền vượt quá consent ban đầu. Muốn có quyền mới, thường cần một luồng authorization mới và consent phù hợp.
- Một số hệ thống gắn token với resource hoặc audience cụ thể. Khi refresh, client phải tuân theo ràng buộc resource và chính sách phát hành token của provider.

Ví dụ: người dùng đã cấp `calendar.read` và `profile`. Sau đó tính năng lịch không còn cần thông tin hồ sơ. Client có thể tiếp tục sử dụng phạm vi hẹp hơn nếu provider hỗ trợ. Client không thể thêm `calendar.write` chỉ bằng cách gửi scope đó trong yêu cầu refresh.

## Khi nào authorization server cấp refresh token?

OAuth 2.0 không bắt buộc mọi lần cấp access token đều phải có refresh token. Authorization server quyết định dựa trên loại client, grant, chính sách bảo mật, consent, yêu cầu truy cập dài hạn và khả năng của provider.

Với ứng dụng có người dùng, refresh token thường được cấp trong một Authorization Code Flow khi provider cho phép và client yêu cầu quyền truy cập kéo dài. Trong OIDC, scope `offline_access` được dùng để yêu cầu quyền nhận refresh token nhằm truy cập khi người dùng không tương tác; OpenID Provider có thể yêu cầu consent rõ ràng hoặc áp dụng điều kiện riêng theo OIDC và chính sách của họ. Gửi `offline_access` không đảm bảo chắc chắn provider sẽ cấp refresh token.

Với public client như SPA hoặc mobile, authorization server cần áp dụng biện pháp giảm rủi ro nếu cấp refresh token. Những biện pháp thường dùng gồm refresh token rotation hoặc sender-constrained refresh token, thời hạn tuyệt đối và thời hạn không hoạt động, giới hạn scope/resource, cùng khả năng thu hồi. Không nên cấp refresh token dài hạn cho mọi client chỉ để tránh yêu cầu người dùng đăng nhập lại.

## Refresh token rotation

**Refresh token rotation** là cơ chế mỗi lần refresh thành công, authorization server phát hành refresh token mới và vô hiệu hóa token cũ. Client phải thay token cũ bằng token mới ngay sau khi nhận phản hồi.

Ví dụ:

```text
Trước lần refresh:
  Client giữ RT-1
  Server chấp nhận RT-1

Client gửi RT-1 đến token endpoint

Sau lần refresh thành công:
  Server phát hành AT-2 và RT-2
  Server vô hiệu hóa RT-1
  Client lưu AT-2 và RT-2, xóa RT-1
```

Rotation làm giảm giá trị của refresh token bị đánh cắp: sau khi token hợp lệ được sử dụng, bản cũ không còn dùng được. Nếu kẻ tấn công và client thật cùng cố dùng một refresh token, authorization server có thể phát hiện việc tái sử dụng token cũ. Tùy cách triển khai, server có thể thu hồi toàn bộ nhóm token hoặc grant liên quan và yêu cầu người dùng xác thực lại.

Rotation cần được thực hiện như một thao tác cập nhật nguyên tử ở phía client. Nếu client nhận token mới nhưng vẫn lưu token cũ, lần refresh tiếp theo có thể thất bại. Nếu client xóa token cũ trước khi lưu token mới và ứng dụng gặp sự cố giữa chừng, người dùng có thể phải đăng nhập lại. Vì vậy, cần ghi token mới thành công rồi mới loại bỏ bản cũ theo cơ chế lưu trữ an toàn, đồng thời tránh để nhiều tiến trình refresh cùng một token một cách không kiểm soát.

## Phát hiện refresh token bị tái sử dụng

Khi rotation được bật, việc một refresh token cũ bị gửi lại sau khi đã được thay thế có thể là dấu hiệu token bị sao chép. Ví dụ, client thật đã dùng RT-1 để nhận RT-2; sau đó một bên khác dùng lại RT-1. Authorization server không thể luôn biết bên nào là hợp lệ, nên chính sách an toàn có thể thu hồi cả token family gắn với grant đó.

Điều này tạo ra một đánh đổi: một lỗi đồng bộ ở client có thể trông giống hành vi đánh cắp token. Ứng dụng cần:

- Đảm bảo chỉ một luồng refresh đang hoạt động cho cùng một token hoặc cùng một phiên.
- Đồng bộ việc cập nhật refresh token khi có nhiều tab, tiến trình, worker hoặc thiết bị dùng chung trạng thái.
- Không tự động retry vô hạn với refresh token vừa bị từ chối.
- Khi nhận lỗi cho biết refresh token không còn hợp lệ, kết thúc phiên liên quan theo chính sách, xóa thông tin xác thực cũ và yêu cầu đăng nhập lại nếu cần.
- Ghi nhận sự kiện bất thường mà không ghi giá trị token vào log.

Với ứng dụng nhiều tab hoặc nhiều instance, có thể cần cơ chế khóa hoặc điều phối để một lần refresh hoàn tất và cập nhật token mới trước khi tiến trình khác sử dụng. Thiết kế đồng bộ cần tính đến timeout và lỗi mạng: client không luôn biết server đã xử lý refresh hay chưa khi kết nối bị ngắt giữa chừng. Trong trường hợp kết quả không rõ, không nên tùy tiện gửi lại token cũ nhiều lần; cần theo chính sách phục hồi của provider và có thể yêu cầu người dùng đăng nhập lại.

## Thời hạn và vòng đời refresh token

Refresh token có thể tồn tại lâu hơn access token, nhưng không phải bí mật vĩnh viễn. Authorization server có thể áp dụng nhiều giới hạn:

- **Absolute lifetime:** thời điểm hết hạn cố định kể từ khi token hoặc grant được tạo.
- **Idle lifetime:** hết hạn nếu token không được sử dụng trong một khoảng thời gian.
- **Rotation:** token cũ hết hiệu lực sau khi được thay bằng token mới.
- **Grant/session policy:** token bị thu hồi khi người dùng thu hồi consent, quản trị viên vô hiệu hóa tài khoản hoặc phiên đăng nhập bị chấm dứt theo chính sách.
- **Risk-based revocation:** token bị vô hiệu hóa khi phát hiện hành vi bất thường hoặc sự cố bảo mật.

Việc refresh thành công không nhất thiết kéo dài phiên đăng nhập tại OpenID Provider, không đảm bảo gia hạn ID token và cũng không có nghĩa người dùng vẫn đang tương tác. Refresh token chỉ cho phép tiếp tục quyền đã được cấp theo điều kiện server đặt ra. Ứng dụng cần phân biệt thời hạn token, thời hạn phiên cục bộ và trạng thái đăng nhập tại provider.

## Lưu trữ và bảo vệ refresh token

Refresh token có thể cho phép nhận access token mới trong thời gian dài, vì vậy nếu bị đánh cắp nó có thể nguy hiểm hơn một access token ngắn hạn. Cách lưu phụ thuộc loại ứng dụng và mô hình đe dọa:

| Loại ứng dụng | Cách bảo vệ thường dùng | Rủi ro cần xử lý |
|---|---|---|
| Web có backend/BFF | Giữ refresh token ở phía máy chủ trong kho lưu trữ được kiểm soát; trình duyệt chỉ giữ cookie phiên an toàn. | Lộ token qua log, backup, quyền truy cập máy chủ hoặc endpoint BFF bị lạm dụng; cần chống CSRF và quản lý phiên. |
| SPA | Hạn chế lưu refresh token trong môi trường JavaScript; nếu provider cho phép, cân nhắc BFF. Nếu SPA trực tiếp giữ token, cần rotation hoặc sender constraint và thời hạn phù hợp. | XSS hoặc mã JavaScript bên thứ ba có thể lấy token; local storage tồn tại lâu và có thể bị đọc bởi script cùng origin. |
| Mobile | Lưu trong vùng lưu trữ bảo mật của hệ điều hành khi có thể, giới hạn quyền truy cập và bảo vệ thiết bị. | Thiết bị bị root/jailbreak, backup không an toàn, debug, log hoặc thiết bị dùng chung có thể làm lộ token. |
| Dịch vụ nền | Lưu trong secret manager hoặc kho credential của workload; giới hạn quyền theo service identity. | Lộ qua cấu hình, image, biến môi trường bị ghi log, quyền workload quá rộng hoặc pipeline triển khai. |

Các nguyên tắc chung:

- Chỉ gửi refresh token đến token endpoint của issuer đã tin cậy qua HTTPS.
- Không đặt refresh token trong URL, query string, fragment, cookie không phù hợp hoặc dữ liệu phân tích.
- Không ghi token vào log, crash report, telemetry, ảnh chụp lỗi hay thông báo hỗ trợ.
- Mã hóa dữ liệu lưu trữ khi phù hợp và giới hạn thành phần có thể đọc token.
- Không dùng chung refresh token giữa nhiều client hoặc môi trường nếu provider không thiết kế rõ ràng cho việc đó.
- Khi đăng xuất hoặc ngắt kết nối, xóa token phía client và gọi cơ chế thu hồi phù hợp nếu cần.

Mã hóa token ở nơi lưu trữ không giải quyết được mọi rủi ro: ứng dụng vẫn phải giải mã để sử dụng, vì vậy kiểm soát quyền truy cập, XSS, tiến trình, thiết bị và log vẫn rất quan trọng.

## Thu hồi refresh token và đăng xuất

Người dùng hoặc quản trị viên có thể cần chấm dứt quyền truy cập của ứng dụng. OAuth 2.0 Token Revocation (RFC 7009) định nghĩa endpoint để client yêu cầu authorization server thu hồi token. Provider có thể hỗ trợ thu hồi refresh token, access token hoặc các token liên quan theo chính sách.

Khi người dùng ngắt kết nối một ứng dụng, quy trình thường gồm:

1. Dừng các yêu cầu API mới bằng thông tin xác thực của kết nối đó.
2. Gửi refresh token đến revocation endpoint nếu provider hỗ trợ và client có đủ thông tin để thực hiện.
3. Xóa refresh token, access token và dữ liệu phiên/token liên quan khỏi kho lưu trữ của client.
4. Xóa hoặc kết thúc phiên ứng dụng theo yêu cầu người dùng.
5. Cập nhật trạng thái kết nối để ứng dụng không tiếp tục thử refresh bằng token đã thu hồi.

Thu hồi refresh token có thể ngăn client lấy access token mới, nhưng không phải lúc nào cũng làm access token đang còn hiệu lực biến mất ngay lập tức. Nếu resource server xác minh JWT hoàn toàn cục bộ, token có thể tiếp tục được chấp nhận đến khi hết hạn trừ khi có cơ chế thu hồi hoặc kiểm tra trạng thái bổ sung. Vì vậy, hệ thống cần thời hạn access token hợp lý và chiến lược thu hồi phù hợp với yêu cầu bảo mật.

Đăng xuất khỏi ứng dụng cũng không tự động đồng nghĩa với việc đăng xuất khỏi OpenID Provider hoặc thu hồi mọi grant. Ứng dụng cần giải thích và triển khai rõ sự khác nhau giữa xóa phiên cục bộ, kết thúc phiên tại provider và thu hồi quyền truy cập.

## Xử lý lỗi khi refresh

Token endpoint có thể trả lỗi vì refresh token hết hạn, bị thu hồi, không hợp lệ, không thuộc client, không còn phù hợp với grant hoặc do client xác thực thất bại. Một số lỗi thường gặp:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `invalid_grant` | Refresh token không hợp lệ, hết hạn, bị thu hồi, không khớp grant/client hoặc không thể dùng trong giao dịch hiện tại. | Không retry vô hạn. Xóa hoặc đánh dấu token không còn dùng được theo chính sách, kiểm tra trạng thái và yêu cầu đăng nhập lại khi cần. |
| `invalid_client` | Xác thực client thất bại hoặc thông tin client không hợp lệ. | Kiểm tra phương thức xác thực và cấu hình client ở phía tin cậy; không ghi secret vào log. |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc vượt phạm vi đã cấp. | Dùng scope được cấp ban đầu hoặc yêu cầu quyền mới qua authorization flow phù hợp. |
| `temporarily_unavailable` hoặc lỗi mạng | Provider hoặc kết nối tạm thời không sẵn sàng. | Áp dụng retry có giới hạn, backoff và jitter; không để nhiều tiến trình refresh đồng thời. Xác định kết quả giao dịch trước khi thử lại token cũ. |

Không phải mọi lỗi HTTP 401 từ API đều có nghĩa access token đã hết hạn. API có thể từ chối do audience sai, scope thiếu, token bị thu hồi hoặc chính sách truy cập. Client cần phân tích mã lỗi và thông tin phản hồi theo hợp đồng API; không tự động refresh trong mọi trường hợp vì có thể che giấu lỗi cấu hình hoặc tạo vòng lặp request.

Nếu refresh token không còn hợp lệ, trải nghiệm an toàn thường là kết thúc phiên cần thiết và đưa người dùng trở lại luồng đăng nhập. Không nên cố khôi phục bằng cách giảm kiểm tra, chấp nhận token cũ hoặc xin quyền rộng hơn.

## Ví dụ: ứng dụng đọc lịch hoạt động lâu dài

Người dùng kết nối ứng dụng lịch với tài khoản của nhà cung cấp. Ứng dụng yêu cầu scope đọc lịch và, nếu provider hỗ trợ cùng người dùng chấp thuận, quyền truy cập ngoại tuyến để nhận refresh token. Sau Authorization Code Flow với PKCE, backend nhận access token ngắn hạn và refresh token.

Khi access token hết hạn, backend gửi refresh token đến token endpoint. Provider kiểm tra token và cấp access token mới cùng refresh token thay thế. Backend cập nhật kho token một cách nguyên tử rồi dùng access token mới gọi API lịch. Trình duyệt chỉ giữ cookie phiên của ứng dụng, không nhận refresh token.

Sau một thời gian, người dùng vào trang quản lý kết nối và thu hồi quyền ứng dụng. Backend ngừng sử dụng token, gọi revocation endpoint nếu có, xóa token đã lưu và đánh dấu kết nối đã ngắt. Nếu một refresh token cũ bị sử dụng lại sau rotation, provider có thể thu hồi nhóm token liên quan; ứng dụng ghi nhận sự kiện và yêu cầu người dùng xác thực lại.

## Những hiểu lầm thường gặp

**“Refresh token là access token có thời hạn dài.”** Không đúng. Refresh token được gửi đến authorization server để xin access token mới; resource server không dùng refresh token để cho phép truy cập tài nguyên.

**“Có refresh token thì người dùng sẽ không bao giờ phải đăng nhập lại.”** Không đúng. Token có thể hết hạn, bị thu hồi, bị phát hiện tái sử dụng hoặc bị vô hiệu hóa theo chính sách tài khoản và provider.

**“Refresh token rotation chỉ cần bật ở server.”** Không đúng. Client phải thay token cũ bằng token mới chính xác, đồng bộ các tiến trình và xử lý trường hợp phản hồi bị mất. Nếu client dùng lại token cũ, server có thể coi đó là dấu hiệu bị đánh cắp.

**“Refresh thành công nghĩa là consent được mở rộng.”** Không đúng. Refresh tiếp tục grant hiện có. Muốn có scope mới, client thường phải chạy lại authorization flow và nhận consent phù hợp.

**“Thu hồi refresh token làm mọi access token lập tức vô hiệu.”** Không thể mặc định như vậy. Hiệu lực access token đang tồn tại phụ thuộc cách resource server xác minh token và cơ chế thu hồi được triển khai.

## Tự kiểm tra

1. Vì sao access token thường có thời hạn ngắn trong khi refresh token có thể sống lâu hơn?
2. Refresh token được gửi đến thành phần nào? Vì sao không được gửi nó đến resource server?
3. Nếu authorization server trả refresh token mới, client phải xử lý token cũ như thế nào?
4. Refresh token rotation giúp phát hiện việc đánh cắp và tái sử dụng token ra sao?
5. Vì sao nhiều tab hoặc tiến trình cùng refresh một token có thể gây lỗi?
6. Thu hồi refresh token có đảm bảo access token đã phát hành bị vô hiệu ngay lập tức không? Vì sao?
7. Ứng dụng web có backend, SPA và mobile nên lưu refresh token ở đâu và cần bảo vệ điều gì?

Khi thiết kế cơ chế refresh, hãy xác định ai được phép giữ refresh token, token gắn với grant và issuer nào, thời hạn và cơ chế rotation ra sao, cách đồng bộ cập nhật token, và điều gì xảy ra khi token hết hạn hoặc bị thu hồi. Một luồng refresh an toàn phải bảo vệ refresh token như thông tin xác thực có giá trị cao, đồng thời cho phép ứng dụng kết thúc phiên và yêu cầu người dùng xác thực lại khi không thể tiếp tục tin cậy token.
