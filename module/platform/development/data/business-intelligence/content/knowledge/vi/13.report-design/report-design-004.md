# Bố trí tiêu đề, chỉ số, biểu đồ, bộ lọc và phần ghi chú

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế thứ tự đọc hợp lý cho một trang báo cáo BI: **tiêu đề và ngữ cảnh → chỉ số trọng tâm → biểu đồ giải thích → bộ lọc và chi tiết → ghi chú, nguồn dữ liệu**.
2. Viết tiêu đề, nhãn KPI, so sánh và đơn vị để người xem phân biệt **giá trị**, **tăng trưởng**, **mức đạt mục tiêu** và **chênh lệch so với mục tiêu**.
3. Chọn và bố trí biểu đồ phù hợp với câu hỏi kinh doanh; tránh đặt biểu đồ đẹp nhưng không hỗ trợ quyết định hoặc gây hiểu lầm.
4. Quy định phạm vi của bộ lọc, tương tác giữa các biểu đồ và cách thể hiện trạng thái lọc, dữ liệu trống, dữ liệu chưa cập nhật.
5. Soạn phần ghi chú đủ ngắn để đọc được nhưng đủ rõ về công thức, kỳ dữ liệu, nguồn, ngoại lệ và trách nhiệm; kiểm thử bố cục trên Excel, Power BI, Tableau hoặc Looker.

## 1. Xem trang báo cáo như một giao diện ra quyết định

Trong hệ thống **BUSINESS_INTELLIGENCE**, nhiệm vụ không dừng ở chuẩn hóa số liệu và tạo bảng điều khiển. Báo cáo phải giúp người dùng **phát hiện vấn đề, hiểu nguyên nhân khả dĩ và chọn hành động tiếp theo**. Một trang chứa đủ số nhưng bố trí không rõ vẫn có thể dẫn đến quyết định sai.

Ví dụ trưởng kinh doanh mở dashboard để trả lời:

- **Kết quả tháng này thế nào?** Doanh thu, lợi nhuận gộp và tỷ lệ đạt kế hoạch.
- **Có vấn đề ở đâu?** Cửa hàng nào kéo tổng xuống, xu hướng theo thời gian thay đổi ra sao?
- **Có thể tin vào số nào?** Dữ liệu đã chốt chưa, bộ lọc đang áp dụng là gì, hoàn trả được xử lý thế nào?
- **Cần làm gì tiếp?** Cửa hàng hoặc giai đoạn nào cần kiểm tra tồn kho, chính sách giá hay năng suất bán hàng?

Thứ tự thị giác nên đi từ **tổng quan đến nguyên nhân, từ kết luận đến bằng chứng**, thay vì ép người xem đọc mọi bảng dữ liệu. Tuy nhiên, không có một bố cục cố định cho mọi đối tượng: lãnh đạo xem KPI chiến lược theo tháng khác với nhân viên kho xem danh sách đơn cần xử lý trong ngày.

### 1.1. Chốt năm câu hỏi trước khi sắp xếp khối nội dung

| Câu hỏi | Quyết định thiết kế |
|---|---|
| **Ai xem?** | Trưởng vùng cần tổng và điểm bất thường; nhân viên vận hành có thể cần danh sách chi tiết trước |
| **Xem để quyết định gì?** | Nếu mục tiêu là đạt kế hoạch, đặt mức thực hiện so với mục tiêu gần KPI doanh thu |
| **Bao lâu xem một lần?** | Báo cáo họp tháng cần kỳ chốt và so sánh; báo cáo giờ cần giờ làm mới dễ thấy |
| **Đọc trên thiết bị nào?** | Màn hình lớn trong cuộc họp, laptop, điện thoại hoặc PDF in ra có thứ tự đọc khác nhau |
| **Độ chi tiết tới đâu?** | Trang tổng quan chỉ nêu nhóm cần chú ý; bảng/drill-through dành cho điều tra |

**Quy tắc thực hành:** mỗi khối trên báo cáo cần trả lời một câu hỏi. Nếu hai biểu đồ liên tiếp cùng thể hiện một thông điệp, cân nhắc thay một biểu đồ bằng thông tin mới hoặc không gian trống. Không dùng màu sắc, khung viền, tiêu đề phụ liên tục chỉ để lấp diện tích màn hình.

## 2. Bộ dữ liệu tình huống: một báo cáo doanh thu theo cửa hàng

Giả sử doanh nghiệp bán lẻ có **ba cửa hàng A, B, C**. Nhóm BI thiết kế trang **“Hiệu quả doanh thu tháng 08/2026”** để trưởng kinh doanh xem kết quả so với tháng trước và kế hoạch. Toàn bộ dữ liệu dưới đây là **giả định cho học tập**, không phải số của doanh nghiệp thật.

**Quy ước chung:**

- Tháng 07/2026 là kỳ đối chiếu, tháng 08/2026 là kỳ báo cáo; cùng phạm vi ba cửa hàng, tiền tệ **triệu VND**.
- Doanh thu là **doanh thu thuần đã ghi nhận theo ngày hạch toán**, đã phản ánh chiết khấu và hoàn trả hợp lệ theo quy tắc của ví dụ. Giá vốn khớp phạm vi hàng bán/hoàn tương ứng.
- Kế hoạch tháng 08 áp dụng cho đúng ba cửa hàng; không có chuyển đổi vùng, cửa hàng mới hoặc thay đổi đơn vị đo trong bộ dữ liệu.
- Dữ liệu tháng 08 đã được chốt đến **31/08/2026 23:59, múi giờ Asia/Ho_Chi_Minh**; bản báo cáo giả định được làm mới thành công lúc **01/09/2026 08:00 (UTC+7)**. Đây là các mốc minh họa, không được xem là lịch cập nhật của một hệ thống thật.

| Cửa hàng | Doanh thu tháng 07 | Doanh thu tháng 08 | Kế hoạch tháng 08 | Giá vốn tháng 08 |
|---|---:|---:|---:|---:|
| A | 120 | **138** | 130 | 96 |
| B | 90 | **81** | 100 | 60 |
| C | 60 | **75** | 70 | 54 |
| **Tổng** | **270** | **294** | **300** | **210** |

Các chỉ số tính được:

~~~text
Doanh thu thuần tháng 08     = 138 + 81 + 75 = 294 triệu VND
Doanh thu thuần tháng 07     = 120 + 90 + 60 = 270 triệu VND
Thay đổi so với tháng 07     = 294 - 270 = +24 triệu VND
Tăng trưởng tháng trước      = 24 / 270 * 100% = +8,89%

