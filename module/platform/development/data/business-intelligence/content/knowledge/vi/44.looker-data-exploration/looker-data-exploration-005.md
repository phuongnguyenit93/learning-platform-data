# Đọc SQL do Explore tạo ra khi chọn thêm một trường hoặc bộ lọc

> **Chương:** Khám phá dữ liệu trong Looker  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Trong Looker, người phân tích chọn dimension, measure, bộ lọc và cách sắp xếp trong Explore. Looker chuyển những lựa chọn này thành SQL dựa trên mô hình LookML rồi gửi truy vấn tới database. Khi thêm một trường hoặc bộ lọc, câu SQL có thể thay đổi ở SELECT, FROM, JOIN, WHERE, GROUP BY, HAVING, ORDER BY hoặc LIMIT.

Đọc được SQL sinh ra giúp người làm BI trả lời ba câu hỏi: Looker đang truy vấn bảng nào, dữ liệu đang được nhóm ở cấp nào và vì sao kết quả thay đổi sau một thao tác. Bài này dùng mô hình đơn hàng để theo dõi SQL qua từng bước, từ truy vấn đếm đơn cơ bản đến khi thêm khu vực, tháng, trạng thái và chi tiết dòng hàng.

*Phạm vi bài học là Looker (nền tảng BI dùng LookML và Explore), không phải Looker Studio.*

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mở SQL do một Explore tạo ra.
2. Giải thích mối quan hệ giữa model, Explore, view và trường LookML.
3. Đọc các thành phần SELECT, FROM, JOIN, WHERE, GROUP BY, HAVING, ORDER BY và LIMIT.
4. Nhận biết SQL thay đổi thế nào khi thêm dimension.
5. Nhận biết SQL thay đổi thế nào khi thêm filter trên dimension hoặc measure.
6. Hiểu vì sao một JOIN chỉ xuất hiện khi truy vấn cần trường từ view được nối.
7. Phân biệt số dòng kết quả với grain của dữ liệu sau GROUP BY.
8. Nhận diện rủi ro fanout khi nối bảng có nhiều dòng cho một đơn hàng.
9. Dùng SQL Runner hoặc Explain in SQL Runner để kiểm tra và chẩn đoán truy vấn.
10. Đối chiếu SQL và kết quả truy vấn với định nghĩa KPI trong mô hình BI.

## 2. Mô hình dữ liệu dùng trong ví dụ

Một cửa hàng trực tuyến có ba bảng:

**orders** — một dòng cho một đơn hàng.

| id | user_id | created_at | status | order_total (nghìn VND) |
|---|---|---|---|---:|
| 1001 | U01 | 2026-01-05 | paid | 100 |
| 1002 | U02 | 2026-01-11 | paid | 80 |
| 1003 | U01 | 2026-02-03 | pending | 200 |
| 1004 | U03 | 2026-02-18 | paid | 150 |
| 1005 | U02 | 2026-03-02 | paid | 90 |
| 1006 | U03 | 2026-03-20 | cancelled | 60 |

**users** — một dòng cho một người dùng.

| id | region |
|---|---|
| U01 | North |
| U02 | South |
| U03 | North |

**order_items** — một dòng cho một dòng hàng trong đơn.

| id | order_id | product | line_sales (nghìn VND) |
|---|---|---|---:|
| I001 | 1001 | A | 60 |
| I002 | 1001 | B | 40 |
| I003 | 1002 | A | 80 |
| I004 | 1003 | A | 120 |
| I005 | 1003 | B | 80 |
| I006 | 1004 | C | 150 |
| I007 | 1005 | B | 90 |
| I008 | 1006 | C | 60 |

Grain của từng bảng:

| Bảng | Grain | Khóa chính |
|---|---|---|
| orders | Một đơn hàng | orders.id |
| users | Một người dùng | users.id |
| order_items | Một dòng hàng | order_items.id |

Quan hệ:

