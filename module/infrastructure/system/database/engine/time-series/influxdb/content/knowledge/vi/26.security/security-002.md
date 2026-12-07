# Người dùng, quyền database và xác thực trong InfluxDB 1.x

> **Chương:** Bảo mật. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này tập trung vào user, authentication và database-level authorization của InfluxDB OSS 1.x, với cú pháp quản trị InfluxQL. Mục tiêu là tạo danh tính riêng cho từng ứng dụng/agent, cấp đúng quyền đọc hoặc ghi trên database cần thiết, bật xác thực HTTP và kiểm chứng quyền bằng CLI/API.

InfluxDB 1.x có mô hình phân quyền đơn giản: user được quản lý ở phạm vi instance, còn quyền của user thường được cấp trên từng database. Một admin user có quyền quản trị toàn instance; non-admin user có thể được cấp READ, WRITE hoặc ALL cho từng database. Mô hình này đủ để tách tài khoản ghi của Telegraf khỏi tài khoản đọc dashboard, nhưng không cung cấp quyền chi tiết tới từng measurement, field hoặc tag. Cần thiết kế database boundary phù hợp và kết hợp authentication với TLS, network isolation và kiểm soát các listener khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt authentication (xác thực danh tính) và authorization (kiểm tra quyền).
2. Giải thích trạng thái mặc định khi InfluxDB 1.x chưa bật authentication.
3. Phân biệt admin user với non-admin user.
4. Hiểu ý nghĩa và phạm vi của READ, WRITE, ALL và ALL PRIVILEGES.
5. Tạo user, cấp quyền, thu hồi quyền, xem grants, đổi mật khẩu và xóa user bằng InfluxQL.
6. Bật HTTP authentication bằng cấu hình [http] và xử lý bước bootstrap admin đầu tiên.
7. Gửi request bằng HTTP Basic Authentication, CLI và API compatibility endpoint.
8. Cấu hình Telegraf dùng user chỉ có quyền ghi vào database đích.
9. Kiểm tra các lỗi 401 Unauthorized và 403 Forbidden.
10. Nhận biết giới hạn bảo mật của InfluxDB 1.x và các biện pháp cần triển khai bổ sung.

## 2. Authentication và authorization là hai bước khác nhau

### 2.1. Authentication: bạn là ai?

Authentication xác minh username/password hoặc credential hợp lệ của request. Trong InfluxDB 1.x OSS, cơ chế tích hợp sẵn kiểm tra thông tin đăng nhập ở phạm vi HTTP request. Khi bật authentication, request HTTP phải mang credential hợp lệ của một user đã tồn tại.

Ví dụ, request truy vấn database có thể mang HTTP Basic Authentication:

~~~http
GET /query?db=telemetry&q=SHOW%20MEASUREMENTS
Authorization: Basic <base64(username:password)>
~~~

Base64 chỉ là cách mã hóa biểu diễn credential trong HTTP header, không phải mã hóa bảo mật. Dùng HTTPS để bảo vệ credential trên đường truyền.

### 2.2. Authorization: bạn được phép làm gì?

Sau khi xác thực user, InfluxDB kiểm tra quyền của user đối với thao tác và database được chỉ định.

Ví dụ:
- User `dashboard_reader` có READ trên `telemetry` được phép query dữ liệu ở database đó.
- User `telegraf_writer` có WRITE trên `telemetry` được phép gửi point vào database đó.
- User không có quyền trên `billing_metrics` không thể đọc hoặc ghi database này chỉ vì họ đã đăng nhập thành công.

Authentication thành công không có nghĩa user được quyền làm mọi thao tác. Không cấp ALL chỉ để khắc phục một lỗi truy vấn chưa được điều tra.

## 3. Trạng thái mặc định và phạm vi bảo vệ

### 3.1. Authentication mặc định bị tắt

Trong InfluxDB 1.x OSS, HTTP authentication mặc định là `false`. Khi chưa bật, server chấp nhận request mà không kiểm tra credential; username/password được gửi kèm cũng bị bỏ qua. Khi authorization chưa được bật, mọi user về thực tế có toàn quyền.

Điều này có nghĩa việc thêm `username` và `password` vào Telegraf hoặc client không tự làm cho instance trở nên an toàn. Phải bật `auth-enabled` và xác nhận request không có credential bị từ chối.

### 3.2. Phân quyền chỉ được thực thi sau khi bật authentication

Authorization chỉ được thực thi khi authentication đã bật. Nếu cấu hình chưa bật, các lệnh GRANT/REVOKE không tạo ra ranh giới bảo vệ request HTTP như mong đợi.

### 3.3. Authentication tích hợp chỉ áp dụng cho HTTP

