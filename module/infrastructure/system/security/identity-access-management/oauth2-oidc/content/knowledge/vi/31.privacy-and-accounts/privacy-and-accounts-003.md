# Consent minh bạch và mục đích sử dụng dữ liệu

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào cách giải thích và xin consent minh bạch khi một ứng dụng muốn truy cập dữ liệu hoặc thực hiện hành động thay mặt người dùng. Người dùng cần hiểu ứng dụng nào đang yêu cầu quyền, muốn truy cập loại dữ liệu nào, để làm việc gì, trong phạm vi nào và có thể rút lại quyền ra sao.

Trong OAuth 2.0, authorization server có thể yêu cầu người dùng chấp thuận một client được truy cập resource với các scope nhất định. Trong OIDC, scope còn có thể yêu cầu các nhóm thông tin nhận diện như profile hoặc email. Tuy nhiên, việc người dùng chấp thuận scope trong một giao thức không tự động chứng minh rằng mọi hoạt động xử lý dữ liệu đều có căn cứ pháp lý phù hợp. Consent trong giao thức, quyền truy cập kỹ thuật và căn cứ xử lý dữ liệu cá nhân là những khái niệm liên quan nhưng khác nhau.

Sau bài học, người học có thể:

- Phân biệt OAuth authorization consent với consent về quyền riêng tư/căn cứ xử lý dữ liệu.
- Thiết kế màn hình xin quyền nêu rõ client, dữ liệu, mục đích, phạm vi và thời hạn.
- Ánh xạ scope kỹ thuật sang mô tả dễ hiểu cho người dùng.
- Áp dụng nguyên tắc tối thiểu hóa dữ liệu và giới hạn mục đích.
- Hiểu vai trò của các OIDC scope như openid, profile, email và offline_access.
- Phân biệt yêu cầu consent tương tác với prompt=consent và prompt=none.
- Lưu bằng chứng consent có phiên bản, nguồn gốc và thời điểm.
- Xử lý thay đổi mục đích, mở rộng scope, hết hạn và rút lại consent.
- Phối hợp consent withdrawal với authorization grant, token revocation và session invalidation.
- Thiết kế audit và trang quản lý ứng dụng đã kết nối.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho web app, SPA, BFF, mobile, API và dịch vụ. Yêu cầu pháp lý cụ thể phụ thuộc quốc gia, loại dữ liệu, vai trò của tổ chức và mục đích xử lý; bài học này cung cấp nguyên tắc kỹ thuật và thiết kế, không thay thế đánh giá pháp lý. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Ba lớp cần phân biệt

Một màn hình OAuth/OIDC có thể hiển thị nút “Cho phép”, nhưng quyết định đó không nên bị hiểu là một sự đồng ý bao trùm cho mọi việc ứng dụng có thể làm với dữ liệu.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| OAuth authorization | Client được phép gọi resource nào, với quyền nào? | Ứng dụng lịch được cấp calendar.read |
| OIDC authentication/claims | Người dùng đã xác thực là ai và client yêu cầu nhóm thông tin nào? | Client yêu cầu openid và email |
| Privacy/data processing | Tổ chức xử lý dữ liệu nào, vì mục đích gì, theo căn cứ nào và trong bao lâu? | Dùng địa chỉ email để gửi thông báo lịch theo lựa chọn của người dùng |

OAuth authorization consent là một phần của quy trình cấp quyền truy cập. Authorization server có thể hiển thị consent UI, lưu lựa chọn hoặc áp dụng chính sách tin cậy đã được thiết lập. Kết quả thường được thể hiện qua authorization grant và token có scope/audience phù hợp.

Privacy consent là một loại căn cứ pháp lý có thể được dùng cho một hoạt động xử lý dữ liệu cá nhân, tùy luật áp dụng. Nếu tổ chức dựa vào consent làm căn cứ, consent cần đáp ứng các điều kiện pháp lý tương ứng, thường bao gồm việc được thông tin rõ ràng, tự nguyện, cụ thể và có thể rút lại. Một tổ chức có thể có căn cứ xử lý khác ngoài consent; không nên yêu cầu consent cho mọi hoạt động một cách máy móc.

Vì vậy:

- Một OAuth scope được cấp không tự chứng minh rằng người dùng đã đồng ý hợp lệ với mọi mục đích xử lý dữ liệu.
- Một privacy notice đã được hiển thị không tự chứng minh người dùng đã thực hiện hành động đồng ý.
- Một lần bấm “Cho phép” không nên được dùng làm sự chấp thuận vô hạn cho mục đích mới hoặc dữ liệu mới.
- Một access token hợp lệ chỉ thể hiện quyền kỹ thuật theo token và policy; nó không thay thế nghĩa vụ minh bạch, giới hạn mục đích và bảo vệ dữ liệu.

## 3. Consent trong OAuth 2.0 hoạt động ở đâu?

OAuth 2.0 tách vai trò:

- Resource Owner: thường là người dùng sở hữu dữ liệu.
- Client: ứng dụng muốn truy cập resource.
- Authorization Server: xác thực client/người dùng, áp dụng policy và cấp token.
- Resource Server: API bảo vệ dữ liệu hoặc chức năng.

Khi client yêu cầu quyền truy cập, authorization server đánh giá request theo client registration, người dùng, scope, resource, consent đã lưu và policy. Tùy hệ thống, người dùng có thể được yêu cầu chấp thuận, quản trị viên có thể cấp quyền trước hoặc authorization server có thể áp dụng chính sách first-party/trusted-client.

