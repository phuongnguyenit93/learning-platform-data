# API ghi và truy vấn /api/v3 của InfluxDB 3

> **Chương:** HTTP API. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn sử dụng các HTTP API native có tiền tố **/api/v3** của InfluxDB 3 để ghi và truy vấn dữ liệu chuỗi thời gian. Trọng tâm gồm endpoint ghi line protocol, endpoint truy vấn SQL/InfluxQL, xác thực token, database, precision, tham số truy vấn, phản hồi, partial write, độ bền WAL, lỗi thường gặp và cách tích hợp an toàn từ ứng dụng.

## 1. Mục tiêu và phạm vi

InfluxDB 3 cung cấp một API HTTP native có thể dùng để ghi dữ liệu và truy vấn mà không cần phụ thuộc vào CLI. API này phù hợp với backend, dịch vụ tích hợp, công cụ vận hành và các ứng dụng cần gọi InfluxDB qua mạng.

Sau bài này, người học có thể:

1. Phân biệt endpoint ghi **/api/v3/write_lp** với các endpoint truy vấn **/api/v3/query_sql** và **/api/v3/query_influxql**.
2. Gửi line protocol tới đúng database, chọn precision rõ ràng và xác thực bằng token.
3. Đọc phản hồi HTTP, xử lý partial write và hiểu tác động của accept_partial/no_sync.
4. Gửi truy vấn SQL hoặc InfluxQL qua API, truyền database, format và tham số phù hợp.
5. Xử lý timeout, retry, batch, giới hạn payload, lỗi xác thực và lỗi schema.
6. Kiểm chứng dữ liệu bằng một luồng write → query → đối chiếu kết quả, đồng thời bảo vệ token và dữ liệu nhạy cảm.

**Phạm vi phiên bản:** nội dung tập trung vào **InfluxDB 3 Core** và các API native v3 được tài liệu hóa cho Core. InfluxDB 3 Enterprise/Cloud có thể có endpoint, giới hạn, quyền và tính năng bổ sung; cần đối chiếu tài liệu của edition đang chạy. Các API v1/v2 compatibility không phải trọng tâm bài này.

## 2. Bản đồ endpoint /api/v3

| Mục đích | Endpoint | HTTP method | Payload/định dạng |
| --- | --- | --- | --- |
| Ghi line protocol | **/api/v3/write_lp** | POST | Text line protocol |
| Truy vấn SQL | **/api/v3/query_sql** | POST hoặc GET theo cách gọi hỗ trợ | SQL; kết quả có thể là JSON/CSV/Parquet tùy tham số và khả năng phiên bản |
| Truy vấn InfluxQL | **/api/v3/query_influxql** | POST hoặc GET theo cách gọi hỗ trợ | InfluxQL; kết quả theo định dạng query API hỗ trợ |

Các endpoint đều cần xác định **database** và quyền phù hợp. Không nhầm endpoint ghi với endpoint truy vấn:

- **write_lp** nhận các dòng line protocol và ghi điểm.
- **query_sql** gửi SQL tới query engine.
- **query_influxql** gửi InfluxQL tương thích trên 3 Core.

Một API có thể nhận request đúng cú pháp nhưng vẫn trả dữ liệu rỗng do sai database, time range hoặc filter. Phải kiểm tra response và query readback.

~~~mermaid
flowchart TD
  A["Ứng dụng / script / gateway"] --> B{"Tác vụ"}
  B -->|"Ghi"| C["POST /api/v3/write_lp"]
  B -->|"Truy vấn SQL"| D["POST /api/v3/query_sql"]
  B -->|"Truy vấn InfluxQL"| E["POST /api/v3/query_influxql"]
  C --> F["Database + line protocol + precision"]
  D --> G["Database + SQL + format"]
  E --> H["Database + InfluxQL + format"]
  F --> I["Validate / WAL / write response"]
  G --> J["Query engine / result format"]
  H --> J
  I --> K["Readback / monitoring"]
  J --> K
~~~

## 3. Xác thực, database và kết nối

### 3.1. Token trong Authorization header

InfluxDB 3 Core dùng token để xác thực. Với API native v3, truyền token trong header:

~~~http
Authorization: Bearer YOUR_TOKEN
~~~

