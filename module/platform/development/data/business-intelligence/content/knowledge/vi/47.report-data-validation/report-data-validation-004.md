# Kiểm thử phép nối, quan hệ và mức chi tiết của mô hình

## Mục tiêu bài học

Một mô hình dữ liệu có thể trả về tổng doanh thu sai dù từng bảng nguồn đều đúng. Lỗi thường xuất hiện khi ghép các bảng có mức chi tiết khác nhau, khai báo sai quan hệ một-nhiều, hoặc kết hợp hai bảng giao dịch cùng có nhiều dòng cho một khóa. Khi đó phép nối có thể nhân bản bản ghi (fanout), làm tăng doanh thu, số lượng, số đơn hoặc các chỉ tiêu tổng hợp.

Trước khi tạo dashboard, cần xác định grain của từng bảng, khóa chính, khóa ngoại và cardinality của quan hệ. Sau đó kiểm tra kết quả trước và sau join bằng các phép đếm, tổng hợp và đối soát ở đúng grain.

Bài học này hướng dẫn **kiểm thử phép nối, quan hệ và mức chi tiết của mô hình**. Bạn sẽ dùng ví dụ Orders, Order Lines và Payments để nhận diện fanout, kiểm tra khóa trùng và khóa mồ côi, chọn cách kết hợp bảng phù hợp, phân biệt relationship với physical join trong các công cụ BI và thiết kế bộ kiểm thử trước khi phát hành báo cáo.

Sau bài học, bạn có thể:

- Viết grain statement cho từng bảng và từng measure.
- Phân biệt fact table, dimension table, bridge table và aggregate table.
- Xác định primary key, foreign key và cardinality.
- Kiểm tra khóa trùng, khóa NULL và foreign key không khớp.
- Phân biệt quan hệ one-to-one, one-to-many, many-to-one và many-to-many.
- Giải thích fanout và cách nó làm nhân bản measure.
- Nhận diện chasm trap khi kết hợp nhiều fact table.
- Chọn giữa join vật lý, relationship logic, bridge table và aggregate trước khi join.
- Kiểm thử quan hệ trong Power BI, Tableau, Looker và Excel Data Model.
- Viết SQL kiểm tra row count, duplicate key, orphan key và tổng measure.
- Đối soát kết quả ở grain gốc và grain báo cáo.
- Lập checklist kiểm thử mô hình trước khi phát hành dashboard.

Bài thuộc chương **Kiểm tra số liệu** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Một cửa hàng có bảng Orders ở grain một dòng mỗi đơn, Order Lines ở grain một dòng mỗi sản phẩm trong đơn và Payments ở grain một dòng mỗi giao dịch thanh toán. Người quản lý muốn xem doanh thu, số đơn, sản phẩm bán ra và tiền đã thu theo khu vực. Các bảng nguồn đã được đối soát riêng; nhiệm vụ là bảo đảm phép nối không làm nhân bản số liệu.

## 1. Grain là nền tảng của mô hình dữ liệu

### 1.1. Grain là gì?

Grain (mức chi tiết) mô tả một dòng trong bảng đại diện cho điều gì. Cần viết grain thành một câu cụ thể, có thể kiểm chứng.

Ví dụ:

- Orders: một dòng cho một Order ID.
- Order Lines: một dòng cho một Line ID trong một Order ID.
- Payments: một dòng cho một Payment ID.
- Customers: một dòng cho một Customer ID.
- Daily Sales: một dòng cho một ngày, khu vực và kênh bán.

Không mô tả grain bằng câu mơ hồ như “bảng chứa thông tin đơn hàng”. Hãy xác định chính xác khóa và ý nghĩa của mỗi dòng.

### 1.2. Vì sao grain quyết định phép tổng hợp?

Nếu Order Total được lưu một lần trong bảng Orders, SUM(Order Total) hợp lệ ở grain đơn hàng.

Nếu join Orders với Order Lines, một đơn có nhiều dòng sản phẩm. Order Total sẽ lặp lại theo số dòng hàng. SUM(Order Total) sau join có thể lớn hơn tổng ban đầu.

Ngược lại, Line Revenue thuộc grain dòng hàng. Tổng Line Revenue có thể được cộng sau khi join với Orders nếu quan hệ và filter không làm nhân bản từng dòng hàng.

Một measure chỉ có ý nghĩa khi grain của trường nguồn và cách kết hợp bảng được hiểu đúng.

### 1.3. Grain statement cho measure

| Measure | Grain nguồn | Phép tính |
|---|---|---|
| Order Count | Một dòng mỗi Order ID | Đếm Order ID phân biệt |
| Order Revenue | Một dòng mỗi Order ID | Cộng Order Total |
| Units Sold | Một dòng mỗi Order Line | Cộng Quantity |
| Payment Collected | Một dòng mỗi Payment ID | Cộng Payment Amount đã settled |
| Average Order Value | Một dòng mỗi Order ID | Tổng doanh thu đơn / số đơn hợp lệ |

