# Định dạng có điều kiện theo ngưỡng và thêm văn bản thay thế cho biểu đồ

## Mục tiêu bài học

Một báo cáo Power BI cần giúp người đọc nhận ra kết quả nào đang đạt mục tiêu, kết quả nào cần chú ý và biểu đồ đang truyền tải thông tin gì. Định dạng có điều kiện (conditional formatting) có thể tô màu nền, màu chữ, thanh dữ liệu hoặc biểu tượng theo ngưỡng của một measure. Văn bản thay thế (alt text) mô tả nội dung và thông điệp của biểu đồ cho người dùng sử dụng trình đọc màn hình.

Hai tính năng này giải quyết hai nhu cầu khác nhau:

- **Conditional formatting** giúp người đọc nhận diện trạng thái và mức độ ưu tiên nhanh hơn.
- **Alt text** giúp người không nhìn thấy biểu đồ hiểu loại biểu đồ, dữ liệu đang so sánh và kết luận chính.

Bài học này hướng dẫn thiết kế ngưỡng, tạo measure màu bằng DAX, cấu hình định dạng theo Rules hoặc Field value, thêm biểu tượng mà không phụ thuộc riêng vào màu sắc, viết alt text tĩnh và động, rồi kiểm tra khả năng đọc và tính đúng đắn của báo cáo.

Sau bài học, bạn có thể:

- Xác định ngưỡng nghiệp vụ và quy tắc màu không chồng lấn, không bỏ sót giá trị.
- Tạo measure tỷ lệ hoàn thành, chênh lệch và trạng thái.
- Cấu hình màu nền, màu chữ, data bars và icons trong Table/Matrix.
- Phân biệt định dạng theo Rules với định dạng theo Field value.
- Tránh nhầm kiểu Number với Percent trong hộp thoại quy tắc.
- Xử lý BLANK, mẫu số bằng 0 và giá trị đúng tại biên ngưỡng.
- Viết alt text mô tả đúng biểu đồ, đơn vị, phạm vi và thông điệp.
- Tạo alt text động bằng measure DAX khi nội dung thay đổi theo filter context.
- Kiểm tra báo cáo bằng trình đọc màn hình và các tình huống lọc thực tế.
- Đối soát màu, trạng thái và mô tả với cùng một định nghĩa KPI.

Bài thuộc chương **Thiết kế báo cáo Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng RegionKPI có một dòng cho mỗi khu vực trong một kỳ báo cáo. ActualSales và TargetSales được lưu theo triệu VND. Tỷ lệ hoàn thành = doanh số thực tế / mục tiêu. Các ngưỡng minh họa: dưới 90% là cần xử lý; từ 90% đến dưới 100% là gần đạt; từ 100% trở lên là đạt hoặc vượt mục tiêu. Đây là quy tắc ví dụ, không phải ngưỡng bắt buộc cho mọi doanh nghiệp.

## 1. Conditional formatting và alt text giải quyết việc gì?

### 1.1. Định dạng có điều kiện

Conditional formatting thay đổi cách hiển thị một giá trị theo quy tắc hoặc theo giá trị do một field/measure cung cấp.

Trong Table hoặc Matrix, các cách phổ biến gồm:

- **Background color:** tô màu nền ô.
- **Font color:** đổi màu chữ.
- **Data bars:** hiển thị thanh biểu diễn độ lớn của giá trị.
- **Icons:** hiển thị biểu tượng theo ngưỡng.
- **Web URL:** hiển thị giá trị dạng liên kết khi phù hợp với dữ liệu và visual.

Một ô tỷ lệ hoàn thành 78% có thể có nền đỏ nhạt, chữ đỏ đậm và trạng thái “Cần xử lý”. Ô 103% có thể có nền xanh nhạt và trạng thái “Đạt”.

### 1.2. Văn bản thay thế cho biểu đồ

Alt text là mô tả bằng văn bản cho visual. Trình đọc màn hình có thể đọc mô tả này để người dùng hiểu visual đang thể hiện điều gì.

Một mô tả tốt thường trả lời:

- Đây là loại biểu đồ nào?
- Biểu đồ so sánh chỉ tiêu nào?
- Phạm vi thời gian hoặc nhóm dữ liệu nào đang được thể hiện?
- Đơn vị đo là gì?
- Điểm nổi bật hoặc ngoại lệ chính là gì?

Ví dụ:

> Biểu đồ cột so sánh doanh số thực tế với mục tiêu theo bốn khu vực trong kỳ báo cáo. North đạt 102,9%, South đạt 77,5%, Central đạt 100% và West đạt 140%. Tổng doanh số là 2.260 triệu đồng trên mục tiêu 2.300 triệu đồng, tương đương 98,3%.

### 1.3. Hai tính năng phải dùng cùng định nghĩa nghiệp vụ

Nếu màu xanh biểu thị đạt mục tiêu từ 100% nhưng alt text lại nói “đạt mục tiêu từ 95%”, báo cáo tạo ra hai thông điệp mâu thuẫn.

Hãy xác định ngưỡng một lần, sau đó dùng cùng measure hoặc cùng quy tắc cho:

- Màu nền.
- Màu chữ.
- Biểu tượng.
- Nhãn trạng thái.
- Alt text.
- Chú giải hoặc ghi chú trên trang báo cáo.

