# Kiểm tra mức chi tiết khi ghép đơn hàng với nhiều dòng hoàn tiền

## 1. Vấn đề mức chi tiết khi kết hợp dữ liệu

Một bảng đơn hàng thường có một dòng cho mỗi đơn hàng. Một bảng hoàn tiền có thể có nhiều dòng cho cùng một đơn vì khách hàng được hoàn nhiều lần, mỗi lần cho một phần hàng hoặc một phần giá trị. Khi ghép trực tiếp hai bảng ở cấp dòng, thông tin đơn hàng có thể bị lặp lại theo số dòng hoàn tiền.

Ví dụ, đơn O-1001 có giá trị 1.000.000 VND và hai lần hoàn tiền. Sau khi join, giá trị đơn hàng xuất hiện hai lần. Nếu cộng cột Order Amount trên bảng đã join, báo cáo ghi nhận 2.000.000 VND cho đơn đó, dù giá trị đơn thực tế chỉ là 1.000.000 VND. Đây là hiện tượng **fanout** (nhân bản dòng do quan hệ một-nhiều).

Trong **BUSINESS_INTELLIGENCE**, lập mô hình dữ liệu cần bắt đầu từ định nghĩa chỉ số và mức chi tiết của từng bảng. Bài học thuộc chương **Tableau và mô hình dữ liệu**, tập trung kiểm tra mức chi tiết khi ghép đơn hàng với nhiều dòng hoàn tiền, nhận diện fanout và chọn cách mô hình hóa để tổng doanh thu, tổng hoàn tiền và doanh thu sau hoàn tiền không bị sai.

Sau bài học, người học có thể:

1. Xác định grain (mức chi tiết) và khóa của bảng Orders và Refunds.
2. Giải thích vì sao một đơn hàng có nhiều dòng hoàn tiền làm lặp Order Amount khi physical join.
3. Phân biệt relationship ở logical layer với join ở physical layer trong Tableau.
4. Kiểm tra cardinality và referential integrity theo dữ liệu thực tế.
5. Đối chiếu số dòng, số đơn, tổng tiền đơn hàng và tổng tiền hoàn.
6. Chọn relationship hoặc tổng hợp bảng con về cùng grain trước khi join.
7. Phát hiện lỗi khi dùng COUNT, COUNTD và SUM trên dữ liệu đã nhân bản.
8. Lập bộ kiểm tra trước khi phát hành dashboard.

## 2. Xác định mức chi tiết và khóa của hai bảng

Tình huống: nhóm BI cần báo cáo giá trị đơn hàng, số tiền hoàn và doanh thu sau hoàn tiền. Một đơn hàng có thể có không, một hoặc nhiều lần hoàn tiền.

### 2.1. Bảng Orders

Mỗi dòng của Orders đại diện cho **một đơn hàng**. OrderID là khóa duy nhất.

```csv
OrderID,OrderDate,RegionCode,OrderAmountVND
O-1001,2026-01-03,BAC,1000000
O-1002,2026-01-04,NAM,800000
O-1003,2026-01-05,BAC,500000
O-1004,2026-01-06,TRUNG,1200000
O-1005,2026-01-07,NAM,700000
```

### 2.2. Bảng Refunds

Mỗi dòng của Refunds đại diện cho **một lần hoàn tiền**. RefundID là khóa duy nhất; OrderID là khóa tham chiếu tới đơn hàng.

```csv
RefundID,OrderID,RefundDate,RefundAmountVND
RF-01,O-1001,2026-01-10,100000
RF-02,O-1001,2026-01-12,50000
RF-03,O-1002,2026-01-13,200000
RF-04,O-1002,2026-01-15,100000
RF-05,O-1004,2026-01-20,300000
RF-06,O-1004,2026-01-22,100000
RF-07,O-1004,2026-01-25,50000
```

Hai đơn O-1003 và O-1005 chưa có dòng hoàn tiền. Ba đơn O-1001, O-1002 và O-1004 có nhiều lần hoàn tiền.

### 2.3. Định nghĩa grain

