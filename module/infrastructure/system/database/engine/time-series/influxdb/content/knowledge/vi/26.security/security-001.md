# Phân biệt xác thực, phân quyền và cô lập dữ liệu

> **Chương:** Bảo mật  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Hiểu ba lớp bảo mật cốt lõi của InfluxDB: xác thực danh tính (authentication), phân quyền hành động trên tài nguyên (authorization) và cô lập dữ liệu giữa người dùng/ứng dụng/tenant (data isolation). Bài so sánh InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise; làm rõ user, token, organization, bucket/database, RBAC, giới hạn row-level access, TLS và ranh giới mạng.

## 1. Ba khái niệm không thể thay thế cho nhau

Khi một ứng dụng gửi request tới InfluxDB, hệ thống cần trả lời ba câu hỏi độc lập:

1. **Xác thực (authentication):** Request đến từ ai hoặc workload nào? Ví dụ: Telegraf agent tại nhà máy A, dashboard backend, kỹ sư trực ca.
2. **Phân quyền (authorization):** Danh tính đã xác thực được phép làm gì trên tài nguyên nào? Ví dụ: chỉ ghi vào database factory_a, chỉ đọc bucket telemetry, không được tạo user hoặc xóa dữ liệu.
3. **Cô lập dữ liệu (data isolation):** Dữ liệu của tenant, nhóm hoặc môi trường nào được tách khỏi dữ liệu khác ở mức nào? Ví dụ: ứng dụng khách hàng A không thể đọc metrics của khách hàng B.

Một API token hợp lệ chứng minh request có credential được server chấp nhận. Điều đó không có nghĩa token được phép đọc mọi database. Ngược lại, query có filter tenant_id = 'tenant-a' chỉ lọc kết quả theo logic query; nó không chứng minh người gửi không thể bỏ filter để đọc tenant khác.

### 1.1. Luồng kiểm tra request

~~~text
Client / Telegraf / Dashboard
          |
          v
     Authentication
   Token / User / JWT
          |
          v
     Authorization
  Resource + Action + Scope
          |
          v
   Data isolation boundary
 Organization / Bucket / Database
          |
          v
      InfluxDB data
~~~

TLS, firewall, network policy, OS permission và mã hóa backup là các lớp bảo vệ bổ sung. Chúng không thay thế việc cấp quyền đúng trong database.

## 2. Mô hình bảo mật thay đổi theo thế hệ

| Phiên bản | Xác thực | Phân quyền chính | Ranh giới dữ liệu thường dùng |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS | HTTP Basic/user-password khi bật auth-enabled | Admin hoặc READ/WRITE/ALL theo database | Database và quyền database |
| InfluxDB 2.x OSS/Cloud TSM | API token; token gắn organization | Token permission theo resource, đặc biệt bucket read/write | Organization và bucket |
| InfluxDB 3 Core | Token-based auth, bật mặc định | ABAC dựa trên token; admin token có toàn quyền; không hỗ trợ resource tokens | Database là đơn vị dữ liệu, nhưng Core không có database-scoped resource token |
| InfluxDB 3 Enterprise | apiv3_ token; tùy chọn user login Basic hoặc OAuth/OIDC | ABAC/resource token; RBAC cho multi-user auth | Database token, system token, user role và ranh giới instance |

Không áp dụng cùng một sơ đồ quyền cho mọi phiên bản. GRANT READ ON database là cú pháp InfluxDB 1.x; bucket-scoped API token thuộc InfluxDB 2.x; permission string db:database:read,write là của resource token InfluxDB 3 Enterprise.

## 3. Authentication: xác định client hoặc người dùng

### 3.1. Danh tính con người và workload

Nên phân biệt:

- **Human identity:** người vận hành, quản trị viên, kỹ sư, auditor. Dùng tài khoản cá nhân và cơ chế đăng nhập phù hợp phiên bản.
- **Workload identity:** Telegraf agent, service backend, batch job, dashboard service, integration. Dùng token riêng cho từng ứng dụng hoặc nhóm triển khai.

Không dùng chung một credential cho tất cả người dùng và workload. Khi một agent bị xâm phạm hoặc nhân sự rời nhóm, có thể thu hồi đúng credential mà không làm gián đoạn các hệ thống còn lại.