Token có thể là admin/operator token hoặc resource token tùy quyền được cấp. Ứng dụng chỉ ghi vào database cần thiết nên dùng token với quyền write tương ứng; thành phần đọc chỉ cần query nên được cấp quyền đọc. Không dùng token admin trong mọi service.

### 3.2. Biến môi trường và HTTPS

Trong shell Bash, có thể giữ token trong biến môi trường:

~~~bash
export INFLUXDB3_HOST="https://influx.example.internal"
export INFLUXDB3_DATABASE="iot_raw"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_SECRET"
~~~

Trong production, lấy secret từ secret manager hoặc cơ chế quản lý bí mật của môi trường chạy. Không ghi token vào source code, file cấu hình được commit, query log, exception message hoặc URL query string. Dùng HTTPS qua mạng; giữ xác minh chứng thư TLS được bật.

### 3.3. Ví dụ kết nối bằng cURL

~~~bash
curl --silent --show-error \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://influx.example.internal/health"
~~~

Endpoint /health chỉ kiểm tra tình trạng health của server; nó không chứng minh token có quyền ghi hay query database. Kiểm tra quyền bằng một request read/write riêng trên database thử đã được cấp.

## 4. Ghi dữ liệu bằng /api/v3/write_lp

### 4.1. Cấu trúc request

Endpoint native ghi line protocol:

~~~http
POST /api/v3/write_lp?db=DATABASE&precision=second
Authorization: Bearer TOKEN
Content-Type: text/plain; charset=utf-8

measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Tham số quan trọng:

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **db** | Database đích | Phải tồn tại và token có quyền ghi |
| **precision** | Đơn vị timestamp | Có thể là auto, nanosecond, microsecond, millisecond hoặc second |
| **accept_partial** | Có chấp nhận các dòng hợp lệ khi batch có dòng lỗi không | Mặc định true trên native endpoint |
| **no_sync** | Có bỏ chờ WAL sync trước phản hồi không | Mặc định false; true giảm latency nhưng giảm bảo đảm durability |

Timestamp không có trong line protocol sẽ được server gắn thời điểm nhận. Với nguồn event-time, nên gửi timestamp tường minh và chọn precision đúng.

### 4.2. Ví dụ ghi một điểm

Giả định database **iot_raw** đã được tạo, token có quyền ghi và timestamp dùng đơn vị giây:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800'
~~~

Timestamp trong ví dụ là Unix seconds, chỉ để minh họa. Khi chạy thật, thay bằng thời điểm gần hiện tại nếu database có retention ngắn. Không gửi timestamp seconds nhưng bỏ precision=second, vì mặc định/auto có thể diễn giải khác với hợp đồng ứng dụng.

### 4.3. Ghi batch nhiều điểm

Body line protocol gồm nhiều dòng, mỗi dòng một point:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800
weather,site=hn-01,sensor=th-07 temperature_c=26.8,humidity_pct=74.0 1796644810
weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=70.8 1796644810
~~~

Gửi bằng một request:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

Batch giảm overhead request và tăng throughput. Tuy nhiên batch quá lớn tăng bộ nhớ, latency và phạm vi dữ liệu bị ảnh hưởng khi có lỗi. Chọn kích thước dựa trên số dòng, số byte, tốc độ ghi, thời gian phản hồi và giới hạn request của phiên bản/edition.

### 4.4. Chọn precision

Native write endpoint hỗ trợ:

| Giá trị precision | Timestamp tính bằng |
| --- | --- |
| auto | Server suy đoán theo độ lớn timestamp |
| nanosecond | Nanosecond |
| microsecond | Microsecond |
| millisecond | Millisecond |
| second | Second |

Nếu timestamp là 1796644800 (giây), đặt precision=second. Nếu timestamp là 1796644800000 (millisecond), đặt precision=millisecond. Không trông cậy auto khi hệ thống có thể gửi các timestamp ở nhiều đơn vị khác nhau; hãy chuẩn hóa ở producer.

### 4.5. no_sync và độ bền ghi

Mặc định no_sync=false: server chờ WAL được persist theo cơ chế write endpoint trước khi xác nhận. Đặt no_sync=true có thể trả response sớm hơn nhưng có rủi ro mất dữ liệu nếu server gặp sự cố trước khi WAL được đồng bộ. Chỉ dùng khi đã đo trade-off và dữ liệu có thể tái tạo; không bật chỉ để cải thiện benchmark.

