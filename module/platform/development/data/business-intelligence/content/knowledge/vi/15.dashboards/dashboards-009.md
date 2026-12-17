# Đánh giá trải nghiệm bằng tác vụ thực tế và phản hồi người dùng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao một dashboard BI cần được đánh giá qua **khả năng hoàn thành công việc và ra quyết định đúng**, không chỉ qua hình thức và tốc độ tải.
2. Thiết kế buổi kiểm thử sử dụng (usability testing) với người dùng phù hợp, **tác vụ có ngữ cảnh**, tiêu chí thành công và câu hỏi phản hồi không dẫn dắt.
3. Thu thập, phân biệt và tổng hợp **bằng chứng hành vi** (đúng/sai, thời gian, lỗi, cách thao tác) với **nhận xét chủ quan** (dễ hiểu, tin cậy, hữu ích).
4. Phân tích các vấn đề về KPI, bộ lọc, mở sâu, ghi chú nguồn, cập nhật dữ liệu, khả năng truy cập và quyền xem; xếp ưu tiên cải tiến theo tác động kinh doanh.
5. Tổ chức vòng **kiểm thử → sửa thiết kế hoặc logic → kiểm chứng lại** khi xây dựng dashboard bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Dashboard tốt phải giúp người xem hoàn thành công việc

Trong module **BUSINESS_INTELLIGENCE**, việc xây dựng báo cáo phục vụ quyết định kinh doanh bao gồm chuẩn hóa KPI, mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, đối soát số liệu và tổ chức cập nhật. Mỗi phần có thể đúng về kỹ thuật nhưng trải nghiệm tổng thể vẫn thất bại.

Ví dụ: thẻ tổng doanh thu hiển thị đúng **300 triệu VND**, nhưng người quản lý không tìm ra **cửa hàng nào đang thiếu kế hoạch 20 triệu**, không biết bộ lọc có áp dụng cho chỉ tiêu kế hoạch hay không, hoặc hiểu nhầm thời gian cập nhật là thời gian phát sinh giao dịch. Trong tình huống ấy, dashboard chưa hoàn thành mục đích, dù các biểu đồ đẹp và truy vấn chạy nhanh.

**Đánh giá bằng tác vụ thực tế** là quan sát người đại diện cho nhóm sử dụng **thực hiện một công việc cụ thể** trên dashboard, trong bối cảnh và quyền truy cập gần với thực tế. **Phản hồi người dùng** giúp hiểu cảm nhận, kỳ vọng và nguyên nhân đằng sau hành vi đã quan sát.

Hai nguồn bằng chứng bổ sung nhau:

| Loại bằng chứng | Thể hiện điều gì? | Ví dụ | Không được kết luận vội |
|---|---|---|---|
| **Hành vi quan sát** | Người dùng có tìm đúng số, chọn đúng bộ lọc, hoàn tất tác vụ và mắc lỗi gì? | Chọn B nhưng tính nhầm mức đạt kế hoạch vì kế hoạch không đổi theo bộ lọc | Một lần thành công không chứng minh mọi người dùng đều thành công |
| **Phản hồi sau tác vụ** | Người dùng cảm thấy phần nào khó hiểu, thiếu tin cậy hoặc có ích? | “Tôi tưởng số trên thẻ là của toàn công ty.” | Người nói “dễ dùng” không nhất thiết hoàn thành được tác vụ |
| **Kiểm chứng số liệu độc lập** | Số trên dashboard có đúng KPI và phạm vi không? | Đối soát tổng cửa hàng với tổng công ty và kế hoạch tương ứng | Một thẻ đúng ở trạng thái không lọc chưa bảo đảm đúng khi lọc |
| **Dữ liệu sử dụng thực tế** | Người dùng thường dùng trang nào, dừng tại đâu, có quay lại không? | Nhiều lần mở phần chi tiết nhưng hiếm dùng xuất dữ liệu | Lượt xem cao không tự chứng minh quyết định tốt hơn |

Mục đích của kiểm thử không phải “chứng minh người dùng sai” hay “bảo vệ thiết kế hiện tại”, mà là **phát hiện rào cản trước khi chúng ảnh hưởng đến quyết định**.

## 2. Xác định điều cần đánh giá và người tham gia

### 2.1. Bắt đầu từ quyết định nghiệp vụ

Thay vì bắt đầu bằng câu hỏi “Bạn có thích màu này không?”, hãy xác định:

1. **Người dùng là ai?** Trưởng vùng, quản lý cửa hàng, nhân viên phân tích, kế toán, người vận hành.
2. **Họ muốn quyết định gì?** Ưu tiên cửa hàng thiếu kế hoạch, kiểm tra hiệu quả chiến dịch, xác định rủi ro tồn kho hay xác minh một KPI.
3. **Dữ liệu nào họ được phép dùng?** Quyền xem toàn công ty hoặc chỉ vùng/cửa hàng; có thể mở sâu đến giao dịch hay chỉ số tổng hợp?
4. **Thế nào là hoàn thành công việc?** Nêu đúng cửa hàng, mức chênh lệch, kỳ và nguồn; thực hiện thao tác lọc và trở về trạng thái ban đầu.
5. **Nếu nhầm sẽ gây hậu quả gì?** Chọn sai đơn vị cần hỗ trợ, phân bổ nguồn lực sai, chia sẻ số liệu chưa chốt hoặc lộ dữ liệu ngoài quyền.

Kết quả cần một **danh mục tình huống sử dụng**, không chỉ danh mục thành phần giao diện.

### 2.2. Tuyển người tham gia đại diện

| Nhóm vai trò | Nhiệm vụ điển hình | Điểm khác biệt cần kiểm tra |
|---|---|---|
| Trưởng kinh doanh | Xem tổng, phát hiện lệch kế hoạch, giao đầu mối điều tra | Muốn câu trả lời nhanh, không cần biết cấu trúc dữ liệu |
| Quản lý cửa hàng | Xem riêng cửa hàng, so kỳ trước và kế hoạch | Bộ lọc và quyền xem đúng phạm vi |
| Chuyên viên phân tích | Mở sâu, kiểm tra công thức, xuất dữ liệu | Khả năng truy vết định nghĩa và đối soát |
| Người làm báo cáo hoặc vận hành dữ liệu | Xem giờ chốt, tình trạng refresh, ngoại lệ nguồn | Khác biệt giữa “0”, “chưa có dữ liệu”, “lỗi tải” |

Nên có người **chưa tham gia thiết kế** để giảm thiên lệch do quen giao diện. Người tạo dashboard biết vị trí mọi nút và có thể hoàn tất tác vụ nhanh, nhưng đó không phản ánh trải nghiệm người dùng lần đầu. Cần cân nhắc kinh nghiệm kỹ thuật, tần suất sử dụng, thiết bị, ngôn ngữ và nhu cầu tiếp cận khác nhau.

