# Kết nối Grafana bằng ngôn ngữ và phương thức xác thực phù hợp

> **Chương:** Dashboard và cảnh báo. **Phạm vi:** cấu hình InfluxDB data source trong Grafana; chọn đúng query language và thông tin xác thực cho InfluxDB 1.x, 2.x hoặc 3.x; kiểm tra kết nối, tạo truy vấn time-series và triển khai cấu hình datasource có thể lặp lại. Ví dụ dùng database/bucket **telemetry**, measurement/table **env_sensor**, tag **site**, **device_id** và field **temperature_c**.

Grafana kết nối InfluxDB thông qua **InfluxDB data source**. Data source giữ địa chỉ server, query language, database hoặc bucket và credential; dashboard panels, Explore và Grafana Alerting dùng data source đó để gửi truy vấn. Việc chọn đúng query language là điều kiện đầu tiên: InfluxDB 1.x chủ yếu dùng InfluxQL, InfluxDB 2.x thường dùng Flux, còn InfluxDB 3.x hỗ trợ SQL và InfluxQL nhưng không hỗ trợ Flux.

Phương thức xác thực cũng phụ thuộc phiên bản và query language. InfluxDB 1.x thường dùng username/password; InfluxDB 2.x dùng API token, organization và bucket cho Flux; InfluxDB 3.x dùng token có quyền đọc database. Một cấu hình sai language hoặc gửi token theo sai kiểu header có thể làm Save & test thất bại dù server vẫn hoạt động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo InfluxDB data source trong Grafana và hiểu vai trò của URL, product, query language và database settings.
2. Chọn InfluxQL, Flux hoặc SQL theo đúng thế hệ InfluxDB.
3. Cấu hình username/password, API token, Authorization header và TLS theo trường hợp.
4. Hiểu khác biệt database, bucket, organization và DBRP mapping.
5. Kết nối InfluxDB 3 Core bằng Grafana phiên bản phù hợp và biết yêu cầu HTTP/2 của SQL.
6. Viết truy vấn mẫu có time filter cho InfluxQL, Flux và SQL.
7. Dùng đúng định dạng Time series và trả về cột time để Grafana vẽ biểu đồ.
8. Provision datasource bằng YAML, lưu credential trong secureJsonData và biến môi trường.
9. Chẩn đoán lỗi mạng, URL, TLS, 401, 403, sai query language và DBRP.
10. Giới hạn quyền datasource ở mức đọc dữ liệu cần thiết và tránh lộ token.
11. Xác minh datasource trong Explore trước khi gắn vào dashboard hoặc alert rule.

## 2. Grafana InfluxDB data source hoạt động như thế nào?

Grafana có InfluxDB data source plugin tích hợp sẵn trong bản phân phối Grafana OSS và Grafana Enterprise. Thông thường không cần cài plugin riêng. Plugin được đóng gói độc lập và có thể được cập nhật theo vòng đời plugin của Grafana.

Data source là cấu hình kết nối dùng chung. Một dashboard có thể có nhiều panel sử dụng cùng data source; một panel cũng có thể truy vấn nhiều data source nếu cần kết hợp dữ liệu. Mỗi data source nên có tên mô tả rõ môi trường và mục đích, ví dụ:

- `InfluxDB-Prod-SQL`: InfluxDB 3 production, truy vấn SQL.
- `InfluxDB-Stage-Flux`: InfluxDB 2 staging, truy vấn Flux.
- `InfluxDB-Legacy-InfluxQL`: hệ thống 1.x còn duy trì.

Grafana không tự cung cấp InfluxDB server. Bạn phải có một InfluxDB instance đang chạy, có thể truy cập được từ Grafana server hoặc Grafana Cloud thông qua kết nối mạng phù hợp.

### 2.1 Đường đi của truy vấn

```mermaid
flowchart LR
    A["Dashboard panel / Explore / Alert rule"] --> B["Grafana InfluxDB data source"]
    B --> C["Query language + URL + credentials"]
    C --> D["InfluxDB API"]
    D --> E["Database / bucket"]
    E --> D
    D --> B
    B --> F["Data frame"]
    F --> G["Visualization / alert evaluation"]
```

Grafana thay thế các macro như time range và interval theo ngữ cảnh dashboard trước khi gửi truy vấn. InfluxDB thực thi truy vấn và trả kết quả; Grafana chuyển kết quả thành data frame để vẽ biểu đồ, bảng hoặc đánh giá điều kiện cảnh báo.

### 2.2 Kết nối được thực hiện từ đâu?

Với datasource chạy ở chế độ backend/proxy, Grafana server là bên kết nối tới InfluxDB. URL phải truy cập được từ môi trường chạy Grafana, không nhất thiết truy cập được từ trình duyệt của người dùng.