## 2. Bộ dữ liệu thực hành và định nghĩa KPI

Tạo bảng **RegionKPI** bằng Enter Data hoặc nạp từ nguồn đã tổng hợp. Grain là một khu vực trong một kỳ báo cáo.

| Region | ActualSales_MillionVND | TargetSales_MillionVND |
|---|---:|---:|
| North | 720 | 700 |
| South | 620 | 800 |
| Central | 500 | 500 |
| West | 420 | 300 |
| **Tổng** | **2.260** | **2.300** |

Các giá trị 720 và 700 tương ứng 720 triệu VND và 700 triệu VND.

### 2.1. Công thức tỷ lệ hoàn thành

\[
Attainment = \frac{Actual\ Sales}{Sales\ Target}
\]

### 2.2. Chênh lệch so với mục tiêu

\[
Variance = Actual\ Sales - Sales\ Target
\]

### 2.3. Chênh lệch phần trăm

\[
Variance\% = \frac{Actual\ Sales - Sales\ Target}{Sales\ Target}
\]

Nếu mục tiêu bằng 0, tỷ lệ không xác định. Không tự thay bằng 0% nếu nghiệp vụ chưa quy định cách diễn giải.

### 2.4. Kết quả từng khu vực

| Region | Actual | Target | Variance | Attainment |
|---|---:|---:|---:|---:|
| North | 720 | 700 | +20 | 102,9% |
| South | 620 | 800 | -180 | 77,5% |
| Central | 500 | 500 | 0 | 100,0% |
| West | 420 | 300 | +120 | 140,0% |
| **Tổng** | **2.260** | **2.300** | **-40** | **98,3%** |

Tỷ lệ tổng là:

\[
2.260 / 2.300 = 98,2609\%
\]

Không lấy trung bình cộng tỷ lệ của bốn khu vực để thay thế tỷ lệ toàn doanh nghiệp. Tỷ lệ tổng phải tính từ tổng doanh số chia tổng mục tiêu.

## 3. Tạo các measure nền tảng bằng DAX

Tạo từng measure riêng trong Power BI.

### 3.1. Actual Sales

~~~dax
Actual Sales =
SUM ( RegionKPI[ActualSales_MillionVND] )
~~~

### 3.2. Sales Target

~~~dax
Sales Target =
SUM ( RegionKPI[TargetSales_MillionVND] )
~~~

### 3.3. Sales Variance

~~~dax
Sales Variance =
[Actual Sales] - [Sales Target]
~~~

### 3.4. Target Attainment

~~~dax
Target Attainment =
DIVIDE (
    [Actual Sales],
    [Sales Target]
)
~~~

Định dạng measure thành Percentage, một hoặc hai chữ số thập phân.

### 3.5. Variance Percentage

~~~dax
Variance % =
DIVIDE (
    [Sales Variance],
    [Sales Target]
)
~~~

Định dạng Percentage. Giá trị âm nghĩa là doanh số thực tế thấp hơn mục tiêu.

### 3.6. Kiểm tra tổng

~~~dax
Target Reconciliation =
[Actual Sales] - [Sales Target] - [Sales Variance]
~~~

Với dữ liệu mẫu, kết quả phải bằng 0. Đây là kiểm tra số học cơ bản để phát hiện measure hoặc định nghĩa chênh lệch bị sai.

## 4. Thiết kế ngưỡng trước khi chọn màu

### 4.1. Quy tắc minh họa

| Tỷ lệ hoàn thành | Trạng thái | Màu nền gợi ý |
|---|---|---|
| Nhỏ hơn 90% | Cần xử lý | Đỏ nhạt |
| Từ 90% đến dưới 100% | Gần đạt | Vàng nhạt |
| Từ 100% trở lên | Đạt hoặc vượt | Xanh nhạt |
| Không có dữ liệu | Chưa xác định | Xám nhạt |

Các biên phải được định nghĩa rõ:

- 89,99% thuộc “Cần xử lý”.
- 90,00% thuộc “Gần đạt”.
- 99,99% thuộc “Gần đạt”.
- 100,00% thuộc “Đạt hoặc vượt”.

Không tạo khoảng trống như 90% đến 99% rồi từ 100% trở lên nếu giá trị 99,5% không có quy tắc.

### 4.2. Ngưỡng là chính sách nghiệp vụ

Các mốc 90% và 100% trong bài chỉ để minh họa. Khi áp dụng, cần thống nhất với chủ sở hữu KPI:

- Mốc cảnh báo sớm.
- Mốc đạt mục tiêu.
- Mốc vượt mục tiêu nếu có.
- Cách xử lý mục tiêu bằng 0 hoặc mục tiêu âm.
- Cách xử lý dữ liệu chưa có hoặc chưa hoàn tất.

Nếu các KPI khác nhau có ngưỡng khác nhau, không dùng chung một bộ màu mà không có bảng quy tắc hoặc measure riêng.

### 4.3. Không dùng màu làm thông tin duy nhất

Màu cần đi kèm ít nhất một tín hiệu khác:

- Nhãn trạng thái “Cần xử lý”, “Gần đạt”, “Đạt”.
- Giá trị phần trăm.
- Icon có ý nghĩa rõ ràng.
- Chú giải giải thích ngưỡng.

