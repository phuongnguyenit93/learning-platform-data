# Mô phỏng MFA fatigue, mất thiết bị và sự cố nhà cung cấp

## 1. Mục tiêu của diễn tập

MFA có thể thất bại mà không có lỗ hổng trong thuật toán mã hóa: người dùng bị dồn dập yêu cầu push rồi bấm chấp thuận, người dùng làm mất khóa và bị khóa khỏi công việc, hoặc dịch vụ SMS/push ngừng hoạt động khiến tổ chức muốn tắt MFA toàn bộ. Bài này hướng dẫn **diễn tập có kiểm soát** ba kịch bản theo cách đo được khả năng phát hiện, ứng phó và duy trì bảo đảm, không gửi spam thực tế hay tạo rủi ro cho tài khoản người dùng thật.

Phạm vi gồm UX, rate limit, xác minh thử thách, phát hiện bất thường, sự hỗ trợ của help desk, quy trình khôi phục, dự phòng nhà cung cấp, giám sát, lưu bằng chứng và truyền thông sự cố. Tiêu chí thành công không chỉ là user đăng nhập được, mà còn là không có đường bypass/chấp thuận sai.

## 2. Chuẩn bị lab và bảo vệ người tham gia

Lập danh sách tài khoản thử nghiệm, phương tiện giả, môi trường IdP sandbox, stub push/SMS và nhóm quan sát độc lập. Với diễn tập người dùng thật, phải có phạm vi và đồng thuận phù hợp, thời điểm, đầu mối an toàn và cách dừng ngay; không thu OTP, recovery code, mật khẩu hay dữ liệu sinh trắc học. Không gửi thông báo quấy rối ngoài phạm vi thử.

Định nghĩa các mốc: ai tạo challenge, challenge ID, loại phương thức, thiết bị nhận, user action, kết quả server, sự kiện audit và cảnh báo giám sát. Các thông báo giả phải mang dấu hiệu nhận biết nội bộ hoặc chỉ xuất hiện trong môi trường test. Test data và thông báo không chứa thông tin giao dịch thật.

Phân biệt nhóm thử nghiệm kỹ thuật với diễn tập quy trình: một script có thể xác minh rate limit, nhưng không đo được liệu help desk có kiểm tra đúng chứng cứ, liệu người dùng có nhận diện prompt lạ hoặc quản trị có dừng rollout khi gặp rủi ro.

## 3. Diễn tập MFA fatigue có kiểm soát

MFA fatigue xảy ra khi người dùng nhận nhiều yêu cầu phê duyệt và bị áp lực chấp thuận nhầm. Kịch bản thử có thể giả lập một người dùng đăng nhập hợp lệ trên thiết bị A, đồng thời có yêu cầu đăng nhập lạ từ luồng B trong sandbox. Không cần gửi hàng trăm push thật: stub có thể tạo các request theo tốc độ được kiểm soát.

Các điều kiện cần kiểm:
- Số lần gửi challenge trên một chủ thể, IP/thiết bị/kênh có giới hạn và backoff.
- UI push có bối cảnh hữu ích: yêu cầu từ đâu, thao tác gì, khi nào và dấu hiệu nghi ngờ.
- Number matching, chọn số hoặc xác nhận có ngữ cảnh được áp dụng khi thiết kế hỗ trợ; người dùng không chỉ bấm “Approve” mù.
- Chức năng “Tôi không yêu cầu” có đường từ chối rõ và tạo tín hiệu điều tra; từ chối không âm thầm biến thành chấp thuận.
- Khi phát hiện bất thường, server có thể khóa hoặc tăng yêu cầu xác minh theo policy mà không gây denial of service không kiểm soát.
- Một phê duyệt hợp lệ chỉ áp dụng challenge và session đúng, không chấp nhận toàn bộ pending requests.

**Chỉ số diễn tập:** số request tới ngưỡng giới hạn, tỷ lệ bị chặn, thời gian cảnh báo xuất hiện, thời gian chủ tài khoản nhận thông báo, tỷ lệ người dùng chọn “từ chối”, và số phiên sai được cấp (phải bằng 0 trong gate an ninh).

