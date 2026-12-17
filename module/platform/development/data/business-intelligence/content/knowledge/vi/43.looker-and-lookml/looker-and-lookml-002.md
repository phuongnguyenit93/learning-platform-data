# Kết nối cơ sở dữ liệu và tổ chức dự án LookML theo miền nghiệp vụ

## 1. Vì sao cần thiết kế kết nối và dự án LookML ngay từ đầu?

Looker là nền tảng phân tích dữ liệu của Google Cloud. LookML là ngôn ngữ mô hình hóa khai báo dùng để định nghĩa cách Looker truy cập bảng dữ liệu, kết hợp dữ liệu và trình bày các trường phân tích cho người dùng.

Bài này nói về **Looker có sử dụng LookML**, không phải Looker Studio. Looker Studio là sản phẩm báo cáo riêng và không dùng cấu trúc LookML project, model, view và Explore được trình bày trong bài.

Một triển khai Looker thường có hai lớp cấu hình liên quan nhưng khác nhau:

- **Database connection:** khai báo cách Looker kết nối tới hệ quản trị cơ sở dữ liệu, gồm dialect, máy chủ, database, schema, phương thức xác thực và các thiết lập kết nối.
- **LookML project:** tổ chức model, view, Explore và các tệp LookML để chuyển dữ liệu kỹ thuật thành mô hình phân tích theo nghiệp vụ.

Nếu chỉ tạo kết nối mà không tổ chức LookML tốt, người dùng có thể thấy nhiều Explore trùng lặp, tên trường khó hiểu, phép tính KPI không thống nhất hoặc join làm nhân bản số liệu. Nếu tổ chức project không gắn với miền nghiệp vụ, việc phân quyền, kiểm thử, tái sử dụng và phát hành cũng khó kiểm soát.

Bài này hướng dẫn đi từ kết nối cơ sở dữ liệu đến thiết kế LookML project theo miền như Sales, Finance và Inventory, đồng thời xây dựng quy trình kiểm thử và phát hành có kiểm soát.

Bài thuộc chương **Looker và LookML** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt database connection với LookML project.
2. Xác định thông tin cần chuẩn bị trước khi kết nối database.
3. Chọn SQL dialect và cấu hình host, database, schema phù hợp.
4. Thiết kế tài khoản truy cập database theo nguyên tắc quyền tối thiểu.
5. Kiểm tra network, SSL, SSH hoặc private connectivity.
6. Giải thích vai trò của connection trong model file.
7. Phân biệt project, model, view và Explore.
8. Tổ chức thư mục LookML theo miền nghiệp vụ.
9. Xác định ranh giới project dựa trên ownership, nguồn dữ liệu và vòng đời phát hành.
10. Thiết kế join và relationship để tránh sai số tổng hợp.
11. Quản lý Development Mode, Git và Production Mode.
12. Kiểm tra LookML, dữ liệu và quyền truy cập trước khi phát hành.

## 2. Kiến trúc tổng thể: từ database tới Explore

Có thể hình dung luồng dữ liệu trong Looker như sau:

~~~mermaid
flowchart TD
    A["Database / Data Warehouse"] --> B["Database Connection"]
    B --> C["LookML Model"]
    C --> D["Views"]
    C --> E["Explores"]
    D --> E
    E --> F["Looker Explore UI"]
    F --> G["Business users"]
    H["Git repository"] <--> I["LookML Project"]
    I --> C
~~~

Các thành phần có vai trò riêng:

| Thành phần | Vai trò |
|---|---|
| Database | Lưu dữ liệu giao dịch, dimension, fact hoặc data mart. |
| Database connection | Xác định cách Looker truy cập database. |
| LookML project | Nhóm các tệp LookML có quan hệ và được quản lý cùng nhau. |
| Model file | Chọn connection, include các file cần thiết và khai báo Explore. |
| View file | Định nghĩa dimension, measure và cách ánh xạ tới bảng hoặc derived table. |
| Explore | Điểm bắt đầu để người dùng truy vấn một tập dữ liệu và các view liên quan. |
| Git repository | Lưu lịch sử thay đổi và hỗ trợ cộng tác, review, deploy. |

**Connection không phải project.** Một connection có thể được nhiều model sử dụng nếu quyền và cấu hình cho phép. Một project có thể có một hoặc nhiều model file. Mỗi model file chọn một connection cụ thể.

**Project không phải database schema.** Project là đơn vị tổ chức mã LookML và thường được liên kết với một Git repository; schema là namespace các bảng trong database.

## 3. Chuẩn bị thông tin trước khi kết nối database

Trước khi tạo connection, làm việc với database administrator hoặc data platform team để thu thập thông tin.

### 3.1. Thông tin hệ thống

| Thông tin | Ví dụ | Mục đích |
|---|---|---|
| Database engine | BigQuery, Snowflake, PostgreSQL, Redshift | Chọn SQL dialect phù hợp. |
| Hostname hoặc endpoint | db-analytics.company.internal | Địa chỉ máy chủ hoặc endpoint. |
| Port | Theo cấu hình database | Cổng kết nối. |
| Database/catalog | analytics | Xác định database cần truy cập. |
| Default schema/dataset | sales_mart | Schema mặc định khi truy vấn hoặc sinh LookML. |
| Username hoặc service identity | looker_readonly | Danh tính kết nối. |
| Authentication method | Password, OAuth, service account, certificate | Cách xác thực được hỗ trợ. |
| Network route | IP allowlist, private network, SSH tunnel | Cho phép Looker tới database. |
| Encryption | SSL/TLS hoặc cơ chế tương ứng | Bảo vệ dữ liệu khi truyền. |
| Time zone | UTC hoặc múi giờ nghiệp vụ | Tránh lệch ngày và thời gian trong báo cáo. |

Tên trường và tùy chọn chính xác phụ thuộc SQL dialect và loại triển khai Looker. Ví dụ BigQuery có khái niệm project/dataset và cách xác thực riêng; Snowflake hoặc PostgreSQL có cấu hình host, warehouse, database, schema hoặc role khác nhau.

