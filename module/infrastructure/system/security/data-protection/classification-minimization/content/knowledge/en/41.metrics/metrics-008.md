# DLP incident count — Đo lường số sự cố mất kiểm soát dữ liệu dựa trên bằng chứng và phạm vi giám sát

## 1. DLP incident count là gì?

**DLP incident count** là số lượng **sự cố liên quan đến chính sách ngăn thất thoát dữ liệu (Data Loss Prevention — DLP)** đã được xác định theo một **quy tắc phân loại, gom nhóm, trạng thái và cửa sổ thời gian rõ ràng**. Chỉ số này giúp tổ chức hiểu những tình huống dữ liệu nhạy cảm bị **cố gắng chia sẻ, xuất, tải lên, sao chép hoặc công bố ngoài phạm vi được phép**, đánh giá hiệu quả kiểm soát và ưu tiên khắc phục.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, DLP incident count được sử dụng để đo việc thực thi chính sách **kiểm kê, phân loại và gắn nhãn dữ liệu, giới hạn mục đích sử dụng, tối thiểu hóa trường dữ liệu, masking, retention, deletion và quản trị bản sao/recipient**. DLP monitoring là một lớp quan sát; chỉ số này không tự thay thế các biện pháp phòng ngừa, kiểm tra quyền hoặc các quyết định về nghĩa vụ lưu giữ.

Ví dụ: một nhân viên thử xuất danh sách 500 khách hàng ba lần tới cùng một địa chỉ ngoài tổ chức; export bị chặn trước khi file được tạo; DLP sinh 3 events và 3 alerts. Sau triage, cả ba có thể thuộc **một case chính sách** với ba attempts bị chặn. Nếu mỗi lần được tính là một "confirmed data breach", dashboard sẽ sai cả số lượng lẫn mức độ tác động.

Ngược lại, nếu một email đã gửi chứa tập dữ liệu của ba tenants tới ba recipients không được phê duyệt, tổ chức có thể có **một incident case với nhiều affected scopes**, hoặc nhiều incidents nếu các luồng và nghĩa vụ xử lý độc lập theo contract. Không có cách đếm đúng nếu chưa xác định **grain**.

### 1.1. Cần phân biệt ba câu hỏi

1. **Đã quan sát bao nhiêu tín hiệu DLP?** — `event_count` hoặc `alert_count`.
2. **Đã phân loại bao nhiêu sự cố độc lập?** — `DLP incident count`, theo rule và quyết định triage.
3. **Có bao nhiêu trường hợp dữ liệu thực sự bị tiết lộ hoặc phát tán?** — `confirmed_disclosure_count`, chỉ khi có bằng chứng phù hợp.

Ba câu hỏi này có thể cho kết quả khác nhau; không nên gộp vào một KPI màu đỏ.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt DLP signals, policy violations, blocked attempts, security incidents và confirmed disclosures.
2. Định nghĩa measurement contract về **incident identity, inclusion/exclusion, cửa sổ thời gian và denominator**.
3. Thiết kế taxonomy theo classification, actor, source, destination, action, purpose và control outcome.
4. Correlate nhiều events/alerts thành case có bản ghi nguyên nhân và evidence.
5. Tách severity, triage confidence, policy state và impact confirmation.
6. Thiết kế SQL, dashboard và Prometheus/OpenTelemetry metrics tránh đếm trùng và high-cardinality labels.
7. Đo năng lực DLP với coverage, precision, recall estimation, detection lag và blocked vs delivered outcomes.
8. Tích hợp use cases email, endpoint, cloud, SaaS, API, public sharing, logs, CI, AI/LLM và vendors.
9. Bảo vệ privacy trong evidence và báo cáo, không sao chép raw sensitive content vào SIEM.
10. Viết test cho correlation, time windows, duplicate events, false positives, policy changes và partial evidence.
11. Triển khai runbook phân tích bất thường, containment, cleanup copies và cải tiến prevention.
12. Báo cáo số liệu kèm giới hạn xác minh, không suy "không có cảnh báo" là "không có rò rỉ".

## 2. Ngôn ngữ đo lường: event, alert, violation, case và incident

Các nhà cung cấp DLP sử dụng những tên trường khác nhau. Một hệ thống đếm đáng tin phải có **taxonomy nội bộ**, tách khỏi vendor naming.

| Thuật ngữ | Định nghĩa làm việc | Có nên tự là một incident? |
|---|---|---|
| **Activity** | Hành động gửi email, upload, download, export, clipboard, print | Không |
| **DLP signal/event** | Sensor quan sát hoạt động hoặc policy match | Không |
| **DLP alert** | Điều kiện cảnh báo được kích hoạt | Không |
| **Policy match** | Nội dung/hành động phù hợp rule detector | Không tự xác nhận dữ liệu nhạy cảm |
| **Prevented attempt** | Hành vi không được phép đã bị chặn đúng scope | Có thể là incident theo policy, nhưng **không là confirmed disclosure** |
| **Policy violation** | Hành vi thực tế trái một policy có hiệu lực | Cần triage, authorization/context |
| **Security case** | Bản ghi investigation/correlation và owner | Có thể chứa nhiều alerts |
| **DLP incident** | Trường hợp được xác nhận hoặc đủ điều kiện ghi nhận theo measurement contract | Có; đây là đơn vị đếm |
| **Confirmed disclosure** | Bằng chứng dữ liệu đã đến đối tượng ngoài phạm vi | Một outcome, không mặc định cho mọi DLP incident |
| **False positive** | Signal match nhưng không phải vi phạm theo quyết định có căn cứ | Thường loại khỏi confirmed count, vẫn theo dõi detector |
| **Benign/approved activity** | Hoạt động đúng purpose/recipient/approval | Không phải incident |
| **Near miss** | Hành vi có nguy cơ nhưng được chặn trước tác động | Có thể theo dõi riêng |
| **Incident reopened** | Case cũ mở lại vì bằng chứng mới hoặc tái vi phạm | Quyết định ID/count rõ, tránh double count |
| **Duplicate detection** | Nhiều collectors quan sát một hoạt động | Deduplicate/correlate |
| **Unverified/unknown** | Thiếu dữ liệu để xác định vi phạm/impact | Giữ pending, không gán thành success |

### 2.1. Một incident có thể gồm nhiều events

Ví dụ nhân viên upload cùng file qua web app ba lần, endpoint agent ghi 3 attempts và web proxy ghi thêm 3 events. Nếu cùng một actor, asset, recipient, policy và causal workflow, tổ chức có thể gom thành **một incident với six observations**. Số events vẫn có giá trị làm metric riêng cho prevention/behavior, nhưng không tự nâng incident count.

### 2.2. Một event có thể dẫn tới nhiều workstreams

Một file gửi nhầm chứa thông tin của hai khách hàng doanh nghiệp có thể cần privacy, contractual notification và security response khác nhau. Không ép mỗi affected subject/tenant thành một incident duy nhất hay nhiều incidents mặc định; lưu affected memberships/impact dimensions riêng với **case granularity đã được duyệt**.

### 2.3. DLP incident khác pháp lý "data breach"

Một attempted export bị chặn có thể là DLP policy incident nhưng không có bằng chứng dữ liệu đến recipient. Ngược lại, một confirmed personal-data breach có thể xảy ra qua channel không được DLP giám sát. **Không dùng `DLP_incident_count` thay trực tiếp số breach phải thông báo theo luật**; assessment đó cần người có thẩm quyền, căn cứ, nội dung và hoàn cảnh cụ thể.

### 2.4. Không chỉ dựa vào action `block` hoặc `allow`

Một agent báo blocked nhưng payload đã đến vendor trước khi block hoàn tất; một audit-only rule báo allowed nhưng dữ liệu là synthetic test hợp lệ. Kết quả yêu cầu các trường **enforcement point, timing, channel, delivery evidence và current policy**. Khi không rõ, ghi `outcome_unknown`.

## 3. Phạm vi áp dụng theo module bảo vệ dữ liệu

DLP signals chỉ hữu ích khi hiểu **dữ liệu nào nhạy cảm và vì sao việc chuyển dữ liệu bị coi là ngoài mục đích**.

### 3.1. Những nguồn dữ liệu thuộc phạm vi kiểm soát

- Dữ liệu định danh: contact, account, government IDs, thanh toán.
- Dữ liệu nhân sự, hợp đồng, hỗ trợ khách hàng và tài liệu mật.
- Dữ liệu hành vi có thể liên kết: device IDs, precise timestamps, event history.
- Dữ liệu đã mask/tokenize nhưng vẫn tái liên kết được.
- Cơ sở dữ liệu, backups, snapshots và exports production.
- Logs, traces, exception reports, CI artifacts và test fixtures.
- AI prompts, responses, RAG chunks, embeddings và evaluation outputs.
- Secrets, credentials, certificates và key material.
- Aggregates nhỏ hoặc reports có drill-through không được phép.
- Dữ liệu được giữ bởi external processors/subprocessors.

### 3.2. Không mọi dữ liệu nhạy cảm có cùng mức rủi ro

DLP policy phải gắn với **classification label, data categories, source lineage, tenant scope và effective audience**. Một bảng có một cột email của khách hàng khác một backup full database. Nhưng file thiếu email vẫn có thể có stable IDs làm tái nhận diện. Test/detection cần đánh giá content và provenance, không chỉ regex.

### 3.3. Dữ liệu bị gửi ngoài tổ chức không luôn vi phạm

Địa chỉ giao hàng gửi qua API đã phê duyệt cho đối tác logistics là hoạt động cần thiết; support ticket gửi cho vendor theo DPA và giới hạn fields có thể hợp lệ. DLP triage phải xét **purpose, contract, recipient, user approval, field minimization và thời gian lưu**. Không biến mọi external traffic thành "incident".

### 3.4. DLP không bao phủ tất cả đường lộ

Một endpoint compromise, privileged DB query hoặc SaaS-to-SaaS connector có thể không phát event từ một DLP sensor cụ thể. `0 incidents` của sensor đó là **0 observed incidents trong scope hiện có**, không phải kết luận tổ chức không có sự cố.

## 4. Threat model và các tình huống DLP thường gặp

| Kênh | Hành động cần quan sát | Đường lộ/nhầm đếm |
|---|---|---|
| Email | Attachment, body, forwarding, BCC | Một email với nhiều người nhận, retries |
| Cloud upload | Upload file to personal drive/bucket | Proxy + CASB cùng bắt một transfer |
| SaaS collaboration | Create public/anyone link | Access grant không đồng nghĩa đã download |
| Endpoint | USB copy, clipboard, print, screen capture | Offline attempts, local cache |
| Web/API | Bulk export, responses outside scope | Một API request tạo nhiều objects |
| Database | SQL dump, backup download, query extraction | Queries/events không bằng files materialized |
| Git/CI | Secret pushed, artifact published | Commit history, forks, duplicate scanners |
| Logs/APM | Raw PII/tokens automatically captured | Một source→nhiều telemetry sinks |
| Messaging | Kafka event, DLQ, webhook payload | Message fan-out và replay |
| Third-party | Vendor receives excess fields | Contractual purpose vs actual recipient |
| AI/LLM | Prompt upload, file attachment, tool call | Redacted vs raw prompt, model provider retention |
| Public dashboards | Guest/embed, drill-through, download | Public configuration vs observed access |
| Backups/restore | Old data copy resurrected | No current egress event but privacy impact |

### 4.1. Xây outcome model theo attack path

~~~mermaid
flowchart TD
  A["Sensitive source / data lineage"] --> B["Attempted action"]
  B --> C["DLP policy evaluation"]
  C --> D{"Decision / enforcement"}
  D -->|"Blocked before transfer"| E["Prevented attempt"]
  D -->|"Warn / override"| F["Approved or unapproved override review"]
  D -->|"Allowed / audit-only"| G["Destination/path verification"]
  E --> H["Policy incident or near miss"]
  F --> I["Check purpose, recipient, evidence"]
  G --> I
  I --> J{"Outside approved scope?"}
  J -->|"No"| K["Approved or false positive"]
  J -->|"Yes / unknown"| L["Incident investigation"]
  L --> M["Confirmed impact / no observed impact / unknown"]
~~~

### 4.2. Không coi interception thành công là đồng nghĩa an toàn tổng thể

Một endpoint agent chặn file ở browser nhưng nhân viên đã gửi bản khác qua email hoặc file tồn tại trong shared drive có quyền rộng. DLP incident case nên liên kết **related attempts và known copies**, đồng thời giữ outcome cho từng attempt; không đơn giản đánh dấu toàn case `blocked_no_impact` từ một event.

### 4.3. Intent không phải điều kiện duy nhất

Một sự cố DLP có thể vô ý hoặc có chủ đích. Số incident không tự đo "nhân viên xấu"; attribution cần trustable actor identity và investigation. Service accounts hoặc automation tạo leaks ngoài ý muốn vẫn cần xử lý. Không suy ý định con người từ policy match.

## 5. Measurement contract cho chỉ số DLP incident count

Một hợp đồng đo lường cần cố định **đơn vị, nguồn event, case identity, inclusion rules, thời gian và phạm vi báo cáo**. Nó phải được version hóa để thay rules không làm sai trend.

### 5.1. Bảng hợp đồng

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| `metric_id` | `dlp_confirmed_policy_incidents` | Tên không gộp alerts |
| `unit` | Distinct incident cases | Không phải event count |
| `grain` | Incident ID × metric version | Một incident một đơn vị |
| `time_basis` | `first_detected_at` | Cửa sổ theo lần phát hiện đầu |
| `source_scope` | Approved DLP sensors và cases | Nêu những kênh còn thiếu |
| `included_states` | `VALIDATED_POLICY_INCIDENT` | Cần triage đủ điều kiện |
| `excluded_states` | `FALSE_POSITIVE`, `APPROVED_ACTIVITY` | Không ghi nhận vi phạm |
| `pending_states` | `TRIAGE_PENDING` | Báo riêng |
| `dedupe_rule` | Canonical incident identity | Ngăn duplicate |
| `reopen_rule` | Reopen same case vs new causal episode | Tránh double count |
| `case_owner` | Security/data governance | Trách nhiệm |
| `classification_version` | Label/policy epoch | Giải thích reclassification |
| `reporting_timezone` | UTC, hiển thị timezone có chuyển đổi | Không lệch kỳ |
| `definition_version` | v1 | Trend có thể so sánh |
| `coverage_fields` | Sensors, last scan, gaps | Không có cảnh báo ≠ an toàn |

### 5.2. Ví dụ YAML

