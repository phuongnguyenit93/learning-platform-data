# Kiểm chứng log, thông báo và dữ liệu nhạy cảm không bị lộ

## 1. Bài toán kép: đủ quan sát, không biến log thành kho bí mật

MFA cần dấu vết để phát hiện chiếm quyền, điều tra thay đổi yếu tố và xử lý sự cố. Nhưng chính logging, tracing, notification và ticket hỗ trợ có thể vô tình làm lộ OTP, TOTP seed, mã phục hồi, URL chứa token, thông tin liên hệ, session cookie hoặc dữ liệu sinh trắc học. Bài này thiết kế kiểm thử chứng minh hai yêu cầu cùng đúng: **sự kiện an ninh đủ ngữ cảnh để điều tra** và **dữ liệu xác thực nhạy cảm không bị phát tán**.

Phạm vi bao gồm ứng dụng/IdP, API gateway, worker xử lý SMS/push, SIEM, APM, error reporting, analytics, thông báo email/SMS, help-desk ticket và log build/CI. Không chỉ xét log ở một container vì dữ liệu có thể được sao chép qua nhiều pipeline.

## 2. Phân loại dữ liệu trước khi test

**Tuyệt đối không đưa vào log thường:** mật khẩu, mã OTP, seed HOTP/TOTP, mã QR chứa secret, recovery code, private key FIDO/WebAuthn, refresh token, access/ID token nguyên bản, session cookie, signed authentication response, khóa mã hóa và dữ liệu sinh trắc học. Các giá trị có thể xuất hiện trong request/exception object, URI query, debug dump hoặc header mà developer không cố ý ghi.

**Dữ liệu cần giới hạn và làm mờ:** địa chỉ email, số điện thoại, IP, định danh thiết bị, user-agent, kết quả đánh giá rủi ro, thông tin tài khoản và thời điểm nhạy cảm. Mức xử lý tùy yêu cầu pháp lý và chính sách của tổ chức; không mặc định mọi ID đều công khai.

**Metadata phục vụ điều tra có thể lưu theo kiểm soát:** event type, actor ID nội bộ dạng opaque, target account opaque, tenant, loại yếu tố (không phải secret), kết quả ALLOW/DENY, reason code, policy version, correlation ID, timestamp server và nguồn thực thi. Mọi trường phải có owner và mục đích rõ ràng.

## 3. Sự kiện audit nào cần tồn tại

| Sự kiện | Nội dung tối thiểu | Dữ liệu không được kèm |
| --- | --- | --- |
| login_started / login_result | user/tenant opaque, phương thức, kết quả, session attempt ID | Password, OTP, raw token |
| mfa_challenge_created | challenge opaque ID, purpose, thời hạn, loại factor | Giá trị mã, seed, số điện thoại đầy đủ |
| mfa_verified / denied | reason code, method, assurance, policy, timestamp | TOTP hiện tại, credential private key |
| factor_enrollment_started/completed | loại, actor, target, trạng thái | QR secret, recovery code |
| factor_revoked / replaced | actor, factor opaque ID, lý do, approval | Dữ liệu authenticator nhạy cảm |
| recovery_requested/completed | flow, verifier, quyết định, owner | Bằng chứng định danh raw không cần thiết |
| support_override / exception | phê duyệt, thời hạn, policy liên quan | Secret hỗ trợ, mã một lần |
| provider_failed | loại provider, latency/status, correlation ID | Full message chứa OTP hoặc phone number |

Không log các trường nội dung raw chỉ vì “sẽ mã hóa file log”. Mã hóa at rest và quản lý quyền vẫn cần, nhưng giảm thiểu dữ liệu ngay từ đầu là biện pháp chủ đạo.

## 4. Thiết kế fixture với canary secrets giả

Để phát hiện rò rỉ, tạo dữ liệu kiểm thử giả có marker dễ nhận biết, ví dụ chuỗi mô phỏng OTP/seed/recovery/token với prefix chỉ dùng ở lab, rồi gửi qua các luồng MFA. Sau đó quét **toàn bộ sink** trong phạm vi: stdout/stderr, log aggregator, trace attributes, exception tracking, notification queue, message dead-letter, mail/SMS sandbox, analytics và ticket system.

Ví dụ manifest:

~~~yaml
test_identity: synthetic-user-21
canary_values:
  fake_otp: TEST-OTP-381492
  fake_recovery_code: TEST-RECOVERY-NEVER-REAL
  fake_token: TEST-TOKEN-NOT-A-VALID-JWT
  fake_phone: "+10000000000"
sinks:
  - application_logs
  - apm_traces
  - provider_mock_queue
  - error_reports
  - support_tickets
expected:
  no_secret_canary_in_sinks: true
  audit_events_present: true
~~~

Không lấy mẫu token thật rồi gắn prefix. Scanner có thể dùng dấu vết canary và rule phát hiện dạng JWT, otpauth URI, API key, set-cookie header; cần kiểm tra false positive và false negative. Nên giới hạn quyền truy cập vào bằng chứng quét.

## 5. Ma trận test log và xử lý lỗi