Điều này giúp người dùng phân biệt trạng thái khi không nhận biết được màu, khi in trắng đen hoặc khi visual được đọc bằng công nghệ hỗ trợ.

## 5. Tạo measure trạng thái và màu bằng DAX

### 5.1. Measure trạng thái

~~~dax
Attainment Status =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "Chưa có dữ liệu",
        RateValue < 0.9, "Cần xử lý",
        RateValue < 1, "Gần đạt",
        "Đạt hoặc vượt"
    )
~~~

Thứ tự điều kiện rất quan trọng. Sau khi loại BLANK, các tỷ lệ dưới 90% vào nhóm đầu; tỷ lệ từ 90% đến dưới 100% vào nhóm thứ hai; phần còn lại từ 100% trở lên.

### 5.2. Measure màu nền

~~~dax
Attainment Background =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "#E8EAED",
        RateValue < 0.9, "#FCE8E6",
        RateValue < 1, "#FFF4CC",
        "#E2F0D9"
    )
~~~

### 5.3. Measure màu chữ

~~~dax
Attainment Font Color =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "#5F6368",
        RateValue < 0.9, "#8B1E1E",
        RateValue < 1, "#7A4B00",
        "#1E6B3A"
    )
~~~

Màu chữ đậm trên nền nhạt giúp tăng khả năng đọc. Sau khi áp dụng, vẫn cần kiểm tra độ tương phản thực tế trong theme và kích thước chữ của báo cáo.

### 5.4. Vì sao measure màu trả về mã HEX?

Khi dùng Field value, Power BI cần một giá trị màu hợp lệ cho mỗi ô. Measure trả về chuỗi như **#FCE8E6** hoặc **#1E6B3A**, và visual dùng chuỗi đó để định dạng.

Measure màu phải trả về màu hợp lệ trong mọi trường hợp, kể cả khi tỷ lệ là BLANK. Không trả về tên trạng thái như “Cần xử lý” trong measure dùng làm màu.

## 6. Cấu hình định dạng theo Rules trong Table hoặc Matrix

Rules phù hợp khi số ngưỡng đơn giản và muốn quản lý trực tiếp trong hộp thoại định dạng.

### 6.1. Thêm visual và measure

1. Tạo Table hoặc Matrix visual.
2. Thêm Region.
3. Thêm [Actual Sales].
4. Thêm [Sales Target].
5. Thêm [Target Attainment].
6. Thêm [Attainment Status] để người đọc biết ý nghĩa của màu.

### 6.2. Mở conditional formatting

Tùy phiên bản Power BI Desktop và giao diện Format pane:

- Chọn visual.
- Trong phần Build visual hoặc danh sách field, mở menu của trường [Target Attainment] và chọn Conditional formatting; hoặc
- Mở Format visual → Cell elements, bật Background color hoặc Font color rồi chọn nút fx.

Tên nhóm và vị trí điều khiển có thể thay đổi theo phiên bản. Chọn đúng cột/measure cần định dạng trước khi cấu hình.

### 6.3. Thiết lập Rules

Trong hộp thoại định dạng:

1. Chọn Format style = Rules.
2. Chọn Based on field = [Target Attainment].
3. Chọn kiểu giá trị Number nếu đang đặt ngưỡng trên tỷ lệ DAX dạng 0,9; 1,0.
4. Tạo ba khoảng giá trị.
5. Chọn màu cho từng khoảng.
6. Xác nhận Apply to values hoặc cả totals nếu muốn định dạng dòng Total.

Bảng quy tắc:

| Điều kiện giá trị | Màu |
|---|---|
| Từ giá trị nhỏ nhất đến dưới 0,9 | Đỏ nhạt |
| Từ 0,9 đến dưới 1,0 | Vàng nhạt |
| Từ 1,0 đến giá trị lớn nhất | Xanh nhạt |

### 6.4. Phân biệt Number và Percent trong hộp thoại

Measure [Target Attainment] trả về số thập phân:

- 90% được lưu là 0,9.
- 100% được lưu là 1,0.
- 125% được lưu là 1,25.

Nếu hộp thoại Rules cho chọn Number hoặc Percent, hãy chọn Number khi muốn đặt ngưỡng trực tiếp là 0,9 và 1,0.

Percent trong hộp thoại quy tắc có thể biểu diễn phần trăm của khoảng giá trị min-max, không nhất thiết là định dạng phần trăm của measure. Không nhầm cách chọn ngưỡng với cách định dạng hiển thị measure.

### 6.5. Kiểm tra biên và Total

Sau khi áp dụng:

- South 77,5% phải màu đỏ.
- Total 98,3% phải màu vàng.
- Central 100,0% phải màu xanh.
- North 102,9% và West 140,0% phải màu xanh.

Nếu Total không được tô màu, kiểm tra tùy chọn áp dụng cho Totals. Nếu Total được tô theo giá trị 98,3%, đó là kết quả đúng theo measure tổng.

## 7. Cấu hình định dạng theo Field value

Field value phù hợp khi muốn tập trung quy tắc màu trong DAX và tái sử dụng cho nhiều visual.

### 7.1. Dùng measure màu nền

1. Chọn Table hoặc Matrix.
2. Mở Background color của cột [Target Attainment].
3. Chọn fx.
4. Format style = Field value.
5. Based on field = [Attainment Background].
6. Nếu giao diện yêu cầu Summarization, chọn cách lấy một giá trị phù hợp cho measure.
7. Xác nhận.

