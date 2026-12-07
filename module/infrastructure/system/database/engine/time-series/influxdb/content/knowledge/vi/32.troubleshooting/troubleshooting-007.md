# Truy vấn sai ngôn ngữ, API hoặc tính năng không được hỗ trợ

Một truy vấn InfluxDB có thể thất bại dù câu lệnh nhìn hợp lý vì ba thành phần không khớp nhau: ngôn ngữ truy vấn, endpoint API và khả năng của phiên bản máy chủ. Ví dụ, gửi Flux vào endpoint InfluxQL thường tạo lỗi phân tích cú pháp; gọi API Flux của InfluxDB 2.x trên InfluxDB 3 để chạy Flux không biến Flux thành ngôn ngữ được hỗ trợ; một câu InfluxQL hợp lệ trên InfluxDB 1.x vẫn có thể dùng lệnh không được compatibility API của InfluxDB 2.x hỗ trợ.

Quy trình xử lý đúng bắt đầu bằng việc xác định sản phẩm và phiên bản, ghi lại request thực tế, xác nhận endpoint nhận đúng ngôn ngữ, rồi kiểm tra tính năng cụ thể có được phiên bản đó hỗ trợ hay không. Không nên sửa cú pháp ngẫu nhiên trước khi xác minh ba lớp này.

## 1. Phân biệt ngôn ngữ truy vấn

InfluxDB có nhiều ngôn ngữ truy vấn qua các thế hệ. Chúng có cú pháp và mô hình dữ liệu khác nhau.

| Ngôn ngữ | Cách nhận biết | Mô hình thường gặp | Dùng ở đâu |
|---|---|---|---|
| InfluxQL | SELECT ... FROM ... WHERE time ..., GROUP BY time() | Measurement, tag, field, database và retention policy | Ngôn ngữ gốc của InfluxDB 1.x; compatibility API của 2.x; được hỗ trợ trên 3.x với giới hạn theo phiên bản |
| Flux | from(bucket: ...) rồi lần lượt range() và filter() | Pipeline gồm các bảng, cột _time, _measurement, _field, _value và tag columns | InfluxDB 1.8+ nếu bật Flux; InfluxDB 2.x |
| SQL | SELECT ... FROM table WHERE ... | Database, table, cột và biểu thức SQL | InfluxDB 3; SQL là ngôn ngữ truy vấn chính của thế hệ này |

Ba ngôn ngữ có thể cùng chứa từ khóa SELECT, nhưng không thể hoán đổi trực tiếp. InfluxQL dùng GROUP BY time(5m); Flux dùng pipeline aggregateWindow(); SQL của InfluxDB 3 dùng cú pháp SQL với biểu thức thời gian và hàm cửa sổ theo DataFusion. Việc thay tên endpoint mà không chuyển đổi nội dung truy vấn sẽ không giải quyết được lỗi.

### 1.1. Nhận biết nhanh bằng cú pháp

InfluxQL:

~~~sql
SELECT mean("temperature")
FROM "sensor"
WHERE time > now() - 1h
GROUP BY time(5m), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature")
    |> group(columns: ["device"])
    |> aggregateWindow(every: 5m, fn: mean)
~~~

SQL trong InfluxDB 3:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS window,
    device,
    AVG(temperature) AS mean_temperature
FROM sensor
WHERE time > now() - INTERVAL '1 hour'
GROUP BY window, device
ORDER BY window
~~~

Ví dụ SQL minh họa cách tư duy SQL trên bảng dữ liệu; hãy xác nhận tên hàm và cú pháp thời gian theo phiên bản InfluxDB 3 đang dùng. Không dán nguyên truy vấn Flux hoặc InfluxQL vào API SQL và kỳ vọng máy chủ tự chuyển đổi.

## 2. Ma trận ngôn ngữ và API theo thế hệ

Đây là bước kiểm tra đầu tiên khi một truy vấn báo syntax error, unsupported query hoặc endpoint not found.