Nếu measure lấy từ nhiều bảng, phải xác định phép tổng hợp ở từng bảng trước khi kết hợp.

## 2. Bộ dữ liệu mẫu

### 2.1. Bảng Orders

Một dòng mỗi Order ID.

| Order ID | Order Date | Customer ID | Region | Status | Order Total |
|---|---|---|---|---|---:|
| O101 | 2026-01-02 | C01 | North | completed | 300 |
| O102 | 2026-01-03 | C02 | South | completed | 150 |
| O103 | 2026-01-04 | C01 | North | cancelled | 0 |
| O104 | 2026-01-05 | C03 | East | completed | 250 |

Tổng số đơn là 4; số đơn completed là 3; doanh thu đơn completed là 700.

### 2.2. Bảng Order Lines

Một dòng mỗi dòng sản phẩm trong đơn. Khóa tự nhiên của ví dụ là cặp Order ID và Line ID.

| Order ID | Line ID | Product ID | Quantity | Unit Price | Line Revenue |
|---|---:|---|---:|---:|---:|
| O101 | 1 | P01 | 2 | 100 | 200 |
| O101 | 2 | P02 | 1 | 100 | 100 |
| O102 | 1 | P01 | 1 | 150 | 150 |
| O104 | 1 | P03 | 1 | 250 | 250 |

Tổng Line Revenue là 700. Order O101 có hai dòng hàng; các đơn còn lại trong bảng ví dụ có một dòng.

### 2.3. Bảng Payments

Một dòng mỗi giao dịch thanh toán. Khóa chính là Payment ID; Order ID là khóa ngoại.

| Payment ID | Order ID | Payment Date | Status | Payment Amount |
|---|---|---|---|---:|
| P9001 | O101 | 2026-01-02 | settled | 200 |
| P9002 | O101 | 2026-01-02 | settled | 100 |
| P9003 | O102 | 2026-01-03 | settled | 150 |
| P9004 | O104 | 2026-01-05 | settled | 250 |

Tổng payment đã settled là 700. Order O101 có hai giao dịch thanh toán.

### 2.4. Kết quả đối soát tại grain gốc

| Chỉ tiêu | Kết quả đúng |
|---|---:|
| Tổng số Orders | 4 |
| Completed Orders | 3 |
| Completed Order Revenue | 700 |
| Order Lines | 4 |
| Units Sold | 5 |
| Line Revenue | 700 |
| Settled Payments | 4 |
| Payment Collected | 700 |

Các tổng này là baseline để kiểm tra phép nối. Nếu kết quả sau join khác baseline, cần xác định nguyên nhân trước khi đưa vào dashboard.

## 3. Khóa và cardinality

### 3.1. Primary key

Primary key nhận diện duy nhất một dòng trong bảng.

Ví dụ:

- Orders: Order ID.
- Order Lines: Order ID + Line ID, hoặc Line ID nếu Line ID được bảo đảm duy nhất toàn bảng.
- Payments: Payment ID.
- Customers: Customer ID.

Một primary key hợp lệ phải duy nhất và không NULL. Nếu bảng Order Lines chỉ có Line ID lặp giữa các đơn, dùng riêng Line ID làm primary key sẽ sai.

### 3.2. Foreign key

Foreign key tham chiếu khóa của bảng khác.

Ví dụ:

- Orders.Customer ID tham chiếu Customers.Customer ID.
- Order Lines.Order ID tham chiếu Orders.Order ID.
- Payments.Order ID tham chiếu Orders.Order ID.

Foreign key không khớp có thể khiến join làm mất bản ghi hoặc tạo nhóm Unknown/NULL. Cần kiểm tra số khóa mồ côi trước khi phát hành.

### 3.3. Các kiểu cardinality

| Cardinality | Ý nghĩa | Ví dụ |
|---|---|---|
| One-to-one | Mỗi dòng bên A khớp tối đa một dòng bên B và ngược lại | Hồ sơ nhân viên và bảng thông tin bổ sung đã chuẩn hóa |
| One-to-many | Một dòng bên A khớp nhiều dòng bên B | Một Order có nhiều Order Lines |
| Many-to-one | Nhiều dòng bên A cùng tham chiếu một dòng bên B | Nhiều Orders thuộc một Customer |
| Many-to-many | Một dòng bên A có thể liên hệ nhiều dòng bên B và ngược lại | Sản phẩm thuộc nhiều chiến dịch, chiến dịch có nhiều sản phẩm |

Tên one-to-many hay many-to-one phụ thuộc hướng đọc. Hãy luôn ghi rõ phía nào là bảng cha, phía nào là bảng con.

### 3.4. Cardinality thực tế có thể khác cardinality dự kiến

