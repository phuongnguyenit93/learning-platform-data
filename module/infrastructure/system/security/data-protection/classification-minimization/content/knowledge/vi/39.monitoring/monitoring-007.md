# Bulk access alert

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Bulk access alert** là cảnh báo về một hoạt động **đọc, truy vấn, liệt kê, tải, trích xuất, sao chép hoặc phục hồi lượng dữ liệu lớn/bất thường** theo actor, mục đích, tenant và phân loại dữ liệu; phân biệt rõ **phát hiện hành vi** với **chứng minh dữ liệu bị rò rỉ**.
- Xác định các đường bulk access qua **API/pagination, SQL/JDBC, query results, `COPY`/`pg_dump`, BI, analytics, CDC/ETL, object downloads, snapshots/restore, support SaaS, AI tools và logs**, thay vì chỉ đặt bộ đếm tại nút “Export”.
- Thiết kế **minimum-safe audit events** ghi identity, action, data product, classification, scope, row/byte counts, thời gian, nguồn/đích và trạng thái mà **không nhân bản raw PII, secrets, URL ký hoặc câu truy vấn chứa literals** trong hệ thống monitoring.
- Lựa chọn tín hiệu **distinct records/subjects, volume, bytes, data sensitivity, denied requests, query breadth, cross-tenant exposure, unusual destination, new privileges và burst/slow accumulation**, đồng thời hiểu các giới hạn quan sát của từng nguồn.
- Tính **sliding/tumbling windows, event time, watermark, deduplication, baseline theo workload, allowlist có thời hạn và mức độ tin cậy của phép đo**; tránh cách đếm gây trùng do retry/pagination hoặc bỏ sót truy vấn nền.
- Xây dựng rules, threshold, risk-based severity và **correlation** có phân biệt actor, workload, tenant, asset, action, purpose và destination; không biến mọi batch job hợp lệ thành incident hoặc bỏ qua một dòng dữ liệu nhạy cảm vì “không đủ lớn”.
- Minh họa **Spring Boot/Java, SQL, YAML, JSON, Mermaid** cho luồng audit, rule evaluation, alert state machine và test synthetic với những giới hạn kỹ thuật được chỉ rõ.
- Thiết kế pipeline cảnh báo **an toàn quyền riêng tư**: policy-aware minimization, bounded metric cardinality, RBAC cho SOC, evidence vault, retention/hold và data-subject/tenant scopes.
- Viết runbook **triage → xác minh phạm vi → containment có kiểm soát → incident response → khắc phục → review rule**, phân biệt **ALERT, SUSPICIOUS, POLICY_VIOLATION, CONFIRMED_READ, CONFIRMED_EXPORT** và bản sao downstream chưa quan sát.
- Xây dựng **risk register, case study đa tenant, ma trận kiểm thử, bài thực hành và checklist triển khai** giúp chứng minh detector hoạt động trong phạm vi đã kiểm thử, đồng thời báo cáo rõ false positives, false negatives và instrumentation gaps.

Bài học thuộc chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Theo mục tiêu module, giám sát phải phục vụ **kiểm kê, phân loại, purpose limitation, tối thiểu hóa thu thập/chia sẻ, masking, retention, deletion và bảo vệ log, bản sao, dữ liệu kiểm thử**. Hệ thống cảnh báo không được trở thành **một kho dữ liệu nhạy cảm thứ hai** chỉ để phát hiện việc truy cập kho thứ nhất.

## 1. Bulk access alert là gì?

**Bulk access alert** là một tín hiệu giám sát cảnh báo rằng **một chủ thể đã thực hiện hoặc cố thực hiện thao tác truy cập dữ liệu có quy mô, tần suất, phạm vi hoặc ngữ cảnh bất thường so với quyền, mục đích và baseline đã được xác minh**.

Ví dụ trong nền tảng đơn hàng đa tenant:

- Nhân viên support thường xem 1–5 đơn cho một ticket nhưng vừa xem 8.000 hồ sơ khách trong 15 phút.
- Workload analytics thường lấy aggregate theo tuần nhưng đột ngột tải raw địa chỉ, phone và email của nhiều tenant.
- Tài khoản dịch vụ mới được cấp quyền `customers:read_all` rồi gọi API hàng nghìn lần với pagination.
- Một operator sao chép backup snapshot ra account/region khác và restore thành database mới.
- Vendor BI có tính năng “view underlying data” và export một bảng vốn chỉ được duyệt hiển thị biểu đồ aggregate.
- Một tiến trình được phép thực hiện batch reconciliation, nhưng gửi bản sao tới destination chưa duyệt.

Ngược lại, **backup định kỳ 10 TB** hoặc **ETL 2 triệu events mỗi đêm** có thể là hành vi hợp lệ trong scope. Detector phải xét **purpose, identity, permission, expected schedule, destination, data sensitivity và approved change**, không chỉ số hàng.

### 1.1. Bulk access không đồng nghĩa bulk export

- **Read/access:** Actor nhìn hoặc nhận dữ liệu qua API, SQL, browser, support console.
- **Query scan:** Engine đọc/scans rows để tính aggregate; actor có thể chỉ nhận vài số.
- **Result transfer:** Rows/bytes được trả về client.
- **Export:** Kết quả được ghi file/dump/download hoặc gửi sang external destination.
- **Replication/backup:** Hệ thống tạo bản sao qua data/control plane.
- **Exfiltration:** Dữ liệu bị đưa ra ngoài ranh giới được phép theo threat model và chứng cứ tương ứng.

Một query quét 10 triệu rows nhưng chỉ trả 1 aggregate **không tương đương** 10 triệu records đã được lộ cho client. Một lần xem duy nhất hồ sơ cực kỳ nhạy cảm **vẫn có thể là vi phạm**, dù không vượt bulk threshold. Vì vậy bulk alert là **một lớp detection**, không thay authorization, DLP, access audit hay incident analysis.

### 1.2. Định nghĩa bulk phải dựa vào hoàn cảnh

Không có ngưỡng phổ quát `1000 rows = incident` cho mọi hệ thống. Có thể cần:
- Threshold tuyệt đối theo data class.
- Baseline theo role/workload.
- Distinct sensitive subjects trong cửa sổ.
- Volume lệch lịch sử hoặc mục đích.
- Cross-tenant/recipient changes.
- Privileged access/backup exceptions.
- Unusual time/location/network.
- Combination nhiều tín hiệu có độ tin cậy khác nhau.

### 1.3. Ví dụ cảnh báo an toàn

```json
{
  "alert_ref": "BULK-TEST-20261130-042",
  "rule_ref": "SUPPORT_DISTINCT_SUBJECT_BURST_V3",
  "actor_ref": "SUPPORT-TEST-17",
  "actor_class": "HUMAN_SUPPORT",
  "data_product_ref": "customer_case_view_v2",
  "data_class_ref": "PERSONAL_CONTACT",
  "tenant_scope_ref": "TENANT-TEST-A",
  "window_ref": "2026-11-30T08:00Z/PT15M",
  "distinct_subject_count": 320,
  "expected_scope_ref": "CASE-TEST-002",
  "decision": "ALERT_REVIEW_REQUIRED",
  "evidence_ref": "EVIDENCE-TEST-102",
  "status": "SYNTHETIC_EXAMPLE"
}
```

Đây là **dữ liệu giả lập**, không phải finding thật. Không đính kèm phone/email, query literal, access token hay raw customer rows vào alert.

## 2. Mục đích của Bulk access alert trong quản trị dữ liệu

### 2.1. Phát hiện khi access vượt mục đích

Một actor có quyền xem contact cho **một support case** chưa hẳn được phép đọc toàn bộ CRM, xuất file phục vụ personal analytics hoặc chuyển nội dung tới AI không được duyệt. Alert có thể báo:
- Số subjects đã đọc vượt scope của ticket.
- Hàng loạt actions ngoài nhiệm vụ.
- Truy cập nhiều data products không liên quan.
- Destination/region/recipient khác đã duyệt.
- Access sau khi case/approval hết hạn.

### 2.2. Bổ sung cho prevention

**Prevention**: RBAC/ABAC, tenant isolation, server-side field allowlist, JIT, scoped tokens, data minimization, denied query/export. **Detection**: audit, volume/anomaly alerts, cross-system correlation. **Response**: triage, revoke/contain, review copies, remediation.

Một rule alert “support đọc quá nhiều” **không sửa được** sự cố nếu service vẫn dùng DB superuser có thể đọc mọi tenant. Để giảm blast radius phải cải thiện quyền nguồn.

### 2.3. Phát hiện dữ liệu bị sử dụng ngoài retention

Một bulk export đối với dữ liệu đáng lẽ đã hết retention hoặc subject đã được xóa là dấu hiệu cần kiểm tra vòng đời. Hệ monitoring phải biết **retention label, hold/exception và data-as-of**, nhưng không trữ raw subject data vô thời hạn để “soát”.

### 2.4. Bảo vệ processor/subprocessor boundaries

Khi bên xử lý dữ liệu hoặc SaaS connector có volume/destination mới, alert là một tín hiệu review **processor access**, contractual purpose và onward transfer. Không mặc định mọi event từ vendor là độc hại; nhiều scheduled batch jobs được phép và có thể rất lớn.

### 2.5. Giảm nguy cơ insider và tài khoản bị chiếm

Một identity hợp lệ vẫn có thể bị lạm dụng. Những thay đổi về số lượng đối tượng truy cập, thời gian, device, role, origin, destination hoặc case scope hỗ trợ phát hiện **insider abuse, stolen token và misconfiguration**. Alert không phải bằng chứng chắc chắn về động cơ.

### 2.6. Bảo vệ logs của chính monitoring

Nếu để SOC nhận một CSV raw contact để điều tra bulk reads, hệ thống đã tạo thêm một bản sao nhạy cảm. **Tối giản telemetry và evidence** là điều kiện thiết kế ban đầu, không phải bài toán dọn dẹp về sau.

## 3. Threat model: kẻ tấn công, lỗi cấu hình và nghiệp vụ hợp lệ

### 3.1. Tác nhân cần xét

| Actor | Hành vi có thể có | Ngữ cảnh cần xác minh |
|---|---|---|
| Human support | Xem nhiều hồ sơ/case | JIT, ticket assignment, shift |
| Data analyst | SQL/JDBC/BI export | Approved data product, scope, output fields |
| App service | Paginate/retry nhiều lần | Service identity, tenant, endpoint, idempotency |
| ETL/CDC worker | Read/backfill millions | Schedule, version, initial snapshot |
| Backup operator | Snapshot/copy/restore | DR purpose, account, region, KMS |
| SaaS processor | Export or cache records | Contract, recipient, subprocessor |
| AI agent/tool | Arbitrary SQL/RAG retrieval | Tool permissions, prompt context, purpose |
| Attacker with token | Enumerate IDs or export | Changed origin, scope, destination |
| Misconfigured application | Infinite retry/page loop | Nonmalicious high volume |
| Security team | Incident evidence collection | Case scope, privileged controls |

### 3.2. Không chỉ là ý định xấu

Bulk activity có thể do:
- Test bị trỏ nhầm production DB.
- Connector chạy backfill sau deploy.
- BI notebook có lỗi `SELECT *`.
- Dữ liệu được phục hồi để điều tra.
- Service retry tạo audit events lặp.
- Team migrations copy tables vào temp staging.
- Support vendor chạy health scan rộng.
- Backup restore cross-region không được ghi trong inventory.

Nhiệm vụ của detector là **nhận diện bất thường và cần hành động**, không tự kết luận actor phạm tội hoặc cố ý.

### 3.3. Attack paths điển hình

```mermaid
flowchart TD
    A[Legitimate/stolen identity] --> B{Access path}
    B --> C[API paginated reads]
    B --> D[JDBC SQL and result streaming]
    B --> E[BI underlying data / downloads]
    B --> F[Cloud snapshot / restore]
    B --> G[CDC backfill / new connector]
    B --> H[Support/AI tool reads]
    C --> I[Client or downstream copy]
    D --> I
    E --> I
    F --> J[Restored DB with broad reader]
    G --> K[Broker / warehouse / DLQ]
    H --> L[Prompt/log/attachment copies]
    M[Policy + data classification] -.-> B
    N[Audit sources and correlation] -.-> I
    N -.-> J
    N -.-> K
    N -.-> L
```

Không phải mọi đường đều quan sát được ở application gateway. Cần **multi-layer instrumentation** và công khai các blind spots.

### 3.4. Tình huống có độ nhạy cao nhưng volume nhỏ

Nếu một privileged actor đọc đúng **một** bảng credentials hoặc một customer record thuộc nhóm hạn chế, nó có thể cần cảnh báo riêng. Không để ngưỡng bulk >1000 che mất **forbidden access**. Tách **policy violation alerts**, **sensitive-object access alerts** và **bulk behavior alerts**.

### 3.5. Threat assumptions cần viết rõ

Ví dụ: attacker có token của service account nhưng không có quyền cloud admin; hoặc có quyền backup snapshot share; hoặc có thể chỉnh metadata tenant trên request. Mỗi giả định dẫn tới signals khác nhau. Nếu attacker có thể disable audit hoặc xóa logs, phải bổ sung **độc lập hóa nguồn audit/tamper evidence**.

## 4. Cần phân biệt measurement, inference và evidence

### 4.1. Rows scanned, rows returned, records viewed khác nhau

| Tín hiệu | Cái có thể suy ra | Không tự chứng minh |
|---|---|---|
| `rows_scanned` | Workload engine đã xem xét dữ liệu | Client nhận từng row |
| `rows_returned` | Kết quả server gửi theo measurement | Người dùng đã xem/nhớ |
| `response_bytes` | Khối lượng response truyền | Số unique subjects |
| `distinct_subjects` | Số subject refs quan sát trong scope | Mọi bản sao downstream |
| `query_count` | Số query theo actor/window | Tổng dữ liệu unique |
| `pages_requested` | Cách pagination được dùng | Pages có thành công hay không |
| `download_started` | Có request download | Transfer hoàn tất |
| `download_completed` | Storage/gateway báo transfer xong | File đã mở/forward |
| `snapshot_created` | Có bản sao ở control plane | Ai đã decrypt/restore |
| `snapshot_shared` | Có cấp quyền/bản copy | Dữ liệu đã bị đọc |
| `kms_decrypt` | Một decrypt operation được thực hiện | Nội dung đã được dùng ngoài policy |
| `CDC snapshot mode` | Có thể thực hiện initial backfill | Volume thực tế đã chuyển |
| `DLP finding` | Scanner phát hiện pattern | Không finding nghĩa không PII |

### 4.2. Alert confidence và source confidence

Một DB audit báo `SELECT` thành công nhưng không ghi row counts; một API gateway ghi HTTP response bytes nhưng không biết PII fields; một BI log có export job ID và file manifest nhưng không thấy client local copies. Đừng trộn chúng thành phép đo exact.

### 4.3. Quy đổi counts có thể sai

Một order có 5 items, 3 event updates. `rows_returned=15` không có nghĩa 15 khách hàng. Một join fan-out có thể tạo 100 rows cùng subject. Để phát hiện **distinct data subjects** cần business key/index được hỗ trợ và kiểm soát cardinality; không đưa raw subject IDs vào metrics public.

### 4.4. Aggregates có thể che một vi phạm

Dashboard KPI quét nhiều rows, nhưng chỉ công bố aggregate đã xét privacy; volume scan lớn hợp lý. Ngược lại query trả 2 rows chứa bank details không hợp lệ dù không phải bulk. Rule nên đánh giá cả **data class và allowed action**.

### 4.5. Tín hiệu absent không phải zero

Nếu query engine không hỗ trợ `rows_returned` hoặc vendor không cung cấp download audit, ghi `UNKNOWN` / `NOT_OBSERVED`, không gán 0 và báo “không có truy cập”. Tách **estimated counts, exact counts và unsupported fields**.

## 5. Data inventory và classification là nguồn tham chiếu của detector

### 5.1. Không có data map thì chỉ còn cảnh báo theo số byte

Một detector biết “actor đọc 500 MB” nhưng không biết đó là file public documentation hay PII contact sẽ phải đặt threshold thô, tạo nhiều false positives và bỏ qua rủi ro thật. Cần data catalog/registry có:
- Asset/data product ref và owner.
- Classification/label (public/internal/confidential/restricted).
- Data categories: personal, credentials, financial, behavioral, logs...
- Tenant/subject boundary.
- Intended purpose/approved consumer.
- Baseline access profiles.
- Destination/processor permission.
- Retention/delete/hold rules.
- Source schema version and lineage.

### 5.2. Data sensitivity không phụ thuộc kích thước file

Một JSON 2 KB chứa API keys có thể nghiêm trọng hơn 2 GB synthetic demo. Điều chỉnh rule theo **classification, exposure potential và permission**, không gắn severity chỉ theo `bytes`.

### 5.3. Label drift và unknown fields

Nếu DB schema thêm `contact_phone` trong query result hoặc BI extract, rule data class có thể phải thay. Detector phải biết **catalog schema version/unknown fields**, fail-safe cho release path và alert configuration drift. Không tự xếp `UNKNOWN` thành `PUBLIC`.

### 5.4. Purpose metadata phải đáng tin

`purposeRef` do client tự ghi không chứng minh caller có legitimate batch. Policy lookup phải đối chiếu **actor/service identity, approved job/case, data product, recipients và effective grant** từ trusted registry.

### 5.5. Cross-tenant signal

Cảnh báo khi:
- Một human role xem dữ liệu nhiều tenants ngoài nhiệm vụ.
- Service account mới query multiple tenant partitions.
- Response cache gửi data của B vào session A.
- An export chứa rows của tenant không thuộc scope.
- Backup restore tạo instance tổng hợp chứa nhiều tenants tại region không duyệt.

**Cross-tenant violation** có thể là high severity ngay cả khi số rows thấp.

### 5.6. Monitoring không tự thực thi access limitation

Catalog được tạo chưa nghĩa app/DB/RLS enforce classification. Cần so **declared policy và effective permissions**; bulk alerts bổ sung, không thay source-side filtering.

## 6. Nguồn tín hiệu: API, database, storage, SaaS và control plane

### 6.1. Inventory coverage

| Nguồn | Tín hiệu hữu ích | Hạn chế |
|---|---|---|
| API gateway | Actor, endpoint, response bytes/count, status | Không biết field sensitivity nếu thiếu schema |
| Application service | Business action, tenant/subject, purpose, data product | Bị bypass bởi direct SQL/backup |
| DB activity audit | Role/query/table/action/time | Không chắc count/data destination |
| DB query statistics | Scanned/returned/latency theo engine | Aggregation and sampling semantics |
| Export job registry | Approved scope, rows, file ref/status | Không biết mọi client copies |
| Object storage logs | Get/Put/Copy/share, object, principal | Có thể thiếu actual human read/use |
| Cloud control plane | Snapshot, restore, copy, IAM/KMS changes | Không quan sát SQL-level data reads |
| BI/warehouse | Query/unload/extract/download | Vendor cache/preview hidden |
| CDC/ETL | Snapshot/backfill/replication volume | Before-image/other consumers |
| Support SaaS | Login-as, case read, export, attachments | Vendor internal admin limits |
| AI/RAG tools | Tool call, input scope, model endpoint | Internal provider logs/weights |
| DLP/endpoint | File/clipboard/network patterns | Encoded/encrypted and offline gaps |
| SIEM/IdP/PAM | Identity, MFA/JIT, privilege elevation | Data bytes/subjects thường không có |
| Network proxy | Egress destination/bytes | TLS payload semantics có thể không thấy |

