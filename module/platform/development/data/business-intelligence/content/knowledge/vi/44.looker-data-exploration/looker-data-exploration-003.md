# Phát hiện fanout khi đưa chi tiết giao dịch vào kết quả cấp đơn hàng

## 1. Vì sao thêm chi tiết giao dịch có thể làm sai chỉ số?

Một Explore bán hàng thường bắt đầu từ bảng đơn hàng. Người dùng có thể xem số đơn và tổng giá trị đơn, sau đó thêm sản phẩm hoặc dòng hàng để tìm hiểu cơ cấu giao dịch. Khi một đơn hàng có nhiều dòng hàng, việc kết hợp bảng Orders với Order Items tạo quan hệ một-nhiều. Một đơn xuất hiện nhiều lần trong kết quả join.

Nếu cộng trực tiếp giá trị đơn hàng sau khi join, giá trị đó có thể bị lặp theo số dòng hàng. Hiện tượng này gọi là **fanout**. Ví dụ đơn O-1001 có tổng giá trị 1.000 và hai dòng hàng. Sau join, O-1001 xuất hiện hai dòng; nếu cộng total_amount trên kết quả join thô, đơn đó đóng góp 2.000 thay vì 1.000.

Trong Looker, LookML có thể mô tả khóa chính và cardinality của join để Looker áp dụng cơ chế symmetric aggregates trên các dialect được hỗ trợ. Tuy nhiên, cơ chế này cần metadata chính xác và không thay thế việc hiểu grain của dữ liệu. Người xây dựng Explore phải kiểm tra cả kết quả lẫn SQL được sinh ra.

Trong **BUSINESS_INTELLIGENCE**, mô hình dữ liệu và chỉ số cần được kiểm tra trước khi đưa vào báo cáo phục vụ quyết định kinh doanh. Bài học thuộc chương **Khám phá dữ liệu trong Looker**, tập trung phát hiện fanout khi đưa chi tiết giao dịch vào kết quả cấp đơn hàng, xác minh nguyên nhân và chọn cách truy vấn an toàn.

Sau bài học, người học có thể:

1. Phân biệt grain của Orders và Order Items.
2. Nhận diện quan hệ một-nhiều trong Explore.
3. Tính số kiểm soát trước và sau khi join.
4. Phát hiện fanout qua số dòng, COUNT, COUNT DISTINCT và tổng tiền.
5. Hiểu vai trò của primary_key, relationship và symmetric aggregates trong Looker.
6. Đọc SQL được sinh ra để xác định phép join và phép tổng hợp.
7. Phân biệt chỉ số cấp đơn với chỉ số cấp dòng hàng.
8. Chọn cách phân tích hoặc phân bổ doanh thu phù hợp khi xem theo sản phẩm.

## 2. Dữ liệu mẫu và grain của từng bảng

Tình huống: nhóm BI có bảng Orders với một dòng cho mỗi đơn hàng và bảng Order Items với một dòng cho mỗi dòng hàng trong đơn. Một đơn có thể chứa nhiều dòng hàng.

### 2.1. Bảng Orders

```csv
order_id,order_date,customer_id,status,total_amount
O-1001,2026-01-03,C-01,completed,1000
O-1002,2026-01-05,C-02,completed,800
O-1003,2026-01-08,C-01,cancelled,500
O-1004,2026-01-12,C-03,completed,1200
```

Mỗi dòng đại diện cho một đơn hàng. `order_id` là khóa duy nhất của Orders.

### 2.2. Bảng Order Items

```csv
order_item_id,order_id,product_id,quantity,line_total
OI-01,O-1001,P-A,1,400
OI-02,O-1001,P-B,2,600
OI-03,O-1002,P-C,1,500
OI-04,O-1002,P-D,1,300
OI-05,O-1003,P-E,1,500
OI-06,O-1004,P-F,2,1200
```

Mỗi dòng đại diện cho một dòng hàng trong đơn. `order_item_id` là khóa duy nhất; `order_id` là khóa tham chiếu về Orders và có thể lặp lại.

