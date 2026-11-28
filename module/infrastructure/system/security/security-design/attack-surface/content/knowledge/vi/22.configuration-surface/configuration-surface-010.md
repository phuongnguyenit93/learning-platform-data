# Logging setting: kiểm kê và bảo vệ cấu hình ghi nhật ký

**Logging setting** là tập hợp cấu hình quyết định ứng dụng ghi nhận sự kiện nào, ở mức chi tiết nào, theo định dạng nào, gửi đến đâu, giữ trong bao lâu và ai được phép xem hoặc thay đổi các bản ghi đó. Các setting thường gồm log level, logger namespace, appender/sink, formatter, field selection, redaction, sampling, retention, rotation, buffering, transport, access policy và dynamic reload.

Trong quản lý bề mặt tấn công, **logging configuration surface** gồm nguồn cấu hình tĩnh và runtime, API/console quản trị, logger hierarchy, thư viện logging, agent/sidecar, file hoặc stdout, collector, message broker, SIEM, storage, dashboard và quyền truy cập log. Một thay đổi logging có thể làm lộ token/PII, chuyển log đến đích ngoài, tắt dấu vết bảo mật, làm tăng tải hoặc khiến bằng chứng bị mất. Quyền sửa logging setting vì vậy có thể ảnh hưởng trực tiếp đến khả năng phát hiện, điều tra và chứng minh sự kiện.

Logging phục vụ nhiều mục đích khác nhau: chẩn đoán vận hành, theo dõi ứng dụng, phát hiện bảo mật, audit và tuân thủ. Không nên gộp tất cả thành một luồng có cùng quyền, retention và nội dung. Debug log có thể chứa payload chi tiết; audit log cần tính toàn vẹn và kiểm soát thay đổi; security event cần khả năng cảnh báo và lưu giữ phù hợp. Một cấu hình tiện lợi cho developer có thể không an toàn trong production.

## 1. Logging setting trong bề mặt tấn công cấu hình

Logging ghi lại sự kiện trong vòng đời ứng dụng và hạ tầng. Cấu hình logging quyết định tín hiệu nào được tạo, mức độ chi tiết, nơi lưu và thời gian tồn tại. Cấu hình sai có thể khiến hệ thống không ghi lại hành vi quan trọng hoặc ghi quá nhiều dữ liệu nhạy cảm.

Các setting thường gặp:

- Log level theo ứng dụng, module, package hoặc class.
- Logger hierarchy, inheritance, filter và category.
- Output destination: stdout/stderr, file, syslog, collector, broker hoặc cloud logging service.
- Formatter: plain text, JSON, key-value hoặc schema chuẩn.
- Field inclusion/exclusion, masking, redaction và tokenization.
- Sampling, rate limit, deduplication và event aggregation.
- Rotation, retention, compression, archival và deletion.
- Buffer size, flush interval, retry, backpressure và disk quota.
- Transport, TLS, certificate, authentication và endpoint.
- Access control cho log viewer, export, query và administration.
- Dynamic reload, remote configuration, emergency debug và temporary override.

Một attacker có quyền sửa logging setting có thể giảm log level, tắt logger bảo mật, thay collector endpoint, giảm retention, bật payload logging hoặc sửa redaction rule. Ngược lại, cấu hình debug quá rộng có thể ghi password, session cookie, authorization header, dữ liệu cá nhân hoặc nội dung request vào nơi nhiều người có quyền đọc.

### 1.1. Logging không chỉ là log level

Chỉ kiểm tra `INFO` hay `DEBUG` là chưa đủ. Log level quyết định mức độ sự kiện được phát ra, nhưng destination, field, formatter, redaction, retention và access policy quyết định dữ liệu nào được lưu và ai có thể truy cập. Một ứng dụng ở `INFO` vẫn có thể làm lộ secret nếu logger ghi toàn bộ object; một ứng dụng ở `DEBUG` có thể an toàn hơn trong staging nếu dữ liệu đã được giả lập và redaction đầy đủ.

### 1.2. Phân biệt operational log, security event và audit log

| Loại log | Mục đích | Yêu cầu chính |
|---|---|---|
| Operational/application log | Chẩn đoán lỗi, latency, trạng thái xử lý | Tính hữu ích, context, sampling và redaction |
| Security event | Phát hiện đăng nhập bất thường, policy denial, privilege change | Trường chuẩn hóa, alert, integrity và thời gian gần thực |
| Audit log | Chứng minh ai thực hiện hành động nào và kết quả | Actor attribution, before/after, retention và chống sửa/xóa |
| Access log | Ghi nhận request/response metadata | Correlation, minimization và hạn chế payload |
| Trace/telemetry | Theo dõi luồng qua nhiều service | Trace context, sampling và bảo vệ attribute |

Các loại này có thể dùng chung hạ tầng thu thập nhưng cần policy riêng. Không để thao tác đổi log level ứng dụng có thể vô hiệu hóa audit trail bắt buộc. Audit quản trị logging nên được ghi ở control plane hoặc hệ thống độc lập với sink mà operator đang thay đổi.

## 2. Kiến trúc logging và trust boundary

Một luồng logging thường bắt đầu từ thư viện logger trong process, đi qua formatter/filter, được ghi vào stdout hoặc file, sau đó agent/sidecar thu thập và chuyển đến collector, broker hoặc dịch vụ log tập trung. Từ đó dữ liệu được parse, enrich, index, lưu trữ, cảnh báo và hiển thị cho người dùng có quyền.

