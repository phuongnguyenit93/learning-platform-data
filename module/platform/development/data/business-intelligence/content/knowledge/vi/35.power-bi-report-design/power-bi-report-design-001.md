# Phác thảo trang tổng quan và trang điều tra nguyên nhân theo vai trò người xem

## 1. Bắt đầu từ quyết định của người xem

Một báo cáo Power BI tốt phải giúp người xem trả lời câu hỏi công việc của họ trong thời gian ngắn. Lãnh đạo cần biết kết quả đang tốt hay xấu, xu hướng có thay đổi không và vấn đề nào cần được chú ý. Quản lý vùng cần biết khu vực hoặc kênh nào đang lệch kế hoạch. Nhà phân tích cần lần theo chênh lệch tới nhóm sản phẩm, khách hàng, cửa hàng hoặc giao dịch cụ thể.

Nếu đưa mọi KPI, mọi bộ lọc và mọi bảng chi tiết lên một trang, báo cáo sẽ khó đọc. Người xem phải tự tìm câu trả lời giữa quá nhiều thành phần. Cách thiết kế hiệu quả là tổ chức báo cáo thành các trang có nhiệm vụ riêng:

- **Trang tổng quan (Overview):** cho biết tình hình, xu hướng, mức độ đạt mục tiêu và các điểm cần chú ý.
- **Trang điều tra nguyên nhân (Diagnostic):** giúp người xem phân rã kết quả, so sánh các nhóm và xác định nguồn tạo ra chênh lệch.
- **Trang chi tiết hoặc drill-through:** mở hồ sơ của một vùng, sản phẩm, khách hàng hay đơn hàng khi người xem cần bằng chứng ở mức thấp hơn.

Không nên bắt đầu bằng việc chọn biểu đồ. Hãy xác định ai sẽ dùng báo cáo, họ cần quyết định điều gì, mức chi tiết nào đủ để quyết định và họ cần đi tiếp tới đâu khi phát hiện bất thường.

Bài này xây dựng cấu trúc báo cáo bán hàng với hai trang chính, điều chỉnh cách trình bày theo lãnh đạo, quản lý vùng và nhà phân tích. Bài cũng hướng dẫn bố cục, thứ bậc thông tin, lựa chọn visual, điều hướng, bộ lọc, drill-through, bảo mật, khả năng truy cập và kiểm tra trước khi phát hành.

Đây là bài thuộc chương **Thiết kế báo cáo Power BI** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Xác định mục tiêu và nhu cầu thông tin theo vai trò người xem.
2. Phân chia nội dung giữa trang tổng quan và trang điều tra nguyên nhân.
3. Phác thảo bố cục trang trước khi xây dựng visual.
4. Chọn KPI, biểu đồ và bảng theo câu hỏi cần trả lời.
5. Thiết kế bộ lọc, tương tác, drill-down và drill-through có chủ đích.
6. Tổ chức điều hướng để người xem chuyển từ tín hiệu tổng quan sang nguyên nhân.
7. Phân biệt tùy biến trải nghiệm với kiểm soát truy cập bằng RLS.
8. Đánh giá khả năng đọc, hiệu năng và độ tin cậy của báo cáo trước khi phát hành.

## 2. Xác định vai trò và câu hỏi công việc

Một báo cáo bán hàng thường phục vụ ít nhất ba nhóm người dùng:

| Vai trò | Câu hỏi chính | Mức chi tiết cần xem | Hành động sau khi xem |
|---|---|---|---|
| Lãnh đạo | Doanh thu, lợi nhuận và tăng trưởng có đạt mục tiêu không? Rủi ro lớn nhất ở đâu? | Toàn doanh nghiệp, xu hướng, vùng/kênh nổi bật | Điều chỉnh ưu tiên, nguồn lực hoặc mục tiêu |
| Quản lý vùng/kênh | Đơn vị mình phụ trách đang đạt kế hoạch thế nào? Nhóm nào kéo kết quả xuống? | Vùng, cửa hàng, kênh, danh mục | Giao việc, điều phối tồn kho, thúc đẩy bán hàng |
| Nhà phân tích BI | Chênh lệch xuất phát từ yếu tố nào? Có bất thường dữ liệu hay thay đổi cơ cấu không? | Phân nhóm, sản phẩm, khách hàng, đơn hàng và thời gian | Xác minh nguyên nhân, đề xuất hành động, kiểm tra dữ liệu |

Các nhóm có thể dùng chung một semantic model và các measure chuẩn. Khác biệt nằm ở thứ tự thông tin, mức chi tiết mặc định, cách điều hướng và quyền xem dữ liệu.

### 2.1. Viết câu hỏi trước khi chọn visual

Ví dụ yêu cầu “theo dõi doanh thu” còn quá rộng. Hãy chuyển thành câu hỏi có thể kiểm tra:

- Doanh thu tháng hiện tại là bao nhiêu so với kế hoạch?
- Doanh thu đang tăng hay giảm so với cùng kỳ?
- Khu vực nào đóng góp nhiều nhất vào chênh lệch so với mục tiêu?
- Kênh nào đang giảm doanh thu và giảm do số đơn hay giá trị đơn trung bình?
- Những sản phẩm nào có doanh thu tăng nhưng biên lợi nhuận giảm?
- Số liệu có được cập nhật đúng lịch không?

Mỗi visual nên phục vụ một câu hỏi chính. Nếu một biểu đồ cần giải thích quá nhiều khái niệm, hãy tách thành hai visual hoặc chuyển phần chi tiết sang trang điều tra.

