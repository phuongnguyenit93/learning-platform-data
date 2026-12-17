# Tối ưu quan hệ, công thức và các phép tổng hợp

Một báo cáo chậm hoặc cho số liệu sai thường bắt đầu từ mô hình dữ liệu và cách tính. Join hai bảng ở grain khác nhau có thể nhân bản doanh thu; công thức lặp trên hàng triệu dòng có thể làm truy vấn nặng; phép lấy trung bình của các trung bình có thể cho kết quả sai dù từng biểu đồ vẫn chạy.

Tối ưu hiệu năng vì vậy cần đi cùng tính đúng đắn. Trước tiên phải xác định mỗi dòng dữ liệu đại diện cho điều gì, quan hệ giữa các bảng có cardinality ra sao và chỉ số được tổng hợp theo quy tắc nào. Sau đó mới chọn cách viết SQL, DAX, công thức Excel hoặc cấu hình quan hệ phù hợp. Một phép tính chạy nhanh nhưng đếm trùng hoặc thay đổi ý nghĩa KPI không phải là tối ưu.

Bài học thuộc chương **Hiệu năng** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn tối ưu quan hệ, công thức và các phép tổng hợp để báo cáo vừa đúng số liệu vừa phản hồi tốt trong Excel, Power BI, Tableau, Looker và tầng SQL.

Sau khi hoàn thành, người học có thể:

1. Xác định grain và cardinality trước khi tạo quan hệ hoặc join.
2. Nhận diện fan-out và giải thích vì sao tổng tiền bị nhân bản.
3. Thiết kế mô hình sao với fact và dimension phù hợp.
4. Chọn phép tổng hợp đúng cho sum, count, distinct count, average và ratio.
5. Tối ưu SQL bằng cách lọc, tổng hợp và join ở cùng grain.
6. Viết công thức DAX và Excel có chi phí tính toán hợp lý.
7. Chọn giữa tính toán lúc nạp dữ liệu và tính toán lúc truy vấn.
8. Đo hiệu năng, xác định nút thắt và xác minh kết quả sau tối ưu.

## 1. Bắt đầu từ grain, không bắt đầu từ công thức

### 1.1. Grain mô tả ý nghĩa của một dòng

Grain là cấp chi tiết mà một dòng dữ liệu đại diện. Ví dụ:

- FactSales: một dòng cho mỗi dòng hàng trong đơn.
- FactPayments: một dòng cho mỗi lần thanh toán.
- FactOrders: một dòng cho mỗi đơn hàng.
- DimProduct: một dòng cho mỗi sản phẩm.
- DimCustomer: một dòng cho mỗi khách hàng.

Hai bảng có cùng Order ID không có nghĩa chúng có cùng grain. Một đơn có thể có nhiều dòng hàng và nhiều lần thanh toán. Nếu join trực tiếp hai bảng chi tiết bằng Order ID, số dòng có thể tăng theo tích số lượng bản ghi của hai phía.

Trước khi viết công thức hoặc join, ghi rõ grain của từng bảng, khóa duy nhất và cấp chi tiết mà báo cáo cần hiển thị.

### 1.2. Cardinality của quan hệ

Cardinality cho biết số bản ghi ở hai phía có thể liên hệ với nhau như thế nào:

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| One-to-one (1:1) | Mỗi khóa ở A khớp tối đa một dòng ở B và ngược lại | Hồ sơ nhân viên và thông tin mở rộng |
| One-to-many (1:*) | Một dòng ở A liên hệ nhiều dòng ở B | Một khách hàng có nhiều đơn |
| Many-to-one (*:1) | Nhiều dòng ở A cùng liên hệ một dòng ở B | Nhiều dòng bán hàng cùng thuộc một sản phẩm |
| Many-to-many (*:*) | Nhiều dòng ở mỗi phía có thể liên hệ nhiều dòng phía kia | Sản phẩm thuộc nhiều chiến dịch và chiến dịch có nhiều sản phẩm |

Quan hệ many-to-many có thể hợp lệ về nghiệp vụ, nhưng cần bridge table hoặc quy tắc phân bổ rõ ràng. Không chọn many-to-many chỉ để làm cho mô hình chấp nhận được khi khóa dimension chưa duy nhất.

### 1.3. Khóa ở phía dimension phải duy nhất

Nếu DimProduct có hai dòng cùng ProductKey nhưng khác Category, một dòng FactSales có thể khớp cả hai dòng dimension. Tổng doanh thu khi join có thể bị nhân đôi.

Kiểm tra khóa:

~~~sql
SELECT
    product_key,
    COUNT(*) AS row_count
FROM dim_product
GROUP BY product_key
HAVING COUNT(*) > 1;
~~~

Nếu kết quả có dòng, xác định nguyên nhân: dữ liệu trùng, lịch sử phiên bản, hay dimension kiểu slowly changing dimension. Với dimension lưu lịch sử, phải dùng khóa thay thế hoặc điều kiện hiệu lực thời gian để mỗi fact khớp đúng phiên bản dimension.

## 2. Bộ dữ liệu thực hành và mốc kiểm soát

### 2.1. FactSales ở grain dòng hàng

Dùng sáu dòng dữ liệu giả định. Đơn vị tiền là VND:

| Line ID | Order ID | Product | Quantity | Unit Price | Discount |
|---|---|---|---:|---:|---:|
| L001 | O100 | P1 | 2 | 100.000 | 10.000 |
| L002 | O100 | P2 | 1 | 50.000 | 0 |
| L003 | O101 | P1 | 3 | 100.000 | 15.000 |
| L004 | O102 | P3 | 1 | 200.000 | 20.000 |
| L005 | O103 | P2 | 2 | 50.000 | 5.000 |
| L006 | O104 | P3 | 1 | 200.000 | 0 |

Mỗi dòng là một dòng hàng; O100 có hai dòng. Khóa duy nhất ở fact là Line ID, còn Order ID không duy nhất.

### 2.2. Tính các giá trị kiểm soát

Gross Sales = Quantity × Unit Price.

Net Sales = Gross Sales − Discount.

| Line ID | Gross Sales | Discount | Net Sales |
|---|---:|---:|---:|
| L001 | 200.000 | 10.000 | 190.000 |
| L002 | 50.000 | 0 | 50.000 |
| L003 | 300.000 | 15.000 | 285.000 |
| L004 | 200.000 | 20.000 | 180.000 |
| L005 | 100.000 | 5.000 | 95.000 |
| L006 | 200.000 | 0 | 200.000 |
| **Tổng** | **1.050.000** | **50.000** | **1.000.000** |

Các mốc kiểm soát:

- Row count: **6**.
- Distinct Order ID: **5**.
- Total Quantity: **10**.
- Gross Sales: **1.050.000 VND**.
- Discount: **50.000 VND**.
- Net Sales: **1.000.000 VND**.

Mọi ví dụ tối ưu ở các phần sau phải giữ đúng những giá trị này nếu cùng phạm vi và cùng định nghĩa.

### 2.3. FactPayments có grain khác

Bảng thanh toán có một dòng cho mỗi lần thanh toán:

| Payment ID | Order ID | Payment Amount |
|---|---|---:|
| T001 | O100 | 150.000 |
| T002 | O100 | 90.000 |
| T003 | O101 | 285.000 |
| T004 | O102 | 180.000 |
| T005 | O103 | 95.000 |
| T006 | O104 | 200.000 |
| **Tổng** |  | **1.000.000** |

O100 có hai dòng hàng và hai lần thanh toán. FactSales có sáu dòng, FactPayments cũng có sáu dòng, nhưng hai bảng mô tả hai loại sự kiện khác nhau.

## 3. Nhận diện fan-out khi join

### 3.1. Join trực tiếp có thể nhân bản số liệu

Nếu join FactSales với FactPayments theo Order ID:

- O100 có 2 dòng Sales × 2 dòng Payment = 4 dòng kết quả.
- O101, O102, O103 và O104 mỗi đơn tạo 1 dòng.
- Kết quả có **8 dòng**, thay vì 6 dòng Sales hoặc 6 dòng Payments.

Doanh thu O100 là 190.000 + 50.000 = 240.000 VND. Sau join, hai dòng Sales của O100 lặp theo hai payment, nên doanh thu O100 trở thành 480.000 VND.

Tổng Net Sales sau join:

- O100 bị nhân thành 480.000.
- Các đơn còn lại: 285.000 + 180.000 + 95.000 + 200.000 = 760.000.
- Tổng sai = **1.240.000 VND**, cao hơn mốc đúng 240.000 VND.

Tổng Payment Amount sau join cũng bị nhân thành 1.240.000 VND. Hai tổng cùng bị tăng không chứng minh join đúng.

### 3.2. Cách phát hiện

So sánh số dòng trước và sau join, đồng thời kiểm tra số lần xuất hiện theo khóa:

~~~sql
SELECT
    order_id,
    COUNT(*) AS joined_rows
FROM fact_sales s
JOIN fact_payments p
    ON s.order_id = p.order_id
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Truy vấn trên chỉ chỉ ra đơn có nhiều dòng kết quả; đó có thể là quan hệ hợp lệ. Để xác định fan-out, so sánh số dòng mong đợi với tích số dòng ở hai phía theo từng khóa và kiểm tra xem measure nào bị lặp.

### 3.3. Nguyên tắc sửa

Không join hai fact ở grain chi tiết chỉ vì chúng cùng có Order ID. Chọn một trong các cách:

1. Giữ FactSales và FactPayments thành hai fact riêng, cùng liên kết tới DimOrder, DimDate hoặc các dimension phù hợp.
2. Nếu báo cáo cần số liệu ở grain đơn, tổng hợp Sales và Payments về một dòng mỗi Order ID trước khi join.
3. Nếu cần phân bổ payment tới từng dòng hàng, xác định quy tắc phân bổ rõ ràng, ví dụ theo tỷ trọng Net Sales, và kiểm tra tổng tỷ trọng bằng 100%.

Không dùng DISTINCT để che fan-out. DISTINCT có thể loại bản ghi hợp lệ hoặc vẫn không sửa được các phép SUM đã bị nhân.

## 4. Thiết kế mô hình sao và quan hệ

### 4.1. Fact và dimension

Mô hình sao thường có một fact ở trung tâm và các dimension bao quanh:

~~~mermaid
flowchart TD
    Date["DimDate<br/>1 dòng / ngày"] -->|"1:*"| Sales["FactSales<br/>1 dòng / dòng hàng"]
    Product["DimProduct<br/>1 dòng / sản phẩm"] -->|"1:*"| Sales
    Customer["DimCustomer<br/>1 dòng / khách hàng"] -->|"1:*"| Sales
    Order["DimOrder<br/>1 dòng / đơn"] -->|"1:*"| Sales
    Date -->|"1:*"| Payment["FactPayments<br/>1 dòng / lần thanh toán"]
    Order -->|"1:*"| Payment