Đây là giới hạn quan trọng của InfluxDB 1.x OSS. Authentication tích hợp kiểm tra HTTP request; một số plugin input và service listener như Graphite hoặc collectd không dùng cùng cơ chế xác thực HTTP này.

Vì vậy:
- Chỉ mở listener/protocol thực sự cần thiết.
- Giới hạn listener bằng firewall, security group hoặc network policy.
- Không công khai Graphite, collectd, OpenTSDB hoặc UDP listener ra mạng không tin cậy.
- Nếu cần xác thực, mã hóa hoặc audit bổ sung cho các protocol đó, đặt chúng sau gateway/proxy phù hợp hoặc dùng cơ chế bảo vệ riêng của protocol.

Không coi `auth-enabled = true` là lớp bảo vệ tự động cho mọi cổng và mọi giao thức của tiến trình InfluxDB.

## 4. Hai loại user và mô hình quyền database

### 4.1. Admin user

Admin user có:
- READ và WRITE trên tất cả database.
- Quyền thực hiện các thao tác quản trị database như CREATE DATABASE, DROP DATABASE, DROP SERIES, DROP MEASUREMENT.
- Quyền quản lý retention policy và continuous query.
- Quyền quản lý user và quyền, bao gồm CREATE USER, SHOW USERS, GRANT và REVOKE quyền quản trị.

Admin là tài khoản quản trị instance. Không dùng admin làm credential mặc định cho Telegraf, dashboard hoặc ứng dụng nghiệp vụ.

### 4.2. Non-admin user

Non-admin user có thể nhận một trong ba quyền trên từng database:

| Quyền | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| `READ` | Đọc/query dữ liệu trong database | Dashboard, báo cáo, query service |
| `WRITE` | Ghi point vào database | Telegraf, collector, ingestion service |
| `ALL` | READ và WRITE trên database đó | Ứng dụng cần cả đọc lẫn ghi cùng database |

User mới tạo ở dạng non-admin không có quyền trên database nào cho đến khi admin cấp quyền cụ thể.

### 4.3. ALL không đồng nghĩa ALL PRIVILEGES

Hai câu lệnh dưới đây có phạm vi hoàn toàn khác nhau:

~~~sql
GRANT ALL ON "telemetry" TO "app_service";
~~~

Cấp READ và WRITE trên riêng database `telemetry`.

~~~sql
GRANT ALL PRIVILEGES TO "app_service";
~~~

Cấp vai trò admin cho user, bao gồm quyền quản trị toàn instance.

Đây là một nhầm lẫn nghiêm trọng nếu operator tưởng `ALL` chỉ là “đọc và ghi database”. Luôn phân biệt `ALL ON database` với `ALL PRIVILEGES` không kèm database.

### 4.4. Quyền được cấp theo database, không theo measurement

InfluxDB 1.x OSS InfluxQL authorization quản lý READ/WRITE/ALL ở cấp database. Không thể dùng GRANT để giới hạn một user chỉ đọc measurement `cpu` nhưng cấm measurement `payments` trong cùng database.

Nếu hai nhóm dữ liệu cần quyền truy cập khác nhau, cân nhắc tách database thành các boundary riêng, ví dụ `platform_metrics` và `business_metrics`, rồi cấp READ/WRITE cho từng user theo database. Việc tách database cần được thiết kế cùng retention policy, ingest pipeline và query path để không làm vận hành phức tạp ngoài ý muốn.

## 5. Bật authentication trong InfluxDB 1.x

### 5.1. Tạo admin user trước khi mở quyền truy cập

Tạo ít nhất một admin user có mật khẩu mạnh. Có thể thực hiện qua CLI trên máy quản trị:

~~~sql
CREATE USER "influx_admin" WITH PASSWORD '<strong-unique-password>' WITH ALL PRIVILEGES
~~~

Nếu đang bootstrap instance mới, có hai tình huống:
- Khi authentication đang tắt, kết nối cục bộ qua CLI và tạo admin user trước, sau đó bật authentication.
- Nếu đã bật authentication nhưng instance chưa có user, InfluxDB có ngoại lệ bootstrap: nó chưa enforce authentication và chỉ chấp nhận query tạo admin user đầu tiên. Sau khi admin user tồn tại, authentication được enforce.

Không để giai đoạn bootstrap này có thể truy cập từ mạng công cộng. Hãy giới hạn listener và firewall trước khi khởi tạo user đầu tiên.

### 5.2. Cấu hình influxdb.conf