- Một user có thể có nhiều orders: từ orders sang users là many-to-one.
- Một order có thể có nhiều order_items: từ orders sang order_items là one-to-many.

Tổng kiểm tra độc lập:

- Tổng số đơn = 6.
- North có 4 đơn, tổng order_total = 510.
- South có 2 đơn, tổng order_total = 170.
- Tổng order_total toàn bộ = 680.
- Tổng line_sales toàn bộ = 680.
- Có 8 dòng order_items.

Đây là số chuẩn để kiểm tra kết quả Explore. Đơn vị tiền trong toàn bài là nghìn VND.

## 3. LookML quyết định cách Explore tạo SQL

Looker không tự đoán quan hệ giữa các bảng chỉ từ tên trường. Mô hình LookML định nghĩa:

- Model: chọn database connection và tập Explore có thể truy cập.
- Explore: xác định view gốc và các view có thể nối vào truy vấn.
- View: định nghĩa dimension, measure, khóa chính và biểu thức SQL cho trường.
- Join: định nghĩa bảng được nối, kiểu nối, điều kiện ON và cardinality.

Ví dụ rút gọn cho quan hệ trong bài:

~~~lookml
explore: orders {
  join: users {
    type: left_outer
    relationship: many_to_one
    sql_on: ${orders.user_id} = ${users.id} ;;
  }

  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.id} = ${order_items.order_id} ;;
  }
}
~~~

Các view liên quan cần định nghĩa primary key đúng và duy nhất. Ví dụ:

~~~lookml
dimension: id {
  primary_key: yes
  type: number
  sql: ${TABLE}.id ;;
}
~~~

Đoạn LookML trên mô tả quan hệ, không phải SQL hoàn chỉnh mà Explore sẽ chạy. SQL cuối cùng còn phụ thuộc trường được chọn, filter, sort, limit, LookML khác và dialect của database.

## 4. Mở SQL do Explore tạo ra

Trong Looker:

1. Mở đúng model và Explore, ví dụ **Orders**.
2. Chọn một hoặc nhiều trường trong field picker.
3. Thêm filter hoặc sort nếu cần.
4. Chọn **Run** để chạy truy vấn.
5. Mở Data pane và chọn **SQL Query** để xem câu SQL được tạo cho kết quả Explore.
6. Trong giao diện classic, khu vực này có thể được hiển thị dưới tên tab **SQL** trong Data section.
7. Nếu cần kiểm tra sâu hơn, chọn **Open in SQL Runner** hoặc **Explain in SQL Runner** ở cuối vùng SQL, tùy quyền và giao diện hiện có.

SQL Query hiển thị câu lệnh Looker gửi tới database để lấy kết quả Explore. Câu SQL có thể khác ví dụ trong tài liệu vì Looker tạo cú pháp phù hợp với dialect như BigQuery, Snowflake, PostgreSQL, Redshift hoặc MySQL.

Nếu không thấy nút SQL Query hoặc tùy chọn SQL Runner, khả năng tài khoản không có quyền cần thiết hoặc giao diện/site đang dùng bố cục khác. Hãy nhờ Looker admin kiểm tra quyền thay vì suy luận rằng Explore không tạo SQL.

## 5. Cấu trúc thường gặp của SQL do Looker tạo

Một truy vấn Explore thường có cấu trúc khái quát:

~~~sql
SELECT
  <dimension_1>,
  <dimension_2>,
  <measure_1>
FROM <explore_base_table>
LEFT JOIN <joined_view> ON <join_condition>
WHERE <dimension_filter>
GROUP BY <dimension_1>, <dimension_2>
HAVING <measure_filter>
ORDER BY <sort_expression>
LIMIT <row_limit>;
~~~

Không phải truy vấn nào cũng có đủ các mệnh đề này. Nếu không có view nối, sẽ không có JOIN. Nếu không có filter, WHERE có thể không xuất hiện. Nếu không lọc measure, HAVING thường không cần. Nếu truy vấn chỉ trả về một measure tổng hợp mà không có dimension, GROUP BY có thể không cần.