~~~

FactSales lưu các sự kiện bán hàng ở grain dòng hàng. FactPayments lưu các sự kiện thanh toán ở grain lần thanh toán. Hai fact dùng chung dimension phù hợp, nhưng không cần join trực tiếp với nhau để tạo mô hình phân tích.

### 4.2. Khóa thay thế và khóa nghiệp vụ

- Khóa nghiệp vụ (business key) đến từ hệ thống nguồn, ví dụ Product ID.
- Khóa thay thế (surrogate key) được tạo trong kho dữ liệu để nhận diện một phiên bản dimension.
- Fact lưu khóa dimension để tạo quan hệ.

Với dimension có lịch sử thay đổi, một Product ID có thể có nhiều phiên bản theo thời gian. Fact cần liên kết tới đúng phiên bản theo ngày hiệu lực, không chỉ theo Product ID hiện tại.

### 4.3. Quan hệ trong Power BI

Trong mô hình Power BI, ưu tiên quan hệ 1:* từ dimension có khóa duy nhất sang fact. Hướng lọc một chiều từ dimension tới fact thường dễ dự đoán và giảm sự mơ hồ.

Chỉ dùng Both-direction khi có yêu cầu nghiệp vụ cụ thể và đã kiểm tra đường truyền filter. Nhiều đường lọc hai chiều có thể tạo vòng lặp hoặc khiến kết quả thay đổi khó giải thích.

Ví dụ:

- DimProduct[ProductKey] (1) → FactSales[ProductKey] (*).
- DimDate[DateKey] (1) → FactSales[DateKey] (*).
- DimCustomer[CustomerKey] (1) → FactSales[CustomerKey] (*).

Không tạo quan hệ 1:* nếu phía dimension không duy nhất. Không bật many-to-many để bỏ qua lỗi khóa.

### 4.4. Quan hệ trong Tableau và Looker

Trong Tableau, logical relationships cho phép giữ các bảng ở mức logic và kết hợp dữ liệu theo ngữ cảnh của view. Chúng hữu ích khi các bảng có grain khác nhau. Physical join vẫn có thể cần, nhưng phải kiểm tra fan-out và số liệu sau join.

Trong Looker, khai báo đúng primary key và relationship của join giúp Looker hiểu cardinality. Ví dụ một Explore Orders join sang Customers thường là many_to_one từ Orders tới Customers nếu nhiều đơn thuộc một khách hàng và Customer ID duy nhất ở bảng khách hàng. Khai báo sai relationship có thể làm aggregate sai hoặc mất lợi ích của symmetric aggregates.

Dù công cụ có tính năng bảo vệ fan-out, mô hình đúng grain và khóa vẫn là trách nhiệm của người thiết kế.

## 5. Tổng hợp trước khi join

### 5.1. Đưa hai fact về cùng grain

Nếu báo cáo cần một dòng mỗi đơn, tổng hợp FactSales và FactPayments riêng theo Order ID rồi mới join:

~~~sql
WITH sales_by_order AS (
    SELECT
        order_id,
        SUM(quantity) AS total_quantity,
        SUM(quantity * unit_price - discount_amount) AS net_sales
    FROM fact_sales
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        SUM(payment_amount) AS total_paid
    FROM fact_payments
    GROUP BY order_id
)
SELECT
    s.order_id,
    s.total_quantity,
    s.net_sales,
    COALESCE(p.total_paid, 0) AS total_paid
FROM sales_by_order s
LEFT JOIN payments_by_order p
    ON s.order_id = p.order_id;
~~~

Mỗi CTE có tối đa một dòng mỗi Order ID. Kết quả có năm dòng đơn. Tổng Net Sales = 1.000.000 VND; tổng Total Paid = 1.000.000 VND.

Nếu cần phát hiện payment không có order tương ứng, bổ sung kiểm tra anti-join hoặc dùng FULL OUTER JOIN trong truy vấn đối soát. LEFT JOIN ở ví dụ chỉ giữ đơn có trong sales.

### 5.2. Chỉ tổng hợp tới grain báo cáo cần

Không tổng hợp quá sớm. Nếu dashboard cần xem theo ngày, sản phẩm và khu vực, bảng aggregate phải giữ đủ các chiều đó. Một bảng chỉ có tổng theo tháng sẽ không thể trả lời chính xác truy vấn theo ngày hoặc sản phẩm nếu không quay lại fact chi tiết.

Trước khi tạo aggregate table, xác định:

- Các dimension người dùng cần lọc và nhóm.
- Các measure có tính cộng được hay không.
- Mức thời gian cần hỗ trợ.
- Cách cập nhật khi có dữ liệu đến muộn hoặc điều chỉnh.
- Quy tắc bảo mật và quyền truy cập.

## 6. Chọn phép tổng hợp đúng

### 6.1. Các measure cộng được

Net Sales và Quantity là các measure cộng được theo những chiều phù hợp:

- Tổng Net Sales theo ngày, khu vực hoặc sản phẩm có thể cộng.
- Tổng Quantity theo ngày, khu vực hoặc sản phẩm có thể cộng.

Điều kiện: mỗi dòng fact chỉ được tính một lần trong tập dữ liệu và các chiều phân nhóm không làm nhân bản fact.

### 6.2. Distinct count không cộng được tùy ý

