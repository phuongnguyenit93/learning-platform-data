# Elasticsearch SQL và cách tiếp cận dữ liệu theo bảng

Elasticsearch lưu dữ liệu dưới dạng document JSON trong index hoặc data stream. Cách truy vấn gốc của Elasticsearch là Query DSL, nhưng nhiều nhóm phân tích, vận hành và BI quen làm việc với bảng, cột và câu lệnh `SELECT`. Elasticsearch SQL cung cấp một giao diện SQL-like để đọc dữ liệu Elasticsearch theo dạng hàng và cột, lọc, sắp xếp, nhóm và tổng hợp dữ liệu.

Elasticsearch SQL chạy bên trong cluster và chuyển câu SQL thành các truy vấn tìm kiếm hoặc aggregation phù hợp. Bạn có thể gửi câu lệnh qua REST API, dùng SQL CLI, JDBC hoặc ODBC để kết nối công cụ phân tích. SQL giúp người đã quen với cơ sở dữ liệu quan hệ tiếp cận dữ liệu document nhanh hơn, đồng thời vẫn sử dụng khả năng tìm kiếm và phân tích của Elasticsearch.

Điều quan trọng là hiểu đúng mô hình dữ liệu: một index không trở thành cơ sở dữ liệu quan hệ đầy đủ chỉ vì có thể truy vấn bằng SQL. Elasticsearch SQL là giao diện đọc dữ liệu theo bảng, có tập cú pháp và giới hạn riêng. Nó không cung cấp giao dịch quan hệ, khóa ngoại, phép join tổng quát hoặc các câu lệnh ghi kiểu `INSERT`, `UPDATE`, `DELETE`.

## 1. Tư duy dữ liệu dạng bảng trong Elasticsearch

Elasticsearch SQL ánh xạ cấu trúc document sang cách nhìn quen thuộc của SQL:

| Khái niệm SQL | Khái niệm Elasticsearch | Ý nghĩa |
|---|---|---|
| Database/catalog | Cluster | Nơi chứa các index và dữ liệu được truy vấn |
| Table | Index, alias hoặc data stream | Nguồn document được đọc trong câu `FROM` |
| Row | Document | Một bản ghi JSON trong index |
| Column | Field | Một thuộc tính trong mapping/document |
| Column type | Field type trong mapping | Quy định cách lưu trữ, tìm kiếm và biểu diễn giá trị |
| Document identifier | `_id` của document | Định danh document trong một index; không tự động trở thành khóa chính quan hệ hoặc ràng buộc duy nhất xuyên nhiều index |
| Aggregation | Elasticsearch aggregation | Tính toán thống kê theo bucket hoặc trên tập document |

Ví dụ một document đơn hàng:

```json
{
  "order_id": "O-1001",
  "customer_id": "C-001",
  "status": "paid",
  "created_at": "2026-11-01T08:30:00Z",
  "total_amount": 1290000,
  "items_count": 2,
  "product_name": "Tai nghe Bluetooth chống ồn X200"
}
```

Trong cách nhìn dạng bảng, document này tương ứng với một hàng; `order_id`, `customer_id`, `status`, `created_at`, `total_amount` và các field khác tương ứng với cột.

Có một số khác biệt quan trọng so với RDBMS:

- Mapping mô tả kiểu field và cấu trúc tìm kiếm. Document có thể thiếu field hoặc chứa giá trị `null`; Elasticsearch không bắt buộc mọi document phải có đủ các field như một bảng có `NOT NULL`.
- Index có thể chứa document với cấu trúc khác nhau nếu mapping cho phép dynamic fields. Khi truy vấn nhiều index bằng một pattern, Elasticsearch SQL yêu cầu mapping giống nhau để tạo schema bảng thống nhất.
- Một field có thể chứa nhiều giá trị. Mapping không khai báo rõ field đó là scalar hay array, vì vậy Elasticsearch SQL có một số giới hạn khi đọc field đa trị.
- Object và nested là cấu trúc document, không tương đương trực tiếp với bảng con có khóa ngoại.
- Elasticsearch SQL hiện hỗ trợ một table trong `FROM` của một câu `SELECT`. Không nên kỳ vọng các phép join nhiều bảng như trong hệ quản trị quan hệ.

## 2. Elasticsearch SQL khác ES|QL như thế nào?

Elasticsearch có nhiều ngôn ngữ truy vấn phục vụ những mục tiêu khác nhau. Elasticsearch SQL và ES|QL đều có thể phân tích dữ liệu, nhưng cú pháp và cách tổ chức pipeline khác nhau.

| Tiêu chí | Elasticsearch SQL | ES|QL |
|---|---|---|
| Cách viết | SQL-like: `SELECT ... FROM ... WHERE ...` | Pipeline với các lệnh `FROM`, `WHERE`, `STATS` nối tiếp nhau bằng dấu pipe |
| Cách tiếp cận | Bảng, hàng, cột, biểu thức SQL | Pipeline các lệnh biến đổi dữ liệu |
| Truy vấn phổ biến | Lọc, sort, group, aggregate, BI/JDBC/ODBC | Lọc, enrich, eval, stats, xử lý dữ liệu theo chuỗi lệnh |
| Giao diện | REST `_sql`, SQL CLI, JDBC, ODBC | REST `_query`, ES|QL editor và các client hỗ trợ |
| Mục tiêu học tập | Dùng SQL quen thuộc để đọc dữ liệu Elasticsearch | Học ngôn ngữ phân tích chuyên biệt của Elasticsearch |

Ví dụ cùng một ý tưởng lọc đơn hàng đã thanh toán:

```sql
SELECT order_id, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
LIMIT 10
```

```text
FROM orders-sql-lab
| WHERE status == "paid"
| KEEP order_id, total_amount
| LIMIT 10
```

