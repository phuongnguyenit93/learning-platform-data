# Kiểm toán truy cập và tính năng bảo mật riêng của Enterprise hoặc Cloud

> **Chương:** Bảo mật  
> **Phạm vi:** Lập và thực hiện kiểm toán quyền truy cập InfluxDB, nhận diện dấu vết kiểm toán mà từng sản phẩm thực sự cung cấp, và sử dụng các tính năng bảo mật riêng của Enterprise hoặc Cloud. Bài phân biệt audit trail với log vận hành, query history, inventory người dùng/token và báo cáo tuân thủ của nhà cung cấp.
>
> **Kết quả cần đạt:** Biết kiểm tra người dùng, vai trò và token; bật đúng nguồn log kiểm toán trên InfluxDB Enterprise v1; hiểu RBAC đa người dùng của InfluxDB 3 Enterprise 3.12; khai thác query log của Cloud Dedicated; phân biệt InfluxDB 3 Cloud với Cloud TSM đời cũ; và xây dựng quy trình lưu bằng chứng, rà soát quyền, thu hồi credential và điều tra sự cố.

## 1. Kiểm toán truy cập cần chứng minh điều gì?

Kiểm toán truy cập (access audit) là quá trình thu thập và đối chiếu bằng chứng để trả lời các câu hỏi:

- **Ai** đã xác thực hoặc sử dụng credential nào?
- **Ai** được cấp quyền gì, trên database/instance/cluster nào?
- **Ai** đã tạo, thay đổi, thu hồi user, role hoặc token?
- **Hoạt động nào** đã xảy ra: query, write, thay đổi cấu hình, quản trị cluster?
- **Khi nào và từ đâu** request được gửi?
- **Kết quả** thành công, bị từ chối hay thất bại?
- **Bằng chứng** được lưu ở đâu, ai được đọc và giữ trong bao lâu?

Không phải mọi log đều trả lời được tất cả các câu hỏi này. Cần phân biệt ít nhất bốn loại dữ liệu:

| Loại dữ liệu | Ví dụ | Giá trị kiểm toán |
| --- | --- | --- |
| Audit event | Tạo user, đổi role, gọi Meta API, tạo/revoke invitation | Cho biết hành động quản trị và principal liên quan |
| Access/request log | HTTP request, địa chỉ client, endpoint, status, request ID | Cho biết request đi vào dịch vụ và kết quả HTTP |
| Query history | Query text, database, token ID, thời điểm, trạng thái | Cho biết hoạt động truy vấn dữ liệu |
| Operational log | Compaction, WAL, lỗi storage, latency | Hỗ trợ vận hành và điều tra lỗi; thường không đủ để chứng minh ai đã truy cập dữ liệu |

Một dashboard health hoặc server log có nhiều dòng không đồng nghĩa hệ thống đã có audit trail đầy đủ. Ngược lại, một bảng query history chi tiết cũng không chứng minh được ai đã thay đổi role hay xóa token.

### 1.1. Phân biệt authentication, authorization và accounting

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication (AuthN) | Danh tính nào đang kết nối? | Username/password, OAuth/OIDC, API token |
| Authorization (AuthZ) | Danh tính đó được phép làm gì? | Read/write một database, quản lý token, tạo database |
| Accounting/Audit | Hành động nào đã xảy ra và có bằng chứng gì? | Request log, query history, audit event, invitation history |

Bật authentication không tự tạo audit log. Tạo role không tự chứng minh request nào đã dùng role đó. Bật log vận hành không bảo đảm log chứa principal, token ID hoặc hành động quản trị.

### 1.2. Audit trail đầy đủ cần nhiều nguồn

Một hệ thống kiểm toán thực tế thường ghép các nguồn:

1. InfluxDB user/role/token inventory.
2. Log từ API hoặc Meta API của InfluxDB.
3. Query history nếu sản phẩm cung cấp.
4. Identity provider log cho SSO/OIDC.
5. Reverse proxy, API gateway hoặc load balancer log.
6. SIEM/log archive bên ngoài.
7. Ticket/change record cho các thay đổi được phê duyệt.

Mỗi nguồn có phạm vi khác nhau. Hãy lập bản đồ sự kiện nào được ghi ở đâu, sự kiện nào không có sẵn và cần kiểm soát bù.

---

## 2. Khả năng kiểm toán theo thế hệ và edition

Không dùng một mô tả chung cho mọi sản phẩm InfluxDB. Tính năng audit và RBAC thay đổi đáng kể theo thế hệ, edition và cách triển khai.

| Sản phẩm | Quản lý quyền | Bằng chứng truy cập/quản trị được tài liệu hóa | Giới hạn quan trọng |
| --- | --- | --- | --- |
| InfluxDB 1 OSS | Authentication và quyền ở mức database | HTTP/server logs do người vận hành thu thập | Không có Fine-Grained Authorization (FGA) của Enterprise |
| InfluxDB Enterprise 1.x | Database, measurement, series; LDAP và các cơ chế Enterprise | Meta API audit-style logging qua cluster-tracing; HTTP/structured logs | cluster-tracing tập trung vào request tới meta nodes, không phải mọi query/write |
| InfluxDB 2 OSS | API tokens và quyền theo organization/bucket | Server logs và token inventory do quản trị viên vận hành | Không nên giả định có Enterprise audit trail |
| InfluxDB Cloud (TSM, thế hệ 2) | Tài liệu Cloud TSM mô tả Owner role và token permission | InfluxData công bố việc truy cập nội bộ được log/audit; có SOC 2 report | Log nội bộ của nhà cung cấp không phải customer-accessible audit export |
| InfluxDB 3 Core | Token authentication; không có multi-user RBAC của Enterprise | system.queries cho truy vấn gần đây; system/operational logs | system.queries là trạng thái trong bộ nhớ, không phải audit log bền vững |
| InfluxDB 3 Enterprise 3.12+ | Multi-user authentication và RBAC, bật opt-in | system.queries, server logs, các log chuyên biệt | system.queries vẫn là dữ liệu gần đây/ephemeral; không thay audit pipeline |
| InfluxDB 3 Cloud | Admin/Member/Auditor, custom roles và account/instance permissions | User/invitation records trong Admin UI | Invitation history và user list không phải nhật ký đầy đủ mọi thao tác |
| InfluxDB Cloud Dedicated | Admin/Member/Auditor, quản lý user và database tokens | Invitation history, Query History/query_log khi được bật | Query log mặc định tắt, chỉ ghi query; không bao phủ mọi thao tác quản trị |