### 3.2. Credential là bí mật

Token, mật khẩu, JWT signing key, private key TLS và OAuth client secret phải được quản lý như secret:

- Cấp từ secret manager hoặc cơ chế secret của nền tảng triển khai.
- Không commit vào Git, Docker image, file cấu hình mẫu hoặc script chia sẻ.
- Không ghi vào log, URL query string, metric label hay error message.
- Không gửi qua chat/ticket không có kiểm soát.
- Hạn chế quyền đọc file secret và dùng file permission phù hợp.
- Có quy trình rotate/revoke và cập nhật workload phụ thuộc.

Token thường chỉ hiển thị khi được tạo. Lưu ngay vào secret store; không dựa vào việc có thể xem lại raw token từ danh sách token sau này.

## 4. InfluxDB 1.x: user/password và quyền theo database

### 4.1. Authentication cần được bật tường minh

Trong InfluxDB 1.x OSS, HTTP authentication được cấu hình qua phần [http] với auth-enabled = true. Khi bật, server yêu cầu credential hợp lệ cho request HTTP. Tuy nhiên, nếu chưa có admin user, server chưa thực thi authentication như mong đợi; hãy tạo admin user đầu tiên theo quy trình bootstrap trước khi đưa endpoint vào sử dụng.

Ví dụ cấu hình:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.pem"
~~~

Ví dụ tạo admin user trong InfluxQL:

~~~sql
CREATE USER admin WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES
~~~

Không dùng password mẫu trong production. Sau khi tạo tài khoản, kiểm tra request không có credential phải bị từ chối và request hợp lệ hoạt động đúng quyền.

### 4.2. Authorization theo database

InfluxDB 1.x có hai nhóm user chính:

- **Admin:** có READ/WRITE trên mọi database và quyền quản trị user, database, retention policy, continuous query.
- **Non-admin:** được cấp READ, WRITE hoặc ALL theo từng database. User mới không có quyền database cho tới khi admin cấp.

Ví dụ tạo user chỉ đọc database telemetry:

~~~sql
CREATE USER analyst WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT READ ON "telemetry" TO "analyst"
SHOW GRANTS FOR "analyst"
~~~

Ví dụ tạo service chỉ ghi:

~~~sql
CREATE USER telegraf_factory_a WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT WRITE ON "factory_a" TO "telegraf_factory_a"
~~~

Thu hồi quyền khi workload không còn cần:

~~~sql
REVOKE WRITE ON "factory_a" FROM "telegraf_factory_a"
~~~

### 4.3. Giới hạn bảo mật của InfluxDB 1.x

Authentication của InfluxDB 1.x chỉ áp dụng ở HTTP request scope. Tài liệu InfluxData lưu ý các plugin/service endpoint như Graphite hoặc collectd không tự được xác thực theo cơ chế HTTP user/password. Vì vậy:

- Không mở các listener không xác thực ra mạng không tin cậy.
- Chỉ bật input protocol cần thiết.
- Đặt firewall/security group/reverse proxy trước các endpoint phụ.
- Dùng TLS cho HTTP API và kiểm tra riêng từng protocol collector.
- Nếu yêu cầu cô lập nghiêm ngặt, cân nhắc instance riêng hoặc một lớp gateway có xác thực/ủy quyền.

Database-level READ/WRITE hữu ích nhưng không phải row-level security. Một user có READ database có thể query mọi series trong database đó; filter theo tag trong dashboard không thu hẹp quyền thực tế.

## 5. InfluxDB 2.x: organization, bucket và API token

### 5.1. Organization và bucket là hai phạm vi khác nhau

Trong InfluxDB 2.x:

- **Organization** là vùng quản lý người dùng, bucket, task và các tài nguyên liên quan.
- **Bucket** là nơi lưu time-series data, kết hợp database và retention policy trong mô hình 2.x.
- **API token** đại diện cho quyền được cấp trên resource trong organization.

Organization giúp tổ chức tài nguyên và tránh thao tác nhầm giữa các nhóm. Bucket là phạm vi quan trọng để cấp read/write token. Việc có nhiều organization không tự động bảo vệ dữ liệu nếu cùng một người hoặc token vẫn có quyền trên các organization đó.

