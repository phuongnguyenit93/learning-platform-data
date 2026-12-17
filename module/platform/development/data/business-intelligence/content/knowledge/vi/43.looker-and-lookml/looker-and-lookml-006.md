# Định nghĩa measure đếm đơn, tổng doanh thu và tỷ lệ chuyển đổi

## Mục tiêu bài học

Looker dùng LookML để mô hình hóa dữ liệu và định nghĩa các measure dùng chung cho Explore, dashboard và báo cáo. Một measure được định nghĩa đúng phải có grain rõ ràng, quy tắc nghiệp vụ được thống nhất và cách tổng hợp không làm đếm trùng dữ liệu.

Ba chỉ tiêu thường gặp trong phân tích kinh doanh là số đơn hàng, tổng doanh thu và tỷ lệ chuyển đổi. Nghe có vẻ đơn giản, nhưng mỗi chỉ tiêu có thể sai nếu dữ liệu có nhiều dòng cho một đơn, doanh thu gồm đơn hủy hoặc tỷ lệ chuyển đổi dùng sai mẫu số.

Bài học này hướng dẫn **định nghĩa measure đếm đơn, tổng doanh thu và tỷ lệ chuyển đổi** bằng LookML. Ví dụ dùng hai bảng có grain riêng: bảng Orders có một dòng cho mỗi đơn hàng và bảng Sessions có một dòng cho mỗi phiên truy cập đủ điều kiện. Hai Explore được tách riêng để tránh join làm nhân bản doanh thu hoặc số phiên.

Sau bài học, bạn có thể:

- Phân biệt dimension và measure trong LookML.
- Xác định grain và khóa chính của bảng trước khi định nghĩa measure.
- Dùng type count_distinct để đếm đơn hàng phân biệt.
- Dùng type sum để tính doanh thu từ trường tiền ở đúng grain.
- Áp dụng filter trong measure để loại đơn không đủ điều kiện ghi nhận doanh thu.
- Định nghĩa số phiên đủ điều kiện và số phiên có chuyển đổi.
- Tính conversion rate với NULLIF để tránh chia cho 0.
- Phân biệt tỷ lệ phiên chuyển đổi với số đơn trên số phiên.
- Nhận diện fanout khi join bảng Orders với bảng Order Items hoặc Sessions.
- Kiểm tra kết quả measure bằng dữ liệu mẫu và đối soát với nguồn.
- Tổ chức Explore, format, mô tả và quy trình kiểm thử LookML.

Bài thuộc chương **Looker và LookML** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Quy ước dữ liệu minh họa:** Bảng Orders có đúng một dòng cho mỗi Order ID. Trường net_revenue_amount là doanh thu thuần đã được tính ở cấp đơn theo chính sách kế toán mẫu và chỉ những đơn đủ điều kiện mới được cộng. Bảng Sessions có đúng một dòng cho mỗi Session ID; is_qualified_session xác định phiên được đưa vào mẫu số, còn is_converted cho biết phiên có ít nhất một chuyển đổi đủ điều kiện. Đây là định nghĩa minh họa; doanh nghiệp phải phê duyệt quy tắc doanh thu và chuyển đổi trước khi đưa KPI vào production.

## 1. Dimension và measure trong LookML

### 1.1. Dimension

Dimension mô tả một thuộc tính hoặc một giá trị ở cấp dữ liệu, ví dụ Order ID, Order Status, Region, Order Created Date, Session ID và Is Converted.

Dimension có thể được dùng để lọc, nhóm, chia nhỏ hoặc làm khóa nhận diện bản ghi.

### 1.2. Measure

Measure là phép tổng hợp trên dữ liệu, ví dụ số đơn hàng, số đơn hoàn tất, tổng doanh thu, số phiên truy cập, số phiên chuyển đổi và tỷ lệ chuyển đổi.

Looker tạo SQL dựa trên dimensions và measures người dùng chọn trong Explore. Vì vậy measure cần được định nghĩa theo grain và phép tổng hợp đúng.

### 1.3. Vì sao phải xác định grain trước?

Giả sử bảng Orders có một dòng mỗi đơn. COUNT(Order ID) có thể đếm số dòng đơn hàng nếu dữ liệu thực sự duy nhất theo Order ID.

Nhưng nếu bảng có một dòng mỗi sản phẩm trong đơn, một Order ID có thể xuất hiện nhiều lần. COUNT(Order ID) khi đó đếm dòng hàng, không phải số đơn.

Tương tự, nếu doanh thu cấp đơn bị lặp trên từng dòng sản phẩm sau khi join, SUM(order_revenue) có thể nhân doanh thu theo số dòng hàng.

