# Data flow evidence: thu thập và xác minh bằng chứng về luồng dữ liệu

**Data flow evidence** là tập hợp bằng chứng có thể kiểm tra được, dùng để chứng minh dữ liệu thực sự đi từ đâu, qua thành phần nào, vượt qua ranh giới tin cậy nào, được xử lý hoặc biến đổi ra sao và đi đến đích nào. Bằng chứng có thể đến từ thiết kế kiến trúc, cấu hình triển khai, log, trace, event, schema, kiểm tra quyền, network telemetry, kiểm thử có kiểm soát và hồ sơ vận hành.

Một sơ đồ luồng dữ liệu cho biết kiến trúc dự kiến. Nó không tự chứng minh hệ thống đang chạy đúng như sơ đồ. Một log đơn lẻ có thể cho biết một request đã đến service, nhưng chưa chắc chứng minh dữ liệu nào được đọc, có được gửi sang hệ thống khác hay không, hoặc có bị ghi vào file tạm. Vì vậy, đánh giá bảo mật cần liên kết nhiều nguồn bằng chứng với cùng một hoạt động, tài sản, thời điểm và phiên bản triển khai.

Trong quản lý attack surface, bằng chứng luồng dữ liệu giúp xác định nơi dữ liệu nhạy cảm được thu thập, sao chép, biến đổi, lưu trữ, chia sẻ và xóa. Nó hỗ trợ xác minh trust boundary, quyền truy cập, mã hóa, logging, retention, data residency, third-party integration và đường đi của dữ liệu khi có sự cố. Mục tiêu là tạo ra một mô tả có thể truy nguyên và kiểm chứng, đủ để đánh giá rủi ro, ưu tiên kiểm soát và điều tra mà không thu thập quá mức dữ liệu cá nhân hoặc bí mật.

## Data flow evidence nằm ở đâu trong kiến trúc?

Luồng dữ liệu có thể đi qua browser/mobile client, API gateway, application service, message broker, worker, database, object storage, analytics platform, SaaS và đối tác bên ngoài. Mỗi lần dữ liệu đi qua một thành phần, giao thức, tài khoản dịch vụ hoặc trust boundary đều có thể tạo bằng chứng cần thiết.

~~~mermaid
flowchart LR
    SRC[Source<br/>User / Device / Partner] --> EDGE[Ingress<br/>DNS / WAF / API Gateway]
    EDGE --> APP[Application service]
    APP --> BUS[Queue / Event bus]
    APP --> DB[(Database)]
    BUS --> WORKER[Background worker]
    WORKER --> STORE[(Object storage)]
    WORKER --> EXT[External processor]
    APP --> OBS[Logs / Metrics / Traces]
    BUS --> OBS
    DB --> AUDIT[Audit evidence]
    STORE --> AUDIT
    EXT --> RECEIPT[Partner receipt / callback]
    RECEIPT --> AUDIT
    OBS --> CORR[Evidence correlation]
    AUDIT --> CORR
    CORR --> REVIEW[Flow verification]
~~~

Sơ đồ mô tả các nguồn evidence có thể được liên kết. Không phải hệ thống nào cũng có đầy đủ telemetry ở mọi chặng. Khi một chặng không có log hoặc trace, cần ghi rõ giới hạn quan sát thay vì suy luận rằng dữ liệu không đi qua đó.

### Những câu hỏi bằng chứng phải trả lời

- Dữ liệu được tạo ra hoặc thu thập ở đâu?
- Chủ thể nào hoặc hệ thống nào khởi tạo hoạt động?
- Dữ liệu thuộc loại nào và có độ nhạy cảm ra sao?
- Thành phần nào đọc, ghi, biến đổi, sao chép hoặc truyền dữ liệu?
- Giao thức, endpoint, queue, topic, bucket hoặc database nào được sử dụng?
- Dữ liệu đi qua trust boundary hoặc network zone nào?
- Identity nào thực hiện thao tác và quyền nào được áp dụng?
- Dữ liệu được mã hóa ở đường truyền và khi lưu trữ như thế nào?
- Dữ liệu được gửi cho processor, vendor hoặc region nào?
- Bản sao, cache, log, backup và file tạm tồn tại trong bao lâu?
- Bằng chứng nào xác nhận hoạt động đã hoàn tất hoặc thất bại?
- Có khoảng trống telemetry nào khiến kết luận chưa chắc chắn?

## Phân biệt sơ đồ, khai báo và bằng chứng thực tế

Các loại thông tin về data flow có vai trò khác nhau. Không nên coi mọi tài liệu mô tả là bằng chứng runtime.

| Loại thông tin | Điều nó cho biết | Giới hạn |
|---|---|---|
| Data flow diagram | Thành phần, luồng và trust boundary dự kiến | Có thể lỗi thời hoặc chưa phản ánh runtime |
| Architecture decision/design | Lý do và thiết kế kiểm soát được lựa chọn | Không chứng minh cấu hình đang áp dụng |
| API/schema contract | Cấu trúc payload, endpoint và field được hỗ trợ | Không cho biết mọi dữ liệu thực tế đã đi qua |
| IaC/configuration | Desired state của resource và kết nối | Có thể khác actual state hoặc runtime behavior |
| Runtime log | Sự kiện mà thành phần ghi nhận | Có thể thiếu, bị lọc, sai thời gian hoặc bị sửa |
| Distributed trace | Quan hệ giữa các span trong một request | Không nhất thiết ghi nội dung payload hoặc mọi async hop |
| Network telemetry | Kết nối, địa chỉ, cổng, byte và thời điểm | Thường không chứng minh chính xác nội dung dữ liệu |
| Database audit | Hoạt động truy cập hoặc thay đổi database | Không bao phủ dữ liệu trước/sau database |
| Test evidence | Hành vi quan sát được trong một tình huống kiểm thử | Chỉ áp dụng cho scope, thời điểm và điều kiện đã test |
| Partner receipt | Hệ thống ngoài xác nhận nhận hoặc xử lý | Cần xác minh identity, tính toàn vẹn và ý nghĩa receipt |

