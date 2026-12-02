# ES|QL, pipeline xử lý và các lệnh nguồn-lọc-tổng hợp

Elasticsearch Query Language (ES|QL) là ngôn ngữ truy vấn dạng pipeline của Elasticsearch. Truy vấn bắt đầu bằng lệnh nguồn để lấy dữ liệu, sau đó nối các lệnh xử lý bằng ký tự pipe (|). Mỗi lệnh nhận bảng kết quả từ bước trước rồi lọc hàng, tạo cột, đổi tên, làm giàu hoặc tổng hợp dữ liệu. Kết quả cuối cùng là một bảng phù hợp cho điều tra, báo cáo và trực quan hóa.

ES|QL hữu ích khi cần phân tích log, metric, event hoặc dữ liệu nghiệp vụ mà không phải tải toàn bộ document về ứng dụng để xử lý. Bài học này tập trung vào ba nhóm lệnh nền tảng: **nguồn dữ liệu** với FROM và ROW, **lọc và biến đổi** với WHERE, EVAL, KEEP, DROP, RENAME, và **tổng hợp** với STATS cùng các hàm COUNT, SUM, AVG, PERCENTILE. Các lệnh xử lý chuỗi, làm giàu, join và giới hạn kết quả được giới thiệu để hoàn thiện pipeline thực tế.

ES|QL xuất hiện ở Elasticsearch 8.11 dưới dạng Technical Preview và đạt Generally Available (GA) từ 8.14. Ngôn ngữ, command và function tiếp tục được bổ sung qua các phiên bản. Khi triển khai trên cluster cụ thể, hãy dùng tài liệu đúng phiên bản thay vì mặc định mọi lệnh trong tài liệu current đều có sẵn trên cluster cũ.

## 1. ES|QL hoạt động theo mô hình pipeline

Một truy vấn có cấu trúc:

~~~text
query-directive
source-command
| processing-command-1
| processing-command-2
~~~

- **Query directive** là phần tùy chọn, dùng để đặt thiết lập cho truy vấn, ví dụ múi giờ.
- **Source command** bắt buộc phải có và tạo bảng đầu vào.
- **Processing command** nhận bảng hiện tại, rồi thay đổi hàng, cột hoặc giá trị.
- **Pipe** chuyển kết quả của lệnh trước sang lệnh sau.

Ví dụ:

~~~esql
FROM sample_data
| WHERE response >= 500
| KEEP @timestamp, client_ip, response, message
| SORT @timestamp DESC
| LIMIT 20
~~~

Truy vấn lấy document từ index, giữ những hàng có response từ 500 trở lên, chọn bốn cột cần thiết, sắp xếp mới nhất trước rồi trả tối đa 20 hàng.

Thứ tự lệnh thể hiện ý nghĩa logic. LIMIT trước STATS làm phép tổng hợp chỉ nhìn thấy những hàng đã bị giới hạn; LIMIT sau STATS chỉ giới hạn số nhóm được trả về. Elasticsearch có optimizer để đẩy một số phép lọc hoặc phép chiếu xuống gần nguồn dữ liệu hơn, nhưng không nên dựa vào optimizer để thay đổi ý nghĩa pipeline.

## 2. Chuẩn bị dữ liệu thực hành

Các ví dụ dùng tập log có cấu trúc gần với Elastic Common Schema (ECS). Giả sử index pattern là logs-* và có các trường:

| Trường | Kiểu mapping minh họa | Ý nghĩa |
|---|---|---|
| @timestamp | date | Thời điểm phát sinh event |
| service.name | keyword | Tên service |
| event.dataset | keyword | Nhóm dữ liệu |
| event.duration | long | Thời lượng xử lý, nanosecond theo ECS |
| http.response.status_code | integer | HTTP status code |
| client.ip | ip | Địa chỉ IP phía client |
| user.name | keyword | Tài khoản người dùng |
| message | text | Nội dung log đã được phân tích |

Khi truy vấn nhiều index, cùng một field nên có cùng kiểu mapping ở tất cả index. Nếu một field có kiểu khác nhau giữa các index, cần chuyển kiểu tường minh trước khi sử dụng. ES|QL cũng cần cấu hình _source phù hợp; index tắt hoàn toàn _source không thuộc cấu hình được ES|QL hỗ trợ.

## 3. Source command: chọn dữ liệu đầu vào

### 3.1. FROM: đọc index, data stream, alias hoặc view

FROM là lệnh nguồn thường dùng nhất. Nó nhận tên index, data stream, alias hoặc view; có thể dùng wildcard và date math. Mỗi hàng trong bảng kết quả tương ứng với một document, mỗi cột tương ứng với một field.

~~~esql
FROM logs-*
~~~

Truy vấn đọc các index khớp với pattern logs-*. Nếu hệ thống chia log theo ngày, pattern có thể khớp nhiều index như logs-2026.11.28 và logs-2026.11.29.

Có thể lấy metadata field được hỗ trợ:

~~~esql
FROM logs-* METADATA _id, _index
| KEEP _index, _id, @timestamp, service.name, message
| LIMIT 10
~~~

METADATA cho phép lấy thông tin như _id hoặc _index. Chỉ yêu cầu metadata thực sự cần dùng vì mỗi cột bổ sung làm tăng lượng dữ liệu cần truyền và hiển thị.

