# Phân biệt model, view và Explore qua một báo cáo bán hàng

## 1. Ba khái niệm trong Looker

Khi mở Looker, người dùng thường bắt đầu bằng cách chọn một Explore, kéo các trường vào bảng kết quả, thêm bộ lọc rồi tạo biểu đồ. Để xây dựng và bảo trì lớp ngữ nghĩa phía sau giao diện đó, nhóm BI cần hiểu ba thành phần LookML: **model**, **view** và **Explore**.

- **Model** xác định ngữ cảnh phân tích: dùng kết nối cơ sở dữ liệu nào, nạp những file LookML nào và cung cấp các Explore nào cho người dùng.
- **View** mô tả một bảng hoặc tập dữ liệu logic, khai báo dimension, dimension group và measure.
- **Explore** là điểm bắt đầu truy vấn dành cho người dùng. Nó lấy một view làm nền, có thể kết hợp thêm các view khác bằng join và xác định trường dữ liệu nào có thể được phân tích cùng nhau.

Ba thành phần liên kết với nhau nhưng không thay thế nhau. Model không phải một bảng dữ liệu; view không phải một dashboard; Explore không phải một truy vấn đã lưu. Chúng phối hợp để biến cấu trúc dữ liệu trong kho thành một giao diện phân tích nhất quán.

Trong **BUSINESS_INTELLIGENCE**, nhóm BI cần chuẩn hóa chỉ số, lập mô hình dữ liệu và tổ chức báo cáo để hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Looker và LookML**, dùng một báo cáo bán hàng để giải thích cách model, view và Explore kết nối từ cơ sở dữ liệu tới giao diện người dùng.

Sau bài học, người học có thể:

1. Phân biệt model file, view file và Explore.
2. Xác định vai trò của connection, include, dimension và measure.
3. Tổ chức một LookML project có model và các view.
4. Khai báo Explore dựa trên view đơn hàng và join view khách hàng.
5. Chọn đúng cardinality và relationship cho quan hệ nhiều đơn hàng tới một khách hàng.
6. Đọc các trường và chỉ số xuất hiện trong giao diện Explore.
7. Đối chiếu kết quả truy vấn với dữ liệu nguồn.
8. Kiểm tra lỗi khóa trùng, join sai và measure bị nhân dòng trước khi triển khai.

## 2. Tình huống bán hàng và dữ liệu nguồn

Nhóm BI có hai bảng trong kho dữ liệu:

- `analytics.orders`: mỗi dòng là một đơn hàng.
- `analytics.customers`: mỗi dòng là một khách hàng.

Người quản lý muốn xem số đơn, tổng giá trị đơn, doanh thu của đơn đã hoàn tất theo vùng và theo khách hàng. Một khách hàng có thể tạo nhiều đơn hàng; mỗi đơn hàng thuộc về một khách hàng.

### 2.1. Bảng orders

| order_id | order_date | customer_id | status | total_amount |
| --- | --- | --- | --- | ---: |
| O-001 | 2026-01-03 | C-01 | completed | 120 |
| O-002 | 2026-01-05 | C-01 | completed | 80 |
| O-003 | 2026-01-08 | C-02 | completed | 200 |
| O-004 | 2026-01-12 | C-03 | cancelled | 150 |
| O-005 | 2026-01-15 | C-02 | completed | 50 |
| O-006 | 2026-01-18 | C-03 | completed | 100 |

### 2.2. Bảng customers

| customer_id | customer_name | region | segment |
| --- | --- | --- | --- |
| C-01 | An | North | Retail |
| C-02 | Bình | South | SME |
| C-03 | Chi | North | Retail |

### 2.3. Grain, khóa và số kiểm soát

| Bảng | Grain | Khóa duy nhất | Quan hệ |
| --- | --- | --- | --- |
| orders | Một dòng / đơn hàng | order_id | Nhiều đơn có thể thuộc một khách hàng |
| customers | Một dòng / khách hàng | customer_id | Một khách hàng có thể liên kết nhiều đơn |

Số kiểm soát trước khi tạo LookML:

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Số đơn hàng | 6 |
| Tổng giá trị tất cả đơn | 700 |
| Số đơn completed | 5 |
| Doanh thu completed | 550 |
| Giá trị đơn cancelled | 150 |
| Số khách hàng | 3 |
| Doanh thu completed ở North | 300 |
| Doanh thu completed ở South | 250 |

Đơn vị tiền trong ví dụ là đơn vị quy ước để học, không đại diện cho một loại tiền thực tế. Dữ liệu orders có grain một dòng/đơn, nên tổng total_amount không bị nhân dòng khi nối tới customers nếu customer_id thực sự duy nhất ở bảng customers.