OAuth 2.0 không quy định một giao diện consent duy nhất cho mọi sản phẩm. Nhưng nếu giao diện được dùng để xin quyết định của người dùng, nó cần mô tả đúng quyền mà authorization server sẽ cấp. Không nên hiển thị lời giải thích rộng hơn hoặc hẹp hơn so với quyền thực tế.

Ví dụ:

1. Ứng dụng “Lịch nhóm” yêu cầu calendar.read để hiển thị lịch của người dùng.
2. Authorization server xác định client, resource và scope.
3. Màn hình consent giải thích ứng dụng sẽ đọc sự kiện lịch để hiển thị lịch nhóm.
4. Người dùng chấp thuận hoặc từ chối.
5. Authorization server cấp hoặc không cấp grant theo quyết định và policy.
6. Resource server chỉ cho phép các thao tác phù hợp với token và quyền của người dùng.

Consent không làm thay bước authorization tại resource server. Ngay cả khi client đã được cấp scope, API vẫn cần kiểm tra đối tượng cụ thể, tenant, trạng thái tài khoản và quyền nghiệp vụ.

## 4. Scope là quyền kỹ thuật, không phải lời giải thích mục đích

Scope là chuỗi định danh quyền do authorization server và resource server cùng hiểu. OAuth không quy định ý nghĩa nghiệp vụ chung cho mọi scope. Ví dụ calendar.read có thể mang ý nghĩa khác nhau giữa hai nhà cung cấp.

Một số ví dụ:

| Scope kỹ thuật | Cách giải thích có thể dùng trên UI |
|---|---|
| calendar.read | Xem các sự kiện lịch của bạn |
| calendar.write | Tạo hoặc cập nhật sự kiện lịch |
| contacts.read | Xem thông tin liên hệ |
| files.read | Đọc các tệp được cấp quyền |
| profile | Đọc một số thông tin hồ sơ cơ bản theo OIDC/provider |
| email | Đọc địa chỉ email và trạng thái xác minh nếu được cung cấp |

Không hiển thị tên scope thô như cách giải thích duy nhất. Người dùng thường không biết calendar.read hoặc offline_access có nghĩa gì. UI nên dịch scope thành hành động và dữ liệu cụ thể, đồng thời không hứa điều mà scope không bảo đảm.

Scope cũng không tự xác định toàn bộ mục đích xử lý. Ví dụ calendar.read có thể phục vụ việc hiển thị lịch, đề xuất thời gian họp hoặc phân tích hoạt động. Nếu mục đích thay đổi đáng kể, tổ chức cần đánh giá lại thông báo, căn cứ xử lý, consent và quyền truy cập.

### 4.1. Scope và resource/audience

Một scope nên gắn với resource hoặc API cụ thể. Scope orders.read dành cho Orders API không nên được hiểu là quyền đọc mọi dữ liệu trong hệ thống.

Khi có nhiều resource server:

- Xác định API đích và audience rõ ràng.
- Giải thích phạm vi dữ liệu thuộc API đó.
- Không gom nhiều quyền không liên quan vào một scope rộng.
- Tránh cấp token có thể dùng ở mọi API nếu client chỉ cần một resource.
- Resource server kiểm tra scope cùng audience và authorization nghiệp vụ.

Consent UI nên nhóm quyền theo resource hoặc chức năng để người dùng thấy ứng dụng đang xin quyền ở đâu.

## 5. Mục đích sử dụng dữ liệu phải cụ thể

Một mục đích tốt mô tả hành động mà ứng dụng sẽ thực hiện và lợi ích người dùng nhận được. “Cải thiện dịch vụ”, “cá nhân hóa trải nghiệm” hoặc “vận hành hệ thống” thường quá rộng nếu đứng một mình.

Ví dụ diễn đạt:

- Rõ hơn: “Đọc sự kiện lịch để tìm khung giờ trống và đề xuất thời gian họp.”
- Quá chung: “Truy cập dữ liệu để nâng cao trải nghiệm.”
- Rõ hơn: “Đọc địa chỉ email để gửi thông báo về lời mời tham gia lịch nhóm.”
- Quá chung: “Dùng thông tin tài khoản cho các hoạt động liên quan.”

Mỗi mục đích cần được liên kết với:

1. Loại dữ liệu được xử lý.
2. Hành động hoặc thao tác dự kiến.
3. Client hoặc đơn vị chịu trách nhiệm.
4. Resource/API và scope kỹ thuật tương ứng.
5. Nhóm người nhận dữ liệu nếu có chia sẻ.
6. Thời gian lưu giữ hoặc tiêu chí xóa.
7. Cách người dùng thay đổi lựa chọn hoặc rút lại consent khi áp dụng.

Không dùng một mục đích chung để hợp thức hóa việc thu thập dữ liệu không liên quan.

## 6. Nguyên tắc tối thiểu hóa dữ liệu

Data minimization yêu cầu chỉ thu thập và xử lý dữ liệu cần thiết cho mục đích đã xác định. Trong thiết kế OAuth/OIDC, nguyên tắc này thể hiện qua việc yêu cầu scope nhỏ nhất, giới hạn audience, giảm claims và không gọi UserInfo nếu ứng dụng không cần.

Ví dụ ứng dụng lịch:

- Nếu chỉ cần biết người dùng đã xác thực, scope openid có thể đủ cho phần xác thực OIDC.
- Nếu cần hiển thị tên, cân nhắc profile và chỉ dùng claims thực sự cần.
- Nếu cần gửi thông báo, có thể cần email; không vì thế mà yêu cầu toàn bộ profile hoặc contacts.
- Nếu không cần truy cập khi người dùng vắng mặt, không yêu cầu offline_access.

Tránh xin “all data”, “full access” hoặc quyền đọc/ghi rộng chỉ vì tiện triển khai. Quyền rộng làm tăng hậu quả khi client bị xâm nhập, token bị lộ hoặc dữ liệu bị sử dụng sai mục đích.

### 6.1. Không suy diễn quyền từ claim

ID token hoặc UserInfo có thể chứa thông tin nhận diện theo scope và policy. Việc một claim xuất hiện không đồng nghĩa ứng dụng được quyền sử dụng nó cho bất kỳ mục đích nào.

Ví dụ, có email trong ID token không tự động cho phép gửi quảng cáo. Việc xử lý email cần được đánh giá theo mục đích, thông báo và căn cứ áp dụng.

### 6.2. Claims tối thiểu

OIDC Core định nghĩa các scope chuẩn:

| Scope | Nhóm claims liên quan |
|---|---|
| openid | Yêu cầu OIDC; xác lập đây là authentication request OIDC |
| profile | Các claim hồ sơ như name, family_name, given_name, picture, locale và các claim liên quan |
| email | email và email_verified |
| address | address |
| phone | phone_number và phone_number_verified |

Provider không nhất thiết trả mọi claim trong mọi trường hợp. Claims có thể nằm trong ID token hoặc được trả qua UserInfo tùy policy và yêu cầu. Client phải xử lý việc thiếu claim một cách an toàn, không yêu cầu scope rộng hơn chỉ để tránh xử lý giá trị vắng mặt.

## 7. Các OIDC scope và consent

OIDC yêu cầu scope openid trong authentication request. Các scope chuẩn khác có thể yêu cầu nhóm claim người dùng.

### 7.1. openid

openid xác định request là OIDC authentication request. Nó cho phép client nhận ID token theo flow được sử dụng. Đây không phải quyền đọc toàn bộ hồ sơ và cũng không phải một privacy consent tổng quát.

### 7.2. profile, email, address và phone

Các scope này yêu cầu các nhóm claims tương ứng. Consent UI nên nói rõ loại thông tin có thể được chia sẻ. Nếu ứng dụng chỉ cần email để gửi thông báo, không nên yêu cầu address và phone.

### 7.3. offline_access

offline_access yêu cầu quyền nhận refresh token để client có thể lấy access token mới khi người dùng không hiện diện. Đây là quyền có tác động dài hơn một access token ngắn hạn.

Vì vậy, UI nên giải thích:

- Ứng dụng có thể tiếp tục truy cập resource trong phạm vi đã cấp khi người dùng không mở ứng dụng.
- Loại dữ liệu/resource nào có thể được truy cập.
- Cách ngắt kết nối hoặc thu hồi quyền.
- Điều gì xảy ra với dữ liệu đã được ứng dụng tải xuống trước đó.

Theo OIDC Core, việc yêu cầu offline_access gắn với yêu cầu consent và điều kiện của OP; cách xử lý cụ thể còn phụ thuộc policy và cấu hình của OP. Không giả định mọi provider luôn cấp refresh token chỉ vì scope này xuất hiện.

## 8. Thiết kế màn hình consent minh bạch

Một màn hình consent nên giúp người dùng trả lời nhanh:

- Ứng dụng nào đang yêu cầu quyền?
- Ai vận hành ứng dụng đó?
- Ứng dụng muốn truy cập dữ liệu nào?
- Mục đích sử dụng là gì?
- Quyền có cho phép đọc, tạo, sửa hay xóa?
- Quyền áp dụng cho resource nào?
- Quyền kéo dài bao lâu hoặc được duy trì qua refresh token không?
- Người dùng có thể từ chối hoặc thay đổi lựa chọn ở đâu?

Một bố cục tham khảo:

    Ứng dụng: Lịch nhóm
    Nhà phát hành: Example Collaboration

    Ứng dụng muốn:
      [x] Xem sự kiện lịch của bạn
          Để đề xuất thời gian họp phù hợp.
      [ ] Tạo và cập nhật sự kiện
          Chỉ bật nếu bạn muốn ứng dụng đặt lịch thay bạn.

    Truy cập khi bạn không mở ứng dụng:
      Không yêu cầu

    Bạn có thể ngắt kết nối ứng dụng trong phần
    Cài đặt > Ứng dụng đã kết nối.

    [Từ chối] [Cho phép]

Đây là ví dụ minh họa. Các quyền có thể chọn riêng hay phải chấp thuận theo nhóm phụ thuộc policy, đặc tả và thiết kế của authorization server. Không hiển thị checkbox có vẻ tùy chọn nếu server thực tế chỉ cấp toàn bộ scope hoặc từ chối toàn bộ request.

### 8.1. Nhận diện client

Hiển thị tên client và nhà phát hành từ thông tin registration đã được kiểm soát. Không cho client tự gửi tên thương hiệu hoặc logo tùy ý rồi hiển thị như một ứng dụng đã được xác minh.

Nếu client là bên thứ ba, cung cấp thông tin đủ để người dùng phân biệt với dịch vụ chính thức. Không dùng tên gần giống hoặc biểu tượng gây nhầm lẫn.

### 8.2. Mô tả dữ liệu bằng ngôn ngữ người dùng

