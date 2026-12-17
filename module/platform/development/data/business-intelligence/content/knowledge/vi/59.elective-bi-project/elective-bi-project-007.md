# Looker · Triển khai bộ chỉ số dùng chung có kiểm thử dữ liệu và quyền truy cập

Trong một tổ chức, cùng một chỉ số như Net Sales hoặc Cancellation Rate có thể xuất hiện trong nhiều dashboard và nhóm phân tích. Nếu mỗi nhóm tự viết công thức, kết quả dễ khác nhau do bộ lọc trạng thái, cách đếm đơn hoặc cách join dimension. Nếu model không có kiểm soát truy cập, người dùng có thể xem dữ liệu ngoài phạm vi chi nhánh hoặc trường tài chính không thuộc nhiệm vụ.

**Looker** cung cấp lớp mô hình ngữ nghĩa bằng LookML để định nghĩa dimension, measure, Explore và quan hệ dữ liệu dùng chung. Nhóm BI có thể tập trung định nghĩa KPI trong model, kiểm tra dữ liệu ở warehouse, giới hạn hàng theo user attribute, giới hạn Explore/field bằng access grant và cấp quyền nội dung theo vai trò.

Bài học thuộc chương **Dự án BI tự chọn** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là triển khai bộ chỉ số dùng chung trên Looker có kiểm thử dữ liệu và quyền truy cập. Dự án sử dụng mô hình bán hàng giả định để xây dựng LookML, chuẩn hóa measure, kiểm tra grain và join, kiểm thử KPI, cấu hình row access và field access, xác nhận quyền nội dung, rồi phát hành model theo quy trình có kiểm soát.

Sau bài học, bạn có thể:

- Thiết kế cấu trúc LookML project cho một bộ chỉ số bán hàng dùng chung.
- Khai báo view, dimension, measure và Explore theo grain rõ ràng.
- Tránh nhân đôi doanh thu do join sai relationship hoặc fanout.
- Chuẩn hóa Net Sales, Posted Orders và Cancellation Rate.
- Kiểm thử schema, khóa, trạng thái, quan hệ và đối soát KPI ở warehouse.
- Dùng Looker validation và Content Validator để phát hiện lỗi model/content.
- Cấu hình row-level access bằng user attribute và `access_filter`.
- Bảo vệ field hoặc Explore bằng `access_grant` và `required_access_grants`.
- Phân biệt quyền model, quyền nội dung và quyền dữ liệu.
- Kiểm thử người dùng được phép, bị từ chối và trường hợp thiếu entitlement.
- Phát hành LookML qua Git, review, validation và môi trường production.

## 1. Mục tiêu và kiến trúc dự án

Mục tiêu là tạo một bộ chỉ số bán hàng dùng chung để các nhóm Sales và Finance có thể sử dụng cùng định nghĩa, trong khi mỗi nhóm chỉ truy cập phần dữ liệu được cấp.

### 1.1. Kiến trúc logic

```mermaid
flowchart TD
  A[ERP / CRM] --> B[Warehouse]
  B --> C[Data Quality Tests]
  C --> D[LookML Project]
  D --> E[Shared Sales Explore]
  E --> F[Sales Dashboard]
  E --> G[Finance Dashboard]
  H[User Attributes] --> E
  I[Access Grants] --> E
  J[Looker Roles and Model Sets] --> K[Folder and Content Permissions]
  K --> F
  K --> G
```

Các lớp có nhiệm vụ khác nhau:

- **Warehouse:** lưu dữ liệu, chuẩn hóa kiểu dữ liệu và thực thi kiểm tra chất lượng ở tầng nguồn.
- **LookML:** định nghĩa grain, dimension, measure, Explore và chính sách truy cập theo model.
- **User attributes:** cung cấp thuộc tính gắn với người dùng hoặc nhóm, ví dụ chi nhánh được phép xem.
- **Access grants:** giới hạn người dùng được truy cập Explore, view hoặc field được bảo vệ.
- **Roles, permission sets và model sets:** xác định người dùng được làm gì và được dùng model nào.
- **Folder permissions:** kiểm soát ai có thể xem, chỉnh sửa hoặc quản lý nội dung đã lưu.