Trước khi viết LookML, hãy xác nhận:

- Mỗi dòng bảng đại diện cho điều gì?
- Khóa chính là trường nào?
- Measure được tính ở cấp đơn, dòng hàng, khách hàng hay phiên?
- Join nào có thể làm một bản ghi xuất hiện nhiều lần?

## 2. Định nghĩa KPI trước khi viết LookML

### 2.1. Order Count

Định nghĩa trong bài:

**Order Count = số Order ID phân biệt trong phạm vi filter hiện tại.**

Mặc định measure này đếm tất cả đơn hàng có trong bảng Orders. Nếu cần số đơn hoàn tất, tạo measure riêng có filter status = completed.

Không gộp đơn hủy, đơn nháp hoặc đơn thử nghiệm vào KPI hoàn tất nếu quy tắc kinh doanh không cho phép.

### 2.2. Total Revenue

Định nghĩa trong bài:

**Total Revenue = tổng net_revenue_amount của các đơn đủ điều kiện ghi nhận doanh thu.**

Trong ví dụ, net_revenue_amount là số tiền ở cấp đơn hàng, đã được chuẩn hóa upstream. Trường is_revenue_eligible xác định đơn nào được đưa vào measure.

Cần thống nhất các thành phần trước khi tính:

- Doanh thu đã gồm hay chưa gồm thuế?
- Phí vận chuyển có được tính không?
- Đơn hủy có doanh thu bằng 0 hay bị loại?
- Đơn hoàn trả được trừ ở thời điểm nào?
- Chiết khấu được ghi nhận trước hay sau?
- Tiền tệ được quy đổi theo tỷ giá nào và ngày nào?

Không gọi một measure là Revenue nếu chưa định nghĩa rõ gross, net, tax, shipping, refund và currency.

### 2.3. Conversion Rate

Định nghĩa trong bài:

**Session Conversion Rate = số phiên đủ điều kiện có chuyển đổi / tổng số phiên đủ điều kiện.**

Một session được coi là converted nếu có ít nhất một chuyển đổi đủ điều kiện theo quy tắc nghiệp vụ. Cờ is_converted được xác định ở cấp Session ID trong tầng dữ liệu.

Đây là tỷ lệ phiên chuyển đổi. Nó khác với số đơn hàng chia số phiên, số khách hàng mua hàng chia số khách hàng truy cập hoặc số người dùng chuyển đổi chia số người dùng hoạt động.

Nếu một phiên có thể tạo nhiều đơn, số đơn chia số phiên có thể lớn hơn 100%. Khi đó chỉ tiêu phải được đặt tên là Orders per Session hoặc Orders per Qualified Session, không gọi nhầm là Session Conversion Rate.

## 3. Dữ liệu mẫu và kết quả cần đối soát

### 3.1. Bảng Orders

| Order ID | Status | Region | Net Revenue (triệu VND) | Eligible |
|---|---|---|---:|---|
| O1001 | completed | North | 1,20 | yes |
| O1002 | completed | South | 0,85 | yes |
| O1003 | completed | North | 2,40 | yes |
| O1004 | cancelled | South | 0,00 | no |
| O1005 | completed | East | 1,50 | yes |
| O1006 | refunded | North | -0,30 | yes |
| O1007 | pending | East | 0,00 | no |
| O1008 | completed | South | 1,80 | yes |

Theo quy tắc mẫu:

- Tổng số đơn: 8.
- Số đơn completed: 5.
- Doanh thu đủ điều kiện: 1,20 + 0,85 + 2,40 + 1,50 - 0,30 + 1,80 = 7,45 triệu VND.

O1006 là khoản điều chỉnh hoàn trả được ghi nhận vào net revenue theo chính sách minh họa. Nếu doanh nghiệp ghi nhận refund ở bảng giao dịch riêng, cần mô hình hóa khoản hoàn trả theo đúng grain và quy tắc kế toán thực tế.

### 3.2. Bảng Sessions

| Session ID | Qualified | Converted |
|---|---|---|
| S001 | yes | yes |
| S002 | yes | no |
| S003 | yes | yes |
| S004 | yes | no |
| S005 | yes | no |
| S006 | yes | yes |
| S007 | yes | no |
| S008 | yes | no |
| S009 | yes | no |
| S010 | yes | no |
| S011 | yes | yes |
| S012 | yes | no |
| S013 | yes | no |
| S014 | yes | no |
| S015 | yes | no |
| S016 | yes | no |
| S017 | no | no |
| S018 | no | no |
| S019 | no | no |
| S020 | no | no |

