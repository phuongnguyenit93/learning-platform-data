# Phân biệt Looker dùng LookML với Data Studio (tên cũ là Looker Studio)

Tên gọi của các sản phẩm Google có thể gây nhầm lẫn vì Looker và Looker Studio từng có tên gần nhau. Cần phân biệt rõ:

- **Looker** là nền tảng BI doanh nghiệp của Google Cloud. Looker dùng **LookML** để định nghĩa mô hình dữ liệu ngữ nghĩa, quan hệ giữa bảng, dimension, measure, quy tắc nghiệp vụ và các Explore mà người dùng có thể truy vấn.
- **Data Studio** là công cụ tạo báo cáo và dashboard bằng giao diện kéo thả, kết nối với nhiều nguồn dữ liệu thông qua connector. Sản phẩm này từng mang tên **Google Data Studio**, được đổi thành **Looker Studio** năm 2022, rồi trở lại tên **Data Studio** vào tháng 4/2026.

Hai sản phẩm có thể kết nối với nhau: Data Studio có thể dùng một Looker Explore làm data source. Khi đó Looker/LookML cung cấp định nghĩa dữ liệu đã được quản trị, còn Data Studio cung cấp một giao diện báo cáo khác. Data Studio không phải trình soạn thảo LookML và cũng không phải một phiên bản Looker rút gọn.

Bài này so sánh mục đích, kiến trúc, mô hình dữ liệu, cách tạo chỉ số, quyền truy cập và quy trình phát triển của hai sản phẩm. Ví dụ xuyên suốt là báo cáo doanh thu theo khu vực và nhóm sản phẩm.

Trong module **BUSINESS_INTELLIGENCE**, việc chọn đúng công cụ giúp tổ chức chuẩn hóa chỉ số, kiểm soát logic tính toán và đưa báo cáo đến đúng người dùng. Looker phù hợp khi cần một lớp ngữ nghĩa có quản trị dùng chung; Data Studio phù hợp khi cần tạo và chia sẻ báo cáo trực quan từ các nguồn dữ liệu được kết nối.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Looker và Data Studio theo vai trò và kiến trúc.
2. Giải thích LookML và chức năng của semantic model.
3. Phân biệt model, view, Explore, dimension và measure trong Looker.
4. Hiểu cách Looker chuyển truy vấn Explore thành SQL chạy trên database.
5. Nhận biết vai trò Git và quy trình phát triển LookML.
6. Hiểu connector, data source, report và calculated field trong Data Studio.
7. Phân biệt Looker measure với Data Studio metric/calculated field.
8. Mô tả cách Data Studio kết nối với Looker Explore.
9. Phân biệt quyền truy cập nội dung và quyền truy cập dữ liệu.
10. Chọn công cụ phù hợp theo nhu cầu BI của tổ chức.
11. Thiết kế quy trình kết hợp Looker và Data Studio mà không nhân đôi định nghĩa chỉ số.
12. Kiểm tra kết quả, quyền và tính nhất quán trước khi bàn giao báo cáo.

## 1. Làm rõ tên sản phẩm

### 1.1. Looker là sản phẩm nào?

Looker là nền tảng business intelligence của Google Cloud. Một hệ thống Looker thường kết nối với database hoặc data warehouse, sau đó dùng LookML để mô tả cách tổ chức và diễn giải dữ liệu.

Người phát triển xây dựng LookML project. Người dùng nghiệp vụ mở Explore, chọn dimension, measure và filter để tạo truy vấn, xem bảng kết quả hoặc biểu đồ. Looker tạo SQL từ mô hình đã định nghĩa và gửi truy vấn đến database.

Các khái niệm thường gặp:
- LookML project.
- Model file.
- View file.
- Explore.
- Dimension.
- Measure.
- Look.
- Dashboard.
- Content access và model permissions.

Looker cũng có loại nội dung Looker Reports ở một số phiên bản, dùng connector để tạo báo cáo. Đây là tính năng nằm trong sản phẩm Looker và có cách quản lý riêng; không đồng nghĩa với Data Studio. Bài này tập trung vào luồng BI có quản trị của Looker dựa trên LookML, model và Explore.

### 1.2. Data Studio là sản phẩm nào?

Data Studio là công cụ tạo và chia sẻ báo cáo trực quan. Người dùng có thể kết nối dữ liệu qua connector, kéo trường vào biểu đồ, thêm filter, date range control, calculated field và bố cục nhiều trang.

Các khái niệm thường gặp:
- Connector.
- Data source.
- Report.
- Chart/component.
- Dimension.
- Metric.
- Calculated field.
- Filter control.
- Blended data.
- Credentials và sharing permissions.

### 1.3. Lịch sử tên gọi

Tên gọi theo thời gian:

| Giai đoạn | Tên sản phẩm báo cáo kéo thả |
|---|---|
| Ban đầu | Google Data Studio |
| Từ năm 2022 | Looker Studio |
| Từ tháng 4/2026 | Data Studio |

Vì vậy, trong tài liệu hiện hành:
- **Looker** là sản phẩm BI dùng LookML.
- **Data Studio** là sản phẩm báo cáo, tên trước đây là Looker Studio.
- **LookML** là ngôn ngữ mô hình hóa của Looker, không phải ngôn ngữ tạo biểu đồ của Data Studio.

