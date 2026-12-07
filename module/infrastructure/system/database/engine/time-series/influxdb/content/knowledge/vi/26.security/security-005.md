# Áp dụng đặc quyền tối thiểu cho người ghi, người đọc và quản trị

> **Chương:** Bảo mật  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế danh tính và quyền riêng cho workload ghi dữ liệu (Telegraf/ứng dụng), workload đọc dữ liệu (Grafana/báo cáo) và người quản trị. Bài phân biệt mô hình quyền theo InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise; tập trung vào phạm vi quyền, cấp/thu hồi, bảo vệ credential và kiểm thử quyền thực tế.

## 1. Đặc quyền tối thiểu có nghĩa gì trong InfluxDB?

Đặc quyền tối thiểu (least privilege) là nguyên tắc chỉ cấp cho một danh tính đúng những hành động và tài nguyên cần để hoàn thành công việc. Một tiến trình thu thập metric chỉ cần ghi vào một database hoặc bucket không cần quyền đọc toàn bộ dữ liệu, xóa database, tạo user hay thay đổi token. Một dashboard chỉ cần truy vấn không cần quyền ghi. Người quản trị cần quyền quản lý nhưng không nên dùng tài khoản đó trong Telegraf, Grafana hoặc mã ứng dụng.

InfluxDB lưu metrics, cảm biến và sự kiện theo thời gian. Các workload thường gặp có ranh giới trách nhiệm rõ:

- **Writer:** Telegraf, gateway, ứng dụng backend hoặc job nhập dữ liệu. Nhiệm vụ chính là gửi point vào một vùng lưu trữ đã định.
- **Reader:** Grafana, dashboard, notebook, báo cáo và dịch vụ phân tích. Nhiệm vụ chính là đọc dữ liệu cần thiết.
- **Administrator:** tạo database/bucket, user, token, cấu hình retention, chính sách vận hành và xử lý sự cố bảo mật.

Không nên dùng một danh tính chung cho cả ba nhóm. Nếu cùng một token được nhúng vào Telegraf, Grafana và script quản trị, khi token bị lộ rất khó xác định workload nào gây ra sự cố và không thể thu hồi quyền của một ứng dụng mà không ảnh hưởng những ứng dụng còn lại.

### 1.1. Phân biệt authentication và authorization

- **Authentication (xác thực):** xác định request đến từ danh tính nào. Ví dụ: username/password ở InfluxDB 1.x hoặc API token ở InfluxDB 2.x/3.x.
- **Authorization (phân quyền):** quyết định danh tính đó được phép thực hiện hành động nào trên tài nguyên nào. Ví dụ: đọc bucket telemetry, ghi bucket telemetry, tạo database hoặc quản lý user.

Có thông tin xác thực hợp lệ không đồng nghĩa được quyền làm mọi việc. Một reader có thể xác thực thành công nhưng request ghi vẫn bị từ chối. Đây là hành vi đúng của hệ thống least privilege.

### 1.2. Mô hình quyền mục tiêu

| Danh tính | Việc cần làm | Quyền cần cấp | Quyền không nên có |
|---|---|---|---|
| Telegraf writer | Ghi metric vào vùng telemetry được giao | Write trên đúng database/bucket | Read, delete, tạo database, quản lý user/token |
| Ứng dụng writer | Ghi sự kiện hoặc metric của ứng dụng | Write trên đúng database/bucket | Quyền đọc dữ liệu không cần thiết và quyền quản trị |
| Grafana reader | Truy vấn metric để vẽ dashboard | Read trên đúng database/bucket | Write, delete, tạo token, quản lý user |
| Analyst reader | Truy vấn dữ liệu phục vụ phân tích | Read trên phạm vi dữ liệu được duyệt | Write hoặc quản trị |
| Administrator | Quản lý danh tính, quyền, cấu hình và vòng đời dữ liệu | Quyền quản trị phù hợp với nhiệm vụ | Không dùng token quản trị làm credential cho workload |

Mỗi token hoặc user nên đại diện cho một workload hoặc một nhóm workload có cùng vòng đời. Không đặt tên chung chung như **service-token**; nên dùng tên có thể truy ngược chủ sở hữu, môi trường, ứng dụng và mục đích, ví dụ **telegraf-plant-a-prod-write**.

## 2. Quyền thay đổi theo thế hệ InfluxDB

InfluxDB 1.x, 2.x và 3.x không dùng cùng một mô hình phân quyền. Cần xác định chính xác sản phẩm, phiên bản và edition trước khi sao chép câu lệnh cấp quyền.

| Thế hệ | Cơ chế chính | Phạm vi đọc/ghi | Vai trò quản trị |
|---|---|---|---|
| InfluxDB 1.x OSS | User/password và privilege | Theo database: READ, WRITE, ALL | Admin có quyền đọc/ghi mọi database và quản lý hệ thống |
| InfluxDB 2.x OSS | API token gắn với organization và permission | Theo bucket: read, write hoặc cả hai | Operator token và All Access token có phạm vi rộng; token scoped cho workload |
| InfluxDB 3 Core | Token-based authorization, mô hình ABAC | Tài liệu Core hiện hành mô tả operator/named admin token toàn quyền | Admin token có toàn bộ quyền server |
| InfluxDB 3 Enterprise | Resource token theo database/system và multi-user RBAC tùy chọn | Token có thể chỉ read hoặc write database được chọn | RBAC có Admin, Auditor, Member; resource token và user role là hai lớp khác nhau |

**Lưu ý quan trọng về InfluxDB 3:** resource token với tùy chọn **--permission** và RBAC người dùng là các khả năng được tài liệu hóa cho InfluxDB 3 Enterprise; tài liệu InfluxDB 3 Cloud cũng có database token. Tài liệu InfluxDB 3 Core hiện hành mô tả operator token và named admin token, cả hai đều là token quản trị toàn quyền. Không áp dụng lệnh tạo resource token của Enterprise/Cloud vào Core nếu phiên bản Core đang chạy không công bố hỗ trợ.