### 5.2. Read/Write token và All Access token

| Token | Phạm vi |
| --- | --- |
| Read/Write token | Quyền đọc, ghi hoặc cả hai trên các bucket được chọn |
| All Access token | Toàn bộ resource trong một organization |

Ví dụ CLI tạo token chỉ ghi vào bucket factory_a:

~~~bash
influx auth create \
  --org "operations" \
  --write-bucket "BUCKET_ID_FACTORY_A"
~~~

Ví dụ token chỉ đọc bucket:

~~~bash
influx auth create \
  --org "operations" \
  --read-bucket "BUCKET_ID_FACTORY_A"
~~~

BUCKET_ID_FACTORY_A là ID bucket thực tế trong organization. Không cấp --all-access cho Telegraf chỉ cần ghi telemetry hoặc dashboard chỉ cần đọc.

Tạo token bằng CLI/API cần một principal có quyền quản lý authorizations. Không đưa credential quản trị đó vào cấu hình Telegraf; token write/read vừa tạo mới là credential của workload.

### 5.3. Token gắn với quyền và vòng đời user

Một số điểm vận hành cần nhớ:

- Token được hiển thị cho người tạo ngay sau khi tạo; lưu raw token vào secret store.
- Không thể sửa tập quyền read/write của token đã tạo; tạo token mới với scope đúng rồi thay thế.
- Token có thể mất hiệu lực khi user tạo token bị xóa.
- Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Token được lưu dưới dạng hash trên disk; sau khi chuyển đổi, raw token cũ không thể khôi phục từ database file. Thu thập và lưu các token cần thiết trước khi nâng cấp.

### 5.4. Cô lập ở mức bucket

Nếu nhiều ứng dụng/nhóm/tenant cùng dùng một instance 2.x, có thể tách bucket theo mục đích hoặc tenant:

| Bucket | Principal | Quyền |
| --- | --- | --- |
| factory_a_raw | Telegraf site A | Write |
| factory_a_dashboard | Dashboard site A | Read |
| factory_b_raw | Telegraf site B | Write |
| factory_b_dashboard | Dashboard site B | Read |

Một token chỉ có quyền trên factory_a_raw không nên được cấp quyền đọc bucket site B. Cách này tạo ranh giới bucket-level. Nó không tạo row-level policy bên trong một bucket.

## 6. InfluxDB 3 Core: token authorization và giới hạn cô lập

### 6.1. Token authentication bật mặc định

InfluxDB 3 Core yêu cầu token cho các CLI command và HTTP API khi server chạy với authentication mặc định. Token được gửi qua header:

~~~http
Authorization: Bearer AUTH_TOKEN
~~~

CLI có thể nhận token qua biến môi trường INFLUXDB3_AUTH_TOKEN. Không đặt raw token trực tiếp trong command history nếu môi trường dùng chung.

### 6.2. Operator token và named admin token

Core có admin token với toàn quyền:

- **Operator token _admin:** token admin đầu tiên do server tạo; không thể sửa/xóa theo cách thông thường, không hết hạn và có thể regenerate bằng CLI.
- **Named admin token:** token admin do người quản trị tạo; có thể đặt tên, expiration, chỉnh sửa hoặc xóa.

Ví dụ tạo named admin token:

~~~bash
influxdb3 create token --admin --name "deployment-admin-90d" --expiry 90d
~~~

Không dùng admin token cho Telegraf hoặc ứng dụng query thường xuyên nếu không cần quyền quản trị.

### 6.3. Core không hỗ trợ resource tokens

Đây là giới hạn cần hiểu rõ khi thiết kế multi-tenant: InfluxDB 3 Core có mô hình ABAC và token authentication, nhưng **không hỗ trợ resource tokens**. Admin tokens có toàn quyền; Core không cung cấp database-scoped resource token tương đương Enterprise.

Do đó, không giả định rằng tạo hai database tenant_a và tenant_b trong cùng Core instance sẽ tự tạo hai credential chỉ đọc/ghi đúng từng database. Với yêu cầu tenant cần credential database-scoped, hãy đánh giá InfluxDB 3 Enterprise hoặc tách deployment/instance và kiểm soát network/host theo mức cô lập cần thiết.

