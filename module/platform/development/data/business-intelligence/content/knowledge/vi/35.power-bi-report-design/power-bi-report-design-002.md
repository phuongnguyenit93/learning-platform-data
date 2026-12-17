# Chọn biểu đồ, thẻ KPI và ma trận cho từng câu hỏi kinh doanh

## 1. Chọn visual bắt đầu từ câu hỏi kinh doanh

Một báo cáo Power BI tốt giúp người xem trả lời một câu hỏi cụ thể và biết nên làm gì tiếp theo. Biểu đồ đẹp nhưng không trả lời đúng câu hỏi sẽ khiến người dùng mất thời gian hoặc hiểu sai kết quả.

Trước khi kéo một visual lên canvas, hãy xác định người xem đang cần:

- So sánh nhóm nào với nhóm nào?
- Theo dõi chỉ số thay đổi theo thời gian ra sao?
- Hiểu thành phần nào đóng góp vào tổng?
- Tìm nguyên nhân của chênh lệch?
- Xem một chỉ số có đạt mục tiêu không?
- Tra cứu chi tiết theo nhiều chiều?
- Xác định một đối tượng đang nằm ở đâu trong quy trình?

Mỗi dạng câu hỏi phù hợp với một nhóm visual khác nhau. Ví dụ:

- So sánh doanh thu giữa cửa hàng: biểu đồ thanh hoặc cột.
- Theo dõi doanh thu theo tháng: biểu đồ đường.
- Xem tỷ trọng ngành hàng trong tổng doanh thu: biểu đồ cột chồng 100% hoặc thanh chồng.
- Kiểm tra doanh thu so với mục tiêu: thẻ KPI hoặc biểu đồ kết hợp.
- Tra cứu doanh thu theo ngành hàng, danh mục con và sản phẩm: Matrix.
- Tìm cửa hàng có doanh thu thấp nhất: biểu đồ thanh đã sắp xếp giảm dần hoặc tăng dần theo mục tiêu phân tích.

Bài thuộc chương **Thiết kế báo cáo Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển câu hỏi kinh doanh thành dạng phân tích phù hợp.
2. Chọn biểu đồ thanh, cột, đường, vùng, chồng, phân tán, phễu và thác nước theo mục đích.
3. Phân biệt Card, KPI visual, Table và Matrix.
4. Thiết kế thẻ KPI có giá trị, mục tiêu, chênh lệch, kỳ báo cáo và trạng thái.
5. Dùng Matrix để xem dữ liệu theo hierarchy, subtotal và nhiều chiều.
6. Tổ chức bố cục trang báo cáo theo thứ tự câu hỏi.
7. Kiểm soát slicer, drill, tooltip và tương tác giữa các visual.
8. Tránh các cách trình bày gây hiểu nhầm như trục cắt, quá nhiều màu hoặc quá nhiều lát pie.
9. Kiểm tra số liệu và hành vi visual trước khi phát hành.
10. Chọn visual dựa trên quyết định cần hỗ trợ thay vì sở thích trình bày.

## 2. Phân loại câu hỏi trước khi chọn biểu đồ

Hãy phân loại câu hỏi theo nhiệm vụ phân tích. Một visual có thể dùng cho nhiều mục đích, nhưng cần xác định mục đích chính để tránh truyền tải sai thông điệp.

| Câu hỏi kinh doanh | Dạng phân tích | Visual thường phù hợp |
|---|---|---|
| Cửa hàng nào có doanh thu cao nhất? | So sánh và xếp hạng | Bar chart hoặc column chart. |
| Doanh thu tăng hay giảm qua các tháng? | Xu hướng theo thời gian | Line chart. |
| Ngành hàng nào đóng góp nhiều nhất? | Cơ cấu và tỷ trọng | Stacked bar/column hoặc 100% stacked. |
| Thực tế có đạt mục tiêu không? | Theo dõi KPI và mục tiêu | Card, KPI visual hoặc combo chart. |
| Lợi nhuận thay đổi do những yếu tố nào? | Phân rã chênh lệch | Waterfall hoặc decomposition tree. |
| Khách hàng đi qua các bước chuyển đổi thế nào? | Quy trình tuần tự | Funnel chart. |
| Giá bán và số lượng có liên hệ không? | Mối quan hệ giữa hai biến | Scatter chart. |
| Doanh thu theo ngành hàng và tháng là bao nhiêu? | Tra cứu nhiều chiều | Matrix. |
| Những giao dịch nào tạo nên tổng doanh thu? | Tra cứu chi tiết | Table. |
| Cửa hàng nằm ở khu vực nào? | Phân tích địa lý | Map, nếu vị trí thực sự quan trọng. |

### 2.1. Hỏi “người xem cần quyết định gì?”

Cùng một dữ liệu doanh thu có thể được trình bày theo nhiều cách:

- Giám đốc cần biết doanh thu có đạt mục tiêu: Card/KPI.
- Quản lý vùng cần biết cửa hàng nào thấp hơn vùng khác: Bar chart.
- Trưởng ngành hàng cần biết xu hướng theo tháng: Line chart.
- Chuyên viên cần kiểm tra sản phẩm nào tạo ra chênh lệch: Matrix hoặc Table.

Do đó, hãy xác định vai trò người xem và hành động tiếp theo. Dashboard điều hành không cần hiển thị toàn bộ chi tiết giao dịch; trang phân tích chuyên sâu không nên chỉ có vài thẻ tổng hợp.

