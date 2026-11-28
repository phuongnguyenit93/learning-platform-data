# Sensitive data flow

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện dữ liệu nhạy cảm và phân loại theo mức độ tác động nếu bị lộ, sửa đổi, mất hoặc sử dụng sai mục đích.
- Lập bản đồ luồng dữ liệu từ điểm thu thập đến xử lý, truyền, lưu trữ, chia sẻ, lưu giữ và xóa.
- Xác định data owner, processor, consumer, service identity và các bên nhận dữ liệu.
- Vẽ data flow diagram (DFD), đánh dấu trust boundary, data store, process, channel và external entity.
- Phân biệt data in transit, data at rest và data in use; chọn biện pháp bảo vệ phù hợp.
- Kiểm soát quyền truy cập, mục đích sử dụng, tenant boundary và phạm vi chia sẻ.
- Giảm dữ liệu thu thập, ẩn danh, masking, tokenization và pseudonymization theo nhu cầu.
- Bảo vệ dữ liệu trong API, queue, log, telemetry, cache, backup, analytics và third-party integration.
- Đánh giá rủi ro khi dữ liệu đi qua region, cloud account, môi trường hoặc nhà cung cấp khác.
- Phát hiện luồng dữ liệu mới, không được phê duyệt hoặc có nguy cơ rò rỉ.
- Thiết kế retention, deletion, incident response và kiểm thử luồng dữ liệu trong phạm vi được phê duyệt.

## 1. Sensitive data flow là gì?

**Sensitive data flow (luồng dữ liệu nhạy cảm)** mô tả cách dữ liệu có mức độ nhạy cảm được thu thập, xử lý, truyền, lưu trữ, chia sẻ, sao chép, lưu giữ và xóa giữa con người, ứng dụng, dịch vụ, thiết bị, nền tảng và tổ chức.

Dữ liệu nhạy cảm có thể là:
- Thông tin định danh cá nhân: tên, địa chỉ, email, số điện thoại, mã định danh.
- Dữ liệu tài chính: số tài khoản, giao dịch, thông tin thanh toán, hóa đơn.
- Thông tin xác thực: password, token, session identifier, API key và private key.
- Dữ liệu sức khỏe, sinh trắc học hoặc dữ liệu thuộc nhóm đặc biệt theo quy định áp dụng.
- Dữ liệu nhân sự, hợp đồng, hồ sơ khách hàng và thông tin nội bộ.
- Bí mật kinh doanh, source code, thiết kế, mô hình và tài liệu chưa công bố.
- Dữ liệu vị trí, hành vi, lịch sử sử dụng và telemetry có thể liên kết tới cá nhân.
- Metadata nhạy cảm như tenant ID, account ID, topology, hostname hoặc relationship.

**Data flow** không chỉ là request đi từ frontend tới backend. Nó bao gồm cả bản sao trong cache, queue, log, analytics, export, backup, crash dump, support bundle và dịch vụ bên thứ ba.

## 2. Vì sao sensitive data flow thuộc attack surface?

Một ứng dụng có thể có authentication và encryption nhưng vẫn làm lộ dữ liệu nếu dữ liệu được gửi tới sai consumer, lưu quá lâu, ghi vào log hoặc đi qua trust boundary không được kiểm soát.

Rủi ro thường gặp:
- Thu thập dữ liệu nhiều hơn mục đích nghiệp vụ cần thiết.
- Dữ liệu đi tới service, tenant hoặc region không được phê duyệt.
- API trả về field nhạy cảm mà caller không cần.
- Queue hoặc event stream cho phép consumer không phù hợp đọc payload.
- Log, trace, metric hoặc crash dump chứa token và PII.
- Dữ liệu production được sao chép sang test hoặc developer workstation.
- Backup và snapshot có quyền rộng hơn data store gốc.
- Third-party processor nhận dữ liệu ngoài scope hợp đồng hoặc policy.
- Encryption có nhưng key management hoặc access control yếu.
- Dữ liệu bị giữ lại trong cache, replica hoặc backup sau khi yêu cầu xóa.
- Service account bị compromise có thể đọc lượng dữ liệu lớn.
- Data transformation làm mất classification hoặc lineage.

### 2.1. Câu hỏi cốt lõi

Với mỗi luồng, cần trả lời:
- Dữ liệu nào đang được di chuyển?
- Ai tạo, ai sở hữu và ai sử dụng dữ liệu?
- Dữ liệu đi từ đâu tới đâu?
- Mục đích và căn cứ sử dụng là gì?
- Dữ liệu đi qua trust boundary nào?
- Ai có thể đọc, sửa, export hoặc chia sẻ?
- Dữ liệu được bảo vệ thế nào khi truyền và lưu?
- Bản sao được tạo ở đâu và giữ trong bao lâu?
- Làm sao phát hiện truy cập hoặc chuyển dữ liệu bất thường?
- Làm sao xử lý yêu cầu xóa hoặc sự cố rò rỉ?

## 3. Phân loại dữ liệu và mức độ nhạy cảm

Classification là nền tảng để xác định control. Tổ chức cần dùng taxonomy và policy chính thức của mình; bảng dưới đây chỉ là mô hình tham khảo.

| Mức | Ví dụ | Hướng kiểm soát |
|---|---|---|
| Public | Nội dung đã được duyệt công khai | Integrity, publication approval |
| Internal | Tài liệu vận hành nội bộ | Authenticated access, controlled sharing |
| Confidential | Hồ sơ khách hàng, dữ liệu tài chính nội bộ | Need-to-know, encryption, audit |
| Restricted | Credential, private key, dữ liệu đặc biệt nhạy cảm | Strong identity, narrow scope, strong audit, controlled handling |

### 3.1. Classification theo tác động

Đánh giá hậu quả nếu dữ liệu:
- Bị tiết lộ cho người không có quyền.
- Bị sửa đổi hoặc giả mạo.
- Không còn sẵn sàng khi cần.
- Bị liên kết với dữ liệu khác để tái nhận diện.
- Bị dùng ngoài mục đích ban đầu.
- Bị chuyển tới quốc gia, tenant hoặc nhà cung cấp không phù hợp.

### 3.2. Classification ở cấp field

Một record có thể chứa field public và field restricted. Không nên chỉ gắn classification cho toàn database rồi cho phép mọi consumer đọc mọi field.

Ví dụ hồ sơ khách hàng có thể gồm:
- customer_id: internal identifier.
- display_name: personal data.
- email: personal data.
- payment_token: restricted credential-like reference.
- support_note: có thể chứa nội dung tự do và thông tin nhạy cảm bất ngờ.

### 3.3. Metadata cũng có thể nhạy cảm

Tên resource, tenant, địa chỉ IP, timestamp, quan hệ giữa user và service có thể tiết lộ cấu trúc hệ thống hoặc hoạt động cá nhân. Không mặc định metadata là public.

### 3.4. Classification propagation

