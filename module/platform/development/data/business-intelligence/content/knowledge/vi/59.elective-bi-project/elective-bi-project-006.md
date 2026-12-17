# Looker · Xây Explore doanh thu và kiểm tra fanout khi thêm chiều sản phẩm

## 1. Mục tiêu dự án

Nhóm BI cần xây dựng Explore doanh thu trong Looker để người dùng phân tích doanh thu theo ngày, khách hàng và sản phẩm. Explore lấy Orders làm bảng trung tâm, sau đó nối Order Items và Products. Một đơn hàng có thể chứa nhiều dòng hàng; do đó khi thêm chiều sản phẩm, một dòng đơn hàng có thể xuất hiện nhiều lần trong kết quả join.

Nếu cộng trực tiếp giá trị đơn hàng trên dữ liệu đã join, tổng có thể bị nhân lên. Hiện tượng này gọi là **fanout**. Ví dụ, đơn hàng trị giá 100 có hai dòng sản phẩm; sau join, giá trị 100 xuất hiện hai lần và phép SUM thông thường trả 200.

Looker có symmetric aggregates để bảo vệ phép tổng hợp khi join tạo fanout, với điều kiện primary key và relationship được khai báo đúng, đồng thời database dialect hỗ trợ. Cơ chế này giúp tính đúng measure ở grain gốc; nó không tự phân bổ giá trị đơn cho từng sản phẩm. Muốn phân tích doanh thu theo sản phẩm, cần dùng doanh thu ở grain dòng hàng.

Bài này xây Explore từ Orders, nối Order Items và Products, khai báo LookML, kiểm tra fanout bằng dữ liệu mẫu và xác định metric nào được phép cộng theo sản phẩm.

Đây là bài thuộc chương **Dự án BI tự chọn** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể xác định grain của ba bảng; khai báo primary key và relationship; xây Explore doanh thu; giải thích fanout; phân biệt doanh thu dòng hàng với giá trị đơn của các đơn có chứa sản phẩm; và kiểm thử tổng trước/sau khi thêm product dimension.

## 2. Tình huống và dữ liệu mẫu

### 2.1. Grain của các bảng

- **Orders:** một dòng cho mỗi đơn hàng.
- **Order Items:** một dòng cho mỗi dòng hàng trong đơn.
- **Products:** một dòng cho mỗi sản phẩm.

Một đơn có thể có nhiều order items. Mỗi order item thuộc một order và tham chiếu một product. Một product có thể xuất hiện trong nhiều order items.

### 2.2. Bảng Orders

| order_id | order_date | order_total |
|---|---|---:|
| O-101 | 2026-02-01 | 100 |
| O-102 | 2026-02-02 | 80 |
| O-103 | 2026-02-03 | 50 |
| **Tổng** | | **230** |

order_total là giá trị của toàn đơn.

### 2.3. Bảng Order Items

| order_item_id | order_id | product_id | quantity | line_revenue |
|---|---|---|---:|---:|
| I-001 | O-101 | P-1 | 1 | 60 |
| I-002 | O-101 | P-2 | 1 | 40 |
| I-003 | O-102 | P-1 | 2 | 80 |
| I-004 | O-103 | P-1 | 1 | 20 |
| I-005 | O-103 | P-2 | 1 | 10 |
| I-006 | O-103 | P-3 | 1 | 20 |
| **Tổng** | | | | **230** |

line_revenue là giá trị doanh thu của từng dòng hàng theo quy tắc tính giá của ví dụ.

### 2.4. Bảng Products

| product_id | product_name | category |
|---|---|---|
| P-1 | Sản phẩm Alpha | Nhóm A |
| P-2 | Sản phẩm Beta | Nhóm A |
| P-3 | Sản phẩm Gamma | Nhóm B |

product_id phải duy nhất và không NULL.

Trong dữ liệu mẫu, tổng order_total bằng tổng line_revenue: 230. Đây là giả định dữ liệu đã đối soát. Trong hệ thống thật, hai tổng có thể khác do thuế, phí vận chuyển, giảm giá cấp đơn hoặc các điều chỉnh. Cần định nghĩa metric rõ ràng, không ép hai tổng phải bằng nhau.