| Bảng | Grain | Khóa duy nhất | Khóa liên kết |
| --- | --- | --- | --- |
| Orders | Một dòng / đơn hàng | OrderID | — |
| Refunds | Một dòng / lần hoàn tiền | RefundID | OrderID |

Không thể coi OrderID là khóa duy nhất của Refunds vì một OrderID có thể xuất hiện nhiều lần. Đây là đặc điểm nghiệp vụ hợp lệ, không phải dữ liệu trùng cần xóa.

## 3. Tính số kiểm soát trước khi mô hình hóa

Tính riêng từng bảng trước khi kết hợp:

| Chỉ tiêu | Cách tính | Kết quả |
| --- | --- | ---: |
| Số đơn hàng | Đếm OrderID duy nhất trong Orders | 5 |
| Tổng giá trị đơn | Cộng OrderAmountVND trong Orders | 4.200.000 |
| Số lần hoàn tiền | Đếm RefundID duy nhất trong Refunds | 7 |
| Tổng tiền hoàn | Cộng RefundAmountVND trong Refunds | 900.000 |
| Doanh thu sau hoàn | 4.200.000 − 900.000 | **3.300.000** |

### 3.1. Đối chiếu theo vùng

| Vùng | Giá trị đơn hàng | Tiền hoàn | Sau hoàn |
| --- | ---: | ---: | ---: |
| BAC | 1.500.000 | 150.000 | 1.350.000 |
| NAM | 1.500.000 | 300.000 | 1.200.000 |
| TRUNG | 1.200.000 | 450.000 | 750.000 |
| **Tổng** | **4.200.000** | **900.000** | **3.300.000** |

Đây là số kiểm soát độc lập của hai bảng nguồn. Mọi cách mô hình hóa phải trả về cùng kết quả khi không có bộ lọc bổ sung.

## 4. Vì sao physical join có thể làm sai tổng?

Physical join kết hợp các dòng của hai bảng ở cấp dòng. Khi một đơn có nhiều lần hoàn, cột từ Orders được lặp lại trên mỗi dòng Refunds tương ứng.

### 4.1. Minh họa một phần kết quả join

Với LEFT JOIN Orders sang Refunds, phần dữ liệu sau join có dạng:

| OrderID | OrderAmountVND | RefundID | RefundAmountVND |
| --- | ---: | --- | ---: |
| O-1001 | 1.000.000 | RF-01 | 100.000 |
| O-1001 | 1.000.000 | RF-02 | 50.000 |
| O-1002 | 800.000 | RF-03 | 200.000 |
| O-1002 | 800.000 | RF-04 | 100.000 |
| O-1003 | 500.000 | NULL | NULL |
| O-1004 | 1.200.000 | RF-05 | 300.000 |
| O-1004 | 1.200.000 | RF-06 | 100.000 |
| O-1004 | 1.200.000 | RF-07 | 50.000 |
| O-1005 | 700.000 | NULL | NULL |

O-1001 xuất hiện hai dòng, O-1002 xuất hiện hai dòng và O-1004 xuất hiện ba dòng. Vì thế:

- SUM(OrderAmountVND) sau LEFT JOIN = **8.400.000 VND**, cao hơn tổng đúng 4.200.000 VND.
- SUM(RefundAmountVND) vẫn bằng **900.000 VND** vì mỗi dòng hoàn xuất hiện một lần.
- COUNT(OrderID) = 9 dòng sau join, không phải 5 đơn hàng.
- COUNTD(OrderID) = 5 đơn hàng, nhưng COUNTD không sửa được tổng OrderAmount bị nhân bản.

Nếu dùng INNER JOIN, hai đơn chưa có hoàn tiền O-1003 và O-1005 bị loại khỏi kết quả. Khi đó chỉ còn 7 dòng và SUM(OrderAmountVND) = **7.200.000 VND**. INNER JOIN vừa làm mất đơn không hoàn, vừa nhân bản giá trị của các đơn có nhiều lần hoàn.

### 4.2. Vì sao doanh thu sau hoàn cũng sai?

Nếu tính trên bảng LEFT JOIN:

```text
SUM(OrderAmountVND) - SUM(RefundAmountVND)
= 8.400.000 - 900.000
= 7.500.000 VND
```

