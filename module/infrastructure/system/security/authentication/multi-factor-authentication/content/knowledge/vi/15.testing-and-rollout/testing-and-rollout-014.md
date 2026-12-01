# Lộ trình chuyển từ phương thức yếu sang MFA chống lừa đảo

## 1. Mục đích của chuyển đổi

TOTP và SMS OTP có thể giảm một phần rủi ro từ mật khẩu bị lộ nhưng vẫn dễ bị phishing proxy hoặc chuyển tiếp mã theo thời gian thực; SMS còn có rủi ro chuyển số/SIM swap. Các phương thức dựa trên FIDO2/WebAuthn, khi triển khai và xác minh đúng origin, RP ID, challenge, chữ ký và user verification theo yêu cầu, giúp nâng khả năng chống phishing. Chuyển đổi không chỉ là thêm một nút “Đăng nhập bằng passkey” mà là **thay đổi chính sách bảo đảm, vòng đời phương tiện và các đường dự phòng**.

Bài này lập lộ trình từ khảo sát phương thức yếu, thử nghiệm phishing-resistant MFA, bắt buộc theo cohort, kiểm thử loại bỏ downgrade và hậu kiểm. Chủ đề là bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc nhà cung cấp cụ thể.

## 2. Khảo sát thực tế trước khi thay đổi

Liệt kê người dùng, loại tài khoản, phương thức đang dùng, thiết bị được hỗ trợ, chính sách enrollment/recovery và ứng dụng phụ thuộc. Dùng số liệu từ IdP và ứng dụng, nhưng phân biệt **có đăng ký** với **đã dùng phương thức** và **phiên đạt assurance**.

Đặc biệt rà soát:
- Đăng nhập thường và step-up cho thao tác đặc quyền.
- Ứng dụng SSO, VPN, API legacy, CLI và mobile.
- Người dùng dùng máy tính dùng chung, thiết bị cá nhân không quản lý, trình đọc màn hình hoặc không có smartphone.
- Tài khoản quản trị và break-glass, tài khoản không có người sử dụng (service/workload).
- Các kênh recovery bằng email/SMS/nhân viên hỗ trợ có thể làm yếu chính sách mới.
- Giới hạn về khóa phần cứng, passkey đồng bộ, attestation, user verification và quản lý thiết bị theo threat model.

Không tuyên bố mọi passkey đều có cùng thuộc tính bảo đảm trong mọi môi trường. Phải phân biệt passkey đồng bộ, khóa bảo mật gắn thiết bị và chính sách user verification, cùng rủi ro về khôi phục tài khoản nền tảng hoặc sync ecosystem.

## 3. Định nghĩa trạng thái và mục tiêu bảo đảm

Đặt mục tiêu theo tài nguyên: baseline cho người dùng thường, mức chống phishing cho quản trị và bước xác nhận giao dịch quan trọng, thời hạn xác thực mới nhất, loại phương tiện được phép và điều kiện ngoại lệ. Mục tiêu phải được thực thi ở resource/API, không chỉ trên UI.

Một trạng thái chuyển đổi mẫu:

~~~text
DISCOVERED -> ELIGIBLE -> ENROLLMENT_PENDING -> PHISHING_RESISTANT_READY
    -> ENFORCED -> WEAK_METHOD_RESTRICTED -> WEAK_METHOD_RETIRED
                       \-> EXCEPTION_TIME_BOUND (approval + audit)
~~~

Mỗi chuyển trạng thái cần bằng chứng: yếu tố mới đã được xác minh sở hữu, đường login/step-up thực sự dùng được, recovery khả dụng và policy đã được kiểm tra trên mọi ứng dụng. Không xóa TOTP/SMS của người dùng trước khi bảo đảm có phương án truy cập hợp lệ phù hợp rủi ro, nhưng cũng không cho phép fallback yếu vô thời hạn.

## 4. Quy trình enrollment an toàn

