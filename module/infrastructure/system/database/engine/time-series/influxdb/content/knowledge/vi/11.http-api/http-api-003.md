# API /api/v2/write và /api/v2/query của InfluxDB 2.x

> **Chương:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phiên bản mục tiêu:** InfluxDB OSS **2.x**, HTTP API v2. Bài tập trung vào hợp đồng request/response của hai endpoint dữ liệu: ghi line protocol bằng `POST /api/v2/write` và truy vấn Flux bằng `POST /api/v2/query`.

## 1. Hai endpoint, hai chiều dữ liệu

Một ứng dụng giám sát nhà máy cần gửi số đo nhiệt độ từ cảm biến vào InfluxDB, sau đó dashboard truy vấn các điểm mới nhất theo site và thiết bị. HTTP API v2 cung cấp hai endpoint dữ liệu riêng:

- `/api/v2/write` nhận **line protocol** và ghi vào một bucket.
- `/api/v2/query` nhận **Flux query** và trả kết quả dạng **annotated CSV**.

Cả hai dùng HTTP POST, nhưng body và headers khác nhau. Nhầm lẫn `Content-Type`, bucket/org hoặc kiểu body là nguyên nhân thường gặp khiến request bị từ chối.

```mermaid
flowchart TD
    A["Ứng dụng / Telegraf"] --> W["POST /api/v2/write"]
    W --> WH["Authorization: Token + org + bucket"]
    WH --> LP["Body: line protocol"]
    LP --> B["InfluxDB OSS 2.x bucket"]
    B --> F["Flux query"]
    F --> Q["POST /api/v2/query"]
    Q --> QH["Authorization: Token + org"]
    QH --> CSV["Response: annotated CSV"]
    CSV --> D["Dashboard / ứng dụng phân tích"]
```

| Thành phần | Write API | Query API |
|---|---|---|
| Endpoint | `POST /api/v2/write` | `POST /api/v2/query` |
| Mục đích | Ghi time series | Đọc và phân tích time series |
| Body | Line protocol dạng text | Flux text hoặc JSON envelope chứa Flux |
| Content-Type | `text/plain; charset=utf-8` | `application/vnd.flux` hoặc `application/json` |
| Accept | `application/json` cho lỗi | `application/csv` |
| Tài nguyên chọn | Org và bucket | Org; bucket được chọn trong Flux `from()` |
| Token cần có | Quyền ghi bucket | Quyền đọc bucket |
| Thành công điển hình trên OSS 2.x | `204 No Content` | `200 OK` với CSV |

Bài này dùng URL lab mặc định `http://127.0.0.1:8086`. Khi chạy production, thay bằng URL HTTPS thực tế, hostname, port hoặc base path do reverse proxy cung cấp. Không đưa token vào query string; API v2 dùng header `Authorization`.

## 2. Chuẩn bị URL, org, bucket và token

Trước khi gửi request, cần có:

- Một InfluxDB OSS 2.x đã setup và đang hoạt động.
- Organization đã tạo, ví dụ `factory-ops`.
- Bucket đã tạo, ví dụ `telemetry_raw`.
- Token **write** có quyền ghi bucket đó.
- Token **read** có quyền đọc bucket đó.

Nên cấp token riêng cho từng chiều. Ứng dụng ingest không cần quyền query; dashboard không cần quyền ghi. Với OSS 2.x, quyền API thường là `write-bucket BUCKET_ID` hoặc `write-buckets` cho ghi, và `read-bucket BUCKET_ID` hoặc `read-buckets` cho đọc. Tên bucket và ID bucket là hai giá trị khác nhau; permission giới hạn bucket thường tham chiếu **ID**.

### 2.1. Khai báo biến môi trường cho Bash

Ví dụ:

```bash
export INFLUX_URL='http://127.0.0.1:8086'
export INFLUX_ORG='factory-ops'
export INFLUX_BUCKET='telemetry_raw'

# Nạp token từ secret manager hoặc cơ chế an toàn của môi trường.
# Không commit token vào source code và không echo giá trị ra terminal.
test -n "$INFLUX_WRITE_TOKEN"
test -n "$INFLUX_READ_TOKEN"
```