## 3. Hiểu fanout

### 3.1. Join Orders với Order Items

Quan hệ từ Orders sang Order Items là **one-to-many**: một order có nhiều item, mỗi item thuộc một order.

Sau join, dữ liệu có dạng:

| order_id | order_total | order_item_id | product_id | line_revenue |
|---|---:|---|---|---:|
| O-101 | 100 | I-001 | P-1 | 60 |
| O-101 | 100 | I-002 | P-2 | 40 |
| O-102 | 80 | I-003 | P-1 | 80 |
| O-103 | 50 | I-004 | P-1 | 20 |
| O-103 | 50 | I-005 | P-2 | 10 |
| O-103 | 50 | I-006 | P-3 | 20 |

order_total bị lặp theo số dòng hàng. SQL thông thường:

```sql
SELECT SUM(o.order_total)
FROM analytics.orders AS o
LEFT JOIN analytics.order_items AS oi
  ON o.order_id = oi.order_id;
```

Sẽ tính:

```text
O-101: 100 × 2 = 200
O-102:  80 × 1 =  80
O-103:  50 × 3 = 150
Tổng join:             430
```

Tổng đúng của Orders là 230. Kết quả 430 là fanout.

### 3.2. Join Order Items với Products

Quan hệ từ Order Items sang Products là **many-to-one**: nhiều item có thể tham chiếu cùng một product, nhưng mỗi item chỉ tham chiếu một product. Nếu product_id duy nhất trong Products, join này không làm nhân bản dòng order item.

### 3.3. Metric theo sản phẩm có thể không cộng được

Doanh thu dòng hàng theo sản phẩm:

| Sản phẩm | Doanh thu dòng hàng |
|---|---:|
| Sản phẩm Alpha | 160 |
| Sản phẩm Beta | 50 |
| Sản phẩm Gamma | 20 |
| **Tổng** | **230** |

Ngược lại, order_total là giá trị toàn đơn. Khi nhóm order_total theo sản phẩm, ý nghĩa của metric là **giá trị các đơn có chứa sản phẩm đó**, không phải doanh thu riêng của sản phẩm:

| Sản phẩm | Giá trị đơn có chứa sản phẩm |
|---|---:|
| Sản phẩm Alpha | 230 |
| Sản phẩm Beta | 150 |
| Sản phẩm Gamma | 50 |
| **Tổng các nhóm** | **430** |

Các nhóm chồng lấn vì một đơn có thể chứa nhiều sản phẩm. Không cộng các giá trị nhóm để ra tổng doanh thu. Đây là metric không cộng được qua chiều sản phẩm, ngay cả khi Looker tính đúng tổng của từng nhóm.

## 4. Chuẩn bị LookML views

Mỗi view tham gia join cần primary key thực sự duy nhất và không NULL. Looker dùng khóa này để nhận diện thực thể và tính symmetric aggregates.

### 4.1. View Orders

```lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension_group: created {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: order_total {
    type: number
    sql: ${TABLE}.order_total ;;
    value_format: "#,##0.00"
  }

  measure: count {
    type: count
  }

  measure: total_order_value {
    type: sum
    sql: ${TABLE}.order_total ;;
    value_format: "#,##0.00"
  }
}
```

id là primary key của Orders. total_order_value cộng giá trị đơn ở grain order. Measure này hữu ích cho tổng giá trị đơn trong kỳ, nhưng cần thận trọng khi phân tích theo dimension ở grain thấp hơn như sản phẩm.

### 4.2. View Order Items

```lookml
view: order_items {
  sql_table_name: analytics.order_items ;;

  dimension: id {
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

  dimension: line_revenue {
    type: number
    sql: ${TABLE}.line_revenue ;;
    value_format: "#,##0.00"
  }

  measure: count {
    type: count
  }

  measure: total_line_revenue {
    type: sum
    sql: ${TABLE}.line_revenue ;;
    value_format: "#,##0.00"
  }
}
```

