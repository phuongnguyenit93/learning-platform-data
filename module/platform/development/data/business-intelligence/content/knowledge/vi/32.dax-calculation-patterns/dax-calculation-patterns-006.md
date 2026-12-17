# Tính tỷ lệ hoàn hàng theo cùng tập đơn đủ điều kiện

Tỷ lệ hoàn hàng thường được trình bày như số đơn có hoàn chia cho tổng số đơn. Nhưng phép chia chỉ có ý nghĩa khi tử số và mẫu số cùng dùng một định nghĩa về đơn đủ điều kiện. Nếu mẫu số loại đơn hủy và đơn chưa hoàn tất, trong khi tử số đếm mọi dòng hoàn; hoặc nếu một đơn hoàn nhiều sản phẩm bị đếm nhiều lần, tỷ lệ sẽ sai dù công thức DIVIDE không báo lỗi.

Bài này xây dựng một mẫu DAX theo **cohort đơn hàng**. Mỗi đơn được đưa vào tập đủ điều kiện khi có trạng thái giao thành công hoặc hoàn tất và đã đi qua đủ cửa sổ quan sát hoàn hàng. Tử số là số đơn trong chính tập đó có ít nhất một bản ghi hoàn. Mỗi đơn chỉ được đếm một lần, kể cả khi nhiều dòng sản phẩm hoặc nhiều sự kiện hoàn cùng thuộc đơn đó.

Ta dùng FactOrders ở grain một dòng cho một OrderID và FactReturns ở grain một dòng cho một dòng/sự kiện hoàn. Hai bảng được nối theo OrderID. Ví dụ còn làm rõ vì sao quan hệ một chiều không tự lọc ngược từ bảng hoàn về bảng đơn, và cách dùng TREATAS để áp tập OrderID có hoàn lên cùng tập đơn đủ điều kiện.

Trong module **BUSINESS_INTELLIGENCE**, KPI phải có định nghĩa rõ, cùng phạm vi quan sát và có thể đối soát với dữ liệu nguồn. Bài thuộc chương **Mẫu tính DAX**, hướng dẫn định nghĩa, triển khai và kiểm tra tỷ lệ hoàn hàng theo cùng tập đơn đủ điều kiện.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa tỷ lệ hoàn hàng theo đơn, phân biệt với tỷ lệ hoàn theo dòng, số lượng hoặc giá trị.
2. Xác định tập đơn đủ điều kiện dựa trên trạng thái, ngày đặt và cửa sổ quan sát hoàn hàng.
3. Tạo measure đếm đơn đủ điều kiện bằng DISTINCTCOUNT.
4. Đếm đơn có ít nhất một bản ghi hoàn mà không đếm trùng nhiều dòng hoàn.
5. Dùng TREATAS để áp danh sách OrderID có hoàn lên bảng FactOrders.
6. Giữ tử số và mẫu số trong cùng cohort theo ngày đặt hàng và các bộ lọc dimension.
7. Phân biệt ngày đặt hàng với ngày ghi nhận hoàn hàng.
8. Nhận diện sai lệch do đơn hủy, đơn chưa trưởng thành, hoàn một phần và hoàn nhiều dòng.
9. Kiểm tra KPI bằng bảng chi tiết, tổng hợp theo kỳ và các trường hợp biên.

## 1. Định nghĩa KPI trước khi viết DAX

### 1.1. Tỷ lệ hoàn hàng theo đơn

Trong bài, tỷ lệ hoàn hàng theo đơn được định nghĩa:

\[
Return\ Rate =
\frac{\text{Số đơn đủ điều kiện có ít nhất một lần hoàn}}
{\text{Tổng số đơn đủ điều kiện}}
\]

Đơn vị là phần trăm số đơn. Một đơn có một dòng hoàn hay năm dòng hoàn vẫn chỉ được tính là **một đơn có hoàn**.

Đây không phải:

- Tỷ lệ dòng sản phẩm được hoàn trên tổng dòng bán.
- Tỷ lệ số lượng hoàn trên tổng số lượng bán.
- Tỷ lệ giá trị hoàn trên doanh thu.
- Tỷ lệ yêu cầu hoàn được chấp thuận trên tổng yêu cầu.

Các chỉ số đó có thể hữu ích, nhưng phải đặt tên và mẫu số riêng.

### 1.2. Tập đơn đủ điều kiện

Một đơn đủ điều kiện trong ví dụ khi đồng thời thỏa mãn:

- Trạng thái là Delivered hoặc Completed.
- Ngày đặt hàng thuộc khoảng ngày người dùng chọn.
- Đã hoàn tất cửa sổ quan sát hoàn hàng 30 ngày tính đến ngày chốt dữ liệu.
- OrderID hợp lệ và duy nhất ở FactOrders.

Đơn Cancelled, Pending hoặc chưa đủ thời gian quan sát bị loại khỏi cả tử số và mẫu số.

### 1.3. Cùng cohort là điều kiện bắt buộc

Tử số phải là tập con của mẫu số:

\[
ReturnedEligibleOrders \subseteq EligibleOrders
\]

Nếu mẫu số là đơn đã giao đủ thời gian quan sát, tử số cũng phải chỉ đếm đơn đã giao đủ thời gian quan sát đó và có ít nhất một bản ghi hoàn.

Không được dùng:
- Mẫu số là đơn đã hoàn tất, tử số là mọi dòng hoàn.
- Mẫu số theo ngày đặt hàng, tử số theo ngày hoàn hàng nhưng không giải thích khác biệt.
- Mẫu số có loại trừ đơn hủy, tử số không có cùng điều kiện.
- Mẫu số đếm đơn, tử số đếm dòng hoàn.

### 1.4. Chốt định nghĩa thời gian

Bộ dữ liệu mẫu được chốt tại hết ngày **31/12/2026**. Cửa sổ quan sát là **30 ngày lịch** sau ngày đặt hàng.