`INFLUX_WRITE_TOKEN` và `INFLUX_READ_TOKEN` phải được nạp trước từ secret manager, CI secret hoặc môi trường đã bảo vệ. Không gán token thật vào ví dụ Markdown, không chia sẻ token trong log hay issue. Trong hệ thống dùng HTTPS, xác minh CA/certificate; không tắt TLS verification để xử lý lỗi chứng thư.

### 2.2. Org và bucket nằm ở đâu trong URL?

Với **InfluxDB OSS 2.x**, `org` hoặc `orgID` là tham số cần có cho cả hai endpoint. Có thể dùng tên org hoặc ID; nếu truyền cả hai, chúng phải khớp một org hợp lệ.

- Write: cần `org`/`orgID` và `bucket`. Bucket có thể là tên hoặc ID.
- Query: cần `org`/`orgID`; Flux tự chọn bucket trong `from(bucket: "...")`. Không cần lặp bucket ở URL để query hoạt động.

Tên ví dụ `factory-ops` và `telemetry_raw` không chứa dấu cách nên có thể đặt trực tiếp trong URL. Với tên chứa ký tự đặc biệt, cần URL-encode giá trị query parameter hoặc dùng ID phù hợp. Không nối tùy tiện chuỗi URL từ dữ liệu không tin cậy.

**Khác biệt Cloud:** InfluxDB Cloud TSM thường suy org từ API token và không yêu cầu tham số `org`/`orgID` theo cách OSS 2.x yêu cầu. Bài này hướng tới **OSS 2.x**, vì vậy luôn truyền org hoặc orgID để tránh request thiếu tham số.

## 3. Ghi dữ liệu bằng POST /api/v2/write

### 3.1. Hợp đồng request

Write API nhận line protocol trong HTTP request body. Các thành phần quan trọng:

| Thành phần | Giá trị | Quy tắc |
|---|---|---|
| Method/path | `POST /api/v2/write` | Không dùng GET |
| `Authorization` | `Token <API_TOKEN>` | Token cần quyền write bucket |
| `Content-Type` | `text/plain; charset=utf-8` | Body là line protocol |
| `Accept` | `application/json` | Định dạng error body |
| `org` hoặc `orgID` | Tên hoặc ID org | OSS 2.x yêu cầu một trong hai |
| `bucket` | Tên hoặc ID bucket | Bucket đích của toàn bộ batch |
| `precision` | `ns`, `us`, `ms` hoặc `s` | Đơn vị timestamp Unix trong body; mặc định `ns` |
| Body | Một hoặc nhiều dòng line protocol | Mỗi point nằm trên một dòng |

Một request ghi **toàn bộ batch vào cùng bucket**. Không thể đặt một bucket khác nhau cho từng dòng line protocol trong cùng request. Nếu cần ghi sang bucket khác, gửi request khác với bucket parameter tương ứng.

### 3.2. Ví dụ ghi một batch