Khi dữ liệu được join, enrich, aggregate hoặc export, đánh giá classification của output. Kết quả tổng hợp có thể vẫn nhạy cảm nếu cho phép suy ra cá nhân hoặc hoạt động cụ thể.

## 4. Data flow inventory

Inventory mô tả các luồng đã biết và tạo cơ sở cho threat modeling, access review, privacy review và incident response.

### 4.1. Trường inventory đề xuất

| Trường | Nội dung |
|---|---|
| Flow ID | Mã luồng ổn định |
| Business purpose | Mục đích nghiệp vụ |
| Data owner | Chủ sở hữu dữ liệu |
| Source | Nguồn tạo hoặc thu thập |
| Destination | Consumer hoặc nơi nhận |
| Data elements | Field hoặc nhóm dữ liệu |
| Classification | Mức nhạy cảm |
| Subject/tenant | Chủ thể dữ liệu hoặc tenant |
| Processing | Biến đổi, join, enrich hoặc scoring |
| Channel | HTTPS, mTLS, queue, file, stream |
| Storage | Database, cache, object store, log |
| Identity | Principal và workload identity |
| Authorization | Policy, role hoặc relationship |
| Region/location | Vị trí xử lý và lưu trữ |
| Retention | Thời gian lưu và điều kiện xóa |
| Third parties | Processor, subprocessor và integration |
| Controls | Encryption, masking, audit, DLP |
| Evidence | DFD, approval, contract, policy và review date |

### 4.2. Inventory phải phản ánh bản sao

Một luồng có thể tạo nhiều bản sao:
- Request body trong application memory.
- Message trong queue.
- Database record.
- Cache entry.
- Search index.
- Log event.
- Analytics table.
- Backup snapshot.
- Export file.
- Support attachment.

Cần ghi các bản sao và consumer downstream; nếu chỉ ghi source và database chính, inventory chưa phản ánh đầy đủ luồng dữ liệu.

### 4.3. Nguồn thu thập inventory

Kết hợp architecture document, API schema, database schema, IaC, cloud audit, service catalog, queue subscription, log pipeline, backup policy và phỏng vấn owner. Mỗi nguồn có giới hạn; cần xác minh với owner và runtime evidence.

## 5. Thành phần của Data Flow Diagram

DFD giúp mô tả dữ liệu đi qua hệ thống và các ranh giới tin cậy.

Các thành phần chính:
- **External entity:** người dùng, đối tác, thiết bị hoặc hệ thống ngoài.
- **Process:** ứng dụng, service, function hoặc tác vụ xử lý.
- **Data store:** database, object storage, cache, queue hoặc file store.
- **Data flow:** đường truyền dữ liệu giữa thành phần.
- **Trust boundary:** ranh giới nơi giả định tin cậy hoặc quyền kiểm soát thay đổi.
- **Security control:** authentication, authorization, encryption, validation, audit hoặc DLP.

~~~mermaid
flowchart LR
    U[Customer / Browser] -->|Sensitive request over TLS| G[API Gateway]
    G -->|Authenticated request| A[Application service]
    A -->|Authorized query| D[(Customer database)]
    A -->|Minimized event| Q[Message queue]
    Q -->|Scoped subscription| W[Worker]
    W -->|Aggregated fields| R[(Analytics store)]
    A -->|Redacted event| L[Central log platform]
    A -->|Approved fields| P[External processor]
    K[Key management service] --> D
    K --> R
    M[Audit and DLP monitoring] --> G
    M --> A
    M --> Q
~~~

Sơ đồ chỉ minh họa. DFD thực tế cần thể hiện trust boundary, data classification, protocol, identity, key, region và bản sao. Không đưa secret hoặc dữ liệu khách hàng thật vào sơ đồ hoặc tài liệu chia sẻ rộng.

### 5.1. Level 0 và Level 1

- Level 0 thể hiện context tổng thể: actor, hệ thống và external partner.
- Level 1 phân rã một process thành service, store, queue và integration.
- Level sâu hơn tập trung vào một flow hoặc một boundary có rủi ro cao.

Không cần vẽ mọi implementation detail ngay từ đầu. Bắt đầu từ luồng quan trọng nhất và tăng độ chi tiết khi cần xác minh control.

### 5.2. Ghi chú trên từng flow

Ghi data type/classification, direction, protocol, identity, purpose, region, encryption và retention. Nếu không biết một thuộc tính, đánh dấu unknown và giao owner xác minh.

## 6. Trust boundary và data boundary

Trust boundary là nơi dữ liệu đi qua một miền có identity, policy, quản trị hoặc mức tin cậy khác.

Ví dụ:
- Browser/thiết bị người dùng tới Internet-facing API.
- API gateway tới service nội bộ.
- Service này sang service khác.
- Application sang database hoặc message broker.
- Cloud account này sang account khác.
- Tenant này sang tenant khác.
- Internal network sang SaaS provider.
- Production sang non-production.
- Region hoặc quốc gia này sang region/quốc gia khác.
- Runtime sang log, analytics hoặc backup platform.

### 6.1. Boundary không chỉ là network

Hai service trong cùng VPC vẫn có thể thuộc trust domain khác nhau. Ngược lại, hai hệ thống qua Internet có thể có trust được thiết lập bằng mTLS, signed message, strong identity và policy.

### 6.2. Re-evaluate trust tại mỗi boundary

Tại mỗi điểm chuyển:
- Xác thực sender hoặc workload identity.
- Kiểm tra authorization cho data/action cụ thể.
- Validate schema, size và encoding.
- Giới hạn field được chuyển.
- Bảo vệ transport và key.
- Ghi audit phù hợp.
- Xác định retry, replay và failure behavior.

### 6.3. Không tin dữ liệu chỉ vì đến từ internal service

Internal service có thể bị compromise hoặc trả payload lỗi. Consumer cần validate dữ liệu và kiểm tra authorization context phù hợp.

## 7. Data lifecycle

Luồng dữ liệu phải được xem xét xuyên suốt vòng đời, không dừng ở thời điểm truyền.

~~~mermaid
flowchart TD
    A[Collect] --> B[Validate and classify]
    B --> C[Use / process]
    C --> D[Transmit / share]
    D --> E[Store / replicate]
    E --> F[Retain / archive]
    F --> G{Purpose or retention ends?}
    G -- No --> E
    G -- Yes --> H[Delete / anonymize]
    H --> I[Verify deletion and close lineage]
~~~

### 7.1. Collection

Thu thập đúng dữ liệu cần thiết, từ nguồn có quyền và với thông báo/mục đích phù hợp.

### 7.2. Processing

Xác định process nào đọc, biến đổi, join, enrich hoặc suy luận từ dữ liệu. Hạn chế truy cập raw data khi consumer chỉ cần kết quả đã giảm nhạy cảm.

### 7.3. Transmission

Dùng channel phù hợp, xác thực hai đầu khi cần và bảo vệ integrity/confidentiality.