Trong file `influxdb.conf`, đặt `auth-enabled = true` ở section `[http]`:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true

  # Nếu bật pprof, bảo vệ endpoint debug.
  pprof-enabled = true
  pprof-auth-enabled = true

  # Yêu cầu credential cho ping/metrics/status endpoints.
  ping-auth-enabled = true

  # Chỉ bật HTTPS khi certificate/key đã được cấu hình hợp lệ.
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.crt"
  https-private-key = "/etc/ssl/influxdb.key"
~~~

Các tùy chọn quan trọng:
- `auth-enabled`: bật kiểm tra user credential trên HTTP/HTTPS; mặc định `false`.
- `https-enabled`: bật HTTPS; mặc định `false`.
- `https-certificate`, `https-private-key`: đường dẫn certificate và private key.
- `pprof-auth-enabled`: bảo vệ các endpoint debug `/debug/pprof`, `/debug/requests`, `/debug/vars`; user cần quyền admin để truy cập.
- `ping-auth-enabled`: bảo vệ `/ping`, `/metrics` và endpoint `/status` đã deprecated.

Nếu `pprof-enabled = true`, cần bật `pprof-auth-enabled` để bảo vệ endpoint debug. Không để các endpoint chẩn đoán nhạy cảm mở công khai chỉ vì chúng không phải endpoint query/write thông thường.

### 5.3. Dùng environment variable

Có thể cấu hình bằng environment variable thay cho file:

~~~bash
INFLUXDB_HTTP_AUTH_ENABLED=true
INFLUXDB_HTTP_HTTPS_ENABLED=true
INFLUXDB_HTTP_PPROF_AUTH_ENABLED=true
INFLUXDB_HTTP_PING_AUTH_ENABLED=true
~~~

Environment variable có tiền tố `INFLUXDB_` và ghi đè tùy chọn tương ứng trong file cấu hình. Sau khi thay đổi cấu hình, restart InfluxDB để áp dụng.

### 5.4. Kiểm tra sau khi restart

Sau khi admin user tồn tại và auth đã bật:
1. Gửi request không có credential: phải nhận `401 Unauthorized`.
2. Gửi credential sai: phải nhận `401 Unauthorized`.
3. Gửi credential hợp lệ nhưng user không có quyền database: nhận `403 Forbidden`.
4. Gửi credential hợp lệ và đúng quyền: query/write thực hiện theo quyền được cấp.

Đừng chỉ kiểm tra server đã restart thành công. Cần xác minh hành vi bằng request không xác thực và bằng từng loại user.

## 6. Tạo user và cấp quyền bằng InfluxQL

Các lệnh quản trị user được chạy qua Influx CLI hoặc HTTP query API với tài khoản admin.

### 6.1. Tạo user non-admin

Ví dụ tạo tài khoản chuyên ghi telemetry:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD '<unique-writer-password>'
~~~

Không thêm `WITH ALL PRIVILEGES`; nếu thêm, user trở thành admin.

### 6.2. Cấp READ

Tạo tài khoản cho dashboard:

~~~sql
CREATE USER "dashboard_reader" WITH PASSWORD '<unique-reader-password>';

GRANT READ ON "telemetry" TO "dashboard_reader";
~~~

User này query được `telemetry` nhưng không ghi được point và không quản trị database.

### 6.3. Cấp WRITE

Cấp quyền ghi cho Telegraf:

~~~sql
GRANT WRITE ON "telemetry" TO "telegraf_writer";
~~~

Telegraf chỉ cần ghi vào database `telemetry`; không cần quyền đọc nếu pipeline không thực hiện query bằng tài khoản này.

### 6.4. Cấp ALL cho ứng dụng cần đọc và ghi

~~~sql
CREATE USER "api_service" WITH PASSWORD '<unique-service-password>';

GRANT ALL ON "telemetry" TO "api_service";
~~~

User `api_service` có READ và WRITE trên `telemetry`, nhưng không tự trở thành admin và không có quyền trên database khác.

### 6.5. Cấp quyền admin cho user hiện có

~~~sql
GRANT ALL PRIVILEGES TO "ops_admin";
~~~

Lệnh này cấp quyền quản trị instance. Chỉ thực hiện với tài khoản vận hành có nhu cầu thực sự và được kiểm soát.

### 6.6. Username và password có quy tắc quote riêng

- Username cần đặt trong dấu nháy kép nếu bắt đầu bằng chữ số, là từ khóa InfluxQL, có dấu gạch ngang hoặc ký tự đặc biệt.
- Password phải đặt trong dấu nháy đơn trong câu lệnh InfluxQL.
- InfluxData khuyến nghị tránh dấu nháy đơn và dấu gạch chéo ngược trong password; nếu bắt buộc dùng, phải escape nhất quán khi tạo user và khi gửi credential.
- Không đưa password thật vào tài liệu, source code hoặc ví dụ commit.