| Thành phần | Vai trò | Điều khiển bởi |
|---|---|---|
| SELECT | Trường và measure cần trả về | Fields được chọn trong Explore |
| FROM | View gốc của Explore | Explore trong LookML |
| JOIN ... ON | Bổ sung view liên quan | Join definitions trong LookML |
| WHERE | Lọc dòng trước khi nhóm/tổng hợp | Filter trên dimension và điều kiện bắt buộc từ LookML |
| GROUP BY | Xác định cấp độ nhóm | Các dimension trong truy vấn |
| HAVING | Lọc kết quả sau tổng hợp | Filter trên measure |
| ORDER BY | Sắp xếp kết quả | Sort của Explore và cấu hình model |
| LIMIT | Giới hạn số dòng trả về | Limit của truy vấn hoặc giao diện |

Một số dialect cho phép GROUP BY theo số thứ tự cột, ví dụ GROUP BY 1, 2. Vì vậy, hãy đọc SELECT trước để hiểu các số trong GROUP BY đang tham chiếu dimension nào.

## 6. Truy vấn ban đầu: chỉ chọn số đơn hàng

Trong Orders Explore, chọn measure **Orders Count** rồi Run.

SQL rút gọn có thể có dạng:

~~~sql
SELECT
  COUNT(DISTINCT orders.id) AS orders_count
FROM orders
LIMIT 500;
~~~

Kết quả kỳ vọng là 6 đơn hàng.

Một số model/dialect có thể sinh COUNT(*) khi không có join và khóa dòng đã được xác định phù hợp. Looker có thể thêm DISTINCT, alias hoặc biểu thức hỗ trợ tùy cấu hình. Điều cần xác nhận là measure đang đếm đúng grain đơn hàng, không phải đếm số dòng của một bảng chi tiết khác.

Trong truy vấn này:

- FROM là orders vì Orders là Explore gốc.
- SELECT chỉ có measure Orders Count.
- Không có dimension nên không cần GROUP BY.
- Không có JOIN vì chưa chọn trường nào từ users hoặc order_items.

## 7. Thêm dimension Region: SELECT, JOIN và GROUP BY thay đổi

Tiếp theo, giữ Orders Count và thêm dimension **Users Region**.

SQL rút gọn:

~~~sql
SELECT
  users.region AS users_region,
  COUNT(DISTINCT orders.id) AS orders_count
FROM orders
LEFT JOIN users
  ON orders.user_id = users.id
GROUP BY 1
ORDER BY 2 DESC
LIMIT 500;
~~~

Kết quả:

| Region | Orders Count |
|---|---:|
| North | 4 |
| South | 2 |

So với truy vấn ban đầu:

1. SELECT thêm users.region.
2. JOIN users xuất hiện vì truy vấn cần dimension từ view users.
3. GROUP BY xuất hiện để đếm đơn theo từng Region.
4. ORDER BY có thể sắp xếp theo measure giảm dần nếu đó là sort được chọn hoặc cấu hình mặc định.

Điểm quan trọng: thêm dimension làm thay đổi grain kết quả. Truy vấn ban đầu trả về một dòng tổng; truy vấn mới trả về một dòng cho mỗi Region.

Looker chỉ thêm JOIN khi trường từ view đó cần cho truy vấn, chẳng hạn được chọn trong field list hoặc dùng trong filter. Không phải cứ một join được khai báo trong LookML thì mọi truy vấn Explore đều nối bảng đó.

## 8. Thêm dimension tháng: GROUP BY chi tiết hơn

Giữ Users Region và Orders Count, sau đó thêm **Orders Created Month**.

SQL rút gọn:

~~~sql
SELECT
  DATE_TRUNC('month', orders.created_at) AS orders_created_month,
  users.region AS users_region,
  COUNT(DISTINCT orders.id) AS orders_count
FROM orders
LEFT JOIN users
  ON orders.user_id = users.id