Tránh các chuỗi kỹ thuật như contacts.read, user.profile hoặc offline_access đứng riêng. Hãy giải thích dữ liệu và hành động:

- “Xem tên và ảnh hồ sơ của bạn.”
- “Đọc danh bạ để chọn người nhận lời mời.”
- “Tiếp tục đồng bộ lịch khi bạn không mở ứng dụng.”

Mô tả phải khớp quyền thực tế. Không viết “chỉ xem” nếu scope cho phép chỉnh sửa.

### 8.3. Từ chối phải là lựa chọn thực sự

Không giấu nút từ chối, làm nút từ chối khó tìm hơn đáng kể hoặc dùng câu chữ gây áp lực. Không mặc định bật các quyền tùy chọn nếu lựa chọn đó không cần thiết.

Nếu một scope là bắt buộc để cung cấp chức năng người dùng yêu cầu, giải thích vì sao. Nếu có thể cung cấp chức năng cốt lõi với ít quyền hơn, cho phép người dùng tiếp tục với phạm vi hẹp hơn khi kiến trúc hỗ trợ.

## 9. Granular consent và nhóm quyền

Granular consent cho phép người dùng quyết định theo từng nhóm quyền hoặc mục đích thay vì một lựa chọn bao trùm. Nó có thể tăng tính minh bạch, nhưng chỉ hữu ích khi các lựa chọn thực sự được thực thi.

Ví dụ:

| Nhóm | Quyền | Mục đích | Có thể từ chối riêng? |
|---|---|---|---|
| Lịch | calendar.read | Đề xuất thời gian họp | Có nếu chức năng khác vẫn hoạt động |
| Lịch | calendar.write | Tạo sự kiện thay người dùng | Có thể tùy chức năng |
| Hồ sơ | profile | Hiển thị tên/ảnh | Có nếu không cần |
| Thông báo | email | Gửi thông báo qua email | Có thể có kênh thay thế |

Không phải mọi authorization server đều hỗ trợ partial consent hoặc bỏ một số scope rồi tiếp tục. Nếu server chỉ cấp toàn bộ request, UI không được giả vờ cho người dùng chọn từng quyền.

Khi có granular consent:

- Lưu từng quyết định theo scope hoặc purpose phù hợp.
- Cấp token chỉ chứa quyền được chấp thuận.
- Không dùng một lựa chọn chấp thuận cho mục đích khác.
- Khi client yêu cầu thêm quyền, chỉ hỏi lại cho phần mới nếu policy cho phép.
- Không âm thầm mở rộng grant hiện có.

## 10. OIDC prompt và việc yêu cầu consent

OIDC định nghĩa tham số prompt để client yêu cầu OP áp dụng một cách tương tác nhất định.

### 10.1. prompt=consent

prompt=consent yêu cầu OP hiển thị bước consent, kể cả khi người dùng đã từng chấp thuận theo trạng thái mà OP lưu. Nó có thể được dùng khi client cần người dùng xem lại quyền hoặc khi policy yêu cầu xác nhận lại.

Ví dụ:

    GET /authorize?
      response_type=code
      &scope=openid%20profile%20email
      &client_id=calendar-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &prompt=consent

OP xử lý theo OIDC Core và policy. Client không thể dùng prompt=consent để buộc OP cấp quyền; người dùng vẫn có thể từ chối và OP vẫn áp dụng các kiểm soát của mình.

### 10.2. prompt=none

prompt=none yêu cầu OP không hiển thị giao diện tương tác. Nếu cần đăng nhập, chọn tài khoản hoặc consent mà không thể hoàn tất im lặng, OP trả lỗi thích hợp như login_required, consent_required hoặc interaction_required.

Client phải xử lý các lỗi này bằng cách khởi tạo một flow tương tác phù hợp. Không được bỏ qua lỗi hoặc tự coi người dùng đã chấp thuận.

### 10.3. prompt không phải bằng chứng consent

Việc gửi prompt=consent chỉ là yêu cầu hiển thị consent; nó không chứng minh người dùng đã chấp thuận. Bằng chứng phải đến từ kết quả authorization server và record consent đáng tin cậy.

Tương tự, prompt=none không có nghĩa consent đã tồn tại. OP có thể trả consent_required nếu cần tương tác.

## 11. Khi nào cần hỏi lại consent?

Không nên hỏi lại mỗi lần người dùng đăng nhập nếu không có thay đổi đáng kể và policy cho phép ghi nhớ consent. Việc hỏi quá thường xuyên gây mệt mỏi và làm người dùng bấm chấp thuận theo thói quen.

Những tình huống có thể cần đánh giá lại:

- Client yêu cầu scope mới hoặc quyền mạnh hơn.
- Audience/resource mới được thêm.
- Mục đích sử dụng dữ liệu thay đổi đáng kể.
- Thời hạn hoặc loại truy cập thay đổi, ví dụ chuyển sang truy cập offline.
- Chính sách, thông tin nhà phát hành hoặc bên nhận dữ liệu thay đổi.
- Consent cũ hết hạn hoặc bị thu hồi.
- Quy định pháp lý hoặc policy tổ chức yêu cầu xác nhận lại.

Authorization server quyết định có cần consent UI dựa trên grant hiện có và policy. Ứng dụng xử lý dữ liệu cần đánh giá riêng liệu thay đổi đó có yêu cầu thông báo hoặc căn cứ xử lý mới hay không.

Không dùng một lần consent cũ để suy ra quyền cho scope chưa từng được chấp thuận.