FROM cũng có thể đọc nhiều nguồn hoặc dùng subquery để xử lý riêng từng nguồn trước khi hợp nhất kết quả. Đây là chủ đề nâng cao; với pipeline cơ bản, nên bắt đầu bằng một index pattern rõ ràng.

### 3.2. ROW: tạo bảng nhỏ từ giá trị

ROW tạo một hàng với các cột được khai báo trực tiếp. Lệnh này hữu ích khi thử biểu thức, kiểm tra hàm hoặc tái tạo tình huống mà chưa cần index.

~~~esql
ROW service = "checkout", status = 503, duration_ms = 812.5
~~~

Có thể tạo nhiều giá trị trong một cột:

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
~~~

ROW không đọc document từ Elasticsearch; nó tạo dữ liệu đầu vào ngay trong truy vấn.

### 3.3. Những source command khác

Ngoài FROM và ROW, ES|QL còn có các source command chuyên biệt như SHOW, TS và PROMQL. SHOW dùng để xem một số thông tin hệ thống; TS và PROMQL phục vụ truy vấn dữ liệu time-series theo semantics riêng. Khi làm việc với index log hoặc document thông thường, FROM là điểm bắt đầu phù hợp nhất.

## 4. WHERE: lọc hàng theo điều kiện

WHERE chỉ giữ những hàng mà biểu thức điều kiện trả về TRUE. Hàng có kết quả FALSE hoặc NULL đều bị loại.

### 4.1. Lọc theo giá trị

~~~esql
FROM logs-*
| WHERE service.name == "checkout"
  AND http.response.status_code >= 500
~~~

Có thể kết hợp AND, OR, NOT, so sánh số, so sánh chuỗi, toán tử IN và các biểu thức hàm.

~~~esql
FROM logs-*
| WHERE http.response.status_code IN (400, 401, 403, 404, 500, 503)
| KEEP @timestamp, service.name, http.response.status_code, message
| SORT @timestamp DESC
| LIMIT 100
~~~

### 4.2. Lọc theo thời gian

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
  AND @timestamp < NOW()
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 100
~~~

NOW() trả về thời điểm hiện tại. Có thể kết hợp với các time span như seconds, minutes, hours hoặc days để tạo khoảng thời gian tương đối. Nếu báo cáo dùng múi giờ nghiệp vụ, hãy xác định timezone thay vì giả định mọi giá trị hiển thị đều là giờ địa phương.

### 4.3. Tìm kiếm toàn văn bằng MATCH

WHERE có thể dùng MATCH để tìm nội dung trên field text:

~~~esql
FROM logs-*
| WHERE MATCH(message, "connection timeout")
  AND @timestamp >= NOW() - 1 hour
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 50
~~~

MATCH thực hiện full-text match tương tự match query trong Query DSL. Với tìm kiếm cụm từ, có thể dùng MATCH_PHRASE. LIKE phù hợp với pattern matching đơn giản, nhưng không thay thế full-text search: LIKE so khớp pattern trên giá trị và có semantics khác analyzer.

Đối với tìm kiếm trên field đã được index, MATCH và một số full-text function cần nằm trong WHERE ngay sau FROM hoặc đủ gần để optimizer đẩy xuống phần truy vấn index. Nếu đặt STATS hoặc một lệnh làm thay đổi bảng trước đó, full-text search trên field indexed có thể không còn hợp lệ. Hãy lọc full-text sớm trong pipeline.

### 4.4. NULL và điều kiện loại trừ

ES|QL dùng logic ba giá trị: TRUE, FALSE và NULL. NULL có thể xuất hiện khi document thiếu field, field có giá trị null hoặc field không được map trong một số index.

~~~esql
FROM logs-*
| WHERE user.name IS NULL
| KEEP @timestamp, service.name, user.name, message
| LIMIT 20
~~~

Điều kiện WHERE user.name != "anonymous" cũng loại hàng có user.name là NULL. Nếu muốn giữ cả hàng thiếu user.name, cần viết rõ:

~~~esql
FROM logs-*
| WHERE user.name != "anonymous" OR user.name IS NULL
~~~

Dùng IS NULL và IS NOT NULL để kiểm tra giá trị thiếu. Có thể dùng COALESCE để thay NULL bằng giá trị mặc định:

~~~esql
FROM logs-*
| EVAL actor = COALESCE(user.name, "unknown")
| KEEP @timestamp, actor, service.name
| LIMIT 20
~~~

## 5. EVAL: tạo và biến đổi cột

EVAL thêm một hoặc nhiều cột được tính từ literal, field, toán tử hoặc function. Đây là lệnh chính để chuẩn hóa dữ liệu ngay trong truy vấn.

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0
| KEEP @timestamp, service.name, event.duration, duration_ms
| LIMIT 20
~~~

event.duration theo ECS được tính bằng nanosecond; chia cho một triệu để chuyển sang millisecond. Dùng số thực 1000000.0 để phép chia cho kết quả có phần thập phân.

Có thể tạo nhiều cột trong một lệnh:

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0,
       is_error = http.response.status_code >= 500,
       status_family = http.response.status_code / 100
| KEEP @timestamp, service.name, duration_ms, is_error, status_family
| LIMIT 20
~~~