### 6.4. Bootstrap token là thời điểm nhạy cảm

Trước khi admin token đầu tiên được tạo, endpoint bootstrap token có thể chấp nhận request không xác thực; Core cũng mặc định lắng nghe trên network interface rộng nếu không cấu hình bind. Người có thể truy cập cổng trong cửa sổ này có thể chiếm quyền operator token.

Trước khi mở endpoint cho mạng:

1. Tạo admin token trong mạng quản trị tin cậy hoặc cấu hình preconfigured admin token.
2. Giữ server bind ở loopback hoặc chặn bằng firewall trong lúc bootstrap.
3. Chỉ mở cổng sau khi xác nhận token đã được thiết lập và lưu an toàn.
4. Không chạy --without-auth trong môi trường production; tùy chọn này tắt authentication cho mọi request.

## 7. InfluxDB 3 Enterprise: resource token và RBAC

### 7.1. Hai lớp credential có mục đích khác nhau

Enterprise hỗ trợ:

- apiv3_ token để xác thực API/CLI và cấp quyền lên resource.
- Multi-user authentication để con người đăng nhập bằng credential cá nhân, nhận JWT và được kiểm soát qua RBAC.

Multi-user authentication và RBAC được phát hành GA từ InfluxDB 3 Enterprise 3.12 nhưng **tắt theo mặc định**. Bật bằng --user-auth-type với basic, oauth hoặc basic,oauth. OAuth/OIDC yêu cầu cấu hình issuer, audience và client ID; Basic sign-in cần cấu hình JWT signing key đúng định dạng.

Việc bật user authentication bổ sung cho apiv3_ token, không thay thế token cho workload tự động.

### 7.2. Resource token theo database và system

Enterprise có hai nhóm resource token:

- **Database token:** đọc/ghi hoặc các action được hỗ trợ trên database cụ thể.
- **System token:** đọc một số system endpoint như health, metrics hoặc ping theo permission được cấp.

Ví dụ token chỉ đọc database:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:read" \
  --name "dashboard-factory-a" \
  --expiry 90d
~~~

Ví dụ token chỉ ghi database:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:write" \
  --name "telegraf-factory-a" \
  --expiry 90d
~~~

Ví dụ token đọc dữ liệu và health endpoint:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:read" \
  --permission "system:health:read" \
  --name "factory-a-monitor"
~~~

Các lệnh tạo resource token phải được xác thực bằng admin token có quyền quản lý token. Có thể cung cấp qua biến môi trường INFLUXDB3_AUTH_TOKEN hoặc tham số --token. Raw token mới chỉ được trả về khi tạo; lưu ngay vào secret store và không ghi vào log.

Permission string có dạng RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS. Wildcard * mở rộng phạm vi tới mọi resource cùng loại; chỉ dùng khi có lý do quản trị rõ ràng. Nếu không đặt --expiry, token có thể không hết hạn cho tới khi bị revoke.

Lưu ý: database token không mặc nhiên có quyền gọi /health hoặc /ping. Tách system token cho health check nếu cần.

### 7.3. Multi-user authentication và vai trò dựng sẵn

Khi bật user authentication, Enterprise có ba built-in role:

| Role | Quyền chính | Lưu ý |
| --- | --- | --- |
| Admin | Toàn quyền, quản lý user/role/token | Dành cho quản trị viên được ủy quyền |
| Member | Query/write data, tạo database, một số thao tác token | Không có quyền xóa database hoặc quản lý user/role/admin token |
| Auditor | Liệt kê/mô tả database và đọc thông tin token/user/role | Không được query hoặc write dữ liệu |

Tên role không nên được suy diễn theo nghĩa thông thường: Auditor không có quyền đọc time-series data; Member không có toàn quyền quản trị. Kiểm tra quyền cụ thể trong RBAC reference trước khi cấp role.

Custom role authoring bị tắt mặc định qua --rbac-authoring-disabled. Chỉ bật khi quy trình quản trị role và review permission đã sẵn sàng.

### 7.4. Hạn chế quan trọng khi tạo token

