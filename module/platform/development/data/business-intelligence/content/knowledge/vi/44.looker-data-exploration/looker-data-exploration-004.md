# Kiểm tra điều kiện áp dụng symmetric aggregates và đối chiếu với SQL

## 1. Vì sao cần symmetric aggregates?

Khi một Explore trong Looker kết hợp nhiều view, một dòng của bảng gốc có thể khớp với nhiều dòng ở bảng được join. Hiện tượng này gọi là **fanout**. Nếu cộng hoặc tính trung bình một measure ở bảng gốc trên kết quả join đã nhân dòng, số liệu có thể bị tăng hoặc thay đổi sai.

Ví dụ:

- Một đơn hàng có một dòng trong bảng Orders.
- Đơn hàng đó có ba dòng trong Order Items.
- Khi join Orders với Order Items, thông tin ở cấp đơn hàng xuất hiện ba lần.
- Nếu cộng Order Total trực tiếp trên kết quả join, doanh thu đơn hàng bị cộng ba lần.

**Symmetric aggregates** là cơ chế Looker dùng để bảo vệ các phép tổng hợp như SUM, AVG và COUNT khi truy vấn có join gây fanout. Looker dựa vào khóa chính và quan hệ join được khai báo trong LookML để nhận diện một thực thể và tính giá trị ở đúng grain.

Cơ chế này không thay thế việc thiết kế mô hình dữ liệu đúng. Nó chỉ có thể bảo vệ phép tổng hợp khi các điều kiện về dialect, primary key, relationship và measure được đáp ứng.

Bài thuộc chương **Khám phá dữ liệu trong Looker** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện fanout khi join bảng Orders và Order Items.
2. Giải thích cách symmetric aggregates bảo vệ measure ở grain của bảng.
3. Kiểm tra SQL dialect và cấu hình symmetric_aggregates của Explore.
4. Xác minh primary key duy nhất và không NULL trong từng view liên quan.
5. Khai báo relationship đúng chiều và đúng cardinality.
6. Phân biệt symmetric aggregates với SUM(DISTINCT value).
7. Phân biệt primary_key với sql_distinct_key.
8. Kiểm tra SQL do Looker sinh ra trong Explore và SQL Runner.
9. Đối chiếu kết quả Looker với SQL độc lập trên bảng nguồn.
10. Nhận biết trường hợp symmetric aggregates không áp dụng được hoặc chưa đủ để bảo đảm KPI đúng.

## 2. Hiểu fanout qua mô hình Orders và Order Items

Giả sử doanh nghiệp có hai bảng:

**Orders:** một dòng cho mỗi đơn hàng.

| order_id | customer_id | order_total |
|---|---|---:|
| O100 | C01 | 100 |
| O101 | C02 | 200 |
| O102 | C03 | 100 |
| **Tổng** | | **400** |

**Order Items:** một dòng cho mỗi mặt hàng trong đơn.

| order_item_id | order_id | product_id | line_amount |
|---|---|---|---:|
| I001 | O100 | P01 | 60 |
| I002 | O100 | P02 | 40 |
| I003 | O101 | P03 | 80 |
| I004 | O101 | P04 | 70 |
| I005 | O101 | P05 | 50 |
| I006 | O102 | P06 | 100 |
| **Tổng** | | | **400** |

Quan hệ dữ liệu:

- Một đơn hàng có thể có nhiều dòng mặt hàng.
- Một dòng mặt hàng chỉ thuộc về một đơn hàng.
- Orders có grain là một dòng trên mỗi order_id.
- Order Items có grain là một dòng trên mỗi order_item_id.

Khi join hai bảng theo order_id, kết quả có sáu dòng:

| order_id | order_total | order_item_id | line_amount |
|---|---:|---|---:|
| O100 | 100 | I001 | 60 |
| O100 | 100 | I002 | 40 |
| O101 | 200 | I003 | 80 |
| O101 | 200 | I004 | 70 |
| O101 | 200 | I005 | 50 |
| O102 | 100 | I006 | 100 |

Bảng kết quả join có sáu dòng, nhưng bảng Orders chỉ có ba đơn hàng. Order Total bị lặp theo số dòng mặt hàng.

### 2.1. Hệ quả nếu cộng trực tiếp trên bảng join

Tổng Order Total đúng trên bảng Orders:

\[
100 + 200 + 100 = 400
\]

Nếu cộng cột order_total sau join:

\[
100 + 100 + 200 + 200 + 200 + 100 = 900
\]

Kết quả 900 sai vì O100 và O102 bị tính hai lần, O101 bị tính ba lần.

Trong khi đó, tổng line_amount vẫn đúng:

\[
60 + 40 + 80 + 70 + 50 + 100 = 400
\]

Đây là fanout: join đã thay đổi số lần một giá trị ở grain Orders xuất hiện trong tập dữ liệu.

### 2.2. COUNT cũng có thể sai

Trên bảng join:

- COUNT(*) = 6 dòng.
- COUNT(DISTINCT order_id) = 3 đơn hàng.
- COUNT(order_item_id) = 6 dòng mặt hàng.

Nếu câu hỏi là số đơn hàng, không thể lấy số dòng sau join làm số đơn. Cần đếm đúng thực thể và grain.