### 7.2. Dùng measure màu chữ

Lặp lại với Font color:

- Format style = Field value.
- Based on field = [Attainment Font Color].

Mỗi ô sẽ lấy mã màu do measure trả về trong filter context của ô đó.

### 7.3. Rules hay Field value?

| Tiêu chí | Rules | Field value |
|---|---|---|
| Khai báo ngưỡng | Trong hộp thoại visual | Trong measure hoặc cột màu |
| Dễ cho quy tắc đơn giản | Có | Có thể hơi dài |
| Tái sử dụng nhiều visual | Phải cấu hình lại | Có thể dùng lại measure |
| Trạng thái phức tạp | Nhiều quy tắc có thể khó quản lý | DAX linh hoạt hơn |
| Kiểm thử logic | Kiểm tra hộp thoại | Có thể đưa measure màu vào Table để xem |
| Bảo trì | Người thiết kế visual chỉnh | Người quản lý model chỉnh measure |

Không cần dùng cả hai cách cho cùng một thuộc tính nếu chúng tạo ra hai bộ quy tắc khác nhau. Chọn một nguồn định nghĩa thống nhất.

## 8. Thêm data bars và icons

### 8.1. Data bars cho doanh số

Data bars phù hợp để so sánh độ lớn của [Actual Sales] trong cùng một nhóm dữ liệu.

Trong Table hoặc Matrix:

1. Mở menu [Actual Sales] hoặc Cell elements.
2. Chọn Data bars.
3. Bật hiển thị thanh.
4. Chọn màu dương và màu âm nếu dữ liệu có thể âm.
5. Xác định có hiển thị giá trị cùng thanh hay chỉ thanh.
6. Kiểm tra thang min/max và Total.

Data bar thể hiện độ lớn tương đối trong tập giá trị đang hiển thị. Khi filter thay đổi, thang có thể thay đổi theo tập dữ liệu; người đọc không nên hiểu thanh dài gấp đôi luôn có nghĩa giá trị tuyệt đối gấp đôi giữa hai trang có thang khác nhau.

### 8.2. Icons theo tỷ lệ hoàn thành

Có thể dùng icon rules:

- Dưới 90%: biểu tượng cảnh báo.
- Từ 90% đến dưới 100%: biểu tượng gần đạt.
- Từ 100% trở lên: biểu tượng đạt.

Chọn Based on field = [Target Attainment]. Nếu hộp thoại có kiểu Number/Percent, dùng Number cho các ngưỡng 0,9 và 1,0.

### 8.3. Kết hợp icon và trạng thái chữ

Một bảng dễ hiểu có thể hiển thị:

| Region | Attainment | Status |
|---|---:|---|
| North | 102,9% | Đạt hoặc vượt |
| South | 77,5% | Cần xử lý |
| Central | 100,0% | Đạt hoặc vượt |
| West | 140,0% | Đạt hoặc vượt |
| Total | 98,3% | Gần đạt |

Icon hoặc màu chỉ bổ trợ. Giữ lại tỷ lệ và nhãn trạng thái để thông tin không phụ thuộc vào khả năng nhận biết màu.

## 9. Chọn ngưỡng và xử lý dữ liệu đặc biệt

### 9.1. Giá trị đúng tại biên

Với điều kiện:

- Rate < 0,9.
- Rate < 1 sau khi điều kiện đầu đã loại các giá trị dưới 0,9.
- Còn lại là từ 1 trở lên.

Các biên không chồng lấn và không có khoảng trống. Kiểm tra các giá trị 0,8999; 0,9; 0,9999; 1,0 và 1,0001.

### 9.2. BLANK

Nếu không có doanh số hoặc không có mục tiêu, [Target Attainment] có thể BLANK. Measure trạng thái cần trả “Chưa có dữ liệu” và measure màu dùng màu trung tính.

Không tô đỏ cho BLANK như thể đã xác định là không đạt. Không tô xanh vì thiếu dữ liệu cũng không có nghĩa là đạt.

### 9.3. Mục tiêu bằng 0

DIVIDE trả BLANK khi mẫu số bằng 0 nếu không truyền kết quả thay thế. Cần quy định riêng:

- Mục tiêu bằng 0 và doanh số bằng 0: có thể là “Không áp dụng”.
- Mục tiêu bằng 0 nhưng doanh số dương: có thể là trường hợp vượt mục tiêu hoặc KPI không có mẫu số hợp lệ.
- Mục tiêu âm: cần kiểm tra ý nghĩa nghiệp vụ, ví dụ chỉ tiêu chi phí hoặc giảm tồn.

Không dùng ngưỡng màu thông thường trước khi thống nhất cách diễn giải các trường hợp này.

### 9.4. Mục tiêu thay đổi theo thời gian

Nếu mục tiêu theo tháng, measure [Sales Target] phải lọc đúng kỳ. Không dùng mục tiêu năm để so với doanh số một tháng. Đảm bảo Actual và Target cùng phạm vi ngày, khu vực, sản phẩm và đơn vị đo.

### 9.5. Độ chính xác và làm tròn