~~~yaml
dlp_incident_measurement_contract:
  metric_id: dlp_confirmed_policy_incidents
  version: v1
  owner: security-and-data-governance
  grain: canonical_incident_ref
  time_basis: first_detected_at
  timezone: UTC

  include_incident_states:
    - validated_policy_incident
    - active_investigation_confirmed
    - contained_confirmed
    - closed_confirmed

  exclude_incident_states:
    - false_positive
    - approved_activity
    - duplicate_case_merged

  report_separately:
    - triage_pending
    - blocked_attempts
    - confirmed_disclosures
    - enforcement_unknown
    - sensor_coverage_gaps

  incident_identity:
    use_stable_case_ref: true
    preserve_merge_history: true
    reopening_same_case_not_new_count: true
    new_causal_episode_requires_new_decision: true

  publication:
    include_definition_version: true
    include_data_cutoff: true
    include_maturity_window: true
    include_detection_coverage: true
    no_unqualified_breach_claim: true
~~~

Đây là **DSL minh họa** cho policy metrics, không phải cấu hình có sẵn của một DLP vendor, SIEM hoặc Prometheus.

### 5.3. Measurement contract phải được kiểm tra cùng policy

Nếu policy mới định nghĩa `bulk_export_threshold` khác trước, số alerts/vi phạm có thể thay dù hành vi giống nhau. Dashboard cần đánh dấu ngày đổi rule, coverage và triage model, hoặc tính lại các kỳ so sánh khi có đủ raw event metadata được phép.

### 5.4. Không dùng số incidents làm mục tiêu "phải về 0" bằng mọi giá

KPI đơn lẻ có thể khuyến khích tắt DLP sensor, mute rules hoặc không mở case. Kết hợp prevention, detection, coverage, triage latency, disclosure outcomes và data minimization để đo đúng hiệu quả.

## 6. Một incident được nhận diện bằng gì?

Không thể dedupe chỉ bằng text message, email sender hoặc raw file hash. Một **canonical incident identity** cần phản ánh **cùng episode/chuỗi hành động liên quan** và được ghi rõ cách quyết định.

### 6.1. Các chiều correlation

- Trusted actor/workload identity, không chỉ user-supplied email.
- Source dataset/asset lineage và classification.
- Tenant/workspace/account và owner.
- Intended và actual recipient/destination.
- Action type: email, upload, export, share, print, API, commit.
- Policy rule và approval status ở thời điểm xảy ra.
- Causal workflow/case/request/job hoặc file resource identity.
- Time proximity và state/attempt sequence.
- Effective transfer state và known derivatives.
- Sensor/provider event IDs và de-dup history.

### 6.2. Dedupe nhiều lớp

~~~text
Raw observations
  -> idempotent event dedupe by provider_event_id
  -> link equivalent sensor observations to action_ref
  -> correlate action_refs into causal episode
  -> map episode to canonical incident_ref after triage
  -> publish distinct incident count
~~~

Hai sensors thấy một upload không tạo hai independent incidents. Ba uploads liên tiếp của cùng actor/asset/recipient có thể là một case nhưng vẫn giữ `attempt_count=3`. Ngược lại, hai separate data disclosures ở khác recipients với tác động khác có thể cần hai cases dù cùng user và file.

### 6.3. Không dùng một cửa sổ thời gian duy nhất để ghép mọi thứ

Một actor tạo hai file khác nhau cách nhau 30 giây không tự là một incident; cùng file được retry sau 60 phút có thể vẫn một episode. Dùng identifiers có bằng chứng, purpose/recipient và triage; time windows chỉ là gợi ý correlation, không phải oracle tuyệt đối.

### 6.4. Lưu quyết định merge/split

Khi hợp nhất hai cases sau triage, giữ `merged_into` và lịch sử để không mất alert/evidence. Khi tách một case thành hai incidents độc lập, ghi causal rationale và time basis. Historical metrics cần recalculation có audit, không âm thầm thay số.

### 6.5. Không hash PII làm incident ID công khai

Hash email hoặc user ID vẫn có thể bị suy đoán. Sử dụng opaque/random canonical refs, protected mapping và RBAC. Không dùng full recipient address, filename chứa khách hàng hoặc signed URLs làm Prometheus labels.

## 7. Incident lifecycle và điều kiện đi vào số đếm

### 7.1. State machine minh họa

~~~mermaid
flowchart TD
  A["Sensor match / raw event"] --> B["Normalized alert"]
  B --> C["Deduplicated investigation case"]
  C --> D{"Triage decision"}
  D -->|"Approved / false positive"| E["Excluded; detector analytics"]
  D -->|"Insufficient evidence"| F["Pending review"]
  D -->|"Policy violation verified"| G["Validated DLP incident"]
  G --> H["Impact: prevented / delivered / unknown"]
  H --> I["Containment and copy/recipient review"]
  I --> J["Closed with scope & evidence"]
  F --> D
  J --> K["Reopen if new evidence / recurring episode"]
  K --> C
~~~

### 7.2. States không thay nhau được

| State | Ý nghĩa | Mặc định có vào confirmed count? |
|---|---|---|
| `SENSOR_EVENT` | Observation kỹ thuật | Không |
| `ALERT_OPEN` | Policy detector phát signal | Không |
| `TRIAGE_PENDING` | Chưa xác nhận vi phạm | Không, báo pending |
| `APPROVED_ACTIVITY` | Hoạt động đúng scope/purpose | Không |
| `FALSE_POSITIVE` | Rule match sai/không phù hợp | Không |
| `DUPLICATE_MERGED` | Case duplicate | Không tính thêm |
| `VALIDATED_POLICY_INCIDENT` | Có đủ điều kiện xác nhận vi phạm DLP theo contract | Có |
| `IMPACT_UNKNOWN` | Vi phạm nhưng chưa xác định exposure | Có thể count incident, không count confirmed disclosure |
| `PREVENTED_NO_DELIVERY_OBSERVED` | Chặn và không thấy delivery trong evidence scope | Incident/near miss theo contract, không tự là breach |
| `DELIVERY_OBSERVED` | Destination nhận payload theo source | Kiểm classification/scope để xác định confirmed disclosure |
| `CONTAINED` | Đã ngăn tiếp diễn tại đường được kiểm | Giữ count incident |
| `CLOSED` | Workflow đóng có evidence/exceptions | Giữ count incident |
| `REOPENED` | Có bằng chứng mới hoặc xử lý tiếp | Không tự tăng count nếu cùng case |

### 7.3. Tách trạng thái xử lý và trạng thái tác động

Một case có thể **closed operationally** nhưng còn backup/recipient confirmation pending theo policy đã phê duyệt. Ngược lại, một case vẫn đang điều tra nhưng delivery đã confirmed. Lưu `investigation_state`, `policy_decision`, `enforcement_outcome` và `disclosure_assessment` độc lập.

### 7.4. Công bố counts theo time window trưởng thành

Triage có thể hoàn tất sau vài ngày; báo cáo “số validated incidents được phát hiện trong tuần” ở thời điểm hôm nay có thể thay khi pending cases được review. Ghi **data cutoff, maturity window, pending backlog** và trạng thái provisional/revised.

### 7.5. Đóng case không xóa incident khỏi lịch sử

Incident count của tháng trước thường tính số incidents đã xảy ra/phát hiện, không giảm khi chúng được closed. Một metric riêng `open_incident_backlog` mới phản ánh tồn đọng. Không nhầm stock (các cases đang mở) với flow (new incidents trong kỳ).

## 8. Outcome taxonomy: blocked, delivered, accessed và unknown

### 8.1. Mức bảo đảm theo evidence

| Outcome | Ví dụ | Điều có thể kết luận |
|---|---|---|
| `ACTION_DENIED_PRE_TRANSFER` | Proxy chặn request trước egress | Attempt đã bị chặn tại điểm đó |
| `OBJECT_NOT_CREATED` | Export service từ chối tạo file | Không có file do workflow đó tạo |
| `UPLOAD_ACCEPTED` | Vendor endpoint nhận request | Có transfer đến endpoint; nội dung cần xác minh |
| `EMAIL_SUBMITTED` | Mail relay nhận để xử lý | Chưa chắc recipient đã mở/nhận thành công |
| `DELIVERY_CONFIRMED` | Destination/provider xác nhận delivery đủ scope | Payload đến bên nhận theo contract/logs |
| `PUBLIC_ACCESS_CONFIGURED` | Anyone-link active | Có khả năng truy cập qua path |
| `PUBLIC_REACHABILITY_VERIFIED` | Authorized probe đọc được test object/path | Publicly reachable theo path/test |
| `DOWNLOAD_OBSERVED` | Log provider có download event đủ tin cậy | Có hoạt động tải được ghi nhận |
| `EXFILTRATION_CONFIRMED` | Investigation đủ chứng cứ data ngoài scope | Impact được xác lập |
| `NO_DELIVERY_OBSERVED` | Không thấy delivery trong logs scope | Không chứng minh tuyệt đối không ai nhận |
| `ENFORCEMENT_UNKNOWN` | Endpoint offline/proxy timeout | Không thể khẳng định block/allow |

### 8.2. Một blocked incident vẫn có giá trị prevention

Một attempted export được DLP chặn có thể cần tư vấn, thay permissions, chỉnh workflow hoặc review hành vi. Tổ chức có thể count nó là `validated_prevented_incident` theo contract, đồng thời đặt `confirmed_disclosure=false`. Không vì muốn count thấp mà bỏ những near misses quan trọng.

### 8.3. DLP "allow" không có nghĩa activity approved

Một rule ở audit-only mode có thể chỉ quan sát và cho phép transfer, trong khi purpose/recipient chưa được phê duyệt. Triage dựa policy thực, không dựa binary enforcement action.

### 8.4. Không tự suy confirmed exposure từ "public share"

Public link đã mở tạo potential exposure, nhưng không chứng minh ai đã download. Một bị lộ active credential lại có nguy cơ bị lạm dụng dù chưa có access evidence. Tách incident likelihood/severity và observed impact.

## 9. Severity, confidence và impact là ba trường khác nhau

### 9.1. Severity theo risk và business context

| Yếu tố | Câu hỏi |
|---|---|
| Classification | Public/Internal/Confidential/Restricted? |
| Data volume | Một contact hay full DB dump? |
| Linkability | IDs/pseudonyms/free text có thể nhận diện không? |
| Destination | Approved processor, personal email, public endpoint hay unknown? |
| Effective access | Named recipient hay anonymous Internet? |
| Enforcement | Chặn trước transfer hay delivered? |
| Duration | Exposure kéo dài bao lâu, có biết mốc bắt đầu không? |
| Tenant scope | Một tenant hay nhiều tenants? |
| Existing obligations | Privacy, contract, retention, legal hold, DR? |
| Containment | Có revoke link/rotate token/dừng sync không? |
| Copies | Có downloads, CDN caches, vendor copies, forks, backups? |
| Actor trust | Actual user/service identity đáng tin đến đâu? |

### 9.2. Confidence là chất lượng bằng chứng

Một DLP detector match regex số định danh có thể high policy-match confidence nhưng low actual-sensitive-data confidence nếu test fixture có cấu trúc tương tự. Một CASB sensor có high confidence về upload event nhưng không biết vendor đã lưu bản sao nào. Đánh giá và lưu riêng `detection_confidence`, `classification_confidence` và `impact_evidence_quality`.

### 9.3. Không định nghĩa "Critical" bằng count events

Một lần public full customer dump có thể Critical; 500 attempts bị chặn trước egress có thể là một recurring governance issue với impact khác. Ưu tiên theo **data risk và observed/possible consequences**, không chỉ số event hoặc số incident.

### 9.4. Severity có thể thay sau triage

Nếu case ban đầu `medium` vì thought synthetic, sau xác minh source là customer production raw data thì severity tăng. Dashboard theo severity có thể thay lịch sử tùy **snapshot-of-severity** hay **current-severity** contract; cần chú thích và audit decision changes.


## 10. Classification và source provenance quyết định ý nghĩa của incident

### 10.1. Một policy match phải liên kết được nguồn dữ liệu

Một file `customers.csv` có thể chứa dữ liệu thật, synthetic fixtures hoặc dữ liệu đã được loại bỏ identifiers. Chỉ dựa filename hoặc một regex không đủ. DLP signals nên nối được tới **source asset, classification label, data categories, transformation history và approved sharing scope**.

| Trường metadata | Mục đích |
|---|---|
| `source_asset_ref` | Định danh tài sản nguồn |
| `lineage_version` | Biết output được tạo từ transformation nào |
| `classification` | Mức nhạy cảm có hiệu lực |
| `classification_policy_version` | Giải thích thay đổi labels |
| `data_categories` | Contacts, payments, credentials, free text |
| `synthetic_provenance` | Data fixture giả hoàn toàn hay transformed production |
| `approved_purpose_ref` | Mục đích xử lý |
| `recipient_contract_ref` | Bên nhận đã phê duyệt |
| `record_scope_ref` | Dataset/tenant/subject scope được phép |
| `masking_contract_ref` | Output có được lọc/che đúng rule không |
| `retention_ref` | Thời hạn và nghĩa vụ giữ |
| `approval_ref` | Điều kiện ngoại lệ còn hiệu lực |

### 10.2. Dữ liệu masked vẫn có thể gây incident

Một export đã mask email nhưng giữ unique account IDs, chính xác timestamps và ZIP codes vẫn có thể tái nhận diện. Nếu output được gửi tới recipient không có purpose/contract, đó vẫn có thể là vi phạm DLP. Không gán `no_sensitive_data` chỉ vì detector không thấy chuỗi email.

### 10.3. Classification drift phải dẫn tới re-evaluation

Một document có nhãn Internal và đã được public theo ngoại lệ; sau đó được overwrite bằng restricted customer records mà share link không đổi. Event về **content/label change** phải cập nhật DLP assessment; không chỉ dựa new sharing events.

### 10.4. Content inspection không được tạo thêm bản sao

Một DLP engine có thể tải file để scan, gửi nội dung tới vendor AI/DLP khác, giữ snippets trong evidence hoặc sao sang log. Ngay trong giám sát, phải tuân **minimization, authorization, retention, source data labeling và recipient governance**. Ưu tiên metadata-first và approved classifiers tại đúng trust boundary; samples cần giới hạn, bảo vệ và chỉ khi cần.

## 11. Phân loại incident theo điểm phát sinh và data flow

### 11.1. Email và collaboration

Một email có nhiều recipients, attachment và forwarded replies. Correlation phải dùng email/message IDs đáng tin, attachment/source refs và recipient decisions. **Một email gửi tới ba recipients** có thể là một transfer episode với ba impacted recipients; không mặc định count=3 incidents. DLP blocked trước SMTP handoff khác email đã accepted by relay hoặc delivered.

