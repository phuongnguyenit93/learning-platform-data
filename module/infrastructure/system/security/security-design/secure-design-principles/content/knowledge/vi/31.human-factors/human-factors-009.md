# Thiết kế recovery cho người dùng

> **Bối cảnh:** Bài học thuộc chương **Human factors** của mô-đun **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Trọng tâm là áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy và giảm bề mặt tấn công vào quá trình khôi phục quyền truy cập. Recovery phải đủ an toàn để chống chiếm đoạt tài khoản, đồng thời đủ rõ ràng để một người đang gặp sự cố vẫn có thể hoàn tất.

## 1. Recovery là một phần của hệ thống xác thực

**Recovery** (khôi phục quyền truy cập) là tập hợp quy trình giúp chủ tài khoản lấy lại khả năng sử dụng dịch vụ khi không thể hoàn thành cách xác thực thông thường: quên mật khẩu, mất thiết bị chứa passkey, mất ứng dụng MFA, thay số điện thoại, mất quyền truy cập email hoặc nghi ngờ tài khoản bị chiếm đoạt.

Recovery thường là đường đi ít được sử dụng nhưng có tác động lớn: nếu kẻ tấn công vượt qua recovery, các lớp bảo vệ của đăng nhập chính có thể trở nên vô nghĩa. Ngược lại, nếu recovery quá khó hoặc không thể tiếp cận, người dùng hợp pháp có thể bị khóa vĩnh viễn, tạo áp lực lên bộ phận hỗ trợ và khuyến khích các cách giải quyết thiếu an toàn.

Mục tiêu thiết kế cần đồng thời đạt bốn điều:

1. **Đúng người:** chỉ người có đủ bằng chứng phù hợp mới được thay đổi yếu tố xác thực hoặc lấy lại quyền kiểm soát.
2. **Đúng quyền:** bằng chứng recovery chỉ cho phép thao tác recovery đã xác định, không tự động cấp toàn bộ quyền của một phiên đăng nhập.
3. **Đúng thời điểm:** bằng chứng có thời hạn, dùng một lần; thay đổi nhạy cảm có thể cần kiểm tra bổ sung hoặc thời gian chờ.
4. **Đúng trải nghiệm:** người dùng hiểu tình trạng hiện tại, có hướng tiếp tục an toàn và có lựa chọn hợp lý khi mất một kênh.

### Các trường hợp cần phân biệt

| Trường hợp | Vấn đề thật sự | Hướng xử lý |
|---|---|---|
| Quên mật khẩu, vẫn giữ MFA | Mất một bí mật đăng nhập | Đặt lại mật khẩu với bằng chứng đủ mạnh; giữ nguyên hoặc kiểm tra lại MFA theo chính sách |
| Mất điện thoại, vẫn còn passkey trên máy khác | Mất một phương thức xác thực | Dùng phương thức còn hoạt động để đăng nhập và thay thiết bị |
| Mất MFA, vẫn nhớ mật khẩu | Không vượt qua được bước xác thực thứ hai | Sử dụng mã dự phòng hoặc quy trình thay MFA có bảo đảm tương ứng |
| Mất cả mật khẩu lẫn MFA | Không còn con đường đăng nhập thông thường | Dùng cơ chế recovery dự phòng đã chuẩn bị hoặc xác minh tăng cường |
| Email khôi phục không còn sử dụng | Kênh nhận thông báo/chứng minh bị mất | Chuyển sang phương thức độc lập; không mặc định tin số điện thoại hoặc nhân viên hỗ trợ |
| Tài khoản có dấu hiệu bị chiếm đoạt | Bằng chứng hiện tại có thể nằm trong tay kẻ tấn công | Tạm hạn chế thao tác nhạy cảm, xác minh bổ sung, kiểm tra phiên và nhật ký |

**Điểm dễ nhầm:** đặt lại mật khẩu, thay MFA, đổi địa chỉ email và mở khóa tài khoản là những hành động khác nhau. Không được coi việc đi qua một đường link email là giấy phép thực hiện tất cả các hành động đó.

## 2. Bắt đầu từ mô hình đe dọa và ranh giới tin cậy

Một thiết kế recovery tốt phải trả lời: hệ thống đang tin điều gì, chứng cứ đến từ đâu, ai có thể kiểm soát kênh đó và sau xác minh người dùng được phép làm gì?

### Tài sản cần bảo vệ

- Quyền sở hữu tài khoản, dữ liệu cá nhân, thông tin thanh toán và bí mật trong tài khoản.
- Các yếu tố xác thực: mật khẩu, passkey, khóa bảo mật, TOTP, mã dự phòng, thiết bị đã đăng ký.
- Các kênh recovery: email, thiết bị đã xác thực, mã khôi phục ngoại tuyến, quy trình hỗ trợ.
- Các phiên và token còn hiệu lực; những phiên này có thể tiếp tục hoạt động sau khi đổi mật khẩu nếu không có chính sách thu hồi rõ ràng.
- Bằng chứng và lịch sử thay đổi bảo mật, phục vụ điều tra và kháng nghị.

### Các ranh giới tin cậy

| Ranh giới | Điều không được mặc nhiên tin | Kiểm soát cần có |
|---|---|---|
| Trình duyệt → API recovery | Email nhập vào, thiết bị đang dùng, địa chỉ IP, trường xác nhận | Kiểm tra ở máy chủ; giới hạn tốc độ; phản hồi trung tính |
| Email/SMS → người nhận | Người nhận hiện tại có phải chủ tài khoản? Thiết bị có bị chia sẻ, chuyển SIM hay xâm nhập? | Đánh giá mức bảo đảm; bằng chứng bổ sung khi thay yếu tố quan trọng |
| Link/mã → phiên recovery | Mã còn hiệu lực, đúng mục đích, chưa dùng và chưa bị lấy cắp? | Token khó đoán, hết hạn, dùng một lần, kiểm tra phía máy chủ |
| Phiên recovery → tài khoản | Bằng chứng khôi phục có đủ cấp toàn quyền không? | Phiên chỉ được làm thao tác đã cấp, yêu cầu kiểm tra bổ sung khi cần |
| Nhân viên hỗ trợ → hệ thống | Nhân viên có thể bị lừa hoặc lạm quyền? | Phân quyền, xác minh có cấu trúc, phê duyệt độc lập, lưu vết |
| Hệ thống → người dùng | Thông báo có thể bị bỏ lỡ hoặc bị kẻ tấn công đọc? | Nội dung tối thiểu, kênh báo riêng, cách phản đối thay đổi |

