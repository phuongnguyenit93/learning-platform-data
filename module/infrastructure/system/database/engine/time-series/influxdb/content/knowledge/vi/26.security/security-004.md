# Token quản trị, token tài nguyên và mô hình quyền InfluxDB 3 theo phiên bản

> **Chương: Bảo mật.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào xác thực và phân quyền trong InfluxDB 3: token quản trị có quyền toàn hệ thống, token tài nguyên giới hạn theo database hoặc system endpoint, và RBAC cho người dùng đăng nhập trong InfluxDB 3 Enterprise. Trọng tâm là phân biệt khả năng của Core và Enterprise theo phiên bản, cấp đúng quyền cho từng workload, bảo vệ token, xoay vòng và thu hồi mà không làm gián đoạn ingest.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt authentication (xác thực) và authorization (phân quyền).
2. Giải thích mô hình ABAC và cách InfluxDB 3 đánh giá token, action và resource.
3. Phân biệt operator token, named admin token và resource token.
4. Nêu rõ vì sao InfluxDB 3 Core chỉ hỗ trợ admin token, còn resource token là tính năng Enterprise.
5. Tạo named admin token có thời hạn cho công việc quản trị.
6. Tạo database token chỉ đọc hoặc chỉ ghi cho một database cụ thể.
7. Tạo system token chỉ đọc cho các endpoint health, metrics hoặc ping.
8. Dùng CLI và HTTP API v3 để cấp, liệt kê, rotate và thu hồi token.
9. Phân biệt token API với tài khoản người dùng và role Admin, Auditor, Member.
10. Giải thích mốc RBAC preview ở Enterprise 3.10 và GA ở Enterprise 3.12.
11. Nhận diện giới hạn khi quyền của resource token có thể rộng hơn role của người tạo token.
12. Xây dựng quy trình least privilege, quản lý secret và kiểm thử quyền trong production.

## 2. Xác thực và phân quyền trong InfluxDB 3

**Xác thực (authentication)** trả lời câu hỏi “request đến từ credential nào?”. **Phân quyền (authorization)** trả lời “credential đó được phép thực hiện action nào trên resource nào?”.

Trong InfluxDB 3, token là subject thường dùng cho API và CLI. Server xác minh token, sau đó kiểm tra permission của token đối với resource mà request đang truy cập. Một token có thể được xác thực hợp lệ nhưng vẫn bị từ chối vì không có quyền phù hợp.

Ví dụ:

- Token hợp lệ nhưng chỉ có **read** trên database **telemetry**; request ghi dữ liệu vào database đó phải bị từ chối.
- Token chỉ có quyền trên database **metrics**; query sang database **billing** không được phép.
- Token có quyền đọc dữ liệu database không mặc nhiên được đọc endpoint **/metrics** hoặc **/health**.
- Admin token có quyền toàn hệ thống, vì vậy nếu bị lộ thì phạm vi ảnh hưởng rất lớn.

### 2.1. Mô hình ABAC

InfluxDB 3 mô tả authorization theo mô hình Attribute-Based Access Control (ABAC). Các thành phần chính:

| Thành phần | Ý nghĩa trong InfluxDB 3 |
|---|---|
| Subject | Token hoặc danh tính người dùng đã xác thực |
| Resource | Database hoặc system information endpoint |
| Action | Thao tác như read, write, create, describe, delete |
| Permission | Tập action được cấp trên resource cụ thể |
| Context | Ngữ cảnh bổ sung mà cơ chế authorization có thể sử dụng |
| Authorization decision | Quyết định cho phép hoặc từ chối request |

Đối với API token, server so sánh permission trong token với resource và action của request. Đối với người dùng đăng nhập trong Enterprise, RBAC bổ sung role để quyết định các quyền của user session.

Không nên nhầm ABAC token authorization với RBAC user authorization. Chúng liên quan nhưng có đối tượng và vòng đời khác nhau.

### 2.2. Ba lớp credential cần phân biệt

| Credential | Dùng cho | Phạm vi quyền |
|---|---|---|
| Operator/admin token | Quản trị server, CLI, API | Toàn hệ thống |
| Resource token | Ứng dụng, Telegraf, dashboard, monitoring | Chỉ resource và action được cấp; Enterprise |
| User session/JWT | Người dùng đăng nhập bằng password hoặc SSO; Enterprise | Theo role được gán cho user |

Một ứng dụng ingest metrics thường cần resource token write trên database đích. Người vận hành có thể đăng nhập bằng tài khoản riêng với role phù hợp. Admin token nên được giữ cho tác vụ quản trị cần thiết.

## 3. Khác biệt theo edition và phiên bản

Đây là ranh giới quan trọng nhất khi thiết kế bảo mật cho InfluxDB 3.

| Edition / phiên bản | Admin token | Resource token | User authentication và RBAC |
|---|---|---|---|
| InfluxDB 3 Core | Có | Không hỗ trợ | Không có mô hình đăng nhập nhiều người dùng như Enterprise |
| InfluxDB 3 Enterprise 3.0+ | Có | Có database và system resource token | User auth/RBAC chưa có trong bản đầu |
| Enterprise 3.10 | Có | Có | Multi-user auth và RBAC ở trạng thái preview, tắt mặc định |
| Enterprise 3.12+ | Có | Có | User authentication và RBAC GA, vẫn opt-in |

Các điểm cần nhớ:

