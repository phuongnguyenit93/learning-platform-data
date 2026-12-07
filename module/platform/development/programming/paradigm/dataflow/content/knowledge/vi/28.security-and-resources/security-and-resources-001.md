# Ranh giới tin cậy của nguồn dữ liệu, cấu hình và nút mở rộng

Một network dataflow nối nhiều nguồn, processor, plugin và sink. Mỗi thành phần có thể do một nhóm khác phát triển, chạy với quyền khác nhau và nhận dữ liệu từ miền tin cậy khác nhau. Source bên ngoài có thể gửi payload không hợp lệ; file cấu hình có thể trỏ tới endpoint nguy hiểm; extension node có thể đọc secret hoặc làm cạn tài nguyên nếu runtime trao quá nhiều quyền.

Bảo mật của graph không chỉ nằm ở xác thực kết nối. Cần xác định **ranh giới tin cậy (trust boundary)** tại nơi dữ liệu, cấu hình, danh tính hoặc quyền thực thi đi từ miền này sang miền khác. Mỗi ranh giới cần quy tắc xác thực, kiểm tra, giới hạn quyền và ghi nhận hoạt động. Dữ liệu chưa được xác minh phải được xem là không đáng tin cậy, kể cả khi nó đã đi qua một component nội bộ.

Bài thuộc chương **Bảo mật và tài nguyên** của module **DATAFLOW_PROGRAMMING**. Nội dung xây dựng threat model cho dataflow; phân biệt control plane và data plane; bảo vệ source, packet và schema; quản lý cấu hình, secret, endpoint và đường dẫn; kiểm soát extension node và chuỗi cung ứng plugin; cô lập tenant; giới hạn tài nguyên; kiểm soát egress, audit và recovery. Ví dụ Java 17 minh họa kiểm tra packet ở ingress và đăng ký extension qua allowlist có contract rõ ràng.

## 1. Trust boundary trong một dataflow network

Trust boundary là điểm mà dữ liệu hoặc quyền đi qua một miền có mức tin cậy khác. Ranh giới có thể nằm:
- Giữa hệ thống của tổ chức và source bên ngoài.
- Giữa hai tenant trong cùng runtime.
- Giữa control plane quản lý graph và data plane xử lý packet.
- Giữa runtime và extension node do bên thứ ba cung cấp.
- Giữa ứng dụng và secret/configuration provider.
- Giữa process trong cluster và dịch vụ ở network khác.
- Giữa dữ liệu đã xác thực và dữ liệu chỉ mới được parse.

~~~mermaid
flowchart LR
    subgraph External["Miền bên ngoài"]
      S["External source"]
      C["Config / plugin package"]
    end
    subgraph Control["Control plane"]
      V["Identity + policy validation"]
      G["Approved graph configuration"]
      R["Extension registry"]
    end
    subgraph Data["Data plane"]
      I["Ingress boundary"]
      P["Processors"]
      Q[["Bounded connections"]]
      O["Output boundary"]
    end
    S --> I
    C --> V
    V --> G
    V --> R
    G --> P
    R --> P
    I --> Q --> P --> Q --> O
~~~

Một packet đi qua nhiều component không tự động trở nên đáng tin cậy. Nếu source gửi chuỗi chứa biểu thức, đường dẫn hoặc SQL fragment, component sau vẫn phải coi đó là dữ liệu không tin cậy cho tới khi được kiểm tra theo contract cụ thể.

### 1.1. Các tài sản cần bảo vệ

| Tài sản | Rủi ro khi bị lộ, sửa hoặc làm cạn |
| --- | --- |
| Packet/payload | Sai dữ liệu nghiệp vụ, injection, lộ PII hoặc secret |
| Tenant identity | Đọc/ghi chéo dữ liệu giữa tenant |
| Graph topology | Chèn node, đổi route hoặc kết nối tới sink trái phép |
| Configuration | Trỏ endpoint, bật tính năng hoặc cấp quyền ngoài dự kiến |
| Credentials/secrets | Truy cập broker, database, API hoặc cloud account |
| Extension package | Thực thi mã không được duyệt |
| Runtime resources | CPU, heap, thread, socket, disk và queue bị cạn |
| Audit/provenance | Không truy vết được ai thay đổi graph hoặc xử lý packet |

### 1.2. Principal và quyền

Xác định các principal có thể tác động tới graph:
- Operator quản trị runtime.
- Người tạo/chỉnh sửa graph.
- Service account của source connector.
- Service account của từng sink.
- Tenant hoặc application owner.
- Extension publisher và extension runtime identity.
- Secret/configuration provider.
- Người xem log, trace và provenance.

Mỗi principal chỉ nên có quyền cần thiết cho nhiệm vụ. Người tạo graph không mặc nhiên được đọc mọi secret; extension xử lý order không mặc nhiên được truy cập filesystem hoặc gọi mọi endpoint.

### 1.3. Threat model theo luồng dữ liệu

