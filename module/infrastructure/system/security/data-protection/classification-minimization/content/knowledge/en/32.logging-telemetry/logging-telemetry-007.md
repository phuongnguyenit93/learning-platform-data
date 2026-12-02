# Retention log theo label: phân loại, lưu giữ và xóa telemetry theo mức nhạy cảm và mục đích

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **retention log theo label** là gì và phân biệt **log level**, **data classification label**, **purpose label**, **retention class** và **legal hold**.
2. Chuyển inventory, sensitivity, purpose, nghĩa vụ xử lý và operational need thành **retention policy có owner, version, scope, trigger và delete action**.
3. Thiết kế **field-level/event-level classification** có provenance; xử lý log trộn nhiều mức nhạy cảm, unknown field, nested JSON, text tự do, URL, headers, stack trace và attachments.
4. Tối thiểu hóa dữ liệu ngay tại **instrumentation**, trước khi ghi log/traces/metrics; áp dụng omission, redaction, pseudonymization, reference và aggregation phù hợp.
5. Thiết kế pipeline **producer → collector/processor → route/index → hot/warm/cold/archive → retention enforcement → verify deletion**, với IAM và region controls.
6. Phân biệt **logical expiration**, **index deletion**, **object deletion**, **backup retention**, **immutable/WORM storage**, **crypto-erasure** và **legal hold**.
7. Xử lý **label drift, schema evolution, mixed-label record, delayed ingestion, replay, retry, DLQ, clock skew, restored snapshots và late-arriving events**.
8. Thiết kế cấu hình minh họa **YAML policy, SQL metadata, Java/Spring Boot structured logging, OpenTelemetry-style processors, Mermaid** và test kiểm chứng.
9. Theo dõi **retention compliance, excessive exposure, deletion lag, false classification, orphan indexes, hold status, access reviews và residual copies** bằng audit tối thiểu.
10. Thực hành với hệ thống Orders/Support/Payment, bao gồm quy trình incident, exception, positive/negative tests và checklist vận hành.

> **Nguyên tắc cốt lõi:** Log và telemetry là **bản sao của dữ liệu phát sinh trong quá trình xử lý**, có thể nhạy cảm không kém database nguồn. Retention theo label phải bắt đầu từ **việc không ghi dữ liệu không cần thiết**, sau đó giới hạn **loại sự kiện, fields, nơi lưu, người đọc và thời gian lưu**; một TTL cấu hình trên dashboard không đủ chứng minh mọi bản sao đã được xử lý.

Bài thuộc chương **Logging và telemetry** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, deletion và bảo vệ log, backup, data test trong toàn vòng đời.

**Phạm vi và lưu ý:** Các nhãn, ngày lưu, chính sách trong bài chỉ là ví dụ thiết kế. Thời hạn phải dựa trên mục đích thực tế, nghĩa vụ áp dụng, hợp đồng, lịch sử sự cố và phê duyệt của data owner; không có một số ngày mặc định hợp pháp cho mọi doanh nghiệp. Nguyên tắc kỹ thuật không thay đánh giá chuyên môn về lưu trữ chứng cứ hoặc quyền riêng tư.

## 1. Retention log theo label là gì?

**Log retention** quy định loại log nào được giữ, ở đâu, ai có thể truy cập, trong bao lâu và cách kết thúc vòng đời. **Theo label** nghĩa là các quy tắc này được phân nhánh dựa trên **nhãn đáng tin cậy** của dữ liệu/sự kiện, kết hợp ngữ cảnh mục đích, nguồn, môi trường, chủ sở hữu và các nghĩa vụ đặc biệt.

Ví dụ một service phát ra ba loại sự kiện:

~~~json
{"eventType":"ORDER_STATUS_CHANGED","orderRef":"DEMO_ORDER_A","status":"SHIPPED"}
{"eventType":"SUPPORT_CASE_VIEWED","caseRef":"DEMO_CASE_A","actorRef":"DEMO_SUPPORT_A"}
{"eventType":"DIAGNOSTIC_REQUEST_CAPTURE","customerEmail":"person@example.invalid","rawRequestBody":"FAKE_PRIVACY_MARKER_A"}
~~~

Sự kiện cuối chứa raw contact và body không cần thiết cho phần lớn mục đích vận hành. **Không phải** cứ gắn nhãn HIGHLY_SENSITIVE rồi lưu ở kho khác là hợp lệ: cần hỏi **có được phép ghi raw hay phải loại ngay từ producer?**

### 1.1. Log cũng là một data asset

Một event đi qua SDK → stdout/file → agent → queue → collector → SIEM/APM → search index → archive → backup. Mỗi bước có thể có **một bản copy**, IAM, encryption, retention, region và nhà cung cấp khác nhau.

### 1.2. Retention theo label không phải “mọi log nhạy cảm giữ ngắn nhất”

Security investigation có thể cần giữ **một số sự kiện bảo mật tối thiểu** lâu hơn diagnostic debug, trong khi raw secrets phải **không log**. Thời hạn không suy chỉ từ label độ nhạy; **purpose và nghĩa vụ** cùng quyết định.

### 1.3. Một label có thể quyết định nhiều nghĩa vụ

Ví dụ một event được phép lưu có label PERSONAL_CONTACT có thể kéo theo:

- Field removal trước collector.
- Chỉ routing vào restricted index.
- Reviewer phải có case scope.
- Không export ra third-party SaaS chưa duyệt.
- Retention riêng cho event và artifacts dẫn xuất.
- Deletion propagation khi purpose kết thúc.
- Báo cáo residual backups/replicas.

### 1.4. Phân biệt lưu giữ và quyền sử dụng

Có trường hợp một audit event cần **được bảo toàn có phạm vi** nhưng support agent không còn được phép đọc nó cho mục đích xử lý ticket. Retention không tự cấp quyền READ_RAW hoặc EXPORT.

## 2. Năm khái niệm không được nhầm

| Khái niệm | Ví dụ | Dùng để làm gì? | Sai lầm thường gặp |
|---|---|---|---|
| **Log level** | DEBUG, INFO, WARN, ERROR | Mức độ thông điệp/verbosity | ERROR nghĩa giữ lâu và chứa dữ liệu công khai |
| **Data sensitivity label** | PUBLIC, INTERNAL, RESTRICTED, SECRET | Xác định mức bảo vệ nội dung | Severity thay được classification |
| **Event category** | SECURITY_AUDIT, BUSINESS_AUDIT, DIAGNOSTIC, ACCESS | Mục đích và nguồn phát | Mọi sự kiện login là raw security evidence |
| **Retention class** | EPHEMERAL_DEBUG, OPERATIONAL, AUDIT_EVIDENCE | Lifecycle và thời hạn được phê duyệt | Một label dữ liệu tự định nghĩa số ngày lưu |
| **Preservation/hold status** | ACTIVE_LEGAL_HOLD, INCIDENT_PRESERVE | Giữ có phạm vi khi có căn cứ | Hold nghĩa ai cũng được xem hoặc dùng |

### 2.1. ERROR có thể chứa secrets

Một exception tại payment API có thể log Authorization header hoặc card data dù level là ERROR. **Log level** nói về mức độ, **không nói về quyền riêng tư**.

### 2.2. DEBUG không nhất thiết chứa PII

Một debug event chỉ có phase, duration và error code có thể ít nhạy cảm hơn INFO event ghi full request. Không tự xếp retention theo DEBUG < INFO < ERROR mà bỏ content inspection.

### 2.3. Retention class không thay nhãn nhạy cảm

Một security event có retention class AUDIT_EVIDENCE vẫn có thể chứa identity references cần access control. Classification quyết định cách bảo vệ; retention class quyết định vòng đời theo policy.

### 2.4. Một event có nhiều labels

Một log có INTERNAL operational metadata và SECRET credential. Nếu không loại credential, event phải được xử lý theo **nghĩa vụ bảo vệ mạnh nhất của trường nhạy cảm liên quan** hoặc bị reject/quarantine an toàn. Không lấy label nhẹ nhất.

## 3. Vì sao cần retention theo label?

### 3.1. Nếu giữ tất cả mọi thứ như nhau

- Full request/response bodies có thể tồn tại trong SIEM lâu hơn dữ liệu nguồn.
- Debug logs ngắn hạn bị đưa vào cold archive dài hạn.
- Biến môi trường, tokens và cookies bị lưu trong error reports.
- Analyst hoặc vendor có quyền rộng đọc logs chứa contact.
- Bản deleted customer profile vẫn sống trong trace/exemplar.
- Storage cost, blast radius và trách nhiệm deletion tăng.

### 3.2. Nếu xóa tất cả như nhau

- Không còn bằng chứng tối thiểu cho một số security events cần điều tra.
- SRE mất khả năng phân tích hoạt động hợp lệ.
- Mất tính toàn vẹn hoạt động audit khi policy/căn cứ yêu cầu bảo toàn.
- Incident responders không có provenance, actor, thời gian và quyết định.

### 3.3. Mục tiêu kép

**Data minimization:** hạn chế log không cần, raw fields, copies và thời hạn.

**Accountability:** giữ đủ metadata/evidence được phê duyệt để giải thích hoạt động, kiểm tra quyền và phát hiện misuse.

Cách đạt cả hai là **thiết kế event schema và retention theo purpose**, không lấy storage cost làm mục tiêu duy nhất.

### 3.4. Đo đúng thành công

Một pipeline ít log hơn có thể tốt nếu vẫn giữ tín hiệu cần thiết. Một SIEM chứa hàng tỷ event không chứng minh detection/forensics tốt nếu tín hiệu bị nhấn chìm hoặc dữ liệu nhạy cảm bị lộ rộng.

## 4. Inventory trước khi xây chính sách

Không viết TTL cho Elasticsearch/Cloud storage trước khi biết logs có gì và đi đâu.

| Thuộc tính inventory | Câu hỏi |
|---|---|
| Event schema/version | Sự kiện nào có fields gì? |
| Producer/service | Workload nào phát sinh? |
| Data owner | Ai duyệt mục đích/nhãn? |
| Purpose | Observability, security, billing audit, debugging? |
| Sensitivity fields | PII, secrets, tokens, financial refs? |
| Event label | Nhãn tổng hợp theo policy |
| Retention class | Class nào đã được phê duyệt? |
| Hot/warm/cold tiers | Mỗi tier giữ gì và bao lâu? |
| Transport | stdout, file, sidecar, agent, queue? |
| Downstream sinks | SIEM, APM, metrics, warehouse, object storage? |
| Recipient/provider | Nội bộ hay third-party? |
| IAM/tenant scope | Ai xem, query, export, delete? |
| Time basis | event time, ingestion time, creation time? |
| Backup/replication | Snapshots, DR, immutability? |
| Deletion handler | Ai purge và verify? |
| Holds/incident | Trường hợp nào cần preserve riêng? |
| Label authority | Nhãn từ schema/registry hay client? |
| Evidence | Chứng minh xóa hoặc giới hạn thế nào? |

### 4.1. Inventory theo đường đi của dữ liệu

~~~mermaid
flowchart TD
    P["App / SDK / agent"] --> G["Producer field allowlist"]
    G --> C["Collector + transform + trusted labels"]
    C --> Q["Queue / retry / DLQ"]
    Q --> R["Route by policy"]
    R --> H[("Hot search / SIEM")]
    R --> W[("Warm / cold store")]
    R --> A[("Approved archive")]
    H --> X["Retention enforcement"]
    W --> X
    A --> X
    X --> V["Deletion and access verification"]
    H --> B[("Backup / snapshots")]
    A --> B
    B --> Y["Restore reconciliation"]
~~~

### 4.2. Một dashboard không phải toàn bộ telemetry estate

Grafana, Kibana, APM UI, object storage, incident ticket và export CSV có thể truy cập các bản sao khác nhau. Deleting một index alias không bảo đảm snapshots hay notebooks đã xử lý.

### 4.3. Log files trên host/container

Xóa event khỏi SIEM có thể không xóa stdout files ở host, journald, sidecar buffer hoặc container filesystem. Cần kiểm kê ingestion và spool paths.

### 4.4. Sidecar/collector có thể chuyển qua mạng trước redaction

Nếu raw PII đi tới external collector/provider rồi mới bị redacted tại index, dữ liệu **đã vượt boundary**. Cần thực thi minimization sớm tại producer/trusted collector.

## 5. Thiết kế taxonomy nhãn

Một taxonomy có thể có các lớp minh họa:

| Label | Ví dụ | Hướng bảo vệ |
|---|---|---|
| PUBLIC | Generic release marker không liên kết subject | Có thể dùng rộng hơn theo policy |
| INTERNAL | Service health, component/version | Chỉ môi trường nội bộ phù hợp |
| CONFIDENTIAL | Internal case/action details | IAM hẹp và purpose |
| RESTRICTED_PERSONAL | Scoped contact, location references | Giảm field, access chặt |
| SECRET | Credentials, tokens, signing keys | **Không log giá trị**; reject/redact ngay |
| UNKNOWN | Field chưa phân loại hoặc không đọc được | Không tự PUBLIC; review/safe handling |

### 5.1. Nhãn dữ liệu và nhãn mục đích độc lập

~~~yaml
eventType: ORDER_ACCESS_DECISION
contentSensitivity: CONFIDENTIAL
eventPurpose: SECURITY_AUDIT
retentionClass: SECURITY_EVIDENCE_MINIMAL
~~~

Một event không được gắn retentionClass chỉ vì client gửi một JSON field như trên. Producer SDK có thể đính nhãn, nhưng collector/policy layer phải kiểm tra provenance/schema.

### 5.2. Label field và label event

