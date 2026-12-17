# Looker · Mô hình hóa đơn hàng và dòng hàng bằng các view có khóa đã kiểm chứng

## 1. Mục tiêu dự án

Một hệ thống bán hàng thường lưu thông tin ở ít nhất hai mức chi tiết:

- Bảng Orders: mỗi dòng đại diện cho một đơn hàng.
- Bảng Order Items: mỗi dòng đại diện cho một dòng sản phẩm thuộc đơn hàng.

Một đơn hàng có thể có nhiều dòng sản phẩm. Vì vậy, hai bảng có quan hệ một-nhiều. Nếu mô hình Looker khai báo sai khóa hoặc sai relationship, các phép tổng hợp như doanh số đơn hàng, số đơn và doanh số dòng hàng có thể sai khi người dùng chọn field từ cả hai view.

Dự án này xây dựng hai LookML view có khóa chính đã được kiểm chứng, sau đó tạo Explore cho Orders và Order Items. Người học sẽ xác minh khóa trong database, khai báo primary_key, mô tả quan hệ join, kiểm tra fanout và đối chiếu kết quả Explore với SQL nguồn.

Bài thuộc chương **Dự án BI tự chọn** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau dự án, người học có thể:

1. Phân biệt grain của Orders và Order Items.
2. Xác định khóa chính, khóa ngoại và khóa ghép.
3. Kiểm tra uniqueness, null và referential integrity bằng SQL.
4. Khai báo LookML view với primary_key.
5. Khai báo join relationship đúng theo Explore base view.
6. Giải thích fanout và tác động đến SUM, COUNT và AVG.
7. Sử dụng symmetric aggregates đúng điều kiện.
8. Tạo measure ở đúng grain của từng view.
9. Kiểm tra Explore bằng SQL Runner và generated SQL.
10. Xây dựng bộ kiểm thử và tài liệu bàn giao mô hình.

## 2. Hiểu grain của hai bảng

Grain là ý nghĩa của một dòng trong bảng. Trước khi tạo view, cần viết thành một câu rõ ràng.

| Bảng | Grain | Ví dụ một dòng |
|---|---|---|
| Orders | Một dòng cho một đơn hàng. | Đơn O-1001 có tổng tiền hàng 120. |
| Order Items | Một dòng cho một dòng sản phẩm trong đơn. | Dòng 501 thuộc O-1001, SKU-A, số lượng 2. |

Grain quyết định khóa chính và cách tổng hợp measure.

### 2.1. Grain của Orders

Một đơn hàng có thể có các thuộc tính:

- Order ID.
- Customer ID.
- Order Date.
- Order Status.
- Merchandise Subtotal.
- Shipping Amount.
- Tax Amount.
- Grand Total.

Các thuộc tính ở cấp đơn hàng không được lặp lại theo từng sản phẩm trong bảng Orders.

### 2.2. Grain của Order Items

Một dòng sản phẩm có thể có:

- Order Item ID.
- Order ID.
- Product ID.
- Quantity.
- Unit Price.
- Discount Amount.
- Line Net Amount.

Một đơn có thể có nhiều Order Item ID. Một sản phẩm cũng có thể xuất hiện nhiều lần trong cùng đơn nếu khách mua ở các dòng riêng biệt hoặc có mức giá/chiết khấu khác nhau.

Vì vậy, Product ID không phải khóa chính của Order Items. Order ID cũng không phải khóa chính của Order Items.

### 2.3. Không nhầm Order Total với Line Amount

Order Total thuộc grain đơn hàng. Line Net Amount thuộc grain dòng sản phẩm.

Nếu một đơn có 3 dòng hàng và Order Total là 120, không được lặp 120 trên cả 3 dòng rồi SUM thành 360.

Khi cần so sánh header với line items, hãy dùng Merchandise Subtotal nếu đây là phần tổng tiền hàng tương ứng. Shipping, tax và các khoản điều chỉnh khác cần được tách riêng theo định nghĩa nguồn.

## 3. Bộ dữ liệu thực hành

Dự án dùng bộ dữ liệu minh họa nhỏ để người học có thể tự tính kết quả.

### 3.1. Bảng Orders

| Order ID | Order Date | Customer ID | Status | Merchandise Subtotal |
|---|---|---|---|---:|
| 1001 | 2025-02-03 | C01 | completed | 120 |
| 1002 | 2025-02-05 | C02 | completed | 70 |
| **Tổng** | | | | **190** |