## 12. Lưu bằng chứng consent

Consent record cần đủ thông tin để giải thích ai đã quyết định, cho client nào, với dữ liệu/mục đích nào, theo phiên bản thông tin nào và vào thời điểm nào.

Một record khái niệm:

    consent_record:
      consent_id
      subject_reference
      client_id
      issuer
      resource_or_audience
      granted_scopes
      purpose_ids
      data_categories
      notice_version
      consent_ui_version
      decision
      captured_at
      expires_at
      withdrawn_at
      source
      policy_version

Các trường này là gợi ý thiết kế, không phải schema bắt buộc của OAuth. Chọn định danh subject và cách lưu phù hợp với privacy policy, retention và quyền truy cập nội bộ.

### 12.1. Record phải phản ánh đúng quyết định

Lưu:

- Người dùng hoặc subject reference đã được xác minh.
- Client ID và issuer.
- Resource/audience được chấp thuận.
- Scope thực tế được cấp.
- Mục đích và nhóm dữ liệu đã giải thích.
- Phiên bản notice/consent UI.
- Thời điểm, nguồn và kết quả quyết định.
- Trạng thái hiện tại và thông tin rút lại nếu có.

Không chỉ lưu một boolean consent=true nếu hệ thống cần phân biệt client, resource, scope, purpose hoặc phiên bản.

### 12.2. Không lưu credential trong consent record

Không lưu access token, refresh token, authorization code, session cookie hoặc client secret trong consent record. Nếu cần liên kết tới grant/token family, dùng identifier nội bộ hoặc reference không tiết lộ credential.

Consent record có thể chứa dữ liệu cá nhân và cần được bảo vệ bằng access control, encryption, retention policy và audit. Không phải mọi nhân viên vận hành đều cần xem nội dung consent của mọi người dùng.

## 13. Thay đổi scope và mục đích

Khi client yêu cầu thêm scope, authorization server phải đánh giá quyền mới. Ví dụ ứng dụng trước đây chỉ có contacts.read, nay yêu cầu contacts.write để sửa danh bạ.

Quy trình tốt:

1. Xác định chức năng mới và lý do cần quyền.
2. Xác định dữ liệu, thao tác và resource liên quan.
3. Cập nhật mô tả mục đích và thông tin quyền.
4. Yêu cầu scope mới qua authorization request.
5. Hiển thị consent cho phần quyền mới khi policy yêu cầu.
6. Cấp token theo scope thực tế được chấp thuận.
7. Lưu consent/grant version mới và audit thay đổi.

Không nên yêu cầu toàn bộ scope cũ cộng mọi scope mới nếu chỉ một chức năng cần quyền bổ sung. Có thể dùng authorization request với scope thích hợp theo grant và policy, nhưng phải bảo đảm không vô tình làm mất hoặc mở rộng quyền hiện có.

Nếu mục đích xử lý thay đổi nhưng scope kỹ thuật không đổi, vẫn cần đánh giá nghĩa vụ thông báo và căn cứ xử lý. Scope không mô tả đầy đủ mọi hoạt động xử lý dữ liệu.

## 14. Rút lại consent và thu hồi quyền

Người dùng cần có cách dễ tìm để ngắt kết nối ứng dụng hoặc rút lại lựa chọn khi consent là căn cứ áp dụng. Hệ thống phải xác định những trạng thái cần thay đổi:

- Consent record.
- Authorization grant tại authorization server.
- Refresh token và token family.
- Access token đang còn hiệu lực.
- RP session hoặc phiên ứng dụng.
- Dữ liệu đã được client tải xuống trước đó.
- Các bản sao dữ liệu hoặc bên nhận tiếp theo theo quy trình xử lý dữ liệu.

Rút lại consent cho một mục đích xử lý dữ liệu không tự động xóa mọi bản sao dữ liệu ở client. Tổ chức cần quy trình riêng để dừng xử lý, xóa hoặc lưu trữ theo căn cứ và nghĩa vụ áp dụng.

### 14.1. Token revocation

OAuth Token Revocation (RFC 7009) cung cấp endpoint để client yêu cầu authorization server thu hồi token. Client có thể gửi refresh token hoặc access token nếu server hỗ trợ loại token đó.

Khi người dùng ngắt kết nối:

1. Đánh dấu consent/grant không còn hiệu lực theo policy.
2. Thu hồi refresh token hoặc token family liên quan.
3. Thu hồi access token nếu server hỗ trợ và cần thiết.
4. Invalidate session của ứng dụng nếu phiên đó phụ thuộc quyền vừa bị rút.
5. Ngừng các tác vụ nền và lịch đồng bộ dùng grant đó.
6. Ghi audit event không chứa token.

### 14.2. Thu hồi không nhất thiết có hiệu lực tức thời ở mọi API

Nếu access token là JWT tự chứa và resource server chỉ kiểm tra chữ ký cùng exp, token đã phát hành có thể tiếp tục được chấp nhận đến khi hết hạn. Thu hồi refresh token ngăn cấp token mới nhưng không tự làm mọi JWT access token biến mất khỏi mọi resource server ngay lập tức.

Để giảm cửa sổ này, hệ thống có thể:

- Dùng access token ngắn hạn.
- Dùng opaque token với introspection và cache TTL phù hợp.
- Dùng denylist hoặc trạng thái revoke được đồng bộ nếu kiến trúc cần.
- Invalidate session tại API/BFF.
- Kiểm tra authorization grant hoặc entitlement ở các thao tác nhạy cảm.

