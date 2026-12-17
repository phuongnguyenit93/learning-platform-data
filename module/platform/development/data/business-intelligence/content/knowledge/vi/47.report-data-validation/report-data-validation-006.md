# Kiểm thử bộ lọc, tổng cộng, phân cấp và các phép tính tương tác

> **Chương:** Kiểm tra số liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Lập kế hoạch kiểm thử cho bộ lọc, tổng cộng, phân cấp và phép tính tương tác trong báo cáo BI.
- Xác định kết quả mong đợi trước khi chạy dashboard.
- Kiểm tra bộ lọc đơn, đa lựa chọn, kết hợp và trạng thái không có dữ liệu.
- Đối soát grand total, subtotal và số liệu ở từng cấp phân nhóm.
- Kiểm tra hierarchy drill-down, drill-up và tổng ở cấp cha.
- Xác minh các phép tính phụ thuộc ngữ cảnh như percent of total, running total, average order value và profit margin.
- Kiểm tra tương tác giữa biểu đồ, slicer, filter control và date range.
- Phân biệt lỗi dữ liệu, lỗi công thức, lỗi filter context và lỗi hiển thị.
- Ghi nhận bằng chứng, expected result, actual result và PASS/FAIL.
- Áp dụng cùng một nguyên tắc kiểm thử trong Excel, Power BI, Tableau và Looker Studio/Looker.

## 2. Vì sao phải kiểm thử tương tác, không chỉ kiểm tra một con số?

Một báo cáo có thể hiển thị đúng tổng doanh thu khi mở lần đầu nhưng sai sau khi người dùng chọn khu vực, mở cấp sản phẩm hoặc nhấp vào một biểu đồ khác.

Ví dụ, tổng doanh thu toàn bộ là 4.150 triệu VND. Khi chọn Region = North, báo cáo phải chuyển sang 2.500 triệu VND. Nếu KPI vẫn giữ 4.150, filter chưa tác động đến KPI hoặc biểu đồ đang được cấu hình để không nhận tương tác. Nếu KPI chuyển sang một con số khác 2.500, cần kiểm tra filter, grain, join và công thức.

Kiểm thử báo cáo phải xác minh cả trạng thái ban đầu và trạng thái sau thao tác. Mỗi thao tác người dùng cần có kết quả mong đợi được xác định trước.

### 2.1. Bốn nhóm kiểm thử chính

| Nhóm | Nội dung cần xác minh |
|---|---|
| Bộ lọc | Chọn một giá trị, nhiều giá trị, kết hợp filter, xóa filter và không có dữ liệu |
| Tổng cộng | Grand total, subtotal, số dòng, distinct count và các chỉ số không cộng được |
| Phân cấp | Drill-down, drill-up, tổng cấp cha và thứ tự sắp xếp |
| Phép tính tương tác | Percent of total, running total, tỷ lệ, trung bình và phép tính thay đổi theo filter |

Các nhóm có liên hệ với nhau. Một percent of total có thể đúng ở trạng thái ban đầu nhưng sai khi chọn một Region; một subtotal có thể đúng nhưng grand total của distinct count không bằng tổng subtotal.

## 3. Bộ dữ liệu kiểm thử và giả định

Dùng dữ liệu bán hàng có grain một dòng cho một dòng hàng trong đơn. Các số tiền tính bằng **triệu VND**.

| Line ID | Order ID | Customer ID | Date | Region | Store | Category | Product | Qty | Sales | Cost |
|---|---|---|---|---|---|---|---|---:|---:|---:|
| T001 | O100 | C01 | 2025-01-05 | North | A | Electronics | Laptop | 1 | 1.000 | 700 |
| T002 | O100 | C01 | 2025-01-05 | North | A | Electronics | Mouse | 2 | 100 | 60 |
| T003 | O101 | C02 | 2025-01-08 | North | B | Home | Chair | 1 | 300 | 180 |
| T004 | O102 | C03 | 2025-01-12 | South | C | Electronics | Laptop | 1 | 1.000 | 700 |
| T005 | O103 | C03 | 2025-02-03 | South | C | Home | Desk | 1 | 500 | 300 |
| T006 | O104 | C01 | 2025-02-08 | North | B | Home | Chair | 2 | 600 | 360 |
| T007 | O105 | C04 | 2025-02-10 | South | D | Electronics | Mouse | 3 | 150 | 90 |
| T008 | O106 | C01 | 2025-02-15 | North | A | Home | Desk | 1 | 500 | 300 |

Giả định cho bộ kiểm thử:

- Line ID duy nhất, mỗi dòng đại diện một order item.
- Một Order ID có thể xuất hiện trên nhiều dòng hàng; O100 có hai dòng.
- Một Customer có thể mua ở nhiều Store hoặc nhiều tháng.
- Sales và Cost không âm; Profit = Sales − Cost.
- Không có thuế, phí giao hàng, hoàn tiền hoặc điều chỉnh ngoài các dòng trên.
- Date được hiểu theo ngày địa phương trong dữ liệu, không có chuyển đổi timezone.
- Tất cả dữ liệu thuộc năm 2025 và quý 1.

Trong môi trường thật, phải ghi lại timezone, đơn vị tiền, chính sách hoàn trả và cách xử lý dữ liệu đến muộn. Nếu giả định khác, expected result cũng phải được cập nhật theo định nghĩa KPI.