### 3.2. Bảng Order Items

| Order Item ID | Order ID | Product ID | Quantity | Unit Price | Discount | Line Net Amount |
|---|---|---|---:|---:|---:|---:|
| 501 | 1001 | SKU-A | 2 | 30 | 0 | 60 |
| 502 | 1001 | SKU-B | 1 | 60 | 0 | 60 |
| 503 | 1002 | SKU-A | 1 | 30 | 0 | 30 |
| 504 | 1002 | SKU-C | 2 | 20 | 0 | 40 |
| **Tổng** | | | **6** | | | **190** |

Trong bộ dữ liệu này:

- Có 2 đơn hàng.
- Có 4 dòng hàng.
- Tổng số lượng sản phẩm là 6.
- Merchandise Subtotal ở Orders là 190.
- Tổng Line Net Amount ở Order Items là 190.

Giả định Line Net Amount đã được tính theo công thức:

\[
Line\ Net\ Amount = Quantity \times Unit\ Price - Discount
\]

Bộ dữ liệu này không bao gồm shipping, tax hoặc refund. Khi dùng dữ liệu thực, phải xác định rõ các khoản đó có nằm trong subtotal hay không.

## 4. Xác định khóa trước khi viết LookML

Không khai báo primary_key chỉ vì một cột có tên id. Cần kiểm chứng dữ liệu thực.

### 4.1. Khóa chính của Orders

Ứng viên khóa chính là Order ID.

Điều kiện:

- Không NULL.
- Mỗi giá trị chỉ xuất hiện một lần.
- Ổn định giữa các lần nạp dữ liệu.
- Đại diện cho đúng một đơn hàng trong phạm vi bảng.

Nếu dữ liệu hợp nhất từ nhiều hệ thống, Order ID có thể chỉ duy nhất trong từng source system hoặc từng tenant. Khi đó, khóa có thể cần thêm Source System hoặc Tenant ID.

### 4.2. Khóa chính của Order Items

Ứng viên khóa chính là Order Item ID.

Điều kiện:

- Không NULL.
- Không trùng.
- Không thay đổi khi dòng hàng được cập nhật.
- Đại diện cho đúng một dòng hàng.

Nếu nguồn không có Order Item ID, có thể xem xét khóa ghép như Order ID + Line Number, nhưng phải chứng minh tổ hợp này duy nhất và không NULL.

Không tự chọn Order ID + Product ID nếu một sản phẩm có thể xuất hiện hai lần trong cùng đơn.

### 4.3. Khóa ngoại

Order Items có cột Order ID tham chiếu Orders.Order ID.

Điều kiện:

- Mỗi dòng hàng hợp lệ phải có Order ID.
- Order ID phải tồn tại trong Orders.
- Kiểu dữ liệu và quy tắc chuẩn hóa giống nhau.
- Không có khoảng trắng hoặc khác biệt định dạng làm join thất bại.

Khóa ngoại có thể được kiểm soát bằng constraint ở database hoặc bằng kiểm thử dữ liệu trong pipeline. LookML không tự tạo constraint cho database.

## 5. Kiểm tra khóa bằng SQL

Chạy các truy vấn trong database hoặc SQL Runner trước khi khai báo primary_key.

### 5.1. Kiểm tra tổng quan Orders

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(order_id) AS non_null_order_ids,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM analytics.orders;
~~~

Với khóa chính hợp lệ, ba kết quả cần thỏa:

- row_count = non_null_order_ids.
- non_null_order_ids = distinct_order_ids.

### 5.2. Tìm Order ID NULL hoặc trùng

~~~sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING order_id IS NULL
    OR COUNT(*) > 1;
~~~

Kết quả mong đợi: không có dòng nào.

### 5.3. Kiểm tra Order Item ID

~~~sql
SELECT
    order_item_id,
    COUNT(*) AS row_count
FROM analytics.order_items
GROUP BY order_item_id
HAVING order_item_id IS NULL
    OR COUNT(*) > 1;
~~~

Kết quả mong đợi: không có dòng nào.

### 5.4. Kiểm tra khóa ngoại Order ID

~~~sql
SELECT
    oi.order_item_id,
    oi.order_id
FROM analytics.order_items oi
LEFT JOIN analytics.orders o
    ON oi.order_id = o.order_id
WHERE oi.order_id IS NULL
   OR o.order_id IS NULL;
~~~