Có 20 phiên, trong đó 16 phiên đủ điều kiện và 4 phiên converted. Conversion Rate = 4 / 16 = 25%.

Các phiên không đủ điều kiện bị loại khỏi cả tử số lẫn mẫu số. Trong dữ liệu mẫu, is_converted = no cho các phiên không đủ điều kiện.

### 3.3. Bảng kết quả kiểm soát

| Measure | Kết quả |
|---|---:|
| Order Count | 8 |
| Completed Order Count | 5 |
| Total Revenue | 7,45 triệu VND |
| Qualified Session Count | 16 |
| Converted Session Count | 4 |
| Session Conversion Rate | 25,00% |

Các kết quả này là baseline để kiểm tra LookML sau khi tạo measures.

## 4. Tạo view orders trong LookML

### 4.1. Khai báo view và khóa đơn hàng

Tạo file view tương ứng với bảng Orders:

~~~lookml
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

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: is_revenue_eligible {
    type: yesno
    sql: ${TABLE}.is_revenue_eligible ;;
  }

  dimension: net_revenue_amount {
    type: number
    sql: ${TABLE}.net_revenue_amount ;;
    value_format_name: decimal_2
  }

  dimension_group: created_at {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.created_at ;;
  }
}
~~~

### 4.2. Khai báo khóa chính

primary_key: yes cho Order ID giúp Looker nhận diện khóa duy nhất của view. Chỉ khai báo primary key khi dữ liệu thực sự duy nhất và không NULL.

Nếu Order ID bị lặp trong bảng Orders, cần sửa grain hoặc dùng bảng tổng hợp cấp đơn. Đánh dấu một trường là primary key không tự loại bản ghi trùng.

### 4.3. Dimension tiền tệ

net_revenue_amount được khai báo là number để có thể dùng trong measure sum. Format số giúp hiển thị nhất quán, nhưng không tự quy đổi tiền tệ. Nếu dữ liệu có nhiều currency, cần chuẩn hóa hoặc tạo measure theo từng currency/tỷ giá được quản trị.

## 5. Định nghĩa measure đếm đơn

### 5.1. Order Count bằng count_distinct

Thêm vào view orders:

~~~lookml
measure: order_count {
  label: "Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  value_format_name: decimal_0
  description: "Số Order ID phân biệt trong phạm vi filter hiện tại."
}
~~~

count_distinct đếm số Order ID duy nhất. Đây là lựa chọn an toàn cho KPI số đơn khi Explore có thể kết hợp với view khác hoặc bảng chi tiết, miễn là mô hình join và khóa chính được khai báo đúng.

Nếu view được bảo đảm một dòng mỗi đơn và Explore không có join gây fanout, type: count cũng có thể phù hợp. Tuy nhiên, count_distinct diễn đạt trực tiếp định nghĩa số đơn phân biệt.

### 5.2. Completed Order Count

~~~lookml
measure: completed_order_count {
  label: "Completed Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
  value_format_name: decimal_0
  description: "Số đơn có trạng thái completed."
}
~~~

Filter trong measure được áp dụng khi Looker tạo SQL. Nó giúp định nghĩa một KPI có điều kiện mà người dùng không cần tự thêm filter mỗi lần.

### 5.3. Vì sao không chỉ dùng COUNT(*)

COUNT(*) đếm dòng ở mức query. Nếu một đơn xuất hiện nhiều lần do join với Order Items, số dòng có thể lớn hơn số đơn. Định nghĩa KPI bằng count_distinct(Order ID) tránh nhầm số dòng với số đơn phân biệt.

Dù vậy, count_distinct không giải quyết mọi vấn đề fanout. Measure sum vẫn có thể bị nhân bản nếu mô hình join không đúng hoặc dialect/Looker không thể áp dụng cơ chế symmetric aggregates phù hợp.

## 6. Định nghĩa measure tổng doanh thu

### 6.1. Total Revenue bằng sum

Thêm vào view orders:

~~~lookml
measure: total_revenue {
  label: "Total Revenue"
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [is_revenue_eligible: "yes"]
  value_format_name: decimal_2
  description: "Tổng doanh thu thuần của các đơn đủ điều kiện ghi nhận."
}
~~~

Measure này cộng net_revenue_amount cho các đơn có is_revenue_eligible = yes.

### 6.2. Vì sao revenue phải ở đúng grain?

Trong ví dụ, mỗi đơn có một dòng và net_revenue_amount là số tiền cấp đơn. Vì vậy SUM cộng mỗi đơn đúng một lần.