Đơn đặt ngày 01/12/2026 đã đủ 30 ngày vào cuối ngày 31/12/2026. Đơn đặt ngày 15/12/2026 chưa đủ 30 ngày, nên chưa được đưa vào cohort đủ điều kiện dù đã giao thành công.

Trong môi trường thật, ngày chốt phải lấy từ lịch ETL hoặc bảng snapshot được quản trị. Không nên dùng TODAY() một cách tùy tiện nếu dữ liệu nguồn chưa cập nhật đến ngày hiện tại.

## 2. Mô hình dữ liệu thực hành

### 2.1. Grain và bảng

Bài dùng bốn bảng:

| Bảng | Grain | Vai trò |
|---|---|---|
| DimOrderDate | Một dòng mỗi ngày | Lọc cohort theo ngày đặt hàng |
| DimCustomer | Một dòng mỗi khách hàng | Lọc cohort theo khách hàng |
| FactOrders | Một dòng mỗi OrderID | Lưu trạng thái và thuộc tính đơn |
| FactReturns | Một dòng mỗi ReturnLineID | Lưu từng dòng/sự kiện hoàn |

FactOrders là bảng ở grain đơn hàng. FactReturns có thể có nhiều dòng cho cùng một OrderID vì một đơn có thể hoàn nhiều sản phẩm hoặc có nhiều lần xử lý hoàn.

### 2.2. Sơ đồ quan hệ

~~~text
DimOrderDate (1) -------- (*) FactOrders (1) -------- (*) FactReturns
                                  |
                                  |
DimCustomer (1) -----------------+
 
Filter direction:
DimOrderDate  -> FactOrders
DimCustomer   -> FactOrders
FactOrders    -> FactReturns
~~~

Các relationship đều active, hướng lọc một chiều từ dimension hoặc bảng cha sang bảng con:

- DimOrderDate[Date] → FactOrders[OrderDate].
- DimCustomer[CustomerKey] → FactOrders[CustomerKey].
- FactOrders[OrderID] → FactReturns[OrderID].

Không bật lọc hai chiều chỉ để đếm đơn có hoàn. Bài dùng TREATAS để truyền tập OrderID có hoàn về FactOrders một cách tường minh.

DimOrderDate lọc theo **ngày đặt hàng**. FactReturns[ReturnDate] được dùng để kiểm tra sự kiện hoàn đã phát sinh trước ngày chốt; nó không dùng làm ngày cohort trong KPI này.

### 2.3. Dimension khách hàng

| CustomerKey | CustomerName |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |

CustomerKey là duy nhất trong DimCustomer. Tạo relationship active một-nhiều từ DimCustomer[CustomerKey] đến FactOrders[CustomerKey], hướng lọc một chiều.

### 2.4. Bảng FactOrders

| OrderID | OrderDate | CustomerKey | OrderStatus | OrderAmountVND |
|---|---|---|---|---:|
| O001 | 01/11/2026 | C01 | Delivered | 100.000 |
| O002 | 02/11/2026 | C01 | Completed | 200.000 |
| O003 | 03/11/2026 | C02 | Delivered | 150.000 |
| O004 | 04/11/2026 | C02 | Cancelled | 80.000 |
| O005 | 05/11/2026 | C03 | Pending | 50.000 |
| O006 | 06/11/2026 | C03 | Delivered | 120.000 |
| O007 | 07/11/2026 | C01 | Completed | 90.000 |
| O008 | 08/11/2026 | C02 | Delivered | 110.000 |
| O009 | 15/12/2026 | C03 | Delivered | 180.000 |

FactOrders có 9 đơn. OrderID là duy nhất. O004 bị hủy, O005 chưa hoàn tất. O009 đã giao nhưng chưa đủ cửa sổ quan sát 30 ngày tại ngày chốt 31/12/2026.

### 2.5. Bảng FactReturns

| ReturnLineID | OrderID | ReturnDate | ProductID | ReturnAmountVND |
|---|---|---|---|---:|
| R001 | O002 | 10/11/2026 | P01 | 100.000 |
| R002 | O002 | 10/11/2026 | P02 | 100.000 |
| R003 | O003 | 12/11/2026 | P03 | 150.000 |
| R004 | O007 | 15/11/2026 | P04 | 90.000 |
| R005 | O009 | 20/12/2026 | P05 | 180.000 |

Có 5 dòng hoàn nhưng chỉ có 4 OrderID khác nhau: O002, O003, O007 và O009. O002 có hai dòng hoàn nhưng chỉ là một đơn có hoàn.

Trong bộ dữ liệu thực hành, FactReturns chỉ chứa các dòng hoàn đã được chấp thuận/ghi nhận. Nếu nguồn production còn có yêu cầu bị từ chối hoặc đang chờ duyệt, phải lọc đúng ReturnStatus theo định nghĩa KPI trước khi lấy OrderID.

O009 có sự kiện hoàn trước ngày chốt, nhưng đơn chưa hoàn tất cửa sổ quan sát 30 ngày. Vì vậy O009 không thuộc tập đủ điều kiện và không được tính vào tử số hoặc mẫu số.

### 2.6. Tạo DimOrderDate

Trong Power BI Desktop, chọn Modeling → New table:

~~~dax
DimOrderDate =
CALENDAR (
    DATE ( 2026, 11, 1 ),
    DATE ( 2026, 12, 31 )
)
~~~

Tạo relationship active từ DimOrderDate[Date] đến FactOrders[OrderDate]. Đánh dấu DimOrderDate là date table nếu đáp ứng yêu cầu ngày duy nhất và liên tục.

### 2.7. Đối soát cohort bằng tay

Các đơn đủ điều kiện:

| OrderID | Trạng thái | Ngày đặt | Đủ 30 ngày? | Có hoàn? | Đưa vào cohort? |
|---|---|---|---|---|---|
| O001 | Delivered | 01/11 | Có | Không | Có |
| O002 | Completed | 02/11 | Có | Có | Có |
| O003 | Delivered | 03/11 | Có | Có | Có |
| O004 | Cancelled | 04/11 | Có | Không | Không |
| O005 | Pending | 05/11 | Có | Không | Không |
| O006 | Delivered | 06/11 | Có | Không | Có |
| O007 | Completed | 07/11 | Có | Có | Có |
| O008 | Delivered | 08/11 | Có | Không | Có |
| O009 | Delivered | 15/12 | Không | Có | Không |

Vậy:

- Tổng đơn đủ điều kiện: O001, O002, O003, O006, O007, O008 = **6 đơn**.
- Đơn đủ điều kiện có hoàn: O002, O003, O007 = **3 đơn**.
- Tỷ lệ hoàn hàng: 3 / 6 = **50%**.

## 3. Tạo measure đếm đơn đủ điều kiện

### 3.1. Quy tắc eligibility trong DAX

Trong ví dụ cố định:

- Trạng thái hợp lệ: Delivered, Completed.
- Ngày chốt dữ liệu: 31/12/2026.
- Cửa sổ quan sát: 30 ngày.
- Ngày đặt muộn nhất đủ điều kiện: 01/12/2026.

Ta dùng OrderDate <= 01/12/2026. Filter từ DimOrderDate vẫn được giữ, nên nếu report author chọn một khoảng ngày hẹp hơn, cohort tiếp tục bị giới hạn trong khoảng đã chọn.

Trong dữ liệu thực hành, OrderDate có kiểu Date. Nếu nguồn dùng DateTime, hãy dùng ranh giới nửa mở nhỏ hơn 02/12/2026 để bao trọn ngày 01/12; so sánh DateTime với DATE(2026, 12, 1) bằng dấu <= có thể chỉ bao thời điểm đầu ngày.

### 3.2. Measure Eligible Orders

~~~dax
Eligible Orders =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    REMOVEFILTERS ( FactOrders[OrderStatus] ),
    FactOrders[OrderStatus] IN { "Delivered", "Completed" },
    KEEPFILTERS (
        FactOrders[OrderDate] <= DATE ( 2026, 12, 1 )
    )
)
~~~

Giải thích:

- DISTINCTCOUNT đếm OrderID duy nhất ở grain đơn.
- REMOVEFILTERS trên OrderStatus loại bộ lọc trạng thái ngoài nếu có, để quy tắc đủ điều kiện do KPI quy định được áp dụng ổn định.
- Bộ lọc IN chỉ giữ Delivered và Completed.
- Điều kiện OrderDate giới hạn các đơn đã đủ 30 ngày quan sát tại snapshot.

Nếu nghiệp vụ muốn slicer OrderStatus tiếp tục thu hẹp tập đủ điều kiện, có thể thay logic REMOVEFILTERS bằng KEEPFILTERS. Phải thống nhất hành vi này trong định nghĩa KPI và không để người dùng vô tình thay đổi mẫu số.

### 3.3. Kết quả mong đợi

Trong toàn bộ khoảng ngày mẫu:

| Thành phần | Giá trị |
|---|---:|
| Tổng đơn trong FactOrders | 9 |
| Đơn Delivered/Completed | 7 |
| Đơn đủ 30 ngày và đúng trạng thái | **6** |
| Đơn bị loại do Cancelled/Pending | 2 |
| Đơn bị loại do chưa đủ 30 ngày | 1 |

O009 thuộc trạng thái Delivered nhưng ngày đặt 15/12/2026 vượt ngày giới hạn 01/12/2026, nên không được tính.

### 3.4. Vì sao dùng DISTINCTCOUNT?

Ở FactOrders, mỗi OrderID chỉ xuất hiện một lần. DISTINCTCOUNT vẫn thể hiện rõ ý nghĩa KPI và giúp công thức an toàn hơn nếu biểu thức được điều chỉnh hoặc dùng trong một mô hình có join/filter phức tạp.

Không dùng COUNTROWS(FactReturns) để làm mẫu số vì FactReturns có grain dòng hoàn, không phải grain đơn hàng.

## 4. Đếm đơn có hoàn nhưng chỉ trong cohort đủ điều kiện

### 4.1. Vấn đề hướng lọc một chiều

Relationship từ FactOrders sang FactReturns cho phép đơn được chọn lọc các dòng hoàn tương ứng.

Nhưng khi chỉ lọc FactReturns, bộ lọc không tự truyền ngược về FactOrders vì relationship đang là một chiều. Nếu chỉ viết DISTINCTCOUNT(FactOrders[OrderID]) rồi trông chờ FactReturns lọc ngược, kết quả có thể không thay đổi.

Không nên bật bidirectional filter trên toàn mô hình chỉ để giải quyết một measure. Lọc hai chiều có thể tạo đường lọc mơ hồ, ảnh hưởng hiệu năng và thay đổi kết quả của visual khác.

### 4.2. Lấy tập OrderID có bản ghi hoàn

Dùng VALUES để lấy danh sách OrderID duy nhất từ FactReturns. Trong mô hình, bộ lọc ngày đặt hàng và khách hàng đi qua FactOrders đến FactReturns, nên danh sách này chỉ chứa các đơn thuộc phạm vi cohort hiện tại.

Ta cũng bỏ filter OrderStatus ngoài để danh sách ID không bị giới hạn bởi một slicer trạng thái khác với quy tắc eligibility cố định:

~~~dax
CALCULATETABLE (
    VALUES ( FactReturns[OrderID] ),
    REMOVEFILTERS ( FactOrders[OrderStatus] ),
    FactReturns[ReturnDate] < DATE ( 2027, 1, 1 )
)
~~~

Đây là biểu thức bảng được gán vào biến VAR trong measure cuối, không phải một calculated table cần lưu cố định trong model. Nó được đánh giá theo filter context hiện hành.

Nếu FactReturns nguồn còn chứa yêu cầu đang chờ hoặc bị từ chối, thêm điều kiện ReturnStatus = "Approved" vào CALCULATETABLE. Ví dụ trong bài đã giả định bảng FactReturns chỉ còn các dòng hoàn được chấp thuận.