Dùng tên user đơn giản, ổn định như `telegraf_writer`, `dashboard_reader`, `api_service` giúp giảm lỗi quote và dễ audit.

## 7. Xem quyền, thu hồi quyền và vòng đời user

### 7.1. Liệt kê user

Admin có thể chạy:

~~~sql
SHOW USERS
~~~

Kết quả có cột user và trạng thái admin. Dùng để kiểm tra tài khoản nào có quyền quản trị instance.

### 7.2. Xem grants của một user

~~~sql
SHOW GRANTS FOR "telegraf_writer"
~~~

Kết quả liệt kê database và privilege của user. Một ví dụ:

~~~text
database             privilege
telemetry            WRITE
~~~

Non-admin user có thể xem những database mà họ có READ và/hoặc WRITE. Họ không được mặc nhiên nhìn thấy mọi database của instance; vì vậy output của `SHOW GRANTS` chỉ nên được diễn giải trong phạm vi user đang kiểm tra.

### 7.3. Thu hồi quyền database

Thu hồi WRITE khỏi tài khoản Telegraf:

~~~sql
REVOKE WRITE ON "telemetry" FROM "telegraf_writer"
~~~

Thu hồi toàn bộ quyền database:

~~~sql
REVOKE ALL ON "telemetry" FROM "api_service"
~~~

Nếu user có ALL và chỉ thu hồi WRITE, user vẫn giữ READ. Ngược lại, nếu thu hồi READ thì WRITE vẫn còn. Muốn loại bỏ cả hai quyền trên database, dùng `REVOKE ALL ON database FROM user`.

### 7.4. Thu hồi vai trò admin

~~~sql
REVOKE ALL PRIVILEGES FROM "ops_admin"
~~~

Đây là thao tác trên vai trò quản trị toàn instance, khác với thu hồi `ALL` của một database. Sau khi thay đổi, chạy `SHOW USERS` và `SHOW GRANTS` để xác nhận trạng thái thực tế.

### 7.5. Đổi mật khẩu

~~~sql
SET PASSWORD FOR "dashboard_reader" = '<new-unique-password>'
~~~

Cập nhật secret tương ứng trong dashboard/query service sau khi đổi password. Nếu có nhiều ứng dụng dùng chung một user, việc xoay vòng secret sẽ cần phối hợp; đó là lý do nên tạo user riêng theo workload.

### 7.6. Xóa user

~~~sql
DROP USER "old_collector"
~~~

Trước khi xóa:
- Xác nhận user không còn được cấu hình trong Telegraf hoặc ứng dụng.
- Xác nhận user không phải admin duy nhất.
- Ghi nhận database grants hiện có để audit.
- Xóa hoặc thay secret cũ trong secret store.

Không xóa admin cuối cùng trước khi tạo và kiểm tra một admin dự phòng.

## 8. Xác thực request qua HTTP API và CLI

### 8.1. HTTP Basic Authentication

Basic Authentication gửi username/password trong header Authorization. Ví dụ query API:

~~~bash
curl -G "https://influx.example:8086/query" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

Ví dụ write API:

~~~bash
curl -XPOST "https://influx.example:8086/write?db=telemetry" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --data-binary 'cpu,host=api-01 usage_user=0.65'
~~~

Các biến môi trường trong ví dụ phải được cấp từ secret manager hoặc môi trường chạy bảo mật. Dùng HTTPS; không dùng URL HTTP qua mạng không tin cậy vì Basic Auth chỉ Base64 credential.

### 8.2. Query string authentication

InfluxDB 1.x cũng chấp nhận username và password dưới tham số `u` và `p`:

~~~text
/query?u=<username>&p=<password>&q=SHOW+DATABASES
~~~

Không dùng cách này trong production nếu có thể tránh. Credential nằm trong URL có thể bị ghi vào access log, proxy log, browser history, tracing hoặc hệ thống quan sát request. Ưu tiên Basic Authentication qua HTTPS.

### 8.3. Đăng nhập bằng Influx CLI

Có thể xác thực CLI theo ba cách:
- Đặt `INFLUX_USERNAME` và `INFLUX_PASSWORD` trong môi trường rồi chạy `influx`.
- Dùng flags `-username` và `-password`.
- Mở shell `influx`, chạy lệnh `auth` và nhập username/password theo prompt.

Ví dụ cách nhập qua prompt:

~~~text
$ influx
Connected to http://localhost:8086
InfluxDB shell

> auth
username: dashboard_reader
password:
>
~~~

Không dùng lệnh hiển thị password ra terminal hoặc log. Tránh truyền password trực tiếp qua command-line flags trong môi trường nhiều user vì command line có thể xuất hiện trong process inspection hoặc lịch sử shell.