## 3. InfluxDB 1.x: READ và WRITE theo database

### 3.1. Bật authentication trước khi cấp quyền

Trong InfluxDB 1.x OSS, authentication HTTP mặc định tắt. Khi authentication tắt, credentials được gửi lên bị bỏ qua và user có toàn quyền. Cần tạo admin user trước, sau đó bật **auth-enabled** trong section **[http]** và khởi động lại server.

Ví dụ cấu hình:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

Không công khai endpoint trước khi bật authentication. Nếu server được expose ra mạng mà không có xác thực, bất kỳ client nào có thể truy cập endpoint HTTP đều có thể đọc hoặc ghi dữ liệu.

InfluxDB 1.x chỉ áp dụng authentication ở phạm vi HTTP request. Tài liệu InfluxData lưu ý các service endpoint/plugin như Graphite hoặc collectd không được xác thực theo cùng cơ chế. Vì vậy, bật auth-enabled không thay thế firewall, network segmentation hoặc việc vô hiệu hóa các listener không cần thiết.

### 3.2. Tạo admin và hai user tách biệt

Ví dụ dưới đây chạy trong InfluxQL shell bằng admin user. Thay tên database và user theo môi trường thực tế; không dùng mật khẩu ví dụ trong production.

~~~sql
CREATE USER "influx-admin" WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES;

CREATE USER "telegraf-writer" WITH PASSWORD 'REPLACE_WITH_WRITER_SECRET';
GRANT WRITE ON "telemetry" TO "telegraf-writer";

CREATE USER "grafana-reader" WITH PASSWORD 'REPLACE_WITH_READER_SECRET';
GRANT READ ON "telemetry" TO "grafana-reader";

SHOW GRANTS FOR "telegraf-writer";
SHOW GRANTS FOR "grafana-reader";
~~~

Kết quả mong muốn:

- **telegraf-writer** có WRITE trên database telemetry.
- **grafana-reader** có READ trên database telemetry.
- Chỉ **influx-admin** có ALL PRIVILEGES để thực hiện tác vụ quản trị.

Không cấp ALL cho writer chỉ vì ứng dụng cần ghi. ALL bao gồm cả READ và WRITE, trong khi writer thường không cần đọc dữ liệu.

### 3.3. Thu hồi hoặc điều chỉnh quyền

Nếu Telegraf không còn cần ghi vào database:

~~~sql
REVOKE WRITE ON "telemetry" FROM "telegraf-writer";
SHOW GRANTS FOR "telegraf-writer";
~~~

Nếu reader cần bị thu hồi quyền đọc:

~~~sql
REVOKE READ ON "telemetry" FROM "grafana-reader";
~~~

Nếu tài khoản không còn được sử dụng, admin có thể xóa user:

~~~sql
DROP USER "grafana-reader";
~~~

REVOKE phù hợp khi cần giữ danh tính nhưng bỏ một privilege. DROP USER phù hợp khi danh tính đã hết vòng đời. Sau khi đổi quyền, kiểm thử lại cả request được phép và request phải bị từ chối.

### 3.4. Cấu hình Telegraf với user chỉ có WRITE

Với output plugin influxdb của Telegraf dành cho InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example.internal:8086"]
  database = "telemetry"
  username = "telegraf-writer"
  password = "$INFLUX_WRITER_PASSWORD"
~~~

Telegraf chỉ cần quyền WRITE trên database đã khai báo. Không dùng user admin để chạy agent thu thập.

### 3.5. Giới hạn của mô hình 1.x

Quyền READ/WRITE được cấp theo database, không chi tiết đến từng measurement, tag hoặc field. Nếu hai nhóm ứng dụng cần phạm vi dữ liệu tách biệt, hãy cân nhắc database riêng hoặc lớp dịch vụ/proxy kiểm soát truy cập bổ sung.

InfluxDB 1.x authentication là một lớp kiểm soát cơ bản, không phải ranh giới bảo mật hoàn chỉnh cho môi trường có yêu cầu compliance cao. Hãy kết hợp HTTPS, giới hạn địa chỉ bind, firewall, network segmentation và kiểm soát các input/output service endpoint.

## 4. InfluxDB 2.x: token theo organization và bucket

### 4.1. Phân biệt Operator, All Access và Read/Write token

InfluxDB 2.x sử dụng API token. Token xác định những hành động mà client được phép thực hiện trên resource trong organization.

| Token | Phạm vi | Cách sử dụng |
|---|---|---|
| Operator token | Quyền read/write trên mọi organization và thao tác operator | Khởi tạo/quản trị cấp hệ thống; bảo vệ nghiêm ngặt |
| All Access token | Toàn bộ resource read/write trong một organization | Tác vụ quản trị dữ liệu trong organization |
| Read/Write token | Read, write hoặc cả hai trên bucket cụ thể | Credential cho Telegraf, Grafana và ứng dụng |

Operator token không nên được nhúng vào Telegraf hoặc Grafana. All Access token cũng quá rộng nếu một workload chỉ cần một bucket. Dùng Read/Write token với đúng bucket là lựa chọn phù hợp cho writer và reader.

### 4.2. Tạo token chỉ ghi cho Telegraf

Lấy bucket ID của bucket telemetry trong organization ops, sau đó dùng token quản trị để tạo token chỉ có quyền write trên bucket đó:

~~~bash
influx auth create \
  --org ops \
  --write-bucket BUCKET_ID \
  --description "telegraf-plant-a-prod-writer"
~~~

Token được hiển thị khi tạo. Lưu token vào secret manager hoặc vault ngay lúc đó. Không đặt token thật trong Git, Docker image, file cấu hình công khai hoặc log.

### 4.3. Tạo token chỉ đọc cho Grafana

Tạo một token khác, chỉ có quyền read trên bucket dashboard cần truy vấn:

~~~bash
influx auth create \
  --org ops \
  --read-bucket BUCKET_ID \
  --description "grafana-prod-reader"
~~~

Nếu dashboard cần nhiều bucket, chỉ thêm những bucket thực sự cần. Không dùng All Access token chỉ để giải quyết lỗi truy vấn thiếu quyền.

### 4.4. Phân biệt quyền token và vai trò user

Trong InfluxDB 2.x, token có permission list riêng. Người dùng tạo token không nên được xem là lý do để cấp token đó cho mọi ứng dụng. Token được liên kết với user tạo ra; khi user đó bị xóa, token cũng ngừng hoạt động.

Một số quy tắc quan trọng:

- Giá trị token thô chỉ hiển thị khi token được tạo.
- Không thể sửa permission read/write của token đã tạo; cần tạo token mới với permission đúng.
- Xóa user tạo token có thể làm token ngừng hoạt động.
- Token hashing được bật mặc định từ InfluxDB OSS 2.9.0; hash-at-rest bảo vệ token khi dữ liệu lưu trữ bị sao chép, nhưng không thay thế việc bảo vệ token plaintext ở client.

Hãy tạo user dịch vụ có chủ sở hữu rõ ràng để quản lý token của workload, thay vì dùng tài khoản cá nhân của nhân viên. Khi nhân viên chuyển nhóm hoặc nghỉ việc, vòng đời token dịch vụ không nên phụ thuộc vào tài khoản cá nhân đó.

### 4.5. Cấu hình Telegraf và Grafana

Telegraf dùng write-only token:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_TELEGRAF_WRITE_TOKEN"
  organization = "ops"
  bucket = "telemetry"
~~~

Grafana dùng read-only token trong cấu hình datasource, được lưu trong secure data/secret store của Grafana:

~~~text
Organization: ops
Bucket: telemetry
Token: INFLUX_GRAFANA_READ_TOKEN
Query permission: read only
~~~

Không tái sử dụng token của Telegraf cho Grafana. Nếu token ghi bị lộ, kẻ tấn công có thể làm nhiễu dữ liệu; nếu token đọc bị lộ, phạm vi rủi ro được giới hạn vào dữ liệu reader được phép truy cập.

### 4.6. Quyền bucket không phải quyền theo measurement

Read/Write token của InfluxDB 2.x giới hạn theo bucket và resource được cấp. Nó không phải cơ chế row-level hoặc field-level security cho từng measurement/tag. Nếu hai ứng dụng cần cách ly dữ liệu mạnh hơn, hãy tách bucket hoặc tổ chức dữ liệu theo ranh giới truy cập rõ ràng.

Filter trong Flux như điều kiện measurement bằng cpu chỉ giới hạn kết quả query theo logic truy vấn; nó không thay thế authorization. Một client có quyền read bucket vẫn có thể thử truy vấn các measurement khác trong bucket đó.

## 5. InfluxDB 3 Core: token quản trị toàn quyền

### 5.1. Authentication mặc định được bật

InfluxDB 3 Core dùng token để xác thực và cấp quyền cho CLI/API. Authorization được bật mặc định; request cần token hợp lệ. Tránh khởi động production bằng tùy chọn without-auth, vì tùy chọn này tắt authentication cho toàn bộ server actions và HTTP API.

Token đầu tiên được tạo là operator token có tên _admin. Token này có toàn bộ quyền quản trị, không hết hạn và không thể chỉnh sửa/xóa theo quy trình thông thường; có thể regenerate bằng CLI. Named admin token cũng có toàn quyền, nhưng có thể đặt tên, expiry và xóa theo vòng đời quản trị.

Ví dụ tạo operator token:

~~~bash
influxdb3 create token --admin
~~~

Ví dụ tạo named admin token có hạn sử dụng:

~~~bash
influxdb3 create token \
  --admin \
  --token "$INFLUXDB3_OPERATOR_TOKEN" \
  --name "platform-admin-breakglass" \
  --expiry 30d
~~~

Token admin chỉ dành cho tác vụ quản trị. Không gắn token này vào Telegraf, Grafana, ứng dụng web hoặc pipeline ingest thông thường.

### 5.2. Không nhầm Core với Enterprise resource tokens

Tài liệu InfluxDB 3 Core hiện hành mô tả operator token và named admin token cho quản trị; admin token có quyền trên toàn bộ server. Lệnh tạo token với tùy chọn permission cho database là tài liệu cho InfluxDB 3 Enterprise (và các tài liệu Cloud tương ứng), không nên mặc định rằng lệnh này có sẵn trên Core.

Điều này tạo ra một giới hạn quan trọng cho least privilege: nếu triển khai Core chỉ có admin token toàn quyền, việc dùng cùng kiểu token cho writer và reader không tạo được ranh giới read-only/write-only. Không giải quyết vấn đề bằng cách cấp token admin cho từng ứng dụng.

Nếu cần nhiều danh tính ứng dụng với quyền read/write tách biệt theo database, hãy đánh giá InfluxDB 3 Enterprise resource tokens hoặc một kiến trúc triển khai cách ly phù hợp với yêu cầu bảo mật. Có thể tách instance/network boundary theo workload, giới hạn ai truy cập endpoint, và đặt lớp dịch vụ có authorization trước Core; nhưng lớp proxy đó phải được kiểm thử như một security boundary thực sự.

### 5.3. Bảo vệ operator token

- Giữ operator token trong secret manager với quyền truy cập rất hạn chế.
- Chỉ dùng cho bootstrap và quản trị hệ thống.
- Tạo named admin token riêng cho tác vụ quản trị có thời hạn nếu phù hợp.
- Không đưa token vào shell history, issue tracker, log hoặc file cấu hình được commit.
- Chuẩn bị quy trình regenerate operator token và cập nhật secret ở các hệ thống quản trị phụ thuộc.
- Không mở endpoint Core ra Internet công khai chỉ vì đã có token; vẫn cần TLS, firewall và network segmentation.

