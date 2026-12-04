# Offline access và điều kiện cấp refresh token

Trong OpenID Connect (OIDC), scope **offline_access** cho biết client muốn có khả năng tiếp tục truy cập tài nguyên khi người dùng không hiện diện tại OpenID Provider (OP). Cơ chế này thường được dùng cho đồng bộ nền, xử lý công việc đã được người dùng cho phép hoặc cập nhật dữ liệu theo lịch. Để thực hiện điều đó, authorization server có thể cấp **refresh token** cho client. Client dùng refresh token tại token endpoint để xin access token mới mà không cần yêu cầu người dùng đăng nhập lại ở mỗi lần truy cập.

Yêu cầu offline access không đồng nghĩa với quyền truy cập vô thời hạn. Scope offline_access không tự cấp quyền đọc mọi API, không bảo đảm refresh token sẽ được phát hành và không loại bỏ consent, giới hạn thời gian, chính sách rủi ro hoặc khả năng thu hồi. Authorization server quyết định có cấp refresh token hay không dựa trên yêu cầu giao thức, consent và chính sách của hệ thống.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, cần hiểu rõ ranh giới giữa xác thực OIDC, ủy quyền OAuth 2.0, dữ liệu UserInfo và quyền truy cập nền. Bài học này áp dụng cho web, SPA, mobile và service; không phụ thuộc Java hoặc một framework cụ thể.

## Offline access giải quyết nhu cầu nào?

Thông thường, access token có thời hạn hữu hạn. Khi token hết hạn, client cần lấy token mới. Nếu người dùng đang tương tác, ứng dụng có thể chuyển họ qua authorization flow để xác thực và chấp thuận lại. Nhưng một số tác vụ cần tiếp tục chạy khi người dùng đóng ứng dụng hoặc không có mặt:

- Ứng dụng lịch đồng bộ các sự kiện mà người dùng đã cho phép.
- Ứng dụng lưu trữ hoàn tất việc tải lên hoặc xử lý một tác vụ nền đã được khởi tạo.
- Dịch vụ tích hợp định kỳ lấy dữ liệu mới từ API đối tác trong phạm vi đã được cấp.
- Ứng dụng quản lý công việc cập nhật trạng thái các mục đã đăng ký theo lịch.

Trong các tình huống này, client có thể cần refresh token. Refresh token cho phép client yêu cầu access token mới tại authorization server mà không yêu cầu người dùng tham gia trực tiếp mỗi lần. Điều đó làm tăng rủi ro nếu refresh token bị đánh cắp, vì vậy token thường được bảo vệ chặt hơn access token và có chính sách vòng đời riêng.

Offline access không có nghĩa ứng dụng được phép thực hiện mọi hành động khi người dùng vắng mặt. Mỗi request API vẫn phải nằm trong scope, audience, quyền tài nguyên và chính sách đã được cấp. Nếu tác vụ cần quyền mới hoặc vượt phạm vi consent ban đầu, client phải quay lại authorization flow phù hợp.

## Scope offline_access có ý nghĩa gì?

OIDC định nghĩa scope **offline_access** để client yêu cầu quyền truy cập khi End-User không hiện diện tại OP. Đây là tín hiệu trong authorization request để OP xem xét cấp refresh token theo quy tắc OIDC và chính sách của mình.

Một authorization request có thể yêu cầu các scope như:

- **openid**: yêu cầu xác thực OIDC.
- **profile** hoặc **email**: yêu cầu các nhóm claim hồ sơ nếu chức năng cần.
- **calendar.events.read**: ví dụ scope API do nhà cung cấp định nghĩa để đọc sự kiện lịch.
- **offline_access**: yêu cầu khả năng lấy access token mới khi người dùng không hiện diện.

Các scope API trong ví dụ là quy ước của ứng dụng, không phải scope chuẩn bắt buộc của OAuth. Offline access cũng không thay thế scope API. Ví dụ, client cần cả offline_access và calendar.events.read nếu muốn đồng bộ lịch khi người dùng vắng mặt. Offline_access biểu thị nhu cầu duy trì khả năng xin token; calendar.events.read biểu thị hành động API được yêu cầu.

Việc yêu cầu scope không đồng nghĩa OP phải cấp. OP có thể cấp ít quyền hơn, từ chối offline access, yêu cầu người dùng consent, hoặc áp dụng giới hạn theo loại client, tài khoản, tenant, mức rủi ro và chính sách tổ chức.

