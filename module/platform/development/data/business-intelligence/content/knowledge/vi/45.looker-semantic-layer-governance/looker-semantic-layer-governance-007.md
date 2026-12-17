# Viết kiểm thử LookML cho khóa duy nhất và tổng kiểm soát

## 1. Vì sao cần kiểm thử LookML?

LookML định nghĩa cách Looker hiểu bảng, dimension, measure và quan hệ giữa các view. Một model có thể vượt qua kiểm tra cú pháp nhưng vẫn trả số liệu sai nếu khóa chính bị trùng, khóa bị NULL, measure dùng sai grain hoặc tổng hợp không khớp nguồn.

**LookML data tests** giúp chuyển các giả định quan trọng thành kiểm thử có thể chạy lại. Mỗi test gồm:

- Một truy vấn `explore_source` để lấy các dòng hoặc chỉ số cần kiểm tra.
- Một hoặc nhiều khối `assert` chứa biểu thức Looker trả về yes/no.

Looker chạy truy vấn rồi đánh giá assertion trên từng dòng kết quả. Test chỉ pass khi mọi assertion đều trả về yes; nếu có một dòng trả về no hoặc truy vấn lỗi, test fail.

Trong **BUSINESS_INTELLIGENCE**, chuẩn hóa chỉ số và kiểm tra số liệu là điều kiện để báo cáo hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Quản trị lớp ngữ nghĩa Looker**, tập trung viết kiểm thử LookML cho khóa duy nhất, giá trị bắt buộc và tổng kiểm soát để phát hiện sai lệch trước khi triển khai model.

Sau bài học, người học có thể:

1. Phân biệt LookML Validator, Content Validator và LookML data tests.
2. Xác định khóa chính và số kiểm soát của một bảng giao dịch.
3. Viết test tìm khóa trùng bằng cách nhóm theo khóa và đếm số dòng.
4. Viết test phát hiện khóa hoặc giá trị bắt buộc bị NULL.
5. Viết test kiểm tra tổng doanh thu, tổng theo trạng thái và theo vùng.
6. Hiểu cách `explore_source`, `column`, `filters`, `sorts`, `limit` và `assert` phối hợp.
7. Đọc kết quả test và xử lý nguyên nhân dữ liệu hoặc mô hình.
8. Tổ chức chạy test trong Development Mode và quy trình CI/deploy.

## 2. Dữ liệu mẫu và số kiểm soát

Tình huống: nhóm BI quản lý Explore đơn hàng. Mỗi dòng trong `analytics.orders` là một đơn hàng; `order_id` phải duy nhất và không được NULL. Báo cáo cần kiểm soát tổng giá trị đơn, doanh thu hoàn tất và doanh thu đơn huỷ.

### 2.1. Bảng orders

```csv
order_id,order_date,region,status,total_amount
ORD-001,2026-01-03,North,completed,1000
ORD-002,2026-01-05,North,completed,800
ORD-003,2026-01-08,South,completed,700
ORD-004,2026-01-12,South,cancelled,500
ORD-005,2026-01-15,North,completed,600
ORD-006,2026-01-18,South,completed,400
```

### 2.2. Định nghĩa grain và khóa

| Thuộc tính | Định nghĩa |
| --- | --- |
| Grain | Một dòng / đơn hàng |
| Khóa chính | `order_id` |
| Trường bắt buộc | `order_id`, `order_date`, `status`, `total_amount` |
| Miền trạng thái hợp lệ | `completed`, `cancelled` |
| Measure tổng | Tổng giá trị tất cả đơn |
| Measure doanh thu | Tổng giá trị đơn `completed` |

### 2.3. Tổng kiểm soát độc lập

| Chỉ tiêu | Kết quả mong đợi |
| --- | ---: |
| Số dòng / số đơn | 6 |
| Tổng giá trị tất cả đơn | 4.000 |
| Số đơn hoàn tất | 5 |
| Doanh thu hoàn tất | 3.500 |
| Giá trị đơn huỷ | 500 |
| Doanh thu hoàn tất tại North | 2.400 |
| Doanh thu hoàn tất tại South | 1.100 |