## 4. Tính baseline trước khi kiểm thử

Trước khi bật filter hoặc tương tác, tính các tổng kiểm soát từ dữ liệu nguồn.

### 4.1. Tổng toàn bộ

| Chỉ tiêu | Công thức | Kết quả |
|---|---|---:|
| Số dòng hàng | COUNT(Line ID) | 8 |
| Số đơn duy nhất | COUNT_DISTINCT(Order ID) | 7 |
| Số khách hàng duy nhất | COUNT_DISTINCT(Customer ID) | 4 |
| Quantity | SUM(Qty) | 12 |
| Sales | SUM(Sales) | 4.150 |
| Cost | SUM(Cost) | 2.690 |
| Profit | SUM(Sales − Cost) | 1.460 |
| Profit Margin | SUM(Profit) / SUM(Sales) | 35,18% |
| Average Order Value | SUM(Sales) / COUNT_DISTINCT(Order ID) | 592,86 |
| Sales per Unit | SUM(Sales) / SUM(Qty) | 345,83 |

AOV = 4.150 / 7 = 592,857..., làm tròn hai chữ số là 592,86 triệu VND/đơn.

Sales per Unit = 4.150 / 12 = 345,833..., làm tròn hai chữ số là 345,83 triệu VND/đơn vị. Đây là tỷ lệ có trọng số theo số lượng, không phải trung bình đơn giản của Sales trên từng dòng.

### 4.2. Tổng theo Region

| Region | Sales | Cost | Profit | Qty | Orders | Customers |
|---|---:|---:|---:|---:|---:|---:|
| North | 2.500 | 1.600 | 900 | 7 | 4 | 2 |
| South | 1.650 | 1.090 | 560 | 5 | 3 | 2 |
| **Total** | **4.150** | **2.690** | **1.460** | **12** | **7** | **4** |

Profit Margin North = 900 / 2.500 = 36,00%.

Profit Margin South = 560 / 1.650 = 33,94%.

Tỷ trọng Sales trong toàn bộ dữ liệu:

- North = 2.500 / 4.150 = 60,24%.
- South = 1.650 / 4.150 = 39,76%.

### 4.3. Tổng theo Store

| Store | Region | Sales | Cost | Profit | Qty | Orders | Customers |
|---|---|---:|---:|---:|---:|---:|---:|
| A | North | 1.600 | 1.060 | 540 | 4 | 2 | 1 |
| B | North | 900 | 540 | 360 | 3 | 2 | 2 |
| C | South | 1.500 | 1.000 | 500 | 2 | 2 | 1 |
| D | South | 150 | 90 | 60 | 3 | 1 | 1 |
| **Total** | | **4.150** | **2.690** | **1.460** | **12** | **7** | **4** |

### 4.4. Tổng theo Category và Product

| Category | Product | Sales | Cost | Profit | Qty |
|---|---|---:|---:|---:|---:|
| Electronics | Laptop | 2.000 | 1.400 | 600 | 2 |
| Electronics | Mouse | 250 | 150 | 100 | 5 |
| **Electronics subtotal** | | **2.250** | **1.550** | **700** | **7** |
| Home | Chair | 900 | 540 | 360 | 3 |
| Home | Desk | 1.000 | 600 | 400 | 2 |
| **Home subtotal** | | **1.900** | **1.140** | **760** | **5** |
| **Grand total** | | **4.150** | **2.690** | **1.460** | **12** |

### 4.5. Tổng theo tháng

| Month | Sales | Cost | Profit | Qty | Orders |
|---|---:|---:|---:|---:|---:|
| January 2025 | 2.400 | 1.640 | 760 | 5 | 3 |
| February 2025 | 1.750 | 1.050 | 700 | 7 | 4 |
| **Total** | **4.150** | **2.690** | **1.460** | **12** | **7** |

Các bảng baseline là oracle của bài kiểm thử. Khi dashboard trả kết quả khác, hãy xác định sai lệch ở dữ liệu, filter, aggregation, hierarchy hay công thức trước khi sửa báo cáo.

## 5. Kiểm thử bộ lọc

Mỗi filter cần có expected result cho trạng thái không chọn, chọn một giá trị, chọn nhiều giá trị, kết hợp với filter khác và xóa lựa chọn.

### 5.1. Ma trận filter cơ bản

| ID | Thao tác | Expected Sales | Expected Qty | Expected Orders |
|---|---|---:|---:|---:|
| F01 | Không filter | 4.150 | 12 | 7 |
| F02 | Region = North | 2.500 | 7 | 4 |
| F03 | Region = South | 1.650 | 5 | 3 |
| F04 | Category = Electronics | 2.250 | 7 | 3 |
| F05 | Category = Home | 1.900 | 5 | 4 |
| F06 | Month = January | 2.400 | 5 | 3 |
| F07 | Month = February | 1.750 | 7 | 4 |
| F08 | Store = C | 1.500 | 2 | 2 |
| F09 | Region = North và Category = Home | 1.400 | 4 | 3 |
| F10 | Region = South và Store = A | 0 dòng | 0 | 0 |
| F11 | Chọn cả North và South | 4.150 | 12 | 7 |
| F12 | Xóa toàn bộ filter | 4.150 | 12 | 7 |