## 3. Chọn biểu đồ theo mục đích

### 3.1. So sánh giữa các nhóm: Bar và Column

Dùng biểu đồ thanh ngang (bar chart) khi cần:

- Xếp hạng cửa hàng, sản phẩm hoặc nhân viên.
- So sánh nhiều nhóm có tên dài.
- Nhấn mạnh nhóm đứng đầu hoặc cuối.
- Đọc chênh lệch giữa các danh mục.

Dùng biểu đồ cột (column chart) khi:

- Có ít nhóm cần so sánh.
- Muốn đặt các nhóm cạnh nhau theo thứ tự thời gian hoặc thứ tự nghiệp vụ.
- Cần so sánh thực tế với mục tiêu theo từng tháng hoặc cửa hàng.

Ví dụ doanh thu theo cửa hàng:

| Store | Net Sales |
|---|---:|
| HN | 80.000.000 |
| DN | 45.000.000 |
| CT | 25.000.000 |

Bar chart sắp xếp giảm dần giúp người xem nhận ra HN đứng đầu và CT thấp nhất.

**Lưu ý:** Nếu chỉ có vài nhóm và trục bắt đầu từ 0, độ dài thanh/cột phản ánh chênh lệch trực quan đáng tin cậy hơn. Không cắt trục giá trị một cách tùy tiện để làm chênh lệch trông lớn hơn.

### 3.2. Theo dõi xu hướng: Line chart

Line chart phù hợp khi trục ngang là thời gian liên tục hoặc các kỳ có thứ tự rõ:

- Doanh thu theo ngày, tuần, tháng, quý.
- Tỷ lệ chuyển đổi theo tuần.
- Số đơn hàng theo tháng.
- Chi phí thực tế so với kế hoạch qua các kỳ.

Ví dụ doanh thu theo tháng:

| Month | Net Sales |
|---|---:|
| Jan | 120.000.000 |
| Feb | 135.000.000 |
| Mar | 105.000.000 |
| Apr | 150.000.000 |

Line chart giúp nhận ra doanh thu giảm trong tháng 3 rồi phục hồi trong tháng 4.

Không dùng line chart cho danh mục không có thứ tự hoặc không có ý nghĩa liên tục, chẳng hạn tên sản phẩm được sắp xếp ngẫu nhiên. Nếu cần so sánh danh mục, bar chart thường dễ đọc hơn.

### 3.3. Diễn tả thay đổi tích lũy: Area chart

Area chart có thể nhấn mạnh quy mô thay đổi theo thời gian. Stacked area chart có thể cho thấy thành phần đóng góp vào tổng theo thời gian.

Chỉ dùng khi:

- Thứ tự thời gian rõ ràng.
- Số chuỗi không quá nhiều.
- Người xem cần thấy tổng hoặc đóng góp tương đối qua các kỳ.

Nhiều vùng chồng lên nhau dễ che khuất chuỗi phía sau. Nếu cần so sánh chính xác từng chuỗi, line chart hoặc small multiples có thể phù hợp hơn.

### 3.4. Cơ cấu và tỷ trọng: Stacked và 100% Stacked

Dùng stacked bar/column khi muốn xem:

- Tổng giá trị của từng nhóm.
- Các thành phần tạo nên tổng.
- Cả quy mô và cơ cấu trong cùng một visual.

Dùng 100% stacked khi muốn so sánh tỷ trọng thành phần giữa các nhóm, bỏ qua khác biệt về tổng quy mô.

Ví dụ:

| Store | Electronics | Home Appliances | Total |
|---|---:|---:|---:|
| HN | 60 | 20 | 80 |
| DN | 25 | 20 | 45 |
| CT | 15 | 10 | 25 |

Đơn vị: triệu VND.

- Stacked column cho thấy HN có tổng doanh thu lớn nhất.
- 100% stacked cho thấy tỷ trọng Electronics và Home Appliances trong từng cửa hàng.

Không dùng 100% stacked nếu người xem cần biết quy mô tuyệt đối; tất cả cột đều cao bằng 100% nên tổng doanh thu bị che khuất.

### 3.5. Pie và Donut: chỉ dùng cho cơ cấu đơn giản

Pie hoặc Donut có thể dùng khi:

- Có ít thành phần.
- Các thành phần loại trừ lẫn nhau.
- Tổng có ý nghĩa rõ ràng.
- Người xem chỉ cần nhận biết phần lớn/nhỏ.

Tránh dùng khi có quá nhiều lát, giá trị gần bằng nhau hoặc cần so sánh chính xác giữa nhiều nhóm. Bar chart thường giúp đọc và xếp hạng tỷ trọng tốt hơn.

Không dùng pie chart cho các nhóm có thể chồng lấn hoặc không cộng thành một tổng thống nhất.

### 3.6. Mối quan hệ giữa hai biến: Scatter chart

Scatter chart dùng để xem mối quan hệ giữa hai chỉ số số học, ví dụ:

- Giá bán trung bình và số lượng bán.
- Chi phí quảng cáo và số đơn.
- Doanh thu và biên lợi nhuận theo cửa hàng.

Mỗi điểm đại diện một đối tượng, chẳng hạn một cửa hàng hoặc một sản phẩm. Có thể dùng kích thước điểm cho biến thứ ba nếu ý nghĩa được giải thích rõ.

