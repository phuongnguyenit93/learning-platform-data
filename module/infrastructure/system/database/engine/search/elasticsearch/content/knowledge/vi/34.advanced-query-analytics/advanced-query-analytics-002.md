# SQL API, phân trang bằng cursor và giới hạn biểu diễn

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Truy vấn và phân tích mở rộng**, tập trung vào Elasticsearch SQL REST API, cách lấy kết quả theo nhiều trang bằng cursor và những giới hạn cần tính đến khi hiển thị hoặc xuất dữ liệu lớn.

Elasticsearch SQL cung cấp cú pháp SQL để truy vấn index và data stream. API chuyển câu SQL thành các thao tác tìm kiếm hoặc aggregation phù hợp với Elasticsearch. Khi kết quả vượt quá kích thước một response, API có thể trả cursor để client lấy tiếp từng trang. Thiết kế tốt cần phân biệt giới hạn tổng số dòng, số dòng mỗi trang, thời gian sống của cursor, timeout thực thi và giới hạn của driver hoặc giao diện hiển thị.

## 1. Elasticsearch SQL phù hợp với công việc nào?

Elasticsearch SQL là một giao diện truy vấn và phân tích theo cú pháp SQL. Nó hữu ích khi:

- Người dùng quen với SELECT, WHERE, GROUP BY, ORDER BY và các hàm aggregate.
- Công cụ BI hoặc ứng dụng cần kết nối qua REST, JDBC hay ODBC.
- Muốn xem dữ liệu index theo dạng bảng, kiểm tra mapping hoặc tạo báo cáo tổng hợp.
- Muốn dùng một câu truy vấn dễ đọc rồi để Elasticsearch thực hiện trên shard.

SQL API chạy trong Elasticsearch; nó không biến Elasticsearch thành hệ quản trị cơ sở dữ liệu quan hệ có transaction và join tùy ý. Khả năng SQL phụ thuộc mapping và những phép toán Elasticsearch có thể thực hiện hiệu quả. Khi cần full Query DSL, nested query phức tạp hoặc tính năng tìm kiếm chuyên sâu, REST Search API vẫn là lựa chọn phù hợp.

### 1.1. SQL API và ES|QL

Elasticsearch có cả Elasticsearch SQL và ES|QL. Hai ngôn ngữ có cú pháp, API và giới hạn riêng:

| Đặc điểm | Elasticsearch SQL | ES|QL |
|---|---|---|
| Cú pháp | SQL quen thuộc: SELECT ... FROM ... | Pipeline: FROM ... WHERE ... STATS ... |
| API | /_sql | /_query |
| Phân trang | Cursor SQL, thường dựa trên scroll context | Cơ chế và giới hạn theo ES|QL API, không dùng cursor SQL |
| Công cụ kết nối | REST, JDBC, ODBC, CLI | REST và các trải nghiệm ES|QL tương ứng |
| Giới hạn kết quả | LIMIT, fetch_size, cursor và giới hạn của từng phép toán | Có giới hạn số dòng riêng, mặc định và maximum có thể cấu hình |

Không áp dụng giới hạn mặc định 1.000/10.000 dòng của ES|QL cho SQL API. Khi đọc tài liệu hoặc điều tra lỗi, hãy xác định endpoint và ngôn ngữ đang dùng trước.

## 2. Khám phá schema trước khi viết truy vấn

SQL làm việc với index và data stream. Trước khi viết câu lệnh, hãy xem Elasticsearch đang nhận diện các index, field và kiểu dữ liệu ra sao.

Một số lệnh metadata:

~~~sql
SHOW TABLES;

DESCRIBE orders;

SHOW COLUMNS IN orders;
~~~

Các lệnh này giúp xác định tên bảng, field, kiểu SQL tương ứng và mapping. Có thể truy vấn metadata qua REST API:

~~~http
POST /_sql?format=json
{
  "query": "DESCRIBE orders"
}
~~~

Ví dụ index orders có các field:

| Field | Mapping Elasticsearch | Dùng trong SQL |
|---|---|---|
| order_id | keyword | Lọc và nhóm theo mã đơn |
| customer_id | keyword | Lọc theo khách hàng |
| status | keyword | Lọc hoặc nhóm trạng thái |
| amount | double | Tổng, trung bình, so sánh |
| created_at | date | Khoảng thời gian và nhóm theo ngày |
| description | text kèm multi-field keyword | Full-text hoặc so sánh chính xác qua multi-field |

### 2.1. Phân biệt text và keyword

Field text được phân tích thành token để tìm kiếm toàn văn. SQL cần giá trị chính xác cho so sánh, sắp xếp và aggregation. Nếu field text có multi-field keyword, SQL có thể tự chọn multi-field phù hợp cho một số phép toán.

Ví dụ mapping:

