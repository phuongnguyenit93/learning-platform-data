# Chọn SUM, COUNTROWS và DISTINCTCOUNT theo đơn vị cần đếm

> **Chương:** DAX cơ bản  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một bảng bán hàng có thể chứa nhiều dòng cho cùng một đơn hàng. Nếu báo cáo cần tổng doanh thu, ta cộng cột tiền. Nếu cần biết có bao nhiêu dòng hàng, ta đếm số dòng của bảng. Nếu cần biết có bao nhiêu đơn hàng, ta đếm số mã đơn khác nhau. Ba câu hỏi này có đơn vị đo khác nhau, vì vậy không thể dùng một hàm đếm cho tất cả.

Trong DAX, ba hàm cơ bản thường gặp là:

- `SUM`: cộng các giá trị số trong một cột.
- `COUNTROWS`: đếm số dòng của một bảng hoặc bảng được tạo bởi biểu thức.
- `DISTINCTCOUNT`: đếm số giá trị khác nhau trong một cột.

Muốn chọn đúng hàm, hãy bắt đầu từ **đơn vị nghiệp vụ mà KPI cần đo**: tiền, dòng giao dịch, đơn hàng, khách hàng hay sản phẩm. Sau đó kiểm tra grain của bảng và cách filter context tác động lên phép tính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt SUM, COUNTROWS và DISTINCTCOUNT theo đơn vị đo.
2. Xác định grain của bảng fact trước khi viết measure.
3. Tạo measure DAX để tính tổng tiền, số dòng, số đơn và số khách hàng.
4. Giải thích vì sao một OrderID có thể xuất hiện nhiều lần trong bảng chi tiết.
5. Hiểu filter context khi đặt measure vào Card, Table, Matrix hoặc biểu đồ.
6. Dùng CALCULATE để tính chỉ số theo trạng thái nghiệp vụ.
7. Nhận biết DISTINCTCOUNT có tính BLANK và không cộng dồn giữa các nhóm.
8. Tránh cộng lặp tổng đơn hàng khi tổng đơn được lưu trên từng dòng hàng.
9. Đối soát kết quả measure với dữ liệu mẫu và kiểm tra trường hợp không có dòng.

## 2. Bắt đầu từ đơn vị cần đo

Trước khi viết DAX, hãy diễn đạt KPI bằng một câu:

| Câu hỏi kinh doanh | Đơn vị cần đo | Hàm thường dùng |
|---|---|---|
| Doanh thu là bao nhiêu? | Tiền | SUM |
| Có bao nhiêu dòng hàng được ghi nhận? | Dòng của bảng fact | COUNTROWS |
| Có bao nhiêu đơn hàng? | Mã đơn duy nhất | DISTINCTCOUNT |
| Có bao nhiêu khách hàng mua hàng? | Mã khách hàng duy nhất | DISTINCTCOUNT |
| Có bao nhiêu sản phẩm xuất hiện trong giao dịch? | Mã sản phẩm duy nhất | DISTINCTCOUNT |

Một KPI cần đếm **đơn hàng** không nên dùng COUNTROWS trên bảng chi tiết nếu mỗi đơn có thể chứa nhiều dòng. Tương tự, KPI cần đếm dòng hàng không nên dùng DISTINCTCOUNT(OrderID), vì một đơn hàng nhiều dòng sẽ chỉ được tính một lần.

## 3. Grain của bảng dữ liệu quyết định ý nghĩa phép đếm

Giả sử bảng `SalesLines` có grain là **một dòng cho một sản phẩm trong một đơn hàng**. Một OrderID có thể xuất hiện ở nhiều dòng vì khách mua nhiều sản phẩm.

Các cột:

| Cột | Ý nghĩa |
|---|---|
| OrderID | Mã đơn hàng |
| OrderDate | Ngày đặt hàng |
| LineID | Số thứ tự dòng trong đơn |
| CustomerID | Mã khách hàng |
| ProductID | Mã sản phẩm |
| Product | Sản phẩm |
| Status | Trạng thái đơn hàng |
| NetAmount | Giá trị ròng của dòng hàng |

Dữ liệu mẫu:

| OrderID | OrderDate | LineID | CustomerID | ProductID | Product | Status | NetAmount (VND) |
|---|---|---:|---|---|---|---|---:|
| O-101 | 2026-04-01 | 1 | C-01 | P-01 | Laptop | COMPLETED | 12.000.000 |
| O-101 | 2026-04-01 | 2 | C-01 | P-02 | Mouse | COMPLETED | 500.000 |
| O-102 | 2026-04-02 | 1 | C-02 | P-03 | Monitor | COMPLETED | 4.000.000 |
| O-103 | 2026-04-03 | 1 | C-01 | P-04 | Keyboard | COMPLETED | 800.000 |
| O-103 | 2026-04-03 | 2 | C-01 | P-05 | Headset | COMPLETED | 1.200.000 |
| O-104 | 2026-04-04 | 1 | C-03 | P-01 | Laptop | PENDING | 11.500.000 |
| O-105 | 2026-04-05 | 1 | C-02 | P-02 | Mouse | COMPLETED | 750.000 |

Trong ví dụ:

- Có **7 dòng hàng**.
- Có **5 đơn hàng**: O-101 đến O-105.
- Có **3 khách hàng**: C-01, C-02 và C-03.
- Có **6 dòng COMPLETED** thuộc **4 đơn COMPLETED**.
- Tổng NetAmount của tất cả trạng thái là **30.750.000 VND**.
- Tổng NetAmount của các dòng COMPLETED là **19.250.000 VND**.

Đây là dữ liệu ở grain dòng hàng. Vì vậy SUM(NetAmount) là tổng tiền dòng hàng; COUNTROWS(SalesLines) là số dòng hàng; DISTINCTCOUNT(SalesLines[OrderID]) là số đơn hàng.

Để ví dụ đơn giản, Status được lặp trên từng dòng và nhất quán trong cùng một đơn. Trong mô hình thực tế, Status thường là thuộc tính của đơn hàng; khi đó nên lưu ở bảng Orders có một dòng mỗi OrderID và dùng bộ lọc từ bảng Orders qua quan hệ tới SalesLines.

## 4. SUM — cộng giá trị số

`SUM` cộng tất cả giá trị số trong một cột theo filter context hiện tại.

Cú pháp:

~~~dax
SUM ( <column> )
~~~

Measure tổng doanh thu:

~~~dax
Sales Amount =
SUM ( SalesLines[NetAmount] )
~~~

Với dữ liệu mẫu, Sales Amount = **30.750.000 VND**.

Nếu đặt Product vào hàng của Matrix, measure được tính lại trong filter context của từng sản phẩm:

| Product | Sales Amount (VND) |
|---|---:|
| Laptop | 23.500.000 |
| Mouse | 1.250.000 |
| Monitor | 4.000.000 |
| Keyboard | 800.000 |
| Headset | 1.200.000 |
| **Tổng** | **30.750.000** |

### 4.1. SUM chỉ đúng khi cột tiền có grain phù hợp

NetAmount trong ví dụ là tiền của **từng dòng hàng**, nên cộng các dòng tạo ra tổng doanh thu đúng.

Nếu bảng chi tiết có thêm OrderTotal và giá trị tổng đơn bị lặp lại trên mọi dòng, cộng trực tiếp cột đó sẽ đếm lặp:

| OrderID | LineID | LineAmount | OrderTotal |
|---|---:|---:|---:|
| O-101 | 1 | 12.000.000 | 12.500.000 |
| O-101 | 2 | 500.000 | 12.500.000 |

SUM(LineAmount) = 12.500.000 là đúng. Nhưng SUM(OrderTotal) = 25.000.000 là sai vì tổng đơn bị lặp hai lần.

Nếu cần tổng theo đơn, hãy lưu OrderTotal trong bảng `Orders` có một dòng cho mỗi OrderID và dùng:

~~~dax
Order Amount =
SUM ( Orders[OrderTotal] )
~~~

Trong mô hình sao, Orders có thể là bảng header liên kết một-nhiều tới SalesLines bằng OrderID. Chọn cột theo grain của nó, không chỉ theo tên cột hoặc kiểu dữ liệu.

### 4.2. Khi nào cần SUMX?

SUM nhận một cột. Nếu giá trị cần cộng là một biểu thức tính trên từng dòng, có thể cần hàm iterator như SUMX:

~~~dax
Gross Line Amount =
SUMX (
    SalesLines,
    SalesLines[Quantity] * SalesLines[UnitPrice]
)
~~~

Ví dụ này giả định mô hình mở rộng có thêm Quantity và UnitPrice; hai cột đó không nằm trong bảng SalesLines mẫu ở mục 3. Chủ đề bài này tập trung vào SUM, COUNTROWS và DISTINCTCOUNT; chỉ dùng ví dụ này để nhận biết rằng SUM không nhận một biểu thức tùy ý thay cho tham số cột.