Các biểu thức trong cùng lệnh EVAL có thể tham chiếu cột được định nghĩa ở phía trước trong lệnh đó. Nếu tên cột mới trùng với cột đang có, cột cũ bị thay thế. Hãy chọn tên rõ nghĩa để tránh vô tình ghi đè field gốc.

### 5.1. Chuyển kiểu dữ liệu

Dùng cast hoặc các hàm chuyển kiểu để chuẩn hóa dữ liệu:

~~~esql
ROW raw_status = "503", raw_duration = "812.5"
| EVAL status_code = TO_INTEGER(raw_status),
       duration_ms = TO_DOUBLE(raw_duration)
| KEEP status_code, duration_ms
~~~

Có thể dùng toán tử cast ::TYPE khi kiểu đích đã rõ:

~~~esql
ROW raw_status = "503"
| EVAL status_code = raw_status::INTEGER
~~~

Chuyển kiểu có thể thất bại nếu dữ liệu không đúng định dạng. Khi đọc dữ liệu không đồng nhất, cần kiểm tra NULL hoặc warning và xử lý bằng hàm chuyển đổi phù hợp.

## 6. KEEP, DROP và RENAME: định hình bảng kết quả

### 6.1. KEEP: chỉ giữ các cột cần thiết

~~~esql
FROM logs-*
| KEEP @timestamp, service.name, http.response.status_code, message
~~~

KEEP kiểm soát cột đầu ra và thứ tự cột. Có thể dùng wildcard để chọn nhóm field, nhưng trong báo cáo hoặc API công khai nên ưu tiên danh sách field rõ ràng.

### 6.2. DROP: loại bỏ cột

~~~esql
FROM logs-*
| DROP message, user.name
| LIMIT 20
~~~

DROP hữu ích khi nguồn có nhiều field nhưng một số field không cần cho các bước sau. Nếu wildcard không khớp field nào, truy vấn có thể báo lỗi tùy cấu hình unmapped_fields.

### 6.3. RENAME: đổi tên cột

~~~esql
FROM logs-*
| RENAME service.name AS service
| RENAME http.response.status_code AS status
| KEEP @timestamp, service, status, message
| LIMIT 20
~~~

Đổi tên giúp bảng dễ đọc hơn, nhất là khi dữ liệu nguồn dùng tên field lồng theo ECS. Nếu tên mới đã tồn tại, cột đích có thể bị thay thế; hãy tránh đặt tên trùng ngoài ý muốn.

## 7. SORT và LIMIT: sắp xếp và giới hạn kết quả

SORT sắp xếp hàng theo một hoặc nhiều biểu thức:

~~~esql
FROM logs-*
| SORT @timestamp DESC, service.name ASC
| LIMIT 100
~~~

Mặc định, NULL được xem là lớn hơn các giá trị khác: khi sort tăng dần, NULL ở cuối; khi sort giảm dần, NULL ở đầu. Có thể chỉ định NULLS FIRST hoặc NULLS LAST.

LIMIT giới hạn số hàng đầu ra:

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
| SORT event.duration DESC
| LIMIT 10
~~~

Đây là mẫu tìm 10 request lỗi có duration lớn nhất. SORT phải đứng trước LIMIT nếu mục tiêu là lấy top 10 theo tiêu chí đó. Đặt LIMIT trước SORT sẽ chỉ sắp xếp một tập con đã bị giới hạn và có thể cho kết quả khác.

Trong cấu hình mặc định hiện hành, ES|QL trả tối đa 1.000 hàng nếu không có LIMIT rõ ràng. LIMIT có thể nâng số hàng lên đến 10.000 theo giới hạn mặc định; cluster setting có thể thay đổi các ngưỡng này. Đây là giới hạn số hàng trả về, không phải giới hạn số document được xử lý. Một truy vấn STATS vẫn có thể đọc và tổng hợp toàn bộ tập dữ liệu rồi mới trả các nhóm kết quả.

## 8. STATS: tổng hợp dữ liệu

STATS là lệnh cốt lõi để biến bảng document thành bảng thống kê. Nó có thể tính nhiều aggregate trong một lần chạy và tùy chọn nhóm theo một hoặc nhiều biểu thức BY.

### 8.1. Tổng hợp toàn bộ tập dữ liệu

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
| STATS requests = COUNT(*),
        avg_duration = AVG(event.duration),
        max_duration = MAX(event.duration)
~~~

Không có BY, STATS trả một hàng chứa các giá trị tổng hợp trên toàn bộ dữ liệu đầu vào. COUNT(*) đếm số hàng; COUNT(field) đếm số giá trị có mặt của field. SUM cộng giá trị số; AVG tính trung bình; MIN và MAX lấy giá trị nhỏ nhất/lớn nhất.

### 8.2. Nhóm bằng BY

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
| STATS requests = COUNT(*),
        avg_duration_ms = AVG(event.duration) / 1000000.0
  BY service.name
| SORT requests DESC
| LIMIT 20
~~~

Mỗi service.name tạo một nhóm. Kết quả có một hàng cho mỗi service và các aggregate tương ứng. Các field không nằm trong biểu thức nhóm hoặc aggregate sẽ không còn trong bảng sau STATS.

Có thể nhóm theo nhiều field:

~~~esql
FROM logs-*
| STATS requests = COUNT(*)
  BY service.name, http.response.status_code