Thiết kế có thể nói mỗi Order ID chỉ có một dòng Orders, nhưng dữ liệu thực tế có thể có bản ghi trùng do ETL retry hoặc lịch sử trạng thái chưa được lọc.

Không khai báo quan hệ dựa trên giả định tài liệu nếu chưa kiểm tra dữ liệu. Hãy kiểm thử cardinality trên chính tập dữ liệu đang dùng.

## 4. Join làm nhân bản dữ liệu như thế nào?

### 4.1. Join Orders với Order Lines

Khi join Orders với Order Lines theo Order ID, O101 xuất hiện hai dòng vì có hai dòng sản phẩm.

| Order ID | Order Total | Line ID | Line Revenue |
|---|---:|---:|---:|
| O101 | 300 | 1 | 200 |
| O101 | 300 | 2 | 100 |
| O102 | 150 | 1 | 150 |
| O104 | 250 | 1 | 250 |

SUM(Order Total) sau join = 300 + 300 + 150 + 250 = 1.000, trong khi tổng doanh thu đúng là 700.

SUM(Line Revenue) vẫn bằng 700 vì mỗi dòng hàng xuất hiện một lần trong phép join này.

### 4.2. Fanout khi join hai bảng con

Nếu tiếp tục join Payments theo Order ID, O101 có hai Order Lines và hai Payments. Kết quả cho O101 có 2 × 2 = 4 dòng.

| Order ID | Order Total | Line ID | Line Revenue | Payment ID | Payment Amount |
|---|---:|---:|---:|---|---:|
| O101 | 300 | 1 | 200 | P9001 | 200 |
| O101 | 300 | 1 | 200 | P9002 | 100 |
| O101 | 300 | 2 | 100 | P9001 | 200 |
| O101 | 300 | 2 | 100 | P9002 | 100 |

Các dòng O102 và O104 mỗi đơn có một dòng hàng và một khoản thanh toán.

Kết quả tổng hợp sau join cả ba bảng:

- Row count của các đơn completed: 6.
- SUM(Order Total): 1.600, thay vì 700.
- SUM(Line Revenue): 1.000, thay vì 700.
- SUM(Payment Amount): 1.000, thay vì 700.

Mỗi bảng nguồn riêng đều đúng. Sai số xuất hiện vì join tạo tích số giữa các dòng con cùng thuộc một đơn.

### 4.3. Fanout không chỉ làm sai tổng tiền

Fanout có thể làm sai:

- COUNT(*) và số giao dịch.
- SUM doanh thu, chi phí hoặc số lượng.
- Average nếu mẫu số bị nhân không đồng đều.
- Tỷ lệ giữa hai measure.
- Phân bổ theo sản phẩm, khu vực hoặc kênh.
- Các subtotal và grand total.

COUNT DISTINCT có thể bảo vệ một phép đếm khóa phân biệt, nhưng không tự sửa SUM ở grain khác. Không dùng COUNT DISTINCT như cách che một mô hình join sai.

## 5. Cách kết hợp bảng an toàn

### 5.1. Giữ fact table ở grain riêng

Orders, Order Lines và Payments là các fact có grain khác nhau. Không ghép tất cả thành một bảng phẳng rồi cộng mọi measure mà không xác định tác động nhân bản.

Có thể giữ các fact riêng và kết nối qua dimension dùng chung như Date, Customer, Product hoặc Region.

### 5.2. Aggregate trước khi join

Nếu báo cáo cần doanh thu và tiền thu theo Order ID, hãy tổng hợp từng bảng con về một dòng mỗi Order ID trước:

~~~sql
WITH lines_by_order AS (
  SELECT
    order_id,
    SUM(line_revenue) AS line_revenue
  FROM analytics.order_lines
  GROUP BY order_id
),
payments_by_order AS (
  SELECT
    order_id,
    SUM(
      CASE WHEN status = 'settled'
           THEN payment_amount ELSE 0 END
    ) AS settled_payment
  FROM analytics.payments
  GROUP BY order_id
)
SELECT
  o.order_id,
  o.region,
  o.status,
  o.order_total,
  l.line_revenue,
  p.settled_payment
FROM analytics.orders AS o
LEFT JOIN lines_by_order AS l
  ON o.order_id = l.order_id
LEFT JOIN payments_by_order AS p
  ON o.order_id = p.order_id;
~~~

Sau khi aggregate, mỗi CTE có tối đa một dòng mỗi Order ID. Join trở thành one-to-one từ Orders sang từng bảng đã tổng hợp, nếu khóa Orders duy nhất.

Vẫn cần kiểm tra rằng mỗi Order ID ở bảng tổng hợp chỉ xuất hiện một lần và các đơn không có dòng con được xử lý theo chính sách.

### 5.3. Dùng bridge table cho many-to-many

Nếu một sản phẩm có thể thuộc nhiều chiến dịch và một chiến dịch có nhiều sản phẩm, tạo bảng bridge:

| Product ID | Campaign ID |
|---|---|
| P01 | C-A |
| P01 | C-B |
| P02 | C-A |
| P03 | C-C |

Bridge thể hiện quan hệ nhiều-nhiều. Khi phân bổ doanh thu theo chiến dịch, cần quy tắc phân bổ:

- Chia đều cho các chiến dịch.
- Theo trọng số đã được phê duyệt.
- Ghi nhận toàn bộ doanh thu cho từng chiến dịch nếu KPI là reach/attribution có chủ đích, nhưng không cộng các dòng thành tổng doanh thu công ty.

Nếu dùng allocation weight, tổng trọng số của mỗi sản phẩm hoặc đơn cần đạt 1 theo định nghĩa phân bổ. Nếu không, tổng phân bổ có thể lớn hơn hoặc nhỏ hơn doanh thu nguồn.

### 5.4. Dùng conformed dimensions

Khi nhiều fact table cần phân tích cùng theo ngày, sản phẩm hoặc khu vực, dùng dimension dùng chung có khóa ổn định.

Ví dụ:

- Fact Orders nối tới Dim Date và Dim Region.
- Fact Payments nối tới Dim Date và Dim Region theo vai trò phù hợp.
- Fact Returns nối tới Dim Date, Dim Product và Dim Region.

Không nối trực tiếp hai fact table chỉ vì chúng cùng có cột Date hoặc Region. Kết nối qua dimension chung hoặc tổng hợp từng fact về cùng grain.

## 6. Chasm trap và nhiều fact table

### 6.1. Chasm trap là gì?

Chasm trap xảy ra khi một dimension hoặc bảng trung gian được nối với nhiều bảng fact có quan hệ một-nhiều, làm các dòng của một fact bị nhân bản bởi fact khác.

Ví dụ Orders và Returns đều liên quan tới Customer. Một khách hàng có nhiều đơn và nhiều phiếu trả hàng. Nếu nối Orders với Returns trực tiếp qua Customer ID, mỗi đơn có thể ghép với mỗi phiếu trả của khách hàng đó.

### 6.2. Ví dụ

Customer C01 có:

- 3 Orders.
- 2 Return records.

Join trực tiếp theo Customer ID tạo 3 × 2 = 6 dòng. Tổng Order Revenue và Return Amount đều bị lặp.

### 6.3. Cách xử lý

- Giữ Orders và Returns là hai fact riêng.
- Dùng Dim Customer làm dimension chung.
- Aggregate mỗi fact theo Customer, Month hoặc grain báo cáo trước khi kết hợp.
- Nếu cần phân tích quan hệ ở cấp Order, dùng Order ID làm khóa nối đúng nghiệp vụ.
- Kiểm tra measure sau khi thêm dimension từ fact khác.

Không xem chung Customer ID là đủ để kết luận hai fact có thể join trực tiếp.

## 7. Kiểm thử khóa chính và khóa ngoại bằng SQL

### 7.1. Tìm khóa trùng trong Orders

~~~sql
SELECT
  order_id,
  COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả kỳ vọng: không có dòng nào nếu grain Orders là một dòng mỗi Order ID.

### 7.2. Tìm khóa NULL

~~~sql
SELECT COUNT(*) AS null_order_id_count
FROM analytics.orders
WHERE order_id IS NULL;
~~~

Kết quả kỳ vọng: 0.

### 7.3. Kiểm tra khóa ghép của Order Lines

~~~sql
SELECT
  order_id,
  line_id,
  COUNT(*) AS row_count
FROM analytics.order_lines
GROUP BY order_id, line_id
HAVING COUNT(*) > 1;
~~~

Nếu khóa chính là cặp Order ID và Line ID, truy vấn không được trả về bản ghi.

### 7.4. Tìm orphan foreign key

~~~sql
SELECT
  l.order_id,
  COUNT(*) AS line_count
FROM analytics.order_lines AS l
LEFT JOIN analytics.orders AS o
  ON l.order_id = o.order_id
WHERE o.order_id IS NULL
GROUP BY l.order_id;
~~~

Kết quả kỳ vọng: không có dòng nào, trừ khi tổ chức có quy tắc lưu dữ liệu mồ côi riêng.

### 7.5. Kiểm tra cardinality theo khóa cha

~~~sql
SELECT
  order_id,
  COUNT(*) AS child_rows
FROM analytics.order_lines
GROUP BY order_id
ORDER BY child_rows DESC;
~~~

Truy vấn này cho biết số dòng con mỗi đơn. Nó giúp xác nhận quan hệ Orders one-to-many Order Lines và phát hiện giá trị bất thường.

## 8. Kiểm thử row count và tổng measure trước/sau join

### 8.1. Baseline ở từng bảng