Nếu Grafana chạy trong Docker và InfluxDB ở container khác, `http://localhost:8086` thường trỏ về chính container Grafana. Hãy dùng DNS service name hoặc hostname/IP mà container Grafana phân giải được, ví dụ `http://influxdb:8086`.

Nếu dùng Grafana Cloud để truy cập InfluxDB nằm trong mạng riêng, cấu hình Private Data Source Connect (PDC). Không dùng `localhost` hoặc `127.0.0.1` làm địa chỉ InfluxDB qua PDC vì loopback không trỏ tới máy chủ database trong mạng riêng.

## 3. Chọn query language đúng phiên bản

Grafana InfluxDB data source hỗ trợ ba ngôn ngữ: InfluxQL, Flux và SQL. Không phải mọi ngôn ngữ đều khả dụng trên mọi sản phẩm.

| Sản phẩm InfluxDB | Query language phù hợp | Ghi chú |
|---|---|---|
| OSS/Enterprise 1.x | InfluxQL | Flux có thể dùng từ InfluxDB 1.8 khi được bật; InfluxQL vẫn là lựa chọn chính |
| OSS/Cloud 2.x | Flux hoặc InfluxQL | InfluxQL dùng v1 compatibility API và cần DBRP mapping |
| OSS/Enterprise 3.x | SQL hoặc InfluxQL | Flux không được hỗ trợ |
| Cloud Serverless | SQL, InfluxQL và Flux theo cấu hình sản phẩm | Kiểm tra product matrix hiện hành |
| Cloud Dedicated / Clustered | SQL hoặc InfluxQL | SQL là lựa chọn khuyến nghị cho triển khai mới |

### 3.1 InfluxDB 1.x: ưu tiên InfluxQL

InfluxDB 1.x được tổ chức quanh database, retention policy, measurement, tag, field và timestamp. InfluxQL là ngôn ngữ truy vấn chính, với cú pháp quen thuộc:

```sql
SELECT mean("temperature_c")
FROM "env_sensor"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY time(1m), "device_id"
fill(null)
```

Nếu chạy InfluxDB 1.8 và đã bật Flux, Grafana có thể dùng Flux. Tuy nhiên, không chọn Flux chỉ vì dashboard mẫu trên mạng dùng Flux; xác nhận server đang hỗ trợ Flux và endpoint tương ứng trước.

### 3.2 InfluxDB 2.x: Flux hoặc InfluxQL

Flux thường được dùng với InfluxDB 2.x. Data source cần:

- URL của InfluxDB 2.x.
- Organization.
- Default Bucket.
- API token có quyền đọc bucket cần truy vấn.

Ví dụ Flux:

```flux
from(bucket: v.defaultBucket)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r["_measurement"] == "env_sensor")
  |> filter(fn: (r) => r["_field"] == "temperature_c")
  |> filter(fn: (r) => r["site"] == "hcm")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> yield(name: "mean")
```

InfluxQL vẫn có thể dùng với InfluxDB 2.x thông qua v1 compatibility API. Trong trường hợp đó, database/retention policy phải được ánh xạ tới bucket bằng DBRP mapping. Data source gửi token trong HTTP header `Authorization: Token <token>`; không cấu hình InfluxQL như thể nó dùng Flux organization/bucket.

### 3.3 InfluxDB 3.x: SQL được khuyến nghị

InfluxDB 3.x hỗ trợ SQL và InfluxQL. SQL là lựa chọn nên dùng cho triển khai mới và khi cần JOIN, subquery hoặc các khả năng SQL được engine hỗ trợ. InfluxQL hữu ích khi cần duy trì truy vấn cũ trong quá trình chuyển đổi.

Flux không được hỗ trợ trên InfluxDB 3.x. Nếu chọn Flux trong Grafana cho server 3.x, health check và panel query sẽ thất bại vì datasource gửi request tới API không phù hợp.