### 2.2. Phân biệt người xem với quyền dữ liệu

Thiết kế theo vai trò trả lời câu hỏi “người này cần thấy gì trước?”. Bảo mật trả lời câu hỏi “người này được phép xem dữ liệu nào?”.

- Lãnh đạo có thể xem toàn bộ dữ liệu doanh nghiệp.
- Quản lý vùng có thể chỉ xem các vùng được giao.
- Nhà phân tích có thể xem chi tiết giao dịch theo quyền được cấp.

**RLS (Row-Level Security)** kiểm soát những dòng dữ liệu người dùng được xem trong semantic model. Ẩn một trang, ẩn visual hoặc đặt nút điều hướng không phải biện pháp bảo mật. Nếu một người không được phép xem dữ liệu của vùng khác, phải cấu hình và kiểm thử RLS ở model hoặc dùng cơ chế phân quyền phù hợp trong Power BI Service.

## 3. Kiến trúc báo cáo: tổng quan, điều tra và chi tiết

Một luồng sử dụng hợp lý:

1. Người xem mở trang tổng quan để nhận biết tình hình.
2. KPI hoặc xu hướng cho thấy một chỉ số đang lệch mục tiêu.
3. Người xem chuyển sang trang điều tra, giữ lại bộ lọc liên quan.
4. Người xem phân rã theo vùng, kênh, danh mục hoặc sản phẩm.
5. Khi cần bằng chứng, người xem drill-through tới trang chi tiết của đối tượng đang chọn.
6. Người xem quay lại tổng quan hoặc xóa lựa chọn để bắt đầu câu hỏi khác.

Sơ đồ điều hướng:

```mermaid
flowchart TD
    A["Trang tổng quan<br/>Tình hình và tín hiệu"] --> B{"Có điểm cần điều tra?"}
    B -->|Chưa| A
    B -->|Có| C["Trang điều tra nguyên nhân<br/>Phân rã và so sánh"]
    C --> D{"Cần xem hồ sơ cụ thể?"}
    D -->|Không| C
    D -->|Có| E["Trang chi tiết / Drill-through<br/>Bằng chứng cấp thấp"]
    E --> C
    C --> A
```

Trang tổng quan không nên cố giải thích mọi nguyên nhân. Nó cần cho biết nơi nào cần chú ý và cung cấp đường đi tiếp theo. Trang điều tra cần đủ công cụ để xác minh giả thuyết, so sánh nhóm và tìm yếu tố đóng góp.

### 3.1. Lưu ý về thuật ngữ Power BI

Trong Power BI, **report** có thể gồm nhiều trang tương tác. **Dashboard** trong Power BI Service là một canvas một trang có thể ghim tile từ report hoặc nội dung khác. Trong bài này, “trang tổng quan” và “trang điều tra” là các trang của một report nhiều trang. Nếu tổ chức cần dashboard Service, có thể ghim một số KPI/visual quan trọng từ trang tổng quan lên dashboard riêng.

## 4. Chuẩn hóa dữ liệu và KPI trước khi phác thảo

Thiết kế trang sẽ không đáng tin nếu mỗi visual tính một KPI theo cách khác nhau. Trước khi bố trí, cần thống nhất:

- Grain của fact: một dòng là dòng bán hàng, đơn hàng hay ngày-cửa hàng-sản phẩm?
- Định nghĩa doanh thu: trước hay sau giảm giá, thuế, trả hàng và hoàn tiền?
- Định nghĩa lợi nhuận gộp và biên lợi nhuận.
- Định nghĩa đơn hàng: đếm dòng hay đếm OrderID phân biệt?
- Kỳ so sánh: tháng trước, cùng kỳ năm trước hay kỳ tài chính?
- Nguồn kế hoạch: theo ngày, tháng, vùng, kênh hay sản phẩm?
- Thời điểm cập nhật và ngày dữ liệu mới nhất.

Giả sử mô hình có:

| Bảng | Vai trò | Grain/khóa chính |
|---|---|---|
| FactSales | Giao dịch bán hàng | Một dòng cho mỗi dòng hàng trong đơn; SalesLineID |
| FactSalesTarget | Kế hoạch bán hàng | Một dòng cho mỗi kỳ-vùng-kênh |
| DimDate | Ngày | Một dòng mỗi ngày |
| DimRegion | Khu vực | Một dòng mỗi vùng |
| DimChannel | Kênh | Một dòng mỗi kênh |
| DimProduct | Sản phẩm | Một dòng mỗi sản phẩm hoặc phiên bản sản phẩm |
| DimCustomer | Khách hàng | Một dòng mỗi khách hàng |

Kế hoạch và giao dịch thường có grain khác nhau. Không nối trực tiếp FactSales với FactSalesTarget theo một cột không duy nhất rồi cộng số liệu; hãy để cả hai fact dùng chung các dimension phù hợp và định nghĩa measure riêng.

### 4.1. Bộ measure tối thiểu

Ví dụ DAX dưới đây giả định FactSales có NetSalesVnd, CostVnd, OrderID; FactSalesTarget có TargetVnd. Tên cột cần được điều chỉnh theo semantic model thực tế.

```dax
Net Sales =
SUM ( FactSales[NetSalesVnd] )
```

```dax
Gross Profit =
[Net Sales] - SUM ( FactSales[CostVnd] )
```

```dax
Gross Margin % =
DIVIDE ( [Gross Profit], [Net Sales] )
```

```dax
Orders =
DISTINCTCOUNT ( FactSales[OrderID] )
```

