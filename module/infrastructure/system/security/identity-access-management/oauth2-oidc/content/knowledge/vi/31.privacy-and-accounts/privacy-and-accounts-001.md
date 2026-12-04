# Tối thiểu hóa scope và claim nhận diện cá nhân

OAuth 2.0 và OpenID Connect (OIDC) cho phép client nhận quyền truy cập API và thông tin về người dùng. Mỗi scope hoặc claim được cấp đều có thể làm tăng lượng dữ liệu mà client, resource server, log và hệ thống tích hợp có thể nhìn thấy. Nếu ứng dụng xin quyền quá rộng hoặc đưa nhiều thông tin cá nhân vào token, một sự cố ở bất kỳ thành phần nào cũng có thể làm lộ dữ liệu vượt quá nhu cầu nghiệp vụ.

Tối thiểu hóa dữ liệu (data minimization) nghĩa là chỉ yêu cầu, phát hành, sử dụng và lưu giữ dữ liệu cần thiết cho một mục đích đã xác định. Scope mô tả quyền truy cập; claim mô tả thuộc tính của subject hoặc ngữ cảnh token. Hai khái niệm liên quan nhưng không thể thay thế nhau. Một scope rộng không có nghĩa mọi claim đều cần thiết, và một claim được phát hành không tự cấp quyền thực hiện hành động.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này giải thích cách chọn scope và claim nhận diện cá nhân ở mức tối thiểu, phân biệt thông tin dùng để xác thực với dữ liệu dùng trong nghiệp vụ, giới hạn việc liên kết danh tính giữa ứng dụng và bảo vệ dữ liệu trong token/UserInfo/log. Các nguyên tắc áp dụng cho web, mobile, API và service-to-service; không phụ thuộc Java, Spring hoặc Spring Security.

## Vì sao scope và claim cần được tối thiểu hóa?

Mỗi dữ liệu bổ sung tạo ra thêm rủi ro:

- Client có thể lưu hoặc chia sẻ thông tin cá nhân ngoài mục đích ban đầu.
- Token có thể xuất hiện trong bộ nhớ, log, trace, crash report, proxy hoặc công cụ hỗ trợ.
- Nhiều resource server có thể nhìn thấy claim mà chúng không cần để xử lý request.
- Các ứng dụng có thể liên kết hoạt động của cùng một người dùng qua nhiều dịch vụ.
- Dữ liệu cũ tiếp tục tồn tại trong cache hoặc bản sao lưu sau khi người dùng thay đổi thông tin hoặc rút consent.
- Quyền rộng làm tăng tác động khi client, thiết bị hoặc credential bị xâm phạm.

Ví dụ, ứng dụng đặt lịch chỉ cần biết một tài khoản đã đăng nhập và múi giờ để hiển thị lịch. Nếu ứng dụng yêu cầu toàn bộ profile, email, số điện thoại, ngày sinh và địa chỉ nhà, nó thu thập nhiều dữ liệu hơn mục đích cần thiết. Việc dữ liệu có thể được cung cấp không có nghĩa ứng dụng nên yêu cầu.

Tối thiểu hóa dữ liệu không chỉ là giảm số trường trong màn hình consent. Cần áp dụng từ thiết kế authorization request, chính sách phát hành claim, token profile, API response, logging, retention cho đến quy trình xóa dữ liệu.

## Phân biệt scope và claim

| Khái niệm | Ý nghĩa | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|---|
| Scope | Quyền hoặc phạm vi truy cập mà client yêu cầu và có thể được cấp | accounts.read, orders.create | Client cần thực hiện hành động nào trên API/resource nào? |
| Claim | Thuộc tính về subject hoặc ngữ cảnh được truyền trong token/UserInfo | sub, email, email_verified, locale | Thành phần nhận dữ liệu cần biết thuộc tính nào để xử lý mục đích đã xác định? |
| Role | Nhóm trách nhiệm trong một miền nghiệp vụ | SUPPORT_AGENT, ACCOUNT_OWNER | Danh tính này thuộc nhóm trách nhiệm nào? |
| Policy/permission | Quyết định cho phép hành động trên tài nguyên cụ thể | Người dùng được đọc hồ sơ thuộc tenant của mình | Request cụ thể có được phép thực hiện trong ngữ cảnh hiện tại không? |