### 11.2. Cloud/object storage và public sharing

Cấu hình bucket ACL, public website hosting, CDN route hoặc `anyone_with_link` có thể tạo exposure mà không có outbound upload event mới. DLP case nên kết hợp configuration change, effective audience evaluation, content classification và access/download logs khi có. Public grant có thể bị higher-level deny chặn; tránh false confirmed exposure chỉ vì có grant.

### 11.3. API và bulk exports

Một export request có thể tạo nhiều CSV parts, signed download links hoặc temporary objects; số HTTP requests, object copies và incidents khác nhau. Liên kết job ID, approved field/row scope, tenant, recipient, retention và delivery. Nếu export bị chặn trước materialization, đó là prevention outcome; nếu object tồn tại trong bucket accessible, thêm copy/recipient reconciliation.

### 11.4. Endpoint: USB, clipboard, print và screenshots

Endpoint agent có thể ghi attempt nhưng không biết liệu user đã dùng thiết bị ngoài phạm vi kiểm soát hoặc chụp màn hình qua camera. Không lấy thiếu event thành không có dữ liệu bị sao chép. Test policies theo managed workspaces và quyền thiết bị được phép; không tự ý kiểm tra dữ liệu riêng trên thiết bị cá nhân.

### 11.5. Git/CI và development artifacts

Một secret trong public Git history, CI log, screenshot, heap dump hoặc debug artifact có thể tạo nhiều events từ scanning các commits. Chỉ xóa file ở HEAD không loại forks/caches/history. Incident cần root cause và scope of copies, không count mỗi lần scanner chạy thành một breach.

### 11.6. Messaging và observability

Kafka records, dead-letter queues, access logs, tracing baggage và APM may auto-capture sensitive payloads. DLP sensors ở API gateway có thể không phát hiện broker/log sinks. Một event được fan-out tới ba sinks khác nhau cần representation of recipients, chứ không chỉ source transport.

### 11.7. AI/LLM, RAG và model services

Một người có thể dán hợp đồng vào chatbot cá nhân, app gọi LLM provider với unredacted prompt, tool agent xuất data qua function call hoặc RAG service đưa chunks vào prompt/logs. DLP detector cần hiểu **payload, recipient/provider, policy-allowed purposes, logging/retention terms, tool egress và data classification**. Một safety filter của model không đồng nghĩa provider không nhận nội dung.

### 11.8. Vendor-to-vendor transfers

Một processor có thể gửi data cho subprocessor hoặc copy sang SaaS connector khác. Một receipt/contract không tự bảo đảm DLP incident visibility. Cần vendor inventory, agreement về audit/incident notification và trạng thái `external_channel_coverage_unknown` khi không có direct sensors.

## 12. Multi-tenant và nhiều data subjects: đừng nhân incident tùy tiện

### 12.1. Incident grain khác affected-tenant grain

Một file chứa data từ tenant A và B được upload một lần có thể là **một incident case** với hai impacted tenants. Nếu mỗi tenant cần impact report riêng, dùng relationship table `incident_affected_scopes` thay vì nhân đôi cùng canonical case trong global incident count.

### 12.2. Ví dụ định lượng

~~~text
Episode 1:
  Source: export job E1
  Action: upload file F1 to unapproved destination D1
  DLP observations: endpoint event, proxy event, CASB event
  Affected tenants: A, B
  Triage: one validated policy incident
  Incident count (global) = 1
  Event count = 3
  Affected-tenant memberships = 2
  Confirmed disclosures = depends on delivery evidence
~~~

Khi dashboard hiển thị incidents by tenant, incident Episode 1 có thể xuất hiện trong hai tenant groups. **Tổng tenant-group counts = 2** nhưng global distinct count vẫn 1; không cộng các groups để suy global incidents.

### 12.3. Hạn chế access vào incident metadata

Ngay cả khi không lộ file contents, một tenant biết tên recipient, other tenant IDs, legal hold hoặc số hồ sơ của tenant khác có thể là lộ metadata. Dùng trusted tenant scope, role-based case access và protected affected-scope mapping.

### 12.4. Mục đích có thể khác theo tenant

Một export với tenants A/B có thể được phép cho A nhưng chưa được approve cho B. Triage cần lưu **approved_vs_unapproved_scope** theo membership; không dán cùng vi phạm cho toàn bộ rows nếu không đúng.

### 12.5. Không dùng requester-supplied tenant làm nguồn sự thật

DLP webhook hoặc HTTP request có `X-Tenant-ID` do client gán phải được kiểm với trusted identity, resource ownership và data lineage trước khi công bố case hoặc ra quyết định containment.

## 13. Kiến trúc đo đếm: từ sensor đến incident metrics

~~~mermaid
flowchart TD
  A["Endpoint / email / CASB DLP"] --> E["Authenticated ingestion + dedupe"]
  B["Cloud/SaaS sharing monitors"] --> E
  C["API/export/DB event monitors"] --> E
  D["Git/CI/APM/AI egress telemetry"] --> E
  E --> F["Normalize event taxonomy"]
  G["Data catalog / classification"] --> H["Policy and recipient evaluation"]
  F --> H
  H --> I["Correlate action and episode"]
  I --> J["Case registry with canonical IDs"]
  J --> K["Triage: valid / approved / false / pending"]
  K --> L["Impact and containment states"]
  L --> M["Versioned measurement snapshots"]
  M --> N["Dashboard + Prometheus/SIEM"]
  J --> O["Response & copy/recipient reconciliation"]
  O --> J
  P["Coverage/health/last successful scan"] --> M
~~~

### 13.1. Sensor ingestion không quyết định incident

Một email gateway hoặc CASB có thể gửi raw alerts. Trung tâm nên verify source, normalize identities, correlate events và **có triage policy** trước khi vào confirmed count. Không để connector `severity=high` tự đổi thành confirmed incident.

### 13.2. Discovery event và case state có độ trễ

Một case có thể được phân loại sau vài giờ hoặc ngày. Vì vậy real-time counts `new_alerts` và validated incidents theo weekly cohort có thể khác nhau. Dashboard nên có **provisional count, pending backlog và last reconciled/cutoff**, không cập nhật "final" ngay khi alert mới vào.

### 13.3. Nguồn sự thật về incident

Cần canonical case registry có audit trail hoặc event-sourced state có reconciliation. Tránh tính từ ticket titles không chuẩn hoặc đếm từng SIEM alert document như independent incidents. Nếu teams có cases ở nhiều systems, nên map case IDs và merged relationships vào một incident identity.

### 13.4. Lưu đủ evidence nhưng không raw payload mặc định

Sự kiện normalized nên chứa opaque asset/actor/recipient refs, policy version, outcome, confidence, time, target type và protected evidence pointer. Không cần full email body, signed URL hoặc raw customer file trong metric database.

### 13.5. Pipeline failure là tín hiệu độc lập

Nếu email DLP connector offline, đếm incidents giảm không chứng minh controls hiệu quả. Phải có `sensor_status`, event lag, dropped/unparsed events, permission errors, coverage by channel và alert on monitoring blind spots.

## 14. Sự kiện DLP chuẩn hóa và provenance

### 14.1. JSON event minh họa

~~~json
{
  "event_ref": "evt-dlp-opaque-42",
  "source_event_ref": "vendor-event-42",
  "sensor_ref": "approved-email-dlp",
  "sensor_contract_version": "sensor-v3",
  "event_type": "dlp.policy_match",
  "action_ref": "action-opaque-42",
  "source_asset_ref": "catalog/customer-contact-export",
  "asset_version_ref": "version-2",
  "tenant_scope_ref": "tenant-opaque-A",
  "actor_ref": "actor-opaque-9",
  "source_classification": "confidential",
  "matched_data_categories": ["customer_contact"],
  "destination_class": "external_unapproved",
  "recipient_ref": "recipient-opaque-X",
  "channel": "email",
  "operation": "send_attachment",
  "policy_ref": "dlp-approved-recipient-v4",
  "policy_match": true,
  "enforcement_action": "block",
  "enforcement_point": "pre_transfer_gateway",
  "delivery_evidence_state": "no_delivery_observed_at_gateway",
  "sensor_occurred_at": "2026-11-30T08:00:00Z",
  "received_at": "2026-11-30T08:00:02Z",
  "evidence_protected_ref": "protected/dlp-events/42",
  "raw_sensitive_content_in_event": false
}
~~~

Tất cả values là giả, không phải schema của một vendor cụ thể. `delivery_evidence_state` chỉ mô tả scope của gateway; không bảo đảm không có đường giao hàng khác.

### 14.2. Verify provenance và chống giả mạo

Một endpoint công khai nhận JSON `{"enforcement_action":"block"}` có thể bị attacker gọi để che incident thật. Cần verify provider identity (signing/mTLS/OAuth theo contract), transport, tenant/account, schema version, event ID và replay protection trước khi lưu và tính metrics.

### 14.3. Missing fields không được biến thành negative evidence

Nếu sensor chỉ gửi `action=block` mà không có timing, không tự điền `no_delivery=true`. Nếu không biết classification, ghi `classification_unknown` và review; không mặc định Public.

### 14.4. Sensitive metadata vẫn cần kiểm soát

`actor_ref`, `source_asset_ref` và `recipient_ref` có thể linkable. Hạn quyền, retention và audit của event store; không đưa full IDs vào metrics labels hoặc Slack notification. Một hash của email không tự anonymous.

### 14.5. Timestamp semantics

- `occurred_at`: thời điểm sensor biết hoạt động, không phải luôn actual first exposure.
- `received_at`: lúc collector nhận event.
- `first_detected_at`: mốc ban đầu của case theo measurement contract.
- `triaged_at`: lúc quyết định vi phạm/false positive.
- `contained_at`: hành động hạn quyền đã được xác minh.
- `closed_at`: case đóng.
- `evidence_cutoff_at`: dữ liệu dùng để tính báo cáo.

Không trộn các thời điểm khi so sánh quarters. Nếu nguồn timestamp thiếu timezone, phải normalize/trust source theo contract, không đoán.

## 15. Correlation và suppression: khi nào gộp, khi nào tách?

### 15.1. Tầng de-duplication kỹ thuật

Dedup by `sensor_ref + source_event_ref` (hoặc provider identity tương đương). Nếu một source gửi duplicate với same event ID, chỉ ingest một observation, nhưng vẫn ghi telemetry retry/duplicate. Nếu source_event_ref không ổn định hoặc thiếu, cần fallback theo provider contract, không dùng raw payload làm dedupe key công khai.

### 15.2. Tầng equivalent-action correlation

Một HTTP upload có thể được CASB, network proxy và endpoint agent quan sát. Dùng request/job refs, trusted source/destination IDs, stable resource version, time window và causal direction để biết có một action. Gộp về `action_ref`, giữ cả ba observations và sensor confidence.

### 15.3. Tầng incident episode

Một case có thể chứa nhiều actions liên quan cùng purpose misuse (retry, attempted alternative channel). Quy tắc:
- Cùng workflow/asset/recipient/policy và close temporal association → candidate gộp.
- Khác recipient purpose, independent disclosure hoặc khác incident root cause → candidate tách.
- Repeated independent behavior sau case đã containment/closed → cần triage có phải **new episode** không.
- Không gộp mọi events của một actor trong 24h chỉ vì cùng user.
- Không chia cases theo số files của một bulk export nếu cùng episode, trừ policy yêu cầu granular.

### 15.4. Suppression đúng scope

| Tình huống | Lựa chọn phù hợp |
|---|---|
| Synthetic controlled test | Tag test-case và exclude khỏi production incident KPI |
| Approved recipient/export | Approved activity, lưu decision reference |
| Known false-positive pattern | Fix detector + time-bound scoped suppression |
| Repeated identical sensor alerts | Deduplicate, không bỏ event audit |
| Existing open case same episode | Attach observation, giữ one incident identity |
| New affected tenant/version | Reassess impact, không auto suppress |
| Policy exemption hết hạn | Re-open review, không dùng approval cũ |
| Sensor health degraded | Alert coverage gap, không mute incident detection |

### 15.5. Suppression không được che chính sách mới

Nếu data classification tăng từ Internal lên Restricted hoặc recipient approval hết hạn, rule phải được áp lại. Không dùng exception vô hạn dạng `allow_*.csv` hoặc ignore toàn tổ chức chỉ để giảm dashboard count.

### 15.6. Sửa correlation phải có version

Một thay đổi từ "one case per user/day" sang "one per causal export episode" có thể làm count giảm mạnh mà hành vi không đổi. Lưu `correlation_rule_version`, reprocess history khi được phép, hoặc annotate structural break. **Không gọi đó là cải thiện DLP thực tế** nếu chỉ đổi phép nhóm.

## 16. False positives: chất lượng detector và ảnh hưởng tới count

### 16.1. Những nguyên nhân điển hình

- Regex trùng test identifiers hoặc dummy payment numbers.
- Dữ liệu đã được phê duyệt gửi đúng processor nhưng recipient allowlist thiếu.
- DLP match filename nhạy cảm nhưng content là public catalog.
- Một customer ID được hash và context không cho liên kết; risk assessment chưa cập nhật.
- Public link bị chặn bởi higher-level deny nên reachability claim sai.
- Event đẩy từ sandbox test lẫn vào production telemetry.
- Source classification label lỗi hoặc stale.
- Sensor phát lại events sau upgrade.
- Policy rule scope rộng, false match trên non-sensitive text.

### 16.2. False positive không đồng nghĩa mọi thứ an toàn

Một signal sai về email không loại trừ data vẫn bị lộ qua unmonitored API hoặc public bucket. Cần sửa detection rule/provenance, giữ coverage/triage. Không tự set mọi matched pattern mới thành `ignore` từ một case.

### 16.3. Chỉ số phụ quan trọng

\[
\operatorname{TriagePrecision}
=
\frac{\text{validated policy incidents in reviewed cases}}
     {\text{all reviewed candidates with a final decision}}
\]

Nếu metric dùng case-level denominator, phải dedupe trước; không lấy số raw alerts làm denominator rồi so với incident cases. Precision là **tỷ lệ theo tập đã review**, có thể chịu selection bias; không tự đo recall.

### 16.4. "Not reviewed" không phải "false positive"

Khi backlog lớn, không được đặt các case chưa xử lý thành false positive để làm đẹp precision. Giữ `TRIAGE_PENDING`, priority/owner, age và deadline. Nếu sampling, phải công bố selection method và confidence limitations.

### 16.5. Feedback loop

