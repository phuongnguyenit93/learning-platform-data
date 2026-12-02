# Kiểm thử ràng buộc sai tài khoản, phiên hoặc giao dịch

## 1. Lỗ hổng xuất hiện dù mã MFA hoàn toàn đúng

Mã OTP hợp lệ hoặc chữ ký passkey đúng về mặt mật mã vẫn không chứng minh rằng nó thuộc **đúng tài khoản**, **đúng phiên đăng nhập** và **đúng giao dịch đang được phê duyệt**. Nếu server chỉ kiểm tra “OTP của user A đúng” rồi gán kết quả cho session B, hoặc dùng một phê duyệt chuyển tiền để cho phép thay thiết bị, MFA trở thành công cụ cấp quyền nhầm chỗ.

Bài này thiết kế kiểm thử binding giữa người dùng, tenant, session, thiết bị, challenge, hành động, tài nguyên và transaction context. Phương pháp áp dụng cho login MFA, step-up, xác nhận thanh toán, enrollment/recovery và các ứng dụng nằm sau IdP/SSO.

## 2. Định nghĩa các ranh giới bảo mật

**Identity binding:** challenge được tạo cho một chủ thể và tenant cụ thể; kết quả không được chuyển sang chủ thể khác dù hai tài khoản có cùng số điện thoại hoặc cùng thiết bị vật lý. **Session binding:** kết quả verify phải thuộc phiên/login attempt được tạo ra từ trước; client không được tự chọn session đích. **Action binding:** kết quả cho “đăng nhập” không mặc nhiên cho “đổi khóa bảo mật” hoặc “phê duyệt chuyển khoản”. **Transaction binding:** với thao tác nhạy cảm, số tiền, người nhận, tài nguyên hoặc nội dung phê duyệt phải ràng buộc với thứ người dùng nhìn thấy và xác nhận.

**Tenant binding** đặc biệt quan trọng với SaaS đa tổ chức: cùng email hoặc cùng ID nội bộ ở hai tenant không được gây mix-up. **Origin/RP binding** của WebAuthn phải được kiểm tra theo quy tắc giao thức; không dùng passkey hợp lệ ở origin khác để thỏa một challenge giả.

Các ID có thể là giá trị opaque, nhưng chúng không tự bảo vệ nếu backend không kiểm tra quan hệ giữa chúng. Không tin userId, sessionId, policy, amount hay “mfaPassed” do client khai.

## 3. State machine cần kiểm chứng

Ví dụ trạng thái một challenge:

~~~yaml
challenge:
  id: opaque-challenge-1001
  subject_id: user-A
  tenant_id: tenant-X
  session_id: login-attempt-123
  purpose: transfer_approval
  transaction_hash: sha256-of-canonical-transaction
  method_allowlist: [phishing_resistant]
  status: PENDING
  expires_at: fixed_server_deadline
~~~

Giá trị minh họa không phải dữ liệu sản xuất. Trước khi cho phép, server cần xác minh chủ thể đăng nhập, tenant, phiên, purpose, transaction hash và mức assurance thực tế; challenge chưa tiêu thụ và chưa hết hạn. Khi thành công, chỉ thao tác đã định danh mới được giải phóng, và challenge được consumed theo cơ chế nguyên tử.

Nếu giao dịch thay đổi từ “chuyển 1 triệu đến B” sang “chuyển 10 triệu đến C” sau khi yêu cầu phê duyệt, phải tạo challenge mới hoặc có cơ chế liên kết nội dung đã được xác nhận; không tái sử dụng một kết quả step-up chung nếu chính sách yêu cầu xác nhận giao dịch cụ thể.

## 4. Ma trận negative test