| Sản phẩm | Ngôn ngữ truy vấn | Endpoint HTTP thường dùng | Lưu ý quan trọng |
|---|---|---|---|
| InfluxDB OSS 1.x | InfluxQL | GET/POST /query | Ngôn ngữ mặc định; endpoint query nhận InfluxQL |
| InfluxDB OSS 1.8+ | Flux nếu bật | POST /api/v2/query | Flux được đóng gói nhưng tắt mặc định; cần flux-enabled = true |
| InfluxDB OSS 2.x | Flux | POST /api/v2/query | Query body là Flux; truyền org hoặc orgID, token và header Flux |
| InfluxDB OSS 2.x | InfluxQL tương thích 1.x | GET/POST /query | Bucket phải có DBRP mapping; SELECT chỉ đọc và chỉ hỗ trợ một tập lệnh |
| InfluxDB 3 Core | SQL | GET/POST /api/v3/query_sql | Cần database db, query q; API v3 dùng token |
| InfluxDB 3 Core | InfluxQL | GET/POST /api/v3/query_influxql hoặc v1-compatible /query | Tập tính năng InfluxQL vẫn đang được hoàn thiện |
| InfluxDB 3 Core | Flux | Không được hỗ trợ | Chuyển truy vấn sang SQL hoặc InfluxQL |

InfluxDB 3 có các sản phẩm Core, Enterprise và Cloud với bề mặt API có thể khác nhau. Ma trận endpoint v3 ở trên tập trung vào InfluxDB 3 Core; hãy chọn tài liệu đúng sản phẩm đang chạy. Tài liệu InfluxData hiện mô tả SQL và InfluxQL là hai ngôn ngữ của InfluxDB 3; Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3.

### 2.1. InfluxDB 1.x: InfluxQL mặc định, Flux tùy chọn

Trên InfluxDB 1.x, InfluxQL được gửi đến /query. Flux chỉ có trong InfluxDB 1.8 trở lên và bị tắt mặc định. Để bật Flux, đặt trong influxdb.conf:

~~~toml
[http]
  flux-enabled = true
~~~

Sau khi thay đổi cấu hình, khởi động lại InfluxDB theo quy trình vận hành rồi gửi Flux đến /api/v2/query. Nếu phiên bản 1.x cũ hơn 1.8, hoặc Flux chưa được bật, request Flux sẽ không chạy dù cú pháp truy vấn đúng.

Ví dụ InfluxQL trên 1.x:

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT mean(\"usage_user\") FROM \"cpu\" WHERE time > now() - 1h"
~~~

Ví dụ Flux trên 1.8+ đã bật Flux:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")'
~~~

Nếu bật authentication, dùng scheme và credential được cấu hình trên máy chủ. Trên endpoint Flux tương thích v2 của InfluxDB 1.8, tài liệu mô tả header Authorization: Token username:password. Không mặc định token của InfluxDB 2.x có thể dùng nguyên dạng trên mọi bản 1.x.

### 2.2. InfluxDB 2.x: Flux native và InfluxQL compatibility

InfluxDB 2.x dùng organization và bucket. Flux truy vấn trực tiếp bucket. InfluxQL vẫn có thể được dùng qua API tương thích 1.x, nhưng vì InfluxQL sử dụng mô hình database/retention policy, bucket đích phải được ánh xạ thành một cặp DBRP.

Flux request:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query?org=my-org" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")'
~~~

InfluxQL request:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=autogen" \
  --data-urlencode 'q=SELECT mean("usage_user") FROM "cpu" WHERE time > now() - 1h'
~~~

Ở request Flux, org hoặc orgID định tuyến truy vấn đến organization và query chỉ rõ bucket bằng from(bucket: ...). Ở request InfluxQL, db và rp là tên cũ trong DBRP mapping. Không thay org bằng db hoặc ngược lại một cách máy móc.

Kiểm tra DBRP mapping bằng CLI:

~~~sh
influx v1 dbrp list
~~~

Nếu bucket chưa có mapping, tạo mapping bằng influx v1 dbrp create với database, retention policy và bucket ID phù hợp. Mapping sai hoặc thiếu có thể làm truy vấn InfluxQL không tìm thấy dữ liệu dù Flux trên bucket vẫn hoạt động.

### 2.3. InfluxDB 3: SQL và InfluxQL, không dùng Flux

InfluxDB 3 Core có CLI riêng:

~~~sh
influxdb3 query \
  --database sensors \
  "SELECT * FROM environment WHERE time >= now() - INTERVAL '1 hour'"
~~~