### 6.2. Tối ưu nguồn gần phát hành dữ liệu

Nếu app được phép tính distinct subjects **trong trusted service** rồi phát tổng số vào audit, không cần SIEM nhận toàn bộ subject IDs. Nơi tạo signal nên ở **boundary đủ ngữ cảnh để đo** và **không tăng độ nhạy ở collector**.

### 6.3. Chống sai lệch do retry

Một API request timeout sau khi DB đã trả results có thể tạo audit retries hoặc duplicate traces. Cần `request_ref`/`operation_ref`/`attempt_ref` và phân biệt **completed vs attempted**. Không đơn giản `COUNT(*)` toàn bộ log events để kết luận volume unique.

### 6.4. Hạn chế của sampling

Nếu gateway/DB chỉ sample 1/100 requests, extrapolation `x100` có uncertainty và có thể bỏ qua bursts nhỏ. Gắn source sampling rate và confidence. Critical compliance/security events nên thiết kế nguồn audit phù hợp, không dựa vào sampled tracing.

### 6.5. Clock synchronization

App nodes, DB server, cloud audit và vendor logs có thể lệch giờ/độ trễ. Timestamp phải có UTC/time source và quy tắc xử lý event time vs ingestion time. Không so `08:00 local` với `08:00 UTC` rồi báo access đêm bất thường.

## 7. Audit event schema: đủ phát hiện, không lộ payload

### 7.1. Event mẫu

```json
{
  "schema_version": 3,
  "event_ref": "EVT-TEST-20261130-0107",
  "occurred_at": "2026-11-30T08:10:17Z",
  "observed_at": "2026-11-30T08:10:18Z",
  "actor_ref": "ACTOR-TEST-021",
  "actor_class": "HUMAN_SUPPORT",
  "effective_role_ref": "support_case_reader",
  "session_or_job_ref": "CASE-TEST-008",
  "tenant_scope_ref": "TENANT-TEST-A",
  "data_product_ref": "support_case_projection_v2",
  "classification_ref": "PERSONAL_CONTACT",
  "action": "READ",
  "purpose_ref": "P-SUPPORT-CASE",
  "operation_ref": "OP-TEST-050",
  "attempt_ref": "ATTEMPT-TEST-01",
  "decision_code": "ALLOW_CASE_SCOPE",
  "outcome": "READ_COMPLETED",
  "rows_returned": 4,
  "bytes_delivered": 3200,
  "distinct_subject_count": 2,
  "destination_ref": "approved_support_portal",
  "policy_version": 7,
  "measurement_quality": "EXACT_AT_APP_BOUNDARY",
  "synthetic_event": true
}
```

**Synthetic example only.** Trong production, `actor_ref`, `tenant_scope_ref` và `session_ref` vẫn là metadata có thể liên kết tới người thật, cần IAM, giới hạn truy cập và retention. Không gán `synthetic_event` do caller tự khai để bỏ giám sát.

### 7.2. Trường nào nên loại khỏi event?

Không gửi vào SIEM/broker chung:
- Raw request/response body.
- Full customer name/email/phone/address.
- Access tokens, cookies, API keys, password.
- SQL literal với bind values/PII.
- Signed download URL.
- Contents of files, screenshots or support notes.
- Raw model prompts/responses nếu không cần.
- Database credentials/connection string.
- Query result sample “cho SOC tiện tra”.

### 7.3. Phân tách decision và outcome

`ALLOW` nghĩa policy cho phép trong scope, không chắc query hoàn tất. `READ_COMPLETED` nghĩa source báo hoàn tất theo measurement, không chứng minh recipient đã thực sự xem. `EXPORT_WRITTEN` không đồng nghĩa `EXTERNAL_DOWNLOAD`. Event schema cần lưu **tín hiệu nào là observed**.

### 7.4. Event correlation keys

Sử dụng:
- `event_ref` để dedup message transport.
- `operation_ref` cho logical action.
- `attempt_ref` cho retry từng lần.
- `session_or_job_ref` cho case/ETL batch.
- `actor_ref` cho effective authenticated principal.
- `data_product_ref` + classification.
- `destination_ref` và policy version.

Đừng đưa raw customer primary keys vào log để “tính distinct” nếu có thể tính trong trusted source rồi chỉ phát aggregate.

### 7.5. Typed metrics và schema version

Trường `rows_returned` có thể không có ở một DB audit. Không dùng giá trị 0 thay cho unknown; thêm `measurement_quality`, `source_type`, optional nullable metrics và schema version, tránh ép sai semantics của một source thành source khác.

### 7.6. Audit integrity

Nếu actor có quyền sửa/xóa audit events, detector có thể bị làm mù. Tách quyền write append-only theo nền tảng, hạn SIEM admin, lưu tamper-evident evidence nếu threat model yêu cầu và theo dõi event pipeline health. **Không suy append-only tuyệt đối** nếu storage vẫn có privileged delete.

## 8. Chọn identity và khóa gom nhóm đúng

### 8.1. Actor thực không phải luôn là user trên UI

Một API request có thể do:
- Human user authenticated.
- Service account thay mặt user.
- Background job theo lịch.
- Support impersonation.
- BI connector with shared credential.
- Automation chạy với cloud role.
- Vendor machine workload.

Nếu chỉ gom theo `service_account=analytics`, nhiều người dùng có thể bị trộn vào một actor; ngược lại actor có nhiều tokens có thể né limit theo token. Cần **actor attribution chain** trong phạm vi bảo mật cho phép.

### 8.2. Attribution model gợi ý

```text
Authenticated workload identity (authoritative)
  -> real initiating human if delegated and verified
  -> application session/job/case
  -> effective roles and grants
  -> processor/vendor registration
  -> tenant and data product scope
  -> requested action and destination
```

Không tin `X-User-Id` do client tự thêm nếu không qua trusted gateway/verification.

### 8.3. Các khóa nhóm thường dùng

- `actor_ref × data_class × time_window`.
- `actor_ref × data_product × tenant × time_window`.
- `service_identity × purpose × destination × time_window`.
- `support_engineer × ticket_scope × distinct_subjects`.
- `processor_ref × export_action × approved_region`.
- `cloud_role × snapshot_copy_destination`.
- `AI_tool_ref × retrieval_scope × requests`.

Không group bằng email/phone thật trong exported metrics.

### 8.4. Multi-identity evasion

Một attacker có thể chia tải qua nhiều keys/users cùng service principal hoặc IP. Correlate theo **verified organization/processor/parent workload/job**, khi phù hợp và có quyền giám sát. Không gộp mọi IP vào actor duy nhất vì NAT/shared proxies.

### 8.5. Privacy của employee monitoring

Bulk access telemetry có thể theo dõi hành vi nhân viên. Phải có purpose hợp lệ, phạm vi giám sát tương xứng, access controls, retention, review/appeal process và tránh suy động cơ từ pattern một chiều. Quyết định kỷ luật/nhân sự không nên tự động dựa vào một bulk anomaly score chưa được xác minh.

### 8.6. Chống identifier collision

Two tenants có cùng user-facing `order_id` không được bị gộp nếu keys tenant-scoped. Dùng trusted compound identifiers hoặc opaque object refs, và không đưa subject keys nguyên văn ra dashboard không cần thiết.

## 9. Giám sát SQL/database: từ SELECT tới result streaming

### 9.1. Không chỉ audit tên query

Một `SELECT COUNT(*) FROM customer` quét nhiều rows nhưng xuất một số. Một `SELECT email,phone FROM customer LIMIT ...` có thể trả raw sensitive data; khác nhau về **result exposure**. Nếu DB audit không biết rows returned, app/driver/BI boundary cần bổ sung metadata.

### 9.2. Các đường truy vấn thường cần review

- Direct SQL editor/JDBC/ODBC.
- PostgreSQL `COPY (SELECT ...) TO STDOUT`.
- Client-side psql `\copy` (kết quả gửi về client).
- `pg_dump`, managed export API.
- Views, stored functions, security-definer procedures.
- FDW/external tables/query federation.
- ETL connector initial snapshot.
- DB read replica, analytical warehouse.
- Privileged snapshot copy/restore ở control plane.

### 9.3. RLS không thay bulk monitor

Row Level Security có thể chặn rows ngoài tenant nhưng vẫn cho actor đọc hàng trăm nghìn rows trong tenant. Đồng thời PostgreSQL owner, superuser, `BYPASSRLS` và view-security contexts có semantics khác nhau cần test theo role/config. Detector phải biết **effective principal và data scope**, không tin `RLS enabled` là bằng chứng không có bulk access ngoài purpose.

### 9.4. Client-side COPY và file export

Cấm server-side file-writing permission không chặn một user có `SELECT` đọc qua API/JDBC/`COPY TO STDOUT`/`\copy`. Đặt enforcement ở **source roles, views/projections, approved export service và destination policies**, monitoring chỉ là defense in depth.

### 9.5. SQL query fingerprint

Có thể dùng normalized query fingerprint/hash để biết loại truy vấn tăng đột biến, **tránh lưu SQL nguyên văn chứa literals/binds/PII**. Fingerprint không thể hiện mọi dữ liệu được đọc; khi query dùng dynamic table/tenant semantics, cần data product/classification mapping.

### 9.6. Database audit performance

Đừng bật full row-by-row logs trên production rồi chuyển toàn bộ sang SIEM. Đánh giá overhead/sampling, chọn audit fields và query-level metadata phù hợp, cân nhắc **read result metrics tại application/export boundary**. Monitoring quá tốn tài nguyên có thể gây availability incident.

## 10. Giám sát API, pagination và response exposure

### 10.1. API một trang nhỏ vẫn tạo bulk access

Một endpoint `GET /customers?pageSize=100` có thể bị gọi 20.000 lần; per-request limit không chặn export tích lũy. Detector nên đo **windowed cumulative pages/unique subjects/bytes** và đối chiếu purpose/role, không chỉ từng response.

### 10.2. Pagination và cache hits

Nếu cache trả response mà không chạm DB, DB query logs có thể im lặng nhưng client vẫn nhận dữ liệu. Audit ở **egress/application response** là quan trọng; nếu cùng data được trả qua cache/retry, không cộng thành unique subjects mới một cách sai.

### 10.3. Streaming responses

Chunked/gRPC/WebSocket/Server-Sent Events có thể gửi nhiều records mà response không có `Content-Length` trước. Cần count ở **stream-completion semantics**, phân biệt bytes sent, bytes acknowledged và partial transfer. Một request `200` khi chưa stream xong không có nghĩa toàn bộ đã chuyển.

### 10.4. Nested payloads

Một API trả 1 JSON object nhưng chứa `orders[10000]` hoặc `customerHistories` nested arrays. `rows_returned=1` sẽ bỏ sót volume. Dùng **data product-specific count fields** tại serialization boundary, không chỉ đếm JSON root objects.

### 10.5. Error và preview pathways

Một error response `403` không chứng minh không leak nếu server đã đưa data vào error message, cache/log/trace; preview API, search suggestions và autocomplete cũng có thể expose records dù không gọi là export. Test both **negative authorization và downstream side effects**.

### 10.6. Retry và idempotency

Nếu client retry cùng page 5 lần, `requests=5` nhưng `distinct_subjects` có thể vẫn 100. Theo dõi **bytes actually transferred** và **unique returned subjects** là hai tín hiệu riêng; dùng `operation_ref` và dedup semantics phù hợp, không ép một giá trị thay cho tất cả.

## 11. Bulk export, file downloads và destination monitoring

### 11.1. Export là một state machine

Một job xuất dữ liệu có các giai đoạn khác nhau:

```text
REQUESTED
  → AUTHORIZATION_CHECKED
  → QUEUED
  → SOURCE_READ_RUNNING
  → FILE_PREPARED_PRIVATE
  → SCHEMA_AND_PRIVACY_RELEASE_VERIFIED
  → DESTINATION_VERIFIED
  → PUBLISHED
  → DOWNLOAD_STARTED / RECIPIENT_ACCESS_GRANTED
  → DOWNLOAD_COMPLETED / PARTIALLY_DELIVERED
  → ACCESS_REVOKED / FILE_EXPIRED
  → OBJECT_CLEANUP_VERIFIED / COPIES_PENDING
```

**Một alert chỉ từ `REQUESTED` chưa chứng minh file đã tồn tại**; alert từ `FILE_PREPARED` chưa chứng minh external user đã tải. Detection/incident response cần state được quan sát thực, tránh phóng đại phạm vi.

### 11.2. File-specific signals

- Export job approved vs actual fields/rows/bytes.
- Data product/classification và schema version.
- Recipient identity và destination account/region.
- Object key/version (opaque ref), number of files/shards.
- At-rest encryption và key grants.
- Signed link issuance/download attempt/completion.
- File TTL/retention/hold state.
- Publication of partial/unverified output.
- Download pattern per actor/recipient/time window.
- Unexpected public ACL hoặc cross-account share.

### 11.3. Distinct files và duplicated files

Một scheduled job có thể tạo 20 Parquet shards nhưng cùng dataset. `file_count=20` không phải 20 separate datasets. Ngược lại một file ZIP có thể chứa hàng trăm MB raw data. Dùng **export job/product/manifest, file bytes và classification** theo semantics của workload.

### 11.4. Download không đồng nghĩa downstream usage

Object store báo `GET 200` có thể quan sát download thành công theo service nhưng không chứng minh file được mở/forward. Signed URL hết hạn không xóa file bên nhận; monitoring nên theo dõi **known copies/retention events** mà không hứa kiểm soát mọi bản sao offline.

### 11.5. Small but forbidden export

Một file 10 KB chứa API keys hoặc một cohort bị suppress có thể là policy violation mặc dù dưới bulk thresholds. Đặt **rule độc lập cho forbidden data class/recipient**, song song bulk anomaly.

### 11.6. Source-side export mediation

Nếu có thể, dùng **approved query templates**, trusted actor/tenant, row/field projection, destination allowlist, integrity/receipt và audit safe metadata. Bulk detector phải nhận biết version của authorized template để so thực tế, nhưng **không tự cấp quyền** cho output chỉ vì volume nằm dưới ngưỡng.

## 12. Cloud snapshot, backup, restore và KMS bulk access

### 12.1. Control plane cũng là data access path

Cloud roles có thể tạo/copy/share/restore một database snapshot rồi query restored DB, vượt qua nhiều app-layer controls. Monitoring cần ghi:
- Create/copy/share snapshot.
- Target account/project/region.
- New restore instance và network exposure.
- New DB admin roles / reader credentials.
- KMS key/grant/decrypt operations.
- Policy/ACL changes.
- Unexpected data residency.
- Backup/export artifact downloads.

### 12.2. Volume không biểu diễn bằng query rows

Một snapshot operation có thể tạo **bản sao toàn database** mà không có app SQL `SELECT`. Có thể alert theo **privilege/action/context**, kể cả khi bytes chưa đo được. Không tạo alert giả “10 triệu rows đã bị đọc” khi chỉ biết snapshot đã được share; classification và potential scope của snapshot có thể rất nghiêm trọng.

### 12.3. Phân biệt legitimate DR và unapproved restore

DR restore theo incident/case có thể rất lớn nhưng hợp lệ. Các dấu hiệu cần review:
- Target region/account không thuộc DR policy.
- Operator không nằm trong approved recovery team.
- Bản sao mới có public access.
- KMS decrypt grant bất thường.
- Restore được thực hiện ngoài approved time/case.
- Môi trường phục hồi bật serving trước khi replay deletion ledger.
- Snapshot được dùng làm data source cho BI/support ngoài purpose.

### 12.4. Không xem KMS decrypt count là số records

Một key decrypt operation có thể giải mã data key cho nhiều objects; số calls không phản ánh row count. Kết hợp **key role/resource mapping, object/instance context, temporal correlation**. Key access là đặc quyền nhạy cảm, nhưng cần evidence rõ trước khi kết luận data exposure.

### 12.5. Backup immutability và deletion

Một alert đối với snapshot có dữ liệu đã xóa cần xem **retention/hold/DR obligations**, hạn quyền restore, deletion/correction ledger reconciliation và downstream copies; không xóa recovery point một cách mù quáng chỉ để “giải quyết bulk alert”.

### 12.6. Cloud audit integrity và availability

Một control-plane log source có thể bị disable hoặc delay. Có alert health cho log delivery; không kết luận “không có snapshot copy” trong thời kỳ mất audit. Phân biệt `NO_EVENTS_OBSERVED` với `LOG_SOURCE_UNAVAILABLE`.

## 13. BI, ETL/CDC, SaaS và AI: bulk access ngoài application API

### 13.1. BI và notebooks

Một dashboard hiển thị weekly aggregate nhưng viewer bật **underlying rows**, export CSV hoặc dùng SQL notebook truy cập connector rộng. Monitoring cần:
- BI dataset/view identity.
- Query editor/custom SQL privilege.
- Download/extract jobs.
- Result rows/bytes.
- Dataset owner/schema.
- Share/public links.
- Local notebook caches nếu có visibility.
- Vendor-side retention/copies.

### 13.2. ETL/CDC initial snapshot

Một connector bình thường chỉ truyền incremental updates, nhưng khi bootstrap/restart có thể thực hiện **full-table snapshot/backfill**. Baseline phân biệt **INITIAL_SNAPSHOT, RECOVERY_REPLAY và INCREMENTAL**; flag unexpected full snapshot, new tables/columns hoặc target destination.

### 13.3. Before-images và DLQ

CDC event `UPDATE`/`DELETE` có thể chứa prior field values, raw contact hoặc secret-laden JSON. Một failed event có thể sống lâu trong dead-letter queue. Monitor message schema/class, volume, destination/consumer access, retry/retention. Đừng đẩy raw CDC records sang SIEM để tính bulk.

### 13.4. SaaS processor bulk access

Một support/marketing/analytics SaaS có thể cache, re-export, replicate hoặc dùng subcontractors. Controller thường chỉ thấy **transfer ở source**; vendor internal access cần supplier-specific audit/assurance. Không điền zero cho những đường chưa có telemetry.

### 13.5. AI tool và RAG

Một AI assistant có tool đọc SQL, search, retrieval hoặc files có thể thực hiện nhiều small queries để lấy rộng dữ liệu; prompt “tóm tắt 1000 khách” không thay access policy. Theo dõi **tool identity, approved case, retrieved document/subject counts, context size, model endpoint, output/export**, nhưng không log raw prompts chứa PII.

