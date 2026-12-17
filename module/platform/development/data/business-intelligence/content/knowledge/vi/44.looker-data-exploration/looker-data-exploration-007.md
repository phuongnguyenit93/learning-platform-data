# Phân biệt phép tính khám phá cá nhân với measure dùng chung trong LookML

## Mục tiêu bài học

Looker cho phép người dùng tạo phép tính ngay trong Explore để trả lời một câu hỏi phân tích cụ thể. Người dùng có thể tạo custom dimension, custom measure hoặc table calculation mà không cần thay đổi LookML của dự án. Những phép tính này hữu ích khi thử nghiệm, kiểm tra giả thuyết hoặc phân tích ad hoc.

Khi một chỉ tiêu được dùng thường xuyên trong nhiều báo cáo, tổ chức cần định nghĩa nó trong LookML để mọi người sử dụng cùng một quy tắc. Measure LookML có tên, mô tả, kiểu tổng hợp, filter và logic được quản trị trong mô hình dữ liệu. Thay đổi được review và triển khai theo quy trình của dự án.

Bài học này hướng dẫn **phân biệt phép tính khám phá cá nhân với measure dùng chung trong LookML**. Bạn sẽ so sánh custom dimensions, custom measures và table calculations trong Explore với measure được định nghĩa trong LookML, xem chúng được tính ở giai đoạn nào, có thể tái sử dụng ra sao, khi nào nên dùng từng loại và cách chuyển một phép tính ad hoc thành định nghĩa KPI dùng chung.

Sau bài học, bạn có thể:

- Phân biệt dimension, measure, custom field và table calculation.
- Tạo custom dimension và custom measure trong Explore.
- Dùng table calculation để tính tỷ lệ hoặc phần trăm trên kết quả truy vấn.
- Giải thích custom dimension/measure tham gia SQL như thế nào.
- Giải thích table calculation được tính sau khi kết quả truy vấn trả về.
- Phân biệt phép tính trong một Explore với measure được định nghĩa trong LookML.
- Hiểu phạm vi lưu và tái sử dụng của custom fields trong Look hoặc dashboard đã lưu.
- Xác định quyền cần có để tạo custom fields và table calculations.
- Nhận diện giới hạn do row limit, filter, pivot và grain.
- Chuyển phép tính cá nhân thành measure LookML có định nghĩa rõ.
- Kiểm tra số liệu, filter, fanout và kết quả trước khi công bố KPI.

Bài thuộc chương **Khám phá dữ liệu trong Looker** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng Orders có một dòng cho mỗi Order ID. Mỗi dòng có Status, Region, Net Revenue và Revenue Eligible. Doanh thu được tính bằng triệu VND. Các measure và kết quả bên dưới là ví dụ để học cách phân biệt phép tính cá nhân với định nghĩa dùng chung; chính sách doanh thu thực tế phải do doanh nghiệp phê duyệt.

## 1. Các loại phép tính trong Explore và LookML

### 1.1. Custom dimension

Custom dimension tạo một trường phân loại hoặc tính toán ở cấp bản ghi cho truy vấn Explore hiện tại. Ví dụ gom các trạng thái nguồn thành nhóm Completed và Other.

Custom dimension có thể tham gia SQL được Looker tạo cho truy vấn. Nó có thể được dùng để nhóm hoặc lọc kết quả trong Explore, tùy loại biểu thức và khả năng của dialect.

### 1.2. Custom measure

Custom measure tạo một phép tổng hợp trong Explore, ví dụ Count Distinct Order ID, Sum Net Revenue, Average Order Amount hoặc số đơn có trạng thái completed.

Custom measure được thêm vào truy vấn Explore và được Looker xử lý theo lựa chọn trường, phép tổng hợp và filter của người dùng.

### 1.3. Table calculation

Table calculation tính trên các hàng kết quả mà Looker đã trả về. Ví dụ:

- Revenue của từng Region chia tổng Revenue của các Region đang hiển thị.
- Chênh lệch so với hàng trước.
- Tỷ lệ giữa hai measure đã được truy vấn.
- Running total trên tập kết quả.

Table calculation không phải measure SQL trong database. Nó hoạt động trên tập kết quả truy vấn, vì vậy có thể bị ảnh hưởng bởi row limit, sort, pivot và các hàng được trả về.

### 1.4. Measure LookML

Measure LookML được khai báo trong view file của mô hình dữ liệu. Ví dụ:

~~~lookml
measure: completed_order_count {
  label: "Completed Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
  description: "Số đơn hàng phân biệt có trạng thái completed."
}
~~~

