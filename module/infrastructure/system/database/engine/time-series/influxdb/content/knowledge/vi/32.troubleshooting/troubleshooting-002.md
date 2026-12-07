# Lỗi 401, 403, token sai phạm vi và tài nguyên không tồn tại

> **Chương:** Xử lý sự cố  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chẩn đoán lỗi xác thực và phân quyền của InfluxDB; phân biệt credential không hợp lệ, quyền không đủ, token sai phạm vi, tài nguyên không tồn tại và lỗi định tuyến. Các ví dụ bao gồm InfluxDB 1.x, OSS 2.x, 3 Core và 3 Enterprise.

## 1. Bốn khái niệm cần tách biệt

Khi client nhận HTTP 401, 403 hoặc 404, không nên bắt đầu bằng cách tạo token mới hay cấp quyền quản trị. Trước hết cần xác định server đang từ chối danh tính, từ chối hành động, không tìm thấy tài nguyên hay không nhận ra endpoint.

**Authentication (xác thực)** trả lời: request có chứng minh được danh tính hợp lệ không? Ví dụ username/password hoặc API token có đúng, còn hiệu lực và được gửi theo đúng scheme không?

**Authorization (phân quyền)** trả lời: danh tính đã xác thực có được phép thực hiện hành động này không? Một token có thể đọc dữ liệu nhưng không được ghi; một user có thể truy vấn database A nhưng không được truy cập database B.

**Token scope (phạm vi token)** giới hạn token vào tài nguyên và hành động cụ thể. Scope thường bao gồm organization, bucket/database, quyền read/write hoặc quyền truy cập endpoint hệ thống.

**Resource existence (sự tồn tại của tài nguyên)** xác định tên hoặc ID trong request có trỏ tới tài nguyên thật hay không. Ví dụ organization, bucket, database hoặc endpoint có thể bị xóa, nhập sai hoặc không tồn tại trên instance mà client đang kết nối.

Một request chỉ thành công khi tất cả điều kiện cần thiết đều đúng:

~~~text
Request thành công
  = đúng server và endpoint
  + đúng cơ chế xác thực
  + credential hợp lệ
  + quyền đủ cho hành động
  + tài nguyên đích tồn tại
  + request hợp lệ với API/version
~~~

Lỗi 401/403/404 là dấu hiệu để thu hẹp phạm vi điều tra. Không phải mọi thế hệ InfluxDB đều ánh xạ lỗi thiếu quyền sang cùng một HTTP status; phải đọc response body và tài liệu API của endpoint cụ thể.

## 2. Phân biệt HTTP 401, 403 và 404

| Mã | Ý nghĩa chung | Nguyên nhân thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- | --- |
| 401 Unauthorized | Request chưa được xác thực thành công theo endpoint | Thiếu header, sai scheme, token sai/expired/revoked, username/password sai | Header Authorization, secret client đang dùng, token status |
| 403 Forbidden | Server nhận diện credential nhưng không cho phép hành động | Thiếu READ/WRITE, token không có quyền database hoặc system endpoint | Permission, resource scope, role |
| 404 Not Found | Route hoặc tài nguyên được yêu cầu không tồn tại theo API | Sai path, sai host/port, organization/bucket/database không tồn tại, sai ID | URL, API version, tên/ID resource |

### 2.1. 401 không luôn chỉ có nghĩa token sai

Trong InfluxDB 1.x, request không có credential hoặc credential sai trả 401. Trong OSS 2.x, response code chung mô tả 401 là thiếu hoặc sai credential; tuy nhiên một số endpoint ghi dữ liệu cũng mô tả token không đủ quyền ghi vào organization/bucket là 401. InfluxDB 3 Core write API cũng có thể trả 401 khi header thiếu/sai hoặc token không có quyền ghi database.

Vì vậy, nếu token có vẻ đúng nhưng vẫn nhận 401:
- Xác minh header và scheme trước.
- Xác minh token có còn hiệu lực.
- Kiểm tra quyền đối với đúng resource và action.
- Đọc trường message, code hoặc err trong response body.
- Đối chiếu API cụ thể, thay vì suy luận chỉ từ status code.

### 2.2. 403 thường là lỗi quyền, nhưng phải kiểm tra nơi phát sinh

Trong InfluxDB 1.x, user đã xác thực nhưng không có quyền database có thể nhận 403. InfluxDB OSS 2.x mô tả 403 là credential không có quyền trên resource. InfluxDB 3 Enterprise dùng 403 rất rõ cho trường hợp database token bị dùng gọi system endpoint như /health hoặc /ping.

Tuy nhiên 403 cũng có thể do reverse proxy, API gateway, WAF hoặc lớp SSO trả về. Nếu response là HTML của gateway thay vì JSON của InfluxDB, cần điều tra lớp proxy.

### 2.3. 404 không nhất thiết có nghĩa database đã bị xóa

404 có thể do:
- Tên hoặc ID organization, bucket hoặc database sai.
- Client gửi request tới sai instance, môi trường hoặc cluster.
- Dùng endpoint không thuộc phiên bản đang chạy.
- Reverse proxy không chuyển tiếp path hoặc route đó.
- Dùng sai HTTP method.
- Một endpoint có quy định riêng: ví dụ HEAD /ping của InfluxDB 3 Core/Enterprise trả 404 trong khi GET /ping được hỗ trợ.