~~~json
{
  "mappings": {
    "properties": {
      "customer_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Khi cần đối chiếu chuỗi chính xác, hãy hiểu rõ field SQL đang dùng là keyword hay multi-field được tự động chọn. Field keyword có normalizer không được Elasticsearch SQL hỗ trợ như một field exact thông thường trong các trường hợp đã nêu trong tài liệu SQL; cần kiểm tra mapping thực tế và thử truy vấn trước khi đưa vào báo cáo.

### 2.2. Kiểu dữ liệu và giá trị nhiều phần tử

Elasticsearch cho phép một field chứa nhiều giá trị cùng kiểu, nhưng mapping không khai báo riêng rằng field đó là array. Vì vậy, Elasticsearch SQL không thể luôn biết trước một field có thể trả về nhiều giá trị hay không.

Mặc định, nếu SQL gặp một field trả về nhiều giá trị, API có thể báo lỗi. Tham số field_multi_value_leniency cho phép xử lý dễ dãi hơn:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, tags FROM orders",
  "field_multi_value_leniency": true
}
~~~

Khi bật, SQL lấy giá trị đầu tiên từ mảng. Tài liệu không bảo đảm lựa chọn đó nhất quán theo ý nghĩa nghiệp vụ. Chỉ dùng khi chấp nhận rõ ràng hành vi này; với báo cáo cần đầy đủ mọi phần tử, hãy thiết kế dữ liệu hoặc truy vấn khác.

## 3. Gọi SQL REST API

SQL REST API dùng endpoint /_sql. Có thể gửi truy vấn bằng POST với JSON body hoặc GET với tham số phù hợp. POST thường thuận tiện hơn cho câu SQL dài, tham số và cấu hình phân trang.

Ví dụ lấy các đơn hàng đã thanh toán:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 20"
}
~~~

Phản hồi JSON thường có:

- columns: tên và kiểu dữ liệu của từng cột.
- rows: các dòng kết quả; mỗi dòng là một mảng theo thứ tự cột.
- cursor: token để lấy trang kế tiếp nếu còn kết quả.

Ví dụ rút gọn:

~~~json
{
  "columns": [
    {"name": "order_id", "type": "VARCHAR"},
    {"name": "customer_id", "type": "VARCHAR"},
    {"name": "amount", "type": "DOUBLE"}
  ],
  "rows": [
    ["ORD-1001", "CUS-01", 125000.0],
    ["ORD-1002", "CUS-07", 89000.0]
  ]
}
~~~

Ví dụ response trên chỉ minh họa cấu trúc, không phải dữ liệu từ cluster thực.

### 3.1. Chọn định dạng phản hồi

Có thể chọn định dạng bằng query parameter format hoặc HTTP Accept header. Nếu gửi cả hai, format trong URL được ưu tiên.

| Format | Content type | Trường hợp sử dụng |
|---|---|---|
| json | application/json | Ứng dụng cần parse có cấu trúc |
| csv | text/csv | Xuất bảng và trao đổi với công cụ bảng tính |
| tsv | text/tab-separated-values | Dữ liệu phân tách bằng tab |
| txt | text/plain | Xem nhanh trên terminal hoặc Kibana Console |
| yaml | application/yaml | Công cụ nội bộ dùng YAML |
| cbor | application/cbor | Trao đổi nhị phân gọn |
| smile | application/smile | Định dạng nhị phân của Jackson |

Ví dụ xuất CSV:

~~~http
POST /_sql?format=csv
{
  "query": "SELECT status, COUNT(*) AS total FROM orders GROUP BY status ORDER BY total DESC"
}
~~~

Định dạng văn bản phù hợp cho người đọc. JSON hoặc định dạng nhị phân thường phù hợp hơn cho chương trình cần truy cập columns, rows và cursor.

### 3.2. Kết quả theo hàng và theo cột

Mặc định, JSON trả kết quả theo hàng: mỗi phần tử trong rows là một bản ghi. Với truy vấn phân tích có nhiều dòng và ít cột, có thể thử columnar: true:

~~~http
POST /_sql?format=json
{
  "query": "SELECT status, amount, created_at FROM orders LIMIT 100",
  "columnar": true
}
~~~

Ở chế độ columnar, một phần tử đại diện cho toàn bộ giá trị của một cột trong trang hiện tại. Chế độ này có thể giảm overhead lặp tên/định dạng theo từng hàng và thuận tiện cho xử lý vector hóa. columnar chỉ hỗ trợ với json, yaml, cbor và smile; không áp dụng cho CSV, TSV hay TXT.

## 4. Truyền tham số an toàn

Không ghép trực tiếp giá trị do người dùng nhập vào chuỗi SQL. Dùng dấu hỏi ? làm placeholder và truyền danh sách params theo đúng thứ tự.

Ví dụ:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders WHERE customer_id = ? AND amount >= ? AND status = ? ORDER BY created_at DESC",
  "params": ["CUS-01", 50000, "PAID"]
}
~~~

Placeholder giúp tách câu lệnh khỏi dữ liệu, giảm nguy cơ SQL injection và tránh phải tự escape chuỗi. Không dùng placeholder để thay tên index, tên field hay từ khóa SQL; những phần cấu trúc này phải được kiểm soát bằng allowlist ở ứng dụng.

### 4.1. Dùng Query DSL để lọc bổ sung

SQL API hỗ trợ tham số filter chứa Query DSL. Cơ chế này hữu ích khi muốn giữ phần trình bày theo SQL nhưng cần thêm một điều kiện Elasticsearch như routing filter hoặc một query DSL cụ thể.

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders ORDER BY amount DESC",
  "filter": {
    "range": {
      "amount": {
        "gte": 100000,
        "lte": 500000
      }
    }
  },
  "fetch_size": 100
}
~~~