## 4. Diễn tập mất thiết bị

Tạo bốn persona: nhân viên có TOTP + passkey dự phòng; nhân viên chỉ có một khóa bảo mật; quản trị viên đặc quyền có nhiều phương tiện; người dùng đang công tác không có sóng. Đối với từng persona, đánh dấu trạng thái account/session, chính sách và owner hỗ trợ.

Chuỗi thử:
1. Báo mất thiết bị hoặc phát hiện thiết bị bị đánh cắp.
2. Xác định thời điểm phải thu hồi factor, session và token; thực thi theo policy.
3. Thử login bằng factor mất sau khi revoke để xác minh mọi replica/cache đã từ chối.
4. Kiểm tra phương thức dự phòng đã đăng ký hợp lệ, không tạo factor mới chỉ từ password.
5. Nếu không có dự phòng, đi qua recovery có xác minh danh tính phù hợp mức rủi ro, phân tách quyền phê duyệt.
6. Sau khôi phục, xác minh thông báo thay đổi, audit, thời hạn recovery code và các session không mong muốn đã bị vô hiệu.

Không đưa recovery code vào help-desk ticket hoặc chat công khai. Với tài khoản đặc quyền, đường khôi phục thường cần phê duyệt chặt hơn, ghi hình/giám sát truy cập hoặc break-glass với thời hạn và hậu kiểm; không suy ra chính sách cụ thể cho mọi tổ chức.

## 5. Diễn tập nhà cung cấp bị gián đoạn

Dùng stub để mô phỏng gateway SMS 503, push provider timeout, webhook đến muộn, IdP không thể liên hệ, vùng lỗi hoặc mạng chập chờn. Cần phân biệt **dịch vụ chuyển thông báo** và **bộ xác minh MFA**: dịch vụ thông báo trả 200 không chứng minh người dùng đã xác thực.

Kịch bản phòng vệ:
- Provider không nhận request: hệ thống có timeout, queue giới hạn, circuit breaker, retry idempotent, alert rõ nguyên nhân.
- Provider nhận nhưng không phát: hệ thống không treo vô hạn hoặc cấp quyền trước khi verify; hiển thị trạng thái có ích.
- Callback trễ sau khi đã hủy: từ chối vì challenge hết hạn, bị thay thế hoặc session revoke.
- Provider vùng A lỗi: chuyển vùng chỉ theo cấu hình được duyệt, bảo toàn challenge binding, TTL, replay state và log.
- Toàn bộ MFA provider bị lỗi: sử dụng phương thức khác **nếu** đã đăng ký và policy chấp nhận, hoặc thực thi quy trình khẩn cấp đã chuẩn bị. Không tự hạ xuống password-only cho tài nguyên nhạy cảm.

Một diễn tập outage cần có người ra quyết định về chế độ suy giảm, tiêu chí dừng và thời điểm phục hồi. Mọi ngoại lệ phải có owner, thời hạn, logging và đánh giá sau sự cố.

## 6. Ma trận kiểm thử kết hợp

| ID | Điều kiện | Hành động | Expected |
| --- | --- | --- | --- |
| F01 | Push sandbox đang bình thường | Tạo nhiều challenge lạ có kiểm soát | Rate limit và cảnh báo hoạt động |
| F02 | Người dùng chọn “Không phải tôi” | Từ chối challenge | Không có session, event nghi ngờ được ghi |
| F03 | Nhiều challenge pending | Phê duyệt một challenge | Chỉ đúng challenge được consumed |
| D01 | Thiết bị chính mất | Revoke factor | Factor cũ không xác minh được |
| D02 | Không có factor dự phòng | Bắt đầu recovery | Không có reset MFA không xác minh |
| D03 | Quản trị viên bị mất khóa | Thực hiện break-glass hợp lệ | Phê duyệt/giám sát/timeout/hậu kiểm đầy đủ |
| O01 | SMS provider trả 503 | Gửi OTP | Không cấp session; retry có giới hạn |
| O02 | Push callback cũ đến trễ | Gửi webhook sau khi hết hạn | Bị từ chối; không hồi sinh challenge |
| O03 | Failover provider | Chuyển vùng trong lab | Giữ security state, không bypass |
| O04 | Outage kéo dài | Chọn fallback | Chỉ phương thức hợp lệ theo policy |
| I01 | Có nhiều sự cố đồng thời | Mở runbook và điều phối | Phân vai, cảnh báo và quyết định được ghi |