### 8.4. Token scheme trên v2-compatible endpoint của InfluxDB 1.8+

InfluxDB 1.8+ hỗ trợ endpoint tương thích v2 `/api/v2/*` với header:

~~~http
Authorization: Token <username>:<password>
~~~

Ví dụ:

~~~bash
curl -H "Authorization: Token $INFLUX_USER:$INFLUX_PASSWORD" \
  "https://influx.example:8086/api/v2/query"
~~~

Đây là cơ chế tương thích dùng username/password của InfluxDB 1.x theo định dạng header Token. Không nhầm nó với API token được tạo và quản lý theo mô hình token của InfluxDB 2.x. Với endpoint InfluxDB 1.x `/query` và `/write`, dùng phương thức authentication được tài liệu API v1 hỗ trợ.

### 8.5. JWT Bearer cho HTTP API

InfluxDB 1.x cũng có thể xác thực HTTP API bằng JWT nếu cấu hình `[http].shared-secret` với một secret mạnh. JWT chứa username và claim `exp` (thời điểm hết hạn), được ký bằng shared secret rồi gửi trong header:

~~~http
Authorization: Bearer <signed-jwt>
~~~

Cách này chỉ áp dụng cho HTTP API, không phải cách đăng nhập CLI thông thường. Token phải có thời hạn ngắn và được tạo bởi hệ thống đáng tin cậy. Bảo vệ shared secret như credential cấp cao; nếu secret bị lộ, người khác có thể tự tạo token hợp lệ. Không dùng JWT tự tạo bằng secret mặc định rỗng.

## 9. Tích hợp Telegraf với user chỉ có WRITE

### 9.1. Cấp quyền cho output plugin

Telegraf output plugin `outputs.influxdb` ghi dữ liệu vào database qua HTTP. Tạo user riêng và chỉ cấp WRITE:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD '<unique-telegraf-password>';

GRANT WRITE ON "telemetry" TO "telegraf_writer";
~~~

### 9.2. Cấu hình output

Trong `telegraf.conf`:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example:8086"]
  database = "telemetry"
  username = "telegraf_writer"
  password = "<secret-injected-at-deploy-time>"
~~~

Lưu password qua secret store hoặc cơ chế triển khai bảo mật; bảo vệ quyền đọc file cấu hình trên máy chạy Telegraf. Không commit password thật vào Git.

### 9.3. Kiểm chứng quyền của Telegraf

- Telegraf gửi point tới đúng database `telemetry`.
- Request write thành công với `telegraf_writer`.
- Query bằng chính `telegraf_writer` phải bị từ chối vì user chỉ có WRITE.
- Write vào database khác không được cấp quyền phải thất bại.
- Khi xoay password, cập nhật secret/config và restart/reload Telegraf theo quy trình của agent.

Nếu Telegraf cần query để kiểm tra hoặc enrich dữ liệu, hãy đánh giá nhu cầu thực tế rồi cấp thêm READ trên đúng database. Không cấp ALL PRIVILEGES chỉ để xử lý một thao tác thiếu quyền.

## 10. Thiết kế tài khoản theo workload

Một cách phân chia tài khoản thường dùng:

| Workload | User gợi ý | Quyền | Database |
| --- | --- | --- | --- |
| Telegraf collector | `telegraf_writer` | WRITE | `telemetry` |
| Dashboard | `dashboard_reader` | READ | `telemetry` |
| Query API chỉ đọc | `metrics_api_reader` | READ | `platform_metrics` |
| Service vừa đọc vừa ghi | `event_service` | ALL | `events` |
| Quản trị instance | `influx_admin` | Admin | Toàn instance |

Nguyên tắc vận hành:
1. Một user cho một workload hoặc một nhóm workload có cùng vòng đời secret.
2. Chỉ cấp quyền trên database cần thiết.
3. READ-only cho dashboard và query/reporting.
4. WRITE-only cho collector chỉ gửi dữ liệu.
5. ALL chỉ cho ứng dụng thực sự cần cả hai thao tác.
6. Admin dành cho operator; không nhúng admin credential trong container ingest hoặc ứng dụng.
7. Xoay password khi nhân sự, máy chủ hoặc secret có nguy cơ bị lộ.
8. Thu hồi user/grant cũ sau khi migration hoàn tất.

Mô hình InfluxDB 1.x không có quyền measurement-level. Nếu hai ứng dụng cần quyền khác nhau trên hai tập measurement nhưng đang dùng chung database, hãy xem lại database boundary hoặc đặt một lớp dịch vụ kiểm soát truy cập ở phía trước InfluxDB.

## 11. Các lớp bảo vệ bổ sung và giới hạn của InfluxDB 1.x

### 11.1. HTTPS và network boundary