Nếu bảng nguồn là Order Items, một đơn có thể có nhiều dòng:

| Order ID | Line ID | Line Revenue |
|---|---|---:|
| O2001 | 1 | 100 |
| O2001 | 2 | 200 |
| O2002 | 1 | 150 |

Khi đó tổng doanh thu nên được tính từ Line Revenue ở grain dòng hàng, hoặc từ một bảng order-level đã tổng hợp. Không sum một trường order total lặp trên mỗi dòng sản phẩm.

### 6.3. Average Order Value với cùng phạm vi lọc

Nếu cần Average Order Value (AOV) của đơn completed, tử số và mẫu số phải dùng cùng phạm vi đơn hàng. Không chia doanh thu thuần gồm cả khoản refund của các đơn đủ điều kiện cho riêng số đơn completed.

Tạo Completed Revenue:

~~~lookml
measure: completed_revenue {
  label: "Completed Revenue"
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [status: "completed"]
  value_format_name: decimal_2
}
~~~

Sau đó AOV của đơn completed:

~~~lookml
measure: completed_order_aov {
  label: "Completed Order AOV"
  type: number
  sql: ${completed_revenue} / NULLIF(${completed_order_count}, 0) ;;
  value_format_name: decimal_2
}
~~~

Với dữ liệu mẫu, Completed Revenue = 1,20 + 0,85 + 2,40 + 1,50 + 1,80 = 7,75 triệu VND; Completed Order Count = 5; AOV = 1,55 triệu VND. Total Revenue theo quy tắc net eligible vẫn là 7,45 triệu VND do bao gồm khoản refund âm.

## 7. Tạo view sessions

### 7.1. Grain của Sessions

Bảng Sessions phải có một dòng cho mỗi Session ID. Các cờ is_qualified_session và is_converted được tính upstream theo quy tắc thống nhất.

Ví dụ:

~~~lookml
view: sessions {
  sql_table_name: analytics.sessions ;;

  dimension: session_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.session_id ;;
  }

  dimension: is_qualified_session {
    type: yesno
    sql: ${TABLE}.is_qualified_session ;;
  }

  dimension: is_converted {
    type: yesno
    sql: ${TABLE}.is_converted ;;
  }

  dimension_group: started_at {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.started_at ;;
  }
}
~~~

### 7.2. Vì sao cờ converted nên ở cấp session?

Một phiên có thể có nhiều event: page view, add to cart, checkout và purchase. Nếu đếm event purchase trực tiếp, một session có thể bị đếm nhiều lần.

Cờ is_converted ở cấp Session ID biểu thị phiên có ít nhất một chuyển đổi đủ điều kiện. Cờ này nên được tính ở warehouse hoặc view dữ liệu có grain một dòng mỗi session.

Nếu cần đo nhiều loại chuyển đổi, tạo các cờ hoặc event measure riêng như product_view, add_to_cart, checkout_started và purchase_completed. Đừng dùng một cờ chung cho mọi funnel stage.

## 8. Định nghĩa measures cho Sessions

### 8.1. Qualified Session Count

~~~lookml
measure: qualified_session_count {
  label: "Qualified Session Count"
  type: count_distinct
  sql: ${session_id} ;;
  filters: [is_qualified_session: "yes"]
  value_format_name: decimal_0
  description: "Số phiên đủ điều kiện đưa vào mẫu số conversion rate."
}
~~~

### 8.2. Converted Session Count

~~~lookml
measure: converted_session_count {
  label: "Converted Session Count"
  type: count_distinct
  sql: ${session_id} ;;
  filters: [is_qualified_session: "yes", is_converted: "yes"]
  value_format_name: decimal_0
  description: "Số phiên đủ điều kiện có ít nhất một chuyển đổi."
}
~~~

Cả hai measure đều lọc is_qualified_session = yes. Converted Session Count còn lọc is_converted = yes. Như vậy tử số là tập con của mẫu số.

### 8.3. Conversion Rate

~~~lookml
measure: session_conversion_rate {
  label: "Session Conversion Rate"
  type: number
  sql: 1.0 * ${converted_session_count}
       / NULLIF(${qualified_session_count}, 0) ;;
  value_format_name: percent_2
  description: "Converted qualified sessions chia cho qualified sessions."
}
~~~

Giải thích:

- converted_session_count là tử số.
- qualified_session_count là mẫu số.
- NULLIF(..., 0) trả NULL khi mẫu số bằng 0, tránh lỗi chia cho 0.
- 1.0 giúp biểu thức dùng phép chia số thực trong các SQL dialect có thể chia số nguyên.

