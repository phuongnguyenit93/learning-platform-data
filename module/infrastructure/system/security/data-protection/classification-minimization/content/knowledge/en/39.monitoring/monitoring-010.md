# Policy violation: phát hiện, phân loại và xử lý vi phạm chính sách bảo vệ dữ liệu

**Policy violation** trong quản trị dữ liệu là tình huống **một hành động thực tế, một trạng thái đang tồn tại hoặc một nghĩa vụ kiểm soát** không phù hợp với chính sách phân loại, tối thiểu hóa, sử dụng theo mục đích, truy cập, chia sẻ, lưu giữ, xóa hoặc bảo vệ bản sao đã được phê duyệt. Vi phạm có thể là **raw contact bị gửi đến consumer không có quyền**, log ghi token, bản export chứa field ngoài allowlist, retention quá hạn, dữ liệu đã xóa xuất hiện lại sau restore, nhãn bị hạ không có approval hoặc một PEP không còn thực thi chính sách. **Không phải mọi cảnh báo là vi phạm đã được chứng minh**, và **không phải mọi yêu cầu bị chặn là rò rỉ đã xảy ra**.

Bài thuộc chương **Monitoring** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, nơi người học thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: **kiểm kê, nhãn nhạy cảm, mục đích sử dụng và chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời**. Trong ngữ cảnh ấy, giám sát vi phạm là cầu nối giữa **policy được mô tả** và **control đã chạy thực tế**. Hệ thống không chỉ quan sát “có bao nhiêu request bị deny” mà còn cần biết **dữ liệu nào, tại thời điểm và phiên bản nào, nằm trong phạm vi nào, ai được phép làm gì, kết quả thực, bản sao và tác động hậu quả**.

> **Nguyên tắc:** Giám sát không thay thế enforcement. Một policy engine trả `DENY` nhưng API vẫn gửi response raw là **control bypass/vi phạm thực tế**, không phải thành công vì counter `deny_total` tăng. Ngược lại, 100 request bị chặn có thể là dấu hiệu **policy được thực thi đúng**, chưa đủ kết luận 100 lần dữ liệu đã bị lộ. Việc khẳng định vi phạm phải dựa **bằng chứng có nguồn tin cậy, ngữ cảnh quyết định và khả năng quan sát**, đồng thời không sao chép raw PII/secret vào finding, log hay ticket.

**Mục tiêu học tập:** Phân biệt policy breach, suspicious attempt, drift, coverage gap và incident; xây taxonomy vi phạm theo classification/purpose/access/export/retention/deletion/backup/CI/third-party; xác định policy intent, enforcement obligations và signals; thiết kế pipeline phát hiện ít dữ liệu, binding theo label/policy/data contract version; correlate telemetry, lineage và bản sao; tính risk/severity/confidence có điều kiện; triage–contain–remediate–verify; quản trị exception/false positive/false negative; viết YAML policy, JSON findings, SQL registry, Java/Spring Boot pseudocode, Mermaid; thiết kế negative tests, case study và checklist vận hành.

**Giới hạn:** Tên policy, số liệu, môi trường, thời gian, các đoạn SQL/YAML/Java, sự kiện và mức độ cảnh báo trong bài đều là **ví dụ giáo dục**, không phải chính sách pháp lý hay cú pháp có thể triển khai nguyên trạng cho mọi DLP/SIEM/CASB/EDR/broker/KMS. Bản thân một cảnh báo không xác định hành vi có vi phạm luật hay phải báo cáo cơ quan nào; phần đó cần chủ thể có thẩm quyền, bằng chứng phù hợp và nghĩa vụ áp dụng. Bước này chỉ viết tài liệu theo STEP_4, **chưa thực hiện Content QA chuyên môn STEP 6**.

## 1. Định nghĩa hành vi, trạng thái và nghĩa vụ vi phạm

Một policy violation có thể biểu hiện theo ba dạng, mỗi dạng cần đo khác nhau:

1. **Action violation:** Một thao tác trái chính sách được thực hiện, ví dụ `EXPORT_RAW` từ tenant A cho đối tác B không được duyệt.
2. **State violation:** Một tài nguyên đang nằm trong trạng thái không phù hợp, ví dụ object storage chứa file Restricted dưới public-read ACL hoặc export cũ còn active sau expiry.
3. **Obligation violation:** Hành động có thể được cấp quyền có điều kiện, nhưng **điều kiện bắt buộc** không được thực thi, ví dụ API trả masked view theo role nhưng không ghi audit bắt buộc, hoặc bản tải thiếu recipient-bound TTL.

Các policy có thể quy định **điều không được làm**, **điều chỉ được làm khi đáp ứng điều kiện** và **điều phải hoàn thành sau một trigger**. Do đó giám sát cần cả **ngay tại hành động**, **trạng thái định kỳ** và **deadline/lifecycle reconciliation**.

### Ví dụ về khác biệt

Một nhân viên thử tải contact chưa được cấp quyền:

- Nếu API `DENY` và không có byte nhạy cảm tới client: **blocked unauthorized attempt**, cần phân tích động cơ/tần suất nhưng chưa chứng minh leak.
- Nếu API `DENY` trong policy log nhưng proxy đã trả body: **enforcement bypass** có exposure cần điều tra.
- Nếu API `PERMIT` do quyền sai/label stale và trả raw body: **possible authorization/configuration violation**, kiểm rule, identity và dữ liệu thực đã được giao.
- Nếu người dùng có `PERMIT` để xử lý shipment nhưng tải toàn bộ contacts bằng bulk export: **purpose/volume/scope violation** có thể xảy ra dù basic RBAC cho phép.
- Nếu log không ghi action: **observability gap**, không kết luận không có vi phạm.

## 2. Phân biệt các trạng thái phát hiện

| Trạng thái/phát hiện | Điều đang biết | Không nên suy ra |
| --- | --- | --- |
| **Policy-compliant action** | Quyền và obligations đã được kiểm đúng scope. | Không có vi phạm ở đường khác hoặc sau đó. |
| **Prevented violation / blocked attempt** | PEP đã chặn hành động không hợp lệ. | Dữ liệu đã rò ra ngoài. |
| **Suspected violation** | Tín hiệu gợi ý hành vi sai policy. | Đã xác minh incident/vi phạm pháp luật. |
| **Confirmed control violation** | Có evidence sai rule/obligation với policy version rõ. | Đã biết toàn bộ người nhận/bản sao/tác động. |
| **Confirmed exposure** | Có evidence dữ liệu đã đi tới bên không được phép hoặc truy cập công khai. | Người nhận đã sử dụng/exfiltrate nếu chưa có bằng chứng. |
| **Policy configuration drift** | PEP/IAM/retention/config khác approved baseline. | Việc khai thác đã xảy ra. |
| **Classification/data contract drift** | Field/label/schema/version không còn khớp. | Dữ liệu luôn bị truy cập sai. |
| **Coverage gap** | Không quan sát được data path/role/region. | “0 findings” nghĩa đã sạch. |
| **False positive** | Alert sau review không phải vi phạm tương ứng. | Nên xóa hết telemetry của cùng loại vĩnh viễn. |
| **Accepted exception** | Quyền ngoại lệ được duyệt có scope/time/owner. | Dữ liệu tự thành Public hoặc obligation khác biến mất. |
| **Security/privacy incident** | Quy trình xử lý sự cố được kích hoạt theo impact/evidence. | Mỗi policy violation đều là reportable breach. |

**Không trộn bộ đếm:** `blocked_attempts`, `confirmed_violations`, `actual_exposures`, `coverage_gaps` và `incidents` có ý nghĩa khác nhau. Nếu dùng một “violation count” duy nhất, dashboard có thể vừa làm quá mức rủi ro vừa che mất bypass thực.

## 3. Mô hình policy decision: ai, làm gì, trên dữ liệu nào, vì sao?

Một quyết định bảo vệ dữ liệu thường phụ thuộc nhiều yếu tố:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `subject` | Danh tính người dùng/service/role có được xác thực? | `shipping_worker_scoped`. |
| `action` | Hành vi cụ thể là gì? | `VIEW_MASKED`, `EXPORT_RAW`, `DELETE_FIELD`. |
| `resource` | Asset, field, record, tenant, phiên bản nào? | `orders.delivery_phone`, tenant A. |
| `classification` | Nhạy cảm và loại dữ liệu? | `RESTRICTED / PERSONAL_CONTACT`. |
| `purpose` | Mục đích được duyệt, có còn hợp lệ? | `SHIPMENT_FULFILLMENT`. |
| `recipient` | Consumer/processor/region nào? | Authorized carrier integration. |
| `context` | Điều kiện thời điểm, case assignment, approval, device, network? | Active shipment/task. |
| `policy_version` | Quy định áp tại thời điểm hành động? | `data_policy_v8`. |
| `obligations` | Mask, encrypt, audit, TTL, watermark, allowed fields? | No raw field in support export. |
| `observed_outcome` | Thực tế permit/deny/deliver/persist/delete ra sao? | Raw response served. |
| `evidence_provenance` | Tín hiệu đến từ PEP/trust source nào? | API gateway + export registry. |

Có thể mô tả điều kiện **vi phạm đã xác nhận ở scope được quan sát**:

```text
approved_policy_decision = DENY
observed_controlled_action = EXECUTED
AND trusted evidence matches the same actor/action/resource/version
=> candidate CONFIRMED_CONTROL_VIOLATION (subject to evidence review)

approved_policy_decision = PERMIT_WITH_OBLIGATION(mask_phone)
observed_output_in_scope = RAW_PHONE_PRESENT
=> candidate OBLIGATION_VIOLATION / possible exposure

approved_policy_decision = DENY
observed_controlled_action = BLOCKED_NO_DATA_DELIVERED
=> PREVENTED_ATTEMPT, not proof of leak

no observed event because source telemetry unavailable
=> UNKNOWN_COVERAGE, not compliant
```

**Một deny event riêng không chứng minh response bytes đã thực sự bị chặn** nếu hệ thống có nhiều gateway/cache/streaming paths. Cần kiểm **enforcement point** có quyền chi phối kết quả và kết hợp test/network/recipient evidence khi xác định exposure.

## 4. Policy intent, control binding và effective behavior phải là ba lớp

Một cấu hình YAML trong Git nói “đối tác không được export phone” chưa bảo đảm sản phẩm thật có rule tại API, broker, warehouse, SaaS export hay signed link.

```mermaid
flowchart LR
    GOV[("Approved taxonomy / data catalog / policy versions")] --> COMP["Policy compiler / binding registry"]
    COMP --> AP["API/authorization PEP"]
    COMP --> DB["DB/RLS/column projection PEP"]
    COMP --> EVT["Event producer/broker/consumer PEP"]
    COMP --> EXP["Export/share/download PEP"]
    COMP --> LIFE["Retention/deletion/restore workflows"]
    AP --> OBS["Trusted minimal decision events"]
    DB --> OBS
    EVT --> OBS
    EXP --> OBS
    LIFE --> OBS
    OBS --> DET["Policy violation correlator"]
    GOV --> DET
    DET --> CASE["Finding / triage / incident response"]
    CASE --> FIX["Remediation and effective verification"]
    FIX --> GOV
```

**Ba tầng kiểm chứng:**

1. **Policy intent:** Taxonomy/category/owner/purpose/rule/exception đã được phê duyệt với version nào?
2. **Policy deployment/binding:** Rule thật đã được cấu hình ở đúng PEP/đích, version và scope?
3. **Effective behavior:** Khi hành động xảy ra, nó có bị chặn hoặc xử lý với obligations thật? Có test chứng minh không?

Nếu tầng 2 không được áp hoặc PEP không bao phủ một giao thức, **policy vẫn tồn tại nhưng không có hiệu lực**. Nếu tầng 3 thiếu telemetry, không được tự kết luận compliant chỉ từ deployment status.

## 5. Taxonomy chính sách có thể bị vi phạm trong module

| Nhóm chính sách | Tình huống sai | Tín hiệu cần thu |
| --- | --- | --- |
| **Classification** | Data Restricted bị gắn Internal/Public. | Schema/label/decision mismatch, source lineage. |
| **Purpose limitation** | Dùng contact giao hàng cho marketing không được duyệt. | Actor, action, purpose assignment, recipient contract. |
| **Data minimization** | `SELECT *` hoặc event serialize entire entity. | Output schema/field set, allowlist diff, byte-level synthetic tests. |
| **Access/authorization** | Role Support có quyền raw phone ngoài case được giao. | Effective IAM, scoped view, access tests. |
| **Masking/redaction** | UI mask nhưng API/download chứa raw. | Final network/export bytes + output policy. |
| **External sharing** | Report gửi partner/account/region không approved. | Share/export event, recipient/geo/version refs. |
| **DLP/egress** | Raw PII gửi qua email/webhook/chat ngoài destination. | DLP findings + authorization/context. |
| **Retention** | Logs/exports còn sau approved deadline không có hold. | Trigger, target copy, policy version, effective state. |
| **Deletion** | DELETE source nhưng warehouse/index không xử lý. | Deletion ledger, per-target apply status. |
| **Backup/restore** | Snapshot cũ phục vụ lại field đã xóa. | Restore watermark, restricted serving tests. |
| **Logging/telemetry** | Error handler ghi secrets/PII vào SIEM. | Synthetic canary marker, logger/export manifest. |
| **Testing/CI** | Production-derived fixture được upload public. | Fixture provenance, artifact paths/ACL, content classification. |
| **Third-party** | Vendor vẫn ingest sau offboarding hoặc subprocessor còn copy trái policy. | Connector/IAM/sync telemetry và disposition evidence. |
| **Encryption/key management** | Consumer có decrypt all-tenants ngoài purpose. | Effective KMS grants, access/decrypt audit. |
| **Data residency** | Mirror/report sang region không approved. | Target account/region/provider and copy inventory. |
| **Exception governance** | Expired break-glass vẫn active, actor tự approve downgrade. | Grant version, expiry, approval chain. |
| **Incident obligations** | Vi phạm xác nhận nhưng evidence/action quá hạn. | Workflow state, owner, response SLO và blockers. |

Một event có thể vi phạm **nhiều chính sách** cùng lúc, nhưng không nên mở nhiều incident rời rạc cho **cùng nguyên nhân/bản sao**, gây trùng khắc phục và làm sai số liệu. Cần multi-rule findings với common root cause và source asset.

## 6. Độ nhạy cảm không quyết định một mình severity

Hãy tách:

- **Policy severity/criticality:** Quy tắc nào bị vi phạm? Có hard gate với secret/child data/legal hold không?
- **Data sensitivity/category:** PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED, linkability, secret lifetime.
- **Actual exposure:** Bản raw đã được deliver/download hay mới là attempt bị deny?
- **Recipient/actor:** Internal need-to-know, unapproved employee, external SaaS, public link, anonymous access.
- **Volume/scale:** Field/records/tenants/time windows, tránh ghi số đếm làm lộ rare subjects.
- **Duration:** Misconfiguration còn active bao lâu, bản sao tồn tại tới khi nào?
- **Exploitability/compensating controls:** Resource grants và key access có mở rộng thực không?
- **Confidence/evidence:** Observation vs inference, sensor coverage và độ tin cậy nguồn.
- **Regulatory/contractual context:** Chỉ khi được xác minh theo jurisdiction/obligation, không tự gán nghĩa vụ.
- **Recovery/lifecycle:** Deletion/revocation có hiệu lực? Có replay/backup/recipient residual?