Tài liệu Enterprise nêu một giới hạn RBAC: user có quyền tạo resource token (ví dụ Member hoặc Admin) có thể tạo token database với scope rộng hơn quyền database mà role của họ đang có. Vì vậy, quyền Create on Resource tokens là quyền nhạy cảm; chỉ cấp cho người đáng tin cậy và audit token được tạo.

RBAC và resource token kiểm soát quyền trên database/system resource. Chúng không phải bộ lọc row-level theo tag hoặc field.

## 8. Cô lập dữ liệu: chọn ranh giới phù hợp

### 8.1. Không dùng tag làm cơ chế authorization

Giả sử point có tag tenant_id:

~~~text
temperature,tenant_id=tenant-a,site=plant-1 value=27.5
~~~

Query dashboard thường lọc tenant_id = 'tenant-a'. Đây là filter ở tầng query. Nếu credential có quyền đọc toàn bộ database/bucket, client có thể bỏ filter và query tenant khác. Không dùng tenant_id, site, host hay measurement name thay cho quyền truy cập.

### 8.2. So sánh các ranh giới

| Ranh giới | Tác dụng | Giới hạn |
| --- | --- | --- |
| Tag/measurement trong cùng bucket/database | Tổ chức và lọc dữ liệu | Không phải access-control boundary |
| Bucket riêng trong InfluxDB 2.x | Có thể cấp token read/write riêng theo bucket | User/token có quyền rộng vẫn có thể truy cập nhiều bucket |
| Database riêng trong InfluxDB 3 Enterprise | Có thể cấp database resource token riêng | Cần kiểm soát ai có quyền tạo token và database |
| Database riêng trong InfluxDB 3 Core | Tổ chức dữ liệu theo database | Core không có resource token để giới hạn token theo database |
| Instance/cluster riêng | Ranh giới triển khai và quyền độc lập hơn | Tăng chi phí vận hành, backup, upgrade và giám sát |
| Tenant/account/cloud deployment riêng | Ranh giới quản trị và hạ tầng cao hơn | Phụ thuộc dịch vụ/edition và cấu hình nhà cung cấp |

### 8.3. Chọn mức cô lập theo rủi ro

- **Một team, dữ liệu cùng mức nhạy cảm:** có thể dùng chung instance, phân quyền bucket/database và token riêng.
- **Nhiều ứng dụng cùng tổ chức:** tách bucket/database theo domain hoặc service, cấp token read/write riêng và tách dashboard role.
- **Nhiều khách hàng/tenant:** ưu tiên bucket riêng ở 2.x hoặc database riêng với resource token ở Enterprise; đánh giá riêng trường hợp Core vì không có resource token.
- **Dữ liệu có yêu cầu pháp lý hoặc rủi ro chéo tenant cao:** xem xét instance/cluster hoặc deployment riêng, kết hợp network/host/storage isolation.

Không tạo một bucket/database cho mỗi tag hoặc mỗi sensor nếu điều đó làm tăng độ phức tạp quản trị vượt lợi ích. Chọn ranh giới theo tenant, retention, quyền và vòng đời dữ liệu.

## 9. Thiết kế principal và token theo công việc

Một ma trận quyền đơn giản cho hệ thống cảm biến:

| Principal | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
| --- | --- | --- | --- |
| Telegraf site A | WRITE database factory_a | Write token bucket factory_a_raw | Database token db:factory_a:write |
| Dashboard site A | READ database factory_a | Read token bucket factory_a_raw | Database token db:factory_a:read |
| Data analyst | READ database cần thiết | Read token bucket được duyệt | Read token trên database được duyệt |
| Platform admin | Admin user | Operator/All Access token | Admin role/admin token |
| Health monitor | Endpoint riêng và giới hạn mạng | Token/quyền endpoint phù hợp | System token riêng |

Với InfluxDB 3 Core, không thể áp dụng trực tiếp hai database token riêng như cột Enterprise. Nếu workload cần giới hạn theo database, cần chọn kiến trúc cô lập khác hoặc edition có resource token.

### 9.1. Tách read và write

Một agent thu thập chỉ cần write. Dashboard thường chỉ cần read. Không cấp token all-access cho cả hai chỉ để đơn giản hóa cấu hình. Nếu một service vừa đọc vừa ghi, cân nhắc hai credential riêng để audit và thu hồi độc lập.