Với InfluxDB 3, bucket tương đương database; measurement tương đương table; tag, field và time xuất hiện như các cột trong kết quả SQL. Ví dụ:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time
```

### 3.4 Chọn language trong datasource là một quyết định cấu hình

Query language không chỉ thay đổi cú pháp trong editor. Nó quyết định:

- API endpoint Grafana gọi.
- Những trường bắt buộc trong Database settings.
- Cách Grafana xác thực.
- Macro và cách xử lý time range.
- Dạng response mà query editor mong đợi.

Vì vậy, khi di chuyển dashboard giữa các thế hệ InfluxDB, phải kiểm tra cả datasource và query của từng panel. Đổi URL sang server mới nhưng giữ nguyên language cũ không phải là một migration hoàn chỉnh.

## 4. Ma trận xác thực theo phiên bản và language

| InfluxDB và language | Trường datasource | Credential |
|---|---|---|
| 1.x + InfluxQL | Database, User, Password | Username/password; Basic authentication khi server bật auth |
| 1.8+ + Flux | Organization (giá trị tương thích), Default Bucket, Token | Khi auth bật, token theo dạng username:password |
| 2.x + Flux | Organization, Default Bucket, Token | API token có quyền đọc bucket |
| 2.x + InfluxQL | Database, HTTP header Authorization | `Token <API_TOKEN>` và DBRP mapping |
| 3.x + SQL | Database, Token | Token có quyền đọc database |
| 3.x + InfluxQL | Database, User, Password | User là chuỗi không rỗng; Password là database token |

### 4.1 Phân biệt credential của Grafana và InfluxDB

Có hai hệ thống quyền khác nhau:

- Tài khoản Grafana quản lý ai được tạo datasource, sửa dashboard và xem panel.
- Credential InfluxDB quyết định datasource có được đọc database/bucket hay không.

Người dùng có quyền xem dashboard trong Grafana không tự động có quyền query InfluxDB trực tiếp. Với datasource dùng backend/proxy, Grafana thực hiện truy vấn bằng credential đã lưu trong datasource; quyền đọc tại InfluxDB vẫn được kiểm tra theo token hoặc username/password đó.

### 4.2 Nguyên tắc least privilege

Tạo credential chỉ có quyền đọc database/bucket mà dashboard cần. Không dùng admin token cho mọi datasource, không dùng token ingest của Telegraf nếu chỉ cần đọc và không tái sử dụng token production trong môi trường development.

Tách credential theo môi trường và workload giúp giới hạn tác động khi token bị lộ. Nếu Grafana chỉ đọc telemetry, token không cần quyền ghi hoặc quản trị database.

## 5. Tạo datasource trong giao diện Grafana

### 5.1 Điều kiện trước khi cấu hình

Chuẩn bị trước:

1. InfluxDB server đang chạy và endpoint có thể truy cập từ Grafana.
2. Product/edition và phiên bản InfluxDB đã xác định.
3. Database hoặc bucket cần truy vấn.
4. Query language tương thích với server.
5. Credential có quyền đọc dữ liệu.
6. CA certificate hoặc client certificate nếu server dùng TLS nội bộ/mTLS.
7. Với InfluxDB 2.x + InfluxQL, DBRP mapping đã được tạo.

Người thực hiện cần quyền Administrator trong Grafana để tạo datasource.

### 5.2 Các bước trong UI

1. Mở Grafana.
2. Chọn **Connections → Data sources** hoặc **Connections → Add new connection** tùy phiên bản UI.
3. Tìm và chọn **InfluxDB**.
4. Chọn **Add new data source**.
5. Đặt tên dễ nhận biết, ví dụ `InfluxDB-Prod-SQL`.
6. Nhập URL đầy đủ, gồm protocol, hostname và port.
7. Chọn Product đúng thế hệ/edition.
8. Chọn Query language phù hợp.
9. Điền các trường Database settings xuất hiện theo language đã chọn.
10. Mở Auth and TLS/SSL Settings nếu cần Basic auth, CA cert hoặc client certificate.
11. Nhấn **Save & test**.
12. Sau khi test thành công, mở **Explore**, chọn datasource và chạy một truy vấn có time range ngắn.

Không đổi tên datasource trước khi lưu cấu hình lần đầu nếu URL vẫn còn trống. Grafana có thể kiểm tra toàn bộ cấu hình và trả lỗi vì datasource chưa có URL.

### 5.3 URL và port

URL phải chứa giao thức:

- InfluxDB 1.x/2.x thường dùng `http://<host>:8086` hoặc HTTPS.
- InfluxDB 3 Core thường dùng `http://<host>:8181` hoặc HTTPS theo cấu hình server.
- InfluxDB Cloud dùng URL vùng/region được nhà cung cấp cấp, không thay bằng địa chỉ localhost.

Port mặc định phổ biến của API InfluxDB 1.x/2.x là 8086. InfluxDB 3 Core thường dùng 8181. Không sao chép port từ ví dụ nếu deployment của bạn đã thay đổi port hoặc đặt reverse proxy.

## 6. Cấu hình Grafana với InfluxDB 3 Core

InfluxDB 3 Core có một lưu ý về giao diện Grafana. Hướng dẫn hiện hành của InfluxData yêu cầu Grafana **12.2 trở lên** và bật feature flag `newInfluxDSConfigPageDesign` để dùng giao diện datasource mới có SQL support.

Trên Grafana self-hosted, cấu hình feature flag trong `grafana.ini`:

```ini
[feature_toggles]
enable = newInfluxDSConfigPageDesign
```

Khởi động lại Grafana sau khi thay đổi cấu hình nếu deployment yêu cầu. Trên Windows, file thường nằm trong thư mục `conf` của Grafana; Linux package thường dùng `/etc/grafana/grafana.ini`.

### 6.1 Product selection

Trong UI hiện hành, danh sách Product chưa có mục InfluxDB 3 Core riêng. Theo hướng dẫn InfluxData, chọn **InfluxDB Enterprise 3.x** để cấu hình datasource cho Core, sau đó chọn SQL hoặc InfluxQL.