| SORT service.name, http.response.status_code
~~~

Nhóm theo nhiều field làm số nhóm tăng theo số tổ hợp giá trị. Với field cardinality cao, số nhóm lớn có thể tiêu thụ nhiều bộ nhớ và thời gian xử lý.

### 8.3. Aggregate có điều kiện

STATS cho phép đặt WHERE riêng cho từng aggregate. Điều này hữu ích khi cần nhiều chỉ số từ cùng một tập dữ liệu:

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS total = COUNT(*),
        server_errors = COUNT(*) WHERE http.response.status_code >= 500,
        client_errors = COUNT(*) WHERE http.response.status_code >= 400
  BY service.name
| EVAL server_error_rate = ROUND(server_errors * 100.0 / total, 2)
| SORT server_error_rate DESC
~~~

WHERE nằm trước STATS lọc hàng đầu vào cho tất cả aggregate và quyết định những nhóm nào còn xuất hiện. WHERE gắn với một aggregate chỉ lọc các hàng dùng cho aggregate đó; nó không lọc các aggregate khác và không loại nhóm khỏi kết quả. Hai cách này có semantics khác nhau.

### 8.4. Các hàm aggregate thường dùng

| Hàm | Ý nghĩa | Ghi chú |
|---|---|---|
| COUNT(*) | Đếm số hàng | Phù hợp đếm document |
| COUNT(field) | Đếm số giá trị có mặt | Bỏ qua NULL |
| SUM(field) | Tổng giá trị số | Cần field kiểu số |
| AVG(field) | Trung bình | Bỏ qua NULL |
| MIN / MAX | Giá trị nhỏ nhất/lớn nhất | Hỗ trợ các kiểu phù hợp |
| MEDIAN(field) | Trung vị | Ít nhạy với outlier hơn average |
| PERCENTILE(field, n) | Phân vị n | Ví dụ n=95 để tính p95 |
| COUNT_DISTINCT(field) | Số giá trị phân biệt ước lượng | Dùng thuật toán xấp xỉ, không phải count chính xác |
| VALUES(field) | Tập giá trị duy nhất | Trả về multivalue; thứ tự không được đảm bảo |
| TOP(field, n) | Các giá trị đứng đầu | Hữu ích cho phân tích top value |
| STD_DEV / VARIANCE | Độ lệch chuẩn / phương sai | Đo mức phân tán |
| WEIGHTED_AVG | Trung bình có trọng số | Cần chỉ định value và weight phù hợp |

COUNT_DISTINCT là phép đếm xấp xỉ dựa trên HyperLogLog++. Nếu báo cáo yêu cầu con số chính xác theo hợp đồng nghiệp vụ, không được mặc định dùng COUNT_DISTINCT như một phép đếm tuyệt đối.

VALUES trả về các giá trị đã khử trùng lặp nhưng không bảo đảm thứ tự. Nếu cần sắp xếp multivalue, dùng hàm multivalue thích hợp như MV_SORT.

### 8.5. Nhóm theo khoảng thời gian hoặc bucket

Có thể nhóm theo bucket thời gian để xây dựng báo cáo theo giờ hoặc ngày:

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS requests = COUNT(*)
  BY hour = BUCKET(@timestamp, 1 hour), service.name
| SORT hour
~~~

BUCKET tạo khoảng theo kích thước đã chọn và căn theo mốc epoch. Nếu cần bucket thời gian căn theo ranh giới lịch, dùng TBUCKET. Kiểm tra thêm directive time_zone của phiên bản đang dùng khi báo cáo cần timezone nghiệp vụ. Không tự suy diễn timezone từ chuỗi timestamp; dữ liệu date thường được lưu và xử lý theo UTC.

## 9. Phân biệt WHERE trước STATS và WHERE trong STATS

Đây là điểm dễ gây sai số báo cáo.

**Lọc trước tổng hợp:**

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
| STATS errors = COUNT(*) BY service.name
~~~

Kết quả chỉ có những service có ít nhất một hàng lỗi 500 trở lên.

**Lọc riêng aggregate:**

~~~esql
FROM logs-*
| STATS total = COUNT(*),
        errors = COUNT(*) WHERE http.response.status_code >= 500
  BY service.name
~~~

Kết quả vẫn có các service có request thành công nhưng không có lỗi; aggregate errors của nhóm đó bằng 0. Dùng cách thứ hai khi cần tỷ lệ lỗi trên tổng request.

## 10. DISSECT và GROK: tách dữ liệu từ chuỗi

Log cũ đôi khi lưu nhiều thuộc tính trong một field message. DISSECT và GROK giúp tách chuỗi thành cột để lọc hoặc tổng hợp.

### 10.1. DISSECT với delimiter

DISSECT dùng mẫu delimiter để tách chuỗi có cấu trúc ổn định:

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| DISSECT message "%{level} %{service} %{detail}"
| KEEP level, service, detail
~~~

DISSECT phù hợp khi định dạng log có dấu phân cách rõ ràng và ổn định. Các cột được tạo thường có kiểu keyword; có thể dùng hàm chuyển kiểu nếu cần ngày, số hoặc kiểu dữ liệu khác.

### 10.2. GROK với pattern

