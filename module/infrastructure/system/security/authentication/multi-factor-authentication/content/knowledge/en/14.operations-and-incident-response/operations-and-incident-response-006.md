# Đánh giá nhà cung cấp, sao lưu và bảo vệ dữ liệu vòng đời MFA

## 1. Phạm vi của rủi ro nhà cung cấp

Một hệ thống MFA có thể tự phát triển bộ xác minh nhưng dùng IdP, SMS gateway, push provider, nhà quản lý khóa, cloud database, hệ thống giám sát và dịch vụ hỗ trợ bên ngoài. Việc thuê dịch vụ không chuyển trách nhiệm bảo vệ danh tính và dữ liệu sang nhà cung cấp hoàn toàn. Bài này hướng dẫn đánh giá năng lực bảo mật, thiết kế hợp đồng và kiểm thử sao lưu/phục hồi đối với dữ liệu vòng đời MFA.

Dữ liệu có thể gồm: public key/credential ID WebAuthn, secret HOTP/TOTP được bảo vệ, thiết bị đã đăng ký, số liên lạc, trạng thái revoke, challenge/OTP transient, lịch sử xác thực, recovery metadata, session và audit. Những loại dữ liệu này có độ nhạy khác nhau; cần biết ai xử lý, lưu ở đâu, mục đích gì, retention bao lâu và khi xóa account thì điều gì xảy ra.

## 2. Xây inventory và phân loại dữ liệu

Vẽ data-flow từ enrollment đến authentication, factor change, recovery và deprovisioning. Với mỗi nguồn/sink, ghi chủ sở hữu, actor có quyền, hình thức mã hóa, khóa mã hóa, quy định lưu giữ và điểm kết thúc vòng đời.

Ví dụ:

| Dữ liệu | Vai trò | Rủi ro trọng yếu | Hướng bảo vệ |
| --- | --- | --- | --- |
| TOTP/HOTP shared secret | Xác minh mã | Lộ secret có thể giả mạo OTP | Encrypt phù hợp, giới hạn decrypt, rotate/revoke |
| WebAuthn public key/credential ID | Xác minh chữ ký | Lộ metadata, gán sai user | Integrity, tenant binding, least privilege |
| Recovery code verifier | Khôi phục | Lộ code hoặc verifier yếu | Băm/đối chiếu an toàn theo thiết kế, one-time, rate limit |
| Số điện thoại/email | Vận chuyển và liên hệ | PII, SIM swap, spam | Giảm thiểu, mask, quyền hạn chế |
| Challenge state | Chống replay/binding | Double use hoặc stale state | Atomic updates, TTL, replication rõ |
| Audit event | Điều tra | Lộ PII, xóa/sửa log | Structured logging, access, retention, integrity |

Không giả định mọi dữ liệu đều phải được sao lưu nguyên dạng: OTP đã hết hạn và challenge transient có thể không cần khôi phục; ngược lại trạng thái revoke và consumed rất quan trọng để tránh “hồi sinh” quyền.

## 3. Khung đánh giá nhà cung cấp

Trước tích hợp, đặt câu hỏi có chứng cứ:

1. **Kiến trúc:** nhà cung cấp xử lý yếu tố nào? Bộ xác minh hay chỉ kênh chuyển tin? Có thể cấp quyền truy cập trực tiếp hay chỉ gửi callback?
2. **Kiểm soát truy cập:** RBAC, MFA cho nhân viên nhà cung cấp, privileged access, audit thao tác hỗ trợ, phân tách tenant và quản trị khóa.
3. **Bảo vệ dữ liệu:** encryption in transit/at rest, KMS/HSM, key rotation, secret exposure prevention, nơi lưu/log, quyền subprocessors và data residency.
4. **An toàn API:** authentication, ký webhook, replay protection, idempotence, rate limiting, isolation lỗi, cấu hình timeout và fail-closed.
5. **Vòng đời:** enrollment, rotate, revoke, backup, restore, export, deletion, offboarding và khả năng kiểm toán.
6. **Availability:** SLA/SLO, độ trễ theo vùng, DR, RTO/RPO, thông báo sự cố, quy trình escalation và khả năng đổi provider.
7. **Tuân thủ và minh bạch:** chứng nhận/báo cáo đánh giá có phạm vi và thời hạn rõ, quyền kiểm tra, trách nhiệm thông báo, chính sách lưu giữ/xóa, bảo vệ dữ liệu cá nhân.
8. **Exit strategy:** cách chuyển dữ liệu và khôi phục quyền truy cập nếu không còn dùng dịch vụ, tránh phụ thuộc một nền tảng duy nhất.

Báo cáo chứng nhận không tự chứng minh đúng cấu hình của tenant bạn; cần test thực tế theo use case và chính sách của tổ chức.

## 4. Kiến trúc sao lưu an toàn

Backup phải được mã hóa, kiểm soát quyền, theo dõi ai đọc, có phiên bản và khả năng phục hồi được kiểm thử. Tách khóa giải mã khỏi dữ liệu backup, giới hạn số người có quyền, bảo vệ bản sao ở vùng khác và kiểm soát lịch xóa. Một bản backup chứa TOTP seed có thể là nguồn tấn công giá trị cao.

Xác định **tập cần phục hồi**: user-factor binding, trạng thái factor ACTIVE/REVOKED, credential public key, policy version, recovery verifier, audit và các mốc anti-replay cần thiết. Không tự phục hồi challenge PENDING đã hết hạn. Kiểm tra đồng hồ, TTL và token/session đã phát khi restore.

