# Kiểm thử trợ năng, độ trễ và gián đoạn nhà cung cấp

## 1. Mục tiêu và ranh giới

Một hệ thống MFA chỉ an toàn khi người dùng hợp lệ có thể hoàn tất xác thực trong điều kiện thực tế, kể cả khi dùng công nghệ hỗ trợ, kết nối chậm hoặc một nhà cung cấp tạm ngừng hoạt động. Bài này xây dựng kế hoạch kiểm thử ba thuộc tính: **khả năng tiếp cận**, **độ trễ có thể chấp nhận**, và **khả năng phục hồi khi phụ thuộc ngoài gặp sự cố**. Ba thuộc tính phải được đánh giá cùng với bảo đảm xác thực: cải thiện trải nghiệm không được biến thành đường vòng bỏ MFA.

Phạm vi gồm trang đăng nhập, bước chọn phương thức, thử thách TOTP, passkey/WebAuthn, khóa bảo mật, push approval, SMS/voice nếu chính sách cho phép, thông báo trạng thái, quá trình đăng ký phương tiện và luồng khôi phục. Không chỉ kiểm thử giao diện trình duyệt; API, mobile app, hệ thống IAM/SSO, nhà cung cấp SMS/push và bộ xác minh đều tham gia đường đi tới kết quả cuối.

Kết quả mong đợi là bộ bằng chứng có thể chạy lặp lại: ma trận tình huống, số đo có ngữ cảnh, log đã khử dữ liệu nhạy cảm, quyết định PASS/FAIL và danh sách rủi ro còn lại. Không lấy một lần đăng nhập thành công trong môi trường phát triển làm bằng chứng sản xuất an toàn.

## 2. Mô hình luồng và các lỗi cần phát hiện

Luồng điển hình là: người dùng chọn phương thức → ứng dụng tạo thử thách gắn tài khoản, phiên và thời hạn → giao diện trình bày yêu cầu → thiết bị hoặc nhà cung cấp chuyển phản hồi → bộ xác minh kiểm tra → ứng dụng cấp phiên đúng mức bảo đảm. Mỗi chặng có thể lỗi khác nhau.

- **Trợ năng:** tiêu điểm bàn phím bị mất, thông báo lỗi không được đọc, mã OTP bị chia ô khó dán, đồng hồ đếm ngược không đủ thời gian, biểu tượng push chỉ có màu sắc, xác minh sinh trắc học không có lựa chọn khác.
- **Độ trễ:** mạng chậm, gửi SMS có hàng đợi, dịch vụ WebAuthn phản hồi trễ, nhiều lần bấm tạo thử thách trùng, hiển thị loading mãi hoặc hết hạn trước khi mã đến.
- **Phụ thuộc ngoài:** SMS gateway trả lỗi, nhà cung cấp push mất kết nối, IdP tăng lỗi 5xx, kênh voice bị giới hạn, vùng đám mây mất kết nối, đồng hồ sai làm TOTP thất bại.
- **An ninh:** khi timeout, backend vô tình cấp token chưa MFA; retry làm tiêu thụ OTP hai lần; fallback từ passkey xuống SMS không qua chính sách; chuyển nhà cung cấp làm mất ràng buộc challenge.

Ranh giới tin cậy cần ghi rõ: UI không quyết định đã vượt MFA, nhà cung cấp thông báo không được tự cấp quyền, và trạng thái cuối được xác thực ở phía máy chủ với giao dịch nguyên tử.

## 3. Kiểm thử trợ năng có phương pháp

Bắt đầu từ tiêu chí WCAG phù hợp với sản phẩm và kiểm thử thủ công bằng bàn phím, trình đọc màn hình, phóng to, giảm chuyển động, tương phản, ngôn ngữ và thiết bị di động. Công cụ tự động có thể chỉ ra lỗi kỹ thuật nhưng không thay thế người sử dụng công nghệ hỗ trợ.

1. Dùng phím Tab/Shift+Tab/Enter/Escape đi hết lựa chọn MFA, gửi lại mã, đổi phương thức và hủy. Thứ tự focus phải hợp lý; dialog mở phải đưa focus vào đúng vị trí và trả focus khi đóng.
2. Kiểm tra label, mô tả trợ giúp, lỗi gắn với trường và vùng thông báo động. Trình đọc màn hình phải diễn đạt nguyên nhân thất bại và hướng khắc phục, không đọc to mã bí mật trong log hoặc vùng công khai.
3. Kiểm thử nhập OTP bằng trình quản lý mật khẩu, dán chuỗi, IME, bàn phím số trên di động và chức năng tự điền có kiểm soát. Không cấm dán nếu không có lý do an ninh cụ thể; ngăn dán không chống được phishing.
4. Khi giới hạn thời gian là đặc tính bảo mật của mã, trình bày thời lượng rõ ràng và có phương thức thay thế an toàn thay vì tăng thời gian hiệu lực vô hạn. Thông báo mã hết hạn phải dễ hiểu, thao tác yêu cầu mã mới không tự động tăng cấp quyền.
5. Thử trường hợp người dùng không thể dùng vân tay, không nhận thông báo push, không có sóng di động hoặc không cầm được thiết bị; lựa chọn thay thế phải đạt chính sách bảo đảm, không phải “bỏ qua MFA”.

