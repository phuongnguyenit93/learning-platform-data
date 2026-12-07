# Ngăn lộ token, dữ liệu nhạy cảm trong log và dashboard

> **Chương:** Bảo mật  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Bảo vệ credentials và dữ liệu quan sát trong InfluxDB 1.x, 2.x, 3 Core/Enterprise, Telegraf và Grafana. Bài tập trung vào token, phân quyền, TLS, secret stores, access/query logs, dashboard access và quy trình xử lý khi secret bị lộ.

## 1. Mục tiêu bảo mật và mô hình đe dọa

Một hệ thống time-series thường thu thập dữ liệu từ nhiều máy chủ, ứng dụng, cảm biến và thiết bị công nghiệp. Dữ liệu đi qua nhiều thành phần trước khi xuất hiện trên dashboard:

~~~mermaid
flowchart LR
    A["Thiết bị / ứng dụng"] --> B["Telegraf / SDK"]
    B --> C["InfluxDB"]
    C --> D["Grafana datasource"]
    D --> E["Dashboard / Alert"]
    B --> F["Application logs"]
    C --> G["Server / access / query logs"]
    D --> H["Grafana logs / exports"]
    F --> I["Log platform"]
    G --> I
    H --> I
~~~

Mỗi chặng có thể làm lộ hai nhóm thông tin:

- **Thông tin xác thực:** API token, operator token, username/password, client private key, webhook secret, cookie, session token.
- **Dữ liệu nhạy cảm:** tên người dùng, email, vị trí, mã tài sản, mã thiết bị có thể liên kết tới cá nhân, địa chỉ IP nội bộ, trạng thái sản xuất, thông số quy trình, dữ liệu vận hành hoặc thông tin khách hàng.

Các đường lộ phổ biến:

1. Token được commit vào Git, file cấu hình, Docker image hoặc script triển khai.
2. Token xuất hiện trong command-line arguments, shell history, environment dump hoặc log debug.
3. HTTP access log lưu URL có query string chứa password/token hoặc câu truy vấn chứa dữ liệu riêng tư.
4. Ứng dụng log toàn bộ request header, cấu hình client hoặc object có trường token.
5. Grafana lưu token trong jsonData, dashboard variable, annotation hoặc query text.
6. Người dùng có quyền xem dashboard nhưng cũng có thể truy vấn datasource trực tiếp.
7. Dashboard export, CSV, screenshot, alert notification hoặc link chia sẻ chứa dữ liệu vượt quá mục đích ban đầu.
8. Backup, log archive hoặc file secret có quyền đọc quá rộng.

Mục tiêu không chỉ là che token trên giao diện. Cần giới hạn quyền ở InfluxDB, cấp secret an toàn cho từng workload, bảo vệ đường truyền, giảm dữ liệu nhạy cảm được thu thập, và kiểm soát ai có thể truy vấn hoặc xuất dữ liệu.

## 2. Phân loại dữ liệu trước khi thiết kế

Hãy xác định loại dữ liệu trước khi chọn tag, field, log hoặc dashboard.

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Secret xác thực | API token, password, private key, webhook key | Không ghi vào measurement, tag, field, query, dashboard hoặc log |
| Dữ liệu định danh trực tiếp | Họ tên, email, số điện thoại, mã khách hàng | Không thu thập nếu không cần cho vận hành; nếu cần, tách kho nghiệp vụ và dùng ID thay thế |
| Dữ liệu có thể tái định danh | IP, vị trí, serial number, device ID gắn với cá nhân | Đánh giá khả năng liên kết, giới hạn người đọc và thời gian lưu |
| Dữ liệu vận hành nội bộ | Hostname, site, line sản xuất, trạng thái máy | Phân quyền theo nhóm và môi trường |
| Metrics tổng hợp | CPU trung bình, tỷ lệ lỗi, nhiệt độ theo phút | Thường phù hợp với dashboard chia sẻ rộng hơn nếu không chứa định danh nhạy cảm |
| Metadata kỹ thuật | Query text, stack trace, request ID | Loại bỏ credential và payload nhạy cảm trước khi log |

Không coi một giá trị là vô hại chỉ vì nó không phải tên người. Ví dụ sensor_id có thể gắn với hồ sơ bệnh nhân hoặc địa chỉ nhà. Một mã thiết bị ngẫu nhiên vẫn có thể là dữ liệu cá nhân nếu hệ thống khác có bảng ánh xạ tới chủ sở hữu.

### 2.1. Nguyên tắc tối thiểu hóa dữ liệu

Trước khi ghi một field hoặc tag, trả lời:

- Có cần dữ liệu này để vận hành, cảnh báo hoặc phân tích không?
- Có thể thay bằng mã giả danh hoặc nhóm tổng hợp không?
- Có cần giữ độ chính xác đầy đủ hay chỉ cần bucket thời gian/giá trị làm tròn?
- Ai cần xem dữ liệu thô? Ai chỉ cần số tổng hợp?
- Thời gian lưu có phù hợp với mục đích không?
- Dữ liệu có được xuất sang log, dashboard, alert hoặc hệ thống BI khác không?

Không dùng InfluxDB làm kho bí mật. Tag và field đều có thể được truy vấn; field không phải nơi an toàn để cất token chỉ vì nó không tham gia index như tag.

## 3. Phân quyền khác nhau giữa các thế hệ InfluxDB

Mô hình xác thực và quyền hạn thay đổi theo thế hệ. Không sao chép cách tạo token giữa các phiên bản.

| Phiên bản | Cơ chế chính | Cấp quyền | Lưu ý bảo mật |
| --- | --- | --- | --- |
| InfluxDB 1.x | Username/password, HTTP authentication | READ/WRITE/ALL theo database; admin có quyền rộng | Auth chỉ bảo vệ HTTP API; một số input protocol khác không được xác thực |
| InfluxDB 2.x | API token | Operator, All Access, Read/Write theo bucket | Token hash mặc định từ 2.9.0 |
| InfluxDB 3 Core | Token authorization | Operator và named admin token, đều có toàn quyền | Không có database resource token như Enterprise |
| InfluxDB 3 Enterprise | Admin token và resource token | Database token read/write; system token read-only | Có thể giới hạn token theo database/system resource |