F10 là trường hợp không có dữ liệu. Dashboard có thể hiển thị 0 hoặc trạng thái trống tùy thiết kế, nhưng không được giữ lại giá trị cũ hoặc tự bỏ filter để hiển thị tổng toàn bộ.

### 5.2. Kiểm tra filter kết hợp

Ví dụ Region = North và Category = Home giữ lại:

- T003: Chair, Sales 300.
- T006: Chair, Sales 600.
- T008: Desk, Sales 500.

Expected:

- Sales = 1.400.
- Cost = 840.
- Profit = 560.
- Qty = 4.
- Orders duy nhất = 3.
- Customers duy nhất = 2.

Nếu filter từng trường riêng lẻ đều đúng nhưng kết hợp sai, kiểm tra logic AND/OR, filter scope, relationship giữa bảng và cách biểu đồ nhận filter.

### 5.3. Kiểm tra date range

Với date range inclusive:

- 2025-01-01 đến 2025-01-31: Sales = 2.400.
- 2025-02-01 đến 2025-02-28: Sales = 1.750.
- 2025-01-05 đến 2025-01-08: Sales = 1.400.
- 2025-01-09 đến 2025-01-11: không có dòng, Sales = 0 hoặc trạng thái trống theo quy ước.

Kiểm tra cả ngày bắt đầu, ngày kết thúc, tháng chuyển tiếp và timezone. Nếu nguồn là timestamp, xác nhận ranh giới ngày được hiểu theo timezone nào.

### 5.4. Kiểm tra hành vi filter control

Với mỗi control, kiểm tra:

- Giá trị mặc định khi mở báo cáo.
- Single-select và multi-select.
- Tìm kiếm giá trị trong danh sách dài.
- Chọn tất cả và bỏ chọn tất cả.
- Clear/reset filter.
- Tương tác với date range.
- Filter có áp dụng cho đúng biểu đồ và KPI hay không.
- Trạng thái khi chọn tổ hợp không có dữ liệu.

Không chỉ xác nhận control đổi nhãn. Hãy kiểm tra số liệu của tất cả thành phần được kỳ vọng nhận filter.

## 6. Kiểm thử grand total và subtotal

Grand total phải được xác định theo định nghĩa measure, không mặc định là phép cộng các con số đang hiển thị.

### 6.1. Measure cộng được

Sales, Cost, Profit và Quantity trong bộ dữ liệu này là các measure cộng được ở grain dòng hàng:

- Tổng Store = 1.600 + 900 + 1.500 + 150 = 4.150.
- Tổng Region = 2.500 + 1.650 = 4.150.
- Tổng Month = 2.400 + 1.750 = 4.150.
- Tổng Category = 2.250 + 1.900 = 4.150.

Nếu các phân nhóm là loại trừ lẫn nhau và bao phủ toàn bộ dữ liệu, subtotal phải cộng về grand total.

### 6.2. Distinct count không phải lúc nào cũng cộng được

Distinct Customer theo Store:

| Store | Customers |
|---|---:|
| A | 1 |
| B | 2 |
| C | 1 |
| D | 1 |
| Tổng distinct toàn bộ | 4 |

Cộng các subtotal Store cho kết quả 5, nhưng grand total distinct customer là 4. Customer C01 mua tại cả Store A và B nên bị đếm ở hai nhóm.

Theo Category:

- Electronics có C01, C03, C04: 3 khách.
- Home có C01, C02, C03: 3 khách.
- Tổng distinct toàn bộ: 4, không phải 6.

Đây là hành vi đúng của COUNT DISTINCT. Không sửa grand total để ép nó bằng tổng subtotal.

### 6.3. Average và ratio phải tính lại ở cấp tổng

AOV theo Store:

| Store | Sales | Orders | AOV |
|---|---:|---:|---:|
| A | 1.600 | 2 | 800 |
| B | 900 | 2 | 450 |
| C | 1.500 | 2 | 750 |
| D | 150 | 1 | 150 |
| **Grand total** | **4.150** | **7** | **592,86** |

Trung bình đơn giản của bốn AOV cửa hàng là 537,50, không bằng AOV toàn bộ là 592,86. Grand total phải tính lại bằng 4.150 / 7.

Profit Margin toàn bộ = 1.460 / 4.150 = 35,18%. Không lấy trung bình đơn giản các margin cửa hàng để thay cho margin toàn bộ.

Ví dụ AOV theo Store: A = 1.600 / 2 = 800; B = 900 / 2 = 450; C = 1.500 / 2 = 750; D = 150 / 1 = 150. Trung bình đơn giản của bốn AOV là 537,50, trong khi AOV grand total là 4.150 / 7 = 592,86. Chỉ số tổng phải được tính lại từ tổng Sales và tổng số đơn, không lấy trung bình không trọng số của các subtotal.

### 6.4. Phân biệt total hiển thị và tổng các dòng đang nhìn thấy

Một số công cụ có thể tính lại grand total từ dữ liệu gốc hoặc từ biểu thức measure thay vì cộng các giá trị đã làm tròn trên màn hình. Sai lệch nhỏ do làm tròn không nhất thiết là lỗi.

Khi kiểm thử:

- So sánh số chưa làm tròn nếu có thể.
- Dùng cùng đơn vị và precision.
- Xác nhận total đang dùng cùng filter context.
- Kiểm tra distinct count, average và ratio theo định nghĩa.
- Ghi rõ khi grand total được tính lại thay vì cộng subtotal.

## 7. Kiểm thử phân cấp và drill-down

Hierarchy cho phép người dùng chuyển từ cấp tổng quát sang cấp chi tiết. Mỗi bước mở rộng phải bảo toàn tổng của cấp cha nếu các nhóm con bao phủ đầy đủ và không chồng lấn.

### 7.1. Phân cấp địa lý

Hierarchy: Region → Store.

| Region | Store | Sales |
|---|---|---:|
| North | A | 1.600 |
| North | B | 900 |
| **North subtotal** | | **2.500** |
| South | C | 1.500 |
| South | D | 150 |
| **South subtotal** | | **1.650** |
| **Grand total** | | **4.150** |

Kiểm thử:

1. Mở báo cáo ở cấp Region.
2. Drill-down North.
3. Xác nhận Store A = 1.600 và Store B = 900.
4. Xác nhận tổng cấp Store vẫn bằng 2.500.
5. Drill-up về Region.
6. Xác nhận North vẫn bằng 2.500.
7. Lặp lại với South.

### 7.2. Phân cấp sản phẩm

Hierarchy: Category → Product.

- Electronics = Laptop 2.000 + Mouse 250 = 2.250.
- Home = Chair 900 + Desk 1.000 = 1.900.
- Grand total = 4.150.

Kiểm tra cả thao tác mở rộng và thu gọn. Khi mở Electronics, biểu đồ phải hiển thị Laptop và Mouse; khi thu gọn, phải trở lại Electronics = 2.250.

### 7.3. Phân cấp thời gian

Hierarchy: Year → Quarter → Month → Date.

Trong dữ liệu mẫu:

- 2025 = 4.150.
- Q1 2025 = 4.150.
- January = 2.400.
- February = 1.750.

Kiểm tra tháng được sắp theo thời gian, không theo alphabet. Nếu dữ liệu có nhiều năm, kiểm tra tháng 1 của các năm khác nhau không bị gộp thành cùng một nhóm nếu mục tiêu là so sánh theo năm.

### 7.4. Những lỗi hierarchy cần phát hiện

- Drill-down làm mất filter Region hoặc Category đang chọn.
- Cấp con không cộng về cấp cha do thiếu thành viên hoặc dữ liệu null.
- Một bản ghi xuất hiện ở nhiều nhóm con ngoài dự kiến.
- Tháng hoặc quý sắp xếp sai thứ tự.
- Drill-up không khôi phục trạng thái trước đó.
- Nhãn hiển thị không nói rõ cấp hiện tại.
- Grand total thay đổi ngoài dự kiến khi chỉ mở rộng hierarchy.

## 8. Kiểm thử các phép tính tương tác

Một phép tính tương tác phải có định nghĩa rõ về mẫu số, phạm vi filter và thứ tự tính. Không chỉ kiểm tra công thức ở trạng thái không filter.

### 8.1. Profit Margin

Công thức:

~~~text
Profit Margin = SUM(Profit) / SUM(Sales)
~~~

Expected:

- Toàn bộ = 1.460 / 4.150 = 35,18%.
- North = 900 / 2.500 = 36,00%.
- South = 560 / 1.650 = 33,94%.

Không dùng AVG(Profit Margin) theo dòng nếu KPI cần margin tổng có trọng số.

### 8.2. Average Order Value

Công thức:

~~~text
AOV = SUM(Sales) / COUNT_DISTINCT(Order ID)
~~~

Expected:

- Toàn bộ = 4.150 / 7 = 592,86.
- North = 2.500 / 4 = 625,00.
- South = 1.650 / 3 = 550,00.

Khi filter Region hoặc Date, cả tử số và distinct order count phải dùng cùng phạm vi lọc.

### 8.3. Percent of total theo phạm vi đang chọn

Định nghĩa của bài kiểm thử: tỷ trọng của từng nhóm Store trong tổng Sales của các Store còn lại sau filter hiện tại.

Không filter:

- North = 60,24% tổng.
- South = 39,76% tổng.

Chọn Region = North:

- Store A = 1.600 / 2.500 = 64%.
- Store B = 900 / 2.500 = 36%.

Nếu dashboard được thiết kế để mẫu số luôn là toàn bộ dữ liệu bất kể Region filter, kết quả sẽ khác. Hãy ghi rõ mẫu số là “toàn bộ dữ liệu”, “tập đã chọn” hay “các mark đang hiển thị”, rồi kiểm thử đúng hợp đồng đó.

### 8.4. Running total theo tháng

Không filter:

| Month | Sales | Running Total |
|---|---:|---:|
| January | 2.400 | 2.400 |
| February | 1.750 | 4.150 |

Chọn Region = North:

| Month | Sales | Running Total |
|---|---:|---:|
| January | 1.400 | 1.400 |
| February | 1.100 | 2.500 |

Kiểm tra sort order theo ngày và xác nhận running total reset đúng khi thay đổi năm hoặc nhóm nếu đó là yêu cầu nghiệp vụ.

### 8.5. Tính lại khi đổi filter

Với mỗi phép tính, chạy ít nhất bốn trạng thái:

1. Không filter.
2. Filter một Region.
3. Filter kết hợp Region và Category.
4. Không có dữ liệu.

Ví dụ Region = North và Category = Home:

- Sales = 1.400.
- Profit = 560.
- Profit Margin = 560 / 1.400 = 40%.
- Orders = 3.
- AOV = 1.400 / 3 = 466,67.

Nếu Sales thay đổi nhưng mẫu số không thay đổi theo cùng filter context, phép tính có thể đang dùng phạm vi khác với định nghĩa.

## 9. Kiểm thử tương tác giữa các biểu đồ

Dashboard thường cho phép người dùng nhấp vào một biểu đồ để lọc, làm nổi bật hoặc tác động đến các biểu đồ khác. Hành vi phải được cấu hình và kiểm thử rõ ràng.

### 9.1. Ma trận tương tác

| Thao tác | Thành phần nhận tương tác | Expected |
|---|---|---|
| Nhấp Region North trên biểu đồ Region | KPI, Store, Product, Month | Các thành phần được cấu hình filter chỉ hiển thị North; Sales = 2.500 |
| Nhấp Category Electronics | Product và KPI | Chỉ Electronics; Sales = 2.250 |
| Nhấp Store A | KPI và biểu đồ thời gian | Chỉ Store A; Sales = 1.600 |
| Xóa lựa chọn biểu đồ | Tất cả thành phần liên quan | Trở lại tổng theo filter control còn hiệu lực |
| Chọn Region North bằng filter control | Các biểu đồ nhận Region filter | Sales = 2.500 |
| Chọn Region South và Store A | KPI | Trạng thái không có dữ liệu |

### 9.2. Filter, highlight và không tương tác

Các công cụ BI có thể cung cấp những hành vi khác nhau:

- **Filter:** loại các dữ liệu không thuộc lựa chọn khỏi thành phần nhận tương tác.
- **Highlight:** làm nổi bật phần liên quan nhưng vẫn giữ các dữ liệu khác để so sánh.
- **No interaction:** thành phần đích không thay đổi khi nhấp nguồn.

Không mặc định nhấp biểu đồ luôn là filter. Kiểm tra cấu hình tương tác của từng cặp nguồn–đích và ghi rõ hành vi mong đợi.

### 9.3. Kiểm tra trạng thái sau nhiều thao tác

Thực hiện chuỗi:

1. Chọn Region North.
2. Nhấp Category Home.
3. Chọn Month February.
4. Xóa Category.
5. Xóa Region.
6. Reset toàn bộ báo cáo.

Sau mỗi bước, ghi lại filter đang còn hiệu lực và expected result. Điều này giúp phát hiện filter cũ bị giữ lại hoặc trạng thái không được reset.

## 10. Áp dụng nguyên tắc kiểm thử trên các công cụ BI

Giao diện khác nhau nhưng hợp đồng kiểm thử vẫn giống nhau: cùng dữ liệu, cùng filter scope, cùng grain và cùng định nghĩa KPI phải cho kết quả nhất quán.

### 10.1. Excel và PivotTable

Kiểm tra:

- Report Filter, Slicer và Timeline có tác động đến đúng PivotTable hay không.
- Slicer có được kết nối tới tất cả PivotTable cần đồng bộ hay không.
- Subtotal và Grand Total có đúng loại phép tổng hợp không.
- Show Values As đang dùng % of Grand Total, % of Parent Total hay Running Total.
- Refresh dữ liệu có cập nhật cả PivotTable và biểu đồ hay không.

Với distinct count, cần dùng Data Model/Distinct Count khi nguồn và phiên bản Excel hỗ trợ; không thay bằng Count thông thường.

### 10.2. Power BI

Kiểm tra:

- Slicer và filter pane.
- Edit interactions giữa các visual: Filter, Highlight hoặc None.
- Drill-down và drill-through.
- DAX measure có dùng ALL, ALLSELECTED hoặc REMOVEFILTERS đúng phạm vi.
- Grand total của measure được tính lại theo filter context.
- Date table và quan hệ active/inactive.

Ví dụ tỷ trọng Store trong tập Store đang được chọn, vẫn giữ các slicer khác:

~~~dax
Sales Share Selected Stores =
DIVIDE(
    [Sales],
    CALCULATE(
        [Sales],
        ALLSELECTED(DimStore[Store])
    )
)
~~~

Công thức trên loại filter trên Store trong phạm vi ALLSELECTED nhưng giữ ngữ cảnh lựa chọn bên ngoài như Region hoặc Date nếu mô hình và visual được cấu hình phù hợp. Phải kiểm thử với slicer thực tế; không giả định ALLSELECTED luôn cho mẫu số giống mọi báo cáo.

### 10.3. Tableau

Kiểm tra:

- Filter shelf và Apply to Worksheets.
- Dashboard filter actions và highlight actions.
- Hierarchy drill-down/up.
- Grand Total và Subtotal.
- Table Calculation như Percent of Total và Running Total.
- Compute Using, addressing và partitioning.

Với percent of total, xác nhận phép tính chạy qua dimension nào và partition ở đâu. Nếu filter loại mark trước table calculation, mẫu số có thể thay đổi; nếu chỉ ẩn mark sau phép tính, kết quả có thể giữ mẫu số cũ.

### 10.4. Looker Studio và Looker