Không gọi Data Studio là “Looker” chỉ vì tên trước đây có chữ Looker.

### 1.4. Vì sao dễ nhầm?

Hai sản phẩm:
- Cùng thuộc hệ sinh thái Google Cloud.
- Đều có dashboard, filter và biểu đồ.
- Có thể kết nối với cùng một số nguồn dữ liệu.
- Có thể cùng sử dụng dữ liệu từ Looker Explore.
- Có một số thuật ngữ gần giống nhau như dimension, measure/metric, dashboard/report.

Điểm khác biệt nằm ở nơi định nghĩa logic dữ liệu, cách người dùng tạo truy vấn, cách quản trị mô hình và cách tổ chức nội dung.

## 2. Khác biệt cốt lõi về vai trò

### 2.1. Looker: mô hình hóa và truy vấn có quản trị

Looker tập trung vào việc định nghĩa một lớp ngữ nghĩa dùng chung:
- Bảng nào được phép truy vấn.
- Bảng liên kết với nhau như thế nào.
- Dimension nào đại diện cho thuộc tính nghiệp vụ.
- Measure nào đại diện cho chỉ số.
- Cách tính và định dạng chỉ số.
- Người dùng nào được xem model hoặc dữ liệu nào.

Khi mô hình được thiết kế tốt, các nhóm có thể dùng cùng một định nghĩa doanh thu, số đơn hoặc khách hàng mà không tự viết lại logic ở từng dashboard.

### 2.2. Data Studio: tạo và phân phối báo cáo

Data Studio tập trung vào việc biến dữ liệu có sẵn thành báo cáo:
- Kết nối data source.
- Chọn dimension và metric.
- Tạo chart và table.
- Thêm filter và date range.
- Tạo calculated field.
- Blend các nguồn dữ liệu khi cần.
- Chia sẻ hoặc nhúng report.

Người tạo report có thể làm nhiều việc mà không cần viết LookML. Tuy nhiên, các calculated field hoặc blend tạo riêng trong report cần được quản lý để tránh mỗi báo cáo định nghĩa một chỉ số khác nhau.

### 2.3. So sánh bằng câu hỏi

| Câu hỏi | Looker | Data Studio |
|---|---|---|
| Định nghĩa quan hệ giữa bảng? | LookML model/Explore | Dựa vào data source, connector và blend |
| Định nghĩa dimension? | LookML view | Trường có sẵn hoặc calculated field |
| Định nghĩa measure dùng chung? | LookML measure | Metric hoặc calculated field trong data source/report |
| Người dùng tạo truy vấn? | Explore | Report editor và chart properties |
| Tạo dashboard/report? | Dashboard, Look và report được hỗ trợ | Report nhiều trang và component |
| Quản lý mã mô hình? | LookML project, thường dùng Git | Cấu hình report và data source |
| Trọng tâm | Semantic modeling, governance, self-service BI | Visualization, reporting, sharing |

### 2.4. Hai công cụ có thể bổ sung cho nhau

Một tổ chức có thể:
1. Xây dựng mô hình doanh thu trong Looker.
2. Đưa Explore đã được phê duyệt cho người dùng nghiệp vụ.
3. Kết nối Data Studio với Explore đó.
4. Tạo report theo nhu cầu truyền thông hoặc chia sẻ.
5. Giữ logic dimension, measure và join chính trong LookML.

Cách này giúp tận dụng lớp ngữ nghĩa của Looker và khả năng tạo report của Data Studio. Cần kiểm tra giới hạn của Looker connector và những tham số LookML nào được hỗ trợ trong Data Studio.

## 3. LookML là gì?

### 3.1. LookML là ngôn ngữ mô hình hóa

LookML là viết tắt của Looker Modeling Language. Đây là ngôn ngữ mô tả mô hình dữ liệu ngữ nghĩa mà Looker sử dụng để tạo truy vấn SQL.

LookML không phải một công cụ kéo thả chart. Nó cũng không phải ngôn ngữ ETL thay thế data warehouse. LookML mô tả cách Looker truy cập và diễn giải các bảng, trường, phép tổng hợp, quan hệ và quy tắc nghiệp vụ trong database.

LookML cho phép viết một định nghĩa một lần và tái sử dụng trong nhiều truy vấn. Ví dụ, định nghĩa measure Net Sales trong model thay vì để từng người dùng tự viết SUM(net_sales) theo cách riêng.

### 3.2. Model file

Model file thường xác định:
- Database connection.
- Các view file được include.
- Explore được cung cấp cho người dùng.
- Join giữa các view.
- Một số quy tắc về truy vấn và khả năng truy cập.

Model là nơi tổ chức điểm bắt đầu cho các câu hỏi phân tích.

### 3.3. View file

View file mô tả dữ liệu từ một bảng hoặc một nguồn logic:
- Dimension.
- Dimension group.
- Measure.
- Primary key.
- SQL expression.
- Label, description và format.
- Drill fields và các metadata khác.

Một view thường đại diện cho một bảng hoặc một thực thể nghiệp vụ như orders, customers, products.

### 3.4. Explore

Explore là giao diện/trải nghiệm truy vấn mà người dùng nghiệp vụ mở trong Looker. Explore được định nghĩa trong model hoặc cấu trúc LookML liên quan.

