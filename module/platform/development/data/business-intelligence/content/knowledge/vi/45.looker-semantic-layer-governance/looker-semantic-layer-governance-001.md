# Tổ chức tên hiển thị, mô tả và nhóm trường để người dùng tự tra cứu

## 1. Vì sao lớp ngữ nghĩa cần tên và mô tả rõ ràng?

LookML không chỉ định nghĩa cách truy vấn dữ liệu. Nó còn quyết định người dùng nhìn thấy trường nào, trường đó có tên gì, được đặt trong nhóm nào và được giải thích ra sao trong Looker Explore.

Một bảng dữ liệu có thể chứa các cột kỹ thuật như \`order_id\`, \`net_sales_amt\`, \`cust_seg_cd\`, \`created_ts\`. Những tên này phù hợp với database hoặc developer, nhưng chưa chắc giúp nhân viên kinh doanh tự chọn đúng trường để trả lời câu hỏi.

Lớp ngữ nghĩa cần chuyển tên kỹ thuật thành ngôn ngữ nghiệp vụ nhất quán:

- \`order_id\` → **Mã đơn hàng**.
- \`net_sales_amt\` → **Doanh thu thuần**.
- \`cust_seg_cd\` → **Phân khúc khách hàng**.
- \`created_ts\` → **Ngày đặt hàng**.

Tên hiển thị chỉ là bước đầu. Người dùng còn cần biết doanh thu thuần đã trừ khoản nào, ngày đặt hàng dùng múi giờ nào, số khách hàng được đếm theo mã nào và trường nào chỉ dùng nội bộ.

Trong Looker, các thuộc tính như \`label\`, \`description\`, \`view_label\`, \`group_label\`, \`group_item_label\`, \`hidden\` và \`fields\` giúp tổ chức trải nghiệm này.

Bài thuộc chương **Quản trị lớp ngữ nghĩa Looker** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt tên kỹ thuật, tên hiển thị và mô tả trường.
2. Dùng \`label\` để đặt tên thân thiện mà không đổi tham chiếu LookML.
3. Viết \`description\` giải thích định nghĩa và giới hạn của dimension, measure.
4. Dùng \`label\` ở cấp view và \`view_label\` ở Explore, join hoặc field.
5. Tổ chức nhóm trường bằng \`group_label\` và \`group_item_label\`.
6. Giới hạn trường hiển thị bằng \`fields\` và \`hidden\`.
7. Dùng \`fields_hidden_by_default\` khi view có nhiều cột kỹ thuật.
8. Chuẩn hóa tên measure, dimension group và định dạng giá trị.
9. Tạo field set và drill fields để người dùng đi từ KPI tới chi tiết.
10. Kiểm tra Field Picker bằng các tác vụ thực tế của người dùng.
11. Phân biệt ẩn trường khỏi giao diện với kiểm soát quyền truy cập.
12. Thiết lập quy tắc quản trị metadata để duy trì lớp ngữ nghĩa lâu dài.

## 2. Người dùng nhìn thấy gì trong Explore Field Picker?

Field Picker là danh sách các view và field mà người dùng có thể chọn khi xây dựng truy vấn trong Explore.

Mặc định, Looker tổ chức Field Picker theo các view được khai báo trong model. Bên trong mỗi view, field được phân loại theo loại cấu trúc như:

- Dimension.
- Dimension Group.
- Measure.
- Filter field.
- Parameter field.

Nếu không đặt label, Looker định dạng tên kỹ thuật để hiển thị: dấu gạch dưới được đổi thành khoảng trắng và các từ được viết hoa theo quy tắc giao diện.

Ví dụ:

| Tên LookML | Tên hiển thị mặc định |
|---|---|
| \`order_id\` | Order Id |
| \`customer_name\` | Customer Name |
| \`created_date\` | Created Date |
| \`average_order_value\` | Average Order Value |

Tên mặc định có thể đọc được, nhưng chưa chắc đúng thuật ngữ nghiệp vụ. Chẳng hạn \`order_id\` thường nên hiển thị là **Mã đơn hàng**, không phải “Order Id”.

Field Picker tốt giúp người dùng trả lời ba câu hỏi nhanh:

1. Tôi cần chọn trường nào?
2. Trường này có nghĩa gì và được tính thế nào?
3. Trường nằm ở đâu trong nhóm dữ liệu?

### 2.1. Tách ba lớp thông tin

| Lớp | LookML parameter | Vai trò |
|---|---|---|
| Tên hiển thị | \`label\` | Cho biết trường được gọi là gì. |
| Mô tả | \`description\` | Giải thích trường có ý nghĩa gì, được tính ra sao và cần lưu ý gì. |
| Tổ chức | \`view_label\`, \`group_label\`, \`group_item_label\` | Cho biết trường nằm ở đâu và liên quan tới nhóm nào. |

Các thuộc tính này tác động tới trải nghiệm hiển thị và khả năng tự tra cứu. Chúng không tự thay đổi dữ liệu trong database hoặc định nghĩa SQL của measure.

## 3. Dùng label cho tên trường thân thiện

Tham số \`label\` của field thay đổi tên hiển thị trong Field Picker và nội dung Looker, nhưng không đổi tên field được tham chiếu trong LookML.

Ví dụ:

~~~lookml
dimension: order_id {
  label: "Mã đơn hàng"
  type: string
  sql: ${TABLE}.order_id ;;
}
~~~

Trong LookML, developer vẫn tham chiếu bằng:

~~~lookml
${orders.order_id}
~~~

Người dùng nhìn thấy **Mã đơn hàng**, còn mã kỹ thuật vẫn là \`orders.order_id\`.

### 3.1. Đặt label theo ngôn ngữ người dùng

Tên hiển thị nên:

- Dùng thuật ngữ nghiệp vụ đã thống nhất.
- Ngắn nhưng đủ phân biệt.
- Nêu rõ đối tượng được đo hoặc đếm.
- Tránh viết tắt nội bộ.
- Dùng cùng một cách gọi giữa các Explore.
- Tránh nhiều field khác nhau có cùng tên hiển thị.

Ví dụ:

| Tên kỹ thuật | Label đề xuất |
|---|---|
| \`order_count\` | Số đơn hàng |
| \`order_item_count\` | Số dòng sản phẩm |
| \`customer_count\` | Số khách hàng |
| \`net_sales\` | Doanh thu thuần |
| \`gross_margin\` | Biên lợi nhuận gộp |
| \`return_rate\` | Tỷ lệ hoàn hàng |

Nếu bốn view đều có measure tên mặc định \`Count\`, người dùng có thể không biết đang đếm đơn hàng, dòng sản phẩm, khách hàng hay cửa hàng. Label cần nêu rõ đối tượng.

### 3.2. Đặt tên cho tỷ lệ và trường Yes/No

Tên tỷ lệ cần cho biết tử số hoặc quan hệ đang đo:

- **Đơn hàng trên mỗi khách hàng mua hàng** rõ hơn “Tỷ lệ đơn hàng”.
- **Tỷ lệ đơn hàng bị hủy** rõ hơn “Tỷ lệ hủy”.
- **Doanh thu thuần trên mỗi đơn hàng** rõ hơn “Giá trị trung bình”.

Với dimension \`type: yesno\`, nên đặt tên dưới dạng câu hỏi hoặc trạng thái rõ nghĩa:

- **Đơn hàng đã giao?**
- **Sản phẩm đã hoàn trả?**
- **Khách hàng đang hoạt động?**

Tên như “Returned” hoặc “Active” có thể không cho biết đây là cờ đúng/sai, hành động hay nhóm trạng thái.

### 3.3. Label không thay đổi tên field trong URL hoặc LookML

Khi đổi label, các tham chiếu như \`${orders.order_id}\` vẫn giữ nguyên. Điều này giúp developer cải thiện tên hiển thị mà không phải đổi toàn bộ logic SQL.

Nếu đổi tên kỹ thuật của field, cần cân nhắc \`alias\` để hỗ trợ các URL hoặc truy vấn đã lưu dùng tên cũ. Không dùng label thay cho quy trình quản lý thay đổi tên field.

## 4. Viết description giúp người dùng hiểu định nghĩa

Tham số \`description\` thêm giải thích cho dimension, dimension group, measure, filter hoặc parameter.

Looker hiển thị mô tả khi người dùng mở biểu tượng thông tin bên cạnh field trong Field Picker. Mô tả cũng có thể xuất hiện khi người dùng di chuột lên tên cột trong bảng kết quả của Explore, Look hoặc dashboard.

Ví dụ:

~~~lookml
measure: net_sales {
  label: "Doanh thu thuần"
  description: "Tổng giá trị bán hàng sau giảm giá và hoàn trả đã ghi nhận. Đơn vị: VND. Không bao gồm thuế và phí vận chuyển."
  type: sum
  sql: ${TABLE}.net_sales ;;
}
~~~

Một mô tả tốt giúp người dùng hiểu metric mà không phải hỏi developer.

### 4.1. Nội dung nên có trong description của measure

Với measure quan trọng, hãy mô tả:

1. Đối tượng được tính.
2. Công thức hoặc logic nghiệp vụ.
3. Phạm vi bao gồm và loại trừ.
4. Đơn vị đo và tiền tệ.
5. Grain hoặc khóa đếm nếu có thể gây hiểu nhầm.
6. Phạm vi thời gian hoặc múi giờ liên quan.
7. Các giới hạn cần biết khi phân tích.

Ví dụ mô tả **Số đơn hàng**:

> Đếm số Order ID duy nhất có trong tập dữ liệu sau khi áp dụng bộ lọc của Explore. Đơn đã hủy vẫn được tính nếu không lọc trạng thái. Không dùng chỉ số này để đếm số dòng sản phẩm.

Ví dụ mô tả **Doanh thu thuần**:

> Tổng Net Sales theo định nghĩa Finance: doanh thu sau chiết khấu và hoàn trả đã ghi nhận, chưa gồm thuế và phí vận chuyển. Đơn vị VND. Thời điểm ghi nhận theo ngày hạch toán.

Không nên viết mô tả chung chung như “Tổng doanh thu” nếu doanh nghiệp có nhiều định nghĩa doanh thu khác nhau.

### 4.2. Description cho dimension

Mô tả dimension cần giải thích:

- Giá trị đại diện cho điều gì.
- Khác gì với các dimension có tên gần giống.
- Có mã kỹ thuật hay giá trị hiển thị.
- Có bao gồm trạng thái lịch sử hay chỉ trạng thái hiện tại.
- Có quy tắc chuẩn hóa, mapping hoặc xử lý NULL không.

Ví dụ:

~~~lookml
dimension: customer_segment {
  label: "Phân khúc khách hàng"
  description: "Phân khúc hiện tại của khách hàng theo quy tắc phân nhóm do CRM quản lý. Khách hàng chưa được phân loại có giá trị Chưa xác định."
  type: string
  sql: ${TABLE}.customer_segment ;;
}
~~~

### 4.3. Description cho dimension group

Với trường ngày giờ, cần giải thích sự kiện đang được ghi nhận:

- Ngày tạo đơn.
- Ngày thanh toán.
- Ngày giao hàng.
- Ngày ghi nhận doanh thu.
- Ngày cập nhật trạng thái.

Không dùng chung label **Ngày** cho nhiều sự kiện nếu người dùng có thể chọn nhầm. Hãy nêu rõ sự kiện và múi giờ khi có ảnh hưởng tới kỳ báo cáo.

Looker hiển thị mô tả của dimension group một lần cho cả nhóm timeframe, vì vậy nội dung cần giải thích được toàn bộ nhóm.

## 5. Phân biệt label, description và SQL

Ba thuộc tính thường bị nhầm:

| Thuộc tính | Chức năng | Có đổi dữ liệu nguồn không? |
|---|---|---|
| \`label\` | Đổi tên hiển thị. | Không. |
| \`description\` | Giải thích ý nghĩa field. | Không. |
| \`sql\` | Xác định biểu thức SQL dùng để tạo field. | Không ghi lại dữ liệu nguồn; quyết định cách truy vấn. |

Ví dụ:

~~~lookml
dimension: net_sales_amount {
  label: "Doanh thu thuần"
  description: "Giá trị doanh thu thuần ở cấp dòng dữ liệu nguồn, đơn vị VND."
  type: number
  sql: ${TABLE}.net_sales_amount ;;
}
~~~

Trong ví dụ:

- Tên kỹ thuật là \`net_sales_amount\`.
- Tên người dùng nhìn thấy là **Doanh thu thuần**.
- Mô tả giải thích đơn vị và grain.
- SQL lấy giá trị từ cột \`net_sales_amount\`.

Nếu công thức SQL sai, label và description đẹp không làm số liệu đúng. Nếu label sai, SQL vẫn có thể đúng nhưng người dùng dễ chọn nhầm. Lớp ngữ nghĩa cần đúng cả logic lẫn cách trình bày.

## 6. Đặt label cho view

Tham số \`label\` ở cấp view thay đổi tên view hiển thị trong Field Picker.

Ví dụ:

~~~lookml
view: inventory_items {
  label: "Sản phẩm tồn kho"
  sql_table_name: inventory.inventory_items ;;
}
~~~

Looker hiển thị view dưới tên **Sản phẩm tồn kho**, nhưng trong LookML developer vẫn tham chiếu bằng tên view \`inventory_items\`.

Khác biệt quan trọng: label ở cấp view ảnh hưởng đến tất cả Explore sử dụng view đó. Vì vậy, chỉ đặt label chung nếu cách gọi này đúng trong mọi ngữ cảnh.

Nếu cùng một view được dùng trong nhiều Explore với ý nghĩa khác nhau, có thể cân nhắc \`view_label\` ở cấp join hoặc field để điều chỉnh cách tổ chức theo từng Explore.

## 7. Dùng view_label để tổ chức các nhóm view

\`view_label\` có thể xuất hiện ở nhiều cấp:

- Trong Explore: đổi tên nhóm field của view gốc trong Explore đó.
- Trong join: đưa field của view được join dưới một heading khác.
- Trong field: đưa riêng field đó dưới một heading trong Field Picker.

### 7.1. View label ở join

Ví dụ Explore đơn hàng join Customers:

~~~lookml
explore: orders {
  join: customers {
    view_label: "Thông tin khách hàng"
    type: left_outer
    relationship: many_to_one
    sql_on: ${orders.customer_id} = ${customers.id} ;;
  }
}
~~~

Field từ view \`customers\` được hiển thị dưới heading **Thông tin khách hàng** trong Explore này.

Nếu không khai báo \`view_label\` cho join, heading thường lấy từ tên view được join.

### 7.2. View label ở field

Nếu một view lớn chứa nhiều nhóm thuộc tính, có thể đưa một số field vào heading riêng:

~~~lookml
dimension: customer_region {
  label: "Khu vực khách hàng"
  view_label: "Địa lý"
  type: string
  sql: ${TABLE}.customer_region ;;
}
~~~

Field vẫn thuộc view gốc và được tham chiếu theo tên kỹ thuật bình thường. \`view_label\` chỉ thay đổi vị trí hiển thị trong Field Picker.

### 7.3. Khi nào dùng label view và khi nào dùng view_label?

| Nhu cầu | Cách dùng |
|---|---|
| Đổi tên view trong tất cả Explore sử dụng view | \`label\` ở view. |
| Đổi tên view gốc trong một Explore cụ thể | \`view_label\` ở Explore. |
| Đổi heading của một view được join trong Explore | \`view_label\` ở join. |
| Chỉ chuyển một vài field sang heading khác | \`view_label\` ở field. |

Tránh đặt nhiều heading gần giống nhau như **Thông tin khách hàng**, **Dữ liệu khách hàng**, **Khách hàng** nếu chúng không có ranh giới rõ ràng.

## 8. Dùng group_label để gom các trường liên quan

\`group_label\` gom các field thành một nhóm có thể mở rộng trong Field Picker.

Ví dụ các trường địa lý:

~~~lookml
dimension: city {
  label: "Thành phố"
  group_label: "Địa lý"
  type: string
  sql: ${TABLE}.city ;;
}

dimension: state {
  label: "Tỉnh / Bang"
  group_label: "Địa lý"
  type: string
  sql: ${TABLE}.state ;;
}

dimension: country {
  label: "Quốc gia"
  group_label: "Địa lý"
  type: string
  sql: ${TABLE}.country ;;
}
~~~

Trong Field Picker, ba trường được gom dưới nhóm **Địa lý** thay vì xuất hiện riêng lẻ theo thứ tự alphabet.

### 8.1. Chọn nhóm theo câu hỏi người dùng

Ví dụ các nhóm phù hợp cho một view Orders:

- **Địa lý:** thành phố, tỉnh, quốc gia, vùng.
- **Trạng thái đơn hàng:** trạng thái hiện tại, trạng thái thanh toán, trạng thái giao hàng.
- **Thời gian:** ngày đặt, ngày thanh toán, ngày giao.
- **Kênh bán:** kênh, cửa hàng, nền tảng.
- **Khách hàng:** phân khúc, nhóm khách, loại khách.

Nhóm nên phản ánh cách người dùng tìm trường. Không tạo nhóm chỉ để gom mọi trường còn lại vào **Khác** nếu nhóm đó không giúp định hướng.

### 8.2. Giới hạn của group_label

- \`group_label\` tạo nhóm trong một view của Field Picker.
- Cần có ít nhất một field mang group label thì nhóm mới xuất hiện.
- Dimension và measure vẫn được phân loại riêng trong view; không thể gom dimension và measure vào cùng một nhóm dropdown như thể chúng cùng loại.
- Có thể dùng \`group_item_label\` để rút gọn tên từng field bên trong nhóm.

Với các field thuộc nhiều view đã join, hãy cân nhắc \`view_label\` để tổ chức heading trước; \`group_label\` giúp nhóm field trong phạm vi view tương ứng.

## 9. Dùng group_item_label để rút gọn tên trong nhóm

Khi heading đã nêu rõ ngữ cảnh, tên từng field không cần lặp lại cùng một cụm từ.

Ví dụ nếu nhóm tên **Địa lý giao hàng**, các field có thể hiển thị:

- Thành phố.
- Tỉnh / Bang.
- Quốc gia.

Thay vì lặp lại:

- Thành phố giao hàng.
- Tỉnh / Bang giao hàng.
- Quốc gia giao hàng.

LookML:

~~~lookml
dimension: shipping_city {
  label: "Thành phố giao hàng"
  group_label: "Địa lý giao hàng"
  group_item_label: "Thành phố"
  type: string
  sql: ${TABLE}.shipping_city ;;
}

dimension: shipping_state {
  label: "Tỉnh / Bang giao hàng"
  group_label: "Địa lý giao hàng"
  group_item_label: "Tỉnh / Bang"
  type: string
  sql: ${TABLE}.shipping_state ;;
}

dimension: shipping_country {
  label: "Quốc gia giao hàng"
  group_label: "Địa lý giao hàng"
  group_item_label: "Quốc gia"
  type: string
  sql: ${TABLE}.shipping_country ;;
}
~~~

\`group_item_label\` chỉ thay đổi cách field xuất hiện bên dưới group label. Tên kỹ thuật và tham chiếu LookML không đổi.

Chỉ rút gọn khi heading đủ rõ. Nếu nhóm quá chung như **Thông tin**, tên **Thành phố** có thể không cho người dùng biết đó là thành phố giao hàng, thành phố khách hàng hay thành phố cửa hàng.

## 10. Dùng hidden để làm gọn Field Picker

Tham số \`hidden: yes\` ẩn field khỏi Field Picker.

Ví dụ khóa kỹ thuật:

~~~lookml
dimension: order_id {
  hidden: yes
  primary_key: yes
  type: string
  sql: ${TABLE}.order_id ;;
}
~~~

Field vẫn có thể được sử dụng trong LookML, join hoặc các phép tính khác theo cấu hình. Ẩn field giúp người dùng không phải nhìn thấy các trường kỹ thuật không cần chọn thường xuyên.

### 10.1. Khi nào nên ẩn?

Có thể ẩn:

- Khóa nội bộ chỉ phục vụ join hoặc primary key.
- Timestamp cập nhật kỹ thuật.
- Cột ETL hoặc ingestion.
- Cột raw trùng với dimension đã chuẩn hóa.
- Trường trung gian chỉ dùng để tính measure.
- Field không phù hợp với nhóm người dùng của Explore.

Không nên ẩn trường chỉ vì tên chưa đẹp. Nếu người dùng thực sự cần phân tích theo trường đó, hãy đặt label và description phù hợp.

### 10.2. fields_hidden_by_default

Nếu view có rất nhiều cột kỹ thuật và chỉ một số field được công bố, có thể đặt:

~~~lookml
view: raw_orders {
  fields_hidden_by_default: yes

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: order_status {
    hidden: no
    label: "Trạng thái đơn hàng"
    type: string
    sql: ${TABLE}.order_status ;;
  }

  measure: order_count {
    hidden: no
    label: "Số đơn hàng"
    type: count
  }
}
~~~

Trong ví dụ, các field mặc định bị ẩn. \`order_status\` và \`order_count\` được công bố rõ bằng \`hidden: no\`; khóa order_id vẫn ẩn.

Chỉ dùng cách này khi phần lớn field thực sự không dành cho người dùng. Nếu phần lớn field đều hữu ích, đặt \`hidden: yes\` cho từng field kỹ thuật sẽ dễ hiểu hơn.

### 10.3. Hidden không phải bảo mật

\`hidden\` là thuộc tính trình bày, không phải cơ chế bảo vệ dữ liệu. Field ẩn vẫn có thể được truy cập qua một số đường dẫn hoặc ngữ cảnh Looker, và không nên dùng nó để che dữ liệu nhạy cảm.

Muốn bảo vệ dữ liệu cần dùng quyền truy cập, access grants, access filters, user attributes, model permissions hoặc kiểm soát ở database theo thiết kế bảo mật của tổ chức.

## 11. Dùng fields để giới hạn field theo từng Explore hoặc join

Tham số \`fields\` giúp xác định field nào được đưa vào Field Picker của một Explore hoặc join.

Khác với \`hidden\` ở cấp field, \`fields\` có thể áp dụng theo từng Explore. Một field có thể hữu ích trong Explore chuyên sâu nhưng không cần xuất hiện trong Explore dành cho người dùng phổ thông.

Ví dụ chỉ công bố một nhóm field trong Explore Orders:

~~~lookml
explore: orders {
  fields: [
    orders.order_status,
    orders.created_date,
    orders.order_count,
    orders.net_sales,
    customers.customer_name,
    customers.customer_segment
  ]
}
~~~

Khi có \`fields\`, chỉ các field được liệt kê được phơi bày trong Field Picker của Explore đó.

### 11.1. Dùng ALL_FIELDS* để loại trừ một số field

Nếu muốn giữ hầu hết field và chỉ loại một số trường:

~~~lookml
explore: orders {
  fields: [
    ALL_FIELDS*,
    -orders.internal_note,
    -orders.raw_payload,
    -customers.private_comment
  ]
}
~~~

Cách này phù hợp khi model có nhiều field nhưng chỉ một số ít không nên xuất hiện trong Explore.

### 11.2. Chọn giữa fields và hidden

| Nhu cầu | Cách phù hợp |
|---|---|
| Ẩn field khỏi mọi Explore dùng view đó | \`hidden: yes\` ở field. |
| Mặc định ẩn phần lớn field của view | \`fields_hidden_by_default: yes\` ở view. |
| Chỉ cho phép một danh sách field trong Explore | \`fields\` ở Explore. |
| Loại vài field khỏi một Explore | \`fields\` kết hợp \`ALL_FIELDS*\` và dấu trừ. |
| Ẩn dữ liệu nhạy cảm | Dùng cơ chế bảo mật, không dùng hidden hoặc fields như ranh giới bảo mật. |

Khi một field không xuất hiện, hãy kiểm tra cả ba lớp: field hidden, view fields_hidden_by_default và danh sách fields của Explore/join.

## 12. Chuẩn hóa label và description cho measure

Measure là nơi dễ gây nhầm lẫn vì tên kỹ thuật thường ngắn và nhiều view có measure mặc định cùng tên.

Ví dụ không tốt:

- Count.
- Total.
- Average.
- Revenue.
- Percent.

Ví dụ rõ hơn:

- Số đơn hàng.
- Số dòng sản phẩm.
- Tổng doanh thu thuần.
- Giá trị đơn hàng trung bình.
- Tỷ lệ đơn hàng bị hủy.

### 12.1. Tên measure cần chỉ rõ đối tượng

~~~lookml
measure: order_count {
  label: "Số đơn hàng"
  description: "Đếm số đơn hàng theo khóa Order ID. Không phải số dòng sản phẩm trong đơn."
  type: count
}

measure: item_count {
  label: "Số dòng sản phẩm"
  description: "Đếm số dòng Order Item. Một đơn hàng có thể có nhiều dòng sản phẩm."
  type: count
}
~~~

Nếu chỉ để cả hai measure là **Count**, người dùng dễ cộng hoặc so sánh nhầm.

### 12.2. Tên tỷ lệ cần chỉ rõ mẫu số

Ví dụ:

~~~lookml
measure: cancellation_rate {
  label: "Tỷ lệ đơn hàng bị hủy"
  description: "Số đơn bị hủy chia cho tổng số đơn trong phạm vi filter hiện tại. Kiểm tra định nghĩa trạng thái hủy trước khi so sánh giữa các kênh."
  type: number
  sql: ${cancelled_orders} / NULLIF(${order_count}, 0) ;;
  value_format_name: percent_2
}
~~~

Đoạn code minh họa cách đặt tên và mô tả; công thức measure cần phù hợp với quy tắc aggregation và dialect của project. Trong LookML thực tế, nên thiết kế measure tử số và mẫu số riêng, sau đó kiểm tra cách Looker tổng hợp tỷ lệ ở từng grain. Không dùng \`type: number\` như cách mặc định cho mọi phép chia nếu cần xử lý aggregation.

### 12.3. Định dạng giá trị cũng là một phần của trải nghiệm

Tên **Doanh thu thuần** nên đi kèm đơn vị và định dạng rõ:

- Tiền tệ: ký hiệu hoặc đơn vị VND.
- Tỷ lệ: phần trăm.
- Số lượng: số nguyên hoặc số thập phân phù hợp.
- Biên lợi nhuận: phần trăm với độ chính xác đã thống nhất.

Dùng \`value_format\` hoặc \`value_format_name\` để định dạng số theo chuẩn của model. Label không thể thay thế định dạng giá trị.

## 13. Tổ chức dimension group thời gian

Một dimension group tạo nhiều timeframe từ cùng một trường thời gian, ví dụ ngày, tuần, tháng, quý và năm.

Ví dụ:

~~~lookml
dimension_group: order_created {
  label: "Ngày đặt hàng"
  description: "Thời điểm đơn hàng được tạo trong hệ thống. Các timeframe được quy đổi theo timezone của model hoặc cấu hình truy vấn."
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
~~~

Người dùng có thể chọn:

- Ngày đặt hàng.
- Tuần đặt hàng.
- Tháng đặt hàng.
- Quý đặt hàng.
- Năm đặt hàng.

Không tạo các field riêng lẻ như \`order_created_month\`, \`order_created_year\` nếu dimension group đã đáp ứng nhu cầu. Dimension group giữ các timeframe liên quan trong một nhóm có ý nghĩa.

### 13.1. Phân biệt các loại ngày

Trong mô hình Sales có thể có:

- Ngày tạo đơn.
- Ngày thanh toán.
- Ngày giao hàng.
- Ngày ghi nhận doanh thu.
- Ngày hoàn tiền.

Không đặt tất cả dưới tên **Ngày**. Người dùng có thể chọn nhầm ngày tạo đơn khi cần báo cáo doanh thu ghi nhận.

## 14. Tổ chức field theo tác vụ và domain

Field Picker nên phản ánh cách người dùng đặt câu hỏi, không chỉ phản ánh cấu trúc vật lý của database.

Ví dụ Explore Sales:

| Nhóm hiển thị | Field |
|---|---|
| Đơn hàng | Mã đơn hàng, Trạng thái đơn hàng, Ngày đặt hàng |
| Khách hàng | Tên khách hàng, Phân khúc khách hàng, Khách hàng mới? |
| Sản phẩm | Tên sản phẩm, Danh mục sản phẩm, Thương hiệu |
| Địa lý | Thành phố, Tỉnh / Bang, Quốc gia |
| Doanh thu | Doanh thu gộp, Giảm giá, Doanh thu thuần |
| Hiệu suất | Số đơn hàng, Giá trị đơn hàng trung bình, Tỷ lệ hủy |

Các nhóm cần dựa trên cách tổ chức field thực tế của view và join. Nếu dữ liệu địa lý đến từ nhiều view, có thể dùng view_label để gom heading hợp lý, sau đó dùng group_label trong từng view khi cần.

### 14.1. Không tạo quá nhiều nhóm

Nếu một view chỉ có mười field, không nhất thiết tạo mười nhóm. Mỗi nhóm nên giúp người dùng tìm nhanh một tập field có quan hệ.

Một quy tắc thực hành:

- Nhóm theo đối tượng hoặc câu hỏi nghiệp vụ.
- Dùng cùng một tên nhóm cho các field có cùng ngữ cảnh.
- Không tạo nhóm chỉ có một field trừ khi field đó thực sự là một khái niệm riêng.
- Tránh tên nhóm quá chung như **Thông tin khác**.
- Tránh lặp tên view trong group label nếu heading đã cung cấp ngữ cảnh.

## 15. Tạo field set và drill_fields để người dùng xem chi tiết

Tự phục vụ không chỉ là chọn field. Người dùng thường muốn đi từ một KPI tổng hợp xuống các dòng chi tiết để hiểu điều gì tạo ra con số đó.

LookML hỗ trợ:

- \`set\`: định nghĩa danh sách field có thể tái sử dụng.
- \`drill_fields\`: xác định field xuất hiện khi người dùng drill vào measure hoặc dimension.

Ví dụ:

~~~lookml
view: orders {
  set: order_detail_fields {
    fields: [
      order_id,
      created_date,
      order_status,
      customer_id,
      net_sales
    ]
  }

  measure: order_count {
    label: "Số đơn hàng"
    type: count
    drill_fields: [order_detail_fields*]
  }
}
~~~

Khi người dùng drill vào **Số đơn hàng**, Looker có thể hiển thị danh sách field chi tiết theo set đã khai báo.

### 15.1. Chọn drill fields có ích

Drill fields nên trả lời câu hỏi tiếp theo của người dùng:

- Đơn hàng nào tạo ra con số này?
- Khách hàng nào đóng góp doanh thu?
- Sản phẩm nào có tỷ lệ hoàn cao?
- Cửa hàng nào có nhiều đơn bị hủy?

Không đưa mọi cột vào drill. Danh sách quá dài làm người dùng khó đọc và có thể phơi bày thông tin không cần thiết.

### 15.2. Dùng set để tái sử dụng

Một set có thể được tham chiếu bởi nhiều measure hoặc set khác. Nếu nhiều measure cần cùng một danh sách chi tiết, định nghĩa một set giúp giảm lặp mã và giữ trải nghiệm drill nhất quán.

Set không phải một field hiển thị độc lập trong Field Picker; nó là danh sách field được tái sử dụng trong những tham số cần danh sách.

## 16. Tổ chức label cho Explore menu

Explore menu và Field Picker là hai khu vực khác nhau.

Ở Explore menu, người dùng chọn tập dữ liệu bắt đầu. LookML có các tham số:

- \`label\` của model: đổi tên model trong menu.
- \`label\` của Explore: đổi tên Explore.
- \`group_label\` của Explore: nhóm nhiều Explore dưới một heading.
- \`description\` của Explore: giải thích mục đích và đối tượng sử dụng.
- \`hidden\` của Explore: ẩn Explore khỏi menu.

Ví dụ:

~~~lookml
explore: orders {
  label: "Phân tích đơn hàng"
  group_label: "Bán hàng"
  description: "Dành cho Sales Operations phân tích đơn hàng, doanh thu và khách hàng theo thời gian, khu vực và kênh bán."
}
~~~

Không dùng \`group_label\` của Explore để nhầm với \`group_label\` của field. Một tham số tổ chức Explore menu, tham số kia tổ chức field trong Field Picker.

### 16.1. Mô tả Explore cần nói rõ phạm vi

Một Explore description nên nêu:

- Dùng để trả lời câu hỏi nào.
- Ai nên sử dụng.
- Những đối tượng chính có trong Explore.
- Measure quan trọng.
- Các giới hạn hoặc lưu ý về grain.

Ví dụ: Explore Orders dùng cho phân tích đơn hàng, nhưng doanh thu theo sản phẩm nên lấy measure ở grain Order Items. Nếu không ghi rõ, người dùng có thể dùng measure cấp đơn theo Product và hiểu nhầm cách cộng tổng.

## 17. Ví dụ hoàn chỉnh: thiết kế Field Picker cho Sales

Giả sử có hai view:

- Orders: một dòng cho mỗi đơn hàng.
- Customers: một dòng cho mỗi khách hàng.

Mục tiêu là tạo Explore dễ dùng cho nhóm Sales Operations.

### 17.1. View Orders

~~~lookml
view: orders {
  label: "Đơn hàng"
  sql_table_name: sales_mart.orders ;;

  dimension: order_id {
    primary_key: yes
    hidden: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    hidden: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: order_status {
    label: "Trạng thái đơn hàng"
    description: "Trạng thái hiện tại của đơn hàng theo hệ thống vận hành. Dùng trường này khi cần lọc đơn đã xác nhận, đã giao hoặc đã hủy."
    type: string
    sql: ${TABLE}.order_status ;;
  }

  dimension_group: created {
    label: "Ngày đặt hàng"
    description: "Thời điểm đơn hàng được tạo. Chọn timeframe phù hợp với kỳ phân tích."
    type: time
    timeframes: [date, week, month, quarter, year]
    sql: ${TABLE}.created_at ;;
  }

  dimension: net_sales_amount {
    hidden: yes
    type: number
    sql: ${TABLE}.net_sales_amount ;;
  }

  measure: order_count {
    label: "Số đơn hàng"
    description: "Đếm đơn hàng theo Order ID. Một đơn hàng có thể có nhiều dòng sản phẩm."
    type: count
    drill_fields: [order_detail_fields*]
  }

  measure: net_sales {
    label: "Doanh thu thuần"
    description: "Tổng doanh thu thuần theo định nghĩa Finance đã phê duyệt. Đơn vị VND; kiểm tra phạm vi hoàn trả và thuế trong tài liệu KPI."
    type: sum
    sql: ${net_sales_amount} ;;
    value_format: "#,##0"
  }

  set: order_detail_fields {
    fields: [
      order_id,
      created_date,
      order_status,
      customer_id,
      net_sales_amount
    ]
  }
}
~~~

Trong ví dụ, khóa và cột số trung gian được ẩn. Người dùng vẫn có thể chọn trạng thái, ngày đặt hàng, số đơn và doanh thu thuần. Drill fields dùng set để hiển thị các cột chi tiết.

### 17.2. View Customers

~~~lookml
view: customers {
  label: "Khách hàng"
  sql_table_name: sales_mart.customers ;;

  dimension: id {
    primary_key: yes
    hidden: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }

  dimension: customer_name {
    label: "Tên khách hàng"
    description: "Tên hiển thị của khách hàng theo hồ sơ CRM."
    type: string
    sql: ${TABLE}.customer_name ;;
  }

  dimension: customer_segment {
    label: "Phân khúc khách hàng"
    description: "Phân khúc hiện tại do CRM quản lý. Không phải phân khúc lịch sử tại thời điểm đặt đơn."
    type: string
    sql: ${TABLE}.customer_segment ;;
  }

  dimension: city {
    label: "Thành phố khách hàng"
    group_label: "Địa lý khách hàng"
    group_item_label: "Thành phố"
    type: string
    sql: ${TABLE}.city ;;
  }

  dimension: country {
    label: "Quốc gia khách hàng"
    group_label: "Địa lý khách hàng"
    group_item_label: "Quốc gia"
    type: string
    sql: ${TABLE}.country ;;
  }
}
~~~

Các field địa lý được gom thành một nhóm và có tên ngắn bên trong nhóm. Tên kỹ thuật vẫn giữ nguyên để tham chiếu trong LookML.

### 17.3. Explore Orders

~~~lookml
explore: orders {
  label: "Phân tích đơn hàng"
  group_label: "Bán hàng"
  description: "Dành cho Sales Operations phân tích đơn hàng, doanh thu và khách hàng. Số đơn được tính theo Order ID; doanh thu thuần theo định nghĩa Finance."

  fields: [
    orders.order_status,
    orders.created_date,
    orders.created_month,
    orders.order_count,
    orders.net_sales,
    customers.customer_name,
    customers.customer_segment,
    customers.city,
    customers.country
  ]

  join: customers {
    view_label: "Khách hàng"
    type: left_outer
    relationship: many_to_one
    sql_on: ${orders.customer_id} = ${customers.id} ;;
  }
}
~~~

Danh sách \`fields\` giới hạn những trường được phơi bày trong Explore. Các field ID kỹ thuật vẫn có thể được dùng trong SQL hoặc join nhưng không cần xuất hiện trong danh sách chọn của người dùng.

Trước khi triển khai ví dụ, cần xác nhận:

- \`orders.order_id\` duy nhất ở grain Orders.
- \`customers.id\` duy nhất ở grain Customers.
- Quan hệ nhiều đơn hàng tới một khách hàng là đúng.
- Các timeframe được sinh ra từ dimension group có tên phù hợp với model.
- Định nghĩa Doanh thu thuần đã được Finance phê duyệt.
- Các field trong danh sách \`fields\` tồn tại và được include đúng.

## 18. Quản trị từ điển dữ liệu và chuẩn đặt tên

Khi số lượng Explore tăng, không nên để mỗi developer tự đặt label và description theo cách riêng.

Hãy duy trì một từ điển dữ liệu hoặc catalog nội bộ có các cột:

| Thuộc tính | Nội dung |
|---|---|
| Tên kỹ thuật | Field name trong LookML. |
| Tên hiển thị | Label bằng ngôn ngữ người dùng. |
| Loại field | Dimension, dimension group, measure, filter hoặc parameter. |
| Định nghĩa | Ý nghĩa nghiệp vụ và logic tính. |
| Grain | Cấp độ của dữ liệu hoặc đối tượng. |
| Đơn vị | VND, %, số lượng, ngày, giờ. |
| Phạm vi | Bao gồm và loại trừ những trường hợp nào. |
| Owner | Người chịu trách nhiệm định nghĩa. |
| Nguồn | View, bảng hoặc derived table. |
| Trạng thái | Draft, reviewed, approved hoặc deprecated theo quy trình tổ chức. |

### 18.1. Quy tắc tên hiển thị

Một bộ quy tắc hữu ích:

- Dùng tiếng Việt rõ nghĩa cho người dùng Việt Nam.
- Viết hoa và dấu câu nhất quán.
- Đưa đối tượng vào tên measure.
- Phân biệt giá trị gộp, thuần, trung bình và tỷ lệ.
- Nêu rõ ngày của sự kiện nào.
- Không dùng cùng một label cho hai khái niệm khác nhau trong cùng Explore.
- Không dùng tên kỹ thuật hoặc mã viết tắt nếu người dùng không hiểu.
- Duy trì cùng một label cho cùng một KPI giữa các Explore.

### 18.2. Quy tắc description

Description của metric quan trọng nên theo cấu trúc:

1. **Định nghĩa:** chỉ số đo điều gì?
2. **Công thức:** tính bằng cách nào?
3. **Population:** đối tượng nào được đưa vào?
4. **Thời gian:** dùng ngày nào và timezone nào?
5. **Đơn vị:** VND, phần trăm hay số lượng?
6. **Ngoại lệ:** loại trừ hủy, hoàn, dữ liệu thiếu hay không?
7. **Owner:** ai phê duyệt định nghĩa?

Không nhất thiết phải viết dài cho mọi dimension đơn giản. Mức chi tiết cần tương ứng với rủi ro người dùng hiểu sai.

## 19. Bảo toàn liên kết và tương thích khi đổi tên field

Đổi label thường ít ảnh hưởng đến tham chiếu LookML vì tên kỹ thuật không thay đổi. Đổi tên kỹ thuật của field có thể ảnh hưởng tới:

- Look hoặc dashboard đã lưu.
- URL truy vấn được chia sẻ.
- Drill fields.
- Filter mapping.
- Liquid references.
- Các model hoặc project phụ thuộc.

LookML hỗ trợ \`alias\` để giữ các tên cũ có thể xuất hiện trong URL của truy vấn sau khi field được đổi tên.

Quy trình đổi tên nên gồm:

1. Tìm các tham chiếu đến field.
2. Xác định nội dung đã lưu có thể bị ảnh hưởng.
3. Thử đổi trong Development Mode.
4. Dùng alias nếu cần hỗ trợ tên cũ.
5. Kiểm tra Explore, dashboard, Look và drill.
6. Review thay đổi trước khi deploy.
7. Thông báo nếu tên field thay đổi làm ảnh hưởng hướng dẫn người dùng.

Không đổi tên kỹ thuật chỉ để có label đẹp hơn. Hãy giữ tên kỹ thuật ổn định và dùng label khi mục tiêu chỉ là cải thiện hiển thị.

## 20. Kiểm thử Field Picker bằng tác vụ người dùng

Không thể đánh giá chất lượng lớp ngữ nghĩa chỉ bằng việc LookML validation thành công.

Hãy thử các tác vụ người dùng thực tế.

### 20.1. Test khả năng tìm field

Yêu cầu một nhân viên Sales:

1. Mở Explore Phân tích đơn hàng.
2. Tìm trường lọc trạng thái đơn.
3. Chọn tháng đặt hàng.
4. Thêm doanh thu thuần.
5. Nhóm theo phân khúc khách hàng.
6. Drill vào số đơn để xem chi tiết.

Quan sát:

- Người dùng có tìm được field trong thời gian hợp lý không?
- Có nhầm ngày đặt hàng với ngày giao hàng không?
- Có nhầm số đơn với số dòng sản phẩm không?
- Description có đủ giải thích để tự quyết định không?
- Nhóm field có phản ánh đúng cách người dùng tìm kiếm không?

### 20.2. Test hidden và fields

- Kiểm tra khóa kỹ thuật có bị ẩn đúng không.
- Kiểm tra field cần thiết có bị loại khỏi Explore không.
- Kiểm tra field set và drill fields có hiển thị đúng không.
- Kiểm tra field hidden có còn được dùng trong join và measure không.
- Kiểm tra người dùng không thể truy cập dữ liệu nhạy cảm chỉ vì field đã bị ẩn khỏi danh sách.

### 20.3. Test tính nhất quán

- Cùng KPI có cùng label ở các Explore liên quan.
- Description không mâu thuẫn với định nghĩa KPI đã phê duyệt.
- Đơn vị và định dạng số nhất quán.
- Nhóm địa lý, khách hàng, thời gian được đặt tên nhất quán.
- Explore description chỉ rõ mục đích và đối tượng sử dụng.

Ghi lại lỗi người dùng gặp phải và ưu tiên sửa các trường dễ gây hiểu sai số liệu trước.

## 21. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Field Picker hiển thị tên kỹ thuật khó hiểu | Chưa đặt label. | Dùng label theo thuật ngữ nghiệp vụ. |
| Nhiều field đều tên Count | Dùng tên mặc định cho các measure đếm khác nhau. | Đặt label chỉ rõ đối tượng được đếm. |
| Người dùng chọn nhầm measure | Label giống nhau hoặc thiếu mô tả. | Phân biệt tên và bổ sung description. |
| Người dùng hiểu sai doanh thu | Description không nói rõ giảm giá, hoàn trả, thuế hoặc phí. | Viết lại định nghĩa và phạm vi metric. |
| Field xuất hiện dưới view heading không phù hợp | Chưa dùng view_label hoặc dùng sai cấp. | Chọn view label ở field, join hoặc Explore. |
| Nhóm field không xuất hiện | Không có field mang group_label hoặc field bị giới hạn khỏi Explore. | Kiểm tra group_label, hidden và fields. |
| Tên trong nhóm vẫn quá dài | Chưa dùng group_item_label. | Đặt tên ngắn khi heading đã cung cấp ngữ cảnh. |
| Dimension và measure không gom cùng nhóm | Looker phân loại chúng thành hai loại riêng. | Thiết kế nhóm riêng cho dimension và measure. |
| Field kỹ thuật vẫn xuất hiện | Chưa đặt hidden hoặc chưa cấu hình fields. | Ẩn field hoặc giới hạn theo Explore. |
| Field bị mất trong Explore | hidden, fields_hidden_by_default hoặc fields whitelist đang loại field. | Kiểm tra cả ba lớp cấu hình. |
| Dùng hidden để bảo vệ dữ liệu | Nhầm thuộc tính trình bày với bảo mật. | Dùng quyền và access control phù hợp. |
| Drill hiển thị quá nhiều cột | drill_fields tham chiếu danh sách quá rộng. | Tạo set chi tiết theo tác vụ. |
| Đổi tên field làm hỏng URL cũ | Đổi tên kỹ thuật mà không xét nội dung đã lưu. | Dùng alias và kiểm tra liên kết cũ. |
| Các Explore dùng label khác nhau cho cùng KPI | Không có từ điển dữ liệu chung. | Chuẩn hóa label và owner ở cấp model/domain. |
| Field ngày không rõ sự kiện | Dùng tên chung như Date hoặc Created Date ở nhiều view. | Nêu rõ ngày đặt, ngày thanh toán, ngày giao. |

## 22. Bài tập độc lập: thiết kế Field Picker cho Sales

Một doanh nghiệp bán lẻ có Explore Orders với các dữ liệu:

| Tên cột nguồn | Ý nghĩa |
|---|---|
| order_id | Mã đơn hàng, duy nhất mỗi đơn. |
| customer_id | Mã khách hàng. |
| order_status | Trạng thái hiện tại của đơn. |
| created_at | Thời điểm tạo đơn, lưu timestamp. |
| net_sales_amount | Doanh thu thuần theo định nghĩa Finance, đơn vị VND. |
| customer_name | Tên khách hàng. |
| customer_segment | Phân khúc hiện tại từ CRM. |
| city | Thành phố của khách hàng. |
| country | Quốc gia của khách hàng. |
| raw_payload | JSON kỹ thuật nhận từ hệ thống nguồn. |
| updated_at | Timestamp cập nhật bản ghi gần nhất. |

Người dùng chính là Sales Operations và Regional Managers. Họ cần tự phân tích đơn hàng theo thời gian, khách hàng, phân khúc và địa lý. Họ không cần truy cập raw_payload hoặc khóa kỹ thuật trong Field Picker thông thường.

### 22.1. Yêu cầu

1. Đặt label cho các dimension và measure chính.
2. Viết description cho Doanh thu thuần và Số đơn hàng.
3. Tổ chức nhóm địa lý bằng group_label.
4. Dùng group_item_label để rút gọn tên các field địa lý.
5. Dùng dimension_group cho created_at.
6. Ẩn order_id, customer_id, raw_payload và updated_at khỏi Field Picker thông thường.
7. Thiết kế Explore description cho Sales Operations.
8. Dùng fields để chỉ công bố tập field phù hợp với Explore.
9. Đề xuất drill_fields cho Số đơn hàng.
10. Giải thích vì sao hidden không thay thế bảo mật.
11. Đề xuất cách bảo đảm cùng KPI có cùng label ở các Explore.
12. Viết checklist kiểm thử với người dùng cuối.

### 22.2. Đáp án tự đối chiếu

Một phương án có thể gồm:

| Field | Label | Tổ chức |
|---|---|---|
| order_status | Trạng thái đơn hàng | Đơn hàng |
| created_date | Ngày đặt hàng | Thời gian |
| created_month | Tháng đặt hàng | Thời gian |
| order_count | Số đơn hàng | Chỉ số đơn hàng |
| net_sales | Doanh thu thuần | Chỉ số doanh thu |
| customer_name | Tên khách hàng | Khách hàng |
| customer_segment | Phân khúc khách hàng | Khách hàng |
| city | Thành phố | Địa lý khách hàng |
| country | Quốc gia | Địa lý khách hàng |

Description của Doanh thu thuần cần nêu rõ phạm vi giảm giá, hoàn trả, thuế, phí và đơn vị VND. Description của Số đơn hàng cần nói rõ đếm Order ID và phân biệt với số dòng sản phẩm.

Các khóa và raw_payload có thể ẩn khỏi Field Picker. Nếu cần giới hạn field cho Explore, dùng \`fields\` để công bố danh sách đã chọn. Nếu dữ liệu nhạy cảm, cần access control riêng.

Drill fields nên đưa ra mã đơn hàng, ngày đặt, trạng thái, khách hàng và giá trị thuần cần thiết để người dùng xác minh kết quả.

## 23. Checklist nghiệm thu lớp ngữ nghĩa

### Tên và mô tả

- [ ] Tên kỹ thuật và label có vai trò rõ ràng.
- [ ] Label dùng thuật ngữ nghiệp vụ thống nhất.
- [ ] Không có nhiều field dễ nhầm vì cùng label.
- [ ] Measure nêu rõ đối tượng được đếm hoặc tổng hợp.
- [ ] Tỷ lệ có tên thể hiện quan hệ giữa tử số và mẫu số.
- [ ] Description giải thích công thức và phạm vi quan trọng.
- [ ] Đơn vị, tiền tệ, timeframe và timezone được mô tả khi cần.

### Tổ chức Field Picker

- [ ] View label phù hợp với ngữ cảnh.
- [ ] Join view label không tạo heading trùng lặp.
- [ ] Group label phản ánh tác vụ người dùng.
- [ ] Group item label ngắn nhưng vẫn đủ ngữ cảnh.
- [ ] Dimension và measure được tổ chức đúng loại.
- [ ] Fields whitelist không vô tình loại field cần thiết.
- [ ] Hidden chỉ dùng cho mục đích trình bày.
- [ ] Explore label, group label và description rõ ràng.

### Tự phục vụ và quản trị

- [ ] Drill fields cung cấp đủ chi tiết để kiểm tra KPI.
- [ ] Set được tái sử dụng khi phù hợp.
- [ ] KPI dùng chung có label và description nhất quán.
- [ ] Có owner phê duyệt định nghĩa quan trọng.
- [ ] Đã kiểm thử Field Picker bằng người dùng đại diện.
- [ ] Đã kiểm tra các nội dung đã lưu sau khi đổi tên field.
- [ ] Không dùng hidden hoặc fields như cơ chế bảo mật.
- [ ] Có quy trình review metadata khi thêm hoặc đổi field.

## 24. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Google Cloud Looker hiện hành khi tổ chức Field Picker và metadata:

1. [Changing the Explore menu and field picker](https://docs.cloud.google.com/looker/docs/changing-explore-menu-and-field-picker) — cách thay đổi tên Explore, view, field và cách tổ chức Field Picker.
2. [Best practice: Create a positive experience for Looker users](https://docs.cloud.google.com/looker/docs/best-practices/how-to-create-a-positive-experience-for-looker-users) — tên field có ý nghĩa, nhóm field, giới hạn field và description.
3. [label (for fields)](https://docs.cloud.google.com/looker/docs/reference/param-field-label) — tên hiển thị của field.
4. [description (for fields)](https://docs.cloud.google.com/looker/docs/reference/param-field-description) — mô tả field trong Field Picker và kết quả.
5. [group_label (for fields)](https://docs.cloud.google.com/looker/docs/reference/param-field-group-label) — gom field vào nhóm.
6. [group_item_label](https://docs.cloud.google.com/looker/docs/reference/param-field-group-item-label) — tên field dưới group label.
7. [view_label (for fields)](https://docs.cloud.google.com/looker/docs/reference/param-field-view-label) — thay đổi heading của field trong Field Picker.
8. [hidden (for fields)](https://docs.cloud.google.com/looker/docs/reference/param-field-hidden) — ẩn field khỏi giao diện và giới hạn của hidden.
9. [fields_hidden_by_default](https://docs.cloud.google.com/looker/docs/reference/param-view-fields-hidden-by-default) — ẩn mặc định field trong view.
10. [set parameter](https://docs.cloud.google.com/looker/docs/reference/param-view-set) — tạo tập field tái sử dụng.
11. [Field parameters](https://docs.cloud.google.com/looker/docs/reference/param-field) — danh mục các tham số cấu hình field.

**Ghi nhớ:** Label giúp người dùng nhận ra field, description giúp họ hiểu định nghĩa, còn view_label và group_label giúp họ tìm đúng vị trí. Dùng fields và hidden để giữ Field Picker gọn, drill_fields và set để hỗ trợ đi từ KPI tới chi tiết. Lớp ngữ nghĩa tốt phải giúp người dùng tự chọn đúng trường và hiểu đúng con số; tên đẹp nhưng định nghĩa mơ hồ vẫn có thể dẫn tới quyết định sai.