Giao diện không nên khẳng định “mọi truy cập đã dừng ngay lập tức” nếu hệ thống chưa có cơ chế đảm bảo điều đó. Hãy giải thích trạng thái thực tế và thời gian hiệu lực còn lại khi cần.

## 15. Trang quản lý ứng dụng đã kết nối

Người dùng nên có một nơi xem và quản lý các client đã được cấp quyền. Trang này có thể hiển thị:

- Tên ứng dụng và nhà phát hành.
- Ngày kết nối gần nhất hoặc ngày cấp quyền.
- Resource/API mà ứng dụng có thể truy cập.
- Nhóm dữ liệu và scope đã chấp thuận.
- Mục đích sử dụng đã công bố.
- Trạng thái truy cập offline/refresh nếu có.
- Lựa chọn ngắt kết nối hoặc thu hồi quyền.

Ví dụ:

| Ứng dụng | Quyền hiện tại | Trạng thái |
|---|---|---|
| Lịch nhóm | Xem sự kiện lịch | Đang kết nối |
| Ứng dụng ảnh | Xem ảnh đã chọn | Đang kết nối |
| Công cụ báo cáo | Đọc báo cáo, không có quyền sửa | Đang kết nối |

Không hiển thị raw token hoặc session ID trên trang này. Nếu người dùng chọn ngắt kết nối, xác nhận rõ client nào sẽ mất quyền và xử lý revoke phía server.

## 16. Admin consent và ứng dụng doanh nghiệp

Trong môi trường tổ chức, quản trị viên có thể cấp quyền cho client thay mặt người dùng hoặc tenant theo policy. Đây thường được gọi là admin consent.

Admin consent cần:

- Xác định tenant và phạm vi người dùng bị ảnh hưởng.
- Hiển thị quyền ứng dụng yêu cầu và mức độ nhạy cảm.
- Phân biệt quyền delegated thay mặt người dùng với application permissions chạy bằng danh tính ứng dụng.
- Kiểm tra publisher/client registration và quy trình phê duyệt.
- Lưu audit người phê duyệt, thời điểm, scope, resource và policy version.
- Có quy trình revoke và review định kỳ.

Admin consent không đồng nghĩa mọi người dùng đã tự nguyện đưa ra privacy consent cho mọi mục đích. Tổ chức vẫn cần xác định vai trò, căn cứ xử lý, thông báo và quyền của chủ thể dữ liệu theo quy định áp dụng.

### 16.1. Delegated permissions và application permissions

Delegated permission cho phép client gọi API thay mặt người dùng đã đăng nhập; quyền hiệu lực thường phụ thuộc cả quyền của người dùng và scope được cấp.

Application permission cho phép workload gọi API bằng danh tính ứng dụng, không có người dùng đang đăng nhập trong từng request. Đây là quyền có tác động rộng và thường cần quản trị viên phê duyệt.

Consent UI và quản trị quyền cần thể hiện sự khác nhau này. Không mô tả application permission như thể người dùng cá nhân đang cấp quyền cho một hành động trong phiên của họ.

## 17. Service-to-service và consent của người dùng

Client Credentials thường không có người dùng cuối tham gia ở thời điểm cấp token. Vì vậy không có OAuth end-user consent screen trong mỗi lần lấy token.

Điều đó không có nghĩa workload được phép xử lý mọi dữ liệu. Quyền của workload cần được thiết lập qua client registration, workload identity, quản trị, hợp đồng, policy và các căn cứ xử lý dữ liệu liên quan.

Với dịch vụ gọi API thay mặt người dùng, cần giữ ngữ cảnh subject/actor và áp dụng delegated authorization phù hợp. Không chuyển sang application permission rộng chỉ để tránh triển khai consent hoặc delegation.

## 18. Thông báo quyền riêng tư và consent

Privacy notice giải thích cách tổ chức xử lý dữ liệu. Consent là một hành động lựa chọn khi consent được dùng làm căn cứ hoặc khi giao thức yêu cầu người dùng chấp thuận quyền. Hai thành phần có thể xuất hiện cùng nhau nhưng không đồng nhất.

Thông tin nên dễ tìm và dễ hiểu:

- Đơn vị chịu trách nhiệm xử lý dữ liệu.
- Loại dữ liệu và nguồn thu thập.
- Mục đích xử lý.
- Bên nhận hoặc nhóm bên nhận nếu có.
- Thời gian lưu giữ hoặc tiêu chí xác định.
- Quyền của người dùng và cách thực hiện.
- Cách rút lại consent nếu áp dụng.
- Hậu quả thực tế của việc từ chối hoặc rút lại.

Không dùng một liên kết privacy notice dài để thay cho mô tả ngắn ngay trên màn hình consent. Màn hình nên tóm tắt quyết định đang được yêu cầu; notice cung cấp chi tiết bổ sung.

## 19. Dark patterns và consent fatigue

Dark pattern là thiết kế giao diện gây hiểu nhầm hoặc gây áp lực để người dùng đưa ra lựa chọn có lợi cho nhà cung cấp. Một số ví dụ:

- Nút “Cho phép” nổi bật còn “Từ chối” bị giấu.
- Dùng câu chữ gây sợ hãi hoặc khiến người dùng nghĩ tài khoản sẽ bị khóa nếu từ chối một quyền không bắt buộc.
- Chọn sẵn các quyền không cần thiết.
- Gộp nhiều mục đích không liên quan vào một lần chấp thuận.
- Làm quy trình rút lại khó hơn đáng kể so với cấp quyền.
- Hỏi lại quá thường xuyên khiến người dùng chấp thuận theo thói quen.