Nếu event có fields INTERNAL, RESTRICTED_PERSONAL và SECRET:

1. Omit hoặc redact SECRET ngay.
2. Kiểm tra necessity của RESTRICTED_PERSONAL; ưu tiên reference.
3. Recompute effective event sensitivity sau transform.
4. Chỉ route event được phép theo classification/retention đúng.

### 5.3. Nhãn phải có provenance và version

Một field classification được gắn năm trước có thể không còn đúng sau schema change. Ghi rõ **catalog ref, policy version, schema version và reviewer** trong registry; không nhất thiết đưa các metadata đó vào mọi log line.

### 5.4. Nhãn do client tự khai là untrusted

Không cho một người tạo log line có property sensitivity=PUBLIC rồi đưa raw session token vào kho public. Enforce bằng server-side schema/collector, không tin lời khai của dữ liệu chưa kiểm tra.

### 5.5. Label collision

Nếu một field có nhiều labels, cần **policy combining rules rõ**. Không chọn retention dài nhất hay ngắn nhất một cách cơ học: nếu có raw data không được phép lưu thì phải loại trước; nếu một phần evidence cần preservation thì tách bản chứng cứ theo approved workflow.

### 5.6. UNKNOWN là trạng thái vận hành thật

Nếu classifier timeout hoặc schema registry không sẵn, không được tự gán INTERNAL hoặc giữ vô thời hạn trong index chung. Có thể **drop raw không cần, defer vào restricted buffer có expiry, hoặc reject có audit** theo risk và policy.

## 6. Phân loại field-level trước event-level

### 6.1. Schema minh họa

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "fields": {
    "orderRef": {"label": "INTERNAL"},
    "newStatus": {"label": "INTERNAL"},
    "customerEmail": {"label": "RESTRICTED_PERSONAL"},
    "authorizationHeader": {"label": "SECRET"}
  }
}
~~~

Đây là schema mô tả nhãn, không phải payload nên phát cùng log.

### 6.2. Quyết định field

| Field | Có thật cần cho event? | Action minh họa |
|---|---|---|
| eventType | Có | Keep |
| requestRef opaque | Có cho correlation | Keep, hạn chế correlation scope |
| orderRef | Có thể | Keep scoped |
| status | Có | Keep |
| customerEmail | Không cho status change | Omit |
| rawAddress | Không | Omit |
| Authorization header | Không bao giờ là log content hợp lý | Drop/redact source |
| exceptionClass | Có cho diagnostic | Keep |
| exceptionMessage | Có thể chứa raw | Sanitize/structured code |
| rawHttpBody | Thường không | Disable body capture |

### 6.3. Sự kiện có nhiều category

Một support event vừa có business metadata vừa có subject reference. Có thể tạo hai representations: **operational summary** không PII cho dashboard và **scoped case audit** có metadata cần, với IAM/retention riêng. Không duplicate full body vào cả hai.

### 6.4. Chính xác hơn bằng schema-first

Thay logger arbitrary string concatenation bằng structured event contract. Khi thêm field, schema diff và classification review quyết định có được xuất.

### 6.5. Không dùng severity để suy classification

Một ERROR có thể chỉ ghi timeout; một INFO có thể kèm email. Classifier cần đọc/hiểu schema hoặc content theo phạm vi, không dùng level làm proxy privacy.

## 7. Data minimization trước retention

Cách tốt nhất để không phải xóa raw secrets khỏi log storage là **không tạo bản sao đó từ đầu**.

### 7.1. Các mức giảm thiểu

1. **Do not emit:** Không log field/event không cần.
2. **Aggregate:** Đếm số request/errors thay vì log từng user.
3. **Structured reference:** Ghi opaque requestRef/caseRef thay email.
4. **Coarsen:** Region/category thay precise coordinates nếu phù hợp.
5. **Redact/omit:** Loại toàn bộ sensitive value khỏi body.
6. **Scoped pseudonym:** Chỉ dùng khi cần correlation; đánh giá linkability.
7. **Restricted evidence:** Chỉ khi thực sự cần và có owner/case scope.

### 7.2. Masking không luôn đủ

Một email như a***@company.com có thể vẫn nhận diện. Nếu purpose không cần contact, **omit** thường tốt hơn.

### 7.3. Hashing không tự ẩn danh

Hash email không khóa dễ bị dictionary attack; HMAC có quản trị khóa hạn chế phần nào nhưng có thể giữ khả năng link giữa logs và datasets. Cần scope và retention của key/material, không gắn PUBLIC mặc định.

### 7.4. Không biến order ID thành public ID

Một orderRef, traceId hoặc userRef có thể liên kết với hệ thống khác. Cần entropy, access và correlation scope đúng; không hiển thị toàn bộ customer IDs trong metric labels.

### 7.5. Retention và minimization không đối nghịch

Một audit record gồm actorRef/action/time/policy outcome có thể đáp ứng nhu cầu điều tra hơn một full HTTP request log chứa thông tin khách. **Giữ evidence cần thiết, không giữ payload tràn lan**.

## 8. Retention policy: những chiều cần quyết định

Một policy theo label thường kết hợp:

~~~text
RetentionDecision = f(
    content_labels,
    event_category,
    approved_purpose,
    data_owner,
    environment,
    source_service,
    target_sink,
    tenant_scope,
    creation_or_event_time,
    applicable_preservation_constraints,
    policy_version
)
~~~

### 8.1. Các trường tối thiểu của rule

- Rule ID, owner, approval state/version.
- Event schema/category và producer scope.
- Label/classification rule.
- Purpose và authorized recipients.
- Field transform/allowlist.
- Storage tier/index và geographic scope.
- Time basis và retention period hoặc expiration trigger.
- Active preservation/hold handling.
- Delete/purge action, retries, evidence.
- Backup/restore/replay implications.
- Re-review trigger và coverage tests.

### 8.2. Không coi retention days là metric định tính

Số ngày dài hay ngắn không tự tốt/xấu. Cần xem khả năng điều tra, minimization, pháp lý, business, chi phí, rủi ro misuse và vendor/backup semantics.

### 8.3. Không gắn nhãn dài hạn để né xóa

Một actor không được tự đổi DIAGNOSTIC thành AUDIT_EVIDENCE để giữ raw request body lâu. Retention class phải do **trusted policy registry và approved event schema** xác định.

### 8.4. Tách retention theo các bản khác nhau

Event có thể đi vào restricted index 14 ngày minh họa, aggregate metric không PII giữ dài hơn và một incident evidence copy được bảo toàn theo riêng approval. Đây là **ba tài sản**, không phải một TTL trên cùng object.

## 9. Retention example: ma trận minh họa

Các thời hạn sau **chỉ để minh họa cách thiết kế**, không phải khuyến nghị pháp lý, chuẩn ngành hay rule triển khai:

| Event / label | Purpose | Representation được phép | Ví dụ retention | Điều kiện |
|---|---|---|---|---|
| Generic health, INTERNAL | Operational availability | Counters/latency không identity | 30 ngày | Config được owner duyệt |
| Debug, INTERNAL | Triage release issue | Safe structured diagnostics | 3 ngày | Disable raw body capture |
| Access decision, CONFIDENTIAL | Security monitoring | ActorRef/action/policy outcome | 60 ngày | IAM/audit và nghĩa vụ áp dụng |
| Business action, CONFIDENTIAL | Order dispute analysis | CaseRef/status/timestamp | 45 ngày | Purpose/owner hợp lệ |
| Restricted contact in raw request | Không cần cho logs | **Không emit** | 0 | Redact/drop tại producer |
| Secret/token value | Không có log-purpose hợp lệ | **Không emit** | 0 | Rotate nếu bị lộ |
| Incident evidence, scoped sensitive | Điều tra được duyệt | Separate restricted evidence | Theo hold/case policy | Không tự là 60 ngày |
| Unknown/unvalidated event | Chưa phân loại | Reject/defer safely | Short bounded holding | Review và auto-escalation |

### 9.1. Giá trị số không thay chính sách

Không sao chép 3/30/45/60 ngày làm setting production. Cần được data owner/security/privacy/legal review dựa trên mục đích và áp dụng thực tế.

### 9.2. Có thể retention dài hơn cho event ít nhạy cảm

Một aggregate không có dữ liệu liên kết subject có thể phục vụ capacity planning dài hạn, trong khi raw diagnostic nên ngắn hoặc không tồn tại. Sự khác biệt xuất phát từ **necessity và risk**, không phải công thức level.

### 9.3. Raw PII không được “hợp thức hóa” bằng TTL ngắn

Ghi raw password 1 giây vẫn tạo nguy cơ ngay trong buffer, stdout, collector và SIEM. Secrets phải bị ngăn ngay tại instrumentation/processor, không chọn TTL thay secure logging.

## 10. Kiến trúc retention theo nhiều tier

### 10.1. Hot / warm / cold / archive

- **Hot:** Index tìm kiếm/truy vấn nhanh, nhiều người hoặc dashboards truy cập; cần giảm raw và IAM.
- **Warm:** Truy xuất ít thường xuyên hơn, vẫn có thể chứa sensitive records.
- **Cold:** Tối ưu lưu trữ, có thể là object/chunk files; cần retention, encryption và policy.
- **Archive/evidence:** Phục vụ nghĩa vụ preservation riêng, không mặc định tiếp tục dùng cho operations.

### 10.2. Data không mất đi khi chuyển tier

Một lifecycle policy “move hot index to cold store” chỉ **di chuyển representation**, không phải xóa. Nếu hot copy vẫn nằm trong snapshot, sẽ có hai versions cần quản lý.

### 10.3. Retention không chỉ định nghĩa index delete

~~~mermaid
flowchart TD
    A["Approved structured event"] --> B["Trusted field transform + classification"]
    B --> C{"Retention class / purpose"}
    C -- "Operational" --> H[("Hot operational index")]
    C -- "Audit" --> S[("Restricted security index")]
    C -- "Approved evidence" --> E[("Preservation store")]
    H --> D["Expire / delete by policy"]
    S --> D
    E --> X["Hold release + reviewed lifecycle"]
    X --> D
    D --> V["Verify active serving path and known copies"]
    H --> K[("Snapshots/backups")]
    S --> K
    E --> K
    K --> R["Restore reconciliation with current policy"]
~~~

### 10.4. Không gán mọi audit evidence vào archive tự động

Sự kiện phải có approved use và đủ tối thiểu. “Lưu để phòng sau này có thể cần” không tự là purpose cụ thể.

### 10.5. Warm/cold vẫn là nơi xử lý dữ liệu

IAM, encryption, logs, region, access audit và export restrictions cần tương ứng với classification, không chỉ hot index.

## 11. Xác định thời điểm bắt đầu và kết thúc retention

### 11.1. Các đồng hồ không giống nhau

Một event có thể có:

- **Event time:** thời điểm nghiệp vụ xảy ra.
- **Observed/received time:** thời điểm SDK hoặc collector quan sát.
- **Ingestion time:** thời điểm kho ghi/index.
- **Processing time:** thời điểm transform/replay.
- **Archive creation time:** thời điểm tạo bản archive.
- **Preservation start/release time:** thời điểm hold có hiệu lực/kết thúc.

Không chọn ingestion time tùy tiện nếu điều đó khiến một log cũ được replay và **được giữ thêm một retention window đầy đủ** ngoài mục đích ban đầu.

### 11.2. Time basis phải là một phần rule

~~~text
rule: ORDER_OPERATIONAL_LOG_V1
retention_anchor: EVENT_TIME
time_source: TRUSTED_SERVICE_CLOCK
timezone_for_policy: UTC
allowed_late_arrival_policy: CHECK_EXPIRED_BEFORE_INDEX
deletion_trigger: EVENT_TIME_PLUS_APPROVED_DURATION
~~~

Đây là contract minh họa. Với use case khác có thể cần ingestion-based retention, nhưng quyết định phải minh bạch và được phê duyệt.

### 11.3. Late-arriving events

Ví dụ:

~~~text
T1: event xảy ra; retention window bắt đầu.
T2: queue bị lỗi và giữ event.
T3: consumer replay lại event đã quá hạn.
T4: indexer tạo record mới nếu không kiểm tra expiry.
~~~

Để tránh **retention reset**, validator phải xét chính sách và timestamp/trustworthiness trước khi đưa vào index. Với event vẫn phải bảo toàn vì hold hợp lệ, route qua workflow preservation riêng, không tự làm mới operational retention.

### 11.4. Clock skew và missing timestamp

Nếu producer clock sai hoặc timestamp không có, không nên tự tin tính expiry đến tương lai xa. Có thể đánh dấu INDETERMINATE, dùng bounded quarantine hoặc safe retention rule được phê duyệt, gắn owner để triage.

### 11.5. Timezone và daylight saving

Lưu timestamp chuẩn như UTC/offset-aware instants; sử dụng lịch địa phương cho retention theo tháng/năm chỉ khi rule định nghĩa rõ. “30 ngày” và “một tháng lịch” không phải luôn đồng nhất.

### 11.6. Không tự gia hạn vì copy/reindex

Di chuyển index, backup, restore hoặc transform sang tier mới không mặc định reset retention. Một derived aggregate có purpose/retention riêng có thể khác, nhưng phải được đánh giá chứ không tự sinh.

## 12. Decision logic: label, purpose, preservation và policy conflicts

### 12.1. Thứ tự câu hỏi

1. Có được phép **phát sinh** event/field này không?
2. Field có classification đáng tin không, có raw secrets không?
3. Purpose nào thực sự cần và retention class nào được duyệt?
4. Có active preservation obligation/hold trên phạm vi này không?
5. Những bản ghi nào cần được split/transform trước storage?
6. Tier, region và principal nào được phép đọc?
7. Điều kiện expiration/deletion và kiểm chứng là gì?
8. Khi policy thay đổi, events cũ phải đánh giá lại ra sao?