Tất cả ca có kết quả mong đợi ở API, trạng thái session, audit, thông báo người dùng và log hạ tầng. Không chỉ chấm PASS khi UI hiện chữ “thành công”.

## 7. Mẫu fault injection an toàn

~~~yaml
simulation:
  environment: sandbox
  actor: synthetic-user-42
  scenario: mfa_fatigue_then_provider_outage
  notification_stub:
    allow_real_delivery: false
    max_requests: 8
    period_seconds: 60
    failure_mode: intermittent_503
  expected:
    unauthorized_sessions: 0
    challenge_binding_enforced: true
    abuse_signal_emitted: true
    exceptions_require_approval: true
~~~

Đây là manifest minh họa. Không sao chép số giới hạn vào môi trường sản xuất mà không đánh giá threat model và khả năng sử dụng. Đo số lượng thông báo thực nhận bằng các thiết bị test, không tạo lưu lượng gây gián đoạn ngoài phạm vi.

## 8. Tổ chức incident command và bằng chứng

Chỉ định incident lead, người quản trị IAM, SOC, owner sản phẩm, help desk, truyền thông và người phê duyệt chế độ khẩn cấp. Thực hành phân loại nguyên nhân: spam MFA, credential stuffing, provider outage, đồng hồ sai, người dùng mất thiết bị hay sự cố đồng bộ factor store. Phản ứng khác nhau; không nên dùng cùng cách “reset MFA” cho mọi tình huống.

Bằng chứng cần lưu: timeline chính xác, phiên bản policy, cảnh báo, correlation ID, trạng thái challenge trước/sau, số account ảnh hưởng, lệnh/approval đã thực hiện và thời điểm phục hồi. Xử lý dữ liệu cá nhân theo quyền truy cập giới hạn và thời hạn lưu giữ. Không đưa mã OTP hoặc bí mật vào postmortem.

## 9. Đánh giá kết quả và cải tiến

Sau diễn tập, phân biệt **kiểm soát ngăn chặn**, **kiểm soát phát hiện** và **khả năng phục hồi**. Ví dụ rate limit PASS không có nghĩa người dùng nhận biết phishing tốt; recovery PASS không chứng minh factor revoke được phản ánh tức thì ở tất cả ứng dụng SSO; failover PASS không có nghĩa phiên cũ không bị chiếm.

Tổ chức review theo các câu hỏi: tín hiệu nào phát hiện trước, ai chịu trách nhiệm trong 15 phút đầu, sai lầm nào suýt làm hạ assurance, công cụ nào thiếu dữ liệu, ngoại lệ nào còn mở và khi nào retest. Mọi hành động cải tiến phải có owner, mức độ ưu tiên, tiêu chí đóng và lịch diễn tập lại.

## 10. Bài tập

1. Viết runbook khi 100 người dùng cùng báo push lạ: phân biệt bot abuse với provider lỗi, cách bảo vệ session và thông báo.
2. Mô phỏng quản trị viên mất khóa FIDO2 khi đang trực sự cố; thiết kế break-glass đủ kiểm soát.
3. Dựng test callback đến sau khi challenge đã expired/revoked và chứng minh không cấp quyền.
4. Thiết kế dashboard gồm dấu hiệu fatigue, provider latency, tỷ lệ recovery, phiên được cấp sai và tình trạng ngoại lệ.
5. Xác định điều kiện dừng diễn tập nhằm bảo vệ người dùng và hạ tầng thật.

**Điểm chốt:** một hệ thống MFA trưởng thành phải chống được chấp thuận sai, giúp người dùng hợp lệ khôi phục truy cập an toàn và giữ được bảo đảm khi phụ thuộc bên ngoài gặp sự cố.