**Ngày đối chiếu tài liệu:** 2026-12-07. Tính năng có thể khác giữa Cloud TSM cũ, InfluxDB 3 Cloud và Cloud Dedicated. Trước khi lập hồ sơ tuân thủ, xác nhận tên sản phẩm, version, region và gói dịch vụ đang dùng.

---

## 3. InfluxDB Enterprise v1: FGA và audit log của Meta API

### 3.1. Bật authentication trước khi quản lý quyền

Trong InfluxDB 1.x, authentication mặc định tắt. Nếu chưa bật, authorization không được thực thi. Enterprise FGA cũng yêu cầu authentication phải được bật trước.

Tạo admin user bằng InfluxQL:

~~~sql
CREATE USER audit_admin WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES
~~~

Trong file cấu hình data node:

~~~toml
[http]
  auth-enabled = true
~~~

Với cluster Enterprise, cấu hình xác thực của meta/data nodes phải nhất quán theo tài liệu phiên bản đang chạy. Sau khi thay đổi, restart các meta và data nodes theo quy trình vận hành của cluster.

Không đặt mật khẩu thật trong script hoặc tài liệu được commit. Dùng secret manager hoặc cơ chế triển khai bảo mật.

### 3.2. Enterprise Fine-Grained Authorization (FGA)

InfluxDB Enterprise v1 có Fine-Grained Authorization để kiểm soát quyền ở các cấp:

- Database.
- Measurement.
- Series.

InfluxDB OSS 1.x chỉ cung cấp quyền database-level READ/WRITE/ALL. FGA là tính năng riêng của Enterprise.

Một quy trình FGA điển hình:
1. Bật authentication.
2. Tạo user và role.
3. Cấp quyền database cơ sở.
4. Đặt restriction cho user không phải admin.
5. Tạo grant để mở đúng phạm vi cần thiết.
6. Rà soát permission mapping và kiểm thử bằng user không có quyền admin.

Ví dụ cấp quyền cơ sở:

~~~sql
CREATE DATABASE telemetry
CREATE USER analyst WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT READ ON telemetry TO analyst
~~~

FGA cho phép quản trị viên giới hạn quyền đọc/ghi sâu hơn theo measurement hoặc series thông qua Meta API. Không nên chỉ dựa vào câu lệnh GRANT database rồi cho rằng đã giới hạn toàn bộ dữ liệu.

**Giới hạn quan trọng:**

Tài liệu Enterprise v1 nêu rõ FGA không áp dụng cho thao tác read/write được thực hiện qua Flux. Nếu dựa vào FGA để phân tách quyền ở measurement/series, cần vô hiệu hóa Flux theo khuyến nghị của InfluxData hoặc thiết kế kiểm soát bù ở lớp dịch vụ. Nếu không, có thể tồn tại đường truy cập không chịu các restriction FGA.

### 3.3. Bật audit-style logging cho Meta API

InfluxDB Enterprise v1 có tùy chọn **cluster-tracing** trong cấu hình meta node. Mặc định là false. Khi bật, meta node ghi các HTTP request tới Meta API và thông tin POST đã được sanitize để thể hiện lệnh quản trị.

Ví dụ cấu hình file meta node:

~~~toml
[meta]
  cluster-tracing = true
~~~

Hoặc dùng environment variable:

~~~bash
INFLUXDB_META_CLUSTER_TRACING=true
~~~

Các log mẫu của tài liệu có những trường như:
- Timestamp.
- Host/IP của caller.
- Username.
- HTTP method.
- URI/endpoint.
- Command/action.
- HTTP status.
- Request ID.
- User-agent.
- Execution time.

Ví dụ đã lược bớt:

~~~text
ts=2026-12-07T08:30:00Z
service=meta-http
host=10.10.2.18
username=admin
method=POST
uri=/user
command=create
status=200
request-id=...
execution-time=85ms
~~~

Trong log thực tế, payload nhạy cảm như password/hash được sanitize hoặc redact. Dù vậy, vẫn cần bảo vệ log vì nó có thể chứa tên user, endpoint, cấu trúc lệnh quản trị và metadata nội bộ.

### 3.4. Phạm vi của cluster-tracing

cluster-tracing là nguồn audit-style evidence cho HTTP request tới **meta nodes**. Nó hữu ích để điều tra:
- Tạo/xóa user.
- Thay đổi quyền qua Meta API.
- Các thao tác quản trị cluster được thực hiện qua meta endpoint.
- Caller, endpoint, status và request ID của hành động.

Nó không tự động trở thành nhật ký đầy đủ cho:
- Mọi query InfluxQL.
- Mọi write từ Telegraf.
- Mọi request data-plane.
- Mọi lần xác thực thất bại trên proxy hoặc hệ thống bên ngoài.
- Mọi hoạt động của identity provider.

Do đó, kết hợp cluster-tracing với HTTP access logs, identity-provider logs và reverse-proxy logs nếu cần audit cả truy cập dữ liệu.

### 3.5. Thu thập log và lưu trữ

