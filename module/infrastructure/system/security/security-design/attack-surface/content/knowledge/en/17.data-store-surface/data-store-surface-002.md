# Database credential: bề mặt tấn công của thông tin xác thực cơ sở dữ liệu

**Database credential** là thông tin hoặc bằng chứng danh tính mà một người dùng, ứng dụng hay workload cung cấp để xác thực khi kết nối đến cơ sở dữ liệu. Credential có thể là mật khẩu, username/password trong connection string, certificate, client key, token ngắn hạn, cloud IAM identity hoặc thông tin workload identity được ánh xạ sang database principal.

Credential cơ sở dữ liệu thường có giá trị cao vì nó mở đường đến dữ liệu nghiệp vụ, thông tin cá nhân, giao dịch, cấu hình và đôi khi cả dữ liệu xác thực khác. Một credential của ứng dụng có thể được dùng trong hàng nghìn request và tồn tại lâu hơn vòng đời của một container. Nếu credential bị lộ qua source code, image, CI/CD, log, backup hoặc máy phát triển, attacker có thể truy cập database từ một đường mạng khác, trích xuất dữ liệu, sửa bản ghi hoặc tạo persistence bằng tài khoản mới.

Trong quản lý data-store attack surface, cần kiểm kê **ai hoặc workload nào kết nối đến database**, credential được cấp ở đâu, lưu và phân phối như thế nào, database principal có quyền gì, kết nối đi qua mạng nào, credential được xoay vòng/thu hồi ra sao và những bản sao nào có thể chứa secret. Mục tiêu là để mỗi workload có danh tính riêng, quyền tối thiểu, credential có vòng đời rõ ràng và khả năng phát hiện/ứng phó khi thông tin xác thực bị lộ.

## Database credential bao gồm những gì?

Credential là phần dùng để chứng minh danh tính khi kết nối. Nó khác với authorization policy, dù hai phần phối hợp để quyết định truy cập.

| Loại credential | Ví dụ | Điểm cần kiểm soát |
|---|---|---|
| Password-based | Username và password của database role | Độ mạnh, lưu trữ, phân phối, rotation và reuse |
| Connection string | Chuỗi gồm host, database, username, password và tham số TLS | Không log nguyên chuỗi; che secret và giới hạn quyền truy cập cấu hình |
| Client certificate | Certificate và private key dùng cho mutual TLS hoặc client authentication | CA tin cậy, private key, expiry, rotation và revocation |
| Short-lived access token | Token được cấp bởi cloud IAM hoặc identity provider | Issuer, audience, scope, expiry và khả năng refresh/thu hồi |
| Workload identity | Service account, cloud role hoặc danh tính workload | Trust relationship, quyền đổi token và ánh xạ sang DB principal |
| Kerberos / integrated authentication | Ticket hoặc danh tính hệ thống | Realm, delegation, ticket lifetime và quyền của service account |
| SSH tunnel / proxy credential | Credential để vào bastion hoặc database proxy | Phân tách quyền tunnel với quyền DB; audit và giới hạn đích |

Một số hệ thống kết hợp nhiều lớp. Ví dụ, workload dùng cloud identity để lấy token ngắn hạn, kết nối qua private endpoint và xác thực với database bằng token đó. Một hệ thống khác dùng mTLS đến proxy, sau đó proxy ánh xạ workload identity sang database role. Cần ghi nhận từng lớp, không gom tất cả thành một trường “password”.

### Credential, principal và permission

- **Credential:** bằng chứng được gửi hoặc trình bày để xác thực.
- **Principal:** danh tính mà hệ thống xác định sau khi xác thực, ví dụ DB role, user, service account hoặc workload identity.
- **Permission:** hành động principal được phép thực hiện, như connect, select, insert, update, execute hoặc quản trị.
- **Secret store:** hệ thống lưu và phân phối credential hoặc secret có kiểm soát.
- **Rotation:** thay credential bằng giá trị hoặc khóa mới theo quy trình có kiểm soát.
- **Revocation:** vô hiệu hóa credential hoặc quyền để ngăn sử dụng tiếp.

Credential hợp lệ không đồng nghĩa principal được phép đọc mọi bảng. Ngược lại, policy quyền hẹp không giúp ích nếu credential bị chia sẻ và attacker có thể giả danh workload. Cần quản lý xác thực và phân quyền như hai lớp riêng.

## Database credential nằm ở đâu trong kiến trúc?

Một ứng dụng có thể có nhiều đường kết nối đến cùng một database: API runtime, worker, migration job, reporting service, backup agent, monitoring tool, data pipeline và nhân viên vận hành. Mỗi đường cần principal và quyền phù hợp.

~~~mermaid
flowchart LR
    DEV[Developer / operator] -->|Approved access| IDP[Identity provider]
    CI[CI/CD pipeline] -->|Deploy identity| SECRET[Secret manager / workload identity]
    API[Application API] -->|Workload identity| SECRET
    WORKER[Background worker] -->|Separate identity| SECRET
    MIGRATION[Migration job] -->|Migration credential| SECRET
    SECRET -->|Short-lived token / secret| CONNECT[DB client / connection pool]
    CONNECT -->|TLS / private route| DB[Database endpoint]
    DB --> ROLE[Database principal and grants]
    ROLE --> DATA[(Schemas / tables / records)]
    AUDIT[Identity, cloud and DB audit] -. observe .-> SECRET
    AUDIT -. observe .-> DB