### 2.3. Số kiểm soát trước khi join

| Chỉ tiêu | Cách tính | Kết quả |
| --- | --- | ---: |
| Số đơn hàng | COUNT DISTINCT order_id trong Orders | 4 |
| Tổng giá trị đơn | SUM(total_amount) trong Orders | 3.500 |
| Số dòng hàng | COUNT DISTINCT order_item_id | 6 |
| Tổng giá trị dòng hàng | SUM(line_total) trong Order Items | 3.500 |
| Số đơn hoàn tất | Orders có status = completed | 3 |
| Doanh thu đơn hoàn tất | SUM(total_amount) với status = completed | 3.000 |
| Giá trị đơn huỷ | O-1003 | 500 |

Trong bộ dữ liệu mẫu, tổng line_total khớp tổng total_amount theo từng đơn. Đây là điều kiện đối chiếu của ví dụ, không phải giả định đúng cho mọi hệ thống. Thực tế có thể có thuế, phí vận chuyển, chiết khấu cấp đơn hoặc điều chỉnh khiến hai tổng khác nhau.

## 3. Hiểu fanout sau phép join

### 3.1. Orders LEFT JOIN Order Items

Điều kiện join:

```sql
SELECT
    o.order_id,
    o.total_amount,
    oi.order_item_id,
    oi.product_id,
    oi.line_total
FROM analytics.orders AS o
LEFT JOIN analytics.order_items AS oi
    ON o.order_id = oi.order_id;
```

Kết quả có sáu dòng:

| order_id | total_amount | order_item_id | product_id | line_total |
| --- | ---: | --- | --- | ---: |
| O-1001 | 1.000 | OI-01 | P-A | 400 |
| O-1001 | 1.000 | OI-02 | P-B | 600 |
| O-1002 | 800 | OI-03 | P-C | 500 |
| O-1002 | 800 | OI-04 | P-D | 300 |
| O-1003 | 500 | OI-05 | P-E | 500 |
| O-1004 | 1.200 | OI-06 | P-F | 1.200 |

O-1001 xuất hiện hai lần; O-1002 xuất hiện hai lần; O-1003 và O-1004 mỗi đơn một lần. Cột total_amount của đơn hàng bị lặp theo số dòng hàng.

### 3.2. Dấu hiệu số học của fanout

| Phép tính trên kết quả join thô | Kết quả | Số đúng từ bảng nguồn |
| --- | ---: | ---: |
| COUNT(*) | 6 | 4 đơn |
| COUNT(order_id) | 6 | 4 đơn |
| COUNT DISTINCT order_id | 4 | 4 đơn |
| SUM(total_amount) | **5.300** | **3.500** |
| SUM(line_total) | 3.500 | 3.500 |

Tổng total_amount sau join thô:

`1.000 × 2 + 800 × 2 + 500 + 1.200 = 5.300`.

Tổng đúng từ Orders chỉ là:

`1.000 + 800 + 500 + 1.200 = 3.500`.

COUNT DISTINCT giúp đếm số đơn duy nhất, nhưng không tự sửa SUM(total_amount). Đây là lý do không thể chỉ nhìn số đơn rồi kết luận mô hình join đã an toàn.

### 3.3. Fanout khi lọc đơn hoàn tất

Nếu lọc status = completed trên kết quả join:

- Có năm dòng hàng thuộc ba đơn hoàn tất.
- COUNT(order_id) = 5.
- COUNT DISTINCT order_id = 3.
- SUM(line_total) = 3.000.
- SUM(total_amount) = 4.800 vì O-1001 và O-1002 vẫn bị lặp.

Số liệu doanh thu hoàn tất đúng từ Orders là 3.000. Chênh lệch giữa 4.800 và 3.000 là bằng chứng rõ ràng của fanout ở measure cấp đơn.

## 4. Mô tả đúng quan hệ trong LookML

Khi tạo Explore từ Orders và join Order Items, cần khai báo khóa chính ở cả hai view và relationship theo cardinality thực tế.