Với InfluxDB 3 Core, cần đặc biệt chú ý: tài liệu Core hiện mô tả operator token và named admin token; cả hai đều có quyền quản trị toàn hệ thống. Database token và system token là resource token của InfluxDB 3 Enterprise. Nếu triển khai Core cần chia quyền đọc/ghi theo từng database cho các workload không cùng mức tin cậy, không giả định có thể tạo token scoped như Enterprise.

## 4. InfluxDB 1.x: bật HTTP authentication và giới hạn quyền theo database

InfluxDB 1.x dùng tài khoản và mật khẩu. Nếu HTTP authentication bị tắt, mọi request HTTP có thể truy cập dữ liệu mà không cần credential.

Trong file cấu hình, phần HTTP cần được rà soát:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/influxdb.pem"
  write-tracing = false
  pprof-enabled = true
  pprof-auth-enabled = true
  ping-auth-enabled = true
~~~

Ý nghĩa:

- auth-enabled = true yêu cầu credential cho HTTP API.
- https-enabled = true bật HTTPS; certificate phải hợp lệ và được quản lý an toàn.
- Nếu bật profiling, cần bảo vệ các endpoint profiling bằng xác thực.
- Không bật write tracing trong production nếu không có lý do chẩn đoán rõ ràng.

Tạo tài khoản riêng cho từng workload thay vì dùng admin:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD 'REPLACE_FROM_SECRET_STORE';
GRANT WRITE ON "telemetry" TO "telegraf_writer";

CREATE USER "grafana_reader" WITH PASSWORD 'REPLACE_FROM_SECRET_STORE';
GRANT READ ON "telemetry" TO "grafana_reader";
~~~

Đây là ví dụ minh họa cho InfluxDB 1.x; mật khẩu phải được cấp lúc triển khai từ secret store, không commit chuỗi mẫu vào repository.

Quyền READ/WRITE được cấp theo database. Tài khoản admin có quyền rộng trên tất cả database và các thao tác quản trị. Không dùng tài khoản admin trong Telegraf, Grafana hoặc ứng dụng chỉ cần ghi/đọc dữ liệu.

### 4.1. Giới hạn quan trọng của authentication trong 1.x

InfluxDB 1.x tài liệu hóa authentication ở phạm vi HTTP request. Một số service endpoint/plugin protocol như Graphite hoặc collectd không được bảo vệ bởi cùng cơ chế HTTP authentication. Nếu bật các listener này:

- Chỉ bind vào interface/mạng riêng cần thiết.
- Dùng firewall hoặc network policy giới hạn nguồn kết nối.
- Tắt listener không sử dụng.
- Không đưa endpoint thu thập không xác thực ra Internet hoặc mạng người dùng.
- Nếu cần xác thực cho protocol ngoài HTTP, đặt một lớp gateway/proxy phù hợp trước listener.

Authentication HTTP không thay thế network segmentation.

## 5. InfluxDB 2.x: token theo bucket và token hashing

InfluxDB 2.x dùng API token để xác thực request. Token gắn với user/organization và quyền trên tài nguyên.

Các loại thường gặp:

- **Operator token:** quyền quản trị rộng trên mọi organization.
- **All Access token:** đọc/ghi toàn bộ tài nguyên trong một organization.
- **Read/Write token:** chỉ đọc, chỉ ghi hoặc cả hai trên bucket được chọn.

Ví dụ tạo token ghi cho một bucket:

~~~bash
influx auth create \
  --org factory-ops \
  --write-bucket BUCKET_ID \
  --description "telegraf-writer"
~~~

Token đọc cho Grafana:

~~~bash
influx auth create \
  --org factory-ops \
  --read-bucket BUCKET_ID \
  --description "grafana-reader"
~~~

Thay BUCKET_ID bằng ID bucket thực tế. Lưu token ngay khi lệnh tạo trả về; token chỉ hiển thị cho người tạo tại thời điểm phát hành. Không lưu token trong shell script được commit.

### 5.1. Token hashing từ InfluxDB OSS 2.9.0

InfluxDB OSS 2.9.0 trở lên bật token hashing trên đĩa theo mặc định. Token cũ được chuyển sang dạng hash ở lần khởi động đầu tiên với hashing bật; chuỗi token gốc không thể lấy lại từ database sau khi chuyển đổi.

| Phiên bản InfluxDB OSS 2.x | Token hashing |
| --- | --- |
| 2.9.0 trở lên | Bật mặc định |
| 2.8.x | Có hỗ trợ, tắt mặc định |
| 2.7 trở xuống | Không hỗ trợ |

Trước lần khởi động đầu tiên của 2.9.0:
- Xác nhận mọi workload cần token nào.
- Lưu các token còn dùng trong secret manager.
- Đảm bảo token operator cần cho restore/backup cũng được quản lý.
- Kiểm tra runbook phục hồi và quy trình đổi token.

Sau khi token đã được hash, nếu mất chuỗi token, hãy tạo token thay thế và cập nhật client. Không tìm cách khôi phục plaintext từ file database. Việc tắt hashing sau khi token đã hash không làm token cũ trở lại dạng plaintext.

## 6. InfluxDB 3 Core và Enterprise: không nhầm admin token với database token

InfluxDB 3 Core bật token authorization mặc định. Token đầu tiên là operator token có tên _admin; các named admin token cũng có toàn quyền.

Các token admin:
- Có thể quản lý token khác.
- Có quyền trên các hành động và API của server.
- Không phù hợp để cấp cho một dashboard viewer hoặc một agent chỉ cần ghi telemetry.
- Phải được bảo vệ như credential quản trị hệ thống.

Core hỗ trợ operator token và named admin token. Named admin token có thể được đặt expiration và thu hồi; operator token có cơ chế riêng để regenerate. Chuỗi token chỉ được hiển thị khi tạo.

InfluxDB 3 Enterprise bổ sung resource token:

- **Database token:** quyền read, write hoặc cả hai trên database cụ thể.
- **System token:** quyền đọc một số endpoint thông tin hệ thống như health, metrics hoặc ping.

Ví dụ tạo token chỉ ghi vào database trong Enterprise:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
~~~

Ví dụ token chỉ đọc:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
~~~