Scope không phải danh sách claim. Ví dụ, scope orders.read cho phép client yêu cầu đọc đơn hàng theo chính sách; nó không có nghĩa access token cần chứa tên, email, địa chỉ và ngày sinh của người dùng. Resource server có thể xác minh scope rồi tra cứu dữ liệu nghiệp vụ từ nguồn có thẩm quyền.

Claim cũng không thay thế authorization. Việc token chứa role hoặc tenant claim không tự chứng minh subject được phép truy cập mọi đối tượng thuộc tenant đó. Resource server phải kiểm tra quyền trên tài nguyên và trạng thái hiện tại.

## Chọn scope tối thiểu

Trước khi thêm scope vào authorization request, hãy xác định:

1. Tính năng nào cần hoạt động?
2. API nào sẽ được gọi?
3. Hành động nào cần thiết: đọc, tạo, cập nhật hay xóa?
4. Tài nguyên và tenant nào nằm trong phạm vi?
5. Có thể tách quyền theo từng tính năng hoặc xin quyền khi người dùng thực sự sử dụng tính năng đó không?
6. Khi người dùng từ chối scope tùy chọn, ứng dụng có thể tiếp tục với chức năng cơ bản không?

Ví dụ, một ứng dụng quản lý hóa đơn có thể dùng:

~~~text
invoices.read
invoices.download
payments.status.read
~~~

Nếu ứng dụng không tạo thanh toán, không xin payments.create. Nếu chỉ cần đọc trạng thái thanh toán, không xin quyền quản lý tài khoản ngân hàng. Tách scope theo hành động giúp người dùng và quản trị viên hiểu quyền đã cấp.

### Scope trong OpenID Connect

OIDC sử dụng scope openid để yêu cầu một luồng xác thực OIDC. Các scope chuẩn khác có thể yêu cầu nhóm claim:

| Scope OIDC | Nhóm claim thường liên quan | Cân nhắc quyền riêng tư |
|---|---|---|
| openid | Thông tin định danh OIDC, gồm sub trong ID token | Cần cho OIDC; sub có thể là định danh ổn định trong phạm vi client/sector |
| profile | Các claim profile như name, family_name, given_name, preferred_username, picture, locale, zoneinfo, updated_at | Có thể tiết lộ tên, tên hiển thị, ảnh và dữ liệu profile không cần cho mọi tính năng |
| email | email và email_verified | Chỉ xin khi cần liên hệ hoặc xác minh email |
| address | address | Địa chỉ nhà là dữ liệu nhạy cảm; chỉ xin khi tính năng thực sự cần |
| phone | phone_number và phone_number_verified | Chỉ xin khi cần gọi điện, SMS hoặc xác minh số điện thoại |
| offline_access | Có thể yêu cầu quyền nhận refresh token để truy cập khi người dùng không tương tác | Không phải claim nhận diện; cần giải thích nhu cầu truy cập nền và vòng đời token |

Các scope này là cách yêu cầu nhóm claim theo OIDC. Provider có thể áp dụng consent, chính sách, client registration và quyền của tài khoản để quyết định claim nào thực sự được phát hành. Không giả định scope luôn bảo đảm có đủ mọi claim trong nhóm.

### Xin quyền tăng dần

Thay vì yêu cầu mọi scope ngay lần đăng nhập đầu tiên, ứng dụng có thể dùng incremental authorization:

- Ban đầu chỉ xin openid và quyền tối thiểu để tạo phiên.
- Khi người dùng mở tính năng cần email, xin scope email nếu provider và flow hỗ trợ.
- Khi người dùng kết nối tính năng thanh toán, xin scope thanh toán tương ứng.
- Nếu người dùng từ chối, giữ chức năng không phụ thuộc quyền đó và giải thích điều gì chưa khả dụng.