Kế hoạch tháng 08            = 130 + 100 + 70 = 300 triệu VND
Mức đạt kế hoạch             = 294 / 300 * 100% = 98,00%
Chênh lệch với kế hoạch      = 294 - 300 = -6 triệu VND

Lợi nhuận gộp tháng 08       = 294 - 210 = 84 triệu VND
Biên lợi nhuận gộp tháng 08  = 84 / 294 * 100% = 28,57%
~~~

Để so biên lợi nhuận với kỳ trước, giả sử giá vốn tháng 07 của A, B, C lần lượt là **84, 63, 42 triệu VND**. Tổng giá vốn tháng 07 là **189**, lợi nhuận gộp là **81**, biên gộp là **81/270 = 30,00%**. Vậy biên gộp tháng 08 giảm **1,43 điểm phần trăm** so với tháng 07 dù doanh thu tăng.

**Thông điệp cần giúp người xem nhận ra:** doanh thu tăng **8,89%** so với tháng trước nhưng **chưa đạt kế hoạch** (thiếu 6 triệu); cửa hàng **B** tạo ra mức thiếu kế hoạch lớn nhất. Báo cáo nên thể hiện đồng thời hai chiều này, tránh gắn nhãn chung “Tốt” chỉ vì tăng trưởng dương.

## 3. Thiết kế cấu trúc trang trước khi chọn biểu đồ

### 3.1. Một bố cục tham khảo trên màn hình rộng

~~~text
┌──────────────────────────────────────────────────────────────────────────┐
│ HIỆU QUẢ DOANH THU THÁNG 08/2026                      Chốt: 31/08 23:59 │
│ Ba cửa hàng A–C · Đơn vị: triệu VND                Làm mới: 01/09 08:00│
├──────────────────────────────────────────────────────────────────────────┤
│ Bộ lọc: [Tháng: 08/2026] [Cửa hàng: Tất cả] [Đặt lại]  [Xuất báo cáo]  │
│ Phạm vi đang xem: 08/2026 · A, B, C · so với 07/2026 / kế hoạch tháng   │
├──────────────────────────────────────────────────────────────────────────┤
│ [Doanh thu 294] [Đạt KH 98%] [LN gộp 84] [Biên gộp 28,57%]             │
│ [+8,89% so T07]  [-6 so KH]      [Doanh thu − GV]  [−1,43 đ.% so T07] │
├──────────────────────────────────────────────────────────────────────────┤
│ CHÊNH LỆCH KẾ HOẠCH THEO CỬA HÀNG │ XU HƯỚNG DOANH THU THEO TUẦN         │
│ A  +8, B  −19, C  +5             │ 01–07, 08–14, ... 29–31/08          │
│ Biểu đồ thanh lệch chuẩn 0         │ Biểu đồ cột/đường; chú ý tuần 3 ngày │
├──────────────────────────────────────────────────────────────────────────┤
│ BẢNG CHI TIẾT: Cửa hàng | Tháng trước | Thực tế | Kế hoạch | Chênh lệch│
├──────────────────────────────────────────────────────────────────────────┤
│ Ghi chú định nghĩa KPI · Nguồn dữ liệu · Quy tắc hoàn trả · Lịch cập nhật│
└──────────────────────────────────────────────────────────────────────────┘
~~~

Đây là **wireframe (phác thảo cấu trúc)**, không phải tỷ lệ kích thước thực tế. Có thể thay đổi thứ tự nếu mục đích chính là xử lý danh sách tác nghiệp hoặc kiểm tra lỗi dữ liệu. Dù bố trí thế nào, nên bảo đảm:

1. **Ngữ cảnh ở đầu:** người xem biết tên báo cáo, kỳ, phạm vi, đơn vị và độ mới trước khi đánh giá con số.
2. **KPI nổi bật ngay sau đó:** trình bày kết quả quan trọng, có so sánh phù hợp để tránh “một số đứng một mình”.
3. **Biểu đồ giải thích dưới KPI:** sau khi biết tổng chưa đạt, người xem tìm cửa hàng gây chênh lệch và biến động theo thời gian.
4. **Bảng phục vụ đối soát:** có thể xem các con số cụ thể, mở sâu tới chi tiết khi có quyền.
5. **Ghi chú và nguồn không biến mất:** có nơi đọc lại định nghĩa, thời điểm chốt, ngoại lệ; thông tin quan trọng như dữ liệu chưa chốt phải nổi bật hơn một chú thích cuối trang.

### 3.2. Phân cấp thị giác và khoảng trắng

**Phân cấp thị giác** giúp mắt nhận ra độ ưu tiên: tiêu đề trang lớn hơn tiêu đề biểu đồ; nhãn KPI rõ hơn nhãn phụ; giá trị chính nổi hơn so sánh bổ trợ. Không nên cho tất cả thẻ và biểu đồ cùng màu nổi, cùng kích thước chữ đậm.

Gợi ý vận dụng:

- Giữ lưới căn hàng/cột nhất quán; các KPI cùng loại có cách trình bày giống nhau.
- Chừa khoảng cách giữa khu vực lọc, chỉ số, biểu đồ và ghi chú để người xem phân biệt vai trò.
- Chọn tối đa vài KPI chủ đạo trên một trang tổng quan; nếu nhiều hơn, nhóm theo mục tiêu rõ ràng hoặc sang trang chi tiết. Số lượng thẻ phù hợp tùy độ phân giải và nội dung.
- Cho biểu đồ quan trọng đủ diện tích đọc nhãn trục và phân biệt nhóm, thay vì nhồi nhiều visual nhỏ.
- Dùng khoảng trắng có chủ đích. Không cần vẽ khung quanh mọi phần tử để tạo cảm giác “đầy đủ”.

Tránh chỉ dựa vào thói quen người dùng đọc từ trái sang phải: người dùng có nhu cầu truy cập khác nhau, giao diện di động và bản in có thứ tự riêng. Thứ tự đọc của thành phần khi điều hướng bằng bàn phím hoặc trình đọc màn hình cũng cần được kiểm tra.

## 4. Bố trí và viết tiêu đề

Tiêu đề là **câu trả lời ngắn cho “tôi đang xem cái gì?”**, không phải tên dự án nội bộ hoặc một câu chung chung.

| Mức tiêu đề | Ví dụ rõ | Ví dụ kém rõ |
|---|---|---|
| **Trang báo cáo** | “Hiệu quả doanh thu thuần — tháng 08/2026” | “Dashboard 01” |
| **Mô tả phạm vi** | “Ba cửa hàng A–C · Đơn vị: triệu VND · Theo ngày hạch toán” | “Kết quả mới nhất” |
| **Khối KPI** | “Doanh thu thuần”, “Mức đạt kế hoạch”, “Biên lợi nhuận gộp” | “Tổng”, “%”, “Performance” |
| **Biểu đồ** | “Chênh lệch doanh thu thực tế so với kế hoạch theo cửa hàng” | “Biểu đồ 1” |
| **Bảng** | “Chi tiết doanh thu tháng 08 theo cửa hàng” | “Dữ liệu” |