~~~sql
SELECT
  COUNT(*) AS order_rows,
  COUNT(DISTINCT order_id) AS distinct_orders,
  SUM(CASE WHEN status = 'completed'
           THEN order_total ELSE 0 END) AS completed_revenue
FROM analytics.orders;
~~~

Kết quả kỳ vọng với dữ liệu mẫu:

- order_rows = 4.
- distinct_orders = 4.
- completed_revenue = 700.

### 8.2. Baseline Order Lines

~~~sql
SELECT
  COUNT(*) AS line_rows,
  COUNT(DISTINCT order_id) AS orders_with_lines,
  SUM(line_revenue) AS total_line_revenue,
  SUM(quantity) AS units_sold
FROM analytics.order_lines;
~~~

Kết quả kỳ vọng:

- line_rows = 4.
- orders_with_lines = 3.
- total_line_revenue = 700.
- units_sold = 5.

### 8.3. Baseline Payments

~~~sql
SELECT
  COUNT(*) AS payment_rows,
  COUNT(DISTINCT order_id) AS orders_with_payments,
  SUM(CASE WHEN status = 'settled'
           THEN payment_amount ELSE 0 END) AS settled_amount
FROM analytics.payments;
~~~

Kết quả kỳ vọng:

- payment_rows = 4.
- orders_with_payments = 3.
- settled_amount = 700.

### 8.4. So sánh sau join

~~~sql
SELECT
  COUNT(*) AS joined_rows,
  COUNT(DISTINCT o.order_id) AS distinct_orders,
  SUM(o.order_total) AS joined_order_total,
  SUM(l.line_revenue) AS joined_line_revenue,
  SUM(p.payment_amount) AS joined_payment_amount
FROM analytics.orders AS o
JOIN analytics.order_lines AS l
  ON o.order_id = l.order_id
JOIN analytics.payments AS p
  ON o.order_id = p.order_id
WHERE o.status = 'completed'
  AND p.status = 'settled';
~~~

Kết quả với dữ liệu mẫu:

- joined_rows = 6.
- distinct_orders = 3.
- joined_order_total = 1.600.
- joined_line_revenue = 1.000.
- joined_payment_amount = 1.000.

Số đơn phân biệt vẫn là 3 nhưng các phép SUM đã sai. Đây là bằng chứng rõ rằng chỉ kiểm tra COUNT DISTINCT không đủ để xác nhận mô hình đúng.

## 9. Kiểm thử tính đầy đủ và tính đúng của quan hệ

### 9.1. Kiểm tra unmatched records

Đếm số Order Lines không có Order tương ứng. Nếu có, tìm nguyên nhân:

- Dữ liệu đến lệch batch.
- Khóa bị sai format.
- Bản ghi cha bị xóa.
- ETL bị lỗi.
- Có dữ liệu lịch sử ngoài phạm vi.

Không tự loại orphan records mà chưa có quy tắc nghiệp vụ.

### 9.2. Kiểm tra duplicate dimension key

Nếu Dim Customer được kỳ vọng một dòng mỗi Customer ID nhưng có nhiều dòng, join với Orders có thể nhân bản đơn.

Nếu bảng dimension lưu lịch sử kiểu SCD Type 2, nhiều dòng cho cùng business key là hợp lệ nhưng cần surrogate key hoặc điều kiện hiệu lực thời gian để chọn đúng phiên bản.

### 9.3. Kiểm tra effective date khi join SCD Type 2

Với dimension có hiệu lực từ ngày bắt đầu đến ngày kết thúc, join fact theo business key và thời điểm giao dịch:

~~~sql
SELECT
  o.order_id,
  c.customer_segment
FROM analytics.orders AS o
JOIN analytics.dim_customer_history AS c
  ON o.customer_id = c.customer_id
 AND o.order_date >= c.valid_from
 AND o.order_date < COALESCE(c.valid_to, DATE '9999-12-31');
~~~

Cần kiểm tra mỗi Order ID khớp đúng một phiên bản dimension. Nếu có hai khoảng hiệu lực chồng lấn, đơn có thể nhân bản; nếu không có khoảng nào khớp, đơn bị thiếu thuộc tính dimension.

### 9.4. Kiểm tra NULL và unknown member

Quyết định rõ cách xử lý khóa NULL:

- Giữ nhóm Unknown.
- Gán surrogate key đặc biệt.
- Loại khỏi một số phân tích có lý do.
- Đưa vào hàng đợi chất lượng dữ liệu.

Không để NULL biến mất âm thầm do INNER JOIN nếu người dùng cần xem đầy đủ giao dịch.

## 10. Kiểm thử trong Power BI

### 10.1. Quan hệ trong Model view

Trong Power BI, kiểm tra:

- Cột phía one có giá trị duy nhất.
- Cột phía many có thể lặp.
- Cardinality đúng với dữ liệu.
- Cross-filter direction phù hợp.
- Relationship active/inactive đúng mục đích.
- Không có đường lọc mơ hồ.