Primary key là order_item_id, không phải order_id. Một order có thể xuất hiện nhiều lần trong Order Items. Nếu khai báo order_id là primary key của view này, Looker sẽ hiểu sai grain.

### 4.3. View Products

```lookml
view: products {
  sql_table_name: analytics.products ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.product_id ;;
  }

  dimension: product_name {
    type: string
    sql: ${TABLE}.product_name ;;
  }

  dimension: category {
    type: string
    sql: ${TABLE}.category ;;
  }
}
```

Products phải có đúng một dòng cho mỗi product_id. Nếu nguồn chứa nhiều phiên bản sản phẩm hoặc lịch sử SCD Type 2, cần xác định khóa phiên bản và quy tắc join theo thời gian; không đánh dấu product_id là primary key nếu nó lặp trong bảng lịch sử.

## 5. Xây dựng Explore doanh thu

Tạo Explore với Orders làm view gốc, sau đó join Order Items và Products:

```lookml
explore: orders {
  symmetric_aggregates: yes

  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.id} = ${order_items.order_id} ;;
  }

  join: products {
    type: left_outer
    relationship: many_to_one
    sql_on: ${order_items.product_id} = ${products.id} ;;
  }
}
```

Giải thích:

- Explore bắt đầu từ Orders, nên một dòng gốc là một đơn hàng.
- Orders → Order Items là one_to_many.
- Order Items → Products là many_to_one.
- left_outer giữ lại đơn hàng ngay cả khi chưa có dòng hàng khớp.
- symmetric_aggregates: yes bật xử lý symmetric aggregates cho Explore; đây cũng là mặc định trong nhiều cấu hình Looker, nhưng khai báo rõ giúp người đọc nhận biết chủ ý của mô hình.

Trong join thứ hai, relationship được xác định từ view trung gian Order Items tới Products. Phải nhìn cardinality giữa hai phía của chính join đó, không suy ra từ số lượng sản phẩm của toàn Explore.

## 6. Symmetric aggregates hoạt động như thế nào?

Symmetric aggregates là cơ chế Looker dùng để tính measure chính xác khi join có thể làm một thực thể xuất hiện nhiều lần. Cơ chế này dựa vào primary key duy nhất và relationship được khai báo đúng.

Sau khi join Order Items, O-101 xuất hiện hai dòng và O-103 xuất hiện ba dòng. Khi truy vấn tổng orders.total_order_value, Looker có thể dùng primary key của Orders để chỉ tính mỗi order một lần thay vì cộng giá trị lặp trên từng dòng join.

Điều kiện quan trọng:

1. Mỗi view tham gia join có primary key duy nhất, không NULL.
2. relationship phản ánh đúng cardinality thực tế.
3. Database dialect hỗ trợ symmetric aggregates.
4. Không tắt symmetric_aggregates khi query cần dựa vào cơ chế này.

Nếu primary key bị trùng hoặc NULL, Looker có thể báo lỗi non-unique primary key hoặc không thể tính measure đúng. Không khai báo primary key chỉ để làm biến mất cảnh báo; phải sửa dữ liệu hoặc xác định khóa ghép thực sự.

### 6.1. Symmetric aggregates không phân bổ giá trị đơn cho sản phẩm

Khi chọn product_name, Looker có thể tính đúng total_order_value riêng trong từng nhóm:

- Alpha: 230 giá trị các đơn có chứa Alpha.
- Beta: 150 giá trị các đơn có chứa Beta.
- Gamma: 50 giá trị các đơn có chứa Gamma.

Tổng các nhóm là 430 vì O-101 được tính trong cả Alpha và Beta; O-103 được tính trong cả Alpha, Beta và Gamma. Đây không phải lỗi symmetric aggregates. Mỗi nhóm trả lời câu hỏi: “Tổng giá trị của các đơn có chứa sản phẩm này là bao nhiêu?”

Nếu mục tiêu là doanh thu đóng góp của từng sản phẩm, hãy dùng order_items.total_line_revenue, không dùng orders.total_order_value.

