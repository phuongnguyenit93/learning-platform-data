# Xây dựng measure có điều kiện và mô tả phạm vi áp dụng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích measure trong LookML và phân biệt measure tổng hợp với dimension.
2. Tạo measure có điều kiện bằng tham số filters.
3. Dùng SUM, COUNT, COUNT_DISTINCT và AVERAGE đúng với mức hạt dữ liệu.
4. Tạo measure dạng tỷ lệ từ các measure thành phần có cùng phạm vi lọc.
5. Dùng CASE WHEN trong SQL khi điều kiện phức tạp hơn filter expression thông thường.
6. Phân biệt measure filter với filter của Explore, dashboard và giới hạn truy cập theo người dùng.
7. Viết description nêu rõ dữ liệu được tính, điều kiện bao gồm/loại trừ, đơn vị và mẫu số.
8. Kiểm thử measure với dữ liệu mẫu, giá trị null, join fanout và các tổ hợp filter trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Measure có điều kiện giải quyết vấn đề gì?

Một mô hình bán hàng thường có nhiều câu hỏi khác nhau:

- Tổng doanh thu của tất cả đơn hàng là bao nhiêu?
- Doanh thu chỉ từ đơn đã hoàn tất là bao nhiêu?
- Có bao nhiêu đơn đã hoàn tất?
- Có bao nhiêu khách hàng đã phát sinh đơn hoàn tất?
- Tỷ lệ đơn hoàn tất trên tổng số đơn là bao nhiêu?

Nếu người dùng phải thêm cùng một filter Status = Complete vào mỗi truy vấn, họ có thể quên điều kiện hoặc áp dụng không nhất quán. LookML cho phép định nghĩa điều kiện ngay trong measure để quy tắc được dùng lại ở mọi Explore query có measure đó.

Ví dụ, measure doanh thu đơn hoàn tất:

~~~lookml
measure: completed_revenue {
  type: sum
  sql: ${amount} ;;
  filters: [status: "complete"]
}
~~~

Measure này tổng hợp Amount với điều kiện Status = Complete. Người dùng có thể đặt measure cạnh Total Revenue mà không cần tự thêm filter Complete cho riêng measure đó.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, mỗi measure cần có định nghĩa thống nhất, điều kiện rõ ràng và phạm vi áp dụng có thể giải thích được.

## 2. Dữ liệu mẫu và mức hạt

Giả sử bảng Orders có một dòng cho mỗi dòng hàng trong đơn hàng. Một đơn có thể có nhiều dòng hàng:

| Order Line ID | Order ID | Customer ID | Order Date | Region | Status | Amount |
|---|---|---|---|---|---|---:|
| OL01 | O101 | C01 | 2026-01-05 | North | complete | 100 |
| OL02 | O101 | C01 | 2026-01-05 | North | complete | 50 |
| OL03 | O102 | C02 | 2026-01-08 | North | pending | 200 |
| OL04 | O103 | C03 | 2026-01-12 | South | complete | 300 |
| OL05 | O104 | C01 | 2026-01-15 | South | cancelled | 80 |
| OL06 | O105 | C04 | 2026-01-18 | South | complete | 120 |
| OL07 | O106 | C05 | 2026-01-22 | North | pending | 150 |

Amount là doanh thu thuần của từng dòng hàng, đơn vị nghìn VND. Order Line ID duy nhất cho từng dòng; Order ID có thể lặp khi một đơn có nhiều dòng. O101 xuất hiện hai dòng nhưng vẫn là một đơn hàng.

Tổng hợp độc lập từ dữ liệu:

| Chỉ số | Kết quả |
|---|---:|
| Tổng Amount | 1.000 |
| Doanh thu đơn Complete | 570 |
| Số dòng Complete | 4 |
| Số Order ID Complete duy nhất | 3 |
| Tổng Order ID duy nhất | 6 |
| Khách hàng có đơn Complete | 3 |

Các con số trên là dữ liệu giả lập để minh họa. Trong mô hình thật, cần xác định Amount đã bao gồm thuế, giảm giá, hoàn tiền hay chưa và một dòng dữ liệu đại diện cho đối tượng nào.

### 2.1. Vì sao phải xác định grain trước?