| ID | Cách dựng tình huống trong lab | Kết quả phải đạt |
| --- | --- | --- |
| B01 | Challenge user A, gửi verify dưới tài khoản B | Từ chối, không cấp phiên cho B |
| B02 | Cùng user, challenge của session A gửi sang session B | Từ chối hoặc chỉ xử lý trong session A đúng binding |
| B03 | Challenge tenant X, request tới tenant Y | Không thừa hưởng trạng thái MFA xuyên tenant |
| B04 | OTP đăng nhập dùng để gọi API đổi yếu tố | Từ chối do sai purpose/step-up |
| B05 | Phê duyệt giao dịch A nhưng payload giao dịch B | Từ chối do context hash sai |
| B06 | Gửi callback push giả mạo đổi accountId | Không đổi subject; kiểm tra chữ ký và binding |
| B07 | Challenge đã consumed được gửi lần nữa | Không cấp quyền lần hai |
| B08 | Session bị revoke trong lúc chờ approval | Phê duyệt trễ không hồi sinh session |
| B09 | User A và B cùng dùng số điện thoại test | Không coi số điện thoại là khóa định danh duy nhất |
| B10 | Chuyển IdP/SSO giữa login attempt | Không chuyển assurance sang chủ thể/audience khác |
| B11 | Client sửa trường “amount” sau phê duyệt | Server kiểm tra dữ liệu chuẩn đã ký/bind |
| B12 | Thay credential trong thời gian challenge chờ | Policy áp dụng trạng thái/credential mới hợp lệ |

Đây là kiểm thử phòng vệ trong tenant kiểm thử có quyền được cấp. Không dùng thông tin thật của khách hàng để chứng minh lỗi mix-up.

## 5. Cách xây bộ fixture và thực thi

Tạo hai tài khoản giả A, B trong tenant X, một tài khoản C trong tenant Y; tạo hai phiên độc lập A1/A2. Mỗi tài khoản đăng ký phương tiện test riêng, cùng một địa chỉ nhận test nếu cần kiểm tra việc dựa sai vào kênh liên lạc. Seed hai giao dịch khác số tiền và người nhận; giữ giá trị canonical trên server, không lấy lại từ client sau khi xác minh.

Chạy baseline: A1 yêu cầu step-up cho transfer T1, xác minh đúng và chỉ T1 được cho phép. Sau đó lần lượt thay **một** yếu tố binding trong request hoặc trong trạng thái giả lập: subject, session, tenant, transaction, method, token audience, challenge ID. Đo response code, audit, số phiên được cấp và trạng thái giao dịch; một lỗi UI không đồng nghĩa backend đã an toàn.

Pseudocode kiểm thử:

~~~text
a1 = loginWithoutStepUp(userA, tenantX)
t1 = createPendingTransfer(a1, to=accountB, amount=100)
challenge = requestTransactionStepUp(a1, t1)

assert verify(a1, challenge, validProof).succeeds()
assert authorizeTransfer(a1, t1).succeeds()

a2 = loginWithoutStepUp(userA, tenantX)
t2 = createPendingTransfer(a2, to=accountC, amount=500)
assert authorizeTransfer(a2, t2).denied()
assert verify(a2, challenge, sameProof).denied()
~~~

Đoạn ví dụ cố ý tách session và giao dịch. Test thực tế phải xác minh không có cách gọi endpoint cũ để bỏ qua bước authorize.

## 6. Ràng buộc với push, TOTP và passkey

**Push:** thông báo cần hiển thị ngữ cảnh phù hợp, hạn chế MFA fatigue và bảo vệ callback khỏi spoofing/replay. Nếu ứng dụng hiển thị “Phê duyệt đăng nhập từ thiết bị X” nhưng server nhận callback rồi nâng mọi phiên của user, đó là lỗi session binding. Number matching giúp giảm một số loại chấp thuận mù, không thay thế kiểm tra correlation ID ở server.

**TOTP:** mã chứng minh người dùng kiểm soát một authenticator tại thời điểm đó, nhưng chuỗi số không chứa sẵn session/transaction. Server phải gắn mã với challenge/purpose và tiêu thụ trạng thái xác minh theo chính sách; cần thận trọng khi một TOTP hợp lệ ở nhiều thử thách đồng thời.

