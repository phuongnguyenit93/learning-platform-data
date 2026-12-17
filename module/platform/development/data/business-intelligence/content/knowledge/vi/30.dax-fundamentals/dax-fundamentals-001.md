# Chọn cột tính toán, bảng tính toán hoặc measure theo thời điểm cần tính

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt calculated column, calculated table và measure trong mô hình dữ liệu Power BI.
2. Xác định thời điểm mỗi loại biểu thức được đánh giá và liệu kết quả có được lưu trong mô hình hay không.
3. Hiểu vai trò của row context và filter context khi viết DAX.
4. Chọn đúng loại đối tượng theo yêu cầu: thuộc tính từng dòng, cấu trúc bảng hay chỉ số tổng hợp động.
5. Đối soát kết quả DAX bằng một bộ dữ liệu bán hàng có nhiều dòng trên cùng một đơn hàng.
6. Tránh tăng dung lượng mô hình hoặc tạo KPI không phản hồi đúng bộ lọc trong báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Ba cách tạo kết quả bằng DAX

Trong Power BI, DAX có thể tạo ba loại đối tượng thường gặp:

- **Calculated column (cột tính toán):** tạo một giá trị cho từng dòng của một bảng.
- **Calculated table (bảng tính toán):** tạo một bảng mới từ biểu thức DAX trả về một bảng.
- **Measure (thước đo):** tính một giá trị theo ngữ cảnh lọc tại thời điểm visual hoặc truy vấn yêu cầu.

Chúng đều dùng DAX nhưng có mục đích và thời điểm đánh giá khác nhau. Chọn sai loại có thể làm báo cáo tốn bộ nhớ, khó bảo trì hoặc không thay đổi khi người dùng chọn slicer.

| Đối tượng | Kết quả | Thời điểm đánh giá chính | Lưu trong mô hình? |
|---|---|---|---|
| Calculated column | Một giá trị cho mỗi dòng | Khi xử lý/làm mới mô hình | Có, lưu giá trị theo dòng |
| Calculated table | Một tập dòng và cột | Khi xử lý/làm mới mô hình | Có, lưu bảng kết quả |
| Measure | Một giá trị theo filter context | Khi visual/truy vấn cần kết quả | Không lưu một giá trị cố định cho từng dòng |

Quy tắc định hướng:

- Cần một thuộc tính gắn với từng dòng để lọc, nhóm hoặc tạo quan hệ? Cân nhắc calculated column.
- Cần một bảng cấu trúc trong mô hình, ví dụ lịch hoặc bảng cầu nối được tạo bằng DAX? Cân nhắc calculated table.
- Cần tổng, tỷ lệ, bình quân hoặc KPI thay đổi theo slicer và bộ lọc? Cân nhắc measure.

## 2. Bộ dữ liệu ví dụ: giao dịch bán hàng

Giả sử mô hình có bảng fact tên **Sales**. Mỗi dòng là một dòng hàng trong đơn bán:

| OrderID | OrderDate | Store | Quantity | UnitPrice | Discount |
|---|---|---|---:|---:|---:|
| O001 | 02/11/2026 | North | 2 | 120.000 | 10.000 |
| O001 | 02/11/2026 | North | 1 | 50.000 | 0 |
| O002 | 03/11/2026 | South | 1 | 350.000 | 0 |
| O003 | 04/11/2026 | North | 3 | 80.000 | 20.000 |
| O004 | 05/11/2026 | South | 1 | 600.000 | 50.000 |

Mức hạt của bảng Sales là **một dòng hàng**, không phải một đơn hàng. Đơn O001 có hai dòng.

Quy tắc doanh thu thuần:

~~~text
Net Sales = Quantity × UnitPrice − Discount
~~~

Tính từng dòng:

