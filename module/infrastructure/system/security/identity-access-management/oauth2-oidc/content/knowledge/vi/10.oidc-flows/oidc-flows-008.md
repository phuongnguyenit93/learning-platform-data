# Prompt, max_age và yêu cầu xác thực lại

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, OpenID Connect (OIDC) cho phép client truyền thêm yêu cầu về cách OpenID Provider (OP) tương tác với người dùng và độ mới của lần xác thực. Hai nhóm tham số thường gặp là **prompt** và **max_age**. prompt định hướng hành vi tương tác như đăng nhập lại, chọn tài khoản hoặc xin consent. max_age đặt giới hạn thời gian kể từ lần người dùng được xác thực gần nhất.

Các tham số này giúp ứng dụng phối hợp phiên đăng nhập của chính nó với phiên SSO tại OP. Chúng hữu ích khi người dùng mở ứng dụng đã đăng nhập, thực hiện thao tác nhạy cảm hoặc cần xác minh lại danh tính. Tuy nhiên, yêu cầu xác thực lại không tự quyết định mức độ mạnh của phương thức xác thực; ứng dụng vẫn phải xác minh kết quả OIDC và áp dụng policy nghiệp vụ.

OAuth 2.0 là framework ủy quyền, còn OIDC bổ sung lớp xác thực danh tính. prompt và max_age là các tham số của OIDC Authentication Request. Bài học áp dụng cho ứng dụng web, SPA, mobile và dịch vụ nói chung, không phụ thuộc Java hay Spring Security.

## 1. Hai câu hỏi khác nhau: tương tác nào và xác thực đã đủ mới chưa?

Khi người dùng đăng nhập vào một ứng dụng, ứng dụng thường tạo phiên cục bộ (relying-party session). OP có thể đồng thời giữ phiên SSO riêng. Khi người dùng mở ứng dụng lần nữa, ứng dụng có thể còn phiên cục bộ dù lần xác thực tại OP đã diễn ra từ lâu.

Có hai câu hỏi cần giải quyết:

- **Ứng dụng muốn OP tương tác thế nào?** Có cần hiển thị màn hình đăng nhập, yêu cầu consent hoặc cho người dùng chọn tài khoản không? Đây là nhóm yêu cầu mà prompt hỗ trợ.
- **Lần xác thực gần nhất diễn ra khi nào?** Ứng dụng có chấp nhận một lần xác thực đã diễn ra cách đây vài giờ hay cần người dùng xác thực trong một khoảng thời gian ngắn hơn? Đây là mục đích của max_age.

Ví dụ, một người dùng đã đăng nhập cổng nhân viên từ buổi sáng. Buổi chiều, họ muốn xem thông tin cá nhân thông thường; ứng dụng có thể chấp nhận phiên hiện tại. Nhưng khi thay đổi thông tin nhận lương hoặc phê duyệt giao dịch có rủi ro cao, ứng dụng có thể yêu cầu xác thực lại trong vòng vài phút gần nhất.

prompt điều khiển trải nghiệm tương tác tại OP. max_age đặt điều kiện về độ mới của lần xác thực. Cả hai cần được gắn với transaction record để client biết yêu cầu nào đã gửi và kiểm tra kết quả tương ứng.

## 2. prompt là gì?

prompt là tham số trong OIDC Authentication Request, dùng để chỉ dẫn OP về việc có cần tương tác với người dùng hay không và loại tương tác nào được mong muốn. Giá trị prompt không phải bằng chứng xác thực; OP vẫn quyết định theo phiên hiện có, policy, trạng thái tài khoản và khả năng của mình.

Các giá trị chuẩn thường gặp:

| Giá trị | Ý nghĩa | Tình huống sử dụng |
|---|---|---|
| login | Yêu cầu OP yêu cầu người dùng xác thực lại | Trước thao tác nhạy cảm hoặc khi muốn xác nhận lại tài khoản |
| none | Yêu cầu xử lý mà không hiển thị giao diện tương tác | Kiểm tra xem phiên SSO hiện tại có thể đáp ứng yêu cầu hay không |
| consent | Yêu cầu OP hiển thị hoặc xử lý consent theo policy | Khi cần người dùng xem lại và quyết định cấp quyền |
| select_account | Yêu cầu người dùng chọn tài khoản | Khi người dùng có nhiều tài khoản tại cùng OP |