Mô hình star schema thường dễ quản lý: dimension ở phía one, fact ở phía many.

### 10.2. Tránh bidirectional filter tùy tiện

Bidirectional filtering có thể tạo đường truyền filter không mong muốn hoặc ambiguity khi nhiều bảng cùng liên quan.

Chỉ bật khi có nhu cầu nghiệp vụ rõ và đã kiểm thử toàn bộ đường lọc. Ưu tiên single direction từ dimension tới fact trong mô hình thông thường.

### 10.3. Kiểm tra measure sau khi thêm dimension

Tạo measure doanh thu từ Orders. Ghi nhận tổng khi chỉ chọn measure. Sau đó thêm Region, Customer hoặc Product từ các bảng liên quan.

Nếu tổng thay đổi ngoài dự kiến, kiểm tra relationship, duplicate dimension key, filter direction và grain.

### 10.4. Many-to-many

Power BI hỗ trợ many-to-many relationship nhưng cần cân nhắc bridge table và filter propagation. Không chọn many-to-many chỉ để xóa cảnh báo cardinality nếu chưa hiểu đường lọc và cách tính tổng.

## 11. Kiểm thử trong Tableau

### 11.1. Logical relationships

Tableau relationships kết nối các logical tables mà không nhất thiết flatten chúng thành một bảng vật lý ngay từ đầu. Tableau có thể tạo truy vấn phù hợp với các trường được dùng trong visualization và giữ mức chi tiết riêng của logical table.

Vẫn cần khai báo cardinality và referential integrity chính xác. Cấu hình sai có thể ảnh hưởng cách Tableau tối ưu truy vấn.

### 11.2. Physical joins

Physical join kết hợp các bảng thành một row set. Khi bảng có quan hệ one-to-many hoặc many-to-many, số dòng có thể tăng theo số kết hợp.

Dùng physical join khi cần một cấu trúc dòng cụ thể và hiểu rõ tác động lên grain. Kiểm tra row count và measure sau join.

### 11.3. So sánh relationship với join

Relationship giữ các bảng ở mức logical riêng để Tableau quyết định truy vấn theo ngữ cảnh. Physical join tạo kết quả kết hợp ở tầng vật lý.

Không coi relationship là cơ chế tự sửa dữ liệu sai. Khóa trùng, cardinality sai và dữ liệu không đầy đủ vẫn cần được kiểm tra.

## 12. Kiểm thử trong Looker và LookML

### 12.1. Khai báo relationship

Trong Explore, khai báo relationship phản ánh cardinality thật giữa view được join, ví dụ many_to_one hoặc one_to_many.

Ví dụ: khi Explore bắt đầu từ Order Lines và join sang Orders bằng Order ID, quan hệ là many_to_one nếu Orders có đúng một dòng mỗi Order ID. Nếu bắt đầu từ Orders và join sang Order Lines, quan hệ là one_to_many.

Chỉ dùng many_to_one nếu mỗi Order ID có tối đa một dòng trong view Orders.

### 12.2. Primary key

Đánh dấu primary_key: yes trên trường khóa duy nhất của view. Với Order Lines, nếu khóa là cặp Order ID và Line ID, có thể cần một dimension khóa ghép hoặc surrogate key thực sự duy nhất.

Không đánh dấu order_id là primary key trong view Order Lines nếu mỗi đơn có nhiều dòng hàng.

### 12.3. Symmetric aggregates

Looker có thể dùng symmetric aggregates để bảo vệ một số measure khỏi fanout khi primary key, relationship và dialect đáp ứng điều kiện. Cơ chế này không thay thế kiểm tra grain và không sửa được khai báo khóa sai.

Kiểm thử bằng cách chạy measure riêng, thêm field từ view được join, rồi đối chiếu tổng. Xác nhận SQL generated và kết quả theo dialect thực tế.

## 13. Kiểm thử trong Excel Data Model / Power Pivot

### 13.1. Relationship trong Data Model

Excel Data Model thường dùng quan hệ giữa bảng dimension có khóa duy nhất và bảng fact có khóa lặp. Ví dụ:

- Dim Customer[Customer ID] ở phía one.
- Orders[Customer ID] ở phía many.

Bảng phía one phải có giá trị khóa duy nhất. Nếu không, Excel có thể từ chối tạo relationship hoặc yêu cầu mô hình lại.

### 13.2. Nhiều fact table

Không nối trực tiếp Orders với Payments chỉ để đặt hai measure trong cùng PivotTable nếu hai bảng có nhiều dòng cho một Order ID.

Dùng dimension chung hoặc bảng tổng hợp phù hợp. Khi cần quan hệ many-to-many, thiết kế bridge và kiểm tra filter propagation.

### 13.3. Kiểm tra PivotTable