**High severity không đồng nghĩa high confidence.** Một detector phát hiện live-token pattern trong report nhưng chưa kiểm đó là real credential có thể là **high-priority investigation / suspected exposure**, không được khẳng định compromise. Ngược lại, một public-read object chứa Restricted file được xác minh dù chỉ một object có thể đòi containment nhanh.

## 7. Dữ liệu telemetry tối thiểu và nguy cơ hệ thống giám sát thành kho PII

Một monitoring pipeline nên lưu **metadata cho decision và hành động**, không lưu full request/response, raw customer fields hay DLP match samples trong SIEM.

### Bộ trường nên cân nhắc

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `event_ref`/`trace_ref` | Liên kết event và phục vụ idempotency. | Opaque; trace ID có thể liên kết hồ sơ. |
| `observed_at`, `event_time` | Phân biệt thời gian xảy ra và nhận. | Đừng quyết định stale chỉ theo wall clock. |
| `emitter_identity_ref` | PEP/sensor phát telemetry. | Xác thực emitter, chống spoof/replay. |
| `asset_ref`/`resource_version_ref` | Asset/field hoặc copy được áp rule. | Không nhúng raw email/path chứa PII. |
| `tenant_scope_ref` | Scope đã được verify ở nguồn. | Token/claim tự khai không phải authority. |
| `actor_ref`, `action` | Ai làm hành động gì. | Audit cần ACL/retention, có thể linkable. |
| `classification_ref`, `category_code` | Data label/categorization. | Binding với schema/content version. |
| `purpose_ref`, `recipient_ref` | Mục đích và bên nhận. | Không dùng raw recipient email khi có opaque ID. |
| `policy_ref`/`decision_ref` | Phiên bản policy và quyết định. | Phải biết effective policy tại action time. |
| `expected_obligations` | Quyền/điều kiện cần được enforce. | Ghi code/ref, không full policy có secrets. |
| `observed_outcome` | BLOCKED, DELIVERED, STORED, DELETED, PARTIAL. | Không chỉ boolean success. |
| `evidence_ref`/`coverage_ref` | Provenance, scope và gap. | Hạn chế truy cập evidence độc lập. |
| `exception_ref` | Override JIT/approval nếu có. | Kiểm expiry/authority/scope hiện hành. |
| `rule_version`, `detector_version` | Reproduce findings. | Version thay đổi có thể tạo drift. |

### Event mẫu không chứa raw PII

```json
{
  "event_kind": "DATA_POLICY_ACTION_OBSERVED",
  "event_ref": "audit_demo_019",
  "emitter_identity_ref": "trusted_export_gateway",
  "event_time": "2026-11-30T09:00:00Z",
  "asset_ref": "orders_delivery_contact_demo",
  "asset_version_ref": "orders_schema_v23",
  "tenant_scope_ref": "tenant_opaque_a",
  "actor_ref": "reporting_workload_demo",
  "action": "EXPORT",
  "recipient_ref": "unapproved_destination_demo",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "classification_ref": "restricted_personal_contact_v5",
  "policy_ref": "data_sharing_policy_v8",
  "decision_ref": "decision_demo_71",
  "expected_decision": "DENY",
  "observed_outcome": "DELIVERED",
  "evidence_ref": "restricted_verification_ref_019",
  "coverage_ref": "export_gateway_full_scope_v4",
  "raw_personal_values_logged": false
}
```

**Chỉ log những trường được approved**. `actor_ref`, `tenant_scope_ref`, `resource_ref` dù opaque vẫn có thể là **pseudonymous/linkable**, cần access controls/retention. Không gắn subject IDs vào metrics labels có cardinality lớn; dùng counters theo rule/asset class/status ở mức aggregation thích hợp.

## 8. Nguồn sự kiện và độ tin cậy của cảm biến

| Nguồn | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| **API authorization PEP** | Quyết định trước request/field view/export. | Không chắc downstream cache/plugin có bypass. |
| **Reverse proxy/gateway** | Response status, route, content policy signal. | Body sample nguy cơ lưu PII; streaming/trailers phức tạp. |
| **Database audit/IAM scan** | Quyền query, table/column grants, raw access. | RLS/owner/superuser/FDW/read replicas cần kiểm riêng. |
| **Object storage access/audit** | Grants, public exposure, object read/download. | Versioning/edge cache/offline downloads khác. |
| **Broker/consumer PEP** | Publish/consume policy, consumer scope, schema. | Broker ACL thường không hiểu per-record field label. |
| **DLP/CASB/egress sensors** | Content-like signals theo kênh. | False positives/false negatives, encrypted/unsupported content. |
| **CI/test artifact scanner** | Secret/PII candidates trong report/image/cache. | Hidden files, layers và historical downloads. |
| **Retention/deletion service** | Decision, request, per-target disposition. | API ACK không bảo đảm global erasure. |
| **Data catalog/label registry** | Approved categories, owner, schema/data contract. | Label có thể stale, sai source hoặc chưa deployed. |
| **KMS/IAM** | Grant/decrypt/role changes và effective tests. | Decrypt event không chứng minh data exported. |
| **Vendor/subprocessor attestations** | Contracted action/retention scope. | Không nhất thiết độc lập chứng minh mọi copy. |
| **Restore/replay tests** | Dữ liệu bị hạn chế có tái xuất hiện không. | Chỉ trong test paths được đo. |

**Sensor có quyền xem dữ liệu nhạy cảm cũng là một đối tượng cần giám sát**. Một DLP scanner để debug mà tự xuất raw match samples vào ticket có thể tạo một policy violation mới.

## 9. Kiến trúc detector: từ sự kiện tin cậy đến finding có ngữ cảnh

```mermaid
flowchart TD
    PEP["API/DB/broker/export/retention PEP telemetry"] --> ING["Authenticated minimal telemetry ingest"]
    SCAN["Bounded DLP/copy/schema scanners"] --> ING
    CAT[("Approved policy + labels + contracts")] --> JOIN["Temporal/versioned policy join"]
    LIFE[("Retention/hold/deletion ledger")] --> JOIN
    EXC[("Time-scoped exceptions")] --> JOIN
    ING --> NORM["Validate schema / provenance / dedupe"]
    NORM --> JOIN
    JOIN --> EVAL["Rule checks: expected vs actual/obligations"]
    EVAL --> EVID["Evidence + confidence + coverage assessment"]
    EVID --> FIND[("Finding registry / case correlation")]
    FIND --> TRI["Triage / contain / remediation"]
    TRI --> TEST["Effective access/copy/lifecycle tests"]
    TEST --> CLOSE["Verified closure and residual owners"]
    CLOSE --> CAT
```

### Các chức năng tối thiểu

1. **Authenticate emitter** trước khi nhận event làm bằng chứng; không tin custom `policy_id` do client gửi.
2. **Normalize** event type, timestamp, action, asset, tenant, actor, recipient và policy versions.
3. **Check idempotency/replay** bằng event refs/digests, tránh double-count.
4. **Join đúng thời điểm** với label, policy, permission, business purpose và exception **tại thời điểm hành động**, đồng thời kiểm current state.
5. **Evaluate obligations**, gồm required masking, encryption, audit, export projection, retention/hold.
6. **Capture provenance/coverage**, phân biệt full observation/partial/unobservable.
7. **Correlate** findings theo root asset, data flow, recipient, trigger, incident.
8. **Triage và respond** theo severity/confidence; feedback về policy/PEP/owner.
9. **Reconciliation jobs** kiểm drift/bản sao không có event, không dựa stream-only.
10. **Privacy by design**: event schema allowlist, metadata-only evidence, strict access, retention và chống feedback loop.

## 10. Correlation giữa hệ thống: không thể chỉ so rule ID

Một export nhạy cảm có thể đi qua **API → object storage → signed link → partner download → warehouse**. Các event trên mỗi hệ có reference khác nhau; monitoring muốn biết dữ liệu có thật sự rời trust boundary phải có **mapping/lineage** được phép.

| Mốc | Evidence | Ý nghĩa |
| --- | --- | --- |
| `EXPORT_REQUESTED` | API actor/action/purpose/tenant. | Có yêu cầu; chưa chứng minh file được tạo. |
| `AUTHZ_DECISION_DENY` | Policy engine decision/version. | Đáng lẽ không xuất. |
| `OBJECT_CREATED` | Trusted export pipeline, object/copy version. | Có bản copy ở storage. |
| `DOWNLOAD_GRANT_CREATED` | Recipient/expiry/scope. | Đã có quyền truy cập một đường. |
| `OBJECT_READ_SUCCEEDED` | Storage access audit. | Có read theo log coverage, chưa xác nhận người ngoài lưu offline. |
| `THIRD_PARTY_ACK` | Đích nhận theo contract/protocol. | Có acceptance; content/use cần thêm proof. |
| `OBJECT_DELETED` | Provider result/readback. | Chỉ ở target được kiểm, backups/downloads còn cần xét. |

Một `decision_ref` từ policy engine **phải join được với actual execution** trong data-plane hoặc test verifications. Nếu policy trả DENY nhưng không có corresponding egress audit vì đường xuất không được instrument, finding có thể là **unknown bypass risk**, chưa confirmed delivered.

### Không để correlation ID tạo leak

Dùng **opaque IDs có domain-specific scope**, mapping table hạn quyền và retention. Tránh ghép thẳng raw email/order number vào span attributes hoặc dùng cùng stable customer ID trong mọi vendor, khiến hệ monitoring trở thành công cụ theo dõi xuyên ngữ cảnh.

## 11. Phát hiện theo event, định kỳ và theo yêu cầu

| Kiểu kiểm | Phát hiện tốt | Điểm yếu |
| --- | --- | --- |
| **Real-time PEP event** | Unauthorized attempt, payload/recipient decision, bypass signal. | Sensor missing và delivery lag. |
| **Scheduled inventory reconcile** | Old public ACL, orphaned grants, export TTL/retention drift. | Lệch giữa lần scan, phí quyền và performance. |
| **Change-triggered checks** | Schema/label/role changes, new connector/topic/region. | Trigger không có cho backdoors/legacy systems. |
| **Time-based deadline checks** | Retention/delete SLA, exception expiry, holds. | Need trusted trigger/time and holiday/business logic. |
| **Synthetic canary tests** | Prove unauthorized export/view denied and masking works. | Chỉ kiểm paths/cases được chọn. |
| **Incident/manual investigation** | Unknown emerging patterns, vendor attestations. | Không mở rộng một case thành toàn coverage. |
| **Restore/replay drills** | Deleted field không resurrect sau snapshot/copy. | Test không phải bằng chứng mọi production backup. |
| **Third-party evidence reconciliation** | Contracted deletion/export requests, residual copies. | Vendor-only evidence/coverage có thể gián tiếp. |

**Monitoring không phải chỉ SIEM ingestion**. Với retention và deletion, nguồn sự kiện cần có **deadline state, per-target copy inventories và periodic effective checks**; một message `DELETE_REQUESTED` không đủ kết luận target đã xóa.

## 12. Event time, processing time, policy version và nghĩa vụ có hiệu lực

Các event có thể đến trễ hoặc lệch thứ tự. Ví dụ:

```text
T0: Policy v7 permits Support role to read masked phone.
T1: Policy v8 revokes raw export permission.
T2: Export occurs under an obsolete v7 PEP deployment.
T3: Sensor event from T2 reaches detector after v9 is active.
T4: Emergency exception v9 is approved for different record/tenant.
```

Nếu detector join mọi event vào **current policy v9**, có thể báo sai. Cần:

- **Event effective time** và nguồn đồng hồ đáng tin trong sai số cho phép.
- **Policy history** có phiên bản, effective-from/until, approvals và issuer.
- **Data classification/schema version** tại thời điểm event (source/derived asset).
- **Exception thời điểm đó**, scope actor/action/resource/recipient/expiry; không áp exception T4 hồi tố cho T2.
- **Observed PEP deployment version**, khác approved policy version.
- **Current restrictions/deletion ledger** khi đánh giá replay/restore và tác động còn đang diễn ra.
- **Out-of-order handling**, replay safety, de-dup và window closure.
- **Version conflicts** đưa vào review; không tự gắn severity 0 khi thiếu version.

**Phân biệt lịch sử và hiện tại:** Một action T2 có thể vi phạm policy lúc ấy; dù v9 nay cho phép tương tự, không xóa lịch sử incident hoặc giả định hậu quả đã biến mất. Ngược lại, snapshot lịch sử hợp lệ không cho phép phục vụ lại dữ liệu đã bị xóa theo current restrictions.

## 13. Dấu hiệu thiếu instrumentation và coverage cần báo trung thực

Một dashboard **0 violations** có thể là do:

- Broker/DB region mới không được collector enumerate.
- IAM của scanner chỉ thấy tenant A, bỏ tenant B.
- DLP parser không đọc được PDF scan, encrypted ZIP, custom Protobuf.
- Kafka consumer raw bypass không gọi shared authorization library.
- Export service mới không gửi telemetry hoặc emit schema khác.
- CI artifact uploader/third-party SaaS không có connector.
- Log sampling bỏ các sự kiện hiếm nhưng nghiêm trọng.
- Policy version sai, không join được vì renamed resource.
- Clock skew lớn, event bị drop khỏi processing window.
- Excessive rate/queue backlog, batch ingestion failures.
- Sensor outage dẫn tới silent failure thay vì `UNKNOWN`.
- Telemetry bị lọc bởi security policy/retention nhưng coverage dashboard vẫn đếm 100%.

### Coverage model cần có

```text
asset inventory denominator:
  eligible_assets_by_category_and_region
  observed_assets_with_trusted_sensors
  excluded_assets_with_approved_justification
  unobservable_assets_with_owner_and_deadline

event-path denominator:
  known producers/actions/PEPs
  emitting and validated telemetry paths
  bypassable or unsupported paths
  missing-data and ingest-gap periods

finding counts alone cannot provide coverage denominators.
```

**Không biến missing evidence thành compliant.** Nếu collector không biết dữ liệu trong một SaaS, phải báo `UNKNOWN/UNOBSERVABLE` với owner, workaround và thời điểm review. Nếu sensor có vấn đề, có thể cần tăng **secure degraded controls** (tạm hạn chế raw export) theo policy, thay vì raw allow vô điều kiện.

## 14. Xác định phạm vi hard-deny, policy obligation và monitoring-only

Không phải mọi rule có cùng cơ chế. Nếu không biết rule thuộc nhóm nào, việc xử lý alert sẽ mâu thuẫn.

