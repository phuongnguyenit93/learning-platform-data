# Chọn bảng gốc của Explore theo câu hỏi và mức chi tiết cần phân tích

> **Chương:** Khám phá dữ liệu trong Looker  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Explore trong Looker và vai trò của view gốc (base view).
- Phân biệt base view của Explore với grain của kết quả truy vấn.
- Chọn view gốc dựa trên câu hỏi kinh doanh và mức chi tiết của dữ liệu.
- Xác định grain và primary key trước khi khai báo join trong LookML.
- Chọn relationship phù hợp: one_to_one, many_to_one, one_to_many hoặc many_to_many.
- Hiểu ảnh hưởng của join type và join path đến các dòng được giữ lại.
- Nhận diện fanout và nguy cơ cộng lặp measure khi nối bảng.
- Sử dụng primary_key và symmetric aggregates đúng điều kiện.
- Thiết kế Explore cho phân tích dòng hàng, đơn hàng và khách hàng.
- Kiểm tra SQL được Looker tạo ra và đối soát kết quả với dữ liệu nguồn.

## 2. Explore và bảng gốc có vai trò gì?

Explore là điểm bắt đầu để người dùng truy vấn dữ liệu trong Looker. Trong LookML, một Explore thường được khai báo trong model file và bắt đầu từ một view. View gốc này được gọi là base view hoặc Explore base view.

Ví dụ:

~~~lookml
explore: order_items {
  label: "Phân tích dòng hàng"
}
~~~

Trong ví dụ, `order_items` là view gốc của Explore. Looker dùng view này làm điểm bắt đầu để xây dựng SQL; các view khác chỉ xuất hiện trong truy vấn khi được join và khi các field liên quan được dùng.

### 2.1. Base view không nhất thiết là tên một bảng vật lý

LookML view có thể ánh xạ trực tiếp đến bảng vật lý:

~~~lookml
view: order_items {
  sql_table_name: analytics.order_items ;;
}
~~~

View cũng có thể dựa trên derived table được định nghĩa trong LookML. Vì vậy, khi nói “bảng gốc của Explore”, cần hiểu chính xác là view gốc mà Explore khai báo, không nhất thiết là một bảng vật lý duy nhất trong database.

Một Explore có thể có base view là `orders`, `order_items`, `customers` hoặc một view tổng hợp tùy câu hỏi nghiệp vụ.

### 2.2. Base view không cố định grain của mọi kết quả

Base view xác định điểm xuất phát và các đường join có sẵn. Grain của kết quả truy vấn còn phụ thuộc vào dimensions, measures và các view được người dùng chọn.

Ví dụ, Explore bắt đầu từ order_items có thể trả về:

- Tổng doanh thu theo Product.
- Số lượng bán theo tháng.
- Doanh thu theo Customer.
- Số dòng hàng theo Store.

Nếu người dùng chọn Product và Month, kết quả có grain Product–Month, dù base view vẫn là order_items.

Do đó, chọn base view là quyết định về chủ đề phân tích và tập bản ghi nền; chọn field trong Explore mới quyết định grain của từng truy vấn cụ thể.

## 3. Xác định grain trước khi chọn base view

Grain mô tả ý nghĩa của một dòng dữ liệu. Đây là bước quan trọng nhất trước khi thiết kế Explore.

Một mô hình bán hàng có thể có các bảng:

| View / bảng | Grain | Khóa dòng |
|---|---|---|
| orders | Một đơn hàng | order_id |
| order_items | Một dòng hàng trong đơn | order_item_id |
| customers | Một khách hàng | customer_id |
| products | Một sản phẩm | product_id |
| returns | Một dòng hàng trả | return_line_id |
| daily_inventory | Một sản phẩm tại một kho trong một ngày | product_id + warehouse_id + snapshot_date |

Các khóa order_id, customer_id hoặc product_id có thể lặp trong bảng chi tiết. Điều đó không có nghĩa dữ liệu bị trùng. Phải kiểm tra khóa tương ứng với grain của từng view.

### 3.1. Vì sao grain quyết định Explore gốc?

Giả sử người dùng hỏi: “Doanh thu theo sản phẩm và tháng là bao nhiêu?”

Nguồn trực tiếp cho câu hỏi này là order_items vì mỗi dòng chứa sản phẩm, số lượng và doanh thu của một dòng hàng. Đây là base view tự nhiên cho phân tích doanh thu sản phẩm.

