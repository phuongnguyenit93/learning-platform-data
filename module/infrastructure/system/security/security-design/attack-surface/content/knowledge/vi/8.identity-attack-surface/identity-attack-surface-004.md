# Account recovery

Account recovery (khôi phục tài khoản) là tập hợp quy trình giúp người dùng lấy lại quyền truy cập khi quên mật khẩu, mất thiết bị xác thực, mất recovery code, thay đổi số điện thoại hoặc nghi ngờ thông tin đăng nhập đã bị chiếm đoạt. Quy trình này có thể bao gồm đặt lại mật khẩu, đăng ký lại phương thức xác thực đa yếu tố (MFA), khôi phục passkey, xác minh danh tính hoặc chuyển yêu cầu tới bộ phận hỗ trợ.

Trong identity attack surface, account recovery là một điểm vào có đặc quyền cao. Người yêu cầu thường không còn sử dụng được yếu tố xác thực chính, nên hệ thống phải quyết định bằng chứng nào đủ để xác nhận họ là chủ tài khoản. Nếu quy trình khôi phục yếu hơn đáng kể so với đăng nhập bình thường, kẻ tấn công có thể bỏ qua MFA hoặc mật khẩu bằng cách nhắm vào email, số điện thoại, recovery code hay nhân viên hỗ trợ.

Thiết kế tốt cần cân bằng khả năng khôi phục hợp pháp với mức độ bảo đảm danh tính. Mỗi phương thức phải có phạm vi, mức rủi ro, bằng chứng, giới hạn và quy trình giám sát rõ ràng. Khôi phục tài khoản cần được xem như một phần của vòng đời danh tính, có thể làm thay đổi quyền truy cập và phải để lại dấu vết kiểm toán.

## 1. Account recovery trong identity attack surface

Một tài khoản thường có nhiều đường khôi phục:

- Đặt lại mật khẩu qua email đã xác minh.
- Xác minh bằng số điện thoại hoặc mã OTP.
- Dùng recovery code được tạo trước.
- Dùng một passkey hoặc security key dự phòng.
- Xác minh bằng một thiết bị hoặc phiên đăng nhập còn tin cậy.
- Nhờ help desk hoặc quản trị viên xác minh theo quy trình.
- Khôi phục qua nhà cung cấp danh tính (Identity Provider - IdP) trong môi trường SSO.
- Xoay vòng credential hoặc khôi phục quyền cho tài khoản dịch vụ theo quy trình vận hành.

Mỗi đường khôi phục có thể trở thành điểm yếu riêng. Ví dụ, tài khoản sử dụng passkey chống phishing nhưng lại cho phép reset MFA chỉ bằng một cuộc gọi tới help desk có thể bị chiếm qua quy trình hỗ trợ. Tương tự, email khôi phục có thể trở thành đường vào nếu hộp thư đó không được bảo vệ đủ mạnh.

Cần lập inventory các phương thức khôi phục cùng với phương thức đăng nhập. Với mỗi phương thức, ghi nhận:

- Loại tài khoản và nhóm người dùng được áp dụng.
- Yếu tố hoặc bằng chứng được chấp nhận.
- Kênh thực hiện và hệ thống phụ trách.
- Mức bảo đảm danh tính cần đạt.
- Điều kiện được phép khôi phục và trường hợp phải chuyển cấp.
- Thời hạn, giới hạn số lần và cách chống lạm dụng.
- Hành động sau khi khôi phục như thu hồi phiên, thông báo và rà soát.
- Owner nghiệp vụ, owner kỹ thuật và nguồn bằng chứng kiểm toán.

## 2. Các tình huống khôi phục phổ biến