Kết quả mong đợi: không có dòng nào nếu mọi dòng hàng phải thuộc một đơn hợp lệ.

Nếu có orphan rows, cần xác định đó là dữ liệu đến trước, dữ liệu lỗi hay đơn đã bị xóa. Không bỏ qua lỗi bằng cách đổi join sang INNER chỉ để dashboard không hiển thị dòng mồ côi.

### 5.5. Kiểm tra khóa ghép khi không có ID dòng hàng

Nếu dự kiến dùng Order ID + Line Number:

~~~sql
SELECT
    order_id,
    line_number,
    COUNT(*) AS row_count
FROM analytics.order_items
GROUP BY order_id, line_number
HAVING order_id IS NULL
    OR line_number IS NULL
    OR COUNT(*) > 1;
~~~

Kết quả phải rỗng trước khi dùng tổ hợp này làm primary key.

## 6. Kiểm tra quan hệ một-nhiều

Với mô hình mẫu:

- Orders có 2 dòng.
- Order Items có 4 dòng.
- Order 1001 có 2 dòng hàng.
- Order 1002 có 2 dòng hàng.

SQL đếm số dòng hàng theo đơn:

~~~sql
SELECT
    o.order_id,
    COUNT(oi.order_item_id) AS item_count,
    SUM(oi.quantity) AS total_quantity,
    SUM(oi.line_net_amount) AS line_net_amount
FROM analytics.orders o
LEFT JOIN analytics.order_items oi
    ON o.order_id = oi.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

Kết quả mong đợi:

| Order ID | Item Count | Total Quantity | Line Net Amount |
|---|---:|---:|---:|
| 1001 | 2 | 3 | 120 |
| 1002 | 2 | 3 | 70 |

Mỗi Order ID xuất hiện một lần ở bảng Orders, nhưng có thể xuất hiện nhiều lần ở Order Items. Đó là quan hệ one-to-many từ Orders sang Order Items.

## 7. Khai báo LookML view cho Orders

Tạo view đại diện bảng Orders.

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: number
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: merchandise_subtotal {
    type: number
    sql: ${TABLE}.merchandise_subtotal ;;
    value_format_name: decimal_2
  }

  measure: order_count {
    type: count
    drill_fields: [order_id, order_date_date, customer_id, status]
  }

  measure: merchandise_sales {
    type: sum
    sql: ${TABLE}.merchandise_subtotal ;;
    value_format_name: decimal_2
  }
}
~~~

Các điểm cần chú ý:

- primary_key: yes khai báo Order ID là khóa chính của view.
- Khóa phải duy nhất và không NULL trong dữ liệu thực.
- measure merchandise_sales tổng hợp ở grain đơn hàng.
- order_count đếm số đơn ở grain Orders.
- order_date là dimension_group để Looker tạo các timeframe.

Nếu Order ID là chuỗi như SO-1001, đổi type thành string. Không ép ID dạng chuỗi thành số nếu có ký tự hoặc số 0 ở đầu.

## 8. Khai báo LookML view cho Order Items

Tạo view cho dòng hàng.

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    primary_key: yes
    type: number
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    type: number
    sql: ${TABLE}.order_id ;;
  }

  dimension: product_id {
    type: string
    sql: ${TABLE}.product_id ;;
  }

  dimension: quantity {
    type: number
    sql: ${TABLE}.quantity ;;
  }

  dimension: unit_price {
    type: number
    sql: ${TABLE}.unit_price ;;
    value_format_name: decimal_2
  }

  dimension: discount_amount {
    type: number
    sql: ${TABLE}.discount_amount ;;
    value_format_name: decimal_2
  }

  dimension: line_net_amount {
    type: number
    sql: ${TABLE}.line_net_amount ;;
    value_format_name: decimal_2
  }

  measure: line_count {
    type: count
    drill_fields: [order_item_id, order_id, product_id]
  }

  measure: total_quantity {
    type: sum
    sql: ${TABLE}.quantity ;;
  }

  measure: line_sales {
    type: sum
    sql: ${TABLE}.line_net_amount ;;
    value_format_name: decimal_2
  }

  measure: distinct_order_count {
    type: count_distinct
    sql: ${order_id} ;;
  }
}
~~~

Order Item ID là khóa chính ở grain dòng hàng. Order ID chỉ là khóa ngoại nên không khai báo primary_key trong view Order Items.

Measure line_sales cộng giá trị từng dòng. Measure distinct_order_count đếm số đơn khác nhau có dòng hàng trong filter context hiện tại.

