# Phạm vi hỗ trợ API tương thích v1 và v2 trong InfluxDB 3

> **Chương:** HTTP API. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này giải thích những phần của HTTP API InfluxDB 1.x và 2.x mà InfluxDB 3 hỗ trợ để di trú ứng dụng, cách chọn endpoint ghi/đọc, tham số và xác thực, cùng các khác biệt quan trọng giữa Core, Enterprise và dịch vụ Cloud. Trọng tâm là **API tương thích**, không phải toàn bộ API quản trị của các thế hệ cũ.

Một ứng dụng đang dùng thư viện InfluxDB v2 có thể tiếp tục gửi line protocol đến InfluxDB 3 qua `/api/v2/write`. Một dashboard cũ dùng InfluxQL có thể tiếp tục truy vấn qua `/query`. Nhưng điều đó **không có nghĩa InfluxDB 3 triển khai đầy đủ API v2**, hoặc mọi tính năng InfluxQL/Flux của hệ cũ đều hoạt động. Phải kiểm tra từng endpoint, ngôn ngữ truy vấn, tham số, kiểu xác thực và edition trước khi di chuyển.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt API v1-compatible, API v2-compatible và API native v3.
2. Chọn endpoint ghi phù hợp cho client v1, client v2 và workload mới.
3. Nhận biết phạm vi truy vấn tương thích: InfluxQL qua `/query`, SQL/InfluxQL native v3 và giới hạn của Flux.
4. Ánh xạ các tham số `db`, `bucket`, `org`, `rp`, `precision` và token.
5. Hiểu những khác biệt dữ liệu/response khiến một batch hoặc một client chạy khác so với InfluxDB 1.x/2.x.
6. Lập kế hoạch kiểm thử và di trú theo đúng sản phẩm InfluxDB 3 đang triển khai.

## 2. Ba lớp API cần phân biệt

### 2.1. API cũ, API tương thích và API native

Tên “v1-compatible” hoặc “v2-compatible” chỉ nói rằng một endpoint giữ lại một phần giao thức, URL, tham số hoặc cách xác thực của phiên bản cũ. Nó không cam kết giữ lại toàn bộ chức năng của phiên bản đó.

| Lớp API | Mục đích | Ví dụ endpoint | Khi nào dùng |
| --- | --- | --- | --- |
| **v1-compatible** | Tiếp nhận workload cũ dùng giao thức v1 | `POST /write`, `GET/POST /query` | Di trú writer v1 và ứng dụng truy vấn InfluxQL v1 |
| **v2-compatible** | Tiếp nhận workload ghi dữ liệu của v2 | `POST /api/v2/write` | Di trú Telegraf/client v2 đang gửi line protocol |
| **native v3** | API được thiết kế cho engine và mô hình InfluxDB 3 | `POST /api/v3/write_lp`, `GET/POST /api/v3/query_sql`, `GET/POST /api/v3/query_influxql` | Phát triển tích hợp mới, cần khả năng native và tham số mới |

Cần phân biệt **đường dẫn API** với **ngôn ngữ truy vấn**. `/api/v2/write` là endpoint ghi line protocol; nó không biến Flux thành ngôn ngữ truy vấn được hỗ trợ trong InfluxDB 3. Trong Core/Enterprise, API v1 `/query` dùng InfluxQL. Truy vấn SQL hoặc InfluxQL native có endpoint v3 riêng.

### 2.2. Ma trận endpoint điển hình trong InfluxDB 3 Core và Enterprise

| Method | Endpoint | Tương thích với | Công việc |
| --- | --- | --- | --- |
| `POST` | `/write` | InfluxDB 1.x | Ghi line protocol |
| `GET`, `POST` | `/query` | InfluxDB 1.x | Truy vấn bằng InfluxQL |
| `POST` | `/api/v2/write` | InfluxDB 2.x | Ghi line protocol |
| — | `/api/v2/query` | Không hỗ trợ cho truy vấn v2/Flux | Không dùng để chạy Flux |
| `POST` | `/api/v3/write_lp` | Native v3 | Ghi line protocol |
| `GET`, `POST` | `/api/v3/query_sql` | Native v3 | Truy vấn SQL |
| `GET`, `POST` | `/api/v3/query_influxql` | Native v3 | Truy vấn InfluxQL |