Xin quyền đúng thời điểm giúp consent dễ hiểu hơn và tránh cấp quyền dự phòng mà ứng dụng không dùng. Khi xin thêm scope, phải dùng authorization flow hợp lệ và xử lý consent theo chính sách provider; không tự sửa scope trong token đã cấp.

## Chọn claim nhận diện cá nhân ở mức cần thiết

OIDC định nghĩa nhiều standard claims. Không phải ứng dụng nào cũng cần tất cả.

| Claim | Dữ liệu biểu thị | Khi nào có thể cần |
|---|---|---|
| sub | Định danh subject do issuer cấp | Liên kết tài khoản trong phạm vi issuer/client đã thiết kế |
| name | Tên đầy đủ | Hiển thị lời chào hoặc hồ sơ khi cần tên |
| given_name, family_name | Tên và họ | Biểu mẫu hoặc tính năng cần tách trường tên |
| preferred_username | Tên người dùng hiển thị | Chỉ khi sản phẩm cần tên đăng nhập hiển thị |
| email | Địa chỉ email | Gửi thông báo hoặc liên hệ khi có mục đích rõ |
| email_verified | Trạng thái issuer đã xác minh email | Khi chính sách chấp nhận email đã xác minh làm một điều kiện |
| phone_number | Số điện thoại | Tính năng liên lạc hoặc xác minh qua điện thoại |
| phone_number_verified | Trạng thái issuer đã xác minh số điện thoại | Khi cần biết trạng thái xác minh, vẫn phải xét thời điểm và chính sách |
| address | Địa chỉ bưu chính | Giao hàng, hóa đơn hoặc yêu cầu địa chỉ cụ thể |
| birthdate | Ngày sinh | Chỉ khi có yêu cầu nghiệp vụ hoặc quy định phù hợp |
| picture | URL ảnh đại diện | Chỉ khi giao diện thực sự cần ảnh |
| locale, zoneinfo | Ngôn ngữ hoặc múi giờ | Cá nhân hóa giao diện nếu không thể lấy từ cấu hình ứng dụng |

Một ứng dụng thường chỉ cần sub để nhận diện subject, sau đó lấy dữ liệu nghiệp vụ từ API riêng khi người dùng được phép truy cập. Email không nên được dùng làm khóa tài khoản lâu dài vì email có thể thay đổi, được cấp lại hoặc chưa được xác minh.

## Dùng sub thay cho email làm định danh liên kết

Trong OIDC, cặp issuer (iss) và subject (sub) xác định subject trong ngữ cảnh issuer. Ứng dụng nên liên kết tài khoản dựa trên issuer đã xác minh và sub, thay vì giả định email là định danh bất biến.

Ví dụ bản ghi liên kết nội bộ:

~~~json
{
  "issuer": "https://identity.example.test/",
  "subject": "opaque-subject-value",
  "local_account_id": "acct_7f31"
}
~~~

Giá trị minh họa không phải định danh thật. Cần kiểm tra issuer và chữ ký ID token trước khi sử dụng sub. Không lấy sub từ token chưa xác minh hoặc từ request do client tự gửi.

Email có thể dùng để hiển thị hoặc liên hệ, nhưng không nên tự động ghép hai tài khoản chỉ vì email giống nhau. Quy trình account linking cần xác thực quyền kiểm soát cả hai tài khoản và xử lý trường hợp email chưa xác minh, thay đổi hoặc được tái cấp.

### Pairwise subject identifier

OIDC cho phép OP cấp pairwise subject identifier để cùng một người dùng có sub khác nhau ở các client hoặc sector khác nhau. Cơ chế này hạn chế việc các RP liên kết hoạt động của người dùng bằng một định danh chung.