| OrderID | Phép tính | Net Sales |
|---|---|---:|
| O001 | 2 × 120.000 − 10.000 | 230.000 |
| O001 | 1 × 50.000 − 0 | 50.000 |
| O002 | 1 × 350.000 − 0 | 350.000 |
| O003 | 3 × 80.000 − 20.000 | 220.000 |
| O004 | 1 × 600.000 − 50.000 | 550.000 |
| **Tổng** | | **1.400.000 VND** |

Theo cửa hàng:

- North: 230.000 + 50.000 + 220.000 = **500.000 VND**.
- South: 350.000 + 550.000 = **900.000 VND**.
- Có **5 dòng hàng** và **4 đơn hàng duy nhất**.

Tập dữ liệu nhỏ này sẽ được dùng để so sánh ba loại đối tượng DAX.

## 3. Calculated column: tính thuộc tính cho từng dòng

### 3.1. Cột tính toán làm gì?

Calculated column tạo một giá trị cho từng dòng của bảng. Ví dụ, với mỗi dòng Sales, ta tính Net Sales:

~~~dax
Net Sales =
    Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
~~~

Trong Power BI Desktop, chọn bảng Sales, tạo **New column** và nhập biểu thức với tên cột mới ở bên trái dấu bằng. Tên bảng được xác định bởi nơi tạo cột; vì vậy công thức hiển thị trong thanh công thức là `Net Sales = ...`.

Kết quả được lưu theo dòng:

| OrderID | Quantity | UnitPrice | Discount | Net Sales |
|---|---:|---:|---:|---:|
| O001 | 2 | 120.000 | 10.000 | 230.000 |
| O001 | 1 | 50.000 | 0 | 50.000 |
| O002 | 1 | 350.000 | 0 | 350.000 |
| O003 | 3 | 80.000 | 20.000 | 220.000 |
| O004 | 1 | 600.000 | 50.000 | 550.000 |

### 3.2. Khi nào nên dùng calculated column?

Dùng cột tính toán khi kết quả cần tồn tại như một thuộc tính của từng dòng, ví dụ:

- Phân loại dòng giao dịch: Sale, Return, Missing Data.
- Tạo nhãn phân nhóm từ giá trị từng dòng.
- Tính số tiền trên từng dòng để nhiều measure dùng lại.
- Tạo khóa hoặc thuộc tính dẫn xuất có quy tắc ổn định.
- Dùng giá trị làm slicer, hàng/cột của matrix hoặc điều kiện quan hệ.

Ví dụ phân loại:

~~~dax
Transaction Type =
    IF(
        Sales[Net Sales] < 0,
        "Return",
        "Sale"
    )
~~~

Đây là nhãn của từng dòng. Người dùng có thể đưa Transaction Type vào slicer hoặc trục của biểu đồ.

### 3.3. Row context

Khi tính calculated column, DAX đánh giá biểu thức trong **row context** (ngữ cảnh dòng). Mỗi dòng hiện tại có thể đọc giá trị của các cột trên chính dòng đó:

~~~dax
Line Amount =
    Sales[Quantity] * Sales[UnitPrice]
~~~

Ở dòng O001 đầu tiên, biểu thức dùng Quantity = 2 và UnitPrice = 120.000. Khi tính dòng tiếp theo, nó dùng giá trị của dòng tiếp theo.

Row context không tự động có nghĩa là bảng đã được lọc còn một dòng. Nó là ngữ cảnh cho biết DAX đang đánh giá dòng nào. Sự phân biệt này đặc biệt quan trọng khi chuyển sang measure.

### 3.4. Thời điểm và chi phí

Cột tính toán được tính lại khi mô hình xử lý hoặc refresh theo phụ thuộc dữ liệu. Kết quả được lưu trong mô hình, vì vậy:

- Cột có thể dùng trong slicer, group, sort hoặc relationship.
- Cột làm tăng dung lượng mô hình, đặc biệt khi có nhiều giá trị phân biệt.
- Công thức phức tạp trên bảng fact lớn có thể làm refresh chậm hơn.
- Cột không tự tính lại theo từng lựa chọn slicer như measure.