```mermaid
flowchart LR
    A[Application / service] --> B[Logger and level policy]
    B --> C[Formatter / redaction / filter]
    C --> D[stdout, file or local buffer]
    D --> E[Agent / sidecar]
    E --> F[Authenticated transport]
    F --> G[Collector / broker]
    G --> H[Parsing and enrichment]
    H --> I[SIEM / log storage]
    I --> J[Search, alert and investigation]
    K[Admin / config control plane] --> B
    K --> L[Independent config audit]
```

Các trust boundary cần xác định:

- Từ application code và user-controlled input đến logger.
- Từ logger đến formatter/filter và local output.
- Từ host/container đến agent/sidecar.
- Từ agent đến collector qua network.
- Từ collector đến storage, SIEM và dashboard.
- Từ operator/config service đến logging setting đang chạy.
- Từ người xem log đến dữ liệu nhạy cảm và chức năng export.
- Từ audit system đến người có quyền thay logging configuration.

Mỗi boundary cần xác định identity, quyền, encryption, integrity, failure behavior và audit. Không giả định log được bảo vệ chỉ vì collector nằm trong mạng nội bộ; workload, agent, network route hoặc dashboard vẫn có thể bị xâm phạm.

## 3. Kiểm kê logging configuration surface

Inventory cần ghi nhận cả setting của ứng dụng lẫn hệ thống thu thập/lưu trữ. Một service có thể dùng nhiều logger framework, nhiều sink và nhiều override source. Một collector có thể nhận log từ nhiều tenant hoặc môi trường.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Service | Application, component, environment, owner | Log thuộc workload nào? |
| Logger | Framework, version, namespace, hierarchy | Logger nào tạo event? |
| Level | Default, per-package level, dynamic level | Ai có thể tăng/giảm độ chi tiết? |
| Filter | Include/exclude, sampling, rate limit | Sự kiện nào bị bỏ qua? |
| Formatter | Text/JSON/schema, timestamp, encoding | Log được serialize thế nào? |
| Fields | Request ID, user ID, tenant, IP, payload | Field nào được ghi? |
| Redaction | Secret/PII rules, patterns, coverage | Dữ liệu nào được che? |
| Sink | stdout, file, syslog, collector, cloud service | Log được gửi đến đâu? |
| Transport | TLS, identity, certificate, retry | Kênh chuyển log được bảo vệ ra sao? |
| Buffer | Queue, disk, memory, flush interval | Khi collector lỗi, log được giữ thế nào? |
| Storage | Index, bucket, region, encryption, backup | Log lưu ở đâu? |
| Retention | TTL, rotation, archive, legal hold | Log tồn tại bao lâu? |
| Access | Viewer, query, export, admin roles | Ai đọc hoặc thay đổi log? |
| Dynamic config | API, remote config, file reload, feature flag | Cấu hình đổi khi nào và bằng cách nào? |
| Audit | Actor, before/after, revision, approval | Có truy vết thay đổi không? |
| Lifecycle | Review, expiry, deprecation, owner | Setting còn cần thiết không? |

### 3.1. Nguồn phát hiện

Kết hợp code/config search, logger framework configuration, environment manifest, container entrypoint, deployment chart, ConfigMap, sidecar/agent policy, cloud logging settings, SIEM pipeline, storage lifecycle, IAM, dashboard role và audit log. Kiểm tra cả cấu hình mặc định trong code, file local, environment variable, command-line option và remote override.

Không chỉ tìm file `log4j`, `logback`, `logging.yaml` hoặc `serilog`. Logger có thể được cấu hình trong code, framework settings, environment, platform agent, service mesh, cloud console hoặc runtime management API. Cần quan sát effective logging configuration mà process thực sự dùng.

## 4. Log level và logger hierarchy

Log level phân loại mức độ nghiêm trọng hoặc chi tiết của event. Tên và semantics phụ thuộc framework, nhưng thường có các mức như TRACE, DEBUG, INFO, WARN, ERROR và FATAL. Một số logger có hierarchy theo namespace/package; child logger có thể kế thừa parent level hoặc override riêng.

Các rủi ro:

- Hạ level quá thấp khiến event bảo mật không được ghi hoặc bị filter.
- Tăng DEBUG/TRACE toàn hệ thống khiến payload, token hoặc dữ liệu cá nhân xuất hiện.
- Override child logger có thể vô tình bật verbose cho thư viện chứa request/credential.
- Logger riêng cho authentication/audit bị disable trong khi application log vẫn hoạt động.
- Mức log khác nhau giữa replica làm điều tra không nhất quán.

### 4.1. Baseline theo môi trường

Dev/test có thể dùng log chi tiết hơn với dữ liệu giả; staging cần gần với production nhưng phải giới hạn dữ liệu; production cần level được owner phê duyệt, không ghi payload nhạy cảm mặc định và giữ security event bắt buộc. Không copy cấu hình debug của staging sang production mà không review.

### 4.2. Dynamic log level

Dynamic level giúp tăng chi tiết cho một component trong thời gian ngắn. Chỉ cho phép operator được phân quyền thay đổi namespace cụ thể; giới hạn scope, thời gian và mức cao nhất; yêu cầu reason/ticket; cảnh báo khi bật; tự động hoàn nguyên; và audit before/after. Không cung cấp endpoint unauthenticated để thay level. Không để một request header hoặc query parameter của người dùng bật debug toàn process.

### 4.3. Security event không phụ thuộc log level tùy ý