Filter được kết hợp vào truy vấn Elasticsearch thực thi phía dưới. Đừng nhầm filter này với một mệnh đề WHERE được thêm sau khi SQL đã trả kết quả; nó là điều kiện lọc ở tầng tìm kiếm.

### 4.2. Dùng thời gian và múi giờ

SQL API có tham số time_zone để xử lý các biểu thức ngày giờ theo múi giờ ISO-8601. Mặc định là UTC (Z). Khi báo cáo theo ngày địa phương, hãy đặt múi giờ rõ ràng:

~~~http
POST /_sql?format=json
{
  "query": "SELECT DATE_TRUNC('day', created_at) AS order_day, COUNT(*) AS total FROM orders GROUP BY order_day ORDER BY order_day",
  "time_zone": "+07:00"
}
~~~

Chọn múi giờ theo nghiệp vụ báo cáo. Nếu không, các bản ghi gần nửa đêm có thể rơi vào ngày khác khi hiển thị ở múi giờ địa phương.

## 5. Phân biệt LIMIT và fetch_size

Đây là hai tham số dễ bị nhầm:

| Cơ chế | Ý nghĩa | Phạm vi |
|---|---|---|
| SQL LIMIT | Giới hạn tổng số dòng mà câu truy vấn yêu cầu trả về | Toàn bộ tập kết quả của truy vấn |
| fetch_size | Số dòng tối đa trong một response/page | Một lần lấy dữ liệu |
| page_timeout | Khoảng thời gian tối thiểu giữ scroll cursor giữa các lần lấy trang | Vòng đời cursor phân trang |
| request_timeout | Thời gian chờ trước khi request bị timeout | Một request SQL |
| keep_alive | Thời gian lưu kết quả của async hoặc saved synchronous SQL search | Kết quả truy vấn bất đồng bộ/đã lưu |

Ví dụ:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders ORDER BY order_id LIMIT 25000",
  "fetch_size": 1000
}
~~~

Trong ví dụ, truy vấn yêu cầu tối đa 25.000 dòng. Mỗi response trả tối đa 1.000 dòng, nếu còn dữ liệu thì API cấp cursor. Client cần tiếp tục gửi cursor cho đến khi hết trang.

Nếu chỉ đặt fetch_size: 1000 mà không có cursor loop, client chỉ xử lý trang đầu tiên và có thể bỏ sót các dòng còn lại. Ngược lại, tăng fetch_size quá lớn làm response nặng hơn, tăng bộ nhớ client, thời gian serialize và chi phí mạng.

## 6. Phân trang bằng cursor

SQL cursor là token opaque do Elasticsearch tạo ra để tiếp tục đọc một kết quả đã truy vấn. Cursor thường giữ trạng thái phía server, tương tự cơ chế scroll. Client không tự tạo hoặc chỉnh sửa nội dung cursor.

### 6.1. Lấy trang đầu tiên

Đặt fetch_size phù hợp và chạy truy vấn:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 12000",
  "fetch_size": 1000,
  "page_timeout": "2m"
}
~~~

Response có thể gồm columns, rows và cursor. Cursor chỉ xuất hiện khi còn trang tiếp theo. Ví dụ minh họa:

~~~json
{
  "columns": [
    {"name": "order_id", "type": "VARCHAR"},
    {"name": "customer_id", "type": "VARCHAR"},
    {"name": "amount", "type": "DOUBLE"}
  ],
  "rows": [
    ["ORD-1001", "CUS-01", 125000.0],
    ["ORD-1002", "CUS-07", 89000.0]
  ],
  "cursor": "opaque-cursor-token"
}
~~~

opaque-cursor-token là chuỗi minh họa. Trong ứng dụng thực tế, phải giữ nguyên cursor do server trả về.

### 6.2. Lấy trang kế tiếp

Gửi cursor nhận được tới cùng endpoint:

~~~http
POST /_sql?format=json
{
  "cursor": "opaque-cursor-token"
}
~~~

Response tiếp theo trả các dòng kế và cursor mới nếu vẫn còn dữ liệu. columns chỉ xuất hiện trong trang đầu tiên; client nên lưu metadata cột từ trang đầu và dùng nó để giải nghĩa các hàng ở các trang sau.

Khi request đã có cursor, API chỉ sử dụng các body parameter columnar và time_zone; những body parameter khác bị bỏ qua. Vì vậy, hãy đặt fetch_size, page_timeout và cấu hình truy vấn ở request đầu tiên. Không trông đợi có thể thay đổi kích thước trang bằng cách gửi một fetch_size mới trong request tiếp theo.

### 6.3. Nhận biết trang cuối

Khi response không còn trường cursor, client đã nhận trang cuối. Với SQL cursor, nhận trang cuối cũng đủ để Elasticsearch giải phóng trạng thái phân trang. Không cần gửi thêm request close sau khi đã nhận trang cuối.

Nếu client dừng sớm, gặp lỗi hoặc người dùng hủy export trước khi hết trang, hãy đóng cursor tường minh:

~~~http
POST /_sql/close
{
  "cursor": "opaque-cursor-token"
}
~~~

Response thành công có dạng:

~~~json
{
  "succeeded": true
}
~~~

Giải phóng cursor sớm giúp tránh giữ scroll context và tài nguyên tìm kiếm lâu hơn cần thiết.