### 4.1. Tiêu đề động phải phản ánh lựa chọn thật

Nếu người dùng lọc cửa hàng B, tiêu đề phụ nên trở thành **“Tháng 08/2026 · Cửa hàng B · triệu VND”**, thay vì tiếp tục ghi “Toàn công ty”. Nếu chọn nhiều cửa hàng, có thể hiển thị **“2/3 cửa hàng được chọn”** cùng danh sách trong phần bộ lọc; không ghép một chuỗi quá dài làm vỡ bố cục.

Cụm “hôm nay”, “tháng này” hay “mới nhất” có thể gây hiểu lầm khi báo cáo chậm làm mới hoặc được xuất ra PDF để xem lại. Hãy hiển thị **kỳ tuyệt đối** và **mốc làm mới cụ thể**; khi dùng kỳ tương đối, cần định nghĩa theo ngày của người xem hay ngày dữ liệu đã chốt.

### 4.2. Những thông tin nên xuất hiện ở vùng tiêu đề

- **Tên chủ đề và mục đích:** hiệu quả doanh thu, điều phối tồn kho, theo dõi chất lượng dịch vụ...
- **Kỳ và cơ sở thời gian:** 08/2026, ngày hạch toán, múi giờ nếu cần.
- **Đơn vị và tiền tệ:** triệu VND, %, đơn, sản phẩm; không viết “triệu” ở tiêu đề rồi hiển thị số theo nghìn.
- **Phạm vi truy cập và lọc:** cửa hàng, vùng, kênh được chọn; phân biệt quyền xem giới hạn với bộ lọc do người dùng tự chọn.
- **Tình trạng dữ liệu:** đã chốt, tạm tính, đang làm mới, lỗi làm mới hoặc chưa đủ nguồn; trạng thái này cần dựa trên thực tế vận hành.

**Không đưa toàn bộ từ điển KPI vào vùng tiêu đề.** Chỉ hiển thị điều quan trọng để hiểu trang, còn định nghĩa đầy đủ và nguồn nên liên kết đến phần ghi chú có thể truy cập được.

## 5. Bố trí thẻ KPI: giá trị, so sánh và bối cảnh

Thẻ KPI tốt phải giúp người xem nhận ra **giá trị**, **đơn vị**, **kỳ**, **mốc so sánh** và **chiều tốt/xấu theo nghiệp vụ**.

| Thẻ | Dòng chính | Dòng so sánh nên hiển thị | Điều cần tránh |
|---|---|---|---|
| Doanh thu thuần | **294 triệu VND** | **+24 triệu (+8,89%)** so tháng 07 | Chỉ hiển thị “+8,89%” nhưng không rõ so với gì |
| Đạt kế hoạch | **98,00%** | Thiếu **6 triệu VND** so kế hoạch 300 | Gọi “98% tăng trưởng” |
| Lợi nhuận gộp | **84 triệu VND** | Doanh thu 294 − giá vốn 210 | Nhầm lợi nhuận gộp với lợi nhuận sau mọi chi phí |
| Biên lợi nhuận gộp | **28,57%** | **−1,43 điểm %** so tháng 07 | Ghi “−1,43%” khi thực tế là chênh giữa hai tỷ lệ |

### 5.1. So sánh nào cần nằm sát KPI?

Chỉ số không có mốc so sánh thường khó đánh giá. Chọn **một so sánh chính** phù hợp quyết định: so kế hoạch nếu họp điều hành kế hoạch, so cùng kỳ nếu có mùa vụ, so kỳ trước khi muốn phát hiện biến động ngắn hạn. Có thể hiển thị so sánh thứ hai nhưng phải ghi nhãn rõ; không biến mỗi thẻ thành một bảng nhiều dòng.

Ví dụ trong tình huống này:

- **Doanh thu tăng so tháng trước** nhưng **thiếu kế hoạch**: hai tín hiệu trái chiều cần hiện đồng thời.
- **Biên gộp giảm** dù lợi nhuận gộp tuyệt đối tăng từ 81 lên 84 triệu: nếu chỉ hiển thị lợi nhuận +3, người xem sẽ bỏ lỡ thay đổi về cơ cấu/giá vốn.
- Một tỷ lệ thay đổi từ 30,00% xuống 28,57% là giảm **1,43 điểm phần trăm**, không phải giảm 1,43% tương đối.

### 5.2. Quy tắc trình bày số và trạng thái

1. **Dùng đơn vị thống nhất:** “294 triệu VND” dễ đối chiếu hơn “294M” khi nhóm người dùng không thống nhất ký hiệu. Cung cấp định dạng chi tiết ở tooltip hoặc bảng nếu cần.
2. **Làm tròn nhất quán:** tiền triệu có thể hiển thị một chữ số hoặc số nguyên tùy nhu cầu; tỷ lệ thường hai chữ số. Công thức và đối soát dùng **giá trị chưa làm tròn**.
3. **Không biến dấu thành ý nghĩa:** tăng doanh thu thường tích cực nhưng tăng tỷ lệ lỗi không tích cực; màu tốt/xấu cần theo định nghĩa từng KPI.
4. **Không chỉ dùng màu:** kết hợp dấu **+ / −**, mũi tên khi thích hợp, nhãn “Vượt/Thiếu kế hoạch” và số cụ thể; bảo đảm người không phân biệt được màu vẫn hiểu.
5. **Phân biệt 0 và chưa xác định:** khi kế hoạch bằng 0, `thực tế/kế hoạch` không xác định; hiển thị “Không có kế hoạch” thay vì 0% hoặc vô hạn. Dữ liệu chưa nạp, NULL và kết quả thực bằng 0 không được gộp làm một trạng thái.
6. **Nêu phạm vi bộ lọc:** thẻ doanh thu “B = 81 triệu” cần dùng cùng tập cửa hàng/kỳ với kế hoạch “B = 100 triệu”, không chia 81 cho mục tiêu toàn công ty 300.

### 5.3. Không dùng thẻ KPI để giấu chất lượng dữ liệu

KPI “294” không nên xuất hiện như con số đã chốt nếu dữ liệu còn thiếu một cửa hàng. Nếu kỳ chưa hoàn tất, nên hiển thị rõ **“Tạm tính đến 15/08”** hoặc cảnh báo chậm cập nhật và quy tắc so sánh. Cảnh báo sai nguồn hoặc làm mới thất bại thuộc **trạng thái chất lượng và vận hành**, không nên chỉ đặt trong chú thích nhỏ cuối trang.