Nếu dùng COUNT(*) trên bảng này, kết quả là 7 dòng hàng. Nếu dùng COUNT_DISTINCT(Order ID), kết quả là 6 đơn. Hai phép đếm trả lời hai câu hỏi khác nhau.

Tương tự, COUNT_DISTINCT(Customer ID) đếm khách hàng duy nhất, còn COUNT_DISTINCT(Order ID) đếm đơn hàng duy nhất. Không chọn measure type chỉ dựa trên tên field.

## 3. Khai báo dimension và measure trong LookML

Một view LookML mô tả cách Looker sử dụng một bảng hoặc một tập dữ liệu. Ví dụ rút gọn:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_line_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_line_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  dimension: order_date {
    type: date
    sql: ${TABLE}.order_date ;;
  }

  dimension: amount {
    type: number
    sql: ${TABLE}.amount ;;
  }
}
~~~

Vì bảng có grain là order line, Order ID có thể lặp lại và không được khai báo là primary_key. Ví dụ dùng Order Line ID làm khóa chính vì mỗi dòng hàng có một mã duy nhất. Nếu nguồn không có khóa dòng hàng ổn định, cần tạo khóa phù hợp hoặc mô hình hóa lại grain trước khi khai báo primary_key.

Dimension cung cấp trường để nhóm, lọc và xác định mức chi tiết. Measure định nghĩa phép tổng hợp trên dữ liệu. Measure nên tham chiếu dimension/field bằng cú pháp LookML thay vì tự viết tên cột vật lý lặp lại ở nhiều nơi.

## 4. Tạo measure tổng hợp cơ sở

Trước khi tạo measure có điều kiện, hãy định nghĩa measure tổng:

~~~lookml
measure: total_revenue {
  type: sum
  sql: ${amount} ;;
  value_format_name: decimal_0
  description: "Tổng Amount của các dòng đơn hàng trong phạm vi filter của Explore. Đơn vị: nghìn VND."
}

measure: order_count {
  type: count_distinct
  sql: ${order_id} ;;
  description: "Số Order ID duy nhất trong phạm vi filter hiện tại. Một đơn có thể có nhiều dòng hàng nhưng chỉ được đếm một lần."
}

measure: customer_count {
  type: count_distinct
  sql: ${customer_id} ;;
  description: "Số Customer ID duy nhất có dữ liệu trong phạm vi filter hiện tại. Giá trị null không được tính như một khách hàng."
}
~~~

Lưu ý:

- SUM phù hợp với Amount nếu doanh thu của các dòng có thể cộng được.
- COUNT_DISTINCT(Order ID) đếm đơn duy nhất dù một đơn có nhiều dòng.
- COUNT_DISTINCT(Customer ID) đếm khách hàng duy nhất trong tập dữ liệu sau các điều kiện áp dụng.
- Nếu join với bảng chi tiết làm nhân bản Amount, SUM có thể bị tăng sai; cần xử lý grain và quan hệ trước khi tin vào kết quả.

## 5. Measure có điều kiện bằng filters

Tham số filters trong measure cho phép định nghĩa điều kiện áp dụng riêng cho measure. Looker sử dụng filter expression syntax của Looker, không phải một mệnh đề SQL tùy ý.

### 5.1. Đếm đơn hoàn tất

~~~lookml
measure: completed_order_count {
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "complete"]
  description: "Số Order ID duy nhất có Status = complete. Đếm đơn, không đếm dòng hàng."
}
~~~

Measure chỉ đếm các đơn thỏa điều kiện Status = complete. O101 có hai dòng nhưng chỉ đóng góp một Order ID.

### 5.2. Tính doanh thu đơn hoàn tất

~~~lookml
measure: completed_revenue {
  type: sum
  sql: ${amount} ;;
  filters: [status: "complete"]
  value_format_name: decimal_0
  description: "Tổng Amount của các dòng thuộc đơn có Status = complete. Đơn vị: nghìn VND. Không bao gồm pending hoặc cancelled."
}
~~~

Kết quả từ dữ liệu mẫu là 570 nghìn VND:

- O101: 100 + 50 = 150.
- O103: 300.
- O105: 120.

Tổng = 150 + 300 + 120 = 570.

### 5.3. Đếm khách hàng có đơn hoàn tất