GROUP BY 1, 2
ORDER BY 1, 2
LIMIT 500;
~~~

Kết quả:

| Month | Region | Orders Count |
|---|---|---:|
| Jan 2026 | North | 1 |
| Jan 2026 | South | 1 |
| Feb 2026 | North | 2 |
| Mar 2026 | North | 1 |
| Mar 2026 | South | 1 |

Các điểm thay đổi:

- SELECT thêm biểu thức tháng.
- GROUP BY thêm dimension tháng.
- Số dòng kết quả tăng vì dữ liệu được chia nhỏ theo cả tháng và khu vực.
- JOIN users vẫn cần vì Region vẫn được chọn.

`DATE_TRUNC` chỉ là ví dụ minh họa. Looker dùng biểu thức thời gian tương ứng với dialect của database; có thể xuất hiện `DATE`, `TIMESTAMP_TRUNC`, `CONVERT_TZ`, `CAST` hoặc biểu thức khác. Hãy xem tên timeframe trong LookML và SQL thực tế thay vì chờ một cú pháp cố định.

## 9. Thêm filter trên dimension: WHERE thay đổi

Giữ Orders Count và Users Region, thêm filter:

`Orders Status is equal to paid`

SQL rút gọn:

~~~sql
SELECT
  users.region AS users_region,
  COUNT(DISTINCT orders.id) AS orders_count
FROM orders
LEFT JOIN users
  ON orders.user_id = users.id
WHERE orders.status = 'paid'
GROUP BY 1
ORDER BY 2 DESC
LIMIT 500;
~~~

Kết quả:

| Region | Paid Orders |
|---|---:|
| North | 2 |
| South | 2 |

Filter trên dimension thường tạo điều kiện trong WHERE. WHERE lọc các dòng đầu vào trước khi database thực hiện GROUP BY và tính measure.

Nếu filter đặt trên trường của view được nối, ví dụ Users Region = North, SQL vẫn cần JOIN users để đánh giá điều kiện đó, ngay cả khi Users Region không xuất hiện trong cột kết quả.

## 10. Thêm filter trên measure: HAVING thay đổi

Giả sử truy vấn đang nhóm Orders Count theo Region. Thêm filter measure:

`Orders Count is greater than 2`

SQL rút gọn:

~~~sql
SELECT
  users.region AS users_region,
  COUNT(DISTINCT orders.id) AS orders_count
FROM orders
LEFT JOIN users
  ON orders.user_id = users.id
GROUP BY 1
HAVING COUNT(DISTINCT orders.id) > 2
ORDER BY 2 DESC
LIMIT 500;
~~~

Kết quả chỉ còn North với 4 đơn.

HAVING lọc sau khi database đã nhóm dữ liệu và tính measure. Vì vậy:

- Filter dimension thường được đưa vào WHERE.
- Filter measure thường được đưa vào HAVING.

Một truy vấn thực tế có thể có cả WHERE và HAVING. Một số filter đặc biệt hoặc biểu thức LookML có thể được triển khai theo cách khác; hãy đọc SQL thực tế nếu có `sql_always_where`, `sql_always_having`, access filters hoặc derived table.

## 11. Thêm trường từ bảng order_items: JOIN mới xuất hiện

Chọn thêm measure **Order Items Line Sales** từ view order_items.

SQL rút gọn để minh họa:

~~~sql
SELECT
  users.region AS users_region,
  COUNT(DISTINCT orders.id) AS orders_count,
  COALESCE(SUM(order_items.line_sales), 0) AS line_sales
FROM orders
LEFT JOIN users
  ON orders.user_id = users.id
LEFT JOIN order_items
  ON orders.id = order_items.order_id
GROUP BY 1
ORDER BY 2 DESC
LIMIT 500;
~~~

JOIN order_items được thêm vì truy vấn đã chọn measure từ view này. Measure line_sales có grain dòng hàng nên SUM(line_sales) cộng các dòng hàng đúng theo từng Region.