Các sự kiện như privilege change, authentication failure, policy denial, secret access và admin action có thể cần ghi qua audit/security channel độc lập. Không để một thay đổi level của application logger làm mất những event bắt buộc. Nếu log pipeline không khả dụng, xác định rõ buffer, fallback hoặc alert; không âm thầm bỏ toàn bộ audit.

## 5. Logger namespace, module và category

Logger hierarchy giúp điều chỉnh chi tiết theo module. Nhưng cấu hình theo wildcard như `com.company.*=DEBUG` có thể mở rộng phạm vi hơn dự kiến, đặc biệt khi thư viện bên thứ ba dùng cùng namespace hoặc khi package được đổi tên.

Kiểm soát:

- Dùng allowlist namespace cụ thể cho dynamic override.
- Giới hạn level tối đa theo môi trường và classification.
- Kiểm tra inheritance và thứ tự precedence giữa root/child logger.
- Ghi nhận logger bị disable hoặc additivity bị thay đổi.
- Không để config key do client tạo quyết định tên logger tùy ý.
- Review thay đổi namespace khi nâng framework hoặc dependency.
- Đảm bảo logger security/audit có sink và policy riêng.

Nếu logger có additivity, một event có thể được gửi đến cả child sink và root sink, gây duplicate hoặc chuyển dữ liệu sang destination ngoài dự kiến. Cần kiểm tra đường truyền thực tế, không chỉ một appender trong file cấu hình.

## 6. Formatter, structured logging và schema

Structured logging lưu event dưới dạng các field có kiểu, thường là JSON hoặc key-value. Cách này giúp search, alert và correlation tốt hơn, nhưng cần schema ổn định và kiểm soát field. Plain text dễ đọc nhưng khó parse, dễ gặp log injection và có thể làm mất ranh giới giữa metadata với nội dung user-controlled.

Một event có thể gồm:

- Timestamp UTC và clock source.
- Severity, event name, logger/category và service version.
- Environment, region, host/container/workload identity.
- Request ID, trace ID, span ID và correlation ID.
- Actor/principal ID đã được giảm thiểu dữ liệu.
- Tenant/project reference theo policy.
- Action, resource reference, result và reason code.
- Error class/code, latency và outcome.

### 6.1. Schema versioning

Định nghĩa schema/version cho event quan trọng. Tránh đổi tên field hoặc kiểu dữ liệu mà không kiểm tra parser, alert và dashboard. Dùng field allowlist thay vì serialize toàn bộ request, response hoặc object. Unknown field cần được xử lý theo policy để tránh log chứa dữ liệu mới ngoài dự kiến.

### 6.2. Timestamp và correlation

Dùng timestamp chuẩn hóa, đồng bộ thời gian và ghi rõ event time so với ingestion time nếu pipeline có buffering. Correlation ID giúp nối event giữa nhiều service nhưng không nên chứa token hoặc dữ liệu có thể đoán/giả mạo. Trace context từ client cần được validate và giới hạn kích thước; không dùng trace ID làm identity hoặc authorization evidence.

### 6.3. Encoding và multiline

Định nghĩa encoding rõ ràng, thường là UTF-8. Với plain text, sanitize CR/LF và control character trong dữ liệu user-controlled để tránh log forging. Với JSON, dùng serializer chuẩn thay vì ghép chuỗi thủ công; đảm bảo escaping và giới hạn kích thước field.

## 7. Secret, PII và redaction

Log là một nguồn rò rỉ phổ biến vì nó thường được gửi đến nhiều hệ thống và nhiều nhóm có quyền đọc. Không ghi password, API key, bearer token, session cookie, private key, connection string hoặc secret value. Dữ liệu cá nhân và dữ liệu nghiệp vụ nhạy cảm cần được giảm thiểu theo purpose.

Các biện pháp:

- Dùng allowlist field/event thay vì log toàn bộ object.
- Redact authorization header, cookie, token, password và secret field trước khi serialize.
- Mask hoặc pseudonymize identifier khi không cần danh tính trực tiếp.
- Không ghi request/response body mặc định; chỉ bật có kiểm soát trong test với dữ liệu giả.
- Áp dụng redaction ở application layer trước khi log rời process.
- Có lớp kiểm tra bổ sung ở collector để phát hiện pattern secret/PII.
- Kiểm tra cả exception, stack trace, SQL parameters, URL query và diagnostic dump.
- Giới hạn quyền đọc log và export log theo classification.
- Test redaction với biến thể encoding, nested JSON, multiline và custom field.

### 7.1. Redaction không phải chỉ thay chuỗi phổ biến

Regex đơn giản có thể bỏ sót token ở field mới, header viết hoa/thường khác nhau, nested object hoặc dữ liệu được encode. Dùng schema-aware redaction và secret classification; kiểm thử false negative/false positive. Redaction nên chạy trước khi dữ liệu được ghi ra file/stdout để tránh secret tồn tại trong local disk hoặc container log.

### 7.2. Hashing và pseudonymization

Hash identifier có thể hỗ trợ correlation nhưng hash không tự động làm dữ liệu anonymous, đặc biệt với giá trị có entropy thấp hoặc dễ đoán. Nếu cần ổn định theo tenant, dùng keyed HMAC hoặc tokenization với key được bảo vệ; giới hạn người có thể liên kết lại. Không dùng unsalted hash cho email, số điện thoại hoặc account ID như một biện pháp ẩn danh đủ mạnh.

### 7.3. Exception và stack trace

Exception có thể chứa SQL, URL, file path, request data hoặc credential. Trả error code an toàn cho client; log stack trace ở sink có quyền hạn phù hợp và redaction. Không đưa exception message không kiểm soát vào response hoặc alert công khai.