Nếu cùng một người dùng đăng nhập vào hai ứng dụng không cần chia sẻ định danh, pairwise sub giúp mỗi ứng dụng nhận một giá trị khác nhau. Việc liên kết tài khoản giữa các ứng dụng cần một cơ chế rõ ràng được người dùng và tổ chức cho phép, không nên suy ra từ việc hai sub khác nhau.

Khi thiết kế pairwise identifier, cần hiểu sector identifier và cấu hình client theo OP. Việc thay đổi cấu hình sector có thể ảnh hưởng khả năng liên kết tài khoản hiện có; phải có kế hoạch migration nếu thay đổi.

## Đặt claim đúng nơi: ID token, access token và UserInfo

Mỗi loại dữ liệu nên được gửi đến thành phần cần nó:

| Vị trí | Mục đích | Nguyên tắc tối thiểu hóa |
|---|---|---|
| ID token | Client xác minh kết quả xác thực OIDC và subject | Chỉ yêu cầu claim cần cho client; không dùng ID token làm hồ sơ người dùng đầy đủ |
| Access token | Resource server xác minh quyền gọi API | Chỉ chứa claim cần cho authorization/API; tránh dữ liệu profile không cần thiết |
| UserInfo response | OIDC client lấy claim về người dùng qua UserInfo endpoint | Chỉ yêu cầu scope/claim cần và chỉ gọi khi có mục đích |
| API response nghiệp vụ | Trả dữ liệu tài nguyên mà người dùng được phép xem | Chỉ trả trường cần cho chức năng; kiểm tra quyền trên từng đối tượng |
| Session nội bộ | Duy trì phiên ứng dụng | Lưu định danh tham chiếu và trạng thái cần thiết, tránh sao chép toàn bộ claim vào mọi session |

### Không dùng access token làm profile người dùng

Access token được thiết kế để resource server nhận quyền truy cập. Nó không phải hồ sơ người dùng tổng quát. Nếu API chỉ cần biết subject và scope, không cần thêm email, số điện thoại, ngày sinh hoặc địa chỉ.

Với JWT access token, payload thường được mã hóa Base64URL và có thể đọc được bởi bất kỳ ai có token. Chữ ký JWS bảo vệ tính toàn vẹn và nguồn gốc theo khóa, không mã hóa nội dung. Chỉ dùng JWE khi có nhu cầu và cấu hình phù hợp; ưu tiên không đưa dữ liệu cá nhân không cần thiết vào token ngay từ đầu.

Opaque access token không để lộ claim trong nội dung token cho client, nhưng resource server hoặc authorization server vẫn có thể xử lý dữ liệu liên quan trong introspection và log. Opaque token không thay thế data minimization.

### UserInfo không phải endpoint để lấy mọi dữ liệu

UserInfo endpoint trả các claim về subject được xác thực. Client cần gửi access token phù hợp đến đúng UserInfo endpoint và xác minh sub trong response khớp với sub trong ID token theo OIDC.

Chỉ gọi UserInfo khi client cần claim chưa có trong ID token và được phép yêu cầu. Không lấy toàn bộ profile rồi lưu lại chỉ vì endpoint có thể trả về. Nếu chỉ cần tên hiển thị, không yêu cầu địa chỉ, số điện thoại hoặc ngày sinh.

## Yêu cầu claim cụ thể bằng claims parameter

OIDC hỗ trợ claims parameter trong authorization request để client mô tả claim cụ thể cần trong ID token hoặc UserInfo response, tùy khả năng provider. Cách này có thể giúp thay cho việc xin một nhóm scope profile rộng khi chỉ cần một vài thuộc tính.

Ví dụ minh họa yêu cầu email đã xác minh trong ID token:

~~~json
{
  "id_token": {
    "email": {
      "essential": true
    },
    "email_verified": {
      "essential": true
    }
  }
}
~~~