### 6.2 SQL connection

Thiết lập:

| Trường | Giá trị |
|---|---|
| URL | URL InfluxDB 3 Core, ví dụ HTTPS trên port 8181 |
| Product | InfluxDB Enterprise 3.x |
| Query language | SQL |
| Database | Tên database InfluxDB 3 |
| Token | Token có quyền đọc database; hướng dẫn InfluxDB 3 Core hiện dùng admin token có quyền đọc database |

SQL của Grafana dùng Flight SQL qua gRPC. Với InfluxDB 3 Core, giao thức này cần HTTP/2. Nếu Grafana kết nối qua HAProxy, nginx hoặc load balancer, proxy phải hỗ trợ HTTP/2 end-to-end cho đường gRPC.

Nếu server không bật TLS, mở Advanced Database Settings và bật **Insecure Connection** theo hướng dẫn datasource để cho phép gRPC không TLS. Đây là cấu hình cho kết nối không mã hóa; không nhầm nó với tùy chọn Skip TLS verify.

### 6.3 InfluxQL connection

Nếu chọn InfluxQL:

- Database: tên database.
- User: một chuỗi không rỗng; với Core có thể dùng giá trị nhận diện tùy chọn.
- Password: database token có quyền đọc database.
- HTTP Method: POST được khuyến nghị; GET có thể dùng khi phù hợp.

InfluxQL dùng HTTP/1.1, vì vậy không phụ thuộc yêu cầu HTTP/2 của Flight SQL. Đây có thể là lựa chọn tương thích khi reverse proxy hiện tại chưa hỗ trợ gRPC/HTTP2, nhưng cần cân nhắc khả năng truy vấn của InfluxQL trước khi chọn.

## 7. Auth, TLS và bảo vệ kết nối

### 7.1 No Authentication

Không xác thực chỉ phù hợp cho môi trường local hoặc môi trường thử nghiệm được cô lập. Grafana khuyến nghị dùng một phương thức xác thực cho datasource. Không để endpoint InfluxDB có thể truy cập qua mạng không tin cậy mà không có authentication.

### 7.2 Basic authentication

Basic auth dùng username/password. Nó phù hợp với InfluxDB 1.x khi server bật authentication. Không thay token của InfluxDB 2.x hoặc 3.x vào trường password Basic auth trừ khi API/compatibility mode của phiên bản đó yêu cầu rõ ràng.

### 7.3 API token

Token được nhập ở trường Token khi datasource language/product hỗ trợ token trực tiếp, ví dụ:

- InfluxDB 2.x + Flux.
- InfluxDB 3.x + SQL.

Với InfluxDB 2.x + InfluxQL, Grafana provisioning thường đặt header name là `Authorization` và header value là `Token <API_TOKEN>`. Đây là header theo v1 compatibility API.

Với InfluxDB 3 Core + InfluxQL, password là database token; user chỉ cần giá trị không rỗng. Không hoán đổi quy tắc token giữa Flux, InfluxQL và SQL.

### 7.4 CA certificate và TLS client authentication

Khi InfluxDB dùng chứng chỉ do CA nội bộ ký, cấu hình CA certificate trong Auth and TLS/SSL Settings để Grafana xác minh server. Nếu InfluxDB yêu cầu mutual TLS, bật TLS client auth và cung cấp:

- Server name.
- Client certificate.
- Client key.

Grafana mã hóa và lưu các chứng chỉ TLS trong database của Grafana. Chỉ dùng chứng chỉ client đã được cấp cho workload Grafana.

### 7.5 Skip TLS verify

Skip TLS verify bỏ qua bước xác minh chứng chỉ server. Nó có thể giúp chẩn đoán nhanh môi trường thử nghiệm dùng self-signed certificate, nhưng làm giảm bảo vệ trước man-in-the-middle. Không dùng tùy chọn này như giải pháp production; cài CA certificate đúng cách.

## 8. Truy vấn và macro theo từng language

Grafana thay macro bằng time range, interval và lựa chọn dashboard hiện hành. Luôn giới hạn truy vấn theo khoảng thời gian đang xem; tránh query toàn bộ retention period trong panel hiển thị một biểu đồ nhỏ.

### 8.1 InfluxQL trong dashboard

Ví dụ lấy nhiệt độ trung bình theo thiết bị:

```sql
SELECT mean("temperature_c")
FROM "env_sensor"
WHERE $timeFilter
  AND "site" = 'hcm'
GROUP BY time($__interval), "device_id"
fill(null)
```

Trong raw query mode, cần có `WHERE $timeFilter`. Khi group theo thời gian, dùng aggregation phù hợp và `GROUP BY time($__interval)` để giảm số điểm trả về. Nếu bỏ time filter hoặc group time trên khoảng dữ liệu lớn, InfluxDB có thể trả về rất nhiều point khiến browser hoặc panel chậm.