Scatter chart cho thấy mối liên hệ, nhưng không tự chứng minh quan hệ nhân quả. Nếu chi phí quảng cáo và doanh thu cùng tăng, không thể kết luận chỉ riêng quảng cáo gây ra tăng trưởng.

### 3.7. Quy trình: Funnel chart

Funnel chart phù hợp với các bước tuần tự có số lượng giảm qua từng giai đoạn:

- Lead → Qualified → Proposal → Won.
- Giỏ hàng → Thanh toán → Đơn thành công.
- Ứng viên → Phỏng vấn → Đề nghị → Nhận việc.

Cần xác định rõ mỗi đối tượng chỉ được tính một lần ở mỗi bước và các giai đoạn có cùng định nghĩa thời gian/phạm vi. Nếu các bước không tuần tự hoặc số lượng có thể tăng trở lại, funnel có thể tạo cách diễn giải sai.

### 3.8. Phân tích thay đổi: Waterfall chart

Waterfall chart cho thấy một giá trị ban đầu thay đổi qua các khoản tăng/giảm để đi đến giá trị cuối:

- Doanh thu kế hoạch → tác động sản lượng → tác động giá → hàng trả → doanh thu thực tế.
- Lợi nhuận kỳ trước → biến động doanh thu → biến động chi phí → lợi nhuận kỳ này.

Mỗi thành phần phải có dấu tăng/giảm và quy tắc đối soát rõ. Dùng waterfall khi cần giải thích “điều gì tạo ra chênh lệch”, không chỉ để hiển thị nhiều con số.

### 3.9. Phân rã nguyên nhân: Decomposition tree

Decomposition tree hỗ trợ người dùng đi sâu từ một chỉ số tổng hợp theo các chiều như khu vực, cửa hàng, ngành hàng hoặc kênh.

Ví dụ bắt đầu từ Net Sales, sau đó phân rã theo Region → Store → Category.

Visual này hữu ích khi câu hỏi mở: “Doanh thu giảm chủ yếu ở đâu?”. Tuy nhiên, nhánh phân rã chỉ cho biết cách số liệu được chia theo chiều đã chọn; nó không tự chứng minh nguyên nhân nhân quả.

### 3.10. Địa lý: Map

Dùng map khi vị trí địa lý có ý nghĩa trong quyết định:

- Phân bố cửa hàng.
- Doanh thu theo tỉnh/thành.
- Khu vực có độ phủ thấp.
- Khoảng cách phục vụ hoặc vùng giao hàng.

Đảm bảo cột địa lý có loại dữ liệu phù hợp và địa danh không mơ hồ. Không đưa vị trí chính xác của khách hàng cá nhân lên dashboard nếu không cần thiết. Nếu chỉ cần xếp hạng tỉnh/thành theo doanh thu, bar chart thường dễ đọc và so sánh hơn.

## 4. Chọn Card hay KPI visual?

Hai loại visual thường bị nhầm vì đều có thể hiển thị một chỉ số nổi bật.

### 4.1. Card: nhấn mạnh giá trị hiện tại

Card phù hợp để trả lời nhanh:

- Doanh thu hiện tại là bao nhiêu?
- Có bao nhiêu đơn hàng?
- Biên lợi nhuận là bao nhiêu?
- Số khách hàng đang hoạt động là bao nhiêu?

Một Card nên có:

- Tên KPI rõ ràng.
- Giá trị chính dễ đọc.
- Đơn vị hoặc định dạng.
- Kỳ báo cáo hoặc phạm vi lọc.
- Có thể có nhãn phụ như chênh lệch hoặc mục tiêu.

Ví dụ:

**Doanh thu tháng 4/2026**

150.000.000 VND

Card không tự giải thích vì sao con số tăng/giảm. Có thể ghép Card với một nhãn so sánh hoặc sparkline nhỏ nếu người dùng cần ngữ cảnh.

### 4.2. KPI visual: theo dõi chỉ số so với mục tiêu và xu hướng

KPI visual của Power BI thường dùng ba thành phần:

- **Indicator:** measure chỉ số cần theo dõi.
- **Trend axis:** trục thời gian để hiển thị xu hướng.
- **Target goals:** measure mục tiêu để so sánh.

Ví dụ:

- Indicator = [Net Sales].
- Trend axis = DimDate[Date] hoặc trường thời gian phù hợp.
- Target goals = [Sales Target].

KPI visual phù hợp khi người xem cần biết chỉ số đang ở đâu so với mục tiêu và xu hướng theo thời gian ra sao.

Nếu chỉ cần hiển thị một số lớn cùng mục tiêu/chênh lệch, Card kết hợp nhãn phụ có thể rõ ràng hơn. Đừng chọn KPI visual chỉ vì tên visual có chữ KPI.

### 4.3. Phân biệt KPI visual với Card có điều kiện màu

Card có thể hiển thị doanh thu và đổi màu theo trạng thái đạt mục tiêu. Nhưng đó là cách trình bày một measure bằng conditional formatting. Nó không tự thay thế cấu trúc Indicator, Trend axis và Target của KPI visual.

Hãy chọn theo câu hỏi:

- “Hiện tại đạt bao nhiêu?” → Card.
- “Đạt mục tiêu chưa và xu hướng thế nào?” → KPI visual hoặc Card kèm xu hướng/mục tiêu.
- “Mỗi tháng đạt mục tiêu ra sao?” → Combo chart hoặc Matrix có actual, target và variance.

## 5. Xây dựng measure cho thẻ KPI