### 4.1. View orders

Ví dụ file `views/orders.view.lkml`:

```lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  measure: order_count {
    label: "Số đơn hàng"
    type: count_distinct
    sql: ${order_id} ;;
  }

  measure: gross_order_value {
    label: "Tổng giá trị đơn"
    type: sum
    sql: ${TABLE}.total_amount ;;
    value_format_name: decimal_2
  }

  measure: completed_sales {
    label: "Doanh thu đơn hoàn tất"
    type: sum
    sql: ${TABLE}.total_amount ;;
    filters: [status: "completed"]
    value_format_name: decimal_2
  }
}
```

`primary_key: yes` chỉ hợp lệ khi order_id thực sự duy nhất và không NULL trong view. `order_count` dùng count_distinct để thể hiện rõ ý nghĩa đếm đơn duy nhất.

### 4.2. View order_items

Ví dụ file `views/order_items.view.lkml`:

```lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: product_id {
    type: string
    sql: ${TABLE}.product_id ;;
  }

  measure: item_count {
    label: "Số dòng hàng"
    type: count
  }

  measure: item_sales {
    label: "Tổng giá trị dòng hàng"
    type: sum
    sql: ${TABLE}.line_total ;;
    value_format_name: decimal_2
  }
}
```

order_item_id là khóa chính ở grain dòng hàng. order_id trong view này không duy nhất vì một đơn có thể có nhiều dòng hàng.

### 4.3. Khai báo Explore

Trong model file:

```lookml
connection: "analytics_warehouse"

include: "/views/*.view.lkml"

explore: orders {
  label: "Đơn hàng và chi tiết dòng hàng"

  join: order_items {
    type: left_outer
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
```

Giải thích:

- Orders là view nền, mỗi order_id là một đơn.
- Order Items là view được join, một order_id có thể có nhiều dòng.
- `relationship: one_to_many` mô tả một đơn có thể nối tới nhiều dòng hàng.
- `left_outer` giữ lại đơn ngay cả khi không có dòng hàng khớp; với dữ liệu ví dụ mọi đơn đều có dòng hàng.

Không khai báo relationship theo cảm tính. Nếu dữ liệu thực tế có nhiều dòng Orders cho cùng order_id hoặc order_item_id không duy nhất, cần sửa chất lượng nguồn hoặc mô hình hóa grain trước khi khai báo khóa.

## 5. Symmetric aggregates bảo vệ measure như thế nào?

Looker có thể sử dụng **symmetric aggregates** để tính measure đúng khi các join tạo fanout, với điều kiện metadata khóa và relationship được khai báo chính xác và dialect cơ sở dữ liệu hỗ trợ tính năng này.

Trong ví dụ:

- order_id là primary key của Orders.
- order_item_id là primary key của Order Items.
- Join từ Orders sang Order Items có relationship one_to_many.
- Measure gross_order_value được định nghĩa ở view Orders.

Khi người dùng chọn trường dòng hàng trong Explore, Looker có thể sinh SQL dùng phép tổng hợp đối xứng để một đơn chỉ đóng góp một lần vào measure cấp đơn trong từng nhóm truy vấn. Đây là cơ chế của Looker; SQL join thô ở phần 3 không tự có bảo vệ này.

### 5.1. Metadata cần có

| Metadata | View | Lý do |
| --- | --- | --- |
| primary_key: yes | orders.order_id | Nhận diện một đơn duy nhất |
| primary_key: yes | order_items.order_item_id | Nhận diện một dòng hàng duy nhất |
| relationship: one_to_many | Join orders → order_items | Mô tả số dòng con có thể nối với một đơn |

Nếu thiếu primary key, khai báo khóa sai hoặc khai báo relationship không đúng, Looker có thể không tạo phép tổng hợp bảo vệ như mong muốn. Hãy dùng LookML validation, kiểm tra cảnh báo fanout và đọc SQL được sinh ra.

### 5.2. Giới hạn cần hiểu