Với multi-value dashboard variable trong InfluxQL, Grafana có thể nội suy danh sách thành regular expression. Dùng toán tử `=~` và regex tương ứng thay vì so sánh `=` với một chuỗi đơn.

### 8.2 Flux trong dashboard

Ví dụ cho InfluxDB 2.x:

```flux
from(bucket: v.defaultBucket)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r["_measurement"] == "env_sensor")
  |> filter(fn: (r) => r["_field"] == "temperature_c")
  |> filter(fn: (r) => r["site"] == "hcm")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> yield(name: "mean")
```

Các biến quan trọng:

| Biến | Ý nghĩa |
|---|---|
| `v.timeRangeStart` | Thời điểm bắt đầu time range đang chọn |
| `v.timeRangeStop` | Thời điểm kết thúc time range |
| `v.windowPeriod` | Khoảng tổng hợp Grafana tính từ time range và độ rộng panel |
| `v.defaultBucket` | Default Bucket trong datasource |
| `v.organization` | Organization trong datasource |

Flux chỉ dùng cho product hỗ trợ Flux. Không dùng query này với InfluxDB 3 Core, OSS 3.x hoặc Enterprise 3.x.

### 8.3 SQL trong dashboard InfluxDB 3

Ví dụ tổng hợp theo khoảng thời gian do Grafana tính:

```sql
SELECT
  $__dateBin(time) AS time,
  site,
  mean(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE $__timeFilter(time)
  AND site = 'hcm'
GROUP BY $__dateBin(time), site
ORDER BY time
```

Các macro thường dùng:

| Macro | Tác dụng |
|---|---|
| `$__timeFrom` | Bắt đầu time range hiện tại |
| `$__timeTo` | Kết thúc time range hiện tại |
| `$__timeFilter(time)` | Tạo điều kiện lọc time range trên cột time |
| `$__interval` | Khoảng thời gian Grafana tính toán |
| `$__dateBin(time)` | Gom timestamp theo interval hiện tại bằng date_bin |
| `$__timeGroup(time)` | Nhóm theo interval thời gian |

Để hiển thị dạng Time series, SELECT phải trả về cột timestamp. Với InfluxDB 3, nên chọn rõ cột `time` trong query; Grafana dựa vào cột này để đặt điểm trên trục thời gian.

### 8.4 Format kết quả

SQL editor có hai format chính:

- **Time series:** dùng cho biểu đồ theo thời gian; kết quả phải có cột timestamp.
- **Table:** dùng cho kết quả dạng bảng, báo cáo tổng hợp hoặc danh sách không cần trục thời gian.

Với InfluxQL, query editor hỗ trợ Time series, Table hoặc Logs. Kiểm tra Format nếu truy vấn chạy thành công nhưng panel không hiển thị như mong đợi.

## 9. Save & test và kiểm tra trong Explore

Sau khi nhập URL, language, database/bucket và credential, nhấn **Save & test**.

Thông báo thành công phụ thuộc language:

| Language | Thông báo thành công thường gặp |
|---|---|
| Flux | `datasource is working. X buckets found` |
| InfluxQL | `datasource is working. X measurements found` |
| SQL | `OK` |

Sau khi Save & test thành công:

1. Mở **Explore**.
2. Chọn datasource vừa tạo.
3. Chọn time range ngắn, ví dụ Last 15 minutes.
4. Chạy một truy vấn đơn giản có time filter.
5. Xác nhận kết quả có timestamp, field và tag mong đợi.
6. Chuyển Format sang Time series và kiểm tra biểu đồ.
7. Mở Query inspector để xem query sau khi Grafana thay macro nếu kết quả khác dự kiến.

Save & test xác nhận một phần cấu hình và khả năng truy cập. Nó không chứng minh mọi dashboard query đều đúng schema, có đủ quyền cho mọi table hoặc có hiệu năng tốt với time range lớn.

## 10. Provision datasource bằng YAML

Provisioning phù hợp khi Grafana được triển khai bằng Docker, Kubernetes, Helm hoặc cấu hình hạ tầng dưới dạng mã. File YAML giúp tạo cùng một datasource giữa development, staging và production.

Grafana khuyến nghị đặt tên database trong `jsonData.dbName`; trường provisioning `database` cũ đã deprecated. Credential nhạy cảm đặt trong `secureJsonData`, không đặt token trong `jsonData`.

### 10.1 InfluxDB 3.x với SQL

Ví dụ datasource SQL:

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Prod-SQL
    type: influxdb
    access: proxy
    url: https://influxdb.example.internal:8181
    jsonData:
      version: SQL
      dbName: telemetry
      httpMode: POST
      insecureGrpc: false
    secureJsonData:
      token: $INFLUXDB_GRAFANA_READ_TOKEN
