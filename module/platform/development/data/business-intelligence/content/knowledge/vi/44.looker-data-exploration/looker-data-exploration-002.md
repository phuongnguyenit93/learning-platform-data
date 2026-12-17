# Khai báo điều kiện nối và relationship tương ứng với quan hệ khóa

Một doanh nghiệp bán lẻ có các bảng Customers, Orders và Order Items. Một khách hàng có thể tạo nhiều đơn hàng; một đơn hàng có thể chứa nhiều dòng sản phẩm. Khi nhóm BI tạo Explore trên bảng Orders, họ cần nối Customers để phân tích doanh thu theo khách hàng và nối Order Items để phân tích số lượng sản phẩm. Nếu khai báo sai khóa nối hoặc mô tả sai relationship, kết quả có thể bị nhân dòng, làm doanh thu tăng gấp nhiều lần hoặc đếm khách hàng không chính xác.

Trong chương **Khám phá dữ liệu trong Looker** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn khai báo điều kiện nối trong LookML và mô tả đúng quan hệ giữa các view. Người học sẽ xác định primary key và foreign key, viết điều kiện nối bằng sql_on, chọn relationship theo lực lượng bản ghi từ Explore gốc tới view được nối, xử lý khóa ghép, và kiểm tra nguy cơ fanout. Bài học cũng trình bày cách Looker sử dụng thông tin khóa và relationship để tính measure, cách kiểm tra truy vấn được sinh ra và cách xác minh số liệu trước khi đưa Explore vào sử dụng.

> **Nguyên tắc:** relationship mô tả số lượng bản ghi có thể khớp từ view gốc của Explore sang view được nối. Hãy xác định chiều quan hệ từ Explore base view trước khi chọn one_to_one, many_to_one, one_to_many hoặc many_to_many.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt primary key, foreign key, join condition và relationship.
2. Xác định độ hạt của các bảng trước khi khai báo join.
3. Định nghĩa primary key trong LookML bằng primary_key: yes.
4. Viết điều kiện nối bằng sql_on với các field của hai view.
5. Chọn đúng relationship theo hướng Explore base view → joined view.
6. Phân biệt one_to_one, many_to_one, one_to_many và many_to_many.
7. Xử lý khóa ghép và điều kiện nối nhiều cột.
8. Giải thích fanout và tác động tới SUM, COUNT và các measure.
9. Hiểu vai trò của symmetric aggregates khi dialect hỗ trợ.
10. Kiểm tra khóa trùng, khóa mồ côi và số liệu trước/sau khi nối.

## 2. Tình huống và độ hạt dữ liệu

Doanh nghiệp có ba bảng:

**Customers** — một dòng cho mỗi khách hàng:

| customer_id | customer_name | region |
|---|---|---|
| C001 | An | HCM |
| C002 | Bình | Hanoi |
| C003 | Chi | Danang |

**Orders** — một dòng cho mỗi đơn hàng:

| order_id | customer_id | order_date | order_total |
|---|---|---|---:|
| O1001 | C001 | 01/03/2025 | 100.000 |
| O1002 | C001 | 03/03/2025 | 150.000 |
| O1003 | C002 | 04/03/2025 | 200.000 |
| O1004 | C003 | 05/03/2025 | 120.000 |

**Order Items** — một dòng cho mỗi sản phẩm trong đơn:

| order_item_id | order_id | product_id | quantity | line_total |
|---|---|---|---:|---:|
| I001 | O1001 | P01 | 1 | 60.000 |
| I002 | O1001 | P02 | 2 | 40.000 |
| I003 | O1002 | P03 | 1 | 150.000 |
| I004 | O1003 | P01 | 2 | 200.000 |
| I005 | O1004 | P04 | 1 | 120.000 |

Độ hạt của từng bảng:

| Bảng | Độ hạt | Khóa chính | Khóa ngoại |
|---|---|---|---|
| Customers | Một dòng/khách hàng | customer_id | Không có trong ví dụ |
| Orders | Một dòng/đơn hàng | order_id | customer_id → Customers.customer_id |
| Order Items | Một dòng/đơn sản phẩm | order_item_id | order_id → Orders.order_id |

Các quan hệ:

- Một khách hàng có thể có nhiều đơn hàng.
- Mỗi đơn hàng thuộc về tối đa một khách hàng.
- Một đơn hàng có thể có nhiều dòng sản phẩm.
- Mỗi dòng sản phẩm thuộc về một đơn hàng.

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    CUSTOMERS {
        string customer_id PK
        string customer_name
    }
    ORDERS {
        string order_id PK
        string customer_id FK
        decimal order_total
    }
    ORDER_ITEMS {
        string order_item_id PK
        string order_id FK
        decimal line_total
    }
~~~

Trước khi viết LookML, cần xác nhận độ hạt và tính duy nhất của khóa ở dữ liệu nguồn. LookML mô tả quan hệ; nó không tự tạo ràng buộc primary key hoặc foreign key trong database.

## 3. Phân biệt khóa và điều kiện nối

### 3.1. Primary key

Primary key nhận diện duy nhất một bản ghi trong bảng. Một primary key đúng phải:

- Không trùng giữa các bản ghi.
- Không NULL.
- Ổn định theo thời gian.
- Đại diện đúng độ hạt của view.

Ví dụ:

- Customers.customer_id duy nhất cho từng khách hàng.
- Orders.order_id duy nhất cho từng đơn.
- Order_Items.order_item_id duy nhất cho từng dòng sản phẩm.

Trong LookML, khai báo dimension khóa:

~~~lookml
view: customers {
  sql_table_name: analytics.customers ;;

  dimension: customer_id {
    primary_key: yes
    sql: ${TABLE}.customer_id ;;
  }
}
~~~

primary_key: yes báo cho Looker biết dimension này là khóa duy nhất của view. Chỉ khai báo khi dữ liệu thực sự thỏa mãn tính duy nhất và không NULL.

### 3.2. Foreign key

Foreign key là trường ở bảng con tham chiếu tới khóa của bảng cha. Trong ví dụ:

- Orders.customer_id tham chiếu Customers.customer_id.
- Order_Items.order_id tham chiếu Orders.order_id.

Foreign key có thể lặp lại vì nhiều đơn có thể thuộc cùng khách hàng. Không khai báo Orders.customer_id là primary key nếu một khách hàng có thể có nhiều đơn.

### 3.3. Join condition

Join condition mô tả cách ghép bản ghi của hai view. Với ví dụ Orders và Customers:

~~~sql
orders.customer_id = customers.customer_id
~~~

Trong LookML, điều kiện này được khai báo bằng sql_on. Nó xác định cặp khóa dùng để ghép, còn relationship mô tả số lượng bản ghi có thể khớp theo quan hệ đó.

Hai khái niệm không thay thế nhau:

- sql_on trả lời: ghép theo cột nào và điều kiện nào?
- relationship trả lời: một bản ghi phía Explore có thể khớp bao nhiêu bản ghi phía view được nối?

## 4. Khai báo view và primary key trong LookML

### 4.1. View Customers

~~~lookml
view: customers {
  sql_table_name: analytics.customers ;;

  dimension: customer_id {
    primary_key: yes
    sql: ${TABLE}.customer_id ;;
  }

  dimension: customer_name {
    sql: ${TABLE}.customer_name ;;
  }

  dimension: region {
    sql: ${TABLE}.region ;;
  }
}
~~~

### 4.2. View Orders

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    sql: ${TABLE}.customer_id ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  measure: total_order_value {
    type: sum
    sql: ${TABLE}.order_total ;;
    value_format_name: decimal_0
  }

  measure: order_count {
    type: count_distinct
    sql: ${order_id} ;;
  }
}
~~~

### 4.3. View Order Items

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: order_item_id {
    primary_key: yes
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    sql: ${TABLE}.order_id ;;
  }

  dimension: product_id {
    sql: ${TABLE}.product_id ;;
  }

  dimension: quantity {
    type: number
    sql: ${TABLE}.quantity ;;
  }

  measure: item_revenue {
    type: sum
    sql: ${TABLE}.line_total ;;
    value_format_name: decimal_0
  }
}
~~~

Các ví dụ dùng schema analytics minh họa. Khi triển khai, thay bằng schema và tên bảng thật của môi trường. Đảm bảo các view được khai báo và đưa vào model file theo cấu trúc dự án LookML.

