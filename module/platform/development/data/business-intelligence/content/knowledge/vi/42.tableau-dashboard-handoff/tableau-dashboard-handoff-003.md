# Dùng parameter action để chuyển chỉ số mà vẫn giữ phạm vi chọn

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt parameter action với filter action và set action trong Tableau.
2. Tạo parameter chứa tên chỉ số và calculated field trả về giá trị tương ứng.
3. Tạo worksheet lựa chọn chỉ số làm nguồn cho parameter action.
4. Cấu hình hành động thay đổi parameter khi người dùng chọn một mark.
5. Giữ nguyên bộ lọc năm, khu vực, tháng hoặc kênh khi chuyển giữa các chỉ số.
6. Kiểm soát hành vi khi người dùng bỏ chọn mark và khi parameter selector bị lọc ngoài ý muốn.
7. Kiểm thử kết quả, tiêu đề động và phạm vi dữ liệu trước khi bàn giao dashboard BUSINESS_INTELLIGENCE.

## 1. Nhu cầu: đổi chỉ số mà không mất phạm vi đang phân tích

Một quản lý đang xem dashboard bán hàng với phạm vi:

- Năm: 2026.
- Khu vực: North.
- Tháng: Jan và Feb.

Họ muốn lần lượt xem Doanh thu, Giá vốn và Lợi nhuận trong cùng phạm vi. Nếu mỗi chỉ số có một biểu đồ riêng, dashboard sẽ có nhiều visual gần giống nhau. Nếu dùng một bộ lọc hoặc hành động làm thay đổi dữ liệu nguồn, người dùng có thể vô tình mất lựa chọn khu vực hoặc thời gian đang điều tra.

Một **parameter action** có thể thay đổi giá trị parameter khi người dùng chọn một mark trên worksheet nguồn. Các worksheet có calculated field phụ thuộc parameter sẽ cập nhật theo lựa chọn mới.

Parameter action chỉ thay đổi giá trị parameter. Nó không tự xóa các lựa chọn filter đang áp dụng cho worksheet đích. Vì vậy, nếu dashboard được cấu hình đúng, người dùng có thể chuyển Sales → Cost → Profit mà vẫn giữ Year = 2026, Region = North và Month = Jan–Feb.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Trong bước bàn giao dashboard, việc chuyển chỉ số mà vẫn giữ phạm vi chọn giúp giảm số biểu đồ lặp lại và giữ cho các so sánh nhất quán.

## 2. Phân biệt Parameter, Parameter Action và Filter Action

Các khái niệm này có liên quan nhưng giải quyết những nhu cầu khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Parameter** | Một giá trị đầu vào đơn lẻ có thể được dùng trong calculated field | pMetric = Sales |
| **Parameter action** | Cập nhật giá trị parameter từ một mark người dùng chọn | Chọn nhãn Profit để đặt pMetric = Profit |
| **Filter action** | Lọc dữ liệu của worksheet đích theo mark được chọn | Chọn Region North để chỉ xem North |
| **Set action** | Thay đổi thành viên của một set dựa trên lựa chọn | Đưa sản phẩm được chọn vào set “Sản phẩm quan tâm” |

Parameter không tự lọc dữ liệu. Nó chỉ cung cấp giá trị cho biểu thức, tiêu đề hoặc cách hiển thị. Một calculated field có thể đọc parameter để chọn measure nào cần trả về.

Filter action truyền phạm vi dữ liệu từ mark nguồn sang view đích. Set action thay đổi thành viên của một tập giá trị. Parameter action cập nhật một giá trị parameter, thường dùng cho lựa chọn đơn như chỉ số, chế độ hiển thị hoặc ngưỡng mục tiêu.

**Lưu ý:** parameter chỉ lưu một giá trị tại một thời điểm. Nếu cần chọn nhiều khu vực hoặc nhiều sản phẩm cùng lúc, dùng filter action hoặc set action phù hợp; không dùng một scalar parameter để mô phỏng multi-select.

## 3. Dữ liệu mẫu và phạm vi cần giữ

Giả sử bảng Sales có một dòng cho mỗi giao dịch:

| Order ID | Year | Month | Region | Sales | Cost | Profit |
|---|---:|---|---|---:|---:|---:|
| O01 | 2026 | Jan | North | 100 | 80 | 20 |
| O02 | 2026 | Jan | North | 150 | 120 | 30 |
| O03 | 2026 | Feb | North | 200 | 150 | 50 |
| O04 | 2026 | Feb | North | 50 | 40 | 10 |
| O05 | 2026 | Jan | South | 120 | 96 | 24 |
| O06 | 2026 | Feb | South | 180 | 144 | 36 |
| O07 | 2026 | Feb | South | 100 | 80 | 20 |

Đơn vị Sales, Cost và Profit là nghìn VND. Profit = Sales − Cost.

Tổng theo khu vực:

| Region | Sales | Cost | Profit |
|---|---:|---:|---:|
| North | 500 | 390 | 110 |
| South | 400 | 320 | 80 |
| **Toàn bộ** | **900** | **710** | **190** |

Khi lọc Year = 2026, Region = North, Month = Jan và Feb:

| Chỉ số | Kết quả |
|---|---:|
| Sales | 500 |
| Cost | 390 |
| Profit | 110 |

Khi chỉ lọc Month = Jan trong cùng khu vực North:

| Chỉ số | Kết quả |
|---|---:|
| Sales | 250 |
| Cost | 200 |
| Profit | 50 |

Đây là các giá trị dùng để kiểm thử. Mỗi lần chuyển chỉ số, phạm vi Year/Region/Month phải giữ nguyên và chỉ giá trị KPI thay đổi.

## 4. Tạo parameter chứa lựa chọn chỉ số

Trong Tableau Desktop:

1. Trong Data pane, mở menu và chọn **Create Parameter**.
2. Đặt tên pMetric.
3. Chọn Data type = **String**.
4. Allowable values = **List**.
5. Thêm ba giá trị: Sales, Cost và Profit.
6. Current value = Sales.
7. Chọn OK.

Parameter này là scalar string, chỉ có một giá trị hiện hành. Đặt Sales làm mặc định để dashboard mở ra với chỉ số doanh thu.

Nếu cần thứ tự hiển thị riêng cho các lựa chọn, tạo field Metric Order trong bảng selector để sắp xếp Sales, Cost, Profit. Không dựa vào thứ tự alphabet nếu thứ tự nghiệp vụ quan trọng.

## 5. Tạo worksheet nguồn cho parameter action

Parameter action cần một worksheet có mark mà người dùng có thể chọn. Trường được truyền vào parameter phải tương thích với kiểu dữ liệu của parameter.

### 5.1. Tạo bảng lựa chọn chỉ số

Cách dễ kiểm soát là tạo một bảng helper nhỏ tên Metric Selector:

| Metric | Metric Order |
|---|---:|
| Sales | 1 |
| Cost | 2 |
| Profit | 3 |

Bảng này có thể nằm trong một file Excel nhỏ hoặc một nguồn dữ liệu helper được nhóm BI quản lý. Mỗi dòng đại diện cho một lựa chọn.

Tạo worksheet Chọn chỉ số:

1. Kết nối bảng Metric Selector.
2. Kéo Metric vào Rows hoặc Text trên Marks card.
3. Đặt Marks type là Text hoặc một kiểu hiển thị phù hợp như Square.
4. Kéo Metric Order vào Sort để sắp xếp theo thứ tự nghiệp vụ.
5. Định dạng ba lựa chọn thành các nút/nhãn dễ chọn.
6. Đảm bảo mỗi giá trị Metric chỉ xuất hiện một mark.

Worksheet selector chỉ làm nhiệm vụ cung cấp giá trị cho parameter. Nó không cần chứa Sales, Cost hoặc Profit từ bảng giao dịch.

### 5.2. Giữ selector độc lập với các filter nghiệp vụ

Nếu worksheet selector dùng chung nguồn Sales, các filter Year, Region hoặc Month có thể làm mất các mark Sales/Cost/Profit hoặc khiến selector thay đổi ngoài ý muốn.

Khuyến nghị dùng bảng helper độc lập cho Metric Selector. Khi đó filter nghiệp vụ áp dụng cho các worksheet phân tích, không làm biến mất các lựa chọn chỉ số.

Nếu buộc phải dùng chung nguồn dữ liệu:

- Kiểm tra từng filter action và phạm vi Apply to Worksheets.
- Loại worksheet selector khỏi các filter action không liên quan.
- Không để Year/Region/Month filter loại bỏ các giá trị Metric.
- Thử mọi trạng thái filter trước khi bàn giao.