## 7. Kiểm tra Explore trước và sau khi thêm Product

### 7.1. Baseline chỉ dùng Orders

Mở Explore Orders và chọn measure total_order_value cùng measure count.

| Measure | Kết quả |
|---|---:|
| Total Order Value | 230 |
| Order Count | 3 |

Ghi lại baseline để so sánh sau khi thêm join.

### 7.2. Thêm Order Items

Chọn thêm total_line_revenue và order_items.count, chưa chọn dimension sản phẩm.

| Measure | Kết quả kỳ vọng |
|---|---:|
| Total Order Value | 230 |
| Order Count | 3 |
| Total Line Revenue | 230 |
| Order Item Count | 6 |

Nếu Total Order Value tăng thành 430, kiểm tra symmetric aggregates, primary key của Orders và Order Items, relationship one_to_many và khả năng hỗ trợ của dialect.

### 7.3. Thêm Product dimension

Chọn products.product_name cùng order_items.total_line_revenue.

| Product | Total Line Revenue |
|---|---:|
| Sản phẩm Alpha | 160 |
| Sản phẩm Beta | 50 |
| Sản phẩm Gamma | 20 |
| **Tổng** | **230** |

Đây là kết quả doanh thu theo sản phẩm có thể cộng được vì mỗi order item thuộc một sản phẩm.

### 7.4. Kiểm tra order-level measure theo Product

Thử thêm orders.total_order_value cùng products.product_name.

| Product | Total Order Value của đơn có chứa sản phẩm |
|---|---:|
| Sản phẩm Alpha | 230 |
| Sản phẩm Beta | 150 |
| Sản phẩm Gamma | 50 |
| **Tổng từng nhóm cộng lại** | **430** |

Ở tổng chung không chia nhóm, symmetric aggregates vẫn trả 230. Khi chia nhóm theo sản phẩm, một đơn có thể xuất hiện trong nhiều nhóm. Vì vậy tổng các nhóm không bằng tổng chung. Cần đổi nhãn measure hoặc không dùng measure này trong biểu đồ có mục tiêu thể hiện doanh thu theo sản phẩm.

## 8. Cách đọc SQL và phát hiện fanout

Trong Explore, chọn SQL để xem câu truy vấn Looker sinh ra. Khi kiểm thử, so sánh:

- Có join nào được thêm khi chọn product_name?
- Khóa join có đúng không?
- relationship có phản ánh cardinality thực tế?
- Có biểu thức symmetric aggregate do Looker sinh ra?
- Query có group by product_name như mong muốn?
- Tổng order-level measure có giữ nguyên khi không group theo product?

Không nhất thiết Looker sinh SQL giống hệt ví dụ minh họa. Biểu thức symmetric aggregate phụ thuộc database dialect và phiên bản Looker.

### 8.1. SQL minh họa không dùng symmetric aggregates

```sql
SELECT
  SUM(o.order_total) AS total_order_value,
  SUM(oi.line_revenue) AS total_line_revenue
FROM analytics.orders AS o
LEFT JOIN analytics.order_items AS oi
  ON o.order_id = oi.order_id
LEFT JOIN analytics.products AS p
  ON oi.product_id = p.product_id;
```

Với dữ liệu mẫu:

- SUM(o.order_total) bị fanout thành 430.
- SUM(oi.line_revenue) bằng 230 vì mỗi dòng hàng chỉ xuất hiện một lần khi product_id khớp đúng một product.

Nếu Products có product_id trùng, ngay cả line_revenue cũng có thể bị nhân lên. Do đó phải kiểm tra tính duy nhất của khóa ở dimension được join.

### 8.2. SQL kiểm tra cardinality

Kiểm tra order_id trong Orders bị trùng hoặc NULL:

```sql
SELECT order_id, COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) > 1;
```

Kết quả mong đợi: không có dòng.

Kiểm tra product_id bị trùng:

```sql
SELECT product_id, COUNT(*) AS row_count
FROM analytics.products
GROUP BY product_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi: không có dòng.

Kiểm tra order_item_id bị trùng:

```sql
SELECT order_item_id, COUNT(*) AS row_count
FROM analytics.order_items
GROUP BY order_item_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi: không có dòng.

Kiểm tra order_item_id NULL:

```sql
SELECT COUNT(*) AS null_primary_keys
FROM analytics.order_items
WHERE order_item_id IS NULL;
```

Kết quả mong đợi: 0.

Kiểm tra order_id không tồn tại trong Orders:

```sql
SELECT DISTINCT oi.order_id
FROM analytics.order_items AS oi
LEFT JOIN analytics.orders AS o
  ON oi.order_id = o.order_id
WHERE o.order_id IS NULL;
```

Kết quả mong đợi: không có dòng, trừ khi nghiệp vụ cho phép dòng hàng chưa gắn đơn.

## 9. Khai báo relationship đúng

relationship được định nghĩa từ Explore/view đang nối sang view được join. Không xác định relationship theo tên bảng hoặc số dòng tổng thể; phải kiểm tra khóa join.

| Join | Cardinality | LookML |
|---|---|---|
| Orders → Order Items | Một order có nhiều item | one_to_many |
| Order Items → Products | Nhiều item tham chiếu một product | many_to_one |
| Orders → Customers | Nhiều order thuộc một customer | many_to_one |
| Order Items → Promotions | Nhiều item dùng một promotion | many_to_one nếu promotion_id duy nhất |

Nếu Products có nhiều phiên bản cho một product_id, relationship Order Items → Products có thể không còn là many_to_one. Với dimension lịch sử, cần dùng khóa surrogate phiên bản hoặc join theo effective date.

Không để mặc định many_to_one cho mọi join. Looker có thể mặc định như vậy khi không khai báo, nhưng nhiều join thực tế là one_to_many hoặc many_to_many. Hãy khai báo rõ cho tất cả join.

## 10. Khi nào cần đổi grain hoặc tạo derived table?

### 10.1. Giữ Orders làm Explore gốc

Phù hợp khi người dùng cần đếm đơn, tổng giá trị đơn, phân tích khách hàng/ngày đặt và xem doanh thu dòng hàng theo sản phẩm. Dùng symmetric aggregates để bảo vệ measure ở grain Orders khi join xuống Order Items, với điều kiện khóa và relationship đúng.

### 10.2. Tạo Explore Order Items

Phù hợp khi phần lớn câu hỏi tập trung vào doanh thu dòng hàng, số lượng sản phẩm, giá bán/chiết khấu ở cấp dòng và phân tích theo product/category.

```lookml
explore: order_items {
  join: orders {
    type: left_outer
    relationship: many_to_one
    sql_on: ${order_items.order_id} = ${orders.id} ;;
  }

  join: products {
    type: left_outer
    relationship: many_to_one
    sql_on: ${order_items.product_id} = ${products.id} ;;
  }
}
```

Ở Explore này, mỗi dòng gốc là một order item. Product là dimension tự nhiên ở cùng grain; Orders cung cấp thuộc tính ngày, khách hàng và trạng thái đơn.

### 10.3. Tạo aggregate hoặc derived table

Nếu truy vấn quá nặng hoặc metric cần phân bổ giá trị đơn theo sản phẩm, có thể tạo derived table ở grain order-product hoặc order-item. Cần xác định quy tắc phân bổ:

- Theo tỷ trọng line_revenue.
- Theo số lượng.
- Theo quy tắc chiết khấu hoặc phí được doanh nghiệp phê duyệt.

Ví dụ phân bổ order-level discount theo tỷ trọng doanh thu dòng hàng:

```text
Allocated Discount
= Order Discount
  × Line Revenue / Total Line Revenue of Order
```

Quy tắc này phải được xác nhận với chủ sở hữu metric. Không tự chia đều hoặc nhân bản order_total cho từng sản phẩm.

## 11. Nguyên tắc LookML giúp tránh sai số