Không nhầm truy vấn trả về 0 dòng với lỗi tài nguyên không tồn tại. Một truy vấn hợp lệ có thể trả kết quả rỗng vì khoảng thời gian không có điểm dữ liệu; đây không phải lỗi xác thực.

## 3. Khác biệt xác thực theo thế hệ InfluxDB

| Sản phẩm | Cách xác thực thường dùng | Mô hình phân quyền | Lưu ý khi chẩn đoán |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | Basic username/password; query parameters; v2-compatible API có Token scheme | User admin hoặc non-admin với READ/WRITE/ALL theo database | 401 nếu credential thiếu/sai; 403 nếu user đã xác thực nhưng thiếu quyền |
| InfluxDB OSS 2.x | Authorization: Token API_TOKEN | Token gắn organization và permission trên resource, thường là bucket | 401/403 tùy endpoint; kiểm tra org, bucket và read/write |
| InfluxDB 3 Core | Bearer cho native API; Token cho v1/v2 compatibility API; Basic/query auth cho v1 compatibility | Tài liệu Core mô tả operator token và named admin token với quyền quản trị đầy đủ | Không mặc định áp dụng cú pháp resource token của Enterprise |
| InfluxDB 3 Enterprise | Bearer cho native API; Token cho v1/v2 compatibility API | Admin token, database resource token và system resource token | Database token không tự có quyền gọi /health, /ping hoặc /metrics |

Không lấy ví dụ token của InfluxDB 2.x áp dụng nguyên trạng cho native API InfluxDB 3. Cũng không lấy cú pháp db:... của Enterprise áp dụng cho Core nếu deployment đang chạy Core.

## 4. InfluxDB 1.x: username, password và quyền theo database

### 4.1. Kiểm tra authentication có được bật không

Trong InfluxDB 1.x, authentication bị tắt mặc định. Khi tắt, server chấp nhận request mà không kiểm tra credential; credential gửi kèm bị bỏ qua. Khi bật, mỗi HTTP request cần credential hợp lệ.

Cấu hình nằm trong phần [http]:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

Sau khi bật authentication, cần có ít nhất một admin user. Nếu chưa có user admin, InfluxDB 1.x có quy tắc bootstrap riêng và chưa enforce authentication như khi đã có admin user.

Nếu cấu hình môi trường đã bật auth nhưng client vẫn gửi token theo kiểu InfluxDB 2.x, request có thể không được diễn giải đúng. Kiểm tra đúng phiên bản API và cách client gửi credential.

### 4.2. Cách gửi credential

Basic authentication:

~~~bash
curl -i \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  "http://localhost:8086/query?q=SHOW+DATABASES"
~~~

Query-string authentication dùng tham số u và p:

~~~text
/query?u=username&p=password&q=SHOW+DATABASES
~~~

Không nên dùng query-string authentication trong production vì URL có thể bị ghi vào access log, proxy log, browser history hoặc hệ thống giám sát.

Với endpoint tương thích v2 trong InfluxDB 1.8+, có thể dùng header:

~~~http
Authorization: Token username:password
~~~

Giá trị sau Token là username và password InfluxDB 1.x phân tách bằng dấu hai chấm. Đây không phải API token của InfluxDB OSS 2.x.

### 4.3. Kiểm tra quyền READ/WRITE

Non-admin user được cấp quyền theo từng database:
- READ: đọc dữ liệu database.
- WRITE: ghi dữ liệu database.
- ALL: cả đọc và ghi.

User mới không tự có quyền trên database. Admin có thể kiểm tra:

~~~sql
SHOW GRANTS FOR "telegraf_writer"
~~~

Cấp quyền ghi cho Telegraf:

~~~sql
GRANT WRITE ON "telemetry" TO "telegraf_writer"
~~~

Cấp quyền đọc cho dashboard:

~~~sql
GRANT READ ON "telemetry" TO "dashboard_reader"
~~~

Nếu một user cần cả đọc và ghi:

~~~sql
GRANT ALL ON "telemetry" TO "service_user"
~~~

Không cấp ALL PRIVILEGES cho Telegraf hoặc dashboard chỉ để xử lý lỗi. Telegraf thường chỉ cần WRITE; ứng dụng dashboard thường chỉ cần READ.

Nếu nhận 403, kiểm tra database thực tế trong request có đúng telemetry không. Quyền WRITE trên database telemetry không cấp quyền ghi vào database telemetry_archive.

### 4.4. Checklist riêng cho InfluxDB 1.x

1. Xác minh đúng host, port và database.
2. Kiểm tra [http].auth-enabled.
3. Xác minh client dùng Basic hoặc cơ chế tương thích đúng endpoint.
4. Xác minh username/password không có newline hoặc khoảng trắng thừa khi inject secret.
5. Dùng SHOW GRANTS FOR để xem quyền.
6. Kiểm tra database có tồn tại bằng SHOW DATABASES.
7. Cấp đúng READ hoặc WRITE trên database cần dùng.
8. Kiểm tra Telegraf username và password trong output plugin nếu sử dụng outputs.influxdb.