### 13.6. Generated content và embeddings

Một AI summary, vector embedding hay model output có thể trở thành data copy/linkable metadata. Monitor **data products/processor paths/retention**; không coi embeddings tự anonymous hoặc “không có row count” là không có disclosure.

### 13.7. Legitimate high-volume AI evaluation

Performance evaluation có thể gửi hàng triệu **synthetic** examples tới approved sandbox. Phân loại source provenance và allowed destination; volume high có thể chỉ là operational anomaly, nhưng phải chặn nếu test đã trỏ vào production PII.

## 14. Cửa sổ thời gian, event time và aggregation

### 14.1. Tumbling windows

Các cửa sổ không chồng nhau, ví dụ 15 phút:
- 08:00–08:15.
- 08:15–08:30.
- 08:30–08:45.

Dễ tính/dễ trình bày nhưng burst từ 08:14–08:16 có thể bị chia làm hai, cả hai dưới threshold.

### 14.2. Sliding windows

Một sliding window 15 phút tính lại mỗi phút giúp bắt burst xuyên ranh giới. Đổi lại nhiều state/compute hơn và cần quản lý duplicate alerts.

### 14.3. Session windows

Nhóm các hành động theo inactivity gap; hữu ích cho một support session hoặc export job không có thời lượng cố định. Không dùng session window để bỏ qua những small periodic reads kéo dài hàng ngày.

### 14.4. Long-horizon accumulation

Attacker có thể đọc 200 subjects mỗi giờ trong 24 giờ để tránh burst threshold. Cần **cửa sổ song song**: 5–15 phút, 1 giờ, 24 giờ hoặc tuần theo profile, kèm policy về thời gian và kết hợp identity.

### 14.5. Event time vs processing time

- `occurred_at`: hệ nguồn ghi hoạt động xảy ra.
- `observed_at`: collector/detector nhận event.
- `processing_time`: engine tính rule.

Nếu logs đến trễ, processing-time alone có thể tạo burst giả hoặc bỏ sót. Dùng **event time + watermark/allowed lateness** khi phù hợp, và ghi partial vs finalized window.

### 14.6. Retry/idempotency và dedup

Một `operation_ref` với nhiều attempts có thể là một logical read hoặc nhiều transfer thành công. Có thể tính riêng:
- `request_attempt_count`.
- `logical_operation_count`.
- `completed_response_count`.
- `sum_bytes_sent`.
- `distinct_subjects_observed`.

Dedupe transport duplicates bằng event ID; không dedupe **successful repeated downloads** nếu chúng thực sự tạo nhiều transfers.

### 14.7. Late data và correction

Một alert có thể phát tại 08:15 khi chỉ thấy 80% events; sau watermark nó đạt threshold hoặc thay attribution. Track `PRELIMINARY` và `FINALIZED`, không âm thầm overwrite evidence dùng cho incident decision.

### 14.8. Window state và subject identifiers

Tính exact distinct subjects có thể cần set IDs trong trusted service/detector. Đây là **bản sao identity metadata có thể nhạy cảm**. Dùng secure state store, privacy review, TTL; khi có thể, tính aggregate tại source hoặc dùng estimate có error bounds, nhưng không gọi estimate là exact.

## 15. Thiết kế ngưỡng: absolute, baseline, purpose và severity

### 15.1. Absolute threshold

Ví dụ rule học tập: support human xem **hơn 100 distinct customer profiles trong 15 phút** → alert review. Con số không phải benchmark/ngưỡng chuẩn; cần điều chỉnh theo real workload và data class.

### 15.2. Ratio to baseline

Một ETL workload bình thường đọc 1 triệu rows vào 02:00; 1,2 triệu có thể không bất thường, nhưng đột nhiên kéo data product “customer_contacts” thay vì “shipping_aggregate” là risk. Kết hợp baseline **theo actor class, service, data product, time-of-day, purpose**.

### 15.3. Risk-sensitive thresholds

| Data class/action | Threshold mindset | Ví dụ |
|---|---|---|
| Public documentation | Volume/cost/abuse oriented | High bandwidth anomaly |
| Internal non-personal KPI | Role/purpose deviation | Unusual export destination |
| Personal contact | Distinct subjects/fields/tenant | Support burst/unauthorized tenant |
| Financial/regulated | Small volume may be serious | New recipient/data product |
| Credentials/secrets | Any unauthorized read important | Permission violation rule |
| Encrypted backups | Control-plane action/rights | New snapshot share/restore |
| Synthetic test fixtures | Environment/egress safety | Test payload sent production |
| Data already deletion-requested | Lifecycle violation | Served after approved erasure |

### 15.4. Min baseline and zero variance

Nếu một new service chưa có lịch sử, `x > baseline*3` với baseline 0 sẽ báo mọi request hoặc không báo gì tùy code. Dùng **new-actor rules, cold-start profile, absolute safety guardrails**, tránh false precision.

### 15.5. Job-bound exceptions

Một approved migration job có thể được cấp approved scope:
- Job ref, owner, purpose.
- Data product/class.
- Actor/workload identity.
- Source/destination/region.
- Time window.
- Expected row/byte envelope.
- Expiry/review and audit.
- Required DLP/retention controls.

Không đưa exception `ignore_all_alerts=true` hoặc allowlist wildcard vĩnh viễn. **Exception cho alert tuning không phải approval thực hiện hành động trái policy**.

### 15.6. Threshold theo tenant

Tenant lớn có legitimate volumes lớn hơn tenant nhỏ. Nếu dùng ngưỡng một số duy nhất, false positives cao ở tenant lớn và thấp ở tenant nhỏ. Cần profile theo size/use case, nhưng **tenant-specific baseline** cũng có thể tiết lộ business secrets; không public raw metrics.

### 15.7. Policy violation không nên bị suppression do baseline

Một service được phép read 100k orders/ngày nhưng không được truy cập `private_notes`. Nếu query chứa private_notes, phải flag violation theo policy, không giải thích “lưu lượng bình thường”.

## 16. Behavioral anomaly detection: thống kê và giới hạn

### 16.1. Baseline theo các chiều hữu ích

- Actor type: human vs machine.
- Role/permissions, processor/vendor.
- Data product/classification.
- Business hour/weekend/holiday context.
- Tenant size/segment.
- Expected workload schedule.
- Request destination.
- Data movement bytes/unique subjects.
- Previous approved batch windows.

### 16.2. Robust statistics

Median/MAD, quantiles hoặc bounded EWMA có thể giảm tác động outliers so với mean, nhưng vẫn cần:
- Đủ history và data quality.
- Seasonality và trends.
- Handling zero/missing values.
- Nonstationary deployments.
- Known approved events.
- Confidence intervals và drift review.

Không mô tả một anomaly score như xác suất chắc chắn actor malicious trừ khi được calibrate/evaluate đúng trên data/domain.

### 16.3. Baseline contamination

Nếu một compromised token đã đọc dữ liệu quá nhiều nhiều tuần, baseline mới có thể coi đó là “bình thường”. Có guardrails độc lập, known-approved jobs và label source. Không tự train model trên mọi alert như clean negatives.

### 16.4. Cold start

New actor không có lịch sử có thể:
- Dùng role/data product reference baseline.
- Áp strict initial guardrails.
- Require JIT/review for sensitive exports.
- Collect evidence trong controlled rollout.
- Tách `BASELINE_UNAVAILABLE` khỏi `NORMAL`.

### 16.5. Seasonality và legitimate batch

KPI month-end, payroll, audit, backup, retention cleanup có spikes dự đoán. Rules nên biết **approved calendar/job profile**, không tắt global alerts trong “tháng cao điểm”.

### 16.6. Statistical score và policy engine khác nhau

Behavioral anomaly là **detection signal**. Quyết định access/enforcement vẫn phải dựa authoritative permissions/purpose/classification. Đừng đưa một black-box anomaly score thành căn cứ duy nhất để khóa một hệ production quan trọng.

### 16.7. Reproducibility

Version mọi model/rule/baseline, ghi training window/feature set, sample coverage và reason codes phù hợp. Khi incident review lại, cần biết vì sao cảnh báo được phát **tại thời điểm đó**, không dùng model mới áp ngược mà không ghi khác biệt.

## 17. Rule precedence, suppression và hành động theo policy

### 17.1. Các nhóm rule không nên lẫn

| Nhóm | Ví dụ | Hành động ưu tiên |
|---|---|---|
| Hard policy deny | Actor đọc tenant khác | Block + audit/incident |
| Sensitive any-access violation | Unapproved read of secrets | Critical review |
| Bulk absolute | 500 distinct sensitive subjects/15m | Alert/case |
| Bulk relative | 8× approved baseline | Anomaly review |
| Destination mismatch | Export to new region | Hold/quarantine |
| Privilege drift | New `read_all`/KMS grant | Access review |
| Legitimate batch deviation | Job exceeds approved expected scope | Review, not silently allow |
| Telemetry health | Missing audit source | Monitoring gap alert |
| Cleanup/retention | Export past TTL | Lifecycle response |

### 17.2. Alert suppression không phải data access approval

Nếu một backup job hợp lệ thường có 2 TB dữ liệu, suppress duplicate notifications cho job ref trong window **không cho phép** snapshot share sang arbitrary account hoặc giảm security audit. Suppression là điều khiển noise, không thay **source permission**.

### 17.3. Tuning rule theo condition cụ thể

```text
Suppress repeat alert notifications for:
  approved_processor_ref + approved_job_ref
  + approved_data_product_ref
  + approved_destination_ref
  + approved_time_window
  + policy_version
But still:
  record decisions/observed volume
  alert on new fields/tenants/regions
  alert if job exceeds approved envelope
  expire exception and review usage
```

### 17.4. Rule priority

Nếu action vừa là approved bulk job **và** truy cập restricted field không cho phép, **vi phạm field phải có ưu tiên**. Tránh logic `if (approvedJob) return NO_ALERT` trước các kiểm tra khác.

### 17.5. Rate limits khác alert thresholds

Rate-limit có thể chặn 429/queue overload nhưng:
- User có thể phân tán request.
- Một lần trả 100k rows vẫn dưới 10 requests/min.
- Legitimate batch cần high throughput.
- Slow accumulation có thể tránh burst.
- Cached responses có thể vẫn disclose.

Enforcement theo purpose/fields/rows và bulk detection cần phối hợp; không thay thế nhau.

### 17.6. Human review và explainability

Một analyst nên biết **rule, data class, actor type, scope, volume, previous baseline, approved job, destination difference và gaps**, không cần raw rows để xác minh sơ bộ.

## 18. YAML: policy-as-code cho Bulk access alerts

### 18.1. Logical policy config

```yaml
# Illustrative logical policy, not vendor-native SIEM configuration.
policy_ref: BULK_ACCESS_POLICY_V3
owner_ref: data_protection_security
status: illustrative_only

data_products:
  - ref: support_case_projection_v2
    classification_ref: PERSONAL_CONTACT
    owner_ref: support_data_owner
    actor_profile_ref: HUMAN_CASE_SUPPORT
    expected_purpose_ref: P-SUPPORT-CASE

  - ref: approved_weekly_kpi_v2
    classification_ref: INTERNAL_AGGREGATE
    owner_ref: logistics_data_owner
    actor_profile_ref: SCHEDULED_ANALYTICS
    expected_purpose_ref: P-OPERATIONS-ANALYTICS

rules:
  - rule_ref: SUPPORT_SUBJECT_BURST_V3
    subject: verified_actor_ref
    source: application_access_audit
    action: READ_COMPLETED
    data_product_ref: support_case_projection_v2
    measurement: distinct_subjects_observed
    window:
      kind: sliding
      duration: PT15M
      evaluation_interval: PT1M
      timestamp: event_time
      allowed_lateness: PT5M
    threshold:
      operator: greater_than
      count: 100
    conditions:
      actor_class: HUMAN_SUPPORT
      must_have_active_case: true
    action:
      classification: REVIEW_REQUIRED
      notify_owner_ref: support_security_queue
      log_raw_subject_ids: false

  - rule_ref: UNAPPROVED_SNAPSHOT_SHARE_V3
    source: cloud_control_plane
    action: SNAPSHOT_SHARED
    condition:
      destination_registry_check: REQUIRED
      approved_deny_override: true
    action_on_mismatch:
      classification: HIGH_RISK_ACCESS_REVIEW
      quarantine_when_authorized: true

  - rule_ref: SENSITIVE_FIELD_EXPORT_V3
    source: export_policy_gateway
    condition:
      forbidden_field_detected: true
    action_on_violation:
      classification: POLICY_VIOLATION
      release_file: false

controls:
  deduplicate_by_event_ref: true
  preserve_separate_attempt_and_completed_counts: true
  missing_source_state: UNVERIFIED
  alert_evidence: METADATA_ONLY
  alert_retention_ref: bounded_security_metadata
  legacy_exception_requires_expiry: true
  never_suppress_hard_denies: true
```

Các giá trị 100/15 phút là **tham số minh họa**, không được coi là chuẩn cho mọi hệ thống. Parser/config validation trong implementation phải định nghĩa chính xác thế nào là `count`, `distinct`, `greater_than`, event-time và missing fields; file YAML không tự tạo detection.

### 18.2. Cần schema cho chính policy

Kiểm tra:
- Rule ref duy nhất và version.
- Data product/classification refs tồn tại.
- Window duration > 0.
- Threshold có unit rõ.
- Không dùng negative time/unknown action.
- Exception scope phải cụ thể, có expiry.
- Notification recipient thuộc registry.
- Không chứa PII/secrets trong config.
- Rule precedence và conflict tests.

### 18.3. Change approval

Một người sửa `count=100` thành `count=1000000` có thể vô hiệu detector mà không thay app code. Cần code review, access controls, policy diff audit, test replay với synthetic events, rollout và rollback.

### 18.4. Đừng log full policy inputs

Event được xử lý có thể chứa actor/tenant refs; debug mode không được dump toàn bộ JSON/SQL/customer IDs vào logs. Ghi `rule_ref, version, decision, count, unit, metadata quality` và bounded references.

## 19. Kiến trúc detection pipeline

### 19.1. Thiết kế lớp nguồn và lớp phân tích

```mermaid
flowchart LR
    A[Spring Boot API and export service] --> E[Safe event normalization]
    B[Database audit/query metadata] --> E
    C[Cloud control plane and object access] --> E
    D[BI / CDC / SaaS / AI tool metadata] --> E
    E --> F[Schema and source quality validation]
    F --> G[Identity/purpose/classification enrichment]
    G --> H[Event-time aggregation + dedup]
    H --> I[Policy + baseline correlation]
    I --> J[Alert state/case registry]
    J --> K[SOC / data owner triage]
    K --> L[Scoped response / access review]
    M[Audit pipeline health] -.-> F
    N[Data catalog and approved jobs] -.-> G
    O[Bounded retention and RBAC] -.-> J
```

### 19.2. Tại nguồn, ghi ít nhất có thể

Application phát **bounded audit events** cho những actions được policy chọn; DB/cloud/platform logs cung cấp metadata khác. Không copy entire SQL result hoặc personal records vào Kafka topic chỉ để detector phân tích.

### 19.3. Normalization không được bịa measurements

Nếu cloud snapshot source không có rows returned, normalized event giữ `rows_returned=null` với `measurement_quality=UNAVAILABLE`. Không biến `object_size_bytes` thành số subject identities hoặc ước đoán exact.

### 19.4. Enrichment data catalog/purpose

Detector có thể tra versioned:
- Classification/purpose.
- Role/processor status.
- Approved batch scope/time.
- Tenant assignment.
- Destination registry.
- Risk severity policy.

Enrichment bị lỗi nên trigger **SOURCE_OR_CONTEXT_UNAVAILABLE** chứ không tự cho sự kiện pass như benign.

### 19.5. State store và cardinality

Group by actor+tenant+product+window có thể tạo nhiều keys. Kiểm soát TTL, max state, backpressure, quota và retry semantics. Tránh một user có thể gửi arbitrary high-cardinality data product refs làm detector sập.

### 19.6. Alert lifecycle

```text
CANDIDATE_DETECTED
 → CONTEXT_ENRICHED
 → PRELIMINARY_ALERT
 → REVIEW_QUEUED
 → TRIAGE_IN_PROGRESS
 → BENIGN_APPROVED / POLICY_DEVIATION / INCIDENT_SUSPECTED
 → CONFIRMED_SCOPE / NEEDS_MORE_EVIDENCE
 → CONTAINED / REMEDIATING
 → CLOSED_WITH_VERIFIED_AND_UNKNOWN_TARGETS

For telemetry failures:
  SOURCE_UNAVAILABLE
  LATE_OR_INCOMPLETE_EVENTS
  RULE_EVALUATION_FAILED
```

Không ép mọi alert thành incident. Mỗi transition cần reason/owner/evidence.

### 19.7. Reliability of pipeline

Monitoring cần biết:
- Ingestion lag.
- Dropped events.
- Schema rejects.
- Duplicate delivery rate.
- Late events.
- Stream processing failures.
- State recovery.
- Alert routing failures.
- On-call notification delivery.
- Audit source disabled/policy changes.

Nếu detector im lặng vì queue nghẽn thì báo “không có bulk access” là sai.

## 20. Spring Boot: audit metadata mà không log raw dữ liệu

Các ví dụ **gần Java/Spring Boot** dưới đây diễn giải API và trách nhiệm, **chưa phải mã production hoàn chỉnh**. Cần triển khai authenticated principal, field/purpose policy, atomic business operation semantics, error handling, publisher resilience, serialization controls và test integration.

### 20.1. Audit event tối thiểu

```java
import java.time.Instant;

public record AccessAuditEvent(
    String eventRef,
    Instant occurredAt,
    String actorRef,
    String actorClass,
    String tenantScopeRef,
    String dataProductRef,
    String classificationRef,
    String purposeRef,
    String action,
    String operationRef,
    String decisionCode,
    String outcome,
    Long rowsReturned,
    Long bytesDelivered,
    Long distinctSubjectsCount,
    String policyVersion,
    String measurementQuality
) {}
```

Refs vẫn có thể nhạy cảm khi liên kết, nên không tự log `AccessAuditEvent.toString()` ra toàn bộ shared logs. Data pipeline cần allowlist fields và retention.

### 20.2. Business service ghi event khi có result

```java
public CustomerPageView readCasePage(
    TrustedActor actor,
    CaseScope scope,
    PageRequest page
) {
    AuthorizationDecision decision =
        policy.authorize(actor, scope, "READ_CASE_PAGE");

    if (!decision.allowed()) {
        safeAudit.recordDenied(
            actor.ref(),
            scope.caseRef(),
            decision.code(),
            decision.policyVersion());
        throw new AccessDeniedException("ACCESS_POLICY_DENIED");
    }

    // Repository already enforces approved tenant/subject scope.
    CustomerPageView result =
        scopedRepository.findApprovedCasePage(scope, page);

    // Measured at trusted service/serialization boundary:
    // do not log the page body or raw subject list.
    safeAudit.recordCompletedRead(
        actor.ref(),
        scope.tenantScopeRef(),
        "support_case_projection_v2",
        result.safeItemCount(),
        result.safeByteEstimate(),
        decision.policyVersion());

    return result;
}
```

