# Giảm số biểu đồ và tương tác thừa mà vẫn giữ khả năng điều tra

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt thông tin cần xem ngay trên trang tổng quan với thông tin chỉ cần khi điều tra sâu.
2. Giảm visual trùng lặp bằng cách chọn đúng loại biểu đồ, hierarchy, matrix, field parameter và tooltip.
3. Thiết kế trang drillthrough để mở chi tiết theo ngữ cảnh thay vì đặt mọi biểu đồ trên một trang.
4. Dùng Edit interactions để chỉ giữ các tương tác filter/highlight thực sự hỗ trợ câu hỏi phân tích.
5. Tổ chức slicer, filter pane, bookmark và điều hướng để người dùng luôn hiểu phạm vi dữ liệu đang xem.
6. Đánh giá tác động tới hiệu năng, khả năng đọc và trải nghiệm điều tra của báo cáo Power BI.
7. Kiểm thử trang tổng quan và luồng điều tra trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vấn đề: quá nhiều biểu đồ không đồng nghĩa với nhiều thông tin hơn

Một trang báo cáo có thể chứa nhiều biểu đồ doanh thu theo tháng, theo ngày, theo tuần, theo vùng, theo cửa hàng, theo sản phẩm, theo danh mục và theo nhân viên. Người dùng phải đọc nhiều hình, nhưng chưa chắc trả lời được câu hỏi quan trọng nhanh hơn.

Các dấu hiệu của trang báo cáo quá tải:

- Nhiều visual lặp lại cùng một measure nhưng chỉ khác cách nhóm dữ liệu.
- Mọi biểu đồ đều lọc hoặc highlight tất cả biểu đồ còn lại.
- Có nhiều slicer cùng ý nghĩa hoặc cùng lọc một trường.
- Người dùng phải cuộn qua nhiều visual mới tìm được KPI chính.
- Chi tiết giao dịch chiếm diện tích lớn dù chỉ một số ít người cần kiểm tra.
- Trang tải chậm vì nhiều truy vấn visual cùng chạy khi người dùng đổi một bộ lọc.

Mục tiêu thiết kế là **đặt thông tin cần ra quyết định ở lớp đầu tiên, đưa chi tiết điều tra vào đúng lúc người dùng cần**. Báo cáo vẫn phải cho phép đi từ KPI đến nguyên nhân, nhưng không cần hiển thị mọi cấp độ chi tiết cùng lúc.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học thuộc chương Hiệu năng Power BI, tập trung giảm visual và tương tác dư thừa mà vẫn giữ khả năng kiểm tra, giải thích và truy vết số liệu.

## 2. Bắt đầu từ câu hỏi kinh doanh

Trước khi thêm một visual, viết ra câu hỏi mà visual cần trả lời. Ví dụ với báo cáo bán hàng:

| Người dùng cần biết | Câu hỏi | Cách thể hiện phù hợp |
|---|---|---|
| Ban điều hành | Kết quả hiện tại có đạt mục tiêu không? | KPI card và so sánh với target |
| Quản lý kinh doanh | Doanh thu đang tăng hay giảm? | Line chart theo thời gian |
| Trưởng ngành hàng | Danh mục nào đóng góp nhiều nhất? | Bar chart xếp hạng danh mục |
| Quản lý vùng | Vùng nào cần điều tra? | Bar chart theo vùng, có drillthrough |
| Analyst | Những sản phẩm nào tạo ra biến động? | Matrix hoặc trang chi tiết sản phẩm |

Một visual chỉ nên xuất hiện khi nó trả lời một câu hỏi riêng hoặc hỗ trợ một thao tác điều tra rõ ràng. Nếu hai biểu đồ truyền đạt cùng thông tin, giữ biểu đồ dễ đọc và hữu ích hơn.

### 2.1. Phân loại thông tin theo mức độ cần thiết

- **Tầng 1 — Theo dõi:** KPI, xu hướng tổng thể, chênh lệch so với mục tiêu.
- **Tầng 2 — Chẩn đoán:** nhóm sản phẩm, vùng, kênh hoặc tháng tạo ra thay đổi.
- **Tầng 3 — Điều tra:** sản phẩm, cửa hàng, khách hàng hoặc giao dịch cụ thể.