Với dữ liệu mẫu: 4 / 16 = 0,25 = 25,00%.

### 8.4. Vì sao không chia Completed Order Count cho Session Count?

Nếu một session có thể tạo nhiều đơn, completed order count có thể lớn hơn converted session count. Khi đó:

- Converted sessions / qualified sessions là tỷ lệ phiên chuyển đổi, không vượt 100% nếu mỗi session chỉ được đếm một lần.
- Completed orders / qualified sessions là số đơn trên mỗi phiên đủ điều kiện; có thể vượt 100%.

Hai chỉ tiêu trả lời hai câu hỏi khác nhau. Hãy đặt tên và mô tả chính xác trong LookML.

## 9. Tổ chức model và Explore

### 9.1. Tách Explore theo grain

Để tránh join không cần thiết, có thể khai báo hai Explore độc lập:

~~~lookml
connection: "analytics_warehouse"

include: "/views/*.view.lkml"

explore: orders {
  label: "Orders"
}

explore: sessions {
  label: "Sessions"
}
~~~

Người dùng vào Explore Orders để xem số đơn và doanh thu. Người dùng vào Explore Sessions để xem số phiên và conversion rate.

### 9.2. Vì sao tách hai Explore?

Orders có grain Order ID. Sessions có grain Session ID. Nếu join hai bảng ở cấp raw mà không có quan hệ một-một, một đơn có thể ghép với nhiều phiên hoặc một phiên ghép với nhiều đơn.

Join đó có thể tạo fanout:

- Số đơn bị lặp.
- Doanh thu bị nhân lên.
- Số phiên bị nhân lên.
- Conversion rate sai nếu tử số và mẫu số bị tính trên tập dòng đã nhân bản.

Tách Explore giúp tránh tạo một phép join không cần thiết chỉ để đặt ba KPI cạnh nhau.

### 9.3. Khi nào cần kết hợp Orders và Sessions?

Nếu dashboard cần funnel theo Region, Campaign hoặc Date từ hai bảng, hãy tạo một mô hình dữ liệu có grain và quan hệ rõ:

- Bảng session-level đã có session conversion flag.
- Bảng order-level có order revenue.
- Khóa nối session_id trên Orders nếu mỗi order có session nguồn.
- Quan hệ một session có thể có nhiều order phải được khai báo đúng.
- Dùng primary_key và relationship chính xác.
- Kiểm tra symmetric aggregates và dialect hỗ trợ.
- Đối soát measure riêng trước và sau khi join.

Không khai báo relationship: one_to_one nếu một session có thể tạo nhiều đơn.

## 10. Fanout và symmetric aggregates

### 10.1. Fanout là gì?

Fanout xảy ra khi join làm một bản ghi ở bảng gốc xuất hiện nhiều lần trong kết quả. Ví dụ một đơn có ba dòng Order Items; khi join, trường order-level revenue có thể xuất hiện ba lần.

Nếu cộng trường đó bằng SUM thông thường, doanh thu có thể bị nhân ba.

### 10.2. Ví dụ

Orders:

| Order ID | Order Revenue |
|---|---:|
| O2001 | 300 |
| O2002 | 150 |

Order Items:

| Order ID | Line ID | Line Revenue |
|---|---|---:|
| O2001 | 1 | 100 |
| O2001 | 2 | 200 |
| O2002 | 1 | 150 |

Sau join, Order Revenue ở O2001 xuất hiện hai lần. SUM(Order Revenue) trên joined rows có thể thành 750 thay vì 450 nếu không có cơ chế bảo vệ fanout.

### 10.3. Vai trò symmetric aggregates

Looker có cơ chế symmetric aggregates để bảo vệ một số measure khỏi fanout khi:

- Primary key được khai báo đúng.
- Relationship trong Explore được khai báo đúng.
- Database dialect hỗ trợ.
- Cấu hình mô hình đáp ứng điều kiện của Looker.

Cơ chế này không thay thế việc hiểu grain. Nó không thể sửa một primary key khai báo sai hoặc một mô hình dữ liệu có quan hệ không đúng nghiệp vụ.

### 10.4. Cách an toàn

- Định nghĩa Order Count ở order grain bằng count_distinct.
- Định nghĩa revenue ở đúng grain của trường tiền.
- Không sum order total đã lặp trên bảng line item nếu chưa có symmetric aggregation hợp lệ.
- Tách Explore nếu không cần join.
- Dùng bảng tổng hợp order-level khi phù hợp.
- Đối soát số liệu với truy vấn nguồn độc lập.

