# Dựng worksheet bằng Rows, Columns và Marks rồi đối chiếu với bảng nguồn

> **Chương:** Tableau và mô hình dữ liệu  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Trong Tableau, một worksheet được hình thành bằng cách đặt các trường lên Rows, Columns, Filters và Marks. Cùng một bảng nguồn có thể tạo ra biểu đồ cột, bảng chéo hoặc bảng số liệu chi tiết tùy theo các trường được đặt ở đâu. Vì vậy, để xây dựng worksheet đúng, người làm BI phải hiểu grain của dữ liệu, vai trò dimension/measure, cách Tableau tổng hợp measure và cách các trường trên Marks card làm thay đổi số mark.

Bài này dùng một bảng dữ liệu bán hàng có nhiều dòng cho cùng một đơn hàng. Bạn sẽ dựng biểu đồ doanh thu theo khu vực, bảng chéo theo khu vực và nhóm hàng, sau đó đối chiếu từng kết quả với phép cộng độc lập từ bảng nguồn. Cách làm này giúp phát hiện sai lệch do chọn nhầm aggregation, thay đổi level of detail hoặc join làm nhân bản dòng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định grain của bảng nguồn trước khi dựng worksheet.
2. Phân biệt dimension và measure trong Data pane.
3. Đưa trường lên Rows, Columns và Filters để tạo cấu trúc view.
4. Chọn mark type và sử dụng Color, Size, Label, Detail, Tooltip trên Marks card.
5. Giải thích vì sao thêm một dimension có thể làm tăng số mark.
6. Tạo bar chart doanh thu theo Region.
7. Tạo text table/crosstab doanh thu theo Region và Category.
8. Kiểm tra SUM(Sales), COUNT(LineID) và COUNTD(OrderID).
9. Đối chiếu kết quả Tableau với bảng nguồn và tổng độc lập.
10. Phát hiện lỗi do join, sai grain hoặc aggregation không phù hợp.

## 2. Bảng nguồn và grain của dữ liệu

Giả sử bạn nhận được bảng SalesLines từ hệ thống bán hàng. Mỗi dòng đại diện cho **một dòng hàng trong đơn hàng**, không phải một đơn hàng hoàn chỉnh.

| LineID | OrderID | OrderDate | Region | Category | Sales (nghìn VND) | Quantity |
|---|---|---|---|---|---:|---:|
| L001 | O-100 | 2026-01-05 | North | Furniture | 120 | 2 |
| L002 | O-100 | 2026-01-05 | North | Office Supplies | 30 | 3 |
| L003 | O-101 | 2026-01-06 | South | Furniture | 80 | 1 |
| L004 | O-102 | 2026-01-07 | North | Technology | 200 | 1 |
| L005 | O-103 | 2026-01-08 | South | Office Supplies | 50 | 5 |
| L006 | O-104 | 2026-01-09 | East | Technology | 150 | 1 |
| L007 | O-105 | 2026-01-10 | East | Furniture | 90 | 1 |
| L008 | O-106 | 2026-01-11 | South | Technology | 70 | 1 |

**Grain:** một dòng cho một dòng hàng. LineID là khóa duy nhất của dòng; OrderID có thể lặp lại vì một đơn hàng có thể có nhiều dòng hàng.

| Trường | Vai trò dự kiến | Ý nghĩa |
|---|---|---|
| LineID | Dimension / khóa dòng | Nhận diện từng dòng nguồn |
| OrderID | Dimension | Nhận diện đơn hàng; có thể lặp giữa các dòng |
| OrderDate | Dimension ngày | Phân tích theo thời gian |
| Region | Dimension | Nhóm dữ liệu theo khu vực |
| Category | Dimension | Nhóm dữ liệu theo ngành hàng |
| Sales | Measure | Giá trị doanh thu cần tổng hợp |
| Quantity | Measure | Số lượng hàng cần tổng hợp |

Đơn vị Sales trong bài là nghìn VND. Khi trình bày, giữ nguyên đơn vị này trên worksheet để người xem không nhầm 790 với 790 VND.

