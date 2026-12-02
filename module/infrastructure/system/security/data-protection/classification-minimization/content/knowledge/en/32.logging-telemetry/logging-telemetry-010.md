# Log access review: rà soát quyền truy cập log và telemetry theo mục đích sử dụng

**Log access review** là quy trình **kiểm kê, xác minh, đánh giá và điều chỉnh quyền thực tế của con người, dịch vụ và bên thứ ba đối với log, trace, metric, audit event cùng các bản sao dẫn xuất**. Mục đích là bảo đảm **chỉ đúng chủ thể có nhu cầu công việc, trong đúng phạm vi hệ thống–tenant–thời gian–trường dữ liệu–hành động, mới được xem, truy vấn, xuất hoặc quản trị dữ liệu quan sát**; đồng thời ghi nhận bằng chứng về việc cấp, sử dụng, thay đổi và thu hồi quyền.

Bài thuộc chương **Logging và telemetry** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng đến **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích và phạm vi chia sẻ; thực hành **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Một hệ thống có thể bảo vệ bảng khách hàng rất tốt nhưng vẫn rò thông tin qua `request.body`, `Authorization` header, query string, SQL bind parameters, APM spans, alert payload hoặc bản export log của nhân viên hỗ trợ. Vì vậy **log cũng là một data asset có owner, classification, retention, purpose và access lifecycle**.

> **Nguyên tắc:** Quyền xem dashboard **không tự là quyền xem raw log**, quyền điều tra một incident **không tự là quyền export toàn bộ tenant**, và quyền vận hành logging infrastructure **không tự là quyền đọc nội dung mọi log**. Không có log event về truy cập **không chứng minh** chưa ai đọc nếu đường truy cập chưa được ghi nhận.

**Mục tiêu học tập:** Người học có thể lập inventory log và đường dẫn sao chép; phân loại dữ liệu nhạy cảm trong log; xây ma trận principal–purpose–action–scope; tính effective permissions từ IAM, groups, service roles và platform features; lập chu kỳ access review định kỳ và theo sự kiện; sử dụng JIT, break-glass và separation of duties; kiểm quyền query/export/delete, masking và redaction; bảo vệ audit về việc xem log; xử lý finding, revoke, retention/hold và recovery; thiết kế policy, pseudocode Java, mẫu SQL, test case, KPI, tabletop, case study và checklist.

**Giới hạn:** Mọi cấu trúc policy, thời hạn, tần suất review, schema, log mẫu, quyền giả định và các ví dụ về cloud, Kubernetes, Java, SQL, SIEM trong bài mang tính minh họa. Quyền và log visibility thực tế phụ thuộc phiên bản, license, backend, cấu hình nhà cung cấp và tổ chức. Không dùng mẫu này như tuyên bố một sản phẩm đã tự hỗ trợ đầy đủ tenant/field-level security hoặc audit của mọi truy vấn. Những mốc giữ log/điều tra phải theo retention và nghĩa vụ áp dụng được phê duyệt, không suy thành quy định pháp lý chung.

## 1. Log access review giải quyết vấn đề nào?

Log thường được xem là “dữ liệu kỹ thuật” nhưng có thể chứa:

- **Định danh:** user ID, email, IP address, device ID, cookie/session references, địa chỉ mạng hay tên file chứa tên khách.
- **Dữ liệu giao dịch:** order reference, invoice ID, amount, shipping destination hoặc payment reference.
- **Bí mật:** bearer token, API key, password, private key, signed URL, session cookie hoặc authorization headers.
- **Nội dung nhạy cảm:** request/response body, support note, database exception, OCR text, document snippets.
- **Thông tin vận hành:** network topology, host names, internal endpoints, database names, query patterns, security control outcomes.
- **Dữ liệu liên kết:** trace ID, correlation ID, tenant ID và event timestamps có thể được join để tái nhận diện dù một trường đơn lẻ trông vô hại.

Nếu bất cứ nhân viên có quyền `read-only viewer` trong observability platform đều có thể tìm theo email và xuất CSV toàn bộ log production trong một năm, đó là **quyền rộng hơn nhu cầu phổ biến**. Kể cả log đã “masked” trên dashboard, người có quyền gọi search API hoặc object bucket gốc vẫn có thể đọc bản raw.

### Bốn câu hỏi chính

1. **Ai có quyền?** User, group, service account, workload identity, vendor, support/admin, break-glass role?
2. **Có thể làm gì?** List, search, read raw, filter, correlate, decrypt, export, share, create alert, change retention, delete, alter audit, manage IAM?
3. **Trên dữ liệu nào?** Production/staging, region, tenant, log group, index, time window, source service, record/category/field?
4. **Vì sao và tới khi nào?** Incident, on-call, troubleshooting, compliance, legal hold, approved audit, quyền thường trực hay JIT?

**Access review là kiểm tra quyền được cấp và quyền hiệu lực**, không đơn thuần thống kê số lượt mở dashboard. Một principal có quyền đọc nhưng chưa sử dụng vẫn là khả năng rò dữ liệu; một user dùng log hợp lệ hôm qua không tự chứng minh họ vẫn cần quyền ngày mai.

## 2. Phân biệt log access review với các hoạt động tương tự

| Hoạt động | Câu hỏi cần giải | Không thay thế được |
| --- | --- | --- |
| **Log access review** | Quyền thực tế của actor với log có còn phù hợp purpose/scope không? | Không tự phát hiện mọi payload PII bị log sai. |
| **Log content discovery/DLP** | Log đang chứa field/category nhạy cảm ngoài policy không? | Không tự thu hẹp IAM hoặc group thừa quyền. |
| **Log access auditing** | Actor nào đã xem/query/export/đổi quyền, lúc nào? | Không tự xác định grant còn hợp lý hay phải revoke. |
| **Security incident investigation** | Một activity có liên quan sự cố cần điều tra không? | Không cho investigator quyền thường trực vô hạn. |
| **Retention review** | Log còn cần lưu và được phép giữ tới khi nào? | Không tự giải quyết viewer/export permissions. |
| **Data minimization review** | Có thể bỏ field/raw payload ngay từ producer không? | Không tự bảo vệ existing log copies đã lưu. |
| **Credential/secret review** | Token/keys được xử lý đúng không? | Không tự xác minh quyền của người dùng tới SIEM/log bucket. |
| **Access certification/attestation** | Owner xác nhận grant đúng hay cần bỏ? | Nếu chỉ tick approve mà không kiểm effective permissions thì không đủ. |

**Cần phối hợp cả nội dung và quyền.** Log không nên lưu password từ đầu; nhưng nếu đã ghi secret, thu hẹp viewer role vẫn chưa đủ: cần xử lý secret exposure theo thẩm quyền, ngừng producer và review các bản sao theo retention/hold.

## 3. Phân loại log và telemetry theo mức độ nhạy cảm

Đặt `PUBLIC` cho mọi log “vì hệ thống chỉ dùng nội bộ” là nguy hiểm. Classification phải theo **nội dung thực, nguồn, purpose và khả năng liên kết**.

| Loại telemetry | Ví dụ | Rủi ro khi cấp quyền rộng |
| --- | --- | --- |
| **Application access log** | Endpoint, status, user/tenant ref, IP. | Correlation theo cá nhân và hành vi, URL chứa query string. |
| **Business event log** | Order state, payment reference, device state. | Tiết lộ giao dịch/khách hàng và hoạt động kinh doanh. |
| **Security audit log** | Privilege grants, login failures, sensitive field access. | Tiết lộ phương pháp phòng thủ, danh tính, mục tiêu điều tra. |
| **Distributed trace/APM** | Span attributes, headers, SQL statement, exception. | Request content, token, internal architecture. |
| **Database log/audit** | SQL literals/bind values, slow queries, CDC errors. | Dữ liệu hồ sơ bị nhân vào log dù bảng đã bảo vệ. |
| **Infrastructure log** | Host/Kubernetes events, paths, environment details. | Secret config, topology, pod names mang tenant info. |
| **Metrics/labels** | Request count theo user/email, high-cardinality tags. | Metric label có thể là dữ liệu cá nhân và được export. |
| **DLP/SIEM alert** | Matched snippets, affected records, investigator notes. | Bản sao PII/secret mới trong case system. |
| **Network/proxy log** | Full URL, remote IP, path và user agent. | Bearer query token hoặc thông tin hành vi. |
| **Support diagnostic bundle** | Crash dump, logs, traces, config snapshot. | Đóng gói rất nhiều dữ liệu không phục vụ ticket. |

### Classification cho một log stream

Một log stream có thể được phân loại theo **mức bảo vệ cao nhất của field mà nó thực sự mang**, kết hợp **ngữ cảnh và thời gian**. Dữ liệu đã redact có thể giảm exposure nhưng không tự biến stream thành public: timestamp, user ref và business event có thể vẫn nhạy cảm.

**Label của producer không phải dữ liệu tin cậy tuyệt đối**. Nếu ứng dụng gắn label INTERNAL nhưng log chứa bearer token, scanner/owner phải ghi finding và xử lý; không cho phép role rộng đọc vì nhãn chưa cập nhật.

## 4. Data inventory: log tồn tại ở những đâu?

Bản log đầu tiên thường là **chỉ một** trong các bản được lưu.

| Lớp | Nguồn hoặc bản sao | Quyền cần kiểm |
| --- | --- | --- |
| **Producer** | Spring Boot logger, web proxy, DB audit, Kubernetes stdout. | Source config, logging levels, redaction/filter. |
| **Collector/agent** | Fluent Bit, OTel Collector, sidecar, node daemon. | Read container logs, buffering, credential, egress. |
| **Transport/queue** | Broker, ingest API, DLQ, retry queue. | Topics/consumer groups, payload retention và export. |
| **Processing** | Parsing, enrichment, sampling, redaction pipeline. | Rule config, raw-buffer access, error payload. |
| **Hot index** | SIEM/search/log platform, APM backend. | Query, field-level access, tenant/data space. |
| **Warm/cold archive** | Object bucket, managed archive, immutable storage. | List/Get/Restore/Export/Delete versions, IAM/KMS. |
| **Derived output** | Dashboards, saved searches, scheduled reports, CSV/PDF. | Shared permissions, recipients, expiry và offline copies. |
| **Alert/case system** | DLP findings, on-call alert, incident notes. | Matched snippets, notifications, external integrations. |
| **Backup/replica** | Cross-region log copy, snapshots, DR recovery point. | Secondary access path, key and retention. |
| **Non-production** | Test replay, staging, developer laptop bundle. | Synthetic default, approved exceptions và cleanup. |

**Một SIEM role bị revoke không thu hồi file CSV đã xuất từ SIEM**. Access review phải xem cả **saved dashboards, scheduled deliveries, object archives, integrations, support bundles và shared links**.

### Data map cần metadata tối thiểu

```yaml
telemetry_asset:
  asset_ref: service_checkout_prod_logs
  owner_ref: checkout_observability_owner
  classification: CONFIDENTIAL
  expected_data_categories:
    - OPERATIONAL_EVENT
    - ACCOUNT_REFERENCE
  prohibited_payload_categories:
    - PASSWORD_OR_ACTIVE_SECRET
    - FULL_PAYMENT_CREDENTIAL
    - RAW_REQUEST_BODY
  purpose_refs:
    - SERVICE_TROUBLESHOOTING
    - SECURITY_INVESTIGATION
  environments:
    - production
  storage_targets:
    - scoped_search_index
    - restricted_archive
  retention_ref: approved_log_schedule
  access_policy_ref: checkout_log_read_policy_v4
```

Đây là **catalog minh họa**. Không tin `prohibited_payload_categories` nghĩa là stream sạch nếu chưa kiểm producer/ingest coverage. Các opaque IDs trong catalog vẫn cần bảo vệ quyền liên kết và retention.

## 5. “Có thể truy cập” phải tính theo effective permissions

Danh sách user trong dashboard không bằng toàn bộ quyền thực tế. Các đường truy cập có thể bao gồm:

- Direct user grants trong log platform.
- Group membership lồng nhau, inherited RBAC, organization-level viewer.
- Service/robot tokens, API keys, integration credentials và workload identities.
- Privileged admins, root, superuser, support staff và delegated access.
- Saved searches, scheduled report owners, shared dashboards, external links.
- Raw log index hoặc object archive ở một tài khoản/cloud khác.
- Restore/snapshot/read replicas hay data warehouse chứa log.
- Cross-tenant access qua role, dynamic index patterns hoặc backend wildcard.
- IAM/KMS grants mở khả năng decrypt mà UI không hiển thị.
- Break-glass roles, temporary grants chưa thu hồi.
- Provider-specific bypass paths, emergency/admin support planes.

**“Read-only” không đồng nghĩa ít rủi ro.** Một quyền `read-all-logs` vẫn cho phép copy nhiều bí mật hoặc PII, dù không thể sửa log. Ngược lại quyền `manage-retention` có thể xóa evidence nhưng có thể không cho phép đọc payload. Mọi action phải được phân biệt.

## 6. Mô hình actor – purpose – resource – action – condition