Trường essential biểu thị claim được client xem là cần thiết cho mục đích xác thực/ủy quyền đã khai báo trong request. Nó không buộc OP phải phát hành claim nếu chính sách, consent hoặc dữ liệu không cho phép. Client phải xử lý trường hợp claim không có hoặc không đáp ứng điều kiện.

Không gửi claims parameter chứa dữ liệu nhạy cảm tùy ý nếu provider không hỗ trợ hoặc không có hợp đồng rõ. Cần xác minh khả năng provider, cách xử lý consent và vị trí claim được trả về. Claims parameter không thay thế việc chọn scope tối thiểu, kiểm tra quyền và bảo vệ dữ liệu.

## Consent phải gắn với mục đích rõ ràng

Màn hình consent cần giúp người dùng hiểu ứng dụng sẽ truy cập loại dữ liệu nào và để làm gì. Một mô tả như “cho phép truy cập profile” thường quá mơ hồ nếu thực tế ứng dụng xin email, số điện thoại và địa chỉ.

Nên:

- Nhóm quyền theo chức năng và dữ liệu cụ thể.
- Giải thích mục đích sử dụng bằng ngôn ngữ dễ hiểu.
- Tách quyền bắt buộc để cung cấp chức năng khỏi quyền tùy chọn.
- Cho phép người dùng từ chối quyền tùy chọn mà vẫn dùng phần chức năng không phụ thuộc quyền đó.
- Không dùng giao diện gây hiểu nhầm để ép người dùng cấp quyền rộng.
- Cung cấp nơi xem và thu hồi kết nối/quyền đã cấp khi hệ thống hỗ trợ.
- Đồng bộ trạng thái consent với việc ngừng xử lý dữ liệu theo chính sách.

Consent OAuth/OIDC là một phần của luồng cấp quyền. Nó không tự thay thế mọi yêu cầu pháp lý về căn cứ xử lý dữ liệu, thông báo quyền riêng tư, thời hạn lưu giữ hoặc quyền của chủ thể dữ liệu. Tổ chức cần xác định nghĩa vụ áp dụng cho từng mục đích và khu vực hoạt động.

## Giảm khả năng liên kết người dùng giữa các hệ thống

Một định danh ổn định có thể giúp ứng dụng duy trì tài khoản, nhưng cũng có thể cho phép nhiều dịch vụ liên kết hành vi của cùng một người. Cần chọn mức định danh phù hợp:

- Dùng pairwise sub khi các RP không cần chia sẻ một định danh chung.
- Không phát email hoặc số điện thoại cho mọi resource server.
- Không dùng một global user ID làm claim mặc định trong mọi access token.
- Chỉ chia sẻ tenant hoặc nhóm khi API cần để thực thi policy.
- Dùng identifier nội bộ theo từng miền nghiệp vụ nếu không cần liên kết xuyên miền.
- Ghi rõ mục đích và quyền truy cập khi cần liên kết tài khoản giữa các dịch vụ.

Pseudonymous identifier vẫn có thể là dữ liệu cá nhân nếu tổ chức có thể liên kết lại với một người. Không được coi việc thay email bằng một chuỗi ngẫu nhiên là đã loại bỏ mọi nghĩa vụ bảo vệ dữ liệu.

## Bảo vệ claim và token trong log, trace và cache

Token và claim có thể xuất hiện ở nhiều nơi ngoài authorization server:

| Thành phần | Rủi ro | Biện pháp |
|---|---|---|
| Access log | Authorization header hoặc query bị ghi nguyên văn | Redact token, cookie và authorization code |
| Application log | Debug toàn bộ ID token/UserInfo | Chỉ log mã sự kiện và request ID; tránh log claim cá nhân |
| Trace/APM | Capture header/body tự động | Tắt capture credential và lọc attribute nhạy cảm |
| Cache | Claim cũ tồn tại sau khi người dùng cập nhật hoặc rút consent | TTL phù hợp, invalidation và giới hạn trường lưu |
| Analytics | Email/sub/địa chỉ bị gửi đến hệ thống phân tích | Dùng event ID giả danh và chỉ gửi thuộc tính cần thiết |
| Crash report | Memory hoặc request context chứa token | Lọc dữ liệu nhạy cảm và kiểm soát quyền truy cập báo cáo |
| Support tooling | Nhân viên hỗ trợ xem quá nhiều claim | Role-based access, masking và audit truy cập |

