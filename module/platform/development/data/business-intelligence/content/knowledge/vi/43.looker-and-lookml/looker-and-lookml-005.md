# Xác định khóa chính của view và kiểm tra tính duy nhất tại nguồn

Trong **Business Intelligence (BI)**, một view trong Looker đại diện cho một tập dữ liệu có ý nghĩa nghiệp vụ: đơn hàng, dòng sản phẩm, khách hàng hoặc khoản thanh toán. Trước khi dùng view trong Explore, cần xác định một dòng của view đại diện cho đối tượng nào và trường nào nhận diện duy nhất dòng đó. Nếu khai báo khóa chính sai, phép nối có thể làm nhân bản số liệu hoặc khiến Looker tổng hợp không đúng.

Trong LookML, một dimension được đánh dấu `primary_key: yes` để khai báo khóa chính của view. Đây là metadata cho mô hình ngữ nghĩa; nó không tự tạo ràng buộc khóa chính trong cơ sở dữ liệu và cũng không sửa dữ liệu trùng. Vì vậy, phải kiểm tra dữ liệu nguồn trước khi đánh dấu.

Bài học thuộc chương **Looker và LookML** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là xác định khóa chính theo hạt dữ liệu (grain), kiểm tra tính duy nhất và không-null tại nguồn, khai báo khóa trong LookML và dùng đúng cardinality khi nối các view trong Explore.

Sau bài học, bạn có thể:

- Giải thích grain và quan hệ giữa grain với khóa chính của view.
- Phân biệt khóa chính, khóa tự nhiên, khóa thay thế và khóa ngoại.
- Kiểm tra ứng viên khóa bằng SQL để phát hiện giá trị null và trùng lặp.
- Xác định khi nào cần khóa ghép hoặc surrogate key.
- Khai báo `primary_key: yes` cho dimension phù hợp trong LookML.
- Khai báo `relationship` đúng với quan hệ giữa các view trong Explore.
- Đối soát số dòng và chỉ số tổng hợp sau khi nối để phát hiện fanout.

## 1. Vì sao mỗi view cần khóa chính?

Một view LookML mô tả dữ liệu ở một mức chi tiết nhất định. Ví dụ:

- View `orders`: một dòng cho mỗi đơn hàng.
- View `order_items`: một dòng cho mỗi dòng sản phẩm trong đơn hàng.
- View `customers`: một dòng cho mỗi khách hàng.
- View `payments`: một dòng cho mỗi giao dịch thanh toán.

Khóa chính nhận diện duy nhất một dòng ở đúng mức chi tiết đó. Nó giúp Looker hiểu bản ghi nào là cùng một thực thể khi kết hợp dữ liệu và hỗ trợ cơ chế tổng hợp an toàn trong các phép nối.

Nếu view `orders` có hai dòng cùng `order_id` trong khi mô hình khai báo `order_id` là khóa chính, metadata không còn phản ánh dữ liệu. Khi nối với view khác, số liệu có thể bị nhân bản, đếm sai hoặc truy vấn có thể báo lỗi liên quan đến khóa và phép tổng hợp.

**Nguyên tắc:** xác định grain trước, tìm khóa sau, kiểm tra dữ liệu nguồn, rồi mới khai báo `primary_key: yes`.

## 2. Xác định hạt dữ liệu trước khi chọn khóa

Hạt dữ liệu trả lời câu hỏi: **một dòng trong view đại diện cho một đối tượng hoặc sự kiện nào?**

Ví dụ một hệ thống bán hàng có hai bảng.

### 2.1. Bảng Orders

Mỗi dòng là một đơn hàng:

| order_id | customer_id | order_date | order_total |
|---|---|---|---:|
| ORD-1001 | C001 | 2026-01-05 | 300 |
| ORD-1002 | C002 | 2026-01-06 | 150 |
| ORD-1003 | C001 | 2026-01-08 | 500 |

Trong bảng này, `order_id` là ứng viên khóa chính vì mỗi đơn hàng có một mã riêng.