Tạo file `batch.lp`:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3
```

Các dòng không có timestamp, nên InfluxDB dùng thời điểm server nhận ghi. Điều này phù hợp với bài thử nhanh; dữ liệu cảm biến gửi bù hoặc cần giữ event-time phải có timestamp gốc và precision đúng.

Gửi file:

```bash
test -n "$INFLUX_WRITE_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp
```

`--data-binary` giữ nguyên nội dung file, bao gồm newline giữa các point. Với payload lớn, file hoặc byte buffer giúp kiểm soát encoding và nội dung request rõ ràng hơn so với nối chuỗi line protocol trong shell.

Nếu gửi timestamp tường minh, `precision` phải khớp với đơn vị timestamp. Ví dụ:

```bash
# Timestamp Unix tính bằng giây, do đó precision=s.
curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=s" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1760000000'
```

Nếu timestamp là nanosecond nhưng request khai báo `precision=s`, dữ liệu có thể bị diễn giải thành một thời điểm sai rất xa. Nếu bỏ tham số `precision`, mặc định của API v2 là nanosecond. Hãy khai báo tường minh khi producer có thể phát nhiều đơn vị khác nhau.

### 3.3. Phản hồi thành công

Với InfluxDB OSS 2.x, write được xử lý **đồng bộ**. Nếu toàn bộ point trong batch được ghi thành công, server trả:

```http
HTTP/1.1 204 No Content
```

`204` không có response body. Vì vậy không chờ JSON xác nhận ở trường hợp thành công; kiểm tra HTTP status code. Nếu dùng `curl` để thử, `--include` sẽ hiển thị status line và headers.

Đối với InfluxDB Cloud, response 2xx có thể chỉ xác nhận dữ liệu đã được validate và đưa vào queue; dữ liệu chưa chắc query được ngay vì xử lý bất đồng bộ. Không áp hành vi eventual consistency của Cloud lên OSS 2.x.

### 3.4. Ghi dữ liệu bằng API không phải JSON

Một nhầm lẫn phổ biến là gửi JSON như:

```json
{
  "measurement": "environment",
  "temperature_c": 28.5
}
```

Đây **không phải body line protocol** của `/api/v2/write`. Endpoint này yêu cầu line protocol text, không tự chuyển object JSON thành measurement/tag/field. Nếu ứng dụng đang có JSON, cần serialize thành line protocol hoặc dùng client library hỗ trợ tạo Point trước khi gọi API.

### 3.5. Gzip là tùy chọn của HTTP body

Write API cho phép gửi body đã nén với `Content-Encoding: gzip`; khi đó body phải thực sự là gzip byte stream. `Content-Type` vẫn mô tả line protocol sau giải nén. Nếu chỉ thêm header gzip nhưng gửi text thường, server không thể giải nén đúng. Chiến lược batch/gzip và đo hiệu năng được trình bày trong bài tối ưu đường ghi riêng; ở đây chỉ cần nắm đúng contract HTTP.

## 4. Precision: tránh ghi sai thời điểm

Tham số `precision` chỉ ảnh hưởng **timestamp số Unix** trong line protocol, không đổi đơn vị field như `temperature_c` hay `bytes_received`.

| Giá trị | Đơn vị timestamp | Ví dụ một giây sau Unix epoch |
|---|---|---:|
| `s` | Giây | `1` |
| `ms` | Millisecond | `1000` |
| `us` | Microsecond | `1000000` |
| `ns` | Nanosecond | `1000000000` |

Ví dụ một timestamp số `1760000000`:

- Với `precision=s`: 1760000000 giây kể từ Unix epoch.
- Với `precision=ms`: 1760000000 millisecond.
- Với `precision=ns`: 1760000000 nanosecond.

Ba trường hợp tương ứng thời điểm hoàn toàn khác nhau. Lỗi precision thường không làm HTTP request thất bại; dữ liệu vẫn có thể được ghi nhưng xuất hiện ở thời điểm rất xa, khiến query theo khoảng hiện tại không tìm thấy.

**Checklist trước khi gửi:**

1. Producer tạo timestamp theo giây, mili giây, micro giây hay nano giây?
2. Query parameter `precision` có đúng đơn vị đó không?
3. Timestamp có bị chuyển sang float hoặc bị cắt chữ số khi serialize không?
4. Nếu không gửi timestamp, server sẽ dùng thời điểm nhận; điều đó có phù hợp với nghiệp vụ không?
5. Query sau ghi có dùng khoảng thời gian bao phủ đúng timestamp không?

## 5. Truy vấn bằng POST /api/v2/query

### 5.1. Hợp đồng request

Query API v2 nhận một **Flux query** và trả kết quả dạng annotated CSV. Với InfluxDB OSS 2.x:

| Thành phần | Giá trị |
|---|---|
| Method/path | `POST /api/v2/query` |
| `Authorization` | `Token <API_TOKEN>` |
| `org` hoặc `orgID` | Tên hoặc ID organization |
| `Content-Type` (raw Flux) | `application/vnd.flux` |
| `Accept` | `application/csv` |
| Request body | Flux query text |
| Response | Annotated CSV |

Khác write endpoint, URL query không cần tham số `bucket` bắt buộc; Flux chọn bucket ở `from(bucket: "telemetry_raw")`. Token phải có quyền read đối với bucket mà query truy cập.

### 5.2. Gửi Flux text trực tiếp

Tạo file `query.flux`:

```flux
from(bucket: "telemetry_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> last()
```

Gửi query:

```bash
test -n "$INFLUX_READ_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @query.flux
```

Ở đây:

- `range(start: -15m)` chọn khoảng 15 phút gần nhất theo thời gian server.
- `_measurement` lọc measurement `environment`.
- `_field` chọn field số `temperature_c`.
- `site` là tag để lọc site.
- `last()` lấy record cuối trong từng bảng Flux theo group key.

Nếu vừa ghi dữ liệu với timestamp cũ, `range(start: -15m)` có thể không trả kết quả. Hãy dùng khoảng thời gian chứa timestamp đã ghi hoặc tạo dữ liệu lab mới không có timestamp để server gán thời điểm hiện tại.

### 5.3. Body JSON thay cho raw Flux

API cũng chấp nhận `Content-Type: application/json` với body mô tả query. Cách này hữu ích khi muốn truyền thêm dialect để điều chỉnh CSV output:

Tạo `query.json`:

```json
{
  "query": "from(bucket: \"telemetry_raw\") |> range(start: -15m) |> filter(fn: (r) => r._measurement == \"environment\" and r._field == \"temperature_c\") |> last()",
  "type": "flux",
  "dialect": {
    "annotations": ["datatype", "group", "default"],
    "header": true,
    "delimiter": ",",
    "dateTimeFormat": "RFC3339"
  }
}
```

Gửi body JSON:

```bash
curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/csv' \
  --data-binary @query.json
```

Trong JSON envelope:

- `query` là Flux script.
- `type` phải là `flux`.
- `dialect` tùy chỉnh cách xuất kết quả dạng bảng.
- `annotations` có thể gồm `datatype`, `group` và `default`.
- `header` điều khiển dòng header; mặc định là true.
- `dateTimeFormat` mặc định RFC3339; có thể dùng RFC3339Nano nếu cần hiển thị timestamp nanosecond.

Chỉ chọn **một kiểu body cho mỗi request**: raw Flux với `application/vnd.flux` hoặc JSON envelope với `application/json`. Không gửi JSON body nhưng khai báo Content-Type là Flux.

## 6. Đọc kết quả annotated CSV

### 6.1. Vì sao kết quả có các dòng bắt đầu bằng dấu #

`/api/v2/query` mặc định trả **annotated CSV**. Ngoài dòng header và các record, response có thể chứa annotation mô tả kiểu dữ liệu, group key và giá trị mặc định:

```csv
#datatype,string,long,dateTime:RFC3339,double,string,string,string
#group,false,false,true,false,true,true,true
#default,_result,,,,,,
,result,table,_time,_value,_field,_measurement,site
,,0,2026-12-07T09:00:00Z,28.5,temperature_c,environment,hn_plant
,,0,2026-12-07T09:00:10Z,28.7,temperature_c,environment,hn_plant
```

Đây là ví dụ minh họa cấu trúc; giá trị thời gian và số đo không phải dữ liệu lấy từ máy của bạn.

| Dòng | Ý nghĩa |
|---|---|
| `#datatype` | Kiểu dữ liệu của từng cột: string, long, dateTime, double… |
| `#group` | Cột nào thuộc group key của bảng Flux |
| `#default` | Giá trị mặc định khi ô dữ liệu rỗng |
| Header | Tên cột như `_time`, `_value`, `_field`, `_measurement`, tag keys |
| Record | Một dòng kết quả query |
| Cột `result`/`table` | Phân biệt result và bảng Flux trong response |

Một response có thể có **nhiều bảng Flux**. Khi schema hoặc group key thay đổi, response có thể lặp annotation và header cho bảng tiếp theo, phân tách bằng dòng trống. Vì vậy không nên dùng cách đơn giản “bỏ ba dòng đầu rồi đọc phần còn lại” cho mọi query.

### 6.2. Parse CSV bằng thư viện CSV

Không tự tách dòng bằng dấu phẩy vì string field có thể chứa dấu phẩy hoặc dấu nháy kép đã được CSV escape. Dùng CSV parser chuẩn và xử lý annotation row theo hợp đồng:

1. Nhận diện dòng annotation bắt đầu bằng `#`.
2. Đọc `#datatype` để biết kiểu cột.
3. Đọc `#group` nếu ứng dụng cần giữ group key.
4. Đọc header để ánh xạ tên cột.
5. Đọc record rows; xử lý empty row và header/annotation lặp nếu có nhiều table.
6. Kiểm tra cột error nếu query gặp lỗi trong quá trình stream.

Nếu ứng dụng chỉ cần bảng phẳng, có thể cấu hình dialect không xuất annotation; đổi lại client mất metadata kiểu và group key. Đừng giả định mọi giá trị đều là string hoặc tự chuyển mọi số thành float nếu cần giữ độ chính xác integer.

### 6.3. Response có thể là HTTP 200 nhưng query lỗi sau khi stream bắt đầu

Nếu query lỗi **trước khi** server trả dữ liệu, HTTP status thể hiện lỗi (ví dụ 400). Nếu server đã bắt đầu gửi kết quả rồi mới phát hiện lỗi, lỗi có thể được mã hóa thành một bảng error trong annotated CSV và HTTP status vẫn là 200. Vì vậy client xử lý query dài cần đọc hết response body và kiểm tra cấu trúc error, không chỉ dựa vào status code.

## 7. Phân biệt /api/v2/query với InfluxQL và SQL

Tên API path không có nghĩa mọi ngôn ngữ query đều được chấp nhận.

| Query language | Endpoint phù hợp trong InfluxDB OSS 2.x | Ghi chú |
|---|---|---|
| **Flux** | `POST /api/v2/query` | Endpoint v2 native, body raw Flux hoặc JSON envelope |
| **InfluxQL** | `GET/POST /query` (v1-compatible API) | Cần DBRP mapping từ database/retention policy tới bucket |
| **SQL** | Không phải query language của `/api/v2/query` trong OSS 2.x | SQL là lựa chọn của InfluxDB 3 theo API/sản phẩm tương ứng |

Ví dụ `SELECT * FROM ...` là InfluxQL, không thể đặt trực tiếp vào body `/api/v2/query` rồi kỳ vọng Flux parser hiểu. Với InfluxQL trên OSS 2.x, dùng v1-compatible `/query` và DBRP mapping phù hợp. Nếu đang học API v2 trong bài này, hãy dùng Flux.

**Không nhầm với InfluxDB 3 Core:** 3 Core có API v3 và hỗ trợ SQL/InfluxQL theo sản phẩm; không suy ra endpoint Flux `/api/v2/query` của OSS 2.x là API query chính của 3 Core.

## 8. Phân tích status code và xử lý lỗi

### 8.1. Write API

| HTTP status | Ý nghĩa trên OSS 2.x | Hành động |
|---|---|---|
| `204 No Content` | Tất cả point trong batch đã ghi thành công | Ghi nhận thành công |
| `400 Bad Request` | Line protocol sai cú pháp; toàn batch bị từ chối | Đọc body, xác định dòng lỗi và sửa payload |
| `401 Unauthorized` | Thiếu/sai token hoặc token thiếu quyền ghi | Kiểm tra Authorization header và quyền write bucket |
| `404 Not Found` | Không tìm thấy org hoặc bucket | Kiểm tra tên/ID, org sở hữu bucket và URL |
| `413 Request Entity Too Large` | Request body quá lớn đối với giới hạn xử lý | Giảm payload hoặc kiểm tra giới hạn server/proxy |
| `422 Unprocessable Entity` | Dữ liệu đúng cú pháp nhưng một phần hoặc toàn bộ point bị từ chối do semantic/schema/retention | Đọc body, số point bị reject và nguyên nhân |
| `500 Internal Server Error` | Lỗi phía server | Kiểm tra server log, storage và trạng thái dịch vụ |
| `503 Service Unavailable` | Server tạm thời không nhận write | Tôn trọng `Retry-After` nếu có, retry có backoff |

Phân biệt `400` và `422` rất quan trọng:

- **400:** dữ liệu line protocol malformed; tài liệu OSS 2.x mô tả toàn request bị từ chối.
- **422:** request được parse nhưng point bị từ chối vì lỗi ngữ nghĩa như schema conflict hoặc retention; có thể có point đã ghi và point bị reject trong cùng batch.

Khi gặp 422, không retry nguyên batch một cách mù quáng. Đọc `message`, số point rejected/accepted và dữ liệu lỗi; nếu chỉ một số dòng bị từ chối, gửi lại toàn bộ có thể ghi lặp những điểm đã thành công. Kiểm tra measurement `rejected_points` trong bucket `_monitoring` nếu cơ chế monitoring của instance đang bật và tài liệu version áp dụng.

### 8.2. Query API

| HTTP status | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| `200 OK` | Query chạy và có response CSV | Parse toàn bộ body, kể cả error table nếu stream có lỗi |
| `400 Bad Request` | Flux syntax/JSON envelope/parameter sai hoặc org không hợp lệ | Kiểm tra Flux, Content-Type, org/orgID và body |
| `401 Unauthorized` | Token thiếu/sai hoặc không có quyền read | Dùng token có read-bucket permission |
| `404 Not Found` | Org hoặc tài nguyên tham chiếu không tồn tại | Kiểm tra org và bucket trong `from()` |
| `500 Internal Server Error` | Lỗi nội bộ trong lúc xử lý query | Xem log server và giảm phạm vi query để khoanh vùng |

Nếu query trả 200 nhưng CSV không có record, không nhất thiết là lỗi HTTP. Có thể bucket rỗng, time range không khớp, filter sai measurement/field/tag hoặc retention đã xóa dữ liệu. Kiểm tra Flux từng bước: `from()`, `range()`, sau đó mới thêm filter/aggregate.

### 8.3. Kiểm tra request ở cấp HTTP

Khi debug, thu thập các thông tin không nhạy cảm:

- Method và path endpoint.
- HTTP status code và response content type.
- Org/bucket name hoặc ID đã được che dữ liệu nhạy cảm.
- Thời gian request, số dòng và kích thước payload.
- Error code/message và line number nếu server cung cấp.

Không ghi API token, mật khẩu, hoặc body có dữ liệu cá nhân vào log. Nếu cần chia sẻ trace, phải che header Authorization và dữ liệu nhạy cảm.

## 9. Quyền token: ghi được không có nghĩa query được

API token gắn với tập permission cụ thể. Một token write-only có thể gửi thành công vào `/api/v2/write` nhưng bị từ chối khi gọi `/api/v2/query`. Ngược lại, token read-only có thể query được nhưng không ghi được.

| Tác nhân | Permission tối thiểu cần thiết |
|---|---|
| Sensor gateway / Telegraf output | Write vào bucket đích |
| Dashboard / read API | Read bucket được query |
| Ứng dụng đọc và ghi cùng bucket | Read + write bucket đó |
| Pipeline đọc raw, ghi aggregate | Read raw + write bucket aggregate |
| Operator quản trị | Chỉ dùng khi tác vụ cần quyền toàn instance |

Kiểm tra token theo hai hướng:

1. Dùng write-only token gửi write request; kỳ vọng 204 nếu body hợp lệ.
2. Dùng read-only token query bucket; kỳ vọng 200.
3. Thử query bằng write-only token; kỳ vọng bị từ chối vì thiếu read permission.
4. Thử ghi bằng read-only token; kỳ vọng bị từ chối vì thiếu write permission.

Các phép thử phủ định nên chạy trên lab. Không thay token ứng dụng bằng operator token chỉ để làm cho request “hết lỗi”; cần cấp đúng permission.

## 10. Ví dụ tích hợp hoàn chỉnh

Giả sử bucket `telemetry_raw` chứa measurement `environment`. Ứng dụng cần ghi hai cảm biến và đọc nhiệt độ mới nhất của nhà máy Hà Nội.

### 10.1. Tạo file line protocol

```bash
cat > environment.lp <<'EOF'
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2
EOF
```

### 10.2. Ghi dữ liệu

```bash
test -n "$INFLUX_WRITE_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @environment.lp
```

Xác nhận status là 204. Nếu 400/422, đọc response body và sửa payload trước khi query.

### 10.3. Tạo query Flux

```bash
cat > latest-temperature.flux <<'EOF'
from(bucket: "telemetry_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> group(columns: ["device_id"])
  |> last()
EOF
```

### 10.4. Query và nhận CSV

```bash
test -n "$INFLUX_READ_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @latest-temperature.flux
```

Kết quả có thể gồm nhiều bảng, mỗi bảng tương ứng một group key hoặc nhóm thiết bị. Nếu muốn kết quả một bảng duy nhất, cần thiết kế `group()`/Flux query phù hợp; không mặc định mỗi query chỉ trả một table.

### 10.5. Đối chiếu hai request

| Kiểm tra | Write | Query |
|---|---|---|
| URL | `/api/v2/write?org=...&bucket=...&precision=ns` | `/api/v2/query?org=...` |
| Token | `INFLUX_WRITE_TOKEN` | `INFLUX_READ_TOKEN` |
| Content-Type | `text/plain; charset=utf-8` | `application/vnd.flux` |
| Accept | `application/json` | `application/csv` |
| Body file | `environment.lp` | `latest-temperature.flux` |
| Kết quả | `204` | `200` + annotated CSV |

## 11. Tự động hóa và tích hợp ứng dụng

### 11.1. Khi nào gọi API trực tiếp?

Gọi HTTP API trực tiếp phù hợp khi:

- Ứng dụng có sẵn line protocol hoặc Flux và cần tích hợp đơn giản.
- Cần thử request độc lập với client library để chẩn đoán.
- Muốn điều khiển rõ headers, org, bucket, precision và định dạng response.
- Dùng một service trung gian để tổng hợp hoặc query theo yêu cầu.

Với ứng dụng dài hạn, client library chính thức thường giúp quản lý connection, serialization, batching và error handling thuận tiện hơn. Dù dùng thư viện, hiểu endpoint HTTP vẫn giúp chẩn đoán request thực tế.

### 11.2. Telegraf output plugin có dùng cùng API không?

`outputs.influxdb_v2` của Telegraf gửi metrics tới InfluxDB 2.x bằng cơ chế API v2. Thay vì tự dựng curl cho từng lần flush, Telegraf quản lý input plugin, serializer và output. Cấu hình endpoint/org/bucket/token phải khớp server:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_WRITE_TOKEN"
  organization = "factory-ops"
  bucket = "telemetry_raw"
```

Telegraf chạy bằng service có thể không nhận biến môi trường đã export trong terminal tương tác; secret phải được khai báo qua cơ chế môi trường của service. Để kiểm tra output, chạy agent thực tế hoặc `--once` và xem log; `--test` chỉ xác minh input/processor/aggregator và không chứng minh request write đã tới server.

### 11.3. Phân biệt API và CLI

| Cách thao tác | Ví dụ | Khi dùng |
|---|---|---|
| HTTP API write | `POST /api/v2/write` | Tích hợp ứng dụng, script, agent |
| HTTP API query | `POST /api/v2/query` | Ứng dụng cần kết quả Flux dạng CSV |
| CLI write | `influx write` | Lab, quản trị thủ công, script đã cài CLI |
| CLI query | `influx query` | Phân tích tương tác hoặc automation dùng CLI |

CLI là client gọi API và có thể quản lý cấu hình/token giúp người vận hành. Nó không thay đổi semantics của endpoint; lỗi HTTP ở tầng API vẫn có thể xuất hiện khi chạy qua CLI.

## 12. Bảo mật và độ tin cậy của request

- **Dùng HTTPS** qua mạng không tin cậy; không gửi token dạng rõ qua HTTP công cộng.
- **Dùng token least privilege**: write-only cho ingest, read-only cho query; scope theo bucket.
- **Không đặt token trong URL** vì URL thường xuất hiện trong proxy/access log và lịch sử shell.
- **Không log header Authorization** hoặc payload nhạy cảm. Nếu log lỗi, che token và thông tin định danh.
- **Giới hạn quyền truy cập network** vào cổng API; chỉ cho các service cần thiết kết nối.
- **Kiểm tra timestamp precision** và đồng hồ producer; dữ liệu ghi sai thời điểm vẫn có thể nhận 204.
- **Xử lý 422** theo từng point bị reject; không retry cả batch một cách mù quáng.
- **Xử lý timeout** như trạng thái có thể chưa chắc chắn: client không nhận response không chứng minh server chưa ghi.
- **Đọc hết response query** và parse annotated CSV; HTTP 200 không loại trừ error table nếu stream gặp lỗi sau khi đã gửi kết quả.

Các nguyên tắc này áp dụng cho ứng dụng, Telegraf và script gọi API. Không cần cấp operator token cho collector hoặc dashboard.

## 13. Bài thực hành có lời giải

### Bài 1 — Viết request sai Content-Type

Bạn gửi line protocol vào `/api/v2/write` nhưng dùng:

```http
Content-Type: application/json
```

Server trả lỗi parse.

**Lời giải:** đổi thành `Content-Type: text/plain; charset=utf-8`. Body của write API là line protocol text; JSON object không được tự chuyển thành point.

### Bài 2 — Timestamp lệch nhiều năm

Payload chứa timestamp Unix theo **giây**, nhưng URL ghi `precision=ns`. Server trả 204 nhưng query `range(start: -1h)` không thấy dữ liệu.

**Lời giải:** dùng `precision=s` hoặc chuyển timestamp sang nanosecond đúng cách. HTTP 204 chỉ xác nhận server ghi thành công theo cách diễn giải timestamp được gửi; nó không xác nhận producer đã chọn đúng đơn vị thời gian.

### Bài 3 — Query API trả 401

Write token dùng được cho `/api/v2/write` nhưng query bị 401.

**Lời giải:** token có thể chỉ có write permission. Dùng token có `read-bucket` cho bucket tương ứng. Không cấp operator token cho dashboard để bỏ qua vấn đề quyền.

### Bài 4 — Query API trả 400

Bạn gửi `SELECT * FROM environment` trong body `/api/v2/query`.

**Lời giải:** endpoint `/api/v2/query` của InfluxDB OSS 2.x dùng Flux. Viết query Flux, ví dụ `from(bucket: "telemetry_raw") |> range(start: -1h)`. Nếu bắt buộc dùng InfluxQL, sử dụng v1-compatible `/query` và DBRP mapping phù hợp.

### Bài 5 — Write batch trả 422

Một số point có field type conflict nhưng các point khác hợp lệ.

**Lời giải:** đọc error body để xác định số point bị reject và nguyên nhân. Trong OSS 2.x, 422 có thể là partial write: các điểm hợp lệ đã được ghi và có thể query được. Sửa dòng lỗi, chỉ gửi lại phần cần thiết, tránh ghi lặp cả batch.

### Câu hỏi tự kiểm tra

1. **`/api/v2/write` dùng method nào?** POST.
2. **Body của write API là JSON không?** Không, là line protocol text.
3. **Bucket được chọn ở đâu trong write request?** Query parameter `bucket`, bằng tên hoặc ID.
4. **`precision` mặc định là gì?** Nanosecond (`ns`).
5. **HTTP 204 có response JSON không?** Không, No Content.
6. **`/api/v2/query` dùng ngôn ngữ nào?** Flux.
7. **Bucket của query được chọn ở đâu?** Trong Flux `from(bucket: "...")`.
8. **Query API trả định dạng nào mặc định?** Annotated CSV có header và annotation.
9. **Token write-only có query được không?** Không, nếu không có read permission.
10. **`400` và `422` khác nhau thế nào ở write API?** 400 là cú pháp line protocol sai và toàn batch bị từ chối; 422 là lỗi semantic, có thể chỉ một phần point bị từ chối.
11. **Có thể dùng InfluxQL trong `/api/v2/query` không?** Không; dùng endpoint tương thích v1 `/query`.
12. **InfluxDB OSS 2.x xử lý write đồng bộ hay bất đồng bộ?** Đồng bộ; 204 cho biết toàn batch đã ghi. Cloud có thể queue và eventual consistency.

## 14. Tài liệu API chính thức của InfluxData

- [InfluxDB OSS 2.x — HTTP API overview](https://docs.influxdata.com/influxdb/v2/api/).
- [InfluxDB OSS 2.x — POST /api/v2/write](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Write data with the API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
- [InfluxDB OSS 2.x — POST /api/v2/query](https://docs.influxdata.com/influxdb/v2/api/query/).
- [InfluxDB OSS 2.x — Query with the InfluxDB API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
- [InfluxDB OSS 2.x — Annotated CSV reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
- [InfluxDB OSS 2.x — Troubleshoot write failures and rejected points](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB OSS 2.x — Common API parameters: org, bucket, precision](https://docs.influxdata.com/influxdb/v2/api/common-parameters/).

**Ghi nhớ:** `POST /api/v2/write` nhận **line protocol**, cần org, bucket, precision đúng và token có quyền write; `POST /api/v2/query` nhận **Flux**, cần org và token có quyền read, rồi trả **annotated CSV**. Đọc status code cùng response body, phân biệt lỗi cú pháp 400 với semantic rejection 422, và luôn xác minh timestamp/bucket/filter trước khi kết luận dữ liệu bị mất.