## 5. COUNTROWS — đếm số dòng trong bảng

`COUNTROWS` trả về số dòng của bảng được truyền vào. Đối số có thể là bảng model hoặc biểu thức trả về một bảng.

Cú pháp:

~~~dax
COUNTROWS ( <table> )
~~~

Measure đếm dòng hàng:

~~~dax
Sales Line Count =
COUNTROWS ( SalesLines )
~~~

Với dữ liệu mẫu, Sales Line Count = **7**.

Nếu đặt Product vào Matrix, COUNTROWS đếm số dòng thuộc từng sản phẩm trong filter context của sản phẩm đó. Nó không tự hiểu “một đơn hàng” hay “một khách hàng”; nó chỉ đếm dòng của bảng.

### 5.1. COUNTROWS khác COUNT

COUNT đếm các giá trị không BLANK trong một cột được hỗ trợ. COUNTROWS đếm dòng của bảng, không phụ thuộc cột nào có BLANK.

Ví dụ:

~~~dax
Order ID Value Count =
COUNT ( SalesLines[OrderID] )

Sales Line Count =
COUNTROWS ( SalesLines )
~~~

Nếu mọi OrderID đều có giá trị và mỗi dòng có một OrderID, hai measure có thể cùng trả 7. Nhưng nếu OrderID có BLANK, COUNT(OrderID) bỏ qua giá trị đó trong khi COUNTROWS vẫn đếm dòng. Khi yêu cầu là đếm dòng bảng, dùng COUNTROWS để biểu đạt đúng ý định và tránh phụ thuộc vào cột được chọn.

### 5.2. Đếm dòng sau khi lọc

Có thể đếm số dòng COMPLETED bằng CALCULATE:

~~~dax
Completed Line Count =
CALCULATE (
    [Sales Line Count],
    SalesLines[Status] = "COMPLETED"
)
~~~

Với dữ liệu mẫu, Completed Line Count = **6**. Đó là sáu dòng hàng, không phải sáu đơn hàng.

## 6. DISTINCTCOUNT — đếm giá trị duy nhất

`DISTINCTCOUNT` đếm số giá trị khác nhau trong một cột theo filter context hiện tại.

Cú pháp:

~~~dax
DISTINCTCOUNT ( <column> )
~~~

Measure đếm đơn hàng:

~~~dax
Order Count =
DISTINCTCOUNT ( SalesLines[OrderID] )
~~~

Với dữ liệu mẫu, Order Count = **5**, dù bảng có 7 dòng, vì O-101 và O-103 mỗi đơn xuất hiện hai lần.

Đếm khách hàng:

~~~dax
Customer Count =
DISTINCTCOUNT ( SalesLines[CustomerID] )
~~~

Customer Count = **3**.

Đếm sản phẩm:

~~~dax
Product Count =
DISTINCTCOUNT ( SalesLines[ProductID] )
~~~

Product Count = **5**.

### 6.1. DISTINCTCOUNT không phải COUNTROWS

| Measure | Kết quả | Đơn vị |
|---|---:|---|
| Sales Line Count | 7 | Dòng hàng |
| Order Count | 5 | Đơn hàng duy nhất |
| Customer Count | 3 | Khách hàng duy nhất |
| Product Count | 5 | Sản phẩm duy nhất |

Hãy đọc tên measure và xác nhận đơn vị trước khi đưa vào Card. Một Card ghi “Số đơn hàng” mà dùng COUNTROWS(SalesLines) sẽ hiển thị 7, dù thực tế chỉ có 5 đơn.

### 6.2. DISTINCTCOUNT có tính BLANK

DISTINCTCOUNT tính cả một giá trị BLANK nếu cột có BLANK. Ví dụ cột OrderID có các giá trị O-101, O-102, O-103 và BLANK thì DISTINCTCOUNT trả 4.

Nếu nghiệp vụ muốn đếm các mã có giá trị và bỏ BLANK, dùng:

~~~dax
Order Count No Blank =
DISTINCTCOUNTNOBLANK ( SalesLines[OrderID] )
~~~

Đây là quyết định nghiệp vụ: BLANK có thể đại diện cho đơn chưa được cấp mã, nhưng không phải một đơn hàng thật. Hãy tạo thêm measure kiểm tra mã trống:

~~~dax
Rows Without Order ID =
CALCULATE (
    COUNTROWS ( SalesLines ),
    ISBLANK ( SalesLines[OrderID] )
)
~~~