Nếu bảng thực tế không có line_net_amount, có thể tạo dimension tính từ quantity, unit_price và discount_amount. Cần xác nhận discount được lưu theo số tiền hay tỷ lệ phần trăm trước khi viết công thức.

## 9. Tạo Explore bắt đầu từ Orders

Nếu người dùng thường bắt đầu bằng câu hỏi về đơn hàng, tạo Explore có base view là Orders.

~~~lookml
explore: orders {
  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
  }
}
~~~

Ý nghĩa:

- Orders là view bên trái và là base view của Explore.
- Một Order có thể có nhiều Order Items.
- left_outer giữ đơn hàng ngay cả khi chưa có dòng hàng khớp.
- relationship: one_to_many mô tả quan hệ từ Orders tới Order Items.
- sql_on nối Order ID của Orders với Order ID trong Order Items.

Với bộ dữ liệu mẫu, Explore này có thể hiển thị cả chỉ số đơn hàng và chỉ số dòng hàng.

### 9.1. Vì sao phải khai báo relationship?

relationship cho Looker biết mức độ nhân bản có thể xảy ra khi join. Looker dùng thông tin này để lựa chọn cách tính aggregation phù hợp.

Không khai báo relationship sẽ khiến Looker dùng mặc định many_to_one. Mặc định đó không đúng với Explore bắt đầu từ Orders và join Order Items trong ví dụ này.

Không chọn one_to_many chỉ vì tên bảng nghe giống vậy. Relationship phải được xác định theo chiều từ base Explore sang view được join và dựa trên dữ liệu đã kiểm chứng.

## 10. Tạo Explore bắt đầu từ Order Items

Nếu người dùng thường phân tích sản phẩm, số lượng và doanh số dòng hàng, có thể tạo Explore bắt đầu từ Order Items rồi join Orders.

~~~lookml
explore: order_items {
  join: orders {
    type: left_outer
    relationship: many_to_one
    sql_on: ${order_items.order_id} = ${orders.order_id} ;;
  }
}
~~~

Ở đây, chiều quan hệ đổi lại:

- Một dòng Order Items thuộc về một Orders.
- Nhiều dòng hàng có thể trỏ tới cùng một Order.
- Từ Order Items sang Orders là many_to_one.

Hai Explore mô tả cùng một quan hệ vật lý nhưng có base view khác nhau, vì vậy relationship được khai báo theo chiều khác nhau.

Không tạo cả hai Explore nếu người dùng không cần hai góc phân tích. Mỗi Explore bổ sung thêm bề mặt truy vấn và cần được kiểm thử.

## 11. Hiểu fanout khi join

Fanout xảy ra khi một dòng ở phía một bị lặp lại thành nhiều dòng sau join với phía nhiều.

Trong bộ dữ liệu mẫu:

- Order 1001 có Merchandise Subtotal = 120 và 2 dòng hàng.
- Order 1002 có Merchandise Subtotal = 70 và 2 dòng hàng.

Sau join Orders với Order Items, bảng kết quả có 4 dòng. Giá trị subtotal ở mỗi đơn bị lặp theo số dòng hàng.

| Order ID | Merchandise Subtotal | Order Item ID |
|---|---:|---:|
| 1001 | 120 | 501 |
| 1001 | 120 | 502 |
| 1002 | 70 | 503 |
| 1002 | 70 | 504 |

Nếu chạy SUM trên bảng join thô mà không xử lý fanout:

\[
120 + 120 + 70 + 70 = 380
\]

Trong khi tổng doanh số cấp đơn đúng là:

\[
120 + 70 = 190
\]

Measure line_sales ở grain Order Items vẫn cộng đúng 190 vì mỗi dòng hàng chỉ xuất hiện một lần trong join này.

Đây là lý do phải khai báo khóa chính và relationship đúng để Looker có thể tính aggregation chính xác.

## 12. Symmetric aggregates trong Looker

Symmetric aggregates là cơ chế Looker dùng để tính các phép tổng hợp đúng khi join có thể làm nhân dòng.

Trong ví dụ:

- Orders có khóa Order ID.
- Order Items có khóa Order Item ID.
- Relationship được khai báo one_to_many.
- Database dialect hỗ trợ symmetric aggregates.
- Symmetric aggregates không bị tắt trong Explore.

Looker có thể nhận biết Merchandise Subtotal là thuộc tính của đơn hàng, không phải thuộc tính của từng dòng hàng, và chỉ tính mỗi Order ID một lần trong phép tổng hợp.