Trong Looker Studio, kiểm tra:

- Filter control và date range control.
- Cross-filtering của biểu đồ nếu được bật.
- Dimension, Metric và default aggregation.
- Chart-level calculated fields và running calculations nếu loại biểu đồ hỗ trợ.
- Blended data và grain của khóa blend.

Trong Looker, kiểm tra:

- Filter của Explore và dashboard.
- Drill fields và filter context.
- LookML measure, relationship và symmetric aggregates.
- SQL sinh ra khi thêm dimension hoặc measure.
- Grand total và distinct count ở đúng grain.

Không chuyển nguyên công thức của công cụ này sang công cụ khác mà không kiểm tra semantics. Cùng tên “percent of total” có thể dùng phạm vi mẫu số khác nhau.

## 11. Kiểm thử chất lượng dữ liệu và trường hợp biên

Trước khi kết luận lỗi dashboard, xác minh dữ liệu đầu vào.

### 11.1. Kiểm tra khóa và số dòng

Với bộ dữ liệu mẫu:

- COUNT(*) = 8.
- COUNT_DISTINCT(Line ID) = 8.
- Line ID không null.
- Order ID có 8 lần xuất hiện nhưng chỉ 7 giá trị duy nhất.
- Customer ID có 8 lần xuất hiện nhưng chỉ 4 giá trị duy nhất.

SQL kiểm tra:

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(DISTINCT line_id) AS distinct_lines,
  SUM(CASE WHEN line_id IS NULL THEN 1 ELSE 0 END) AS null_line_ids
FROM fact_sales;
~~~

Expected: row_count = 8, distinct_lines = 8, null_line_ids = 0.

### 11.2. Kiểm tra quy tắc số học

- Profit = Sales − Cost cho từng dòng.
- Sales và Cost không âm theo giả định dữ liệu này.
- Quantity là số nguyên dương.
- Date nằm trong phạm vi kỳ báo cáo.
- Region, Store, Category và Product có giá trị hợp lệ.

Nếu dữ liệu thật có trả hàng, điều chỉnh hoặc doanh thu âm, phải cập nhật quy tắc kiểm tra; không áp dụng máy móc điều kiện không âm.

### 11.3. Trường hợp biên cần có test riêng

- Filter trả về 0 dòng.
- Dimension có giá trị null hoặc “Unknown”.
- Hai bản ghi trùng khóa.
- Một nhóm không có dữ liệu trong một tháng.
- Một ngày có nhiều giao dịch.
- Giá trị âm do hoàn trả hoặc điều chỉnh.
- Ngày cuối kỳ và timezone.
- Giá trị rất lớn gây tràn hoặc làm tròn.
- Người dùng không có quyền xem một số Region.
- Dữ liệu mới được nạp sau khi dashboard đã mở.

Không thay null bằng 0 nếu chưa xác định ý nghĩa nghiệp vụ. Zero, null và không có dòng là ba trạng thái khác nhau.

## 12. Quy trình thực thi và lưu bằng chứng kiểm thử

Một ca kiểm thử có thể được lặp lại bởi người khác nếu có đủ dữ liệu đầu vào và trạng thái báo cáo.

### 12.1. Trình tự thực hiện

1. Ghi phiên bản dashboard, workbook hoặc báo cáo.
2. Ghi nguồn dữ liệu, thời điểm refresh và kỳ dữ liệu.
3. Xác nhận baseline khi không có filter.
4. Chạy từng test filter và ghi trạng thái lựa chọn.
5. Kiểm tra grand total và subtotal.
6. Drill-down từng hierarchy và đối soát tổng cấp cha.
7. Chạy phép tính tương tác ở trạng thái mặc định và sau filter.
8. Kiểm tra tương tác giữa các biểu đồ.
9. Đối soát số liệu với SQL, bảng nguồn hoặc bảng tính độc lập.
10. Lưu ảnh chụp, query, expected result, actual result và kết luận.

### 12.2. Mẫu ghi nhận một test case

| Trường | Ví dụ |
|---|---|
| Test ID | F09 |
| Mục tiêu | Kiểm tra filter kết hợp Region và Category |
| Trạng thái trước test | Không filter |
| Thao tác | Region = North; Category = Home |
| Expected Sales | 1.400 |
| Actual Sales | Ghi số thực tế |
| Expected Orders | 3 |
| Actual Orders | Ghi số thực tế |
| Bằng chứng | Ảnh dashboard và query nguồn |
| Kết quả | PASS/FAIL |
| Ghi chú | Filter scope và thời điểm refresh |

### 12.3. Tiêu chí PASS

Một test chỉ PASS khi:

- Thao tác đúng như mô tả.
- Filter được áp dụng đúng thành phần.
- Số liệu khớp expected result trong sai số cho phép.
- Tổng và hierarchy bảo toàn theo quy tắc.
- Phép tính tương tác dùng đúng phạm vi.
- Không có trạng thái cũ hoặc dữ liệu ngoài phạm vi.
- Bằng chứng đủ để người khác lặp lại.