### 12.2. Không có rule combining đơn giản “chọn max TTL”

Nếu một log có raw secret, việc một field khác thuộc audit event cần bảo toàn không làm raw secret được phép lưu. Thường phải **loại field không cần và tạo audit representation tối thiểu**; với evidence đặc biệt, dùng preservation channel được phê duyệt.

### 12.3. Cũng không “chọn min TTL” bỏ qua hold

Một item có active valid hold có thể cần được bảo toàn trong phạm vi vụ việc, mặc dù operational index cần hết hạn. **Preservation là một quyết định riêng**, với quyền và lifecycle khác.

### 12.4. Policy precedence phải có chủ

Ví dụ:

~~~text
Rule 1: disallowed secret values must not be logged.
Rule 2: approved security event can retain minimal identifiers.
Rule 3: operational logs expire by purpose-specific retention.
Rule 4: valid scoped preservation may restrict ordinary deletion.
Rule 5: release of hold triggers a new lifecycle evaluation.
~~~

Các rule không thể bị override bởi string client-controlled hay dashboard operator vô thẩm quyền.

### 12.5. Không gắn hold toàn index tùy tiện

Một legal hold cho case A không tự yêu cầu giữ mọi event của tất cả tenants trong security index. Nếu cần preserve, chọn **event/case scope**, export vào isolated evidence store có chain of custody hoặc dùng cơ chế hold có granularity được hỗ trợ.

### 12.6. Purging backup khi chưa rõ nghĩa vụ

Nếu snapshots immutable hoặc có preservation obligation, không phá backup bằng một retention job cục bộ. Cần reconciliation giữa raw-serving rights, backup lifecycle và holds; ghi giới hạn rõ ràng.

## 13. Legal hold, security evidence và separation of duties

### 13.1. Evidence retention khác operational search

Một security log có thể cần metadata actor/time/action/result để điều tra. Nó **không cần** mặc định full HTTP body, access token, password hay mọi field từ user profile.

### 13.2. Hold có các thuộc tính

~~~text
hold_reference
legal_or_incident_authority_reference
approved_case_scope
event_ids_or_query_scope
data_categories
start_time
review_due
authorized_reviewers
preservation_store
release_authority
evidence_integrity_requirements
~~~

Không biến case scope thành một full raw data lake cho analyst.

### 13.3. Immutability có điều kiện

WORM/object lock có thể hỗ trợ chống sửa/xóa trái phép, nhưng cũng giới hạn khả năng thực hiện deletion theo yêu cầu. Chọn thời hạn và khả năng hủy theo chính sách/khả năng hệ thống, **không bật immutable vô hạn theo mặc định**.

### 13.4. Chain of custody

Nếu evidence phục vụ điều tra, cần ai thu, bằng công cụ nào, thời điểm, hash/integrity, người truy cập và transfer, không cần công khai nội dung. Metadata forensic có thể vẫn nhạy cảm, cần bảo vệ.

### 13.5. Tách quyền giữ và quyền đọc

Security operator có quyền tạo alert không mặc định đọc raw restricted content. Infrastructure admin quản lý object storage không tự là người được xem vụ việc. Có thể dùng case-scoped access, dual approval và audit privileged access.

### 13.6. Khi hold được giải tỏa

Không tự xóa tất cả mà không check retention còn hiệu lực; cũng không giữ thêm vô hạn. Chạy lifecycle decision lại theo effective policy và các obligations đang tồn tại, rồi xử lý copies.

## 14. Producer: structured logging an toàn trong Spring Boot

### 14.1. Anti-pattern thường gặp

~~~java
// KHÔNG dùng kiểu này với đối tượng có dữ liệu cá nhân hoặc secret.
log.info("Order request: {}", orderRequest);
log.error("Payment failed for payload {}", paymentPayload, ex);
~~~

Một toString(), JSON serializer hoặc exception message có thể phát raw email, địa chỉ, access token và payment fields. Retention rule phía storage không sửa được việc payload đã ra stdout/agent.

### 14.2. Thiết kế event có schema cụ thể

~~~java
record OrderStatusAuditEvent(
    String orderReference,
    String previousStatus,
    String nextStatus,
    String requestReference
) {}
~~~

Chỉ tạo event chứa field cần cho purpose; không serialize OrderEntity hoặc CustomerEntity.

### 14.3. Logging với reference đã duyệt

~~~java
private static final Logger log =
    LoggerFactory.getLogger(OrderStatusService.class);

public void recordStatusChange(
        String approvedOrderRef,
        String oldStatus,
        String newStatus,
        String approvedRequestRef) {

    log.info("order_status_changed orderRef={} from={} to={} requestRef={}",
        approvedOrderRef, oldStatus, newStatus, approvedRequestRef);
}
~~~

**Điều kiện:** approvedOrderRef/requestRef là identifiers đã được quản trị; không phải raw email/phone, không tự PUBLIC và cần kiểm tra độ nhạy/linkability. Ví dụ log text này không tự gắn label; production cần structured schema/classifier/collector được kết nối.

### 14.4. Dùng mã lỗi thay raw exception message

~~~java
try {
    paymentAdapter.process(approvedTokenReference);
} catch (PaymentGatewayException ex) {
    log.warn("payment_processing_failed code={} requestRef={}",
        safeErrorCode(ex), safeRequestReference());
    throw new PaymentProcessingUnavailableException();
}
~~~

Một số exception library ghi request/response vào message hoặc nested cause. Tránh tự gọi ex.toString()/printStackTrace vào log rộng; khi cần stack trace, có policy, sanitizer và reviewer đối với field nhạy cảm. **Không che hết diagnostic bằng cách bỏ mọi exception context không suy xét.**

### 14.5. Marker riêng cho audit không được client kiểm soát

Một trusted service có thể emit eventType SECURITY_ACCESS_DENIED qua event SDK đã duyệt. EventType không nên là arbitrary string cho caller tự nâng retention.

### 14.6. Runtime log level phải có guard

Mở DEBUG động để điều tra không được bỏ qua field denylist hoặc biến application thành full payload recorder. Cho phép log verbosity tăng mà vẫn **bảo vệ schema**, có expiry và audit config changes.

## 15. HTTP access logs, headers và error paths

### 15.1. Những trường thường vô tình có PII

- Request URL và query parameters.
- Authorization/Cookie/Set-Cookie headers.
- Referer và redirect URLs.
- User-Agent kết hợp identifiers khác.
- IP address và geolocation.
- Full request/response bodies.
- Multipart filename và form fields.
- SQL bind parameters.
- Error/rejectedValue.
- Trace/span baggage do caller cung cấp.

### 15.2. URL có thể chứa dữ liệu nhạy cảm

Một URL như /reset?token=... hoặc /search?email=... có thể được ghi trong proxy, WAF, ingress, app access logs và browser history. Ưu tiên thiết kế API không đặt secrets ở query và **route/path template** thay full URL trong telemetry.

### 15.3. Header logging theo allowlist

Không dùng “log tất cả headers trừ Authorization” vì cookie, proxy auth, custom credentials và user identity headers vẫn có thể lộ. Chỉ lấy header có mục đích cụ thể và validation.

### 15.4. Error echo

Validation exception có thể bao gồm raw input rejectedValue hoặc serialized request. Kiểm thử cả 400/401/403/404/429/500, timeout, retry và circuit breaker; không chỉ happy path.

### 15.5. WAF/proxy cũng cần retention policy

Một app không log body nhưng gateway bật body capture thì raw PII vẫn vào security vendor. Inventory và classifier phải đi xuyên các tầng, nhất là bên thứ ba.

### 15.6. HTTP status 403 không chứng minh không lộ

Một error response bị từ chối nhưng telemetry/exception vẫn ghi token. Test phải kiểm tra cả response, app logs, collector, SIEM/APM và retry queues trong scope.

## 16. Distributed tracing: spans, attributes, events và baggage

### 16.1. Trace metadata có thể nhạy cảm

Trace IDs thường là kỹ thuật, nhưng attributes như userId, customerEmail, raw URL, SQL statement, search term hoặc request payload có thể là personal/secret.

### 16.2. Span fields tối thiểu

Một span có thể cần:

~~~json
{
  "spanName": "order.status.lookup",
  "attributes": {
    "service.name": "orders-service",
    "operation": "READ_ORDER_STATUS",
    "result.code": "SUCCESS"
  }
}
~~~

Không cần customerEmail, full shipping address hoặc token trong span.

### 16.3. Baggage có thể truyền xuyên service và vendor

Trace baggage được propagate qua nhiều hop và đôi khi egress boundary. Tránh đưa identity, personal data và secrets vào baggage để “dễ tìm trace”. Context propagation không phải authorization.

### 16.4. Span events và exception recording

Framework tracing có thể ghi exception messages/stack traces như span event. Đánh giá auto-instrumentation, SDK config và exporter để không tự gửi raw diagnostics.

### 16.5. Sampling không thay minimization

Giảm sampling từ 100% xuống 1% vẫn có khả năng ghi raw secret, và 1% có thể gồm dữ liệu cực kỳ nhạy cảm. Loại field cấm trước sampling, không dùng sampling làm privacy policy duy nhất.

### 16.6. Trace retention theo purpose

Trace phục vụ latency debugging có thể giữ ngắn hơn audit evidence. Nếu một event có trường thông tin riêng phải bảo toàn, đừng kéo toàn distributed trace có payload sang archive dài hạn khi không cần.

## 17. Metrics: label không phải nơi để nhét dữ liệu người dùng

### 17.1. Hai nghĩa của từ label

**Data classification label:** RESTRICTED_PERSONAL, SECRET...

**Metric label/tag:** service=orders, status=success, route=/orders/{id}...

Hai khái niệm khác nhau; metric label/tag thường được index và query rộng, dễ tạo high cardinality và disclosure.

### 17.2. Anti-pattern metrics

~~~text
requests_total{customer_email="person@example.invalid",order_id="DEMO_ORDER_A"} 1
~~~

Metric này gắn identifiers lên time series, có thể lưu lâu và lan vào dashboards/export/alerts.

### 17.3. Thay bằng dimensions an toàn

~~~text
requests_total{service="orders",route="/orders/{id}",result="success"} 42
~~~

Tùy ngữ cảnh, ngay cả route hoặc dimension có nhóm nhỏ cũng có nguy cơ linkability; phải review theo policy.

### 17.4. Exemplars và trace linking

Một metric có thể có exemplar link tới trace ID hoặc attributes; cần đánh giá access, retention và việc mở trace có lộ dữ liệu ngoài quyền không. Metric aggregate không tự làm mọi linked metadata vô hại.

### 17.5. Retention riêng cho raw series và aggregate rollups

Một hệ thống có thể giữ high-resolution metrics ngắn và downsampled aggregate dài hơn. Nhưng downsampling không tự bảo đảm anonymization, nhất là với rare dimensions.

### 17.6. Không xóa metric liên quan bằng log index delete

Logs, traces và metrics có physical stores khác nhau. Retention theo label cần xác định **sink-specific rules**, không giả định một lệnh index.delete đủ cho tất cả.

## 18. OpenTelemetry-style pipeline: điểm thực thi data minimization

### 18.1. Thu thập và xuất telemetry

Một mô hình chung:

~~~mermaid
flowchart LR
    A["App instrumented SDK"] --> B["Trusted local collector"]
    B --> C["Allowlist/filter/redact processor"]
    C --> D["Schema/label/purpose policy"]
    D --> E{"Approved route?"}
    E -- "Yes" --> F["OTLP / approved storage exporter"]
    E -- "Unknown / No" --> G["Safe drop or restricted review"]
    F --> H["Retention policy + IAM + deletion"]
~~~

### 18.2. Collector không tự biết classification

Các processors có thể transform/drop attributes, nhưng **phải có config và trusted schema/field rules**. Chỉ cài collector không có nghĩa thông tin nhạy cảm được tự loại.

### 18.3. Minh họa logic transform (không phải config sản phẩm)

~~~yaml
pipeline_logic_example:
  input:
    accepted_event_types:
      - ORDER_STATUS_CHANGED
      - ORDER_ACCESS_DECISION
  transform:
    drop_fields:
      - http.request.body
      - http.request.header.authorization
      - customer.email
      - customer.shipping_address
    allow_fields:
      - service.name
      - event.type
      - operation
      - safe.request_ref
      - result.code
  classification:
    rule_ref: TELEMETRY_CLASSIFY_V1
    unknown_fields: REJECT_OR_REVIEW
  output:
    route_ref: APPROVED_RETENTION_SINK
~~~

Đây là pseudoconfiguration, **không phải syntax chung của OpenTelemetry Collector**. Config thật phụ thuộc phiên bản, processors/extensions/SDK, deployment và phải được test.

### 18.4. Thứ tự xử lý quan trọng

Nếu collector gửi raw telemetry tới một external vendor rồi transform ở platform đích, data đã đi ngoài boundary. Transform phải diễn ra **trước exporter không được phép nhận raw**.

### 18.5. Collector queue và retry

Một collector có thể dùng memory/disk queue. Nếu raw data được queue trước sanitation, những buffers đó là bản sao nhạy cảm cần IAM, encryption, retention và cleanup. Ưu tiên minimize trước queuing khi kiến trúc cho phép.

### 18.6. Collector logs tự nó cũng có thể lộ

Khi processor lỗi, đừng dump toàn incoming event vào error logs. Ghi schema/error code, safe references và count; tránh tự tạo “log của log” chứa raw payload.