### 4.3. Measure Returned Eligible Orders

~~~dax
Returned Eligible Orders =
VAR ReturnedOrderIDs =
    CALCULATETABLE (
        VALUES ( FactReturns[OrderID] ),
        REMOVEFILTERS ( FactOrders[OrderStatus] ),
        FactReturns[ReturnDate] < DATE ( 2027, 1, 1 )
    )
VAR ReturnedCount =
    CALCULATE (
        [Eligible Orders],
        KEEPFILTERS (
            TREATAS (
                ReturnedOrderIDs,
                FactOrders[OrderID]
            )
        )
    )
RETURN
    COALESCE ( ReturnedCount, 0 )
~~~

Giải thích từng bước:

1. ReturnedOrderIDs lấy OrderID duy nhất có ít nhất một dòng hoàn trước ngày 01/01/2027.
2. Filter theo OrderDate và Customer vẫn giới hạn FactOrders, rồi truyền xuống FactReturns qua relationship một chiều.
3. TREATAS áp danh sách OrderID có hoàn lên FactOrders[OrderID].
4. [Eligible Orders] tiếp tục áp trạng thái Delivered/Completed và điều kiện đủ 30 ngày.
5. KEEPFILTERS giúp danh sách OrderID có hoàn được giao với các bộ lọc hiện có trên FactOrders[OrderID], thay vì ghi đè phạm vi khóa đang chọn.

Vì [Eligible Orders] vẫn áp quy tắc eligibility, O009 có trong danh sách OrderID có hoàn nhưng bị loại do chưa đủ 30 ngày. O004 và O005 bị loại do trạng thái không hợp lệ.

### 4.4. Kết quả mong đợi

| OrderID | Có dòng hoàn? | Đủ điều kiện? | Tính vào tử số? |
|---|---|---|---|
| O001 | Không | Có | Không |
| O002 | Có, 2 dòng | Có | Có, 1 đơn |
| O003 | Có, 1 dòng | Có | Có, 1 đơn |
| O006 | Không | Có | Không |
| O007 | Có, 1 dòng | Có | Có, 1 đơn |
| O008 | Không | Có | Không |
| O009 | Có, 1 dòng | Không đủ 30 ngày | Không |

Returned Eligible Orders = **3 đơn**.

## 5. Tính Return Rate %

### 5.1. Measure cuối cùng

~~~dax
Return Rate % =
DIVIDE (
    [Returned Eligible Orders],
    [Eligible Orders]
)
~~~

Đặt Format của measure là Percentage, thường dùng 1 hoặc 2 chữ số thập phân theo quy ước báo cáo.

Kết quả:

\[
Return\ Rate = \frac{3}{6} = 50\%
\]

### 5.2. Vì sao dùng DIVIDE?

DIVIDE xử lý mẫu số bằng 0 an toàn. Nếu không có đơn đủ điều kiện trong phạm vi ngày hoặc khách hàng đang chọn, measure mặc định trả BLANK.

BLANK giúp phân biệt:
- Có đơn đủ điều kiện nhưng không có đơn nào hoàn: tỷ lệ là 0%.
- Không có đơn đủ điều kiện để tính: không có tỷ lệ, nên trả BLANK.

Measure Returned Eligible Orders dùng COALESCE để biến kết quả đếm BLANK thành 0 khi không có đơn khớp. Vì vậy, khi mẫu số vẫn lớn hơn 0 nhưng không có đơn hoàn, Return Rate hiển thị 0%.

Chỉ dùng alternate result bằng 0 nếu quy ước nghiệp vụ muốn hiển thị 0% khi mẫu số bằng 0. Không tự đổi BLANK thành 0 vì hai trạng thái mang ý nghĩa khác nhau.

### 5.3. Kiểm tra các measure thành phần

Đưa ba measure vào Card:

- Eligible Orders = 6.
- Returned Eligible Orders = 3.
- Return Rate % = 50%.

Đưa OrderID và các cột trạng thái/ngày vào Table visual để xác nhận danh sách sáu đơn đủ điều kiện và ba đơn có hoàn.

## 6. Vì sao tử số và mẫu số phải cùng tập đơn?

### 6.1. Đếm dòng hoàn thay vì đơn có hoàn

FactReturns có 5 dòng hoàn. Nếu lấy COUNTROWS(FactReturns) / Eligible Orders:

\[
5 / 6 = 83,33\%
\]

Đây không phải tỷ lệ đơn có hoàn. O002 có hai dòng hoàn nên bị đếm hai lần; O009 chưa đủ cửa sổ quan sát vẫn bị đưa vào nếu không lọc cohort.

Nếu chỉ đếm dòng hoàn thuộc đơn đủ điều kiện, có 4 dòng:

\[
4 / 6 = 66,67\%
\]

Đó có thể là một chỉ số hoàn theo dòng, nhưng không phải tỷ lệ đơn có hoàn.

### 6.2. Đếm đơn có hoàn nhưng quên maturity

Có 4 OrderID khác nhau trong FactReturns: O002, O003, O007 và O009.

Nếu đếm cả bốn đơn rồi chia cho sáu đơn đủ điều kiện:

\[
4 / 6 = 66,67\%
\]

Tử số đã chứa O009, trong khi mẫu số loại O009 do chưa đủ 30 ngày. Hai tập không cùng cohort.

### 6.3. Dùng mọi đơn làm mẫu số

Nếu đếm ba đơn hoàn đủ điều kiện nhưng chia cho toàn bộ chín đơn:

\[
3 / 9 = 33,33\%
\]

Mẫu số bao gồm đơn Cancelled, Pending và đơn chưa đủ cửa sổ. Tỷ lệ bị kéo xuống và không phản ánh KPI đã định nghĩa.

### 6.4. Bảng so sánh