- Khai báo primary_key: yes trong mọi view tham gia join.
- Khóa chính phải duy nhất, không NULL và đúng grain.
- Khai báo relationship cho mọi join.
- Dùng sql_on dễ đọc và kiểm tra.
- Không join hai bảng fact trực tiếp nếu có thể dùng dimension hoặc bridge đúng grain.
- Không dùng many_to_many để che giấu khóa trùng hoặc dữ liệu sai.
- Giữ symmetric aggregates bật khi cần và khi dialect hỗ trợ.
- Dùng measure ở đúng grain của nghiệp vụ.
- Đặt tên metric nói rõ ý nghĩa, ví dụ total_line_revenue và order_value_of_orders_with_product.
- Kiểm tra tổng trước/sau join và xem SQL sinh ra.
- Kiểm tra lại khi schema hoặc logic join thay đổi.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng order_id làm primary key cho Order Items | Looker hiểu sai grain vì một đơn có nhiều dòng hàng | Dùng order_item_id hoặc khóa ghép duy nhất |
| Không khai báo primary key trong Products | Symmetric aggregates có thể không hoạt động đúng | Đánh dấu product_id nếu duy nhất và không NULL |
| Khai báo Orders → Order Items là many_to_one | Looker hiểu sai cardinality và measure có thể sai | Khai báo one_to_many |
| Để mọi join mặc định many_to_one | Có thể bỏ sót fanout | Khai báo relationship thực tế |
| Cộng order_total sau join SQL thô | Tổng đơn bị nhân theo số item | Dùng symmetric aggregates và kiểm tra PK |
| Dùng order_total làm doanh thu theo sản phẩm | Một đơn có nhiều sản phẩm làm nhóm chồng lấn | Dùng line_revenue hoặc quy tắc allocation |
| Cộng tổng các nhóm sản phẩm của order_total | Kết quả lớn hơn tổng chung | Gắn nhãn metric không cộng được theo product |
| Products có product_id trùng | Dòng Order Items bị nhân lên | Làm sạch dimension hoặc join theo khóa phiên bản |
| Tắt symmetric aggregates | Measure qua fanout có thể bị từ chối hoặc sai | Giữ bật nếu dialect hỗ trợ; sửa model |
| Nhầm tổng từng nhóm với tổng chung | Kết luận sai về doanh thu | Kiểm tra tính cộng được của metric |
| Join nhiều bảng bridge mà không có quy tắc phân bổ | Một fact có thể nhân bản nhiều lần | Thiết kế bridge và allocation rule |

## 13. Bài thực hành

**Yêu cầu:** Tạo Looker Explore doanh thu với ba bảng Orders, Order Items và Products. Ban đầu chạy tổng giá trị đơn hàng. Sau đó thêm Order Items và product_name. Kiểm tra fanout, xác định metric doanh thu đúng theo sản phẩm và giải thích vì sao tổng giá trị đơn theo từng sản phẩm có thể không cộng được.

### 13.1. Dữ liệu đầu vào

Orders:

| order_id | order_total |
|---|---:|
| O-101 | 100 |
| O-102 | 80 |
| O-103 | 50 |

Order Items:

| order_item_id | order_id | product_id | line_revenue |
|---|---|---|---:|
| I-001 | O-101 | P-1 | 60 |
| I-002 | O-101 | P-2 | 40 |
| I-003 | O-102 | P-1 | 80 |
| I-004 | O-103 | P-1 | 20 |
| I-005 | O-103 | P-2 | 10 |
| I-006 | O-103 | P-3 | 20 |

Products:

| product_id | product_name |
|---|---|
| P-1 | Sản phẩm Alpha |
| P-2 | Sản phẩm Beta |
| P-3 | Sản phẩm Gamma |

### 13.2. Nhiệm vụ

1. Khai báo primary key trong cả ba view.
2. Tạo Explore Orders.
3. Join Order Items với relationship one_to_many.
4. Join Products qua Order Items với relationship many_to_one.
5. Bật symmetric aggregates.
6. Đo tổng giá trị đơn và order count trước/sau khi thêm join.
7. Thêm product_name và total_line_revenue.
8. Kiểm tra tổng doanh thu theo sản phẩm.
9. Thêm total_order_value theo sản phẩm và giải thích vì sao tổng nhóm có thể lớn hơn tổng chung.
10. Kiểm tra SQL sinh ra và viết truy vấn tìm product_id trùng.