Để chạy InfluxQL, khai báo ngôn ngữ:

~~~sh
influxdb3 query \
  --database sensors \
  --language influxql \
  "SELECT * FROM environment WHERE time > now() - 1h"
~~~

Ví dụ SQL qua HTTP:

~~~sh
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM environment WHERE time >= now() - INTERVAL '1 hour'"
~~~

Ví dụ InfluxQL qua HTTP:

~~~sh
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM environment WHERE time > now() - 1h"
~~~

InfluxDB 3 Core cũng cung cấp endpoint v1-compatible /query để hỗ trợ client InfluxQL cũ. Endpoint này vẫn chạy InfluxQL; nó không biến Flux thành ngôn ngữ được hỗ trợ. Database trong API v3 là database của InfluxDB 3, không phải organization/bucket theo mô hình 2.x.

## 3. Kiểm tra endpoint, HTTP method và header

Một câu truy vấn có thể đúng ngôn ngữ nhưng vẫn thất bại vì request được gửi sai đường dẫn, phương thức hoặc header.

| API | Method | Header quan trọng | Body/tham số |
|---|---|---|---|
| InfluxDB 1.x /query | GET hoặc POST | Authentication theo cấu hình; Accept tùy định dạng | q, db, rp, epoch |
| InfluxDB 1.8+ /api/v2/query | POST | Content-Type: application/vnd.flux, Accept: application/csv, Authorization khi bật auth | Body là Flux; query param có thể có org/orgID |
| InfluxDB 2.x /api/v2/query | POST | Authorization: Token ..., Content-Type: application/vnd.flux, Accept: application/csv | Body là Flux; bắt buộc org hoặc orgID |
| InfluxDB 2.x /query | GET hoặc POST | Authorization: Token ... | InfluxQL trong q; db và có thể rp |
| InfluxDB 3 /api/v3/query_sql | GET hoặc POST | Authorization: Bearer ... theo ví dụ API v3 | db và q; POST có thể gửi JSON |
| InfluxDB 3 /api/v3/query_influxql | GET hoặc POST | Authorization: Bearer ... theo ví dụ API v3 | db và q; POST có thể gửi JSON |

### 3.1. Phân biệt lỗi endpoint với lỗi cú pháp

- HTTP 404 hoặc thông báo route not found: kiểm tra host, port, path và sản phẩm. InfluxDB 1.x/2.x thường dùng cổng 8086; InfluxDB 3 Core mặc định dùng 8181.
- HTTP 405: method không được endpoint đó hỗ trợ; kiểm tra GET/POST theo API.
- HTTP 400: request body, query parameter hoặc cú pháp truy vấn có thể sai. Đọc error body trước khi thay query.
- HTTP 401: thiếu token, token sai hoặc scheme xác thực không đúng.
- HTTP 403: token được nhận diện nhưng không có quyền cần thiết.
- HTTP 404 kèm database/bucket not found: route có thể đúng nhưng tài nguyên định tuyến sai.
- HTTP 422: request được hiểu nhưng truy vấn hoặc dữ liệu không thể xử lý theo ngữ nghĩa của endpoint.
- HTTP 200 không luôn có nghĩa mọi statement thành công; với một số response kiểu InfluxQL, kiểm tra cả trường results, error và nội dung từng statement.

Không kết luận lỗi ngôn ngữ chỉ từ status code. Lưu response body nguyên văn đã loại bỏ thông tin xác thực và đối chiếu với log cùng thời điểm.

### 3.2. URL-encode query string

Với GET request, khoảng trắng, dấu nháy và ký tự đặc biệt phải được URL-encode. Dùng --data-urlencode trong curl:

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode 'q=SELECT mean("usage_user") FROM "cpu" WHERE time > now() - 1h'
~~~

Không ghép query dài vào URL bằng cách tự thay khoảng trắng thành dấu cộng nếu câu truy vấn còn chứa +, &, # hoặc ký tự đặc biệt. POST với body phù hợp thường dễ đọc và ít lỗi encode hơn.

## 4. Những tính năng không được hỗ trợ hoặc khác nhau theo phiên bản

Một câu lệnh hợp lệ theo ngữ pháp InfluxQL hoặc Flux không có nghĩa mọi máy chủ đều hỗ trợ tính năng đó. Kiểm tra đúng tài liệu của phiên bản và sản phẩm đích.