~~~

Sơ đồ là mô hình khái quát. Có thể không cần secret manager nếu nền tảng cấp credential ngắn hạn trực tiếp cho workload; cũng có thể có proxy hoặc database gateway ở giữa. Khi lập bản đồ, cần xác định nơi credential được tạo, nơi được trao đổi, nơi xuất hiện dưới dạng plaintext trong bộ nhớ và nơi database thực sự xác minh principal.

## Các loại principal và đường truy cập cần kiểm kê

Không nên dùng một tài khoản DB chung cho mọi thành phần. Các principal thường gặp:

| Principal / consumer | Mục đích | Quyền nên xem xét |
|---|---|---|
| Application runtime | Xử lý request nghiệp vụ | Chỉ thao tác trên schema/table/row cần thiết |
| Background worker | Xử lý job bất đồng bộ | Chỉ quyền cần cho loại job được giao |
| Migration role | Thay đổi schema và migration | Quyền DDL riêng, chỉ dùng trong pipeline hoặc cửa sổ triển khai |
| Read-only/reporting | Truy vấn báo cáo | SELECT trên view/schema được phép; giới hạn export |
| Backup service | Sao lưu và khôi phục | Quyền backup/restore theo nền tảng; bảo vệ bản sao |
| Monitoring agent | Thu thập health/metrics | Chỉ quyền đọc metadata và thống kê cần thiết |
| Replication user | Đồng bộ dữ liệu hoặc replica | Quyền replication riêng, giới hạn source và mục đích |
| DBA/operator | Quản trị database | Danh tính cá nhân, MFA, quyền tạm thời và audit |
| Data pipeline / ETL | Import, export hoặc transform | Quyền theo dataset, job và thời hạn |
| Third-party integration | Kết nối từ đối tác | Principal riêng, scope hẹp, rotation và kiểm soát nguồn |

Một số công cụ cần quyền cao để bootstrap hoặc bảo trì. Những quyền đó nên được cấp cho principal riêng, chỉ sử dụng trong thời gian cần thiết và có audit. Không nên để ứng dụng runtime kế thừa quyền DBA hoặc quyền tạo user/role chỉ vì migration từng chạy bằng cùng connection string.

## Nguồn hình thành credential và nơi có thể bị lộ

Credential có thể xuất hiện ở nhiều giai đoạn: thiết kế, build, deploy, runtime, vận hành, backup và điều tra sự cố.

| Vị trí | Cách credential có thể xuất hiện | Kiểm soát |
|---|---|---|
| Source code | Password hoặc connection string được hardcode | Secret scanning, review và thu hồi credential đã commit |
| Git history | Secret đã xóa khỏi file nhưng còn trong commit cũ | Rotate ngay; xử lý lịch sử theo quy trình và kiểm tra fork/cache |
| CI/CD variable | Pipeline variable hoặc build log chứa secret | Protected variable, masking, scope theo environment và short-lived identity |
| Container image | Secret được copy vào layer, config hoặc build argument | Multi-stage build, không đưa secret vào image/layer và scan artifact |
| Deployment manifest | Secret viết trực tiếp trong YAML hoặc Helm values | Secret reference, external secret integration và RBAC |
| Kubernetes Secret | Dữ liệu base64 trong object hoặc manifest | Encryption at rest, RBAC tối thiểu, secret store và audit |
| Environment variable | Secret nằm trong process environment | Hạn chế process inspection, crash dump, debug endpoint và log |
| Mounted file | Credential trong file được mount vào container | Permission, read-only mount, lifecycle và giới hạn container có thể đọc |
| Application config | Connection string trong config file hoặc template | Secret reference, file permission và không ghi vào diagnostic output |
| Application log | Driver hoặc exception in connection string | Redaction, log review và không log secret |
| APM / trace | Span attribute hoặc error context chứa DB URL | Scrub dữ liệu, allowlist field và kiểm tra agent config |
| Crash dump / heap dump | Secret trong memory snapshot | Hạn chế dump, mã hóa, quyền truy cập và retention |
| Backup / snapshot | Secret trong config, database dump hoặc image | Encryption, access policy, retention và disposal |
| Developer workstation | File .env, shell history, IDE, local DB client | Device security, secret manager và credential cá nhân |
| Ticket / chat / documentation | Secret được dán để debug | Không chia sẻ secret; dùng reference và thu hồi khi lộ |
| Third-party tool | Plugin, migration tool hoặc monitoring agent lưu credential | Vendor review, scope riêng, rotation và audit |

Việc xóa secret khỏi file hiện tại không làm credential cũ hết hiệu lực. Nếu credential từng được commit, in log hoặc đưa vào image, cần đánh giá nơi nó đã lan tới và rotate/revoke theo mức độ ảnh hưởng.

## Static credential và short-lived credential

### Static credential

Static credential thường là password hoặc key tồn tại cho đến khi được thay đổi thủ công hoặc theo lịch. Ưu điểm là dễ tích hợp với nhiều database và driver; nhược điểm là dễ bị sao chép, tồn tại lâu và khó xác định nơi còn đang sử dụng.

Rủi ro tăng khi:

- Một password được dùng bởi nhiều service hoặc nhiều môi trường.
- Credential không có owner hoặc ngày hết hạn.
- Secret nằm trong image, repository hoặc máy phát triển.
- Không có audit để xác định ai đã sử dụng.
- Rotation yêu cầu thay đổi thủ công trên nhiều deployment.
- Credential có quyền rộng và không bị giới hạn theo mạng.