### Kẻ tấn công có thể làm gì?

1. **Dò tài khoản:** gửi yêu cầu thử nhiều địa chỉ email để tìm tài khoản tồn tại.
2. **Chiếm kênh:** kiểm soát hộp thư, chuyển SIM, lấy quyền truy cập điện thoại hoặc phiên đang mở.
3. **Lừa người dùng:** giả mạo thông báo khẩn cấp, yêu cầu đọc mã OTP hoặc truy cập link lạ.
4. **Lạm dụng hỗ trợ:** giả danh chủ tài khoản, viện lý do gấp để nhân viên bỏ bước xác minh.
5. **Phát lại hoặc chạy đua:** dùng lại mã đã tiêu thụ, gửi hai yêu cầu song song, thử mã tự động.
6. **Gây từ chối dịch vụ:** kích hoạt recovery hàng loạt làm người dùng thật bị khóa, bị spam hoặc hết lượt xác minh.

Đặc biệt, **kênh khôi phục không nhất thiết độc lập với kênh đăng nhập**. Nếu người dùng nhận email trên chiếc điện thoại đang bị chiếm, gửi thêm mã về cùng điện thoại không tạo ra hai yếu tố thực sự độc lập. Mức bảo đảm phải được đánh giá theo khả năng kẻ tấn công đồng thời kiểm soát các chứng cứ.

## 3. Những bất biến an toàn phải giữ

Trước khi vẽ giao diện, hãy thống nhất các điều kiện không được vi phạm:

1. **Không cấp quyền rộng do một tín hiệu yếu.** Recovery qua một email có thể đủ cho một tài khoản rủi ro thấp theo chính sách, nhưng không tự động đủ để thay MFA, chuyển tài sản hay lấy quyền quản trị.
2. **Không suy ra danh tính chỉ từ thông tin dễ biết.** Họ tên, ngày sinh, số điện thoại công khai, câu hỏi bí mật và ảnh giấy tờ gửi qua email đều có hạn chế đáng kể; không được coi riêng chúng là bằng chứng chắc chắn.
3. **Không phụ thuộc một đường dự phòng duy nhất.** Người dùng cần được chuẩn bị mã dự phòng, passkey thứ hai, khóa bảo mật dự phòng hoặc lựa chọn phù hợp với loại tài khoản.
4. **Không biến token recovery thành token truy cập tổng quát.** Sau xác minh, cấp quyền hạn hẹp cho hành động cần thiết và đóng luồng khi hoàn tất.
5. **Không tái sử dụng bằng chứng.** Token phải hết hạn, bị tiêu thụ nguyên tử, gắn với mục đích và ngữ cảnh.
6. **Không tiết lộ tài khoản qua thông báo lỗi.** Phản hồi khởi tạo thống nhất, kể cả khi địa chỉ không tồn tại; kiểm soát sự khác biệt rõ rệt về thời gian và phản hồi phụ.
7. **Không vô hiệu bảo vệ chỉ để giảm yêu cầu hỗ trợ.** Nếu không đủ bằng chứng, xử lý theo nhánh hạn chế an toàn và cung cấp kênh kháng nghị.
8. **Không bỏ qua người dùng khi thay đổi quan trọng.** Gửi thông báo thích hợp, hỗ trợ kiểm tra hoạt động và phản đối yêu cầu đáng ngờ.
9. **Không lưu bí mật vào telemetry.** Không log OTP, link đầy đủ, mã recovery, mật khẩu, cookie hay token thô.
10. **Không để thao tác song song phá vỡ bảo đảm.** Xử lý nhất quán khi có hai phiên recovery, hai thao tác đổi MFA hoặc yêu cầu thay email cùng lúc.

Những bất biến này thể hiện trực tiếp các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **phân chia trách nhiệm** và **fail securely**.

## 4. Chuẩn bị recovery ngay từ khi đăng ký tài khoản

Thiết kế recovery không nên bắt đầu sau khi người dùng đã mất tất cả phương thức xác thực. Giai đoạn đăng ký và những lần đăng nhập bình thường là thời điểm thích hợp để xây dựng đường dự phòng.

### Cơ chế nên cân nhắc

| Phương thức | Ưu điểm | Giới hạn và lưu ý |
|---|---|---|
| Passkey/khóa bảo mật dự phòng | Duy trì bằng chứng mật mã mạnh, không phụ thuộc mật khẩu | Cần cho phép đăng ký nhiều thiết bị/khóa, có hướng dẫn lưu giữ |
| Mã khôi phục dùng một lần | Hoạt động khi mất điện thoại, có thể cất ngoại tuyến | Phải phát một lần, lưu phía máy chủ dưới dạng dẫn xuất an toàn, thu hồi sau dùng |
| Phiên đang tin cậy còn hoạt động | Giúp người dùng thêm lại yếu tố mới sau khi xác thực tăng cường | Phiên có thể bị chiếm, quá cũ hoặc nằm trên thiết bị dùng chung |
| Kênh email đã xác minh | Phổ biến, dễ dùng và dễ gửi cảnh báo | Hộp thư có thể bị chiếm; không mặc định là yếu tố mạnh độc lập |
| Quy trình hỗ trợ có kiểm soát | Xử lý trường hợp mất hoàn toàn đường tự phục vụ | Tốn nguồn lực, dễ bị social engineering, cần giám sát và kiểm tra hai người cho ca rủi ro cao |