Trên hệ thống systemd, log Enterprise v1 thường được gửi vào journald. Ví dụ:

~~~bash
sudo journalctl -u influxdb-meta.service --since "2026-12-07 00:00:00"
~~~

Để theo dõi liên tục:

~~~bash
sudo journalctl -u influxdb-meta.service -f
~~~

Trên hệ thống cũ dùng SysV init, log có thể nằm trong các file dưới /var/log/influxdb. Vị trí cụ thể phụ thuộc cách cài đặt và service manager.

Quy trình production:
1. Bật cluster-tracing trên meta nodes theo chính sách audit.
2. Đảm bảo logging không bị chuyển hướng vào /dev/null.
3. Forward journald/file logs sang SIEM hoặc log archive.
4. Đồng bộ thời gian NTP giữa meta/data nodes, proxy và identity provider.
5. Lưu request ID để đối chiếu sự kiện giữa nhiều node.
6. Thiết lập rotation, retention và quyền đọc log.
7. Kiểm tra định kỳ rằng log thực sự có record sau một thao tác quản trị thử nghiệm.

Nếu bật trace ở mức quá rộng, log volume tăng. Chọn đúng node, khoảng thời gian và retention theo nhu cầu kiểm toán.

### 3.6. LDAP và bảo mật Enterprise v1

Enterprise v1 hỗ trợ cấu hình LDAP authentication. LDAP giúp dùng danh tính tập trung, nhưng audit login và thay đổi nhóm thường phải đối chiếu thêm log của LDAP/Active Directory.

Để kiểm toán đầy đủ:
- Lưu mapping giữa InfluxDB username và danh tính trong directory.
- Ghi lại group/role được đồng bộ hoặc cấp quyền.
- Thu thập log LDAP bind và group membership change.
- Đối chiếu thời điểm cấp/thu hồi quyền với Meta API logs.
- Kiểm thử quyền sau khi user bị disable trong directory.

Không coi LDAP là audit log. LDAP cung cấp authentication/directory integration; log kiểm toán cần được thu thập từ cả directory và InfluxDB.

---

## 4. InfluxDB 3 Enterprise: RBAC đa người dùng từ phiên bản 3.12

### 4.1. Multi-user authentication là opt-in

Từ InfluxDB 3 Enterprise 3.12, multi-user authentication và RBAC được công bố GA nhưng mặc định vẫn tắt. Cần bật rõ bằng tham số server.

Các phương thức được hỗ trợ:
- basic: đăng nhập username/password.
- oauth: xác thực qua OAuth/OIDC identity provider.
- basic,oauth: bật cả hai.

Ví dụ:

~~~bash
influxdb3 serve --user-auth-type basic,oauth
~~~

Nếu chỉ dùng apiv3_ token authentication như workflow cũ, việc bật multi-user auth không tự thay thế hoặc vô hiệu hóa token workflow hiện có.

Với basic sign-in, server cần RSA key pair để ký JWT. Private key phải ở định dạng PKCS#1; tài liệu hướng dẫn tạo key bằng:

~~~bash
openssl genrsa -traditional -out jwt-private-key.pem 2048
~~~

Không dùng key PKCS#8 cho cấu hình basic sign-in được mô tả trong tài liệu này. JWT phát hành cho user có thời hạn một giờ theo tài liệu hiện hành.

### 4.2. Ba role tích hợp sẵn

InfluxDB 3 Enterprise cung cấp ba role:

| Role | Quyền chính | Không được phép |
| --- | --- | --- |
| Admin | Toàn quyền; quản lý user, role và token | Không có giới hạn role thông thường |
| Auditor | Liệt kê/mô tả database; đọc token, user và role | Không query/write dữ liệu; không quản lý user/role |
| Member | Query/write dữ liệu; tạo database; tạo, đọc và xóa database token | Không xóa database; không quản lý user, role hoặc admin token |

Tên Auditor dễ gây hiểu nhầm. Role này đọc được metadata để kiểm toán nhưng không đọc nội dung time-series data. Cả Auditor và Member đều không truy cập một số system endpoints như /health, /metrics, /ping, /ready và không query database _internal theo mô hình RBAC được tài liệu hóa.

Chỉ Admin role hoặc admin token có toàn quyền. Khi thiết kế audit query log hoặc kiểm tra system database, không giả định Auditor có thể truy cập _internal chỉ vì tên role là Auditor.

Khi thiết kế quy trình audit, không cấp Admin chỉ vì người kiểm toán cần xem danh sách user/token. Dùng Auditor nếu quyền đọc metadata là đủ; nếu cần đọc dữ liệu, thiết kế role/token riêng có phạm vi phù hợp.

### 4.3. Custom roles và giới hạn token scope

Trong InfluxDB 3 Enterprise, custom role authoring bị tắt mặc định bằng cấu hình rbac-authoring-disabled. Việc xem role và gán built-in role vẫn có thể thực hiện; tạo/sửa custom roles cần bật khả năng authoring theo tài liệu phiên bản.

Một giới hạn bảo mật cần đưa vào checklist:

**Token scope có thể rộng hơn role scope.** User có quyền tạo token (Admin hoặc Member) có thể tạo database-level token có quyền rộng hơn role của chính user đó. Tài liệu hiện hành nêu rằng giới hạn đối với non-admin chủ yếu ngăn token cấp system-resource permissions.

Vì vậy, audit phải kiểm tra riêng:
- User role.
- Loại token.
- Database scope.
- Read/write permissions của token.
- Token nào được cấp cho ứng dụng/service.
- Chủ sở hữu nghiệp vụ và thời hạn sử dụng.
- Token có còn cần thiết hay không.

Không kết luận token an toàn chỉ vì người tạo token có role Member.

### 4.4. Tách user JWT và apiv3_ token