Kết luận tốt thường dựa trên nhiều lớp: thiết kế xác định luồng dự kiến, cấu hình xác định endpoint được phép, telemetry cho biết hoạt động thực tế, còn kiểm thử xác nhận hành vi trong điều kiện cụ thể.

## Xác định phạm vi và phân loại dữ liệu

Trước khi thu thập evidence, cần xác định loại dữ liệu và ranh giới cần đánh giá. Không thể chọn đúng telemetry nếu không biết dữ liệu nào cần theo dõi và câu hỏi bảo mật nào cần trả lời.

### Phân loại dữ liệu

Nhóm dữ liệu thường gặp:

- Dữ liệu định danh cá nhân, thông tin liên hệ và tài khoản.
- Thông tin xác thực, token, session identifier và khóa bí mật.
- Dữ liệu tài chính, thanh toán và giao dịch.
- Dữ liệu sức khỏe hoặc dữ liệu nhạy cảm theo quy định.
- Nội dung nghiệp vụ, tài liệu nội bộ và intellectual property.
- Telemetry, log, trace, crash dump và support bundle.
- Metadata như tenant ID, device ID, IP, location hoặc usage pattern.
- Dữ liệu dẫn xuất, bản tổng hợp, embedding, feature và bản sao.

Metadata cũng có thể nhạy cảm. Một trace không chứa payload vẫn có thể tiết lộ tenant, người dùng, endpoint nội bộ, tên tài nguyên hoặc mô hình hoạt động. Phân loại cần xét cả khả năng liên kết dữ liệu và nguy cơ suy luận.

### Xác định lifecycle

Với từng loại dữ liệu, ghi lại:

1. Collection: nơi và lý do thu thập.
2. Ingress: endpoint, giao thức và identity tiếp nhận.
3. Processing: service, worker, rule hoặc model xử lý.
4. Transformation: masking, tokenization, aggregation, enrichment hoặc format conversion.
5. Storage: database, object store, cache, index và backup.
6. Sharing: API, queue, export, vendor và analytics destination.
7. Retention: thời hạn hoạt động và archive.
8. Deletion: xóa, tombstone, crypto-erasure hoặc hết hạn backup.

Một flow có thể có nhiều nhánh và nhiều bản sao. Evidence cần theo dõi cả nhánh lỗi, retry, dead-letter queue, cache, log và bản export, không chỉ đường xử lý thành công chính.

## Data flow inventory và flow identifier

Mỗi luồng nên có định danh ổn định để liên kết sơ đồ, telemetry, test, risk và owner. Không dùng tên service chung làm định danh duy nhất nếu service có nhiều flow khác nhau.

Một flow record nên chứa:

| Trường | Nội dung |
|---|---|
| Flow ID | Định danh ổn định của luồng |
| Flow name | Tên nghiệp vụ dễ hiểu |
| Owner | Team chịu trách nhiệm |
| Source | User, device, service, database hoặc partner |
| Entry point | API, topic, upload, webhook, scheduled job |
| Data classes | Loại dữ liệu và mức nhạy cảm |
| Processing components | Service, worker, library, model và platform |
| Transformations | Masking, encryption, aggregation, tokenization |
| Destinations | Database, bucket, queue, SaaS, partner hoặc region |
| Trust boundaries | Zone, account, tenant, network và organization |
| Identity and policy | Principal, permission, purpose và approval |
| Protocol | HTTPS, gRPC, database protocol, queue hoặc file transfer |
| Protection | TLS, encryption at rest, key ownership và integrity |
| Retention/deletion | TTL, archive, backup và deletion evidence |
| Evidence sources | Log, trace, audit event, config snapshot và test |
| Version | Schema, service release, deployment và policy version |
| Review | Last verified, next review và change trigger |

Flow ID cần được đưa vào metadata của trace/event khi phù hợp. Nếu không thể gắn ID trực tiếp, dùng mapping versioned giữa route, topic, schema, resource và flow. Mapping cần có hiệu lực theo thời gian để tránh gán nhầm telemetry của release cũ vào flow mới.

## Thu thập evidence tại từng chặng

### Source và ingress

Evidence tại source/ingress có thể gồm:

- API gateway/WAF access event.
- Authentication event và identity provider audit.
- Request ID, route, method, client application và timestamp.
- Schema version, content type, payload size và validation result.
- Upload metadata, file digest và malware scan result.
- Webhook sender identity, signature verification và replay check.

Không ghi toàn bộ request body chỉ để chứng minh luồng. Ưu tiên metadata, field classification, payload digest nếu phù hợp và kết quả validation. Nếu phải lưu mẫu payload để điều tra, cần approval, masking, giới hạn truy cập và retention ngắn.

### Application service và transformation

Service evidence nên cho biết:

- Component/build version và deployment environment.
- Flow ID, operation name và correlation ID.
- Input/output schema version.
- Transformation đã áp dụng, ví dụ redaction hoặc tokenization.
- Authorization decision reference và policy version.
- Destination logical ID hoặc resource reference.
- Result, error class và retry state.

Không log giá trị secret hoặc dữ liệu cá nhân nguyên văn. Để xác minh masking, có thể dùng test fixture tổng hợp, assertion, policy result và checksum của artifact test thay vì lưu payload thật.

### Queue và asynchronous processing

Queue làm mất quan hệ request-response trực tiếp. Evidence cần nối producer, message và consumer:

- Producer service identity và publish event ID.
- Topic/queue, schema version và message key.
- Message ID, correlation ID và causation ID.
- Timestamp publish, receive, retry và completion.
- Consumer identity, worker version và result.
- Dead-letter reason và replay reference.

Không dùng message ID đơn lẻ thay cho correlation ID của nghiệp vụ. Một event có thể tạo nhiều message hoặc một message được xử lý nhiều lần. Cần lưu retry/attempt để nhận biết duplicate và bảo đảm evidence không khẳng định "đã xử lý một lần" khi thực tế có thể đã xử lý nhiều lần.

### Database và storage

Nguồn evidence:

- Database audit log, query/statement event hoặc access event.
- Resource ID, table/collection/bucket reference và operation type.
- Principal/service identity, transaction ID và timestamp.
- Encryption/key reference, region và storage class.
- Object version, retention lock hoặc deletion marker.
- Backup/restore event và lifecycle policy.

Không phải database audit nào cũng ghi đủ row-level detail. Cần hiểu chính xác database engine ghi query, principal hay từng row; không suy luận rằng không có event nghĩa là không có truy cập.

### External processor và partner

Khi dữ liệu rời khỏi ranh giới tổ chức, cần evidence về:

- Đối tác và legal/service purpose được phê duyệt.
- Endpoint, region, account hoặc processor identity.
- TLS peer/certificate identity hoặc cơ chế xác thực API.
- Payload schema, data classes và transformation trước khi gửi.
- Request/reference ID và receipt/callback.
- Retry, timeout, delivery status và deletion/return evidence.
- Hợp đồng, data processing agreement và retention terms liên quan.

Một HTTP 2xx chỉ cho biết một endpoint trả response thành công theo giao thức. Nó không nhất thiết chứng minh processor đã lưu, xóa hoặc xử lý dữ liệu theo yêu cầu. Cần phân biệt transport acknowledgment, business acknowledgment và bằng chứng hoàn thành tác vụ.

## Correlation: liên kết nhiều nguồn bằng chứng

Một hoạt động có thể tạo hàng chục event tại nhiều service. Để dựng lại luồng, cần correlation strategy nhất quán.

### Các identifier thường dùng

- **Trace ID:** liên kết các span trong một distributed trace.
- **Span ID:** định danh một đơn vị công việc trong trace.
- **Request ID:** định danh một request ở một boundary cụ thể.
- **Correlation ID:** liên kết hoạt động nghiệp vụ qua nhiều request hoặc hệ thống.
- **Causation ID:** cho biết event/message nào gây ra event/message hiện tại.
- **Message ID:** định danh message cụ thể.
- **Job ID:** định danh tác vụ nền.
- **Transaction ID:** liên kết thay đổi trong transaction hoặc workflow.
- **Flow ID:** định danh luồng nghiệp vụ được đánh giá.

Không gộp tất cả vào một trường. Trace ID có thể thay đổi khi một tác vụ được tách thành workflow mới; correlation ID nghiệp vụ có thể tồn tại qua nhiều trace. Message ID xác định message, còn causation ID cho biết quan hệ nhân quả.

### Ví dụ trace và event

~~~json
{
  "timestamp": "2026-11-28T13:20:45.120Z",
  "event_name": "data.export.completed",
  "flow_id": "customer-report-export",
  "flow_version": "3",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "correlation_id": "report-job-83912",
  "job_id": "job-83912",
  "actor_ref": "user-ref-184",
  "tenant_ref": "tenant-ref-27",
  "source": "reporting-api",
  "destination": "private-export-store",
  "data_class": ["business-confidential", "personal-data"],
  "schema_version": "5",
  "record_count": 120,
  "authorization_policy": "report-export-v7",
  "result": "success"
}
~~~

Đây là ví dụ metadata minh họa. Actor và tenant reference phải là định danh nội bộ được bảo vệ; nếu log được chuyển sang hệ thống có phạm vi người xem rộng hơn, cần pseudonymize hoặc giới hạn khả năng liên kết. Không đưa access token, email, tên người dùng, file content hoặc dữ liệu nhạy cảm vào event.

## Distributed tracing và giới hạn quan sát

Distributed tracing giúp theo dõi request qua nhiều service. OpenTelemetry là một bộ tiêu chuẩn và công cụ phổ biến để tạo, truyền và thu thập traces, metrics và logs.

Một trace có thể cho biết:

- Service nào gọi service nào.
- Span bắt đầu/kết thúc và latency.
- Status/error và operation name.
- Một số attribute như route, peer service, messaging system.
- Quan hệ parent-child hoặc link giữa các span.

Trace thường không phải bằng chứng đầy đủ về nội dung data flow. Sampling có thể bỏ qua request; instrumentation có thể thiếu ở một service; asynchronous job có thể dùng span link thay vì parent-child; span có thể kết thúc trước khi downstream processing hoàn tất. Cần ghi rõ sampling rate, instrumentation coverage và thời điểm collector mất dữ liệu.