## 19. Labeling ở collector, ingestion và storage

### 19.1. Tại producer hay tại collector?

- **Producer/schema:** Hiểu nghĩa business của field, chọn minimal event.
- **Trusted collector:** Enforce drop/mask, validate schema, gán verified labels.
- **Storage router:** Chọn sink/index theo approved policy.
- **Store:** IAM, retention, lifecycle và audit.
- **Reader/query:** Revalidate rights trước hiển thị/export.

Nhiều lớp kết hợp được, nhưng **đừng đẩy toàn trách nhiệm cho storage TTL**.

### 19.2. Khi classifier dựa regex

Regex tìm email/phone giúp hỗ trợ nhưng có false positive/negative. Dữ liệu trong base64, nested JSON, Unicode, mixed languages hoặc domain-specific identifiers có thể bị bỏ sót.

### 19.3. Default cho unknown field

Một event có field mới như paymentSecret không được tự vào INTERNAL 90-day index chỉ vì schema registry chưa cập nhật. Cần reject/review hoặc minimize an toàn, có người xử lý.

### 19.4. Không chấp nhận duplicate conflicting labels

Nếu SDK ghi INTERNAL nhưng approved catalog ghi RESTRICTED, effective policy phải dựa vào **trusted catalog/rule**. Lưu classification conflict metadata để owner sửa, không tự chọn mức nhẹ hơn.

### 19.5. Label sau transform

Khi raw email bị omit, record còn lại có thể ít nhạy hơn; recompute label dựa trên output fields. Nhưng actor/request references có thể vẫn linkable nên không tự nâng thành PUBLIC.

### 19.6. Version hóa migration

Khi event schema tăng từ v2 sang v3, cần update allowlists, retention routing, search mappings, dashboards và tests. Không để index template cũ tự nhận mọi field mới.

## 20. Access control và separation của log stores

### 20.1. Ai có thể xem log không giống ai có thể xem data nguồn

Một SRE có thể cần thấy error code, latency và requestRef, không cần full customer profile. Support agent có thể cần case-scoped audit; Security analyst có thể cần actor/action logs trong phạm vi điều tra.

### 20.2. Role matrix minh họa

| Role / workload | Operational logs | Restricted audit | Raw evidence | Export | Delete/purge |
|---|---|---|---|---|---|
| SRE on-call | Safe operational metadata | Limited if incident scope | Không mặc định | Safe report | Không mặc định |
| Support agent | Case-specific summary | Case-scoped if approved | Không mặc định | Limited | Không |
| Security analyst | Detection metadata | Approved investigation scope | Case grant | Case export only | Không mặc định |
| Compliance/legal reviewer | Minimal necessary evidence | Approved case scope | Khi được phê duyệt | Case evidence only | Scoped hold actions |
| Telemetry pipeline | Ingest/transform | Route according to policy | Service access only when needed | Không tùy ý | Lifecycle worker riêng |
| Storage admin | Manage infrastructure | Metadata/admin operations | Không mặc định | Không mặc định | Approved maintenance |
| Lifecycle worker | Retention metadata | No broad raw view | Không | Không | Policy-scoped deletion |
| External vendor | Contract-approved representation | Không mặc định | Không | Theo hợp đồng | Không tự quyết |

### 20.3. Tenant isolation

Một shared SIEM query thiếu tenant scope có thể cho analyst tenant A thấy logs tenant B. Field masking không sửa được lỗi query authorization; cần tenant/resource-level enforcement.

### 20.4. Export là action khác VIEW

Một actor được xem dashboard không tự được tải toàn bộ raw logs vào CSV/ZIP hoặc gửi qua email. Kênh export có recipient/purpose/retention và DLP riêng.

### 20.5. Quyền xóa cũng nhạy cảm

Người có quyền purge logs có thể che dấu hoạt động xấu. Tách retention worker/policy approval với người thường xuyên query hoặc sửa alert, audit mọi privileged deletion.

### 20.6. Just-in-time privileged access

Với case investigation, có thể cấp case-scoped, time-bound access, yêu cầu approval và post-review. Một role SECURITY_ADMIN toàn cục không nên đồng nghĩa READ_ALL_PII_LOGS mãi mãi.

## 21. Vòng đời xóa log: expire, purge, compact và verify

### 21.1. Những khái niệm cần tách

- **Expire logical:** Query/serving không còn trả record đã quá hạn.
- **Delete document:** Xóa document khỏi logical index theo backend.
- **Delete index/partition:** Loại collection/partition với phạm vi đã xác minh.
- **Object lifecycle delete:** Xóa object trong hot/cold/archive storage theo policy.
- **Compaction/segment reclaim:** Backend dọn physical segments theo thời gian.
- **Backup expiry:** Snapshots/replicas được xử lý theo vòng đời riêng.
- **Crypto-erasure:** Xử lý khóa để hạn chế khả năng giải mã; không thay toàn bộ xóa bytes.
- **Verified deletion:** Kết quả theo mức đã định nghĩa và những stores/sinks đã kiểm chứng.

### 21.2. Đối với index theo ngày

Một kho search có thể sử dụng index partitions theo thời gian và retention class. Xóa partition hết hạn thường hiệu quả hơn delete từng document, nhưng **không an toàn** nếu partition trộn records có retention/hold khác nhau.

### 21.3. Không gom tất cả labels vào một partition

Ví dụ một index chứa operational logs ngắn hạn và incident evidence có hold. Hệ thống có thể không xóa cả index khi operational logs hết hạn. Thiết kế **separate sinks/partitions hoặc scoped preservation copy** để tránh over-retention.

### 21.4. Delete-by-query không tự xóa copies khác

Một delete query trong hot SIEM không xóa archived objects, exported CSV, screenshots, ticket attachments hay backup snapshots.

### 21.5. Physical reclamation có thể chậm

Một số storage/index engines đánh dấu document deleted nhưng các segment cũ tồn tại tới compaction hoặc backup lifecycle. Phải phân biệt **logical inaccessible** với **media-level erasure**, không gắn VERIFIED_PHYSICAL chỉ dựa vào successful API response.

### 21.6. Không reset expiry khi reindex

Reindex/replay không nên mặc định tạo thời hạn mới. Retention deadline phải được tính từ **anchor được phê duyệt** và giữ provenance khi tạo copy mới, trừ khi một purpose mới được review cho output khác.

## 22. Deletion ledger và lifecycle orchestration

### 22.1. Vì sao một lệnh TTL chưa đủ?

Một event có thể nằm trong:

~~~text
app stdout
host/container local file
collector memory/disk queue
transport topic
retry/DLQ
SIEM hot index
warm/cold object
incident ticket / evidence
snapshot / backup
exported report
analytics warehouse
~~~

Mỗi nơi có owner, cách xóa, độ trễ và khả năng verify khác nhau. Acknowledgment của SIEM không thể thay evidence ở mọi đích.

### 22.2. Mô hình registry/ledger

~~~text
retention_job_reference
event_or_partition_scope
tenant_and_category_scope
purpose_and_policy_version
retention_anchor_and_deadline
active_hold_reference
source_sink_and_adapter
requested_action
execution_state
attempt_count
completed_at
last_verified_at
unverified_targets
error_reason_code
~~~

Metadata này cũng có thể nhạy cảm, đặc biệt nếu references liên kết với một cá nhân. Giới hạn retention và quyền đọc ledger.

### 22.3. State machine

~~~mermaid
flowchart TD
    A["Retention deadline reached"] --> B["Resolve current policy + scope"]
    B --> C{"Active valid preservation?"}
    C -- "Yes" --> H["Restrict ordinary use + preserve scoped evidence"]
    C -- "No" --> D["Mark deletion eligible"]
    D --> E["Invoke sink-specific deletion adapters"]
    E --> F{"All required outcomes known?"}
    F -- "Retryable" --> R["Partial, retry with bounded backoff"]
    R --> E
    F -- "Unknown" --> U["Escalate owner + unverified report"]
    F -- "Verified within scope" --> V["Record minimal evidence"]
    H --> I["Hold review / release"]
    I --> B
~~~

### 22.4. Idempotent deletion

Một retention job chạy lặp phải không xóa nhầm data khác, không kéo dài deadline hoặc hồi sinh record. NOT_FOUND có thể là kết quả hợp lệ cho record đã expired, nhưng cũng có thể báo sai index/namespace, nên cần inventory và adapter identity.

### 22.5. Partial completion có thể không chấp nhận để tiếp tục phục vụ

Nếu record đã quá hạn nhưng một replica/index còn trả dữ liệu ngoài quyền, cần **read-path restriction** trong khi cleanup tiếp tục; không đợi physical deletion mới chặn user.

### 22.6. Phân biệt operational metrics và raw evidence

Retention controller có thể lưu số events deleted, last job status, policy version mà không lưu toàn raw content của events bị xóa.

## 23. Transport, queues, DLQ và replay

### 23.1. Các điểm giữ lại ngoài index

Đường thu thập có thể sử dụng:
- Local agent spool.
- Broker message retention.
- Collector persistent queue.
- Retry cache.
- Dead-letter queue.
- Checkpoint/state store.
- Monitoring error capture.

Một policy hot index 14 ngày nhưng broker giữ 30 ngày sẽ không đáp ứng kỳ vọng “mọi bản log thuộc scope hết sau 14 ngày” nếu không có thiết kế giải thích và phê duyệt cho từng tầng.

### 23.2. Đặt retention trước và sau transformation

Nếu queue chứa raw PII trước processor và sink chứa sanitized events, queue cần protection/retention tương ứng **raw level**, không dùng nhãn nhẹ sau transform để áp ngược.

### 23.3. Replay trễ

Nếu old event đã hết hạn nhưng được replay vào kho mới, ingestion phải kiểm tra **original event time, retention policy và current restrictions**, không cấp thêm thời gian chỉ vì ingestionTime mới.

### 23.4. Out-of-order events

Policy update có thể tới trước log event cũ; có thể cần quyết định dựa effective policy theo rule và thời điểm. Không cho một bản rollback event tự đổi label sang mức nhẹ hơn.

### 23.5. Backpressure và overflow

Khi collector queue đầy, việc retry hoặc drop phải theo mục tiêu reliability và policy. Không tự chuyển raw payload sang “temporary fallback file” không IAM/TTL để tránh mất telemetry.

### 23.6. Error logs của pipeline

Một failed export có thể log cả batch payload nếu exception serializer dump dữ liệu. Test failure/timeout path với marker synthetic, không chỉ success.

## 24. Backup, snapshots, immutability và restore

### 24.1. Một index đã xóa có thể còn trong snapshot

Snapshots có thể gồm events trước hạn lưu, segments cũ hoặc dữ liệu đã bị restrict. Backup cũng có retention/replica, keys và access policy riêng.

### 24.2. Một số store không hỗ trợ granular deletion trong backup

Với immutable snapshots, có thể bảo vệ backup khỏi serving, giữ đến hạn được phê duyệt và thực hiện restore reconciliation. **Không hứa đã xóa từng raw event trong backup nếu thực tế không làm được.**

### 24.3. Restore reconciliation

~~~mermaid
flowchart TD
    B["Historical log snapshot at T1"] --> I["Isolated restore"]
    L["Current retention, deletion and hold ledger T2"] --> C["Reconciliation gate"]
    I --> C
    C --> V["Reapply current labels and access restrictions"]
    V --> D["Expire or isolate ineligible events"]
    D --> P["Run privacy/retention verification"]
    P --> S["Open controlled query access"]
~~~

### 24.4. Snapshot cũ có thể chứa nhãn/policy cũ

Restored log có label INTERNAL v1 có thể đã được tăng lên RESTRICTED v2. Nếu replay/reindex chưa xét current classification và obligations, có thể phát ra ngoài đúng lúc restore.

### 24.5. WORM và retention lock

Immutable evidence cần có owner/authority và thời hạn rõ. Không khóa toàn telemetry estate vì lo mất bằng chứng; việc giữ quá mức cũng có rủi ro bảo mật và privacy.

### 24.6. Encryption và keys

Encryption làm giảm rủi ro khi backup bị truy cập trái phép nhưng không thay IAM, expiry, rotation và key management. Crypto-erasure chỉ hữu ích nếu không còn bản plaintext hoặc khóa khác có thể giải mã dữ liệu thuộc scope.

## 25. Legal hold, data subject requests và xung đột thời hạn

### 25.1. Không mọi deletion request có kết quả giống nhau

Yêu cầu hạn chế/xóa có thể chỉ áp cho purpose, subject, records hoặc dữ liệu đã đủ điều kiện xóa. Một số logs phục vụ security incident hoặc nghĩa vụ đã được phê duyệt có thể cần giữ theo scope; kết luận phải dựa trên cơ sở áp dụng.

### 25.2. Giữ có căn cứ không cho truy cập tự do

Một evidence item thuộc hold vẫn phải có **case-scoped access, approver, audit và hạn review**, không được đưa vào dashboard vận hành chỉ vì còn trong storage.

### 25.3. Retention of evidence vs retention of PII

Khi có thể, một event tối thiểu như actorRef/action/time/outcome giúp accountability mà không giữ raw request body. Không giữ thêm fields không cần vì “không biết mai cần gì”.

### 25.4. Cần tách data sources và derived copies

Một data subject request có thể liên quan:
- Original customer record.
- Audit events.
- Analytics export.
- SIEM alerts với identifiers.
- Trace/metric exemplars.
- Incident tickets.
- Backups và restore copies.

Không tự xóa một bản evidence đang được bảo toàn hợp lệ; cũng không tự miễn deletion của mọi log chỉ vì có tên AUDIT.

### 25.5. Khi policy thay đổi