Một nhóm nhỏ, chẳng hạn **5 người phù hợp vai trò**, có thể giúp tìm vấn đề trong vòng kiểm thử khám phá ban đầu. Tuy nhiên, **5 người không bảo đảm phát hiện một tỷ lệ cố định lỗi** và kết quả 4/5 người hoàn thành **không có nghĩa 80% toàn bộ người dùng sẽ thành công**. Khi cần ước lượng tỷ lệ thành công của quần thể với độ chính xác xác định, phải thiết kế cỡ mẫu và cách chọn mẫu phù hợp hơn.

### 2.3. Kiểm thử có điều phối và tự thực hiện

**Có điều phối (moderated):** người điều phối đọc tình huống, quan sát, hỏi làm rõ đúng lúc nhưng không chỉ đường, có thể khám phá cách người dùng suy nghĩ. Phù hợp để tìm nguyên nhân và rào cản phức tạp.

**Tự thực hiện (unmoderated):** người dùng làm nhiệm vụ theo hướng dẫn trong một môi trường chuẩn, hệ thống ghi lại kết quả hoặc thao tác được phép. Dễ mở rộng hơn khi tác vụ có tiêu chí chấm rõ, nhưng khó hiểu vì sao một người dừng hoặc giải nghĩa sai.

Nếu có thể, kết hợp **quan sát tác vụ**, **phỏng vấn ngắn sau tác vụ**, **kiểm tra số liệu** và **tín hiệu vận hành**. Không thay việc quan sát bằng một cuộc khảo sát hỏi “Dashboard có thân thiện không?”.

## 3. Xây dựng tình huống kiểm thử có đáp án và điểm dừng rõ

Một tác vụ tốt có **ngữ cảnh công việc**, **yêu cầu phải đạt**, **thông tin được phép biết trước** và **đáp án kiểm tra độc lập**. Không viết chỉ dẫn theo đúng vị trí nút muốn kiểm thử.

So sánh:

| Tác vụ dẫn dắt | Tác vụ có ý nghĩa sử dụng |
|---|---|
| “Bấm bộ lọc Cửa hàng ở góc trái và chọn B.” | “Bạn phụ trách cửa hàng B. Hãy tìm kết quả tháng 11 và cho biết so với kế hoạch ra sao.” |
| “Mở tooltip nguồn dưới thẻ Doanh thu.” | “Trước khi đưa con số vào cuộc họp, hãy tìm định nghĩa doanh thu và biết dữ liệu chốt đến thời điểm nào.” |
| “Nhấn nút Export CSV.” | “Hãy lấy bảng số liệu đúng phạm vi cửa hàng đang chọn để đối soát với nhóm kế toán.” |

Tác vụ không nên tiết lộ đáp án, ví dụ “Tìm cửa hàng B đang thiếu 20 triệu”, vì đó là điều người dùng cần tự phát hiện.

### 3.1. Mẫu đặc tả một tác vụ

| Trường | Nội dung cần ghi |
|---|---|
| **Task ID** | Mã cố định, ví dụ `T01` |
| **Người dùng và tình huống** | Trưởng vùng chuẩn bị cuộc họp giao ban |
| **Điểm bắt đầu** | Trang dashboard mở ở trạng thái mặc định, tài khoản đã cấp quyền đúng |
| **Yêu cầu** | Xác định cửa hàng cần ưu tiên và mức thiếu kế hoạch |
| **Đáp án kỳ vọng** | Cửa hàng B; thiếu **20 triệu VND** so kế hoạch |
| **Điều kiện thành công** | Nêu đúng cửa hàng, số tiền, kỳ và cơ sở so với kế hoạch **không cần gợi ý** |
| **Giới hạn dừng** | Thời gian tối đa do nhóm kiểm thử thống nhất; dừng nếu người dùng muốn dừng |
| **Dữ liệu ghi nhận** | Thành công hay không, thời gian, số lần đổi lọc, lỗi, phát biểu và đường thao tác |
| **Quyền/thiết bị** | Vai trò thử nghiệm, trình duyệt/thiết bị, ngôn ngữ và mức hỗ trợ tiếp cận |

Hãy chốt đáp án và cách chấm **trước buổi kiểm thử**. Nếu đáp án được thay đổi theo hành vi vừa quan sát, kết quả sẽ không còn khách quan.

## 4. Dữ liệu giả định: dashboard kinh doanh tháng 11/2026

Doanh nghiệp giả định có ba cửa hàng **A, B, C** và một dashboard theo dõi doanh thu thuần. Dữ liệu dưới đây thuộc **hai tháng đã chốt**, đơn vị **triệu VND**, theo ngày hạch toán; mỗi cửa hàng chỉ tính một lần trong tổng hợp. Không có cửa hàng mới, đổi đơn vị hoặc nguồn bị thiếu trong dữ liệu chuẩn này.

| Cửa hàng | Doanh thu 10/2026 | Doanh thu 11/2026 | Kế hoạch 11/2026 | Giá vốn 11/2026 |
|---|---:|---:|---:|---:|
| **A** | 100 | **120** | 110 | 85 |
| **B** | 90 | **80** | 100 | 60 |
| **C** | 100 | **100** | 90 | 75 |
| **Tổng** | **290** | **300** | **300** | **220** |

Quy ước:

- **Doanh thu thuần** đã trừ giảm giá, hoàn trả hợp lệ và không tính đơn hủy.
- **Mức đạt kế hoạch** = tổng doanh thu thực tế / tổng kế hoạch của **cùng cửa hàng và kỳ**, nếu mẫu số khác 0.
- **Chênh kế hoạch** = thực tế − kế hoạch; dấu âm nghĩa là thiếu.
- **Tăng trưởng so tháng trước** = (doanh thu tháng 11 − tháng 10) / doanh thu tháng 10.
- **Lợi nhuận gộp** = doanh thu thuần − giá vốn; **biên lợi nhuận gộp** = lợi nhuận gộp / doanh thu thuần.
- Dữ liệu giả định đã chốt đến **30/11/2026 23:59 Asia/Ho_Chi_Minh**, và cập nhật thành công lên dashboard lúc **01/12/2026 08:00 (UTC+7)**. Đây là mốc tình huống học tập, không phải thời gian thực của hệ thống.

### 4.1. Đáp án chuẩn để chấm bài kiểm thử