- **Core:** hỗ trợ admin token. Admin token có toàn bộ quyền; Core không hỗ trợ resource token theo database/system.
- **Enterprise:** hỗ trợ admin token và resource token với permission chi tiết.
- **Enterprise 3.10:** user authentication và RBAC được cung cấp dưới dạng preview.
- **Enterprise 3.12:** user authentication và RBAC trở thành GA. Tính năng vẫn tắt mặc định nếu không cấu hình.
- Các workflow API token hiện có không tự biến thành user session và không bị thay bằng RBAC khi bật user authentication.

Enterprise là superset của Core; các cập nhật Core được đưa vào Enterprise. Tuy nhiên, resource tokens và user RBAC là các khả năng cần kiểm tra theo edition/version cụ thể, không suy ra chỉ từ tên chung “InfluxDB 3”.

### 3.1. Khác biệt với InfluxDB 1.x và 2.x

| Thế hệ | Mô hình credential quen thuộc | Điểm khác khi chuyển sang 3.x |
|---|---|---|
| InfluxDB 1.x | Username/password và quyền database | Không dùng nguyên mô hình user/grant 1.x để suy ra resource token 3.x |
| InfluxDB 2.x | API token gắn với organization và bucket permissions | Token v2 không đồng nhất với permission syntax db:... của Enterprise 3 |
| InfluxDB 3 Core | Admin token | Không có database-scoped resource token |
| InfluxDB 3 Enterprise | Admin và resource token; tùy chọn user RBAC | Permission gắn với database/system resource và action |

InfluxDB 3 có các endpoint tương thích v1/v2, vì vậy một số cách gửi credential của client cũ vẫn hoạt động. Điều đó không có nghĩa mô hình phân quyền bên trong đã trở lại giống InfluxDB 1.x hoặc 2.x.

## 4. Operator token và named admin token

Admin token cấp quyền toàn hệ thống. InfluxDB 3 có hai dạng admin token.

### 4.1. Operator token _admin

Operator token là admin token đầu tiên được tạo trên instance.

Đặc điểm:

- Tên mặc định là **_admin**.
- Có toàn quyền quản trị server và resource.
- Không hết hạn.
- Không thể chỉnh sửa hoặc xóa theo cách quản lý token thông thường.
- Có thể regenerate bằng quy trình hỗ trợ; token cũ bị vô hiệu hóa.
- Không nên dùng trực tiếp trong ứng dụng, Telegraf hoặc dashboard.

Operator token là credential khởi tạo và quản trị gốc. Hãy lưu nó trong secret manager có quyền truy cập rất hạn chế. Không đưa token này vào file cấu hình ứng dụng hoặc CI job chạy thường xuyên.

### 4.2. Named admin token

Named admin token do người quản trị tạo để nhận diện từng tác vụ hoặc nhóm quản trị.

Đặc điểm:

- Có toàn quyền như admin token.
- Có tên riêng để dễ kiểm kê.
- Có thể đặt expiration.
- Có thể tạo, chỉnh sửa và xóa.
- Không thể sửa hoặc xóa operator token _admin.

Named admin token vẫn là quyền toàn hệ thống. Đặt tên “dashboard-readonly” không làm token trở thành read-only. Muốn giới hạn database/action, cần resource token trên Enterprise.

Ví dụ tạo named admin token có hạn 30 ngày:

```bash
influxdb3 create token --admin \
  --token OPERATOR_TOKEN \
  --name "temporary-maintenance-admin" \
  --expiry 30d
```

Thay OPERATOR_TOKEN bằng secret thực tế trong môi trường chạy. Không ghi token thật vào tài liệu, script được commit hoặc log CI.

### 4.3. Tạo operator token lần đầu

Trên instance mới, tạo admin token đầu tiên bằng CLI:

```bash
influxdb3 create token --admin
```

Token trả về là secret dùng để xác thực những lệnh CLI và API tiếp theo. Hãy lưu ngay vào secret manager. Nếu không có token quản trị, việc cấp credential cho ứng dụng và vận hành server sẽ bị ảnh hưởng.

### 4.4. Token chỉ hiển thị khi tạo

InfluxDB trả chuỗi token thô khi tạo token. Server lưu metadata/hash phục vụ xác thực, không cung cấp lại secret thô ở màn hình liệt kê.

Do đó:

1. Tạo token.
2. Sao chép token ngay khi kết quả trả về.
3. Lưu vào secret manager.
4. Gắn tên token với workload và owner.
5. Kiểm tra ứng dụng sử dụng được token.
6. Nếu mất secret, thu hồi token cũ và tạo token mới; không tìm cách đọc lại secret từ database.

## 5. Resource token trong InfluxDB 3 Enterprise

Resource token là token do người dùng quản trị tạo với permission giới hạn theo resource cụ thể. Tính năng này chỉ có trong InfluxDB 3 Enterprise.

Có hai nhóm resource token chính:

| Loại | Resource type | Mục đích |
|---|---|---|
| Database token | db | Đọc, ghi hoặc thực hiện action được cấp trên database |
| System token | system | Đọc thông tin hệ thống từ các endpoint được phép |

Một token có thể chứa nhiều permission. Mỗi permission xác định loại resource, tên resource và danh sách action.

### 5.1. Cú pháp permission

Cú pháp CLI:

```text
RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS
```

Trong đó:

- RESOURCE_TYPE: loại resource, ví dụ db hoặc system.
- RESOURCE_NAMES: một hoặc nhiều tên resource, phân tách bằng dấu phẩy; dấu sao là wildcard.
- ACTIONS: action được cấp, phân tách bằng dấu phẩy.

Ví dụ:

| Permission | Ý nghĩa |
|---|---|
| db:telemetry:read | Đọc database telemetry |
| db:telemetry:write | Ghi vào database telemetry |
| db:telemetry:read,write | Đọc và ghi database telemetry |
| db:metrics,events:read | Đọc hai database metrics và events |
| db:*:read | Đọc tất cả database |
| system:health:read | Đọc system health endpoint |
| system:metrics:read | Đọc system metrics endpoint |
| system:ping:read | Đọc system ping endpoint |

Các action database được tài liệu hóa gồm read, write, create, describe và delete. Chỉ cấp action cần thiết cho workload. System token là read-only.

### 5.2. Database token

Database token gắn quyền với một hoặc nhiều database. Ví dụ, dịch vụ Telegraf chỉ cần ghi vào telemetry:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
```

Một dashboard chỉ cần đọc dữ liệu:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
```

Ứng dụng vừa query vừa ingest:

```bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-service-rw" \
  --expiry 30d
```

Nếu một ứng dụng cần ghi vào telemetry và chỉ đọc reference_data, có thể cấp hai permission riêng cho cùng một token:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --permission "db:reference_data:read" \
  --name "ingestion-with-reference-lookup" \
  --expiry 30d
```

Tách permission theo database giúp giảm tác động khi credential của một workload bị lộ. Không dùng db:*:read,write cho một agent chỉ cần ghi một database.

### 5.3. System token

System token dùng cho monitoring service cần đọc thông tin hệ thống. Các resource name được tài liệu hóa gồm:

| System resource | Endpoint | Dữ liệu |
|---|---|---|
| health | /health | Trạng thái sức khỏe server |
| metrics | /metrics | Metrics phục vụ monitoring |
| ping | /ping | Kiểm tra server phản hồi |

Ví dụ tạo token chỉ đọc metrics:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "prometheus-metrics-scraper" \
  --expiry 30d
```

Ví dụ tạo token chỉ đọc health:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "load-balancer-health-probe" \
  --expiry 30d
```

Không dùng database token để gọi /health hoặc /ping. Token chỉ có db:telemetry:read có thể nhận HTTP 403 ở system endpoint. Nếu health probe dùng nhầm database token, probe có thể báo server unavailable dù database query vẫn hoạt động.

## 6. Tạo resource token qua HTTP API

Enterprise cung cấp endpoint:

```text
POST /api/v3/enterprise/configure/token
```

Ví dụ tạo database token chỉ đọc:

```bash
curl --request POST \
  "https://influx.example.internal:8181/api/v3/enterprise/configure/token" \
  --header "Authorization: Bearer ADMIN_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "token_name": "grafana-telemetry-reader",
    "permissions": [
      {
        "resource_type": "db",
        "resource_names": ["telemetry"],
        "actions": ["read"]
      }
    ],
    "expiry_secs": 7776000
  }'
```

Trong ví dụ:

- token_name là tên duy nhất để quản trị.
- resource_type là db.
- resource_names chỉ định database.
- actions chỉ chứa read.
- expiry_secs là thời hạn tính bằng giây; 7.776.000 giây tương đương 90 ngày.

Ví dụ request body tạo system token đọc metrics:

```json
{
  "token_name": "prometheus-metrics-scraper",
  "permissions": [
    {
      "resource_type": "system",
      "resource_names": ["metrics"],
      "actions": ["read"]
    }
  ],
  "expiry_secs": 2592000
}
```

Request body này được gửi tới cùng endpoint /api/v3/enterprise/configure/token, với Authorization Bearer là admin token.

Không gửi request chứa token qua HTTP không mã hóa trên mạng không tin cậy. Dùng HTTPS và xác minh chứng thư TLS. Trong tài liệu hoặc ví dụ, giữ placeholder như ADMIN_TOKEN, không thay bằng secret thực tế.

## 7. Xác thực CLI và HTTP API

### 7.1. Dùng token với CLI

Có thể truyền token trực tiếp bằng --token:

```bash
influxdb3 query \
  --token AUTH_TOKEN \
  --database telemetry \
  "SELECT * FROM temperature LIMIT 10"
```

Hoặc cấu hình biến môi trường:

```bash
export INFLUXDB3_AUTH_TOKEN="AUTH_TOKEN"

influxdb3 query \
  --database telemetry \
  "SELECT * FROM temperature LIMIT 10"
```

INFLUXDB3_AUTH_TOKEN giúp CLI tự cung cấp token cho các lệnh tiếp theo. Trong môi trường production, inject giá trị từ secret manager hoặc secret store của orchestrator. Không đặt token thật trong shell history, file .env được commit hoặc log.

### 7.2. Dùng token với native HTTP API v3

Các endpoint yêu cầu xác thực dùng header:

```text
Authorization: Bearer AUTH_TOKEN
```

Ví dụ query SQL:

```bash
curl -G \
  "https://influx.example.internal:8181/api/v3/query_sql" \
  --header "Authorization: Bearer AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT * FROM temperature LIMIT 10"
