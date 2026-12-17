# Tái sử dụng định nghĩa chỉ số giữa các báo cáo và quản lý thay đổi

## 1. Vấn đề khi mỗi báo cáo tự định nghĩa KPI

Một tổ chức có thể có nhiều báo cáo doanh thu: dashboard điều hành, báo cáo theo khu vực, báo cáo sản phẩm và báo cáo tài chính. Nếu mỗi báo cáo tự viết công thức doanh thu, số đơn hàng hoặc giá trị đơn trung bình, chúng có thể cho kết quả khác nhau dù cùng tên chỉ tiêu.

Ví dụ, nhóm bán hàng tính doanh thu thuần bằng doanh thu trừ chiết khấu; nhóm tài chính còn trừ hàng trả lại. Một báo cáo loại đơn hủy, báo cáo khác vẫn tính đơn hủy. Một báo cáo dùng ngày tạo đơn, báo cáo khác dùng ngày ghi nhận thanh toán. Khi đó, người dùng không biết số nào là chuẩn và nhóm phân tích phải giải thích chênh lệch lặp đi lặp lại.

Looker giải quyết vấn đề này bằng semantic layer được mô tả trong LookML. Các định nghĩa dimension, measure, quan hệ và Explore có thể được tái sử dụng bởi nhiều Looks và dashboard. Khi logic được quản lý tập trung, thay đổi có thể được xem xét, kiểm thử và triển khai theo quy trình có kiểm soát.

Trong chương **Looker và LookML** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn:

- Xây dựng định nghĩa chỉ số dùng chung trong LookML view.
- Đưa view vào model và Explore để nhiều báo cáo cùng sử dụng.
- Xác định hợp đồng KPI gồm công thức, grain, filter, đơn vị và cách xử lý dữ liệu thiếu.
- Tránh sai lệch do join và fanout.
- Quản lý thay đổi bằng Git, nhánh phát triển và quy trình review.
- Phân loại thay đổi tương thích và thay đổi phá vỡ nội dung hiện có.
- Kiểm tra LookML, SQL, số liệu và nội dung phụ thuộc trước khi deploy.

## 2. LookML là lớp định nghĩa ngữ nghĩa

LookML là ngôn ngữ mô hình hóa dùng để mô tả dữ liệu và cách người dùng truy vấn dữ liệu trong Looker. LookML không phải bản sao dữ liệu trong warehouse. Nó mô tả các đối tượng như:

| Đối tượng | Vai trò |
|---|---|
| View | Định nghĩa dimension, measure và cách ánh xạ tới bảng hoặc derived table |
| Dimension | Trường phân loại, khóa, ngày hoặc giá trị ở cấp bản ghi |
| Measure | Phép tổng hợp như SUM, COUNT, COUNT DISTINCT hoặc tỷ lệ |
| Explore | Điểm bắt đầu để người dùng truy vấn một view và các view được join |
| Join | Quy tắc kết hợp dữ liệu giữa các view |
| Model | Cấu hình connection, include và các Explore được cung cấp cho người dùng |

Một KPI nên được định nghĩa ở nơi phù hợp trong semantic model thay vì được viết lại bằng công thức riêng trong từng dashboard. Khi nhiều báo cáo sử dụng cùng một measure, chúng có thể chia sẻ cùng công thức, định dạng và mô tả.

Tuy nhiên, tái sử dụng chỉ đúng khi các báo cáo thực sự dùng cùng một định nghĩa nghiệp vụ, cùng grain và cùng quy tắc lọc. Không ép hai chỉ tiêu khác nghĩa vào một measure chỉ vì tên của chúng giống nhau.

## 3. Xây dựng hợp đồng định nghĩa chỉ số

Trước khi viết LookML, hãy thống nhất một hợp đồng KPI. Hợp đồng mô tả chính xác chỉ tiêu có nghĩa gì và được tính trên phạm vi nào.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tên chuẩn | Tên kỹ thuật và tên hiển thị là gì? | net_revenue / Doanh thu thuần |
| Ý nghĩa | Chỉ tiêu đo điều gì? | Doanh thu sau chiết khấu và hàng trả lại |
| Công thức | Tử số, mẫu số và quy tắc ra sao? | Gross - Discount - Return |
| Grain | Một dòng nguồn đại diện cho gì? | Một đơn hàng |
| Phạm vi | Trạng thái nào được tính? | Theo tập đơn được đưa vào Explore; fixture không có đơn hủy |
| Thời gian | Dùng ngày nào? | Ngày ghi nhận doanh thu |
| Đơn vị | VND, USD, đơn hàng hay phần trăm? | VND |
| NULL/zero | Dữ liệu thiếu và mẫu số 0 xử lý thế nào? | Không tự thay NULL bằng 0 |
| Chủ sở hữu | Ai phê duyệt định nghĩa? | Finance |
| Kiểm thử | Đối soát với nguồn nào? | Sổ doanh thu đã chốt |

