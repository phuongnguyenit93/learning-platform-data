# Kiểm tra chú thích, độ tương phản và cách người dùng đọc dashboard

Một dashboard Tableau có thể chứa đúng số liệu nhưng vẫn khó sử dụng nếu người xem không biết bắt đầu từ đâu, không hiểu đơn vị, không nhận ra điểm bất thường hoặc không phân biệt được màu sắc. Trước khi bàn giao, người thiết kế cần kiểm tra ba yếu tố cùng lúc: **chú thích có giải thích đúng ngữ cảnh không, độ tương phản có giúp đọc và phân biệt thông tin không, và bố cục có dẫn mắt người xem theo một trình tự rõ ràng không**.

Bài học thuộc chương **Bàn giao dashboard Tableau** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là rà soát chú thích, tiêu đề, nhãn, tooltip, màu sắc, độ tương phản và thứ tự đọc dashboard để người dùng hiểu đúng thông tin và có thể hành động từ báo cáo.

Sau bài học, bạn có thể:

- Phân biệt annotation, title, caption, label và tooltip trong Tableau.
- Viết chú thích gắn với một mark hoặc một vùng dữ liệu mà không làm rối biểu đồ.
- Thiết kế thứ bậc thông tin để người xem biết nên đọc phần nào trước.
- Chọn màu theo ý nghĩa dữ liệu và không dùng màu sắc làm tín hiệu duy nhất.
- Kiểm tra độ tương phản của văn bản, nhãn, đường biểu đồ và thành phần tương tác.
- Kiểm tra dashboard ở kích thước màn hình và cách hiển thị khác nhau.
- Dùng checklist để phát hiện lỗi trước khi bàn giao cho người dùng.

## 1. Tình huống thực hành: dashboard doanh thu quý

Toàn bộ dữ liệu, tên khu vực và chỉ số trong bài là **giả định để học**. Đơn vị doanh thu là **triệu VND**. Dashboard được thiết kế cho trưởng bộ phận kinh doanh, cần trả lời nhanh ba câu hỏi:

1. Doanh thu quý đạt bao nhiêu so với mục tiêu?
2. Doanh thu thay đổi thế nào qua từng tháng?
3. Khu vực nào đóng góp nhiều nhất và khu vực nào cần được chú ý?

### 1.1. Dữ liệu doanh thu theo tháng và khu vực

| Tháng | North | South | Central | Tổng tháng |
|---|---:|---:|---:|---:|
| 2026-01 | 600 | 450 | 350 | 1.400 |
| 2026-02 | 650 | 500 | 400 | 1.550 |
| 2026-03 | 700 | 550 | 450 | 1.700 |
| **Tổng quý** | **1.950** | **1.500** | **1.200** | **4.650** |

Mục tiêu doanh thu quý là **4.500 triệu VND**. Doanh thu thực tế vượt mục tiêu 150 triệu VND, tương đương:

\[
\frac{4.650-4.500}{4.500}\times100\% \approx 3,33\%
\]

Tháng 03 tăng 150 triệu VND so với tháng 02, tương đương khoảng 9,68%. North là khu vực có doanh thu lớn nhất quý, đạt 1.950 triệu VND.

### 1.2. Bộ KPI dự kiến trên dashboard

| KPI | Giá trị mẫu | Cách hiểu |
|---|---:|---|
| Net Sales | 4.650 triệu VND | Tổng doanh thu trong quý |
| Target | 4.500 triệu VND | Mục tiêu đã được phê duyệt |
| Target Attainment | 103,33% | Doanh thu thực tế / mục tiêu |
| Variance to Target | +150 triệu VND | Doanh thu thực tế trừ mục tiêu |

Dashboard không nên chỉ hiện các con số. Tiêu đề, đơn vị, kỳ dữ liệu và ghi chú phải giúp người xem hiểu con số đang mô tả phạm vi nào.

## 2. Phân biệt các thành phần giải thích trong Tableau

Các thành phần sau có mục đích khác nhau. Dùng đúng loại sẽ giúp dashboard gọn và dễ hiểu.