### 12.1. Điều kiện bắt buộc

Để các measure đi qua join một cách chính xác:

1. Mỗi view tham gia join cần có primary key.
2. Giá trị primary key phải duy nhất và không NULL.
3. relationship phải khai báo đúng.
4. Database dialect phải hỗ trợ symmetric aggregates.
5. Cấu hình Explore không được tắt cơ chế này nếu muốn dựa vào nó.

LookML khai báo primary_key không làm sạch dữ liệu và không tự tạo unique constraint trong database. Nếu khóa có duplicate hoặc NULL, truy vấn có thể báo lỗi hoặc trả kết quả không đáng tin cậy.

### 12.2. Không xem symmetric aggregates là lý do bỏ qua mô hình tốt

Cơ chế này bảo vệ aggregation trước fanout trong các trường hợp được hỗ trợ, nhưng không thay thế:

- Kiểm tra khóa.
- Xác định grain.
- Khai báo relationship.
- Chuẩn hóa dữ liệu.
- Thiết kế measure đúng nghiệp vụ.
- Đối soát kết quả với nguồn.

Nếu dialect không hỗ trợ symmetric aggregates hoặc Explore tắt cơ chế này, join fanout có thể khiến các measure bị loại khỏi field picker hoặc không được phép tính qua join. Cần thiết kế lại Explore, dùng aggregate table hoặc truy vấn ở grain phù hợp.

## 13. Định nghĩa measure đúng grain

Mỗi measure phải thuộc về một grain rõ ràng.

| Measure | View | Grain |
|---|---|---|
| Order Count | orders | Đơn hàng |
| Merchandise Sales | orders | Đơn hàng |
| Line Count | order_items | Dòng hàng |
| Total Quantity | order_items | Dòng hàng |
| Line Sales | order_items | Dòng hàng |
| Distinct Order Count | order_items | Đơn hàng khác nhau có dòng hàng |

### 13.1. Tránh cộng dimension thay vì measure

Một dimension kiểu number chỉ mô tả giá trị trên từng dòng. Nó không tự trở thành measure có phép tổng hợp đúng.

Dùng measure type: sum, count, count_distinct hoặc kiểu phù hợp. Không yêu cầu analyst kéo dimension tiền vào Explore rồi tự suy đoán cách tổng hợp.

### 13.2. Count đơn hàng từ Order Items

Nếu Explore bắt đầu từ Order Items, type: count đếm số dòng hàng, không phải số đơn.

Để đếm số đơn có dòng hàng, dùng count_distinct trên Order ID hoặc measure ở view Orders được join đúng cách.

Trong ví dụ:

- Line Count = 4.
- Distinct Order Count = 2.
- Order Count = 2.

Hai measure có cùng kết quả ở ví dụ này không có nghĩa chúng cùng ý nghĩa. Khi một đơn có nhiều dòng hàng, Line Count sẽ lớn hơn Order Count.

## 14. Kiểm tra kết quả Explore

Sau khi tạo views và Explore:

1. Validate LookML.
2. Mở Explore Orders.
3. Chọn Orders Order ID và Merchandise Sales.
4. Thêm Order Items Order Item ID và Line Sales.
5. Chạy query.
6. So sánh tổng với SQL nguồn.
7. Thử lọc theo Order ID.
8. Thử lọc theo Product ID.
9. Thử chỉ chọn field từ Orders.
10. Thử chỉ chọn field từ Order Items.
11. Kiểm tra SQL được Looker sinh ra.
12. Kiểm tra warning hoặc lỗi về primary key và symmetric aggregates.

### 14.1. Kết quả mong đợi

Với bộ dữ liệu thực hành:

| Chỉ số | Kết quả |
|---|---:|
| Order Count | 2 |
| Merchandise Sales | 190 |
| Line Count | 4 |
| Total Quantity | 6 |
| Line Sales | 190 |
| Distinct Order Count từ Order Items | 2 |

Khi nhóm theo Order ID:

| Order ID | Merchandise Sales | Line Count | Total Quantity | Line Sales |
|---|---:|---:|---:|---:|
| 1001 | 120 | 2 | 3 | 120 |
| 1002 | 70 | 2 | 3 | 70 |
| **Total** | **190** | **4** | **6** | **190** |

Nếu Merchandise Sales hiển thị 380, kiểm tra primary key, relationship, dialect support và symmetric aggregates trước khi sửa measure bằng workaround.