Cú pháp trên dành cho resource token của Enterprise. Không dùng các lệnh này như thể InfluxDB 3 Core có database token. Trong Core, chỉ admin token được tài liệu hóa; nếu một dịch vụ hoặc datasource dùng token Core thì credential đó có quyền rộng hơn nhiều so với nhiệm vụ đọc/ghi thông thường.

### 6.1. Không tắt authentication để “cho Grafana truy cập dễ hơn”

Tùy chọn --without-auth của InfluxDB 3 Core vô hiệu hóa authentication cho toàn bộ server actions, CLI và HTTP API. Khi đó request không cần token.

Chỉ dùng chế độ không xác thực trong môi trường local cô lập, không chứa dữ liệu thật và không có kết nối mạng không tin cậy. Không dùng nó làm giải pháp cho lỗi token, lỗi datasource hoặc cấu hình Grafana.

## 7. Cấp token đúng nhiệm vụ và vòng đời credential

Mỗi workload nên có một danh tính riêng:

| Workload | Quyền cần thiết | Không nên cấp |
| --- | --- | --- |
| Telegraf writer | WRITE vào bucket/database cần ghi | Operator, admin, quyền đọc dữ liệu không cần thiết |
| Grafana datasource | READ vào tập dữ liệu dashboard cần hiển thị | WRITE, token quản trị |
| Ứng dụng query | READ vào bucket/database cần đọc | Toàn quyền organization/server |
| Job quản trị | Quyền quản trị cần cho tác vụ cụ thể | Dùng chung credential với ứng dụng runtime |
| Health checker | Chỉ quyền gọi health/metrics cần thiết | Token writer/admin dùng chung nếu có system token riêng |

Thực hành tốt:

1. Đặt tên token theo workload, môi trường, quyền và chủ sở hữu.
2. Cấp đúng tài nguyên và action tối thiểu.
3. Đặt expiration nếu phiên bản/edition hỗ trợ và quy trình có thể tự động rotate.
4. Ghi lại token ID/name, ngày tạo, ngày hết hạn và nơi sử dụng; không ghi plaintext token.
5. Phân biệt token của dev, test, staging và production.
6. Không chia sẻ cùng một token giữa Telegraf, Grafana và nhiều ứng dụng.
7. Kiểm tra token còn dùng ở đâu trước khi thu hồi.
8. Có quy trình phát hành token mới, cập nhật client, xác minh và thu hồi token cũ.

Không ghi token vào ticket, chat, email, ảnh chụp màn hình hoặc tài liệu hướng dẫn. Khi cần hỗ trợ, chia sẻ token name/ID, thời điểm lỗi, status code và request ID; không gửi secret.

## 8. Truyền token an toàn qua HTTP và TLS

Đối với API hiện đại, ưu tiên gửi token trong HTTP Authorization header:

- InfluxDB 2.x: Authorization: Token ...
- InfluxDB 3 Core API: Authorization: Bearer ...
- InfluxDB 3 compatibility endpoint v2: có thể dùng Authorization: Token ...
- InfluxDB 1.x: Basic authentication qua header khi phù hợp.

Ví dụ header minh họa:

~~~http
POST /api/v3/query_sql HTTP/1.1
Host: influxdb.example.internal:8181
Authorization: Bearer <TOKEN_FROM_SECRET_STORE>
Content-Type: application/json
~~~

Không đặt token hoặc password trong URL query string. URL thường bị ghi vào:
- HTTP access log của InfluxDB.
- Reverse proxy, ingress, load balancer.
- Browser history, link chia sẻ và monitoring.
- APM span hoặc exception khi log request URL.

InfluxDB 3 có query-string authentication để tương thích API v1, nhưng khả năng đó không làm query string trở thành nơi lưu credential an toàn. Dùng Authorization header thay thế.

### 8.1. Bật TLS

Với InfluxDB 3 Core, có thể cấu hình certificate và private key:

~~~bash
influxdb3 serve \
  --tls-cert /etc/influxdb3/tls/server.crt \
  --tls-key /etc/influxdb3/tls/server.key \
  --tls-minimum-version tls-1.2
~~~

InfluxDB 3 Core hỗ trợ mức tối thiểu tls-1.2 hoặc tls-1.3; mặc định được tài liệu hóa là TLS 1.2. Private key phải có owner và permission phù hợp để chỉ service account và quản trị viên được phép đọc.

Nếu TLS kết thúc ở reverse proxy:
- Bảo vệ đường truyền từ client tới proxy bằng TLS.
- Nếu proxy và InfluxDB đi qua host/mạng không cùng trust boundary, bảo vệ tiếp chặng proxy tới InfluxDB.
- Không tin header identity từ client bất kỳ; proxy phải loại bỏ header giả và tự thiết lập header được tin cậy.
- Không ghi Authorization header vào access log.
- Chỉ mở port InfluxDB cho proxy và workload được phép.

Không bật chế độ bỏ qua xác minh certificate trong production. Nếu dùng private CA, cài CA vào trust store của client thay vì tắt kiểm tra TLS.

## 9. Lưu token trong ứng dụng và SDK

Ứng dụng Spring Boot, Java, Python hoặc Go nên lấy secret từ secret manager, secret mount hoặc môi trường runtime do nền tảng triển khai cấp.

Các nguyên tắc:
- Không hard-code token trong source code hoặc test fixture.
- Không đặt token trong application.yaml được commit.
- Không truyền token bằng command-line argument nếu có thể tránh.
- Không in toàn bộ configuration object.
- Không log request headers, HTTP client options hoặc exception chứa Authorization.
- Không serialize token vào JSON event hoặc message queue.
- Không tạo một client mới với token admin cho từng request.

Với CLI InfluxDB 3, dùng environment variable INFLUXDB3_AUTH_TOKEN để CLI tự lấy token:

~~~bash
# INFLUXDB3_AUTH_TOKEN is injected by the service environment/secret manager.
influxdb3 query --database telemetry \
  "SELECT * FROM sensor_readings LIMIT 10"
~~~

Giá trị biến phải được cấp bởi secret manager hoặc service environment. Tránh gõ token trực tiếp sau --token vì command có thể xuất hiện trong shell history hoặc process listing.

### 9.1. Tránh log credential gián tiếp