```

Biến INFLUXDB_GRAFANA_READ_TOKEN phải được cung cấp cho tiến trình Grafana qua secret manager hoặc môi trường triển khai. Không ghi token thật vào file được commit. Khi server không TLS, chỉ bật insecure gRPC theo cấu hình và chính sách mạng đã phê duyệt.

### 10.2 InfluxDB 2.x với Flux

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Stage-Flux
    type: influxdb
    access: proxy
    url: https://influxdb-stage.example.internal:8086
    jsonData:
      version: Flux
      organization: operations
      defaultBucket: telemetry
    secureJsonData:
      token: $INFLUXDB_STAGE_READ_TOKEN
```

Flux cần Organization, Default Bucket và token. Token phải có quyền đọc bucket tương ứng.

### 10.3 InfluxDB 2.x với InfluxQL

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Stage-InfluxQL
    type: influxdb
    access: proxy
    url: https://influxdb-stage.example.internal:8086
    jsonData:
      dbName: telemetry
      httpHeaderName1: Authorization
    secureJsonData:
      httpHeaderValue1: Token $INFLUXDB_STAGE_READ_TOKEN
```

Đảm bảo DBRP mapping trỏ database/retention policy tương ứng tới bucket cần đọc. Không có DBRP mapping hợp lệ, InfluxQL query có thể không tìm thấy dữ liệu dù Flux vẫn chạy.

### 10.4 InfluxDB 1.x với InfluxQL

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Legacy
    type: influxdb
    access: proxy
    url: https://influxdb-legacy.example.internal:8086
    user: grafana_reader
    jsonData:
      dbName: telemetry
      httpMode: POST
    secureJsonData:
      password: $INFLUXDB_V1_READER_PASSWORD
```

Dùng username/password có quyền đọc database. Nếu InfluxDB 1.x tắt authentication, có thể không cần credential, nhưng không nên mở datasource không xác thực trên mạng production.

## 11. Bảo vệ dữ liệu và phạm vi quyền datasource

### 11.1 Database setting không phải ranh giới bảo mật

Tên database trong datasource giúp chọn database mặc định cho truy vấn; nó không tự động cấm query truy cập database khác. Một số cú pháp InfluxQL có thể chỉ định database khác trực tiếp trong query. Do đó, phải dựa vào quyền token/user ở InfluxDB để bảo vệ dữ liệu.

### 11.2 Tách datasource theo quyền

Một số mô hình hữu ích:

- Datasource dashboard vận hành: token chỉ đọc database telemetry.
- Datasource dashboard ứng dụng: token chỉ đọc database application metrics.
- Datasource quản trị: chỉ cấp cho nhóm quản trị, không dùng trong dashboard phổ thông.
- Datasource staging: credential riêng, không tái sử dụng token production.

Không dùng datasource có quyền write/admin chỉ để hiển thị dashboard.

### 11.3 Lưu secret

- Trong UI, nhập token vào trường Token hoặc Secure JSON field tương ứng.
- Trong provisioning, đặt credential ở `secureJsonData`.
- Dùng secret manager hoặc biến môi trường khi triển khai.
- Không đưa token vào URL, query, dashboard variable, annotation hoặc log.
- Rotate token và cập nhật datasource theo quy trình khi credential bị thu hồi.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Plugin health check failed | Datasource chưa đủ trường hoặc Grafana không tới được server | Kiểm tra URL, protocol, port và log Grafana |
| Failed to connect | DNS, firewall, InfluxDB dừng hoặc URL sai | Kiểm tra kết nối từ chính Grafana server/container |
| URL not configured | URL trống hoặc bị xóa | Nhập URL đầy đủ gồm http/https và port |
| 401 Unauthorized | Token/password sai, thiếu hoặc hết hạn | Kiểm tra credential và rotation; xác minh token có đúng loại cho language |
| 403 Forbidden | Credential hợp lệ nhưng không có quyền đọc | Cấp quyền đọc database/bucket; kiểm tra organization và DBRP nếu dùng InfluxQL v2 |
| Unknown influx version | Chọn sai query language hoặc product | Đối chiếu product matrix, chọn lại Flux/InfluxQL/SQL |
| InfluxQL v2 không tìm thấy measurement | Thiếu hoặc sai DBRP mapping | Kiểm tra mapping database/retention policy tới bucket |
| x509 certificate signed by unknown authority | Grafana không tin CA của InfluxDB | Cài CA certificate; chỉ dùng Skip TLS verify để chẩn đoán ngắn hạn |
| context deadline exceeded | Query quá nặng, mạng chậm hoặc server quá tải | Rút ngắn time range, giảm cardinality/result set, tăng timeout có kiểm soát |
| SQL query InfluxDB 3 thất bại qua proxy | Proxy không chuyển tiếp HTTP/2/gRPC | Cấu hình HTTP/2 end-to-end hoặc dùng InfluxQL khi phù hợp |
| SQL test OK nhưng panel trống | Query thiếu time range, sai table/field hoặc sai database | Mở Explore, kiểm tra schema và query inspector |
| SQL panel không có trục thời gian | Kết quả thiếu cột time hoặc format sai | SELECT time và chọn Format = Time series |
| Dashboard tải quá lâu | Raw query trả quá nhiều điểm | Dùng time filter, aggregate, group/window và LIMIT phù hợp |