Measure này trở thành một trường được mô hình hóa trong Explore sử dụng view tương ứng. Người dùng có thể chọn nó mà không cần tự viết lại logic filter và phép đếm.

## 2. So sánh phạm vi và cách thực thi

| Tiêu chí | Custom dimension | Custom measure | Table calculation | Measure LookML |
|---|---|---|---|---|
| Tạo ở đâu | Explore | Explore | Explore | LookML project |
| Mục đích | Phân loại hoặc tính trường ở cấp dữ liệu | Tổng hợp trong truy vấn | Tính trên kết quả trả về | Định nghĩa KPI dùng chung |
| Tham gia SQL | Thường có | Có | Không, tính sau truy vấn | Có |
| Phụ thuộc các field được chọn | Có | Có | Có, dựa trên kết quả query | Định nghĩa ở model, dùng trong Explore |
| Tái sử dụng | Trong nội dung Explore/Look đã lưu theo khả năng nền tảng | Trong nội dung Explore/Look đã lưu theo khả năng nền tảng | Trong query hoặc nội dung đã lưu | Các Explore dùng view/measure đó |
| Quản trị tập trung | Không | Không | Không | Có |
| Cần quyền chỉnh LookML | Không | Không | Không | Có |
| Phù hợp | Phân loại ad hoc | Thử nghiệm phép tổng hợp | Tỷ lệ, chênh lệch, thứ hạng trên kết quả | KPI chính thức, lặp lại |

Custom field hoặc table calculation có thể được lưu cùng một Look hay dashboard để giữ nguyên phân tích đã tạo. Điều đó không tự biến phép tính thành một field LookML dùng chung cho mọi Explore. Người khác có thể xem nội dung đã lưu nhưng không nhất thiết có thể tìm thấy hoặc tái sử dụng field đó như một measure chuẩn trong mọi truy vấn.

## 3. Bộ dữ liệu thực hành

Dùng bảng Orders:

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

Theo quy ước mẫu:

- Có 8 Order ID phân biệt.
- Có 5 đơn completed.
- Total eligible revenue = 7,45 triệu VND.
- Completed revenue = 7,75 triệu VND.
- North có eligible revenue 3,30 triệu VND.
- South có eligible revenue 2,65 triệu VND.
- East có eligible revenue 1,50 triệu VND.

O1006 là khoản hoàn trả được ghi nhận âm trong net revenue và vẫn nằm trong tập đủ điều kiện. Doanh nghiệp có thể dùng quy tắc khác; cần ghi rõ cách xử lý refund, cancellation, tax, shipping, discount và currency trước khi phát hành KPI.

## 4. Tạo custom dimension trong Explore

### 4.1. Khi nào nên dùng?

Giả sử người phân tích cần gom Status thành hai nhóm để kiểm tra nhanh:

- completed → Completed.
- Các trạng thái khác → Other.

Nếu đây là câu hỏi tạm thời của một lần phân tích, custom dimension phù hợp. Chưa cần yêu cầu thay đổi mô hình dùng chung.

### 4.2. Tạo custom dimension

Trong Explore Orders:

1. Mở danh sách field.
2. Chọn Custom Fields hoặc thao tác tạo custom dimension tùy giao diện.
3. Đặt tên Order Status Group.
4. Chọn loại Custom Dimension.
5. Dùng công thức phân loại theo Status.
6. Lưu field vào truy vấn hiện tại.

Ví dụ công thức:

~~~text
if(${orders.status} = "completed", "Completed", "Other")
~~~

Tên field và cú pháp hiển thị trong trình tạo custom field có thể khác theo phiên bản Looker. Dùng field reference được gợi ý trong giao diện, kiểm tra công thức và chạy truy vấn để xác nhận.

### 4.3. Dùng custom dimension

Kéo Order Status Group vào phần dữ liệu của Explore và thêm Order Count. Kết quả mẫu:

| Order Status Group | Order Count |
|---|---:|
| Completed | 5 |
| Other | 3 |
| **Tổng** | **8** |

Custom dimension tạo một cách phân loại phục vụ truy vấn này. Nó chưa phải danh mục trạng thái chuẩn được định nghĩa trong LookML.

### 4.4. Khi nào cần chuyển sang LookML?

Nếu nhiều nhóm cần cùng một cách phân loại, ví dụ dashboard vận hành, báo cáo doanh thu và báo cáo chăm sóc khách hàng đều dùng Order Status Group, hãy đề xuất dimension dùng chung trong LookML.

Nếu mỗi Explore tự tạo custom dimension riêng, logic có thể lệch nhau theo thời gian. Một nhóm có thể đưa refunded vào Other, nhóm khác lại gom refunded vào Completed, làm báo cáo không còn nhất quán.

