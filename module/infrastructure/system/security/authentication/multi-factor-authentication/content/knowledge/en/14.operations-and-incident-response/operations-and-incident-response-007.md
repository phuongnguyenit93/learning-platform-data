# Sự kiện cần ghi vết: đăng nhập, đăng ký, thu hồi, khôi phục và ngoại lệ

## 1. Audit log là một phần của bảo đảm MFA

Khi người dùng tố bị đăng nhập trái phép, đội ứng phó phải biết yêu cầu xác thực xảy ra lúc nào, phương thức nào được dùng, chính sách gì được áp dụng, đã cấp phiên hay chưa và có thay đổi factor nào trước đó. Nếu hệ thống chỉ ghi “login failed” hoặc “MFA completed” mà thiếu chủ thể, ngữ cảnh và tương quan, không thể phân biệt credential stuffing, MFA fatigue, chiếm phiên hay recovery bị lạm dụng.

Bài này thiết kế taxonomy sự kiện bảo mật cho toàn bộ vòng đời MFA và cách kiểm tra việc ghi vết. Audit không được trở thành kho chứa OTP, TOTP seed, recovery code, raw token hoặc private key.

## 2. Tách actor, subject, target và request

**Actor** là người hoặc dịch vụ thực hiện hành động; **subject** là tài khoản được xác thực; **target** là tài khoản hoặc phương tiện bị thay đổi; **request/session** là ngữ cảnh kỹ thuật; **policy** là quyết định bảo mật áp dụng. Trong luồng tự đăng ký, actor và target có thể giống nhau. Với help desk reset factor cho khách hàng, actor và target khác nhau, và phải ghi đủ approval/authorization.

Định danh nên là opaque ID trong tenant đúng, không dùng email/phone nguyên văn làm khóa audit. Có correlation ID liên kết request → challenge → provider → verification → session/transaction; không dùng giá trị OTP hay token làm correlation ID.

Timestamps sử dụng nguồn server đáng tin cậy và đồng bộ; có thể cần cả event time và ingest time để nhận biết callback đến trễ. Sequence/version giúp phân biệt sự kiện bị gửi trùng hoặc đến sai thứ tự.

## 3. Taxonomy sự kiện theo vòng đời

| Giai đoạn | Sự kiện nên có | Ý nghĩa điều tra |
| --- | --- | --- |
| Đăng nhập | login_attempt_created, password_verified/denied | Nhận biết thử đăng nhập và yếu tố đầu |
| Challenge | mfa_challenge_created, delivered/failed, expired | Theo dõi vòng đời challenge, lỗi provider |
| Xác minh | mfa_verified, mfa_denied, replay_detected, rate_limited | Có hay không chứng cứ thỏa policy |
| Kết quả phiên | session_granted, step_up_completed, session_revoked | Quyền thực tế đã được cấp/thu hồi |
| Đăng ký | factor_enrollment_started/verified/completed/abandoned | Chứng minh yếu tố mới đã xác minh sở hữu |
| Thay đổi | factor_added, suspended, revoked, replaced | Phát hiện chiếm tài khoản qua factor lifecycle |
| Khôi phục | recovery_requested, challenged, approved, denied, completed | Điều tra đường recovery thay vì chỉ login |
| Ngoại lệ | exception_requested, approved, activated, expired, revoked | Có thể truy ai cấp bypass có thời hạn |
| Hỗ trợ | support_access_used, override_attempted/approved | Phân biệt tác động của help desk |
| Hạ tầng | provider_outage, signing_key_rotated, policy_changed | Liên hệ sự kiện an ninh với thay đổi vận hành |

Tên sự kiện là mẫu; tổ chức có thể dùng taxonomy khác nhưng phải có schema, chủ sở hữu và định nghĩa ngữ nghĩa nhất quán. Không ghi “MFA_SUCCESS” khi chỉ nhà cung cấp báo đã gửi SMS.

## 4. Schema sự kiện tối thiểu

~~~yaml
event_id: opaque-event-0007
event_type: factor_revoked
occurred_at: "2026-01-01T09:00:00Z"
ingested_at: "2026-01-01T09:00:01Z"
tenant_id: tenant-test
actor:
  type: user
  id: subject-test
target:
  account_id: subject-test
  factor_id: factor-opaque-02
context:
  request_id: correlation-xyz
  session_id: opaque-session
  policy_version: policy-12
  method: passkey
decision:
  outcome: allow
  reason_code: user_confirmed_revocation
  approval_id: null
~~~

Ví dụ không chứa bí mật. Với sự kiện xác minh OTP, chỉ ghi method/challenge ID opaque, trạng thái và reason code; không đưa mã 6 chữ số vào event. Với provider failure, không copy raw provider request nếu chứa số điện thoại hoặc mã.

## 5. Phân biệt các trạng thái quan trọng

**Đăng nhập được bắt đầu** không có nghĩa đã xác thực. **MFA verified** không có nghĩa đã cấp phiên; session grant có thể bị policy khác chặn. **Factor enrollment started** không đồng nghĩa factor active; phải có bước chứng minh sở hữu. **Recovery approved** không đồng nghĩa đã khôi phục; cần ghi giai đoạn completed và những factor/session đã thay đổi.