Cho người dùng đăng ký phương tiện mạnh qua phiên đã được xác thực bằng ngưỡng chính sách hiện hành và đánh giá rủi ro. Server phát WebAuthn challenge mới, kiểm tra origin/RP ID, attestation nếu policy yêu cầu, public key/credential ID và user verification phù hợp. Chỉ đánh dấu ACTIVE khi hoàn tất đăng ký và readback.

Khi bootstrap từ tài khoản đang dùng SMS/TOTP, cần xem xét rủi ro phishing chiếm phiên ngay trong lúc đăng ký: attacker có thể cố gắn passkey của mình. Tùy mức bảo đảm, sử dụng bước xác minh bổ sung, thông báo kênh độc lập, thời gian chờ có giám sát hoặc quy trình hỗ trợ được phê duyệt. Không coi bất kỳ OTP hiện tại nào là bảo đảm tuyệt đối về chủ thể.

Đăng ký phương tiện dự phòng an toàn, hướng dẫn bảo quản khóa và thử thao tác trên thiết bị thực tế. Người dùng phải biết cách nhận biết phishing, cách từ chối prompt lạ và liên hệ hỗ trợ mà không cung cấp mã bí mật.

## 5. Rollout theo mức rủi ro

| Pha | Phạm vi | Điều kiện đạt |
| --- | --- | --- |
| Chuẩn bị | Mapping ứng dụng, compatibility, baseline, help-desk runbook | Không có bypass nguy hiểm đã biết |
| Pilot | Nhóm quản trị thử và người dùng đại diện | Passkey/khóa hoạt động trên thiết bị, trợ năng, recovery |
| Ưu tiên cao | Quản trị viên, quyền nhạy cảm và step-up | Chính sách chống phishing thực thi tại API/SSO |
| Mở rộng | Các cohort nhân viên, đối tác phù hợp | Tỷ lệ hoàn thành và support đáp ứng, không hạ bảo đảm |
| Ngừng phương thức yếu | Giới hạn rồi loại khỏi các đường nhạy cảm | Không còn đường yếu để bypass |
| Vận hành thường xuyên | Rà soát, đào tạo, thu hồi, incident drills | Metric và audit có owner |

Một số ứng dụng hoặc người dùng cần thời gian chuyển đổi; quản lý ngoại lệ theo chủ thể, tài nguyên, thời hạn và lý do, có biện pháp bù. “Ngoại lệ của toàn tổ chức” không phải cách giải quyết hợp lệ khi mục tiêu là loại bỏ phishing.

## 6. Kiểm thử chống downgrade

Kẻ tấn công có thể không phá WebAuthn mà tìm đường yêu cầu SMS hoặc TOTP cũ bằng API, ứng dụng mobile chưa cập nhật, IdP SSO mapping sai hoặc quy trình khôi phục yếu. Ma trận bắt buộc:

| ID | Kịch bản | Expected |
| --- | --- | --- |
| M01 | User đã enforce passkey, chọn SMS qua UI cũ | Từ chối nếu policy không cho |
| M02 | Gọi trực tiếp API gửi method=sms | Không bypass policy |
| M03 | Token SSO có amr chỉ password/otp | Không thỏa quyền yêu cầu phishing-resistant |
| M04 | Session cũ còn tồn sau khi policy tăng | Bị step-up hoặc từ chối tại tài nguyên |
| M05 | Mất passkey, gọi recovery bằng email đơn lẻ | Theo quy trình chứng cứ rủi ro phù hợp, không tự cấp quyền |
| M06 | Thay factor bằng password-only | Từ chối nếu policy đòi step-up mạnh |
| M07 | Credential FIDO2 đã revoke | Mọi replica từ chối assertion cũ |
| M08 | Passkey assertion origin/RP ID sai | Từ chối dù credential ID tồn tại |
| M09 | User verification không đáp ứng | Không nâng lên mức yêu cầu UV |
| M10 | SSO IdP mới không có mapping assurance | Fail closed, không tự gán strong |
| M11 | Emergency exception hết hạn | Enforcement trở lại tự động |
| M12 | Thiết bị không hỗ trợ WebAuthn | Có đường tiếp cận hợp lệ đã duyệt, không tạo backdoor |

