# Cấu trúc URL, thông tin xác thực và tài nguyên đích theo phiên bản

> **Chương:** HTTP API  
> **Phạm vi:** Hiểu cấu trúc URL, HTTP method, headers, xác thực và cách chỉ định nơi lưu/truy vấn dữ liệu qua HTTP API của InfluxDB 1.x, 2.x và 3.x. Trọng tâm là xác định request đang gọi API nào, bằng quyền nào và nhắm vào tài nguyên nào; cú pháp Line Protocol, thiết kế schema và truy vấn chuyên sâu thuộc các bài riêng.
>
> **Kết quả cần đạt:** Đọc được một URL InfluxDB, xác định host/endpoint/query parameters, chọn đúng authentication scheme, xác định database + retention policy hoặc organization + bucket hoặc database, và tránh nhầm API compatibility giữa các thế hệ.

## 1. Một HTTP request InfluxDB gồm những phần nào?

Một request cơ bản có cấu trúc:

~~~text
<METHOD> <BASE_URL>/<ENDPOINT>?<QUERY_PARAMETERS>
<HTTP_HEADERS>

<REQUEST_BODY>
~~~

Ví dụ ghi dữ liệu vào InfluxDB 2.x:

~~~http
POST https://influx.example.net/api/v2/write?org=factory&bucket=sensors_raw&precision=ns
Authorization: Token <API_TOKEN>
Content-Type: text/plain; charset=utf-8

sensor,device_id=s01 temperature_c=24.5 1704067200000000000
~~~

Có thể tách thành năm thành phần:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Scheme | https | Chọn HTTP hoặc HTTPS; production nên dùng HTTPS |
| Host và port | influx.example.net | Xác định instance, cluster hoặc region |
| Endpoint path | /api/v2/write | Chọn API và thao tác |
| Query parameters | org=factory&bucket=sensors_raw&precision=ns | Chỉ định tài nguyên và tùy chọn request |
| Headers + body | Authorization, Content-Type, Line Protocol | Xác thực, khai báo định dạng và mang dữ liệu |

**Endpoint path và query parameters phải khớp phiên bản API.** Ví dụ /api/v2/write là endpoint theo giao diện API v2; điều đó không tự chứng minh server đang chạy InfluxDB 2.x, vì một số sản phẩm 3.x có endpoint tương thích v2.

### 1.1. Base URL thay đổi theo sản phẩm

| Sản phẩm | Base URL minh họa | Ghi chú |
| --- | --- | --- |
| InfluxDB 1.x OSS | http://localhost:8086 | Port HTTP mặc định thường là 8086 |
| InfluxDB 2.x OSS | http://localhost:8086 | Cùng port mặc định, nhưng path API khác |
| InfluxDB 3 Core | http://localhost:8181 | Port mặc định của Core thường là 8181 |
| InfluxDB Cloud Serverless | https://region-host | Host phụ thuộc region/organization |
| InfluxDB Cloud Dedicated | https://cluster-id.region-domain | Host được cấp riêng cho cluster |

Các host cloud ở bảng là dạng minh họa. Lấy URL thực từ trang quản trị hoặc tài liệu onboarding của đúng dịch vụ; không suy ra hostname cloud từ ví dụ của region khác.

### 1.2. Endpoint path cho biết nhóm API

| Path | Thế hệ/giao diện | Chức năng |
| --- | --- | --- |
| /write | v1-compatible | Ghi Line Protocol theo database |
| /query | v1-compatible | Truy vấn InfluxQL; một số sản phẩm dùng cho tương thích |
| /api/v2/write | v2-compatible | Ghi Line Protocol theo bucket |
| /api/v2/query | v2 | Truy vấn Flux ở InfluxDB 2.x |
| /api/v3/write_lp | native v3 | Ghi Line Protocol theo database |
| /api/v3/query_sql | native v3 | Truy vấn SQL |
| /api/v3/query_influxql | native v3 | Truy vấn InfluxQL |
| /health hoặc /ping | tùy phiên bản | Kiểm tra trạng thái dịch vụ |

**Không thay path theo suy đoán.** /api/v2/query có trên InfluxDB 2.x nhưng không phải endpoint query tương thích được hỗ trợ trên mọi dịch vụ InfluxDB 3. Một số dịch vụ 3.x hỗ trợ ghi qua /api/v2/write nhưng query qua /query hoặc Flight+gRPC.

---

## 2. Phân biệt HTTP method, query parameters, headers và body

### 2.1. HTTP method