## 5. Khai báo join và relationship

### 5.1. Orders nối Customers: many_to_one

Explore có view gốc là Orders. Nhiều đơn hàng có thể cùng tham chiếu một khách hàng, nhưng mỗi đơn hàng chỉ khớp tối đa một khách hàng:

~~~lookml
explore: orders {
  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
    relationship: many_to_one
  }
}
~~~

Diễn giải từ hướng Explore Orders sang Customers:

- Một dòng Orders có một hoặc không có khách hàng khớp.
- Nhiều dòng Orders có thể khớp cùng một dòng Customers.
- Relationship là many_to_one.

Đây là quan hệ phù hợp để phân tích tổng doanh thu đơn hàng theo region hoặc customer_name.

### 5.2. Orders nối Order Items: one_to_many

~~~lookml
explore: orders {
  join: order_items {
    type: left_outer
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
~~~

Từ hướng Orders sang Order Items:

- Một đơn hàng có thể khớp nhiều dòng sản phẩm.
- Mỗi dòng Order Items thuộc về một đơn hàng.
- Relationship là one_to_many.

Nếu một Explore cần nối cả Customers và Order Items:

~~~lookml
explore: orders {
  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
    relationship: many_to_one
  }

  join: order_items {
    type: left_outer
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
~~~

### 5.3. Relationship phụ thuộc hướng Explore

Cùng hai bảng có thể được mô tả bằng relationship khác nhau khi đổi view gốc.

| Explore gốc | View được nối | Relationship |
|---|---|---|
| Orders | Customers | many_to_one |
| Customers | Orders | one_to_many |
| Orders | Order Items | one_to_many |
| Order Items | Orders | many_to_one |

Đừng chọn relationship chỉ dựa trên câu nói “Customers và Orders là one-to-many”. Hãy xác định view gốc của Explore và đọc theo hướng từ view gốc tới view được nối.

### 5.4. Các loại relationship

| Relationship | Ý nghĩa từ view gốc sang view được nối | Ví dụ |
|---|---|---|
| one_to_one | Mỗi bản ghi phía gốc khớp tối đa một bản ghi phía nối và ngược lại | User ↔ User Profile |
| many_to_one | Nhiều bản ghi phía gốc có thể khớp cùng một bản ghi phía nối | Orders → Customers |
| one_to_many | Một bản ghi phía gốc có thể khớp nhiều bản ghi phía nối | Orders → Order Items |
| many_to_many | Nhiều bản ghi ở mỗi phía có thể khớp nhiều bản ghi phía kia | Students ↔ Courses qua Enrollment |

Chọn relationship dựa trên dữ liệu thực tế, không chỉ dựa trên tên cột hoặc sơ đồ thiết kế ban đầu.

## 6. Chọn loại join phù hợp

relationship và join type là hai thuộc tính khác nhau:

- relationship mô tả cardinality.
- type xác định kiểu phép nối SQL.

Các kiểu thường gặp:

| Join type | Kết quả |
|---|---|
| left_outer | Giữ mọi dòng phía view gốc; thêm cột phía nối khi có bản ghi khớp |
| inner | Chỉ giữ dòng có bản ghi khớp ở cả hai phía |
| full_outer | Giữ dòng ở cả hai phía, kể cả không khớp |
| cross | Kết hợp mọi dòng của hai phía; có thể tạo tích Descartes rất lớn |

Ví dụ:

~~~lookml
join: customers {
  type: left_outer
  sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
  relationship: many_to_one
}
~~~

left_outer thường phù hợp khi cần giữ đơn hàng kể cả khi thiếu thông tin khách hàng khớp. Nếu dùng inner, đơn hàng có customer_id không tồn tại trong Customers sẽ bị loại khỏi kết quả.

Không đổi join type để “sửa” số liệu bị thiếu nếu chưa xác định bản ghi không khớp có nên được giữ theo nghiệp vụ hay không.

## 7. Khóa ghép và điều kiện nối nhiều cột

Một số hệ thống không có một cột đơn lẻ đủ nhận diện bản ghi. Ví dụ customer_id chỉ duy nhất trong từng tenant:

| tenant_id | customer_id | customer_name |
|---|---|---|
| T01 | C001 | An |
| T02 | C001 | Bình |

Nếu chỉ nối customer_id, đơn của T01 có thể ghép nhầm khách hàng T02.

### 7.1. Nối theo khóa ghép

~~~lookml
join: customers {
  type: left_outer
  sql_on:
    ${orders.tenant_id} = ${customers.tenant_id}
    AND ${orders.customer_id} = ${customers.customer_id} ;;
  relationship: many_to_one
}
~~~

Điều kiện phải dùng đủ các thành phần của khóa. Bỏ tenant_id sẽ làm join sai phạm vi.

### 7.2. Khai báo primary key cho khóa ghép

Looker cần biết một dimension đại diện khóa duy nhất của view. Với khóa ghép, có thể tạo một khóa chuẩn ở tầng warehouse, ví dụ tenant_customer_key, được bảo đảm duy nhất và không NULL, rồi khai báo:

~~~lookml
dimension: tenant_customer_key {
  primary_key: yes
  sql: ${TABLE}.tenant_customer_key ;;
}
~~~

Nếu tạo khóa ghép bằng biểu thức nối chuỗi trong LookML, phải bảo đảm biểu thức xử lý NULL, kiểu dữ liệu, dấu phân cách và va chạm giá trị nhất quán theo dialect. Ưu tiên một khóa chuẩn đã được kiểm soát ở tầng dữ liệu khi có thể.

### 7.3. Không dùng tên cột giống nhau làm bằng chứng đủ để nối

Hai cột cùng tên customer_id không nhất thiết cùng miền giá trị hoặc cùng định nghĩa. Kiểm tra:

- Cùng kiểu dữ liệu và chuẩn hóa định dạng.
- Cùng hệ thống định danh.
- Cùng tenant/organization nếu có phân vùng.
- Có xử lý leading zeros, khoảng trắng và chữ hoa/thường.
- Tỷ lệ NULL và orphan key.

## 8. Fanout và vì sao relationship quan trọng

Fanout xảy ra khi phép nối làm một bản ghi ở view gốc xuất hiện nhiều lần trong tập kết quả. Điều này đặc biệt quan trọng khi tổng hợp measure từ view gốc.

### 8.1. Ví dụ nhân doanh thu đơn hàng

Orders có:

| order_id | order_total |
|---|---:|
| O1001 | 100.000 |
| O1002 | 150.000 |

Order Items có hai dòng cho O1001 và một dòng cho O1002. Sau khi nối:

| order_id | order_total | order_item_id |
|---|---:|---|
| O1001 | 100.000 | I001 |
| O1001 | 100.000 | I002 |
| O1002 | 150.000 | I003 |

Nếu tính SUM(order_total) trên tập dòng join thô:

\[
100.000 + 100.000 + 150.000 = 350.000
\]

Trong khi tổng doanh thu Orders thực tế là:

\[
100.000 + 150.000 = 250.000
\]

O1001 bị lặp hai lần do có hai dòng sản phẩm.

### 8.2. Vai trò của relationship và primary key trong Looker

Looker có thể dùng thông tin primary key và relationship để tạo symmetric aggregates trên các dialect hỗ trợ, giúp tránh một số lỗi fanout khi tính measure. Nhưng điều này phụ thuộc:

- Primary key của từng view được khai báo chính xác.
- Khóa thực sự duy nhất và không NULL.
- Relationship mô tả đúng cardinality.
- Dialect và kiểu truy vấn hỗ trợ tính năng cần thiết.

Nếu khai báo Orders → Order Items là many_to_one trong khi thực tế là one_to_many, Looker có thể hiểu sai cách xử lý tổng hợp. Nếu order_id bị khai báo primary_key nhưng có trùng, kết quả bảo vệ fanout cũng không đáng tin cậy.

Không xem symmetric aggregates là lý do để bỏ qua việc xác minh khóa hoặc relationship.

### 8.3. Measure ở đúng độ hạt

- Doanh thu đơn hàng: measure ở view Orders, dùng order_total.
- Doanh thu dòng sản phẩm: measure ở view Order Items, dùng line_total.
- Số đơn: đếm distinct order_id.
- Số dòng sản phẩm: đếm distinct order_item_id.

Khi Explore có nhiều join one_to_many, kiểm tra generated SQL và kết quả cho từng measure. Không cộng measure ở hai độ hạt khác nhau nếu chưa xác định ý nghĩa nghiệp vụ.

## 9. Kiểm tra dữ liệu khóa trước khi khai báo relationship

### 9.1. Kiểm tra khóa chính bị trùng

Ví dụ kiểm tra Customers:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM analytics.customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Kiểm tra Orders:

~~~sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là không có dòng nào.

### 9.2. Kiểm tra khóa NULL

~~~sql
SELECT COUNT(*) AS null_customer_keys
FROM analytics.customers
WHERE customer_id IS NULL;
~~~

Với primary key, kết quả mong đợi là 0. Nếu có NULL, cần xác định dữ liệu lỗi hay có quy tắc đặc biệt trước khi khai báo primary_key: yes.

### 9.3. Kiểm tra foreign key mồ côi

~~~sql
SELECT
    o.order_id,
    o.customer_id
FROM analytics.orders AS o
LEFT JOIN analytics.customers AS c
    ON o.customer_id = c.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.customer_id IS NULL;
~~~

Các dòng trả về là đơn có customer_id nhưng không tìm được khách hàng tương ứng. Cần quyết định giữ đơn với thông tin khách hàng NULL, sửa dữ liệu nguồn hay ánh xạ sang bản ghi Unknown theo quy tắc mô hình.

### 9.4. Kiểm tra cardinality

Để kiểm tra quan hệ Orders → Customers là many_to_one, xác minh customer_id trong Customers duy nhất. Nhiều đơn cùng customer_id ở Orders là bình thường.

Để kiểm tra Orders → Order Items là one_to_many, xem số dòng item trên mỗi order:

~~~sql
SELECT
    order_id,
    COUNT(*) AS item_rows
FROM analytics.order_items
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Các dòng trả về chứng minh có đơn có nhiều item. Cần thêm kiểm tra một dòng item không thuộc nhiều đơn; điều này được bảo đảm nếu order_item_id là khóa duy nhất và mỗi dòng chỉ có một order_id.

## 10. Kiểm thử Explore sau khi nối

Không kết thúc kiểm tra ngay sau khi LookML compile thành công. Hãy chạy các truy vấn đại diện.

### 10.1. Kiểm thử Explore Orders → Customers

Chọn các field:

- Orders Order ID.
- Customers Customer Name.
- Orders Total Order Value.
- Orders Order Count.

Kết quả cần có bốn đơn hàng và tổng doanh thu:

\[
100.000 + 150.000 + 200.000 + 120.000 = 570.000\ \text{VND}
\]

Nhóm theo customer:

| Customer | Số đơn | Doanh thu |
|---|---:|---:|
| An | 2 | 250.000 |
| Bình | 1 | 200.000 |
| Chi | 1 | 120.000 |
| **Tổng** | **4** | **570.000** |

Nếu số đơn hoặc doanh thu tăng khi thêm Customers fields, kiểm tra customer key bị trùng hoặc relationship không đúng.

### 10.2. Kiểm thử Explore Orders → Order Items

Chọn:

- Orders Order ID.
- Orders Total Order Value.
- Order Items Order Item ID.
- Order Items Item Revenue.

Tổng line revenue:

\[
60.000 + 40.000 + 150.000 + 200.000 + 120.000
= 570.000\ \text{VND}
\]

Tổng order revenue cũng bằng 570.000 VND trong bộ dữ liệu mẫu. Tuy nhiên, khi xem ở cấp dòng item, O1001 xuất hiện hai lần. Hãy xác nhận measure order_total vẫn không bị nhân đôi nhờ cấu hình khóa/relationship và symmetric aggregates trên dialect đang dùng.

### 10.3. Kiểm tra generated SQL

Trong Explore, mở SQL hoặc phần xem truy vấn được sinh:

1. Kiểm tra điều kiện ON dùng đúng khóa.
2. Kiểm tra đủ các cột nếu dùng khóa ghép.
3. Kiểm tra join type đúng yêu cầu giữ hay loại bản ghi không khớp.
4. Kiểm tra GROUP BY và các phép tổng hợp.
5. Xác nhận không có join ngoài ý muốn hoặc join trùng view.
6. Chạy truy vấn đối chứng trực tiếp ở warehouse nếu kết quả bất thường.

## 11. Relationship nhiều-nhiều và bảng bridge

Nhiều-nhiều xuất hiện khi một bản ghi phía A có thể liên kết nhiều bản ghi phía B và ngược lại. Ví dụ:

- Một sinh viên học nhiều khóa học.
- Một khóa học có nhiều sinh viên.

Quan hệ được triển khai qua Enrollment:

| student_id | course_id | enrollment_date |
|---|---|---|
| S001 | K01 | 01/01/2025 |
| S001 | K02 | 03/01/2025 |
| S002 | K01 | 04/01/2025 |

Một thiết kế Explore có thể lấy Students làm gốc, nối Enrollment theo one_to_many, rồi nối Courses theo many_to_one:

~~~lookml
explore: students {
  join: enrollments {
    type: left_outer
    sql_on: ${students.student_id} = ${enrollments.student_id} ;;
    relationship: one_to_many
  }

  join: courses {
    type: left_outer
    sql_on: ${enrollments.course_id} = ${courses.course_id} ;;
    relationship: many_to_one
  }
}
~~~

Cách triển khai qua bridge table giúp biểu diễn từng liên kết rõ ràng. Nếu nối trực tiếp hai bảng nhiều-nhiều mà không qua bảng liên kết hoặc không có khóa/điều kiện đầy đủ, kết quả có thể tạo tích tổ hợp ngoài ý muốn.

Nếu một join thực sự là many_to_many, khai báo đúng relationship và kiểm thử kỹ mọi measure. Cân nhắc mô hình bridge, bảng tổng hợp hoặc Explore riêng để giữ độ hạt dễ hiểu.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Khai báo sai primary_key | Looker hiểu sai tính duy nhất và có thể tổng hợp sai. | Kiểm tra trùng/NULL trước khi đánh dấu primary_key: yes. |
| Nối chỉ bằng một phần khóa ghép | Ghép nhầm tenant hoặc thực thể cùng mã. | Dùng đầy đủ mọi thành phần khóa trong sql_on. |
| Đảo many_to_one và one_to_many | Mô tả cardinality sai theo hướng Explore. | Đọc từ base view sang joined view. |
| Mặc định mọi join là many_to_one | Sai với bảng chi tiết hoặc bridge. | Xác minh số bản ghi khớp ở hai phía. |
| Dùng inner join khi cần giữ dòng không khớp | Đơn hàng thiếu dimension bị loại khỏi Explore. | Chọn left_outer nếu nghiệp vụ cần giữ bản ghi gốc. |
| Khai báo relationship mà không kiểm tra dữ liệu | Metadata mô hình không phản ánh nguồn thật. | Chạy kiểm tra uniqueness và cardinality trên warehouse. |
| Không khai báo primary key cho view | Looker thiếu thông tin nhận diện bản ghi cho các phép tổng hợp cần khóa. | Khai báo primary key thật và kiểm chứng. |
| Bỏ qua fanout | SUM hoặc COUNT có thể tăng do dòng bị nhân. | Kiểm tra generated SQL, symmetric aggregates và độ hạt measure. |
| Dùng measure Orders ở cấp Order Items mà không xác minh | Tổng doanh thu đơn hàng có thể bị cộng lặp. | Dùng measure đúng view và kiểm tra kết quả với số liệu gốc. |
| Xem symmetric aggregates như cơ chế tự sửa mọi lỗi | Khóa sai hoặc dialect không hỗ trợ vẫn có thể cho kết quả sai/lỗi. | Xác nhận khóa, relationship và hỗ trợ dialect. |
| Nối trực tiếp quan hệ nhiều-nhiều thiếu bridge | Sinh tổ hợp dòng không mong muốn. | Dùng bridge table hoặc mô hình trung gian có độ hạt rõ. |

## 13. Bài thực hành có đáp án

Một hệ thống thương mại có ba bảng:

**Customers**

| customer_id | customer_name |
|---|---|
| C01 | An |
| C02 | Bình |

**Orders**

| order_id | customer_id | order_total |
|---|---|---:|
| O01 | C01 | 100.000 |
| O02 | C01 | 150.000 |
| O03 | C02 | 200.000 |

**Order Items**

| order_item_id | order_id | line_total |
|---|---|---:|
| I01 | O01 | 60.000 |
| I02 | O01 | 40.000 |
| I03 | O02 | 150.000 |
| I04 | O03 | 200.000 |

Các giả định:

- customer_id duy nhất trong Customers.
- order_id duy nhất trong Orders.
- order_item_id duy nhất trong Order Items.
- Một khách hàng có nhiều đơn.
- Một đơn có nhiều dòng sản phẩm.
- Mỗi dòng item chỉ thuộc một đơn.

### Yêu cầu

1. Khai báo primary key cho ba view.
2. Nếu Explore gốc là Orders và nối Customers, relationship là gì?
3. Nếu Explore gốc là Orders và nối Order Items, relationship là gì?
4. Viết sql_on cho Orders nối Customers.
5. Tính tổng order_total từ bảng Orders.
6. Nếu nối Orders với Order Items thô, vì sao O01 xuất hiện hai lần?
7. Nếu khai báo Orders → Order Items là many_to_one, metadata đó đúng không?
8. Nêu ba kiểm tra cần chạy trước khi đánh dấu customer_id là primary key.

### Đáp án tự đối chiếu

**1. Primary key:**

- Customers.customer_id.
- Orders.order_id.
- Order Items.order_item_id.

**2. Orders → Customers:** many_to_one vì nhiều đơn có thể thuộc cùng một khách hàng.

**3. Orders → Order Items:** one_to_many vì một đơn có thể có nhiều dòng sản phẩm.

**4. Điều kiện nối:**

~~~lookml
join: customers {
  type: left_outer
  sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
  relationship: many_to_one
}
~~~

**5. Tổng order_total:**

\[
100.000 + 150.000 + 200.000 = 450.000\ \text{VND}
\]

**6. O01 lặp:** O01 có hai dòng Order Items, nên sau join, order_total 100.000 xuất hiện trên hai dòng kết quả.

**7. Relationship many_to_one:** Không đúng. Từ Orders sang Order Items phải là one_to_many.

**8. Kiểm tra khóa:** Không có giá trị customer_id trùng; không có customer_id NULL; kiểm tra định dạng/kiểu dữ liệu và tính ổn định của mã; kiểm tra foreign key Orders.customer_id có khớp Customers.customer_id theo quy tắc nguồn.

## 14. Checklist trước khi đưa Explore vào sử dụng

- [ ] Xác định độ hạt của từng view.
- [ ] Xác định primary key thật và kiểm tra không trùng/NULL.
- [ ] Xác định foreign key và phạm vi giá trị tham chiếu.
- [ ] Viết sql_on với đủ thành phần của khóa.
- [ ] Chọn join type phù hợp với yêu cầu giữ bản ghi không khớp.
- [ ] Chọn relationship theo hướng Explore base view → joined view.
- [ ] Xác minh cardinality trên dữ liệu thật, không dựa riêng vào tên cột.
- [ ] Kiểm tra khóa ghép và tenant key nếu có.
- [ ] Đánh giá nguy cơ fanout trước khi thêm measure từ nhiều view.
- [ ] Xác nhận symmetric aggregates và dialect support khi dựa vào tính năng này.
- [ ] Kiểm tra generated SQL và kết quả tổng hợp.
- [ ] Đối chiếu COUNT, COUNTD và SUM với truy vấn warehouse.
- [ ] Kiểm thử cả bản ghi khớp và không khớp.
- [ ] Kiểm tra các Explore có join bridge/many-to-many.
- [ ] Ghi lại định nghĩa quan hệ và owner chịu trách nhiệm khi schema thay đổi.

**Kết luận:** Khai báo join trong LookML cần hai thông tin độc lập nhưng phối hợp với nhau: sql_on xác định khóa và điều kiện ghép, còn relationship mô tả cardinality theo hướng từ Explore gốc tới view được nối. Primary key phải đúng với độ hạt và tính duy nhất của dữ liệu. Khi ba yếu tố này khớp với nguồn, Looker mới có đủ thông tin để tạo truy vấn và xử lý tổng hợp đáng tin cậy. Luôn kiểm tra khóa trùng, khóa mồ côi, generated SQL và tổng measure trước khi công bố Explore.