### 7.4. Storage

Xác định data store, replica, cache, index, backup, region, encryption và access policy.

### 7.5. Sharing

Ghi recipient, purpose, fields, duration, legal/contractual basis theo policy và cách thu hồi.

### 7.6. Retention

Giữ dữ liệu theo purpose, policy và nghĩa vụ áp dụng. Không lưu vô thời hạn chỉ vì storage rẻ hoặc chưa có cleanup job.

### 7.7. Deletion

Xác định xóa khỏi primary store, cache, index, queue, export và backup theo retention design. Có thể cần thời gian để backup hết hạn; tài liệu hóa trạng thái và cách xử lý yêu cầu xóa.

## 8. Data minimization và purpose limitation

**Data minimization** là chỉ thu thập, truyền và lưu những trường cần thiết cho mục đích đã xác định. Giảm dữ liệu làm giảm hậu quả khi một thành phần bị compromise.

### 8.1. Field minimization

API hoặc event chỉ gửi field consumer cần. Ví dụ, analytics có thể chỉ cần transaction category, amount band và date bucket thay vì full customer profile.

### 8.2. Purpose limitation

Không dùng dữ liệu cho mục đích mới chỉ vì hệ thống đã có sẵn dữ liệu. Đánh giá purpose compatibility, policy và approval trước khi mở rộng consumer.

### 8.3. Derived data

Hash, aggregate, score hoặc feature vector vẫn có thể nhạy cảm nếu có khả năng liên kết hoặc suy ra cá nhân. Không tự động phân loại derived data là anonymous.

### 8.4. Collection default

Tắt collection không cần thiết. Với optional field, tránh thu thập mặc định nếu không có mục đích rõ ràng.

### 8.5. Data minimization tại API boundary

Dùng response DTO/schema rõ ràng thay vì serialize trực tiếp toàn bộ database entity. Kiểm tra field ẩn, nested object và metadata có thể bị trả về ngoài ý muốn.

## 9. Data in transit

Data in transit là dữ liệu đang di chuyển giữa client, service, data store hoặc third-party.

Biện pháp:
- Dùng TLS phù hợp cho HTTP/API và các protocol hỗ trợ.
- Xác minh hostname và certificate chain.
- Dùng mTLS cho service-to-service khi threat model yêu cầu.
- Xác thực sender và recipient.
- Bảo vệ message integrity và chống replay.
- Giới hạn protocol/cipher theo baseline.
- Tránh gửi secret hoặc PII qua URL query string.
- Không hạ cấp sang plaintext khi TLS lỗi.
- Quản lý certificate và private key theo lifecycle.

### 9.1. TLS không thay authorization

TLS bảo vệ kênh truyền; nó không chứng minh caller được phép đọc resource. Consumer vẫn cần authorization ở application layer.

### 9.2. Internal traffic

Traffic nội bộ cũng cần bảo vệ theo classification và threat model. Network segmentation không thay thế identity và encryption khi cần.

### 9.3. Message integrity

Với webhook hoặc event qua nhiều broker, cân nhắc signature, message authentication, sequence number hoặc idempotency key. Chọn biện pháp phù hợp với replay và threat model.

### 9.4. URL và header

Không đặt password, token hoặc dữ liệu nhạy cảm trong URL vì URL có thể xuất hiện trong access log, browser history, proxy và referrer. Dùng header/body với transport protection và redaction phù hợp.

## 10. Data at rest

Data at rest gồm dữ liệu trong database, object storage, file system, cache persistence, queue persistence, backup, snapshot và archive.

### 10.1. Encryption at rest

Dùng encryption theo baseline của nền tảng. Xác định encryption scope: disk, database, table/column, object hoặc application-level.

### 10.2. Key management

Kiểm soát:
- Key owner và custodian.
- Key generation và source.
- Access policy và separation of duties.
- Rotation và versioning.
- Backup/recovery.
- Audit và alert.
- Revocation và destruction.

Encryption chỉ hữu ích khi key được bảo vệ và access policy không cấp rộng cho mọi workload.

### 10.3. Database encryption

Tùy rủi ro, có thể cần encryption ở storage layer, column-level hoặc application-level. Column encryption có thể ảnh hưởng query/index; thiết kế theo use case và threat model.

### 10.4. Object storage

Review bucket/container policy, public access, object ACL, versioning, replication, lifecycle và presigned URL. Encryption không ngăn principal được cấp quyền hợp lệ đọc object.

### 10.5. Backup và snapshot

Backup thường chứa bản sao đầy đủ. Tách quyền backup operator khỏi quyền đọc nội dung khi phù hợp; mã hóa, giới hạn restore và kiểm tra retention.

## 11. Data in use và xử lý trong memory

Data in use là dữ liệu đang được process, tính toán hoặc hiển thị. Encryption at rest/in transit không bảo vệ hoàn toàn dữ liệu khi ứng dụng cần đọc plaintext.

Rủi ro:
- Memory dump hoặc crash dump chứa payload.
- Debugger hoặc profiler đọc process memory.
- Log statement in object hoặc exception.
- Shared memory hoặc temporary file.
- Browser storage hoặc client cache.
- Notebook hoặc analytics workspace lưu intermediate data.

Biện pháp:
- Giảm thời gian giữ dữ liệu trong memory khi có thể.
- Giới hạn process debugging và dump access.
- Redact trước logging/telemetry.
- Tách workload và user context.
- Bảo vệ temporary file và swap theo platform policy.
- Dùng secure enclave/confidential computing chỉ khi yêu cầu và threat model phù hợp.
- Không coi mã hóa memory là giải pháp chung cho mọi workload.

## 12. Identity và authorization trên data flow

Mỗi flow cần xác định principal thực hiện, resource được truy cập và action được phép.

### 12.1. Human identity

User authentication cần gắn với session/token đã xác minh. Authorization phải dựa trên role, attribute, relationship, tenant và resource scope.

### 12.2. Workload identity

Service account hoặc workload identity cần được cấp riêng cho từng workload hoặc trust domain. Tránh dùng một shared credential có quyền đọc mọi data store.

### 12.3. Service-to-service

Xác thực service caller, kiểm tra audience/scope và giới hạn endpoint/action. Không tin header identity do client tùy ý gửi nếu gateway chưa xác minh và bảo vệ header đó.

### 12.4. Object-level authorization

Mỗi request cần kiểm tra caller có quyền trên record/object cụ thể. Đăng nhập thành công không có nghĩa user được đọc mọi object có ID hợp lệ.

### 12.5. Tenant isolation

Tenant context phải lấy từ token/identity đã xác minh hoặc mapping server-side. Không tin tenant_id do client gửi nếu chưa được kiểm tra.

### 12.6. Least privilege

Cấp quyền đọc field, table, topic, bucket và operation đúng nhu cầu. Tách read, write, export, delete, administer và manage key.

## 13. Data flow qua API và microservices