Mỗi false positive có căn cứ nên xem: detection logic, approved recipient mapping, classification source, test fixtures, account/role context và matching semantics. Dùng versioned regression tests; đừng chỉ mute một user/destination vĩnh viễn.

## 17. False negatives, blind spots và zero-incident claims

### 17.1. Không thấy cảnh báo không chứng minh không có leak

Lý do:
- DLP không triển khai ở một channel hoặc account.
- Agent offline/disabled, egress qua personal network.
- API/cloud connector thiếu IAM permissions.
- Payload encrypted/compressed/binary không inspect được.
- Data nằm trong images, PDFs, free text, encodings hoặc nested objects.
- SaaS-to-SaaS integration và third-party exports ngoài visibility.
- Dữ liệu mới được gắn nhãn sensitive sau khi event đã xảy ra.
- Sensor chỉ kiểm file uploads, bỏ public links/BI drill-through.
- Rule quá hẹp, regex không match dữ liệu linkable.
- Logs/sensor events dropped/rate-limited/backlogged.
- Credential abuse hoặc unauthorized DB access xảy ra ngoài egress rules.

### 17.2. Coverage metric cần được công bố cùng incident count

| Coverage axis | Ví dụ |
|---|---|
| `sensor_coverage` | Email, endpoint, SaaS, cloud, API, Git, AI |
| `account_coverage` | Cloud accounts/regions/tenants đã tích hợp |
| `asset_coverage` | Classified datasets vs unknown assets |
| `channel_coverage` | Transfers, shares, exports, downloads, logs |
| `inspection_capability` | Text, binary, encrypted, image/OCR, structured |
| `event_delivery_health` | Dropped events, ingestion lag, webhook validity |
| `policy_enforcement_coverage` | Block/audit-only/monitor mode |
| `recipient_visibility` | Internal + vendor/subprocessor coverage |
| `lookback_window` | Historical events available/retained |
| `detection_test_coverage` | Synthetic positive/negative scenarios |

### 17.3. Tách coverage của sensor với hiệu lực ngăn chặn

Một channel có sensor deployed 100% nhưng chỉ chạy audit-only, không chặn transfer. Ngược lại, một proxy có network restrictions mặc định có thể chặn mọi egress nhưng DLP events thiếu. Báo riêng **visibility**, **enforcement**, **policy**, **operational health**.

### 17.4. Synthetic challenge tests

Tạo các file/tokens synthetic trong isolated environment, thử các flows được phê duyệt để test DLP detects, blocks/warns theo contract. Không dùng dữ liệu khách production để kiểm scan, không public hóa thật token, không cố vượt kiểm soát bên ngoài test scope.

### 17.5. Không có known denominator cho mọi incident tiềm ẩn

True incident recall thường khó đo vì không biết toàn bộ missed incidents. Có thể đo **synthetic scenario detection rate** hoặc controlled audit sample coverage; không gọi đó là “99.99% phát hiện mọi leak” nếu dữ liệu chỉ là test fixtures.

## 18. Triage workflow, trách nhiệm và quyết định cuối

### 18.1. Ai làm gì?

| Vai trò | Trách nhiệm |
|---|---|
| DLP engineering | Detector quality, policy match, sensor health |
| SOC/security | Incident triage, containment, technical evidence |
| Data owner | Source classification, approved purposes, scope |
| Privacy/records | Personal data impact, legal hold, retention and notification assessment |
| Application/platform owner | API/export/DB/CI root cause and fixes |
| Vendor management | Third-party contract, deletion confirmation, escalation |
| Business process owner | Legitimate sharing workflow and usability |
| Auditor/governance | Measurement contract, traceability and quality of reported count |

### 18.2. Triage checklist

1. Verify sensor origin, event identity và resource/account/tenant.
2. Deduplicate cùng event/action và link với case hiện có.
3. Xác minh source data/labels/provenance và actual data categories.
4. Xác minh purpose, recipient, role, approval, contract và retention.
5. Phân biệt attempted, blocked, delivered, public-access configuration và actual access evidence.
6. Đánh giá data volume, blast radius, classification và trust boundaries.
7. Quyết định `APPROVED`, `FALSE_POSITIVE`, `PENDING` hoặc `VALIDATED_POLICY_INCIDENT`.
8. Gắn severity, confidence và impact outcome riêng.
9. Thực hiện containment/copy review theo quyền.
10. Ghi canonical case ref, decision rationale, approver và policy version.
11. Xác định affected scopes và external recipients.
12. Tạo hành động ngăn lặp, tests và post-incident reconciliation.

### 18.3. Tránh thiên vị theo actor

Một service account không nên mặc định được coi benign vì là automation; một nhân viên cũng không nên bị coi malicious chỉ vì endpoint agent match pattern. Dựa evidence, policy và context. Audit access tới actor attribution để tránh giám sát đời tư không cần thiết.

### 18.4. Không cần chờ mọi thông tin mới containment

Khi thấy restricted customer export exposed với valid path, có thể revoke unauthorized link hoặc rotate secret theo approved incident controls trước khi xác minh toàn bộ recipients. Nhưng không tự xóa dữ liệu/logs đang hold, không dùng root/admin quyền rộng vượt scope, và không gắn outcome confirmed khi chưa có evidence.

### 18.5. Triage result phải có người chịu trách nhiệm

Một case pending 30 ngày không phải “resolved by silence”. Cần assigned owner, reason, review deadline theo obligations và escalation. Deadline cụ thể lấy từ **policy/contract/law áp dụng**, không tự hardcode một con số chung.


## 19. Công thức Data Loss Prevention incident count

### 19.1. Canonical incident set

Gọi `I(W,v)` là tập **distinct canonical incident IDs** thỏa measurement contract version `v`, có `first_detected_at` thuộc cửa sổ `W` và đang ở trạng thái chính sách được phép tính tại data cutoff xác định.

\[
\operatorname{DLPIncidentCount}(W,v)
=
\left|\operatorname{distinct}\left(I(W,v)\right)\right|
\]

Điều kiện:
- `W` là khoảng nửa mở `[start,end)` theo UTC nếu contract quy định.
- `v` xác định inclusion, dedupe và classification rules.
- Các cases `TRIAGE_PENDING` không bị coi confirmed, nhưng báo tồn đọng riêng.
- Canonical IDs merged vào case khác không được tính lần thứ hai.
- `DATA_CUTOFF` xác định phiên bản state nào được quan sát khi tạo báo cáo.

### 19.2. Phân loại outcome để tránh sai ý nghĩa

\[
\operatorname{PreventedIncidentCount}
=
|\{i\in I:\operatorname{prevention}(i)=\mathrm{verified}\}|
\]

\[
\operatorname{ConfirmedDisclosureCount}
=
|\{i\in I:\operatorname{disclosure}(i)=\mathrm{confirmed}\}|
\]

Một incident có thể có **một attempt bị chặn và một attempt delivered**; khi đó có thể xuất hiện trong cả nhóm prevention-related incidents và confirmed disclosure theo định nghĩa, nhưng không được cộng hai nhóm để suy global count. Muốn nhóm loại trừ nhau, thiết kế `final_outcome_category` theo thứ tự ưu tiên và mô tả rõ.

### 19.3. Alert-to-incident ratio

\[
\operatorname{AlertsPerIncident}
=
\frac{\text{alerts liên kết tới validated incidents}}
     {\text{distinct validated incident count}}
\]

Đây là mức **alert fan-out/triage workload**, không phải tỷ lệ thành công hay mức rủi ro. Với denominator bằng 0, trả `N/A`; không chia 0 hay báo 0 một cách đánh lừa.

### 19.4. Incident rate theo hoạt động có thể so sánh

~~~text
validated_incident_rate_per_10000_eligible_transfers
= 10000
  * validated_incidents_in_scope_and_window
  / eligible_transfer_attempts_observed_in_same_scope_and_window
~~~

Nếu một case gồm ba attempts thì numerator incident-level và denominator attempt-level cần diễn giải thận trọng. Muốn rate của **transfer episodes**, denominator nên dùng canonical episodes cùng grain. Việc đưa 10.000 transfers làm chuẩn chỉ để đọc dễ, không phải một ngưỡng pháp lý.

### 19.5. Coverage-adjusted không phải phép nhân đơn giản

Nếu chỉ monitor 70% systems, không thể tự ước tính total incidents là `observed_count / 0.7` khi channels có risk, volume và policies khác nhau. Có thể dùng thống kê sampling/estimation riêng với assumptions và uncertainty, nhưng **không trộn estimate với observed validated count**.

### 19.6. Incident count theo nguồn, tenant và classification

Một incident có thể liên quan nhiều tenants/data categories. Global count dùng distinct ID; per-dimension breakdown dùng memberships. Tổng breakdowns **có thể lớn hơn global count**, nhất là classification hay tenant. Dashboard phải hiển thị ghi chú rõ.

## 20. Thời gian đo: occurrence, detection, validation và closure

### 20.1. Cửa sổ thời gian phải đúng đối tượng

| Time basis | Câu hỏi | Vấn đề |
|---|---|---|
| First attempted at | Khi nào hành vi bắt đầu? | Sensor có thể thiếu |
| First detected at | Khi nào hệ thống nhận biết? | Historical discoveries làm tăng count |
| First triaged/validated at | Khi nào xác nhận vi phạm? | Độ trễ triage tạo backlog |
| First delivered at | Khi nào dữ liệu tới recipient? | Không luôn có evidence |
| Contained at | Khi nào ngăn tiếp diễn? | Có nhiều paths/copies |
| Closed at | Khi nào kết thúc workflow? | Không phải ngày incident |
| Reopened at | Khi nào điều tra lại? | Không phải independent case tự động |

### 20.2. Half-open time window

Một báo cáo ngày UTC có cửa sổ `2026-11-30T00:00:00Z ≤ first_detected_at < 2026-12-01T00:00:00Z`. Half-open giúp một event đúng midnight chỉ thuộc một kỳ. Khi hiển thị Việt Nam, chuyển timezone rõ, không đổi underlying contract rồi so sánh số liệu như cùng kỳ.

### 20.3. Late-arriving evidence

Một incident detected ngày 27/11 nhưng chỉ được validated ngày 02/12 có thể được tính vào **cohort 27/11** nếu report định nghĩa theo first-detected-at với cutoff sau triage. Số provisional của tháng 11 thay đổi khi case được xác nhận: đây là **restatement có kiểm soát**, không phải lỗi nếu đã công bố maturity/cutoff.

### 20.4. Discovery of historical exposure

Một public share được tạo ba tháng trước nhưng lần đầu phát hiện hôm nay: `first_detected_at=today`, còn earliest plausible exposure start có uncertainty. Không tự ghi incident xảy ra hôm nay hoặc backdate ba tháng khi chưa có evidence. Giữ `first_known_exposure_at` và `first_detected_at` riêng.

### 20.5. Current-open backlog là stock, không phải flow

`open_dlp_incident_backlog(t)` là số cases validated chưa closed tại mốc t. `new_dlp_incidents(W)` là số cases first-detected trong W. Một case open dài hai tháng vẫn là **một case**, có thể nằm trong backlog cả hai tháng nhưng không tự là hai new incidents.

### 20.6. Reopen policy

Nếu cùng episode và new evidence làm thay impact, reopen **same canonical ID**. Nếu có new independent transfer sau sự cố đã contained, có thể là new case. Quyết định phải căn cứ causal separation, không chỉ reopen timestamp.

## 21. SQL data model cho một incident registry có thể kiểm toán

### 21.1. Tách events, cases, triage decisions và affected scope

~~~sql
-- PostgreSQL DDL minh họa, dùng opaque refs và synthetic metadata.
-- Cần bổ sung indexes, migrations, access control, constraint checking.
CREATE TABLE dlp_cases (
    incident_ref text PRIMARY KEY,
    canonical_incident_ref text NOT NULL,
    incident_state text NOT NULL,
    policy_decision text NOT NULL,
    severity text NOT NULL,
    enforcement_outcome text NOT NULL,
    disclosure_assessment text NOT NULL,
    first_detected_at timestamptz NOT NULL,
    last_observed_at timestamptz NOT NULL,
    contained_at timestamptz,
    closed_at timestamptz,
    policy_version text NOT NULL,
    correlation_version text NOT NULL,
    owner_ref text,
    evidence_ref text,
    updated_at timestamptz NOT NULL
);

CREATE TABLE dlp_events (
    event_ref text PRIMARY KEY,
    incident_ref text REFERENCES dlp_cases(incident_ref),
    sensor_ref text NOT NULL,
    provider_event_ref text NOT NULL,
    action_ref text,
    channel text NOT NULL,
    classification text NOT NULL,
    enforcement_action text NOT NULL,
    occurred_at timestamptz,
    received_at timestamptz NOT NULL,
    UNIQUE (sensor_ref, provider_event_ref)
);

CREATE TABLE dlp_affected_scopes (
    incident_ref text NOT NULL REFERENCES dlp_cases(incident_ref),
    affected_tenant_ref text NOT NULL,
    source_asset_ref text NOT NULL,
    recipient_ref text,
    impact_state text NOT NULL,
    PRIMARY KEY (incident_ref, affected_tenant_ref, source_asset_ref)
);

CREATE TABLE dlp_triage_history (
    decision_ref text PRIMARY KEY,
    incident_ref text NOT NULL REFERENCES dlp_cases(incident_ref),
    policy_decision text NOT NULL,
    reason_code text NOT NULL,
    reviewer_ref text NOT NULL,
    policy_version text NOT NULL,
    decided_at timestamptz NOT NULL,
    protected_evidence_ref text
);

CREATE TABLE dlp_metric_snapshots (
    metric_snapshot_ref text PRIMARY KEY,
    measurement_version text NOT NULL,
    data_cutoff_at timestamptz NOT NULL,
    generated_at timestamptz NOT NULL,
    coverage_status text NOT NULL,
    pending_case_count integer NOT NULL
);
~~~

Đây là thiết kế **để giải thích quan hệ**, không phải schema production hoàn chỉnh. `dlp_cases` cần có constraint đảm bảo `canonical_incident_ref` trỏ case hợp lệ hoặc cơ chế merge identity riêng. Trong hệ dùng multi-tenant, bắt buộc có RLS/application authorization trên cases/affected scopes, retention, protected evidence store và audit mutations.

### 21.2. Một event không nhất thiết có incident ngay

`dlp_events.incident_ref` có thể NULL khi ingestion chưa correlate. Không mất events, nhưng không tự đếm chúng như incident. Có thể tạo `action_refs`/`episode_refs` tables riêng cho correlation rõ hơn nếu số events lớn.

### 21.3. Merge/split cần historical lineage