### 4.1. InfluxQL compatibility API trong InfluxDB 2.x

InfluxDB OSS 2.x chỉ hỗ trợ một tập InfluxQL qua /query. Các nhóm quan trọng:

| Statement/feature | Trạng thái trong compatibility API 2.x | Hướng xử lý |
|---|---|---|
| SELECT | Được hỗ trợ ở chế độ chỉ đọc | Dùng để truy vấn bucket có DBRP mapping |
| SHOW DATABASES, SHOW SERIES, SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW FIELD KEYS | Được hỗ trợ theo danh sách tài liệu | Kiểm tra tập lệnh cụ thể trên minor version đích |
| EXPLAIN ANALYZE | Được hỗ trợ | Dùng để phân tích truy vấn InfluxQL |
| DELETE, DROP MEASUREMENT | Có hỗ trợ nhưng xóa dữ liệu | Chỉ chạy khi đã xác minh predicate và quyền |
| SELECT INTO | Không hỗ trợ | Chuyển sang Flux to() hoặc task |
| CREATE, ALTER, GRANT, REVOKE, KILL | Không hỗ trợ | Dùng API/CLI quản trị của InfluxDB 2.x |
| DROP | Hỗ trợ hạn chế | Xác định đúng đối tượng và API quản trị |
| SHOW SERIES CARDINALITY | Không hỗ trợ | Dùng truy vấn cardinality/schema được hỗ trợ |

Đừng dùng /query để tạo database, retention policy hoặc cấp quyền như trên InfluxDB 1.x. Trong InfluxDB 2.x, quản lý organization, bucket, retention và authorization bằng API/CLI của 2.x. DBRP chỉ tạo lớp tương thích cho truy vấn InfluxQL.

### 4.2. Flux trong InfluxDB 1.x và 2.x

- InfluxDB 1.8+ có Flux nhưng phải bật flux-enabled; các bản 1.x cũ hơn không có đường Flux này.
- InfluxDB 2.x dùng Flux làm ngôn ngữ truy vấn chính và hỗ trợ qua /api/v2/query.
- Flux query thường bắt đầu bằng from(bucket: ...), range() và các phép biến đổi bằng pipe |>.
- Flux không chạy trên endpoint InfluxQL /query.

Khi một package hoặc hàm Flux không tồn tại, kiểm tra phiên bản Flux được nhúng trong server. Có thể truy vấn phiên bản Flux từ InfluxDB 2.x:

~~~flux
import "array"
import "runtime"

array.from(rows: [{version: runtime.version()}])
~~~

Không suy ra hàm Flux có sẵn chỉ từ phiên bản Telegraf hoặc phiên bản CLI. Runtime Flux trong máy chủ mới là môi trường thực thi truy vấn.

### 4.3. InfluxDB 3 Core: giới hạn InfluxQL và thời gian truy vấn

InfluxDB 3 Core hỗ trợ SQL và InfluxQL, nhưng InfluxQL đang được tái triển khai cho storage engine v3. Một số tính năng chưa được hoàn thiện:

- SLIMIT và SOFFSET hiện chưa được hỗ trợ trong InfluxDB 3 Core.
- Nhiều metaquery như SHOW DATABASES, SHOW RETENTION POLICIES, SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW TAG VALUES và các truy vấn cardinality được liệt kê là chưa hỗ trợ trong bảng feature support hiện hành.
- Một số hàm InfluxQL đang trong quá trình triển khai; kiểm tra bảng hỗ trợ hàm trước khi chuyển query.
- InfluxDB 3 Core giới hạn query time range khoảng 72 giờ cho cả dữ liệu gần và dữ liệu lịch sử theo mặc định cấu hình query-file-limit. Đây là giới hạn riêng của Core; không áp dụng máy móc cho mọi sản phẩm InfluxDB 3.
- Flux không được hỗ trợ trong InfluxDB 3; cần viết lại bằng SQL hoặc InfluxQL.

Nếu một truy vấn chạy trên InfluxDB 2.x nhưng báo lỗi SLIMIT, SOFFSET hoặc metaquery trên Core, đây có thể là giới hạn tính năng chứ không phải lỗi cú pháp. Nếu truy vấn lịch sử dài hơn khoảng 72 giờ thất bại trên Core, chia thành các khoảng nhỏ hơn và kiểm tra cấu hình query-file-limit cùng tài liệu của phiên bản.