```

Một token hợp lệ vẫn có thể nhận 403 nếu thiếu permission cho database hoặc action. Không xử lý mọi lỗi 401/403 bằng cách tự động retry mãi; retry không thể bổ sung permission còn thiếu.

### 7.3. Endpoint tương thích InfluxDB v1 và v2

InfluxDB 3 hỗ trợ một số endpoint tương thích để client cũ tiếp tục hoạt động. Scheme xác thực có thể khác native API v3:

| API | Scheme thường dùng |
|---|---|
| Native InfluxDB 3 HTTP API | Authorization: Bearer |
| InfluxDB v2-compatible /api/v2/write | Authorization: Token |
| InfluxDB v1-compatible /write | Basic auth; username bị bỏ qua, password chứa token |

Khi dùng API tương thích, kiểm tra tài liệu client và endpoint cụ thể. Không suy luận rằng token được cấp theo mô hình resource token Enterprise sẽ tự có cùng phạm vi như API token v2 gắn organization/bucket.

Tránh truyền token trong query string URL nếu có thể vì URL thường xuất hiện trong access log, proxy log, browser history và telemetry.

## 8. RBAC cho người dùng trong InfluxDB 3 Enterprise

Resource token phù hợp với ứng dụng và máy. RBAC phù hợp với người dùng cần đăng nhập bằng tài khoản cá nhân.

InfluxDB 3 Enterprise cung cấp user authentication và RBAC:

- Preview từ Enterprise 3.10.
- GA từ Enterprise 3.12.
- Tắt mặc định; tùy chọn --user-auth-type mặc định là none.
- Có thể bật password authentication (basic), OAuth/OIDC (oauth) hoặc cả hai.
- Các workflow API token apiv3_ hiện có không bị thay đổi khi bật user authentication.

### 8.1. Bật user authentication

Ví dụ cấu hình password authentication:

```bash
influxdb3 serve \
  --user-auth-type basic \
  --jwt-key-id influx-prod-key-01 \
  --jwt-private-key /etc/influxdb3/keys/jwt-private.pem
```

Password authentication cần JWT signing key ID và private key. Bảo vệ private key như một secret cấp hệ thống; không đặt trong thư mục chia sẻ hoặc repository.

Ví dụ cấu hình OAuth/OIDC:

```bash
influxdb3 serve \
  --user-auth-type oauth \
  --oauth-issuer https://identity.example.com \
  --oauth-audience influxdb-prod \
  --oauth-client-id influxdb-explorer
```

Giá trị issuer, audience và client ID phải khớp cấu hình của identity provider. Nếu dùng cả password và OAuth, cấu hình user-auth-type basic,oauth.

### 8.2. Phân biệt user-auth-type none và without-auth

Hai cấu hình này không đồng nghĩa:

| Cấu hình | Ý nghĩa |
|---|---|
| --user-auth-type none | Tắt đăng nhập nhiều người dùng; API token authentication vẫn có thể hoạt động |
| --without-auth | Tắt toàn bộ authentication |
| --user-auth-type basic | Bật đăng nhập username/password |
| --user-auth-type oauth | Bật OAuth/OIDC |
| --user-auth-type basic,oauth | Cho phép cả password và OAuth |

Không dùng without-auth như một cách “tắt màn hình login” trong production. Tùy chọn này tắt cả kiểm tra token, khiến API có thể không còn yêu cầu credential.

### 8.3. Ba built-in roles

Enterprise có ba role tích hợp:

| Role | Quyền chính | Giới hạn đáng chú ý |
|---|---|---|
| Admin | Toàn quyền; quản lý users, roles và tokens | Chỉ cấp cho người quản trị cần thiết |
| Auditor | Liệt kê/mô tả database; đọc metadata tokens, users và roles | Không query hoặc write dữ liệu |
| Member | Query/write dữ liệu, tạo database; tạo/đọc/xóa token; đọc users/roles | Không xóa database hoặc quản lý users, roles và admin tokens |

Auditor và Member không có quyền truy cập các system endpoint như /health, /metrics, /ping, /ready và không query được database _internal. Nếu workload cần system metrics, dùng system resource token phù hợp thay vì mở rộng role người dùng.

Tên role không thay thế việc kiểm tra permission thực tế. Ví dụ, Auditor không có nghĩa là user có thể đọc mọi dòng dữ liệu; role này thiên về xem metadata và mô tả database.

### 8.4. Custom roles

Custom role authoring bị tắt mặc định bởi:

```text
--rbac-authoring-disabled
```

Muốn tạo hoặc chỉnh sửa custom roles, cần chủ động bật cấu hình tương ứng:

```bash
influxdb3 serve \
  --user-auth-type basic \
  --rbac-authoring-disabled=false \
  --jwt-key-id influx-prod-key-01 \
  --jwt-private-key /etc/influxdb3/keys/jwt-private.pem