Ví dụ tại phần thiết lập bảo mật:

> **Lưu cách khôi phục trước khi cần.** Hãy thêm một passkey trên thiết bị thứ hai hoặc lưu mã khôi phục ở nơi an toàn. Mỗi mã chỉ dùng được một lần. Dịch vụ sẽ không hỏi bạn cung cấp mã này qua cuộc gọi, email hoặc tin nhắn.

Giao diện nên cho biết phương thức nào đã thiết lập, phương thức nào sắp không còn truy cập được và cách kiểm tra dự phòng. Khi thêm, xóa hoặc tạo lại mã khôi phục, cần yêu cầu xác thực phù hợp và thông báo thay đổi.

**Trade-off:** ép mọi tài khoản phải đăng ký nhiều thiết bị có thể loại trừ người dùng chỉ có một thiết bị. Vì vậy, cung cấp vài lựa chọn bảo đảm tương đương theo mức rủi ro thay vì một cách duy nhất cho tất cả.

## 5. Thiết kế mức bảo đảm theo hành động và rủi ro

Không có một "mã xác minh" dùng được cho mọi loại tài khoản. Trước tiên phải xác định hành động người dùng đề nghị, sau đó chọn tổ hợp bằng chứng và kiểm soát phù hợp.

| Hành động/hoàn cảnh | Rủi ro chính | Kiểm soát minh họa |
|---|---|---|
| Đặt lại mật khẩu tài khoản cá nhân thông thường | Người ngoài kiểm soát kênh khôi phục | Link giới hạn thời gian, dùng một lần, thông báo; đánh giá bổ sung khi phát hiện bất thường |
| Thay hoặc xóa MFA hiện tại | Hạ mức bảo vệ để kẻ tấn công đăng nhập | Mã recovery đã cấp trước hoặc yếu tố độc lập; cân nhắc thời gian chờ và thông báo trước/sau |
| Thay email khôi phục | Chuyển quyền kiểm soát tương lai | Xác minh kênh mới, thông báo kênh cũ, xác thực tăng cường theo rủi ro |
| Recovery cho tài khoản quản trị | Có thể ảnh hưởng nhiều người và hệ thống | Bằng chứng mạnh hơn, quy trình phê duyệt độc lập, hạn chế thao tác, nhật ký kiểm toán |
| Recovery khi phát hiện nhiều dấu hiệu chiếm đoạt | Kẻ tấn công có thể sở hữu một phần bằng chứng | Tạm giữ tác vụ nhạy cảm, rà soát bằng chứng, thu hồi phiên theo chính sách, hướng dẫn xử lý sự cố |

Các biện pháp như thời hạn link ngắn, thời gian chờ, hạn mức yêu cầu và các bước xác minh **phải được chọn dựa trên threat model và đặc điểm dịch vụ**, không sao chép một con số tùy tiện. Thời gian chờ có thể giúp phát hiện chiếm đoạt, nhưng phải có quy trình xử lý khẩn cấp cho người dùng thực sự đang gặp nguy hiểm hoặc bị khóa bất hợp lý.

## 6. Luồng recovery chuẩn và máy trạng thái

Một luồng có thể chia thành tám bước:

1. **Chọn vấn đề:** giao diện hỏi "Bạn không thể sử dụng cách đăng nhập nào?" thay vì yêu cầu người dùng hiểu khái niệm kỹ thuật như TOTP, WebAuthn.
2. **Khởi tạo:** nhận định danh, sinh yêu cầu recovery nội bộ và trả thông báo trung tính; không phơi bày sự tồn tại của tài khoản.
3. **Đề xuất phương thức:** chỉ hiển thị thông tin đã làm mờ hoặc các lựa chọn thích hợp; tránh lộ email/số điện thoại đầy đủ trước khi có bằng chứng phù hợp.
4. **Thu thập bằng chứng:** kiểm tra token, mã dự phòng, khóa bảo mật hoặc bằng chứng khác theo chính sách; hạn chế thử sai.
5. **Đánh giá rủi ro:** xem hành động được yêu cầu, trạng thái tài khoản, dấu hiệu lạm dụng, mức độc lập của các phương thức và lịch sử thay đổi gần đây.
6. **Cấp phiên recovery hạn chế:** chỉ cho phép đổi đúng yếu tố xác thực cần thay hoặc thực hiện bước tiếp theo đã cho phép.
7. **Hoàn tất giao dịch:** ghi nhận thay đổi nguyên tử, vô hiệu hóa bằng chứng đã dùng; quản lý phiên hiện có theo loại sự kiện và chính sách.
8. **Thông báo và kết thúc:** xác nhận kết quả, hướng dẫn kiểm tra thiết bị/phiên, đăng ký lại đường dự phòng và cách báo cáo khi không phải mình thực hiện.

```mermaid
flowchart TD
    A["Yêu cầu khôi phục"] --> B["Phản hồi trung tính<br/>Tạo yêu cầu hạn chế"]
    B --> C{"Có bằng chứng<br/>phù hợp?"}
    C -->|Có| D["Kiểm tra bằng chứng và rủi ro"]
    C -->|Chưa| E["Hướng dẫn phương án khác<br/>hoặc hỗ trợ có kiểm soát"]
    D --> F{"Đủ mức bảo đảm?"}
    F -->|Không| E
    F -->|Có| G["Cấp quyền recovery giới hạn"]
    G --> H["Thay yếu tố được phép"]
    H --> I["Tiêu thụ bằng chứng<br/>Cập nhật phiên"]
    I --> J["Thông báo và kết thúc"]
    B --> K["Hết hạn / hủy"]
    E --> K
    G --> K
```