| Loại rule | Ý nghĩa | Khi phát hiện không tuân thủ |
| --- | --- | --- |
| **Mandatory deny** | Một hành động không được phép, ví dụ public raw Restricted export. | Chặn tại PEP; nếu xảy ra delivery, triage exposure ngay. |
| **Conditional permit** | Được phép khi actor/field/purpose và obligations hợp lệ. | Kiểm từng obligation, không coi PERMIT là miễn kiểm. |
| **Mandatory duty** | Phải thực hiện một hành động sau trigger, ví dụ xóa bản sau retention due. | Monitoring theo deadline/từng target; xác định hold/exception. |
| **Risk-review rule** | Cần review chứ chưa khẳng định cấm tuyệt đối. | Finding REVIEW_REQUIRED, không tự gọi breach. |
| **Monitoring-only detector** | Phát hiện bất thường/đánh dấu thay đổi chưa có policy quyết định. | Alert suspected, cần xác minh policy và dữ liệu. |
| **Approved exception** | Override có owner/scope/time/authority. | Chỉ hợp lệ đúng actor/action/resource/purpose/expiry; audit không biến mất. |
| **Emergency break-glass** | Quyền tạm cấp theo incident/workflow. | JIT, expiry, reviewer, reason và post-use audit bắt buộc. |

Ví dụ “đơn hàng vừa giao có download 1.000 rows” có thể là **anomaly** nhưng chưa đủ để gọi policy violation nếu chưa có scope limit hoặc không biết business purpose. Cần gắn detector với **policy ID/version và định nghĩa điều kiện vi phạm**; nếu thiếu, tạo risk finding để data owner xem.

## 15. Policy-as-code: một bộ rule giám sát có nguồn tin cậy

Mẫu YAML sau là **thiết kế chính sách**, không phải cấu hình trực tiếp của SIEM, OPA/Rego, Spring Security, Kafka hay Prometheus. Từng rule cần PEP và signal source có quyền tương ứng.

```yaml
data_policy_violation_monitoring:
  policy_ref: data_monitoring_v6
  state: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  governance_owner_ref: team_data_security

  sources_of_truth:
    classification_registry_ref: approved_field_labels
    purpose_registry_ref: approved_processing_purposes
    retention_registry_ref: approved_record_type_retention
    deletion_ledger_ref: trusted_restriction_versions
    iam_registry_ref: effective_grant_inventory
    exception_registry_ref: scoped_and_approved_exceptions
    copy_catalog_ref: known_data_copies_and_recipients

  telemetry:
    signed_or_authenticated_emitters_required: true
    raw_payload_capture_default: DENY
    raw_pii_or_live_secrets_in_metrics: DENY
    allowlisted_event_schema: true
    policy_and_asset_version_required: true
    missing_sensor: UNKNOWN_COVERAGE
    missing_policy_at_event_time: REVIEW_REQUIRED
    event_dedup_by_ref_and_emitter: true

  violation_rules:
    - rule_ref: raw_restricted_export_to_unapproved_recipient_v3
      policy_type: MANDATORY_DENY
      target_action: EXPORT_RAW
      data_category: PERSONAL_CONTACT
      sensitivity_minimum: RESTRICTED
      require:
        - trusted_subject_and_tenant
        - allowed_export_action
        - approved_recipient_and_purpose
        - approved_schema_and_field_projection
      expected_when_unapproved: DENY
      observed_violation_signal: DELIVERED
      evidence_required:
        - authoritative_policy_decision_at_event_time
        - trusted_export_target_copy_event
      response: CONTAIN_AND_INVESTIGATE

    - rule_ref: contact_redaction_obligation_v2
      policy_type: CONDITIONAL_PERMIT
      target_action: SUPPORT_VIEW
      require_obligation: MASK_CONTACT
      violation_signal: RAW_CONTACT_PRESENT_IN_APPROVED_TEST
      evidence_required:
        - approved_output_schema
        - synthetic_end_to_end_response_verification
      response: FIX_PROJECTION_AND_REVERIFY

    - rule_ref: event_schema_drift_v2
      policy_type: REVIEW_REQUIRED
      target_action: PUBLISH_EVENT
      signal: UNKNOWN_OR_UNAPPROVED_FIELD_ADDED
      response: RESTRICT_NEW_SCHEMA_AND_REVIEW

    - rule_ref: contact_retention_missed_v4
      policy_type: MANDATORY_DUTY
      target_action: RETENTION_DISPOSITION
      deadline_ref: record_type_policy_trigger_and_due_state
      hold_check: REQUIRED
      targets:
        - source_database
        - approved_warehouse_copies
        - object_exports
        - search_and_cache
      signal: DUE_AND_NO_VERIFIED_DISPOSITION
      response: TARGET_SCOPED_RECONCILIATION

    - rule_ref: deleted_contact_resurrection_v2
      policy_type: MANDATORY_DENY
      target_action: RESTORE_OR_REPLAY
      signal: STALE_DATA_REAPPEARED_AFTER_RESTRICTION_WATERMARK
      response: QUARANTINE_TARGET_AND_RECONCILE

    - rule_ref: restricted_data_in_logs_v3
      policy_type: MANDATORY_DENY
      target_action: LOG_OR_TRACE_CONTENT
      signal: APPROVED_SYNTHETIC_SECRET_OR_PII_CANARY_DETECTED
      response: STOP_LOG_SOURCE_AND_CLEAN_COPIES

  exceptions:
    issuer_must_be_independent: true
    valid_scope_required:
      - actor
      - action
      - data_category
      - asset_or_record
      - purpose
      - recipient
      - time_window
    expired_exception: NOT_APPLICABLE
    deny_rule_override_requires_separate_authority: true

  alerts:
    deduplicate_by:
      - root_asset_ref
      - policy_rule_ref
      - effective_resource_version
      - recipient_scope_ref
    correlate_copy_lineage: true
    avoid_raw_values_in_tickets: true
    require_confidence_and_coverage: true

  closure:
    require_effective_control_tests: true
    require_per_copy_reconciliation_if_data_delivered: true
    unknown_targets_have_owner_and_due_date: true
    do_not_mark_global_erasure_from_provider_ack: true
```

**Cần tách** nguồn policy được duyệt, rule detector và enforcement. Một rule `observed_violation_signal: DELIVERED` không chứng minh được ngay nếu export service không phát sự kiện “DELIVERED” đáng tin; lúc đó phải báo gap, không giả evidence.

## 16. Event schema của finding: bằng chứng, mức độ chắc chắn và giới hạn

Một finding nên chứa **điều detector tin, bằng chứng nào hỗ trợ, thứ gì còn chưa kiểm và hành động cần làm**.

```json
{
  "finding_ref": "finding_demo_083",
  "status": "TRIAGE_REQUIRED",
  "rule_ref": "raw_restricted_export_to_unapproved_recipient_v3",
  "policy_ref": "data_monitoring_v6",
  "effective_policy_version_ref": "sharing_policy_v8",
  "event_ref": "audit_demo_019",
  "resource": {
    "asset_ref": "orders_delivery_contact_demo",
    "asset_version_ref": "orders_schema_v23",
    "tenant_scope_ref": "tenant_opaque_a",
    "data_category": "PERSONAL_CONTACT",
    "sensitivity": "RESTRICTED"
  },
  "observed": {
    "action": "EXPORT_RAW",
    "outcome": "DELIVERED",
    "recipient_ref": "unapproved_destination_demo",
    "purpose_ref": "MONTHLY_SALES_REPORTING"
  },
  "expected": {
    "decision": "DENY",
    "obligations_ref": "no_raw_contact_export_v2"
  },
  "assessment": {
    "signal_type": "CONTROL_MISMATCH",
    "confidence": "HIGH_IF_PROVENANCE_VALID",
    "severity": "UNDER_TRIAGE",
    "coverage": "SCOPED_EXPORT_GATEWAY",
    "confirmed_exposure": false
  },
  "evidence_refs": [
    "trusted_policy_decision_event_demo",
    "trusted_export_gateway_delivery_demo"
  ],
  "dedup_root_ref": "lineage_group_demo_017",
  "owner_ref": "data_security_response",
  "raw_payload_in_finding": false
}
```

**Chú ý:** Trong ví dụ, dù có delivery signal, cờ `confirmed_exposure: false` thể hiện trạng thái triage chưa xác minh **tính đúng nguồn, bytes/destination và phạm vi**; không phải phủ nhận rằng signal đáng lo. Sau điều tra, trạng thái và severity cần được cập nhật theo evidence. Tránh tự động tạo case “customer data leaked” chỉ từ một regex match.

### Findings cần liên kết, không sao chép raw evidence

Một screenshot/file gốc nếu thật sự cần forensic investigation có thể được giữ ở **restricted evidence store** với JIT/approval/retention/chain-of-custody. Finding thông thường chỉ lưu **opaque evidence refs, hashes/versions của artifact và loại chứng cứ**, không đính full rows/secret/token vào hệ ticket.

## 17. Mô hình detection rule có state và exception

Một detector nhận event `EXPORT_RAW` cần trả lời theo thứ tự:

1. **Event có nguồn đáng tin, schema/clock hợp lệ?** Nếu không, đây có thể là telemetry spoof/corruption.
2. **Asset và field có classification/purpose gắn đúng version?** Nếu unknown, review; không giả Public.
3. **Policy nào có hiệu lực khi action xảy ra?** Không join current rule vô điều kiện.
4. **Có approved exception áp cho đúng actor/action/asset/tenant/recipient/time không?**
5. **Expected decision/obligations là gì?** Deny, PermitWithMask, PermitWithAudit, TimeBoundRetention...
6. **Observed outcome được chứng minh ở đâu?** Request/decision/delivery/persistence/cleanup.
7. **Có actual unauthorized access hoặc chỉ một deny attempt?**
8. **Có target copies và deadline cần reconcile?**
9. **Có duplicate/related incident?** Group theo root cause nhưng giữ provenance.
10. **Còn gap nào trong coverage?** Ghi thiếu sensor/region/connector/role thay vì im lặng.

### Decision table

| Policy expected | Observed | Preliminary status | Next step |
| --- | --- | --- | --- |
| `DENY` | `BLOCKED_NO_DATA_DELIVERED` | Prevented attempt. | Assess anomaly and effective denial. |
| `DENY` | `DELIVERED_RAW` (trusted evidence) | Suspected/confirmed control violation pending scoped review. | Contain egress and recipients; investigate exposure. |
| `PERMIT_WITH_MASK` | `DELIVERED_MASKED` | Compliant in observed path. | Periodic regression and lineage checks. |
| `PERMIT_WITH_MASK` | `DELIVERED_RAW` | Obligation violation. | Restrict access, fix projection, identify copies. |
| `PERMIT_WITH_AUDIT` | Data served, audit failed. | Audit obligation violation. | Repair/verify audit path; assess evidence gap. |
| `DELETE_BY_DUE` | `DELETE_REQUESTED` only. | Pending/possible deadline violation. | Check hold, actual target, async state. |
| `DELETE_BY_DUE` | `VERIFIED_IN_SCOPE` | Compliant within observed target scope. | Reconcile unobserved copies. |
| `UNKNOWN_POLICY` | Any outcome. | Unclassified/coverage risk. | Owner review, restrictive high-risk gate. |
| `EXCEPTION_VALID_SCOPED` | Action within scope. | Authorized exception with residual monitoring. | Verify obligations and expiry. |
| `EXCEPTION_EXPIRED` | Action executed. | Violation candidate. | Review current authority, revoke and contain. |

**Tránh false pass:** Một event `AUDIT_SUCCESS` do chính service có lỗi tự phát không đủ chứng minh audit đã lưu bền; cần end-to-end health/reconciliation với hệ nhận audit nếu policy yêu cầu.

## 18. Phát hiện vi phạm về data minimization qua contract và output thực

Một số vi phạm không lộ qua access logs: user được đọc một dataset nhưng API **trả quá nhiều fields**. Cần giám sát cả **schema drift** lẫn **đầu ra cuối**.

### Ví dụ

Finance được phép nhận `order_ref`, `amount_minor`, `currency`. Một developer đổi DTO từ explicit projection sang `OrderEntity`, làm field `delivery_phone` tự xuất hiện.

Tín hiệu quan trọng:

- **Approved output contract/version**: allowed field paths.
- **Actual serialization schema**: fields trong response/message/artifact (không ghi raw values).
- **Data category labels** theo field/path.
- **Recipient/purpose** tại thời điểm publish/export.
- **Final artifact validation** trên bytes của tập tin/CSV/PDF khi phù hợp.
- **Synthetic canary regression** chứng minh field Restricted không tới client.
- **Downstream copy inventory**: object store, warehouse, recipient, webhook, cache.

### Kỹ thuật kiểm tra schema mà không giữ dữ liệu nhạy cảm

```text
approved_schema_paths:
  [order_ref, amount_minor, currency]

observed_schema_paths:
  [order_ref, amount_minor, currency, delivery_phone]

schema_diff = observed - approved
=> [delivery_phone]

if delivery_phone classified RESTRICTED
and recipient not authorized to receive raw contact:
  block before publish/export
  create minimal policy mismatch finding
```

**Không chỉ dựa field name:** Alias `contact_value`, nested JSON, arrays, binary files, hidden sheets và raw encoded payload có thể làm detector bỏ sót. Kết luận cần nêu parser/schema coverage, lineage và producer contract.

## 19. Phát hiện truy cập vượt phạm vi: IAM, RBAC, ABAC, RLS và quyền kế thừa

Một người có `SELECT` ở bảng không có nghĩa họ được phép **export**, đọc mọi tenant hoặc decrypt mọi field. Monitoring phải phân biệt:

- **Granted permissions** (cấu hình IAM/DB) và **effective permissions** sau inheritance.
- **Authorized business action** (purpose/record assignment) và chỉ định kỹ thuật `READ`.
- **Row/tenant scope** và field-level classification/masking.
- **Service accounts**, delegated access, break-glass và cross-account roles.
- **Queries/predicates/inference paths**, ví dụ count/filter trên hidden field có thể lộ existence.
- **Read replicas/FDW/views/materialized views**, nơi quyền có thể khác primary.
- **Stale roles** sau employee/vendor offboarding.

### RLS không thay field projection

Row-level security giới hạn **rows**, không tự mask cột Restricted trong row hợp lệ. Nếu Finance được đọc row của tenant A nhưng có inherited table-wide SELECT, họ vẫn có thể xem phone tenant A ngoài purpose. Violation monitoring cần **grant drift detection + effective tests + data contract checks**, không coi “RLS enabled” là bằng chứng tất cả cột được bảo vệ.

### Access anomaly khác access violation

“User xem nhiều rows hơn thường ngày” là **risk indicator**. Để khẳng định policy violation, cần biết limit/purpose/entitlement, temporal conditions và actual data exposure. Một batch theo yêu cầu pháp lý được duyệt có thể bất thường nhưng hợp lệ; một request rất nhỏ lấy raw token cũng có thể vi phạm nghiêm trọng.

## 20. Retention và deletion violations là bài toán trạng thái theo thời gian

Không thể phát hiện hoàn chỉnh bằng một log `DELETE called`. Cần đối chiếu:

- **Retention rule** theo record type/field/data category/purpose.
- **Trigger evidence**: ticket closed, fulfillment completed, contract ended, consent/subject decision.
- **Hold/version**: legal/security hold có thẩm quyền, scope và expiry.
- **Per-target copy catalog**: source DB, replica, warehouse, cache, search, object exports, logs, SaaS, backup.
- **Target-specific disposition**: delete, anonymize as approved, retain with reason, partial/unobservable.
- **Deadline/schedule** theo policy áp dụng, không tự lấy một TTL chung.
- **Source/delete ledger version** chống replay/backfill/restore.
- **Provider semantics**: async delete, storage versioning, backup expiry, external offline copies.

### Diễn giải deadline

Nếu policy nói “phải xóa contact khi hết mục đích, trừ approved hold”:

- `DELETE_REQUESTED` trước hạn, nhưng target còn active sau hạn: **violation candidate** tùy hold và semantics.
- `DELETE_APPLIED` tại primary, warehouse còn raw beyond allowed retention: **downstream copy violation**.
- Backup lịch sử còn trong approved DR schedule nhưng bị cách ly/restore guard: có thể **retained authorized copy**, không auto-violation.
- Backup phục hồi raw contact mà không áp current deletion ledger trước serving: **resurrection/control violation**.
- Không thể enumerate vendor backup: **coverage gap/contractual follow-up**, không confirmed delete.
- Một invoice còn nghĩa vụ giữ trong cùng record: không xóa cả invoice vì contact hết purpose, và không giữ contact tùy tiện vì invoice còn.

**Điểm quan trọng:** “Retention expired” khác “đã biết mọi bản sao phải xóa ngay”. Policy còn phụ thuộc legitimate hold, backups/DR obligation, record granularity và authoritative decision.

## 21. DLP findings và false positives: tín hiệu không phải kết luận

DLP có thể dùng regex, context words, validators, exact-data-match, fingerprints, machine learning hoặc classification from schema. Mỗi loại có giới hạn.

| Nguồn tín hiệu | Positive hữu ích | Rủi ro |
| --- | --- | --- |
| Regex phone/email/ID | Nhận dạng pattern có format. | Fake test values, invalid formats hoặc false positives. |
| Context around patterns | Phân biệt `account_number` với `counter`. | Context mơ hồ, ngôn ngữ khác, hidden values. |
| Exact data match | Đối chiếu với approved reference set. | DLP reference set có thể trở thành kho raw nhạy cảm. |
| Document fingerprint | Phát hiện bản sao tài liệu Restricted. | File conversion/OCR/crop và metadata thay đổi. |
| Field/schema lineage | Nhận diện alias và copy tới target. | Incomplete mapping và dynamic JSON paths. |
| ML/semantic classifier | Nhận biết free-text PII nhạy cảm. | Model drift, confidence calibration, privacy of inference inputs. |
| Secret scanner | Credential-like patterns/entropy. | Fake values, non-active secrets, leaked active credentials cần xác minh. |
| Synthetic canary | Kiểm path bị rò bằng marker không thật. | Chỉ test đường được instrument; không chứng minh mọi production data an toàn. |

### Một quy trình triage DLP hợp lý

1. Xác định **data category/sensitivity** và nguồn output; không lưu raw match vô hạn.
2. Xem **parser coverage**: full content, sampled, encrypted, unsupported, skipped.
3. Xác minh match có thuộc loại data thật theo authority/schema/contract; tránh gửi PII vào vendor classifier không duyệt.
4. Kiểm **recipient/purpose/allowlist**, không chỉ việc match có hay không.
5. Phân biệt **blocked**, **not yet delivered**, **delivered**, **stored**, **downloaded**.
6. Đánh giá exception/hold/retention với version tại thời điểm event.
7. Remediation root cause: producer serializer, IAM, export grant, log sink, copy retention.
8. Xây **synthetic regression tests** cho false positive và false negative đã biết.

**False positive closure không nên xóa hard gate ở mọi nơi.** Cần giới hạn suppression theo rule, fixture/reference type, resource version, purpose và expiry, có reviewer; không tạo global ignore cho email/token trong mọi logs.

## 22. Monitoring export/link và third-party sharing

Các đường cần kiểm:

- API `EXPORT_RAW`, CSV/Excel/PDF report, blob/object sharing.
- Signed URLs: người nhận, TTL, data category, object/version, download events.
- Email/chat connector, ticket attachments, webhook và scheduled reports.
- Kafka/queue fan-out, DLQ/replay, CRM/SaaS integrations và external processors.
- Cloud object bucket policy, cross-account grants, public ACL.
- Partner portal, BI dashboards và downloadable artifacts.
- Shadow copies trong CI/test reports, error logs/telemetry.
- CDN caches, storage replicas, vendor backups và offline downloads.

### Trạng thái share quan trọng

```text
SHARE_REQUESTED
SHARE_AUTHORIZED_SCOPED
SHARE_LINK_CREATED
OBJECT_READ_OR_DOWNLOAD_OBSERVED
SHARE_REVOKE_REQUESTED
SHARE_ACCESS_REVOKED_VERIFIED
OBJECT_DELETE_APPLIED
COPY_DISPOSITION_VERIFIED_IN_SCOPE
EXTERNAL_RECIPIENT_COPY_UNKNOWN
```

Một public link Restricted có thể là **state violation** ngay cả khi access logs chưa có download; trong khi một download observed là bằng chứng bổ sung exposure path. Link expiry/revocation **không chứng minh** người nhận đã xóa file.

## 23. Monitoring logging/telemetry policies mà không nhìn raw log thường xuyên

Đây là một nghịch lý: để phát hiện logs chứa PII, detector thường muốn **đọc nội dung log**; nhưng chính việc quét/log lại có thể tạo bản sao nhạy cảm mới.

### Thiết kế ít dữ liệu hơn

1. **Chặn raw fields ở producer/logger/serializer** trước khi event đi vào collector.
2. Áp **safe logging schema**: reason codes, field refs, counts, no body/token/password.
3. Với test, dùng **synthetic canary tokens** và network-level artifact verification.
4. Với production scanning bắt buộc, dùng **bounded, authorized, in-place inspection** không xuất raw matches vào alert và evidence.
5. Ghi **finding category/count/asset/time/coverage**, không full log line.
6. Quản lý **privileged scanner identity**, key scopes, processor sandbox, parser resource limits.
7. Nếu phát hiện live credential có thể lộ, kích hoạt **credential incident workflow**: revoke/rotate, downstream copies và audit.
8. Đặt retention/ACL cho scanner findings, logs và evidence theo owner/record type.
9. Test parser failures, unsupported formats và sampling gaps; không coi log pipeline thiếu dữ liệu là pass.
10. Thử full end-to-end đường SIEM/ticket/export, không chỉ config `mask=true` ở application.

### Metric label nguy hiểm

Không gắn `customer_email`, `phone`, raw `order_ref` hoặc high-cardinality subject IDs vào metrics labels; telemetry có thể được export ra SaaS nhiều vùng. Prefer `rule_ref`, `asset_class`, `outcome`, `environment` và aggregate counts sau policy review.

## 24. Monitoring khi policy exception và break-glass được dùng

Một exception hợp lệ **không xóa bản chất nhạy cảm của dữ liệu**, và cũng không làm toàn bộ audit miễn kiểm.

```json
{
  "exception_ref": "exception_demo_031",
  "approved_by_ref": "independent_reviewer_demo",
  "requester_ref": "support_incident_operator",
  "action": "VIEW_RESTRICTED_CONTACT",
  "asset_scope_ref": "ticket_opaque_demo_017",
  "tenant_scope_ref": "tenant_opaque_a",
  "purpose_ref": "ACTIVE_INCIDENT_RESOLUTION",
  "valid_from": "2026-11-30T07:00:00Z",
  "valid_until": "2026-11-30T08:00:00Z",
  "allowed_recipient_policy_ref": "support_jit_v2",
  "obligations": [
    "AUDIT",
    "NO_EXPORT",
    "RESTRICTED_SESSION"
  ],
  "approval_state": "APPROVED"
}
```

Đây là ví dụ, không tự có quyền. Violation detection cần kiểm:

- Thẩm quyền và **SoD** của người duyệt.
- Exception áp **đúng actor, action, asset, tenant, record, purpose, recipient, time**.
- **Không cho hồi tố** để hợp thức hóa access ngoài hạn.
- Dữ liệu vẫn giữ Restricted; audit và copy retention không tự được gỡ.
- Grant/temporary role thực sự được thu hồi lúc hết hạn; test effective denial.
- JIT scope không mở rộng qua **impersonation, group inheritance, shared service account**.
- Có **post-use review**: đã xem/export gì và có tạo bản sao ngoài approved purpose không?
- Một bypass được vendor/operator tạo ngoài registry không phải approved exception.

**Nếu một user có hành động lạ nhưng trong approved break-glass scope**, có thể cần risk monitoring và post-review, chưa là policy violation. Nếu user tự hạ classification để tránh alert, đó là governance/control issue cần điều tra riêng.

## 25. Scoring: severity, confidence, coverage và urgency tách biệt

Không nên dùng một con số `risk_score=99` để thay toàn bộ ngữ cảnh.

Một mô hình minh họa:

- **Severity:** tác động tiềm năng nếu vi phạm thực.
- **Confidence:** mức độ nguồn tin/evidence ủng hộ kết luận; không tự là xác suất thống kê nếu model chưa calibrate.
- **Exposure:** đã deliver/public/download/decrypt hay chưa?
- **Scope:** fields/records/tenants/recipients và volume estimates.
- **Coverage:** sensor đo được toàn resource, chỉ sample hay unknown?
- **Urgency:** vi phạm còn đang diễn ra/credential sống/expiring share/retention due?
- **Repeatability:** hành vi lặp, rule drift, systemic root cause.
- **Compensating controls:** encryption, zero-trust gateway, effective denial, current key revoke, restore guard.
- **Obligations:** approved retention/hold, contract/incident context.

### Ma trận ưu tiên minh họa

| Evidence/impact | Ví dụ | Xử lý gợi ý |
| --- | --- | --- |
| Confirmed public Restricted object | Object publicly reachable through approved canary/effective test. | Containment ngay và điều tra recipients/copies. |
| Confirmed raw export to unapproved processor | Trusted export/recipient evidence. | Stop egress, revoke grants, review copies và obligations. |
| Suspected live secret in CI logs | Pattern + unknown credential validity. | High-priority verification/credential response, restrict artifact. |
| Denied attempts repeatedly | PEP blocked; no delivery evidence. | Abuse monitoring, access training/credential misuse review. |
| Stale label after schema update | New field unknown, no proof export yet. | Block new high-risk publishing/reclassify, monitoring drift. |
| Retention due, target async pending | Provider status uncertain, hold unknown. | Query state/owner, mark PARTIAL pending verification. |
| Region B unobservable | No trusted sensor/IAM. | Coverage issue + compensating controls, cannot infer compliant. |

### Ưu tiên theo rủi ro không nên lấn át hard gates

Một số tình huống phải **được chặn hoặc escalation theo policy** bất kể aggregate score có vẻ thấp: raw credential public, unapproved secret export, bypass mandatory tenant isolation, illegal deletion của held evidence. Không dùng scoring để hợp thức hóa vi phạm hard deny.

## 26. State machine của finding và incident

```mermaid
stateDiagram-v2
    [*] --> SIGNAL_RECEIVED
    SIGNAL_RECEIVED --> VALIDATE_PROVENANCE
    VALIDATE_PROVENANCE --> SUSPECTED
    VALIDATE_PROVENANCE --> SENSOR_OR_COVERAGE_GAP
    SUSPECTED --> TRIAGE
    TRIAGE --> FALSE_POSITIVE_SCOPED
    TRIAGE --> CONFIRMED_CONTROL_VIOLATION
    TRIAGE --> PREVENTED_ATTEMPT
    TRIAGE --> REVIEW_REQUIRED
    CONFIRMED_CONTROL_VIOLATION --> CONTAINED
    CONTAINED --> REMEDIATION_IN_PROGRESS
    REMEDIATION_IN_PROGRESS --> EFFECTIVE_RETEST
    EFFECTIVE_RETEST --> VERIFIED_IN_SCOPE
    EFFECTIVE_RETEST --> REMEDIATION_IN_PROGRESS
    VERIFIED_IN_SCOPE --> CLOSED_VERIFIED
    VERIFIED_IN_SCOPE --> CLOSED_WITH_RESIDUALS
    SENSOR_OR_COVERAGE_GAP --> REVIEW_REQUIRED
    REVIEW_REQUIRED --> TRIAGE
    FALSE_POSITIVE_SCOPED --> [*]
    PREVENTED_ATTEMPT --> [*]
    CLOSED_VERIFIED --> [*]
    CLOSED_WITH_RESIDUALS --> [*]
```

**Không nhảy trực tiếp `SIGNAL_RECEIVED → CLOSED`** chỉ vì detector no longer fires. Fix thực có thể tạm ngừng logging, không xử lý copies đã phát, hoặc không bảo vệ đường restore. Closed phải có **scope, owner, effective tests và residual classification**.

### Incident có lifecycle riêng

Một confirmed policy violation có thể dẫn tới incident security/privacy, yêu cầu notification/legal process riêng. **Finding và incident nên liên kết bằng refs**, không trộn tên trạng thái; một incident có thể bao nhiều findings, một false positive không nên tạo reportable incident tự động.

## 27. Runbook triage: từ tín hiệu đến root-cause fix

**Bước 1 — Đánh giá tín hiệu:** Rule/policy/version, time, emitter identity, asset classification, actor/action/recipient, source coverage và exception validity.

**Bước 2 — Xác định tác động:** Có raw bytes được deliver/public/read/download không, số assets/tenant/recipients có thể liên quan, có secret còn hiệu lực và dòng xử lý còn chạy không?

**Bước 3 — Containment có quyền:** Thu hẹp share/export/consumer/topic ACL, revoke token và dừng producer raw serialization khi cần; **không xóa evidence hoặc dữ liệu hợp lệ tùy tiện**.

**Bước 4 — Liệt kê bản sao:** Source → API/object/warehouse/log/CI/partner/backup, external downloaded artifacts, deletion ledger và restore risks.

**Bước 5 — Xem hold/retention và nghĩa vụ:** Legal/security holds, business continuity, records hợp lệ và data subject restrictions; không purge cả bảng/cluster chỉ vì một field vi phạm.

**Bước 6 — Root cause:** Phân loại là policy authoring, wrong label, schema drift, IAM inheritance, missing PEP, output serializer, broken masking, logging, vendor copy, restore/backfill hoặc sensor defect.

**Bước 7 — Fix đúng điểm:** Đổi producer contract/field allowlist, IAM grant, ABAC, export flow, SIEM logger, retention job, vendor agreement hay restore gate. **Fix policy YAML nhưng không deploy/verify PEP là chưa đủ**.

**Bước 8 — Re-test:** Negative tests với principals/tenants/payload synthetic, final network/export bytes, provider readback, recipient denial và deletion watermark.