## 5. InfluxDB OSS 2.x: API token và phạm vi organization/bucket

### 5.1. Header xác thực

InfluxDB OSS 2.x dùng API token trong header Authorization với scheme Token:

~~~bash
curl -i \
  --header "Authorization: Token $INFLUX_TOKEN" \
  "http://localhost:8086/api/v2/buckets"
~~~

Không đổi Token thành Bearer theo thói quen của OAuth API khác. Dùng đúng scheme trong tài liệu và client library của InfluxDB OSS 2.x.

### 5.2. Token có permission theo resource

Token OSS 2.x có thể cấp quyền read hoặc write cho resource cụ thể trong organization:
- Read bucket A không đồng nghĩa read bucket B.
- Write bucket A không đồng nghĩa write bucket B.
- Token thuộc organization này không tự cấp quyền trên organization khác.
- All Access token có quyền read/write trên toàn bộ resource của một organization.
- Operator token có phạm vi quản trị rộng hơn, không nên dùng làm credential ứng dụng thường ngày.

Ví dụ một token chỉ có quyền ghi bucket telemetry có thể ghi thành công vào bucket đó nhưng bị từ chối khi client đổi cấu hình sang bucket archive.

### 5.3. Kiểm tra và tạo token có phạm vi phù hợp

Dùng operator/admin token để kiểm tra authorization và resource. Không dùng token ứng dụng thiếu quyền để tự gọi API quản trị rồi kết luận bucket không tồn tại.

Ví dụ tạo token chỉ có quyền đọc và ghi bucket được chỉ định:

~~~bash
influx auth create \
  --org "factory-ops" \
  --read-bucket "$TELEMETRY_BUCKET_ID" \
  --write-bucket "$TELEMETRY_BUCKET_ID" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --description "Telemetry service read-write"
~~~

Thay TELEMETRY_BUCKET_ID bằng bucket ID thật. Nếu ứng dụng chỉ ghi, bỏ --read-bucket; nếu chỉ đọc, bỏ --write-bucket.

Các quyền của authorization không thể sửa trực tiếp sau khi token đã tạo. Nếu scope sai, tạo token mới với quyền chính xác, cập nhật secret của client, xác minh hoạt động rồi mới thu hồi token cũ. Token cũng ngừng hoạt động nếu user tạo token bị xóa; cần xem xét owner của token trong quy trình quản trị.

### 5.4. Kiểm tra API trả 401 hay 403

Tài liệu response code chung của OSS 2.x mô tả:
- 401: thiếu hoặc credential không hợp lệ.
- 403: credential không có quyền trên resource.
- 404: resource được yêu cầu không tồn tại.

Tuy nhiên, tài liệu một số endpoint ghi dữ liệu mô tả 401 cả khi token không đủ quyền ghi vào organization/bucket. Vì vậy, với write request, không chỉ dựa vào 401 để kết luận token bị sai. Đọc JSON response body và kiểm tra permission của bucket.

### 5.5. Kiểm tra organization và bucket

Với quyền quản trị phù hợp, xác minh:
- Organization name và ID có đúng không.
- Bucket name và ID có đúng không.
- Bucket thuộc organization nào.
- Token được tạo trong organization nào.
- Request gửi đúng org/orgID và bucket/bucket ID.
- Bucket có bị xóa hoặc đổi tên trong cấu hình client không.

API 2.x có thể trả 404 với message cụ thể như organization name hoặc organization ID không tìm thấy. Nếu tên bucket đúng nhưng ID trong cấu hình cũ, cập nhật ID từ resource hiện tại thay vì cấp thêm quyền rộng.

### 5.6. Token inactive hoặc bị thu hồi

Authorization có trạng thái active hoặc inactive. Token inactive bị từ chối. Khi điều tra:
- Xác minh token đúng instance và organization.
- Kiểm tra token còn active không.
- Kiểm tra token có bị xóa/revoke không.
- Kiểm tra expiry nếu hệ thống quản lý vòng đời token.
- Kiểm tra secret mới đã được triển khai tới tất cả Telegraf agent, ứng dụng và worker chưa.

Token value chỉ được hiển thị khi tạo authorization. Không cố tìm plaintext token trong database nội bộ hoặc log. Nếu mất token, tạo token thay thế và phân phối qua secret manager.

## 6. InfluxDB 3 Core: token cho native API và compatibility API

### 6.1. Scheme xác thực theo endpoint

Với native API, dùng Bearer:

~~~http
Authorization: Bearer AUTH_TOKEN
~~~

Với v1/v2 compatibility endpoint:
- Token scheme dùng cho v1/v2 compatibility API.
- Basic authentication dùng password làm token; username bị bỏ qua.
- Query-string authentication dùng tham số p làm token cho /write và /query compatibility.

Ví dụ native query:

~~~bash
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT COUNT(*) FROM sensor_readings" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

Ví dụ v1-compatible write dùng Basic trong đó password là token:

~~~bash
curl "http://localhost:8181/write?db=telemetry&precision=s" \
  --user ":$INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,room=lab temperature=22.5 1730000000'
~~~