| Tình huống | Nhu cầu | Rủi ro cần xem xét |
|---|---|---|
| Quên mật khẩu | Đặt mật khẩu mới sau khi xác minh quyền kiểm soát tài khoản | Account enumeration, token reset bị lộ hoặc bị dùng lại |
| Mất điện thoại có MFA | Đăng ký phương thức MFA mới | Kẻ tấn công lợi dụng quy trình thay thiết bị |
| Mất passkey hoặc security key | Dùng phương thức dự phòng hoặc xác minh nâng cao | Hạ cấp từ xác thực phishing-resistant sang kênh yếu |
| Mất recovery code | Chứng minh danh tính bằng phương thức khác và tạo bộ mã mới | Mã cũ còn hiệu lực hoặc bị lộ |
| Mất quyền truy cập email/số điện thoại | Thay đổi kênh liên lạc đã xác minh | Kẻ tấn công đổi kênh để kiểm soát các lần khôi phục sau |
| Nghi ngờ tài khoản bị chiếm | Khóa hoặc hạn chế tài khoản, xác minh và phục hồi an toàn | Kẻ tấn công vẫn giữ phiên, token hoặc yếu tố cũ |
| Nhân viên nghỉ việc hoặc đổi vai trò | Chuyển giao hoặc thu hồi quyền | Quy trình recovery bị dùng để giữ quyền sau khi quan hệ lao động kết thúc |
| Tài khoản quản trị bị mất yếu tố | Khôi phục quyền quản trị có kiểm soát | Tác động lớn tới tenant, hệ thống và dữ liệu |
| Tài khoản SSO | Khôi phục tại IdP có thẩm quyền | Reset cục bộ không đồng bộ hoặc bypass chính sách IdP |
| Tài khoản dịch vụ | Xoay vòng secret/certificate và cập nhật workload | Credential cũ vẫn hoạt động hoặc mất phụ thuộc tự động |

Không nên dùng một quy trình duy nhất cho mọi loại tài khoản. Tài khoản người dùng thông thường, tài khoản quản trị, tài khoản có quyền tài chính và tài khoản dịch vụ có mức tác động khác nhau. Phương thức recovery cần tương xứng với quyền và dữ liệu mà tài khoản có thể truy cập.

## 3. Xác minh danh tính trước khi khôi phục

Mục tiêu của recovery là xác minh người yêu cầu có quyền kiểm soát tài khoản hoặc có thẩm quyền đại diện cho chủ tài khoản. Một địa chỉ email, số điện thoại hoặc thông tin cá nhân đơn lẻ không phải lúc nào cũng đủ để chứng minh điều đó.

Có thể sử dụng nhiều loại bằng chứng:

- **Yếu tố dự phòng đã đăng ký:** recovery code, security key thứ hai hoặc passkey trên thiết bị khác.
- **Phiên còn tin cậy:** phiên đã xác thực trước đó có thể thực hiện step-up authentication để thay đổi yếu tố.
- **Kênh liên lạc đã xác minh:** email hoặc số điện thoại được đăng ký từ trước, với mức bảo đảm phù hợp.
- **Xác minh danh tính nâng cao:** quy trình có giám sát hoặc bằng chứng theo chính sách của tổ chức khi tài khoản có tác động cao.
- **Xác nhận của tổ chức:** với tài khoản doanh nghiệp, xác nhận từ quản trị viên hoặc người quản lý được chỉ định theo quy trình độc lập.
- **Bằng chứng từ nhà cung cấp danh tính:** trạng thái và sự kiện xác minh được IdP có thẩm quyền cung cấp.

Cần đánh giá độ tin cậy của từng bằng chứng. Việc biết tên, ngày sinh, chức danh, địa chỉ hoặc thông tin công khai thường không chứng minh người yêu cầu đang kiểm soát tài khoản. Các câu hỏi bảo mật dựa trên thông tin cá nhân dễ đoán hoặc tìm thấy công khai không nên được xem là yếu tố xác minh mạnh.

Với tài khoản có quyền cao, nên yêu cầu bằng chứng độc lập hoặc quy trình phê duyệt bổ sung. Không để chính kênh đang được yêu cầu thay đổi trở thành bằng chứng duy nhất cho việc thay đổi đó. Ví dụ, nếu người dùng đã mất quyền truy cập email, không nên chỉ gửi mã tới một email mới do người yêu cầu vừa cung cấp.

## 4. Khôi phục mật khẩu an toàn

Luồng reset mật khẩu thường bắt đầu khi người dùng nhập username hoặc địa chỉ email. Hệ thống cần tránh tiết lộ tài khoản có tồn tại hay không, đồng thời bảo vệ mã đặt lại.

Một quy trình tham khảo:

1. Người dùng gửi yêu cầu qua giao diện chính thức.
2. Hệ thống trả thông báo chung, không tiết lộ tài khoản có tồn tại hoặc trạng thái tài khoản.
3. Nếu tài khoản hợp lệ và đủ điều kiện, hệ thống gửi hướng dẫn tới kênh đã xác minh trước đó.
4. Người dùng mở liên kết hoặc nhập mã khôi phục.
5. Server kiểm tra token, thời hạn, tài khoản đích, mục đích và trạng thái sử dụng.
6. Người dùng đặt mật khẩu mới theo chính sách.
7. Token bị vô hiệu hóa ngay sau khi sử dụng thành công.
8. Hệ thống thông báo thay đổi và thực hiện chính sách thu hồi phiên.
9. Sự kiện được ghi vào audit log và liên kết với hồ sơ tài khoản.

Token reset cần được tạo bằng bộ sinh số ngẫu nhiên mật mã, có entropy đủ mạnh, gắn với đúng tài khoản và mục đích, có thời hạn ngắn và chỉ dùng một lần. Server nên lưu dạng hash của token thay vì giá trị có thể sử dụng trực tiếp. Khi phát hành token mới, cần vô hiệu hóa token cũ theo chính sách để tránh nhiều liên kết còn hiệu lực.

Nếu token được truyền trong URL, cần giảm nguy cơ rò rỉ qua access log, browser history, analytics và Referer. Trang reset không nên tải script hoặc nội dung bên thứ ba không cần thiết; đặt Referrer-Policy phù hợp, tránh log query string nhạy cảm và không chuyển tiếp token sang domain khác. Sau khi xác minh, có thể đổi token lấy một trạng thái reset giới hạn phạm vi và loại bỏ token khỏi URL hiển thị.

Không gửi mật khẩu mới qua email hoặc SMS. Người dùng nên tự đặt mật khẩu trên trang chính thức sau khi hoàn tất xác minh.

## 5. Chống account enumeration và lạm dụng recovery

Kẻ tấn công có thể dùng chức năng quên mật khẩu để tìm username hoặc email hợp lệ. Khác biệt về nội dung phản hồi, mã trạng thái hoặc thời gian xử lý có thể tiết lộ tài khoản tồn tại.

Các kiểm soát nên áp dụng:

- Dùng thông báo chung cho tài khoản hợp lệ và không hợp lệ.
- Tránh khác biệt thời gian xử lý dễ nhận biết giữa hai trường hợp.
- Giới hạn tần suất theo IP, tài khoản, thiết bị hoặc các tín hiệu phù hợp.
- Áp dụng cooldown khi có nhiều yêu cầu liên tiếp.
- Chống gửi hàng loạt email hoặc SMS làm phiền người dùng.
- Giám sát phân bố yêu cầu, lỗi xác minh và hành vi tự động.
- Dùng CAPTCHA hoặc cơ chế chống bot như một lớp bổ sung khi cần, không coi đó là bằng chứng danh tính.
- Không khóa tài khoản chỉ vì có nhiều yêu cầu reset, vì điều này có thể tạo điều kiện DoS.

Giới hạn cần được thiết kế để không dễ bị né bằng cách đổi IP và cũng không làm người dùng hợp pháp bị khóa ngoài quá lâu. Với tài khoản có rủi ro cao, có thể tăng mức xác minh hoặc tạm dừng thay đổi nhạy cảm trong khi vẫn duy trì kênh hỗ trợ chính thức.

## 6. Khôi phục MFA, passkey và security key

MFA reset thường nhạy cảm hơn password reset vì nó có thể loại bỏ một lớp bảo vệ quan trọng. Nếu người dùng mất thiết bị, cần xác minh danh tính bằng một yếu tố dự phòng hoặc quy trình có mức bảo đảm tương xứng.

Các nguyên tắc:

- Cho phép đăng ký nhiều yếu tố dự phòng đã được xác minh trước, nếu mô hình rủi ro cho phép.
- Khuyến khích người dùng lưu recovery code ở nơi an toàn và không cùng thiết bị chính.
- Khi còn phiên tin cậy, yêu cầu step-up bằng yếu tố hiện có trước khi thay đổi MFA.
- Với thiết bị bị mất, vô hiệu hóa yếu tố cũ sau khi xác minh và đăng ký yếu tố mới.
- Thông báo qua kênh đã xác minh trước khi hoặc ngay sau khi thay đổi.
- Áp dụng thời gian chờ hoặc phê duyệt bổ sung cho tài khoản có quyền cao.
- Thu hồi phiên và token phù hợp với mức độ nghi ngờ compromise.
- Ghi lại yếu tố nào bị xóa, yếu tố nào được thêm và ai thực hiện.