Danh sách endpoint ở đây dành cho **InfluxDB 3 Core/Enterprise** theo tài liệu API hiện hành. Các endpoint tương thích chỉ là một tập con có chủ đích. Không suy ra rằng `/api/v2/buckets`, `/api/v2/orgs`, `/api/v2/authorizations`, `/api/v2/delete`, `/api/v2/tasks` hoặc các endpoint quản trị v2 khác đều có mặt.

### 2.3. Khác biệt giữa các sản phẩm InfluxDB 3

Tên gọi InfluxDB 3 bao gồm nhiều cách triển khai. Bảng sau mô tả định hướng API theo tài liệu sản phẩm; luôn kiểm tra endpoint và quyền ở đúng URL/edition thực tế:

| Sản phẩm | Ghi tương thích | Truy vấn tương thích | Cách truy vấn khuyến nghị |
| --- | --- | --- | --- |
| **InfluxDB 3 Core** | `/write` v1 và `/api/v2/write` v2 | `/query` v1 với InfluxQL | Native SQL/InfluxQL qua API v3 |
| **InfluxDB 3 Enterprise** | `/write` v1 và `/api/v2/write` v2 | `/query` v1 với InfluxQL | Native SQL/InfluxQL hoặc Flight+gRPC tùy workload |
| **InfluxDB 3 Clustered** | `/write` v1 và `/api/v2/write` v2 | `/query` v1 với InfluxQL | Flight+gRPC chứa SQL/InfluxQL |
| **InfluxDB 3 Cloud Serverless** | `/write` và `/api/v2/write` | `/query` v1; v2 API không truy vấn | Flight+gRPC hoặc v1 `/query` cho ứng dụng cũ |
| **InfluxDB 3 Cloud Dedicated** | `/write` và `/api/v2/write` | `/query` v1 với InfluxQL | Flight+gRPC chứa SQL/InfluxQL |

Một số khác biệt có ảnh hưởng trực tiếp tới client:

- Cloud Serverless có cơ chế phản hồi partial write riêng. Ở v2 `/api/v2/write`, `org` phải là chuỗi không rỗng nhưng bị bỏ qua, `orgID` cũng bị bỏ qua; bucket được chọn trong organization gắn với API token. Không bê nguyên response/parameter contract của Core sang dịch vụ này.
- Cloud Dedicated khuyến nghị Flight+gRPC để truy vấn SQL/InfluxQL; `/query` tồn tại chủ yếu để mang workload InfluxQL v1 sang.
- Core/Enterprise/Clustered tự quản lý database và token theo API/edition của mình. Tham số `bucket` trong endpoint v2-compatible có thể được ánh xạ thành **tên database**, không phải toàn bộ mô hình organization/bucket như InfluxDB OSS v2.
- Clustered cũng không hỗ trợ `/api/v2/query`; dùng v1 `/query` cho InfluxQL cũ hoặc Flight+gRPC cho SQL/InfluxQL. Không nhầm khả năng ghi bằng client v2 với khả năng truy vấn bằng client v2.
- Các giới hạn tính năng InfluxQL và quyền token có thể khác giữa Core, Enterprise và Cloud.

## 3. Endpoint ghi v1-compatible: `POST /write`

### 3.1. Cấu trúc request

Endpoint `/write` giữ cách gửi line protocol của InfluxDB 1.x:

~~~http
POST /write?db=plant_metrics&precision=ms
Authorization: Bearer DATABASE_TOKEN
Content-Type: text/plain; charset=utf-8

temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000
~~~

Các thành phần:

- `db`: tên database đích trong InfluxDB 3 Core/Enterprise; là tham số bắt buộc.
- `precision`: đơn vị của timestamp trong body. Có thể dùng `ns`, `us`, `ms`, `s`, `m`, `h`; nên chỉ định rõ.
- `Authorization`: token được phép ghi vào database.
- Body: một hoặc nhiều dòng line protocol, mỗi point trên một dòng.

Ví dụ thực hiện bằng `curl`:

~~~bash
curl --request POST \
  "http://localhost:8181/write?db=plant_metrics&precision=ms" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000'
~~~

Với máy chủ HTTPS, thay host/port local bằng URL dịch vụ thực tế và xác minh chứng thư TLS. Không đưa token thật vào script, log CI hoặc tài liệu chia sẻ.

### 3.2. Tham số và xác thực v1