Mỗi trạng thái phải có quy tắc rõ: ai được chuyển trạng thái, có thể thực hiện hành động gì, giới hạn thời gian bao lâu và điều gì xảy ra khi máy chủ hoặc mạng lỗi. Chẳng hạn, việc xác minh thành công **không** có nghĩa phiên recovery được quyền đọc dữ liệu riêng tư hay thay ngay phương thức thanh toán.

### Ngữ nghĩa của các trạng thái

| Trạng thái | Ý nghĩa | Hành động cho phép |
|---|---|---|
| `requested` | Đã nhận yêu cầu | Chỉ trả lời trung tính và phát thử thách nếu thích hợp |
| `challenge_issued` | Đang chờ chứng cứ | Xác minh, gửi lại trong giới hạn, hủy |
| `proof_verified` | Một chứng cứ đã đúng | Đánh giá mức bảo đảm và rủi ro; chưa cấp toàn quyền |
| `restricted` | Đủ chứng cứ cho hành động cụ thể | Chỉ thực hiện hành động recovery đã được cấp |
| `pending_review` | Cần hỗ trợ/phê duyệt | Xem tiến độ an toàn, bổ sung bằng chứng theo quy trình |
| `completed` | Thay đổi đã commit | Chỉ xem xác nhận; không dùng lại bằng chứng |
| `expired` / `cancelled` / `rejected` | Không thể tiếp tục | Tạo luồng mới khi hợp lệ hoặc kháng nghị |

Nếu có hai yêu cầu song song, chính sách cần quy định rõ yêu cầu mới có vô hiệu yêu cầu cũ hay không, tránh vô tình cho phép mã từ một luồng tác động sang luồng khác.

## 7. Thiết kế giao diện và ngôn ngữ cho người đang gặp sự cố

Recovery thường xảy ra khi người dùng mệt mỏi, hoảng loạn hoặc chỉ có một thiết bị. Giao diện phải làm giảm suy đoán và sai sót mà không tiết lộ dữ liệu bảo mật.

### Nguyên tắc trình bày

- **Dùng ngôn ngữ theo vấn đề:** "Tôi mất điện thoại" dễ hiểu hơn "Tôi cần reset authenticator".
- **Nêu rõ bước hiện tại:** người dùng biết cần kiểm tra thiết bị nào, còn lựa chọn nào và làm gì khi không nhận được mã.
- **Giải thích giới hạn vừa đủ:** nói "Đường link chỉ dùng một lần" và "Chúng tôi không bao giờ hỏi mã qua điện thoại", không tiết lộ quy tắc phát hiện gian lận chi tiết.
- **Không ép kênh không sở hữu:** đừng chỉ cung cấp SMS hoặc số điện thoại trả phí; xem xét người dùng ở nước ngoài, mất SIM hoặc không có sóng.
- **Hỗ trợ truy cập:** nhãn trường rõ, tương thích trình đọc màn hình, hỗ trợ bàn phím, dán mã từ trình quản lý mật khẩu, không phụ thuộc màu sắc hay thao tác kéo thả.
- **Thời hạn có thể sử dụng:** thời hạn bảo mật phải đi cùng khả năng xin mã mới, thông báo lỗi dễ hiểu, hỗ trợ người dùng có tốc độ thao tác khác nhau.
- **Giữ riêng tư trên thiết bị dùng chung:** không hiển thị toàn bộ email/số điện thoại hoặc dữ liệu tài khoản trong thông báo công khai.
- **Có lối thoát:** cho phép hủy, quay về đăng nhập, hoặc chọn phương thức khác khi bị kẹt.

### Ví dụ nội dung giao diện

| Tình huống | Nội dung đề xuất | Lý do |
|---|---|---|
| Vừa nhập email để recovery | "Nếu thông tin khớp với một tài khoản, chúng tôi sẽ gửi hướng dẫn đến kênh đã đăng ký." | Hạn chế dò tài khoản |
| Link đã hết hạn | "Đường link này đã hết hạn hoặc không còn hiệu lực. Bạn có thể yêu cầu đường link mới." | Không làm người dùng bế tắc |
| Mất điện thoại | "Nếu bạn còn mã khôi phục hoặc passkey trên thiết bị khác, hãy chọn một trong các cách đó." | Đề xuất phương án độc lập |
| Quá nhiều lần thử | "Vui lòng thử lại sau hoặc sử dụng phương thức khác." | Cung cấp hướng đi nhưng không tiết lộ tín hiệu dò tìm |
| Đang chờ xem xét | "Yêu cầu của bạn đang được kiểm tra. Bạn có thể xem trạng thái bằng mã hồ sơ được cung cấp." | Giảm gọi hỗ trợ lặp và tránh hứa hẹn thời gian không chắc chắn |
| Đổi MFA thành công | "Phương thức xác thực đã được thay đổi. Nếu bạn không thực hiện, hãy dùng hướng dẫn bảo vệ tài khoản trong thông báo." | Tạo cơ hội phát hiện chiếm đoạt |

Không đưa OTP, link reset, mã dự phòng hoặc thông tin bí mật vào URL của trang analytics, công cụ hỗ trợ khách hàng, ảnh chụp lỗi hay log. Tránh đưa mã recovery vào các thông báo đẩy có thể hiện trên màn hình khóa.

### Cân bằng bảo mật và thời gian

Phản hồi trung tính là cần thiết ở bước khởi tạo, nhưng **sau khi người dùng đã chứng minh quyền phù hợp**, thông báo có thể cụ thể hơn để hỗ trợ xử lý lỗi. Không nên dùng cùng một câu mơ hồ cho mọi bước: điều đó làm tăng thao tác sai, gửi lại liên tục và yêu cầu hỗ trợ.

## 8. Xử lý các kịch bản thực tế

### Kịch bản A: Quên mật khẩu nhưng còn MFA