~~~lookml
measure: completed_customer_count {
  type: count_distinct
  sql: ${customer_id} ;;
  filters: [status: "complete"]
  description: "Số Customer ID duy nhất có ít nhất một dòng đơn hàng Status = complete trong phạm vi filter hiện tại."
}
~~~

Trong dữ liệu mẫu, khách C01, C03 và C04 có đơn hoàn tất, nên kết quả là 3.

### 5.4. Điều kiện nhiều trường

Có thể kết hợp nhiều điều kiện trong filters:

~~~lookml
measure: north_completed_revenue {
  type: sum
  sql: ${amount} ;;
  filters: [status: "complete", region: "North"]
  description: "Doanh thu của các dòng đơn hoàn tất tại North. Đây là measure có phạm vi cố định theo trạng thái và khu vực."
}
~~~

Kết quả ví dụ là 150 nghìn VND (hai dòng của O101). Nếu người dùng đồng thời lọc Explore sang South, measure này không có dòng phù hợp và có thể trả null tùy SQL/aggregation.

Measure filters là điều kiện gắn với measure. Không cần tạo một dashboard filter cố định cho mọi người dùng chỉ để bảo đảm measure luôn tính đơn Complete.

Tham số filters được dùng trên các measure có phép tổng hợp phù hợp, chẳng hạn sum, average, count và count_distinct. Measure type number là phép tính từ các measure đã tổng hợp; hãy đặt điều kiện ở những measure thành phần (tử số/mẫu số) thay vì gắn filters trực tiếp vào measure number.

### 5.5. Trung bình có điều kiện

~~~lookml
measure: average_completed_line_amount {
  type: average
  sql: ${amount} ;;
  filters: [status: "complete"]
  value_format_name: decimal_1
  description: "Amount trung bình trên mỗi dòng hàng thuộc đơn Status = complete. Đơn vị: nghìn VND/dòng hàng; không phải giá trị trung bình trên mỗi đơn."
}
~~~

Trong dữ liệu mẫu có bốn dòng Complete với Amount là 100, 50, 300 và 120. Trung bình = 570 / 4 = **142,5 nghìn VND/dòng hàng**. Chỉ số này khác Average Completed Order Value (570 / 3 = 190 nghìn VND/đơn) vì một đơn có thể có nhiều dòng hàng.

## 6. Measure có điều kiện bằng CASE WHEN

Với điều kiện đơn giản dựa trên dimension có sẵn, ưu tiên filters vì ý nghĩa dễ đọc và người dùng có thể thấy quy tắc ngay trong measure.

Khi cần biểu thức phức tạp hơn, có thể đưa điều kiện vào SQL của measure bằng CASE WHEN:

~~~lookml
measure: completed_revenue_case {
  type: sum
  sql:
    CASE
      WHEN ${status} = 'complete'
      THEN ${amount}
      ELSE NULL
    END ;;
  description: "Tổng Amount của dòng có Status = complete, được tính bằng CASE WHEN."
}
~~~

Trong ví dụ này, CASE trả về Amount khi Status là complete; các dòng khác trả NULL và không đóng góp vào SUM.

### 6.1. Khi nào dùng filters, khi nào dùng CASE?

| Nhu cầu | Cách phù hợp |
|---|---|
| Status = complete | filters |
| Region = North và Status = complete | filters với nhiều điều kiện |
| Điều kiện SQL phức tạp, kết hợp nhiều cột hoặc quy tắc chuyển đổi | CASE WHEN trong sql |
| Phân loại một giá trị thành nhiều nhóm để người dùng lọc | Dimension hoặc dimension CASE |
| Tính tỷ lệ từ hai aggregate measures | Measure type number tham chiếu measure thành phần |

Không lặp lại điều kiện ở nhiều measure nếu có thể chuẩn hóa thành dimension có tên rõ ràng. Nếu định nghĩa trạng thái hoàn tất thay đổi, cần có một nơi quản lý quy tắc để tránh các measure lệch nhau.

### 6.2. Chú ý ELSE 0 và ELSE NULL

Với SUM, ELSE 0 và ELSE NULL có thể cho cùng tổng khi có các dòng không thỏa điều kiện. Tuy nhiên, với AVG, hai cách có ý nghĩa khác:

- ELSE NULL: dòng không thỏa điều kiện không tham gia tử số hoặc mẫu số của AVG.
- ELSE 0: dòng không thỏa điều kiện đóng góp số 0 vào mẫu số, làm trung bình thấp đi.

Nếu không có dòng nào thỏa điều kiện, CASE ... ELSE NULL có thể cho SUM trả NULL; CASE ... ELSE 0 có thể trả 0 khi vẫn còn các dòng đầu vào. Đây là khác biệt có ý nghĩa khi người dùng phân biệt “không phát sinh” với “phát sinh bằng 0”.

Ví dụ nếu tính average Amount cho đơn Complete, không dùng ELSE 0 nếu muốn loại các dòng không hoàn tất khỏi phép trung bình. Hãy dùng filters hoặc CASE ... ELSE NULL.

## 7. Tạo tỷ lệ từ các measure có điều kiện

Tỷ lệ nên được xây dựng từ tử số và mẫu số có định nghĩa rõ, thay vì lấy trung bình các tỷ lệ từng dòng.

### 7.1. Tỷ lệ đơn hoàn tất

Tạo measure:

~~~lookml
measure: completion_rate {
  type: number
  sql:
    1.0 * ${completed_order_count}
    / NULLIF(${order_count}, 0) ;;
  value_format_name: percent_1
  description: "Tỷ lệ Order ID duy nhất có Status = complete trên tổng Order ID duy nhất trong cùng phạm vi ngày và các filter khác. Không áp dụng filter Status toàn Explore khi cần giữ mẫu số là tất cả trạng thái."
}
~~~

Measure type number dùng để kết hợp các measure đã tổng hợp. Không đặt type: sum hoặc type: average cho biểu thức tỷ lệ đã tham chiếu aggregate measures.

Với dữ liệu mẫu:

- Completed Order Count = 3.
- Order Count = 6.
- Completion Rate = 3 / 6 = **50%**.

### 7.2. Vì sao mẫu số phải cùng phạm vi?

Nếu người dùng đặt filter Explore Status = complete, cả Order Count và Completed Order Count có thể chỉ còn các đơn hoàn tất. Tỷ lệ lúc đó thành 3/3 = 100%, không còn là tỷ lệ hoàn tất trên tổng đơn.

Để completion_rate có ý nghĩa:

- Cho phép filter theo ngày, khu vực, kênh hoặc khách hàng nếu cần.
- Không dùng filter Status toàn Explore để giới hạn mẫu số về complete.
- Nếu cần người dùng lọc trạng thái để xem dữ liệu khác, ghi rõ rằng filter đó thay đổi định nghĩa tỷ lệ hoặc tạo một measure khác với phạm vi phù hợp.

### 7.3. Giá trị trung bình trên đơn hoàn tất

~~~lookml
measure: average_completed_order_value {
  type: number
  sql:
    ${completed_revenue}
    / NULLIF(${completed_order_count}, 0) ;;
  value_format_name: decimal_0
  description: "Completed Revenue chia Completed Order Count trong cùng phạm vi filter. Đơn vị: nghìn VND/đơn. Đếm Order ID duy nhất, không phải dòng hàng."
}
~~~

Từ dữ liệu mẫu: 570 / 3 = **190 nghìn VND/đơn hoàn tất**.

Nếu không có đơn hoàn tất, NULLIF ngăn phép chia cho 0. Kết quả có thể là null; không tự đổi null thành 0 nếu hai trạng thái có ý nghĩa khác nhau với người dùng.

## 8. Mô tả phạm vi áp dụng bằng description

Measure có thể trả kết quả đúng về kỹ thuật nhưng vẫn gây hiểu nhầm nếu người dùng không biết điều kiện và mẫu số. Thuộc tính description là nơi mô tả định nghĩa và phạm vi áp dụng.

Một description tốt nên trả lời:

1. **Đo gì?** Doanh thu, số đơn, khách hàng hay tỷ lệ?
2. **Đối tượng nào được tính?** Tất cả đơn, chỉ đơn complete hay khách có ít nhất một đơn complete?
3. **Điều kiện cố định là gì?** Status, Region, loại giao dịch hoặc trạng thái hủy?
4. **Mức hạt là gì?** Dòng hàng, Order ID duy nhất hay Customer ID duy nhất?
5. **Đơn vị là gì?** VND, nghìn VND, đơn hàng, khách hàng hay phần trăm?
6. **Mẫu số là gì?** Tổng đơn, đơn đủ điều kiện hay khách hàng hoạt động?
7. **Filter nào còn tác động?** Ngày, khu vực, kênh và các filter Explore khác.
8. **Ngoại lệ nào được xử lý?** Null, hoàn tiền, đơn hủy, đơn trùng hoặc khách chưa định danh.