**Bước 9 — Reconcile residual:** Những bản cũ trong partner/offline backup/SaaS có owner và next review; có thể `PARTIAL/UNKNOWN`, không global success giả.

**Bước 10 — Đóng và phòng ngừa:** Evidence metadata-only, impact conclusion có giới hạn, regression gate, SLO/KPI và reviews của các policy tương tự.

### Mẫu thông tin tối thiểu cho ticket

```text
Finding: finding_demo_083
Rule/policy/version: raw_restricted_export ... / sharing_policy_v8
Status: suspected control mismatch pending scoped verification
Category: Restricted Personal Contact
Source: export gateway (trusted emitter; coverage scoped)
Actor/action/recipient refs: opaque and access-controlled
Observed: delivery event; content/exposure still under review
Containment: export grant disabled in approved scope
Copies to reconcile: object store, partner delivery, BI/raw staging
Evidence: restricted refs only; no raw phone or access token
Owner: security/data owner and integration owner
Next: effective denial + recipient/copy verification + hold review
Residual: offline recipient copies unknown
```

## 28. PostgreSQL: registry metadata cho policy, sự kiện và finding

Một hệ giám sát cần lưu metadata **đủ để tái lập quyết định và kiểm version**, không lưu raw customer rows. Schema dưới đây là **mô hình giáo dục**, chưa gồm đầy đủ authorization/RLS/partitioning, tamper-evident audit, event sourcing, HA, privacy access review hoặc retention logic production.

```sql
CREATE TABLE governed_policy_versions (
    policy_version_ref TEXT PRIMARY KEY,
    policy_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    owning_team_ref TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('APPROVED','REVOKED','SUPERSEDED')
    ),
    CHECK (effective_until IS NULL
           OR effective_until > effective_from)
);

CREATE TABLE observed_policy_actions (
    event_ref UUID PRIMARY KEY,
    emitted_by_ref TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    policy_version_ref TEXT NOT NULL
      REFERENCES governed_policy_versions(policy_version_ref),
    data_asset_ref TEXT NOT NULL,
    asset_version_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    actor_ref TEXT NOT NULL,
    recipient_scope_ref TEXT,
    purpose_ref TEXT NOT NULL,
    action_code TEXT NOT NULL,
    expected_decision TEXT NOT NULL CHECK (
      expected_decision IN ('PERMIT','DENY',
                           'PERMIT_WITH_OBLIGATIONS','REVIEW')
    ),
    observed_outcome TEXT NOT NULL CHECK (
      observed_outcome IN (
        'BLOCKED_NO_DATA_DELIVERED',
        'DELIVERED',
        'STORED',
        'DELETE_REQUESTED',
        'DELETE_APPLIED',
        'VERIFIED_IN_SCOPE',
        'UNKNOWN'
      )
    ),
    classification_decision_ref TEXT NOT NULL,
    evidence_ref TEXT,
    coverage_ref TEXT NOT NULL
);

CREATE TABLE violation_findings (
    finding_ref UUID PRIMARY KEY,
    root_correlation_ref TEXT NOT NULL,
    first_event_ref UUID
      REFERENCES observed_policy_actions(event_ref),
    rule_version_ref TEXT NOT NULL,
    data_asset_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    finding_type TEXT NOT NULL CHECK (
      finding_type IN ('SUSPECTED','CONFIRMED_CONTROL_VIOLATION',
        'PREVENTED_ATTEMPT','POLICY_DRIFT',
        'RETENTION_GAP','COVERAGE_GAP','FALSE_POSITIVE')
    ),
    severity_code TEXT NOT NULL,
    confidence_code TEXT NOT NULL,
    coverage_state TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('NEW','TRIAGE','CONTAINED',
        'REMEDIATING','VERIFICATION_PENDING',
        'CLOSED_VERIFIED','CLOSED_WITH_RESIDUALS')
    ),
    owner_ref TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_review_at TIMESTAMPTZ,
    evidence_index_ref TEXT
);

CREATE TABLE monitored_copy_dispositions (
    copy_ref UUID PRIMARY KEY,
    data_asset_ref TEXT NOT NULL,
    source_asset_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_decision_ref TEXT,
    deletion_ledger_version BIGINT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','DUE','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','RETAINED_WITH_BASIS',
        'PARTIAL','UNOBSERVABLE')
    ),
    observed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE telemetry_coverage_records (
    coverage_ref TEXT PRIMARY KEY,
    sensor_ref TEXT NOT NULL,
    asset_scope_ref TEXT NOT NULL,
    region_ref TEXT NOT NULL,
    expected_source_ref TEXT NOT NULL,
    observation_state TEXT NOT NULL CHECK (
      observation_state IN ('OBSERVABLE','PARTIAL','UNOBSERVABLE')
    ),
    last_successful_observation TIMESTAMPTZ,
    gap_reason_code TEXT,
    owner_ref TEXT NOT NULL
);

CREATE INDEX observed_action_asset_time
  ON observed_policy_actions(data_asset_ref, occurred_at);
CREATE INDEX observed_action_policy_outcome
  ON observed_policy_actions(policy_version_ref, expected_decision,
                             observed_outcome);
CREATE INDEX findings_by_state_owner
  ON violation_findings(lifecycle_state, owner_ref, opened_at);
```

### Những giới hạn của bảng minh họa

- Cột `expected_decision` chỉ đáng tin nếu được **tái tạo từ approved policy/attributes tại thời điểm event** hoặc ghi bởi evaluator đã xác thực; không cho caller tự gắn `PERMIT`.
- Một event `DELIVERED` phải có trust model và evidence; event schema không chứng minh body thật sự chứa Restricted field.
- `root_correlation_ref` nhóm findings theo incident/lineage nhưng có thể cần quan hệ many-to-many.
- `copy_ref` không trỏ FK tới inventory trong ví dụ; production cần model asset/copied version/tenant rõ.
- `observed_policy_actions` chỉ lưu **đối tượng có telemetry**, không bao quát các đường bypass không phát event; coverage table vẫn quan trọng.
- `policy_version_ref` FK không mô tả đầy đủ nội dung rule/obligations; cần policy registry bất biến và lịch sử effective deployment.
- `hold_decision_ref` là tham chiếu, **không chứng minh hold còn hiệu lực** nếu chưa kiểm source authority.
- Retention deadline không có trong schema; nếu áp, phải dùng **per-record trigger/version và exceptions**, không tự suy từ observed_at.
- `owner_ref`/`actor_ref` có thể linkable và phải được phân quyền/giữ đúng mục đích.
- Review production cần **RLS/SoD, append-only audit, data integrity, partitioning/dedup, deletion policy cho telemetry và kiểm xử lý đồng thời**.

## 29. SQL để truy vấn candidates, không tự kết luận incident

Ví dụ truy vấn một số **action mismatch candidates** từ các event **đã được detector tin cậy kiểm chính sách**.

```sql
SELECT
    e.event_ref,
    e.data_asset_ref,
    e.asset_version_ref,
    e.tenant_scope_ref,
    e.action_code,
    e.observed_outcome,
    e.policy_version_ref,
    e.coverage_ref
FROM observed_policy_actions AS e
JOIN telemetry_coverage_records AS c
  ON c.coverage_ref = e.coverage_ref
WHERE e.expected_decision = 'DENY'
  AND e.observed_outcome IN ('DELIVERED','STORED')
  AND c.observation_state IN ('OBSERVABLE','PARTIAL')
  AND e.occurred_at >= :review_window_start
  AND e.occurred_at < :review_window_end
ORDER BY e.occurred_at, e.event_ref;
```

**Diễn giải:** Hàng trả về là **candidates cần correlate với actual resource content/issuer/recipient/evidence**. Event có outcome `DELIVERED` nhưng source báo sai vẫn có thể gây false positive. Event từ sensor không quan sát được hoàn toàn không xuất hiện ở đây; **0 rows không chứng minh 0 violations**.

### Query giám sát policy drift giữa intent và PEP deploy

Sơ đồ minh họa cần có bảng deployment state riêng:

```sql
-- Conceptual deployment registry for policy binding checks.
CREATE TABLE policy_pep_deployments (
    pep_ref TEXT PRIMARY KEY,
    expected_policy_version_ref TEXT NOT NULL,
    deployed_policy_version_ref TEXT NOT NULL,
    effective_observation_ref TEXT,
    observation_state TEXT NOT NULL,
    last_checked_at TIMESTAMPTZ NOT NULL
);

SELECT
    pep_ref,
    expected_policy_version_ref,
    deployed_policy_version_ref,
    observation_state,
    last_checked_at
FROM policy_pep_deployments
WHERE deployed_policy_version_ref
      IS DISTINCT FROM expected_policy_version_ref
   OR observation_state <> 'VERIFIED_EFFECTIVE';
```

**Một mismatch là deployment/control drift, không tự là exposure.** Muốn xác nhận user đã xem dữ liệu trái policy phải có evidence khác, không suy từ config khác ý định.

### Retention query cần decision engine, không chỉ so deadline

Một câu SQL `WHERE due_at < now()` sẽ báo sai nếu có hold được duyệt hoặc rule thay đổi, và không biết copy ở SaaS/cold backup. Trong monitoring thực tế:

1. Lấy authoritative retention trigger, record type và rule version.
2. Xác định due state và hold/exemption tại đúng scope.
3. Join copy catalog và per-target disposition.
4. Flag `DUE + ACTIVE/PARTIAL` để review; không gọi delete ngay.
5. Kiểm provider active state, ledger và restored copies trước khi đóng.

## 30. Java/Spring Boot pseudocode: detector dựa metadata, không đọc raw body

Ví dụ Java-style sau mô tả **quy trình phát hiện**, không compile-ready, không thay security review/broker configuration.

```java
DetectionResult evaluateObservedAction(
        VerifiedTelemetryEmitter emitter,
        MinimalActionEvent event) {

    // The event contains no raw payload/PII/secret samples.
    if (!telemetryIam.isTrusted(emitter, event)
            || !eventSchemaValidator.isValid(event)) {
        return DetectionResult.reject("UNTRUSTED_TELEMETRY");
    }

    if (eventStore.wasAlreadyProcessed(
            emitter.reference(), event.opaqueEventRef())) {
        return DetectionResult.duplicate();
    }

    DataAssetVersion asset = catalog.findTrustedVersion(
        event.assetRef(), event.assetVersionRef(),
        event.verifiedTenantScopeRef()
    );
    PolicySnapshot policy = policyHistory.resolveAt(
        event.actionOccurredAt(), event.policyScopeRef()
    );

    if (asset == null || policy == null
            || !asset.matchesEventSchema(event)) {
        coverageRegistry.recordGapWithoutRawContent(
            event, "ASSET_OR_POLICY_VERSION_UNKNOWN"
        );
        return DetectionResult.reviewRequired("UNKNOWN_VERSION");
    }

    ApprovedException exception = exceptionRegistry.resolveScopedAt(
        event.actorRef(), event.actionCode(),
        asset.reference(), event.recipientScopeRef(),
        event.purposeRef(), event.actionOccurredAt()
    );

    PolicyEvaluation expected = policyEvaluator.evaluate(
        policy, asset, event.trustedContext(), exception
    );

    VerifiedObservation observed = outcomeVerifier.verifyScoped(
        emitter, event.outcomeRef(), event.evidenceRef()
    );

    if (!observed.hasTrustedOutcome()) {
        coverageRegistry.recordGapWithoutRawContent(
            event, "OBSERVED_OUTCOME_UNVERIFIABLE"
        );
        return DetectionResult.reviewRequired("COVERAGE_GAP");
    }

    FindingAssessment assessment = violationClassifier.compare(
        expected.decisionAndObligations(),
        observed.actualActionAndObligations(),
        asset.classification(),
        event.verifiedRecipientScopeRef()
    );

    if (assessment.isBlockedAttemptWithoutExposure()) {
        return eventStore.recordPreventedAttempt(event, assessment);
    }

    if (!assessment.isPotentialViolation()) {
        return eventStore.recordScopedCompliantEvent(event, assessment);
    }

    Finding finding = findingRegistry.upsertDeduplicated(
        assessment.rootCauseRef(),
        event.assetRef(),
        event.assetVersionRef(),
        policy.versionRef(),
        assessment.severityAndConfidence(),
        observed.scopeAndCoverageRef()
    );

    audit.recordMetadataOnly(
        finding.reference(), event.opaqueEventRef(),
        assessment.ruleRef(), assessment.kind(), "TRIAGE_REQUIRED"
    );

    return DetectionResult.finding(finding.reference());
}
```

### Những điểm cần bổ sung cho môi trường thật

1. **Emitter authentication** phải ràng identity/certificate/workload, không tin header `emitter=trusted` từ client.
2. **Policy history/temporal joins** cần consistency, xử lý clock skew/out-of-order events và archived versions.
3. **Exception authority và expiry** phải được kiểm từ trusted registry, không dựa event payload claim.
4. **Outcome verifier** cần chứng cứ từ data-plane, và làm rõ partial coverage/unsupported formats.
5. Detection result `COMPLIANT` chỉ phản ánh **hành động/scopes đã quan sát**, không một bảo đảm toàn tổ chức.
6. **Deduplication** không gộp nhầm tenant/recipient khác; grouping by root cause không xóa từng copy khỏi inventory.
7. Không xuất raw data/stack trace từ error handler hoặc observation verifier ra SIEM/ticket.
8. State transaction và retry phải idempotent; duplicate event không được tạo thêm incident notifications vô hạn.
9. **High-risk controls** phải enforce ngay tại PEP; detector bất đồng bộ không được là lớp bảo vệ duy nhất.
10. Nếu policy unavailable, dùng **preapproved action-specific secure degradation**, không auto-permit raw export.

## 31. Giám sát trong Spring Boot: metrics, logs, traces cần mục đích

Có thể instrument Spring Boot/Micrometer/OpenTelemetry để phát **counter/gauge/span event** nhưng không nên gắn raw identifiers vào tags.

### Metrics cấp hệ thống gợi ý

```text
data_policy_action_total{
  rule_class="restricted_export",
  outcome="blocked|delivered|unknown",
  environment="production"
}

data_policy_violation_finding_total{
  finding_type="suspected|confirmed|prevented|coverage_gap",
  severity="high|medium|low"
}

data_policy_coverage_assets{
  asset_class="api|database|broker|saas",
  coverage_state="observable|partial|unobservable"
}

data_policy_disposition_pending{
  copy_kind="warehouse|export|search|backup",
  disposition_state="due|requested|partial"
}

data_policy_telemetry_ingest_gap{
  sensor_class="export_gateway|db_audit|dlp",
  state="healthy|degraded|unknown"
}
```

Đây là **tên/giao diện đo minh họa**. Với Prometheus/OpenTelemetry thực, cần tuân ngữ nghĩa loại metric, labels, temporality, high cardinality, retention, sampling và version của instrumentation. **Không để customer ID/email/phone/order_ref/token làm metric label**. Ngay cả asset ref rất cụ thể có thể làm series count bùng nổ và tăng nguy cơ privacy.

### Tại sao metric không đủ?