Một số lỗi không in token trực tiếp nhưng vẫn làm lộ secret:

~~~java
// Không làm:
log.info("Influx configuration: {}", properties);
log.debug("Request headers: {}", request.headers());
log.error("Influx request failed: {}", fullRequestUrl, exception);
~~~

Hãy log metadata không nhạy cảm:

~~~java
log.info(
    "Influx write failed: database={}, operation={}, status={}, requestId={}",
    databaseName,
    "write",
    statusCode,
    requestId
);
~~~

Không log token prefix/suffix nếu không có nhu cầu kiểm toán được phê duyệt. Token name hoặc token ID thường đủ để xác định credential cần kiểm tra mà không lộ chuỗi bí mật.

## 10. Dùng Telegraf secret stores thay vì ghi token trong telegraf.conf

Telegraf hỗ trợ secret store plugins để lấy credentials từ OS keyring, Docker secrets, systemd credentials, encrypted files, HTTP secret store hoặc HashiCorp Vault tùy plugin và phiên bản.

Secret reference có dạng:

~~~text
@{store_id:secret_name}
~~~

Ví dụ dùng OS keyring:

~~~toml
[[secretstores.os]]
  id = "local_secrets"

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["https://influxdb.example.internal:8181"]
  token = "@{local_secrets:influxdb_writer}"
  database = "telemetry"
~~~

Giá trị influxdb_writer được quản lý trong secret store, không viết token thật vào file TOML. Telegraf resolve secret lúc runtime và bảo vệ secret trong bộ nhớ.

Không phải mọi option của mọi plugin đều hỗ trợ secret reference. Chỉ dùng cú pháp @{...} với option được plugin tài liệu hóa là secret-capable; nếu không, Telegraf có thể báo lỗi cấu hình.

### 10.1. Các secret store thường dùng

| Secret store | Phiên bản Telegraf tối thiểu theo tài liệu | Nơi lấy secret |
| --- | --- | --- |
| OS keyring | 1.25.0+ | Windows Credential Manager, Linux kernel keyring, macOS Keychain |
| JOSE | 1.25.0+ | File secret được bảo vệ bằng mã hóa |
| Docker | 1.27.0+ | Docker secrets mount tại /run/secrets |
| HTTP | 1.27.0+ | Secret service qua HTTP |
| OAuth2 | 1.28.0+ | Dịch vụ OAuth2 hỗ trợ client credentials |
| systemd | 1.29.0+ | systemd credentials |
| HashiCorp Vault | 1.37.0+ | Vault API |

Ví dụ Docker secrets:
- Tạo secret trong Docker/Swarm.
- Mount secret vào container Telegraf.
- Cấu hình secret store Docker theo plugin.
- Tham chiếu secret trong output plugin.
- Giới hạn quyền đọc /run/secrets cho container cần thiết.

Ví dụ systemd credentials:
- Cấp credential cho service bằng systemd.
- Chỉ service Telegraf được phép đọc credential trong thời gian chạy.
- Cấu hình secret store systemd với ID riêng.
- Không đưa token vào ExecStart= hoặc tham số dòng lệnh.

### 10.2. Dùng environment variable khi chưa có secret store

Telegraf hỗ trợ thay biến môi trường bằng cú pháp TOML:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["${INFLUX_HOST}"]
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN must be set}"
  database = "telemetry"
~~~

Biến môi trường phải được cấp cho tiến trình Telegraf bởi systemd, container orchestrator hoặc secret injection. Không lưu giá trị token trong file được commit.

Environment variable tốt hơn hard-code, nhưng vẫn có thể bị đọc bởi người có quyền truy cập process, container diagnostics hoặc environment dump. Với production, ưu tiên secret store chuyên dụng nếu có thể.

### 10.3. Memory locking

Telegraf khóa các memory page chứa secret để giảm nguy cơ bị swap ra đĩa. Hệ điều hành phải cho phép đủ locked memory; tài liệu Telegraf khuyến nghị kiểm tra giới hạn ulimit -l.

Nếu Telegraf cảnh báo locked-memory limit quá thấp:
- Tính số secret store/secret đang dùng.
- Tăng giới hạn cho service account theo yêu cầu triển khai.
- Không cấp quyền memory lock không cần thiết cho các process khác.
- Kiểm tra lại cảnh báo khi service khởi động.

## 11. Cấu hình Grafana datasource: secret phải nằm trong secureJsonData

Grafana datasource có hai nhóm cấu hình quan trọng:

- jsonData: cấu hình thông thường như URL, database, organization, query language.
- secureJsonData: password, token, API key và các secret được Grafana mã hóa trước khi lưu.

Không đặt token trong jsonData, dashboard JSON hoặc panel query. Tài liệu Grafana cảnh báo người dùng có quyền Viewer có thể đọc jsonData ở dạng rõ; secureJsonData được gửi lên server và mã hóa khi lưu.

Ví dụ provisioning InfluxDB 3 SQL:

~~~yaml
apiVersion: 1

datasources:
  - name: InfluxDB-v3
    type: influxdb
    access: proxy
    url: https://influxdb.example.internal:8181
    jsonData:
      version: SQL
      dbName: telemetry
      httpMode: POST
      insecureGrpc: false
    secureJsonData:
      token: $INFLUX_GRAFANA_TOKEN
~~~

Biến INFLUX_GRAFANA_TOKEN phải được secret manager hoặc deployment environment cấp cho Grafana. File provisioning chỉ chứa tham chiếu biến, không chứa plaintext token.

Ví dụ InfluxDB 2.x Flux:

~~~yaml
apiVersion: 1

datasources:
  - name: InfluxDB-v2
    type: influxdb
    access: proxy
    url: https://influxdb-v2.example.internal:8086
    jsonData:
      version: Flux
      organization: factory-ops
      defaultBucket: telemetry
    secureJsonData:
      token: $INFLUX_GRAFANA_TOKEN
~~~

Với InfluxDB 1.x hoặc InfluxQL compatibility, password hoặc Authorization header value cũng cần nằm trong secureJsonData, không đặt trong jsonData.

### 11.1. Bảo vệ provisioning files

Grafana mã hóa secure fields trong database sau khi provisioning, nhưng file provisioning vẫn là file trên đĩa. Vì vậy:

- Không ghi plaintext token vào provisioning YAML.
- Dùng biến môi trường hoặc secret injection.
- Giới hạn permission file và thư mục provisioning.
- Không in environment khi debug container.
- Không upload file provisioning có secret vào ticket.
- Không commit file render sau khi secret substitution đã diễn ra.
- Khi xoay token, cập nhật secret source và provisioning theo quy trình triển khai đã kiểm soát.

Không dùng dashboard variable để thay thế token datasource. Dashboard variable là dữ liệu giao diện/truy vấn, không phải secret store.

## 12. Phân quyền dashboard không tự giới hạn quyền truy vấn datasource

Đây là một điểm rất dễ cấu hình sai.

Folder permission trong Grafana kiểm soát ai xem/sửa dashboard, alert rule và tài nguyên thuộc folder. Tuy nhiên, quyền truy vấn datasource là một lớp riêng.

Theo mặc định, người dùng trong cùng Grafana organization có thể query datasource của organization, kể cả Viewer. Trong Grafana Enterprise và Grafana Cloud có thể cấu hình datasource permissions để giới hạn quyền query, edit, admin. Tính năng datasource permissions này không có trong Grafana OSS.

Vì vậy:
- Không giả định Viewer chỉ chạy được những query đã được nhúng trong dashboard.
- Không coi folder permission là row-level security cho InfluxDB.
- Không coi việc ẩn panel hoặc dashboard variable là biện pháp bảo vệ dữ liệu.
- Cấp quyền tại InfluxDB bằng token và database/bucket permission tương ứng.
- Nếu cần tách dữ liệu theo nhóm người dùng, dùng datasource/token riêng, datasource permission phù hợp hoặc tách Grafana instance/organization theo trust boundary.

### 12.1. Trường Database trong Grafana không phải security boundary

Trường dbName/Database của InfluxDB datasource đặt database mặc định cho query. Nó không tự ngăn query chuyển sang database khác nếu token phía InfluxDB có quyền truy cập database đó.

Quyền thực tế phải được giới hạn tại InfluxDB:
- InfluxDB 1.x: READ/WRITE grant theo database.
- InfluxDB 2.x: token scope theo bucket.
- InfluxDB 3 Enterprise: database resource token theo action.
- InfluxDB 3 Core: admin token có toàn quyền; không dùng datasource Core chứa admin token cho người dùng không cùng trust boundary.

Đối với InfluxDB 3 Core, nếu Grafana datasource cần token thì token Core hiện hành là admin token. Bất kỳ người dùng nào có thể thực hiện query qua datasource đó có thể sử dụng phạm vi quyền rộng mà token mang lại. Không mở datasource này cho nhóm Viewer không đáng tin cậy; cân nhắc InfluxDB 3 Enterprise resource token hoặc một kiến trúc proxy/service trung gian chỉ cung cấp dữ liệu đã được giới hạn.

## 13. Thiết kế dashboard không tiết lộ dữ liệu vượt mục đích

Người có quyền xem dashboard có thể nhìn thấy giá trị panel, legend, tooltip, annotation và đôi khi có thể tải dữ liệu ra CSV/JSON. Vì vậy, chỉ đưa vào dashboard các trường cần thiết cho quyết định vận hành.

Thay vì hiển thị thông tin định danh trực tiếp:

~~~sql
-- Không đưa tên/email khách hàng vào dashboard nếu không cần
SELECT
    time,
    customer_email,
    device_serial,
    temperature_c
FROM sensor_readings
~~~

Hãy ưu tiên dữ liệu giả danh hoặc tổng hợp:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS time,
    site_code,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site_code
ORDER BY time
~~~

Ví dụ thứ hai chỉ trả thời gian theo bucket, mã site và nhiệt độ trung bình. Cú pháp SQL cụ thể cần được xác nhận theo engine/phiên bản InfluxDB 3 đang dùng.

Các nguyên tắc thiết kế:

- Không đưa password, token, API key, cookie hoặc session ID vào tag/field.
- Hạn chế PII trong measurement và tag; dùng pseudonymous ID nếu cần liên kết.
- Không hiển thị raw payload khi dashboard chỉ cần count/average/percentile.
- Không đưa customer name, email, phone hoặc địa chỉ vào legend/annotation.
- Không dùng query string trên dashboard URL để truyền dữ liệu nhạy cảm.
- Giới hạn biến dashboard vào danh sách giá trị được phép; không coi variable là cơ chế phân quyền.
- Đặt tên panel và alert không chứa thông tin bí mật.
- Đánh giá dữ liệu trong CSV export, screenshot và notification trước khi chia sẻ.
- Không nhúng ảnh chụp dashboard có thông tin production vào tài liệu công khai.

Ẩn một panel không bảo vệ dữ liệu nếu người dùng vẫn có quyền query datasource. Muốn bảo vệ dữ liệu, giới hạn quyền truy cập tại nguồn hoặc chỉ cấp một datasource chứa projection đã được lọc.

## 14. Bảo vệ dashboard JSON, variables và alert annotations

Dashboard JSON có thể chứa:
- Query SQL/Flux/InfluxQL.
- Datasource UID và tên database/bucket.
- Variable query và variable values.
- Panel links, drilldown links và annotations.
- Alert rule expressions hoặc mô tả vận hành.

Trước khi export dashboard hoặc đưa JSON vào Git:
1. Tìm các chuỗi giống token, password, URL có userinfo và private key.
2. Kiểm tra query literal có chứa email, số điện thoại, ID cá nhân hoặc thông tin khách hàng.
3. Xóa các biến tĩnh chứa secret hoặc dữ liệu nhạy cảm.
4. Kiểm tra panel link và URL có query parameter nhạy cảm.
5. Kiểm tra annotations và runbook URL không chứa access token.
6. Kiểm tra file provisioning được tham chiếu không chứa secret plaintext.

Alert annotations thường được gửi qua email, Slack, webhook hoặc incident platform. Không đưa token, payload nhạy cảm hoặc PII không cần thiết vào summary/description. Một alert có thể được chuyển tiếp, lưu trữ hoặc hiển thị trên thiết bị cá nhân của người trực.

## 15. Log có thể làm lộ thông tin gì?