Ví dụ description tốt:

~~~lookml
description: "Tổng Amount của các dòng thuộc đơn Status = complete. Đơn vị: nghìn VND. Không bao gồm pending/cancelled. Kết quả vẫn thay đổi theo filter ngày, Region và Customer của Explore. Nếu một đơn có nhiều dòng, tất cả dòng đủ điều kiện được cộng."
~~~

Description chỉ là tài liệu giải thích hiển thị cho người dùng và người bảo trì. Nó **không** thêm điều kiện vào SQL, không lọc dữ liệu và không tạo ranh giới bảo mật.

### 8.1. Phân biệt label và description

- **label:** tên hiển thị ngắn, ví dụ “Doanh thu đơn hoàn tất”.
- **description:** giải thích định nghĩa, phạm vi, đơn vị và ngoại lệ.
- **filters:** điều kiện thực sự được áp dụng trong measure.
- **sql:** biểu thức SQL dùng để tính giá trị.

Không dùng label thay cho mô tả phạm vi. Tên “Doanh thu” không đủ để người dùng biết có bao gồm đơn hủy, hoàn tiền hay không.

## 9. Phạm vi measure khác với filter của Explore và dashboard

Có nhiều lớp điều kiện có thể cùng tác động tới truy vấn Looker. Cần hiểu phạm vi của từng lớp.

| Lớp điều kiện | Phạm vi | Ví dụ |
|---|---|---|
| Measure filters | Chỉ measure được khai báo | Completed Revenue luôn lọc Status = complete |
| Explore filter / dashboard filter | Truy vấn và các measure chịu ảnh hưởng bởi filter đó | Chỉ xem Region = North |
| Always filter | Đặt filter mặc định/bắt buộc hiển thị trong Explore theo cấu hình | Người dùng phải cung cấp khoảng ngày |
| sql_always_where | Điều kiện SQL áp dụng cho mọi query của Explore | Loại bản ghi soft-deleted khỏi Explore |
| access_filter | Giới hạn dữ liệu theo user attribute của người dùng | Mỗi quản lý chỉ truy vấn vùng được cấp |

### 9.1. Measure filters

Điều kiện trong filters được gắn với phép tính của measure. Ví dụ Completed Revenue vẫn lọc Status = complete trong khi Total Revenue có thể tính mọi trạng thái.

### 9.2. Explore và dashboard filters

Filter do người dùng chọn thường tác động tới các measure trong truy vấn nếu field đó có liên quan. Nếu filter Status = pending được áp dụng, measure Completed Revenue có điều kiện Status = complete sẽ không còn dòng nào thỏa đồng thời hai điều kiện.

Đây là phép giao điều kiện, không phải measure filter bị bỏ qua.

### 9.3. sql_always_where

sql_always_where thêm điều kiện SQL vào mọi truy vấn của Explore. Dùng nó cho quy tắc phạm vi toàn Explore, chẳng hạn loại bản ghi kỹ thuật không được dùng trong phân tích.

Không dùng sql_always_where để tạo một measure có điều kiện riêng, vì nó có thể giới hạn cả những measure không cần điều kiện đó.

### 9.4. access_filter cho phạm vi theo người dùng

Khi mỗi người dùng chỉ được xem một phần dữ liệu, dùng access_filter kết hợp user attribute:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.region
    user_attribute: allowed_region
  }
}
~~~

Ví dụ, user attribute allowed_region của người quản lý North giới hạn truy vấn vào Region North. Đây là kiểm soát truy cập theo người dùng ở Explore, khác với filters trong một measure.

Không dùng description, dashboard filter hoặc một measure có điều kiện thay cho bảo mật hàng dữ liệu. Cấu hình access_filter và user attributes cần được quản trị viên Looker kiểm tra với đúng nhóm người dùng.

## 10. Ví dụ LookML hoàn chỉnh