InfluxDB 3 Enterprise có hai luồng credential khác nhau:

| Credential | Dùng cho | Vòng đời |
| --- | --- | --- |
| User JWT | Đăng nhập multi-user qua basic/OIDC | JWT có hạn; refresh theo luồng auth |
| apiv3_ token | API/CLI và các workflow token hiện hữu | Được quản lý riêng bằng token commands |

Đăng xuất CLI bằng influxdb3 auth logout chỉ xóa credential cục bộ. Nó không thu hồi JWT ở server; JWT đã cấp vẫn có hiệu lực cho đến khi hết hạn, theo tài liệu hiện hành là một giờ.

Khi offboard nhân sự:
1. Thu hồi hoặc xóa quyền user theo quy trình.
2. Thu hồi các token API do user quản lý nếu không còn cần.
3. Xoay token dùng chung nếu không xác định được toàn bộ nơi đã phân phối.
4. Kiểm tra identity-provider session/token nếu dùng OIDC.
5. Không cho rằng logout trên một máy đã thu hồi tất cả credential ở server.

### 4.5. Query gần đây trong system.queries

InfluxDB 3 Core và Enterprise có system table tên system.queries để xem query đã thực thi gần đây.

Ví dụ:

~~~sql
SELECT
  id,
  issue_time,
  query_type,
  query_text,
  phase,
  success,
  running
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20
~~~

Có thể gọi bằng CLI:

~~~bash
influxdb3 query \
  --database telemetry \
  "SELECT id, issue_time, query_type, query_text, phase, success, running FROM system.queries ORDER BY issue_time DESC LIMIT 20"
~~~

Các trường hữu ích:
- id: định danh query.
- issue_time: thời điểm phát sinh.
- query_type: SQL/InfluxQL.
- query_text: nội dung query.
- phase: trạng thái xử lý.
- success/running: trạng thái thực thi.
- duration/compute metrics: thời gian xử lý và thống kê liên quan.

**Giới hạn:** system.queries là trạng thái gần đây/ephemeral trong bộ nhớ, không phải audit log bền vững. Không dùng nó làm bằng chứng duy nhất cho lịch sử truy cập dài hạn hoặc điều tra sự cố sau khi server restart.

### 4.6. Không nhầm các loại log trong InfluxDB 3

| Nguồn | Nội dung | Có phải audit truy cập không? |
| --- | --- | --- |
| system.queries | Query gần đây và trạng thái thực thi | Hữu ích để điều tra query; không phải log bền vững |
| system.processing_engine_logs | Log do Processing Engine triggers tạo | Log plugin, không phải nhật ký user authentication |
| Server stdout/stderr | Log thành phần server, lỗi và hoạt động hệ thống | Operational evidence; cần kiểm tra có ghi principal/action không |
| influxdb3 debug sweep | Audit trail của orphaned-file cleanup | Audit cho tác vụ cleanup, không phải user access audit |

Lệnh influxdb3 debug sweep đọc audit trail mà orphaned file cleanup ghi vào object storage. Đây là bằng chứng về các cleanup pass, không phải lịch sử đăng nhập hoặc token use. Không dùng cùng một từ “audit” để kết luận hai loại log có cùng phạm vi.

---

## 5. InfluxDB 3 Cloud: role và user/invitation records

InfluxDB 3 Cloud là dịch vụ được quản lý, có Admin UI riêng để quản lý người dùng và quyền trên account/instance.

### 5.1. Built-in roles và custom roles

Các role mặc định:

| Role | Khả năng chính |
| --- | --- |
| Admin | Quản lý account và instance; quản lý user, role và token |
| Member | Tạo/query/write/delete database theo quyền; quản lý database/resource tokens |
| Auditor | Xem user, instance, invitation, database schema và token metadata; không query/write dữ liệu hoặc sửa resource |

InfluxDB 3 Cloud hỗ trợ custom roles. Quyền được chia theo:
- Account permissions: user/invitation và các tài nguyên account.
- Instance permissions: database, token và system endpoints của từng instance.
- Database permissions: có thể áp dụng cho mọi database, bao gồm database tạo sau này, hoặc database cụ thể.

Một user có nhiều role nhận tập quyền kết hợp của các role đó. Khi thay đổi role, hãy kiểm tra quyền tổng hợp thay vì chỉ đọc tên role.

### 5.2. Admin UI ghi nhận gì?

Admin UI có thể hiển thị:
- User hiện có và email.
- Role đang được gán.
- Thời điểm user tham gia.
- Invitation recipient.
- Trạng thái Pending/Accepted/Revoked/Expired.
- Thời điểm gửi và hết hạn invitation.

Admin có thể mời user, gán role, thay đổi role sau khi invitation được chấp nhận và thu hồi invitation đang chờ.

Các record invitation hữu ích cho việc chứng minh một lời mời đã được tạo hoặc thu hồi. Tuy nhiên, không nên coi Users/Invitations page là log đầy đủ mọi thay đổi role, mọi lần đăng nhập, mọi query hoặc mọi token request.

### 5.3. Rà soát token và role

Trong InfluxDB 3 Cloud:
- Tokens page trong Admin UI yêu cầu Admin role.
- Member có thể tạo database token bằng CLI hoặc HTTP API nếu role cho phép.
- Auditor có thể xem metadata theo quyền được cấp nhưng không query/write dữ liệu.
- Token scope cần được kiểm tra riêng với role.

Không cấp Admin cho service account chỉ để ứng dụng tạo database token. Cấp quyền ở mức tối thiểu và quản lý token qua pipeline provisioning có kiểm soát.

---

## 6. InfluxDB Cloud Dedicated: query log và invitation history

Cloud Dedicated là dịch vụ được quản lý cho cluster dành riêng cho một tenant. Khả năng kiểm toán đáng chú ý gồm Admin UI user/invitation records và query log khi được bật.