## 6. Bố trí biểu đồ: chọn theo câu hỏi, không chọn theo hiệu ứng

Biểu đồ nên đặt ngay sau thẻ KPI để trả lời **“sự thay đổi đến từ đâu?”** và **“đang diễn ra như thế nào?”**.

| Câu hỏi | Hình thức phù hợp | Vì sao | Cảnh giác |
|---|---|---|---|
| Cửa hàng nào vượt/thiếu kế hoạch? | **Thanh ngang chênh lệch**, có trục 0, hoặc bullet chart | So sánh trực tiếp giá trị dương/âm; dễ xếp hạng | Không đánh đồng % đạt mục tiêu và tiền chênh lệch |
| Doanh thu biến động ra sao theo thời gian? | **Đường** hoặc **cột theo kỳ** | Cho thấy xu hướng và điểm bất thường | Kỳ có số ngày khác nhau hoặc dữ liệu chưa chốt |
| Tỷ trọng doanh thu giữa A, B, C? | **Thanh ngang**, **100% stacked bar** nếu cần cơ cấu | Dễ so độ lớn/tỷ lệ giữa các nhóm | Tránh dùng quá nhiều lát hình tròn hoặc tỷ lệ không cùng mẫu số |
| Nhóm nào tạo ra mức tăng từ kỳ trước? | **Waterfall chênh lệch giá trị** | Thể hiện các phần đóng góp dương/âm về tổng | Tổng cuối phải khớp KPI; giữ cả đóng góp âm |
| Cần kiểm tra các con số chính xác? | **Bảng có định dạng điều kiện vừa đủ** | Hỗ trợ đối soát, tra mã và sắp xếp | Đừng thay toàn bộ dashboard bằng một bảng tràn trang |
| Mối quan hệ giữa hai đại lượng? | **Scatter plot** khi có nhiều quan sát và đơn vị rõ | Khơi gợi giả thuyết về tương quan | Không suy nhân quả chỉ từ tương quan |

### 6.1. Biểu đồ ưu tiên: chênh lệch so với kế hoạch

Trên dữ liệu tháng 08:

| Cửa hàng | Thực tế | Kế hoạch | Chênh lệch (triệu VND) | Mức đạt kế hoạch |
|---|---:|---:|---:|---:|
| A | 138 | 130 | **+8** | **106,15%** |
| B | 81 | 100 | **−19** | **81,00%** |
| C | 75 | 70 | **+5** | **107,14%** |
| **Tổng** | **294** | **300** | **−6** | **98,00%** |

Một biểu đồ thanh chênh lệch có **đường gốc 0** và các nhãn **+8, −19, +5** giúp nhận ra ngay **B thiếu 19 triệu**; A và C bù được 13 triệu, nên toàn công ty còn thiếu 6 triệu. Đây là **thông tin ưu tiên hành động** hơn việc chỉ nhìn ba thanh doanh thu thực tế.

Nên đặt tiêu đề **“Chênh lệch doanh thu với kế hoạch tháng 08 theo cửa hàng (triệu VND)”**. Khi dùng màu, đặt sắc thái trung tính/nhấn theo dấu và ghi số trên thanh; không thể hiện âm bằng thanh bắt đầu từ 0 kéo về bên phải mà thiếu dấu. Với biểu đồ cột/thanh dùng độ dài để so số lượng, trục giá trị thông thường nên bắt đầu từ 0; nếu có ngoại lệ phải biểu thị rõ để tránh phóng đại khác biệt.

### 6.2. Biểu đồ thứ hai: diễn biến trong tháng

Để minh họa cách chia khoảng thời gian, giả sử doanh thu tháng 08 được tổng hợp theo năm nhóm ngày:

| Khoảng ngày trong tháng 08 | A | B | C | Tổng (triệu VND) |
|---|---:|---:|---:|---:|
| 01–07 (7 ngày) | 30 | 19 | 15 | **64** |
| 08–14 (7 ngày) | 31 | 20 | 17 | **68** |
| 15–21 (7 ngày) | 32 | 17 | 18 | **67** |
| 22–28 (7 ngày) | 35 | 18 | 20 | **73** |
| 29–31 (3 ngày) | 10 | 7 | 5 | **22** |
| **Tổng** | **138** | **81** | **75** | **294** |

Biểu đồ cột cho thấy khối lượng doanh thu theo khoảng ngày. Nhưng **không kết luận 29–31 là một “tuần kém”** chỉ từ doanh thu 22 triệu, vì nhóm cuối chỉ có **3 ngày**. Có thể chú thích số ngày, so doanh thu bình quân/ngày trong từng khoảng, hoặc sử dụng chuỗi theo **ngày đầy đủ** khi muốn đánh giá xu hướng công bằng.

Trong số liệu mẫu, bình quân/ngày của khoảng 01–07 là **64/7 ≈ 9,14 triệu**, còn khoảng 29–31 là **22/3 ≈ 7,33 triệu**; cả chênh lệch này cũng chỉ là tín hiệu mô tả, cần xem ngày trong tuần, chương trình bán và ngữ cảnh trước khi suy nguyên nhân.

### 6.3. Sắp xếp biểu đồ và các nhãn để dễ đọc

- **Đặt biểu đồ quan trọng trước:** chênh lệch kế hoạch nằm gần KPI đạt kế hoạch; diễn biến thời gian có thể đặt kế bên hoặc bên dưới.
- **Đặt tiêu đề dưới dạng câu hỏi/nội dung cụ thể:** “Cửa hàng nào thiếu kế hoạch?” rõ hơn “Actual vs Target”.
- **Sắp xếp thanh có chủ đích:** xếp theo chênh lệch nếu muốn ưu tiên xử lý, hoặc theo thứ tự vùng/cửa hàng nếu người dùng cần giữ bản đồ tổ chức ổn định; thông báo quy tắc sắp xếp.
- **Ghi đơn vị trên trục hoặc tiêu đề:** “triệu VND”, “đơn”, “%”; tránh trộn đơn vị trong cùng trục khi không có chú giải rõ.
- **Giữ nhãn và tương phản:** không dùng quá nhiều họa tiết, gradient, hiệu ứng 3D; đọc được số khi không rê chuột.
- **Bổ sung bảng chi tiết:** tooltip hữu ích nhưng không phải cách duy nhất để đọc chính xác số liệu; trên thiết bị cảm ứng hoặc bản in không có thao tác hover.

## 7. Bố trí bộ lọc và quy tắc tương tác

Bộ lọc không phải phần trang trí. Nó quyết định **tập dữ liệu mà mỗi KPI và biểu đồ đang mô tả**.

