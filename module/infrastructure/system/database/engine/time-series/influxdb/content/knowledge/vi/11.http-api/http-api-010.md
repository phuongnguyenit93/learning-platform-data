# Dùng curl để tái hiện yêu cầu và kiểm tra hợp đồng API

> **Chương:** HTTP API  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Dùng curl để tái hiện một HTTP request, đọc đúng phản hồi và kiểm tra hợp đồng API của InfluxDB. Bài tập trung vào method, URL/path, query parameters, headers, body, authentication, status code, TLS và định dạng response; có ví dụ riêng cho OSS 1.x, OSS 2.x và InfluxDB 3 Core.

## 1. Vì sao cần tái hiện request bằng curl?

Một ứng dụng báo “không ghi được metric”. Thông báo chung đó chưa cho biết nguyên nhân nằm ở URL, token, bucket, payload, proxy hay phiên bản API. Một request curl tối giản giúp tách từng yếu tố: gửi một request có kiểm soát, quan sát status code, headers và response body, sau đó đối chiếu với cùng endpoint bằng ứng dụng thật.

Mục tiêu không phải ghi nhớ một lệnh curl duy nhất. Người vận hành cần hiểu **hợp đồng HTTP** mà client và InfluxDB phải cùng tuân theo:

1. **Method:** GET, POST, HEAD... có đúng với thao tác không?
2. **URL:** scheme, host, port và path có trỏ đúng API của phiên bản đang chạy không?
3. **Query parameters:** org, bucket, database, precision, query, format có tên và giá trị đúng không?
4. **Headers:** Authorization, Content-Type, Accept có đúng loại và đúng giá trị không?
5. **Body:** line protocol, Flux hay SQL nằm đúng vị trí và encoding không?
6. **Response:** status, headers và body nói gì về kết quả?
7. **Transport:** TLS, proxy, timeout và DNS có làm thay đổi request/response không?

Sau bài học, người học có thể:

- Đọc một HTTP request như một hợp đồng gồm method, URL, headers và body.
- Dùng curl để tái hiện write/query request cho OSS 1.x, OSS 2.x và 3 Core.
- Dùng đúng kiểu xác thực: Basic auth theo cấu hình v1, Token cho API v2, Bearer token cho native API v3.
- Chọn Content-Type và Accept tương ứng line protocol, Flux CSV, SQL JSON/CSV.
- Giữ nguyên newline của payload bằng --data-binary và encode query parameters bằng --data-urlencode.
- Thu thập status code, response headers và body để khoanh vùng lỗi.
- Chẩn đoán lỗi do endpoint/version, quyền, proxy, TLS, timeout hoặc payload.
- Chia sẻ một bản tái hiện an toàn mà không làm lộ token hay dữ liệu nhạy cảm.

Các ví dụ dùng endpoint local mặc định thường gặp. Hãy thay URL, target và credential bằng thông tin môi trường lab. Không chạy request ghi thử vào production nếu chưa xác định rõ database/bucket đích.

## 2. Mô hình một HTTP request

~~~text
METHOD scheme://host:port/path?query_parameters
Header-Name: header-value
Header-Name: header-value

request body
~~~

Ví dụ khái quát:

~~~http
POST /api/v2/write?org=plant-ops&bucket=lab&precision=ns HTTP/1.1
Host: localhost:8086
Authorization: Token <token>
Content-Type: text/plain; charset=utf-8

sensor_readings,device=s-17 temperature_c=26.4
~~~

| Thành phần | Câu hỏi kiểm tra | Lỗi thường gặp |
| --- | --- | --- |
| Method | Endpoint yêu cầu GET hay POST? | Gửi GET tới write API |
| Scheme/host/port | Đang gọi HTTP hay HTTPS, đúng server và port? | Nhầm port, reverse proxy, DNS |
| Path | Có đúng prefix và endpoint của phiên bản? | Dùng /api/v2/write trên v1 |
| Query | Tên tham số, URL encoding và target có đúng? | Sai org, bucket, db hoặc precision |
| Authorization | Loại token/credential có đúng API? | Gửi Bearer thay vì Token |
| Content-Type | Server được báo body thuộc định dạng nào? | Gửi Flux như text/plain hoặc line protocol như JSON |
| Accept | Client muốn nhận định dạng nào? | Kỳ vọng JSON nhưng endpoint trả CSV |
| Body | Nội dung có đúng cú pháp và không bị biến đổi? | Mất newline, shell expand ký tự |
| Response | Status và body có chỉ ra kết quả? | Chỉ nhìn status hoặc chỉ nhìn body |

Một request có thể đến đúng server nhưng vẫn thất bại vì một thành phần hợp đồng sai. Khi tái hiện, thay đổi từng yếu tố một và lưu lại request tối thiểu đã thành công.

## 3. Xác định API theo sản phẩm trước khi viết curl