prompt có thể chứa một hoặc nhiều giá trị được phân cách bằng khoảng trắng, tùy quy tắc OIDC. Tuy nhiên, **none không được kết hợp với các giá trị prompt khác**. Ví dụ, prompt=none login là request không hợp lệ theo quy tắc OIDC.

Không phải mọi OP đều hỗ trợ mọi tính năng tương tác ở cùng mức độ. Client cần dựa vào chuẩn và khả năng provider đã công bố, xử lý lỗi khi OP không thể đáp ứng và không giả định rằng prompt chắc chắn tạo ra một màn hình hoặc hành vi giống hệt giữa các nhà cung cấp.

## 3. prompt=login: yêu cầu xác thực lại

prompt=login yêu cầu OP thực hiện quy trình xác thực lại thay vì chỉ dựa vào phiên SSO hiện có. Người dùng có thể phải nhập lại thông tin đăng nhập, hoàn thành MFA hoặc thực hiện bước xác minh theo policy của OP.

Ví dụ:

~~~text
response_type=code
client_id=employee-portal
redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback
scope=openid%20profile
prompt=login
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

Client vẫn phải dùng state, PKCE và nonce theo đúng luồng. prompt=login không làm mất nhu cầu kiểm tra callback hoặc xác minh ID token.

Ứng dụng có thể dùng prompt=login khi:

- Người dùng truy cập trang quản lý tài khoản hoặc thay đổi thông tin bảo mật.
- Người dùng thực hiện thao tác có tác động tài chính hoặc dữ liệu nhạy cảm.
- Chính sách yêu cầu xác minh lại trước khi thay đổi email, số điện thoại hoặc thông tin khôi phục.
- Người dùng chủ động chọn đăng nhập lại hoặc chuyển tài khoản.

Cần hiểu đúng giới hạn: prompt=login yêu cầu OP xác thực lại, nhưng không tự bảo đảm phương thức xác thực cụ thể. OP có thể áp dụng password, passkey, MFA hoặc phương thức khác theo policy. Nếu nghiệp vụ yêu cầu mức bảo đảm cao hơn, client cần một yêu cầu assurance phù hợp và phải kiểm tra kết quả mà provider trả về, không chỉ dựa vào việc đã gửi prompt=login.

## 4. prompt=none: kiểm tra phiên mà không hiển thị giao diện

prompt=none yêu cầu OP xử lý Authentication Request mà không hiển thị giao diện tương tác cho người dùng. OP chỉ có thể trả kết quả nếu phiên hiện tại và policy đủ để hoàn thành request mà không cần hỏi người dùng.

Ví dụ:

~~~text
response_type=code
client_id=employee-portal
redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback
scope=openid
prompt=none
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

Nếu OP có phiên SSO phù hợp, không cần consent bổ sung và policy cho phép, request có thể hoàn thành mà không hiển thị giao diện. Nếu cần người dùng đăng nhập, chọn tài khoản hoặc cấp consent, OP không được tự ý hiển thị màn hình trong một request prompt=none; thay vào đó, OP trả lỗi thích hợp.

Các lỗi thường gặp:

- **login_required:** người dùng chưa có phiên xác thực phù hợp hoặc phiên không đáp ứng yêu cầu.
- **interaction_required:** cần một tương tác mà prompt=none không cho phép.
- **consent_required:** cần consent trước khi tiếp tục.
- **account_selection_required:** cần người dùng chọn tài khoản.

Client nên coi các lỗi này là kết quả nghiệp vụ có thể dự đoán, không phải lỗi hệ thống cần thử lại liên tục. Nếu nhận login_required hoặc interaction_required, ứng dụng có thể chuyển sang luồng tương tác bình thường, tùy trải nghiệm và policy.