| Tham số/header | Ý nghĩa trong InfluxDB 3 Core | Cách xử lý |
| --- | --- | --- |
| `db` | Database đích | Bắt buộc |
| `precision` | Đơn vị timestamp | Được hỗ trợ; nên chỉ định |
| `rp` | Retention policy v1 | Có thể được chấp nhận theo compatibility, nhưng không nên dựa vào semantics RP cũ |
| `u` | Username v1 | Bị bỏ qua trong cách xác thực token |
| `p` | Password v1 | Khi dùng query-string auth, giá trị phải là database token hợp lệ |
| `Authorization: Bearer TOKEN` | Token auth | Được hỗ trợ |
| `Authorization: Token TOKEN` | Cách gửi token kiểu v2 | Được hỗ trợ |
| `Authorization: Basic ...` | Basic auth v1 | Phần password là token; username không được dùng để phân quyền |
| `Content-Encoding` | Nén request | Hỗ trợ `gzip` hoặc `identity` |

Một số client v1 luôn gửi username/password. Khi kết nối InfluxDB 3, có thể giữ nguyên giao diện client bằng cách đặt **database token vào vị trí password**; username có thể là chuỗi bất kỳ theo hợp đồng tương thích. Hệ thống vẫn xác thực bằng token, không phải tài khoản username/password cũ.

Ví dụ Basic auth với `curl`:

~~~bash
curl --request POST \
  "http://localhost:8181/write?db=plant_metrics&precision=s" \
  --user "legacy-user:DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,host=api-01 usage_user=12.5 1735689600'
~~~

Trong môi trường production, ưu tiên header Authorization qua TLS. Query-string `p=TOKEN` có thể bị lưu trong access log, proxy log hoặc lịch sử shell, nên tránh nếu client hỗ trợ header.

### 3.3. Những khác biệt không thể bỏ qua khi dùng `/write`

Endpoint tương thích không tái tạo toàn bộ semantics ghi của v1:

- Tags trong một table/measurement của InfluxDB 3 là **immutable** theo ràng buộc schema tương thích.
- Một tag key và một field key không thể dùng cùng tên trong cùng table.
- Với Core/Enterprise, `/write` xử lý batch theo kiểu **all-or-nothing**: chỉ một dòng không hợp lệ có thể làm cả batch bị từ chối và không lưu dòng nào.
- `accept_partial` không thay đổi hành vi all-or-nothing của endpoint tương thích.
- Tham số như `consistency` không có tác dụng theo semantics cũ; không nên giữ chỉ vì client gửi kèm.

Nếu cần lưu các dòng hợp lệ trong một batch có một số dòng lỗi, hãy đánh giá native v3 `/api/v3/write_lp`, endpoint hỗ trợ partial writes theo cấu hình mặc định/tài liệu của sản phẩm. Đổi endpoint đồng nghĩa cần kiểm tra lại tham số và response.

## 4. Endpoint ghi v2-compatible: `POST /api/v2/write`

### 4.1. Cấu trúc request

Endpoint này giúp client v2 hoặc Telegraf `outputs.influxdb_v2` gửi line protocol tới InfluxDB 3:

~~~http
POST /api/v2/write?bucket=plant_metrics&precision=ms
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain; charset=utf-8

temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000
~~~

Ví dụ `curl`:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=ms" \
  --header "Authorization: Token DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000'
~~~

Trong Core/Enterprise:

- `bucket` là tham số bắt buộc vì client v2 yêu cầu tên này; giá trị được hiểu là **database name** đích trong InfluxDB 3.
- `precision` dùng `ns`, `us`, `ms`, `s`; không nên dựa vào tự nhận diện timestamp của API native v3. Các đơn vị phút (`m`) và giờ (`h`) chỉ có trong danh sách precision của endpoint v1 `/write`, không có trong v2 `/api/v2/write`.
- `Authorization: Token` và `Authorization: Bearer` đều được hỗ trợ.
- `Content-Encoding: gzip` cho phép gửi body đã nén; nếu không nén, dùng `identity` hoặc bỏ header theo mặc định.
- Token cần có quyền ghi vào database được chỉ định.

Ví dụ nén gzip:

~~~bash
gzip -c points.lp > points.lp.gz

curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=ns" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary "@points.lp.gz"
~~~

### 4.2. `org` và `bucket` không còn có cùng ý nghĩa như v2 OSS