- So sánh tổng measure trước và sau khi thêm dimension.
- Kiểm tra subtotal và grand total.
- Thử lọc một Customer hoặc Region.
- Kiểm tra dòng Unknown/blank.
- Xác nhận relationship active và đúng cột.

## 14. Bộ kiểm thử trước khi phát hành mô hình

Một bộ test tối thiểu nên có:

| Nhóm kiểm thử | Câu hỏi | Kết quả mong đợi |
|---|---|---|
| Grain | Mỗi dòng đại diện cho gì? | Có mô tả rõ và nhất quán |
| Primary key | Khóa có duy nhất, không NULL? | Không có duplicate/NULL ngoài quy tắc |
| Foreign key | Có orphan key không? | Không có hoặc có xử lý được duyệt |
| Cardinality | One/many có đúng dữ liệu? | Phù hợp phân bố khóa |
| Row count | Số dòng thay đổi thế nào sau join? | Có giải thích được |
| Measure reconciliation | Tổng trước/sau join có khớp? | Khớp baseline hoặc có quy tắc |
| Fanout | Một khóa cha có bao nhiêu dòng con? | Không làm nhân bản measure |
| Filter propagation | Filter đi theo hướng nào? | Đúng ý nghĩa nghiệp vụ |
| NULL/Unknown | Bản ghi thiếu dimension được xử lý? | Có quy tắc rõ |
| Time validity | SCD/temporal join khớp đúng phiên bản? | Mỗi fact khớp tối đa một bản ghi hiệu lực |
| Many-to-many | Có bridge và allocation rule? | Tổng phân bổ được kiểm soát |
| Dashboard | Thêm dimension có làm KPI đổi bất thường? | Không có thay đổi ngoài dự kiến |

## 15. Quy trình điều tra khi số liệu sai sau join

1. **Chốt KPI sai:** tên measure, giá trị kỳ vọng, giá trị thực tế và filter.
2. **Xác nhận nguồn:** chạy tổng measure trên bảng gốc ở grain tự nhiên.
3. **Đọc grain:** viết một câu mô tả grain của từng bảng liên quan.
4. **Kiểm tra khóa:** duplicate, NULL và orphan foreign key.
5. **Đo cardinality:** đếm số dòng con trên mỗi khóa cha.
6. **Kiểm tra join path:** xác định bảng nào được nối trực tiếp và theo khóa nào.
7. **Đo row count:** so sánh trước và sau mỗi join.
8. **Kiểm tra fanout:** tìm khóa có nhiều dòng ở cả hai phía.
9. **Tách measure:** kiểm tra từng measure từ fact table riêng.
10. **Thử aggregate trước:** gom bảng con về grain chung rồi join lại.
11. **Kiểm tra filter:** xác nhận filter không loại hoặc nhân bản bản ghi.
12. **Đối soát lại:** so sánh với baseline và ghi kết quả.
13. **Review mô hình:** sửa relationship/cardinality hoặc thiết kế bridge/dimension.
14. **Regression test:** chạy lại các KPI và dashboard phụ thuộc.

## 16. Bài tập thực hành

Dùng bộ dữ liệu Orders, Order Lines và Payments ở mục 2.

### Bài 1 — Viết grain statement

Viết grain của ba bảng Orders, Order Lines và Payments. Xác định primary key và foreign key.

### Bài 2 — Kiểm tra cardinality

Mô tả quan hệ giữa Orders và Order Lines; Orders và Payments. Giải thích vì sao hai quan hệ đều one-to-many từ Orders nhưng không thể join hai bảng con trực tiếp qua Order ID rồi cộng measure.

### Bài 3 — Tính fanout

Khi join Orders, Order Lines và Payments theo Order ID, Order O101 có bao nhiêu dòng? Tính joined row count cho các đơn completed.

### Bài 4 — Tính tổng bị nhân bản

Tính SUM(Order Total), SUM(Line Revenue) và SUM(Payment Amount) sau khi join cả ba bảng. So sánh với tổng đúng tại grain gốc.

### Bài 5 — Viết SQL kiểm tra khóa

Viết truy vấn tìm duplicate Order ID trong Orders và duplicate cặp Order ID + Line ID trong Order Lines.

### Bài 6 — Aggregate trước khi join

Viết CTE tổng hợp Order Lines và Payments về một dòng mỗi Order ID, sau đó join với Orders. Nêu điều kiện để tổng vẫn đúng.

### Bài 7 — Chọn cách mô hình hóa

Một báo cáo cần phân tích Orders và Returns theo Customer và Month. Có nên join trực tiếp hai fact table theo Customer ID không? Đề xuất mô hình phù hợp.

### Bài 8 — Lập test plan đa công cụ

Lập checklist kiểm tra quan hệ và grain trong Power BI, Tableau, Looker hoặc Excel Data Model. Nêu phép đối soát phải thực hiện trước khi phát hành.