Silent authentication không có nghĩa là bỏ qua xác thực. Nó chỉ yêu cầu OP không hiển thị giao diện nếu có thể hoàn thành dựa trên trạng thái và policy hiện tại. Client vẫn phải xác minh state, nonce, issuer, audience, chữ ký và các claim ID token.

## 5. prompt=consent và prompt=select_account

### prompt=consent

prompt=consent yêu cầu OP xử lý tương tác consent. Điều này hữu ích khi ứng dụng cần người dùng xem lại quyền đã yêu cầu hoặc provider cần ghi nhận quyết định mới theo policy.

Ví dụ, người dùng đã cấp calendar.read nhưng nay ứng dụng cần thêm calendar.write. Client có thể gửi request với scope mới và prompt=consent nếu policy/provider hỗ trợ. OP sẽ áp dụng quy trình consent và có thể chỉ cấp một phần scope.

prompt=consent không bảo đảm mọi scope đều được cấp. Client phải đọc granted scope thực tế, xử lý việc người dùng từ chối và không cho phép chức năng vượt quá quyền được cấp.

### prompt=select_account

prompt=select_account yêu cầu OP cho người dùng chọn tài khoản khi có nhiều tài khoản khả dụng. Điều này hữu ích trên thiết bị dùng chung, trình duyệt có nhiều phiên đăng nhập hoặc ứng dụng hỗ trợ chuyển đổi tài khoản.

Client không nên tự chọn tài khoản dựa trên email hoặc tên hiển thị nếu người dùng chưa xác nhận. Sau khi OP trả kết quả, client vẫn phải xác minh issuer và subject. Nếu cùng email xuất hiện ở hai issuer, đó không phải bằng chứng hai tài khoản thuộc cùng một người.

## 6. max_age: giới hạn độ mới của lần xác thực

max_age là tham số OIDC biểu diễn số giây tối đa được phép tính từ lần người dùng được xác thực chủ động gần nhất. Giá trị là một số nguyên không âm.

Ví dụ:

~~~text
max_age=600
~~~

Giá trị này yêu cầu OP bảo đảm lần xác thực gần nhất không cũ hơn 600 giây (10 phút). Nếu lần xác thực cũ hơn giới hạn, OP phải yêu cầu người dùng xác thực lại để đáp ứng request. Nếu max_age=0, OP phải thực hiện xác thực lại chủ động thay vì chỉ dựa vào lần xác thực trước.

max_age phù hợp khi policy của ứng dụng dựa trên độ mới của xác thực:

- Xác nhận lại danh tính trước khi thay đổi thông tin tài khoản.
- Yêu cầu xác thực gần đây trước thao tác phê duyệt.
- Giảm nguy cơ một phiên SSO cũ được dùng cho hành động có rủi ro cao.
- Đặt các mức thời hạn xác thực khác nhau theo độ nhạy cảm của chức năng.

max_age không phải thời hạn của access token, ID token hoặc phiên ứng dụng. Nó chỉ nói về thời gian kể từ lần xác thực người dùng tại OP. Token có thể được phát hành mới ngay bây giờ nhưng dựa trên một phiên đăng nhập cũ nếu không có yêu cầu max_age hoặc policy xác thực lại phù hợp.

## 7. auth_time: claim cho biết lần xác thực diễn ra khi nào

Khi client gửi max_age trong OIDC Authentication Request, ID token được trả về phải có claim **auth_time**. Claim này là thời điểm người dùng được xác thực gần nhất, biểu diễn dưới dạng NumericDate (số giây tính từ Unix epoch).

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "employee-482",
  "aud": "employee-portal",
  "iat": 1800000900,
  "auth_time": 1800000300,
  "exp": 1800004500,
  "nonce": "transaction-specific-value"
}
~~~

Trong ví dụ:

- iat là thời điểm ID token được phát hành.
- auth_time là thời điểm người dùng được xác thực.
- exp là thời điểm ID token hết hạn.