Ứng dụng v2 thường tạo URL chứa cả `org`, `bucket`, `precision`. Với Core, `bucket` là tên database trong endpoint tương thích; không giả định tham số `org` được dùng để chọn organization hoặc định tuyến dữ liệu. Tài liệu Core cho endpoint `/api/v2/write` yêu cầu `bucket`; không có nghĩa toàn bộ API quản lý organization, bucket và authorization của v2 đã được triển khai.

Khi chuyển một cấu hình v2, kiểm tra:

1. Giá trị bucket cũ cần ánh xạ sang database nào.
2. Token mới có quyền ghi đúng database đó hay không.
3. URL có gửi thêm tham số bắt buộc bởi client nhưng không được Core sử dụng không.
4. Tên retention, organization hoặc bucket ID có được hard-code ở các thành phần khác không.

Đừng tự đổi tên `bucket` thành `db` trên endpoint v2: `/api/v2/write` cần tên tham số `bucket` để tương thích; `/write` v1 cần `db`.

### 4.3. Telegraf và thư viện v2

Với Telegraf, có thể giữ output plugin v2 khi di trú:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "DATABASE_TOKEN"
  organization = ""
  bucket = "plant_metrics"
~~~

Cấu hình cụ thể cần đối chiếu phiên bản Telegraf và plugin. Trên InfluxDB 3 Core, tham số `bucket` được chuyển tới endpoint v2-compatible; giá trị phải là database đích. Với workload mới, tài liệu InfluxDB 3 khuyến nghị dùng `outputs.influxdb_v3` để ghi qua `/api/v3/write_lp`, thay vì bắt đầu một tích hợp mới bằng API tương thích.

Một ứng dụng dùng thư viện client v2 để **ghi** có thể tiếp tục hoạt động nếu thư viện chỉ gọi endpoint `/api/v2/write` và dùng các tham số được hỗ trợ. Trên Core/Enterprise, nếu thư viện đồng thời gọi `/api/v2/query`, `/api/v2/buckets` hoặc API token/organization v2, phần đó phải được thay thế bằng API phù hợp của edition. Clustered và Cloud Serverless có tập endpoint quản trị riêng; không suy rộng kết luận giữa các sản phẩm.


## 5. Truy vấn tương thích v1: `GET` hoặc `POST /query`

### 5.1. InfluxQL qua HTTP v1

Trong Core/Enterprise, endpoint `/query` hỗ trợ truy vấn bằng InfluxQL. Request thường chứa:

- `db`: tên database.
- `q`: chuỗi InfluxQL.
- `epoch`: đơn vị timestamp trả về (nếu muốn khác mặc định).
- `chunked` và `chunked_size`: điều khiển kết quả dạng streaming/chunk.
- Token qua `Authorization` hoặc cơ chế v1 username/password tương thích.

Ví dụ:

~~~bash
curl --get "http://localhost:8181/query" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT mean(temp_c) FROM temperature WHERE time > now() - 1h GROUP BY time(5m), site"
~~~

Mặc định, kết quả `/query` trả JSON. Có thể yêu cầu CSV bằng header `Accept: application/csv` hoặc `text/csv` nếu client cần dữ liệu dạng bảng. GET phù hợp với truy vấn ngắn; với truy vấn dài hoặc cần tránh giới hạn độ dài URL, dùng POST và gửi tham số theo cách endpoint hỗ trợ.

Ví dụ query với Basic auth:

~~~bash
curl --get "http://localhost:8181/query" \
  --user "legacy-user:DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT * FROM temperature LIMIT 10"
~~~

Ở InfluxDB 3, username trong Basic auth bị bỏ qua; password phải là token có quyền đọc. `u` trong query string cũng bị bỏ qua, còn `p` là token nếu dùng query-string authentication. Không dùng username cũ như một principal phân quyền.

### 5.2. Không phải mọi InfluxQL v1 đều được hỗ trợ

InfluxQL đang được điều chỉnh để làm việc với storage engine InfluxDB 3. Một số câu truy vấn dữ liệu cơ bản vẫn có thể chạy, nhưng tính năng được hỗ trợ phụ thuộc implementation hiện tại.

Một số nhóm tính năng cần kiểm tra trước khi di trú:

| Nhóm | Ví dụ | Trạng thái cần lưu ý trong Core |
| --- | --- | --- |
| Truy vấn chuỗi dữ liệu | `SELECT`, `WHERE`, `GROUP BY`, aggregate | Kiểm tra từng cú pháp/hàm cần dùng |
| Selector/aggregate | `MEAN()`, `COUNT()`, `LAST()` | Có nhiều hàm được hỗ trợ; không giả định mọi hàm v1 đều có |
| Metaquery schema | `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW SERIES`, `SHOW TAG KEYS`, `SHOW TAG VALUES`, `SHOW FIELD KEYS` | Không được hỗ trợ trong Core |
| Cardinality metaquery | `SHOW SERIES CARDINALITY`, `SHOW TAG VALUES CARDINALITY` | Không được hỗ trợ trong Core |
| Series pagination | `SLIMIT`, `SOFFSET` | Chưa được hỗ trợ trong Core |
| Truy vấn bằng Flux | `/api/v2/query` với Flux | Không hỗ trợ như API truy vấn v2 |

Không nên lấy việc `/query` trả được một `SELECT` đơn giản làm bằng chứng toàn bộ dashboard, Kapacitor task hoặc ứng dụng v1 tương thích. Hãy lấy các câu query thực tế trong workload, chạy trên môi trường kiểm thử, rồi đối chiếu kết quả và hiệu năng.

Danh sách metaquery v1 bị đánh dấu không hỗ trợ trong Core còn gồm các lệnh cardinality như `SHOW SERIES CARDINALITY`, `SHOW TAG KEY CARDINALITY`, `SHOW TAG VALUES CARDINALITY` và `SHOW FIELD KEYS CARDINALITY`. Đây là giới hạn của implementation InfluxQL v3, không nhất thiết là lỗi xác thực hoặc kết nối HTTP.

### 5.3. `/api/v2/query` và Flux

InfluxDB 2.x thường gửi Flux qua endpoint `/api/v2/query`. InfluxDB 3 Core/Enterprise không cung cấp endpoint đó như một API Flux tương thích. Tương tự, việc dùng thư viện client v2 để ghi không đồng nghĩa phần query trong cùng thư viện cũng hoạt động.

Nếu ứng dụng cũ có pipeline Flux, cần chuyển đổi sang SQL hoặc InfluxQL theo khả năng của InfluxDB 3 và thay client/query transport phù hợp. Không chỉ đổi URL từ `/api/v2/query` sang `/query`: `/query` là InfluxQL v1, không phải Flux.

## 6. API native v3: đường đi cho workload mới

Khi viết ứng dụng mới hoặc chủ động refactor tích hợp, dùng endpoint native v3:

| Nhu cầu | Endpoint native | Nội dung |
| --- | --- | --- |
| Ghi line protocol | `POST /api/v3/write_lp` | Tham số v3, kiểm soát partial write |
| Query SQL | `GET/POST /api/v3/query_sql` | SQL trên database/table |
| Query InfluxQL | `GET/POST /api/v3/query_influxql` | InfluxQL trên engine v3 |

Ví dụ native SQL query:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT time, site, temp_c FROM temperature ORDER BY time DESC LIMIT 10"
~~~

Native API giúp ứng dụng dùng đúng mô hình database, SQL và các tùy chọn được thiết kế cho InfluxDB 3. Với workload mới, ưu tiên native client/API; giữ API tương thích khi cần duy trì ứng dụng cũ trong thời gian di trú hoặc khi thư viện hiện tại chỉ cần ghi.

## 7. Những khác biệt dữ liệu và phản hồi có thể làm migration thất bại

### 7.1. Batch all-or-nothing và partial writes

Trong Core/Enterprise, hai endpoint compatibility `/write` và `/api/v2/write` xử lý batch theo nguyên tắc **all-or-nothing**: nếu một dòng trong batch không hợp lệ, cả batch bị từ chối và không dòng nào được lưu. Tham số `accept_partial` không thay đổi hành vi này.

Native `/api/v3/write_lp` hỗ trợ partial writes; các dòng hợp lệ có thể được lưu trong khi dòng sai bị từ chối, theo response contract của API và cấu hình mặc định/tài liệu của sản phẩm. Vì vậy, nếu đổi từ compatibility endpoint sang native v3, logic retry và đối soát phải được điều chỉnh. Không retry nguyên batch một cách mù quáng khi server đã chấp nhận một phần dữ liệu.

Cloud Serverless có response semantics riêng: tài liệu mô tả `204` khi batch được ghi hoàn toàn và `400` khi có dòng bị từ chối; body cho biết có partial write hay toàn bộ bị reject. Một số endpoint v1/v2 ở dịch vụ này có thể trả partial writes khác với Core/Enterprise. Đọc đúng tài liệu sản phẩm và response thực tế.