Người dùng có thể:
1. Chọn Explore như Orders.
2. Chọn dimension Region, Order Date, Category.
3. Chọn measure Net Sales và Order Count.
4. Thêm filter Year hoặc Region.
5. Chạy truy vấn.
6. Xem bảng kết quả hoặc visualization.

Explore chỉ cung cấp các trường và quan hệ đã được người phát triển cấu hình.

### 3.5. Dimension và Measure

**Dimension** mô tả thuộc tính hoặc cách phân nhóm:
- Order Date.
- Region.
- Customer.
- Product Category.
- Order Status.

**Measure** mô tả chỉ số tổng hợp:
- Total Sales.
- Order Count.
- Units Sold.
- Average Order Value.

Dimension thường được dùng để nhóm hoặc lọc. Measure được dùng để đo lường theo nhóm đó.

## 4. Ví dụ LookML cho báo cáo bán hàng

### 4.1. Bối cảnh dữ liệu

Giả sử warehouse có bảng sales.orders, mỗi dòng là một dòng sản phẩm trong đơn hàng:

| Trường | Ý nghĩa |
|---|---|
| order_line_id | Mã duy nhất của dòng hàng |
| order_id | Mã đơn hàng |
| customer_id | Mã khách hàng |
| order_date | Ngày đặt hàng |
| region | Khu vực |
| category | Nhóm sản phẩm |
| quantity | Số lượng |
| net_sales | Doanh thu thuần của dòng hàng |

Một đơn hàng có thể có nhiều dòng, vì vậy COUNT(*) không đồng nghĩa với số đơn. Cần đếm distinct order_id.

### 4.2. View file

Ví dụ orders.view.lkml:

~~~lookml
view: orders {
  sql_table_name: sales.orders ;;

  dimension: order_line_id {
    primary_key: yes
    type: number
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

  dimension: category {
    type: string
    sql: ${TABLE}.category ;;
  }

  dimension_group: order_date {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }

  measure: total_sales {
    type: sum
    sql: ${TABLE}.net_sales ;;
    value_format_name: decimal_2
  }

  measure: order_count {
    type: count_distinct
    sql: ${TABLE}.order_id ;;
  }

  measure: units_sold {
    type: sum
    sql: ${TABLE}.quantity ;;
  }

  measure: average_order_value {
    type: number
    sql: ${total_sales} / NULLIF(${order_count}, 0) ;;
    value_format_name: decimal_2
  }
}
~~~

Trong ví dụ, tham chiếu bảng hiện tại và tham chiếu measure dùng cú pháp nội suy của LookML. Vì bảng có grain dòng hàng, order_line_id là khóa duy nhất; order_id được phép lặp và được dùng cho measure đếm đơn distinct. Điều chỉnh schema, kiểu dữ liệu và định nghĩa nghiệp vụ theo database thực tế.

### 4.3. Model file

Ví dụ sales.model.lkml:

~~~lookml
connection: "warehouse"
include: "/views/*.view.lkml"

explore: orders {
  label: "Sales"
}
~~~

Model kết nối với warehouse và cung cấp Explore Orders cho người dùng. Khi có view customers hoặc products, có thể bổ sung join đã xác định đúng khóa và quan hệ.

Ví dụ join khách hàng:

~~~lookml
explore: orders {
  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.id} ;;
    relationship: many_to_one
  }
}
~~~

Relationship phải phản ánh grain thật của dữ liệu. Nếu khai báo sai quan hệ, phép tổng hợp có thể bị nhân dòng và làm doanh thu sai.

### 4.4. Người dùng tạo truy vấn từ Explore

Một người quản lý khu vực có thể chọn:
- Dimension: Region.
- Dimension: Order Date Month.
- Dimension: Category.
- Measure: Total Sales.
- Measure: Order Count.

Looker dùng các định nghĩa trong LookML để tạo SQL phù hợp với database. Người dùng không cần tự viết join hoặc nhớ định nghĩa measure.

### 4.5. LookML không thay thế kiểm thử dữ liệu

Dù LookML định nghĩa logic tập trung, nhóm BI vẫn phải kiểm tra:
- Primary key và grain.
- Join relationship.
- Null và duplicate.
- Định nghĩa doanh thu.
- Đếm đơn duy nhất.
- Filter và quyền dữ liệu.
- Kết quả SQL so với nguồn đối soát.

Một mô hình được version control không tự bảo đảm dữ liệu nguồn đúng.

## 5. Quy trình phát triển LookML

### 5.1. Tạo hoặc mở project

LookML project chứa các file mô hình. Một project thường có model file, view file và có thể có manifest hoặc file khác.

Quy trình:
1. Kết nối Looker với database.
2. Tạo project từ database hoặc tạo project trống.
3. Xác định bảng và grain.
4. Tạo view cho các thực thể.
5. Tạo model và Explore.
6. Viết dimension, measure và join.
7. Kiểm tra truy vấn.
8. Review và deploy thay đổi.

### 5.2. Version control bằng Git

LookML project thường được quản lý bằng Git:
- Developer làm việc trên branch.
- Thay đổi được review.
- Kiểm tra LookML và truy vấn.
- Merge khi được chấp thuận.
- Deploy sang môi trường production theo quy trình.

Git giúp truy vết ai thay đổi định nghĩa nào, khi nào và vì sao. Nó cũng giúp khôi phục phiên bản nếu thay đổi làm hỏng báo cáo.

### 5.3. Development và Production

