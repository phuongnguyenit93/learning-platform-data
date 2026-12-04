# Step-up authentication và mức xác thực

Một phiên đăng nhập thông thường không phải lúc nào cũng đủ mạnh cho mọi hành động. Người dùng có thể chỉ cần đăng nhập bằng một phương thức thuận tiện để xem nội dung, nhưng khi đổi thông tin bảo mật, tải dữ liệu nhạy cảm, phê duyệt thanh toán hoặc cấp quyền cho ứng dụng khác, hệ thống có thể yêu cầu xác thực mạnh hơn hoặc xác thực lại gần thời điểm thực hiện hành động. Cách yêu cầu bổ sung đó thường được gọi là **step-up authentication**.

Trong OAuth 2.0 và OpenID Connect (OIDC), step-up cần được phối hợp giữa client, OpenID Provider (OP)/authorization server (AS) và resource server. Client khởi tạo yêu cầu xác thực với mức hoặc thời điểm xác thực mong muốn; OP thực hiện chính sách phù hợp; client và API kiểm tra kết quả được trả về trước khi cho phép hành động nhạy cảm. Các cơ chế này áp dụng cho ứng dụng web, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Step-up authentication giải quyết vấn đề gì?

Step-up là yêu cầu người dùng chứng minh danh tính ở mức phù hợp hơn với rủi ro của một hành động cụ thể. Nó thường được thực hiện khi người dùng đã có phiên ứng dụng nhưng chính sách yêu cầu một bằng chứng xác thực bổ sung hoặc mới hơn.

Ví dụ:

- Người dùng đã đăng nhập và có thể xem số dư, nhưng phải xác thực lại bằng passkey hoặc yếu tố thứ hai trước khi chuyển tiền.
- Nhân viên truy cập hệ thống nội bộ bằng phiên thông thường, nhưng cần mức xác thực cao hơn để xuất dữ liệu khách hàng.
- Quản trị viên đang có phiên làm việc, nhưng cần xác thực gần đây trước khi thêm một phương thức đăng nhập mới hoặc thay đổi cấu hình bảo mật.
- Một phiên đăng nhập từ thiết bị hoặc vị trí có rủi ro cao cần kiểm tra bổ sung trước khi tiếp tục thao tác nhạy cảm.

Step-up không nhất thiết có nghĩa là tạo một tài khoản hoặc phiên hoàn toàn mới. Ứng dụng có thể giữ phiên hiện tại nhưng chỉ đánh dấu một giao dịch hoặc một khoảng thời gian là đã đáp ứng mức xác thực cao hơn. Phạm vi hiệu lực của kết quả step-up cần được quy định rõ: cho một hành động, một nhóm hành động, một phiên hoặc một thời hạn ngắn.

## 2. Phân biệt xác thực, quyền truy cập và mức xác thực

Ba câu hỏi khác nhau thường bị trộn lẫn:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người dùng là ai và đã chứng minh danh tính bằng cách nào? | Đăng nhập bằng mật khẩu và yếu tố thứ hai. |
| **Authorization** | Người dùng/client có được phép thực hiện hành động này không? | Người dùng có quyền `payments.approve` hay không? |
| **Authentication assurance/context** | Bằng chứng xác thực mạnh đến đâu và được thực hiện khi nào? | Phiên được xác thực bằng phương thức chống phishing cách đây vài phút. |

Một người dùng có thể được xác thực đúng nhưng vẫn không có quyền phê duyệt thanh toán. Ngược lại, một tài khoản có vai trò quản trị không nên tự động được phép thực hiện mọi thao tác nhạy cảm nếu phiên hiện tại không đáp ứng mức xác thực mà chính sách yêu cầu.

Step-up chỉ bổ sung bằng chứng xác thực. Sau khi step-up thành công, ứng dụng vẫn phải kiểm tra quyền nghiệp vụ, trạng thái tài khoản, giới hạn giao dịch và các quy tắc authorization khác.

## 3. Mức xác thực và chính sách dựa trên rủi ro