## 15. Đối soát header với line items

Tổng Merchandise Subtotal ở Orders nên khớp tổng Line Net Amount ở Order Items nếu cả hai cùng định nghĩa và không có khoản chênh lệch hợp lệ.

Truy vấn kiểm tra:

~~~sql
SELECT
    o.order_id,
    o.merchandise_subtotal,
    COALESCE(SUM(oi.line_net_amount), 0) AS line_total,
    o.merchandise_subtotal
      - COALESCE(SUM(oi.line_net_amount), 0) AS variance
FROM analytics.orders o
LEFT JOIN analytics.order_items oi
    ON o.order_id = oi.order_id
GROUP BY
    o.order_id,
    o.merchandise_subtotal
HAVING ABS(
    o.merchandise_subtotal
      - COALESCE(SUM(oi.line_net_amount), 0)
) > 0.01;
~~~

Với bộ dữ liệu mẫu, kết quả mong đợi là không có dòng nào.

Tolerance 0.01 chỉ là ví dụ. Hãy chọn mức sai lệch phù hợp với currency, precision và quy tắc làm tròn.

Nếu tổng header và line không khớp, kiểm tra:

- Discount có được trừ ở cả hai phía hay không.
- Shipping và tax có nằm trong header total không.
- Có phí hoặc adjustment ở cấp đơn không.
- Có dòng hàng bị thiếu hoặc duplicate không.
- Refund và cancellation có đang được xử lý khác nhau không.
- Hai bảng có cùng snapshot hoặc thời điểm cập nhật không.

Không sửa dữ liệu để ép hai tổng bằng nhau nếu chưa hiểu nguyên nhân chênh lệch.

## 16. Xử lý khóa không đơn giản

### 16.1. ID chỉ duy nhất trong từng hệ thống

Nếu hai hệ thống đều có Order ID = 1001, chỉ dùng Order ID có thể nối nhầm đơn.

Có thể cần khóa ghép:

- Source System + Order ID.
- Tenant ID + Order ID.
- Company ID + Order ID.

Tốt nhất tạo surrogate key ổn định ở warehouse nếu mô hình hợp nhất nhiều nguồn.

### 16.2. Khóa ghép trong LookML

Nếu chưa có surrogate key, có thể tạo dimension từ nhiều cột, nhưng biểu thức phải:

- Không NULL.
- Không tạo collision do delimiter.
- Dùng kiểu dữ liệu ổn định.
- Cho ra một giá trị duy nhất trên mọi dòng.

Ví dụ khái niệm:

~~~lookml
dimension: order_item_key {
  primary_key: yes
  type: string
  sql: CONCAT(
    CAST(${TABLE}.source_system AS STRING),
    '|',
    CAST(${TABLE}.order_id AS STRING),
    '|',
    CAST(${TABLE}.line_number AS STRING)
  ) ;;
}
~~~

Cú pháp CAST và CONCAT có thể khác theo SQL dialect. Nếu source_system, order_id hoặc line_number có thể chứa delimiter, cần dùng cách encode không gây collision hoặc tạo key trong warehouse.

### 16.3. Khóa kỹ thuật và khóa nghiệp vụ

Khóa kỹ thuật như Order Item ID thường ổn định và thuận tiện cho join.

Khóa nghiệp vụ như Order Number có thể có ý nghĩa với người dùng nhưng đôi khi được tái sử dụng theo chi nhánh, năm hoặc hệ thống nguồn.

Không chọn khóa chỉ vì nó dễ đọc. Ưu tiên tính duy nhất, không NULL, ổn định và được bảo đảm bởi quy trình dữ liệu.

## 17. Kiểm tra dữ liệu đến muộn và thay đổi khóa

Đơn hàng có thể được nạp trước dòng hàng, hoặc dòng hàng được cập nhật sau khi đơn đã tạo.

Cần xác định:

- Pipeline có cho phép late-arriving rows không?
- Có batch nào nạp lại cùng một Order Item ID không?
- ID có thay đổi sau khi đồng bộ không?
- Có soft delete hoặc hard delete không?
- Khi đơn bị merge hoặc split, khóa cũ được xử lý thế nào?

Looker view chỉ phản ánh dữ liệu trong nguồn tại thời điểm query. Nếu upstream thay đổi khóa hoặc xóa bản ghi, join có thể trở thành orphan hoặc trả kết quả khác.