iat và auth_time không giống nhau. Token mới có thể được phát hành vào lúc 10:15 nhưng lần xác thực chủ động của người dùng diễn ra lúc 09:40. Nếu ứng dụng chỉ nhìn iat, nó có thể nhầm rằng người dùng vừa xác thực.

Sau khi xác minh chữ ký và các claim cơ bản, client cần kiểm tra auth_time khi request đã đặt max_age:

1. Xác nhận ID token được phát hành bởi issuer dự kiến.
2. Xác nhận aud chứa client_id và các claim OIDC khác hợp lệ.
3. Xác nhận nonce khớp transaction record.
4. Đọc auth_time và kiểm tra claim có tồn tại khi max_age được gửi.
5. Tính độ tuổi xác thực dựa trên đồng hồ tin cậy của hệ thống.
6. Xác nhận độ tuổi không vượt max_age, có xét clock skew nhỏ theo policy.
7. Từ chối kết quả nếu auth_time thiếu, ở tương lai bất hợp lý hoặc quá cũ.

Client không nên dùng đồng hồ do trình duyệt tùy ý điều khiển làm nguồn thời gian duy nhất cho policy bảo mật. Với web backend, nên dùng đồng hồ hệ thống được đồng bộ; với SPA/mobile, cần để server-side policy quyết định cho các hành động nhạy cảm khi có thể.

## 8. Phân biệt prompt=login và max_age=0

Hai cách này đều có thể dẫn đến yêu cầu xác thực lại nhưng diễn đạt ý định khác nhau:

| Tiêu chí | prompt=login | max_age=0 |
|---|---|---|
| Ý nghĩa | Yêu cầu OP thực hiện tương tác xác thực lại | Yêu cầu lần xác thực gần nhất phải là hiện tại, không chấp nhận lần xác thực cũ |
| Loại yêu cầu | Hướng dẫn hành vi tương tác | Điều kiện về độ mới của xác thực |
| Claim cần kiểm tra | Xác minh ID token; kiểm tra claim theo policy | ID token phải có auth_time; client kiểm tra độ mới |
| Mục đích điển hình | Người dùng chọn đăng nhập lại | Policy yêu cầu xác thực chủ động mới cho giao dịch |

Client có thể dùng prompt=login khi muốn OP yêu cầu đăng nhập lại. Nếu policy cần kiểm chứng thời điểm xác thực, max_age giúp client kiểm tra auth_time trong ID token. max_age=0 diễn đạt một điều kiện chặt về độ mới; prompt=login diễn đạt yêu cầu tương tác.

Nếu nghiệp vụ yêu cầu cả tương tác đăng nhập lại và kiểm tra thời điểm xác thực, client có thể dùng cả prompt=login và max_age với giá trị phù hợp, miễn là provider hỗ trợ và request hợp lệ. Không kết hợp prompt=none với prompt=login, consent hoặc select_account.

## 9. max_age, thời hạn phiên và thời hạn token là ba khái niệm riêng

Các hệ thống thường nhầm lẫn tuổi của lần xác thực với tuổi của token hoặc phiên ứng dụng.

| Khái niệm | Ý nghĩa | Được kiểm soát bởi |
|---|---|---|
| Authentication age | Thời gian từ lần người dùng xác thực tại OP | max_age và claim auth_time |
| ID/access token lifetime | Khoảng thời gian token được chấp nhận | exp, nbf và policy token |
| RP session lifetime | Thời hạn phiên đăng nhập tại ứng dụng | Policy session của ứng dụng |
| OP SSO session lifetime | Thời hạn phiên SSO tại nhà cung cấp danh tính | Policy phiên của OP |

Ví dụ, người dùng xác thực lúc 09:00. OP cấp ID token lúc 09:01 với exp lúc 10:01. Ứng dụng tạo phiên cục bộ có thời hạn đến 17:00. Đến 15:00, phiên ứng dụng vẫn có thể còn hiệu lực, nhưng authentication age đã là sáu giờ. Nếu thao tác cần max_age=300, ứng dụng phải yêu cầu một giao dịch OIDC mới và kiểm tra auth_time; việc cookie phiên cục bộ còn hạn không đáp ứng điều kiện này.