### 3.2. Thông tin nghiệp vụ

Không nên kết nối database chỉ dựa trên endpoint. Hãy xác định:

- Schema nào chứa dữ liệu đã được chuẩn hóa.
- Bảng nào là fact, bảng nào là dimension.
- Grain của mỗi bảng.
- Khóa chính và khóa ngoại.
- Cột thời gian dùng cho báo cáo.
- Các cột nhạy cảm cần hạn chế.
- Bảng nào được phép dùng cho BI.
- Có cần schema riêng để tạo temporary table hoặc Persistent Derived Table (PDT) không.
- Ai là owner nghiệp vụ của dữ liệu.

Một data mart được chuẩn bị tốt thường giúp LookML đơn giản hơn và giảm rủi ro join sai grain.

## 4. Chọn đúng SQL dialect

SQL dialect cho biết cách Looker chuyển LookML thành SQL phù hợp với database đích.

Ví dụ, cú pháp xử lý ngày, hàm chuỗi, kiểu dữ liệu, giới hạn truy vấn và cách tạo bảng tạm có thể khác giữa các hệ quản trị.

Khi tạo connection:

1. Xác định chính xác database engine và phiên bản được hỗ trợ.
2. Chọn dialect tương ứng trong trang cấu hình connection.
3. Kiểm tra các tùy chọn riêng của dialect.
4. Không chọn dialect gần giống chỉ vì tên database tương tự.
5. Chạy kiểm tra connection và một truy vấn đơn giản.
6. Kiểm tra SQL do Looker sinh ra với những phép tính quan trọng.

Nếu dialect sai, connection có thể thất bại hoặc một số truy vấn LookML tạo SQL không hợp lệ.

Với Looker (Google Cloud core), danh sách dialect được hỗ trợ và cách kết nối có thể khác với một số môi trường Looker khác. Hãy kiểm tra tài liệu đúng loại instance trước khi triển khai.

## 5. Tạo database connection trong Looker

Người có quyền quản trị hoặc quyền quản lý connection phù hợp có thể tạo connection trong khu vực quản trị.

Quy trình khái quát:

1. Mở **Admin**.
2. Chọn **Connections** trong nhóm cấu hình database.
3. Chọn **Add Connection**.
4. Nhập tên connection.
5. Chọn SQL dialect.
6. Nhập host, port, database và default schema theo dialect.
7. Chọn phương thức xác thực.
8. Cấu hình SSL, SSH hoặc private connectivity nếu cần.
9. Cấu hình các tùy chọn truy vấn, connection pool hoặc PDT nếu có yêu cầu.
10. Chọn kiểm tra connection.
11. Đọc toàn bộ trạng thái kiểm tra và sửa lỗi trước khi lưu.

Tên connection là tên tham chiếu nội bộ trong Looker. Nó không nhất thiết phải trùng với tên database hoặc schema. Model file dùng chính tên này trong tham số connection.

Ví dụ tên:

- warehouse_sales_dev
- warehouse_sales_test
- warehouse_sales_prod

Đặt tên thể hiện rõ hệ thống, miền nghiệp vụ và môi trường.

### 5.1. Kiểm tra connection sau khi tạo

Không chỉ nhìn trạng thái thành công chung. Kiểm tra:

- Looker có phân giải được hostname không?
- Kết nối có tới được port không?
- SSL/TLS có xác thực đúng không?
- Database có nhận danh tính kết nối không?
- Tài khoản có quyền đọc schema và bảng cần thiết không?
- Default schema có được nhận diện không?
- Truy vấn thử có chạy được không?
- Có quyền tạo bảng trung gian trong scratch schema nếu dùng PDT không?

Connection test thành công chỉ chứng minh đường kết nối và các kiểm tra được hỗ trợ đang hoạt động. Nó không chứng minh mọi bảng đều có quyền truy cập hoặc mọi truy vấn nghiệp vụ đều đúng.

## 6. Bảo mật tài khoản và network

Database connection là ranh giới bảo mật quan trọng. Tài khoản kết nối cần có quyền đủ để thực hiện truy vấn, nhưng không nên dùng tài khoản quản trị database.

### 6.1. Quyền tối thiểu cho tài khoản BI

Một tài khoản chỉ đọc có thể được cấp:

- Quyền CONNECT hoặc quyền tương đương.
- SELECT trên các schema và bảng được phê duyệt.
- Quyền đọc view hoặc materialized view cần dùng.
- Quyền truy cập metadata cần thiết cho schema discovery.
- Quyền tạo và quản lý đối tượng trong scratch schema riêng nếu tổ chức dùng PDT.

Không cấp quyền ghi vào bảng giao dịch sản xuất nếu Looker chỉ cần đọc dữ liệu. Nếu cần PDT, tách quyền tạo đối tượng trung gian khỏi quyền sửa dữ liệu nghiệp vụ.

### 6.2. Không lưu bí mật trong LookML

Không đưa username, password, token hoặc private key vào file .model.lkml, .view.lkml hoặc Git.

Thông tin xác thực nên được quản lý trong cấu hình connection, cơ chế secret phù hợp và chính sách bảo mật của tổ chức.

Với OAuth hoặc user attributes, cần hiểu rõ danh tính nào thực hiện truy vấn:

- Một tài khoản dùng chung cho connection.
- Danh tính người dùng cuối được ủy quyền.
- Service account hoặc cơ chế xác thực riêng của database.

Cách xác thực ảnh hưởng đến quyền dữ liệu, audit và khả năng tái lập truy vấn. Không mặc định mọi connection đều chạy dưới cùng một danh tính.

### 6.3. Network và mã hóa

Tùy kiến trúc, có thể cần:

- Allowlist địa chỉ IP outbound của Looker.
- SSL/TLS để mã hóa đường truyền.
- SSH tunnel theo hướng dẫn triển khai.
- Private IP hoặc private connectivity.
- Firewall rule giới hạn nguồn và cổng.
- Chứng thư và cơ chế xác thực máy chủ.

