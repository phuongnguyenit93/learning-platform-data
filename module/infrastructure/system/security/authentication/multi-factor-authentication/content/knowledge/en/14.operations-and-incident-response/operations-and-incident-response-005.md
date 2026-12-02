# Ứng phó lộ bí mật, mất thiết bị và thu hồi yếu tố hàng loạt

## 1. Phân biệt các loại sự cố

Không phải mọi sự cố MFA đều xử lý bằng cùng thao tác “reset MFA”. Cần phân biệt: bí mật TOTP/HOTP bị lộ; điện thoại/khóa bảo mật bị mất; tài khoản bị chiếm phiên; seed trong backup hoặc log bị lộ; nhân viên có quyền quản trị bị lạm dụng; credential store bị truy cập trái phép; và sự cố hạ tầng đòi thu hồi phương tiện cho nhiều người.

Mục tiêu ứng phó: giới hạn thời gian và phạm vi kẻ tấn công có thể dùng authenticator, bảo toàn chứng cứ, khôi phục truy cập hợp lệ với đủ bảo đảm, thông báo cho chủ tài khoản và tránh tạo đường vòng recovery yếu hơn đăng nhập. Bài này mô tả security chung, áp dụng được cho nhiều nền tảng IAM.

## 2. Chuẩn bị trước khi có sự cố

Để thu hồi hiệu quả, hệ thống phải có inventory các yếu tố theo user, tenant, thiết bị/credential ID opaque, trạng thái, thời điểm đăng ký và chính sách. Không lưu mã bí mật thô vào inventory báo cáo. Trước sự cố, chuẩn bị quyền tối thiểu cho SOC/help desk, khả năng revoke nguyên tử, audit không sửa được bằng thao tác thông thường, phương tiện dự phòng, kênh thông báo độc lập và runbook xử lý outage.

Thử diễn tập định kỳ: một người dùng mất khóa, một secret TOTP bị lộ trong log giả, một admin bị lộ credential, rồi nhiều tài khoản chung provider. Thiết lập trigger về số lượng factor bị thu hồi, tốc độ recovery bất thường, số thất bại và login từ bối cảnh rủi ro cao.

## 3. Triage và xác định phạm vi

**Bước 1 - nhận tín hiệu:** người dùng báo mất thiết bị, phát hiện đăng nhập lạ, SIEM cảnh báo credential exposure hoặc nhà cung cấp thông báo sự cố. Ghi thời gian phát hiện, nguồn, người báo, môi trường, tenant và dữ liệu có thể bị ảnh hưởng.

**Bước 2 - phân loại:** secret TOTP (chia sẻ) hay private key FIDO2 có khả năng không xuất được khỏi authenticator? Mất thiết bị không tự động chứng minh private key đã bị lộ; cần xem user verification, khả năng mở khóa, thiết bị còn đăng nhập và session/token. Với passkey đồng bộ, xem rủi ro từ hệ sinh thái tài khoản đồng bộ theo chính sách.

**Bước 3 - phạm vi:** một người dùng hay nhiều tenant; một yếu tố hay toàn bộ kho; chỉ authentication factor hay cả session signing key; dữ liệu chỉ nằm trong log hạn chế truy cập hay đã có bằng chứng tải ra? Không được kết luận chắc chắn khi thiếu dữ liệu; dùng cấp độ nghi ngờ và xác định điều tra tiếp.

**Bước 4 - ưu tiên:** tài khoản admin và hành động nhạy cảm cần phản ứng khẩn cấp hơn; không bỏ qua nhu cầu liên tục kinh doanh và người dùng thiếu phương tiện dự phòng.

## 4. Các hành động ngăn chặn

Tùy mức ảnh hưởng:
- Revoke factor bị nghi lộ và đánh dấu compromise để mọi bộ xác minh từ chối, kể cả cache/replica.
- Thu hồi session/token đã cấp nếu nguy cơ chiếm phiên; mức thu hồi theo chính sách, không giả định revoke factor tự động thu hồi mọi cookie hiện có.
- Đóng đường enrollment/recovery bất thường, yêu cầu step-up mạnh cho hành động thay factor; tạm khóa tác vụ nhạy cảm.
- Nếu kho secret bị lộ diện rộng, lên kế hoạch rotate/re-enroll theo cohort có kiểm soát. Không phát lại seed cũ cho người dùng và gọi đó là rotate.
- Bảo vệ tài khoản nhân viên hỗ trợ, reset quyền nhạy cảm bị lạm dụng và kiểm tra các ngoại lệ đang mở.
- Bảo toàn audit và bằng chứng trước khi làm sạch log; tránh ghi thêm OTP hoặc recovery code vào ticket điều tra.

Những hành động không được áp dụng tùy tiện: tắt MFA toàn tenant, gửi secret qua email thông thường, cấp passkey mới chỉ qua password của tài khoản đang nghi bị chiếm, hoặc xóa mọi audit để “bảo mật”.

## 5. Thu hồi hàng loạt có tính nhất quán

Trong sự cố nhiều người dùng, cần lập tập đối tượng mục tiêu bằng dữ liệu tin cậy, kiểm tra tenant/policy, chạy dry-run danh sách và phê duyệt. Thu hồi theo batch có rate limit và theo dõi trạng thái, nhưng **quyết định từ chối factor cũ** phải có hiệu lực nhất quán trong hệ thống. Không để queue thông báo hoặc site dự phòng tiếp tục chấp nhận credential đã thu hồi.

Mô hình trạng thái:

~~~text
ACTIVE -> SUSPECTED_COMPROMISED -> REVOKED
                 |                   |
                 +-- review ----------+