| Method | Cách dùng thường gặp |
| --- | --- |
| GET | Đọc dữ liệu hoặc metadata; thích hợp cho query ngắn, chỉ đọc |
| POST | Ghi dữ liệu; gửi query/body dài; thực hiện một số lệnh quản trị |
| PATCH, PUT, DELETE | Quản lý resource qua các API quản trị hỗ trợ các method này; không dùng tùy tiện cho data write |

Ví dụ, InfluxDB 1.x cho phép GET /query với SELECT và SHOW chỉ đọc; các câu CREATE, ALTER, DROP, DELETE, GRANT, REVOKE hoặc SELECT ... INTO dùng POST. InfluxDB 2.x query Flux dùng POST /api/v2/query. InfluxDB 3 Core cho phép GET hoặc POST với native SQL query endpoint.

### 2.2. Query parameters

Query parameter nằm sau dấu ?, các cặp key/value nối bằng &:

~~~text
/api/v2/write?org=factory&bucket=sensors_raw&precision=ns
~~~

- org=factory: organization đích.
- bucket=sensors_raw: bucket đích.
- precision=ns: timestamp trong body là nanosecond.
- & phân cách tham số; không đặt thêm dấu ? cho từng tham số.

Các giá trị có ký tự đặc biệt, dấu cách hoặc câu query SQL/InfluxQL dài phải được **URL-encode**. Dùng curl --data-urlencode thay vì tự nối chuỗi:

~~~bash
curl --get "https://influx.example.net/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SELECT * FROM sensor WHERE site = 'hcm'"
~~~

Cách này giúp encode dấu cách, dấu nháy và ký tự query đúng quy tắc. Với query dài, ưu tiên POST/body nếu endpoint hỗ trợ để tránh giới hạn độ dài URL của proxy hoặc HTTP server.

### 2.3. Headers

Headers mô tả cách xác thực, định dạng body và định dạng kết quả:

| Header | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Authorization | Token ..., Bearer ..., Basic ... | Cung cấp thông tin xác thực |
| Content-Type | text/plain; charset=utf-8 | Định dạng body gửi lên |
| Accept | application/csv | Định dạng response mong muốn |
| Content-Encoding | gzip | Body đã nén nếu endpoint hỗ trợ |
| Accept-Encoding | gzip | Client chấp nhận response nén |

Đối với Line Protocol, body thường là văn bản UTF-8 và dùng Content-Type: text/plain; charset=utf-8. Đối với Flux query v2, Content-Type là application/vnd.flux; response thường dùng Accept: application/csv.

### 2.4. Body

Body có thể là:

- Line Protocol cho các endpoint ghi.
- Flux text cho /api/v2/query.
- JSON chứa câu SQL và database cho POST /api/v3/query_sql.
- Form URL-encoded cho một số request InfluxQL v1 POST.

Đừng gửi Line Protocol vào endpoint query hoặc gửi JSON object vào endpoint write nếu API đang chờ LP. HTTP 200/204 chỉ có ý nghĩa khi method, path, headers và body đều khớp hợp đồng API.

---

## 3. InfluxDB 1.x: Database và retention policy là đích của request

InfluxDB 1.x dùng InfluxQL HTTP API. Data write và query thường đi qua hai endpoint:

- POST /write
- GET hoặc POST /query

### 3.1. Ghi dữ liệu: /write

Cấu trúc:

~~~text
POST <BASE_URL>/write?db=<DATABASE>&rp=<RETENTION_POLICY>&precision=<PRECISION>
~~~

| Parameter | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| db | Có | Database nhận dữ liệu |
| rp | Không | Retention policy; nếu bỏ thì dùng RP mặc định của database |
| precision | Không | Đơn vị timestamp trong body; mặc định nanoseconds |
| u, p | Khi dùng query-string authentication | Username/password; không khuyến nghị vì có thể lộ trong URL/log |

Ví dụ:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=factory&rp=raw_30d&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000'
~~~

Trong request này:

- factory là database.
- raw_30d là retention policy.
- sensor là measurement trong body.
- precision=ns áp dụng cho timestamp cuối dòng.
- --data-binary giữ nguyên newline khi gửi batch nhiều dòng.

Nếu không chỉ định rp, InfluxDB ghi vào **RP mặc định**. Vì vậy hai request có cùng body nhưng khác rp có thể ghi vào hai vùng lưu trữ độc lập. Không coi rp là tên measurement.

### 3.2. Query dữ liệu: /query

Cấu trúc:

~~~text
GET <BASE_URL>/query?db=<DATABASE>&q=<INFLUXQL>
~~~

Ví dụ đọc:

~~~bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SELECT temperature_c FROM raw_30d.sensor WHERE time >= now() - 1h"
~~~