Không một lớp đơn lẻ nào thay thế tất cả lớp còn lại. Người dùng có quyền mở dashboard vẫn cần row access và field access đúng; người có quyền truy cập Explore cũng cần quyền nội dung phù hợp nếu muốn mở dashboard được chia sẻ.

### 1.2. Phạm vi dữ liệu mẫu

Dự án giả định có ba bảng trong warehouse:

- `analytics.fct_sales_order`: dữ liệu đơn hàng.
- `analytics.dim_region`: danh mục chi nhánh/khu vực.
- `security.user_region_access`: bảng phân quyền nghiệp vụ do quản trị dữ liệu duy trì.

Đơn vị doanh thu là triệu VND. Các dữ liệu và danh tính dưới đây chỉ dùng để học.

## 2. Xác định grain và hợp đồng chỉ số

Trước khi viết LookML, phải biết một dòng trong fact đại diện cho điều gì. Dự án chọn grain **một dòng cho mỗi đơn hàng**.

### 2.1. Bảng fact mẫu

| order_id | order_date | region_id | status | net_amount | cost |
|---|---|---|---|---:|---:|
| SO-001 | 2026-11-02 | 1 | Posted | 120 | 75 |
| SO-002 | 2026-11-04 | 1 | Posted | 80 | 48 |
| SO-003 | 2026-11-07 | 2 | Posted | 150 | 92 |
| SO-004 | 2026-11-09 | 2 | Cancelled | 40 | 25 |
| SO-005 | 2026-11-12 | 3 | Posted | 110 | 68 |
| SO-006 | 2026-11-15 | 3 | Posted | 90 | 54 |

Kết quả đối chứng theo quy tắc chỉ tính `Posted`:

| Region | Net Sales | Cost | Posted Orders |
|---|---:|---:|---:|
| North | 200 | 123 | 2 |
| South | 150 | 92 | 1 |
| East | 200 | 122 | 2 |
| **Tổng** | **550** | **337** | **5** |

Đơn SO-004 có trạng thái Cancelled nên không được tính vào Net Sales hoặc Posted Orders. Nếu dashboard cộng cả sáu dòng, doanh thu sẽ thành 590 và số đơn thành 6; đây là dấu hiệu measure chưa tuân thủ định nghĩa.

### 2.2. Từ điển chỉ số

| Metric ID | Tên dùng chung | Định nghĩa | Đơn vị |
|---|---|---|---|
| KPI-SALES-NET | Net Sales | Tổng `net_amount` của đơn Posted. | Triệu VND |
| KPI-ORDERS-POSTED | Posted Orders | Số `order_id` duy nhất ở trạng thái Posted. | Đơn |
| KPI-SALES-CANCEL | Cancellation Rate | Số đơn Cancelled chia tổng đơn Posted và Cancelled. | % |
| KPI-MARGIN-GROSS | Gross Margin % | (Net Sales − Cost) / Net Sales trên đơn Posted. | % |

Metric Owner cần phê duyệt định nghĩa, đặc biệt mẫu số của Cancellation Rate và quy tắc ghi nhận hoàn trả/điều chỉnh. Tên giống nhau không bảo đảm hai model đang tính cùng một KPI.

### 2.3. Kiểm tra grain trước khi join

Với grain một dòng mỗi đơn:

- `order_id` phải duy nhất và không null.
- `region_id` phải ánh xạ tới đúng một dòng trong `dim_region`.
- `dim_region.id` phải duy nhất.
- Join từ fact sang region phải là many-to-one.

Nếu fact thực tế ở cấp dòng hàng, không được khai báo `order_id` là primary key. Khi đó cần một khóa dòng hàng, và Posted Orders phải dùng distinct count theo `order_id`.

## 3. Kiểm tra dữ liệu trong warehouse

LookML giúp chuẩn hóa cách truy vấn, nhưng không thay thế kiểm tra chất lượng dữ liệu. Nên chạy các test tại warehouse trước khi cho model dùng dữ liệu.