Hai ví dụ trên thuộc hai ngôn ngữ khác nhau. Endpoint, cú pháp, kiểu dữ liệu và khả năng của chúng cũng khác nhau. Bài học này tập trung vào Elasticsearch SQL, đặc biệt là giao diện truy vấn theo bảng và cách kết nối các công cụ SQL.

## 3. Chuẩn bị mapping phù hợp với cách truy vấn dạng bảng

Elasticsearch SQL dựa vào mapping để xác định cột, kiểu dữ liệu và khả năng thực hiện filter, sort hoặc aggregation. Thiết kế mapping ngay từ đầu giúp câu SQL hoạt động đúng và tránh những truy vấn không thể thực hiện trên field type đã chọn.

### 3.1. Chọn kiểu field theo mục đích

| Nhu cầu | Field type thường dùng | Cách dùng trong SQL |
|---|---|---|
| Mã đơn hàng, trạng thái, tenant, danh mục | `keyword` | So sánh chính xác, `GROUP BY`, `ORDER BY` |
| Nội dung cần full-text search | `text` | Dùng hàm `MATCH()` hoặc `QUERY()` |
| Giá trị số, số lượng | `integer`, `long`, `double`, `scaled_float` | Range, sort, `SUM`, `AVG`, `MIN`, `MAX` |
| Thời gian | `date`, `date_nanos` | Lọc theo khoảng, hàm ngày giờ và histogram |
| Cờ đúng/sai | `boolean` | Điều kiện `= TRUE` hoặc `= FALSE` |
| Địa chỉ IP | `ip` | Lọc và truy xuất giá trị IP trong các trường hợp được hỗ trợ |
| Object | `object` | Truy cập field con theo đường dẫn |
| Nested object | `nested` | Truy cập field con trong giới hạn hỗ trợ của Elasticsearch SQL |

Trong Elasticsearch SQL, field Elasticsearch kiểu `date` thường được biểu diễn bằng kiểu SQL `DATETIME`. Các kiểu như `object` và `nested` được thể hiện gần với `STRUCT`; không phải mọi field type Elasticsearch đều có kiểu SQL tương ứng.

### 3.2. Phân biệt `text` và `keyword`

Một chuỗi thường có hai cách sử dụng:

- Tìm kiếm toàn văn cần analyzer tách chuỗi thành token. Field `text` phục vụ mục đích này.
- So sánh chính xác, sort và aggregation cần giá trị nguyên vẹn. Field `keyword` phục vụ mục đích này.

Một mapping thường dùng multi-fields để index cùng một chuỗi theo cả hai cách:

```http
PUT /products-sql-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

Trong Elasticsearch SQL, khi cần so sánh chính xác một field `text`, engine có thể tự tìm multi-field `keyword` phù hợp và dùng nó. Ví dụ điều kiện `product_name = 'Tai nghe Bluetooth X200'` có thể được chuyển thành truy vấn trên `product_name.raw`.

Với truy vấn toàn văn, dùng `MATCH(product_name, 'tai nghe bluetooth')`. Không dùng `fielddata` để biến `text` thành field sort/aggregation nếu mapping có thể cung cấp một multi-field `keyword` phù hợp.

Lưu ý: SQL không hỗ trợ các `keyword` field đã được cấu hình `normalizer` trong một số ngữ cảnh. Nếu cần truy vấn SQL trên chuỗi chính xác, hãy kiểm tra mapping và giới hạn của field type trước khi thiết kế.

### 3.3. Doc values và `_source`

Sort và aggregation cần truy cập giá trị field theo từng document. Elasticsearch thường dùng `doc_values` cho mục đích đó. Các field `keyword`, số, ngày và nhiều kiểu dữ liệu khác thường có doc values theo mặc định.

Nếu tắt doc values trên một field, truy vấn SQL có thể không sort hoặc aggregate được field đó. Tương tự, SQL lấy giá trị cột qua Search API `fields`; nếu `_source` bị tắt hoặc field không có cách truy xuất được hỗ trợ, kết quả có thể không đọc được như mong muốn.

Với các truy vấn SQL thường xuyên dùng để báo cáo, hãy kiểm tra mapping, doc values và cách lưu source trước khi đưa index vào sử dụng.

## 4. Khám phá bảng và cột

Trước khi viết truy vấn, hãy xác định tên index, field và kiểu dữ liệu. Elasticsearch SQL cung cấp các lệnh metadata quen thuộc:

```sql
SHOW CATALOGS;
SHOW TABLES;
SHOW FUNCTIONS;
DESCRIBE TABLE "orders-sql-lab";
SHOW COLUMNS FROM "orders-sql-lab";
```

| Lệnh | Mục đích |
|---|---|
| `SHOW CATALOGS` | Liệt kê catalog/cluster có thể truy vấn |
| `SHOW TABLES` | Liệt kê các index, alias hoặc nguồn bảng mà SQL nhìn thấy |
| `SHOW COLUMNS` | Liệt kê cột và kiểu dữ liệu của bảng |
| `DESCRIBE TABLE` | Xem chi tiết cấu trúc cột của một bảng |
| `SHOW FUNCTIONS` | Khám phá các hàm SQL được hỗ trợ |

Các tên index chứa dấu gạch ngang, dấu chấm hoặc ký tự đặc biệt nên được đặt trong dấu nháy kép:

```sql
DESCRIBE TABLE "orders-sql-lab";
```

`FROM` có thể trỏ đến index cụ thể, alias, data stream hoặc pattern. Ví dụ:

```sql
SELECT order_id, status
FROM "orders-2026.*"
LIMIT 20;
```

Khi dùng pattern trên nhiều index, các index cụ thể được khớp cần có mapping giống nhau để SQL tạo một schema bảng thống nhất. Nếu mapping khác nhau, kể cả khác kiểu của một field cùng tên, SQL có thể từ chối truy vấn.

## 5. Tạo bộ dữ liệu thực hành

Phần thực hành sử dụng một index đơn hàng. Mapping khai báo rõ kiểu dữ liệu để các câu lệnh SQL có thể lọc, sắp xếp và tổng hợp.

```http
PUT /orders-sql-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total_amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "items_count": {
        "type": "integer"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Nạp một số document bằng Bulk API:

```http
POST /orders-sql-lab/_bulk?refresh=true
{"index":{"_id":"O-1001"}}
{"order_id":"O-1001","customer_id":"C-001","status":"paid","created_at":"2026-11-01T08:30:00Z","total_amount":1290000,"items_count":2,"product_name":"Tai nghe Bluetooth chống ồn X200"}
{"index":{"_id":"O-1002"}}
{"order_id":"O-1002","customer_id":"C-002","status":"pending","created_at":"2026-11-02T10:15:00Z","total_amount":450000,"items_count":1,"product_name":"Sạc USB-C 65W"}
{"index":{"_id":"O-1003"}}
{"order_id":"O-1003","customer_id":"C-001","status":"paid","created_at":"2026-11-02T14:20:00Z","total_amount":2490000,"items_count":1,"product_name":"Tai nghe Bluetooth chống ồn X300"}
{"index":{"_id":"O-1004"}}
{"order_id":"O-1004","customer_id":"C-003","status":"cancelled","created_at":"2026-11-03T09:00:00Z","total_amount":199000,"items_count":3,"product_name":"Cáp sạc USB-C"}
{"index":{"_id":"O-1005"}}
{"order_id":"O-1005","customer_id":"C-002","status":"paid","created_at":"2026-11-04T11:45:00Z","total_amount":890000,"items_count":1,"product_name":"Bàn phím cơ"}
{"index":{"_id":"O-1006"}}
{"order_id":"O-1006","customer_id":"C-004","status":"paid","created_at":"2026-11-05T16:10:00Z","total_amount":1750000,"items_count":2,"product_name":"Tai nghe Bluetooth chống ồn X200"}
```

Kiểm tra mapping trước khi truy vấn:

```http
GET /orders-sql-lab/_mapping
```

## 6. Viết câu SELECT cơ bản

### 6.1. Chọn các cột cần thiết

`SELECT` lấy các cột cần hiển thị. Hạn chế `SELECT *` trong truy vấn báo cáo vì nó có thể đọc nhiều field hơn mức cần thiết.

```sql
SELECT order_id, customer_id, status, total_amount
FROM "orders-sql-lab"
LIMIT 10;
```

Đặt alias cho biểu thức để tên cột kết quả dễ đọc:

```sql
SELECT
  order_id,
  total_amount AS amount_vnd,
  items_count AS quantity
FROM "orders-sql-lab"
ORDER BY amount_vnd DESC
LIMIT 5;
```

Elasticsearch SQL cũng hỗ trợ biểu thức trong danh sách `SELECT`, ví dụ:

```sql
SELECT
  order_id,
  total_amount,
  total_amount * 0.1 AS estimated_tax
FROM "orders-sql-lab"
LIMIT 10;
```

### 6.2. Lọc bằng WHERE

`WHERE` lọc từng document trước khi tổng hợp:

```sql
SELECT order_id, status, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
  AND total_amount >= 1000000
ORDER BY total_amount DESC;
```

Một số điều kiện thường dùng:

```sql
SELECT order_id, created_at, total_amount
FROM "orders-sql-lab"
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
  AND status IN ('paid', 'pending')
  AND total_amount BETWEEN 400000 AND 2000000
ORDER BY created_at DESC;
```

Elasticsearch SQL hỗ trợ các toán tử so sánh, logic, `IN`, `BETWEEN`, `IS NULL`, `IS NOT NULL` và các biểu thức được tài liệu SQL liệt kê. Kiểm tra kiểu dữ liệu và cách chuyển đổi trước khi so sánh ngày, số hoặc chuỗi.

### 6.3. Lọc chuỗi bằng LIKE

`LIKE` dùng mẫu chuỗi với `%` đại diện cho không hoặc nhiều ký tự, `_` đại diện cho một ký tự:

```sql
SELECT order_id, product_name
FROM "orders-sql-lab"
WHERE product_name LIKE 'Tai nghe%';
```

`LIKE` hoạt động trên giá trị chính xác (thường là `keyword` hoặc multi-field keyword). Nếu field chỉ có `text` mà không có exact sub-field phù hợp, truy vấn có thể không thực hiện được.

`RLIKE` hỗ trợ biểu thức chính quy, nhưng pattern phức tạp có thể tốn tài nguyên. Với tìm kiếm nội dung, ưu tiên full-text predicate `MATCH()` hoặc `QUERY()` thay vì cố mô phỏng full-text bằng `LIKE`/`RLIKE`.

## 7. Tìm kiếm toàn văn và relevance trong SQL

Elasticsearch SQL không chỉ lọc theo giá trị chính xác. Nó còn cung cấp hàm tìm kiếm toàn văn để tận dụng analyzer và relevance scoring của Elasticsearch.

### 7.1. MATCH

`MATCH(field, text)` thực hiện tìm kiếm kiểu match trên một field:

```sql
SELECT order_id, product_name
FROM "orders-sql-lab"
WHERE MATCH(product_name, 'tai nghe chống ồn');
```

Có thể tìm trên nhiều field văn bản và đặt boost. Ví dụ dưới đây giả sử index `articles` có hai field `title` và `summary` đều được map để full-text search:

```sql
SELECT article_id, title, SCORE() AS relevance
FROM articles
WHERE MATCH('title^3,summary', 'distributed systems')
ORDER BY SCORE() DESC
LIMIT 10;
```

Boost `^3` làm field `title` đóng góp trọng số cao hơn field `summary` trong truy vấn multi-field. Có thể truyền thêm các tùy chọn như `operator`, `fuzziness` và `minimum_should_match` theo biến thể `MATCH` được hỗ trợ.

### 7.2. QUERY

`QUERY()` nhận cú pháp `query_string` của Elasticsearch. Nó hữu ích khi cần chỉ rõ field hoặc dùng cú pháp truy vấn nâng cao:

```sql
SELECT order_id, product_name, SCORE() AS relevance
FROM "orders-sql-lab"
WHERE QUERY('product_name.raw:Tai* OR product_name:bluetooth')
ORDER BY SCORE() DESC;
```

`QUERY()` mạnh và linh hoạt nhưng đầu vào query string cần được kiểm soát. Nếu đưa nội dung do người dùng nhập trực tiếp vào query string, hãy xử lý escaping, giới hạn cú pháp và field được phép truy vấn. Không mở rộng quyền tìm kiếm chỉ vì người dùng có thể tự viết query string.

### 7.3. SCORE

`SCORE()` trả về `_score` của kết quả trong ngữ cảnh full-text search:

```sql
SELECT
  SCORE() AS relevance,
  order_id,
  product_name
FROM "orders-sql-lab"
WHERE MATCH(product_name, 'tai nghe bluetooth')
ORDER BY SCORE() DESC;
```

Điểm `_score` phục vụ sắp xếp mức độ phù hợp trong truy vấn đó. Không nên xem nó là điểm xác suất hoặc so sánh trực tiếp giữa hai câu truy vấn khác nhau để kết luận chất lượng tìm kiếm.

## 8. Tổng hợp dữ liệu với GROUP BY và HAVING

Elasticsearch SQL chuyển các phép tổng hợp thành aggregation của Elasticsearch. Một số hàm tổng hợp thường dùng:

- `COUNT(*)`: số document.
- `COUNT(field)`: số giá trị được tính theo quy tắc của hàm.
- `SUM(field)`: tổng.
- `AVG(field)`: trung bình.
- `MIN(field)` và `MAX(field)`: giá trị nhỏ nhất/lớn nhất.
- Các hàm thống kê khác như `STDDEV_POP`, `VAR_POP`, `PERCENTILE` và những hàm được liệt kê trong `SHOW FUNCTIONS`.

### 8.1. Đếm số đơn theo trạng thái

```sql
SELECT
  status,
  COUNT(*) AS order_count
FROM "orders-sql-lab"
GROUP BY status
ORDER BY order_count DESC;
```

### 8.2. Tổng doanh thu theo khách hàng

```sql
SELECT
  customer_id,
  COUNT(*) AS order_count,
  SUM(total_amount) AS total_revenue,
  AVG(total_amount) AS average_order_value
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY total_revenue DESC;
```

### 8.3. Lọc nhóm bằng HAVING

`WHERE` lọc document trước khi nhóm; `HAVING` lọc các nhóm sau khi tính aggregate:

```sql
SELECT
  customer_id,
  COUNT(*) AS paid_orders,
  SUM(total_amount) AS total_revenue
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY total_revenue DESC;
```

Nếu đặt điều kiện aggregate trong `WHERE`, câu truy vấn sẽ không hợp lệ vì lúc đó chưa có kết quả nhóm để so sánh.

### 8.4. Histogram theo thời gian

Hàm `HISTOGRAM()` gom giá trị vào các bucket cố định. Với ngày giờ, có thể dùng `INTERVAL`:

```sql
SELECT
  HISTOGRAM(created_at, INTERVAL 1 DAY) AS day_bucket,
  COUNT(*) AS order_count,
  SUM(total_amount) AS revenue
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY day_bucket
ORDER BY day_bucket ASC;
```

Histogram SQL chỉ trả về bucket có dữ liệu và nhóm `null` khi có giá trị thiếu; nó không tự tạo các bucket rỗng như một số cách hiển thị histogram truyền thống. Với khoảng thời gian lịch, hãy phân biệt calendar interval và fixed interval để tránh hiểu sai ranh giới ngày/tháng.

### 8.5. PIVOT cho bảng chéo

`PIVOT` xoay giá trị của một cột thành các cột kết quả, hữu ích khi cần bảng báo cáo chéo. Ví dụ cú pháp:

```sql
SELECT *
FROM (
  SELECT status, customer_id, total_amount
  FROM "orders-sql-lab"
)
PIVOT (
  SUM(total_amount)
  FOR status IN ('paid' AS paid_amount, 'pending' AS pending_amount)
)
ORDER BY customer_id;
```

Elasticsearch SQL hiện chỉ hỗ trợ một aggregate expression trong một `PIVOT`; danh sách giá trị trong `IN` cần được cung cấp trực tiếp dưới dạng literal. Hãy kiểm tra giới hạn này nếu thiết kế báo cáo nhiều chiều.

## 9. Gửi SQL qua REST API

SQL Search API nhận câu SQL trong JSON và trả kết quả theo format yêu cầu. Ví dụ:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, status, total_amount FROM \"orders-sql-lab\" WHERE status = 'paid' ORDER BY total_amount DESC LIMIT 10",
  "fetch_size": 100,
  "time_zone": "Asia/Ho_Chi_Minh"
}
```

Khi giá trị điều kiện đến từ người dùng hoặc ứng dụng, hãy truyền chúng qua `params` thay vì nối trực tiếp vào chuỗi SQL:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, total_amount FROM \"orders-sql-lab\" WHERE customer_id = ? AND status = ?",
  "params": ["C-001", "paid"]
}
```