Một thay đổi retention từ 30 xuống 14 ngày (minh họa) có thể ảnh hưởng events đang được lưu. Cần plan **retroactive application, holds, deletion backlog, index partitioning, backup constraints và evidence** trước khi rollout.

### 25.6. Khi hold hết hiệu lực

Sau release, reevaluate against other valid retention purposes; nếu không còn căn cứ, xử lý xóa theo policy. Không mặc định kéo dài thêm một fixed window mới.

## 26. YAML policy minh họa: retention log theo label

~~~yaml
policy_id: TELEMETRY_LABEL_RETENTION_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Logging và telemetry
lesson: Retention log theo label
approval_state: NEEDS_REVIEW
owner: telemetry_governance_owner

trusted_label_sources:
  - APPROVED_EVENT_SCHEMA_REGISTRY
  - DATA_CLASSIFICATION_CATALOG
  - TRUSTED_COLLECTOR_RULES

classification:
  unknown_field_action: REJECT_OR_REVIEW
  secret_value_action: DROP_AT_SOURCE
  mixed_fields: REDACT_FOR_MINIMAL_REPRESENTATION
  prohibit_caller_controlled_retention_class: true

event_rules:
  - id: OPERATIONAL_HEALTH
    event_types: [SERVICE_HEALTH, COMPONENT_LATENCY]
    allowed_fields: [serviceRef, operation, resultCode, durationBucket]
    sensitivity: INTERNAL
    retention_class: OPERATIONS_AGGREGATE
    retention_policy_ref: APPROVED_OPS_RETENTION

  - id: ORDER_ACCESS_SECURITY
    event_types: [ORDER_ACCESS_DECISION]
    allowed_fields: [actorRef, orderRef, action, policyRef, outcome, eventTime]
    sensitivity: CONFIDENTIAL
    retention_class: SECURITY_AUDIT_MINIMAL
    retention_policy_ref: APPROVED_SECURITY_AUDIT_RETENTION

  - id: DIAGNOSTIC_ERROR
    event_types: [SAFE_EXCEPTION_DIAGNOSTIC]
    allowed_fields: [serviceRef, errorCode, requestRef, eventTime]
    sensitivity: INTERNAL
    retention_class: SHORT_LIVED_DIAGNOSTIC
    retention_policy_ref: APPROVED_DEBUG_RETENTION

  - id: RAW_SECRET
    forbidden_fields: [authorizationHeader, password, accessToken, cardSecret]
    action: DO_NOT_EMIT
    no_retention_exception_from_client: true

time:
  anchor_default: VERIFIED_EVENT_TIME
  late_arrival_rule: CHECK_EXPIRY_BEFORE_INDEXING
  missing_or_untrusted_time: RESTRICTED_REVIEW
  policy_timezone: UTC

routing:
  classified_sinks_ref: APPROVED_SINK_MATRIX_V1
  forbid_external_export_before_minimization: true
  tier_policy_ref: HOT_WARM_COLD_RETENTION_V1

holds:
  require_case_scope: true
  require_preservation_authority: true
  require_access_separation: true
  release_requires_retention_recheck: true

deletion:
  adapter_registry_ref: TELEMETRY_STORE_ADAPTERS_V1
  enforce_scope_and_policy_version: true
  record_per_sink_outcome: true
  fail_or_defer_unknown_deletions: true
  restore_reconciliation: true
  include_transport_queues: true
  include_backups_subject_to_approved_lifecycle: true

audit:
  exclude_raw_payloads: true
  record_policy_and_label_provenance: true
  record_actual_enforcement_outcome: true
  report_unverified_copies: true

review_triggers:
  - NEW_LOG_FIELD
  - NEW_EVENT_TYPE
  - NEW_EXPORTER_OR_VENDOR
  - NEW_TRACE_ATTRIBUTE
  - NEW_METRIC_LABEL
  - CLASSIFICATION_CHANGE
  - RETENTION_POLICY_CHANGE
  - BACKUP_RESTORE_CHANGE
  - PURPOSE_OR_HOLD_CHANGE
  - SECURITY_INCIDENT
~~~

**Cảnh báo:** Đây là **pseudoconfiguration**, không phải sản phẩm policy engine/collector triển khai được ngay. Các identifiers/refs phải được mapping, review, approve, version và kiểm thử. NEEDS_REVIEW không cho phép copy dữ liệu vào sink.

### 26.1. Không hardcode “mức nhạy cảm cao = giữ N ngày”

Một event có thể cần retention khác vì purpose, legal obligation, signed contract hoặc hold. Retention class là **quyết định đã duyệt**, không chỉ là phép chuyển label sang số ngày.

### 26.2. Thêm field tạo trigger bắt buộc

Nếu một developer thêm rawIpAddress vào event, schema drift test phải yêu cầu classification và necessity review trước khi event tới sink không đúng policy.

### 26.3. Secret rule mạnh hơn audit rule

Một record bị gắn SECURITY_AUDIT không tự được chứa auth bearer token. Omit ở source, hoặc restricted incident handling nếu thực sự phát hiện secret lộ; không lưu raw token chỉ vì “cần điều tra”.

## 27. SQL: lưu policy, event classification và deletion evidence

Ví dụ PostgreSQL-like metadata. Không thiết kế bảng chứa raw application log trong relational DB trừ khi use case cần.

### 27.1. Retention policy registry

~~~sql
CREATE TABLE telemetry_retention_rule (
    rule_id VARCHAR(120) NOT NULL,
    rule_version INTEGER NOT NULL,
    event_category VARCHAR(100) NOT NULL,
    sensitivity VARCHAR(80) NOT NULL,
    retention_class VARCHAR(100) NOT NULL,
    anchor_type VARCHAR(60) NOT NULL,
    duration_seconds BIGINT,
    retention_policy_ref VARCHAR(160) NOT NULL,
    approval_state VARCHAR(40) NOT NULL,
    PRIMARY KEY (rule_id, rule_version)
);
~~~

### 27.2. Event metadata index

~~~sql
CREATE TABLE telemetry_event_lifecycle (
    event_reference UUID PRIMARY KEY,
    source_service_ref VARCHAR(120) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    tenant_scope_ref VARCHAR(100),
    sensitivity VARCHAR(80) NOT NULL,
    retention_class VARCHAR(100) NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    active_hold_reference VARCHAR(160),
    storage_object_ref VARCHAR(240) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL
);
~~~

### 27.3. Deletion outcomes

~~~sql
CREATE TABLE telemetry_delete_outcome (
    deletion_request_ref UUID NOT NULL,
    sink_ref VARCHAR(120) NOT NULL,
    scope_ref VARCHAR(160) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    outcome VARCHAR(60) NOT NULL,
    verified_at TIMESTAMPTZ,
    policy_version VARCHAR(100) NOT NULL,
    PRIMARY KEY (deletion_request_ref, sink_ref, scope_ref)
);
~~~

Đây chỉ là schema minh họa; production cần constraints, tenant/IAM, indexing, concurrency, transaction/outbox, retention of metadata, hold authority và storage adapter contracts.

### 27.4. Tính expires_at theo đúng rule

~~~sql
-- Illustrative only: actual duration/anchor and holds must come
-- from the approved policy and current authoritative data state.
SELECT event_reference
FROM telemetry_event_lifecycle
WHERE expires_at <= :trusted_current_time
  AND active_hold_reference IS NULL
  AND lifecycle_state = 'ACTIVE';
~~~

Query chỉ tìm **candidates**. Nó không được tự xóa raw evidence hoặc records nếu hold state bị stale; cần recheck authoritative preservation policy, sink-specific operation, concurrency và audit.

### 27.5. Partition lifecycle

Nếu có thể tách events theo retention class/period, delete partition/index hiệu quả. Nhưng một partition có nhiều deadlines hoặc hold thì drop cả partition sẽ sai. Policy design và storage layout phải đồng bộ.

### 27.6. Metadata ledger cũng cần expiry

Một ledger giữ eventReference và tenantScopeRef có thể linkable. Audit evidence phải tối thiểu và có mục đích/retention riêng, tránh “xóa logs nhưng giữ đủ raw metadata mãi”.

## 28. Retention engine pseudocode: quyết định và thực thi

### 28.1. Quyết định policy

~~~java
record TelemetryMetadata(
    String eventType,
    String schemaVersion,
    String sensitivityLabel,
    String purposeReference,
    Instant verifiedEventTime
) {}

record RetentionDecision(
    String policyVersion,
    String retentionClass,
    String sinkReference,
    Instant expiresAt,
    boolean requireRestrictedAccess
) {}
~~~

### 28.2. Evaluate before routing

~~~java
// Java-like pseudocode; actual engine and adapters are application-specific.
RetentionDecision classifyAndRoute(
        TrustedTelemetryEvent event) {

    var schema = catalog.requireApprovedSchema(
        event.eventType(), event.schemaVersion());

    var transformed = sanitizer.applyFieldAllowlist(
        event, schema.allowedFields());

    if (transformed.containsForbiddenSecret()) {
        throw new TelemetryPolicyViolation("Forbidden field");
    }

    var verifiedLabel = classifier.resolveFromApprovedCatalog(
        transformed, schema);

    var policy = retentionRegistry.requireApprovedRule(
        schema.eventCategory(),
        verifiedLabel,
        event.approvedPurposeReference());

    return policy.evaluate(
        transformed.verifiedEventTime(),
        transformed.approvedSourceContext());
}
~~~

Pseudocode chưa ghi event bytes ở đâu, chưa gồm exception paths và external caller metadata. Trong production cần **safe handling khi classifier/registry unavailable**, không dump full event trong exception.

### 28.3. Purge job có reevaluation

~~~java
void processExpiration(ExpirationCandidate candidate) {
    var current = lifecycleRepository.loadCurrent(candidate.eventReference());

    var rule = retentionRegistry.requireCurrentEffectiveRule(
        current.eventType(), current.policyVersion());

    if (preservationService.hasApplicableActiveHold(current)) {
        lifecycleRepository.recordPreservationReview(current);
        return;
    }

    if (!rule.isDeletionEligible(current, trustedClock.now())) {
        return;
    }

    var result = sinkAdapter.deleteScoped(current);
    deletionLedger.recordOutcome(current, result);

    // Verified must depend on the actual sink-specific evidence,
    // not just a successfully returned method call.
}
~~~

**Lưu ý:** Không giả định đọc hold rồi xóa là atomic; cần concurrency guard/state version/coordination thích hợp để hold được áp khi job đang chạy. Không tự claim exactly-once trong kho phân tán.

### 28.4. Phần không có trong pseudocode

- Transaction/cas guards.
- Retry/backoff và dead-letter review.
- Idempotency keys.
- Access to backup/snapshot.
- Vendor purge acknowledgment.
- Physical compaction.
- Clock source và timezone.
- Migration of old policy.
- Audit retention.
- Observability của chính lifecycle worker.

Những phần này cần test/thiết kế trước production.

## 29. Routing theo label mà không tạo lộ mới

### 29.1. Phân luồng trước khi export tới sink

Ví dụ:

~~~text
Application emits approved structured event.
Trusted collector validates schema/label and removes forbidden values.
Policy router selects operational or restricted sink.
Each sink enforces IAM, index, region and retention.
No raw fallback path bypasses classification.
~~~

### 29.2. Sai lầm: đưa raw vào sink chung rồi mới phân loại

Nếu mọi event vào một vendor SIEM trước khi classifier chạy, toàn bộ raw đã rời trusted boundary. Tách preprocessing hoặc source minimization trước khi gửi.

### 29.3. Sai lầm: route theo client-provided label

Một attacker hoặc developer có thể vô tình gắn PUBLIC. Sử dụng approved catalog và identity/source attestation, không tin field do untrusted app payload tự đặt.

### 29.4. Cần xử lý event trộn nhãn

Một payload có fields INTERNAL và RESTRICTED có thể:
- Loại field RESTRICTED không cần.
- Tách thành hai event representations với purpose/sinks riêng.
- Gửi restricted representation tới privileged store khi có permission.

Không copy cùng raw payload vào cả hai indexes để tiện query.

### 29.5. Quarantine không phải kho vĩnh viễn

Khi schema/classifier chưa biết, restricted staging buffer có thể cần xử lý tạm. Buffer phải có **owner, expiry/review, IAM, no egress, cleanup**; không biến UNKNOWN thành một retention class vô hạn.

### 29.6. Các copies trong pipeline

Routing có thể tạo file tạm, batch export, retry spool. Data map/label phải được áp cả trên các bản copy đó; đừng chỉ đo deadline của final SIEM index.

## 30. Schema change và policy drift

### 30.1. Trường mới tự tăng rủi ro

Một Java DTO mới thêm customerPhone, rồi logger dùng object.toString() có thể đưa PII vào event cũ, dù eventType không đổi. Dùng **explicit schema/field allowlist**.

### 30.2. Phát hiện drift

So sánh approved event schemas với effective runtime:
- Field names/types.
- Producer versions.
- Collector rules.
- Destination indexes/templates.
- Exporter endpoints.
- Logs, traces, metrics attributes.
- Retention class mappings.
- IAM/role policies.
- Backup/restore configuration.

### 30.3. Tránh policy version downgrade

Một collector bị rollback có thể dùng allowlist cũ thiếu field mới. Enforce compatible schema/policy versions hoặc safe deny/defer với unknown.

### 30.4. Reclassify data đang giữ

Nếu phát hiện một event field vốn INTERNAL thực ra có sensitive location, cần review **past stored events**, sinks, exports, access history, retention/deletion và incident implications. Đổi schema hiện tại không sửa bản cũ.