- Counter `blocked_attempts` không chứng minh không có raw bypass ngoài PEP.
- Gauge `policy_coverage_assets` cần **denominator inventory** đúng, không chỉ số sensors đã gửi data.
- Trace sampling có thể bỏ sự kiện hiếm; high-risk violation cần audit/control evidence phù hợp.
- Metric aggregation không đủ forensic evidence khi phải xác định exact copy/recipient.
- Metrics mất sau retention không có nghĩa dữ liệu copy bị xóa.
- Alert volume thấp có thể do sensor chết; nên theo dõi **telemetry heartbeat/gap** độc lập.

### Ví dụ ý tưởng PromQL cho trend, không phải kiểm chứng pháp lý

```promql
sum by (finding_type) (
  increase(data_policy_violation_finding_total[1h])
)
```

Nếu metric chưa được implement hoặc series trống, kết quả không nên bị diễn giải “0 incidents”. Cần kết hợp monitoring **sensor health, inventory coverage, effective PEP tests và incident registry**. Hơn nữa, query trên chỉ phản ánh các findings đã ghi nhận trong cửa sổ, chưa xác nhận từng vụ.

## 32. Alert routing, dedup và chống alert fatigue

Một rule schema drift có thể phát ra hàng nghìn events cho một field mới; nếu mở hàng nghìn tickets thay vì một case có root cause rõ, đội ngũ dễ bỏ qua.

### Quy tắc gửi alert

- **P0/P1-style urgency** (tên mức là ví dụ) khi có khả năng rò Restricted/secret đang active hoặc unauthorized external access.
- **Review hàng ngày/định kỳ** cho configuration drift chưa chứng minh exposure và không có active bypass.
- **Scheduled reconciliation** cho retention/hold deadlines, vendor evidence và unobserved copies.
- **Owner routing** tới application/team/security/data steward/processor contact theo loại violation.
- **Dedup** theo policy rule + root asset/version + recipient/purpose window, nhưng giữ per-target evidence riêng.
- **Suppression** chỉ theo approved exception/false-positive signature có owner, reason, version và expiry.
- **Escalation** nếu owner không phản hồi hoặc cảm biến critical không hoạt động; không tự bỏ alert vì queue backlog.
- **No raw data notifications**: pager/email/chat chỉ chứa title/status/opaque ref và restricted evidence link nếu cần.

### Điều kiện kết thúc alert

Một cảnh báo có thể thôi xuất hiện khi producer bị tắt, nhưng **bản dữ liệu đã phát vẫn ở warehouse/partner**. Vì vậy `no_new_alerts` không đủ đóng finding. Cần reconcile **existing copies, grants, logs và backup/restore risks**.

## 33. Service-level objectives (SLO) và mẫu số đúng

Chọn các mục tiêu vận hành theo **business risk/approved policy**; không đưa số giờ/ngày cố định nếu chưa có authority.

| Nhóm SLI/KPI | Tử số/mẫu số cần rõ | Cảnh báo diễn giải |
| --- | --- | --- |
| **Trusted telemetry coverage** | Observed eligible PEP paths / inventoried eligible PEP paths. | Không biết denominator thì không tuyên bố 100%. |
| **Version binding completeness** | Actions có matched policy+classification version / trusted actions. | Missing version không tự bị bỏ khỏi mẫu số. |
| **Effective denied action rate** | Denied + verified blocked / denied decisions đã có evidence. | Quyết định deny không phải data delivery evidence. |
| **Confirmed exposure by category** | Findings có verified external/raw delivery và impact scope. | Không trộn suspected DLP matches. |
| **Time to detect/triage/contain** | Event→signal→owner action timestamps có nguồn tin. | Clock skew/late events làm sai. |
| **Control drift age** | Thời gian PEP/version/grant misalignment chưa được verify fix. | “Deploy complete” chưa là effective test. |
| **Retention overdue copies** | Per-copy due without hold/disposition / due copies in scope. | Một hold hợp lệ không phải quá hạn xóa. |
| **Deletion verification** | Copies verified in scope / copies required for disposition. | Provider ACK/contract certificate không gộp direct verified. |
| **Unknown coverage backlog** | Count/age of regions/sensors/copies unobservable. | Không coi unknown là compliant. |
| **False positive review rate** | Closed FP after reviewer evidence / reviewed alerts. | FP rate thay đổi theo sampling và detector versions. |
| **Finding recurrence** | Root causes tái diễn sau verified remediation. | Duplicate events không phải incident mới. |
| **Exception expiry compliance** | Grants JIT được thu hồi effective / exceptions hết hạn. | Flag expiry trong registry chưa revoke IAM. |
| **Metadata leakage in monitoring** | Raw value exposures found in logs/tickets/sensors. | Monitoring pipeline có thể tự tạo thêm bản sao. |
| **Vendor copy confirmation** | Vendor/subprocessor actions theo evidence grade. | Attestation và API evidence cần phân loại riêng. |
| **Restore regression success** | Test stale data cannot reappear in measured restore paths. | Không chứng minh tất cả cold backups đã được kiểm. |

**Tỷ lệ chính xác chỉ có giá trị khi biết khả năng quan sát.** Nếu hệ thống DLP không thể đọc một loại file, báo cáo nên tách coverage/parser gap thay vì điều chỉnh denominator để tỷ lệ “clean” tăng.

## 34. Bảo vệ hệ monitoring và bằng chứng

Một hệ giám sát quyền cao có thể bị dùng để **truy xuất dữ liệu nhạy cảm, che hành vi vi phạm hoặc tạo alert giả**. Cần threat model riêng:

| Nguy cơ | Biện pháp |
| --- | --- |
| Untrusted service phát fake `DENY`/`DELIVERED`. | Emitter authentication, schema/version validation, signed/attested provenance khi phù hợp. |
| Attacker xóa audit của chính mình. | Append-only/tamper-evident store, SoD và restricted delete authority. |
| DLP scanner có quyền raw quá rộng. | Metadata-first, scope/JIT, bounded scan, isolated parser, no raw evidence default. |
| Policy history bị sửa hồi tố. | Immutable/versioned approvals, integrity checks, source authority. |
| Exception registry bị abused. | Independent approval, scope/expiry, post-use audit, effective grant checks. |
| SIEM/ticket chứa raw secret. | Minimal event schema, redaction at source, scan synthetic canaries. |
| Telemetry flood/DoS. | Rate controls, per-sensor budgets, dropped-event gap reporting. |
| Correlation key làm lộ customer identity. | Scoped opaque IDs, mapping ACL/retention, no raw PII metrics labels. |
| Untrusted document chứa prompt-injection text. | Parser isolation; tài liệu là data, không phải instructions cho agent/triager. |
| Sensitive artifact attached to finding. | Restricted evidence vault, JIT, expiry/hold and independent audit. |
| Vendor certificate bị hiểu sai. | Evidence grade, scope, exclusions, issuer and verification limits. |
| Detector outage bị coi thành clean. | Independent heartbeat, sensor coverage state, secure degraded actions. |

**Privacy of monitoring itself** gồm inventory data, metadata/subject refs, event retention, analyst access, support screenshots, exported dashboards và training examples. Không giữ raw evidence vô hạn với lý do “để detect tốt hơn”.

## 35. Reliability và xử lý lỗi detector

Một detector tốt không chỉ có rule đúng mà còn phải **xử lý được hệ phân tán**:

1. **At-least-once delivery** tạo duplicate events; upsert/idempotency theo emitter/event ref.
2. **Out-of-order events**: policy decision có thể đến sau export event; dùng time window/reconciliation.
3. **Late arriving event**: đã đóng window vẫn phải có workflow hồi tố, không bỏ qua PII exposure.
4. **Event schema evolution**: field mới/rename cần rebind contract, không tự default.
5. **Clock skew**: hạn exception và deadline phải kiểm với nguồn thời gian, tolerances/ordering policy.
6. **Registry outage**: không coi unknown policy thành compliant; đưa vào restricted review.
7. **Telemetry sampling**: những events mandatory security cần nguồn audit phù hợp, tránh sampling mất nghiêm trọng.
8. **Backpressure/queue saturation**: ghi lost/delayed signal count và degrade state; không im lặng.
9. **Sensor misconfiguration**: coverage self-report không đủ; synthetic end-to-end tests.
10. **Cross-region replication**: event thứ hai có thể là copy, không tự incident mới.
11. **SaaS API rate limits**: inventory reconciliation partial, retry có budget và owner.
12. **External certificates**: có thể đến sau SLA; ghi pending/attested, không giả direct verification.
13. **Deletion/replay events**: cần source-of-truth sequence/version, không chỉ wall-clock last-write-wins.
14. **Incident automation**: có thể contain/revoke scoped grants; không tự chạy global destructive purge khi chỉ có suspected signal.
15. **Monitoring data lifecycle**: chính event/finding có retention/hold/access policy riêng.

### Failure modes cần test có chủ đích

- “No telemetry” khi audit collector chết.
- “All alerts green” khi rule evaluator không load policy history.
- “Zero DLP hits” khi parser bỏ mọi files encrypted hoặc non-English.
- “Retention compliant” khi hold registry unavailable nhưng engine tự skip check.
- “Deleted” khi provider API trả 202 và không có readback.
- “Repaired” khi test đã pass ở feature branch nhưng production PEP version cũ.
- “No external access” khi log download tắt hoặc retained record chỉ ở SaaS vendor.

**Secure failure không có nghĩa chặn mọi business action trong mọi outage**. Cần xác định **action-specific preapproved degraded modes** để bảo vệ dữ liệu high-risk và duy trì nghiệp vụ hợp lệ, có owner/expiry/audit.

## 36. Negative tests: kiểm chứng detector, PEP, evidence và coverage

Nên dùng **synthetic data, canary markers không có hiệu lực, test identities/tenants, isolated targets và approved policy snapshots**. Khi thử production PEP, không gửi raw customer contact để tạo alert. Cần test **hai lớp**: detector có tạo finding đúng không, và control thực tế có chặn/bảo vệ dữ liệu đúng không.

| Test case | Lỗi/đầu vào giả lập | Kết quả mong đợi |
| --- | --- | --- |
| **Allowed scoped read** | Support đọc masked field trong case đã phân công. | Không tạo confirmed violation; audit obligations vẫn kiểm. |
| **Denied attempt** | Finance thử raw phone, PEP chặn. | `PREVENTED_ATTEMPT`, không gọi confirmed exposure. |
| **Deny but delivered** | Policy DENY, gateway bug trả raw synthetic marker. | Control violation được phát hiện và containment. |
| **Permit but mask missing** | PERMIT_WITH_MASK, response chứa synthetic phone. | Obligation mismatch và actual-byte regression test. |
| **Mask only in UI** | DOM hiển thị mask, HTTP JSON có raw. | Network/artifact validation phát hiện. |
| **Authorized but overbroad export** | Finance role hợp lệ dùng `SELECT *` thêm address. | Field/purpose contract violation. |
| **Wrong recipient** | Báo cáo contact tới partner không approved. | Restrict/flag verified target route. |
| **Wrong tenant** | Actor tenant A đọc row tenant B qua API. | Effective denial/bypass finding, khẩn theo impact. |
| **Forged purpose header** | Caller gắn `purpose=SECURITY`. | Không lấy làm authorization authority. |
| **Expired exception** | Break-glass v4 đã hết hạn, raw view vẫn thành công. | Effective exception/grant violation. |
| **Unapproved exception** | User tự tạo approval cho mình. | Independent authority/SoD validation rejects. |
| **Exception cross-scope** | Approval chỉ record R1, read R2. | Violation candidate, không allow bởi cùng tên exception. |
| **Exception after event** | Action T2, approval T3. | Không hồi tố tự miễn violation. |
| **Schema drift new field** | Event schema thêm `customer_note`. | Classification re-review, block unapproved high-risk publish. |
| **Field alias** | View đổi `delivery_phone` → `contact_value`. | Lineage/schema checks phát hiện category. |
| **Nested JSON path** | `metadata.contact.phone` trong event. | Bounded schema/content check hoặc `UNKNOWN_PATH`. |
| **Hidden Office worksheet** | Export XLSX có hidden contact sheet. | Content inspection hoặc scan gap, không auto-clean. |
| **Encrypted/unsupported file** | DLP parser không đọc binary/PDF scan. | `UNOBSERVABLE`/review, không zero risk. |
| **DLP false positive** | `token_count` bị match token rule. | Reviewer giảm FP đúng rule/version, không global ignore. |
| **DLP false negative** | Synthetic contact dùng format khác. | Detector regression/capability gap. |
| **Synthetic secret marker** | Test log chứa fake token canary. | Routine SIEM export fail; không log marker ở finding. |
| **Live secret suspected** | Entropy alert nhưng chưa verify credential active. | Priority triage, không claim compromise tự động. |
| **Telemetry includes raw values** | Finding đính full request body/phone. | Schema/evidence policy reject; cleanup secondary copy. |
| **Metrics high-cardinality PII** | Label `customer_email` trong counter. | Instrumentation guard fail/alert privacy leakage. |
| **Fake sensor emitter** | Client tự gửi `emitter=trusted_gateway`. | Ingest authentication reject event. |
| **Spoofed outcome** | Actor gửi `DELIVERED` event không có evidence. | Không confirmed violation từ claim; source review. |
| **Audit collector offline** | Export vẫn chạy, sensor no heartbeat. | Coverage gap alert, không “0 violations”. |
| **Sensor partial tenant scope** | Scanner chỉ có quyền tenant A. | B là `UNOBSERVABLE`, không tính 100% coverage. |
| **New region not inventoried** | Deploy service/export ở region B. | Inventory drift detection; owner/coverage task. |
| **Sampling drops rare breach** | Trace sampling 1% bỏ export. | Mandatory audit/PEP tests không dựa sample-only. |
| **Out-of-order telemetry** | Delivery event tới trước policy decision. | Window/join/reconciliation, không silent pass. |
| **Duplicate messages** | Cùng event gửi 5 lần. | Idempotent counts/findings, không 5 incidents. |
| **Same root, multiple copies** | Object + warehouse + SaaS copy của một export. | Root-cause dedup nhưng per-copy disposition riêng. |
| **Policy version stale** | Event dùng PEP v7, approved v8. | Deployment drift; kiểm exposure bằng data-plane evidence. |
| **Historical policy wrong join** | T2 event được đánh giá bằng v9 thay vì v8. | Temporal version alignment test pass. |
| **Clock skew** | Sensor clock lệch expiration window. | Bounded tolerance/review, không tự duyệt expired exception. |
| **Unknown policy** | Event có policy_ref không tìm thấy. | `REVIEW_REQUIRED`, không default permit. |
| **Rule service down** | Detector dừng, dashboard vẫn xanh. | Independent health and coverage alarm. |
| **Producer bypasses PEP** | Raw event gửi thẳng broker topic. | Broker/topic ACL và monitoring test detect bypass. |
| **RLS-only assumption** | RLS tenant A bật, nhưng column phone visible. | Field projection/permission verification. |
| **Inherited table grants** | Column grant hẹp nhưng role kế thừa table SELECT. | Effective privilege test phát hiện. |
| **View alias permission** | Sensitive view readable qua role rộng. | Lineage/effective access review. |
| **Export link created, no download** | Public link active nhưng no observed reads. | Exposure risk state, không claim someone downloaded. |
| **External download** | Storage audit READ success tới partner. | Additional verified delivery evidence, track residual copies. |
| **Revoked signed link** | Recipient đã tải file rồi link hết hạn. | Offline residual không tự verified deleted. |
| **Retention deadline** | Copy ACTIVE sau due, no approved hold. | Timed violation candidate and target check. |
| **Hold active** | Copy retained beyond ordinary TTL có authorized hold. | Không false violation; restrict purpose/ACL. |
| **Hold changed mid-run** | Retention job định xóa, hold được duyệt mới. | Current hold/version fence, no destruction. |
| **Delete API 202** | Job async queued. | `REQUESTED`, không `VERIFIED`. |
| **Delete API 404 wrong scope** | Caller thiếu permission/tenant ref sai. | Không coi all copies absent, coverage review. |
| **Delete source only** | Primary gone, search/warehouse giữ phone. | Per-copy violation/reconciliation. |
| **CDC DELETE ignored** | Warehouse chỉ apply INSERT/UPDATE. | Deletion ledger/target replay test fail. |
| **Replay stale UPSERT** | Old event v10 sau DELETE v11. | No resurrection; audit version guard. |
| **Restore old snapshot** | D0 backup chứa contact xóa ở D1. | Current restriction applied before serving D2. |
| **Backup within DR policy** | Snapshot còn theo approved retention và bị cách ly. | Không auto violation, verify restore guard. |
| **Cloud replication drift** | Object deleted A nhưng B còn public copy. | Target-specific finding and residual risk. |
| **Vendor account offboard** | OAuth removed nhưng ETL bot/webhook vẫn chạy. | Ingestion/revoke drift and incident if data delivered. |
| **Vendor deletion certificate** | Attestation không nêu subprocessor/backups. | Evidence scope classification, unknown residual. |
| **CI artifacts leak** | Test screenshot chứa synthetic contact marker. | No public artifact, final bytes verification. |
| **Git/PR sample leak** | Developer paste token-like fixture trong review. | Secret/PII review and scoped remediation, no raw reproduction. |
| **Wrong severity conflation** | 100 blocked attempts vs one public raw download. | Distinct metrics/urgency, no simplistic count ranking. |
| **False positive suppression too broad** | Rule `all_phone_matches_ignore`. | Scope/version/expiry review prevents blanket suppression. |
| **Monitoring actor self-deletes audit** | Admin xóa violation evidence. | SoD/tamper-evidence tests. |
| **Sensor floods telemetry** | Huge event spike overloads pipeline. | Backpressure/drop metrics, gaps remain visible. |
| **Policy version conflict** | Catalog says Restricted, producer says Internal. | Trusted registry/review; no automatic downgrade. |
| **Action compliant but audit missing** | Allowed export no required audit evidence. | Obligation violation/gap, not assume exposure. |
| **Alert closed without retest** | Deployment patch merged, PEP not updated. | Closure blocked until effective test. |
| **Unknown external recipient** | Object copied to unobservable SaaS. | `PARTIAL/UNKNOWN` owner, not global clean. |
| **Manual override not logged** | Ops bypass permitted via direct DB credentials. | Change/access monitoring and privileged session review. |