## 3. Symmetric aggregates giải quyết phần nào?

Looker sử dụng khóa chính của view để nhận diện một thực thể. Khi một measure ở view Orders được truy vấn cùng với dữ liệu từ Order Items, Looker có thể nhận ra nhiều dòng join đang cùng mô tả một order_id.

Với symmetric aggregates, Looker bảo đảm mỗi giá trị ở grain của Orders được đưa vào phép tổng hợp đúng số lần, thay vì bị cộng lại theo số dòng con.

Trong ví dụ:

| Measure | Kết quả đúng | Kết quả join ngây thơ |
|---|---:|---:|
| SUM(Orders.order_total) | 400 | 900 |
| COUNT(Orders.order_id) | 3 | 6 nếu đếm dòng |
| SUM(Order Items.line_amount) | 400 | 400 |
| COUNT(Order Items.order_item_id) | 6 | 6 |

Symmetric aggregates cho phép Looker xử lý các phép tổng hợp từ những view có grain khác nhau khi join tạo fanout, miễn là cấu hình mô hình đúng và dialect hỗ trợ.

### 3.1. Không phải một lệnh DISTINCT đơn giản

SQL được Looker sinh ra có thể chứa các biểu thức phức tạp như:

- Hash hoặc mã hóa khóa chính.
- CAST và chuyển đổi kiểu số.
- SUM(DISTINCT ...).
- Phép trừ phần khóa đã mã hóa.
- COUNT(DISTINCT ...) cho một số measure.

Cách sinh SQL cụ thể phụ thuộc dialect. Looker sử dụng khóa và giá trị measure để phân biệt các thực thể, tránh nhầm hai đơn hàng khác nhau chỉ vì chúng có cùng Order Total.

Không cần tự viết lại thuật toán hash của symmetric aggregates. Việc của người phát triển là bảo đảm khóa, relationship và measure được khai báo chính xác, sau đó kiểm tra SQL và kết quả.

### 3.2. Looker không nhất thiết dùng biểu thức symmetric cho mọi truy vấn

Tham số symmetric_aggregates mặc định là yes trên Explore. Tuy nhiên, nếu truy vấn không có fanout hoặc phép tổng hợp đã đúng mà không cần cơ chế này, Looker có thể tạo SQL đơn giản hơn.

Vì vậy, không thấy biểu thức hash hoặc SUM(DISTINCT) trong một truy vấn không đồng nghĩa symmetric aggregates bị tắt. Cần kiểm tra cấu hình Explore, dialect, join thực tế và SQL được sinh ra.

## 4. Các điều kiện cần kiểm tra trước khi áp dụng

Trước khi tin vào kết quả measure sau join, hãy kiểm tra đầy đủ các điều kiện sau.

| Điều kiện | Cần xác nhận |
|---|---|
| SQL dialect | Database dialect hỗ trợ symmetric aggregates. |
| Explore setting | symmetric_aggregates không bị tắt. |
| Primary key | Mỗi view liên quan có primary key đúng khi measure cần đi qua join. |
| Tính duy nhất | Primary key không trùng và không NULL. |
| Relationship | Cardinality được khai báo đúng theo chiều join. |
| Join condition | SQL ON nối đúng khóa và đúng grain. |
| Measure grain | Measure thuộc đúng view và đúng cấp dữ liệu. |
| Data quality | Nguồn không có bản ghi trùng hoặc khóa lỗi ngoài dự kiến. |

Thiếu một trong các điều kiện này có thể làm measure không xuất hiện, query báo lỗi hoặc số liệu không đúng.

## 5. Kiểm tra SQL dialect có hỗ trợ symmetric aggregates

Khả năng sử dụng symmetric aggregates phụ thuộc SQL dialect của database connection.

Quy trình:

1. Xác định database connection của model.
2. Kiểm tra SQL dialect đang được chọn.
3. Đối chiếu dialect với danh sách hỗ trợ symmetric aggregates trong tài liệu Looker hiện hành.
4. Kiểm tra cả loại measure đặc biệt như median và percentile nếu Explore sử dụng chúng.
5. Không giả định mọi dialect hỗ trợ cùng một tập measure distinct.

Một số dialect có thể hỗ trợ symmetric aggregates cho SUM và AVG nhưng không hỗ trợ các biến thể distinct của median hoặc percentile. Khi dùng những measure này, cần kiểm tra chính xác khả năng hỗ trợ của dialect và phiên bản Looker.

### 5.1. Kiểm tra tham số trong Explore

Tham số LookML:

~~~lookml
explore: orders {
  symmetric_aggregates: yes
}
~~~

Giá trị mặc định là yes. Có thể không cần khai báo nếu muốn giữ mặc định.

Nếu khai báo:

~~~lookml
explore: orders {
  symmetric_aggregates: no
}
~~~

Looker không sử dụng symmetric aggregates cho Explore này.

Không tắt symmetric aggregates chỉ để làm SQL ngắn hơn hoặc né một lỗi primary key. Trước khi thay đổi, phải hiểu rõ tác động đến mọi measure và join trong Explore.

## 6. Primary key phải duy nhất và không NULL

Symmetric aggregates dựa vào primary key để biết mỗi thực thể chỉ được tính đúng một lần.