- db xác định database.
- q chứa câu InfluxQL.
- RP có thể được chỉ rõ trong tên measurement theo dạng rp.measurement, như raw_30d.sensor.
- GET phù hợp với query chỉ đọc SELECT (không có INTO) và SHOW.
- Các lệnh thay đổi như CREATE, ALTER, DROP, DELETE, GRANT, REVOKE hoặc SELECT ... INTO cần POST theo tài liệu API.

Ví dụ POST cho một lệnh quản trị:

~~~bash
curl --request POST "http://localhost:8086/query" \
  --data-urlencode "q=CREATE DATABASE factory_lab"
~~~

db trong URL query API có thể không cần cho một số lệnh quản trị toàn server, nhưng với query dữ liệu nên chỉ rõ database để tránh phụ thuộc trạng thái client.

### 3.3. Xác thực trên InfluxDB 1.x

Ở InfluxDB 1.x, authentication có thể **tắt mặc định**. Khi tắt, server không kiểm tra credential gửi kèm. Khi bật, request HTTP cần thông tin xác thực hợp lệ.

**HTTP Basic authentication:**

~~~bash
curl --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --get "https://influx.example.net/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

**Query-string authentication (không khuyến nghị production):**

~~~text
/query?u=USERNAME&p=PASSWORD&db=factory&q=SHOW+MEASUREMENTS
~~~

Thông tin trong URL có thể xuất hiện trong access log, proxy log, browser history và telemetry. Dùng Basic qua HTTPS hoặc cơ chế token phù hợp thay vì nhúng password vào query string.

InfluxDB 1.8+ có một số endpoint tương thích v2; header Authorization: Token trên các endpoint tương thích đó có định dạng riêng. Không áp dụng cú pháp token v2 cho mọi endpoint v1.

### 3.4. Response và cách đọc lỗi

Write thành công thường trả 204 No Content. Query thành công thường trả JSON với results, series, columns và values. Tuy nhiên, cần kiểm tra cả phần error trong response JSON; không kết luận chỉ từ HTTP status nếu body có lỗi thực thi statement.

---

## 4. InfluxDB 2.x: Organization và bucket là đích của request

InfluxDB 2.x dùng organization và bucket. API có prefix /api/v2.

### 4.1. Ghi dữ liệu: /api/v2/write

Cấu trúc:

~~~text
POST <BASE_URL>/api/v2/write?org=<ORG>&bucket=<BUCKET>&precision=<PRECISION>
~~~

| Parameter | Ý nghĩa |
| --- | --- |
| org | Organization name hoặc ID |
| bucket | Bucket name hoặc ID |
| precision | Đơn vị timestamp trong Line Protocol; mặc định nanoseconds |

Ví dụ:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000'
~~~

Khác biệt với v1:

- org và bucket xác định nơi ghi.
- Không dùng db và rp như endpoint v1 native.
- Retention được cấu hình trên bucket.
- Token phải có quyền write với bucket đích.
- Bucket name cần được phân giải trong organization phù hợp; dùng ID khi muốn định danh ổn định qua thay đổi tên.

Nếu request dùng bucket ID, organization có thể không cần theo cùng cách như bucket name tùy endpoint/API contract. Để tránh mơ hồ, ví dụ trong bài dùng cả org và bucket name.

### 4.2. Query Flux: /api/v2/query

InfluxDB 2.x OSS dùng Flux qua POST:

~~~text
POST <BASE_URL>/api/v2/query?org=<ORG>
~~~

Ví dụ:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/query?org=factory" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data 'from(bucket: "sensors_raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor")'
~~~

- org xác định organization cho query context.
- Bucket được chỉ định trong Flux bằng from(bucket: "sensors_raw").
- Content-Type: application/vnd.flux báo body là Flux.
- Accept: application/csv yêu cầu response dạng annotated CSV.
- Token phải có quyền read trên bucket được truy vấn.

### 4.3. Token và phạm vi quyền

InfluxDB 2.x sử dụng API token:

~~~http
Authorization: Token <API_TOKEN>
~~~

Token có thể được giới hạn quyền đọc/ghi theo bucket. Nên tạo token theo ứng dụng:

| Client | Quyền tối thiểu thường cần |
| --- | --- |
| Telegraf collector | Write vào bucket metrics tương ứng |
| Dashboard | Read các bucket được truy vấn |
| ETL/backfill | Read nguồn và write đích |
| Quản trị | Quyền quản lý resource cần thiết, tách khỏi token ứng dụng |

Không dùng token admin toàn quyền cho collector chỉ cần ghi một bucket. Token phải được giữ trong secret store/biến môi trường, không commit vào repository.