```dax
Average Order Value =
DIVIDE ( [Net Sales], [Orders] )
```

```dax
Sales Target =
SUM ( FactSalesTarget[TargetVnd] )
```

```dax
Sales Variance =
[Net Sales] - [Sales Target]
```

```dax
Sales Attainment % =
DIVIDE ( [Net Sales], [Sales Target] )
```

Không tính biên lợi nhuận bằng trung bình cộng tỷ lệ của các vùng hoặc sản phẩm. Tổng biên lợi nhuận phải được tính bằng tổng lợi nhuận gộp chia tổng doanh thu trong filter context.

Nếu KPI tăng trưởng được đưa lên trang tổng quan, cần định nghĩa kỳ so sánh rõ ràng và xử lý trường hợp kỳ trước bằng 0 hoặc blank. Không đặt nhãn “tăng trưởng” cho một measure chỉ lấy chênh lệch tuyệt đối.

## 5. Phác thảo trang tổng quan

Trang tổng quan cần trả lời nhanh bốn câu hỏi:

1. Kết quả hiện tại là bao nhiêu?
2. Kết quả so với mục tiêu hoặc kỳ trước ra sao?
3. Xu hướng đang đi theo hướng nào?
4. Khu vực nào cần chú ý trước?

Một bố cục thực tế cho canvas 16:9:

```text
+------------------------------------------------------------------+
| TÊN BÁO CÁO       Kỳ báo cáo       Bộ lọc chính       Cập nhật lúc |
+------------------------------------------------------------------+
| Doanh thu | Đạt kế hoạch | Biên LN | Đơn hàng | Tăng trưởng       |
| KPI 1     | KPI 2        | KPI 3   | KPI 4    | KPI 5             |
+------------------------------------+-----------------------------+
| Xu hướng doanh thu và kế hoạch     | Đóng góp theo vùng          |
| Line chart                         | Bar chart                   |
|                                    |                             |
+------------------------------------+-----------------------------+
| Kênh bán hàng / cơ cấu             | Điểm cần chú ý              |
| Stacked bar hoặc bar chart         | Ngoại lệ, cảnh báo, ghi chú |
+------------------------------------+-----------------------------+
| Điều hướng: Tổng quan | Điều tra | Hướng dẫn | Định nghĩa KPI        |
+------------------------------------------------------------------+
```

Đây là phác thảo cấu trúc, không phải tỷ lệ pixel cố định. Khi triển khai, dùng grid nhất quán, khoảng trắng đủ rộng và kiểm tra trên kích thước màn hình thực tế.

### 5.1. Header và ngữ cảnh báo cáo

Header nên cho người xem biết:

- Báo cáo đang nói về chỉ số nào và phạm vi kinh doanh nào.
- Kỳ đang được chọn.
- Bộ lọc chính đang áp dụng.
- Thời điểm dữ liệu được làm mới gần nhất.
- Người xem đang ở trang nào.

Ngày cập nhật phải phản ánh lần refresh dữ liệu thành công hoặc timestamp từ pipeline đáng tin cậy. Không dùng NOW() trong measure như thể nó là thời điểm dữ liệu được tải; NOW() phản ánh thời điểm đánh giá, không nhất thiết là thời điểm refresh nguồn.

### 5.2. Dải KPI

Chọn khoảng 4–6 KPI quan trọng nhất cho vai trò chính của trang. Mỗi thẻ KPI nên có:

- Tên ngắn, đúng định nghĩa.
- Giá trị hiện tại và đơn vị.
- So sánh với mục tiêu hoặc kỳ trước.
- Tín hiệu trạng thái nếu có ngưỡng được phê duyệt.
- Tooltip hoặc liên kết tới định nghĩa KPI khi tên dễ gây hiểu nhầm.

Ví dụ:

| KPI | Giá trị chính | Dòng so sánh |
|---|---:|---|
| Doanh thu thuần | 3,60 tỷ | 98,6% kế hoạch |
| Lợi nhuận gộp | 739,5 triệu | Biên lợi nhuận 20,5% |
| Đơn hàng | 18.420 | +4,2% so với cùng kỳ |
| Giá trị đơn trung bình | 195.440 | -1,8% so với cùng kỳ |
| Tăng trưởng doanh thu | +2,1% | So với cùng kỳ |

Các số liệu chỉ là ví dụ minh họa. Không dùng màu xanh/đỏ chỉ vì một số tăng hoặc giảm; hướng tốt/xấu phụ thuộc ý nghĩa KPI. Chi phí tăng có thể là tín hiệu xấu, doanh thu tăng thường là tín hiệu tốt, còn tồn kho tăng cần được đánh giá theo mục tiêu.

### 5.3. Xu hướng theo thời gian

Line chart phù hợp để xem doanh thu theo ngày, tuần hoặc tháng. Nếu có mục tiêu, có thể thêm đường kế hoạch hoặc dùng combo chart với quy mô hiển thị phù hợp.

Nên:

- Dùng cùng một thang đo khi so sánh thực tế và kế hoạch.
- Làm rõ khoảng thời gian và mức tổng hợp.
- Tránh quá nhiều đường trong một biểu đồ.
- Giữ khoảng trống khi không có dữ liệu nếu zero không phải kết quả thực.
- Chỉ hiển thị nhãn dữ liệu ở điểm quan trọng hoặc tooltip để tránh rối.

Nếu báo cáo có nhiều năm, dùng Date dimension và khóa sắp xếp thời gian. Không sắp xếp tên tháng theo alphabet.