| Thành phần | Mục đích | Ví dụ phù hợp |
|---|---|---|
| **Dashboard title** | Nêu chủ đề và phạm vi báo cáo. | Doanh thu quý I/2026 theo tháng và khu vực |
| **Subtitle / Text object** | Nêu đơn vị, thời điểm cập nhật hoặc cách đọc. | Đơn vị: triệu VND · Dữ liệu cập nhật đến 31/03/2026 |
| **Annotation** | Giải thích một mark, điểm, vùng hoặc sự kiện cụ thể trong biểu đồ. | Tháng 03 đạt 1.700 triệu VND, cao nhất quý |
| **Mark label** | Hiển thị giá trị trực tiếp trên mark để người xem đọc nhanh. | Nhãn 1.700 trên điểm tháng 03 |
| **Tooltip** | Cung cấp chi tiết khi người xem di chuột hoặc tương tác với mark. | Doanh thu, khu vực, tháng, chênh lệch so với tháng trước |
| **Caption** | Cung cấp mô tả worksheet do Tableau tạo hoặc được quản lý như phần mô tả. | Ghi chú cách diễn giải một worksheet nếu caption có nội dung hữu ích |
| **Legend** | Giải thích ý nghĩa màu hoặc ký hiệu. | Màu của North, South và Central |

### 2.1. Annotation khác Tooltip

Annotation là chú thích được đặt trên view để người xem nhìn thấy ngay mà không cần di chuột. Nó phù hợp với một sự kiện hoặc điểm cần được chú ý, chẳng hạn doanh thu tháng 03 tăng mạnh.

Tooltip chỉ xuất hiện khi người xem tương tác với mark. Nó phù hợp với chi tiết bổ sung, không nên chứa thông tin thiết yếu mà người dùng phải biết để hiểu kết luận chính.

Không dùng annotation để nhồi mọi trường dữ liệu. Nếu người xem cần biết từng đơn hàng, khách hàng hoặc sản phẩm, hãy đặt chi tiết đó trong tooltip hoặc một worksheet drill-down.

### 2.2. Title và Text object khác nhau

Title của worksheet mô tả nội dung một biểu đồ. Dashboard title mô tả toàn bộ dashboard. Text object có thể bổ sung đơn vị, kỳ báo cáo, nguồn dữ liệu, định nghĩa KPI hoặc hướng dẫn tương tác.

Ví dụ:

- Dashboard title: **Doanh thu quý I/2026**.
- Worksheet title: **Xu hướng doanh thu theo tháng**.
- Text object: **Đơn vị: triệu VND · Nguồn: hệ thống bán hàng · Cập nhật: 02/04/2026 08:00**.

Không lặp lại cùng một tiêu đề ở dashboard, worksheet và text object nếu chúng không bổ sung thông tin mới.

## 3. Viết tiêu đề và chú thích có ích

Một tiêu đề tốt cho người xem biết **chỉ số gì, phạm vi nào và thời gian nào**. Tránh tiêu đề chung chung như `Dashboard 1`, `Chart 2` hoặc `Sales` nếu người dùng không thể xác định phạm vi báo cáo.

### 3.1. Mẫu tiêu đề

| Chưa rõ | Rõ hơn |
|---|---|
| Sales | Doanh thu thuần theo tháng |
| Region | Doanh thu quý I/2026 theo khu vực |
| Performance | Mức hoàn thành mục tiêu doanh thu quý I/2026 |
| Trend | Xu hướng doanh thu tháng 01–03/2026 |

### 3.2. Mẫu chú thích

Một annotation tốt thường có ba phần:

1. **Điểm đang nói đến:** tháng, khu vực, nhóm hoặc mark cụ thể.
2. **Sự kiện hoặc kết quả:** giá trị, thay đổi hoặc trạng thái.
3. **Ngữ cảnh cần thiết:** so với kỳ nào, mục tiêu nào hoặc ngưỡng nào.

Ví dụ annotation cho điểm tháng 03:

> Tháng 03 đạt 1.700 triệu VND, tăng 9,68% so với tháng 02 và là mức cao nhất trong quý.

Ví dụ chú thích KPI:

> Doanh thu quý đạt 103,33% mục tiêu, cao hơn kế hoạch 150 triệu VND.

Chỉ ghi nguyên nhân khi có dữ liệu hoặc xác nhận từ chủ sở hữu nghiệp vụ. Nếu dữ liệu chỉ cho thấy doanh thu tăng, không tự kết luận rằng chiến dịch quảng cáo, nhân viên hoặc chương trình khuyến mại là nguyên nhân.

### 3.3. Chú thích cần cập nhật theo dữ liệu