Sự kiện từ queue có thể trễ hoặc lặp. Audit pipeline phải dùng event_id/idempotence và không sắp xếp sai mối quan hệ nhân quả. Với điều tra critical, nguồn trạng thái chuẩn ở server vẫn là quyết định quyền, không phải bản copy audit bất đồng bộ.

## 6. Kiểm thử tính đầy đủ của chuỗi sự kiện

Kịch bản 1 - đăng nhập hợp lệ: login_attempt → challenge_created → verified → session_granted. Kiểm tra cùng subject/tenant/session attempt, policy, method, time và không log secret.

Kịch bản 2 - OTP sai và bị rate-limit: có mfa_denied với reason, counter/limit có kiểm soát và không có session_granted. Đừng dùng thông báo lỗi khác nhau để lộ tài khoản có tồn tại.

Kịch bản 3 - thêm passkey: factor_enrollment_started → factor_verified → factor_added; nếu người dùng hủy, có abandoned/expired, không có factor_added.

Kịch bản 4 - mất thiết bị: factor_revoked; session_revoked theo policy; recovery_requested → verified → completed; factor mới được enroll. Phải chứng minh factor cũ không đăng nhập lại được.

Kịch bản 5 - ngoại lệ: exception_requested → approved → activated → expired/revoked, ghi rõ actor phê duyệt và thời hạn. Sau khi hết hạn, policy phải chặn trở lại.

## 7. Ma trận kiểm thử audit

| ID | Thao tác | Bằng chứng |
| --- | --- | --- |
| E01 | Verify TOTP thành công | Có verified + session grant gắn challenge |
| E02 | Verify sai/replay | Có denied/replay signal, không có grant |
| E03 | Callback push đến muộn | Expired/rejected, không sinh success giả |
| E04 | Enrollment bỏ dở | Không có factor_active |
| E05 | Support reset yếu tố | Actor hỗ trợ khác target, có approval |
| E06 | Policy được chỉnh | Before/after version, người sửa, scope |
| E07 | Ngoại lệ hết hạn | Có expiry event, policy enforcement quay lại |
| E08 | Xóa tài khoản | Có lifecycle event, xử lý retention đúng |
| E09 | Provider lỗi 503 | Có failure/timing mà không lộ OTP |
| E10 | Revoke khi nhiều replica | Audit và state nhất quán, không lặp grant |

Dùng account/tenant giả; kiểm tra log ứng dụng, API, IdP, SIEM và pipeline. Nếu một lớp log mất thông tin nhưng lớp khác có, phải biết nguồn nào là record chuẩn cho audit.

## 8. Bảo vệ log và quyền truy cập

Audit cần tính toàn vẹn: hạn chế chỉnh sửa/xóa, quản lý quyền, ghi lại ai đã xem/export, backup, retention và phát hiện lỗi ingest. Không chỉ tin rằng gửi log tới hệ thống tập trung là đủ; hệ thống nhận log có thể bị lỗi queue, quota hoặc cấu hình lọc mất sự kiện.

Giảm thiểu PII, mã hóa khi cần, phân quyền theo tenant và role. Một support agent không cần xem IP/thiết bị đầy đủ của toàn tổ chức; người dùng không được tìm kiếm nhật ký tài khoản khác. Log không chứa password, OTP, QR seed, raw assertion/token hay secret encryption keys.

Với hồ sơ pháp lý/điều tra, xác định retention theo chính sách và quy định áp dụng, không tự chọn một con số chung cho mọi tổ chức.

## 9. Phát hiện bất thường từ sự kiện

Những tương quan hữu ích:
- Nhiều mfa_challenge_created và nhiều mfa_denied trước một approval bất ngờ: dấu hiệu MFA fatigue.
- Login từ bối cảnh lạ → factor_added ngay → factor_revoked: nghi chiếm quyền.
- Nhiều recovery_requested từ cùng nguồn hoặc support agent: nguy cơ social engineering.
- Exception activated nhiều lần không có approval hoặc sau thời hạn: rủi ro bypass.
- Provider delivery failure tăng cùng session_granted không tăng tương ứng: có thể có outage hoặc đường vòng.

Dùng rate, correlation và bối cảnh thay vì coi một IP khác lạ là chứng cứ xác thực; IP là tín hiệu rủi ro, không phải factor.

## 10. Bài tập

1. Thiết kế schema cho MFA login, đổi số điện thoại và recovery, xác định actor/target khác nhau khi help desk thao tác.
2. Vẽ timeline khi callback provider đến sau khi session đã hủy; sự kiện nào cần tồn tại?
3. Viết rule phát hiện nhiều yêu cầu push bị từ chối trước một sự kiện approval.
4. Dựng bộ test kiểm tra OTP/seed không xuất hiện trong audit/log/trace.
5. Xây bằng chứng chứng minh ngoại lệ hết hạn thực sự bị chặn ở API, không chỉ có log expired.

**Gate PASS:** đủ chuỗi sự kiện từ request đến quyết định quyền, trạng thái không bị hiểu nhầm, dữ liệu nhạy cảm không bị log, audit có quyền và vòng đời lưu giữ phù hợp, và sự kiện có thể phục vụ điều tra hoặc chứng minh enforcement.