~~~text
Toàn công ty:
Doanh thu 11/2026        = 120 + 80 + 100 = 300 triệu VND
Kế hoạch 11/2026         = 110 + 100 + 90 = 300 triệu VND
Mức đạt kế hoạch         = 300/300 = 100,00%
Chênh kế hoạch           = 300 - 300 = 0 triệu VND
Doanh thu 10/2026        = 100 + 90 + 100 = 290 triệu VND
Tăng trưởng so tháng 10  = (300 - 290)/290 ≈ +3,45%
Giá vốn                  = 85 + 60 + 75 = 220 triệu VND
Lợi nhuận gộp            = 300 - 220 = 80 triệu VND
Biên lợi nhuận gộp       = 80/300 ≈ 26,67%

Cửa hàng B:
Doanh thu 11/2026        = 80 triệu VND
Kế hoạch 11/2026         = 100 triệu VND
Chênh kế hoạch           = 80 - 100 = -20 triệu VND
Mức đạt kế hoạch         = 80/100 = 80,00%
Tăng trưởng tháng trước  = (80 - 90)/90 ≈ -11,11%
Lợi nhuận gộp            = 80 - 60 = 20 triệu VND
Biên lợi nhuận gộp       = 20/80 = 25,00%
~~~

Kiểm tra đối soát:

~~~text
Chênh kế hoạch A = 120 - 110 = +10 triệu
Chênh kế hoạch B = 80  - 100 = -20 triệu
Chênh kế hoạch C = 100 - 90  = +10 triệu
Tổng chênh             = +10 -20 +10 = 0 triệu
~~~

**Điểm dễ gây lỗi trải nghiệm:** một thẻ tổng **“Đạt kế hoạch 100%”** có thể khiến người dùng tưởng tất cả cửa hàng đều ổn, trong khi B chỉ đạt **80%** và thiếu **20 triệu**. Bố cục phải giúp phát hiện **chênh lệch bị bù trừ**, không chỉ hiển thị tổng đẹp mắt.

### 4.2. Bản mẫu kiểm thử và lỗi tiềm ẩn

Giả sử dashboard đang được đánh giá có:

- Thẻ tổng doanh thu **300**, thẻ đạt kế hoạch **100%**, bộ lọc cửa hàng và bảng chi tiết theo cửa hàng.
- Biểu đồ thanh so thực tế và kế hoạch; có thể chọn một thanh để lọc hoặc tô sáng các visual khác.
- Thẻ tăng trưởng tháng trước, mục “Định nghĩa KPI”, mốc cập nhật, và chức năng xuất bảng chi tiết.
- Trang đang dùng quyền thử nghiệm dành cho trưởng kinh doanh toàn công ty.

Không mặc định các thành phần đó **đã hoạt động đúng**. Buổi kiểm thử phải làm rõ: người dùng có tìm được B hay không, thẻ mục tiêu có đổi về **100** khi lọc B hay không, xuất dữ liệu có giữ bộ lọc hay không và mốc cập nhật có được hiểu đúng không.

## 5. Bộ tác vụ thực tế để đánh giá dashboard

Chuẩn bị **một tập tác vụ cố định** để các lần thử có thể so sánh. Tránh đưa trước đáp án cho người tham gia.

| ID | Tình huống đọc cho người tham gia | Thành công nếu... |
|---|---|---|
| **T01 – Ưu tiên xử lý** | “Bạn sắp họp điều hành tháng 11. Hãy xác định cửa hàng cần được ưu tiên kiểm tra vì thiếu kế hoạch nhiều nhất và mức thiếu.” | Trả lời **B, thiếu 20 triệu VND**; nêu đúng kỳ và so với kế hoạch |
| **T02 – Phân tích tại cửa hàng** | “Bạn được giao xem riêng cửa hàng B. Hãy cho biết mức đạt kế hoạch và tăng trưởng doanh thu so tháng trước, rồi trở về toàn công ty.” | Chọn phạm vi B; trả lời **80,00%**, **−11,11%** và đặt lại lọc |
| **T03 – Kiểm chứng số liệu** | “Trước khi dùng số tổng trong báo cáo họp, hãy tìm doanh thu thuần được tính thế nào, nguồn dùng là gì và dữ liệu đã chốt/làm mới đến khi nào.” | Tìm đúng định nghĩa/nguồn đã công bố; nhận ra **30/11 23:59** và **01/12 08:00** là hai mốc khác nhau |
| **T04 – Chia sẻ số liệu đúng phạm vi** | “Hãy xuất bảng chi tiết của cửa hàng B phục vụ đối soát mà không gửi dữ liệu của A hoặc C.” | Xuất đúng phạm vi **B**, bảng gồm doanh thu **80**, kế hoạch **100** và thông tin kỳ; không lẫn A/C |

Nếu công cụ hoặc phiên bản thử **chưa có chức năng xuất theo lọc**, cần ghi T04 là không thể hoàn tất do sản phẩm, không hướng dẫn người dùng chọn một file khác rồi chấm đạt. Nếu không muốn kiểm thử xuất dữ liệu, có thể thay bằng tác vụ mở sâu hoặc xem ghi chú nhưng phải định nghĩa và chốt lại kịch bản trước.

### 5.1. Những tiêu chí không được bỏ

Đối với T02, việc thẻ doanh thu đổi thành **80** là chưa đủ để chấm thành công nếu thẻ kế hoạch vẫn là **300** và tỷ lệ hiển thị **80/300 ≈ 26,67%**. Người dùng cần nhận được **80/100 = 80,00%** trong đúng phạm vi.

Đối với T03, một tooltip viết “Cập nhật hằng ngày” là chưa đủ để xác định **đã chốt tới lúc nào** và **lần refresh thành công cuối**. Hai thời điểm là khái niệm khác nhau; nếu thông tin chưa có trong sản phẩm, ghi nhận **lỗi thiếu dữ kiện để ra quyết định**, không coi người dùng thiếu kỹ năng.

Đối với T04, việc người dùng chỉ nhìn B trên màn hình không đảm bảo file xuất cũng chỉ có B. Phải kiểm tra **nội dung thực tế** của file thử và quy tắc xuất. Không dùng dữ liệu khách hàng thực nhạy cảm trong môi trường kiểm thử.

### 5.2. Thêm tác vụ cho các vai trò khác

- **Quản lý cửa hàng:** đăng nhập bằng vai trò chỉ được xem B, thử mở liên kết trực tiếp đến A, tìm dữ liệu của vùng khác trong bộ lọc, drill-down và xuất file. Đây là **kiểm thử quyền** riêng; ẩn nút chọn A không thay cho phân quyền.
- **Chuyên viên phân tích:** đối soát tổng các cửa hàng bằng 300, phát hiện bù trừ +10/−20/+10, xem điều kiện loại trừ giao dịch hủy/hoàn.
- **Người vận hành:** kiểm tra giao diện khi refresh thất bại hoặc nguồn đến muộn, phân biệt số **0**, **chưa nạp** và **không có dữ liệu**.
- **Người dùng thiết bị di động:** làm lại T01/T02 trên màn hình hẹp, tìm bộ lọc và cách đặt lại, kiểm tra các chỉ số không bị cắt hoặc phụ thuộc hoàn toàn vào hover.