## 5. Tạo custom measure trong Explore

### 5.1. Đếm đơn hoàn tất

Trong Explore, tạo custom measure:

- Field: Order ID.
- Aggregation: Count Distinct.
- Filter: Status = completed.
- Name: Completed Orders - Analysis.

Kết quả trên dữ liệu mẫu là 5.

Custom measure này phù hợp để thử nghiệm hoặc trả lời một câu hỏi tạm thời. Nếu đây là KPI chuẩn, hãy đưa logic vào LookML.

### 5.2. Tính doanh thu đủ điều kiện

Tạo custom measure:

- Field: Net Revenue.
- Aggregation: Sum.
- Filter: Revenue Eligible = yes.
- Name: Eligible Net Revenue - Analysis.

Kết quả là 7,45 triệu VND.

Nếu measure được dùng thường xuyên, nên định nghĩa trong LookML với label, description, filter và format thống nhất.

### 5.3. Tính doanh thu theo trạng thái

Người phân tích có thể tạo một custom measure tổng doanh thu rồi dùng filter Status = completed để trả lời câu hỏi riêng. Cần chú ý filter đó có thể tác động đến tất cả measure trong truy vấn, không chỉ một measure nếu được đặt ở cấp Explore.

Nếu cần một measure Completed Revenue độc lập, hãy tạo custom measure có filter riêng hoặc định nghĩa measure trong LookML. Đừng để người dùng phải nhớ tự thêm filter mỗi lần.

## 6. Dùng table calculation trên kết quả Explore

### 6.1. Tỷ trọng doanh thu theo Region

Chọn Region và Eligible Net Revenue trong Explore. Sau khi chạy truy vấn, tạo table calculation:

~~~text
${orders.eligible_net_revenue} / sum(${orders.eligible_net_revenue})
~~~

Đặt tên Revenue Share of Returned Results và định dạng Percentage.

Với dữ liệu mẫu:

| Region | Eligible Net Revenue | Revenue Share |
|---|---:|---:|
| North | 3,30 | 44,30% |
| South | 2,65 | 35,57% |
| East | 1,50 | 20,13% |
| **Tổng** | **7,45** | **100,00%** |

Công thức tính tỷ trọng trên các hàng Region đang có trong kết quả trả về. Nếu người dùng lọc Region hoặc query trả về một phần danh sách, mẫu số có thể thay đổi.

### 6.2. Vì sao đây là table calculation?

Looker đã truy vấn Eligible Net Revenue theo Region trước. Table calculation lấy các giá trị kết quả rồi chia từng Region cho tổng các giá trị được trả về.

Nó không tạo một measure SQL mới trong warehouse. Nếu truy vấn chỉ trả về North và South, table calculation có thể tính tỷ trọng trên hai vùng đó, không tự khôi phục East đã bị loại khỏi kết quả.

### 6.3. Tính AOV trên kết quả

Nếu Explore trả về Completed Revenue và Completed Order Count theo Region, có thể tạo table calculation:

~~~text
${orders.completed_revenue} / ${orders.completed_order_count}
~~~

Kết quả cho từng Region:

| Region | Completed Revenue | Completed Orders | AOV |
|---|---:|---:|---:|
| North | 3,60 | 2 | 1,80 |
| South | 2,65 | 2 | 1,325 |
| East | 1,50 | 1 | 1,50 |

Tổng công ty được tính riêng từ tổng Completed Revenue chia tổng Completed Orders: 7,75 / 5 = 1,55 triệu VND. Không lấy trung bình không trọng số của AOV ba vùng.

Không lấy trung bình đơn giản của ba AOV theo Region để tạo AOV toàn công ty. AOV tổng phải bằng tổng Completed Revenue chia tổng Completed Orders.

### 6.4. Lưu ý row limit và pivot

Table calculation chỉ nhìn thấy dữ liệu được trả về từ truy vấn. Nếu Explore có row limit hoặc chỉ trả về Top N Region, table calculation tính trên tập hàng đó.

Nếu pivot dữ liệu, thứ tự và cấu trúc cột có thể ảnh hưởng phép tính. Khi dùng table calculation cho KPI, kiểm tra:

- Query có trả đủ các hàng cần thiết không?
- Có row limit không?
- Có filter loại bớt hàng trước table calculation không?
- Sort có ổn định không?
- Pivot có làm thay đổi cách tham chiếu cột không?
- Total row được tính theo quy tắc nào?

Không dùng table calculation trên kết quả bị giới hạn để tạo KPI toàn bộ doanh nghiệp nếu chưa bảo đảm query trả đủ phạm vi.