### 7.2. Ràng buộc schema của API tương thích

Khi ghi qua `/write` hoặc `/api/v2/write` vào Core/Enterprise, lưu ý:

- Tags trong một table không thể được thay đổi tự do như một metadata field; các tag columns là immutable theo quy tắc schema của engine.
- Không thể dùng cùng tên cho tag key và field key trong một table.
- Kiểu field cần nhất quán. Một field đã được ghi kiểu số không thể tùy ý đổi thành string ở lần ghi sau.
- `bucket` và `db` chỉ là tên tham số tương thích; đích vật lý của InfluxDB 3 là database, còn measurement được biểu diễn thành table.

Các khác biệt trên có thể làm một batch vốn hợp lệ ở InfluxDB 1.x/2.x bị từ chối khi sang InfluxDB 3. Nên kiểm tra schema và payload trước cutover.

### 7.3. Timestamp precision

Với endpoint v1/v2-compatible, chỉ định rõ `precision` để server diễn giải đúng timestamp:

| Đơn vị | v1 `/write` | v2 `/api/v2/write` | Ví dụ số epoch cho cùng thời điểm |
| --- | --- | --- | --- |
| Nanosecond | `ns` | `ns` | `1735689600000000000` |
| Microsecond | `u` hoặc `µ` | `us` | `1735689600000000` |
| Millisecond | `ms` | `ms` | `1735689600000` |
| Second | `s` | `s` | `1735689600` |
| Minute | `m` | — | `28928160` |
| Hour | `h` | — | `482136` |

Các giá trị ví dụ là cùng thời điểm UTC 2025-01-01 00:00:00. Với API compatibility, mặc định thường là nanosecond; API native v3 có lựa chọn auto precision riêng. Không gửi epoch milliseconds nhưng để mặc định nanoseconds: dữ liệu sẽ rơi vào thời điểm sai.

### 7.4. Retention policy, database và bucket

InfluxDB 1.x dùng database cùng retention policy; InfluxDB 2.x dùng organization và bucket. InfluxDB 3 Core/Enterprise dùng database với chính sách retention của database. Các tham số tương thích `rp`, `db` hoặc `bucket` không làm cho mô hình storage cũ xuất hiện nguyên vẹn.

Trước migration, lập bảng ánh xạ:

| Nguồn cũ | InfluxDB 3 | Việc cần xác minh |
| --- | --- | --- |
| v1 database | Database | Tên, quyền token, chính sách retention |
| v1 retention policy | Database retention / chính sách sản phẩm | Không giả định mỗi RP tự động thành một database |
| v2 bucket | Database đích (giá trị `bucket` trên v2-compatible write) | Mỗi bucket cũ ánh xạ vào database nào |
| v2 organization | Ngữ cảnh quản trị/token của sản phẩm Cloud/Enterprise | Không mặc định `org` trong request chọn database ở Core |

Nếu một database cũ có nhiều retention policies với thời hạn khác nhau, cần thiết kế lại cách tách dữ liệu hoặc retention trước khi cutover. Chỉ thay `db` thành `bucket` hoặc ngược lại không giải quyết được khác biệt chính sách lưu trữ.

## 8. Quy trình kiểm tra tương thích trước khi chuyển hệ thống

1. **Chốt sản phẩm và phiên bản:** Core, Enterprise, Clustered, Cloud Serverless hay Cloud Dedicated; ghi lại server version, URL và tài liệu API tương ứng.
2. **Lập inventory request:** tìm tất cả URL `/write`, `/query`, `/api/v2/write`, `/api/v2/query`, endpoint quản trị, client library và Telegraf output plugin.
3. **Tách write và query:** đánh dấu client chỉ ghi hay vừa ghi vừa truy vấn. Một client v2 có thể ghi được nhưng phần Flux query vẫn thất bại.
4. **Ánh xạ namespace:** database, bucket, organization và retention policy; quyết định token nào có quyền đọc/ghi database nào.
5. **Kiểm tra payload/schema:** field type, tag columns, tên tag/field trùng, batch có dòng sai và precision timestamp.
6. **Chạy compatibility test:** gửi batch hợp lệ và batch cố ý có một dòng sai trên database thử nghiệm; xác minh status code và số điểm thực sự được lưu.
7. **Chạy query test:** lấy các InfluxQL query đang dùng, thử metaqueries và functions; thay Flux bằng SQL/InfluxQL nếu cần.
8. **Đối chiếu dữ liệu:** so số points, khoảng thời gian, tag values, kết quả aggregate và dữ liệu sau migration.
9. **Chuyển traffic có kiểm soát:** có kế hoạch rollback, theo dõi lỗi 4xx/5xx, token denied, batch rejected và độ trễ ingest/query.