Không mở database ra Internet công khai chỉ để thử kết nối. Hãy dùng phương thức network được đội hạ tầng và bảo mật phê duyệt.

## 7. Connection, schema và model file liên hệ với nhau thế nào?

Một connection xác định database endpoint và cách xác thực. Một model file chọn connection bằng tham số connection.

Ví dụ model file:

~~~lookml
connection: "warehouse_sales_dev"

include: "/views/*.view.lkml"

explore: orders {
  label: "Đơn hàng"
}
~~~

Trong ví dụ:

- warehouse_sales_dev là tên database connection đã được cấu hình trong Looker.
- include chỉ định các view file mà model có thể sử dụng.
- explore tạo điểm bắt đầu truy vấn tên orders.

Model file không chứa mật khẩu hoặc hostname. Những thông tin đó thuộc cấu hình connection.

### 7.1. Default schema

Default schema là schema Looker dùng khi truy vấn hoặc sinh LookML mà tên bảng không chỉ rõ schema khác.

Ví dụ trong view:

~~~lookml
view: orders {
  sql_table_name: sales_mart.orders ;;
}
~~~

Nếu không ghi schema đầy đủ, Looker có thể dùng default schema của connection, tùy dialect.

Để tránh nhầm nguồn dữ liệu, nên dùng tên schema rõ ràng cho các bảng quan trọng và kiểm tra SQL sinh ra trong SQL Runner hoặc Explore.

### 7.2. Connection scope

Một số cấu hình cho phép giới hạn connection chỉ dùng cho project cụ thể hoặc cho phạm vi rộng hơn. Chọn scope theo chính sách quản trị.

Không chia sẻ connection rộng cho mọi project nếu các project có yêu cầu bảo mật hoặc dữ liệu khác nhau. Ngược lại, không tạo connection trùng lặp vô ích khi cùng một nguồn, cùng danh tính và cùng chính sách có thể được dùng an toàn.

## 8. Phân biệt Project, Model, View và Explore

Đây là bốn khái niệm cốt lõi của LookML.

| Thành phần | Ý nghĩa | Câu hỏi nó trả lời |
|---|---|---|
| Project | Tập hợp file LookML được quản lý cùng nhau, thường có Git repository riêng. | Những định nghĩa nào thuộc cùng phạm vi phát triển và phát hành? |
| Model | File .model.lkml chọn connection và khai báo các Explore. | Người dùng được truy vấn những tập dữ liệu nào? |
| View | File .view.lkml định nghĩa các trường và cách truy cập bảng hoặc derived table. | Một bảng hoặc tập dữ liệu có những chiều và chỉ số nào? |
| Explore | Giao diện truy vấn bắt đầu từ một view và có thể join thêm view khác. | Người dùng có thể phân tích dữ liệu theo những mối quan hệ nào? |

Project thường có ít nhất một model file và một view file. Project có thể chứa manifest, dashboard, Explore file, data test hoặc những file hỗ trợ khác.

### 8.1. Model file

Model file:

- Chọn database connection.
- Include view, Explore hoặc file cần thiết.
- Khai báo Explore và join.
- Đặt các tùy chọn mô hình ở cấp model.

Tên model thường lấy từ tên file .model.lkml và phải duy nhất trong instance Looker. Không tạo hai model file cùng tên ở các project khác nhau.

### 8.2. View file

View file định nghĩa:

- Dimension.
- Dimension group.
- Measure.
- Primary key.
- SQL table name hoặc derived table.
- Description và label cho người dùng.
- Các thuộc tính hiển thị và định dạng.

Ví dụ view:

~~~lookml
view: orders {
  sql_table_name: sales_mart.orders ;;

  dimension: order_id {
    primary_key: yes
    sql: ${TABLE}.order_id ;;
  }

  dimension: customer_id {
    sql: ${TABLE}.customer_id ;;
  }

  dimension_group: created {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.created_at ;;
  }

  measure: order_count {
    type: count
  }

  measure: net_sales {
    type: sum
    sql: ${TABLE}.net_sales ;;
    value_format_name: decimal_2
  }
}
~~~

Ví dụ này giả định bảng orders có một dòng trên mỗi đơn hàng và order_id là khóa duy nhất. Nếu bảng thực tế có nhiều dòng trên mỗi đơn, phải điều chỉnh grain và measure.

### 8.3. Explore

Explore là nơi người dùng bắt đầu truy vấn. Nó có thể kết hợp view gốc với các view liên quan bằng join.

Ví dụ:

~~~lookml
explore: orders {
  label: "Đơn hàng"

  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.id} ;;
    relationship: many_to_one
  }
}
~~~

Trong ví dụ:

- orders là view gốc.
- customers là view được join.
- left_outer giữ các đơn hàng ngay cả khi không tìm thấy customer tương ứng.
- many_to_one mô tả nhiều đơn hàng có thể thuộc về một khách hàng.

Phải xác minh relationship từ dữ liệu thực tế. Khai báo sai cardinality có thể khiến measure bị nhân bản hoặc Looker tổng hợp sai.

## 9. Tổ chức LookML project theo miền nghiệp vụ

Miền nghiệp vụ là phạm vi dữ liệu và quy tắc phục vụ một nhóm quyết định cụ thể.

Ví dụ:

| Miền | Đối tượng chính | Câu hỏi nghiệp vụ |
|---|---|---|
| Sales | Orders, order lines, customers, sales channels | Doanh thu, đơn hàng và hiệu suất bán hàng ra sao? |
| Finance | Invoices, payments, ledger, accounts | Doanh thu ghi nhận, công nợ và biên lợi nhuận thế nào? |
| Inventory | Products, stock balances, movements, warehouses | Tồn kho, luân chuyển và thiếu hàng ra sao? |
| Marketing | Campaigns, leads, attribution, conversions | Chi phí và hiệu quả chiến dịch thế nào? |
| Customer Service | Tickets, SLA, resolutions, agents | Chất lượng và tốc độ hỗ trợ ra sao? |

Tổ chức project theo miền giúp:

- Business owner chịu trách nhiệm định nghĩa KPI.
- Data owner xác nhận nguồn và chất lượng dữ liệu.
- BI developer quản lý LookML và logic join.
- Nhóm người dùng tìm được Explore theo ngôn ngữ nghiệp vụ.
- Thay đổi trong một miền có thể được review và phát hành theo phạm vi rõ.

### 9.1. Không phải mỗi dashboard là một project

Một project không nên được tạo cho từng dashboard hoặc từng yêu cầu ad hoc. Nếu mỗi dashboard có model và view riêng, định nghĩa doanh thu, khách hàng và ngày có thể bị lặp lại nhiều lần.

Nên tạo một miền có các Explore dùng chung, ví dụ:

- Sales Orders.
- Sales by Customer.
- Sales by Product.
- Sales by Store.

Các dashboard khác nhau có thể sử dụng cùng Explore và cùng định nghĩa metric.

### 9.2. Khi nào nên tách project?

Cân nhắc tách project khi có một hoặc nhiều khác biệt đáng kể:

- Miền nghiệp vụ có owner và vòng đời phát hành riêng.
- Quyền truy cập mã hoặc dữ liệu cần tách.
- Nguồn dữ liệu hoặc database connection khác biệt rõ.
- Nhóm phát triển cần nhịp release độc lập.
- Model có quy mô và quy tắc riêng, khó quản trị trong cùng codebase.
- Chính sách tuân thủ yêu cầu ranh giới quản lý rõ.

Không tách chỉ vì có thêm một nhóm người dùng. Một project có thể phục vụ nhiều nhóm nếu ownership, quyền và release process vẫn rõ ràng.

### 9.3. Khi nào có thể dùng chung project?

Dùng chung project có thể hợp lý khi:

- Các Explore sử dụng cùng data platform và tiêu chuẩn mô hình.
- Nhóm phát triển có chung quy trình review và release.
- Các định nghĩa dùng chung cần được đồng bộ.
- Quyền truy cập project không cần tách biệt.
- Thay đổi giữa các miền có quan hệ chặt chẽ.

Có thể đặt nhiều model file trong một project nếu cần các mô hình truy vấn khác nhau. Tuy nhiên, tên model phải duy nhất trong toàn instance và mỗi model cần xác định connection rõ ràng.

## 10. Ví dụ cấu trúc project theo miền Sales

Một cấu trúc tham khảo:

~~~text
sales_analytics/
|
+-- manifest.lkml
|
+-- models/
|   +-- sales.model.lkml
|
+-- views/
|   +-- orders.view.lkml
|   +-- order_items.view.lkml
|   +-- customers.view.lkml
|   +-- products.view.lkml
|   +-- stores.view.lkml
|
+-- tests/
    +-- sales_data_tests.lkml
~~~

Đây là cách tổ chức minh họa. Tên file và thư mục có thể thay đổi theo quy ước nhóm; LookML paths có phân biệt chữ hoa/chữ thường.

Model file có thể include các file cần thiết:

~~~lookml
connection: "warehouse_sales_prod"

include: "/views/*.view.lkml"
include: "/tests/*.lkml"
~~~

Nếu Explore được đặt trong file riêng, file đó phải được include để model nhận diện. Trong project nhỏ, có thể khai báo Explore trực tiếp trong model file thay vì tạo thư mục explores.

Không nên include mọi file trong project một cách tùy tiện. Include quá rộng có thể làm tăng thời gian validation và đưa các view hoặc PDT không cần thiết vào model.

### 10.1. Model Sales

Ví dụ model file:

~~~lookml
connection: "warehouse_sales_prod"

include: "/views/*.view.lkml"
include: "/tests/*.lkml"