Để measures được tổng hợp qua join, hãy khai báo primary key ở tất cả view tham gia join. Khóa phải là giá trị duy nhất và không NULL; cần kiểm tra điều này cho cả view chứa measure và view được join:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    type: string
    primary_key: yes
    sql: ${TABLE}.order_id ;;
  }
}
~~~

View Order Items:

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    type: string
    primary_key: yes
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }
}
~~~

Các yêu cầu:

- order_id duy nhất và không NULL trong Orders.
- order_item_id duy nhất và không NULL trong Order Items.
- Tất cả view tham gia join đều có primary key đúng; các view chứa measure cần được kiểm tra đặc biệt.
- Khóa được khai báo phải đại diện cho một thực thể ở đúng grain.

Khai báo primary_key: yes không biến một cột trùng thành duy nhất. Đây là cam kết về dữ liệu, không phải thao tác tự khử trùng.

### 6.1. Kiểm tra primary key bằng SQL

Kiểm tra Orders:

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

Kiểm tra Order Items:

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

Nếu query trả về dữ liệu, cần xử lý khóa và grain trước khi dùng symmetric aggregates.

### 6.2. Khi bảng không có một cột khóa duy nhất

Một số bảng dùng khóa ghép, ví dụ:

- source_system + order_id.
- company_id + invoice_number.
- warehouse_id + product_id + snapshot_date.

Có thể tạo surrogate key ở tầng warehouse. Đây thường là cách dễ kiểm soát và tái sử dụng nhất.

Nếu tạo khóa ghép trong LookML, cần dùng biểu thức SQL tương thích dialect, ép kiểu rõ ràng, xử lý NULL và bảo đảm phép ghép không gây va chạm. Không nối chuỗi tùy tiện nếu dấu phân cách có thể xuất hiện trong thành phần khóa.

Ví dụ minh họa, cú pháp CONCAT và CAST phải điều chỉnh theo dialect:

~~~lookml
dimension: composite_order_key {
  primary_key: yes
  sql:
    CONCAT(
      CAST(${TABLE}.source_system AS VARCHAR),
      '|',
      CAST(${TABLE}.order_id AS VARCHAR)
    ) ;;
}
~~~

Chỉ sử dụng nếu đã chứng minh tổ hợp này duy nhất, không NULL và không có va chạm do cách nối.

## 7. Relationship phải đúng chiều và cardinality

Tham số relationship mô tả số bản ghi ở view gốc có thể khớp với view được join.

Các giá trị thường dùng:

| Relationship | Ý nghĩa |
|---|---|
| one_to_one | Một bản ghi ở phía gốc khớp tối đa một bản ghi phía join và ngược lại. |
| many_to_one | Nhiều bản ghi phía gốc có thể khớp một bản ghi phía join. |
| one_to_many | Một bản ghi phía gốc có thể khớp nhiều bản ghi phía join. |
| many_to_many | Nhiều bản ghi ở cả hai phía có thể khớp nhau. |

Ví dụ Explore bắt đầu từ Orders và join Order Items:

~~~lookml
explore: orders {
  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
  }
}
~~~

Quan hệ là one_to_many vì một đơn hàng có thể có nhiều dòng mặt hàng.

Nếu Explore bắt đầu từ Order Items rồi join Orders, chiều quan hệ đổi lại thành many_to_one:

~~~lookml
explore: order_items {
  join: orders {
    type: left_outer
    relationship: many_to_one
    sql_on: ${order_items.order_id} = ${orders.order_id} ;;
  }
}
~~~

Không chọn relationship chỉ dựa vào tên bảng. Phải xem phía nào là Explore gốc, phía nào được join và khóa nào tham gia điều kiện ON.

### 7.1. Kiểm tra cardinality

Kiểm tra mỗi order có bao nhiêu item:

~~~sql
SELECT
  order_id,
  COUNT(*) AS item_rows
FROM analytics.order_items
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Có kết quả là bằng chứng một đơn có nhiều dòng mặt hàng.

Kiểm tra mỗi order_id xuất hiện bao nhiêu lần trong Orders:

~~~sql
SELECT
  order_id,
  COUNT(*) AS order_rows
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi: không có dòng.

Kiểm tra Order Items mồ côi:

~~~sql
SELECT
  oi.order_id
FROM analytics.order_items AS oi
LEFT JOIN analytics.orders AS o
  ON oi.order_id = o.order_id
WHERE o.order_id IS NULL;
~~~

Các dòng trả về là order_id không có đơn hàng tương ứng. Cần xác định đây là lỗi dữ liệu, dữ liệu đến trễ hay một trường hợp hợp lệ theo nghiệp vụ.

### 7.2. Relationship không phải công cụ sửa dữ liệu

Không khai báo many_to_one nếu phía được join có nhiều bản ghi cho cùng khóa chỉ để Looker sử dụng ít symmetric aggregation hơn.

Khai báo sai relationship có thể khiến Looker đưa ra giả định sai về số lần lặp của measure. Cần xác minh bằng dữ liệu thật và hợp đồng dữ liệu.

## 8. Ví dụ LookML đầy đủ cho Orders và Order Items