Ví dụ, Sales[Net Sales] không thay đổi giá trị của dòng O001 chỉ vì người dùng chọn cửa hàng North hoặc South. Slicer quyết định dòng nào được tính trong measure, chứ không tính lại nội dung từng dòng.

### 3.5. Khi không nên tạo calculated column

Không cần lưu một cột chỉ để hiển thị tổng doanh thu theo cửa hàng hoặc tổng doanh thu theo tháng. Đây là kết quả tổng hợp phụ thuộc filter context, phù hợp với measure.

Nếu cột chỉ phục vụ một phép tổng hợp đơn giản, hãy cân nhắc tính trực tiếp bằng measure để tránh tăng dung lượng.

## 4. Measure: tính chỉ số theo filter context

### 4.1. Measure làm gì?

Measure trả về một giá trị tại thời điểm được visual hoặc truy vấn yêu cầu. Ví dụ:

~~~dax
Total Net Sales =
    SUM(Sales[Net Sales])
~~~

Measure này cộng cột Net Sales của các dòng đang nằm trong **filter context**.

Nếu không có bộ lọc, kết quả là 1.400.000 VND. Nếu người dùng chọn Store = North, kết quả là 500.000 VND. Nếu chọn Store = South, kết quả là 900.000 VND.

### 4.2. Filter context

**Filter context (ngữ cảnh lọc)** là tập điều kiện xác định dòng nào được tính trong measure. Nó có thể đến từ:

- Slicer hoặc filter pane.
- Trường đặt trên hàng/cột của table, matrix hoặc chart.
- Bộ lọc trang và bộ lọc báo cáo.
- Quan hệ giữa các bảng dimension và fact.
- Biểu thức DAX như CALCULATE.

Ví dụ khi visual có Store trên hàng:

| Store | Filter context của hàng | Measure Net Sales |
|---|---|---:|
| North | Chỉ các dòng Sales thuộc North | 500.000 |
| South | Chỉ các dòng Sales thuộc South | 900.000 |
| **Total** | Tất cả dòng trong phạm vi báo cáo | **1.400.000** |

Measure được tính lại trong từng ngữ cảnh. Đây là lý do một measure có thể cho nhiều kết quả trong cùng một visual.

### 4.3. Measure không có một giá trị cố định cho mỗi dòng

Tạo measure:

~~~dax
Order Count =
    DISTINCTCOUNT(Sales[OrderID])
~~~

Kết quả:

| Store | Order Count |
|---|---:|
| North | 2 |
| South | 2 |
| **Total** | **4** |

Measure đếm đơn duy nhất trong từng filter context. Tổng toàn bộ là 4, không phải 2 + 2 nếu một đơn có thể xuất hiện ở nhiều cửa hàng. Trong bộ dữ liệu mẫu, mỗi đơn chỉ thuộc một cửa hàng nên tổng là 4.

Tạo thêm:

~~~dax
Average Order Value =
    DIVIDE(
        [Total Net Sales],
        [Order Count]
    )
~~~

Kết quả:

| Store | Net Sales | Order Count | Average Order Value |
|---|---:|---:|---:|
| North | 500.000 | 2 | 250.000 |
| South | 900.000 | 2 | 450.000 |
| **Total** | **1.400.000** | **4** | **350.000** |

`DIVIDE` giúp xử lý mẫu số bằng 0 an toàn hơn phép chia trực tiếp. Có thể thêm đối số thứ ba để chỉ định giá trị thay thế nếu cần; nếu bỏ qua, kết quả khi mẫu số bằng 0 hoặc BLANK là BLANK.

### 4.4. Measure có thể tính trực tiếp mà không cần calculated column

Không nhất thiết phải tạo Sales[Net Sales] nếu chỉ cần tổng doanh thu:

~~~dax
Net Sales (Measure Only) =
    SUMX(
        Sales,
        Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
    )
~~~

`SUMX` là hàm iterator: nó duyệt từng dòng của bảng Sales, đánh giá biểu thức trong row context cho dòng đó rồi cộng các kết quả. Filter context bên ngoài vẫn xác định những dòng nào được SUMX duyệt.

Hai cách có thể cho cùng kết quả:

- Calculated column Sales[Net Sales] rồi dùng `SUM(Sales[Net Sales])`.
- Không tạo cột Net Sales, dùng measure với SUMX tính biểu thức trên các dòng.

Chọn cách phù hợp:

- Nếu Net Sales là thuộc tính cần dùng lại trong nhiều phép tính, lọc hoặc phân loại theo dòng, calculated column có thể hợp lý.
- Nếu chỉ cần KPI tổng hợp và không cần lưu giá trị từng dòng, measure với SUMX thường tránh lưu thêm cột.
- Với mô hình lớn, đo dung lượng, refresh và thời gian truy vấn thay vì mặc định một cách luôn nhanh hơn.

## 5. Calculated table: tạo một bảng trong mô hình

### 5.1. Bảng tính toán làm gì?

Calculated table là một biểu thức DAX trả về một bảng. Bảng được tạo khi mô hình xử lý/refresh và lưu trong mô hình.

Một ví dụ phổ biến là tạo bảng lịch:

~~~dax
Calendar =
    CALENDAR(
        MIN(Sales[OrderDate]),
        MAX(Sales[OrderDate])
    )
~~~

Calendar có một dòng cho mỗi ngày từ ngày nhỏ nhất tới ngày lớn nhất trong Sales.

Có thể bổ sung thuộc tính lịch:

~~~dax
Calendar =
    ADDCOLUMNS(
        CALENDAR(
            MIN(Sales[OrderDate]),
            MAX(Sales[OrderDate])
        ),
        "Year", YEAR([Date]),
        "Month Number", MONTH([Date]),
        "Month", FORMAT([Date], "MMM"),
        "Year Month", FORMAT([Date], "yyyy-MM")
    )
~~~

Biểu thức trên trả về một bảng mới gồm Date và các cột thuộc tính lịch. Trong mô hình thật, cần kiểm tra phạm vi ngày, năm tài chính, ngày nghỉ và quy tắc lịch doanh nghiệp.

Hai đoạn DAX tạo Calendar ở trên là **hai cách viết thay thế** cho cùng một calculated table; chọn một biểu thức để tạo bảng, không tạo hai bảng trùng tên.

### 5.2. Khi nào nên dùng calculated table?

Cân nhắc calculated table khi cần:

- Tạo bảng lịch từ khoảng ngày của dữ liệu.
- Tạo bảng distinct từ một bảng khác để làm dimension nhỏ hoặc bảng hỗ trợ.
- Tạo bảng cầu nối hoặc tập giá trị phục vụ cấu trúc mô hình.
- Tạo bảng snapshot hoặc bảng nhóm được tính tại thời điểm refresh.

Ví dụ tạo danh sách cửa hàng xuất hiện trong fact:

~~~dax
Store List =
    DISTINCT(Sales[Store])
~~~

Trong mô hình sản xuất, dimension Store thường nên được quản trị ở nguồn hoặc data warehouse để có StoreID ổn định, tên chuẩn, trạng thái hoạt động và thuộc tính lịch sử. Bảng DISTINCT trên fact chỉ là ví dụ kỹ thuật.

### 5.3. Calculated table không thay đổi theo slicer

Calculated table được tạo khi mô hình refresh, không được tái tạo mỗi lần người dùng nhấn slicer.

Ví dụ Store List được tạo từ Sales lúc refresh. Khi người dùng lọc tháng 11, các dòng trong Store List không bị tạo lại chỉ còn cửa hàng có giao dịch trong tháng đó. Thay vào đó, relationship và filter context ảnh hưởng tới measure khi visual sử dụng bảng.