Symmetric aggregates không sửa dữ liệu nguồn bị trùng khóa. Chúng cũng không quyết định cách phân bổ chỉ số cấp đơn xuống từng dòng hàng.

Ví dụ khi nhóm theo product_id:

| product_id | Đơn có sản phẩm | Giá trị dòng hàng |
| --- | --- | ---: |
| P-A | O-1001 | 400 |
| P-B | O-1001 | 600 |
| P-C | O-1002 | 500 |
| P-D | O-1002 | 300 |
| P-E | O-1003 | 500 |
| P-F | O-1004 | 1.200 |

Một đơn có thể xuất hiện ở nhiều nhóm sản phẩm. Tổng giá trị đơn hàng theo sản phẩm không phải phép phân bổ doanh thu sản phẩm. Nếu hiển thị gross_order_value theo product_id, toàn bộ giá trị của một đơn có thể được gắn với mỗi sản phẩm thuộc đơn đó; cộng các nhóm sản phẩm lại có thể vượt tổng giá trị đơn duy nhất.

Muốn phân tích doanh thu theo sản phẩm, dùng item_sales ở grain dòng hàng. Nếu nghiệp vụ cần phân bổ phí hoặc giảm giá cấp đơn xuống sản phẩm, phải định nghĩa quy tắc phân bổ rõ ràng, ví dụ theo tỷ trọng line_total, rồi xây measure riêng.

## 6. Phát hiện fanout trong Explore

### 6.1. Kiểm tra chỉ với Orders

Mở Explore **Đơn hàng và chi tiết dòng hàng**. Chỉ chọn:

- orders.order_id
- orders.gross_order_value
- orders.order_count

Kết quả phải là bốn đơn, tổng giá trị 3.500. Lưu kết quả này làm baseline.

### 6.2. Thêm trường từ Order Items

Thêm order_items.product_id hoặc order_items.order_item_id:

- Số mark/dòng kết quả có thể tăng lên sáu.
- order_count vẫn phải phản ánh bốn đơn duy nhất nếu measure và khóa được định nghĩa đúng.
- gross_order_value phải được bảo vệ bởi symmetric aggregates nếu dialect và metadata hỗ trợ.
- item_sales phải bằng 3.500.

Nếu gross_order_value đổi từ 3.500 thành 5.300 trên join thô, điều tra fanout ngay. Sau khi lọc status = completed, tổng thô là 4.800 thay vì 3.000. Nếu tổng ở mức toàn bộ đúng nhưng các dòng theo product có giá trị đơn lặp, hãy kiểm tra ý nghĩa của measure ở grain sản phẩm; đừng cộng các nhóm như thể đây là doanh thu sản phẩm.

### 6.3. So sánh chỉ số cấp đơn và cấp dòng

| Trường trong Explore | Grain | Giá trị toàn bộ |
| --- | --- | ---: |
| orders.order_count | Đơn hàng | 4 |
| orders.gross_order_value | Đơn hàng | 3.500 |
| order_items.item_count | Dòng hàng | 6 |
| order_items.item_sales | Dòng hàng | 3.500 |

Không dùng item_count để thay cho order_count. Không dùng gross_order_value để phân tích doanh thu theo sản phẩm nếu chưa có quy tắc phân bổ.

## 7. Kiểm tra SQL được Looker sinh ra

Khi nghi ngờ fanout:

1. Chạy Explore với measure cấp đơn mà không chọn trường dòng hàng.
2. Mở tùy chọn **SQL** để xem truy vấn được sinh.
3. Thêm product_id hoặc order_item_id vào truy vấn.
4. Xem Looker đã join bảng Order Items theo điều kiện nào.
5. Kiểm tra phép tổng hợp measure Orders có sử dụng symmetric aggregates trên dialect hiện tại hay không.
6. So sánh với truy vấn SQL join thô ở phần 3.
7. Đối chiếu số đơn duy nhất và tổng tiền với bảng nguồn.

SQL được sinh có thể phức tạp hơn SUM đơn giản vì Looker cần bảo vệ measure qua join. Đừng đánh giá truy vấn chỉ bằng việc nhìn thấy nhiều hàm hoặc biểu thức hash; xác minh kết quả cuối cùng và kiểm tra dialect hỗ trợ.