Nếu người dùng hỏi: “Có bao nhiêu đơn hàng được tạo, hoàn tất hoặc hủy trong tháng?”, orders phù hợp hơn vì mỗi dòng đại diện một đơn hàng và có trạng thái đơn.

Nếu câu hỏi là: “Có bao nhiêu khách hàng trong danh sách, kể cả khách hàng chưa từng mua?”, customers là base view phù hợp hơn. Nếu bắt đầu từ orders, khách hàng chưa có đơn sẽ không xuất hiện trong tập bản ghi nền.

### 3.2. Bảng chi tiết và bảng header không thể thay thế nhau

Một đơn hàng có thể có nhiều dòng hàng:

**orders**

| order_id | customer_id | order_total |
|---|---|---:|
| O100 | C01 | 150 |
| O101 | C02 | 80 |
| O102 | C01 | 200 |

**order_items**

| order_item_id | order_id | product_id | net_sales |
|---|---|---|---:|
| L01 | O100 | P01 | 100 |
| L02 | O100 | P02 | 50 |
| L03 | O101 | P01 | 80 |
| L04 | O102 | P02 | 200 |

Tổng doanh thu theo dòng hàng là 430. Tổng order_total là 430.

Nếu bắt đầu từ order_items, một đơn có hai sản phẩm sẽ có hai dòng. Nếu bắt đầu từ orders, mỗi đơn chỉ có một dòng. Chọn sai grain có thể làm chỉ số cấp đơn hàng bị cộng lặp khi nối xuống cấp dòng hàng.

## 4. Chọn base view theo câu hỏi kinh doanh

Không nên chọn base view chỉ vì bảng đó lớn nhất hoặc có nhiều cột nhất. Hãy xác định thực thể trung tâm, sự kiện cần phân tích và mức chi tiết của chỉ số.

| Câu hỏi kinh doanh | Base view thường phù hợp | Lý do |
|---|---|---|
| Doanh thu theo sản phẩm, cửa hàng, ngày | order_items | Một dòng là một dòng hàng bán |
| Số đơn, trạng thái đơn, thời gian xử lý | orders | Một dòng là một đơn hàng |
| Tỷ lệ khách hàng có mua hàng trong kỳ, bao gồm khách chưa mua | customers | Giữ toàn bộ tập khách hàng làm điểm xuất phát |
| Tồn kho theo sản phẩm, kho, ngày | daily_inventory | Một dòng là một snapshot tồn kho |
| Số lượng và giá trị hàng trả theo sản phẩm | returns | Một dòng là một dòng hàng trả |
| So sánh doanh thu và ngân sách theo tháng, vùng | Cân nhắc Explore riêng cho từng fact hoặc một mô hình aggregate đã chuẩn hóa | Hai fact có grain khác nhau, cần tránh join trực tiếp gây fanout |

### 4.1. Khi cần giữ các thực thể không phát sinh giao dịch

Nếu câu hỏi yêu cầu danh sách tất cả khách hàng, kể cả người chưa có đơn, hãy bắt đầu từ customers và nối orders theo quan hệ một-nhiều.

Với left outer join, khách hàng chưa có đơn vẫn có thể xuất hiện; các trường của orders sẽ null. Nếu bắt đầu từ orders, khách hàng chưa có đơn không thể xuất hiện vì không có dòng order làm điểm xuất phát.

Điều này ảnh hưởng đến các chỉ số như:

- Tổng số khách hàng trong danh mục.
- Số khách hàng có ít nhất một giao dịch.
- Tỷ lệ khách hàng phát sinh giao dịch.
- Số khách hàng không hoạt động trong kỳ.

### 4.2. Khi câu hỏi có nhiều loại sự kiện

Nếu người dùng cần phân tích doanh thu, hàng trả, tồn kho và ngân sách, không nên tự động nối tất cả fact vào một Explore duy nhất.

Các bảng có thể khác grain:

- order_items: một dòng hàng bán.
- returns: một dòng hàng trả.
- daily_inventory: một sản phẩm tại một kho trong một ngày.
- monthly_budget: một vùng, sản phẩm và tháng.

Nên cân nhắc các Explore riêng hoặc một lớp aggregate có grain rõ ràng. Chỉ tạo một Explore nhiều fact khi đường join và phép đo đã được thiết kế, kiểm thử để tránh nhân bản.

## 5. Thiết kế join và relationship trong LookML

Sau khi chọn base view, xác định các view cần truy cập và cách chúng liên kết với base view.

Ví dụ Explore bắt đầu từ order_items:

~~~lookml
explore: order_items {
  label: "Phân tích dòng hàng"

  join: orders {
    type: left_outer
    sql_on: ${order_items.order_id} = ${orders.order_id} ;;
    relationship: many_to_one
  }

  join: products {
    type: left_outer
    sql_on: ${order_items.product_id} = ${products.product_id} ;;
    relationship: many_to_one
  }
}
~~~

Trong ví dụ:

- Một order_item thuộc về một order.
- Nhiều order_items có thể thuộc cùng một order.
- Nhiều order_items có thể tham chiếu cùng một product.
- Từ base view order_items nhìn sang orders hoặc products, relationship là many_to_one.

### 5.1. Ý nghĩa relationship

LookML dùng relationship để mô tả cardinality giữa base view và view được join:

| Relationship | Ý nghĩa khi nhìn từ base view |
|---|---|
| one_to_one | Mỗi dòng ở base khớp tối đa một dòng ở view được join và ngược lại |
| many_to_one | Nhiều dòng base có thể khớp một dòng ở view được join |
| one_to_many | Một dòng base có thể khớp nhiều dòng ở view được join |
| many_to_many | Nhiều dòng ở mỗi phía có thể khớp nhiều dòng phía kia |

Hãy khai báo relationship theo dữ liệu thực tế. Không khai báo many_to_one chỉ vì mong muốn join không làm tăng số dòng.

### 5.2. Đảo chiều Explore làm thay đổi relationship

Nếu Explore bắt đầu từ orders và nối order_items:

~~~lookml
explore: orders {
  label: "Phân tích đơn hàng"

  join: order_items {
    type: left_outer
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }
}
~~~

Từ orders nhìn sang order_items là one_to_many: một đơn có thể có nhiều dòng hàng.

Cùng hai view orders và order_items nhưng relationship được khai báo theo hướng của Explore. Khi đổi base view, phải đánh giá lại relationship, join path và các measure bị ảnh hưởng.

### 5.3. Chọn join type

| Join type | Hành vi |
|---|---|
| left_outer | Giữ tất cả dòng của base view; trường phía được join là null nếu không khớp |
| inner | Chỉ giữ dòng có bản ghi khớp ở cả hai phía |
| full_outer | Giữ dòng khớp và không khớp từ cả hai phía |
| cross | Tạo tổ hợp dòng giữa hai phía; thường cần lý do đặc biệt và kiểm soát số dòng |

Ví dụ, nếu Explore bắt đầu từ customers và dùng left_outer join sang orders, khách hàng chưa có đơn vẫn có thể xuất hiện. Nếu dùng inner join, những khách hàng không có đơn sẽ bị loại.

Join type quyết định việc giữ hoặc loại bản ghi; relationship mô tả số lượng bản ghi có thể khớp. Hai thuộc tính này có vai trò khác nhau.

### 5.4. Điều kiện join phải phản ánh khóa nghiệp vụ

Ví dụ:

~~~lookml
sql_on: ${order_items.order_id} = ${orders.order_id} ;;
~~~

Nếu mã sản phẩm chỉ duy nhất trong từng công ty, chỉ nối Product ID có thể ghép nhầm sản phẩm. Khi đó điều kiện cần bao gồm cả Company ID:

~~~lookml
sql_on:
  ${order_items.company_id} = ${products.company_id}
  AND ${order_items.product_id} = ${products.product_id} ;;
~~~

Không nối bằng tên hiển thị nếu có khóa ổn định. Kiểm tra kiểu dữ liệu, null, khoảng trắng, quy tắc viết hoa/thường và tính duy nhất của khóa.

## 6. Primary key và bảo vệ measure khỏi fanout

Fanout xảy ra khi một dòng ở phía này khớp với nhiều dòng ở phía kia, làm tăng số dòng của kết quả join. Nếu measure được cộng trên kết quả đã nhân dòng mà không được xử lý đúng, tổng có thể tăng sai.

### 6.1. Ví dụ order_total bị cộng lặp

Nếu bắt đầu từ orders và nối order_items theo order_id, O100 có hai dòng hàng. Sau join, order_total = 150 có thể xuất hiện hai lần:

| order_id | order_total | order_item_id | net_sales |
|---|---:|---|---:|
| O100 | 150 | L01 | 100 |
| O100 | 150 | L02 | 50 |
| O101 | 80 | L03 | 80 |
| O102 | 200 | L04 | 200 |