Đây là điểm khác biệt lớn với measure:

- Calculated table tạo cấu trúc lưu trữ của mô hình.
- Measure tính kết quả động khi được truy vấn.

### 5.4. Thiết lập quan hệ cho bảng Calendar

Sau khi tạo Calendar:

1. Đảm bảo Calendar[Date] có một giá trị duy nhất cho mỗi ngày.
2. Đảm bảo Sales[OrderDate] là kiểu Date và không chứa phần thời gian nếu quan hệ dùng trực tiếp với Calendar[Date].
3. Tạo quan hệ một-nhiều từ Calendar[Date] tới Sales[OrderDate].
4. Đánh dấu Calendar là Date table và chọn cột Date nếu mô hình/phiên bản hỗ trợ yêu cầu này.
5. Dùng trường ngày từ Calendar trong slicer và visual để lọc các measure.

Nếu Sales[OrderDate] là DateTime, tạo cột ngày thuần ở nguồn hoặc trong Power Query trước khi tạo relationship. Không nối một cột Date với DateTime có giờ rồi giả định mọi giá trị sẽ khớp.

## 6. Row context và filter context: phân biệt để chọn đúng

| Khái niệm | Ý nghĩa | Thường gặp ở |
|---|---|---|
| **Row context** | DAX đang đánh giá một dòng cụ thể | Calculated column, iterator như SUMX |
| **Filter context** | Tập điều kiện xác định những dòng được xét | Measure, visual, slicer, CALCULATE |

### 6.1. Calculated column có row context

~~~dax
Line Amount =
    Sales[Quantity] * Sales[UnitPrice]
~~~

Mỗi dòng được tính độc lập theo giá trị cột trên dòng đó.

### 6.2. Measure nhận filter context

~~~dax
Total Net Sales =
    SUM(Sales[Net Sales])
~~~

Measure không tự động có một dòng hiện tại. Nó tổng hợp các dòng còn lại sau khi filter context được áp dụng.

### 6.3. Iterator tạo row context bên trong measure

~~~dax
Net Sales (Measure Only) =
    SUMX(
        Sales,
        Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
    )
~~~

Trong SUMX, DAX tạo row context cho từng dòng được duyệt. Kết quả vẫn bị ảnh hưởng bởi filter context bên ngoài.

### 6.4. CALCULATE thay đổi filter context

Ví dụ measure doanh thu chỉ cho North:

~~~dax
North Sales =
    CALCULATE(
        [Total Net Sales],
        Sales[Store] = "North"
    )
~~~

CALCULATE đánh giá measure trong filter context đã được điều chỉnh theo điều kiện Store = North. Khi measure được đặt trong visual, các bộ lọc khác vẫn có thể tác động theo quy tắc kết hợp filter context.

Không cần chuyển mọi phép tính thành calculated column chỉ vì muốn “tính trước”. Trước hết xác định kết quả cần là thuộc tính từng dòng hay chỉ số động trong ngữ cảnh báo cáo.

## 7. Bảng so sánh quyết định

| Câu hỏi nghiệp vụ | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Mỗi dòng đơn hàng cần giá trị doanh thu thuần để lọc theo khoảng tiền? | Calculated column hoặc cột ở nguồn/Power Query | Giá trị gắn với từng dòng |
| Cần tổng doanh thu thay đổi theo cửa hàng, tháng, kênh? | Measure | Kết quả phụ thuộc filter context |
| Cần đếm số đơn duy nhất theo bộ lọc? | Measure | Phép tổng hợp thay đổi theo ngữ cảnh |
| Cần tỷ lệ chuyển đổi hoặc AOV trong từng visual? | Measure | Tính từ các measure/aggregation theo filter context |
| Cần bảng lịch dùng chung cho slicer ngày? | Dimension Calendar từ nguồn hoặc calculated table | Cần cấu trúc ngày và relationship |
| Cần một danh sách distinct cố định tại thời điểm refresh? | Calculated table hoặc dimension ở nguồn | Tạo tập dòng lưu trong mô hình |
| Cần một nhãn phân nhóm cho từng giao dịch? | Calculated column hoặc chuẩn hóa ở nguồn | Thuộc tính của dòng |
| Cần tổng tiền theo cửa hàng nhưng không cần lưu tổng từng cửa hàng trong fact? | Measure | Tránh lưu giá trị tổng lặp lại trên từng dòng |