Log phục vụ điều tra và vận hành, nhưng cũng là một kho dữ liệu cần bảo vệ.

| Nguồn log | Thông tin có thể lộ | Kiểm soát |
| --- | --- | --- |
| InfluxDB HTTP access log | URL, database, query text, user, request ID | Không dùng credential trong URL; kiểm soát access log |
| Reverse proxy / ingress | Request path, query string, headers nếu bật logging | Redact Authorization/Cookie và query parameter nhạy cảm |
| Application log | Request payload, exception, config object, headers | Log allowlist; không log token/payload mặc định |
| Telegraf log | Plugin errors, config parsing, debug details | Không dump config đã resolve; giới hạn debug |
| Grafana log | Datasource errors, query diagnostics, user context | Không log secure fields hoặc response data không cần thiết |
| APM / tracing | URL, attributes, span tags, exception metadata | Redact headers, query values, PII |
| Shell / CI log | Command, environment, expanded variables | Không echo secret, tắt shell tracing khi cấp secret |

Không giả định server tự động redact mọi secret ở mọi vị trí. Cần kiểm tra từng nguồn log, reverse proxy, collector và APM agent.

## 16. InfluxDB 1.x: access log có thể chứa URL và query

Tài liệu InfluxDB 1.x mô tả HTTP access log chứa request method, request URI, database, query text, response code và request ID. Ví dụ GET /query có thể lưu cả query string.

Một ví dụ POST log của InfluxDB 1.x cho thấy trường password p trong body được thay bằng [REDACTED]. Không suy ra rằng mọi proxy, GET URL, custom log hoặc plugin đều có cùng cơ chế redaction.

Thực hành an toàn:

- Ưu tiên POST cho query thay vì đưa câu query dài vào URL GET khi phù hợp.
- Không truyền u/p trong URL.
- Dùng Basic Authorization header qua HTTPS.
- Kiểm tra access log của reverse proxy và load balancer.
- Không ghi Authorization header vào log.
- Giới hạn quyền đọc log vì query text có thể chứa thông tin nội bộ.
- Bảo vệ file log, rotate và đặt retention phù hợp.
- Nếu access log bị gửi tới hệ thống tập trung, áp dụng redaction trước khi index.

Việc password p được redacted trong một định dạng log không bảo đảm rằng URL, query, body hoặc log ở thành phần khác đều sạch.

## 17. InfluxDB 3: bảo vệ token và query diagnostics

InfluxDB 3 Core hỗ trợ các scheme xác thực qua header như Bearer và Token, đồng thời có compatibility authentication qua query string cho endpoint v1. Không dùng query-string authentication trong hệ thống production nếu có thể dùng Authorization header.

InfluxDB 3 Core có các mức log:
- error: lỗi.
- warn: cảnh báo và lỗi.
- info: thông tin, cảnh báo và lỗi; mặc định.
- debug: thông tin chẩn đoán chi tiết hơn.
- trace: rất chi tiết, có thể tạo lượng log lớn.

Trong production:
- Dùng info hoặc mức phù hợp với chính sách vận hành.
- Chỉ bật debug/trace tạm thời và theo component cần điều tra.
- Ghi nhận ai bật log chi tiết, thời gian bật và thời điểm tắt.
- Kiểm tra query diagnostics và hệ thống log trước khi chia sẻ.
- Không đưa secret hoặc dữ liệu cá nhân vào SQL literal, request URL hay message lỗi.

InfluxDB 3 Core có giới hạn số entry trong query log; mặc định tài liệu hiện tại là 1000 entry. Từ 3.11, option --query-log-size được đổi tên thành --query-log-max-entries; tên cũ vẫn là alias deprecated. Query log và log archive vẫn là dữ liệu vận hành cần được kiểm soát quyền truy cập và thời gian lưu.

## 18. Logging trong ứng dụng, Telegraf và hệ thống tập trung

### 18.1. Log theo allowlist

Nên log các trường:
- Thời điểm và mức độ log.
- Tên service, environment và operation.
- Database/bucket đã cấu hình (nếu không nhạy cảm).
- HTTP status code, duration và request/correlation ID.
- Token name/ID nếu cần truy vết, không phải token secret.
- Error class và thông tin kỹ thuật đã loại bỏ credential.

Không log:
- Authorization header hoặc Cookie.
- Password, API token, private key, connection string có credential.
- Toàn bộ object config.
- Full request/response body nếu không cần.
- Dữ liệu cảm biến hoặc payload có PII ngoài phạm vi xử lý.
- Exception string nếu thư viện đưa URL chứa secret vào thông báo.

### 18.2. Redaction ở log collector

Nếu dùng Fluent Bit, Vector, OpenTelemetry Collector, Splunk hoặc Elasticsearch pipeline:
- Redact key có tên authorization, token, password, secret, api_key, cookie.
- Xóa hoặc mask query parameters nhạy cảm như p, password, token, api_key.
- Chuẩn hóa các trường user/email/phone thành pseudonymous identifier nếu cần giữ liên kết.
- Không lưu request body theo mặc định.
- Tạo kiểm thử bằng giá trị giả để xác minh redaction hoạt động.
- Kiểm tra cả log gốc trước transform và bản log sau transform; bảo vệ cả hai.

Redaction là lớp giảm rủi ro, không phải lý do để cố ý ghi secret vào log. Thiết kế đúng vẫn là không log secret ngay từ ứng dụng.

### 18.3. Giới hạn debug trong Telegraf

Khi bật debug để điều tra plugin:
- Chỉ bật trên một instance thử nghiệm nếu có thể.
- Không gửi output debug nguyên vẹn vào ticket công khai.
- Kiểm tra log plugin có in URL, username hoặc response body không.
- Không chạy env, printenv, set hoặc dump cấu hình đã resolve trong CI log.
- Tắt debug sau khi hoàn tất và xác minh mức log trở về cấu hình production.

## 19. Quyền truy cập log, backup và artifact

Log và backup có thể chứa cùng dữ liệu nhạy cảm như database. Áp dụng các kiểm soát tương tự:

- Chỉ nhóm vận hành/bảo mật cần thiết mới đọc được log.
- Dùng TLS và encryption at rest cho log archive và backup.
- Tách quyền đọc log khỏi quyền quản trị InfluxDB nếu tổ chức yêu cầu.
- Giới hạn retention theo mục đích, quy định và chính sách tổ chức.
- Rotate log; xóa bản export và artifact tạm theo quy trình.
- Bảo vệ backup, snapshot, dashboard export, provisioning file và CI artifacts.
- Kiểm tra file dump trước khi đính kèm vào incident hoặc gửi cho bên thứ ba.
- Không dùng dữ liệu production thật trong môi trường demo nếu chưa được phê duyệt.

Việc xóa dữ liệu khỏi dashboard không xóa bản CSV đã tải, screenshot, log archive hoặc bản backup cũ.

## 20. Quy trình rotate token

Khi token sắp hết hạn hoặc cần thay:

1. Xác định token name/ID, owner, quyền và toàn bộ workload đang dùng.
2. Tạo token mới với quyền tương đương hoặc hẹp hơn.
3. Đưa token mới vào secret store.
4. Cập nhật Telegraf, Grafana, SDK hoặc service bằng rollout có kiểm soát.
5. Xác minh workload mới xác thực và chỉ có quyền cần thiết.
6. Kiểm tra lỗi 401/403, write/read success và dashboard.
7. Thu hồi token cũ sau khi xác nhận không còn workload dùng.
8. Ghi lại thời điểm rotate, người thực hiện và token ID mới; không lưu plaintext.

Với InfluxDB 2.x, token đã tạo không thể chỉnh quyền trực tiếp; tạo token mới với scope phù hợp rồi thu hồi token cũ. Với InfluxDB 3 Core, named admin token có thể được quản lý và expiration; operator token có quy trình regenerate riêng. Với Enterprise, database/system resource token có thể được tạo theo quyền và thời hạn cần thiết.

Không thu hồi token cũ trước khi workload đã chuyển sang token mới, trừ trường hợp token bị xâm phạm cần containment khẩn cấp.

## 21. Ứng phó khi token hoặc dữ liệu nhạy cảm bị lộ

Nếu phát hiện token trong Git, log, dashboard export hoặc ticket:

**Bước 1 — Khoanh vùng**
- Xác định token name/ID, loại token, quyền và phiên bản InfluxDB.
- Xác định các ứng dụng, agent, dashboard hoặc pipeline đang dùng token.
- Giữ lại request ID, thời điểm và log cần thiết nhưng không sao chép plaintext secret thêm lần nữa.

**Bước 2 — Vô hiệu hóa rủi ro**
- Thu hồi token hoặc regenerate theo khả năng của phiên bản.
- Nếu là operator/admin token, xử lý như sự cố quản trị toàn hệ thống.
- Phát hành credential mới qua secret store.
- Cập nhật workload và xác minh quyền.

**Bước 3 — Điều tra**
- Kiểm tra access log, proxy log, Grafana audit/log và CI artifacts.
- Xác định thời điểm secret xuất hiện, ai có quyền đọc và có request bất thường hay không.
- Kiểm tra truy vấn, write, token creation/deletion và thay đổi cấu hình trong khoảng liên quan.
- Không kết luận “chưa bị lạm dụng” chỉ vì không thấy lỗi xác thực.

**Bước 4 — Làm sạch bản sao**
- Xóa hoặc sửa secret khỏi file, dashboard, ticket và artifact còn truy cập được.
- Xử lý Git history nếu secret đã commit theo quy trình repository.
- Đánh giá bản log/backup cũ; không xóa bằng chứng điều tra trái quy trình.
- Cập nhật secret scanning để phát hiện cùng mẫu lộ lại.

**Bước 5 — Phòng ngừa tái diễn**
- Thu hẹp quyền token.
- Giảm quyền truy cập log/dashboard.
- Thêm kiểm thử redaction.
- Bổ sung runbook rotate và owner cho credential.
- Ghi nhận bài học và thời hạn xử lý các bản sao còn tồn tại.

## 22. Ví dụ kiến trúc an toàn cho pipeline telemetry

Một cấu hình điển hình cho InfluxDB 2.x hoặc InfluxDB 3 Enterprise:

~~~mermaid
flowchart TD
    A["Sensor / Host"] --> B["Telegraf"]
    B -->|Write token: chỉ WRITE| C["InfluxDB"]
    D["Grafana server"] -->|Read token: chỉ READ| C
    C --> E["Time-series data"]
    D --> F["Dashboard"]
    G["Secret manager"] --> B
    G --> D
    H["Operator"] -->|Admin credential riêng| C
    B --> I["Logs: không chứa token"]
    D --> I
    C --> I
    I --> J["Log platform có RBAC, redaction, retention"]
~~~

Ranh giới tin cậy:

- Telegraf không cần quyền đọc dữ liệu nếu chỉ ghi.
- Grafana không cần quyền ghi dữ liệu nếu chỉ vẽ dashboard.
- Người vận hành quản trị dùng credential riêng, không chia sẻ với runtime.
- Secret manager là nguồn cấp token; không để token nằm trong dashboard hoặc repository.
- Log platform chỉ nhận dữ liệu đã được lọc và giới hạn người đọc.
- Dashboard chỉ hiển thị dữ liệu đã được tối thiểu hóa cho nhóm người xem.

Nếu sử dụng InfluxDB 3 Core, token admin toàn quyền là giới hạn kiến trúc cần cân nhắc. Không cấp datasource chứa token này cho nhóm người dùng có mức tin cậy thấp. Nếu cần token read-only theo database, dùng edition hỗ trợ resource token hoặc thiết kế service/proxy trung gian có quyền và dữ liệu được giới hạn.