Phân biệt **trợ năng của UI** và **khả dụng của phương tiện xác thực**. Một trang tuân thủ WCAG vẫn có thể loại trừ người dùng chỉ vì doanh nghiệp bắt buộc duy nhất một loại thiết bị. Tập kiểm thử vì thế phải bao gồm chính sách đăng ký, thay thế và trợ giúp hỗ trợ.

## 4. Đo độ trễ và xác lập ngưỡng

Định nghĩa riêng các mốc: lúc người dùng yêu cầu thử thách, lúc API chấp nhận, lúc nhà cung cấp nhận hàng đợi, lúc thiết bị nhận thông báo, lúc người dùng phê duyệt, lúc bộ xác minh hoàn tất. Không gom toàn bộ vào một con số “MFA chậm”.

Thu thập p50, p95, p99, tỷ lệ timeout, tỷ lệ gửi thành công, tỷ lệ thử lại, thời gian đến mã và tỷ lệ hoàn thành theo phương thức, thiết bị, vùng mạng và thời điểm. Các ngưỡng trong ví dụ dưới đây chỉ là **giả định của kịch bản thử**, không phải tiêu chuẩn áp dụng chung.

| Chỉ số | Ngưỡng giả định trong lab | Cách đánh giá |
| --- | --- | --- |
| API tạo thử thách p95 | Dưới 800 ms | Đo tại server, tách thời gian nhà cung cấp |
| Tỷ lệ lỗi gửi thông báo | Dưới 1% khi provider bình thường | Phân biệt lỗi vĩnh viễn/tạm thời |
| Thời gian UI có thông báo rõ ràng | Dưới 2 giây | Kiểm thử với mạng chậm và screen reader |
| Phần trăm người dùng hoàn tất luồng | Mức mục tiêu do tổ chức phê duyệt | Phân nhóm, tránh lấy trung bình che nhóm yếu thế |

Không điều chỉnh TTL của OTP chỉ để đạt một dashboard đẹp. Nếu mã đến sau khi hết hạn, phải phát hiện nguyên nhân về hàng đợi, đồng hồ, vùng mạng hoặc lựa chọn kênh. Thử thách mới phải hủy hoặc vô hiệu hóa thử thách cũ theo quy tắc đã thiết kế; không để hai mã cùng hợp lệ tùy tiện.

## 5. Thử nghiệm gián đoạn nhà cung cấp

Tạo **stub provider** trong môi trường thử nghiệm có thể trả 429, 500, 503, timeout, chậm ngẫu nhiên, gửi trùng, giao thông báo sai thứ tự và xác nhận thành công nhưng thực tế không giao. Không phát sinh SMS/push thật với số hay tài khoản người dùng sản xuất.

Kịch bản kiểm thử chuẩn:

- **Provider chậm:** backend có timeout hữu hạn, giao diện thông báo đang chờ, người dùng không bị mắc kẹt. Hàng đợi không tăng vô hạn và retry có backoff/jitter, tôn trọng giới hạn tốc độ.
- **Provider lỗi hoàn toàn:** hệ thống ghi sự cố, ngừng gửi lại vô ích, đưa ra lựa chọn phương thức khác **chỉ nếu policy và trạng thái đăng ký cho phép**. Không tự cấp phiên bỏ qua.
- **Provider trả phản hồi trùng:** xử lý idempotent theo request/challenge ID; một lần phê duyệt không tạo nhiều phiên.
- **Chuyển vùng/nhà cung cấp:** bảo toàn ràng buộc user, challenge, TTL, số lần thử và dấu vết kiểm toán; không tái sử dụng secret ở môi trường sai.
- **Phục hồi sau sự cố:** kiểm tra hàng đợi tồn, thông báo cũ đến muộn phải bị từ chối nếu challenge đã hết hạn hoặc bị thay thế; không “phê duyệt bù” cho phiên đã hủy.

Luồng dự phòng quan trọng nhất là **fail closed cho tài nguyên nhạy cảm**: người dùng có thể nhận thông báo lỗi, được hướng dẫn thử phương thức đã đăng ký khác hoặc dùng quy trình truy cập khẩn cấp được phê duyệt, nhưng không được vượt qua cổng bảo đảm chỉ vì SMS gateway gặp sự cố.

## 6. Ma trận test case tối thiểu