Annotation viết tay có thể trở nên lỗi thời sau lần refresh tiếp theo. Nếu chú thích chứa giá trị thay đổi theo dữ liệu, hãy:

- Dùng chức năng **Insert** trong hộp thoại Edit Annotation để chèn trường dữ liệu phù hợp nếu Tableau hỗ trợ trường đó trong annotation.
- Hoặc đặt một mark label/tooltip động thay cho câu có số liệu cố định.
- Hoặc quy định người sở hữu dashboard phải kiểm tra và cập nhật annotation sau mỗi kỳ refresh.

Một câu như `Tháng 03 là tháng cao nhất quý` sẽ sai khi tháng 04 được đưa vào cùng view và có doanh thu cao hơn. Phạm vi thời gian trong câu phải khớp với phạm vi dashboard.

## 4. Thêm Annotation trong Tableau

Tableau Desktop hỗ trợ tạo chú thích gắn với mark, point hoặc area tùy loại view và ngữ cảnh.

### 4.1. Annotate một mark

Với biểu đồ đường doanh thu theo tháng:

1. Mở worksheet **Monthly Revenue Trend**.
2. Di chuột hoặc nhấp phải vào mark tháng 03.
3. Chọn **Annotate → Mark**.
4. Nhập chú thích ngắn, ví dụ: `Tháng 03: 1.700 triệu VND, tăng 9,68% so với tháng 02.`
5. Điều chỉnh vị trí, căn lề và định dạng chữ để chú thích không che điểm dữ liệu hoặc nhãn khác.
6. Nhấn OK và kiểm tra khi worksheet được đưa vào dashboard.

Annotation gắn với mark cụ thể. Nếu mark biến mất vì bộ lọc, thay đổi dữ liệu hoặc thay đổi mức chi tiết, annotation có thể không còn xuất hiện như dự kiến. Luôn kiểm tra lại sau khi thay đổi filter hoặc refresh.

### 4.2. Annotate một point hoặc area

Annotation dạng **Point** có thể dùng để giải thích một vị trí trong view; **Area** có thể dùng để mô tả một vùng. Tên và lựa chọn cụ thể phụ thuộc loại biểu đồ và phiên bản Tableau.

Ví dụ:

- Point: ghi chú thời điểm bắt đầu một chương trình bán hàng.
- Area: khoanh vùng một giai đoạn doanh thu giảm hoặc một cụm mark cần kiểm tra.

Không đặt vùng chú thích lớn lên trên nhiều mark nếu nó che mất dữ liệu. Nếu cần giải thích cả giai đoạn, cân nhắc thêm reference band hoặc một text object ngoài vùng dữ liệu.

### 4.3. Chỉnh sửa và xóa annotation

Để sửa nội dung, nhấp phải annotation và chọn Edit Annotation hoặc lệnh tương ứng. Kiểm tra:

- Nội dung có đúng kỳ và đơn vị không.
- Chú thích có gắn đúng mark không.
- Mũi tên/đường nối có chỉ đúng điểm không.
- Nền và chữ có đủ tương phản không.
- Chú thích có che nhãn, trục hoặc dữ liệu quan trọng không.

Xóa annotation không còn đúng bằng menu ngữ cảnh. Không để lại chú thích của kỳ cũ sau khi thay nguồn hoặc tái sử dụng worksheet.

## 5. Xây thứ tự đọc dashboard

Người dùng thường quét dashboard trước khi đọc từng chi tiết. Bố cục nên tạo một luồng đọc có chủ đích, từ kết quả tổng quan đến xu hướng và nguyên nhân cần điều tra.

### 5.1. Thứ tự đề xuất

Với dashboard doanh thu quý, có thể tổ chức như sau:

1. **Tiêu đề và phạm vi:** tên báo cáo, kỳ, đơn vị và thời điểm cập nhật.
2. **KPI:** doanh thu, mục tiêu, tỷ lệ hoàn thành và chênh lệch.
3. **Xu hướng:** biểu đồ doanh thu theo tháng, có chú thích điểm đáng chú ý.
4. **So sánh:** biểu đồ doanh thu theo khu vực.
5. **Chi tiết:** bảng hoặc tooltip để điều tra sâu hơn.
6. **Nguồn và định nghĩa:** ghi rõ nguồn, định nghĩa doanh thu và giới hạn dữ liệu.

Sơ đồ bố cục gợi ý:

```text
+------------------------------------------------------+
| DOANH THU QUÝ I/2026                 Bộ lọc kỳ/khu vực |
| Đơn vị: triệu VND · Cập nhật: 02/04/2026 08:00       |
+----------------+----------------+--------------------+
| NET SALES      | TARGET         | TARGET ATTAINMENT  |
| 4.650           | 4.500          | 103,33%            |
+-------------------------------+----------------------+
| Xu hướng doanh thu theo tháng  | Doanh thu theo vùng  |
| Jan  Feb  Mar                 | North  South Central |
|                       [Ghi chú]|                      |
+-------------------------------+----------------------+
| Bảng chi tiết / Tooltip / Nguồn và định nghĩa KPI    |
+------------------------------------------------------+
```

Đây là bố cục logic, không phải kích thước pixel cố định. Tùy đối tượng sử dụng và độ phân giải, có thể xếp biểu đồ thành một cột hoặc điều chỉnh chiều rộng.

### 5.2. Tạo thứ bậc thị giác

Thứ bậc thị giác giúp người xem phân biệt phần quan trọng và phần hỗ trợ:

- Tiêu đề dashboard rõ ràng nhưng không chiếm phần lớn diện tích.
- KPI chính có kích thước nổi bật hơn nhãn phụ.
- Biểu đồ chính có diện tích đủ lớn để đọc trục và nhãn.
- Bộ lọc đặt ở vị trí dễ tìm và có nhãn dễ hiểu.
- Ghi chú nguồn và định nghĩa dùng cỡ chữ nhỏ hơn nhưng vẫn đọc được.
- Khoảng trắng tách các vùng nội dung, không dùng đường viền cho mọi thành phần.

Không làm mọi con số, nhãn và tiêu đề cùng nổi bật. Nếu tất cả đều nhấn mạnh, người xem không biết ưu tiên điều gì.

### 5.3. Hạn chế số lượng điểm nhấn

Một dashboard có quá nhiều annotation, màu nhấn, biểu tượng cảnh báo và đường tham chiếu sẽ khiến điểm quan trọng bị chìm. Chỉ giữ chú thích khi nó trả lời một câu hỏi hoặc giải thích một kết quả cần lưu ý.

Nếu có nhiều sự kiện, hãy dùng bảng ghi chú hoặc tooltip chi tiết thay vì gắn câu dài vào từng mark.

## 6. Chọn màu có ý nghĩa

Màu cần giúp người dùng phân biệt dữ liệu và nhận ra trạng thái. Không chọn màu chỉ vì đẹp hoặc vì tất cả biểu đồ cần có nhiều màu.

### 6.1. Chọn loại palette theo dữ liệu

| Loại dữ liệu | Palette phù hợp | Ví dụ |
|---|---|---|
| Nhóm rời rạc | Categorical / qualitative | North, South, Central |
| Giá trị tăng dần | Sequential | Doanh thu từ thấp đến cao |
| Giá trị quanh mốc trung tâm | Diverging | Chênh lệch so với mục tiêu âm/dương |
| Trạng thái đạt/chưa đạt | Màu trạng thái có nhãn | Đạt mục tiêu / Chưa đạt mục tiêu |

Không dùng palette sequential để mã hóa các khu vực không có thứ tự tự nhiên. Không dùng palette categorical để biểu diễn cường độ thấp đến cao.

### 6.2. Không dựa vào màu sắc duy nhất

Người xem có thể không phân biệt được một số cặp màu do khiếm khuyết thị giác màu, màn hình hoặc điều kiện ánh sáng. Vì vậy:

- Gắn nhãn tên khu vực trực tiếp trên biểu đồ khi có thể.
- Dùng kiểu đường, ký hiệu hoặc vị trí ngoài màu để phân biệt chuỗi.
- Dùng văn bản như `Đạt mục tiêu` và `Chưa đạt mục tiêu` thay vì chỉ xanh/đỏ.
- Duy trì cùng một ý nghĩa màu giữa các worksheet trong cùng dashboard.
- Tránh dùng đỏ và xanh lá làm hai tín hiệu duy nhất cho hai trạng thái.

Trong Tableau, chọn palette phù hợp trong **Color → Edit Colors**. Nếu dashboard có nhiều worksheet, kiểm tra mỗi sheet có đang dùng cùng một quy ước màu cho cùng một khu vực hay không.