Bật HTTPS native hoặc terminate TLS tại reverse proxy đáng tin cậy. Nếu TLS terminate ở proxy, bảo vệ cả kết nối proxy-to-InfluxDB bằng network isolation hoặc TLS nội bộ. Không truyền Basic Auth trên HTTP không mã hóa qua mạng.

Giới hạn cổng HTTP 8086 cho các client cần thiết. Đặt `bind-address` và firewall phù hợp với topology; không mở listener tới mọi mạng chỉ vì ứng dụng cần truy cập từ một subnet.

### 11.2. Bảo vệ debug và health endpoint

Nếu pprof được bật, bật `pprof-auth-enabled`. Nếu cần bảo vệ `/ping`, `/metrics`, `/status`, bật `ping-auth-enabled`. Kiểm tra endpoint nào phải public cho load balancer/monitoring; nếu cần public health probe, cân nhắc reverse proxy chỉ expose một health route tối thiểu thay vì mở mọi endpoint debug.

### 11.3. Bảo vệ plugin protocol

Authentication tích hợp của InfluxDB 1.x không tự xác thực mọi plugin listener. Tắt plugin không dùng; giới hạn Graphite/collectd/OpenTSDB/UDP listener bằng firewall và network policy. Nếu một protocol không hỗ trợ credential phù hợp, đặt gateway hoặc tunnel có xác thực trước listener.

### 11.4. Không xem built-in auth là đầy đủ cho mọi yêu cầu compliance

Tài liệu InfluxData khuyến nghị không chỉ dựa vào authentication/authorization tích hợp để bảo vệ dữ liệu khỏi tác nhân độc hại hoặc đáp ứng yêu cầu compliance nâng cao. Với endpoint công khai hoặc hệ thống nhạy cảm, cần thêm reverse proxy/gateway, TLS, firewall, audit, backup và kiểm soát vận hành phù hợp.

### 11.5. Phân biệt InfluxDB 1.x với mô hình token của 2.x

InfluxDB 1.x sử dụng user/password và quyền READ/WRITE theo database. InfluxDB 2.x sử dụng organization, bucket và API token với permission model khác. Không áp dụng lệnh `influx auth create` hoặc token permission của 2.x vào InfluxDB 1.x OSS InfluxQL user management.

InfluxDB 1.8+ có compatibility endpoint và token header riêng như đã nêu, nhưng nó không biến user database privilege của 1.x thành bucket-scoped API token model của 2.x.

## 12. Kiểm tra và xử lý lỗi xác thực/phân quyền

### 12.1. Phân biệt HTTP 401 và 403

| HTTP status | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu credential hoặc username/password không hợp lệ | Kiểm tra auth-enabled, Basic Auth header, secret và user tồn tại |
| `403 Forbidden` | User đã xác thực nhưng không có quyền thực hiện thao tác | Kiểm tra `SHOW GRANTS`, database và READ/WRITE |
| `200 OK` | Request hợp lệ và được phép | Kiểm tra nội dung response và dữ liệu thực tế |

### 12.2. Checklist điều tra 401

1. `[http].auth-enabled` có đang bật ở đúng instance không?
2. InfluxDB đã restart sau khi đổi cấu hình chưa?
3. User có tồn tại trong `SHOW USERS` không?
4. Client có gửi đúng credential và đúng scheme không?
5. Password có bị sai do quote/escape hoặc secret cũ không?
6. Request có đi qua proxy làm mất header Authorization không?
7. Instance còn ở trạng thái bootstrap chưa có admin user không?

### 12.3. Checklist điều tra 403

1. Xác định user thực sự được HTTP request sử dụng.
2. Chạy `SHOW GRANTS FOR "<username>"` bằng admin.
3. Kiểm tra tên database trong request có đúng không.
4. Xác định thao tác cần READ hay WRITE.
5. Kiểm tra user có chỉ được cấp quyền trên database khác không.
6. Cấp đúng quyền còn thiếu rồi thử lại; tránh cấp admin như một biện pháp sửa lỗi nhanh.