Giả sử mô hình có FactSales và FactTarget. FactSales lưu giao dịch; FactTarget lưu mục tiêu theo tháng và cửa hàng. Các bảng được lọc qua những dimension dùng chung như DimDate và DimStore.

Measure doanh thu:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Measure mục tiêu:

~~~dax
Sales Target =
SUM ( FactTarget[TargetVND] )
~~~

Chênh lệch so với mục tiêu:

~~~dax
Sales Variance =
[Net Sales] - [Sales Target]
~~~

Tỷ lệ đạt mục tiêu:

~~~dax
Sales Attainment % =
DIVIDE ( [Net Sales], [Sales Target] )
~~~

Phần trăm chênh lệch:

~~~dax
Sales Variance % =
DIVIDE ( [Sales Variance], [Sales Target] )
~~~

Số đơn:

~~~dax
Orders =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Giá trị đơn hàng trung bình:

~~~dax
Average Order Value =
DIVIDE ( [Net Sales], [Orders] )
~~~

Định dạng measure:

- Net Sales, Sales Target, Sales Variance và Average Order Value: định dạng tiền tệ hoặc số theo đơn vị VND.
- Sales Attainment % và Sales Variance %: định dạng Percentage.
- Orders: số nguyên.
- Không nhân 100 trong DAX nếu measure đã được định dạng Percentage.

### 5.1. Kiểm soát grain của bảng mục tiêu

FactTarget có thể ở grain tháng-cửa hàng, trong khi FactSales ở grain dòng giao dịch. Không nối trực tiếp hai fact table với nhau bằng các khóa không duy nhất.

Dùng DimDate, DimStore và các dimension phù hợp để lọc cả hai fact. Nếu mục tiêu chỉ được giao ở cấp cửa hàng-tháng, không tự ý phân bổ mục tiêu xuống Category hoặc Product nếu chưa có quy tắc phân bổ được phê duyệt.

Nếu slicer Category được dùng nhưng FactTarget không có phân bổ theo Category, Sales Attainment % theo Category có thể không có ý nghĩa. Hãy thể hiện đúng phạm vi mục tiêu hoặc xây dựng logic phân bổ riêng.

### 5.2. Tạo trạng thái KPI

Có thể tạo measure trạng thái:

~~~dax
Sales Target Status =
VAR TargetValue = [Sales Target]
VAR Attainment = [Sales Attainment %]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( TargetValue ), "Chưa có mục tiêu",
        TargetValue = 0, "Mục tiêu bằng 0",
        Attainment >= 1, "Đạt mục tiêu",
        "Chưa đạt mục tiêu"
    )
~~~

Dùng trạng thái trong tooltip hoặc nhãn phụ. Không chỉ dùng màu xanh/đỏ vì người xem cần biết lý do và ngưỡng nào tạo ra trạng thái.

### 5.3. Thêm kỳ báo cáo vào thẻ

Card doanh thu không nên đứng riêng mà thiếu phạm vi thời gian. Có thể dùng tiêu đề visual động hoặc measure nhãn kỳ:

~~~dax
Selected Period Label =
VAR MinDate = MIN ( DimDate[Date] )
VAR MaxDate = MAX ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( MinDate ),
        "Chưa chọn kỳ",
        IF (
            MinDate = MaxDate,
            FORMAT ( MinDate, "dd/MM/yyyy" ),
            FORMAT ( MinDate, "dd/MM/yyyy" )
                & " - "
                & FORMAT ( MaxDate, "dd/MM/yyyy" )
        )
    )
~~~

Nếu report luôn lọc theo tháng, có thể dùng DimDate[YearMonth] để hiển thị tháng đang chọn. Với nhiều tháng hoặc khoảng ngày tùy chọn, nhãn cần phản ánh đúng phạm vi đang xem.

## 6. Chọn Table hay Matrix?

Table và Matrix đều hiển thị dữ liệu dạng lưới, nhưng phục vụ nhu cầu khác nhau.

| Tiêu chí | Table | Matrix |
|---|---|---|
| Cấu trúc | Danh sách các dòng và cột. | Hàng/cột theo nhóm, có thể có nhiều cấp. |
| Phân cấp | Không phải chức năng chính. | Hỗ trợ hierarchy và drill. |
| Subtotal/Grand Total | Có tổng tùy visual và measure. | Hỗ trợ subtotal theo cấp và grand total. |
| Tra cứu giao dịch | Rất phù hợp. | Có thể dùng nhưng thường phức tạp hơn cần thiết. |
| Phân tích chéo | Hạn chế hơn. | Phù hợp với nhiều chiều hàng/cột. |
| Expand/collapse | Không phải hành vi chính. | Có thể mở rộng/thu gọn cấp. |

### 6.1. Dùng Table để tra cứu chi tiết

Ví dụ người dùng cần kiểm tra giao dịch:

| OrderID | OrderDate | Store | Product | Status | NetSales |
|---|---|---|---|---|---:|
| O001 | 02/04/2026 | HN | Notebook A | PAID | 20.000.000 |
| O002 | 03/04/2026 | DN | Phone X | PAID | 12.000.000 |

Table phù hợp khi mỗi dòng là một record có ý nghĩa và người dùng cần tìm, lọc hoặc xuất chi tiết.

### 6.2. Dùng Matrix để tổng hợp nhiều chiều

Ví dụ Matrix theo Category và Subcategory:

| Category / Subcategory | Jan | Feb | Mar | Total |
|---|---:|---:|---:|---:|
| Electronics | 70 | 75 | 60 | 205 |
| Computers | 45 | 50 | 40 | 135 |
| Phones | 25 | 25 | 20 | 70 |
| Home Appliances | 50 | 60 | 45 | 155 |
| Kitchen | 30 | 35 | 25 | 90 |
| Laundry | 20 | 25 | 20 | 65 |
| **Grand Total** | **120** | **135** | **105** | **360** |

Đơn vị: triệu VND. Matrix cho phép xem tổng theo Category, mở rộng xuống Subcategory và so sánh giữa các tháng.

Khi dùng Matrix, xác định rõ cấp nào là subtotal và có cần hiển thị Grand Total hay không. Không thêm quá nhiều cấp khiến người xem phải mở rộng nhiều lần mới tìm được thông tin.

## 7. Thiết kế Matrix dễ đọc và dễ đối chiếu

Một Matrix tốt thường có:

- Hàng theo thứ tự hierarchy có ý nghĩa.
- Cột theo thời gian hoặc nhóm cần so sánh.
- Measure có đơn vị rõ.
- Subtotal theo cấp cần ra quyết định.
- Grand Total khi tổng có ý nghĩa.
- Định dạng số nhất quán.

### 7.1. Conditional formatting

Có thể dùng:

- Data bars để so sánh độ lớn trong cùng cột.
- Background color để làm nổi bật vùng vượt/ngưỡng thấp.
- Font color hoặc icon để thể hiện trạng thái.
- Rules dựa trên measure số.

Ví dụ quy tắc màu cho Sales Attainment %:

- Dưới 90%: chưa đạt đáng kể.
- Từ 90% đến dưới 100%: gần đạt.
- Từ 100% trở lên: đạt/vượt mục tiêu.

Các ngưỡng trên chỉ là ví dụ. Chủ KPI cần phê duyệt ngưỡng thực tế theo ngành hàng và quy trình.

Không chỉ dùng màu để truyền tải ý nghĩa. Thêm nhãn hoặc icon để người dùng có thể phân biệt trạng thái khi in trắng đen hoặc gặp khó khăn về nhận biết màu.

### 7.2. Tránh tổng sai nghĩa

Matrix tính lại measure trong filter context của subtotal và grand total. Không mặc định tổng phần trăm là tổng các tỷ lệ hiển thị.

Ví dụ tỷ lệ đạt mục tiêu tổng nên thường tính:

\[
\frac{\text{Tổng doanh thu thực tế}}{\text{Tổng mục tiêu}}
\]

không phải trung bình cộng phần trăm đạt của các cửa hàng, trừ khi KPI được định nghĩa là trung bình không trọng số.

### 7.3. Dùng đơn vị rút gọn có kiểm soát

Nếu doanh thu là VND, một Matrix có thể hiển thị theo triệu VND để dễ đọc. Cần ghi rõ đơn vị trong tiêu đề hoặc chú giải.

Không để một visual hiển thị triệu VND và visual bên cạnh hiển thị VND nhưng không có nhãn. Không rút gọn số đến mức người xem không phân biệt được chênh lệch có ý nghĩa.

## 8. Kết hợp visual thành một trang báo cáo

Một trang tổng quan điều hành có thể có cấu trúc:

~~~text
┌────────────────────────────────────────────────────────────┐
│ Tiêu đề báo cáo                         Kỳ báo cáo / Slicer │
├──────────────┬──────────────┬──────────────┬────────────────┤
│ Net Sales    │ Target %     │ Orders       │ Average Order  │
│ Card         │ KPI/Card     │ Card         │ Value Card     │
├─────────────────────────────┬──────────────────────────────┤
│ Net Sales by Month           │ Sales by Store               │
│ Line chart                   │ Bar chart                    │
├─────────────────────────────┴──────────────────────────────┤
│ Sales by Category / Subcategory / Month                    │
│ Matrix                                                     │
└────────────────────────────────────────────────────────────┘
~~~

Thứ tự đọc:

1. Người xem xác định kỳ và phạm vi.
2. Nhìn các KPI tổng quan.
3. Xem xu hướng doanh thu.
4. Xác định cửa hàng hoặc nhóm cần chú ý.
5. Mở Matrix để tìm ngành hàng/danh mục con liên quan.

Không nhất thiết mọi trang đều phải có đủ bốn loại visual. Chỉ giữ visual cần thiết để trả lời câu hỏi của trang.

### 8.1. Phân chia trang theo nhiệm vụ

Một hệ thống báo cáo có thể có:

- **Executive Overview:** KPI tổng quan, xu hướng và cảnh báo.
- **Sales Performance:** doanh thu theo thời gian, cửa hàng, kênh và ngành hàng.
- **Product Analysis:** cơ cấu sản phẩm, xếp hạng và Matrix chi tiết.
- **Transaction Detail:** Table phục vụ tra cứu giao dịch.
- **Target Tracking:** actual, target, variance và attainment theo đơn vị.

Mỗi trang nên có một mục tiêu chính. Tránh đặt mọi biểu đồ lên cùng một trang chỉ vì có dữ liệu.

## 9. Slicer, drill và tương tác giữa các visual

Visual chỉ có ích nếu người dùng hiểu cách tương tác và phạm vi dữ liệu đang xem.

### 9.1. Slicer

Slicer phù hợp cho bộ lọc người dùng thường xuyên cần điều chỉnh:

- Thời gian.
- Khu vực/cửa hàng.
- Ngành hàng.
- Kênh bán.

Không tạo quá nhiều slicer trên một trang. Có thể dùng filter pane cho bộ lọc ít dùng hoặc bộ lọc phục vụ nhóm người dùng chuyên sâu.

Nên có cách nhận biết filter đang áp dụng, đặc biệt khi Card hoặc Matrix có thể thay đổi mạnh theo lựa chọn.

### 9.2. Drill down và Drill through

- **Drill down:** đi từ cấp tổng hợp xuống cấp chi tiết trong cùng visual, ví dụ Category → Subcategory → Product.
- **Drill up:** quay lại cấp cha.
- **Drill through:** mở trang chi tiết theo đối tượng được chọn, ví dụ từ Store HN sang trang phân tích riêng của HN.

Drill through phù hợp khi trang tổng quan cần gọn nhưng người dùng vẫn có thể mở chi tiết khi cần.

### 9.3. Edit interactions

Trong Power BI, một visual có thể filter hoặc highlight visual khác. Kiểm tra Edit interactions để bảo đảm:

- Chọn một cửa hàng có lọc các KPI liên quan không?
- Chọn một ngành hàng có làm thay đổi Matrix không?
- Card tổng có nên phản ứng với visual ranking không?
- Có visual nào cần giữ độc lập để làm mốc so sánh không?

Không giả định mọi visual đều phải filter lẫn nhau. Hành vi tương tác cần phù hợp với câu hỏi của trang.

## 10. Tooltip giúp giải thích mà không làm trang quá dày

Tooltip có thể hiển thị thông tin bổ sung khi người dùng hover lên điểm dữ liệu:

- Doanh thu.
- Số đơn.
- Giá trị đơn trung bình.
- Tỷ lệ đạt mục tiêu.
- Chênh lệch so với kỳ trước.
- Kỳ hoặc đối tượng đang được chọn.

Report page tooltip phù hợp khi cần một cụm thông tin chi tiết hơn tooltip mặc định. Tuy nhiên, không đưa quá nhiều chỉ số khiến tooltip khó đọc hoặc chậm tải.

Tooltip phải dùng cùng định nghĩa measure với visual chính. Nếu visual chính hiển thị doanh thu thuần nhưng tooltip hiển thị doanh thu gộp, nhãn phải nói rõ để tránh hiểu nhầm.

## 11. Chọn màu, nhãn và thứ tự đọc

### 11.1. Màu có vai trò ngữ nghĩa

Một bảng màu đơn giản thường dễ duy trì hơn:

- Màu chính cho dữ liệu trọng tâm.
- Màu trung tính cho bối cảnh.
- Màu cảnh báo cho trạng thái cần chú ý.
- Màu tích cực cho kết quả đạt mục tiêu nếu quy ước của tổ chức sử dụng như vậy.

Không dùng màu đỏ/xanh chỉ để trang trí. Màu trạng thái phải gắn với ngưỡng KPI được thống nhất.

### 11.2. Nhãn và đơn vị

Nhãn nên trả lời:

- Chỉ số gì?
- Đơn vị nào?
- Kỳ nào?
- So với mốc nào?

Ví dụ:

- “Net Sales – Apr 2026 (VND)”
- “Sales Attainment – Apr 2026”
- “MoM Change – Apr 2026 vs Mar 2026”

Tránh nhãn chung như “Performance”, “Growth” hoặc “Total” nếu người xem không thể biết đó là chỉ số và kỳ nào.

### 11.3. Sắp xếp dữ liệu

- Bar chart xếp hạng thường sắp xếp theo measure.
- Line chart giữ thứ tự thời gian.
- Matrix giữ thứ tự hierarchy hoặc thứ tự nghiệp vụ.
- Không để tháng theo alphabet.
- Nếu muốn làm nổi bật nhóm quan trọng, nêu rõ tiêu chí sắp xếp.

## 12. Tránh biểu đồ gây hiểu nhầm

Một số lỗi thường gặp:

- Trục cột/thanh không bắt đầu từ 0 khi so sánh độ lớn.
- Pie có quá nhiều lát.
- Stacked chart có quá nhiều chuỗi khiến khó so sánh phần giữa.
- Line chart nối các danh mục không có thứ tự.
- Dùng dual axis nhưng không giải thích hai thang đo.
- Dùng màu đỏ/xanh mà không có ngưỡng rõ.
- Hiển thị tỷ lệ mà không cho biết tử số và mẫu số.
- Dùng KPI Card không có kỳ báo cáo.
- Matrix có quá nhiều cấp và subtotal không cần thiết.
- Bản đồ khi vị trí không đóng vai trò trong quyết định.

### 12.1. Không dùng visual phức tạp để thay cho định nghĩa KPI

Một gauge có thể cho biết tiến độ tới mục tiêu, nhưng không cho biết vì sao chỉ số thấp. Một decomposition tree có thể phân rã doanh thu theo cửa hàng và ngành hàng, nhưng không chứng minh yếu tố đó gây ra thay đổi.

Nếu câu hỏi là “vì sao”, cần thêm phân tích, so sánh kỳ, phân nhóm hoặc điều tra dữ liệu. Visual chỉ giúp tổ chức bằng chứng.

## 13. Kiểm thử visual trước khi phát hành

Một visual phải được kiểm tra cả số liệu và hành vi.

### 13.1. Kiểm tra số liệu