Nếu mô hình hoặc phiên bản engine không hỗ trợ DISTINCTCOUNTNOBLANK, có thể dùng CALCULATE với điều kiện NOT ISBLANK:

~~~dax
Order Count No Blank =
CALCULATE (
    DISTINCTCOUNT ( SalesLines[OrderID] ),
    NOT ISBLANK ( SalesLines[OrderID] )
)
~~~

Không tự bỏ BLANK mà không ghi nhận số dòng thiếu mã; nếu không, chất lượng dữ liệu có thể bị che khuất.

## 7. Tạo các measure cơ bản trong Power BI

Trong Power BI Desktop:

1. Chọn bảng SalesLines trong Data pane.
2. Chọn Modeling → New measure.
3. Nhập một biểu thức DAX.
4. Định dạng Sales Amount thành tiền tệ VND hoặc số có dấu phân cách.
5. Đặt các measure vào Card, Table hoặc Matrix để kiểm tra.

Tạo các measure:

~~~dax
Sales Amount =
SUM ( SalesLines[NetAmount] )

Sales Line Count =
COUNTROWS ( SalesLines )

Order Count =
DISTINCTCOUNT ( SalesLines[OrderID] )

Customer Count =
DISTINCTCOUNT ( SalesLines[CustomerID] )

Product Count =
DISTINCTCOUNT ( SalesLines[ProductID] )
~~~

Nên đặt measure trong một bảng Measures nếu mô hình có quy ước tổ chức riêng. Tên measure nên nói rõ đơn vị: Sales Amount, Sales Line Count, Order Count, Customer Count.

## 8. Filter context làm thay đổi kết quả measure

Measure không có một kết quả cố định cho mọi vị trí trong báo cáo. Nó được tính trong filter context hiện tại.

Filter context có thể đến từ:

- Bộ lọc trên visual, ví dụ Product = Laptop.
- Slicer, ví dụ chọn tháng 04/2026.
- Page filter hoặc report filter.
- Bộ lọc được áp dụng qua quan hệ giữa bảng dimension và fact.
- Bộ lọc được tạo trong công thức DAX bằng CALCULATE.

Ví dụ khi đặt Product vào hàng:

| Product | Sales Line Count | Order Count | Customer Count |
|---|---:|---:|---:|
| Laptop | 2 | 2 | 2 |
| Mouse | 2 | 2 | 2 |
| Monitor | 1 | 1 | 1 |
| Keyboard | 1 | 1 | 1 |
| Headset | 1 | 1 | 1 |
| **Tổng** | **7** | **5** | **3** |

Tổng Order Count là 5, không phải 7. Đơn O-101 xuất hiện trong cả nhóm Laptop và Mouse; O-103 xuất hiện trong nhóm Keyboard và Headset. Ở dòng tổng, mỗi OrderID chỉ được tính một lần trên toàn bộ tập dữ liệu.

### 8.1. Tổng DISTINCTCOUNT không cộng các nhóm

Đây là hành vi đúng của DISTINCTCOUNT, không phải lỗi tổng:

- Laptop có 2 đơn.
- Mouse có 2 đơn.
- Monitor có 1 đơn.
- Keyboard có 1 đơn.
- Headset có 1 đơn.

Nếu cộng các số ở từng nhóm sẽ được 7. Nhưng tổng số đơn duy nhất toàn bộ bảng là 5, vì một đơn có thể mua nhiều loại sản phẩm. Grand Total được tính lại trong filter context tổng, không cộng các kết quả hàng con.

Điều tương tự xảy ra với số khách hàng theo tháng, số đơn theo kênh và số người dùng theo chiến dịch. Một khách hàng hoặc đơn hàng có thể xuất hiện ở nhiều nhóm; distinct count giữa các nhóm không có tính cộng dồn.

## 9. Kết hợp CALCULATE với các hàm tổng hợp

`CALCULATE` đánh giá một biểu thức trong filter context đã được sửa đổi. Có thể dùng để tạo measure theo trạng thái.

Doanh thu COMPLETED:

~~~dax
Completed Sales Amount =
CALCULATE (
    [Sales Amount],
    SalesLines[Status] = "COMPLETED"
)
~~~

Số đơn COMPLETED:

~~~dax
Completed Order Count =
CALCULATE (
    [Order Count],
    SalesLines[Status] = "COMPLETED"
)
~~~

Số dòng COMPLETED:

~~~dax
Completed Line Count =
CALCULATE (
    [Sales Line Count],
    SalesLines[Status] = "COMPLETED"
)
~~~