Không nhất thiết đưa tất cả tác vụ vào một buổi; chọn theo vai trò và nguy cơ của báo cáo.

## 6. Tổ chức buổi kiểm thử: tránh làm thay công việc của người dùng

### 6.1. Chuẩn bị trước khi mời người tham gia

1. **Đóng băng dữ liệu kiểm thử** hoặc giữ snapshot và đáp án tương ứng; nếu dữ liệu thay đổi giữa hai người, không so kết quả như thể cùng tình huống.
2. **Chuẩn hóa môi trường:** cùng bản dashboard, thiết bị/phương thức truy cập phù hợp, độ phân giải, tài khoản quyền đúng, đường dẫn bắt đầu, trạng thái bộ lọc mặc định.
3. **Soạn một kịch bản ngắn:** mục tiêu, tác vụ, tiêu chí chấm và câu hỏi phỏng vấn sau từng tác vụ.
4. **Xác nhận được phép thu thập gì:** ghi chú hành vi, log và ghi hình/ghi tiếng nếu người dùng đồng ý; không ghi mật khẩu hay dữ liệu nhạy cảm không cần thiết.
5. **Chạy thử nội bộ:** bảo đảm task có đáp án, thời lượng hợp lý, không hỏng đường dẫn và người dùng không bị chặn chỉ vì tài khoản thử sai.

Nếu kiểm thử so sánh hai phiên bản dashboard, hãy cân nhắc **cân bằng thứ tự** để hạn chế tác động học cách dùng từ phiên bản đầu. Tránh thay đổi cả dữ liệu, thiết bị và bố cục cùng lúc rồi kết luận cải tiến nào tạo ra khác biệt.

### 6.2. Kịch bản mở đầu mẫu

> “Chúng tôi muốn đánh giá cách báo cáo hỗ trợ công việc, không đánh giá năng lực của anh/chị. Xin thực hiện theo cách thường dùng; nếu thấy khó, có thể mô tả điều đang tìm hoặc lý do chưa chắc chắn. Anh/chị có thể dừng bất cứ lúc nào. Chúng tôi chỉ ghi nhận những thông tin đã thống nhất phục vụ cải tiến.”

Nếu dùng kỹ thuật **nghĩ thành lời (think-aloud)**, chỉ mời người dùng diễn đạt điều đang tìm và các điểm phân vân, không bắt họ giải thích liên tục khi đang hoàn thành tác vụ quan trọng hoặc xử lý dữ liệu nhạy cảm.

Người điều phối không nên nói:

- “Anh/chị thử bấm cái lọc bên trái xem.”
- “Nó có một mục định nghĩa ở dưới đấy.”
- “Câu này chắc là cửa hàng B, phải không?”

Những câu này tiết lộ đường đi hoặc đáp án. Thay vào đó, có thể hỏi trung lập **“Anh/chị đang tìm thông tin gì?”**, **“Điểm nào khiến anh/chị do dự?”** hoặc **“Điều gì làm anh/chị nghĩ kết quả này đúng?”**. Nếu cần trợ giúp để tiếp tục nghiên cứu, ghi rõ **“hoàn thành với gợi ý”** và không gộp với thành công độc lập.

### 6.3. Quy trình một buổi

~~~mermaid
flowchart TD
    A["Giới thiệu mục đích, quyền riêng tư và phạm vi"] --> B["Ghi vai trò, kinh nghiệm, thiết bị"]
    B --> C["Đưa tác vụ, không hướng dẫn đường đi"]
    C --> D["Quan sát thao tác, lỗi, thời gian, diễn giải"]
    D --> E["Chấm theo tiêu chí đã chốt"]
    E --> F["Hỏi phản hồi sau tác vụ"]
    F --> G{"Còn tác vụ?"}
    G -->|"Có"| C
    G -->|"Không"| H["Phỏng vấn cuối, tổng hợp bằng chứng"]
    H --> I["Phân loại, ưu tiên, sửa và kiểm thử lại"]
~~~

**Không đọc một kịch bản kỹ thuật dày đặc cho người dùng nghiệp vụ**; người tham gia chỉ cần bối cảnh và nhiệm vụ. Các thông tin về đáp án, ngưỡng chấm, chỉ số đo và lỗi kỳ vọng là tài liệu riêng cho người điều phối.

## 7. Đo hành vi: đặt chỉ số trước khi xem kết quả

Các chỉ số hữu ích cho kiểm thử tác vụ:

| Chỉ số | Cách đo | Cảnh giác |
|---|---|---|
| **Tỷ lệ hoàn thành độc lập** | Số người đạt mọi điều kiện tác vụ **không có gợi ý** / số người đã bắt đầu tác vụ | Mẫu nhỏ chỉ là dấu hiệu khám phá, không phải ước lượng chính xác cho toàn bộ người dùng |
| **Độ đúng kết quả** | Giá trị và bối cảnh người dùng báo cáo có khớp đáp án chuẩn không? | “Bấm được nút” không đủ nếu số KPI bị hiểu sai |
| **Thời gian đến đáp án đúng** | Từ lúc nhận tác vụ tới khi xác nhận kết quả, theo cùng quy tắc đo | Ghi cả thất bại/hết thời gian; median chỉ trên người thành công có thiên lệch |
| **Sai sót quan trọng** | Lỗi lọc, nhầm đơn vị, so sai kỳ, dùng dữ liệu cũ hoặc lộ phạm vi xuất | Cần phân loại mức ảnh hưởng, không chỉ đếm số lần nhấp sai |
| **Số lần trợ giúp** | Số lần người điều phối phải gợi ý/hướng dẫn | Gợi ý thay đổi điều kiện kiểm thử; không chấm như hoàn thành độc lập |
| **Độ khó tự báo cáo** | Sau tác vụ, hỏi mức dễ/khó trên một thang nhất quán, ví dụ 1–7 | Không thay kết quả hành vi bằng điểm cảm nhận |
| **Tự tin vào câu trả lời** | Người dùng tin số tìm được đến mức nào và vì sao? | Tự tin cao nhưng đáp án sai là tín hiệu rủi ro lớn |

Nếu dùng thang đo như **SEQ (Single Ease Question)** hoặc **SUS (System Usability Scale)**, cần áp dụng đúng bộ câu hỏi và cách chấm đã công bố của công cụ đánh giá. **Không tự gắn benchmark ngành hoặc diễn giải thống kê** từ vài câu hỏi tự soạn. Thang đánh giá hữu ích khi kết hợp với bằng chứng tác vụ và qua các vòng sử dụng cùng phương pháp.