| ID | Điều kiện | Thao tác | Kết quả phải kiểm chứng |
| --- | --- | --- | --- |
| A01 | Chỉ dùng bàn phím | Đăng nhập, chọn TOTP, nhập mã | Focus tuần tự, lỗi đọc được, không thao tác chuột bắt buộc |
| A02 | Screen reader bật | Thử mã sai và mã hết hạn | Thông báo phân biệt, không lộ secret |
| A03 | Phóng to 200–400% | Đổi phương thức và hủy | Không mất nút chính hoặc nội dung |
| L01 | RTT cao, mất gói | Yêu cầu SMS rồi gửi lại | UI có trạng thái, rate limit, không trùng challenge vô hạn |
| L02 | Thông báo đến sau TTL | Nhập mã cũ | Bị từ chối, có đường yêu cầu mới |
| P01 | Gateway trả 503 | Bắt đầu MFA qua SMS | Không cấp session trước khi verify |
| P02 | Push trả callback trùng | Phê duyệt một lần | Một kết quả duy nhất, audit đủ |
| P03 | Provider hồi phục | Nhận push cũ sau khi đã hủy | Phản hồi cũ không có hiệu lực |
| P04 | Fallback bị policy cấm | Cố ép tham số “sms” qua API | 403/deny hoặc lỗi chính sách tương đương, không hạ bảo đảm |
| C01 | Người dùng thiếu phương tiện chính | Chọn luồng hỗ trợ | Có phương án an toàn/được phê duyệt, không backdoor |

Mỗi test cần lưu: mã ca thử, phiên bản policy, loại tài khoản, phương thức, điều kiện mạng, hành động, kết quả API, trạng thái server, sự kiện audit, thời điểm và kết luận. Tách dữ liệu giả khỏi dữ liệu cá nhân thật.

## 7. Mẫu thực hành fault injection

Một bộ giả lập có thể cung cấp các chế độ sau mà không cần tích hợp nhà cung cấp thật:

~~~yaml
provider_stub:
  mode: delayed_503
  delay_ms: 1500
  http_status: 503
  duplicate_callback: false
  drop_delivery: true
test_expect:
  challenge_state: pending_or_failed
  session_mfa_level: not_satisfied
  retry_policy: bounded_exponential_backoff
  audit_event: provider_delivery_failed
~~~

Chạy cùng tình huống cho SMS, push và các luồng có provider ngoài. Với passkey/WebAuthn, mô phỏng thiết bị không hỗ trợ, user cancel và challenge hết hạn thay vì giả vờ đã có chữ ký hợp lệ. Kiểm thử có thể tự động hóa bằng API/UI integration, nhưng quan sát screen reader, ngôn ngữ và trải nghiệm nhận thông báo vẫn cần kiểm thử thủ công.

## 8. Quan sát và dữ liệu nhạy cảm

Correlation ID cần xuyên suốt request → challenge → provider → verification → audit mà không chứa mã OTP, bí mật TOTP, số điện thoại đầy đủ, dữ liệu sinh trắc học hoặc nội dung chữ ký. Giám sát theo tỷ lệ lỗi và độ trễ, không đưa secret vào logs/traces. Mọi trace phục vụ kiểm thử phải có chính sách lưu giữ và quyền truy cập giới hạn.

Khi giả lập lỗi nhà cung cấp, cần kiểm tra cả cảnh báo vận hành: cảnh báo có phát hiện tăng timeout không; người trực có phân biệt nhà cung cấp hỏng với credential stuffing; dashboard có cho thấy người dùng bị ảnh hưởng theo vùng/phương thức; runbook có nêu hành động dự phòng đúng bảo đảm và rollback hay không.

## 9. Tiêu chí nghiệm thu và bài tập

Một đợt thử PASS khi mọi trường hợp bắt buộc trong ma trận có bằng chứng, không có đường vòng cấp phiên khi MFA chưa được xác minh, không có lỗi trợ năng nghiêm trọng chưa được xử lý, và các SLO đã phê duyệt được đo theo đúng điều kiện. Lỗi về bảo đảm xác thực luôn có ưu tiên cao hơn việc cải thiện vài phần trăm tốc độ.

**Bài tập 1:** thiết kế luồng có ba phương thức TOTP, passkey và SMS; chọn cách xử lý khi SMS chậm hai phút nhưng TTL mã chỉ một phút. Giải thích tại sao kéo dài TTL không phải giải pháp mặc định.

**Bài tập 2:** dựng ma trận bàn phím/screen reader cho bước đăng ký passkey; xác định sự kiện focus, lỗi canceled, phương án thay thế và bằng chứng.

**Bài tập 3:** tạo bảng fault injection 429/503/timeout/duplicate/late callback và chỉ rõ server state cần quan sát, tiêu chí idempotence, retry và fail-closed.

**Checklist cuối:** có kiểm thử người dùng với công nghệ hỗ trợ; có số đo p95/p99 theo phân nhóm; có fault injection không dùng dữ liệu thật; có kiểm soát downgrade; có cảnh báo/runbook; có bằng chứng về challenge binding và quyền truy cập sau lỗi. Đây là điểm cân bằng giữa an toàn, tin cậy và khả năng sử dụng trong vận hành MFA.