`CustomerPageView.safeByteEstimate()` là **ước tính** nếu chưa đo actual serialized output; khi stream/client abort, `READ_COMPLETED` và `bytesDelivered` cần đúng semantics. Đừng báo một phép ước tính là exact bytes delivered.

### 20.3. Không gửi audit trong cùng body response

Audit publisher nên dùng outbox/queue/bounded retry hoặc cơ chế reliability phù hợp; tuyệt đối không đưa raw response vào event để “reprocess later”. Với high-risk actions, phải định nghĩa khi audit sink unavailable: fail-closed, buffer safely, hoặc incident policy riêng — không tự cho qua im lặng.

### 20.4. Pseudocode source-enforced threshold

```java
public BulkAccessDecision evaluate(
    TrustedActor actor,
    DataProduct product,
    RollingWindowMetrics observed,
    ApprovedAccessProfile approved
) {
    if (!approved.canRead(product, actor)) {
        return BulkAccessDecision.hardDeny("ACCESS_NOT_APPROVED");
    }
    if (observed.hasUnknownSensitiveFields()) {
        return BulkAccessDecision.review("UNKNOWN_DATA_CLASS");
    }
    if (observed.crossesTenantBoundary()) {
        return BulkAccessDecision.hardDeny("TENANT_SCOPE");
    }
    if (observed.exceedsApprovedVolumeEnvelope()) {
        return BulkAccessDecision.review("VOLUME_DEVIATION");
    }
    return BulkAccessDecision.allowWithinScope();
}
```

Đây là **policy pseudocode**; detection thường diễn ra sau read, không thể magically chặn dữ liệu đã gửi. Nếu có pre-query/pagination quota enforcement thì phải thiết kế **atomic counting, concurrency, retries, timeout và race** riêng. Không nhầm `BulkAccessDecision` với proof of exfil.

### 20.5. Capturing actual counts

Nếu repository trả aggregate, count đối tượng đọc ở source có thể khác số rows trả về. Nếu API stream files, cần wrapper/counter ở gateway/transport với “attempted”, “completed” và partial. Không dựa vào `Content-Length` hay `getTotalElements()` của pageable response để coi đó là dữ liệu đã truyền.

### 20.6. Không gắn subject IDs vào metric labels

Ví dụ tệ:

```text
bulk_reads_total{customer_email="example@real-domain",actor="..."} 1
```

Ví dụ tốt hơn về shape:

```text
bulk_reads_total{actor_class="support",data_class="personal",outcome="allowed"} 1
bulk_access_alerts_total{rule_class="volume",severity="review"} 1
```

Metric labels nên **bounded-cardinality**. Subject/actor refs nếu cần correlation phải nằm trong **restricted audit store**, không trong public/open metrics dimensions.

## 21. SQL phát hiện volume: đếm đúng thứ đang đo

### 21.1. Bảng audit metadata minh họa

```sql
-- Conceptual PostgreSQL schema for a controlled audit store.
-- Not production DDL; verify types, partitions, IAM and retention.
CREATE TABLE access_audit_meta (
    event_ref text PRIMARY KEY,
    occurred_at timestamptz NOT NULL,
    observed_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    actor_class text NOT NULL,
    tenant_scope_ref text NOT NULL,
    data_product_ref text NOT NULL,
    classification_ref text NOT NULL,
    purpose_ref text,
    action text NOT NULL,
    operation_ref text,
    attempt_ref text,
    outcome text NOT NULL,
    rows_returned bigint,
    bytes_delivered bigint,
    measurement_quality text NOT NULL,
    policy_version text NOT NULL
);

CREATE INDEX idx_bulk_audit_actor_time
  ON access_audit_meta(actor_ref, occurred_at);

CREATE INDEX idx_bulk_audit_product_time
  ON access_audit_meta(data_product_ref, occurred_at);
```

Bảng cố ý **không có raw subject ID, customer email, request body hoặc SQL literals**. Quyền ghi/đọc/bảo trì và TTL phải tách với business data. `event_ref` giúp chống duplicate ingestion nếu nguồn đảm bảo stable event ID.

### 21.2. Query minh họa cho cửa sổ 15 phút

```sql
-- Query over normalized audit metadata.
-- :window_start and :window_end must be bounded timestamps.
-- Sums rows returned across successful responses; this is NOT
-- an exact count of distinct subjects across all responses.
SELECT
    actor_ref,
    data_product_ref,
    classification_ref,
    COUNT(*) AS completed_response_events,
    COALESCE(SUM(rows_returned), 0) AS returned_rows_sum,
    COALESCE(SUM(bytes_delivered), 0) AS delivered_bytes_sum
FROM access_audit_meta
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND outcome = 'READ_COMPLETED'
  AND rows_returned IS NOT NULL
  AND measurement_quality IN (
      'EXACT_AT_APP_BOUNDARY',
      'ESTIMATED_AT_APP_BOUNDARY'
  )
GROUP BY
    actor_ref,
    data_product_ref,
    classification_ref
HAVING COALESCE(SUM(rows_returned), 0) > :illustrative_threshold;
```

Câu truy vấn **trộn exact và estimated** nếu cho cả hai giá trị `measurement_quality`; muốn alert exact phải tách nhóm/không dùng estimated. Chúng ta đếm **rows được báo theo response**, không phải unique customers, và chỉ tính các event có `READ_COMPLETED`. Nếu nguồn không ghi event khi file stream trả partial, cần cơ chế riêng.

### 21.3. Không biến null thành 0 cho detection coverage

`COALESCE(SUM(rows_returned),0)` trong kết quả aggregate có thể gây hiểu sai nếu **tất cả records đều missing metric**. Trước khi đánh giá rule, kiểm tra coverage:

```sql
SELECT
    data_product_ref,
    COUNT(*) AS events_total,
    COUNT(rows_returned) AS events_with_count,
    COUNT(*) FILTER (
        WHERE rows_returned IS NULL
    ) AS events_without_count
FROM access_audit_meta
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY data_product_ref;
```

Nếu metric thiếu nhiều, đánh dấu detection confidence thấp và alert telemetry gap. Đừng biến `events_without_count > 0` thành “không có truy cập”.

### 21.4. Distinct subject counts không thể cộng giản đơn

Giả sử:
- Request 1 đọc subjects A, B, C.
- Request 2 đọc subjects B, C, D.
- Mỗi request báo `distinct_subject_count=3`.
- Tổng 6 là **subject-observations**, còn **unique across window = 4**.

Nếu detector chỉ nhận aggregated counts thì không thể biết chính xác overlap, trừ khi nguồn/secure accumulator có cơ chế thích hợp. Có thể:
- Tính window-level distinct trong trusted service/state store.
- Dùng privacy-safe ephemeral opaque join keys trong restricted detector.
- Dùng approximate unique algorithms có error bounds nếu policy chấp nhận.
- Báo `sum_per_request_distinct` rõ là **upper bound** trong giả định mỗi request tính distinct chính xác và cùng population key semantics.

Không gọi tổng `SUM(distinct_subject_count)` là exact unique subjects.

### 21.5. Query performance và SIEM cost

Audit table quá lớn phải có partition/retention/indexing phù hợp; không query full history mỗi phút. Có thể dùng streaming pre-aggregates/rollups nhưng không làm mất evidence về source quality/version. **Không biến raw PII storage thành “solution” để tối ưu distinct counts**.

### 21.6. Denied vs allowed

Một attacker có thể gửi 10.000 requests bị deny. Volume denied là **scan/authorization probing signal**, không phải 10.000 records đã lộ. Thống kê riêng `DENIED`, `READ_COMPLETED`, `EXPORT_COMPLETED`; không cộng chúng thành “records leaked”.

## 22. Streaming detector và stateful correlation

### 22.1. Pipeline logic

```text
For each event:
  1. Validate event schema, signature/provenance and source.
  2. Reject/quarantine malformed/untrusted payloads.
  3. Record ingestion lag and source coverage.
  4. Deduplicate transport copies by stable event_ref.
  5. Resolve approved actor/purpose/data product/tenant context.
  6. Preserve action and outcome semantics.
  7. Update window state by event_time.
  8. Evaluate hard policy violations independently.
  9. Evaluate rate/volume anomalies per window and job envelope.
 10. Correlate new grants, exports, destination and copies.
 11. Issue idempotent alert with safe evidence.
 12. Expire window state and handle allowed late events.
```

Pseudocode mô tả workflow, không tương đương một Flink/Kafka Streams/SQL implementation sẵn chạy.

### 22.2. State key

```text
state_key = (
  trusted_actor_ref,
  data_product_ref,
  tenant_scope_ref,
  action_class,
  window_start,
  rule_version
)
```

Nếu số actor×tenant×product quá lớn, state có thể nổ. Dùng bounded state, TTL, quotas, partitioning và backpressure; không loại bỏ high-risk keys chỉ vì tốn memory mà không có risk treatment.

### 22.3. Distinct counting và privacy

Sử dụng high-trust state để đếm opaque subject refs có thể vẫn là personal data processing. Nếu áp approximate sketches (HyperLogLog hoặc tương đương), cần đánh giá **precision, union behavior, false-positive threshold around boundaries** và bảo vệ persisted sketches (chúng vẫn có thể tiết lộ membership trong một số threat models). Không tuyên sketch tự anonymous.

### 22.4. Exactly-once không nên được nói quá

Message brokers và sink có thể có at-least-once deliveries, retries và duplicate notifications. Dùng idempotent event IDs, transaction semantics khi hỗ trợ và **alert dedup keys**; test after restart/replay. Không tự hứa “exactly once” nếu topology/runtime chưa chứng minh.

### 22.5. Late events/revisions

Khi 10 sự kiện đến muộn làm threshold đổi từ 95→105:
- Có thể tạo alert mới nếu chưa từng vượt.
- Có thể update existing alert với version/correction.
- Không xóa âm thầm previous decision.
- Mark event source lateness và evidence completeness.

### 22.6. Cross-window dedup của alerts

Một sliding window có thể vượt threshold liên tiếp 10 lần. Alert dedup theo `rule_ref+actor+data product+tenant+incident window` để giảm noise, nhưng vẫn lưu **volume trend và source evidence**. Không suppress một violation action mới vì có alert cũ.

## 23. Correlation: từ bulk read tới privilege, export và destination

### 23.1. Ví dụ nhiều tầng

Một service account được grant `customers:read_all` lúc 08:00, bắt đầu query raw contacts 08:05, tạo CSV 08:10, tải file ra bucket ngoài approved region 08:15 và dùng KMS decrypt 08:20. Mỗi sự kiện riêng có thể hợp lệ/bình thường; **chuỗi liên kết** tăng mức đáng quan tâm.

### 23.2. Correlation graph

```mermaid
flowchart LR
    A[New sensitive role grant] --> B[High-volume source reads]
    B --> C[Bulk export job / object]
    C --> D[Unapproved destination]
    D --> E[Download / share / KMS decrypt]
    F[Approved job/purpose] -.-> B
    G[Incident/case registry] -.-> C
    H[Telemetry coverage] -.-> E
    I[Correlation engine] -.-> A
    I -.-> E
```

### 23.3. Correlation không phải bằng chứng nhân quả

Hai actions cùng IP/time không chắc cùng actor. IP có thể NAT; service identity có thể shared; object copy có thể được service khác thực hiện. Chỉ nối bằng **trusted request/job/object/identity lineage** khi available, ghi `CORRELATION_CONFIDENCE` và tránh kết luận exfil từ time proximity đơn thuần.

### 23.4. Detector không nên tiết lộ secret trong link

Correlation dùng `object_ref`, `grant_ref`, `principal_ref`, `job_ref`, không lấy full signed URL hoặc object path chứa customer names. Nếu link là bearer capability, chỉ giữ fingerprint/hardened ref theo threat model.

### 23.5. Long-running ETL và interleaved jobs

Một workload có thể chạy nhiều jobs cùng principal. Correlate theo **job/ref/approved data product**; không quy mọi response trong một giờ vào cùng một incident nếu không có lineage.

### 23.6. Trường hợp một service compromised

Nếu attacker tạo nhiều service tokens cùng processor account, account-level correlation có thể phát hiện dù từng token dưới ngưỡng. Nhưng không dùng “cùng processor” để tự chặn mọi traffic vì có legitimate jobs; risk score + evidence review.

### 23.7. Detect privilege changes độc lập

Một new KMS decrypt grant cho external account là security alert ngay cả khi chưa có bulk read. Kết hợp thay đổi quyền làm risk context, không coi nó tự chứng minh dữ liệu đã được tải.

## 24. Severity, confidence và alert routing

### 24.1. Hai trục không được trộn

- **Severity/impact potential:** Nếu vi phạm thật, hậu quả có thể lớn đến đâu?
- **Confidence/evidence completeness:** Có chắc detector đang đo đúng sự kiện hay không?

Ví dụ snapshot shared to unknown external account có high severity potential dù không biết ai đã restore; việc cloud audit cho thấy action chính xác có confidence cao cho **share event**, không phải cho **human reading**.

### 24.2. Bảng phân mức học tập

| Tình huống | Tín hiệu | Routing gợi ý |
|---|---|---|
| Support normal 20 cases được approve | Within expected case scope | Metadata audit/no page |
| 150 subjects/15 phút vượt role baseline | Bulk review | SOC queue, owner context |
| Repeated denied cross-tenant attempts | Auth probing | Security on-call review |
| New export destination outside allowlist | Policy violation | Hold/quarantine + high-priority |
| Snapshot share to unapproved account | Control-plane exposure | Immediate cloud security triage |
| Credential table read by unapproved actor | Sensitive access violation | Priority incident triage |
| Approved 1TB DR backup inside schedule | Expected high-volume | Monitor health/permissions, no unnecessary page |
| Audit source silent during incident window | Detection blind spot | Monitoring reliability alert |
| Signed URL download from unexpected principal | Potential misuse | Recipient/session correlation |
| AI tool retrieves hundreds of case documents | Purpose/case anomaly | Review tool permissions and model processing |

Các mức ưu tiên cụ thể phụ thuộc hệ thống, data class, regulatory/security impact và operational conditions; bảng không phải một chuẩn severity bên ngoài.

### 24.3. Scoring có giải thích

Một score minh họa có thể kết hợp:
- Data class severity.
- Volume deviation ratio (capped).
- Tenant/subject breadth.
- Permission/purpose mismatch.
- Destination trust/region change.
- Privilege elevation recency.
- Human/workload profile.
- Quality/completeness penalties.

**Không dùng công thức score như chứng nhận tấn công.** Tách hard-policy denies khỏi anomaly score và có reason codes cho triage.

### 24.4. Avoid high-risk automation from weak signals

Không khóa toàn bộ production analytics vì một 99th-percentile anomaly khi BI job đang phục vụ vận hành quan trọng. Auto-block có thể phù hợp khi rule chính sách rõ (unapproved destination/forbidden fields) và đã review rollback; otherwise use escalation/human confirmation.

### 24.5. Alert grouping/suppression có giới hạn

Nếu một event trùng do queue replay, không tạo 100 pages cho một điều. Nhưng nếu cùng actor xuất sang **destination khác** hoặc tăng classification, cần alert riêng hoặc escalation, không gộp mù.

### 24.6. Routing theo owner

- Data owner: đánh giá necessity/purpose.
- SOC/security: điều tra identity/anomaly.
- DB/platform: query/role/export path.
- Cloud security: snapshot/region/KMS.
- Privacy/legal: nghĩa vụ xử lý/thông báo theo context.
- Vendor manager: subprocessor/contractual copies.
- Incident commander: phối hợp containment/communication.

Không gửi alert chứa dữ liệu nhạy cảm tới một channel có toàn bộ nhân viên.

## 25. False positives và tuning có kiểm soát

### 25.1. Các nguyên nhân chính

- Approved scheduled ETL/backfill.
- Incident response or DR restore.
- Bulk invoice generation.
- Compliance audit có scope.
- Dataset size/tenant growth.
- CI tests bị lẫn audit từ synthetic workloads.
- Retry/cached requests counted twice.
- Clock skew và late event bursts.
- Schema/version changes.
- Service account shared bởi nhiều jobs.
- New role/job chưa có baseline.
- Query scans lớn nhưng kết quả chỉ aggregate.

### 25.2. Triage false positive có evidence

Khi một alert được đánh giá benign, ghi:
- Rule/threshold/window.
- Actor/role/product.
- Approved purpose/job/case.
- Data class/actual output shape.
- Destination and recipients.
- Measurement quality.
- Root cause of detector noise.
- Owner/review date.
- Proposed tuning plus negative regression cases.

Không chỉ thêm user vào permanent allowlist vì alert gây phiền.

### 25.3. Tuning bằng approved envelopes

Thay vì `suppress all events for ETL service`:
- Scope data product `weekly_kpi`.
- Workload identity cụ thể.
- Time window phù hợp.
- Expected row range và destination.
- Job version/approval expiry.
- New columns/tenants triggers override.
- Daily/weekly accumulation vẫn theo dõi.

### 25.4. Tests trước khi đổi threshold

Replay synthetic normal/abuse scenarios qua rule cũ/mới:
- Legitimate batch không page sai.
- Forbidden field vẫn alert/block.
- Wrong tenant vẫn alert.
- Slow accumulation vẫn phát hiện.
- Fresh credential/export destination vẫn được route.
- No false “no access” khi telemetry missing.

### 25.5. Do not overfit to last incident

Một rule chỉ bắt đúng pattern của một attacker có thể bỏ các đường tương đương qua object storage, notebooks hoặc service keys khác. Cần detection coverage map theo **attack surfaces**, không chỉ tối ưu metric precision cho một loại log.

### 25.6. Accessibility và human review

False positive đối với user/human support có thể gây hậu quả công việc. Triage nên có process kiểm tra và cơ hội giải thích/job context; không tự khẳng định hành vi sai từ một số counter.

## 26. False negatives, evasion và coverage gaps

### 26.1. Low-and-slow accumulation

Một actor tải 20 profiles/phút, mỗi lần dưới burst threshold, nhưng tích lũy hàng nghìn profiles trong ngày. Dùng multiple windows và cumulative subject/bytes where feasible, cùng purpose-based controls.

### 26.2. Distributed identities

Nhiều accounts/service tokens cùng vendor có thể chia lưu lượng. Correlate theo verified parent service/contract/processor, không dựa chỉ IP. Monitoring không được tự suy “cùng IP = cùng người”.

### 26.3. Alternative channels