Kết quả kỳ vọng:

| Region | Orders Count | Line Sales |
|---|---:|---:|
| North | 4 | 510 |
| South | 2 | 170 |

Trong SQL thật, Looker có thể dùng biểu thức bổ sung, alias hoặc subquery. Không yêu cầu câu lệnh phải giống từng ký tự với ví dụ.

## 12. Fanout: vì sao JOIN có thể làm tổng đơn hàng bị sai

Một đơn có thể có nhiều dòng hàng. Khi nối orders với order_items, một dòng orders có thể xuất hiện nhiều lần trong tập kết quả trung gian.

Ví dụ đơn hàng 1001 có hai dòng hàng:

| Order | Order Total | Item | Line Sales |
|---|---:|---|---:|
| 1001 | 100 | A | 60 |
| 1001 | 100 | B | 40 |

Nếu database nối hai bảng rồi tính SUM(orders.order_total) trực tiếp trên kết quả đã nhân bản, O-1001 có thể bị cộng thành 200 thay vì 100.

Trong bộ dữ liệu:

- Tổng order_total đúng = 680.
- Nếu cộng trực tiếp order_total sau khi join order_items mà không xử lý fanout, tổng có thể thành 980.
- Tổng line_sales đúng = 680 vì mỗi dòng hàng chỉ xuất hiện một lần trong order_items.

Looker có cơ chế **symmetric aggregates** để bảo vệ measure khỏi sai lệch do fanout trên các dialect hỗ trợ, khi model có primary key và relationship được khai báo chính xác. SQL được tạo có thể dùng biểu thức phức tạp để tính tổng distinct an toàn; không nên mong đợi chỉ thấy `SUM(DISTINCT orders.order_total)`, vì hai đơn hàng khác nhau có thể có cùng số tiền.

Điều kiện để xử lý đúng:

1. Khai báo primary_key trên trường có giá trị duy nhất và không null ở mỗi view liên quan.
2. Khai báo relationship đúng chiều và đúng cardinality.
3. Kiểm tra dialect có hỗ trợ symmetric aggregates không.
4. Không tắt symmetric aggregates nếu chưa hiểu ảnh hưởng tới measure qua join.
5. Đối chiếu tổng measure ở Explore với bảng nguồn có grain đã biết.

Symmetric aggregates không thay thế việc thiết kế join đúng. Nếu primary key trùng, relationship sai hoặc dialect không hỗ trợ, kết quả có thể lỗi hoặc không bảo đảm chính xác.

## 13. Đọc từng mệnh đề khi kiểm tra SQL

Khi mở SQL Query, hãy đọc theo thứ tự:

### 13.1. SELECT

Tự hỏi:

- Các dimension nào đang được trả về?
- Các measure nào đang được tính?
- Có biểu thức thời gian hoặc phép tính hỗ trợ nào không?
- Có trường phụ do Looker tạo để sắp xếp, xử lý null hoặc phân biệt giá trị không?

Một dimension thường xuất hiện như cột chọn và được đưa vào GROUP BY. Measure xuất hiện dưới dạng hàm tổng hợp như COUNT, SUM, AVG hoặc biểu thức distinct/symmetric aggregate.

### 13.2. FROM

FROM thường là bảng/view gốc của Explore. Nếu FROM không như bạn dự kiến, kiểm tra Explore đang mở và `from`, `sql_table_name` hoặc derived table trong LookML.

### 13.3. JOIN và ON

Kiểm tra:

- Bảng nào được nối thêm?
- Loại join là LEFT, INNER, FULL OUTER hay loại khác?
- Điều kiện ON có dùng đúng khóa không?
- Relationship có phản ánh one-to-one, many-to-one, one-to-many hoặc many-to-many không?

Nếu thêm một dimension nhưng JOIN không xuất hiện, trường có thể thuộc view gốc hoặc một view đã có trong truy vấn. Nếu JOIN xuất hiện ngoài dự kiến, kiểm tra filter-only field và các trường được chọn từ view khác.