Nên có kiểm thử định kỳ uniqueness và referential integrity, không chỉ chạy một lần khi tạo model.

## 18. Tối ưu Explore và kiểm soát field

Explore không nên phơi bày mọi cột kỹ thuật nếu người dùng không cần.

Có thể:

- Dùng label dễ hiểu cho field.
- Ẩn field kỹ thuật không phục vụ phân tích.
- Tổ chức group label theo Orders và Order Items.
- Chỉ join view cần thiết.
- Dùng fields để giới hạn field từ view được join.
- Viết description cho primary key, foreign key và measure.
- Tách Explore theo use case khi grain hoặc workload khác nhau.

Ví dụ giới hạn field được đưa vào join:

~~~lookml
explore: orders {
  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    fields: [
      order_item_id,
      product_id,
      quantity,
      line_net_amount
    ]
  }
}
~~~

Tên field và set cần khớp với view thực tế. Nếu muốn giữ field từ Orders và Order Items theo bộ chuẩn, có thể khai báo set trong view rồi tham chiếu set trong join.

Không ẩn primary key khỏi model nếu cơ chế symmetric aggregates cần khóa đó. Có thể ẩn khỏi field picker cho người dùng cuối theo quy tắc phù hợp, nhưng vẫn phải giữ khả năng Looker tham chiếu nội bộ.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| LookML báo non-unique primary key | Khóa bị trùng hoặc NULL. | Chạy truy vấn kiểm tra và sửa upstream/key expression. |
| Measure đơn hàng tăng khi thêm Item ID | Fanout hoặc symmetric aggregates không hoạt động. | Kiểm tra PK hai view, relationship và dialect. |
| Join không tìm thấy đơn | Order ID khác kiểu hoặc không khớp format. | Chuẩn hóa type, trim và source key. |
| Item count thấp hơn nguồn | Inner join làm mất orphan rows hoặc filter. | Kiểm tra left join, FK và điều kiện lọc. |
| Order Count bằng Line Count | Đang dùng measure count ở view Order Items. | Dùng count distinct Order ID hoặc measure từ Orders. |
| Merchandise Sales biến mất khỏi Explore | Join fanout không thể xử lý hoặc thiếu primary key. | Kiểm tra symmetric aggregates và dialect support. |
| Line Sales bị nhân đôi | Order Items có khóa sai hoặc join thêm bảng nhiều-nhiều. | Kiểm tra PK và từng join relationship. |
| Tổng đúng nhưng theo sản phẩm sai | Product ID hoặc dimension join không đúng grain. | Kiểm tra khóa sản phẩm và bridge table. |
| Query chậm sau khi thêm view | Join rộng, field thừa hoặc SQL không tối ưu. | Giới hạn fields, xem generated SQL và execution plan. |
| Relationship khai báo many_to_one nhưng dữ liệu thực one_to_many | Khai báo sai theo chiều Explore hoặc khóa bên joined view không duy nhất. | Xác minh cardinality và khai báo đúng chiều. |

## 20. Bộ kiểm thử nghiệm thu

Trước khi đưa Explore cho analyst, chạy các kiểm thử sau:

### Khóa và quan hệ

- [ ] Orders.order_id không NULL.
- [ ] Orders.order_id duy nhất.
- [ ] Order Items.order_item_id không NULL.
- [ ] Order Items.order_item_id duy nhất.
- [ ] Order Items.order_id có giá trị hợp lệ.
- [ ] Không có orphan order item ngoài ngoại lệ được phê duyệt.
- [ ] Relationship một-nhiều được xác minh bằng dữ liệu.
- [ ] Nếu dùng khóa ghép, kiểm tra collision và NULL.

### LookML

- [ ] Mỗi view có primary_key đã kiểm chứng.
- [ ] Explore Orders khai báo one_to_many.
- [ ] Explore Order Items khai báo many_to_one nếu được tạo.
- [ ] sql_on dùng đúng khóa.
- [ ] Symmetric aggregates được hỗ trợ bởi dialect và không bị tắt ngoài ý muốn.
- [ ] Measure được định nghĩa ở đúng grain.
- [ ] Field labels và descriptions dễ hiểu.

### Kết quả

- [ ] Order Count = 2.
- [ ] Merchandise Sales = 190.
- [ ] Line Count = 4.
- [ ] Total Quantity = 6.
- [ ] Line Sales = 190.
- [ ] Distinct Order Count = 2.
- [ ] Header subtotal khớp line total theo tolerance.
- [ ] Thử thêm field từ cả hai view mà tổng không bị fanout.
- [ ] Đối chiếu generated SQL và kết quả SQL nguồn.