Nếu cộng trực tiếp cột order_total trên bảng join, kết quả thô là:

150 + 150 + 80 + 200 = 580.

Tổng order_total đúng từ bảng orders là 150 + 80 + 200 = 430. Fanout đã làm giá trị đơn hàng O100 bị lặp.

### 6.2. Khai báo primary key trong từng view

Trong view orders:

~~~lookml
dimension: order_id {
  primary_key: yes
  type: string
  sql: ${TABLE}.order_id ;;
}
~~~

Trong view order_items:

~~~lookml
dimension: order_item_id {
  primary_key: yes
  type: string
  sql: ${TABLE}.order_item_id ;;
}
~~~

Primary key phải duy nhất và không null ở grain của view. Nếu khóa không đáp ứng điều kiện này, Looker không thể nhận diện đúng từng thực thể để xử lý measure an toàn.

Nếu khóa nghiệp vụ là tổ hợp nhiều cột, hãy tạo một khóa dòng ổn định, duy nhất ở tầng dữ liệu hoặc một dimension khóa tổng hợp có quy tắc nhất quán.

### 6.3. Symmetric aggregates

Looker có thể sử dụng symmetric aggregates để bảo vệ các phép tổng hợp khỏi một số trường hợp fanout khi dialect cơ sở dữ liệu hỗ trợ và LookML khai báo khóa, relationship chính xác.

Cơ chế này giúp Looker nhận diện các thực thể duy nhất khi tổng hợp measure. Tuy nhiên, nó không thay thế việc:

- Chọn đúng base view.
- Khai báo primary key duy nhất cho từng view.
- Khai báo relationship đúng.
- Viết đúng điều kiện join.
- Kiểm tra kết quả và SQL sinh ra.

Nếu dialect không hỗ trợ symmetric aggregates, primary key bị khai báo sai hoặc relationship không đúng, measure vẫn có thể sai. Không giả định Looker luôn tự sửa mọi fanout.

### 6.4. Kiểm tra measure trước và sau join

Với ví dụ:

- Tổng order_total từ orders = 430.
- Tổng net_sales từ order_items = 430.
- Join orders → order_items tạo bốn dòng.
- Tổng order_total trên bảng join thô = 580.

Sau khi cấu hình primary key và relationship đúng, kiểm tra measure trong Explore. Nếu Looker dùng symmetric aggregates phù hợp, measure cấp order có thể được tính đúng dù Explore có join xuống order_items. Vẫn phải kiểm tra SQL và đối soát bằng số liệu nguồn.

## 7. Thiết kế Explore cho từng góc nhìn

### 7.1. Explore doanh thu theo dòng hàng

Base view: order_items.

Phù hợp cho:

- Doanh thu theo Product, Category, Store.
- Số lượng bán theo ngày/tháng.
- Giá trị trung bình mỗi dòng hàng.
- Phân tích giảm giá theo sản phẩm.

Các join thường gặp:

- products: many_to_one.
- orders: many_to_one.
- stores: many_to_one.
- customers: many_to_one nếu mỗi order_item truy ngược đến đúng một customer qua order.

Ví dụ measure:

~~~lookml
measure: total_net_sales {
  type: sum
  sql: ${net_sales} ;;
}

measure: units_sold {
  type: sum
  sql: ${quantity} ;;
}

measure: order_count {
  type: count_distinct
  sql: ${order_id} ;;
}
~~~

Order count nên là distinct count của order_id vì một đơn có thể có nhiều dòng hàng.

### 7.2. Explore quản lý đơn hàng

Base view: orders.

Phù hợp cho:

- Số đơn hàng.
- Tổng giá trị đơn.
- Đơn theo trạng thái.
- Thời gian từ tạo đến hoàn tất.
- Tỷ lệ hủy hoặc giao trễ.

Có thể join order_items theo one_to_many để phân tích chi tiết sản phẩm. Khi làm vậy, kiểm tra order-level measures và symmetric aggregates.

### 7.3. Explore khách hàng

Base view: customers.

Phù hợp cho:

- Tổng số khách hàng trong danh mục.
- Khách hàng có và không có giao dịch.
- Phân nhóm khách hàng.
- Tần suất mua và ngày mua gần nhất.
- Tỷ lệ chuyển đổi khách hàng thành người mua.

Có thể join orders theo one_to_many. Nếu chỉ quan tâm khách hàng có phát sinh giao dịch, một Explore bắt đầu từ orders hoặc order_items có thể đơn giản hơn. Nếu cần giữ cả khách chưa mua, customers làm base view phù hợp hơn.