Nếu phải dùng password dài hạn, cấp riêng cho từng workload, lưu trong secret manager, giới hạn quyền DB, bảo vệ đường truyền và đặt lịch rotation có kiểm thử.

### Short-lived credential và workload identity

Credential ngắn hạn được cấp theo danh tính workload và hết hạn sau một khoảng thời gian. Nó giúp giảm thời gian hữu dụng của secret bị lộ và có thể tránh lưu password dài hạn trong ứng dụng.

Ví dụ cơ chế:

- Cloud workload identity được đổi lấy token có audience phù hợp với database.
- Database IAM authentication phát hành token kết nối có thời hạn ngắn.
- Certificate client được cấp tự động và rotate theo vòng đời workload.
- Identity-aware proxy xác minh workload rồi cấp quyền kết nối.

Short-lived không tự động an toàn. Cần bảo vệ quyền cấp token, trust relationship, audience, private key và metadata endpoint. Nếu workload bị xâm phạm, attacker có thể sử dụng token hiện tại hoặc yêu cầu token mới trong phạm vi quyền của workload. Cần giảm quyền của identity nguồn và có khả năng thu hồi hoặc chặn cấp mới.

## Secret manager và phân phối credential

Secret manager hoặc cloud key management ecosystem giúp lưu secret có kiểm soát, audit việc đọc và hỗ trợ rotation. Khi thiết kế, cần trả lời:

- Ai có quyền tạo, cập nhật, đọc, xóa và khôi phục secret?
- Workload xác thực với secret manager bằng danh tính nào?
- Secret có được tách theo ứng dụng, môi trường, account và database không?
- Secret có thể được đọc bởi mọi pod trong namespace hay chỉ workload cụ thể?
- Có version, rotation state, expiry và owner không?
- Ứng dụng nhận secret qua API, sidecar, agent hay file mount?
- Secret được cache bao lâu và khi rotate thì consumer cập nhật ra sao?
- Audit log có ghi principal, secret version và kết quả truy cập không?

### Phân tách quyền secret store và database

Quyền đọc secret manager không nên tự động cấp quyền quản trị database. Một workload chỉ cần đọc secret của chính nó; một operator có thể quản lý metadata nhưng không cần đọc plaintext; một key administrator có thể quản lý encryption key nhưng không cần quyền query dữ liệu. Tách nhiệm vụ giúp giảm nguy cơ một tài khoản bị xâm phạm có thể vừa lấy credential vừa xóa dấu vết.

### Environment variable và mounted file

Environment variable là cách phổ biến để truyền cấu hình, nhưng secret trong environment có thể xuất hiện trong process inspection, crash dump, debug output hoặc child process tùy hệ điều hành và quyền. Mounted file có thể giảm một số rủi ro nhưng vẫn cần permission, read-only mount và kiểm soát container/process có thể đọc.

Không có một cơ chế phân phối phù hợp mọi nền tảng. Ưu tiên workload identity hoặc secret manager integration có rotation; nếu dùng file mount, giới hạn quyền và theo dõi cập nhật; nếu dùng environment variable, tránh log environment và giảm quyền truy cập process.

### Kubernetes Secret

Kubernetes Secret được biểu diễn trong API dưới dạng dữ liệu mã hóa base64 khi hiển thị/serialize theo định dạng thông thường; base64 không phải encryption. Cần:

- Bật encryption at rest cho dữ liệu Secret trong etcd theo cấu hình cluster.
- Hạn chế RBAC để chỉ service account cần thiết được get/list/watch Secret cụ thể.
- Tránh cấp quyền list/watch toàn bộ Secret trong namespace nếu không cần.
- Không commit Secret plaintext hoặc base64 vào Git.
- Dùng external secret manager hoặc CSI integration nếu phù hợp.
- Giới hạn pod có thể mount từng Secret và tránh mount rộng vào mọi container.
- Bảo vệ etcd backup, API audit và control plane.
- Theo dõi thay đổi Secret, service account và role binding.

Kubernetes Secret vẫn cần được xem là secret cần bảo vệ. Quyền tạo pod trong namespace có thể gián tiếp cho phép mount Secret mà pod creator được quyền tham chiếu, tùy RBAC/admission và policy. Cần đánh giá quyền tạo/sửa workload cùng quyền đọc Secret.

## Database authentication và TLS

Credential không nên được gửi qua kết nối không được bảo vệ. Với database qua mạng, cần xác minh:

- TLS được yêu cầu cho client connection khi dữ liệu hoặc credential đi qua network.
- Client xác minh certificate chain và hostname/server identity.
- Không tắt certificate verification để khắc phục lỗi tạm thời.
- CA bundle được phân phối và rotate có kiểm soát.
- mTLS/client certificate được ánh xạ đúng principal nếu database hỗ trợ.
- Proxy hoặc pooler không làm mất thông tin identity cần cho audit.
- TLS termination point và các hop phía sau được ghi rõ.

Chỉ bật tùy chọn “SSL” chưa chắc đủ nếu client không xác minh server certificate. Một kết nối được mã hóa nhưng không xác minh đích vẫn có thể bị chuyển đến server giả mạo trong một số threat model.

## Least privilege ở database principal

Credential chỉ có phạm vi an toàn khi principal tương ứng có quyền phù hợp. Không nên dùng tài khoản owner hoặc superuser làm tài khoản ứng dụng runtime.