## 23. Checklist kiểm tra trước khi đưa production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đã xác định InfluxDB 1.x, 2.x, 3 Core hay Enterprise? | Dùng đúng mô hình auth/token |
| Auth | HTTP/API authentication có bật? | Không có endpoint dữ liệu ngoài ý muốn không xác thực |
| Network | InfluxDB chỉ mở cho client cần thiết? | Firewall/private network đúng |
| TLS | Client-server và proxy có TLS hợp lệ? | Không bỏ qua certificate verification |
| Token scope | Token có quyền tối thiểu? | Writer không có admin; reader không có write |
| Core limitation | Có dùng InfluxDB 3 Core với admin token? | Không expose datasource đó cho người dùng không cùng trust boundary |
| Rotation | Có owner, expiry và runbook? | Rotate được mà không downtime ngoài kế hoạch |
| Telegraf | Token có nằm trong secret store? | Không hard-code trong telegraf.conf |
| Grafana | Token nằm trong secureJsonData? | Không nằm trong jsonData/dashboard |
| Grafana access | Viewer có thể query datasource trực tiếp? | Đã đánh giá và giới hạn đúng edition/kiến trúc |
| Database field | Có nhầm dbName với authorization boundary? | Quyền thực tế được enforce tại InfluxDB |
| Dashboard | Có PII hoặc dữ liệu vượt mục đích? | Dùng aggregate/pseudonymization phù hợp |
| Query/variable | Có secret trong SQL literal, variable hoặc URL? | Không có credential trong query/dashboard |
| Access log | URL, query string và header đã được kiểm soát? | Không lưu password/token |
| App logs | Có log request/config/payload đầy đủ? | Dùng allowlist và redaction |
| Debug | Debug/trace có bật lâu dài? | Tắt sau chẩn đoán |
| Log platform | Ai đọc được log và backup? | RBAC, encryption, retention |
| Export | CSV/JSON/screenshot có chứa dữ liệu nhạy cảm? | Có quy trình kiểm tra trước chia sẻ |
| Incident | Có quy trình revoke/rotate khi lộ secret? | Đã xác định owner và các workload liên quan |

## 24. Bài thực hành có đáp án

**Bài 1 — Token cho Telegraf.** Telegraf chỉ ghi telemetry vào một bucket InfluxDB 2.x. Nên cấp loại token nào?

**Đáp án:** Read/Write token chỉ có quyền WRITE trên bucket đích; không cấp operator hoặc All Access token.

**Bài 2 — Token hashing.** Sau khi InfluxDB OSS 2.9.0 khởi động với token hashing mặc định, có thể lấy lại plaintext token cũ từ database không?

**Đáp án:** Không. Token được chuyển sang dạng hash và plaintext không thể khôi phục; phải lưu token trước khi nâng cấp hoặc tạo token thay thế.

**Bài 3 — InfluxDB 3 Core.** Có thể tạo database read-only token theo cú pháp resource token của Enterprise trên Core không?

**Đáp án:** Không. InfluxDB 3 Core hiện tài liệu hóa operator và named admin token có toàn quyền; resource database/system token thuộc Enterprise.

**Bài 4 — Grafana secret.** Nên đặt token InfluxDB ở jsonData hay secureJsonData?

**Đáp án:** secureJsonData, vì Grafana mã hóa secret trước khi lưu và không trả secret đã lưu về trình duyệt như cấu hình thường.

**Bài 5 — Dashboard permissions.** Viewer chỉ có quyền View một folder. Điều đó có bảo đảm họ chỉ truy vấn các panel trong folder không?

**Đáp án:** Không. Viewer mặc định có thể query datasource trong organization. Cần kiểm soát datasource permissions (Enterprise/Cloud) và quyền tại InfluxDB.

**Bài 6 — Database field.** dbName: telemetry trong Grafana datasource có chặn query sang database khác không?

**Đáp án:** Không. Đây là database mặc định. Authorization phải được enforce bằng token/user permission ở InfluxDB.

**Bài 7 — Access log.** Vì sao không truyền password/token trong query string?

**Đáp án:** URL có thể xuất hiện trong InfluxDB access log, reverse proxy, load balancer, browser history hoặc monitoring. Dùng Authorization header qua TLS.

**Bài 8 — Telegraf secret store.** Cú pháp tham chiếu secret trong Telegraf là gì?

**Đáp án:** @{store_id:secret_name} và chỉ dùng ở option plugin hỗ trợ secret references.

**Bài 9 — Query debug.** Khi bật debug/trace trong InfluxDB 3 để điều tra, cần làm gì?

**Đáp án:** Giới hạn component và thời gian, kiểm soát quyền đọc log/query diagnostics, không đưa secret/PII vào query và tắt mức log chi tiết sau khi xong.

**Bài 10 — Token bị lộ.** Một token writer bị commit vào Git. Chỉ xóa dòng đó trong commit mới có đủ không?

**Đáp án:** Không. Cần revoke/rotate token, cập nhật workload, điều tra phạm vi lộ, xử lý Git history và các bản log/artifact, sau đó kiểm tra quyền mới.

## 25. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — bật HTTP authentication, user types, READ/WRITE và giới hạn protocol.
2. [InfluxDB 1.x — Log and trace](https://docs.influxdata.com/influxdb/v1/administration/logs/) — HTTP access log, request URI/query, password redaction trong log body và vị trí log.
3. [InfluxDB 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — operator, All Access, Read/Write token và token hashing.
4. [InfluxDB 2.x — Create an API token](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) — token scope theo bucket và thời điểm hiển thị token.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — xác thực CLI/API và compatibility authentication.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator và named admin token.
7. [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/) — database/system token và permission scope.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — TLS, authentication, log levels và query log settings.
9. [Telegraf — Use secrets in configurations](https://docs.influxdata.com/telegraf/v1/configuration/secrets/) — secret reference syntax và secret store.
10. [Telegraf — Secret Store Plugins](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/) — OS keyring, Docker, systemd, Vault và các plugin secret.
11. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — token, secure provisioning và lưu ý database field không giới hạn quyền truy cập.
12. [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/) — environment variables và secureJsonData.
13. [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — query/edit/admin permissions và khác biệt Enterprise/Cloud.
14. [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/) — quyền folder và kế thừa dashboard/alert resource.
15. [Grafana — Add authentication for data source plugins](https://grafana.com/developers/plugin-tools/how-to-guides/data-source-plugins/add-authentication-for-data-source-plugins) — phân biệt jsonData và secureJsonData.

> **Nguyên tắc cốt lõi:** không ghi secret vào dữ liệu, query, dashboard hoặc log; cấp token theo đúng phiên bản và quyền tối thiểu; dùng secret store và TLS; bảo vệ quyền truy vấn datasource độc lập với quyền xem dashboard; coi log, export và backup là dữ liệu cần kiểm soát như database gốc.
