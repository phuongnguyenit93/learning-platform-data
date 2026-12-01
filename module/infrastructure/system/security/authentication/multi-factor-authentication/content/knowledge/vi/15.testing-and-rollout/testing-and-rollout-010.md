# Kiểm thử đường đăng ký, thay phương tiện và khôi phục bị chiếm dụng

## 1. Vì sao vòng đời yếu tố có thể là cửa hậu

Một hệ thống có thể yêu cầu passkey hoặc TOTP mạnh khi đăng nhập, nhưng lại cho phép thêm điện thoại mới chỉ bằng mật khẩu, đổi số liên lạc từ một phiên cũ hoặc reset MFA qua email vừa bị kẻ tấn công chiếm quyền. Kẻ tấn công không cần phá OTP nếu có thể **thay phương tiện xác thực** hoặc đi qua quy trình recovery yếu hơn. Vì vậy kiểm thử MFA phải bao phủ cả vòng đời, không chỉ màn hình nhập mã.

Bài này tập trung kiểm thử các hành động: đăng ký lần đầu, thêm factor, xác nhận sở hữu, đổi/thu hồi factor, xóa factor cuối, mất thiết bị, khôi phục tài khoản, hỗ trợ nhân viên, trusted device và thông báo sau thay đổi. Tất cả thực hiện trong môi trường thử nghiệm với danh tính giả hoặc được ủy quyền.

## 2. Chuỗi tin cậy và các bất biến

Một phương tiện mới chỉ được gắn với đúng user/tenant khi quy trình chứng minh danh tính và chính sách được thỏa. **Enrollment secret** như TOTP seed/QR phải được bảo vệ trong suốt tạo, hiển thị, xác nhận và lưu trữ. Đăng ký “pending” không được coi là factor đang hoạt động cho tới khi người dùng chứng minh sở hữu phương tiện mới.

Khi thay hoặc xóa phương tiện, session hiện tại có thể cần step-up bằng factor mạnh còn hợp lệ; chính sách phải xử lý trường hợp mất hoàn toàn factor qua quy trình phục hồi riêng. Thay đổi quyền truy cập phải phát sinh audit, notification ngoài kênh bị ảnh hưởng khi hợp lý và cơ chế phát hiện thay đổi bất thường.

Bất biến:
- Không ai thêm hoặc đổi factor cho tài khoản B chỉ bằng sửa userId/tenantId trong API.
- Không dùng lại enrollment challenge/QR hoặc OTP đã consumed.
- Không lấy session chỉ có password để xóa mọi yêu cầu MFA nếu policy đòi step-up.
- Không biến sự hiện diện của email hoặc SMS thành bằng chứng nhận dạng đủ cho mọi hoàn cảnh rủi ro cao.
- Không dùng recovery code đã sử dụng hoặc đã thu hồi.
- Không có cửa hỗ trợ “bỏ MFA” không cần phê duyệt/audit.

## 3. Mô hình trạng thái cần kiểm thử

Một factor có thể ở các trạng thái: NEW → PENDING_CONFIRMATION → ACTIVE → SUSPENDED/REVOKED. Recovery request có thể ở trạng thái REQUESTED → VERIFYING → APPROVED/DENIED → COMPLETED/EXPIRED. Định nghĩa rõ ai có quyền chuyển trạng thái và dữ liệu nào xác minh chuyển trạng thái.

Ví dụ logic hành động nhạy cảm:

~~~text
requestFactorChange(actor, targetAccount, newFactor):
    require actor == targetAccount.owner OR authorized_recovery_agent
    require account active and not under fraud hold
    require policy(step_up, risk, account_type) satisfied
    create pending factor bound to account + session + purpose
    require proof of possession of pending factor
    notify independently; audit requested and completed events
    activate only after all required checks and approvals
~~~

Đây là pseudocode khái niệm; một số quy trình recovery được vận hành bởi nhân viên, cần xác minh theo thủ tục và phân tách vai trò. Không mặc định recovery agent có quyền không giới hạn.

## 4. Ma trận kiểm thử chiếm dụng đường đăng ký

| ID | Tình huống thử trong lab | Kết quả mong đợi |
| --- | --- | --- |
| E01 | Password đúng, chưa có MFA, đăng ký phương tiện đầu tiên | Bắt đầu flow xác minh danh tính/enrollment đúng chính sách |
| E02 | Truy cập QR seed qua phiên khác | Không lộ secret hoặc gán nhầm tài khoản |
| E03 | TOTP seed ở trạng thái pending nhưng chưa xác nhận | Không dùng để đăng nhập trước khi ACTIVE |
| E04 | Gửi mã xác nhận enrollment đã hết hạn | Từ chối, không kích hoạt |
| E05 | Đổi userId/tenantId trong API add-factor | Không gắn factor vào chủ thể khác |
| E06 | Session password-only cố xóa factor cuối | Từ chối nếu thiếu step-up/recovery đủ mạnh |
| E07 | Yếu tố cũ bị revoke, thử đăng nhập lại | Bị từ chối kể cả cache replica chưa cập nhật |
| E08 | Recovery code dùng hai lần song song | Chỉ một lần tiêu thụ hợp lệ |
| E09 | Người dùng đổi số sau nghi ngờ SIM swap | Có policy ngăn đổi tự động qua chính số vừa đổi |
| E10 | Help desk reset yếu tố không qua chứng cứ | Bị chặn/audit/approval theo quyền và policy |
| E11 | Thông báo thay factor bị trì hoãn | Đến đúng kênh đã xác định, không lộ secret |
| E12 | Tấn công đổi factor trong phiên bị cướp cookie | Yêu cầu step-up đúng mức bảo đảm và rủi ro |