## 6. InfluxDB 3 Enterprise: resource token và RBAC

### 6.1. Resource token cho writer và reader

InfluxDB 3 Enterprise hỗ trợ resource token có quyền cụ thể trên database hoặc system resource. Token database có thể chỉ read, chỉ write hoặc cả hai. Dùng tên token thể hiện workload và database.

Token chỉ ghi vào database telemetry:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
~~~

Token chỉ đọc database telemetry:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
~~~

Có thể cấp quyền trên nhiều database bằng danh sách phân tách dấu phẩy, nhưng chỉ làm vậy nếu workload thật sự cần. Tránh wildcard db:*:read,write cho token ứng dụng vì nó xóa bỏ ranh giới database.

Resource token có expiry; nếu không đặt expiry, token tiếp tục có hiệu lực cho đến khi bị thu hồi. Chọn thời hạn phù hợp với vòng đời workload và lịch rotation, không chọn thời hạn ngắn đến mức gây gián đoạn ingest ngoài dự kiến.

### 6.2. Resource token và user role là hai lớp khác nhau

- **Resource token:** credential cho workload/API, được cấp quyền trên database hoặc system resource cụ thể.
- **User role/RBAC:** quyền của người đăng nhập tương tác bằng multi-user authentication.
- **Admin token:** token có quyền toàn hệ thống.

Multi-user authentication và RBAC trong InfluxDB 3 Enterprise 3.12 là tính năng generally available nhưng vẫn opt-in. Cần bật tùy chọn user-auth-type bằng basic, oauth hoặc cả hai. OAuth/OIDC phù hợp khi tổ chức muốn dùng identity provider tập trung; basic sign-in yêu cầu cấu hình RSA key pair để ký JWT.

RBAC người dùng bổ sung cho token API, không tự thay thế token của Telegraf hoặc ứng dụng. Một workload vẫn nên dùng resource token được cấp đúng database/action.

### 6.3. Hiểu đúng ba role có sẵn

| Role | Quyền được tài liệu hóa | Có phải reader dữ liệu không? |
|---|---|---|
| Admin | Toàn quyền resource; quản lý user, role và token | Có, nhưng quá rộng cho dashboard |
| Auditor | Liệt kê/mô tả database và đọc metadata token/user/role; không query hoặc write dữ liệu | Không |
| Member | Query và write dữ liệu, tạo database; tạo/đọc/xóa token; đọc user/role; không xóa database hoặc quản lý user/role/admin token | Không phải read-only; có cả query và write |

Tên Auditor dễ gây hiểu nhầm. Trong InfluxDB 3 Enterprise, role này không đọc được dữ liệu time series. Nếu cần user tương tác chỉ đọc dữ liệu, cần dùng custom role có quyền phù hợp nếu tổ chức đã bật và quản lý custom role authoring, hoặc dùng resource token read-only cho workload đọc.

Custom role authoring bị tắt mặc định trong cấu hình RBAC. Chỉ bật khi có quy trình quản trị role và review quyền; không tự mở rộng quyền authoring cho người dùng thông thường.

### 6.4. Cảnh báo về quyền tạo token vượt phạm vi role

Tài liệu InfluxDB 3 Enterprise nêu một giới hạn quan trọng: user có quyền tạo resource token (ví dụ Member) có thể tạo token có database permission rộng hơn quyền database của chính role đó. Nói cách khác, quyền tạo token có thể trở thành con đường cấp quyền vượt phạm vi của user.

Vì vậy:

- Chỉ cấp quyền tạo resource token cho người thật sự đáng tin cậy.
- Hạn chế quyền quản lý token; không cấp chỉ vì user cần query dữ liệu.
- Kiểm tra permission của từng token sau khi tạo.
- Ưu tiên quy trình để admin hoặc service owner được ủy quyền tạo token scoped cho workload.
- Định kỳ rà soát token wildcard và token có expiry dài.

### 6.5. Token cho health và system endpoint

Enterprise hỗ trợ system resource token cho endpoint thông tin hệ thống. Ví dụ, một health probe chỉ cần quyền đọc health:

~~~bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "kubernetes-health-probe" \
  --expiry 30d
~~~

Không cấp system:*:read nếu probe chỉ cần /health. Endpoint metrics, ping, ready và health có thể chứa thông tin vận hành; chỉ cấp phần thực sự cần.

## 7. Bảng chọn quyền theo workload

| Workload | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
|---|---|---|---|
| Telegraf ghi telemetry | User WRITE trên database | Token write trên bucket | Resource token db:telemetry:write |
| Grafana đọc telemetry | User READ trên database | Token read trên bucket | Resource token db:telemetry:read |
| Job backfill | WRITE; thêm READ nếu job cần đọc đối chiếu | Token read/write trên đúng bucket | Token db:telemetry:read,write |
| Health probe | Tùy endpoint/service; không giả định HTTP auth bảo vệ mọi plugin | Quyền endpoint phù hợp theo triển khai | System token system:health:read nếu cần |
| Quản trị database/user | Admin user | Token quản trị phù hợp trong organization | Admin role/admin token |
| Dashboard vận hành | READ, không WRITE | Read-only token | Read-only resource token hoặc user role phù hợp |

Với InfluxDB 3 Core, không thay cột Enterprise bằng admin token toàn quyền rồi xem đó là least privilege. Nếu Core không cung cấp token scoped trong bản đang triển khai, phải giải quyết ranh giới tin cậy bằng kiến trúc và kiểm soát truy cập bổ sung hoặc chọn edition có resource token.

## 8. Bảo vệ credential và đường truyền

### 8.1. Dùng TLS/HTTPS

Token hoặc password gửi qua HTTP không mã hóa có thể bị đọc trên đường truyền. Dùng HTTPS với chứng chỉ được client tin cậy; không tắt xác minh chứng chỉ trong production.