Schema ví dụ cho phép `canonical_incident_ref`; nếu merge cases, cập nhật mapping/canonical case và giữ decisions. Trong thực tế nên có `dlp_case_aliases` hoặc immutable mapping history để tránh mất audit. Không tự overwrite canonical ID rồi quên sự kiện từng thuộc case nào.

### 21.4. Time-travel và reporting snapshot

Nếu `policy_decision` được sửa ngày 5/12, query lại snapshot báo cáo 30/11 sau đó sẽ ra kết quả khác. Muốn tái tạo historical report, dùng **append-only decision history/as-of querying** hoặc materialized frozen metric snapshot, nêu cutoff và measurement version. Bảng `dlp_metric_snapshots` ở trên chỉ lưu metadata; cần store calculated values hoặc khóa version để thực sự tái tạo report.

### 21.5. Không lưu raw payload trong registry

Các cột nên là opaque identifiers, bounded classifications, outcomes và protected evidence refs. Nếu cần forensic sample, quản lý trong incident evidence vault theo quyền/retention và minimize/redact. Không đưa full email, file path có PII hoặc prompt raw vào DB chỉ vì thuận tiện debug.

## 22. SQL queries tính incident count đúng grain

### 22.1. Đếm canonical validated incidents trong một kỳ

~~~sql
-- Minh họa: query current registry tại thời điểm chạy.
-- Báo cáo nghiêm ngặt theo historical cutoff cần snapshot/history as-of.
SELECT
    COUNT(DISTINCT canonical_incident_ref) AS validated_dlp_incident_count
FROM dlp_cases
WHERE first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND policy_decision = 'validated_policy_incident'
  AND incident_state <> 'duplicate_case_merged';
~~~

Query dùng distinct canonical ID để bỏ duplicate case refs. Nhưng khi một alias có `first_detected_at` khác canonical case, cần chọn **earliest canonical first-detection** trước khi lọc window, nếu không có nguy cơ một canonical incident được tính trong nhiều windows.

### 22.2. CTE canonical time basis chính xác hơn

~~~sql
WITH canonical_cases AS (
  SELECT
      canonical_incident_ref,
      MIN(first_detected_at) AS first_detected_at,
      BOOL_OR(policy_decision = 'validated_policy_incident'
              AND incident_state <> 'duplicate_case_merged') AS is_validated
  FROM dlp_cases
  GROUP BY canonical_incident_ref
)
SELECT COUNT(*) AS incidents_first_detected_in_window
FROM canonical_cases
WHERE is_validated
  AND first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

CTE vẫn dùng **current registry**, không phải historical state. Nếu một alias có timestamp thiếu hoặc issue linking, cần validation job. Production query nên dựa canonical case dimension có một verified `first_detected_at`, thay vì suy mọi quyết định từ aliases.

### 22.3. Đếm theo outcome mà không double count

~~~sql
SELECT
    disclosure_assessment,
    COUNT(DISTINCT canonical_incident_ref) AS incidents
FROM dlp_cases
WHERE policy_decision = 'validated_policy_incident'
  AND incident_state <> 'duplicate_case_merged'
  AND first_detected_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_detected_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY disclosure_assessment;
~~~

Đảm bảo chỉ có một **authoritative current outcome per canonical ID** trước khi aggregate. Nếu aliases có outcomes khác nhau, query này sẽ đếm một canonical incident trong nhiều outcome groups. Dùng canonical case table/CTE đã resolve business outcome, không cộng nhóm như exclusive khi chưa có rule.

### 22.4. Pending triage backlog

~~~sql
SELECT COUNT(DISTINCT canonical_incident_ref) AS triage_pending_cases
FROM dlp_cases
WHERE incident_state = 'triage_pending'
  AND policy_decision = 'undetermined';
~~~

Đây là current stock metric. Nếu cần pending within a cohort, thêm `first_detected_at` range; không lẫn với validated count.

### 22.5. Event fan-out per canonical incident

~~~sql
SELECT
    c.canonical_incident_ref,
    COUNT(DISTINCT e.event_ref) AS raw_events_observed,
    COUNT(DISTINCT e.sensor_ref) AS sensors_observing
FROM dlp_cases AS c
JOIN dlp_events AS e
  ON e.incident_ref = c.incident_ref
WHERE c.policy_decision = 'validated_policy_incident'
GROUP BY c.canonical_incident_ref;
~~~

Không dùng `COUNT(*)` sau join với `dlp_affected_scopes` nếu không muốn nhân event × tenant memberships. Nếu query joins nhiều many-to-many tables, **aggregate độc lập trước rồi join**.

### 22.6. Per-tenant incident memberships

~~~sql
SELECT
    s.affected_tenant_ref,
    COUNT(DISTINCT c.canonical_incident_ref) AS affected_tenant_incidents
FROM dlp_cases AS c
JOIN dlp_affected_scopes AS s
  ON s.incident_ref = c.incident_ref
WHERE c.policy_decision = 'validated_policy_incident'
GROUP BY s.affected_tenant_ref;
~~~

Số grouped theo tenant không cộng thành global count. Query thực phải có authorization cho viewer tenant; đừng cung cấp arbitrary tenant_ref query cho unauthorized client.

### 22.7. Số distinct attempts bị chặn

~~~sql
SELECT
    COUNT(DISTINCT e.action_ref) AS blocked_actions_observed
FROM dlp_events AS e
WHERE e.enforcement_action = 'block'
  AND e.received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND e.received_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND e.action_ref IS NOT NULL;
~~~

Đây là observed action count theo `action_ref`, không phải số incidents. Nếu block reporting không cho biết **đã chặn trước transfer hay sau transfer**, không tự gắn metric `prevented_disclosures`.

## 23. Prometheus/OpenTelemetry: publish metrics an toàn

### 23.1. Sự khác biệt giữa counter và gauge

- **Counter** cho newly validated incidents tại thời điểm triage hoặc events ingested: có thể dùng để đo throughput, nhưng phải chịu duplicate/reclassification/retractions nếu không có correction strategy.
- **Gauge** cho số incidents trong rolling/report window hoặc current open backlog được recompute từ canonical registry.
- **Histogram** cho triage/detection/containment latency theo scope phù hợp.
- **Health/coverage gauge** cho sensor up, last success, ingestion lag và known blind spots.

Với canonical incident count có thể được restate sau merge/false-positive, gauge từ authoritative registry/materialized report thường dễ đúng hơn cách `increment counter mỗi alert`.

### 23.2. Mẫu series minh họa

~~~text
# Số liệu giả, chỉ để giải thích semantics.
dlp_validated_incidents_in_window{period="2026-11",severity="high",channel_group="external_transfer"} 12
dlp_validated_incidents_in_window{period="2026-11",severity="critical",channel_group="public_sharing"} 2
dlp_current_open_incidents{severity="high"} 4
dlp_triage_pending_cases{channel_group="email"} 7

dlp_policy_match_events_total{sensor_class="email",action="blocked"} 138
dlp_unique_blocked_actions_total{channel_group="email"} 91
dlp_confirmed_disclosures_in_window{period="2026-11"} 3

dlp_sensor_coverage_ratio{channel_group="email"} 0.98
dlp_sensor_coverage_ratio{channel_group="cloud_saas"} 0.76
dlp_ingestion_errors_total{sensor_class="casb",reason="auth_failure"} 4
dlp_last_successful_ingestion_timestamp_seconds{sensor_class="email"} 1796000000
~~~

`period` label cần bounded retention để tránh vô hạn time series, hoặc lưu monthly report trong dashboard/data warehouse thay Prometheus. Nếu severity/channel groups trùng membership, **không cộng mọi series** rồi suy global incidents trừ khi dimensions được quy định mutually exclusive.

### 23.3. Tránh high cardinality và dữ liệu nhạy cảm

Không đưa `incident_ref`, `actor_ref`, email, destination URL, file path, customer ID, secret fingerprint hoặc tenant-sensitive names vào Prometheus labels. Chọn bounded values: severity, channel group, environment, classification tier, policy category, normalized outcome. Full evidence thuộc case store có RBAC.

### 23.4. Tách real-time event telemetry khỏi case-based metric

`dlp_policy_match_events_total` là counter theo signal; `dlp_validated_incidents_in_window` là kết quả triage/reconciliation. Không hiển thị chúng cùng label "DLP incidents" chỉ vì tiện dashboard.

### 23.5. Dữ liệu bị cũ/stale

Exporter ngừng cập nhật có thể để lại sample cũ; khi sensor offline, count giảm hay đứng yên không chứng minh incidents giảm. Publish `last_reconciliation_at`, `sensor_coverage`, `pending_case_count`, dataset cutoff và các warning về stale data.

### 23.6. Trace/log của hệ thống DLP cũng cần DLP

Một classifier có thể ghi matched snippet (email/secret) vào exception log hoặc span attributes. Test allowlist logs, tracing baggage, vendor APM, alert payload và retention để **measurement pipeline không tự gây incident mới**.

## 24. Dashboard: số incident cần hiển thị kèm độ chắc chắn

### 24.1. Các góc nhìn đề xuất

| Thành phần dashboard | Trả lời điều gì? |
|---|---|
| Validated DLP incident count | Bao nhiêu distinct incidents theo contract? |
| Pending triage backlog | Có bao nhiêu cases chưa ra quyết định? |
| Confirmed disclosure cases | Bao nhiêu cases có evidence actual disclosure? |
| Prevented incident cases | Bao nhiêu cases được chặn trước transfer theo chứng cứ? |
| New alerts vs cases | Mức duplication/noise của detectors? |
| Severity/classification | Rủi ro tập trung ở data types nào? |
| Channel/source/destination | Egress path nào cần prevention tốt hơn? |
| Affected tenant/subject scopes | Tác động đa tenant/nhóm, không nhân global count |
| Time to triage/contain | Năng lực phản ứng, trễ ở đâu? |
| False-positive review rate | Detector đang gây tải vận hành thế nào? |
| Synthetic detection coverage | Các patterns test có bị bỏ sót không? |
| Sensor health and blind spots | Bao phủ được bao nhiêu channels/accounts? |
| Policy version changes | Số tăng/giảm do rules thay đổi hay hành vi? |
| Copy/recipient reconciliation | Những nơi có dữ liệu còn tồn tại chưa xử lý? |
| Historical restatements | Kỳ nào thay đổi do triage/merges? |

### 24.2. KPI tile cần metadata rõ

Một ô “**12 DLP incidents**” nên có:
- `definition_version=v1`.
- Kỳ và `first_detected_at` as time basis.
- `data_cutoff_at` và trạng thái provisional/final.
- Included validated states.
- Scope providers/environments.
- Pending triage count.
- Sensor coverage/known gaps.
- Liên kết tới dashboard drilldown được phân quyền.

### 24.3. Không suy trend từ một trục duy nhất

Một tháng incidents tăng 40% có thể do vendor connector mới, policy stricter hoặc quality improvements. Một tháng giảm 50% có thể do sensor offline. Cần phân tích cohorts theo **same-scope channels**, exposure volume, data sensitivity, detection coverage và changes to policy.

### 24.4. Không so sánh teams nếu coverage/risk khác nhau

Team có đầy đủ DLP sensors sẽ có nhiều reported incidents hơn team chưa onboard. Một "leaderboard ít incidents nhất" có thể thưởng cho team thiếu quan sát. Đánh giá theo **coverage-adjusted context**, purpose risk và responsiveness thay vì raw ranks.

### 24.5. Dashboard cũng là tài sản dữ liệu

Incident counts theo tenant nhỏ, user, subject category hoặc timestamp có thể tiết lộ hành vi cá nhân và sự tồn tại của khách hàng. Áp RBAC, k-anonymity/small-group suppression nếu công bố rộng, retention cho analytics và không expose protected case refs cho unauthorized viewers.


## 25. Alerting, SLO và hiệu quả của chương trình DLP

### 25.1. Đo prevention và response, không chỉ số incidents

| Metric vận hành | Cách hiểu | Giới hạn |
|---|---|---|
| `attempts_blocked_pre_transfer` | Những actions được chặn trước egress theo sensor | Không là total attacks |
| `validated_prevented_incidents` | Distinct cases vi phạm có prevention outcome | Không là confirmed disclosures |
| `confirmed_disclosure_cases` | Cases có evidence delivery ngoài scope | Không mô tả toàn bộ bytes/recipients nếu scope thiếu |
| `triage_latency` | Từ detection đến decision | Policy backlog có thể bias |
| `containment_latency` | Từ detection đến verified containment | Không đồng nghĩa xóa mọi copies |
| `unknown_enforcement_cases` | Chưa biết allow/block outcome | Không được phân loại thành prevented |
| `evidence_completion_rate` | Cases có evidence theo schema | Evidence coverage chưa chắc adequate |
| `policy_match_precision` | Reviewed valid matches / reviewed candidates | Selection bias |
| `synthetic_detection_rate` | Controlled test scenarios được phát hiện | Không là true recall toàn tổ chức |
| `sensor_coverage` | Channel/accounts/assets có DLP deployed | Chưa chắc enforcement |
| `last_scan_age` | Độ cũ dữ liệu kiểm kê | Not exposure timeline |
| `reopened_case_rate` | Cases cần điều tra lại | Phụ thuộc reopening policy |
| `recipient_cleanup_pending` | Copies đã biết chưa giải quyết | Không gộp với DLP incident count |

### 25.2. Dùng SLO theo business risk và capability

Tổ chức có thể có mục tiêu xử lý nhanh hơn với Restricted data/public Internet so với internal-to-approved-team warning. Thời hạn cụ thể phải theo **risk policy, staffing, contract và pháp luật áp dụng**, không áp một con số phổ quát cho mọi organization.

### 25.3. Chất lượng alert phải đo bằng actionability

Một alert tốt giúp tìm đúng asset/tenant, approved purpose, effective recipient, timestamp, policy version, current outcome, owner và next action. Một alert chỉ ghi “Sensitive data detected” nhưng thiếu source/recipient có thể tạo backlog mà không giảm rủi ro.

### 25.4. Alert tăng đôi khi là cải thiện detection

Khi triển khai sensor mới ở cloud egress, số incidents mới có thể tăng vì phát hiện historical blind spots. Cần ghi mốc rollout và so comparable cohorts. Không kết luận controls tệ đi chỉ từ raw count.

### 25.5. Có trường hợp count giảm là cảnh báo

Nếu `dlp_policy_match_events_total` giảm đột ngột cùng lúc `sensor_coverage` xuống 40%, đó là monitoring degradation, không phải thành tích giảm mất dữ liệu. Cần health alerts khi connector bị lỗi, tokens hết hạn, ingestion queue backlog hoặc SIEM rule disabled.