| Cách tính | Tử số | Mẫu số | Kết quả | Đánh giá |
|---|---:|---:|---:|---|
| Đơn có hoàn đủ điều kiện / đơn đủ điều kiện | 3 | 6 | **50,00%** | Đúng định nghĩa |
| Dòng hoàn / đơn đủ điều kiện | 5 | 6 | 83,33% | Sai grain |
| Dòng hoàn của cohort / đơn đủ điều kiện | 4 | 6 | 66,67% | Là tỷ lệ dòng, không phải tỷ lệ đơn |
| Đơn có hoàn chưa lọc maturity / đơn đủ điều kiện | 4 | 6 | 66,67% | Cohort không đồng nhất |
| Đơn hoàn đủ điều kiện / mọi đơn | 3 | 9 | 33,33% | Mẫu số sai |

Một phép chia có thể trả số hợp lệ về mặt toán học nhưng sai về nghiệp vụ. Hãy kiểm tra grain và cohort trước khi kiểm tra cú pháp DAX.

## 7. Giữ bộ lọc ngày và khách hàng nhất quán

### 7.1. Slicer theo OrderDate

DimOrderDate lọc FactOrders theo OrderDate. Filter đó tiếp tục truyền sang FactReturns thông qua quan hệ FactOrders → FactReturns.

Vì vậy, khi người dùng chọn tháng 11/2026:
- Eligible Orders chỉ đếm đơn đủ điều kiện có OrderDate trong tháng 11.
- ReturnedOrderIDs chỉ lấy các OrderID có dòng hoàn thuộc những đơn trong phạm vi ngày đặt đó.
- Returned Eligible Orders giao tập có hoàn với cùng điều kiện eligibility.

Không dùng ReturnDate làm ngày cohort cho một measure được đặt tên là tỷ lệ hoàn của đơn đặt trong kỳ.

### 7.2. Slicer theo khách hàng

DimCustomer lọc FactOrders, sau đó lọc FactReturns. Hai measure tử số và mẫu số cùng chịu bộ lọc khách hàng.

Ví dụ nếu chọn C01:
- Đơn đủ điều kiện: O001, O002, O007 = 3.
- Đơn đủ điều kiện có hoàn: O002, O007 = 2.
- Return Rate = 2 / 3 = 66,67%.

Nếu chọn C02:
- Đơn đủ điều kiện: O003, O008 = 2.
- Đơn đủ điều kiện có hoàn: O003 = 1.
- Return Rate = 1 / 2 = 50%.

Nếu chọn C03:
- Đơn đủ điều kiện: O006 = 1.
- Không có đơn đủ điều kiện nào có hoàn.
- Return Rate = 0 / 1 = 0%.

Nếu chọn khoảng ngày 15/12 đến 31/12, O009 chưa trưởng thành nên không có đơn đủ điều kiện; khi đó mẫu số bằng 0 và Return Rate trả BLANK.

### 7.3. Slicer theo ReturnDate là một câu hỏi khác

Nếu tạo DimReturnDate liên kết với FactReturns[ReturnDate] và dùng slicer ngày hoàn, slicer đó sẽ giới hạn sự kiện hoàn. Khi đó tử số có thể chỉ đếm đơn có hoàn trong khoảng ReturnDate được chọn, còn mẫu số vẫn là cohort theo OrderDate.

Đây có thể là một chỉ số hợp lệ, nhưng phải đặt tên rõ, ví dụ “Tỷ lệ đơn trong cohort có hoàn được ghi nhận trong kỳ”. Nó không đồng nghĩa với tỷ lệ hoàn trọn vòng đời của cohort.

Với Return Rate theo cohort trong bài:
- Dùng DimOrderDate để chọn kỳ đặt hàng.
- Xác định ngày chốt dữ liệu.
- Đếm mọi sự kiện hoàn đã ghi nhận đến ngày chốt.
- Không để slicer ReturnDate âm thầm cắt bớt tử số.

Nếu cần phân tích theo ngày hoàn, hãy tạo measure riêng và tài liệu hóa mẫu số.

## 8. Cửa sổ hoàn hàng và cohort chưa trưởng thành

### 8.1. Vì sao cần loại đơn chưa đủ thời gian?

Đơn mới giao hôm qua chưa có đủ thời gian để khách hàng yêu cầu hoàn. Nếu đưa vào mẫu số ngay, tỷ lệ hoàn hàng của kỳ gần nhất thường thấp giả tạo so với các kỳ cũ.

Đây là hiện tượng cohort chưa trưởng thành. Tỷ lệ hoàn hàng cần một thời gian quan sát thống nhất, ví dụ 14, 30 hoặc 60 ngày theo chính sách đổi trả.

### 8.2. Chọn cửa sổ theo chính sách thực tế

Cửa sổ 30 ngày trong bài là giả định thực hành. Doanh nghiệp phải xác định dựa trên:
- Chính sách đổi trả.
- Loại sản phẩm.
- Thời điểm bắt đầu tính cửa sổ: đặt, thanh toán hay giao thành công.
- Ngày chốt dữ liệu và độ trễ cập nhật sự kiện hoàn.
- Ngoại lệ được phê duyệt.

Nếu chính sách bắt đầu tính từ ngày giao hàng, cần dùng DeliveredDate thay cho OrderDate trong điều kiện maturity.

### 8.3. Dùng ngày chốt được quản trị

Trong bài, snapshot là 31/12/2026. Với production, nên lưu AsOfDate trong bảng điều khiển dữ liệu hoặc tham số ETL, thay vì gắn cứng ngày vào measure.

Một mẫu measure có thể lấy ngày chốt từ bảng snapshot có một giá trị đang được chọn:

~~~dax
Data As Of Date =
MAX ( DataSnapshot[AsOfDate] )
~~~

DataSnapshot là bảng điều khiển ví dụ cho môi trường production, không nằm trong bốn bảng dữ liệu thực hành ở mục 2.