Với mỗi boundary, hỏi:
1. Ai kiểm soát dữ liệu hoặc cấu hình đi qua?
2. Có thể giả mạo danh tính hoặc sửa metadata không?
3. Có thể làm parser, processor hoặc dependency tiêu tốn quá nhiều tài nguyên không?
4. Có thể khiến runtime gọi endpoint, file hoặc plugin không được phép không?
5. Nếu component lỗi hoặc bị xâm nhập, phạm vi ảnh hưởng là gì?
6. Có log/audit đủ để phát hiện và điều tra không?

Threat model nên được cập nhật khi thêm source, sink, connector hoặc extension mới.

## 2. Tách control plane và data plane

Control plane quản lý topology và quyền:
- Tạo, sửa, publish và version graph.
- Cấu hình connector và extension.
- Quản lý identity, policy và secret reference.
- Phê duyệt package và deployment.
- Ghi audit cho thay đổi.

Data plane xử lý packet:
- Nhận packet từ source đã cấu hình.
- Kiểm tra envelope và schema.
- Chạy component được triển khai.
- Đưa packet qua connection.
- Phát kết quả tới sink được phép.

Không để packet trong data plane tự thay đổi graph hoặc quyền. Ví dụ payload chứa field **nodeType**, **pluginClass** hoặc **targetUrl** không được dùng trực tiếp để nạp class, sửa topology hoặc chọn endpoint tùy ý.

### 2.1. Cấu hình graph là control-plane input

Graph configuration cần được:
- Xác thực người tạo và quyền trên project/tenant.
- Validate schema/version.
- Kiểm tra các edge, port và component có tồn tại.
- Kiểm tra capability của từng connector/extension.
- Phê duyệt thay đổi có ảnh hưởng tới egress hoặc secret.
- Version hóa và lưu audit.

Một graph đã được phê duyệt vẫn cần runtime policy enforcement. Không giả định rằng cấu hình hợp lệ ở thời điểm publish sẽ luôn an toàn nếu secret, DNS, endpoint hoặc quyền runtime thay đổi sau đó.

### 2.2. Không dùng dữ liệu packet làm cấu hình thực thi

Tránh các mẫu:
- Lấy tên class từ packet rồi gọi reflection/classloader.
- Dùng packet field làm URL tùy ý cho HTTP connector.
- Nội suy packet vào shell command.
- Đánh giá expression hoặc script tùy ý từ payload.
- Cho packet chọn secret reference mà runtime có thể truy cập.
- Cho packet sửa retry, queue capacity hoặc worker count.

Nếu nghiệp vụ cần routing theo dữ liệu, dùng router có rule đã cấu hình và allowlist destination. Dữ liệu chỉ được chọn trong tập lựa chọn đã được kiểm soát.

## 3. Bảo vệ ranh giới nguồn dữ liệu

Source có thể là API, message broker, file, database, device, webhook hoặc stream từ hệ thống khác. Mỗi source cần identity và contract riêng.

### 3.1. Xác thực source và bảo vệ transport

Tùy môi trường, dùng:
- TLS cho transport.
- Mutual TLS khi cần xác thực hai chiều giữa service.
- OAuth2/client credentials hoặc workload identity cho API.
- Broker ACL và topic/queue permissions.
- Database account riêng, quyền chỉ đọc nếu source chỉ đọc.
- Credential rotation và expiry.
- Network policy giới hạn source có thể kết nối.

Không coi địa chỉ IP hoặc tên topic là bằng chứng đầy đủ về danh tính. Xác thực transport cần gắn với principal và quyền cụ thể trên resource.

### 3.2. Xác minh tenant từ identity đã xác thực

Tenant ID trong payload hoặc header có thể bị giả mạo. Runtime nên lấy tenant identity từ authentication context đã xác minh, sau đó kiểm tra nó có khớp với route/connector được cấp quyền hay không.

Không dùng trực tiếp tenantId do packet tự khai báo để chọn database schema, credential hoặc output destination. Nếu payload có tenant field, coi đó là dữ liệu cần đối chiếu, không phải nguồn xác thực.

### 3.3. Validate envelope trước khi parse sâu

Một ingress boundary nên kiểm tra:
- Kích thước tối đa của packet và header.
- Content type và encoding.
- Schema ID/version nằm trong danh sách hỗ trợ.
- Event ID, correlation ID và partition key theo format.
- Tenant/principal được phép gửi vào connector.
- Timestamp nằm trong miền hợp lý.
- Compression ratio và decompressed size.
- Số phần tử trong batch.
- Duplicate/replay policy.

Giới hạn kích thước cần được áp dụng trước hoặc trong quá trình giải nén để tránh decompression bomb. Không chỉ kiểm tra kích thước sau khi đã materialize toàn bộ payload vào heap.

### 3.4. Schema validation và parsing an toàn

Ưu tiên schema-based formats như JSON với schema validation, Avro hoặc Protocol Buffers theo contract đã version hóa. Parser vẫn cần giới hạn:
- Độ sâu nesting.
- Số field/element.
- String length.
- Numeric range.
- Unknown field policy.
- Tổng byte và allocation.