## 14. Đáp án tự đối chiếu

### 14.1. Tổng baseline

```text
Total Order Value = 100 + 80 + 50 = 230
Order Count = 3
```

### 14.2. Doanh thu theo sản phẩm

| Sản phẩm | Cách tính | Line Revenue |
|---|---|---:|
| Alpha | 60 + 80 + 20 | 160 |
| Beta | 40 + 10 | 50 |
| Gamma | 20 | 20 |
| **Tổng** | | **230** |

### 14.3. Giá trị đơn của các đơn có chứa sản phẩm

| Sản phẩm | Cách tính | Order Value |
|---|---|---:|
| Alpha | 100 + 80 + 50 | 230 |
| Beta | 100 + 50 | 150 |
| Gamma | 50 | 50 |
| **Tổng nhóm** | | **430** |

Tổng chung của orders.total_order_value vẫn là 230 khi không chia nhóm theo sản phẩm và symmetric aggregates hoạt động đúng. Tổng 430 của các nhóm không phải tổng doanh thu sản phẩm; đó là tổng các nhóm đơn chồng lấn.

## 15. Checklist trước khi đưa Explore vào sử dụng

- [ ] Orders có một dòng mỗi order_id.
- [ ] Order Items có một dòng mỗi order_item_id.
- [ ] Products có một dòng mỗi product_id hoặc khóa phiên bản hợp lệ.
- [ ] Primary key của từng view duy nhất và không NULL.
- [ ] Orders → Order Items được khai báo one_to_many.
- [ ] Order Items → Products được khai báo many_to_one.
- [ ] Mọi join đều khai báo relationship rõ ràng.
- [ ] Symmetric aggregates được bật nếu dialect hỗ trợ và model cần dùng.
- [ ] Tổng giá trị đơn baseline là 230.
- [ ] Tổng doanh thu dòng hàng là 230.
- [ ] Doanh thu theo sản phẩm là 160, 50 và 20.
- [ ] Đã nhận diện order_total là metric không cộng được qua product.
- [ ] Đã kiểm tra khóa trùng và khóa không khớp.
- [ ] Đã xem SQL sinh ra trong Explore.
- [ ] Đã đối chiếu tổng và từng nhóm với dữ liệu nguồn.
- [ ] Đã ghi định nghĩa và owner của từng metric.

## 16. Tài liệu tham khảo

- Google Cloud Looker: [Working with joins in LookML](https://docs.cloud.google.com/looker/docs/working-with-joins)
- Google Cloud Looker: [relationship parameter](https://docs.cloud.google.com/looker/docs/reference/param-explore-join-relationship)
- Google Cloud Looker: [Primary key parameter](https://docs.cloud.google.com/looker/docs/reference/param-field-primary-key)
- Google Cloud Looker: [Understanding symmetric aggregates](https://docs.cloud.google.com/looker/docs/best-practices/understanding-symmetric-aggregates)
- Google Cloud Looker: [SQL concepts for joins](https://docs.cloud.google.com/looker/docs/sql-experts-joins)
- Google Cloud Looker: [Best practices for LookML](https://docs.cloud.google.com/looker/docs/best-practices/best-practices-lookml-dos-and-donts)

**Kết luận:** Explore doanh thu cần tôn trọng grain của Orders, Order Items và Products. Khai báo primary key và relationship đúng giúp Looker xử lý measure qua join bằng symmetric aggregates, nhưng không làm cho order-level value trở thành doanh thu có thể cộng theo sản phẩm. Để phân tích doanh thu theo sản phẩm, hãy dùng measure ở grain dòng hàng; luôn kiểm tra baseline, kết quả sau join, tổng từng nhóm và SQL Looker sinh ra trước khi phát hành Explore.