## 7. Measure dùng chung trong LookML

### 7.1. Khi nào cần LookML?

Dùng LookML khi một chỉ tiêu:

- Được dùng trong nhiều dashboard hoặc Explore.
- Có định nghĩa nghiệp vụ cần thống nhất.
- Phải được kiểm tra và review.
- Cần mô tả, format và filter mặc định.
- Là KPI chính thức dùng trong báo cáo quản trị.
- Có rủi ro sai số nếu người dùng tự viết lại.

### 7.2. Định nghĩa Order Count

Trong view orders:

~~~lookml
measure: order_count {
  label: "Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  value_format_name: decimal_0
  description: "Số Order ID phân biệt trong phạm vi filter hiện tại."
}
~~~

### 7.3. Định nghĩa Completed Order Count

~~~lookml
measure: completed_order_count {
  label: "Completed Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
  value_format_name: decimal_0
  description: "Số đơn hàng phân biệt có trạng thái completed."
}
~~~

### 7.4. Định nghĩa Eligible Net Revenue

~~~lookml
measure: eligible_net_revenue {
  label: "Eligible Net Revenue"
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [revenue_eligible: "yes"]
  value_format_name: decimal_2
  description: "Tổng net revenue của các đơn đủ điều kiện theo chính sách doanh thu."
}
~~~

Measure này gom logic filter vào mô hình. Người dùng không cần tự thêm Revenue Eligible = yes mỗi lần chọn measure.

### 7.5. Định nghĩa Completed Revenue và AOV

~~~lookml
measure: completed_revenue {
  label: "Completed Revenue"
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [status: "completed"]
  value_format_name: decimal_2
}
~~~

~~~lookml
measure: completed_order_aov {
  label: "Completed Order AOV"
  type: number
  sql: ${completed_revenue} / NULLIF(${completed_order_count}, 0) ;;
  value_format_name: decimal_2
  description: "Completed Revenue chia cho Completed Order Count."
}
~~~

Tử số và mẫu số cùng dùng filter Status = completed. Đây là một định nghĩa nhất quán của AOV đơn completed.

### 7.6. Khả năng tái sử dụng

Measure được định nghĩa trong view có thể được dùng ở các Explore include view đó, tùy model và quyền truy cập. Người dùng chọn measure từ field picker; logic filter và aggregation được quản trị ở một nơi.

Measure không tự xuất hiện trong mọi model của tổ chức. Phạm vi dùng chung phụ thuộc view được include vào model, Explore được cấu hình và quyền của người dùng.

## 8. Khác biệt về thời điểm thực thi

### 8.1. Custom dimension và custom measure

Custom dimension và custom measure trong Explore được đưa vào truy vấn mà Looker tạo. Database thường thực hiện phần tính toán SQL tương ứng, tùy connector và khả năng của dialect.

Điều này có nghĩa custom field không đơn thuần là phép tính chạy trong trình duyệt. Nó có thể thay đổi SQL, group by, filter và workload của database.

### 8.2. Table calculation

Table calculation được tính sau khi Looker nhận kết quả truy vấn. Nó làm việc trên dữ liệu đã trả về cho Explore.

Hệ quả:

- Không thay thế được filter hoặc aggregation ở database.
- Có thể bị giới hạn bởi row limit.
- Phụ thuộc sort, pivot và tập hàng hiện có.
- Không tự làm giảm số dòng database phải đọc.
- Có thể phù hợp với phép tính giữa các measure đã được truy vấn.

### 8.3. Measure LookML

Measure LookML là định nghĩa ở model layer. Khi người dùng chọn nó, Looker tạo SQL tương ứng với type, sql, filters và các trường khác trong measure.

Vì vậy measure LookML thường có khả năng được dùng trong filter, grouping hoặc dashboard như field được mô hình hóa, tùy loại measure và cách Explore được cấu hình.

### 8.4. Bảng tóm tắt luồng thực thi

| Loại | Giai đoạn chính | Có thay đổi SQL? | Giới hạn đáng chú ý |
|---|---|---|---|
| Custom dimension | Query generation / database | Có | Phụ thuộc field, dialect và query |
| Custom measure | Query generation / database | Có | Grain và join có thể gây fanout |
| Table calculation | Sau khi kết quả trả về | Không tạo phép tổng hợp SQL mới | Row limit, sort, pivot, tập kết quả |
| Measure LookML | Query generation từ model | Có | Phụ thuộc định nghĩa, view, Explore và dialect |

## 9. Quyền và phạm vi lưu

### 9.1. Quyền tạo phép tính trong Explore