## 3. Tính kết quả chuẩn từ bảng nguồn trước khi mở Tableau

Trước khi dựng biểu đồ, tính độc lập tổng doanh thu từ tám dòng:

\[
120 + 30 + 80 + 200 + 50 + 150 + 90 + 70 = 790
\]

### 3.1. Tổng theo Region

| Region | Các dòng Sales | Tổng chuẩn |
|---|---|---:|
| North | 120 + 30 + 200 | 350 |
| South | 80 + 50 + 70 | 200 |
| East | 150 + 90 | 240 |
| **Grand Total** | | **790** |

### 3.2. Tổng theo Category

| Category | Các dòng Sales | Tổng chuẩn |
|---|---|---:|
| Furniture | 120 + 80 + 90 | 290 |
| Office Supplies | 30 + 50 | 80 |
| Technology | 200 + 150 + 70 | 420 |
| **Grand Total** | | **790** |

### 3.3. Bảng chéo Region × Category

| Region | Furniture | Office Supplies | Technology | Total |
|---|---:|---:|---:|---:|
| North | 120 | 30 | 200 | 350 |
| South | 80 | 50 | 70 | 200 |
| East | 90 | 0 | 150 | 240 |
| **Grand Total** | **290** | **80** | **420** | **790** |

Ngoài doanh thu, các kết quả kiểm tra số dòng:

- Số dòng nguồn = 8.
- Số đơn hàng duy nhất = 7 vì O-100 xuất hiện ở hai dòng.
- Số dòng theo Region: North = 3, South = 3, East = 2.
- Số đơn duy nhất theo Region: North = 2, South = 3, East = 2.

Đây là bộ kết quả đối chiếu cho các worksheet ở phần sau. Nếu Tableau không khớp, hãy kiểm tra aggregation, filter, grain và data model trước khi thay đổi số liệu nguồn.

## 4. Kết nối nguồn và kiểm tra Data Source

Trong Tableau Desktop:

1. Chọn kết nối phù hợp, ví dụ Microsoft Excel hoặc Text File.
2. Chọn file có bảng SalesLines.
3. Mở trang Data Source.
4. Kiểm tra tên bảng, tên cột, kiểu dữ liệu và preview.
5. Xác nhận Sales và Quantity là số; OrderDate là Date; Region, Category, OrderID là các trường phân loại.
6. Kiểm tra tám dòng dữ liệu mẫu đã được nạp đủ.
7. Chuyển sang Sheet 1 để bắt đầu dựng worksheet.

Không nên vội kéo trường lên view nếu kiểu dữ liệu bị nhận sai. Ví dụ Sales bị nhận thành String sẽ không được tổng hợp như một measure số. Nếu OrderDate bị nhận thành String, Tableau có thể sắp xếp ngày theo chữ thay vì thứ tự thời gian.

## 5. Hiểu Dimension, Measure và màu xanh dương/xanh lá

Tableau tự gán vai trò ban đầu cho trường dựa trên kiểu dữ liệu và nội dung:

- **Dimension** dùng để phân nhóm, chia lát hoặc mô tả dữ liệu, ví dụ Region, Category, OrderID.
- **Measure** là giá trị định lượng có thể tổng hợp, ví dụ Sales và Quantity.
- Trường **discrete** thường hiển thị pill màu xanh dương và tạo header riêng cho từng giá trị.
- Trường **continuous** thường hiển thị pill màu xanh lá và tạo trục liên tục.

Dimension thường tạo header trên Rows/Columns; measure thường được tổng hợp khi đưa vào view. Tuy vậy, màu xanh dương/xanh lá biểu thị discrete/continuous, không phải đơn giản là dimension/measure. Một measure có thể chuyển sang discrete; ngày có thể dùng dạng discrete hoặc continuous.

Ví dụ trong bài:

| Trường | Cách dùng thường gặp |
|---|---|
| Region | Dimension, discrete, màu xanh dương |
| Category | Dimension, discrete, màu xanh dương |
| OrderDate | Date dimension, có thể discrete hoặc continuous |
| SUM(Sales) | Measure, continuous, màu xanh lá |
| COUNTD(OrderID) | Measure tổng hợp số đơn duy nhất |

Khi kéo Sales vào view, Tableau thường áp dụng aggregation mặc định, ví dụ SUM(Sales). Luôn đọc nhãn trên pill để xác nhận đang dùng SUM, AVG, MIN, MAX hay COUNT. Không mặc định rằng mọi measure đều phải dùng SUM.

## 6. Dựng biểu đồ doanh thu theo Region bằng Rows và Columns

Tạo worksheet mới và đổi tên thành Sales by Region.

1. Kéo Region từ Data pane vào **Rows**.
2. Kéo Sales vào **Columns**.
3. Kiểm tra pill trên Columns là SUM(Sales).
4. Tableau thường tự chọn mark type Bar vì view có dimension và measure phù hợp.
5. Nếu chưa phải bar chart, mở menu mark type trên Marks card và chọn **Bar**.
6. Sắp xếp giảm dần theo SUM(Sales).
7. Kéo SUM(Sales) vào **Label** trên Marks card để hiện giá trị trên thanh.
8. Mở Tooltip để xác nhận Region và doanh thu xuất hiện khi rê chuột.

Kết quả:

| Thứ tự | Region | SUM(Sales) |
|---:|---|---:|
| 1 | North | 350 |
| 2 | East | 240 |
| 3 | South | 200 |

Nếu muốn biểu đồ cột đứng, có thể hoán đổi trường giữa Rows và Columns hoặc dùng nút Swap Rows and Columns. Trục đo vẫn phải là SUM(Sales).

### 6.1. Kiểm tra số mark

View này có ba mark vì Region có ba giá trị: North, South và East. Mỗi mark đại diện cho một nhóm dữ liệu đã được tổng hợp theo Region.

Nếu bạn kéo thêm Category vào Rows dưới Region, view sẽ có tám tổ hợp Region–Category có dữ liệu trong bộ nguồn mẫu. Khi thêm dimension, Tableau chia dữ liệu thành nhóm chi tiết hơn và measure được tính lại trong từng nhóm.

## 7. Sử dụng Marks card đúng mục đích

Marks card điều khiển cách dữ liệu được biểu diễn. Các thuộc tính thường dùng:

| Thuộc tính | Công dụng | Ví dụ trong bài |
|---|---|---|
| Mark type | Chọn Bar, Line, Circle, Text... | Bar cho doanh thu theo Region |
| Color | Màu sắc của mark | Tô màu theo Category |
| Size | Kích thước mark | Biểu diễn thêm một measure nếu phù hợp |
| Label | Nhãn hiển thị trên mark | Hiện SUM(Sales) |
| Detail | Thêm dimension vào level of detail của mark | Phân biệt mark theo OrderID |
| Tooltip | Thông tin khi rê chuột | Region, Category, Sales, OrderID |

Ví dụ:

- Đặt Category vào Color để mỗi nhóm hàng có màu riêng.
- Đặt SUM(Sales) vào Label để người xem đọc số trực tiếp.
- Đặt OrderID vào Tooltip để người xem có thể kiểm tra thông tin đơn khi rê chuột.
- Chỉ đặt OrderID vào Detail nếu bạn thực sự muốn chia mark theo từng đơn hàng.

**Cảnh báo về Detail:** nếu view đang có một mark cho mỗi Region, kéo OrderID vào Detail sẽ tạo mark ở mức Region × OrderID. Doanh thu không còn là một thanh duy nhất cho mỗi Region; nó được tách theo từng đơn. Trường trên Detail không tạo header mới như Rows/Columns, nhưng vẫn có thể làm tăng level of detail và số mark.

Tương tự, thêm dimension vào Color, Shape, Size hoặc Text cũng có thể chia mark theo thành viên dimension. Hãy quan sát số mark và tổng sau mỗi lần thêm trường.