## 5. Partial write và accept_partial

### 5.1. Mặc định native endpoint

Với **/api/v3/write_lp**, accept_partial mặc định true. Khi batch chứa cả dòng hợp lệ và không hợp lệ, server có thể ghi các dòng hợp lệ và từ chối các dòng lỗi; response có thể là **400 Bad Request** cùng chi tiết partial write.

Điều này có nghĩa **HTTP 400 không nhất thiết đồng nghĩa không có dòng nào được ghi**. Ứng dụng phải đọc response body để xác định:

- Dòng nào bị từ chối.
- Lỗi parse, kiểu dữ liệu, schema hay giới hạn nào gây lỗi.
- Những dòng nào có thể đã được chấp nhận.
- Có nên gửi lại toàn bộ batch hay chỉ các dòng lỗi.

### 5.2. Khi cần all-or-nothing ở cấp batch

Đặt accept_partial=false:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

Khi có dòng lỗi, endpoint từ chối toàn batch thay vì ghi phần hợp lệ. Đây là quyết định về semantics giao nhận; không thay thế transaction giữa InfluxDB và hệ thống nguồn, cũng không bảo đảm một chuỗi request nhiều batch là transaction duy nhất.

### 5.3. Xử lý partial write đúng cách

1. Lưu batch gốc và mã correlation ở phía producer.
2. Khi nhận 400, parse body theo schema response của API đang chạy.
3. Đưa các dòng lỗi vào dead-letter/quarantine để sửa hoặc xử lý riêng.
4. Không gửi lại mù toàn batch nếu một phần đã ghi.
5. Query readback hoặc đối soát theo timestamp/tags để xác định trạng thái trước khi retry.

Với batch có tính nguyên tử quan trọng ở cấp request, chọn accept_partial=false. Với ingest throughput cao và có thể xử lý từng dòng lỗi, accept_partial=true có thể hữu ích nhưng yêu cầu producer hiểu response.

## 6. Truy vấn SQL bằng /api/v3/query_sql

### 6.1. GET cho truy vấn đơn giản

GET phù hợp với truy vấn ngắn, tham số dễ biểu diễn trên query string. Dùng --get và --data-urlencode để cURL mã hóa SQL:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, site, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 20"
~~~

Tham số bắt buộc:

- **db:** database cần query.
- **q:** câu SQL.

Tham số tùy chọn gồm format và params.

### 6.2. POST cho truy vấn dài hoặc có tham số

POST gửi các thuộc tính trong JSON body, thuận tiện cho câu query dài:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT sensor, AVG(temperature_c) AS mean_c FROM weather WHERE time >= now() - INTERVAL '1 hour' GROUP BY sensor ORDER BY sensor",
  "format": "json"
}
JSON
~~~

Body có thể gồm db, q, format và params. Không nối trực tiếp chuỗi người dùng vào SQL; khi giá trị đến từ request bên ngoài, dùng parameterized query ở mục 8.

### 6.3. Định dạng kết quả

| Format/Accept | Đặc điểm | Khi dùng |
| --- | --- | --- |
| **json** | JSON dễ đọc, phù hợp API thông thường | Ứng dụng cần parse kết quả nhỏ/vừa |
| **jsonl** | Mỗi dòng là một JSON object, có thể stream | Kết quả lớn hoặc xử lý từng row |
| **csv** | Dữ liệu dạng hàng/cột | Import vào spreadsheet hoặc pipeline CSV |
| **parquet** | Định dạng cột nhị phân | Phân tích dữ liệu và trao đổi với công cụ hỗ trợ Parquet |
| **pretty** | Dạng dễ đọc cho con người nếu endpoint/phiên bản hỗ trợ | Debug thủ công |

API reference mô tả Accept header như application/json, application/jsonl, application/vnd.apache.parquet và text/csv; hướng dẫn query cũng có tham số format. Chọn format đúng theo API/phiên bản thực tế, và đọc Content-Type response thay vì đoán theo phần mở rộng file.

Ví dụ yêu cầu JSONL:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour'"
~~~

JSONL phù hợp để đọc từng row và xử lý streaming, tránh phải parse một mảng JSON lớn trong bộ nhớ. Nếu chọn Parquet, client phải biết cách đọc định dạng Parquet và xử lý response dạng binary.