Khả năng tạo custom fields và table calculations phụ thuộc quyền người dùng, role và cấu hình Looker instance. Một số môi trường hạn chế quyền tạo custom fields để giữ mô hình nhất quán.

Trong cấu hình Looker phổ biến, quyền create_custom_fields cho phép tạo custom fields; quyền create_table_calculations cho phép tạo table calculations. Quản trị viên có thể cấp các quyền này theo role và chính sách nội bộ. Nếu không thấy tùy chọn, hãy kiểm tra quyền của tài khoản với Looker administrator.

Nếu không thấy tùy chọn, kiểm tra với Looker administrator thay vì tìm cách vượt quyền.

### 9.2. Quyền chỉnh sửa LookML

Định nghĩa measure dùng chung cần quyền truy cập dự án LookML và quy trình phát triển phù hợp. Thông thường người phát triển làm việc trong development mode, sửa view/model, kiểm tra validation và đưa thay đổi qua Git/review trước khi deploy.

Người dùng chỉ có quyền Explore không mặc nhiên có quyền thay đổi LookML.

### 9.3. Lưu Explore, Look và dashboard

Một query có custom field hoặc table calculation có thể được lưu trong nội dung phân tích tùy loại nội dung và quyền. Khi người khác mở nội dung đã lưu, họ có thể xem hoặc sử dụng chính query đó theo quyền hiện có.

Tuy nhiên:

- Custom field không trở thành field chuẩn trong field picker của mọi Explore.
- Table calculation không trở thành measure SQL trong model.
- Một custom field có thể không dùng được ở một Explore khác nếu các field nguồn không tồn tại.
- Sửa một LookML measure dùng chung có thể ảnh hưởng nhiều nội dung downstream.

### 9.4. Tránh nhầm chia sẻ nội dung với chuẩn hóa KPI

Chia sẻ một Look hoặc dashboard giúp người khác xem cùng kết quả và định nghĩa đã lưu. Chuẩn hóa KPI cần một định nghĩa được quản trị trong LookML hoặc tầng semantic/data model được tổ chức công nhận.

Nếu chỉ chia sẻ query cá nhân, người dùng khác có thể sao chép và sửa logic mà không có kiểm soát tập trung.

## 10. Chọn loại phép tính theo mục đích

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Thử gom trạng thái để kiểm tra nhanh | Custom dimension | Không cần sửa model |
| Thử đếm đơn theo filter tạm thời | Custom measure | Nhanh để kiểm tra giả thuyết |
| Tính tỷ trọng các Region đang hiển thị | Table calculation | Dựa trên kết quả query hiện tại |
| Tính chênh lệch giữa các hàng đã trả về | Table calculation | Phụ thuộc thứ tự kết quả |
| Định nghĩa số đơn chuẩn dùng toàn công ty | LookML measure | Tái sử dụng và review tập trung |
| Định nghĩa doanh thu thuần theo chính sách | LookML measure | Filter và mô tả được quản trị |
| Định nghĩa conversion rate dùng trên nhiều dashboard | LookML measure hoặc semantic model chuẩn | Đảm bảo tử số/mẫu số thống nhất |
| Thử nghiệm một KPI chưa được duyệt | Custom field / table calculation | Chỉ dùng cho phân tích tạm thời, ghi rõ giả định |

## 11. Chuyển phép tính cá nhân thành measure dùng chung

### 11.1. Bước 1 — Thu thập định nghĩa

Ghi lại:

- Tên KPI.
- Câu hỏi nghiệp vụ.
- Tử số và mẫu số nếu là tỷ lệ.
- Grain.
- Filter mặc định.
- Đơn vị.
- Quy tắc NULL và zero.
- Quy tắc status, refund, cancellation và currency.
- Chủ sở hữu nghiệp vụ.

Không đưa một custom measure vào LookML chỉ vì nó đang cho kết quả có vẻ hợp lý.

### 11.2. Bước 2 — Kiểm tra grain và nguồn

Xác nhận:

- Order ID có duy nhất ở bảng Orders không?
- Revenue nằm ở order grain hay order-line grain?
- Join có tạo fanout không?
- Trường eligible có được tính upstream đúng không?
- Measure có bị ảnh hưởng khi thêm dimension từ view khác không?

### 11.3. Bước 3 — Viết LookML

Đưa phép tính vào đúng view, dùng type phù hợp, field reference đúng và filter rõ ràng.

Ví dụ:

~~~lookml
measure: completed_order_count {
  label: "Completed Order Count"
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
  value_format_name: decimal_0
  description: "Số đơn completed phân biệt."
}
~~~