Trước khi tạo calculated column hoặc calculated table, hãy kiểm tra liệu phép biến đổi có thể làm ở nguồn hoặc Power Query. Các trường đã có sẵn từ hệ thống giao dịch không nên tính lại trong DAX nếu việc tính ở nguồn giúp schema rõ và dùng chung được cho nhiều hệ thống.

## 8. Thời điểm tính, lưu trữ và tác động hiệu năng

### 8.1. Calculated column

- Tính khi mô hình xử lý/refresh.
- Giá trị lưu cho từng dòng.
- Có thể làm tăng dung lượng, nhất là cột có cardinality cao.
- Không thay đổi theo slicer.
- Có thể hữu ích cho phân loại, relationship hoặc logic theo dòng.

### 8.2. Calculated table

- Tính khi mô hình xử lý/refresh.
- Toàn bộ bảng kết quả được lưu trong mô hình.
- Có thể làm tăng dung lượng và thời gian refresh.
- Không tự thay đổi theo slicer.
- Phù hợp cho cấu trúc mô hình được xác định tại thời điểm refresh.

### 8.3. Measure

- Tính khi visual hoặc truy vấn yêu cầu.
- Không lưu một kết quả cố định cho từng dòng trong mô hình.
- Có thể trả các giá trị khác nhau theo filter context.
- Thường là lựa chọn phù hợp cho KPI và tổng hợp tương tác.
- Measure phức tạp trên mô hình lớn vẫn có thể làm truy vấn visual chậm; cần tối ưu DAX và mô hình.

### 8.4. Import và DirectQuery

Trong mô hình Import, calculated column/table thường được tính trong quá trình refresh dữ liệu mô hình và lưu vào mô hình.

Trong DirectQuery, khả năng và giới hạn của calculated column/table phụ thuộc connector, nguồn và các biểu thức được hỗ trợ. Một số biểu thức bị giới hạn hoặc cần được chuyển thành cột/view ở nguồn. Measure thường được dịch thành truy vấn phù hợp với nguồn khi có thể.

Vì vậy, không giả định mọi công thức DAX chạy giống nhau trong mọi storage mode. Kiểm tra tài liệu connector, khả năng folding/translation và thử trên nguồn thực tế trước khi thiết kế.

## 9. Những lỗi chọn sai đối tượng thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tạo calculated column cho tổng doanh thu toàn bảng | Giá trị tổng bị lặp trên mỗi dòng và tăng dung lượng | Tạo measure SUM/SUMX |
| Tạo measure để làm một nhãn cố định theo từng giao dịch | Khó dùng làm cột phân loại hoặc relationship | Dùng calculated column hoặc chuẩn hóa ở nguồn |
| Tạo calculated table mong nó đổi theo slicer | Bảng không được tái tạo theo tương tác visual | Dùng measure cho giá trị động; dùng table cho cấu trúc |
| Cộng số đơn đã tổng hợp từ nhiều nhóm mà không kiểm tra mức hạt | Đếm trùng đơn | Dùng DISTINCTCOUNT ở đúng filter context hoặc thiết kế fact ở mức đơn |
| Dùng calculated column cho mọi phép tính trung gian | Mô hình nặng và refresh chậm | Chỉ lưu thuộc tính cần thiết; dùng measure cho tổng hợp |
| Dùng measure khi cần một cột làm khóa quan hệ | Không thể dùng measure như khóa cột | Tạo khóa ở nguồn/Power Query hoặc calculated column phù hợp |
| Nhầm row context với filter context | Kết quả DAX không như mong đợi | Kiểm tra visual filters, row context và hàm iterator/CALCULATE |