Mỗi dấu `?` nhận giá trị kế tiếp trong mảng `params`. Cách này tách câu lệnh khỏi dữ liệu đầu vào và giảm nguy cơ SQL injection. Nếu tên bảng hoặc tên cột cần thay đổi động, hãy kiểm tra bằng allowlist của ứng dụng; placeholder giá trị không thay thế cho việc xác thực identifier.

Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| `query` | Câu lệnh SQL cần thực thi |
| `fetch_size` | Số hàng tối đa được trả trong một trang |
| `time_zone` | Múi giờ dùng khi diễn giải các biểu thức ngày giờ |
| `filter` | Query DSL bổ sung để lọc dữ liệu ở phía Elasticsearch |
| `allow_partial_search_results` | Cho phép hay từ chối kết quả một phần khi shard timeout/failure |
| `columnar` | Trả dữ liệu theo hướng cột cho các format được hỗ trợ |

`format` có thể được chỉ định trong URL hoặc qua HTTP `Accept` header. Một số format thường dùng:

| Format | Nội dung |
|---|---|
| `json` | JSON có metadata `columns` và dữ liệu `rows` |
| `csv` | Comma-separated values |
| `tsv` | Tab-separated values |
| `txt` | Bảng văn bản dễ đọc trên CLI |
| `yaml` | YAML |
| `cbor`, `smile` | Format nhị phân |