## 11. Format, label và mô tả measure

### 11.1. Label

Label giúp người dùng hiểu KPI trong Explore. Nên dùng tên nghiệp vụ rõ ràng:

- Order Count.
- Completed Order Count.
- Total Revenue.
- Completed Revenue.
- Qualified Session Count.
- Converted Session Count.
- Session Conversion Rate.

Tránh các tên mơ hồ như Count 1, Revenue New hoặc Rate Final.

### 11.2. Value format

Một số format thường dùng:

- decimal_0 cho số lượng.
- decimal_2 cho tiền hoặc tỷ lệ thập phân.
- percent_2 cho conversion rate.
- Format tiền tệ cụ thể khi currency đã thống nhất.

Value format chỉ định cách hiển thị, không tự thay đổi đơn vị hoặc quy tắc tính toán. Nếu dữ liệu có nhiều currency, không dùng một ký hiệu tiền duy nhất khi chưa quy đổi.

### 11.3. Description

Description nên giải thích:

- Tử số/mẫu số.
- Trạng thái nào được tính.
- Grain của dữ liệu.
- Khoản nào bị loại.
- Đơn vị.
- Giới hạn hoặc giả định.

Ví dụ Session Conversion Rate phải nêu rõ đây là converted qualified sessions / qualified sessions, không phải completed orders / sessions.

## 12. Kiểm thử LookML và đối soát số liệu

### 12.1. Kiểm tra cú pháp và model

Trong Looker IDE:

1. Lưu file view và model.
2. Chạy LookML validation.
3. Kiểm tra lỗi cú pháp, field reference và include path.
4. Kiểm tra Explore xuất hiện đúng.
5. Kiểm tra primary key và relationship.
6. Chạy Explore với measure đơn lẻ trước.

Tên thao tác có thể thay đổi theo phiên bản và quyền của instance.

### 12.2. Kiểm tra Order Count

Trong Explore Orders:

- Chọn Order Count.
- Không thêm dimension trước tiên.
- Chạy query.
- Đối chiếu kết quả = 8.

Sau đó thêm Region và kiểm tra:

- North có 3 đơn.
- South có 3 đơn.
- East có 2 đơn.
- Tổng vẫn bằng 8.

### 12.3. Kiểm tra Total Revenue

Chọn Total Revenue:

- Không filter: 7,45 triệu VND.
- Filter Region = North: 1,20 + 2,40 - 0,30 = 3,30 triệu VND.
- Filter Region = South: 0,85 + 0 + 1,80 = 2,65 triệu VND.
- Filter Region = East: 1,50 + 0 = 1,50 triệu VND.

Tổng ba vùng: 3,30 + 2,65 + 1,50 = 7,45 triệu VND.

### 12.4. Kiểm tra Conversion Rate

Trong Explore Sessions:

- Qualified Session Count = 16.
- Converted Session Count = 4.
- Session Conversion Rate = 25,00%.

Thêm Region hoặc ngày nếu có dimension tương ứng và kiểm tra tử số vẫn là tập con của mẫu số.

### 12.5. Kiểm tra mẫu số bằng 0

Tạo hoặc lọc một phạm vi không có qualified sessions. Conversion Rate nên trả NULL thay vì lỗi chia cho 0 hoặc hiển thị một tỷ lệ giả.

Không thay NULL thành 0% nếu người dùng cần phân biệt “không có phiên đủ điều kiện” với “có phiên nhưng không có chuyển đổi”.

## 13. Thực hành với SQL kiểm soát

Để đối soát độc lập, có thể dùng truy vấn tương đương trên warehouse. Ví dụ SQL tổng quát:

~~~sql
SELECT
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT CASE
    WHEN status = 'completed' THEN order_id
  END) AS completed_order_count,
  SUM(CASE
    WHEN is_revenue_eligible = TRUE THEN net_revenue_amount
    ELSE 0
  END) AS total_revenue
FROM analytics.orders;
~~~

Conversion rate:

~~~sql
SELECT
  COUNT(DISTINCT CASE
    WHEN is_qualified_session = TRUE
     AND is_converted = TRUE
    THEN session_id
  END) * 1.0
  / NULLIF(COUNT(DISTINCT CASE
    WHEN is_qualified_session = TRUE
    THEN session_id
  END), 0) AS session_conversion_rate
FROM analytics.sessions;
~~~