API là đường truyền phổ biến của dữ liệu nhạy cảm. Cần kiểm soát cả inbound và outbound flow.

### 13.1. Inbound request

- Xác thực caller.
- Kiểm tra authorization theo object và action.
- Validate schema, size, encoding và content type.
- Giới hạn field và nested object.
- Chống replay hoặc duplicate operation khi cần.
- Không log body nhạy cảm mặc định.

### 13.2. Outbound response

Dùng schema/DTO allowlist. Tránh trả internal field, secret reference, hidden attribute hoặc nested relation ngoài mục đích.

### 13.3. Service-to-service

Xác định data contract, caller identity, scope, timeout, retry và failure behavior. Một service không nên truyền toàn bộ record chỉ vì downstream có thể dùng một phần.

### 13.4. API gateway

Gateway có thể thực hiện authentication, rate limit, schema validation và logging. Application vẫn cần authorization object-level và business rule; gateway không phải control duy nhất.

### 13.5. GraphQL và nested query

Kiểm soát field-level authorization, resolver scope, query depth/cost và nested relationship. Một field nhạy cảm không được lộ chỉ vì caller có quyền đọc object cha.

## 14. Queue, event stream và asynchronous flow

Queue và event stream làm dữ liệu tồn tại lâu hơn request và có thể có nhiều consumer.

### 14.1. Event minimization

Chỉ đưa field consumer cần vào event. Tránh publish full database row hoặc toàn bộ customer profile.

### 14.2. Producer và consumer identity

Tách quyền publish, subscribe, manage topic và read dead-letter queue. Consumer chỉ được đọc topic/partition thuộc use case.

### 14.3. Retention và replay

Message có thể tồn tại trong broker, replica, archive và dead-letter queue. Xác định retention, replay authorization và deletion behavior.

### 14.4. Schema evolution

Schema change có thể thêm field nhạy cảm. Review classification và consumer list trước khi publish version mới.

### 14.5. Retry và dead-letter

Payload trong retry queue hoặc dead-letter queue vẫn là dữ liệu nhạy cảm. Giới hạn access, retention, export và support tooling.

### 14.6. Duplicate delivery

Dùng idempotency và event identity để tránh xử lý lặp gây giao dịch hoặc chia sẻ dữ liệu ngoài ý muốn.

## 15. Log, trace, metric và telemetry

Observability là một data flow độc lập. Log hoặc trace có thể thu thập payload, token, identifier, URL và thông tin nội bộ.

### 15.1. Log minimization

Ghi event, outcome và identifier đã giảm nhạy cảm. Không log password, access token, session cookie, private key hoặc full payment data.

### 15.2. Trace attributes

Không đặt PII, token hoặc raw request body vào span attribute. Attribute có thể được export tới SaaS observability provider và lưu lâu hơn application log.

### 15.3. Metric labels

Tránh label chứa user ID, email, account number hoặc high-cardinality identifier. Metric có thể được chia sẻ rộng và retention dài.

### 15.4. Redaction

Redact ở source hoặc instrumentation trước khi gửi ra khỏi trust boundary. Redaction ở dashboard không xóa dữ liệu đã được ingest.

### 15.5. Access và retention

Giới hạn người có thể tìm kiếm raw log/trace. Đặt retention theo mục đích và phân loại; tách quyền vận hành khỏi quyền xem nội dung nhạy cảm.

### 15.6. Debug và support bundle

Debug mode có thể ghi thêm payload. Bật có thời hạn, có approval, giới hạn scope và xác minh tắt sau khi xử lý.

## 16. Cache, search index và temporary store

Cache và index thường bị bỏ quên khi đánh giá data flow.

### 16.1. Cache

Cache có thể lưu session, profile, response, token hoặc query result. Cần TTL, access control, namespace/tenant isolation và invalidation.

### 16.2. Shared cache

Không để key collision hoặc thiếu tenant scope làm dữ liệu tenant A trả về cho tenant B. Cache key phải bao gồm context cần thiết và server phải enforce authorization.

### 16.3. Search index

Index có thể giữ bản sao dữ liệu sau khi record gốc bị sửa/xóa. Đảm bảo update/delete propagation và field-level access control.

### 16.4. Temporary file

Export, report, upload staging và processing file cần owner, TTL, path isolation, encryption và cleanup. Không đặt file tạm trong web root hoặc shared directory không kiểm soát.

### 16.5. Browser/client cache

Sensitive response cần cache directive phù hợp. Xem xét local storage, IndexedDB, browser cache, service worker và screenshot/download path.

## 17. Backup, replica, archive và disaster recovery

Backup và replica mở rộng data flow vượt ra ngoài hệ thống chính.

Cần xác định:
- Data store nguồn và destination.
- Region/account và encryption key.
- Backup operator và restore approver.
- Retention và immutable backup policy.
- Replica lag và consistency.
- Quyền đọc, export và restore.
- Test restore và data masking.
- Deletion propagation.
- Recovery environment và access review.

### 17.1. Restore là một data flow mới

Restore có thể đưa dữ liệu nhạy cảm vào môi trường khác hoặc khôi phục credential cũ. Review target, owner, access, masking và network trước khi restore.

### 17.2. Backup không phải archive vô thời hạn

Định nghĩa mục đích và thời gian lưu. Kiểm tra bản backup hết hạn được xóa hoặc xử lý theo policy.

### 17.3. Immutable backup

Immutable storage giúp chống sửa/xóa trái phép nhưng không tự ngăn người có quyền đọc dữ liệu. Cần encryption, access control và audit.

## 18. Third-party processor và data sharing

Khi dữ liệu được gửi tới nhà cung cấp, SaaS, analytics, payment gateway hoặc đối tác, trust boundary và trách nhiệm thay đổi.

### 18.1. Xác định bên nhận

Ghi recipient, legal entity, service, region, subprocessor và data category. Không chỉ ghi tên sản phẩm hoặc hostname.

### 18.2. Purpose và data scope

Xác định mục đích, field, frequency, retention, onward transfer và quyền sử dụng dữ liệu. Chỉ gửi phần tối thiểu cần thiết.

### 18.3. Contract và governance

Đánh giá hợp đồng, DPA hoặc điều khoản bảo mật theo policy và pháp luật áp dụng. Ghi rõ breach notification, deletion, audit, subprocessor và data return.

### 18.4. Technical controls

Dùng TLS, authentication, scoped API key, signed request, IP/network restriction khi phù hợp, rate limit và audit. Credential cho vendor cần owner và rotation.

### 18.5. Data return và deletion

Khi kết thúc hợp đồng, xác định cách export, xác minh deletion, xử lý backup và thu hồi integration credential.

### 18.6. Cross-border flow

Ghi region nguồn/đích, nơi xử lý, nơi backup và nơi support có thể truy cập. Đánh giá yêu cầu chuyển dữ liệu theo quy định và hợp đồng áp dụng; không suy luận chỉ từ region của primary database.