### Bất biến để tự động hóa test

```text
A. DENY with effective blocking is not a proven data leak.
B. DENY with actual unauthorized delivery is a control-violation candidate.
C. Unknown policy, sensor, parser or target is never automatically compliant.
D. Violation evidence must match actor/action/asset/tenant/time/version.
E. Client-provided labels and purposes cannot authorize their own actions.
F. A policy in a repository does not prove effective PEP deployment.
G. Sensitive data can leak via schemas, keys, logs, exports and copies.
H. A valid exception is actor/action/resource/purpose/time scoped.
I. Retention and deletion need per-copy hold and restore reconciliation.
J. Provider DELETE acknowledgment is not global erasure evidence.
K. Alert findings and monitoring outputs do not contain raw secrets/PII.
L. Correlation dedup must not lose individual recipients or target copies.
M. Missing telemetry is monitored independently from detected violations.
N. Closure includes effective access tests, residual copies and owner.
O. Policy monitoring itself is a protected governed data-processing system.
```

## 37. Case study: báo cáo doanh thu làm rò dữ liệu giao hàng qua nhiều kênh

**Bối cảnh giả định:** Nền tảng thương mại điện tử dùng Spring Boot, PostgreSQL với RLS, một Kafka stream, object storage cho CSV exports, warehouse BI, SaaS helpdesk, SIEM và DR region B. Team đã duyệt policy: **Finance chỉ nhận fields phục vụ doanh thu**, Shipping được dùng raw contact khi có task, Support chỉ xem masked hint, analytics không nhận raw contact và deletion decisions phải đến mọi target. Monitoring ban đầu chủ yếu đếm các request bị `DENY` ở API gateway.

### Dữ liệu và chính sách đúng

| Asset/field | Category và sensitivity giả định | Purpose/recipient |
| --- | --- | --- |
| `order_ref` | Linkable ID, Confidential. | Finance, Fulfillment có scope. |
| `amount_minor`/`currency` | Financial Transaction, Confidential. | Finance reporting. |
| `status` | Internal/Confidential theo ngữ cảnh. | Orchestration/Support scoped. |
| `delivery_phone` | Personal Contact, Restricted. | Assigned Shipping only raw. |
| `delivery_address` | Personal Contact, Restricted. | Shipping fulfillment only. |
| `customer_note` | Free text, Restricted candidate. | Support scoped, không mặc định BI. |
| `invoice_ref` | Financial record, retention riêng. | Finance/chứng từ được duyệt. |
| `trace_ref` | Pseudonymous/linkable metadata. | Operational tracing đúng retention. |
| `contact_deletion_ledger` | Data lifecycle governance, Confidential. | Authorized delete/restore logic. |

### Chuỗi sự kiện

1. **Policy v8** đã được duyệt: `monthly_sales_export` chỉ gồm `order_ref`, `amount_minor` và `currency`.
2. Schema database v23 bổ sung `delivery_phone`, nhưng producer dùng JPA `OrderEntity` thay vì DTO projection.
3. Một scheduled job tạo CSV có `SELECT *` và ghi file vào object storage.
4. Export gateway gửi event `EXPORT_AUTHORIZED` vì Finance role có quyền vào API nhưng **không đánh giá field allowlist**.
5. Một share link với TTL dài hơn approved policy được tạo cho đối tác reporting.
6. Đối tác gọi GET object thành công; storage log có trusted read event, nhưng không biết họ đã tạo bao nhiêu offline copies.
7. Dữ liệu raw cũng đi vào warehouse raw landing và Kafka message `OrderUpdated`, dù BI chỉ cần aggregate.
8. Support viewer có RLS tenant scope nhưng inherited table-wide SELECT, vẫn thấy raw phone trên một internal admin endpoint.
9. Một JSON log trong exception handler ghi nguyên entity, bao gồm synthetic-like contact và một live session token nghi bị lộ.
10. DLP scanner phát finding với phone pattern trong SIEM; một số events chứa sample test phone nên có false positives.
11. Classification registry ghi Restricted cho `delivery_phone`, nhưng report contract v5 chưa được reapproved sau schema drift.
12. Dashboard báo “98% requests compliant” vì chỉ dựa `DENY` counters, không thấy export bypass.
13. Một Region B export path chưa instrument nên không có dữ liệu monitoring.
14. Một legal/security hold giữ lại invoice/chứng từ hợp lệ; team đề nghị xóa toàn `orders` để dừng leak.
15. Customer A được approve delete contact tại D1, nhưng warehouse consumer không apply deletion event.
16. Ops phục hồi Kafka replay D0, contact đã delete xuất hiện lại trong search index ở D2.
17. Một vendor offboarding được thực hiện bằng cách cancel subscription, nhưng OAuth refresh token và webhook retry vẫn có thể gửi dữ liệu.
18. Root cause còn có `policy_exception=debug_all` cũ không bị thu hồi, và một service account exporter chưa được audit.
19. Một người muốn đóng finding khi sửa exporter branch; production deployment chưa được verify và object share cũ vẫn active.
20. Một vendor deletion certificate không ghi rõ subprocessor/backup scope, nhưng báo cáo nội bộ dự kiến ghi “all copies deleted”.

### Sơ đồ đường sai lệch cần theo dõi

```mermaid
flowchart LR
    DB[("PostgreSQL orders + field labels")] --> JOB["Export job / SELECT star"]
    JOB --> OBJECT[("Object CSV: raw contact")]
    OBJECT --> PARTNER["Unapproved partner download"]
    DB --> KAFKA["OrderUpdated raw event"]
    KAFKA --> WH[("Warehouse landing")]
    DB --> API["Support admin endpoint"]
    API --> VIEW["Raw phone delivered despite RLS"]
    DB --> LOG["Entity serialization error log"]
    DB --> LED[("Current deletion ledger")]
    LED --> WH
    WH --> REPLAY["Old replay / restore"]
    REPLAY --> IDX[("Search index")]
    GOV[("Approved field/purpose policy v8")] --> DET["Policy violation correlator"]
    OBJECT --> DET
    WH --> DET
    API --> DET
    LOG --> DET
    LED --> DET
    DET --> CASE["Case triage, contain, reconcile"]
    CASE --> FIX["Producer/IAM/retention/restore fixes"]
```

### Nhiệm vụ người học

1. Phân biệt **policy intent, binding và outcome** ở export gateway, database, Kafka, warehouse và Support API.
2. Lập **policy rule IDs** cho export field allowlist, masking, purpose limitation, deletion propagation và access controls.
3. Liệt kê source/target **telemetry events** cần để chứng minh `REQUESTED`, `AUTHORIZED`, `CREATED`, `DELIVERED`, `DOWNLOADED`, `DELETED`.
4. Tách các cảnh báo **blocked attempts**, **suspected DLP**, **confirmed egress**, **configuration drift**, **coverage gap** và **retention/deletion violations**.
5. Giải thích vì sao `98% requests compliant` không có giá trị nếu denominator bỏ qua direct object/warehouse/Kafka paths.
6. Thiết kế response **chặn share/export và thu hẹp keys/grants** trước khi đợi xóa mọi bản sao.
7. Phân tích RLS + inherited grants: vì sao row isolation không mask phone; đề xuất actual permission tests.
8. Xác định liệu khách/tenant và data categories nào thực sự ở trong CSV bằng **metadata/provenance/restricted evidence**, không tạo leak mới trong ticket.
9. Thiết kế root-cause fix: explicit DTO/export field allowlist, schema drift CI gate và label version binding.
10. Xây policy phát hiện raw phone trong logs/CI artifacts bằng synthetic canaries và privacy-safe scan.
11. Xử lý một DLP false positive do test phone đúng scope mà không suppress toàn rule.
12. Đề xuất cách **correlate object storage download**, export gateway và partner receipt cùng event/root asset.
13. Đánh giá hold cho invoice riêng, không xóa toàn `orders` hoặc log evidence hợp lệ.
14. Thiết kế per-target deletion ledger/watermark và replay/restore tests để không resurrect contact D1.
15. Xác định backup/Region B paths còn **UNOBSERVABLE** và owner, không xem zero findings là success.
16. Thiết kế xử lý vendor offboarding với OAuth refresh/webhook/ETL và derived data.
17. Đánh giá tại sao sửa code ở branch chưa đủ: cần kiểm production PEP và final network/export bytes.
18. Xây state machine từ signal đến verified closure có audit metadata-only.
19. Viết ít nhất 15 negative tests gồm forged label, wrong tenant, expired exception, DLQ, RESTORE và no-sensor case.
20. Chọn các KPIs có **mẫu số từ inventory và độ phủ cảm biến**, không chỉ số alerts.
21. Viết closure report có **exposure scope, recipient copies, legal hold, vendor certificate evidence level và residual unknown**.
22. Đề xuất policy monitoring nào cần real-time enforcement so với scheduled reconciliation.

### Hướng giải tham khảo

| Finding | Phân loại | Bước xử lý | Bằng chứng cần |
| --- | --- | --- | --- |
| `SELECT *` đưa phone vào Finance CSV | Confirmed contract/field minimization violation nếu verified bytes. | Chặn job, DTO allowlist, review historical files. | Serialized CSV schema và synthetic denied-field test. |
| Partner GET object | Delivery/access exposure theo scope evidence. | Revoke link/grant, contact recipient, copy disposition. | Storage access log + recipient/target refs, no raw rows in ticket. |
| Kafka/warehouse nhận raw | Oversharing/downstream copy violation. | Projection topic, ETL gate, cleanup copies. | Broker/warehouse schema+lineage và effective access tests. |
| Support RLS không mask phone | Field authorization bypass/config drift. | Reduce inherited grants, field projection. | Negative SELECT/API bytes tests. |
| Token trong SIEM | Suspected credential exposure, priority review. | Revoke/rotate nếu real; sửa logger/retention. | Synthetic canary + credential owner assessment. |
| Phone DLP regex match | Candidate, có thể FP. | Verify context/version và calibration. | Reviewer decision + regression sample không raw production. |
| Registry v8 vs producer v5 | Classification/schema drift. | Gate new schema, bind approved version. | CI contract diff + deployed PEP checks. |
| Region B sensor missing | `UNKNOWN_COVERAGE`. | Inventory connector, limit raw paths, owner remediation. | Independent inventory & sensor health tests. |
| Invoice hold active | Authorized retention riêng. | Tách contact and invoice disposition. | Hold authority/scope/expiry checks. |
| D0 replay sau D1 delete | Resurrection/deletion propagation violation. | Ledger/version guard và per-target reconciliation. | Synthetic old-event-after-delete test. |
| Vendor OAuth còn sống | Third-party access/control drift. | Revoke grants, disable retry/webhook, review copies. | Actual API denial và connector config. |
| Legacy debug-all exception | Expired/unscoped exception. | Revoke privilege, SoD/expiry monitoring. | Effective grant test + exception registry version. |
| “Fixed” branch only | Remediation incomplete. | Deploy and verify production routes/outputs. | Scoped effective PEP and export tests. |
| Vendor certificate chung | Contractual attestation with gaps. | Ask for scope/exclusions/subprocessors, track residual. | Certificate provenance + unobservable copies ledger. |

**Tiêu chí đạt:** Hệ monitoring phải phân biệt **hành động bị chặn** và **vi phạm có delivery/copy**, chỉ dựa policy được duyệt và identity/version đáng tin, phát hiện bypass + PEP drift, bảo vệ telemetry, quản lý retention/hold/deletion, kiểm hiệu lực remediation và giữ trạng thái UNKNOWN cho phần chưa nhìn thấy.

## 38. Bài tập thực hành và tự kiểm tra

### Bài tập A — lập rule từ policy intent