### 3.1. Kiểm tra khóa và trường bắt buộc

```sql
-- Order ID không được thiếu
SELECT COUNT(*) AS missing_order_id
FROM analytics.fct_sales_order
WHERE order_id IS NULL OR TRIM(order_id) = '';

-- Order ID phải duy nhất theo grain đã chọn
SELECT order_id, COUNT(*) AS row_count
FROM analytics.fct_sales_order
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi là không có bản ghi vi phạm. Nếu fact chuyển sang grain order line, thay test uniqueness bằng khóa ghép phù hợp và cập nhật định nghĩa measure.

### 3.2. Kiểm tra danh mục trạng thái

```sql
SELECT status, COUNT(*) AS row_count
FROM analytics.fct_sales_order
WHERE status NOT IN ('Posted', 'Cancelled', 'Pending')
   OR status IS NULL
GROUP BY status;
```

Truy vấn không được trả về trạng thái ngoài hợp đồng. Khi nghiệp vụ bổ sung trạng thái mới, cập nhật contract và mapping trước khi cho trạng thái đó ảnh hưởng KPI.

### 3.3. Kiểm tra khóa ngoại khu vực

```sql
SELECT f.region_id, COUNT(*) AS affected_rows
FROM analytics.fct_sales_order AS f
LEFT JOIN analytics.dim_region AS r
  ON f.region_id = r.id
WHERE r.id IS NULL
GROUP BY f.region_id;
```

Kết quả mong đợi là rỗng hoặc chỉ có mã Unknown được định nghĩa và xử lý rõ. Không xóa các đơn không map được vì sẽ làm thiếu doanh thu.

### 3.4. Kiểm tra tổng đối chứng

```sql
SELECT
  SUM(CASE WHEN status = 'Posted' THEN net_amount ELSE 0 END) AS net_sales,
  COUNT(DISTINCT CASE WHEN status = 'Posted' THEN order_id END) AS posted_orders
FROM analytics.fct_sales_order;
```

Kết quả mẫu: Net Sales = 550 triệu VND và Posted Orders = 5. Nên đối soát thêm theo `region_id` để phát hiện sai lệch có thể bù trừ giữa các khu vực.

## 4. Tổ chức LookML project

Một project đơn giản có thể chia model, view và file dashboard như sau:

```text
sales_analytics/
  manifest.lkml
  sales.model.lkml
  views/
    sales_order.view.lkml
    region.view.lkml
  dashboards/
    sales_overview.dashboard.lookml