## 19. Data transformation, masking và tokenization

Transformation có thể giảm rủi ro nhưng không tự động làm dữ liệu vô danh.

### 19.1. Masking

Thay thế hoặc che một phần field để giảm khả năng nhận diện. Xác định masking có irreversible hay có thể khôi phục và ai được truy cập bản gốc.

### 19.2. Tokenization

Thay dữ liệu gốc bằng token; mapping được lưu trong vault hoặc service riêng. Bảo vệ tokenization service và mapping store vì chúng có thể khôi phục liên kết.

### 19.3. Pseudonymization

Thay identifier trực tiếp bằng identifier giả. Dữ liệu vẫn có thể là personal data nếu có thể liên kết lại bằng thông tin bổ sung.

### 19.4. Anonymization

Đánh giá khả năng tái nhận diện bằng dữ liệu phụ trợ, uniqueness, granularity và repeated release. Không gọi dữ liệu là anonymous chỉ vì đã bỏ tên.

### 19.5. Aggregation

Aggregate có thể làm giảm rủi ro nhưng nhóm quá nhỏ hoặc truy vấn chênh lệch có thể tiết lộ cá nhân. Dùng threshold, suppression hoặc privacy technique theo yêu cầu.

### 19.6. Transformation lineage

Ghi rule, version, input classification và output classification. Khi rule thay đổi, review mọi consumer và downstream copy.

## 20. Encryption và key management xuyên suốt flow

Encryption cần được thiết kế tại từng đoạn của flow, không chỉ tại database.

### 20.1. Encryption in transit

Bảo vệ channel và xác minh peer. Xem xét TLS termination tại gateway, proxy hoặc service mesh; dữ liệu có thể trở lại plaintext ở các hop sau.

### 20.2. Encryption at rest

Bảo vệ database, object, queue, log, backup, snapshot và export. Xác minh từng data store thay vì giả định encryption được bật đồng bộ.

### 20.3. Application-level encryption

Có thể mã hóa field trước khi lưu để giới hạn operator hoặc database compromise. Cần thiết kế key access, search, rotation, backup và recovery.

### 20.4. Key separation

Tách key theo environment, workload, tenant hoặc data domain khi threat model yêu cầu. Không dùng chung key cho test và production.

### 20.5. Key rotation và revocation

Xác định key owner, consumer, rotation window và cách re-encrypt dữ liệu. Khi key nghi bị lộ, có kế hoạch revoke và phục hồi.

### 20.6. Encryption không thay access control

Principal có key và quyền đọc data vẫn có thể lấy plaintext. Giới hạn cả quyền data store và quyền key service.

## 21. Data residency và location awareness

Dữ liệu có thể đi qua nhiều location: collection region, processing region, storage region, backup region, support location và subprocessor location.

Cần ghi:
- Nơi dữ liệu được thu thập.
- Nơi ứng dụng xử lý.
- Nơi primary và replica lưu.
- Nơi backup/archive đặt.
- Nơi log/telemetry export.
- Nơi vendor hoặc support có thể truy cập.
- Cơ chế transfer và legal basis theo policy.

Không giả định dữ liệu nằm trong một quốc gia chỉ vì database primary ở đó. CDN, analytics, backup và support tooling có thể tạo thêm transfer.

## 22. Data flow trong multi-tenant system

Trong multi-tenant architecture, một flow có thể mang dữ liệu của nhiều customer hoặc organization.

### 22.1. Tenant-aware data path

Tenant context cần được xác minh tại ingress và giữ đúng qua service, queue, cache, database và analytics. Không tin tenant ID do client tùy ý cung cấp.

### 22.2. Tenant isolation tại mỗi store

Kiểm tra partition, schema, row-level policy, bucket prefix, topic, cache key và search filter. Một control ở API không đủ nếu background worker hoặc export job bỏ qua tenant scope.

### 22.3. Shared analytics

Aggregate data giữa tenant cần purpose, policy và kiểm soát tái nhận diện. Không cho analyst truy cập raw cross-tenant data chỉ vì làm việc trong cùng tổ chức.

### 22.4. Cross-tenant sharing

Chia sẻ có chủ đích cần recipient, fields, expiry, approval và audit. Xác minh consumer không thể dùng object ID để vượt tenant boundary.

### 22.5. Tenant offboarding

Khi tenant kết thúc, xử lý data store, event, backup, export, key, cache, index, integration và evidence theo retention policy.

## 23. Data lineage và downstream dependency

Data lineage mô tả dữ liệu đến từ đâu, đã biến đổi thế nào và được consumer nào sử dụng.

### 23.1. Lineage graph

Ghi source, transformation, destination và owner. Liên kết dataset với job, table, topic, dashboard, model và export.

### 23.2. Downstream discovery

Khi classification hoặc purpose thay đổi, tìm mọi consumer và bản sao downstream. Không chỉ sửa database gốc rồi giả định các bản sao tự cập nhật.

### 23.3. Schema change

Thêm field nhạy cảm vào event hoặc table có thể làm tăng classification của downstream dataset. Review schema contract và consumer impact.

### 23.4. Data quality và integrity

Ghi nguồn, validation, transformation version và provenance. Integrity sai có thể gây quyết định nghiệp vụ hoặc authorization sai.

### 23.5. Lineage không thay authorization

Biết dữ liệu đi đâu không có nghĩa consumer được phép nhận dữ liệu. Mỗi edge cần purpose và authorization riêng.

## 24. Threat modeling cho sensitive data flow

Threat modeling xác định attacker, asset, entry point, boundary, threat và control.

### 24.1. STRIDE gắn với data flow

| Nhóm | Câu hỏi trên flow |
|---|---|
| Spoofing | Sender hoặc workload có thể giả mạo không? |
| Tampering | Payload hoặc metadata có thể bị sửa không? |
| Repudiation | Có đủ audit để truy vết không? |
| Information disclosure | Dữ liệu có thể tới consumer/log sai không? |
| Denial of service | Payload, queue hoặc query có thể làm cạn tài nguyên không? |
| Elevation of privilege | Consumer có thể đọc hoặc sửa dữ liệu ngoài scope không? |

### 24.2. Attack path

Ví dụ: attacker chiếm một worker có quyền subscribe queue rộng, đọc payload nhiều tenant, export ra object storage rồi dùng presigned URL chia sẻ ra ngoài. DFD giúp nhận diện từng boundary và quyền cần giới hạn.

### 24.3. Abuse case

Xem xét:
- User sửa object/tenant ID.
- Service account đọc toàn bộ bucket.
- Debug log ghi full payload.
- Retry queue giữ message sau khi yêu cầu xóa.
- Vendor API key bị lạm dụng để export dữ liệu.
- Analytics join nhiều dataset để tái nhận diện.
- Backup restore vào môi trường ít kiểm soát.

### 24.4. Risk treatment

Ưu tiên theo sensitivity, volume, exposure, privilege, retention, detectability và business impact. Ghi owner, due date, compensating control và residual risk.