Tầng 1 cần hiện ngay. Tầng 2 có thể dùng ít visual có khả năng lọc/drill. Tầng 3 nên mở qua drillthrough, tooltip hoặc trang chi tiết theo ngữ cảnh.

## 3. Ví dụ dữ liệu mẫu và trang tổng quan gọn

Giả sử báo cáo bán hàng có dữ liệu tổng hợp sáu tháng đầu năm 2026. Đây là dữ liệu giả lập để minh họa thiết kế, không phải số liệu doanh nghiệp thực tế.

| Tháng | Doanh thu thuần |
|---|---:|
| Tháng 1 | 180.000.000 |
| Tháng 2 | 190.000.000 |
| Tháng 3 | 210.000.000 |
| Tháng 4 | 205.000.000 |
| Tháng 5 | 225.000.000 |
| Tháng 6 | 240.000.000 |
| **Tổng** | **1.250.000.000 VND** |

Các lát cắt khác của cùng bộ dữ liệu:

| Danh mục | Doanh thu |
|---|---:|
| Beverage | 500.000.000 |
| Equipment | 300.000.000 |
| Accessories | 450.000.000 |
| **Tổng** | **1.250.000.000 VND** |

| Khu vực | Doanh thu |
|---|---:|
| North | 480.000.000 |
| Central | 250.000.000 |
| South | 520.000.000 |
| **Tổng** | **1.250.000.000 VND** |

Giả sử có 500 đơn hàng, lợi nhuận gộp 375.000.000 VND. Khi đó:

- Doanh thu thuần: 1.250.000.000 VND.
- Số đơn: 500.
- Giá trị đơn trung bình: 2.500.000 VND/đơn.
- Biên lợi nhuận gộp: 30%.

### 3.1. Bố cục trang Tổng quan

Trang Tổng quan có thể chỉ cần:

1. Một hàng 3–4 KPI card: Doanh thu, Số đơn, Giá trị đơn trung bình, Biên lợi nhuận.
2. Một line chart: xu hướng doanh thu theo tháng.
3. Một bar chart: doanh thu theo danh mục.
4. Một bar chart: doanh thu theo khu vực.
5. Một slicer thời gian và một slicer khu vực nếu chúng thực sự cần thiết cho người dùng.

Đây là khoảng 6–8 visual tùy cách nhóm KPI. Không cần thêm biểu đồ theo ngày, tuần, cửa hàng, sản phẩm và nhân viên trên cùng trang nếu người dùng có thể mở chúng qua drillthrough hoặc trang chi tiết.

~~~mermaid
flowchart TB
    F["Bộ lọc chung<br/>Năm • Khu vực"]
    K["KPI<br/>Doanh thu • Số đơn<br/>AOV • Biên lợi nhuận"]
    T["Xu hướng doanh thu theo tháng"]
    C["Doanh thu theo danh mục"]
    R["Doanh thu theo khu vực"]
    F --> K
    F --> T
    F --> C
    F --> R
    C -. "Drillthrough" .-> P["Chi tiết sản phẩm"]
    R -. "Drillthrough" .-> G["Chi tiết khu vực"]
~~~

Trang đầu trả lời “điều gì đang xảy ra?”. Khi người dùng phát hiện danh mục hoặc khu vực bất thường, họ mở trang chi tiết để trả lời “vì sao?”.

### 3.2. Measure cơ sở

Sử dụng explicit measures để các visual dùng chung định nghĩa KPI:

~~~dax
Net Sales =
    SUM(Sales[NetSales])
~~~

~~~dax
Order Count =
    DISTINCTCOUNT(Sales[OrderID])
~~~

~~~dax
Average Order Value =
    DIVIDE([Net Sales], [Order Count])
~~~

Measure lợi nhuận gộp cơ sở trong ví dụ:

~~~dax
Gross Profit =
    SUM(Sales[GrossProfit])