explore: orders {
  label: "Đơn hàng"

  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.id} ;;
    relationship: many_to_one
  }

  join: order_items {
    type: left_outer
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
~~~

Đây là ví dụ khung. Trước khi dùng, cần xác minh:

- orders.order_id có duy nhất trong view orders không.
- customers.id có duy nhất trong view customers không.
- order_items có nhiều dòng cho mỗi order_id hay không.
- Measure nào được tính từ Orders và measure nào được tính từ Order Items.
- Join có tạo fanout làm tăng tổng doanh thu hoặc số đơn không.

### 10.2. View dùng chung

Một view customers có thể cung cấp các dimension như Customer ID, Customer Name, Segment và Region. Nhưng chỉ nên đưa vào Explore khi quan hệ với view gốc đã được kiểm chứng.

Nếu customer dimension có lịch sử thay đổi theo thời gian (SCD Type 2), cần xác định join theo customer key và khoảng hiệu lực, không chỉ nối bằng business key hiện tại.

## 11. Tổ chức miền Finance và Inventory

Không nên dùng một Explore Sales để trả lời mọi câu hỏi tài chính hoặc tồn kho nếu grain và định nghĩa khác nhau.

### 11.1. Finance project

Các view có thể gồm:

- invoices.
- invoice_lines.
- payments.
- general_ledger_entries.
- accounts.
- fiscal_calendar.

Các Explore có thể gồm:

- Invoice Analysis.
- Receivables.
- Revenue Recognition.
- General Ledger.

Cần thống nhất:

- Ngày hóa đơn, ngày ghi nhận và ngày thanh toán.
- Gross revenue, net revenue và recognized revenue.
- Currency conversion và exchange rate date.
- Fiscal period và accounting calendar.
- Grain của journal entry và invoice line.

Không dùng tổng invoice thay cho doanh thu đã ghi nhận nếu chính sách kế toán có điều kiện ghi nhận riêng.

### 11.2. Inventory project

Các view có thể gồm:

- products.
- warehouses.
- stock_balances.
- inventory_movements.
- purchase_orders.
- goods_receipts.

Các Explore có thể gồm:

- Stock Position.
- Inventory Movement.
- Replenishment.
- Warehouse Performance.

Cần thống nhất:

- Snapshot grain theo ngày, kho và sản phẩm.
- Movement grain theo giao dịch nhập/xuất.
- Available quantity khác on-hand quantity.
- Reserved stock khác sellable stock.
- Đơn vị đo và quy đổi đơn vị.
- Ngày snapshot và timezone.

Một bảng snapshot tồn kho không thể cộng dồn theo thời gian như bảng movement. LookML phải thể hiện đúng grain và loại measure.

## 12. Tái sử dụng logic giữa các miền

Một số khái niệm được dùng ở nhiều miền, ví dụ Date, Product, Organization, Region và Currency.

Trước khi sao chép view sang nhiều project, xác định đâu là định nghĩa dùng chung và đâu là thuộc tính riêng của miền.

Các cách tổ chức có thể gồm:

- Duy trì một project dùng chung cho các định nghĩa nền tảng được quản trị tập trung.
- Dùng project import để tái sử dụng file hoặc Explore được chia sẻ theo cơ chế LookML hỗ trợ.
- Dùng naming convention và data contract thống nhất giữa các project.
- Chỉ tạo bản sao khi có lý do rõ về quyền, nguồn hoặc vòng đời.

Không thể include trực tiếp một model file từ project khác như một file nội bộ. Nếu cần tái sử dụng giữa các project, hãy xem xét project import và các file được hỗ trợ, chẳng hạn view hoặc Explore file.

Khi tái sử dụng, cần kiểm tra connection của model nhận file, schema tương ứng và các tham chiếu trong Explore. Cùng một LookML file có thể tạo lỗi nếu model sử dụng connection hoặc schema khác với giả định ban đầu.

## 13. Thiết kế naming convention và metadata

Một project dễ bảo trì cần quy ước tên nhất quán.

### 13.1. Quy ước file

Ví dụ:

| Loại | Quy ước |
|---|---|
| Project | sales_analytics |
| Model | sales.model.lkml |
| View | orders.view.lkml |
| Explore file | sales.explore.lkml |
| Data test | sales_data_tests.lkml |
| Connection | warehouse_sales_prod |

Tên file nên ngắn, mô tả miền và đối tượng, dùng chữ thường và tránh tên quá chung như data1 hoặc final_model.

### 13.2. Quy ước field

Ví dụ:

- Dimension: order_id, customer_name, order_status.
- Dimension group: order_created, payment_received.
- Measure: order_count, net_sales, gross_margin.
- Label cho người dùng: Đơn hàng, Doanh thu thuần, Biên lợi nhuận gộp.

Tên kỹ thuật có thể dùng tiếng Anh nhất quán, còn label và description có thể dùng ngôn ngữ của người dùng.

### 13.3. Mô tả và owner

Mỗi model, Explore, view và metric quan trọng nên có:

- Description rõ nghĩa.
- Business owner.
- Technical owner.
- Nguồn dữ liệu.
- Grain.
- Định nghĩa KPI.
- Đơn vị đo.
- Quy tắc thời gian và timezone.
- Điều kiện lọc mặc định nếu có.

Metadata tốt giúp người dùng tự phục vụ mà không phải hỏi lại nhóm BI về ý nghĩa của từng trường.

## 14. Kiểm soát grain, primary key và relationship

Một lỗi nghiêm trọng trong LookML là khai báo sai mối quan hệ giữa các view.

Ví dụ:

- Orders: một dòng mỗi Order ID.
- Customers: một dòng mỗi Customer ID.
- Order Items: nhiều dòng mỗi Order ID.

Quan hệ:

- Orders → Customers: many_to_one.
- Orders → Order Items: one_to_many.

Trong LookML, nên khai báo relationship cho mỗi join và khai báo primary key đúng trong mỗi view khi có thể.

Ví dụ:

~~~lookml
view: customers {
  sql_table_name: sales_mart.customers ;;

  dimension: id {
    primary_key: yes
    sql: ${TABLE}.customer_id ;;
  }
}
~~~

Nếu customer_id không duy nhất do nhiều hệ thống nguồn, cần tạo khóa định danh chuẩn trước khi khai báo primary_key.

### 14.1. Kiểm tra fanout

Giả sử một đơn có 3 dòng sản phẩm. Khi join Orders với Order Items, một số measure ở cấp Orders có thể bị lặp trên từng dòng item.

Nếu tổng Sales ở Orders là 1.000, sau join một đơn có ba item, phép tổng hợp ngây thơ có thể thành 3.000.

Cách kiểm tra:

- Đếm distinct Order ID trước và sau join.
- So sánh SUM doanh thu ở grain Orders và Explore đã join.
- Kiểm tra primary key và relationship.
- Dùng measure và symmetric aggregate theo cơ chế Looker hỗ trợ khi phù hợp.
- Ưu tiên mô hình hóa đúng grain ở nguồn dữ liệu nếu có thể.

Không khai báo relationship để làm validator hết cảnh báo nếu cardinality thực tế không đúng. Relationship là thông tin về dữ liệu, không phải tùy chọn trang trí.

## 15. Development Mode, Git và Production Mode

Looker hỗ trợ quy trình phát triển LookML theo nhánh Git.

Các khái niệm:

- **Production Mode:** phiên bản mô hình đang được người dùng thông thường sử dụng.
- **Development Mode:** bản làm việc riêng của developer để sửa LookML và thử nghiệm.
- **Git branch:** nhánh lưu các thay đổi của developer.
- **Commit:** ghi nhận một nhóm thay đổi có ý nghĩa.
- **Merge:** hợp nhất thay đổi vào nhánh chính theo quy trình.
- **Deploy to Production:** đưa phiên bản đã được phê duyệt lên môi trường sản xuất.

Quy trình thông thường:

1. Bật Development Mode.
2. Tạo hoặc mở developer copy/branch.
3. Pull thay đổi mới nhất từ nhánh chính khi cần.
4. Chỉnh sửa view, model hoặc Explore.
5. Chạy LookML validation.
6. Chạy data tests nếu project có khai báo.
7. Kiểm tra Explore và kết quả SQL.
8. Commit thay đổi.
9. Tạo pull request hoặc merge theo chính sách nhóm.
10. Developer có quyền deploy phát hành lên Production.
11. Kiểm tra lại Explore và dashboard sau deploy.

### 15.1. Vì sao không chỉnh trực tiếp Production?

Thay đổi LookML có thể ảnh hưởng nhiều dashboard, scheduled delivery và người dùng. Development Mode giúp kiểm tra thay đổi trong bản riêng trước khi phát hành.

Không nên bỏ qua review chỉ vì thay đổi có vẻ nhỏ. Đổi join, primary key hoặc measure có thể làm thay đổi kết quả ở nhiều Explore.

### 15.2. Một project thường tương ứng với một Git repository

Looker tích hợp Git để quản lý lịch sử file. Mỗi project thường được gắn với một repository; mỗi developer làm việc trên branch riêng trong Development Mode.

Chọn Git provider và phương thức SSH/HTTPS theo chính sách tổ chức. Kiểm tra deploy key, quyền repository và quy trình pull request.

Không đưa credentials database vào repository. Git chỉ quản lý mã LookML và các file project được phép version control.

## 16. Kiểm thử trước khi triển khai

Kiểm thử nên gồm nhiều lớp.

### 16.1. LookML validation

Kiểm tra:

- Syntax của model và view.
- Tên field được tham chiếu có tồn tại.
- File được include đúng.
- Model name không trùng.
- Explore và join tham chiếu đúng view.
- SQL expression có hợp lệ.
- Connection và schema được cấu hình đúng.

### 16.2. Data tests

LookML hỗ trợ khai báo data test bằng tham số test. Một data test thường gồm:

- explore_source: query dùng để kiểm tra.
- assert: điều kiện logic phải đúng với kết quả query.

Ví dụ mục tiêu test:

- Order ID không bị trùng ở grain Orders.
- Net Sales không âm trong tập giao dịch hợp lệ nếu nghiệp vụ quy định.
- Mỗi đơn PAID có Customer ID hợp lệ theo data contract.
- Tổng doanh thu tháng khớp với nguồn đối soát trong phạm vi sai số cho phép.

Cấu hình project có thể yêu cầu data tests phải chạy và đạt trước khi deploy. Hãy xác nhận thiết lập đó thay vì giả định mọi project đều có cùng chính sách.

### 16.3. Kiểm thử nghiệp vụ

Đối chiếu với nguồn kiểm soát:

- Tổng số đơn.
- Tổng doanh thu thuần.
- Số khách hàng duy nhất.
- Tỷ lệ hoàn/hủy.
- Tổng theo ngày, tháng, cửa hàng và vùng.
- Trường hợp không có dữ liệu hoặc dữ liệu NULL.

Kiểm tra cả các truy vấn đơn giản và các Explore có nhiều join.

## 17. Quy trình Dev, Test và Production theo miền

Một mô hình quản trị có thể chia trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Phê duyệt KPI, population và cách diễn giải. |
| Data owner | Xác nhận nguồn, grain, chất lượng và quyền dữ liệu. |
| LookML developer | Xây dựng view, model, Explore và kiểm thử. |
| Reviewer | Kiểm tra thay đổi, join, metric và tác động downstream. |
| Looker admin | Quản lý connection, quyền, project settings và deploy policy. |
| BI operations | Theo dõi lỗi truy vấn, hiệu năng và hoạt động vận hành. |

Mỗi miền nên có owner chính và người thay thế. Không để project chỉ phụ thuộc vào một developer duy nhất.

### 17.1. Ví dụ luồng phát hành Sales

~~~mermaid
flowchart TD
    A["Yêu cầu KPI Sales"] --> B["Business/Data owner xác nhận định nghĩa"]
    B --> C["Developer sửa LookML trên Development branch"]
    C --> D["LookML validation và data tests"]
    D --> E["Review thay đổi và đối soát Explore"]
    E --> F{"Đạt yêu cầu?"}
    F -->|Không| C
    F -->|Có| G["Merge / Commit theo quy trình"]
    G --> H["Deploy to Production"]
    H --> I["Kiểm tra dashboard và truy vấn sau deploy"]
~~~

Đối với thay đổi lớn, có thể dùng instance hoặc project riêng cho staging tùy kiến trúc, license và quy trình của tổ chức. Không mặc định mọi tenant có cùng mô hình môi trường.

## 18. Ví dụ hoàn chỉnh: thiết kế Sales project

Một doanh nghiệp bán lẻ có:

- Database warehouse chứa bảng orders, order_items, customers, products và stores.
- Nhóm Sales Operations sở hữu KPI doanh thu và đơn hàng.
- Nhóm BI quản lý LookML.
- Quản lý vùng cần xem doanh thu theo khu vực.
- Finance cần tái sử dụng định nghĩa doanh thu đã được phê duyệt.

### 18.1. Thiết kế connection

Tạo các connection theo môi trường nếu chính sách yêu cầu:

- warehouse_sales_dev.
- warehouse_sales_test.
- warehouse_sales_prod.

Mỗi connection có thể trỏ tới database/schema tương ứng, dùng tài khoản có quyền tối thiểu và được kiểm tra bằng truy vấn mẫu.

Không để model Development truy vấn nhầm schema Production nếu tổ chức yêu cầu cô lập dữ liệu thử nghiệm.

### 18.2. Thiết kế project

Project: sales_analytics.

Các thành phần:

- sales.model.lkml.
- orders.view.lkml.
- order_items.view.lkml.
- customers.view.lkml.
- products.view.lkml.
- stores.view.lkml.
- sales_data_tests.lkml.

Model file chọn connection theo môi trường và include các view cần thiết. Explore Orders kết hợp Customers, Order Items, Products và Stores với relationship đã xác minh.

### 18.3. Định nghĩa metric

Business owner phê duyệt:

- Order Count: số Order ID hợp lệ.
- Net Sales: doanh thu sau giảm giá và hoàn trả theo định nghĩa được thống nhất.
- Active Customers: số Customer ID có trạng thái ACTIVE trong Customer master.
- Average Order Value: Net Sales chia cho số đơn hợp lệ, với mẫu số khác 0.

Không tự suy diễn Net Sales chỉ từ tên cột. Phải thống nhất cách xử lý hủy đơn, hoàn hàng, thuế, vận chuyển và tiền tệ.

### 18.4. Kiểm tra quyền và kết quả

- Developer được quyền sửa LookML trong Development.
- Reviewer có quyền kiểm tra thay đổi.
- Business users chỉ truy cập Explore được cấp quyền.
- Row-level restrictions hoặc access filters được thiết kế theo chính sách dữ liệu.
- Không dựa vào việc ẩn field để thay thế kiểm soát truy cập nhạy cảm.
- Kết quả doanh thu được đối soát với báo cáo kiểm soát.
- Thay đổi chỉ deploy sau khi validation và test đạt.

## 19. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Connection test thất bại | Sai host, port, dialect, credentials hoặc network. | Kiểm tra từng lớp và đọc chi tiết trạng thái connection. |
| Connection test đạt nhưng Explore lỗi | Tài khoản thiếu quyền trên schema/table hoặc SQL sinh ra không hợp lệ. | Kiểm tra quyền đọc, schema và SQL. |
| Model không tìm thấy connection | Tên trong tham số connection không khớp tên connection đã cấu hình. | Kiểm tra chính xác tên connection. |
| Explore không xuất hiện | View/Explore file chưa được include hoặc model chưa khai báo Explore. | Kiểm tra include và model file. |
| Include báo không tìm thấy file | Sai đường dẫn hoặc chữ hoa/thường. | Đối chiếu đúng tên file và thư mục. |
| Hai project có model name trùng | Tên model không duy nhất trong instance. | Đặt tên model duy nhất. |
| Tổng doanh thu tăng sau join | Sai relationship hoặc fanout. | Kiểm tra grain, primary key và cardinality. |
| View có nhiều dòng trùng | Primary key khai báo sai hoặc grain view chưa rõ. | Kiểm tra khóa và bảng nguồn. |
| PDT không tạo được | Thiếu quyền ghi vào scratch schema hoặc cấu hình PDT. | Cấp quyền đúng phạm vi và kiểm tra cấu hình. |
| Developer thấy kết quả khác người dùng | Development và Production có dữ liệu hoặc LookML khác nhau. | Kiểm tra branch, connection và môi trường. |
| Deploy làm thay đổi dashboard | Metric hoặc Explore được dùng chung đã thay đổi. | Review phụ thuộc và kiểm thử regression trước deploy. |
| Project có quá nhiều file không dùng | Include wildcard quá rộng hoặc file cũ chưa dọn. | Include theo nhóm cần thiết và rà soát project. |
| Mỗi miền định nghĩa KPI khác nhau | Logic bị sao chép thay vì tái sử dụng có quản trị. | Chuẩn hóa metric dùng chung và chỉ rõ owner. |
| Không ai biết ai sở hữu model | Thiếu business/technical owner. | Ghi owner trong catalog và metadata project. |

## 20. Bài tập độc lập: tổ chức kết nối và Sales LookML project

Một công ty phân phối có:

- Warehouse PostgreSQL chứa orders, order_items, customers, products và stores.
- Schema nguồn raw và schema đã chuẩn hóa sales_mart.
- Nhóm Sales Operations gồm 12 người dùng báo cáo.
- Nhóm BI gồm 3 LookML developers.
- Finance cần dùng chung định nghĩa Net Sales.
- Quản lý vùng chỉ được xem dữ liệu vùng mình.
- Tổ chức có Development, Test và Production.
- Tài khoản database BI chỉ nên đọc dữ liệu đã được phê duyệt.

### 20.1. Yêu cầu

1. Liệt kê thông tin cần lấy từ database administrator trước khi tạo connection.
2. Đề xuất tên connection cho ba môi trường.
3. Nêu quyền tối thiểu của tài khoản database.
4. Giải thích vai trò của default schema sales_mart.
5. Đề xuất tên project và cấu trúc file LookML.
6. Nêu nội dung của model file và view files.
7. Thiết kế Explore Orders và các join cần có.
8. Xác định relationship giữa Orders, Customers và Order Items.
9. Nêu cách tránh nhân bản Net Sales khi join Order Items.
10. Đề xuất cách Finance tái sử dụng định nghĩa Net Sales.
11. Nêu quy trình Git, validation, review và deploy.
12. Đề xuất cách kiểm tra quyền theo Region.
13. Liệt kê điều kiện nghiệm thu trước Production.

### 20.2. Đáp án tự đối chiếu

**Thông tin connection:**

- PostgreSQL dialect và phiên bản được hỗ trợ.
- Host, port, database, schema.
- Tài khoản và phương thức xác thực.
- SSL/TLS hoặc private network.
- Quyền đọc schema sales_mart.
- Quyền scratch schema riêng nếu dùng PDT.
- Timezone và các thiết lập truy vấn cần thiết.

**Connection names:**

- warehouse_sales_dev.
- warehouse_sales_test.
- warehouse_sales_prod.

Tên chỉ là quy ước minh họa; cần ánh xạ đúng database/schema và credentials từng môi trường.

**Quyền database:**

Tài khoản BI chỉ có quyền đọc bảng/view được phê duyệt. Nếu có PDT, cấp quyền tạo và quản lý đối tượng trong scratch schema riêng, không cấp quyền sửa bảng giao dịch.

**Project structure:**

Project sales_analytics gồm model, views, Explore file nếu cần, tests và manifest nếu có cấu hình project-level. Không tạo một project cho mỗi dashboard.

**Explore và relationship:**

- Orders → Customers: many_to_one nếu Customer ID duy nhất trong Customers.
- Orders → Order Items: one_to_many nếu mỗi đơn có nhiều dòng hàng.
- Order Items → Products: many_to_one nếu Product ID duy nhất trong Products.
- Orders → Stores: many_to_one nếu Store ID duy nhất trong Stores.

Cần xác minh các khóa và grain thực tế trước khi khai báo.

**Tránh fanout:**

Tính Net Sales tại đúng grain, xác định nguồn measure và kiểm tra tổng trước/sau join. Không cộng measure Orders sau khi join một-nhiều nếu chưa dùng cơ chế xử lý fanout phù hợp.

**Tái sử dụng Net Sales:**

Finance và Sales cần thống nhất một định nghĩa có owner. Có thể dùng published semantic logic hoặc project reuse được quản trị; không sao chép hai công thức khác nhau rồi gọi cùng tên KPI.

**Quy trình phát hành:**

Developer làm việc trên branch Development, chạy validation và data tests, reviewer kiểm tra join/KPI, business owner đối soát, sau đó merge và deploy theo quyền. Kiểm tra Explore và dashboard sau deploy.

**Quyền theo Region:**

Dùng cơ chế access filter hoặc chính sách bảo mật phù hợp của Looker, gắn với user attribute/group và kiểm tra bằng tài khoản đại diện. Không chỉ ẩn Region field hoặc tạo filter dashboard như một biện pháp bảo mật.

**Điều kiện nghiệm thu:**

- Connection test đạt.
- Tài khoản chỉ truy cập schema được phê duyệt.
- Model dùng đúng connection môi trường.
- Explore hiển thị đúng view.
- Primary key và relationship đã kiểm tra.
- Tổng đơn và Net Sales đối soát đúng.
- Không có fanout ngoài ý muốn.
- Quyền theo Region được thử bằng nhiều tài khoản.
- Validation và data tests đạt.
- Có owner, Git history và quy trình deploy/rollback.

## 21. Checklist trước khi đưa LookML project vào sử dụng

### Database connection

- [ ] Đã xác nhận database engine và SQL dialect.
- [ ] Đã thu thập host, port, database và schema.
- [ ] Đã kiểm tra network route và firewall.
- [ ] Đã cấu hình SSL/TLS hoặc phương thức bảo mật được phê duyệt.
- [ ] Đã chọn authentication phù hợp.
- [ ] Tài khoản database có quyền tối thiểu.
- [ ] Credentials không nằm trong LookML hoặc Git.
- [ ] Connection test và truy vấn mẫu thành công.
- [ ] Scratch schema đã được chuẩn bị nếu dùng PDT.
- [ ] Đã xác định timezone và các thiết lập cần thiết.

### LookML project

- [ ] Project có phạm vi miền nghiệp vụ và owner rõ.
- [ ] Model file chọn đúng connection.
- [ ] Model name duy nhất trong instance.
- [ ] View files có grain và primary key rõ.
- [ ] Explore chỉ đưa vào các view cần thiết.
- [ ] Join relationship đã được xác minh.
- [ ] Include paths đúng và phân biệt chữ hoa/thường.
- [ ] Không include file không cần thiết.
- [ ] Metric có định nghĩa và description.
- [ ] Logic dùng chung có cơ chế tái sử dụng.
- [ ] Không tạo project riêng cho từng dashboard nếu không có lý do quản trị.

### Kiểm thử và phát hành

- [ ] Development Mode và Git branch hoạt động.
- [ ] LookML validation đạt.
- [ ] Data tests đạt theo chính sách project.
- [ ] Explore query được kiểm tra với dữ liệu nguồn.
- [ ] Tổng hợp và grain được đối soát.
- [ ] Quyền người dùng và access filter được kiểm thử.
- [ ] Reviewer và business owner đã phê duyệt.
- [ ] Có kế hoạch deploy và rollback.
- [ ] Production được kiểm tra sau deploy.
- [ ] Có người phụ trách vận hành và rà soát định kỳ.

## 22. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Google Cloud Looker hiện hành khi cấu hình kết nối và thiết kế project:

1. [Connecting Looker to your database](https://docs.cloud.google.com/looker/docs/connecting-to-your-db) — tạo và cấu hình database connection.
2. [Creating connections tutorial](https://docs.cloud.google.com/looker/docs/creating-connections) — thông tin cần chuẩn bị, network access và quyền database.
3. [Admin settings: Connections](https://docs.cloud.google.com/looker/docs/admin-panel-database-connections) — quản trị connection và scope.
4. [Types of files in a LookML project](https://docs.cloud.google.com/looker/docs/lookml-project-files) — model, view, Explore và các loại file.
5. [Introduction to LookML](https://docs.cloud.google.com/looker/docs/what-is-lookml) — khái niệm project, model, view, Explore và cách Looker sinh SQL.
6. [The include parameter](https://docs.cloud.google.com/looker/docs/reference/param-model-include) — include file trong model và project.
7. [Working with joins in LookML](https://docs.cloud.google.com/looker/docs/working-with-joins) — khai báo join và relationship.
8. [Best practices for LookML](https://docs.cloud.google.com/looker/docs/best-practices/best-practices-lookml-dos-and-donts) — primary key, relationship và khả năng bảo trì.
9. [Development Mode and Production Mode](https://docs.cloud.google.com/looker/docs/dev-mode-prod-mode) — phát triển riêng và phiên bản Production.
10. [Using version control and deploying](https://docs.cloud.google.com/looker/docs/version-control-and-deploying-changes) — Git workflow và deploy.
11. [Setting up and testing a Git connection](https://docs.cloud.google.com/looker/docs/setting-up-git-connection) — kết nối project với Git provider.
12. [LookML data tests](https://docs.cloud.google.com/looker/docs/reference/param-model-test) — kiểm tra logic mô hình trước khi deploy.

**Ghi nhớ:** Database connection trả lời Looker kết nối tới đâu và bằng danh tính nào. LookML project trả lời mô hình nào được quản lý cùng nhau. Model chọn connection và công bố Explore; view định nghĩa dimension và measure; Explore định nghĩa cách người dùng kết hợp dữ liệu. Tổ chức project theo miền nghiệp vụ giúp giữ ownership, metric, quyền và vòng đời phát hành rõ ràng. Trước khi đưa vào Production, hãy kiểm tra connection, grain, primary key, relationship, data tests và quyền truy cập bằng tài khoản thực tế.