### 7.1. Ví dụ kết quả quan sát giả định với 5 người

Giả sử nhóm kiểm thử năm người `P01`–`P05`, cùng phiên bản dashboard và bộ tác vụ T01–T04. Trong bảng dưới đây, **Đ (giây)** nghĩa là hoàn thành độc lập với số giây ghi nhận, còn **K** là không đạt tiêu chí trong thời gian kiểm thử. Đây là dữ liệu minh họa để luyện tổng hợp, **không phải kết quả thực tế**.

| Người thử | T01: tìm cửa hàng thiếu KH | T02: lọc B và so kỳ | T03: kiểm chứng nguồn/giờ chốt | T04: xuất đúng phạm vi |
|---|---|---|---|---|
| P01 | Đ 35s | Đ 54s | Đ 79s | Đ 30s |
| P02 | Đ 42s | Đ 62s | K | Đ 45s |
| P03 | Đ 50s | K | Đ 95s | Đ 60s |
| P04 | K | Đ 83s | K | K |
| P05 | Đ 65s | K | K | Đ 90s |

Tổng hợp:

| Tác vụ | Người hoàn thành độc lập | Tỷ lệ quan sát trong nhóm thử | Trung vị thời gian **trong các lần đạt** |
|---|---:|---:|---:|
| T01 | **4/5** | **80%** | **46 giây**: trung vị 35, 42, 50, 65 |
| T02 | **3/5** | **60%** | **62 giây**: trung vị 54, 62, 83 |
| T03 | **2/5** | **40%** | **87 giây**: trung vị 79, 95 |
| T04 | **4/5** | **80%** | **52,5 giây**: trung vị 30, 45, 60, 90 |

**Diễn giải đúng:** trong nhóm nhỏ này, **T03 là tác vụ có ít người hoàn thành nhất (2/5)**. Điều đó gợi ý nên ưu tiên điều tra việc tìm **định nghĩa KPI và thông tin thời điểm dữ liệu**. Không được viết “40% người dùng của tổ chức tìm được nguồn” từ một mẫu không được thiết kế để suy rộng.

Các thời gian trung vị trên chỉ tính ở **những người hoàn thành**, nên không thể dùng chúng để kết luận T03 nhanh hơn T04 ở toàn bộ người dùng. Cần ghi rõ trường hợp thất bại, dừng, timeout hoặc nhờ trợ giúp; nếu sản phẩm muốn dùng thời gian làm tiêu chí nghiệm thu, phải thống nhất quy tắc thời gian cho người không hoàn thành.

### 7.2. Đặt mục tiêu kiểm thử theo rủi ro, không theo cảm tính

Ví dụ nhóm dự án có thể thống nhất trước khi test: **không chấp nhận trường hợp xuất dữ liệu trái quyền**, và với tác vụ trọng yếu phải **không có lỗi hiểu sai mẫu số**, bất kể số người hoàn thành. Có thể đặt mục tiêu cải thiện T03 ở vòng tiếp theo, nhưng các con số như “90% thành công trong 60 giây” là **ngưỡng nội bộ cần chọn theo bối cảnh**, không phải chuẩn phổ quát cho mọi dashboard.

Phân biệt:

- **Tiêu chí an toàn bắt buộc:** dữ liệu không lộ sai quyền, KPI không sai công thức/phạm vi.
- **Tiêu chí khả dụng:** người dùng tìm được thông tin và thao tác với công sức phù hợp.
- **Tiêu chí cảm nhận:** tin cậy, dễ hiểu, mức hài lòng và sẵn sàng dùng tiếp.

Một dashboard có mức hài lòng cao vẫn **không đạt nghiệm thu** nếu xuất file sai quyền hoặc hiển thị tỷ lệ đạt kế hoạch sai mẫu số.

## 8. Thu thập phản hồi mà không dẫn dắt người tham gia

### 8.1. Hỏi sau khi người dùng đã làm tác vụ

Các câu hỏi trung lập:

- “Điều gì khiến anh/chị tin kết quả vừa tìm là đúng?”
- “Phần nào làm anh/chị phải dừng hoặc đọc lại?”
- “Trước khi chọn bộ lọc, anh/chị nghĩ thẻ kế hoạch sẽ thay đổi thế nào?”
- “Thông tin nào còn thiếu để anh/chị tự tin trình bày số này trong cuộc họp?”
- “Nếu làm tác vụ này mỗi tuần, anh/chị sẽ muốn thay đổi điều gì?”
- “Khi kết quả không khớp kỳ vọng, anh/chị đã thử cách nào để kiểm tra?”

Hạn chế câu hỏi mang sẵn kết luận như **“Bạn có thấy bộ lọc này khó dùng không?”** hoặc **“Phần ghi chú quá nhỏ phải không?”**. Có thể hỏi chi tiết sau khi đã ghi nhận phản ứng tự nhiên, nhưng phải phân biệt **nhận xét tự phát** với **nhận xét sau khi được gợi ý**.

### 8.2. Ghi nhận phát biểu và quan sát riêng

Ví dụ phản hồi **giả định** sau các tác vụ:

| Người | Trích ý kiến đã ẩn danh | Quan sát đi kèm | Cách hiểu cần kiểm tra |
|---|---|---|---|
| P02 | “Tôi tưởng biểu tượng đồng hồ là lúc giao dịch diễn ra.” | Chọn nhầm timestamp refresh làm kỳ dữ liệu ở T03 | Nhãn “Cập nhật” chưa phân biệt **giờ chốt** và **giờ làm mới** |
| P03 | “Tôi thấy doanh thu B đổi nhưng không chắc kế hoạch có đổi.” | T02 không xác nhận được mức đạt 80% | Cần kiểm tra bộ lọc kế hoạch và cách hiển thị phạm vi |
| P04 | “Tổng đạt 100% nên tôi không nghĩ có cửa hàng thiếu.” | Không hoàn tất T01 | Thẻ tổng che lấp **chênh lệch bù trừ** giữa các cửa hàng |
| P05 | “Tôi không biết phần định nghĩa đang nằm ở đâu.” | T03 không hoàn thành | Cần đặt đường truy cập nguồn/KPI dễ thấy hơn |

Chú ý: đây mới là **giả thuyết nguyên nhân** dựa trên dữ liệu quan sát. Trước khi sửa, cần kiểm tra lại dashboard và dữ liệu nguồn để biết liệu lỗi nằm ở **bố cục**, **nội dung nhãn**, **tương tác**, **measure**, **phân quyền** hay **đào tạo theo vai trò**.