### 4.4. API tương thích v1 trên InfluxDB 2.x

InfluxDB 2.x hỗ trợ một số endpoint tương thích v1 như /write và /query. Khi dùng chúng, ứng dụng gửi db và rp theo mô hình v1; cặp **database + retention policy** được ánh xạ qua **DBRP mapping** tới bucket thực.

~~~text
InfluxDB 1.x client
  db=factory
  rp=autogen
       |
       v
v1-compatible /write hoặc /query
       |
       v
DBRP mapping: factory.autogen -> bucket sensors_raw
       |
       v
InfluxDB 2.x bucket
~~~

Điều này hữu ích khi di chuyển ứng dụng cũ, nhưng với workload mới nên dùng API v2 và org + bucket. Không giả định db=factory tự động là tên bucket factory; mapping có thể trỏ đến một bucket khác.

---

## 5. InfluxDB 3 Core: Native API nhắm vào database

InfluxDB 3 Core có native HTTP API riêng. Đích dữ liệu là **database**; measurement trong Line Protocol tương ứng table. Native API không dùng organization + bucket hay retention policy theo mô hình v2/v1.

### 5.1. Ghi Line Protocol: /api/v3/write_lp

Cấu trúc:

~~~text
POST <BASE_URL>/api/v3/write_lp?db=<DATABASE>&precision=<PRECISION>
~~~

Ví dụ:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

Các parameter quan trọng:

| Parameter | Ý nghĩa |
| --- | --- |
| db | Database đích; bắt buộc |
| precision | auto, nanosecond, microsecond, millisecond hoặc second |
| accept_partial | Cho phép ghi các dòng hợp lệ khi batch có dòng lỗi; mặc định native API Core là true |
| no_sync | Điều khiển thời điểm xác nhận write; mặc định false, chờ WAL persistence hoàn tất trước khi xác nhận |

Với precision=auto, Core suy đoán đơn vị timestamp theo độ lớn con số. Đây là tiện ích; pipeline production nên chọn precision tường minh để tránh timestamp bị hiểu sai. Giữ no_sync=false nếu yêu cầu xác nhận sau khi WAL đã được persist; chỉ thay đổi khi hiểu rõ đánh đổi về thời điểm acknowledgement.

### 5.2. Truy vấn SQL: /api/v3/query_sql

Native query SQL hỗ trợ GET và POST:

**GET với query parameters:**

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM sensor LIMIT 10" \
  --data-urlencode "format=jsonl"
~~~

**POST với JSON body:**

~~~bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"sensors","q":"SELECT * FROM sensor LIMIT 10","format":"jsonl"}'
~~~

- db xác định database.
- q chứa SQL.
- format chọn dạng response như json, jsonl, csv, pretty hoặc parquet.
- jsonl hữu ích khi muốn streaming kết quả lớn.

InfluxDB 3 Core cũng có native endpoint /api/v3/query_influxql cho workload InfluxQL. Không dùng /api/v2/query để gửi Flux tới Core như cách làm trên InfluxDB 2.x.

### 5.3. Xác thực native và compatibility

Với native API Core, dùng:

~~~http
Authorization: Bearer <DATABASE_TOKEN>
~~~

Bearer authentication hoạt động với các endpoint Core. Token scheme Authorization: Token ... được hỗ trợ cho các endpoint tương thích v1/v2; không mặc nhiên dùng Token cho mọi endpoint native.

### 5.4. Endpoint tương thích trên Core

Core cung cấp các endpoint tương thích để hỗ trợ workload cũ:

| Endpoint | Kiểu API | Tài nguyên đích |
| --- | --- | --- |
| /write | v1-compatible | db là database |
| /query | v1-compatible | db là database; query InfluxQL |
| /api/v2/write | v2-compatible | bucket được dùng như tên database trong compatibility API |
| /api/v3/write_lp | native v3 | db là database |

Compatibility giúp di chuyển client cũ, nhưng không biến Core thành một server TSM 1.x/2.x. Một số ngữ nghĩa dữ liệu, authentication và API response khác nhau; khi xây workload mới, ưu tiên native v3 API và client tương ứng.

---

## 6. Các dịch vụ InfluxDB 3 Cloud không có cùng bề mặt API

Tên InfluxDB 3 bao gồm nhiều sản phẩm. Không thể lấy URL/headers của Core rồi thay host bằng cloud host và giả định mọi thứ hoạt động giống nhau.

### 6.1. Cloud Serverless

Cloud Serverless hỗ trợ một **tập con API tương thích**, trong đó:

- /api/v2/write là endpoint tương thích v2 để ghi Line Protocol; bucket xác định bucket đích.
- /write là endpoint tương thích v1; db/rp dùng theo cơ chế tương thích và DBRP mapping.
- API token được dùng để xác thực; v2 write dùng header Authorization: Token ...
- /api/v2/query không phải endpoint query được hỗ trợ cho workload Serverless; query có thể dùng v1-compatible /query với InfluxQL hoặc Flight+gRPC cho SQL/InfluxQL.
- Không dùng API Cloud TSM cũ chỉ vì thấy endpoint có thể phản hồi; phải chọn API được tài liệu Serverless hỗ trợ.

Ví dụ ghi v2-compatible:

~~~bash
curl --request POST \
  "https://<serverless-region-host>/api/v2/write?bucket=sensors_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_API_TOKEN" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

Với Serverless, org có thể bị bỏ qua trong endpoint v2 write; token xác định organization gắn với request. Theo tài liệu endpoint, org nếu gửi phải là chuỗi không rỗng nhưng không dùng để chọn tổ chức đích. Đừng áp dụng máy móc quy tắc org + bucket của OSS 2.x vào dịch vụ này.

### 6.2. Cloud Dedicated

Cloud Dedicated tách **Data API** và **Management API**:

| API | Mục đích | Credential |
| --- | --- | --- |
| Data API | Ghi/query dữ liệu trong database | Database token |
| Management API | Quản lý database, token, table và cluster resource | Management token theo cơ chế dịch vụ |

Data API có các endpoint tương thích v1/v2. Ví dụ v2-compatible write dùng bucket=<DATABASE_NAME> và Authorization: Bearer <DATABASE_TOKEN>; query InfluxQL có thể dùng v1-compatible /query?db=.... Với SQL và kết quả Arrow, dùng Flight+gRPC theo hướng dẫn dịch vụ.

Không dùng database token để thực hiện thao tác quản trị cần management token. Ngược lại, không cấp management token rộng cho Telegraf chỉ cần ghi dữ liệu.

### 6.3. Cloud 3 và Clustered

Các sản phẩm Cloud 3/Clustered có API reference và host riêng. Trước khi tích hợp:

1. Xác định tên sản phẩm chính xác trong trang quản trị.
2. Lấy base URL/cluster URL từ onboarding.
3. Xác nhận endpoint Data API hỗ trợ.
4. Kiểm tra kiểu token và quyền của database.
5. Xác định query dùng HTTP API hay Flight+gRPC.
6. Đọc API spec của đúng edition và release.

Không suy ra mọi sản phẩm cloud dùng port, path /api/v3, hay loại token giống InfluxDB 3 Core local.

---

## 7. Ma trận chọn URL, credential và resource đích

Bảng này dùng để chọn nhanh khi thiết kế client:

| Phiên bản / sản phẩm | Write endpoint phổ biến | Target write | Authentication thường dùng | Query endpoint phổ biến |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x OSS | /write | db + rp (RP có thể mặc định) | Basic khi bật auth | /query + InfluxQL |
| InfluxDB 2.x OSS | /api/v2/write | org + bucket | Token | /api/v2/query + Flux |
| InfluxDB 2.x v1 compatibility | /write | db + rp qua DBRP mapping | Credential tương thích v1/v2 | /query + InfluxQL qua DBRP |
| InfluxDB 3 Core native | /api/v3/write_lp | db | Bearer | /api/v3/query_sql hoặc query_influxql |
| InfluxDB 3 Core compatibility | /write, /api/v2/write | db hoặc bucket-as-database theo endpoint | Token hoặc Bearer theo endpoint | /query InfluxQL |
| Cloud Serverless | /api/v2/write hoặc /write | Bucket hoặc DBRP compatibility | API token; v2 dùng Token | /query InfluxQL hoặc Flight+gRPC |
| Cloud Dedicated | /api/v2/write hoặc /write | Database qua bucket/db compatibility | Database token; Bearer hoặc Token theo endpoint | /query InfluxQL hoặc Flight+gRPC |

**Cách đọc:** Chọn dòng theo đúng sản phẩm đang chạy, không chỉ theo phiên bản API mà client mong muốn dùng. Một endpoint tương thích có thể giữ path cũ nhưng thay đổi cách ánh xạ resource hoặc credential.

---

## 8. Authentication: Chọn đúng scheme và giữ bí mật

### 8.1. Ba scheme thường gặp

| Scheme | Ví dụ header | Khi gặp |
| --- | --- | --- |
| Basic | Authorization: Basic <base64(user:password)> | InfluxDB 1.x khi bật auth; v1 compatibility ở một số sản phẩm 3.x |
| Token | Authorization: Token <API_TOKEN> | InfluxDB 2.x và một số endpoint compatibility |
| Bearer | Authorization: Bearer <DATABASE_TOKEN> | Native InfluxDB 3 API; một số API Cloud Dedicated/3 |