### Ma trận kiểm thử tối thiểu

| Ca kiểm thử | Kết quả cần xác nhận |
| --- | --- |
| v1 `/write` với `db` và `precision` | Ghi được vào đúng database |
| v2 `/api/v2/write` với `bucket` | Ghi được vào database có tên tương ứng |
| Token thiếu quyền | Bị từ chối; không ghi nhầm vào database khác |
| Body gzip | Server giải nén và xử lý đúng khi header phù hợp |
| Batch có một line sai trên Core/Enterprise compatibility endpoint | Cả batch bị từ chối; không có partial write |
| Native v3 batch có một line sai | Response/partial write theo API v3; đối soát dòng được ghi |
| v1 `/query` với InfluxQL SELECT | Kết quả JSON/CSV phù hợp |
| v1 metaquery hoặc SLIMIT/SOFFSET | Ghi nhận giới hạn; thay bằng SQL/schema query nếu không hỗ trợ |
| v2 `/api/v2/query` với Flux | Không dùng làm tiêu chí truy vấn thành công; chuyển sang API/query engine được hỗ trợ |
| Timestamp ms và ns | Thời điểm truy vấn khớp với nguồn |
| Tag/field cùng tên hoặc field đổi type | Phát hiện sớm ràng buộc schema |


## 9. Ví dụ migration: một ứng dụng v2 chỉ cần ghi và đọc

Giả sử dịch vụ `sensor-gateway` đang dùng InfluxDB v2:

- Writer gửi `POST /api/v2/write?org=ops&bucket=plant&precision=ms`.
- Query worker dùng `POST /api/v2/query` với Flux.
- Token v2 có quyền ghi và đọc bucket.

Khi chuyển sang InfluxDB 3 Core:

**Phần ghi** có thể tiếp tục dùng endpoint tương thích:

~~~http
POST /api/v2/write?bucket=plant&precision=ms
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain

sensor,site=plant-a value=17.8 1735689600000
~~~

Giá trị `bucket=plant` được ánh xạ thành database `plant`. Không dựa vào `org=ops` để định tuyến database trong Core. Token mới phải được cấp quyền ghi vào database `plant`.

**Phần đọc** cần thay đổi: `/api/v2/query` với Flux không phải endpoint được Core hỗ trợ. Có thể chuyển query sang SQL qua `/api/v3/query_sql`:

~~~sql
SELECT time, site, value
FROM sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
~~~

Gửi SQL qua API native:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant" \
  --data-urlencode "q=SELECT time, site, value FROM sensor WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 100"
~~~

Như vậy, cùng một ứng dụng có thể **giữ đường ghi v2 trong giai đoạn di trú** và **chuyển đường truy vấn sang native v3**. Đây là cách tách migration theo năng lực từng API, không cần giả định toàn bộ client v2 phải thay đổi cùng lúc.

## 10. Bài tập tự kiểm tra

### Bài 1 — Endpoint nào chạy Flux?

Một ứng dụng InfluxDB 2 gửi Flux đến `/api/v2/query`. Khi chuyển sang InfluxDB 3 Core, có thể giữ nguyên URL và body không?

**Đáp án:** Không. Core không cung cấp `/api/v2/query` như API Flux tương thích. Chuyển truy vấn sang SQL/InfluxQL qua endpoint native v3 hoặc InfluxQL v1 `/query` nếu câu query phù hợp.

### Bài 2 — Ánh xạ bucket

Client v2 gửi `bucket=metrics-prod` đến `/api/v2/write` trên InfluxDB 3 Core. `bucket` có nghĩa gì trong endpoint tương thích?

**Đáp án:** Giá trị `bucket` được dùng làm tên database đích trong Core. Không suy ra Core có mô hình organization/bucket giống OSS v2 chỉ từ tên tham số.

### Bài 3 — Batch có một dòng lỗi