## 6. Tạo calculated field chọn measure

Tạo calculated field tên Selected Metric Value trong nguồn dữ liệu Sales:

~~~tableau
CASE [pMetric]
WHEN "Sales" THEN SUM([Sales])
WHEN "Cost" THEN SUM([Cost])
WHEN "Profit" THEN SUM([Profit])
END
~~~

Khi pMetric = Sales, field trả về SUM(Sales). Khi pMetric = Cost, field trả về SUM(Cost). Khi pMetric = Profit, field trả về SUM(Profit).

Các nhánh đều trả về giá trị số đã tổng hợp, nên có thể dùng cùng một field trong Text, Rows hoặc Columns.

Tạo thêm calculated field Selected Metric Label nếu muốn hiển thị nhãn:

~~~tableau
[pMetric]
~~~

Có thể dùng parameter trực tiếp trong title hoặc text. Ví dụ tiêu đề động:

~~~tableau
"Chỉ số đang xem: " + [pMetric]
~~~

### 6.1. Đơn vị và định dạng

Trong ví dụ này, Sales, Cost và Profit đều là nghìn VND nên cùng một định dạng tiền tệ. Điều đó giúp một trục số hoặc KPI card giữ cách đọc nhất quán khi parameter thay đổi.

Nếu chuyển giữa các measure có đơn vị khác nhau, ví dụ VND, số đơn và phần trăm, không nên dùng một format tĩnh duy nhất mà không có nhãn đơn vị. Có thể:

- Dùng các worksheet riêng theo nhóm đơn vị và điều khiển hiển thị bằng parameter.
- Hiển thị đơn vị động cạnh KPI và trong title.
- Dùng calculated field dạng chuỗi riêng cho KPI card nếu cần định dạng text khác nhau; giữ field số riêng cho chart và trục.
- Kiểm thử format, dấu phân cách hàng nghìn và số chữ số thập phân ở từng lựa chọn.

Không nối STR() vào field số dùng cho trục nếu người dùng còn cần sắp xếp, tính toán hoặc so sánh theo giá trị số.

## 7. Tạo Parameter Action trên dashboard

Sau khi có parameter pMetric, worksheet nguồn Chọn chỉ số và calculated field Selected Metric Value, tạo dashboard action:

1. Mở dashboard cần bàn giao.
2. Đưa worksheet Chọn chỉ số và các worksheet phân tích vào dashboard.
3. Chọn **Dashboard → Actions**.
4. Chọn **Add Action → Change Parameter**.
5. Đặt tên action, ví dụ PA - Chọn chỉ số.
6. Source Sheets: chọn Chọn chỉ số.
7. Run action on: chọn **Select**.
8. Target Parameter: chọn pMetric.
9. Source Field: chọn Metric.
10. Aggregation: chọn **None** nếu trường nguồn là một nhãn string cho từng mark.
11. Clearing the selection will: chọn **Keep current value**.
12. Xác nhận và đóng hộp thoại.

Khi người dùng click mark Sales, Cost hoặc Profit, parameter pMetric nhận đúng chuỗi tương ứng. Tất cả worksheet có dùng Selected Metric Value hoặc pMetric sẽ cập nhật.

### 7.1. Vì sao chọn Run action on = Select?

- **Hover:** thay đổi parameter khi rê chuột; dễ gây nhấp nháy và đổi chỉ số ngoài ý muốn.
- **Select:** thay đổi khi người dùng click chọn mark; phù hợp với thao tác chọn chỉ số có chủ đích.
- **Menu:** chạy từ menu ngữ cảnh của mark; phù hợp khi muốn người dùng chủ động mở menu và chọn hành động.

Với selector dạng nút, Select thường dễ hiểu và dễ kiểm thử nhất.

### 7.2. Vì sao chọn Keep current value khi bỏ chọn?

Khi người dùng click một lựa chọn, parameter đã được cập nhật. Nếu họ click vùng trống hoặc bỏ chọn mark, cấu hình **Keep current value** giữ chỉ số vừa chọn.

Nếu chọn Set value to, Tableau sẽ đưa parameter về một giá trị cố định khi selection bị xóa. Nếu chọn Set to null, parameter có thể rỗng và calculated field CASE không trả về giá trị nào.

Đối với dashboard cần giữ lựa chọn chỉ số, Keep current value thường là hành vi mong muốn.