### 7.1. Truy vấn độc lập để đối chiếu

Chạy trên kho dữ liệu:

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    SUM(o.total_amount) AS raw_order_amount_sum,
    SUM(oi.line_total) AS line_total_sum
FROM analytics.orders AS o
LEFT JOIN analytics.order_items AS oi
    ON o.order_id = oi.order_id;
```

Kết quả join thô của bộ dữ liệu:

| joined_rows | distinct_orders | raw_order_amount_sum | line_total_sum |
| ---: | ---: | ---: | ---: |
| 6 | 4 | 5.300 | 3.500 |

Truy vấn này cố ý tính trên join thô để cho thấy fanout. Dùng nó làm phép đối chiếu chẩn đoán, không dùng raw_order_amount_sum làm KPI.

### 7.2. Kiểm tra khóa và tham chiếu

```sql
-- order_id phải duy nhất trong Orders
SELECT order_id, COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

```sql
-- order_item_id phải duy nhất trong Order Items
SELECT order_item_id, COUNT(*) AS row_count
FROM analytics.order_items
GROUP BY order_item_id
HAVING COUNT(*) > 1;
```

```sql
-- Tìm dòng hàng không có đơn tương ứng
SELECT oi.order_item_id, oi.order_id
FROM analytics.order_items AS oi
LEFT JOIN analytics.orders AS o
    ON oi.order_id = o.order_id
WHERE o.order_id IS NULL;
```

Ba truy vấn phải trả về không dòng với dữ liệu mẫu. Nếu có khóa trùng hoặc dòng hàng mồ côi, xử lý chất lượng dữ liệu trước khi tin cậy kết quả Explore.

## 8. Các cách xử lý khi không thể dựa vào symmetric aggregates

Nếu dialect không hỗ trợ symmetric aggregates, metadata không thể xác minh hoặc truy vấn cần một bảng phẳng dễ kiểm soát, cân nhắc:

### 8.1. Giữ measure ở đúng grain và tách Explore

Tạo Explore riêng cho Orders và Explore riêng cho Order Items nếu người dùng thường phân tích hai chủ đề độc lập. Cách này giảm nguy cơ kết hợp các measure không tương thích grain.

### 8.2. Tổng hợp dòng hàng về grain đơn

Nếu báo cáo cần một dòng cho mỗi đơn kèm tổng số dòng hàng và tổng giá trị dòng hàng, tạo derived table hoặc bảng tổng hợp theo order_id:

```sql
SELECT
    order_id,
    COUNT(*) AS item_count,
    SUM(line_total) AS item_sales
FROM analytics.order_items
GROUP BY order_id;
```

Sau đó join bảng tổng hợp này với Orders theo quan hệ một-một ở grain đơn hàng. Kiểm tra khóa và đảm bảo bảng tổng hợp chỉ có tối đa một dòng cho mỗi order_id.

### 8.3. Không dùng SUM(DISTINCT total_amount) như cách sửa chung

SUM(DISTINCT total_amount) không phải cách sửa fanout an toàn. Hai đơn khác nhau có thể có cùng total_amount hợp lệ; DISTINCT sẽ loại một giá trị và làm thiếu doanh thu. Cần khử trùng theo khóa đơn hàng, hoặc dùng cơ chế symmetric aggregates có metadata đúng, thay vì khử trùng theo giá trị tiền.