Khi dùng measure này trong điều kiện CALCULATE, cần kiểm tra kiểu Date, tính duy nhất và việc filter snapshot không bị ảnh hưởng ngoài ý muốn. Nếu bảng snapshot có nhiều dòng theo hệ thống hoặc batch, cần chọn đúng batch hoàn tất.

### 8.4. Khi cửa sổ thay đổi

Nếu chính sách đổi từ 30 ngày thành 45 ngày, phải cập nhật:
- Ngày giới hạn maturity.
- Measure eligibility.
- Tài liệu định nghĩa KPI.
- Các báo cáo lịch sử nếu cần tính lại theo cùng chính sách hay theo chính sách từng thời kỳ.

Không thay số ngày trong DAX mà không ghi lại thời điểm hiệu lực và ảnh hưởng tới so sánh giữa các kỳ.

## 9. Biến thể khi mô hình đã có cờ IsReturned ở FactOrders

Nếu ETL đã tạo một cột IsReturned ở grain đơn hàng, mỗi OrderID chỉ có một giá trị TRUE/FALSE cho biết đơn có ít nhất một dòng hoàn đến ngày chốt, có thể viết measure đơn giản hơn:

~~~dax
Returned Eligible Orders - Flag =
CALCULATE (
    [Eligible Orders],
    FactOrders[IsReturned] = TRUE ()
)
~~~

Measure này chỉ đáng tin khi:
- IsReturned được tính ở grain OrderID.
- Cờ phản ánh đúng ngày chốt dữ liệu.
- Cờ không đánh dấu TRUE chỉ vì có một yêu cầu chưa được chấp thuận nếu định nghĩa KPI chỉ tính hoàn được duyệt.
- FactOrders vẫn có một dòng mỗi OrderID.
- Cùng quy tắc eligibility được dùng trong [Eligible Orders].

Không tạo cờ ở grain dòng sản phẩm rồi cộng TRUE nếu mục tiêu là số đơn. Nếu có nhiều dòng sản phẩm, một đơn có thể bị đếm nhiều lần.

### 9.1. So sánh hai cách

| Cách | Phù hợp khi | Điểm cần kiểm |
|---|---|---|
| FactReturns + TREATAS | Cần chi tiết sự kiện/dòng hoàn, không có cờ đơn chuẩn | Relationship, distinct OrderID, ngày chốt |
| IsReturned ở FactOrders | ETL đã chuẩn hóa cờ ở grain đơn | Logic tạo cờ và thời điểm cập nhật |

Nếu cần phân tích cả tỷ lệ đơn có hoàn và số lượng/giá trị hoàn, giữ FactReturns vẫn cần thiết dù có cờ IsReturned.

## 10. Biến thể KPI: đơn, dòng, số lượng và giá trị

### 10.1. Tỷ lệ đơn có hoàn

\[
\frac{\text{Distinct eligible OrderID có hoàn}}
{\text{Distinct eligible OrderID}}
\]

Một đơn có nhiều dòng hoàn chỉ tính một lần.

### 10.2. Tỷ lệ dòng có hoàn

\[
\frac{\text{Số dòng đơn đủ điều kiện có hoàn}}
{\text{Tổng số dòng đơn đủ điều kiện}}
\]

Cần có grain dòng đơn hàng và định nghĩa một dòng được xem là đã hoàn.

### 10.3. Tỷ lệ số lượng hoàn

\[
\frac{\text{Tổng ReturnQty trong cohort}}
{\text{Tổng SoldQty trong cohort}}
\]

Phải kiểm tra đơn vị đo và không để số lượng hoàn vượt số lượng bán nếu không có nghiệp vụ hoàn nhiều lần được xử lý đúng.

### 10.4. Tỷ lệ giá trị hoàn

\[
\frac{\text{Giá trị hoàn được chấp thuận}}
{\text{Doanh thu đủ điều kiện của cùng cohort}}
\]

Cần thống nhất gross/net, thuế, phí vận chuyển, chiết khấu và thời điểm ghi nhận. Không lấy ReturnAmount chia cho số đơn.

Các tỷ lệ này trả lời các câu hỏi khác nhau. Không dùng chung tên Return Rate cho tất cả.

## 11. Kiểm thử và đối soát measure

### 11.1. Kiểm danh sách đơn đủ điều kiện

Tạo Table visual hoặc truy vấn DAX liệt kê:
- OrderID.
- OrderDate.
- OrderStatus.
- Có đủ cửa sổ 30 ngày không.
- Có dòng hoàn không.

Đối chiếu sáu OrderID đủ điều kiện: O001, O002, O003, O006, O007, O008.

### 11.2. Kiểm tập đơn có hoàn

Kiểm danh sách đơn đủ điều kiện có hoàn:
- O002.
- O003.
- O007.

O002 có hai ReturnLineID nhưng phải chỉ xuất hiện một lần ở danh sách OrderID.

O009 có hoàn nhưng không đủ cửa sổ, nên không xuất hiện trong tử số.

### 11.3. Kiểm các trường hợp biên

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không có đơn đủ điều kiện | Return Rate = BLANK |
| Có đơn đủ điều kiện, không có hoàn | Return Rate = 0% |
| Một đơn có nhiều dòng hoàn | Tử số tăng 1 đơn |
| Đơn Cancelled có bản ghi điều chỉnh | Không thuộc cohort theo định nghĩa |
| Đơn mới chưa đủ 30 ngày | Không vào tử số/mẫu số |
| Chọn một khách hàng | Tử số và mẫu số cùng chịu filter khách hàng |
| Chọn kỳ đặt hàng khác | Cả hai measure đổi theo cùng OrderDate cohort |

### 11.4. Đối chiếu số tổng

Với toàn bộ mẫu:

| Measure | Giá trị |
|---|---:|
| Eligible Orders | **6** |
| Returned Eligible Orders | **3** |
| Return Rate % | **50,00%** |
| Return lines thuộc đơn đủ điều kiện | **4** |
| Return lines toàn bộ FactReturns | **5** |

Không so sánh Return Rate với Return lines / Eligible Orders vì hai chỉ tiêu có grain khác nhau.