Ví dụ xuất CSV cho công cụ xử lý file:

```http
POST /_sql?format=csv
Content-Type: application/json

{
  "query": "SELECT status, COUNT(*) AS order_count FROM \"orders-sql-lab\" GROUP BY status",
  "fetch_size": 1000
}
```

Với `format=json`, response thường có dạng:

```json
{
  "columns": [
    { "name": "order_id", "type": "keyword" },
    { "name": "status", "type": "keyword" },
    { "name": "total_amount", "type": "double" }
  ],
  "rows": [
    ["O-1001", "paid", 1290000.0],
    ["O-1003", "paid", 2490000.0]
  ]
}
```

`columns` mô tả tên và kiểu cột; `rows` là danh sách hàng, trong đó thứ tự giá trị khớp với thứ tự cột. Với format CSV/TSV/TXT, cursor có thể được trả về trong HTTP header thay vì body JSON.

## 10. Phân trang kết quả lớn bằng cursor

`fetch_size` giới hạn số hàng trong một response. Nếu còn dữ liệu, response trả về một `cursor`. Gửi cursor đó trong request tiếp theo để lấy trang sau:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, customer_id, created_at FROM \"orders-sql-lab\" ORDER BY created_at DESC",
  "fetch_size": 2
}
```

Request tiếp theo dùng cursor từ response trước:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "cursor": "<cursor-from-previous-response>"
}
```

Lặp lại cho đến khi response không còn trường `cursor`. Metadata `columns` chỉ xuất hiện trong trang đầu tiên; client nên giữ metadata đó để diễn giải các hàng ở những trang sau.

Cursor có thể giữ trạng thái tìm kiếm phía Elasticsearch, tương tự cơ chế scroll. Nếu dừng đọc trước khi lấy hết dữ liệu, hãy đóng cursor để giải phóng tài nguyên:

```http
POST /_sql/close
Content-Type: application/json

{
  "cursor": "<cursor-to-close>"
}
```

Khi lấy hết trang cuối cùng, Elasticsearch tự giải phóng trạng thái cursor. Không lưu cursor lâu hơn cần thiết và không chia sẻ cursor giữa các phiên người dùng.

Với truy vấn lớn hoặc dữ liệu frozen có thể mất nhiều thời gian, SQL hỗ trợ chạy bất đồng bộ bằng `wait_for_completion_timeout`. Khi thời gian chờ đồng bộ hết, API trả search ID cùng trạng thái `is_partial` và `is_running`; client có thể kiểm tra kết quả bằng API async SQL search. Cần xóa search đã lưu khi không còn cần thiết và đặt thời gian giữ kết quả phù hợp.

## 11. Dùng Translate API để hiểu SQL thành Query DSL

Elasticsearch SQL chuyển câu SQL thành request tìm kiếm hoặc aggregation. Translate API cho phép xem request Query DSL mà SQL engine dự kiến thực thi:

```http
POST /_sql/translate
Content-Type: application/json

{
  "query": "SELECT order_id, total_amount FROM \"orders-sql-lab\" WHERE status = 'paid' ORDER BY total_amount DESC LIMIT 10",
  "fetch_size": 10
}
```

Response là Query DSL tương ứng, có thể gồm `query`, `sort`, `fields`, `size`, `aggregations` và các thuộc tính khác tùy câu SQL. Đây là công cụ hữu ích khi:

- Cần hiểu SQL được chuyển thành truy vấn nào.
- Muốn kiểm tra filter và sort có được push xuống Elasticsearch hay không.
- Cần so sánh SQL với một request Query DSL viết trực tiếp.
- Muốn tìm nguyên nhân một truy vấn không đáp ứng kỳ vọng về hiệu năng.

Translate API không thực thi truy vấn để trả dữ liệu; nó chỉ chuyển đổi câu SQL thành request tìm kiếm tương ứng. Request body của Translate API tương tự SQL Search API, nhưng không nhận `cursor`.

## 12. Kết nối JDBC từ Java

JDBC driver của Elasticsearch là Type 4 driver viết bằng Java, chuyển lời gọi JDBC thành Elasticsearch SQL. Nó phù hợp khi ứng dụng Java hoặc công cụ BI cần dùng `java.sql.Connection`, `Statement` và `ResultSet`.

### 12.1. Thêm dependency

Thêm JDBC driver với phiên bản tương thích với Elasticsearch server. Không dùng driver mới hơn server; hãy đối chiếu version compatibility trước khi triển khai.

```xml
<dependency>
    <groupId>org.elasticsearch.plugin</groupId>
    <artifactId>x-pack-sql-jdbc</artifactId>
    <version>${elasticsearch.version}</version>
</dependency>
```

Thay `${elasticsearch.version}` bằng phiên bản driver tương thích với cluster đang dùng. Không tự động nâng driver độc lập với Elasticsearch mà chưa kiểm tra bảng tương thích.

### 12.2. Mở kết nối và đọc ResultSet

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.Properties;

public class ElasticsearchSqlExample {