**Đề bài:** người dùng có quyền truy cập email đăng ký và thiết bị MFA, nhưng không nhớ mật khẩu.

1. Người dùng chọn "Quên mật khẩu", hệ thống trả lời trung tính.
2. Hệ thống phát thử thách có thời hạn qua kênh đã đăng ký, có chống spam và thử sai.
3. Sau khi xác thực bằng chứng theo chính sách rủi ro, hệ thống cấp quyền **chỉ đặt lại mật khẩu**.
4. Người dùng đặt mật khẩu mới theo quy tắc hiện hành; hệ thống cập nhật bí mật ở máy chủ và không ghi lại mật khẩu thô.
5. Gửi thông báo đổi mật khẩu; áp dụng chính sách thu hồi/duy trì phiên đang hoạt động, đặc biệt nếu có dấu hiệu chiếm đoạt.
6. Hướng dẫn đăng nhập và kiểm tra các cách khôi phục còn hiệu lực.

**Lỗi thiết kế cần tránh:** link đặt lại mật khẩu khiến người dùng được đăng nhập ngay với quyền đầy đủ hoặc tự động xóa MFA khi không có đủ bằng chứng.

### Kịch bản B: Mất điện thoại chứa ứng dụng MFA

**Đề bài:** người dùng vẫn nhớ mật khẩu nhưng không thể lấy mã từ điện thoại cũ.

1. Hiển thị lựa chọn mã khôi phục, passkey/khóa đã đăng ký trên thiết bị khác hoặc đường hỗ trợ phù hợp.
2. Mỗi mã khôi phục phải chỉ dùng một lần. Sau khi dùng, đánh dấu đã tiêu thụ và gợi ý tạo lại bộ mã.
3. Để đăng ký MFA mới, thực hiện xác minh theo mức bảo đảm đã định cho thao tác **thay MFA**.
4. Thông báo về việc gỡ hoặc thay phương thức MFA. Nếu cần, đặt thời gian chờ trước khi nâng quyền nhạy cảm.
5. Cung cấp bước kiểm tra MFA mới hoạt động trước khi hoàn tất và hướng dẫn lưu phương thức dự phòng.

**Lỗi thiết kế cần tránh:** nút "Tôi không còn điện thoại" cho phép bỏ MFA chỉ bằng mật khẩu — đúng yếu tố mà kẻ tấn công đã có thể đánh cắp.

### Kịch bản C: Mất cả mật khẩu, MFA và email

**Đề bài:** không còn kênh tự phục vụ đã đăng ký.

Hệ thống phải thừa nhận có thể **không có đủ bằng chứng để khôi phục ngay**. Quy trình hỗ trợ có thể xem xét loại tài khoản, bằng chứng trước đó, hoạt động đã biết và dữ liệu phù hợp với quyền riêng tư; những dữ liệu này phải được đánh giá về khả năng làm giả và không tự biến thành "câu hỏi bí mật".

Với tài khoản rủi ro cao, áp dụng xác minh nâng cao, phân chia trách nhiệm, khả năng phản đối thay đổi và hạn chế quyền sau recovery. Nếu vẫn không đủ chứng cứ, từ chối an toàn kèm đường kháng nghị rõ ràng. Không hứa chắc chắn mọi tài khoản đều có thể lấy lại.

### Kịch bản D: Người dùng nghi ngờ bị chiếm đoạt

Quy trình phải tách nhu cầu **bảo vệ khẩn cấp** khỏi nhu cầu **khôi phục hoàn chỉnh**:

- Cung cấp cách báo cáo nghi ngờ chiếm đoạt từ vị trí dễ tìm.
- Đánh giá việc tạm hạn chế thao tác nhạy cảm và thu hồi phiên đáng ngờ tùy mức tin cậy của báo cáo.
- Khi người dùng khôi phục đủ quyền, yêu cầu rà soát mật khẩu, MFA, thiết bị đã đăng nhập, email, quyền ứng dụng kết nối và các thay đổi gần đây.
- Không dùng kênh đang nghi bị chiếm để gửi toàn bộ hướng dẫn chứa dữ liệu nhạy cảm.
- Cho phép người dùng phản đối một yêu cầu recovery mà họ không khởi tạo; xác minh người phản đối theo quy trình an toàn.

### Kịch bản E: Tài khoản quản trị tổ chức

Quyền quản trị có thể tác động đến nhiều người, do đó không thể chỉ sao chép luồng tài khoản cá nhân. Cần định nghĩa người phê duyệt độc lập, yêu cầu bằng chứng mạnh, phạm vi quyền phục hồi theo từng giai đoạn và lịch sử kiểm toán chống sửa đổi. Nếu một quản trị viên duy nhất bị mất mọi yếu tố, tổ chức cần quy trình dự phòng đã thử nghiệm trước đó.

## 9. Thiết kế API, dữ liệu và quyền tối thiểu

Kiến trúc tham khảo gồm **Recovery API**, kho trạng thái yêu cầu, hệ thống xác thực/bằng chứng, bộ đánh giá rủi ro, dịch vụ thông báo và nhật ký bảo mật. Mọi quyết định xác minh phải được thực thi phía máy chủ; giao diện không được tự quyết định rằng "đã đủ bằng chứng".

### API theo mục đích

| Endpoint minh họa | Mục đích | Bảo đảm |
|---|---|---|
| `POST /recovery/requests` | Khởi tạo yêu cầu | Chống dò tài khoản, giới hạn yêu cầu, không cấp đăng nhập |
| `POST /recovery/requests/{id}/proofs` | Nộp bằng chứng | Kiểm tra trạng thái, mục đích, hạn sử dụng, số lần thử |
| `POST /recovery/requests/{id}/exchange` | Đổi bằng chứng thành quyền giới hạn | Kiểm tra mức bảo đảm/rủi ro, tạo phiên ngắn hạn theo mục đích |
| `POST /recovery/requests/{id}/complete` | Thực hiện thay đổi được cấp phép | Ràng buộc hành động, chống CSRF, giao dịch nguyên tử |
| `POST /recovery/requests/{id}/cancel` | Hủy yêu cầu | Thu hồi quyền tạm, ghi sự kiện |
| `GET /recovery/requests/{id}/status` | Xem tiến độ đã được phép | Không tiết lộ danh tính/trạng thái nhạy cảm cho người chưa xác minh |