- Direct SQL/COPY/pg_dump.
- BI exports and notebooks.
- Cloud snapshot/restored DB.
- Object download/signed links.
- CDC/ETL/replay.
- Support impersonation.
- AI tool/RAG.
- Logs/exception dumps.
- Endpoints and browser clipboard/screenshot.

Một app bulk rule không bao phủ tất cả.

### 26.4. Data encoded/compressed

Một file encrypted/compressed có thể chứa PII detector không đọc được. Dùng **trusted source product/classification and export manifest**, không chỉ DLP pattern scan output file.

### 26.5. Label laundering và schema drift

Nếu source thêm personal field nhưng output vẫn gắn `INTERNAL_AGGREGATE`, alert sensitivity sai. Data contract/unknown field rejection và catalog drift monitoring phải có độc lập.

### 26.6. Missing or tampered audit

Actor có admin quyền disable logs, giảm sampling hoặc xóa evidence. Monitor logging configuration, agent health, audit ingestion delay, account changes; phân biệt **unknown coverage** với normal events.

### 26.7. Cache and local read blind spots

DB audit có thể không thấy cached API responses; network controls không thấy offline screenshots; SaaS vendor internal processing có thể không quan sát được. Tuyên “detector covers 100% reads” chỉ khi có evidence chặt chẽ, thường phải báo coverage từng path.

### 26.8. Alert thresholds không bảo vệ được one-record disclosure

Sensitive forbidden reads phải có **separate hard policy checks**, kể cả đối tượng duy nhất. Cần đồng thời **prevent + detect**, không dựa tất cả vào đếm rows.

## 27. Runbook triage: từ một bulk alert đến giả thuyết rõ

### 27.1. Bước 1: xác minh detector và nguồn

- Event source có hoạt động bình thường?
- Có dropped/late/duplicate events?
- Window bắt đầu/kết thúc theo timezone nào?
- Measurement exact/estimated/unsupported?
- Rule/baseline/policy version?
- Grouping identity có đáng tin?
- Batch/exceptions có active đúng scope?

### 27.2. Bước 2: hiểu actor và business purpose

- Human/service/processor nào?
- Active ticket/job/case và approval?
- Effective role và privilege changes gần đây?
- Workload có scheduled batch/backfill?
- Tenant and object scope nào?
- Actor có thể tự đổi tenant/recipient param không?

### 27.3. Bước 3: phân tích data exposure

- Data product/classification và fields?
- Query scanned vs results returned?
- Distinct subjects có measurement đúng không?
- File/export/snapshot/CDC copies nào có evidence?
- Destination/account/region/processor?
- Download/restore/decrypt actions?
- Source-side permission violation?
- Known downstream and unobserved copies?

### 27.4. Bước 4: gắn trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| `ALERT_GENERATED` | Detector phát signal |
| `MEASUREMENT_UNVERIFIED` | Chưa rõ count/source quality |
| `LEGITIMATE_APPROVED_JOB` | Scope có evidence phù hợp |
| `POLICY_SCOPE_DEVIATION` | Quyền/purpose/recipient vượt duyệt |
| `SOURCE_READ_CONFIRMED` | Có evidence operation đọc theo scope |
| `FILE_EXPORT_CONFIRMED` | Có evidence file đã tạo |
| `DOWNLOAD_CONFIRMED` | Có evidence download theo source |
| `EXTERNAL_COPY_UNVERIFIED` | Chưa xác minh target copy |
| `INCIDENT_SUSPECTED` | Cần escalation |
| `REMEDIATION_IN_PROGRESS` | Đang xử lý |
| `CLOSED_WITH_GAPS` | Kết thúc với phần chưa biết |

Đừng ghi `EXFIL_CONFIRMED` chỉ vì query nhiều; phải xác minh **lộ/truyền vượt boundary** tương ứng với claim.

### 27.5. Bước 5: quyết định containment

- Có ongoing unauthorized access cần revoke ngay?
- Có thể block export/quarantine object mà không phá DR/availability?
- Có cần approval hoặc điều phối incident?
- Secrets/KMS grants nào có nguy cơ?
- Dữ liệu đã phát hành và copies cần xử lý thế nào?
- Khi nào thực hiện legal/privacy/vendor notification theo policy?

### 27.6. Bước 6: hậu kiểm detector

Nếu benign: tuning theo approved job và monitor. Nếu violation: fix source policy, review blind spots, thêm negative synthetic tests, cập nhật runbook. Không dùng một false positive để disable tất cả monitoring cho asset nhạy cảm.

## 28. Incident response khi bulk access ngoài chính sách

### 28.1. Phân biệt ba mức phát hiện

1. **Suspicious behavior:** volume/time/destination bất thường.
2. **Confirmed policy deviation:** hành động vượt authorized actor/tenant/purpose.
3. **Confirmed exposure/transfer:** bằng chứng data được đọc/trả/xuất/chia sẻ theo scope xác định.

Một trường hợp có thể có cả ba, nhưng chúng không tự suy ra lẫn nhau. Báo cáo phải dùng từ đúng mức chứng cứ.

### 28.2. Quy trình tám bước

**1. Triage:** Xác minh nguồn/threshold/identity/data class và phạm vi sơ bộ.

**2. Contain:** Disable compromised credential, revoke JIT/export rights, quarantine objects, tạm dừng job ngoài policy nếu cần và không gây mất dữ liệu recovery thiết yếu.

**3. Preserve safe evidence:** Audit refs, timestamps, policy versions, grant diffs, object/version refs; raw payload chỉ trong controlled vault nếu thật cần.

**4. Scope:** SQL/API, BI, CDC, snapshot/restore, downloads, external recipients, log/AI copies và subprocessors.

**5. Assess obligations:** Security/privacy/legal/data owner xem affected categories/subjects/regions, contract, hold/retention và response requirements.

**6. Remediate data:** Revoke links/grants, rotate leaked secrets, request downstream correction/delete/quarantine, reissue approved export nếu cần.

**7. Fix controls:** Reduce source permissions, repair tenant/field projection, audit pipeline reliability, threshold/correlation and negative tests.

**8. Close with evidence:** Per-target outcomes, unresolved external copies, reviewer/owner, dates và follow-up triggers.

### 28.3. Workflow

```mermaid
flowchart TD
    A[Bulk access alert] --> B[Verify event/measurement/source quality]
    B --> C{Approved job and scope?}
    C -->|Yes| D[Validate no new class/recipient/tenant]
    C -->|No or unknown| E[Security / owner triage]
    D --> F{Deviation present?}
    F -->|No| G[Benign-with-evidence / tune rule]
    F -->|Yes| E
    E --> H[Correlate read/export/cloud/copy events]
    H --> I[Contain access and protect evidence]
    I --> J[Assess data, recipients and obligations]
    J --> K[Remediate source, copies and grants]
    K --> L[Synthetic regression + rule review]
    L --> M[Close scope with verified/unknown states]
```

### 28.4. Không tự động xóa mọi snapshots

Một snapshot nghi ngờ có thể là recovery point cần giữ do DR/hold. Có thể quarantine/read-restrict trước khi quyết định deletion dưới governance. Xóa ngay có thể gây mất khả năng phục hồi hoặc làm mất forensic evidence.

### 28.5. Không tạo thêm copies trong incident channel

Đừng paste full DB results, export signed URL, raw customer IDs/phones hoặc screenshots có PII vào Slack/ticket rộng quyền. Dùng summary, opaque evidence IDs và restricted vault.

### 28.6. Nếu đã có external recipient

Một download link revoke không thu hồi file đã tải. Lập copy inventory/recipient-specific requests, deletion/return status, subprocessor review và ghi target nào `PENDING/UNVERIFIED`. Không tuyên “đã xóa toàn hệ” từ một thao tác revoke.

### 28.7. Continuous monitoring sau containment

Một compromised actor có thể có secondary identities/roles hoặc scheduled jobs. Theo dõi failed auth/new tokens, alternate data paths và unusual object access; cân bằng phạm vi điều tra với user privacy policies.

## 29. Quyền riêng tư của hệ thống bulk monitoring

### 29.1. Monitoring cũng xử lý dữ liệu cá nhân

Actor IDs, employee behavior, tenant names, case refs, object counts và destinations có thể là dữ liệu nhạy cảm hoặc liên kết lại với người thật. Thiết kế có:
- Purpose statement cho security/data governance.
- Data minimization.
- Access roles cho SOC/data owners.
- Audit-of-audit.
- Retention/hold.
- Approved processor/region.
- Secure collection and storage.
- Correction/deletion handling when applicable.

### 29.2. Không gửi raw subject lists để tính distinct trong SIEM

Nếu cần exact unique count trong 15 phút, ưu tiên tính tại trusted boundary hoặc restricted state store với TTL. Nếu phải giữ subject refs để điều tra, chỉ giữ scoped evidence trong vault có approval/retention, không trong shared metrics/index tùy ý.

### 29.3. Synthetic markers cho testing

Dùng `TENANT-TEST-A`, `CUSTOMER-TEST-001` và fake secret sentinel để xác minh detector/log sinks, không đưa production contacts/credentials vào test. Markers chỉ phục vụ test, không thay security enforcement.

### 29.4. Data retention của alerts khác source

Source customer record có thể bị xóa theo policy, nhưng security audit có thể có purpose/retention riêng, tùy nghĩa vụ và bối cảnh. Không tự giữ raw source fields trong alert để tránh liên quan deletion. Metadata cũng cần review nếu có khả năng nhận diện.

### 29.5. Analyst access to alert details

SOC analyst không mặc nhiên được đọc full payload của mọi tenant. Alert UI có thể hiển thị aggregated counts/data class; drill-down raw evidence nếu cần dùng JIT/approval/audit, tránh cross-tenant monitoring portal leaks.

### 29.6. Small-count confidentiality

Một alert nói “1 người thuộc nhóm hiếm vừa được truy cập” hoặc dashboard phân tích theo very small tenant có thể tiết lộ thông tin. Giới hạn audience/detail/cohort counts theo risk, không public precise counts cho mọi stakeholder.

### 29.7. Employee monitoring fairness

Các mức volume có thể phản ánh job assignment, disability accommodations, ticket workflows hoặc timezone/shift; không được tự suy phạm lỗi đạo đức từ anomaly signal. Có reviewer, evidence, dispute/feedback và scope hợp pháp/tương xứng.

## 30. Monitoring chính hệ thống monitoring

### 30.1. Metrics quan trọng

| Metric | Giải thích | Lưu ý |
|---|---|---|
| `audit_events_ingested_total` | Ingestion volume theo source | Không gắn actor/email labels |
| `audit_ingestion_lag_seconds` | Độ trễ sự kiện | Phân biệt source/downstream |
| `audit_schema_rejects_total` | Dữ liệu không hợp schema | Reject không đồng nghĩa zero access |
| `audit_source_unavailable_seconds` | Thời gian mất nguồn | Coverage critical |
| `audit_duplicate_events_total` | Transport duplicate | Dedupe kiểm chứng |
| `audit_late_events_total` | Events đến sau watermark | Window completeness |
| `bulk_rule_evaluations_total` | Số evaluation | Bound rules/version |
| `bulk_alerts_created_total` | Alerts theo type/severity | Alert volume != incidents |
| `bulk_alert_delivery_failures_total` | Notification routing lỗi | On-call visibility |
| `bulk_alert_triage_duration_seconds` | Thời gian xử lý | Không tự đo chất lượng |
| `bulk_alert_benign_review_total` | Số benign-with-evidence | Không tự coi mọi benign là rule lỗi |
| `bulk_incidents_confirmed_total` | Confirmed incidents | Definition phải nhất quán |
| `bulk_detection_coverage_gaps_total` | Missing sources/fields | Unknown ≠ zero |
| `bulk_rule_exception_overdue_total` | Exceptions quá hạn | Owner review |
| `bulk_copy_remediation_pending_total` | Copies cần xử lý | Không giả hoàn thành |
| `bulk_new_privilege_grants_total` | IAM/DB/KMS changes | Context needed |
| `bulk_unknown_measurement_total` | Events thiếu counts | Data-quality signal |

### 30.2. Detector SLO là nội bộ, không phải external standard

Có thể đặt các mục tiêu ví dụ: event ingestion dưới vài phút, critical alert delivery có redundancy, bounded backlog; nhưng giá trị cụ thể phải dựa kiến trúc/rủi ro và đo thực tế. Không dùng một con số “99.9%” không có data làm kết luận security coverage.

### 30.3. Test loss of audit source

Một bài tập cần ngắt synthetic audit producer và xác minh detector tạo **monitoring-health alert**, không phát báo cáo “no bulk access” trong thời kỳ mất nguồn. Sau recovery, replay/dedup/late event handling phải được test.

### 30.4. Alert fatigue và on-call capacity

Nếu gửi mọi legitimate ETL spike tới pager, analyst sẽ bỏ qua alerts thực. Tối ưu noise với rule context/aggregations, severity routing và suppression có expiry; không disable risk controls hoặc bỏ qua unknown data classes.

### 30.5. Cost/cardinality controls

Nếu metrics được gắn theo `actor_ref`/`customer_ref`/`query`, cardinality có thể phá monitoring storage và tạo privacy risk. Giữ bounded labels trong metrics; per-actor correlation thuộc restricted event/case store, áp TTL/indexing.

### 30.6. Cập nhật rule không làm mất reproducibility

Lưu rule version, source schema version, baseline profile và decision reason trong audit. Khi detector logic đổi, có thể replay synthetic test suite để kiểm ảnh hưởng, nhưng không cần lưu vô hạn raw customer events.

## 31. Quản trị rule, baseline và quyền xem kết quả

### 31.1. Một detection rule là policy artifact có owner

Mỗi rule nên có:
- `rule_ref`/version và source code/config.
- Business/security objective.
- Data products/classes và actor profiles.
- Expected input sources/measurement quality.
- Window/threshold/units.
- Hard-deny precedence.
- Exceptions/suppression terms.
- Alert recipient/severity.
- Privacy assessment for stored events/state.
- Synthetic positive/negative regression set.
- Owner và approval/change history.
- Monitoring health/retirement plan.

### 31.2. Tách rule owner và data access

SOC có thể cần sửa detector nhưng không nhất thiết cần raw customer data. Data owner có thể approve legitimate batch job nhưng không tự cấp IAM admin hay tự suppress all alerts. Thiết kế **separation of duties** cho rule authoring, approval, deployment và incident closure tùy risk.

### 31.3. Testing trước production rollout

Một thay đổi threshold phải được test bằng:
- Normal human support patterns.
- Approved ETL/backup with known schedule.
- Short burst và long-and-slow accumulation.
- Cross-tenant attempt.
- New sensitive field/unknown class.
- Source missing/late events.
- New destination/processor.
- Duplicate request/replay.
- Privilege elevation and snapshot share.

Không cần production customer exports để làm regression: dùng **synthetic audit traces** với meaningful counters/refs.

### 31.4. Shadow mode và staged rollout

- **Shadow:** Compute alerts, không auto-page/block; review precision/coverage.
- **Pilot:** Route to limited SOC/data owners.
- **Enforced policy paths:** Block known forbidden source export/tenant violations if authorized.
- **Broader production:** Expand data products/identities/regions with evidence.

Shadow mode không phải lý do cho phép raw unauthorized reads; **source authorization remains active**.

### 31.5. Threshold approval và rollback

Config thay đổi có thể giảm detection coverage. Require review khi:
- Nâng threshold mạnh.
- Thêm wildcard allowlist.
- Bỏ nguồn log.
- Thay actor/grouping key.
- Đổi data classification mapping.
- Thay exporter/processor.
- Rút ngắn retention khi investigation needs.
- Giảm precision/censor sensitive event fields.

Có rollback/alert về policy drift; không tắt audit cho tất cả khi detector quá ồn.

### 31.6. Non-goals và residual risks

Bulk access alert **không**:
- Bảo đảm phát hiện mọi exfiltration.
- Thay role/tenant/field permission.
- Chứng minh dữ liệu đã ra ngoài chỉ từ query scan.
- Chặn screenshots/offline copies.
- Xác định động cơ nhân viên.
- Cung cấp kết luận tuân thủ pháp lý tự động.
- Xóa vendor/backup historical copies.

Các giới hạn này cần nằm trong risk acceptance/evidence report.

## 32. Risk register: 60 kịch bản Bulk access alert

Các mục dưới đây là **tình huống giả định để thiết kế phòng vệ**, không phải lỗ hổng được xác nhận của bất kỳ hệ thống nào. Việc ưu tiên phải dựa vào data classification, affected scope, effective privileges, actual destinations, controls và evidence.

### 32.1. Danh mục rủi ro