```

Tên file chỉ là ví dụ. Nhóm cần thống nhất cấu trúc theo quy mô project và cách quản lý dashboard của mình.

### 4.1. Khai báo view cho đơn hàng

```lookml
view: sales_order {
  sql_table_name: analytics.fct_sales_order ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  dimension: region_id {
    type: number
    sql: ${TABLE}.region_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension: net_amount {
    type: number
    sql: ${TABLE}.net_amount ;;
    value_format_name: decimal_2
  }

  dimension: cost {
    type: number
    sql: ${TABLE}.cost ;;
    value_format_name: decimal_2
    required_access_grants: [can_view_cost]
  }

  measure: net_sales {
    label: "Net Sales"
    type: sum
    sql: ${net_amount} ;;
    filters: [status: "Posted"]
    value_format_name: decimal_2
    description: "Tổng net_amount của các đơn Posted, đơn vị triệu VND."
  }

  measure: posted_orders {
    label: "Posted Orders"
    type: count_distinct
    sql: ${order_id} ;;
    filters: [status: "Posted"]
    description: "Số order_id duy nhất ở trạng thái Posted."
  }

  measure: cancelled_orders {
    label: "Cancelled Orders"
    type: count_distinct
    sql: ${order_id} ;;
    filters: [status: "Cancelled"]
  }

  measure: all_decided_orders {
    type: count_distinct
    sql: ${order_id} ;;
    filters: [status: "Posted,Cancelled"]
  }

  measure: cancellation_rate {
    label: "Cancellation Rate"
    type: number
    sql: 1.0 * ${cancelled_orders} / NULLIF(${all_decided_orders}, 0) ;;
    value_format_name: percent_2
    description: "Cancelled Orders / (Posted Orders + Cancelled Orders)."
  }

  measure: gross_profit {
    label: "Gross Profit"
    type: sum
    sql: ${net_amount} - ${cost} ;;
    filters: [status: "Posted"]
    required_access_grants: [can_view_cost]
    value_format_name: decimal_2
  }

  measure: gross_margin {
    label: "Gross Margin %"
    type: number
    sql: 1.0 * ${gross_profit} / NULLIF(${net_sales}, 0) ;;
    required_access_grants: [can_view_cost]
    value_format_name: percent_2
  }
}
```

Lưu ý khi áp dụng:

- Ví dụ dùng cú pháp LookML phổ biến; cần chạy LookML validation trên phiên bản Looker và dialect thực tế.
- `primary_key: yes` chỉ đúng khi `order_id` duy nhất trong view.
- Measure `net_sales` và `posted_orders` có bộ lọc trạng thái nằm trong định nghĩa, để dashboard dùng cùng logic.
- `gross_profit` và `gross_margin` bị giới hạn bởi access grant vì cần trường cost.
- Nếu nghiệp vụ định nghĩa gross profit khác `net_amount - cost`, sửa hợp đồng KPI và SQL trước khi công bố.
- Nếu model dùng nhiều join, kiểm tra fanout và symmetric aggregates theo cấu hình Looker phù hợp.

### 4.2. Khai báo view cho khu vực

```lookml
view: region {
  sql_table_name: analytics.dim_region ;;

  dimension: id {
    primary_key: yes
    type: number
    sql: ${TABLE}.id ;;
  }

  dimension: region_name {
    type: string
    sql: ${TABLE}.region_name ;;
  }
}
```

### 4.3. Khai báo model và Explore

```lookml
connection: "analytics_warehouse"

include: "/views/*.view.lkml"

access_grant: can_view_cost {
  user_attribute: can_view_cost
  allowed_values: ["yes"]
}

explore: sales_order {
  label: "Sales Analytics"

  join: region {
    type: left_outer
    sql_on: ${sales_order.region_id} = ${region.id} ;;
    relationship: many_to_one
  }

  access_filter: {
    field: region.region_name
    user_attribute: allowed_region
  }
}
```

`access_filter` áp dụng row restriction theo giá trị user attribute cho Explore. Giá trị `allowed_region` phải được quản trị viên gán cho người dùng/nhóm và phải khớp với giá trị `region.region_name` trong dữ liệu. Không lấy region từ tham số URL do người dùng tự sửa.

Ví dụ user attribute:

| User/group | `allowed_region` | `can_view_cost` |
|---|---|---|
| north.manager@example.test | North | no |
| south.manager@example.test | South | no |
| east.manager@example.test | East | no |
| finance.analyst@example.test | Phạm vi được Finance phê duyệt | yes |

Giá trị nhiều khu vực cần được cấu hình theo định dạng user attribute mà instance hỗ trợ và kiểm thử thực tế. Nếu cần nhiều phạm vi phức tạp, hãy thiết kế cơ chế entitlement và test riêng thay vì dựa vào chuỗi không được xác nhận.

## 5. Chuẩn hóa bộ chỉ số dùng chung

Sau khi model được khai báo, kiểm tra kết quả từ Explore theo các trường hợp cố định. Người dùng báo cáo không nên tự viết lại bộ lọc `Posted` ở từng dashboard.

### 5.1. Kết quả mong đợi

| Metric | Kết quả mẫu |
|---|---:|
| Net Sales | 550 triệu VND |
| Posted Orders | 5 |
| Cancelled Orders | 1 |
| All Decided Orders | 6 |
| Cancellation Rate | 1 / 6 = 16,67% |
| Gross Profit | 213 triệu VND |
| Gross Margin | 213 / 550 = 38,73% |

Gross Profit mẫu = (120−75) + (80−48) + (150−92) + (110−68) + (90−54) = 213.

### 5.2. Kiểm tra theo khu vực

| Region | Net Sales | Posted Orders | Gross Profit |
|---|---:|---:|---:|
| North | 200 | 2 | 77 |
| South | 150 | 1 | 58 |
| East | 200 | 2 | 78 |
| **Tổng** | **550** | **5** | **213** |

Tổng theo khu vực phải khớp tổng toàn bộ. Nếu số liệu bị nhân lên sau join, kiểm tra:

- `region.id` có duy nhất không.
- Relationship có khai báo đúng many_to_one không.
- Fact có đúng một dòng mỗi order_id không.
- Có join bổ sung nào tạo nhiều dòng cho một đơn không.
- Có cần measure distinct hoặc symmetric aggregates theo grain không.

### 5.3. Kiểm tra Cancellation Rate

Cancellation Rate là tỷ lệ, không phải measure cộng được. Với toàn bộ mẫu:

- Cancelled Orders = 1.
- Posted Orders = 5.
- All Decided Orders = 6.
- Cancellation Rate = 16,67%.

Không lấy trung bình cộng tỷ lệ của North, South và East nếu số lượng đơn giữa các khu vực khác nhau. Measure cần tính lại từ tử số và mẫu số trong filter context hiện tại.

## 6. Kiểm thử dữ liệu và model

Nên có test ở nhiều tầng để xác định lỗi phát sinh ở nguồn, warehouse hay LookML.

### 6.1. Test tại warehouse

| Test | Điều kiện PASS |
|---|---|
| order_id_not_null | Không có order_id null/rỗng. |
| order_id_unique | Một dòng mỗi order_id theo grain. |
| region_fk_valid | Mọi region_id map được hoặc có Unknown đã duyệt. |
| status_accepted | Chỉ có trạng thái trong contract. |
| posted_sales_reconcile | Net Sales khớp control total 550 triệu VND. |
| posted_orders_reconcile | Posted Orders khớp control total 5. |
| region_totals_reconcile | North 200, South 150, East 200. |

Các test cần chạy trên dữ liệu test có version và dữ liệu production theo quyền phù hợp. Không để pipeline CI chạy truy vấn ghi/xóa trên bảng production.

### 6.2. Test LookML

Trong Looker Development Mode:

1. Mở LookML project.
2. Chạy LookML validation.
3. Kiểm tra lỗi cú pháp, field reference và Explore.
4. Dùng SQL Runner hoặc Explore để chạy truy vấn đối chứng.
5. Kiểm tra Content Validator để tìm dashboard/Look/alert có tham chiếu field đã đổi hoặc bị xóa.
6. Sửa tham chiếu lỗi trước khi deploy.

LookML validation xác nhận cấu trúc model hợp lệ; nó không tự chứng minh KPI đúng nghiệp vụ. Cần test số liệu với bộ dữ liệu đối chứng riêng.

### 6.3. Truy vấn kiểm thử KPI trong Looker

Tạo query trên Explore `sales_order`:

- Dimension: `region.region_name`.
- Measures: `sales_order.net_sales`, `sales_order.posted_orders`.
- Sort: Region tăng dần.

Kết quả mong đợi:

| Region | Net Sales | Posted Orders |
|---|---:|---:|
| East | 200 | 2 |
| North | 200 | 2 |
| South | 150 | 1 |

Tạo thêm query không có dimension để kiểm tra tổng 550 và 5. Kiểm tra riêng Cancellation Rate là 16,67%.

### 6.4. Kiểm tra fanout

Nếu join từ fact sang dimension làm mỗi đơn xuất hiện nhiều lần, measure sum có thể bị nhân lên. Trước khi phát hành:

- So sánh số dòng fact với số order_id duy nhất.
- Kiểm tra khóa dimension có duy nhất.
- Kiểm tra relationship trong LookML phản ánh đúng cardinality.
- So sánh Net Sales trước và sau join.
- Chạy test với một order có giá trị dễ nhận diện.

Không sửa số liệu bằng cách chia cho một hệ số tùy ý để che lỗi fanout. Phải sửa grain hoặc relationship.

## 7. Kiểm soát quyền truy cập theo hàng

Row-level access giới hạn bản ghi mà người dùng có thể xem. Trong Looker, có thể dùng `access_filter` với user attribute để áp dụng phạm vi theo Explore.

### 7.1. Thiết lập user attribute

Quản trị viên tạo user attributes như:

- `allowed_region`: khu vực được phép xem.
- `can_view_cost`: có được xem trường giá vốn hay không.

Gán giá trị theo nhóm hoặc người dùng. Quyền phải do quản trị viên hoặc quy trình entitlement được phê duyệt cập nhật; người dùng cuối không được tự sửa thuộc tính quyền.

### 7.2. Kiểm tra RLS bằng tài khoản thử

| Tài khoản thử | User attribute | Kết quả mong đợi |
|---|---|---|
| north.manager@example.test | allowed_region = North | Chỉ thấy North |
| south.manager@example.test | allowed_region = South | Chỉ thấy South |
| east.manager@example.test | allowed_region = East | Chỉ thấy East |
| unknown.user@example.test | Không có giá trị hợp lệ | Truy cập bị từ chối hoặc không trả dữ liệu theo chính sách fail-closed |

Không dùng tài khoản admin để kết luận RLS hoạt động. Cần kiểm tra bằng danh tính người dùng có quyền tương ứng và xác nhận user attribute thực sự được áp dụng trong query.

### 7.3. Test đường truy cập khác

Ngoài dashboard, kiểm tra:

- Explore trực tiếp.
- Look đã lưu.
- Dashboard tile.
- Scheduled delivery và alert.
- Download dữ liệu nếu được cấp.
- API hoặc embed nếu triển khai.
- Các Explore khác dùng cùng view.

Nếu một Explore khác không có `access_filter`, user có thể truy vấn cùng bảng qua đường khác. Chính sách phải được áp dụng ở mọi đường truy cập có thể tiết lộ dữ liệu.

## 8. Bảo vệ trường và Explore bằng access grants

RLS giới hạn hàng; field access giới hạn trường; Explore access giới hạn nơi người dùng có thể khám phá dữ liệu.

### 8.1. Bảo vệ trường Cost

Ví dụ model đã khai báo:

```lookml
access_grant: can_view_cost {
  user_attribute: can_view_cost
  allowed_values: ["yes"]
}
```

Các field `cost`, `gross_profit` và `gross_margin` có `required_access_grants: [can_view_cost]`. Người không có grant không thể truy cập các field này qua model được bảo vệ.

Không dùng `hidden: yes` để thay thế quyền field. `hidden` chủ yếu điều khiển khả năng hiển thị trong giao diện; access grant mới là cơ chế kiểm soát truy cập trong LookML.

### 8.2. Bảo vệ Explore hoặc view

Cùng cơ chế grant có thể được áp dụng cho Explore/view bằng `required_access_grants` khi cần giới hạn cả đối tượng. Ví dụ, Explore phân tích giá vốn chỉ dành cho Finance:

```lookml
explore: finance_margin {
  from: sales_order
  required_access_grants: [can_view_cost]
}
```

Kiểm tra cú pháp và vị trí khai báo bằng LookML validation trên instance đang dùng. Không giả định quyền field tự động bảo vệ một bảng gốc mà người dùng có thể truy cập trực tiếp ngoài Looker.

### 8.3. Ma trận quyền kỳ vọng

| Vai trò | Sales Explore | Region được xem | Cost/Gross Margin | Finance Margin Explore |
|---|---|---|---|---|
| Sales Viewer | Có | Theo allowed_region | Không | Không |
| Regional Manager | Có | Khu vực được giao | Không | Không |
| Finance Analyst | Có | Theo phạm vi Finance được duyệt | Có | Có |
| BI Developer | Theo quyền phát triển | Dữ liệu test/được cấp | Theo quyền phát triển | Theo quyền phát triển |

BI Developer có quyền phát triển rộng trong môi trường Development không đồng nghĩa mọi người dùng được cấp quyền tương tự trong Production.

## 9. Phân biệt quyền model, quyền nội dung và quyền dữ liệu

Looker dùng nhiều thành phần quyền; phải thiết kế đồng bộ:

- **Permission set:** hành động người dùng được phép thực hiện.
- **Model set:** model/project nào người dùng được truy cập.
- **Role:** kết hợp permission set và model set, gán cho user hoặc group.
- **Folder permissions:** ai được xem, chỉnh sửa hoặc quản lý nội dung trong folder.
- **User attributes/access filters:** phạm vi dữ liệu theo người dùng.
- **Access grants:** quyền truy cập các Explore/view/field được bảo vệ trong LookML.

Ví dụ:

| Nhóm | Permission set | Model set | Folder |
|---|---|---|---|
| Sales Viewers | Quyền xem và Explore được duyệt | Sales model | Sales Published: View |
| Finance Analysts | Quyền Explore và download theo chính sách | Sales + Finance model | Finance Published: View |
| BI Developers | Quyền phát triển trong môi trường được cấp | Development models | Development: Edit |
| BI Admins | Quyền quản trị được phê duyệt | Models được quản trị | Theo trách nhiệm quản trị |

Không cấp quyền quản trị chỉ để người dùng mở được dashboard. Quyền folder không tự tạo row-level security; quyền model không thay thế field grants.

## 10. Quy trình triển khai và phát hành

LookML project nên được quản lý bằng Git để thay đổi có lịch sử và có review.

### 10.1. Luồng phát hành

1. Tạo nhánh phát triển và thay đổi LookML.
2. Chạy kiểm tra schema/SQL tại warehouse.
3. Chạy LookML validation trong Development Mode.
4. Kiểm tra Explore và KPI theo bộ dữ liệu đối chứng.
5. Kiểm thử user attributes, access filters và access grants.
6. Chạy Content Validator để tìm nội dung phụ thuộc bị lỗi.
7. Mở pull request và review bởi BI/Metric Owner phù hợp.
8. Merge theo chính sách nhánh.
9. Deploy LookML đã duyệt sang Production.
10. Chạy smoke test bằng user thử và kiểm tra dashboard trọng yếu.
11. Ghi version, release note và kết quả kiểm tra.

### 10.2. Điều kiện chặn phát hành

Không deploy khi:

- LookML validation có lỗi.
- SQL/model không build hoặc truy vấn thất bại.
- KPI lệch control total ngoài tolerance.
- Join làm nhân doanh thu hoặc sai grain.
- User không có entitlement vẫn xem được vùng khác.
- Người không có grant vẫn truy cập được Cost.
- Content Validator phát hiện tham chiếu hỏng chưa xử lý.
- Chưa có approval bắt buộc cho KPI trọng yếu.

### 10.3. Smoke test sau deploy

- Sales Viewer mở được dashboard được chia sẻ.
- North Manager chỉ xem North.
- South Manager chỉ xem South.
- Unknown user không truy cập dữ liệu được bảo vệ.
- Sales Viewer không truy cập Cost/Gross Margin.
- Finance Analyst truy cập được field theo quyền đã cấp.
- Net Sales vẫn là 550 triệu VND trên bộ dữ liệu mẫu.
- Dashboard filter và scheduled delivery hoạt động.

Nếu smoke test thất bại, khôi phục LookML release trước hoặc rollback theo quy trình; không chỉ sửa trực tiếp trên Production mà không lưu thay đổi vào Git.

## 11. Bài tập thực hành

Một doanh nghiệp muốn triển khai Sales Explore cho ba chi nhánh North, South và East. Chính sách:

- Sales Viewer chỉ xem doanh thu và số đơn trong khu vực được cấp.
- Finance Analyst được xem Cost và Gross Margin.
- Người không có allowed_region không được xem dữ liệu bán hàng.
- Chỉ các đơn Posted được tính vào Net Sales và Posted Orders.

Dữ liệu mẫu ở mục 2 có kết quả Net Sales 550 triệu VND, Posted Orders 5, Cancellation Rate 16,67% và Gross Margin 38,73%.

Tự giải trước khi xem đáp án:

1. Nêu grain và khóa chính của fact.
2. Chọn relationship khi join Region vào Sales Explore.
3. Viết measure Net Sales và Posted Orders.
4. Nêu các test warehouse cần chạy trước khi Looker truy vấn.
5. Cấu hình user attribute để North Manager chỉ xem North.
6. Nêu cách bảo vệ Cost và Gross Margin.
7. Giải thích vì sao hidden: yes không đủ bảo mật.
8. Nêu các quyền cần phân biệt khi cấp dashboard cho Sales Viewer.
9. Liệt kê các bước validation và review trước production.
10. Nêu test sau deploy để chứng minh quyền truy cập đúng.

### Đáp án tự đối chiếu

1. Grain một dòng mỗi đơn hàng; order_id là primary key nếu được kiểm tra duy nhất.
2. region.id ở phía dimension phải duy nhất; join từ sales order sang region là many_to_one.
3. Net Sales là SUM net_amount với filter Posted; Posted Orders là COUNT_DISTINCT order_id với filter Posted.
4. Not null/unique order_id, accepted status, valid region foreign key, reconciliation Net Sales = 550 và Posted Orders = 5.
5. Gán allowed_region = North cho user/group; Explore dùng access_filter trên region.region_name.
6. Tạo access_grant gắn user attribute can_view_cost, sau đó áp dụng required_access_grants cho Cost, Gross Profit, Gross Margin hoặc Explore tài chính.
7. Hidden chỉ ẩn field khỏi giao diện khám phá; nó không phải kiểm soát quyền truy cập dữ liệu.
8. Phân biệt permission set, model set, role, folder permissions, access filter và access grant.
9. Chạy warehouse tests, LookML validation, Explore query, KPI reconciliation, user test, Content Validator, Git review và approval.
10. Dùng user North/South/East, Finance và unknown để kiểm tra row scope, field access, dashboard, Explore, download/API nếu có.

## 12. Checklist nghiệm thu bộ chỉ số Looker

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Grain** | Grain và primary key được xác định, kiểm tra uniqueness. |
| **Semantic definitions** | Metric ID, công thức, trạng thái, đơn vị và owner được ghi. |
| **LookML structure** | View, dimension, measure và Explore có mô tả và tên chuẩn. |
| **Relationships** | Cardinality đúng; không có fanout làm nhân số liệu. |
| **Warehouse tests** | Not null, unique, accepted values, foreign key và reconciliation PASS. |
| **KPI results** | Net Sales 550; Posted Orders 5; Cancellation Rate 16,67%; Gross Margin 38,73%. |
| **RLS** | User attribute và access_filter giới hạn đúng vùng. |
| **Field security** | Cost/Gross Margin chỉ truy cập được khi có grant. |
| **Explore access** | Model set và access grants giới hạn đúng đối tượng. |
| **Content permissions** | Folder/dashboard permissions đúng vai trò. |
| **User tests** | Có user hợp lệ, user thiếu entitlement và Finance user. |
| **Looker validation** | LookML validation và Content Validator không còn lỗi chặn. |
| **Git review** | Thay đổi có commit, reviewer và release note. |
| **Production smoke test** | KPI, row access, field access và dashboard đạt sau deploy. |
| **Audit** | Lưu phiên bản model, test results, quyền và người phê duyệt. |

**Ghi nhớ:** Một bộ chỉ số Looker đáng tin cậy cần bắt đầu từ grain và định nghĩa KPI rõ ràng, sau đó chuẩn hóa dimension/measure trong LookML. Kiểm tra dữ liệu ở warehouse, kiểm tra model và nội dung trong Looker, rồi thử bằng các danh tính có quyền khác nhau. access_filter giới hạn hàng theo user attribute; access_grant và required_access_grants giới hạn Explore/view/field; role, model set và folder permissions quản lý khả năng sử dụng nội dung. Chỉ phát hành sau khi số liệu, quyền và các consumer đều đạt kiểm tra.