## Điều kiện OIDC khi yêu cầu offline access

OIDC Core quy định một số điều kiện quan trọng khi client yêu cầu offline access:

1. Authorization request phải bao gồm scope **openid** vì đây là yêu cầu OIDC.
2. Yêu cầu offline access sử dụng Authorization Code Flow với response type **code**. Client không nên yêu cầu offline access trong luồng trả token trực tiếp qua front-channel.
3. OP phải bảo đảm có consent phù hợp cho việc cấp refresh token. Thông thường, client gửi **prompt=consent** để yêu cầu OP hiển thị hoặc xử lý consent rõ ràng. OP có thể áp dụng điều kiện khác nếu đã có cơ sở hợp lệ để xử lý consent theo chính sách của mình.
4. OP có quyền quyết định cấp hay không cấp refresh token. Scope offline_access là yêu cầu, không phải bảo đảm phát hành.
5. Client phải bảo vệ refresh token và chỉ gửi nó đến token endpoint của authorization server đã được tin cậy.

Ví dụ tham số authorization request ở mức khái quát:

> response_type=code  
> scope=openid offline_access calendar.events.read  
> prompt=consent  
> state=[giá trị ngẫu nhiên của giao dịch]  
> code_challenge=[PKCE challenge]  
> code_challenge_method=S256

Client cần kiểm tra metadata và tài liệu của OP để biết các response type, grant type và phương thức PKCE được hỗ trợ. Với ứng dụng mới, nên dùng Authorization Code Flow với PKCE; public client không thể giữ client secret dùng chung một cách bí mật.

## Consent cho offline access cần minh bạch

Consent cho offline access khác với một lần đồng ý đăng nhập thông thường ở chỗ ứng dụng có thể tiếp tục thực hiện request sau khi người dùng rời đi. Người dùng cần hiểu ứng dụng nào sẽ tiếp tục truy cập, dữ liệu hoặc chức năng nào được sử dụng và cách dừng quyền truy cập.

Giao diện consent nên giải thích:

- Tên ứng dụng hoặc dịch vụ được cấp quyền.
- Tài nguyên và thao tác API mà ứng dụng yêu cầu, chẳng hạn đọc sự kiện lịch.
- Lý do ứng dụng cần chạy khi người dùng không mở ứng dụng.
- Loại tác vụ nền sẽ thực hiện và tần suất dự kiến nếu có.
- Cách người dùng xem lại hoặc thu hồi quyền đã cấp.

Không nên dùng một mô tả chung như “duy trì đăng nhập” để che giấu quyền truy cập nền. Người dùng cần phân biệt việc giữ phiên ứng dụng với việc cho phép ứng dụng tiếp tục gọi API. Một ứng dụng có thể duy trì phiên giao diện mà không cần offline access; ngược lại, một tác vụ nền có thể cần refresh token dù người dùng không mở giao diện.

Consent không phải là giấy phép vĩnh viễn. Người dùng có thể thu hồi quyền; OP có thể thu hồi refresh token; client có thể bị vô hiệu hóa; chính sách tổ chức có thể thay đổi. Ứng dụng phải xử lý các trường hợp này và thông báo phù hợp khi tác vụ nền không còn được phép.

## Khi nào authorization server cấp refresh token?

OAuth 2.0 cho phép authorization server phát hành refresh token nhưng không bắt buộc phải cấp trong mọi token response. Việc cấp phụ thuộc grant type, loại client, scope, consent, chính sách bảo mật và khả năng của nhà cung cấp.

Các điều kiện thường được cân nhắc:

| Điều kiện | Vì sao có ý nghĩa |
|---|---|
| Client đã được đăng ký và xác định đúng loại | OP cần biết client là public hay confidential và áp dụng cách bảo vệ tương ứng |
| Client yêu cầu offline_access trong OIDC | Cho biết nhu cầu truy cập khi người dùng không hiện diện |
| Có consent hợp lệ | Người dùng hoặc chính sách tổ chức đã cho phép ứng dụng tiếp tục truy cập |
| Authorization Code Flow được dùng | Cho phép cấp token qua back-channel và gắn với giao dịch đã xác minh |
| PKCE được áp dụng cho public client | Giảm nguy cơ authorization code bị đánh cắp và đổi trái phép |
| Scope và resource được yêu cầu hợp lệ | Refresh token không được mở rộng quyền ngoài grant đã được cấp |
| Chính sách tài khoản và rủi ro cho phép | OP có thể giới hạn offline access theo trạng thái tài khoản, mức rủi ro hoặc yêu cầu quản trị |
| Client có cách lưu trữ credential phù hợp | Refresh token là credential dài hạn hơn access token và cần được bảo vệ |