~~~

~~~dax
Gross Margin % =
    DIVIDE([Gross Profit], [Net Sales])
~~~

Các measure là ví dụ theo giả định mô hình đã có cột NetSales và GrossProfit ở fact Sales. Định nghĩa đơn hàng, doanh thu thuần và lợi nhuận phải được chuẩn hóa trong semantic model trước khi dùng trên báo cáo.

## 4. Chọn visual có khả năng trả lời nhiều câu hỏi

### 4.1. Dùng hierarchy thay cho nhiều biểu đồ riêng

Nếu người dùng thường xuyên đi từ Năm → Quý → Tháng, tạo hierarchy ngày và dùng một line chart có drill down. Không cần ba biểu đồ riêng chỉ để xem ba mức thời gian.

Tương tự, với địa lý hoặc tổ chức:

- Khu vực → Tỉnh/Thành → Cửa hàng.
- Ngành hàng → Danh mục → Sản phẩm.
- Kênh → Nhóm chiến dịch → Chiến dịch.

Chỉ dùng hierarchy khi cấp cha/con có ý nghĩa phân cấp thật và người dùng cần đi theo thứ tự đó. Nếu các chiều độc lập, dùng slicer hoặc drillthrough riêng.

### 4.2. Dùng Matrix khi cần xem nhiều cấp độ

Matrix có thể thay thế nhiều bảng nhỏ lặp lại:

- Rows: Category → Product.
- Columns: Year hoặc Quarter.
- Values: Net Sales, Gross Profit, Gross Margin %.
- Bật expand/collapse để người dùng mở chi tiết khi cần.

Matrix phù hợp cho so sánh nhiều chỉ số và nhiều cấp độ, nhưng không nên đưa quá nhiều cột hoặc hàng vào cùng lúc. Dùng Top N, filter pane và conditional formatting có chọn lọc để giữ khả năng đọc.

### 4.3. Dùng Field Parameters để đổi chỉ số hoặc chiều phân tích

Field parameter có thể cho phép người dùng chọn một measure hoặc dimension để hiển thị trên cùng visual. Ví dụ, một biểu đồ xu hướng cho phép chuyển giữa Net Sales, Gross Profit và Order Count; hoặc chuyển trục giữa Category, Region và Channel.

Lợi ích:

- Giảm các biểu đồ gần như giống nhau.
- Giữ cùng một vị trí và cách đọc cho các chỉ số.
- Người dùng so sánh từng góc nhìn mà không cần chuyển trang.

Giới hạn:

- Không gộp các chỉ số có đơn vị rất khác nhau trên cùng một trục nếu không có format và cách đọc rõ ràng.
- Tên trường và tiêu đề phải phản ánh lựa chọn hiện tại.
- Cần kiểm tra dynamic format string và tooltip theo measure được chọn.
- Không dùng field parameter để thay thế một visual có dạng biểu diễn khác hẳn, ví dụ map so với line chart.

Các bước tạo field parameter cho measure:

1. Mở Modeling → New parameter → Fields.
2. Chọn các measure có cùng mục đích so sánh, ví dụ Net Sales, Gross Profit và Order Count.
3. Đặt tên parameter, bật Add slicer to this page nếu muốn tạo slicer tự động.
4. Dùng field parameter làm Values của một chart.
5. Kiểm tra tiêu đề, đơn vị và format khi chuyển lựa chọn.

Có thể tạo field parameter khác cho chiều phân tích, ví dụ Category, Region và Channel. Nên tách parameter measure và parameter dimension để người dùng hiểu rõ họ đang đổi chỉ số hay đổi cách nhóm dữ liệu.

### 4.4. Dùng Tooltip page cho thông tin bổ sung

Tooltip page cho phép hiển thị ngữ cảnh bổ sung khi người dùng rê chuột lên điểm dữ liệu, chẳng hạn:

- Doanh thu, lợi nhuận và biên lợi nhuận của một danh mục.
- Doanh thu hiện tại, cùng kỳ và mức thay đổi của một vùng.
- Top sản phẩm trong một tháng.