Tránh Java native object deserialization cho dữ liệu không tin cậy. Nếu phải hỗ trợ format phức tạp, dùng parser có allowlist type và giới hạn resource; không bật polymorphic type resolution tùy ý từ payload.

### 3.5. Data validation khác với authentication

Một payload đúng schema không chứng minh source có quyền gửi nó. Ngược lại, source đã xác thực vẫn có thể gửi dữ liệu sai nghiệp vụ.

Cần cả hai lớp:
- Authentication/authorization xác định ai được gửi gì.
- Validation xác định packet có đúng contract và rule nghiệp vụ không.

### 3.6. Provenance và replay protection

Giữ metadata cần thiết để truy vết:
- Source connector ID.
- Authenticated principal.
- Tenant/project ID.
- Event ID và correlation ID.
- Schema version.
- Receive timestamp.
- Source offset/partition hoặc file reference.
- Graph version và component version.

Với event có side effect, dùng event ID/idempotency key và offset/commit policy để xử lý replay. Không tin timestamp hoặc source identity do payload tự khai báo nếu không được ký/xác minh.

## 4. Injection và dữ liệu không tin cậy trong processor

Packet thường được dùng trong query, template, path, expression hoặc command. Đây là điểm dễ phát sinh injection.

### 4.1. SQL và query injection

Dùng parameterized query/prepared statement. Không nối chuỗi SQL từ packet:

~~~java
// Không an toàn: dữ liệu packet trở thành một phần cú pháp SQL.
String sql = "SELECT * FROM orders WHERE id = '" + orderId + "'";
~~~

Dùng parameter binding:

~~~java
PreparedStatement statement = connection.prepareStatement(
    "SELECT * FROM orders WHERE id = ?"
);
statement.setString(1, orderId);
~~~

Parameter binding bảo vệ giá trị. Nếu cần chọn tên bảng, cột hoặc sort direction, các identifier đó phải được chọn từ allowlist vì nhiều driver không cho bind identifier như bind value.

### 4.2. Command và expression injection

Không đưa packet vào shell command hoặc expression evaluator. Nếu cần gọi process:
- Dùng API không qua shell khi có thể.
- Truyền arguments thành từng phần tử.
- Allowlist executable và option.
- Không cho packet điều khiển executable path.
- Đặt timeout, output limit và process resource limit.

Expression engine cần giới hạn function, namespace, execution time và object access. Không expose runtime context hoặc secret provider cho expression không tin cậy.

### 4.3. Path traversal

Nếu packet chứa tên file:
- Chỉ nhận identifier hoặc relative path theo contract.
- Chuẩn hóa path.
- Resolve bên dưới một root đã cấu hình.
- Kiểm tra path sau resolve vẫn nằm trong root.
- Không theo symlink ra ngoài root nếu policy không cho phép.
- Không dùng filename từ packet làm đường dẫn tuyệt đối.

Kiểm tra string prefix đơn giản không đủ để chống path traversal hoặc symlink. Phải kiểm tra path đã normalize/resolve theo filesystem semantics.

### 4.4. Template và log injection

Escape dữ liệu theo output context khi render HTML, SQL, shell hoặc template. Với log:
- Loại bỏ hoặc encode newline/control character không mong muốn.
- Giới hạn độ dài field.
- Không ghi token, password, private key hoặc payload nhạy cảm.
- Dùng structured logging để tách field khỏi message text.

## 5. Cấu hình là một trust boundary

Configuration quyết định endpoint, credential reference, file path, retry, queue size, worker count và quyền extension. Một config file có thể hợp lệ về cú pháp nhưng vẫn nguy hiểm về quyền hoặc resource.

### 5.1. Nguồn gốc và quyền sửa config

Cần biết:
- Ai tạo và ai phê duyệt config?
- Config thuộc tenant/project nào?
- Nó được lưu ở đâu và ai có quyền đọc/sửa?
- Có version và audit history không?
- Runtime lấy config từ file, database, environment hay remote provider?
- Cách rollback khi cấu hình mới gây sự cố?

Config production nên đi qua quy trình review/publish có kiểm soát. Không để một packet hoặc người dùng chỉ có quyền gửi dữ liệu thay đổi worker count, endpoint hoặc secret reference.

### 5.2. Strict parsing và schema validation

Một config loader nên:
- Xác định schema/version.
- Từ chối field không biết khi field đó có thể thay đổi security behavior.
- Validate required field và type.
- Validate numeric range.
- Giới hạn list/map size và nesting depth.
- Reject duplicate key nếu parser cho phép gây mơ hồ.
- Không tự động cast string thành expression/code.
- Dùng default an toàn và deny-by-default.

Nếu hai layer config có precedence, ghi rõ thứ tự merge. Một field bị override âm thầm bởi environment hoặc tenant config có thể làm endpoint/permission khác với bản đã review.

