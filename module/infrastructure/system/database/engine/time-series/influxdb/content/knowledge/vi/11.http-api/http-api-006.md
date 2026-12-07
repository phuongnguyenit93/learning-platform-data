# Gửi truy vấn có tham số và tránh ghép chuỗi từ đầu vào người dùng

> **Chương: HTTP API — InfluxDB.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào cách gửi truy vấn HTTP có tham số, cách truyền dữ liệu đầu vào an toàn và cách ngăn người dùng biến giá trị tìm kiếm thành một phần cú pháp truy vấn. Trọng tâm là phân biệt **tham số HTTP**, **tham số truy vấn (parameter binding)** và **nội dung query language**; sau đó áp dụng theo InfluxDB 1.x, 2.x OSS và 3 Core.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tham số của HTTP request như `db`, `org`, `bucket`, `q`, `format` với biến tham số được query engine thay bằng dữ liệu.
2. Giải thích vì sao URL encoding hoặc JSON encoding không tự ngăn InfluxQL/Flux/SQL injection.
3. Nhận diện khả năng parameterization theo phiên bản: InfluxDB 1.x InfluxQL API, InfluxDB 2.x OSS Flux API và InfluxDB 3 Core SQL/InfluxQL API.
4. Dùng trường `params` trong Flux API 2.x và placeholder `$name` trong truy vấn SQL/InfluxQL của 3 Core.
5. Hiểu giới hạn của tham số: dữ liệu trong predicate `WHERE` có thể bind; tên bảng, tên cột, hàm, biểu thức `GROUP BY` hay cú pháp không được hỗ trợ phải đến từ allowlist hoặc template cố định.
6. Xử lý client InfluxDB 1.x không có bind parameters bằng truy vấn mẫu cố định, kiểm tra kiểu/miền giá trị và allowlist; không nhận nguyên chuỗi query từ người dùng.
7. Gửi request bằng GET/POST, mã hóa đúng query string/body, giữ token trong header và giới hạn phạm vi truy vấn.
8. Kiểm thử các giá trị đặc biệt, truy vấn lỗi, quyền truy cập và kết quả thực tế trước khi triển khai.

## 2. Ba khái niệm thường bị nhầm

### 2.1. HTTP query parameters

Đây là các tham số dùng để định tuyến hoặc điều khiển request, thường xuất hiện trong URL:

```text
GET /query?db=telemetry&q=SELECT%20mean(value)%20FROM%20cpu
GET /api/v2/query?org=factory-org
GET /api/v3/query_sql?db=sensors&format=jsonl
```

Ví dụ:

| HTTP parameter | Vai trò thường gặp |
|---|---|
| `db` | Chọn database trên các endpoint phù hợp. |
| `org`, `orgID` | Chọn organization ở API v2 OSS. |
| `bucket` | Chọn bucket cho write API v2; query Flux thường chỉ định bucket trong query. |
| `q` | Chuỗi InfluxQL hoặc SQL ở các endpoint tương ứng. |
| `format` | Chọn định dạng kết quả ở một số API v3. |
| `epoch`, `pretty`, `chunked` | Điều khiển cách trả kết quả ở API InfluxQL v1. |

HTTP parameter chỉ là một phần của giao thức. Khi `q` chứa InfluxQL/SQL, server vẫn phải phân tích chuỗi đó như ngôn ngữ truy vấn.

### 2.2. Query parameter binding

Parameter binding tách **cấu trúc truy vấn cố định** khỏi **giá trị dữ liệu thay đổi**.

Ví dụ truy vấn có placeholder:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE site = $site
  AND temperature_c >= $min_temp
```

Giá trị được gửi riêng:

```json
{
  "site": "hcm",
  "min_temp": 30.0
}
```

Query engine nhận biết `$site` và `$min_temp` là vị trí dữ liệu, không diễn giải nội dung chuỗi người dùng thành cú pháp query. Đây là cơ chế cần ưu tiên khi sản phẩm và endpoint hỗ trợ.

### 2.3. URL encoding / JSON encoding

Encoding chỉ bảo vệ **ranh giới truyền tải**:

- URL encoding chuyển ký tự như dấu cách, `&`, `=`, `#` thành dạng phù hợp trong URL.
- JSON encoding bảo đảm dấu ngoặc kép, dấu gạch chéo và ký tự điều khiển được biểu diễn hợp lệ trong body JSON.

Encoding **không** làm cho chuỗi query an toàn. Ví dụ, `--data-urlencode "q=..."` vẫn gửi một chuỗi InfluxQL mà parser sẽ thực thi theo ngữ pháp của InfluxQL. Nếu ứng dụng ghép đầu vào người dùng vào `q` trước khi encode, injection vẫn có thể xảy ra.

**Nhớ phân biệt:** URL encoding bảo vệ cấu trúc HTTP; JSON encoding bảo vệ cấu trúc JSON; parameter binding bảo vệ ranh giới giữa cú pháp query và dữ liệu đầu vào.

## 3. Vì sao ghép chuỗi từ đầu vào người dùng nguy hiểm?

Giả sử một dashboard cho phép chọn `site` và nhiệt độ tối thiểu. Ứng dụng tạo query bằng cách ghép chuỗi:

```python
# KHÔNG AN TOÀN: user_site được ghép trực tiếp vào cú pháp InfluxQL.
user_site = request.args["site"]
query = (
    'SELECT mean("temperature_c") '
    'FROM "sensor_environment" '
    f"WHERE site = '{user_site}'"
)
```

Nếu đầu vào chứa dấu nháy đơn hoặc đoạn cú pháp InfluxQL, nó có thể thoát khỏi string literal mà ứng dụng định tạo. Hậu quả có thể là:

- Điều kiện lọc bị thay đổi, khiến người dùng đọc dữ liệu ngoài phạm vi dự kiến.
- Query trả nhiều dữ liệu hơn, làm lộ metrics của site/tenant khác.
- Thêm điều kiện hoặc statement ngoài ý định của ứng dụng nếu endpoint/parser cho phép.
- Tạo query rất tốn tài nguyên, truy vấn khoảng thời gian quá rộng hoặc gây quá tải.
- Làm lỗi dashboard và log do chuỗi Unicode, dấu nháy, dấu xuống dòng hoặc regex không hợp lệ.

Không chỉ tag value mới nguy hiểm. Các vị trí sau cũng có thể trở thành điểm injection nếu nhận raw input:

| Vị trí động | Ví dụ | Cách kiểm soát |
|---|---|---|
| String literal | `site = '... '` | Parameter binding; nếu không hỗ trợ thì allowlist hoặc escaping theo đúng ngôn ngữ. |
| Numeric literal | `temperature > ...` | Parse thành kiểu số, kiểm tra finite/range trước khi dùng. |
| Timestamp | `time >= '... '` | Parse datetime, yêu cầu timezone, chuẩn hóa UTC và giới hạn khoảng. |
| Identifier | `FROM <measurement>`, tên field | Allowlist mapping từ lựa chọn người dùng sang identifier cố định. |
| Operator / sort / group | `ORDER BY <...>`, `GROUP BY <...>` | Chỉ chọn từ danh sách cú pháp cho phép; không bind như giá trị thông thường. |
| Toàn bộ query | `q = request["query"]` | Không cho người dùng cuối gửi query tùy ý; nếu là công cụ quản trị, tách quyền và môi trường. |

## 4. Khả năng parameterization theo thế hệ InfluxDB

| Phiên bản / endpoint | Query language | Có tham số query riêng? | Ghi chú |
|---|---|---|---|
| **InfluxDB 1.x OSS** `GET/POST /query` | InfluxQL | Không có `params` bind object trong API được tài liệu hóa | `q` là chuỗi InfluxQL; cần template cố định, allowlist và validate/escape đúng ngữ pháp. |
| **InfluxDB 2.x OSS** `POST /api/v2/query` | Flux | Có `params` object trong JSON body | Query tham chiếu `params.site`, `params.bucket`, v.v.; không dùng đồng thời `params` với `extern`. |
| **InfluxDB 2.x OSS** `/query` tương thích v1 | InfluxQL | Không có cơ chế bind params như Flux API | Đây là đường tương thích cho client InfluxQL; đừng suy ra nó có tính năng parameterization của Flux. |
| **InfluxDB 3 Core** `POST /api/v3/query_sql` | SQL | Có `params` object | Dùng placeholder `$name`; chỉ hỗ trợ predicate trong `WHERE`. |
| **InfluxDB 3 Core** `POST /api/v3/query_influxql` | InfluxQL | Có `params` object | Cùng nguyên tắc placeholder trong `WHERE`; kiểm tra giới hạn theo phiên bản Core đang chạy. |
| **InfluxDB 3 Core** `/query` tương thích v1 | InfluxQL | Không nên mặc định có bind params | Dùng native v3 endpoint nếu cần parameterized InfluxQL. |

**Phân biệt phiên bản là bắt buộc:** không copy body `params` của Flux 2.x vào endpoint InfluxQL v1; cũng không dùng cú pháp `params.site` của Flux cho SQL 3 Core. Từng endpoint có hợp đồng request và cú pháp placeholder riêng.

## 5. InfluxDB 1.x OSS: query InfluxQL qua HTTP khi không có bind parameters

### 5.1. Cấu trúc API `/query`

Endpoint InfluxDB 1.x:

```text
GET /query?db=<database>&q=<InfluxQL>
```

Các query parameter thường gặp:

- `db`: database mục tiêu.
- `q`: câu InfluxQL bắt buộc.
- `epoch`: định dạng timestamp trả về.
- `pretty`: JSON dễ đọc, không khuyến nghị cho production.
- `chunked`, `chunk_size`: chia kết quả thành nhiều phần khi query lớn.
- `u`, `p`: thông tin xác thực theo API v1; ưu tiên cơ chế xác thực an toàn được triển khai, tránh đưa bí mật vào URL.

`GET` phù hợp cho truy vấn chỉ đọc như `SELECT` (không có `INTO`) và `SHOW`. Các lệnh quản trị, `SELECT INTO` và thao tác thay đổi trạng thái dùng `POST` theo API. Chọn POST không tự biến câu query thành parameterized query.

### 5.2. URL encode query đúng cách

Ví dụ query cố định:

```sql
SELECT mean("temperature_c")
FROM "sensor_environment"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-02T00:00:00Z'
  AND "site" = 'hcm'
```