Hợp đồng giúp nhóm dữ liệu và chủ sở hữu nghiệp vụ cùng hiểu một KPI. LookML lưu công thức và metadata kỹ thuật; tài liệu nghiệp vụ hoặc catalog của tổ chức có thể lưu thêm người phê duyệt, ngày hiệu lực và lịch sử quyết định.

### 3.1. Phân biệt tên trường và ý nghĩa chỉ tiêu

Tên kỹ thuật nên ổn định, dễ đọc và dùng snake_case. Label là tên thân thiện cho người dùng; description giải thích ý nghĩa, phạm vi và cách diễn giải.

Ví dụ:

- Tên kỹ thuật: net_revenue.
- Label: Doanh thu thuần.
- Description: Tổng doanh thu sau chiết khấu và hàng trả lại, tính theo ngày ghi nhận, đơn vị VND.

Nếu công thức thay đổi về mặt nghiệp vụ, không được giả định rằng giữ nguyên tên trường sẽ làm thay đổi đó trở nên vô hại. Một thay đổi ngữ nghĩa có thể ảnh hưởng đến mọi báo cáo đang sử dụng measure đó.

## 4. Bộ dữ liệu ví dụ và định nghĩa KPI

Giả sử bảng analytics.orders có một dòng cho mỗi đơn hàng, gồm:

| Trường | Ý nghĩa |
|---|---|
| order_id | Khóa đơn hàng, duy nhất |
| created_at | Thời điểm tạo đơn |
| status | Trạng thái đơn |
| gross_amount | Giá trị trước chiết khấu và trả hàng |
| discount_amount | Chiết khấu |
| return_amount | Giá trị hàng trả lại |

Trong ví dụ, tất cả số tiền là VND; gross_amount, discount_amount và return_amount được lưu ở cùng đơn vị tiền tệ. Fixture chỉ gồm các đơn hợp lệ, không có đơn hủy; quy tắc minh họa định nghĩa:

\[
\text{Net Revenue} =
\text{Gross Amount} -
\text{Discount Amount} -
\text{Return Amount}
\]

Định nghĩa này chỉ dùng cho bài thực hành. Trong dự án thật, Finance cần xác nhận thuế, phí vận chuyển, thời điểm ghi nhận hàng trả lại, đơn hủy, đơn hoàn tiền và quy tắc tỷ giá trước khi công bố KPI.

Dữ liệu minh họa:

| Order ID | Gross | Discount | Return | Net Revenue |
|---|---:|---:|---:|---:|
| O001 | 1.000.000 | 100.000 | 0 | 900.000 |
| O002 | 500.000 | 50.000 | 50.000 | 400.000 |
| O003 | 2.000.000 | 200.000 | 100.000 | 1.700.000 |
| **Tổng** | **3.500.000** | **350.000** | **150.000** | **3.000.000** |

Các chỉ số dùng chung:

- Net Revenue = 3.000.000 VND.
- Order Count = 3 đơn.
- Average Order Value (AOV) = 3.000.000 / 3 = 1.000.000 VND/đơn.

Fixture có giá trị tiền đầy đủ. Với dữ liệu thật, nếu một trong các trường gross, discount hoặc return là NULL, cần thống nhất NULL có nghĩa là chưa biết hay tương đương 0 trước khi viết công thức. Không tự thêm COALESCE chỉ để làm cho measure luôn có số.

## 5. Định nghĩa dimension và measure trong một view dùng chung

Tạo view orders trong file LookML view của dự án:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
    description: "Khóa duy nhất của một đơn hàng."
  }

  dimension_group: created_at {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.created_at ;;
    description: "Thời điểm tạo đơn hàng."
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
    description: "Trạng thái đơn hàng từ hệ thống nguồn."
  }

  measure: order_count {
    label: "Số đơn hàng"
    type: count
    description: "Số đơn hàng ở grain một dòng mỗi đơn."
  }

  measure: gross_revenue {
    label: "Doanh thu trước điều chỉnh"
    type: sum
    sql: ${TABLE}.gross_amount ;;
    value_format: "#,##0"
    description: "Tổng giá trị trước chiết khấu và hàng trả lại, VND."
  }

  measure: net_revenue {
    label: "Doanh thu thuần"
    type: sum
    sql:
      ${TABLE}.gross_amount
      - ${TABLE}.discount_amount
      - ${TABLE}.return_amount ;;
    value_format: "#,##0"
    description:
      "Doanh thu sau chiết khấu và hàng trả lại, theo hợp đồng KPI, VND."
  }

  measure: average_order_value {
    label: "Giá trị đơn hàng trung bình"
    type: number
    sql: ${net_revenue} / NULLIF(${order_count}, 0) ;;
    value_format: "#,##0"
    description: "Doanh thu thuần chia số đơn hàng; VND trên mỗi đơn."
  }
}
~~~