## 8. User-controlled input và log injection

Log thường chứa username, URL, header, filename, search term hoặc nội dung do user gửi. Nếu ghi trực tiếp vào plain text, ký tự CR/LF hoặc control character có thể tạo dòng giả, làm sai parser hoặc che giấu sự kiện.

Kiểm soát:

- Dùng structured logger và serializer chuẩn.
- Escape hoặc encode control character theo format.
- Giới hạn chiều dài field và tổng event size.
- Không dùng user input làm logger name, file path hoặc routing key.
- Tách field user-controlled khỏi metadata tin cậy.
- Không parse message text bằng regex mong manh để suy ra actor/severity.
- Kiểm tra downstream parser có xử lý multiline, Unicode và malformed JSON an toàn.
- Chặn log event chứa nested object hoặc payload quá lớn.

Log injection có thể làm giả sự kiện authentication success/failure, chèn nội dung điều khiển terminal hoặc làm parser hiểu sai trường. Structured logging giảm rủi ro nhưng không thay thế giới hạn field và kiểm thử downstream.

## 9. Sink, destination và data routing

Logging sink quyết định log đi đâu. Một service có thể ghi đồng thời ra stdout, file, syslog, collector, cloud logging API và vendor telemetry. Thay sink có thể chuyển dữ liệu ra ngoài hoặc làm mất log khỏi hệ thống giám sát.

Inventory destination cần có:

- Tên dịch vụ, owner, account/project và region.
- Data classification và loại event được gửi.
- Endpoint/domain, port, protocol và network path.
- Workload identity, API credential hoặc certificate.
- Encryption in transit/at rest và key ownership.
- Retention, backup, replication và deletion policy.
- Access roles, query/export permission và vendor/subprocessor.
- Failover destination và behavior khi sink lỗi.

### 9.1. Destination allowlist

Không cho runtime setting thay collector URL tùy ý. Dùng allowlist endpoint, TLS hostname verification, egress firewall và policy theo environment. Nếu cần đổi vendor/region, yêu cầu approval, privacy/security review và kiểm tra data residency. Không đưa credential vào URL hoặc query string.

### 9.2. Multi-sink và duplicate routing

Kiểm tra logger additivity, fan-out, sidecar routing và collector pipeline. Một event có thể được gửi đến nhiều sink, kể cả sink debug hoặc vendor analytics. Mỗi đường cần được khai báo và phê duyệt; không giả định việc xóa một appender đã ngừng mọi bản sao.

### 9.3. Tenant routing

Trong hệ thống multi-tenant, log có thể được partition theo tenant hoặc chỉ dùng một index chung với access filter. Tenant context phải được lấy từ nguồn xác minh; không tin tenant ID trong log message do client tự gửi. Kiểm tra query isolation, export permission và cache để tránh người dùng tenant này xem log tenant khác.

## 10. Transport và xác thực log collector

Log có thể đi qua network, message broker hoặc agent. Bảo vệ transport giúp ngăn nghe lén và sửa dữ liệu trên đường truyền, nhưng cần xác thực cả agent lẫn collector.

Các nguyên tắc:

- Dùng TLS với certificate validation và hostname verification.
- Dùng workload identity, mTLS hoặc token ngắn hạn có scope phù hợp.
- Tách credential theo application/environment; không dùng shared key toàn tổ chức nếu có thể.
- Hạn chế egress đến collector/broker đã đăng ký.
- Xác minh broker topic/queue ACL và tenant binding.
- Rotate certificate/token và thu hồi identity khi agent bị xâm phạm.
- Chống replay hoặc duplicate khi pipeline yêu cầu; dùng event ID/sequence phù hợp.
- Không fallback sang plaintext khi TLS lỗi.
- Theo dõi certificate expiry, authentication failure và destination drift.

## 11. Buffering, retry và failure behavior

Collector có thể tạm thời không khả dụng. Agent/logger cần quyết định buffer ở memory hay disk, retry ra sao, giới hạn hàng đợi và xử lý khi đầy. Nếu không có policy, log có thể bị mất, ứng dụng bị treo hoặc disk đầy.

Các lựa chọn cần thiết kế:

- Buffer size, disk quota, flush interval và max event size.
- Retry/backoff/jitter và connection timeout.
- Queue overflow: drop, block, sample hoặc spool to disk.
- Priority giữa audit/security event và debug/operational log.
- Behavior khi local disk gần đầy hoặc permission lỗi.
- Dead-letter queue và cách replay event.
- Duplicate handling và idempotency ở collector.
- Cảnh báo khi drop count, buffer age hoặc delivery lag vượt ngưỡng.

Không để debug log chiếm hết buffer làm mất security event. Có thể dùng queue/channel riêng hoặc reserved capacity cho audit/security. Không block request path vô thời hạn vì logging sink chậm; nhưng cũng không được âm thầm bỏ audit bắt buộc. Chọn failure mode theo loại event và yêu cầu dịch vụ.

## 12. Sampling, rate limit và event filtering

Sampling giảm chi phí và volume nhưng có thể bỏ mất sự kiện quan trọng. Filter sai có thể loại toàn bộ authentication failure, permission denial hoặc admin change.

Nguyên tắc:

- Không sample tùy tiện audit/security event bắt buộc.
- Sampling trace/diagnostic theo policy, có thể ưu tiên error và latency cao.
- Giới hạn log lặp để tránh flooding nhưng giữ counter/summary.
- Đặt quota theo service/tenant và theo severity.
- Ghi metadata cho biết event đã bị sample hoặc drop.
- Review filter rule và test với event fixture.
- Cảnh báo khi volume thay đổi đột ngột hoặc một category biến mất.
- Bảo vệ filter config bằng RBAC/approval tương đương log level.