Gửi bằng `curl --get --data-urlencode`:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT mean(\"temperature_c\") FROM \"sensor_environment\" WHERE time >= '2026-12-01T00:00:00Z' AND time < '2026-12-02T00:00:00Z' AND \"site\" = 'hcm'"
```

Client sẽ mã hóa dấu cách, dấu nháy, dấu phẩy và các ký tự dành riêng cho URL. Server giải mã `q` rồi phân tích InfluxQL. **Nếu `q` được ghép từ input không tin cậy, URL encoding không ngăn query injection.**

Với query dài, API v1 có thể nhận `POST /query` cùng form body `application/x-www-form-urlencoded`. Dùng HTTP client có chức năng encode form thay vì tự nối query string. Việc chuyển GET sang POST giúp xử lý body và độ dài request thuận tiện hơn; nó không thay thế kiểm soát đầu vào.

### 5.3. Cách an toàn khi chưa có bind parameters

Trong ứng dụng dùng InfluxDB 1.x, ưu tiên ba lớp sau:

1. **Query template cố định:** câu `SELECT/FROM/WHERE` do server sở hữu, không nhận raw query fragment từ browser.
2. **Allowlist:** measurement, field, tag key, hàm tổng hợp, sort order và database được ánh xạ từ lựa chọn hợp lệ sang tên cố định.
3. **Validate giá trị:** số được parse thành số và giới hạn miền; thời gian được parse thành datetime có timezone; string chỉ được chấp nhận theo quy tắc/allowlist hoặc escaping InfluxQL đã được kiểm thử.

Ví dụ allowlist cho `site`:

```python
# Giá trị literal do ứng dụng sở hữu; không lấy nguyên văn từ người dùng.
SITE_LITERAL = {
    "hcm": "'hcm'",
    "hanoi": "'hanoi'",
    "danang": "'danang'",
}

requested_site = request.args.get("site", "")
site_literal = SITE_LITERAL.get(requested_site.lower())

if site_literal is None:
    raise ValueError("site không được hỗ trợ")

query = (
    'SELECT mean("temperature_c") '
    'FROM "sensor_environment" '
    f"WHERE \"site\" = {site_literal} "
    "AND time >= '2026-12-01T00:00:00Z' "
    "AND time < '2026-12-02T00:00:00Z'"
)
```

Ở đây f-string chỉ chèn một literal lấy từ **bảng hằng do server kiểm soát**; người dùng không thể đưa thêm cú pháp query. Nếu hệ thống cần nhận giá trị chuỗi tùy ý, dùng thư viện/escaping function đã kiểm thử theo đúng grammar InfluxQL, không tự viết một hàm escape sơ sài. InfluxQL dùng dấu nháy đơn cho string literal; ký tự nháy đơn bên trong string phải được escape theo cú pháp InfluxQL. Identifier dùng dấu nháy kép và cần quy tắc riêng.

### 5.4. Không cho user chọn identifier bằng cách ghép thẳng

Ví dụ không an toàn:

```python
# KHÔNG AN TOÀN: measurement do client gửi thẳng.
measurement = request.args["measurement"]
query = f'SELECT * FROM "{measurement}" LIMIT 100'
```

Thay bằng mapping:

```python
MEASUREMENTS = {
    "cpu": '"host_cpu"',
    "memory": '"host_memory"',
    "temperature": '"sensor_environment"',
}

choice = request.args.get("measurement", "")
measurement_literal = MEASUREMENTS.get(choice)

if measurement_literal is None:
    raise ValueError("measurement không hợp lệ")

query = f"SELECT * FROM {measurement_literal} LIMIT 100"
```

Cùng nguyên tắc áp dụng cho field, tag key, `GROUP BY`, `ORDER BY`, function và duration. Các vị trí này là cấu trúc truy vấn/identifier, không phải string value để bind tự do.

## 6. InfluxDB 2.x OSS: parameterized Flux qua `/api/v2/query`

### 6.1. Cấu trúc request

InfluxDB 2.x OSS dùng endpoint:

```text
POST /api/v2/query?org=<organization>
Authorization: Token <API_TOKEN>
Content-Type: application/json
```

JSON body có `query` chứa Flux script và `params` chứa key/value:

```json
{
  "query": "from(bucket: params.bucket) |> range(start: params.start) |> filter(fn: (r) => r._measurement == params.measurement and r.site == params.site)",
  "params": {
    "bucket": "sensors",
    "start": "-24h",
    "measurement": "sensor_temperature",
    "site": "hcm"
  }
}
```

Trong Flux, truy cập các giá trị bằng `params.bucket`, `params.start`, `params.site` hoặc bracket notation. Giá trị được truyền riêng trong JSON; không cần nối site vào chuỗi query.

### 6.2. Ví dụ hoàn chỉnh bằng curl

```bash
curl --request POST \
  "http://localhost:8086/api/v2/query?org=factory-org" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: application/json" \
  --header "Accept: application/csv" \
  --data-raw '{
    "query": "from(bucket: params.bucket) |> range(start: params.start) |> filter(fn: (r) => r._measurement == params.measurement and r._field == \"temperature_c\" and r.site == params.site)",
    "params": {
      "bucket": "sensors",
      "start": "-24h",
      "measurement": "sensor_temperature",
      "site": "hcm"
    }
  }'