### 6.4. Cursor trong CSV, TSV và TXT

Với định dạng JSON, YAML, CBOR và Smile, cursor nằm trong response body theo định dạng tương ứng. Với CSV, TSV và TXT, cursor được trả về trong HTTP header Cursor, không nằm trong nội dung bảng.

Client tải CSV phải đọc header này sau mỗi trang, giữ token và gửi lại ở request kế tiếp. Nếu chỉ lưu response body mà bỏ qua header, quá trình phân trang sẽ dừng sau trang đầu.

### 6.5. Cursor có thời hạn

Tham số page_timeout đặt khoảng thời gian tối thiểu giữ scroll cursor. Giá trị mặc định hiện hành của SQL API là 45 giây. Các lần fetch tiếp theo gia hạn scroll context theo thời hạn đã đặt cho cursor; hãy gửi trang kế tiếp trước khi khoảng thời gian này hết.

Nếu ứng dụng xử lý từng trang quá lâu, cursor có thể hết hạn trước khi client lấy trang kế tiếp. Hãy chọn page_timeout phù hợp với thời gian xử lý trang, đồng thời giữ thời gian này ngắn nhất có thể để không giữ tài nguyên không cần thiết.

Cursor là trạng thái tạm thời phía server, không phải checkpoint lưu bền vững. Nếu cursor hết hạn hoặc mất, client thường phải chạy lại truy vấn từ đầu. Với tác vụ xuất dữ liệu quan trọng, hãy ghi nhận tiến độ ở tầng ứng dụng hoặc chia truy vấn thành các khoảng dữ liệu có thể chạy lại.

## 7. Vòng lặp phân trang phía ứng dụng

Một client cần có vòng lặp lấy trang, xử lý dữ liệu, cập nhật cursor và đóng cursor khi bị hủy. Pseudocode:

~~~text
response = execute_sql(
    query = sql,
    fetch_size = 1000,
    page_timeout = "2m"
)

columns = response.columns
cursor = response.cursor

process(response.rows, columns)

while cursor exists:
    response = fetch_sql_page(cursor)
    process(response.rows, columns)
    cursor = response.cursor

    if export_was_cancelled:
        close_sql_cursor(cursor)
        stop
~~~

Đoạn trên mô tả luồng xử lý. Khi triển khai thật, hãy giữ token cursor mới nhất ngay sau mỗi response và bảo đảm thao tác đóng dùng token còn hiệu lực gần nhất. Nếu xử lý một trang có thể thất bại giữa chừng, cần có cơ chế idempotency hoặc checkpoint ứng dụng để tránh ghi trùng dữ liệu khi chạy lại.

### 7.1. Nguyên tắc xử lý trang

- Xử lý tuần tự nếu cần bảo toàn thứ tự kết quả.
- Chỉ chuyển sang cursor kế tiếp sau khi đã lưu hoặc xử lý xong trang hiện tại.
- Không lưu toàn bộ kết quả vào RAM nếu mục tiêu là export lớn; ghi từng trang ra file hoặc sink.
- Lưu metadata columns của trang đầu tiên.
- Đóng cursor trong nhánh lỗi, cancel hoặc người dùng rời khỏi màn hình.
- Đặt giới hạn tổng thời gian và số dòng cho tác vụ export.
- Không ghi cursor vào log công khai; xem nó như token trạng thái của truy vấn.

### 7.2. Chọn fetch_size theo kích thước dòng

Không có fetch_size tối ưu cho mọi truy vấn. Một nghìn dòng chỉ là mặc định API. Nếu mỗi dòng chứa nhiều trường văn bản lớn, 1.000 dòng có thể tạo response rất nặng. Nếu chỉ có vài cột số ngắn, có thể tăng page size để giảm số round-trip.

Để chọn page size:

1. Chạy benchmark với một page size nhỏ, ví dụ 100 hoặc 250.
2. Đo byte response, thời gian request, CPU serialize và bộ nhớ client.
3. Tăng dần page size, ví dụ 500, 1.000, 2.000.
4. Dừng khi thời gian xử lý trang hoặc kích thước response bắt đầu ảnh hưởng độ ổn định.
5. Đặt ngưỡng thấp hơn điểm bão hòa để dự phòng các dòng có payload lớn bất thường.

## 8. Truy vấn bất đồng bộ cho báo cáo lâu

Cursor giải quyết việc lấy nhiều trang của một kết quả. Nó không tự làm cho một truy vấn tốn nhiều thời gian trở thành bất đồng bộ. Với truy vấn SQL có thể mất lâu, dùng wait_for_completion_timeout để Elasticsearch chờ trong một khoảng thời gian; nếu chưa xong, truy vấn chuyển thành async.

Ví dụ:

~~~http
POST /_sql?format=json
{
  "query": "SELECT status, COUNT(*) AS total FROM orders GROUP BY status ORDER BY total DESC",
  "fetch_size": 100,
  "wait_for_completion_timeout": "2s",
  "keep_alive": "1h"
}
~~~

Nếu chưa hoàn tất sau 2 giây, response trả id, is_running và is_partial. Khi is_running và is_partial đều là false, truy vấn đã hoàn tất với kết quả đầy đủ. Nếu is_partial vẫn là true, không được coi dữ liệu là báo cáo hoàn chỉnh.