Đơn vị tiền trong ví dụ là đơn vị quy ước để học, không phải số liệu tiền tệ thực tế. Tổng kiểm soát được tính độc lập từ bảng nguồn trước khi viết LookML test.

## 3. Phân biệt ba loại kiểm tra

| Công cụ | Kiểm tra điều gì? | Ví dụ |
| --- | --- | --- |
| LookML Validator | Cú pháp và tham chiếu LookML có hợp lệ không? | Thiếu dấu `;;`, sai tên field |
| Content Validator | Look, dashboard hoặc nội dung đã lưu có tham chiếu field/model hợp lệ không? | Dashboard gọi field đã bị xoá |
| LookML data test | Logic model và giả định dữ liệu có đúng không? | `order_id` duy nhất; tổng doanh thu bằng 4.000 |

Một project có thể validate cú pháp thành công nhưng data test vẫn fail vì dữ liệu có khóa trùng hoặc tổng kiểm soát sai. Ngược lại, data test chỉ kiểm tra truy vấn và assertion được viết; nó không tự chứng minh mọi KPI trong doanh nghiệp đều đã được định nghĩa đúng.

## 4. Chuẩn bị view và Explore để kiểm thử

Các test dùng Explore `orders`. Trước tiên cần có dimension, measure và khóa chính rõ ràng.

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

  dimension_group: order_date {
    type: time
    timeframes: [date, month, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension: total_amount {
    type: number
    sql: ${TABLE}.total_amount ;;
  }

  measure: row_count {
    label: "Số dòng"
    type: count
  }

  measure: order_count {
    label: "Số đơn duy nhất"
    type: count_distinct
    sql: ${order_id} ;;
  }

  measure: gross_sales {
    label: "Tổng giá trị tất cả đơn"
    type: sum
    sql: ${TABLE}.total_amount ;;
  }

  measure: completed_sales {
    label: "Doanh thu đơn hoàn tất"
    type: sum
    sql: ${TABLE}.total_amount ;;
    filters: [status: "completed"]
  }

  measure: cancelled_sales {
    label: "Giá trị đơn huỷ"
    type: sum
    sql: ${TABLE}.total_amount ;;
    filters: [status: "cancelled"]
  }
}
```

`primary_key: yes` là metadata để Looker nhận diện khóa ở grain của view. Nó không tạo ràng buộc UNIQUE trong database và không tự sửa các dòng trùng. Vì vậy vẫn cần test độc lập cho `order_id`.

`row_count` đếm số dòng trong nhóm; `order_count` đếm số `order_id` duy nhất. Khi khóa đúng và grain là một dòng/đơn, hai số bằng nhau. Nếu dữ liệu bị trùng khóa, chúng có thể khác nhau.

### 4.2. Model và Explore

Ví dụ file `models/sales.model.lkml`:

```lookml
connection: "analytics_warehouse"

include: "/views/*.view.lkml"

explore: orders {
  label: "Đơn hàng"
}
```

Tên connection phải thay bằng kết nối đã cấu hình ở môi trường Looker. Các data test dưới đây có thể đặt trong model file này, trong view file hoặc trong file data test riêng được include vào model/view thích hợp.

## 5. Cấu trúc một LookML data test

Cấu trúc tổng quát:

```lookml
test: test_name {
  explore_source: explore_name {
    column: result_column {
      field: view_name.field_name
    }
    filters: [view_name.dimension: "filter value"]
    sorts: [view_name.field_name: desc]
    limit: 1
  }
  assert: assertion_name {
    expression: LOOKER_EXPRESSION ;;
  }
}
```

- `test` đặt tên cho kiểm thử.
- `explore_source` xác định Explore và truy vấn dữ liệu.
- `column` chọn trường đưa vào kết quả; `field` có thể chỉ rõ field LookML tương ứng.
- `filters` giới hạn dữ liệu cần kiểm tra.
- `sorts` và `limit` giúp đưa trường hợp đáng ngờ vào kết quả mà không cần trả về toàn bộ dữ liệu.
- `assert` định nghĩa điều kiện đúng/sai. Field trong expression phải được tham chiếu đầy đủ theo dạng `view_name.field_name`.

Một test có thể có nhiều khối `assert`; tất cả đều phải đúng trên mọi dòng kết quả. Tên test cần duy nhất trong project khi dùng cùng `explore_source`.

## 6. Viết test cho bảng không rỗng và khóa duy nhất

### 6.1. Đảm bảo bảng có dữ liệu

Test này tránh trường hợp các test kiểm tra lỗi dữ liệu pass chỉ vì truy vấn trả về không dòng.

```lookml
test: orders_table_is_not_empty {
  explore_source: orders {
    column: row_count {
      field: orders.row_count
    }
  }
  assert: has_at_least_one_order {
    expression: ${orders.row_count} > 0 ;;
  }
}
```

Với dữ liệu mẫu, `row_count` bằng 6 nên test pass. Nếu bảng rỗng, measure đếm dòng không đạt điều kiện lớn hơn 0.

### 6.2. Kiểm tra `order_id` duy nhất

Đây là mẫu kiểm thử khóa duy nhất: nhóm kết quả theo `order_id`, tính số dòng cho từng khóa, sắp xếp số dòng giảm dần và chỉ lấy khóa có số dòng lớn nhất.

```lookml
test: order_id_is_unique {
  explore_source: orders {
    column: order_id {
      field: orders.order_id
    }
    column: row_count {
      field: orders.row_count
    }
    sorts: [orders.row_count: desc]
    limit: 1
  }
  assert: max_rows_per_order_id_is_one {
    expression: ${orders.row_count} = 1 ;;
  }
}
```

Nếu có một `order_id` xuất hiện hai lần, dòng có `row_count = 2` đứng đầu kết quả và assertion fail. Nếu tất cả khóa đều duy nhất, giá trị lớn nhất là 1 và test pass.

Test chỉ trả về một khóa đáng ngờ nhất nên không cần tải toàn bộ danh sách khóa. Tuy nhiên, cần có test bảng không rỗng ở phần 6.1 để phát hiện trường hợp bảng không có dòng nào.

### 6.3. Kiểm tra khóa không NULL

Test sau lọc riêng các dòng có `order_id` NULL. Nếu có dòng như vậy, assertion `NOT is_null` sẽ trả về no và test fail.

```lookml
test: order_id_is_not_null {
  explore_source: orders {
    column: order_id {
      field: orders.order_id
    }
    filters: [orders.order_id: "NULL"]
    limit: 1
  }
  assert: null_order_id_is_rejected {
    expression: NOT is_null(${orders.order_id}) ;;
  }
}
```

Trong LookML filter, giá trị `"NULL"` dùng để tìm giá trị NULL. Nếu không có dòng nào khớp, truy vấn không trả dòng vi phạm và test pass; nếu có ít nhất một dòng, truy vấn trả tối đa một dòng NULL và assertion fail.

## 7. Viết test cho trường bắt buộc và miền giá trị

### 7.1. Tổng tiền không được NULL

```lookml
test: total_amount_is_not_null {
  explore_source: orders {
    column: total_amount {
      field: orders.total_amount
    }
    filters: [orders.total_amount: "NULL"]
    limit: 1
  }
  assert: null_amount_is_rejected {
    expression: NOT is_null(${orders.total_amount}) ;;
  }
}
```

### 7.2. Tổng tiền không âm

```lookml
test: total_amount_is_non_negative {
  explore_source: orders {
    column: total_amount {
      field: orders.total_amount
    }
    filters: [orders.total_amount: "<0"]
    limit: 1
  }
  assert: negative_amount_is_rejected {
    expression: ${orders.total_amount} >= 0 ;;
  }
}
```

Các test này truy vấn riêng trường hợp vi phạm. Không có dòng vi phạm thì test pass; có dòng vi phạm thì assertion sai và test fail. Nếu nghiệp vụ cho phép số tiền âm do hoàn tiền hoặc điều chỉnh, phải kiểm tra theo loại giao dịch hoặc trạng thái phù hợp thay vì áp dụng quy tắc không âm cho mọi dòng.

## 8. Viết test cho tổng kiểm soát

### 8.1. Kiểm tra tổng giá trị tất cả đơn

```lookml
test: gross_sales_control_total {
  explore_source: orders {
    column: gross_sales {
      field: orders.gross_sales
    }
    filters: [orders.order_date_date: "2026/01"]
  }
  assert: gross_sales_is_4000 {
    expression: ${orders.gross_sales} = 4000 ;;
  }
}
```

Truy vấn chỉ chọn một measure tổng hợp nên trả một dòng tổng. Với bộ dữ liệu mẫu, tổng giá trị tất cả đơn phải bằng 4.000.

### 8.2. Kiểm tra các trạng thái cộng lại bằng tổng

```lookml
test: status_sales_reconcile {
  explore_source: orders {
    column: gross_sales {
      field: orders.gross_sales
    }
    column: completed_sales {
      field: orders.completed_sales
    }
    column: cancelled_sales {
      field: orders.cancelled_sales
    }
    filters: [orders.order_date_date: "2026/01"]
  }
  assert: gross_equals_completed_plus_cancelled {
    expression:
      ${orders.gross_sales}
      = ${orders.completed_sales} + ${orders.cancelled_sales} ;;
  }
}
```

Với bộ dữ liệu mẫu:

- Gross sales = 4.000.
- Completed sales = 3.500.
- Cancelled sales = 500.
- 3.500 + 500 = 4.000.

Test này kiểm tra tính đối soát giữa các nhóm trạng thái. Nếu xuất hiện trạng thái mới như `pending` nhưng chưa được đưa vào phép đối soát, test sẽ phát hiện tổng các nhóm hiện có không còn bằng tổng chung.

### 8.3. Kiểm tra tổng hoàn tất theo vùng

Test cho North:

```lookml
test: north_completed_sales_control {
  explore_source: orders {
    column: completed_sales {
      field: orders.completed_sales
    }
    filters: [orders.region: "North", orders.order_date_date: "2026/01"]
  }
  assert: north_completed_sales_is_2400 {
    expression: ${orders.completed_sales} = 2400 ;;
  }
}
```

Test cho South:

```lookml
test: south_completed_sales_control {
  explore_source: orders {
    column: completed_sales {
      field: orders.completed_sales
    }
    filters: [orders.region: "South", orders.order_date_date: "2026/01"]
  }
  assert: south_completed_sales_is_1100 {
    expression: ${orders.completed_sales} = 1100 ;;
  }
}
```

Kết quả phải là North = 2.400 và South = 1.100; tổng hai vùng bằng completed sales = 3.500.

Các test tổng và test theo vùng đều giới hạn vào kỳ 01/2026 đã chốt. Trong môi trường thật, hãy dùng một kỳ kế toán đã đóng, snapshot kiểm thử hoặc bảng control totals được phê duyệt. Không cố định một tổng của dữ liệu đang tiếp tục tăng nếu không có bộ lọc thời gian; khi nghiệp vụ thay đổi hợp lệ, cập nhật kỳ và số kỳ vọng cùng với bằng chứng đối soát.

## 9. Đối chiếu LookML test với truy vấn SQL nguồn

Data test kiểm tra logic qua Explore. Nên có thêm truy vấn độc lập trên bảng nguồn để biết sai lệch nằm ở dữ liệu hay ở lớp LookML.

### 9.1. Kiểm tra khóa trùng

```sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi là không có dòng.

### 9.2. Kiểm tra NULL và tổng kiểm soát

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(order_id) AS non_null_order_id_count,
    SUM(total_amount) AS gross_sales,
    SUM(CASE WHEN status = 'completed'
        THEN total_amount ELSE 0 END) AS completed_sales,
    SUM(CASE WHEN status = 'cancelled'
        THEN total_amount ELSE 0 END) AS cancelled_sales
FROM analytics.orders;
```

Kết quả mong đợi:

| row_count | non_null_order_id_count | gross_sales | completed_sales | cancelled_sales |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 6 | 4.000 | 3.500 | 500 |

Nếu row_count khác non_null_order_id_count, có ít nhất một khóa đơn hàng NULL. Nếu tổng nguồn đúng nhưng LookML test sai, kiểm tra định nghĩa measure, filter, Explore join và SQL được sinh ra.

### 9.3. Đối chiếu theo vùng

```sql
SELECT
    region,
    SUM(CASE WHEN status = 'completed'
        THEN total_amount ELSE 0 END) AS completed_sales
FROM analytics.orders
GROUP BY region
ORDER BY region;
```

Kết quả:

| region | completed_sales |
| --- | ---: |
| North | 2.400 |
| South | 1.100 |

## 10. Chạy test, đọc kết quả và đưa vào CI

### 10.1. Chạy trong Development Mode

1. Mở Looker IDE và chuyển sang Development Mode.
2. Đặt test trong model file, view file hoặc file data test riêng.
3. Nếu test ở file riêng, include file đó trong model hoặc view thích hợp.
4. Chạy **Validate LookML** để kiểm tra cú pháp và tham chiếu.
5. Mở Project Health và chọn **Run Data Tests**, hoặc mở menu file và chọn **Run LookML Tests** để chỉ chạy test trong file hiện tại.
6. Xem trạng thái pass/fail và thông báo lỗi.
7. Mở liên kết Explore Query của test để kiểm tra truy vấn đã chạy khi cần điều tra.

Data test chạy trong Development Mode. Nếu project bật quy định phải pass data tests trước khi deploy, các test phải thành công theo cấu hình đó trước khi thay đổi được đưa lên production.

### 10.2. Giới hạn của explore_source

`explore_source` của data test là một truy vấn Looker tiêu chuẩn và có giới hạn 5.000 dòng kết quả. Vì vậy:

- Dùng filter để thu hẹp phạm vi kiểm tra.
- Dùng sort và limit để lấy bản ghi vi phạm có mức độ cao nhất.
- Với test tổng kiểm soát, chỉ chọn measure tổng hợp để truy vấn trả một dòng.
- Không tạo test trả về hàng triệu khóa rồi kỳ vọng assertion sẽ kiểm tra hết.

Test uniqueness ở phần 6.2 chỉ lấy khóa có số dòng lớn nhất; test NULL và số âm chỉ lấy một dòng vi phạm. Các test tổng kiểm soát chỉ trả về một dòng tổng hợp.

### 10.3. Tích hợp CI và kiểm soát triển khai

Trong quy trình nhóm:

1. Commit thay đổi LookML trên nhánh phát triển.
2. Chạy LookML Validator và Content Validator theo phạm vi dự án.
3. Chạy data tests hoặc CI Assert Validator để kiểm tra logic.
4. Review các test fail và xác định lỗi do nguồn, định nghĩa measure hay relationship.
5. Chỉ deploy khi các kiểm tra bắt buộc của dự án đạt.

Không nên bỏ qua test fail chỉ để hoàn tất deploy. Nếu một tổng kiểm soát thay đổi hợp lệ do điều chỉnh nghiệp vụ, cập nhật định nghĩa kỳ, số kỳ vọng và tài liệu giải thích cùng với thay đổi LookML.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Test uniqueness pass dù bảng rỗng | Truy vấn khóa không trả dòng nên không có assertion nào fail | Bổ sung test bảng không rỗng |
| Test uniqueness fail | Có order_id xuất hiện nhiều lần hoặc measure đếm dòng sai | Mở Explore Query, kiểm tra khóa có row_count lớn nhất |
| Test not-null fail | Có khóa hoặc trường bắt buộc NULL | Chạy truy vấn filter NULL trên bảng nguồn |
| Test tổng doanh thu fail | Dữ liệu thay đổi, filter sai hoặc measure cộng sai grain | Đối chiếu SQL nguồn, filter và định nghĩa measure |
| Test theo vùng trả NULL hoặc không khớp | Vùng không có dòng hoặc giá trị Region không chuẩn hóa | Kiểm tra danh mục vùng và kết quả truy vấn nguồn |
| Test chạy không đầy đủ | explore_source trả hơn 5.000 dòng hoặc limit/sort chưa phù hợp | Thu hẹp bằng filter, sort và limit |
| Test không được chạy | File test chưa được include hoặc chọn sai phạm vi test | Kiểm tra model/view include và kết quả CI |
| LookML Validator pass nhưng data test fail | Cú pháp hợp lệ nhưng giả định logic hoặc dữ liệu sai | Mở truy vấn test và kiểm tra assertion |
| Tổng vùng cộng lại không bằng tổng chung | Thiếu vùng, có giá trị NULL hoặc filter loại dòng | Đối chiếu tổng theo vùng với tổng nguồn |

## 12. Bài thực hành: tạo bộ test cho Explore đơn hàng

**Tình huống:** nhóm BI nhận bảng `analytics.orders` như phần 2. Bảng có grain một dòng/đơn hàng. Model cần bảo đảm `order_id` duy nhất và không NULL; tổng giá trị đơn, doanh thu hoàn tất và doanh thu huỷ phải khớp số kiểm soát.

**Yêu cầu:**

1. Tạo view orders với primary key, dimension, measure row_count, gross_sales, completed_sales và cancelled_sales.
2. Tạo Explore orders trong model file.
3. Viết test bảng không rỗng.
4. Viết test order_id duy nhất bằng row_count, sort giảm dần và limit 1.
5. Viết test order_id không NULL bằng filter `"NULL"`.
6. Viết test total_amount không NULL và không âm.
7. Viết test gross_sales = 4.000.
8. Viết test gross_sales = completed_sales + cancelled_sales.
9. Viết test completed_sales theo North = 2.400 và South = 1.100.
10. Chạy các test trong Development Mode, mở Explore Query cho test fail và đối chiếu với SQL nguồn.

### 12.1. Phần tự đối chiếu

- Bảng có **6** đơn; `order_id` duy nhất và không NULL.
- Tổng giá trị tất cả đơn: **4.000**.
- Doanh thu hoàn tất: **3.500**.
- Giá trị đơn huỷ: **500**.
- 3.500 + 500 = **4.000**.
- Doanh thu hoàn tất North: **2.400**.
- Doanh thu hoàn tất South: **1.100**.
- Nếu thêm một dòng trùng `ORD-001`, test uniqueness phải fail.
- Nếu đặt `order_id` của một dòng thành NULL, test not-null phải fail.
- Nếu thay `total_amount` của một đơn, tổng kiểm soát phải phát hiện sai lệch khi giá trị kỳ vọng không được cập nhật.

**Ghi nhớ:** LookML data test biến quy tắc về khóa và tổng kiểm soát thành truy vấn có assertion. Dùng truy vấn nhóm theo khóa để tìm bản ghi trùng, filter NULL để tìm giá trị thiếu và measure tổng hợp để đối soát KPI. Kết hợp test bảng không rỗng, test logic, kiểm tra SQL nguồn và CI; chỉ tin kết quả sau khi xác nhận test thực sự bao phủ dữ liệu cần kiểm tra.

## Tài liệu tham khảo

- [Looker: test parameter và LookML data tests](https://docs.cloud.google.com/looker/docs/reference/param-model-test)
- [Looker: filter expressions, bao gồm NULL và điều kiện số](https://docs.cloud.google.com/looker/docs/filter-expressions)
- [Looker: Continuous Integration Assert Validator](https://docs.cloud.google.com/looker/docs/ci-assert-validator)