### 11.5. Kiểm tra khi có filter

Thử lần lượt:
- Không chọn filter khách hàng.
- Chỉ chọn C01.
- Chỉ chọn C02.
- Chỉ chọn C03.
- Chọn tháng 11.
- Chọn tháng 12.
- Chọn ngày 15/12 đến 31/12.

Với ngày 15/12 đến 31/12, O009 chưa trưởng thành; Eligible Orders bằng 0 và Return Rate trả BLANK.

## 12. Hiệu năng và khả năng bảo trì

### 12.1. Giữ grain đúng

VALUES(FactReturns[OrderID]) tạo danh sách OrderID duy nhất trước khi TREATAS. Điều này giúp tử số đếm đơn, không đếm số dòng hoàn.

Không cần tạo bảng hai chiều hoặc bật bidirectional chỉ để lấy danh sách đơn có hoàn.

### 12.2. Tránh iterator trên toàn bộ dòng hoàn nếu không cần

Có thể viết SUMX qua từng ReturnLineID, nhưng nếu KPI là số đơn có hoàn, đó là grain sai. Dùng tập OrderID duy nhất rồi áp lên FactOrders thường rõ nghĩa hơn.

### 12.3. Kiểm tra relationship và cardinality

- FactOrders[OrderID] phải duy nhất.
- FactReturns có thể lặp OrderID.
- Relationship phải là 1:* từ FactOrders sang FactReturns.
- DimOrderDate và DimCustomer phải lọc FactOrders đúng hướng.
- Không có khóa hoàn trỏ tới đơn không tồn tại nếu dữ liệu được kỳ vọng đã đối soát.

Nếu có bản ghi hoàn không có OrderID hợp lệ, đưa vào bảng ngoại lệ thay vì để chúng biến mất khỏi KPI mà không có dấu vết.

### 12.4. Theo dõi snapshot và lịch sử

Tỷ lệ cohort có thể thay đổi khi sự kiện hoàn được ghi nhận muộn. Nếu báo cáo cần tái hiện con số đã công bố tại từng thời điểm, phải lưu snapshot hoặc batch kết quả theo AsOfDate.

Một measure tính lại trên dữ liệu hiện tại có thể cho kết quả lịch sử khác với báo cáo đã phát hành trước đó. Đây là khác biệt giữa số liệu hiện tại của cohort và số liệu snapshot tại thời điểm báo cáo.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đếm dòng FactReturns thay vì OrderID | Đơn nhiều dòng hoàn bị đếm nhiều lần | VALUES/ DISTINCTCOUNT theo OrderID |
| Mẫu số gồm mọi đơn | Đơn hủy và pending làm lệch tỷ lệ | Định nghĩa trạng thái đủ điều kiện |
| Tử số không lọc trạng thái | Đơn không đủ điều kiện có thể vào numerator | Áp cùng eligibility measure cho tử số |
| Không loại cohort chưa trưởng thành | Đơn mới làm tỷ lệ thấp giả tạo | Dùng cửa sổ quan sát và snapshot |
| Dùng OrderDate cho mẫu số, ReturnDate cho tử số mà không giải thích | Hai tập thời gian khác nhau | Đặt tên KPI theo cohort hoặc theo sự kiện |
| Kỳ vọng FactReturns lọc ngược FactOrders | Numerator không bị lọc đúng | Dùng TREATAS hoặc mô hình bridge có chủ đích |
| Bật bidirectional để chữa một measure | Có thể tạo đường lọc mơ hồ | Giữ single direction và truyền tập khóa tường minh |
| Dùng COUNTROWS trên FactOrders sau join nhiều dòng | Đơn có nhiều return line bị nhân | DISTINCTCOUNT OrderID |
| Chia cho 0 bằng phép chia trực tiếp | Lỗi hoặc kết quả không kiểm soát | Dùng DIVIDE |
| Thay BLANK bằng 0 không có quy ước | Nhầm không có cohort với không có hoàn | Quy định rõ cách hiển thị |
| Dùng TODAY() làm ngày chốt trong khi ETL chưa hoàn tất | Kết quả thay đổi theo thời điểm chạy | Dùng AsOfDate được quản trị |
| Không định nghĩa ReturnStatus | Yêu cầu hoàn và hoàn được duyệt bị trộn | Xác định sự kiện nào được tính là hoàn |
| Không lưu snapshot lịch sử | Số công bố cũ thay đổi khi dữ liệu đến muộn | Lưu snapshot theo AsOfDate/BatchID |
| Đặt tên chung Return Rate cho nhiều grain | Người dùng so sánh sai KPI | Ghi rõ order, line, unit hoặc value |

## 14. Bài tập thực hành

Dùng FactOrders và FactReturns ở mục 2. Giữ relationship active một chiều từ DimOrderDate đến FactOrders, DimCustomer đến FactOrders và FactOrders đến FactReturns.

Ngày chốt là 31/12/2026; cửa sổ quan sát là 30 ngày. Trạng thái đủ điều kiện là Delivered và Completed. Tỷ lệ được tính theo đơn hàng, không theo dòng hoàn.

**Câu 1.** Viết định nghĩa bằng lời cho tử số, mẫu số và Return Rate %.

**Câu 2.** Liệt kê các OrderID thuộc tập đủ điều kiện. Vì sao O004, O005 và O009 bị loại?

**Câu 3.** Viết measure Eligible Orders bằng DISTINCTCOUNT và áp trạng thái cùng điều kiện maturity.

**Câu 4.** Viết measure Returned Eligible Orders dùng CALCULATETABLE, VALUES và TREATAS.

**Câu 5.** Viết measure Return Rate % bằng DIVIDE. Giải thích kết quả khi mẫu số bằng 0.

**Câu 6.** Vì sao O002 có hai ReturnLineID nhưng chỉ đóng góp một đơn vào tử số?