## 8. Giữ phạm vi filter trong khi chuyển chỉ số

Đây là cấu hình quan trọng nhất của bài học.

### 8.1. Đặt filter trên các worksheet phân tích

Tạo các filter:

- Year.
- Region.
- Month.

Đưa chúng vào dashboard dưới dạng filter controls hoặc dashboard filter actions từ visual phân tích. Đặt phạm vi Apply to Worksheets cho các worksheet cần nhận bộ lọc.

Nếu các worksheet dùng chung nguồn Sales, có thể áp dụng filter cho tất cả worksheet sử dụng nguồn đó. Nếu có nhiều data source, kiểm tra relationship và cấu hình Apply to Worksheets/All Using Related Data Sources phù hợp.

### 8.2. Không biến selector thành filter action

Chọn worksheet Chọn chỉ số, sau đó kiểm tra tùy chọn **Use as Filter**. Tắt tùy chọn này nếu nó tạo filter action không mong muốn.

Trong Dashboard → Actions:

- Giữ action PA - Chọn chỉ số kiểu Change Parameter.
- Xóa hoặc sửa Filter Action tự động được tạo từ selector nếu không có nhu cầu lọc dữ liệu.
- Không để selector gửi Region, Month hoặc Metric helper field sang các worksheet phân tích.

Khi click Sales/Cost/Profit, chỉ parameter thay đổi. Filter Year/Region/Month vẫn giữ trạng thái đang chọn.

### 8.3. Selector nên là nguồn độc lập

Nếu bảng Metric Selector độc lập với Sales, các filter Year/Region/Month không tác động đến ba lựa chọn. Điều này tránh tình huống người dùng chọn North rồi chỉ còn một số lựa chọn metric hoặc selector biến mất do filter.

Không liên kết bảng Metric Selector với bảng Sales bằng relationship chỉ để tạo selector. Nó là danh sách lựa chọn giao diện, không phải dimension phân tích của fact.

## 9. Ví dụ kiểm thử: chuyển chỉ số nhưng giữ phạm vi North

Thiết lập filter:

- Year = 2026.
- Region = North.
- Month = Jan và Feb.

Giá trị ban đầu của pMetric = Sales. KPI hiển thị 500 nghìn VND.

Người dùng click Cost:

- pMetric đổi từ Sales sang Cost.
- Selected Metric Value tính SUM(Cost).
- KPI hiển thị 390 nghìn VND.
- Year vẫn là 2026.
- Region vẫn là North.
- Month vẫn là Jan và Feb.

Người dùng click Profit:

- pMetric đổi sang Profit.
- KPI hiển thị 110 nghìn VND.
- Bộ lọc Year/Region/Month vẫn giữ nguyên.

Nếu sau đó người dùng đổi Month chỉ còn Jan:

- Sales = 250.
- Cost = 200.
- Profit = 50.

Parameter action không khóa bộ lọc. Người dùng vẫn có thể thay đổi phạm vi bằng slicer hoặc filter action riêng.

## 10. Phân biệt chuyển chỉ số với chuyển phạm vi chọn

Một dashboard có thể cần cả hai hành vi:

- Chuyển chỉ số: Sales/Cost/Profit bằng parameter action.
- Chuyển phạm vi: North/South hoặc sản phẩm bằng filter action, filter control hay set action.

Không nên dùng cùng một action cho cả hai mục đích nếu người dùng cần hiểu rõ tác động của từng thao tác.

| Người dùng thao tác | Cơ chế | Điều thay đổi |
|---|---|---|
| Click Sales/Cost/Profit | Parameter action | Giá trị pMetric |
| Chọn Year = 2026 | Filter control | Phạm vi dữ liệu theo năm |
| Click Region North trên biểu đồ vùng | Filter action nếu được cấu hình | Phạm vi dữ liệu theo vùng |
| Chọn nhiều sản phẩm vào nhóm quan tâm | Set action | Thành viên của set |

### 10.1. Trường hợp cần parameter action truyền một dimension

Có thể dùng parameter action để nhận một giá trị Region hoặc Customer ID, rồi dùng parameter trong calculated field. Tuy nhiên parameter vẫn chỉ lưu một giá trị. Nếu mục tiêu là lọc nhiều vùng hoặc nhiều khách hàng, dùng filter/set phù hợp hơn.

### 10.2. Không dùng parameter action để thay thế filter context