Các nguyên tắc:

1. Tách runtime, migration, reporting, backup, replication và admin principal.
2. Chỉ cấp quyền connect đến database cần thiết.
3. Giới hạn schema, table, view, sequence, stored procedure và column theo nhu cầu.
4. Dùng read-only role cho luồng chỉ đọc.
5. Hạn chế quyền CREATE, ALTER, DROP, CREATE ROLE, SUPERUSER hoặc quyền tương đương.
6. Giới hạn quyền theo tenant/object ở application layer hoặc cơ chế database phù hợp.
7. Định kỳ rà soát quyền không còn sử dụng và role membership.
8. Không dùng một DB credential chung giữa dev, staging và production.

Ví dụ PostgreSQL minh họa tách runtime role và quyền theo schema/table:

~~~sql
CREATE ROLE orders_runtime LOGIN;
GRANT CONNECT ON DATABASE orders_db TO orders_runtime;
GRANT USAGE ON SCHEMA app TO orders_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE app.orders TO orders_runtime;
GRANT USAGE, SELECT ON SEQUENCE app.orders_id_seq TO orders_runtime;
~~~

Đây là ví dụ quyền tham khảo; cần điều chỉnh theo schema, bảng, sequence và hành vi thực tế. Nếu runtime không cần sửa mọi cột, có thể dùng column-level privilege hoặc stored procedure. Không cấp quyền tạo object hoặc quản trị role cho runtime chỉ để migration hoạt động.

Migration nên dùng principal riêng với quyền DDL cần thiết trong pipeline được bảo vệ. Sau khi migration hoàn tất, credential đó không cần nằm trong runtime container.

## Connection string, pool và credential trong bộ nhớ

Connection string thường chứa host, port, database, username, password, TLS options và đôi khi cả tham số proxy. Nó là secret nếu có password, token hoặc thông tin kết nối nhạy cảm. Cần tránh:

- In connection string nguyên văn khi startup hoặc exception.
- Đưa connection string vào metric label, trace attribute hoặc crash report.
- Đặt connection string trong command-line argument dễ bị liệt kê.
- Dùng connection string chung cho nhiều service.
- Lưu trong file cấu hình được đóng gói vào image.
- Dùng URL parser không đúng khiến password có ký tự đặc biệt bị decode sai hoặc bị log.

Connection pool giữ kết nối đã xác thực trong một khoảng thời gian. Vì vậy, rotation password hoặc certificate không nhất thiết đóng các kết nối đang tồn tại. Cần hiểu:

- Pool tạo kết nối mới khi nào?
- Credential được đọc một lần khi khởi động hay refresh định kỳ?
- Kết nối đang mở được đóng khi credential bị thu hồi không?
- Pool có thể tạo lại connection sau khi secret version đổi không?
- Có timeout, max lifetime và retry hợp lý không?
- Một pool dùng chung cho nhiều tenant hoặc principal có làm lẫn identity không?

Credential ngắn hạn có thể hết hạn trong khi connection pool vẫn giữ kết nối đã mở; hành vi phụ thuộc database và cơ chế xác thực. Cần thiết kế pool lifetime và refresh theo token/certificate lifetime, xử lý lỗi xác thực khi mở connection mới và tránh retry vô hạn bằng credential hết hạn.

## Ví dụ kết nối bằng secret provider và TLS

Ví dụ Node.js dưới đây minh họa một adapter secret provider nội bộ trả về credential hiện hành. Đây không phải API của một nhà cung cấp cụ thể; adapter cần xác thực bằng workload identity và không ghi secret ra log.

~~~javascript
const { Pool } = require("pg");
const { readFileSync } = require("node:fs");

async function createDatabasePool(secretProvider) {
  const credential = await secretProvider.get("production/orders-db");

  return new Pool({
    host: process.env.DB_HOST,
    port: Number(process.env.DB_PORT || 5432),
    database: "orders",
    user: credential.username,
    password: credential.password,
    ssl: {
      ca: readFileSync(process.env.DB_CA_FILE, "utf8"),
      rejectUnauthorized: true
    },
    connectionTimeoutMillis: 5000,
    max: 10
  });
}
~~~

Trong ứng dụng thực tế, cần xử lý secret version, refresh, pool replacement và đóng pool cũ khi rotation. Không log object credential hoặc toàn bộ cấu hình pool. CA file cần được bảo vệ và cập nhật theo vòng đời certificate. Nếu database hỗ trợ IAM token hoặc workload identity trực tiếp, có thể dùng cơ chế đó thay password dài hạn.

## Rotation: thay credential không gây gián đoạn

Rotation là quá trình thay credential hiện tại bằng credential mới và ngừng sử dụng credential cũ. Rotation tốt cần đồng bộ database, secret manager, workload, connection pool, job, migration, backup và công cụ vận hành.

### Quy trình rotation tham khảo

1. Xác định owner, principal, consumer, secret version và mọi nơi đang sử dụng credential.
2. Kiểm tra khả năng tạo credential mới song song hoặc dùng cơ chế overlap.
3. Tạo credential mới với quyền tương đương hoặc hẹp hơn; không mở rộng quyền trong lúc rotate.
4. Cập nhật secret manager hoặc identity binding với version mới.
5. Triển khai consumer theo đợt; xác minh kết nối mới thành công qua TLS và đúng DB principal.
6. Theo dõi connection pool, lỗi authentication, latency, retry và query behavior.
7. Chờ các kết nối cũ hết vòng đời hoặc đóng pool cũ theo kế hoạch.
8. Thu hồi credential cũ, kiểm tra không còn caller hợp lệ sử dụng.
9. Ghi audit, version, thời gian và bằng chứng; cập nhật inventory.