Ngưỡng nên so sánh giá trị đầy đủ của measure, không phải chuỗi đã FORMAT. Ví dụ 99,995% có thể hiển thị 100,0% nếu chỉ có một chữ số thập phân nhưng vẫn nhỏ hơn 100% và thuộc trạng thái “Gần đạt”.

Nếu nghiệp vụ muốn áp ngưỡng trên giá trị đã làm tròn, phải quy định rõ và thực hiện ROUND có chủ đích trong measure logic. Không để số chữ số hiển thị vô tình thay đổi trạng thái.

## 10. Thêm alt text tĩnh cho biểu đồ

### 10.1. Chọn visual và nhập mô tả

Trong Power BI Desktop:

1. Chọn biểu đồ cần mô tả.
2. Mở Format visual.
3. Mở General và tìm Alt text hoặc nhóm Accessibility/Alt text tùy phiên bản.
4. Nhập nội dung mô tả.
5. Xem lại nội dung với ngữ cảnh của visual.

Ví dụ cho biểu đồ cột doanh số thực tế và mục tiêu theo khu vực:

> Biểu đồ cột so sánh doanh số thực tế với mục tiêu của bốn khu vực trong kỳ báo cáo. North đạt 102,9%, South đạt 77,5%, Central đạt 100% và West đạt 140%. Tổng doanh số là 2.260 triệu đồng trên mục tiêu 2.300 triệu đồng, đạt 98,3%. South là khu vực thấp hơn ngưỡng 90%.

### 10.2. Mô tả biểu đồ theo nội dung, không chỉ theo hình thức

Không nên chỉ ghi:

- “Biểu đồ cột”.
- “Doanh số theo khu vực”.
- “Hình minh họa kết quả kinh doanh”.

Các mô tả này không cho người nghe biết dữ liệu đang so sánh gì hoặc điểm nổi bật nằm ở đâu.

Mô tả tốt nêu loại biểu đồ khi hữu ích, chỉ tiêu, nhóm, đơn vị và một kết luận quan trọng. Không cần đọc lại mọi nhãn trục nếu tiêu đề và cấu trúc dữ liệu đã cung cấp thông tin đó.

### 10.3. Tránh mô tả sai khi filter thay đổi

Alt text tĩnh có thể trở nên lỗi thời nếu người dùng thay slicer từ toàn bộ kỳ sang một tháng hoặc một khu vực. Nếu visual thay đổi đáng kể theo filter, cân nhắc alt text động hoặc mô tả tĩnh trung tính hơn.

## 11. Tạo alt text động bằng measure DAX

### 11.1. Measure mô tả visual

Tạo measure:

~~~dax
Sales Chart Alt Text =
VAR ActualValue =
    [Actual Sales]
VAR TargetValue =
    [Sales Target]
VAR RateValue =
    [Target Attainment]
VAR StatusText =
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "chưa có đủ dữ liệu để xác định mức hoàn thành",
        RateValue < 0.9, "thấp hơn ngưỡng cảnh báo 90%",
        RateValue < 1, "đạt từ 90% đến dưới 100% mục tiêu",
        "đạt hoặc vượt mục tiêu"
    )
RETURN
    IF (
        ISBLANK ( RateValue ),
        "Biểu đồ cột so sánh doanh số thực tế với mục tiêu theo khu vực. "
            & "Chưa có đủ dữ liệu trong phạm vi bộ lọc hiện tại.",
        "Biểu đồ cột so sánh doanh số thực tế với mục tiêu theo khu vực. "
            & "Trong phạm vi bộ lọc hiện tại, doanh số thực tế là "
            & FORMAT ( ActualValue, "#,##0" )
            & " triệu đồng; mục tiêu là "
            & FORMAT ( TargetValue, "#,##0" )
            & " triệu đồng; tỷ lệ hoàn thành là "
            & FORMAT ( RateValue, "0.0%" )
            & ". Kết quả "
            & StatusText
            & "."
    )
~~~

Measure dùng cùng filter context với visual. Khi slicer khu vực hoặc kỳ báo cáo thay đổi, các measure thành phần và mô tả cũng được tính lại.

### 11.2. Gắn measure vào Alt text bằng Field value

Nếu phiên bản Power BI Desktop hỗ trợ nút fx ở thuộc tính Alt text:

1. Chọn biểu đồ.
2. Mở Format visual → General → Alt text.
3. Chọn fx.
4. Chọn Format style = Field value.
5. Chọn Based on field = [Sales Chart Alt Text].
6. Xác nhận và lưu báo cáo.

Nếu giao diện hoặc visual không cung cấp fx cho Alt text, dùng mô tả tĩnh và cập nhật nội dung theo thiết kế báo cáo. Không giả định mọi visual hoặc phiên bản đều hỗ trợ cùng cách gắn dynamic alt text.

### 11.3. Kiểm tra nội dung động

Thử các trường hợp:

- Không có slicer: mô tả tổng bốn khu vực.
- Chỉ chọn North: mô tả phải phản ánh North trong filter context.
- Chọn South: tỷ lệ và trạng thái phải đổi.
- Chọn kỳ không có dữ liệu: mô tả phải nói chưa đủ dữ liệu, không đọc ra 0%.
- Mục tiêu bằng 0: mô tả không được khẳng định đã đạt hay chưa đạt nếu tỷ lệ không xác định.