Không bật capture payload mặc định trong tracing. Payload có thể chứa credential, personal data, payment data hoặc business secret. Nếu cần debug nội dung, dùng synthetic data hoặc cơ chế capture có approval, masking, access control và thời hạn rõ.

### Propagation qua message và async boundary

Khi publish message, producer có thể truyền trace context trong message headers. Consumer tiếp tục trace hoặc tạo trace mới có link đến context trước đó. Nếu header do client/partner gửi, không được tin nó như identity hoặc authorization claim; trace context chỉ phục vụ correlation và có thể bị giả mạo.

Trace propagation cần:

- Validate định dạng và giới hạn kích thước header.
- Không cho trace metadata thay thế actor identity.
- Không đưa dữ liệu nhạy cảm vào baggage.
- Dùng span link khi quan hệ xử lý không phải parent-child đơn giản.
- Ghi message ID và causation ID để đối chiếu queue audit.
- Giữ trace context khi retry nhưng tạo attempt identity riêng.

## Network evidence và xác minh trust boundary

Network telemetry có thể cho biết source/destination, protocol, port, byte count, connection time, DNS resolution và firewall decision. Nó giúp xác định dữ liệu có đi qua network zone hoặc endpoint không được dự kiến.

Nguồn evidence:

- Firewall/security group rule và change event.
- VPC/VNet flow log hoặc network flow telemetry.
- DNS query/response log.
- Proxy, service mesh và egress gateway log.
- TLS handshake/certificate metadata.
- API gateway, WAF và load balancer log.
- Packet capture có phạm vi và approval khi thật sự cần.

Network flow không tự chứng minh payload có dữ liệu nào. Một kết nối TLS đến host đã biết không cho biết chính xác field được gửi. Để xác minh data class, cần kết hợp application-level event, schema/contract và test evidence. Packet capture có thể chứa dữ liệu cá nhân hoặc credential; cần kiểm soát chặt, giới hạn thời gian và xóa theo policy.

### Trust boundary evidence

Với mỗi boundary, cần xác định:

- Thành phần ở hai phía và chủ sở hữu.
- Identity dùng để xác thực peer.
- Cơ chế authorization và policy version.
- Protocol và encryption.
- Network route, firewall/egress rule và DNS destination.
- Data class được phép đi qua.
- Logging/audit ở hai phía.
- Exception, failover và fallback path.

Boundary có thể là Internet-to-service, browser-to-API, tenant-to-tenant, application-to-database, cloud account-to-account, internal-to-vendor hoặc production-to-analytics. Một boundary không chỉ là network perimeter; identity, tenant, process, data classification và administrative ownership cũng tạo ranh giới tin cậy.

## Bằng chứng về transformation và data lineage

Dữ liệu có thể thay đổi khi đi qua pipeline. Nếu không ghi nhận transformation, người đánh giá có thể nhầm dữ liệu đã được masking với dữ liệu gốc, hoặc không biết một bản aggregate vẫn có thể tái nhận dạng.

Transformation thường gặp:

- Validation và normalization.
- Encryption/decryption.
- Tokenization và pseudonymization.
- Masking/redaction.
- Aggregation và filtering.
- Enrichment hoặc joining với dataset khác.
- Compression, serialization và format conversion.
- Feature extraction, embedding và model inference.
- Deduplication và retention/deletion.

Evidence nên ghi transformation type, component/version, input/output schema, policy, key reference nếu có và test result. Không ghi key material hoặc plaintext secret.

### Data lineage

Data lineage liên kết dataset hoặc record với nguồn, transformation, job và destination. Nó hữu ích khi cần xác định bản sao nào bị ảnh hưởng bởi một incident, một thay đổi schema hoặc một yêu cầu xóa.

Một lineage record nên có:

- Source dataset/table/topic và version.
- Job/pipeline ID và code/config version.
- Input snapshot hoặc watermark.
- Transformation steps và version.
- Output dataset/object và digest/reference.
- Processing time và region.
- Data classification và owner.
- Downstream consumer hoặc sharing destination.
- Retention/deletion dependency.

Với dữ liệu streaming, lineage có thể theo window, partition hoặc offset thay vì một file hoàn chỉnh. Với dữ liệu tổng hợp, cần ghi nguồn và logic transformation để đánh giá nguy cơ suy luận ngược.

## Integrity, authenticity và chain of custody

Evidence chỉ hữu ích khi người đánh giá có thể tin rằng nó đến từ nguồn được xác định, không bị thay đổi ngoài kiểm soát và được thu thập trong đúng phạm vi.

Các thuộc tính cần xem xét:

- **Authenticity:** xác định hệ thống hoặc identity phát hành evidence.
- **Integrity:** phát hiện evidence bị sửa, xóa hoặc thay thế.
- **Time integrity:** timestamp có nguồn đồng bộ và sai số được hiểu rõ.
- **Completeness:** biết nguồn nào được thu thập, nguồn nào thiếu và sampling ra sao.
- **Provenance:** ghi cách evidence được tạo, chuyển và lưu.
- **Chain of custody:** ghi ai thu thập, truy cập, export, chuyển giao và phân tích evidence.
- **Scope:** liên kết evidence với flow, asset, environment và version cụ thể.

### Cách bảo vệ evidence