Không truyền token qua query string nếu có thể dùng Authorization header. Query string dễ bị ghi vào access log.

### 6.2. Phân biệt token Core với resource token Enterprise

Tài liệu InfluxDB 3 Core mô tả operator token _admin và named admin token. Admin token có quyền quản trị đầy đủ trên instance. Operator token không thể xóa và có thể được regenerate; named admin token có thể có expiry và được quản lý riêng.

Không áp dụng lệnh tạo database/system resource token của Enterprise cho Core nếu deployment đang chạy Core. Vì admin token Core có phạm vi rất rộng, phải giữ token trong secret manager, giới hạn người biết và không đặt vào Telegraf/Grafana nếu không cần quyền quản trị.

Nếu Core trả 401:
- Kiểm tra server có bật authentication không.
- Kiểm tra Authorization có đúng scheme với endpoint không.
- Kiểm tra token có phải token của đúng instance không.
- Kiểm tra token có bị regenerate/revoke hoặc hết hạn (đối với named token) không.
- Với write API, lưu ý tài liệu Core ghi 401 có thể xuất hiện cả khi token không có quyền ghi database.

### 6.3. 404 trong InfluxDB 3 Core

Write API Core có thể trả 404 khi resource như database hoặc organization được yêu cầu không tồn tại. Response body chứa loại resource và tên resource để hỗ trợ chẩn đoán.

Một trường hợp đặc biệt: HEAD /ping trả 404; dùng GET /ping để lấy thông tin version/build. Vì vậy, nếu health monitor hoặc load balancer dùng HEAD và nhận 404, kiểm tra method trước khi kết luận server thiếu endpoint.

## 7. InfluxDB 3 Enterprise: database token và system token

InfluxDB 3 Enterprise có mô hình ABAC và resource token với phạm vi chi tiết. Một token có thể có quyền trên một database nhưng không có quyền trên database khác; quyền read không tự bao gồm write.

### 7.1. Tạo database token đúng scope

Ví dụ token chỉ ghi vào database telemetry:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer"
~~~

Token chỉ đọc:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader"
~~~

Token đọc và ghi:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-service"
~~~

Lệnh tạo token cần được thực hiện bởi identity có quyền quản lý token. Raw token chỉ xuất hiện khi tạo; lưu ngay vào secret manager và không ghi vào ticket, chat hoặc log.

### 7.2. Database token không phải system token

Đây là nguyên nhân thường gặp khiến health check báo 403 dù query dữ liệu vẫn thành công.

Một database token như:

~~~text
db:telemetry:read
~~~

có quyền đọc database telemetry, nhưng không mặc nhiên được gọi endpoint hệ thống /health, /ping hoặc /metrics.

Tạo system token riêng cho health endpoint:

~~~bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "load-balancer-health"
~~~

Nếu cần ping/version information:

~~~bash
influxdb3 create token \
  --permission "system:ping:read" \
  --name "monitoring-ping"
~~~

Một database token gọi /health hoặc /ping có thể nhận 403 theo tài liệu Enterprise. Đây là từ chối quyền system resource, không có nghĩa database token bị hỏng hoặc database không truy cập được.

### 7.3. Phân biệt 401 và 403 trên Enterprise 3

- 401: thiếu hoặc không xác thực được token theo endpoint.
- 403: token hợp lệ nhưng không có permission cho resource/action đang yêu cầu.
- 404: resource không tồn tại hoặc endpoint/method không được hỗ trợ theo route cụ thể.

Ví dụ:
- Token bị xóa hoặc gửi sai → xác minh authentication, thường nhận 401.
- Token db:telemetry:read gọi /health → 403 vì thiếu system:health:read.
- Token có quyền trên telemetry nhưng request ghi vào archive → thiếu database scope; status cụ thể phụ thuộc API endpoint, nên đọc response body và xác minh token permissions.
- Database archive chưa được tạo → endpoint write có thể trả 404 resource not found.

Không giải quyết 403 bằng cách thay mọi client sang admin token. Hãy cấp đúng permission trên đúng database hoặc system resource.

## 8. Cây quyết định chẩn đoán nhanh

~~~mermaid
flowchart TD
    A["Nhận HTTP 401 / 403 / 404"] --> B["Kiểm tra response headers và body"]
    B --> C{"Response do InfluxDB trả?"}
    C -->|Không| D["Kiểm tra proxy, gateway, WAF, SSO và route"]
    C -->|Có| E{"Status code?"}
    E -->|401| F["Kiểm tra auth scheme, token/password, expiry, revoke"]
    F --> G["Kiểm tra scope nếu endpoint ghi có thể trả 401 khi thiếu quyền"]
    E -->|403| H["Credential hợp lệ? Kiểm tra action, database/bucket và system scope"]
    E -->|404| I["Kiểm tra method, path, host, API version và resource name/ID"]
    G --> J["Thử lại với quyền tối thiểu đã xác minh"]
    H --> J
    I --> K["Xác minh resource bằng identity quản trị phù hợp"]
    D --> L["So sánh request qua proxy và backend trực tiếp"]
    K --> J
    L --> J
~~~

## 9. Quy trình điều tra từng bước