### 7.1. Bộ lọc đặt ở đâu?

Với trang tổng quan ở ví dụ, hai lựa chọn chính là **tháng** và **cửa hàng**. Nên đặt chúng ở **hàng ngay dưới tiêu đề** hoặc vùng cố định dễ thấy ở cạnh trang trên màn hình rộng. Không nên để bộ lọc thời gian quan trọng trong một panel ẩn mà tiêu đề vẫn ghi kỳ cũ.

| Bộ lọc | Giá trị mặc định | Phạm vi kỳ vọng | Cách hiển thị |
|---|---|---|---|
| **Tháng báo cáo** | 08/2026 | KPI, biểu đồ, bảng; KPI so kỳ trước và kế hoạch tự đổi theo tháng đang chọn | Hiện rõ tháng và kỳ so sánh |
| **Cửa hàng** | Tất cả A, B, C | Tất cả thành phần số liệu trên trang, trừ visual được ghi rõ phạm vi khác | Hiện “Tất cả” hoặc danh sách cửa hàng |
| **Đặt lại bộ lọc** | Trở về mặc định đã công bố | Khôi phục toàn bộ bộ lọc người dùng có thể đổi trên trang | Điều khiển đặt lại và trạng thái sau đặt lại rõ ràng |

Không tạo slicer “Kênh bán”, “Loại khách” hay “Nhóm sản phẩm” nếu mô hình hoặc dữ liệu tổng hợp hiện tại **chưa có chiều đó**. Bộ lọc trông hoạt động nhưng không ảnh hưởng một số KPI gây hiểu lầm. Nếu cần chiều phân tích mới, phải thiết kế dữ liệu/mô hình đáp ứng trước.

### 7.2. Làm rõ phạm vi bộ lọc

Phân biệt ba nhóm tác động:

1. **Bộ lọc toàn báo cáo/trang:** ví dụ cửa hàng B; các KPI doanh thu, lợi nhuận, mục tiêu và biểu đồ đều cần dùng phạm vi B.
2. **Bộ lọc riêng visual:** ví dụ biểu đồ “5 cửa hàng thiếu kế hoạch nhiều nhất”; cần ghi rõ đây là **top 5**, không phải toàn bộ cửa hàng.
3. **Bộ lọc trong công thức:** ví dụ tỷ trọng cửa hàng trên tổng toàn công ty có thể cố ý bỏ bộ lọc cửa hàng ở **mẫu số**; nhãn phải nói rõ “trong tổng toàn công ty” thay vì một tỷ lệ mơ hồ.

Bộ lọc từ thao tác chọn thanh trên biểu đồ (**cross-filter/cross-highlight**) cũng cần được thiết kế có chủ đích. Khi chọn thanh B, hệ thống có thể:

- Lọc các KPI và biểu đồ còn lại về B.
- Chỉ tô nổi bật B nhưng vẫn hiển thị tổng các cửa hàng.
- Không tác động lên một số visual.

Ba hành vi này **không giống nhau**. Nếu người dùng kỳ vọng số KPI thay đổi nhưng phần mềm chỉ tô sáng, cần mô tả tương tác hoặc thay cấu hình. Nên hiển thị **“Đang chọn: B”**, có cách bỏ chọn, và kiểm tra khả năng tương tác bằng bàn phím khi công cụ hỗ trợ.

### 7.3. Kiểm tra tình huống lọc B

Khi lọc chỉ **cửa hàng B** trong tháng 08, mọi số phải được tính lại trên cùng tập dữ liệu:

~~~text
Doanh thu tháng 08 - B          = 81 triệu VND
Doanh thu tháng 07 - B          = 90 triệu VND
Tăng trưởng B                   = (81-90)/90 = -10,00%
Kế hoạch tháng 08 - B           = 100 triệu VND
Mức đạt kế hoạch B              = 81/100 = 81,00%
Chênh lệch kế hoạch B           = 81-100 = -19 triệu VND
Lợi nhuận gộp B                 = 81-60 = 21 triệu VND
Biên lợi nhuận gộp B            = 21/81 ≈ 25,93%
~~~

Nếu sau khi chọn B, thẻ doanh thu hiển thị **81** nhưng thẻ đạt kế hoạch lại hiển thị **27% (= 81/300)**, đó là lỗi **không đồng nhất phạm vi** giữa tử số và mẫu số. Nếu đồ thị xu hướng chỉ đổi B nhưng tiêu đề vẫn ghi “Toàn công ty”, đó là lỗi **diễn đạt ngữ cảnh**, ngay cả khi phép tính số học đúng.

### 7.4. Lọc khác với phân quyền

Slicer cửa hàng không phải cơ chế bảo mật. Nếu trưởng cửa hàng chỉ được xem dữ liệu B, cần cấu hình **quyền truy cập theo dữ liệu (row-level security hoặc tương đương)** ở tầng phù hợp; không chỉ ẩn lựa chọn A và C trên giao diện. Khi xuất Excel/PDF, drill-through hoặc truy vấn qua đường khác, quyền đó vẫn phải được kiểm thử.

## 8. Phần ghi chú: ngắn, tìm được và đủ để kiểm tra

Ghi chú giải thích **định nghĩa và giới hạn** của một con số. Nó khác với tiêu đề hay phân tích kết luận. Không nên giấu quy tắc nghiệp vụ quan trọng trong tooltip chỉ hiện khi rê chuột.

### 8.1. Nên đặt ghi chú thành hai lớp

**Lớp ngắn, luôn nhìn thấy:** ngay gần tiêu đề và KPI, thể hiện đơn vị, kỳ so sánh, giờ chốt/làm mới, trạng thái dữ liệu. Ví dụ:

> Đơn vị: triệu VND · Doanh thu thuần theo ngày hạch toán · So với 07/2026 · Dữ liệu tháng 08 đã chốt 31/08/2026 23:59 (UTC+7) · Làm mới 01/09/2026 08:00.

**Lớp giải thích chi tiết:** ở cuối trang hoặc mục “Định nghĩa và nguồn dữ liệu” có thể mở, nhưng vẫn đọc được bằng bàn phím và hiện trong tài liệu xuất khi cần:

| Trường ghi chú | Ví dụ trong báo cáo |
|---|---|
| **Định nghĩa doanh thu** | Tổng doanh thu thuần của sự kiện hợp lệ đã ghi nhận theo ngày hạch toán; đã phản ánh chiết khấu và hoàn trả theo quy tắc mẫu |
| **Định nghĩa kế hoạch** | Kế hoạch theo cùng kỳ, cùng cửa hàng; mức đạt = doanh thu thực tế / kế hoạch, khi kế hoạch khác 0 |
| **Biên lợi nhuận gộp** | (Doanh thu thuần − giá vốn) / doanh thu thuần; chưa trừ chi phí vận hành khác |
| **Kỳ và múi giờ** | 01–31/08/2026; Asia/Ho_Chi_Minh (UTC+7) |
| **Ngày dữ liệu đã chốt** | 31/08/2026 23:59; quy tắc dữ liệu đến muộn và điều chỉnh sau chốt phải theo chính sách được phê duyệt |
| **Lần làm mới** | 01/09/2026 08:00 (giả định); nếu job thất bại phải hiển thị lần thành công cuối và cảnh báo |
| **Nguồn dữ liệu** | Mô hình doanh thu bán hàng, kế hoạch và giá vốn đã đối soát; khi triển khai phải ghi tên nguồn/mart và người sở hữu thực tế |
| **Phạm vi** | Ba cửa hàng A, B, C; không có cửa hàng mới hoặc điều chỉnh phân loại trong ví dụ |
| **Hạn chế** | Chênh lệch kế hoạch không chứng minh nguyên nhân; cần xem thêm đơn hàng, tồn kho, khuyến mại và giá vốn |

### 8.2. Ghi chú phải theo ngữ cảnh khi bộ lọc đổi

Một dòng “Nguồn dữ liệu cập nhật đến 31/08” có thể đúng với tháng 08 nhưng **không đủ** nếu người dùng chuyển sang kỳ chưa chốt. Nếu chọn tháng 07, ghi chú “so với tháng 07” phải đổi sang tháng 06 hoặc trạng thái “không có kỳ đối chiếu” theo mô hình. Nếu chọn chỉ B, phần ghi chú “3 cửa hàng” cần cập nhật hoặc được ghi rõ là **phạm vi toàn bộ dữ liệu**, không phải phạm vi đang xem.

**Quy tắc quan trọng:** điều gì là **định nghĩa cố định của KPI** thì giữ nhất quán; điều gì là **trạng thái theo bộ lọc, kỳ và lần chạy** thì cập nhật động.

### 8.3. Phân biệt ghi chú nghiệp vụ và cảnh báo hệ thống

| Tình huống | Cách thể hiện |
|---|---|
| Công thức biên gộp cần giải thích | Ghi chú định nghĩa/tooltip có thể truy cập |
| Tháng cuối đang tạm tính | Thông báo gần tiêu đề/thẻ, không chỉ chú thích dưới cùng |
| Thiếu dữ liệu cửa hàng B | Cảnh báo chất lượng nổi bật; không công bố KPI như đã chốt nếu chưa đủ |
| Pipeline làm mới thất bại | Hiển thị thời gian làm mới thành công cuối và trạng thái lỗi |
| Một visual cố tình lọc Top 5 | Ghi ngay ở tiêu đề/nhãn của visual |
| Nguồn chứa dữ liệu cá nhân | Ghi phạm vi quyền, không đưa mã khách hay thông tin nhạy cảm vào ghi chú công khai |

Nếu một cảnh báo có thể thay đổi quyết định ngay lập tức, nó cần vị trí **dễ thấy ngay**, không được xem như chú thích pháp lý ở chân trang.

## 9. Khả năng truy cập, tính nhất quán và thiết bị nhỏ

### 9.1. Thiết kế cho người không thể dựa vào màu hoặc thao tác chuột

- Dùng **nhãn có nghĩa** và **giá trị trực tiếp** cho thanh/cột quan trọng. Màu chỉ là một tín hiệu bổ sung.
- Duy trì tương phản đủ để đọc chữ, đường trục và vùng tương tác; kiểm tra màu trong chế độ tương phản cao hoặc in trắng đen.
- Chọn kích cỡ chữ và mật độ hợp lý để nhìn được trên màn hình người dùng thật; nếu phải thu nhỏ đến mức không đọc được, hãy giảm số visual hoặc chia trang.
- Bảo đảm tên biểu đồ, nhãn trục, đơn vị và bảng chi tiết có thể được diễn giải không phụ thuộc hoàn toàn vào tooltip hoặc đồ họa 3D.
- Khi nền tảng hỗ trợ, kiểm tra **thứ tự điều hướng bàn phím**, tên đọc bởi công cụ hỗ trợ, trạng thái chọn của bộ lọc và khả năng mở ghi chú không cần chuột.
- Không dùng biểu tượng “mũi tên lên” cho mọi KPI tăng: với tỷ lệ hoàn, tỷ lệ lỗi, tăng là tín hiệu cần thận trọng, không mặc nhiên tích cực.

### 9.2. Bố cục responsive: cùng câu chuyện, khác cách xếp

Ở màn hình lớn, có thể xếp 4 KPI trên một hàng và 2 biểu đồ cạnh nhau. Trên điện thoại, nên **xếp thành một cột**, ưu tiên:

~~~text
[Tiêu đề + kỳ + trạng thái dữ liệu]
[Bộ lọc chính / nút hiển thị bộ lọc]
[Doanh thu + mức đạt kế hoạch]
[Lợi nhuận + biên gộp]
[Biểu đồ chênh lệch kế hoạch]
[Xu hướng]
[Bảng chi tiết dạng cuộn ngang hoặc mở rộng]
[Ghi chú và nguồn dữ liệu]
~~~

Không ép một bảng 10 cột vào màn hình nhỏ rồi khiến nhãn cắt mất nội dung. Tùy công cụ, dùng chế độ mobile layout, bảng cuộn hợp lý hoặc trang drill-down riêng. Tuy nhiên, không được **bỏ cảnh báo chưa chốt** ở giao diện di động trong khi vẫn hiện thẻ KPI.

### 9.3. Bản in, PDF và ảnh chụp

Ảnh chụp hoặc PDF không giữ được slicer động. Vì vậy, bản xuất cần thể hiện **giá trị bộ lọc đã dùng**, **kỳ và mốc làm mới**, **đơn vị**, **nguồn**, **giải thích cảnh báo** và ngày xuất nếu có. Kiểm tra ngắt trang, nhãn bị cắt và số liệu không còn hiển thị do biểu đồ dựa vào hover.

## 10. Thực thi trên Excel, Power BI, Tableau và Looker

Nguyên tắc bố trí giống nhau, nhưng vị trí cấu hình và khả năng tương tác khác nhau.