```

Chỉ bật role authoring khi có quy trình quản trị, review permission và audit. Built-in roles không thể chỉnh sửa hoặc xóa.

### 8.5. RBAC user và API token là hai đường riêng

Người dùng đăng nhập tạo session/JWT để thao tác theo role. Ứng dụng và automation tiếp tục dùng API token apiv3_ hoặc resource token tùy edition.

Không chia sẻ password người dùng cho Telegraf, Grafana hoặc service account. Tạo token riêng cho mỗi workload giúp thu hồi một client mà không buộc người dùng thay mật khẩu.

## 9. Những giới hạn phân quyền cần biết

### 9.1. Core không có resource token

Trong InfluxDB 3 Core, admin token có toàn bộ permission. Core không hỗ trợ tạo token chỉ đọc một database hoặc token chỉ ghi một database.

Điều này có hệ quả trực tiếp:

- Một ứng dụng cầm admin token Core có thể thực hiện các action quản trị mà token cho phép.
- Không thể dùng --permission "db:telemetry:write" để tạo resource token trong Core.
- Không nên phân phối admin token Core cho untrusted client, dashboard browser hoặc nhiều dịch vụ độc lập.
- Nếu cần token database-scoped, system token riêng hoặc user RBAC, đánh giá InfluxDB 3 Enterprise.

Nếu buộc phải chạy Core, giữ token ở backend tin cậy, đặt API gateway/proxy giữa client và InfluxDB, giới hạn network và chỉ cho proxy thực hiện các operation được kiểm soát. Proxy không làm token Core trở thành token có permission hẹp; nếu proxy bị chiếm quyền, admin secret vẫn có thể bị lộ.

### 9.2. Token scope có thể rộng hơn role scope trong Enterprise

Tài liệu RBAC Enterprise nêu một giới hạn quan trọng: user có quyền tạo token, như Admin hoặc Member, có thể tạo database resource token với scope rộng hơn role của chính user. Server giới hạn non-admin user trong việc tạo token có system-resource permissions, nhưng không bảo đảm database token scope luôn bị thu hẹp theo role.

Ví dụ, một Member chỉ được dùng một số database có thể tạo token với permission database rộng hơn nếu quyền tạo token của họ cho phép. Vì vậy:

- Hạn chế người dùng được tạo token.
- Kiểm tra permission của từng token sau khi cấp.
- Theo dõi influxdb3 show tokens và token metadata.
- Có quy trình review trước khi cấp token db:*.
- Thu hồi token không còn cần thiết.
- Không giả định RBAC role tự động giới hạn mọi resource token mà user tạo.

### 9.3. Lỗi authorization trong phiên bản cũ

Trong Enterprise trước 3.8.4, authorization có lỗi khiến token có quyền read hoặc write database có thể gửi request xóa database. Enterprise 3.8.4 đã sửa bằng cách đánh giá cả HTTP method và request path.

Nếu vận hành phiên bản Enterprise cũ hơn 3.8.4, cần nâng cấp lên bản đã chứa bản vá trước khi dựa vào database-scoped read/write token để cô lập workload. Không coi read/write token ở phiên bản bị ảnh hưởng là biên bảo vệ đáng tin cậy.

### 9.4. Thay đổi JWT khi nâng cấp Enterprise 3.12

Enterprise 3.12 yêu cầu access JWT được cấp cho user đăng nhập bằng username/password có claim aud khớp catalog UUID của cluster. Access token được cấp trước khi nâng cấp có thể bị từ chối sau nâng cấp.

Sau nâng cấp:

- Refresh token để nhận access token hợp lệ mới hoặc đăng nhập lại.
- Nếu CLI từ chối lệnh, thực hiện influxdb3 auth login.
- API token apiv3_ không bị ảnh hưởng bởi thay đổi JWT audience này.

Không nhầm lỗi JWT user session sau nâng cấp với lỗi resource token hoặc token API bị thu hồi.

## 10. Kiểm kê và thu hồi token

### 10.1. Liệt kê token

Dùng CLI:

```bash
influxdb3 show tokens
```

Lệnh này giúp kiểm kê tên, loại và metadata token. Chuỗi secret thô không được hiển thị lại.

Có thể truy vấn metadata trong system database _internal bằng system.tokens nếu credential hiện tại có quyền phù hợp. Không đưa hash hoặc metadata nhạy cảm vào dashboard công khai.

### 10.2. Thu hồi named admin hoặc resource token

Dùng lệnh:

```bash
influxdb3 delete token \
  --token-name "grafana-telemetry-reader" \
  --token ADMIN_TOKEN
```

Xóa token sẽ làm mọi client đang dùng token đó mất quyền truy cập. Trước khi thu hồi, xác định workload, owner và thời điểm chuyển sang credential mới.

Không thể xóa operator token _admin theo quy trình delete token thông thường. Muốn rotate operator token, dùng quy trình regenerate.

### 10.3. Regenerate operator token

Ví dụ:

```bash
influxdb3 create token --admin \
  --token OPERATOR_TOKEN \
  --regenerate