### 5.3. Validate URL và SSRF

Connector HTTP thường nhận URL từ cấu hình. Nếu người tạo graph có thể đặt URL bất kỳ, runtime có thể bị lợi dụng để truy cập:
- Loopback hoặc private network.
- Cloud metadata endpoint.
- Control-plane/admin endpoint.
- Service nội bộ không dành cho tenant.
- Endpoint ngoài tổ chức chứa dữ liệu không được phép gửi.

Biện pháp:
- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Allowlist hostname/domain theo connector hoặc tenant.
- Từ chối user-info, fragment và port ngoài policy.
- Kiểm tra DNS resolution và IP đích, gồm cả private, loopback, link-local và metadata ranges.
- Kiểm tra lại sau redirect hoặc tắt redirect tự động.
- Áp dụng outbound firewall/proxy policy ở network layer.
- Giới hạn response size và timeout.
- Không dựa riêng vào hostname allowlist vì DNS rebinding và redirect có thể thay đổi đích thực tế.

### 5.4. Validate file path và storage destination

Với connector đọc/ghi file:
- Cấu hình root directory theo tenant/service.
- Từ chối absolute path nếu không cần.
- Normalize và resolve path.
- Kiểm tra path cuối vẫn thuộc root.
- Quy định symlink, overwrite và atomic write behavior.
- Giới hạn file size, số file và tổng disk usage.
- Dùng service identity có quyền tối thiểu trên thư mục cần thiết.

### 5.5. Giới hạn cấu hình tài nguyên

Không chấp nhận giá trị không giới hạn cho:
- Queue capacity.
- Batch size.
- Worker/thread count.
- Max in-flight requests.
- Retry count và retry delay.
- Timeout.
- Buffer bytes.
- Window/state retention.
- Fan-out destinations.
- File size và spool quota.

Validate theo giới hạn global, tenant và component. Một config hợp lệ về kiểu dữ liệu vẫn có thể yêu cầu 1 triệu worker hoặc queue vài terabyte.

## 6. Quản lý secret và credential

Secret gồm password, API key, token, private key, database URL có credential và certificate private material.

### 6.1. Không lưu secret trực tiếp trong graph definition

Graph nên giữ reference có scope, ví dụ:
- Secret ID do platform cấp.
- Namespace/tenant.
- Version hoặc rotation alias.
- Permission scope mà connector cần.

Runtime resolve reference thông qua secret manager hoặc workload identity. Người xem graph chỉ thấy reference, không thấy secret value.

### 6.2. Least privilege cho connector

Mỗi source/sink nên dùng identity riêng:
- Source chỉ có quyền consume topic hoặc đọc table cần thiết.
- Sink chỉ có quyền ghi vào destination được phê duyệt.
- Extension chỉ nhận capability/credential cụ thể.
- Không chia sẻ một admin credential cho mọi node.

Credential không nên được truyền trong packet hoặc ghi vào exception/log.

### 6.3. Rotation và thu hồi

Thiết kế để:
- Credential có expiry.
- Secret version được cập nhật có kiểm soát.
- Connector reload credential mà không làm lộ giá trị.
- Token bị thu hồi có thể ngừng sử dụng.
- Audit ghi nhận ai đổi secret reference và thời điểm.
- Credential cũ bị thu hồi sau thời gian chuyển tiếp hợp lý.

Không ghi secret value trong audit. Ghi secret ID/version và principal thực hiện thao tác.

## 7. Ranh giới tin cậy của extension node

Extension node, plugin hoặc custom processor có thể chạy code do team khác hoặc vendor cung cấp. Nó có thể đọc packet, tạo output, gọi network, giữ state hoặc sử dụng tài nguyên. Vì vậy, extension cần được xem như một principal riêng.

### 7.1. Supply chain của extension

Trước khi triển khai extension:
- Chỉ lấy package từ registry/repository được duyệt.
- Pin version và checksum/digest.
- Xác minh chữ ký publisher khi có.
- Kiểm tra dependency và vulnerability.
- Tạo SBOM.
- Review quyền và network behavior.
- Scan artifact trong pipeline build.
- Lưu provenance của artifact và build process.
- Có quy trình revoke/rollback package.

Không tải JAR/package theo URL do packet hoặc graph runtime tùy ý cung cấp. Không dùng `latest` trong production nếu không pin artifact digest.

### 7.2. Allowlist extension type

Graph chỉ được tham chiếu extension ID đã đăng ký. Runtime ánh xạ ID đó tới factory đã được phê duyệt. Không dùng class name do config hoặc packet cung cấp để gọi `Class.forName()` tùy ý.

Registry nên kiểm tra:
- Extension ID và version.
- Config schema.
- Input/output port contract.
- Required capabilities.
- Resource profile.
- Tenant eligibility.
- Runtime compatibility.

### 7.3. Capability-based permissions