Kết quả đúng phải là 3.300.000 VND. Sai lệch xuất phát từ việc cộng OrderAmount ở grain dòng hoàn tiền thay vì grain đơn hàng.

## 5. Cách mô hình hóa ưu tiên: relationship trong logical layer

Trong Tableau, logical layer cho phép tạo relationship giữa các bảng mà vẫn giữ chúng thành các bảng logic riêng. Tableau sử dụng mức chi tiết của từng bảng và lựa chọn truy vấn phù hợp theo các trường được dùng trong view.

### 5.1. Tạo relationship

1. Kết nối tới nguồn dữ liệu chứa hai bảng Orders và Refunds.
2. Trong Data Source page, kéo bảng Orders lên logical canvas.
3. Kéo bảng Refunds vào canvas và đặt cạnh Orders để tạo relationship line.
4. Chọn relationship line, mở **Edit Relationship**.
5. Ghép trường Orders.OrderID với Refunds.OrderID.
6. Đặt cardinality là **One** ở phía Orders và **Many** ở phía Refunds nếu dữ liệu đã được kiểm tra đúng như vậy.
7. Đặt referential integrity là **Some records match**, vì O-1003 và O-1005 không có dòng Refunds.

Hai bảng vẫn là hai logical table riêng. Không mở physical layer để join trực tiếp hai bảng thô nếu mục tiêu là giữ grain đơn hàng và grain hoàn tiền độc lập.

### 5.2. Cardinality và referential integrity

| Thiết lập | Ý nghĩa trong bài |
| --- | --- |
| Orders: One | Mỗi OrderID chỉ xuất hiện một lần trong Orders |
| Refunds: Many | Một OrderID có thể xuất hiện nhiều lần trong Refunds |
| Some records match | Có đơn hàng không có bản ghi hoàn tiền |

Chỉ chọn One/Many khi đã xác minh dữ liệu. Nếu Orders có OrderID trùng, giả định One không còn đúng. Nếu chọn All records match trong khi có đơn không hoàn, Tableau có thể tối ưu truy vấn dựa trên một giả định sai và làm mất dữ liệu hoặc trả kết quả không như mong đợi.

Relationship không phải là một phép join vật lý được thực thi cố định cho mọi view. Tableau có thể tạo truy vấn phù hợp với các trường được sử dụng và tổng hợp từng logical table ở grain thích hợp trước khi kết hợp kết quả. Vì vậy, khi chỉ xem doanh thu đơn hàng, bảng Refunds không nhất thiết phải làm nhân bản Order Amount.

### 5.3. Tạo các measure

Trong worksheet, tạo calculated fields:

```tableau
Gross Orders
SUM([OrderAmountVND])
```

```tableau
Total Refunds
ZN(SUM([RefundAmountVND]))
```

```tableau
Net Sales After Refund
[Gross Orders] - [Total Refunds]
```

```tableau
Order Count
COUNTD([OrderID])
```

```tableau
Refund Count
COUNTD([RefundID])
```

Đưa các measure vào Text trên một worksheet để kiểm tra:

| Measure | Kết quả mong đợi |
| --- | ---: |
| Gross Orders | 4.200.000 |
| Total Refunds | 900.000 |
| Net Sales After Refund | 3.300.000 |
| Order Count | 5 |
| Refund Count | 7 |

Khi dùng relationship đúng, các measure phải giữ được kết quả theo grain riêng. Hãy thử thêm RegionCode từ Orders vào Rows và xác nhận tổng theo vùng như phần 3.1.

## 6. Cách thay thế: tổng hợp Refunds về grain đơn hàng trước khi join

Nếu hệ thống cần một bảng phẳng để xuất dữ liệu hoặc dùng trong công cụ không hỗ trợ relationship theo cách mong muốn, hãy tổng hợp bảng Refunds về một dòng cho mỗi OrderID trước khi join.

### 6.1. Tổng hợp hoàn tiền

Bảng RefundByOrder có grain một dòng cho mỗi đơn hàng có hoàn tiền:

```sql
SELECT
    OrderID,
    SUM(RefundAmountVND) AS TotalRefundVND,
    COUNT(DISTINCT RefundID) AS RefundCount
FROM Refunds
GROUP BY OrderID;
```

Kết quả:

| OrderID | TotalRefundVND | RefundCount |
| --- | ---: | ---: |
| O-1001 | 150.000 | 2 |
| O-1002 | 300.000 | 2 |
| O-1004 | 450.000 | 3 |

### 6.2. LEFT JOIN sau khi đã tổng hợp

```sql
WITH RefundByOrder AS (
    SELECT
        OrderID,
        SUM(RefundAmountVND) AS TotalRefundVND,
        COUNT(DISTINCT RefundID) AS RefundCount
    FROM Refunds
    GROUP BY OrderID
)
SELECT
    o.OrderID,
    o.OrderDate,
    o.RegionCode,
    o.OrderAmountVND,
    COALESCE(r.TotalRefundVND, 0) AS TotalRefundVND,
    COALESCE(r.RefundCount, 0) AS RefundCount,
    o.OrderAmountVND
        - COALESCE(r.TotalRefundVND, 0) AS NetSalesVND
FROM Orders AS o
LEFT JOIN RefundByOrder AS r
    ON o.OrderID = r.OrderID;
```

Sau khi tổng hợp, RefundByOrder có tối đa một dòng cho mỗi OrderID. LEFT JOIN giữ lại cả đơn không có hoàn tiền và không nhân bản OrderAmount.

Kết quả cuối:

| OrderID | OrderAmountVND | TotalRefundVND | NetSalesVND |
| --- | ---: | ---: | ---: |
| O-1001 | 1.000.000 | 150.000 | 850.000 |
| O-1002 | 800.000 | 300.000 | 500.000 |
| O-1003 | 500.000 | 0 | 500.000 |
| O-1004 | 1.200.000 | 450.000 | 750.000 |
| O-1005 | 700.000 | 0 | 700.000 |
| **Tổng** | **4.200.000** | **900.000** | **3.300.000** |

## 7. Chọn cách làm theo mục tiêu báo cáo

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Phân tích đơn hàng và hoàn tiền ở hai grain khác nhau trong Tableau | Relationship ở logical layer |
| Cần bảng phẳng một dòng/đơn để trao đổi hoặc xuất | Aggregate Refunds theo OrderID rồi LEFT JOIN |
| Cần xem từng lần hoàn tiền | Dùng Refunds ở grain RefundID; không cộng OrderAmount trực tiếp theo dòng hoàn |
| Cần phân tích từng đơn cùng chi tiết từng lần hoàn | Dùng relationship hoặc thiết kế drill-through riêng cho bảng Refunds |

Không dùng physical join trực tiếp chỉ vì thao tác kéo thả có vẻ nhanh hơn. Trước khi chọn cách làm, hãy hỏi: mỗi bảng có grain nào, khóa nào là duy nhất, và measure nào sẽ bị lặp nếu số dòng hai bảng không tương ứng một-một?

## 8. Kiểm tra mức chi tiết trong Tableau

### 8.1. Kiểm tra từng bảng riêng

Tạo worksheet kiểm tra Orders:

- Đưa OrderID vào Rows.
- Đưa OrderAmountVND vào Text dưới dạng SUM.
- Xác nhận có 5 OrderID duy nhất và tổng 4.200.000 VND.

Tạo worksheet kiểm tra Refunds:

- Đưa RefundID vào Rows.
- Đưa OrderID vào Rows hoặc Detail.
- Đưa RefundAmountVND vào Text dưới dạng SUM.
- Xác nhận có 7 RefundID duy nhất và tổng 900.000 VND.
- Xác nhận O-1001 có 2 dòng, O-1002 có 2 dòng và O-1004 có 3 dòng.

### 8.2. Kiểm tra sau khi tạo relationship

Tạo worksheet với:

- RegionCode từ Orders ở Rows.
- Gross Orders, Total Refunds và Net Sales After Refund ở Text.

Kết quả theo vùng phải là:

| RegionCode | Gross Orders | Total Refunds | Net Sales After Refund |
| --- | ---: | ---: | ---: |
| BAC | 1.500.000 | 150.000 | 1.350.000 |
| NAM | 1.500.000 | 300.000 | 1.200.000 |
| TRUNG | 1.200.000 | 450.000 | 750.000 |
| **Tổng** | **4.200.000** | **900.000** | **3.300.000** |

Thử thêm RefundID vào view để xem chi tiết từng lần hoàn. Khi view chuyển sang grain RefundID, số dòng hiển thị sẽ tăng; không diễn giải SUM(OrderAmountVND) trên từng dòng như giá trị đơn hàng độc lập.

### 8.3. Kiểm tra số dòng và khóa

Trước khi phát hành, kiểm tra:

1. OrderID duy nhất trong Orders.
2. RefundID duy nhất trong Refunds.
3. Không có Refunds.OrderID mồ côi, tức không khớp đơn hàng nào, trừ khi nghiệp vụ cho phép và đã xử lý.
4. Một OrderID có thể có nhiều RefundID.
5. Đơn không hoàn tiền vẫn xuất hiện khi yêu cầu báo cáo toàn bộ đơn.
6. Tổng Orders và Refunds khi xem riêng khớp nguồn.
7. Tổng Net Sales bằng Gross Orders trừ Total Refunds theo cùng phạm vi nghiệp vụ.

Nếu không có dòng hoàn tiền, `SUM([RefundAmountVND])` có thể trả NULL trong view theo đơn. Công thức `ZN(SUM([RefundAmountVND]))` chuyển trường hợp không có hoàn thành 0, phù hợp với quy ước của bộ dữ liệu này. Chỉ dùng cách đổi NULL thành 0 khi nghiệp vụ xác nhận không có dòng hoàn nghĩa là không có khoản hoàn; nếu NULL biểu thị dữ liệu chưa được nạp hoặc chưa xác định, cần giữ trạng thái thiếu dữ liệu để điều tra.

Có thể kiểm tra khóa và tham chiếu ngay tại nguồn bằng SQL:

```sql
-- OrderID phải duy nhất trong Orders
SELECT OrderID, COUNT(*) AS RowCount
FROM Orders
GROUP BY OrderID
HAVING COUNT(*) > 1;
```

```sql
-- RefundID phải duy nhất trong Refunds
SELECT RefundID, COUNT(*) AS RowCount
FROM Refunds
GROUP BY RefundID
HAVING COUNT(*) > 1;
```

```sql
-- Tìm dòng hoàn tiền không tham chiếu được tới đơn hàng
SELECT r.RefundID, r.OrderID
FROM Refunds AS r
LEFT JOIN Orders AS o
    ON r.OrderID = o.OrderID
WHERE o.OrderID IS NULL;
```

Ba truy vấn phải trả về không dòng với bộ dữ liệu mẫu. Nếu có kết quả, cần xử lý chất lượng khóa trước khi đặt cardinality và referential integrity trong Tableau.

## 9. Những lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Gross Orders lớn hơn tổng nguồn | Physical join làm lặp OrderAmount theo số refund | So số dòng trước/sau join và kiểm tra grain |
| INNER JOIN làm mất đơn không hoàn | Chỉ giữ đơn có dòng Refunds khớp | Kiểm tra O-1003 và O-1005; cân nhắc relationship hoặc LEFT JOIN |
| COUNT(OrderID) lớn hơn số đơn | Đếm dòng sau join thay vì đơn duy nhất | Dùng COUNTD(OrderID) cho số đơn, nhưng vẫn kiểm tra tổng tiền |
| Tổng Refunds đúng nhưng Gross Orders sai | Bảng con có grain chi tiết hơn bảng cha | Kiểm tra số RefundID trên mỗi OrderID |
| Một số vùng không có đơn nhưng biến mất | Join/filter loại bản ghi không khớp | Kiểm tra loại join và chiều lọc |
| Cardinality One báo kết quả bất thường | OrderID không duy nhất ở phía được khai báo One | Kiểm tra khóa trùng ở nguồn |
| Một đơn có hoàn nhưng tổng hoàn bị nhân lên | Refunds cũng bị nhân bởi một bảng con khác | Xem lại tất cả quan hệ một-nhiều và grain của từng fact |
| Tổng sau hoàn không khớp | Gross và Refund được tính ở hai grain hoặc phạm vi ngày khác nhau | Đối chiếu hai measure riêng trước khi trừ |