Không nên cho phép hạ cấp âm thầm từ passkey hoặc security key chống phishing sang SMS chỉ vì người dùng chọn “không còn thiết bị”. Nếu buộc phải có phương thức dự phòng yếu hơn, cần giới hạn quyền trong thời gian khôi phục, tăng giám sát và có kế hoạch đưa tài khoản trở lại mức bảo đảm ban đầu.

Với passkey, người dùng có thể có nhiều credential đồng bộ hoặc credential gắn với thiết bị. Quy trình cần xác định credential nào bị mất, còn credential nào có thể sử dụng và cách thu hồi credential nghi ngờ bị lộ. Không nên mặc định xóa mọi passkey khi chỉ một thiết bị bị mất nếu điều đó có thể làm người dùng mất quyền truy cập hợp pháp.

## 7. Recovery code và yếu tố dự phòng

Recovery code là mã dự phòng được tạo trước để người dùng có thể khôi phục quyền truy cập khi mất phương thức xác thực chính. Vì mã này thường có quyền thay thế một yếu tố, cần quản lý như một credential nhạy cảm.

Thiết kế an toàn cần:

- Tạo mã bằng nguồn ngẫu nhiên mật mã và có độ khó đoán cao.
- Mỗi mã chỉ dùng một lần.
- Lưu dạng hash hoặc cơ chế bảo vệ tương đương ở phía server.
- Không hiển thị lại mã cũ sau khi người dùng rời màn hình tạo mã.
- Yêu cầu người dùng lưu mã ở nơi riêng biệt và an toàn.
- Không gửi toàn bộ mã qua email hoặc kênh hỗ trợ.
- Cảnh báo khi bộ mã được tạo lại và vô hiệu hóa bộ mã cũ.
- Giới hạn số lần thử và giám sát việc sử dụng bất thường.
- Cung cấp khả năng tạo bộ mới sau khi xác minh bằng phương thức phù hợp.

Nếu recovery code được sử dụng, hệ thống nên thông báo cho người dùng và xem xét yêu cầu đăng ký yếu tố dự phòng mới. Không nên để một mã đã dùng tiếp tục hợp lệ hoặc cho phép thử mã vô hạn.

## 8. Thay đổi email, số điện thoại và kênh khôi phục

Email và số điện thoại thường được dùng để nhận thông báo hoặc khôi phục. Việc thay đổi các kênh này có thể tạo ra quyền kiểm soát lâu dài đối với tài khoản, nên phải được bảo vệ như một thao tác nhạy cảm.

Một quy trình thay đổi an toàn thường gồm:

1. Yêu cầu người dùng xác thực lại bằng yếu tố hiện có hoặc phương thức step-up.
2. Gửi xác nhận tới kênh hiện tại đã được xác minh.
3. Xác minh kênh mới bằng một thử thách riêng.
4. Thông báo thay đổi tới các kênh cũ và mới khi phù hợp.
5. Áp dụng thời gian chờ hoặc hạn chế thao tác nhạy cảm nếu rủi ro cao.
6. Cập nhật inventory và audit log.
7. Thu hồi các token hoặc phiên nếu có dấu hiệu compromise.

Không nên cho phép thay email khôi phục và ngay lập tức dùng email mới đó để reset mật khẩu mà không có bước xác minh độc lập. Nếu kênh cũ không còn truy cập được, yêu cầu cần chuyển sang quy trình recovery nâng cao thay vì bỏ qua xác minh.

SMS có thể chịu rủi ro SIM swap, chuyển hướng tin nhắn hoặc chiếm quyền số điện thoại. Email có thể bị takeover hoặc tự động chuyển tiếp. Vì vậy, không nên coi một trong hai kênh là yếu tố duy nhất cho tài khoản nhạy cảm. Cần ưu tiên passkey, security key hoặc yếu tố dự phòng có mức bảo đảm cao hơn khi phù hợp.

## 9. Help desk và khôi phục có sự tham gia của con người

Help desk thường xử lý trường hợp người dùng mất toàn bộ yếu tố hoặc không thể hoàn tất luồng tự phục vụ. Đây là một điểm tấn công xã hội quan trọng vì nhân viên hỗ trợ có thể được yêu cầu thay đổi MFA, email, số điện thoại hoặc quyền tài khoản.

Quy trình hỗ trợ nên có:

- Kịch bản xác minh danh tính chuẩn, có thể kiểm tra và huấn luyện.
- Nguồn dữ liệu nội bộ được phê duyệt để đối chiếu, không dựa vào thông tin công khai.
- Callback tới số hoặc kênh đã đăng ký từ trước, nếu phương thức đó còn đáng tin cậy.
- Phê duyệt hai người hoặc chuyển cấp độc lập với tài khoản đặc quyền.
- Thời gian chờ và thông báo tới kênh cũ cho thay đổi có rủi ro cao.
- Ghi lại nhân viên xử lý, bằng chứng được xem, quyết định và lý do ngoại lệ.
- Quy tắc từ chối yêu cầu gây áp lực, yêu cầu bỏ qua quy trình hoặc yêu cầu giữ bí mật với owner.
- Đào tạo về giả mạo danh tính, deepfake, social engineering và lạm dụng tình huống khẩn cấp.

Không nên dùng câu hỏi như tên quản lý, ngày sinh, địa chỉ hoặc thông tin dễ tìm trên mạng làm bằng chứng mạnh. Không cho phép nhân viên hỗ trợ tự đặt mật khẩu hoặc yêu cầu người dùng đọc mật khẩu hay OTP cho họ. Công cụ hỗ trợ nên phát hành một luồng khôi phục giới hạn, có thời hạn và có thể kiểm toán.

## 10. Khôi phục tài khoản quản trị và tài khoản có quyền cao

Tài khoản quản trị có thể thay đổi chính sách, tạo danh tính, truy cập dữ liệu rộng hoặc điều khiển hạ tầng. Vì vậy, recovery cần mức bảo đảm cao hơn tài khoản thông thường.

Các kiểm soát thường cần:

- Sử dụng tài khoản quản trị riêng, không dùng tài khoản hằng ngày.
- Duy trì nhiều quản trị viên được chỉ định và quy trình dự phòng có kiểm soát.
- Ưu tiên yếu tố phishing-resistant như security key hoặc passkey phù hợp.
- Yêu cầu xác minh độc lập và phê duyệt hai người cho MFA reset hoặc khôi phục quyền đặc quyền.
- Gửi thông báo tới nhiều kênh quản trị được xác minh.
- Áp dụng thời gian chờ cho thay đổi nhạy cảm khi không ảnh hưởng ứng phó khẩn cấp.
- Ghi audit log bất biến hoặc có bảo vệ phù hợp.
- Rà soát hoạt động sau khôi phục và xác nhận quyền được cấp đúng phạm vi.
- Có quy trình break-glass riêng, được kiểm tra định kỳ và giám sát chặt.

Tài khoản break-glass cần được bảo quản, kiểm kê người có quyền tiếp cận và kiểm tra khả năng sử dụng. Việc dùng tài khoản khẩn cấp phải tạo cảnh báo ngay, có lý do, người phê duyệt và bước thay đổi credential sau sự kiện. Không nên biến break-glass thành đường recovery thường ngày.

## 11. SSO, tài khoản liên kết và tài khoản dịch vụ

Trong môi trường SSO, nhà cung cấp danh tính trung tâm thường là nơi có thẩm quyền xác minh và khôi phục tài khoản. Ứng dụng phụ thuộc nên chuyển người dùng tới quy trình của IdP và không tạo một cơ chế reset cục bộ có thể bỏ qua chính sách xác thực tập trung.

Cần kiểm tra:

- Ứng dụng có tin đúng issuer và tenant của IdP không?
- Sự kiện account disable hoặc credential reset có được phản ánh tới ứng dụng không?
- Phiên ứng dụng và refresh token có được thu hồi khi tài khoản bị khóa hoặc khôi phục không?
- Tài khoản liên kết từ social login hoặc bên thứ ba có quy tắc recovery rõ ràng không?
- Có tài khoản local fallback nào vẫn hoạt động ngoài dự kiến không?

Tài khoản dịch vụ không nên đi qua quy trình quên mật khẩu của con người. Khi credential của workload bị mất hoặc nghi ngờ bị lộ, owner cần xoay vòng secret, certificate hoặc key qua secret manager và pipeline được phê duyệt. Cập nhật các consumer, thu hồi credential cũ sau khi xác minh và kiểm tra log sử dụng. Tránh gửi secret mới qua chat, email hoặc ticket.

## 12. Phiên đăng nhập, token và hậu kiểm sau recovery