- Dùng log store có quyền ghi append-only hoặc cơ chế chống sửa đổi phù hợp.
- Phân tách quyền tạo log, quản trị pipeline và xóa/retention log.
- Đồng bộ thời gian từ nguồn được quản lý; lưu timezone và clock skew nếu có.
- Bảo vệ log bằng encryption và access control.
- Ghi collector version, configuration và ingestion status.
- Dùng checksum hoặc signed manifest cho gói evidence được export.
- Giữ audit về ai truy cập hoặc thay đổi evidence.
- Có retention và legal hold theo policy.
- Kiểm tra restore và khả năng truy xuất evidence định kỳ.

Hash file chỉ phát hiện thay đổi khi digest tham chiếu được bảo vệ. Nếu attacker thay cả file lẫn digest trong cùng vùng ghi, checksum đơn lẻ không bảo đảm authenticity. Cần chữ ký, immutable storage hoặc trust anchor phù hợp.

### Chain of custody cho một gói evidence

Một evidence package có thể gồm:

1. Manifest ghi flow ID, scope, thời gian, asset và mục tiêu thu thập.
2. Danh sách file/event với source, collector, query và timestamp.
3. Digest cho từng artifact và manifest.
4. Chữ ký hoặc identity phát hành package.
5. Access/transfer log và người nhận.
6. Ghi chú redaction, sampling, missing source và limitation.
7. Retention date và handling classification.

Không đưa dữ liệu nhiều hơn mức cần thiết vào evidence package. Nếu cần chia sẻ với vendor hoặc nhóm không có quyền truy cập dữ liệu gốc, tạo bản redacted và giữ bản gốc trong evidence store có kiểm soát.

## Privacy-aware evidence collection

Thu thập càng nhiều log không đồng nghĩa bằng chứng càng tốt. Log và trace có thể trở thành một bản sao dữ liệu nhạy cảm với quyền truy cập rộng hơn hệ thống nghiệp vụ.

Nguyên tắc:

- Thu thập metadata đủ để trả lời câu hỏi; không mặc định lưu payload.
- Pseudonymize actor/customer reference khi không cần danh tính trực tiếp.
- Redact authorization header, cookie, token, password, key và secret.
- Giới hạn attribute cardinality để tránh tạo định danh cá nhân ngoài ý muốn.
- Không ghi nội dung file, query parameter nhạy cảm hoặc SQL literal nếu không cần.
- Phân tách evidence vận hành với nội dung nghiệp vụ.
- Áp dụng access control, encryption, retention và deletion cho telemetry.
- Ghi nhận mục đích và legal basis khi thu thập dữ liệu thuộc diện điều chỉnh.
- Dùng synthetic data cho kiểm thử và minh họa.

Pseudonymization không đồng nghĩa anonymization. Nếu reference có thể được liên kết trở lại một cá nhân bằng bảng mapping hoặc dữ liệu khác, nó vẫn cần được bảo vệ như dữ liệu có khả năng nhận dạng.

## Schema, version và chất lượng evidence

Evidence có thể mất ý nghĩa khi field đổi tên, schema thay đổi, collector nâng cấp hoặc timestamp format không thống nhất. Cần quản lý schema như một giao diện có version.

Các trường metadata hữu ích:

- Event name và schema version.
- Flow ID và flow version.
- Service name, service version và deployment ID.
- Environment, region và account/project reference.
- Timestamp event và ingestion timestamp.
- Trace/request/correlation/message/job IDs.
- Data class và transformation label.
- Source/destination logical reference.
- Policy version và decision reference.
- Result/error class và retry attempt.

### Event time và ingestion time

Event time là thời điểm sự kiện xảy ra theo nguồn phát; ingestion time là lúc collector nhận dữ liệu. Hai giá trị có thể khác nhau do queue, retry, buffering, clock skew hoặc mất kết nối. Khi dựng timeline, cần giữ cả hai và ghi nguồn thời gian.

Không sắp xếp mọi event chỉ theo ingestion time rồi kết luận thứ tự nhân quả. Dùng causation ID, transaction/job ID, sequence/offset và trace link khi có. Nếu clock skew không rõ, ghi khoảng thời gian ước tính thay vì một thứ tự chắc chắn.

### Kiểm tra chất lượng evidence

- Schema hợp lệ và version được hỗ trợ.
- Required fields có mặt.
- Timestamp hợp lệ, timezone rõ.
- ID có format và scope nhất quán.
- Source identity được xác minh.
- Duplicate event và retry được phân biệt.
- Sampling, drop và ingestion lag được đo.
- Collector health và pipeline error được giám sát.
- Redaction được áp dụng trước khi lưu.
- Data retention và access policy có hiệu lực.

Một dashboard xanh không chứng minh evidence đầy đủ. Cần kiểm tra coverage theo từng service, flow, trust boundary và loại dữ liệu.

## Dựng timeline và xác minh một data flow

Khi điều tra, cần kết nối evidence thành một chuỗi hoạt động có thể giải thích. Ví dụ một người dùng tải báo cáo, API tạo job, worker truy vấn database, tạo file và lưu vào object storage.

Quy trình:

1. Chọn flow ID, asset, actor reference và khoảng thời gian.
2. Xác định event đầu tiên ở ingress và request/correlation ID.
3. Tìm trace/span của application service và downstream call.
4. Liên kết queue message bằng message ID, causation ID và job ID.
5. Đối chiếu database audit với query/transaction reference.
6. Đối chiếu storage event với object version/digest.
7. Kiểm tra external call hoặc partner receipt nếu có.
8. Đối chiếu policy version, identity, approval và destination.
9. Ghi event bị thiếu, sampling, timestamp uncertainty và giới hạn kết luận.
10. Đưa timeline, evidence reference và kết luận vào case có kiểm soát.