```

Trong ví dụ này:

- Query structure được viết cố định trong ứng dụng.
- `bucket`, `start`, `measurement`, `site` là dữ liệu gửi riêng.
- `_field == "temperature_c"` là hằng số do server sở hữu; nếu cho người dùng chọn field, ánh xạ lựa chọn sang danh sách field được phép.
- `org` là HTTP query parameter của endpoint; nó không phải một Flux placeholder.

Token cần có quyền đọc bucket được query. Không dùng token admin chỉ để phục vụ một dashboard.

### 6.3. Ví dụ dùng Python requests

```python
import os
import requests

url = "http://localhost:8086/api/v2/query"
headers = {
    "Authorization": f"Token {os.environ['INFLUX_TOKEN']}",
    "Accept": "application/csv",
    "Content-Type": "application/json",
}

payload = {
    "query": (
        "from(bucket: params.bucket) "
        "|> range(start: params.start) "
        "|> filter(fn: (r) => "
        'r._measurement == params.measurement and '
        'r._field == "temperature_c" and '
        "r.site == params.site)"
    ),
    "params": {
        "bucket": "sensors",
        "start": "-24h",
        "measurement": "sensor_temperature",
        "site": "hcm",
    },
}

response = requests.post(
    url,
    params={"org": "factory-org"},
    headers=headers,
    json=payload,
    timeout=(3.05, 30),
)
response.raise_for_status()
print(response.text)
```

Dùng `json=payload` để thư viện serialize JSON; không tự ghép chuỗi JSON từ input. `params={"org": ...}` trong lời gọi `requests.post` là **query string của HTTP**; trường `"params"` bên trong `payload` là **Flux query parameters**. Hai thứ cùng tên nhưng khác tầng.

### 6.4. Giới hạn của Flux params

- Khi dùng `params`, không dùng đồng thời `extern` trong cùng query request theo API hiện hành.
- Giá trị truyền phải phù hợp với cách Flux dùng nó. Ví dụ `range(start: ...)` cần giá trị thời gian/duration mà Flux chấp nhận.
- Không nhận nguyên chuỗi Flux từ browser rồi gửi thẳng; `params` không biến một query tự do thành query có giới hạn quyền.
- Giữ bucket/measurement/field ở allowlist nếu người dùng không được quyền chọn tùy ý.
- Đặt khoảng thời gian tối đa, giới hạn output và timeout ở tầng ứng dụng.

## 7. InfluxDB 3 Core: parameterized SQL và InfluxQL

### 7.1. API native v3

InfluxDB 3 Core có endpoint SQL:

```text
POST /api/v3/query_sql
```

và endpoint InfluxQL:

```text
POST /api/v3/query_influxql
```

Body JSON gồm:

- `db`: database cần query.
- `q`: query SQL hoặc InfluxQL.
- `params`: object chứa giá trị cho placeholder `$name`.

### 7.2. Parameterized SQL

Query cố định:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE time >= $start_time
  AND time < $stop_time
  AND site = $site
  AND temperature_c >= $min_temp
ORDER BY time
```

Gửi request:

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "sensors",
    "q": "SELECT time, site, temperature_c FROM sensor_environment WHERE time >= $start_time AND time < $stop_time AND site = $site AND temperature_c >= $min_temp ORDER BY time",
    "params": {
      "start_time": "2026-12-01T00:00:00Z",
      "stop_time": "2026-12-02T00:00:00Z",
      "site": "hcm",
      "min_temp": 30.0
    }
  }'
```

Các giá trị được gửi riêng. Một chuỗi như `hcm' OR 1=1` được xử lý như string parameter, không trở thành toán tử InfluxQL.

### 7.3. Parameterized InfluxQL trên Core

InfluxDB 3 Core cũng cung cấp `/api/v3/query_influxql` với `db`, `q` và `params`:

```bash
curl --request POST "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "sensors",
    "q": "SELECT * FROM home WHERE time >= $start_time AND temp >= $min_temp AND room = $room",
    "params": {
      "start_time": "2026-12-01T00:00:00Z",
      "min_temp": 22.0,
      "room": "Kitchen"
    }
  }'
```

Đây là **native parameterized InfluxQL API của 3 Core**. Không suy ra endpoint InfluxDB 1.x `/query` hoặc compatibility endpoint `/query` của Core có cùng hợp đồng request.

### 7.4. Giới hạn quan trọng: chỉ predicate trong WHERE

Tài liệu InfluxDB 3 Core hiện hành hỗ trợ parameters trong biểu thức điều kiện của `WHERE`. Không dùng placeholder tùy ý ở mọi vị trí.

| Vị trí | Parameter binding? | Cách xử lý |
|---|---|---|
| `WHERE site = $site` | Có | Truyền `site` trong `params`. |
| `WHERE temperature_c >= $min_temp` | Có | Truyền giá trị số đúng kiểu. |
| `WHERE time >= $start_time` | Có | Truyền timestamp string hợp lệ. |
| `FROM $table` | Không | Allowlist table/measurement. |
| `SELECT $field` | Không | Allowlist projection/field. |
| `GROUP BY $tag` | Không | Map lựa chọn sang query template cố định. |
| `avg($field)` | Không | Hàm/identifier phải do server quyết định. |
| `INTERVAL $minutes` | Không | Parse số nguyên, giới hạn miền rồi chọn template interval hợp lệ. |
| `LIMIT $limit` | Không nên giả định hỗ trợ | Validate số nguyên và áp giới hạn tại ứng dụng; chỉ ghép số đã parse vào template cố định nếu cần. |