### 6.1. User roles và invitation records

Admin UI hỗ trợ:
- Xem user và invitation.
- Xem email, role, invite ID và thời điểm mời.
- Mời user với role Admin, Member hoặc Auditor.
- Thu hồi invitation chưa được chấp nhận.
- Xem trạng thái invitation và các thay đổi trạng thái.

Ba role có phạm vi khác nhau:

| Role | Quyền trong Cloud Dedicated |
| --- | --- |
| Admin | Đọc/ghi toàn bộ cluster resources; tạo/xóa database, table, token; mời/thu hồi user invitation và quản trị cluster |
| Member | Đọc database và một số cluster resources; tạo database token; không tạo/xóa database và không quản lý user |
| Auditor | Read-only trên cluster resources; xem database, table, cấu hình và invitation; không sửa resource hoặc tạo token |

Tài liệu hiện hành nêu:
- Role được gán lúc gửi invitation.
- Thay đổi role sau khi invitation đã được chấp nhận hiện cần liên hệ InfluxData Support.
- Invitation records vẫn còn sau khi user bị xóa; dùng influxctl users list để xác nhận danh sách user hiện tại.

Điều này rất hữu ích cho kiểm toán vòng đời invitation, nhưng không thay thế audit log về mọi hoạt động của user.

### 6.2. Query logging tắt mặc định

Query log trên Cloud Dedicated:
- Ghi các query chạy trên cluster.
- Tắt mặc định vì tạo thêm ingest/storage overhead.
- Được thiết kế chủ yếu cho troubleshooting, không phải continuous monitoring.
- Cần liên hệ InfluxData Support để bật.
- Khi bật, admin user có thể xem Query History trong Admin UI mà không cần database token.

Trong Query History có thể:
- Tìm theo Database Token ID.
- Lọc theo success/failure.
- Lọc database.
- Lọc query type như SQL/InfluxQL.
- Lọc source như User Queries hoặc UI.
- Lọc time range.
- Xem query text, status, duration và timestamp.

Đây là nguồn bằng chứng tốt để điều tra query được thực thi bằng token nào. Nó không ghi toàn bộ write request hoặc mọi thao tác quản trị tài khoản.

### 6.3. Truy vấn _internal.query_log

Khi query logging được bật, dữ liệu được lưu trong database _internal, table query_log. Cần database token có quyền đọc _internal để truy vấn bằng influxctl.

Ví dụ:

~~~bash
influxctl query \
  --token "$INTERNAL_READ_TOKEN" \
  --database _internal \
  --language sql \
  "SELECT time, auth_id, namespace_name, query_type, query_text, success, end_to_end_duration_ns FROM query_log ORDER BY time DESC LIMIT 100"
~~~

Các trường quan trọng:

| Cột | Ý nghĩa |
| --- | --- |
| time | Thời điểm ghi query log |
| auth_id | Database token ID dùng để xác thực query |
| namespace_name | Database nơi query chạy |
| query_type | SQL hoặc InfluxQL |
| query_text | Câu query thực tế |
| success | Query thành công hay thất bại, lưu dưới dạng string |
| phase | Giai đoạn thực thi |
| end_to_end_duration_ns | Tổng thời gian end-to-end |
| trace_id | Trace ID để đối chiếu log/trace |

Ví dụ điều tra query từ một token:

~~~sql
SELECT
  time,
  auth_id,
  namespace_name,
  query_type,
  query_text,
  success,
  trace_id
FROM query_log
WHERE auth_id = 'token-id-xxxx'
ORDER BY time DESC
LIMIT 100
~~~

Các giá trị success/running trong query_log được tài liệu hóa là string 'true'/'false'. Dùng so sánh string khi lọc.

### 6.4. Bảo vệ query log

Query text có thể chứa:
- Tên database/table.
- Bộ lọc chứa dữ liệu nhạy cảm.
- Literal trong câu SQL.
- Metadata về hoạt động của người dùng.

Do đó:
- Hạn chế ai được đọc _internal.
- Không cấp token đọc _internal cho ứng dụng thông thường.
- Không xuất query text vào dashboard công khai.
- Chuyển log sang hệ thống lưu trữ kiểm toán có kiểm soát.
- Đặt retention và access policy phù hợp.
- Khi gửi log cho bên thứ ba, loại bỏ token ID hoặc query literal nếu không cần thiết.

---

## 7. InfluxDB Cloud TSM: phân biệt bảo mật nhà cung cấp với audit của khách hàng

InfluxDB Cloud TSM là thế hệ Cloud dựa trên TSM, cần phân biệt với InfluxDB 3 Cloud và Cloud Dedicated.

Tài liệu Cloud TSM mô tả:
- Xác thực người dùng thông qua Auth0.
- Hỗ trợ social sign-on.
- API token thuộc organization và được gán permission khi tạo.
- RBAC ở tài liệu này mô tả Owner role với toàn quyền trên organization.
- SSO và MFA có thể được cung cấp qua Enterprise SSO cho khách hàng có annual commercial contract.
- InfluxData công bố hoạt động truy cập nội bộ Cloud được log và audit thường xuyên.
- Khách hàng có thể yêu cầu SOC 2 Type II report và thông tin ISO 27001 từ InfluxData.

Các điểm này cần diễn giải chính xác:

1. Log truy cập nội bộ của InfluxData là kiểm soát phía nhà cung cấp, không đồng nghĩa khách hàng có API để tải audit event cho từng user của organization.
2. SOC 2 report là bằng chứng về chương trình kiểm soát của nhà cung cấp, không phải lịch sử truy cập của tenant.
3. RBAC Owner-only trong tài liệu Cloud TSM không giống hệ Admin/Member/Auditor của InfluxDB 3 Cloud.
4. API token vẫn cần được quản lý theo least privilege, rotation và revoke.