### 11.4. Bước 4 — Validate và đối soát

- Chạy LookML validation.
- Chạy Explore với measure độc lập.
- So sánh với SQL kiểm soát.
- Thử filter theo ngày, vùng và trạng thái.
- Thử thêm dimension có quan hệ join.
- Kiểm tra row count, NULL và zero.
- Xác nhận measure không bị nhân bản.

### 11.5. Bước 5 — Review và deploy

Theo quy trình tổ chức:

1. Lưu thay đổi trong development mode.
2. Kiểm tra diff.
3. Nhờ reviewer xác nhận định nghĩa nghiệp vụ và kỹ thuật.
4. Chạy kiểm thử cần thiết.
5. Merge và deploy theo quy trình.
6. Kiểm tra các dashboard/Look đang sử dụng measure.
7. Thông báo phiên bản định nghĩa và owner nếu quy trình yêu cầu.

Không sửa trực tiếp production model ngoài quy trình kiểm soát.

## 12. Ví dụ chọn sai loại phép tính

### 12.1. Dùng table calculation cho KPI chính thức

Một analyst tạo conversion rate bằng table calculation trên 100 hàng kết quả đang hiển thị. Explore có row limit và chỉ trả về một phần dữ liệu.

Tỷ lệ đó có thể đúng trên tập hàng được trả về nhưng không đúng cho toàn bộ session của doanh nghiệp. Nếu cần KPI chính thức, định nghĩa tử số và mẫu số ở LookML hoặc tầng dữ liệu được quản trị, rồi đối soát toàn bộ phạm vi.

### 12.2. Mỗi dashboard tự tạo custom measure

Dashboard A đếm completed orders, Dashboard B đếm completed và shipped, Dashboard C loại refunded bằng filter riêng. Tên hiển thị đều là Order Count.

Người dùng không thể so sánh ba dashboard vì cùng tên nhưng khác định nghĩa. Cần thống nhất một measure LookML hoặc tách tên KPI theo định nghĩa.

### 12.3. Dùng LookML cho câu hỏi chỉ phát sinh một lần

Người phân tích cần kiểm tra nhanh doanh thu của một nhóm sản phẩm tạm thời. Nếu chưa có nhu cầu dùng lại, custom measure hoặc filter trong Explore có thể đủ.

Không cần đưa mọi phép tính thử nghiệm vào model dùng chung. LookML nên chứa logic có giá trị tái sử dụng và đã được xác nhận.

### 12.4. Dùng custom dimension thay cho dimension chuẩn

Nhiều người tự tạo nhóm Customer Segment khác nhau trong Explore. Kết quả là cùng một khách hàng có thể thuộc nhóm khác nhau ở các báo cáo.

Nếu phân nhóm là quy tắc dùng chung, hãy tạo dimension trong LookML hoặc tầng dữ liệu được quản trị.

## 13. Kiểm thử và đối soát

### 13.1. Baseline dữ liệu mẫu

| Chỉ tiêu | Kết quả |
|---|---:|
| Order Count | 8 |
| Completed Order Count | 5 |
| Eligible Net Revenue | 7,45 triệu VND |
| Completed Revenue | 7,75 triệu VND |
| Completed Order AOV | 1,55 triệu VND |

### 13.2. Kiểm tra theo Region

| Region | Eligible Net Revenue |
|---|---:|
| North | 3,30 |
| South | 2,65 |
| East | 1,50 |
| **Tổng** | **7,45** |

Tỷ trọng trên toàn bộ kết quả:

- North: 3,30 / 7,45 ≈ 44,30%.
- South: 2,65 / 7,45 ≈ 35,57%.
- East: 1,50 / 7,45 ≈ 20,13%.

Tổng tỷ trọng xấp xỉ 100% do làm tròn.

### 13.3. Kiểm tra table calculation với filter

Nếu query chỉ trả về North và South, table calculation phần trăm trên kết quả có mẫu số 3,30 + 2,65 = 5,95. Khi đó tỷ trọng của North là 55,46% và South là 44,54%.

Đây không phải tỷ trọng trên toàn công ty. Nếu cần tỷ trọng toàn công ty dù filter đang chọn vùng, phải thiết kế measure hoặc query riêng có phạm vi mẫu số phù hợp, không dựa vào tổng các hàng còn lại.

### 13.4. Kiểm tra AOV

AOV toàn bộ:

7,75 / 5 = 1,55 triệu VND.

AOV theo vùng:

- North: 3,60 / 2 = 1,80.
- South: 2,65 / 2 = 1,325.
- East: 1,50 / 1 = 1,50.