Các kiểu dữ liệu parameter được hỗ trợ gồm null, boolean, unsigned integer, integer, double và string. Với timestamp, truyền string theo định dạng thời gian được tài liệu hóa. Nếu thiếu giá trị cho placeholder, query sẽ trả lỗi.

**Không xem parameters của Core là prepared statements tổng quát.** Chúng giúp tách dữ liệu khỏi query syntax và giảm injection trong `WHERE`; tài liệu hiện hành không cam kết query caching hay tối ưu hiệu năng từ việc parameterize.

## 8. Allowlist cho identifier và phần cấu trúc query

Parameter binding giải quyết giá trị, nhưng người dùng vẫn có thể cần chọn một trong vài measurement, field, phép tổng hợp hoặc thứ tự sắp xếp. Những lựa chọn đó phải được ánh xạ ở server.

Ví dụ:

```python
MEASUREMENT_MAP = {
    "temperature": "sensor_environment",
    "cpu": "host_cpu",
    "memory": "host_memory",
}

FIELD_MAP = {
    "temperature": "temperature_c",
    "cpu": "usage_idle",
    "memory": "used_percent",
}

AGGREGATION_MAP = {
    "average": "AVG",
    "minimum": "MIN",
    "maximum": "MAX",
}

measurement = MEASUREMENT_MAP.get(request.args.get("source"))
field = FIELD_MAP.get(request.args.get("metric"))
aggregation = AGGREGATION_MAP.get(request.args.get("aggregation"))

if not all([measurement, field, aggregation]):
    raise ValueError("Lựa chọn truy vấn không hợp lệ")

# Các identifier và hàm đều lấy từ mapping hằng của server.
# Giá trị lọc site/time nên được truyền bằng params ở API hỗ trợ.
query = (
    f"SELECT {aggregation}({field}) "
    f"FROM {measurement} "
    "WHERE site = $site AND time >= $start_time"
)
```

Trong ví dụ, `measurement`, `field` và `aggregation` không được lấy trực tiếp từ người dùng; chúng đến từ dictionary cố định. `site` và `start_time` là giá trị dữ liệu nên dùng parameter binding nếu endpoint hỗ trợ.

Nếu query engine không hỗ trợ bind parameters cho một vị trí, **không biến nó thành chuỗi tùy ý**. Hãy giới hạn lựa chọn vào một tập template nhỏ đã được review.

## 9. Giới hạn truy vấn và bảo vệ tài nguyên

Ngăn injection là cần thiết nhưng chưa đủ. Một query hợp lệ vẫn có thể quá nặng nếu người dùng chọn khoảng thời gian nhiều năm hoặc yêu cầu hàng triệu series.

Các giới hạn nên có ở tầng ứng dụng:

- **Time range:** yêu cầu `start < stop`, timezone rõ ràng và khoảng tối đa, ví dụ dashboard thường chỉ cho 30 ngày.
- **Limit:** số nguyên dương trong khoảng cho phép, ví dụ 1–10.000; không nhận chuỗi `LIMIT 100; DROP...`.
- **Measurement/field:** chỉ chọn từ allowlist theo vai trò.
- **Aggregation:** chọn `mean`, `min`, `max` từ danh sách được hỗ trợ; không nhận function text.
- **Concurrency/timeout:** giới hạn số query đồng thời, timeout kết nối và thời gian đọc.
- **Response size:** dùng chunked/JSONL/CSV theo API, giới hạn số dòng hoặc thời gian, không tải dữ liệu vô hạn vào RAM.
- **Tenant scope:** lấy org/database/bucket từ phiên đăng nhập và quyền server, không tin organization do browser gửi.
- **Rate limiting:** giới hạn số request theo người dùng/tenant để tránh lạm dụng.
- **Read-only:** token của dashboard chỉ có quyền đọc đúng bucket/database cần thiết.

Không đưa token vào `q`, URL query string hoặc log. Dùng `Authorization` header, TLS khi qua mạng và secret store cho credential.

## 10. Ví dụ ứng dụng hoàn chỉnh: endpoint tìm nhiệt độ theo site

Giả sử một API backend cung cấp:

```text
GET /api/temperature?site=hcm&from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z
```

Client chỉ gửi **giá trị dữ liệu**: site và khoảng thời gian. Backend tự chọn query template và database/bucket theo cấu hình.

### 10.1. Validate đầu vào

Pseudo-code:

```python
from datetime import datetime, timezone

ALLOWED_SITES = {"hcm", "hanoi", "danang"}
MAX_RANGE_SECONDS = 7 * 24 * 60 * 60

def parse_utc(value: str) -> datetime:
    # Yêu cầu ISO-8601 có timezone/offset.
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp phải có timezone")
    return parsed.astimezone(timezone.utc)

site = request.args.get("site", "").lower()
if site not in ALLOWED_SITES:
    raise ValueError("site không được hỗ trợ")

start = parse_utc(request.args["from"])
stop = parse_utc(request.args["to"])

if not start < stop:
    raise ValueError("Khoảng thời gian không hợp lệ")

if (stop - start).total_seconds() > MAX_RANGE_SECONDS:
    raise ValueError("Khoảng truy vấn vượt giới hạn")
```

Đây là validate tầng ứng dụng. Không đưa raw `from` hoặc `to` vào query trước khi parse.

### 10.2. Nếu đích là InfluxDB 2.x OSS

Query template Flux cố định:

```flux
from(bucket: params.bucket)
  |> range(start: params.start, stop: params.stop)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c" and
    r.site == params.site
  )
```

Payload body:

```json
{
  "query": "from(bucket: params.bucket) |> range(start: params.start, stop: params.stop) |> filter(fn: (r) => r._measurement == \"sensor_environment\" and r._field == \"temperature_c\" and r.site == params.site)",
  "params": {
    "bucket": "sensors",
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "site": "hcm"
  }
}
```

### 10.3. Nếu đích là InfluxDB 3 Core

Query SQL cố định:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE time >= $start_time
  AND time < $stop_time
  AND site = $site
ORDER BY time
```

Body JSON:

```json
{
  "db": "sensors",
  "q": "SELECT time, site, temperature_c FROM sensor_environment WHERE time >= $start_time AND time < $stop_time AND site = $site ORDER BY time",
  "params": {
    "start_time": "2026-12-01T00:00:00Z",
    "stop_time": "2026-12-02T00:00:00Z",
    "site": "hcm"
  }
}
```

Trong cả hai trường hợp, backend đã kiểm tra `site` và thời gian. Query structure được cố định trong code; giá trị được truyền riêng theo API parameterization.

### 10.4. Nếu phải hỗ trợ InfluxDB 1.x

InfluxDB 1.x không có bind object `params` trong `/query` API được tài liệu hóa. Với endpoint legacy, giữ template cố định và chỉ chèn literal từ allowlist đã xác thực:

```python
SITE_LITERALS = {
    "hcm": "'hcm'",
    "hanoi": "'hanoi'",
    "danang": "'danang'",
}

site_literal = SITE_LITERALS.get(site)
if site_literal is None:
    raise ValueError("site không được hỗ trợ")