Distinct Orders = số Order ID duy nhất. Nếu cùng một đơn xuất hiện ở nhiều nhóm hoặc nhiều ngày do mô hình dữ liệu, tổng distinct theo từng nhóm có thể lớn hơn distinct toàn bộ.

Distinct customer count theo tháng cũng không thể cộng các tháng để ra số khách hàng duy nhất toàn kỳ, vì cùng một khách có thể mua ở nhiều tháng.

Hãy tính distinct count ở đúng phạm vi truy vấn thay vì cộng các số distinct đã tổng hợp ở cấp nhỏ hơn.

### 6.3. Average cần trọng số

Giả sử hai dòng hàng:

| Dòng | Quantity | Unit Price |
|---|---:|---:|
| A | 1 | 100.000 |
| B | 9 | 200.000 |

Trung bình đơn giản của hai Unit Price là:

(100.000 + 200.000) / 2 = 150.000 VND.

Nhưng giá bán trung bình trên mỗi đơn vị hàng là:

(1 × 100.000 + 9 × 200.000) / (1 + 9) = **190.000 VND**.

Công thức đúng cho weighted average unit price là:

\[
\text{Weighted Average Price}
=
\frac{\sum(\text{Quantity}\times\text{Unit Price})}
{\sum(\text{Quantity})}
\]

Không lấy trung bình các giá trị trung bình nếu nhóm có số lượng quan sát khác nhau.

### 6.4. Ratio phải tính lại từ tử số và mẫu số

Ví dụ tỷ lệ chiết khấu:

\[
\text{Discount Rate}
=
\frac{\sum(\text{Discount Amount})}
{\sum(\text{Gross Sales})}
\]

Không lấy trung bình đơn giản tỷ lệ chiết khấu của từng đơn nếu giá trị các đơn khác nhau, trừ khi KPI được định nghĩa rõ là trung bình tỷ lệ theo đơn.

### 6.5. Semi-additive measure

Số dư tài khoản hoặc tồn kho cuối ngày thường cộng được theo sản phẩm/kho nhưng không cộng qua các ngày. Cộng tồn kho cuối ngày của 30 ngày sẽ tạo ra một con số không có ý nghĩa như tồn kho tháng.

Với semi-additive measure, chọn snapshot theo ngày cuối kỳ hoặc quy tắc thời điểm cụ thể, sau đó mới tổng hợp theo chiều khác.

## 7. Tối ưu SQL và truy vấn dữ liệu

### 7.1. Chỉ lấy cột cần dùng

Tránh SELECT * trong truy vấn phục vụ báo cáo nếu chỉ cần một số cột. Đọc ít cột hơn giúp giảm I/O, bộ nhớ và lượng dữ liệu truyền qua các tầng.

Ví dụ:

~~~sql
SELECT
    order_date,
    product_key,
    region_key,
    quantity,
    line_net_sales
FROM fact_sales
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01';
~~~

### 7.2. Lọc sớm với điều kiện có thể dùng partition/index

Nếu bảng phân vùng theo Order Date, điều kiện phạm vi ngày trực tiếp thường giúp database loại bỏ partition không cần đọc:

~~~sql
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
~~~

Tránh bọc cột lọc bằng hàm nếu không cần, ví dụ YEAR(order_date) = 2026, vì có thể làm giảm khả năng partition pruning hoặc index seek tùy database và optimizer.

Cú pháp DATE literal và tham số ngày khác nhau giữa các dialect; điều chỉnh theo hệ quản trị đang dùng.

### 7.3. Tổng hợp trước khi join khi grain khác nhau

Dùng CTE hoặc subquery để đưa dữ liệu về grain cần thiết trước join. CTE làm mã dễ đọc; việc CTE có materialize hay được optimizer inline phụ thuộc database. Không mặc định CTE luôn nhanh hơn subquery.

### 7.4. Chọn khóa join phù hợp

- Join bằng khóa duy nhất ở dimension.
- Kiểm tra kiểu dữ liệu hai phía giống nhau hoặc có thể so sánh hiệu quả.
- Tránh ép kiểu hoặc áp dụng hàm lên cột join nếu có thể chuẩn hóa trước.
- Đảm bảo khóa không NULL ngoài trường hợp nghiệp vụ cho phép.
- Kiểm tra số dòng trước/sau join và tổng measure.

### 7.5. Dùng execution plan và thống kê

Khi truy vấn chậm, xem execution plan/query plan để xác định:

- Full scan lớn không cần thiết.
- Join algorithm và số dòng ước tính so với thực tế.
- Sort hoặc hash operation tiêu tốn nhiều tài nguyên.
- Skew dữ liệu ở một số khóa.
- Partition pruning có hoạt động không.
- Statistics có cũ hoặc thiếu không.

Chỉ thêm index khi có căn cứ từ workload và query plan. Index có thể tăng tốc đọc nhưng làm tốn dung lượng và chậm thao tác ghi/cập nhật.

## 8. Tối ưu công thức trong Power BI và DAX

### 8.1. Ưu tiên measure cho phép tính phụ thuộc filter context

Measure được tính khi truy vấn theo filter context hiện tại. Đây là lựa chọn phù hợp cho tổng doanh thu, số đơn, tỷ lệ và KPI thay đổi theo slicer.

Ví dụ:

~~~dax
Net Sales =
SUM ( FactSales[LineNetSales] )

Orders =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Sales], [Orders] )
~~~