Các điểm quan trọng:

- Khai báo order_id là primary_key vì view có một dòng mỗi đơn hàng.
- Dimension group tạo các trường thời gian như created_at_date, created_at_month và created_at_year để báo cáo dùng chung.
- Measure net_revenue chứa một công thức chuẩn; dashboard không phải tự trừ chiết khấu và hàng trả lại.
- AOV là tỷ số của hai measure tổng hợp. Không dùng AVG trên giá trị đơn hàng nếu mục tiêu là tổng doanh thu chia số đơn.
- NULLIF bảo vệ phép chia khi không có đơn hàng.

Nếu dữ liệu nguồn có nhiều dòng cho một đơn hàng, view trên không còn đúng grain. Cần mô hình hóa order và order_items riêng, khai báo primary key/relationship chính xác và tính AOV theo số đơn distinct; không dùng measure count của bảng dòng hàng để thay cho số đơn.

Measure net_revenue ở ví dụ này tính trên các dòng hiện diện trong Explore; fixture không có đơn hủy. Nếu KPI production phải loại một số trạng thái, hãy đưa quy tắc đó vào định nghĩa LookML hoặc phạm vi Explore theo hợp đồng KPI, ghi rõ cách xử lý NULL và kiểm thử riêng. Không để phạm vi trạng thái chỉ tồn tại trong suy nghĩ của tác giả dashboard.

## 6. Đưa view dùng chung vào model và Explore

Model xác định connection, file LookML được nạp và Explore mà người dùng có thể truy vấn. Ví dụ:

~~~lookml
connection: "warehouse_connection"

include: "/views/orders.view.lkml"

explore: orders {
  label: "Đơn hàng"
  description: "Phân tích doanh thu, số đơn và giá trị đơn hàng theo thời gian, trạng thái và các dimension được join."
}
~~~

Một model có thể include nhiều view và cung cấp nhiều Explore. Các báo cáo sử dụng Explore orders sẽ nhìn thấy cùng định nghĩa net_revenue, order_count và average_order_value.

### 6.1. Tái sử dụng giữa nhiều báo cáo

Ví dụ các nhóm báo cáo:

| Báo cáo | Dimension sử dụng | Measure dùng chung |
|---|---|---|
| Tổng quan điều hành | created_at_month, status | net_revenue, order_count, average_order_value |
| Hiệu suất khu vực | Region, created_at_month | net_revenue, order_count |
| Phân tích sản phẩm | Product, Category, created_at_month | net_revenue, order_count |
| Theo dõi đơn hàng | order_id, status, created_at_date | net_revenue, order_count |

Các báo cáo có thể chọn dimension khác nhau nhưng vẫn dùng cùng measure. Khi định nghĩa net_revenue được cập nhật sau review, tất cả nội dung sử dụng field này sẽ nhận logic mới sau khi thay đổi được deploy.

### 6.2. Dùng chung view giữa các model

Nếu hai model có cùng nguồn dữ liệu và cùng định nghĩa nghiệp vụ, có thể include cùng view file trong nhiều model. Mỗi model vẫn có thể cung cấp Explore, join và quyền truy cập khác nhau.

Không tái sử dụng máy móc nếu hai nguồn có grain, tên cột, đơn vị tiền hoặc quy tắc ghi nhận khác nhau. Khi khác biệt là có thật, tạo lớp chuyển đổi hoặc view riêng có tên rõ ràng, rồi ghi rõ định nghĩa KPI nào được chứng nhận cho từng phạm vi.

## 7. Tái sử dụng dimension, measure và nhóm trường

Không chỉ measure mới cần tái sử dụng. Dimension, dimension group, drill fields và nhóm hiển thị cũng giúp các báo cáo nhất quán.

### 7.1. Dimension dùng chung

Các dimension như order_id, status, created_at và customer_id nên được định nghĩa một lần trong view phù hợp. Báo cáo không nên tự viết cách chuẩn hóa status hoặc tách tháng từ timestamp theo những quy tắc khác nhau.

### 7.2. Dimension group cho thời gian

Dimension group giúp các báo cáo dùng chung các cấp ngày, tuần, tháng, quý và năm. Cần thống nhất:

- Múi giờ dùng để xác định ngày nghiệp vụ.
- Tuần bắt đầu vào thứ mấy.
- Fiscal year có trùng năm dương lịch hay không.
- Ngày dùng để ghi nhận KPI: ngày tạo đơn, giao hàng hay thanh toán.

Nếu mỗi báo cáo dùng một mốc thời gian khác nhau, so sánh theo tháng có thể không còn tương đương dù cùng chọn field có tên gần giống nhau.

### 7.3. Label, description và nhóm trường