| ID | Tình huống | Expected |
| --- | --- | --- |
| L01 | TOTP xác minh thành công | Có audit success, không có mã OTP |
| L02 | Mã sai, ứng dụng ném exception | Exception không dump request body chứa mã |
| L03 | Enrollment QR lỗi giữa chừng | Không ghi otpauth URI/secret |
| L04 | Recovery code bị nhập sai | Không ghi code vào metrics label/log |
| L05 | Token hết hạn | Không log Authorization/Cookie nguyên văn |
| L06 | Provider SMS 503 trả lỗi chi tiết | Không copy nguyên request có PII/OTP vào log |
| L07 | Tracing HTTP tự động | Header nhạy cảm được loại/mask ở mọi span |
| L08 | User tạo ticket hỗ trợ | Giao diện cảnh báo không gửi OTP; ticket không lưu secret |
| L09 | Worker retry/dead-letter | Payload ở DLQ bảo vệ, không hiển thị công khai |
| L10 | Xóa tài khoản/retention expire | Dữ liệu hết thời hạn được xóa/ẩn theo chính sách |
| L11 | Request chứa ký tự xuống dòng/Unicode | Log có escaping chống injection, không tạo event giả |
| L12 | Correlation qua nhiều service | Trace liên kết được mà không dùng raw secret làm khóa |

Các test cần so sánh event schema dự kiến và actual sink data; không chỉ grep log stdout ở một máy.

## 6. Thông báo an toàn và chống giả mạo

Thông báo đăng nhập lạ, thêm yếu tố, khôi phục hoặc thay đổi số liên lạc cần đủ chi tiết để người dùng nhận biết hoạt động đáng ngờ, nhưng không tiết lộ OTP hoặc thông tin cá nhân vượt mục đích. Email thông báo “vừa thêm passkey” có thể chứa thời điểm, loại thay đổi và đường dẫn tự truy cập từ ứng dụng; không nên chứa URL một lần có quyền quá rộng hoặc link lấy sẵn session.

Với SMS/Email OTP khi chính sách vẫn dùng, mã được truyền qua kênh vốn có rủi ro; bản ghi vận hành và bản sao gửi hỗ trợ không được lưu nội dung ấy như log thường. Nếu callback có payload chứa message body, cấu hình masking ở lớp tích hợp.

Kiểm thử notification không bị gửi sai tenant/account, không làm lộ email/điện thoại người khác, không chứa thông tin vượt nhu cầu qua lock-screen preview, và thao tác “Tôi không thực hiện” dẫn đến quy trình bảo vệ tài khoản thay vì trang thu thập mã bí mật.

## 7. Kiểm thử quyền truy cập và thời hạn lưu

Tạo các vai trò: developer, support agent, SOC analyst, IAM admin, auditor và người dùng thường. Kiểm tra ai có thể xem event, export, tìm kiếm, chỉnh sửa, xóa hoặc tải bản backup. Một support agent không nên cần thấy raw token để chẩn đoán đăng nhập thất bại. Log chống sửa đổi cần cơ chế bảo vệ bằng quyền truy cập và kiểm toán riêng, không chỉ đặt cờ read-only trong UI.

Kiểm tra chính sách lưu giữ theo loại dữ liệu và nguồn; đảm bảo retention không bị vô hiệu do backup/export/replica. Định kỳ thực hiện access review và test quyền đã thu hồi. Trong quá trình xử lý sự cố, chế độ thu thập bổ sung phải có owner, phạm vi, thời hạn và lọc dữ liệu nhạy cảm.

## 8. Quan sát và thông tin có thể suy luận

Không chỉ tìm secret nguyên văn. Một dashboard có thể tiết lộ số lần đăng nhập của người nổi tiếng, vị trí, thời gian làm việc hoặc trạng thái tài khoản cho người không có quyền. Metrics labels không nên dùng email/phone đầy đủ; tránh cardinality cao và rủi ro lộ dữ liệu qua dashboard công khai.

Dùng rate-limit key được thiết kế riêng (hash/HMAC có secret server khi thích hợp), không lưu API token như key hiển thị. Kiểm tra thông báo lỗi tránh account enumeration: response có thể cung cấp hướng dẫn hữu ích mà không xác nhận tồn tại của email cho người không được xác thực.

## 9. Thực hành kiểm tra tự động

Đặt canary test trong CI/integration environment, thu thập các sink giả và thực thi bộ matcher. Với audit schema, so sánh allowlist trường được phép; với secret leak, thêm denylist pattern và quét thủ công cho trường hợp edge. Hai kiểm tra này bổ sung nhau.

~~~text
run synthetic MFA scenarios
collect logs/traces/mock-notifications/tickets
assert required_audit_events == present
assert canary_secret_matches == 0
assert unauthorized_role_can_read_sensitive_event == false
assert notification_target == expected_subject
record evidence hashes and redacted examples
~~~

Không đưa raw log chứa secret vào báo cáo lỗi; thay bằng vị trí event, field name, loại secret, mức độ ảnh hưởng và bản chứng cứ đã được che.

## 10. Bài tập và tiêu chí đạt

1. Thiết kế audit schema cho login MFA, đăng ký passkey và recovery; liệt kê field cần thiết và field không được lưu.
2. Tạo canary TOTP seed giả và mô phỏng exception; tìm mọi nơi có khả năng bị copy vào trace hoặc DLQ.
3. Phân quyền support/SOC/developer và kiểm tra các query/search API của log aggregator.
4. Thiết kế thông báo khi người dùng báo “Tôi không tạo yêu cầu này”, không lộ secret hay tạo link dễ phishing.
5. Viết kế hoạch rà soát retention và backup đối với dữ liệu audit có tính nhạy cảm.

**Gate PASS:** sự kiện an ninh có thể theo dõi theo correlation ID và policy, dữ liệu bí mật không xuất hiện ở sink ngoài phạm vi cho phép, thông báo đúng người/đúng sự kiện, quyền đọc log theo tối thiểu và vòng đời lưu giữ được kiểm soát.