GROK dùng pattern dựa trên regular expression và bộ pattern có sẵn:

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| GROK message "%{LOGLEVEL:level} %{NOTSPACE:service} %{GREEDYDATA:detail}"
| KEEP level, service, detail
~~~

GROK phù hợp khi chuỗi có định dạng phức tạp hơn hoặc có các thành phần tùy biến. Cần thử pattern trên mẫu dữ liệu đại diện và theo dõi warning khi chuỗi không khớp. GROK trong ES|QL có giới hạn riêng so với Grok processor trong ingest pipeline; ví dụ không hỗ trợ khai báo custom patterns tùy ý hoặc nhiều pattern dự phòng trong cùng lệnh.

Nếu dữ liệu có cấu trúc ổn định và được dùng thường xuyên, nên cân nhắc parse tại ingest time để tránh lặp lại công việc phân tích chuỗi trong mọi truy vấn.

## 11. ENRICH và LOOKUP JOIN: bổ sung dữ liệu tham chiếu

Phân tích thường cần ghép log với dữ liệu chủ như service owner, tên sản phẩm, khu vực hoặc phân loại IP. ES|QL hỗ trợ hai cách phổ biến: ENRICH và LOOKUP JOIN.

### 11.1. ENRICH với policy

ENRICH dùng enrich policy đã được tạo và thực thi trước. Ví dụ, index service-catalog có service_id, team và tier. Tạo policy:

~~~http
PUT _enrich/policy/service-owner-policy
{
  "match": {
    "indices": "service-catalog",
    "match_field": "service_id",
    "enrich_fields": ["team", "tier"]
  }
}
~~~

Thực thi policy để tạo enrich index:

~~~http
POST _enrich/policy/service-owner-policy/_execute
~~~

Sau đó dùng trong pipeline:

~~~esql
FROM app_logs
| ENRICH service-owner-policy ON service_id WITH team, tier
| KEEP @timestamp, service_id, team, tier, message
| LIMIT 100
~~~

ENRICH phù hợp khi dữ liệu tham chiếu thay đổi không thường xuyên và có thể chấp nhận bước chuẩn bị policy. Với nhiều bản ghi khớp, dữ liệu enrich có thể được đưa vào các cột multivalue thay vì nhân số hàng theo kiểu SQL join.

### 11.2. LOOKUP JOIN với lookup index

LOOKUP JOIN dùng index được cấu hình ở chế độ lookup. Ví dụ tạo index host_inventory:

~~~http
PUT host_inventory
{
  "settings": {
    "index": {
      "mode": "lookup"
    }
  },
  "mappings": {
    "properties": {
      "host.name": { "type": "keyword" },
      "team": { "type": "keyword" },
      "environment": { "type": "keyword" }
    }
  }
}
~~~

Join dữ liệu metric với bảng tra cứu:

~~~esql
FROM system_metrics
| LOOKUP JOIN host_inventory ON host.name
| KEEP @timestamp, host.name, team, environment, cpu.usage
| LIMIT 100
~~~

LOOKUP JOIN có hành vi gần với LEFT JOIN: hàng đầu vào vẫn được giữ nếu không tìm thấy bản ghi tương ứng, các cột bổ sung sẽ là NULL. Nếu nhiều document lookup cùng khớp một hàng, kết quả tạo một hàng cho mỗi match. Vì vậy, hãy bảo đảm khóa lookup có tính duy nhất nếu nghiệp vụ kỳ vọng mỗi event chỉ nhận một bản ghi tham chiếu.

### 11.3. Chọn ENRICH hay LOOKUP JOIN?

| Tiêu chí | ENRICH | LOOKUP JOIN |
|---|---|---|
| Dữ liệu tham chiếu | Thường ít thay đổi | Có thể thay đổi thường xuyên |
| Chuẩn bị | Cần tạo và execute enrich policy | Cần index ở mode lookup |
| Kết quả nhiều match | Có thể gộp thành multivalue | Tạo nhiều hàng |
| Join key | Theo policy đã định nghĩa | Có thể dùng một hoặc nhiều điều kiện được hỗ trợ |
| Phù hợp | Enrichment lặp lại với tập tham chiếu ổn định | Tra cứu linh hoạt gần với SQL join |

LOOKUP JOIN có các giới hạn theo phiên bản. Ví dụ, hỗ trợ cross-cluster lookup và một số cú pháp join được bổ sung ở các bản phát hành mới; index lookup cũng có yêu cầu về mode và cấu trúc. Hãy kiểm tra tài liệu đúng phiên bản trước khi thiết kế pipeline phụ thuộc tính năng mới.

Trong Elastic Stack 9.0–9.1, LOOKUP JOIN giới hạn ở một match field và một index cụ thể; wildcard chưa được hỗ trợ. Hỗ trợ lookup qua Cross-Cluster Search chỉ có từ 9.2.0. Index ở mode lookup cũng có giới hạn một primary shard. Những giới hạn này có thể thay đổi ở phiên bản mới hơn.

## 12. MV_EXPAND: mở rộng giá trị nhiều phần tử

Một field có thể chứa nhiều giá trị. MV_EXPAND tạo một hàng cho mỗi giá trị trong cột được chỉ định, đồng thời lặp lại các cột khác.

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
| KEEP service, tags
| SORT tags
~~~