Với dữ liệu mẫu:

| Measure | Kết quả |
|---|---:|
| Completed Sales Amount | 19.250.000 VND |
| Completed Line Count | 6 |
| Completed Order Count | 4 |

O-101 và O-103 mỗi đơn có hai dòng, nên sáu dòng COMPLETED chỉ thuộc bốn đơn COMPLETED.

Nếu mô hình chuẩn hóa lưu Status ở bảng Orders có một dòng cho mỗi đơn và có quan hệ một-nhiều từ Orders tới SalesLines, có thể viết:

~~~dax
Completed Order Count =
CALCULATE (
    DISTINCTCOUNT ( Orders[OrderID] ),
    Orders[Status] = "COMPLETED"
)

Completed Sales Amount =
CALCULATE (
    [Sales Amount],
    Orders[Status] = "COMPLETED"
)
~~~

Bộ lọc trên Orders truyền qua quan hệ tới SalesLines khi tính doanh thu. Cách này tránh phải sao chép thuộc tính trạng thái đơn hàng vào từng dòng hàng. Chỉ dùng công thức khi quan hệ và hướng truyền filter trong model được thiết lập đúng.

### 9.1. CALCULATE và bộ lọc Status có sẵn

Trong ví dụ cơ bản, điều kiện `SalesLines[Status] = "COMPLETED"` của CALCULATE thay thế bộ lọc đang có trên chính cột Status. Các bộ lọc trên cột khác, như Product hoặc ngày, vẫn tiếp tục tác động.

Nếu muốn điều kiện COMPLETED giao với bộ lọc Status hiện tại, dùng KEEPFILTERS:

~~~dax
Completed Sales Keep Status Selection =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( SalesLines[Status] = "COMPLETED" )
)
~~~

Ví dụ người xem đang chọn Status = PENDING trên slicer:

- Completed Sales Amount có thể thay thế lựa chọn Status đó bằng COMPLETED.
- Completed Sales Keep Status Selection lấy giao giữa PENDING và COMPLETED, vì vậy không còn dòng phù hợp.

Đây là điểm cần quyết định khi thiết kế báo cáo. Không thêm KEEPFILTERS một cách máy móc; hãy xác định measure cần thay thế hay giữ bộ lọc hiện tại.

## 10. Khi nào chọn hàm nào?

| Nhu cầu | Công thức gợi ý | Vì sao |
|---|---|---|
| Tổng doanh thu theo dòng hàng | SUM(SalesLines[NetAmount]) | Mỗi dòng chứa tiền của một dòng hàng |
| Số dòng hàng | COUNTROWS(SalesLines) | Đơn vị cần đếm là dòng của bảng |
| Số đơn hàng | DISTINCTCOUNT(SalesLines[OrderID]) | Một OrderID có thể lặp trên nhiều dòng |
| Số khách hàng mua hàng | DISTINCTCOUNT(SalesLines[CustomerID]) | Một khách có thể mua nhiều đơn |
| Số đơn COMPLETED | CALCULATE + DISTINCTCOUNT | Lọc trạng thái rồi đếm mã đơn duy nhất |
| Số dòng COMPLETED | CALCULATE + COUNTROWS | Lọc trạng thái rồi đếm dòng hàng |
| Tổng tiền COMPLETED | CALCULATE + SUM | Lọc trạng thái rồi cộng tiền dòng hàng |

Hãy bắt đầu từ danh từ trong câu hỏi: **tiền**, **dòng**, **đơn**, **khách**. Danh từ đó thường cho biết cột và hàm cần dùng.

## 11. COUNTROWS trên bảng đã lọc

COUNTROWS có thể nhận một biểu thức bảng, ví dụ FILTER:

~~~dax
Completed Rows =
COUNTROWS (
    FILTER (
        SalesLines,
        SalesLines[Status] = "COMPLETED"
    )
)
~~~

Kết quả bằng 6 với dữ liệu mẫu. Tuy nhiên, khi chỉ cần lọc theo một điều kiện cột đơn giản, measure dùng CALCULATE thường gọn hơn:

~~~dax
Completed Rows =
CALCULATE (
    COUNTROWS ( SalesLines ),
    SalesLines[Status] = "COMPLETED"
)
~~~

Không cần dùng FILTER lồng trong COUNTROWS cho mọi trường hợp. Hãy chọn biểu thức dễ đọc và phù hợp với điều kiện lọc.

## 12. Xử lý không có dòng và giá trị BLANK