Basic chỉ mã hóa Base64, không bảo vệ credential khỏi bị đọc trên đường truyền. Luôn dùng HTTPS khi gửi credential qua mạng. Token và Bearer là scheme khác nhau; server kiểm tra scheme cùng token, nên đổi từ Token sang Bearer tùy tiện có thể dẫn tới 401.

### 8.2. Token cần quyền đúng trên đúng tài nguyên

Ví dụ quyền cần thiết:

| Công việc | Resource | Quyền |
| --- | --- | --- |
| Telegraf ghi metrics | Bucket/database cụ thể | Write |
| Dashboard đọc metrics | Bucket/database cụ thể | Read |
| ETL di chuyển dữ liệu | Nguồn và đích | Read nguồn + Write đích |
| Tạo database/bucket/token | Resource quản trị | Management/admin permission |

Token có thể hợp lệ nhưng vẫn nhận 403 nếu thiếu quyền trên bucket/database. Đừng xử lý 403 bằng cách cấp admin toàn quyền ngay lập tức; trước tiên kiểm tra token scope và target resource trong URL.

### 8.3. Tránh đưa credential vào URL

Không nên:

~~~text
https://influx.example.net/write?db=factory&u=admin&p=secret
~~~

URL có thể bị ghi vào proxy log, server access log, telemetry, shell history hoặc monitoring. Ưu tiên header Authorization hoặc cơ chế secret của client. Nếu API compatibility bắt buộc dùng query-string auth, chỉ dùng trong tình huống đã đánh giá rủi ro, HTTPS và kiểm soát log.

### 8.4. Dùng biến môi trường trong ví dụ curl

Linux/macOS:

~~~bash
export INFLUX_TOKEN="token-from-secret-store"
curl --header "Authorization: Token $INFLUX_TOKEN" ...
~~~

PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "token-from-secret-store"
curl.exe --header "Authorization: Token $env:INFLUX_TOKEN" ...
~~~

Không ghi token thật vào file bài học, repository hoặc log debug. Biến môi trường cần được cấp cho đúng process/service đang chạy client.

---

## 9. Content-Type, precision và response: Ba điểm hay bị nhầm

### 9.1. Content-Type phụ thuộc body

| Request body | Header gợi ý |
| --- | --- |
| Line Protocol | Content-Type: text/plain; charset=utf-8 |
| Flux text | Content-Type: application/vnd.flux |
| JSON query body v3 | Content-Type: application/json |
| Form URL-encoded | Content-Type: application/x-www-form-urlencoded nếu gửi form body |

Nếu dùng curl --data-binary @batch.lp, hãy khai báo body đúng định dạng LP. Không gửi JSON wrapper chứa LP string nếu endpoint mong đợi text/plain.

### 9.2. precision khi ghi khác epoch khi đọc

- precision ở write endpoint nói timestamp trong **request body** được hiểu theo đơn vị nào.
- epoch ở query endpoint v1 nói timestamp trong **response** được trả về theo đơn vị nào.
- Chúng không thay thế lẫn nhau.

Ví dụ ghi giây:

~~~text
/write?db=factory&precision=s
~~~

Ví dụ đọc timestamp response dạng milliseconds:

~~~text
/query?db=factory&epoch=ms&q=SELECT+*+FROM+sensor
~~~

Nếu gửi 1704067200 nhưng server hiểu là nanoseconds, điểm sẽ nằm gần năm 1970 thay vì năm 2024. Luôn xác nhận precision theo endpoint và không dựa vào số chữ số để đoán đơn vị trong pipeline production.

### 9.3. HTTP status không thay thế việc đọc response body

| Status thường gặp | Ý nghĩa khái quát | Việc cần làm |
| --- | --- | --- |
| 200 OK | Query/request đã được xử lý ở mức HTTP | Kiểm tra JSON results và trường error |
| 204 No Content | Write thành công trên các endpoint có hợp đồng này | Ghi nhận batch đã được xác nhận |
| 400 Bad Request | Sai parameter, query hoặc Line Protocol | Đọc body, xác định dòng/parameter lỗi |
| 401 Unauthorized | Credential thiếu/sai/không hợp lệ | Kiểm tra scheme, token, TLS/proxy |
| 403 Forbidden | Token không có quyền với resource | Kiểm tra quyền read/write/admin |
| 404 Not Found | Sai endpoint hoặc resource đích không tồn tại | Kiểm tra base URL, path, database/bucket |
| 413 Payload Too Large | Request body quá lớn | Chia batch, kiểm tra proxy/server limits |
| 429 Too Many Requests | Rate/quota giới hạn ở dịch vụ có áp dụng | Giảm tốc độ, retry có backoff, xem quota |
| 5xx | Lỗi server hoặc thành phần trung gian | Ghi request ID/body, retry có kiểm soát |