Tên “InfluxDB” bao gồm nhiều thế hệ. Các endpoint, target, authentication và query language khác nhau.

| Sản phẩm | Port local thường gặp | Write endpoint | Query endpoint trong bài | Target | Query language |
| --- | ---: | --- | --- | --- | --- |
| InfluxDB OSS 1.x | 8086 | POST /write | GET/POST /query | Database + retention policy tùy chọn | InfluxQL |
| InfluxDB OSS 2.x | 8086 | POST /api/v2/write | POST /api/v2/query | Organization + bucket | Flux |
| InfluxDB 3 Core native API | 8181 | POST /api/v3/write_lp | GET /api/v3/query_sql | Database | SQL hoặc InfluxQL |

**Port chỉ là giá trị mặc định thường gặp**, không phải cách xác định phiên bản. Cài đặt có thể đổi port hoặc đặt InfluxDB sau reverse proxy với base path riêng. Hãy xác nhận binary/server và API đang được triển khai trước khi chọn lệnh.

### 3.1. Ba kiểu xác thực không được tráo đổi

- **OSS 1.x:** có thể bật HTTP authentication và dùng Basic auth theo cấu hình; môi trường không bật auth có thể cho request không credential. Không tắt auth production để làm ví dụ chạy được.
- **OSS 2.x API v2:** dùng header Authorization với scheme **Token**.
- **InfluxDB 3 Core native API:** dùng header Authorization với scheme **Bearer**.

InfluxDB 3 Core còn có các endpoint tương thích v1/v2. Nếu client gọi compatibility endpoint, hãy tuân thủ hợp đồng của endpoint đó; không suy ra loại header chỉ từ việc server bên dưới là Core.

### 3.2. Cấu trúc query cũng khác

- OSS 1.x dùng **InfluxQL** tại /query.
- OSS 2.x dùng **Flux** tại /api/v2/query; các endpoint compatibility có thể hỗ trợ InfluxQL tùy cấu hình.
- InfluxDB 3 Core native query hỗ trợ **SQL** và **InfluxQL**; không chạy Flux native.

Không thể thay URL trong lệnh Flux v2 thành endpoint v3 rồi mong server tự dịch ngôn ngữ. Hãy kiểm tra cả path, Content-Type, body và query language.

## 4. Những tùy chọn curl cần nắm

| Tùy chọn | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| -X / --request | Chỉ định HTTP method | Cần POST rõ ràng hoặc method đặc biệt |
| -H / --header | Thêm HTTP header | Authorization, Content-Type, Accept |
| --data-binary | Gửi body gần nguyên dạng, giữ newline/byte | Line protocol hoặc file payload |
| --data-urlencode | URL-encode một tham số hoặc giá trị | Query string có khoảng trắng, dấu nháy, SQL |
| --get | Chuyển dữ liệu --data-urlencode thành query string GET | Gọi GET query endpoint |
| -i / --include | Hiển thị response headers cùng body | Xem status và headers trong một lần thử |
| -sS | Tắt progress bar nhưng vẫn hiện lỗi curl | Log gọn, vẫn giữ lỗi transport |
| -o file | Ghi response body vào file | Tách body khỏi output |
| -w / --write-out | In metadata sau request | Ghi status code, thời gian |
| --connect-timeout | Giới hạn thời gian thiết lập kết nối | Tránh chờ kết nối quá lâu |
| --max-time | Giới hạn tổng thời gian request | Smoke test có deadline |
| -u / --user | Gửi HTTP Basic credentials | API v1 khi auth được bật |
| --cacert | Chỉ định CA certificate tin cậy | HTTPS với CA nội bộ |
| -v | Verbose request/response | Chẩn đoán tạm thời; có thể lộ header nhạy cảm |

**Khác biệt giữa --data và --data-binary:** --data-binary @points.lp phù hợp khi cần gửi file line protocol nguyên trạng, gồm newline giữa các point. --data có thể xử lý body theo quy tắc form và đặt Content-Type mặc định khác; không dùng nó tùy tiện cho payload text/plain.

--data-urlencode dành cho tham số URL hoặc giá trị cần encode, chẳng hạn câu SQL có dấu cách, dấu nháy và ký tự đặc biệt. Không dùng nó để gửi line protocol body.

### 4.1. Quan sát status code và body tách biệt

~~~bash
curl --silent --show-error \
  --output response.body \
  --write-out 'HTTP %{http_code}\nContent-Type %{content_type}\nTotal %{time_total}s\n' \
  'http://localhost:8086/health'
~~~

Response body được ghi vào response.body; status, content type và tổng thời gian được in ra terminal. Với lỗi, đọc cả hai phần. Nếu muốn xem header trực tiếp, dùng -i; không cần vừa ghi body ra file vừa in toàn bộ header trong mọi tình huống.

### 4.2. Kiểm tra curl trước khi tái hiện

~~~bash
curl --version
~~~