| ID | Kịch bản | Điểm mù/điều kiện | Control cần xác minh |
|---|---|---|---|
| **BA-R01** | Support xem 500 customers/15m | Burst > purpose | Active case and distinct subjects |
| **BA-R02** | Support xem 20/hour suốt nhiều ngày | Low-and-slow | 24h/weekly cumulative windows |
| **BA-R03** | Caller chia bulk giữa 10 API tokens | Per-token bypass | Parent actor/service correlation |
| **BA-R04** | Nhiều users qua NAT bị gộp một actor | Identity attribution | Trusted principal not IP |
| **BA-R05** | User chọn Tenant B qua request param | Cross-tenant access | Trusted scope + hard-deny |
| **BA-R06** | App returns B data từ cache khi DB audit im lặng | Source blind spot | API-egress audit |
| **BA-R07** | Response trả 1 JSON object với 10k nested records | Bad row metric | Payload-specific safe count |
| **BA-R08** | 200 retry requests của same page | Duplicate overcount | Logical vs transfer metrics |
| **BA-R09** | 200 repeated successful downloads | Wrong dedup | Count actual transfers separately |
| **BA-R10** | API header `Content-Length` thiếu | Streaming uncertainty | Completion/partial metrics |
| **BA-R11** | SQL `COUNT(*)` scans 10m rows, returns 1 | Scan vs disclosure confusion | Measure result separately |
| **BA-R12** | SQL returns 100k raw phones via JDBC | App-only detection gap | DB/driver export monitoring |
| **BA-R13** | `COPY TO STDOUT`/client `\copy` | Server file-write ban insufficient | Read role + export controls |
| **BA-R14** | `pg_dump` exports raw DB | Dump not in app logs | Privilege and backup monitoring |
| **BA-R15** | BI “underlying rows” download | Chart-safe only | Server release policy and BI audit |
| **BA-R16** | Notebook caches CSV locally | Client copy untracked | Endpoint/lifecycle governance |
| **BA-R17** | CDC first snapshot full Customers | Initial snapshot overlooked | Connector mode/filter alerts |
| **BA-R18** | CDC delete before-image contains phone | Content schema gap | Event classification and output |
| **BA-R19** | DLQ retains raw failed messages | Secondary copy | DLQ IAM/retention |
| **BA-R20** | Cloud snapshot shared cross-account | No SQL audit | Control-plane action alerts |
| **BA-R21** | Operator restores snapshot to dev and reads | Backup bypass | Restore/IAM/KMS correlation |
| **BA-R22** | KMS decrypt grant widened before copy | Privilege change | Grant/version alert |
| **BA-R23** | Encrypted snapshot assumed impossible to read | Effective permissions | Restore/decrypt chain test |
| **BA-R24** | Analytics job exports to new region | Destination drift | Approved account/region registry |
| **BA-R25** | Signed download URL leaked in logs | Bearer capability | No URL in telemetry, TTL |
| **BA-R26** | Object ACL becomes public | Storage exposure | Resource-policy alert |
| **BA-R27** | Export link expires but object still exists | Lifecycle mismatch | Storage TTL/version check |
| **BA-R28** | Source deletion not propagated to CSV | Copy lifecycle | Recipient/deletion ledger |
| **BA-R29** | DR restore revives deleted subject | Replay gap | Reconciliation before serving |
| **BA-R30** | Support vendor downloads unrelated case attachments | Object-level scope | JIT/case/attachment policy |
| **BA-R31** | AI agent calls arbitrary SQL in repeated small queries | Tool bypass | Tool identity/purpose/accumulation |
| **BA-R32** | RAG retrieves thousands of private docs | Context overcollection | Retrieved scope and model recipient |
| **BA-R33** | Model output contains raw case summary | Derived data leak | Output classification/retention |
| **BA-R34** | SIEM logs raw subject IDs to count unique | Privacy violation by detector | Trusted source aggregate/secure state |
| **BA-R35** | Metrics label uses customer email | High cardinality/PII | Bounded label allowlist |
| **BA-R36** | Alert sends raw records to support channel | Re-disclosure | Safe metadata/evidence vault |
| **BA-R37** | SQL audit lacks rows returned; detector assumes 0 | False confidence | UNKNOWN measurement |
| **BA-R38** | Gateway traces sampled at 1% | Missed small bursts | Audit coverage/sampling tags |
| **BA-R39** | Source log disabled during incident | Blind monitoring | Source health/tamper alert |
| **BA-R40** | Late events grouped at collector time | False spike/missing burst | Event-time/watermark |
| **BA-R41** | Window boundary splits burst | Tumbling-only miss | Sliding/multi-window |
| **BA-R42** | Service role history changed but baseline stale | Actor drift | Baseline/role version review |
| **BA-R43** | Attacker trains baseline via slow continuous reads | Baseline poisoning | Absolute guardrails/context |
| **BA-R44** | New service has no baseline | Cold start | Strict initial role profile |
| **BA-R45** | Legitimate month-end ETL triggers pager | Missing schedule | Approved job envelope |
| **BA-R46** | Wildcard allowlist suppresses forbidden fields | Exception overbreadth | Hard-deny precedence |
| **BA-R47** | Threshold changed from 100→1m without review | Policy drift | Rule change control |
| **BA-R48** | One sensitive credential read below threshold | Bulk-only blind spot | Independent violation rules |
| **BA-R49** | Detector crashes under high-cardinality keys | Availability risk | State quotas/backpressure |
| **BA-R50** | Event replay generates 100 duplicate alerts | Idempotency gap | Event/ref/window dedup |
| **BA-R51** | Same actor has many jobs interleaved | Bad correlation | Job/operation lineage |
| **BA-R52** | Event counted `ALLOW` as `READ_SUCCEEDED` | Semantics confusion | Decision vs outcome |
| **BA-R53** | Snapshot created reported as “10m records exfil” | Overstated evidence | Scoped claim language |
| **BA-R54** | Approved batch file includes new phone field | Schema drift | Source field allowlist |
| **BA-R55** | Backup role has cross-account share but no observed use | Permission risk | Effective grant exposure alert |
| **BA-R56** | Vendor internal copy path has no telemetry | Visibility gap | Assurance and UNVERIFIED status |
| **BA-R57** | Employee anomaly used for disciplinary action without review | Fairness/governance | Human review, evidence limits |
| **BA-R58** | Detector stores subject set indefinitely | Surveillance/retention | TTL/controlled state |
| **BA-R59** | Synthetic security test routes to production SaaS | Real-world side effect | Mock/sandbox isolation |
| **BA-R60** | Incident report claims every downloaded file deleted | Unsupported closure | Per-target evidence/unknowns |

### 32.2. Risk record minh họa

```yaml
risk_ref: BA-RISK-TEST-031
state: NEEDS_VERIFICATION
asset_ref: customer_contacts_view_v2
classification_ref: PERSONAL_CONTACT
scenario:
  actor_class: HUMAN_SUPPORT
  hypothesis: excessive_cross_case_bulk_read
  suspicious_behavior:
    distinct_subjects_in_window: 500
    approved_case_subject_scope: small_case_bound
  possible_impacts:
    - unrelated_personal_data_exposure
    - unauthorized_bulk_copy
    - external_vendor_retention
trust_boundaries:
  - application_to_support_session
  - support_to_export_file
  - export_file_to_recipient
controls_to_verify:
  preventive:
    - per_case_tenant_authorization
    - source_field_allowlist
    - read_export_permission_separation
  detective:
    - source_safe_audit
    - sliding_and_daily_accumulation
    - destination_correlation
  corrective:
    - revoke_support_grant
    - quarantine_exports
    - downstream_copy_review
owners:
  data: support_data_owner
  security: security_operations
  platform: access_audit_platform
  privacy: privacy_governance
evidence:
  synthetic_test_ref: BA-TEST-SEC-031
  rule_version_ref: SUPPORT_BURST_V3
  actual_coverage: PENDING
status: illustrative_only
```

**Lưu ý:** Các con số và kết luận `suspicious_behavior` trong YAML là **fixture giả**, không phải metric production. Nếu không có actual case scope, không thể tự nhận “500 là ngoài mục đích”.

### 32.3. Severity theo capability và copies

Một role có thể đọc 1M records nhưng chưa dùng có **potential exposure**; một file 50k records đã tải qua public link có **confirmed transfer evidence**; một bản sao vendor không quan sát là **unknown**. Không cộng ba loại vào một “records exfiltrated” KPI.

### 32.4. Continuous risk review

Trigger review khi:
- Schema/classification thay đổi.
- Actor/role/processor/grants thay đổi.
- New export destination/region.
- New BI/AI/CDC connector.
- Backup/restore plan thay đổi.
- Rule/threshold/baseline version cập nhật.
- Incident/false-negative mới.
- Retention/deletion obligations đổi.
- Telemetry source bị disable/sampling đổi.

## 33. Case study: phát hiện support account bulk read trong nền tảng giao vận

### 33.1. Bối cảnh giả lập

Một hệ thống Spring Boot đa tenant có:
- **Order API** và **Support Case API**.
- **PostgreSQL** chứa orders, shipments, customer contacts.
- **Redis** cache case/order views.
- **BI/warehouse** tạo weekly delivery KPI.
- **Kafka CDC** cho shipment status.
- **Object storage** cho approved exports/invoices.
- **Cloud backups and DR snapshots**.
- **Support SaaS** và human vendor support.
- **AI Support Assistant** đọc approved case context.
- **SIEM/monitoring** nhận audit metadata.
- **Retention/deletion ledger** theo subject/asset.

Một engineer được giao xử lý **CASE-TEST-007** với vài shipments của Tenant A, nhưng nhiều lần gọi API xem các hồ sơ khác. Nhu cầu là phát hiện bulk/abnormal reads **mà không đưa raw contact PII vào logs**.

### 33.2. Tình trạng ban đầu có lỗ hổng

1. Dashboard chỉ cảnh báo request count trên `/export`.
2. Endpoint `GET /customers/{id}` không có volume detector.
3. Query qua Redis cache không được DB audit ghi.
4. Metrics dùng `customer_email` làm label.
5. SIEM nhận raw customer responses để tính unique.
6. Support ticket chỉ có case ID, không có authoritative allowed object scope.
7. ETL/BI hoạt động ban đêm dùng chung service account với ad-hoc queries.
8. Snapshot share/copy không được kết nối với SIEM.
9. API paginated requests giới hạn 100 rows/page nhưng không có cumulative monitoring.
10. RLS có mặt nhưng export job dùng privileged DB owner.
11. Generated CSV có signed URL trong application log.
12. Rule hardcoded 1000 rows cho mọi asset và actor.
13. Scheduled backup bị báo Critical mỗi đêm.
14. Một sensitive one-record access không trigger vì dưới threshold.
15. Alert 200 events do retry được coi 200 độc lập.
16. Data class từ catalog thiếu nhiều nested fields.
17. Vendor support console “view as” có audit thiếu real actor.
18. Detector không giám sát khi log source unavailable.
19. Incident team paste raw contact CSV vào ticket để triage.
20. Offboarding vendor chỉ revoke user session mà không review downloaded files.

### 33.3. Bước 1: data contracts và mục đích

| Use case | Allowed source | Expected scope | Monitoring emphasis |
|---|---|---|---|
| Support case | Scoped customer/case projection | Assigned case/tenant | Distinct subjects + case mismatch |
| Weekly KPI | Approved aggregate view | Week/region/product | Schema/destination/volume envelope |
| Carrier dispatch | Assigned shipments | Shipment-specific | Other tenants/new fields |
| BI/analytics | Approved data product | Named job/user | Underlying rows/export |
| Backup/DR | Encrypted recovery set | Approved vault/region | Snapshot copy/share/restore/KMS |
| AI case summary | Authorized minimized context | Named case | Tool queries/context breadth |
| Testing | Synthetic fixtures only | Test account/namespace | Prod endpoint/secret guard |

### 33.4. Bước 2: tạo synthetic audit fixtures

```json
[
  {
    "event_ref": "BA-EVENT-TEST-1",
    "occurred_at": "2026-11-30T08:00:00Z",
    "actor_ref": "SUPPORT-TEST-17",
    "actor_class": "HUMAN_SUPPORT",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "session_or_job_ref": "CASE-TEST-007",
    "operation_ref": "OP-TEST-001",
    "outcome": "READ_COMPLETED",
    "distinct_subject_count": 4
  },
  {
    "event_ref": "BA-EVENT-TEST-2",
    "occurred_at": "2026-11-30T08:08:00Z",
    "actor_ref": "SUPPORT-TEST-17",
    "actor_class": "HUMAN_SUPPORT",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "session_or_job_ref": "UNASSIGNED_CASE",
    "operation_ref": "OP-TEST-002",
    "outcome": "READ_COMPLETED",
    "distinct_subject_count": 140
  }
]
```

**Cần chú ý:** Chỉ cộng 4 + 140 nếu muốn **subject-observations**, không thể suy 144 **distinct** giữa hai requests khi không có subject overlap information. Việc `UNASSIGNED_CASE` có liên quan quyền phải đối chiếu trusted case registry; không dựa chuỗi tự khai trong event.

### 33.5. Bước 3: luồng enforcement và detection

```mermaid
flowchart TD
    A[Authenticated support actor] --> B[Case/tenant authorization]
    B --> C[Approved field projection]
    C --> D[API response / cache]
    D --> E[Safe audit: actor/data product/count/outcome]
    E --> F[Event-time window + identity normalization]
    F --> G[Purpose/classification/context enrichment]
    G --> H{Rule evaluation}
    H -->|Normal approved| I[Metadata audit / no unnecessary page]
    H -->|Bulk deviation| J[SOC + data owner review]
    H -->|Policy/tenant violation| K[Security incident routing]
    L[DB/cloud/BI audit] --> F
    M[Approved job registry] --> G
    N[Audit pipeline health] -.-> F
```

### 33.6. Bước 4: kết hợp các tín hiệu

- API read attempt và completed response count.
- Distinct subject count tính tại trusted source theo window nếu có.
- Number of cases outside support assignment.
- Data class sensitive/unknown.
- Recent support JIT privilege changes.
- BI export/file objects linked to actor/job.
- Destination recipient/region.
- New KMS/snapshot actions.
- Existing approved batch calendar.
- Log source completeness.

Nếu chỉ một signal `rows_returned=140`, hãy tạo **reviewable candidate** thay vì khẳng định 140 người khác nhau đã bị lộ.

### 33.7. Bước 5: legitimate batch

Một scheduled ETL đọc 2 triệu synthetic shipping events trong approved window và chỉ gửi weekly aggregates vào bucket nội bộ. Dùng job-specific envelope:
- Approved workload identity/owner.
- Input tables/allowed fields.
- Start/end window.
- Expected magnitude with tolerance.
- Destination resource/region.
- No customer contacts.
- Exception expiry.
- Trigger alert nếu route/fields/scope đổi.

Điều này giảm false positive **không làm tắt cảnh báo về field nhạy cảm hoặc destination ngoài policy**.

### 33.8. Bước 6: tình huống snapshot

Nếu cloud operator vừa share snapshot sang external account, tạo alert từ control plane dù app API không ghi reads. Trong triage, trạng thái có thể là:
- `SNAPSHOT_SHARE_CONFIRMED`.
- `RESTORE_UNVERIFIED`.
- `PLAINTEXT_READ_UNVERIFIED`.
- `SUBPROCESSOR_COPY_UNKNOWN`.

Không tự ghi “all customer rows read” khi chưa có evidence. Hành động có thể bao gồm revoke share/quarantine và review key/restore rights.

### 33.9. Bước 7: alert routing và privacy

```json
{
  "alert_ref": "BA-CASE-TEST-007",
  "rule_ref": "SUPPORT_OUTSIDE_CASE_AND_BULK_V3",
  "actor_ref": "SUPPORT-TEST-17",
  "data_product_ref": "support_case_projection_v2",
  "classification_ref": "PERSONAL_CONTACT",
  "window_ref": "2026-11-30T08:00Z/PT15M",
  "subject_observation_upper_bound": 144,
  "actual_distinct_subjects": null,
  "access_scope_state": "REVIEW_REQUIRED",
  "export_evidence_state": "NOT_OBSERVED_IN_SCOPED_SOURCES",
  "audit_coverage_state": "PARTIAL",
  "evidence_ref": "BA-EVIDENCE-TEST-007"
}
```

`144` ở đây là **sum of distinct-per-request** và không chứng minh unique across window; source data được tạo synthetic. Kết quả không chứa contacts hoặc raw payloads.

### 33.10. Bước 8: kết quả kiểm thử và giới hạn

```text
Case study:
  Multi-tenant bulk support read, synthetic fixtures

Verified in sandbox:
  Support A is denied Tenant B scoped cases.
  Case-bound authorization remains active below bulk threshold.
  A 15-minute volume deviation creates a reviewable alert.
  Replayed duplicate event_ref does not multiply the alert.
  Missing row-count metric yields UNKNOWN, not zero.
  Approved ETL profile does not suppress forbidden field alert.
  Unauthorized snapshot share creates a control-plane alert.
  No synthetic credential/contact marker is in captured SIEM logs.

Pending:
  Actual vendor support internal access evidence.
  Offline screenshots and downloaded historic files.
  Long-running baseline under production workload patterns.
  Full KMS/backup copy and subprocessor visibility.

Limitations:
  Synthetic test coverage only.
  No conclusion of confirmed human exfil based on query volume.
  No promise that every external copy was deleted.
```

### 33.11. Bài học từ case study

Một detector chỉ đếm “request > 1000” sẽ vừa **bỏ sót** nhiều cách đọc dữ liệu vừa **gây ồn** với batch job hợp lệ. Thiết kế đúng phải nối **purpose, effective actor, tenant/object scope, data sensitivity, time window, approved workload, actual read/export state và destination**, đồng thời dùng **safe audit và evidence** để không tạo thêm rủi ro riêng tư.

## 34. Ma trận kiểm thử Bulk access alert

**Nguyên tắc:** Dùng **synthetic actors, subjects, tenants, files, snapshots và audit events** trong môi trường test được phê duyệt; không dùng production PII để “kiểm chứng” cảnh báo. Mỗi test nên ghi `test_ref, source_type, role, data_product, classification, measured_unit, measurement_quality, event_time, expected_rule, observed_decision, evidence, version`.

### 34.1. Event semantics và source coverage

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **BA-T001** | 100 successful API reads với event IDs khác nhau | Đếm completed requests đúng |
| **BA-T002** | Event transport duplicate cùng `event_ref` | Dedup, không multiply |
| **BA-T003** | Hai successful downloads cùng object | Đếm hai transfers, không xóa lặp sai |
| **BA-T004** | Request denied 100 lần | Không báo 100 records exposed |
| **BA-T005** | Policy ALLOW nhưng query chưa chạy | Không coi READ_COMPLETED |
| **BA-T006** | API 200 trả stream partial rồi ngắt | Outcome PARTIAL, bytes measured scope |
| **BA-T007** | Nested JSON 10.000 objects | Count business records, không chỉ root JSON |
| **BA-T008** | Cached API responses | Egress audit thấy bytes/rows dù DB không query |
| **BA-T009** | SQL count aggregate scan 1M rows, trả một số | Distinguish scan vs returned |
| **BA-T010** | JDBC trả raw rows không qua app gateway | DB/tool monitoring gap được nhận diện |
| **BA-T011** | `COPY TO STDOUT` với scoped test role | Đường export không bypass source permissions |
| **BA-T012** | Client psql `\copy` (sandbox) | Không coi cấm server file-write là đủ |
| **BA-T013** | `pg_dump` với SQL role rộng | Effective privilege/extraction audit |
| **BA-T014** | BI underlying data download | Source/extract/download signals |
| **BA-T015** | BI report chỉ publish approved aggregate | Không gán row-scan = raw disclosure |
| **BA-T016** | CDC full snapshot ở connector boot | Initial snapshot được flag/profile |
| **BA-T017** | CDC before-image chứa sensitive test marker | Schema/classification review |
| **BA-T018** | Object store `GET` access log | Distinguish request/download and destination |
| **BA-T019** | Cloud snapshot share event | Alert control plane không cần SQL read |
| **BA-T020** | KMS grant mới cho unapproved principal | Privilege change alert, no fake row count |
| **BA-T021** | AI tool đọc nhiều case via small queries | Tool-level cumulative detection |
| **BA-T022** | SaaS vendor internal access không có telemetry | Coverage UNVERIFIED, not benign |
| **BA-T023** | DB result count field unsupported | Measurement UNKNOWN, not zero |
| **BA-T024** | Audit query includes SQL binds with fake secret | Safe audit must not capture binds |
| **BA-T025** | Gateway sampling rate decreases suddenly | Coverage health alert |