Với query InfluxQL v1, một HTTP 200 vẫn có thể chứa results[].error do statement lỗi. Với endpoint write cho phép partial write, body có thể chỉ rõ những dòng bị từ chối. Đừng retry mù toàn bộ batch khi chưa biết phần nào đã được ghi.

---

## 10. Một quy trình xác định đúng URL trước khi tích hợp

Trước khi viết code client, trả lời lần lượt:

1. **Sản phẩm chính xác là gì?** InfluxDB 1.x OSS, 2.x OSS, 3 Core, Cloud Serverless hay Cloud Dedicated?
2. **Base URL lấy từ đâu?** Local port, reverse proxy hay host/region/cluster do dịch vụ cấp?
3. **Client cần thao tác nào?** Write, query, health check hay quản trị resource?
4. **Endpoint nào được sản phẩm hỗ trợ?** Native API hay v1/v2 compatibility?
5. **Resource đích là gì?** Database/RP, organization/bucket hay database 3.x?
6. **Credential nào được cấp?** Username/password, API token, database token hay management token?
7. **Scheme header chính xác là gì?** Basic, Token hay Bearer?
8. **Body và Content-Type là gì?** LP, Flux, JSON hay form?
9. **Timestamp precision và response format ra sao?**
10. **Cách xác nhận thành công?** HTTP status, response body và query đọc lại.

### 10.1. Ví dụ lựa chọn cho ba môi trường

**Môi trường A — InfluxDB 1.8 OSS hiện hữu**

- Base URL: http://localhost:8086 trong lab.
- Write: POST /write?db=factory&rp=raw_30d&precision=ns.
- Auth: Basic nếu server bật authentication.
- Query: GET /query?db=factory&q=... với InfluxQL.
- Nếu đang chuyển sang client v2, kiểm tra DBRP và endpoint tương thích; không giả định chỉ đổi token là xong.

**Môi trường B — InfluxDB 2.x OSS**

- Base URL: http://localhost:8086.
- Write: POST /api/v2/write?org=factory&bucket=sensors_raw&precision=ns.
- Auth: Authorization: Token ...
- Query: POST /api/v2/query?org=factory với Flux body.
- Token phải có quyền trên bucket.

**Môi trường C — InfluxDB 3 Core**

- Base URL: http://localhost:8181.
- Write: POST /api/v3/write_lp?db=sensors&precision=nanosecond.
- Auth: Authorization: Bearer ...
- Query SQL: GET/POST /api/v3/query_sql với db và q.
- Không gửi org hoặc rp theo mô hình v1/v2 vào native endpoint.

---

## 11. Lỗi thường gặp khi tích hợp HTTP API

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| 404 ngay cả khi token đúng | Host/path không thuộc sản phẩm hoặc sai prefix | Xác nhận base URL, version và API reference |
| 401 dù token còn hạn | Sai scheme Token/Bearer, token thuộc cluster khác | Kiểm tra header và nơi phát hành token |
| 403 khi ghi | Token không có quyền write database/bucket | Kiểm tra authorization scope |
| 404 database not found | db sai, DB chưa tạo hoặc dùng nhầm bucket làm db | Kiểm tra tài nguyên và API target |
| 400 missing bucket | Gửi v2 endpoint nhưng thiếu bucket | Bổ sung bucket đúng sản phẩm |
| Query v2 trả lỗi parser | Gửi InfluxQL vào endpoint Flux hoặc ngược lại | Kiểm tra path và Content-Type |
| Query không thấy dữ liệu | Sai database/RP, bucket, org hoặc DBRP mapping | Kiểm tra resource mapping và time range |
| Dữ liệu ở năm 1970 | precision ghi sai | Đối chiếu timestamp nguồn và đơn vị |
| Request dài thất bại qua proxy | URL query quá dài | Dùng POST/body khi API hỗ trợ |
| HTTP 200 nhưng không có series | Statement lỗi hoặc query hợp lệ nhưng không có dữ liệu | Đọc results, error, series và range |
| Batch trả lỗi partial | Một số dòng không hợp lệ hoặc schema conflict | Đọc response body; chỉ retry dòng lỗi |
| Serverless v2 query trả 404 | /api/v2/query không được hỗ trợ cho query data trên Serverless | Dùng /query InfluxQL hoặc Flight+gRPC |
| Cloud Dedicated API quản trị trả 401 | Dùng database token cho Management API | Dùng management token theo tài liệu dịch vụ |