View Orders:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    type: string
    primary_key: yes
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: order_total {
    type: number
    sql: ${TABLE}.order_total ;;
  }

  measure: order_count {
    type: count
  }

  measure: total_order_amount {
    type: sum
    sql: ${order_total} ;;
  }

  measure: average_order_amount {
    type: average
    sql: ${order_total} ;;
  }
}
~~~

View Order Items:

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    type: string
    primary_key: yes
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: line_amount {
    type: number
    sql: ${TABLE}.line_amount ;;
  }

  measure: item_count {
    type: count
  }

  measure: total_item_sales {
    type: sum
    sql: ${line_amount} ;;
  }
}
~~~

Explore:

~~~lookml
explore: orders {
  symmetric_aggregates: yes

  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
  }
}
~~~

Trong ví dụ:

- order_count đếm thực thể Orders theo khóa chính.
- total_order_amount tổng hợp Order Total ở grain đơn hàng.
- item_count đếm dòng Order Items.
- total_item_sales tổng hợp giá trị ở grain dòng mặt hàng.
- symmetric_aggregates: yes bật cơ chế cho Explore nếu dialect hỗ trợ.

Khi query dùng measure từ cả hai view, Looker có thể sinh SQL bảo vệ measure Orders khỏi fanout do Order Items.

## 9. Đối chiếu kết quả trước và sau join

Với dữ liệu mẫu:

- Orders có 3 dòng.
- Order Items có 6 dòng.
- Tổng Order Total = 400.
- Tổng Line Amount = 400.

Kết quả kỳ vọng:

| Chỉ số | Đọc trực tiếp từ bảng | Join thô không xử lý fanout |
|---|---:|---:|
| Số dòng Orders | 3 | 6 |
| Số Order ID duy nhất | 3 | 3 |
| Tổng Order Total | 400 | 900 |
| Tổng Line Amount | 400 | 400 |
| SUM(DISTINCT Order Total) | 300 | 300 |

Dòng cuối minh họa một cách sửa sai thường gặp. SUM(DISTINCT order_total) không phải symmetric aggregate đúng nghĩa, vì nó loại các giá trị số giống nhau dù thuộc về hai đơn khác nhau.

O100 và O102 đều có Order Total bằng 100. Hai đơn là hai thực thể khác nhau và cả hai đều phải được tính.

### 9.1. Kết quả mong đợi trong Looker

Khi Explore có cả measure Orders và Order Items, kết quả tổng hợp đúng cần là:

| Measure | Giá trị |
|---|---:|
| Order Count | 3 |
| Total Order Amount | 400 |
| Average Order Amount | 133,33 |
| Item Count | 6 |
| Total Item Sales | 400 |

Nếu Looker trả Total Order Amount = 900, không nên lập tức sửa bằng SUM(DISTINCT value). Hãy kiểm tra primary key, relationship, dialect support và cấu hình Explore.

## 10. Đối chiếu bằng SQL độc lập

Để xác nhận kết quả, hãy chạy SQL trực tiếp trên các bảng nguồn.

### 10.1. Baseline từ Orders

~~~sql
SELECT
  COUNT(*) AS order_rows,
  COUNT(DISTINCT order_id) AS distinct_orders,
  SUM(order_total) AS total_order_amount,
  AVG(order_total) AS average_order_amount
FROM analytics.orders;
~~~

Kết quả mẫu:

| order_rows | distinct_orders | total_order_amount | average_order_amount |
|---:|---:|---:|---:|
| 3 | 3 | 400 | 133,33 |

### 10.2. Baseline từ Order Items

~~~sql
SELECT
  COUNT(*) AS item_rows,
  COUNT(DISTINCT order_item_id) AS distinct_items,
  SUM(line_amount) AS total_item_sales
FROM analytics.order_items;
~~~

Kết quả mẫu:

| item_rows | distinct_items | total_item_sales |
|---:|---:|---:|
| 6 | 6 | 400 |

### 10.3. Chứng minh lỗi khi join thô

~~~sql
SELECT
  COUNT(*) AS joined_rows,
  COUNT(DISTINCT o.order_id) AS distinct_orders,
  SUM(o.order_total) AS naive_order_total,
  SUM(oi.line_amount) AS item_sales,
  SUM(DISTINCT o.order_total) AS naive_distinct_value_total
FROM analytics.orders AS o
LEFT JOIN analytics.order_items AS oi
  ON o.order_id = oi.order_id;
~~~

Kết quả mẫu:

| joined_rows | distinct_orders | naive_order_total | item_sales | naive_distinct_value_total |
|---:|---:|---:|---:|---:|
| 6 | 3 | 900 | 400 | 300 |

Kết quả này cho thấy:

- COUNT(*) đang đếm dòng sau join.
- COUNT(DISTINCT order_id) vẫn nhận diện đúng ba đơn.
- SUM(order_total) bị fanout.
- SUM(DISTINCT order_total) cũng sai vì hai đơn khác nhau cùng có giá trị 100.

### 10.4. Tạo baseline bằng cách tổng hợp Order Items trước khi join

Một cách viết SQL độc lập để giữ grain Orders là tổng hợp Order Items theo order_id trước:

~~~sql
WITH item_totals AS (
  SELECT
    order_id,
    SUM(line_amount) AS item_sales
  FROM analytics.order_items
  GROUP BY order_id
)
SELECT
  COUNT(*) AS order_rows,
  COUNT(DISTINCT o.order_id) AS distinct_orders,
  SUM(o.order_total) AS total_order_amount,
  SUM(i.item_sales) AS total_item_sales
FROM analytics.orders AS o
LEFT JOIN item_totals AS i
  ON o.order_id = i.order_id;
~~~

Vì item_totals có tối đa một dòng cho mỗi order_id, join này không nhân bản dòng Orders. Với dữ liệu mẫu, kết quả là 3 đơn, Order Total 400 và Item Sales 400.

Nếu đơn không có dòng item, SUM(i.item_sales) sẽ bỏ qua NULL. Chỉ dùng COALESCE(..., 0) nếu nghiệp vụ xác nhận đơn không có item tương đương giá trị bằng 0.

SQL pre-aggregation là một baseline hữu ích để kiểm tra logic. Nó không thay thế việc xác minh SQL thực tế mà Looker sinh ra.

## 11. So sánh SQL của Looker với SQL nguồn

Có hai loại SQL cần xem:

1. SQL được Looker sinh ra cho truy vấn Explore.
2. SQL độc lập do người kiểm tra viết trực tiếp trên bảng nguồn.

Quy trình kiểm tra:

1. Mở Explore Orders.
2. Chọn Order Count và Total Order Amount.
3. Thêm Item Count và Total Item Sales để buộc truy vấn sử dụng view Order Items.
4. Chọn cùng phạm vi ngày, vùng, trạng thái và các filter nghiệp vụ.
5. Mở tab SQL trong Data bar.
6. Đọc SQL Looker đã sinh.
7. Chọn Open in SQL Runner để kiểm tra cú pháp hoặc lỗi truy vấn.
8. Chạy các SQL baseline ở phần trước trên database.
9. So sánh từng measure ở cùng grain và cùng phạm vi lọc.
10. Lưu lại SQL, bộ filter, thời điểm và kết quả đối chiếu.

SQL Runner có thể giúp phát hiện lỗi cú pháp và kiểm tra truy vấn do Explore sinh ra. Để xác nhận tính đúng đắn nghiệp vụ, cần so sánh với baseline độc lập từ bảng nguồn.

### 11.1. Không yêu cầu SQL symmetric phải giống SQL viết tay

SQL có symmetric aggregates có thể chứa hàm hash, CAST, SUM(DISTINCT) và biểu thức số dài. SQL độc lập thường đơn giản hơn vì đã biết grain và cách pre-aggregate.

Hai câu SQL không cần giống nhau từng dòng. Điều cần so sánh là:

- Cùng tập bản ghi đầu vào.
- Cùng điều kiện join.
- Cùng filter và thời gian.
- Cùng định nghĩa measure.
- Cùng grain kết quả.
- Cùng kết quả số học theo sai số cho phép.

Không xóa các biểu thức hash khỏi SQL Looker để làm query ngắn hơn. Chúng là một phần của cách Looker thực hiện symmetric aggregates theo dialect.

## 12. Cẩn thận khi group theo dimension ở bảng con

Symmetric aggregates bảo vệ phép tổng hợp tại grain của measure, nhưng không tự quyết định cách phân bổ giá trị cha xuống các nhóm con.

Ví dụ O100 có hai sản phẩm P01 và P02. Nếu đưa Product vào Rows cùng Total Order Amount, toàn bộ Order Total của O100 có thể xuất hiện ở cả nhóm P01 và P02, vì cả hai dòng đều thuộc đơn O100.

Điều này không có nghĩa symmetric aggregates bị lỗi. Nó đang tính giá trị ở cấp đơn hàng trong từng nhóm Product có liên quan.

Trước khi dùng measure cha theo dimension con, cần trả lời:

- Muốn xem toàn bộ giá trị đơn hàng cho mỗi sản phẩm có trong đơn?
- Muốn phân bổ doanh thu đơn hàng theo giá trị dòng sản phẩm?
- Muốn chỉ tính doanh thu ở grain Order Items?
- Muốn hiển thị số đơn duy nhất có chứa sản phẩm?

Nếu cần doanh thu theo sản phẩm, thường nên dùng measure từ Order Items như SUM(line_amount). Nếu cần phân bổ phí vận chuyển hoặc chiết khấu đơn hàng xuống từng sản phẩm, cần quy tắc phân bổ được nghiệp vụ phê duyệt.

Không cộng các nhóm con của một measure cha rồi mặc định tổng phải bằng grand total. Measure ở grain khác nhau có thể không cộng được theo dimension đang hiển thị.

## 13. Phân biệt primary_key với sql_distinct_key

Hai tham số này có vai trò khác nhau.

| Tham số | Mục đích |
|---|---|
| primary_key | Khai báo khóa duy nhất của một view, dùng để nhận diện thực thể và hỗ trợ symmetric aggregates. |
| sql_distinct_key | Xác định khóa nhận diện giá trị duy nhất cho một số measure như sum_distinct, average_distinct, median_distinct và percentile_distinct. |

Ví dụ bảng đã denormalize có phí vận chuyển ở cấp Order nhưng bị lặp trên từng dòng Order Item:

| order_item_id | order_id | order_shipping |
|---|---|---:|
| I001 | O100 | 10 |
| I002 | O100 | 10 |
| I003 | O101 | 20 |
| I004 | O101 | 20 |
| I005 | O101 | 20 |

Nếu dùng SUM(order_shipping), kết quả là 80 thay vì 30.

Có thể định nghĩa measure distinct:

~~~lookml
measure: total_shipping {
  type: sum_distinct
  sql: ${order_shipping} ;;
  sql_distinct_key: ${order_id} ;;
}
~~~

Điều kiện quan trọng: mỗi giá trị order_id phải chỉ tương ứng với một giá trị order_shipping. Nếu cùng một khóa có nhiều giá trị khác nhau, measure sum_distinct không có cơ sở để chọn giá trị đúng.

Không dùng sql_distinct_key như cách thay thế primary_key cho toàn view. Hãy chọn tham số đúng theo grain và mục đích của measure.

## 14. Khi nào symmetric aggregates không được sử dụng?

Có một số trường hợp:

- SQL dialect không hỗ trợ symmetric aggregates.
- Explore khai báo symmetric_aggregates: no.
- Primary key không duy nhất hoặc có NULL.
- Relationship khai báo sai.
- Measure tham chiếu sai grain hoặc dữ liệu nguồn đã trùng.
- Measure đặc biệt không được dialect hỗ trợ trong chế độ distinct.

Khi symmetric aggregates bị tắt hoặc dialect không hỗ trợ và join tạo fanout, Looker có thể ngăn các aggregate measure chạy qua dữ liệu đã fanout. Với LookML runtime mặc định hiện hành, query có thể báo lỗi rằng field không thể được tính vì dữ liệu đã fanout. Measure type count có thể được chuyển thành COUNT DISTINCT khi view có primary key.

Đây là cơ chế bảo vệ để tránh trả số liệu sai. Không nên coi lỗi này là lý do để tắt kiểm tra hoặc ép chạy SUM trực tiếp.

### 14.1. Kiểm tra lỗi measure không xuất hiện

Nếu một measure biến mất khỏi Explore sau khi join:

1. Xác nhận dialect có hỗ trợ symmetric aggregates.
2. Kiểm tra Explore có bật symmetric_aggregates không.
3. Kiểm tra primary key trong tất cả view tham gia join, đặc biệt các view có measure.
4. Kiểm tra khóa có duy nhất và không NULL.
5. Kiểm tra relationship theo đúng chiều.
6. Kiểm tra SQL join.
7. Kiểm tra loại measure và khả năng hỗ trợ của dialect.

Không sửa lỗi bằng cách xóa measure hoặc thay relationship ngẫu nhiên.

## 15. Hiệu năng và giới hạn kỹ thuật

Symmetric aggregates có thể làm SQL phức tạp hơn vì sử dụng các biểu thức distinct và khóa được mã hóa. Do đó, chúng có thể tăng chi phí truy vấn so với phép SUM đơn giản.

Looker có thể tránh dùng cơ chế này khi truy vấn không cần để giữ SQL gọn và hiệu năng tốt hơn.

Khi query chậm:

- Kiểm tra có thực sự cần join các view đang được chọn không.
- Chỉ đưa các view cần thiết vào Explore.
- Xác minh relationship để Looker biết cardinality đúng.
- Kiểm tra kích thước bảng và điều kiện join.
- Đánh giá aggregate hoặc pre-aggregation ở warehouse.
- Kiểm tra SQL do Looker sinh và execution plan của database.
- Không tắt symmetric aggregates nếu chưa có phương án bảo vệ số liệu khác.

### 15.1. Lỗi non-unique key hoặc value overflow

Một số lỗi có thể xuất hiện như:

- Non-unique value/primary key.
- sql_distinct_key không duy nhất.
- Value overflow hoặc collision khi tính SUM.
- SQL dialect không hỗ trợ measure distinct cụ thể.

Cách xử lý:

1. Xác minh uniqueness và NULL của khóa.
2. Xác minh measure và khóa distinct có cùng grain.
3. Kiểm tra kiểu dữ liệu, độ lớn số và precision.
4. Xem tài liệu lỗi chính thức của Looker cho đúng dialect.
5. Chỉ thay đổi precision hoặc cách tính sau khi hiểu tác động làm tròn.

Không giảm precision một cách tùy tiện vì có thể làm mất độ chính xác của số liệu tiền tệ.

## 16. Quy trình kiểm tra symmetric aggregates từng bước

Dùng quy trình sau khi một Explore có nhiều join.

### Bước 1: Ghi lại định nghĩa KPI

- Measure đang tính là gì?
- Measure thuộc view nào?
- Grain của measure là gì?
- Đối tượng cần đếm hoặc cộng là gì?
- Filter nào áp dụng?

### Bước 2: Kiểm tra cấu trúc nguồn

- Xác định primary key của mỗi bảng.
- Xác định grain.
- Kiểm tra khóa NULL và trùng.
- Kiểm tra foreign key và bản ghi mồ côi.
- Xác định bảng nào có quan hệ một-nhiều.

### Bước 3: Kiểm tra LookML