REVOKED -> REENROLLMENT_PENDING -> NEW_FACTOR_VERIFIED -> ACTIVE_NEW
~~~

Không cho phép REVOKED → ACTIVE của **cùng credential** chỉ vì người dùng yêu cầu mở lại; cần cơ chế xác minh và cấp credential mới. Với TOTP seed đã lộ, thay seed và đảm bảo seed cũ không còn hợp lệ, kể cả trong cache/failover/backup được khôi phục.

## 6. Ma trận xử lý theo nguồn sự cố

| Tình huống | Ngăn chặn | Phục hồi |
| --- | --- | --- |
| Mất điện thoại chứa app TOTP | Revoke secret cũ theo mức nghi ngờ, đánh giá session | Xác minh danh tính phù hợp, seed mới, thông báo |
| Mất khóa FIDO2 | Revoke credential ID và session rủi ro | Dùng khóa dự phòng hoặc recovery đã duyệt, enroll khóa mới |
| QR seed lọt vào log | Cô lập log, xác định ai truy cập, revoke seed | Rotate secret, kiểm tra pipeline logging |
| Bị SIM swap | Không coi số điện thoại là kênh đáng tin | Chọn phương thức mạnh hơn và kiểm tra phục hồi |
| MFA push bị lạm dụng | Chặn challenge bất thường, điều tra session/password | Khuyến khích phishing-resistant, phát hiện fatigue |
| Kẻ tấn công có session cookie | Thu hồi session/token, điều tra nguyên nhân | Login lại và step-up, bảo vệ cookie/session |
| Kho authenticator bị lộ diện rộng | Cô lập quyền, revoke/rotate theo phạm vi | Re-enrollment theo cohort, giám sát toàn hệ thống |

Mỗi hành động phải có audit actor, lý do, approval khi cần, thời điểm hiệu lực, danh sách mục tiêu và readback. Không chỉ ghi trạng thái “done” từ một batch script.

## 7. Quy trình khôi phục truy cập hợp lệ

Recovery sau sự cố phải xét đặc thù: người dùng có factor dự phòng còn tin cậy hay không, tài khoản có quyền đặc biệt, phương thức đã lộ, risk signals và kênh thông báo. Nếu không còn phương tiện, cần xác minh nhận dạng bằng quy trình được thiết kế trước và phân tách quyền hỗ trợ. Không chuyển từ việc seed bị lộ sang email-only recovery đơn giản nếu email cũng có nguy cơ bị chiếm.

Sau khi re-enroll, kiểm tra người dùng có thể dùng factor mới, factor cũ bị chặn, session cũ có bị thu hồi đúng policy, thông báo đã gửi và không có credential lạ được thêm trong thời gian điều tra. Hướng dẫn người dùng nhận diện yêu cầu phê duyệt giả và không cung cấp OTP cho nhân viên hỗ trợ.

## 8. Kiểm thử và bằng chứng

| ID | Bài thử trong lab | Kết quả |
| --- | --- | --- |
| I01 | Revoke TOTP seed và dùng mã cũ | Bị từ chối trên mọi replica |
| I02 | Revoke khóa FIDO2 và thử assertion hợp lệ trước đó | Không tạo session mới |
| I03 | Revoke factor khi challenge đang pending | Challenge không được xác minh thành công |
| I04 | Hai batch revoke cùng ID | Idempotent, không hồi sinh factor |
| I05 | Khôi phục backup factor store cũ | Không tái kích hoạt credential đã revoke |
| I06 | Admin/support cố gỡ revoke không phê duyệt | Từ chối và audit |
| I07 | Recovery sau sự cố | Không bỏ qua xác minh danh tính/step-up |
| I08 | Re-enrollment hàng loạt | Không gán nhầm factor sang user/tenant |

Ghi kết quả ở cấp tài khoản, audit, cache, session và policy; không lưu secret test trong ticket công khai. Test cả thất bại giữa batch và resume để không bỏ sót nhóm.

## 9. Truyền thông và hậu kiểm

Thông báo cho người dùng bị ảnh hưởng qua kênh phù hợp, rõ hành động họ cần thực hiện, kênh hỗ trợ chính thức và cách nhận diện social engineering. Không gửi QR chứa seed hay recovery code qua email thông báo. Với tổ chức, ghi timeline quyết định, phạm vi ảnh hưởng, dữ liệu chứng cứ, khả năng thất thoát và rủi ro còn lại. Mọi ngoại lệ cấp quyền khẩn cấp cần hết hạn và hậu kiểm.

Postmortem nên xác định điểm lỗi gốc (secret handling, thiết bị, nhà cung cấp, policy, logging, quyền support), điều kiện làm lan rộng và biện pháp phòng ngừa. Giao owner cải tiến, đặt tiêu chí retest và kiểm tra tại thời điểm đóng sự cố.

## 10. Bài tập

1. Xây runbook khi 200 seed TOTP giả bị phát hiện trong log aggregator. Phân tích bước cô lập log, thu hồi seed, re-enroll và giám sát.
2. So sánh xử lý khi mất khóa FIDO2 có user verification với mất điện thoại không khóa màn hình. Không mặc định độ rủi ro giống nhau.
3. Thiết kế batch revoke an toàn khi một vùng tạm không kết nối và cache có stale data.
4. Chỉ ra cách phát hiện factor cũ bị khôi phục từ backup.
5. Viết quy trình hỗ trợ người dùng mất toàn bộ thiết bị mà không tạo backdoor MFA.

**Kết luận:** thu hồi yếu tố phải được thực thi ở mọi đường xác thực, giữ nguyên chứng cứ và đi kèm recovery được xác minh. “Đã bấm reset MFA” không phải bằng chứng an toàn.