### 4.4. SQL trong InfluxDB 3

SQL của InfluxDB 3 dựa trên Apache Arrow DataFusion. SQL cho phép các phép toán quan hệ như join, union, window function và các cú pháp SQL tiêu chuẩn được triển khai trong DataFusion. Nó không đồng nhất với InfluxQL dù cả hai có thể bắt đầu bằng SELECT.

Một số khác biệt dễ gây lỗi:

- Dùng SHOW TABLES và SHOW COLUMNS IN table để khám phá schema SQL thay vì giả định mọi metaquery InfluxQL đều có.
- Dùng INTERVAL '1 day' cho khoảng thời gian trong biểu thức SQL, thay vì cú pháp duration InfluxQL 1d.
- Dùng dấu nháy kép cho identifier cần phân biệt hoa/thường; dùng dấu nháy đơn cho string literal.
- Cột thời gian có tên time; tên measurement thường được dùng như table trong FROM.
- Cú pháp hàm, cast và window cần theo SQL reference của InfluxDB 3, không lấy Flux function hoặc InfluxQL function rồi đổi dấu ngoặc.

Ví dụ khám phá schema:

~~~sql
SHOW TABLES;
SHOW COLUMNS IN sensor;
~~~

Ví dụ đọc dữ liệu:

~~~sql
SELECT time, device, temperature
FROM sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
~~~

## 5. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
| found FROM, unexpected pipe operator hoặc lỗi gần from | Flux gửi vào endpoint InfluxQL | Xem request path; đổi sang /api/v2/query nếu máy chủ hỗ trợ Flux |
| Lỗi ở SELECT hoặc FROM khi gọi /api/v2/query | InfluxQL/SQL gửi vào endpoint Flux | Đổi query sang Flux hoặc dùng đúng endpoint InfluxQL/SQL |
| 404 page not found | Dùng sai API path hoặc port của thế hệ khác | Kiểm tra version, base URL và route |
| Flux query báo endpoint không tồn tại trên 1.x | Bản cũ hơn 1.8 hoặc Flux chưa bật | Kiểm tra phiên bản và flux-enabled |
| Flux query báo không hỗ trợ trên 3.x | Flux không được hỗ trợ chính thức trong InfluxDB 3 | Chuyển sang SQL hoặc InfluxQL |
| InfluxQL báo không tìm thấy database/bucket trên 2.x | Thiếu/sai DBRP mapping hoặc db/rp không khớp | Liệt kê mapping và đối chiếu bucket ID |
| InfluxQL báo SELECT INTO không hỗ trợ trên 2.x | Compatibility API chỉ đọc | Chuyển ghi kết quả sang Flux to() hoặc task |
| SHOW MEASUREMENTS hoặc SHOW TAG KEYS thất bại trên 3 Core | Metaquery chưa được hỗ trợ | Dùng SHOW TABLES/SHOW COLUMNS trong SQL hoặc cách khám phá schema được hỗ trợ |
| SLIMIT/SOFFSET thất bại trên 3 Core | Tính năng InfluxQL chưa triển khai | Viết lại bằng SQL LIMIT/lọc phù hợp hoặc bỏ yêu cầu giới hạn series |
| Query dài ngày lỗi trên 3 Core | Vượt giới hạn query-file/time range của Core | Chia time range; kiểm tra query-file-limit |
| HTTP 401 | Token hoặc scheme xác thực không khớp API | Kiểm tra Token/Bearer/Basic theo đúng endpoint và quyền |
| HTTP 200 nhưng kết quả rỗng | Sai time range, DBRP, bucket, measurement, tag filter hoặc response có error trong body | Kiểm tra results, error, timestamp và query tối giản |
| Trả JSON trong khi client chờ CSV | Thiếu hoặc sai Accept header | Dùng Accept: application/csv cho Flux API v2 hoặc format phù hợp API v3 |

### 5.1. Chẩn đoán theo trình tự