- Primary key được khai báo ở đúng view.
- Relationship đúng chiều và cardinality.
- SQL ON nối đúng khóa.
- Measure thuộc đúng view.
- symmetric_aggregates không bị tắt.
- Dialect hỗ trợ.

### Bước 4: Kiểm tra Explore

- Chạy query chỉ với measure của bảng gốc.
- Thêm dimension từ bảng được join.
- Thêm measure của bảng con.
- Quan sát các measure có thay đổi ngoài dự kiến không.
- Mở tab SQL và lưu câu query.

### Bước 5: Đối chiếu bằng SQL

- Chạy baseline trên từng bảng riêng.
- Chạy SQL join thô để thấy fanout.
- Chạy SQL pre-aggregation để có kết quả tham chiếu.
- So sánh với Looker ở cùng filter và grain.
- Ghi lại sai lệch nếu có.

### Bước 6: Nghiệm thu

- Tổng từ Looker khớp baseline.
- Số lượng entity khớp COUNT DISTINCT.
- Không có primary key lỗi.
- Relationship đã được xác minh.
- Có giải thích cho measure không cộng được giữa các nhóm con.
- SQL và bộ filter đã được lưu để tái lập.

## 17. Bài tập độc lập: kiểm tra tổng đơn hàng sau join

Một doanh nghiệp có hai bảng.

Orders:

| order_id | customer_id | order_total |
|---|---|---:|
| O100 | C01 | 100 |
| O101 | C02 | 200 |
| O102 | C03 | 100 |

Order Items:

| order_item_id | order_id | line_amount |
|---|---|---:|
| I001 | O100 | 60 |
| I002 | O100 | 40 |
| I003 | O101 | 80 |
| I004 | O101 | 70 |
| I005 | O101 | 50 |
| I006 | O102 | 100 |

Đơn vị tiền: nghìn VND.

### 17.1. Yêu cầu

1. Xác định grain của Orders và Order Items.
2. Xác định primary key cho mỗi view.
3. Xác định relationship nếu Explore bắt đầu từ Orders.
4. Tính tổng Order Total và tổng Line Amount trực tiếp từ từng bảng.
5. Tính số dòng sau join.
6. Tính SUM(order_total) ngây thơ trên kết quả join.
7. Tính SUM(DISTINCT order_total) và giải thích vì sao không đúng.
8. Viết LookML khai báo primary key và relationship.
9. Viết SQL baseline và SQL pre-aggregation.
10. Nêu điều kiện để symmetric aggregates hoạt động.
11. Giải thích các bước đối chiếu SQL từ Looker Explore.
12. Giải thích vì sao measure Order Total theo Product có thể không cộng được theo các nhóm Product.

### 17.2. Đáp án tự đối chiếu

**Grain và khóa:**

- Orders: một dòng mỗi order_id; primary key là order_id.
- Order Items: một dòng mỗi order_item_id; primary key là order_item_id.
- Explore bắt đầu từ Orders và join Order Items: relationship one_to_many.

**Tổng từ bảng nguồn:**

- Order Total = 100 + 200 + 100 = 400.
- Line Amount = 60 + 40 + 80 + 70 + 50 + 100 = 400.
- Số đơn = 3.
- Số dòng mặt hàng = 6.

**Sau join:**

- Số dòng = 6.
- COUNT(DISTINCT order_id) = 3.
- SUM(order_total) ngây thơ = 900.
- SUM(line_amount) = 400.
- SUM(DISTINCT order_total) = 300, vì hai đơn khác nhau đều có giá trị 100 nhưng bị gộp thành một giá trị.

**Kết quả Looker cần đối chiếu:**

- Order Count = 3.
- Total Order Amount = 400.
- Average Order Amount = 133,33.
- Item Count = 6.
- Total Item Sales = 400.

**Điều kiện áp dụng:**

- Dialect hỗ trợ symmetric aggregates.
- Explore bật symmetric aggregates.
- order_id và order_item_id là khóa duy nhất, không NULL.
- relationship one_to_many đúng theo chiều Orders sang Order Items.
- SQL ON nối đúng order_id.
- Measure được khai báo ở đúng view.

**Đối chiếu SQL:**