| Công cụ | Cách áp dụng thực hành | Điểm cần kiểm tra |
|---|---|---|
| **Excel / PivotTable / Power Query** | Tạo khu vực tiêu đề cố định, ô KPI có công thức/định dạng nhất quán, PivotChart và slicer, sheet định nghĩa số liệu hoặc phần ghi chú rõ | Slicer đã kết nối đúng các PivotTable chưa; bộ lọc khác nhau có làm KPI và biểu đồ lệch nhau không; người dùng có sửa nhầm ô công thức? |
| **Power BI** | Thiết kế report page với KPI card, chart, slicer; quản lý page/report/visual filters, edit interactions, measure DAX, tooltip và mobile layout | Cross-filter hay cross-highlight? Measure kế hoạch giữ cùng ngữ cảnh với thực tế? RLS và thời gian refresh hiển thị đúng không? |
| **Tableau** | Tổ chức dashboard/container, KPI worksheet, filter controls, filter actions, tooltip, bố cục thiết bị | Filter áp dụng cho worksheet nào? Tương tác highlight khác với filter thế nào? Mẫu số LOD/calculated field có giữ ngữ cảnh cần thiết không? |
| **Looker** | Sắp xếp dashboard tiles, đặt dashboard filters, mô tả metric trong model/Explore, bố trí bảng và biểu đồ | Dashboard filter đã ánh xạ đến từng tile chưa; các tile có khác Explore hoặc mẫu số/filter không; kết quả export có thể kiểm tra được không? |

Đừng chỉ sao chép hình thức giữa các công cụ. Ví dụ **thẻ trong Excel gắn công thức tính trực tiếp**, còn Power BI có thể dùng measure tính lại theo filter context; Tableau/Looker có cơ chế xử lý tổng và filter riêng. Bộ kiểm thử số liệu và trạng thái tương tác mới là tiêu chuẩn chung.

### 10.1. Mẫu đặc tả một trang báo cáo

Trước khi dựng giao diện, có thể ghi rõ:

| ID | Thành phần | Câu hỏi trả lời | Nguồn/measure | Phạm vi lọc | Tiêu chí nghiệm thu |
|---|---|---|---|---|---|
| UI-01 | Tiêu đề và ngữ cảnh | Đang xem kỳ và phạm vi nào? | Kỳ/chọn cửa hàng/trạng thái refresh | Theo lựa chọn hiện hành | Hiện 08/2026, A–C, giờ chốt |
| UI-02 | Thẻ doanh thu thuần | Kết quả thực hiện? | `net_revenue` | Kỳ + cửa hàng | Tổng **294**; lọc B **81** |
| UI-03 | Thẻ đạt kế hoạch | Đạt bao nhiêu so kế hoạch? | `actual / target` | Cùng kỳ + cửa hàng cho tử/mẫu | Tổng **98%**; lọc B **81%** |
| UI-04 | Thẻ biên gộp | Sinh lời gộp thế nào? | `(revenue-cogs)/revenue` | Cùng kỳ + cửa hàng | Tổng **28,57%**; lọc B **25,93%** |
| UI-05 | Biểu đồ chênh kế hoạch | Cửa hàng nào cần chú ý? | `actual-target` | Kỳ + cửa hàng | A +8, B −19, C +5 |
| UI-06 | Biểu đồ theo khoảng ngày | Doanh thu diễn biến ra sao? | Doanh thu từng khoảng | Kỳ + cửa hàng | Tổng các khoảng tháng 08 = **294** |
| UI-07 | Bảng chi tiết | Có thể đối soát không? | Mart doanh thu/kế hoạch/giá vốn | Cùng phạm vi | Tổng theo cửa hàng khớp KPI |
| UI-08 | Chú thích và nguồn | Con số có thể tin/cập nhật đến đâu? | Metadata KPI, nguồn và log tải | Định nghĩa + trạng thái động | Có quy tắc hoàn và mốc refresh |

Khi đổi bộ lọc, không chỉ kiểm tra thẻ doanh thu: mục tiêu, giá vốn, bảng chi tiết và ghi chú phải thay đổi **đồng nhất**. Nếu một tile được thiết kế cố ý không lọc theo cửa hàng (ví dụ “Tổng công ty làm mốc”), nhãn của tile phải nói rõ sự khác biệt.

## 11. Bộ kiểm tra nghiệm thu và lỗi thiết kế thường gặp

### 11.1. Bảng kiểm trước khi công bố

| Kiểm tra | Kết quả cần đạt |
|---|---|
| **Tiêu đề** | Có chủ đề, kỳ, phạm vi, đơn vị; không hiển thị nhãn cũ sau khi chọn cửa hàng |
| **Độ mới** | Có ngày chốt, lần làm mới cuối và trạng thái dữ liệu; khi lỗi refresh có cảnh báo |
| **KPI** | Tổng tháng 08 = **294**, kế hoạch **300**, đạt **98,00%**, lợi nhuận gộp **84**, biên gộp **28,57%** |
| **So sánh** | Tháng 07 = **270**, tăng **24 triệu (+8,89%)**; biên gộp giảm **1,43 điểm %** |
| **Biểu đồ cửa hàng** | A **+8**, B **−19**, C **+5**, tổng **−6 triệu** |
| **Biểu đồ thời gian** | 64 + 68 + 67 + 73 + 22 = **294**; nhóm 29–31 được ghi rõ là 3 ngày |
| **Bộ lọc B** | Thẻ doanh thu **81**, tăng trưởng **−10,00%**, đạt KH **81%**, biên gộp **25,93%** |
| **Tương tác** | Khi chọn thanh B, người dùng biết các visual nào lọc/tô sáng và cách đặt lại |
| **Bảng chi tiết** | Tổng theo cửa hàng khớp các KPI; có thể đọc số chính xác khi không hover |
| **Ghi chú** | Có định nghĩa nguồn, kỳ, xử lý hoàn, giới hạn và thông tin làm mới |
| **Truy cập** | Không dựa riêng vào màu; phím/đọc màn hình, bản mobile/bản xuất có ngữ cảnh |
| **Bảo mật** | Người được quyền xem B không thể truy xuất A/C qua slicer, drill hoặc export |

### 11.2. Các lỗi thiết kế cần tránh