### Hai credential song song

Nếu database cho phép, có thể tạo principal hoặc password mới trong khi credential cũ còn hiệu lực. Consumer chuyển dần sang credential mới; sau khi xác minh mọi consumer, thu hồi credential cũ. Cần tránh để hai credential cùng có quyền rộng hơn cần thiết hoặc tồn tại vô thời hạn.

Một số database không cho cùng role có nhiều password đồng thời hoặc có giới hạn rotation riêng. Khi đó có thể dùng hai role tạm thời với quyền tương đương, proxy hỗ trợ rotation hoặc cơ chế IAM token. Cần đánh giá transaction, ownership và default privilege trước khi đổi role.

### Rotation certificate và token

Certificate cần overlap giữa trust bundle cũ/mới nếu có thay CA; client và server cần cập nhật theo thứ tự để không làm mất kết nối. Token ngắn hạn thường được refresh tự động, nhưng cần kiểm soát quyền cấp token và audience. Rotation không giống revocation: rotation thay giá trị theo kế hoạch, còn revocation vô hiệu hóa khi credential bị lộ hoặc không còn được phép.

## Revocation và ứng phó khi credential bị lộ

Khi nghi ngờ credential bị lộ, cần giảm khả năng sử dụng ngay và xác định phạm vi ảnh hưởng. Quy trình cụ thể phụ thuộc database và mức độ sự cố, nhưng thường gồm:

- Xác định credential, principal, DB endpoint, secret version và consumer liên quan.
- Chặn hoặc thu hồi credential; disable role hoặc certificate khi cần.
- Thu hồi token, cloud session, key grant và quyền secret manager liên quan.
- Chặn network path nếu cần cô lập khẩn cấp.
- Đóng connection pool hoặc session cũ nếu credential thu hồi không tự ngắt kết nối.
- Kiểm tra login, query audit, role changes, export, replication và data access bất thường.
- Xác định secret có trong Git, image, CI log, backup, dump, trace hoặc máy phát triển không.
- Tạo credential mới và triển khai qua kênh tin cậy sau khi loại bỏ nguyên nhân.
- Đánh giá dữ liệu bị đọc/sửa/xóa và nghĩa vụ thông báo theo quy trình tổ chức.
- Bảo toàn bằng chứng và ghi lại timeline, principal, IP, query/action và kết quả.

Đổi password mà không thu hồi session, token hoặc credential ở secret store có thể không chấm dứt được truy cập. Tương tự, xóa một secret khỏi CI variable không làm credential cũ vô hiệu. Cần xử lý cả danh tính, phiên kết nối, quyền và bản sao secret.

## Cloud IAM authentication và managed database

Managed database có thể tích hợp với IAM của cloud provider để workload dùng identity thay vì password dài hạn. Cách này có thể giảm secret sprawl nhưng cần cấu hình trust và quyền chính xác.

Các câu hỏi:

- Workload identity nào được phép tạo token kết nối?
- Token có audience, scope và thời hạn phù hợp không?
- Database principal được ánh xạ từ cloud principal như thế nào?
- Role có quyền đúng database/schema/table không?
- Token được tạo ở đâu và có bị log hoặc cache quá lâu không?
- Workload có thể lấy credential của node hoặc role khác qua metadata không?
- Có quyền cross-account/project không và điều kiện trust ra sao?
- Khi workload bị xóa hoặc role bị thu hồi, quyền DB có mất hiệu lực đúng hạn không?

Không giả định IAM authentication tự động tạo least privilege ở database. Cloud IAM có thể cho phép “connect”, trong khi DB role vẫn quyết định truy vấn nào được phép. Cần rà soát cả hai lớp và đảm bảo token không được dùng cho service khác.

## Backup, replica, migration và data pipeline

Database credential không chỉ phục vụ ứng dụng runtime. Các tác vụ dữ liệu phụ trợ thường có quyền rộng và tồn tại ít được chú ý:

- Backup agent có thể đọc hoặc export toàn bộ database.
- Restore job có thể ghi đè dữ liệu hoặc tạo database mới.
- Replication user có thể đọc luồng thay đổi và dữ liệu rộng.
- Migration pipeline có thể ALTER/DROP schema.
- ETL/export tool có thể đọc nhiều bảng và ghi sang hệ thống khác.
- Monitoring agent có thể đọc metadata, query statistics hoặc system catalog.
- Data science notebook có thể lưu credential trong file hoặc output.

Mỗi thành phần cần principal riêng, quyền và thời hạn phù hợp. Credential backup không nên được dùng bởi ứng dụng; migration credential không nên nằm trong image runtime; reporting role không nên có quyền ghi dữ liệu nghiệp vụ. Backup, snapshot, dump và artifact cần encryption, access policy, retention và quy trình xóa an toàn.

## Các đường tấn công thường gặp qua database credential