Kiểm tra trạng thái:

~~~http
GET /_sql/async/status/ASYNC_SEARCH_ID
~~~

Lấy kết quả:

~~~http
GET /_sql/async/ASYNC_SEARCH_ID?format=json&wait_for_completion_timeout=2s
~~~

Khi cần thay đổi thời gian lưu kết quả, có thể gửi keep_alive ở request đầu hoặc request lấy kết quả. Mặc định hiện hành là 5 ngày cho async hoặc saved synchronous search. Khi không cần kết quả nữa, xóa search:

~~~http
DELETE /_sql/async/delete/ASYNC_SEARCH_ID
~~~

Nếu truy vấn vẫn đang chạy, thao tác delete sẽ hủy truy vấn. Async search và cursor là hai cơ chế khác nhau:

| Nhu cầu | Cơ chế |
|---|---|
| Lấy trang tiếp theo của cùng một result set | SQL cursor |
| Không muốn HTTP request đầu phải chờ truy vấn lâu | Async SQL search |
| Giữ kết quả async/synchronous đã lưu trong một khoảng thời gian | keep_alive |
| Giữ trạng thái scroll giữa hai lần fetch cursor | page_timeout |

Không dùng keep_alive để thay cho page_timeout. Hai tham số quản lý hai loại trạng thái khác nhau.

## 9. Giới hạn kết quả và biểu diễn

SQL API có nhiều giới hạn ở các tầng khác nhau. Cần xác định giới hạn đến từ câu truy vấn, SQL engine, Elasticsearch, REST response hay driver hiển thị.

### 9.1. Giới hạn tổng số dòng

SQL LIMIT là cách rõ ràng để giới hạn tổng số dòng cần trả về:

~~~sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 500;
~~~

Nếu nghiệp vụ chỉ cần top N, hãy dùng LIMIT thay vì truy vấn toàn bộ rồi cắt kết quả ở giao diện. Cursor giúp đọc một result set theo trang; nó không loại bỏ giới hạn của phép toán SQL hoặc làm truy vấn nhẹ hơn.

### 9.2. Giới hạn query length

SQL parser có giới hạn độ dài câu truy vấn. Setting xpack.sql.max_query_length có giá trị mặc định hiện hành là 1.000.000 ký tự. Truy vấn dài hơn bị từ chối trước khi parse. Giới hạn này giúp tránh parser giữ lượng bộ nhớ quá lớn khi xử lý SQL đầu vào.

Không nên tăng setting chỉ để nhét hàng nghìn giá trị literal vào IN (...). Hãy dùng params, chia tập dữ liệu hoặc lưu điều kiện lọc thành dữ liệu có thể truy vấn hiệu quả.

### 9.3. Sắp xếp kết quả aggregation

Khi SQL dùng GROUP BY, Elasticsearch SQL sử dụng composite aggregation để hỗ trợ duyệt các bucket. Composite aggregation có giới hạn về cách sắp xếp: thứ tự tự nhiên gắn với key của bucket. Nếu cần ORDER BY theo giá trị aggregate, SQL có thể phải sắp xếp phía client.

Sắp xếp theo aggregate có giới hạn an toàn về số nhóm để kiểm soát bộ nhớ; tài liệu SQL nêu giới hạn 10.000 entry cho trường hợp ordering theo aggregation và khuyến nghị dùng LIMIT hoặc TOP để lấy top N. Tài liệu cũng mô tả một ngưỡng bảo vệ cao hơn cho client-side sorting. Hãy thiết kế báo cáo có LIMIT rõ ràng thay vì dựa vào các ngưỡng nội bộ này.

Ví dụ:

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY total DESC
LIMIT 20;
~~~

ORDER BY theo aggregate chỉ hỗ trợ biểu thức aggregate đơn giản trong phạm vi SQL quy định. Các biểu thức scalar hoặc phép toán kết hợp nhiều aggregate có thể không được chấp nhận làm khóa sắp xếp.

### 9.4. Giới hạn aggregation buckets

Nếu truy vấn tạo nhiều bucket, giới hạn bucket của Elasticsearch cũng có thể tác động tới kết quả. Cluster setting search.max_buckets giới hạn số aggregation bucket tối đa trong một response; giá trị mặc định hiện hành là 65.536. Khi vượt ngưỡng, Elasticsearch trả lỗi.

Đừng tăng search.max_buckets như cách xử lý mặc định. Hãy giảm cardinality, thu hẹp thời gian, dùng composite aggregation/cursor khi phù hợp và chỉ trả những nhóm thực sự cần.

### 9.5. Giới hạn hiển thị của driver

SQL JDBC/ODBC driver có cấu hình riêng như page size, page length (MB), query timeout hoặc varchar limit. Các giới hạn này không nhất thiết là giới hạn của SQL REST API.

Ví dụ, ODBC có thể từ chối một HTTP page quá lớn theo giới hạn page length (MB); đây là giới hạn body của một page, không phải tổng dung lượng dữ liệu của cả truy vấn. Varchar limit có thể cắt chuỗi dài theo cấu hình driver. Vì vậy, khi REST API trả đủ dữ liệu nhưng BI tool chỉ hiển thị một phần, hãy kiểm tra cấu hình driver và ứng dụng trước khi thay đổi cluster.