Với Cloud TSM, hãy duy trì token inventory và user list bên ngoài, lưu change request/approval, và liên hệ Support/Sales khi cần bằng chứng tuân thủ hoặc thông tin audit phía dịch vụ.

---

## 8. Lập quy trình kiểm toán định kỳ

Một quy trình kiểm toán nên tạo được bằng chứng có thể đối chiếu giữa danh tính, quyền, token và hoạt động.

### 8.1. Lập inventory

Duy trì bảng kiểm toán:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| principal | user/email/service account | Danh tính người hoặc ứng dụng |
| principal_type | human/service | Phân biệt người với máy |
| product/version | Enterprise 3.12 / Cloud Dedicated | Xác định đúng khả năng audit |
| role | Admin/Member/Auditor/custom | Quyền quản trị |
| token_id | token identifier | Đối chiếu query/write activity |
| token_scope | database, read/write, resource | Kiểm tra phạm vi quyền thực tế |
| owner | team hoặc người chịu trách nhiệm | Có người chịu trách nhiệm cho credential |
| created_at | timestamp | Vòng đời credential |
| expires_at | timestamp nếu có | Theo dõi hết hạn |
| last_reviewed | timestamp | Chứng minh đã rà soát |
| approval_ref | ticket/change ID | Liên kết với phê duyệt |

Không lưu raw token hoặc secret trong inventory. Chỉ lưu token ID, metadata và nơi quản lý secret.

### 8.2. Rà soát user và role

Mỗi chu kỳ audit:
1. Lấy danh sách user hiện tại từ Admin UI/CLI/API phù hợp.
2. So sánh với danh sách nhân sự và service owner.
3. Xác nhận user còn thuộc team và còn cần quyền.
4. Rà soát role Admin và custom roles.
5. Kiểm tra user có nhiều role dẫn tới quyền hợp nhất quá rộng không.
6. Kiểm tra user đã nghỉ/chuyển nhóm có bị xóa hoặc thu hồi quyền chưa.
7. Lưu thời điểm, người thực hiện và ticket phê duyệt.

Ưu tiên review các quyền:
- Admin hoặc operator.
- Quyền tạo/xóa database.
- Quyền tạo/xóa token.
- Quyền đọc _internal hoặc query logs.
- Quyền thay đổi role/user.
- Token dùng trong production pipeline.

### 8.3. Rà soát token

Mỗi token cần có:
- Owner rõ ràng.
- Mục đích sử dụng.
- Database scope cụ thể.
- Read/write permission cần thiết.
- Nơi lưu secret.
- Quy trình rotation.
- Quy trình revoke khi owner thay đổi.

Các bước:
1. Liệt kê token ID và permission scope.
2. Map token ID với service/account owner.
3. Kiểm tra token không còn dùng.
4. Thu hồi token dư thừa.
5. Tạo token mới với scope tối thiểu khi cần.
6. Cập nhật secret manager và pipeline.
7. Kiểm tra service hoạt động bằng token mới.
8. Lưu record rotate/revoke và approval.

Không coi token của Member mặc nhiên bị giới hạn bằng role của Member trong InfluxDB 3 Enterprise; cần kiểm tra token scope thực tế.

### 8.4. Lưu bằng chứng tập trung

Đưa các nguồn log phù hợp vào SIEM hoặc log archive:
- Enterprise v1 meta node logs có cluster-tracing.
- HTTP access logs/reverse proxy logs.
- Identity provider logs cho LDAP/OIDC/SSO.
- Query log của Cloud Dedicated nếu được bật.
- User/invitation snapshots của Cloud.
- Change tickets và token inventory.

Mỗi event nên có thể đối chiếu:
- timestamp UTC.
- principal hoặc token ID.
- source IP/host nếu có.
- endpoint/action/query type.
- target database/resource.
- result/status.
- request ID/trace ID.
- approval/change ID nếu là thao tác quản trị.

Không giả định InfluxDB sẽ tự cung cấp đủ mọi trường. Nếu một trường không có trong log, ghi rõ nguồn bù như API gateway, identity provider hoặc ticket system.

### 8.5. Bảo vệ log kiểm toán

Log audit có thể chứa thông tin nhạy cảm. Áp dụng:
- TLS khi truyền log.
- Encryption at rest trong log archive.
- RBAC riêng cho SIEM.
- Immutable/WORM storage nếu yêu cầu tuân thủ.
- Retention theo chính sách pháp lý và nội bộ.
- NTP đồng bộ.
- Rotation và cảnh báo khi log pipeline ngừng hoạt động.
- Redaction token, password, private key và query literal nhạy cảm.

Không lưu raw credential trong log hoặc ticket. Với query log, hạn chế quyền đọc query_text và query_params.

---

## 9. Điều tra sự cố truy cập

### 9.1. Token bị lộ

Quy trình:
1. Xác định token ID và service owner.
2. Thu hồi token hoặc disable credential theo tính năng của sản phẩm.
3. Tạo token thay thế với scope tối thiểu.
4. Cập nhật secret manager và service.
5. Đối chiếu query log hoặc access logs từ thời điểm nghi ngờ.
6. Kiểm tra database, query type, source IP, status và trace/request ID nếu có.
7. Lưu evidence trước khi log hết retention.
8. Đánh giá có cần rotate thêm credential liên quan hay không.

Cloud Dedicated query_log có auth_id để đối chiếu token ID. Nếu sản phẩm không cung cấp query audit log, dùng gateway/identity-provider logs và token inventory để khoanh vùng.

### 9.2. User rời tổ chức