### 2.2. Bảng Order Items

Mỗi dòng là một sản phẩm trong một đơn hàng:

| order_item_id | order_id | line_number | product_id | quantity | unit_price |
|---|---|---:|---|---:|---:|
| LI-001 | ORD-1001 | 1 | P01 | 2 | 100 |
| LI-002 | ORD-1001 | 2 | P02 | 1 | 100 |
| LI-003 | ORD-1002 | 1 | P03 | 3 | 50 |
| LI-004 | ORD-1003 | 1 | P01 | 5 | 100 |

Trong bảng này, `order_id` lặp lại hợp lệ vì một đơn có nhiều dòng sản phẩm. Khóa chính có thể là `order_item_id`; nếu nguồn không có trường này, cặp `order_id` và `line_number` có thể tạo thành khóa ghép nếu cặp giá trị đó duy nhất và không-null.

Không được đánh dấu `order_id` là khóa chính của view `order_items`. Đó là khóa ngoại dùng để liên kết dòng hàng về đơn hàng.

### 2.3. Grain quyết định tính duy nhất

| View | Grain | Ứng viên khóa chính |
|---|---|---|
| `orders` | Một dòng/đơn hàng | `order_id` |
| `order_items` | Một dòng sản phẩm/đơn hàng | `order_item_id` hoặc `(order_id, line_number)` |
| `customers` | Một dòng/khách hàng | `customer_id` |
| `payments` | Một dòng/giao dịch thanh toán | `payment_id` |

Trước khi chọn trường, ghi rõ grain trong tài liệu mô hình hoặc mô tả view. Điều này giúp người bảo trì hiểu vì sao một trường là khóa ở view này nhưng chỉ là khóa ngoại ở view khác.

## 3. Phân biệt các loại khóa

| Loại khóa | Ý nghĩa | Ví dụ |
|---|---|---|
| **Primary key** | Nhận diện duy nhất mỗi dòng trong một bảng/view. | `orders.order_id` |
| **Natural key** | Khóa có ý nghĩa trong nghiệp vụ hoặc hệ thống nguồn. | Mã đơn hàng được hệ thống bán hàng cấp |
| **Surrogate key** | Khóa thay thế được tạo riêng để nhận diện bản ghi. | `order_item_key` dạng số hoặc UUID |
| **Foreign key** | Trường tham chiếu đến khóa của bảng khác. | `order_items.order_id` tham chiếu `orders.order_id` |
| **Composite key** | Tổ hợp nhiều trường tạo thành khóa duy nhất. | `(order_id, line_number)` |

Một trường có vẻ giống mã định danh chưa chắc là khóa chính:

- `customer_email` có thể thay đổi và đôi khi được dùng chung.
- `product_name` có thể trùng giữa nhiều sản phẩm.
- `order_id` có thể duy nhất trong từng chi nhánh nhưng trùng giữa các chi nhánh.
- `order_date` thường không duy nhất vì nhiều đơn có thể tạo cùng ngày.

Nếu mã đơn chỉ duy nhất trong từng hệ thống hoặc chi nhánh, cần thêm `source_system` hoặc `branch_id` vào khóa ghép, hoặc tạo một surrogate key ổn định ở tầng dữ liệu.

## 4. Kiểm tra ứng viên khóa tại nguồn bằng SQL

Không đánh dấu một trường là primary key chỉ vì tên cột có hậu tố `_id`. Hãy kiểm tra dữ liệu thực tế trong bảng hoặc derived table mà view sử dụng.

Các ví dụ SQL dưới đây dùng cú pháp phổ biến; tên schema, bảng và kiểu dữ liệu cần điều chỉnh theo hệ quản trị cơ sở dữ liệu.

### 4.1. Đếm tổng dòng, giá trị không-null và giá trị phân biệt

Với bảng `analytics.orders`, kiểm tra `order_id`:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(order_id) AS non_null_ids,
    COUNT(DISTINCT order_id) AS distinct_non_null_ids,
    COUNT(*) - COUNT(order_id) AS null_id_rows