```

Regenerate vô hiệu hóa operator token cũ và trả token mới. Trước khi thực hiện:

1. Lập danh sách script, automation và người quản trị đang dùng operator token.
2. Chuẩn bị secret store và kế hoạch cập nhật.
3. Regenerate token.
4. Lưu secret mới ngay khi CLI/API trả về.
5. Cập nhật client và automation.
6. Kiểm tra truy cập bằng token mới.
7. Xác nhận token cũ không còn dùng được.

Không regenerate operator token giữa giờ vận hành mà chưa có kế hoạch thay credential, vì mọi client dùng token cũ sẽ bị gián đoạn.

### 10.4. Khôi phục khi mất operator token

Enterprise có quy trình recovery riêng dùng admin-token-recovery-http-bind. Recovery endpoint có thể cho phép regenerate token mà không cần credential cũ. Đây là cơ chế khẩn cấp, không phải endpoint quản trị thường trực.

Chỉ bật recovery khi cần, giới hạn bind address vào loopback hoặc mạng quản trị tin cậy, thực hiện regenerate rồi để server tự dừng recovery endpoint. Không expose cổng recovery ra Internet hoặc mạng người dùng.

## 11. Quy trình rotation an toàn cho ứng dụng

Với resource token có thể tạo mới song song, nên dùng quy trình overlap:

1. Xác định token cũ, owner, database và action hiện tại.
2. Tạo token mới có cùng hoặc hẹp hơn permission cần thiết.
3. Lưu token mới vào secret manager.
4. Cập nhật một instance/canary của ứng dụng.
5. Xác nhận query/write hoạt động với token mới.
6. Cập nhật các instance còn lại.
7. Theo dõi lỗi 401/403 và lưu lượng sử dụng token cũ.
8. Thu hồi token cũ sau khi không còn client sử dụng.
9. Ghi lại ngày tạo, expiry, owner và lý do rotation.

Với token đã bị lộ, rút ngắn overlap: thu hồi càng sớm càng tốt sau khi có credential thay thế và xác minh ứng dụng. Nếu credential bị lộ là operator token, đánh giá khả năng bị truy cập vào mọi resource và thực hiện incident response tương ứng.

## 12. Thiết kế quyền theo workload thực tế

Một hệ thống time-series thường có nhiều loại client. Không cấp một token dùng chung cho tất cả.

| Workload | Permission nên bắt đầu | Loại token |
|---|---|---|
| Telegraf ghi metrics vào telegraf | db:telegraf:write | Database resource token |
| Grafana đọc metrics | db:metrics:read | Database resource token |
| Job tổng hợp đọc raw, ghi rollup | db:raw:read và db:rollup:write | Một token nhiều permission hoặc tách token theo trách nhiệm |
| Prometheus scrape server metrics | system:metrics:read | System resource token |
| Load balancer health probe | system:health:read | System resource token |
| Người quản trị database | Role hoặc admin token tùy quy trình | User RBAC hoặc named admin |
| Automation thay đổi token và cấu hình server | Admin token | Named admin có thời hạn nếu cần |

Nếu một service cần quyền đọc và ghi trên hai database, hãy cấp đúng hai resource/action đó. Không cấp db:*:read,write chỉ để tránh lỗi cấu hình.

### 12.1. Tách read và write token

Một số kiến trúc có thể tách token đọc và token ghi ngay cả khi cùng một service:

- Writer token chỉ có write.
- Reader token chỉ có read.
- Health scraper dùng system token.
- Admin credential nằm ở pipeline quản trị riêng.

Tách token giúp log và audit dễ xác định workload nào đã thực hiện operation. Khi một service chỉ bị lộ token ghi, kẻ tấn công không tự động có quyền đọc toàn bộ database nếu token không có read.

### 12.2. Permission describe và create

Không chỉ có read/write. Một số tác vụ quản trị hoặc automation cần describe, create hoặc delete. Chỉ cấp các action này khi ứng dụng thực sự cần:

- describe: đọc thông tin mô tả resource hoặc liệt kê tác vụ cần metadata.
- create: tạo resource theo quyền được hỗ trợ.
- delete: xóa resource; cần review kỹ vì có thể gây mất khả năng truy cập hoặc dữ liệu.

Không thêm delete vào token của Telegraf hoặc dashboard chỉ vì muốn dùng một token cho mọi hoạt động.

## 13. Bảo vệ token ở ứng dụng và hạ tầng

### 13.1. Lưu secret

- Dùng secret manager, Kubernetes Secret với encryption at rest hoặc cơ chế secret của nền tảng.
- Giới hạn người và workload được đọc secret.
- Không commit token vào Git, Docker image hoặc file cấu hình công khai.
- Không log header Authorization.
- Không in token trong exception, telemetry hoặc command debug.
- Không đặt token trong URL query string nếu có thể dùng Authorization header.
- Không tái sử dụng cùng token giữa production, staging và development.

### 13.2. Bảo vệ đường truyền

- Dùng HTTPS/TLS giữa client và InfluxDB.
- Xác minh certificate; không dùng tùy chọn bỏ qua TLS verification trong production.
- Hạn chế cổng HTTP API bằng firewall/security group.
- Không expose API quản trị ra Internet nếu không có lớp bảo vệ phù hợp.
- Dùng mạng riêng hoặc service mesh cho traffic nội bộ khi có thể.
- Reverse proxy phải bảo toàn Authorization header và không ghi header này vào access log.

### 13.3. Bảo vệ token file và operator key

Nếu dùng preconfigured/offline admin token file:

- Đặt file ngoài web root và thư mục dùng chung.
- Hạn chế quyền đọc theo service account cần thiết.
- Không đưa file vào image layer hoặc artifact công khai.
- Backup secret theo chính sách riêng, có mã hóa và kiểm soát truy cập.
- Xóa bản sao tạm sau khi bootstrap nếu không còn cần.
- Kiểm tra quyền file và log startup để chắc chắn server đã nạp token đúng.

### 13.4. Không tắt authentication trong production

InfluxDB 3 mặc định bật token authentication. Tùy chọn without-auth tắt authentication; khi đó server không còn yêu cầu token cho các API được bảo vệ.

Không dùng without-auth để xử lý lỗi 401/403 hoặc để tiện kiểm thử. Hãy sửa token, permission hoặc cấu hình client. Nếu cần môi trường test không auth, cô lập mạng và không dùng dữ liệu/credential production.

## 14. Chẩn đoán lỗi xác thực và phân quyền

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HTTP 401 | Thiếu token, token sai, token đã hết hạn hoặc bị thu hồi | Kiểm tra header, secret store, expiry và token metadata |
| HTTP 403 | Token hợp lệ nhưng không có action/resource phù hợp | Kiểm tra permission db, system, action và database name |
| Query database A thành công nhưng B thất bại | Token chỉ có scope A | Kiểm tra resource_names |
| Write được nhưng query bị từ chối | Token chỉ có write | Cấp read riêng nếu nghiệp vụ cần |
| /health trả 403 | Dùng database token thay system token | Cấp system:health:read |
| /metrics trả 403 | Token thiếu system metrics permission | Dùng system:metrics:read |
| Core không nhận --permission | Core không hỗ trợ resource tokens | Dùng admin token hoặc đánh giá Enterprise |
| User login không hoạt động | user-auth-type đang là none hoặc thiếu JWT/OAuth config | Kiểm tra serve options và identity provider |
| JWT user cũ bị từ chối sau upgrade 3.12 | Claim aud không khớp catalog UUID | Refresh token hoặc đăng nhập lại |
| Member tạo token scope rộng | Token scope không luôn bị giới hạn bởi role scope | Audit token metadata và giới hạn quyền tạo token |
| Read/write token có thể xóa database trên bản Enterprise cũ | Authorization bug trước 3.8.4 | Nâng cấp lên bản đã vá |

Khi debug, xác định trước credential là admin token, resource token hay user JWT. Không thay bằng admin token chỉ để “thử xem có chạy không” trong production; điều đó có thể che giấu lỗi permission và làm tăng rủi ro.

## 15. Thực hành end-to-end: Telegraf ghi, Grafana đọc

Mục tiêu: Telegraf ghi metrics vào database telemetry; Grafana chỉ đọc database đó.

### Bước 1 — Kiểm tra edition và version

Xác nhận server là InfluxDB 3 Enterprise có resource token. Nếu là Core, không thể tạo token database-scoped.

Kiểm tra phiên bản Enterprise đã có bản vá authorization của 3.8.4 trở lên. Với triển khai hiện đại, dùng nhánh được hỗ trợ và cập nhật bảo mật mới nhất của tổ chức.

### Bước 2 — Tạo writer token

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
```