### Phân biệt quan sát với suy luận

| Phát biểu | Loại kết luận |
|---|---|
| API gateway ghi nhận request ID X lúc 10:03 | Quan sát trực tiếp từ gateway event |
| Trace cho thấy service A gọi worker B | Quan sát trong phạm vi instrumentation |
| Database audit ghi principal P đọc bảng T | Quan sát theo khả năng audit của database |
| Không có event ở hệ thống C | Chưa đủ để kết luận C không nhận dữ liệu |
| Partner trả HTTP 202 | Transport/API acknowledgment, chưa chứng minh xử lý hoàn tất |
| Object storage ghi object version V với digest D | Evidence về object được lưu, không tự chứng minh nội dung đã được xóa ở mọi bản sao |
| Nhiều event có correlation ID giống nhau | Bằng chứng liên kết theo ID; cần đánh giá nguồn phát hành và khả năng giả mạo |

Ghi rõ mức tin cậy và nguồn cho mỗi kết luận. Tránh dùng từ "chứng minh" khi telemetry chỉ hỗ trợ một giả thuyết.

## Ví dụ: xác minh dữ liệu cá nhân đi đến analytics

Một ứng dụng nhận thông tin khách hàng qua API, lưu hồ sơ trong database và phát event đến analytics pipeline. Thiết kế yêu cầu pipeline chỉ nhận customer reference đã pseudonymize cùng các thuộc tính tổng hợp. Người đánh giá cần xác minh dữ liệu gốc không bị gửi nhầm sang topic analytics.

Evidence cần thu thập:

- API schema và ingress event cho biết loại field được nhận.
- Service release/config cho biết transformation version.
- Test evidence xác nhận field trực tiếp được loại bỏ hoặc pseudonymize.
- Producer event metadata và schema version.
- Broker ACL, topic configuration và publish audit.
- Consumer identity và consumer deployment version.
- Data lineage từ topic đến analytics dataset.
- Storage policy, region, retention và downstream sharing.
- Sample synthetic event để xác minh payload shape.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Customer API
    participant DB as Customer DB
    participant T as Transform service
    participant Q as Analytics topic
    participant A as Analytics consumer
    U->>API: Submit customer data
    API->>DB: Store authorized fields
    API->>T: Request analytics event
    T->>T: Validate schema and pseudonymize
    T->>Q: Publish minimized event
    Q->>A: Deliver event
    A->>A: Validate schema and retention
~~~

Kết luận chỉ nên được đưa ra khi evidence từ producer, broker và consumer nhất quán. Nếu chỉ có test chứng minh transformation đúng nhưng không có publish evidence, chưa thể khẳng định mọi event runtime đều đã qua transformation. Nếu topic có nhiều producer, cần xác minh ACL và producer identity cho tất cả nguồn.

## Ví dụ: điều tra dữ liệu được gửi đến endpoint ngoài dự kiến

Một cảnh báo network cho biết service báo cáo tạo kết nối TLS đến domain mới. Cần xác định kết nối có chứa dữ liệu nghiệp vụ hay chỉ là health check/telemetry.

Các bước:

1. Lưu network event, DNS result, source workload, destination IP/domain, port và thời gian.
2. Xác định workload version, service identity, process/container và deployment change.
3. Tìm application trace/log tương ứng bằng time window, trace ID hoặc request reference.
4. Kiểm tra egress proxy/service mesh log và TLS peer identity.
5. Đối chiếu code/config change, feature flag và dependency mới.
6. Xác định request type, schema, data class và destination purpose.
7. Kiểm tra partner allowlist, contract và approval.
8. Nếu có dấu hiệu gửi dữ liệu trái phép, giới hạn egress theo incident process và bảo toàn evidence.
9. Xác định các bản sao đã được gửi, retry hoặc lưu ở destination.
10. Ghi rõ phần nào đã xác minh và phần nào chưa có telemetry.

Network flow chỉ xác nhận có kết nối. Để xác định payload, cần application-level evidence hoặc kiểm thử có kiểm soát. Không giải mã hoặc thu thập payload production tùy tiện chỉ để làm rõ một cảnh báo; cần phạm vi, quyền và phương án bảo vệ dữ liệu.

## Thiết kế Data flow evidence inventory

Inventory cần liên kết flow, evidence source, owner, collector và độ tin cậy. Một record có thể đại diện cho một nguồn evidence của một flow.

| Trường | Nội dung |
|---|---|
| Flow ID | Định danh luồng dữ liệu |
| Evidence ID | Định danh nguồn/bản ghi evidence |
| Flow owner | Team chịu trách nhiệm |
| Source/destination | Component hoặc logical resource |
| Data class | Phân loại dữ liệu liên quan |
| Trust boundary | Boundary được quan sát |
| Evidence type | Log, trace, audit, network, config, test hoặc receipt |
| Evidence source | Hệ thống phát hành và resource ID |
| Collector | Agent/pipeline và version |
| Correlation keys | Trace, request, message, job, transaction và flow IDs |
| Schema version | Schema và field mapping |
| Time coverage | Event time, ingestion time và khoảng lưu |
| Sampling/coverage | Tỷ lệ lấy mẫu, drop và blind spot |
| Integrity/authenticity | Signature, digest, immutable storage hoặc source identity |
| Privacy controls | Redaction, pseudonymization, access và retention |
| Evidence location | Reference đến evidence store có kiểm soát |
| Verification result | Pass, fail, partial hoặc unknown |
| Limitation | Khoảng trống và giả định |
| Review | Owner, last verified và review date |