Một calculated field có thể tham chiếu parameter, nhưng parameter không tự tạo quan hệ giữa các bảng và không tự lọc fact. Nếu CASE trả về SUM(Sales), phạm vi dữ liệu vẫn đến từ filter context của worksheet và dashboard.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Click Cost nhưng KPI không đổi | Action không chạy, sai Source Field hoặc target parameter | Kiểm tra Dashboard → Actions, tên parameter và kiểu dữ liệu field |
| Parameter đổi nhưng biểu đồ không đổi | Worksheet chưa dùng calculated field phụ thuộc parameter | Đưa Selected Metric Value vào Marks/Rows/Columns |
| Chọn metric làm mất Region hoặc Month | Selector đang kích hoạt Filter Action hoặc Use as Filter | Tắt Use as Filter và xóa filter action ngoài ý muốn |
| Một số metric biến mất khỏi selector | Helper selector bị áp dụng filter nghiệp vụ | Dùng helper data source độc lập hoặc loại selector khỏi filter scope |
| Click một mark nhưng parameter nhận giá trị lạ | Source Field không phải nhãn metric hoặc aggregation không phù hợp | Dùng Metric string, mỗi lựa chọn một mark, Aggregation None |
| Bỏ chọn thì KPI trở về Sales | Clearing selection đặt Set value to Sales | Chuyển thành Keep current value nếu muốn giữ metric cuối |
| Bỏ chọn làm KPI rỗng | Clearing selection đặt Set to null | Đặt Keep current value hoặc giá trị mặc định có chủ đích |
| Chỉ số bị định dạng sai | Các measure có đơn vị khác nhau nhưng dùng format tĩnh | Tách nhóm đơn vị hoặc tạo hiển thị đơn vị động |
| Click selector làm highlight visual khác | Có Highlight Action hoặc tương tác mặc định | Kiểm tra Dashboard → Actions và cấu hình lại |
| Không chọn được nhiều metric | Parameter chỉ lưu một giá trị | Dùng set/filter action nếu nghiệp vụ cần multi-select |
| Giá trị KPI khác nguồn | Dữ liệu trùng, filter scope sai hoặc measure định nghĩa sai | Kiểm tra mức hạt, quan hệ và đối soát SUM từng trường |

## 12. Quy trình nghiệm thu parameter action

1. Mở dashboard ở trạng thái mặc định, xác nhận pMetric = Sales.
2. Đặt Year = 2026, Region = North, Month = Jan–Feb.
3. Ghi lại ba giá trị filter đang chọn.
4. Click Cost và xác nhận KPI = 390.
5. Kiểm tra Year, Region, Month vẫn giữ nguyên.
6. Click Profit và xác nhận KPI = 110.
7. Click Sales và xác nhận KPI = 500.
8. Bỏ chọn mark selector và xác nhận parameter vẫn giữ giá trị vừa chọn.
9. Chọn Month = Jan, sau đó chuyển lần lượt Sales/Cost/Profit; xác nhận 250/200/50.
10. Chọn Region = South và Month = Jan–Feb; xác nhận 400/320/80.
11. Kiểm tra selector vẫn hiện đủ ba lựa chọn khi filter thay đổi.
12. Mở Dashboard → Actions và xác nhận selector chỉ kích hoạt parameter action cần thiết.
13. Lưu workbook, publish bản thử nghiệm và kiểm tra lại hành vi trên môi trường người dùng sẽ sử dụng.

## 13. Bài thực hành: dashboard bán hàng với metric selector

Một dashboard dùng dữ liệu:

| Order ID | Year | Month | Region | Sales | Cost | Profit |
|---|---:|---|---|---:|---:|---:|
| O01 | 2026 | Jan | North | 100 | 80 | 20 |
| O02 | 2026 | Jan | North | 150 | 120 | 30 |
| O03 | 2026 | Feb | North | 200 | 150 | 50 |
| O04 | 2026 | Feb | North | 50 | 40 | 10 |
| O05 | 2026 | Jan | South | 120 | 96 | 24 |
| O06 | 2026 | Feb | South | 180 | 144 | 36 |
| O07 | 2026 | Feb | South | 100 | 80 | 20 |

Nhóm BI muốn một KPI chart duy nhất có thể đổi giữa Sales, Cost và Profit. Người dùng cần lọc theo Year, Region và Month. Việc đổi metric không được xóa các filter đang chọn.