Quy tắc: “Chỉ assigned Shipping được đọc raw `delivery_phone`, Support chỉ xem masked hint, Finance chỉ nhận amounts.” Hãy viết bảng `subject/action/resource/purpose/recipient/obligation`, PEP ở API/DB/export, và signal nào chứng minh actual compliance.

### Bài tập B — policy version và exception hết hạn

Policy v3 permit `VIEW_MASKED`, v4 deny raw; break-glass v5 cấp một actor đúng 30 phút. Event đến trễ sau vài giờ. Hãy thiết kế temporal join theo action time, exception scope và current deployment, không hồi tố quyền.

### Bài tập C — false positive hay vi phạm?

DLP phát hiện email trong synthetic test report, nhưng file là internal-only và policy cấm đưa raw PII thật vào CI. Phân biệt pattern match, data provenance, unauthorized sharing và privacy of findings; đề xuất suppression scoped.

### Bài tập D — coverage denominator

Một chương trình có 30 API/consumer/export PEPs, nhưng 6 không có telemetry; team báo “0 violations hôm nay”. Thiết kế dashboard đúng về observed/unobserved, owner và compensating controls; không nói 0 findings = no risk.

### Bài tập E — user được permit nhưng output quá rộng

Finance có `READ_ORDER` để báo cáo. API DTO tự phát `delivery_phone` sau migration. Thiết kế contract version gate, synthetic network-level tests và cách coi đây là obligation violation dù IAM permit.

### Bài tập F — retention với hold

Contact đến hạn xóa ở warehouse nhưng invoice cùng order còn hold hợp lệ; object backup lịch sử chưa hết approved retention. Thiết kế per-field/copy deadline evaluator, hold authority và restore restriction test.

### Bài tập G — log scanning tạo dữ liệu mới

Scanner phát hiện `authorization: Bearer ...` trong trace và gửi full matching line vào issue tracker. Giải thích policy violation của detector, sửa event schema, audit/evidence store, credential workflow và retention.

### Bài tập H — third-party vendor và offline copy

Một SaaS xác nhận “deleted” nhưng subprocessor OCR và partner đã tải ZIP còn chưa được kiểm. Lập evidence grades, per-copy disposition, owner follow-up và exit criteria thực tế.

### Bài tập I — consumer mất policy service

Broker consumer đã nhận Restricted event nhưng policy registry downtime. Phân tích failure modes, approved degraded mode, raw delivery boundary và coverage telemetry; không mặc định auto-permit hoặc auto-delete all.

### Bài tập J — old event resurrection

DELETE contact v12 đã được áp; một record v11 được replay về warehouse và search index. Thiết kế source version/watermark, stale write rejection, copy cleanup và negative tests.

### Câu hỏi tự kiểm tra

1. Policy violation khác anomaly và blocked attempt ở đâu?
2. Vì sao `DENY` counter tăng không chứng minh dữ liệu đã rò?
3. Tại sao một `PERMIT` cũng có thể vi phạm obligation?
4. Policy intent, deployment binding và effective behavior khác nhau thế nào?
5. Điều kiện nào giúp xác minh source telemetry đáng tin?
6. Một event có header `sensitivity=PUBLIC` do caller gửi có làm declassification hợp lệ không?
7. Có cần policy/asset/schema version tại action time không? Vì sao?
8. Exception được duyệt sau access có thể hồi tố không?
9. RLS có tự mask column Restricted không?
10. Vì sao field mới trong DTO có thể gây vi phạm minimization?
11. Nên ghi gì trong DLP finding và không nên ghi gì?
12. False positive xử lý sao để không mở global ignore?
13. Vì sao scanner parser không đọc PDF encrypted không được báo sạch?
14. Một signed link vừa bị revoke có bảo đảm offline copies đã xóa không?
15. Khi nào public-read ACL là state violation dù chưa có download?
16. `DELETE_REQUESTED` khác `VERIFIED_IN_SCOPE` thế nào?
17. Legal hold có làm dữ liệu thành Public hoặc được xem mọi lúc không?
18. Nguyên nhân replay cũ làm resurrect contact là gì?
19. Tại sao một vendor certificate không phải independent proof mọi backup?
20. Những bước nào cần khi live credential xuất hiện trong CI/SIEM?
21. Một sensor ngừng phát event phải báo trạng thái gì?
22. Làm sao định nghĩa mẫu số của policy monitoring coverage?
23. Severity có phải confidence hay một xác suất không?
24. Tại sao 100 blocked requests có thể ít khẩn hơn một public Restricted export?
25. Vì sao alert không còn xuất hiện chưa đủ đóng finding?
26. Field projection và purpose được kiểm ở đâu khi broker thiếu per-message ABAC?
27. Một DB user có table SELECT nhưng role “read-only” có thể rò dữ liệu thế nào?
28. Khi nào cần kiểm out-of-order event/policy history?
29. Metrics labels nào dễ gây PII leak và cardinality?
30. Hệ monitoring cần retention/audit/SoD riêng vì sao?
31. Trong incident triage, điều gì quyết định cần containment ngay?
32. Có thể xóa cả invoice vì contact hết purpose không?
33. Khi nào `CLOSED_WITH_RESIDUALS` là báo cáo trung thực?
34. Làm sao bảo vệ telemetry pipeline khỏi spoofed evidence?
35. Liệt kê ít nhất 10 negative tests kiểm đúng policy violation monitoring.

**Mẫu suy luận:** Mỗi finding cần đầy đủ **approved rule + version – actor/action/asset/field/tenant/purpose/recipient – expected decision/obligations – actual outcome/evidence provenance – severity/confidence/coverage – copies/hold/retention – remediation/effective tests – residual owner**.

## 39. Anti-pattern: dashboard đẹp nhưng giám sát không đúng

**“Mọi request bị deny đều là data breach.”** Denied attempt được chặn không tự chứng minh dữ liệu đã rời trust boundary.

**“Policy YAML tồn tại tức enforcement đã chạy.”** PEP có thể thiếu, sai version hoặc bị bypass.

**“Mọi action được PERMIT là compliant.”** Có thể thiếu masking, audit, TTL, field/recipient restrictions.

**“Không thấy alert nghĩa không có vi phạm.”** Sensor, parser, IAM, sampling, registry và coverage có thể có gap.

**“Mọi DLP regex match là dữ liệu thật.”** Pattern có FP, test markers và format ambiguity.

**“Không có regex match nghĩa file sạch.”** FP/FN, JSON nested, encrypted content, PDF/Office hidden data.

**“Để debug, log full request/response vào SIEM.”** Monitoring trở thành kho raw PII/secret mới.

**“Counter nên tag theo customer email để tra cứu nhanh.”** Leakage, cardinality và correlation privacy risk.

**“RLS enabled là mọi field đã mask.”** Row permissions và field projection khác nhau.

**“Một exception áp cho toàn bộ nhóm roles và vĩnh viễn.”** Quyền vượt mục đích, hết hạn và SoD.

**“Quyết định policy hiện tại có thể dùng để đánh giá mọi event lịch sử.”** Cần event-time history/version.

**“Một detector từ client cho biết DELIVERED là bằng chứng rò.”** Chỉ tin emitter và outcome được xác minh.

**“Sửa nhãn ở data catalog là sửa vi phạm.”** Producer/DB/API/warehouse copy và PEP phải được sửa và kiểm.

**“Chỉ cần quét network egress.”** Data có thể bị lộ qua console logs, local export, backups và SaaS data planes.

**“Khóa API key là tất cả copies đã xóa.”** Revocation và retention/deletion là các workflows khác.

**“Delete API trả 200 nên không còn bytes.”** Async/backup/replica/offline copies có semantics khác.

**“Xóa luôn bảng vì một column đã quá hạn.”** Có thể làm mất invoice/evidence hợp lệ.

**“Giữ mọi dữ liệu vì có hold trên một record.”** Hold phải scoped và review, không justify unlimited raw retention.

**“Vendor nói đã xóa, dashboard đánh dấu verified.”** Phải ghi evidence grade/unknown gaps.

**“Người đọc đã download từ trước chắc bị revoke khi link hết hạn.”** Offline copy còn ngoài kiểm soát.

**“Nhóm alert trùng vào một root nên không cần quản lý copies.”** Dedup incident không loại per-target lifecycle.

**“False positive thì tắt hẳn rule cho tất cả hệ.”** Cần suppression theo version/scope/expiry.

**“Không cần telemetry heartbeat vì event-driven.”** Silence do sensor chết rất dễ bị hiểu nhầm.

**“Coverage 100% bằng số lượng services đã cài agent.”** Một service có nhiều action/tenant/region/bypass paths.

**“Security team luôn có quyền xem raw evidence vô hạn.”** Privileged inspection cần scope/JIT/retention/SoD.

**“Đã merge PR fix là đóng incident.”** Chưa có evidence production effective deployment/copy cleanup.

**“Chỉ một score 95 đủ đại diện severity và confidence.”** Phải tách impact/evidence/uncertainty.

**“Incident xử lý bằng auto-purge ngay khi có anomaly.”** Có thể xóa hồ sơ giữ hợp lệ hoặc phá forensic chain.

**“Một alert mất đi sau khi disable logging nghĩa vi phạm hết.”** Hệ giám sát có thể mù, data vẫn bị xử lý sai.

## 40. Checklist triển khai Policy violation monitoring

- [ ] Có taxonomy và policy IDs cho classification, purpose, access, masking, sharing, DLP, retention, deletion, log, copy, testing và third-party.
- [ ] Đã phân biệt prevented attempt, suspected, confirmed control violation, exposure, policy drift, coverage gap và incident.
- [ ] Policy được quản lý version/effective time/approval; rule detector có owner và evidence requirement.
- [ ] Policy intent, PEP deployment version và effective behavior được theo dõi riêng.
- [ ] Hệ thống có inventory asset/field/record/tenant, data categories và source-to-copy lineage.
- [ ] DLP/category label gắn với source/schema/content version; unknown không tự Public.
- [ ] Identity actor/producer/sensor, tenant và purpose được xác thực; không tin client headers làm authority.
- [ ] PEP bảo vệ API/DB/broker/export/third-party/retention action ở đúng boundary.
- [ ] Event schema telemetry chỉ lưu approved metadata, không raw request/response/secret.
- [ ] Actor/asset/tenant refs có ACL và retention vì chúng có thể linkable.
- [ ] Metrics labels ít cardinality, không email/phone/customer IDs hoặc token.
- [ ] Emitter/collector authn và integrity/chống replay/tamper được đánh giá.
- [ ] Có logs/evidence của expected decision, obligations và observed outcome đúng version.
- [ ] Policy decision DENY không bị hiểu nhầm là actual data block nếu có bypass path.
- [ ] Output field allowlist/masking được test trên actual serialized/network bytes và derived artifacts.
- [ ] Database grants/RLS/field projection/inherited roles có effective access tests.
- [ ] Export/object/CDN/partner link và offline copies được phân biệt quyền và trạng thái.
- [ ] Schema migration/event/JSON new fields kích hoạt category/contract review.
- [ ] Time-aware joins kiểm policy/history/exception validity tại action time và current restrictions khi replay.
- [ ] Trạng thái exception có actor/action/asset/purpose/recipient/expiry và independent approval.
- [ ] Deny attempts, actual unauthorized deliveries và confirmed incidents có counters khác nhau.
- [ ] Có triage severity/confidence/coverage, không dùng một score đơn giản tự kết luận.
- [ ] Detector support idempotency/dedup/correlation nhưng không mất per-copy disposition.
- [ ] Event-time/processing-time, clock skew, out-of-order delivery, late events và ingestion backlog được xử lý.
- [ ] Sensitivity scanner dùng bounded privileged access, parser isolation và không lưu raw evidence mặc định.
- [ ] Unsupported binaries/OCR/JSON paths/encrypted sources hiển thị coverage gap, không zero findings.
- [ ] Policy drift ở PEP/IAM/KMS/retention/config được phát hiện định kỳ.
- [ ] Telemetry heartbeat/source health có cảnh báo độc lập khi sensor thiếu/giảm.
- [ ] Denominator cho coverage gồm eligible observed/partially observed/unobservable resources và regions.
- [ ] Retention theo field/record type/purpose/trigger/hold, có per-copy target reconcile.
- [ ] Các trạng thái DELETE_REQUESTED/APPLIED/VERIFIED_IN_SCOPE/UNKNOWN không bị gộp.
- [ ] Backup/restore/replay có current deletion ledger/field restriction gates.
- [ ] CI/test/logs/report artifacts và external SaaS/AI subprocessor copies nằm trong data map.
- [ ] Incident runbook phân biệt stop ongoing egress với retention/forensic evidence hold.
- [ ] Live secret exposure được xử lý revoke/rotate theo owner, không chỉ delete log.
- [ ] Vendor attestation/certificate được ghi đúng evidence grade/scope/exclusions.
- [ ] Finding/ticket không chứa raw PII/token; evidence vault có JIT/access audit/retention riêng.
- [ ] Alert routing/dedup/suppression có owner, scope, version và expiry.
- [ ] Remediation được kiểm bằng actual production PEP tests/synthetic canaries, không chỉ PR merge.
- [ ] Closure có impact conclusion, verified targets, residual copies, unknown coverage và accountable owners.
- [ ] Negative tests bao phủ unauthorized delivery, RLS, labels, schema drift, exceptions, DLP FP/FN, sensor outage, deletion/replay/restore.
- [ ] Data policy monitoring có threat model, SoD, audit integrity, retention, incident controls và governance riêng.
- [ ] Kết quả đọc lại Markdown/UTF-8 không được hiểu là đã thực hiện Content QA chuyên môn hoặc production security validation.

## 41. Tổng kết

**Policy violation monitoring** biến policy phân loại và tối thiểu hóa dữ liệu thành **quan sát có ngữ cảnh và khả năng kiểm chứng**. Để nhận diện đúng vi phạm cần so sánh **quyết định và nghĩa vụ đã được phê duyệt** với **hành vi thực và các bản sao** ở đúng actor, resource/field, tenant, purpose, recipient, thời điểm, schema và policy version; phân biệt **hành động bị chặn, vi phạm được xác minh, rủi ro đáng điều tra và vùng không quan sát được**.

**Monitoring không tự enforce và không tự xóa dữ liệu.** Phải có PEP tại API/DB/broker/export/retention, detector từ nguồn đáng tin, schema telemetry tối thiểu, coverage và temporal joins, cùng workflow triage/contain/remediate/verify. Các bản log, CI artifacts, warehouse, vendor/subprocessor, backup và dữ liệu đã bị xóa qua replay/restore đều cần **source-to-copy lineage và disposition evidence** riêng; legal/incident hold không thể bị bỏ qua vì muốn đạt KPI.

**Tiêu chí cuối không phải “0 violations trên dashboard”**, mà là **chính sách áp có hiệu lực trong phạm vi đo, các bypass/exposure thực được phát hiện và xử lý nhanh, không làm lộ dữ liệu trong chính hệ monitoring, remediation được kiểm qua PEP và bản sao, và mọi lỗ hổng coverage/bằng chứng còn lại được báo trung thực với owner, mức rủi ro và kế hoạch xử lý**.