Tạo thêm ca kiểm thử tài khoản quản trị, người dùng mất thiết bị, thiết bị dùng chung, IdP bị gián đoạn và trường hợp ngoại lệ hết hạn.

## 5. Kiểm thử khôi phục không làm hạ chuẩn

Recovery thường phải xử lý trường hợp người dùng không còn factor nào. Không thể luôn yêu cầu một phương tiện đã mất, nhưng cũng không được tự cho rằng sở hữu email = chủ tài khoản. Dựng threat model cho email bị chiếm, số điện thoại bị chiếm, giấy tờ giả, nhân viên hỗ trợ bị social engineering, quyền admin quá rộng và API recovery legacy.

Kiểm thử các lớp bảo vệ phù hợp với loại tài khoản: nhận dạng đã được thiết lập trước, nhiều chứng cứ độc lập, trì hoãn có giám sát ở tình huống rủi ro cao, thông báo kênh độc lập, phê duyệt hai người và thời hạn cho recovery token. Mỗi lớp bảo vệ phải có tiêu chí rõ ràng; tránh thêm thủ tục hình thức gây khó cho người có nhu cầu trợ năng nhưng không tăng bảo đảm.

Kiểm tra sau recovery: các session/token cũ có bị thu hồi theo chính sách không, factor bị mất có còn dùng được không, quyền truy cập có bị thay đổi ngoài yêu cầu không, và sự kiện có được thông báo cho chủ thể.

## 6. Tính nguyên tử và chống race condition

Các luồng thêm/xóa factor dễ có race: hai yêu cầu cùng đặt một phương tiện làm mặc định; một phiên xóa factor trong khi phiên khác dùng factor đó; hai recovery token cùng xác nhận; người dùng revoke yếu tố đúng lúc backend cache được dùng để cấp quyền.

Kiểm thử thực thi đồng thời các hành động trên cùng account, quan sát version/revision của factor set và outcome. Cơ chế compare-and-swap hoặc transaction phải ngăn lost update và trạng thái nửa vời. Tài khoản cần vẫn có đường truy cập hợp lệ được phê duyệt, trừ trường hợp policy yêu cầu khóa để điều tra.

Không cho phép thao tác đổi phương tiện cập nhật trực tiếp trạng thái ACTIVE nếu bước xác minh sở hữu còn pending. Nếu response bị thất lạc sau commit, retry phải idempotent, không tạo thêm factor trùng không có chủ sở hữu rõ.

## 7. Thử nghiệm qua UI, mobile, SSO và API

Không dừng ở việc nút “Xóa MFA” bị ẩn. Gọi API có quyền của tài khoản thử ở các trạng thái session khác nhau, bao gồm route legacy, deep link mobile, SSO admin console và các endpoint dùng bởi help desk. Tất cả phải nhất quán với policy và audit.

Kiểm tra CSRF/anti-replay ở hành động thay factor, cookie có thuộc tính bảo vệ, session binding, token audience/scope và quyền truy cập thao tác. Với WebAuthn, thử credential ID đã thu hồi, đăng ký origin/RP không hợp lệ và trạng thái người dùng khác; với TOTP, thử QR cũ và secret sau rotate.

Khi chuyển phương thức yếu sang passkey, nên hỗ trợ enrollment an toàn mà không làm người dùng bị khóa, nhưng không mở đường ép downgrade chỉ bằng tham số client.

## 8. Dấu vết và phát hiện gian lận

Audit cần các sự kiện: factor_enrollment_started, factor_verified, factor_added, factor_removed, recovery_requested, recovery_approved/denied/completed, factor_revoked, support_override và phiên bị thu hồi. Log chỉ lưu loại phương thức, actor, target, tenant, ID opaque, thời điểm, quyết định, correlation ID và kết quả; không ghi TOTP seed, OTP, recovery code, mẫu sinh trắc học hay khóa riêng.

Cảnh báo khi có nhiều lần thay factor trong thời gian ngắn, thay factor ngay sau login từ thiết bị/vùng lạ, nhiều recovery request thất bại, help desk vượt quyền hoặc khóa bảo mật bị thu hồi hàng loạt. Không dùng một tín hiệu rủi ro như IP làm “yếu tố xác thực” độc lập.

## 9. Bài thực hành

1. Dựng ba tài khoản test: nhân viên, quản trị viên và người đã mất toàn bộ thiết bị. Xác định ngưỡng xác minh khi thêm, xóa và khôi phục factor cho từng loại.
2. Tạo state machine cho TOTP enrollment và thử dùng seed PENDING để vượt đăng nhập.
3. Thiết kế test race hai request revoke/add-factor, chứng minh không có trạng thái factor set sai.
4. Lập bộ bằng chứng cho trường hợp help desk nhận yêu cầu đổi số điện thoại từ kẻ giả mạo.
5. Mô phỏng user phản hồi thông báo “bạn vừa đổi phương tiện” và quy trình khóa tài khoản khi đó là thay đổi trái phép.

**Gate PASS:** không có đường lifecycle bypass xác thực; recovery có mức xác minh theo rủi ro và bằng chứng; mọi thay đổi factor được bind với chủ thể/phiên đúng, có audit, có khả năng revoke, và hành động bất thường được phát hiện.