Một số nhà cung cấp yêu cầu client cụ thể, quyền truy cập API đã được phê duyệt hoặc cấu hình consent trước khi cấp refresh token. Các điều kiện này khác nhau theo OP; client phải dựa trên metadata và tài liệu chính thức của nhà cung cấp, không suy đoán rằng chỉ cần thêm offline_access là chắc chắn nhận được refresh token.

Với Client Credentials, service có thể nhận refresh token theo chính sách riêng của authorization server, nhưng không nên mặc định. Grant này đại diện cho client/workload chứ không phải một người dùng tương tác. Khi có thể, service có thể lấy access token mới bằng client authentication theo quy trình được thiết kế, thay vì giả định có consent offline của End-User.

## Refresh token được sử dụng ở đâu?

Refresh token chỉ được gửi đến token endpoint của authorization server. Không gửi refresh token đến UserInfo endpoint, resource server hoặc API nghiệp vụ. Resource server chỉ nhận access token dành cho audience của nó.

Ví dụ yêu cầu refresh token:

> POST /token  
> grant_type=refresh_token  
> refresh_token=[refresh token hiện tại]  
> client_id=[client đã đăng ký]

Confidential client phải xác thực tại token endpoint bằng phương thức đã đăng ký, chẳng hạn client secret được bảo vệ hoặc private_key_jwt. Public client không có client secret bí mật; authorization server cần áp dụng các biện pháp phù hợp như refresh token rotation hoặc sender-constrained refresh token.

Nếu request hợp lệ, authorization server có thể trả access token mới và có thể trả refresh token mới. Nếu refresh token không còn hợp lệ, bị thu hồi, hết hạn hoặc không thuộc client đang gọi, token endpoint từ chối yêu cầu, thường với lỗi invalid_grant. Client cần dừng tác vụ nền và yêu cầu người dùng thực hiện authorization flow mới khi cần.

## Refresh token rotation và phát hiện phát lại

Refresh token thường có giá trị lâu hơn access token. Nếu một refresh token bị sao chép, kẻ tấn công có thể sử dụng nó để xin access token mới. Một biện pháp phổ biến là **refresh token rotation**:

1. Client gửi refresh token hiện tại đến token endpoint.
2. Authorization server xác minh token và grant.
3. Server cấp access token mới cùng refresh token thay thế.
4. Refresh token cũ bị vô hiệu hóa.
5. Client lưu refresh token mới an toàn và xóa bản cũ khỏi nơi lưu trữ hoạt động.

Nếu token cũ bị sử dụng lại sau khi đã xoay vòng, authorization server có thể xem đây là dấu hiệu refresh token bị sao chép. Server có thể thu hồi cả nhóm token liên quan đến grant hoặc yêu cầu xác thực lại. Hành vi cụ thể phụ thuộc chính sách và cách triển khai.

Client cần xử lý rotation cẩn thận khi có nhiều tác vụ chạy đồng thời. Hai request refresh cùng dùng một token cũ có thể khiến request thứ hai bị xem là phát lại. Ứng dụng nên đồng bộ refresh operation, chỉ có một thao tác refresh cho một credential tại một thời điểm, và lưu token mới theo cách nguyên tử.

Sender-constrained refresh token là một lựa chọn khác: token được ràng buộc với khóa hoặc chứng thư mà client phải chứng minh đang sở hữu. Các cơ chế như DPoP hoặc mutual TLS có thể giảm giá trị của token bị đánh cắp riêng lẻ. Đây là biện pháp bổ sung; client vẫn phải bảo vệ khóa và authorization server phải xác minh proof.

## Thời hạn và chính sách sử dụng offline access

Refresh token không nên tồn tại vô thời hạn chỉ vì ứng dụng cần chạy nền. Authorization server và client cần thống nhất chính sách vòng đời:

- **Idle timeout**: thu hồi hoặc vô hiệu hóa refresh token nếu không được sử dụng trong một khoảng thời gian.
- **Absolute lifetime**: giới hạn tổng thời gian kể từ lúc cấp, bất kể token có được sử dụng thường xuyên hay không.
- **Rotation**: thay token sau mỗi lần refresh và phát hiện token cũ bị dùng lại.
- **Reauthentication**: yêu cầu người dùng xác thực lại sau một khoảng thời gian hoặc trước thao tác nhạy cảm.
- **Consent renewal**: yêu cầu người dùng xác nhận lại khi mục đích, scope hoặc chính sách offline access thay đổi.
- **Revocation**: cho phép người dùng, quản trị viên hoặc hệ thống thu hồi grant khi không còn nhu cầu hoặc có dấu hiệu rủi ro.

Client nên thực hiện tác vụ nền với tần suất cần thiết, tránh refresh liên tục hoặc xin token mới trước khi cần. Khi access token còn hiệu lực, client có thể tiếp tục sử dụng token cho đúng resource server. Khi token hết hạn, client mới thực hiện refresh theo chính sách.

Nếu người dùng đăng xuất khỏi giao diện, ứng dụng phải xác định rõ tác vụ nền có tiếp tục chạy hay không. Logout khỏi phiên giao diện không nhất thiết tự động thu hồi refresh token hoặc consent offline. Nếu sản phẩm cung cấp lựa chọn “ngừng đồng bộ nền”, lựa chọn đó cần dừng tác vụ, xóa credential cục bộ và gọi cơ chế thu hồi nếu được hỗ trợ.

## Khác biệt theo loại client

| Loại ứng dụng | Cách xử lý offline access và refresh token |
|---|---|
| Web có backend | Backend có thể lưu refresh token phía server trong kho bảo mật, gắn với user/client và mã hóa khi lưu; trình duyệt chỉ giữ session cookie |
| SPA | Refresh token trong môi trường trình duyệt có rủi ro cao do XSS; cân nhắc backend-for-frontend hoặc cơ chế được OP khuyến nghị. Nếu cấp cho public client, cần rotation hoặc sender constraint theo chính sách |
| Mobile | Lưu refresh token trong vùng lưu trữ bảo mật của hệ điều hành; dùng Authorization Code + PKCE qua trình duyệt hệ thống; xử lý thiết bị mất, đăng xuất và thu hồi |
| Service-to-service | Xác định token đại diện cho workload hay người dùng được ủy quyền; dùng client authentication phù hợp. Không giả định có consent End-User hoặc refresh token trong mọi grant |

Không nhúng client secret vào SPA hoặc gói ứng dụng mobile. PKCE bảo vệ authorization code trong Authorization Code Flow nhưng không tự bảo vệ refresh token sau khi token được cấp. Mỗi nền tảng cần cơ chế lưu trữ, kiểm soát truy cập và xử lý sự cố phù hợp.

## Xử lý lỗi và thu hồi quyền

Khi refresh token bị từ chối, client không nên lặp request vô hạn. Một số tình huống thường gặp:

| Tình huống | Hành động phù hợp |
|---|---|
| Refresh token hết hạn hoặc bị thu hồi | Dừng tác vụ nền; yêu cầu người dùng đăng nhập và cấp quyền lại nếu muốn tiếp tục |
| Người dùng thu hồi consent | Dừng truy cập nền, xóa token cục bộ và xử lý dữ liệu đã lưu theo chính sách |
| Client bị vô hiệu hóa hoặc credential không còn hợp lệ | Báo lỗi vận hành; không thử lại bằng secret hoặc client ID khác |
| Rotation phát hiện token cũ bị sử dụng lại | Xem đây là sự cố credential; vô hiệu hóa grant theo chính sách, yêu cầu xác thực lại và điều tra |
| Scope mới vượt quyền đã cấp | Khởi tạo authorization request mới và xin consent phù hợp; không tự mở rộng refresh token hiện tại |

Authorization server có thể hỗ trợ revocation endpoint theo RFC 7009. Client gọi endpoint này bằng refresh token hoặc access token theo khả năng được công bố và xác thực client khi cần. Thu hồi refresh token thường ngăn việc lấy access token mới; access token đã phát hành có thể vẫn hợp lệ đến khi hết hạn nếu resource server không có cơ chế kiểm tra trạng thái hoặc thu hồi tức thời.