InfluxDB 2.x có hướng dẫn cấu hình TLS trên server và cách kết nối Telegraf qua HTTPS. InfluxDB 3 Core hỗ trợ cấu hình TLS certificate/key và phiên bản TLS tối thiểu. Với reverse proxy, phải bảo vệ cả đoạn client-to-proxy và proxy-to-InfluxDB theo mô hình mạng thực tế.

### 8.2. Lưu secret đúng chỗ

- Dùng secret manager, vault, Kubernetes Secret hoặc secret store của nền tảng.
- Phân quyền đọc secret theo service account của workload.
- Không commit token/password vào Git hoặc file ví dụ được chia sẻ.
- Không đưa secret vào command-line argument nếu môi trường có thể ghi process list hoặc shell history.
- Không log header Authorization, password, token raw hoặc file cấu hình đã render.
- Hạn chế quyền đọc file secret trên host/container; không cấp quyền đọc cho mọi user.
- Có quy trình thay secret và cập nhật đồng bộ client.

Trong ví dụ Telegraf, biến môi trường chỉ minh họa cách inject secret. Trong môi trường production, bảo đảm process Telegraf thực sự nhận được biến đó từ secret store và không in cấu hình đã mở rộng ra log.

### 8.3. Phân đoạn mạng

Authentication không thay thế network control. Chỉ cho phép client cần thiết truy cập port InfluxDB. Không expose trực tiếp database endpoint ra Internet nếu không có thiết kế bảo vệ phù hợp.

- Chỉ bind vào interface cần dùng.
- Dùng firewall/security group cho phép source IP hoặc subnet của Telegraf/Grafana.
- Tách mạng quản trị khỏi mạng ingest nếu có thể.
- Hạn chế các plugin/service endpoint không dùng.
- Với InfluxDB 1.x, kiểm tra riêng Graphite, collectd và các endpoint ngoài HTTP API vì HTTP authentication không tự bảo vệ chúng.
- Giới hạn quyền shell/container và quyền đọc data directory; người có quyền truy cập file database hoặc token file có thể vượt qua lớp API authorization.

## 9. Vòng đời token: tạo, phân phối, rotation và thu hồi

Một token không nên sống mãi chỉ vì ứng dụng đang chạy ổn định. Cần gắn token với owner, mục đích, resource scope, môi trường, ngày tạo và lịch rotation.

### 9.1. Tạo một token cho một workload

Ví dụ một nhà máy có hai Telegraf agent và một Grafana datasource:

- telegraf-plant-a-prod-write
- telegraf-plant-b-prod-write
- grafana-ops-prod-read

Nếu một agent bị lộ token, chỉ thu hồi token của agent đó. Không cần thay token của mọi ứng dụng.

### 9.2. Rotation không gây gián đoạn

Quy trình rotation an toàn:

1. Tạo credential mới với cùng hoặc hẹp hơn scope cần thiết.
2. Lưu secret mới vào secret manager.
3. Cập nhật một workload thử nghiệm và xác minh write/read đúng.
4. Cập nhật các replica còn lại theo rolling deployment.
5. Xác minh request thành công bằng token mới và không còn client dùng token cũ.
6. Revoke/delete token cũ.
7. Ghi lại owner, thời điểm rotation và kết quả kiểm thử.

Với InfluxDB 2.x, không thể sửa permission của token đã tạo; tạo token mới với permission chính xác rồi chuyển workload sang token mới. Token cũ chỉ thu hồi sau khi xác nhận không còn client sử dụng.

### 9.3. Khi credential bị lộ

- Xác định token/user, workload, bucket/database và permission bị ảnh hưởng.
- Thu hồi token hoặc password ngay khi có thể.
- Tạo credential thay thế với scope tối thiểu.
- Kiểm tra log truy cập và dữ liệu bất thường trong khoảng thời gian có rủi ro.
- Xem xét dữ liệu bị ghi sai, bị xóa hoặc bị truy vấn trái phép.
- Cập nhật secret store và xác minh tất cả replica.
- Kiểm tra xem token có được tái sử dụng ở môi trường khác không.

Không chỉ đổi secret ở một máy rồi giữ token cũ hoạt động. Nếu cùng token được chia sẻ cho nhiều workload, phải tìm và cập nhật tất cả nơi đang dùng nó.

## 10. Kiểm thử quyền bằng cả hành động được phép và bị cấm

Không kết luận một danh tính là least privilege chỉ vì một query thành công. Phải xác minh cả hai phía: thao tác cần thiết được phép và thao tác ngoài phạm vi bị từ chối.

### 10.1. Ma trận kiểm thử

| Danh tính | Hành động | Kết quả mong đợi |
|---|---|---|
| Telegraf writer | Ghi point vào bucket/database được giao | Thành công |
| Telegraf writer | Query dữ liệu nếu chỉ được cấp write | Bị từ chối |
| Telegraf writer | Tạo database hoặc token | Bị từ chối |
| Grafana reader | Query dữ liệu trong phạm vi được cấp | Thành công |
| Grafana reader | Ghi point | Bị từ chối |
| Grafana reader | Xóa database hoặc tạo admin token | Bị từ chối |
| Administrator | Quản lý user/token/database theo nhiệm vụ | Thành công |
| Request không token hoặc token sai | Gọi endpoint cần xác thực | Bị từ chối |

HTTP 401 Unauthorized thường biểu thị thiếu hoặc sai credential; 403 Forbidden biểu thị danh tính đã được xác thực nhưng không có quyền thực hiện hành động. Không dựa vào status code duy nhất; ghi nhận cả endpoint, token identity, resource và action để chẩn đoán.

### 10.2. Kiểm thử InfluxDB 1.x

Dùng telegraf-writer thử ghi vào database được cấp quyền. Sau đó thử query:

~~~bash
curl -u telegraf-writer:"$INFLUX_WRITER_PASSWORD" \
  -G "https://influx.example.internal:8086/query" \
  --data-urlencode 'db=telemetry' \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