Không lưu toàn bộ payload vào inventory. Dùng reference đến evidence store và giữ quyền truy cập theo data classification. Với evidence chứa dữ liệu cá nhân, cần ghi retention và handling policy.

## Quy trình khám phá và đánh giá Data flow evidence

### 1. Xác định flow và câu hỏi cần chứng minh

Chọn luồng, data class, asset, source, destination và trust boundary. Nêu rõ cần xác minh điều gì: dữ liệu có được gửi đi, transformation có chạy, quyền nào được dùng hay retention có được áp dụng.

### 2. Lập data flow inventory

Liệt kê ingress, service, queue, worker, database, storage, analytics, partner, cache, backup và log. Gán Flow ID, owner, schema version và môi trường.

### 3. Xác định evidence source tại từng chặng

Chọn application log, distributed trace, database audit, network telemetry, cloud audit, message metadata, storage event, partner receipt và test evidence. Ghi coverage và giới hạn của từng nguồn.

### 4. Thiết kế correlation

Xác định trace, request, correlation, causation, message, job và transaction IDs. Kiểm tra propagation qua sync/async boundary và không dùng trace metadata làm identity hoặc authorization claim.

### 5. Kiểm soát integrity, privacy và retention

Xác minh source identity, timestamp, immutable storage, digest/signature, redaction, access control, retention và chain of custody. Loại bỏ payload nhạy cảm không cần thiết.

### 6. Thu thập và dựng timeline

Lấy evidence trong scope và time window đã xác định. Đối chiếu event giữa các nguồn, giữ event time và ingestion time, nhận diện retry, duplicate và missing telemetry.

### 7. Xác minh kết luận

So sánh thiết kế với runtime, kiểm tra actual destination, identity, policy và transformation. Phân biệt observation, inference và unknown; không suy ra "không xảy ra" chỉ vì không có log.

### 8. Ghi nhận, ưu tiên và duy trì

Lưu evidence reference, flow version, owner, result, limitation, risk và remediation. Cập nhật khi thay schema, service, destination, collector, policy, partner hoặc data retention.

## Ưu tiên rủi ro khi thiếu hoặc sai evidence

Thiếu evidence không tự động chứng minh có data breach, nhưng tạo blind spot làm giảm khả năng phát hiện và xác minh. Ưu tiên theo độ nhạy dữ liệu, boundary, quyền, destination và khả năng điều tra.

| Mức ưu tiên | Dấu hiệu | Hành động |
|---|---|---|
| Khẩn cấp | Có bằng chứng dữ liệu nhạy cảm đi đến destination không được phép hoặc log/audit bị can thiệp trong incident | Kích hoạt incident response, giới hạn flow theo phạm vi và bảo toàn evidence |
| Cao | Flow quan trọng không có evidence ở trust boundary, external sharing không xác minh được hoặc producer identity không rõ | Bổ sung audit/egress control, xác minh destination và rà soát access |
| Trung bình | Correlation thiếu ở async hop, schema/version không rõ hoặc retention chưa được chứng minh | Bổ sung metadata, lineage và kiểm thử |
| Thấp | Thiếu evidence cho metadata ít nhạy cảm hoặc flow nội bộ có compensating control | Lập kế hoạch cải thiện coverage và owner |

Các yếu tố bổ sung:

- Dữ liệu có thuộc nhóm nhạy cảm hoặc bị ràng buộc pháp lý không?
- Flow có ra khỏi organization, tenant, region hoặc account không?
- Có thể truy cập từ Internet hoặc service identity rộng quyền không?
- Có bản sao trong log, cache, queue, export hoặc backup không?
- Evidence có thể bị sửa bởi cùng identity vận hành hệ thống không?
- Có thể dựng timeline sau khi event đã bị sampling hoặc hết retention không?
- Kết luận có thể được kiểm chứng độc lập từ source và destination không?

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần xác nhận evidence thực sự bao phủ flow và không làm lộ dữ liệu:

- Mỗi flow quan trọng có Flow ID, owner, source, destination và data class.
- Mỗi trust boundary có ít nhất một nguồn evidence phù hợp.
- Sync request và async job có thể được liên kết bằng correlation/causation metadata.
- Event schema có version và required fields.
- Event time và ingestion time được lưu riêng.
- Retry và duplicate được phân biệt với xử lý thành công lần đầu.
- Sampling/drop/collector failure tạo tín hiệu coverage gap.
- Actor, tenant và resource reference được bảo vệ/pseudonymize phù hợp.
- Token, password, key và payload nhạy cảm không xuất hiện trong log mặc định.
- Transformation được xác minh bằng test fixture tổng hợp.
- External destination có identity, purpose và receipt phù hợp.
- Evidence package có digest/signature hoặc cơ chế integrity được phê duyệt.
- Quyền truy cập, retention, deletion và legal hold được kiểm tra.
- Timeline phân biệt observation, inference và unknown.
- Gói evidence có thể truy xuất bởi người có thẩm quyền sau khi restore.

Dùng dữ liệu tổng hợp, môi trường thử nghiệm và destination được phê duyệt. Không tạo traffic chứa dữ liệu khách hàng thật hoặc packet capture production ngoài scope. Khi kiểm tra retention/deletion, dùng record test có thể nhận diện và theo dõi qua các bản sao.