Thiết kế tốt:

- Trình bày hai lựa chọn rõ ràng và cân bằng.
- Chỉ hỏi quyền khi người dùng bắt đầu chức năng cần quyền đó.
- Nêu lý do cụ thể và lợi ích liên quan.
- Cho phép từ chối quyền tùy chọn.
- Chỉ hỏi lại khi quyền/mục đích thay đổi hoặc policy yêu cầu.
- Cung cấp trang quản lý và thu hồi dễ truy cập.

Consent fatigue làm giảm chất lượng quyết định. Hỏi ít hơn nhưng đúng thời điểm và giải thích chính xác thường tốt hơn việc hiển thị một màn hình dài cho mọi lần sử dụng.

## 20. Audit, log và bảo vệ bằng chứng consent

Audit cần chứng minh quyết định và thay đổi trạng thái mà không làm lộ credential.

Một audit event có thể ghi:

- Subject reference hoặc định danh đã được pseudonymize.
- Client ID, issuer và tenant.
- Resource/audience và scope.
- Purpose ID và phiên bản notice.
- Quyết định grant/deny/withdraw.
- Thời điểm và nguồn tương tác.
- Consent ID hoặc authorization grant reference.
- Kết quả revoke và trạng thái đồng bộ.

Không ghi:

- Access token hoặc refresh token nguyên vẹn.
- Authorization code hoặc PKCE verifier.
- Cookie phiên, session ID hoặc client secret.
- Toàn bộ payload UserInfo nếu không cần cho audit.

Audit record cần có integrity protection, access control, retention và khả năng truy xuất theo quy trình. Chỉ ghi “user clicked allow” mà không lưu client/scope/purpose/version có thể không đủ để giải thích quyền đã cấp.

## 21. Ví dụ end-to-end

Giả sử người dùng kết nối ứng dụng “Lịch nhóm” với tài khoản OIDC.

1. Ứng dụng yêu cầu scope openid và calendar.read.
2. Authorization server xác minh client, redirect URI, state, PKCE và policy.
3. Consent screen hiển thị “Lịch nhóm” muốn xem sự kiện để đề xuất thời gian họp.
4. Người dùng chấp thuận.
5. Authorization server lưu grant theo client, subject, resource và scope; phát authorization code.
6. Client đổi code lấy token; token có audience phù hợp và scope đã được cấp.
7. Lịch nhóm gọi Calendar API; API xác minh token và quyền truy cập từng sự kiện.
8. Người dùng vào trang tài khoản và chọn ngắt kết nối Lịch nhóm.
9. Authorization server đánh dấu grant/consent không còn hiệu lực theo policy, thu hồi refresh token và phát tín hiệu revoke.
10. Lịch nhóm dừng đồng bộ; API áp dụng trạng thái revoke hoặc chờ access token ngắn hạn hết hạn theo thiết kế.
11. Dữ liệu đã sao chép được xử lý theo retention/deletion policy và nghĩa vụ áp dụng.

Luồng này cho thấy consent UI, token issuance, API authorization và data lifecycle là các phần phối hợp. Không có một bước nào tự thay thế tất cả phần còn lại.

## 22. Các lỗi triển khai thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Coi OAuth consent là privacy consent cho mọi mục đích | Không đánh giá đúng căn cứ và nghĩa vụ xử lý dữ liệu | Tách authorization decision khỏi privacy/legal assessment |
| Chỉ hiển thị raw scope | Người dùng không hiểu quyền | Dùng mô tả hành động và dữ liệu cụ thể |
| Xin scope quá rộng | Tăng tác động khi token/client bị lộ | Least privilege và granular scopes |
| Dùng mục đích chung chung | Người dùng không hiểu dữ liệu được dùng ra sao | Nêu mục đích cụ thể, liên kết với data category |
| Yêu cầu offline_access mặc định | Duy trì truy cập khi người dùng vắng mặt mà không cần thiết | Chỉ yêu cầu khi có chức năng rõ và giải thích riêng |
| Hiển thị checkbox tùy chọn nhưng server cấp tất cả | Giao diện không phản ánh quyết định thực tế | Chỉ hiển thị lựa chọn được hỗ trợ và thực thi |
| Không lưu phiên bản notice/consent | Không biết người dùng đã thấy nội dung nào | Lưu notice_version và consent_ui_version |
| Chỉ lưu consent=true | Không biết client/scope/purpose nào được chấp thuận | Lưu record có phạm vi và thời điểm |
| Thêm scope mới mà không đánh giá lại | Mở rộng quyền ngoài mong đợi | Đánh giá scope, purpose và yêu cầu consent mới |
| Rút consent nhưng không revoke grant/token | Client tiếp tục gọi API | Phối hợp consent status, grant revoke, token revoke và API policy |
| Tuyên bố revoke JWT tức thời | API vẫn có thể chấp nhận JWT đến exp | Dùng short lifetime, introspection hoặc revoke state |
| Không có trang quản lý ứng dụng | Người dùng khó biết và thu hồi quyền | Cung cấp connected-apps management |
| Gộp admin consent với user consent | Nhầm người phê duyệt và phạm vi tác động | Ghi rõ delegated/application permission và tenant scope |
| Log toàn bộ token response | Rò rỉ credential và dữ liệu | Redact token và lưu audit reference |