Request query phải bị từ chối nếu user chỉ có WRITE. Kiểm tra grants bằng admin:

~~~sql
SHOW GRANTS FOR "telegraf-writer";
SHOW GRANTS FOR "grafana-reader";
~~~

### 10.3. Kiểm thử InfluxDB 2.x

Dùng write token gọi endpoint ghi hoặc chạy Telegraf thử nghiệm. Sau đó dùng cùng token thử query bucket; request query phải bị từ chối nếu token chỉ có write.

Dùng read token chạy query từ Grafana; thử ghi bằng read token phải bị từ chối. Kiểm tra danh sách token và permission trong UI/CLI bằng tài khoản quản trị được kiểm soát.

### 10.4. Kiểm thử InfluxDB 3 Enterprise

Tạo hai resource token db:telemetry:write và db:telemetry:read. Xác minh:

- Writer ghi được vào telemetry.
- Writer không query được nếu chỉ có write.
- Reader query được telemetry.
- Reader không ghi được.
- Cả hai không tạo/xóa database, quản lý user hoặc cấp admin token.
- Token hết hạn hoặc bị xóa không còn xác thực được.

Nếu đang dùng RBAC user login, kiểm thử riêng role của user và resource token của workload. Đừng giả định kết quả kiểm thử một lớp tự động chứng minh lớp còn lại.

### 10.5. Kiểm thử InfluxDB 3 Core

Nếu đang chạy Core với admin token toàn quyền, một test ghi và một test query thành công không chứng minh token đã được giới hạn. Tài liệu Core hiện hành mô tả admin token toàn quyền; không dùng admin token trong workload rồi đánh dấu writer/reader đã least privilege.

Trong trường hợp cần ranh giới reader/writer nhưng Core deployment không có scoped token, ghi nhận rõ giới hạn thiết kế và áp dụng network/service boundary bổ sung hoặc chuyển sang edition hỗ trợ resource token.

## 11. Các lỗi phân quyền thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng admin/operator token cho Telegraf | Agent có quyền vượt xa nhiệm vụ ghi | Token/user chỉ WRITE trên đúng bucket/database |
| Dùng chung token cho Telegraf và Grafana | Không thể tách read/write hoặc thu hồi từng workload | Tạo token riêng theo workload |
| Cấp ALL trong InfluxDB 1.x cho writer | Writer có thêm quyền đọc không cần thiết | Chỉ GRANT WRITE |
| Dùng All Access token 2.x cho dashboard | Dashboard có thể ghi vào toàn bộ bucket trong organization | Token chỉ read trên bucket cần thiết |
| Nghĩ token 2.x có thể sửa permission sau khi tạo | Không thể giảm scope của token cũ | Tạo token mới với permission đúng và revoke token cũ |
| Dùng token của user cá nhân cho service | Xóa user cá nhân có thể làm service token ngừng hoạt động | Dùng user dịch vụ có owner rõ ràng |
| Nghĩ Auditor 3 Enterprise là data reader | Auditor không query dữ liệu time series | Dùng resource token read-only hoặc custom role phù hợp |
| Dùng Member làm reader-only | Member có cả quyền query và write | Resource token db:...:read hoặc role tùy chỉnh |
| Dùng --permission Enterprise trên Core | Lệnh/cơ chế không được edition Core hiện hành tài liệu hóa | Xác minh edition; Core docs mô tả admin token toàn quyền |
| Cho user không đáng tin quyền tạo token 3 Enterprise | Token có thể được cấp database scope rộng hơn role | Hạn chế quyền create resource token và review permission |
| Chỉ bật auth mà không bật TLS | Credential có thể bị lộ trên mạng | HTTPS/TLS và xác minh certificate |
| Cho rằng HTTP auth 1.x bảo vệ Graphite/collectd | Một số service endpoint không dùng HTTP authentication | Tắt endpoint không cần, giới hạn mạng và bảo vệ riêng |
| Đặt token trong Git hoặc log | Credential tồn tại lâu và khó thu hồi hết bản sao | Secret manager, log redaction và rotation |
| Không kiểm thử thao tác bị cấm | Quyền thừa không được phát hiện | Test positive và negative cho từng danh tính |

## 12. Bài thực hành: tách writer, reader và admin

### 12.1. Kịch bản

Một hệ thống giám sát nhà máy có:

- Telegraf thu thập metric vào vùng telemetry.
- Grafana đọc dữ liệu để hiển thị dashboard.
- Nhóm nền tảng quản lý database, bucket, token và user.
- Production và staging cần credential riêng.

Mục tiêu:

1. Telegraf chỉ ghi vào vùng telemetry production.
2. Grafana chỉ đọc vùng telemetry production.
3. Admin quản lý tài nguyên bằng credential riêng.
4. Staging không dùng lại secret production.
5. Mọi token có tên, owner và mục đích rõ ràng.

### 12.2. Thực hiện với InfluxDB 2.x

Tạo hai token scoped theo bucket:

~~~bash
influx auth create \
  --org ops \
  --write-bucket PROD_TELEMETRY_BUCKET_ID \
  --description "telegraf-prod-writer"

influx auth create \
  --org ops \
  --read-bucket PROD_TELEMETRY_BUCKET_ID \
  --description "grafana-prod-reader"
~~~

Phân phối token thứ nhất cho Telegraf và token thứ hai cho Grafana qua secret store. Tạo token khác cho staging với bucket staging. Admin token không được đưa vào datasource hoặc agent.

### 12.3. Thực hiện với InfluxDB 3 Enterprise

Tạo resource token tương ứng:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-prod-writer" \
  --expiry 90d

influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-prod-reader" \
  --expiry 90d
~~~

Nếu cần user tương tác, bật multi-user authentication theo cấu hình Enterprise đã được duyệt và gán role phù hợp. Không cấp Member cho dashboard chỉ vì cần đọc dữ liệu; Member có cả query và write. Auditor không phải role đọc time series.