Tooltip giúp tránh đặt thêm một biểu đồ nhỏ trên trang chính nếu thông tin chỉ cần xem khi người dùng quan tâm đến một điểm cụ thể.

Không đặt bảng dữ liệu quá lớn hoặc nhiều visual nặng trong tooltip. Tooltip nên trả lời nhanh một câu hỏi phụ, không biến thành một trang dashboard thu nhỏ.

Các bước tạo Tooltip page:

1. Tạo trang mới và đặt tên, ví dụ `Tooltip - Danh mục`.
2. Trong Page information, bật **Allow use as tooltip**.
3. Trong Canvas settings/Page size, chọn loại **Tooltip**.
4. Đưa các trường ngữ cảnh cần thiết vào Tooltip fields, nếu cấu hình phiên bản yêu cầu.
5. Thêm một vài Card hoặc visual nhỏ, ví dụ Net Sales, Gross Profit và Gross Margin %.
6. Chọn bar chart nguồn, mở Format visual → General → Tooltips và chọn trang tooltip vừa tạo.
7. Rê chuột lên từng danh mục để kiểm tra dữ liệu tooltip nhận đúng filter context.

## 5. Đưa chi tiết vào Drillthrough thay vì nhân bản visual

Drillthrough cho phép người dùng mở một trang khác trong ngữ cảnh của điểm dữ liệu đã chọn. Đây là cách phù hợp để giữ trang tổng quan gọn mà vẫn hỗ trợ điều tra.

### 5.1. Tạo trang chi tiết sản phẩm

1. Tạo trang mới tên `Chi tiết sản phẩm`.
2. Trong phần Drill-through filters, thêm Product[Category] hoặc Product[ProductKey] tùy mức chi tiết cần điều tra.
3. Giữ tùy chọn Keep all filters nếu cần giữ các bộ lọc như năm và khu vực từ trang nguồn.
4. Đặt một số visual có mục đích: KPI sản phẩm, xu hướng doanh thu, bảng Top sản phẩm và chi tiết liên quan.
5. Thêm nút Back để quay về trang nguồn.
6. Từ bar chart danh mục trên trang Tổng quan, nhấp phải một danh mục và chọn Drill through → Chi tiết sản phẩm.

Trang đích chỉ cần tải khi người dùng yêu cầu điều tra. Không cần hiển thị toàn bộ bảng sản phẩm trên trang Tổng quan.

### 5.2. Giữ ngữ cảnh lọc cần thiết

Khi đi drillthrough, kiểm tra các trường cần giữ:

- Năm hoặc khoảng thời gian.
- Khu vực.
- Kênh bán hàng.
- Danh mục/sản phẩm đang được chọn.

Không giữ mọi bộ lọc một cách máy móc nếu chúng khiến trang chi tiết bị giao lọc rỗng hoặc khó hiểu. Trang đích nên hiển thị rõ ngữ cảnh nhận được, ví dụ “Danh mục: Beverage · Năm: 2026 · Khu vực: South”.

### 5.3. Trang chi tiết giao dịch

Nếu người dùng được phép kiểm tra từng giao dịch, tạo trang drillthrough riêng ở mức OrderID hoặc CustomerID. Chỉ đưa cột cần thiết vào bảng chi tiết. Không đưa thông tin cá nhân hoặc dữ liệu nhạy cảm lên trang chỉ vì người dùng có thể drillthrough; quyền truy cập vẫn phải được kiểm soát bằng RLS/OLS.

## 6. Giảm tương tác thừa bằng Edit interactions

Mặc định, một visual có thể lọc hoặc highlight các visual khác trên cùng trang. Điều này hữu ích khi các visual liên quan, nhưng có thể tạo nhiều hành vi khó đoán khi trang có nhiều biểu đồ.

### 6.1. Ba kiểu tương tác

Trong Power BI Desktop, chọn visual nguồn, mở **Format → Edit interactions** (tên/đường dẫn có thể khác theo phiên bản), rồi chọn hành vi cho từng visual đích:

| Hành vi | Ý nghĩa | Khi nên dùng |
|---|---|---|
| **Filter** | Giới hạn dữ liệu của visual đích theo lựa chọn ở visual nguồn | Khi người dùng cần xem các visual khác trong cùng phạm vi được chọn |
| **Highlight** | Làm nổi phần dữ liệu liên quan nhưng vẫn giữ phần nền để so sánh | Khi cần thấy đóng góp của một nhóm trong tổng thể, ví dụ một danh mục trong xu hướng tổng |
| **None** | Không cho visual nguồn tác động tới visual đích | Khi hai visual trả lời câu hỏi độc lập hoặc tương tác gây nhiễu |

### 6.2. Thiết kế ma trận tương tác

Không cần mọi visual lọc mọi visual khác. Ví dụ:

| Visual nguồn | KPI cards | Xu hướng tháng | Danh mục | Khu vực |
|---|---|---|---|---|
| Slicer Year | Filter | Filter | Filter | Filter |
| Slicer Region | Filter | Filter | Filter | Filter |
| Bar Danh mục | Filter | Highlight | Không tương tác | Filter |
| Bar Khu vực | Filter | Highlight | Filter | Không tương tác |
| Line Xu hướng | Filter | Không tương tác | Filter | Filter |

Đây là cấu hình minh họa. Quyết định cuối cùng dựa trên câu hỏi nghiệp vụ và cách người dùng cần điều tra.

Với 8 visual, nếu mọi visual đều tác động đến 7 visual còn lại, có thể có tới 8 × 7 = 56 cặp nguồn–đích có hướng cần xem xét. Không phải tất cả cặp đều tạo truy vấn nặng, nhưng số hành vi phải hiểu và kiểm thử sẽ tăng nhanh. Chọn lọc tương tác làm giảm độ phức tạp và tránh truy vấn không cần thiết khi người dùng click.

### 6.3. Quy trình Edit interactions

1. Chọn visual nguồn, ví dụ bar chart Danh mục.
2. Mở Edit interactions.
3. Trên từng visual đích, chọn Filter, Highlight hoặc None.
4. Lặp lại với các visual nguồn khác.
5. Thoát chế độ Edit interactions.
6. Click từng visual và xác nhận hành vi đúng như ma trận đã thiết kế.

Không chỉ kiểm tra bằng cách nhìn biểu tượng. Hãy thực sự click một danh mục, một vùng và một tháng để xem measure, tiêu đề và các visual liên quan phản hồi như dự kiến.

## 7. Tổ chức slicer và filter pane gọn hơn

### 7.1. Giữ slicer quan trọng trên canvas

Trang Tổng quan thường chỉ cần các bộ lọc phổ biến như Year, Region hoặc Scenario. Các bộ lọc ít dùng như Store, Salesperson, Channel hoặc Customer Segment có thể đưa vào Filter pane hoặc một trang chi tiết.

Không đặt hai slicer cho cùng một trường chỉ để tạo hai cách trình bày. Nếu cần cùng lựa chọn ở nhiều trang, dùng Sync slicers và chỉ hiển thị ở trang phù hợp.

### 7.2. Dùng bookmark cho panel bộ lọc

Có thể tạo một panel bộ lọc ẩn/hiện bằng Selection pane và bookmark:

1. Gom các slicer nâng cao vào một nhóm.
2. Dùng Selection pane để ẩn/hiện nhóm.
3. Tạo bookmark mở panel và đóng panel.
4. Nếu bookmark chỉ thay đổi hiển thị, tắt Data để không ghi đè lựa chọn slicer.
5. Gắn nút “Bộ lọc nâng cao” và “Đóng” vào bookmark tương ứng.

Như vậy người dùng có thể mở bộ lọc khi cần, còn trang mặc định giữ không gian cho KPI và biểu đồ chính.

### 7.3. Tránh bộ lọc trùng lặp và xung đột

Kiểm tra cả slicer, visual filter, page filter và report filter. Nếu cùng một trường bị lọc ở nhiều nơi, người dùng cần hiểu các điều kiện đang kết hợp ra sao. Hiển thị trạng thái lọc quan trọng bằng subtitle hoặc dynamic title khi slicer bị ẩn.