Lưu token trả về vào secret store. Telegraf dùng token này để ghi vào database telemetry.

### Bước 3 — Tạo reader token

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
```

Lưu token riêng cho Grafana. Không dùng lại writer token.

### Bước 4 — Kiểm tra quyền

Dùng writer token thử ghi một point vào telemetry. Sau đó thử query với cùng token. Nếu token chỉ có write, query cần bị từ chối.

Dùng reader token query dữ liệu. Sau đó thử ghi một point bằng reader token; thao tác ghi cần bị từ chối.

### Bước 5 — Cấu hình Telegraf và Grafana

- Inject writer token vào Telegraf bằng secret store.
- Inject reader token vào Grafana data source.
- Đảm bảo token không xuất hiện trong dashboard JSON hoặc log.
- Dùng TLS và giới hạn network path giữa các client với InfluxDB.

### Bước 6 — Kiểm tra rotation

Tạo token mới cho từng workload, cập nhật canary, xác nhận write/query, rồi thu hồi token cũ. Kiểm tra log và metric để xác nhận không còn client nào sử dụng credential cũ.

## 16. Thực hành system token cho monitoring

Prometheus scraper cần đọc /metrics nhưng không cần đọc dữ liệu business database.

Tạo system token:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "prometheus-influxdb-metrics" \
  --expiry 30d
```

Health probe cần token khác:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "influxdb-health-probe" \
  --expiry 30d