Thay vì truyền một runtime context toàn quyền, cấp capability hẹp:
- Read một secret reference cụ thể.
- Gửi tới một endpoint đã allowlist.
- Đọc một storage prefix.
- Emit tới một output port đã khai báo.
- Ghi metric/log theo namespace.
- Dùng một resource budget cụ thể.

Extension không cần capability thì không được cấp. Một node transform thuần có thể không cần network, filesystem hoặc secret access.

### 7.4. Process isolation

Nếu extension không hoàn toàn đáng tin cậy, chạy nó trong process/container riêng với:
- Non-root user.
- Read-only filesystem nếu có thể.
- Không mount host credential/socket.
- CPU, memory, PID và file descriptor limit.
- Network egress allowlist.
- Timeout và cancellation.
- IPC contract có schema và size limit.
- Giới hạn số request in-flight.
- Restart policy và health check.

Classloader tách namespace giúp quản lý dependency nhưng không phải sandbox bảo mật đầy đủ. Java Security Manager đã bị deprecated for removal từ JDK 17; không dựa vào nó như ranh giới cô lập cho code plugin không tin cậy. Dùng process/container/OS isolation và network policy.

### 7.5. Extension lifecycle và cleanup

Một extension cần:
- Khởi tạo resource trong scope được cấp.
- Dừng nhận packet khi shutdown.
- Drain hoặc cancel theo deadline.
- Đóng resource do extension sở hữu.
- Không đóng shared resource mà runtime cho mượn.
- Không giữ thread/background task sau khi graph dừng.
- Không giữ reference tới packet/tenant data quá thời gian cần thiết.

Runtime nên phát hiện extension không dừng đúng hạn và áp dụng termination policy.

## 8. Multi-tenancy và cô lập dữ liệu

Khi nhiều tenant dùng chung runtime, ranh giới tenant phải được giữ xuyên suốt graph.

### 8.1. Tenant context không được tự do thay đổi

Tenant identity nên được tạo từ authenticated principal và gắn với execution context. Component không được đổi tenant chỉ bằng cách sửa packet field.

Mỗi output cần kế thừa tenant context đã xác thực hoặc được tạo qua một thao tác cross-tenant được policy cho phép.

### 8.2. Partition và storage isolation

Kiểm soát:
- Topic/queue ACL theo tenant.
- Database row-level/schema isolation.
- Object storage prefix/bucket policy.
- Cache key bao gồm tenant scope.
- State store partition theo tenant.
- DLQ và replay authorization.
- Metrics/log access theo tenant.

Không dựa vào naming convention của key như tenantA:order1 thay cho authorization.

### 8.3. Cross-tenant flow

Nếu graph có nhu cầu chuyển dữ liệu giữa tenant:
- Khai báo source tenant và destination tenant.
- Yêu cầu policy riêng.
- Kiểm tra data classification và purpose.
- Ghi audit cho từng route.
- Giữ traceability và lineage.
- Giới hạn field được chia sẻ.

Cross-tenant transfer phải là một capability được cấp rõ, không phải side effect của join hoặc router.

## 9. Bảo vệ tài nguyên khỏi packet và extension độc hại

Bảo mật dataflow bao gồm cả availability. Một source hoặc node có thể làm cạn heap, CPU, thread, socket, disk hoặc connection pool dù không đọc được dữ liệu bí mật.

### 9.1. Resource budget theo tầng

| Tài nguyên | Giới hạn nên có |
| --- | --- |
| Payload | Max bytes, nesting depth, batch count |
| Queue | Capacity theo item và byte |
| CPU | Processing deadline, worker quota |
| Thread | Bounded executor, thread quota |
| Memory | Heap/container limit, state budget |
| Network | Egress allowlist, bandwidth/in-flight limit |
| Connection | Pool size, acquisition timeout |
| Disk | Spool quota, file size, retention |
| Retry | Max attempts, backoff, retry budget |
| Fan-out | Max destinations/output count |
| State/window | Max keys, TTL, retention và snapshot size |

### 9.2. Queue và backpressure

Dùng bounded queue. Khi đầy, chọn policy rõ:
- Block/suspend source nếu có thể.
- Reject sớm và trả trạng thái overload.
- Spill vào durable storage có quota.
- Drop chỉ khi contract cho phép mất dữ liệu.

Không dùng queue vô hạn để hấp thụ overload. Giới hạn queue theo bytes khi packet size biến động.

### 9.3. CPU và execution deadline

Một extension có thể chạy vòng lặp vô hạn hoặc xử lý regex/pathological input rất lâu. Cần:
- Deadline cho operation.
- Cancellation token.
- CPU quota ở process/container.
- Max input complexity.
- Bounded concurrency.
- Circuit breaker cho dependency.
- Giới hạn số lần retry.

Timeout ở caller không tự dừng code đang chạy. Với plugin không tin cậy, process isolation cho phép terminate worker process khi deadline vượt quá.

### 9.4. Retry storm

Retry có thể khuếch đại tải khi dependency đang lỗi. Dùng:
- Retry chỉ cho transient errors.
- Exponential backoff và jitter.
- Max attempts/deadline.
- Retry budget theo tenant/dependency.
- Circuit breaker.
- DLQ/quarantine cho permanent errors.