- Thu hồi user hoặc role theo Admin UI/CLI/Support workflow.
- Xóa/revoke token do user quản lý nếu không còn owner khác.
- Chuyển ownership cho service account hoặc team mới.
- Kiểm tra token đã được dùng ở ứng dụng, Telegraf, dashboard và job.
- Xác nhận SSO/LDAP session và group membership bị thu hồi.
- Lưu thời điểm offboard và approval.

Với InfluxDB 3 Enterprise, logout cục bộ không thu hồi JWT ở server ngay lập tức; JWT còn hiệu lực đến khi hết hạn theo tài liệu. Với apiv3_ token, quản lý và revoke riêng.

### 9.3. Phát hiện hành động quản trị bất thường

Dấu hiệu cần điều tra:
- Tạo admin user ngoài change window.
- Thay đổi role của nhiều user.
- Tạo token scope rộng bất thường.
- Request Meta API từ IP/host lạ.
- Nhiều request 401/403.
- Query thất bại hoặc query text bất thường từ token không quen.
- Invitation gửi tới email ngoài domain được phép.
- Query log hoặc audit pipeline đột ngột ngừng ghi.

Kết hợp request ID, timestamp và token ID để nối sự kiện giữa InfluxDB, proxy, identity provider và SIEM.

---

## 10. Ví dụ thực hành kiểm toán theo sản phẩm

### 10.1. Enterprise v1: xác nhận Meta API audit log

Bật cấu hình:

~~~toml
[meta]
  cluster-tracing = true
~~~

Restart/reload theo quy trình của phiên bản và triển khai. Thực hiện một thao tác quản trị được phê duyệt trong môi trường test, ví dụ tạo user thử nghiệm. Kiểm tra log meta node để xác nhận:
- Có timestamp.
- Có host/IP caller.
- Có username.
- Có endpoint/action.
- Có status HTTP.
- Có request ID.
- Password/hash không bị ghi rõ.

Sau đó forward log vào SIEM và xác nhận có thể tìm kiếm bằng username, endpoint hoặc request ID.

### 10.2. Enterprise v1: kiểm tra FGA

Tạo một user chỉ có quyền đọc measurement được chỉ định. Kiểm thử:
- Query được measurement được cấp.
- Query measurement bị cấm phải thất bại.
- Write bị cấm phải thất bại.
- Kiểm tra riêng Flux; nếu Flux vẫn được bật, không được giả định FGA đã chặn các thao tác qua Flux.

Lưu kết quả test như evidence của permission review.

### 10.3. Enterprise 3.12: kiểm tra user và token

Bật multi-user authentication theo phương thức phù hợp:

~~~bash
influxdb3 serve --user-auth-type basic,oauth
~~~

Tạo user với role phù hợp và kiểm tra:
- Auditor xem được metadata cần cho audit nhưng không query/write data.
- Member query/write theo quyền, nhưng không quản lý user/role.
- Admin thực hiện thao tác quản trị.
- Database token được tạo bởi Member có scope được rà soát độc lập với role.
- apiv3_ token cũ được inventory và revoke riêng khi không còn cần.

Không bật custom role authoring nếu chưa có quy trình review permission matrix.

### 10.4. Enterprise 3: xem query gần đây

~~~bash
influxdb3 query \
  --database telemetry \
  "SELECT id, issue_time, query_type, query_text, phase, success, running FROM system.queries ORDER BY issue_time DESC LIMIT 20"
~~~

Dùng kết quả để điều tra query gần đây. Sau khi xác minh, ghi rõ giới hạn thời gian của dữ liệu này; không dùng nó làm bằng chứng lịch sử lâu dài nếu không có log archive bổ sung.

### 10.5. Cloud Dedicated: điều tra query bằng token ID

Yêu cầu Support bật query logging. Sau khi được bật, tạo database token chỉ có quyền đọc _internal cho nhóm audit phù hợp.

~~~bash
influxctl query \
  --token "$INTERNAL_READ_TOKEN" \
  --database _internal \
  --language sql \
  "SELECT time, auth_id, namespace_name, query_type, query_text, success, trace_id FROM query_log ORDER BY time DESC LIMIT 100"
~~~

Lọc theo token:

~~~sql
SELECT
  time,
  auth_id,
  namespace_name,
  query_text,
  success
FROM query_log
WHERE auth_id = 'token-id-xxxx'
ORDER BY time DESC
LIMIT 100
~~~

Đối chiếu auth_id với token inventory để tìm service owner. Không nhầm token ID với raw token secret.

---

## 11. Các lỗi kiểm toán thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không thấy request quản trị trong Enterprise v1 logs | cluster-tracing chưa bật hoặc log meta node không được thu thập | Kiểm tra [meta], environment variable và journald/log forwarder |
| FGA có vẻ không chặn query | Flux vẫn bật và FGA không áp dụng cho Flux | Tắt Flux theo khuyến nghị hoặc dùng lớp kiểm soát khác |
| InfluxDB 3 Auditor không query được dữ liệu | Đây là hành vi theo role; Auditor chỉ đọc metadata | Dùng quyền query riêng được phê duyệt nếu cần đọc dữ liệu |
| Token Member có quyền rộng bất ngờ | Token scope có thể vượt role scope trong Enterprise 3 | Inventory và review permission của từng token |
| Không thấy lịch sử query trong Enterprise 3 | Đang xem system.queries, đây là trạng thái gần đây/ephemeral | Thu thập log ngoài hoặc dùng dịch vụ có query log bền vững |
| Cloud Dedicated không có Query History | Query logging tắt mặc định | Liên hệ Support để bật và đánh giá overhead |
| Cloud TSM không có audit export | Tài liệu mô tả log nội bộ phía nhà cung cấp, không phải API export cho tenant | Dùng token inventory, change record và hỏi Support về compliance evidence |
| User đã logout nhưng JWT vẫn hoạt động | Logout chỉ xóa credential cục bộ | Thu hồi user/token theo server-side workflow hoặc chờ JWT hết hạn |
| Invitation history còn sau khi xóa user | Invitation records được giữ lại | Dùng danh sách user hiện tại để xác nhận access đã bị thu hồi |
| Log không đối chiếu được giữa node | Clock lệch hoặc thiếu request/trace ID | Đồng bộ NTP và forward structured logs |
| Query log làm lộ thông tin | query_text/query_params có thể chứa literal nhạy cảm | Hạn chế quyền đọc, redaction và retention phù hợp |