### 6.3. Dùng màu nhấn có kiểm soát

Trong ví dụ:

- North, South và Central có ba màu categorical ổn định.
- Đường mục tiêu có kiểu nét đứt và nhãn **Target**.
- Điểm tháng 03 được chú thích bằng annotation và nhãn số.
- KPI vượt mục tiêu có văn bản **+3,33% so với mục tiêu**.

Không cần tô toàn bộ dashboard bằng màu cảnh báo chỉ vì doanh thu vượt kế hoạch. Màu nhấn nên có ý nghĩa nhất quán và không gây hiểu nhầm về mức độ rủi ro.

## 7. Kiểm tra độ tương phản

Độ tương phản là mức khác biệt sáng/tối giữa chữ hoặc đối tượng và nền. Tương phản thấp làm nhãn, tooltip, số KPI và đường biểu đồ khó đọc.

### 7.1. Mốc tham khảo cho văn bản

Khi thiết kế nội dung số, có thể dùng các ngưỡng WCAG 2.2 AA làm mốc kiểm tra:

- Văn bản thông thường: tỷ lệ tương phản ít nhất **4,5:1** so với nền.
- Văn bản lớn: ít nhất **3:1**. Văn bản lớn thường là từ 18 pt trở lên hoặc 14 pt đậm trở lên theo định nghĩa WCAG.
- Thành phần giao diện và đối tượng đồ họa thiết yếu để nhận biết hoặc hiểu biểu đồ: kiểm tra ngưỡng **3:1** với màu liền kề khi tiêu chí tương ứng áp dụng.

Các ngưỡng này là tiêu chí tham khảo để đánh giá khả năng đọc và nhận diện; một dashboard chỉ đạt một vài tỷ lệ tương phản không đồng nghĩa toàn bộ sản phẩm đã được chứng nhận tuân thủ WCAG. Cần kiểm tra cả cấu trúc, bàn phím, nội dung thay thế và các tiêu chí liên quan.

### 7.2. Những cặp màu cần kiểm tra

Kiểm tra tối thiểu:

- Chữ tiêu đề trên nền dashboard.
- Nhãn trục và nhãn dữ liệu trên nền biểu đồ.
- Chữ trong KPI card trên nền card.
- Annotation và tooltip trên nền của chúng.
- Đường biểu đồ hoặc mark cần thiết so với nền và các mark gần kề.
- Viền và trạng thái của bộ lọc, nút hoặc thành phần tương tác.

Tránh chữ xám nhạt trên nền trắng, chữ trắng trên nền vàng nhạt hoặc đường biểu đồ quá mảnh có màu gần với nền.

### 7.3. Kiểm tra trực quan

1. Xem dashboard ở chế độ hiển thị bình thường, không chỉ trong lúc đang chỉnh sửa.
2. Thu nhỏ cửa sổ hoặc xem trên màn hình khác để phát hiện chữ và đường quá nhỏ.
3. Chuyển sang thang xám hoặc dùng công cụ mô phỏng thị giác màu để kiểm tra các nhóm có còn phân biệt được không.
4. Dùng công cụ kiểm tra contrast ratio cho văn bản và thành phần cần thiết.
5. Kiểm tra tooltip, menu lọc và annotation, không chỉ kiểm tra phần nền chính.

Nếu hai chuỗi chỉ khác nhau bằng màu gần giống nhau, hãy thêm nhãn trực tiếp, kiểu đường khác hoặc ký hiệu khác.

## 8. Kiểm tra nhãn, trục và tooltip

### 8.1. Nhãn dữ liệu

Nhãn chỉ nên hiển thị khi nó giúp người xem đọc nhanh mà không làm biểu đồ quá dày. Với biểu đồ doanh thu theo tháng, có thể gắn nhãn ba điểm:

| Tháng | Nhãn |
|---|---:|
| 2026-01 | 1.400 |
| 2026-02 | 1.550 |
| 2026-03 | 1.700 |

Nếu có hàng chục hoặc hàng trăm điểm, không nhất thiết gắn nhãn tất cả. Có thể chỉ gắn nhãn điểm đầu, điểm cuối, điểm cao nhất hoặc điểm vượt ngưỡng.

### 8.2. Trục và đơn vị

Kiểm tra:

- Tiêu đề trục nói rõ chỉ số.
- Đơn vị được hiển thị nhất quán.
- Ngày/tháng không bị cắt hoặc sắp xếp sai thứ tự.
- Trục số không gây hiểu nhầm do bắt đầu ở một mốc bất thường.
- Ký hiệu tiền tệ hoặc cách viết triệu/tỷ không thay đổi giữa các worksheet.

Ví dụ, nếu KPI ghi **4,65 tỷ VND**, biểu đồ không nên hiển thị số **4.650** mà không giải thích đơn vị là triệu VND.

### 8.3. Tooltip

Tooltip có thể chứa:

- Khu vực hoặc nhóm đang được trỏ.
- Tháng hoặc kỳ báo cáo.
- Doanh thu thực tế.
- Mục tiêu và chênh lệch nếu có.
- Định nghĩa ngắn của chỉ số khi người dùng cần.

Ví dụ tooltip cho tháng 03:

```text
Tháng: 2026-03
Net Sales: 1.700 triệu VND
Tháng trước: 1.550 triệu VND
Thay đổi: +150 triệu VND (+9,68%)
```

Không đưa toàn bộ dữ liệu chi tiết vào tooltip. Nếu tooltip dài đến mức người xem phải cuộn hoặc khó đọc, hãy chuyển phần chi tiết sang worksheet riêng.

## 9. Kiểm tra hành vi tương tác

Dashboard không chỉ là tập hợp các biểu đồ; người dùng có thể chọn filter, nhấp mark, highlight hoặc chuyển sang trang chi tiết. Hành vi tương tác phải rõ ràng và có thể dự đoán.

### 9.1. Bộ lọc

- Gắn nhãn rõ ràng, ví dụ **Kỳ báo cáo**, **Khu vực**.
- Chọn giá trị mặc định phù hợp với câu hỏi chính.
- Kiểm tra khi chọn nhiều giá trị và khi xóa lựa chọn.
- Không để filter quan trọng bị ẩn hoặc nằm ngoài vùng nhìn thấy.
- Nếu một filter áp dụng cho nhiều worksheet, xác nhận đúng các sheet cần nhận filter.

### 9.2. Dashboard actions

Nếu nhấp một cột khu vực làm lọc các biểu đồ khác, thêm hướng dẫn như **Chọn khu vực để xem chi tiết**. Kiểm tra cách bỏ chọn để người dùng quay về toàn bộ dữ liệu.

Nếu dashboard có Highlight Action, giải thích bằng màu hoặc văn bản rằng hành động đang làm nổi bật dữ liệu liên quan. Tránh khiến người dùng nghĩ các mark bị làm mờ đã bị loại khỏi tổng.

### 9.3. Trạng thái không có dữ liệu

Khi filter trả về không có dòng, hiển thị thông điệp rõ ràng như **Không có dữ liệu cho bộ lọc đã chọn** nếu thiết kế cho phép. Tránh để dashboard trống hoàn toàn khiến người dùng nghĩ refresh bị lỗi.

## 10. Kiểm tra bố cục trên nhiều màn hình

Dashboard có thể được xem trong Tableau Desktop, Tableau Server, Tableau Cloud, trình duyệt hoặc thiết bị di động. Bố cục tốt trên màn hình thiết kế chưa chắc đọc được trên màn hình khác.

Trước khi bàn giao:

1. Xác định kích thước dashboard mục tiêu và đối tượng sử dụng.
2. Xem ở kích thước trình duyệt thường dùng.
3. Kiểm tra các vùng không bị cắt, chồng lấn hoặc tạo thanh cuộn không cần thiết.
4. Kiểm tra tiêu đề, filter và KPI có còn ở vị trí dễ tìm không.
5. Kiểm tra text object và annotation có bị che khi thay đổi kích thước không.
6. Nếu có thiết kế Device Preview, kiểm tra Desktop, Tablet và Phone layout riêng.
7. Kiểm tra lại tooltip và thao tác chọn mark trên thiết bị đích.

Không thu nhỏ tất cả chữ để ép dashboard vào một màn hình. Nếu màn hình nhỏ, hãy sắp xếp lại nội dung, giảm chi tiết hoặc tạo layout riêng.

## 11. Quy trình review dashboard trước khi bàn giao

Có thể thực hiện review theo trình tự:

### Bước 1: Kiểm tra câu hỏi và kết luận