FROM analytics.orders;
```

Diễn giải:

- `total_rows`: tổng số dòng.
- `non_null_ids`: số dòng có `order_id` không-null.
- `distinct_non_null_ids`: số giá trị `order_id` khác nhau, không tính null.
- `null_id_rows`: số dòng thiếu khóa.

Để `order_id` là khóa chính hợp lệ trên tập dữ liệu đang kiểm tra, cần:

1. `null_id_rows = 0`.
2. `total_rows = distinct_non_null_ids`.

`COUNT(DISTINCT ...)` không đếm null nên phải kiểm tra số dòng null riêng.

### 4.2. Tìm các khóa bị trùng

```sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM analytics.orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
```

Nếu truy vấn trả về dòng, `order_id` không duy nhất trong tập dữ liệu hiện tại. Hãy xem từng bản ghi để xác định nguyên nhân:

- Dữ liệu được nạp lặp do chạy lại batch.
- Nguồn có nhiều phiên bản của cùng đơn hàng.
- Mã đơn chỉ duy nhất trong phạm vi chi nhánh.
- View đang kết hợp nhiều bảng làm thay đổi grain.
- Ứng viên khóa được chọn không phù hợp.

Không xóa các dòng trùng một cách tự động trước khi biết quy tắc nghiệp vụ. Hai bản ghi cùng `order_id` có thể là hai phiên bản lịch sử hoặc hai dòng hợp lệ ở grain khác.

### 4.3. Kiểm tra khóa ghép

Nếu `order_items` không có `order_item_id`, giả sử khóa ứng viên là `(order_id, line_number)`. Kiểm tra:

```sql
SELECT
    order_id,
    line_number,
    COUNT(*) AS row_count
FROM analytics.order_items
GROUP BY order_id, line_number
HAVING COUNT(*) > 1;
```

Đồng thời kiểm tra các thành phần khóa không-null:

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(
        CASE
            WHEN order_id IS NULL OR line_number IS NULL
            THEN 1 ELSE 0
        END
    ) AS rows_with_null_key_part
FROM analytics.order_items;
```

Khóa ghép chỉ hợp lệ khi tổ hợp không trùng và mọi thành phần bắt buộc đều có giá trị. Nếu cùng một đơn hàng có thể tái sử dụng `line_number` qua nhiều nguồn hoặc loại dòng, cần bổ sung thành phần phù hợp vào khóa.

### 4.4. Kiểm tra tính duy nhất trên đúng phạm vi

Một mã có thể duy nhất trong một ngày hoặc một chi nhánh nhưng không duy nhất toàn bảng. Ví dụ, nếu `order_number` chỉ duy nhất trong từng chi nhánh, kiểm tra:

```sql
SELECT
    branch_id,
    order_number,
    COUNT(*) AS row_count
FROM analytics.orders
GROUP BY branch_id, order_number
HAVING COUNT(*) > 1;
```

Ứng viên khóa lúc này có thể là `(branch_id, order_number)`. Nhưng cần xác nhận quy tắc đó với hệ thống nguồn và kiểm tra cả trường hợp `branch_id` bị null.

## 5. Khai báo primary key trong LookML

Sau khi xác nhận khóa duy nhất và không-null ở nguồn, khai báo trường dimension tương ứng trong view.

### 5.1. View Orders

Ví dụ file `orders.view.lkml`:

```lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  measure: order_count {
    type: count
    label: "Order Count"
  }

  measure: order_total {
    type: sum
    sql: ${TABLE}.order_total ;;
    value_format_name: decimal_2
  }
}
```

Ở đây:

- `id` là dimension đại diện cho `order_id`.
- `primary_key: yes` khai báo `id` là khóa chính của view.
- `customer_id` là dimension tham chiếu khách hàng, không phải khóa chính của view.
- `order_count` đếm bản ghi đơn hàng ở grain của view.

Tên dimension có thể là `order_id` thay vì `id`; điều quan trọng là SQL của dimension trả về đúng khóa và giá trị duy nhất cho từng dòng.