1. Ghi phiên bản chính xác của InfluxDB, CLI và client library.
2. Xác định sản phẩm: OSS 1.x, OSS 2.x, 3 Core, 3 Enterprise hay Cloud.
3. Ghi nguyên endpoint, method, headers, query parameters và body; che token.
4. Nhận diện ngôn ngữ bằng cú pháp truy vấn.
5. Đối chiếu endpoint với ngôn ngữ trong ma trận ở mục 2.
6. Xác minh tài nguyên định tuyến: org/orgID, bucket, DBRP hoặc database.
7. Chạy một truy vấn tối giản chỉ lấy một measurement/table, một field và một khoảng thời gian ngắn.
8. Kiểm tra tính năng cụ thể trong bảng supported/unsupported của đúng phiên bản.
9. Đọc HTTP status và response body; với InfluxQL, kiểm tra cả error trong JSON result.
10. Chỉ sau khi xác định lớp sai mới đổi endpoint, header hoặc viết lại query.

## 6. Cách chuyển đổi truy vấn khi ngôn ngữ không được hỗ trợ

Không có bộ chuyển đổi tự động bảo đảm tương đương ngữ nghĩa giữa mọi câu InfluxQL, Flux và SQL. Chuyển đổi phải giữ đúng khoảng thời gian, group key, cách xử lý null, kiểu dữ liệu và thứ tự kết quả.

### 6.1. Từ InfluxQL sang Flux trong InfluxDB 2.x

InfluxQL:

~~~sql
SELECT mean("temperature")
FROM "sensors"."autogen"."environment"
WHERE time > now() - 1h
  AND "site" = 'factory-a'