### 12.4. Các tình huống dễ gây hiểu nhầm

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Credential đúng nhưng request không xác thực | `auth-enabled` đang false nên credentials bị bỏ qua; hoặc client gửi sai scheme | Kiểm tra cấu hình và header/request thực tế |
| Đã bật auth nhưng không đăng nhập được khi instance mới | Chưa tạo admin user đầu tiên | Thực hiện bootstrap cục bộ, sau đó kiểm tra auth enforcement |
| Telegraf nhận 403 | User chưa có WRITE trên database output | `GRANT WRITE ON ... TO ...` |
| Dashboard nhận 403 | User chỉ có WRITE hoặc không có READ | Cấp READ trên database dashboard cần query |
| User đọc được một database nhưng không thấy database khác | Grants chỉ áp dụng theo database | Dùng `SHOW GRANTS` và kiểm tra boundary |
| `GRANT ALL ON db` nhưng không chạy được `CREATE DATABASE` | ALL chỉ là READ + WRITE trên db | Dùng admin user cho tác vụ quản trị |
| Đã bật auth nhưng Graphite listener vẫn nhận dữ liệu không credential | Plugin listener không dùng HTTP authentication | Tắt hoặc giới hạn listener bằng firewall/gateway |
| CLI chạy được nhưng app HTTP lỗi | CLI đang dùng credential qua env/prompt, app chưa gửi header | Kiểm tra cấu hình client và proxy |
| Đổi password nhưng Telegraf vẫn bị 401 | Secret trong agent chưa cập nhật | Cập nhật secret/config và restart/reload Telegraf |
| Endpoint `/debug/pprof` không được bảo vệ như mong muốn | `pprof-auth-enabled` chưa bật | Bật auth cho pprof và xác nhận auth-enabled/pprof-enabled |

## 13. Bài lab: tách quyền Telegraf và dashboard

### 13.1. Mục tiêu

Trên InfluxDB 1.x OSS, tạo:
- Admin: `influx_admin`.
- Writer: `telegraf_writer`.
- Reader: `dashboard_reader`.
- Database: `telemetry`.

Writer chỉ ghi dữ liệu; reader chỉ query; admin quản trị user/database.

### 13.2. Tạo database và user

Đăng nhập bằng admin trong Influx CLI:

~~~sql
CREATE DATABASE "telemetry";

CREATE USER "telegraf_writer" WITH PASSWORD '<writer-secret>';
CREATE USER "dashboard_reader" WITH PASSWORD '<reader-secret>';

GRANT WRITE ON "telemetry" TO "telegraf_writer";
GRANT READ ON "telemetry" TO "dashboard_reader";

SHOW USERS;
SHOW GRANTS FOR "telegraf_writer";
SHOW GRANTS FOR "dashboard_reader";
~~~

### 13.3. Bật authentication và HTTPS

Đảm bảo `[http]` có `auth-enabled = true`. Nếu triển khai HTTPS native, cấu hình certificate/private key và bật `https-enabled`. Restart InfluxDB theo cách vận hành của hệ thống.

Sau khi bật:
- Không credential phải nhận 401.
- Credential sai phải nhận 401.
- Writer query database phải nhận 403.
- Reader ghi point phải nhận 403.
- Writer ghi point vào `telemetry` phải thành công.
- Reader query `telemetry` phải thành công.

### 13.4. Thử request

Writer gửi một point:

~~~bash
curl -XPOST "https://influx.example:8086/write?db=telemetry" \
  --user "$INFLUX_WRITER:$INFLUX_WRITER_PASSWORD" \
  --data-binary 'temperature,site=factory-01 value=24.7'
~~~

Reader truy vấn:

~~~bash
curl -G "https://influx.example:8086/query" \
  --user "$INFLUX_READER:$INFLUX_READER_PASSWORD" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT * FROM temperature"
~~~

Dùng secret được cấp qua môi trường an toàn; không thay placeholder bằng password thật trong file bài học hoặc commit.

### 13.5. Tiêu chí nghiệm thu

- [ ] Authentication được bật và restart đã hoàn tất.
- [ ] Request không credential trả 401.
- [ ] `SHOW USERS` cho thấy admin và hai non-admin user.
- [ ] `SHOW GRANTS` xác nhận writer chỉ có WRITE trên `telemetry`.
- [ ] `SHOW GRANTS` xác nhận reader chỉ có READ trên `telemetry`.
- [ ] Writer ghi được point nhưng không query được database.
- [ ] Reader query được point nhưng không ghi được.
- [ ] User không có quyền không truy cập được database khác.
- [ ] Telegraf dùng writer account, dashboard dùng reader account.
- [ ] HTTPS và firewall/listener policy được kiểm tra.

## 14. Bài tập tự kiểm tra

### Bài 1 — Mặc định authentication

Nếu InfluxDB 1.x có `auth-enabled = false`, request có username/password có được kiểm tra không?

**Đáp án:** Không. Server chấp nhận request mà không kiểm tra credential; thông tin đăng nhập được gửi kèm bị bỏ qua.

### Bài 2 — Admin và non-admin

Admin user khác non-admin user ở điểm nào?

**Đáp án:** Admin có READ/WRITE trên mọi database và quyền quản trị instance. Non-admin chỉ có READ, WRITE hoặc ALL theo từng database được cấp.

### Bài 3 — Ý nghĩa ALL