Đổi mật khẩu hoặc MFA không tự động bảo đảm kẻ tấn công mất quyền truy cập. Họ có thể vẫn giữ session cookie, refresh token, API token, thiết bị tin cậy hoặc credential của ứng dụng đã cấp trước đó.

Sau recovery, chính sách cần xem xét:

- Thu hồi các phiên đăng nhập hiện có.
- Thu hồi hoặc xoay vòng refresh token và token dài hạn phù hợp.
- Xóa hoặc đánh dấu thiết bị tin cậy đã mất.
- Vô hiệu hóa yếu tố MFA hoặc passkey nghi ngờ bị lộ.
- Rà soát ứng dụng OAuth đã được cấp quyền và API key do người dùng tạo.
- Buộc xác thực lại trước thao tác nhạy cảm.
- Kiểm tra hoạt động gần đây để phát hiện hành vi bất thường.
- Thông báo kết quả và hướng dẫn người dùng bảo vệ tài khoản.

Với trường hợp chỉ quên mật khẩu và không có dấu hiệu compromise, có thể áp dụng chính sách thu hồi phiên theo mức rủi ro và thông báo rõ cho người dùng. Nếu có nghi ngờ tài khoản bị chiếm, nên thu hồi toàn bộ phiên và credential có thể bị ảnh hưởng, sau đó yêu cầu xác thực lại.

## 13. Giám sát và phản ứng với lạm dụng recovery

Recovery event cần được ghi nhận như sự kiện bảo mật. Các tín hiệu đáng chú ý:

- Nhiều yêu cầu reset cho một tài khoản hoặc một dải tài khoản.
- Yêu cầu recovery từ thiết bị, vị trí hoặc mạng khác thường.
- Thay đổi email hoặc số điện thoại ngay trước khi reset mật khẩu.
- MFA reset theo sau bởi đăng nhập từ thiết bị mới hoặc thao tác đặc quyền.
- Nhiều yêu cầu help desk liên quan tới tài khoản quản trị.
- Recovery code được sử dụng sau một chuỗi đăng nhập thất bại.
- Token reset bị dùng nhiều lần, hết hạn hoặc từ nguồn bất thường.
- Một nhân viên hỗ trợ thực hiện số lượng recovery vượt mẫu bình thường.
- Nhiều tài khoản cùng yêu cầu thay đổi yếu tố trong thời gian ngắn.

Audit log nên ghi account ID, loại recovery, thời điểm, kênh, kết quả, yếu tố bị thêm/xóa, người xử lý, nguồn yêu cầu và correlation ID. Tránh ghi token, OTP, mật khẩu, recovery code hoặc dữ liệu xác minh nhạy cảm nguyên bản.

Khi phát hiện lạm dụng, có thể tạm dừng thao tác recovery, yêu cầu xác minh nâng cao, thu hồi phiên hoặc chuyển sang incident response tùy mức độ. Cần bảo đảm biện pháp hạn chế không tạo điều kiện để kẻ tấn công khóa người dùng hợp pháp khỏi tài khoản.

## 14. Ví dụ: người dùng mất điện thoại có MFA

Một nhân viên mất điện thoại có ứng dụng xác thực và không còn truy cập được passkey đồng bộ trên thiết bị đó. Họ vẫn còn một security key dự phòng đã đăng ký trước.

Luồng xử lý an toàn có thể là:

1. Người dùng truy cập trang recovery chính thức và chọn mất thiết bị.
2. Hệ thống không tiết lộ thông tin tài khoản qua thông báo công khai.
3. Người dùng xác minh bằng security key dự phòng.
4. Hệ thống yêu cầu step-up trước khi thay đổi yếu tố MFA.
5. Người dùng xác nhận thiết bị bị mất và yêu cầu xóa yếu tố gắn với thiết bị đó.
6. Hệ thống vô hiệu hóa yếu tố cũ, ghi audit event và thông báo qua kênh đã xác minh.
7. Người dùng đăng ký ứng dụng xác thực hoặc passkey mới và tạo bộ recovery code mới.
8. Các session hoặc token có nguy cơ bị ảnh hưởng được thu hồi theo chính sách.
9. Owner hoặc bộ phận hỗ trợ chỉ can thiệp nếu có dấu hiệu bất thường hoặc người dùng không thể dùng yếu tố dự phòng.

Nếu người dùng không còn bất kỳ yếu tố dự phòng nào, yêu cầu cần chuyển sang quy trình xác minh nâng cao. Không nên cho phép bỏ qua MFA chỉ vì người gọi khẳng định đã mất thiết bị.