| Đường tấn công | Điều kiện làm tăng rủi ro | Kiểm soát |
|---|---|---|
| Hardcoded secret | Password/connection string nằm trong source | Secret scanning, rotate và chuyển sang secret provider |
| Git history exposure | Secret đã commit vẫn còn trong lịch sử hoặc fork | Thu hồi credential, rà soát bản sao và xử lý lịch sử |
| CI/CD leakage | Build log, artifact hoặc variable bị truy cập rộng | Protected variables, short-lived identity và log masking |
| Container image leakage | Secret được copy vào layer hoặc image config | Không build secret vào image; scan artifact và rebuild |
| Kubernetes Secret exposure | RBAC rộng, base64 bị hiểu nhầm là encryption | Encryption at rest, RBAC, external secret và audit |
| Environment/log leakage | Process env, trace, exception hoặc dump chứa secret | Redaction, permission và hạn chế dump |
| Shared DB account | Nhiều workload dùng cùng principal | Identity riêng, role riêng và audit theo caller |
| Excessive DB privilege | Runtime dùng owner/superuser | Least privilege và tách migration/admin |
| Stale credential | Credential không owner hoặc không rotate | Inventory, expiry, rotation và revocation |
| Metadata credential theft | SSRF hoặc pod truy cập metadata/node role | Workload identity, metadata protection và egress policy |
| Connection string exposure | URL DB nguyên văn trong log/ticket | Masking và secret reference |
| Backup/snapshot leakage | Bản sao chứa config/credential hoặc dữ liệu nhạy cảm | Encryption, access control và retention |
| Cross-environment reuse | Cùng password ở dev/staging/prod | Tách principal và secret theo environment |
| Token replay | Token dài hạn hoặc audience quá rộng | Short lifetime, audience restriction và revocation |
| Unauthorized secret read | Workload có quyền đọc secret của service khác | Secret ACL theo workload và audit |
| Session persistence | Password đã đổi nhưng connection/session cũ còn hoạt động | Đóng session/pool và xác minh revocation |

## Thiết kế Database credential inventory

Mỗi credential hoặc principal cần có bản ghi để biết owner, consumer, quyền và vòng đời. Không lưu giá trị secret trong inventory.

| Trường | Nội dung cần ghi |
|---|---|
| Credential ID | Định danh tham chiếu, không phải secret value |
| Database / endpoint | Hệ quản trị, cluster, database và môi trường |
| Principal | DB role, user, workload identity hoặc certificate identity |
| Credential type | Password, token, certificate, IAM hoặc integrated auth |
| Owner | Nhóm kỹ thuật/nghiệp vụ và người chịu trách nhiệm |
| Consumers | API, worker, migration, backup, monitoring hoặc operator |
| Secret source | Secret manager, workload identity provider hoặc certificate authority |
| Delivery method | API, agent, sidecar, file mount, environment hoặc proxy |
| Permissions | CONNECT, schema/table/column, procedure, admin và role membership |
| Network path | Private endpoint, proxy, subnet, TLS hop và allowed source |
| TLS / certificate | CA, hostname verification, client cert và expiry |
| Rotation | Chu kỳ, trigger, overlap, automation và last rotated |
| Revocation | Disable role, revoke token/cert, terminate session và owner |
| Exposure locations | Repo, CI/CD, image, log, dump, backup và workstation |
| Audit / monitoring | Login, failed auth, role change, query audit và alert |
| Lifecycle | Proposed, active, rotating, revoked hoặc retired |
| Evidence / last verified | Secret reference, policy, test, audit và ngày xác minh |

Không ghi password, token, private key, connection string nguyên văn hoặc nội dung secret. Dùng secret identifier/version và tham chiếu đến hệ thống được bảo vệ. Nếu credential dùng chung giữa nhiều consumer, ghi rõ dependency và kế hoạch tách; không che vấn đề bằng một owner chung.

## Quy trình khám phá và đánh giá database credential

### 1. Xác định phạm vi data store

Liệt kê database cluster, instance, endpoint, account/project, region, môi trường, replica và proxy. Xác định loại dữ liệu, owner và các hệ thống kết nối. Bao gồm managed database, self-hosted database, cache hoặc data service có cơ chế credential riêng nếu nằm trong phạm vi.

### 2. Khám phá principal và consumer

Đối chiếu DB users/roles, cloud IAM binding, secret manager, application config, deployment manifest, CI/CD, migration, backup và monitoring. Ghi principal nào được dùng bởi workload nào. Không chỉ dựa vào tên role hoặc tên secret; xác minh bằng cấu hình và audit.

### 3. Truy vết nguồn và đường phân phối secret

Xác định credential được tạo ở đâu, ai có quyền đọc, cách đưa vào runtime, cache bao lâu và những nơi có thể ghi ra bản sao. Kiểm tra source repository, image build, deployment, environment, file mount, logs, traces và backup theo quyền được phê duyệt.

### 4. Đánh giá authentication và network

Xác minh password/token/certificate, issuer, audience, expiry, TLS, hostname verification, private endpoint và proxy. Kiểm tra credential có thể được dùng từ mạng hoặc workload ngoài dự kiến không.

### 5. Đánh giá quyền DB

Đối chiếu role membership, CONNECT, schema/table/column, procedure, DDL, replication, admin và quyền tạo role. So sánh quyền với nhiệm vụ thực tế của consumer. Xác định runtime có dùng migration hoặc DBA credential không.

### 6. Kiểm tra rotation và revocation

Xem last rotated, expiry, owner, overlap, secret version, connection pool và session lifetime. Xác minh quy trình khi secret bị lộ, workload bị xóa hoặc principal không còn sử dụng. Kiểm tra credential cũ đã bị vô hiệu hóa sau rotation chưa.