Kiểm thử cả login, cấp token, refresh token, thao tác quản trị, recovery và enrollment. UI ẩn nút SMS không đủ; policy phải được kiểm tra ở server.

## 7. Chuyển đổi có xét SSO và bảo đảm phiên

Nếu người dùng đã có phiên SSO từ trước lúc nâng policy, ứng dụng không được coi SSO là bằng chứng phishing-resistant. Ánh xạ amr/acr/auth_time theo IdP cụ thể và kiểm tra thực tế phương thức dùng; với OIDC, đánh giá token đã verify issuer/audience/nonce/chữ ký trước rồi mới xét assurance. Với SAML, đánh giá AuthnContext/Thời điểm và trust của assertion.

Khi policy yêu cầu xác thực mới, phải kiểm chứng step-up thực sự diễn ra. Refresh token hoặc silent sign-in không tự tăng mức bảo đảm. Nếu IdP không thể chứng minh phương thức mạnh, ứng dụng nhạy cảm cần từ chối hoặc yêu cầu flow phù hợp thay vì dựa vào tên claim.

## 8. Recovery và khả năng tiếp cận không bị bỏ quên

Chuyển sang phishing-resistant không có nghĩa buộc mọi người có một loại smartphone. Cần hỗ trợ lựa chọn phù hợp như khóa phần cứng, phương tiện dự phòng và quy trình recovery đã kiểm chứng; đánh giá chi phí thiết bị, người dùng đi công tác, công nghệ hỗ trợ, tổ chức có máy dùng chung.

Recovery phải chứng minh danh tính theo rủi ro của account, ghi audit, có approval và TTL; trong trường hợp cần break-glass phải kiểm soát quyền tối thiểu, thời gian, giám sát và hậu kiểm. Không khôi phục bằng một link yếu vô thời hạn vì như vậy toàn bộ bước nâng MFA mất hiệu quả.

Kiểm thử lost-device drill trước khi tắt phương thức cũ, kiểm tra revoked factor, session cũ và thông báo cho chủ tài khoản.

## 9. Chỉ số hiệu quả và gate

Đo tỷ lệ người dùng có phương tiện đủ mạnh, **tỷ lệ phiên/thao tác thực tế đạt mức yêu cầu**, tỷ lệ fallback yếu, tỷ lệ policy deny do assurance thấp, completion rate theo thiết bị/nhóm, ticket về recovery, thời gian step-up và phát hiện phishing/bypass. Không dùng tỷ lệ “passkey được đăng ký” để tuyên bố toàn hệ thống chống phishing.

Một gate triển khai cần: không có bypass severity cao, token/SSO mapping đúng, recovery đã diễn tập, accessibility và support đủ năng lực, chính sách/ngoại lệ có owner và bộ test M01–M12 được chạy lại khi đổi ứng dụng hoặc IdP. Nếu gặp sự cố, tạm dừng rollout hoặc quay lại cấu hình được duyệt theo scope; không tắt MFA cho toàn tổ chức một cách âm thầm.

## 10. Bài thực hành

1. Lập sơ đồ di cư của tổ chức có TOTP 60%, SMS 30%, passkey 10%; tách nhóm quản trị khỏi người dùng thường.
2. Xây bộ test chứng minh đường API cũ không thể dùng SMS khi phương thức mạnh đã enforce.
3. Thiết kế recovery cho nhân viên mất khóa bảo mật ở nước ngoài, có hỗ trợ nhưng không yếu hơn chính sách một cách nguy hiểm.
4. Mô tả cách phát hiện claim acr/amr của IdP không đủ chứng cứ và quyết định step-up.
5. Xây dashboard theo enrollment, effective enforcement, fallback, security bypass, accessibility và support.

**Kết luận:** thành công là khi phương thức mạnh đã thực sự bảo vệ mọi đường quan trọng, phương thức yếu không còn là đường vòng và người dùng vẫn có phương án truy cập/khôi phục an toàn, kiểm chứng được.