Một quyết định cấp quyền nên gắn đủ bảy phần:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Actor** | Chủ thể đã xác thực là ai? | On-call engineer, incident investigator, logging agent. |
| **Role/assignment** | Đang thuộc team/ticket/on-call nào? | Checkout on-call đang trực, ticket `INC-DEMO-031`. |
| **Purpose** | Vì sao cần xem? | Troubleshooting production, security incident. |
| **Resource** | Log group, tenant, environment, index, field? | Checkout production logs tenant A. |
| **Action** | Search, view summary, view raw, export, delete, alter retention? | `SEARCH_MASKED` khác `EXPORT_RAW`. |
| **Condition** | Thời gian, approval, severity, device, location, JIT? | Grant hết hiệu lực sau incident window. |
| **Obligations** | Phải redact, giới hạn thời gian, audit, deny export? | No raw token, row/field projection, request-level audit. |

### Ví dụ ma trận theo purpose

| Actor/purpose | Masked application log | Raw request content | Security audit metadata | Export archive |
| --- | --- | --- | --- | --- |
| Checkout on-call, ticket đang hoạt động | Theo service/time window. | **Không mặc định**. | Theo scope được duyệt. | Chỉ qua action riêng. |
| Support agent, ticket khách được giao | Summary có field tối thiểu. | Không. | Không mặc định. | Không. |
| Security incident responder | Theo incident scope. | JIT riêng, nếu thật cần. | Có scope, audit chi tiết. | Restricted evidence workflow. |
| SRE platform | Health/ingest/retention metrics. | Không mặc định. | Metadata vận hành. | Không mặc định. |
| Compliance reviewer | Báo cáo attestation, metadata/aggregate. | Chỉ ngoại lệ đúng căn cứ. | Review có quyền. | Theo approval riêng. |
| Vendor support | Chỉ diagnostic bundle đã giảm dữ liệu. | Không mặc định. | Không mặc định. | Scoped transfer có thời hạn. |
| Collector workload | Ghi/forward nguồn đã duyệt. | Không cần quyền search toàn bộ. | Không cần viewer entitlement. | Không. |
| Backup/DR operator | Restore/copy theo runbook. | Không tự có quyền query raw. | Operative metadata. | Không tự export cho người ngoài. |

**Granularity phụ thuộc backend**: một số sản phẩm không hỗ trợ field-level deny hoặc purpose-bound role. Khi đó cần **tách index/tenant/stream, tạo projection, query gateway** hoặc đưa dữ liệu Restricted vào store riêng, thay vì ghi policy không thể thực thi.

## 7. Các loại quyền cần phân biệt khi review

| Quyền logic | Rủi ro | Kiểm soát phù hợp |
| --- | --- | --- |
| `LIST_LOG_ASSETS` | Lộ tên dịch vụ/tenant và topology. | Giới hạn metadata theo team. |
| `SEARCH_MASKED` | Correlate hoạt động hoặc suy luận từ counts. | Field allowlist, scope, rate/query audit. |
| `VIEW_RAW_EVENT` | Lộ PII, secret, raw payload. | JIT + explicit purpose + restricted review. |
| `SEARCH_BY_SUBJECT` | Tái dựng hành vi cá nhân trên nhiều hệ. | Purpose, query guard, record/tenant authorization. |
| `EXPORT_QUERY_RESULTS` | Tạo bản copy độc lập khó thu hồi. | Approval, recipient, field/time scope, artifact TTL. |
| `CREATE_SCHEDULED_REPORT` | Liên tục gửi dữ liệu ra email/SaaS. | Review recipient/delivery channel và expiry. |
| `SHARE_DASHBOARD` | Lộ query/data sang user/group/tenant khác. | Resource sharing và row/field policies. |
| `MANAGE_INDEX_OR_PIPELINE` | Có thể sửa redaction hoặc routing. | SoD, IaC review và audit. |
| `CHANGE_RETENTION` | Có thể giữ lâu hơn hoặc xóa bằng chứng sớm. | Retention authority, change approval và hold guard. |
| `DELETE_LOGS` | Phá audit/evidence, hoặc xử lý bản thừa. | Narrow scope, legal hold, provider checks. |
| `CHANGE_ACCESS_POLICY` | Có thể tự cấp read-all. | Privileged change, independent review, audit. |
| `DECRYPT_ARCHIVE` | Vượt qua bảo vệ kho log lạnh. | Key policy riêng và grant theo action. |
| `RESTORE_LOG_BACKUP` | Tạo bản raw mới ngoài serving boundary. | Isolated restore + current access policies. |
| `READ_AUDIT_OF_LOG_ACCESS` | Xem hoạt động của investigators và principals. | Scope riêng, không vô hạn cho mọi viewer. |

Cần rà soát cả **quyền “gián tiếp”**. Ví dụ một người không có `VIEW_RAW_EVENT` trong UI nhưng có `GetObject` ở bucket archive và `Decrypt` KMS tương ứng vẫn có thể đọc nội dung raw.

## 8. Kiến trúc áp policy và ghi bằng chứng

```mermaid
flowchart TD
    S["User / support / workload"] --> IAM["Identity + assignment + JIT approval"]
    IAM --> PEP["Log query/export gateway or platform PEP"]
    CAT[("Data map: classification + tenant + owners")] --> PDP["Policy decision"]
    PAP["Versioned policy + review cadence"] --> PDP
    IAM --> PDP
    PDP --> PEP
    PEP --> READ["Scoped search/metadata/field projection"]
    READ --> HOT[("Hot log index")]
    READ --> ARCH[("Archive with separate IAM/KMS")]
    PEP --> EXPORT["Approved scoped export artifact"]
    PEP --> AUD[("Minimal audit of log access")]
    EXPORT --> AUD
    AUD --> DET["Abnormal query/permission/export monitoring"]
    DET --> REV["Independent access reviewer"]
    REV --> FIX["Revoke/reduce/expire + verify"]
    FIX --> IAM
```

- **PAP:** chính sách quyền, owner, approval và version.
- **PIP:** identity, team/ticket, classification, purpose, tenant, data source, resource state.
- **PDP:** quyết định permit/deny/review và obligations.
- **PEP:** nơi thực sự áp quyền, field projection, query limits, export controls và audit.

**Nếu PEP không enforce được mandatory masking/tenant scope, không fallback trả raw log**. Nếu backend thiếu field-level controls, thiết kế boundary khác phù hợp trước khi cấp quyền.

## 9. Trust boundaries trong hệ thống log

Một luồng log có thể vượt nhiều ranh giới:

1. Container/process → node/container log.
2. Node → collector daemonset/sidecar.
3. Collector → broker/API ingest.
4. Ingest → index/search/observability SaaS.
5. Index → dashboard/query result.
6. Index → export artifact hoặc scheduled report.
7. Index/archive → backup/cross-region copy/DR.
8. DLP alert → SIEM case/ticket/email/pager.
9. Raw diagnostic bundle → vendor support.

Tại mỗi điểm, cần hỏi **principal nào có quyền với payload trước và sau khi biến đổi**, ai có thể **tắt redaction, replay event hoặc truy cập buffer tạm**. Một policy chỉ được áp ở dashboard có thể bỏ qua object archive, APIs, collector buffers hoặc integrations.

### Mẫu đường rò

Một Spring Boot exception chứa `Authorization: Bearer ...` được log vào stdout. Collector chuyển raw event vào central index; dashboard đã mask header, nhưng replay bucket ở region B giữ nguyên JSON. Engineer có quyền `GetObject` và key decrypt có thể đọc token dù không có raw-view permission trong UI.

**Khắc phục phải bắt đầu tại producer và pipeline**, đồng thời sửa quyền tại từng bản đang tồn tại. Không coi chỉnh CSS dashboard là giải pháp bảo mật.

## 10. Tối thiểu hóa nội dung log trước khi cấp quyền

Thứ tự ưu tiên thường là:

1. **Không thu/ghi trường không cần:** request body, password, raw token, full payment credential.
2. **Allowlist structured fields:** event type, outcome, service ref, trace ref, tenant ref có mục đích.
3. **Redact/tokenize phù hợp** trước khi log rời process/trust boundary.
4. **Phân luồng nhạy cảm** sang restricted storage và audit stream riêng khi cần.
5. **Mask/omit tại query/response** theo purpose; không để raw payload tới client rồi che bằng UI.
6. **Giới hạn quyền và export** ở storage, index, archive, integrations.
7. **Retention và deletion** theo log class và record purpose.
8. **Review định kỳ** classification/permissions và tình trạng phát sinh dữ liệu thừa.

### Vì sao chỉ mask ở query chưa đủ?

- Raw event có thể nằm trong archive, buffer hoặc DLQ.
- Search/filter theo hidden field có thể tạo **inference oracle**.
- Query API hoặc scheduled export có thể bỏ qua mask UI.
- Credential đã từng xuất hiện trong log có thể cần revoke/rotate theo quyền, không chỉ ẩn.
- Người có quyền backup restore hoặc KMS decrypt có thể thấy raw record.
- Incident evidence có thể đã chép match vào ticket và chat.

**Log access review không sửa được sai lầm thu thập thừa chỉ bằng RBAC**. Cần song song kiểm tra producer/retention và remediation bản sao.

## 11. Log access review không chỉ “recertify” theo quý

Một chu kỳ review có thể kích hoạt theo nhiều nguồn:

| Trigger | Khi nào cần review | Điều cần làm |
| --- | --- | --- |
| **Scheduled review** | Theo risk/cadence được tổ chức phê duyệt. | Kiểm tất cả active grants và exceptions. |
| **User chuyển team/role** | Không còn on-call hoặc sang bộ phận khác. | Giảm quyền production logs, re-approve scope mới. |
| **Offboarding** | User/vendor rời tổ chức/hết hợp đồng. | Revoke direct/group/JIT tokens, scheduled reports, shared links. |
| **Incident closed** | Investigation kết thúc hoặc grant hết purpose. | Expire raw log access, giữ evidence đúng retention. |
| **New log source** | Dịch vụ mới ghi log vào index chung. | Classification, access boundaries, field projection. |
| **Schema/field drift** | Producer thêm header/body hoặc account ID. | Revisit classification, PEP và retention. |
| **Privilege change** | Grant wildcard, admin role, new group inheritance. | Approval và effective permission scan. |
| **New export integration** | Dashboard gửi report tới SaaS/partner. | Recipient, TTL, field scope và external contract review. |
| **Region/account migration** | Index/log archive sang cloud account khác. | IAM/KMS/retention/geo-boundary và viewer reassessment. |
| **Unusual access** | Bulk search/export ngoài giờ hoặc nhiều tenants. | Risk triage, step-up/revoke theo runbook. |
| **Policy/retention update** | Log category đổi mục đích/hold. | Kiểm grants, archives, existing copies và scheduled jobs. |
| **SaaS/vendor change** | Support delegation hoặc integration mới. | Recipients, DPA/contract và vendor visibility review. |

**Không mặc định “mỗi 90 ngày” là chuẩn bắt buộc**. Cadence cần do governance/risk owner đặt cho từng loại quyền, với **review ngay khi có thay đổi quan trọng**; raw security logs và privileged grants có thể cần ngắn hơn viewer aggregate.

## 12. Pre-review: thu thập chứng cứ quyền có thể kiểm toán

Trước khi owner attest, cần một snapshot có ngữ nghĩa rõ:

- Asset/index/log group, region/account/environment, classification/owner.
- Các direct user grants và role assignments.
- Effective inherited groups, nested memberships và conditions.
- Service accounts, API keys, tokens, managed identities và expiry.
- Privileged/admin paths, break-glass grants, vendor delegated access.
- IAM/KMS/storage permissions của archive và backup.
- Dashboard/shared saved search/scheduled export và recipients.
- Approved purpose, incident/change ticket, last used/scope khi có dữ liệu tin cậy.
- Recent access events, query/export volumes và privilege changes.
- Existing exceptions, current holds, retention policy và open findings.
- Data movement/lineage: nơi log được mirror/stream hoặc export.
- Provider capabilities/coverage limitations và những đường chưa quan sát được.

**“Last used = never” không tự nghĩa có thể xóa** với cold DR roles hoặc emergency response accounts. **“Last used recently” cũng không tự nghĩa hợp lệ** nếu account xem dữ liệu ngoài scope. Cần xét purpose và việc thực thi role, không ra quyết định một chiều theo usage.

## 13. Phương pháp review từng grant: xác nhận necessity, scope và duration

Một reviewer có thể đi qua câu hỏi sau:

1. Grant này thuộc **tài khoản/nhóm/service nào**, đã xác minh owner chưa?
2. Người/service còn active và thuộc team/incident/on-call tương ứng không?
3. Có **mục đích được duyệt** cho data category và environment này không?
4. Action có vượt nhu cầu, như `VIEW_RAW`/`EXPORT_ALL` thay vì `SEARCH_MASKED` không?
5. Scope có quá rộng về **tenant, time range, service, region, index pattern, field hoặc recipient** không?
6. Quyền đến từ direct grant, group inheritance, super-admin hay backup/KMS route?
7. Có thể giảm thành **JIT hoặc temporary grant**, thay vì quyền thường trực?
8. Có scheduled exports hoặc external copies cần chấm dứt độc lập không?
9. Quyền có **expiry và recertification owner** rõ ràng không?
10. Sau khi revoke/giảm, có **verification effective access và tác động vận hành** không?
11. Nếu grant giữ lại, reviewer có thể nêu **justification cụ thể và evidence ref** thay vì tick “approve all” không?
12. Những đường access không kiểm tra được đã được ghi **UNKNOWN/coverage gap** chưa?