Nếu LineNetSales chưa được tạo ở tầng nạp dữ liệu, có thể tính bằng iterator:

~~~dax
Net Sales =
SUMX (
    FactSales,
    FactSales[Quantity] * FactSales[UnitPrice]
        - FactSales[DiscountAmount]
)
~~~

SUMX cần duyệt từng dòng trong filter context. Nếu công thức dòng ổn định và được dùng thường xuyên, tính LineNetSales ở Power Query/SQL rồi dùng SUM trên cột có thể giảm chi phí truy vấn. Cân nhắc thêm dung lượng lưu trữ và chi phí refresh.

### 8.2. Không dùng iterator khi phép cộng cột đã đủ

Nếu cột LineNetSales đã có sẵn, dùng:

~~~dax
Net Sales =
SUM ( FactSales[LineNetSales] )
~~~

Không cần viết SUMX chỉ để trả về giá trị của một cột:

~~~dax
Net Sales =
SUMX ( FactSales, FactSales[LineNetSales] )
~~~

Hai biểu thức có thể cho cùng kết quả, nhưng SUM diễn đạt đúng phép tổng hợp đơn giản và thường dễ tối ưu hơn.

### 8.3. Dùng DIVIDE cho tỷ lệ

Dùng DIVIDE để xử lý mẫu số bằng 0:

~~~dax
Discount Rate =
DIVIDE (
    SUM ( FactSales[DiscountAmount] ),
    SUM ( FactSales[GrossSales] )
)
~~~

Không tự thay mẫu số bằng 1 để tránh lỗi; điều đó làm thay đổi ý nghĩa KPI. Có thể cung cấp giá trị thay thế thứ ba cho DIVIDE nếu nghiệp vụ quy định rõ cách hiển thị khi mẫu số bằng 0.

### 8.4. Hạn chế calculated column không cần thiết

Calculated column được tính khi refresh và lưu trong model. Nó hữu ích cho thuộc tính ổn định, khóa phân nhóm hoặc phép tính ở grain dòng. Nhưng cột có cardinality cao làm tăng dung lượng model.

Measure không lưu một giá trị cho từng dòng; nó được tính theo ngữ cảnh truy vấn. Dùng measure cho KPI tổng hợp động. Dùng calculated column khi cần giá trị từng dòng để lọc, nhóm hoặc làm khóa và chi phí lưu trữ được chấp nhận.

### 8.5. Giữ mô hình quan hệ đơn giản

Trong Power BI:

- Ưu tiên star schema.
- Dùng dimension có khóa duy nhất.
- Quan hệ 1:* với hướng lọc đơn từ dimension tới fact khi phù hợp.
- Hạn chế calculated columns tạo chuỗi text dài hoặc cardinality rất cao.
- Tránh nhiều quan hệ hai chiều nếu không cần.
- Tách fact ở grain khác nhau thay vì nối thành một bảng phẳng dễ nhân bản.

Dùng Performance Analyzer để xác định visual nào chậm, thời gian truy vấn và thời gian hiển thị. Nếu cần, kiểm tra DAX query và storage engine/formula engine bằng công cụ phân tích phù hợp.

## 9. Tối ưu công thức trong Excel

### 9.1. Dùng Excel Table và Structured References

Đặt dữ liệu nguồn thành Table giúp công thức tự mở rộng khi thêm dòng:

~~~excel
=[@Quantity]*[@[Unit Price]]-[@Discount]
~~~

Tránh công thức tham chiếu một vùng cố định dễ bỏ sót dòng mới, ví dụ SUM(D2:D5000) khi dữ liệu đã tăng tới 6000 dòng.

### 9.2. Chọn hàm đúng với bài toán

Dùng SUMIFS khi cần tổng theo điều kiện:

~~~excel
=SUMIFS(SalesLines[Net Sales],SalesLines[Region],$A2)
~~~

Dùng COUNTIFS khi cần đếm dòng thỏa điều kiện:

~~~excel
=COUNTIFS(SalesLines[Status],"Paid")
~~~

Dùng XLOOKUP để tra thuộc tính từ dimension có khóa duy nhất:

~~~excel
=XLOOKUP([@ProductKey],DimProduct[ProductKey],DimProduct[Category],"Không tìm thấy")
~~~

XLOOKUP thuận tiện nhưng nếu lặp trên hàng trăm nghìn dòng, nên cân nhắc quan hệ trong Data Model hoặc merge ở Power Query thay vì tạo hàng loạt công thức dò tìm trên worksheet.

### 9.3. Hạn chế công thức volatile và phạm vi quá rộng

Các hàm như OFFSET, INDIRECT, NOW, TODAY và RAND có thể khiến Excel tính toán lại thường xuyên. Chỉ dùng khi cần và hiểu phạm vi phụ thuộc.

Tránh công thức mảng trên toàn bộ cột nếu chỉ cần một vùng dữ liệu cụ thể. Giảm công thức lồng lặp, tách phép tính trung gian có thể tái sử dụng và dùng Power Query cho các bước biến đổi dữ liệu lặp lại.

### 9.4. Chuyển phép tính phù hợp sang Power Query hoặc Data Model

Dùng Power Query cho các bước làm sạch, đổi kiểu, ghép nguồn và tạo cột dẫn xuất ổn định trong lúc refresh. Dùng Data Model/PivotTable cho tổng hợp trên tập dữ liệu lớn hơn khả năng quản lý thuận tiện của các công thức worksheet.