## 10. Giới hạn về mapping và ngữ nghĩa dữ liệu

Elasticsearch SQL hỗ trợ nhiều kiểu dữ liệu, nhưng không thể biểu diễn mọi cấu trúc Elasticsearch như một bảng quan hệ thông thường.

### 10.1. Field nhiều giá trị

Như đã trình bày, field có thể chứa nhiều giá trị mà mapping không khai báo riêng array. Mặc định SQL báo lỗi khi một giá trị trả về có nhiều phần tử. field_multi_value_leniency: true lấy phần tử đầu tiên mà không cam kết tính nhất quán.

Không dùng leniency khi số liệu cần phản ánh đầy đủ tất cả phần tử, ví dụ tags, danh sách sản phẩm hoặc nhiều địa chỉ email.

### 10.2. Nested field

SQL có thể tham chiếu sub-field bên trong nested field theo đường dẫn:

~~~sql
SELECT department.name.keyword
FROM employees;
~~~

Tuy nhiên, SQL có giới hạn với nhiều nested field cùng lúc, nested lồng nhiều cấp và việc dùng scalar function trên nested field trong WHERE hoặc ORDER BY. Khi cần quan hệ nested phức tạp, hãy dùng Query DSL nested query hoặc thiết kế projection phù hợp.

Khi SELECT nested field, phân trang có thể trả ít nhất số lượng bản ghi tương ứng page size vì pagination diễn ra trên root nested document, không phải trên từng inner hit. Không giả định số dòng trả về luôn bằng đúng fetch_size trong trường hợp này.

### 10.3. Normalized keyword

Field keyword có normalizer không được hỗ trợ như field exact thông thường trong Elasticsearch SQL. Nếu truy vấn cần so sánh chuỗi không phân biệt hoa thường hoặc chuẩn hóa, kiểm tra cách mapping và cân nhắc tạo một multi-field keyword phù hợp cho SQL.

## 11. Kiểm tra SQL được dịch thành Query DSL

Khi một truy vấn SQL chạy chậm hoặc trả kết quả khác kỳ vọng, dùng SQL Translate API để xem Query DSL mà SQL engine tạo ra:

~~~http
POST /_sql/translate
{
  "query": "SELECT status, COUNT(*) AS total FROM orders WHERE amount >= 100000 GROUP BY status ORDER BY total DESC LIMIT 10",
  "fetch_size": 10
}
~~~

API trả về request Query DSL tương ứng. Có thể kiểm tra:

- Field được chọn và cách SQL ánh xạ multi-field.
- Điều kiện WHERE được dịch thành query/filter nào.
- GROUP BY thành aggregation nào.
- ORDER BY và LIMIT ảnh hưởng ra sao.
- Có script, runtime field hoặc sort tốn kém nào xuất hiện không.

Translate API giúp giải thích cách SQL được thực thi, nhưng response được dịch không phải kết quả dữ liệu. Nó cũng không thay thế việc đo query trên cluster thực tế.

## 12. Timeout, partial results và tính đầy đủ

SQL API có các tham số liên quan tới timeout:

| Tham số | Ý nghĩa |
|---|---|
| request_timeout | Thời gian tối đa một request SQL được chờ trước khi lỗi; mặc định hiện hành là 90 giây |
| page_timeout | Thời gian giữ cursor scroll giữa các lần fetch; mặc định hiện hành là 45 giây |
| wait_for_completion_timeout | Thời gian chờ đồng bộ trước khi chuyển một truy vấn dài sang async |
| keep_alive | Thời gian lưu kết quả async hoặc saved synchronous search |

allow_partial_search_results mặc định là false. Nếu đặt true, SQL API có thể trả kết quả một phần khi shard timeout hoặc shard failure. Điều này hữu ích cho một số dashboard chấp nhận thiếu dữ liệu tạm thời, nhưng báo cáo tài chính hoặc đối soát cần xác nhận kết quả đầy đủ.

Với async SQL, kiểm tra cả is_running và is_partial. Một search đã ngừng chạy nhưng is_partial: true vẫn là kết quả thiếu do lỗi hoặc timeout.

Không tăng mọi timeout cùng lúc. Trước hết, kiểm tra query plan, số shard, mapping, độ chọn lọc của filter, aggregation cardinality và tài nguyên node. Timeout dài chỉ làm request giữ tài nguyên lâu hơn nếu nguyên nhân gốc vẫn còn.

## 13. Tối ưu truy vấn và response

### 13.1. Chỉ chọn cột cần dùng

Tránh SELECT * trong export lớn nếu chỉ cần vài cột. Chọn cột rõ ràng giúp giảm dữ liệu cần đọc, serialize, truyền qua mạng và lưu ở client.

~~~sql
SELECT order_id, status, amount, created_at
FROM orders
WHERE created_at >= '2026-01-01'
  AND created_at < '2026-02-01'
LIMIT 10000;
~~~

### 13.2. Lọc sớm và thu hẹp phạm vi

Đưa điều kiện thời gian, trạng thái hoặc tenant vào WHERE. Nếu cần điều kiện Query DSL, dùng filter để giới hạn tài liệu trước khi SQL thực hiện phần trình bày và aggregate.

### 13.3. Aggregate tại Elasticsearch