## 10. Ví dụ đối soát trong Power BI

Với bảng Sales ở mục 2, tạo calculated column:

~~~dax
Net Sales =
    Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
~~~

Tạo các measure:

~~~dax
Total Net Sales =
    SUM(Sales[Net Sales])

Order Count =
    DISTINCTCOUNT(Sales[OrderID])

Sales Line Count =
    COUNTROWS(Sales)

Average Order Value =
    DIVIDE([Total Net Sales], [Order Count])
~~~

Đưa Store vào Rows và các measure vào Values của một Matrix. Kết quả:

| Store | Net Sales | Order Count | Sales Line Count | Average Order Value |
|---|---:|---:|---:|---:|
| North | 500.000 | 2 | 3 | 250.000 |
| South | 900.000 | 2 | 2 | 450.000 |
| **Total** | **1.400.000** | **4** | **5** | **350.000** |

Kiểm tra:

- Net Sales = 500.000 + 900.000 = 1.400.000 VND.
- Order Count = 4 đơn duy nhất.
- Sales Line Count = 5 dòng.
- Average Order Value toàn bộ = 1.400.000 / 4 = 350.000 VND.

Nếu tạo một calculated table Calendar và nối Calendar[Date] với Sales[OrderDate], một slicer từ Calendar có thể lọc measure Net Sales theo ngày. Cột Sales[Net Sales] trên từng dòng vẫn giữ nguyên giá trị đã tính tại refresh.

## 11. Quy trình chọn trước khi viết DAX

Khi nhận yêu cầu từ người làm báo cáo:

1. Xác định mức hạt: một dòng giao dịch, một đơn hàng, một khách hàng hay một ngày?
2. Xác định kết quả cần là một thuộc tính của dòng, một bảng cấu trúc hay một chỉ số tổng hợp.
3. Xác định kết quả có phải thay đổi theo slicer, visual, trang hoặc bộ lọc báo cáo không.
4. Kiểm tra cột và dimension đã tồn tại ở nguồn/Power Query chưa.
5. Chọn calculated column, calculated table hoặc measure phù hợp.
6. Viết biểu thức DAX với tên và kiểu dữ liệu đúng.
7. Kiểm tra trên một visual có filter context rõ ràng.
8. Đối soát với dữ liệu nguồn và một phép tính độc lập.
9. Đánh giá dung lượng, refresh và thời gian truy vấn.

Một câu hỏi hữu ích khi phân loại yêu cầu:

**“Khi người dùng đổi slicer, giá trị này có cần được tính lại không?”**

- Nếu có, thường cần measure.
- Nếu không, và giá trị thuộc từng dòng, cân nhắc calculated column.
- Nếu cần tạo một tập dòng/cột để làm cấu trúc mô hình tại refresh, cân nhắc calculated table.

Đây là quy tắc định hướng, không thay thế việc xem xét nguồn dữ liệu, mức hạt và storage mode.

## 12. Bài thực hành: chọn đúng đối tượng DAX

Một mô hình có bảng Sales với năm dòng giao dịch như sau:

| OrderID | Store | Quantity | UnitPrice | Discount |
|---|---|---:|---:|---:|
| O001 | North | 2 | 120.000 | 10.000 |
| O001 | North | 1 | 50.000 | 0 |
| O002 | South | 1 | 350.000 | 0 |
| O003 | North | 3 | 80.000 | 20.000 |
| O004 | South | 1 | 600.000 | 50.000 |

Nhóm BI nhận các yêu cầu:

1. Tính doanh thu thuần cho từng dòng hàng.
2. Tạo KPI tổng doanh thu thay đổi khi chọn Store hoặc tháng.
3. Đếm số đơn duy nhất theo từng cửa hàng và toàn bộ báo cáo.
4. Tạo bảng ngày để dùng trong slicer và relationship với Sales.
5. Tính giá trị đơn hàng trung bình theo filter context hiện tại.

**Yêu cầu:**

- Với mỗi yêu cầu, chọn calculated column, calculated table hay measure và giải thích vì sao.
- Viết DAX cho doanh thu từng dòng, tổng doanh thu, số đơn duy nhất và AOV.
- Giải thích row context ở calculated column và filter context của measure.
- Nêu thời điểm tính và tác động lưu trữ của từng đối tượng.
- Đối soát kết quả theo North, South và toàn bộ dữ liệu.

### Gợi ý tự đối chiếu

- Yêu cầu 1: tạo New column trong bảng Sales với công thức `Net Sales = Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]`, hoặc dùng SUMX trong measure nếu không cần lưu giá trị theo dòng.
- Yêu cầu 2: measure `Total Net Sales = SUM(Sales[Net Sales])` hoặc measure SUMX tương đương.
- Yêu cầu 3: measure `Order Count = DISTINCTCOUNT(Sales[OrderID])`.
- Yêu cầu 4: calculated table Calendar bằng CALENDAR, hoặc ưu tiên dimension lịch được quản trị ở nguồn.
- Yêu cầu 5: measure `Average Order Value = DIVIDE([Total Net Sales], [Order Count])`.
- North: doanh thu 500.000 VND, 2 đơn, 3 dòng hàng, AOV 250.000 VND.
- South: doanh thu 900.000 VND, 2 đơn, 2 dòng hàng, AOV 450.000 VND.
- Tổng: doanh thu 1.400.000 VND, 4 đơn, 5 dòng hàng, AOV 350.000 VND.
- Calculated column và calculated table được tính khi refresh/xử lý mô hình; measure được tính khi truy vấn theo filter context.

## 13. Checklist trước khi đưa DAX vào mô hình

### Chọn đúng đối tượng

- [ ] Đã xác định mức hạt của bảng.
- [ ] Đã xác định kết quả là thuộc tính dòng, cấu trúc bảng hay KPI động.
- [ ] Đã xác định có cần phản hồi theo slicer/filter hay không.
- [ ] Đã xem xét liệu phép biến đổi có thể làm ở nguồn hoặc Power Query.

### Công thức và ngữ cảnh

- [ ] Calculated column dùng đúng cột và row context.
- [ ] Measure được kiểm tra trong filter context thực tế.
- [ ] Iterator như SUMX được dùng khi cần tính biểu thức theo dòng rồi tổng hợp.
- [ ] CALCULATE được dùng có chủ đích khi cần thay đổi filter context.
- [ ] Không cộng số đơn ở các nhóm nếu có khả năng trùng đơn giữa nhóm.

### Hiệu năng và đối soát

- [ ] Không tạo calculated column chỉ để lưu một KPI tổng hợp động.
- [ ] Đánh giá cardinality và dung lượng của cột/bảng tính toán.
- [ ] Kiểm tra giới hạn DAX theo Import/DirectQuery.
- [ ] Đối soát tổng tiền, số dòng và số khóa với nguồn.
- [ ] Kiểm tra kết quả ở từng dimension và Grand Total.

## Ghi nhớ

**Chọn đối tượng DAX theo bản chất và thời điểm cần kết quả.** Calculated column lưu thuộc tính cho từng dòng khi mô hình refresh; calculated table tạo cấu trúc bảng lưu trong mô hình tại thời điểm refresh; measure tính KPI theo filter context khi visual yêu cầu. Hãy dùng row context để hiểu phép tính từng dòng, filter context để hiểu tổng hợp theo slicer, và đối soát mức hạt trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.