Không để alt text nói “bốn khu vực” nếu visual chỉ đang hiển thị một khu vực do filter. Có thể thay câu mô tả cố định bằng cách diễn đạt “các khu vực trong phạm vi bộ lọc hiện tại”.

## 12. Nguyên tắc viết alt text dễ tiếp cận

### 12.1. Ngắn gọn nhưng có thông tin

Một mô tả tốt thường gồm:

1. Loại visual và mục đích.
2. Chỉ tiêu và nhóm dữ liệu.
3. Đơn vị hoặc kỳ báo cáo khi cần.
4. Kết luận hoặc ngoại lệ quan trọng.

Tránh mô tả quá dài đến mức người dùng phải nghe một đoạn văn lặp lại toàn bộ bảng dữ liệu. Nếu có nhiều điểm dữ liệu, hãy cung cấp bảng dữ liệu hoặc visual thay thế có thể truy cập.

### 12.2. Không phụ thuộc vào màu sắc

Không viết “cột đỏ là xấu, cột xanh là tốt” mà không nêu ngưỡng và trạng thái.

Nên viết “South đạt 77,5%, thấp hơn ngưỡng 90%” để người nghe hiểu ý nghĩa mà không cần nhìn màu.

### 12.3. Dùng tên chỉ tiêu và đơn vị rõ ràng

Tránh các từ mơ hồ như “giá trị”, “số liệu”, “kết quả” nếu có thể nói rõ “doanh số thực tế”, “mục tiêu”, “triệu đồng” hoặc “tỷ lệ hoàn thành”.

### 12.4. Tiêu đề và alt text bổ sung cho nhau

Tiêu đề visual có thể là “Doanh số thực tế và mục tiêu theo khu vực”. Alt text nên mô tả thêm điểm nổi bật và đơn vị, không chỉ lặp nguyên tiêu đề.

### 12.5. Kiểm tra thứ tự đọc

Đặt visual và các thành phần trên trang theo thứ tự có ý nghĩa. Kiểm tra tab order và trải nghiệm với trình đọc màn hình; alt text tốt không sửa được một trang có thứ tự điều hướng khó hiểu.

## 13. Kiểm tra định dạng và khả năng tiếp cận

### 13.1. Kiểm tra ngưỡng

Tạo dữ liệu hoặc filter để kiểm tra:

- 89,9%.
- 90,0%.
- 99,9%.
- 100,0%.
- 100,1%.
- BLANK.
- Mục tiêu bằng 0.

Xác nhận màu nền, màu chữ, icon và nhãn trạng thái đồng nhất.

### 13.2. Kiểm tra độ tương phản

- Chữ phải đọc được trên nền đã chọn.
- Tránh dùng màu nền đậm với chữ tối.
- Không dùng các sắc đỏ/xanh quá gần nhau nếu trạng thái cần phân biệt nhanh.
- Kiểm tra ở kích thước hiển thị thực tế và theme sáng/tối nếu báo cáo hỗ trợ cả hai.

### 13.3. Kiểm tra bằng bàn phím và trình đọc màn hình

- Dùng Tab để đi qua các visual và thành phần tương tác.
- Xác nhận thứ tự focus hợp lý.
- Kiểm tra alt text có được đọc khi focus vào visual.
- Kiểm tra tiêu đề, nhãn và đơn vị có rõ nghĩa.
- Kiểm tra bảng dữ liệu hoặc cách thay thế nếu visual phức tạp.
- Đảm bảo người dùng hiểu trạng thái mà không chỉ dựa vào màu.

### 13.4. Kiểm tra filter context

Thay slicer và cross-highlight để xác nhận:

- Màu thay đổi theo tỷ lệ mới.
- Trạng thái chữ thay đổi đúng.
- Alt text động phản ánh cùng phạm vi.
- Total dùng tỷ lệ tổng, không lấy trung bình cộng tỷ lệ các khu vực.
- Không có visual nào dùng measure khác định nghĩa mà vẫn dùng chung màu.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Dùng 90 thay vì 0,9

Measure tỷ lệ trả 0,9 cho 90%. Nếu đặt ngưỡng Number là 90, điều kiện sẽ sai. Kiểm tra giá trị thô của measure trước khi cấu hình.

### 14.2. Chọn Percent thay vì Number trong Rules

Percent trong hộp thoại có thể tính theo phần trăm khoảng min-max. Nếu cần ngưỡng tuyệt đối 0,9 và 1,0, chọn Number.

### 14.3. Các ngưỡng bị chồng lấn hoặc có khoảng trống

Viết rõ điều kiện dưới 0,9; từ 0,9 đến dưới 1; từ 1 trở lên. Kiểm tra các giá trị đúng tại biên.

### 14.4. Không xử lý BLANK

BLANK không đồng nghĩa với không đạt. Dùng trạng thái “Chưa có dữ liệu” và màu trung tính.

### 14.5. Dùng màu làm tín hiệu duy nhất

Thêm tỷ lệ, trạng thái chữ hoặc icon có nhãn. Không yêu cầu người đọc phải phân biệt màu mới hiểu được báo cáo.

### 14.6. Measure màu trả về văn bản không phải mã màu

Field value cần giá trị màu hợp lệ. Trả về HEX hoặc định dạng màu được Power BI hỗ trợ, không trả “Đạt” hoặc “Cảnh báo”.