### Bước 1 — Ghi nhận request chính xác

Thu thập:
- InfluxDB version, edition và địa chỉ endpoint.
- HTTP method, host, port và path.
- Database/bucket/organization được gửi trong path, query string hoặc body.
- HTTP status, response body, Content-Type, WWW-Authenticate và request ID nếu có.
- Client nào phát request: Telegraf, Grafana, SDK, CLI, proxy hay health monitor.

Redact token, password và query có dữ liệu nhạy cảm trước khi chia sẻ log. Không bật verbose HTTP logging ở production nếu logger có thể ghi Authorization header.

### Bước 2 — Xác định response đến từ lớp nào

Dùng curl -i để xem status, header và body. Tránh curl -v khi chưa kiểm soát việc log credential.

So sánh:
1. Request qua public/reverse-proxy endpoint.
2. Request tới backend InfluxDB trực tiếp trong mạng tin cậy.

Nếu backend trả 200 nhưng proxy trả 401/403/404, điều tra:
- Header Authorization có được chuyển tiếp không.
- Proxy có rewrite path hoặc query string không.
- Gateway có yêu cầu SSO/API key riêng không.
- WAF có chặn method hoặc path không.
- Proxy có route nhầm sang instance khác không.

Nếu cả hai cùng trả lỗi, tiếp tục kiểm tra auth, scope và resource trong InfluxDB.

### Bước 3 — Xác minh scheme và header

Đối chiếu endpoint với scheme:

| Endpoint/client | Header/cách gửi |
| --- | --- |
| InfluxDB 1.x HTTP API | Basic username/password hoặc query parameters u, p; tránh query parameters trong production |
| InfluxDB 1.8+ v2-compatible API | Authorization: Token username:password |
| InfluxDB OSS 2.x | Authorization: Token API_TOKEN |
| InfluxDB 3 native API | Authorization: Bearer AUTH_TOKEN |
| InfluxDB 3 v1/v2 compatibility | Scheme Token/Basic/query auth theo compatibility endpoint |

Kiểm tra lỗi cấu hình thường gặp:
- Client gửi Bearer tới endpoint OSS 2.x vốn mong Token.
- Client gửi Token tới native API InfluxDB 3 thay vì Bearer.
- Telegraf vẫn dùng token cũ sau khi secret được rotate.
- Header bị proxy xóa hoặc thay đổi.
- Token có dấu nháy, khoảng trắng hoặc newline khi được đọc từ file.
- Biến môi trường không được service account nạp.
- Token của staging được gửi tới production hoặc ngược lại.

### Bước 4 — Xác minh token và vòng đời credential

Với user/password:
- Xác minh user tồn tại và chưa bị disable.
- Xác minh password đang dùng là bản hiện hành.
- Kiểm tra secret store, systemd environment, Windows service environment hoặc container secret mount.
- Nếu password vừa đổi, cập nhật tất cả client liên quan.

Với API token:
- Xác minh token thuộc đúng server/organization/instance.
- Kiểm tra token còn active và chưa bị revoke.
- Kiểm tra expiry nếu token có thời hạn.
- Xác minh token chưa bị thay thế trong một deployment nhưng client vẫn giữ giá trị cũ.
- Nếu raw token bị mất hoặc nghi bị lộ, tạo token mới và thu hồi token cũ theo quy trình.

Không gửi token nguyên văn qua chat hoặc issue. Có thể so sánh tên token, ID, thời điểm tạo, expiry và fingerprint đã được tổ chức phê duyệt; không đưa raw token vào log để tìm kiếm.

### Bước 5 — Xác minh permission và scope

Kiểm tra chính xác:
- Hành động là read, write hay quản trị.
- Resource là database, bucket, organization hay system endpoint.
- Resource ID/name trong request có đúng không.
- Token có permission trên resource đó không.
- Token có đang bị giới hạn vào organization khác không.
- Ứng dụng đang dùng token nào, không chỉ token mà operator nghĩ nó đang dùng.

Với InfluxDB 1.x, dùng SHOW GRANTS FOR user.

Với OSS 2.x, kiểm tra authorization và resource bằng identity quản trị phù hợp. Token chỉ đọc không thể được dùng làm writer; token bucket A không cấp quyền bucket B.

Với Enterprise 3, kiểm tra danh sách permission dạng db:NAME:read,write và system:RESOURCE:read. Không nhầm database resource token với system token.

### Bước 6 — Xác minh tài nguyên tồn tại

Dùng identity có quyền inventory phù hợp để kiểm tra:
- Organization đúng name và ID.
- Bucket đúng name và ID.
- Database đúng tên.
- Resource chưa bị xóa hoặc đổi tên.
- Request có đang trỏ vào cluster/region khác không.

Nếu request dùng ID, đối chiếu ID với resource hiện tại thay vì chỉ so tên hiển thị. Nếu dùng tên database, kiểm tra chính tả, dấu gạch dưới, chữ hoa/thường và ký tự đặc biệt.

### Bước 7 — Kiểm tra endpoint và HTTP method

