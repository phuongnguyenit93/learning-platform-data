# Database driver

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích vai trò của database driver trong đường kết nối từ ứng dụng đến hệ quản trị cơ sở dữ liệu; nhận diện ranh giới tin cậy giữa ứng dụng, ORM, driver, thư viện native và database server; đánh giá rủi ro từ connection string, TLS, credential, query construction, connection pool và plugin; đồng thời thiết kế cách quản lý driver và cấu hình kết nối an toàn. Bạn cũng sẽ biết cách kiểm kê phiên bản và nguồn cung ứng driver, kiểm tra hành vi runtime, giám sát lỗi kết nối và kiểm thử trong phạm vi được phê duyệt.

## 1. Database driver là gì?

**Database driver** là thư viện hoặc thành phần phần mềm giúp ứng dụng giao tiếp với database thông qua một giao thức hoặc API cụ thể. Driver thường xử lý kết nối mạng, xác thực, mã hóa, serialization/deserialization, gửi câu lệnh, nhận kết quả và quản lý một số trạng thái của phiên.

Driver có thể được cung cấp dưới nhiều dạng:

- JDBC driver cho ứng dụng Java.
- ODBC driver cho ứng dụng dùng Open Database Connectivity.
- Driver native hoặc client library do nhà cung cấp database phát hành.
- Driver thuần ngôn ngữ như Python DB-API driver, Node.js driver, Go database/sql driver hoặc .NET provider.
- Adapter do ORM hoặc framework sử dụng để kết nối đến engine cụ thể.
- Connector cho data warehouse, distributed SQL, cloud database hoặc dịch vụ tương thích giao thức.

Driver là một phần của bề mặt tấn công vì nó xử lý dữ liệu qua mạng và thường chạy với quyền của ứng dụng. Một lỗi parser, lỗi xác thực chứng thư, xử lý connection string không an toàn hoặc dependency bị xâm nhập có thể ảnh hưởng đến mọi ứng dụng dùng driver đó.

## 2. Vị trí của driver trong luồng truy cập database

Một luồng điển hình gồm ứng dụng, ORM/query builder, driver, lớp TLS/network và database server.