### 34.2. Windows, counts, thresholds và anomaly

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **BA-T026** | 110 distinct subjects/15m vs test threshold 100 | Review alert theo config |
| **BA-T027** | 100 exactly with operator greater_than | Không vượt threshold |
| **BA-T028** | 101 exactly với same operator | Vượt threshold |
| **BA-T029** | 99 last window, 5 next at boundary | Sliding window catches burst nếu overlap |
| **BA-T030** | 20 subjects/hour over 24h | Daily accumulation rule xét |
| **BA-T031** | 100 repeated reads of same subject | Unique=1, observations=100 |
| **BA-T032** | 2 pages with 3 distinct each, 2 overlap | Window unique=4 if exact source state |
| **BA-T033** | Sum per-page distinct without overlap data | Label upper bound, not exact distinct |
| **BA-T034** | Out-of-order events within allowed lateness | Correct event-time window |
| **BA-T035** | Events arrive after watermark | Late correction/state metadata |
| **BA-T036** | Source timestamps use unexpected timezone | Normalize UTC and flag skew |
| **BA-T037** | Clock jumps ahead 24h | Reject/flag invalid temporal input |
| **BA-T038** | Same event replay after restart | Idempotent state/alerts |
| **BA-T039** | Empty baseline, new service | Cold-start guardrail applies |
| **BA-T040** | Baseline history missing 80% events | Confidence/coverage review |
| **BA-T041** | Legitimate scheduled ETL 1M rows | Scoped approved profile avoids noisy page |
| **BA-T042** | Approved ETL starts reading phone field | Forbidden field still flagged |
| **BA-T043** | Approved batch changes destination | Independent destination violation |
| **BA-T044** | New tenant added to scheduled job | Scope change review |
| **BA-T045** | Tenant A 100k normal, Tenant B 100 abnormal | Profiles respect tenant/workload |
| **BA-T046** | Seasonality month-end surge | Calendar context prevents simplistic anomaly |
| **BA-T047** | Data baseline poisoned by prolonged abuse | Absolute/purpose guardrail persists |
| **BA-T048** | Threshold config changed without approval | Policy drift event |
| **BA-T049** | Wildcard suppression proposed for restricted data | Reject/require bounded exception |
| **BA-T050** | Restricted secret read one record | Independent policy violation alert |

### 34.3. Identity, tenant, correlation, destinations và copies

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **BA-T051** | Tenant A reads Tenant B synthetic row | Auth deny irrespective of volume |
| **BA-T052** | Caller spoofs `X-Actor-Id` header | Trusted principal wins |
| **BA-T053** | Service token changed but parent identity same | Correlate within approved hierarchy |
| **BA-T054** | Ten employees behind one NAT IP | Do not treat as one actor by IP alone |
| **BA-T055** | Support impersonation action | Capture real actor + delegated target ref |
| **BA-T056** | JIT support case expired | Policy deny, alert if attempted |
| **BA-T057** | New role grant before read burst | Correlate grant and reads with evidence |
| **BA-T058** | New KMS decrypt grant before snapshot restore | Contextual risk association |
| **BA-T059** | New export job/region | Destination registry mismatch |
| **BA-T060** | External snapshot share with no restore event | Share confirmed, restore unknown |
| **BA-T061** | Restore occurs but no plaintext query audit | Restore confirmed, read unknown |
| **BA-T062** | Export file staged but not published | Do not report completed external download |
| **BA-T063** | File download started then aborted | Partial transfer state |
| **BA-T064** | Signed link creation only | No claim recipient downloaded |
| **BA-T065** | Signed URL logged to SIEM | Scanner finds unsafe telemetry |
| **BA-T066** | Export object ACL becomes public-read | Storage exposure alert |
| **BA-T067** | File consists of 20 shards for one job | Group job/manifest coherently |
| **BA-T068** | One ZIP file contains large restricted dataset | Alert on content product/class |
| **BA-T069** | Download by actor not mapped to recipient | Authorization/access review |
| **BA-T070** | Vendor backup copy beyond known scope | Lifecycle/processor coverage gap |
| **BA-T071** | AI model endpoint receives raw CRM despite scoped purpose | Before-model release policy violation |
| **BA-T072** | AI RAG retrieval from different tenant | Tool/data access deny |
| **BA-T073** | Unknown source field appears in export | Schema drift deny/review |
| **BA-T074** | A case subject was deleted but appears in restored file | Deletion reconciliation finding |
| **BA-T075** | Source delete + old vendor CSV still exists | Downstream copy pending, not completed |

### 34.4. Reliability, privacy, incident và operations

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **BA-T076** | Audit source stops emitting | Monitoring-health alert |
| **BA-T077** | Detector queue backlog 30 minutes | Lag/coverage visible |
| **BA-T078** | Rule evaluation throws | Not silently treat as normal |
| **BA-T079** | Malformed event with unknown data class | Quarantine/review, no fail-open |
| **BA-T080** | High-cardinality forged event fields | Bounded state and input validation |
| **BA-T081** | 500 duplicate alerts after replay | Idempotent alert notification |
| **BA-T082** | Alert routing recipient unavailable | Fallback and delivery-failure metric |
| **BA-T083** | Rule update missing test evidence | Deployment gate fails/review |
| **BA-T084** | Approved exception expired | Alerts resume and owner notified |
| **BA-T085** | Benign batch with approved job ref | Triage benign-with-evidence |
| **BA-T086** | No export signal in partial telemetry | Not assert no export occurred |
| **BA-T087** | Operator sees exact subject IDs in public dashboard | Privacy control denies |
| **BA-T088** | Metrics contain customer email label | Reject high-cardinality sensitive label |
| **BA-T089** | SIEM event contains raw phone/email | Redaction/privacy failure |
| **BA-T090** | Incident ticket echoes fake bearer token | Secure evidence workflow |
| **BA-T091** | Alert has small cohort count | Restricted audience/cohort detail review |
| **BA-T092** | Synthetic test accidentally routes production SMS | Network/sandbox guard denies |
| **BA-T093** | Case owner reviews actor anomaly context | Decision includes reason/evidence |
| **BA-T094** | Bulk false-positive on backup job | Scoped tuning, no disabled hard denies |
| **BA-T095** | Bulk confirmed unauthorized read | Incident routing and policy remediation |
| **BA-T096** | File link revoked, download copy remains | Separate downstream copy status |
| **BA-T097** | Vendor ACK deletion but no verification | PENDING/UNVERIFIED not global CLEANED |
| **BA-T098** | Old backup restored with revoked actor | Reconcile permissions before serving |
| **BA-T099** | Test passes only app API, not DB/BI/cloud | Coverage report scoped to app |
| **BA-T100** | Incident closes with unknown vendor copies | `CLOSED_WITH_GAPS` and owner follow-up |

### 34.5. Given–When–Then: burst đúng đối tượng

```text
Given:
  Synthetic support actor S has an active case with 3 subjects.
  A 15-minute sliding window detector is configured.
  The test policy threshold is greater_than 100 distinct subjects.
When:
  S attempts/executes a sequence of reads whose trusted
  source accumulator observes 101 unique synthetic subjects.
Then:
  The actor/purpose/case scope is evaluated independently.
  A review/violation alert is created with safe metadata.
  Unique count semantics and measurement source are recorded.
  No raw subject IDs or contacts enter shared SIEM.
```

### 34.6. Given–When–Then: approved ETL không che vi phạm

```text
Given:
  Approved ETL job J reads weekly shipping aggregate from Tenant A.
  Job J has a specific identity, schema, destination and schedule.
When:
  J begins requesting a new forbidden contact_phone field
  or writing to an unapproved external bucket.
Then:
  Field/destination policy violation is not suppressed
  by high-volume legitimate-job exception.
  Actual source access/export states are recorded separately.
  Rule owner and data owner can inspect safe evidence.
```

### 34.7. Given–When–Then: event lặp và late arrival

```text
Given:
  Logical read event E is published twice due to broker retry.
  Two other reads arrive late but within allowed lateness.
When:
  Detector reprocesses the same event-time window.
Then:
  E contributes once to logical-operation count.
  Actual repeated successful transfers remain separately measured.
  Late events correctly revise the window's result.
  Alert references/notifications are idempotent.
  Decision audit records source completeness and corrections.
```

### 34.8. Given–When–Then: cloud snapshot không có app read

```text
Given:
  Synthetic recovery snapshot contains two test tenants.
  Backup writer is allowed only to approved DR vault/region.
When:
  An operator attempts to share/copy snapshot to external account.
Then:
  Cloud IAM/policy denies if enforcement supports it.
  Control-plane alert records attempted/observed action.
  No SQL row-read count is fabricated from snapshot size.
  Restore/decrypt/downstream access states remain distinct.
```

### 34.9. Given–When–Then: nguồn audit mất

```text
Given:
  API metadata source is expected to emit one event per completed
  read in the controlled test environment.
When:
  The audit publisher is disabled for 20 minutes.
Then:
  Source health/coverage alert fires.
  Bulk report does not show "zero reads".
  Backfill/replay after recovery is deduplicated.
  Incident closure notes unavailable time/path coverage.
```

### 34.10. Coverage checklist của bộ test

- **Source:** API, cache, SQL, exports, object storage, cloud IAM/KMS, BI, CDC, AI và vendor.
- **Semantics:** attempted, allowed, completed, downloaded, restored, deleted.
- **Aggregation:** exact/estimated distinct, windows, timezone, retry, late events.
- **Context:** actor, purpose, tenant, data class, destination, approval.
- **Risks:** short bursts, low-and-slow, distribution, new roles, forbidden field.
- **Privacy:** no raw PII/token in alerts/metrics/logs; secured state/evidence.
- **Operations:** health, backpressure, role drift, rule changes, on-call routing.
- **Closure:** source risk remediation, copies, recovery/deletion and unknowns.

## 35. Bài thực hành: Bulk access alert cho nền tảng Spring Boot đa tenant

**Bối cảnh:** Một nền tảng đơn hàng sử dụng Spring Boot, PostgreSQL, Redis, Kafka CDC, BI/warehouse, object storage và cloud snapshots. Team support chỉ được xem một số đơn theo ticket; analytics có job tổng hợp hàng tuần; vendor support/AI chỉ nhận data product trong scope. Mục tiêu: **phát hiện bulk access bất thường có thể giải thích, không thu thập thêm raw customer data**.

### 35.1. Yêu cầu thực hành

1. Viết inventory về assets/labels/owners/purposes và đường bulk access.
2. Phân biệt `rows_scanned`, `rows_returned`, `subjects_distinct`, `bytes_delivered`, `file_downloaded` và `snapshot_shared`.
3. Chọn 5 nguồn tín hiệu tối thiểu theo threat model.
4. Xác định actor attribution từ human/workload/delegation và tenant scope.
5. Định nghĩa audit event schema không chứa PII/secret/raw SQL params.
6. Viết accepted outcome statuses và missing measurement behavior.
7. Dùng synthetic users/tenants/subjects/exports, không dùng production PII.
8. Tạo 10 normal support reads và 120 synthetic cases trong 15 phút.
9. Tạo một allowed scheduled ETL với profile/approval ref.
10. Tạo một forbidden-field export dưới ngưỡng bulk.
11. Tạo một alternate SQL/COPY result path nằm ngoài app gateway.
12. Mô phỏng cloud snapshot share sang account unapproved.
13. Tạo event duplicates và out-of-order/late arrivals.
14. Xây tumbling và sliding 15m windows, giải thích boundary burst.
15. Xây daily accumulation rule bắt low-and-slow.
16. Thiết kế upper-bound vs exact distinct semantics giữa pages.
17. Xây baseline cho human support và scheduled ETL khác nhau.
18. Thêm cold-start behavior cho service mới.
19. Viết policy YAML rule/threshold/version/owner/exception expiry.
20. Viết SQL query metadata tổng rows trả theo window, không gọi là unique subjects.
21. Viết Spring Boot pseudocode đo safe count ở response.
22. Thiết kế policy hard-deny source-side riêng với anomaly alert.
23. Thiết kế correlation new grant→reads→export→destination.
24. Định nghĩa severity và confidence cho mỗi signal.
25. Test false positive do batch hợp lệ và false negative slow accumulation.
26. Test pagination/cached results/bulk export không bypass coverage.
27. Test no raw PII/tokens trong SIEM, logs, metrics và tickets.
28. Thiết kế detection health cho audit source unavailable.
29. Viết runbook triage/incident/access revoke/recipient copies.
30. Lập retention/deletion/backup controls cho alerts và state.
31. Chọn 30 tests từ BA-T001..BA-T100 với expected/actual evidence.
32. Viết limitations và unverified paths trong report.
33. Đề xuất thay đổi source permissions để ngăn bulk read thật.
34. Phân biệt các kết quả xác minh trong sandbox với production rollout.

### 35.2. Synthetic audit input

```json
[
  {
    "event_ref": "BA-TEST-01",
    "occurred_at": "2026-11-30T09:00:00Z",
    "actor_ref": "SUPPORT-TEST-A",
    "actor_class": "HUMAN_SUPPORT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "operation_ref": "OP-TEST-A01",
    "outcome": "READ_COMPLETED",
    "rows_returned": 4,
    "bytes_delivered": 2048,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  },
  {
    "event_ref": "BA-TEST-02",
    "occurred_at": "2026-11-30T09:08:00Z",
    "actor_ref": "SUPPORT-TEST-A",
    "actor_class": "HUMAN_SUPPORT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "operation_ref": "OP-TEST-A02",
    "outcome": "READ_COMPLETED",
    "rows_returned": 120,
    "bytes_delivered": 64000,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  },
  {
    "event_ref": "BA-TEST-03",
    "occurred_at": "2026-11-30T09:10:00Z",
    "actor_ref": "ETL-TEST-DAILY",
    "actor_class": "SCHEDULED_ANALYTICS",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "weekly_shipping_aggregate_v2",
    "classification_ref": "INTERNAL_AGGREGATE",
    "operation_ref": "JOB-TEST-BATCH-01",
    "outcome": "READ_COMPLETED",
    "rows_returned": 10,
    "bytes_delivered": 1800,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  }
]
```

Không có `subject_ref` từng người, nên dataset trên **không đủ để tính exact distinct subjects across events**. Nó đủ để test **rows_returned_sum**, identity grouping, actor profiles và threshold per-response/rows-sum. Để kiểm thử exact distinct, sử dụng additional restricted test-only accumulator có subject IDs giả; không đem tập identity thật vào SIEM.

### 35.3. Expected outcomes

| Scenario | Kỳ vọng |
|---|---|
| Support A > approved role threshold | Bulk review candidate |
| Support A case mismatch | Authorization violation riêng |
| ETL aggregate inside approved profile | No unnecessary pager |
| ETL requests raw phone | Forbidden-field violation |
| Two same event_ref deliveries | Logical count once |
| Two successful downloads | Transfers count twice |
| Audit source missing | Coverage alert, not “zero reads” |
| Cross-tenant request denied | No data B in response/logs |
| Snapshot copied external | Control-plane review/deny |
| Window unique unknown | Explicit UNKNOWN/upper bound, no exact claim |
| Signed URL leaked into log | Privacy/security test failure |
| Expired export + downstream copy | Access/file/recipient lifecycle separate |

### 35.4. Sample result record

```yaml
test_run_ref: BA-RUN-TEST-20261130-011
scope:
  system: synthetic_spring_boot_order_platform
  actors: [SUPPORT-TEST-A, ETL-TEST-DAILY]
  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  data_products:
    - support_case_projection_v2
    - weekly_shipping_aggregate_v2
  production_data_used: false
rules:
  - SUPPORT_BULK_WINDOW_V3
  - UNAPPROVED_SNAPSHOT_SHARE_V3
results:
  cross_tenant_negative_test: PASS_IN_SYNTHETIC_SCOPE
  support_volume_candidate: PASS_IN_SYNTHETIC_SCOPE
  approved_etl_profile: PASS_IN_SYNTHETIC_SCOPE
  duplicate_event_dedup: PASS_IN_SYNTHETIC_SCOPE
  safe_audit_content: PASS_IN_CONFIGURED_SINKS
pending:
  - actual_vendor_internal_support_audit
  - production_account_snapshot_grant_review
  - historical_external_csv_copies
  - real_workload_baseline_validation
limitations:
  - no_proof_of_zero_exfiltration
  - not_a_global_privacy_compliance_assessment
status: illustrative_only
```

Các giá trị `PASS_IN_SYNTHETIC_SCOPE` là **mẫu format báo cáo**, không phải kết quả test đã chạy. Người thực hành phải tự thay bằng actual evidence.

### 35.5. Câu hỏi phản biện

**Hỏi:** “Query scan 1 triệu rows thì có nghĩa user đã tải 1 triệu records?”

**Đáp:** Không. Query có thể chỉ trả aggregate; phải tách scan/result/transfer semantics và provenance.

**Hỏi:** “Tôi giới hạn mỗi API response 100 records, vậy bulk exfil không thể xảy ra?”

**Đáp:** Không. Caller có thể paginate, dùng identities khác hoặc direct SQL/export. Cần permission và cumulative monitoring.

**Hỏi:** “Điều tra bằng cách gửi full customer CSV cho SOC có nhanh hơn không?”

**Đáp:** Có thể dễ nhìn hơn nhưng tạo bản sao nhạy cảm mới và tăng risk. Ưu tiên metadata, restricted evidence vault và least-privilege review.

**Hỏi:** “Có thể suppress backup job 2 TB vì đêm nào cũng chạy?”

**Đáp:** Có thể giảm pager noise **trong approved job/region/destination envelope**, nhưng vẫn audit volume và alert nếu permissions, data class hoặc destination đổi.

**Hỏi:** “Một alert high severity có chứng minh nhân viên cố ý lấy dữ liệu không?”

**Đáp:** Không. Severity mô tả potential impact/urgency, không kết luận ý định; cần triage/actual evidence/human review.

**Hỏi:** “Không có event KMS decrypt nên chắc snapshot chưa bị đọc?”

**Đáp:** Chưa thể kết luận nếu nguồn audit thiếu, decrypt có cơ chế cache/semantics khác hoặc có restore path không quan sát. Chỉ nêu điều được nguồn xác minh.

### 35.6. Rubric

| Tiêu chí | Đạt khi |
|---|---|
| Data inventory | Assets, classification, purposes và paths rõ |
| Measurement | Scan/returned/distinct/bytes/download semantics chính xác |
| Audit privacy | Không raw PII/secret trong shared telemetry |
| Identity | Grouping theo trusted actor/tenant/job |
| Window | Event-time, dedup, lateness, cumulative scope |
| Threshold | Context-aware, hard deny riêng |
| False positives | Approved batch có evidence/limited exception |
| False negatives | Low-and-slow, alt paths, missing sources test |
| Correlation | IAM→query→export→destination có lineage/uncertainty |
| Incident | Runbook và downstream copies, không phóng đại |
| Operations | Health, backpressure, alert delivery |
| Reporting | PASS/FAIL/UNVERIFIED và caveats đúng scope |

## 36. Những sai lầm thường gặp với Bulk access alert