Chạy baseline trên Orders, baseline trên Order Items, sau đó chạy join thô và query pre-aggregation. So sánh với các measure trong Explore khi cùng filter và cùng grain.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tổng Order Total tăng sau join | Fanout, symmetric aggregates không hoạt động hoặc cấu hình sai. | Kiểm tra dialect, primary key, relationship và Explore setting. |
| Measure biến mất khỏi Explore | Dialect không hỗ trợ hoặc PK/relationship không hợp lệ. | Kiểm tra điều kiện join và tài liệu lỗi. |
| Lỗi Non-Unique Primary Key | Khóa trùng hoặc NULL. | Kiểm tra dữ liệu và tạo khóa chuẩn. |
| SUM(DISTINCT amount) thấp hơn tổng nguồn | Nhiều entity khác nhau có cùng giá trị amount. | Dùng khóa thực thể, không DISTINCT trên giá trị tiền. |
| Count đơn bằng số dòng item | Đang đếm dòng join thay vì order key. | Dùng measure count dựa trên primary key hoặc count distinct đúng grain. |
| Relationship one_to_one nhưng dữ liệu một-nhiều | Cardinality khai báo sai. | Kiểm tra dữ liệu và khai báo đúng chiều. |
| SQL có hash và SUM(DISTINCT) rất dài | Looker đang tạo symmetric aggregate theo dialect. | Đối chiếu kết quả; không tự xóa biểu thức. |
| SQL Runner chạy được nhưng KPI vẫn sai | Query hợp lệ về cú pháp nhưng logic hoặc grain sai. | Đối chiếu baseline và định nghĩa KPI. |
| SUM Order Total theo Product không cộng bằng tổng đơn | Measure ở grain Order đang xuất hiện trong nhiều nhóm Product. | Xác định quy tắc phân bổ hoặc dùng measure ở grain dòng hàng. |
| SUM_DISTINCT trả sai | sql_distinct_key không duy nhất hoặc một key có nhiều measure value. | Kiểm tra điều kiện một key tương ứng đúng một giá trị measure. |
| Lỗi Value Overflow | Giá trị lớn, kiểu số hoặc precision không phù hợp. | Kiểm tra kiểu dữ liệu và hướng dẫn precision theo dialect. |
| Query chậm sau khi thêm join | Fanout, join rộng hoặc symmetric aggregate có chi phí. | Tối ưu mô hình, filter, pre-aggregation và SQL. |

## 19. Checklist nghiệm thu symmetric aggregates

### Cấu trúc dữ liệu

- [ ] Đã xác định grain của từng bảng.
- [ ] Đã xác định primary key của từng view.
- [ ] Primary key không NULL.
- [ ] Primary key không trùng.
- [ ] Foreign key và bản ghi mồ côi đã được kiểm tra.
- [ ] Đã xác định hướng fanout và cardinality.

### LookML

- [ ] SQL dialect hỗ trợ symmetric aggregates.
- [ ] Explore không tắt symmetric_aggregates.
- [ ] Tất cả view tham gia join đã khai báo primary key đúng; khóa của view có measure đã được kiểm tra kỹ.
- [ ] Relationship được khai báo theo đúng chiều.
- [ ] SQL ON nối đúng khóa.
- [ ] Measure được khai báo tại đúng grain.
- [ ] sql_distinct_key chỉ dùng cho distinct measure đúng mục đích.
- [ ] Đã kiểm tra measure median/percentile nếu có.

### Đối chiếu SQL

- [ ] Đã chạy baseline trên bảng gốc.
- [ ] Đã chạy SQL join thô để kiểm tra fanout.
- [ ] Đã tính COUNT DISTINCT của entity.
- [ ] Đã chạy SQL pre-aggregation nếu cần.
- [ ] Đã mở SQL tab trong Explore.
- [ ] Đã kiểm tra query trong SQL Runner.
- [ ] Đã dùng cùng filter, thời gian và phạm vi dữ liệu.
- [ ] Đã đối chiếu từng measure với baseline.
- [ ] Đã kiểm tra measure theo dimension ở bảng con.
- [ ] Đã lưu bằng chứng và kết quả kiểm thử.

## 20. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Looker hiện hành khi kiểm tra symmetric aggregates:

1. [Understanding symmetric aggregates](https://docs.cloud.google.com/looker/docs/best-practices/understanding-symmetric-aggregates) — fanout, nguyên lý hoạt động và cách đọc SQL symmetric aggregates.
2. [symmetric_aggregates parameter](https://docs.cloud.google.com/looker/docs/reference/param-explore-symmetric-aggregates) — giá trị mặc định, bật/tắt và giới hạn theo dialect.
3. [Working with joins in LookML](https://docs.cloud.google.com/looker/docs/working-with-joins) — join, type, relationship và sql_on.
4. [Getting the relationship parameter right](https://docs.cloud.google.com/looker/docs/best-practices/how-to-use-the-relationship-parameter-correctly) — cách xác định cardinality và relationship.
5. [primary_key parameter](https://docs.cloud.google.com/looker/docs/reference/param-field-primary-key) — khai báo khóa chính cho view.
6. [sql_distinct_key parameter](https://docs.cloud.google.com/looker/docs/reference/param-field-sql-distinct-key) — khóa cho các measure sum_distinct và average_distinct.
7. [Measure types](https://docs.cloud.google.com/looker/docs/reference/param-measure-types) — cách hoạt động của sum, average, count và các measure distinct.
8. [Why aren't my measures coming through a join?](https://docs.cloud.google.com/looker/docs/best-practices/how-to-troubleshoot-when-measures-dont-come-through-a-join) — xử lý measure không xuất hiện sau join.
9. [Using SQL Runner to create queries and Explores](https://docs.cloud.google.com/looker/docs/sql-runner-create-queries-and-explores) — kiểm tra SQL được sinh từ Explore.

**Ghi nhớ:** Symmetric aggregates không sửa được mọi lỗi mô hình. Hãy kiểm tra dialect, primary key duy nhất và không NULL, relationship đúng chiều, join condition và grain của measure. Sau đó đối chiếu kết quả Explore với SQL độc lập trên bảng nguồn. Đặc biệt, SUM(DISTINCT giá trị tiền) không thay thế được symmetric aggregates vì hai thực thể khác nhau có thể có cùng giá trị.