Nếu nhận 404:
- Kiểm tra server version và API endpoint.
- Kiểm tra method GET/POST/HEAD.
- Kiểm tra path có bị proxy rewrite không.
- Kiểm tra compatibility API có được client/server hỗ trợ không.
- Với InfluxDB 3 Core/Enterprise, dùng GET cho /ping; HEAD trả 404.
- Nếu dùng InfluxDB 3 Cloud, /health không được hỗ trợ và trả 404; dùng /ping theo tài liệu Cloud.

Không tạo database/bucket mới ngay khi nhận 404. Trước tiên xác minh request có trỏ nhầm môi trường hoặc endpoint không.

### Bước 8 — Retest với quyền tối thiểu

Sau khi xác định nguyên nhân:
1. Tạo hoặc điều chỉnh đúng credential theo policy.
2. Cập nhật secret cho đúng client.
3. Chạy một request kiểm tra nhỏ.
4. Xác nhận read/write chỉ thành công trên resource được phép.
5. Xác nhận các resource ngoài scope vẫn bị từ chối.
6. Thu hồi credential cũ nếu không còn sử dụng.
7. Ghi lại tên token, owner, permission và ngày kiểm tra; không ghi raw token.

## 10. Các lệnh kiểm tra an toàn

### 10.1. InfluxDB 1.x: xác minh đăng nhập và database

Kiểm tra danh sách database bằng Basic auth:

~~~bash
curl -i \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  "http://localhost:8086/query?q=SHOW+DATABASES"
~~~

Sau đó dùng InfluxQL trong CLI với user quản trị để kiểm tra quyền:

~~~sql
SHOW USERS
SHOW GRANTS FOR "telegraf_writer"
SHOW DATABASES
~~~

Nếu SHOW DATABASES chỉ hiển thị database mà user có quyền truy cập, không kết luận database khác đã bị xóa. Dùng admin identity để kiểm tra inventory.

### 10.2. InfluxDB OSS 2.x: kiểm tra bucket qua API

Với token quản trị hoặc token có quyền đọc resource cần thiết:

~~~bash
curl -i \
  --header "Authorization: Token $INFLUX_OPERATOR_TOKEN" \
  "http://localhost:8086/api/v2/buckets?orgID=$INFLUX_ORG_ID"
~~~

Để kiểm tra write trên môi trường test, dùng bucket test và dữ liệu probe riêng:

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=auth_probe&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'auth_probe,source=diagnostic value=1i 1730000000000000000'
~~~

Response 204 cho biết write được chấp nhận. Không chạy lệnh ghi probe vào bucket production nếu chưa được phép; xóa dữ liệu test theo retention riêng.

### 10.3. InfluxDB 3 Core: kiểm tra native API

Ví dụ query SQL tới database đã tồn tại:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW TABLES" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json"
~~~

Nếu trả 401, kiểm tra token và native API scheme. Nếu trả 404, đọc message để xác định database/resource nào không tìm thấy; đồng thời kiểm tra đúng method/path và server instance.

### 10.4. InfluxDB 3 Enterprise: kiểm tra system scope

Một database token không đủ quyền cho health endpoint. Dùng system token:

~~~bash
curl -i "http://localhost:8181/health" \
  --header "Authorization: Bearer $INFLUX_SYSTEM_HEALTH_TOKEN"
~~~

Nếu database token trả 403 trên /health, đó có thể là hành vi đúng theo permission model. Tạo token có system:health:read thay vì cấp admin token cho load balancer.

## 11. Các lỗi thường gặp theo client

| Client | Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- | --- |
| Telegraf → InfluxDB 1.x | 401 | Username/password sai hoặc auth mode không khớp | Kiểm tra outputs.influxdb và user |
| Telegraf → InfluxDB 1.x | 403 | User không có WRITE trên database đích | GRANT WRITE đúng database |
| Telegraf → InfluxDB 2.x | 401 | Header token thiếu/sai; token có thể thiếu write permission tùy endpoint | Kiểm tra Authorization: Token, bucket và permission |
| Telegraf → InfluxDB 3 Enterprise | 403 hoặc lỗi auth | Database token không có write trên database | Tạo resource token db:database:write |
| Grafana → InfluxDB 2.x | 401/403 | Token read thiếu bucket hoặc organization sai | Cấp READ đúng bucket và kiểm tra org |
| Grafana → InfluxDB 3 Enterprise | 403 | Dùng token database khác hoặc chỉ có write | Cấp db:database:read |
| Load balancer → InfluxDB 3 Enterprise | 403 trên /health | Dùng database token thay system token | Cấp system:health:read |
| Client qua reverse proxy | 401/403/404 nhưng backend trực tiếp hoạt động | Header bị strip, path rewrite hoặc gateway policy | Sửa proxy forwarding và route |
| API resource lookup | 404 | Organization/bucket/database ID hoặc tên sai | Xác minh resource bằng admin identity |
| Health probe InfluxDB 3 | 404 | Dùng HEAD /ping | Dùng GET /ping |

## 12. Các mã lỗi dễ nhầm với lỗi xác thực

Không nên xử lý mọi lỗi HTTP bằng cách thay token.