Nếu sai lệch do làm tròn, phải quy định tolerance trước khi chạy test. Không tự nới tolerance sau khi thấy kết quả không khớp.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| KPI không đổi khi chọn Region | Visual không nhận filter hoặc interaction đặt None | Kiểm tra filter scope và edit interactions |
| Chọn nhiều giá trị nhưng chỉ lọc một giá trị | Control đang single-select | Kiểm tra cấu hình multi-select |
| Reset không về trạng thái ban đầu | Còn filter từ chart action hoặc bookmark | Xóa từng trạng thái và kiểm tra reset logic |
| Grand total khác tổng subtotal | Measure non-additive hoặc total được tính lại | Xác minh distinct count, average và ratio |
| Grand total bị nhân lớn | Join fanout hoặc blend sai grain | Kiểm tra khóa, relationship và số dòng sau join |
| Drill-down làm mất filter | Hierarchy/action không giữ ngữ cảnh | Kiểm tra filter context qua từng cấp |
| Tổng cấp cha khác tổng cấp con | Thiếu thành viên, null hoặc nhóm chồng lấn | Đối soát khóa và tập thành viên |
| Percent of total vượt 100% | Mẫu số khác phạm vi hoặc mark bị lặp | Kiểm tra denominator, addressing và partition |
| Running total đi sai thứ tự | Date sort theo text hoặc thiếu kỳ | Sắp theo date key và xử lý kỳ trống |
| AOV thay đổi sai khi filter | Tử số và mẫu số không cùng filter context | Kiểm tra Sales và distinct Order ID |
| Profit Margin là trung bình margin dòng | Dùng AVG thay vì tổng Profit / tổng Sales | Dùng tỷ lệ có trọng số |
| Chart hiển thị 0 khi không có dữ liệu | Null bị thay bằng 0 hoặc default value | Kiểm tra chính sách empty state |
| Date range lệch một ngày | Timezone hoặc ranh giới inclusive/exclusive | Kiểm tra timestamp và timezone |
| Dữ liệu mới chưa xuất hiện | Cache hoặc nguồn chưa refresh | Kiểm tra refresh timestamp và cache |
| Số liệu trên hai công cụ khác nhau | Khác định nghĩa, filter, grain hoặc precision | So sánh hợp đồng KPI và query ở cùng phạm vi |

### 13.1. Cách khoanh vùng

1. Xác nhận baseline ở nguồn.
2. Chạy dashboard không filter.
3. Thêm một filter duy nhất.
4. Thêm từng filter tiếp theo.
5. Tách riêng measure tử số và mẫu số.
6. Kiểm tra hierarchy ở cấp cha và cấp con.
7. Xem SQL hoặc công thức measure.
8. Đối chiếu row count, distinct key và tổng.
9. Chỉ sửa một cấu hình mỗi lần và chạy lại các test liên quan.

## 14. Bài tập thực hành độc lập

Một nhóm BI chuẩn bị phát hành dashboard doanh thu theo Region, Store, Category, Product và Month. Người học được giao kiểm tra filter, grand total, hierarchy và các phép tính tương tác.

### 14.1. Dữ liệu đầu vào

Dùng tám dòng hàng ở mục 3. Các định nghĩa:

- Sales và Cost là số tiền tính bằng triệu VND.
- Profit = Sales − Cost.
- Orders = COUNT_DISTINCT(Order ID).
- Customers = COUNT_DISTINCT(Customer ID).
- Profit Margin = SUM(Profit) / SUM(Sales).
- AOV = SUM(Sales) / COUNT_DISTINCT(Order ID).
- Percent of total dùng mẫu số là tập dữ liệu còn lại sau filter hiện tại.
- Running total cộng Sales theo tháng tăng dần trong tập dữ liệu đang chọn.

### 14.2. Yêu cầu thực hành

1. Tạo bảng baseline không filter và đối soát Sales, Cost, Profit, Qty, Orders, Customers.
2. Thực hiện F02, F04, F09 và F10 trong ma trận filter.
3. Kiểm tra reset filter và multi-select.
4. Mở hierarchy Region → Store và đối soát tổng North, South.
5. Mở hierarchy Category → Product và đối soát tổng từng Category.
6. Drill thời gian Year → Quarter → Month.
7. Kiểm tra grand total của Customers và AOV.
8. Tính Profit Margin cho toàn bộ, North và South.
9. Tính Percent of total cho North/South; sau đó chọn North và tính tỷ trọng Store A/B.
10. Tính Running Total theo tháng ở trạng thái toàn bộ và North.
11. Nhấp một biểu đồ để kiểm tra filter interaction với các biểu đồ còn lại.
12. Ghi bằng chứng và kết quả PASS/FAIL cho từng ca.

### 14.3. Kết quả tự đối chiếu

Các giá trị kiểm soát:

- Sales toàn bộ = 4.150; North = 2.500; South = 1.650.
- Filter North + Home = Sales 1.400; Profit 560; Qty 4; Orders 3.
- Store A = 1.600; Store B = 900; Store C = 1.500; Store D = 150.
- Electronics = 2.250; Home = 1.900.
- January = 2.400; February = 1.750.
- Profit Margin toàn bộ = 35,18%; North = 36,00%; South = 33,94%.
- AOV toàn bộ = 592,86; North = 625; South = 550.
- Percent of total North/South = 60,24%/39,76%.
- Trong North, Store A/B = 64%/36%.
- Running total toàn bộ = 2.400 rồi 4.150.
- Running total North = 1.400 rồi 2.500.
- Distinct Customers toàn bộ = 4; cộng distinct theo Store = 5, không được ép hai kết quả bằng nhau.