### 5.4. Đóng góp theo vùng hoặc kênh

Bar chart thường dễ so sánh thứ hạng giữa các vùng hơn pie chart khi có nhiều nhóm. Dùng một visual để trả lời một câu hỏi: vùng nào có doanh thu lớn nhất, vùng nào lệch kế hoạch nhiều nhất hoặc kênh nào đang giảm.

Không dùng biểu đồ doanh thu để suy luận vùng có hiệu quả tốt nhất nếu quy mô vùng khác nhau. Có thể cần thêm attainment, margin hoặc doanh thu trên mỗi cửa hàng để đánh giá hiệu quả.

### 5.5. Khu vực cảnh báo

Một khung “Điểm cần chú ý” nên chỉ liệt kê một số ngoại lệ có hành động rõ, ví dụ:

- Vùng có doanh thu thấp hơn kế hoạch nhiều nhất.
- Kênh có tăng trưởng âm hai kỳ liên tiếp.
- Nhóm hàng có doanh thu tăng nhưng biên lợi nhuận giảm.
- Dữ liệu vùng chưa cập nhật đúng SLA.

Mỗi cảnh báo nên có tiêu chí, kỳ, giá trị ảnh hưởng và đường đi tới trang điều tra. Tránh dùng cảnh báo chỉ dựa trên màu sắc mà không nói điều gì đã xảy ra.

## 6. Phác thảo trang điều tra nguyên nhân

Trang điều tra dành cho quản lý và nhà phân tích. Nó bắt đầu từ một câu hỏi cụ thể như “Vì sao doanh thu thấp hơn kế hoạch?” hoặc “Kênh nào làm biên lợi nhuận giảm?”.

Bố cục gợi ý:

```text
+------------------------------------------------------------------+
| ĐIỀU TRA NGUYÊN NHÂN     Ngữ cảnh đang chọn / Nút xóa bộ lọc      |
+------------------------------------------------------------------+
| Bộ lọc: Kỳ | Vùng | Kênh | Danh mục | Sản phẩm                    |
+------------------------------------------------------------------+
| KPI trong phạm vi lọc: Doanh thu | Target | Variance | Margin     |
+------------------------------------+-----------------------------+
| Phân rã chênh lệch                 | Xu hướng theo thời gian     |
| Decomposition tree / Bar chart     | Line chart                  |
+------------------------------------+-----------------------------+
| Bảng xếp hạng nhóm đóng góp        | Chi tiết và ngoại lệ        |
| Matrix có variance/conditional    | Bảng giao dịch hoặc tooltip |
| formatting                         |                             |
+------------------------------------------------------------------+
| Quay lại tổng quan | Mở chi tiết vùng/sản phẩm | Định nghĩa KPI     |
+------------------------------------------------------------------+
```

Trang này cần cho người xem kiểm tra giả thuyết, không chỉ xem thêm nhiều số. Một số thành phần hữu ích:

- Bar chart xếp hạng nhóm theo chênh lệch so với mục tiêu.
- Decomposition tree để lần lượt phân rã theo Region, Channel, Category và Product.
- Waterfall để giải thích cầu nối từ kế hoạch sang thực tế khi có các thành phần biến động được định nghĩa.
- Matrix để xem giá trị, variance và attainment ở nhiều cấp.
- Scatter chart để tìm nhóm có quy mô lớn nhưng biên lợi nhuận thấp hoặc tăng trưởng bất thường.
- Drill-through để mở chi tiết vùng, cửa hàng, sản phẩm hoặc khách hàng.

Không cần đưa tất cả visual này lên cùng một trang. Chọn các công cụ cần thiết cho câu hỏi điều tra cụ thể.

### 6.1. Phân rã từ chỉ số tổng đến yếu tố đóng góp

Ví dụ, doanh thu thấp hơn kế hoạch 50 triệu. Trang điều tra có thể giúp lần theo:

1. Vùng nào đóng góp nhiều nhất vào khoảng thiếu?
2. Trong vùng đó, kênh nào thấp hơn kế hoạch?
3. Trong kênh đó, danh mục nào giảm?
4. Một vài sản phẩm chủ lực hay toàn bộ danh mục cùng giảm?
5. Đây là giảm số lượng, giá bán, cơ cấu sản phẩm hay dữ liệu chưa đủ?

Decomposition tree cho phép người dùng chọn thứ tự phân rã. Tuy nhiên, kết quả phụ thuộc measure, các trường được đưa vào Explain by và cách mô hình dữ liệu truyền filter. Cần xác minh các nhánh có thể giải thích được bằng dữ liệu và định nghĩa nghiệp vụ.

### 6.2. Matrix dùng để xác minh, không phải thay thế mọi biểu đồ

Matrix phù hợp khi người dùng cần so sánh nhiều chiều hoặc đọc con số chính xác. Có thể dùng:

| Vùng | Doanh thu | Kế hoạch | Chênh lệch | Đạt kế hoạch |
|---|---:|---:|---:|---:|
| Bắc | 1,20 tỷ | 1,10 tỷ | +100 triệu | 109,1% |
| Nam | 1,05 tỷ | 1,20 tỷ | -150 triệu | 87,5% |
| Trung | 0,60 tỷ | 0,55 tỷ | +50 triệu | 109,1% |
| Mekong | 0,75 tỷ | 0,80 tỷ | -50 triệu | 93,8% |
| **Tổng** | **3,60 tỷ** | **3,65 tỷ** | **-50 triệu** | **98,6%** |