- Đối chiếu tổng Card với measure và nguồn kiểm soát.
- Đối chiếu tổng Matrix với tổng fact trong cùng filter context.
- Kiểm tra số đơn là DISTINCTCOUNT(OrderID), không nhầm với số dòng giao dịch.
- Kiểm tra tỷ lệ có đúng tử số/mẫu số.
- Kiểm tra actual, target và variance có cùng kỳ và grain.
- Kiểm tra BLANK, 0 và giá trị âm.
- Kiểm tra Total và subtotal.

### 13.2. Kiểm tra tương tác

- Thử từng slicer riêng lẻ.
- Thử nhiều slicer đồng thời.
- Chọn một cột trên bar chart và quan sát visual khác.
- Drill down/up trên hierarchy.
- Drill through tới trang chi tiết.
- Clear filter và xác minh trạng thái mặc định.
- Kiểm tra dưới RLS role phù hợp.

### 13.3. Kiểm tra khả năng đọc

- Tiêu đề có diễn đạt câu hỏi không?
- Đơn vị có rõ không?
- Nhãn có bị cắt không?
- Màu có ý nghĩa nhất quán không?
- Có quá nhiều số lẻ không?
- Người xem có nhận ra kỳ đang lọc không?
- Visual có thể đọc được trên màn hình nhỏ hoặc khi phóng to không?

## 14. Ví dụ thiết kế trang Sales Overview

Một doanh nghiệp có dữ liệu tháng 1–4/2026:

| Month | Net Sales | Sales Target | Orders |
|---|---:|---:|---:|
| Jan | 120.000.000 | 110.000.000 | 300 |
| Feb | 135.000.000 | 130.000.000 | 330 |
| Mar | 105.000.000 | 140.000.000 | 290 |
| Apr | 150.000.000 | 145.000.000 | 360 |

Đơn vị doanh thu và mục tiêu: VND.

Tại tháng 4/2026:

- Net Sales = 150.000.000 VND.
- Sales Target = 145.000.000 VND.
- Sales Variance = +5.000.000 VND.
- Sales Attainment = 150 / 145 ≈ 103,45%.
- Orders = 360.
- Average Order Value ≈ 416.667 VND.

### 14.1. Visual phù hợp

| Câu hỏi | Visual | Measure/field |
|---|---|---|
| Doanh thu tháng 4 là bao nhiêu? | Card | [Net Sales] |
| Có đạt mục tiêu không? | KPI visual hoặc Card + target/variance | [Net Sales], [Sales Target] |
| Doanh thu thay đổi ra sao từ tháng 1 đến tháng 4? | Line hoặc combo chart | DimDate[YearMonth], [Net Sales], [Sales Target] |
| Cửa hàng nào đóng góp nhiều nhất? | Bar chart | DimStore[StoreCode], [Net Sales] |
| Ngành hàng và danh mục con đóng góp bao nhiêu? | Matrix | Category, Subcategory, [Net Sales] |
| Cần tra cứu giao dịch nào tạo doanh thu? | Table ở trang chi tiết | OrderID, Date, Store, Product, Amount |

### 14.2. Cách đọc trang

1. Card cho biết doanh thu tháng 4 là 150 triệu.
2. KPI/variance cho biết doanh thu vượt mục tiêu 5 triệu, đạt khoảng 103,45%.
3. Line chart cho thấy tháng 3 giảm xuống 105 triệu rồi tháng 4 tăng lên 150 triệu.
4. Bar chart xác định cửa hàng có doanh thu thấp để quản lý điều tra.
5. Matrix cho biết ngành hàng/danh mục con nào đóng góp vào tổng.
6. Drill through mở giao dịch chi tiết nếu cần xác minh.

Visual không thay thế việc điều tra nguyên nhân. Ví dụ doanh thu tăng tháng 4 có thể do số đơn tăng, giá trị đơn tăng hoặc thay đổi cơ cấu sản phẩm. Cần measure bổ sung để phân tích các thành phần này.

## 15. Bài tập độc lập: chọn visual cho trang tổng quan bán hàng

Một doanh nghiệp bán lẻ muốn xây trang Sales Overview cho ban điều hành và quản lý cửa hàng.

Dữ liệu tháng 4/2026:

| Chỉ số | Giá trị |
|---|---:|
| Net Sales | 150.000.000 VND |
| Sales Target | 145.000.000 VND |
| Orders | 360 |
| Electronics | 90.000.000 VND |
| Home Appliances | 60.000.000 VND |

Doanh thu theo tháng:

| Month | Net Sales |
|---|---:|
| Jan | 120.000.000 |
| Feb | 135.000.000 |
| Mar | 105.000.000 |
| Apr | 150.000.000 |

Doanh thu theo cửa hàng:

| Store | Net Sales |
|---|---:|
| HN | 80.000.000 |
| DN | 45.000.000 |
| CT | 25.000.000 |

### 15.1. Yêu cầu

1. Chọn visual để hiển thị Net Sales tháng 4.
2. Chọn visual để cho biết doanh thu có đạt Sales Target không.
3. Chọn visual để theo dõi xu hướng doanh thu từ Jan đến Apr.
4. Chọn visual để xếp hạng HN, DN và CT.
5. Chọn visual để phân tích Category và Subcategory.
6. Chọn visual để tra cứu OrderID và từng giao dịch.
7. Tính Sales Variance và Sales Attainment % tháng 4.
8. Tính Average Order Value tháng 4.
9. Nêu hai lỗi trình bày cần tránh trên trang tổng quan.
10. Nêu ba kiểm tra cần thực hiện trước khi phát hành.