Thông thường, developer chỉnh sửa và kiểm tra trong môi trường development trước khi deploy. Người dùng production sử dụng phiên bản LookML đã được triển khai.

Không sửa logic trực tiếp trên production mà bỏ qua review nếu tổ chức đang dùng quy trình phát triển có kiểm soát.

### 5.4. Kiểm tra LookML

Trước khi deploy:
- Validate LookML.
- Kiểm tra model và view.
- Kiểm tra Explore và join.
- Chạy truy vấn mẫu.
- So sánh tổng chỉ số với nguồn.
- Kiểm tra quyền model và filter.
- Kiểm tra dashboard/Look đang phụ thuộc trường thay đổi.

### 5.5. Thay đổi định nghĩa measure

Nếu đổi cách tính Net Sales:
1. Xác định định nghĩa nghiệp vụ mới.
2. Xác định report và Explore bị ảnh hưởng.
3. Sửa LookML ở branch.
4. Chạy kiểm thử.
5. Review với owner chỉ số.
6. Deploy theo quy trình.
7. Kiểm tra dashboard sau deploy.

Thay đổi một measure dùng chung có thể ảnh hưởng nhiều dashboard. Vì vậy, phải đánh giá tác động trước khi triển khai.

## 6. Data Studio hoạt động như thế nào?

### 6.1. Connector

Connector là cơ chế giúp Data Studio truy cập một nền tảng hoặc dịch vụ dữ liệu. Ví dụ:
- BigQuery.
- Google Sheets.
- Google Analytics.
- Google Ads.
- Search Console.
- MySQL hoặc PostgreSQL.
- CSV và Cloud Storage.
- Community connector do bên thứ ba cung cấp.

Danh sách connector và tính năng hỗ trợ có thể thay đổi. Cần kiểm tra connector cụ thể, giới hạn, phương thức xác thực và chi phí liên quan.

### 6.2. Data source

Data source là một cấu hình kết nối cụ thể, chẳng hạn:
- Một bảng BigQuery.
- Một truy vấn BigQuery.
- Một Google Sheet.
- Một property Google Analytics.

Data source cung cấp trường, kiểu dữ liệu, aggregation và các tùy chọn cho report.

Data Studio có thể dùng data source nhúng trong một report hoặc reusable data source được dùng ở nhiều report.

### 6.3. Report và component

Report có thể chứa:
- Chart.
- Table.
- Pivot table.
- Scorecard.
- Filter control.
- Date range control.
- Text.
- Image.
- Link.
- Nhiều trang.

Người thiết kế kéo các component vào canvas và cấu hình dimension, metric, style, filter và tương tác.

### 6.4. Calculated field

Calculated field cho phép tạo dimension hoặc metric từ các trường có sẵn trong data source hoặc chart.

Ví dụ, nếu data source có Net Sales và Order ID:

~~~text
Average Order Value =
SUM(Net Sales) / COUNT_DISTINCT(Order ID)
~~~

Công thức thực tế phải theo cú pháp và kiểu dữ liệu mà Data Studio hỗ trợ cho connector đó. Nếu Order ID lặp ở cấp dòng đơn hàng, dùng distinct count thay vì COUNT thông thường.

Calculated field có thể được tạo:
- Ở cấp data source để tái sử dụng trong các report dùng source đó.
- Ở cấp chart để chỉ phục vụ một biểu đồ.

Điều này hữu ích cho báo cáo nhanh. Tuy nhiên, nếu nhiều report cần cùng một định nghĩa KPI quan trọng, nên xác định nơi quản trị chỉ số và tránh sao chép công thức không kiểm soát.

### 6.5. Blended data

Data Studio hỗ trợ blend dữ liệu từ nhiều data source hoặc bảng để tạo biểu đồ kết hợp.

Ví dụ:
- Google Ads cost.
- Google Analytics sessions.
- Bảng doanh thu trong BigQuery.

Blend cần khóa ghép phù hợp như Date, Campaign hoặc Product ID. Nếu grain không khớp, join có thể nhân bản dòng và làm metric sai.

Blend trong report không tương đương một semantic model dùng chung có quản trị như LookML project. Hãy kiểm tra khóa ghép, grain và aggregation trước khi công bố.

## 7. So sánh cách định nghĩa chỉ số

### 7.1. Looker Measure

Trong Looker, measure thường được khai báo trong view file bằng LookML.

Ví dụ:

~~~lookml
measure: total_sales {
  type: sum
  sql: ${TABLE}.net_sales ;;
}

measure: order_count {
  type: count_distinct
  sql: ${TABLE}.order_id ;;
}
~~~

Measure được cung cấp trong Explore để nhiều người dùng truy vấn theo các dimension khác nhau.

### 7.2. Data Studio Metric

Trong Data Studio, metric là phép tổng hợp trên tập giá trị của data source. Report editor có thể chọn SUM, COUNT, COUNT DISTINCT, AVG hoặc calculated field tùy trường và connector.

Metric thường gắn với data source hoặc report. Một số calculated field có thể tái sử dụng ở cấp data source, nhưng không tạo ra cùng một hệ thống model/view/Explore như LookML.

### 7.3. Bảng so sánh