Một attacker có thể cố ý tạo log flood để lấp buffer hoặc che sự kiện. Rate limit cần chống abuse nhưng không nên khiến security event từ một principal bị bỏ qua hoàn toàn; có thể dùng aggregation, counter và high-priority channel.

## 13. Retention, rotation, archive và deletion

Retention cân bằng nhu cầu điều tra, chi phí, privacy và yêu cầu lưu giữ. Giữ log quá ngắn làm mất bằng chứng; giữ quá lâu làm tăng phạm vi dữ liệu bị lộ và có thể vi phạm chính sách.

Mỗi loại log cần xác định:

- Retention period và cơ sở phê duyệt.
- Hot/warm/cold storage và archive tier.
- Rotation theo thời gian hoặc kích thước.
- Compression và encryption.
- Backup/replication region và account.
- Legal hold hoặc investigation hold.
- Deletion workflow và bằng chứng xóa.
- Quyền gia hạn retention và audit thay đổi.

### 13.1. Rotation an toàn

File rotation cần xử lý atomic rename, file permission, ownership và reopen logger. Không để file mới có quyền rộng hơn file cũ; không để symlink hoặc path override chuyển log sang vị trí không được phép. Kiểm tra logrotate/agent coordination để tránh mất hoặc duplicate event.

### 13.2. Retention khác nhau theo loại log

Debug log thường cần retention ngắn; audit/security event có thể cần retention dài hơn theo policy. Không dùng một TTL cho mọi loại. Khi legal hold áp dụng, phải ngăn deletion đúng scope nhưng vẫn giới hạn ai có thể truy cập.

### 13.3. Deletion và bản sao

Xóa index không nhất thiết xóa archive, backup, replica, local spool hoặc export. Inventory tất cả bản sao và định nghĩa deletion propagation. Nếu không thể xóa ngay do immutable retention/legal hold, ghi rõ lý do, thời điểm hết hạn và quyền truy cập trong thời gian giữ.

## 14. Access control cho log data

Log có thể chứa dữ liệu nhạy cảm và dấu vết hoạt động nội bộ. Quyền xem log cần được giới hạn theo role, service, tenant, classification và purpose. Quyền quản trị logging setting khác quyền đọc log; không cấp cả hai mặc định.

Các vai trò tham khảo:

- **Log viewer:** đọc log thuộc service/environment được giao.
- **Security analyst:** truy vấn security event theo incident scope.
- **Auditor:** đọc audit record theo nhiệm vụ, không sửa nội dung.
- **Log operator:** quản lý pipeline, index và retention trong phạm vi.
- **Logging config editor:** thay level/filter/sink đã được giao.
- **Platform administrator:** quản lý identity/policy; quyền rất hạn chế.

Kiểm soát:

- Dùng SSO/MFA cho console và dashboard.
- Tách quyền search, view, export, delete, retention change và config edit.
- Giới hạn query theo tenant/service/region và data classification.
- Mask field nhạy cảm trong UI và API; unmask cần permission riêng.
- Kiểm soát export log và download archive.
- Ghi audit cho search nhạy cảm, export, share và permission change.
- Rà soát service account, vendor access và temporary access.
- Thu hồi quyền khi user/service offboard.

### 14.1. Search và query authorization

Không chỉ kiểm tra quyền mở dashboard. Query API, saved search, alert rule, export endpoint và direct index access đều phải enforce authorization. Không để người dùng sửa query DSL hoặc index name để vượt tenant filter. Saved query cần owner, visibility và scope rõ.

### 14.2. Log access là hành động nhạy cảm

Việc xem log có thể tiết lộ ai đăng nhập, hệ thống nào đang lỗi hoặc token bị vô tình ghi. Với investigation đặc biệt, có thể yêu cầu reason/ticket, time-bound elevation và audit truy vấn. Không để người có quyền xóa log cũng có thể xóa audit về chính hành động của họ.

## 15. Integrity, tamper resistance và audit

Log quan trọng cần có khả năng phát hiện sửa/xóa trái phép. Có thể dùng append-only storage, immutable retention, write-once policy, hash chaining, signed batch hoặc tách quyền giữa writer và administrator. Cơ chế cụ thể phụ thuộc nền tảng và threat model.

Nguyên tắc:

- Tách workload write log khỏi quyền delete/retention admin.
- Chuyển security/audit log đến account hoặc hệ thống độc lập khi phù hợp.
- Dùng immutable/WORM retention cho bằng chứng cần giữ.
- Bảo vệ signing key/hash anchor trong KMS/HSM hoặc dịch vụ riêng.
- Đồng bộ thời gian và ghi sequence/event ID để phát hiện gap.
- Ghi audit cho thay đổi log level, filter, sink, retention, access role và pipeline.
- Cảnh báo khi audit source bị disable, volume giảm bất thường hoặc log gap xuất hiện.
- Kiểm tra restore/verification để bảo đảm bằng chứng có thể sử dụng.

Hash hoặc signature không chứng minh nội dung log đúng nếu application đã bị xâm phạm trước khi tạo event. Integrity bảo vệ dữ liệu sau điểm thu thập; cần kết hợp endpoint security, trusted timestamp, source identity và monitoring.

## 16. Dynamic logging configuration và runtime override

Logging setting có thể được cập nhật qua file reload, remote config, admin API, feature flag hoặc orchestrator. Mỗi đường ghi cần identity, scope, validation, approval, expiry và audit.