Mức xác thực (assurance level) mô tả độ tin cậy của quá trình chứng minh danh tính. Một chính sách có thể xem xét số lượng yếu tố, độ mạnh của yếu tố, khả năng chống phishing, cách bảo vệ thiết bị, việc xác minh người dùng hiện diện và thời điểm xác thực gần nhất.

Một số hệ thống dùng các mức như thấp, tiêu chuẩn và cao; một số tham chiếu các khái niệm AAL của NIST SP 800-63B. AAL1, AAL2 và AAL3 có định nghĩa và yêu cầu riêng trong bộ hướng dẫn NIST. **Không được tự động coi một giá trị `acr` của OIDC là AAL1, AAL2 hoặc AAL3** nếu OP và ứng dụng chưa có quy tắc ánh xạ được thống nhất, kiểm chứng và ghi nhận.

Ví dụ ma trận chính sách:

| Hành động | Mức xác thực có thể yêu cầu | Kiểm tra bổ sung |
| --- | --- | --- |
| Xem nội dung thông thường | Phiên đăng nhập hợp lệ | Kiểm tra quyền đọc tài nguyên. |
| Xem dữ liệu cá nhân nhạy cảm | Xác thực gần đây hoặc yếu tố bổ sung | Kiểm tra quyền và mục đích truy cập. |
| Thay đổi email/số điện thoại khôi phục | Xác thực mạnh, gần thời điểm thao tác | Thông báo đến kênh liên hệ cũ và kiểm tra chống chiếm tài khoản. |
| Thêm/xóa phương thức MFA | Xác thực mạnh và xác nhận thao tác | Kiểm tra thiết bị, lịch sử và cảnh báo rủi ro. |
| Phê duyệt thanh toán lớn | Mức xác thực cao theo chính sách giao dịch | Xác nhận nội dung, số tiền và người nhận; có thể yêu cầu phê duyệt độc lập. |
| Thay đổi cấu hình tenant | Xác thực mạnh, gần thời điểm thao tác | Kiểm tra vai trò quản trị và ghi audit log. |

Mức yêu cầu phải dựa trên đánh giá rủi ro của tổ chức. Không phải mọi hành động đều cần step-up; yêu cầu quá thường xuyên làm người dùng mệt mỏi và có thể khiến họ chấp thuận theo thói quen. Chính sách nên nêu rõ hành động nào cần step-up, bằng chứng nào được chấp nhận và thời hạn hiệu lực.

## 4. Các claim OIDC mô tả ngữ cảnh xác thực

OIDC cung cấp một số claim có thể giúp client hiểu cách và thời điểm người dùng được xác thực. Chúng chỉ có ý nghĩa sau khi ID Token đã được xác minh đầy đủ.

| Claim | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `acr` | Authentication Context Class Reference, mô tả lớp/ngữ cảnh xác thực mà OP gắn với phiên hoặc lần xác thực. | So sánh với các giá trị mà OP và ứng dụng đã thống nhất; không tự diễn giải chuỗi lạ. |
| `amr` | Authentication Methods References, mô tả các phương thức xác thực đã được dùng. | Có thể hỗ trợ kiểm tra phương thức, nhưng ý nghĩa và mức bảo đảm cần dựa vào hợp đồng của OP. |
| `auth_time` | Thời điểm người dùng được xác thực gần nhất, tính bằng Unix time. | Kiểm tra xác thực có đủ mới cho hành động hay không. |
| `sub` | Định danh subject do issuer cấp. | Liên kết phiên với đúng danh tính đã xác minh. |
| `iss`, `aud`, `exp`, `iat` | Issuer, audience, thời điểm hết hạn và thời điểm phát hành token. | Kiểm tra token có được phát hành bởi OP tin cậy, dành cho client và còn hiệu lực hay không. |