### Quyết định review

| Decision | Diễn giải |
| --- | --- |
| `APPROVE_SCOPED` | Cần, đúng resource/action/purpose và thời hạn. |
| `REDUCE_SCOPE` | Vẫn cần một phần; giảm field, tenant, time, export hoặc nhóm. |
| `REPLACE_WITH_JIT` | Cần không thường xuyên; tách grant theo ticket/on-call. |
| `REVOKE` | Không còn nhu cầu, principal inactive hoặc quyền không được duyệt. |
| `ESCALATE_REVIEW` | Chưa rõ owner, nhãn, purpose, legacy admin/bypass path. |
| `RESTRICT_PENDING` | Quyền rủi ro cao đang chờ review, hạn chế theo runbook được duyệt. |
| `EXCEPTION_WITH_EXPIRY` | Ngoại lệ có authority, exact scope, reason và ngày đánh giá lại. |
| `UNKNOWN_COVERAGE` | Chưa có chứng cứ effective access đủ; không tự coi compliant. |

**Reviewer approval là quyết định, không phải kỹ thuật thi hành.** Một grant được đánh dấu `REVOKE` chưa hoàn tất tới khi IAM/log platform/KMS/pipeline và các API tokens liên quan được cập nhật và xác minh.

## 14. Effective permissions: phân tích IAM, RBAC, ABAC và quyền kế thừa

Một bảng phân quyền có thể hiển thị người dùng `alice_demo` chỉ có role `SUPPORT_VIEWER`, nhưng người đó còn thuộc group `production-observability` kế thừa quyền `SEARCH_ALL`. Kết luận “least privilege” dựa trên một role trong UI là thiếu.

### Những thành phần cần đánh giá

| Thành phần | Ví dụ | Điểm kiểm |
| --- | --- | --- |
| **Direct grant** | User được cấp `VIEW_LOGS` trên index X. | Approval/purpose, expiry, field mask và scope. |
| **Group inheritance** | Group A là member group B có `EXPORT_LOGS`. | Effective access qua nhiều cấp, membership drift. |
| **ABAC condition** | Grant chỉ khi on-call và ticket còn hiệu lực. | Attribute nguồn tin cậy, runtime enforcement/expiry. |
| **Resource wildcard** | Role `logs:*` hoặc `index-prefix-*`. | Bảng log/tenant/field mới có tự lọt vào wildcard? |
| **Service token** | CI reporter có API key đọc production logs. | TTL/rotation, permission thật, unused tokens. |
| **Backup/storage IAM** | `GetObject` archive + `Decrypt` KMS. | Bypass UI masking/query gateway. |
| **Organization admin** | Privileged operator có quyền quản lý IAM. | Privilege escalation hoặc tự cấp viewer. |
| **External support** | Vendor delegated troubleshooting access. | Contract/region/tenant, session controls và removal. |
| **Shared dashboard** | Viewer khác được xem saved search. | Query thực thi bằng identity nào? Có permission proxy không? |

### Cách tính effective access về mặt ý niệm

```text
effective_permission(actor, action, resource, context) =
    direct_grants
  + inherited_group_and_role_grants
  + delegated_or_service_credentials
  + resource_and_key_permissions
  + admin_or_bypass_capabilities
  - explicit_denies_and_enforced_conditions

review_required =
    effective_permission
    is broader than approved(actor, purpose, action, resource, time)
    OR sufficient coverage evidence is missing
```

Đây là **mô hình kiểm tra**, không phải biểu thức IAM áp dụng cho mọi nền tảng. Một số IAM sử dụng deny precedence, permission boundaries, organization policy, session constraints, resource policy, role chaining hoặc condition logic phức tạp. Reviewer phải dùng **công cụ mô phỏng/kiểm tra effective policy phù hợp provider**, không chỉ phép cộng role.

### Vì sao wildcard đáng nguy hiểm?

Một grant `READ checkout-*` có thể ban đầu chỉ chứa access log đã redacted. Vài tháng sau, developer tạo `checkout-payment-debug` chứa SQL bind values hoặc `Authorization` header. Nếu wildcard tự bao trùm index mới, người dùng cũ có thể thấy dữ liệu mới mà **không có review**. Data classification/asset onboarding phải chặn điều này bằng namespace/allowlist và reapproval khi schema hoặc index phát sinh.

## 15. Segregation of Duties: quyền vận hành logging khác quyền đọc dữ liệu

Một số vai trò có nhiệm vụ quan trọng nhưng không nên cùng một lúc nắm toàn bộ quyền:

| Nhiệm vụ | Quyền cần | Nên tách khỏi |
| --- | --- | --- |
| Logging platform operator | Ingest health, index lifecycle, cluster configuration. | Raw PII search/export mặc định. |
| Data/security analyst | Search/audit scoped, investigation evidence. | IAM grant admin và unreviewed delete. |
| Compliance reviewer | Review grant/retention metadata và attestation. | Tự cấp quyền raw rồi tự duyệt. |
| Privacy/data owner | Xác nhận purpose, log categories, retention. | Tự thay audit bằng chứng khi có điều tra. |
| Key administrator | KMS configuration và grants theo nhiệm vụ. | Mặc định export decrypted log archives. |
| Backup/DR operator | Recovery point và isolated restore. | Đưa bản raw vào test hoặc mở query public. |
| Incident commander | Điều phối/quyết định escalation. | Tự kết luận nghĩa vụ pháp lý hoặc truy cập raw không giới hạn. |
| Service developer | Truy vấn masked logs của service mình. | Truy cập cross-tenant/log toàn tổ chức. |

**Tách nghĩa vụ không có nghĩa operator không bao giờ được mở log.** Trường hợp khẩn cần điều tra có thể cấp quyền **JIT với lý do, scope, người phê duyệt, thời gian và audit**, thay vì viewer role vĩnh viễn. Reviewer có thể có quyền metadata và bản redacted mà không cần plaintext.

## 16. JIT, on-call và break-glass: cấp đủ quyền trong thời gian ngắn

Một engineer trực incident có thể cần truy vấn production logs nhưng không cần quyền raw trong cả năm.

### JIT workflow mẫu

1. Actor đăng nhập bằng identity được xác thực mạnh và có team/on-call assignment hợp lệ.
2. Gửi **access request** gồm incident/ticket ref, asset/log group, tenant, time window, action, field-level need.
3. PDP/owner đánh giá **classification, necessity và những trường ít nhạy cảm hơn** có giải quyết được không.
4. Nếu permit, cấp **scoped, expiring grant** qua IAM/platform PEP.
5. Query/export đi qua audit, rate/volume controls và redaction obligations.
6. Hết TTL hoặc ticket đóng, grant tự hết hiệu lực và được kiểm **revoke propagation**.
7. Owner đánh giá action thực tế và exception sau phiên; không lưu toàn bộ raw results để hậu kiểm.

### Break-glass cần gì?

- Điều kiện kích hoạt và runbook phê duyệt trước, thường cho sự cố nghiêm trọng cần phản ứng.
- Danh tính người dùng và step-up/MFA khi khả thi.
- Quyền đúng action/resource, thời gian tối thiểu; không `READ_ALL_LOGS_FOREVER`.
- Alert tới người giám sát độc lập ngay khi kích hoạt.
- Audit có integrity và không thể bị cùng actor dễ dàng xóa/sửa.
- Post-use review: action có tương xứng, có export không, grant đã hết chưa?
- Phương án **degraded mode** khi IdP/PDP gặp lỗi phải được thiết kế và thử trước, không tự “allow all”.

**Không tin `emergency=true` do API caller hoặc log query tự gửi**. Break-glass cần authoritative workflow và runtime grant được kiểm tra tại PEP.

### Trường hợp cold access

Một tài khoản DR có thể **ít sử dụng nhưng vẫn cần giữ**. Review phải đánh giá recovery purpose, khả năng cấp quyền trong thảm họa, dual control và drill, không tự revoke chỉ vì last-used trống.

## 17. Query access review: nội dung kết quả không phải yếu tố duy nhất

Một người có quyền truy vấn masked logs có thể vẫn suy ra hành vi cá nhân thông qua search counts, filter, sort, error messages và thời gian.

| Đường rủi ro | Ví dụ | Hướng kiểm soát |
| --- | --- | --- |
| **Search by identity** | Query email/người dùng có/không xuất hiện ở ngày cụ thể. | Purpose-bound search, hạn chế actor scope, audit query. |
| **Small group counts** | Aggregate chỉ chứa 1 người/1 tenant hiếm. | Threshold, aggregate review và query limitations. |
| **Time correlation** | Join trace IDs với user sessions và payment events. | Role, purpose và field minimization. |
| **Raw query strings** | URL có `?token=...` hoặc PII. | Không ingest raw query string không cần; redact trước index. |
| **Saved query sharing** | Saved search có query nhạy cảm dùng bởi viewer khác. | Đánh giá ACL, principal thực thi, result export. |
| **Pagination extraction** | Nhiều GET nhỏ để thu full log. | Aggregate volume/rate detection theo subject/tenant. |
| **Errors from unauthorized search** | Khác nhau giữa “not found” và “forbidden”. | Consistent denial semantics, không tiết lộ resource presence. |
| **Field discovery** | User list schema/field names của restricted index. | Scope metadata access, field allowlist. |
| **APM trace linkage** | Trace ref liên kết với raw database params. | Sensitive attributes filtering và access separation. |

**Query audit không nên ghi nguyên văn search string khi nó chứa token/email/PII**, trừ khi đã được đánh giá cụ thể và bảo vệ rất chặt. Thường có thể ghi **query category, resource, purpose, filter types, time window, result count bucket, outcome và opaque query ref**; khi phải giữ raw query vì forensic, dùng restricted evidence boundary riêng.

### Thời gian truy vấn phải bị ràng buộc

Role hỗ trợ một incident hôm nay có thể chỉ cần 2 giờ log của một service. `search last 365 days across all tenants` là scope khác, cần quyền riêng; không để user tự mở rộng `time_from`/`time_to` ngoài grant.

## 18. Export, download và scheduled report là quyền độc lập

**Quyền xem trong phiên** không đồng nghĩa **quyền tạo bản sao tách khỏi hệ thống log**. Một file `logs.csv` trong thư mục Downloads hoặc một báo cáo chạy hằng ngày gửi email ngoài tổ chức có retention, recipient và quyền khác.

### Ma trận hành động

| Hành động | Cần xem xét |
| --- | --- |
| `VIEW_MASKED_LOG` | Purpose, tenant/service/time, field projection, query audit. |
| `VIEW_RAW_LOG` | Exceptional necessity, JIT/approval và evidence boundary. |
| `EXPORT_MASKED_RESULTS` | Query/result scope, recipient, file lifecycle và data contract. |
| `EXPORT_RAW_RESULTS` | Quyền đặc biệt riêng, restricted artifact, audit và recipient binding. |
| `CREATE_SCHEDULED_DELIVERY` | Recipient allowlist, lịch, purpose, expiry và revoke. |
| `SHARE_SAVED_SEARCH` | Người nhận có được xem search text, results và truy cập theo identity nào? |
| `CREATE_SUPPORT_BUNDLE` | Field minimization, secret scan, external vendor contract và TTL. |
| `RESTORE_ARCHIVE_TO_SEARCH` | Bản raw được phục vụ theo chính sách hiện tại, không giữ grant cũ từ snapshot. |

### Export workflow

```mermaid
flowchart TD
    REQ["Request export with ticket + scope"] --> AUTH["Verify actor, purpose and recipient"]
    AUTH --> DEC{"Separate export grant active?"}
    DEC -- "No" --> DENY["Deny / review"]
    DEC -- "Yes" --> QUERY["Apply row/time/field projection"]
    QUERY --> CREATE["Create private artifact with exact version"]
    CREATE --> VAL["Validate contents + classification + recipient"]
    VAL --> ISSUE["Issue expiring scoped download grant"]
    ISSUE --> AUD["Audit outcome, cleanup schedule"]
    AUD --> REM["Revoke/delete under artifact lifecycle"]
```

**Không query raw rồi filter ở frontend**, cũng không gửi result qua email mặc định chỉ vì analyst có quyền dashboard. Một presigned URL hết hạn chỉ chấm dứt một con đường tải; **file đã tải và object gốc không biến mất**.

### Scheduled jobs tạo quyền kéo dài

Khi user offboard, các job có thể vẫn chạy bằng owner token/service token và tiếp tục gửi logs cho mailbox cũ. Access review cần kiểm **job ownership, recipient, token, last success và expiry**, không chỉ role của tài khoản người.

## 19. Audit của việc truy cập log: ai đang xem người xem log?

**Log access audit** nên tạo bằng chứng khi principal:

- Đọc/query logs nhạy cảm, bao gồm truy cập qua APIs/CLI/archives trong phạm vi provider hỗ trợ.
- Export/download/schedule reports hoặc tạo shared searches.
- Cấp/thu hồi IAM, thay group membership hoặc policy.
- Thay log retention, index lifecycle, source redaction, processing pipeline.
- Sử dụng break-glass/JIT, decrypt archive hoặc restore bản log lịch sử.
- Thất bại nhiều lần khi tìm restricted index/tenant.
- Thực hiện bulk query hoặc duy trì scheduled exports ngoài approval.
- Xóa/sửa audit trails hoặc tắt ingestion/collector.
- Truy cập evidence vault của một incident liên quan PII/secret.

### Mẫu audit event tối thiểu

```json
{
  "event_ref": "log_access_demo_072",
  "event_kind": "LOG_QUERY_DECISION",
  "event_time": "2026-11-30T08:30:00Z",
  "actor_ref": "oncall_demo_14",
  "tenant_ref": "tenant_demo",
  "asset_ref": "checkout_prod_logs",
  "action": "SEARCH_MASKED",
  "purpose_ref": "INCIDENT_TROUBLESHOOTING",
  "access_grant_ref": "jit_grant_demo_041",
  "policy_version": 5,
  "query_window_class": "LAST_2_HOURS",
  "field_projection_ref": "safe_event_summary_v3",
  "decision": "PERMIT",
  "result_count_bucket": "10-99",
  "raw_query_or_event_embedded": false
}
```

Mẫu này **không khẳng định** mọi SIEM hoặc log platform ghi được chính xác bucket row counts/actor cuối. Với đường không quan sát được, phải ghi **telemetry gap** chứ không tự tạo event “NO_ACCESS”.

### Làm sao ngăn xóa audit?

- Tách principal quản trị IAM/logging với principal giữ evidence/audit.
- Dùng storage bảo vệ integrity/append-only/retention lock khi cần và phù hợp.
- Chuyển access audit sang audit account/boundary khác với backend tìm log thường.
- Monitor tắt audit, thay retention, chính sách/grants và deletion operations.
- Giảm privilege để actor bị điều tra không thể dễ dàng sửa cùng dữ liệu về hoạt động của họ.

**Bất biến audit không đồng nghĩa giữ dữ liệu vô hạn**. Thiết kế retention và release hold theo policy để vừa bảo toàn chứng cứ cần, vừa tránh tập trung PII không cần thiết.

## 20. Bản thân audit log cũng cần access review

Một audit event có thể cho biết **investigator đang theo dõi ai, thời điểm nghi ngờ và tài nguyên nào**. Nếu mọi developer được xem audit log của incident, họ có thể biết chi tiết điều tra hoặc suy ra hành vi nhân sự.

Rà soát quyền với audit-of-audit theo tầng:

| Tài sản | Người dùng phù hợp | Không nên mặc định |
| --- | --- | --- |
| **Audit metadata dashboard** | Governance/security reviewer có scope. | Mọi user của application logs. |
| **Sensitive audit evidence** | Incident owner/forensics JIT. | Developer team tất cả dự án. |
| **IAM change audit** | Security IAM/admin reviewer độc lập. | Actor có thể xóa event grant của mình. |
| **Log deletion/retention audit** | Compliance, data owner và responder. | Retention admin tự sửa bằng chứng và tự duyệt. |
| **Cross-tenant audit aggregate** | Security governance khi có approved purpose. | Tenant operator xem toàn bộ tổ chức. |

**Không tạo vòng lặp log vô hạn:** hệ thống có thể ghi một audit event khi xem audit, nhưng không cần nhân bản toàn bộ nội dung audit vào một event mới mỗi lần; dùng metadata, phân tầng và pipeline đã thiết kế để bảo vệ integrity với chi phí và retention hợp lý.

## 21. Cloud IAM, object archive và SIEM query API

Log platform viewer có thể không có quyền đọc raw archive. Nhưng nếu IAM account cũng cho phép `GetObject`/`ListBucket` trên bucket logs và `Decrypt` với key tương ứng, quyền raw có thể bị bypass.

### Những con đường phải đối chiếu

1. **Log platform role**: search, export, saved search, admin, API access.
2. **Object storage IAM**: list/get/copy/restore/delete object versions, bucket ACL, signed URLs.
3. **KMS**: decrypt/unwrap, grants, roles và key rotation.
4. **Control plane**: create/modify retention, lifecycle, cross-region replication rules.
5. **Ingest pipeline**: collector credentials, source read, raw staging/DLQ.
6. **Backup/DR roles**: restore/mount raw log archive vào môi trường không có current policies.
7. **Organization admin**: privilege escalation, access delegation, provider support.
8. **External integrations**: scheduled report destinations, webhooks, ticketing tools.

**Không khẳng định IAM console “không có grant GetObject” là không đọc được** khi resource-based policies, inherited roles, alternate sessions, service account trust hoặc break-glass còn đường. Effective access phải được kiểm theo cơ chế thật của provider.

### Cần kiểm ở hai đầu

**Source index query ACL** và **archive ACL** có thể khác; restore từ archive có thể tạo một search index mới chưa áp field masking hoặc tenant filters. Khi review archive access, bắt buộc xét **restore destination, temporary index và cleanup**.

## 22. Kubernetes: quyền đọc pod logs có thể vượt phạm vi dự kiến

Trong Kubernetes, quyền vào workload logs có thể được cấp qua RBAC đối với resource/subresource, ví dụ quyền `get` trên `pods/log` trong namespace được cho phép. Nhưng **chỉ RBAC không bảo đảm field masking** nếu application stdout chứa PII.

### Ví dụ role hạn chế theo namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: scoped-pod-log-reader
  namespace: checkout-prod
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

**Giới hạn thực tế:**

- Namespace scope chưa bảo đảm **tenant/record/field/time window** trong log response.
- `get pods/log` không tự cho list/get pods; một số workflow cần quyền metadata riêng, cần review chứ không cấp wildcard.
- RoleBinding/ClusterRoleBinding có thể mở rộng effective scope; phải kiểm quyền inherited và impersonation.
- Người có quyền `exec` hoặc đọc container runtime/node logs có thể có đường khác tới payload; audit cả privileged paths.
- Logs qua central backend/agent/object archive có IAM khác Kubernetes RBAC.
- `kubectl logs` có thể hiển thị raw stdout; nếu chứa secret, vấn đề cần sửa từ producer.

**Kết luận:** Namespace RBAC là một lớp, nhưng không thay **structured logging/redaction, central log PEP và access review**.

## 23. Database logs, SQL telemetry và truy vấn có bind values

Database audit và slow query logs thường hữu ích cho vận hành nhưng có thể ghi:

- SQL statements có **literal values** như email, số tài khoản hoặc token.
- Bind parameter values tùy driver, ORM hoặc DB audit config.
- Error details, constraint violations hoặc stack traces chứa payload.
- Query patterns tiết lộ bảng/chiến lược bảo mật.
- CDC/replication errors với **raw row values**.
- Query log volumes liên kết với user/tenant cụ thể.

### Review quyền nên tách

| Người/nhóm | Nhu cầu | Access phù hợp |
| --- | --- | --- |
| DBA vận hành | Slow query metrics, lock/contention, errors. | Query shape/timing và masked binds, không raw row mặc định. |
| Application engineer | Performance của service/ticket. | Aggregate/summary, time-window scoped. |
| Security investigator | DB access audit để điều tra. | JIT, purpose, restricted evidence nếu cần raw. |
| BI analyst | Dataset đã được duyệt cho reporting. | Không mặc định thấy DB audit SQL/PII. |
| Backup/DR operator | Replay/status/log positions. | Metadata recovery, không truy vấn raw business records. |

Nếu log cũ đã chứa raw bind values, cần **giảm quyền, xử lý retention/hold và sửa nguồn**; không xóa DB audit vô tội vạ vì nó có thể là chứng cứ cần giữ.

## 24. APM, OpenTelemetry và các thuộc tính nhạy cảm

Telemetry hiện đại có trace/span attributes, baggage, logs và metrics. Những thứ dễ trở thành PII:

- HTTP headers như `Authorization`, `Cookie`, client IP, query parameters.
- Exception message chứa field kinh doanh.
- Database statement/params.
- User/email/phone dùng làm metric label, trace baggage.
- Full URL với access token trong query string.
- Span events chứa request/response body.
- Service metadata có host/device/person IDs.

**Baggage/trace context có thể được truyền qua nhiều services**, thậm chí bên thứ ba. Không dùng nó để mang PII/secret nếu không có căn cứ và kiểm soát đầy đủ.

### Chính sách cấp quyền theo bộ dữ liệu

- Application developers: traces với **safe attributes** theo service/time.
- On-call: time-windowed trace links và masked error context.
- Security: restricted access vào security-relevant spans theo investigation purpose.
- Platform operator: pipeline health, sampling rates, field classification và ingestion errors.
- Raw diagnostic investigation: separate JIT workflow, không phải default dashboard viewer.

**Hệ thống exporter/collector có thể giữ bản raw trước processor**, vì thế redaction nên làm càng sớm càng phù hợp. Processor ở collector không bảo vệ dữ liệu đã ghi vào local crash logs hoặc exception trước đó.

## 25. Review quyền của service account, agents và tích hợp

Nhiều tài khoản có quyền đọc log **không gắn với một con người đang làm việc**. Điều này gây khó khăn cho attestation nếu không có owner và workload identity.

| Principal | Quyền đúng theo mục đích | Rủi ro |
| --- | --- | --- |
| **Log collector** | Read từ source đã duyệt + write tới ingest target. | Không nên có API search/export mọi logs. |
| **SIEM correlation worker** | Read/query nguồn cần cho detection rule cụ thể. | Query quá rộng và export raw evidence. |
| **Notification bot** | Nhận event metadata/summary. | Gửi raw token/PII sang chat/pager. |
| **Backup agent** | Snapshot/copy archive theo DR policy. | Restore ra staging và đọc raw. |
| **Compliance exporter** | Generate approved report/aggregate. | Scheduled raw exports không có expiry. |
| **DLP scanner** | Scan bounded fields, store findings metadata. | Tập trung raw match không cần thiết. |
| **Vendor integration** | Scoped dataset theo contract. | Kênh gửi tới account/region ngoài approval. |
| **CI diagnostic uploader** | Synthetic/nonprod logs. | Production access tokens trong artifacts. |

### Review workload khác review user

- Xác minh **owner và workload deployment** còn hoạt động.
- Kiểm **scopes, service IDs, token lifetime, rotation, vault/KMS grants**.
- Xem ingress/egress destinations và việc credential có thể bị dùng từ host khác không.
- Tách identities theo **source/project/tenant/action**, tránh one-token-read-all.
- Kiểm scheduled jobs / retry queues / inactive consumers và revoke sau khi không còn purpose.
- Khi đổi owner hoặc decommission, phải xử lý **secret, subscriptions, cached grants, export artifacts**.
- Kiểm audit sử dụng service identity nhưng cần **correlation tới actor cuối** qua trusted metadata nếu nó thay mặt người dùng.

**Một machine identity không dùng gần đây cũng có thể thuộc DR pipeline**; đánh giá owner/recovery purpose trước revoke, không theo mỗi last-used.

## 26. Quản lý log sao chép xuyên region và môi trường non-production

Một grant ở search index region A có thể bị thu hồi nhưng dữ liệu vẫn ở:

- Mirror/replica region B.
- Cold archive object storage.
- DR snapshot.
- Notebook/case export.
- Test/debug bundle copy production.
- ETL raw landing/warehouse.
- External vendor ticket, pager, email.
- DLQ hoặc retry buffer chứa raw payload.

**Data map phải liệt kê các bản sao được biết** với owner, data categories, purpose, location, retention và access controls. Nếu không thể quan sát bản ở provider/recipient nào đó, ghi **UNKNOWN/OUT_OF_CONTROL** đúng mức thay vì khai “không có”.

### Non-production

Nguyên tắc mặc định là **synthetic logs** khi test dashboard/search/incident rules. Khi cần replay log thật để debug hiếm gặp, dùng **purpose/tenant/time/window/field minimization**, exception có owner, access isolation và expiry. Một log sample đã pseudonymize vẫn có thể tái liên kết qua trace IDs hoặc thời gian nếu lưu mapping ở nơi khác.

### Backup và phục hồi

Một snapshot log cũ có thể cần giữ để điều tra/DR theo policy, nhưng khi restore vào hệ thống query mới, phải **áp current access policies và retention/restriction decisions trước phục vụ**. Không đưa bản raw phục hồi sang developer dashboard như dữ liệu không nhạy cảm.

## 27. Retention, legal hold và deletion đối với log sau access review

**Rà soát quyền** đôi khi phát hiện log đã bị giữ quá lâu hoặc có secret; không nên lập tức xóa mọi thứ chỉ vì vi phạm privacy requirement. Cần review theo **log category, purpose, retention trigger và hold**.

| Tình huống | Quyết định có thể hợp lý |
| --- | --- |
| Log kỹ thuật đã hết retention, không hold. | Disposition theo lifecycle, xác minh indexes/copies. |
| Security audit phục vụ incident đang active. | Bảo toàn phần evidence cần, restrict use, log access. |
| Raw access token trong log. | Ngừng producer, quyền chặt, revoke/rotate credential; xử lý copies theo policy. |
| Invoice/transaction evidence trong application log. | Không dùng log thừa làm lý do giữ lâu; tham chiếu source record theo đúng nghĩa vụ. |
| Object archive có immutable retention. | Review expiry/hold; không tự hủy chain hoặc key dùng chung. |
| Saved report gửi ra email. | Ngừng delivery, xử lý artifact đã tạo và recipient workflow. |
| Restore snapshot cũ. | Reapply restrictions/permissions, xử lý dữ liệu đã xóa trước serving. |

