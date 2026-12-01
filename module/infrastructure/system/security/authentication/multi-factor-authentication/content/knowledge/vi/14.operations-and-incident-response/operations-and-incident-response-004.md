# Tính sẵn sàng, dự phòng và xử lý gián đoạn dịch vụ MFA

## 1. Vì sao MFA là hạ tầng trọng yếu

Khi MFA gặp sự cố, người dùng hợp lệ có thể bị khóa khỏi hệ thống, còn tổ chức chịu áp lực tắt kiểm soát để khôi phục công việc. Thiết kế vận hành phải đạt hai mục tiêu đồng thời: **dịch vụ xác thực có khả năng tiếp tục hoặc phục hồi** và **việc suy giảm không biến thành đường bỏ qua kiểm tra bảo mật**. Đây là bài toán kiến trúc, quy trình và con người, không chỉ là thêm nhiều máy chủ.

Phân biệt tính sẵn sàng của toàn bộ hành trình: ứng dụng yêu cầu MFA, Identity Provider (IdP), nguồn danh tính, kho authenticator, dịch vụ phát challenge, bộ xác minh, cơ sở dữ liệu trạng thái, TOTP time source, WebAuthn verifier, nhà cung cấp SMS/push và mạng của người dùng. Một thành phần hoạt động không có nghĩa luồng đăng nhập đầu-cuối đang hoạt động.

## 2. Các lớp phụ thuộc và điểm lỗi

Vẽ sơ đồ dependency của mỗi phương thức:

- **TOTP:** dữ liệu secret được bảo vệ, thời gian hệ thống, chính sách lệch đồng hồ, trạng thái chống replay và phiên đăng nhập. Không phụ thuộc nhà mạng khi tạo mã trên thiết bị nhưng vẫn phụ thuộc dịch vụ xác minh.
- **SMS/voice:** kho challenge + SMS gateway/carrier + thời gian giao mã + kênh liên lạc, có thể lỗi theo vùng hoặc bị SIM swap. Phương thức có giới hạn về phishing resistance.
- **Push:** service phát challenge, push provider, thiết bị người dùng, callback, session binding, rate limit và xử lý MFA fatigue.
- **FIDO2/passkey:** browser/platform authenticator, RP ID/origin, challenge server, public key store và xác minh chữ ký. Không giả định WebAuthn là offline chỉ vì không dùng SMS.
- **SSO/federation:** IdP upstream, mapping mức bảo đảm, phiên downstream, token validation, JWKS/cache, endpoint federation.

Mỗi điểm lỗi cần biết ảnh hưởng, phạm vi tenant/người dùng, giám sát, khả năng dự phòng và điều kiện dừng. Rủi ro split-brain giữa hai vùng có thể nghiêm trọng hơn việc một vùng tạm ngừng: nếu replay state không đồng bộ, cùng challenge có thể được chấp nhận hai lần.

## 3. Thiết kế HA và tính nhất quán

Có thể dùng nhiều replica/stateless frontend, load balancer có health check, database cluster, hàng đợi bền vững, kết nối nhiều provider và vùng dự phòng. Tuy nhiên **trạng thái an ninh phải nhất quán**: challenge PENDING/CONSUMED/EXPIRED, secret rotation, revoke factor, session revocation, rate-limit counter và ngoại lệ khẩn cấp không được mỗi replica quyết định độc lập.

Phân biệt replication đồng bộ/bất đồng bộ, RPO và khả năng chịu mất dữ liệu. Nếu một region chưa nhận sự kiện revoke, chuyển vùng có thể làm phương tiện đã mất lại có hiệu lực. Hãy thiết kế failover chặn quyền nhạy cảm hoặc yêu cầu kiểm tra ở nguồn trạng thái mạnh hơn trong các khoảng không bảo đảm consistency.

Bản sao secret/credential phải được mã hóa, kiểm soát khóa, phân quyền và kiểm tra khả năng phục hồi; nhiều bản sao không được tự động đồng nghĩa nhiều nơi có thể đọc plaintext secret.