1. **Tiêu đề chung chung:** “Dashboard bán hàng” không cho biết kỳ, phạm vi hoặc mục đích. Sửa thành tiêu đề có câu hỏi và mốc thời gian.
2. **Quá nhiều thẻ cùng mức ưu tiên:** người xem không biết KPI nào cần chú ý. Nhóm thẻ theo mục tiêu và hạn chế nhiễu.
3. **KPI có màu “tốt” chỉ vì tăng:** tăng trưởng dương có thể đồng thời thiếu kế hoạch hoặc biên giảm. Cần hiển thị ngưỡng và mốc so sánh.
4. **Biểu đồ sai câu hỏi:** pie nhiều lát để tìm mức chênh kế hoạch khó so sánh hơn thanh âm/dương.
5. **Trục không minh bạch:** trục cột bị cắt có thể phóng đại chênh lệch; bắt đầu từ 0 cho biểu đồ độ dài khi so giá trị là nguyên tắc an toàn thường dùng.
6. **Bộ lọc áp dụng không đồng nhất:** thẻ doanh thu lọc B, kế hoạch vẫn toàn công ty làm mức đạt sai.
7. **Ngữ cảnh bị ẩn:** người dùng chọn một cửa hàng nhưng tiêu đề và xuất PDF vẫn ghi “Tất cả”.
8. **Dữ liệu chưa chốt bị trình bày như đã chốt:** cần cảnh báo gần KPI, không giấu ở chân trang.
9. **Chỉ dùng tooltip để giải thích:** người đọc trên điện thoại, bàn phím hoặc PDF có thể không thấy định nghĩa.
10. **Không có đường kiểm chứng:** biểu đồ và KPI không có bảng chi tiết, nguồn hoặc cách đối soát khiến sai lệch khó điều tra.
11. **Màu là kênh truyền thông tin duy nhất:** người xem khó phân biệt vượt/thiếu kế hoạch; dùng thêm chữ, dấu và nhãn giá trị.
12. **Trang đẹp nhưng không dẫn đến hành động:** sau khi thấy B thiếu 19 triệu, không có bảng/drill-down hoặc chỉ dẫn dữ liệu nào để tiếp tục phân tích.

## 12. Bài thực hành: phác thảo trang báo cáo cho trưởng kinh doanh

Sử dụng dữ liệu **giả định** ở mục 2 và bảng chia khoảng ngày ở mục 6.2. Không cần tạo thêm nguồn hoặc đoán dữ liệu sản phẩm/kênh chưa được cung cấp.

**Đề bài:**

1. Vẽ wireframe một trang gồm **tiêu đề, hàng KPI, hai biểu đồ, bộ lọc và ghi chú**. Ghi rõ người xem sẽ đọc theo thứ tự nào và quyết định gì sau khi xem.
2. Viết **tên trang, một tiêu đề biểu đồ chênh kế hoạch và một dòng ghi chú cập nhật dữ liệu**. Nêu đơn vị tiền và kỳ so sánh.
3. Tính chính xác doanh thu tháng 08, tăng trưởng so tháng 07, mức đạt kế hoạch, chênh kế hoạch, lợi nhuận gộp và biên gộp; điền vào bốn thẻ KPI.
4. Thiết kế biểu đồ chênh kế hoạch theo cửa hàng: cửa hàng nào cần ưu tiên kiểm tra? Giải thích vì sao không suy nguyên nhân chỉ từ chênh kế hoạch.
5. Khi chọn **cửa hàng A** trên bộ lọc, tính lại doanh thu, tăng trưởng, đạt kế hoạch và biên gộp. Mô tả phải thay những nhãn/ghi chú nào.
6. Nếu biểu đồ theo khoảng ngày cho rằng **29–31/08 có doanh thu thấp nhất**, nêu một lý do khiến kết luận này cần thận trọng; đề xuất cách trình bày an toàn hơn.
7. Nêu **ba phép kiểm thử giao diện** và **hai phép kiểm thử số liệu** trước khi công bố trang báo cáo.

### Gợi ý tự đối chiếu

- Thứ tự hợp lý: **tiêu đề/kỳ/trạng thái → bộ lọc → thẻ KPI → biểu đồ chênh kế hoạch → diễn biến thời gian → bảng chi tiết → ghi chú**. Mục đích là giúp phát hiện thiếu kế hoạch và tìm cửa hàng cần kiểm tra.
- Một tiêu đề: **“Hiệu quả doanh thu thuần — tháng 08/2026”**. Biểu đồ: **“Chênh lệch với kế hoạch theo cửa hàng (triệu VND)”**. Ghi chú: **“Dữ liệu giả định đã chốt đến 31/08/2026 23:59, UTC+7; làm mới 01/09/2026 08:00; theo ngày hạch toán.”**
- Toàn công ty: doanh thu **294 triệu**, tăng **+24 triệu/+8,89%**, đạt **98,00% kế hoạch**, thiếu **6 triệu**, lợi nhuận gộp **84 triệu**, biên gộp **28,57%**.
- Theo cửa hàng: A vượt **8 triệu**, B thiếu **19 triệu**, C vượt **5 triệu**. Ưu tiên kiểm tra B vì đóng góp âm lớn nhất so mục tiêu; chưa thể kết luận do giá, tồn kho hoặc nhu cầu nếu chưa có dữ liệu bổ sung.
- Lọc A: doanh thu **138 triệu**, so tháng 07 **120 triệu** tăng **18 triệu/+15,00%**; kế hoạch **130 triệu**, đạt **138/130 ≈ 106,15%**; giá vốn **96 triệu**, lợi nhuận gộp **42 triệu**, biên gộp **42/138 ≈ 30,43%**. Tiêu đề phụ và trạng thái lựa chọn phải ghi **“Cửa hàng A”**, các thẻ/biểu đồ/bảng dùng đúng phạm vi A.
- Khoảng 29–31 chỉ có **ba ngày** so với bốn khoảng đầu đều **bảy ngày**, nên số tuyệt đối thấp không chứng minh hiệu quả kém. Có thể ghi số ngày, so bình quân/ngày hoặc dùng dữ liệu chi tiết theo ngày với lịch đầy đủ.
- Kiểm thử giao diện: tiêu đề đổi khi lọc A/B; các tương tác chart rõ lọc hay tô sáng; trang di động/PDF giữ được ngữ cảnh và ghi chú. Kiểm thử số liệu: tổng ba cửa hàng khớp **294**, tổng chênh kế hoạch **+8 − 19 + 5 = −6**, hoặc đảm bảo doanh thu và kế hoạch cùng phạm vi khi lọc B.

## Ghi nhớ

**Thiết kế báo cáo BI là thiết kế đường đọc cho một quyết định, không chỉ là sắp các biểu đồ lên màn hình.** Tiêu đề cho biết đang xem vấn đề gì và trong phạm vi nào; KPI cho biết kết quả và mốc so sánh; biểu đồ giải thích cấu trúc và biến động; bộ lọc kiểm soát ngữ cảnh; ghi chú giúp hiểu định nghĩa, nguồn và giới hạn của số liệu. Một trang tốt vừa đọc nhanh, vừa truy vết và đối soát được, vừa không che giấu dữ liệu chưa chốt. Khi mọi khối giữ cùng phạm vi, kỳ và công thức, bảng tính và dashboard trên Excel, Power BI, Tableau hoặc Looker mới hỗ trợ quyết định kinh doanh đáng tin cậy.