## 17. Gợi ý tự đối chiếu

### Bài 1

- Orders: một dòng mỗi Order ID; PK là Order ID.
- Order Lines: một dòng mỗi dòng hàng trong đơn; PK là cặp Order ID + Line ID; Order ID là FK.
- Payments: một dòng mỗi Payment ID; PK là Payment ID; Order ID là FK.

### Bài 2

Orders → Order Lines là one-to-many. Orders → Payments cũng là one-to-many. O101 có hai dòng hàng và hai khoản thanh toán. Join hai bảng con cùng lúc tạo 2 × 2 = 4 tổ hợp cho O101, làm lặp measure của mỗi bảng con.

### Bài 3

O101 có 2 × 2 = 4 dòng. O102 có 1 × 1 = 1 dòng. O104 có 1 × 1 = 1 dòng. Tổng cho các đơn completed là 6 dòng.

### Bài 4

Sau join:

- SUM(Order Total) = 1.600, đúng phải là 700.
- SUM(Line Revenue) = 1.000, đúng phải là 700.
- SUM(Payment Amount) = 1.000, đúng phải là 700.

Tổng đúng ở từng bảng nguồn là 700. O101 tạo fanout vì hai dòng con ở mỗi bảng.

### Bài 5

Duplicate Orders:

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Duplicate Order Lines:

~~~sql
SELECT order_id, line_id, COUNT(*) AS row_count
FROM analytics.order_lines
GROUP BY order_id, line_id
HAVING COUNT(*) > 1;
~~~

Cả hai truy vấn phải trả về 0 dòng nếu khóa đã khai báo là duy nhất.

### Bài 6

Tổng hợp mỗi bảng con theo Order ID trước khi join:

~~~sql
WITH lines_by_order AS (
  SELECT order_id, SUM(line_revenue) AS line_revenue
  FROM analytics.order_lines
  GROUP BY order_id
),
payments_by_order AS (
  SELECT order_id,
         SUM(CASE WHEN status = 'settled'
                  THEN payment_amount ELSE 0 END) AS settled_payment
  FROM analytics.payments
  GROUP BY order_id
)
SELECT o.order_id, o.order_total,
       l.line_revenue, p.settled_payment
FROM analytics.orders AS o
LEFT JOIN lines_by_order AS l ON o.order_id = l.order_id
LEFT JOIN payments_by_order AS p ON o.order_id = p.order_id;
~~~

Mỗi CTE phải có tối đa một dòng mỗi Order ID; Orders phải duy nhất theo Order ID; phép tổng hợp phải dùng đúng trạng thái và chính sách nghiệp vụ.

### Bài 7

Không join trực tiếp Orders và Returns chỉ bằng Customer ID nếu cả hai có nhiều dòng mỗi khách hàng. Dùng Dim Customer và Dim Date làm dimension chung, giữ hai fact riêng, hoặc aggregate từng fact về Customer × Month trước khi kết hợp.

### Bài 8

Checklist:

- [ ] Grain của từng bảng đã được ghi.
- [ ] PK duy nhất và không NULL.
- [ ] FK không có orphan ngoài quy tắc.
- [ ] Cardinality được kiểm chứng bằng dữ liệu.
- [ ] Row count trước/sau join đã được ghi.
- [ ] Tổng từng measure khớp baseline.
- [ ] Không có fanout hoặc fanout được xử lý đúng.
- [ ] Filter direction và join path đúng.
- [ ] Many-to-many có bridge và allocation rule.
- [ ] SCD/temporal join khớp đúng một phiên bản.
- [ ] Dashboard giữ KPI ổn định khi thêm dimension.
- [ ] Kết quả được đối soát và review trước phát hành.

## Ghi nhớ để áp dụng

Grain trả lời câu hỏi một dòng dữ liệu đại diện cho điều gì. Primary key nhận diện dòng; foreign key nối bảng; cardinality mô tả số dòng có thể khớp ở hai phía. Khi hai bảng con cùng có nhiều dòng cho một khóa cha, join trực tiếp có thể tạo fanout và làm nhân bản measure.

Hãy kiểm tra khóa, cardinality, row count và tổng measure ở grain gốc trước khi tin vào dashboard. Khi kết hợp nhiều fact table, ưu tiên dimension dùng chung, bridge table có quy tắc phân bổ hoặc aggregate từng fact về cùng grain trước khi join. Các cơ chế relationship trong Power BI, Tableau, Looker hay Excel hỗ trợ mô hình hóa nhưng không thay thế kiểm thử dữ liệu thực tế.

Trước khi phát hành, hãy xác nhận: **grain từng bảng đã rõ chưa? khóa có duy nhất không? quan hệ có đúng cardinality không? join có làm tăng số dòng ngoài dự kiến không? các measure có khớp baseline không? many-to-many và temporal join đã có quy tắc chưa?**