query = (
    'SELECT "value_c" FROM "sensor_temperature" '
    f"WHERE \"site\" = {site_literal} "
    f"AND time >= '{start.strftime('%Y-%m-%dT%H:%M:%SZ')}' "
    f"AND time < '{stop.strftime('%Y-%m-%dT%H:%M:%SZ')}'"
)
```

Giá trị `site_literal` là một literal cố định do ứng dụng tạo từ allowlist; timestamp được parse rồi format lại, không dùng nguyên văn chuỗi đầu vào. Nếu cần truy vấn tự do theo nhiều giá trị string không thể allowlist, cân nhắc chuyển workload sang API/engine hỗ trợ parameterization thay vì tự viết cơ chế escaping tổng quát.

## 11. GET hay POST? Chọn theo endpoint và mục đích

| Trường hợp | Phương thức thường dùng | Lưu ý |
|---|---|---|
| InfluxDB 1.x đọc `SELECT`/`SHOW` | GET `/query` | Encode `q`; chỉ dùng query template an toàn. |
| InfluxDB 1.x `SELECT INTO` hoặc lệnh quản trị | POST `/query` | POST không phải bind parameter; quyền nên được giới hạn. |
| InfluxDB 2.x Flux query | POST `/api/v2/query` | JSON body chứa `query` và `params`. |
| InfluxDB 3 Core SQL/InfluxQL parameterized | POST `/api/v3/query_sql` hoặc `/api/v3/query_influxql` | JSON body chứa `db`, `q`, `params`. |
| Query đơn giản ở API v3 | GET có thể dùng | Dùng URL encoding; POST dễ quản lý body và params hơn cho query phức tạp. |

Không chọn GET/POST với suy nghĩ một phương thức tự an toàn hơn. GET có thể xuất hiện trong access log, proxy log, browser history và giới hạn độ dài URL; POST thường thuận tiện hơn cho query dài và JSON body. Cả hai vẫn cần kiểm soát input và quyền.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Query trả syntax error khi có dấu cách/Unicode | `q` chưa URL encode hoặc JSON không hợp lệ | Dùng `--data-urlencode` hoặc JSON serializer. |
| Query chạy nhưng điều kiện bị nới rộng | Ghép raw input vào string literal/regex | Dùng parameter binding hoặc allowlist; kiểm thử payload có dấu nháy. |
| Flux báo không tìm thấy `params.site` | Body thiếu key hoặc tên placeholder khác key JSON | So khớp chính xác tên, kiểu và cấu trúc `params`. |
| Flux query dùng `params` đồng thời `extern` lỗi | API không hỗ trợ kết hợp hai cơ chế | Chọn một cơ chế cho request. |
| SQL/InfluxQL Core không thay được `FROM $table` | Identifier không thuộc vị trí parameter được hỗ trợ | Dùng allowlist/table mapping. |
| Core báo parameter type không hợp lệ | JSON value sai kiểu hoặc timestamp string không đúng format | Gửi boolean/numeric/string đúng kiểu được hỗ trợ. |
| Core placeholder trong `GROUP BY` không hoạt động | Parameter chỉ hỗ trợ predicate `WHERE` | Tạo query template cho từng grouping được phép. |
| V1 không nhận `params` | API InfluxQL v1 không có bind object | Dùng template cố định, allowlist và validation. |
| HTTP 400 | Query syntax, body hoặc parameter sai | Đọc response body; log query template và tên parameter, không log secret/raw dữ liệu nhạy cảm. |
| HTTP 401/403 | Thiếu token hoặc token không có quyền đọc | Cấp quyền tối thiểu trên đúng bucket/database. |
| HTTP 404 | Sai endpoint, database, org hoặc bucket | Kiểm tra base URL và tài nguyên theo phiên bản. |
| Query quá chậm dù parameterized | Khoảng thời gian lớn, nhiều series hoặc output quá lớn | Giới hạn time range, chọn field/tag hợp lý, thêm giới hạn kết quả và đo query. |

### 12.1. Kiểm thử injection và encoding

Tạo bộ input kiểm thử trong môi trường staging:

| Input | Hành vi mong muốn |
|---|---|
| `hcm` | Trả dữ liệu site hcm. |
| `HCM` | Chuẩn hóa theo quy tắc ứng dụng hoặc từ chối; không tạo query mới. |
| `hcm & site=other` | Được encode thành một giá trị duy nhất hoặc bị từ chối; không tạo HTTP parameter mới. |
| `hcm' OR '1'='1` | Parameter binding coi là một string literal; với v1 allowlist từ chối. |
| Chuỗi Unicode / dấu nháy kép | Body/URL được encode hợp lệ; query structure không đổi. |
| `site` không có trong danh sách | Trả lỗi validation trước khi gửi đến InfluxDB. |
| Khoảng thời gian dài vượt chính sách | Từ chối ở backend, không gửi query. |
| Tên measurement tự do | Từ chối hoặc map qua allowlist. |

Khi kiểm thử, quan sát **query template không đổi** giữa các lần gọi; chỉ object `params` thay đổi. Đây là cách đơn giản để xác nhận input đang được truyền như dữ liệu thay vì được nối vào query syntax.

## 13. Nguyên tắc bảo mật khi triển khai

1. **Query template thuộc server:** browser gửi filter values, không gửi nguyên câu InfluxQL/Flux/SQL.
2. **Parameterize value khi có hỗ trợ:** Flux params trên 2.x; SQL/InfluxQL params trong `WHERE` trên 3 Core.
3. **Allowlist identifier và cú pháp:** table, measurement, field, function, sort, group, interval và operator.
4. **Validate type và range:** số phải parse thành numeric; time phải có timezone; limit và khoảng truy vấn phải bị chặn trên.
5. **Encode đúng tầng:** URL encode cho query string, JSON serializer cho body, không tự nối JSON.
6. **Token tối thiểu:** dashboard read-only; token ingestion không dùng để query; không dùng admin token trong web app.
7. **Bảo vệ credential:** Authorization header, TLS, secret store, tránh query log có token hoặc dữ liệu nhạy cảm.
8. **Giới hạn tài nguyên:** timeout, concurrency, maximum range, response rows/bytes, rate limit và pagination/chunking.
9. **Thông báo lỗi an toàn:** client nhận thông báo tổng quát; log nội bộ lưu request ID và chi tiết đã được lọc.
10. **Theo dõi phiên bản:** xác minh API, placeholder và giới hạn parameterization theo đúng phiên bản InfluxDB triển khai.

## 14. Bài tập thực hành có lời giải

### Bài tập 1 — HTTP parameter hay query parameter?

Trong request:

```text
POST /api/v2/query?org=factory-org
Body:
{
  "query": "from(bucket: params.bucket) |> range(start: params.start)",
  "params": {
    "bucket": "sensors",
    "start": "-24h"
  }
}
```

**Câu hỏi:** `org`, `params.bucket` và `params.start` thuộc lớp nào?

**Đáp án:**

- `org` là HTTP query parameter chọn organization.
- `params.bucket` và `params.start` là giá trị Flux query parameters được truyền trong JSON body.
- `query` là Flux script có cấu trúc cố định.

### Bài tập 2 — Vì sao URL encoding không chống injection?

Một ứng dụng ghép `site` người dùng vào `q`, rồi gọi `curl --data-urlencode`.

**Đáp án:** URL encoding chỉ mã hóa query string để truyền đúng qua HTTP. Sau khi decode, InfluxDB vẫn phân tích nội dung `q` thành InfluxQL. Nếu input đã làm thay đổi cú pháp query trước khi encode, injection vẫn còn. Cần parameter binding hoặc allowlist/validation ở tầng query language.

### Bài tập 3 — InfluxDB 1.x có thể dùng `params` object không?

**Đáp án:** API `/query` của InfluxDB 1.x OSS nhận `db`, `q` và các tùy chọn response/auth; không có bind `params` object như Flux API 2.x hoặc native v3 Core. Hãy giữ query template cố định, allowlist identifier/giá trị phân loại, validate số và thời gian; không nhận raw query từ người dùng.

### Bài tập 4 — Parameter có thay được table name trong Core SQL không?

Query:

```sql
SELECT * FROM $table WHERE site = $site
```

**Đáp án:** `$site` có thể là giá trị trong predicate `WHERE`, nhưng `$table` không phải vị trí parameter được hỗ trợ cho identifier. Tên table phải đến từ allowlist và được đưa vào một query template cố định.

### Bài tập 5 — Chọn cách xử lý đúng

| Yêu cầu | Cách làm |
|---|---|
| Người dùng chọn site | Parameter binding cho giá trị `site`. |
| Người dùng nhập ngưỡng nhiệt độ | Parse thành số, kiểm tra miền rồi truyền parameter. |
| Người dùng chọn measurement | Allowlist mapping. |
| Người dùng chọn `AVG` hay `MAX` | Allowlist function/template. |
| Người dùng nhập từ ngày/đến ngày | Parse datetime có timezone, giới hạn range, truyền parameter khi endpoint hỗ trợ. |
| Người dùng gửi nguyên câu query | Không chấp nhận trong API ứng dụng thông thường; chỉ cung cấp console quản trị tách biệt nếu thật sự cần. |

### Bài tập 6 — Phát hiện lỗi ở v3 Core

Query SQL dùng `WHERE site = $site GROUP BY $tag`, request có cả `site` và `tag` trong `params`. Vì sao chỉ một placeholder hoạt động đúng?

**Đáp án:** parameterization của Core hiện chỉ hỗ trợ predicate trong `WHERE`. `GROUP BY` cần identifier/cấu trúc; không thể thay bằng data parameter. Dùng allowlist mapping sang query template có `GROUP BY site` hoặc `GROUP BY device_id`.

## 15. Checklist trước khi đưa API truy vấn vào production

- [ ] Đã xác định phiên bản InfluxDB và endpoint chính xác.
- [ ] Đã phân biệt HTTP parameters với query-language parameters.
- [ ] Query template được server sở hữu; client không gửi raw query.
- [ ] InfluxDB 1.x dùng allowlist/validation vì API InfluxQL v1 không có bind params.
- [ ] InfluxDB 2.x Flux API dùng `params` trong JSON body khi phù hợp.
- [ ] InfluxDB 3 Core chỉ bind parameters trong predicate `WHERE`.
- [ ] Table/measurement/field/function/sort/group/interval đến từ allowlist.
- [ ] String/numeric/time inputs được kiểm tra kiểu, miền và timezone.
- [ ] URL encoding và JSON serialization dùng thư viện chuẩn.
- [ ] Token ở Authorization header, có quyền đọc tối thiểu.
- [ ] Time range, result size, concurrency và timeout có giới hạn.
- [ ] Đã thử dấu nháy, Unicode, ký tự URL, input thiếu key và payload injection.
- [ ] Query template không đổi khi chỉ thay đổi giá trị parameter.
- [ ] Response lỗi được xử lý và log không làm lộ token/dữ liệu nhạy cảm.
- [ ] Đã kiểm tra lại hành vi trên đúng bản InfluxDB triển khai.

## 16. Kết luận

Một HTTP request có tham số không đồng nghĩa với một truy vấn đã được parameterize. `db`, `org`, `bucket` và `q` là các HTTP parameters; `params` trong Flux 2.x hoặc placeholder `$name` của 3 Core mới là cơ chế tách giá trị khỏi query syntax ở nơi engine hỗ trợ. URL encoding và JSON encoding chỉ bảo đảm dữ liệu đi qua HTTP đúng định dạng, không tự ngăn injection.

Cách triển khai phụ thuộc phiên bản: InfluxDB 1.x cần query template cố định cùng allowlist/validation; InfluxDB 2.x OSS có thể truyền `params` trong Flux API; InfluxDB 3 Core có thể parameterize SQL/InfluxQL trong predicate `WHERE`, nhưng identifier và các phần cấu trúc khác vẫn phải được kiểm soát. **Không nhận raw query từ người dùng cuối, không ghép identifier tùy ý và luôn giới hạn phạm vi truy vấn.**

## Tài liệu tham khảo chính thức

1. InfluxDB 1.x OSS — *Query HTTP API*, GET/POST và các HTTP query parameters: https://docs.influxdata.com/influxdb/v1/api/query/
2. InfluxDB 1.x OSS — *InfluxQL reference*, identifier và string literal escaping: https://docs.influxdata.com/influxdb/v1/query_language/spec/
3. InfluxDB 1.x OSS — *Frequently asked questions*, quy tắc quote identifier và string value: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
4. InfluxDB 2.x OSS — *Query API*, Flux `params` body và giới hạn `extern`: https://docs.influxdata.com/influxdb/v2/api/query/
5. InfluxDB 3 Core — *Use parameterized queries with SQL*: https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/
6. InfluxDB 3 Core — *Use parameterized queries with InfluxQL*, HTTP API và predicate `WHERE`: https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/
7. InfluxDB 3 Core — *Use the HTTP query API*, GET/POST, `q`, `db`, `params` và response formats: https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/
8. OWASP — *SQL Injection Prevention Cheat Sheet*, nguyên tắc parameterized queries và allowlist: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