```mermaid
flowchart LR
    A[Application] --> B[ORM / query builder]
    B --> C[Database driver]
    C --> D[Connection pool]
    D --> E[TLS / network protocol]
    E --> F[Database server]
    F --> G[Result / error response]
    G --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Mỗi lớp có trách nhiệm riêng:

- **Application:** xác định nghiệp vụ, danh tính người dùng, tenant và dữ liệu được phép truy cập.
- **ORM/query builder:** ánh xạ object, tạo câu SQL hoặc query theo API.
- **Driver:** triển khai giao thức database, truyền câu lệnh, xử lý kiểu dữ liệu và lỗi.
- **Connection pool:** tái sử dụng kết nối, quản lý số lượng, thời gian chờ và vòng đời session.
- **TLS/network:** bảo vệ đường truyền và xác minh endpoint theo cấu hình.
- **Database server:** xác thực principal, thực thi authorization và xử lý truy vấn.

Không nên cho rằng ORM tự động làm mọi truy vấn an toàn. ORM có thể cung cấp parameter binding, nhưng ứng dụng vẫn có thể dùng raw SQL hoặc ghép chuỗi. Tương tự, driver hỗ trợ TLS không có nghĩa TLS verification đang được bật đúng cách.

## 3. Inventory database driver

Inventory cần cho biết driver nào được dùng, ở đâu, phiên bản nào, do ai quản lý và có quyền truy cập database nào.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Driver ID | Định danh ổn định của driver/dependency |
| Driver name | Tên package, provider hoặc native client |
| Database engine | PostgreSQL, MySQL, SQL Server, Oracle, MongoDB hoặc engine khác |
| Runtime/framework | Java/JDBC, Python, Node.js, Go, .NET, PHP, Ruby hoặc runtime khác |
| Version | Phiên bản đang triển khai và dải được hỗ trợ |
| Source | Registry, repository, vendor hoặc package mirror |
| Artifact identity | Package coordinate, checksum, signature hoặc image digest |
| Dependency path | Direct, transitive, ORM, plugin hoặc native library |
| Connection target | Database endpoint, cluster, region và môi trường |
| Authentication | Password, IAM/workload identity, certificate hoặc plugin |
| TLS configuration | Mode, CA bundle, hostname verification và client certificate |
| Privilege | Database principal và quyền thực tế |
| Owner | Nhóm ứng dụng/platform chịu trách nhiệm |
| Lifecycle | Ngày cập nhật, support status, CVE và kế hoạch thay thế |

Nguồn khám phá gồm manifest package, lockfile, SBOM, build artifact, container image, application configuration, runtime process inventory, dependency scanner và tài liệu của vendor. Cần kiểm kê cả thư viện native mà driver phụ thuộc; chỉ đọc package manifest có thể bỏ sót thư viện được nạp ở runtime.

## 4. Ranh giới tin cậy và rủi ro của driver

Driver nhận dữ liệu từ ứng dụng và database server, đồng thời có thể nạp code hoặc cấu hình bổ sung. Cần xem xét các ranh giới sau:

- Ứng dụng truyền SQL, parameter và connection option cho driver.
- Driver nhận hostname, port, certificate, credential và plugin option từ cấu hình.
- Driver phân giải DNS và thiết lập socket đến database endpoint.
- TLS layer xác minh chứng thư server và có thể dùng client certificate.
- Driver parse packet, metadata, kiểu dữ liệu và error response từ server.
- Driver có thể nạp native library, authentication plugin hoặc custom socket factory.
- Connection pool tái sử dụng session và trạng thái giữa nhiều request.

Các rủi ro điển hình:

- Driver lỗi thời có lỗ hổng parser, authentication bypass hoặc denial of service.
- TLS verification bị tắt hoặc dùng CA bundle không đáng tin.
- Connection string bị sửa để đổi host, bật option nguy hiểm hoặc nạp plugin ngoài dự kiến.
- Credential bị lộ qua config, log, exception hoặc process argument.
- Query được ghép chuỗi gây SQL injection.
- Connection pool giữ lại session state hoặc tenant context từ request trước.
- Driver nhận response bất thường và tiêu thụ quá nhiều memory/CPU.
- Dependency hoặc artifact driver bị thay thế trong quá trình build.

## 5. Connection string và connection options

Connection string hoặc DSN thường chứa hostname, port, database name, username, authentication mode, TLS options, timeout, failover và một số driver-specific option.

Ví dụ cấu trúc khái quát:

```text
database://db.internal.example:5432/orders?sslmode=verify-full&connect_timeout=5
```

Ví dụ chỉ minh họa cách biểu diễn; cú pháp và tên option khác nhau theo driver. Không đưa password, token hoặc private key trực tiếp vào ví dụ, URL hay log.

### 5.1. Chỉ định endpoint an toàn

Connection target cần được quản lý như một cấu hình có độ tin cậy cao:

- Chỉ cho phép hostname, port và database/service đã được phê duyệt.
- Tránh để người dùng cuối tùy ý cung cấp connection string cho backend có quyền truy cập mạng nội bộ.
- Kiểm tra DNS, failover host và endpoint discovery theo policy.
- Phân biệt production, staging và development bằng cấu hình và credential riêng.
- Không cho phép option tự chọn file, socket, plugin hoặc class tùy ý nếu không cần.
- Giới hạn redirect/failover và xác minh danh tính endpoint mới.

Một tính năng “test database connection” hoặc “import from database URL” có thể trở thành đường SSRF nếu người dùng có thể điều khiển host/port. Cần áp dụng destination allowlist và egress policy tại thời điểm kết nối, không chỉ validate chuỗi lúc lưu.

### 5.2. Option và parser

Driver có thể hỗ trợ nhiều alias hoặc option tùy nền tảng. Khi parse DSN, cần dùng API chuẩn của driver và tránh tự nối chuỗi từ input. Xác định cách xử lý ký tự đặc biệt, encoding, duplicate option và precedence giữa DSN, environment variable, config file và code.

Không cho client kiểm soát các option ảnh hưởng đến TLS verification, authentication plugin, file path, socket factory hoặc trust store nếu không có nhu cầu được đánh giá. Option không nhận biết có thể bị bỏ qua âm thầm; cần fail rõ ràng khi cấu hình quan trọng không được hỗ trợ.

### 5.3. Quản lý cấu hình và secret

Tách connection metadata khỏi secret. Hostname, port và database name có thể nằm trong config được quản lý; password, token, client private key và secret khác cần được lấy từ secret manager hoặc workload identity.

Không lưu secret trong:

- Source code, repository hoặc file `.env` được commit.
- Container image, build artifact hoặc package.
- URL/connection string được ghi vào log hoặc telemetry.
- Command line hoặc process argument có thể bị liệt kê.
- Error message, support bundle hoặc crash dump.
- Notebook, sample config hoặc tài liệu nội bộ không được bảo vệ.

Secret cần có owner, scope, rotation và revoke process. Khi credential được rotate, cần bảo đảm pool và worker không tiếp tục dùng credential cũ ngoài thời hạn cho phép.

## 6. TLS và xác minh database server

Driver cần bảo vệ dữ liệu trên đường truyền và xác minh rằng nó đang kết nối đến đúng database endpoint. Chỉ bật encryption mà không kiểm tra danh tính server có thể vẫn cho phép kết nối đến endpoint giả mạo.

Các điểm cần xác minh:

- TLS được bật cho kết nối production.
- Driver xác minh chain chứng thư theo CA/trust store được quản lý.
- Hostname verification được bật và khớp hostname kết nối.
- CA bundle không bị thay bởi file hoặc path do người dùng không tin cậy điều khiển.
- Client certificate/private key được bảo vệ nếu dùng mTLS.
- Protocol và cipher đáp ứng baseline của tổ chức.
- Certificate rotation và CA rollover không tạo khoảng trống xác minh.
- Không có fallback âm thầm sang plaintext khi TLS handshake thất bại.

### 6.1. TLS mode

Driver có thể cung cấp nhiều mode, từ không mã hóa, mã hóa nhưng không xác minh hostname, đến xác minh đầy đủ CA và hostname. Tên option thay đổi theo driver; cần đọc tài liệu phiên bản đang dùng và kiểm tra effective configuration.

Không giả định option có tên `require`, `ssl=true` hoặc tương tự luôn bật đầy đủ certificate validation. Một số driver phân biệt encryption với certificate verification. Chọn mode xác minh chain và hostname cho môi trường production, hoặc cơ chế tương đương theo vendor.

### 6.2. CA bundle và trust store

Trust store cần có nguồn tin cậy, owner và quy trình cập nhật. Tránh tắt verification chỉ để khắc phục lỗi chứng thư hoặc thêm mọi CA có sẵn vào trust store. Khi dùng private CA, giới hạn trust anchor theo database environment và kiểm soát quyền thay đổi bundle.

### 6.3. Client certificate và mTLS

Nếu database yêu cầu client certificate, driver cần truy cập private key qua cơ chế an toàn. Không copy key vào source tree hoặc image. Ánh xạ client certificate sang database principal và quyền phải được xác minh ở server; việc TLS handshake thành công không tự cấp quyền dữ liệu.

## 7. Authentication và credential handling

Driver có thể hỗ trợ password, certificate, cloud IAM token, Kerberos, OAuth hoặc authentication plugin. Mỗi cơ chế có vòng đời và phạm vi tin cậy riêng.

Nguyên tắc:

- Ưu tiên workload identity hoặc credential ngắn hạn khi nền tảng hỗ trợ.
- Dùng principal riêng cho từng service, job và môi trường.
- Giới hạn database grants theo schema, table và thao tác cần thiết.
- Không dùng database superuser cho ứng dụng thông thường.
- Không chia sẻ một credential giữa nhiều ứng dụng không cùng owner.
- Làm mới token đúng thời hạn và xử lý an toàn khi token hết hạn.
- Xoay vòng và thu hồi credential khi có dấu hiệu lộ.
- Audit authentication success/failure và principal được ánh xạ.

### 7.1. Authentication plugin

Một số driver cho phép nạp plugin để thực hiện xác thực. Plugin có thể là code native hoặc module runtime và chạy trong tiến trình ứng dụng. Chỉ cho phép plugin từ nguồn tin cậy, pin version, kiểm tra chữ ký/checksum và giới hạn quyền truy cập secret.

Không cho connection string không đáng tin chỉ định đường dẫn plugin, class name hoặc thư viện native tùy ý. Đây có thể trở thành đường thực thi mã trong tiến trình có quyền database và quyền hệ điều hành của ứng dụng.

## 8. SQL parameterization và query construction

Driver thường cung cấp prepared statement hoặc parameter binding để tách cấu trúc câu SQL khỏi giá trị dữ liệu. Đây là biện pháp quan trọng chống SQL injection.

Ví dụ an toàn theo dạng placeholder phổ biến:

```python
cursor.execute(
    "SELECT id, status FROM orders WHERE customer_id = %s AND order_id = %s",
    (customer_id, order_id),
)
```

Placeholder và cú pháp binding phụ thuộc driver. Cần dùng đúng API của thư viện, không tự escape bằng cách thay dấu nháy hoặc nối chuỗi.

### 8.1. Parameter chỉ dành cho giá trị

Parameter binding thường dùng cho literal/value, không dùng để thay thế tên table, column, schema, sort direction hoặc từ khóa SQL. Nếu identifier phải động, dùng allowlist tên đã định nghĩa và API quote identifier do driver/database cung cấp.

Ví dụ chọn cột sắp xếp:

```python
allowed_sort_columns = {"created_at", "total_amount", "status"}
sort_column = requested_sort if requested_sort in allowed_sort_columns else "created_at"
query = f"SELECT id, status FROM orders ORDER BY {quote_identifier(sort_column)}"
cursor.execute(query)
```

`quote_identifier` ở đây đại diện cho hàm quote identifier đúng với database/driver; không tự viết bằng cách nối dấu nháy. Allowlist vẫn là lớp kiểm soát chính.

### 8.2. Raw SQL và ORM escape hatch

ORM có thể hỗ trợ query parameterization nhưng raw SQL API, dynamic query builder và stored procedure call vẫn cần review. Tìm các vị trí nối chuỗi, template SQL, `executeRaw`, `queryRaw`, string interpolation và thao tác tạo identifier động.

Stored procedure không tự động miễn nhiễm SQL injection nếu bên trong nó ghép dynamic SQL không an toàn. Kiểm tra cả application code và database routine.

### 8.3. Multi-tenant query context

Parameterization ngăn dữ liệu biến thành cú pháp SQL; nó không bảo đảm người dùng chỉ đọc dữ liệu tenant của mình. Tenant ID và row-level access cần được kiểm tra theo danh tính đã xác thực. Không tin tenant ID do client gửi mà không xác minh membership và quyền.

## 9. Connection pool và trạng thái session

Connection pool giữ các kết nối database đã mở để tái sử dụng, giảm chi phí handshake và xác thực. Nhưng kết nối được tái sử dụng giữa request có thể giữ trạng thái từ request trước nếu không reset đúng cách.

Trạng thái có thể tồn tại trong session:

- Transaction chưa commit hoặc rollback.
- Session variable, schema/search path hoặc role hiện hành.
- Temporary table, prepared statement và cursor.
- Isolation level, timezone hoặc query setting.
- Tenant context hoặc row-level security setting.
- Advisory lock hoặc session lock.

Rủi ro:

- Request của tenant A để lại session variable và request tenant B nhận lại connection đó.
- Transaction lỗi không được rollback, giữ lock hoặc dữ liệu chưa commit.
- Connection pool tái sử dụng connection đã bị database đóng hoặc hết hạn.
- Credential rotation không được cập nhật trong pool.
- Pool quá lớn gây cạn connection database; pool quá nhỏ gây queue và timeout.

### 9.1. Reset session state

Thiết kế pool cần có quy trình reset connection khi trả về pool hoặc trước khi cấp cho request mới. Cơ chế reset phụ thuộc driver và database; có thể gồm rollback transaction, reset role/session setting, xóa temporary state và xác minh connection còn hợp lệ.

Không chỉ gọi `close()` nếu API thực tế trả connection về pool thay vì đóng socket. Đọc tài liệu pool/driver và xác minh behavior. Nếu ứng dụng dùng tenant context trong session, phải bảo đảm context được đặt lại ở mọi lần mượn connection và không thể bị bỏ sót khi exception.

### 9.2. Pool sizing và timeout

Giới hạn pool theo số instance, số worker và connection budget của database. Đặt connection timeout, acquisition timeout, idle timeout, max lifetime và statement timeout phù hợp. Tránh retry vô hạn khi database quá tải vì có thể khuếch đại sự cố.

Pool metrics nên gồm active/idle connections, waiters, acquisition latency, timeout, validation failure, connection churn và số lần reconnect.

## 10. Driver protocol parsing và xử lý dữ liệu

Driver parse packet, row, column metadata, binary/text value và error response từ server. Database server thường là thành phần tin cậy trong kiến trúc, nhưng driver vẫn phải xử lý dữ liệu từ endpoint đã cấu hình, proxy, replica hoặc server có thể bị lỗi/cấu hình sai.

Rủi ro có thể gồm:

- Parser bug hoặc memory corruption trong native client.
- Response kích thước lớn làm cạn memory.
- Kiểu dữ liệu hoặc encoding không hợp lệ gây lỗi hoặc diễn giải sai.
- Error packet chứa nội dung nhạy cảm bị log nguyên dạng.
- Compression hoặc protocol extension tạo chi phí CPU/memory lớn.
- Deserialization của custom type hoặc plugin thực thi logic không an toàn.

Biện pháp:

- Dùng driver và native client được hỗ trợ, cập nhật bản vá.
- Đặt giới hạn response size, query time và memory ở ứng dụng/database khi có thể.
- Không bật custom deserializer hoặc extension từ nguồn không tin cậy.
- Kiểm tra encoding, timezone và kiểu dữ liệu ở ranh giới ứng dụng.
- Xử lý exception an toàn, không trả stack trace hoặc connection secret cho client cuối.
- Dùng sandbox/least privilege cho workload xử lý dữ liệu không tin cậy.

## 11. Failover, replica và endpoint discovery

Driver hoặc framework có thể hỗ trợ nhiều host, read replica, failover, load balancing hoặc service discovery. Khi kết nối chuyển sang endpoint khác, ứng dụng cần xác minh rằng endpoint mới thuộc trust boundary được phép.

Kiểm tra:

- Danh sách host/cluster có được quản lý từ nguồn tin cậy không?
- DNS SRV hoặc discovery record được xác thực và giám sát ra sao?
- Failover có giữ TLS hostname verification đúng không?
- Read replica có cùng classification và policy dữ liệu không?
- Credential có được gửi đến mọi host trong danh sách không?
- Driver có retry thao tác ghi sau khi mất kết nối không?
- Ứng dụng có phân biệt lỗi trước và sau khi transaction được commit không?

Retry một câu lệnh ghi khi không biết server đã commit hay chưa có thể tạo thao tác lặp hoặc dữ liệu không nhất quán. Dùng idempotency key, transaction strategy và xử lý trạng thái kết quả không xác định theo nghiệp vụ.

## 12. Driver dependency và software supply chain

Database driver thường là dependency trực tiếp hoặc bắc cầu. Một ORM có thể kéo theo driver, native binding, TLS library, compression library và authentication module. Lỗ hổng ở một dependency có thể ảnh hưởng nhiều ứng dụng.

Kiểm soát supply chain:

- Dùng package từ registry/repository được phê duyệt.
- Pin version và lock dependency graph cho build tái lập.
- Xác minh checksum/signature hoặc provenance theo hệ sinh thái hỗ trợ.
- Quét CVE và theo dõi advisory từ vendor/maintainer.
- Kiểm tra license, maintainer status và lịch sử phát hành.
- Ưu tiên phiên bản được hỗ trợ và có bản vá bảo mật.
- Tách quyền publish package khỏi quyền phê duyệt dependency.
- Không tải driver binary từ URL tùy ý trong quá trình chạy ứng dụng.
- Tạo SBOM và gắn driver version với artifact/container image được phát hành.

### 12.1. Native library và platform-specific artifact

Một package driver có thể tải binary khác nhau theo hệ điều hành, kiến trúc CPU hoặc runtime. Cần xác định artifact thực tế được cài trong production, không chỉ package version trong lockfile. Với native client, kiểm tra nguồn binary, checksum, chữ ký và cách cập nhật.

### 12.2. Version support và CVE

Không chỉ kiểm tra số lượng CVE. Đánh giá driver có còn được maintainer hỗ trợ, database engine version có tương thích và bản vá có thay đổi behavior không. Nếu chưa thể nâng cấp ngay, cần xác định mức phơi lộ, workaround được vendor khuyến nghị, owner và thời hạn loại bỏ ngoại lệ.

## 13. Driver configuration và secret rotation

Driver config thường được đặt ở nhiều lớp: code, environment variable, file, secret manager, ORM config, pool config và runtime option. Khi nhiều nguồn cùng tồn tại, cần xác định precedence rõ ràng.

Nguyên tắc:

- Có một nguồn cấu hình chuẩn cho mỗi môi trường.
- Validate hostname, port, TLS mode, timeout và authentication mode lúc khởi động.
- Fail startup nếu cấu hình bảo mật bắt buộc bị thiếu hoặc bị hạ cấp ngoài policy.
- Không để environment override không được kiểm soát vô hiệu hóa TLS hoặc đổi database host.
- Giữ secret tách khỏi non-secret configuration.
- Rotation phải cập nhật secret source, connection pool và worker đang chạy.
- Có kế hoạch chuyển tiếp credential cũ/mới nếu database hỗ trợ overlap.
- Audit thay đổi config và quyền đọc secret.

Không log toàn bộ DSN để debug. Nếu cần quan sát, log các trường đã allowlist như driver name/version, host đã chuẩn hóa, database logical name, TLS mode và error code; loại bỏ username nếu không cần và tuyệt đối che password/token/private key.

## 14. Timeout, retry và giới hạn tài nguyên

Driver và pool có thể có nhiều timeout khác nhau:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Authentication timeout.
- Connection acquisition timeout.
- Query/statement timeout.
- Socket read/write timeout.
- Idle timeout và max connection lifetime.

Không nhầm connect timeout với query timeout. Một truy vấn đã kết nối thành công vẫn có thể chạy lâu và tiêu thụ tài nguyên. Cần phối hợp timeout giữa application, driver, proxy và database để tránh request bị hủy ở một lớp nhưng tiếp tục chạy ở lớp khác.

Retry cần có giới hạn, backoff và jitter. Không retry lỗi xác thực hoặc lỗi cú pháp như thể đó là lỗi mạng tạm thời. Với thao tác ghi, xác định idempotency và transaction outcome trước khi retry.

## 15. Logging và observability của driver

Telemetry giúp xác định driver version, connection health và lỗi giao thức mà không làm lộ dữ liệu.

Các trường hữu ích:

- Driver name/version và runtime version.
- Logical database/service ID và environment.
- Connection attempt/success/failure, TLS mode và authentication method.
- Error code/SQLSTATE, timeout category và retry count.
- Pool active/idle/waiter metrics và connection latency.
- Query duration, rows affected hoặc query fingerprint theo policy.
- Reconnect, failover và endpoint change event.
- Certificate/hostname validation failure.
- Dependency advisory và artifact identity.

Không ghi query literal, result set, password, token, private key hoặc full connection string nếu không có nhu cầu và kiểm soát riêng. Error message từ driver có thể chứa hostname, username, SQL text hoặc path nội bộ; cần redact trước khi gửi đến client, log hoặc monitoring bên ngoài.

## 16. Những hiểu lầm thường gặp

- **“Dùng ORM là không thể có SQL injection.”** Raw query và dynamic identifier vẫn có thể không an toàn.
- **“TLS bật nghĩa là server đã được xác minh.”** Cần xác minh chain và hostname, không chỉ mã hóa.
- **“Connection string chỉ là cấu hình bình thường.”** Nó có thể chứa endpoint, credential và option nạp code/plugin.
- **“Driver là dependency nhỏ nên ít rủi ro.”** Driver xử lý network protocol và có thể chạy native code với quyền ứng dụng.
- **“Connection pool chỉ cải thiện hiệu năng.”** Pool có thể giữ session state, transaction và tenant context giữa request.
- **“Parameter binding dùng được cho table/column name.”** Parameter thường chỉ thay thế value; identifier cần allowlist và quoting phù hợp.
- **“Driver mới nhất luôn phù hợp.”** Cần phiên bản được hỗ trợ, tương thích và đã kiểm thử với runtime/database.
- **“Retry mọi lỗi kết nối là an toàn.”** Retry thao tác ghi có thể lặp side effect khi kết quả commit không xác định.
- **“Đóng connection nghĩa là đóng socket.”** Với pool, close có thể chỉ trả connection về pool.
- **“Chỉ cần quét package manifest.”** Native library và artifact runtime có thể bị bỏ sót.

## 17. Kiểm thử database driver có kiểm soát

Kiểm thử cần xác định ứng dụng, database engine, driver/runtime version, môi trường, test account, network path và các hành vi được phép. Không thử khai thác parser trên production hoặc dùng credential/dữ liệu thật ngoài phạm vi.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi application, database, cluster, driver, runtime và môi trường.
2. **Inventory dependency:** đọc manifest/lockfile/SBOM và xác minh native artifact được triển khai.
3. **Review connection config:** kiểm tra endpoint, port, precedence, secret source, plugin và option nhạy cảm.
4. **Xác minh TLS:** kiểm tra encryption, CA chain, hostname verification và hành vi khi certificate không hợp lệ trong staging.
5. **Review authentication:** xác minh principal, token lifetime, database grants và rotation behavior.
6. **Review query construction:** tìm raw SQL, dynamic identifier, interpolation và parameter binding.
7. **Kiểm tra pool:** xác minh reset transaction/session state, tenant context, credential refresh và pool limit.
8. **Kiểm tra failover:** dùng endpoint test để xác minh hostname, trust chain và retry behavior.
9. **Kiểm tra timeout/resource:** dùng query test có giới hạn và dữ liệu giả để xác minh timeout, cancellation và backpressure.
10. **Review logging:** tạo lỗi thử nghiệm vô hại và xác minh secret/SQL literal không bị lộ.
11. **Review supply chain:** kiểm tra advisory, provenance, checksum, support status và upgrade path.
12. **Retest:** xác minh cấu hình và runtime sau khắc phục.

Ưu tiên code review, dependency metadata và staging. Để xác minh TLS hostname check, dùng chứng thư thử nghiệm không khớp trong môi trường cô lập; không tắt verification trên production. Để xác minh query parameterization, dùng fixture và test case không phá hủy. Không cần đọc dữ liệu nhạy cảm hoặc cố tình làm hỏng database để chứng minh một vấn đề cấu hình.

## 18. Ghi nhận phát hiện và ưu tiên xử lý

Một finding driver nên ghi ứng dụng, driver/runtime version, database engine, connection target, TLS/auth mode, query path hoặc pool behavior liên quan, bằng chứng và owner. Che connection string, secret, SQL literal và dữ liệu cá nhân.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Driver hết hỗ trợ hoặc có CVE nghiêm trọng | RCE, DoS hoặc lộ dữ liệu tùy lỗ hổng | Nâng phiên bản được vendor hỗ trợ và kiểm thử tương thích |
| TLS verification bị tắt | Kết nối đến database giả mạo | Bật xác minh CA và hostname |
| Password nằm trong DSN/log | Lộ credential | Secret manager, redact và rotation |
| Connection string do user kiểm soát | SSRF hoặc kết nối đến host ngoài scope | Allowlist destination và giới hạn egress |
| Raw SQL nối input | SQL injection | Prepared statement và allowlist identifier |
| Pool không reset session | Rò rỉ tenant context hoặc transaction state | Reset/validate connection trước khi reuse |
| Plugin/auth module không rõ nguồn | Thực thi code hoặc đánh cắp credential | Allowlist, pin và verify artifact |
| Retry ghi không idempotent | Thực hiện thao tác lặp | Idempotency và xử lý commit outcome |
| Log chứa query/secret | Rò rỉ dữ liệu và credential | Redaction, query fingerprint và access control |

Ưu tiên dựa trên quyền của database principal, mức nhạy cảm dữ liệu, khả năng tiếp cận endpoint, mức phơi lộ của driver và số ứng dụng dùng chung dependency. Một lỗ hổng trong driver được dùng bởi nhiều service có thể tạo phạm vi ảnh hưởng lớn hơn một cấu hình cục bộ.

## 19. Ví dụ: driver trong dịch vụ SaaS đa tenant

Một API backend dùng ORM và PostgreSQL driver để truy cập database production. Ứng dụng có connection pool dùng chung giữa nhiều request và lưu tenant context trong session setting để hỗ trợ row-level security.

Review phát hiện:

| Thành phần | Quan sát | Hành động cần xác minh |
|---|---|---|
| Driver dependency | Version được khai báo qua ORM | Đối chiếu artifact runtime và advisory |
| Connection string | Host và TLS mode lấy từ environment | Validate endpoint và chặn override không được phép |
| Credential | Password lấy từ secret manager | Kiểm tra rotation và pool refresh |
| TLS | Kết nối được mã hóa | Xác minh CA chain và hostname verification |
| Query | Có raw SQL cho báo cáo | Kiểm tra parameter binding và identifier allowlist |
| Connection pool | Tái sử dụng session | Reset transaction và tenant context khi trả connection |
| Logging | Có log lỗi driver | Redact DSN, SQL literal và token |

Nhóm tạo hai tenant thử nghiệm và request có dữ liệu giả. Họ xác minh connection được cấp cho tenant B không giữ session setting của tenant A, TLS từ chối chứng thư sai hostname, query parameter được bind đúng và secret không xuất hiện trong log. Sau đó nhóm kiểm tra rotation trong staging, xác minh pool loại bỏ connection cũ và đối chiếu driver version với SBOM của artifact phát hành.

## 20. Theo dõi thay đổi database driver

Driver surface thay đổi khi nâng runtime, ORM, package, native client, authentication plugin, database engine hoặc connection configuration. Cần theo dõi:

- Driver hoặc native library mới được thêm vào dependency graph.
- Driver version hết hỗ trợ hoặc có security advisory.
- Thay đổi package source, registry, checksum hoặc build provenance.
- Connection string, endpoint, TLS mode hoặc authentication option thay đổi.
- Thay CA bundle, client certificate hoặc authentication plugin.
- Pool size, timeout, retry và failover policy thay đổi.
- Raw SQL hoặc ORM escape hatch mới xuất hiện.
- Session reset, tenant context hoặc transaction behavior thay đổi.
- Log format hoặc telemetry thêm trường nhạy cảm.
- Driver artifact trong container khác với lockfile hoặc SBOM.

Có thể tích hợp dependency scan, SBOM diff, lockfile review, static analysis query construction và test connection vào CI/CD. Thay đổi TLS verification, endpoint hoặc plugin cần review bổ sung. Với nâng cấp driver, kiểm thử tương thích protocol, authentication, type mapping, pool, failover và performance trước khi rollout rộng.

Chỉ số hữu ích:

- Tỷ lệ ứng dụng có driver inventory và owner.
- Tỷ lệ driver đang dùng phiên bản được hỗ trợ.
- Số advisory chưa xử lý theo mức độ và thời gian tồn tại.
- Tỷ lệ kết nối production bật TLS và hostname verification.
- Số connection string chứa secret hoặc option không được phê duyệt.
- Tỷ lệ query path dùng parameter binding.
- Số pool/session reset failure và tenant context incident.
- Tỷ lệ artifact runtime khớp SBOM/lockfile.
- Số lỗi TLS, authentication và failover bất thường.

## 21. Checklist database driver review

- [ ] Đã inventory driver trực tiếp, transitive, ORM adapter và native client chưa?
- [ ] Version, source, checksum/provenance, support status và owner đã rõ chưa?
- [ ] Runtime artifact có khớp lockfile/SBOM và dependency policy không?
- [ ] Connection string có được parse bằng API chuẩn và validate theo allowlist không?
- [ ] Host/port, DNS, failover target và egress path có thuộc scope được phê duyệt không?
- [ ] Secret được tách khỏi config và lấy từ secret manager/workload identity chưa?
- [ ] TLS encryption, CA validation và hostname verification có được bật không?
- [ ] Có fallback plaintext hoặc option tắt certificate validation không?
- [ ] Authentication plugin, socket factory và native library có nguồn tin cậy không?
- [ ] Query dùng prepared statement/parameter binding cho value chưa?
- [ ] Dynamic table/column/order identifier có allowlist và quoting phù hợp không?
- [ ] Raw SQL và ORM bypass API có được review không?
- [ ] Database principal có least privilege và tenant authorization độc lập không?
- [ ] Connection pool reset transaction, session variable, role và tenant context trước reuse không?
- [ ] Pool size, timeout, retry, cancellation và failover có giới hạn không?
- [ ] Driver error/log không lộ password, token, DSN hoặc SQL literal nhạy cảm không?
- [ ] Dependency advisory, patch và upgrade path có owner không?
- [ ] Kiểm thử dùng staging, test account, dữ liệu giả và endpoint được phê duyệt chưa?
- [ ] Sau nâng cấp đã retest TLS, auth, query, pool, failover và telemetry chưa?

## Kết luận

Database driver là lớp kết nối có quyền truy cập mạng, credential và dữ liệu của ứng dụng. Khi kiểm kê driver cùng native dependency, quản lý connection string và secret, xác minh TLS đầy đủ, dùng parameter binding, reset connection pool, giới hạn retry/tài nguyên và theo dõi nguồn cung ứng phần mềm, đội ngũ có thể giảm nguy cơ SQL injection, giả mạo endpoint, rò rỉ credential, lẫn trạng thái giữa tenant và khai thác lỗ hổng từ driver.