### 7. Kiểm thử an toàn

Dùng principal và database thử nghiệm. Xác minh consumer chỉ kết nối bằng identity được cấp, chỉ đọc/ghi đối tượng cần thiết, TLS xác minh server, token hết hạn bị từ chối và credential bị thu hồi không thể tạo kết nối mới. Không thử đoán password, trích xuất dữ liệu thật hoặc dùng credential production ngoài phạm vi.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi credential ID, principal, consumer, secret source, permission, network, rotation, exposure location, owner, evidence và mức ưu tiên. Theo dõi remediation và cập nhật khi thêm service, đổi database, thay secret provider hoặc điều chỉnh quyền.

## Ví dụ: tách credential cho Orders API và migration

Một nền tảng SaaS có Orders API xử lý request và một pipeline triển khai schema. Cả hai kết nối đến PostgreSQL nhưng có mục đích khác nhau.

| Thành phần | Danh tính | Quyền | Nơi cấp credential |
|---|---|---|---|
| Orders API runtime | orders_runtime | CONNECT, quyền DML tối thiểu trên bảng nghiệp vụ | Workload identity/secret provider của runtime |
| Migration pipeline | orders_migrator | DDL cần thiết trong cửa sổ triển khai | CI/CD deploy identity và secret ngắn hạn |
| Reporting worker | orders_report | SELECT trên view báo cáo được phép | Workload identity riêng |
| DBA | Danh tính cá nhân | Quyền quản trị theo JIT/approval | Identity provider với MFA |

Luồng runtime:

1. Orders API chạy bằng workload identity riêng.
2. Workload identity được phép lấy credential/token chỉ dành cho database orders.
3. DB client kết nối qua private endpoint và TLS có xác minh certificate.
4. Database xác thực principal orders_runtime.
5. Role chỉ được thao tác trên schema/table cần thiết.
6. Ứng dụng không log connection string hoặc secret.
7. Connection pool được refresh/đóng theo vòng đời credential.

Luồng migration:

1. Pipeline được kích hoạt bởi release đã được phê duyệt.
2. CI/CD identity lấy credential migration trong thời gian ngắn.
3. Migration job chạy với role DDL riêng.
4. Job ghi audit migration ID, actor, version và kết quả.
5. Credential hết hạn hoặc bị thu hồi sau cửa sổ triển khai.
6. Runtime không được đọc hoặc sử dụng migration secret.

Thiết kế này giảm khả năng một lỗi trong API runtime biến thành quyền sửa schema hoặc quản trị database. Cần kiểm tra rằng role migration không được gắn nhầm vào deployment runtime và pipeline không lưu credential trong artifact.

## Ưu tiên rủi ro database credential

Các yếu tố cần xem xét khi xếp hạng:

- Credential có quyền superuser, owner, DDL, replication hoặc đọc toàn bộ dữ liệu không?
- Credential được dùng bởi Internet-facing service, workload có SSRF hoặc máy phát triển không?
- Secret có trong Git, image, log, backup hoặc ticket không?
- Có nhiều consumer dùng chung principal hoặc password không?
- Credential có thời hạn dài, không owner hoặc không rotation không?
- Secret manager/IAM policy có cho phép workload đọc secret của service khác không?
- DB endpoint có thể truy cập từ mạng không cần thiết không?
- TLS verification có bị tắt hoặc trust bundle không được quản lý không?
- Có audit login, role change, query hoặc secret access không?
- Credential đã rotate nhưng session/pool cũ vẫn tồn tại không?

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Credential đặc quyền bị lộ hoặc principal không xác định có thể truy cập dữ liệu nhạy cảm | Thu hồi/disable, đóng session cần thiết, điều tra audit và đánh giá dữ liệu bị ảnh hưởng |
| Cao | Runtime dùng credential chung/quyền rộng, secret nằm trong repo/image/log hoặc không có owner | Tách principal, chuyển secret provider, giảm quyền và rotate |
| Trung bình | Rotation, TLS, inventory hoặc audit chưa đầy đủ nhưng chưa thấy exposure trực tiếp | Hoàn thiện kiểm soát và xác minh theo thời hạn |
| Thấp | Identity riêng, quyền tối thiểu, credential ngắn hạn/được quản lý và có audit | Duy trì rà soát định kỳ |

Đây là khung tham khảo. Mức ưu tiên thực tế cần dựa trên độ nhạy dữ liệu, quyền hiệu lực, khả năng truy cập, bằng chứng sử dụng credential và phạm vi bản sao secret.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh cả authentication, authorization và vòng đời credential:

- Principal hợp lệ kết nối được đến đúng database/endpoint.
- Principal không được cấp quyền bị từ chối.
- Runtime không thể dùng migration hoặc DBA credential.
- Role không thể đọc/ghi bảng, schema hoặc tenant ngoài quyền.
- Token sai issuer/audience, hết hạn hoặc certificate không hợp lệ bị từ chối.
- Client xác minh server certificate và hostname.
- Secret không xuất hiện trong source, image layer, log, trace, command line hoặc artifact.
- Workload chỉ đọc được secret được gán cho nó.
- Rotation chuyển consumer sang credential mới và credential cũ bị thu hồi.
- Connection pool tạo connection mới bằng credential mới và xử lý session cũ theo kế hoạch.
- Revocation ngăn kết nối mới; session đang mở được xử lý theo chính sách sự cố.
- Backup, dump, DLQ hoặc snapshot chứa credential được bảo vệ và có retention.
- Audit cho phép truy vết principal, thời điểm, nguồn kết nối và thay đổi quyền.