| Tiêu chí | Looker Measure | Data Studio Metric |
|---|---|---|
| Nơi định nghĩa | LookML view hoặc custom measure trong Explore | Aggregation từ trường data source hoặc calculated field |
| Tái sử dụng | Trong các Explore/report dùng model | Data source hoặc report/chart tùy nơi tạo |
| Quy tắc join | Được xác định trong model/Explore | Dựa trên connector, data source và blend |
| Quản lý mã | LookML project, thường dùng Git | Cấu hình data source/report |
| Người dùng | Chọn measure có sẵn trong Explore | Chọn metric hoặc calculated field trong report |
| Mục tiêu | Định nghĩa nghiệp vụ dùng chung | Tạo chỉ số cho báo cáo và biểu đồ |

### 7.4. Table calculation và calculated field không giống nhau hoàn toàn

Looker table calculation thường được tính trên kết quả truy vấn sau khi query chạy. Data Studio calculated field tạo dimension/metric từ các trường của data source hoặc chart.

Tên gọi có thể gần nhau nhưng thời điểm tính và phạm vi dữ liệu khác nhau. Khi chuyển báo cáo từ Looker sang Data Studio, phải kiểm tra lại logic, filter và aggregation.

## 8. Kết nối Data Studio với Looker Explore

### 8.1. Vì sao cần kết nối?

Nếu tổ chức đã xây dựng semantic model trong Looker, Data Studio có thể dùng Looker Explore làm data source.

Lợi ích:
- Dùng lại dimension và measure đã định nghĩa.
- Giảm việc viết lại logic KPI trong report.
- Tận dụng join và metadata trong LookML.
- Tạo giao diện báo cáo theo nhu cầu chia sẻ của Data Studio.

### 8.2. Luồng kết nối

~~~text
Database / Data Warehouse
          |
          v
     Looker Connection
          |
          v
     LookML Project
     + Model
     + Views
     + Explores
          |
          v
      Looker Explore
          |
          v
     Looker Connector
          |
          v
      Data Studio
     + Data Source
     + Charts
     + Filters
     + Report
~~~

Looker vẫn là nơi định nghĩa model và Explore. Data Studio nhận dữ liệu/metadata từ Explore để tạo report.

### 8.3. Các bước thiết lập ở mức tổng quát

1. Xác nhận Looker instance đã có model và Explore cần dùng.
2. Xác nhận administrator đã bật và cho phép Looker connector theo cấu hình tổ chức.
3. Trong Data Studio, tạo data source bằng Looker connector.
4. Chọn Looker instance, model và Explore được phép truy cập.
5. Xác nhận các dimension, metric và metadata được hiển thị.
6. Tạo chart, table và filter trong report.
7. Kiểm tra kết quả với cùng truy vấn trong Looker Explore.
8. Chia sẻ report theo quyền và credentials phù hợp.

Tên menu và bước xác thực có thể thay đổi theo phiên bản sản phẩm và cấu hình quản trị.

### 8.4. Trường nào được đưa sang Data Studio?

Looker connector có thể đưa các thành phần từ Explore sang Data Studio, gồm:
- Views.
- Dimensions.
- Dimension groups.
- Measures, được hiển thị như metrics trong Data Studio.
- Joins và một số metadata của field.
- Description, type, default aggregation và SQL metadata theo hỗ trợ.

Nhờ đó, report editor có thể chọn trường từ Explore thay vì tự kết nối lại bảng nguồn.

### 8.5. Giới hạn cần kiểm tra

Không phải mọi tham số LookML đều xuất hiện hoặc hoạt động giống hệt trong Data Studio.

Ví dụ:
- Một số filter-only field có quy tắc hỗ trợ riêng.
- Drill fields và links được định nghĩa trong LookML có thể xuất hiện trong Drill Actions của table chart, với giới hạn hỗ trợ.
- Một số metadata chỉ được áp dụng ngầm và không có giao diện chỉnh sửa trong Data Studio.
- Một số kiểu filter hoặc giá trị tham số có thể không được hỗ trợ.

Nếu cần sửa định nghĩa field được quản trị trong LookML, hãy sửa ở Looker project theo quy trình phát triển. Không cố sửa metadata gốc từ report editor.

### 8.6. Data Studio không thay thế LookML

Khi dùng Looker connector:
- Looker định nghĩa mô hình và các quy tắc đã được phê duyệt.
- Data Studio tổ chức chart, report, filter và trình bày.
- Report editor có thể thêm một số calculated field ở tầng report, nhưng những chỉ số cốt lõi nên tiếp tục được quản trị ở semantic model.
- Data Studio không trở thành môi trường phát triển LookML.

## 9. Quyền truy cập và quản trị

### 9.1. Quyền trong Looker

Looker có cơ chế quản lý:
- User và group.
- Role và permission.
- Model sets.
- Content access.
- Quyền truy cập dữ liệu theo model hoặc chính sách.
- Quyền phát triển và deploy LookML.

Người dùng có thể xem dashboard nhưng không nhất thiết có quyền chỉnh sửa model hoặc xem mọi Explore.

### 9.2. Credentials trong Data Studio

Data Studio data source có thể dùng các cách xác thực như:
- Owner's credentials.
- Viewer's credentials.
- Service account credentials trong các cấu hình được hỗ trợ.

Nếu dùng Viewer credentials, người xem cần có quyền truy cập dữ liệu nguồn. Nếu dùng Owner credentials, report có thể truy vấn bằng quyền của người tạo data source theo cấu hình. Cần quản trị và chia sẻ đúng chính sách.