Nếu mục tiêu chỉ là tổng hợp theo trạng thái hoặc ngày, hãy dùng GROUP BY và aggregate trong SQL thay vì tải hàng triệu document về client rồi tính lại.

~~~sql
SELECT status, COUNT(*) AS order_count, SUM(amount) AS revenue
FROM orders
WHERE created_at >= '2026-01-01'
GROUP BY status
ORDER BY revenue DESC
LIMIT 20;
~~~

### 13.4. Chọn định dạng phù hợp

- Dùng JSON cho ứng dụng cần đọc cấu trúc và cursor trong body.
- Dùng CSV khi xuất file, nhưng nhớ lấy cursor từ HTTP header.
- Dùng columnar: true khi client xử lý theo cột và format hỗ trợ.
- Dùng CBOR hoặc Smile khi cả hai đầu hỗ trợ định dạng nhị phân và cần giảm overhead văn bản.

### 13.5. Kiểm soát tải export

Một dashboard có thể tạo nhiều truy vấn lớn cùng lúc. Đặt giới hạn đồng thời ở tầng ứng dụng, giới hạn số dòng export, page size, thời gian chạy và số lần retry. Dùng hàng đợi hoặc job nền cho tác vụ export dài; tránh giữ HTTP request người dùng mở trong nhiều phút.

## 14. Bảo mật SQL API

SQL API yêu cầu quyền read trên index được truy vấn. Tài khoản dành cho báo cáo nên chỉ được đọc các index cần thiết.

Các nguyên tắc:

- Dùng role chỉ có read và giới hạn index pattern.
- Dùng API key hoặc user riêng cho từng ứng dụng tích hợp.
- Dùng bind parameters thay cho ghép chuỗi SQL.
- Allowlist index, field và loại truy vấn ở tầng ứng dụng.
- Không cho người dùng nhập tự do tên index hoặc câu lệnh SQL tùy ý nếu họ không phải người vận hành tin cậy.
- Giới hạn page size, số dòng, timeout và số truy vấn đồng thời.
- Kiểm tra DLS/FLS nếu ứng dụng cần giới hạn dữ liệu theo tenant hoặc vai trò.
- Bảo vệ cursor và async search ID khỏi log hoặc URL công khai.

SQL là giao diện truy vấn; quyền thực tế vẫn dựa trên Elasticsearch security. Không cấp cluster privilege rộng chỉ để một ứng dụng chạy được câu SELECT.

## 15. Tích hợp với JDBC và ODBC

Ngoài REST API, Elasticsearch cung cấp JDBC và ODBC driver để công cụ BI kết nối bằng giao thức SQL quen thuộc.

Một số điểm cần kiểm tra khi cấu hình:

- Driver version phải tương thích với phiên bản Elasticsearch.
- Endpoint và chứng chỉ TLS phải được cấu hình đúng.
- User/API key cần privilege read trên index.
- Query timeout phù hợp với thời gian báo cáo.
- Page size phù hợp với kích thước dòng.
- Page length (MB) đủ cho response lớn nhưng không quá cao.
- Varchar limit không làm cắt chuỗi quan trọng.

Nếu báo cáo bị thiếu dòng, phân biệt lỗi ở SQL REST API, driver và giao diện BI. Hãy thử cùng câu truy vấn qua REST với JSON và cursor để xác định giới hạn xuất phát từ đâu.

## 16. Bài thực hành: xuất báo cáo đơn hàng theo cursor

### Mục tiêu

Chạy một truy vấn SQL trả nhiều trang, lưu kết quả từng trang, xử lý cursor cuối cùng và kiểm tra hành vi khi hủy export giữa chừng.

### Chuẩn bị

- Elasticsearch có index orders với order_id, customer_id, status, amount và created_at.
- Tài khoản chỉ có quyền đọc index orders.
- Công cụ gọi REST API như Kibana Console hoặc curl.
- Bộ dữ liệu có nhiều hơn một trang kết quả.

### Các bước thực hiện

1. Dùng DESCRIBE orders để kiểm tra field và kiểu dữ liệu.
2. Chạy truy vấn tổng hợp trạng thái với GROUP BY và LIMIT.
3. Chạy truy vấn chi tiết có LIMIT đủ lớn và fetch_size nhỏ, ví dụ 100.
4. Lưu columns từ response đầu tiên.
5. Gửi cursor để lấy trang thứ hai và các trang tiếp theo.
6. Ghi từng trang vào file hoặc sink thay vì giữ toàn bộ kết quả trong RAM.
7. Tiếp tục đến khi response không còn cursor.
8. Chạy lại thử nghiệm và đóng cursor giữa chừng bằng /_sql/close.
9. Thử format CSV và đọc cursor từ HTTP header.
10. Đo thời gian, số request, byte response và bộ nhớ client với các fetch_size khác nhau.

### Truy vấn mẫu

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = ? ORDER BY created_at DESC LIMIT 2500",
  "params": ["PAID"],
  "fetch_size": 100,
  "page_timeout": "2m"
}
~~~

### Kết quả cần xác nhận