Không chuyển mọi phép tính sang Power Query. Các KPI cần phản hồi theo slicer nên được thiết kế dưới dạng measure trong Data Model.

## 10. Tableau và Looker: quan hệ và phép tổng hợp

### 10.1. Tableau

Trong Tableau, khi các bảng có grain khác nhau, cân nhắc logical relationships để giữ mức chi tiết riêng của từng bảng. Nếu dùng physical join, kiểm tra số dòng và tổng measure sau join.

Khi dùng LOD expressions, xác định rõ cấp chi tiết của biểu thức và các filter tác động tới nó. FIXED, INCLUDE và EXCLUDE có quy tắc riêng; một phép tính LOD không tự sửa được dữ liệu bị nhân bản do join sai.

Có thể dùng Performance Recording để xem thời gian truy vấn, tính toán và hiển thị. Chỉ tối ưu workbook sau khi biết nút thắt nằm ở query, calculation hay rendering.

### 10.2. Looker

Trong LookML, khai báo primary key đúng cho dimension đại diện khóa duy nhất và khai báo relationship đúng cho join. Ví dụ, Orders nhiều dòng có thể join Customers theo quan hệ many_to_one nếu Customer ID duy nhất ở Customers.

Symmetric aggregates có thể giúp bảo vệ một số phép tổng hợp khỏi fan-out khi Looker có đủ thông tin khóa và relationship. Tuy nhiên, tính năng này không thay thế kiểm tra grain, khóa và logic nghiệp vụ; cấu hình sai vẫn có thể tạo kết quả sai hoặc query không hiệu quả.

### 10.3. Không tối ưu bằng cách giấu lỗi

Tránh:

- Dùng DISTINCT để che join sai.
- Ẩn dimension để làm view trông có vẻ khớp.
- Đổi SUM thành MAX/MIN chỉ để bỏ số bị lặp.
- Chuyển filter sang một tầng khác mà không kiểm tra ý nghĩa.
- Tạo aggregate table mà không xác định dimension và grain được hỗ trợ.

Sửa quan hệ và định nghĩa measure tại nguyên nhân gốc.

## 11. Aggregation table, cache và refresh

### 11.1. Khi nào nên tạo bảng tổng hợp?

Bảng tổng hợp hữu ích khi nhiều báo cáo lặp lại cùng truy vấn trên fact rất lớn. Ví dụ, dashboard điều hành thường xuyên xem Net Sales theo ngày, khu vực và nhóm sản phẩm; có thể tạo aggregate ở đúng grain đó.

Bảng tổng hợp cần giữ:

- Các dimension cần lọc/nhóm.
- Các thành phần measure cần tính lại chính xác.
- Khóa thời gian và quy tắc cập nhật.
- Chính sách bảo mật tương ứng.
- Cách xử lý giao dịch đến muộn và điều chỉnh.

Với average hoặc ratio, lưu tử số và mẫu số thay vì chỉ lưu kết quả average/ratio đã tính. Khi tổng hợp lên cấp cao hơn, tính lại từ các thành phần.

### 11.2. Phân biệt query cache với aggregate

Cache lưu kết quả truy vấn đã chạy để có thể tái sử dụng trong một điều kiện phù hợp. Aggregate table là dữ liệu đã được tổng hợp và lưu thành cấu trúc phục vụ truy vấn.

Cache có thể giảm thời gian lặp lại nhưng không thay thế mô hình dữ liệu tốt. Aggregate table có thể giảm lượng dữ liệu phải quét nhưng cần pipeline cập nhật và kiểm tra đối soát.

### 11.3. Incremental refresh và partition

Với fact lớn, incremental refresh hoặc partitioning có thể giảm lượng dữ liệu phải xử lý mỗi lần. Cần xác định:

- Cột thời gian dùng để phân vùng.
- Cửa sổ dữ liệu có thể đến muộn.
- Phạm vi phải refresh lại khi giao dịch được sửa.
- Cách xử lý xóa và cập nhật từ nguồn.
- Đối soát tổng giữa partition và toàn bảng.

Không đặt cửa sổ refresh quá ngắn nếu nguồn thường gửi dữ liệu trễ hơn cửa sổ đó.

## 12. Đo hiệu năng và quy trình tối ưu

### 12.1. Đo trước khi sửa

Ghi baseline cho cùng một truy vấn hoặc report:

- Thời gian refresh hoặc thời gian query.
- Số dòng và số cột được đọc.
- Dung lượng model hoặc workbook.
- Thời gian tính toán measure/formula.
- Thời gian render visual.
- Tổng và số bản ghi kiểm soát.

Dùng cùng dữ liệu, filter, người dùng và môi trường khi so sánh trước/sau.

### 12.2. Xác định tầng đang chậm

| Triệu chứng | Nơi cần kiểm tra |
|---|---|
| Refresh lâu | Ingestion, Power Query, SQL transform, partition |
| Query SQL chậm | Execution plan, index, partition pruning, join |
| Measure DAX chậm | DAX expression, filter context, cardinality, relationship |
| Excel tính toán chậm | Công thức volatile, vùng tham chiếu lớn, lookup lặp |
| Tableau render chậm | Query, LOD/table calculation, số mark, dashboard layout |
| Looker Explore chậm | SQL sinh ra, join, aggregate, database workload |
| Dashboard mở nhanh nhưng số liệu cũ | Cache, freshness, lịch refresh |

### 12.3. Thay đổi từng yếu tố

Quy trình:

1. Tái hiện vấn đề bằng một truy vấn hoặc visual cụ thể.
2. Ghi baseline và mốc kiểm soát.
3. Xác định grain, relationship và cardinality.
4. Kiểm tra execution plan hoặc công cụ phân tích của BI.
5. Đưa ra một thay đổi có giả thuyết rõ.
6. Chạy lại cùng truy vấn và so sánh thời gian.
7. Đối soát row count, distinct key và measure.
8. Kiểm tra các báo cáo liên quan.
9. Ghi lại lợi ích, chi phí và giới hạn của thay đổi.

Nếu thời gian giảm nhưng số liệu thay đổi, dừng và giải thích khác biệt trước khi chấp nhận tối ưu.

## 13. Lỗi thường gặp và checklist nghiệm thu

### 13.1. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tổng tiền tăng sau join | Fan-out giữa hai bảng nhiều dòng theo cùng khóa | Kiểm tra grain; tổng hợp về cùng grain hoặc tách fact |
| Số đơn bằng số dòng hàng | Dùng COUNT(*) ở fact dòng hàng | Dùng distinct order count hoặc fact ở grain đơn |
| Dimension có khóa trùng | Nguồn không duy nhất hoặc dimension lưu lịch sử | Chuẩn hóa khóa/phiên bản và thời gian hiệu lực |
| Average khác kết quả đối soát | Trung bình đơn giản thay cho weighted average | Tính tổng tử số chia tổng trọng số |
| Tổng distinct theo tháng lớn hơn toàn kỳ | Cộng các distinct count không cộng được | Tính distinct ở đúng phạm vi tổng |
| DAX measure chậm | Iterator không cần thiết hoặc filter expression phức tạp | Dùng SUM cột có sẵn, giảm cardinality và đo lại |
| Excel workbook nặng | Công thức volatile, lookup lặp, full-column array | Table, Power Query, Data Model và công thức có phạm vi |
| Tableau tổng bị lặp | Physical join fan-out hoặc LOD sai grain | Kiểm tra logical relationship và grain |
| Looker tổng sai sau join | Relationship/primary key khai báo sai | Sửa metadata join và xác minh symmetric aggregates |
| Aggregate table lệch fact | Thiếu late-arriving updates hoặc dimension | Đối soát partition và pipeline cập nhật |

### 13.2. Checklist mô hình và quan hệ

- [ ] Grain của từng fact được ghi rõ.
- [ ] Khóa dimension duy nhất ở grain cần dùng.
- [ ] Cardinality được kiểm tra bằng dữ liệu thực.
- [ ] Không join trực tiếp hai fact chi tiết khi có nguy cơ fan-out.
- [ ] Quan hệ và hướng filter có chủ đích.
- [ ] Slowly changing dimension được xử lý theo phiên bản/thời gian hiệu lực.
- [ ] Tổng trước/sau join đã được đối soát.

### 13.3. Checklist công thức và aggregation

- [ ] Sum, count, distinct count, average và ratio dùng đúng định nghĩa.
- [ ] Weighted average dùng đúng trọng số.
- [ ] Semi-additive measure có quy tắc snapshot.
- [ ] DAX dùng measure cho KPI động và calculated column cho thuộc tính ở grain dòng khi cần.
- [ ] Excel tránh công thức volatile và vùng tham chiếu quá rộng.
- [ ] SQL lọc và tổng hợp ở grain phù hợp.
- [ ] Aggregate table lưu đủ thành phần để tính lại ratio/average.

### 13.4. Checklist hiệu năng

- [ ] Có baseline trước tối ưu.
- [ ] Đã xác định nút thắt ở refresh, query, calculation hay rendering.
- [ ] Đã đo lại trong cùng điều kiện.
- [ ] Số liệu sau tối ưu vẫn khớp control totals.
- [ ] Các dashboard và truy vấn quan trọng đã được chạy thử.
- [ ] Đã ghi lại thay đổi, lợi ích và giới hạn.

## 14. Bài tập thực hành

Dùng dữ liệu FactSales và FactPayments ở mục 2. Đơn vị tiền là VND. Các bài tập độc lập trừ khi đề bài nêu rõ cùng mô hình.

### Bài 1 — Xác định grain

Nêu grain và khóa phù hợp của FactSales, FactPayments, DimProduct và DimCustomer. Giải thích vì sao Order ID không phải khóa duy nhất của FactSales.

### Bài 2 — Phát hiện fan-out

Join FactSales với FactPayments theo Order ID.

1. Bao nhiêu dòng kết quả được tạo ra?
2. Net Sales sau join thành bao nhiêu?
3. Giá trị đúng trước join là bao nhiêu?
4. Vì sao DISTINCT không phải cách sửa tổng quát?

### Bài 3 — Sửa quan hệ

Viết SQL tổng hợp FactSales và FactPayments về một dòng mỗi Order ID rồi join. Nêu số dòng và hai tổng tiền kỳ vọng.

### Bài 4 — Chọn phép trung bình

Có hai dòng hàng: 1 sản phẩm giá 100.000 VND và 9 sản phẩm giá 200.000 VND.

1. Trung bình đơn giản của Unit Price là bao nhiêu?
2. Weighted average unit price là bao nhiêu?
3. Công thức nào phù hợp nếu KPI là giá bán trung bình trên mỗi sản phẩm?

### Bài 5 — Viết measure DAX

Viết measure Net Sales, Orders và Average Order Value. Giả định FactSales có cột LineNetSales và OrderID. Giải thích vì sao dùng DIVIDE cho Average Order Value.