`GRANT ALL ON "telemetry" TO "app"` có biến app thành admin không?

**Đáp án:** Không. Nó chỉ cấp READ và WRITE trên database `telemetry`.

### Bài 4 — ALL PRIVILEGES

Lệnh nào cấp quyền admin cho user hiện có?

**Đáp án:** `GRANT ALL PRIVILEGES TO "username"`.

### Bài 5 — Telegraf

Một Telegraf output chỉ ghi vào database `telemetry` cần quyền gì?

**Đáp án:** WRITE trên `telemetry`; không cần ALL PRIVILEGES.

### Bài 6 — Dashboard

Dashboard chỉ query dữ liệu cần quyền nào?

**Đáp án:** READ trên database chứa dữ liệu cần hiển thị.

### Bài 7 — Thu hồi WRITE

User có ALL trên database, sau đó admin chạy `REVOKE WRITE ON "telemetry" FROM "user"`. User còn quyền gì?

**Đáp án:** Còn READ trên database đó.

### Bài 8 — HTTP status

User gửi credential đúng nhưng không có quyền READ trên database và query dữ liệu. HTTP status mong đợi là gì?

**Đáp án:** 403 Forbidden. 401 dành cho credential thiếu hoặc sai.

### Bài 9 — Query string credentials

Vì sao không nên đặt password trong URL query string?

**Đáp án:** URL có thể bị ghi vào access log, proxy log, tracing hoặc browser history. Ưu tiên Basic Authentication qua HTTPS.

### Bài 10 — Listener khác HTTP

`auth-enabled = true` có tự bảo vệ Graphite/collectd listener không?

**Đáp án:** Không. Authentication tích hợp của InfluxDB 1.x áp dụng ở HTTP request scope; các plugin/service listener cần network restriction hoặc lớp bảo vệ riêng.

### Bài 11 — Bootstrap admin

Nếu bật auth khi chưa có user, vì sao vẫn có thể tạo admin đầu tiên?

**Đáp án:** InfluxDB có ngoại lệ bootstrap: khi chưa có user, nó chưa enforce authentication và chỉ chấp nhận query tạo admin user đầu tiên. Sau khi admin tồn tại, authentication được enforce.

### Bài 12 — Compatibility token

Header `Authorization: Token username:password` trên InfluxDB 1.8+ có phải API token của InfluxDB 2.x không?

**Đáp án:** Không. Đây là cơ chế tương thích trên `/api/v2/*` dùng credential user/password của InfluxDB 1.x.

## 15. Ghi nhớ

- Authentication xác minh user; authorization kiểm tra quyền trên database và thao tác.
- InfluxDB 1.x OSS mặc định tắt authentication; khi tắt, credential gửi kèm bị bỏ qua.
- Authentication tích hợp chỉ bảo vệ HTTP request; plugin listener như Graphite/collectd cần network protection riêng.
- Admin có quyền toàn instance; non-admin có READ, WRITE hoặc ALL theo từng database.
- `ALL ON database` là READ + WRITE trên database đó; `ALL PRIVILEGES` là vai trò admin.
- Dùng `CREATE USER`, `GRANT`, `REVOKE`, `SHOW USERS`, `SHOW GRANTS`, `SET PASSWORD` và `DROP USER` để quản trị vòng đời user.
- Bật `[http].auth-enabled = true`, bảo vệ pprof/ping và restart InfluxDB.
- Ưu tiên Basic Authentication qua HTTPS; tránh credentials trong URL.
- Tạo user riêng cho Telegraf writer và dashboard reader.
- HTTP 401 là lỗi xác thực; HTTP 403 là user đã xác thực nhưng thiếu quyền.
- Quyền InfluxDB 1.x OSS InfluxQL ở cấp database, không phải measurement/field.
- Kết hợp built-in auth với TLS, firewall, secret management và audit phù hợp.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Authentication and authorization: setup, user types, grants, revoke, password và HTTP errors](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/)
2. [InfluxDB 1 OSS — Authentication API: Basic, query string và Token compatibility authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/)
3. [InfluxDB 1 OSS — Configure InfluxDB: HTTP auth, HTTPS, pprof và ping settings](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB 1 OSS — Telegraf authentication: username/password trong outputs.influxdb](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/#authenticate-telegraf-requests-to-influxdb)
5. [InfluxDB 1 OSS — InfluxQL user management and authorization reference](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/)

*Nội dung tập trung vào InfluxDB OSS 1.x và mô hình user/privilege InfluxQL. InfluxDB Enterprise có thể cung cấp thêm cơ chế quản lý user/role riêng; hãy dùng tài liệu đúng edition nếu triển khai Enterprise. Các ví dụ password chỉ là placeholder. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