Không dùng access token, ID token, email hoặc số điện thoại làm correlation ID. Tạo request ID ngẫu nhiên riêng cho mục đích theo dõi. Nếu cần điều tra một subject, dùng định danh nội bộ có kiểm soát quyền truy cập và tránh ghi thông tin trực tiếp vào log phổ thông.

## Retention, cập nhật và xóa dữ liệu

Data minimization bao gồm cả thời gian lưu giữ. Claim đã nhận không nên tồn tại vô thời hạn trong cache, database hoặc bản xuất dữ liệu.

Xác định cho từng loại dữ liệu:

- Mục đích và nguồn phát hành.
- Hệ thống nào được phép lưu.
- Thời hạn lưu hoặc điều kiện xóa.
- Cách cập nhật khi claim thay đổi.
- Cách xử lý khi consent bị thu hồi hoặc tài khoản bị đóng.
- Các bản sao trong cache, search index, analytics và backup.
- Quy trình chứng minh việc xóa hoặc hạn chế xử lý khi cần.

Không phải mọi thay đổi profile đều có thể được phản ánh ngay vào access token đã phát hành. JWT tự chứa là snapshot tại thời điểm cấp; resource server có thể tiếp tục nhìn thấy claim cũ cho đến khi token hết hạn hoặc bị vô hiệu hóa theo cơ chế được hỗ trợ. Với dữ liệu thay đổi thường xuyên, nên tra cứu từ nguồn có thẩm quyền hoặc dùng token ngắn hạn và cơ chế cập nhật trạng thái.

Khi người dùng rút consent, cần xác định quyền truy cập nào bị thu hồi, dữ liệu nào phải ngừng xử lý hoặc xóa theo chính sách, và bản sao nào cần giữ vì nghĩa vụ lưu trữ hợp pháp. Thu hồi token không tự động xóa dữ liệu đã tải về trước đó.

## Ví dụ: ứng dụng đặt lịch

Một ứng dụng đặt lịch cần:

- Nhận biết người dùng đã đăng nhập.
- Hiển thị tên hoặc tên gọi thân mật nếu người dùng cho phép.
- Đọc lịch của người dùng.
- Gửi email nhắc lịch nếu người dùng bật chức năng.

Thiết kế tối thiểu có thể là:

1. Dùng OIDC với scope openid để xác thực subject.
2. Dùng sub làm khóa liên kết tài khoản nội bộ cùng issuer đã xác minh.
3. Yêu cầu scope calendars.read cho API lịch.
4. Chỉ xin email khi người dùng bật thông báo email và chức năng cần địa chỉ liên hệ.
5. Không xin address, phone, birthdate hoặc picture vì chức năng không cần.
6. Access token chỉ chứa audience, scope và subject cần cho Calendar API; không thêm email hoặc tên nếu API không dùng.
7. Nếu cần tên hiển thị, lấy claim cần thiết từ ID token/UserInfo theo chính sách, không lưu toàn bộ profile.
8. Khi người dùng tắt thông báo email, ngừng sử dụng địa chỉ email cho mục đích đó và cập nhật trạng thái consent/dữ liệu theo chính sách.
9. Log request ID và mã sự kiện, không log token hoặc email.

Ví dụ này cho thấy đăng nhập thành công không đòi hỏi ứng dụng phải nhận toàn bộ profile. Quyền đọc lịch và dữ liệu liên hệ là hai nhu cầu khác nhau, có thể được yêu cầu và quản lý riêng.

## Những lỗi thường gặp