Đây là sơ đồ API minh họa để phân tách quyền; tên, định dạng và mức bảo đảm cụ thể phải dựa trên thiết kế hệ thống thực tế.

### Mô hình dữ liệu rút gọn

```text
RecoveryRequest
  id                : random opaque identifier
  account_id        : internal identifier (never exposed in public response)
  requested_action  : RESET_PASSWORD | REPLACE_MFA | CHANGE_RECOVERY_EMAIL
  state             : requested | challenge_issued | proof_verified
                      | restricted | pending_review | completed
                      | cancelled | rejected | expired
  assurance_level   : result of policy evaluation
  created_at, expires_at
  verified_at, completed_at
  risk_decision_id  : link to restricted audit evidence

RecoveryProof
  request_id
  purpose           : action-specific
  token_digest      : keyed digest or safe one-way representation
  expires_at, consumed_at
  attempts_count

RecoveryGrant
  request_id
  allowed_action    : narrowly scoped operation
  expires_at, consumed_at
  device_binding    : optional, only if supported by threat model
```

Nếu dùng token ngẫu nhiên cho link recovery, token cần có độ ngẫu nhiên cao, truyền qua kênh bảo vệ, **chỉ lưu dạng dẫn xuất an toàn phía máy chủ**, gắn với yêu cầu và mục đích cụ thể. Mã số ngắn/OTP có entropy thấp phải có kiểm soát thử sai, hạn mức và cách lưu phù hợp; không được giả định chỉ hash OTP là đủ chống dò ngoại tuyến.

**Ràng buộc quan trọng:** token trong URL có thể lộ qua lịch sử, referrer, ảnh chụp, log reverse proxy hoặc script bên thứ ba. Trang nhận link nên đổi token sang trạng thái phía máy chủ càng sớm càng tốt, tránh gửi token cho công cụ phân tích, đặt chính sách referrer phù hợp và hạn chế nội dung bên thứ ba trên trang recovery.

### Tiêu thụ token nguyên tử

Hai yêu cầu cùng lúc không được dùng một token hai lần. Ví dụ SQL minh họa, thực hiện trong giao dịch và sử dụng thời gian từ cơ sở dữ liệu:

```sql
UPDATE recovery_proofs
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND request_id = :request_id
  AND purpose = :expected_purpose
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING request_id;
```

Nếu không có dòng nào được cập nhật, bằng chứng không còn hợp lệ. Sau bước này vẫn phải kiểm tra đủ **tập bằng chứng** và **quyền hành động** trước khi thay mật khẩu/MFA. Trong thiết kế thực tế, toàn bộ cập nhật trạng thái và cấp quyền tạm nên nằm trong giao dịch hoặc cơ chế bảo đảm tương đương để tránh cập nhật dở dang.

### Ví dụ kiểm tra quyền thực hiện

```typescript
// Pseudocode: các hàm phụ thuộc vào hệ thống xác thực hiện có.
async function completeRecovery(requestId: string, newFactor: NewFactor) {
  return database.transaction(async (tx) => {
    const request = await tx.lockRecoveryRequest(requestId);
    if (!request || request.state !== "restricted") {
      throw new RecoveryUnavailable();
    }
    if (request.expiresAt <= tx.now()) {
      throw new RecoveryUnavailable();
    }

    const grant = await tx.getUnusedRecoveryGrant(requestId);
    if (!grant || grant.allowedAction !== "REPLACE_MFA") {
      throw new RecoveryUnavailable();
    }

    await tx.replaceMfaFactor(request.accountId, newFactor);
    await tx.consumeRecoveryGrant(grant.id);
    await tx.markRecoveryCompleted(requestId);
    await tx.enqueueSecurityNotification(request.accountId, "MFA_REPLACED");
    // Thu hồi/hạn chế phiên theo chính sách bảo mật và dấu hiệu rủi ro.
  });
}
```

Đoạn mã trên minh họa **kiểm tra trạng thái, mục đích và tiêu thụ quyền trong một giao dịch**. Trong sản phẩm thật còn phải xác minh phiên gọi API, chống CSRF, kiểm tra bằng chứng thiết lập yếu tố mới, điều phối gửi thông báo bền vững và xử lý lỗi transaction. Không dùng pseudocode như mã triển khai trực tiếp.

### Phòng vệ theo lớp

- **Ở lớp web:** HTTPS, cookie phiên tạm an toàn (ví dụ HttpOnly, Secure, SameSite theo kiến trúc), CSRF protection khi dùng cookie, không chấp nhận quyết định xác thực từ client.
- **Ở lớp API:** kiểm tra chính xác quyền trên mỗi endpoint, validate trạng thái và mục đích; phản hồi nhất quán ở điểm công khai.
- **Ở lớp chống lạm dụng:** giới hạn theo tài khoản, IP, thiết bị, vùng và quy mô toàn hệ thống; có phương án tránh khóa nhầm hàng loạt người dùng sau NAT.
- **Ở lớp dữ liệu:** token không lưu thô, cập nhật nguyên tử, phân tách quyền truy cập dữ liệu recovery với dữ liệu tài khoản khác.
- **Ở lớp vận hành:** nhật ký bất biến hoặc chống sửa đổi phù hợp, giám sát bất thường, kiểm soát tài khoản nhân viên, có cơ chế xử lý sự cố.
- **Ở lớp thông báo:** xác nhận thay đổi nhạy cảm qua kênh phù hợp, hạn chế nội dung nhạy cảm, tránh yêu cầu người dùng đọc mã cho nhân viên.