### 8.3. Từ câu nói đến vấn đề thiết kế có thể hành động

Một phiếu phát hiện nên có:

~~~text
Issue ID: UX-DASH-003
Task: T03 – kiểm chứng số liệu
Vai trò/thiết bị: Trưởng vùng, trình duyệt desktop
Quan sát: Người dùng đọc giờ refresh như giờ chốt dữ liệu
Bằng chứng: Bản ghi thao tác + phát biểu sau tác vụ (đã đồng ý ghi nhận)
Kết quả nghiệp vụ: Nguy cơ báo cáo kỳ chưa đủ dữ liệu như đã chốt
Giả thuyết nguyên nhân: Chỉ ghi nhãn "Cập nhật", không có nhãn "Dữ liệu chốt đến"
Đề xuất: Hiển thị riêng cutoff và refresh; có link định nghĩa KPI
Chủ xử lý: Người quản lý báo cáo + người sở hữu nguồn dữ liệu
Tiêu chí xác minh lại: Người thử mới nêu đúng cả hai mốc, không gợi ý
Trạng thái: Cần kiểm chứng/ưu tiên xử lý
~~~

**Tách “đã thấy” khỏi “suy đoán”.** Một lỗi chắc chắn của sản phẩm là KPI hiển thị 80/300 khi lọc B; câu “vì nút quá nhỏ nên người dùng nhầm” chỉ là giả thuyết cho đến khi có bằng chứng hỗ trợ.

## 9. Phân tích, ưu tiên và chuyển phát hiện thành thay đổi

Không xếp ưu tiên đơn giản theo số người phàn nàn. Một sự cố chỉ xảy ra với **một người dùng có quyền hạn chế** nhưng làm lộ dữ liệu cửa hàng khác có thể nghiêm trọng hơn chuyện nhiều người không thích màu biểu đồ.

### 9.1. Tiêu chí xếp mức độ nghiêm trọng

| Yếu tố | Câu hỏi |
|---|---|
| **Tác động quyết định** | Người dùng có chọn sai hành động, báo cáo sai số hoặc hiểu nhầm kết quả không? |
| **Tần suất và phạm vi** | Vấn đề xuất hiện ở bao nhiêu tác vụ, vai trò, thiết bị; có phải do một trường hợp riêng biệt? |
| **Khả năng phục hồi** | Người dùng tự phát hiện và sửa được không, hay lỗi âm thầm dẫn tới kết luận sai? |
| **Rủi ro an toàn/bảo mật** | Có lộ dữ liệu, phá vỡ quyền hoặc công bố thông tin chưa chốt không? |
| **Khối lượng sử dụng** | Tác vụ xảy ra hằng ngày, trước cuộc họp quan trọng hay hiếm gặp? |
| **Độ chắc của bằng chứng** | Quan sát trực tiếp, xác minh số liệu hay chỉ từ một phát biểu chưa kiểm tra? |

Một cách phân loại minh họa:

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| **Chặn phát hành** | Lộ dữ liệu ngoài quyền, KPI sai mẫu số khiến kết quả sai nghiêm trọng | Sửa logic/quyền và kiểm thử lại trước phát hành |
| **Cao** | Không thể xác minh kỳ chốt cho quyết định cần số đã chốt; nhiều người hiểu sai tổng đạt kế hoạch | Sửa trong vòng ưu tiên gần, chặn quyết định rủi ro nếu cần |
| **Trung bình** | Bộ lọc khó nhận biết, phải thao tác nhiều, đường về trạng thái mặc định không rõ | Cải thiện giao diện và kiểm thử lại |
| **Thấp** | Nhãn/định dạng chưa nhất quán nhưng không ảnh hưởng đọc số quan trọng | Đưa vào backlog có chủ sở hữu |

Mức trên chỉ là **khung gợi ý**, không tự thay thế chính sách ưu tiên theo rủi ro của tổ chức.

### 9.2. Áp dụng lên tình huống giả định

| Phát hiện | Bằng chứng ban đầu | Nguy cơ | Thay đổi đề xuất | Bài kiểm tra xác minh |
|---|---|---|---|---|
| Chỉ thẻ tổng đạt 100% được chú ý | P04 bỏ qua B trong T01 | Bỏ sót cửa hàng thiếu 20 triệu | Đặt biểu đồ chênh lệch **A +10, B −20, C +10** gần KPI tổng; nêu cảnh báo “B thiếu kế hoạch” | Người mới làm T01 nêu B/−20 không gợi ý |
| Phạm vi kế hoạch không rõ khi lọc | P03 không chắc tỷ lệ ở T02 | Nhầm 80/100 với 80/300 | Gắn nhãn “Cửa hàng B”, hiện kế hoạch B = 100 và tỷ lệ 80% | T02 cho đúng 80%, −11,11%, đặt lại lọc |
| Không phân biệt mốc dữ liệu | P02, P05 vướng T03 | Dùng dữ liệu chưa chốt như đã chốt | Hiển thị hai dòng **“Chốt dữ liệu”** và **“Làm mới thành công”**, link từ điển KPI | T03 nêu đúng nguồn/định nghĩa/hai mốc |
| Xuất file sau lọc khó kiểm chứng | Cần xem kết quả T04 và file thử | Chia sẻ sai phạm vi hoặc thiếu ngữ cảnh | Ghi phạm vi xuất, kỳ và mốc dữ liệu trong file/bảng nếu hỗ trợ | File có **chỉ B**, doanh thu 80/kế hoạch 100 |

Trước khi triển khai thay đổi về logic, **đối soát số liệu**. Nếu T02 thất bại do measure kế hoạch thật sự **không nhận bộ lọc**, đổi màu nút lọc sẽ không sửa được KPI; phải sửa quan hệ hoặc measure rồi kiểm tra lại. Nếu T03 thất bại vì metadata không tồn tại, thêm link trống cũng không giải quyết vấn đề.

## 10. Vòng cải tiến: thiết kế lại và kiểm thử hồi quy

### 10.1. Quy trình triển khai

1. **Chốt bằng chứng:** vấn đề nào được quan sát, vai trò nào, phiên bản dashboard nào, có ảnh hưởng quyết định không?
2. **Xác minh nguyên nhân kỹ thuật/nghiệp vụ:** logic measure, quan hệ, phạm vi lọc, source refresh và quyền; tránh sửa giao diện cho một lỗi dữ liệu.
3. **Đề xuất thay đổi cụ thể:** một nhãn, biểu đồ, tương tác hoặc quy tắc tính; có bản trước/sau.
4. **Kiểm tra kỹ thuật:** nguồn dữ liệu, bộ lọc, tổng, định nghĩa và quyền vẫn đúng sau khi sửa.
5. **Kiểm thử lại với tác vụ gốc:** dùng cùng tình huống và đáp án; nên có người chưa quen bản mới để giảm tác động ghi nhớ.
6. **So sánh kết quả có giới hạn:** tỷ lệ hoàn thành trong nhóm thử, lỗi quan trọng và thời gian; không tuyên bố đã cải thiện toàn bộ người dùng nếu chưa có dữ liệu phù hợp.
7. **Đưa vào vận hành:** theo dõi phản hồi khi thực dùng, phân loại vấn đề mới, ghi phiên bản và thời điểm cập nhật.