Ứng dụng cần phân biệt việc xóa refresh token ở thiết bị với thu hồi token ở authorization server. Xóa bản sao cục bộ không vô hiệu hóa bản sao mà kẻ tấn công đã lấy trước đó. Khi cần chấm dứt quyền thực sự, phải sử dụng cơ chế revocation hoặc quy trình quản trị được OP hỗ trợ.

## Ví dụ: đồng bộ lịch khi người dùng không mở ứng dụng

Một ứng dụng lịch muốn đồng bộ sự kiện mới mỗi giờ:

1. Người dùng đăng nhập qua Authorization Code Flow với PKCE.
2. Client yêu cầu scope openid, calendar.events.read và offline_access. Ứng dụng giải thích rõ rằng tác vụ đồng bộ có thể chạy khi người dùng không mở ứng dụng.
3. OP xác thực người dùng, xử lý consent và đánh giá chính sách cấp offline access.
4. Client đổi authorization code tại token endpoint. OP có thể trả access token và refresh token; nếu không cấp refresh token, client không được tự giả định có quyền đồng bộ nền vô thời hạn.
5. Backend hoặc ứng dụng mobile lưu refresh token trong kho phù hợp với nền tảng, giới hạn người có thể đọc và không ghi token vào log.
6. Khi cần đồng bộ, client dùng access token còn hiệu lực để gọi Calendar API. Nếu token hết hạn, client gửi refresh token đến token endpoint để xin access token mới.
7. Nếu OP xoay refresh token, client thay thế token cũ bằng token mới và không dùng lại token cũ. Nếu refresh bị từ chối, client dừng đồng bộ và yêu cầu người dùng xác thực/cấp quyền lại.
8. Khi người dùng tắt đồng bộ nền, ứng dụng dừng lịch chạy, xóa token cục bộ và yêu cầu OP thu hồi grant nếu có endpoint và quyền phù hợp.

Ví dụ này cho thấy offline access là một quyền có mục đích và vòng đời. Ứng dụng chỉ dùng nó cho tác vụ đã được giải thích và chấp thuận, đồng thời phải có cách dừng hoạt động khi token hết hạn hoặc quyền bị thu hồi.

## Những lỗi cần tránh

- Cho rằng thêm scope offline_access chắc chắn khiến OP cấp refresh token.
- Yêu cầu offline access nhưng không có consent phù hợp hoặc không giải thích tác vụ nền.
- Dùng offline_access như thể nó là scope API đọc/ghi dữ liệu.
- Gửi refresh token đến UserInfo endpoint hoặc resource server.
- Lưu refresh token trong URL, log, analytics, local storage không phù hợp hoặc mã nguồn client.
- Dùng chung một refresh token cho nhiều client hoặc nhiều môi trường.
- Không triển khai rotation hoặc sender constraint cho public client khi chính sách yêu cầu.
- Cho phép nhiều tác vụ refresh đồng thời khiến token rotation bị hiểu nhầm là phát lại.
- Coi logout khỏi giao diện là thu hồi offline access.
- Không dừng tác vụ nền sau khi refresh token bị thu hồi hoặc consent bị rút lại.
- Tự thử lại vô hạn khi token endpoint trả invalid_grant.
- Giả định thu hồi refresh token lập tức vô hiệu hóa mọi access token đã cấp.

## Tự kiểm tra

1. Scope offline_access biểu thị yêu cầu gì và khác scope API như calendar.events.read ra sao?
2. Vì sao OIDC gắn yêu cầu offline access với Authorization Code Flow và consent?
3. Tại sao authorization server có thể không cấp refresh token dù client đã yêu cầu offline_access?
4. Refresh token được gửi đến endpoint nào và vì sao không được gửi đến resource server?
5. Refresh token rotation giúp phát hiện việc token bị sao chép như thế nào?
6. Vì sao logout khỏi phiên giao diện không đồng nghĩa với việc đã thu hồi offline access?
7. Khi refresh token bị từ chối hoặc consent bị thu hồi, client cần dừng và xử lý tác vụ nền ra sao?

Người học nắm vững bài này khi có thể giải thích mục đích của offline_access, liệt kê các điều kiện ảnh hưởng đến việc cấp refresh token, mô tả vòng đời refresh/rotation/revocation và thiết kế tác vụ nền có consent, giới hạn quyền cùng cơ chế dừng rõ ràng.