## 8. Tổ chức điều hướng theo luồng điều tra

Một cấu trúc báo cáo thường dễ sử dụng:

1. **Tổng quan:** kết quả và dấu hiệu cần chú ý.
2. **Phân tích:** nhóm, xu hướng và so sánh để tìm nguyên nhân.
3. **Chi tiết:** sản phẩm, khu vực, khách hàng hoặc giao dịch được chọn.

Có thể dùng page navigator hoặc button để chuyển trang. Nút Back của drillthrough nên được giữ riêng với nút điều hướng chung để người dùng không nhầm hai hành động.

Không tạo một trang cho mỗi biến thể nhỏ của cùng biểu đồ. Hãy dùng drill-down, field parameters hoặc slicer khi người dùng chỉ cần thay đổi chiều phân tích; tạo trang riêng khi câu hỏi và bố cục thực sự khác nhau.

## 9. Tác động tới hiệu năng và khả năng đọc

Giảm số visual có thể giúp giảm số truy vấn cần thực hiện khi mở trang hoặc thay đổi bộ lọc, nhưng không phải cứ ít visual hơn là báo cáo luôn nhanh. Một visual có DAX phức tạp, high-cardinality hoặc truy vấn DirectQuery chậm vẫn có thể là điểm nghẽn.

### 9.1. Các yếu tố nên kiểm soát

- Số visual trên mỗi trang và số visual cần tải cùng lúc.
- Độ phức tạp của measure và calculation group.
- Số trường high-cardinality trong trục, tooltip và slicer.
- Số tương tác Filter/Highlight không cần thiết.
- Custom visuals và visual truy vấn nguồn ngoài.
- DirectQuery latency và số truy vấn phát sinh khi click.
- Ảnh, shape, background và yếu tố trang trí không đóng góp vào quyết định.

### 9.2. Dùng Performance Analyzer

Trong Power BI Desktop:

1. Mở View → Performance Analyzer.
2. Chọn Start recording.
3. Chọn Refresh visuals để đo các visual trên trang.
4. Thử thay đổi slicer và click vào các biểu đồ để ghi nhận truy vấn phát sinh.
5. Xem thời gian theo từng visual, gồm DAX query, DirectQuery, visual display và phần xử lý khác tùy loại kết nối.
6. Xác định visual chậm nhất và kiểm tra measure, quan hệ, số lượng dữ liệu hoặc nguồn truy vấn.
7. Lặp lại sau khi thay đổi để so sánh trước/sau.

Không chỉ so sánh tổng thời gian tải trang. Ghi lại visual nào chậm, hành động nào kích hoạt truy vấn và kết quả người dùng nhận được.

### 9.3. Đo trước và sau

| Chỉ số kiểm tra | Trước tối ưu | Sau tối ưu | Cách đánh giá |
|---|---:|---:|---|
| Số visual trên trang Tổng quan | Ghi nhận | Ghi nhận | Có giảm visual trùng lặp không? |
| Thời gian tải trang | Đo | Đo | Cùng môi trường, cùng bộ lọc |
| Visual chậm nhất | Ghi tên/thời gian | Ghi tên/thời gian | Có loại được nút thắt không? |
| Số tương tác cần kiểm thử | Ghi nhận | Ghi nhận | Hành vi có đơn giản hơn không? |
| Số bước để xem chi tiết | Ghi nhận | Ghi nhận | Người dùng có còn điều tra được không? |

Không đặt mục tiêu giảm visual bằng mọi giá. Chỉ chấp nhận thay đổi khi người dùng vẫn tìm được câu trả lời và kiểm tra được nguyên nhân.

## 10. Khả năng đọc và khả năng tiếp cận

Trang ít visual nhưng bố cục không rõ vẫn khó sử dụng. Hãy bảo đảm:

- KPI quan trọng có nhãn, đơn vị và kỳ dữ liệu.
- Tiêu đề biểu đồ mô tả chỉ số và chiều phân tích.
- Màu sắc có ý nghĩa nhất quán; không dùng màu chỉ để trang trí.
- Không phụ thuộc duy nhất vào màu để phân biệt trạng thái.
- Thứ tự tab và tên visual có ý nghĩa cho người dùng bàn phím/screen reader.
- Font đủ lớn và độ tương phản phù hợp.
- Tooltip không che mất thông tin chính hoặc yêu cầu hover quá chính xác.
- Bố cục mobile được kiểm tra riêng nếu báo cáo được dùng trên điện thoại.

Nếu một visual bị loại khỏi trang, kiểm tra thông tin mà nó cung cấp có được giữ ở nơi khác dễ tìm hay không. Giảm clutter không được làm mất ngữ cảnh cần thiết.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhiều biểu đồ cùng thể hiện Net Sales theo các cấp thời gian | Người xem không biết biểu đồ nào là chuẩn | Dùng một hierarchy hoặc một visual có drill-down |
| Tất cả visual đều lọc lẫn nhau | Click một điểm làm cả trang thay đổi khó đoán | Thiết kế ma trận Edit interactions |
| Bảng giao dịch đặt trên trang Tổng quan | Trang nặng và KPI bị đẩy xuống | Dùng drillthrough tới trang chi tiết |
| Tooltip chứa quá nhiều biểu đồ | Hover chậm, khó đọc | Giữ tooltip ngắn, chỉ có vài KPI liên quan |
| Quá nhiều slicer hiển thị | Canvas bị chiếm chỗ | Đưa lọc nâng cao vào Filter pane hoặc panel bookmark |
| Dùng field parameter cho đơn vị không tương thích | Trục và format gây hiểu nhầm | Nhóm measure cùng đơn vị hoặc dùng format rõ ràng |
| Ẩn slicer nhưng không hiển thị trạng thái lọc | Người dùng không hiểu vì sao số liệu bị giới hạn | Dùng subtitle/dynamic title và nút mở panel lọc |
| Tối ưu bằng cách xóa visual điều tra | Người dùng không truy được nguyên nhân | Thay bằng drillthrough, tooltip hoặc trang chi tiết |
| Chỉ đếm visual, không đo truy vấn | Có thể bỏ sót visual DAX nặng | Dùng Performance Analyzer và kiểm tra nguồn |

## 12. Bài thực hành: thiết kế lại báo cáo bán hàng

Nhóm BI có báo cáo bán hàng với dữ liệu giả lập sáu tháng đầu năm 2026:

| Tháng | Doanh thu |
|---|---:|
| Tháng 1 | 180.000.000 |
| Tháng 2 | 190.000.000 |
| Tháng 3 | 210.000.000 |
| Tháng 4 | 205.000.000 |
| Tháng 5 | 225.000.000 |
| Tháng 6 | 240.000.000 |

Tổng doanh thu là 1.250.000.000 VND, có 500 đơn hàng và lợi nhuận gộp 375.000.000 VND. Doanh thu theo danh mục: Beverage 500.000.000, Equipment 300.000.000, Accessories 450.000.000 VND. Doanh thu theo khu vực: North 480.000.000, Central 250.000.000, South 520.000.000 VND.

Trang hiện tại có 14 visual: 4 KPI cards, 3 biểu đồ thời gian, 3 biểu đồ danh mục/sản phẩm, 2 biểu đồ khu vực và 2 bảng giao dịch. Mọi visual đều tương tác Filter với mọi visual khác.

**Yêu cầu:**

1. Đề xuất bố cục trang Tổng quan với số visual ít hơn nhưng vẫn trả lời được kết quả, xu hướng và nhóm đóng góp.
2. Xác định thông tin nào chuyển sang trang Chi tiết sản phẩm và Chi tiết khu vực.
3. Chọn hierarchy, Matrix, field parameter hoặc tooltip để thay thế visual trùng lặp.
4. Thiết kế ma trận tương tác Filter/Highlight/None giữa các visual chính.
5. Xác định slicer nào hiển thị trên canvas, slicer nào đưa vào panel nâng cao.
6. Mô tả luồng drillthrough từ danh mục hoặc khu vực tới trang chi tiết.
7. Đề xuất cách đo trước/sau bằng Performance Analyzer.
8. Nêu cách bảo đảm người dùng vẫn xem được chi tiết cần thiết sau khi giảm visual.