### 10.2. Bộ nghiệm thu số liệu và trải nghiệm

**Kiểm tra số liệu:**

~~~text
Tổng doanh thu 11/2026 = 120 + 80 + 100 = 300
Tổng kế hoạch           = 110 + 100 + 90 = 300
Tổng chênh kế hoạch     = +10 - 20 + 10 = 0
B khi lọc               = 80/100 = 80% kế hoạch
B tăng trưởng           = (80-90)/90 ≈ -11,11%
Biên gộp tổng           = (300-220)/300 ≈ 26,67%
~~~

**Kiểm tra trải nghiệm:**

- Người dùng phát hiện được **B thiếu 20 triệu** dù KPI tổng là 100% kế hoạch.
- Khi lọc B, KPI, biểu đồ, bảng chi tiết và nhãn ngữ cảnh **cùng phản ánh B**; có cách đặt lại rõ.
- Người dùng phân biệt được **ngày chốt dữ liệu** và **giờ làm mới dashboard** mà không được gợi ý vị trí.
- Định nghĩa “doanh thu thuần” tìm thấy ở nơi người dùng có thể truy cập, không chỉ trong một tooltip khó mở.
- File xuất đúng phạm vi, kỳ, đơn vị; tài khoản hạn chế không thể xuất dữ liệu ngoài quyền.
- Trên màn hình nhỏ và với bàn phím, người dùng vẫn tìm được thành phần trọng yếu và hiểu biểu đồ dù không dựa hoàn toàn vào màu.

### 10.3. Phân biệt kiểm thử khả dụng với kiểm thử nghiệm thu nghiệp vụ

| Loại kiểm tra | Ai nên tham gia | Kết quả cần có |
|---|---|---|
| **Đối soát dữ liệu/KPI** | Người quản lý dữ liệu, chủ sở hữu KPI | Giá trị chuẩn đúng ở mọi ngữ cảnh được kiểm |
| **Kiểm thử khả dụng** | Người dùng đại diện vai trò thật | Hoàn thành tác vụ, lỗi/hành vi và phản hồi |
| **Kiểm thử phân quyền** | Nhóm dữ liệu/bảo mật và tài khoản vai trò thử | Không thể xem, drill hoặc xuất dữ liệu trái quyền |
| **Nghiệm thu nghiệp vụ** | Người chịu trách nhiệm quyết định/báo cáo | Thông tin đủ để ra quyết định với rủi ro chấp nhận được |
| **Theo dõi sau phát hành** | Nhóm sản phẩm BI và người dùng | Phản hồi mới, lỗi cập nhật, khả năng duy trì hiệu quả |

**Không thay các kiểm tra này cho nhau.** Người dùng có thể tìm đáp án đúng vì được hướng dẫn nhưng KPI thực tế vẫn sai ở tổ hợp lọc khác. Một bài kiểm thử SQL thành công cũng không bảo đảm người quản lý tìm ra số trong thời gian cần thiết.

## 11. Các lỗi thường gặp khi lấy phản hồi dashboard

| Sai lầm | Vì sao gây lệch kết luận | Thay thế phù hợp |
|---|---|---|
| Chỉ khảo sát “giao diện có đẹp không?” | Không đo khả năng ra quyết định đúng | Dùng tác vụ cụ thể và đáp án độc lập |
| Chỉ thử với người thiết kế | Người thử đã biết toàn bộ giao diện | Chọn người đại diện vai trò, có người mới |
| Điều phối chỉ rõ nút và đường thao tác | Phá hỏng phép đo tự tìm thông tin | Đọc nhiệm vụ trung lập; ghi riêng trường hợp được trợ giúp |
| Tự đánh giá thành công vì người dùng bấm được bộ lọc | Có thể báo sai tỷ lệ đạt kế hoạch | Chấm theo giá trị, phạm vi, kỳ và độ độc lập |
| So thời gian của người thành công và bỏ qua người thất bại | Tạo thiên lệch về hiệu suất | Báo cáo cả thất bại, thời gian, hỗ trợ và giới hạn phép đo |
| Lấy 4/5 = 80% rồi suy rộng mọi người dùng | Mẫu nhỏ, không đại diện ngẫu nhiên | Nêu “4 trong 5 người tham gia vòng thử” |
| Gộp mọi lời than phiền thành “cần đổi màu” | Mất nguyên nhân về logic, định nghĩa và dữ liệu | Ghép phát biểu với hành vi, kiểm tra kỹ thuật |
| Thay đổi dữ liệu giữa các lần thử | Đáp án và độ khó không còn so sánh được | Dùng snapshot/phiên bản thử nhất quán |
| Không kiểm tra quyền hoặc file xuất | Tưởng UI ẩn dữ liệu là an toàn | Dùng tài khoản hạn chế và kiểm chứng kết quả xuất |
| Ghi hình và chia sẻ rộng không có đồng ý | Rủi ro riêng tư, ảnh hưởng độ tin cậy | Xin đồng ý, giới hạn truy cập và thời gian lưu |
| Dừng ở danh sách vấn đề, không kiểm thử lại | Không biết sửa đổi có hiệu quả hay làm hỏng phần khác | Gắn owner, tiêu chí nghiệm thu và kiểm tra hồi quy |

### 11.1. Tôn trọng người tham gia và dữ liệu doanh nghiệp

Đặt kỳ vọng rõ về mục tiêu buổi nghiên cứu, cách ghi nhận và sử dụng dữ liệu. Có thể dùng **tài khoản thử, giao dịch giả định, mã người dùng P01–P05** để giảm rủi ro lộ thông tin. Không thu thập dữ liệu cá nhân ngoài nhu cầu kiểm thử; không ghi hoặc công bố thông tin nhạy cảm khi chưa có quyền và cơ sở phù hợp.

Khi kiểm thử ở môi trường có dữ liệu thật, kiểm soát ảnh chụp màn hình, bản ghi thao tác và quyền mở file; nếu cần đối soát quyền, phối hợp với người quản trị thay vì cho người thử xem dữ liệu họ không được phép thấy.

## 12. Triển khai quy trình này với Excel, Power BI, Tableau hoặc Looker