COUNTROWS trả BLANK khi bảng đầu vào không có dòng. DISTINCTCOUNT cũng trả BLANK khi không có dòng để đếm. Điều này khác với trường hợp kết quả bằng 0 do có dữ liệu nhưng không có bản ghi thỏa điều kiện.

Nếu báo cáo cần hiển thị số 0 thay cho BLANK:

~~~dax
Sales Line Count Display =
COALESCE (
    [Sales Line Count],
    0
)
~~~

Với doanh thu:

~~~dax
Sales Amount Display =
COALESCE (
    [Sales Amount],
    0
)
~~~

Chỉ dùng cách này khi yêu cầu hiển thị cần số 0. BLANK có thể mang ý nghĩa “không có dữ liệu trong ngữ cảnh này”, còn 0 có nghĩa “đã có dữ liệu hoặc phép tính nhưng kết quả bằng không”. Không thay BLANK bằng 0 nếu người xem cần phân biệt hai trạng thái.

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng COUNTROWS để đếm đơn trên bảng chi tiết | Một đơn có nhiều dòng | DISTINCTCOUNT(OrderID) |
| Dùng DISTINCTCOUNT(OrderID) để đếm dòng hàng | Nhiều dòng cùng đơn chỉ đếm một lần | COUNTROWS(SalesLines) |
| Dùng SUM trên OrderTotal lặp mỗi dòng | Tổng đơn bị cộng nhiều lần | Dùng bảng Orders có một dòng mỗi đơn |
| Dùng COUNT(OrderID) khi muốn đếm dòng | COUNT bỏ qua BLANK và đếm cột | COUNTROWS |
| Cộng số đơn duy nhất từng sản phẩm để ra tổng | Một đơn có thể xuất hiện ở nhiều sản phẩm | Để DAX tính DISTINCTCOUNT ở total context |
| Bỏ qua BLANK trong OrderID | Mã thiếu có thể bị che | Kiểm tra BLANK riêng và chọn DISTINCTCOUNTNOBLANK theo nghiệp vụ |
| Cho rằng measure có một kết quả cố định | Filter context thay đổi theo visual/slicer | Kiểm tra measure trong nhiều ngữ cảnh |
| Đặt measure vào bảng chi tiết và kỳ vọng nó là giá trị từng dòng | Measure tính theo filter context của visual | Dùng cột nguồn hoặc calculated column khi cần giá trị theo từng dòng |
| Dùng SUM trên cột text | SUM cần cột số | Chuyển kiểu dữ liệu ở Power Query/model |

## 14. Đối soát kết quả với dữ liệu mẫu

Tạo các measure:

~~~dax
Sales Amount =
SUM ( SalesLines[NetAmount] )

Sales Line Count =
COUNTROWS ( SalesLines )

Order Count =
DISTINCTCOUNT ( SalesLines[OrderID] )

Customer Count =
DISTINCTCOUNT ( SalesLines[CustomerID] )

Completed Sales Amount =
CALCULATE (
    [Sales Amount],
    SalesLines[Status] = "COMPLETED"
)

Completed Order Count =
CALCULATE (
    [Order Count],
    SalesLines[Status] = "COMPLETED"
)
~~~

Kết quả kỳ vọng:

| Measure | Kết quả |
|---|---:|
| Sales Amount | 30.750.000 |
| Sales Line Count | 7 |
| Order Count | 5 |
| Customer Count | 3 |
| Completed Sales Amount | 19.250.000 |
| Completed Order Count | 4 |

Nếu kết quả không khớp, kiểm tra theo thứ tự:

1. Bảng có đúng 7 dòng và đúng grain dòng hàng?
2. NetAmount có kiểu số và không bị nhân đôi ở bước Power Query?
3. OrderID có đúng năm giá trị duy nhất, không có mã bị viết sai hoặc khoảng trắng?
4. Status có đúng giá trị COMPLETED hay bị lệch chính tả/khoảng trắng?
5. Visual có bộ lọc hoặc slicer đang tác động?
6. Quan hệ giữa dimension và SalesLines có hoạt động đúng?

## 15. Mô hình dữ liệu và quan hệ ảnh hưởng phép đếm

Trong mô hình BI, bảng fact thường chứa các dòng giao dịch; bảng dimension chứa thuộc tính mô tả như khách hàng, sản phẩm và ngày.

Ví dụ:

- SalesLines: một dòng cho một dòng hàng.
- DimCustomer: một dòng cho một khách hàng.
- DimProduct: một dòng cho một sản phẩm.
- DimDate: một dòng cho một ngày.