### 7.4. Explore tồn kho

Base view: daily_inventory.

Grain cần được xác định là một sản phẩm tại một kho trong một ngày snapshot. Không cộng số tồn kho qua nhiều ngày như thể đó là các giao dịch phát sinh; thường cần chọn ngày snapshot phù hợp hoặc tính chỉ số tồn cuối kỳ.

Nếu join products và warehouses, mỗi dòng inventory thường liên kết đến một sản phẩm và một kho. Khai báo relationship many_to_one từ daily_inventory đến từng dimension.

## 8. Tránh nối nhiều fact trực tiếp trong một Explore

Giả sử có:

- order_items: nhiều dòng bán cho một order.
- returns: nhiều dòng trả cho một order.
- daily_inventory: nhiều snapshot cho một product.
- monthly_budget: một dòng theo Region–Product–Month.

Nếu join tất cả chỉ theo order, product hoặc month, một dòng bán có thể khớp nhiều dòng trả, nhiều snapshot và nhiều bản ghi ngân sách. Kết quả có thể tạo tổ hợp dòng rất lớn, làm tổng measure sai và truy vấn chậm.

### 8.1. Dùng dimension dùng chung hoặc aggregate

Một thiết kế an toàn hơn có thể là:

- Explore Sales dựa trên order_items.
- Explore Returns dựa trên returns.
- Explore Inventory dựa trên daily_inventory.
- Explore Budget dựa trên monthly_budget.

Các Explore cùng dùng khóa dimension chuẩn như Product, Region và Date. Khi cần báo cáo so sánh, có thể tạo một bảng aggregate ở grain chung đã được thống nhất, ví dụ Region–Product–Month.

### 8.2. Bridge table cho quan hệ nhiều-nhiều

Nếu một nhân viên phụ trách nhiều khách hàng và một khách hàng có nhiều nhân viên phụ trách, cần bridge table có grain một dòng cho mỗi cặp Employee–Customer.

Không join trực tiếp hai fact chỉ vì chúng có cùng Customer ID. Nếu cần phân bổ doanh thu cho nhân viên, phải có quy tắc allocation; nếu không, tổng doanh thu có thể bị tính nhiều lần cho mỗi nhân viên.

### 8.3. Khi nào cần Explore riêng?

Nên tách Explore khi:

- Các nhóm người dùng có câu hỏi và grain khác nhau.
- Hai fact không có quan hệ nghiệp vụ trực tiếp.
- Join tạo fanout khó kiểm soát.
- Một Explore có quá nhiều đường join gây khó chọn field.
- Hiệu năng giảm vì mỗi truy vấn có quá nhiều join tiềm năng.
- Cần giới hạn quyền truy cập hoặc định nghĩa metric khác nhau theo chủ đề.

Explore rõ chủ đề giúp người dùng chọn đúng field và giảm khả năng tạo truy vấn sai.

## 9. Quy trình chọn và kiểm tra base view

Trước khi tạo hoặc thay đổi Explore, thực hiện theo trình tự:

1. Viết câu hỏi kinh doanh thành một câu cụ thể.
2. Xác định thực thể hoặc sự kiện trung tâm: đơn hàng, dòng hàng, khách hàng, tồn kho hay hàng trả.
3. Xác định grain của mỗi dòng trong bảng dự kiến làm base view.
4. Xác định khóa chính và kiểm tra tính duy nhất, không null.
5. Liệt kê các dimensions và measures cần có trong Explore.
6. Xác định bảng liên quan và khóa join.
7. Xác định cardinality từ base view sang từng joined view.
8. Chọn join type theo yêu cầu giữ bản ghi.
9. Khai báo relationship và primary key rõ ràng trong LookML.
10. Kiểm tra fanout và symmetric aggregates nếu có join một-nhiều.
11. Mở Explore, chạy truy vấn với một số field đại diện.
12. Mở tab SQL để kiểm tra FROM, JOIN, điều kiện ON, GROUP BY và phép tổng hợp.
13. Đối soát số dòng, distinct key và measure với nguồn dữ liệu.
14. Chỉ phát hành khi kết quả đúng ở cả grain chi tiết và grain tổng hợp.

### 9.1. Kiểm tra trong Explore UI

Trong giao diện Explore:

- Chọn một dimension đại diện cho khóa của base view.
- Chọn một measure cơ bản.
- Chạy truy vấn để xác nhận tổng và số dòng.
- Thêm một joined dimension.
- Thêm measure từ joined view.
- So sánh kết quả trước và sau khi thêm field.
- Kiểm tra các dòng không có bản ghi khớp nếu dùng left_outer.
- Xem SQL để xác nhận Looker tạo join đúng như LookML.

Nếu chỉ chạy một truy vấn có một measure và một dimension, có thể chưa phát hiện fanout. Cần thử các tổ hợp field có khả năng làm tăng grain.

### 9.2. Kiểm tra SQL sinh ra

Tab SQL giúp kiểm tra:

- Bảng/view nào được dùng làm FROM.
- Những JOIN nào thực sự xuất hiện.
- Join condition có đủ khóa hay không.
- Join type có đúng ý định hay không.
- GROUP BY có đúng grain truy vấn hay không.
- Looker có sử dụng symmetric aggregate hoặc biểu thức xử lý measure phù hợp hay không.

SQL sinh ra là bằng chứng quan trọng để giải thích vì sao một truy vấn trả về kết quả khác mong đợi.

## 10. Hiệu năng và trải nghiệm người dùng

### 10.1. Giữ Explore tập trung vào một chủ đề

Một Explore tốt nên có chủ đề rõ ràng, tên field dễ hiểu và số lượng join cần thiết. Tránh đưa mọi bảng trong warehouse vào một Explore chỉ vì có thể nối được.

### 10.2. Tránh join không cần thiết

Looker thường chỉ đưa join vào SQL khi field của view liên quan được sử dụng, nhưng cấu trúc Explore phức tạp vẫn làm người dùng khó chọn field và tăng nguy cơ tạo truy vấn tốn kém.

Dùng join cần thiết, đặt label và group label dễ hiểu, ẩn các field kỹ thuật không dành cho người dùng cuối bằng metadata LookML phù hợp.

### 10.3. Dùng derived table hoặc aggregate table có chủ đích

Nếu truy vấn thường xuyên tổng hợp dữ liệu lớn ở một grain cố định, cân nhắc derived table hoặc aggregate table. Phải ghi rõ grain, thời điểm refresh và các dimension/measure được hỗ trợ.

Không dùng aggregate table quá thô nếu báo cáo cần drill xuống Product, Customer hoặc Order. Khi thông tin chi tiết đã bị loại khỏi bảng tổng hợp, Looker không thể khôi phục từ số tổng.

## 11. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Tổng doanh thu tăng sau khi thêm field từ bảng khác | Fanout do join một-nhiều | Kiểm tra relationship, primary key và symmetric aggregates |
| Số đơn hàng cao hơn thực tế trong Explore order_items | Đếm dòng thay vì distinct order_id | Dùng count_distinct theo order_id |
| Khách chưa từng mua biến mất | Explore bắt đầu từ orders hoặc dùng inner join | Bắt đầu từ customers và dùng left_outer nếu cần giữ khách chưa mua |
| Đơn hàng bị lặp khi xem theo sản phẩm | View đang ở grain order_item | Phân biệt order-level với line-level measure |
| order_total bị cộng lặp | Join orders → order_items nhưng PK/relationship sai hoặc không có bảo vệ fanout | Kiểm tra primary_key, relationship và SQL |
| Một số dòng không xuất hiện | Inner join hoặc khóa join không khớp | Kiểm tra join type, null và khóa orphan |
| Measure trả NULL ở view joined | Không có dòng khớp hoặc biểu thức SQL xử lý null | Kiểm tra join condition và dữ liệu nguồn |
| Khai báo many_to_one nhưng khóa phía joined bị trùng | Cardinality khai báo sai | Kiểm tra tính duy nhất; sửa dữ liệu hoặc relationship |
| Query chậm sau khi thêm nhiều join | Join path phức tạp hoặc scan dữ liệu lớn | Kiểm tra SQL, loại field không cần và cân nhắc aggregate |
| Hai fact bị nhân tổ hợp dòng | Join nhiều fact ở grain khác nhau | Tách Explore hoặc tạo aggregate/bridge đúng grain |
| SQL dùng bảng gốc không phù hợp | Chọn base view chưa theo câu hỏi | Xác định lại thực thể trung tâm và grain |
| Explore có quá nhiều field gây khó dùng | View và join không được tổ chức theo chủ đề | Tách Explore, group field và ẩn field kỹ thuật |

### 11.1. Quy trình khoanh vùng