### 6.4. Cách đọc response và lỗi query

HTTP 200 cho biết query được thực thi thành công theo API; response body có cấu trúc phụ thuộc format. Kết quả có thể là mảng object, JSONL, CSV hoặc binary. Query không có row vẫn có thể trả 200 với tập kết quả rỗng.

Các lỗi thường gặp:

- **400 Bad Request:** SQL sai cú pháp, tham số thiếu/sai kiểu hoặc query không hợp lệ.
- **401 Unauthorized:** token thiếu, sai hoặc không hợp lệ.
- **403 Forbidden:** token hợp lệ nhưng không có quyền query database.
- **404 Not Found:** database hoặc endpoint không tồn tại.
- **405 Method Not Allowed:** method không được endpoint hỗ trợ.
- **422 Unprocessable Entity:** query hợp lệ về cú pháp nhưng không thực thi được theo điều kiện/schema/giới hạn.

Đọc response body để biết lỗi cụ thể. Không ghi token hoặc query chứa dữ liệu nhạy cảm vào log không được bảo vệ.

## 7. Truy vấn InfluxQL bằng /api/v3/query_influxql

InfluxDB 3 Core hỗ trợ SQL và InfluxQL. Endpoint native v3 dành cho InfluxQL là **/api/v3/query_influxql**; Flux của InfluxDB 2.x không được hỗ trợ trên 3 Core.

### 7.1. GET với query string

~~~bash
curl --get "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT MEAN(temperature_c) FROM weather WHERE time > now() - 1h GROUP BY time(5m), sensor"
~~~

### 7.2. POST với JSON body

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT MEAN(temperature_c) FROM weather WHERE time > now() - 1h GROUP BY time(5m), sensor",
  "format": "json"
}
JSON
~~~

InfluxQL phù hợp khi đang duy trì query theo cú pháp InfluxDB 1.x hoặc cần các hàm time-series như GROUP BY time. SQL phù hợp với joins, schema inspection và các truy vấn theo mô hình quan hệ mà 3 Core hỗ trợ. Chọn một ngôn ngữ theo query, không gửi Flux vào endpoint InfluxQL.

### 7.3. Khi nào dùng endpoint /query tương thích v1?

3 Core còn có endpoint **/query** tương thích InfluxDB 1.x. Nó hữu ích cho client/connector cũ, nhưng không phải endpoint native v3 được bài này tập trung. Với tích hợp mới, ưu tiên /api/v3/query_sql hoặc /api/v3/query_influxql để thể hiện rõ database, ngôn ngữ và định dạng kết quả.

| Endpoint | Ngôn ngữ | Mục đích |
| --- | --- | --- |
| /api/v3/query_sql | SQL | API query native SQL |
| /api/v3/query_influxql | InfluxQL | API query native InfluxQL |
| /query | InfluxQL compatibility v1 | Hỗ trợ tích hợp cũ |

## 8. Parameterized query: đưa dữ liệu người dùng vào WHERE an toàn

### 8.1. Vì sao không ghép chuỗi?

Giả sử ứng dụng nhận sensor name từ request HTTP. Nếu nối trực tiếp chuỗi vào SQL, dữ liệu người dùng có thể thay đổi cấu trúc câu query. Parameterized query tách câu lệnh khỏi giá trị, giúp giảm nguy cơ SQL/InfluxQL injection.

Trong InfluxDB 3 Core, named parameters có cú pháp **$parameter** và hiện được hỗ trợ trong biểu thức **WHERE**. Không dùng parameter thay tên table/column, SELECT, GROUP BY, function argument hoặc duration literal.

### 8.2. SQL POST có params

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT time, sensor, temperature_c FROM weather WHERE time >= $min_time AND temperature_c >= $min_temp AND sensor = $sensor ORDER BY time DESC",
  "params": {
    "min_time": "2026-12-01T00:00:00Z",
    "min_temp": 25.0,
    "sensor": "th-07"
  }
}
JSON
~~~

Giá trị tham số hỗ trợ null, boolean, unsigned integer, integer, double và string. Với time bound, truyền timestamp dạng string. Mọi placeholder trong query phải có giá trị tương ứng; thiếu tham số sẽ gây lỗi.

### 8.3. InfluxQL parameterized query