Ngược lại, access token có thể hết hạn sau vài phút trong khi phiên SSO ở OP vẫn còn hiệu lực. Client có thể xin token mới hoặc thực hiện authorization request mà không cần người dùng nhập lại thông tin đăng nhập, nếu policy và yêu cầu prompt/max_age cho phép.

## 10. Step-up authentication và mức bảo đảm xác thực

Step-up authentication là việc yêu cầu mức xác thực cao hơn trước một hành động nhạy cảm. Ví dụ, người dùng đã đăng nhập bằng một phương thức cơ bản nhưng cần hoàn thành MFA hoặc một phương thức mạnh hơn để phê duyệt giao dịch.

max_age chỉ giới hạn độ mới của lần xác thực; nó không khẳng định người dùng đã dùng MFA, passkey hoặc phương thức cụ thể. prompt=login cũng không tự bảo đảm phương thức xác thực mạnh. Để yêu cầu mức assurance, hệ thống có thể dùng **acr_values** nếu OP hỗ trợ và policy đã thống nhất. Sau đó client cần kiểm tra claim **acr** trong ID token theo yêu cầu nghiệp vụ. Một số hệ thống có thể cung cấp thêm thông tin phương thức qua claim **amr**, nhưng client chỉ nên dựa vào claim và ngữ nghĩa đã được provider cam kết.

Ví dụ request minh họa:

~~~text
scope=openid
prompt=login
max_age=300
acr_values=urn:example:assurance:high
~~~

Giá trị ACR trên chỉ là ví dụ. Không có một chuỗi ACR chung đảm bảo cùng một mức MFA ở mọi provider. Tổ chức phải thống nhất ý nghĩa assurance với OP, kiểm tra khả năng hỗ trợ và xác minh kết quả trả về.

Sau khi step-up thành công, ứng dụng có thể cập nhật thời điểm xác thực gần nhất hoặc mức assurance trong phiên. Nếu người dùng chuyển sang hành động nhạy cảm khác sau một khoảng thời gian, ứng dụng cần đánh giá lại policy thay vì mặc nhiên coi một lần step-up là có hiệu lực vô thời hạn.

## 11. Silent authentication và giới hạn của trình duyệt

prompt=none thường được dùng để kiểm tra xem người dùng có phiên SSO hợp lệ tại OP hay không mà không hiển thị giao diện. Một số ứng dụng từng dùng iframe ẩn để thực hiện silent authentication và kiểm tra trạng thái đăng nhập định kỳ.

Tuy nhiên, trình duyệt hiện đại có thể hạn chế cookie bên thứ ba hoặc lưu trữ giữa các site. Nếu OP nằm ở origin khác, iframe có thể không gửi được cookie SSO; prompt=none khi đó trả login_required dù người dùng vẫn đang đăng nhập ở một tab hoặc ngữ cảnh khác.

Các nguyên tắc thực tế:

- Không phụ thuộc vào silent authentication qua iframe như nguồn duy nhất để biết phiên còn hiệu lực.
- Xử lý login_required và interaction_required như kết quả bình thường khi không thể hoàn tất im lặng.
- Dùng Authorization Code + PKCE cho client tương tác và callback đã đăng ký.
- Cân nhắc BFF hoặc điều hướng top-level khi cần một luồng tương tác đáng tin cậy hơn.
- Tránh polling liên tục gây tải cho OP hoặc tạo vòng lặp đăng nhập.
- Không suy ra người dùng đã đăng nhập chỉ từ trạng thái UI hoặc cookie của một domain khác.

Silent authentication không bỏ qua kiểm tra bảo mật. Dù không hiển thị giao diện, client vẫn phải xác minh state, nonce, issuer, audience, thời hạn và token theo đúng chuẩn.

## 12. Xử lý lỗi khi OP không thể đáp ứng yêu cầu

Khi dùng prompt hoặc max_age, client phải xử lý trường hợp OP không thể đáp ứng request. Một số lỗi OIDC thường gặp:

| Error | Ý nghĩa thường gặp | Cách ứng dụng xử lý |
|---|---|---|
| login_required | Không có phiên hoặc cần người dùng đăng nhập | Chuyển sang luồng tương tác nếu policy cho phép |
| interaction_required | Cần tương tác với người dùng | Hiển thị luồng đăng nhập/consent phù hợp |
| consent_required | Cần người dùng cấp consent | Giải thích quyền và yêu cầu consent |
| account_selection_required | Cần chọn tài khoản | Cho người dùng chọn tài khoản |
| invalid_request | Request không hợp lệ, ví dụ prompt kết hợp sai | Ghi nhận lỗi cấu hình và sửa request |

Client cần kiểm tra state ngay cả khi authorization response là lỗi. Không gắn lỗi nhận được với giao dịch nếu state không khớp. Không tự động lặp lại cùng request prompt=none vô hạn; điều đó có thể tạo vòng lặp callback hoặc tải không cần thiết.

Nếu max_age không được provider hỗ trợ hoặc provider không thể đáp ứng mức xác thực yêu cầu, ứng dụng phải quyết định theo policy: dừng thao tác nhạy cảm, yêu cầu người dùng thực hiện một luồng khác hoặc thông báo rằng nhà cung cấp không đáp ứng yêu cầu. Không âm thầm bỏ max_age rồi tiếp tục giao dịch như thể đã xác thực mới.

## 13. Áp dụng cho Web, SPA và Mobile

### Web backend

Backend có thể lưu transaction record và session phía máy chủ. Khi cần xác thực lại, backend tạo authorization request mới với prompt hoặc max_age, lưu state và nonce, rồi chuyển trình duyệt đến OP. Callback được đối chiếu với giao dịch, ID token được xác minh và auth_time được kiểm tra trước khi cho phép thao tác nhạy cảm.

Phiên cookie cục bộ cần được quản lý riêng. Sau khi step-up thành công, backend có thể lưu mốc xác thực gần nhất và assurance đã xác minh trong session, kèm thời hạn phù hợp.

### SPA

SPA có thể khởi tạo authorization request bằng Authorization Code + PKCE. Transaction state, nonce và các dữ liệu liên quan phải được lưu theo từng giao dịch, không dùng biến toàn cục. Vì XSS có thể tác động đến dữ liệu JavaScript, các thao tác nhạy cảm nên được xác nhận ở backend/API; không chỉ dựa vào một cờ UI cho biết đã step-up.

Nếu ứng dụng dùng BFF, backend có thể giữ transaction record và kiểm tra auth_time trước khi cho phép API thực hiện thao tác. BFF cũng giúp quản lý token và phiên tập trung hơn.

### Mobile

Mobile thường dùng trình duyệt hệ thống cho OIDC. Khi cần xác thực lại, ứng dụng mở authorization request mới với prompt=login hoặc max_age phù hợp, dùng state, nonce và PKCE mới. Callback được liên kết với giao dịch và ứng dụng phải xác minh ID token trước khi cập nhật trạng thái xác thực.

Không nên giả định rằng việc ứng dụng còn mở hoặc thiết bị đã mở khóa đồng nghĩa phiên OP vẫn đủ mới. Nếu thao tác yêu cầu xác thực gần đây, ứng dụng phải kiểm tra auth_time và policy phía dịch vụ.

### Dịch vụ

Một service-to-service client dùng client_credentials thường không có người dùng cuối để prompt hoặc xác thực lại qua OIDC. Nếu dịch vụ đang thực hiện hành động thay mặt người dùng, hệ thống cần mô hình delegated authorization và xác định thành phần nào chịu trách nhiệm yêu cầu người dùng step-up. Không gửi prompt hoặc max_age như thể chúng là tham số bắt buộc của mọi OAuth client credentials request.

## 14. Ví dụ tổng hợp: xác thực lại trước khi thay đổi tài khoản

Một nhân viên đăng nhập cổng nội bộ lúc 08:30. Cổng tạo phiên ứng dụng và người dùng làm việc bình thường. Đến 14:00, người dùng mở trang thay đổi thông tin tài khoản ngân hàng nhận lương. Policy yêu cầu lần xác thực gần nhất không quá năm phút và cần xác thực lại.