### 9.1. Lưu ý về ngày đơn hàng và ngày hoàn tiền

Orders có OrderDate còn Refunds có RefundDate. Hai ngày trả lời hai câu hỏi khác nhau:

- Lọc theo OrderDate: xem các đơn được tạo trong kỳ và số tiền hoàn gắn với các đơn đó.
- Lọc theo RefundDate: xem các khoản hoàn phát sinh trong kỳ, kể cả đơn được tạo từ kỳ trước.

Không dùng một bộ lọc ngày duy nhất rồi giả định nó đồng thời mang cùng ý nghĩa cho cả hai bảng. Nếu báo cáo cần phân tích cả hai góc nhìn, hãy thiết kế Date role/relationship rõ ràng và nêu định nghĩa kỳ trên dashboard.

## 10. Bài thực hành: xác minh grain trước khi ghép đơn và hoàn tiền

**Tình huống:** nhóm BI nhận hai bảng Orders và Refunds như phần 2. Báo cáo cần hiển thị số đơn, tổng giá trị đơn, tổng hoàn tiền và doanh thu sau hoàn theo vùng. Một đơn có thể có nhiều lần hoàn; một số đơn chưa có hoàn.

**Yêu cầu:**

1. Nạp hai bảng vào Tableau và ghi rõ grain cùng khóa của mỗi bảng.
2. Tạo worksheet kiểm tra Orders và Refunds riêng biệt.
3. Tạo relationship Orders.OrderID = Refunds.OrderID trong logical layer.
4. Đặt cardinality One-to-Many và referential integrity Some records match sau khi kiểm tra dữ liệu.
5. Tạo các measure Gross Orders, Total Refunds, Net Sales After Refund, Order Count và Refund Count.
6. Đối chiếu kết quả tổng và theo vùng với phần 3.
7. Tạo một bản physical LEFT JOIN trên dữ liệu thô, ghi số dòng và SUM(OrderAmountVND), giải thích hiện tượng fanout.
8. Tạo bảng RefundByOrder bằng GROUP BY OrderID rồi LEFT JOIN với Orders; xác nhận bảng kết quả có tối đa một dòng cho mỗi đơn.
9. So sánh kết quả relationship, raw join và aggregate-before-join.
10. Giải thích sự khác nhau giữa lọc theo OrderDate và RefundDate.

### 10.1. Phần tự đối chiếu

- Orders: **5 đơn**, tổng giá trị **4.200.000 VND**.
- Refunds: **7 lần hoàn**, tổng hoàn **900.000 VND**.
- Doanh thu sau hoàn: **3.300.000 VND**.
- Raw LEFT JOIN: **9 dòng**, SUM(OrderAmountVND) sai thành **8.400.000 VND**.
- Raw INNER JOIN: **7 dòng**, loại O-1003 và O-1005; SUM(OrderAmountVND) thành **7.200.000 VND**.
- COUNT(OrderID) sau LEFT JOIN là **9**, còn COUNTD(OrderID) là **5**.
- Relationship đúng grain hoặc aggregate Refunds trước khi join đều phải trả tổng đơn **4.200.000**, tổng hoàn **900.000** và sau hoàn **3.300.000 VND**.
- Theo vùng: BAC sau hoàn **1.350.000**, NAM **1.200.000**, TRUNG **750.000 VND**.

**Ghi nhớ:** Trước khi ghép dữ liệu, xác định một dòng đại diện cho điều gì và khóa nào là duy nhất. Một đơn có nhiều dòng hoàn tiền tạo fanout khi physical join, làm SUM của giá trị đơn bị nhân lên. Trong Tableau, dùng relationship ở logical layer để giữ grain riêng; nếu cần bảng phẳng, tổng hợp Refunds về một dòng mỗi OrderID trước khi LEFT JOIN. Luôn đối chiếu số dòng, khóa, tổng tiền và các đơn không có hoàn tiền.