**Câu 7.** Tính tỷ lệ nếu dùng số dòng hoàn toàn bộ chia cho số đơn đủ điều kiện. Vì sao đó không phải tỷ lệ hoàn theo đơn?

**Câu 8.** Nếu bỏ điều kiện maturity, O009 ảnh hưởng tử số và mẫu số ra sao?

**Câu 9.** Nếu người dùng lọc theo C01, tính Eligible Orders, Returned Eligible Orders và Return Rate.

**Câu 10.** Phân biệt cohort theo OrderDate với chỉ tiêu đếm sự kiện theo ReturnDate.

**Câu 11.** Khi nào có thể dùng cột IsReturned ở FactOrders thay cho FactReturns và TREATAS?

**Câu 12.** Đề xuất kiểm thử cho các trường hợp không có đơn đủ điều kiện, không có hoàn, hoàn nhiều dòng và dữ liệu hoàn đến muộn.

**Câu 13.** Nêu các metadata cần lưu để có thể tái hiện tỷ lệ hoàn đã công bố tại một ngày chốt trước đây.

### Gợi ý tự đối chiếu

1. Mẫu số là số OrderID có trạng thái Delivered/Completed và đã đủ 30 ngày quan sát trong phạm vi OrderDate/Customer đang chọn. Tử số là tập con của mẫu số có ít nhất một return record trước ngày chốt. Return Rate = tử số / mẫu số.
2. O001, O002, O003, O006, O007, O008. O004 Cancelled; O005 Pending; O009 chưa đủ 30 ngày tại 31/12/2026.
3. DISTINCTCOUNT(FactOrders[OrderID]) với filter trạng thái và OrderDate <= 01/12/2026; loại filter trạng thái ngoài nếu quy tắc KPI cố định.
4. Lấy VALUES(FactReturns[OrderID]) trong context hiện tại, bỏ filter OrderStatus ngoài và giới hạn ReturnDate trước 01/01/2027; dùng TREATAS để áp tập ID lên FactOrders[OrderID], rồi gọi [Eligible Orders].
5. DIVIDE([Returned Eligible Orders], [Eligible Orders]); nếu mẫu số bằng 0, mặc định trả BLANK.
6. Vì grain KPI là OrderID; VALUES loại trùng O002 trước khi TREATAS.
7. 5 / 6 = 83,33%, nhưng đây là dòng hoàn chia đơn, không phải đơn có hoàn chia đơn đủ điều kiện.
8. O009 sẽ được tính vào cả tập đơn có hoàn nếu không áp maturity. Khi mẫu số vẫn loại O009, hai tập không còn đồng nhất; nếu bỏ maturity ở cả hai thì KPI thay đổi định nghĩa và có thể thấp giả tạo do đơn chưa đủ thời gian quan sát.
9. C01 có O001, O002, O007 là 3 đơn đủ điều kiện; O002 và O007 có hoàn là 2; tỷ lệ 66,67%.
10. OrderDate xác định cohort đơn được đặt trong kỳ; ReturnDate xác định thời điểm sự kiện hoàn được ghi nhận. Hai phân tích trả lời câu hỏi khác nhau.
11. Khi ETL tạo IsReturned chính xác ở grain OrderID, theo đúng định nghĩa trạng thái hoàn và ngày chốt; không dùng cờ ở grain dòng.
12. Mẫu số 0 → BLANK; có đơn không hoàn → 0%; O002 nhiều dòng → đếm một đơn; sự kiện đến muộn → snapshot hoặc batch lịch sử phải được lưu.
13. AsOfDate, BatchID, định nghĩa eligibility, cửa sổ hoàn hàng, phiên bản chính sách, thời điểm ETL hoàn tất và kết quả cohort đã công bố.

### Checklist nghiệm thu tỷ lệ hoàn hàng theo cohort

- [ ] Đã xác định KPI là tỷ lệ theo đơn, dòng, số lượng hay giá trị.
- [ ] FactOrders có grain một dòng mỗi OrderID và khóa duy nhất.
- [ ] FactReturns có grain được mô tả rõ và có OrderID liên kết.
- [ ] Relationship từ FactOrders sang FactReturns active, đúng cardinality và hướng lọc.
- [ ] DimOrderDate lọc theo OrderDate của cohort.
- [ ] Trạng thái đủ điều kiện được xác nhận với chủ nghiệp vụ.
- [ ] Cửa sổ quan sát hoàn hàng và ngày chốt được xác định.
- [ ] Đơn chưa trưởng thành bị loại khỏi cả tử số và mẫu số.
- [ ] Tử số đếm OrderID duy nhất có ít nhất một return record hợp lệ.
- [ ] TREATAS truyền tập OrderID có hoàn về FactOrders khi cần.
- [ ] Filter ngày và khách hàng tác động nhất quán lên hai measure.
- [ ] Slicer ReturnDate không âm thầm thay đổi ý nghĩa cohort KPI.
- [ ] DIVIDE xử lý mẫu số bằng 0 theo quy ước.
- [ ] Đã kiểm đơn nhiều dòng hoàn, đơn hủy, pending và đơn chưa đủ cửa sổ.
- [ ] Đã đối soát danh sách OrderID, số đơn và tỷ lệ với nguồn.
- [ ] Có AsOfDate/BatchID để tái hiện kết quả lịch sử khi cần.
- [ ] Tên measure và mô tả nêu rõ grain, cohort và cửa sổ quan sát.

**Ghi nhớ:** Tỷ lệ hoàn hàng theo đơn phải lấy số OrderID đủ điều kiện có ít nhất một lần hoàn chia cho chính tổng OrderID đủ điều kiện. Đếm distinct OrderID để không nhân đơn nhiều dòng hoàn; dùng cùng điều kiện trạng thái, ngày đặt và maturity ở cả tử số lẫn mẫu số. TREATAS giúp áp tập đơn có hoàn về bảng đơn mà không cần bật lọc hai chiều cho toàn mô hình. Ghi rõ ngày chốt và cửa sổ quan sát để KPI có thể giải thích và tái lập.