### 15.2. Đáp án tự đối chiếu

| Yêu cầu | Visual phù hợp | Lý do |
|---|---|---|
| Net Sales tháng 4 | Card | Nhấn mạnh một giá trị tổng hợp. |
| So với mục tiêu | KPI visual hoặc Card kèm target/variance | Cần so sánh actual và target. |
| Xu hướng Jan–Apr | Line chart | Dữ liệu có thứ tự thời gian. |
| Xếp hạng cửa hàng | Bar chart | So sánh và xếp hạng rõ. |
| Category/Subcategory | Matrix | Có hierarchy và subtotal. |
| Tra cứu giao dịch | Table | Mỗi dòng là một record chi tiết. |

Tính toán:

~~~text
Sales Variance = 150.000.000 - 145.000.000
               = +5.000.000 VND

Sales Attainment = 150.000.000 / 145.000.000
                 ≈ 103,45%

Average Order Value = 150.000.000 / 360
                    ≈ 416.667 VND
~~~

Hai lỗi cần tránh có thể là: dùng pie chart cho quá nhiều nhóm và hiển thị Card không ghi kỳ/đơn vị.

Ba kiểm tra trước phát hành:

- Đối chiếu tổng Net Sales và Sales Target với nguồn kiểm soát.
- Thử slicer, tương tác giữa visual và drill.
- Kiểm tra nhãn, đơn vị, thứ tự thời gian và subtotal Matrix.

## 16. Checklist trước khi phát hành báo cáo Power BI

- [ ] Mỗi trang có mục tiêu và câu hỏi kinh doanh rõ ràng.
- [ ] Visual được chọn theo nhiệm vụ so sánh, xu hướng, cơ cấu, quan hệ hoặc tra cứu.
- [ ] Bar/column được dùng cho so sánh danh mục phù hợp.
- [ ] Line chart dùng cho thời gian có thứ tự.
- [ ] Stacked và 100% stacked được chọn đúng theo câu hỏi quy mô hay tỷ trọng.
- [ ] Pie/Donut chỉ dùng khi số thành phần ít và không chồng lấn.
- [ ] Card có tên KPI, giá trị, đơn vị và kỳ báo cáo.
- [ ] KPI visual có Indicator, Trend axis và Target phù hợp.
- [ ] Actual và Target có cùng kỳ, grain và phạm vi.
- [ ] FactTarget không bị nối trực tiếp sai grain với FactSales.
- [ ] Table dùng cho chi tiết record; Matrix dùng cho tổng hợp nhiều chiều.
- [ ] Matrix có hierarchy, subtotal và grand total đúng nhu cầu.
- [ ] Tổng tỷ lệ được tính theo định nghĩa KPI, không cộng phần trăm máy móc.
- [ ] Slicer và Edit interactions có hành vi được chủ đích.
- [ ] Drill down, drill up và drill through đã được thử.
- [ ] Tooltip bổ sung thông tin có liên quan và dùng cùng định nghĩa measure.
- [ ] Màu, nhãn, đơn vị và thứ tự đọc nhất quán.
- [ ] Trục, thang đo và cách thể hiện không làm sai cảm nhận.
- [ ] Đã kiểm tra số liệu dưới các filter context quan trọng.
- [ ] Đã kiểm tra RLS và quyền xem dữ liệu.
- [ ] Trang báo cáo có thể đọc được trên kích thước màn hình dự kiến.
- [ ] Đã ghi lại định nghĩa KPI và chính sách hiển thị cho người dùng.

## 17. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi thiết kế báo cáo:

1. [Visualizations in Power BI](https://learn.microsoft.com/power-bi/visuals/power-bi-visualizations-overview) — tổng quan các visual có sẵn và cách sử dụng.
2. [Create and use report visuals](https://learn.microsoft.com/power-bi/visuals/power-bi-report-visualizations) — tạo, định dạng và tương tác với visual.
3. [KPI visual](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-kpi) — Indicator, Trend axis và Target goals.
4. [Card visual](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-card) — hiển thị một hoặc nhiều chỉ số tổng hợp.
5. [Matrix visual](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-matrix-visual) — phân cấp, subtotal, drill và định dạng Matrix.
6. [Conditional formatting](https://learn.microsoft.com/power-bi/create-reports/desktop-conditional-table-formatting) — định dạng có điều kiện trong Table và Matrix.
7. [Drill through in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-drillthrough) — mở trang chi tiết theo ngữ cảnh được chọn.
8. [Report page tooltips](https://learn.microsoft.com/power-bi/create-reports/desktop-tooltips) — thiết kế tooltip cho trang báo cáo.

**Ghi nhớ:** Chọn visual theo câu hỏi mà người dùng cần trả lời. Card nhấn mạnh giá trị hiện tại; KPI visual theo dõi chỉ số so với mục tiêu và xu hướng; biểu đồ thể hiện so sánh, xu hướng, cơ cấu hoặc quan hệ; Table phục vụ tra cứu chi tiết; Matrix phục vụ tổng hợp theo nhiều chiều và phân cấp. Trước khi phát hành, hãy xác minh measure, filter context, đơn vị, tương tác và ý nghĩa của từng visual để dashboard hỗ trợ quyết định một cách rõ ràng.