Các kiểm soát:

- Chỉ định source of truth cho mỗi setting.
- Tách quyền read, edit, approve và publish.
- Giới hạn dynamic level theo logger namespace và mức cao nhất được phép.
- Chặn việc disable security/audit channel qua cấu hình thông thường.
- Validate sink endpoint, filter expression, retention và formatter schema.
- Dùng revision/ETag và atomic apply để tránh lost update.
- Có TTL cho debug override và tự động revert.
- Theo dõi effective config trên từng instance.
- Ghi audit độc lập trước/sau khi thay đổi.
- Kiểm tra lại sau restart, scale-out và redeploy.

### 16.1. Emergency debug

Emergency debug cần incident/ticket, owner, component scope, mức log tối đa, thời gian hết hạn và người phê duyệt. Trước khi bật, xác nhận redaction và sink có đủ quyền bảo vệ; giới hạn payload; cảnh báo khi bật; tự động hoàn nguyên; sau đó kiểm tra và xóa dữ liệu debug dư thừa theo policy. Không bật TRACE toàn bộ production chỉ để tìm một lỗi cụ thể.

### 16.2. Security invariant

Không cho runtime logging setting thông thường tắt audit bắt buộc, xóa log tập trung, thay collector sang destination chưa duyệt hoặc bỏ redaction secret. Nếu có exception hợp lệ, cần policy riêng, dual approval, thời hạn ngắn và kiểm soát bù; một số invariant không nên cho phép override.

## 17. Logging agent, sidecar và host configuration

Agent/sidecar có thể đọc file log, container stdout, journald hoặc event stream rồi gửi đến collector. Nó thường có quyền đọc nhiều workload và network egress; nếu bị chiếm, attacker có thể đọc log hoặc gửi dữ liệu đến nơi khác.

Kiểm soát:

- Chạy agent với identity và filesystem permission tối thiểu.
- Mount read-only log path khi có thể; không mount host root hoặc secret directory không cần.
- Giới hạn namespace/tenant mà agent có thể đọc.
- Pin và cập nhật agent image/version; kiểm tra signature/provenance.
- Bảo vệ config file, endpoint và credential của agent.
- Dùng TLS/mTLS và egress allowlist.
- Giới hạn CPU/memory/disk và buffer size.
- Không để agent có quyền sửa application config hoặc workload spec nếu không cần.
- Audit agent upgrade, config change và credential rotation.

Với Kubernetes, kiểm tra DaemonSet/sidecar service account, hostPath, privileged mode, hostPID/hostNetwork, RBAC và Secret mount. Với VM, kiểm tra systemd unit, file permission, local socket và log directory ownership.

## 18. Performance, cost và log flooding

Logging có thể ảnh hưởng latency, CPU, memory, disk và network. Debug level, stack trace, payload lớn hoặc synchronous sink có thể làm chậm request path. Attacker cũng có thể tạo request lỗi hàng loạt để gây log flood hoặc tăng chi phí ingestion.

Các biện pháp:

- Ưu tiên asynchronous logging có queue bounded và backpressure.
- Giới hạn event size, stack trace length và payload field.
- Dùng sampling/aggregation có policy để giảm duplicate event.
- Đặt rate limit theo source/tenant và cảnh báo khi vượt baseline.
- Giới hạn disk spool và kiểm tra disk pressure.
- Không chặn request vô thời hạn khi sink chậm.
- Bảo đảm security event có ưu tiên và không bị debug flood làm mất.
- Theo dõi ingestion cost, dropped event và delivery lag.
- Test tải với error burst và collector outage.

## 19. Logging trong môi trường multi-tenant và nhiều region

Log có thể chứa dữ liệu từ nhiều tenant, region và workload. Cần quyết định nơi lưu, ai được truy cập, cách partition và cách xử lý chuyển dữ liệu giữa region.

Nguyên tắc:

- Tenant context phải được xác minh từ workload/principal, không tin message field.
- Partition/index/namespace theo tenant hoặc áp authorization filter bắt buộc.
- Kiểm soát query, dashboard và export để tránh cross-tenant search.
- Chọn region theo data residency và contract.
- Không replicate log sang region/vendor chưa được phê duyệt.
- Tách encryption key/access policy theo data domain khi cần.
- Cân nhắc metadata leakage qua index name, filename và alert title.
- Rà soát vendor/subprocessor và retention ở mọi replica.

## 20. Kiểm thử logging setting có phạm vi

Kiểm thử cần xác định application, environment, logger, config source, collector, storage, dashboard và principal thuộc phạm vi. Dùng dữ liệu giả và test sink; không bật debug trên production hoặc gửi secret thật vào log để kiểm tra redaction.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với effective logger level, namespace, sink và agent config.
2. Kiểm tra quyền thay log level/filter/sink/retention bằng principal test.
3. Xác minh security/audit event vẫn được ghi khi application log level thay đổi.
4. Dùng canary token giả để kiểm tra redaction ở application, agent và collector.
5. Thử CR/LF, Unicode, control character và payload lớn để kiểm tra log injection/encoding.
6. Kiểm tra structured schema, timestamp, correlation ID và parser compatibility.
7. Xác minh TLS, certificate validation, workload identity và egress allowlist.
8. Kiểm tra tenant partition/query authorization và dashboard/export permission.
9. Mô phỏng collector outage, buffer full, retry và disk pressure.
10. Xác minh sampling/filter không loại security event bắt buộc.
11. Kiểm tra rotation, retention, archive, legal hold và deletion behavior.
12. Thử dynamic debug override có TTL, approval, alert và auto-revert trong staging.
13. Kiểm tra audit log của chính thay đổi logging được lưu độc lập.
14. Xác minh integrity/immutability và khả năng phát hiện log gap hoặc tampering.
15. Đối chiếu event phát ra, event collector nhận và event được lưu để phát hiện mất dữ liệu.