## 15. Chỉ số theo dõi hiệu quả account recovery

Các chỉ số nên phản ánh cả khả năng khôi phục hợp pháp và khả năng chống chiếm đoạt:

- **Tỷ lệ recovery thành công:** số yêu cầu hợp lệ được hoàn tất trên tổng yêu cầu hợp lệ.
- **Thời gian khôi phục trung vị:** thời gian từ yêu cầu tới khi người dùng lấy lại quyền truy cập.
- **Tỷ lệ recovery phải chuyển help desk:** cho biết mức độ tự phục vụ và điểm nghẽn.
- **Tỷ lệ yêu cầu bị từ chối hoặc bị đánh dấu rủi ro:** cần phân tích nguyên nhân để tránh từ chối nhầm.
- **Tỷ lệ account enumeration được phát hiện:** số hành vi dò tìm tài khoản qua endpoint recovery.
- **Số sự kiện MFA reset bất thường:** đặc biệt với tài khoản đặc quyền.
- **Tỷ lệ recovery có thông báo và audit đầy đủ:** đo khả năng truy vết.
- **Tỷ lệ phiên/token được thu hồi đúng chính sách:** phản ánh hậu kiểm sau khôi phục.
- **Số sự cố takeover bắt nguồn từ recovery:** chỉ số quan trọng để rà soát thiết kế và quy trình.
- **Tỷ lệ tài khoản có yếu tố dự phòng hợp lệ:** giúp giảm phụ thuộc vào help desk.

Không nên tối ưu chỉ theo tốc độ recovery hoặc tỷ lệ hoàn tất. Một quy trình quá dễ có thể làm tăng takeover; một quy trình quá khó có thể đẩy người dùng sang kênh hỗ trợ không chính thức. Cần phân tích đồng thời trải nghiệm, mức bảo đảm danh tính và sự cố thực tế.

## 16. Checklist rà soát account recovery

Khi thiết kế hoặc kiểm tra một quy trình recovery, hãy kiểm tra:

- [ ] Các tình huống recovery và loại tài khoản được hỗ trợ đã được xác định chưa?
- [ ] Mỗi phương thức có mức bảo đảm danh tính và bằng chứng được chấp nhận rõ ràng không?
- [ ] Kênh khôi phục đã được xác minh trước và không thể tự thay đổi trong cùng luồng chưa?
- [ ] Có thông báo chung để hạn chế account enumeration không?
- [ ] Token reset có ngẫu nhiên mật mã, thời hạn ngắn, gắn đúng mục đích và chỉ dùng một lần không?
- [ ] Token và recovery code có được bảo vệ khi lưu, truyền và ghi log không?
- [ ] MFA reset có yêu cầu bằng chứng độc lập hoặc step-up phù hợp không?
- [ ] Thay email, số điện thoại và kênh recovery có xác minh cả kênh cũ lẫn mới khi khả thi không?
- [ ] Help desk có quy trình xác minh, phê duyệt, callback và audit rõ ràng không?
- [ ] Tài khoản quản trị có kiểm soát mạnh hơn và quy trình break-glass riêng không?
- [ ] Tài khoản SSO được khôi phục tại IdP có thẩm quyền không?
- [ ] Tài khoản dịch vụ có quy trình xoay vòng credential riêng không?
- [ ] Session, refresh token, API key và thiết bị tin cậy được xử lý sau recovery không?
- [ ] Người dùng được thông báo về recovery và thay đổi yếu tố không?
- [ ] Log có đủ để điều tra nhưng không chứa mật khẩu, OTP hoặc token không?
- [ ] Có cảnh báo cho hành vi recovery bất thường và quy trình phản ứng không?
- [ ] Các chỉ số recovery được xem cùng takeover và false rejection không?

Account recovery là một phần cốt lõi của identity attack surface vì nó quyết định ai có thể lấy lại quyền kiểm soát tài khoản khi yếu tố xác thực chính không còn sử dụng được. Khi quy trình yêu cầu bằng chứng phù hợp với mức quyền, bảo vệ token và kênh khôi phục, kiểm soát help desk, thu hồi phiên và giám sát thay đổi, tổ chức có thể hỗ trợ người dùng hợp pháp mà vẫn hạn chế con đường chiếm đoạt tài khoản.