- Người xem mục tiêu là ai?
- Dashboard cần hỗ trợ quyết định nào?
- KPI và biểu đồ có trả lời đúng câu hỏi không?
- Tiêu đề có nêu đúng kỳ và phạm vi không?

### Bước 2: Kiểm tra số liệu

- Tổng doanh thu quý là 4.650 triệu VND.
- Target là 4.500 triệu VND.
- Target Attainment là 103,33%.
- Variance là +150 triệu VND.
- Tổng theo tháng và theo khu vực phải khớp tổng quý.

### Bước 3: Kiểm tra annotation và mô tả

- Chú thích có đúng mark và đúng kỳ không?
- Có giải thích được sự kiện hoặc kết quả không?
- Có câu nào suy diễn nguyên nhân mà không có bằng chứng không?
- Chú thích có được cập nhật sau refresh không?

### Bước 4: Kiểm tra khả năng đọc

- Thứ tự đọc có rõ ràng không?
- Chữ và nhãn có đủ lớn, đủ tương phản không?
- Màu có nhất quán và không phải tín hiệu duy nhất không?
- Đơn vị, trục và legend có dễ hiểu không?

### Bước 5: Kiểm tra tương tác và thiết bị

- Filter, action, tooltip hoạt động đúng không?
- Người dùng có thể quay về trạng thái tổng quan không?
- Dashboard có đọc được trên kích thước màn hình mục tiêu không?
- Không có thành phần bị cắt, che hoặc tràn khỏi dashboard không?

### Bước 6: Ghi nhận bàn giao

Ghi lại chủ sở hữu, thời điểm refresh, nguồn dữ liệu, định nghĩa KPI, filter mặc định và người tiếp nhận. Nếu có vấn đề chưa xử lý, ghi rõ tác động đến cách diễn giải.

## 12. Lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Người xem không biết dashboard nói về kỳ nào | Title thiếu thời gian hoặc filter mặc định không rõ. | Ghi kỳ báo cáo và trạng thái filter trong tiêu đề/phụ đề. |
| Annotation che dữ liệu | Đặt quá gần mark hoặc quá dài. | Rút gọn, di chuyển, dùng đường nối hoặc chuyển chi tiết sang tooltip. |
| Chú thích sai sau refresh | Annotation tĩnh không được cập nhật. | Dùng field động khi phù hợp hoặc thêm bước review sau refresh. |
| Màu khu vực thay đổi giữa các biểu đồ | Mỗi worksheet dùng palette hoặc thứ tự màu riêng. | Chuẩn hóa màu theo dimension và kiểm tra tất cả worksheet. |
| Không phân biệt được hai chuỗi | Chỉ dựa vào hai màu tương tự. | Thêm label, kiểu đường, shape hoặc vị trí. |
| Chữ khó đọc | Tương phản thấp, cỡ chữ nhỏ hoặc nền quá nhiều chi tiết. | Tăng tương phản, điều chỉnh font và giảm trang trí. |
| KPI không rõ đơn vị | Card và biểu đồ dùng cách hiển thị khác nhau. | Chuẩn hóa đơn vị và ghi rõ triệu/tỷ VND. |
| Dashboard bị cắt trên màn hình nhỏ | Chỉ thiết kế một kích thước cố định. | Dùng layout thiết bị và kiểm tra kích thước thực tế. |
| Người dùng nhầm Highlight với Filter | Không có hướng dẫn về hành vi tương tác. | Thêm hướng dẫn và kiểm tra action. |
| Grand Total không khớp cách diễn giải | Tổng hợp tỷ lệ hoặc phần trăm như số cộng được. | Định nghĩa phép tính tổng riêng hoặc ẩn tổng không có ý nghĩa. |

## 13. Bài tập thực hành

Dùng bộ dữ liệu doanh thu quý ở mục 1. Hãy tạo hoặc rà soát một dashboard Tableau gồm KPI, xu hướng theo tháng và so sánh theo khu vực.

Tự thực hiện trước khi xem đáp án:

1. Viết dashboard title và subtitle có kỳ, đơn vị và thời điểm cập nhật.
2. Tạo KPI Net Sales, Target, Target Attainment và Variance to Target.
3. Tạo biểu đồ đường doanh thu theo tháng và thêm annotation cho tháng 03.
4. Viết annotation giải thích mức tăng từ tháng 02 lên tháng 03.
5. Tạo biểu đồ doanh thu theo khu vực và giữ màu khu vực nhất quán.
6. Kiểm tra độ tương phản của tiêu đề, KPI, nhãn, annotation và đường biểu đồ.
7. Thêm tooltip có doanh thu, kỳ và phần trăm thay đổi.
8. Sắp xếp dashboard theo thứ tự đọc từ tổng quan đến chi tiết.
9. Kiểm tra dashboard ở ít nhất hai kích thước màn hình.
10. Nêu những nội dung cần xác nhận trước khi bàn giao cho trưởng bộ phận kinh doanh.

### Đáp án tự đối chiếu

1. Ví dụ title: **Doanh thu quý I/2026**. Subtitle: **Đơn vị: triệu VND · Cập nhật: 02/04/2026 08:00**.
2. Net Sales = **4.650**; Target = **4.500**; Target Attainment = **103,33%**; Variance = **+150 triệu VND**.
3. Biểu đồ có ba điểm: 1.400, 1.550 và 1.700 triệu VND; annotation gắn với mark tháng 03.
4. Ví dụ: **Tháng 03 đạt 1.700 triệu VND, tăng 150 triệu VND (9,68%) so với tháng 02 và cao nhất trong quý.**
5. North = **1.950**; South = **1.500**; Central = **1.200 triệu VND**. Mỗi khu vực giữ cùng màu trong mọi worksheet.
6. Văn bản thông thường nên đạt mốc tương phản 4,5:1; văn bản lớn 3:1 theo tham khảo WCAG AA. Thành phần đồ họa thiết yếu cần được kiểm tra riêng.
7. Tooltip tháng 03 có thể hiển thị kỳ, doanh thu 1.700, tháng trước 1.550 và thay đổi +9,68%.
8. Thứ tự gợi ý: title/phạm vi → KPI → xu hướng → so sánh khu vực → chi tiết → nguồn/định nghĩa.
9. Kiểm tra màn hình desktop và một kích thước nhỏ hơn hoặc device layout tương ứng; xác nhận không cắt chữ, filter hay annotation.
10. Xác nhận số liệu, nguồn, kỳ, đơn vị, định nghĩa KPI, filter mặc định, chú thích, màu, độ tương phản, tương tác, kích thước và người sở hữu dashboard.

## 14. Checklist bàn giao dashboard Tableau

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Tiêu đề** | Nêu đúng chủ đề, kỳ và phạm vi báo cáo. |
| **Đơn vị** | Tiền, tỷ lệ và số lượng có đơn vị rõ ràng, nhất quán. |
| **Annotation** | Gắn đúng mark/vùng, ngắn gọn, có căn cứ và còn đúng sau refresh. |
| **Tooltip** | Bổ sung chi tiết hữu ích, không thay thế thông tin thiết yếu trên view. |
| **Thứ tự đọc** | Người xem đi từ KPI đến xu hướng, so sánh và chi tiết theo luồng rõ ràng. |
| **Màu sắc** | Palette phù hợp kiểu dữ liệu; ý nghĩa màu nhất quán giữa các worksheet. |
| **Không phụ thuộc màu** | Có nhãn, kiểu đường, ký hiệu hoặc văn bản bổ sung. |
| **Độ tương phản** | Chữ và thành phần đồ họa quan trọng đủ tương phản với nền. |
| **Trục và nhãn** | Đọc được, đúng đơn vị, không cắt hoặc gây hiểu nhầm. |
| **Tương tác** | Filter, action, highlight và trạng thái không có dữ liệu được giải thích. |
| **Thiết bị** | Dashboard được kiểm tra trên kích thước màn hình mục tiêu. |
| **Số liệu** | KPI, tổng tháng và tổng khu vực đối soát với nguồn. |
| **Bàn giao** | Có nguồn, thời điểm refresh, chủ sở hữu, định nghĩa KPI và người tiếp nhận. |

**Ghi nhớ:** Dashboard tốt giúp người xem hiểu đúng kết quả mà không phải đoán ý nghĩa của màu, đơn vị hoặc chú thích. Hãy dùng title để nêu phạm vi, annotation để giải thích điểm đáng chú ý, tooltip cho chi tiết, màu có quy ước và tương phản đủ rõ. Sắp xếp nội dung từ tổng quan đến chi tiết, kiểm tra tương tác và kích thước màn hình, rồi đối soát số liệu trước khi bàn giao.