Sử dụng label để hiển thị tên dễ hiểu và description để nêu công thức, grain, đơn vị, thời gian và giới hạn. Có thể dùng group_label để gom các trường theo chủ đề như Doanh thu, Đơn hàng hoặc Thời gian. Trường phụ trợ không dành cho người dùng cuối có thể được ẩn bằng hidden: yes nếu phù hợp.

Ẩn trường chỉ thay đổi khả năng khám phá trong giao diện; nó không nhất thiết loại dữ liệu khỏi model hoặc giảm dung lượng nguồn.

## 8. Join, grain và lỗi fanout

Tái sử dụng measure chỉ đáng tin khi quan hệ giữa các view đúng. Nếu join một bảng đơn hàng với nhiều dòng sản phẩm, một đơn hàng có thể xuất hiện nhiều lần sau join. Đây là hiện tượng fanout.

Ví dụ:

- orders: một dòng mỗi order_id.
- order_items: nhiều dòng mỗi order_id.
- Một đơn có ba sản phẩm sẽ tạo ba dòng kết hợp khi join.

Nếu cộng trực tiếp một giá trị ở cấp đơn hàng sau join mà không xử lý fanout đúng, doanh thu đơn hàng có thể bị nhân ba lần.

### 8.1. Khai báo primary key và relationship

Ví dụ view order_items:

~~~lookml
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

  measure: item_net_revenue {
    label: "Doanh thu thuần dòng hàng"
    type: sum
    sql: ${TABLE}.net_amount ;;
    value_format: "#,##0"
  }
}
~~~

Đây là phần cấu hình join bổ sung vào Explore orders đã khai báo ở mục 6. Hãy gộp join block vào định nghĩa Explore hiện có (hoặc dùng refinement có chủ đích theo cấu trúc dự án); không tạo hai Explore trùng tên trong cùng model.