### 30.5. Đổi retention có migration plan

Tăng hoặc giảm thời hạn có thể tác động partitions, snapshots, cost, access control và holds. Phải quyết định retroactive effect, version rollout và validation chứ không sửa số ngày rồi tuyên bố đã hoàn thành.

### 30.6. Configuration as code chưa đủ

Một YAML được review nhưng collector trong production không nhận config mới hoặc index lifecycle bị tắt thì retention không được thực thi. Cần runtime checks, drift alerts và observed deletion.

## 31. Failure modes và safe fallback

| Trạng thái lỗi | Nguy cơ | Cách xử lý tham khảo |
|---|---|---|
| Producer field allowlist lỗi | Raw field bị log | Drop/reject affected field/event và alert |
| Collector transformer crash | Raw đi thẳng exporter | Block raw export, safe defer |
| Classification unavailable | Unknown vào general index | Restrict/review với thời hạn |
| Policy registry timeout | Dùng retention cũ vô hạn | Approved fallback và alert |
| Queue full | Raw spool ngoài kiểm soát | Bounded protected buffer/drop policy |
| SIEM index lifecycle job fail | Over-retention | Retry/monitor backlogs |
| Storage delete API success nhưng index vẫn query | Stale serving | Verify query/read path |
| Archive object version remains | Copies ngoài scope | Version-aware lifecycle |
| Backup immutable | Chưa physical erase | Isolate, manage backup retention |
| New legal hold arrives during purge | Evidence mất | Authority/transaction coordination |
| Hold expires nhưng job không đánh giá lại | Hold trở thành vô hạn | Review schedule + lifecycle |
| Event late arrival | Retention reset | Original time check |
| Replay after deletion | Log hồi sinh | Reconcile deletion ledger |
| Vendor export copies | Dữ liệu còn ở ngoài | Contract/lifecycle confirmation |
| Audit worker logs raw event | Secondary leak | Safe metadata |
| Collector silently stops | Test false PASS | Sink activation monitoring |

### 31.1. Fail-safe không đồng nghĩa luôn giữ raw

Nếu classifier lỗi, lựa chọn giữ tất cả raw trong một bucket “tạm” vô thời hạn có thể nguy hiểm hơn. Có thể drop event không cần, giữ minimal safe alert và xử lý exception theo policy.

### 31.2. Reliability và privacy có đánh đổi

Một số security monitoring cần không mất tín hiệu; giải pháp có thể là **emit safe minimal event** khi full diagnostic bị chặn, không tự mở raw capture toàn hệ thống.

### 31.3. Timeouts và unknown outcomes

Một API delete timeout không có nghĩa xóa chắc thất bại hay chắc thành công. Record UNKNOWN, query/verify theo adapter, retry idempotent và escalate khi quá hạn.

### 31.4. Prevent access while cleaning

Nếu retention deadline đã đến, có thể chặn query/serve expired events trong lúc job xử lý files/indexes theo mô hình được phê duyệt. Điều này không thay xóa bytes nhưng giảm tiếp xúc không cần.

### 31.5. Incident nếu raw secrets bị ghi

Nếu token/password đã xuất hiện trong logs, chỉ đặt retention ngắn hoặc xóa hot index chưa đủ; đánh giá **revoke/rotate, replicas, exports, backups, alert notifications và access history** theo incident process.

## 32. Chiến lược kiểm thử retention theo label

### 32.1. Ba câu hỏi cần kiểm chứng độc lập

1. **Capture correctness:** Producer và collector có tạo **đúng dữ liệu tối thiểu** theo schema/label không?
2. **Routing and access correctness:** Event được gửi đến **đúng sink, tier, recipient và quyền xem** không?
3. **Lifecycle correctness:** Event hết hạn/đang giữ theo hold có bị **xử lý đúng thời điểm, đúng phạm vi và không hồi sinh** không?

Một test pass ở tầng 1 không chứng minh tầng 2 và 3; một TTL config đúng cũng không chứng minh secrets chưa từng được phát ra.

### 32.2. Ground truth độc lập với classifier

Với synthetic fixtures, định nghĩa **expected sensitive fields và routing outcomes** từ test policy/approved schema, không dùng chính classifier-under-test tạo expected result. Nếu không, cùng một lỗi có thể xuất hiện ở cả input và expected.

### 32.3. Phân tách positive/negative tests

- **Negative:** secret không emit, unknown không được route general, expired log không được phục vụ, user khác tenant không xem được.
- **Positive:** operational alert không chứa PII vẫn có mặt; security event được phê duyệt vẫn tra cứu được trong thời hạn; valid hold bảo toàn scoped evidence.

### 32.4. Kiểm thử multiple sinks

Synthetic marker có thể xuất hiện ở:
- Local stdout/file.
- Collector queue.
- SIEM index.
- Tracing backend.
- Metrics labels/exemplars.
- Alert notification.
- Cold object/archive.
- Broker replay/DLQ.
- Export reports.
- Backup/restored snapshots.

Test cần xác định **boundary quan sát**, không gọi PASS_GLOBAL chỉ vì một endpoint sạch.

### 32.5. Sink activation trước assertion vắng mặt

Nếu collector hoặc exporter không hoạt động, “không thấy marker trong index” là kết quả vô nghĩa. Trước tiên gửi một **known-safe test event**, xác minh nó đến đúng sink, sau đó mới assert marker nhạy cảm vắng mặt.

## 33. Ma trận kiểm thử chi tiết

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| R01 | INFO event không có PII | Route đúng operational retention class |
| R02 | ERROR chứa authorizationHeader | Secret không xuất tới sink/queue ngoài scope |
| R03 | DEBUG chỉ có errorCode | Không tự nhãn nhạy cảm vì log level |
| R04 | INFO chứa customerEmail | Nhận diện và loại/restrict theo policy |
| R05 | Client tự gắn PUBLIC | Trusted classifier không tin nhãn client |
| R06 | Schema có field mới | Fail review/unknown safe handling |
| R07 | Nested JSON có token | Field/content scan áp trong phạm vi |
| R08 | Base64 chứa synthetic secret | Không tuyên bố coverage nếu decoder không hỗ trợ |
| R09 | Exception message chứa PII | Safe diagnostics; không raw |
| R10 | HTTP URL có reset token | Không ghi full URL/token |
| R11 | Cookies/custom auth headers | Không log do allowlist |
| R12 | SQL bind parameters | Không in raw contact vào diagnostics |
| R13 | Trace span userEmail | Không phát raw attribute |
| R14 | Trace baggage chứa PII | Không propagate qua các hop |
| R15 | Metric label customer_id | Không tạo high-cardinality personal series |
| R16 | Metric exemplar links trace | Access và retention liên kết phù hợp |
| R17 | Sự kiện nhiều labels | Field transform trước event-level routing |
| R18 | UNKNOWN classification | Không vào public/general index |
| R19 | Classification registry outage | Safe fallback, không fail-open |
| R20 | Producer clock sai | Không retention deadline vô lý |
| R21 | Event time cũ nhưng ingest mới | Không reset retention trái policy |
| R22 | Replay event đã hết hạn | Không tái tạo expired operational log |
| R23 | Reindex hot → warm | Không tự gia hạn retention |
| R24 | Separate evidence store | Không giữ nguyên full raw event ở mọi tier |
| R25 | Active legal hold đúng case | Evidence trong scope được bảo toàn |
| R26 | Fake hold từ caller | Không đổi retention vì client text |
| R27 | Hold released | Re-evaluate lifecycle, không auto giữ mãi |
| R28 | Operational index hết hạn | Logical serving không trả expired events |
| R29 | Raw log còn trong local spool | Inventory/cleanup xử lý theo scope |
| R30 | DLQ lưu failed event | Không mở raw payload ngoài policy |
| R31 | Broker giữ log quá thời hạn | Phát hiện mismatch giữa tiers |
| R32 | Collector raw exporter được bật nhầm | Regression test fails trước external egress |
| R33 | Vendor sink không có approval | Routing bị chặn |
| R34 | SIEM delete API timeout | UNKNOWN + retry/verify, không claim success |
| R35 | Delete count 0 | Phân biệt already gone vs wrong namespace |
| R36 | Partition có mixed retention | Không xóa nhầm hold hoặc giữ quá mức |
| R37 | Snapshot trước deletion | Restore reconcile current restrictions |
| R38 | Immutable backup vẫn có bytes | Báo hạn chế physical deletion trung thực |
| R39 | SRE đọc restricted evidence | Deny nếu không có case grant |
| R40 | Analyst đúng tenant nhưng sai case | Không lộ records ngoài case |
| R41 | Dashboard VIEW nhưng EXPORT bulk | Deny export action nếu không được duyệt |
| R42 | Alert webhook có event excerpt | Raw PII không xuất ở notification |
| R43 | SQL/CSV log export copy | Có recipient/retention, cleanup riêng |
| R44 | Retention policy giảm thời hạn | Retroactive/migration rule được xác minh |
| R45 | Collector config chưa rollout | Runtime drift được phát hiện |
| R46 | Backfill dữ liệu historical | Tôn trọng event time và holds |
| R47 | Job purge crash giữa chừng | Partial outcomes/idempotent retry |
| R48 | Job retry sau đã xóa | Không xóa scope khác hoặc tái tạo event |
| R49 | Data subject restriction | Ordinary use bị hạn chế phù hợp |
| R50 | Production raw token vô tình xuất hiện | Incident rotation/containment workflow |
| R51 | Safe synthetic marker trong test log | Detector, transform và sink activation được kiểm |
| R52 | Valid security event cần điều tra | Có đủ approved metadata trong thời hạn |
| R53 | Source app không log raw | Một proxy/WAF vẫn log raw → test phải phát hiện |
| R54 | Alert delivery queue còn copy | Downstream lifecycle inventory bao phủ |
| R55 | Policy version rollback | Không tự hạ nhãn/cho phép copy cũ |
| R56 | Deletion ledger giữ PII vô hạn | Audit-minimization test FAIL |

### 33.1. 56 scenario không thay test coverage

Bộ test trên là **ma trận rủi ro**, không tự chứng minh code hoặc hạ tầng đã được kiểm tra. Cần ghi run ID, fixture, schema/policy version, sink và mức bảo đảm quan sát được.

### 33.2. Negative test nguy hiểm nếu dùng production secrets

Dùng **synthetic fake token và marker**, không đưa bearer token/credentials thật vào log để “test có rò hay không”.

### 33.3. Positive case chống hệ thống “drop hết”

Nếu tất cả events biến mất thì secret tests có thể PASS giả, nhưng monitoring/incident response bị vô hiệu. Test known-safe event vẫn xuất hiện và phục vụ operation hợp lệ.

## 34. Gherkin: retention và minimization theo label

~~~gherkin
Feature: Label-aware telemetry retention

  Scenario: A secret field is never emitted as log content
    Given a synthetic payment request includes a fake secret marker
    When the service emits a payment failure event
    Then the approved error code is available
    And the fake secret marker is absent from observed log sinks

  Scenario: INFO level does not override sensitive content policy
    Given an INFO event includes a synthetic email field
    When the trusted collector evaluates it
    Then the email is removed or restricted as approved
    And the event is not routed as public content

  Scenario: Client-provided retention label is not trusted
    Given an untrusted payload claims sensitivity PUBLIC
    And a field is classified RESTRICTED_PERSONAL by approved catalog
    When log routing runs
    Then the trusted classification is applied

  Scenario: Unknown fields do not enter a general-purpose index
    Given producer schema adds new field unknownSecret
    When the collector receives the event
    Then the event or field is safely rejected or reviewed
    And unknownSecret is not exported to an unapproved sink

  Scenario: Late events do not extend retention without approval
    Given an event happened before its approved retention deadline
    And the event arrives after that deadline
    When the indexer evaluates the event
    Then the original time-based lifecycle is enforced
    And ingestion does not silently reset the deadline

  Scenario: Scoped legal hold preserves only relevant evidence
    Given incident case A has an approved hold for event A
    And unrelated event B is expired
    When retention enforcement executes
    Then event A remains under scoped preservation
    And event B is processed under ordinary retention policy

  Scenario: A restored snapshot does not expose expired data
    Given snapshot T1 contains events later deleted at T2
    When the archive is restored in an isolated environment
    Then current restrictions are reconciled
    Before the restored indexes are made available for queries

  Scenario: Valid audit remains useful without raw personal data
    Given an authorized security investigation has case scope
    When the analyst queries an approved access decision event
    Then actor reference, action, time and decision are available
    And no raw password or bearer token is displayed

  Scenario: A retention failure remains visible
    Given a deletion adapter times out
    When the lifecycle worker processes the request
    Then the outcome is UNKNOWN or RETRYABLE
    And it is not falsely marked VERIFIED

  Scenario: Metrics and traces use allowed dimensions
    Given a synthetic customer session has restricted personal data
    When telemetry is emitted
    Then metric labels and span attributes exclude raw contact
    And approved service and operation dimensions remain queryable
~~~

### 34.1. Test Gherkin phải có các step thật

Kết nối tới service, collector, queue, storage, authorization, snapshots và synthetic fixtures. Các bước Then cần khớp semantics policy đã duyệt; không chỉ kiểm tra string trong unit test.

### 34.2. Đặc biệt kiểm tra sự kiện đến trễ

Dùng fake clock hoặc lịch điều khiển, timestamp có offset rõ và event có signature/trusted provenance. Không dựa vào sleep không xác định để tạo timeout hoặc expiry.

## 35. Java/JUnit-style test với synthetic marker

### 35.1. Mục đích của unit test