Một batch 100 dòng được gửi qua `/api/v2/write` đến InfluxDB 3 Core; một dòng có field type không hợp lệ. Có thể kỳ vọng 99 dòng còn lại được lưu không?

**Đáp án:** Không. Compatibility endpoint của Core/Enterprise là all-or-nothing; batch bị từ chối nếu có dòng sai. Muốn partial write, đánh giá native `/api/v3/write_lp` và xử lý response theo hợp đồng của endpoint đó.

### Bài 4 — Client v1 Basic auth

Client v1 gửi Basic auth với username `admin` và password `secret`. Khi dùng Core, password cần là gì?

**Đáp án:** Password phải là database token hợp lệ. Core bỏ qua username trong credential v1-compatible; username `admin` không tạo quyền quản trị. Token phải có quyền thao tác tương ứng.

### Bài 5 — Metaquery không hoạt động

Dashboard cũ chạy `SHOW SERIES CARDINALITY` qua `/query` nhưng nhận lỗi ở InfluxDB 3 Core. Có phải token sai?

**Đáp án:** Không nhất thiết. Core không hỗ trợ metaquery cardinality legacy; token có thể hợp lệ nhưng câu lệnh nằm ngoài phạm vi InfluxQL đang hỗ trợ. Dùng SQL để truy vấn schema/tổ hợp tag cần thiết hoặc cập nhật dashboard.

### Bài 6 — Core và Cloud Serverless trả kết quả batch khác nhau

Cùng một batch có dòng hợp lệ và không hợp lệ được gửi đến Core và Cloud Serverless. Có thể giả định hai dịch vụ trả cùng status/partial write semantics không?

**Đáp án:** Không. Core/Enterprise compatibility write là all-or-nothing; Cloud Serverless có response contract riêng và có thể báo partial write. Cần kiểm thử trên đúng edition, đọc body phản hồi và đối soát dữ liệu đã lưu.

## 11. Ghi nhớ

- **v1-compatible** trong InfluxDB 3 thường gồm `/write` và `/query` InfluxQL; **v2-compatible** tập trung vào `/api/v2/write`. Không đồng nhất endpoint ghi tương thích với toàn bộ API phiên bản cũ.
- `/api/v2/query` và Flux không phải đường truy vấn được hỗ trợ trong Core/Enterprise; dùng `/query` InfluxQL v1 hoặc API native v3 SQL/InfluxQL.
- `bucket` ở v2-compatible write của Core là tên database; `db` là tham số v1. Không tự coi `org` là cơ chế định tuyến database.
- Compatibility endpoint có ràng buộc schema và response khác native API. Core/Enterprise write batch all-or-nothing; native v3 hỗ trợ partial write.
- Token thay thế credential cũ: Basic v1 đặt token ở password; v2 dùng `Authorization: Token` hoặc `Bearer`. Cấp quyền theo database và không gửi token qua query string nếu có thể dùng header.
- InfluxDB 3 Core, Enterprise, Cloud Serverless và Cloud Dedicated có khác biệt API/response; kiểm tra đúng sản phẩm và phiên bản.
- Với workload mới, ưu tiên API/client native v3. Giữ endpoint tương thích để di trú có kiểm soát và thay từng phần theo inventory request thực tế.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Compatibility APIs và client libraries để ghi dữ liệu v1/v2](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
2. [InfluxDB 3 Core — InfluxDB v1 HTTP query API và InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/)
3. [InfluxDB 3 Core — Danh sách endpoint HTTP](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/)
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
5. [InfluxDB 3 Core — API ghi và timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/)
6. [InfluxDB 3 Enterprise — Compatibility APIs và client libraries](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/compatibility-apis/)
7. [InfluxDB 3 Cloud Serverless — v2 API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/)
8. [InfluxDB 3 Cloud Serverless — v1 HTTP API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v1/)
9. [InfluxDB 3 Cloud Dedicated — API compatibility](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/api-compatibility/)
10. [InfluxDB 3 Clustered — API compatibility](https://docs.influxdata.com/influxdb3/clustered/api/data-api/api-compatibility/)
11. [InfluxDB 3 Clustered — v2 API compatibility và giới hạn query](https://docs.influxdata.com/influxdb3/clustered/guides/api-compatibility/v2/)

*Tài liệu endpoint và phạm vi tính năng phản ánh tài liệu InfluxData hiện hành tại thời điểm biên soạn. Kiểm tra release/edition đang chạy trước khi chuyển production. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