Không retry packet sai schema hoặc authorization failure như lỗi tạm thời.

### 9.5. Cardinality và state growth

Packet có thể tạo key mới không giới hạn. Aggregate/join/window cần giới hạn:
- Distinct key count.
- State bytes.
- Window retention.
- Idle state TTL.
- Pending join count.
- Checkpoint size.
- Per-tenant state quota.

Không dùng packet field không tin cậy làm metric label có cardinality cao.

## 10. Egress và kiểm soát điểm đến

Mỗi connector có thể tạo outbound connection. Egress là boundary quan trọng vì một graph có thể trở thành đường truy cập nội bộ nếu node được phép gọi URL tùy ý.

Áp dụng:
- Deny-by-default cho outbound destination.
- Allowlist host/service/port theo connector.
- Network segmentation.
- Egress proxy/firewall.
- DNS/IP validation.
- Chặn metadata endpoint và loopback/private ranges nếu không có ngoại lệ.
- Giới hạn redirect và response size.
- TLS certificate validation.
- Không bỏ qua hostname verification.
- Audit destination và bytes gửi/nhận.

Với graph có nhiều tenant, allowlist nên gắn tenant/project và node capability. Một tenant không nên dùng connector của tenant khác để gửi dữ liệu.

## 11. Logging, audit và incident response

### 11.1. Security event cần audit

Ghi nhận:
- Ai tạo, sửa, publish hoặc rollback graph.
- Ai thay đổi connector/secret reference.
- Extension nào được cài/nâng cấp/thu hồi.
- Source principal nào gửi packet.
- Authorization failure và schema violation.
- Egress destination bị từ chối.
- Quota exceeded, reject/drop và circuit breaker.
- Tenant boundary violation.
- Admin access và policy change.

Audit log nên có timestamp, principal, tenant/project, action, resource ID, result và correlation ID. Không ghi secret value hoặc toàn bộ payload nhạy cảm.

### 11.2. Truy vết packet an toàn

Dùng trace/event ID và graph version để nối các bước. Redact hoặc tokenize PII trước khi log. Phân quyền đọc trace/log theo tenant và sensitivity classification.

Nếu packet bị đưa vào DLQ, DLQ cần:
- ACL riêng.
- Retention limit.
- Encryption at rest.
- Audit khi đọc/replay.
- Quy trình redaction/deletion.
- Giới hạn payload và storage quota.

### 11.3. Phản ứng khi extension hoặc credential bị xâm phạm

Chuẩn bị khả năng:
1. Disable extension ID/version.
2. Revoke credential hoặc secret version.
3. Stop graph hoặc isolate tenant.
4. Block egress destination.
5. Giữ audit/trace cần điều tra.
6. Replay dữ liệu sau khi khắc phục nếu durability cho phép.
7. Rotate các credential có thể bị ảnh hưởng.
8. Publish graph version đã được review.

Incident response cần có người sở hữu và quyền thực hiện rõ ràng trước khi sự cố xảy ra.

## 12. Java 17: kiểm tra packet ở ingress và registry extension

Ví dụ sau minh họa hai nguyên tắc:
- Tenant identity lấy từ authenticated context, không tin tenant field trong packet.
- Runtime chỉ tạo extension đã có factory trong allowlist; config key được kiểm tra trước khi factory nhận.