### 12.1 Phân biệt 401 và 403

- **401:** server không chấp nhận credential hoặc request thiếu credential. Kiểm tra token, password, header và thời hạn.
- **403:** credential được nhận diện nhưng không có quyền trên resource. Kiểm tra read permission của database/bucket và organization.

Không tạo token admin mới ngay khi thấy 401. Trước tiên xác nhận URL, language và loại credential; lỗi cấu hình thường không được giải quyết bằng cách tăng quyền.

### 12.2 Lỗi TLS

Nếu dùng self-signed certificate hoặc CA nội bộ, cài CA certificate trong datasource. Nếu server yêu cầu client certificate, cấu hình TLS client auth. Skip TLS verify bỏ xác minh danh tính server và không phù hợp production.

### 12.3 Lỗi timeout

Timeout có thể do query không có time filter, truy vấn quá nhiều series hoặc database đang chịu tải. Trước khi tăng timeout, xem query inspector, giảm time range, chọn ít column hơn, aggregate theo interval và kiểm tra server load. Alert evaluation cũng dùng timeout datasource; thay đổi timeout có thể ảnh hưởng cả dashboard và alert rule.

## 13. Dùng datasource cho dashboard và alert rule

Sau khi datasource được cấu hình đúng, cùng một kết nối có thể dùng trong:

- Dashboard panels.
- Explore.
- Template variables.
- Annotations.
- Grafana-managed alert rules.

Alert query phải trả về time-series data mà Grafana có thể đánh giá. Với InfluxQL, dùng aggregation và `GROUP BY time`; với Flux, dùng `aggregateWindow()`; với SQL, dùng `$__timeFilter` và `$__dateBin` để tạo các điểm thời gian có khoảng đều.

Không chọn ngôn ngữ khác chỉ để làm alert. Query language của alert phải tương thích với datasource và server giống như query của panel. Grafana-managed alert rule được đánh giá ở backend, không có dashboard context; vì vậy alert query không thể dùng template variables như `$site` hoặc `$region`. Nếu dashboard query đang dùng biến, hãy tạo query riêng cho alert với điều kiện cố định hoặc thiết kế rule theo từng series/tag dimension.

## 14. Quy trình triển khai datasource an toàn

Một quy trình triển khai có thể lặp lại:

1. Ghi nhận InfluxDB product, edition và version.
2. Chọn query language theo ma trận hỗ trợ.
3. Tạo credential read-only hoặc credential có phạm vi tối thiểu.
4. Xác minh URL và port từ network namespace của Grafana.
5. Cài CA/client certificate nếu cần.
6. Cấu hình datasource ở staging trước.
7. Nhấn Save & test và lưu kết quả kiểm tra.
8. Chạy truy vấn mẫu trong Explore với time range ngắn.
9. Kiểm tra SQL có cột time và format Time series; kiểm tra InfluxQL/Flux có time filter.
10. Provision bằng YAML cho môi trường triển khai ổn định.
11. Kiểm tra dashboard, alert rule và quyền folder/data source.
12. Theo dõi lỗi 401/403, timeout, latency và query volume sau khi phát hành.
13. Ghi lại owner, mục đích datasource, database được phép đọc và quy trình rotate token.

Nếu Grafana Cloud cần truy cập InfluxDB private, thêm PDC vào kế hoạch mạng trước khi tạo datasource. Không mở InfluxDB công khai chỉ để Grafana Cloud truy cập nếu có thể dùng private connection.

## 15. Bài tập tự kiểm tra

### Bài A — Chọn query language

Bạn kết nối InfluxDB OSS 2.x và muốn dùng bucket cùng Flux. Nên chọn language nào và cần điền trường gì?

**Đáp án:** Chọn Flux; điền URL, Organization, Default Bucket và API token có quyền đọc bucket.

### Bài B — InfluxQL với InfluxDB 2.x

Datasource InfluxQL trên InfluxDB 2.x trả về 0 measurements trong khi Flux query có dữ liệu. Cần kiểm tra gì?

**Đáp án:** Kiểm tra DBRP mapping, database/retention policy được cấu hình và Authorization header dạng Token kèm token hợp lệ.

### Bài C — InfluxDB 3 Core

Vì sao Grafana SQL query qua nginx có thể thất bại dù Save & test với InfluxQL thành công?

**Đáp án:** SQL dùng Flight SQL/gRPC và cần HTTP/2; proxy có thể chỉ chuyển HTTP/1.1. InfluxQL dùng HTTP/1.1 nên không gặp cùng yêu cầu này.