## Duy trì evidence theo vòng đời

Data flow evidence có thể mất hiệu lực khi hệ thống đổi topology, schema, service owner, vendor, region hoặc collector. Cần review khi:

- Thêm hoặc xóa API, service, queue, topic, database, bucket hay partner.
- Thay data class, schema, transformation hoặc masking policy.
- Thay authentication, authorization, service identity hoặc trust boundary.
- Thay network route, egress, DNS, TLS hoặc region.
- Thay distributed tracing, logging pipeline, sampling hoặc collector.
- Thay message broker, retry, dead-letter queue hoặc worker.
- Thay backup, archive, retention, deletion hoặc export.
- Thay vendor, subprocessor, contract hoặc data processing purpose.
- Phát hiện missing telemetry, log tampering hoặc data exfiltration.
- Thực hiện incident response, migration hoặc disaster recovery.

Đặt cadence theo rủi ro và thay đổi. Flow ra ngoài tổ chức, chứa dữ liệu nhạy cảm hoặc dùng quyền đặc quyền cần review thường xuyên hơn. Event-driven review nên kích hoạt khi có thay đổi destination, schema, IAM, egress hoặc retention.

Các chỉ số hữu ích:

- Tỷ lệ flow quan trọng có owner và inventory cập nhật.
- Tỷ lệ trust boundary có evidence source.
- Tỷ lệ flow có correlation coverage qua async hop.
- Thời gian phát hiện collector failure hoặc missing event.
- Tỷ lệ event có schema/version hợp lệ.
- Tỷ lệ evidence package có integrity verification.
- Số flow có destination chưa được xác minh.
- Số finding về redaction, retention hoặc access control của telemetry.
- Thời gian dựng timeline từ ingress đến destination.
- Tỷ lệ flow được xác minh lại sau thay đổi kiến trúc.

Không tối ưu coverage bằng cách bật log payload đại trà. Mục tiêu là bằng chứng phù hợp, có thể kiểm chứng và tương xứng với rủi ro.

## Những nhầm lẫn thường gặp

- **Có data flow diagram là đủ.** Diagram mô tả dự kiến; cần evidence cấu hình và runtime để xác minh.
- **Không có log nghĩa là dữ liệu không đi qua.** Có thể do sampling, collector lỗi, retention hoặc instrumentation thiếu.
- **Trace chứng minh payload.** Trace thường chứng minh quan hệ và timing giữa span, không tự chứng minh nội dung dữ liệu.
- **Network flow cho biết chính xác dữ liệu.** Network telemetry thường cho biết connection metadata; cần application evidence để hiểu payload.
- **HTTP 2xx chứng minh partner đã xử lý xong.** Cần phân biệt transport response và business acknowledgment.
- **Correlation ID là danh tính đáng tin.** ID phục vụ liên kết, có thể bị giả mạo nếu nhận từ nguồn không tin cậy.
- **Hash chứng minh evidence không bị thay đổi.** Digest chỉ hữu ích khi giá trị tham chiếu được bảo vệ.
- **Pseudonymization là anonymization.** Dữ liệu vẫn có thể được liên kết lại với cá nhân.
- **Log càng chi tiết càng tốt.** Payload logging có thể tạo thêm kho dữ liệu nhạy cảm.
- **Một trace bao phủ toàn bộ async workflow.** Queue, retry và job có thể tạo trace mới hoặc bị sampling.
- **Evidence được thu thập một lần dùng mãi.** Thay schema, deployment, destination hoặc policy có thể làm evidence cũ lỗi thời.
- **Gói evidence có chữ ký thì nội dung chắc chắn đúng.** Chữ ký xác minh nguồn phát hành và integrity theo trust model, không bảo đảm claim phản ánh đầy đủ thực tế.

## Tự kiểm tra

1. Data flow evidence khác data flow diagram như thế nào?
2. Vì sao cần liên kết design, configuration, runtime telemetry và test evidence?
3. Phân biệt trace ID, correlation ID, message ID, causation ID và job ID.
4. Distributed trace có thể chứng minh điều gì và không chứng minh điều gì về payload?
5. Vì sao cần giữ event time và ingestion time riêng?
6. Những evidence nào giúp xác minh dữ liệu đi qua external processor?
7. Làm thế nào để bảo vệ integrity và chain of custody của evidence?
8. Vì sao pseudonymized telemetry vẫn có thể là dữ liệu nhạy cảm?
9. Khi không có event ở một chặng, cần diễn đạt giới hạn kết luận ra sao?
10. Những thay đổi nào cần kích hoạt review lại data flow evidence?

## Kết luận

Data flow evidence tạo cơ sở có thể kiểm chứng để hiểu dữ liệu đi từ nguồn đến đích, qua service, queue, storage và trust boundary nào. Bằng chứng đáng tin cần có flow scope, identity, correlation, schema/version, timestamp, source provenance, integrity, privacy control và giới hạn coverage rõ ràng. Kết hợp sơ đồ thiết kế, cấu hình thực tế, application log, distributed trace, network/database audit, partner receipt và test evidence giúp xác minh luồng dữ liệu cũng như dựng timeline khi điều tra. Thu thập có chọn lọc, bảo vệ telemetry và phân biệt quan sát với suy luận giúp evidence hữu ích mà không tạo thêm một bề mặt rò rỉ dữ liệu.