Ví dụ ID Token đã xác minh có thể chứa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796385600,
  "auth_time": 1796381940,
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
```

Các giá trị `acr` trong ví dụ là quy ước riêng của OP minh họa, không phải tên mức chuẩn dùng chung. `amr` cũng không nên được diễn giải bằng suy đoán: cùng một chuỗi có thể được các OP sử dụng trong những chính sách khác nhau. Client cần biết OP định nghĩa phương thức đó ra sao và mức đảm bảo nào được gắn với nó.

### `acr` và `amr` không thay thế việc xác minh token

Không tin các claim này nếu chữ ký, issuer, audience, thời hạn hoặc các kiểm tra OIDC khác chưa đạt. Không lấy `acr` từ query string hoặc dữ liệu do trình duyệt gửi lên để kết luận người dùng đã step-up. Ứng dụng cần dùng giá trị trong token đã xác minh hoặc một kết quả xác thực đáng tin cậy từ OP.

Nếu OP không trả `acr`, `amr` hoặc `auth_time` theo hợp đồng đã thống nhất, ứng dụng không được tự suy ra mức xác thực từ việc người dùng vừa quay lại callback. Hãy coi kết quả là chưa đủ bằng chứng và xử lý theo chính sách.

## 5. Yêu cầu xác thực mới hoặc mạnh hơn bằng OIDC

OIDC Authorization Request có một số tham số hỗ trợ yêu cầu OP thực hiện xác thực phù hợp với chính sách của client:

| Tham số | Mục đích | Lưu ý |
| --- | --- | --- |
| `max_age` | Yêu cầu thời gian tối đa kể từ lần xác thực gần nhất, tính bằng giây. | Nếu lần xác thực cũ hơn giá trị này, OP phải thực hiện lại xác thực theo OIDC; kết quả ID Token có `auth_time`. |
| `prompt=login` | Yêu cầu OP thực hiện xác thực người dùng thay vì chỉ dựa vào phiên đăng nhập hiện có. | Không tự nó bảo đảm yếu tố hoặc mức assurance cao hơn. |
| `acr_values` | Gửi các giá trị ACR mà client mong muốn, theo quy ước đã thống nhất với OP. | Đây là yêu cầu/ngữ cảnh; client vẫn phải kiểm tra ACR thực tế được trả về. |
| `claims` | Yêu cầu các claim cụ thể trong ID Token hoặc UserInfo; có thể đánh dấu claim như `acr` là essential theo quy tắc OIDC. | Cần hỗ trợ từ OP và cấu trúc request đúng chuẩn. |

Ví dụ yêu cầu xác thực gần đây và một lớp assurance do OP định nghĩa:

```http
GET /authorize?
  response_type=code&
  client_id=web-client-42&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<pkce-challenge>&
  code_challenge_method=S256&
  max_age=300&
  acr_values=urn%3Aexample%3Aassurance%3Ahigh
```

Đây là ví dụ rút gọn; request thực tế cần URL-encode đúng và dùng state, nonce, PKCE được tạo riêng cho giao dịch. Giá trị `urn:example:assurance:high` chỉ là ví dụ về ACR tùy chỉnh. Client và OP phải thống nhất ý nghĩa của nó trước khi sử dụng.

`prompt=login` có thể được dùng khi client cần OP yêu cầu người dùng xác thực lại. Tuy nhiên, một lần nhập lại mật khẩu chưa chắc đáp ứng chính sách yêu cầu MFA hoặc phương thức chống phishing. Muốn yêu cầu mức mạnh hơn, client cần gửi ACR phù hợp và kiểm tra kết quả thực tế.

## 6. Quy trình step-up trong một ứng dụng

Một quy trình tổng quát có thể diễn ra như sau:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Ứng dụng
    participant OP as OpenID Provider
    participant API as Resource server
    U->>App: Yêu cầu hành động nhạy cảm
    App->>App: Kiểm tra phiên và chính sách assurance
    App->>U: Yêu cầu xác thực bổ sung
    App->>OP: Authorization request với max_age/acr_values
    OP->>U: Xác thực lại hoặc thực hiện MFA
    U-->>OP: Hoàn tất xác thực
    OP-->>App: Authorization response
    App->>OP: Đổi code bằng PKCE verifier
    OP-->>App: Token response / ID Token mới
    App->>App: Xác minh token, auth_time, acr và nonce
    App->>API: Gọi API với access token và ngữ cảnh phù hợp
    API->>API: Kiểm tra quyền và mức assurance được tin cậy
    API-->>App: Cho phép hoặc từ chối hành động
    App-->>U: Trả kết quả
```