### 13.4. WHERE và HAVING

WHERE lọc dòng đầu vào; HAVING lọc nhóm sau tổng hợp. So sánh giá trị filter trên giao diện với điều kiện SQL, đặc biệt với khoảng ngày, timezone, null và chuỗi.

### 13.5. GROUP BY

GROUP BY cho biết grain kết quả. Nếu thêm Region và Month, mỗi nhóm là một cặp Region–Month. Nếu thêm Order ID, kết quả có thể xuống đến cấp đơn hàng và số dòng tăng đáng kể.

### 13.6. ORDER BY và LIMIT

ORDER BY phản ánh thứ tự sắp xếp. LIMIT giới hạn số dòng trả về, không thay đổi định nghĩa measure của từng nhóm. Khi kiểm tra tổng, hãy chắc chắn limit không cắt mất một phần nhóm cần đối chiếu.

## 14. Vì sao SQL có COALESCE, DISTINCT, alias và biểu thức dài?

SQL do Looker tạo thường dài hơn câu SQL viết tay vì cần thể hiện định nghĩa của model và xử lý các tình huống của database:

| Thành phần | Mục đích thường gặp |
|---|---|
| COALESCE | Thay null bằng giá trị mặc định khi định nghĩa trường hoặc kết quả yêu cầu |
| COUNT(DISTINCT ...) | Đếm thực thể duy nhất, tránh đếm lặp do join |
| Alias | Đặt tên cột đầu ra theo field name của Looker |
| DATE_TRUNC / CAST / CONVERT_TZ | Chuyển kiểu hoặc chuẩn hóa mốc thời gian |
| Biểu thức hash/distinct phức tạp | Thực hiện symmetric aggregates trên dialect hỗ trợ |
| Subquery / CTE | Triển khai derived table, aggregate, hoặc logic LookML phức tạp |
| GROUP BY 1, 2 | Dùng số thứ tự cột trong SELECT thay cho tên biểu thức |

Không coi SQL dài là lỗi. Hãy kiểm tra biểu thức có phản ánh đúng trường LookML và đúng dialect không. SQL được Looker tạo có thể khác đáng kể giữa các database dù người dùng chọn cùng dimension và measure.

## 15. Dùng SQL Runner để kiểm tra và giải thích truy vấn

Từ SQL Query trong Explore:

1. Chọn **Open in SQL Runner** để mở câu SQL được tạo trong SQL Runner.
2. Xem connection, schema và dialect đang dùng.
3. Chạy lại truy vấn nếu cần xác nhận kết quả.
4. Có thể sửa bản sao câu SQL trong SQL Runner để thử nghiệm, nhưng thay đổi ở đây không tự sửa Explore hoặc LookML.
5. Chọn **Explain in SQL Runner** để yêu cầu database trả execution plan nếu connector/dialect hỗ trợ.
6. Dùng plan để tìm scan lớn, join tốn kém, thiếu index hoặc bước tổng hợp chậm.

SQL Runner là công cụ làm việc trực tiếp với database connection mà Looker cho phép tài khoản truy cập. Quyền dùng connection trong SQL Runner chịu ảnh hưởng của model access và role; không mặc định mọi người dùng Explore đều có toàn quyền chạy SQL tùy ý.

SQL Runner có lịch sử các câu truy vấn đã chạy. Trang History của Looker cũng cho phép xem các truy vấn gần đây, Explore, dimension, measure, filter, sort và thời gian chạy. Các thông tin này hữu ích khi so sánh hai lần chạy trước/sau khi thêm trường.

## 16. Phân biệt lỗi SQL, lỗi LookML và lỗi dữ liệu