Ghi lại phiên bản curl và các giao thức TLS được build vào binary khi điều tra lỗi HTTPS. Tùy chọn --fail-with-body chỉ có trên các phiên bản curl đủ mới; ví dụ trong bài không bắt buộc tùy chọn này.

## 5. Chuẩn bị payload và query thành file

Tách body khỏi command line giúp request dễ lặp lại, tránh lỗi quoting và giữ được nhiều dòng.

Tạo file points.lp:

~~~text
http_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true
http_probe,device=demo-02,site=lab-a temperature_c=27.1,ok=true
~~~

Tạo file query.flux cho OSS 2.x:

~~~flux
from(bucket: "http_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "http_probe" and
    r._field == "temperature_c"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
~~~

Và file query.sql cho InfluxDB 3 Core:

~~~sql
SELECT time, device, site, temperature_c
FROM http_probe
WHERE time >= NOW() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
~~~

Khi tái hiện lỗi, lưu bản sao payload và query đã được làm sạch dữ liệu nhạy cảm. Không lưu token vào cùng thư mục hoặc commit file thử nghiệm chứa credential.

## 6. Thực hành A — InfluxDB OSS 1.x

Giả định server local ở http://localhost:8086, database http_lab đã tồn tại và xác thực được cấu hình phù hợp. Nếu authentication bật, dùng user có quyền trên database; không giả định mọi server v1 đều cho phép anonymous access.

### 6.1. Ping server

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/ping'
~~~

OSS 1.x thường trả **204 No Content** cho GET /ping, kèm header phiên bản. Body rỗng là bình thường đối với 204. Ping chỉ xác nhận endpoint phản hồi; nó chưa xác nhận database tồn tại hoặc user có quyền ghi.

### 6.2. Ghi line protocol

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/write?db=http_lab&precision=ms' \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @points.lp
~~~

Nếu server yêu cầu Basic auth, thêm tùy chọn sau vào cùng lệnh curl:

~~~bash
--user "$INFLUX_USER:$INFLUX_PASSWORD"
~~~

Tránh đưa mật khẩu thật vào tài liệu, script chia sẻ hoặc lịch sử terminal dùng chung; ưu tiên credential store/secret manager và HTTPS.

**Hợp đồng của request:**

| Thành phần | Giá trị |
| --- | --- |
| Method | POST |
| Path | /write |
| Target | db=http_lab |
| Precision | ms trong ví dụ |
| Content-Type | text/plain; charset=utf-8 |
| Body | File line protocol |
| Thành công thường gặp | HTTP 204 |

OSS 1.x mặc định precision là nanosecond nếu không khai báo. Ví dụ file points.lp không có timestamp nên precision không ảnh hưởng các dòng đó; khi payload có timestamp, tham số precision phải phản ánh đúng đơn vị số.

### 6.3. Query bằng InfluxQL

~~~bash
curl --silent --show-error --include --get \
  'http://localhost:8086/query' \
  --data-urlencode 'db=http_lab' \
  --data-urlencode 'q=SELECT temperature_c FROM http_probe WHERE time > now() - 15m'
~~~

Nếu auth bật, thêm Basic auth như ở bước write. --get đặt các giá trị db và q vào query string; --data-urlencode bảo đảm dấu cách và ký tự của InfluxQL được encode. Response thành công thường là JSON có results và series nếu có dữ liệu; query không có hàng có thể trả JSON hợp lệ nhưng series rỗng.

### 6.4. Phân biệt query không có dữ liệu và query lỗi

- HTTP 200 cùng JSON results không có series: request có thể hợp lệ nhưng không tìm thấy điểm thỏa filter/time range.
- JSON có error hoặc results[].error: query có lỗi dù status ở một số phiên bản/đường tương thích có thể cần xem thêm body.
- HTTP 401/403: xác thực/quyền.
- HTTP 404: sai path, proxy hoặc endpoint.
- Không kết luận chỉ từ HTTP 200; parse body để kiểm tra lỗi cấp query.

## 7. Thực hành B — InfluxDB OSS 2.x

Giả định OSS 2.x ở http://localhost:8086, organization plant-ops, bucket http_lab đã tạo và token có quyền write/read trên bucket. API v2 dùng Token auth.

Khai báo token trong Bash cho phiên terminal hiện tại:

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_READ_WRITE_TOKEN'
~~~

Không thay placeholder bằng token thật trong file tài liệu. Trong production, nạp secret từ cơ chế quản lý bí mật của hệ thống.

### 7.1. Kiểm tra health

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/health'
~~~

OSS 2.x thường trả HTTP 200 và JSON thể hiện trạng thái pass khi server khỏe. Health không xác nhận token có quyền đọc/ghi bucket; vẫn cần gọi endpoint dữ liệu.

### 7.2. Ghi qua API v2

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @points.lp
~~~

**Hợp đồng:**

| Thành phần | Giá trị |
| --- | --- |
| Method | POST |
| Path | /api/v2/write |
| Target | org=plant-ops, bucket=http_lab |
| Precision | ns |
| Authorization | Token ... |
| Content-Type | text/plain |
| Body | Line protocol |
| Thành công thường gặp | HTTP 204 No Content |

Token có quyền ghi bucket là cần thiết. Token chỉ có quyền write không nhất thiết có quyền query; dùng token read/write trong lab hoặc hai token có scope phù hợp cho từng thao tác.

### 7.3. Query bằng Flux

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/api/v2/query?org=plant-ops' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @query.flux
~~~

**Hợp đồng:**

- Method POST.
- Query parameter org chọn organization.
- Authorization dùng Token.
- Content-Type application/vnd.flux chỉ ra body là Flux.
- Accept application/csv yêu cầu kết quả dạng annotated CSV.
- Body là Flux script, không phải line protocol.

Response CSV có thể chứa các dòng metadata như #datatype, #group, #default. Đây là một phần định dạng annotated CSV, không phải lỗi. Nếu query hợp lệ nhưng không có point, response vẫn có thể là CSV chỉ có metadata/header.

### 7.4. Phân biệt write success và query permission

Nếu write trả 204 nhưng query trả 403, kiểm tra token. Đừng kết luận bucket hoặc measurement chưa được tạo chỉ vì query bị từ chối. Xác minh quyền read của token, organization, bucket và endpoint query trước khi thay payload.

## 8. Thực hành C — InfluxDB 3 Core native API

Giả định InfluxDB 3 Core ở http://localhost:8181, database http_lab đã tồn tại và token được cấp quyền tương ứng. Native API dùng database, Bearer token và SQL/InfluxQL.

~~~bash
export INFLUXDB3_AUTH_TOKEN='REPLACE_WITH_INFLUXDB3_TOKEN'
~~~

### 8.1. Kiểm tra health và ping

~~~bash
curl --silent --show-error --include \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://localhost:8181/health'
~~~

Health endpoint của Core mặc định cần xác thực. HTTP 401 khi thiếu token có thể là phản hồi xác thực, không tự động chứng minh server ngừng hoạt động. Core dùng GET /ping để lấy thông tin server/build; không dùng HEAD /ping như một phép thử tương thích với mọi thế hệ.

~~~bash
curl --silent --show-error --include \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://localhost:8181/ping'
~~~

### 8.2. Ghi line protocol qua native v3

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8181/api/v3/write_lp?db=http_lab&precision=nanosecond&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary @points.lp
~~~

**Hợp đồng:**

| Thành phần | Giá trị |
| --- | --- |
| Method | POST |
| Path | /api/v3/write_lp |
| Target | db=http_lab |
| Precision | nanosecond trong ví dụ |
| Partial behavior | accept_partial=false |
| Authorization | Bearer ... |
| Content-Type | text/plain |
| Body | Line protocol |
| Thành công thường gặp | HTTP 204 |

Native v3 hỗ trợ các tên precision như second, millisecond, microsecond, nanosecond và auto theo API. Ví dụ không có timestamp trong file nên precision không làm thay đổi thời điểm; nếu thêm timestamp, phải đặt đúng đơn vị. accept_partial=false hữu ích cho bài kiểm tra batch: nếu có dòng lỗi, yêu cầu từ chối toàn batch theo semantics của endpoint/phiên bản. Không mang tham số này sang API v1/v2 nếu endpoint không hỗ trợ.

### 8.3. Query SQL qua HTTP API

~~~bash
curl --silent --show-error --include --get \
  'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=http_lab' \
  --data-urlencode "q=SELECT time, device, site, temperature_c FROM http_probe WHERE time >= NOW() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 20" \
  --data-urlencode 'format=json'
~~~

**Hợp đồng:**

- Method GET.
- Path /api/v3/query_sql.
- Target db=http_lab.
- Query parameter q là SQL đã URL-encode.
- format=json yêu cầu response JSON.
- Authorization dùng Bearer token.

Với câu SQL dài hoặc phức tạp, --data-urlencode tránh phải tự escape dấu cách, dấu nháy và ký tự &. Không nối SQL thô vào URL bằng string concatenation nếu có thể dùng tham số encode.

### 8.4. Query CSV nếu cần đọc theo dòng

Có thể đổi format=json thành format=csv để nhận CSV nếu endpoint/version hỗ trợ định dạng đó. Đừng giả định response SQL v3 có cùng annotated CSV schema như Flux v2; định dạng response là một phần hợp đồng riêng.

## 9. Query parameters và URL encoding

URL có dạng:

~~~text
scheme://host:port/path?key1=value1&key2=value2
~~~

Dấu & phân tách query parameters; dấu cách và một số ký tự phải được URL-encode. Khi viết curl, có hai cách phổ biến:

**Cách 1 — URL ngắn, giá trị đơn giản:**

~~~bash
curl 'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns'
~~~

**Cách 2 — để curl encode từng tham số:**

~~~bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=http_lab' \
  --data-urlencode 'q=SELECT temperature_c FROM http_probe WHERE time > now() - 15m'
~~~

Với GET query API, --get đưa các tham số --data-urlencode vào URL. Với POST query API v2, org nằm ở URL còn Flux script nằm trong body; không thêm --get vì sẽ biến request thành GET.

### 9.1. Tránh lỗi shell làm thay đổi URL

URL có & trong shell phải được đặt trong dấu nháy; nếu không, shell có thể diễn giải & là toán tử chạy nền. Tương tự, SQL có dấu nháy đơn và dấu ngoặc kép cần được quote đúng. Dùng file body và --data-urlencode thường dễ tái hiện hơn một lệnh có nhiều tầng escaping.

### 9.2. Phân biệt query parameter với body field

- bucket=http_lab là query parameter của API v2, không phải tag hoặc field.
- precision=ms là query parameter điều khiển diễn giải timestamp, không phải field.
- temperature_c=26.4 trong line protocol body là field của point.
- device=s-17 trong line protocol body là tag.
- q=... là query parameter hoặc query body tùy API; không được chuyển tùy tiện giữa các endpoint.

## 10. Content-Type và Accept: hai chiều khác nhau

**Content-Type** mô tả định dạng body mà client gửi. **Accept** mô tả định dạng response mà client muốn nhận. Chúng không thay thế nhau.

| Request | Content-Type | Accept thường dùng | Body |
| --- | --- | --- | --- |
| Write line protocol v1/v2/v3 | text/plain | Không cần chỉ định trong ví dụ cơ bản | Line protocol |
| Query Flux v2 | application/vnd.flux | application/csv | Flux script |
| Query SQL v3 | Tham số format theo endpoint; query GET nằm trong URL | application/json nếu endpoint/version yêu cầu hoặc hỗ trợ | SQL qua query parameter |
| Query InfluxQL v1 | Query parameter q | application/json | InfluxQL qua query string |

Nếu gửi body Flux nhưng đặt Content-Type text/plain, server có thể không nhận diện đúng query format. Nếu đặt Accept JSON trong khi endpoint trả CSV theo contract, client có thể parse response sai. Hãy đọc tài liệu endpoint đúng version, không dùng một bộ header cho mọi API.

## 11. Đọc response: status code, headers và body

### 11.1. Status code thường gặp

| Status | Diễn giải phổ biến | Cách xử lý |
| --- | --- | --- |
| **200 OK** | Query/health thành công theo endpoint | Kiểm tra body có hàng dữ liệu hoặc status pass |
| **204 No Content** | Write/ping thành công theo endpoint | Body rỗng là bình thường; tiếp tục readback khi cần |
| **400 Bad Request** | Query, payload, tham số hoặc cú pháp không hợp lệ | Đọc body, kiểm tra method/path/Content-Type/body |
| **401 Unauthorized** | Thiếu hoặc sai credential | Kiểm tra header auth và secret |
| **403 Forbidden** | Đã xác thực nhưng thiếu quyền | Kiểm tra token scope và target |
| **404 Not Found** | Sai path hoặc target không tìm thấy | Kiểm tra API version, base path, database/bucket |
| **413 Payload Too Large** | Request quá lớn theo server/proxy | Chia nhỏ batch và kiểm tra giới hạn |
| **422 Unprocessable Entity** | Endpoint có thể từ chối schema/payload không hợp lệ | Đọc body và tài liệu đúng endpoint/version |
| **429 Too Many Requests** | Bị rate limit nếu dịch vụ/proxy áp dụng | Giảm tốc độ, backoff, xem quota |
| **5xx** | Server hoặc thành phần phụ trợ lỗi | Kiểm tra log, trạng thái dịch vụ, thử lại có kiểm soát |

Các status là dấu hiệu phổ biến, không phải bảo đảm mọi phiên bản hoặc reverse proxy sẽ dùng giống nhau cho cùng lỗi. **Body và headers là bằng chứng bổ sung bắt buộc** trước khi kết luận.

### 11.2. 204 không có body là thành công bình thường

Write endpoint của InfluxDB thường trả HTTP **204 No Content** khi request ghi thành công. Nếu dùng -i, curl sẽ hiển thị status và response headers nhưng không có body. Không dùng --fail rồi kết luận “không có nội dung nên thất bại”.

204 chỉ xác nhận write API đã tiếp nhận request theo hợp đồng endpoint. Nó không chứng minh dashboard đang query đúng bucket, database, measurement, field hay time range.

### 11.3. 200 không luôn đồng nghĩa có dữ liệu

Query hợp lệ nhưng không có point có thể trả HTTP 200 với kết quả rỗng. Phải đọc JSON/CSV và phân biệt:
- Request parse thành công, không có hàng phù hợp.
- Query có lỗi được biểu diễn trong body.
- Proxy trả trang HTML hoặc JSON lỗi thay cho response của InfluxDB.
- Query đúng nhưng time range không chứa timestamp.

Không chỉ dựa vào mã 200 để đánh dấu một phép kiểm tra dữ liệu thành công.

### 11.4. Headers có ích khi điều tra

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/health'
~~~

Quan sát Content-Type, Date, header phiên bản nếu endpoint cung cấp, và các header liên quan proxy. Header phiên bản có thể không xuất hiện hoặc bị proxy loại bỏ; đừng dùng nó làm nguồn duy nhất để xác định sản phẩm.

## 12. TLS, proxy và timeout

### 12.1. HTTPS với CA nội bộ

Nếu server dùng certificate do CA nội bộ cấp:

~~~bash
curl --silent --show-error --include \
  --cacert ./company-ca.pem \
  'https://influxdb.example.internal/health'
~~~

--cacert thêm CA để curl xác minh chứng chỉ server. Nếu môi trường dùng mutual TLS, có thể cần client certificate/key theo chính sách bảo mật:

~~~bash
curl --silent --show-error --include \
  --cacert ./company-ca.pem \
  --cert ./client.crt \
  --key ./client.key \
  'https://influxdb.example.internal/health'
~~~

Không dùng -k/--insecure làm cách sửa mặc định. Tùy chọn đó bỏ qua xác minh chứng chỉ và có thể che giấu lỗi trust hoặc nguy cơ giả mạo server. Chỉ dùng tạm trong lab cô lập để xác định nguyên nhân TLS, sau đó sửa CA/certificate đúng cách.

### 12.2. Timeout kết nối và timeout tổng

~~~bash
curl --silent --show-error \
  --connect-timeout 3 \
  --max-time 15 \
  --include \
  'http://localhost:8086/health'
~~~

- --connect-timeout 3: tối đa 3 giây để thiết lập kết nối.
- --max-time 15: tối đa 15 giây cho toàn request.

Nếu request query lớn, 15 giây có thể quá ngắn; đặt theo SLA và độ phức tạp query. Khi timeout, client không luôn biết server đã xử lý request ghi đến đâu. Với write, giữ payload và point identity ổn định khi kiểm tra/replay; không tự tạo timestamp mới chỉ vì response bị mất.

### 12.3. Reverse proxy và base path

Nếu InfluxDB nằm sau reverse proxy, URL public có thể là https://metrics.example.com/influx/. Proxy cần chuyển tiếp đúng path, query string, method, body và headers Authorization. Các lỗi thường gặp:

- Proxy bỏ mất prefix /influx.
- Không chuyển tiếp Authorization header.
- Giới hạn body nhỏ hơn batch của Telegraf.
- Timeout proxy ngắn hơn query.
- TLS kết thúc ở proxy nhưng upstream dùng scheme/port khác.
- Rewrite URL làm endpoint /api/v2/write thành path không tồn tại.

Tái hiện request trực tiếp đến server (nếu được phép) và qua proxy để so sánh. Không gửi token qua HTTP trên mạng không tin cậy.

## 13. Bảo vệ credential và dữ liệu trong quá trình tái hiện

### 13.1. Không ghi token vào file chia sẻ

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_TOKEN'
curl --header "Authorization: Token $INFLUX_TOKEN" ...
~~~

Trong script production, lấy secret từ secret manager hoặc biến môi trường do runtime cấp. Token không nên xuất hiện trong:
- Git repository, file .env được commit hoặc ticket công khai.
- Ảnh chụp terminal/log debug.
- Lệnh được gửi vào chat hoặc email.
- File curl trace chia sẻ mà chưa redaction.

### 13.2. Verbose có thể hiển thị Authorization

Verbose mode rất hữu ích để xem request line, TLS và headers, nhưng có thể làm lộ header Authorization hoặc cookie. Trước khi chia sẻ output:
- Xóa/redact token, username/password, cookie và query nhạy cảm.
- Xóa dữ liệu point có thể chứa định danh cá nhân.
- Giữ method, path, tên header, status và response body đã làm sạch để vẫn tái hiện được lỗi.

Không dùng --trace hoặc --trace-ascii trên production nếu chưa có quy trình bảo vệ file trace.

### 13.3. Quyền tối thiểu

Dùng token chỉ có quyền cần thiết:
- Writer chỉ cần quyền ghi vào bucket/database đích.
- Dashboard/query client cần quyền đọc.
- Token quản trị chỉ dùng cho thao tác quản trị cần thiết.
- Không chia sẻ admin token cho Telegraf hoặc script smoke test.

Nếu write thành công nhưng query 403, kiểm tra scope read; không cấp quyền admin chỉ để làm query hoạt động.

## 14. Windows PowerShell: dùng curl.exe và quote đúng

Trong Windows PowerShell, curl có thể là alias của Invoke-WebRequest. Để chạy đúng chương trình curl, dùng **curl.exe**.

Khai báo token trong phiên PowerShell:

~~~powershell
$env:INFLUX_TOKEN = 'REPLACE_WITH_TOKEN'
~~~

Ghi line protocol vào OSS 2.x bằng một lệnh:

~~~powershell
curl.exe --silent --show-error --include --request POST 'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns' --header "Authorization: Token $env:INFLUX_TOKEN" --header 'Content-Type: text/plain; charset=utf-8' --data-binary '@points.lp'
~~~

Một số điểm khác Bash:

- Dùng dấu nháy đơn cho URL để PowerShell không diễn giải &.
- Dùng curl.exe để tránh alias.
- --data-binary '@points.lp' đọc file payload; giữ dấu nháy để tránh PowerShell diễn giải chuỗi.
- Biến môi trường truy cập qua $env:INFLUX_TOKEN.
- Nếu cần nhiều dòng lệnh, dùng ký tự nối dòng PowerShell ở cuối mỗi dòng và không đặt khoảng trắng sau ký tự đó.

Nếu cần ghi response body ra file và lấy status:

~~~powershell
curl.exe --silent --show-error --output response.body --write-out 'HTTP %{http_code} Content-Type %{content_type}' 'http://localhost:8086/health'
~~~

## 15. Quy trình tái hiện lỗi có thể chuyển cho người khác

Một báo cáo tốt giúp người khác chạy lại request mà không cần quyền truy cập dữ liệu nhạy cảm.

### 15.1. Thu thập bảy mảnh thông tin

| Mảnh thông tin | Ghi lại |
| --- | --- |
| Sản phẩm/version | OSS 1.x, OSS 2.x, 3 Core; version cụ thể nếu biết |
| Client | curl version, OS/shell |
| Endpoint | Scheme, host đã ẩn nếu nhạy cảm, port, path |
| Request contract | Method, query parameters, header names, Content-Type, Accept |
| Body | File tối giản đã loại dữ liệu nhạy cảm |
| Response | HTTP status, response headers hữu ích, body đã redaction |
| Kết quả kỳ vọng/thực tế | Ví dụ: kỳ vọng 204, nhận 401; hoặc query kỳ vọng 2 hàng, nhận 0 |

Không đưa giá trị token thật vào báo cáo. Thay bằng [REDACTED], nhưng giữ nguyên loại auth header để người khác kiểm tra contract.

### 15.2. Thu nhỏ request tới một trường hợp tối thiểu

Nếu batch 10.000 dòng lỗi, tạo file có một dòng đại diện. Nếu query dài lỗi, bỏ dần filter và giữ một time range ngắn. Mục tiêu là xác định **thành phần nhỏ nhất làm request chuyển từ thành công sang thất bại**.

Một trình tự hiệu quả:

1. Kiểm tra endpoint health/ping theo đúng phiên bản.
2. Kiểm tra credential và target bằng thao tác read phù hợp.
3. Gửi một point tối thiểu vào target lab.
4. Query lại đúng measurement/table trong khoảng thời gian vừa ghi.
5. Tăng dần payload, filter hoặc kích thước batch cho đến khi lỗi tái xuất hiện.
6. Ghi lại status/body và điều kiện tái hiện chính xác.

### 15.3. Phân biệt lỗi client, proxy và server

- Nếu curl không tạo được kết nối: xem DNS, route, port, TLS và firewall.
- Nếu proxy trả HTML/JSON riêng: response có thể chưa đến InfluxDB.
- Nếu request đến InfluxDB và body báo lỗi parse/schema/auth: xử lý theo thông báo server.
- Nếu curl thành công nhưng ứng dụng thất bại: so sánh method, URL, headers, body bytes, encoding, timeout và proxy giữa hai client.

Đừng so sánh hai request chỉ bằng URL; khác biệt một header hoặc body encoding cũng có thể đổi kết quả.

## 16. Checklist kiểm tra hợp đồng API

| Nhóm | Câu hỏi nghiệm thu | PASS khi |
| --- | --- | --- |
| Product | Đã xác định chính xác thế hệ và endpoint? | Path/port khớp sản phẩm |
| Method | GET/POST đúng hợp đồng? | Server nhận đúng thao tác |
| URL | Scheme, host, port, base path chính xác? | Không có redirect/rewrite ngoài dự kiến |
| Query | Org, bucket, db, precision, q, format đúng? | Server xử lý đúng target và tham số |
| Auth | Token/Basic đúng loại và scope? | Không có 401/403 |
| Content-Type | Body format được khai báo đúng? | Server parse đúng loại request |
| Accept | Response format được yêu cầu đúng? | Client parse đúng CSV/JSON |
| Body | Payload/query không bị shell biến đổi? | Byte và newline đúng như file nguồn |
| Status | Đọc đúng status code? | Kết quả phù hợp endpoint |
| Response body | Có parse body để tìm lỗi cấp ứng dụng? | Không bỏ qua lỗi trong JSON/CSV |
| TLS/proxy | CA, path, header và timeout đúng? | Request đi qua đúng tuyến |
| Readback | Dữ liệu được query lại đúng target/time range? | Có hàng đúng với dữ liệu vừa ghi |

## 17. Bài tập tự kiểm tra có đáp án

**Bài 1 — Chọn method.** Vì sao ghi dữ liệu qua API v2 dùng POST /api/v2/write, còn query Flux cũng dùng POST nhưng path là /api/v2/query?

**Đáp án:** Method cho biết cách gửi request; path phân biệt thao tác. Cả write và query đều có body nên dùng POST theo hợp đồng endpoint, nhưng body lần lượt là line protocol và Flux.

**Bài 2 — Chọn Authorization.** Một request OSS 2.x dùng Authorization: Bearer ... và nhận 401. Cần kiểm tra gì?

**Đáp án:** API v2 dùng Authorization: Token .... Kiểm tra loại header, token, org/bucket và quyền write/read. Bearer là kiểu dùng cho native API v3.

**Bài 3 — Body nhiều dòng.** Vì sao --data-binary @points.lp thường phù hợp hơn tự đặt -d với một chuỗi nhiều dòng?

**Đáp án:** --data-binary giữ nội dung file gần nguyên dạng, gồm newline và byte. Nó giúp tái hiện payload nhiều point mà không bị form handling hoặc shell quoting làm thay đổi.

**Bài 4 — HTTP 204.** Write API trả 204 và body rỗng. Có phải request thất bại?

**Đáp án:** Không. 204 No Content là thành công thường gặp của write endpoint. Cần query readback nếu muốn xác nhận dữ liệu đúng target và time range.

**Bài 5 — HTTP 200 nhưng không có hàng.** Query trả 200 và kết quả rỗng. Có thể kết luận InfluxDB không hoạt động?

**Đáp án:** Không. Query có thể hợp lệ nhưng filter/time range không khớp. Kiểm tra body, database/bucket, measurement/table, field, tag và timestamp.

**Bài 6 — Sai endpoint.** Client đang chạy OSS 2.x nhưng gửi POST /api/v3/write_lp. Cần làm gì?

**Đáp án:** Dùng /api/v2/write với org/bucket và Token auth; không thay mỗi port. Endpoint, target, auth và precision phải cùng một hợp đồng API.

**Bài 7 — GET query với SQL.** Vì sao dùng --data-urlencode cùng --get?

**Đáp án:** --get đưa các giá trị đã encode vào query string. Nó tránh lỗi do dấu cách, dấu nháy và ký tự đặc biệt trong SQL. Không dùng --get cho POST query Flux v2 vì sẽ đổi method.

**Bài 8 — TLS certificate error.** Curl báo không tin cậy CA của server nội bộ. Có nên dùng -k làm cấu hình lâu dài?

**Đáp án:** Không. Dùng CA đúng với --cacert hoặc cấu hình trust store; -k bỏ qua xác minh chứng chỉ và chỉ nên dùng tạm trong lab cô lập để chẩn đoán.

**Bài 9 — Query 403 sau khi write 204.** Nguyên nhân thường gặp?

**Đáp án:** Token có quyền write nhưng không có quyền read, hoặc query target/scope khác. Dùng credential có quyền đọc phù hợp; không cấp admin token một cách mặc định.

## 18. Tài liệu chính thức để đối chiếu

Luôn chọn tài liệu theo sản phẩm và endpoint thực tế:

1. [InfluxDB OSS 1.x — HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/) — /ping, /write, /query, auth và query parameters.
2. [InfluxDB OSS 2.x — API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — health, write và query API.
3. [InfluxDB OSS 2.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/) — /api/v2/write, auth và precision.
4. [InfluxDB OSS 2.x — Query data with HTTP API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/) — /api/v2/query, Flux và CSV.
5. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — health và ping.
6. [InfluxDB 3 Core — Write line protocol over HTTP](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — /api/v3/write_lp, database và precision.
7. [InfluxDB 3 Core — SQL query HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — /api/v3/query_sql, format và query parameters.
8. [curl — command line options](https://curl.se/docs/manpage.html) — method, header, data, URL encoding, timeout, TLS và response metadata.

> **Nguyên tắc tái hiện:** Một lỗi HTTP API chỉ có thể được khoanh vùng khi giữ rõ **method + URL + query + headers + body + response**. Hãy chọn đúng hợp đồng của phiên bản InfluxDB, gửi body nguyên dạng, đọc cả status lẫn response body, bảo vệ credential và xác minh kết quả bằng query phù hợp.