Các bước cần thực hiện:

1. Người dùng yêu cầu hành động nhạy cảm.
2. Ứng dụng xác định mức xác thực tối thiểu và độ mới cần thiết theo chính sách.
3. Nếu phiên hiện tại chưa đáp ứng, client tạo giao dịch OIDC mới với `state`, `nonce` và PKCE riêng; yêu cầu `max_age`, `acr_values` hoặc `prompt` phù hợp.
4. OP xác thực người dùng theo khả năng và chính sách của mình.
5. Client đổi authorization code, xác minh ID Token mới và kiểm tra `auth_time`, `acr`, `amr` theo hợp đồng.
6. Ứng dụng gắn kết quả step-up với đúng người dùng, phiên và hành động đang chờ.
7. Resource server hoặc backend kiểm tra quyền nghiệp vụ và bằng chứng assurance trước khi thực hiện hành động.
8. Kết quả step-up hết hiệu lực theo thời hạn hoặc phạm vi đã quy định.

Không được thực hiện hành động nhạy cảm trước khi kiểm tra step-up thành công. Nếu người dùng hủy, OP từ chối hoặc ACR trả về thấp hơn yêu cầu, ứng dụng phải giữ hành động ở trạng thái chưa thực hiện.

## 7. Step-up không phải chỉ là refresh token

Refresh token dùng để xin access token mới mà không yêu cầu người dùng thực hiện lại toàn bộ tương tác đăng nhập trong những điều kiện được AS cho phép. Refresh thành công không chứng minh rằng người dùng vừa xác thực lại hoặc đã sử dụng yếu tố mạnh hơn.

Vì vậy:

- Không coi access token mới sau refresh là bằng chứng step-up.
- Không tự cập nhật `auth_time` trong ứng dụng khi refresh token được dùng.
- Không suy ra `acr` cao hơn chỉ vì token có thời điểm phát hành mới.
- Nếu cần xác thực mới, hãy khởi tạo authorization request phù hợp và kiểm tra kết quả từ OP.

Một số OP có thể áp dụng chính sách riêng khi refresh, nhưng client chỉ được dựa vào assurance claim hoặc phản hồi mà OP cam kết theo giao thức/tài liệu tích hợp. Thời điểm phát hành token (`iat`) không giống thời điểm người dùng xác thực (`auth_time`).

## 8. Ràng buộc step-up với hành động nhạy cảm

Một lỗi thiết kế là xác thực step-up thành công rồi để trạng thái “đã xác thực mạnh” có hiệu lực vô thời hạn cho mọi hành động. Kẻ tấn công chiếm được phiên sau đó có thể tận dụng kết quả cũ.

Ứng dụng nên xác định rõ:

- **Chủ thể:** step-up được thực hiện cho tài khoản nào.
- **Phiên:** kết quả gắn với phiên hoặc thiết bị nào.
- **Mục đích:** thao tác nào được phép dùng kết quả đó.
- **Thời hạn:** kết quả còn mới trong bao lâu.
- **Ngữ cảnh giao dịch:** số tiền, người nhận hoặc tài nguyên nào đã được xác nhận nếu có.
- **Mức yêu cầu:** ACR hoặc chính sách nội bộ nào cần đạt.

Ví dụ, người dùng xác thực mạnh để thêm tài khoản nhận tiền. Kết quả đó không nên tự động cho phép thay đổi email khôi phục hoặc phê duyệt một khoản thanh toán khác. Với giao dịch tài chính, có thể cần xác nhận nội dung giao dịch ngay trong bước xác thực hoặc qua cơ chế ký giao dịch riêng; xác thực người dùng đơn thuần không nhất thiết chứng minh họ đã đồng ý với mọi chi tiết của giao dịch.