### 25.6. Không tự auto-delete vì thấy một incident

DLP phát hiện file nhạy cảm ở bucket public không có nghĩa việc xóa ngay cả bucket là hợp pháp hoặc an toàn. Containment phù hợp thường là revoke public access, restrict routing, rotate secrets, chặn egress; deletion phải qua retention/legal hold/DR/tenant review riêng.

## 26. Evidence vault, privacy và data minimization trong metrics

### 26.1. DLP evidence có thể chính là bản sao dữ liệu nhạy cảm

Một DLP vendor có thể chụp matched snippet, mẫu nội dung, file hash, email headers, recipient, user ID hoặc full file. Việc lưu toàn bộ payload vào SOC ticket/SIEM không cần thiết có thể **tăng thêm rủi ro thất thoát và số lượng data copies**.

### 26.2. Evidence ở mức tối thiểu

| Evidence field | Có nên lưu? | Lưu ý |
|---|---|---|
| Opaque incident/event refs | Có | Protected mapping |
| Rule/policy version | Có | Cần tái tạo quyết định |
| Source asset/lineage ref | Có khi cần | Không raw filename chứa PII |
| Classification/data category | Có | Bounded tags |
| Actor/destination opaque refs | Có khi cần | RBAC và retention |
| Enforcement point/outcome | Có | Phân biệt observed vs inferred |
| Times/case decisions | Có | Normalize timezone |
| Data volume band | Có khi cần | Đừng ghi exact customer rows nếu không cần |
| Provider operation/audit ref | Có | Protected pointer |
| Raw email body/file bytes | Không mặc định | Chỉ exception với authority |
| Active secret/token | Không | Rotate/revoke, không đưa vào metrics |
| Signed URL | Không | Một bearer capability |
| Customer contact values | Không mặc định | Minimization |
| Full webhook payload | Chỉ khi security evidence thực sự cần | Restricted vault, TTL/hold |

### 26.3. Một audit event sau triage

~~~yaml
dlp_triage_audit_event:
  event_ref: evt-dlp-triage-42
  incident_ref: DLP-INC-OPAQUE-42
  canonical_incident_ref: DLP-INC-OPAQUE-42
  occurred_at: 2026-11-30T08:40:00Z
  decision: validated_policy_incident
  policy_version: dlp-monitoring-v4
  decision_reason_code: unapproved_external_recipient
  data_classification: confidential
  affected_tenant_scope_ref: protected/affected-scopes-42
  enforcement_outcome: blocked_pre_transfer
  disclosure_assessment: not_confirmed_for_observed_transfer
  evidence_ref: protected/dlp-evidence/42
  reviewer_ref: privacy-security-reviewer
  data_cutoff_at: 2026-11-30T08:40:00Z
  raw_customer_payload_in_audit: false
  raw_signed_link_in_audit: false
~~~

`not_confirmed_for_observed_transfer` chỉ nghĩa chưa có evidence confirmed disclosure trên đường được quan sát; không khẳng định zero exposure qua mọi kênh.

### 26.4. Evidence integrity và access control

- Verify origin/signature của provider callbacks theo contract.
- Bảo vệ logs/receipts khỏi sửa/xóa trái quyền; audit corrections.
- Tách rights xem incident metadata khỏi rights đọc forensic content.
- Đặt retention theo incident purpose/records hold, không giữ raw evidence vô hạn.
- Tránh đính kèm bản sao data vào nhiều tickets/chats/PRs.
- Hash/fingerprint có thể linkable; không coi chúng tự anonymous.
- Không biến audit retention exception thành lý do lưu full production payload mãi.

### 26.5. Dashboard không nên xếp hạng cá nhân công khai

DLP event volume theo từng nhân viên có thể bị hiểu sai nếu người đó xử lý workload lớn hoặc approved exports. Hạn quyền actor-level analytics, đánh giá purpose/workload và fairness; không dùng count như bằng chứng về động cơ hay hành vi xấu khi chưa điều tra.

## 27. Retention, deletion, copies và vòng đời incident

### 27.1. Sự cố DLP thường đi kèm copy đã phát sinh

Một export có thể đã được materialized trong bucket rồi gửi link cho vendor. Một email có thể được tải xuống, một notebook bị share, một Git commit bị fork hoặc một public CDN cache tồn tại. `DLPIncidentCount=1` không nói **bao nhiêu copies phải xử lý**.

### 27.2. Các metrics liên quan nhưng không cùng đơn vị

| Metric | Đơn vị |
|---|---|
| `dlp_incident_count` | Canonical incidents |
| `dlp_affected_asset_count` | Distinct affected source assets |
| `dlp_affected_tenant_count` | Affected tenants |
| `dlp_known_external_recipient_count` | Known recipients |
| `dlp_known_copy_target_count` | Copy locations in incident scope |
| `dlp_pending_copy_deletion_count` | Targets pending disposition |
| `dlp_confirmed_disclosure_count` | Incidents with confirmed disclosure |
| `dlp_notification_workflow_count` | Separate decisions/tasks, not incidents |
| `dlp_evidence_retained_copy_count` | Evidence objects governed separately |

Một incident có thể cần xử lý 10 known copies và ba recipients. Không nhân DLP incidents theo số copies, nhưng cũng không đóng case chỉ vì incident count đã được ghi.

### 27.3. Stop re-ingestion để tránh recurrence

Nếu CRM/export scheduler hoặc webhook retry tiếp tục tạo file/recipient copy sau containment, cần **source suppression, purpose checks, versioned deletion barrier, approved job changes và replay gate**. Một case mở lại vì cùng root cause không nên bị nhân một cách mù; nếu data tiếp tục được gửi đến new recipient sau containment, cần triage episode mới.

### 27.4. Soft deletion, backups và legal hold

Chỉ remove active sharing link không xóa downloaded copies hoặc provider backups. Một DLP incident có thể operationally contained, nhưng copies còn `RETENTION_WITH_REASON` hoặc `VENDOR_CONFIRMATION_PENDING`. Case closure statement phải tách **active exposure contained** khỏi **all copies resolved**.

### 27.5. Restore có thể tái tạo vấn đề

Một old snapshot có public ACL hoặc đã bị xóa subject có thể được restore, làm data tái xuất hiện trong QA/API/BI. Test restore gate áp current deletion ledger, data classification và access policy. DLP incident count tăng hay không tùy episode correlation; nhưng `restore_policy_violation_count` là metric bổ sung quan trọng.

### 27.6. Không dùng deletion confirmation như chứng cứ về zero breach

Vendor receipt xác nhận xóa active contact có thể là bằng chứng remediated target, không chứng minh trước đó không có unauthorized access. Incident exposure assessment và deletion confirmation là hai evidence domains khác nhau.

## 28. Policy as code cho DLP incident metrics và triage

~~~yaml
dlp_incident_metrics_policy:
  id: dlp-incident-count-v1
  owner: security-data-governance
  effective_version: 2026-11-30-v1

  scope:
    metric_unit: distinct_canonical_incident_case
    classification_policy_ref: governance/data-classification
    approved_purpose_and_recipient_ref: governance/data-sharing
    sources:
      - email_dlp
      - endpoint_dlp
      - cloud_and_saas_dlp
      - api_export_monitoring
      - git_ci_secret_and_data_scans
      - messaging_and_observability
      - ai_and_vendor_egress
    missing_source: coverage_gap_not_zero

  event_ingestion:
    authenticated_provider_source: required
    schema_and_account_mapping: required
    event_dedupe: required
    action_episode_correlation: required
    versioned_rules: required
    original_sensitive_payload_in_metrics: prohibited

  incident_decision:
    human_or_governed_automated_triage: required
    require_classification_and_approved_scope_review: true
    include:
      - validated_policy_incident
    exclude:
      - false_positive
      - approved_activity
      - duplicate_case_merged
    pending: report_separately
    reopening_same_episode: no_extra_incident
    split_or_merge: preserve_audit_history

  outcomes:
    blocked_attempt_not_confirmed_disclosure: true
    no_observed_delivery_not_proof_of_absence: true
    unknown_enforcement: separate_state
    confirmed_disclosure_requires_evidence: true
    multi_tenant_memberships_not_new_global_incidents: true

  measurement:
    cohort_by: first_detected_at
    timezone: UTC
    interval_semantics: half_open
    data_cutoff_and_maturity_window: required
    contract_and_correlation_versions: required
    historical_restated_counts: annotate
    current_open_backlog_separate_from_new_incidents: true

  safeguards:
    actor_and_recipient_refs: opaque_and_restricted
    raw_customer_values_in_logs_or_metrics: prohibited
    raw_signed_urls_in_alerts: prohibited
    physical_delete_without_hold_review: prohibited
    evidence_retention_ref: policies/dlp-evidence

  reporting:
    include:
      - validated_incident_count
      - pending_case_count
      - prevented_incident_count
      - confirmed_disclosure_count
      - false_positive_quality_metrics
      - channel_and_sensor_coverage
      - ingestion_freshness
      - recipient_and_copy_followups
    no_unqualified_data_breach_claim: true
    no_user_credential_metric_labels: true
    no_automatic_zero_safe_claim: true

  review_on:
    - new_dlp_vendor_or_sensor
    - policy_or_classification_change
    - case_correlation_or_merge_rule_change
    - new_data_recipient_or_export_channel
    - provider_outcome_semantics_change
    - legal_hold_or_retention_change
    - unusual_count_drop_with_coverage_gap
    - reimport_or_restore_incident
~~~

Đây là **DSL minh họa**, không phải cấu hình chạy trực tiếp trong một SIEM hoặc DLP product. Một implementation thật cần policy engine, privileged review decisions, provider adapters, tests và permission boundaries.

### 28.1. Rule precedence

1. Không có authorization/trusted actor/tenant hoặc provider source → không đánh dấu confirmed từ unverified payload.
2. Không có approved recipient/purpose cho dữ liệu nhạy cảm → candidate violation, cần triage theo risk.
3. Detection state pending → không tính confirmed incident, nhưng không xóa khỏi backlog.
4. False-positive/approved decisions có evidence → exclude khỏi confirmed count.
5. Validated policy incident → count once per canonical ID, kể cả có nhiều alerts.
6. Impact outcome và copy lifecycle là dimensions độc lập, không đổi số incident trừ khi quyết định split/merge theo contract.
7. Sensor health/coverage gap → báo rõ, không suy count=0.
8. Auto-remediation chỉ theo action authority, không được phá backup/hold hoặc valid business flows.

### 28.2. Policy change governance

Khi thêm rule chặn uploads lên personal drive, event volume và incidents có thể tăng. Đánh dấu rollout/measurement version; đừng so 1 tháng trước và sau như thể detection coverage giống nhau. Tạo regression test từ synthetic positives/negatives, có change approval và rollback plan nếu false positives làm gián đoạn nghiệp vụ.

### 28.3. Report-level validation

Một monthly report không nên được đánh dấu finalized nếu missing data cutoff, total unknown, policy version, critical sensor outage chưa được nêu. Có thể publish provisional/partial với rõ gaps và follow-up owner, thay vì trì hoãn không thời hạn hoặc tạo số chính xác giả.


## 29. Ma trận kiểm thử DLP incident count

Bộ test phải dùng **synthetic subjects, mock/sandbox DLP sensors, destination và webhook**. Không dùng production customer files, active credentials hay public share thật để tạo rò dữ liệu thử nghiệm.

### 29.1. Đơn vị đếm, duplicate và correlation

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| One validated case | Một event, quyết định vi phạm | Incident count = 1 |
| Three attempts same episode | Cùng actor/source/destination, ba actions | One canonical incident, 3 attempts |
| Duplicate provider event | Same source_event_ref được gửi hai lần | One raw observation identity |
| Same upload from two sensors | Endpoint + CASB cùng action | One action ref, one case |
| Five alerts one incident | Different detectors cùng causal event | One validated incident |
| Same actor, unrelated assets | Hai independent transfers | Hai incidents khi policy quyết định tách |
| Same file, two independent recipients | Transfers thuộc workflows khác nhau | Review/possibly split |
| One file, ten affected tenants | One episode with memberships | Global count = 1 |
| One tenant, two separate incidents | Different causal episodes | Global count = 2 |
| Parent/child case merge | Alias trỏ canonical | Không double count |
| Split after investigation | Một case tách hai episodes | Recompute + audit |
| Reopen same case | New evidence về same episode | No extra count |
| New independent recurrence | Sau contained, new recipient/episode | New count after review |
| Correlation rule changed | V1 vs v2 grouping | Version annotation/restatement |
| Provider resends after outage | Old event reingested | Idempotent |
| Event without stable ID | Vendor schema thiếu ID | Fallback review, không silently count |
| Empty case with no events | Ticket created manually | Chỉ tính khi validated theo contract |
| Missing source/tenant map | Source identity unknown | Pending review |
| Case from two systems | SIEM + ticket duplicate | Canonical mapping |
| Event counted as case | 100 raw alerts chưa triage | Expected confirmed count ≠ 100 |

### 29.2. Policy decisions, outcomes và impact

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Approved partner transfer | DLP regex match, contract hợp lệ | Exclude from violations |
| Synthetic test fixture | Test marker bị detect | Exclude from production incident count |
| False regex match | Non-sensitive file | False positive, no confirmed incident |
| Triage pending | Evidence chưa đủ | Pending separate |
| Validated blocked export | Pre-transfer denial verified | Incident/near miss per contract, no confirmed disclosure |
| Block after forwarding | Gateway báo block nhưng delivery đã xảy ra | Do not mark prevented/no impact |
| Delivery confirmed | Unauthorized recipient received payload | Confirmed disclosure sub-metric |
| Email relay accepted | Chỉ biết mail submitted | Do not infer opened/downloaded |
| Anyone-link configured | Public access possible | Potential exposure, not confirmed download |
| Higher-level access deny | ACL public grant nhưng effective deny | Reassess reachability claim |
| Object disappeared after alert | Maybe moved/permission issue | Not necessarily deleted |
| Provider returned HTTP 202 | Delete pending | Not closure of copy target |
| DLP audit-only | Rule allowed transfer, policy disallows recipient | Valid violation candidate |
| Enforcement unknown | Agent offline mid-transfer | Unknown, not blocked |
| No access log | Link public nhưng logs thiếu | Actual access unknown |
| Raw secret in public repo | Real valid credential in history | Incident triage + revoke/rotate |
| Old Git commit scanned 20 times | Same known historical leak | No 20 new incidents |
| AI provider prompt upload | Unapproved raw contact to vendor | Incident per purpose/recipient scope |
| Approved masked export | Fields/rows within contract | No incident |
| Masking incomplete | Stable IDs and free text still sensitive | Sensitive policy review |
| Source classification upgraded | New label on existing public object | Re-evaluate current violation |
| Held data export | Legal hold applies to source | Hold not blanket permission for external share |