Dùng database thử nghiệm, principal giả lập và dữ liệu không nhạy cảm. Không thử brute force, password spraying hoặc trích xuất dữ liệu production. Nếu phát hiện secret production trong repository/log, không sao chép nó vào báo cáo; ghi vị trí tham chiếu, thu hồi theo quy trình và bảo toàn bằng chứng cần thiết.

## Duy trì inventory theo vòng đời

Database credential thay đổi khi thêm service, thay database, di chuyển cloud, thay secret manager hoặc điều chỉnh role. Cần cập nhật inventory khi:

- Thêm database, replica, proxy, schema hoặc endpoint.
- Thêm hoặc xóa workload, migration job, backup agent, reporting consumer hoặc integration.
- Tạo principal/role mới hoặc thay role membership.
- Thay password, certificate, token issuer, audience hoặc workload identity.
- Thay secret manager, CSI driver, Kubernetes Secret hoặc cách phân phối credential.
- Thay quyền DB, network route, private endpoint hoặc TLS policy.
- Thay connection pool, token refresh, session lifetime hoặc proxy.
- Phát hiện secret trong Git, image, CI log, dump, trace hoặc workstation.
- Rotate, revoke, disable hoặc retire credential.

Đưa secret scanning, dependency review và permission review vào CI/CD. Không chỉ kiểm tra file hiện tại; cần theo dõi Git history và artifact. Khi một service ngừng hoạt động, thu hồi DB role, secret access, IAM binding, certificate và network rule; xác minh không còn session hoặc consumer hợp lệ.

Các chỉ số hữu ích gồm tỷ lệ credential có owner, tỷ lệ workload có principal riêng, tỷ lệ dùng short-lived identity, số credential đặc quyền, số credential quá hạn rotation, số secret phát hiện trong repository/image/log, số consumer dùng credential chung, thời gian thu hồi sau sự cố và tỷ lệ database connection dùng TLS verification.

## Những nhầm lẫn thường gặp

- **Credential chỉ là password.** Certificate, token, IAM identity, Kerberos ticket và connection string cũng có thể là credential hoặc chứa secret.
- **Secret nằm trong private repository là an toàn.** Người có quyền đọc repository, fork, CI hoặc backup vẫn có thể lấy secret; Git history giữ bản cũ.
- **Base64 là mã hóa.** Base64 chỉ là encoding; Kubernetes Secret cần encryption at rest và RBAC.
- **Đổi password là đã thu hồi mọi truy cập.** Session, connection pool, token hoặc bản sao secret có thể vẫn còn hiệu lực.
- **Một tài khoản DB dùng chung dễ quản lý hơn.** Nó làm mất khả năng quy trách nhiệm và tăng phạm vi ảnh hưởng khi credential bị lộ.
- **Ứng dụng chỉ cần quyền DBA để tránh lỗi quyền.** Runtime nên có quyền nghiệp vụ tối thiểu; migration/admin dùng principal riêng.
- **TLS bật nghĩa là server đã được xác minh.** Client cần xác minh certificate chain và hostname.
- **Secret manager tự động làm workload an toàn.** Workload identity và policy đọc secret vẫn có thể quá rộng.
- **Short-lived token không thể bị lạm dụng.** Token vẫn có thể bị đánh cắp và dùng trong thời hạn hiệu lực; audience và quyền phải hẹp.
- **Rotation chỉ là thay giá trị secret.** Cần đồng bộ consumer, pool, session, backup, job và credential cũ.
- **Không log password thì không thể lộ credential.** Connection string, token, certificate material, environment dump và trace cũng có thể tiết lộ thông tin.
- **Database nội bộ không cần kiểm soát credential chặt.** SSRF, workload bị xâm phạm và credential trên máy phát triển có thể tạo đường truy cập.

## Tự kiểm tra

1. Phân biệt credential, principal và permission trong kết nối database.
2. Những vị trí nào trong vòng đời ứng dụng có thể làm lộ database credential?
3. Static credential và short-lived workload identity có ưu/nhược điểm gì?
4. Vì sao cần tách runtime role khỏi migration và DBA role?
5. Kubernetes Secret base64 có ý nghĩa gì và cần thêm những kiểm soát nào?
6. TLS encryption khác server certificate verification như thế nào?
7. Vì sao rotation cần xử lý connection pool và session cũ?
8. Revocation khác rotation ở mục đích và thời điểm nào?
9. Những trường nào cần có trong Database credential inventory mà không lưu secret value?
10. Khi phát hiện credential bị lộ, những lớp nào cần được thu hồi hoặc điều tra?

## Kết luận

Database credential là đường truy cập trực tiếp đến data store và có thể xuất hiện ở nhiều thành phần từ source code, CI/CD, container, secret manager đến runtime, log và backup. Quản lý an toàn cần xác định principal và consumer, tách credential theo workload, giới hạn quyền database, bảo vệ kênh TLS, phân phối secret có kiểm soát và vận hành rotation/revocation đồng bộ với connection pool và session. Kết hợp workload identity, secret manager, least privilege, audit và inventory theo vòng đời giúp giảm khả năng credential bị lộ, bị dùng lại hoặc mở rộng thành truy cập dữ liệu ngoài phạm vi.