| Triệu chứng | Nơi cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| SQL báo unknown column | View/field LookML hoặc schema database | Kiểm tra sql expression, tên cột và deploy |
| JOIN không xuất hiện | Explore join definition hoặc field đang chọn | Kiểm tra trường có thuộc view nào và join đã được khai báo chưa |
| Số đơn tăng bất thường sau khi thêm order_items | Grain, relationship, primary key và fanout | Kiểm tra symmetric aggregates và đối chiếu COUNT DISTINCT |
| Measure không xuất hiện trong field picker | Primary key, join relationship, dialect support | Kiểm tra LookML và hỗ trợ symmetric aggregates |
| Filter ngày lệch một ngày | Timezone, timeframe, kiểu timestamp | Kiểm tra SQL chuyển đổi timezone và timezone của người xem/database |
| Kết quả thiếu dòng | INNER JOIN, filter ở WHERE, access filter | Kiểm tra join type và điều kiện lọc |
| Kết quả nhiều dòng hơn dự kiến | Thêm dimension làm thay đổi GROUP BY | Xác nhận grain mong muốn |
| Truy vấn chạy chậm | Query tracker, SQL Runner Explain, database plan | Xác định pha chậm và tối ưu model/nguồn |
| SQL Runner chạy được nhưng Explore lỗi | Model context, permissions, LookML hoặc generated SQL khác | Mở đúng SQL từ Explore và so sánh chính xác |

## 17. Quy trình so sánh SQL trước và sau một thay đổi

Khi thêm một field hoặc filter, thực hiện một thay đổi mỗi lần:

1. Mở Explore và chạy truy vấn gốc.
2. Sao chép SQL vào tài liệu ghi nhận hoặc SQL Runner.
3. Ghi lại số dòng, tổng measure và thời gian chạy.
4. Thêm đúng một dimension hoặc filter.
5. Chạy lại Explore và mở SQL Query.
6. So sánh từng mệnh đề, không chỉ so sánh toàn bộ chuỗi.
7. Ghi lại JOIN mới, cột SELECT mới, thay đổi GROUP BY, WHERE/HAVING, ORDER BY hoặc LIMIT.
8. Đối chiếu số liệu với bảng nguồn.
9. Nếu có sai lệch, kiểm tra model và grain trước khi sửa kết quả bằng custom field.

Mẫu nhật ký:

| Lần chạy | Thay đổi | SQL thay đổi | Số dòng | Kết quả kiểm tra |
|---|---|---|---:|---|
| Q1 | Orders Count | FROM orders, measure tổng | 1 | 6 đơn |
| Q2 | Thêm Users Region | Thêm JOIN users và GROUP BY Region | 2 | North 4, South 2 |
| Q3 | Thêm Created Month | Thêm timeframe và GROUP BY Month, Region | 5 | Khớp 6 đơn phân theo kỳ/khu vực |
| Q4 | Filter Status = paid | Thêm WHERE status = paid | 2 | North 2, South 2 |
| Q5 | Thêm Order Items Line Sales | Thêm JOIN order_items và measure line_sales | 2 | Tổng line sales = 680 |

## 18. Tiêu chí chấp nhận có thể kiểm thử

Dùng ba bảng mẫu ở mục 2 và Orders Explore:

| Mã | Thao tác | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Chỉ chọn Orders Count | Tổng số đơn = 6 |
| **AC-02** | Thêm Users Region | Có JOIN users trong SQL |
| **AC-03** | Nhóm theo Region | North = 4, South = 2 |
| **AC-04** | Thêm Created Month | Có timeframe tháng trong SELECT và GROUP BY |
| **AC-05** | Nhóm Month × Region | Có 5 nhóm có dữ liệu |
| **AC-06** | Filter Orders Status = paid | Có điều kiện dimension filter trong WHERE |
| **AC-07** | Đếm đơn đã paid theo Region | North = 2, South = 2 |
| **AC-08** | Filter Orders Count > 2 | Có điều kiện measure filter trong HAVING |
| **AC-09** | Kết quả sau measure filter | Chỉ còn North = 4 |
| **AC-10** | Chọn Order Items Line Sales | Có JOIN order_items |
| **AC-11** | Tổng Line Sales | 680 nghìn VND |
| **AC-12** | Kiểm tra Orders Count sau join | Vẫn là 6 nhờ xử lý grain/unique key đúng |
| **AC-13** | Kiểm tra Order Total sau join | Tổng đúng vẫn là 680, không phải 980 |
| **AC-14** | Xem SQL Query | SQL hiển thị đúng truy vấn Explore vừa chạy |
| **AC-15** | Mở Open in SQL Runner | Truy vấn được chuyển sang SQL Runner nếu tài khoản có quyền |
| **AC-16** | Dùng Explain in SQL Runner | Execution plan được trả về nếu database hỗ trợ |
| **AC-17** | Thay đổi sort | ORDER BY phản ánh sort đã chọn |
| **AC-18** | Thay đổi limit | LIMIT phản ánh giới hạn mới |
| **AC-19** | Đối chiếu WHERE/HAVING | Filter dimension và measure được đặt đúng giai đoạn |
| **AC-20** | Ghi nhật ký trước/sau | Xác định được mệnh đề SQL thay đổi và lý do |

## 19. Checklist khi đọc SQL do Explore tạo

- [ ] Đã xác nhận đúng model và Explore?
- [ ] Đã xác định bảng gốc trong FROM?
- [ ] Đã kiểm tra các field trong SELECT?
- [ ] Đã xác định grain kết quả từ GROUP BY?
- [ ] Có JOIN mới sau khi thêm dimension hoặc filter không?
- [ ] Kiểu JOIN và điều kiện ON có đúng LookML không?
- [ ] Relationship và primary key có phản ánh grain thật không?
- [ ] Filter dimension có nằm trong WHERE?
- [ ] Filter measure có nằm trong HAVING?
- [ ] ORDER BY và LIMIT có khớp giao diện không?
- [ ] Có timezone conversion, COALESCE, DISTINCT hoặc subquery cần giải thích không?
- [ ] Có nguy cơ fanout sau khi thêm view one-to-many không?
- [ ] Tổng và số dòng đã được đối chiếu với bảng nguồn?
- [ ] Đã dùng SQL Runner hoặc Explain khi cần chẩn đoán?
- [ ] Đã ghi lại SQL trước/sau khi thêm field hoặc filter?

**Ghi nhớ:** SQL do Explore tạo phản ánh ba lớp thông tin: trường và bộ lọc người dùng chọn, quan hệ và định nghĩa được mô hình LookML cung cấp, cùng cú pháp mà database dialect yêu cầu. Thêm dimension có thể đổi SELECT, JOIN và GROUP BY; thêm filter có thể đổi WHERE hoặc HAVING. Khi kết quả thay đổi, hãy xác định grain và fanout trước khi kết luận số liệu sai.

**Tài liệu tham khảo chính thức:**

- [How Looker generates SQL — Google Cloud](https://docs.cloud.google.com/looker/docs/how-looker-generates-sql)
- [Viewing and interacting with Explores — Google Cloud](https://docs.cloud.google.com/looker/docs/viewing-and-interacting-with-explores)
- [SQL concepts for joins — Looker](https://docs.cloud.google.com/looker/docs/sql-experts-joins)
- [Working with joins in LookML — Google Cloud](https://docs.cloud.google.com/looker/docs/working-with-joins)
- [symmetric_aggregates — Looker LookML reference](https://docs.cloud.google.com/looker/docs/reference/param-explore-symmetric-aggregates)
- [Using SQL Runner to create queries and Explores — Google Cloud](https://docs.cloud.google.com/looker/docs/sql-runner-create-queries-and-explores)
- [SQL Runner basics — Google Cloud](https://docs.cloud.google.com/looker/docs/sql-runner-basics)
- [Using the Explore query tracker and Performance panel — Google Cloud](https://docs.cloud.google.com/looker/docs/query-tracker)
- [Viewing your query history — Looker](https://docs.cloud.google.com/looker/docs/user-history)