## 21. Bài tập độc lập

Một nhóm BI nhận hai bảng từ warehouse:

**Orders**

- Grain dự kiến: một dòng cho một đơn.
- Có Order ID, Customer ID, Order Date và Merchandise Subtotal.

**Order Items**

- Grain dự kiến: một dòng cho một dòng sản phẩm.
- Có Order Item ID, Order ID, Product ID, Quantity và Line Net Amount.

Nhóm muốn tạo Looker Explore để phân tích doanh số theo khách hàng, sản phẩm và ngày đặt hàng.

### Yêu cầu

1. Viết câu mô tả grain của từng bảng.
2. Chọn primary key cho mỗi view.
3. Viết SQL kiểm tra unique và not-null.
4. Viết SQL kiểm tra Order Items có Order ID mồ côi.
5. Khai báo primary_key trong LookML.
6. Tạo Explore Orders với join Order Items.
7. Xác định relationship đúng theo chiều Explore.
8. Tạo measure Order Count, Merchandise Sales, Line Count, Total Quantity và Line Sales.
9. Giải thích fanout nếu Order Total được lặp trên nhiều dòng.
10. Giải thích điều kiện để symmetric aggregates hoạt động.
11. Tạo Explore ngược bắt đầu từ Order Items và khai báo relationship.
12. Đối soát tổng header với tổng line.
13. Liệt kê cách xử lý nếu Order ID chỉ duy nhất trong từng source system.
14. Đề xuất ít nhất năm kiểm thử trước khi đưa Explore vào Production.

### Đáp án tự đối chiếu

Với bộ dữ liệu mẫu:

- Orders có 2 dòng và 2 Order ID duy nhất.
- Order Items có 4 dòng và 4 Order Item ID duy nhất.
- Mỗi Order Item ID không NULL.
- Tất cả Order ID ở Order Items đều có trong Orders.
- Từ Explore Orders tới Order Items: one_to_many.
- Từ Explore Order Items tới Orders: many_to_one.
- Order Count = 2.
- Merchandise Sales = 190.
- Line Count = 4.
- Total Quantity = 6.
- Line Sales = 190.

Nếu join thô rồi SUM Merchandise Subtotal mà không xử lý fanout, kết quả có thể thành 380. Với khóa và relationship đúng, symmetric aggregates được hỗ trợ có thể bảo vệ measure đơn hàng khỏi việc bị tính lặp.

## 22. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu chính thức của Google Cloud Looker:

1. [Working with joins in LookML](https://docs.cloud.google.com/looker/docs/working-with-joins) — cách tạo Explore, khai báo join, type, relationship và sql_on.
2. [Getting the relationship parameter right](https://docs.cloud.google.com/looker/docs/best-practices/how-to-use-the-relationship-parameter-correctly) — xác định cardinality và relationship theo chiều Explore.
3. [Understanding symmetric aggregates](https://docs.cloud.google.com/looker/docs/best-practices/understanding-symmetric-aggregates) — fanout, primary key và cách Looker bảo vệ aggregation.
4. [primary_key parameter](https://docs.cloud.google.com/looker/docs/reference/param-field-primary-key) — khai báo khóa chính trong view.
5. [join parameter](https://docs.cloud.google.com/looker/docs/reference/param-explore-join) — type, sql_on, foreign_key và relationship.
6. [symmetric_aggregates parameter](https://docs.cloud.google.com/looker/docs/reference/param-explore-symmetric-aggregates) — bật/tắt symmetric aggregates và giới hạn dialect.
7. [Best practices: LookML dos and don'ts](https://docs.cloud.google.com/looker/docs/best-practices/best-practices-lookml-dos-and-donts) — primary key, relationship và khả năng bảo trì model.

**Ghi nhớ:** Khóa chính phải được chứng minh từ dữ liệu, không chỉ được đặt tên là ID. Orders và Order Items có grain khác nhau; khi nối từ Orders sang Order Items là one_to_many, còn chiều ngược lại là many_to_one. Khai báo primary_key và relationship chính xác giúp Looker tính measure đúng khi dialect hỗ trợ symmetric aggregates. Hãy kiểm tra khóa, join, grain và tổng đối soát trước khi đưa Explore cho người dùng tự phân tích.