### 9.3. Quyền report không đồng nghĩa quyền dữ liệu

Một người được quyền mở report không tự động có quyền truy cập mọi dữ liệu gốc theo cùng cách ở tất cả connector.

Cần kiểm tra:
- Ai được xem report?
- Ai được sửa report?
- Data source dùng credentials của ai?
- Người xem có quyền truy cập nguồn không?
- Looker connector có dùng đúng user/model permissions không?
- Có dữ liệu nhạy cảm hoặc trường cần hạn chế không?

### 9.4. Không dùng ẩn trường làm bảo mật

Ẩn một chart, filter hoặc field trong report không thay thế kiểm soát truy cập dữ liệu. Quyền phải được cấu hình ở lớp phù hợp: Looker model/data access, database hoặc Data Studio credentials và asset permissions.

### 9.5. Data Studio Pro và Looker

Data Studio có phiên bản Pro với các tính năng cộng tác/quản trị nâng cao. Looker là sản phẩm BI riêng với mô hình license, instance, role và quyền riêng.

Không suy luận rằng mua Data Studio Pro sẽ tự động cấp quyền hoặc tính năng của Looker, hoặc ngược lại.

## 10. So sánh tổng thể

| Tiêu chí | Looker | Data Studio |
|---|---|---|
| Vai trò chính | Nền tảng BI và semantic modeling | Tạo báo cáo và dashboard |
| Ngôn ngữ mô hình | LookML | Không yêu cầu LookML |
| Mô hình dùng chung | Model, view, Explore | Data source, connector, calculated fields, blends |
| Định nghĩa KPI | Measure trong LookML | Metric/calculated field |
| Truy vấn | Explore tạo SQL dựa trên LookML | Report query qua connector/data source |
| Nguồn dữ liệu | Database connection do admin cấu hình | Nhiều connector tới database, Google services, files và nền tảng khác |
| Phát triển | Project, Git, validation, deploy | Report editor và cấu hình data source |
| Người dùng chính | BI developer, data analyst, business user | Report author, analyst, report viewer |
| Quản trị | Roles, model access, content access | Asset permissions, credentials, Pro workspace |
| Chia sẻ | Looks, dashboards, Explore, nội dung Looker | Reports, links, embed, scheduled delivery |
| Điểm mạnh | Định nghĩa chỉ số tập trung, governance, self-service Explore | Tạo report nhanh, nhiều connector, chia sẻ trực quan |
| Cần lưu ý | Cần phát triển và quản trị LookML | Cần kiểm soát calculated fields, blends và credentials |

## 11. Khi nào nên chọn công cụ nào?

### 11.1. Chọn Looker khi

- Nhiều nhóm dùng chung KPI và cần định nghĩa thống nhất.
- Join giữa nhiều bảng phức tạp.
- Cần quản lý dimension, measure và business logic tập trung.
- Cần workflow phát triển mô hình qua Git và review.
- Cần kiểm soát quyền theo model và người dùng.
- Người dùng nghiệp vụ cần tự tạo truy vấn từ Explore được quản trị.

### 11.2. Chọn Data Studio khi

- Cần tạo báo cáo nhanh từ nguồn đã có connector.
- Nguồn là Google Sheets, BigQuery, Google Analytics, Google Ads hoặc CSV.
- Người tạo report cần giao diện kéo thả.
- Cần chia sẻ report hoặc nhúng vào website.
- Logic tính toán đơn giản và phạm vi báo cáo rõ.
- Tổ chức không cần xây LookML semantic model cho trường hợp sử dụng đó.

### 11.3. Dùng kết hợp khi

- Looker đã quản trị các chỉ số quan trọng.
- Nhiều nhóm cần report có bố cục hoặc cách chia sẻ khác nhau.
- Data Studio có thể kết nối với Looker Explore phù hợp.
- Tổ chức muốn tránh lặp lại công thức và join trong từng report.

### 11.4. Không nên chọn chỉ dựa trên giao diện

Một chart đẹp không giải quyết được vấn đề định nghĩa dữ liệu sai. Hãy xem:
- Grain và quan hệ bảng.
- Số người dùng và nhóm sử dụng.
- Mức độ phức tạp của KPI.
- Nhu cầu governance.
- Quyền truy cập.
- Connector và database.
- Chi phí vận hành, license và năng lực đội ngũ.

## 12. Tình huống thực hành: báo cáo doanh thu cho nhiều nhóm

Một doanh nghiệp có:
- Warehouse chứa đơn hàng và khách hàng.
- Nhóm BI chịu trách nhiệm định nghĩa Net Sales, Order Count và Average Order Value.
- Giám đốc cần dashboard tổng quan.
- Nhóm marketing cần report kết hợp chi phí quảng cáo và doanh thu.
- Quản lý khu vực cần xem doanh thu theo Region và Category.

### 12.1. Thiết kế lớp Looker

Nhóm BI:
1. Kết nối Looker với warehouse.
2. Tạo orders.view.lkml.
3. Định nghĩa Region, Category và Order Date là dimensions.
4. Định nghĩa Total Sales, Order Count và Average Order Value là measures.
5. Tạo Explore Sales.
6. Kiểm tra join và grain.
7. Review và deploy qua Git.

### 12.2. Thiết kế report trong Looker