Các quan hệ một-nhiều từ dimension tới fact cho phép bộ lọc từ Customer, Product hoặc Date tác động tới measure trong SalesLines.

Khi đếm khách hàng, DISTINCTCOUNT(SalesLines[CustomerID]) là cách trực tiếp. Nếu mô hình có DimCustomer và yêu cầu đếm số khách trong dimension theo filter context, có thể dùng DISTINCTCOUNT(DimCustomer[CustomerID]) khi quan hệ và ngữ nghĩa nghiệp vụ phù hợp.

Không dùng COUNTROWS(DimCustomer) để đếm khách đã mua hàng nếu bảng DimCustomer chứa cả khách chưa từng mua. Khi đó cần đếm khách có giao dịch trong context thích hợp hoặc dùng bảng fact làm nguồn distinct count.

## 16. Bài tập độc lập: chọn đúng hàm cho bảng dịch vụ

**Bộ dữ liệu riêng**, không cộng với SalesLines ở các mục trước. Bảng `ServiceLines` có grain một dòng cho một dịch vụ trong phiếu:

| TicketID | LineID | CustomerID | Service | Status | Fee (VND) |
|---|---:|---|---|---|---:|
| T-201 | 1 | C-11 | Cleaning | COMPLETED | 600.000 |
| T-201 | 2 | C-11 | Filter | COMPLETED | 100.000 |
| T-202 | 1 | C-12 | Repair | COMPLETED | 350.000 |
| T-203 | 1 | C-11 | Inspection | PENDING | 200.000 |
| T-204 | 1 | C-13 | Repair | COMPLETED | 450.000 |
| T-204 | 2 | C-13 | Part | COMPLETED | 150.000 |

**Yêu cầu:**

1. Viết measure tổng phí bằng SUM.
2. Viết measure đếm số dòng dịch vụ bằng COUNTROWS.
3. Viết measure đếm số phiếu duy nhất bằng DISTINCTCOUNT(TicketID).
4. Viết measure đếm khách hàng duy nhất bằng DISTINCTCOUNT(CustomerID).
5. Viết measure tổng phí COMPLETED và số phiếu COMPLETED bằng CALCULATE.
6. Giải thích vì sao tổng số phiếu theo từng dịch vụ có thể lớn hơn số phiếu ở Grand Total.
7. Nêu cách xử lý nếu TicketID có BLANK.

### 16.1. Gợi ý tự đối chiếu

Các measure:

~~~dax
Service Fee =
SUM ( ServiceLines[Fee] )

Service Line Count =
COUNTROWS ( ServiceLines )

Ticket Count =
DISTINCTCOUNT ( ServiceLines[TicketID] )

Service Customer Count =
DISTINCTCOUNT ( ServiceLines[CustomerID] )

Completed Service Fee =
CALCULATE (
    [Service Fee],
    ServiceLines[Status] = "COMPLETED"
)

Completed Ticket Count =
CALCULATE (
    [Ticket Count],
    ServiceLines[Status] = "COMPLETED"
)
~~~

Kết quả:

- Service Fee: **1.850.000 VND**.
- Service Line Count: **6**.
- Ticket Count: **4**.
- Service Customer Count: **3**.
- Completed Service Fee: **1.650.000 VND**.
- Completed Ticket Count: **3**.

T-201 có hai dòng dịch vụ và T-204 cũng có hai dòng, vì vậy sáu dòng thuộc bốn phiếu. Số phiếu theo từng dịch vụ có thể lặp lại cùng một TicketID; Grand Total DISTINCTCOUNT tính lại trên toàn bộ dữ liệu nên không cộng các nhóm.

## 17. Tiêu chí chấp nhận có thể kiểm thử