**Yêu cầu:**

1. Tạo parameter string pMetric với Sales, Cost, Profit.
2. Tạo bảng Metric Selector độc lập và worksheet Chọn chỉ số.
3. Tạo calculated field Selected Metric Value bằng CASE.
4. Tạo parameter action từ Metric sang pMetric, Run on Select, Aggregation None, clearing selection Keep current value.
5. Đưa KPI chart và filter Year/Region/Month vào dashboard.
6. Tắt Use as Filter trên selector và kiểm tra không có Filter Action ngoài ý muốn.
7. Kiểm thử phạm vi Year 2026, Region North, Month Jan–Feb.
8. Chuyển lần lượt Sales, Cost, Profit và ghi lại kết quả.
9. Bỏ chọn mark selector và kiểm tra parameter.
10. Thử đổi Region sang South và Month sang Jan–Feb rồi lặp lại việc chuyển metric.

### Gợi ý tự đối chiếu

- pMetric mặc định = Sales.
- Với Year 2026, Region North, Month Jan–Feb: Sales = **500**, Cost = **390**, Profit = **110** (nghìn VND).
- Với North, Month Jan: Sales = **250**, Cost = **200**, Profit = **50**.
- Với South, Month Jan–Feb: Sales = **400**, Cost = **320**, Profit = **80**.
- Chuyển metric chỉ thay đổi parameter và giá trị measure được hiển thị; Year/Region/Month giữ nguyên.
- Khi bỏ chọn selector, Keep current value giữ metric cuối cùng.
- Selector helper độc lập vẫn hiển thị Sales, Cost, Profit dù dashboard đang lọc North hoặc South.

## 14. Checklist trước khi bàn giao

### Parameter và calculated field

- [ ] Parameter có đúng kiểu dữ liệu và giá trị hợp lệ.
- [ ] Giá trị mặc định được xác định rõ.
- [ ] Source Field của action cùng kiểu với parameter.
- [ ] Mỗi mark selector truyền đúng một giá trị.
- [ ] Calculated field xử lý đủ mọi giá trị parameter.
- [ ] Các measure trong cùng parameter có đơn vị/format tương thích hoặc có cách hiển thị riêng.

### Action và filter scope

- [ ] Source Sheet đúng là worksheet selector.
- [ ] Run action on được chọn có chủ đích.
- [ ] Clearing selection được đặt đúng hành vi.
- [ ] Selector không kích hoạt Filter/Highlight Action ngoài ý muốn.
- [ ] Filter Year/Region/Month áp dụng đúng các worksheet phân tích.
- [ ] Selector không bị filter nghiệp vụ làm mất lựa chọn.
- [ ] Parameter action không bị nhầm với filter action hoặc set action.

### Kiểm thử và vận hành

- [ ] Đã kiểm tra Sales, Cost và Profit bằng số liệu độc lập.
- [ ] Đã chuyển metric trong nhiều phạm vi filter khác nhau.
- [ ] Đã kiểm tra hành vi khi bỏ chọn mark.
- [ ] Tiêu đề và đơn vị hiển thị đúng chỉ số đang chọn.
- [ ] Đã kiểm tra dashboard sau khi publish.
- [ ] Đã ghi lại cách thay đổi danh sách metric khi bảo trì workbook.

## Ghi nhớ

**Parameter action đổi giá trị parameter; filter context quyết định dữ liệu nào được tính.** Dùng worksheet selector độc lập, truyền nhãn metric vào parameter string, chọn Run on Select và Keep current value khi bỏ chọn. Calculated field CASE chọn Sales, Cost hoặc Profit; các filter Year, Region và Month tiếp tục áp dụng trên worksheet phân tích. Hãy kiểm tra không có Filter Action ngoài ý muốn và đối soát KPI ở nhiều phạm vi trước khi bàn giao dashboard BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Tableau Help — Create Parameters](https://help.tableau.com/current/pro/desktop/en-us/parameters_create.htm)
- [Tableau Help — Parameter Actions](https://help.tableau.com/current/pro/desktop/en-us/actions_parameters.htm)
- [Tableau Help — Filter Actions](https://help.tableau.com/current/pro/desktop/en-us/actions_filter.htm)
- [Tableau Help — Set Actions](https://help.tableau.com/current/pro/desktop/en-us/actions_sets.htm)