Endpoint /api/v3/query_influxql cũng hỗ trợ params:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT temperature_c FROM weather WHERE time >= $min_time AND temperature_c >= $min_temp AND sensor = $sensor",
  "params": {
    "min_time": "2026-12-01T00:00:00Z",
    "min_temp": 25.0,
    "sensor": "th-07"
  }
}
JSON
~~~

### 8.4. Giới hạn của parameters

Parameters chỉ thay thế giá trị trong predicate WHERE. Chúng không thay được identifier như tên table/column, không thay được hàm hoặc biểu thức GROUP BY, và không thay được literal INTERVAL. Nếu cần chọn table/column động, dùng allowlist ở tầng ứng dụng để chọn identifier đã được kiểm soát; không cho người dùng gửi identifier tùy ý.

Parameterized query tăng an toàn cho input, nhưng tài liệu hiện hành không hứa query caching hoặc hiệu năng nhanh hơn; mục tiêu chính là tách dữ liệu khỏi query text.

## 9. Response format và xử lý kết quả trong ứng dụng

### 9.1. Không giả định mọi response là JSON object giống nhau

Query API có thể trả JSON, JSONL, CSV hoặc Parquet. Ứng dụng cần:

1. Kiểm tra HTTP status trước khi parse body.
2. Đọc Content-Type để biết response thực tế.
3. Chọn parser tương ứng format đã yêu cầu.
4. Xử lý kết quả rỗng mà không coi đó là lỗi HTTP.
5. Đọc body lỗi khi status không thành công; không chỉ log một chuỗi "query failed".

JSON có thể phù hợp với kết quả nhỏ. JSONL cho phép xử lý từng dòng và phù hợp với kết quả lớn. CSV thuận tiện cho công cụ bảng tính; Parquet phù hợp pipeline phân tích cột nhưng cần parser binary tương thích.

### 9.2. Chunking và streaming

Với kết quả lớn, ưu tiên format có thể stream hoặc chia query theo khoảng thời gian. Đừng đọc toàn bộ response vào bộ nhớ nếu chỉ cần tổng hợp từng nhóm. Một số endpoint/format có thể stream kết quả theo cách riêng; kiểm tra behavior của API và HTTP client thực tế.

Ví dụ xử lý JSONL bằng shell:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour'" \
  --output weather.jsonl
~~~

Tệp weather.jsonl là output của request; trong ứng dụng production, nên xử lý stream trực tiếp nếu thư viện HTTP hỗ trợ và lưu trữ kết quả theo yêu cầu kiểm toán.

## 10. Giới hạn truy vấn và cách chia workload

### 10.1. Giới hạn khoảng thời gian trong InfluxDB 3 Core

Tài liệu hiện hành của **InfluxDB 3 Core** nêu giới hạn truy vấn time range khoảng **72 giờ** (áp dụng cho cả dữ liệu gần và lịch sử) nhằm bảo đảm hiệu năng. Giới hạn thực tế có thể thay đổi theo phiên bản, cấu hình hoặc edition; cần kiểm tra trước khi thiết kế báo cáo dài hạn.

Điều này có nghĩa một database có thể lưu dữ liệu lâu hơn 72 giờ nhưng query Core không nhất thiết được phép quét một khoảng rộng hơn trong một request. **Retention** và **query time range limit** là hai khái niệm khác nhau.

### 10.2. Chia truy vấn lịch sử thành cửa sổ

Nếu cần phân tích 30 ngày, chia thành các cửa sổ thời gian nhỏ hơn giới hạn, ví dụ từng 24 giờ:

~~~sql
SELECT sensor, COUNT(*) AS samples, AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time < TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY sensor;
~~~

Chạy tiếp cho từng ngày, ghi nhận window start/end và kết hợp kết quả ở tầng ứng dụng. Nếu cần mean tổng có trọng số, cộng tổng và count từng cửa sổ rồi chia tổng/count; không lấy trung bình không trọng số của các mean ngày nếu số mẫu mỗi ngày khác nhau.

### 10.3. Giới hạn payload và query cost

Không có một kích thước batch hoặc query phù hợp mọi deployment. Khi request quá lớn, proxy hoặc server có thể trả lỗi payload; khi query quá rộng, thời gian chạy và tài nguyên tăng. Theo dõi:

- Số dòng và số byte của write batch.
- Số row trả về, response bytes và thời gian query.
- Database, table, time range và filters được dùng.
- Tỷ lệ 4xx/5xx, timeout và số lần retry.
- Giới hạn concurrency và timeout ở client/proxy/server.

Giảm query cost bằng time predicate, chỉ chọn cột cần thiết, lọc tag/field hợp lý và dùng LIMIT khi chỉ cần mẫu kiểm tra. Tránh SELECT * trên bảng lớn nếu ứng dụng chỉ dùng hai cột.

## 11. Lỗi HTTP và chiến lược retry

| Status / triệu chứng | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- |
| **200** query | Query thực thi thành công | Parse đúng format; kiểm tra tập row có thể rỗng |
| **204** write | Write request được chấp nhận | Kiểm tra response semantics, partial write và readback theo chính sách |
| **400** | Line protocol hoặc query sai; partial write | Đọc body, phân loại dòng lỗi, không retry nguyên payload mù |
| **401** | Token thiếu/sai hoặc scheme sai | Kiểm tra Bearer token, expiry/rotation và secret injection |
| **403** | Token hợp lệ nhưng thiếu quyền | Cấp quyền tối thiểu cho database/action cần thiết |
| **404** | Database hoặc endpoint không tồn tại | Kiểm tra db, URL, path và phiên bản |
| **405** | HTTP method không được hỗ trợ | Dùng GET/POST đúng endpoint |
| **413** | Request vượt giới hạn proxy/server | Chia batch hoặc giảm response request size |
| **422** | Query/schema/giới hạn không thể xử lý | Đọc error detail; kiểm tra type, table/column/database limits |
| **429** | Rate limit/quá tải theo deployment | Giảm tốc, backoff, tôn trọng Retry-After nếu có |
| **5xx / timeout** | Lỗi server, network hoặc proxy | Retry có giới hạn, exponential backoff và đối soát trước khi gửi lại |

### 11.1. Không retry mọi lỗi như nhau

- Lỗi cú pháp, kiểu dữ liệu, thiếu quyền hoặc database sai cần sửa cấu hình/payload trước.
- Timeout không chứng minh server chưa ghi; request có thể đã được xử lý nhưng response bị mất.
- 429/5xx có thể retry sau backoff, nhưng phải giới hạn số lần và tổng thời gian.
- Partial write 400 trên native write endpoint cần xử lý theo body response; không gửi lại toàn batch nếu một phần đã ghi.

### 11.2. Idempotency ở tầng ứng dụng

InfluxDB xác định điểm bằng measurement/table, tag set và timestamp. Nếu retry một metric với cùng identity và cùng giá trị, việc gửi lại có thể tạo trạng thái tương đương với một lần ghi. Tuy nhiên nếu hai request có cùng identity nhưng field value khác, semantics merge/overwrite của InfluxDB 3 không bảo đảm giá trị ghi sau luôn thắng.

Vì vậy:

1. Giữ nguyên timestamp và payload của cùng một phép đo khi retry.
2. Không sinh timestamp mới chỉ để retry cùng event.
3. Với event nghiệp vụ, lưu event ID ở tầng nguồn/queue và xây dựng quy tắc deduplication phù hợp.
4. Đối soát kết quả bằng query/readback hoặc queue state trước khi quyết định gửi lại.

API ghi không tự tạo exactly-once transaction giữa InfluxDB và hệ thống phát sinh event.

## 12. Ví dụ tích hợp từ ứng dụng

### 12.1. Python gọi write API qua HTTP

Ví dụ dùng requests để gửi batch line protocol; cần cài package requests và thiết lập biến môi trường:

~~~python
import os
import requests

host = os.environ["INFLUXDB3_HOST"].rstrip("/")
token = os.environ["INFLUXDB3_AUTH_TOKEN"]
database = os.environ["INFLUXDB3_DATABASE"]

payload = "\n".join([
    "weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800",
    "weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800",
])

response = requests.post(
    f"{host}/api/v3/write_lp",
    params={
        "db": database,
        "precision": "second",
        "accept_partial": "false",
    },
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "text/plain; charset=utf-8",
    },
    data=payload.encode("utf-8"),
    timeout=(3.0, 15.0),
)

if response.status_code not in (200, 204):
    raise RuntimeError(
        f"InfluxDB write failed: {response.status_code}: {response.text}"
    )