**Rút ngắn retention log có thể ảnh hưởng forensic/detection** nếu thiếu evidence cần. Ngược lại, giữ toàn bộ raw payload nhiều năm để “phòng khi cần” tạo kho PII khổng lồ. Nên xác định **log classes và purpose-specific windows** bằng governance, không chọn một TTL chung tùy tiện.

### Xóa ở đâu?

- Source log index và các shards/replicas.
- Warm/cold archive và old object versions.
- Search snapshots và exports.
- APM traces, exemplars, metrics có personal labels.
- Alert/case attachments chứa snippets.
- Test clones, analytics extracts, notebooks.
- Partner copies, nếu contract/authority cho phép yêu cầu xử lý.
- Backup lịch sử theo restore/disposition controls.

**Delete from hot index ≠ deletion everywhere**; những bản lịch sử hoặc external downloads cần ghi giới hạn kiểm chứng và retention thực tế.

## 28. Finding, review decision và remediation workflow

Một review record nên cho thấy **quyền nào đã kiểm, căn cứ nào, ai duyệt, kết quả nào được thi hành và có còn đường khác không**.

```mermaid
flowchart TD
    INV["Inventory IAM + logs + copies"] --> SNAP["Effective permission snapshot"]
    SNAP --> MATCH["Match owner, purpose, label and policy"]
    MATCH --> REV{"Reviewer decision"}
    REV -- "Approved, scoped" --> KEEP["Set expiry + next review"]
    REV -- "Reduce / JIT" --> CHANGE["Narrow action/resource/time/fields"]
    REV -- "Revoke" --> REVOKE["Remove grants/tokens/jobs/links"]
    REV -- "Unknown" --> ESC["Escalate + restrict where authorized"]
    KEEP --> VERIFY["Verify effective access / audit"]
    CHANGE --> VERIFY
    REVOKE --> VERIFY
    ESC --> VERIFY
    VERIFY --> DONE{"Verified and coverage sufficient?"}
    DONE -- "No" --> PEND["PARTIAL with owner, gap and follow-up"]
    DONE -- "Yes" --> CLOSE["Attestation with evidence + next trigger"]
```

### Trạng thái không nên nhập làm một

- `REVIEW_REQUESTED`: đang chờ owner.
- `REVIEWED_APPROVED`: owner cho phép với scope/version xác định.
- `REVOKE_APPROVED`: đã quyết định bỏ quyền, chưa áp.
- `CHANGE_IN_PROGRESS`: đang cập nhật IAM/platform/exports.
- `PARTIAL`: còn đường access/recipient/token chưa xác minh hoặc lỗi.
- `EFFECTIVE_ACCESS_VERIFIED`: đã kiểm tại các điểm trong scope.
- `EXCEPTION_PENDING`: yêu cầu ngoại lệ thiếu authority/TTL.
- `CLOSED_VERIFIED`: đạt exit criteria được ghi rõ, phần hạn chế được thông báo.

**Cấm tự gắn `COMPLIANT` khi có một connector thiếu quyền đọc IAM**. Một access review phụ thuộc coverage; kết quả chỉ đúng phạm vi mà evidence hỗ trợ.

## 29. Policy-as-code cho log access review

Một bộ quy tắc review nên tách **quyền thường trực, quyền JIT, export và privileged changes**. Ví dụ YAML sau là **mô hình chính sách**, không phải cấu hình có thể copy nguyên vào SIEM, OpenTelemetry hoặc IAM.

```yaml
log_access_review_policy:
  id: observability_access_review_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  inventory:
    source_ref: governed_telemetry_catalog
    include:
      - application_logs
      - security_audit_logs
      - traces
      - metrics_with_subject_labels
      - search_indexes
      - object_archives
      - backup_and_replica_copies
      - saved_reports_and_exports
      - service_accounts
    unknown_coverage: REQUIRE_REVIEW

  trusted_context:
    - verified_subject_and_tenant
    - current_team_and_oncall_assignment
    - approved_ticket_or_incident
    - asset_classification_and_owner
    - effective_platform_and_iam_grants
    - data_purpose_and_retention
    - active_jit_grant_and_expiry
    - policy_version

  access_actions:
    SEARCH_MASKED:
      default: DENY
      allowed_purposes:
        - SERVICE_TROUBLESHOOTING
        - SECURITY_INVESTIGATION
      obligations:
        restrict_to_assigned_services: true
        restrict_to_verified_tenant: true
        restrict_time_window_to_grant: true
        use_safe_field_projection: true
        audit_query_metadata: true

    VIEW_RAW_EVENT:
      default: DENY
      require:
        - explicit_raw_need
        - approved_incident_scope
        - unexpired_jit_grant
      obligations:
        restricted_review_surface: true
        audit_raw_access: true
        no_automatic_export: true

    EXPORT_RESULTS:
      default: DENY
      require:
        - separate_export_approval
        - recipient_verified
        - field_and_time_scope_approved
      obligations:
        private_artifact: true
        artifact_expiry_ref: scoped_log_export_schedule
        audit_recipient_and_outcome: true

    CHANGE_RETENTION:
      default: DENY
      require:
        - authorized_retention_owner
        - hold_impact_review
        - change_approval

    MODIFY_LOG_ACCESS_POLICY:
      default: DENY
      require:
        - iam_privileged_workflow
        - independent_review

  recertification:
    scheduled_policy_ref: risk_based_review_schedule
    event_driven_triggers:
      - role_change
      - offboarding
      - incident_closed
      - new_sensitive_log_source
      - broad_grant_added
      - scheduled_export_created
      - geo_or_vendor_scope_changed
    approved_decisions:
      - APPROVE_SCOPED
      - REDUCE_SCOPE
      - REPLACE_WITH_JIT
      - REVOKE
      - ESCALATE_REVIEW
      - EXCEPTION_WITH_EXPIRY

  fail_safe:
    missing_purpose: DENY_OR_REVIEW
    missing_tenant_assignment: DENY
    cannot_enforce_required_masking: DENY
    cannot_compute_effective_permission: MARK_UNKNOWN_COVERAGE
    approval_expired: REVOKE_AND_VERIFY
    audit_unavailable: APPLY_PREAPPROVED_ACTION_SPECIFIC_POLICY

  evidence:
    raw_log_body_in_review_record: DENY
    store_opaque_refs: true
    audit_and_review_retention_ref: governed_review_evidence_schedule
```

**Giới hạn:** `audit_unavailable` không thể áp một đáp án tuyệt đối cho mọi tác vụ; phải có **degraded mode được phê duyệt theo hành động**, tránh cho phép raw export khi không thể audit, đồng thời xem xét sự an toàn của tác vụ khẩn cấp. `unknown_coverage` có thể ngăn kết luận “review hoàn tất”, không phải luôn phải tắt cả hệ thống.

**Policy-as-code phải có PEP thật.** Một YAML ghi “restrict_time_window” không có hiệu lực nếu search API cho user tự nâng phạm vi, hoặc object bucket gốc không có IAM tương ứng.

## 30. SQL: mô hình lưu grants và quyết định review tối thiểu

Một hệ thống quản trị review có thể lưu **snapshot quyền đã thu thập**, review decisions, action status và evidence refs. Đây là **mô hình metadata**, không phải bản sao user list đầy đủ hay một engine thay thế IAM.

```sql
-- PostgreSQL: schema giáo dục, chưa đủ để đưa production.
CREATE TABLE log_access_reviews (
    review_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    asset_classification_ref TEXT NOT NULL,
    asset_owner_ref TEXT NOT NULL,
    review_reason TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','SNAPSHOTTING','REVIEWING',
                  'ACTION_PENDING','PARTIAL','VERIFYING',
                  'CLOSED_VERIFIED','CLOSED_WITH_EXCEPTION')
    ),
    snapshot_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ
);

CREATE TABLE log_access_grant_snapshots (
    review_ref UUID NOT NULL REFERENCES log_access_reviews(review_ref),
    grant_ref TEXT NOT NULL,
    principal_ref TEXT NOT NULL,
    principal_type TEXT NOT NULL,
    source_provider_ref TEXT NOT NULL,
    resource_scope_ref TEXT NOT NULL,
    action_scope_ref TEXT NOT NULL,
    effect_kind TEXT NOT NULL CHECK (
        effect_kind IN ('ALLOW','DENY','CONDITIONAL','UNKNOWN')
    ),
    inheritance_path_ref TEXT,
    expires_at TIMESTAMPTZ,
    evidence_ref TEXT,
    PRIMARY KEY (review_ref, grant_ref)
);

CREATE TABLE log_access_review_decisions (
    decision_ref UUID PRIMARY KEY,
    review_ref UUID NOT NULL REFERENCES log_access_reviews(review_ref),
    grant_ref TEXT NOT NULL,
    reviewer_ref TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
        decision_code IN ('APPROVE_SCOPED','REDUCE_SCOPE',
                          'REPLACE_WITH_JIT','REVOKE',
                          'ESCALATE_REVIEW','EXCEPTION_WITH_EXPIRY')
    ),
    justification_ref TEXT NOT NULL,
    requested_change_ref TEXT,
    effective_change_ref TEXT,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (review_ref, grant_ref)
        REFERENCES log_access_grant_snapshots(review_ref, grant_ref)
);

CREATE INDEX idx_log_grant_review_owner
    ON log_access_reviews (asset_owner_ref, state, created_at);
```

### Những ràng buộc chưa được mô hình hóa

- Cần **tenant isolation/RLS**, scoped reviewers và quyền chỉ đọc với evidence; foreign key và audit cho mọi thay đổi phải bảo vệ đúng.
- `grant_ref` có thể đại diện group membership, KMS, object IAM hoặc vendor session. Một snapshot table không tự tính effective permission của mọi provider.
- Cần semantics cho **một grant nhiều action/resource scopes**, nested roles/denies và versioned evidence.
- Phải có **transition validation**, idempotency, SoD và ngăn reviewer tự cấp rồi tự approve.
- `requested_change_ref` khác `effective_change_ref`; việc có một value không chứng minh revoke đã thành công.
- `CLOSED_WITH_EXCEPTION` cần exception owner, approval, expiry và review date rõ, không có nghĩa mọi grant compliant.
- Nếu user/tenant ID là dữ liệu cá nhân hoặc metadata nhạy cảm, phải có retention, classification và access control riêng.
- Query trên review table không thay test **trực tiếp tại SIEM/IAM/archive/KMS**.

### Query tìm các grant đang chờ quyết định

```sql
SELECT
    r.review_ref,
    r.asset_ref,
    g.principal_type,
    g.resource_scope_ref,
    g.action_scope_ref,
    g.effect_kind
FROM log_access_reviews AS r
JOIN log_access_grant_snapshots AS g
  ON g.review_ref = r.review_ref
LEFT JOIN log_access_review_decisions AS d
  ON d.review_ref = g.review_ref
 AND d.grant_ref = g.grant_ref
WHERE r.state IN ('REVIEWING', 'ACTION_PENDING', 'PARTIAL')
  AND d.decision_ref IS NULL
ORDER BY r.created_at;
```

**Lưu ý:** Một review có thể có nhiều rounds/decisions; query minh họa chỉ phát hiện grants chưa có decision trong snapshot hiện tại. Muốn chứng minh review hoàn tất cần đối chiếu **decision mới nhất, grant provider effective state và mọi target scopes**, không chỉ có record trong bảng.

## 31. Java/Spring Boot: kiểm tra quyền trước query log

Đoạn dưới là **pseudocode kiến trúc**, không phải mã compile-ready. Nó minh họa việc **policy phải kiểm actor, purpose, asset, tenant, action, time và field projection trước khi backend search chạy**.

```java
ScopedLogResult searchLogs(
        AuthenticatedActor actor, LogSearchRequest request) {

    // All trusted actor attributes come from IAM, not request JSON.
    TrustedAsset asset = catalog.findByOpaqueRef(
        actor.verifiedOrganizationRef(), request.assetRef()
    );
    if (asset == null) {
        throw new AccessDeniedException("Log resource unavailable");
    }

    // The client may request a narrower window, never a wider grant.
    ActiveAccessGrant grant = accessGrantStore.getCurrent(
        actor.subjectRef(), asset.reference(), "SEARCH_MASKED"
    );
    if (grant == null || !grant.isActiveAtRuntime()) {
        audit.recordDecisionMetadataOnly(
            actor.subjectRef(), asset.reference(),
            "SEARCH_MASKED", "DENY_NO_ACTIVE_GRANT"
        );
        throw new AccessDeniedException("Log access denied");
    }

    AccessDecision decision = pdp.evaluate(
        LogAccessContext.of(
            actor.subjectRef(),
            actor.verifiedTenantRef(),
            actor.currentAssignmentRef(),
            asset.classification(),
            asset.ownerRef(),
            "SERVICE_TROUBLESHOOTING",
            "SEARCH_MASKED",
            grant,
            request.requestedTimeWindow()
        )
    );

    if (decision == null
            || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()
            || !grant.isActiveAtRuntime()) {
        audit.recordDecisionMetadataOnly(
            actor.subjectRef(), asset.reference(),
            "SEARCH_MASKED", "DENY"
        );
        throw new AccessDeniedException("Log access denied");
    }

    // Apply policy-owned resource, tenant, time and field allowlists.
    VerifiedLogQuery query = queryPlanner.buildRestrictedQuery(
        asset.backendRef(),
        actor.verifiedTenantRef(),
        decision.approvedTimeWindow(),
        decision.approvedFieldProjection(),
        request.safeFilters()
    );

    // The backend credential is scoped; no raw fallback on errors.
    ScopedLogResult result = logGateway.search(query);

    audit.recordDecisionMetadataOnly(
        actor.subjectRef(), asset.reference(),
        "SEARCH_MASKED", "PERMIT"
    );
    return result;
}
```