### 9.2. Đặt tên token có ý nghĩa

Đặt token name theo pattern:

~~~text
<environment>-<service>-<tenant>-<permission>-<expiry>
~~~

Ví dụ:

- prod-telegraf-factory-a-write-90d
- prod-dashboard-factory-a-read-90d
- staging-loadtest-readwrite-7d

Tên token không phải secret; không đặt password, raw key hoặc thông tin nhạy cảm vào description.

## 10. Bảo vệ đường truyền và ranh giới mạng

### 10.1. TLS cho API

Token là credential bearer: ai lấy được token có thể sử dụng quyền gắn với token. Nếu gửi token qua HTTP không mã hóa, người có thể nghe lén mạng có thể lấy credential. Dùng HTTPS/TLS, certificate được xác minh và CA tin cậy.

InfluxDB 2.x hỗ trợ cấu hình TLS certificate/key và HTTPS. InfluxDB 3 Core/Enterprise hỗ trợ --tls-cert, --tls-key và đặt minimum TLS version (TLS 1.2 hoặc 1.3). Không tắt certificate validation để khắc phục nhanh lỗi trust store.

### 10.2. Bind và firewall

- Bind API vào interface cần thiết, không public listener quản trị nếu không có yêu cầu.
- Chỉ cho phép nguồn Telegraf/backend/dashboard đã xác định.
- Đưa endpoint quản trị qua mạng quản trị hoặc VPN.
- Không công khai port của InfluxDB trực tiếp ra Internet nếu không có lớp bảo vệ thích hợp.
- Tách cổng HTTP API, Flight/gRPC hoặc protocol ingest khác theo firewall policy của deployment.

### 10.3. Hardening host và storage

Chạy service bằng tài khoản OS không đặc quyền, giới hạn quyền thư mục data/config/log, bảo vệ private key và file token. Với InfluxDB 3 Core cài DEB/RPM, systemd unit mặc định có sandbox và chạy dưới user influxdb3; không vô hiệu hóa các directive hardening nếu chưa đánh giá tác động.

Mã hóa disk/object storage và backup ở tầng hạ tầng phù hợp. Quyền đọc file data/backup trực tiếp có thể vượt qua lớp API authorization, vì vậy cần kiểm soát OS user, storage IAM, snapshot và bản sao lưu.

## 11. Bảo vệ Telegraf và các integration

Telegraf thường là workload có quyền ghi dữ liệu. Cấu hình output phải dùng token/user chỉ có quyền write vào đúng bucket/database. Không dùng admin token cho agent.

Ví dụ InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "$INFLUX_TOKEN"
  organization = "operations"
  bucket = "factory_a_raw"
~~~

Ví dụ môi trường InfluxDB 1.x dùng output tương ứng và user/password có quyền WRITE trên database:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example.internal:8086"]
  database = "factory_a"
  username = "telegraf_factory_a"
  password = "$INFLUX_PASSWORD"
~~~

Tên output plugin và các option phải khớp phiên bản Telegraf đang cài. Với InfluxDB 3, chọn output/plugin và auth scheme theo endpoint v3 hoặc compatibility API; không suy ra rằng cấu hình username/password v1 sẽ hoạt động như InfluxDB 1.x user account.

Nếu Telegraf gửi qua Graphite, collectd, UDP hoặc protocol listener khác, xác nhận listener đó có authentication hay không. Ở InfluxDB 1.x, tài liệu cảnh báo các service endpoint/plugin không tự được bảo vệ bởi HTTP authentication.

## 12. Quản lý vòng đời token và tài khoản

### 12.1. Tạo, lưu, rotate và revoke

Quy trình quản lý credential nên có:

1. Xác định service owner, environment, resource scope và read/write action.
2. Tạo token mới với quyền tối thiểu.
3. Lưu raw token ngay vào secret manager.
4. Cấp token cho đúng workload qua secret injection.
5. Kiểm tra workload đã dùng token mới.
6. Thu hồi token cũ sau khi migration hoàn tất.
7. Ghi lại thời điểm, owner, resource và lý do thay đổi.