### 12.4. Kiểm tra nghiệm thu

- Writer ghi thành công vào vùng production được giao.
- Writer bị từ chối khi thử query hoặc thao tác quản trị.
- Reader query được và bị từ chối khi ghi.
- Token production không hoạt động trên staging nếu không được cấp quyền.
- Admin token không xuất hiện trong cấu hình Telegraf/Grafana.
- Secret không xuất hiện trong Git, log hoặc output kiểm thử.
- Có người chịu trách nhiệm cho từng token và ngày rotation tiếp theo.

## 13. Checklist quản trị định kỳ

### Danh tính và quyền

- [ ] Mỗi workload có user/token riêng hoặc một identity riêng cho nhóm workload có cùng vòng đời.
- [ ] Writer chỉ có write trên database/bucket cần thiết.
- [ ] Reader chỉ có read trên database/bucket cần thiết.
- [ ] Admin được giới hạn cho nhóm vận hành được ủy quyền.
- [ ] Không có token operator/all-access trong Telegraf, Grafana hoặc ứng dụng.
- [ ] Đã phân biệt rõ InfluxDB 3 Core và Enterprise.

### Credential và đường truyền

- [ ] HTTPS/TLS được bật và client xác minh certificate.
- [ ] Token/password được lưu trong secret manager.
- [ ] Không có secret trong Git, log, image hoặc command history.
- [ ] Token có owner, purpose, environment và resource scope rõ ràng.
- [ ] Có lịch rotation và quy trình revoke khi lộ secret.
- [ ] Quyền đọc file secret và data directory được giới hạn.

### Kiểm thử và rà soát

- [ ] Có test thao tác được phép và thao tác bị cấm cho writer/reader.
- [ ] Kiểm tra token hết hạn hoặc bị thu hồi không còn dùng được.
- [ ] Rà soát token wildcard, token cũ và token không rõ owner.
- [ ] Rà soát quyền tạo token của user trong InfluxDB 3 Enterprise.
- [ ] Kiểm tra service endpoint/plugin không được bảo vệ bởi HTTP auth 1.x.
- [ ] Ghi nhận rõ giới hạn nếu InfluxDB 3 Core không cung cấp token scoped trong bản đang dùng.

## 14. Bài tập và lời giải

### Bài 1 — Telegraf có cần READ không?

Telegraf chỉ gửi CPU, memory và disk metrics vào bucket system_metrics. Quyền nào là đủ?

**Đáp án:** Write trên bucket system_metrics. Không cấp read, all-access hoặc quyền quản trị nếu agent không truy vấn dữ liệu.

### Bài 2 — Grafana có cần WRITE không?

Grafana chỉ truy vấn dữ liệu để vẽ dashboard. Nên cấp quyền gì?

**Đáp án:** Read trên đúng bucket/database cần truy vấn. Không cấp write.

### Bài 3 — InfluxDB 1.x GRANT ALL

Writer cần ghi vào database telemetry. Có nên dùng GRANT ALL ON telemetry?

**Đáp án:** Không. Dùng GRANT WRITE ON telemetry. ALL bao gồm cả READ và WRITE.

### Bài 4 — InfluxDB 1.x auth-enabled

Đã đặt auth-enabled = true. Có thể kết luận tất cả service endpoint đều yêu cầu user/password không?

**Đáp án:** Không. Authentication được áp dụng ở phạm vi HTTP request; tài liệu 1.x lưu ý Graphite/collectd và một số service endpoint không được xác thực theo cơ chế này.

### Bài 5 — InfluxDB 2.x token

Một dashboard cần đọc bucket telemetry. Nên dùng Operator, All Access hay Read/Write token?

**Đáp án:** Read/Write token chỉ có quyền read trên bucket telemetry. Operator và All Access rộng hơn nhu cầu.

### Bài 6 — Token 2.x bị lộ

Token write-only bị lộ. Có thể sửa token đó thành token read-only không?

**Đáp án:** Không. Permission của token đã tạo không thể thay đổi. Tạo token mới với permission đúng, chuyển workload rồi revoke token cũ.

### Bài 7 — Xóa user tạo token

Một user dịch vụ tạo token cho Telegraf. Nếu xóa user đó, token có tiếp tục hoạt động không?

**Đáp án:** Không. Token gắn với user tạo ra và ngừng hoạt động khi user bị xóa.

### Bài 8 — InfluxDB 3 Core

Có thể dùng lệnh tạo token permission db:telemetry:read trên Core chỉ vì lệnh này có trong tài liệu Enterprise không?

**Đáp án:** Không. Phải kiểm tra edition/version. Tài liệu Core hiện hành mô tả admin token toàn quyền; resource token permission là tính năng được tài liệu hóa cho Enterprise/Cloud.

### Bài 9 — InfluxDB 3 Enterprise Auditor

Một dashboard cần query nhiệt độ nhưng user được gán Auditor. Vì sao query không thành công?

**Đáp án:** Auditor có thể đọc metadata database/user/token/role nhưng không query hoặc write dữ liệu. Dùng resource token read-only hoặc role tùy chỉnh phù hợp.

### Bài 10 — InfluxDB 3 Enterprise Member

Có nên cấp Member cho dashboard chỉ đọc?

**Đáp án:** Không nếu cần least privilege. Member có thể query và write dữ liệu, đồng thời có quyền tạo database và token. Dùng resource token read-only hoặc custom role phù hợp.

### Bài 11 — Token scope vượt role

Một Member chỉ được giao làm việc với database A nhưng có quyền tạo resource token. Rủi ro nào cần xem xét?

**Đáp án:** Tài liệu Enterprise nêu token có thể được tạo với database scope rộng hơn role của người tạo. Hạn chế quyền tạo token và kiểm tra permission sau khi tạo.

### Bài 12 — Không có TLS