Conditional formatting nên hỗ trợ so sánh, không thay thế giá trị số. Giữ dấu cộng/trừ, đơn vị và tiêu đề cột rõ ràng. Đảm bảo tổng attainment được tính từ tổng doanh thu chia tổng kế hoạch, không phải trung bình cộng attainment của các vùng.

## 7. Điều chỉnh nội dung theo từng vai trò

Có thể dùng cùng một trang tổng quan nhưng thay thứ tự hoặc mức chi tiết theo nhóm người dùng. Nếu nhu cầu khác biệt lớn, hãy tạo các report/app audience riêng thay vì nhồi nhiều biến thể vào một trang.

| Thành phần | Lãnh đạo | Quản lý vùng/kênh | Nhà phân tích |
|---|---|---|---|
| KPI đầu trang | Doanh thu, lợi nhuận, tăng trưởng, đạt kế hoạch | Doanh thu vùng, target, margin, đơn hàng | Measure đang điều tra, variance, số dòng ảnh hưởng |
| Phạm vi mặc định | Toàn doanh nghiệp | Vùng/kênh phụ trách | Tập dữ liệu được phân quyền |
| Visual chính | KPI, trend, đóng góp vùng | Xếp hạng vùng/cửa hàng, trend, target | Decomposition, matrix, scatter, detail |
| Tương tác | Chọn kỳ, chuyển trang điều tra | Lọc vùng/kênh, drill-through cửa hàng | Phân rã nhiều cấp, xem tooltip và dòng chi tiết |
| Mức chi tiết | Tổng hợp | Nhóm vận hành | Giao dịch hoặc bản ghi phù hợp |
| Câu hỏi tiếp theo | Nên ưu tiên hành động nào? | Đơn vị nào cần can thiệp? | Yếu tố nào giải thích biến động? |

### 7.1. Vai trò lãnh đạo

Đặt KPI tổng hợp và xu hướng lên đầu. Hạn chế slicer chi tiết; giữ bộ lọc kỳ và một vài phân nhóm quan trọng. Tập trung vào ngoại lệ có ảnh hưởng lớn và khả năng chuyển sang trang điều tra.

### 7.2. Vai trò quản lý

Đặt vùng hoặc kênh được phụ trách làm ngữ cảnh mặc định. Cho phép so sánh cửa hàng, nhóm sản phẩm và tiến độ kế hoạch. Cần hiển thị rõ phạm vi đang lọc để quản lý không nhầm kết quả vùng mình với toàn doanh nghiệp.

### 7.3. Vai trò nhà phân tích

Cho phép đi sâu hơn bằng các bộ lọc, bảng phân rã và chi tiết. Tuy nhiên, không nên để trang phân tích mặc định chứa hàng chục slicer và hàng nghìn dòng giao dịch. Dùng drill-through hoặc trang chi tiết riêng khi cần xem hồ sơ cụ thể.

## 8. Bộ lọc và tương tác phải có chủ đích

Slicer hữu ích khi người xem cần chủ động thay đổi phạm vi phân tích. Các slicer phổ biến:

- Fiscal Year/Date.
- Region.
- Channel.
- Product Category.
- Customer Segment.

Chọn số lượng bộ lọc vừa đủ. Nếu mỗi visual có một bộ lọc riêng hoặc slicer quá nhiều, người xem khó hiểu vì sao các số liệu không còn cùng phạm vi.

### 8.1. Đồng bộ slicer giữa các trang

Dùng **Sync slicers** khi cùng một lựa chọn cần được giữ giữa trang tổng quan và trang điều tra. Ví dụ, người xem chọn FY2026 và Region = South ở trang tổng quan; khi chuyển sang trang điều tra, hai bộ lọc này tiếp tục có hiệu lực.

Không đồng bộ mọi slicer theo mặc định. Một slicer chỉ phục vụ phân tích cục bộ có thể không cần ảnh hưởng trang khác. Kiểm tra cả trạng thái hiển thị và trạng thái đồng bộ trong Sync slicers pane.

### 8.2. Edit interactions

Power BI cho phép kiểm soát visual nào bị lọc, được highlight hoặc không bị ảnh hưởng khi người dùng chọn một điểm dữ liệu.

Ví dụ:

- Chọn một vùng trên bar chart có thể lọc KPI và bảng bên dưới.
- Chọn một tháng trên line chart có thể lọc bảng chi tiết theo tháng.
- Một visual tham chiếu tổng doanh thu toàn công ty có thể được cấu hình không nhận tương tác từ một visual phân nhóm, nếu đó là ý định nghiệp vụ.

Hãy kiểm tra từng tương tác. Một visual không phản ứng khi người dùng chọn dữ liệu có thể bị hiểu nhầm là lỗi hoặc số liệu không đồng nhất.

### 8.3. Nút xóa bộ lọc và trạng thái mặc định

Nếu trang điều tra có nhiều slicer, cung cấp nút **Đặt lại bộ lọc** bằng bookmark đã cấu hình. Bookmark nên lưu đúng trạng thái cần khôi phục và không vô tình lưu lựa chọn cá nhân ngoài ý muốn.

Đặt tiêu đề động hoặc nhãn phạm vi để người xem biết trang đang lọc theo kỳ/vùng nào. Tránh để người xem phải đoán trạng thái hiện tại.

## 9. Drill-down, drill-through, tooltip và điều hướng

Các cơ chế này giúp báo cáo có chiều sâu mà không phải đặt mọi cấp chi tiết trên cùng một trang.

### 9.1. Drill-down

Drill-down đi theo hierarchy trong cùng visual, ví dụ:

Region → City → Store.

Hoặc:

Category → Subcategory → Product.

Dùng khi các cấp có quan hệ phân cấp rõ và người xem muốn mở rộng/thu gọn trực tiếp trong biểu đồ.

### 9.2. Drill-through

Drill-through chuyển sang một trang khác và truyền filter context của đối tượng đang chọn. Ví dụ, từ hàng Region = South trong matrix, người xem mở trang “Chi tiết vùng” với Region = South được truyền sang.

Trang drill-through nên có:

- Tên đối tượng đang xem và bộ lọc nhận được.
- KPI chính trong phạm vi đối tượng.
- Xu hướng theo thời gian.
- Phân rã theo kênh/danh mục.
- Bảng chi tiết phù hợp với quyền xem.
- Nút Back để quay lại trang nguồn.

Không nên dùng drill-through để vượt qua RLS. Filter context chỉ thu hẹp hoặc truyền lựa chọn; RLS vẫn phải giới hạn các dòng được phép truy cập.

### 9.3. Tooltip page

Tooltip page hiển thị thông tin bổ sung khi rê chuột lên điểm dữ liệu. Ví dụ, khi rê lên một vùng có thể xem doanh thu, kế hoạch, variance, biên lợi nhuận và xu hướng gần đây.

Tooltip nên ngắn và phục vụ một câu hỏi cụ thể. Không đưa một dashboard thu nhỏ đầy đủ vào tooltip.

### 9.4. Page navigation và bookmark

Page navigation phù hợp khi cần chuyển giữa Tổng quan và Điều tra. Bookmark hữu ích cho:

- Đặt lại bộ lọc.
- Mở/đóng panel hướng dẫn.
- Chuyển giữa chế độ biểu đồ và bảng.
- Hiển thị chú giải hoặc phần định nghĩa KPI.

Đặt tên bookmark theo hành động người dùng, ví dụ “Hiện hướng dẫn bộ lọc”, thay vì tên kỹ thuật khó hiểu.

## 10. Lưới bố cục, thứ bậc thị giác và màu sắc

Một trang dễ đọc thường có thứ bậc:

1. Tiêu đề và phạm vi báo cáo.
2. KPI quan trọng.
3. Xu hướng hoặc phân tích chính.
4. Phân nhóm và ngoại lệ.
5. Chi tiết và điều hướng.

Dùng lưới căn chỉnh nhất quán. Các thẻ KPI nên có cùng chiều cao; tiêu đề visual nên cùng vị trí; khoảng cách giữa các nhóm nên đủ để phân biệt nhưng không lãng phí không gian.

### 10.1. Màu sắc có ý nghĩa

- Dùng màu trung tính cho dữ liệu nền.
- Dành màu nhấn cho chuỗi hoặc KPI cần chú ý.
- Chỉ dùng đỏ/xanh khi quy tắc tốt/xấu đã rõ.
- Không dùng màu làm cách duy nhất để phân biệt trạng thái.
- Dùng màu nhất quán giữa các trang, ví dụ cùng một kênh luôn có cùng màu.

Nếu doanh thu tăng là tốt nhưng chi phí tăng là xấu, không thể dùng cùng một quy tắc “xanh khi tăng, đỏ khi giảm” cho mọi chỉ số.

### 10.2. Chữ, đơn vị và định dạng số

- Dùng tiêu đề ngắn, nêu rõ chỉ số và kỳ.
- Hiển thị đơn vị VND, nghìn, triệu hoặc tỷ nhất quán.
- Dùng số thập phân khi nó làm thay đổi quyết định; tránh quá nhiều chữ số.
- Dùng phần trăm cho tỷ lệ và phân biệt điểm phần trăm với phần trăm tăng trưởng.
- Tránh tiêu đề chỉ có tên kỹ thuật như “Measure 12”.

Ví dụ: “Doanh thu thuần (tỷ VND) – FY2026” dễ hiểu hơn “NetSales”.

## 11. Khả năng truy cập và trải nghiệm trên thiết bị

Báo cáo có thể được xem trên màn hình lớn, laptop, máy tính bảng hoặc điện thoại. Cần kiểm tra:

- Độ tương phản giữa chữ và nền.
- Cỡ chữ đủ đọc ở kích thước thực tế.
- Màu không phải tín hiệu duy nhất.
- Visual có tiêu đề, nhãn và tooltip có ý nghĩa.
- Thứ tự tab và tên nút dễ hiểu.
- Văn bản thay thế (alt text) cho visual khi phù hợp.
- Mobile layout được thiết kế riêng thay vì chỉ thu nhỏ toàn bộ trang.

Trong Power BI Desktop, dùng **Mobile layout** để sắp xếp các visual ưu tiên cho màn hình dọc. Trên điện thoại, có thể ưu tiên 3–4 KPI, xu hướng ngắn và cảnh báo; bảng ma trận rộng nên chuyển sang trang khác hoặc trải nghiệm phù hợp.

## 12. Hiệu năng và độ tin cậy của báo cáo

Một trang có nhiều visual, measure phức tạp, tương tác chéo và bảng chi tiết lớn có thể tải chậm. Khi thiết kế:

- Hạn chế số visual cần tải đồng thời.
- Tránh bảng hiển thị hàng nghìn dòng nếu không cần.
- Dùng measure và mô hình star schema có quan hệ rõ.
- Tránh lặp lại các phép tính tốn kém trong nhiều measure nếu có thể chuẩn hóa.
- Kiểm tra visual interactions để tránh truy vấn không cần thiết.
- Dùng Performance Analyzer để nhận biết visual hoặc truy vấn chậm.
- Kiểm tra thời gian tải trên môi trường gần với môi trường người dùng thật.