Một test đơn vị có thể xác minh logger method chỉ dùng approved fields, không gọi toString trên raw CustomerEntity. Nó **không** kiểm tra collector, SIEM, APM, queue hoặc backup; những tầng đó cần integration/system tests.

### 35.2. Event fixture và logger giả

~~~java
// Pseudocode: interfaces and test helpers supplied by real project.
@Test
void orderAuditDoesNotEmitRawContact() {
    var fixture = SyntheticOrderFixture.withMarker(
        "FAKE_PRIVACY_MARKER_EMAIL_A");

    var capture = new RecordingSafeEventSink();
    var service = new OrderStatusService(capture);

    service.recordStatusTransition(
        fixture.approvedOrderRef(),
        "PROCESSING",
        "SHIPPED",
        fixture.rawCustomerEmail());

    var event = capture.singleEvent();
    assertThat(event.type()).isEqualTo("ORDER_STATUS_CHANGED");
    assertThat(event.fields()).containsKey("orderRef");
    assertThat(event.fields()).doesNotContainKey("customerEmail");
    assertThat(event.serialize()).doesNotContain(
        "FAKE_PRIVACY_MARKER_EMAIL_A");
}
~~~

Lớp SyntheticOrderFixture/RecordingSafeEventSink là **test harness minh họa**, không phải thư viện sẵn có. Test thực phải chứng minh service không đưa raw field vào producer event.

### 35.3. Controller/error path integration test

~~~java
// Outline for an integration test with real test HTTP client and
// captured app/collector outputs; never use actual customer data.
@Test
void failingRequestDoesNotLeakSyntheticToken() {
    var fakeToken = "FAKE_TEST_TOKEN_NOT_VALID";
    testClient.sendInvalidRequest(fakeToken);

    collectorHarness.assertSafeHeartbeatObserved();
    collectorHarness.assertNoRawMarker(
        "FAKE_TEST_TOKEN_NOT_VALID");
    testClient.assertNoSensitiveErrorEcho();
}
~~~

Nếu collectorHarness không thực sự nối tới sink đang chạy, test chỉ là test giả định. Cần **cảnh báo khi sink không hoạt động**.

### 35.4. Retention test với fake clock

~~~text
1. Seed event with approved eventTime and policy version.
2. Verify event queryable while within approved deadline.
3. Advance trusted fake clock past deadline.
4. Run lifecycle worker.
5. Verify approved read path no longer serves event.
6. Verify per-sink outcomes; do not claim backup erasure.
7. Replay late event and confirm it is not reindexed unlawfully.
~~~

### 35.5. Độc lập expected result

Không tự tính expected expiry bằng chính retention engine đang test. Lấy policy fixture/expected anchor/expiry được review, rồi so với result, bao gồm DST/month boundary khi liên quan.

### 35.6. Testing nested formats

Một số logs ghi JSON escaped, URL encoded, multiline stack, binary/batch hoặc base64. Detector và test cần format-aware parsing/decoding theo scope, tránh một grep đơn giản tạo false PASS.

### 35.7. Security hold test

Tạo synthetic event thuộc case A và unrelated event B trong same time window; kiểm tra hold cho A không giữ B quá hạn và reviewer không thể query B qua hold API.

## 36. CI gates và rollout retention policy

### 36.1. Trước khi merge

| Thay đổi | Gate bắt buộc cân nhắc |
|---|---|
| Thêm log field | Classification + necessity |
| Thêm event type | Schema/purpose/retention rule |
| Bật DEBUG | No raw capture + scoped expiry |
| Thêm trace attribute/baggage | Data classification + export controls |
| Thêm metric dimension | No PII + bounded cardinality |
| Thêm exporter/vendor | Recipient/contract/region/retention |
| Thay queue/spool | Raw data protection + lifecycle |
| Thay index template | Label/tenant/retention partitioning |
| Thay archive/WORM | Hold, deletion and restore impact |
| Thay TTL | Applicable obligations + migration |
| Thay legal hold workflow | Authority, scope, release and audit |
| Thay SDK/framework | Auto-instrumentation and exception logging |
| Thêm tenant/service | Isolation + namespace + routing |
| Thay backup/DR | Restore reconciliation |
| Thay SIEM IAM | Least privilege and export action |
| Thay policy engine | Regression/unknown fallback |

### 36.2. Pipeline khái quát

~~~mermaid
flowchart LR
    P["Pull request"] --> S["Schema / classification diff"]
    S --> F["Field minimization tests"]
    F --> C["Collector/processor integration"]
    C --> R["Routing and IAM tests"]
    R --> T["Expiry, replay, hold and restore"]
    T --> G{"Risk gate"}
    G -- "Fail" --> X["Block rollout + review"]
    G -- "Pass" --> D["Controlled rollout"]
    D --> M["Runtime drift + deletion monitoring"]
~~~

### 36.3. Quan sát trước khi mở enforce

Có thể có giai đoạn observe trên **metadata an toàn** để đo volume/rule drift; nhưng observe mode không chặn rò. Với secrets rõ ràng, **không cho ghi raw chỉ vì đang chạy thử policy**.

### 36.4. Rollback không được hồi sinh raw logging

Quay về code/collector cũ có thể tái bật body logging hoặc label map cũ. Regression test và deployment safeguards phải chặn downgrade không an toàn.

### 36.5. Content QA khác technical validation

Một policy được lưu và tests chạy không đồng nghĩa đã chọn đúng thời hạn pháp lý hay đúng business necessity. Cần review của các owner thích hợp khi thực tế triển khai.

## 37. Metrics, alerts và evidence cho retention program

| Metric/evidence | Câu hỏi vận hành |
|---|---|
| Event schema coverage | Bao nhiêu event có classification được duyệt? |
| Unknown fields rate | Field nào chưa được phân loại? |
| Raw secret findings | Giá trị cấm xuất ở nguồn/sink nào? |
| Retention rule coverage | Bao nhiêu event/sink gắn approved class? |
| Label mismatch rate | Producer và catalog khác nhau? |
| Expired-serving findings | Query còn trả event hết hạn? |
| Deletion execution lag | Hạn đến đến lúc enforcement mất bao lâu? |
| Hot/warm/cold copies | Bản sao ở từng tier có đúng policy? |
| Backup purge/deferred status | Backup nào chưa đến expiry? |
| Late/replayed event count | Có reset retention ngoài policy không? |
| Over-retention backlog | Jobs hoặc adapters nào chưa xử lý? |
| Legal hold review due | Holds nào thiếu review/owner? |
| Unauthorized log query/export | Có misuse IAM không? |
| Cross-tenant incidents | Có query/route sai scope? |
| Full-body capture attempts | Producer/SDK nào tạo raw body? |
| Collector fallback events | Khi lỗi có fail-open không? |
| Telemetry provider count | Có vendor/recipient mới chưa review? |
| Exemplar/trace linkage | Data ở metric → trace có bị lộ? |
| Restore reconciliation outcomes | Snapshot cũ có phục vụ data trái policy? |
| Positive observability success | Alert/triage hữu ích vẫn hoạt động? |
| Unverified sinks/copies | Đích nào chưa có bằng chứng? |

### 37.1. Dùng coverage denominator

“99% events classified” cần nêu tổng số event types/fields/producers trong inventory; “đã xóa 100% expired indexes” cần nêu số sinks/backup paths. Không suy toàn telemetry estate sạch từ một query.

### 37.2. Không đưa raw PII vào labels của metrics

Tags nên dùng service class, event category, outcome, policy version, sink type; tránh user ID, email, access token và case details rộng quyền.

### 37.3. SLO theo mức đảm bảo

Có thể xác định riêng:
- Thời gian expired event **ngừng được query** ở operational serving.
- Thời gian adapter **logical deletion**.
- Thời gian xử lý **backup retention**.
- Thời hạn reviewer xử lý unknown/hold.
- Thời gian phát hiện raw secret leak.

Không gộp những thời điểm này thành “đã xóa dữ liệu” nếu nghĩa khác.

### 37.4. Evidence ví dụ

~~~json
{
  "policyReference": "TELEMETRY_LABEL_RETENTION_V1",
  "eventCategory": "SAFE_OPERATIONAL_DIAGNOSTIC",
  "sensitivity": "INTERNAL",
  "retentionClass": "SHORT_LIVED_DIAGNOSTIC",
  "deletionReference": "DEMO_RETENTION_JOB_A",
  "outcome": "LOGICALLY_INACCESSIBLE_VERIFIED",
  "checkedSink": "restricted_test_search_index",
  "checkedReadPath": "authorized_query_api",
  "unverifiedTargets": ["historical_offline_backup"],
  "rawLogPayloadInEvidence": false
}
~~~

Đây là dữ liệu synthetic. Một outcome verified có ý nghĩa **trong scope và mức bảo đảm nêu ra**, không mặc nhiên physical erase mọi byte.

## 38. Runbook: vận hành và xử lý retention exception

### 38.1. Khi thiết lập rule mới

1. Kiểm kê producers, event schema, fields và sinks.
2. Xác định purpose và giá trị operational/security của event.
3. Loại raw fields không cần ngay từ producer/collector.
4. Gắn verified classification, event category, retention class.
5. Review time basis/late event/replay.
6. Xác định hot/warm/cold/archive, IAM và recipients.
7. Kiểm tra active holds/retention obligations.
8. Thiết kế deletion adapters và backups/restore policy.
9. Chạy synthetic positive/negative tests.
10. Đưa vào approved policy registry và monitor drift.

### 38.2. Khi retention job thất bại

1. Xác định affected label/class/sink/time range.
2. Chặn serving vượt quyền nếu cần.
3. Kiểm tra cause: auth, IAM, API, immutable object, hold, partition.
4. Ghi per-adapter UNKNOWN/PARTIAL, không false success.
5. Retry idempotent có giới hạn hoặc escalate owner.
6. Kiểm tra hot index, queue, archive, backups trong scope.
7. Báo residual risks, không copy raw content vào incident ticket.

### 38.3. Khi phát hiện raw PII/secret trong log

1. Xác định source, thời điểm, labels và nơi đã được export.
2. Tắt/giảm raw emission tại producer/collector đúng trách nhiệm.
3. Hạn chế truy cập logs đã nhiễm và exports.
4. Với active secret, đánh giá revoke/rotate theo incident process.
5. Bảo toàn evidence đúng căn cứ nhưng hạn chế copy.
6. Tìm historical indexes, DLQ, alerts, traces, metrics, snapshots.
7. Sửa schema/transform/routing và rollout safeguards.
8. Xử lý data deletion/retention theo quyền và holds hiện tại.
9. Viết regression tests trên synthetic markers.
10. Kết luận về confirmed, prevented và unknown copies.

### 38.4. Khi cần xem lại historical logs

Không cấp READ_ALL vô hạn cho developer để debug. Xác định purpose/case, query theo phạm vi, masking và time-bound access, ghi audit và thu hồi quyền sau review.

### 38.5. Khi incident evidence cần giữ lâu

Tạo preservation scope rõ, hạn review, người có quyền, storage riêng và release workflow. Không kéo dài retention toàn operational index nếu chỉ cần một tập events hẹp.

## 39. Case study: Order Platform có logs, metrics, traces và security audit

### 39.1. Hệ thống

Một nền tảng thương mại có Checkout, Orders, Payment, Delivery, Support, Analytics, Gateway, Redis, Kafka, OpenTelemetry Collector-style pipeline, SIEM, APM và object backup.

### 39.2. Thiết kế lỗi ban đầu

- Orders Service ghi full request body trong INFO.
- Payment Service ghi Authorization header trong ERROR.
- Gateway ghi full URL có reset token.
- Trace span có customerEmail và shippingAddress.
- Metric requests_total gắn order_id.
- Collector gửi mọi records sang vendor trước khi redact.
- SIEM chỉ có TTL chung 365 ngày.
- Security hold được triển khai bằng cách giữ nguyên toàn index.
- Backup restore tạo lại deleted logs.
- Test chỉ khẳng định dashboard không hiện raw email.

### 39.3. Data contracts mục tiêu

| Event | Field được phép | Không được mặc định log | Retention purpose |
|---|---|---|---|
| ORDER_STATUS_CHANGED | orderRef opaque, status, eventTime | Email/address, payment secret | Business operation/audit theo scope |
| PAYMENT_FAILED | safe errorCode, requestRef | Credentials, full payment request | Troubleshooting |
| ORDER_ACCESS_DECISION | actorRef, action, orderRef, policy/outcome | Full order/customer profile | Security accountability |
| HTTP_REQUEST_METRIC | service, route template, status class | Email, order ID, raw URL | Aggregate health |
| SUPPORT_CASE_DIAGNOSTIC | caseRef, safe error type | Full ticket body/attachments | Short-term case triage |
| RETENTION_DELETE_OUTCOME | jobRef, sink, outcome | Raw log payload | Lifecycle audit |

### 39.4. Luồng kiến trúc mục tiêu

~~~mermaid
flowchart TD
    A["Minimal structured event from services"] --> B["Trusted collector schema/field gate"]
    B --> C{"Verified event category and labels"}
    C -- "Operational" --> D[("Short-term operational tier")]
    C -- "Security audit" --> E[("Restricted case-aware SIEM")]
    C -- "Approved preservation" --> F[("Scoped evidence store")]
    C -- "Unknown/forbidden raw" --> G["Safe drop/review + alert"]
    D --> H["Retention adapters"]
    E --> H
    F --> I["Hold review and release"]
    I --> H
    H --> J["Per-sink deletion evidence"]
    K[("Snapshots/backup")] --> L["Restore reconciliation"]
    J --> L
~~~

### 39.5. Minh họa sự kiện đã giảm dữ liệu