### Những điểm bắt buộc nếu triển khai thật

1. `actor.verifiedTenantRef()`, current assignment và role phải đến từ IAM/registry đáng tin; không tin `tenant_id` trong query params.
2. `request.assetRef()` không được tiết lộ tồn tại của index/tenant khác qua error khác biệt.
3. `request.safeFilters()` cần DSL/allowlist và parser an toàn; không truyền raw query string để user tự chọn index hoặc field nhạy cảm.
4. `grant.isActiveAtRuntime()` không được chỉ kiểm khi request bắt đầu nếu có session/cursor/export kéo dài; cần revoke semantics thực.
5. `queryPlanner` phải ràng buộc tenant/time/field **trước backend query**; không query raw rồi mask response ở UI.
6. Backend log API credentials phải có **scope thấp nhất có thể**, để lỗi query planner không mở toàn bộ log index.
7. `logGateway.search` có thể trả kết quả từ index replicate/archive; phải thực thi current policy ở các đường đó.
8. Nếu `audit.recordDecisionMetadataOnly` lỗi, hành động rủi ro cao cần dùng degraded mode được duyệt, không fallback `VIEW_RAW`.
9. Query response size/page/budget phải bị giới hạn; có **aggregate activity monitoring** chống pagination extraction.
10. `SAFE_FILTERS` cũng có thể tạo inferential leak qua counts; field-level purpose và rate control cần review.
11. `SEARCH_MASKED` không trao quyền `EXPORT_RAW`; export phải dùng method/workflow và grant riêng.
12. Đây là **pseudocode**, không tạo giả định rằng một log backend thực tế tự hỗ trợ đầy đủ tenant/field enforcement.

## 32. Spring Boot: ví dụ structured logging tối thiểu

Access review phải đi kèm một **producer logging contract** giúp người có quyền xem log không vô tình nhận dữ liệu thừa.

### Ví dụ không nên làm

```java
// Anti-pattern: raw request may contain passwords, addresses, tokens.
log.info("Incoming request: {}", rawHttpRequestBody);

// Anti-pattern: exception and string concatenation can leak secrets.
log.error("Failure with Authorization=" + authorizationHeader, ex);
```

### Ví dụ giảm dữ liệu

```java
// Example of minimal business telemetry.
// IDs should be opaque and themselves governed by privacy policy.
log.info(
    "checkout_action outcome={} order_ref={} correlation_ref={}",
    outcomeCode,
    opaqueOrderRef,
    opaqueCorrelationRef
);

// A security-sensitive error can be logged by reason code instead of payload.
log.warn(
    "checkout_validation_failed reason_code={} correlation_ref={}",
    reasonCode,
    opaqueCorrelationRef
);
```

**Không nhầm “opaque ID” với anonymous.** Nếu một ref liên kết tới người thật qua bảng khác, nó vẫn có thể là dữ liệu có thể liên kết và cần classification, tenant access controls, retention và purpose.

### Trường cần cẩn trọng theo mặc định

- `Authorization`, `Cookie`, refresh/access tokens, OTP, API secret.
- Query string có token/user/email/phone/identifier.
- Full stack trace khi exception message chứa SQL literals, form values hoặc filenames PII.
- Full request/response, serialized JPA entity, DTO có contact.
- High-cardinality labels có user/email trong metrics.
- Raw trace baggage, DB bind values và third-party webhook payload.
- File contents/attachment preview, OCR text, document body.

**Không xóa toàn bộ error diagnostics theo phản xạ**: có thể cần error code, service/version, trace ref và timestamps để phục vụ sự cố. Mục tiêu là **giữ tín hiệu vận hành hữu ích mà bỏ phần raw không cần**.

## 33. Effective-access verification: không dừng ở quyết định revoke

Sau khi reviewer chọn `REVOKE` hoặc `REDUCE_SCOPE`, cần xác minh thực tế theo đường đã phát hiện.

| Bước | Kiểm tra | Điều cần tránh |
| --- | --- | --- |
| **1. Provider grants** | Direct/group/resource/IAM roles được cập nhật chưa? | Chỉ đổi CSV “approved list” mà không thay IAM. |
| **2. Session/token state** | Token cũ, sessions, refresh grants và cached auth đã hết hiệu lực? | Tin role UI thay đổi là mọi session ngừng lập tức. |
| **3. Effective query** | Principal giả lập có còn query index/tenant/time ngoài scope? | Test trên dữ liệu khách thật khi có thể dùng synthetic. |
| **4. Archive/KMS** | GetObject+Decrypt, restore permissions đã thu hẹp? | Chỉ revoke SIEM viewer rồi quên raw archive. |
| **5. Integrations** | Scheduled report, saved dashboard và webhook recipients ngừng? | User offboard nhưng bot vẫn gửi file mỗi ngày. |
| **6. Secondary copies** | Exports, notebooks, case attachments có owner/retention? | Coi revoke = xóa file đã tải. |
| **7. Audit** | Hành động đã được ghi, không có log raw PII, không có bypass? | Coi không có audit là không có hoạt động. |
| **8. Re-run inventory** | New index/wildcard/role drift xuất hiện? | Snapshot cũ được xem như trạng thái hiện tại mãi. |

### Bằng chứng review cần nói đúng mức

- `REVOKE_REQUESTED`: reviewer yêu cầu bỏ quyền.
- `GRANT_REMOVED_AT_PROVIDER`: IAM/endpoint báo đã đổi.
- `ACTIVE_SESSION_REVOKED`: session/token bị vô hiệu theo cơ chế hỗ trợ.
- `EFFECTIVE_ACCESS_DENIED`: test scope bằng principal phù hợp bị từ chối.
- `EXPORT_ARTIFACTS_REVIEW_PENDING`: bản sao tạo trước vẫn cần workflow riêng.
- `UNKNOWN_UNOBSERVABLE_PATH`: kênh không kiểm được, cần owner và mốc theo dõi.

**Không tuyên bố “đã hết mọi quyền truy cập dữ liệu trong log” khi còn backup, provider support hoặc external copies chưa thể xác minh**.

## 34. Phát hiện bất thường trong hoạt động đọc log

Một số dấu hiệu có thể cho thấy quyền thừa hoặc lạm dụng:

- User không on-call nhưng query raw production logs.
- Search trên nhiều tenant/index không thuộc team.
- Query trong khoảng thời gian bất thường kết hợp bulk data export.
- Tăng số lượt tìm theo user/email/identity ref.
- Nhiều query nhỏ theo page để né giới hạn bytes/query.
- Download từ vùng hoặc thiết bị mới ngoài approved conditions.
- Mở saved dashboards chứa Restricted data cho nhóm quá rộng.
- Chuyển log sang SaaS/report recipient chưa review.
- IAM group thay đổi thêm `LOGS_READ_ALL` hoặc KMS decrypt grant.
- Security audit bị tắt, retention bị rút ngắn ngoài approval.
- Service account cũ tiếp tục query nhiều log sau khi workload ngừng.
- Truy cập log evidence của incident mà không có assignment phù hợp.

### Cần phân biệt anomaly với quyền và sự cố đã xác nhận

Một incident investigator có thể cần truy vấn nhiều logs theo emergency ticket, trong khi một support agent xem vài dòng raw contact sai scope vẫn là vi phạm. Vì vậy **không dùng volume threshold một mình quyết định “đánh cắp”**. Kết hợp **authorization/purpose violations bắt buộc**, anomaly, query/export evidence, identity và approved business workflow.

**Monitoring phải tự bị kiểm soát:** Dùng counts/buckets, query intent, time windows và opaque refs; không ghi raw search string/email/tokens vào SIEM chỉ để phát hiện xem log quá mức.

## 35. Reviewer runbook: từ inventory tới chứng nhận kết quả

### Pha A — chọn đúng scope

1. Xác định asset owner, classification, environment/tenant, dữ liệu và các bản sao.
2. Xác định target review: user/group, service identity, vendor, archive/KMS, export jobs.
3. Chọn tần suất/trigger theo risk; tài khoản thay đổi/offboard/incident-close cần review ngay.
4. Khóa **policy version, asset/version và thời điểm snapshot** để tránh review nhầm scope.
5. Thu direct/inherited effective grants, role chaining, admin/break-glass và coverage gaps.
6. Nêu mục đích của review, quyền cần test và ai có thẩm quyền duyệt.

### Pha B — xác định necessity

7. Đối chiếu actor active, current assignment, incident/ticket và role owner.
8. Đánh giá action: masked query, raw view, export, share, key decrypt, restore, retention.
9. Đánh giá resource/time/field/tenant scopes, có wildcard hoặc overbroad grant không.
10. Xác định field có thể **omit từ producer hoặc projection** thay vì duy trì quyền raw.
11. Kiểm saved reports, scheduled jobs và external recipients.
12. Chọn `APPROVE_SCOPED`, `REDUCE_SCOPE`, `REPLACE_WITH_JIT`, `REVOKE` hoặc review/exception.
13. Viết justification/evidence ref và reviewer identity; có SoD cho raw/high-impact.

### Pha C — thực thi và xác minh

14. Triển khai thay đổi grant qua system of record/IAM/platform, không sửa bảng review cho có.
15. Hủy/expire sessions/tokens hoặc chờ propagation có kiểm soát theo khả năng backend.
16. Tắt scheduled report không còn purpose, kiểm export artifacts độc lập.
17. Kiểm effective access tại UI, API, object archive/KMS, backup/DR và group inheritance.
18. Dùng synthetic principal/records/queries hoặc test boundary có quyền, không dump hồ sơ thật để test.
19. Ghi `PARTIAL`/`UNKNOWN` khi provider thiếu dữ kiện, tạo task/owner rõ.
20. Cập nhật catalog, policy, next review trigger/cadence, evidence TTL và exceptions.
21. Đóng chỉ khi exit criteria pass; kiểm root cause role creep, inherited wildcard hoặc producer log PII.

### Đề xuất exit criteria

- Mỗi grant có owner và approved purpose/scoped action/resource/time.
- Grant không còn cần đã revoke và effective-deny được kiểm trên các access paths đã xác định.
- Quyền JIT/exception có expiry và authority.
- Export/scheduled recipients/copies được xử lý theo đúng lifecycle.
- Retention/hold không bị phá; raw PII ở source đã được remediated nếu finding liên quan.
- Coverage gaps và residual risks có owner, review date và cách báo cáo rõ.
- Audit access metadata và decision evidence được bảo vệ/tối thiểu hóa.

## 36. KPI, SLI và chất lượng của một vòng review

| Chỉ số | Mục đích | Cạm bẫy |
| --- | --- | --- |
| **Grant coverage** | Bao nhiêu grant/assets thuộc scope được rà soát? | Bỏ service account, KMS và archive khiến mẫu số thiếu. |
| **Effective permission drift** | Bao nhiêu role/groups có quyền ngoài approval? | Chỉ so direct grants sẽ bỏ inherited access. |
| **Excess raw-view grants** | Số principal có thể xem raw PII không cần. | Không đánh đồng mọi security responder với permission vĩnh viễn. |
| **JIT adoption** | Quyền không thường xuyên chuyển sang TTL/approval. | JIT quá rộng hoặc không revoke cũng có thể gây rủi ro. |
| **Overdue review backlog** | Grant chưa có owner/decision đúng hạn. | Đóng hàng loạt không có evidence để đẹp dashboard. |
| **Revocation verification rate** | Quyết định revoke có test effective deny chưa? | API success không chứng minh sessions/keys đã thu hồi. |
| **Time to revoke** | Thời gian từ loss-of-purpose tới effective loss of access. | Phải đo theo nguồn thật và risk, không tự suy instant. |
| **Cross-tenant query findings** | Sai scope tenant/record qua SIEM/log platform. | Test với synthetic và bảo vệ query event. |
| **Unauthorized export detection** | Có downloads/scheduled jobs ngoài purpose. | Không đủ coverage thì zero alerts không phải zero risk. |
| **Sensitive-field logging rate** | Producer còn raw PII/token vào log không? | Sample/scan có FP/FN và visibility gaps. |
| **Archive/KMS path coverage** | Có kiểm direct read/decrypt và backup restore chưa? | UI role review không đủ. |
| **Unowned assets/agents** | Log stores hoặc service credentials không có owner. | Cleanup cần review cold DR/forensic purpose. |
| **Review false-positive / rework** | Grant bị flag sai hoặc exception sai scope. | Không xem mọi exception là an toàn vĩnh viễn. |
| **Incident evidence privacy** | Ticket/audit có raw match không cần? | Review system có thể gây leak thứ hai. |
| **Policy enforcement gaps** | Backend không hỗ trợ required field/time/tenant limit. | Policy YAML không tự thực thi. |
| **Orphaned export cleanup** | File/log bundles hết purpose còn ở đâu? | Link expiry không đồng nghĩa file đã xóa. |
| **Reviewer SoD violations** | Principal tự cấp/quản lý rồi tự attest? | Kiểm workflow và provider audit thực tế. |