Kết quả có ba hàng, tương ứng với ba tag. Lệnh này hữu ích khi muốn lọc hoặc thống kê theo từng phần tử của một field multivalue.

MV_EXPAND làm thay đổi số hàng và không bảo đảm giữ thứ tự từ SORT trước đó. Nếu cần thứ tự xác định, hãy SORT lại sau MV_EXPAND. Một số function chỉ hỗ trợ single value; khi áp dụng lên field multivalue, kết quả có thể là NULL. Dùng các hàm MV_MIN, MV_MAX, MV_SUM, MV_FIRST, MV_LAST hoặc MV_SORT khi cần xử lý cả tập giá trị mà không mở rộng thành nhiều hàng.

## 13. Một pipeline hoàn chỉnh: thống kê lỗi theo service

Giả sử nhóm vận hành cần báo cáo trong 24 giờ gần nhất, gồm tổng request, số lỗi 5xx, tỷ lệ lỗi và p95 latency theo service.

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 24 hours
| EVAL duration_ms = event.duration / 1000000.0
| STATS
    total_requests = COUNT(*),
    server_errors = COUNT(*) WHERE http.response.status_code >= 500,
    p95_duration_ms = PERCENTILE(duration_ms, 95),
    avg_duration_ms = AVG(duration_ms)
  BY service.name
| EVAL error_rate_pct = ROUND(server_errors * 100.0 / total_requests, 2),
       p95_duration_ms = ROUND(p95_duration_ms, 2),
       avg_duration_ms = ROUND(avg_duration_ms, 2)
| SORT error_rate_pct DESC, total_requests DESC
| LIMIT 50
~~~

Đọc pipeline theo từng bước:

1. FROM chọn tất cả index log theo pattern.
2. WHERE giới hạn document trong 24 giờ.
3. EVAL đổi duration từ nanosecond sang millisecond.
4. STATS tính tổng request, lỗi 5xx, p95 và average theo service.
5. EVAL tính tỷ lệ lỗi và làm tròn các số liệu.
6. SORT xếp service có tỷ lệ lỗi cao trước; nếu bằng nhau, service có nhiều request hơn đứng trước.
7. LIMIT chỉ trả tối đa 50 service.

Pipeline này minh họa một báo cáo tổng hợp. Nó không thay thế dashboard hoặc alert rule nếu cần theo dõi liên tục; trong production, cần xác định khoảng thời gian, dữ liệu trễ, timezone, xử lý NULL và ngưỡng cảnh báo theo SLA.

## 14. Gọi ES|QL qua REST API

ES|QL có thể chạy qua endpoint POST /_query. Ví dụ truy vấn một số service lỗi:

~~~http
POST /_query?format=json
{
  "query": "FROM logs-* | WHERE http.response.status_code >= 500 | KEEP @timestamp, service.name, http.response.status_code, message | SORT @timestamp DESC | LIMIT 20"
}
~~~

Có thể chọn format json, csv, tsv hoặc txt tùy cách ứng dụng tiêu thụ kết quả. JSON trả về metadata cột và các hàng dữ liệu; format dạng bảng thuận tiện cho xuất báo cáo hoặc kiểm tra nhanh.

Tài khoản gọi API cần index privilege read trên index, data stream, alias hoặc view được truy vấn. Cluster privilege monitor_esql chỉ phục vụ kiểm tra các truy vấn đang chạy; nó không cấp quyền thực thi query hoặc lấy kết quả async.

### 14.1. Truy vấn bất đồng bộ

Với truy vấn dài hoặc dữ liệu lớn, có thể dùng async query API (được bổ sung từ Elasticsearch 8.13):

~~~http
POST /_query/async
{
  "query": "FROM logs-* | WHERE @timestamp >= NOW() - 7 days | STATS requests = COUNT(*) BY service.name | SORT requests DESC",
  "wait_for_completion_timeout": "2s"
}
~~~

Nếu truy vấn chưa hoàn tất trong thời gian chờ, response trả query ID để client kiểm tra kết quả sau:

~~~http
GET /_query/async/<query_id>
~~~

Khi không cần kết quả nữa, xóa async query theo API tương ứng để giải phóng tài nguyên được giữ cho truy vấn. Async API phù hợp với công việc phân tích dài, nhưng vẫn cần timeout, quyền truy cập và chính sách giới hạn tài nguyên.

## 15. SET directive và unmapped fields

SET là directive tùy chọn để điều chỉnh hành vi của một truy vấn. Ví dụ đặt timezone:

~~~esql
SET time_zone = "Asia/Ho_Chi_Minh";
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS requests = COUNT(*) BY service.name
~~~

Thiết lập trong SET có độ ưu tiên cao hơn thiết lập trong request body và cluster default. Chỉ dùng những setting được tài liệu của phiên bản hiện tại hỗ trợ.

Khi truy vấn nhiều index có mapping không đồng nhất, một field có thể không tồn tại trong mapping của một số index. SET unmapped_fields cho phép chọn cách xử lý:

- DEFAULT: hành vi mặc định; field hoàn toàn không được map có thể khiến truy vấn báo lỗi.
- NULLIFY: xem field unmapped như NULL.
- LOAD: đọc giá trị từ _source cho field unmapped, với chi phí cao hơn so với field được map.