## 3. LookML project được tổ chức như thế nào?

LookML project là tập hợp các file định nghĩa mô hình ngữ nghĩa. Với ví dụ này, có thể tổ chức:

```text
sales_analytics/
├── models/
│   └── sales.model.lkml
└── views/
    ├── orders.view.lkml
    └── customers.view.lkml
```

| File | Thành phần | Vai trò |
| --- | --- | --- |
| sales.model.lkml | Model | Chọn database connection, include view files và khai báo Explore |
| orders.view.lkml | View orders | Định nghĩa trường và chỉ số của đơn hàng |
| customers.view.lkml | View customers | Định nghĩa trường và thuộc tính khách hàng |

Tên thư mục là quy ước tổ chức dự án; điều quan trọng là model file phải include đúng các view file. Một project có thể có nhiều model file phục vụ những ngữ cảnh phân tích hoặc nhóm người dùng khác nhau, đồng thời tái sử dụng view.

## 4. View: mô tả bảng và trường dữ liệu

View là lớp định nghĩa các trường mà Explore có thể cung cấp. Một view thường đại diện cho một bảng vật lý, nhưng cũng có thể dựa trên derived table hoặc SQL được định nghĩa trong LookML. View không bắt buộc phải trùng với tên một bảng vật lý.

Trong view:

- **Dimension** mô tả thuộc tính hoặc giá trị có thể dùng để nhóm, lọc, phân loại và hiển thị.
- **Dimension group** tạo các biến thể thời gian từ một trường ngày/giờ, ví dụ ngày, tuần, tháng, quý và năm.
- **Measure** định nghĩa phép tổng hợp như count, sum, average hoặc phép tính tổng hợp khác.

### 4.1. Tạo view orders

Tạo file `views/orders.view.lkml`:

```lookml
view: orders {
  label: "Đơn hàng"
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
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

  measure: order_count {
    label: "Số đơn hàng"
    type: count
  }

  measure: gross_order_value {
    label: "Tổng giá trị đơn"
    type: sum
    sql: ${TABLE}.total_amount ;;
    value_format_name: decimal_2
  }

  measure: completed_order_count {
    label: "Số đơn hoàn tất"
    type: count
    filters: [status: "completed"]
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

Các thành phần đáng chú ý:

- `sql_table_name` trỏ view tới bảng vật lý trong kho dữ liệu.
- `primary_key: yes` đánh dấu dimension order_id là khóa chính ở grain đơn hàng. Chỉ khai báo như vậy khi khóa thực sự duy nhất và không NULL.
- `dimension_group` tạo các trường thời gian như order_date_date và order_date_month để dùng trong Explore.
- `order_count` đếm số dòng đơn hàng ở grain của view.
- `gross_order_value` cộng giá trị tất cả đơn, bao gồm cả đơn cancelled.
- `completed_sales` chỉ cộng total_amount của đơn có status = completed.

Tên measure cần phản ánh đúng định nghĩa. Gross order value trong ví dụ bao gồm cả đơn huỷ; nếu doanh nghiệp định nghĩa doanh thu ghi nhận chỉ từ đơn hoàn tất, dùng completed_sales thay vì gross_order_value.

### 4.2. Tạo view customers

Tạo file `views/customers.view.lkml`:

```lookml
view: customers {
  label: "Khách hàng"
  sql_table_name: analytics.customers ;;

  dimension: customer_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: customer_name {
    label: "Tên khách hàng"
    type: string
    sql: ${TABLE}.customer_name ;;
  }

  dimension: region {
    label: "Vùng"
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: segment {
    label: "Phân khúc"
    type: string
    sql: ${TABLE}.segment ;;
  }
}
```

Ở đây customer_id là primary key vì mỗi khách hàng chỉ có một dòng. Region và segment là dimension để người dùng nhóm hoặc lọc báo cáo.

### 4.3. View không đồng nghĩa với bảng vật lý

Một view LookML có thể:

- Trỏ trực tiếp tới bảng bằng sql_table_name.
- Dựa trên derived_table để tạo tập dữ liệu từ SQL.
- Đại diện một tập dữ liệu logic đã được chuẩn hóa tên trường, kiểu dữ liệu và measure.

Vì vậy, khi đọc LookML, không suy ra view luôn là một SQL view được tạo sẵn trong database. Nó là lớp mô tả dữ liệu trong semantic model của Looker.

## 5. Model: chọn kết nối và công bố Explore

Model file đặt ngữ cảnh cho các truy vấn. Nó khai báo connection, nạp view files bằng include và định nghĩa Explore mà người dùng được phép truy cập trong model đó.

Tạo file `models/sales.model.lkml`:

```lookml
connection: "analytics_warehouse"

include: "/views/*.view.lkml"

explore: orders {
  label: "Báo cáo bán hàng"
  description: "Phân tích đơn hàng, doanh thu và khách hàng."

  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
    relationship: many_to_one
  }
}
```

Giải thích:

- `connection` là tên kết nối database đã được cấu hình trong Looker; tên trong ví dụ cần thay bằng connection có thật ở môi trường triển khai.
- `include` nạp các view files vào model để chúng có thể được tham chiếu trong Explore.
- `explore: orders` tạo Explore dựa trên view orders.
- `label` là tên thân thiện người dùng nhìn thấy trong giao diện.
- `join: customers` bổ sung view khách hàng vào Explore orders.
- `sql_on` mô tả điều kiện nối theo customer_id.
- `relationship: many_to_one` nói rằng nhiều đơn hàng có thể thuộc một khách hàng.

Explore được khai báo bên trong model file; nó không phải một file có đuôi riêng. Một model có thể khai báo nhiều Explore khác nhau, mỗi Explore là một điểm bắt đầu truy vấn cho một chủ đề nghiệp vụ.

## 6. Explore: điểm bắt đầu để người dùng phân tích

Sau khi LookML được xác thực và triển khai, người dùng mở Explore **Báo cáo bán hàng**. Trong field picker, họ thấy các nhóm trường từ view orders và customers:

| Nhóm trong Explore | Trường ví dụ | Cách sử dụng |
| --- | --- | --- |
| Đơn hàng | order_id, status, order_date_month | Lọc và nhóm theo đơn, trạng thái, thời gian |
| Đơn hàng – Measures | order_count, gross_order_value, completed_sales | Đếm đơn và tổng hợp giá trị |
| Khách hàng | customer_name, region, segment | Phân tích theo khách hàng, vùng và phân khúc |

Người dùng có thể kéo:

- `customers.region` vào nhóm hàng.
- `orders.completed_sales` vào measure.
- `orders.order_date_month` vào filter.

Looker sinh SQL dựa trên Explore và các trường đã chọn, chạy truy vấn trên database connection rồi trả kết quả để hiển thị thành bảng hoặc biểu đồ. Explore là giao diện tạo truy vấn ad hoc; một truy vấn đã lưu thường được lưu dưới dạng Look hoặc được dùng làm nội dung của dashboard.

### 6.1. Ví dụ truy vấn theo vùng

Chọn region và completed_sales. Kết quả mong đợi:

| Region | Completed Sales |
| --- | ---: |
| North | 300 |
| South | 250 |
| **Tổng** | **550** |

Giải thích:

- North gồm khách C-01 và C-03: 120 + 80 + 100 = 300. Đơn O-004 bị huỷ nên không tính.
- South gồm khách C-02: 200 + 50 = 250.
- Tổng completed sales = 300 + 250 = 550.

### 6.2. Ví dụ truy vấn theo khách hàng

Chọn customer_name và completed_sales:

| Khách hàng | Completed Sales |
| --- | ---: |
| An | 200 |
| Bình | 250 |
| Chi | 100 |
| **Tổng** | **550** |

Người dùng không cần viết SQL cho mỗi câu hỏi này. LookML định nghĩa trường và quan hệ một lần; Explore cho phép kết hợp lại các dimension, measure và filter theo nhu cầu.

## 7. Vì sao join và relationship phải khai báo đúng?

Trong ví dụ, orders là phía nhiều và customers là phía một. Quan hệ `many_to_one` đúng khi customer_id là duy nhất trong customers.

Nếu customers có hai dòng cùng customer_id = C-01, một đơn hàng của C-01 có thể ghép với cả hai dòng khách hàng. Khi đó doanh thu và số đơn có thể bị nhân lên. Khai báo relationship không tự làm dữ liệu nguồn trở nên duy nhất.

Trước khi triển khai, kiểm tra khóa ở database:

```sql
-- order_id phải duy nhất trong orders
SELECT order_id, COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

```sql
-- customer_id phải duy nhất trong customers
SELECT customer_id, COUNT(*) AS row_count
FROM analytics.customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

```sql
-- Tìm đơn không có khách hàng tương ứng
SELECT o.order_id, o.customer_id
FROM analytics.orders AS o
LEFT JOIN analytics.customers AS c
  ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