RPO không thể chỉ xét “mất bao nhiêu phút dữ liệu”: mất bản ghi revoke sau 5 phút có thể cho kẻ xấu dùng factor bị thu hồi. Cần thiết kế journal hoặc cơ chế nguồn sự thật để không rollback quyết định an ninh trong failover/restore.

## 5. Kiểm thử khôi phục dữ liệu

Tạo tenant giả với ba nhóm: factor active, factor revoked, factor đang enrollment và nhiều session. Backup tại T0, thực hiện revoke/rotate tại T1, rồi phục hồi snapshot trong lab ở T2. Kiểm tra quyết định xác thực cuối cùng phải phản ánh policy an toàn, không tự kích hoạt credential cũ.

| ID | Trường hợp | Expected |
| --- | --- | --- |
| B01 | Restore public key store hợp lệ | Binding user/tenant đúng, không mất integrity |
| B02 | Restore snapshot trước khi revoke | Factor revoked không được kích hoạt lại |
| B03 | Restore khi challenge expired | Không chấp nhận challenge cũ |
| B04 | DB restore sang vùng khác | Chữ ký/khóa và policy đúng, không lộ secret |
| B05 | Backup key bị revoke | Restore có quy trình phê duyệt, không tự dùng key cũ |
| B06 | Xóa user theo policy | Bản sao/retention được xử lý theo lifecycle |
| B07 | Export data cho đổi vendor | Không mất audit liên quan, không xuất secret không cần thiết |
| B08 | Vendor gửi webhook trễ sau failover | Không double-grant và không gán nhầm user |

Bằng chứng phải gồm danh sách dữ liệu phục hồi, trạng thái sau, sự kiện audit, quyền truy cập backup và kết quả kiểm tra bảo đảm, không lưu plaintext secret trong biên bản.

## 6. Giới hạn dữ liệu chia sẻ với SMS/push provider

Provider gửi thông báo có thể chỉ cần định danh kênh và nội dung tối thiểu. Không chuyển mật khẩu, recovery code hoặc secret TOTP cho provider. Với OTP qua SMS, bản thân mã có thể đi trong thông điệp gửi; do đó cần áp dụng TTL/rate limit, bảo vệ đường gửi, tránh lưu nội dung trong log, giảm thông tin cá nhân và không dùng SMS cho mức chống phishing.

Push provider cần nhận push token hoặc định danh thiết bị cần thiết, không được tự xác định kết quả MFA nếu kiến trúc không trao quyền này. Callback phải được xác thực, bind với challenge, có TTL và idempotence.

Đánh giá subcontractors và sự thay đổi tuyến nhà mạng; vendor báo “delivered” không đồng nghĩa chủ tài khoản đã nhận hoặc xác minh thành công.

## 7. Quản lý quyền và khóa mã hóa

Người quản trị hạ tầng không nhất thiết cần quyền xem secret. Tách quyền config policy, vận hành provider, xem audit, rotate key và cấp ngoại lệ. Áp dụng least privilege, quản trị truy cập đặc quyền, kiểm toán read/decrypt, thời hạn quyền và hai người phê duyệt các hành động có ảnh hưởng diện rộng.

Key rotation cần thử trước: thứ tự đổi key, giai đoạn key cũ/các phiên đang hoạt động, mất một vùng, rollback an toàn và cách biết bản sao được mã hóa bằng key nào. Không làm lộ plaintext bằng cách “dump DB để backup dễ hơn”.

## 8. Sự cố nhà cung cấp và kế hoạch rời bỏ

Lập phương án khi vendor hết hạn hợp đồng, thay API, tăng latency, mất region, bị compromise hoặc ngừng hoạt động. Trước khi chuyển provider, phải kiểm tra:
- Danh sách phương tiện có thể migrate mà không xuất secret.
- Yêu cầu re-enrollment nếu không thể chuyển secret an toàn.
- Độ tương thích với WebAuthn RP ID, issuer, subject mapping và client trust.
- Khả năng giữ trạng thái revoke, session validity, audit và recovery.
- Không tồn tại đường bypass cũ sau chuyển đổi.
- Quy trình xóa dữ liệu ở nhà cung cấp cũ có bằng chứng.

Tránh phụ thuộc đặc điểm không tiêu chuẩn không có phương án thay thế hoặc tài liệu rõ.

## 9. Bài thực hành đánh giá

1. Lập bảng đánh giá hai vendor MFA giả: một có SMS/push mạnh về availability, một có WebAuthn/SSO và hỗ trợ export tốt. So sánh assurance, bảo vệ dữ liệu, RTO/RPO, chi phí chuyển đổi và khả năng tiếp cận.
2. Thiết kế snapshot/restore drill trong đó một factor bị revoke sau backup; chứng minh không được hồi sinh factor.
3. Viết nguyên tắc giảm dữ liệu gửi sang provider và danh sách sink log cần kiểm tra.
4. Mô phỏng vendor outage hai giờ: quyết định phương thức dự phòng, escalation và điều kiện không được tắt MFA.
5. Đề xuất bộ bằng chứng khi xóa tenant hoặc thay vendor để chứng minh deletion theo chính sách.

**Gate PASS:** inventory dữ liệu đầy đủ, rủi ro nhà cung cấp được đánh giá có chứng cứ, backup/restore không làm giảm bảo đảm, secret có quyền/khóa bảo vệ phù hợp, và việc thay hoặc mất nhà cung cấp có phương án duy trì kiểm soát xác thực.