- Client nhận đúng metadata cột ở trang đầu.
- Mỗi trang tiếp theo được lấy bằng cursor mới nhất.
- Tổng số dòng xử lý khớp với kết quả truy vấn trong cùng điều kiện.
- Trang cuối không còn cursor.
- Khi hủy giữa chừng, cursor được đóng.
- CSV cursor được đọc từ header thay vì body.
- Page size lớn hơn làm giảm số request nhưng tăng byte mỗi response.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chỉ nhận được 1.000 dòng | Client chưa tiếp tục bằng cursor hoặc fetch_size đang là mặc định | Đọc cursor và lặp đến trang cuối |
| Response CSV không có cursor trong body | Cursor nằm trong HTTP header Cursor | Đọc header và gửi cursor ở request kế |
| Cursor hết hạn | Client xử lý trang quá lâu hoặc bỏ lỡ page_timeout | Giảm thời gian xử lý trang, tăng page_timeout hợp lý hoặc chia truy vấn |
| No cursor found hoặc cursor không hợp lệ | Token cũ, hết hạn hoặc bị sửa | Chạy lại truy vấn và giữ nguyên cursor mới nhất |
| Field trả về nhiều giá trị gây lỗi | SQL không xử lý array theo cách ứng dụng mong đợi | Kiểm tra mapping; chỉ bật leniency khi chấp nhận lấy phần tử đầu |
| GROUP BY ... ORDER BY aggregate thất bại | Vượt ngưỡng nhóm/sắp xếp hoặc dùng biểu thức không hỗ trợ | Thêm LIMIT, giảm cardinality và đơn giản hóa biểu thức |
| Báo cáo thiếu một số shard | Shard timeout/failure và partial results | Kiểm tra allow_partial_search_results, shard health và is_partial |
| Truy vấn bị timeout | Filter rộng, aggregate lớn hoặc cluster thiếu tài nguyên | Dùng Translate API, thu hẹp điều kiện và tối ưu mapping |
| Ứng dụng hiển thị ít dòng hơn REST API | Driver page size, page length hoặc giao diện có giới hạn | Kiểm tra JDBC/ODBC và cấu hình ứng dụng |
| Chuỗi bị cắt khi dùng ODBC | Varchar limit của driver thấp | Điều chỉnh driver limit và xác nhận kích thước response |
| Async search không lấy được kết quả | ID hết hạn hoặc không đúng user gửi truy vấn | Kiểm tra keep_alive, identity và trạng thái async |

## 18. Checklist đưa vào vận hành

- [ ] Đã xác định Elasticsearch SQL hay ES|QL đang được sử dụng.
- [ ] Đã kiểm tra mapping và kiểu dữ liệu bằng metadata API.
- [ ] Câu SQL dùng bind parameters cho giá trị đầu vào.
- [ ] Chỉ chọn field cần thiết, có filter và LIMIT phù hợp.
- [ ] fetch_size được chọn theo kích thước response thực tế.
- [ ] Client xử lý cursor cho tới khi hết trang.
- [ ] Cursor được đóng khi tác vụ bị hủy hoặc lỗi.
- [ ] Client CSV/TSV/TXT đọc cursor từ HTTP header.
- [ ] page_timeout, request_timeout và keep_alive được hiểu đúng mục đích.
- [ ] Async search kiểm tra cả is_running và is_partial.
- [ ] Các giới hạn aggregation, nested, array và query length đã được đánh giá.
- [ ] JDBC/ODBC page size và page length phù hợp với workload.
- [ ] Role/API key chỉ có quyền đọc cần thiết.
- [ ] Có giới hạn số export đồng thời, thời gian chạy và tổng số dòng.
- [ ] Có dashboard theo dõi lỗi, timeout, dung lượng response và thời gian truy vấn.

## 19. Tài liệu tham khảo

- [Elasticsearch SQL overview](https://www.elastic.co/docs/reference/query-languages/sql) — tổng quan SQL, REST, JDBC, ODBC và ngôn ngữ.
- [SQL REST API overview](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-overview) — gửi truy vấn SQL qua REST.
- [Paginating through a large response](https://www.elastic.co/docs/reference/query-languages/sql/sql-pagination) — lấy trang kế bằng cursor và đóng cursor.
- [SQL response data formats](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-format) — JSON, CSV, TSV, TXT, YAML và định dạng nhị phân.
- [Passing parameters to a query](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-params) — placeholder và bind parameters.
- [Filtering using Elasticsearch Query DSL](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-filtering) — kết hợp Query DSL filter.
- [Run an async SQL search](https://www.elastic.co/docs/reference/query-languages/sql/sql-async) — truy vấn bất đồng bộ và lưu kết quả.
- [SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations) — giới hạn nested, array, aggregation và query.
- [Get SQL search results API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-sql-query) — tham số REST, fetch size, timeout và response.
- [Clear an SQL search cursor API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-sql-clear-cursor) — giải phóng cursor.
- [SQL Translate API](https://www.elastic.co/docs/reference/query-languages/sql/sql-translate) — xem Query DSL được sinh ra từ SQL.
- [SQL JDBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-jdbc) — kết nối qua JDBC.
- [SQL ODBC setup](https://www.elastic.co/docs/reference/query-languages/sql/sql-odbc-setup) — cấu hình ODBC và giới hạn page.

API và giới hạn có thể thay đổi theo phiên bản Elasticsearch hoặc driver. Trước khi thay đổi cấu hình production, hãy kiểm tra tài liệu đúng phiên bản và đo lại bằng dữ liệu có kích thước đại diện.