Không đưa credential thật vào log, không chuyển sink production sang endpoint bên ngoài và không xóa audit để chứng minh quyền. Dùng canary data, test tenant, isolated collector và principal trong phạm vi được duyệt.

## 21. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Operator token bị lộ | Có quyền đổi level/filter/sink | Tắt security event hoặc chuyển log sang destination khác |
| Debug bật toàn production | Không có TTL/redaction | Secret/PII bị ghi vào log và nhiều người có thể đọc |
| Sink endpoint do client nhập | Không allowlist/TLS validation | Log bị gửi đến attacker-controlled collector |
| Agent có quyền host rộng | Có thể đọc nhiều file/secret | Agent compromise dẫn đến thu thập dữ liệu vượt scope |
| Filter rule quá rộng | Không test security event | Authentication failure hoặc audit bị drop |
| Log access role quá rộng | Không tenant/field authorization | Người dùng xem log hoặc PII của hệ thống khác |
| Plain text user input | Không escape CR/LF/control character | Log forging và che giấu sự kiện |
| Buffer đầy do flood | Không priority/backpressure | Security event bị mất hoặc ứng dụng bị chậm |
| Retention bị giảm trái phép | Không audit/approval | Bằng chứng bị xóa trước khi điều tra |
| Audit cùng sink bị sửa | Operator có quyền xóa cả log quản trị | Không còn bằng chứng thay đổi logging config |
| Secret nằm trong exception | Redaction chỉ áp dụng cho message thông thường | Token/password lộ qua stack trace |
| Multi-tenant index dùng chung | Query filter không enforce | Cross-tenant log disclosure |

## 22. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Security/audit logger có thể bị disable | Mất khả năng phát hiện và bằng chứng | Tách channel, enforce invariant và audit độc lập |
| Dynamic DEBUG/TRACE không có expiry | Secret/PII bị ghi lâu dài | Scope hẹp, TTL, redaction, alert và auto-revert |
| Log destination không allowlist | Data exfiltration | Destination registry, TLS verification và egress control |
| Redaction chỉ dựa regex đơn giản | Secret lọt qua nested field/exception | Schema-aware redaction và canary tests |
| Formatter ghép chuỗi thủ công | Log injection/parser confusion | Structured serializer và control-character handling |
| Agent có quyền đọc host rộng | Compromise làm lộ log/secret nhiều workload | Least privilege, read-only mount và identity riêng |
| Sampling loại event nhạy cảm | Security event không đến SIEM | Protected event class và test filter rules |
| Retention quá ngắn hoặc không audit | Bằng chứng mất trước điều tra | Policy theo log class, approval và immutable archive |
| Log viewer có quyền export/delete rộng | Rò rỉ hoặc phá hủy bằng chứng | Tách search/view/export/delete và audit |
| Tenant filter chỉ ở UI | Cross-tenant log access | Enforce query authorization ở API/storage |
| Buffer overflow không cảnh báo | Mất log âm thầm | Bounded queue, drop metrics, priority và alert |
| Không có audit cho logging config | Không xác định actor thay đổi | Independent audit với before/after/revision |

Ưu tiên cao với quyền tắt security/audit, thay sink, giảm retention, bỏ redaction hoặc cấp quyền đọc/export log nhạy cảm. Debug setting cũng cần ưu tiên cao nếu ứng dụng ghi payload, token hoặc dữ liệu cá nhân.

## 23. Ví dụ logging policy

Ví dụ YAML sau mô tả baseline cho một API production. Các trường chỉ minh họa cấu trúc policy; framework và collector thực tế có schema riêng.

```yaml
logging_policy:
  application: orders-api
  environment: production
  owner_team: orders-platform
  logger:
    root_level: INFO
    allowed_dynamic_levels:
      - INFO
      - WARN
      - ERROR
    protected_categories:
      - security.audit
      - authentication.events
    protected_categories_disable: prohibited
  format:
    type: structured-json
    schema_version: 2
    timestamp: utc
    encoding: utf-8
  fields:
    allowlist:
      - event_name
      - severity
      - service
      - request_id
      - trace_id
      - outcome
      - error_code
    raw_request_body: prohibited
    authorization_header: prohibited
  redaction:
    secret_fields: required
    personal_data: policy-based
    exception_messages: sanitized
  destination:
    collector: approved-central-collector
    transport: tls
    certificate_validation: required
    egress_allowlist: required
  buffering:
    async: true
    queue_limit: policy-defined
    security_event_priority: high
  retention:
    application_log: policy-defined
    security_event: policy-defined
    audit_log: immutable-policy-defined
  access:
    viewer_scope: service-and-environment
    export_requires_approval: true
    delete_requires_separate_role: true
  dynamic_override:
    require_reason: true
    max_level: DEBUG
    max_duration_minutes: 30
    auto_revert: required
    audit_channel: independent
```

Metadata khai báo không tự chứng minh policy được enforce. Cần xác minh logger framework, runtime override API, collector, egress, storage retention và IAM thực tế. `max_level: DEBUG` là ngoại lệ có giới hạn thời gian; không cho phép bật TRACE hoặc log payload nếu policy không phê duyệt.