## 8. Dựng bảng chéo Region × Category

Tạo worksheet mới tên Sales Cross-tab.

1. Kéo Region vào Rows.
2. Kéo Category vào Columns.
3. Mở menu mark type trên Marks card và chọn **Text**.
4. Kéo Sales vào **Text** trên Marks card.
5. Xác nhận pill là SUM(Sales).
6. Chọn Analysis → Totals để bật Grand Total cho hàng/cột nếu cần.
7. Định dạng số để hiển thị rõ đơn vị nghìn VND.

Tableau tạo bảng chéo với một ô cho mỗi tổ hợp Region × Category có dữ liệu. Kết quả phải khớp:

| Region | Furniture | Office Supplies | Technology | Total |
|---|---:|---:|---:|---:|
| North | 120 | 30 | 200 | 350 |
| South | 80 | 50 | 70 | 200 |
| East | 90 | — (không có dòng) | 150 | 240 |
| **Grand Total** | **290** | **80** | **420** | **790** |

Tổ hợp East × Office Supplies không có dòng nguồn. Ô trong worksheet có thể để trống; dấu gạch trong bảng trên có nghĩa là không có dòng nguồn. Khi tự cộng các giá trị để đối chiếu tổng, tổ hợp không có dòng đóng góp 0 vào phép cộng, nhưng không được tự tạo một giao dịch Sales = 0.

Có thể tạo crosstab trực tiếp từ một view khác bằng Worksheet → Duplicate as Crosstab. Tuy nhiên, để học cách kiểm soát cấu trúc, nên tự đặt Region, Category và SUM(Sales) lên các shelf.

## 9. Đối chiếu từng kết quả với bảng nguồn

Không chỉ nhìn biểu đồ và kết luận đúng vì tổng Grand Total có vẻ hợp lý. Hãy kiểm tra theo ba cấp:

**Cấp 1 — Tổng toàn bộ**

- Bảng nguồn: 790.
- Worksheet Sales by Region: 350 + 240 + 200 = 790.
- Worksheet Sales Cross-tab: 290 + 80 + 420 = 790.

**Cấp 2 — Tổng theo từng nhóm**

So sánh North 350, South 200, East 240; sau đó so sánh Furniture 290, Office Supplies 80, Technology 420.

**Cấp 3 — Ô giao nhau**

So sánh từng cặp Region × Category với bảng nguồn. Ví dụ North × Technology phải là 200; South × Office Supplies phải là 50; East × Furniture phải là 90.

Nếu Grand Total đúng nhưng một số ô sai, có thể dữ liệu bị phân bổ nhầm nhóm hoặc filter không giống nhau giữa hai view. Nếu tất cả các ô đúng nhưng Grand Total sai, kiểm tra cách hiển thị total, cách tổng hợp measure hoặc các trường đang nằm ngoài dự kiến trên Marks card.

## 10. Kiểm tra số dòng và số đơn duy nhất

Do OrderID lặp lại ở hai dòng của O-100, không dùng COUNT(OrderID) để đại diện số đơn duy nhất.

Tạo calculated field Order Count:

~~~tableau
COUNTD([OrderID])
~~~

Đưa Region vào Rows và Order Count vào Text trên Marks card. Kết quả:

| Region | COUNTD(OrderID) |
|---|---:|
| North | 2 |
| South | 3 |
| East | 2 |
| **Grand Total** | **7** |

Tạo calculated field Line Count:

~~~tableau
COUNT([LineID])
~~~

Kết quả theo Region:

| Region | COUNT(LineID) |
|---|---:|
| North | 3 |
| South | 3 |
| East | 2 |
| **Grand Total** | **8** |

COUNTD tính số giá trị OrderID duy nhất; COUNT(LineID) đếm số dòng có LineID. Hai chỉ số trả lời hai câu hỏi khác nhau. Trong các nguồn có OrderID trống, cần xác định cách xử lý giá trị null và kiểm tra riêng số dòng thiếu khóa.