    public static void main(String[] args) throws Exception {
        String url = "jdbc:es://https://es.example.internal:9200";

        Properties properties = new Properties();
        properties.put("user", System.getenv("ES_SQL_USER"));
        properties.put("password", System.getenv("ES_SQL_PASSWORD"));
        properties.put("timezone", "UTC");

        String sql = "SELECT status, COUNT(*) AS order_count "
            + "FROM \"orders-sql-lab\" "
            + "GROUP BY status ORDER BY order_count DESC";

        try (Connection connection =
                 DriverManager.getConnection(url, properties);
             Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {

            while (resultSet.next()) {
                String status = resultSet.getString("status");
                long count = resultSet.getLong("order_count");
                System.out.printf("%s: %d%n", status, count);
            }
        }
    }
}
```

Ví dụ dùng biến môi trường cho thông tin đăng nhập để tránh ghi mật khẩu trực tiếp trong source code. Với HTTPS, cần cấu hình truststore/certificate phù hợp để xác minh danh tính server; không tắt xác minh TLS trong production.

JDBC driver không tự cung cấp connection pool. Nếu ứng dụng cần pooling, hãy cấu hình một pool bên ngoài và kiểm thử cách pool đóng/mở connection với driver. Với truy vấn phân trang, JDBC có các thuộc tính như `page.size`, `page.timeout`, `query.timeout` và `timezone`; hãy kiểm tra giá trị mặc định và đặt phù hợp với tốc độ xử lý của client.

### 12.3. Khi nào nên dùng JDBC?

- Ứng dụng Java cần một API chuẩn `java.sql` để chạy truy vấn đọc.
- Công cụ BI hoặc SQL client hỗ trợ JDBC.
- Muốn nhận metadata cột và đọc kết quả qua `ResultSet`.
- Muốn tái sử dụng một mô hình truy cập dữ liệu JDBC trong ứng dụng báo cáo.

JDBC SQL không thay thế Elasticsearch Java API Client cho mọi thao tác. Nếu ứng dụng cần ghi document, bulk indexing, quản lý index hoặc dùng các tính năng Query DSL chuyên sâu, hãy dùng API tương ứng của Elasticsearch.

## 13. Kết nối ODBC và công cụ BI

ODBC cung cấp giao diện tiêu chuẩn cho ứng dụng desktop và BI. Các công cụ có thể kết nối qua driver ODBC để chạy truy vấn SQL, ví dụ Power BI Desktop, Tableau hoặc các công cụ phân tích khác có hỗ trợ ODBC.

Quy trình tổng quát:

1. Tải đúng ODBC driver theo phiên bản Elasticsearch và hệ điều hành.
2. Cài driver theo kiến trúc ứng dụng (32-bit hoặc 64-bit).
3. Tạo Data Source Name (DSN) với hostname, port, thông tin xác thực và cấu hình TLS.
4. Kiểm tra kết nối bằng công cụ quản trị ODBC.
5. Chọn DSN trong công cụ BI, khám phá bảng và chạy truy vấn.

Elasticsearch SQL REST API và CLI có thể dùng ở Basic subscription. JDBC và ODBC driver hiện yêu cầu Platinum hoặc Trial theo trang tải driver của Elastic; cần xác minh license của cluster trước khi chọn cách kết nối. Driver cũng phải tương thích với phiên bản Elasticsearch server.

ODBC/JDBC giúp các công cụ BI nhìn dữ liệu theo bảng, nhưng không biến Elasticsearch thành hệ quản trị quan hệ. Khi tạo báo cáo, hãy chọn cột cần dùng, đặt `LIMIT` khi phù hợp, kiểm soát kích thước trang và tránh truy vấn toàn bộ dữ liệu không cần thiết.

## 14. Bảo mật truy vấn SQL

SQL API dùng quyền đọc index. Với user chỉ cần chạy truy vấn trên một nhóm index, hãy cấp quyền theo đúng index pattern thay vì dùng quyền quản trị cluster.

Ví dụ role giới hạn truy vấn vào các index đơn hàng:

```http
POST /_security/role/orders_sql_reader
{
  "indices": [
    {
      "names": ["orders-*"],
      "privileges": ["read"]
    }
  ]
}
```

Một số thao tác khám phá metadata qua JDBC/CLI có thể cần quyền metadata bổ sung, chẳng hạn `indices:admin/get` trên index và `cluster:monitor/main` ở cấp cluster theo tài liệu SQL Security. Chỉ cấp các quyền cần thiết cho cách kết nối đang dùng.

Các nguyên tắc nên áp dụng:

- Dùng user/API key chỉ có quyền `read` trên index cần truy vấn.
- Bật HTTPS và xác minh certificate/hostname.
- Không ghi credential trong SQL query, notebook, dashboard export hoặc log.
- Kiểm soát ai được phép gửi SQL tùy ý; không nối chuỗi đầu vào không tin cậy vào câu SQL.
- Giới hạn index pattern, số hàng trả về và quyền truy cập dữ liệu theo tenant.
- Kiểm tra document-level security và field-level security nếu môi trường dùng các cơ chế này; xác nhận hành vi SQL với đúng phiên bản và license.
- Theo dõi truy vấn tốn tài nguyên, truy vấn wildcard và truy vấn báo cáo chạy quá lâu.

## 15. Các giới hạn quan trọng của Elasticsearch SQL

SQL của Elasticsearch có cú pháp quen thuộc nhưng không hỗ trợ toàn bộ ANSI SQL hoặc hành vi của RDBMS.

| Giới hạn | Ảnh hưởng | Cách xử lý |
|---|---|---|
| Chỉ một table trong `FROM` | Không có join tổng quát giữa nhiều index/table | Denormalize dữ liệu, enrich khi ingest hoặc dùng ngôn ngữ/công cụ phù hợp cho bước kết hợp |
| Không có DML kiểu `INSERT`, `UPDATE`, `DELETE` | Không thể ghi document bằng câu SQL | Dùng Index API, Bulk API, Update API hoặc Delete API |
| Field array không được khai báo rõ trong mapping | SQL không luôn biết field là scalar hay multi-valued | Thiết kế dữ liệu dạng scalar cho báo cáo hoặc dùng `field_multi_value_leniency` sau khi hiểu rõ kết quả |
| Nested bị giới hạn | Không thể truy vấn đồng thời nhiều nested path theo cách tùy ý | Xem lại mapping, truy vấn bằng Query DSL hoặc chuyển đổi dữ liệu cho báo cáo |
| `keyword` normalized không được hỗ trợ trong một số truy vấn SQL | Có thể không lọc/sort theo field như kỳ vọng | Tạo exact keyword field không normalized phù hợp với SQL |
| Text cần exact sub-field cho so sánh/sort/aggregation | Không thể dùng text đã phân tích như một giá trị chính xác tùy ý | Dùng multi-field keyword; dùng `MATCH` cho full-text |
| Sub-select chỉ hỗ trợ ở mức hạn chế | Không thể dùng mọi truy vấn lồng nhau như SQL database | Viết lại thành truy vấn phẳng hoặc dùng Query DSL/ES|QL |
| Sắp xếp kết quả aggregate có giới hạn | Sort theo aggregate bị giới hạn ở 10.000 nhóm trong một số đường thực thi; các biểu thức sort phức tạp không được hỗ trợ | Dùng `LIMIT`, giảm số nhóm hoặc chọn cách phân tích khác |
| Truy vấn dài và wildcard có thể tốn tài nguyên | Parser hoặc query engine có thể tiêu thụ bộ nhớ/CPU đáng kể | Giới hạn query length, phạm vi index và input pattern |

Đặc biệt với field đa trị, REST API có `field_multi_value_leniency` để điều khiển hành vi (mặc định `false`). JDBC driver có thuộc tính `field.multi.value.leniency` với mặc định `true`. Khi bật leniency, SQL có thể trả một giá trị trong số nhiều giá trị mà không đảm bảo giá trị nào được chọn; điều đó có thể làm báo cáo sai về mặt nghiệp vụ. Không bật tùy chọn này để che giấu dữ liệu không đúng mô hình.

Elasticsearch SQL nhận một command trong mỗi request. Không ghép nhiều câu lệnh SQL phân tách bằng dấu chấm phẩy vào cùng một request.

## 16. Tối ưu truy vấn và kết quả báo cáo

Elasticsearch SQL tận dụng Search API và aggregation. Những nguyên tắc tối ưu Query DSL vẫn có ý nghĩa khi viết SQL.

### 16.1. Chọn cột cần thiết

Ưu tiên:

```sql
SELECT order_id, status, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
LIMIT 100;
```

Thay vì:

```sql
SELECT *
FROM "orders-sql-lab";
```

Chỉ lấy các field mà báo cáo thực sự sử dụng để giảm dữ liệu cần đọc và truyền về client.

### 16.2. Lọc sớm và giới hạn phạm vi index

Đặt điều kiện trong `WHERE` và dùng index pattern hẹp. Khi chỉ cần một khoảng thời gian, tránh truy vấn pattern bao phủ mọi năm nếu không cần thiết.

```sql
SELECT status, COUNT(*) AS total
FROM "orders-2026.11.*"
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY status;
```

Điều kiện lọc phù hợp giúp Elasticsearch giảm lượng document cần xử lý. Kiểm tra Translate API để xem các điều kiện được chuyển thành Query DSL như thế nào.

### 16.3. Dùng LIMIT và fetch_size đúng mục tiêu

`LIMIT` giới hạn số hàng của truy vấn. `fetch_size` giới hạn số hàng trong một response/trang. Hai tham số này giải quyết hai việc khác nhau:

- `LIMIT` quyết định số hàng tối đa của kết quả logic.
- `fetch_size` điều khiển kích thước mỗi lần truyền dữ liệu.

Với báo cáo top N, hãy dùng `ORDER BY ... LIMIT N`. Với export lớn, dùng cursor theo từng trang và đóng cursor khi dừng sớm.

### 16.4. Tối ưu GROUP BY

Aggregation có chi phí theo số lượng bucket và cardinality của field. Tránh `GROUP BY` trên field có hàng triệu giá trị duy nhất nếu báo cáo chỉ cần nhóm theo danh mục, trạng thái hoặc ngày.

Khi sort kết quả theo aggregate, hãy đặt `LIMIT` phù hợp. Elasticsearch SQL có giới hạn số kết quả cần giữ và sắp xếp ở phía SQL; không nên yêu cầu sort toàn bộ nhóm có cardinality rất lớn.

### 16.5. Dùng Translate API để kiểm tra truy vấn

Khi SQL chậm, hãy kiểm tra request DSL được sinh ra. Sau đó có thể thử cùng request bằng Search API, bổ sung profile hoặc xem shard/aggregation nào gây chi phí lớn. SQL là lớp cú pháp; việc tối ưu cuối cùng vẫn cần hiểu request Elasticsearch thực thi.

## 17. Quy trình chọn giao diện truy vấn

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Người dùng quen SQL muốn lọc và tổng hợp index | Elasticsearch SQL REST API hoặc SQL CLI |
| Ứng dụng Java cần đọc qua chuẩn JDBC | Elasticsearch SQL JDBC driver |
| Công cụ BI cần kết nối chuẩn ODBC | Elasticsearch SQL ODBC driver |
| Cần kiểm tra SQL được dịch thành Query DSL ra sao | SQL Translate API |
| Cần truy vấn phức tạp theo Query DSL hoặc full-text ranking chuyên sâu | Elasticsearch Search API / Query DSL |
| Cần pipeline phân tích theo lệnh nối tiếp | ES|QL |
| Cần ghi hoặc cập nhật document | Index, Bulk, Update hoặc Delete API |

Không chọn JDBC/ODBC chỉ vì công cụ có nút “Connect to database”. Hãy xác nhận subscription, driver compatibility, TLS, quyền truy cập, schema/mapping và giới hạn SQL trước khi xây dựng báo cáo production.

## 18. Bài thực hành

Bạn được giao xây dựng báo cáo đơn hàng cho nhóm vận hành. Index `orders-sql-lab` đã được tạo và nạp dữ liệu mẫu ở phần 5.

Hãy thực hiện các nhiệm vụ sau:

1. Dùng `SHOW TABLES` và `DESCRIBE TABLE` để khám phá bảng và các cột.
2. Viết truy vấn lấy 10 đơn hàng mới nhất, chỉ chọn `order_id`, `customer_id`, `status` và `total_amount`.
3. Lọc các đơn `paid` có `total_amount` lớn hơn hoặc bằng 1.000.000 và sắp xếp theo số tiền giảm dần.
4. Tìm các đơn có `product_name` khớp nội dung `tai nghe chống ồn` bằng `MATCH()`.
5. Trả về `SCORE()` và sắp xếp theo relevance.
6. Dùng `GROUP BY` để đếm số đơn theo `status` và tính tổng doanh thu.
7. Dùng `HAVING` để chỉ giữ các khách hàng có từ hai đơn đã thanh toán.
8. Dùng `HISTOGRAM()` để thống kê số đơn và doanh thu theo ngày.
9. Gửi một câu SQL qua REST API ở format JSON với `fetch_size` nhỏ; lấy trang tiếp theo bằng cursor và đóng cursor trước khi kết thúc sớm.
10. Gọi `_sql/translate` cho truy vấn ở nhiệm vụ 3 và giải thích các thành phần Query DSL được sinh ra.
11. Nếu có JDBC driver và license phù hợp, kết nối từ Java, đọc kết quả bằng `ResultSet` và đóng tài nguyên bằng try-with-resources.
12. Viết một truy vấn không được hỗ trợ do giới hạn SQL, giải thích nguyên nhân và đề xuất cách thay thế bằng Query DSL hoặc ES|QL.

**Câu hỏi tự kiểm tra**

1. Một index được ánh xạ thành table như thế nào trong Elasticsearch SQL?
2. Vì sao Elasticsearch SQL không biến Elasticsearch thành một RDBMS?
3. Khi nào nên dùng `MATCH()` thay vì `LIKE`?
4. Tại sao một field `text` thường cần multi-field `keyword` cho sort và aggregation?
5. Sự khác nhau giữa `WHERE` và `HAVING` là gì?
6. `fetch_size` khác `LIMIT` như thế nào?
7. Khi nào cần gửi request `/_sql/close`?
8. SQL Translate API giúp ích gì khi tối ưu truy vấn?
9. Vì sao field array có thể gây lỗi hoặc kết quả không chắc chắn trong SQL?
10. Khi nào nên dùng JDBC/ODBC, khi nào nên dùng Query DSL hoặc ES|QL?
11. Elasticsearch SQL có thể ghi document bằng `INSERT` hoặc `UPDATE` không? Nếu cần ghi, nên dùng API nào?
12. Vì sao cần kiểm tra mapping tương thích khi truy vấn một index pattern gồm nhiều index?

## 19. Tài liệu tham khảo

- [Elasticsearch SQL overview](https://www.elastic.co/docs/reference/query-languages/sql) — kiến trúc, cách sử dụng và các giao diện SQL.
- [Getting started with Elasticsearch SQL](https://www.elastic.co/docs/reference/query-languages/sql/sql-getting-started) — tạo dữ liệu mẫu và chạy câu SQL đầu tiên.
- [SQL commands](https://www.elastic.co/docs/reference/query-languages/sql/sql-commands) — `SELECT`, `SHOW`, `DESCRIBE` và các lệnh được hỗ trợ.
- [SELECT syntax](https://www.elastic.co/docs/reference/query-languages/sql/sql-syntax-select) — `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT` và `PIVOT`.
- [SQL data types](https://www.elastic.co/docs/reference/query-languages/sql/sql-data-types) — ánh xạ Elasticsearch field type sang SQL type và cách xử lý multi-fields.
- [SQL REST API](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-overview) — gửi câu SQL qua HTTP.
- [SQL response formats](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-format) — JSON, CSV, TSV, TXT và các format khác.
- [SQL pagination](https://www.elastic.co/docs/reference/query-languages/sql/sql-pagination) — phân trang bằng cursor và đóng cursor.
- [SQL Translate API](https://www.elastic.co/docs/reference/query-languages/sql/sql-translate) — chuyển SQL thành Query DSL.
- [SQL full-text search functions](https://www.elastic.co/docs/reference/query-languages/sql/sql-functions-search) — `MATCH`, `QUERY` và `SCORE`.
- [SQL grouping functions](https://www.elastic.co/docs/reference/query-languages/sql/sql-functions-grouping) — `HISTOGRAM` và các cách nhóm dữ liệu.
- [SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations) — giới hạn về nested, arrays, sub-select và aggregation sorting.
- [SQL security](https://www.elastic.co/docs/reference/query-languages/sql/sql-security) — quyền truy cập cần thiết cho REST, JDBC và CLI.
- [SQL JDBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-jdbc) — cấu hình URL, xác thực, TLS và driver properties.
- [SQL ODBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-odbc) — kết nối công cụ BI qua ODBC.
- [Passing parameters to a SQL query](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-params) — dùng placeholder `?` và mảng `params` để truyền giá trị an toàn.
- [Elastic subscriptions](https://www.elastic.co/subscriptions) — ma trận tính năng và cấp subscription.
- [JDBC driver download](https://www.elastic.co/downloads/jdbc-client) và [ODBC driver download](https://www.elastic.co/downloads/odbc-client) — phiên bản driver hiện hành và yêu cầu subscription.