Không lấy trung bình không trọng số của ba AOV theo Region để tính AOV toàn công ty. Phải chia tổng Completed Revenue cho tổng Completed Orders.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Nghĩ custom field là LookML field

Custom field được tạo trong Explore không tự xuất hiện như field chuẩn ở mọi Explore. Nếu cần dùng chung, chuyển logic vào LookML sau khi được duyệt.

### 14.2. Nghĩ table calculation chạy trong database

Table calculation chạy trên kết quả truy vấn. Nó không thay thế SQL aggregation và không giảm lượng dữ liệu database phải xử lý.

### 14.3. Bỏ qua row limit

Nếu kết quả bị giới hạn, table calculation có thể tính trên một phần dữ liệu. Kiểm tra số hàng trả về và sort trước khi dùng kết quả làm KPI.

### 14.4. Định nghĩa lại cùng KPI nhiều lần

Các custom measure ở nhiều dashboard có thể khác filter hoặc grain. Chuẩn hóa measure trong LookML và thêm description.

### 14.5. Nhầm custom field được lưu với measure dùng chung

Một Look có thể giữ query và custom field để tái hiện phân tích. Nó không thay thế model semantic dùng chung.

### 14.6. Dùng sai grain

COUNT dòng order item không phải số đơn. SUM order total sau join có thể bị nhân bản. Xác nhận primary key, relationship và symmetric aggregates.

### 14.7. Dùng tỷ lệ có tử số/mẫu số khác phạm vi

Conversion rate phải có định nghĩa rõ. Nếu tử số là converted sessions nhưng mẫu số là all sessions, hãy chắc chắn đó là chủ ý nghiệp vụ.

### 14.8. Không kiểm tra filter

Filter ở cấp Explore, custom measure và dashboard có thể ảnh hưởng tập dữ liệu khác nhau. Kiểm tra query generated và kết quả sau filter.

### 14.9. Đưa phép tính chưa duyệt vào model

LookML là định nghĩa dùng chung. Chỉ promote sau khi có owner, tài liệu KPI, review và đối soát.

## 15. Quy trình quyết định

1. **Xác định câu hỏi:** phép tính chỉ phục vụ một lần phân tích hay sẽ dùng lại?
2. **Xác định grain:** record, order, session, customer hay kết quả tổng hợp?
3. **Thử nghiệm:** dùng custom dimension hoặc custom measure để kiểm tra giả thuyết.
4. **Dùng table calculation:** khi phép tính cần dựa trên các hàng đã trả về, thứ tự hoặc tỷ trọng của tập kết quả.
5. **Kiểm tra giới hạn:** row limit, sort, pivot, filter và NULL.
6. **Xác nhận KPI:** chủ sở hữu nghiệp vụ phê duyệt tên, tử số, mẫu số và filter.
7. **Promote sang LookML:** khi logic có nhu cầu dùng chung.
8. **Validate:** kiểm tra cú pháp, field reference và Explore.
9. **Đối soát:** so sánh với SQL và số liệu nguồn.
10. **Review/deploy:** theo quy trình kiểm soát phiên bản.
11. **Theo dõi:** kiểm tra dashboard downstream và thay đổi định nghĩa.

## 16. Bài tập thực hành

Dùng dữ liệu Orders ở mục 3.

### Bài 1 — Phân loại phép tính

Với từng nhu cầu, chọn custom dimension, custom measure, table calculation hay LookML measure:

1. Thử gom trạng thái completed và other trong một lần phân tích.
2. Đếm đơn completed cho dashboard vận hành dùng hằng ngày.
3. Tính tỷ trọng doanh thu của các Region đang hiển thị.
4. Tính tỷ lệ chuyển đổi chính thức dùng trong báo cáo quản trị.

### Bài 2 — Custom dimension

Viết công thức Order Status Group để phân loại completed thành Completed và các trạng thái khác thành Other. Nêu kết quả số đơn theo nhóm.

### Bài 3 — Custom measure

Mô tả cách tạo custom measure Completed Orders bằng Count Distinct Order ID và filter Status = completed. Tính kết quả.

### Bài 4 — Table calculation

Viết công thức tỷ trọng Eligible Net Revenue theo Region trên kết quả Explore. Tính tỷ trọng North, South và East.

### Bài 5 — Row limit

Explore chỉ trả về North và South. Tỷ trọng table calculation của North và South thay đổi thế nào? Vì sao không thể gọi đó là tỷ trọng toàn công ty?

### Bài 6 — Promote sang LookML

Viết measure LookML cho Order Count, Completed Order Count và Eligible Net Revenue. Nêu các thông tin cần có trong description.

### Bài 7 — Kiểm tra AOV