Backend khởi tạo OIDC Authentication Request mới với scope openid, prompt=login, max_age=300, state, nonce và PKCE. OP yêu cầu người dùng xác thực lại theo policy. Sau callback, backend tìm transaction theo state, đổi code bằng verifier đúng giao dịch, xác minh ID token và kiểm tra auth_time. Nếu auth_time nằm trong giới hạn cho phép, backend ghi nhận step-up trong phiên với thời hạn ngắn và tiếp tục quy trình thay đổi. Nếu auth_time thiếu hoặc quá cũ, backend từ chối thao tác và yêu cầu xác thực lại.

Nếu nghiệp vụ còn yêu cầu MFA, backend cần yêu cầu assurance phù hợp qua cơ chế mà OP hỗ trợ và kiểm tra claim assurance đã thống nhất. prompt=login và max_age=300 tự chúng không chứng minh MFA đã hoàn tất.

## 15. Checklist triển khai

Trước khi dùng prompt hoặc max_age, hãy xác nhận:

- [ ] Đã xác định rõ cần tương tác lại, chọn tài khoản, consent hay kiểm tra phiên im lặng.
- [ ] prompt chỉ dùng các giá trị OIDC được hỗ trợ; none không kết hợp với giá trị prompt khác.
- [ ] max_age là số giây không âm và phù hợp với độ nhạy cảm của hành động.
- [ ] Nếu gửi max_age, client yêu cầu và kiểm tra claim auth_time trong ID token.
- [ ] Không nhầm iat với auth_time.
- [ ] ID token được xác minh chữ ký, issuer, audience, thời hạn và nonce trước khi tin claim.
- [ ] State và transaction record được kiểm tra ngay cả khi callback trả error.
- [ ] Xử lý login_required, interaction_required, consent_required và account_selection_required rõ ràng.
- [ ] Nếu cần MFA hoặc assurance cụ thể, có policy ACR và kiểm tra claim acr; không dựa riêng vào prompt hoặc max_age.
- [ ] Phiên ứng dụng, phiên OP, thời hạn token và tuổi xác thực được quản lý riêng.
- [ ] Silent authentication không phải nguồn duy nhất để kiểm tra phiên; có đường chuyển sang tương tác.
- [ ] Các thao tác nhạy cảm được kiểm tra policy ở backend/API, không chỉ ở giao diện.

## 16. Những điểm cần ghi nhớ

- prompt điều khiển kiểu tương tác OP được yêu cầu; max_age giới hạn độ mới của lần xác thực.
- prompt=login yêu cầu OP xác thực lại; prompt=none yêu cầu xử lý không có giao diện và có thể trả lỗi nếu cần tương tác.
- prompt=consent và prompt=select_account lần lượt liên quan đến consent và chọn tài khoản.
- none không được kết hợp với các giá trị prompt khác.
- max_age tính bằng giây; max_age=0 yêu cầu xác thực chủ động mới.
- Khi request có max_age, ID token phải có auth_time; client cần kiểm tra claim này thay vì chỉ nhìn iat.
- Authentication age, token lifetime, RP session và OP SSO session là các khái niệm riêng.
- prompt và max_age không tự đảm bảo MFA hoặc một mức assurance; cần policy ACR phù hợp và kiểm tra kết quả.
- prompt=none không bảo đảm silent authentication luôn thành công, đặc biệt khi trình duyệt hạn chế cookie bên thứ ba.
- Mọi kết quả vẫn cần xác minh state, nonce, issuer, audience, chữ ký và policy nghiệp vụ.

Khi thiết kế yêu cầu xác thực lại, hãy xác định hành động nào cần xác thực gần đây, khoảng thời gian cho phép là bao lâu, OP cần tương tác theo cách nào và ứng dụng sẽ kiểm tra claim nào trong ID token. Việc tách rõ prompt, max_age và auth_time giúp ứng dụng thực thi policy xác thực nhất quán trên web, SPA và mobile.