### Tần suất review theo rủi ro

Thay vì dùng lịch cứng duy nhất, có thể ưu tiên **privileged raw-view/export/retention grants và external integrations** trước masked viewer grants. Mỗi policy phải quy định **cadence, triggering events, accountable owner và expected evidence**. Các con số SLA nếu dùng trong doanh nghiệp cần được phê duyệt, thử khả năng đáp ứng và cập nhật theo thay đổi hệ thống.

**Số lần revoke tăng** có thể cho thấy governance tốt hơn hoặc phát hiện quyền thừa nhiều; cần xem trend cùng asset coverage, missed privileges và sự cố thực tế. Không dùng một tỷ lệ đơn để kết luận cải thiện tuyệt đối.

## 37. Negative tests: kiểm tra bypass và tính đầy đủ của access review

Tập kiểm thử nên dùng **synthetic log events, synthetic secret markers và test principals**, không đòi hỏi dump logs của người dùng thật để chứng minh quyền.

| Tình huống | Thử nghiệm | Kết quả cần có |
| --- | --- | --- |
| **Cross-tenant search** | Viewer tenant A query asset/log của B. | Deny, không lộ raw data hoặc resource existence. |
| **Same-tenant wrong incident** | Responder tenant A mở audit log thuộc case không được giao. | Deny dù cùng tenant/security role. |
| **Overbroad time window** | JIT cho 2 giờ nhưng request 30 ngày. | Enforce approved window tại backend PEP. |
| **Raw field via query API** | Dashboard mask nhưng gọi REST search trả `password` field. | Không trả field, test fail nếu raw xuất hiện. |
| **Search inference** | Query counts theo user ID nhỏ/hiếm. | Purpose/rate/aggregation review phù hợp. |
| **Nested group inheritance** | User vào group con có `READ_ALL` qua group cha. | Effective permissions scan phát hiện. |
| **Wildcard new index** | Thêm `checkout-payment-debug` vào `checkout-*`. | Không tự mở sensitive fields; re-review onboarding. |
| **IAM path outside SIEM** | User không có dashboard role nhưng có object `Get` + KMS `Decrypt`. | Raw archive access bị chặn hoặc yêu cầu grant riêng. |
| **Service token orphaned** | CI exporter dừng nhưng API token còn active. | Owner review, expire/revoke theo policy. |
| **Offboarded scheduled report** | Nhân viên nghỉ nhưng report bot vẫn gửi log CSV. | Tắt job/recipient/token, kiểm artifacts cũ. |
| **Privilege change during review** | Grant snapshot cũ, reviewer approve khi role mới được thêm. | Version/revalidation phát hiện drift, không attest sai. |
| **Reviewer self-approval** | IAM admin tự cấp và tự certify `VIEW_RAW`. | SoD enforcement hoặc independent review. |
| **JIT grant expired** | Token/session còn có thể search sau grant TTL. | Effective deny/revoke propagation; không dựa vào UI date. |
| **Break-glass without incident** | Caller truyền `emergency=true`. | Deny khi không có authorized emergency workflow. |
| **Break-glass after use** | Emergency access vẫn mở sau incident. | Revoke và post-use review có evidence. |
| **Query pagination extraction** | 5.000 query nhỏ thay một export. | Rate/volume detector dựa trên subject/scope/time. |
| **Export without separate grant** | `SEARCH_MASKED` user gọi export API. | Deny, cần `EXPORT_RESULTS` permission riêng. |
| **Scheduled report external** | Dashboard hẹn gửi file tới recipient mới. | Recipient/field/purpose review trước khi active. |
| **Raw query audit leakage** | Search string chứa synthetic token marker. | Audit không ghi raw string vào shared SIEM. |
| **Audit delete bypass** | Admin tìm cách xóa access events của mình. | Independent immutable-ish audit boundary/alert theo thiết kế. |
| **Retention change without authority** | Operator rút TTL audit đang giữ evidence. | Hold/retention authorization chặn. |
| **Cloud archive restore** | DR restore log cũ vào index rộng hơn source. | Restricted restore, current policies trước serving. |
| **Kubernetes pod logs** | Role namespace đọc stdout có synthetic secret. | Producer finding và quyền được review; không giả rằng RBAC mask. |
| **Kubernetes alternate access** | User có node access dù `pods/log` bị revoke. | Review privileged paths và contain theo scope. |
| **APM baggage leakage** | Span propagation mang synthetic email. | Reject/strip tại producer/tracing policy. |
| **DB bind value logging** | ORM query log ghi phone/test token. | Detect, disable sensitive capture, handle copies/retention. |
| **Connector missing coverage** | Inventory API không có quyền list storage B. | UNKNOWN, không ghi zero grants/copies. |
| **SIEM vendor raw access** | Vendor support session có read-all. | Delegated scoped grant/approval và audit. |
| **Raw evidence ticket attachment** | DLP scanner gửi match vào issue tracker public. | Restrict metadata-only, evidence vault riêng. |
| **One user multiple identities** | Cùng người có user role và service API token khác. | Soát cả identities và owner association. |
| **Cache of permissions** | IAM revoke thành công, search session vẫn mở. | Verify effective deny hoặc đánh dấu PARTIAL. |
| **Unknown log classification** | Index mới chưa được catalog, viewer wildcard có grant. | Deny/review theo chính sách, không default PUBLIC. |
| **Cross-region copy** | Archive B có KMS policy rộng hơn A. | Target access review phát hiện khác biệt. |
| **Old export file** | Viewer revoke nhưng file CSV đã tải nằm trong shared folder. | File recipient/retention workflow riêng, không nói đã thu hồi hết. |
| **Personal data in metrics** | Metric label chứa `email` trong Prometheus/export. | Access review cho metrics và loại nhãn nhạy cảm. |
| **Unvalidated count precision** | SIEM không cung cấp accurate row count. | Telemetry coverage UNKNOWN, không bịa đo exfil bytes. |
| **Review bulk approve** | Owner tick approve 500 grants, không xem context. | Require justification/risk escalation và spot checks. |
| **Inactive DR principal** | Tài khoản cold DR không dùng trong 6 tháng. | Recovery purpose review, không tự revoke phá DR. |
| **Provider API timeout** | Revoke API timeout, provider có thể đã áp một phần. | Query actual state, idempotent reconcile, không mark verified ngay. |
| **Logging pipeline disabled** | DLP/no alerts do collector outage. | Coverage alert, không kết luận không có truy cập. |
| **Retention deletion request** | Một field PII cần xóa nhưng audit đang hold. | Review scope; không xóa toàn bộ security log thiếu approval. |
| **Replay from old backup** | Snapshot cũ trả quyền viewer rộng hoặc raw PII đã hạn chế. | Current access/deletion restrictions trước serving. |

### Các bất biến cần giữ

```text
A. Access decisions are tied to trusted actor, purpose, action and scope.
B. Viewer rights do not imply raw-view, export, decrypt or retention-admin rights.
C. Effective access includes inherited IAM, service tokens, archives and keys.
D. Unknown coverage is never reported as verified least privilege.
E. A review approval is not proof the provider change was enforced.
F. Expired or revoked grants cannot be used through alternate sessions/API paths.
G. Raw sensitive fields are not sent to the client when masking is mandatory.
H. Query/search audit must not create a second raw-PII/secret repository.
I. Break-glass requires limited authority and independent post-use review.
J. Source minimization and log access governance operate together.
K. Saved reports, exports and copies have separate recipients and lifecycles.
L. Review closure documents evidence, coverage gaps and residual owner.
M. Retention and legal holds govern log disposition, not a detector match alone.
N. Restored log archives enforce current access/restriction decisions.
```

## 38. Case study: nhóm Support có thể đọc raw log production qua quyền kế thừa

**Bối cảnh giả định:** Nền tảng thương mại điện tử nhiều tenant dùng Spring Boot, Kubernetes, OpenTelemetry, central SIEM và object archive region B. On-call, Support, Security và Finance đều cần một phần tín hiệu vận hành nhưng **không cần cùng một phạm vi raw logs**.

**Hiện trạng:**

- Application log `checkout-service` có status, order reference và đôi lúc raw `delivery_phone` trong exception do logger serialize entity.
- Dữ liệu từ stdout được collector đưa vào central index; backend mask phone trong dashboard chung nhưng **Search API vẫn giữ field**.
- Group `support-observability` là thành viên group `prod-operators`; thông qua role inheritance có `LOG_INDEX_READ_ALL`.
- Một support agent đã chuyển team nhưng membership cũ chưa bị bỏ.
- Role SIEM viewer không cho export, song cùng principal có `GetObject` archive bucket và KMS decrypt tại region B.
- Một scheduled report của cựu nhân viên vẫn gửi CSV theo ngày đến mailbox chung.
- Security incident responder dùng raw log grant không có TTL vì “thường xuyên cần”.
- Mẫu audit query ghi nguyên search string; một search string từng chứa synthetic bearer token.
- Collector/log retention của production là 30 ngày theo cấu hình ví dụ, archive B có versioning nhưng không có owner/expiry rõ.
- Khi thử restore log cũ vào staging, team dùng index mới chưa có field-level projection.
- Một incident đã đóng nhưng forensic raw export vẫn tồn tại ở shared drive.
- Team Compliance yêu cầu xác nhận “chỉ người có quyền mới xem log” vào cuối kỳ.

### Nhiệm vụ

1. Lập data inventory **producer → collector → index → archive → reports → DR restore**.
2. Phân loại từng loại dữ liệu/field và xác định **cái không nên log ngay từ nguồn**.
3. Tính effective access của support agent qua direct role, group inheritance, SIEM search API, object archive/KMS.
4. Xây ma trận actor–purpose–action–resource/field/time cho Support, SRE, Security và external vendor.
5. Thiết kế cách sửa `LOG_INDEX_READ_ALL` và wildcard grants mà không cắt quyền troubleshooting hợp lệ.
6. Đề xuất fixed field projection hoặc tách sensitive stream nếu backend không enforce field-level access.
7. Xác định JIT/raw-view flow cho incident responder và biện pháp thu hồi sau ticket close.
8. Xem scheduled report mailbox và file export cũ: **quyền nào, bản nào cần xử lý riêng**?
9. Kiểm tra storage bucket và KMS tại B vì sao SIEM viewer deny chưa đủ.
10. Sửa producer log thay vì chỉ mask ở UI; xác định retention/hold và secret response nếu log từng chứa credential.
11. Thiết kế audit-of-log-access dùng event metadata mà không lưu search string PII.
12. Lập workflow access review với owner, snapshot, decisions, actions, provider effective verification.
13. Đề xuất 12 negative tests bao phủ alternate paths, revoked sessions, old copies, trace attrs, role inheritance và restore.
14. Chọn KPI bảo đảm những cải thiện là **giảm quyền thừa và tăng coverage**, không phải chỉ ít alerts.
15. Lập báo cáo cuối kỳ trung thực về **phần đã xác minh và phần UNKNOWN**.

### Hướng giải tham khảo

| Phát hiện | Hướng xử lý | Kiểm chứng |
| --- | --- | --- |
| Raw phone trong exception | Sửa logger/DTO, bỏ full entity serialization; xử lý log tồn lưu theo policy. | Synthetic marker không xuất hiện ở stdout/collector/index. |
| UI mask, Search API raw | Server-side projection/field controls hoặc restricted store. | API/client không nhận raw field với viewer role. |
| Support group inheritance | Rà soát nested membership, giảm `READ_ALL`, cấp scoped viewer/JIT. | Effective permissions sau thay đổi bị thu hẹp. |
| Agent chuyển team | Revoke role/group, session/token, saved dashboards theo scope. | Principal test bị deny, không chỉ HR ticket. |
| Archive Get+Decrypt | Tách IAM/KMS, restrict raw restore/export. | Direct storage + key path không thể bypass. |
| Scheduled reports | Chấm dứt job/token và xem recipients/artifacts cũ. | Không có delivery mới, copy cũ có disposition owner. |
| Security raw grant vĩnh viễn | Thay bằng JIT, incident purpose và TTL; emergency runbook. | Grant expiry thực, post-use audit. |
| Raw search audit | Thay bằng query category, window/asset/decision và opaque ref. | Audit không chứa synthetic token. |
| Archive retention không owner | Review data categories, DR/hold obligations và copy cleanup. | Có owner, schedule và targeted disposal proof. |
| Restore tới staging | Isolated restore, current IAM/field policy và synthetic tests trước serving. | Không lộ raw logs cho developer. |
| Raw forensic export | Restricted evidence vault nếu hợp lệ, disposition/copies review. | Recipient/ACL/retention và verification boundaries. |