Không xóa token đang dùng mà không có kế hoạch chuyển đổi; thao tác revoke có thể làm collector hoặc dashboard ngừng hoạt động ngay lập tức.

### 12.2. Rotation không gián đoạn

1. Tạo token mới với cùng scope cần thiết.
2. Cập nhật secret version cho một instance canary.
3. Xác nhận write/query thành công và không có 401/403.
4. Rollout token mới tới các instance còn lại.
5. Kiểm tra không còn request dùng token cũ.
6. Revoke token cũ và cập nhật inventory.

### 12.3. Kiểm kê và audit

Lưu inventory token gồm tên, owner, loại token, resource scope, action, ngày tạo, ngày hết hạn, hệ thống sử dụng và quy trình revoke. Định kỳ tìm token không còn owner hoặc không có hoạt động.

Trong InfluxDB 3, có thể dùng CLI influxdb3 show tokens và metadata trong system.tokens theo quyền được phép để kiểm kê token. Không xuất raw token vào báo cáo; metadata và permission scope là đủ cho audit thông thường.

## 13. Phân biệt lỗi xác thực và lỗi phân quyền

| Kết quả | Ý nghĩa thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| HTTP 401 Unauthorized | Thiếu token, token sai, hết hạn hoặc không hợp lệ | Header auth scheme, secret, token expiry, host |
| HTTP 403 Forbidden | Credential hợp lệ nhưng không có quyền trên resource/action | Bucket/database scope, action, role, system endpoint |
| HTTP 404 Not Found | Sai URL/resource hoặc API không có trong version/edition | Endpoint, server version, database/bucket name |
| Write được nhưng query bị từ chối | Token chỉ có write hoặc thiếu read | Permission của token và query database |
| Query được nhưng write bị từ chối | Token chỉ có read hoặc thiếu write | Write scope, target database/bucket |
| Explorer/CLI hoạt động nhưng Telegraf lỗi | Workload dùng token/endpoint khác | Secret injection, output plugin, compatibility endpoint |

Không xử lý HTTP 403 bằng cách cấp admin token ngay lập tức. Xác định resource và action bị thiếu, sau đó cấp đúng permission tối thiểu.

## 14. Lab: kiểm chứng xác thực, phân quyền và cô lập

Lab dùng database/bucket thử nghiệm, không dùng token production hoặc dữ liệu khách hàng thật.

### Bước 1 — Tạo hai phạm vi dữ liệu

Tạo hai bucket (2.x) hoặc hai database (3.x Enterprise) tên factory_a và factory_b. Ghi sample có tag site/device vào từng nơi. Không dùng tag tenant_id làm cơ chế cấp quyền.

### Bước 2 — Tạo principal ghi riêng

Tạo Telegraf principal/token chỉ có WRITE trên factory_a. Ghi dữ liệu thành công vào A, thử ghi vào B và xác nhận bị từ chối khi nền tảng hỗ trợ resource scope.

### Bước 3 — Tạo principal đọc riêng

Tạo dashboard principal chỉ có READ trên factory_a. Query A thành công; query B bị từ chối. Với InfluxDB 2.x, dùng read token bucket-scoped. Với InfluxDB 3 Enterprise, dùng database resource token.

### Bước 4 — So sánh InfluxDB 1.x

Bật auth-enabled, tạo non-admin user, cấp GRANT READ hoặc GRANT WRITE trên database A. Dùng cùng user truy cập database B và quan sát quyền. Kiểm tra listener protocol phụ không được giả định có HTTP authentication.

### Bước 5 — Kiểm tra giới hạn Core

Trong lab Core, xác nhận authentication yêu cầu token và admin token có toàn quyền. Đọc tài liệu edition để xác nhận resource token không được hỗ trợ; không mô phỏng database token Enterprise bằng admin token rồi kết luận có database isolation.

### Bước 6 — Kiểm tra Enterprise RBAC

Nếu có Enterprise 3.12+, bật multi-user authentication trong môi trường lab. Tạo user Admin, Member và Auditor. Kiểm tra các action query/write/manage user/manage token theo role; lưu ý Auditor không đọc time-series data. Thử cấp quyền tạo resource token và xem xét scope token có thể tạo.