Không nên dùng LOAD để che giấu mapping drift kéo dài. Hãy chuẩn hóa mapping giữa các index hoặc data stream; dùng NULLIFY/LOAD chỉ khi hiểu rõ hệ quả về kiểu dữ liệu và hiệu năng.

## 16. Giới hạn và lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Unknown column hoặc unmapped field | Field không có trong mapping của index được truy vấn | Kiểm tra mapping; cân nhắc SET unmapped_fields nếu đúng nghiệp vụ |
| Type conflict | Cùng field có kiểu khác nhau giữa các index | Cast sang một kiểu chung hoặc chuẩn hóa mapping |
| WHERE không tìm được text như mong muốn | Dùng so sánh/LIKE thay cho full-text search | Dùng MATCH hoặc MATCH_PHRASE trên field text |
| Full-text query báo validation error | MATCH trên field indexed đặt sau STATS hoặc pipeline-breaking command | Đưa full-text WHERE gần FROM hơn |
| Aggregate trả NULL | Field thiếu, NULL hoặc function không hỗ trợ multivalue | Kiểm tra IS NULL, COALESCE và hàm MV_* |
| Kết quả bị thiếu sau LIMIT | LIMIT đặt trước SORT/STATS hoặc giới hạn kết quả mặc định | Xác định đúng vị trí LIMIT và kiểm tra result truncation |
| Query trả ít hàng hơn mong đợi | Mặc định ES|QL trả tối đa 1.000 hàng | Dùng LIMIT rõ ràng; kiểm tra max result truncation setting |
| LOOKUP JOIN không chạy | Lookup index chưa đặt mode lookup hoặc field key không tương thích | Kiểm tra index mode, mapping và version |
| Kết quả sau MV_EXPAND sai thứ tự | MV_EXPAND không giữ thứ tự trước đó | SORT lại sau MV_EXPAND |
| GROK/DISSECT không tạo đủ cột | Chuỗi đầu vào khác pattern | Kiểm tra dữ liệu thực, thử pattern trên mẫu đại diện và xử lý warning |
| Query bị từ chối quyền | User/API key thiếu read index privilege | Cấp đúng quyền tối thiểu cho index được truy vấn |

## 17. Tối ưu pipeline ES|QL

Một số nguyên tắc giúp truy vấn dễ đọc và giảm chi phí:

1. **Chọn nguồn hẹp:** dùng index pattern, alias hoặc data stream phù hợp; tránh wildcard bao phủ toàn bộ lịch sử nếu chỉ cần một khoảng thời gian.
2. **Lọc sớm:** đưa điều kiện WHERE có thể áp dụng trên field indexed về gần FROM. Điều này giảm số hàng cần đi qua các bước tiếp theo.
3. **Full-text search sớm:** MATCH và MATCH_PHRASE trên indexed field nên được đặt gần FROM để tận dụng inverted index.
4. **Chỉ giữ field cần thiết:** dùng KEEP để làm rõ dữ liệu cần hiển thị và tránh chuyển các cột lớn không cần thiết.
5. **Tính toán có mục đích:** EVAL chỉ tạo cột phục vụ lọc, nhóm hoặc báo cáo; tránh lặp lại các biểu thức nặng.
6. **Tổng hợp trước khi xuất:** nếu chỉ cần KPI, dùng STATS thay vì trả hàng trăm nghìn document về ứng dụng.
7. **Kiểm soát cardinality:** nhóm theo field có quá nhiều giá trị duy nhất sẽ tạo nhiều nhóm và tăng bộ nhớ.
8. **Cẩn trọng với enrichment:** lọc dữ liệu trước ENRICH/LOOKUP JOIN khi có thể; giới hạn field được bổ sung.
9. **Dùng LIMIT đúng vị trí:** SORT rồi LIMIT khi cần top-N; không giới hạn đầu vào trước STATS nếu mục tiêu là tổng hợp toàn bộ dữ liệu.
10. **Đo trên workload thật:** so sánh thời gian, số hàng, memory pressure và cảnh báo query trên dữ liệu có kích thước gần production.

Giới hạn số hàng trả về không đồng nghĩa giới hạn số document được quét. Ví dụ FROM logs-* | STATS COUNT(*) vẫn có thể xử lý toàn bộ document phù hợp rồi trả một hàng. Tối ưu cần tập trung vào nguồn, filter, cardinality, kiểu dữ liệu và các phép biến đổi, không chỉ giảm LIMIT.

## 18. Lộ trình thực hành

Thực hiện các bài tập sau trên môi trường thử nghiệm có dữ liệu log:

**Bài 1 — Đọc nguồn và chọn cột**

~~~esql
FROM logs-*
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 20
~~~

Yêu cầu: xác định index nào được truy vấn và giải thích mỗi hàng trong kết quả đại diện cho điều gì.

**Bài 2 — Lọc event lỗi**

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
  AND @timestamp >= NOW() - 1 hour
| KEEP @timestamp, service.name, http.response.status_code, message
| SORT @timestamp DESC
| LIMIT 100
~~~

Yêu cầu: thay đổi khoảng thời gian và so sánh số hàng.

**Bài 3 — Tính thời lượng**

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0
| KEEP service.name, event.duration, duration_ms
| LIMIT 20
~~~

Yêu cầu: giải thích đơn vị của event.duration và kiểm tra giá trị sau chuyển đổi.