Người dùng:
- Mở Explore Sales.
- Chọn Region, Month và Category.
- Chọn Total Sales và Order Count.
- Tạo query và lưu kết quả.
- Dùng dashboard Looker cho báo cáo quản trị.

### 12.3. Thiết kế report trong Data Studio

Nhóm marketing:
1. Kết nối Data Studio với Looker Explore Sales.
2. Dùng Total Sales và Order Count đã định nghĩa.
3. Kết nối thêm nguồn Google Ads.
4. Blend theo Date/Campaign khi grain và khóa phù hợp.
5. Tạo chart chi phí quảng cáo, doanh thu và ROAS.
6. Kiểm tra blend không nhân bản số liệu.
7. Chia sẻ report với nhóm marketing.

Nếu cần sửa định nghĩa Total Sales, nhóm BI sửa LookML rồi kiểm thử và deploy. Report Data Studio sử dụng Explore có thể nhận định nghĩa mới theo khả năng đồng bộ và cache của connector.

### 12.4. Kiểm tra trước khi bàn giao

- Net Sales trong Looker khớp warehouse.
- Order Count dùng distinct order_id.
- Data Studio dùng đúng Explore và đúng metric.
- Blend Google Ads có grain và key phù hợp.
- Filter Date và Campaign hoạt động đúng.
- Credentials và quyền xem report được kiểm tra.
- Người dùng hiểu metric nào đến từ Looker, metric nào được tính tại Data Studio.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi Looker và Looker Studio/Data Studio là một sản phẩm | Chọn sai nền tảng hoặc tài liệu | Phân biệt Looker dùng LookML với Data Studio tạo report |
| Dùng tên Looker Studio như tên hiện hành | Nhầm tài liệu và giao diện | Ghi Data Studio, chú thích tên cũ Looker Studio |
| Nghĩ LookML là ngôn ngữ tạo chart | Đặt sai mục tiêu học | LookML định nghĩa semantic model |
| Nghĩ Data Studio không thể dùng LookML | Bỏ lỡ khả năng tái sử dụng Explore | Kết nối Data Studio với Looker Explore |
| Nghĩ Data Studio connector cung cấp toàn bộ LookML | Kỳ vọng sai tính năng | Kiểm tra tham số và giới hạn được hỗ trợ |
| Định nghĩa KPI riêng ở nhiều report | Số liệu không nhất quán | Đưa KPI cốt lõi vào LookML khi phù hợp |
| Đếm COUNT(*) khi một order có nhiều dòng | Đếm đơn bị cao | Dùng count_distinct order_id |
| Join sai relationship | Doanh thu bị nhân dòng | Kiểm tra grain, key và relationship |
| Blend dữ liệu khác grain | Metric sai hoặc trùng | Chuẩn hóa grain và khóa ghép |
| Dùng owner credentials mà không hiểu phạm vi | Người xem có thể truy vấn dữ liệu bằng quyền owner | Kiểm tra credentials và chính sách chia sẻ |
| Nghĩ quyền report đồng nghĩa quyền nguồn | Người dùng không xem được hoặc lộ dữ liệu | Kiểm tra cả asset permission và data access |
| Sửa field LookML trong Data Studio | Không thay được định nghĩa gốc | Sửa ở LookML project và deploy |
| Cập nhật measure nhưng không kiểm tra dashboard phụ thuộc | Báo cáo cũ hoặc thay đổi kết quả | Kiểm tra tác động trước khi deploy |
| Nhầm calculated field với Looker measure | Sai thời điểm và phạm vi tính | Xác định nơi tạo field và dữ liệu đầu vào |

## 14. Bài tập thực hành

Dùng tình huống doanh nghiệp ở mục 12. Bảng orders có grain một dòng cho mỗi dòng sản phẩm trong đơn hàng, với order_id có thể lặp.

**Câu 1.** Phân biệt Looker, LookML và Data Studio.

**Câu 2.** Nêu lịch sử tên gọi của Data Studio và tên hiện hành tại tháng 12/2026.

**Câu 3.** Giải thích vai trò của model file, view file và Explore trong LookML.

**Câu 4.** Phân biệt dimension và measure. Cho ba ví dụ mỗi loại trong dữ liệu bán hàng.

**Câu 5.** Vì sao Order Count cần COUNT DISTINCT thay vì COUNT(*)?

**Câu 6.** Mô tả luồng từ người dùng chọn trường trong Explore đến SQL chạy trên database.

**Câu 7.** Nêu các bước phát triển LookML có Git và review.

**Câu 8.** Phân biệt connector, data source và report trong Data Studio.

**Câu 9.** Nêu khác biệt giữa Looker measure và Data Studio metric/calculated field.

**Câu 10.** Data Studio có thể dùng dữ liệu từ Looker Explore không? Nêu luồng kết nối.

**Câu 11.** Vì sao không phải mọi LookML parameter đều được chỉnh sửa từ Data Studio?

**Câu 12.** Phân biệt quyền report, credentials và quyền truy cập dữ liệu nguồn.

**Câu 13.** Doanh nghiệp cần chuẩn hóa KPI cho 20 dashboard và tạo report marketing nhanh. Đề xuất kiến trúc kết hợp.

**Câu 14.** Nêu kiểm tra cần làm để tránh nhân đôi doanh thu khi join hoặc blend.