~~~

Ví dụ này minh họa request đồng bộ và timeout connect/read. Trong production cần bổ sung retry có giới hạn cho lỗi tạm thời, parse partial response nếu accept_partial=true, log correlation ID và bảo vệ nội dung lỗi.

### 12.2. Python gọi SQL query API

~~~python
import os
import requests

host = os.environ["INFLUXDB3_HOST"].rstrip("/")
token = os.environ["INFLUXDB3_AUTH_TOKEN"]
database = os.environ["INFLUXDB3_DATABASE"]

query = """
SELECT sensor, AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY sensor
ORDER BY sensor
"""

response = requests.post(
    f"{host}/api/v3/query_sql",
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    },
    json={"db": database, "q": query, "format": "json"},
    timeout=(3.0, 30.0),
)
response.raise_for_status()
rows = response.json()
for row in rows:
    print(row["sensor"], row["mean_c"])
~~~

Kiểu response JSON phụ thuộc format và phiên bản API; ví dụ minh họa xử lý dạng danh sách object theo response documented của query API. Nếu API trả wrapper hoặc schema khác, đọc Content-Type và response contract trước khi parse.

### 12.3. Dùng parameterized query trong ứng dụng

Khi sensor hoặc ngưỡng đến từ input bên ngoài, dùng POST body có params:

~~~python
payload = {
    "db": database,
    "q": (
        "SELECT time, sensor, temperature_c FROM weather "
        "WHERE time >= $start_time AND sensor = $sensor "
        "AND temperature_c >= $minimum"
    ),
    "params": {
        "start_time": "2026-12-01T00:00:00Z",
        "sensor": "th-07",
        "minimum": 25.0,
    },
}

response = requests.post(
    f"{host}/api/v3/query_sql",
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    },
    json=payload,
    timeout=(3.0, 30.0),
)
response.raise_for_status()
~~~

Parameters chỉ áp dụng trong WHERE expressions. Nếu người dùng cần chọn measurement/table, dùng allowlist ở code; không truyền trực tiếp tên bảng tùy ý.

## 13. Lab: write → query → kiểm chứng bằng API

Lab chạy trên **InfluxDB 3 Core thử nghiệm**, database **api_lab** đã được tạo và token có quyền ghi/đọc database. Không dùng database production.

### Bước 1. Chuẩn bị biến môi trường

~~~bash
export INFLUXDB3_HOST="http://localhost:8181"
export INFLUXDB3_DATABASE="api_lab"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_LAB_TOKEN"
~~~

### Bước 2. Ghi hai điểm bằng native write API

~~~bash
curl --request POST \
  "$INFLUXDB3_HOST/api/v3/write_lp?db=$INFLUXDB3_DATABASE&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'LP'
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800
LP
~~~

Thay timestamp bằng hai mốc gần hiện tại nếu retention lab ngắn. Giữ precision=second tương ứng payload. Nếu request lỗi, đọc response body trước khi thử lại.

### Bước 3. Query bằng SQL

~~~bash
curl --get "$INFLUXDB3_HOST/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=$INFLUXDB3_DATABASE" \
  --data-urlencode "q=SELECT sensor, temperature_c, humidity_pct FROM weather ORDER BY time DESC LIMIT 10"
~~~

Kỳ vọng hai sensor th-07 và th-08, nhiệt độ 26.7 và 27.1, độ ẩm 74.2 và 70.5. Nếu query không có row, kiểm tra timestamp có nằm trong time range/retention, database, token và table name.

### Bước 4. Query cùng dữ liệu bằng InfluxQL

~~~bash
curl --get "$INFLUXDB3_HOST/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=$INFLUXDB3_DATABASE" \
  --data-urlencode 'q=SELECT temperature_c FROM weather WHERE time > now() - 1h'
~~~

Nếu dùng timestamp lịch sử, thay điều kiện now()-1h bằng khoảng chứa timestamp lab. Hai ngôn ngữ có cú pháp khác nhau nhưng đọc cùng database/table.

### Bước 5. Thử lỗi trên database lab riêng

- Gửi field type sai trong một table khác để quan sát lỗi schema.
- Dùng token không có quyền ghi để xác nhận 403.
- Gửi một batch có một dòng sai với accept_partial=true, đọc response body và xác định dòng bị từ chối.
- Lặp lại với accept_partial=false và so semantics.
- Gửi timestamp sai precision rồi query khoảng thời gian để thấy điểm nằm sai nơi hoặc bị từ chối.