Bài tập đạt yêu cầu khi người học không chỉ ghi kết quả mà còn giải thích được filter context, grain và cách tổng được tính lại.

## 15. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Baseline không filter | Sales 4.150; Cost 2.690; Profit 1.460 |
| **AC-02** | Đếm dòng và khóa | 8 dòng, 8 Line ID duy nhất |
| **AC-03** | Đếm đơn | 7 Order ID duy nhất |
| **AC-04** | Đếm khách hàng | 4 Customer ID duy nhất |
| **AC-05** | Filter Region North | Sales 2.500; Orders 4 |
| **AC-06** | Filter Region South | Sales 1.650; Orders 3 |
| **AC-07** | Filter Category Electronics | Sales 2.250 |
| **AC-08** | Filter Category Home | Sales 1.900 |
| **AC-09** | Filter Month January | Sales 2.400 |
| **AC-10** | Filter Month February | Sales 1.750 |
| **AC-11** | Filter North + Home | Sales 1.400; Profit 560 |
| **AC-12** | Filter South + Store A | Không có dòng; không giữ số cũ |
| **AC-13** | Multi-select North và South | Sales 4.150 |
| **AC-14** | Clear/reset filter | Trở về baseline |
| **AC-15** | Date range tháng 1 | Sales 2.400 |
| **AC-16** | Region → Store | North 2.500 = A 1.600 + B 900 |
| **AC-17** | Region → Store | South 1.650 = C 1.500 + D 150 |
| **AC-18** | Category → Product | Electronics 2.250 = Laptop 2.000 + Mouse 250 |
| **AC-19** | Category → Product | Home 1.900 = Chair 900 + Desk 1.000 |
| **AC-20** | Year → Quarter → Month | 2025/Q1 4.150 = Jan 2.400 + Feb 1.750 |
| **AC-21** | Grand total distinct customer | 4; không cộng subtotal Store thành 5 |
| **AC-22** | AOV grand total | 592,86; tính 4.150/7 |
| **AC-23** | Profit Margin grand total | 35,18%; tính 1.460/4.150 |
| **AC-24** | Percent of total theo Region | North 60,24%; South 39,76% |
| **AC-25** | Percent of total Store trong North | A 64%; B 36% |
| **AC-26** | Running total theo tháng | 2.400 rồi 4.150 |
| **AC-27** | Running total khi filter North | 1.400 rồi 2.500 |
| **AC-28** | Cross-filter từ biểu đồ Region | Thành phần đích phản ứng đúng cấu hình |
| **AC-29** | Filter trả 0 dòng | Hiển thị empty state đúng quy ước |
| **AC-30** | Đối soát dữ liệu và bằng chứng | Có expected, actual, query và PASS/FAIL |

Mỗi test cần lưu báo cáo/workbook version, nguồn dữ liệu, thời điểm refresh, filter state, hierarchy level, phép tính, expected result, actual result, bằng chứng và người thực hiện.

## 16. Checklist trước khi phát hành và ghi nhớ

### 16.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Baseline** | Tổng và số dòng khớp dữ liệu nguồn |
| **Filter scope** | Mỗi filter tác động đúng biểu đồ và KPI |
| **Multi-select** | Kết quả đúng khi chọn nhiều giá trị |
| **Reset** | Xóa filter khôi phục đúng trạng thái mặc định |
| **Empty state** | Không có dữ liệu không hiển thị số cũ |
| **Date range** | Ranh giới ngày và timezone đúng |
| **Grand total** | Additive và non-additive được xử lý đúng |
| **Subtotal** | Nhóm con khớp cấp cha theo định nghĩa |
| **Hierarchy** | Drill-down/up giữ filter và bảo toàn tổng |
| **Sort order** | Thời gian và thứ hạng sắp xếp đúng |
| **Interactive calculations** | Mẫu số và filter context được xác định |
| **Running total** | Thứ tự thời gian và điểm reset đúng |
| **Cross-filter** | Filter/highlight/none đúng cấu hình |
| **Data integrity** | Khóa, null, duplicate và công thức được kiểm tra |
| **Evidence** | Có query, ảnh, expected/actual và người thực hiện |
| **Regression** | Test liên quan được chạy lại sau khi sửa |

### 16.2. Ghi nhớ

Kiểm thử dashboard phải bao gồm trạng thái mặc định và các thao tác người dùng thực hiện. Bộ lọc cần được kiểm tra đơn lẻ, kết hợp, đa lựa chọn, reset và không có dữ liệu. Grand total và subtotal phải được xác minh theo bản chất measure: Sales có thể cộng, nhưng distinct count, average và ratio cần tính lại theo đúng phạm vi.

Hierarchy phải bảo toàn tổng từ cấp cha xuống cấp con nếu các nhóm đầy đủ và không chồng lấn. Percent of total và running total phụ thuộc filter context, thứ tự, addressing và phạm vi mẫu số. Tương tác giữa biểu đồ có thể là filter, highlight hoặc không tương tác; cần xác nhận theo cấu hình thực tế của từng công cụ.

**Chỉ phát hành báo cáo khi mọi trạng thái filter, tổng cộng, phân cấp và phép tính tương tác đều có expected result, actual result và bằng chứng đối soát.**