## 24. Ví dụ structured event và redaction

Ví dụ JSON sau minh họa event đăng nhập thất bại chỉ chứa metadata cần thiết:

```json
{
  "timestamp": "2026-11-28T10:15:30Z",
  "schema_version": 2,
  "severity": "WARN",
  "event_name": "authentication.failed",
  "service": "orders-api",
  "environment": "production",
  "request_id": "req-example-7f2a",
  "trace_id": "trace-example-91bd",
  "actor_ref": "pseudonymous-subject-42",
  "tenant_ref": "tenant-reference-18",
  "source_ip": "192.0.2.10",
  "reason_code": "invalid_credentials",
  "credential_value": "[REDACTED]"
}
```

Đây là dữ liệu minh họa. Không log password, token hoặc raw credential; IP và pseudonymous identifier vẫn có thể là dữ liệu cá nhân tùy ngữ cảnh. Chỉ giữ field cần cho detection/investigation và áp dụng retention/access policy tương ứng.

## 25. Vòng đời và quản lý thay đổi

Logging setting thay đổi khi thêm service, logger namespace, collector, field, dashboard, vendor hoặc yêu cầu điều tra. Một thay đổi nhỏ trong formatter có thể làm hỏng parser; một thay đổi retention có thể ảnh hưởng audit; một thay đổi redaction có thể làm lộ dữ liệu trên toàn hệ thống.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định service, log class, owner và mục đích.
2. **Phân loại:** xác định dữ liệu có thể xuất hiện và mức nhạy cảm.
3. **Thiết kế schema:** chọn field allowlist, formatter, timestamp và correlation.
4. **Thiết kế sink:** đăng ký destination, identity, transport và region.
5. **Thiết kế protection:** redaction, access, retention, integrity và backup.
6. **Thiết lập baseline:** log level theo environment và security event bắt buộc.
7. **Phê duyệt:** review thay đổi level, filter, sink, retention hoặc permission theo impact.
8. **Triển khai:** publish revision và xác minh từng instance/agent.
9. **Giám sát:** theo dõi volume, drop, latency, parser failure và data leakage signal.
10. **Rà soát:** kiểm tra quyền, field, retention, vendor và dynamic override định kỳ.
11. **Ngừng sử dụng:** thu hồi credential, xóa sink/agent và xử lý archive theo retention.

Các thay đổi cần kích hoạt review gồm đổi logger framework, nâng version, thêm field, bật debug, thêm destination, thay redaction, đổi retention, thêm dashboard/export role, đổi agent image hoặc thay region/vendor. Ngoại lệ cần owner, reason, scope, kiểm soát bù và expiry.

## 26. Checklist kiểm kê logging setting

- [ ] Đã liệt kê logger, framework, namespace, version và owner cho từng service.
- [ ] Đã xác định effective log level và hierarchy theo environment.
- [ ] Security event và audit channel được bảo vệ độc lập với log level tùy ý.
- [ ] Dynamic level change có RBAC, scope, reason, TTL, alert và auto-revert.
- [ ] Formatter/schema được version hóa; structured logging dùng serializer an toàn.
- [ ] Field được allowlist; không log raw request/response hoặc object toàn phần mặc định.
- [ ] Secret, token, cookie, password và PII được redaction trước khi ghi ra local sink.
- [ ] Exception, stack trace, SQL parameter và URL query được kiểm tra leakage.
- [ ] User-controlled input được escape/encode; có kiểm tra CR/LF và control character.
- [ ] Sink/destination có owner, allowlist, TLS validation, identity và egress policy.
- [ ] Agent/sidecar chạy least privilege, image được pin và mount được giới hạn.
- [ ] Buffer, retry, backpressure, disk quota và failure behavior được định nghĩa.
- [ ] Sampling/filter không loại security/audit event bắt buộc.
- [ ] Retention/rotation/archive/legal hold/deletion được quy định theo log class.
- [ ] Log storage được mã hóa và có access policy theo service/tenant/classification.
- [ ] Search, view, export, delete và config edit có quyền tách biệt.
- [ ] Audit log cho logging config được lưu độc lập và có before/after/revision.
- [ ] Integrity/immutability và phát hiện log gap/tampering được kiểm tra.
- [ ] Multi-tenant query/index isolation được enforce ở backend.
- [ ] Có alert cho debug bật, sink đổi, retention giảm, volume bất thường và drop event.
- [ ] Kiểm thử dùng canary data, test sink, test principal và môi trường được duyệt.
- [ ] Logging config, agent, credential và destination được rà soát khi offboard service.

## Kết luận

Logging setting quyết định tín hiệu bảo mật và vận hành nào được tạo, dữ liệu nào được ghi, nơi dữ liệu được gửi, thời gian lưu và ai có thể đọc hoặc thay đổi. Bề mặt tấn công gồm logger hierarchy, dynamic level, formatter, field, redaction, sink, agent, transport, buffer, sampling, retention, storage, dashboard và quyền quản trị. Cần phân tách operational log với security/audit event; dùng field allowlist và structured logging; redaction trước khi ghi; giới hạn destination; bảo vệ agent và transport; định nghĩa buffer/failure behavior; và kiểm soát access/retention/integrity. Dynamic debug phải có scope, approval, TTL và auto-revert; thay đổi logging cần audit độc lập. Khi effective config, event flow và quyền truy cập được kiểm kê xuyên suốt, tổ chức có thể duy trì khả năng quan sát mà không biến logging thành đường rò dữ liệu hoặc điểm mù cho điều tra bảo mật.