### Bài 6 — Tối ưu SQL

Một truy vấn đọc toàn bộ fact, dùng SELECT *, áp dụng YEAR(OrderDate) trong WHERE và join trực tiếp FactSales với FactPayments. Nêu ít nhất bốn thay đổi để giảm chi phí và giữ đúng grain.

### Bài 7 — Tối ưu Excel

Một workbook có 300.000 dòng và mỗi dòng dùng XLOOKUP nhiều lần, OFFSET, INDIRECT và SUMPRODUCT trên toàn cột. Đề xuất cách chuyển đổi phù hợp và nêu điều kiện cần kiểm tra để kết quả không đổi.

### Bài 8 — Đo hiệu năng

Một dashboard giảm thời gian tải từ 18 giây xuống 7 giây sau khi tạo aggregate table, nhưng tổng Net Sales giảm 4%. Nêu các bước điều tra và điều kiện để chấp nhận thay đổi.

## 15. Gợi ý tự đối chiếu

### Bài 1

- FactSales: một dòng mỗi dòng hàng; Line ID duy nhất.
- FactPayments: một dòng mỗi lần thanh toán; Payment ID duy nhất.
- DimProduct: một dòng mỗi sản phẩm hoặc mỗi phiên bản sản phẩm; ProductKey duy nhất trong phiên bản đang dùng.
- DimCustomer: một dòng mỗi khách hàng hoặc mỗi phiên bản khách hàng; CustomerKey duy nhất trong phiên bản đang dùng.

Order ID lặp trong FactSales vì O100 có hai dòng hàng.

### Bài 2

- O100: 2 dòng Sales × 2 dòng Payment = 4 dòng.
- Bốn đơn còn lại: mỗi đơn 1 dòng.
- Tổng join = **8 dòng**.
- Net Sales sau join = **1.240.000 VND**.
- Net Sales đúng trước join = **1.000.000 VND**.

DISTINCT có thể xóa dòng hợp lệ hoặc không sửa phép SUM đã bị nhân. Phải sửa grain/quan hệ.

### Bài 3

Tạo hai tập tổng hợp riêng:

- Sales theo Order ID: SUM Quantity và SUM(Quantity × Unit Price − Discount).
- Payments theo Order ID: SUM Payment Amount.
- Join hai kết quả theo Order ID.

Kết quả có **5 dòng**, tổng Net Sales = **1.000.000 VND**, tổng Payment Amount = **1.000.000 VND**.

### Bài 4

- Trung bình đơn giản = (100.000 + 200.000) / 2 = **150.000 VND**.
- Weighted average = (1 × 100.000 + 9 × 200.000) / 10 = **190.000 VND**.
- KPI giá trung bình mỗi sản phẩm phải dùng tổng doanh thu chia tổng số lượng.

### Bài 5

~~~dax
Net Sales =
SUM ( FactSales[LineNetSales] )

Orders =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Sales], [Orders] )
~~~

DIVIDE xử lý mẫu số bằng 0 theo quy tắc an toàn, tránh lỗi phép chia. Nếu cần giá trị thay thế, chỉ định khi định nghĩa KPI yêu cầu.

### Bài 6

Có thể:

1. Chỉ SELECT các cột cần thiết.
2. Lọc bằng khoảng ngày nửa mở thay vì bọc cột ngày trong YEAR().
3. Tổng hợp FactSales và FactPayments riêng về Order ID trước khi join.
4. Kiểm tra partition/index và execution plan.
5. Chọn khóa join đúng, kiểm tra cardinality.
6. Đối soát số dòng và tổng trước/sau thay đổi.

### Bài 7

- Đưa dữ liệu vào Excel Table.
- Dùng Power Query để merge Product dimension một lần trong refresh hoặc dùng Data Model relationship.
- Thay công thức lặp bằng cột tính ổn định ở Power Query nếu phù hợp.
- Thay OFFSET/INDIRECT bằng tham chiếu Table hoặc INDEX khi đáp ứng bài toán.
- Giới hạn phạm vi SUMPRODUCT; dùng SUMIFS cho tổng có điều kiện đơn giản.
- Đối chiếu row count, khóa, tổng tiền và kết quả tra cứu trước/sau.

### Bài 8

1. Cố định cùng kỳ, filter, thời điểm dữ liệu và người dùng.
2. So sánh grain và các dimension được giữ trong aggregate table.
3. Kiểm tra giao dịch đến muộn, cập nhật, hoàn trả và partition chưa refresh.
4. Đối chiếu row count, distinct orders, quantity, gross, discount và net.
5. Drill xuống ngày, khu vực, sản phẩm và Order ID để tìm phần giảm 4%.
6. Chỉ chấp nhận khi variance được giải thích theo định nghĩa đã phê duyệt và không mất dữ liệu cần thiết. Nếu chưa giải thích được, giữ thay đổi ở trạng thái chưa đạt dù dashboard nhanh hơn.

**Ghi nhớ:** Tối ưu bắt đầu từ grain và cardinality. Giữ fact ở đúng mức chi tiết, tránh fan-out, tổng hợp về cùng grain trước khi join, và chọn phép tính đúng cho distinct count, weighted average, ratio và snapshot. Sau mỗi thay đổi SQL, DAX, Excel hoặc mô hình quan hệ, hãy đo lại hiệu năng và đối soát số liệu trước khi chấp nhận.