- Xin scope profile, email, address và phone cho mọi tính năng dù không cần.
- Nhầm scope là danh sách claim được bảo đảm phát hành.
- Đưa email, số điện thoại hoặc địa chỉ vào access token chỉ để tiện cho backend.
- Dùng email làm khóa tài khoản lâu dài thay cho issuer và sub.
- Dùng một subject identifier toàn cục cho các RP không cần liên kết hoạt động.
- Giả định JWT có chữ ký thì payload đã được mã hóa.
- Gọi UserInfo rồi lưu mọi claim vào database.
- Cho rằng người dùng đã consent một lần thì ứng dụng có thể dùng dữ liệu cho mọi mục đích sau này.
- Không xử lý khi claim bị thiếu, chưa xác minh hoặc đã thay đổi.
- Không xóa claim khỏi cache sau khi consent bị thu hồi hoặc dữ liệu thay đổi.
- Ghi token, email hoặc claim cá nhân vào log/trace/analytics.
- Dùng scope offline_access như một claim nhận diện hoặc xin quyền nền mà không có nhu cầu.
- Cho rằng pseudonymous identifier không còn là dữ liệu cá nhân.

## Checklist triển khai

- [ ] Xác định mục đích cụ thể trước khi xin từng scope hoặc claim.
- [ ] Phân biệt quyền truy cập API với thuộc tính danh tính.
- [ ] Chọn scope theo hành động/resource tối thiểu; tách quyền đọc, ghi và quản trị.
- [ ] Chỉ dùng openid và các OIDC scope/claims thực sự cần.
- [ ] Không giả định scope bảo đảm provider phát hành mọi claim trong nhóm.
- [ ] Dùng issuer và sub đã xác minh để liên kết tài khoản; không dựa riêng vào email.
- [ ] Cân nhắc pairwise subject để hạn chế liên kết người dùng giữa các RP.
- [ ] Giữ access token chỉ có claim cần cho resource server; tránh PII không cần thiết.
- [ ] Nhớ rằng JWS ký không đồng nghĩa payload được mã hóa.
- [ ] Chỉ gọi UserInfo và yêu cầu claims parameter khi có mục đích rõ, provider hỗ trợ.
- [ ] Thiết kế consent minh bạch, tách quyền bắt buộc và tùy chọn.
- [ ] Redact token và claim cá nhân khỏi log, trace, analytics và crash report.
- [ ] Đặt retention, cache TTL, invalidation và quy trình xóa dữ liệu.
- [ ] Xử lý rõ claim thiếu, chưa xác minh, lỗi thời hoặc consent bị thu hồi.
- [ ] Kiểm thử để xác nhận client/resource server không nhận dữ liệu vượt mục đích.

## Tự kiểm tra

1. Scope và claim khác nhau như thế nào? Vì sao không nên xem scope là danh sách claim?
2. Vì sao một ứng dụng có thể chỉ cần openid và sub mà không cần toàn bộ profile?
3. Email khác sub ở điểm nào khi dùng để liên kết tài khoản?
4. Pairwise subject identifier giúp hạn chế liên kết hoạt động giữa các RP ra sao?
5. Vì sao access token không nên trở thành hồ sơ người dùng tổng quát?
6. Chữ ký JWS bảo vệ điều gì và không bảo vệ điều gì đối với payload?
7. claims parameter và UserInfo có thể giúp giảm dữ liệu được phát hành như thế nào?
8. Vì sao consent không thay thế việc xác định mục đích, retention và quy trình xóa dữ liệu?
9. Khi người dùng rút consent, vì sao cần xử lý cả token, cache và dữ liệu đã lưu?
10. Pseudonymous identifier có còn cần được bảo vệ như dữ liệu cá nhân trong trường hợp nào?

Người học nắm vững bài này khi có thể thiết kế authorization request với scope tối thiểu, chọn claim theo mục đích, liên kết tài khoản an toàn bằng issuer/sub, hạn chế định danh xuyên ứng dụng và kiểm soát dữ liệu từ lúc phát hành đến khi xóa.