Độ tin cậy không chỉ là tốc độ. Trước khi phát hành, đối soát:

- Tổng doanh thu trên trang tổng quan với nguồn chuẩn.
- Tổng theo vùng/kênh với tổng toàn doanh nghiệp.
- KPI attainment với tổng doanh thu chia tổng kế hoạch.
- Biên lợi nhuận với tổng lợi nhuận chia tổng doanh thu.
- Kỳ báo cáo và thời điểm refresh.
- RLS bằng tài khoản thuộc từng vai trò.

## 13. Ví dụ hoàn chỉnh: điều tra doanh thu thấp hơn kế hoạch

Giả sử kỳ báo cáo có kết quả:

| Vùng | Doanh thu | Kế hoạch | Chênh lệch | Đạt kế hoạch |
|---|---:|---:|---:|---:|
| Bắc | 1,20 tỷ | 1,10 tỷ | +100 triệu | 109,1% |
| Nam | 1,05 tỷ | 1,20 tỷ | -150 triệu | 87,5% |
| Trung | 0,60 tỷ | 0,55 tỷ | +50 triệu | 109,1% |
| Mekong | 0,75 tỷ | 0,80 tỷ | -50 triệu | 93,8% |
| **Tổng** | **3,60 tỷ** | **3,65 tỷ** | **-50 triệu** | **98,6%** |

### 13.1. Trang tổng quan

Lãnh đạo nhìn thấy:

- Doanh thu thuần: 3,60 tỷ VND.
- Đạt kế hoạch: 98,6%.
- Chênh lệch: thiếu 50 triệu VND.
- Biên lợi nhuận gộp: 20,5% (giả định từ tổng lợi nhuận/tổng doanh thu).
- Vùng Nam có mức thiếu kế hoạch lớn nhất: 150 triệu VND.

Trang tổng quan không cần trình bày toàn bộ cửa hàng hoặc sản phẩm. Cảnh báo chính là “Vùng Nam thấp hơn kế hoạch 150 triệu VND”; người xem có thể chọn vùng này và chuyển sang trang điều tra.

### 13.2. Trang điều tra

Quản lý vùng chọn South. Trang điều tra giữ filter kỳ và vùng, sau đó hiển thị:

- Doanh thu South: 1,05 tỷ.
- Kế hoạch South: 1,20 tỷ.
- Chênh lệch: -150 triệu.
- Phân rã theo kênh.
- Xếp hạng danh mục/sản phẩm.
- Xu hướng theo tuần.
- Bảng cửa hàng có mức thiếu kế hoạch lớn.

Giả sử phần thiếu của South được phân rã như sau:

| Kênh | Chênh lệch so với kế hoạch |
|---|---:|
| Cửa hàng | -90 triệu |
| Online | -60 triệu |
| **Tổng** | **-150 triệu** |

Nhà phân tích có thể tiếp tục drill-through tới trang chi tiết kênh hoặc cửa hàng để xác định sản phẩm, thời điểm hoặc số đơn gây ra thay đổi.

Đây là cách thiết kế từ câu hỏi đến hành động: tổng quan xác định tín hiệu, điều tra tìm nhóm đóng góp, chi tiết cung cấp bằng chứng.

## 14. Bài thực hành độc lập: phác thảo hai trang cho báo cáo bán hàng

**Tình huống giả định riêng:** nhóm BI xây dựng một Power BI report cho ban điều hành, quản lý vùng và nhà phân tích. Dữ liệu có một dòng FactSales cho mỗi dòng hàng bán. FactSales có NetSalesVnd, CostVnd, OrderID, OrderDate, RegionKey, ChannelKey và ProductKey. FactSalesTarget có kế hoạch theo kỳ-vùng-kênh. Date, Region, Channel và Product là các dimension dùng chung.

### 14.1. Dữ liệu tổng hợp

| Vùng | Doanh thu | Kế hoạch | Biên lợi nhuận gộp |
|---|---:|---:|---:|
| Bắc | 1,20 tỷ | 1,10 tỷ | 24% |
| Nam | 1,05 tỷ | 1,20 tỷ | 19% |
| Trung | 0,60 tỷ | 0,55 tỷ | 22% |
| Mekong | 0,75 tỷ | 0,80 tỷ | 16% |

Tổng doanh thu là 3,60 tỷ; tổng kế hoạch là 3,65 tỷ. Vùng Nam thiếu 150 triệu và Mekong thiếu 50 triệu; Bắc và Trung vượt tổng cộng 150 triệu. Tổng toàn doanh nghiệp thiếu 50 triệu.

### 14.2. Nhiệm vụ

1. Viết persona ngắn cho lãnh đạo, quản lý vùng và nhà phân tích.
2. Nêu ba câu hỏi mà trang tổng quan phải trả lời.
3. Chọn 4–6 KPI cho dải đầu trang và ghi rõ định nghĩa.
4. Vẽ bố cục trang tổng quan với header, KPI, xu hướng, đóng góp và cảnh báo.
5. Vẽ bố cục trang điều tra để phân tích chênh lệch doanh thu theo vùng, kênh và danh mục.
6. Chọn visual phù hợp cho từng câu hỏi; giải thích vì sao chọn bar, line, matrix, waterfall hoặc decomposition tree.
7. Xác định slicer nào cần đồng bộ giữa hai trang và slicer nào chỉ dùng cục bộ.
8. Thiết kế luồng drill-through từ vùng tới kênh hoặc cửa hàng.
9. Nêu cách kiểm thử RLS cho quản lý vùng.
10. Lập checklist đối soát KPI và kiểm tra trải nghiệm trước khi phát hành.