## 25. DLP, egress control và data loss prevention

DLP và egress control giúp phát hiện hoặc ngăn dữ liệu nhạy cảm rời khỏi trust boundary.

### 25.1. DLP coverage

Xác định coverage cho email, browser, endpoint, cloud storage, API, database export, SaaS, log và network egress. DLP không thể phát hiện mọi dạng dữ liệu hoặc mọi encoding.

### 25.2. Content inspection

Dùng classification label, pattern, fingerprint hoặc contextual signal. Cần kiểm soát false positive/negative và quy trình exception.

### 25.3. Egress policy

Allowlist destination, protocol, identity và data category. Hạn chế outbound từ workload xử lý dữ liệu nhạy cảm.

### 25.4. Alert và response

Alert cần gắn với owner, flow ID, data class, principal và destination. Có quy trình xác minh, containment và evidence.

### 25.5. Không phụ thuộc DLP đơn lẻ

DLP bổ sung cho minimization, authorization, encryption, logging và governance. Nếu service đã có quyền export toàn bộ dữ liệu, DLP không thể thay thế việc thu hẹp quyền.

## 26. Retention, deletion và data subject request

Retention cần gắn với purpose và policy. Mỗi store, replica và downstream copy cần có quy tắc xử lý.

### 26.1. Retention schedule

Ghi loại dữ liệu, mục đích, thời hạn, trigger bắt đầu tính và owner. Phân biệt retention nghiệp vụ, audit, legal hold và backup expiry.

### 26.2. Deletion propagation

Khi xóa record, xác định:
- Primary database.
- Cache và search index.
- Queue/event và dead-letter queue.
- Data warehouse/lake.
- Export, report và file share.
- Third-party processor.
- Replica, snapshot và backup.
- Derived dataset có thể liên kết lại.

### 26.3. Backup limitation

Backup immutable hoặc offline có thể không hỗ trợ xóa từng record ngay. Cần policy cho expiry, restore filtering và không tái đưa dữ liệu đã xóa vào production sau restore.

### 26.4. Deletion verification

Lưu evidence rằng request được xử lý theo policy, nhưng tránh giữ lại chính dữ liệu đã yêu cầu xóa trong ticket hoặc log.

### 26.5. Legal hold

Nếu có legal hold hoặc retention requirement, quy trình cần xác định authority, scope, access restriction và expiry/review.

## 27. Third-party integration và data processor review

Trước khi kết nối một processor mới, lập data flow và đánh giá:
- Data category và fields.
- Purpose và necessity.
- Recipient legal entity và subprocessor.
- Region, transfer path và support access.
- Authentication, encryption và key ownership.
- Retention, deletion và backup.
- Incident notification và audit.
- Contract, DPA và approval theo policy.
- API scope và rate limit.
- Exit, data return và credential revocation.

### 27.1. Sandbox và production

Không gửi dữ liệu thật vào sandbox nếu chưa được phép. Dùng synthetic hoặc masked data. Credential và endpoint của sandbox phải tách khỏi production.

### 27.2. Vendor support

Support access có thể tạo data flow tạm. Dùng just-in-time access, approval, session recording phù hợp, data minimization và expiry.

### 27.3. Subprocessor

Theo dõi subprocessor và nơi họ xử lý dữ liệu. Thay đổi subprocessor hoặc region cần được đánh giá lại theo policy.

## 28. Monitoring và audit sensitive data flow

Monitoring cần quan sát cả metadata của flow và sự kiện truy cập dữ liệu.

### 28.1. Sự kiện cần thu thập

- Data export, download, bulk read và share.
- Principal, workload identity và tenant.
- Resource/dataset và classification.
- Destination, region và protocol.
- Query volume, record count và unusual access pattern.
- Secret/key access và decrypt operation.
- Queue subscription, replay và dead-letter access.
- Log/trace export configuration change.
- Backup/restore và snapshot creation.
- Third-party integration change.
- Retention/deletion operation.
- DLP alert và policy exception.

### 28.2. Tín hiệu bất thường

- Service account đọc lượng record lớn hơn baseline.
- Dữ liệu nhạy cảm được gửi tới domain hoặc region lạ.
- Consumer mới subscribe topic nhạy cảm.
- Export diễn ra ngoài lịch hoặc từ principal lạ.
- Log level thay đổi và payload bắt đầu xuất hiện trong log.
- Tenant context không khớp resource.
- Data store public hoặc share link không expiry.
- Backup được copy sang account không được phê duyệt.
- Dữ liệu bị đọc sau khi access đã thu hồi.
- Deletion job thất bại hoặc downstream copy vẫn còn.

### 28.3. Audit không lưu payload

Ghi actor, action, resource, flow ID, record count, destination và outcome. Không lưu raw payload hoặc secret trong audit log.

### 28.4. Correlation

Liên kết API gateway, application, database, queue, cloud audit, DLP và vendor event bằng request ID/trace ID không nhạy cảm. Tránh dùng PII làm correlation ID nếu không cần.

## 29. Incident response khi sensitive data flow bị lộ

Khi nghi ngờ dữ liệu nhạy cảm đi sai nơi hoặc bị truy cập trái phép:

### Bước 1: Xác định phạm vi

Ghi flow ID, data category, source, destination, tenant, principal, time window, volume và systems involved. Không sao chép payload vào ticket.

### Bước 2: Bảo toàn bằng chứng

Thu thập access log, API event, database audit, queue event, cloud audit, DLP alert, network flow và processor evidence. Bảo vệ integrity và access của evidence.

### Bước 3: Containment

Theo incident commander:
- Dừng hoặc giới hạn flow bị ảnh hưởng.
- Thu hồi token, key hoặc service identity nghi bị lạm dụng.
- Chặn destination hoặc consumer không được phê duyệt.
- Tạm dừng export, queue subscription hoặc integration liên quan.
- Cô lập resource bị public hoặc share sai.
- Giữ lại evidence trước khi cleanup làm mất dấu vết.

### Bước 4: Xác định dữ liệu và người bị ảnh hưởng

Xác định field, record count, classification, tenant, recipient, region và thời gian. Xác minh dữ liệu có được tải xuống, lưu lại hoặc chuyển tiếp không.

### Bước 5: Đánh giá nghĩa vụ

Theo policy, hợp đồng và quy định áp dụng, xác định cần thông báo cho privacy/legal, customer, regulator hoặc processor nào và trong thời hạn nào. Không tự suy đoán nghĩa vụ pháp lý từ một chỉ dấu kỹ thuật đơn lẻ.

### Bước 6: Khắc phục

Thu hẹp authorization, sửa data minimization, xóa bản sao không hợp lệ theo policy, rotate credential, sửa retention và bổ sung DLP/monitoring.

### Bước 7: Phục hồi

Chỉ bật lại flow sau khi xác minh recipient, identity, purpose, encryption, data scope và monitoring. Kiểm tra downstream consumer.