Dùng dữ liệu SalesLines ở mục 3 và ServiceLines ở mục 16:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Tính SUM(NetAmount) trên SalesLines | 30.750.000 VND |
| **AC-02** | Tính COUNTROWS(SalesLines) | 7 dòng |
| **AC-03** | Tính DISTINCTCOUNT(OrderID) | 5 đơn |
| **AC-04** | Tính DISTINCTCOUNT(CustomerID) | 3 khách |
| **AC-05** | Tính DISTINCTCOUNT(Product) | 5 sản phẩm |
| **AC-06** | Đếm dòng COMPLETED | 6 dòng |
| **AC-07** | Đếm đơn COMPLETED | 4 đơn |
| **AC-08** | Tính SUM(NetAmount) của COMPLETED | 19.250.000 VND |
| **AC-09** | Lọc Product = Laptop | Sales Amount = 23.500.000 VND |
| **AC-10** | Đếm OrderID theo Product | Các nhóm có thể cộng thành 7, Grand Total vẫn là 5 |
| **AC-11** | Cột OrderID có BLANK | DISTINCTCOUNT tính một giá trị BLANK |
| **AC-12** | Dùng DISTINCTCOUNTNOBLANK | Không tính BLANK |
| **AC-13** | Bảng lọc không có dòng | COUNTROWS trả BLANK; có thể dùng COALESCE nếu cần hiển thị 0 |
| **AC-14** | Tổng OrderTotal lặp trên nhiều dòng | Không dùng SUM trên bảng dòng hàng để cộng OrderTotal |
| **AC-15** | Tính SUM trên cột text | Kiểu dữ liệu phải được chuyển thành số trước |
| **AC-16** | Tính measure trong Matrix theo Product | Mỗi hàng phản ánh filter context của Product |
| **AC-17** | Đối soát ServiceLines | 6 dòng, 4 phiếu, 3 khách, phí 1.850.000 VND |
| **AC-18** | Tính Service COMPLETED | 3 phiếu, phí 1.650.000 VND |

Với mỗi AC, ghi công thức, filter context, giá trị mong đợi, giá trị thực tế và PASS/FAIL. Các AC-11 đến AC-15 là trường hợp kiểm tra dữ liệu hoặc kiểu dữ liệu; PASS nghĩa là measure xử lý đúng theo quy tắc, không phải che dữ liệu thiếu.

## 18. Checklist trước khi phát hành KPI đếm và tổng

- [ ] Đã viết rõ đơn vị của KPI: tiền, dòng, đơn, khách hay sản phẩm?
- [ ] Đã xác định grain của bảng fact?
- [ ] Cột tiền được cộng có đúng grain và kiểu số?
- [ ] COUNTROWS có đang đếm đúng bảng cần đo?
- [ ] Nếu đếm thực thể duy nhất, đã dùng đúng khóa với DISTINCTCOUNT?
- [ ] Khóa có BLANK hoặc giá trị không hợp lệ không?
- [ ] Có cần DISTINCTCOUNTNOBLANK theo quy tắc nghiệp vụ?
- [ ] Đã kiểm tra filter context từ slicer, visual và quan hệ?
- [ ] Đã hiểu DISTINCTCOUNT không cộng dồn giữa các nhóm?
- [ ] Không cộng tổng đơn hàng lặp trên bảng chi tiết?
- [ ] Đã kiểm tra kết quả ở Grand Total và theo từng nhóm?
- [ ] Có đối soát với số dòng, khóa duy nhất và tổng nguồn?
- [ ] Đã phân biệt BLANK với số 0 khi hiển thị?

**Ghi nhớ:** SUM cộng tiền, COUNTROWS đếm dòng của bảng, DISTINCTCOUNT đếm giá trị duy nhất trong một cột. Chọn hàm theo grain và đơn vị nghiệp vụ. Khi measure nằm trong visual, filter context làm thay đổi tập dữ liệu được tính; với DISTINCTCOUNT, Grand Total được tính lại trên toàn bộ tập hợp chứ không cộng các số ở từng nhóm.

**Tài liệu tham khảo chính thức:**

- [SUM — Microsoft Learn](https://learn.microsoft.com/en-us/dax/sum-function-dax)
- [COUNTROWS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/countrows-function-dax)
- [COUNT — Microsoft Learn](https://learn.microsoft.com/en-us/dax/count-function-dax)
- [Use COUNTROWS instead of COUNT — Microsoft Learn](https://learn.microsoft.com/en-us/dax/best-practices/dax-countrows)
- [DISTINCTCOUNT — Microsoft Learn](https://learn.microsoft.com/en-us/dax/distinctcount-function-dax)
- [DISTINCTCOUNTNOBLANK — Microsoft Learn](https://learn.microsoft.com/en-us/dax/distinctcountnoblank-function-dax)
- [CALCULATE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/calculate-function-dax)
- [KEEPFILTERS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/keepfilters-function-dax)
- [Learn DAX basics in Power BI Desktop — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-quickstart-learn-dax-basics)
- [BLANK — Microsoft Learn](https://learn.microsoft.com/en-us/dax/blank-function-dax)
- [COALESCE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/coalesce-function-dax)