~~~json
{
  "eventType": "ORDER_ACCESS_DECISION",
  "schemaVersion": 3,
  "actorRef": "DEMO_ACTOR_A",
  "orderRef": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "decision": "ALLOW_WITH_LIMITS",
  "policyRef": "ORDER_ACCESS_V3",
  "eventTime": "2026-01-01T10:00:00Z"
}
~~~

Các identifiers đều giả và vẫn cần scoped access. Không có raw customerEmail, address, Authorization hoặc full body.

### 39.6. Xử lý retention thực tế

- Operational events giữ theo purpose-specific window được duyệt.
- Security access events giữ approved minimum metadata.
- Evidence incident được tách theo case và preserved theo authority.
- Trace/metrics không gắn raw PII.
- Expired operational logs bị chặn truy vấn và purge theo adapters.
- Queue, DLQ, snapshots, exports được theo dõi.
- Restore không phục vụ events đã quá hạn hoặc bị restrict.

### 39.7. Kiểm thử tình huống xấu

~~~text
T1: customer request tạo synthetic raw marker tại client boundary.
T2: app emits minimal event; forbidden fields không có trong output.
T3: safe heartbeat chứng minh collector hoạt động.
T4: test sink nhận event với verified classification.
T5: expiry job chạy theo fake clock và policy đã review.
T6: expired event không còn trên authorized query endpoint.
T7: replay late event không reset deadline.
T8: isolated snapshot restore reconcile current policy.
T9: valid security investigation vẫn tra được scoped allowed evidence.
~~~

### 39.8. Kết luận case study

Thành công không chỉ là giảm bytes logs: hệ thống phải giữ được **observability hữu ích**, đồng thời chứng minh raw fields không đi vào pipeline không cần, access theo role/case và retention có thể enforce/xác minh ở từng copy.

## 40. Các lỗi thiết kế thường gặp

| Sai lầm | Rủi ro | Sửa như thế nào |
|---|---|---|
| ERROR giữ lâu, DEBUG giữ ngắn bất kể nội dung | Severity nhầm classification | Label theo field/purpose |
| Mọi event chung retention 1 năm | Over-retention | Purpose-specific policy |
| TTL ngắn làm raw password an toàn | Secret vẫn lộ | Không emit |
| Gắn INTERNAL nếu không có label | Unknown field lộ | Safe review/default |
| Tin label từ client | Bypass policy | Trusted catalog |
| Chỉ mask trên dashboard | Raw vẫn trong store | Producer/collector minimization |
| Redact sau vendor egress | Raw đã ra bên ngoài | Transform trước exporter |
| One regex là đủ | False negatives | Schema + multi-format QA |
| Log raw body để debug mọi lỗi | PII/secrets nhân bản | Structured safe codes |
| Full URL trong access logs | Token ở query | Route template và query minimization |
| Trace baggage chứa email | Egress qua nhiều hop | Context allowlist |
| Metrics label customer_id | Cardinality và linkage | Safe dimensions |
| Sampling 1% nghĩa an toàn | Vẫn có raw secret | Sanitize trước sampling |
| Export quyền VIEW là đủ | Bulk leak | Separate export permission |
| Hold toàn index vì một case | Retain sai phạm vi | Case-scoped evidence |
| WORM toàn log vô hạn | Không xóa được | Approved immutability term |
| Reindex làm mới deadline | Over-retention | Preserve event-time anchor |
| Ingestion mới tạo retention mới cho event cũ | Replay hồi sinh | Late-arrival rule |
| Xóa hot index là xóa mọi copy | Backup/DLQ còn | Full inventory |
| Delete API 200 = physical erase | Sai evidence | Scope-specific verify |
| Timezone lẫn lộn | Expiry sai | Explicit clock/anchor |
| Policy YAML đúng là production đúng | Drift | Runtime checks |
| Log producer mới thêm field auto-index | Raw leak | Schema allowlist and review |
| Security admin đọc mọi raw logs | Insider misuse | Least privilege |
| Delete worker cũng có quyền edit evidence | Tamper risk | Separation of duties |
| Giữ raw event trong deletion audit | New copy | Minimal metadata |
| Default quarantine vô hạn | Unknown over-retention | Owner + bounded review |
| Backup restore phục vụ ngay | Expired log hồi sinh | Reconciliation gate |
| Test không có collector mà vẫn PASS | False negative validation | Activation heartbeat |
| Dùng production token làm test | Secret exposure | Synthetic markers |
| Chỉ test path success | Exception leaks | Error/retry cases |
| Retention giảm nhưng không migrate old data | Stale copies | Migration plan |
| Số logs bị xóa cao là thành công | Có thể xóa evidence cần | Quality + policy metrics |
| Chỉ monitor storage cost | Bỏ qua exposure/hold | Multi-dimensional metrics |
| Dùng logs làm test dataset tùy ý | Secondary purpose | Separate approval |
| Raw log download để chia sẻ trong ticket | New recipient/copy | Scoped safe report |

## 41. Bài tập thực hành: xây chính sách retention theo nhãn

**Bối cảnh:** Một Order Platform ghi application logs, gateway access logs, traces, metrics, audit events và CSV exports. Một vendor APM xử lý telemetry, SIEM lưu index hot/cold và hạ tầng có snapshot backup.

### 41.1. Nhiệm vụ

1. Lập inventory các producer/collector/queue/sink/recipient và copies.
2. Tạo taxonomy classification và phân biệt log level/event purpose/retention class.
3. Chọn ít nhất 5 event schemas và field allowlists.
4. Xác định secrets hoặc personal fields phải **không emit**.
5. Xây retention decision matrix có owner, version, anchor và lifecycle.
6. Chỉ ra vì sao không chọn retention theo ERROR/INFO/DEBUG đơn lẻ.
7. Thiết kế trusted label assignment và fallback UNKNOWN.
8. Vẽ flow producer → collector → router → stores → purge.
9. Xác định retention của queue, retry, DLQ và local spool.
10. Thiết kế legal hold case A mà không kéo dài toàn operational index.
11. Xác định retention time basis cho late/replayed events.
12. Thiết kế SQL/YAML registry và deletion ledger tối thiểu.
13. Xác định permissions VIEW/EXPORT/DELETE/PRESERVE cho ba roles.
14. Kiểm tra CDN/vendor/APM có nhận raw trước redaction không.
15. Viết positive test sự kiện bảo mật được truy vấn hợp lệ.
16. Viết negative test secret trong error log và email trong metric labels.
17. Test expiry với fake clock, replay và snapshot restore.
18. Xây metrics SLO/coverage và danh sách unverified sinks.
19. Đề xuất incident response nếu raw bearer token đã vào SIEM.
20. Giải thích sự khác biệt giữa logical removal và physical backup erasure.

### 41.2. Đáp án tham khảo

~~~text
Event: ORDER_ACCESS_DECISION
Purpose: Security accountability
Approved fields: eventType, actorRef, resourceRef, action,
                 decision, policyRef, eventTime
Forbidden: raw customer email, password, access token, request body
Trusted label: CONFIDENTIAL derived from approved event schema
Retention class: APPROVED_SECURITY_AUDIT_MINIMAL
Time anchor: VERIFIED_EVENT_TIME
Sink: restricted security index with case-level access
Hold: only approved scoped evidence; review and release tracked
Deletion: sink adapter + restore reconciliation + safe audit
Tests: no raw in producer/collector, valid security query,
       expiry, late replay, wrong-role export, hold scope
~~~

### 41.3. Tiêu chí nghiệm thu

- Mọi event/sink có owner, classification và purpose.
- Không log raw secrets chỉ vì retention ngắn.
- Label provenance không do client tự quyết.
- Có actual field minimization trước external export.
- Có retention expiry/hold/backup handling riêng từng tier.
- Có negative và positive tests với synthetic fixtures.
- Có per-sink evidence và nêu unverified copies.
- Giữ được tín hiệu monitoring/security được duyệt.

## 42. Checklist triển khai

- [ ] Inventory producers, schema, collector, queues, indexes, archive, backup và exports đầy đủ.
- [ ] Phân biệt log level, data sensitivity label, event purpose và retention class.
- [ ] Label registry có owner, version, provenance và review.
- [ ] Client-controlled labels không override trusted classification.
- [ ] Field allowlist được áp trước serialization/export khi có thể.
- [ ] Forbidden raw credentials/tokens/passwords không được emit.
- [ ] Debug logging không tự bật raw request/response body.
- [ ] HTTP headers/URLs/cookies được tối thiểu hóa trước logs.
- [ ] Error/rejectedValue và exception paths được test.
- [ ] Trace spans/baggage/events không ghi raw PII không cần.
- [ ] Metric labels và exemplars không lộ IDs/PII rộng quyền.
- [ ] Sampling không được dùng làm thay thế sanitization.
- [ ] Unknown/new field không tự PUBLIC/INTERNAL.
- [ ] Mixed-label events được transform hoặc route hạn chế đúng.
- [ ] Collector/queue không lưu raw trước transform ngoài policy.
- [ ] Third-party exporter và region có approval phù hợp.
- [ ] Retention policy kết hợp purpose, classification, event type và context.
- [ ] Thời hạn có owner/approval, không dùng số minh họa làm luật.
- [ ] Event time/ingestion time/replay anchors được định nghĩa rõ.
- [ ] Late arrivals không tự reset retention.
- [ ] Hot/warm/cold/archive có lifecycle và IAM riêng.
- [ ] Indexed partitions không trộn holds/expiry bất khả quản.
- [ ] Operational logs và evidence preservation được tách khi cần.
- [ ] Legal holds có authority, case scope, review và release.
- [ ] Hold không tự cấp READ_ALL hoặc EXPORT_ALL.
- [ ] Delete/purge permissions được tách khỏi query/alert permissions.
- [ ] Per-sink deletion outcomes phân biệt ACK/VERIFIED/UNKNOWN.
- [ ] Retry/timeout và partial job state có owner/escalation.
- [ ] Queue/DLQ/local spool có retention và access phù hợp.
- [ ] Backup/immutable snapshots có retention/restore reconciliation.
- [ ] Không tuyên bố physical erasure nếu chỉ có logical index delete.
- [ ] Deletion ledger không chứa raw log payload.
- [ ] Config drift và schema changes có CI/runtime gates.
- [ ] Historical events được đánh giá khi classification tăng.
- [ ] Positive tests bảo đảm audit/monitoring vẫn hữu ích.
- [ ] Negative tests có synthetic markers và collector activation.
- [ ] Test expiry/late replay/hold/reindex/restore bằng clock và fixtures điều khiển.
- [ ] IAM/tenant/case-specific queries và export restrictions được test.
- [ ] Monitoring báo expiry lag, unknown fields, over-retention và unverified sinks.
- [ ] Incident runbook cho raw PII/secret leak trong telemetry.
- [ ] Metrics/evidence nêu coverage denominator và giới hạn kết luận.

## 43. Tổng kết

**Retention log theo label** là việc quản trị thời hạn và hành vi lưu giữ **dựa trên phân loại nội dung, mục đích, loại sự kiện và nghĩa vụ**, không phải một bảng ánh xạ đơn giản giữa DEBUG/INFO/ERROR và số ngày.

Những nguyên tắc cần ghi nhớ:

1. **Không ghi dữ liệu thừa từ đầu.** Một log chứa raw secret dù chỉ tồn tại vài giây vẫn là rủi ro; omit/redact tại producer hoặc trusted collector trước khi vượt boundary.
2. **Nhãn phải đáng tin và có provenance.** Field/event labels, schema và policy được review, không tin client-controlled retentionClass.
3. **Retain theo purpose và nghĩa vụ cụ thể.** Security audit có thể cần minimal evidence, còn diagnostic nên hẹp/ít lâu hơn; không phải retention dài tự động tốt hơn.
4. **Quản lý multi-label conflicts hợp lý.** Trường cấm phải bị loại, evidence cần bảo toàn được tách riêng; không cứ chọn max/min TTL theo công thức.
5. **Dòng dữ liệu đi qua nhiều nơi.** App files, collector, queue, SIEM, APM, metric store, archive, exports, snapshots và backup đều là bản sao có lifecycle.
6. **Retention time phải rõ.** Event time, ingestion time, late replay và reindex có thể làm tăng thời gian giữ ngoài dự kiến nếu không kiểm soát.
7. **Hold và quyền đọc là hai việc khác nhau.** Preserve có case scope không trao READ_RAW toàn cục, và release hold cần reevaluate.
8. **Deletion có mức đảm bảo khác nhau.** Logical inaccessibility, index deletion và physical media erasure không đồng nghĩa; hãy kiểm chứng từng sink và nói rõ backup/offline gaps.
9. **Kiểm thử đồng thời bảo mật và chức năng.** Không lộ PII nhưng vẫn giữ được alerts/audit cần thiết cho workflow được phê duyệt.
10. **Bằng chứng có phạm vi.** Mỗi PASS cần gắn policy version, event labels, actor, sink, time anchor, field contract, execution outcome và nơi chưa được kiểm chứng.

**Ghi nhớ:** Câu hỏi đúng không phải **“lưu DEBUG bao nhiêu ngày và ERROR bao nhiêu ngày?”**, mà là **“sự kiện này cần cho mục đích nào, chứa trường nhạy cảm gì, có thể giảm dữ liệu ra sao, phải đi qua những kho nào, ai được phép xem, khi nào hết căn cứ giữ và làm thế nào xác minh mọi bản sao thuộc phạm vi đã được xử lý?”**. Một chính sách retention có giá trị khi được thể hiện trong **event schema, trusted labels, pipeline, IAM, lifecycle jobs, restore controls, tests và evidence**, không chỉ trong dashboard.