Cú pháp boolean có thể khác theo database dialect. Điều chỉnh TRUE/FALSE hoặc kiểu dữ liệu tương ứng. Mục đích là đối chiếu cùng định nghĩa KPI, không sao chép nguyên văn SQL sang mọi hệ quản trị.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Dùng type count cho bảng nhiều dòng mỗi đơn

COUNT đếm dòng. Nếu bảng có nhiều order lines, số đếm lớn hơn số đơn. Dùng count_distinct(Order ID) hoặc tạo bảng order-level.

### 14.2. Sum doanh thu cấp đơn sau join line item

Order total có thể bị lặp trên mỗi dòng hàng. Xác định grain và dùng symmetric aggregates khi đủ điều kiện, hoặc tách Explore/bảng tổng hợp.

### 14.3. Dùng doanh thu không có quy tắc đủ điều kiện

Nếu đơn hủy, pending và refunded được xử lý tùy tiện, KPI không thể đối soát. Tạo cờ eligible hoặc filter có mô tả rõ.

### 14.4. Dùng COUNTD order làm tử số conversion rate

Nếu một session có nhiều đơn, order count không phải số session converted. Dùng cờ is_converted ở cấp session hoặc một bảng funnel có grain session.

### 14.5. Tử số và mẫu số khác phạm vi

Nếu tử số lọc qualified và converted nhưng mẫu số đếm mọi session, tỷ lệ không còn đúng định nghĩa. Đảm bảo cả hai measure dùng cùng điều kiện qualified.

### 14.6. Chia cho 0

Dùng NULLIF(mẫu_số, 0). Giữ NULL khi không có mẫu số để tránh diễn giải sai thành 0%.

### 14.7. Khai báo primary_key sai

Primary key phải duy nhất và không NULL ở grain của view. Looker không tự kiểm tra dữ liệu nguồn chỉ vì field được đánh dấu primary_key.

### 14.8. Dùng currency khác nhau trong một measure

Nếu USD, VND và EUR cùng nằm trong cột tiền, SUM không tạo ra tổng có ý nghĩa. Chuẩn hóa currency hoặc tách measure theo currency và quy tắc tỷ giá.

### 14.9. Đặt tên conversion rate không rõ nghĩa

Ghi rõ session conversion, user conversion hoặc order-per-session. Đưa định nghĩa tử số/mẫu số vào description.

## 15. Quy trình đưa measure vào sử dụng

1. **Xác nhận KPI:** chủ sở hữu nghiệp vụ duyệt định nghĩa và ngoại lệ.
2. **Xác nhận grain:** order, order line, session hay user.
3. **Xác nhận khóa:** kiểm tra unique và non-null.
4. **Chuẩn hóa dữ liệu:** status, revenue, currency và conversion flag.
5. **Tạo dimensions:** khóa, trạng thái, thời gian, region và các thuộc tính cần phân tích.
6. **Tạo measures:** count_distinct, sum và number.
7. **Tạo Explore:** chỉ join khi cần và khai báo relationship đúng.
8. **Validate LookML:** kiểm tra cú pháp và field references.
9. **Đối soát SQL:** so sánh với truy vấn độc lập cùng định nghĩa.
10. **Kiểm tra filter:** status, region, date và trường hợp không có dữ liệu.
11. **Kiểm tra fanout:** thêm dimension từ view liên quan và xác nhận measure không đổi bất thường.
12. **Ghi description:** công bố grain, điều kiện và giới hạn.
13. **Review và deploy:** qua quy trình kiểm soát phiên bản của tổ chức.
14. **Theo dõi sau deploy:** kiểm tra dashboard và phản hồi người dùng.

## 16. Bài tập thực hành

Dùng dữ liệu Orders và Sessions ở mục 3.

### Bài 1 — Xác định grain

Nêu grain và primary key của bảng Orders và Sessions. Giải thích vì sao hai bảng không nên join tùy tiện trong Explore.

### Bài 2 — Đếm đơn

Viết measure Order Count bằng count_distinct. Tính kết quả từ dữ liệu mẫu và giải thích vì sao COUNT(*) có thể sai ở bảng order-line.

### Bài 3 — Đếm đơn hoàn tất

Viết measure Completed Order Count có filter status = completed. Tính kết quả.

### Bài 4 — Tổng doanh thu

Viết measure Total Revenue dùng sum và filter is_revenue_eligible = yes. Tính doanh thu toàn bộ và doanh thu theo North.

### Bài 5 — Tạo Sessions measures

Viết Qualified Session Count và Converted Session Count. Tính hai giá trị từ dữ liệu mẫu.

### Bài 6 — Tỷ lệ chuyển đổi