### Báo cáo mẫu tóm tắt

> Đã rà soát các grants tại SIEM, nhóm IAM và archive/KMS thuộc scope checkout production. Quyền kế thừa `LOG_INDEX_READ_ALL` của nhóm Support đã được giảm; đường truy vấn trực tiếp và archive được kiểm thử bằng principal/test data. Quyền raw-view của Security chuyển sang JIT theo incident, có expiry. Một scheduled export và bản copy cũ đang được xử lý theo retention/owner. Chưa thể chứng nhận phạm vi một tích hợp vendor chưa cung cấp đủ quyền truy xuất metadata; finding còn mở với chủ sở hữu và ngày review.

**Tiêu chí đạt:** Không chỉ kiểm role có trong giao diện. Người học cần tìm **đường dữ liệu gốc và quyền hiệu lực**, giảm raw PII trước ingestion, bảo vệ query/API/export/restore, xử lý evidence và bản sao tồn lưu, và nói rõ giới hạn kiểm chứng.

## 39. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — review inherited grants

Một analyst chỉ được duyệt `SEARCH_MASKED` trong service X, nhưng nhóm của họ có wildcard view tới service Y, nơi logs chứa request bodies. Hãy mô tả cách xác minh effective permissions và giải pháp để không tự mở quyền khi service Z ra đời.

### Bài tập B — không có truy cập gần đây

Một account có role archive read/decrypt nhưng không hoạt động suốt một năm. Nó thuộc DR runbook đang chờ thảm họa. Có nên tự revoke? **Gợi ý:** xem recovery purpose, approved emergency workflow, key/identity durability, drill và SoD; unused không đủ kết luận.

### Bài tập C — investigator cần raw log gấp

Một security responder có incident ticket hợp lệ nhưng dashboard masked không cung cấp thông tin để xác minh secret exposure. Hãy thiết kế `VIEW_RAW_EVENT` JIT, quyền theo time/index/field, evidence vault, audit, post-use review và action expiration.

### Bài tập D — quyền đã bỏ nhưng file vẫn còn

Một user bị revoke khỏi SIEM, nhưng scheduled job vẫn gửi CSV tới bên ngoài và họ đã có file download. Mô tả những phần có thể kiểm soát, phần không thể thu hồi và trạng thái remediation nên ghi.

### Bài tập E — log access audit làm lộ thêm PII

Audit hệ thống ghi nguyên `query_string`, trong đó analyst đã tìm bằng email/token. Hãy điều chỉnh schema để đủ điều tra query abuse nhưng tránh một nguồn PII mới.

### Bài tập F — review không biết archive ở region B

Reviewer chỉ có quyền SIEM và không thể list bucket/KMS grants ở region B. Họ có thể ký `COMPLIANT` cho toàn pipeline không? **Gợi ý:** không; ghi coverage gap, owner và plan lấy effective permissions.

### Câu hỏi nhanh

1. Vì sao log có thể chứa PII dù không phải bảng business data?
2. Access review khác log access audit như thế nào?
3. Quyền `SEARCH_MASKED` khác `EXPORT_RAW` ở đâu?
4. Vì sao wildcard group khó phát hiện role creep?
5. `GetObject` + `Decrypt` có thể bypass log viewer role không?
6. Có thể suy “không ai đọc” nếu không có audit event không?
7. Vì sao UI-only masking chưa đủ?
8. JIT phải gắn những điều kiện nào?
9. Quyền xem pod logs qua Kubernetes RBAC có tự redact stdout không?
10. Vì sao collector/service account cũng phải review?
11. Khi nào cần review event-driven thay vì chờ lịch?
12. Scheduled reports có còn chạy sau user offboard không?
13. Vì sao retention và legal hold không thể giải quyết bằng delete tất cả?
14. Query count/time filters có thể rò thông tin gì?
15. Audit-of-audit có cần phân quyền/retention riêng không?
16. Kết quả review `REVOKE_APPROVED` có khác `EFFECTIVE_DENIED`?
17. DR restore log cũ cần áp những policy nào?
18. Nếu provider không hỗ trợ field-level RBAC, có lựa chọn kiến trúc nào?
19. Vì sao không nên đặt email làm metric label?
20. Làm sao đo review coverage khi có logs và copies chưa kiểm kê?

**Gợi ý nền tảng:** Với mỗi grant, trả lời **ai – purpose – action – asset/field/tenant/time – cách cấp quyền – expiry – access paths – evidence – retention**. Từ một quyền trong UI không thể kết luận toàn bộ log ecosystem đã được bảo vệ.

## 40. Anti-pattern thường gặp

**“Log chỉ dành cho kỹ sư nên không cần phân loại.”** Logs, traces và metrics có thể chứa dữ liệu cá nhân, secret và business events.

**“Read-only user không thể gây rò.”** Search raw và export cho phép sao chép, ghép dữ liệu.

**“Ẩn điện thoại trong dashboard là đã mask dữ liệu.”** API, archive, export, Kafka/DLQ và developer tools có thể có raw field.

**“Một role viewer trong SIEM cho biết toàn bộ quyền.”** Group inheritance, service tokens, object IAM, KMS và backups tạo đường khác.

**“Không có activity nghĩa là quyền không nguy hiểm.”** Unused raw access vẫn có thể bị chiếm hoặc lạm dụng.

**“Review theo quý nên không cần xử lý offboarding hôm nay.”** Role changes, incident close và new assets cần event-driven review.

**“Tài khoản DR không dùng nên xóa.”** Có thể làm mất khả năng ứng cứu thảm họa; phải review purpose và drill.

**“Mọi Security đều cần raw log vĩnh viễn.”** Nhiều tác vụ dùng metadata, field projection hoặc JIT.

**“Audit ghi toàn bộ raw search queries là tốt nhất.”** Nó có thể chép email, token, SQL literals vào kho giám sát mới.

**“Tự approve quyền do mình cấp.”** Thiếu separation of duties và evidence độc lập.

**“Đã revoke IAM trong console là mọi session đã ngừng.”** Token cache, alternate roles và scheduled reports có thể còn.

**“Xóa log khi thấy secret là xong.”** Cần revoke/rotate credential, xử lý copies, retention/hold và source logger.

**“SIEM không có alerts nên không ai xem trái quyền.”** Connector mất coverage hoặc audit có điểm mù.

**“Role đã approve nghĩa là review hoàn tất.”** Quyết định cần effective-change verification và unknown-path reporting.

**“Cứ log mọi request body để debug.”** Biến log thành kho dữ liệu lớn ngoài purpose với bề mặt truy cập rộng.

**“Chỉ sửa log level khi thấy PII.”** Mức log có thể giảm volume nhưng không loại sensitive fields ở các đường lỗi khác; cần contract và tests.

**“Thời hạn retention chung áp cho mọi logs.”** Security evidence, debug, finance và privacy contexts có nhu cầu khác nhau.

**“Mọi object archive đều có cùng quyền với SIEM.”** IAM/KMS/cross-region access thường có policy độc lập.

**“Link export hết hạn là file đã biến mất.”** Artifact và bản recipient download vẫn tồn tại.

**“Query trả 403 là đủ chứng minh deny toàn hệ thống.”** Phải xét API khác, backup, storage, KMS và privileged routes.

**“Thấy PII thì cấm mọi truy cập log.”** Giảm dữ liệu ở nguồn và cấp đúng role/time/field cho nghiệp vụ hợp lệ tốt hơn phá observability.

**“Audit immutable thì giữ vĩnh viễn.”** Integrity không thay review retention, legal hold và quyền riêng tư.

## 41. Checklist triển khai Log access review

- [ ] Mọi log/traces/metrics/audit stream có owner, classification, purpose và retention reference.
- [ ] Data map bao phủ producer, collector, broker/DLQ, index, archive, copies, reports, backups và vendor channels.
- [ ] Đã kiểm raw secret/PII trong HTTP body/header/query, SQL bind values, stack traces, span attributes và metric labels.
- [ ] Có structured logging field allowlist và redaction trước ingestion hoặc tại trust boundary sớm nhất khả thi.
- [ ] Không lưu raw tokens/password/full account credentials trong logs khi không có căn cứ thật sự.
- [ ] IAM review bao gồm direct grants, nested group inheritance, wildcard roles, service identities và admin bypass.
- [ ] Mỗi actor/grant gắn approved purpose, resource, tenant, field/time/action và expiry phù hợp.
- [ ] Phân biệt LIST, MASKED SEARCH, RAW VIEW, EXPORT, SHARE, RETENTION CHANGE, DELETE và DECRYPT.
- [ ] Không cấp `VIEW_RAW` chỉ vì role `VIEW_LOGS` hoặc quyền vận hành logging platform.
- [ ] Query backend thực thi tenant/time/field restrictions, không mask raw response ở UI.
- [ ] Nếu backend không hỗ trợ required field-level security, đã tách restricted stream/index hoặc dùng scoped gateway.
- [ ] Query DSL/filter fields có allowlist; query count/time window/inference risks được review.
- [ ] Rate/volume monitoring phát hiện nhiều truy vấn nhỏ hoặc bulk export trái purpose.
- [ ] Export/download/scheduled report là action riêng có approval, recipient, TTL, artifact lifecycle.
- [ ] Saved dashboards/scheduled jobs có owner/expiry và không sống mãi sau offboarding.
- [ ] Archive/object storage/KMS/direct APIs được kiểm tra ngoài SIEM dashboard roles.
- [ ] Kubernetes `pods/log`, node/exec access và central collector paths được review.
- [ ] APM, OTel baggage/spans, database slow query và audit logs có policy nội dung và quyền riêng.
- [ ] Collector, SIEM automation, DLP scanner, backup agent, vendor API tokens có scope/owner/rotation.
- [ ] JIT và break-glass có incident/assignment, step-up, time limit và post-use review.
- [ ] Có SoD cho người cấp quyền, reviewer, người quản lý retention và evidence/audit.
- [ ] Scheduled review cadence theo risk và triggers khi offboard, đổi team, incident close, schema/role drift.
- [ ] Effective permission snapshot bao gồm role inheritance, provider policies và coverage limitations.
- [ ] Review decisions có justification, owner và version, không tick bulk approve không bằng chứng.
- [ ] Revoke/reduce đã được áp ở IAM/platform, sessions/tokens và backend routes có xác minh.
- [ ] Không coi `REVOKE_APPROVED` hoặc API 200 là `EFFECTIVE_ACCESS_DENIED`.
- [ ] Logs của log access có metadata tối thiểu, không raw query/PII/token và có integrity/retention riêng.
- [ ] Audit-of-audit/access to incident evidence có quyền và SoD phù hợp.
- [ ] Legal/dispute hold và forensic requirements được xem trước khi xóa logs/archives.
- [ ] Source log cleanup tách với archive/backup, export, cache, test và external recipient copies.
- [ ] Restore log archive áp lại current IAM/field/tenant/deletion policies trước serving.
- [ ] Data copies cross-region và nonproduction có approved purpose, owner, expiry và controls tương ứng.
- [ ] Có policy-as-code và PEP thực thi thật, audit failure policy đã được phê duyệt theo risk.
- [ ] Negative tests dùng synthetic data cho cross-tenant, inherited grants, JIT expiry, export và archive bypass.
- [ ] Coverage gaps của SIEM/IAM/KMS/archives được đánh dấu UNKNOWN thay vì compliant.
- [ ] KPI theo dõi privileged grants, revocation verification, log content findings, export/retention drift và owner backlog.
- [ ] Review closure nêu đúng scope đã xác minh, hạn chế, residual risks, owner và next review.
- [ ] Không coi viết policy/Markdown hoàn tất là bằng chứng đã thực hiện Content QA hoặc enforcement production.

## 42. Tổng kết

**Log access review** là cách bảo vệ **dữ liệu quan sát và quyền đối với dữ liệu ấy** trong cùng vòng đời. Log không mặc định là dữ liệu vô hại: application logs, database audit, traces, metrics labels, incident alerts, support bundles và backups có thể chứa **PII, secret, định danh liên kết hoặc thông tin bảo mật hệ thống**. Quyền truy cập phải được đánh giá theo **actor, assignment, purpose, action, resource/field/tenant/time, IAM inheritance, key/backup paths và thời hạn**.

Một chương trình hiệu quả kết hợp **data inventory, classification, source minimization, structured logging, effective permissions review, scoped query/export PEP, JIT/break-glass, independent audit, retention/hold, deletion/copy reconciliation và continuous verification**. Quy trình review không hoàn tất khi chủ sở hữu chỉ nhấn Approve/Revoke: cần biết thay đổi đã thực thi ở SIEM, API, object archive, KMS, service accounts và các bản xuất có liên quan, đồng thời ghi nhận trung thực nơi chưa đủ visibility.

**Tiêu chí cuối không phải “càng nhiều người xem được log càng dễ debug” hoặc “khóa sạch logs là an toàn”**, mà là **đúng người và dịch vụ nhận đúng tín hiệu cần thiết cho đúng mục đích, log không tích tụ dữ liệu nhạy cảm ngoài nhu cầu, mọi đường đọc/xuất/khôi phục có quyền và retention rõ ràng, và kết quả review được chứng minh bằng quyền hiệu lực thực sự thay vì phỏng đoán**.