### Gợi ý tự đối chiếu

- Tổng doanh thu = **1.250.000.000 VND**.
- Giá trị đơn trung bình = 1.250.000.000 / 500 = **2.500.000 VND/đơn**.
- Biên lợi nhuận gộp = 375.000.000 / 1.250.000.000 = **30%**.
- Trang Tổng quan có thể gồm 3–4 KPI cards, một line chart theo tháng, một bar chart theo danh mục và một bar chart theo khu vực, cùng 1–2 slicer quan trọng.
- Trang Chi tiết sản phẩm dùng drillthrough theo Category/Product; trang Chi tiết khu vực dùng drillthrough theo Region.
- Bảng giao dịch không cần nằm ở trang đầu; chuyển sang trang chi tiết và chỉ giữ cột cần điều tra.
- Không bắt buộc mọi visual tương tác lẫn nhau. Ví dụ chọn danh mục có thể lọc KPI và bảng chi tiết, highlight xu hướng, nhưng không cần tác động ngược lại chính biểu đồ danh mục.
- Slicer Year/Region nên dùng dimension chung; các bộ lọc ít dùng có thể nằm trong panel bookmark hoặc Filter pane.
- Đo cùng môi trường, cùng dữ liệu và cùng bộ lọc trước/sau; kiểm tra cả thời gian tải lẫn số bước điều tra.

## 13. Checklist trước khi phát hành

### Câu hỏi và bố cục

- [ ] Mỗi visual trả lời một câu hỏi rõ ràng.
- [ ] Không có biểu đồ trùng lặp chỉ khác cách nhóm dữ liệu.
- [ ] KPI, xu hướng và nhóm đóng góp dễ tìm trên trang Tổng quan.
- [ ] Chi tiết điều tra được chuyển tới drillthrough/tooltip/trang chuyên biệt.
- [ ] Hierarchy chỉ dùng cho quan hệ phân cấp thực sự.
- [ ] Field parameter không trộn các chỉ số khác đơn vị một cách gây hiểu nhầm.

### Tương tác và bộ lọc

- [ ] Đã lập ma trận Filter/Highlight/None.
- [ ] Không mặc định cho mọi visual tương tác với mọi visual khác.
- [ ] Slicer quan trọng hiển thị rõ; slicer nâng cao có vị trí dễ tìm.
- [ ] Bookmark panel không ghi đè Data state ngoài ý muốn.
- [ ] Trang chi tiết nhận đúng ngữ cảnh drillthrough.
- [ ] Người dùng hiểu bộ lọc đang áp dụng, kể cả khi slicer bị ẩn.

### Hiệu năng và trải nghiệm

- [ ] Đã đo bằng Performance Analyzer trước và sau thay đổi.
- [ ] Đã kiểm tra visual chậm nhất và truy vấn phát sinh khi click.
- [ ] Không còn bảng giao dịch nặng trên trang tổng quan nếu không cần thiết.
- [ ] Tooltip đủ ngắn và hữu ích.
- [ ] Bố cục mobile, keyboard navigation và độ tương phản được xem xét.
- [ ] Người dùng vẫn có thể đi từ KPI đến chi tiết cần điều tra.

## Ghi nhớ

**Giảm visual bằng cách chuyển chi tiết sang đúng thời điểm và đúng ngữ cảnh, không phải bằng cách cắt bỏ khả năng điều tra.** Giữ KPI, xu hướng và nhóm đóng góp trên trang tổng quan; dùng hierarchy, Matrix, field parameter, tooltip và drillthrough cho phân tích sâu; thiết kế Filter/Highlight/None có chủ đích; sau đó đo lại bằng Performance Analyzer và kiểm thử luồng điều tra trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.