### Gợi ý tự đối chiếu

1. Looker là nền tảng BI; LookML là ngôn ngữ semantic modeling của Looker; Data Studio là công cụ tạo và chia sẻ report.
2. Google Data Studio → Looker Studio từ 2022 → Data Studio trở lại tên cũ vào tháng 4/2026.
3. Model tổ chức connection, Explore và join; view định nghĩa dimension/measure; Explore là điểm người dùng chọn trường để truy vấn.
4. Dimension: Region, Category, Order Date. Measure: Total Sales, Order Count, Units Sold.
5. Vì một đơn có thể chứa nhiều dòng sản phẩm; COUNT(*) đếm dòng, COUNT DISTINCT đếm đơn duy nhất.
6. Người dùng chọn dimension/measure/filter → Looker tạo SQL dựa trên LookML → database thực thi → Looker trả kết quả cho Explore.
7. Tạo branch, sửa model/view, validate, chạy truy vấn mẫu, review, merge và deploy.
8. Connector là cơ chế kết nối; data source là cấu hình kết nối cụ thể; report là tài liệu trực quan chứa chart, table và controls.
9. Looker measure được khai báo trong LookML/Explore; Data Studio metric là aggregation trên data source, calculated field được tạo ở source hoặc chart.
10. Có. Tạo data source bằng Looker connector, chọn model/Explore được cấp quyền, rồi dùng các trường Explore trong report.
11. Vì connector chỉ hỗ trợ một phần metadata và tham số LookML; định nghĩa gốc được quản trị trong Looker.
12. Quyền report cho phép mở/sửa asset; credentials quyết định danh tính dùng để truy cập nguồn; quyền nguồn quyết định dữ liệu nào được phép đọc.
13. Dùng Looker/LookML làm semantic layer trung tâm cho KPI; Data Studio kết nối Explore và tạo report marketing, đồng thời blend nguồn quảng cáo sau khi kiểm tra grain.
14. Kiểm tra grain, khóa duy nhất, cardinality, relationship, số dòng trước/sau join, tổng Sales và số OrderID distinct.

### Checklist nghiệm thu phân biệt và lựa chọn Looker/Data Studio

- [ ] Đã dùng đúng tên sản phẩm Data Studio hiện hành và ghi chú tên cũ Looker Studio.
- [ ] Đã phân biệt Looker với Data Studio.
- [ ] Đã giải thích vai trò LookML.
- [ ] Đã phân biệt model, view và Explore.
- [ ] Đã phân biệt dimension và measure.
- [ ] Đã kiểm tra grain và join relationship.
- [ ] Đã hiểu cách Looker tạo SQL từ Explore.
- [ ] Đã nêu workflow Git, validation, review và deploy.
- [ ] Đã phân biệt connector, data source và report.
- [ ] Đã phân biệt Looker measure với Data Studio metric/calculated field.
- [ ] Đã giải thích khả năng Data Studio kết nối Looker Explore.
- [ ] Đã nêu giới hạn hỗ trợ LookML qua connector.
- [ ] Đã kiểm tra credentials và quyền dữ liệu.
- [ ] Đã kiểm tra blend và nguy cơ nhân bản dòng.
- [ ] Đã chọn công cụ theo nhu cầu governance, self-service và reporting.
- [ ] Đã đối soát KPI với warehouse.
- [ ] Có tài liệu định nghĩa chỉ số và owner.
- [ ] Có hướng dẫn sử dụng report và quyền truy cập cho người nhận.

## 15. Tài liệu tham khảo chính thức

- [Google Cloud — Introduction to LookML](https://docs.cloud.google.com/looker/docs/what-is-lookml): LookML project, model, view, Explore và luồng tạo SQL.
- [Google Cloud — LookML terms and concepts](https://docs.cloud.google.com/looker/docs/lookml-terms-and-concepts): cấu trúc project, model, view và Explore.
- [Google Cloud — Welcome to Data Studio](https://docs.cloud.google.com/data-studio/welcome): tên sản phẩm, connector, report, chia sẻ và Data Studio Pro.
- [Google Cloud — Looker Studio Help Center announcement](https://support.google.com/looker-studio/answer/15400443?hl=en): thông báo đổi tên Google Data Studio thành Looker Studio vào năm 2022.
- [Google Cloud — Looker and Data Studio shared terms and concepts](https://docs.cloud.google.com/looker/docs/looker-and-studio-shared-terms-glossary): khác biệt giữa dimension, measure/metric, report, credentials, filter và calculated field.
- [Google Cloud — Understand Looker Explore data on a Data Studio report](https://docs.cloud.google.com/data-studio/looker-explore-data-on-a-report): cách Data Studio sử dụng Looker Explore và giới hạn hỗ trợ metadata.

**Ghi nhớ:** Looker dùng LookML để định nghĩa semantic model, quan hệ bảng, dimension, measure và Explore có quản trị. Data Studio là công cụ tạo report trực quan từ connector và data source; sản phẩm từng mang tên Looker Studio và trở lại tên Data Studio vào tháng 4/2026. Data Studio có thể kết nối Looker Explore để tái sử dụng mô hình, nhưng không thay thế môi trường phát triển LookML. Hãy chọn công cụ theo nhu cầu quản trị chỉ số, truy vấn tự phục vụ, kết nối dữ liệu và phân phối báo cáo.