Grand Total của COUNTD được tính lại trên toàn bộ dữ liệu trong phạm vi view, không phải lúc nào cũng bằng phép cộng số distinct của từng nhóm. Trong bộ dữ liệu này, mỗi OrderID chỉ thuộc một Region nên 2 + 3 + 2 = 7; ở dữ liệu thực, một đơn có thể xuất hiện ở nhiều nhóm nếu grain hoặc nghiệp vụ cho phép.

## 11. Dùng Filters để kiểm tra một lát cắt dữ liệu

Tạo filter theo Category:

1. Kéo Category vào Filters.
2. Chọn Technology.
3. Nếu cần, nhấp phải trường Category và chọn Show Filter để hiển thị bộ lọc trên worksheet.
4. Đối chiếu tổng sau lọc.

Kết quả mong đợi:

| Region | Technology Sales |
|---|---:|
| North | 200 |
| South | 70 |
| East | 150 |
| **Grand Total** | **420** |

Tiếp theo, chọn Region = North và Category = Technology. Kết quả phải còn **200**.

Khi đối chiếu hai worksheet, bảo đảm filter giống nhau. Một sheet có filter Category = Technology trong khi sheet còn lại không có filter sẽ tạo ra chênh lệch hợp lệ do ngữ cảnh phân tích khác nhau, không phải lỗi phép cộng.

## 12. Kiểm tra ngày và mức thời gian

Đưa OrderDate vào Columns hoặc Filters:

- Dùng Exact Date hoặc ngày rời rạc để kiểm tra từng ngày.
- Dùng Month/Quarter/Year để tổng hợp theo kỳ.
- Kiểm tra biểu tượng và màu pill để biết ngày đang là discrete header hay continuous axis.

Với nguồn mẫu, toàn bộ ngày nằm trong tháng 01/2026 nên tổng tháng 01 phải là 790. Nếu lọc từ 06/01 đến 09/01, các dòng được giữ lại là:

- 06/01: 80.
- 07/01: 200.
- 08/01: 50.
- 09/01: 150.
- Tổng: **480**.

Nếu ngày bắt đầu/kết thúc bị diễn giải sai do kiểu dữ liệu hoặc timezone, kiểm tra kiểu trường ở Data Source và cách nguồn lưu timestamp. Không đổi định dạng hiển thị để che lỗi giá trị ngày.

## 13. Đối chiếu bằng View Data và bảng nguồn độc lập

Khi một mark có giá trị khác dự kiến:

1. Chọn mark cần kiểm tra.
2. Mở View Data từ menu mark hoặc menu Analysis tùy phiên bản.
3. Kiểm tra dữ liệu Summary và Underlying nếu tùy chọn được cung cấp.
4. Xác định các dòng nguồn tạo ra mark đó.
5. So sánh với các dòng tương ứng trong SalesLines.
6. Kiểm tra filter, dimension trên Rows/Columns và trường trên Marks card.

Đối với bar North = 350, underlying rows phải là L001 = 120, L002 = 30 và L004 = 200. Nếu View Data có nhiều hơn ba dòng, hãy tìm nguyên nhân ở data model hoặc join. Nếu chỉ có ba dòng nhưng tổng khác 350, kiểm tra kiểu dữ liệu, aggregation hoặc phép tính được dùng.

Nên lưu một bảng đối chiếu nhỏ cùng workbook hoặc trong tài liệu kiểm soát báo cáo:

| Chỉ số | Nguồn độc lập | Tableau | Chênh lệch |
|---|---:|---:|---:|
| Total Sales | 790 | 790 | 0 |
| North Sales | 350 | 350 | 0 |
| South Sales | 200 | 200 | 0 |
| East Sales | 240 | 240 | 0 |
| Technology Sales | 420 | 420 | 0 |
| Distinct Orders | 7 | 7 | 0 |

## 14. Cẩn thận với Relationships, Joins và dữ liệu bị nhân bản

Tableau có hai lớp trong data model:

- **Logical layer:** các logical tables được kết nối bằng relationships. Các bảng vẫn độc lập và Tableau quyết định cách kết hợp dữ liệu theo ngữ cảnh của worksheet.
- **Physical layer:** các physical tables được ghép bằng joins hoặc unions thành một cấu trúc phẳng bên trong logical table.

Relationship và join không giống nhau. Join hợp nhất dòng trước khi phân tích và có thể làm trùng hoặc loại giá trị khi các bảng có grain khác nhau. Relationship giữ các logical tables riêng và để Tableau truy vấn theo ngữ cảnh phân tích.

Ví dụ:

- OrderHeader: một dòng cho mỗi OrderID, có OrderTotal.
- OrderLines: nhiều dòng cho mỗi OrderID, có LineSales.

Nếu join OrderHeader vào OrderLines rồi SUM(OrderTotal), giá trị OrderTotal có thể bị lặp theo số dòng hàng. Một đơn có hai dòng hàng có thể làm tổng OrderTotal bị cộng hai lần. Đừng dùng cùng một phép SUM cho measure ở hai grain khác nhau mà không kiểm tra.

Quy tắc thực hành:

1. Xác định grain của từng bảng trước khi nối.
2. Ưu tiên relationship ở logical layer khi cần phân tích nhiều bảng có grain khác nhau.
3. Chỉ dùng physical join khi cần một bảng phẳng và đã xác định rõ cardinality, join keys và join type.
4. Sau khi thay đổi data model, kiểm tra lại tổng nguồn, số dòng và số đơn duy nhất.
5. Nếu số dòng hoặc doanh thu tăng bất thường sau join, xem lại các khóa có trùng ở phía được giả định là một.

## 15. Những lỗi thường gặp khi dựng worksheet

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Doanh thu lớn gấp đôi hoặc nhiều lần | Join làm nhân bản dòng | So sánh số dòng trước/sau join và xem underlying data |
| Mỗi Region có nhiều thanh ngoài dự kiến | Có thêm dimension trên Rows hoặc Detail | Kiểm tra toàn bộ field pills trên shelves và Marks |
| Tổng doanh thu khác bảng nguồn | Filter không giống nhau hoặc aggregation sai | So sánh filter, SUM/AVG/COUNT và đơn vị |
| COUNT(OrderID) lớn hơn số đơn | OrderID lặp theo dòng hàng | Dùng COUNTD(OrderID) |
| Tháng sắp xếp theo chữ cái | Month Name là dimension rời rạc không được sắp theo ngày | Sort theo ngày hoặc số tháng |
| Biểu đồ có trục thay vì header | Trường đang ở dạng continuous | Kiểm tra màu pill và chuyển discrete nếu cần |
| Bảng chéo thiếu giá trị | Không có dòng cho tổ hợp dimension đó | Đối chiếu nguồn; không tự coi ô trống là giao dịch 0 |
| Grand Total không bằng tổng các hàng | Measure được tính lại ở cấp tổng hoặc COUNTD không cộng được | Kiểm tra tính chất measure và aggregation total |
| Tooltip hoặc label quá nhiều thông tin | Đưa quá nhiều trường vào Marks | Chỉ giữ thông tin phục vụ đọc và kiểm tra |

## 16. Tiêu chí chấp nhận có thể kiểm thử

Dùng bảng SalesLines ở mục 2:

| Mã | Thao tác | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kết nối bảng nguồn | Đọc đủ 8 dòng |
| **AC-02** | Kiểm tra kiểu trường | Sales, Quantity là số; OrderDate là Date |
| **AC-03** | Đặt Region lên Rows và SUM(Sales) lên Columns | Tạo 3 mark theo Region |
| **AC-04** | Đối chiếu North | 350 nghìn VND |
| **AC-05** | Đối chiếu South | 200 nghìn VND |
| **AC-06** | Đối chiếu East | 240 nghìn VND |
| **AC-07** | Đối chiếu Grand Total | 790 nghìn VND |
| **AC-08** | Đặt Region Rows, Category Columns, SUM(Sales) Text | Crosstab có các ô theo nguồn |
| **AC-09** | Đối chiếu Furniture | 290 nghìn VND |
| **AC-10** | Đối chiếu Office Supplies | 80 nghìn VND |
| **AC-11** | Đối chiếu Technology | 420 nghìn VND |
| **AC-12** | Đối chiếu North × Technology | 200 nghìn VND |
| **AC-13** | Đối chiếu South × Office Supplies | 50 nghìn VND |
| **AC-14** | Đối chiếu East × Furniture | 90 nghìn VND |
| **AC-15** | Tính COUNTD(OrderID) | 7 đơn duy nhất |
| **AC-16** | Tính COUNT(LineID) | 8 dòng nguồn |
| **AC-17** | Lọc Category = Technology | 420 nghìn VND |
| **AC-18** | Lọc Region = North và Category = Technology | 200 nghìn VND |
| **AC-19** | Lọc OrderDate từ 06/01 đến 09/01/2026 | 480 nghìn VND |
| **AC-20** | Đối chiếu View Data của North | Có đúng 3 dòng L001, L002, L004 và tổng 350 |

## 17. Checklist trước khi bàn giao worksheet

- [ ] Đã ghi rõ grain của bảng nguồn?
- [ ] Đã xác định khóa dòng và khóa nghiệp vụ?
- [ ] Đã kiểm tra kiểu dữ liệu của Date và các measure số?
- [ ] Đã xác nhận measure đang dùng aggregation đúng?
- [ ] Đã đặt đúng dimension và measure trên Rows/Columns?
- [ ] Đã kiểm tra mark type trên Marks card?
- [ ] Đã kiểm tra Color, Size, Label, Detail và Tooltip?
- [ ] Đã kiểm tra số mark sau khi thêm dimension?
- [ ] Đã đối chiếu bar chart theo Region?
- [ ] Đã đối chiếu crosstab theo Region × Category?
- [ ] Đã kiểm tra COUNTD(OrderID) và COUNT(LineID)?
- [ ] Đã đồng bộ filter giữa worksheet và bảng nguồn?
- [ ] Đã kiểm tra Grand Total và các tổ hợp dimension?
- [ ] Đã dùng View Data để truy vết mark có chênh lệch?
- [ ] Đã kiểm tra join/relationship để tránh nhân bản dòng?
- [ ] Đã ghi đơn vị đo và thời điểm dữ liệu?

**Ghi nhớ:** Rows và Columns xác định cấu trúc view; Marks card xác định cách từng nhóm dữ liệu được biểu diễn. Dimension quyết định cách chia nhóm, measure được tổng hợp theo nhóm đó. Hãy dựng worksheet từ grain đã biết, xác nhận từng aggregation và đối chiếu tổng theo Region, Category, từng ô giao nhau với bảng nguồn trước khi bàn giao.

**Tài liệu tham khảo chính thức:**

- [Shelves and Cards Reference — Tableau](https://help.tableau.com/current/pro/desktop/en-us/buildmanual_shelves.htm)
- [Dimensions and Measures, Blue and Green — Tableau](https://help.tableau.com/current/pro/desktop/en-us/datafields_typesandroles.htm)
- [Control the Appearance of Marks in the View — Tableau](https://help.tableau.com/current/pro/desktop/en-us/viewparts_marks_markproperties.htm)
- [Change the Type of Mark in the View — Tableau](https://help.tableau.com/current/pro/desktop/en-us/viewparts_marks_marktypes.htm)
- [The Tableau Data Model — Tableau](https://help.tableau.com/current/pro/desktop/en-us/datasource_datamodel.htm)
- [Relate Your Data — Tableau](https://help.tableau.com/current/pro/desktop/en-us/relate_tables.htm)
- [Questions about Relationships, the Data Model, and Data Sources — Tableau](https://help.tableau.com/current/pro/desktop/en-us/datasource_datamodel_faq.htm)