### 29.3. Thời gian, backlog và báo cáo

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Exact midnight UTC | 00:00 at period boundary | Half-open membership exactly once |
| Local timezone display | UTC vs Asia/Ho_Chi_Minh | Same underlying timestamp basis |
| Case validated later | Detected Nov, triaged Dec | Nov cohort restates with cutoff |
| First known exposure unknown | Public link created time missing | Do not invent date |
| Closed case | Resolved in following month | Not recounted as new |
| Reopened case | Old incident reopened | Count unchanged for old episode |
| Open backlog | Case still investigating | Stock counted at snapshot time |
| Policy v2 rollout | Stricter rule changes matches | Annotate methodology change |
| New sensor deployed | Historical events discovered | Coverage/rule attribution |
| Case merged after publication | Two aliases one canonical | Controlled restatement |
| Case split after publication | Separate independent incidents | Controlled restatement |
| Missing data cutoff | Monthly count cannot be reproduced | Report validation fails |
| Unknown timezone from provider | Timestamp ambiguous | Review/normalize |
| Late event after retention | No original raw event | Preserve honest evidence gap |
| Severity changes | Medium → High after triage | Historical as-of/current semantics clear |
| Monthly sum of tenant groups | One case affects A and B | Not equal global count |
| Incidents counted from alert docs | Alerts duplicated | Test detects overcount |
| Query joins events and scopes | Many-to-many rows multiply | COUNT DISTINCT/canonical aggregate first |

### 29.4. Sensor coverage, data minimization và security

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Email DLP offline | No alerts during outage | Coverage warning, not zero-safe |
| CASB token expired | Permission denied | Sensor health alert |
| Events dropped by queue | Backlog/rate limit | Ingestion gap and reconciliation |
| Unsupported encrypted file | No content inspection | Unknown capability, not safe |
| New SaaS connector | Not registered | Coverage discovery trigger |
| New subprocessor | Transfer chain changed | Contract/recipient review |
| Nested JSON PII | Regex-only scanner misses | Negative coverage finding |
| PDF/image data | Detector cannot inspect | Capability gap |
| Hashed customer IDs | Still linkable | Classification/risk assessment |
| Endpoint unmanaged | No agent allowed/installed | Explicit endpoint coverage gap |
| AI tool invocation | Sensitive data sent via tool | Egress contract test |
| Raw body in alert | Full contact/credential shown | Privacy-safe schema test fails |
| Sensitive URL in metric label | Signed URL, email, user ID | Reject high-cardinality/PII |
| Forged webhook | Invalid source authentication | Reject without changing case |
| Signed callback wrong tenant | Authenticated but wrong workspace | Reject/mismatch incident |
| Replay callback | Same provider event ID | Idempotent |
| Out-of-order status | Closed arrives before pending | Monotonic/validated transition |
| Unauthorized tenant dashboard | A reads B case | Deny |
| Evidence retention expired | No active hold | Disposition per policy |
| Evidence on legal hold | Requires restricted retention | Do not auto-delete |
| Raw data in test log | Synthetic marker only expected | No production data in QA pipeline |
| DLP scanner copies full file externally | Vendor not approved | Treat as separate outbound data risk |

### 29.5. SQL and export regression tests

- [ ] Query counts distinct canonical IDs, not number of events or table rows.
- [ ] Query uses the approved detection cohort time basis and half-open window.
- [ ] Merged aliases cannot cause counting in multiple months.
- [ ] Current-state queries are not represented as historical-as-of without snapshots/history.
- [ ] Unknown states remain out of confirmed count and in pending backlog.
- [ ] Outcome groups are only summed when mutually exclusive by contract.
- [ ] Per-tenant grouping is not summed into global total.
- [ ] False positives and approved activities are excluded only after decision.
- [ ] Reopen same episode does not increment cumulative distinct count.
- [ ] Confirmed disclosure requires separate verified evidence.
- [ ] Coverage falls and sensor errors are displayed alongside incident count.
- [ ] Exported dashboard data does not include raw PII, signed URLs or credentials.

### 29.6. Synthetic test fixture

~~~yaml
dlp_metric_test_fixture:
  environment: isolated-dlp-sandbox
  measurement_contract_ref: dlp-confirmed-policy-incidents-v1
  observation_period:
    start: 2026-11-01T00:00:00Z
    end_exclusive: 2026-12-01T00:00:00Z

  cases:
    - incident_ref: CASE-C1
      canonical_incident_ref: CASE-C1
      decision: validated_policy_incident
      episode: blocked-customer-export
      tenant_refs: [TENANT-TEST-A]
      attempted_actions: [A1, A2, A3]
      sensor_observations_per_action: 2
      enforcement_outcome: blocked_pre_transfer
      disclosure_assessment: not_confirmed

    - incident_ref: CASE-C2
      canonical_incident_ref: CASE-C2
      decision: validated_policy_incident
      episode: unapproved-anyone-link
      tenant_refs: [TENANT-TEST-A]
      sensor_observations: 1
      enforcement_outcome: access_configured
      disclosure_assessment: unknown

    - incident_ref: CASE-C3
      canonical_incident_ref: CASE-C3
      decision: approved_activity
      episode: approved-delivery-partner
      sensor_observations: 1

    - incident_ref: CASE-C4
      canonical_incident_ref: CASE-C4
      decision: false_positive
      episode: synthetic-pattern-match
      sensor_observations: 1

    - incident_ref: CASE-C5
      canonical_incident_ref: CASE-C5
      decision: validated_policy_incident
      episode: confirmed-vendor-delivery
      tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
      sensor_observations: 2
      disclosure_assessment: confirmed

    - incident_ref: CASE-C6
      canonical_incident_ref: CASE-C6
      decision: triage_pending
      episode: unknown-upload
      sensor_observations: 1

    - incident_ref: CASE-C7
      canonical_incident_ref: CASE-C1
      decision: duplicate_case_merged
      duplicate_of: CASE-C1
      sensor_observations: 0

    - incident_ref: CASE-C8
      canonical_incident_ref: CASE-C8
      decision: validated_policy_incident
      episode: independent-new-destination
      tenant_refs: [TENANT-TEST-A]
      sensor_observations: 1
      disclosure_assessment: unknown

  expected:
    raw_sensor_observation_count: 13
    unique_blocked_actions_observed: 3
    validated_canonical_incident_count: 4
    validated_prevented_case_count: 1
    confirmed_disclosure_case_count: 1
    triage_pending_case_count: 1
    approved_activity_case_count: 1
    false_positive_case_count: 1
    duplicate_alias_extra_count: 0
    tenant_A_membership_count: 4
    tenant_B_membership_count: 1
    sum_of_tenant_memberships_equals_global_count: false
    sample_data_contains_real_customer_values: false
~~~

Fixture tách **13 observations**, **3 blocked actions** và **4 validated canonical incidents**. Trong thống kê thực, mỗi case cần timestamps và evidence refs; fixture trên tập trung vào cardinality. Không chạy test bằng cách gửi data thật ra Internet.

## 30. Case study: DLP incidents trong nền tảng thương mại đa tenant

### 30.1. Bối cảnh

Một nền tảng thương mại có tenants A/B, customer/support databases, object storage, analytics warehouse, CI/CD, support SaaS, giao hàng bên thứ ba và một LLM integration cho hỗ trợ. DLP được triển khai ở email gateway, cloud/CASB, endpoint agents và outbound API gateway; Git scanners hoạt động nhưng vendor subprocessor coverage chưa đầy đủ.

~~~mermaid
flowchart TD
  A["Customer/order sources"] --> B["Support exports"]
  A --> C["Analytics data"]
  A --> D["Delivery API"]
  B --> E["Email gateway DLP"]
  B --> F["Cloud SaaS DLP"]
  C --> G["BI downloads"]
  D --> H["Approved logistics vendor"]
  B --> I["AI support prompt pipeline"]
  J["CI artifacts / Git history"] --> K["Secret & data scans"]
  E --> L["Central event ingest"]
  F --> L
  G --> L
  I --> L
  K --> L
  L --> M["Correlation + case registry"]
  N["Classification and purpose catalog"] --> M
  M --> O["Incident metric with coverage"]
~~~

### 30.2. Mười hai tình huống quan trọng

**A — Export bị chặn ba lần:** Support agent của tenant A thử gửi customer CSV tới personal email ba lần; email sensor và endpoint sensor đều thấy attempts. Gateway chặn trước khi message handoff theo logs hiện có.

**B — Public folder vẫn mở:** Folder support chứa một file restricted được mở `anyone_with_link`; DLP phát event, nhưng chưa có log external downloads đủ tin cậy.

**C — Logistics transfer hợp lệ:** App gửi shipping address tới approved delivery provider theo contract; DLP match pattern phone, nhưng transfer trong approved scope.

**D — Regex match synthetic fixture:** CI chạy synthetic document có chuỗi giống government ID; scanner báo warning trong isolated test environment.

**E — Sai recipient và hai tenants:** Một bulk export chứa records của tenant A và B được upload một lần tới unapproved SaaS; cloud provider xác nhận file đã được nhận trong workspace ngoài policy.

**F — Chưa đủ evidence:** Endpoint offline lúc một upload diễn ra; SIEM thấy network metadata nhưng không biết payload/chặn thành công hay chưa.

**G — Duplicate SIEM case:** SOC khác mở case từ proxy log cho sự kiện A, trong khi endpoint DLP đã tạo case chính.

**H — Independent new episode:** Sau khi case A đã contained, cùng actor dùng một new channel và recipient khác để thử lấy data mới; đủ causal evidence để mở incident riêng.

**I — Vendor backup pending:** External SaaS trong case E xóa active copy nhưng xác nhận backup/subprocessor chưa hoàn tất.

**J — Restore từ snapshot cũ:** QA restore dữ liệu subject đã xóa, rồi export service có thể tạo lại CSV nhạy cảm; DLP sensor chỉ thấy khi export được yêu cầu.

**K — Metric drop giả:** CASB token hết hạn làm DLP events cloud bằng 0 trong khi các jobs xuất dữ liệu vẫn chạy.

**L — Thay policy giữa tháng:** DLP chuyển từ rule chỉ monitor bulk exports sang rule kiểm cả file nhỏ chứa restricted IDs; số alerts tăng sau rollout.

### 30.3. Bài tập

1. Dùng measurement contract đếm các events, attempts, incidents, confirmed disclosures và pending triage cho A–H.
2. Phân biệt A với G: khi nào duplicate sensor/case không tạo incident mới?
3. Phân biệt A với H: khi nào recurring behavior là một new causal episode?
4. Từ B, giải thích vì sao public access không đồng nghĩa download đã xảy ra.
5. Với C, xác minh approved recipient/field/row purpose trước khi coi violation.
6. Với D, nêu cách loại synthetic tests khỏi production incident KPI mà không mute real rule.
7. Với E, biểu diễn affected tenant A/B memberships nhưng không double count global case.
8. Với F, lưu trạng thái pending và sensor coverage gap; không gán blocked/allowed chắc chắn.
9. Với I, tách incident count khỏi copy deletion confirmation và vendor backup obligations.
10. Với J, thiết kế restore/deletion ledger gate để ngăn copy/PII xuất hiện lại.
11. Với K, thiết kế dashboard health warning khi metric giảm do thiếu collection.
12. Với L, đề xuất cách annotate policy changes và so comparable cohorts.
13. Viết normalized event JSON cho A, E và K dùng opaque refs.
14. Viết SQL count distinct canonical IDs trong `2026-11`.
15. Xây regression suite cho email/proxy/CASB duplicate events, wrong tenant, spoofed callbacks và late triage.
16. Đề xuất hành động containment không xóa nhầm backup hoặc evidence đang hold.
17. Thiết kế KPIs gồm validated cases, confirmed disclosures, prevented cases, pending cases, coverage và time-to-contain.
18. Viết báo cáo board-level không khẳng định số luật định về breach từ DLP KPI.
19. Chỉ ra data copies phát sinh từ case E và bằng chứng cần từ SaaS/subprocessor.
20. Tạo một retrospective với mục tiêu giảm unnecessary exports thay vì chỉ giảm alerts.

### 30.4. Hướng giải theo measurement contract đã chọn

| Tình huống | DLP case status | Có tính validated incident? | Confirmed disclosure? |
|---|---|---|---|
| A | Validated, blocked attempts | Có: 1 | Không xác nhận |
| B | Validated sharing violation | Có: 1 | Chưa xác nhận access/download |
| C | Approved activity | Không | Không phải violation |
| D | Synthetic test/false production alarm | Không | Không |
| E | Validated with provider receipt | Có: 1 | Có theo verified scope |
| F | Pending/unknown | Chưa | Chưa xác nhận |
| G | Duplicate merged into A | Không tính thêm | Theo A |
| H | New independent episode | Có: 1 | Tùy evidence |
| I | Copy remediation follow-up of E | Không tạo new case tự động | Không đổi impact history |
| J | Separate restore policy violation investigation | Cần triage, không auto count | Không tự suy |
| K | Monitoring coverage gap | Không là DLP incident từ mỗi missing event | Unknown |
| L | Methodology/policy change | Không tự là incident | Không |

Trong illustrative A–H, có **4 validated canonical incidents**, **1 confirmed disclosure case** và **1 triage pending case**. Còn real incident count toàn tổ chức cần xét thêm J và mọi channels không được bao phủ; các số trên chỉ đúng cho demo cases.

### 30.5. Báo cáo mẫu có độ tin cậy rõ

~~~yaml
dlp_incident_report:
  report_ref: DLP-MONTHLY-TEST-42
  metric_contract_ref: dlp-confirmed-policy-incidents-v1
  period_start_utc: 2026-11-01T00:00:00Z
  period_end_exclusive_utc: 2026-12-01T00:00:00Z
  data_cutoff_at: 2026-12-05T00:00:00Z

  observation:
    raw_sensor_events_in_fixture: 13
    unique_blocked_actions_in_fixture: 3
    validated_canonical_incidents: 4
    confirmed_disclosure_cases: 1
    triage_pending_cases: 1
    duplicate_cases_excluded: 1
    approved_cases_excluded: 1
    synthetic_false_positive_cases_excluded: 1

  coverage:
    email_and_endpoint: included_in_test
    cloud_saas: partial_due_to_connector_failure_case
    downstream_vendor_subprocessors: unknown
    policy_change_in_period: annotated

  report_state: provisional_scope_limited
  known_copy_followups:
    - vendor_backup_confirmation_pending
  statement:
    all_security_breaches_known: not_claimed
    no_unobserved_exfiltration: not_claimed
    raw_customer_records_in_report: false