Đoạn dưới đây minh họa một view đơn giản với measure tổng, measure có điều kiện và tỷ lệ:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_line_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_line_id ;;
  }

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: order_date {
    type: date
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

  dimension: amount {
    type: number
    sql: ${TABLE}.amount ;;
  }

  measure: total_revenue {
    type: sum
    sql: ${amount} ;;
    value_format_name: decimal_0
    description: "Tổng Amount của mọi trạng thái trong phạm vi filter của Explore. Đơn vị: nghìn VND."
  }

  measure: order_count {
    type: count_distinct
    sql: ${order_id} ;;
    description: "Số Order ID duy nhất trong phạm vi filter hiện tại."
  }

  measure: completed_order_count {
    type: count_distinct
    sql: ${order_id} ;;
    filters: [status: "complete"]
    description: "Số Order ID duy nhất có Status = complete."
  }

  measure: completed_revenue {
    type: sum
    sql: ${amount} ;;
    filters: [status: "complete"]
    value_format_name: decimal_0
    description: "Tổng Amount của dòng đơn complete. Đơn vị: nghìn VND."
  }

  measure: completed_customer_count {
    type: count_distinct
    sql: ${customer_id} ;;
    filters: [status: "complete"]
    description: "Số khách hàng duy nhất có đơn complete."
  }

  measure: completion_rate {
    type: number
    sql: 1.0 * ${completed_order_count}
      / NULLIF(${order_count}, 0) ;;
    value_format_name: percent_1
    description: "Completed Order Count chia Order Count. Không dùng filter Status toàn Explore nếu cần giữ mẫu số gồm mọi trạng thái."
  }

  measure: average_completed_order_value {
    type: number
    sql: ${completed_revenue}
      / NULLIF(${completed_order_count}, 0) ;;
    value_format_name: decimal_0
    description: "Doanh thu đơn complete chia số đơn complete duy nhất. Đơn vị: nghìn VND/đơn."
  }
}
~~~

Trong view này, order_line_id là khóa duy nhất của dòng hàng. Order ID có thể lặp, do đó các measure đếm đơn sử dụng count_distinct. Nếu nguồn dữ liệu có một dòng cho mỗi đơn thay vì mỗi dòng hàng, có thể điều chỉnh grain và measure cho phù hợp.

## 11. Kiểm thử measure có điều kiện

### 11.1. Đối chiếu bằng truy vấn độc lập

Trước khi tin vào LookML, tính kết quả từ dữ liệu mẫu:

~~~sql
SELECT
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT CASE
    WHEN status = 'complete' THEN order_id
  END) AS completed_order_count,
  SUM(amount) AS total_revenue,
  SUM(CASE
    WHEN status = 'complete' THEN amount
    ELSE NULL
  END) AS completed_revenue,
  COUNT(DISTINCT CASE
    WHEN status = 'complete' THEN customer_id
  END) AS completed_customer_count
FROM analytics.orders;
~~~

Kết quả kỳ vọng:

| Chỉ số | Kết quả |
|---|---:|
| Order Count | 6 |
| Completed Order Count | 3 |
| Total Revenue | 1.000 |
| Completed Revenue | 570 |
| Completed Customer Count | 3 |
| Completion Rate | 50% |
| Average Completed Order Value | 190 |

### 11.2. Kiểm tra filter giao nhau

Chạy các trường hợp:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không thêm filter Explore | Completed Revenue = 570 |
| Region = North | Completed Revenue = 150 |
| Region = South | Completed Revenue = 420 |
| Status = pending ở Explore | Completed Revenue không có dòng thỏa điều kiện |
| Date giới hạn tháng 1 | Measure chỉ tính đơn complete trong tháng 1 |
| Customer ID null | Không đếm null như một khách hàng duy nhất |

Lưu ý Region South có doanh thu hoàn tất 300 + 120 = 420; North là 100 + 50 = 150.

### 11.3. Kiểm tra join fanout

Nếu Explore join Orders với bảng Order Items, Payments hoặc Events, một Order ID có thể xuất hiện nhiều dòng hơn. Khi đó:

- SUM(Amount) có thể bị nhân lên nếu Amount nằm ở grain đơn hàng và join tạo nhiều bản ghi con.
- COUNT_DISTINCT(Order ID) có thể vẫn đúng cho số đơn nhưng không bảo đảm các measure SUM khác đúng.
- Measure ở các grain khác nhau cần được mô hình hóa và kiểm tra quan hệ cẩn thận.