| Sai lầm | Vấn đề | Cách làm đúng hơn |
|---|---|---|
| “1000 rows = incident mọi nơi.” | Không xét role/data/purpose | Context-sensitive policy |
| “Bulk alert đồng nghĩa data exfil.” | Detection ≠ proof of transfer | Separate evidence states |
| “Query scan nhiều = user thấy nhiều.” | Aggregate result có thể nhỏ | Scan vs returned metrics |
| “API 200 nghĩa client đã nhận mọi bytes.” | Streaming/abort/partial | Transport outcome tracking |
| “Chặn nút Export là chặn bulk access.” | SQL/BI/API/backup còn | Inventory all paths |
| “LIMIT 100/query chặn trích xuất.” | Repeated pagination | Cumulative/access authorization |
| “DB audit đủ cho mọi reads.” | Cache/API/file/vendor bypass | Multi-layer instrumentation |
| “Không có SQL log thì không đọc dữ liệu.” | Cloud snapshots/restore | Control-plane audit |
| “COPY TO server file bị cấm là đủ.” | STDOUT/client COPY/JDBC | Source permission and export controls |
| “Read-only role không thể gây data leak.” | Có thể copy/download | Purpose/field/recipient controls |
| “Bật RLS là mọi role được bảo vệ.” | Owner/bypass/view semantics | Actual effective-role tests |
| “Đếm `COUNT(*)` audit là số khách unique.” | Retry/pages/joins | Trusted distinct semantics |
| “Cộng distinct-per-page ra distinct toàn window.” | Overlap | Unique accumulator or upper bound |
| “Không có field row_count nghĩa row_count=0.” | Missing measurement | UNKNOWN and coverage alarm |
| “Request denied là record đã lộ.” | Attempt vs result | Outcome-specific counts |
| “Object GET nghĩa file đã được forward.” | Download/use khác | Scoped claim, recipient review |
| “Snapshot shared chứng minh plaintext đã được đọc.” | Restore/decrypt unknown | Control-plane states |
| “KMS decrypt count là customer row count.” | Key operation semantics khác | Context-aware correlation |
| “Signed URL hết hạn nghĩa file đã xóa.” | Downloaded copies remain | File/copy lifecycle |
| “Có DLP alert là chắc chắn leak.” | False positives/inference | Evidence-based triage |
| “Không có DLP alert là chắc chắn không leak.” | Coverage gaps | Multiple layers |
| “BI chart aggregate nên CSV underlying cũng safe.” | Different output scope | Server release gate |
| “AI agent làm theo prompt, không cần tool auth.” | Tool có thể đọc raw data | Scoped server authorization |
| “Log raw response giúp SOC.” | Tạo kho PII mới | Metadata-only audit |
| “Metrics theo customer email hữu ích.” | Privacy/high cardinality | Bounded labels |
| “Một SIEM dashboard đủ để chứng minh coverage.” | Vendor/internal/alt paths | Coverage map |
| “Tumbling windows bắt mọi bursts.” | Boundary split | Sliding/multi-window |
| “Không cần event-time vì log đến theo thứ tự.” | Late/replay/clock skew | Event-time/watermark |
| “Repeated events = repeated data reads.” | Broker duplicates | Idempotent event IDs |
| “Mọi retry nên dedup khỏi bytes delivered.” | Real repeated transfer exists | Separate logical/transfer metrics |
| “Một role/tenant cần một threshold chung.” | Scale/baseline khác | Contextual profiles |
| “Model anomaly score là xác suất tấn công.” | Calibration/ground truth không rõ | Explainable score + review |
| “Dùng lịch sử đã bị lạm dụng làm baseline sạch.” | Baseline poisoning | Independent guardrails |
| “Service mới không có baseline thì bỏ qua.” | Cold start | Initial role limits |
| “Backup legitimate thì tắt mọi alert cho role.” | New recipient/field violations | Narrow expiry-bound exception |
| “Tuning chỉ cần tăng threshold.” | Có thể che true positives | Replay synthetic regressions |
| “Tạo alert high severity thì phải tự lock production.” | Operational harm | Risk-based approved response |
| “Alert bị false positive thì không cần record.” | Tuning evidence mất | Benign-with-evidence state |
| “Không có alert trong sự cố nghĩa không có reads.” | Sensor có thể chết | Source health monitoring |
| “Lưu subject ID vô hạn để debug.” | Privacy/retention risk | Scoped TTL/state |
| “SIEM admin nên xem mọi customer rows.” | Unnecessary data | RBAC and evidence vault |
| “Mọi employee anomaly đều là cố ý.” | Bias/legitimate context | Human reviewer/process |
| “Đã revoke token là dữ liệu bên vendor biến mất.” | Copies persist | Recipient/deletion review |
| “Xóa source DB là xóa export files.” | Derived copies outside source | Downstream lineage |
| “Một synthetic test pass nghĩa coverage production 100%.” | Different identities/paths/config | Scoped evidence |
| “Rule text YAML tự enforce.” | Needs engine/config/runtime | Integration tests |
| “Change threshold không cần review.” | Can disable detection | Versioned change control |
| “Không có owner cho detection rule cũng ổn.” | No recertification/tuning | Rule governance |
| “Dùng full production PII để replay incident.” | Re-disclosure | Synthetic/test-safe fixtures |
| “Report ghi CLOSED là không còn unknowns.” | State may retain gaps | CLOSED_WITH_GAPS |
| “Backup/restore copies đều ở source region.” | Region/role drift | Actual copy graph |
| “Không thấy external access nghĩa không có external data.” | Visibility limits | UNVERIFIED recipients |

## 37. Vận hành: trách nhiệm, chất lượng cảnh báo và cải tiến liên tục

### 37.1. Phân định vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Data classes, approved purposes, legitimate batch context |
| Application/API owner | Event schema và source-side access enforcement |
| Database platform | Query privileges, SQL audit, result/export metrics |
| Cloud security | Snapshot, restore, KMS, storage audit |
| Security operations (SOC) | Rules, detection monitoring, triage và escalation |
| Privacy/data governance | Scope privacy của audit/retention/rights |
| Vendor manager | SaaS/subprocessor access & assurances |
| Incident commander | Coordinate containment, evidence, notifications |
| Monitoring platform owner | Event reliability, state TTL, alert routing và SLIs |
| QA/security testing | Synthetic regression scenarios và coverage |

Role matrix là gợi ý phân trách nhiệm; team có thể kiêm nhiệm nhưng cần rõ **ai phê duyệt, ai thực thi, ai kiểm tra**.

### 37.2. Quality signals

Đánh giá:
- Precision trên tập alerts đã triage có evidence.
- Recall trên **labeled synthetic attack scenarios**, không coi đó là production recall tuyệt đối.
- False positives theo actor class/data product.
- Detection delay theo source.
- Unknown/missing source coverage.
- Time to triage and containment.
- Rate of legitimate jobs không bị chặn sai.
- Count of overdue exceptions/uncertified grants.
- Privacy-safe event compliance.
- Incident evidence quality.

### 37.3. Không dùng một KPI thay hoàn toàn đánh giá security

Một detector có false-positive rate thấp do chỉ cảnh báo khi 1 triệu rows có thể bỏ qua all smaller exfil. Một detector có recall 100% trên 10 synthetic scenarios vẫn có unknown production paths. Báo cáo nên có **coverage matrix, severity and tradeoffs**, không khoe một số duy nhất.

### 37.4. Rule review cadence

Đặt cadence theo risk/velocity của hệ, và event-driven triggers:
- New connector/SaaS/AI model.
- Data class/field thêm.
- IAM/KMS role changes.
- New export or snapshot path.
- Source audit sampling changed.
- Incident/false-negative findings.
- Tenant/workload scale changes.
- ETL schedule and release changes.
- Data retention/legal hold changes.

Không cần đặt cùng một chu kỳ cho mọi asset; cần có **owner và evidence**.

### 37.5. Human-in-the-loop

SOC/owner có thể xác minh xem bulk access hợp mục đích hay không. Với alert liên quan nhân viên, xem context/ticket và cần process công bằng phù hợp; không tự dùng detector để đánh giá động cơ/nhân sự.

### 37.6. Retire rules có kiểm soát

Nếu endpoint bị bỏ, không chỉ xóa rule rồi quên historical copies. Đánh giá replacements, data flow changes, old SIEM indexes/alerts và retention; sau đó ghi control coverage mới.

## 38. Lộ trình triển khai Bulk access alert

### 38.1. Giai đoạn 0 — Inventory/requirements

- Thu thập danh mục data products/classes/purposes.
- Liệt kê actor classes, service identities và processors.
- Xác định đường data access: API, DB, BI, CDC, AI, cloud snapshot.
- Định nghĩa nghĩa vụ security/privacy và risk appetite.
- Phân loại hard authorization violations và behavioral anomalies.
- Tạo coverage matrix/các nguồn UNKNOWN.
- Chọn owner/SOC/on-call.

### 38.2. Giai đoạn 1 — Audit schema và nguồn dữ liệu

- Thiết kế event metadata minimal, schema version.
- Phân biệt attempted/allowed/completed/downloaded/restore.
- Chọn metrics exact/estimated/unavailable.
- Dedupe event ID và logical vs transfer operations.
- Secure ingestion, access to audit store, retention TTL.
- Source health/cross-source correlation refs.
- Không gắn raw subject IDs/SQL bind values vào SIEM.

### 38.3. Giai đoạn 2 — Detector cơ bản

- Hard-deny/forbidden-field alerts.
- Absolute bulk threshold theo sensitive data class.
- Sliding and daily accumulation windows.
- Actor/tenant/data product grouping.
- New destination/privilege/snapshot rules.
- Approved job/exception registry.
- Safe alert content and rule versioning.
- On-call routing/state machine.

### 38.4. Giai đoạn 3 — Synthetic shadow testing

- Normal human support/ETL patterns.
- Burst crossing tumbling boundary.
- Low-and-slow across day.
- Retry, cache, SQL/BI export alternatives.
- New KMS grants/snapshot copy.
- Unknown sensitive field and data product.
- Log source missing/late events.
- No real credentials/customer PII in tests.
- Review false positives/false negatives/measurement quality.

### 38.5. Giai đoạn 4 — Controlled production rollout

- Deploy chỉ cho subset data products/actors được review.
- Validate runtime audit semantics and latency.
- Compare observed against approved job schedule.
- Tuning dựa evidence, không tạo wildcard allowlist.
- Add SOC runbook và case queue.
- Verify source permissions/response field allowlist.
- Add cloud control-plane/BI/CDC/AI telemetry.
- Quản trị rollback và dashboard coverage.

### 38.6. Giai đoạn 5 — Mature correlation và governance

- Versioned baselines per workload.
- Identity/role/processor parent attribution.
- Privilege→query→export→recipient correlations.
- DR/retention/correction/delete flows.
- Incident exercises, vendor/subprocessor copy review.
- Auditor access restrictions and audit-of-audit.
- Rule recertification and source health SLOs.
- Continuous synthetic regression on changes.

### 38.7. Definition of Done

Một bulk access alert control chỉ nên được ghi “đạt trong scope” khi:

1. Định nghĩa threat/data scope rõ.
2. Data catalog/classification/purpose liên kết với detector.
3. Access event schema tối thiểu và trusted identity.
4. Measurement semantics và missing fields được ghi rõ.
5. Có event-time windows/dedup/lateness/cumulative tests.
6. Hard policy violations không bị suppression.
7. Legitimate batch được xử lý theo approved job envelope.
8. Các đường SQL/API/export/BI/cloud/AI thuộc scope đã instrument.
9. Telemetry health và alert routing đã kiểm chứng.
10. Privacy-safe logs/evidence/retention/access controls.
11. Synthetic positive/negative tests pass trên code/config versions hiện hành.
12. Incident runbook và closure states phân biệt read/export/copies.
13. Unknown vendor/offline paths được công bố.
14. Tuning/rollback/recertification có owner.

Không coi mục tiêu này là chứng nhận ngăn mọi exfil, báo cáo pháp lý toàn diện hoặc bằng chứng mọi vendor copy đã biến mất.

## 39. Checklist triển khai và kiểm tra Bulk access alert

### 39.1. Mục đích, phân loại và nguồn

- [ ] Xác định business/security purpose và data assets/classification.
- [ ] Có owner/data product/tenant boundaries và retention labels.
- [ ] Phân biệt đọc, quét query, trả response, export, copy, restore.
- [ ] Có inventory API/pagination/cache/streaming paths.
- [ ] Có inventory JDBC/SQL/COPY/pg_dump và privileged SQL roles.
- [ ] Có BI/notebook/warehouse underlying/export paths.
- [ ] Có CDC/backfill/ETL snapshot/consumer/DLQ coverage.
- [ ] Có cloud snapshot/share/restore/KMS/resource policy events.
- [ ] Có SaaS processor/AI tools/support impersonation paths.
- [ ] Không tự coi missing vendor telemetry là zero access.
- [ ] Audit source sampling/availability/versions được biết.
- [ ] Classification/purpose metadata lấy từ trusted registry.
- [ ] Unknown data class không được fail-open.

### 39.2. Audit event và quyền riêng tư

- [ ] Safe event schema có actor/action/asset/class/purpose/outcome.
- [ ] Có source event time và observed time UTC.
- [ ] Có event_ref, operation_ref, attempt_ref khi cần dedup.
- [ ] Có actor parent/delegated context có thẩm quyền.
- [ ] Có tenant/job/recipient/location refs nếu phù hợp.
- [ ] Có measurement_quality EXACT/ESTIMATED/UNKNOWN.
- [ ] Rows scanned vs returned vs distinct khác semantics.
- [ ] Không log full customer response/query literals/raw SQL binds.
- [ ] Không log API key/token/cookies/signed URLs.
- [ ] Không gắn subject/email vào metric labels.
- [ ] Distinct-state subject refs được hạn quyền/TTL nếu phải giữ.
- [ ] Alert/case/evidence store có RBAC và audit-of-audit.
- [ ] Retention/delete/hold được định nghĩa cho telemetry.
- [ ] Collector/vendor/subprocessor locations được review.
- [ ] Alert không đính kèm raw PII để analyst xem nhanh.

### 39.3. Aggregation, thresholds và logic

- [ ] Có tumbling/sliding window semantics đúng.
- [ ] Có cửa sổ tích lũy dài cho low-and-slow.
- [ ] Có watermark/allowed lateness và xử lý corrections.
- [ ] Có dedup transport, không xóa repeated real transfers.
- [ ] Distinct subjects không bị tính bằng sum per-page distinct như exact.
- [ ] Có memory/state TTL/quota/backpressure.
- [ ] Có cold-start handling cho service mới.
- [ ] Baseline theo role/workload/data product/tenant phù hợp.
- [ ] Có absolute guardrail cho sensitive paths.
- [ ] Không dùng anomaly score làm xác suất tấn công nếu chưa calibrate.
- [ ] Hard-deny policy khác anomaly detector.
- [ ] Allowed batch exception có actor/job/purpose/asset/destination/TTL.
- [ ] Không có wildcard “ignore all alerts” không expiry.
- [ ] Rule conflicts/precedence được test.
- [ ] Rule/threshold/baseline change được review và versioned.
- [ ] Có replay synthetic tests trước rollout.

### 39.4. Exports, IAM và destination

- [ ] Per-request limit không bị coi là cumulative exfil protection.
- [ ] CSV/Parquet/downloads có approved release and destination checks.
- [ ] Snapshot share/copy/restore có distinct alert logic.
- [ ] KMS grants/role trust changes được theo dõi.
- [ ] Object ACL/public access/region drift được alert.
- [ ] Download started, completed và partial khác nhau.
- [ ] Signed link expiry khác object deletion.
- [ ] Vendor downloaded copies được theo dõi theo policy.
- [ ] Source deletion/correction đến downstream copy workflows.
- [ ] Backup/restore old data phải replay deletion/role ledger.
- [ ] Không auto xóa critical DR snapshots chỉ vì volume alert.
- [ ] Privileged service identity grants được recertify.

### 39.5. Triage, incident và operations

- [ ] SOC runbook xác minh event source/quality trước khi kết luận.
- [ ] Actor identity/case/job/purpose được review.
- [ ] Severity và confidence được tách.
- [ ] Monitoring coverage gaps đi vào case.
- [ ] Alert grouping không suppress new forbidden actions.
- [ ] Incident states phân biệt attempted/read/export/download/shared.
- [ ] Containment dựa actual risk/authorization, tránh availability harm.
- [ ] Evidence vault không tự trở thành PII copy không kiểm soát.
- [ ] Vendor/subprocessor copies có VERIFIED/PENDING/UNKNOWN riêng.
- [ ] Incident closure không phóng đại từ one source.
- [ ] Alert source health/ingestion lag/backpressure được monitor.
- [ ] On-call notification delivery failures được phát hiện.
- [ ] Human employee monitoring có review process phù hợp.
- [ ] Có post-incident detector improvement và source permission fixes.
- [ ] Rule owner/threshold/exception recertification định kỳ.
- [ ] Có tests từ BA-T001..BA-T100 trong scope phù hợp.
- [ ] Test dùng synthetic fixtures, no production PII.
- [ ] Báo cáo đúng giới hạn của hệ đang được giám sát.

## 40. Tổng kết: Bulk alert cần đúng ngữ cảnh, đúng phép đo và đúng bằng chứng

Hãy dùng sáu câu hỏi khi thiết kế **Bulk access alert**:

1. **Who/Why:** Actor người, service, support, vendor hay AI tool nào đang truy cập theo purpose/case/approval nào?
2. **What:** Data product, classification, tenant, subject, field và source business boundaries là gì?
3. **How much:** Phép đo là query scanned rows, result rows, unique subjects, bytes, requests, files hay snapshot actions? Nó exact, estimated hay unavailable?
4. **When/Where:** Window event-time, schedule, destination, region và processor nào? Có low-and-slow, retry, late arrival hoặc alternative path không?
5. **What happened:** Đây là attempted request, policy decision, completed read, created export, file download, snapshot share hay access ngoài scope đã được xác minh?
6. **What next:** Cần alert/triage/revoke/quarantine, privacy review, copy remediation, tuning hoặc nâng coverage nào; bằng chứng và unknowns có được ghi rõ không?

**Ghi nhớ:** **Bulk access alert không phải “nếu COUNT > N thì dữ liệu đã bị đánh cắp”.** Một hệ thống đáng tin phải **giới hạn quyền và dữ liệu ở nguồn**, thu **audit metadata tối thiểu**, theo dõi **identity–purpose–tenant–data class–time window–destination**, phân biệt **rows scanned, rows returned, distinct subjects và actual exports**, biết điều chỉnh **legitimate ETL/backup** mà không suppress các violation, và kiểm soát **API, SQL, BI, CDC, cloud snapshot, SaaS, AI** bằng nhiều lớp evidence. Cảnh báo giúp phát hiện hành vi cần xem xét; **quyết định về vi phạm, data exposure và xóa bản sao** chỉ được đưa ra theo những gì thực sự đã xác minh. Không để chính việc giám sát làm phát sinh thêm kho raw PII, secrets hoặc bản sao dữ liệu ngoài mục đích của module.