~~~java
import java.net.URI;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SecureDataflowBoundary {
    private SecureDataflowBoundary() {}

    public record SourcePacket(
        String claimedTenant,
        String eventId,
        String schemaVersion,
        byte[] payload
    ) {
        public SourcePacket {
            Objects.requireNonNull(eventId, "eventId is required");
            Objects.requireNonNull(schemaVersion, "schemaVersion is required");
            Objects.requireNonNull(payload, "payload is required");
            if (eventId.isBlank() || schemaVersion.isBlank()) {
                throw new IllegalArgumentException(
                    "eventId and schemaVersion must not be blank"
                );
            }
            payload = payload.clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }

        public int payloadSize() {
            return payload.length;
        }
    }

    public record AuthenticatedIdentity(
        String principal,
        String tenantId
    ) {
        public AuthenticatedIdentity {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(tenantId);
            if (principal.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                    "principal and tenantId must not be blank"
                );
            }
        }
    }

    public static final class IngressPolicy {
        private final int maxPayloadBytes;
        private final Set<String> allowedSchemas;

        public IngressPolicy(int maxPayloadBytes, Set<String> allowedSchemas) {
            if (maxPayloadBytes < 1) {
                throw new IllegalArgumentException("maxPayloadBytes must be positive");
            }
            this.maxPayloadBytes = maxPayloadBytes;
            this.allowedSchemas = Set.copyOf(allowedSchemas);
        }

        public SourcePacket accept(
                SourcePacket packet,
                AuthenticatedIdentity identity) {
            Objects.requireNonNull(packet);
            Objects.requireNonNull(identity);

            if (packet.payloadSize() > maxPayloadBytes) {
                throw new SecurityException("payload exceeds ingress limit");
            }
            if (!allowedSchemas.contains(packet.schemaVersion())) {
                throw new SecurityException("schema version is not allowed");
            }
            if (!identity.tenantId().equals(packet.claimedTenant())) {
                throw new SecurityException("tenant claim does not match identity");
            }

            // Downstream execution context must use identity.tenantId(),
            // never the packet's claimedTenant field.
            return packet;
        }
    }

    public interface DataflowNode {
        Object process(Object input);
    }

    public interface NodeFactory {
        Set<String> allowedConfigKeys();

        DataflowNode create(Map<String, String> config);
    }

    public record NodeSpec(String extensionId, Map<String, String> config) {
        public NodeSpec {
            Objects.requireNonNull(extensionId);
            if (extensionId.isBlank()) {
                throw new IllegalArgumentException("extensionId must not be blank");
            }
            config = Map.copyOf(config);
        }
    }

    public static final class NodeRegistry {
        private final Map<String, NodeFactory> approvedFactories;

        public NodeRegistry(Map<String, NodeFactory> approvedFactories) {
            this.approvedFactories = Map.copyOf(approvedFactories);
        }

        public DataflowNode create(NodeSpec spec) {
            NodeFactory factory = approvedFactories.get(spec.extensionId());
            if (factory == null) {
                throw new SecurityException("extension is not approved");
            }

            Set<String> allowed = factory.allowedConfigKeys();
            if (!allowed.containsAll(spec.config().keySet())) {
                throw new SecurityException("unknown extension config key");
            }

            return factory.create(spec.config());
        }
    }

    public static URI validateHttpsEndpoint(
            String configuredUrl,
            Set<String> allowedHosts) {
        URI uri = URI.create(configuredUrl);
        String host = uri.getHost();
        boolean hostAllowed = host != null && allowedHosts.stream()
            .anyMatch(candidate -> candidate.equalsIgnoreCase(host));

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || host == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null
                || !hostAllowed
                || (uri.getPort() != -1 && uri.getPort() != 443)) {
            throw new SecurityException("endpoint is not allowed");
        }

        // DNS/IP resolution and redirect checks must also be enforced
        // by the egress layer; hostname validation alone is insufficient.
        return uri;
    }
}
~~~

### 12.1. Đọc ví dụ ingress

`SourcePacket` clone mảng byte ở constructor và accessor để caller không thể sửa payload sau khi packet được tạo. `IngressPolicy` kiểm tra kích thước và schema version. Tenant claim trong packet được so sánh với identity đã xác thực.

Trong runtime thực tế, downstream context phải nhận tenant ID từ `AuthenticatedIdentity`. Không dùng `claimedTenant` làm nguồn cấp quyền. Ví dụ kiểm tra kích thước sau khi packet object đã có payload byte array; connector production cần áp dụng byte limit ngay trong quá trình đọc stream trước khi cấp phát toàn bộ payload.

### 12.2. Đọc extension registry

`NodeRegistry` chỉ nhận factory được cung cấp từ catalog đã phê duyệt. `NodeSpec` chứa extension ID logic, không chứa class name hoặc JAR URL. Registry từ chối ID chưa đăng ký và config key ngoài allowlist.

Ví dụ này chưa phải sandbox. Factory/extension vẫn chạy trong process hiện tại và có cùng quyền của process. Extension không tin cậy cần process/container isolation, capability hẹp và resource/network policy như các phần trước.

### 12.3. Endpoint validation chưa đủ để chống SSRF

Hàm `validateHttpsEndpoint` trong ví dụ chỉ cho phép HTTPS, hostname trong allowlist và port mặc định hoặc 443; nó từ chối user-info và fragment. Hàm không tự resolve DNS, kiểm tra IP đích hoặc kiểm soát redirect. Production phải áp dụng egress policy ở network/proxy layer, dùng policy host/service/port phù hợp và xác thực destination thực tế sau DNS resolution/redirect.

## 13. Checklist review trust boundary

**Source và packet**
1. Source có authentication và authorization riêng?
2. Tenant identity lấy từ authenticated context?
3. Payload size, batch size, nesting và decompressed size có giới hạn?
4. Schema/version có allowlist và validation?
5. Parser có tránh native deserialization không tin cậy?
6. Event identity, provenance và replay policy có rõ?

**Configuration và secret**
7. Config có owner, version, approval và audit?
8. Unknown field và numeric range có được validate?
9. URL có egress allowlist và SSRF protection?
10. File path có root restriction và symlink policy?
11. Secret chỉ được tham chiếu qua secret provider?
12. Credential có scope, expiry, rotation và revoke?

**Extension và runtime**
13. Extension package có pin digest, provenance và review?
14. Runtime chỉ load extension ID đã duyệt?
15. Capability có least privilege?
16. Extension không tin cậy có process/container isolation?
17. CPU, memory, thread, network, disk và timeout có quota?
18. Extension có cleanup, cancellation và shutdown deadline?