### 14.7. Alt text chỉ lặp lại tiêu đề

Thêm chỉ tiêu, đơn vị, phạm vi và điểm nổi bật. Mô tả cần giúp người không nhìn thấy visual hiểu thông điệp chính.

### 14.8. Alt text động không khớp filter

Dùng measure cùng định nghĩa và filter context với visual. Kiểm tra trường hợp slicer chọn một nhóm, nhiều nhóm và không có dữ liệu.

### 14.9. Alt text quá dài

Không biến mô tả thành bản sao toàn bộ bảng. Tóm tắt mục đích và điểm chính; cung cấp bảng dữ liệu hoặc visual thay thế cho nội dung chi tiết.

### 14.10. Total có màu không đúng kỳ vọng

Kiểm tra measure ở Total, tùy chọn Apply to totals và ngưỡng. Total có thể nằm ở một nhóm khác với mọi dòng chi tiết vì tỷ lệ được tính lại từ tổng tử số và mẫu số.

## 15. Quy trình triển khai và nghiệm thu

1. **Chốt KPI:** định nghĩa tử số, mẫu số, đơn vị, phạm vi và chủ sở hữu.
2. **Chốt ngưỡng:** xác định các biên và trạng thái cho từng khoảng.
3. **Tạo measure nền:** Actual, Target, Variance và Attainment.
4. **Tạo measure trạng thái:** xử lý BLANK và các trường hợp đặc biệt.
5. **Tạo measure màu:** trả về mã màu hợp lệ hoặc cấu hình Rules.
6. **Áp dụng conditional formatting:** nền, chữ, data bars hoặc icons cho đúng field.
7. **Kiểm tra Total:** bảo đảm tỷ lệ tổng được tính từ tổng Actual chia tổng Target.
8. **Viết alt text:** mô tả mục đích, đơn vị, phạm vi và kết luận.
9. **Gắn alt text:** tĩnh hoặc động theo khả năng visual/phiên bản.
10. **Kiểm tra accessibility:** độ tương phản, nhãn, tab order và trình đọc màn hình.
11. **Kiểm thử filter:** slicer, cross-highlight, Top N, BLANK và kỳ không có dữ liệu.
12. **Tài liệu hóa:** lưu ngưỡng, ý nghĩa màu, nội dung alt text và người duyệt nghiệp vụ.

## 16. Bài tập thực hành

Dùng bảng RegionKPI ở mục 2. Số tiền tính bằng triệu VND. Ngưỡng minh họa: dưới 90% là “Cần xử lý”; từ 90% đến dưới 100% là “Gần đạt”; từ 100% trở lên là “Đạt hoặc vượt”.

### Bài 1 — Tính KPI

1. Viết measure Actual Sales.
2. Viết measure Sales Target.
3. Viết measure Target Attainment.
4. Tính tỷ lệ cho North, South, Central và West.
5. Tính tỷ lệ toàn bộ từ tổng doanh số chia tổng mục tiêu.

### Bài 2 — Xác định ngưỡng

Phân loại các tỷ lệ sau:

- 89,9%.
- 90,0%.
- 99,9%.
- 100,0%.
- 100,1%.
- BLANK.

Giải thích vì sao BLANK không nên tự động tô đỏ.

### Bài 3 — Tạo measure trạng thái và màu

Viết:

1. Attainment Status.
2. Attainment Background.
3. Attainment Font Color.

Nêu giá trị trả về cho South và Total.

### Bài 4 — Cấu hình Rules

Mô tả các bước tạo Background color theo Rules cho [Target Attainment]. Nêu vì sao phải chọn Number khi ngưỡng measure là 0,9 và 1,0.

### Bài 5 — Cấu hình Field value

Mô tả cách gắn [Attainment Background] vào Background color và [Attainment Font Color] vào Font color bằng fx. Nêu lợi ích khi có nhiều visual dùng cùng quy tắc.

### Bài 6 — Viết alt text

Viết alt text cho biểu đồ cột so sánh Actual Sales và Sales Target theo khu vực. Mô tả cần nêu:

- Bốn khu vực.
- Đơn vị triệu đồng.
- Khu vực dưới ngưỡng.
- Tổng doanh số, mục tiêu và tỷ lệ hoàn thành.

### Bài 7 — Alt text động

Viết measure DAX dùng [Actual Sales], [Sales Target] và [Target Attainment] để tạo mô tả động. Xử lý trường hợp tỷ lệ BLANK.

### Bài 8 — Kiểm thử accessibility

Lập checklist kiểm tra:

- Màu không phải tín hiệu duy nhất.
- Độ tương phản.
- Alt text được đọc.
- Thứ tự Tab hợp lý.
- Nội dung mô tả thay đổi theo slicer.
- BLANK và mục tiêu bằng 0.
- Total dùng đúng định nghĩa KPI.

## 17. Gợi ý tự đối chiếu

### Bài 1

~~~dax
Actual Sales =
SUM ( RegionKPI[ActualSales_MillionVND] )
~~~

~~~dax
Sales Target =
SUM ( RegionKPI[TargetSales_MillionVND] )
~~~

~~~dax
Target Attainment =
DIVIDE (
    [Actual Sales],
    [Sales Target]
)
~~~

Kết quả:

- North: 720 / 700 = 102,9%.
- South: 620 / 800 = 77,5%.
- Central: 500 / 500 = 100,0%.
- West: 420 / 300 = 140,0%.
- Total: 2.260 / 2.300 = 98,3%.

### Bài 2

- 89,9%: Cần xử lý.
- 90,0%: Gần đạt.
- 99,9%: Gần đạt.
- 100,0%: Đạt hoặc vượt.
- 100,1%: Đạt hoặc vượt.
- BLANK: Chưa có dữ liệu.

BLANK không cho biết KPI đã thấp hơn mục tiêu; có thể chưa nạp dữ liệu hoặc mẫu số bằng 0.

### Bài 3

~~~dax
Attainment Status =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "Chưa có dữ liệu",
        RateValue < 0.9, "Cần xử lý",
        RateValue < 1, "Gần đạt",
        "Đạt hoặc vượt"
    )
~~~

~~~dax
Attainment Background =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "#E8EAED",
        RateValue < 0.9, "#FCE8E6",
        RateValue < 1, "#FFF4CC",
        "#E2F0D9"
    )
~~~

~~~dax
Attainment Font Color =
VAR RateValue =
    [Target Attainment]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( RateValue ), "#5F6368",
        RateValue < 0.9, "#8B1E1E",
        RateValue < 1, "#7A4B00",
        "#1E6B3A"
    )
~~~

South 77,5% trả “Cần xử lý” và nền đỏ nhạt. Total 98,3% trả “Gần đạt” và nền vàng nhạt.

### Bài 4

Chọn visual, mở Background color → fx, Format style = Rules, Based on field = [Target Attainment]. Chọn Number và tạo các khoảng dưới 0,9; từ 0,9 đến dưới 1; từ 1 trở lên. Number dùng ngưỡng số thực của measure; Percent trong hộp thoại có thể là phần trăm của khoảng min-max.

### Bài 5

Chọn Background color → fx → Field value → [Attainment Background]. Làm tương tự với Font color và [Attainment Font Color]. Measure màu có thể tái sử dụng trên nhiều visual, giúp các báo cáo dùng chung một định nghĩa màu.

### Bài 6

Ví dụ:

> Biểu đồ cột so sánh doanh số thực tế và mục tiêu theo bốn khu vực trong kỳ báo cáo, đơn vị triệu đồng. North đạt 102,9%, South đạt 77,5%, Central đạt 100% và West đạt 140%. Tổng doanh số là 2.260 triệu đồng trên mục tiêu 2.300 triệu đồng, đạt 98,3%. South thấp hơn ngưỡng 90% và cần được xem xét.

### Bài 7

~~~dax
Sales Chart Alt Text =
VAR ActualValue =
    [Actual Sales]
VAR TargetValue =
    [Sales Target]
VAR RateValue =
    [Target Attainment]
RETURN
    IF (
        ISBLANK ( RateValue ),
        "Biểu đồ cột so sánh doanh số thực tế với mục tiêu theo khu vực. "
            & "Chưa có đủ dữ liệu trong phạm vi bộ lọc hiện tại.",
        "Biểu đồ cột so sánh doanh số thực tế với mục tiêu theo khu vực. "
            & "Doanh số thực tế là "
            & FORMAT ( ActualValue, "#,##0" )
            & " triệu đồng; mục tiêu là "
            & FORMAT ( TargetValue, "#,##0" )
            & " triệu đồng; tỷ lệ hoàn thành là "
            & FORMAT ( RateValue, "0.0%" )
            & "."
    )
~~~

Gắn measure bằng nút fx của thuộc tính Alt text nếu phiên bản Power BI hỗ trợ Field value. Nếu không, dùng mô tả tĩnh.

### Bài 8

Checklist tự kiểm tra:

- [ ] Có nhãn trạng thái bên cạnh màu.
- [ ] Chữ đủ tương phản với nền.
- [ ] Alt text mô tả mục đích và điểm chính.
- [ ] Trình đọc màn hình đọc được mô tả.
- [ ] Tab order đi theo thứ tự hợp lý.
- [ ] Alt text động phản ánh slicer.
- [ ] BLANK và mục tiêu bằng 0 được xử lý riêng.
- [ ] Total được tính từ tổng Actual chia tổng Target.

## Ghi nhớ để áp dụng

Conditional formatting cần bắt đầu từ **ngưỡng nghiệp vụ rõ ràng**, sau đó mới chọn màu, icon và nhãn trạng thái. Rules phù hợp với quy tắc đơn giản; Field value phù hợp khi muốn quản lý màu trong measure và tái sử dụng. Với tỷ lệ DAX dạng 0,9 và 1,0, đặt ngưỡng Number để so sánh đúng giá trị thực.

Alt text cần mô tả visual đang so sánh gì, đơn vị nào, phạm vi nào và kết luận chính. Khi filter thay đổi, mô tả động phải phản ánh cùng filter context với visual. Không dùng màu làm tín hiệu duy nhất và không để BLANK bị hiểu thành không đạt.

Trước khi phát hành báo cáo, hãy kiểm tra: **ngưỡng có đủ và không chồng lấn không? màu, icon và nhãn có nhất quán không? Total có được đánh giá đúng không? alt text có đúng dữ liệu đang hiển thị không? người dùng có thể hiểu báo cáo khi không nhìn thấy màu hoặc biểu đồ không?**