## 10. Trường hợp cần hỗ trợ thủ công

Phục hồi qua nhân viên hỗ trợ là điểm thường bị social engineering nhắm tới. Quy trình phải rõ ngay cả khi người gọi tỏ ra hoảng sợ, có địa vị cao hoặc nói đang có sự cố khẩn cấp.

1. **Tiếp nhận có cấu trúc:** tạo mã vụ việc, ghi loại vấn đề và mức độ khẩn cấp; không yêu cầu mật khẩu, mã OTP hay mã recovery của người dùng.
2. **Đánh giá bằng chứng:** đối chiếu nguồn được phép, tính mới và khả năng bị làm giả; kiểm tra tài khoản có các thay đổi bất thường gần đây.
3. **Kiểm tra xung đột lợi ích:** với tài khoản đặc quyền hoặc trường hợp rủi ro cao, tách người xác minh và người phê duyệt theo chính sách.
4. **Giới hạn kết quả:** hỗ trợ chỉ có thể cấp phép thay yếu tố đã duyệt; không cấp quyền đọc dữ liệu riêng hay chuyển tài sản.
5. **Ghi nhận và thông báo:** lưu người thao tác, cơ sở quyết định, thay đổi đã thực hiện và cách người dùng có thể khiếu nại.

Không nên có "tài khoản quản trị tối cao" hoặc API bí mật giúp nhân viên bỏ qua hoàn toàn kiểm tra recovery. Một cơ chế khẩn cấp, nếu cần cho vận hành, phải được định nghĩa trước về người có quyền kích hoạt, giám sát, thời hạn và cách kiểm toán.

## 11. Thông báo, phiên đăng nhập và hậu recovery

Recovery không kết thúc ở thông báo "Thành công". Hãy quyết định riêng cho từng hành động:

| Thay đổi | Điều phải xem xét sau giao dịch |
|---|---|
| Đổi mật khẩu | Thu hồi hoặc tiếp tục phiên hiện có theo chính sách; kiểm tra phiên nghi ngờ và ứng dụng kết nối |
| Thay MFA | Vô hiệu phương thức cũ đúng phạm vi; xác nhận yếu tố mới hoạt động, khuyến khích mã dự phòng mới |
| Đổi email recovery | Xác minh địa chỉ mới, thông báo kênh cũ khi phù hợp; ngăn thao tác nhạy cảm trong khoảng chờ nếu cần |
| Recovery sau nghi ngờ chiếm đoạt | Rà soát phiên, thay đổi cài đặt bảo mật, thiết bị, quyền truy cập của ứng dụng thứ ba |
| Recovery tài khoản quản trị | Đánh giá lại quyền, tăng cường theo dõi và kiểm tra thay đổi có tác động tổ chức |

Một thiết kế tốt gửi thông báo đủ để chủ tài khoản nhận ra hoạt động bất thường nhưng không rò rỉ thông tin mới. Thông báo phải có hướng báo cáo đáng ngờ bằng đường dẫn đã kiểm soát, thay vì yêu cầu người dùng trả lời kèm mã hoặc bấm vào trang không rõ nguồn.

## 12. Đo chất lượng: an toàn và khả năng sử dụng

Chỉ đo tỷ lệ recovery thành công sẽ khuyến khích hạ tiêu chuẩn xác minh. Chỉ đo tỷ lệ từ chối sẽ bỏ qua nỗi đau của người dùng hợp pháp. Cần xem đồng thời hai mặt.

| Nhóm đo lường | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Khả năng hoàn thành | Tỷ lệ hoàn tất hợp lệ theo từng phương thức, thời gian đến bước thành công | Tìm nút thắt UX, phân biệt tài khoản rủi ro thấp/cao |
| Rơi rụng | Tỷ lệ bỏ dở theo trạng thái, số lần xin gửi lại mã | Phát hiện bước khó hiểu, mail chậm hoặc lựa chọn dự phòng thiếu |
| Hỗ trợ | Số ca thủ công, nguyên nhân, tỷ lệ kháng nghị thành công | Phát hiện quy tắc loại trừ người dùng thật |
| Chống gian lận | Tỷ lệ thử mã bất thường, hành vi dò tài khoản, recovery liên quan chiếm đoạt đã xác minh | Kiểm tra hiệu quả phòng vệ mà không công khai quy tắc dò |
| An toàn sau recovery | Tỷ lệ tài khoản có sự kiện đáng ngờ sau thay yếu tố; tỷ lệ đăng ký phương thức dự phòng | Đánh giá tác dụng lâu dài |
| Công bằng tiếp cận | Chênh lệch hoàn thành theo thiết bị, phương thức trợ năng, khu vực khi hợp pháp và thích hợp để đo | Phát hiện nhóm bị loại trừ do quy trình |

Phân tích chỉ số dưới dạng tổng hợp/pseudonymized theo nhu cầu, giới hạn quyền truy cập và thời gian lưu giữ. Không dùng số tài khoản thật, token hay thông tin riêng tư làm nhãn metric. Mọi tín hiệu "gian lận" cần có quy trình kiểm chứng; một lần bị chặn không tự động chứng minh người đó là kẻ tấn công.

## 13. Kiểm thử theo hành vi và tình huống xấu

### Kiểm thử tính đúng đắn

- Một token hợp lệ được dùng đúng một lần; hai request song song chỉ một request có thể tiêu thụ.
- Token hết hạn, sai mục đích hoặc khác `request_id` đều bị từ chối.
- Quyền `RESET_PASSWORD` không thể gọi API `REPLACE_MFA`; phiên recovery không đọc được dữ liệu tài khoản.
- Thay MFA không thể bỏ qua bước xác thực yếu tố mới; giao dịch lỗi giữa chừng không tạo trạng thái xác thực nửa cũ nửa mới.
- Khởi tạo với email tồn tại và không tồn tại có phản hồi công khai tương đương; không để endpoint phụ làm rò rỉ gián tiếp.
- Người dùng bị giới hạn thử sai vẫn có đường tự phục vụ hợp lệ hoặc kênh hỗ trợ; hệ thống không tạo vòng khóa vĩnh viễn.