| Mã | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| 400 | Payload, query parameter hoặc Line Protocol không hợp lệ | Kiểm tra body, precision, tên field và cú pháp |
| 404 | Endpoint/resource không tồn tại | Kiểm tra route, method, API version và resource |
| 413 | Request body vượt giới hạn | Kiểm tra batch size và proxy body limit |
| 422 | Body đúng định dạng nhưng không hợp lệ về ngữ nghĩa | Đọc chi tiết validation error |
| 429 | Rate limit | Giảm tốc độ, backoff và tôn trọng Retry-After nếu có |
| 500 | Lỗi nội bộ server | Kiểm tra server logs và request ID |
| 503 | Server tạm thời không sẵn sàng | Kiểm tra health, capacity, maintenance và Retry-After |

Với InfluxDB 3 Core, write API dùng 204 khi ingest thành công, 400 khi một phần hoặc toàn bộ điểm bị từ chối do payload/schema/retention, 401 cho auth hoặc quyền ghi, 404 khi resource như database không tìm thấy và 503 khi server tạm thời không thể nhận write.

## 13. Bảo mật khi xử lý token và quyền

- Không ghi raw token, password hoặc Authorization header vào log.
- Không gửi token trong query string nếu endpoint hỗ trợ Authorization header.
- Không dùng operator/admin token cho Telegraf, Grafana hoặc ứng dụng chỉ cần read/write dữ liệu.
- Tạo token riêng theo workload: writer, reader, health monitor và automation.
- Đặt expiry khi policy yêu cầu; theo dõi lịch rotate trước khi token hết hạn.
- Khi nghi token bị lộ, tạo token thay thế, cập nhật client, xác minh rồi revoke token cũ.
- Giữ secret trong secret manager hoặc secret mount có quyền hạn chế.
- Kiểm tra TLS certificate và hostname; không tắt TLS verification để làm biến mất lỗi kết nối.
- Kiểm tra audit log và lịch sử thay đổi quyền sau khi phát hiện truy cập bất thường.
- Định kỳ thử cả quyền được phép lẫn quyền phải bị từ chối để phát hiện scope quá rộng.

## 14. Tình huống thực tế: Telegraf ghi được ở môi trường test nhưng lỗi ở production

Một Telegraf agent ghi metrics thành công vào bucket telemetry_test, nhưng production trả 401.

Cách điều tra:
1. So sánh URL, host, port và API path giữa hai môi trường.
2. Xác minh production đang dùng token nào qua secret reference, không in token ra log.
3. Kiểm tra token có thuộc organization production không.
4. Kiểm tra bucket production có đúng ID/tên không.
5. Xác minh token có WRITE trên bucket production.
6. Kiểm tra authorization còn active không.
7. Kiểm tra proxy production có chuyển tiếp Authorization không.
8. Tạo token writer đúng scope production nếu cần.
9. Cập nhật secret mount và restart/reload Telegraf theo quy trình.
10. Gửi một batch nhỏ, kiểm tra response code và xác minh điểm đã ghi.

Không cấp All Access hoặc Operator token cho Telegraf chỉ để làm request thành công. Lỗi xuất phát từ scope nên được sửa ở đúng scope.

## 15. Tình huống thực tế: Grafana query được nhưng health monitor nhận 403

Một InfluxDB 3 Enterprise dùng database token db:telemetry:read cho Grafana. Query dashboard thành công, nhưng health monitor gọi /health nhận 403.

Đây là kết quả phù hợp với mô hình quyền:
- Grafana có quyền read trên database telemetry.
- /health là system endpoint.
- Database token không có quyền system:health:read.

Cách xử lý:
1. Giữ token Grafana ở scope db:telemetry:read.
2. Tạo token riêng system:health:read cho health monitor.
3. Lưu token health vào secret manager riêng.
4. Cập nhật probe để dùng system token.
5. Kiểm tra /health trả 200.
6. Xác nhận token Grafana vẫn không được quyền truy cập system endpoint.

Kết quả mong muốn là mỗi workload chỉ có quyền cần thiết.

## 16. Bài thực hành có đáp án

**Bài 1 — 401 trên InfluxDB 1.x.** Request không gửi username/password khi auth-enabled=true và server đã có admin user. Cần kiểm tra gì?

**Đáp án:** Xác minh client gửi Basic hoặc cơ chế auth được endpoint hỗ trợ; kiểm tra username/password và cấu hình auth của server.

**Bài 2 — 403 trên InfluxDB 1.x.** User đã đăng nhập được nhưng ghi vào database archive thất bại. Quyền nào cần kiểm tra?

**Đáp án:** Dùng SHOW GRANTS FOR user; user cần WRITE hoặc ALL trên database archive.

**Bài 3 — Token OSS 2.x.** Token có READ trên bucket telemetry nhưng Telegraf dùng token đó để ghi. Vì sao lỗi?

**Đáp án:** READ không bao gồm WRITE. Tạo token có write trên đúng bucket; không cấp All Access nếu không cần.

**Bài 4 — 401 trên write API OSS 2.x.** Token nhìn có vẻ hợp lệ nhưng API vẫn trả 401. Có thể kết luận token sai không?

**Đáp án:** Không. Một số write endpoint mô tả 401 cả khi token thiếu permission ghi vào organization/bucket. Kiểm tra header, token status, organization, bucket và response body.

