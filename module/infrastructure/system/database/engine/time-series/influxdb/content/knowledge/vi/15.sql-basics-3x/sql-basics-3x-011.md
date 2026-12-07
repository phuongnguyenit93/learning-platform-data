# Tham số truy vấn, định dạng đầu ra và đọc kết quả theo luồng

> **Chương:** SQL cơ bản (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Gửi truy vấn SQL tới InfluxDB 3 qua HTTP API, chọn tham số request, truyền giá trị an toàn bằng parameterized query, chọn định dạng JSON/JSONL/CSV/Parquet và đọc kết quả lớn theo luồng. Bài tập trung vào hợp đồng request/response và cách client tiêu thụ dữ liệu; cú pháp SELECT/WHERE cơ bản đã thuộc bài trước.

## 1. Từ câu SQL đến response mà ứng dụng có thể xử lý

Một dashboard có thể chạy câu SQL trong giao diện web, nhưng một service backend cần gửi cùng câu truy vấn qua HTTP, xác thực, truyền khoảng thời gian và site do người dùng chọn, rồi chuyển kết quả cho ứng dụng. Với InfluxDB 3 Core, HTTP SQL query API là:

```text
GET  /api/v3/query_sql
POST /api/v3/query_sql
```

Cả hai phương thức thực thi SQL trên database đã chọn. Khác nhau chủ yếu ở cách gửi tham số:

- **GET:** tham số nằm trong URL query string; thuận tiện cho truy vấn ngắn, đơn giản.
- **POST:** tham số nằm trong JSON request body; phù hợp với query dài, nhiều giá trị hoặc parameterized query.

Một request thành công không chỉ phụ thuộc câu SQL. Client cần chọn đúng database, token có quyền đọc, phương thức truyền query, format response và cách đọc body. Với result set lớn, lựa chọn định dạng đầu ra có ảnh hưởng trực tiếp đến bộ nhớ và khả năng xử lý từng hàng.

```mermaid
flowchart TD
    A["Ứng dụng tạo SQL + input"] --> B["POST hoặc GET /api/v3/query_sql"]
    B --> C["Authorization + database + format + params"]
    C --> D["InfluxDB 3 Query Engine"]
    D --> E{"Response format"}
    E --> J["JSON: một tài liệu JSON"]
    E --> L["JSONL: từng hàng trên từng dòng"]
    E --> V["CSV: header + các hàng"]
    E --> P["Parquet: dữ liệu nhị phân dạng cột"]
    J --> R["Client parse response"]
    L --> S["Client đọc và xử lý từng dòng"]
    V --> T["CSV parser đọc tuần tự"]
    P --> U["Lưu file / đọc bằng Parquet engine"]
```

Trong bài này, endpoint và ví dụ hướng tới **InfluxDB 3 Core**. InfluxDB 3 Enterprise/Cloud có API query tương tự theo tài liệu sản phẩm, nhưng host, TLS, quyền và khả năng cụ thể cần được xác nhận ở môi trường triển khai.

## 2. Các tham số của HTTP SQL query API

### 2.1. Endpoint và phương thức

| Thành phần | GET | POST |
|---|---|---|
| Path | `/api/v3/query_sql` | `/api/v3/query_sql` |
| SQL | Query parameter `q` | JSON property `q` |
| Database | Query parameter `db` | JSON property `db` |
| Response format | Query parameter `format` | JSON property `format` |
| Parameter values | Query parameter `params` dạng JSON-encoded | JSON property `params` |
| Request body | Không cần cho cách truyền query string | JSON, `Content-Type: application/json` |
| Trường hợp phù hợp | Query ngắn, ít tham số | Query dài, query có parameters, tích hợp ứng dụng |

Trong cả hai trường hợp, `db` và `q` là bắt buộc đối với SQL query API. `format` và `params` là tùy chọn. Nếu không chỉ định format, HTTP API mặc định trả JSON.

### 2.2. Ý nghĩa từng tham số

| Tham số | Bắt buộc? | Ý nghĩa |
|---|---|---|
| `db` | Có | Tên database cần truy vấn |
| `q` | Có | Câu SQL cần thực thi |
| `format` | Không | Định dạng response: `json`, `jsonl`, `csv`, `pretty` hoặc `parquet` |
| `params` | Không | Các cặp tên-tham số và giá trị cho parameterized query |

Database được chọn ở request, còn table nằm trong mệnh đề `FROM` của câu SQL. Ví dụ `db=plant_ops` chọn database; `FROM environment` chọn table trong database đó. Không nhầm tên database với tên table.

### 2.3. Authentication và headers

Request cần token có quyền query/read trên database. Header phổ biến:

```http
Authorization: Bearer YOUR_DATABASE_TOKEN
Content-Type: application/json
Accept: application/jsonl
```

- `Authorization` mang token. Ví dụ InfluxDB 3 dùng scheme `Bearer`.
- `Content-Type: application/json` mô tả JSON request body của POST.
- `Accept` cho biết kiểu response client có thể nhận. Tài liệu API liệt kê `application/json`, `application/jsonl`, `text/csv` và `application/vnd.apache.parquet`.
- Tham số `format` chọn format theo tên ngắn; có thể gửi trong query string hoặc JSON body theo phương thức đang dùng.

Không đưa token vào URL hoặc tham số `q`. URL thường được ghi trong access log, proxy log và lịch sử terminal. Dùng header Authorization và bảo vệ token như secret.

## 3. Gửi query bằng GET

### 3.1. Khi nào GET phù hợp?

GET thuận tiện khi query ngắn, không có nhiều tham số và có thể URL-encode an toàn. Ví dụ lấy năm bản ghi mới nhất từ table `cpu`:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 5" \
  --data-urlencode "format=json"
```

`--get` yêu cầu curl tạo GET request. `--data-urlencode` mã hóa từng tham số đúng cách, đặc biệt hữu ích khi SQL chứa dấu cách, dấu nháy, dấu cộng hoặc ký tự đặc biệt.

Ví dụ trên dùng URL local mặc định của InfluxDB 3 Core. Thay hostname, scheme và port bằng endpoint thực tế; không mặc định dịch vụ managed cũng dùng localhost.

### 3.2. Vì sao nên dùng --data-urlencode?

Không nên tự ghép SQL vào URL bằng nối chuỗi đơn giản. SQL có thể chứa dấu cách và xuống dòng, dấu nháy đơn cho string literal, dấu ngoặc, toán tử so sánh và ký tự Unicode trong tên tag hoặc giá trị chuỗi.

Nếu URL không được encode đúng, server có thể nhận query bị cắt hoặc hiểu sai tham số. Dùng thư viện HTTP hoặc chức năng URL-encode chuẩn của client để mã hóa từng query parameter.

### 3.3. Giới hạn thực tế của GET

GET không thuận tiện cho SQL dài hoặc request có nhiều giá trị động. URL còn có giới hạn kích thước tùy browser, proxy và server; query string cũng thường được ghi vào log. Với query phức tạp, nhiều parameter hoặc ứng dụng backend, POST JSON thường dễ kiểm soát hơn.

## 4. Gửi query bằng POST JSON

### 4.1. Cấu trúc request body

POST đặt các tham số trong một JSON object:

```json
{
  "db": "plant_ops",
  "q": "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 5",
  "format": "jsonl"
}
```

Gửi bằng curl:

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '\''15 minutes'\'' ORDER BY time DESC LIMIT 5",
    "format": "jsonl"
  }'
```

Trong shell, dấu nháy của JSON và SQL có thể cần escape. Với ứng dụng thật, dùng JSON serializer của ngôn ngữ để tạo body; không tự ghép chuỗi JSON bằng cách nối input chưa escape.

### 4.2. GET hay POST?

| Tiêu chí | GET | POST |
|---|---|---|
| Query ngắn, thử nhanh | Rất phù hợp | Phù hợp |
| SQL nhiều dòng | URL khó đọc | JSON dễ đọc và bảo trì |
| Parameterized query | Có thể truyền params dạng JSON-encoded trong query string | Truyền object params tự nhiên trong JSON |
| URL log/history | Query nằm trong URL | Query nằm trong body |
| Body có cấu trúc | Không | Có |
| Khuyến nghị cho service | Dùng khi request đơn giản | Thường nên chọn cho request phức tạp |

POST không tự làm query nhanh hơn. Lựa chọn phương thức chủ yếu ảnh hưởng cách biểu diễn, giới hạn URL và khả năng bảo trì request.

## 5. Parameterized query: truyền giá trị mà không ghép SQL

### 5.1. Vì sao cần parameterization?

Giả sử người dùng dashboard chọn site và ngưỡng nhiệt độ. Cách nguy hiểm là ghép trực tiếp input vào SQL:

```text
sql = "SELECT * FROM environment WHERE site = '" + userSite + "'"
```

Nếu input chứa dấu nháy hoặc đoạn SQL có chủ đích, cấu trúc query có thể bị thay đổi. Parameterized query giữ cấu trúc SQL cố định và truyền giá trị riêng trong `params`. InfluxDB xử lý input như dữ liệu theo kiểu được hỗ trợ, không thực thi nó như một phần câu SQL.

### 5.2. Placeholder có tên

Trong SQL, viết placeholder bằng dấu `$` theo sau là tên parameter:

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= $min_time
  AND site = $site
  AND temp_c >= $min_temp
LIMIT 100;
```

Giá trị được gửi riêng:

```json
{
  "min_time": "2026-12-07T00:00:00Z",
  "site": "hn_plant",
  "min_temp": 28.0
}
```

Placeholder `$min_time`, `$site` và `$min_temp` phải có giá trị tương ứng. Nếu thiếu parameter được tham chiếu trong query, InfluxDB trả lỗi.

### 5.3. Ví dụ POST parameterized query

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, site, device_id, temp_c FROM environment WHERE time >= $min_time AND site = $site AND temp_c >= $min_temp ORDER BY time DESC LIMIT 100",
    "params": {
      "min_time": "2026-12-07T00:00:00Z",
      "site": "hn_plant",
      "min_temp": 28.0
    },
    "format": "jsonl"
  }'
```

`params` là object ánh xạ tên placeholder không có ký tự `$` sang giá trị JSON. Trong ví dụ, SQL giữ nguyên cấu trúc còn ba giá trị được cung cấp riêng.

Với GET, `params` là một JSON-encoded query parameter nên cần URL-encode toàn bộ JSON. Với POST, object JSON dễ đọc và ít lỗi escape hơn; do đó POST thường phù hợp hơn khi dùng nhiều parameters.

Ví dụ GET với hai parameter; curl mã hóa cả SQL lẫn JSON params:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode 'q=SELECT time, site, temp_c FROM environment WHERE site = $site AND temp_c >= $threshold' \
  --data-urlencode 'params={"site":"hn_plant","threshold":28.0}' \
  --data-urlencode "format=jsonl"
```

### 5.4. Các kiểu dữ liệu parameter được hỗ trợ

InfluxDB 3 hỗ trợ các kiểu giá trị:

| Kiểu | Ví dụ JSON | Trường hợp sử dụng |
|---|---|---|
| String | `"Kitchen"` | Tag hoặc field chuỗi |
| Double / float64 | `22.5` | Ngưỡng nhiệt độ, tỷ lệ |
| Integer / int64 | `120` | Bộ đếm, số lượng |
| Unsigned integer / uint64 | `1200` | Giá trị số nguyên không âm |
| Boolean | `true` | Trạng thái bật/tắt |
| Null | `null` | Giá trị null khi biểu thức hỗ trợ |

Giá trị phải tương thích với kiểu cột trong schema. Không truyền số dưới dạng chuỗi nếu muốn so sánh số; ví dụ `22.5` khác `"22.5"`.

### 5.5. Parameter hóa timestamp

Có thể truyền timestamp literal dưới dạng string parameter:

```sql
SELECT time, room, temp
FROM home
WHERE time >= $start_time
  AND time < $stop_time;
```

Body:

```json
{
  "db": "home",
  "q": "SELECT time, room, temp FROM home WHERE time >= $start_time AND time < $stop_time",
  "params": {
    "start_time": "2026-12-07T00:00:00Z",
    "stop_time": "2026-12-08T00:00:00Z"
  }
}
```

InfluxDB diễn giải string parameter trong so sánh với cột time như timestamp literal. Dùng ISO 8601 có timezone rõ ràng để tránh nhầm UTC với giờ địa phương.

### 5.6. Những vị trí không hỗ trợ parameter

Trong InfluxDB 3, parameters được hỗ trợ trong biểu thức predicate của `WHERE`. Không giả định placeholder có thể thay mọi phần của SQL.

| Không nên parameter hóa | Ví dụ không hỗ trợ theo quy tắc hiện tại | Cách xử lý |
|---|---|---|
| Tên table | `FROM $table_name` | Chọn table từ allowlist ở ứng dụng |
| Tên cột trong SELECT | `SELECT $column` | Ánh xạ lựa chọn hợp lệ sang query template |
| GROUP BY | `GROUP BY $tag` | Chọn cấu trúc query đã định nghĩa trước |
| Đối số hàm | `avg($temp)` | Viết tên cột cố định trong SQL |
| Duration literal | `INTERVAL $minutes` | Dùng một tập query template hoặc interval cố định đã kiểm tra |

Nếu ứng dụng cho phép người dùng chọn table hoặc cột, không nối trực tiếp input tùy ý. Kiểm tra input với danh sách identifier hợp lệ rồi chọn một query template đã định nghĩa. Parameterization bảo vệ **giá trị** trong WHERE; nó không thay thế validation cho cấu trúc SQL động.

### 5.7. Parameterized query không phải prepared statement

Cần phân biệt ba khái niệm:

- **Parameterized query:** SQL có placeholder và request gửi các giá trị riêng trong `params`.
- **Prepared statement:** cơ chế chuẩn bị/biên dịch statement để tái sử dụng theo giao thức hoặc engine.
- **Query cache:** lưu kết quả hoặc kế hoạch query để giảm chi phí cho lần chạy sau.

Parameterized query của InfluxDB 3 giúp tách cấu trúc query khỏi dữ liệu đầu vào và giảm nguy cơ SQL injection. Tính năng này hiện không đồng nghĩa với DataFusion prepared statements, query caching hay lợi ích hiệu năng tự động. Đừng triển khai benchmark với giả định parameterization làm query nhanh hơn.

## 6. Chọn định dạng đầu ra

HTTP SQL API hỗ trợ các format `json`, `jsonl`, `csv`, `pretty` và `parquet`. Mặc định là `json`.

| Format | Cấu trúc | Điểm mạnh | Khi dùng |
|---|---|---|---|
| `json` | Một tài liệu JSON chứa các hàng | Phổ biến, dễ tích hợp | Result set nhỏ/vừa, API ứng dụng |
| `jsonl` | Mỗi hàng là một JSON object trên một dòng | Đọc tuần tự, thân thiện với streaming | Result set lớn, pipeline xử lý từng hàng |
| `csv` | Dòng header và các record CSV | Gọn, tương thích spreadsheet và công cụ ETL | Export dạng bảng |
| `pretty` | Bảng căn cột dễ đọc | Dễ quan sát bằng terminal | Thử nghiệm, thao tác thủ công |
| `parquet` | File nhị phân dạng cột | Hiệu quả cho analytics và lưu trữ file | Data lake, Spark, DuckDB, Arrow/Parquet tooling |

### 6.1. JSON: dễ dùng với ứng dụng

Ví dụ JSON result minh họa:

```json
[
  {
    "time": "2026-12-07T08:00:00Z",
    "room": "Kitchen",
    "temp": 23.1
  },
  {
    "time": "2026-12-07T08:05:00Z",
    "room": "Kitchen",
    "temp": 23.4
  }
]
```

JSON thuận tiện khi client muốn parse toàn bộ response thành array/object. Với result set lớn, cách parse toàn bộ có thể làm tăng bộ nhớ vì ứng dụng thường giữ nhiều hàng cùng lúc. Nếu cần xử lý tuần tự, ưu tiên JSONL.

### 6.2. JSONL: mỗi hàng một JSON object

JSONL (*JSON Lines*) tách các hàng bằng newline:

```json
{"time":"2026-12-07T08:00:00Z","room":"Kitchen","temp":23.1}
{"time":"2026-12-07T08:05:00Z","room":"Kitchen","temp":23.4}
{"time":"2026-12-07T08:10:00Z","room":"Living Room","temp":22.8}
```

Mỗi dòng là một JSON document độc lập. Client có thể đọc một dòng, parse thành object, xử lý hoặc ghi sang hệ thống khác, rồi giải phóng object trước khi đọc dòng kế tiếp. InfluxData khuyến nghị JSONL cho query response vì format này trả kết quả theo luồng và phù hợp xử lý dữ liệu lớn.

JSONL không có dấu ngoặc mảng bao quanh toàn bộ kết quả. Đừng dùng JSON parser yêu cầu một JSON array duy nhất cho response JSONL; hãy parse từng dòng độc lập.

### 6.3. CSV: tiện trao đổi dạng bảng

Ví dụ:

```csv
time,room,temp
2026-12-07T08:00:00Z,Kitchen,23.1
2026-12-07T08:05:00Z,Kitchen,23.4
2026-12-07T08:10:00Z,Living Room,22.8
```

CSV có header để ánh xạ cột. Tuy nhiên, giá trị chuỗi có thể chứa dấu phẩy, dấu nháy kép hoặc newline; client phải dùng CSV parser đúng chuẩn, không tự tách bằng dấu phẩy. Với dữ liệu có Unicode, kiểm tra encoding UTF-8.

### 6.4. Pretty: dành cho người đọc

`pretty` tạo bảng căn cột dễ nhìn trong terminal. Đây là format tiện khi kiểm tra nhanh một query hoặc trình diễn kết quả. Không nên chọn pretty làm giao thức trao đổi giữa các service vì ứng dụng phải parse một định dạng trình bày thay vì format dữ liệu ổn định.

### 6.5. Parquet: dữ liệu nhị phân dạng cột

Parquet phù hợp khi cần chuyển result set sang hệ thống analytics hoặc lưu file để xử lý offline. Đây là format nhị phân, không phải text. Client HTTP cần ghi response thành file hoặc chuyển bytes đến một Parquet reader.

Ví dụ lưu response:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: application/vnd.apache.parquet" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'" \
  --data-urlencode "format=parquet" \
  --output cpu-last-hour.parquet
```

Không in bytes Parquet ra terminal và không mở bằng text editor. Kiểm tra file bằng công cụ đọc Parquet như DuckDB, PyArrow hoặc engine analytics tương thích.

## 7. format parameter và Accept header

Hai phần này có vai trò liên quan nhưng không nên nhầm lẫn:

- `format` là tham số của query API, dùng tên ngắn như `jsonl` hoặc `parquet`.
- `Accept` là HTTP request header mô tả MIME type client chấp nhận.

Ví dụ JSONL:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu LIMIT 20" \
  --data-urlencode "format=jsonl"
```

Ví dụ CSV:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu LIMIT 20" \
  --data-urlencode "format=csv"
```

Trong tích hợp, giữ format và Accept nhất quán. Nếu client chỉ hiểu JSONL mà server trả CSV, parser sẽ lỗi dù câu SQL chạy thành công. Với Parquet, dùng MIME type nhị phân được API tài liệu hóa và ghi response vào file.

## 8. Đọc kết quả lớn theo luồng

### 8.1. Vì sao streaming giảm áp lực bộ nhớ?

Giả sử query trả về vài triệu điểm CPU. Nếu ứng dụng tải toàn bộ response JSON rồi parse thành một array, bộ nhớ phải chứa response text và các object sau parse. Trong khi đó, nếu dùng JSONL:

1. Client nhận một phần response.
2. Tách các dòng JSON hoàn chỉnh.
3. Parse một dòng thành record.
4. Ghi record vào file, queue hoặc phép tổng hợp.
5. Giải phóng record và tiếp tục đọc.

Bộ nhớ ứng dụng có thể được giữ gần mức một vài buffer và batch đang xử lý thay vì tỷ lệ thuận với toàn bộ result set.

### 8.2. JSONL streaming bằng curl

Dùng `--no-buffer` (bí danh `-N`) để curl không giữ output trong buffer stdout:

```bash
curl --no-buffer --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 day'" \
  --data-urlencode "format=jsonl"
```

Mỗi JSON object được hiển thị trên một dòng. Đây là cách đơn giản để quan sát server đang trả dữ liệu theo luồng; với production, ứng dụng cần parse và xử lý record thay vì chỉ in terminal.

HTTP transport có thể chia bytes thành các network chunk bất kỳ. Một chunk mạng không nhất thiết tương ứng đúng một JSON line hoặc một hàng dữ liệu. Client phải xử lý trường hợp một dòng bị chia qua nhiều chunk hoặc nhiều dòng đến trong cùng một chunk.

### 8.3. Đọc JSONL từng dòng bằng Python

Ví dụ dùng thư viện `requests`:

```python
import json
import os
import requests

url = os.environ.get(
    "INFLUX_QUERY_URL",
    "http://localhost:8181/api/v3/query_sql",
)
token = os.environ["INFLUX_TOKEN"]

payload = {
    "db": "plant_ops",
    "q": """
        SELECT time, host, usage_idle
        FROM cpu
        WHERE time >= now() - INTERVAL '1 day'
        ORDER BY time DESC
    """,
    "format": "jsonl",
}

with requests.post(
    url,
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/jsonl",
    },
    json=payload,
    stream=True,
    timeout=(5, 120),
) as response:
    response.raise_for_status()
    response.encoding = "utf-8"

    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue

        row = json.loads(line)
        # Xử lý một record rồi chuyển sang record tiếp theo.
        process_row(row)
```

`process_row` là hàm do ứng dụng định nghĩa, ví dụ ghi vào file, cập nhật thống kê hoặc gửi vào queue. Ví dụ dùng `stream=True` và `iter_lines()` để không tải toàn bộ response trước khi bắt đầu xử lý.

Trong production:

- Đặt connect/read timeout theo SLA của query.
- Gọi `raise_for_status()` trước khi parse body để phát hiện HTTP error.
- Xử lý exception JSON decode, timeout và mất kết nối.
- Không giữ toàn bộ record trong list nếu mục tiêu là streaming.
- Đóng response khi kết thúc hoặc khi hủy xử lý; context manager ở ví dụ đảm nhiệm việc này.

### 8.4. Đọc CSV theo luồng

CSV cần parser giữ trạng thái vì một field có thể chứa dấu phẩy, dấu nháy hoặc newline đã được escape. Không dùng cách tự tách từng dòng bằng dấu phẩy:

```python
# Không an toàn: CSV field có thể chứa dấu phẩy.
columns = line.split(",")
```

Thay vào đó, dùng module `csv`:

```python
import csv
import os
import requests

url = os.environ.get(
    "INFLUX_QUERY_URL",
    "http://localhost:8181/api/v3/query_sql",
)
token = os.environ["INFLUX_TOKEN"]

payload = {
    "db": "plant_ops",
    "q": "SELECT time, host, usage_idle FROM cpu LIMIT 100000",
    "format": "csv",
}

with requests.post(
    url,
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "text/csv",
    },
    json=payload,
    stream=True,
    timeout=(5, 120),
) as response:
    response.raise_for_status()

    response.encoding = "utf-8"

    def csv_lines():
        for line in response.iter_lines(decode_unicode=True):
            if line is not None:
                yield line + "\n"

    reader = csv.DictReader(csv_lines())

    for row in reader:
        process_row(row)
```

`csv.DictReader` sử dụng header để ánh xạ tên cột sang giá trị. `newline=""` giúp module csv xử lý newline theo quy tắc của nó. Khi dùng streaming, tránh gọi `response.text` hoặc `response.content` vì hai thuộc tính này tải toàn bộ body vào bộ nhớ.

### 8.5. Đọc JSON array khác JSONL

Nếu response là `json`, body thường là một JSON array. Client đơn giản có thể parse toàn bộ tài liệu rồi lặp qua các hàng. Cách này tiện nhưng thường cần parse toàn bộ document trước khi xử lý. Với result set lớn, chọn JSONL và parser theo dòng. Đổi format không thay đổi ý nghĩa SQL; nó thay đổi cách client nhận và giải mã kết quả.

### 8.6. Parquet không đọc như text stream

Với Parquet, lưu response bytes thành file rồi mở bằng Parquet reader. Một ứng dụng có thể tải file về storage hoặc xử lý bằng Arrow/DuckDB. Không dùng line reader hoặc JSON parser cho Parquet. Nếu cần xử lý incrementally, chọn công cụ Parquet có hỗ trợ đọc row group/batch và quản lý vòng đời file.

## 9. Phân biệt streaming với chunked InfluxQL API

InfluxDB 3 có endpoint tương thích v1 `/query` cho InfluxQL. Endpoint này có các tham số `chunked` và `chunk_size` để chia response thành các chunk record; mặc định `chunk_size` là 10.000 khi bật chunking.

Không mang các tham số đó sang endpoint SQL `/api/v3/query_sql`:

| Endpoint | Ngôn ngữ | Cách điều khiển output lớn |
|---|---|---|
| `/api/v3/query_sql` | SQL | Chọn `format=jsonl` để nhận từng JSON record theo luồng; có thể chọn CSV/Parquet theo consumer |
| `/api/v3/query_influxql` | InfluxQL v3 API | Dùng các format được endpoint hỗ trợ; kiểm tra tài liệu endpoint |
| `/query` | InfluxQL v1-compatible | Có `chunked=true` và `chunk_size` |

`chunked` không phải tham số tổng quát để bật streaming cho SQL query API. Với SQL 3.x, chọn format phù hợp, giới hạn query hợp lý và đọc response theo luồng ở client.

## 10. Đọc response và xử lý lỗi

### 10.1. HTTP status code thường gặp

| Status | Ý nghĩa ở mức HTTP | Việc cần kiểm tra |
|---|---|---|
| `200 OK` | Request được chấp nhận và trả kết quả | Đọc hết body, parse đúng format, xác minh dữ liệu đầy đủ |
| `400 Bad Request` | Request hoặc query không hợp lệ | Kiểm tra JSON, db, q, format, params và cú pháp SQL |
| `401 Unauthorized` | Thiếu hoặc sai credential | Kiểm tra Authorization và token |
| `403 Forbidden` | Token không có quyền truy cập tài nguyên | Kiểm tra quyền đọc database |
| `404 Not Found` | Database hoặc endpoint không tồn tại | Kiểm tra tên database, host và path |
| `405 Method Not Allowed` | Phương thức HTTP không được endpoint chấp nhận | Dùng GET hoặc POST đúng API |
| `422 Unprocessable Entity` | Request có cấu trúc nhưng không thể xử lý theo semantics | Đọc error body, kiểu parameter và query |

Các mã trên là nhóm response được tài liệu API liệt kê; chi tiết thông báo và hành vi có thể khác theo phiên bản/edition. Không chỉ kiểm tra câu SQL mà bỏ qua HTTP status.

### 10.2. HTTP 200 chưa đủ để khẳng định đã đọc hết dữ liệu

Với response dạng stream, ứng dụng cần kiểm tra:

- HTTP status ban đầu.
- Content type/format thực tế.
- Từng record có parse được không.
- Stream có kết thúc bình thường không.
- Số hàng hoặc checkpoint cuối có phù hợp kỳ vọng không.

Một số phiên bản InfluxDB 3 có ghi nhận trường hợp query vượt memory limit sau khi response đã bắt đầu stream; client có thể nhận một phần kết quả rồi stream kết thúc sớm. Vì vậy, đừng coi vài dòng JSONL đầu tiên là toàn bộ kết quả. Khi query lớn, theo dõi lỗi server, query telemetry/log và thu hẹp time range hoặc số cột nếu cần.

### 10.3. Retry phải có chủ đích

Query đọc dữ liệu thường có thể retry khi lỗi kết nối tạm thời, nhưng cần tránh vòng lặp retry vô hạn. Dùng backoff, giới hạn số lần thử và ghi nhận query/database/format (không ghi token). Nếu đã nhận một phần stream rồi mất kết nối, phải xác định cách tiếp tục hoặc chạy lại query theo cửa sổ/checkpoint; không nối mù phần response mới vào phần cũ vì có thể trùng hàng.

## 11. Lựa chọn format theo người tiêu thụ

| Người tiêu thụ | Format gợi ý | Lý do |
|---|---|---|
| Dashboard/API backend trả ít hàng | JSON | Dễ parse thành object |
| Pipeline đọc hàng triệu hàng | JSONL | Xử lý record từng dòng |
| Spreadsheet hoặc công cụ ETL | CSV | Phổ biến, dễ trao đổi |
| Operator kiểm tra nhanh | Pretty | Dễ đọc bằng mắt |
| Data lake / phân tích cột | Parquet | Binary columnar, phù hợp engine analytics |
| Python/Arrow analytics | Parquet hoặc Flight Arrow | Giảm chuyển đổi nếu downstream hỗ trợ |

Không có format tốt nhất cho mọi trường hợp. Chọn theo kích thước result set, parser, yêu cầu streaming, khả năng giữ kiểu dữ liệu và hệ thống nhận dữ liệu.

## 12. CLI và Flight: các con đường nhận kết quả khác

### 12.1. influxdb3 CLI

CLI `influxdb3 query` cho phép chọn format tương tự HTTP API:

```bash
influxdb3 query \
  --database plant_ops \
  --format jsonl \
  "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'"
```

Các format thường dùng là `pretty`, `json`, `jsonl`, `csv` và `parquet`. Khi xuất Parquet qua CLI, chỉ định đường dẫn output:

```bash
influxdb3 query \
  --database plant_ops \
  --format parquet \
  --output cpu-last-hour.parquet \
  "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'"
```

CLI phù hợp với operator và script chạy trong môi trường có cấu hình token/host. Đối với ứng dụng web hoặc service, HTTP API thường dễ tích hợp hơn.

### 12.2. Flight RPC trả Arrow

InfluxDB 3 còn hỗ trợ query qua Flight/gRPC. Flight client nhận Arrow record batches, phù hợp ứng dụng phân tích dùng Arrow-native API. Đây là giao thức truyền dữ liệu khác HTTP JSON/CSV/Parquet; client cần Flight endpoint, gRPC và credential đúng sản phẩm.

Nếu dùng Flight RPC native client có hỗ trợ parameterized query, parameters được truyền theo ticket của Flight. Không mặc định mọi Flight client đều hỗ trợ. InfluxDB hiện không hỗ trợ parameterized query hoặc DataFusion prepared statement qua Flight SQL/Flight SQL clients. Khi cần parameterized SQL, xác minh client và giao thức cụ thể; HTTP `/api/v3/query_sql` là lựa chọn được tài liệu hóa trong bài này.

## 13. Bảo mật và vận hành

- Dùng token có quyền đọc database cần thiết; không dùng token admin cho dashboard.
- Truyền token qua `Authorization: Bearer`, không đặt trong URL, query string hoặc SQL.
- Dùng HTTPS trên mạng không tin cậy và xác minh certificate.
- Dùng parameterized query cho giá trị do người dùng nhập trong WHERE.
- Với table/column động, kiểm tra allowlist identifier trước khi chọn query template.
- Không ghi token, request header Authorization hoặc dữ liệu nhạy cảm vào log.
- Đặt time range và giới hạn kết quả theo nhu cầu; streaming giảm memory client nhưng không làm query scan ít dữ liệu hơn một cách tự động.
- Đặt timeout, giới hạn concurrency và chính sách retry theo SLA.
- Đọc đến EOF và xác minh response hoàn chỉnh; stream dở dang không được coi là export hoàn tất.
- Với Parquet, lưu file vào vị trí có kiểm soát quyền và dọn dữ liệu tạm theo chính sách lưu trữ.

## 14. Bài thực hành: query parameterized và đọc JSONL

### 14.1. Chuẩn bị

Giả sử database `plant_ops` có table `environment` với cột `time`, `site`, `device_id` và `temp_c`. Token được nạp vào biến môi trường `INFLUX_TOKEN`. Thay endpoint và tên database/table theo lab thật.

### 14.2. Gửi query có parameters

```bash
curl --no-buffer --request POST \
  "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/jsonl" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, site, device_id, temp_c FROM environment WHERE time >= $start_time AND site = $site AND temp_c >= $threshold ORDER BY time DESC",
    "params": {
      "start_time": "2026-12-07T00:00:00Z",
      "site": "hn_plant",
      "threshold": 28.0
    },
    "format": "jsonl"
  }'
```

Kỳ vọng: response gồm các JSON object theo từng dòng, mỗi object là một hàng có time, site, device_id và temp_c. Dữ liệu thực tế phụ thuộc các point có trong database.

### 14.3. Xử lý từng record

Dùng Python `requests` với `stream=True` và `iter_lines()` như mục 8.3. Trong hàm xử lý:

- Xác thực giá trị `site` và `device_id`.
- Ghi từng record vào file hoặc queue.
- Đếm số hàng và lưu checkpoint cuối.
- Giải phóng record sau khi xử lý.
- Báo lỗi nếu response bị ngắt hoặc JSON line không hợp lệ.

Không tích lũy tất cả record vào một list nếu mục tiêu là xử lý dữ liệu lớn.

### 14.4. Thử đổi format

Chạy cùng SQL với các format:

1. `json` để parse thành JSON array.
2. `jsonl` để xử lý từng dòng.
3. `csv` để mở bằng spreadsheet hoặc ETL.
4. `pretty` để quan sát nhanh.
5. `parquet` để lưu file và đọc bằng DuckDB/PyArrow.

So sánh kích thước response, thời gian nhận record đầu tiên, tổng thời gian, peak memory client và mức độ thuận tiện cho consumer. Không điền số liệu giả định; kết quả phụ thuộc query, dữ liệu, phiên bản và mạng.

## 15. Bài tập và lời giải

### Bài 1 — Chọn GET hay POST

Một query SQL ngắn chỉ có database và câu SELECT đơn giản. Bạn cần thử nhanh bằng curl.

**Đáp án:** GET với `--data-urlencode` là phù hợp. Nếu query dài hoặc có `params`, POST JSON dễ đọc và ít lỗi encode hơn.

### Bài 2 — Chống SQL injection

Người dùng nhập site cần lọc. Ứng dụng đang nối trực tiếp input vào chuỗi SQL.

**Đáp án:** dùng placeholder `$site` trong WHERE và gửi `params: {"site":"..."}`. Không nối input trực tiếp vào SQL. Nếu người dùng được chọn tên table/column, xác thực bằng allowlist vì parameters không thay thế identifier.

### Bài 3 — Chọn format cho result set lớn

Một pipeline cần xử lý liên tục hàng trăm nghìn hàng và ghi từng hàng sang hệ thống khác.

**Đáp án:** ưu tiên JSONL để parse từng dòng và giải phóng record sau khi xử lý. Nếu downstream hỗ trợ Parquet/Arrow và cần analytics cột, cân nhắc Parquet hoặc Flight.

### Bài 4 — Vì sao JSONL parser lỗi?

Ứng dụng nhận response JSONL nhưng gọi parser một lần cho toàn body như thể đó là một JSON array.

**Đáp án:** JSONL là nhiều JSON document độc lập, mỗi document trên một dòng. Dùng line reader và parse từng dòng; không yêu cầu dấu ngoặc vuông bao toàn bộ response.

### Bài 5 — Vì sao chunked=true không có tác dụng với SQL API?

Ứng dụng gửi `chunked=true` tới `/api/v3/query_sql` và mong server chia response theo `chunk_size`.

**Đáp án:** tham số `chunked`/`chunk_size` thuộc endpoint InfluxQL v1-compatible `/query`. Với SQL v3 API, chọn `format=jsonl` và đọc response theo luồng.

### Bài 6 — Parameter hóa tên table

Ứng dụng thử query `SELECT * FROM $table` và nhận lỗi.

**Đáp án:** parameters chỉ hỗ trợ trong predicate WHERE, không dùng để thay tên table, tên cột hoặc cấu trúc SQL. Chọn table từ allowlist và tạo query template đã kiểm tra.

### Bài 7 — Stream kết thúc sớm

Ứng dụng nhận HTTP 200 và vài nghìn dòng JSONL, sau đó kết nối kết thúc trước khi hoàn tất export.

**Đáp án:** không coi response partial là thành công. Kiểm tra lỗi server/query telemetry và memory limit; xác minh stream hoàn tất, rồi chạy lại theo time window/checkpoint nhỏ hơn. Không nối response mới mù quáng vào phần cũ.

### Câu hỏi tự kiểm tra

1. **Endpoint SQL HTTP của InfluxDB 3 Core là gì?** `/api/v3/query_sql`.
2. **GET và POST khác nhau ở đâu?** GET truyền tham số qua URL query string; POST truyền JSON body.
3. **db và q có bắt buộc không?** Có, đối với SQL query API.
4. **format mặc định là gì?** JSON.
5. **JSONL khác JSON array thế nào?** Mỗi hàng là một JSON object trên một dòng, không có array envelope.
6. **Format nào được khuyến nghị cho streaming row-by-row?** JSONL.
7. **CSV cần parser gì?** CSV parser chuẩn, không dùng split dấu phẩy.
8. **Parquet có phải text không?** Không, là binary columnar format.
9. **Parameter placeholder viết thế nào?** Dùng `$parameter_name` trong biểu thức WHERE.
10. **Các kiểu parameter nào được hỗ trợ?** Null, boolean, uint64, int64, float64 và string.
11. **Có thể parameter hóa tên table không?** Không.
12. **Parameterized query có đồng nghĩa prepared statement hoặc query cache không?** Không.
13. **Có thể dùng params qua mọi Flight client không?** Không; kiểm tra client. Flight SQL hiện không hỗ trợ parameterized query theo tài liệu.
14. **chunked/chunk_size áp dụng cho endpoint nào?** InfluxQL v1-compatible `/query`, không phải SQL `/api/v3/query_sql`.
15. **Vì sao HTTP chunk không tương ứng một record?** Transport chia byte theo buffer/network; client phải tự parse định dạng và giữ phần record chưa hoàn chỉnh.
16. **HTTP 200 có bảo đảm stream đã đọc hết?** Không; client vẫn phải xác minh body hoàn chỉnh và xử lý lỗi stream.

## 16. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — Use the InfluxDB v3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
- [InfluxDB 3 Core — Query data API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/).
- [InfluxDB 3 Core — Use parameterized queries with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/).
- [InfluxDB 3 Core — Headers and parameters](https://docs.influxdata.com/influxdb3/core/api/headers-and-parameters/).
- [InfluxDB 3 Core — Execute queries](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/).
- [InfluxDB 3 Core — Query with the influxdb3 CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/query/).
- [InfluxDB 3 Core — Use the v1 HTTP query API and InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).

**Ghi nhớ:** với SQL trên InfluxDB 3 Core, `/api/v3/query_sql` nhận `db` và `q` qua GET query string hoặc POST JSON; `params` truyền giá trị an toàn cho predicate WHERE. Chọn `jsonl` khi cần xử lý từng hàng theo luồng, CSV cho trao đổi dạng bảng, Parquet cho analytics dạng cột và JSON cho response thông thường. Đọc response theo parser đúng format, xác minh stream hoàn tất, và không nhầm `chunked` của InfluxQL v1-compatible API với SQL query API.