Đối chiếu số dòng và tổng Amount trước/sau join. Không chữa fanout bằng cách đổi SUM thành MAX nếu chưa chứng minh đó là phép tổng hợp đúng.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng type: count cho bảng có nhiều dòng mỗi đơn | Đếm dòng hàng thay vì đơn | Dùng count_distinct trên Order ID |
| Viết filter Status = complete ở dashboard nhưng không định nghĩa trong measure | Người dùng khác có thể quên filter | Đặt filters trong measure nếu điều kiện thuộc định nghĩa KPI |
| Dùng filter Status = complete toàn Explore khi tính completion rate | Tử số và mẫu số cùng chỉ còn đơn complete, tỷ lệ thành 100% | Không áp dụng filter Status đó cho KPI cần mẫu số mọi trạng thái |
| Dùng ELSE 0 cho phép tính AVG có điều kiện | Dòng không đủ điều kiện làm tăng mẫu số | Dùng filters hoặc ELSE NULL |
| Dùng SUM cho Customer ID hoặc Order ID | Chỉ số không có ý nghĩa | Dùng dimension hoặc count_distinct |
| Description nói “đơn hoàn tất” nhưng filters không có điều kiện status | Người dùng hiểu sai phạm vi | Đồng bộ mô tả và LookML thực thi |
| Dùng sql_always_where cho một measure riêng | Tất cả measure trong Explore bị giới hạn | Dùng measure filters |
| Dùng dashboard filter để bảo mật dữ liệu | Người dùng có thể truy vấn ngoài dashboard | Dùng access_filter/user attributes và chính sách bảo mật phù hợp |
| SUM tăng sau khi join | Dữ liệu bị nhân bản | Sửa grain/relationship hoặc thiết kế measure đúng grain |
| Không xử lý mẫu số bằng 0 | Query có thể lỗi hoặc trả giá trị không mong muốn | Dùng NULLIF và mô tả trường hợp không có dữ liệu |

## 13. Quy trình xây dựng và bàn giao measure

1. **Chốt định nghĩa nghiệp vụ:** mô tả đối tượng, điều kiện, đơn vị và mục tiêu của KPI.
2. **Xác định grain:** một dòng là đơn, dòng hàng, khách hàng hay sự kiện?
3. **Chọn measure type:** sum, count, count_distinct, average hoặc number.
4. **Viết điều kiện:** dùng filters cho điều kiện thông thường; dùng CASE WHEN cho logic SQL phức tạp.
5. **Xây dựng measure thành phần:** tách numerator và denominator nếu tạo tỷ lệ.
6. **Viết description:** nêu điều kiện cố định, filter động, đơn vị, null và ngoại lệ.
7. **Kiểm tra scope:** xác định measure filter, Explore filter, sql_always_where và access_filter.
8. **Validate LookML:** kiểm tra cú pháp, field reference, measure type và Explore.
9. **Chạy truy vấn thử:** đối chiếu SQL sinh ra với phép tính độc lập.
10. **Kiểm tra filter combinations:** thử ngày, vùng, trạng thái và các trường dimension khác.
11. **Kiểm tra join fanout:** xác nhận tổng không bị nhân bản.
12. **Ghi nhận chủ sở hữu:** người phê duyệt định nghĩa và người chịu trách nhiệm khi điều kiện thay đổi.

## 14. Bài thực hành: chuẩn hóa chỉ số đơn hoàn tất

Một Explore Orders sử dụng bảng có một dòng cho mỗi order line. Các trường có Order ID, Customer ID, Order Date, Region, Status và Amount. Một đơn có thể có nhiều dòng hàng.

Nhóm BI cần cung cấp:

- Tổng doanh thu của mọi trạng thái.
- Số đơn duy nhất.
- Số đơn hoàn tất.
- Doanh thu đơn hoàn tất.
- Số khách hàng có đơn hoàn tất.
- Tỷ lệ đơn hoàn tất trên tổng số đơn.
- Giá trị trung bình của một đơn hoàn tất.

Quy ước:

- Status = complete được xem là đơn hoàn tất.
- pending và cancelled không được tính vào Completed Revenue.
- Amount là nghìn VND và có thể cộng ở grain dòng hàng.
- Order ID có thể lặp do một đơn có nhiều dòng.
- Filter ngày và Region vẫn được phép tác động tới các measure.
- Không dùng filter Status toàn Explore khi người dùng cần xem completion rate trên tất cả trạng thái.

**Yêu cầu:**

1. Viết LookML cho Total Revenue và Order Count.
2. Viết Completed Order Count bằng count_distinct và filters.
3. Viết Completed Revenue bằng sum và filters.
4. Viết Completed Customer Count.
5. Viết Completion Rate bằng type number.
6. Viết Average Completed Order Value.
7. Viết description cho từng measure, nêu rõ phạm vi và đơn vị.
8. Giải thích kết quả khi người dùng chọn Status = pending ở Explore.
9. Đề xuất cách kiểm tra join fanout và mẫu số bằng 0.

### Gợi ý tự đối chiếu

- Total Revenue = **1.000 nghìn VND**.
- Order Count = **6**.
- Completed Order Count = **3**.
- Completed Revenue = **570 nghìn VND**.
- Completed Customer Count = **3**.
- Completion Rate = **50%**.
- Average Completed Order Value = **190 nghìn VND/đơn**.
- Khi filter Explore Status = pending, Completed Revenue không có dòng phù hợp; completion rate không còn diễn giải như tỷ lệ trên tất cả trạng thái.

## 15. Checklist trước khi phát hành

### Định nghĩa và phạm vi

- [ ] Measure có định nghĩa nghiệp vụ được chủ dữ liệu phê duyệt.
- [ ] Grain của bảng nguồn được ghi rõ.
- [ ] Điều kiện filters khớp với description.
- [ ] Mức đếm là dòng, đơn duy nhất hay khách hàng duy nhất được nêu rõ.
- [ ] Đơn vị, tiền tệ và quy tắc hoàn/hủy được mô tả.
- [ ] Filter động của Explore/dashboard được phân biệt với điều kiện cố định của measure.

### LookML và phép tính

- [ ] Measure type phù hợp với phép tính.
- [ ] SUM không bị ảnh hưởng bởi join fanout.
- [ ] COUNT và COUNT_DISTINCT được chọn đúng.
- [ ] Tỷ lệ có tử số và mẫu số cùng phạm vi.
- [ ] Mẫu số 0 được xử lý.
- [ ] CASE WHEN xử lý ELSE NULL/0 theo đúng định nghĩa.
- [ ] Description không bị hiểu nhầm là điều kiện thực thi hoặc bảo mật.

### Kiểm thử và bảo mật

- [ ] LookML validation thành công.
- [ ] SQL sinh ra đã được kiểm tra.
- [ ] Kết quả khớp truy vấn độc lập trên dữ liệu mẫu.
- [ ] Đã thử filter ngày, Region, Status và null.
- [ ] access_filter/user attributes được kiểm thử bằng tài khoản đại diện nếu có phân quyền theo người dùng.
- [ ] Người sở hữu measure và quy trình thay đổi định nghĩa đã được ghi nhận.

## Ghi nhớ

**Measure filters định nghĩa điều kiện riêng của một phép đo; Explore/dashboard filters giới hạn truy vấn; access_filter kiểm soát phạm vi dữ liệu theo người dùng.** Dùng filters cho điều kiện đơn giản, CASE WHEN cho logic SQL phức tạp, type number để kết hợp các aggregate measures và description để giải thích phạm vi. Description không thực thi filter và không thay thế bảo mật. Luôn xác định grain, kiểm tra COUNT_DISTINCT, mẫu số, join fanout và đối chiếu số liệu trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Looker documentation — filters parameter for measures](https://cloud.google.com/looker/docs/reference/param-field-filters)
- [Looker documentation — measure types](https://cloud.google.com/looker/docs/reference/param-measure-types)
- [Looker documentation — description parameter](https://cloud.google.com/looker/docs/reference/param-field-description)
- [Looker documentation — access_filter](https://cloud.google.com/looker/docs/reference/param-explore-access-filter)
- [Looker documentation — SQL parameters and derived fields](https://cloud.google.com/looker/docs/sql-and-referring-to-lookml)