1. Chạy truy vấn chỉ dùng field từ base view.
2. Ghi lại số dòng, distinct primary key và tổng measure.
3. Thêm từng joined view một.
4. Sau mỗi join, kiểm tra số dòng và measure có thay đổi bất thường không.
5. Kiểm tra relationship và primary key ở cả hai view.
6. Mở SQL và xem điều kiện join thực tế.
7. Thử một bản ghi có nhiều dòng khớp để xác nhận fanout.
8. Đối soát với truy vấn SQL độc lập hoặc số tổng từ nguồn.
9. Chỉ thay đổi một join hoặc relationship mỗi lần.

## 12. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ cần xây dựng ba Explore phục vụ nhóm BI: phân tích doanh thu theo sản phẩm, quản lý đơn hàng và phân tích độ phủ khách hàng.

### 12.1. Dữ liệu đầu vào

**orders** — một dòng cho mỗi đơn hàng:

| order_id | customer_id | order_total |
|---|---|---:|
| O100 | C01 | 150 |
| O101 | C02 | 80 |
| O102 | C01 | 200 |

**order_items** — một dòng cho mỗi dòng hàng:

| order_item_id | order_id | product_id | net_sales |
|---|---|---|---:|
| L01 | O100 | P01 | 100 |
| L02 | O100 | P02 | 50 |
| L03 | O101 | P01 | 80 |
| L04 | O102 | P02 | 200 |

**customers** — một dòng cho mỗi khách hàng:

| customer_id | customer_name |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |

Khách hàng C03 chưa có đơn hàng. Tổng order_total = 430 và tổng net_sales = 430.

### 12.2. Yêu cầu thực hành

1. Xác định grain và primary key của ba view.
2. Chọn base view cho câu hỏi doanh thu theo sản phẩm.
3. Chọn base view cho câu hỏi số đơn theo trạng thái.
4. Chọn base view để giữ cả khách hàng chưa có giao dịch.
5. Viết Explore order_items join orders và products với relationship phù hợp.
6. Viết Explore orders join order_items với relationship phù hợp.
7. Viết Explore customers join orders bằng left_outer.
8. Xác định trường hợp nào cần count_distinct order_id.
9. Tính số dòng sau khi join orders với order_items.
10. So sánh tổng order_total trước và sau join.
11. Khai báo primary_key trong từng view.
12. Giải thích vai trò của symmetric aggregates và điều kiện cần để dùng đúng.
13. Mở SQL của Explore và kiểm tra FROM, JOIN, ON, GROUP BY.
14. Đề xuất cách tách Explore nếu cần phân tích đồng thời sales, returns và inventory.

### 12.3. Kết quả tự đối chiếu

- orders: 3 dòng, 3 order_id duy nhất.
- order_items: 4 dòng, 4 order_item_id duy nhất.
- customers: 3 dòng, trong đó C03 chưa có đơn.
- Explore doanh thu theo sản phẩm nên bắt đầu từ order_items.
- Explore quản lý đơn hàng nên bắt đầu từ orders.
- Explore độ phủ khách hàng nên bắt đầu từ customers và dùng left_outer join sang orders nếu muốn giữ C03.
- Join orders với order_items tạo 4 dòng vì O100 có hai dòng hàng.
- Tổng order_total đúng ở bảng orders = 430.
- Nếu cộng cột order_total thô sau join, kết quả là 580 do O100 bị lặp.
- Tổng net_sales từ order_items = 430.
- Order count trong Explore order_items cần đếm distinct order_id, không đếm số dòng hàng.

Bài tập đạt yêu cầu khi người học giải thích được vì sao ba Explore có base view khác nhau dù cùng dùng chung dữ liệu bán hàng.