```

Kiểm tra:

- Metrics token đọc /metrics được.
- Health token đọc /health được.
- Metrics token không được dùng để query database nếu không có db permission.
- Database read token không được dùng thay system token.
- Token hết hạn hoặc bị thu hồi phải khiến probe báo lỗi xác thực, không âm thầm bỏ qua.

## 17. Bài tập thực hành có lời giải

### Bài tập 1 — Core có tạo database resource token không?

**Đáp án:** không. InfluxDB 3 Core chỉ hỗ trợ admin token; resource token database/system là tính năng Enterprise.

### Bài tập 2 — Operator token khác named admin token thế nào?

**Đáp án:** operator token _admin là admin token đầu tiên, không hết hạn và không thể xóa/chỉnh sửa theo quy trình thông thường; named admin token do người quản trị tạo, có tên và có thể đặt expiration, chỉnh sửa hoặc xóa. Cả hai đều có toàn quyền.

### Bài tập 3 — Telegraf chỉ cần ghi telemetry

Permission nào phù hợp?

**Đáp án:** db:telemetry:write. Không cần cấp read hoặc wildcard nếu agent chỉ ghi.

### Bài tập 4 — Grafana chỉ đọc metrics

**Đáp án:** dùng database resource token db:metrics:read trên Enterprise.

### Bài tập 5 — Database read token gọi /health bị 403

Vì sao?

**Đáp án:** database token không có system resource permission. Cấp system token system:health:read cho health probe.

### Bài tập 6 — System token có thể ghi dữ liệu không?

**Đáp án:** không. System resource token chỉ có action read.

### Bài tập 7 — user-auth-type none có tắt API token không?

**Đáp án:** không. Nó tắt multi-user sign-in; API token authentication vẫn là workflow riêng. without-auth mới tắt toàn bộ authentication.

### Bài tập 8 — Enterprise 3.10 và 3.12 khác nhau thế nào?

**Đáp án:** user authentication/RBAC là preview trong 3.10 và GA từ 3.12. Tính năng vẫn opt-in, mặc định user-auth-type none.

### Bài tập 9 — Member tạo token scope rộng hơn role

Có thể xảy ra không?

**Đáp án:** có. Tài liệu Enterprise nêu token scope có thể vượt role scope ở database-level. Phải kiểm tra permission token và giới hạn quyền tạo token.

### Bài tập 10 — Token bị lộ

Quy trình xử lý cơ bản?

**Đáp án:** xác định workload và scope, tạo credential thay thế có quyền hẹp, cập nhật client, xác minh, thu hồi token bị lộ, kiểm tra log và lưu hồ sơ sự cố. Nếu operator token bị lộ, đánh giá toàn hệ thống và rotate theo quy trình quản trị khẩn cấp.

## 18. Checklist bảo mật production

- [ ] Đã xác định chính xác InfluxDB 3 Core hay Enterprise.
- [ ] Đã xác minh phiên bản Enterprise có bản vá authorization 3.8.4 trở lên.
- [ ] Không giả định Core có database-scoped resource token.
- [ ] Operator token _admin được giữ riêng cho bootstrap và quản trị.
- [ ] Named admin token có tên, owner và expiration rõ ràng.
- [ ] Mỗi ứng dụng có resource token riêng trên Enterprise.
- [ ] Writer chỉ có write; reader chỉ có read nếu nghiệp vụ cho phép.
- [ ] System monitoring dùng system token riêng.
- [ ] Không dùng database token thay cho /health, /metrics hoặc /ping.
- [ ] Không cấp wildcard nếu workload chỉ cần một database.
- [ ] Đã hiểu permission actions read, write, create, describe, delete.
- [ ] Token được lưu trong secret manager, không commit hoặc log.
- [ ] Dùng HTTPS/TLS và giới hạn network tới HTTP API.
- [ ] Không dùng without-auth trong production.
- [ ] User RBAC chỉ bật trên Enterprise khi đã có quy trình user/role.
- [ ] Đã hiểu user-auth-type none khác without-auth.
- [ ] Custom role authoring chỉ bật khi có quy trình review.
- [ ] Đã kiểm tra giới hạn role scope và token scope.
- [ ] Đã kiểm tra JWT audience khi nâng cấp Enterprise lên 3.12.
- [ ] Có inventory token gồm name, owner, scope, created date và expiry.
- [ ] Có lịch rotation và quy trình thu hồi.
- [ ] Đã kiểm thử token hợp lệ nhưng thiếu quyền phải nhận từ chối.
- [ ] Đã kiểm thử token hết hạn và token bị thu hồi.
- [ ] Có kế hoạch xử lý khi operator token bị lộ hoặc mất.

## 19. Phạm vi phiên bản và lưu ý tương thích

| Mốc | Thay đổi bảo mật cần nhớ |
|---|---|
| InfluxDB 3.0 Core | Admin token là mô hình token chính của Core |
| InfluxDB 3.0 Enterprise | Hỗ trợ database-level và system-level resource permissions |
| InfluxDB 3.1 Core | Named admin token có expiration; hỗ trợ regenerate operator token và các cải tiến token |
| Enterprise 3.8.4 | Sửa lỗi authorization cho phép read/write token xóa database |
| Enterprise 3.10 | User authentication và RBAC multi-user ở preview, tắt mặc định |
| Enterprise 3.12 | User authentication và RBAC GA; vẫn opt-in; password JWT cần claim aud theo catalog UUID |
| Core 3.x | Không hỗ trợ resource tokens; admin tokens có toàn quyền |

Các endpoint, token options và role behavior có thể thay đổi theo release. Trước khi triển khai, đối chiếu tài liệu của đúng edition và version, kiểm tra release notes và chạy thử negative authorization tests.

## 20. Kết luận

Bảo mật InfluxDB 3 phụ thuộc vào edition và phiên bản. Core sử dụng admin token có toàn quyền, nên không cung cấp ranh giới database-scoped bằng resource token. Enterprise bổ sung database/system resource tokens để cấp quyền theo resource và action; đây là lựa chọn phù hợp cho Telegraf, Grafana, job tổng hợp và monitoring service.

Enterprise còn có user authentication và RBAC cho người đăng nhập riêng: preview từ 3.10, GA từ 3.12 và tắt mặc định. RBAC role không thay thế resource token cho máy, và token scope có thể rộng hơn role scope trong một số trường hợp. Vì vậy, cần kiểm tra edition, giữ operator token trong phạm vi quản trị, cấp token theo least privilege, bảo vệ secret, rotate/revoke có kế hoạch và kiểm thử cả request được phép lẫn request phải bị từ chối.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — Authentication and authorization, mô hình ABAC và quyền admin token: https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/
2. InfluxDB 3 Core — Manage admin tokens, operator token, named admin token và regenerate: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/
3. InfluxDB 3 Core — Create an admin token, secret chỉ trả khi tạo và named admin expiry: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/create/
4. InfluxDB 3 Enterprise — Authentication and authorization, ABAC và resource token: https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/
5. InfluxDB 3 Enterprise — Manage resource tokens, database token và system token: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/
6. InfluxDB 3 Enterprise — Create a resource token, permission syntax, actions và system endpoints: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/
7. InfluxDB 3 Enterprise — Manage admin tokens, operator và named admin token: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/admin/
8. InfluxDB 3 Enterprise — Role-based access control, Admin/Auditor/Member và token-scope limitation: https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/
9. InfluxDB 3 Enterprise — Manage users and authentication, password/OAuth and user roles: https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/
10. InfluxDB 3 Enterprise — Release notes, Enterprise 3.10 preview and 3.12 GA RBAC: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
11. InfluxDB 3 Enterprise — Delete token CLI: https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/delete/token/
12. InfluxDB 3 Enterprise — Auth token API, create and delete token endpoints: https://docs.influxdata.com/influxdb3/enterprise/api/auth-token/
13. InfluxDB 3 Explorer — Manage tokens, token visibility and deletion: https://docs.influxdata.com/influxdb3/explorer/manage-tokens/