### Bước 8: Rút kinh nghiệm

Cập nhật DFD, inventory, threat model, contract, data classification và regression test. Ghi owner và thời hạn cho từng remediation.

## 30. Quy trình kiểm thử sensitive data flow có kiểm soát

### Bước 1: Xác nhận scope

Ghi flow ID, source, destination, data category, tenant, principal, environment, protocol và thao tác được phép. Xác định rõ external system và region trong scope.

### Bước 2: Thu thập DFD và inventory read-only

Lấy service, store, queue, API, log, backup, processor, identity và trust boundary. Không truy xuất payload thật nếu metadata đủ để xác minh.

### Bước 3: Xác minh classification và purpose

Đối chiếu field với classification, purpose, owner và retention. Kiểm tra consumer chỉ nhận field cần thiết.

### Bước 4: Kiểm tra authorization

Dùng principal test và synthetic record để xác minh access đúng tenant/resource. Thử negative case với fixture khác tenant, không đọc dữ liệu thật ngoài scope.

### Bước 5: Kiểm tra transport và storage

Xác minh TLS, peer identity, encryption, key policy, backup và replica metadata. Không export key hoặc secret value.

### Bước 6: Kiểm tra copy và observability

Kiểm tra log, trace, metric, cache, queue, dead-letter, export và support bundle bằng canary value không nhạy cảm.

### Bước 7: Kiểm tra third-party

Xác minh endpoint, identity, region, scope, retention và deletion behavior bằng sandbox/fixture được phê duyệt.

### Bước 8: Kiểm tra lifecycle

Dùng record fixture để kiểm tra retention, deletion propagation, cache invalidation và downstream cleanup. Không xóa dữ liệu production để thử.

### Bước 9: Kiểm tra monitoring

Tạo event test được phê duyệt để xác minh audit, DLP và alert. Không tạo bulk export hoặc traffic lớn ngoài scope.

### Bước 10: Ghi bằng chứng

Ghi flow ID, policy version, principal test, destination, control result và timestamp. Redact payload, PII, token và secret.

## 31. Ví dụ lệnh kiểm tra read-only

Các lệnh sau minh họa cách xem metadata hoặc quyền trong môi trường được phê duyệt. Thay tên placeholder bằng resource hợp lệ; không dump dữ liệu nhạy cảm.

Xem subscription của một topic Kafka bằng công cụ quản trị được cấu hình read-only:

~~~bash
kafka-consumer-groups --bootstrap-server BROKER --describe --group GROUP_ID
~~~

Xem schema/table metadata trong PostgreSQL:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema');
~~~

Xem quyền của role trên table trong PostgreSQL:

~~~sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'APP_SCHEMA';
~~~

Xem metadata Kubernetes Secret reference trong Pod spec mà không đọc Secret value:

~~~bash
kubectl get pod POD_NAME -n NAMESPACE -o jsonpath='{range .spec.containers[*].env[*]}{.name}{" "}{.valueFrom.secretKeyRef.name}{"\n"}{end}'
~~~

Kiểm tra quyền đọc Secret của principal hiện tại:

~~~bash
kubectl auth can-i get secrets -n NAMESPACE
~~~

Xem trạng thái repository chứa DFD hoặc data contract:

~~~bash
git status --short --branch
~~~

Các lệnh có thể hiển thị schema, tên topic, namespace hoặc metadata nội bộ. Review output trước khi lưu/chia sẻ. Không dùng lệnh SELECT toàn bộ record, export bucket, dump queue payload hoặc đọc Secret object trong bước inventory read-only.

## 32. Ví dụ thực tế: luồng dữ liệu thanh toán

Một ứng dụng thương mại điện tử nhận đơn hàng và xử lý thanh toán qua payment processor. Dữ liệu gồm customer ID, email, order ID, amount, currency, payment token và trạng thái giao dịch.

Quy trình đánh giá:

1. **Collection:** frontend gửi dữ liệu đơn hàng qua HTTPS; server xác thực user và kiểm tra quyền trên order.
2. **Minimization:** application chỉ gửi processor các field cần thiết; không gửi password hoặc customer profile đầy đủ.
3. **Tokenization:** payment details nhạy cảm được xử lý bởi provider; hệ thống lưu payment token và transaction reference theo thiết kế.
4. **Identity:** payment service dùng workload identity và API credential scope hẹp.
5. **Transport:** kết nối tới processor xác minh TLS và endpoint allowlist.
6. **Storage:** order database lưu token/reference và trạng thái; encryption và access policy được áp dụng.
7. **Event:** message queue chỉ nhận order ID, status và amount cần cho consumer; không đưa raw payment data vào event.
8. **Analytics:** warehouse nhận dữ liệu đã giảm định danh hoặc aggregate phù hợp mục đích.
9. **Logging:** log ghi request ID, outcome và provider reference; không ghi token hoặc payment payload.
10. **Backup:** database backup được mã hóa, quyền restore giới hạn và retention rõ.
11. **Third party:** contract, region, subprocessor, retention và deletion được review.
12. **Deletion:** yêu cầu xóa được xử lý trên primary store và downstream copy theo policy; transaction record cần giữ theo nghĩa vụ áp dụng được quản lý riêng.
13. **Monitoring:** alert khi payment service export volume bất thường hoặc gọi endpoint không nằm trong allowlist.
14. **Incident:** khi API credential nghi bị lộ, revoke/rotate, dừng flow, xác định transaction và recipient bị ảnh hưởng.

Kết quả mong muốn là mỗi consumer chỉ nhận phần dữ liệu cần thiết, credential có scope hẹp và mọi bản sao đều có owner, retention và audit.

## 33. Mẫu inventory cho sensitive data flow

Ví dụ metadata minh họa, không chứa dữ liệu khách hàng thật:

~~~yaml
flow_id: ORDER-PAYMENT-01
business_purpose: process_order_payment
owner:
  business: commerce-platform
  technical: payment-service-team
data:
  classification: confidential
  elements:
    - order_id
    - customer_reference
    - amount
    - currency
    - payment_token
  excluded:
    - account_password
    - raw_payment_credential
source:
  system: order-api
  identity: order-api-workload
destination:
  system: approved-payment-processor
  region: approved-region
  identity: payment-api-client
processing:
  minimization: enabled
  tokenization: provider_managed
  validation: schema_and_business_rules
transport:
  protocol: HTTPS
  tls_verification: required
  destination_allowlist: enabled
storage:
  primary: order-database
  encryption_at_rest: enabled
  backup: encrypted
  retention: approved-records-policy
consumers:
  - payment-status-worker
  - finance-reconciliation
logging:
  raw_payload: prohibited
  correlation_id: non_sensitive
  redaction: enabled
third_party:
  contract_review: required
  subprocessor_review: required
  deletion_process: documented
monitoring:
  unusual_export: alerted
  destination_change: alerted
  access_audit: enabled