### Bước 7 — Kiểm tra TLS

Kết nối qua HTTPS với certificate hợp lệ. Thử request không có token, token sai và token đúng; ghi lại status code. Không dùng insecure mode trong cấu hình production.

### Bước 8 — Kiểm tra rotation

Tạo token thay thế, cập nhật Telegraf lab, xác nhận write hoạt động rồi revoke token cũ. Kiểm tra agent cũ không còn ghi được.

### Bước 9 — Báo cáo

Ghi lại server version/edition, auth mode, principal, token type, resource scope, kết quả read/write từng database/bucket, status code, TLS và cách thu hồi credential.

## 15. Checklist thiết kế bảo mật

- [ ] Đã xác định phiên bản/edition InfluxDB và mô hình authn/authz tương ứng.
- [ ] Authentication được bật; không dùng without-auth hoặc để endpoint 1.x public không xác thực.
- [ ] Admin/operator token chỉ nằm trong secret store và chỉ cấp cho người quản trị.
- [ ] Telegraf, dashboard, service và human user có principal/credential riêng.
- [ ] Token chỉ có read hoặc write trên đúng bucket/database cần thiết.
- [ ] Đã hiểu InfluxDB 3 Core không hỗ trợ resource tokens.
- [ ] Với Enterprise, đã đánh giá user authentication/RBAC và giới hạn quyền tạo token.
- [ ] Không coi tag, measurement, query filter hoặc dashboard variable là access control.
- [ ] Đã chọn ranh giới tenant phù hợp: bucket, database, instance hoặc deployment riêng.
- [ ] TLS được bật và certificate được xác minh.
- [ ] Firewall/bind/network policy giới hạn endpoint và protocol ingest.
- [ ] File data, backup, config, token và private key được bảo vệ ở host/storage.
- [ ] Token có owner, mô tả, scope, expiry/rotation và quy trình revoke.
- [ ] Audit không chứa raw token hoặc secret.
- [ ] Đã thử các tình huống 401, 403, read-only, write-only và truy cập chéo tenant.
- [ ] Đã kiểm tra Telegraf protocol/plugin endpoint có auth riêng hay không.

## 16. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): bật HTTP auth, user type, quyền READ/WRITE theo database và giới hạn service endpoint.
2. [InfluxDB OSS 2.x — Create API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/): tạo token, chọn bucket read/write, quyền All Access và token hashing.
3. [InfluxDB OSS 2.x — Manage security and authorization](https://docs.influxdata.com/influxdb/v2/security/): TLS, security features và quản lý token.
4. [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, subject, resource, action và permission.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): token authentication và API compatibility.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator token và named admin token.
7. [InfluxDB 3 Core — Security setup](https://docs.influxdata.com/influxdb3/core/get-started/setup/): bootstrap token và tránh expose endpoint trước khi tạo admin token.
8. [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/): Basic/OAuth login, JWT và user authentication.
9. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): Admin, Auditor, Member, custom role và giới hạn token scope.
10. [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/): database/system token và permission scope.
11. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/): cú pháp RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS, expiry và token read/write.
12. [InfluxDB 3 Enterprise — Security](https://docs.influxdata.com/influxdb3/enterprise/admin/security/): authentication, authorization và host hardening.
13. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): TLS, without-auth, disable-authz và token recovery endpoint.
14. [InfluxDB 3 Core — Security hardening](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, user không đặc quyền, filesystem và network filtering.

**Ghi nhớ:** Xác thực trả lời “ai đang gọi”; phân quyền trả lời “được làm gì trên tài nguyên nào”; cô lập dữ liệu trả lời “ranh giới tenant nằm ở đâu và mạnh tới mức nào”. InfluxDB 1.x cấp READ/WRITE theo database; 2.x cấp token theo bucket trong organization; 3 Core yêu cầu token nhưng chỉ có admin token, không hỗ trợ resource token; 3 Enterprise bổ sung database/system resource token và RBAC người dùng khi bật multi-user authentication. Tag filter không phải security boundary. Luôn kết hợp quyền tối thiểu, TLS, network isolation, secret lifecycle và ranh giới dữ liệu phù hợp.