### 11.1. Cây chẩn đoán ngắn

~~~mermaid
flowchart TD
    A["HTTP request thất bại"] --> B{"Đã tới đúng host/path?"}
    B -->|Không| C["Kiểm tra base URL, port, endpoint và product"]
    B -->|Có| D{"Status 401/403?"}
    D -->|Có| E["Kiểm tra auth scheme, token và scope"]
    D -->|Không| F{"Status 400?"}
    F -->|Có| G["Kiểm tra parameters, Content-Type, body, precision"]
    F -->|Không| H{"Query trả 200 nhưng rỗng/lỗi?"}
    H -->|Có| I["Đọc response body, db/org/bucket/DBRP và time range"]
    H -->|Không| J["Kiểm tra proxy, payload size, rate limit và server logs"]
~~~

---

## 12. Checklist trước khi đưa HTTP client vào production

### URL và resource

- [ ] Đã xác định đúng InfluxDB product, version, edition và API compatibility.
- [ ] Base URL lấy từ cấu hình thật; dùng HTTPS khi truyền dữ liệu qua mạng.
- [ ] Endpoint path đúng method và thao tác.
- [ ] Resource đích rõ: database/RP, org/bucket hoặc database 3.x.
- [ ] Không nhầm db với bucket, rp với measurement/table.
- [ ] Nếu dùng v1 compatibility trên 2.x/3.x, DBRP mapping đã được xác minh.

### Authentication

- [ ] Credential được cấp cho đúng instance/cluster.
- [ ] Scheme Basic/Token/Bearer khớp endpoint.
- [ ] Token có quyền tối thiểu trên resource cần thiết.
- [ ] Không nhúng password/token vào URL hoặc log.
- [ ] Secret được cấp cho đúng process và có quy trình rotate.
- [ ] Management token và database token được dùng đúng mục đích.

### HTTP request và response

- [ ] Method GET/POST phù hợp với endpoint.
- [ ] Query parameters được URL-encode.
- [ ] Content-Type và Accept phù hợp body/response.
- [ ] Timestamp precision được khai báo rõ.
- [ ] Batch có kích thước hợp lý và xử lý partial write.
- [ ] Client kiểm tra HTTP status và response body.
- [ ] Có timeout, retry/backoff phù hợp và không retry mù batch đã ghi một phần.
- [ ] Có log endpoint/resource/status nhưng không lộ credential.

**Nguyên tắc cuối:** Một request InfluxDB chỉ đúng khi **API path, HTTP method, credential scheme và resource target cùng thuộc một hợp đồng sản phẩm**. db của v1, org + bucket của v2 và db native của v3 có thể đại diện cho các mô hình lưu trữ khác nhau; endpoint tương thích chỉ giúp tái sử dụng một phần client, không làm mọi ngữ nghĩa trở nên giống nhau.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — HTTP API](https://docs.influxdata.com/influxdb/v1/api/) — danh mục endpoint và trạng thái server.
2. [InfluxDB 1.x — Write data](https://docs.influxdata.com/influxdb/v1/api/write/) — POST /write, db, rp, precision, response codes.
3. [InfluxDB 1.x — Query data](https://docs.influxdata.com/influxdb/v1/api/query/) — GET/POST /query, method theo loại statement.
4. [InfluxDB 1.x — Authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/) — Basic, query-string và Token compatibility authentication.
5. [InfluxDB OSS 2.x — API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — token, /api/v2/write, /api/v2/query, DBRP compatibility.
6. [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/query/) — headers, Flux body và annotated CSV.
7. [InfluxDB 3 Core — Write with v3 HTTP API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — /api/v3/write_lp, database, precision, partial write.
8. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — /api/v3/query_sql, GET/POST, JSON body và output format.
9. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer, Token, Basic và compatibility endpoints.
10. [InfluxDB 3 Cloud Serverless — API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/) — endpoint v1/v2 được hỗ trợ.
11. [InfluxDB 3 Cloud Serverless — v2 API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/) — /api/v2/write, token, bucket và giới hạn query/manage.
12. [InfluxDB 3 Cloud Dedicated — HTTP API](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/) — tách Data API và Management API.
13. [InfluxDB 3 Cloud Dedicated — Authentication](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/authentication/) — database token, Bearer, Token và Basic.
14. [InfluxDB 3 Cloud Dedicated — Quick start](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/quick-start/) — host, write, query và Flight+gRPC.