review:
  data_owner: commerce-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật cần xác minh data element, recipient, region, identity, contract, retention và control. Không ghi raw data, token hoặc secret vào inventory.

## 34. Những sai lầm thường gặp

**Chỉ vẽ request-response chính:** cache, queue, log, backup và analytics có thể giữ bản sao.

**Classification cả database là internal:** một số field có thể thuộc mức restricted và cần control riêng.

**Cho mọi consumer nhận full record:** làm tăng blast radius và vi phạm data minimization.

**Tin TLS là đủ:** TLS không thay authorization, minimization, key management hoặc endpoint validation.

**Coi internal network là trusted:** service nội bộ vẫn có thể bị compromise hoặc cấu hình sai.

**Log payload để debug:** log/trace có thể trở thành data store nhạy cảm thứ hai.

**Dùng tenant ID từ client:** background worker hoặc API có thể xử lý nhầm dữ liệu tenant khác.

**Không kiểm soát queue replay:** message cũ có thể được đọc lại sau khi quyền hoặc purpose thay đổi.

**Quên dead-letter queue:** payload có thể tồn tại lâu và được truy cập bởi operator rộng.

**Cho rằng masking đồng nghĩa anonymization:** dữ liệu có thể tái nhận diện qua mapping hoặc dữ liệu phụ trợ.

**Bỏ qua backup và replica:** dữ liệu đã xóa khỏi primary vẫn có thể tồn tại ở bản sao.

**Không đánh giá vendor subprocessor:** dữ liệu có thể đi tiếp tới bên khác mà inventory không ghi nhận.

**Dùng chung key cho nhiều môi trường:** compromise test có thể ảnh hưởng production.

**Không kiểm tra data lineage:** không biết consumer downstream sau khi schema hoặc purpose thay đổi.

**Dựa vào DLP đơn lẻ:** DLP không thay minimization, access control và governance.

**Không kiểm tra deletion propagation:** yêu cầu xóa có thể chỉ được xử lý ở database chính.

## 35. Checklist rà soát sensitive data flow

- [ ] Mọi flow quan trọng có Flow ID, purpose và owner.
- [ ] Data element được phân loại ở mức field hoặc dataset phù hợp.
- [ ] Source, process, destination và external entity được lập bản đồ.
- [ ] DFD đánh dấu trust boundary, store, channel và identity.
- [ ] Consumer chỉ nhận field cần thiết.
- [ ] Purpose và recipient được phê duyệt theo policy.
- [ ] Tenant context được xác minh và giữ xuyên suốt flow.
- [ ] Object-level authorization được thực thi ở mỗi service.
- [ ] Workload identity riêng và least privilege.
- [ ] TLS, peer verification và message integrity phù hợp.
- [ ] Encryption at rest bao phủ database, object, queue, log và backup.
- [ ] Key có owner, access policy, rotation và audit.
- [ ] Data in use, dump, debug và temporary file được bảo vệ.
- [ ] API response dùng schema/DTO allowlist.
- [ ] Queue/topic có producer, consumer, ACL, retention và replay policy.
- [ ] Log/trace/metric không chứa secret hoặc payload nhạy cảm.
- [ ] Cache, search index và temporary store có tenant isolation và TTL.
- [ ] Backup, replica, snapshot và archive có owner và retention.
- [ ] Third-party processor, subprocessor và region được inventory.
- [ ] Contract, deletion và incident notification được review theo policy.
- [ ] Masking/tokenization/pseudonymization có đánh giá re-identification.
- [ ] Data lineage và downstream consumer được ghi nhận.
- [ ] DLP và egress monitoring bao phủ flow quan trọng.
- [ ] Retention, deletion và legal hold có quy trình rõ.
- [ ] Monitoring ghi actor, action, resource, destination và outcome.
- [ ] Có alert cho bulk read, unusual export và destination change.
- [ ] Có incident response và evidence handling.
- [ ] Access review và data flow review được thực hiện định kỳ.
- [ ] Inventory được cập nhật khi thêm service, field, consumer hoặc processor.
- [ ] Exception có owner, scope, expiry và compensating control.

## 36. Kết luận

Sensitive data flow là toàn bộ hành trình của dữ liệu nhạy cảm qua con người, ứng dụng, service, store, network, log, backup và bên thứ ba. Attack surface không chỉ nằm ở nơi dữ liệu được lưu mà còn ở mọi điểm dữ liệu được thu thập, biến đổi, truyền, sao chép, hiển thị hoặc xóa.

Thiết kế an toàn cần classification rõ, inventory và DFD có trust boundary, purpose cụ thể, data minimization, identity và authorization tại từng consumer, encryption cùng key management phù hợp, và kiểm soát mọi bản sao. Queue, cache, log, telemetry, backup và third-party processor phải được xem như các data store/recipient thực sự. Retention và deletion cần theo lineage để xử lý downstream copy. Monitoring cần phát hiện access và export bất thường mà không tự tạo thêm bản sao payload trong audit. Kiểm thử bằng synthetic/canary data giúp xác minh flow mà không phơi bày dữ liệu thật.

## Thuật ngữ cần nhớ

- **Sensitive data flow:** luồng thu thập, xử lý, truyền, lưu, chia sẻ và xóa dữ liệu nhạy cảm.
- **Data classification:** phân loại dữ liệu theo mức nhạy cảm và tác động.
- **Data Flow Diagram (DFD):** sơ đồ process, data store, external entity, flow và trust boundary.
- **Trust boundary:** ranh giới nơi giả định tin cậy hoặc quyền kiểm soát thay đổi.
- **Data minimization:** chỉ thu thập và chuyển dữ liệu cần thiết.
- **Purpose limitation:** giới hạn sử dụng dữ liệu theo mục đích đã xác định.
- **Data in transit:** dữ liệu đang được truyền giữa các thành phần.
- **Data at rest:** dữ liệu đang được lưu trữ.
- **Data in use:** dữ liệu đang được xử lý trong runtime.
- **Data lineage:** nguồn gốc, biến đổi và consumer downstream của dữ liệu.
- **Data owner:** vai trò chịu trách nhiệm về dữ liệu và mục đích sử dụng.
- **Data processor:** bên xử lý dữ liệu theo mục đích/chỉ thị được xác định.
- **Pseudonymization:** thay identifier trực tiếp bằng giá trị giả, vẫn có thể liên kết lại.
- **Tokenization:** thay dữ liệu gốc bằng token có mapping được bảo vệ.
- **Anonymization:** xử lý để dữ liệu không còn nhận diện được cá nhân theo tiêu chí áp dụng.
- **DLP:** Data Loss Prevention, kiểm soát và phát hiện rò rỉ dữ liệu.
- **Retention:** thời gian và điều kiện lưu giữ dữ liệu.
- **Deletion propagation:** lan truyền việc xóa tới cache, index, replica và bản sao downstream.
- **Workload identity:** danh tính của ứng dụng hoặc service.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