### 14.3. Gợi ý tự đối chiếu

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng doanh thu | 3,60 tỷ VND |
| Tổng kế hoạch | 3,65 tỷ VND |
| Chênh lệch | -50 triệu VND |
| Đạt kế hoạch | 98,6% |
| Chênh lệch vùng Nam | -150 triệu VND |
| Chênh lệch vùng Mekong | -50 triệu VND |
| Tổng chênh lệch các vùng | -50 triệu VND |

Một phương án thiết kế hợp lý:

- Trang tổng quan dành cho lãnh đạo: doanh thu, attainment, margin, tăng trưởng, trend và cảnh báo vùng Nam.
- Trang điều tra dành cho quản lý/analyst: bộ lọc kỳ-vùng-kênh, variance theo vùng/kênh, decomposition tree và matrix chi tiết.
- Trang drill-through vùng: KPI vùng, xu hướng, kênh, danh mục và cửa hàng.
- RLS kiểm soát dòng vùng được xem; ẩn trang không thay thế RLS.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Đưa mọi KPI lên trang đầu | Người xem không biết ưu tiên gì | Chọn KPI theo quyết định quan trọng nhất |
| Dùng một trang cho mọi vai trò | Lãnh đạo quá nhiều chi tiết, analyst thiếu công cụ | Tách trang theo nhiệm vụ hoặc tạo audience phù hợp |
| Dùng quá nhiều slicer | Tăng tải nhận thức và khó kiểm soát filter context | Giữ bộ lọc chính, đưa bộ lọc chuyên sâu sang trang điều tra |
| Dùng pie chart cho nhiều nhóm | Khó so sánh chênh lệch nhỏ | Dùng bar chart có sắp xếp |
| Chỉ dùng màu đỏ/xanh | Người mù màu hoặc người in trắng đen khó đọc | Kết hợp nhãn, ký hiệu và giá trị |
| Ẩn trang để bảo mật | Người dùng có thể vẫn truy cập dữ liệu qua model/visual khác | Dùng RLS và kiểm thử quyền |
| Không hiển thị trạng thái filter | Người xem hiểu nhầm phạm vi số liệu | Hiển thị nhãn kỳ/vùng đang chọn |
| Đồng bộ mọi slicer | Lựa chọn cục bộ gây ảnh hưởng trang khác | Chỉ sync slicer dùng chung |
| Drill-through không có nút quay lại | Người dùng mất ngữ cảnh điều hướng | Thêm Back và tiêu đề đối tượng |
| Matrix quá rộng | Khó đọc trên laptop/điện thoại | Giảm cột, dùng drill-through và mobile layout |
| KPI không có định nghĩa | Mỗi nhóm hiểu một cách | Có tooltip hoặc trang glossary |
| Không kiểm tra tổng | Tổng vùng không khớp KPI toàn công ty | Đối soát theo hierarchy và nguồn |

## 16. Checklist trước khi phát hành report

- [ ] Đã xác định người xem chính và quyết định họ cần đưa ra.
- [ ] Mỗi trang có một nhiệm vụ rõ ràng.
- [ ] Trang tổng quan ưu tiên tình hình, xu hướng, mục tiêu và cảnh báo.
- [ ] Trang điều tra hỗ trợ phân rã theo các chiều nghiệp vụ cần thiết.
- [ ] KPI có định nghĩa, đơn vị, kỳ và measure chuẩn.
- [ ] Grain fact và grain kế hoạch đã được kiểm tra.
- [ ] Tổng KPI khớp với nguồn kiểm soát.
- [ ] Filter mặc định và trạng thái filter được hiển thị rõ.
- [ ] Slicer chỉ được đồng bộ khi cần thiết.
- [ ] Visual interactions đã được kiểm thử.
- [ ] Drill-down, drill-through, tooltip và Back hoạt động đúng.
- [ ] Không dùng ẩn trang hoặc visual làm biện pháp bảo mật.
- [ ] RLS được kiểm thử bằng tài khoản của từng vai trò.
- [ ] Màu sắc có ý nghĩa và không phải tín hiệu duy nhất.
- [ ] Chữ, đơn vị, định dạng số và tiêu đề nhất quán.
- [ ] Mobile layout được kiểm tra nếu có người dùng trên điện thoại.
- [ ] Performance Analyzer đã được dùng để tìm visual chậm.
- [ ] Thời điểm refresh phản ánh dữ liệu thực sự đã tải thành công.
- [ ] Có hướng dẫn định nghĩa KPI và liên hệ hỗ trợ.

**Kết luận:** Trang tổng quan giúp người xem nhận biết kết quả và điểm cần chú ý; trang điều tra giúp lần theo chênh lệch tới nhóm đóng góp và bằng chứng chi tiết. Hãy thiết kế theo quyết định của từng vai trò, chuẩn hóa KPI và grain dữ liệu trước khi chọn visual, rồi tổ chức filter, drill-through và điều hướng thành một luồng dễ hiểu. Phân quyền dữ liệu phải được bảo vệ bằng RLS hoặc cơ chế phù hợp, không dựa vào việc ẩn trang. Một report tốt cần được kiểm tra cả số liệu, khả năng đọc, hiệu năng và trải nghiệm trên thiết bị thực tế.