## 9. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Gross order value tăng khi thêm product_id | Fanout hoặc symmetric aggregates không hoạt động | Kiểm tra primary key, relationship, dialect và SQL |
| Order count lớn hơn số đơn | Đang đếm dòng sau join | Dùng count_distinct theo order_id và kiểm tra grain |
| Item sales bị nhân | order_item_id trùng hoặc bảng con bị join thêm một bảng nhiều-nhiều | Kiểm tra khóa và các join tiếp theo |
| Tổng toàn bộ đúng nhưng tổng các nhóm sản phẩm cao hơn | Chỉ số cấp đơn được gắn vào nhiều nhóm sản phẩm | Dùng item_sales hoặc quy tắc phân bổ |
| Looker báo lỗi symmetric aggregates | Thiếu primary key, relationship sai hoặc dialect không hỗ trợ | Kiểm tra LookML validation và cấu hình dialect |
| LEFT JOIN vẫn mất đơn | Filter trên trường bảng con loại NULL hoặc điều kiện join sai | Kiểm tra SQL và filter của Explore |
| Tổng đơn hàng không khớp nguồn | Source grain sai, duplicate key hoặc join fanout | Đối chiếu Orders riêng và truy vấn join thô |

Quy trình điều tra:

1. Ghi lại Explore, các trường đã chọn và filter.
2. Xác định grain của từng view.
3. Kiểm tra primary_key và relationship.
4. So số đơn và tổng tiền khi chưa join với khi thêm trường dòng hàng.
5. Đọc SQL được sinh và xác minh symmetric aggregates có được áp dụng.
6. Chạy truy vấn độc lập trên nguồn.
7. Chọn lại grain, tách Explore hoặc tổng hợp bảng con nếu cần.

## 10. Bài thực hành: kiểm tra fanout trong báo cáo đơn hàng

**Tình huống:** nhóm BI nhận bảng Orders và Order Items như phần 2. Người dùng muốn xem giá trị đơn hàng cùng chi tiết sản phẩm trong một Explore. Mỗi đơn có thể có nhiều dòng hàng.

**Yêu cầu:**

1. Xác nhận grain và khóa của hai bảng.
2. Tạo view orders và order_items với primary key đúng.
3. Tạo Explore orders, join order_items bằng left_outer và relationship one_to_many.
4. Tạo measure order_count, gross_order_value, item_count và item_sales.
5. Chạy Explore chỉ với trường cấp đơn, ghi baseline.
6. Thêm product_id hoặc order_item_id và ghi số dòng, số đơn duy nhất, tổng giá trị đơn và tổng giá trị dòng hàng.
7. Mở SQL được sinh, xác định cách Looker bảo vệ measure cấp đơn.
8. Chạy truy vấn join thô ở phần 7.1 và giải thích chênh lệch 5.300 so với 3.500; sau đó lọc completed và giải thích kết quả 4.800 so với 3.000.
9. Thử lọc status = completed và đối chiếu doanh thu 3.000.
10. Giải thích vì sao không thể dùng tổng order amount theo product làm doanh thu sản phẩm nếu chưa có quy tắc phân bổ.

### 10.1. Phần tự đối chiếu

- Orders: **4 đơn**, tổng giá trị **3.500**.
- Order Items: **6 dòng**, tổng line_total **3.500**.
- Join thô: **6 dòng**, **4** order_id duy nhất.
- SUM(total_amount) trên join thô toàn bộ: **5.300**, bị nhân do fanout.
- SUM(total_amount) trên join thô sau lọc completed: **4.800**, vẫn bị nhân so với doanh thu đúng **3.000**.
- SUM(line_total) trên join thô: **3.500**.
- Đơn hoàn tất: **3 đơn**, doanh thu đúng **3.000**.
- Đếm đơn bằng COUNT trên join thô: **6** dòng; COUNT DISTINCT order_id: **4** đơn.
- Looker chỉ có thể bảo vệ measure cấp đơn khi primary_key, relationship và dialect hỗ trợ symmetric aggregates được cấu hình đúng.

**Ghi nhớ:** Fanout xuất hiện khi join làm một thực thể ở grain cha lặp lại theo nhiều dòng ở grain con. Hãy kiểm tra source grain, khóa chính, relationship, số dòng và tổng tiền trước khi tin vào Explore. Looker có thể dùng symmetric aggregates để bảo vệ measure trên dialect hỗ trợ, nhưng không thay thế kiểm tra dữ liệu và không tự phân bổ chỉ số cấp đơn xuống sản phẩm.