Token scoped đúng nhưng client gửi qua HTTP không mã hóa. Rủi ro gì vẫn tồn tại?

**Đáp án:** Credential có thể bị nghe lén trên đường truyền. Cần HTTPS/TLS, xác minh certificate và network segmentation.

### Bài 13 — Dùng chung token cho hai Telegraf agent

Một agent bị xâm nhập. Vì sao token riêng từng agent tốt hơn?

**Đáp án:** Có thể thu hồi đúng credential của agent bị ảnh hưởng mà không làm gián đoạn agent còn lại. Dễ truy vết owner và vòng đời token.

### Bài 14 — Test quyền

Writer ghi thành công. Đã đủ để xác nhận least privilege chưa?

**Đáp án:** Chưa. Phải thử cả thao tác writer không được phép như query, tạo token hoặc xóa database và xác nhận bị từ chối.

### Bài 15 — All Access token trong InfluxDB 2.x

All Access token có giống Operator token không?

**Đáp án:** Không. All Access cấp read/write toàn resource trong một organization; Operator có phạm vi rộng hơn trên tất cả organization và quyền operator.

### Câu hỏi tự kiểm tra

1. **Least privilege là gì?** Chỉ cấp các hành động và tài nguyên cần cho công việc.
2. **Authentication khác authorization thế nào?** Authentication xác định danh tính; authorization quyết định danh tính được làm gì trên resource nào.
3. **Writer cần quyền gì?** Write trên đúng database/bucket được giao.
4. **Reader cần quyền gì?** Read trên đúng database/bucket được phép truy vấn.
5. **Admin có nên được dùng trong Telegraf không?** Không.
6. **InfluxDB 1.x cấp READ/WRITE theo phạm vi nào?** Theo database.
7. **ALL trong InfluxDB 1.x gồm gì?** Cả READ và WRITE.
8. **SHOW GRANTS FOR user dùng để làm gì?** Kiểm tra quyền database đã cấp cho user.
9. **InfluxDB 1.x auth có bảo vệ mọi plugin/service endpoint không?** Không; một số endpoint như Graphite/collectd không được xác thực theo HTTP auth.
10. **InfluxDB 2.x token scoped theo resource nào?** Bucket trong organization.
11. **Operator token 2.x có phạm vi ra sao?** Toàn bộ organization và quyền operator; phải bảo vệ nghiêm ngặt.
12. **All Access token 2.x có phạm vi nào?** Read/write mọi resource trong một organization.
13. **Read/Write token 2.x có thể chỉ read hoặc write không?** Có.
14. **Token 2.x có thể đổi permission sau khi tạo không?** Không; tạo token mới và revoke token cũ.
15. **Token 2.x có liên quan user tạo ra không?** Có; xóa user tạo token làm token ngừng hoạt động.
16. **Token hashing được bật mặc định từ phiên bản OSS 2.x nào?** 2.9.0.
17. **InfluxDB 3 Core operator token có quyền gì?** Toàn quyền quản trị server.
18. **Có nên áp dụng Enterprise permission token cho Core không?** Không nếu Core version/edition không tài liệu hóa tính năng đó.
19. **InfluxDB 3 Enterprise resource token dùng để làm gì?** Cấp quyền read/write cụ thể cho database hoặc system resource.
20. **Auditor của InfluxDB 3 Enterprise có query time-series data không?** Không.
21. **Member của InfluxDB 3 Enterprise có write data không?** Có.
22. **Admin của InfluxDB 3 Enterprise có quyền gì?** Toàn quyền resource, gồm quản lý user, role và token.
23. **RBAC multi-user authentication 3 Enterprise có mặc định bật không?** Không; là tính năng opt-in.
24. **Tên và description của token giúp gì?** Nhận diện mục đích và owner khi rà soát vòng đời.
25. **Vì sao token không nên dùng chung giữa Grafana và Telegraf?** Hai workload có nhu cầu quyền khác nhau và cần thu hồi độc lập.
26. **HTTPS bảo vệ điều gì?** Mã hóa đường truyền và giúp client xác minh server nếu dùng certificate tin cậy.
27. **Token bị lộ cần xử lý thế nào?** Thu hồi, tạo credential thay thế, cập nhật workload và rà soát hoạt động liên quan.
28. **Vì sao phải test thao tác bị cấm?** Để phát hiện quyền thừa mà test thành công đơn thuần không thể phát hiện.
29. **Filter trong Flux có thay thế authorization không?** Không; filter chỉ giới hạn kết quả query, không giới hạn quyền truy cập của token.
30. **Khi nào cần tách database/bucket?** Khi workload hoặc nhóm người dùng cần ranh giới truy cập độc lập mà permission hiện tại không thể giới hạn đủ chi tiết.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB 1.x OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/).
- [InfluxDB 2.x OSS — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/).
- [InfluxDB 2.x OSS — Create a token and scope permissions](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/).
- [InfluxDB 2.x OSS — Manage security and authorization](https://docs.influxdata.com/influxdb/v2/admin/security/).
- [InfluxDB 2.x OSS — Enable TLS encryption](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/).
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/).
- [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/).
- [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/).
- [InfluxDB 3 Core — Security configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/).
- [InfluxDB 3 Enterprise — Role-based access control](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/).
- [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/).
- [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/).
- [InfluxDB 3 Enterprise — Token permission CLI reference](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/token/permission/).
- [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/).

**Ghi nhớ:** writer chỉ cần write, reader chỉ cần read, administrator mới quản lý tài nguyên và danh tính. InfluxDB 1.x giới hạn theo database; 2.x dùng token theo bucket; 3 Enterprise hỗ trợ resource token theo database và RBAC tùy chọn. Phải phân biệt rõ InfluxDB 3 Core với Enterprise, bảo vệ token bằng secret store và TLS, tách credential theo workload, rồi kiểm thử cả thao tác được phép lẫn thao tác bị cấm.