## 13. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Chọn base view order_items | Grain là một dòng hàng |
| **AC-02** | Chọn base view orders | Grain là một đơn hàng |
| **AC-03** | Chọn base view customers | Grain là một khách hàng |
| **AC-04** | Khai báo primary key order_item_id | Duy nhất và không null |
| **AC-05** | Khai báo primary key order_id | Duy nhất và không null |
| **AC-06** | Khai báo primary key customer_id | Duy nhất và không null |
| **AC-07** | Explore order_items join orders | relationship many_to_one |
| **AC-08** | Explore orders join order_items | relationship one_to_many |
| **AC-09** | Explore customers join orders | relationship one_to_many |
| **AC-10** | customers left_outer join orders | Giữ khách hàng C03 chưa có đơn |
| **AC-11** | customers inner join orders | Khách hàng không có đơn bị loại |
| **AC-12** | Join orders với order_items | Có 4 dòng kết quả |
| **AC-13** | Tổng order_total từ orders | 430 |
| **AC-14** | Tổng order_total thô sau join | Phát hiện 580 do fanout |
| **AC-15** | Tổng net_sales từ order_items | 430 |
| **AC-16** | Order count từ order_items | Đếm distinct order_id = 3 |
| **AC-17** | relationship many_to_one nhưng khóa joined trùng | Phát hiện cardinality sai |
| **AC-18** | Điều kiện join thiếu Company ID | Phát hiện nguy cơ ghép nhầm khóa |
| **AC-19** | Primary key bị null hoặc duplicate | Không đạt điều kiện nhận diện thực thể |
| **AC-20** | Symmetric aggregates được dùng | Measure được đối soát với bảng nguồn |
| **AC-21** | Dialect không hỗ trợ symmetric aggregates | Có phương án thiết kế/aggregate khác |
| **AC-22** | Thêm joined field vào Explore | Kiểm tra lại grain và measure |
| **AC-23** | SQL tab | FROM, JOIN, ON và GROUP BY đúng |
| **AC-24** | Explore có nhiều fact khác grain | Không tạo fanout ngoài ý muốn |
| **AC-25** | Explore khách hàng không giao dịch | C03 vẫn xuất hiện trong truy vấn phù hợp |
| **AC-26** | Aggregate table được dùng | Grain và phạm vi drill được ghi rõ |
| **AC-27** | Thêm filter trạng thái đơn | Không làm sai chỉ số ở grain khác |
| **AC-28** | Thay đổi base view | Relationship và join path được đánh giá lại |
| **AC-29** | Query có nhiều join | Hiệu năng đáp ứng yêu cầu |
| **AC-30** | Đối soát tổng nguồn và Explore | Các measure khớp định nghĩa và grain |

Mỗi ca kiểm thử lưu LookML version, Explore, base view, field được chọn, relationship, join type, primary key, SQL sinh ra, kết quả mong đợi, kết quả thực tế và PASS/FAIL.

## 14. Checklist trước khi phát hành và ghi nhớ

### 14.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business question** | Câu hỏi phân tích được mô tả cụ thể |
| **Base view** | Phù hợp thực thể hoặc sự kiện trung tâm |
| **Grain** | Ý nghĩa một dòng của view được ghi rõ |
| **Primary key** | Duy nhất, không null, đúng grain |
| **Join keys** | Đủ khóa nghiệp vụ, kiểu dữ liệu tương thích |
| **Relationship** | Khai báo đúng cardinality từ base view |
| **Join type** | Giữ hoặc loại dòng theo yêu cầu |
| **Fanout** | Đã kiểm tra số dòng và measure trước/sau join |
| **Symmetric aggregates** | Chỉ dựa vào khi dialect, primary key và relationship hỗ trợ |
| **Measures** | Phép tổng hợp đúng grain và không cộng lặp |
| **Multiple facts** | Có Explore riêng hoặc aggregate/bridge được thiết kế rõ |
| **SQL validation** | SQL sinh ra đúng FROM, JOIN, ON, GROUP BY |
| **Performance** | Truy vấn đáp ứng yêu cầu sử dụng |
| **User experience** | Explore có chủ đề và field dễ hiểu |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 14.2. Ghi nhớ

Base view của Explore là điểm xuất phát để Looker xây dựng truy vấn, nhưng không cố định grain của mọi kết quả. Grain truy vấn còn phụ thuộc dimensions, measures và các view được chọn.

Hãy chọn base view theo câu hỏi kinh doanh: order_items cho doanh thu theo dòng hàng, orders cho chỉ số cấp đơn, customers cho độ phủ khách hàng kể cả người chưa mua. Xác định grain và primary key trước khi khai báo join; relationship phải phản ánh cardinality thực tế từ base view sang view được join.

Join một-nhiều có thể gây fanout và làm measure bị cộng lặp. Primary key chính xác, relationship đúng và symmetric aggregates khi được hỗ trợ giúp Looker xử lý nhiều trường hợp fanout, nhưng không thay thế việc kiểm tra SQL và đối soát số liệu. Với nhiều fact khác grain, hãy cân nhắc Explore riêng hoặc aggregate có grain được định nghĩa rõ.

**Chỉ phát hành Explore khi base view trả lời đúng câu hỏi, grain được hiểu rõ và các measure vẫn chính xác sau những join cần thiết.**