~~~lookml
explore: orders {
  join: order_items {
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
~~~

Trên các dialect hỗ trợ, Looker có thể dùng symmetric aggregates để xử lý một số trường hợp fanout khi primary key và relationship được khai báo chính xác. Cơ chế này không thay thế việc hiểu grain. Phải kiểm tra khóa thực sự duy nhất, quan hệ thực tế và SQL sinh ra; khai báo sai relationship có thể làm kết quả sai hoặc ngăn Looker bảo vệ phép tổng hợp như mong đợi.

### 8.2. Định nghĩa AOV khi nguồn ở grain dòng sản phẩm

Trong mô hình có order_items, thay measure order_count ở view orders bằng biến thể đếm distinct ở cấp order. Đây là cấu hình thay thế cho trường hợp Explore có join dòng hàng; không khai báo hai measure order_count trùng tên trong cùng view.

~~~lookml
measure: order_count {
  type: count_distinct
  sql: ${order_id} ;;
}

measure: average_order_value {
  label: "Giá trị đơn hàng trung bình"
  type: number
  sql: ${order_items.item_net_revenue} / NULLIF(${order_count}, 0) ;;
  value_format: "#,##0"
}
~~~

Trong ví dụ này, order_count nằm trong view orders và item_net_revenue nằm trong view order_items được join vào Explore orders. Đặt các measure đúng trong view tương ứng và dùng tham chiếu liên view đầy đủ. Trước khi phát hành, đối soát AOV với truy vấn độc lập ở grain đơn hàng. Không dùng type: average trên net_amount dòng hàng để thay cho AOV nếu đơn hàng có số dòng sản phẩm khác nhau.

## 9. Tổ chức file và tái sử dụng có kiểm soát

Một cấu trúc dự án đơn giản có thể gồm:

~~~text
lookml_project/
  models/
    sales.model.lkml
    operations.model.lkml
  views/
    orders.view.lkml
    order_items.view.lkml
    customers.view.lkml
    products.view.lkml
  dashboards/
    sales_overview.dashboard.lookml
    order_operations.dashboard.lookml
~~~

Model include các view cần thiết. Nhiều model có thể dùng chung view khi định nghĩa và nguồn dữ liệu tương thích.

### 9.1. Khi nào dùng extends hoặc refinement?

LookML hỗ trợ mở rộng view/Explore và refinement để bổ sung hoặc điều chỉnh đối tượng đã định nghĩa. Dùng chúng khi có lý do rõ:

- Một view cơ sở có các dimension chung và view chuyên biệt cần bổ sung trường.
- Một model cần thêm label, description hoặc trường theo phạm vi riêng.
- Một dự án cần mở rộng Explore mà vẫn giữ định nghĩa gốc có thể kiểm soát.

Không dùng extends/refinement để che giấu các KPI có định nghĩa khác nhau dưới cùng một tên. Nếu công thức thực sự khác, đặt tên rõ ràng và mô tả khác biệt. Sau khi áp dụng, kiểm tra thứ tự include, đối tượng cuối cùng sau refinement và Explore được người dùng truy cập.

### 9.2. Tránh nhân bản logic

Nếu cùng một công thức xuất hiện trong nhiều file, hãy xem xét chuyển phần logic chuẩn vào view dùng chung. Tuy nhiên, không gom mọi logic vào một view quá lớn. Chia theo grain và thực thể nghiệp vụ: orders, order_items, customers, products, payments.

Một metric nên có một nơi sở hữu rõ ràng. Nếu một nhóm khác cần biến thể, tạo biến thể có tên, mô tả và chủ sở hữu thay vì sao chép rồi sửa công thức âm thầm.

## 10. Quy ước đặt tên và tài liệu hóa KPI

Quy ước nhất quán giúp người dùng tìm trường và người phát triển đánh giá tác động:

| Thành phần | Quy ước gợi ý |
|---|---|
| Tên dimension/measure | snake_case, ngắn và có nghĩa |
| Label | Tên nghiệp vụ dễ đọc, dùng tiếng Việt nhất quán |
| Description | Ý nghĩa, công thức, grain, đơn vị, phạm vi và giới hạn |
| Measure tiền tệ | Nêu rõ gross/net và đơn vị tiền |
| Tỷ lệ | Nêu rõ tử số, mẫu số và cách xử lý mẫu số 0 |
| Thời gian | Nêu rõ ngày nghiệp vụ và múi giờ |
| Trường phụ trợ | Nhóm rõ hoặc hidden nếu không dành cho người dùng |

Ví dụ description tốt:

“Doanh thu thuần = tổng giá trị trước điều chỉnh trừ chiết khấu và hàng trả lại. Tính theo ngày ghi nhận doanh thu, đơn vị VND. Không bao gồm đơn hủy. Chủ sở hữu định nghĩa: Finance.”

Description không thay thế kiểm thử nhưng giúp người dùng biết đang chọn chỉ tiêu nào và tránh hiểu sai label ngắn.

## 11. Git và môi trường phát triển

Looker hỗ trợ quản lý dự án LookML bằng Git. Thay đổi nên được phát triển trong nhánh riêng, review rồi mới deploy lên production.

Quy trình cơ bản:

1. Bật Development Mode.
2. Tạo branch cho yêu cầu thay đổi, ví dụ feature/net-revenue-definition.
3. Sửa view/model liên quan.
4. Chạy LookML validation và kiểm tra SQL.
5. Kiểm thử Explore, Looks và dashboard bị ảnh hưởng.
6. Commit thay đổi với thông điệp nêu rõ metric và ticket.
7. Tạo pull request hoặc thực hiện review theo quy trình Git của tổ chức.
8. Sau khi được duyệt, merge và deploy phiên bản đã kiểm thử sang production.
9. Theo dõi số liệu và lỗi nội dung sau triển khai.

Không sửa trực tiếp production khi thay đổi chưa được review. Không commit thông tin xác thực, mật khẩu hoặc dữ liệu nhạy cảm vào repository.

### 11.1. Nội dung commit nên thể hiện điều gì?

Ví dụ thông điệp commit:

~~~text
feat(metrics): add approved net revenue definition

- Centralize net_revenue in orders view
- Add business description and VND format
- Add average_order_value measure
- Validate order-level totals against finance sample
~~~

Một commit nên có phạm vi đủ nhỏ để reviewer hiểu được thay đổi, kiểm tra và rollback khi cần.

## 12. Phân loại thay đổi và mức độ ảnh hưởng

Không phải mọi thay đổi LookML đều có cùng rủi ro.

| Loại thay đổi | Ví dụ | Rủi ro |
|---|---|---|
| Bổ sung tương thích | Thêm dimension mới hoặc measure mới | Thấp hơn, nhưng vẫn cần kiểm tra quyền và hiệu năng |
| Cải thiện tài liệu | Sửa description hoặc label không đổi ý nghĩa | Thường thấp |
| Thay đổi trình bày | Đổi group_label hoặc format | Có thể ảnh hưởng cách đọc và export |
| Thay đổi công thức | Net revenue bắt đầu trừ thêm một loại phí | Cao, kết quả các báo cáo thay đổi |
| Đổi grain/primary key | Từ một dòng/đơn sang một dòng/dòng hàng | Rất cao, có thể ảnh hưởng join và count |
| Đổi relationship | one_to_many thành many_to_one | Rất cao, có thể thay đổi fanout và tổng |
| Đổi tên/xóa field | Xóa net_revenue hoặc đổi tên field | Phá vỡ Looks, dashboard và truy vấn phụ thuộc |
| Đổi connection/source | Chuyển sang bảng hoặc warehouse khác | Cao, cần đối soát dữ liệu và quyền |

Một thay đổi công thức có thể là breaking change về mặt nghiệp vụ ngay cả khi tên field và kiểu dữ liệu không đổi. Hãy đánh giá theo tác động đến kết quả và quyết định, không chỉ theo việc LookML có compile hay không.

## 13. Quy trình quản lý thay đổi KPI

Khi có yêu cầu thay đổi định nghĩa KPI, đi theo các bước:

### Bước 1 — Ghi nhận yêu cầu

Ghi người yêu cầu, lý do, metric hiện tại, metric mong muốn, thời điểm hiệu lực và báo cáo chịu ảnh hưởng. Yêu cầu phải được chủ sở hữu nghiệp vụ xác nhận.

### Bước 2 — Phân tích tác động

Tìm các Explore, Looks, dashboards, alerts hoặc quy trình export sử dụng field. Kiểm tra join, filter, time dimension, quyền truy cập và các measure phụ thuộc.

### Bước 3 — Chọn chiến lược tương thích

- Nếu chỉ bổ sung khả năng mới, thêm field mới và giữ field cũ.
- Nếu định nghĩa nghiệp vụ thay đổi, xác định có cần metric mới trong giai đoạn chuyển tiếp hay không.
- Nếu đổi tên/xóa field, lập danh sách consumer cần di chuyển và thời hạn.
- Nếu đổi grain hoặc relationship, kiểm thử toàn bộ các phép tổng hợp liên quan.

### Bước 4 — Thực hiện trong branch

Sửa LookML, description, label và test liên quan. Giữ thay đổi tập trung, không gộp refactor không liên quan vào cùng pull request.

### Bước 5 — Validate và review

Chạy LookML Validator, kiểm tra SQL sinh ra, đối soát với dữ liệu chuẩn và để reviewer nghiệp vụ xác nhận ý nghĩa chỉ tiêu.

### Bước 6 — Deploy và theo dõi

Merge/deploy theo quy trình. Kiểm tra dashboard quan trọng, số liệu sau deploy, query errors và phản hồi người dùng.

### Bước 7 — Ngừng hỗ trợ field cũ có kế hoạch

Thông báo thời điểm ngừng dùng, cập nhật nội dung phụ thuộc, kiểm tra Content Validator và chỉ xóa field sau khi không còn consumer cần thiết.

~~~mermaid
flowchart TD
    A["Yêu cầu đổi KPI"] --> B["Owner xác nhận hợp đồng mới"]
    B --> C["Phân tích consumer và rủi ro"]
    C --> D["Tạo branch, sửa LookML"]
    D --> E["Validate LookML và SQL"]
    E --> F["Đối soát số liệu và regression test"]
    F --> G{"Owner và reviewer phê duyệt?"}
    G -->|"Chưa"| D
    G -->|"Có"| H["Merge và deploy"]
    H --> I["Theo dõi, ghi release note"]
~~~

## 14. Ví dụ quản lý thay đổi định nghĩa Doanh thu thuần

Giả sử định nghĩa ban đầu là:

\[
\text{Net Revenue v1} =
\text{Gross} - \text{Discount} - \text{Return}
\]

Sau khi rà soát, Finance yêu cầu loại các đơn đã hủy khỏi doanh thu và dùng ngày ghi nhận kế toán thay cho ngày tạo đơn. Đây là thay đổi ngữ nghĩa và thời gian, không phải chỉ sửa nhãn.

### 14.1. Phân tích trước khi sửa

Kiểm tra:

- Đơn hủy được mã hóa bằng status nào?
- Có đơn hủy một phần hay chỉ hủy toàn bộ?
- Return được ghi nhận theo ngày đơn hàng hay ngày phát sinh trả hàng?
- Báo cáo lịch sử có cần giữ định nghĩa v1 để so sánh không?
- Dashboard nào đang dùng created_at_month?
- Người dùng có cần so sánh v1 và v2 trong giai đoạn chuyển tiếp?

### 14.2. Tạo trường mới trong giai đoạn chuyển tiếp

Ví dụ minh họa nếu bảng có cột accounting_date và status:

~~~lookml
dimension_group: accounting_date {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.accounting_date ;;
  description: "Ngày ghi nhận kế toán đã được Finance phê duyệt."
}

measure: net_revenue_excluding_cancelled {
  label: "Doanh thu thuần (không gồm đơn hủy)"
  type: sum
  sql:
    CASE
      WHEN ${TABLE}.status <> 'cancelled'
      THEN ${TABLE}.gross_amount
        - ${TABLE}.discount_amount
        - ${TABLE}.return_amount
      ELSE 0
    END ;;
  value_format: "#,##0"
  description:
    "Định nghĩa mới: loại đơn hủy và dùng accounting_date cho phân tích thời gian. Chỉ phát hành sau khi Finance xác nhận."
}
~~~

Đoạn code chỉ minh họa cách tách một định nghĩa mới. Phải xác nhận giá trị status thực tế, cách xử lý NULL, hủy một phần và thời điểm ghi nhận return. Nếu status có thể NULL, biểu thức điều kiện phải xử lý theo chính sách đã thống nhất; không mặc định NULL tương đương đơn hợp lệ.

Trong thời gian chuyển đổi, có thể giữ net_revenue cũ và thêm net_revenue_excluding_cancelled. Cập nhật các dashboard theo lịch di chuyển. Khi tất cả consumer đã chuyển và chủ sở hữu phê duyệt, mới lên kế hoạch ngừng field cũ.

### 14.3. Không thay đổi âm thầm

Nếu thay SQL của net_revenue hiện tại nhưng giữ nguyên tên, mọi báo cáo đang dùng field có thể đổi kết quả ngay sau deploy. Vì vậy:

- Ghi rõ ngày hiệu lực.
- Thông báo consumer bị ảnh hưởng.
- So sánh v1/v2 theo cùng kỳ và cùng bộ lọc.
- Cập nhật mô tả và tài liệu KPI.
- Giữ phương án rollback hoặc field chuyển tiếp theo chính sách dự án.

## 15. Kiểm thử LookML và nội dung phụ thuộc

Một thay đổi có thể hợp lệ về cú pháp nhưng vẫn sai về dữ liệu. Cần kiểm tra nhiều lớp:

| Lớp kiểm tra | Công cụ/cách làm | Điều cần xác nhận |
|---|---|---|
| Cú pháp LookML | LookML Validator | Không có lỗi cú pháp hoặc tham chiếu |
| SQL | SQL Runner hoặc truy vấn Explore | SQL sinh ra đúng, không có lỗi nguồn |
| Số liệu | Đối soát với truy vấn warehouse hoặc báo cáo chuẩn | Tổng, distinct count và tỷ lệ đúng |
| Grain/join | Kiểm tra primary key, relationship và fanout | Không nhân bản hoặc mất bản ghi |
| Nội dung phụ thuộc | Content Validator | Looks/dashboards không còn tham chiếu field bị đổi/xóa |
| Quyền truy cập | Kiểm tra role, model set, access filter | Người dùng chỉ xem được dữ liệu được phép |
| Hiệu năng | So thời gian truy vấn trước/sau | Không có hồi quy nghiêm trọng |
| Nghiệp vụ | Chủ sở hữu KPI review | Định nghĩa đúng chính sách đã phê duyệt |

Content Validator giúp tìm nội dung có thể bị ảnh hưởng khi field hoặc Explore thay đổi. Nó không chứng minh công thức nghiệp vụ đúng; vẫn cần đối soát dữ liệu.

### 15.1. Ma trận kiểm thử cho bộ KPI ví dụ

| Test | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| T01 — Net revenue | Tổng 3 đơn mẫu | 3.000.000 VND |
| T02 — Order count | Đếm order_id duy nhất | 3 đơn |
| T03 — AOV | Net revenue / order count | 1.000.000 VND/đơn |
| T04 — Time grouping | Nhóm theo created_at_month hoặc accounting_date theo metric | Đúng mốc thời gian của KPI |
| T05 — Status | Lọc từng trạng thái | Đúng phạm vi đơn được tính |
| T06 — Join fanout | Join order_items | Order count và net revenue không bị nhân dòng |
| T07 — Zero denominator | Explore không có đơn | AOV trả NULL/không xác định theo định nghĩa |
| T08 — NULL amount | Có giá trị tiền bị thiếu | Được xử lý theo chính sách, không tự đổi thành 0 |
| T09 — Consumer regression | Mở dashboard/Look đang dùng measure | Không lỗi field, số liệu đúng kỳ vọng |
| T10 — Access | Kiểm tra người dùng theo vai trò | Quyền và access filter giữ nguyên |
| T11 — Performance | Chạy truy vấn đại diện trước/sau | Thời gian và SQL được xem xét |
| T12 — Rollback | Thử quy trình quay lại branch/deploy trước | Có thể khôi phục nếu phát hiện lỗi |

## 16. Bàn giao và ghi nhận thay đổi

Mỗi lần thay đổi metric nên có bản ghi ngắn:

| Trường | Ví dụ |
|---|---|
| Metric | net_revenue |
| Phiên bản định nghĩa | v1 → v2 |
| Lý do | Bổ sung quy tắc loại đơn hủy |
| Owner | Finance |
| Người thực hiện | Analytics Engineering |
| Ngày hiệu lực | Ngày được phê duyệt |
| Consumer bị ảnh hưởng | Sales Overview, Region Performance |
| Thay đổi kỹ thuật | LookML view, Explore, time dimension |
| Kiểm thử | LookML validation, SQL, KPI reconciliation, Content Validator |
| Kế hoạch di chuyển | Consumer chuyển sang field mới |
| Rollback | Khôi phục commit/deploy trước |

Release note nên nói rõ kết quả nào thay đổi và người dùng cần làm gì. Không chỉ ghi “cập nhật LookML” vì người dùng báo cáo cần hiểu tác động nghiệp vụ.

## 17. Bài tập thực hành

Một nhóm có ba báo cáo cùng hiển thị doanh thu thuần, số đơn và AOV. Hiện tại:

- Báo cáo A trừ chiết khấu nhưng không trừ hàng trả lại.
- Báo cáo B trừ cả chiết khấu và hàng trả lại.
- Báo cáo C tính AOV bằng AVG trên từng dòng sản phẩm.
- Nguồn orders có một dòng mỗi đơn; nguồn order_items có nhiều dòng cho mỗi đơn.
- Finance phê duyệt định nghĩa doanh thu thuần là Gross - Discount - Return và AOV = Net Revenue / số đơn duy nhất.

**Yêu cầu:**

1. Viết hợp đồng KPI cho net_revenue, order_count và average_order_value.
2. Chọn view nào nên sở hữu định nghĩa dùng chung.
3. Viết LookML measure cho ba KPI trên ở grain đơn hàng.
4. Giải thích vì sao AVG trên từng dòng sản phẩm không phải AOV.
5. Mô tả join orders với order_items và các thông tin cần kiểm tra để tránh fanout.
6. Lập quy trình Git từ branch đến deploy.
7. Phân loại thay đổi thêm measure, đổi công thức và xóa field.
8. Lập danh sách kiểm thử và nội dung cần xác nhận với Finance.
9. Đề xuất cách chuyển ba báo cáo từ công thức riêng sang metric chuẩn.
10. Viết release note nêu rõ consumer bị ảnh hưởng và ngày hiệu lực.

### Đáp án tự đối chiếu

| Hạng mục | Phương án hợp lý |
|---|---|
| Net Revenue | Một measure chuẩn trong orders view: SUM(Gross - Discount - Return), theo grain được xác nhận |
| Order Count | COUNT ở view một dòng mỗi đơn; nếu truy vấn qua join, xác nhận primary key và relationship |
| AOV | Net Revenue / Order Count, dùng measure type number và NULLIF mẫu số 0 |
| Grain | Orders là một dòng/đơn; order_items là nhiều dòng/đơn |
| Fanout | Khai báo primary key ở cả view, relationship one_to_many đúng và đối soát SQL/Explore |
| Tái sử dụng | Ba báo cáo cùng dùng field từ một Explore/semantic definition thay vì tự viết công thức |
| Git | Development Mode → branch → validate → review → merge → deploy → monitor |
| Breaking change | Đổi công thức, grain, relationship hoặc xóa/đổi tên field có consumer |
| Kiểm thử | Net revenue, distinct orders, AOV, filter, thời gian, join, NULL/zero, quyền và dashboard |
| Chuyển đổi | Thống nhất ngày hiệu lực, thông báo owner, cập nhật consumer, kiểm tra Content Validator và giữ phương án rollback |

## 18. Checklist và ghi nhớ

- [ ] Mỗi KPI có hợp đồng gồm ý nghĩa, công thức, grain, đơn vị, thời gian và owner.
- [ ] Measure chuẩn được định nghĩa trong LookML view phù hợp.
- [ ] Model include đúng view và Explore được đặt tên rõ ràng.
- [ ] Các báo cáo sử dụng cùng field chuẩn thay vì sao chép công thức.
- [ ] Dimension group và ngày nghiệp vụ được thống nhất.
- [ ] Primary key và relationship phản ánh đúng grain nguồn.
- [ ] Đã kiểm tra fanout khi join one-to-many.
- [ ] Label và description giải thích đúng ý nghĩa KPI.
- [ ] Thay đổi được thực hiện trong branch và review trước deploy.
- [ ] Đã phân loại thay đổi tương thích và breaking change.
- [ ] Công thức KPI thay đổi có owner phê duyệt và ngày hiệu lực.
- [ ] LookML Validator, SQL, số liệu và Content Validator đã được kiểm tra.
- [ ] Dashboard/Looks phụ thuộc đã được regression test.
- [ ] Có release note, kế hoạch di chuyển và phương án rollback.

LookML giúp nhiều báo cáo dùng chung định nghĩa dimension, measure và quan hệ trong semantic layer. Muốn tái sử dụng đúng, hãy bắt đầu bằng hợp đồng KPI và grain, định nghĩa measure ở view dùng chung, đưa view vào Explore và kiểm tra join/fanout. Quản lý thay đổi qua Git, review, validation, đối soát nghiệp vụ và Content Validator. Thay đổi công thức, grain, relationship hoặc field có consumer phải được xem là thay đổi có tác động; cần thông báo, kế hoạch di chuyển và rollback trước khi deploy.