~~~

Số liệu được dựng từ fixture để minh họa; trong hệ thống thật cần case registry state và snapshot cutoff đầy đủ. Báo cáo có `cloud_saas: partial` không nên tuyên bố "4 incidents là tổng đầy đủ mọi channels".


## 31. Runbook khi DLP incident count tăng hoặc giảm bất thường

### 31.1. Bước 1 — Xác minh đây là biến động đo lường hay thực tế

~~~text
incident metric anomaly
  -> inspect measurement contract version, cutoff and time basis
  -> compare known sensor coverage/ingestion health
  -> compare raw events, distinct actions, pending and validated cases
  -> check merge/split/reopen and false-positive decisions
  -> attribute policy/rule and provider rollout changes
  -> identify true new causal episodes and affected sources
  -> prioritize actual sensitive-data risk
  -> contain active exposure under approved authority
  -> reconcile copies, recipients and retention exceptions
  -> correct report and implement prevention/regression controls
~~~

### 31.2. Biến động tăng

| Tín hiệu | Câu hỏi đầu tiên | Hành động |
|---|---|---|
| `validated_incidents +50%` | Có rollout sensor/policy mới không? | Split by same-scope cohorts |
| `raw_alerts +500%` nhưng cases đứng yên | Duplicate events/sensor retries? | Fix correlation/ingestion |
| `confirmed_disclosures tăng` | Những recipients/copies nào nhận data? | Security/privacy incident response |
| `blocked_attempts tăng` | Workflow hợp lệ bị rule chặn hay misuse? | Review policy and business need |
| `public sharing incidents tăng` | New folder/CDN/link setting? | Verify effective audience |
| `CI secret incidents tăng` | New test artifact or logging drift? | Credential rotation/source prevention |
| `AI egress incidents tăng` | New vendor SDK/tool calling? | Egress contracts/prompt minimization |
| `cross-tenant incidents tăng` | Authorization/export regression? | High-priority isolation testing |
| `pending triage tăng` | Workload/owner/staffing issue? | Prioritize and escalate |

### 31.3. Biến động giảm

| Tín hiệu | Nguy cơ diễn giải sai | Cần kiểm tra |
|---|---|---|
| Event count về 0 | Sensor offline, not safer | Last-success and queue health |
| Validated cases giảm | Triage backlog tăng | Pending volume and case age |
| Alerts giảm ngay sau rule change | Suppression quá rộng | Rule revision, synthetic tests |
| Incident count giảm sau merge | Changed correlation granularity | Alias history and report restatement |
| Confirmed disclosures giảm | Thiếu access logs hoặc evidence | Investigation coverage |
| External leaks giảm | Vendor connector không có visibility | Contract/recipient coverage |
| High severity giảm | Classification downgrade | Label quality and source data |
| DLP policy match rate giảm | Export volume giảm thật hoặc data moved channels | Activity denominator, new egress paths |

### 31.4. Bước 2 — Triage những incidents có rủi ro hiện tại

Ưu tiên **dữ liệu Restricted/Confidential đang accessible ngoài scope, active credentials, bulk exports, cross-tenant leaks, public links và provider transfers**. Xem current effective access, actual delivery evidence, owner, legal/records obligations. Không đợi tổng counts được tính hoàn hảo mới revoke active secrets hoặc share links theo authority.

### 31.5. Bước 3 — Kiểm tra copies và bên nhận

Một DLP case có thể ảnh hưởng file đã phát tán, vendor active dataset, SaaS subprocessor, CI logs, Git history, cache và backup. Lập target manifest theo source/tenant/recipient/version, giữ `pending` cho unknowns. **Xóa một active file không xóa mọi bản đã tải**. Nếu data đang hold, restrict thay vì xóa trái quyền.

### 31.6. Bước 4 — Điều chỉnh telemetry có bằng chứng

Nếu lỗi do duplicate provider events, sửa dedup nhưng giữ raw audit trail, test regression và annotate restated monthly counts. Nếu do coverage outage, backfill dữ liệu được phép, ghi gap và tránh đưa ra kết luận chắc chắn cho cửa sổ thiếu sensor.

### 31.7. Bước 5 — Khắc phục gốc và đánh giá hiệu quả

- Tại sao raw data được tạo trong export thay vì scoped projection?
- Có approval/purpose/recipient mapping không?
- DLP rule có biết label/source và actual effective access không?
- Endpoint/server có bypass do privileged role hoặc misconfiguration?
- Có kênh unmonitored (AI, SaaS, CI, logs, mobile, cloud) không?
- Có false positives từ synthetic/test data không?
- Phản ứng có giảm exposed copies và ngăn reimport/restore không?
- Có test đã bắt được regression ở release pipeline không?
- Data owner có thay đổi retention/purpose/labels cần cập nhật policy không?

### 31.8. Bước 6 — Báo cáo kết thúc đúng mức

Một kết luận nên bao gồm **số distinct validated incidents, scope/period/version, số pending, trạng thái sensor, outcomes có evidence, action đã xác minh, remaining copies/recipients và những điều chưa biết**. Không suy “đã xóa sạch” hoặc “không có breach” từ incident case closed.

## 32. Những sai lầm phổ biến khi đo DLP incidents

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Đếm mọi DLP event là incident | Inflated count | Canonical case grain |
| Một action bị 3 sensors thấy thành 3 cases | Double count | Equivalent-action correlation |
| Đếm mọi blocked attempt là breach | Sai impact | Prevention vs disclosure |
| Đếm mọi `200` upload là recipient đã đọc | Overclaim | Delivery/read evidence scope |
| Coi public link = confirmed download | Overclaim | Exposure vs observed access |
| Thiếu logs = zero downloads | False assurance | Unknown evidence |
| "0 alerts" = không có incidents | Blind spots | Sensor/coverage reporting |
| False positive đặt ngay từ detector | Suppress valid risks | Governed triage |
| Pending cases coi như false | Underreport | Pending backlog |
| Approved transfer vẫn count violation | False positives | Purpose/recipient validation |
| Synthetic fixture trộn production KPI | Noise | Test tags and scope |
| Số email recipients = số cases | Wrong grain | Affected memberships |
| Số tenants bị ảnh hưởng cộng thành global | Double count | COUNT DISTINCT canonical case |
| Đổi rule mà không annotate | False trend | Measurement versions |
| Tính theo closed_at nhưng ghi là detected | Wrong cohort | Explicit time basis |
| Late triage không restate period | Underreport historical cohort | Cutoff/maturity policy |
| Reopened case luôn tăng count | Duplicate history | Causal episode policy |
| Merge case xóa audit cũ | Mất evidence | Alias/decision history |
| SQL join events×tenants rồi COUNT(*) | Overcount | Aggregate per grain |
| Group outcome không exclusive rồi cộng | Inflated total | Document memberships |
| Đếm counter mỗi alert | Không khớp verified incidents | Registry-derived stock/flow |
| Không tách open backlog và new incidents | Sai biểu đồ | Gauge vs flow |
| Regex match là personal-data breach | Thiếu context | Classification and review |
| Masked data coi anonymous | Linkability bị bỏ qua | Risk/purpose test |
| File name quyết định sensitivity | Label sai | Source lineage/content |
| Chỉ giám sát email | Bỏ cloud/SaaS/AI/CI | Multi-channel coverage |
| DLP logs giữ raw content | Tạo bản sao leak mới | Metadata-only evidence |
| Dùng email làm Prometheus label | PII/high cardinality | Bounded labels |
| Quét raw file bằng vendor chưa approved | Thêm recipient rủi ro | Data egress governance |
| Tối ưu số incidents xuống 0 bằng tắt rules | Mất khả năng phát hiện | Coverage + quality KPIs |
| Không đánh giá root cause | Incident lặp lại | Prevention and regression |
| Chỉ xóa active link, quên downloaded copies | False closure | Copy/recipient reconciliation |
| Xóa evidence đang legal hold | Phá nghĩa vụ | Restricted retention/hold |
| Không ngăn restore/replay | Data resurrection | Deletion ledger gates |
| Đếm DLP incidents thay regulatory breaches | Sai compliance | Separate legal assessment |
| Scorecard so teams thiếu context | Incentive sai | Coverage/workload-aware review |
| Vendor receipt được xem forensic proof tuyệt đối | Overclaim | Scoped assurance |
| DLP sensor bị spoofed webhook | Fake blocked/success cases | Verify source and anti-replay |
| Thống kê theo current severity mà không nói | Historical changes khó hiểu | State snapshot semantics |
| Không có event ID/contract version | Không tái tạo số | Provenance/versioned ingestion |

## 33. Checklist triển khai DLP incident count

### 33.1. Định nghĩa metric và data governance

- [ ] Có metric contract được owner phê duyệt, version và grain.
- [ ] Phân biệt raw events, alerts, blocked actions, policy incidents và confirmed disclosures.
- [ ] Quy định canonical incident identity, episode correlation và merge/split.
- [ ] Tách reopen same case và independent recurrence.
- [ ] Định nghĩa inclusion/exclusion/pending states rõ.
- [ ] Định nghĩa time basis, half-open window, timezone và data cutoff.
- [ ] Có maturity window/historical restatement policy cho late triage.
- [ ] Đánh dấu measurement/policy/correlation rule changes.
- [ ] Không dùng DLP incident count trực tiếp như statutory breach count.
- [ ] Có data classification, purpose và recipient registry liên kết.

### 33.2. DLP pipeline và bảo mật

- [ ] Có inventory sensors/accounts/channels và provider-specific semantics.
- [ ] Webhooks/events xác thực issuer, schema, tenant và replay protection.
- [ ] Duplicate source events được xử lý idempotently.
- [ ] Equivalent actions giữa endpoint/proxy/CASB được correlate.
- [ ] Source assets, actor/recipient refs và data labels được normalize.
- [ ] Missing evidence không tự thành “blocked” hoặc “no disclosure”.
- [ ] Các trạng thái enforcement/delivery/access được tách rõ.
- [ ] Data scanner không tự tạo unauthorized raw content copies.
- [ ] Không lưu raw signed URLs, credentials, customer profiles trong logs/metrics.
- [ ] Evidence vault và DLP event store có quyền/retention/hold phù hợp.
- [ ] Có adapter health, queue lag, dropped events và scan coverage alerts.
- [ ] Unknown cloud/SaaS/AI/endpoint scopes được báo riêng.

### 33.3. Triage và incident response

- [ ] Triage xác minh asset, tenant, classification, purpose, recipient và approval.
- [ ] Có quyết định false-positive/approved/validated/pending có evidence.
- [ ] Severity, confidence và observed impact là các dimensions riêng.
- [ ] Blocked pre-transfer không bị trình bày thành confirmed disclosure.
- [ ] Confirmed disclosure có evidence ở đúng scope.
- [ ] Incident liên quan nhiều tenants được biểu diễn memberships, không double count.
- [ ] Có owner và review deadline cho pending cases.
- [ ] Containment theo least privilege và approved action.
- [ ] Access revoke khác physical deletion, có copy-specific follow-up.
- [ ] External vendor/subprocessor confirmations có trạng thái pending/verified.
- [ ] Retention/legal hold/DR guard được kiểm trước irreversible deletion.
- [ ] Restore/replay không hồi sinh dữ liệu đã xóa hợp lệ.
- [ ] Case closure không ẩn unknown copies hoặc thiếu evidence.
- [ ] Có root-cause remediation và regression tests sau sự cố.

### 33.4. Metrics, dashboard và QA

- [ ] Query counts `DISTINCT canonical_incident_ref`.
- [ ] Aggregate many-to-many relationships không nhân số incidents.
- [ ] Có snapshot/version để tái lập báo cáo lịch sử.
- [ ] Reports hiển thị pending, coverage, cutoff, time basis và method.
- [ ] Tách stock open backlog với flow new incidents.
- [ ] Tách gauge confirmed incident window khỏi counters raw signals.
- [ ] Không gắn incident/customer/recipient IDs vào high-cardinality metric labels.
- [ ] Có false-positive precision và synthetic detection coverage.
- [ ] Test spoofed/duplicate/out-of-order events và provider outages.
- [ ] Test threshold, version change, late triage, merge/split, reopen.
- [ ] Test unmonitored channels và incomplete content inspection.
- [ ] Test one incident affecting two tenants không tạo global double count.
- [ ] Test no observed download không bị suy zero external access.
- [ ] Dashboard không so sánh teams với coverage khác nhau như tương đương.
- [ ] Có alert khi incidents giảm bất thường đồng thời sensor health giảm.
- [ ] Không phát hành conclusively complete report nếu known critical gaps chưa được nêu.
- [ ] Có evidence trong report về metric version, included states và scope.

## 34. Tổng kết: một DLP incident count đáng tin phải đếm đúng sự cố và nói rõ giới hạn

**DLP incident count** không đơn giản là tổng số dòng alert trong SIEM. Nó là phép đo **số trường hợp vi phạm chính sách DLP độc lập đã được xác lập**, thông qua việc xác thực nguồn sự kiện, chuẩn hóa, gộp duplicates, đánh giá mục đích/recipient/nhãn dữ liệu, triage theo evidence và xuất số liệu theo **một measurement contract có thể tái tạo**.

~~~text
Classified sources + approved purposes/recipients
  -> DLP sensors across relevant channels
  -> authenticated normalized observations
  -> event/action dedupe and causal episode correlation
  -> governed triage: approved / false / pending / validated
  -> explicit enforcement and disclosure outcomes
  -> canonical incident registry and versioned cohorts
  -> incident metrics with coverage, cutoff and confidence
  -> authorized containment and copy/recipient review
  -> source minimization, regression tests and honest reporting
~~~

**Điểm cần ghi nhớ:** *Một attempt bị chặn không chứng minh dữ liệu đã bị lộ; một public permission không chứng minh đã có download; và không thấy DLP alert không chứng minh tổ chức không có incidents.* Số incident hữu ích phải đi kèm **số pending cases, trạng thái coverage, chất lượng detector, nguồn dữ liệu, severity/impact, các bản sao/recipient cần xử lý và thay đổi policy trong kỳ**. Mục tiêu thực sự không phải làm dashboard “về 0” bằng cách giảm khả năng quan sát, mà là **giảm hành vi chuyển dữ liệu vượt mục đích, phát hiện sớm, ngăn hậu quả, kiểm soát bản sao và bảo vệ dữ liệu đúng phạm vi trong suốt vòng đời**.