### Kiểm thử bảo mật

- Dùng lại link, gửi lại link cũ sau khi yêu cầu mới, đổi email hoặc thay MFA giữa chừng.
- Giả mạo yêu cầu từ một trình duyệt khác; thử CSRF, session fixation và đổi mục đích của phiên.
- Dò OTP từ nhiều IP, gửi nhiều yêu cầu tới một email, khai thác tài khoản sau NAT.
- Mô phỏng mailbox bị chiếm, SIM swap, kẻ tấn công biết mật khẩu nhưng không có MFA và nhân viên hỗ trợ bị lừa.
- Kiểm tra log, công cụ analytics, hệ thống giám sát và trang lỗi có chứa token, số định danh hoặc dữ liệu bí mật hay không.
- Kiểm tra hành vi khi notification service hoặc cơ sở dữ liệu lỗi: không cấp quyền từ trạng thái chưa được commit.

### Kiểm thử với người dùng

Tổ chức bài thử với người ít kinh nghiệm kỹ thuật, người chỉ có một thiết bị và người dùng công nghệ hỗ trợ. Yêu cầu họ lần lượt giả định quên mật khẩu, mất điện thoại, không nhận được email và nghi ngờ hoạt động bất thường. Ghi nhận: họ có biết cần làm gì tiếp theo không, thông báo nào gây hiểu sai, bước nào khiến họ bỏ cuộc và họ có bị thúc đẩy chia sẻ mã cho người khác không.

Không sử dụng tài khoản thật hay bí mật thật trong buổi thử nghiệm. Dùng dữ liệu giả, hệ thống thử nghiệm và quy trình mô phỏng khi cần.

## 14. Tình huống luyện tập: ứng dụng học trực tuyến có lớp học trả phí

**Bối cảnh:** một ứng dụng học trực tuyến cho phép người học đăng nhập bằng mật khẩu và TOTP. Người học đã đăng ký email, nhưng một số người chỉ có một chiếc điện thoại. Tài khoản giảng viên có thể truy cập bài làm, dữ liệu lớp và cấu hình khóa học.

Một người học mất điện thoại; người đó vẫn biết mật khẩu, nhưng không có TOTP hoặc mã khôi phục. Cùng ngày, một giảng viên báo mất điện thoại và yêu cầu hỗ trợ bỏ MFA ngay để sửa điểm.

**Nhiệm vụ thiết kế:**

1. Phân loại tài sản và tác động khi người học hoặc giảng viên bị chiếm đoạt tài khoản.
2. Đề xuất hai phương án recovery độc lập có thể chuẩn bị trước khi mất thiết bị; chỉ ra giới hạn của mỗi phương án.
3. Vẽ hai luồng riêng cho người học và giảng viên, gồm bằng chứng, kiểm tra rủi ro, quyền tạm, hậu kiểm và đường kháng nghị.
4. Viết thông báo cho tình huống không nhận được mã mà không tiết lộ tài khoản tồn tại.
5. Nêu chính sách hỗ trợ khi người dùng mất mọi phương thức nhưng vẫn phải được đối xử công bằng.

**Một phương án tham khảo:** khuyến khích mã khôi phục dùng một lần và passkey/thiết bị dự phòng khi còn đăng nhập. Với người học mất hết bằng chứng, chuyển sang quy trình kiểm tra tăng cường đã định nghĩa và bảo vệ dữ liệu trong lúc chờ. Với giảng viên, yêu cầu phê duyệt độc lập hoặc xác minh mạnh hơn, giới hạn quyền ngay sau phục hồi và kiểm toán thao tác liên quan điểm số. Không cho nhân viên hỗ trợ xóa MFA chỉ dựa trên cuộc gọi khẩn cấp.

### Checklist rà soát thiết kế

- [ ] Đã phân biệt đặt lại mật khẩu, thay MFA, thay email và recovery khi bị chiếm đoạt.
- [ ] Có threat model và liệt kê rõ từng ranh giới tin cậy.
- [ ] Có ít nhất một lựa chọn dự phòng phù hợp với người dùng mục tiêu, chuẩn bị được từ trước.
- [ ] Bằng chứng recovery được ràng buộc mục đích, hết hạn và dùng một lần.
- [ ] Phiên recovery chỉ cấp đúng quyền cần thiết.
- [ ] Kiểm soát dò tài khoản, brute force, social engineering và race condition.
- [ ] Hướng dẫn rõ, có thể truy cập và xử lý được khi người dùng mất một kênh.
- [ ] Có thông báo, xử lý phiên sau recovery và cách phản đối thay đổi không hợp lệ.
- [ ] Các trường hợp hỗ trợ thủ công có phân quyền và kiểm toán.
- [ ] Đã kiểm thử đồng thời an toàn, tỷ lệ hoàn thành của người dùng thật và khả năng khắc phục sự cố.

## 15. Ghi nhớ

Recovery cần được thiết kế như một **giao thức chuyển quyền có kiểm soát**. Mỗi đường khôi phục là một đường vào mới của hệ thống xác thực, nên phải có mức bằng chứng, quyền tạm, giới hạn thời gian, cơ chế giám sát và xử lý lỗi riêng. Tính dễ dùng không đối lập với bảo mật: hướng dẫn rõ, chuẩn bị phương thức dự phòng và quy trình hỗ trợ minh bạch giúp người dùng hợp pháp hoàn thành công việc mà không tạo đường tắt cho kẻ tấn công.