Tính Completed Order AOV toàn công ty và theo Region. Giải thích vì sao không lấy trung bình đơn giản AOV của các Region.

### Bài 8 — Lập kế hoạch review

Tạo checklist chuyển một custom measure đang dùng trong dashboard cá nhân thành measure LookML dùng chung. Bao gồm grain, filter, SQL validation, fanout, owner và deploy.

## 17. Gợi ý tự đối chiếu

### Bài 1

- Nhu cầu 1: Custom dimension, vì đây là phân loại thử nghiệm trong một Explore.
- Nhu cầu 2: LookML measure, vì được dùng thường xuyên và cần thống nhất.
- Nhu cầu 3: Table calculation, vì mẫu số là tổng các Region đang hiển thị.
- Nhu cầu 4: LookML measure hoặc semantic definition được quản trị, vì đây là KPI chính thức.

### Bài 2

~~~text
if(${orders.status} = "completed", "Completed", "Other")
~~~

Completed = 5; Other = 3.

### Bài 3

Chọn Order ID, aggregation Count Distinct, filter Status = completed. Kết quả là 5.

### Bài 4

~~~text
${orders.eligible_net_revenue} / sum(${orders.eligible_net_revenue})
~~~

- North: 3,30 / 7,45 ≈ 44,30%.
- South: 2,65 / 7,45 ≈ 35,57%.
- East: 1,50 / 7,45 ≈ 20,13%.

### Bài 5

Mẫu số chỉ còn 3,30 + 2,65 = 5,95.

- North: 3,30 / 5,95 ≈ 55,46%.
- South: 2,65 / 5,95 ≈ 44,54%.

East bị loại khỏi kết quả nên đây là tỷ trọng trên hai vùng đang hiển thị, không phải toàn công ty.

### Bài 6

~~~lookml
measure: order_count {
  type: count_distinct
  sql: ${order_id} ;;
}
~~~

~~~lookml
measure: completed_order_count {
  type: count_distinct
  sql: ${order_id} ;;
  filters: [status: "completed"]
}
~~~

~~~lookml
measure: eligible_net_revenue {
  type: sum
  sql: ${net_revenue_amount} ;;
  filters: [revenue_eligible: "yes"]
}
~~~

Description cần nêu grain, trạng thái được tính, filter, đơn vị, quy tắc refund/currency và phạm vi áp dụng.

### Bài 7

Completed Order AOV toàn công ty = 7,75 / 5 = 1,55 triệu VND.

- North: 3,60 / 2 = 1,80.
- South: 2,65 / 2 = 1,325.
- East: 1,50 / 1 = 1,50.

AOV tổng là tổng doanh thu chia tổng đơn, tức trung bình có trọng số theo số đơn. Trung bình đơn giản của các AOV vùng không dùng trọng số số đơn.

### Bài 8

Checklist:

- [ ] KPI có owner và định nghĩa được phê duyệt.
- [ ] Grain và primary key đã xác minh.
- [ ] Tử số, mẫu số và filter rõ ràng.
- [ ] Revenue/refund/currency được định nghĩa.
- [ ] Measure LookML dùng type phù hợp.
- [ ] Field references đúng.
- [ ] LookML validation thành công.
- [ ] SQL đối soát khớp.
- [ ] Thử dimension và join để phát hiện fanout.
- [ ] Kiểm tra NULL, zero denominator và filter.
- [ ] Description, label và format đầy đủ.
- [ ] Review và deploy theo quy trình.
- [ ] Kiểm tra dashboard downstream sau deploy.

## Ghi nhớ để áp dụng

Custom dimension và custom measure trong Explore phù hợp để thử nghiệm một phép tính hoặc trả lời câu hỏi ad hoc. Table calculation phù hợp với phép tính trên kết quả đã trả về, như tỷ trọng trên các hàng đang hiển thị hoặc chênh lệch giữa các hàng. Chúng có thể được lưu trong Look hoặc dashboard, nhưng không tự trở thành định nghĩa semantic dùng chung.

Measure LookML phù hợp với KPI chính thức được dùng lặp lại. Nó tập trung hóa grain, phép tổng hợp, filter, format và mô tả để nhiều Explore sử dụng cùng một quy tắc. Trước khi promote, phải kiểm tra khóa, fanout, row limit, filter, NULL và đối soát với dữ liệu nguồn.

Trước khi phát hành, hãy xác nhận: **phép tính chỉ dùng một lần hay là KPI dùng chung? nó chạy trong SQL hay trên kết quả trả về? query có đủ hàng không? grain và filter có đúng không? measure LookML đã được review và đối soát chưa?**