### 5.2. View Order Items

Nếu nguồn có `order_item_id` duy nhất:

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

  dimension: quantity {
    type: number
    sql: ${TABLE}.quantity ;;
  }

  dimension: unit_price {
    type: number
    sql: ${TABLE}.unit_price ;;
    value_format_name: decimal_2
  }

  measure: item_revenue {
    type: sum
    sql: ${TABLE}.quantity * ${TABLE}.unit_price ;;
    value_format_name: decimal_2
  }
}
```

Trong view này, `order_item_id` là khóa chính. `order_id` có thể lặp lại và chỉ là khóa ngoại. Không đánh dấu `order_id` thành `primary_key: yes` ở `order_items`.

### 5.3. Khai báo khóa ghép

Nếu nguồn không có một cột duy nhất nhưng tổ hợp `order_id` và `line_number` đã được kiểm chứng là duy nhất, có thể tạo dimension khóa ghép. Cách ghép chuỗi phải phù hợp dialect SQL của database và tránh va chạm do dấu phân cách hoặc kiểu dữ liệu.

Ví dụ minh họa với hàm `CONCAT` và ép kiểu cần điều chỉnh theo database:

```lookml
dimension: order_line_key {
  primary_key: yes
  type: string
  sql:
    CONCAT(
      CAST(${TABLE}.order_id AS VARCHAR),
      '-',
      CAST(${TABLE}.line_number AS VARCHAR)
    ) ;;
}
```

Không sao chép nguyên biểu thức này nếu database không hỗ trợ `CONCAT` hoặc `VARCHAR` theo cú pháp đó. Tốt nhất là tạo surrogate key trong tầng warehouse bằng quy tắc được kiểm soát, rồi dùng trường đó trong LookML.

Một dimension chỉ được đánh dấu `primary_key: yes` nếu giá trị SQL của nó thực sự duy nhất và không-null trên toàn bộ dữ liệu mà view trả về.

## 6. Khai báo Relationship đúng trong Explore

Khóa chính của view là một phần của mô hình. Khi kết nối các view trong Explore, cần khai báo thêm quan hệ số lượng bản ghi giữa hai phía.

Ví dụ một đơn hàng có nhiều dòng sản phẩm:

```lookml
explore: orders {
  join: order_items {
    type: left_outer
    sql_on: ${orders.id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
```

Ý nghĩa:

- View gốc `orders` có khóa duy nhất ở trường id.
- `order_items.order_id` có thể lặp ở phía Order Items.
- Một đơn hàng có thể liên kết với nhiều dòng sản phẩm.
- `relationship: one_to_many` mô tả cardinality từ view gốc `orders` sang view được join `order_items`.

Đừng khai báo `many_to_one` chỉ vì muốn kết quả tổng hợp trông đúng. Relationship phải phản ánh dữ liệu thực tế.

Nếu Explore bắt đầu từ `order_items` rồi join `orders`, hướng quan hệ tương ứng có thể là `many_to_one`. Khi đổi view gốc, cần xem lại cardinality theo hướng từ Explore đến view được join.

## 7. Khóa chính sai có thể gây fanout và sai số tổng hợp

**Fanout** xảy ra khi phép nối làm một bản ghi ở phía này xuất hiện nhiều lần trong kết quả kết hợp. Một đơn hàng có ba dòng sản phẩm sẽ xuất hiện ba lần nếu nối Orders với Order Items ở cấp dòng sản phẩm.

Ví dụ:

`orders`:

| order_id | order_total |
|---|---:|
| ORD-1001 | 300 |

`order_items`:

| order_item_id | order_id | item_revenue |
|---|---|---:|
| LI-001 | ORD-1001 | 200 |
| LI-002 | ORD-1001 | 100 |

Sau join, `order_total = 300` xuất hiện trên cả hai dòng chi tiết. Nếu cộng trực tiếp giá trị này trong kết quả join, tổng đơn hàng có thể thành 600 thay vì 300.

Looker sử dụng metadata khóa chính và relationship để hỗ trợ các phép tổng hợp an toàn, bao gồm symmetric aggregates trong những trường hợp được hỗ trợ. Cơ chế này chỉ đáng tin khi khai báo khóa chính và cardinality đúng. Nó không thay thế việc thiết kế grain hoặc kiểm tra dữ liệu.

### 7.1. Dấu hiệu cần điều tra

- Tổng số đơn tăng khi thêm dimension từ view chi tiết.
- Doanh thu cấp đơn bị nhân lên theo số dòng sản phẩm.
- Số lượng khách hàng thay đổi bất thường khi thêm một bảng con.
- Looker báo lỗi liên quan đến primary key hoặc symmetric aggregates.
- Một dimension được cho là duy nhất nhưng có nhiều dòng cho cùng giá trị.

### 7.2. Kiểm tra sau join

So sánh các measure ở Explore:

- `Order Count` trước và sau khi thêm `order_items`.
- Tổng `order_total` ở view Orders.
- Tổng `item_revenue` ở view Order Items.
- Số đơn duy nhất và số dòng chi tiết.

Với ví dụ một đơn hàng có hai dòng:

- Order Count phải là 1.
- Order Total phải là 300, không phải 600.
- Item Revenue phải là 300 (200 + 100).

Nếu tổng Order Total bị nhân lên, kiểm tra khóa và relationship trước khi điều chỉnh công thức measure.

## 8. Kiểm tra khóa trong quy trình cập nhật dữ liệu

Tính duy nhất cần được kiểm tra liên tục, không chỉ một lần khi tạo view. Dữ liệu mới có thể chứa bản ghi trùng, khóa null hoặc mã được tái sử dụng.

Quy trình kiểm soát đề xuất:

1. **Xác nhận grain:** ghi rõ một dòng đại diện cho đơn hàng, dòng hàng, khách hàng hay giao dịch nào.
2. **Kiểm tra null:** khóa không được thiếu trên bản ghi thuộc phạm vi view.
3. **Kiểm tra trùng:** nhóm theo ứng viên khóa và tìm giá trị xuất hiện nhiều hơn một lần.
4. **Kiểm tra phạm vi:** xác nhận khóa duy nhất toàn bảng hay chỉ duy nhất theo nguồn/chi nhánh/kỳ.
5. **Kiểm tra lịch sử:** xác định mã có được tái sử dụng khi bản ghi thay đổi hoặc có phiên bản mới không.
6. **Kiểm tra sau biến đổi:** chạy kiểm tra trên chính bảng hoặc derived table mà view sử dụng, không chỉ bảng raw.
7. **Kiểm tra Explore:** so sánh số dòng và measure trước/sau join để phát hiện fanout.
8. **Ghi nhận:** lưu tên khóa, grain, nguồn kiểm tra, thời điểm chạy và kết quả.

Nếu view dùng derived table, phải kiểm tra khóa trên kết quả derived table. Một truy vấn tổng hợp có thể thay đổi grain hoặc làm một khóa trước đây duy nhất trở thành trùng.

## 9. Bài tập thực hành

Dùng hai bảng Orders và Order Items ở mục 2. Giả sử dữ liệu nguồn có các dòng sau:

`orders`:

| order_id | customer_id | order_date | order_total |
|---|---|---|---:|
| ORD-1001 | C001 | 2026-01-05 | 300 |
| ORD-1002 | C002 | 2026-01-06 | 150 |

`order_items`:

| order_item_id | order_id | line_number | product_id | quantity | unit_price |
|---|---|---:|---|---:|---:|
| LI-001 | ORD-1001 | 1 | P01 | 2 | 100 |
| LI-002 | ORD-1001 | 2 | P02 | 1 | 100 |
| LI-003 | ORD-1002 | 1 | P03 | 3 | 50 |

Tự giải trước khi xem đáp án:

1. Xác định grain của Orders và Order Items.
2. Chọn khóa chính cho mỗi view.
3. Viết SQL đếm tổng dòng, số khóa không-null và số khóa phân biệt cho Orders.
4. Viết SQL tìm `order_id` bị lặp trong Orders.
5. Nếu Order Items không có `order_item_id`, kiểm tra khóa ghép `(order_id, line_number)`.
6. Viết khai báo LookML cho dimension khóa chính của hai view.
7. Viết join trong Explore từ Orders sang Order Items và chọn relationship phù hợp.
8. Giải thích vì sao không đánh dấu `order_id` là khóa chính của Order Items.
9. Sau join, nếu Order Total hiển thị hai dòng 300 cho ORD-1001, giải thích nguy cơ khi cộng trực tiếp.
10. Nêu các kiểm tra phải chạy sau mỗi lần nạp dữ liệu mới.

### Đáp án tự đối chiếu

1. Orders: một dòng/đơn hàng. Order Items: một dòng sản phẩm/đơn hàng.
2. Orders dùng `order_id`. Order Items dùng `order_item_id`; nếu không có, cặp `(order_id, line_number)` có thể là khóa ghép sau khi kiểm tra duy nhất và không-null.
3. Dùng `COUNT(*)`, `COUNT(order_id)`, `COUNT(DISTINCT order_id)` và `COUNT(*) - COUNT(order_id)` để kiểm tra tổng dòng, khóa không-null, khóa phân biệt và số dòng null.
4. `GROUP BY order_id HAVING COUNT(*) > 1`; với dữ liệu mẫu Orders, không có khóa bị lặp.
5. `GROUP BY order_id, line_number HAVING COUNT(*) > 1`, đồng thời kiểm tra cả hai thành phần không-null.
6. Đánh dấu dimension chứa `orders.order_id` và `order_items.order_item_id` là `primary_key: yes`.
7. Dùng điều kiện nối orders.id bằng order_items.order_id và khai báo `relationship: one_to_many` khi Explore bắt đầu từ Orders.
8. Một đơn có nhiều dòng hàng nên `order_id` lặp hợp lệ ở Order Items; nó là khóa ngoại.
9. ORD-1001 có hai dòng hàng, nên `order_total` 300 có thể xuất hiện hai lần trong kết quả join. Cộng trực tiếp tạo 600, sai so với tổng đơn thực là 300.
10. Kiểm tra null, trùng khóa, phạm vi duy nhất, grain, số dòng sau biến đổi, relationship và tổng hợp trước/sau join.

## 10. Checklist trước khi công bố view LookML

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Grain** | Mô tả rõ một dòng của view đại diện cho đối tượng/sự kiện nào. |
| **Khóa ứng viên** | Trường hoặc tổ hợp trường phù hợp với grain. |
| **Không-null** | Không có dòng thiếu thành phần khóa bắt buộc. |
| **Duy nhất** | Không có giá trị khóa trùng trên toàn bộ phạm vi view. |
| **Phạm vi** | Xác nhận khóa duy nhất toàn bảng hay cần thêm nguồn/chi nhánh/kỳ. |
| **LookML** | Chỉ đánh dấu `primary_key: yes` trên dimension đã được kiểm chứng. |
| **Relationship** | Cardinality phản ánh đúng dữ liệu từ view gốc đến view được join. |
| **Fanout** | Measure ở cấp đơn không bị nhân lên khi thêm view chi tiết. |
| **Refresh** | Kiểm tra khóa được chạy lại sau mỗi lần nạp hoặc biến đổi dữ liệu. |
| **Bàn giao** | Có ghi chú grain, khóa, nguồn và kết quả kiểm tra. |

**Ghi nhớ:** Khóa chính của view phải nhận diện duy nhất một dòng ở đúng grain của view và không được null. Kiểm tra dữ liệu nguồn bằng phép đếm và truy vấn tìm trùng trước khi khai báo `primary_key: yes` trong LookML. Khóa ngoại có thể lặp lại ở bảng chi tiết; không nhầm nó với khóa chính. Khi tạo Explore join, khai báo relationship theo cardinality thực tế và đối soát measure sau join để phát hiện fanout.