Viết Session Conversion Rate bằng type number, dùng NULLIF để bảo vệ mẫu số. Tính tỷ lệ và giải thích vì sao không dùng Completed Order Count làm tử số.

### Bài 7 — Phát hiện fanout

Một đơn có ba dòng Order Items. Nếu Order Revenue 300 xuất hiện ba lần sau join và được SUM, kết quả là bao nhiêu? Cách sửa ở model là gì?

### Bài 8 — Kiểm thử KPI

Lập checklist kiểm thử ba KPI trước khi deploy, gồm grain, filter, NULL, zero denominator, currency, join và đối soát.

## 17. Gợi ý tự đối chiếu

### Bài 1

- Orders: một dòng mỗi Order ID; khóa chính Order ID.
- Sessions: một dòng mỗi Session ID; khóa chính Session ID.

Hai bảng có grain khác nhau. Nếu một session tạo nhiều order, quan hệ là một session tới nhiều orders. Join có thể làm lặp session hoặc order nếu không mô hình đúng.

### Bài 2

~~~lookml
measure: order_count {
  type: count_distinct
  sql: ${order_id} ;;
}
~~~

Có 8 Order ID phân biệt. COUNT(*) chỉ đếm số dòng, có thể thành số order lines nếu bảng ở grain dòng hàng.

### Bài 3

~~~lookml
measure: completed_order_count {
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
}
~~~

Có 5 đơn completed.

### Bài 4

~~~lookml
measure: total_revenue {
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [is_revenue_eligible: "yes"]
}
~~~

Toàn bộ = 7,45 triệu VND. North = 1,20 + 2,40 - 0,30 = 3,30 triệu VND.

### Bài 5

~~~lookml
measure: qualified_session_count {
  type: count_distinct
  sql: ${session_id} ;;
  filters: [is_qualified_session: "yes"]
}
~~~

~~~lookml
measure: converted_session_count {
  type: count_distinct
  sql: ${session_id} ;;
  filters: [is_qualified_session: "yes", is_converted: "yes"]
}
~~~

Qualified sessions = 16; converted sessions = 4.

### Bài 6

~~~lookml
measure: session_conversion_rate {
  type: number
  sql: 1.0 * ${converted_session_count}
       / NULLIF(${qualified_session_count}, 0) ;;
  value_format_name: percent_2
}
~~~

4 / 16 = 25%. Dùng converted session count vì KPI đo tỷ lệ phiên có chuyển đổi. Một phiên có thể tạo nhiều đơn nên order count không cùng grain với session count.

### Bài 7

Order Revenue 300 bị lặp ba lần nên SUM sai thành 900. Sửa bằng cách giữ revenue ở order grain, khai báo primary key và relationship chính xác, dùng symmetric aggregates khi dialect và model hỗ trợ, hoặc tách Explore/aggregate order items trước khi join.

### Bài 8

Checklist gợi ý:

- [ ] Grain và primary key đã được xác minh.
- [ ] Order Count dùng số đơn phân biệt.
- [ ] Completed Order Count có filter đúng.
- [ ] Revenue có định nghĩa gross/net, refund, tax và currency.
- [ ] Revenue chỉ cộng các đơn đủ điều kiện.
- [ ] Session numerator là tập con của denominator.
- [ ] Mẫu số 0 trả NULL.
- [ ] Join không tạo fanout.
- [ ] Kết quả khớp SQL đối soát.
- [ ] Description nêu rõ định nghĩa và giới hạn.

## Ghi nhớ để áp dụng

Measure LookML là hợp đồng định nghĩa KPI dùng chung. Order Count phải đếm Order ID phân biệt ở đúng grain; Total Revenue phải cộng trường tiền đúng grain và theo quy tắc ghi nhận doanh thu; Session Conversion Rate phải chia số phiên đủ điều kiện có chuyển đổi cho tổng phiên đủ điều kiện.

Trước khi viết measure, hãy xác định grain và khóa chính. Khi kết hợp Orders với Order Items hoặc Sessions, kiểm tra fanout và relationship. Không dùng count_distinct như cách che mọi lỗi join; đặc biệt measure sum có thể bị nhân bản. Dùng NULLIF cho mẫu số bằng 0, format và description rõ ràng, rồi đối soát LookML với truy vấn SQL độc lập.

Trước khi deploy, hãy xác nhận: **Order ID và Session ID có duy nhất không? doanh thu đã có quy tắc net/gross và refund chưa? conversion numerator có cùng phạm vi đủ điều kiện với denominator không? join có làm nhân bản measure không? các KPI có khớp số liệu nguồn không?**