Không dùng batch lỗi để thử trên table đang phục vụ production.

## 14. Checklist bảo mật và vận hành API

- [ ] Đúng phiên bản/edition và endpoint native v3.
- [ ] Database đã tồn tại, token có quyền đúng action/resource.
- [ ] Token truyền qua Authorization Bearer header, không nằm trong URL.
- [ ] HTTPS/TLS được xác minh khi qua mạng.
- [ ] Line protocol có escaping, field type và timestamp precision đúng.
- [ ] Batch được giới hạn theo số dòng và số byte.
- [ ] accept_partial được chọn có chủ đích và response body được phân tích.
- [ ] no_sync=false giữ mặc định nếu durability quan trọng.
- [ ] Query có time predicate và chỉ chọn cột cần thiết.
- [ ] Dùng params cho input trong WHERE; identifiers được kiểm soát bằng allowlist.
- [ ] Chọn format phù hợp; JSONL/Parquet cho kết quả lớn nếu client hỗ trợ.
- [ ] Retry có backoff, timeout, giới hạn số lần và idempotency ở producer.
- [ ] Có readback, metrics lỗi, latency, request size và audit log.
- [ ] Biết giới hạn time range hiện hành của Core và chia cửa sổ truy vấn phù hợp.

## 15. Câu hỏi tự kiểm tra

1. **Endpoint ghi line protocol native là gì?** POST /api/v3/write_lp.
2. **Endpoint SQL và InfluxQL là gì?** /api/v3/query_sql và /api/v3/query_influxql.
3. **Token v3 truyền ở đâu?** Authorization: Bearer TOKEN.
4. **precision=second có nghĩa gì?** Timestamp trong body được hiểu là Unix seconds.
5. **HTTP 400 trên write_lp có chắc chắn không ghi dòng nào?** Không nếu accept_partial=true; cần đọc body.
6. **accept_partial=false dùng khi nào?** Khi muốn từ chối cả batch nếu có dòng lỗi.
7. **no_sync=true đánh đổi điều gì?** Latency phản hồi thấp hơn nhưng giảm bảo đảm dữ liệu đã persist trước acknowledge.
8. **GET và POST query khác nhau thế nào?** GET truyền query parameters trên URL; POST truyền JSON body, phù hợp truy vấn dài hoặc params.
9. **Parameterized query thay được tên table không?** Không; chỉ hỗ trợ placeholder trong predicate WHERE theo tài liệu hiện hành.
10. **Query rỗng với HTTP 200 có nghĩa gì?** Query chạy thành công nhưng không có row trong phạm vi lọc; kiểm tra database/time range/filter.
11. **Có thể dùng Flux trên InfluxDB 3 Core không?** Không; dùng SQL hoặc InfluxQL.
12. **Retention 30 ngày có bảo đảm một query Core quét 30 ngày?** Không; query time range limit của Core là giới hạn riêng, hiện tài liệu mô tả khoảng 72 giờ.

## 16. Tài liệu chính thức

- [InfluxDB 3 Core Write APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/): API ghi và endpoint native/compatibility.
- [InfluxDB 3 Core write_lp endpoint](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): precision, accept_partial, no_sync và phản hồi ghi.
- [InfluxDB 3 Core Query data API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/): GET/POST, db, q, params, format và response codes.
- [Use the InfluxDB v3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/): truy vấn SQL/InfluxQL qua HTTP.
- [Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): named parameters, kiểu dữ liệu và giới hạn WHERE.
- [Parameterized InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/): sử dụng params với query_influxql.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL và giới hạn khoảng thời gian truy vấn.
- [InfluxDB 3 Core tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): token, quyền và quản trị credentials.

**Kết quả cần nhớ:** /api/v3/write_lp tiếp nhận line protocol; /api/v3/query_sql và /api/v3/query_influxql thực thi truy vấn; token, database, precision, format và tham số phải khớp hợp đồng API. Một tích hợp bền vững còn phải hiểu partial write, durability, response format, giới hạn query và retry, đồng thời chứng minh được dữ liệu bằng readback thay vì chỉ dựa vào một mã HTTP thành công.