GROUP BY time(5m), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> group(columns: ["device"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Trong ví dụ này, bucket sensors phải là bucket đã được định tuyến bởi DBRP sensors.autogen nếu cần đối chiếu với query cũ. Kiểm tra lại cách căn cửa sổ và xử lý khoảng trống; aggregateWindow() không mặc định tương đương mọi biến thể fill() của InfluxQL.

### 6.2. Từ Flux sang SQL trong InfluxDB 3

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> aggregateWindow(every: 5m, fn: mean)
~~~

SQL minh họa:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS window,
    site,
    AVG(temperature) AS mean_temperature
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'factory-a'
GROUP BY window, site
ORDER BY window;
~~~

Đối chiếu kết quả theo từng window, tag và timestamp. Hàm date_bin() cùng biểu thức cửa sổ cần xác nhận với phiên bản SQL/DataFusion của máy chủ. Nếu cần cùng kết quả như Flux aggregateWindow, phải xác định timezone, offset, biên cửa sổ và cách xử lý cửa sổ rỗng trước khi chấp nhận bản chuyển đổi.

### 6.3. Thay thế tính năng quản trị hoặc ghi không được hỗ trợ

Một số truy vấn InfluxQL trong 1.x vừa đọc dữ liệu vừa quản lý database, retention policy hoặc quyền. Trong 2.x, các việc này chuyển sang tài nguyên organization, bucket, token và DBRP qua CLI/API quản trị. SELECT INTO dùng để ghi kết quả truy vấn cần được chuyển sang pipeline Flux có to() hoặc task phù hợp. Không cố gửi lệnh quản trị đến compatibility /query.

Trong 3.x, quản lý database/table và truy vấn dùng API v3 tương ứng. Không mặc định DBRP mapping hay khái niệm bucket của 2.x vẫn là cách định tuyến dữ liệu trong API v3 Core.

## 7. Kiểm tra CLI và client library

CLI cũ có thể kết nối đúng host nhưng gọi sai API hoặc gửi sai ngôn ngữ.

| CLI | Mục đích | Ví dụ |
|---|---|---|
| influx của 1.x | Shell InfluxQL | influx rồi chạy SELECT ... |
| influx của 1.x với Flux | Flux REPL trên 1.8+ đã bật Flux | influx -type=flux -path-prefix=/api/v2/query |
| influx của 2.x | Flux query và quản lý 2.x | influx query 'from(bucket: ...)' |
| influx v1 shell của CLI 2.x | InfluxQL qua compatibility API | influx v1 shell |
| influxdb3 | Query SQL hoặc InfluxQL trên 3.x | influxdb3 query --database sensors --language influxql 'SELECT ...' |

Khi dùng client library:

- Xác minh client có hỗ trợ đúng API và phiên bản máy chủ.
- Xác minh client đang tạo Flux, InfluxQL hay SQL; không chỉ nhìn tên hàm query().
- Kiểm tra base URL, port, organization/database, bucket/DBRP và auth scheme.
- Kiểm tra client có tự thêm /api/v2/query hoặc /query vào base URL hay không.
- Nếu client cũ chỉ hỗ trợ InfluxDB 1.x, dùng compatibility API khi sản phẩm đích hỗ trợ; không giả định mọi statement cũ đều được hỗ trợ.
- Với InfluxDB 3, cân nhắc client v3 hoặc Flight SQL khi cần API/định dạng Arrow và khả năng phù hợp.

## 8. Quy trình kiểm chứng sau khi sửa

Một bản sửa chỉ hoàn tất khi request chạy đúng endpoint, ngôn ngữ được hỗ trợ và kết quả tương đương với yêu cầu nghiệp vụ.

### 8.1. Bộ kiểm thử tối thiểu

| Kiểm thử | Điều cần xác nhận |
|---|---|
| Endpoint | Đúng host, port, path và method |
| Content type | Body là Flux/JSON đúng định dạng mà endpoint yêu cầu |
| Authentication | Token hợp lệ, scheme đúng và có quyền đọc tài nguyên |
| Routing | org, bucket, DBRP hoặc database trỏ đúng dữ liệu |
| Syntax | Parser chấp nhận câu truy vấn theo đúng ngôn ngữ |
| Feature support | Hàm, statement, metaquery và clause được phiên bản đích hỗ trợ |
| Time range | Start/stop, timezone và precision giống yêu cầu |
| Result shape | Cột, group, null, sort và limit phù hợp ứng dụng |
| Regression | Dashboard, alert và query liên quan vẫn chạy |

### 8.2. So sánh kết quả trước và sau chuyển đổi

Chọn một khoảng thời gian ngắn có dữ liệu đã biết và lưu kết quả tham chiếu:

- Số điểm hoặc số hàng trả về.
- Timestamp đầu/cuối và một số timestamp mẫu.
- Measurement/table, tag và field được trả về.
- Giá trị min, max, mean hoặc tổng hợp liên quan.
- Group key và cách xử lý khoảng trống.
- Thứ tự sort, limit và kiểu dữ liệu.

Không so sánh hai truy vấn chạy ở hai khoảng thời gian khác nhau hoặc trên hai bucket/database khác nhau. Khi dữ liệu đang tiếp tục ghi, dùng một khoảng đã đóng hoặc một watermark cố định để kết quả không thay đổi giữa hai lần chạy.

### 8.3. Ghi nhận lý do tính năng không hỗ trợ

Nếu phải thay đổi thiết kế vì feature không có trên phiên bản đích, lưu lại:

1. Statement hoặc function cũ.
2. Phiên bản và endpoint cũ.
3. Thông báo lỗi và tài liệu xác nhận giới hạn.
4. Cách thay thế được chọn.
5. Chênh lệch ngữ nghĩa đã được kiểm thử.
6. Các dashboard, alert hoặc ứng dụng bị ảnh hưởng.

Thông tin này giúp tránh việc người khác khôi phục lại câu truy vấn cũ trong lần deploy sau.

## 9. Ví dụ xử lý sự cố hoàn chỉnh

### Triệu chứng

Một dashboard cũ gửi truy vấn Flux đến InfluxDB 3 Core. Request trả lỗi parser gần từ khóa from.

### Thu thập bằng chứng

Ghi lại:

- Server: InfluxDB 3 Core, cổng mặc định 8181.
- Endpoint: /api/v2/query.
- Body: from(bucket: "sensors") |> range(start: -1h).
- HTTP response và log tương ứng.
- Dashboard mong đợi nhiệt độ theo thiết bị trong một giờ gần nhất.

### Xác định nguyên nhân

Endpoint và body vốn thuộc mô hình Flux của InfluxDB 2.x. InfluxDB 3 không hỗ trợ Flux; lỗi không thể sửa bằng cách đổi dấu ngoặc hoặc thêm header Content-Type.

### Sửa

Viết lại truy vấn bằng SQL hoặc InfluxQL. Với SQL, dùng database và table tương ứng:

~~~sql
SELECT time, device, temperature
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

Gửi đến /api/v3/query_sql với db=sensors và token đúng theo API v3.

### Xác minh

1. Kiểm tra HTTP response và định dạng dữ liệu trả về.
2. So sánh số điểm, timestamp và giá trị với truy vấn tham chiếu trên cùng khoảng thời gian.
3. Xác nhận dashboard đọc đúng cột và timezone.
4. Kiểm thử alert và các truy vấn khác dùng cùng datasource.
5. Ghi lại ngôn ngữ/API mới trong cấu hình dashboard và runbook.

Nếu ứng dụng cần giữ Flux, phải tiếp tục dùng một sản phẩm InfluxDB có hỗ trợ Flux phù hợp; InfluxDB 3 không phải backend Flux tương thích.

## 10. Checklist xử lý truy vấn sai ngôn ngữ hoặc API

### Trước khi sửa

- [ ] Xác định sản phẩm và phiên bản chính xác.
- [ ] Xác định ngôn ngữ từ nội dung truy vấn.
- [ ] Ghi endpoint, port, method, headers, query parameters và body.
- [ ] Che token và credential trước khi lưu log.
- [ ] Xác định query cần đọc, ghi hay thực hiện thao tác quản trị.

### Trong khi chẩn đoán

- [ ] Đối chiếu endpoint với ngôn ngữ và phiên bản.
- [ ] Kiểm tra Flux đã bật nếu dùng InfluxDB 1.8+.
- [ ] Kiểm tra DBRP nếu dùng InfluxQL trên InfluxDB 2.x.
- [ ] Kiểm tra organization/bucket trên Flux API 2.x.
- [ ] Kiểm tra database và API v3 trên InfluxDB 3.
- [ ] Kiểm tra supported/unsupported statements, functions và metaqueries.
- [ ] Đọc cả HTTP status lẫn response body.
- [ ] Tạo query tối giản để loại trừ lỗi ở dashboard/client.

### Sau khi sửa

- [ ] Request đi đúng endpoint và đúng method.
- [ ] Header và authentication đúng với API.
- [ ] Query syntax được parser chấp nhận.
- [ ] Tính năng dùng trong query được phiên bản hỗ trợ.
- [ ] Kết quả đúng về time range, tag, field, group và giá trị.
- [ ] Dashboard, alert và client library liên quan đã được kiểm thử.
- [ ] Cấu hình và tài liệu vận hành đã ghi lại ngôn ngữ/API chính xác.

## Tài liệu tham khảo

- [Query data with InfluxQL — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mapping, /query compatibility API và danh sách statement được/không được hỗ trợ.
- [InfluxDB 1.x compatibility API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — endpoint tương thích /query, /write và các giới hạn InfluxQL.
- [Query data with Flux — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — cú pháp Flux và các mẫu truy vấn.
- [Query API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api/query/) — method, headers, body và response của Flux API.
- [Enable Flux — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux có từ 1.8+ và phải bật flux-enabled.
- [Execute Flux queries — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/flux/guides/execute-queries/) — endpoint /api/v2/query và headers của Flux trên 1.x.
- [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — khác biệt giữa các sản phẩm InfluxDB 3 và ngôn ngữ truy vấn được hỗ trợ.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, Flux không hỗ trợ, CLI và giới hạn query time range của Core.
- [InfluxDB 3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — /api/v3/query_sql, /api/v3/query_influxql, tham số và định dạng kết quả.
- [InfluxDB v1 HTTP query API in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — endpoint /query, InfluxQL và xác thực tương thích.
- [InfluxQL feature support — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — trạng thái hỗ trợ SLIMIT, SOFFSET, metaqueries và hàm.
- [SQL reference — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/sql/) — cú pháp SQL, identifier, quoting và literal.
- [SQL query guide — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — truy vấn bảng, schema và tổng hợp bằng SQL.

> Khả năng hỗ trợ phụ thuộc sản phẩm, phiên bản nhỏ, cấu hình và endpoint. Bảng tính năng InfluxQL của InfluxDB 3 Core được cập nhật theo tiến độ triển khai; hãy kiểm tra tài liệu hiện hành của đúng sản phẩm trước khi quyết định giữ hoặc chuyển một truy vấn.