Khi dùng một session assurance flag ở backend, flag cần được lưu phía máy chủ, gắn với session ID và user ID, có TTL ngắn và được tiêu thụ hoặc giới hạn theo mục đích. Không nhận cờ như `mfa=true` từ client hoặc query parameter.

## 9. Kiểm tra assurance ở resource server

Nếu API cần tự quyết định có chấp nhận một hành động nhạy cảm hay không, API cần nhận bằng chứng assurance đáng tin cậy trong ngữ cảnh được thiết kế cho API. Tùy kiến trúc, điều này có thể là claim được OP phát hành trong access token, kết quả introspection, hoặc trạng thái phiên do backend tin cậy quản lý.

Không gửi ID Token đến API thay cho access token. ID Token có audience dành cho OIDC client; API phải xác minh access token dành cho chính resource server. Nếu `acr` chỉ có trong ID Token, backend có thể dùng nó để cập nhật trạng thái phiên sau khi xác minh, nhưng phải có cơ chế an toàn để API nhận biết trạng thái đó mà không coi ID Token là access token.

Resource server nên kiểm tra:

- Token hợp lệ: chữ ký hoặc introspection, issuer, audience, thời hạn và các điều kiện token liên quan.
- Chủ thể đúng: subject trong token hoặc ngữ cảnh đã xác minh khớp tài khoản đang thực hiện hành động.
- Assurance đạt yêu cầu: giá trị ACR hoặc bằng chứng phiên tương ứng với chính sách đã thống nhất.
- Xác thực đủ mới: `auth_time` hoặc trạng thái step-up chưa vượt TTL.
- Authorization nghiệp vụ: người dùng có quyền thực hiện hành động và tài nguyên thuộc phạm vi được phép.

Nếu API không thể xác minh assurance context hoặc không biết cách diễn giải ACR, nó nên từ chối hành động yêu cầu mức cao và trả lỗi có thể xử lý, thay vì mặc định chấp nhận.

## 10. Những rủi ro và lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
| --- | --- | --- |
| Tin `acr` hoặc `amr` từ token chưa xác minh | Kẻ tấn công có thể giả mạo mức xác thực. | Xác minh chữ ký, issuer, audience, thời hạn và nonce trước khi dùng claim. |
| Coi `prompt=login` là MFA | Người dùng có thể chỉ nhập lại mật khẩu nhưng chính sách cần yếu tố mạnh hơn. | Yêu cầu ACR đã thống nhất và kiểm tra kết quả thực tế. |
| Coi `iat` là thời điểm xác thực | Token vừa refresh có thể bị hiểu nhầm là người dùng vừa đăng nhập. | Dùng `auth_time` theo OIDC và kiểm tra `max_age`. |
| Coi refresh token là step-up | Token mới không chứng minh có xác thực mạnh hơn. | Thực hiện authorization request có yêu cầu xác thực phù hợp. |
| Dùng ACR tùy ý mà không có hợp đồng với OP | Client và OP có thể hiểu cùng giá trị theo cách khác nhau. | Định nghĩa, kiểm thử và quản lý mapping ACR theo issuer. |
| Dùng kết quả step-up vô thời hạn | Phiên bị chiếm sau đó vẫn có quyền thực hiện thao tác nhạy cảm. | Giới hạn TTL, gắn với phiên/mục đích và yêu cầu lại khi cần. |
| Chỉ kiểm tra giao diện | Kẻ tấn công có thể gọi API trực tiếp bỏ qua UI. | Thực thi assurance và authorization ở backend/resource server. |
| Chấp nhận kết quả step-up của issuer khác | Mức xác thực có thể không thuộc trust domain dự kiến. | Ràng buộc issuer, client, subject và chính sách tenant. |

### Hủy hoặc không đạt step-up

Nếu người dùng hủy xác thực, OP trả lỗi hoặc mức ACR không đạt yêu cầu, ứng dụng cần:

- Không thực hiện hành động đang chờ.
- Giữ nguyên trạng thái dữ liệu trước giao dịch hoặc rollback thay đổi tạm.
- Thông báo yêu cầu chưa hoàn tất và nêu bước tiếp theo phù hợp.
- Ghi audit event không chứa token hoặc bí mật.
- Không lặp lại prompt liên tục; chỉ thử lại khi người dùng chủ động hoặc chính sách cho phép.

## 11. Ví dụ: xác thực lại trước khi đổi thông tin bảo mật

Một cổng tài khoản cho phép người dùng xem hồ sơ bằng phiên đăng nhập bình thường. Khi người dùng muốn thay đổi địa chỉ email khôi phục, chính sách yêu cầu xác thực gần đây với mức assurance cao.

1. Backend nhận yêu cầu thay email và kiểm tra phiên hiện tại.
2. Phiên có `auth_time` cũ hơn giới hạn chính sách hoặc ACR thấp hơn yêu cầu, nên backend chưa cập nhật email.
3. Client tạo authorization request OIDC mới với `max_age=300`, ACR đã thống nhất với OP, `state`, `nonce` và PKCE.
4. OP yêu cầu người dùng xác thực lại bằng phương thức phù hợp, ví dụ passkey hoặc MFA được tổ chức chấp nhận.
5. Client đổi code và xác minh ID Token mới; kiểm tra `iss`, `aud`, chữ ký, `exp`, `nonce`, `auth_time` và `acr`.
6. Backend xác nhận kết quả step-up thuộc đúng user/session và còn trong TTL.
7. Backend kiểm tra thêm chính sách thay đổi email, cập nhật dữ liệu và gửi thông báo bảo mật đến địa chỉ liên hệ trước đó.
8. Nếu người dùng hủy hoặc OP không đáp ứng mức yêu cầu, email không thay đổi.

Trong ví dụ này, việc người dùng vừa nhận một access token mới qua refresh không đủ để bỏ qua bước xác thực lại. Ứng dụng cần bằng chứng từ lần xác thực thực sự mới và mức assurance được OP xác nhận.

## 12. Checklist triển khai step-up

- [ ] Phân loại hành động theo mức rủi ro và mức xác thực cần thiết.
- [ ] Tách authentication assurance khỏi role/scope authorization.
- [ ] Thống nhất ý nghĩa các giá trị ACR với từng OP/issuer.
- [ ] Xác minh ID Token trước khi sử dụng `acr`, `amr` hoặc `auth_time`.
- [ ] Dùng `max_age` khi cần xác thực gần đây; hiểu rằng `prompt=login` không tự đảm bảo MFA.
- [ ] Dùng `acr_values` hoặc yêu cầu claim `acr` khi OP hỗ trợ và có hợp đồng rõ ràng.
- [ ] Kết hợp state, nonce và PKCE cho authorization request mới.
- [ ] Kiểm tra mức ACR và thời điểm `auth_time` thực tế sau callback.
- [ ] Không coi refresh token, `iat` hoặc access token mới là bằng chứng step-up.
- [ ] Gắn kết quả step-up với đúng user, session, mục đích và TTL.
- [ ] Thực thi kiểm tra assurance cùng authorization ở backend/API.
- [ ] Không dùng ID Token làm access token cho resource server.
- [ ] Không thực hiện hành động khi step-up bị hủy, lỗi hoặc không đạt mức yêu cầu.
- [ ] Ghi audit event và thông báo phù hợp mà không lưu token/bí mật vào log.

Step-up authentication giúp hệ thống yêu cầu bằng chứng mạnh hơn đúng lúc rủi ro tăng. OIDC cung cấp các tham số và claim để trao đổi ngữ cảnh xác thực, nhưng ứng dụng vẫn phải thống nhất ý nghĩa ACR với OP, xác minh token, kiểm tra độ mới của lần xác thực và ràng buộc kết quả với hành động cụ thể. Sau step-up, quyền truy cập nghiệp vụ vẫn phải được đánh giá riêng.