## 23. Checklist thiết kế consent

- [ ] Phân biệt OAuth authorization consent với privacy consent/căn cứ xử lý dữ liệu.
- [ ] Xác định client, publisher, issuer, resource và audience rõ ràng.
- [ ] Ánh xạ từng scope sang dữ liệu và hành động dễ hiểu.
- [ ] Mô tả mục đích cụ thể, không dùng cụm từ quá chung.
- [ ] Chỉ yêu cầu scope cần cho chức năng hiện tại.
- [ ] Phân biệt quyền đọc, tạo, sửa, xóa và truy cập offline.
- [ ] OIDC scope openid được dùng đúng; profile/email/address/phone chỉ yêu cầu khi cần.
- [ ] offline_access được giải thích và chỉ yêu cầu khi có nhu cầu thực tế.
- [ ] UI không hứa quyền hẹp hơn scope thực tế.
- [ ] Nút từ chối và cho phép được trình bày công bằng.
- [ ] Granular consent chỉ được cung cấp khi server thực sự thực thi partial grant.
- [ ] Có quy trình đánh giá lại khi scope, resource hoặc mục đích thay đổi.
- [ ] Lưu consent record với subject/client/resource/scope/purpose/version/time/decision.
- [ ] Không lưu token, code, cookie hoặc secret trong consent record.
- [ ] Có trang xem và ngắt kết nối ứng dụng đã cấp quyền.
- [ ] Withdrawal phối hợp grant revocation, refresh/access token, session và tác vụ nền.
- [ ] Giải thích giới hạn thời gian thu hồi nếu access token tự chứa còn hiệu lực.
- [ ] Admin consent được phân biệt với quyết định của từng người dùng.
- [ ] Service-to-service permissions có policy quản trị riêng.
- [ ] Audit có integrity, access control, retention và redaction.

## 24. Bài tập thực hành

1. Một ứng dụng yêu cầu openid, profile, email và contacts.read nhưng chỉ dùng email để gửi thông báo. Đề xuất scope tối thiểu và giải thích vì sao.
2. Phân biệt quyết định OAuth cấp calendar.read với privacy consent cho việc phân tích thói quen sinh hoạt từ lịch.
3. Thiết kế consent screen cho ứng dụng cần đọc danh bạ để gửi lời mời. Nêu client, dữ liệu, mục đích, quyền và lựa chọn từ chối.
4. Một ứng dụng thêm offline_access sau khi người dùng đã cấp calendar.read. Xác định những gì cần đánh giá và thông tin cần giải thích lại.
5. Người dùng rút lại consent nhưng access token JWT còn hiệu lực 10 phút. Mô tả những biện pháp để giảm cửa sổ truy cập và cách thông báo chính xác.
6. Một doanh nghiệp cấp admin consent cho application permission đọc toàn bộ tệp trong tenant. Liệt kê kiểm soát quản trị và audit cần có.
7. Thiết kế consent record có version để chứng minh người dùng đã chấp thuận scope và purpose cụ thể mà không lưu token.
8. Một consent UI có nút từ chối bị giấu trong liên kết phụ. Phân tích vì sao thiết kế này làm suy giảm tính tự nguyện và cách sửa.

## 25. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| OAuth authorization consent | Quyết định cho phép client truy cập resource theo scope/policy |
| Privacy consent | Sự đồng ý có thể được dùng làm căn cứ xử lý dữ liệu cá nhân theo luật áp dụng |
| Legal basis | Căn cứ pháp lý cho hoạt động xử lý dữ liệu |
| Scope | Định danh quyền kỹ thuật trong OAuth |
| Purpose limitation | Giới hạn xử lý dữ liệu theo mục đích đã xác định |
| Data minimization | Chỉ xử lý dữ liệu cần thiết |
| Granular consent | Cho phép quyết định theo từng nhóm quyền/mục đích |
| offline_access | OIDC scope yêu cầu truy cập offline/refresh token theo policy |
| prompt=consent | Yêu cầu OP hiển thị bước consent |
| prompt=none | Yêu cầu OP không hiển thị tương tác |
| Consent record | Bản ghi quyết định consent và ngữ cảnh liên quan |
| Withdrawal | Rút lại consent hoặc lựa chọn đã đưa ra |
| Token revocation | Thu hồi token theo cơ chế authorization server |
| Admin consent | Quyết định cấp quyền ở cấp quản trị/tổ chức |
| Delegated permission | Quyền client sử dụng thay mặt người dùng |
| Application permission | Quyền workload sử dụng bằng danh tính ứng dụng |
| Consent fatigue | Mệt mỏi do bị hỏi chấp thuận quá thường xuyên |
| Dark pattern | Thiết kế gây hiểu nhầm hoặc gây áp lực để người dùng chọn theo hướng nhà cung cấp muốn |

Consent minh bạch cần kết nối đúng quyền kỹ thuật với dữ liệu và mục đích sử dụng. OAuth/OIDC giúp thể hiện client, scope, resource và grant; nó không tự quyết định căn cứ pháp lý cho mọi hoạt động xử lý dữ liệu. Hãy xin quyền tối thiểu, giải thích bằng ngôn ngữ người dùng, lưu bằng chứng có phiên bản và cung cấp cách rút lại dễ tìm. Khi quyền bị rút, cần phối hợp grant, token, session, tác vụ nền và vòng đời dữ liệu, đồng thời mô tả trung thực giới hạn thời gian thu hồi của hệ thống.