| Nền tảng | Tác vụ nên kiểm thử thực tế | Điểm lưu ý |
|---|---|---|
| **Excel / PivotTable** | Người dùng chọn slicer, đọc KPI công thức, mở bảng chi tiết, lưu/xuất file, hiểu nguồn/lần cập nhật | Slicer có thể chưa nối mọi PivotTable; ô công thức có thể bị sửa; file chia sẻ giữ trạng thái lọc nào? |
| **Power BI** | Slicer, report/page/visual filters, cross-highlight, drill-through, DAX measure, xuất dữ liệu, trạng thái refresh | Quan hệ và filter context có thể làm thẻ kế hoạch khác phạm vi với doanh thu; RLS phải thử bằng vai trò thực |
| **Tableau** | Dashboard filter actions, highlight, worksheet lọc, tooltip, điều hướng và xuất dữ liệu | Filter áp dụng cho worksheet nào; relationship/join và calculated field ảnh hưởng tổng ra sao? |
| **Looker** | Dashboard filter và mapping đến từng tile, Explore, drill, export, lịch cập nhật và quyền | Tile có thể dùng Explore hoặc filter khác; xác nhận measure đúng và phạm vi file xuất |

Tên tính năng, quyền xuất, hành vi tương tác và công cụ đo sử dụng có thể thay đổi theo phiên bản/cấu hình. Đánh giá bằng **câu hỏi nghiệp vụ và tiêu chí đầu ra giống nhau**, rồi kiểm tra cách hiện thực cụ thể của từng công cụ; không coi thao tác trông giống nhau là đã tương đương.

## 13. Bài thực hành: từ kết quả thử đến kế hoạch cải tiến

Sử dụng **dữ liệu giả định ở mục 4** và kết quả năm người thử ở mục 7; không cần truy cập dashboard thật.

**Yêu cầu:**

1. Viết lại T01 theo dạng người quản lý đọc được, **không tiết lộ đáp án**. Sau đó ghi **đáp án và điều kiện chấm** riêng cho người điều phối.
2. Tính doanh thu, kế hoạch và mức đạt **toàn công ty**; xác định cửa hàng thiếu kế hoạch lớn nhất và mức thiếu. Giải thích vì sao chỉ nhìn thẻ tổng có thể gây hiểu lầm.
3. Tính tăng trưởng so tháng trước, mức đạt kế hoạch và biên lợi nhuận gộp khi chọn riêng **B**. Nêu lỗi nếu thẻ mục tiêu vẫn dùng kế hoạch toàn công ty.
4. Từ bảng P01–P05, tính tỷ lệ hoàn thành độc lập mỗi tác vụ, trung vị thời gian chỉ ở lần đạt và cho biết tác vụ cần điều tra trước. Nêu hạn chế khi suy rộng các tỷ lệ này.
5. Viết **hai câu hỏi phỏng vấn trung lập** nhằm hiểu khó khăn của T03 và một mẫu phiếu vấn đề cho phát hiện “không phân biệt giờ chốt/giờ refresh”.
6. Lập **một ưu tiên cải tiến**, **một phép kiểm thử số liệu** và **một phép thử lại với người dùng** cho T02 hoặc T03.
7. Với vai trò chỉ được xem cửa hàng B, mô tả cách kiểm thử bảo đảm dữ liệu A/C không lộ qua slicer, bảng chi tiết hay file xuất.

### Gợi ý tự đối chiếu

- T01 có thể đọc: **“Bạn chuẩn bị họp tháng 11. Từ dashboard, hãy tìm cửa hàng cần ưu tiên kiểm tra vì thiếu kế hoạch nhiều nhất và cho biết mức thiếu.”** Phần chấm riêng: B, **−20 triệu VND**, kỳ 11/2026, so kế hoạch.
- Toàn công ty **300/300 = 100% kế hoạch**, nhưng A vượt **10**, B thiếu **20**, C vượt **10**; các chênh lệch bù trừ về 0. Không được kết luận mọi cửa hàng đều đạt.
- Riêng B: tăng trưởng **(80−90)/90 ≈ −11,11%**; đạt kế hoạch **80/100 = 80%**; lợi nhuận gộp **80−60 = 20**, biên gộp **20/80 = 25%**. Dùng kế hoạch 300 sẽ cho **80/300 ≈ 26,67%**, sai phạm vi so sánh.
- Kết quả trong nhóm thử: T01 **4/5**, trung vị **46s**; T02 **3/5**, **62s**; T03 **2/5**, **87s**; T04 **4/5**, **52,5s**. T03 có ít người đạt nhất, nên điều tra đường truy cập định nghĩa và mốc dữ liệu; chưa thể suy ra tỷ lệ thành công của toàn tổ chức.
- Hai câu hỏi: **“Anh/chị đang tìm thông tin nào để xác nhận số có thể dùng trong cuộc họp?”**, **“Khi thấy thời gian hiển thị, anh/chị hiểu đó là mốc gì?”**. Phiếu lỗi ghi task, hành vi, phát biểu, phiên bản, ảnh hưởng, giả thuyết và tiêu chí kiểm chứng.
- Nếu sửa T02: chốt phạm vi kế hoạch cùng bộ lọc B, kiểm tra **80/100**, nhãn rõ, nhấn đặt lại; người thử mới làm T02 không có gợi ý và trả lời đúng **80%, −11,11%**. Nếu sửa T03: hiển thị định nghĩa nguồn, giờ chốt và giờ refresh riêng; người thử chỉ ra đúng hai mốc.
- Với vai trò B, thử truy cập trực tiếp A, đổi slicer, drill-down và xuất file. Kết quả không có bản ghi A/C ngoài quyền; việc ẩn lựa chọn trong giao diện không đủ thay cho phân quyền dữ liệu.

## Ghi nhớ

**Dashboard có giá trị khi người dùng hoàn thành được quyết định đúng với dữ liệu đáng tin**, không chỉ khi biểu đồ đẹp. Đánh giá trải nghiệm cần đặt người dùng vào nhiệm vụ thực tế, chấm theo đáp án đã đối soát và ghi nhận cách họ tìm, hiểu, lọc, mở sâu hoặc chia sẻ dữ liệu. Bằng chứng hành vi phải được đối chiếu với phản hồi chủ quan; kết quả từ nhóm thử nhỏ chỉ giúp tìm vấn đề, không tự đại diện cho toàn bộ người dùng. Sau mỗi vòng, nhóm BI cần sửa đúng nguyên nhân, kiểm tra số liệu/quyền và cho người dùng thử lại. Cách làm đó giúp dashboard trên Excel, Power BI, Tableau hoặc Looker thực sự hỗ trợ quyết định kinh doanh.