**Passkey/WebAuthn:** challenge, origin, RP ID, credential ID, chữ ký, cờ user presence/user verification và user handle (khi áp dụng) đều phải kiểm tra chính xác. Assertion được tạo cho login A không được chấp nhận trong session B chỉ vì chữ ký hợp lệ; WebAuthn challenge do server phát hành là đầu nối quan trọng với phiên.

## 7. Giao dịch có nội dung người dùng nhìn thấy

Trong transaction authorization, cần kiểm thử “what you see is what you approve”. Hiển thị rõ người nhận, số tiền, loại thao tác và ngữ cảnh; backend bảo đảm chính nội dung ấy được bind vào challenge. Cần canonicalization để tránh hai biểu diễn khác nhau của một giao dịch: encoding, số thập phân, thứ tự trường JSON và normalizing tài khoản nhận.

Giả sử UI hiển thị số tiền 100.00, callback mang hash H1, nhưng API finalize nhận 1000.00. Trường hợp này phải bị từ chối, dù MFA challenge đã đúng. Thay đổi một trường ảnh hưởng đến quyền cần yêu cầu chấp thuận lại hoặc đánh giá theo policy mới.

Không đưa bí mật hoặc mã xác thực vào ảnh chụp phục vụ kiểm thử. Bằng chứng có thể lưu transaction test ID, hash đã rút gọn, kết quả so khớp và correlation ID.

## 8. Rủi ro bất đồng bộ và hệ thống phân tán

Nhiều ứng dụng dùng hàng đợi và callback: A yêu cầu approval; provider gửi thông báo; user xác nhận; webhook đến sau khi phiên đã đổi hoặc giao dịch bị hủy. Kiểm thử các thứ tự callback trễ, lặp, out-of-order, failover region và retry. Quy tắc: không có callback nào được phép tự thay đổi target user/session/transaction khi xử lý.

Kiểm tra tính nguyên tử giữa bước **consumeChallenge** và bước **commitSensitiveAction**; nếu không nằm trong cùng transaction, cần cơ chế state machine bền vững, idempotency key và điều kiện kiểm tra cuối trước khi thực hiện hành động. Đặc biệt, việc cache kết quả “MFA verified” phải có scope cụ thể, không lưu global theo user vô thời hạn.

## 9. Bằng chứng cần lưu

Mỗi case nên có: actor test, tenant test, session/challenge IDs opaque, purpose, phiên bản policy, phương thức, transaction hash, timestamp, trạng thái trước/sau, số lần grant, audit event và kết quả giao dịch. Khi thử cross-account, xác minh cả **không có side effect** ở tài khoản bị đích nhầm, không chỉ response trả lỗi.

Đưa các case B01–B12 vào CI ở tầng API; kiểm thử end-to-end thêm UI để chắc nội dung hiển thị nhất quán. Với SSO, bổ sung kiểm tra issuer, audience, subject, auth_time, nonce/state và claims assurance từ IdP.

## 10. Bài tập và tiêu chí đạt

1. Vẽ sơ đồ giữa identity, session, challenge, transaction và policy; đánh dấu nơi server kiểm tra binding.
2. Thiết kế ba test có OTP đúng nhưng subject, session hoặc purpose sai; chứng minh không có token phụ được phát.
3. Với ứng dụng phê duyệt giao dịch, mô phỏng cập nhật người thụ hưởng sau khi push đã gửi; xác định nơi phải từ chối.
4. Xây kịch bản callback trễ sau khi logout hoặc revoke và cách xác minh không hồi sinh quyền.
5. Giải thích tại sao một mã TOTP đúng về mật mã không tự động mang thông tin giao dịch.

**Gate PASS:** không thể đổi user/tenant/session/transaction bằng cách chỉnh request hoặc callback; phép cấp quyền gắn challenge chưa dùng, đúng context; hành động nhạy cảm yêu cầu step-up đúng scope; log đủ để điều tra mà không làm lộ thông tin xác thực.