### Bài D — Xác thực

Datasource nhận 403 với token hợp lệ. Có nên thay bằng admin token ngay không?

**Đáp án:** Không. 403 thường là thiếu quyền trên database/bucket hoặc sai organization/DBRP. Cấp đúng quyền đọc và kiểm tra resource trước.

### Bài E — Flux và InfluxDB 3

Có thể dùng Flux query cũ của InfluxDB 2 trên InfluxDB 3 không?

**Đáp án:** Không. InfluxDB 3 không hỗ trợ Flux. Chuyển truy vấn sang SQL hoặc InfluxQL phù hợp.

### Bài F — SQL time series

Một SQL query trả dữ liệu nhưng Grafana không vẽ được trục thời gian. Cần kiểm tra điều gì?

**Đáp án:** Query phải SELECT cột time và Format phải là Time series. Có thể dùng `$__timeFilter(time)` để giới hạn time range.

### Bài G — Credential trong provisioning

Vì sao token đặt trong secureJsonData thay vì jsonData?

**Đáp án:** secureJsonData dành cho dữ liệu nhạy cảm và được Grafana lưu như secure field. jsonData dành cho cấu hình không bí mật như language, database và organization.

## 16. Checklist hoàn tất kết nối Grafana

- [ ] Đã xác định chính xác InfluxDB version, edition và product.
- [ ] Đã chọn query language có trong ma trận hỗ trợ.
- [ ] Flux chỉ được chọn khi server hỗ trợ Flux.
- [ ] InfluxQL với InfluxDB 2.x có DBRP mapping hợp lệ.
- [ ] URL gồm protocol, hostname và port mà Grafana server truy cập được.
- [ ] Product và query language khớp nhau.
- [ ] Database hoặc bucket được chọn đúng.
- [ ] Credential có quyền đọc đúng resource.
- [ ] InfluxDB 1.x dùng username/password theo cấu hình server.
- [ ] InfluxDB 2.x Flux dùng organization, bucket và token.
- [ ] InfluxDB 2.x InfluxQL dùng Authorization Token header và DBRP.
- [ ] InfluxDB 3.x SQL dùng database và token đọc; proxy hỗ trợ HTTP/2.
- [ ] TLS CA/client certificate được cấu hình khi cần.
- [ ] Không dùng Skip TLS verify trong production.
- [ ] Token được lưu trong secureJsonData hoặc secret manager.
- [ ] Save & test thành công.
- [ ] Explore chạy được truy vấn mẫu.
- [ ] SQL time-series query có cột time và đúng format.
- [ ] Query có time filter và aggregation phù hợp.
- [ ] Dashboard và alert rule dùng cùng language tương thích.
- [ ] Có kế hoạch rotate token và theo dõi lỗi datasource.

## 17. Kết luận

Kết nối Grafana với InfluxDB đòi hỏi chọn đúng ba yếu tố cùng lúc: endpoint có thể truy cập, query language được server hỗ trợ và credential đúng với API đang dùng. InfluxDB 1.x chủ yếu dùng InfluxQL với username/password; InfluxDB 2.x thường dùng Flux với organization, bucket và token, hoặc InfluxQL qua v1 compatibility API cùng DBRP mapping; InfluxDB 3.x dùng SQL hoặc InfluxQL, không dùng Flux.

Với InfluxDB 3 Core, cần chú ý phiên bản Grafana, feature flag giao diện datasource, lựa chọn Product trong UI và yêu cầu HTTP/2 của Flight SQL khi đi qua proxy. Sau Save & test, hãy xác minh bằng Explore và truy vấn có time range trước khi dùng datasource trong dashboard hoặc alert rule. Lưu token bằng secure field, cấp quyền đọc tối thiểu, xác minh TLS và theo dõi lỗi 401/403, timeout cùng latency để datasource vận hành ổn định.

### Tài liệu chính thức

- [Grafana — InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/).
- [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/).
- [Grafana — InfluxDB query editor](https://grafana.com/docs/grafana/latest/datasources/influxdb/query-editor/).
- [Grafana — Troubleshoot InfluxDB data source issues](https://grafana.com/docs/grafana/latest/datasources/influxdb/troubleshooting/).
- [Grafana — InfluxDB template variables](https://grafana.com/docs/grafana/latest/datasources/influxdb/template-variables/).
- [Grafana — InfluxDB alerting](https://grafana.com/docs/grafana/latest/datasources/influxdb/alerting/).
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [InfluxDB 3 Core — Use Grafana to visualize data](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/).
- [InfluxDB 1.x — Use Grafana](https://docs.influxdata.com/influxdb/v1/tools/grafana/).
- [InfluxDB Cloud TSM — Use Grafana](https://docs.influxdata.com/influxdb/cloud/tools/grafana/).