**Bài 5 — 403 trên /health Enterprise 3.** Database token db:telemetry:read gọi /health và nhận 403. Cách sửa?

**Đáp án:** Tạo system token có system:health:read cho health monitor. Không đổi Grafana sang admin token.

**Bài 6 — 404 trên InfluxDB 3 write.** Response body báo database archive không tồn tại. Nên làm gì?

**Đáp án:** Dùng identity quản trị phù hợp xác minh database trên đúng instance; kiểm tra tên/ID, môi trường và cấu hình client. Chỉ tạo database nếu đó là thay đổi được yêu cầu.

**Bài 7 — 404 trên /ping.** Load balancer dùng HEAD và báo backend InfluxDB 3 Core không tồn tại. Vì sao?

**Đáp án:** Endpoint /ping yêu cầu GET; HEAD trả 404. Đổi probe sang GET.

**Bài 8 — Proxy trả 401.** Gọi trực tiếp backend bằng cùng credential thành công nhưng qua proxy thất bại. Cần kiểm tra lớp nào?

**Đáp án:** Kiểm tra Authorization forwarding, path/query rewrite, gateway auth và route upstream. So sánh status/body/header của hai response.

**Bài 9 — Token hết hạn.** Một ứng dụng bắt đầu lỗi sau ngày hết hạn token. Có nên cấp admin token lâu dài?

**Đáp án:** Không. Tạo token mới với scope và expiry phù hợp, cập nhật secret, xác minh ứng dụng và thu hồi token cũ.

**Bài 10 — Query trả rỗng.** API query trả 200 nhưng không có dòng dữ liệu. Đây có phải 404 hoặc lỗi token không?

**Đáp án:** Không nhất thiết. Kiểm tra time range, database/bucket, measurement/table, tag filter và timestamp. Một truy vấn hợp lệ có thể không tìm thấy điểm nào.

## 17. Checklist production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đã xác định đúng InfluxDB version và edition? | Dùng đúng auth scheme/API |
| Endpoint | Host, port, path và method có chính xác? | Không route nhầm instance |
| Authentication | Credential có hợp lệ và còn hiệu lực? | Không 401 do secret cũ |
| Scheme | Basic, Token hay Bearer đúng endpoint? | Header được gửi đúng |
| Scope | Token có đúng organization/database/bucket? | Không sai resource scope |
| Action | Có READ hay WRITE đúng nhu cầu? | Không thiếu permission |
| System access | Health token có quyền system endpoint? | Không dùng database token thay system token |
| Resource | Organization/bucket/database có tồn tại? | Xác minh bằng identity phù hợp |
| Proxy | Authorization và URI được giữ nguyên? | Backend/proxy cho kết quả nhất quán |
| Status body | Đã đọc JSON message/code/err? | Không suy luận chỉ từ status |
| Secret handling | Token/password có bị ghi log hoặc chia sẻ? | Raw secret được bảo vệ |
| Rotation | Có quy trình thay token và thu hồi token cũ? | Không gây gián đoạn ứng dụng |
| Least privilege | Token có quyền tối thiểu? | Writer không có admin, reader không có write |
| Verification | Đã thử request hợp lệ và request ngoài scope? | Quyền đúng cả allow lẫn deny |
| Monitoring | Có cảnh báo 401/403/404 tăng đột biến? | Phát hiện secret/config drift |
| Runbook | Có owner và quy trình xử lý? | Có thể lặp lại khi xảy ra sự cố |

## 18. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/) — auth-enabled, user type, quyền READ/WRITE/ALL và HTTP 401/403.
2. [InfluxDB 1.x — Authentication API](https://docs.influxdata.com/influxdb/v1/api/authentication/) — Basic, query-string và Token scheme cho v2-compatible endpoints.
3. [InfluxDB OSS 2.x — Response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/) — ý nghĩa HTTP 401, 403, 404 và các status thường gặp.
4. [InfluxDB OSS 2.x — Security and access endpoints](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — authorizations, permission, token status và resource errors.
5. [InfluxDB OSS 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — token scope, bucket permissions và token hashing.
6. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer, Token, Basic và query-string authentication.
7. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator token và named admin token.
8. [InfluxDB 3 Core — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — HTTP 401, 404 và 503 cho write API.
9. [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/) — ABAC, database token và system token.
10. [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — database scope, system scope và lỗi 403 khi database token gọi /health hoặc /ping.
11. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — quyền cho /health, /ping và trường hợp HEAD /ping trả 404.
12. [InfluxDB 3 Cloud — Server information](https://docs.influxdata.com/influxdb3/cloud/api/server-information/) — /health không được hỗ trợ; dùng GET /ping để kiểm tra reachability và version.

> **Nguyên tắc chẩn đoán:** xác minh đúng server và endpoint trước; sau đó kiểm tra scheme/credential, quyền trên đúng resource và sự tồn tại của resource. 401, 403 và 404 có khác biệt theo thế hệ và endpoint. Hãy dùng response body cùng tài liệu phiên bản để chọn cách sửa, giữ token theo nguyên tắc quyền tối thiểu và không thay mọi credential bằng admin token để che lỗi cấu hình.