## 4. Fail closed, degrade safely và ngoại lệ

**Fail closed:** nếu không chứng minh được MFA ở mức yêu cầu thì không cấp phiên hoặc quyền nhạy cảm. **Degrade safely:** nếu SMS gateway hỏng, có thể cho người dùng chọn passkey/TOTP đã đăng ký và chính sách chấp nhận, hoặc hướng dẫn quy trình hỗ trợ; không chuyển từ strong MFA xuống password-only vô điều kiện.

Phân loại ứng dụng theo rủi ro: truy cập sản xuất đặc quyền, dữ liệu nhạy cảm, hệ thống văn phòng thường và dịch vụ không tương tác. Với ứng dụng ít nhạy cảm, có thể duy trì session hiện có trong thời hạn chính sách; điều này không đồng nghĩa tạo phiên mới chưa MFA. Chính sách offline/cache assurance phải có TTL, ràng buộc chủ thể/thiết bị và điều kiện thu hồi.

Break-glass là quy trình riêng có chủ sở hữu, approval, logging, giới hạn quyền, thời hạn, hậu kiểm, không phải một cờ “disable MFA” phổ quát.

## 5. Bảng chiến lược dự phòng

| Sự cố | Dấu hiệu | Phương án phục hồi an toàn |
| --- | --- | --- |
| Một replica verifier lỗi | Tăng 5xx ở một nút | Route sang replica khỏe, không mất consumed state |
| DB challenge mất kết nối | Xác minh timeout | Chặn grant mới; khôi phục hoặc chuyển sang nguồn có tính nhất quán |
| SMS provider 503 | Mã đến chậm/thất bại | Backoff, kênh đã đăng ký khác nếu policy cho, không bỏ MFA |
| Push provider outage | Callback không tới | Thông báo rõ, chọn phương thức đủ bảo đảm khác |
| Đồng hồ lệch | TOTP sai hàng loạt | Kiểm tra NTP/clock, không tăng cửa sổ tùy tiện |
| IdP/JWKS lỗi | Token không verify được | Sử dụng cache khóa theo policy hoặc fail closed, không bỏ signature check |
| Vùng đám mây lỗi | Nhiều phụ thuộc mất | Failover có kiểm thử replay/revoke/secret nhất quán |
| Kho secret bị nghi lộ | Credential có nguy cơ | Điều tra, cô lập, rotate/revoke theo thứ tự đã lập kế hoạch |

Không coi việc đẩy lỗi sang kênh SMS là dự phòng đạt yêu cầu nếu tài khoản admin cần phishing-resistant assurance.

## 6. RTO, RPO, SLO và sức chịu tải

Đặt mục tiêu theo đường đi và tác động: uptime của verify API, tỷ lệ xác thực thành công, p95/p99 thời gian, challenge expiration, provider delivery rate, tỷ lệ fallback, tỷ lệ người dùng bị khóa và số phiên có assurance không thỏa. SLO về bảo mật không được bị “đổi” lấy uptime: zero unauthorized grant là gate quan trọng.

RTO là thời gian tổ chức chấp nhận để phục hồi chức năng; RPO là mức dữ liệu có thể mất khi phục hồi. Đối với dữ liệu revoke hoặc consumed, RPO lớn có thể gây rủi ro an ninh; các giá trị phải do chủ sở hữu rủi ro phê duyệt, không lấy một ngưỡng số chung áp cho mọi hệ thống.

Thử nghiệm lúc cao điểm, khi provider throttle 429, network partitions, clock skew và khi các đội cùng thực hiện khôi phục. Một cụm có ba replica vẫn có thể trở thành điểm lỗi đơn nếu tất cả dùng cùng database hoặc cùng nhà cung cấp SMS.

## 7. Diễn tập khôi phục trong sandbox

Tạo test tenant, account, phương tiện giả và challenge mới; chụp snapshot của phiên bản policy và cơ sở dữ liệu test. Diễn tập:

1. Baseline xác minh MFA hợp lệ, chứng minh audit và session binding.
2. Cắt kết nối một replica; route lại mà không mất thông tin challenge.
3. Tạo 20 request song song dùng một OTP trong lúc failover; chứng minh chỉ một lần consumed thành công.
4. Revoke factor rồi mô phỏng region dự phòng chưa đồng bộ; chứng minh không dùng được factor đã revoke.
5. Cho provider trả timeout/503; xác minh UI phản hồi và không cấp phiên.
6. Phục hồi provider; callback đến muộn không hồi sinh challenge đã expired.
7. Xác minh dashboard, cảnh báo, runbook, quyền quyết định và thời điểm phục hồi.

Không tiến hành fault injection trực tiếp lên provider hoặc tenant sản xuất khi chưa có ủy quyền và kế hoạch dừng.

## 8. Runbook ứng phó sự cố

**Phát hiện:** xác định triệu chứng, phạm vi tenant/vùng/phương thức, mức ảnh hưởng và tài nguyên nhạy cảm. **Khoanh vùng:** chặn các thao tác gây thêm rủi ro, bảo vệ session và secret, xác định nguồn trạng thái chuẩn. **Giảm thiểu:** route traffic hoặc dùng phương thức dự phòng đủ assurance, không cấp ngoại lệ tràn lan. **Khôi phục:** kiểm tra revoked/consumed state, clock, policy, token issuer, thông báo còn tồn. **Hậu kiểm:** xác định lỗi thiết kế, cải tiến capacity, test, alert, owner.

Tình huống quyết định cần ghi: ai được bật failover; điều kiện cho phép; khi nào phải rollback; mọi exception có hết hạn không; ai kiểm tra số phiên được cấp trong lúc outage? Khi kích hoạt break-glass, quyền, TTL và audit phải được thực thi, không chỉ ghi trong tài liệu.

## 9. Bằng chứng và kiểm thử chấp nhận

| ID | Bài thử | Kết quả mong đợi |
| --- | --- | --- |
| H01 | Fail một replica | Verify tiếp tục, cùng challenge không double-grant |
| H02 | DB mất kết nối | Không cấp phiên chưa verify |
| H03 | Provider gửi callback trùng sau hồi phục | Idempotent, không tạo grant mới |
| H04 | Revoke factor trước failover | Region mới không chấp nhận factor cũ |
| H05 | Session cũ khi policy tăng | Không vượt step-up do cache |
| H06 | Outage toàn bộ kênh yếu | Có thông báo/luồng dự phòng được phê duyệt, không bypass |
| H07 | Break-glass trong lab | Có approval, TTL, scope và audit |
| H08 | Khôi phục hoàn tất | Alert hạ, queue sạch theo policy, không mất audit |

Ghi timeline theo đồng hồ đồng bộ, correlation ID, policy version, trạng thái challenge và log đã khử secret. Không đưa OTP, TOTP seed, token hoặc recovery code vào báo cáo.

## 10. Bài tập

1. Vẽ dependency graph cho MFA dùng TOTP, passkey, SMS và SSO; xác định ít nhất năm điểm lỗi chung.
2. Chọn cơ chế failover DB challenge và giải thích cách bảo toàn trạng thái consumed/revoked.
3. So sánh ba lựa chọn khi provider outage: fallback đủ assurance, tạm dừng grant mới, break-glass có kiểm soát.
4. Thiết kế dashboard SLO kết hợp khả dụng và an ninh, nêu sai lầm nếu chỉ đo HTTP 200.
5. Viết bài kiểm thử outage và phục hồi có bằng chứng không cấp phiên sai.

**Kết luận:** dịch vụ MFA sẵn sàng là hệ thống có đường xác thực và khôi phục đáng tin cậy; không phải hệ thống luôn cho phép đăng nhập bất chấp trạng thái yếu tố xác thực.