**Tenant, operations và audit**
19. Tenant context có được giữ qua mọi edge?
20. Cross-tenant flow có policy và audit riêng?
21. Queue, retry, fan-out và state có resource budget?
22. Logs/trace/DLQ có redaction, ACL và retention?
23. Có cách disable extension, revoke secret và block egress khi incident?

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tin tenant ID từ payload | Cross-tenant access | Dùng authenticated identity |
| Payload đúng schema được xem là đáng tin | Source có thể gửi dữ liệu trái quyền | Authentication và validation riêng |
| Cho packet chọn class/plugin | Arbitrary code loading | Registry allowlist trong control plane |
| Cho extension runtime context toàn quyền | Lộ secret và truy cập hệ thống ngoài scope | Capability-based API |
| Chỉ dùng classloader để sandbox | Plugin vẫn có quyền process | Process/container/OS isolation |
| Lưu password trong graph config | Secret lộ qua UI, export hoặc audit | Secret reference và secret manager |
| URL do graph chọn không có egress policy | SSRF vào internal service | Allowlist + DNS/IP/redirect + firewall |
| Chỉ kiểm tra path bằng prefix string | Path traversal hoặc symlink escape | Normalize/resolve và kiểm tra root |
| Queue/retry không giới hạn | DoS và resource exhaustion | Quota, bounded queue, retry budget |
| Log toàn bộ packet | Lộ PII/token và tăng chi phí lưu trữ | Redaction, sampling và ACL |
| Không pin extension version | Supply-chain drift | Digest, signature và SBOM |
| Dùng một credential cho mọi node | Phạm vi ảnh hưởng lớn khi bị lộ | Identity riêng, least privilege |

## 15. Bài tập tự luyện

**Bài 1 — Tenant identity.**

Packet có tenantId=tenant-A, nhưng token xác thực thuộc tenant-B. Runtime nên xử lý thế nào?

*Gợi ý:* Từ chối hoặc quarantine theo policy; không dùng tenant claim trong packet để cấp quyền.

**Bài 2 — Control plane và data plane.**

Một packet chứa field pluginClass=com.example.CustomNode. Có nên dùng field này để tạo node?

*Gợi ý:* Không. Graph deployment chỉ tham chiếu extension ID đã được control plane phê duyệt.

**Bài 3 — Payload limit.**

Connector nhận gzip payload 2 MB nhưng sau giải nén thành 5 GB. Chỉ kiểm tra compressed size có đủ không?

*Gợi ý:* Không. Cần giới hạn decompressed bytes, compression ratio và streaming parser allocation.

**Bài 4 — SSRF.**

Một HTTP node cho phép URL HTTPS tới hostname bất kỳ. Vì sao vẫn có rủi ro?

*Gợi ý:* Hostname có thể resolve tới private/metadata IP hoặc redirect sang endpoint nội bộ; cần DNS/IP validation và egress enforcement.

**Bài 5 — Secret scope.**

Hai sink dùng hai database khác nhau. Có nên cấp cùng admin credential cho cả hai không?

*Gợi ý:* Không. Dùng identity riêng với quyền tối thiểu trên database tương ứng.

**Bài 6 — Extension isolation.**

Một plugin chỉ được nạp bằng classloader riêng. Điều đó có ngăn nó đọc file hoặc mở socket của process không?

*Gợi ý:* Không. Classloader không phải security sandbox; dùng process/container và OS/network controls cho code không tin cậy.

**Bài 7 — Resource exhaustion.**

Một packet yêu cầu fan-out tới 100.000 destination. Những giới hạn nào cần áp dụng?

*Gợi ý:* Max fan-out, output count, queue bytes, in-flight work, deadline và authorization trên từng destination.

**Bài 8 — Incident response.**

Extension version mới bắt đầu gửi dữ liệu tới endpoint ngoài allowlist. Các thao tác containment đầu tiên là gì?

*Gợi ý:* Block egress, disable extension/version, stop hoặc isolate graph, giữ audit evidence và rotate credential có nguy cơ bị lộ.

## Kết luận

Ranh giới tin cậy của dataflow xuất hiện ở source, packet, configuration, secret, extension và các kết nối giữa tenant hoặc hệ thống. Tách control plane khỏi data plane, xác thực principal, validate payload/config theo contract và giới hạn quyền tại từng boundary giúp ngăn dữ liệu không tin cậy trở thành chỉ thị thực thi.

Extension cần được phê duyệt theo supply chain, cấp capability tối thiểu và cô lập bằng process/container khi không hoàn toàn đáng tin cậy. Queue, CPU, memory, network, disk, retry và state đều cần quota. Kết hợp egress policy, secret rotation, audit, provenance và quy trình incident response để graph vừa bảo vệ dữ liệu vừa duy trì availability khi source hoặc node gặp sự cố.