```

Các truy vấn trên phải được chạy trên đúng schema và dialect của kho dữ liệu. Nếu có đơn không tìm được khách hàng, LEFT JOIN vẫn giữ đơn trong Explore nhưng trường khách hàng sẽ NULL; cần thống nhất đây là dữ liệu hợp lệ hay lỗi tham chiếu.

### 7.1. Chọn relationship theo grain

| View nền | View được join | Relationship thường gặp |
| --- | --- | --- |
| orders | customers | many_to_one |
| customers | orders | one_to_many |
| orders | order_items | one_to_many nếu một đơn có nhiều dòng hàng |
| order_items | products | many_to_one nếu mỗi mã sản phẩm duy nhất |

Relationship mô tả số lượng bản ghi giữa view nền và view được join trong một truy vấn. Không chọn many_to_one chỉ vì nghiệp vụ “có vẻ” là vậy; phải xác minh khóa thực tế.

Nếu thêm một bảng con như order_items, tổng order-level có thể chịu ảnh hưởng của fanout. Cần khai báo primary key và relationship chính xác, hiểu cách Looker xử lý symmetric aggregates trên dialect được hỗ trợ, và đối chiếu tổng với nguồn. Với báo cáo cần độ tin cậy cao, có thể tổng hợp bảng con về grain đơn hàng trước khi kết hợp.

## 8. Từ LookML tới báo cáo bán hàng

Một quy trình làm việc cơ bản:

1. **Xác định câu hỏi nghiệp vụ:** cần số đơn, giá trị đơn hay doanh thu đơn hoàn tất theo vùng?
2. **Kiểm tra bảng nguồn:** xác định grain, khóa chính, kiểu dữ liệu và chất lượng khóa ngoại.
3. **Tạo view:** định nghĩa dimension, dimension group và measure có tên rõ nghĩa.
4. **Tạo model:** chọn connection, include view files và khai báo Explore.
5. **Khai báo join:** xác định điều kiện nối, join type và relationship.
6. **Validate LookML:** kiểm tra lỗi cú pháp, field reference, include và cấu hình Explore.
7. **Kiểm thử Explore:** chọn các dimension/measure đại diện, kiểm tra SQL được sinh và đối chiếu số liệu.
8. **Lưu và triển khai:** dùng quy trình Git/deployment của môi trường để đưa thay đổi đã duyệt lên production.
9. **Tạo nội dung phân tích:** lưu truy vấn thành Look hoặc thêm vào dashboard theo quy trình nhóm.

### 8.1. Validate và kiểm tra SQL

Trong Looker IDE, dùng chức năng **Validate LookML** để phát hiện lỗi trong project. Sau khi xác thực:

- Mở Explore và chạy truy vấn nhỏ trước.
- Dùng tùy chọn xem SQL hoặc SQL Runner để kiểm tra truy vấn được sinh.
- Kiểm tra join key, điều kiện lọc và các trường được chọn.
- Đối chiếu số dòng, tổng đơn và tổng doanh thu với truy vấn SQL độc lập.
- Kiểm thử cả truy vấn chỉ dùng orders lẫn truy vấn có customers.region.

Validate LookML xác nhận cấu trúc LookML có thể biên dịch; nó không chứng minh dữ liệu nguồn đúng hoặc định nghĩa KPI đúng nghiệp vụ. Hai bước kiểm tra này cần được thực hiện riêng.

### 8.2. Dev mode và production

Phát triển LookML trong chế độ Development Mode, kiểm tra thay đổi và dùng Git workflow theo quy định của dự án. Chỉ deploy sau khi validate, kiểm thử Explore và được review theo quy trình. Tránh sửa trực tiếp production để thử một định nghĩa measure chưa được xác minh.

## 9. Phân biệt model, view, Explore và các thành phần khác

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong bài |
| --- | --- | --- |
| Project | Các file LookML được tổ chức ở đâu? | sales_analytics |
| Model | Dùng connection nào và công bố Explore nào? | sales.model.lkml |
| View | Bảng logic có những dimension/measure nào? | orders.view.lkml, customers.view.lkml |
| Explore | Người dùng bắt đầu truy vấn từ đâu và có thể join gì? | Explore orders, join customers |
| Look | Một truy vấn đã lưu là gì? | Doanh thu đơn hoàn tất theo vùng |
| Dashboard | Tập hợp các nội dung phân tích để theo dõi là gì? | Dashboard hiệu quả bán hàng |

Model file có thể khai báo nhiều Explore. Một Explore có thể kết hợp nhiều view. Một view có thể được tái sử dụng trong nhiều Explore. Look và dashboard là nội dung phân tích được xây dựng dựa trên Explore, không phải thành phần thay thế model/view/Explore.

## 10. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy Explore trong giao diện | Model chưa khai báo Explore, file chưa include hoặc model chưa được triển khai | Kiểm tra model file, include và trạng thái deploy |
| Không thấy field trong Explore | View chưa được include hoặc field bị ẩn/không được expose | Kiểm tra include, view name và cấu hình field |
| LookML validation báo lỗi | Sai cú pháp, sai tên view/field hoặc thiếu dấu kết thúc SQL | Mở lỗi Validate LookML và kiểm tra đúng file/dòng |
| Join làm tổng doanh thu tăng | Khóa phía customers không duy nhất hoặc relationship khai báo sai | Kiểm tra customer_id, join condition và số dòng sau join |
| Không thấy đơn chưa có khách hàng | Dùng inner join hoặc filter trên trường customers loại dòng NULL | Kiểm tra join type và filter |
| completed_sales bằng gross_order_value | Filter status trong measure sai hoặc dữ liệu status khác quy ước | Kiểm tra giá trị status và SQL được sinh |
| Order count lớn hơn số đơn | Grain nguồn không phải một dòng/đơn hoặc join gây fanout | Kiểm tra primary key và relationship |
| Query chạy chậm | Thiếu filter, bảng lớn, join phức tạp hoặc truy vấn không dùng partition/index phù hợp | Xem SQL, query plan và điều kiện lọc |
| Tổng theo vùng không bằng 550 | Định nghĩa completed, quan hệ khách hàng hoặc dữ liệu nguồn sai | Đối chiếu orders riêng và truy vấn theo region |

Quy trình điều tra:

1. Xác định lỗi nằm ở model, view, Explore hay dữ liệu nguồn.
2. Kiểm tra file LookML tương ứng và Validate LookML.
3. Mở SQL được sinh để xác nhận bảng, join và filter.
4. Chạy truy vấn độc lập trên nguồn để xác minh số kiểm soát.
5. Sửa đúng lớp gây lỗi, chạy lại Explore và kiểm tra các truy vấn phụ thuộc.

## 11. Bài thực hành: xây dựng Explore bán hàng

**Tình huống:** nhóm BI nhận hai bảng analytics.orders và analytics.customers như phần 2. Mỗi dòng orders là một đơn; mỗi dòng customers là một khách hàng. Cần cung cấp Explore để người quản lý xem số đơn, tổng giá trị đơn, doanh thu đơn hoàn tất theo vùng và theo khách hàng.

**Yêu cầu:**

1. Xác nhận grain và khóa của hai bảng.
2. Tạo project gồm sales.model.lkml, orders.view.lkml và customers.view.lkml.
3. Trong orders view, tạo order_id, customer_id, status, order_date dimension group, order_count, gross_order_value và completed_sales.
4. Trong customers view, tạo customer_id, customer_name, region và segment.
5. Trong model file, khai báo connection, include và Explore orders.
6. Join customers bằng left_outer trên customer_id và relationship many_to_one.
7. Validate LookML và kiểm tra SQL được sinh.
8. Mở Explore, truy vấn completed_sales theo region và customer_name.
9. Đối chiếu kết quả với bảng kiểm soát ở phần 2.3.
10. Kiểm tra tình huống customer_id trùng hoặc đơn hàng không có khách hàng tương ứng; giải thích ảnh hưởng tới kết quả.

### 11.1. Phần tự đối chiếu

- orders: **6 dòng**, order_id duy nhất.
- customers: **3 dòng**, customer_id duy nhất.
- order_count: **6**.
- gross_order_value: **700**.
- completed_order_count: **5**.
- completed_sales: **550**.
- cancelled value: **150**.
- completed_sales theo vùng: North **300**, South **250**.
- completed_sales theo khách hàng: An **200**, Bình **250**, Chi **100**.
- Tổng theo vùng và khách hàng đều bằng **550**.
- Join orders tới customers là **many_to_one** khi customer_id duy nhất trong customers; dùng left_outer để giữ đơn nếu không tìm được khách hàng tương ứng.

**Ghi nhớ:** Model xác định kết nối và các Explore được công bố; view định nghĩa dimension, dimension group và measure; Explore kết hợp view nền với các join để tạo điểm bắt đầu truy vấn cho người dùng. Hãy xác định grain và khóa trước khi viết LookML, khai báo relationship theo dữ liệu thực tế, validate project và đối chiếu SQL cùng KPI trước khi triển khai.