---

## 12. Checklist kiểm toán định kỳ

### Identity và authentication

- [ ] Đã xác nhận đúng sản phẩm và version: Enterprise v1, Cloud TSM, Enterprise 3, Cloud 3 hoặc Cloud Dedicated.
- [ ] Authentication đã bật và được kiểm thử.
- [ ] Không dùng shared admin account nếu có thể dùng named user.
- [ ] LDAP/OIDC/SSO được đối chiếu với identity provider.
- [ ] Offboarding thu hồi cả user, session và token phù hợp.

### Authorization và token

- [ ] User có owner và mục đích rõ ràng.
- [ ] Role theo least privilege.
- [ ] Custom roles có permission review.
- [ ] Database token có scope cụ thể.
- [ ] Token được map tới service owner.
- [ ] Token không còn dùng đã được revoke.
- [ ] Token rotation có change record.
- [ ] Với Enterprise 3, token scope được review riêng với user role.
- [ ] Với Enterprise v1 FGA, đã kiểm tra giới hạn Flux.

### Audit evidence

- [ ] Enterprise v1 cluster-tracing đã bật nếu cần audit Meta API.
- [ ] Meta node logs được forward và giữ đúng retention.
- [ ] HTTP access logs/proxy logs được thu thập nếu cần audit data-plane.
- [ ] Enterprise 3 system.queries không bị hiểu nhầm là durable audit log.
- [ ] Cloud Dedicated query log được bật nếu yêu cầu và đã đánh giá overhead.
- [ ] Query log _internal chỉ cấp cho nhóm cần thiết.
- [ ] Cloud user/invitation records được snapshot định kỳ.
- [ ] Cloud TSM compliance report được phân biệt với customer access log.
- [ ] Log archive có NTP, access control, rotation và integrity protection.

### Kiểm thử và phản ứng sự cố

- [ ] Có test user không quyền và user có quyền.
- [ ] Có test token read/write scope.
- [ ] Có test revoke/rotation.
- [ ] Có test truy vấn audit log và đối chiếu token ID.
- [ ] Có cảnh báo khi log pipeline ngừng hoạt động.
- [ ] Có quy trình bảo toàn evidence trước khi log hết retention.
- [ ] Có người chịu trách nhiệm và ticket cho mỗi lần review.

**Ghi nhớ:** Tính năng bảo mật Enterprise/Cloud không đồng nghĩa với audit trail đầy đủ. Enterprise v1 có audit-style log cho Meta API; Enterprise 3.12 có RBAC đa người dùng nhưng system.queries vẫn chỉ là dữ liệu truy vấn gần đây trong bộ nhớ; Cloud Dedicated có query_log tùy chọn và invitation history; Cloud TSM công bố các kiểm soát nội bộ và báo cáo tuân thủ của nhà cung cấp. Muốn kiểm toán đáng tin cậy, hãy kết hợp user/role/token inventory, log đúng phạm vi, identity-provider evidence và SIEM lưu trữ bền vững.

## Tài liệu tham khảo chính thức

1. [InfluxDB Enterprise v1 — Configure meta nodes](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/config-meta-nodes/) — cluster-tracing, default false, Meta API request logging và environment variable.
2. [InfluxDB Enterprise v1 — Release notes](https://docs.influxdata.com/enterprise_influxdb/v1/about-the-project/release-notes/) — audit trail của Meta API khi bật cluster-tracing.
3. [InfluxDB Enterprise v1 — Configure authentication](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/security/authentication/) — bật authentication và JWT.
4. [InfluxDB Enterprise v1 — Fine-grained authorization](https://docs.influxdata.com/enterprise_influxdb/v1/administration/manage/users-and-permissions/fine-grained-authorization/) — FGA theo database/measurement/series và giới hạn với Flux.
5. [InfluxDB Enterprise v1 — Log and trace operations](https://docs.influxdata.com/enterprise_influxdb/v1/administration/monitor/logs/) — vị trí log, journald, HTTP access logging và structured logging.
6. [InfluxDB Cloud (TSM) — Security](https://docs.influxdata.com/influxdb/cloud/reference/internals/security/) — Auth0, Owner role, SSO/MFA theo hợp đồng và SOC 2.
7. [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/) — multi-user auth, OAuth/OIDC, JWT và version 3.12.
8. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/) — Admin/Auditor/Member, custom roles và token scope limitation.
9. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — system.queries, trigger logs và system tables.
10. [InfluxDB 3 Enterprise — Debug sweep](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/debug/sweep/) — audit trail cho orphaned file cleanup, không phải user access audit.
11. [InfluxDB 3 Cloud — Manage users](https://docs.influxdata.com/influxdb3/cloud/admin/users/) — Admin/Member/Auditor, custom roles và invitation management.
12. [InfluxDB 3 Cloud — Understand roles](https://docs.influxdata.com/influxdb3/cloud/admin/users/roles/) — account/instance permissions và quyền hợp nhất khi user có nhiều role.
13. [InfluxDB Cloud Dedicated — Manage users](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/users/admin-ui/) — role, invitation ID, timestamps và lịch sử invitation.
14. [InfluxDB Cloud Dedicated — View the query log](https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/query-log/) — query_log, auth_id, query text và điều kiện bật logging.