**Bài 4 — Tổng hợp theo service**

~~~esql
FROM logs-*
| STATS requests = COUNT(*),
        avg_duration = AVG(event.duration)
  BY service.name
| SORT requests DESC
| LIMIT 20
~~~

Yêu cầu: thêm p95 duration và giải thích khác biệt giữa average và percentile.

**Bài 5 — Tính tỷ lệ lỗi**

~~~esql
FROM logs-*
| STATS total = COUNT(*),
        errors = COUNT(*) WHERE http.response.status_code >= 500
  BY service.name
| EVAL error_rate = ROUND(errors * 100.0 / total, 2)
| SORT error_rate DESC
~~~

Yêu cầu: giải thích vì sao WHERE nằm trong COUNT khác với WHERE trước STATS.

**Bài 6 — Phân tích message**

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| DISSECT message "%{level} %{service} %{detail}"
| KEEP level, service, detail
~~~

Yêu cầu: thay chuỗi đầu vào và quan sát trường hợp pattern không khớp.

**Bài 7 — Enrichment**

Tạo một enrich policy service-owner-policy, execute policy rồi dùng ENRICH để bổ sung team và tier vào log. Xác nhận kết quả có thể sử dụng các field mới trong WHERE hoặc STATS.

**Bài 8 — Xử lý multivalue**

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
| STATS tag_count = COUNT(*) BY tags
| SORT tag_count DESC
~~~

Yêu cầu: giải thích vì sao một hàng đầu vào tạo ra nhiều hàng sau MV_EXPAND.

## 19. Checklist khi viết truy vấn

- [ ] Đã chọn đúng index, data stream, alias hoặc view.
- [ ] Đã xác nhận mapping và kiểu dữ liệu của field.
- [ ] Đã đặt điều kiện thời gian và filter nghiệp vụ đúng.
- [ ] Đã dùng MATCH cho full-text search trên field text.
- [ ] Đã xác định rõ hành vi với NULL và field multivalue.
- [ ] Đã phân biệt filter đầu vào với filter riêng từng aggregate.
- [ ] Đã kiểm tra cardinality của các grouping key.
- [ ] Đã đặt SORT trước LIMIT khi cần top-N.
- [ ] Đã kiểm tra giới hạn result truncation.
- [ ] Đã xác minh quyền read trên index và quyền async nếu sử dụng.
- [ ] Đã kiểm tra phiên bản trước khi dùng command hoặc function mới.
- [ ] Đã đo query trên workload gần với môi trường thực tế.

## 20. Kết luận

ES|QL biến truy vấn Elasticsearch thành một pipeline có thể đọc và kiểm tra theo từng bước. FROM chọn dữ liệu; WHERE lọc hàng; EVAL tạo giá trị; KEEP, DROP và RENAME định hình cột; STATS nhóm và tổng hợp; SORT và LIMIT quyết định thứ tự cùng kích thước kết quả. Các lệnh DISSECT, GROK, ENRICH, LOOKUP JOIN và MV_EXPAND mở rộng khả năng xử lý dữ liệu trong cùng một truy vấn.

Khi xây dựng pipeline, hãy bắt đầu từ nguồn dữ liệu và điều kiện lọc, xác định rõ ý nghĩa của từng bước, rồi mới tổng hợp và giới hạn kết quả. Hiểu đúng NULL, mapping, multivalue, cardinality và giới hạn phiên bản sẽ giúp báo cáo chính xác và tránh những truy vấn tốn tài nguyên ngoài dự kiến.

## Tài liệu tham khảo chính thức

- [ES|QL reference](https://www.elastic.co/docs/reference/query-languages/esql)
- [Basic ES|QL syntax](https://www.elastic.co/docs/reference/query-languages/esql/esql-syntax)
- [Source commands](https://www.elastic.co/docs/reference/query-languages/esql/commands/source-commands)
- [FROM command](https://www.elastic.co/docs/reference/query-languages/esql/commands/from)
- [WHERE command](https://www.elastic.co/docs/reference/query-languages/esql/commands/where)
- [EVAL command](https://www.elastic.co/docs/reference/query-languages/esql/commands/eval)
- [STATS command](https://www.elastic.co/docs/reference/query-languages/esql/commands/stats-by)
- [Aggregation functions](https://www.elastic.co/docs/reference/query-languages/esql/functions-operators/aggregation-functions)
- [DISSECT command](https://www.elastic.co/docs/reference/query-languages/esql/commands/dissect)
- [GROK command](https://www.elastic.co/docs/reference/query-languages/esql/commands/grok)
- [ENRICH command](https://www.elastic.co/docs/reference/query-languages/esql/commands/enrich)
- [LOOKUP JOIN command](https://www.elastic.co/docs/reference/query-languages/esql/commands/lookup-join)
- [MV_EXPAND command](https://www.elastic.co/docs/reference/query-languages/esql/commands/mv_expand)
- [Working with NULL values](https://www.elastic.co/docs/reference/query-languages/esql/esql-null-values)
- [ES|QL limitations](https://www.elastic.co/docs/reference/query-languages/esql/limitations)
- [Use the ES|QL REST API](https://www.elastic.co/docs/reference/query-languages/esql/esql-rest)
- [Run an ES|QL query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-esql-query)
- [Run an async ES|QL query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-esql-async-query)
