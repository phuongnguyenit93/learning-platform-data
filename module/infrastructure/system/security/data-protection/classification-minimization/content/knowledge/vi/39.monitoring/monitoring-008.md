# DLP trend: theo dõi xu hướng rủi ro thất thoát dữ liệu và hiệu quả kiểm soát

## 1. DLP trend là gì?

**DLP trend (Data Loss Prevention trend)** là việc quan sát, phân tích và giải thích **diễn biến các tín hiệu liên quan đến nguy cơ chia sẻ, truy cập, di chuyển hoặc rò rỉ dữ liệu không phù hợp** theo thời gian. Một hệ DLP có thể phát hiện email chứa định danh cá nhân, file Restricted được tải lên nơi không được duyệt, dữ liệu source code chứa khóa bí mật, bản ghi bị xuất hàng loạt hoặc prompt gửi dịch vụ AI có thông tin nhạy cảm. **Trend analysis** đi xa hơn việc liệt kê từng sự kiện: nó xác định tỷ lệ, mức nghiêm trọng, mẫu hành vi, khu vực mất kiểm soát, thời gian xử lý và mức tiến bộ sau khi thay đổi biện pháp bảo vệ.

Trong chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nội dung này nối tiếp toàn bộ mục tiêu học tập: **phân loại và gắn nhãn nhạy cảm, hạn chế dữ liệu thu thập và chia sẻ theo mục đích, masking/redaction, giới hạn log và bản sao, retention/xóa dữ liệu, kiểm soát dữ liệu thử nghiệm và đối tác**. DLP trend phải trả lời không chỉ *có bao nhiêu cảnh báo*, mà còn *dữ liệu nào đáng lẽ không được chia sẻ, đi qua kênh nào, do cơ chế nào, tác động lên chủ thể nào, biện pháp nào thực sự giảm rủi ro và còn vùng mù nào*.

**Ví dụ:** một tuần hệ thống DLP ghi 2.000 alerts thay vì 500. Có thể rủi ro tăng; nhưng cũng có thể nhóm bảo mật vừa triển khai detector mới lên toàn bộ SaaS, mở rộng từ kiểm tra email sang cả upload và bật rule trùng lặp. Ngược lại, alert count giảm về 0 khi collector lỗi hoặc một kênh bị bỏ giám sát **không phải cải thiện**.

> **Luận điểm trọng tâm:** DLP alerts là **tín hiệu có độ bao phủ và độ chính xác hữu hạn**, không phải số vụ rò rỉ đã được chứng minh. Phân tích xu hướng đáng tin cần **event semantics, mẫu số phù hợp, phân khúc, policy/detector version, telemetry health, triage labels, thời gian và evidence**.

### Mục tiêu học tập

1. Phân biệt **sự kiện quan sát, detector match, policy violation, blocked transfer, confirmed incident, exposure và potential exposure**.
2. Xây dựng **metrics có tử số/mẫu số**, tránh kết luận dựa alert count thô.
3. Phân tích trend theo **channel, classification, label, data type, tenant, destination, actor/workload, policy version và thời gian**.
4. Xử lý **baseline, seasonality, policy changes, missing telemetry, false positives/false negatives, dedup và delayed ingestion**.
5. Thiết kế **pipeline, event schema, PostgreSQL SQL, Java/Spring Boot, YAML policy và JSON examples** cho DLP monitoring.
6. Phân biệt **cảnh báo phát hiện**, **hành động chặn**, **tác động thực** và **kết quả remediation**.
7. Quản lý **privacy của chính DLP logs**, không tạo thêm kho dữ liệu cá nhân và secrets.
8. Thực hiện **triage, investigation, dashboard, alert thresholds, incident response, retention/deletion và audit**.
9. Xây **test matrix, Gherkin, tình huống và bài tập** để thẩm định cả tín hiệu có và những vùng không quan sát được.

## 2. Vì sao phải theo dõi xu hướng thay vì đếm alerts?

Một **alert** thường biểu thị rule khớp hoặc engine đánh dấu hành vi. Chưa chắc có dữ liệu nhạy cảm thật, chưa chắc thao tác hoàn thành và cũng chưa chắc chính sách đã bị vi phạm. Một email hợp lệ có file định danh nhưng được gửi tới recipient có quyền cũng có thể kích hoạt detector; một export trái quyền có thể bị chặn trước khi dữ liệu rời hệ; một kênh upload chưa cài agent lại không tạo alert nào dù dữ liệu đã bị gửi đi.

| Câu hỏi | Đếm alert thô trả lời được? | Phải bổ sung |
| --- | --- | --- |
| **Có nhiều suspicious matches hơn không?** | Có, trong phạm vi nguồn quan sát. | Source coverage, dedup, policy/detector version. |
| **Có nhiều người cố gửi dữ liệu nhạy cảm hơn không?** | Không chắc. | Distinct actor/workload, session, intent, false positive review. |
| **Có nhiều dữ liệu thực sự bị lộ hơn không?** | Không. | Transfer outcome, recipient, delivery evidence, sensitivity, incident findings. |
| **Chính sách chặn có hiệu quả hơn không?** | Không trực tiếp. | Block/allow/quarantine outcomes, test bypass, policy exceptions. |
| **Dữ liệu có đang được tối thiểu hóa hơn không?** | Không trực tiếp. | Purpose-to-field violations, over-sharing findings, schema contract coverage. |
| **Rủi ro giảm vì ít cảnh báo hơn?** | Không đủ căn cứ. | Denominator, coverage, channel mix, data volume, detection recall. |
| **Vấn đề nào cần sửa trước?** | Không. | Severity, blast radius, recurrence, owner, exposure paths, controls. |

### Hai ví dụ phản trực giác

- **Số alerts tăng, mức bảo vệ tốt hơn:** đưa một kênh trước đây không được quan sát vào DLP, phát hiện và chặn các upload vốn không được phát hiện. Số match tăng có thể đi cùng **coverage và prevented attempts tăng**.
- **Số alerts giảm, nguy cơ cao hơn:** nhân viên chuyển gửi file sang một SaaS không được giám sát, hoặc hệ thống mất nguồn log. Dashboard phải báo **coverage gap/UNKNOWN**, không vẽ đường trend như thành tích.

### Điều cần đo song hành

Theo dõi đồng thời **volume of inspected activity**, **matches**, **unique incidents**, **blocked/released outcomes**, **confirmed findings**, **data classes/field scope**, **coverage và sensor health**, **investigation quality**, **mitigation time**. Phân tích đa chiều mới cho phép diễn giải thay đổi.

## 3. Các sự kiện và trạng thái không được đánh đồng

Một quy trình gửi dữ liệu có thể đi qua nhiều trạng thái:

~~~text
USER_OR_WORKLOAD_ACTION
    -> ELIGIBLE_FOR_INSPECTION
    -> INSPECTED or SKIPPED / UNAVAILABLE
    -> DETECTOR_MATCH or NO_MATCH
    -> POLICY_DECISION (ALLOW / BLOCK / QUARANTINE / WARN)
    -> ACTION_OUTCOME (SENT / PREVENTED / FAILED / PARTIAL / UNKNOWN)
    -> TRIAGE (TRUE_POSITIVE / FALSE_POSITIVE / INCONCLUSIVE)
    -> INCIDENT_DECISION (CONFIRMED / POTENTIAL / NONE / UNKNOWN)
    -> REMEDIATION (FIXED / MITIGATED / PENDING / ACCEPTED_WITH_SCOPE)
~~~

| Thuật ngữ | Ý nghĩa | Không được suy |
| --- | --- | --- |
| **Activity/attempt** | Một thao tác đọc, upload, chia sẻ hoặc gửi. | Đã tới recipient. |
| **Eligible event** | Theo policy nằm trong scope kiểm tra. | Sensor thực kiểm tra thành công. |
| **Inspected** | Engine quan sát và áp một số rule. | Mọi field, payload type đã được kiểm tra. |
| **Detector match** | Rule/model nhận diện pattern/class theo cấu hình. | Vi phạm hoặc thông tin thật 100%. |
| **Policy violation candidate** | Match có thể trái allowlist/purpose. | Đã được điều tra và kết luận. |
| **Blocked** | Control từ chối thao tác theo phạm vi bảo vệ. | Không có bản sao nào ở queue/cache hoặc kênh khác. |
| **Allowed** | Một hành động được policy cho qua. | Dữ liệu sử dụng đúng mục đích sau khi rời hệ. |
| **Quarantined** | Nội dung bị giữ để review hoặc xử lý. | Được xóa hay chưa; ai có quyền truy cập quarantine? |
| **Confirmed incident** | Sự kiện có evidence và kết luận theo incident process. | Đã biết tuyệt đối mọi recipient/copy. |
| **Potential exposure** | Quyền/đường đi/volume có thể bị tác động. | Tất cả dữ liệu đó đã bị đọc/xuất. |
| **Remediated** | Biện pháp đã thực hiện và xác minh trong scope. | Không còn copies/backups/vùng mù nào. |

### Vị trí của detector trong quyết định

DLP có thể đóng vai trò **preventive PEP (Policy Enforcement Point)** khi chặn giao dịch, hoặc **detective control** khi chỉ tạo signal; một số sản phẩm làm cả hai trên những channels nhất định. Dashboard phải biết **mode=MONITOR_ONLY, WARN, BLOCK, QUARANTINE** cho từng rule/channel/version. Nếu rule ở MONITOR_ONLY, chỉ số **blocked_attempt_rate** không được tính như thể đã chặn được data.

### HTTP success không chứng minh recipient delivery

Ví dụ một API upload ghi nhận 202 Accepted, sau đó worker bị lỗi trước khi tạo object; hoặc một email provider chấp nhận message nhưng không deliver được. Để kết luận **observed delivery**, cần **artifact/outbound receipt, recipient delivery state và coverage** phù hợp. Ngược lại, một action bị chặn ở proxy có thể vẫn tạo **preview/temporary upload chunk**, cần xem failure boundary thực.

## 4. Phạm vi quan sát và threat model

DLP trend có ích khi biết **những con đường data egress hoặc over-sharing** mà tổ chức thực sự muốn kiểm soát. Không thể đo toàn doanh nghiệp từ một endpoint agent hoặc một dashboard email.

| Bề mặt/actor | Kịch bản | Sensor/kiểm soát có thể dùng | Vùng mù |
| --- | --- | --- | --- |
| **Email outbound** | Gửi file Customer Confidential ra địa chỉ ngoài quyền. | Mail DLP, attachment analysis, approved recipient controls. | Client khác, encrypted archive, forwarding ngoài phạm vi. |
| **Cloud drive/SaaS** | Public link cho tài liệu nội bộ. | SaaS audit/CASB/SSPM, ACL monitoring, DLP. | File đã được tải trước revoke, nội bộ vendor copies. |
| **Endpoint USB/clipboard/print** | Nhân viên copy records ra thiết bị hoặc ứng dụng. | Endpoint DLP nơi hỗ trợ, device controls. | Unmanaged device, camera/screenshot, agent offline. |
| **Web/API upload** | Upload dữ liệu vào app không được duyệt. | API gateway, egress proxy, field allowlist, DLP. | TLS traffic không inspect được, direct cloud-to-cloud. |
| **Database/export** | Bulk SELECT/COPY customer records. | DB audit, export approval, row/field controls. | Read replica/backup/snapshot ngoài DB SQL audit. |
| **Logging/observability** | Raw personal data vào APM/traces. | Structured logging contract, log DLP scanning. | Vendor internal telemetry và backup logs. |
| **Data warehouse/ETL** | Full data product sync sang đối tác. | Data contract, pipeline/CDC monitoring, DLP. | Background jobs không đi qua egress proxy. |
| **AI prompting** | PII/secret paste vào external AI tool. | Pre-send redaction, AI gateway, SaaS settings. | Personal accounts/unmanaged devices, vendor data-use. |
| **Developer/CI** | Token/file chứa dữ liệu thật trong commit/artifacts. | Secret scanning, repo DLP, artifact controls. | History/other forks, logs đã được tải. |
| **Partner/subprocessor** | Vendor tạo copies/search/AI summaries ngoài mục đích. | Field-to-recipient contracts, account audit, vendor evidence. | SaaS internals và unobservable onward transfers. |

### Threat model phải có adversary và lỗi vận hành

Không chỉ nhân viên cố ý lấy dữ liệu. Các nguyên nhân thường gặp gồm **misconfigured role, stale share link, feature mới bật, đồng bộ toàn bộ record thay vì projection, debug logging, test fixture chứa PII, vendor API thay semantics, detector disabled, compromised credential, cache/DLQ restore**. Mỗi loại để lại tín hiệu khác nhau; absence of alert không đồng nghĩa absence of risk.

### Không bỏ qua data minimization

Nếu một service gửi 40 fields cho recipient cần 3 fields nhưng tất cả fields vẫn đúng regex/format, detector PII có thể chỉ tạo một cảnh báo chung hoặc không có cảnh báo. **Purpose-to-field contract mismatch** và **over-collection/over-sharing by design** cần trở thành loại tín hiệu giám sát riêng, không phụ thuộc scan string.

## 5. Phân loại DLP signals để phân tích đúng rủi ro

| Nhóm | Ví dụ tín hiệu | Quyết định thường cần |
| --- | --- | --- |
| **Direct PII** | Email, phone, address, personal ID trong unapproved transfer. | Check legitimacy, field minimization và recipient. |
| **Secrets/authentication** | API token/private key trong commit, logs, prompt. | Block/rotate, investigate actual access. |
| **Financial/regulated content** | Payment/bank info, payroll, transaction details. | High-sensitivity routing, scoped processing. |
| **Confidential business data** | Customer list, internal contracts, unreleased source/data. | Classification/purpose/recipient review. |
| **Unstructured/sensitive attachments** | Free text, PDF text/OCR, images/audio metadata. | Format-aware inspection, quarantine or replace. |
| **Quasi-identifiers/aggregate leakage** | Small cohort, rare location/time combination. | Linkability review, disclosure controls. |
| **Cross-tenant violations** | Tenant A export record của B. | Authorization incident/negative test. |
| **Policy/label drift** | New field missing label, outdated detector or rule. | Coverage remediation, not necessarily leaked bytes. |
| **Unapproved recipient** | Unknown SaaS, public link, personal mailbox. | Recipient approval, export restriction. |
| **Excess volume** | Large transfer, full sync, bulk download anomaly. | Contextual thresholds, case/approved-job review. |
| **Retention/copy** | Stale backup, expired export, queue holding payload. | Lifecycle/delete reconciliation. |
| **Sensor health** | Agent offline, lost events, rule disabled. | Monitoring coverage incident. |

**Một tín hiệu có thể thuộc nhiều nhóm**: upload một CSV chứa phone + bank ID đến AI SaaS không được phép vừa là **PII + financial + recipient + potential bulk**. Dedup tránh đếm thành bốn incidents; category-level metrics có thể **non-additive**. Dashboard phải ghi rõ đang hiển thị **rule hits, distinct actions, cases hay data categories matched**.

### Severity theo impact, không theo số regex

Một key production có quyền toàn database bị lộ trong một log entry có thể nghiêm trọng hơn hàng trăm test fixture emails. Severity xét **classification, validity/privilege của secret, volume, exposure mode, recipient, recoverability, evidence và business context**, không đơn giản bằng số match.

## 6. Các nhóm KPI phải theo dõi song song

| Metric family | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Activity/coverage** | Biết mẫu số và kênh có giám sát không. | Eligible vs inspected transactions, active agents, source heartbeat. |
| **Detection** | Nhận diện signals thay đổi thế nào. | Distinct matched actions per 1.000 inspected actions. |
| **Prevention** | Xác định policy có chặn được thao tác trong scope. | Blocked matched actions per 1.000 eligible egress attempts. |
| **Investigation quality** | Hiểu true positives/false positives và unknowns. | Confirmed-policy-violation fraction among conclusive cases. |
| **Exposure/outcome** | Biết observed delivery/affected subjects. | Verified external export cases, impact tiers. |
| **Minimization** | Giảm gửi field/row không cần. | Field-contract violations per 10.000 checked messages. |
| **Classification quality** | Nhãn/mapping dữ liệu có đầy đủ không. | Unknown-label field percentage, drift by source. |
| **Operational response** | Giảm thời gian nhận diện, xác minh, khắc phục. | Triage backlog, p95 acknowledge time, remediation age. |
| **Control health** | Tránh trend đẹp vì sensor mất. | Coverage gaps, dropped events, policy disabled duration. |
| **Monitoring privacy** | Không tạo shadow PII store trong DLP logs. | Safe-event schema compliance, raw-payload spill count. |
| **Lifecycle** | Bảo vệ copies và xóa đúng hạn. | DLP evidence TTL, quarantined data expiry. |

### Không dùng một điểm rủi ro tổng hợp để che chi tiết

Một score có thể giúp xếp hàng công việc nếu phương pháp công bố, nhưng không thay **metric breakdown và hard gates**. Môi trường A có ít alerts nhưng 20% endpoints không được giám sát; môi trường B nhiều alerts vì coverage 99%. So sánh chỉ bằng score dễ sai.

### Cần định nghĩa baseline trước khi đặt mục tiêu

Trước target “giảm 30% cảnh báo”, xác định **source, window, version, scope, denominator và triage method**. Không thể chứng minh thành công nếu đồng thời thay sensor, detector threshold, user population, logging và data categories mà không điều chỉnh.

## 7. Tử số, mẫu số và đơn vị phân tích

### Chọn đơn vị đo

- **Action/attempt:** một thao tác gửi/chia sẻ/download định danh bằng **action_ref**, kể cả nhiều detector hits.
- **Match/event:** một rule match trên action; một action có thể nhiều matches.
- **Case/incident:** điều tra kết hợp nhiều actions và evidence, có decision lifecycle.
- **Object/file:** một data asset/copy bị chia sẻ; một object có thể nhiều versions.
- **Subject/tenant:** số chủ thể/tenants có thể bị ảnh hưởng, chỉ khi mapping và evidence đáng tin.
- **Bytes/rows:** volume ước lượng/quan sát; cần biết counted stage và duplicates.
- **Inspected transaction:** action thực sự được sensor kiểm tra theo phạm vi.
- **Eligible transaction:** action cần kiểm tra, kể cả lần sensor không xử lý được.

### Công thức cơ bản

~~~text
inspection_coverage =
  eligible_actions_successfully_inspected
  / eligible_actions_discovered

distinct_match_rate_per_1000 =
  1000 * distinct_inspected_actions_with_at_least_one_match
  / inspected_actions

policy_block_rate_per_1000_eligible =
  1000 * unique_eligible_actions_blocked_by_policy
  / eligible_actions_discovered

reviewed_true_positive_fraction =
  reviewed_cases_confirmed_as_real_policy_violations
  / reviewed_cases_with_conclusive_triage

over_sharing_rate =
  messages_violating_approved_field_contract
  / messages_with_current_field_contract_validation

unknown_label_rate =
  discovered_in_scope_fields_without_current_accepted_label
  / discovered_in_scope_fields

sla_triage_compliance =
  eligible_high_priority_cases_responded_within_sla
  / eligible_high_priority_cases_due_for_response
~~~

### Cẩn trọng khi mẫu số không cùng phạm vi

Nếu numerator lấy **email + SaaS + endpoint**, denominator chỉ **email**, rate sai. Nếu tỷ lệ lấy **matched actions** nhưng số nguồn chỉ có **rule hits**, double count. Gắn **scope dimensions, time semantics, dedup rule và eligibility** vào định nghĩa. Thiếu mẫu số thì báo **NO_DATA/UNKNOWN**, không mặc định 0% hoặc 100%.

### Block rate khác tỷ lệ rò rỉ được ngăn

**Blocked / eligible** là rate của hành động bị chặn ở những nơi control quan sát và enforce. Không chứng minh mọi data egress đều bị chặn, cũng không tính các đường shadow SaaS/unmanaged device. Dùng coverage kèm block rate, và không coi blocked transfer là confirmed exfiltration.

## 8. Phân khúc để so sánh trend công bằng

| Dimension | Vì sao cần | Lưu ý |
| --- | --- | --- |
| **Channel** | Email, endpoint, SaaS, DB export, API, AI prompt có coverage khác nhau. | Không gộp denominators không tương đương. |
| **Policy/rule/detector version** | Rule mới làm match rate đổi dù hành vi chưa đổi. | Effective timestamps và migration cohorts. |
| **Classification/label** | Restricted khác Internal, unknown labels riêng. | Label có thể stale hoặc confidence thấp. |
| **Data category** | Secret, PII, financial, unstructured, derived. | Multi-label counts không cộng thành total events. |
| **Recipient class** | Approved partner, personal mailbox, public link, unknown SaaS. | Không log raw recipient email rộng nếu không cần. |
| **Business purpose** | Support, notification, analytics, test. | Purpose_ref chỉ đáng tin khi được verify. |
| **Actor/workload** | Human/service, scheduled job/ad-hoc export. | Pseudonymous IDs vẫn có privacy/employee-monitoring obligations. |
| **Tenant/cohort** | Multi-tenant blast radius và risk concentration. | Small-cell protection để không lộ cá nhân/tenant. |
| **Organization/team** | Owner/action và chính sách khác nhau. | Team size và activity volume cần normalize. |
| **Location/environment** | Production vs test, region, managed device. | Region unknown không tự gán từ vendor headquarters. |
| **Action outcome** | Blocked, allowed, warned, failed, unknown. | Actual delivery khác policy decision. |
| **Evidence quality** | Observed, tested, declared, inferred, unknown. | Không đếm inferred incident như confirmed. |

### Cohort ổn định và Simpson's paradox

Một metric tổng toàn công ty có thể giảm dù **từng team có risk rate tăng**, chỉ vì tỷ trọng traffic chuyển sang một kênh vốn ít alerts. Khi đo tác động rule mới, so sánh **cùng channel, policy target, label và loại hoạt động**, hoặc dùng **stratified rates/cohort-fixed weights** có phương pháp công bố. Không báo cải thiện aggregate khi các kênh mới chưa được sensor bao phủ.

### Small-cell protection

Dashboard không nên nêu “một nhân viên thuộc nhóm hai người thường gửi hồ sơ sức khỏe” chỉ vì breakdown chi tiết. Dùng **kích thước nhóm tối thiểu, role-based drill-down, coarse bins và investigation access**; mục đích monitoring không tự cấp quyền mở rộng employee surveillance.

## 9. Dữ liệu nền để phân tích DLP trend

Một hệ xu hướng cần nhận ít nhất ba loại dữ liệu: **hoạt động đủ điều kiện (eligibility/denominator)**, **sự kiện kiểm tra và matches** và **quyết định điều tra/incident**. Nếu chỉ có logs của những lần match, hệ **không biết tỷ lệ match so với tổng hoạt động được inspect**.

| Dataset | Ví dụ field | Nguồn |
| --- | --- | --- |
| **Eligible activity summary** | Time bucket, channel, discovered attempts, source version, coverage estimate. | Email/SaaS/API/endpoint counters và inventory. |
| **Inspection event** | Action_ref, inspected result, policy_ref, detector version, matched categories. | DLP engine/agent/gateway. |
| **Enforcement outcome** | Block/warn/allow/quarantine, transfer result, timing. | PEP/connector/endpoint. |
| **Triage case** | Case_ref, false positive/inconclusive/confirmed, reviewer, reason category. | Security/privacy case management. |
| **Business context** | Verified purpose, authorized recipient class, approved bulk job/change ref. | PDP/contract/approved workflow registry. |
| **Classification catalog** | Source asset, field label, unknown fields, effective version. | Data inventory/catalog/labeling service. |
| **Control health** | Agent heartbeat, queue lag, drops, skipped types, disabled rules. | Platform and monitoring infrastructure. |
| **Incident/egress evidence** | Object transfer result, recipient receipt/copy ref, impact band. | Export systems, cloud/SaaS audit, investigation. |

### Metadata đủ cho xu hướng, không cần raw payload

Để đếm matched actions, thường chỉ cần **action_ref, channel, policy/detector version, category, outcome, time bucket và verified scope**. Lưu **entire customer record, attachment body, prompt text hoặc raw secret** trong analytics warehouse thường gây thêm rủi ro. Khi điều tra cần content, dùng **restricted forensic store với evidence ref**, không copy raw vào dashboard.

### Metric lineage và độ tin cậy

Mỗi chart cần biết **counter source, ingestion/sampling, transformation version, dedup rule, coverage, refresh watermark, query definition và evidence method**. Khi nguồn đổi schema, metric pipeline phải phát hiện drift, không tự điền missing thành NO_MATCH/ALLOW.

## 10. Kiến trúc monitoring từ sự kiện đến quyết định

~~~mermaid
flowchart TD
    E["Email / endpoint / SaaS / DB / API / AI / logs"] --> T["Authenticated telemetry collectors"]
    T --> V["Validate schema, source identity and completeness"]
    V --> N["Normalize semantics + policy and detector versions"]
    N --> D["Dedup rule matches into distinct actions"]
    D --> C["Correlate purpose, label, recipient and outcome"]
    C --> S[("Safe event store and aggregate trend facts")]
    H["Heartbeat, coverage, skipped scans, drop counters"] --> S
    I["Triage and incident determinations"] --> S
    P["Policy changes and synthetic test fixtures"] --> S
    S --> Q["Segmented trends + baseline and confidence"]
    Q --> A["Alerts and investigation queue"]
    Q --> B["Risk and control dashboards"]
    A --> R["Remediation: minimize, mask, restrict, fix"]
    R -. "Change and regression evidence" .-> P
    S --> L["Retention, access review and deletion"]
~~~

### Các điểm tin cậy

Endpoint bị compromise có thể phát metadata sai; actor/tenant/purpose do client gửi không tự đáng tin. **Verified identity** đến từ authenticated source, policy decision hoặc correlation được kiểm tra. **Policy metadata** phải có effective version; **triage results** phải ghi reviewer, scope và confidence.

### Không xóa mẫu số khi mất sensor

Nếu discovery cho thấy **10.000 eligible actions**, engine chỉ inspect **8.000**, ghi **eligible=10.000, inspected=8.000, uninspected=2.000** và điều tra vì sao. Nếu không đủ discovery, denominator và coverage phải ghi **UNKNOWN**; không dùng 8.000 làm mẫu số để công bố 100%.

## 11. Event normalization và deduplication

Một upload có thể sinh nhiều dòng:

~~~text
logical_action_ref = upload-demo-042
  match-01: email-pattern
  match-02: phone-pattern
  match-03: restricted-file-label
  policy-decision: BLOCK
  endpoint-result: PREVENTED
  retry-attempt: not necessarily a new logical action
~~~

| Khóa | Đơn vị | Mục đích |
| --- | --- | --- |
| **Authenticated source + source_event_ref** | Một event phát sinh. | Ingest idempotency và dedup retries. |
| **Channel + action_ref + workload scope** | Một thao tác logic. | Distinct actions và match/block rates. |
| **Case_ref + investigation version** | Nhóm actions điều tra. | Confirmed cases, remediation, recurrence. |

Không dedup theo **timestamp hoặc raw email**: clocks lệch, aliases, shared inbox hoặc nhiều actions cùng giây gây false merges. Thiếu action_ref thì dùng candidate correlation với documented uncertainty, không suy perfect identity.

### Retries và partial uploads

Một client retry có thể là hai attempts của một business action hoặc hai uploads thực tùy idempotency semantics. Nên có cả **request_attempt_ref** và **logical_action_ref**. Metric workload trên control khác metric số business actions hoặc số delivered copies. Phải ghi mức nào được đếm.

### Late arrivals và case corrections

Case được đóng FALSE_POSITIVE hôm nay có thể thuộc action tuần trước; vendor gửi logs trễ ba ngày. Trend theo event time cần **watermark, backfill, versioned revisions**; công bố **preliminary vs finalized windows** thay vì sửa lịch sử không chú thích.

## 12. Các loại thời gian và cửa sổ trend

| Timestamp | Câu hỏi trả lời | Lưu ý |
| --- | --- | --- |
| **action_time** | Hành vi xảy ra lúc nào theo nguồn? | Clock skew/timezone. |
| **detector_event_time** | Rule match lúc nào? | Real-time hoặc batch. |
| **collector_received_at** | Pipeline nhận khi nào? | Đo ingestion lag và outage. |
| **policy_effective_at** | Rule/version nào khi action? | Cần cho before/after. |
| **decision_time** | PEP quyết định khi nào? | Có thể trước final delivery. |
| **triage_updated_at** | Điều tra cập nhật lúc nào? | SLA và backlog. |
| **incident_confirmed_at** | Incident được xác nhận lúc nào? | Không đồng nhất action_time. |
| **remediation_verified_at** | Biện pháp nào đã được kiểm chứng? | Cần scope/method. |

### Event-time khác ingest-time

Một outage khiến 1.000 events gửi bù trong một giờ; chart theo collector time tạo spike giả. Chart theo action_time cần **watermark/backfill**; chart **ingest backlog** vẫn hữu ích để đo pipeline health. Không đổi hai trục mà không đổi nhãn.

### Timezone và tính thứ tự

Lưu UTC hoặc timestamps có offset, aggregate theo quy tắc cố định; chú thích timezone hiển thị. Với các systems độc lập, không suy causal order chỉ từ timestamps; dùng **sequence, transaction/version, correlation** khi có. Cần test windows ở boundaries: cuối ngày/tuần, clock skew, DST và replay.

## 13. Baseline, seasonality và biến động bình thường

Lượng email, upload, API egress, payroll, finance close và ETL thay đổi theo **ngày trong tuần, ca làm việc, mùa bán hàng, holidays và release**. Threshold cố định theo số events/ngày sẽ có nhiều false alerts.

### Quy trình xây baseline

1. Chọn **cohort/channel ổn định**, cùng eligibility/rule semantics.
2. Lấy lịch sử bao phủ các **business cycles** liên quan; không mặc định 7 ngày đủ.
3. Chuẩn hóa theo **inspected hoặc discovered eligible activity**.
4. Phân biệt **weekday/weekend, scheduled jobs, approved bulk campaigns** khi có giá trị.
5. Ghi **excluded outages, schema changes, agent onboarding và known incidents**.
6. Với phân bố lệch, cân nhắc **median, IQR/MAD hoặc quantile**, test trên dữ liệu lịch sử.
7. Đặt **minimum denominator** để tránh tỷ lệ dao động cực đoan trên cohort nhỏ.
8. Version baseline và yêu cầu review khi update trong incident/change point.

### Ví dụ baseline giả lập

| Tuần | Inspected email actions | Distinct matched actions | Matches/1.000 | Coverage |
| --- | ---: | ---: | ---: | ---: |
| W1 | 40.000 | 200 | 5,00 | 95% |
| W2 | 42.000 | 231 | 5,50 | 96% |
| W3 | 37.000 | 185 | 5,00 | 96% |
| W4 | 45.000 | 270 | 6,00 | 97% |

Các con số chỉ là **synthetic example**. Match rate 5–6/1.000 trong cùng kênh có thể làm baseline ban đầu, nhưng **không phải observed leak rate** và không áp trực tiếp cho AI prompts, DB exports hoặc kênh mất coverage.

### Không để incident tự trở thành “bình thường”

Khi leak kéo dài, thuật toán rolling baseline chỉ học 7 ngày gần nhất có thể tăng threshold và ngừng alert. Baseline update nên có **guardrails, hold-out/reference period, exclusion window và human review**; một rule high-severity độc lập cần tiếp tục phát tín hiệu.

## 14. Phương pháp nhận diện trend

| Phương pháp | Khi hữu ích | Giới hạn |
| --- | --- | --- |
| **Raw count** | Capacity/triage planning. | Bị ảnh hưởng volume/coverage, không phải risk rate. |
| **Rate per 1.000 actions** | So sánh kênh có eligibility semantics tương đương. | Mẫu số phải đáng tin. |
| **Rolling mean/median** | Giảm nhiễu. | Làm chậm phát hiện spike. |
| **Week-over-week/month-over-month** | So business cycles. | Holidays, seasonality, policy changes. |
| **Percent change** | Tăng/giảm tương đối trên baseline khác 0. | Chia 0, cohort quá nhỏ. |
| **Change-point analysis** | Tìm mốc thời gian distribution đổi. | Không chứng minh nguyên nhân. |
| **Segmented or cohort-fixed rates** | Tránh channel mix/Simpson's paradox. | Phải công bố weights và small-cell risk. |
| **Control charts** | Vượt vùng biến động đã định. | Giả định/method cần kiểm thử. |
| **Forecast intervals** | Ước lượng expected detections/workload. | Regime changes làm model lạc hậu. |
| **Controlled policy experiment** | Đo hiệu quả khi phù hợp và an toàn. | Không cố tình tắt protection high-risk để randomize. |

### Quan sát không phải nguyên nhân

Nếu match rate giảm sau rollout, có thể do **block tốt hơn**, hoặc **detector ít nhạy hơn, agent offline, người dùng đổi channel, policy đánh dấu nhầm exemptions, dữ liệu đã được loại khỏi source**. Cần corroboration qua **sensor health, policy tests, recipient/transfer outcomes, business volume và incident review**.

### Chú thích mốc thay đổi trên chart

Bao gồm **new detector, policy deployment, label schema, SaaS integration, vendor settings, egress control, planned bulk export, outage, backfill, business calendar**. Không tô xanh xu hướng giảm nếu cùng ngày source ngừng gửi logs.

## 15. Policy drift và detector versions gây nhiễu

| Thay đổi | Hiện tượng trên chart | Cách phân tích |
| --- | --- | --- |
| **Bật thêm regex/classifier** | Số matches tăng dù behavior chưa đổi. | Cohort với rules trước đó vs mới, version marker. |
| **Giảm detector sensitivity** | Alerts giảm nhưng missed cases có thể tăng. | Synthetic regression, detection coverage gate. |
| **MONITOR_ONLY → BLOCK** | Blocked actions tăng, observed deliveries có thể giảm. | Mode timeline và outcomes. |
| **Thêm endpoints** | Inspected/eligible tăng và phân bố khác. | Coverage cohorts trước–sau. |
| **SaaS connector mới** | Dữ liệu chuyển sang channel mới. | Inventory, denominator và risk review. |
| **Internal → Confidential label** | Thêm label-based violations. | Classification version-aware trend. |
| **Đổi dedup rule** | Unique alert count đổi vì logic. | Metric-definition version, backfill comparables. |
| **Schema mới trong ETL** | Unknown fields hoặc full payload xuất hiện. | Contract drift alert/prevention. |
| **Collector outage** | Flatline hoặc ingestion-time spike. | Gap overlay, event-time reconstruction. |

### Version cả metric definition

Lưu **metric_definition_ref/version, source schema, rule/detector version và policy effective time**. Khi phải so sánh các phiên bản, sử dụng **reprocessing of eligible safe metadata trong restricted zone** hoặc bridge test trên synthetic cohort nếu phù hợp; không trộn hai tử số semantic khác nhau mà không chú thích.

### Không tối ưu KPI bằng cách tắt detector

Target “giảm 50% alerts” có thể tạo động cơ hạ threshold hoặc vô hiệu hóa source. Dashboard nên cân bằng **coverage, true-positive investigations, false-negative tests, prevention outcomes, incident severity và field minimization**.

## 16. False positives, false negatives và review bias

**False positive (FP)**: detector match hoặc policy finding được kết luận không phải vi phạm mục tiêu theo protocol review. **False negative (FN)**: có tình huống đáng phát hiện nhưng control bỏ sót; FN production thường chỉ biết khi có **ground-truth, synthetic canary, independent source hoặc incident discovery**.

| Rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Regex FP** | Order code trùng pattern định danh. | Contextual validation, reviewed exception. |
| **Legitimate purpose** | Approved recipient nhận file có PII đúng scope. | Verified purpose/authorization, tránh suppress all matches. |
| **OCR FN** | PII trong scanned image. | Format test corpus, unsupported flags, review. |
| **Encoded/homoglyph FN** | Trộn Unicode, separated digits, encoded strings. | Safe canonicalization, synthetic adversarial tests. |
| **Unknown-label FN** | New sensitive column chưa gắn nhãn. | Schema drift/data discovery và fail-closed contracts. |
| **Selection bias** | Chỉ review high-severity alerts. | Stratified review và công bố sampling. |
| **Backlog bias** | Nhiều case chưa review bị đếm là confirmed. | PENDING/INCONCLUSIVE tách riêng. |
| **Reviewer disagreement** | Analysts khác nhau kết luận khác nhau. | Rubric, calibration, peer review high-impact. |
| **Behavioral adaptation** | Người dùng đổi từ email sang unmonitored SaaS. | Multichannel discovery, không suy 0 alerts = 0 loss. |

### Precision/recall cần ground truth và cohort rõ

Có thể đo **precision trên tập được review** với sampling protocol, nhưng không gọi tỷ lệ TP/reviewed là precision của toàn môi trường nếu review selection bias. Có thể đo **recall trên curated/synthetic test corpus**, không suy recall production tuyệt đối từ vài fixtures. Khi file format unscannable, ghi **UNINSPECTED/UNSUPPORTED**, không gán NO_MATCH.

### Signal quality theo category

Rule **secret detection** khác email format detector về precision và impact. Cần theo dõi **FP, inconclusive, review time, missed cases và control changes** theo category/sensor, không hạ severity của production secret do email FP nhiều.

## 17. Correlation từ DLP match đến case và confirmed incident

Một DLP match là **đầu mối**, không nhất thiết là một case duy nhất. Cùng một file có thể bị chặn qua email, sau đó người dùng tạo share link hoặc dùng SaaS khác; nhiều matches thuộc **một cố gắng chia sẻ** hoặc nhiều hành động riêng. Correlation phải nêu tiêu chí và giới hạn.

~~~mermaid
sequenceDiagram
    actor U as Human or workload
    participant P as Egress policy enforcement
    participant D as DLP detector
    participant C as Protected correlation service
    participant T as Triage and incident owner
    participant R as Remediation tracker
    U->>P: Attempt scoped data transfer
    P->>D: Inspect supported payload and labels
    D-->>P: Matches with rule and detector versions
    P-->>U: Allowed / blocked / warned
    P->>C: Safe event metadata and outcome
    C->>C: Dedup action and correlate case/purpose
    C->>T: Prioritized candidate + confidence
    T->>T: Verify authorization and delivery evidence
    T->>R: Confirm finding or mark FP/UNKNOWN
    R->>R: Correct field scope, labels, ACL or copy lifecycle
    R-->>C: Verified remediation/versioned result
~~~

### Triaging theo bằng chứng

1. Xác nhận **event source, scope, channel, label và detector version**.
2. Đối chiếu **verified business purpose, recipient, actor/workload và approved export**.
3. Tách **matched content category** khỏi full payload; chỉ reviewer đủ quyền mới xem evidence hạn chế.
4. Xác định **control result** (blocked/allowed/quarantined), **delivery/copy outcome** và nguồn kiểm chứng.
5. Tìm **related attempts/versions/copies** bằng safe IDs, không merge tất cả vì giống user.
6. Đánh giá **sensitivity, volume, tenants/subjects, actual vs potential scope**.
7. Ghi **TP/FP/INCONCLUSIVE/UNKNOWN** và reason codes, reviewer, evidence reference.
8. Chọn **remediation**: shrink DTO, masking, permission change, rotate secret, revoke link, notify, investigate vendor.
9. Theo dõi **verification, per-target copy cleanup, follow-up**.

### Investigation state không phải nhãn bất biến

Case có thể từ **PENDING → INCONCLUSIVE → CONFIRMED** sau khi nhận vendor logs, hoặc confirmed ban đầu được sửa lại do source clock sai. Giữ **versioned decisions, who/when/why, evidence method**, cập nhật historical charts theo quy tắc công bố và không xóa audit trail.

## 18. Severity, exposure và incident boundaries

Để ưu tiên xử lý, có thể dùng một ma trận với các chiều:

| Dimension | Mức tác động | Câu hỏi |
| --- | --- | --- |
| **Sensitivity** | Internal → Confidential → Restricted. | Có secrets, personal IDs, payroll, health hoặc security keys? |
| **Volume** | Một record → cohort → bulk toàn tenant. | Actual delivered hay chỉ attempted? |
| **Recipient** | Approved internal → known partner → unknown/public. | Người nhận có quyền và retention/contract? |
| **Exposure stage** | Blocked → partial/unknown → delivered. | PEP chặn trước/ sau object creation? |
| **Linkability** | Aggregated/coarsened → raw identifying. | Có quasi-identifiers, rare cohort, stable IDs? |
| **Control effectiveness** | Authenticated verified → bypass/sensor offline. | Có evidence và deletion/restore guard? |
| **Duration** | Share link phút → long-lived export. | Bao lâu và ai có thể truy cập? |
| **Recoverability** | Revoke prevented access → offline/backup unknown. | Đã xóa/copy nào vẫn tồn tại? |

**Risk score** là cách sắp hàng sau **hard-policy decisions**, không thay điều kiện cấm. Một hành động gửi Restricted data tới recipient không được duyệt có thể cần incident handling ngay cả khi count nhỏ. Một secret còn hiệu lực cần **rotate/revoke** chứ không chỉ “mask log”.

### Observed vs potential

Ví dụ connector có quyền **SELECT toàn bộ khách hàng**, nhưng log chỉ xác minh một request tải 100 records. Báo **observed 100 records** trong phạm vi evidence, **potential exposure** theo effective privilege/dataset size và **log gaps**; không tự nói toàn bộ đã xuất, cũng không kết luận tối đa chỉ 100 khi coverage thiếu.

### Không đo severity bằng số lượng matches thuần túy

Một file có 30 email giả có thể tạo nhiều regex hits nhưng không phải privacy incident; một ZIP encrypted không scan được nhưng được gửi ra public có thể nghiêm trọng. Classification, business justification và coverage phải thắng “count rule hits”.

## 19. Sensor health, coverage drift và missing telemetry

Một biểu đồ DLP chỉ có ý nghĩa nếu tầng quan sát hoạt động. Vì vậy monitoring phải giám sát **monitoring infrastructure** như một control độc lập.

| Health signal | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| **Agent/source heartbeat** | Endpoint, gateway, SaaS connector còn hoạt động. | Source missing alert, không báo 0 risk. |
| **Eligible vs inspected** | Tỷ lệ hoạt động được kiểm tra. | Coverage gap, classify SKIPPED/UNSUPPORTED. |
| **Unscannable file count** | Encrypted/password archive hoặc format không hỗ trợ. | Quarantine/risk review, không gán no-match. |
| **Collector lag/backlog** | Thời gian gửi nhận và pending events. | Watermark delay, alert, backlog replay. |
| **Dropped events/dead letters** | Loss do queue/validator failures. | Incident, repair, retroactive trend correction. |
| **Policy loaded/active version** | Rule đúng/đủ trên nguồn. | Drift alert, safety rollback/redeploy. |
| **Disabled/monitor-only duration** | Coverage có enforce không. | Preventive gap, owner review. |
| **Schema parse failure** | New vendor event format. | Quarantine raw restricted source, update parser. |
| **Source denominator availability** | Có tổng eligible traffic không. | Rates NO_DATA nếu thiếu. |
| **Time synchronization** | Clock skew/source timestamp. | Mark unreliable event ordering/window. |
| **API/export evidence availability** | Xác minh delivery/copy được không. | Mark UNKNOWN, do not assert prevented leak. |

### Không fail-open ở silent telemetry loss

Nếu một policy yêu cầu **blocked-on-scan-failure** cho một hoạt động high-risk, pipeline phải tuân thủ policy khi detector unavailable, hoặc có compensating control đã phê duyệt. Không tự chuyển **allow** vì scan timeout để giữ throughput. Ngược lại, chặn toàn bộ business traffic vô hạn có thể là availability risk; cần risk-based **failure policy, buffer, fallback, retry và incident runbook**.

### Healthy dashboard không đồng nghĩa thực sự có coverage

Collector nhận heartbeat từ một integration nhưng có thể **không nhận được DB export mới**, vendor support internal copies hoặc người dùng trên unmanaged devices. Cần **channel inventory and synthetic end-to-end canaries**, không chỉ tính tỷ lệ HTTP 200 của collector.

## 20. Privacy và data minimization của chính DLP telemetry

DLP rất dễ biến thành **shadow database** vì detector thường nhìn thấy raw PII, attachments, prompt text và security secrets. Trong chương Monitoring, cần bảo vệ **người bị phát hiện và cả dữ liệu được quét**.

### Nguyên tắc

1. **Inspect where justified, log minimally:** DLP scanner có thể xử lý nội dung trong boundary nhưng analytics store không cần full payload.
2. **Không ghi giá trị match mặc định:** event chỉ cần category, rule ref, count band, approximate sensitivity, safe correlation.
3. **Không lưu raw secrets, tokens, credential material, contact details, full SQL, file bodies hoặc full prompts** trong general SIEM.
4. **Actor/tenant IDs có thể là personal data:** dùng scoped opaque refs, access control và purpose/retention.
5. **Sample/forensic exception phải có approval**, case, restricted storage, TTL, chain of custody.
6. **Hash low-entropy PII không tự anonymous:** dictionary attack/linkability vẫn còn.
7. **Quarantine copy** là một asset có classification, expiry, ownership và independent deletion path.
8. **Alert notifications/tickets** chỉ chứa safe metadata; tránh gửi raw match text qua email/chat.
9. **Small-cell dashboard privacy:** aggregation và role-restricted drills, hạn chế employee monitoring.
10. **Audit-of-audit:** theo dõi ai query/export DLP event store hoặc thay detector/retention.

### Ví dụ safe event

~~~text
event_ref: dlp-demo-028
action_ref: upload-demo-042
channel: SaaS_UPLOAD
classification: Confidential
matched_categories: [PII_EMAIL, PHONE]
matched_value_text: NOT_STORED
recipient_class: UNAPPROVED_EXTERNAL
control_mode: BLOCK
outcome: PREVENTED_AT_APPROVED_GATE
evidence_ref: protected-receipt-demo
~~~

### DLP logs cũng có backup, queue, retention

Quy định retention của DLP event khác raw forensic payload; cả hai phải có **copy registry và expiration**. Nếu một source data bị xóa, DLP evidence có thể vẫn cần giữ theo purpose/security schedule trong phạm vi hợp lệ; **không dùng audit giữ raw deleted customer value** làm bản sao phục vụ. Khi restore logs, kiểm tra **current access/retention restrictions** và không tự mở lại raw evidence hết hạn.

## 21. Coverage của label-based DLP và classification

Một rule dựa nhãn **Confidential** có thể hiệu quả với tài liệu có metadata nhưng bỏ sót **CSV xuất từ DB, JSON không có nhãn, ảnh scan, field mới, derived AI outputs và test data**. Cần theo dõi cả **label coverage** và **label accuracy**.

| Control | Phép đo | Pitfall |
| --- | --- | --- |
| **Known data assets labeled** | Discovered assets with current accepted classification / discovered assets. | Inventory incomplete làm mẫu số thấp giả. |
| **Field mapping** | Classified fields / inspected schema fields. | JSON free text chưa được khám phá. |
| **Propagation** | Derivative/export records mang label đúng. | Label bị mất qua CSV/email/AI summary. |
| **Unknown field gate** | New fields rejected/reviewed before sharing. | SELECT * tự copy field mới. |
| **Manual overrides** | Overrides by owner/purpose/expiry. | Users tự hạ Restricted xuống Public để gửi. |
| **Policy label version** | Match against effective policy. | Reclassification làm trend nhảy. |
| **Quality sample** | Wrong-label and missed-label findings. | Không chỉ kiểm tra độ đầy đủ, bỏ qua accuracy. |

### Label inheritance không thay content inspection

File có label Confidential cần đúng recipient/purpose ngay cả khi regex không match; file không label nhưng chứa secret vẫn cần secret detection. Dùng **label, content classification, field contract và recipient policy** bổ sung nhau. Không được hạ nhãn vì dữ liệu đã bị mask mà chưa đánh giá **linkability/residual risk**.

## 22. DLP trend và giám sát data minimization

DLP không nên chỉ phát hiện “dữ liệu nhạy cảm có trong payload”, mà còn giúp nhận diện **dữ liệu không cần thiết bị giữ hoặc chuyển tiếp**.

| Vi phạm minimization | Ví dụ | Metric/action |
| --- | --- | --- |
| **Over-collection** | API signup yêu cầu DOB không dùng. | Unnecessary required fields per form/version; product review. |
| **Over-sharing** | Support webhook gửi 30 fields thay 5 approved. | Contract violations / validated messages; shrink DTO. |
| **Unnecessary raw logs** | Exception ghi toàn request JSON. | Raw-payload spill events; logger allowlist. |
| **Test data** | CI artifact chứa real customer rows. | Nonprod PII findings, synthetic test profiles. |
| **Subprocessor copies** | Vendor AI giữ prompt/full transcript không theo purpose. | Flow/copy risk findings, contract/feature review. |
| **Retention overdue** | Quarantine hoặc export quá TTL. | Overdue copy groups, cleanup evidence. |
| **Unneeded secret exposure** | Token trong config bundle upload. | Secrets matches, rotate/least privilege. |
| **Broad public link** | Restricted document cho ANYONE_WITH_LINK. | Share-link violations, revocation/recipient tracing. |

### Phải gắn với mục đích nghiệp vụ

Một field **email** có thể hợp lệ cho transactional email nhưng không cần trong report tổng hợp. Policy enforcement phải biết **purpose + recipient + allowed field set**, không chỉ thấy pattern email rồi chặn mọi email. Dashboard nên tách **legitimate detected sensitive use** và **unnecessary data processing**, có verified business context.

### Root cause là phần quan trọng của trend

Nếu 80% incident candidates đến từ một connector tự serialize full DTO, sửa **source projection/contract** có thể giảm rủi ro thật hơn tạo 1.000 exemptions cho regex. Trend nên có **top root-cause categories, recurring source assets, remediation owners và verified before/after risk reduction**.

## 23. PostgreSQL: schema DLP monitoring metadata tối thiểu

Ví dụ SQL dưới đây sử dụng **PostgreSQL-like syntax**, minh họa cách tách **actions, rule matches, source coverage và triage cases**. Không phải database migration production hoàn chỉnh. Mỗi source phải có **authenticated identity, version, semantic mapping và ingestion contract** đã kiểm tra; event đến từ client không tin cậy không được tự nâng thành authenticated actor.

~~~sql
CREATE SCHEMA IF NOT EXISTS dlp_monitor;

CREATE TABLE dlp_monitor.actions (
    source_ref VARCHAR(120) NOT NULL,
    action_ref VARCHAR(160) NOT NULL,
    action_time TIMESTAMPTZ NOT NULL,
    collector_received_at TIMESTAMPTZ NOT NULL,
    channel VARCHAR(40) NOT NULL,
    source_schema_version VARCHAR(40) NOT NULL,
    policy_ref VARCHAR(120) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    detector_version VARCHAR(80) NOT NULL,
    verified_tenant_scope_ref VARCHAR(120),
    workload_ref VARCHAR(120),
    actor_ref VARCHAR(120),
    business_purpose_ref VARCHAR(120),
    classification_ref VARCHAR(60),
    recipient_class VARCHAR(60),
    inspection_state VARCHAR(40) NOT NULL,
    enforcement_mode VARCHAR(40) NOT NULL,
    policy_decision VARCHAR(40) NOT NULL,
    transfer_outcome VARCHAR(40) NOT NULL,
    size_band VARCHAR(40),
    evidence_ref VARCHAR(160),
    metric_definition_version INTEGER NOT NULL,
    PRIMARY KEY (source_ref, action_ref),
    CHECK (inspection_state IN
        ('INSPECTED', 'UNINSPECTED', 'UNSUPPORTED', 'UNKNOWN')),
    CHECK (enforcement_mode IN
        ('MONITOR_ONLY', 'WARN', 'BLOCK', 'QUARANTINE')),
    CHECK (policy_decision IN
        ('ALLOW', 'BLOCK', 'WARN', 'QUARANTINE', 'UNKNOWN')),
    CHECK (transfer_outcome IN
        ('PREVENTED', 'DELIVERED_OBSERVED', 'FAILED',
         'PARTIAL', 'UNKNOWN'))
);

CREATE TABLE dlp_monitor.rule_matches (
    source_ref VARCHAR(120) NOT NULL,
    action_ref VARCHAR(160) NOT NULL,
    rule_ref VARCHAR(120) NOT NULL,
    match_category VARCHAR(60) NOT NULL,
    severity_ref VARCHAR(40),
    detector_version VARCHAR(80) NOT NULL,
    evidence_ref VARCHAR(160),
    PRIMARY KEY (source_ref, action_ref, rule_ref, match_category),
    FOREIGN KEY (source_ref, action_ref)
       REFERENCES dlp_monitor.actions(source_ref, action_ref)
);

CREATE TABLE dlp_monitor.coverage_windows (
    source_ref VARCHAR(120) NOT NULL,
    channel VARCHAR(40) NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    eligible_actions BIGINT,
    inspected_actions BIGINT,
    uninspected_actions BIGINT,
    dropped_event_count BIGINT,
    source_heartbeat_state VARCHAR(30) NOT NULL,
    source_policy_version VARCHAR(80),
    last_watermark_at TIMESTAMPTZ,
    evidence_ref VARCHAR(160),
    PRIMARY KEY (source_ref, channel, window_start),
    CHECK (window_start < window_end),
    CHECK (eligible_actions IS NULL OR eligible_actions >= 0),
    CHECK (inspected_actions IS NULL OR inspected_actions >= 0),
    CHECK (uninspected_actions IS NULL OR uninspected_actions >= 0),
    CHECK (dropped_event_count IS NULL OR dropped_event_count >= 0)
);

CREATE TABLE dlp_monitor.review_cases (
    case_ref VARCHAR(140) PRIMARY KEY,
    case_opened_at TIMESTAMPTZ NOT NULL,
    case_updated_at TIMESTAMPTZ NOT NULL,
    triage_state VARCHAR(40) NOT NULL,
    incident_state VARCHAR(40) NOT NULL,
    severity_ref VARCHAR(40),
    owner_ref VARCHAR(120) NOT NULL,
    root_cause_ref VARCHAR(120),
    evidence_ref VARCHAR(160),
    CHECK (triage_state IN
       ('PENDING', 'TRUE_POSITIVE', 'FALSE_POSITIVE',
        'INCONCLUSIVE')),
    CHECK (incident_state IN
       ('CONFIRMED', 'POTENTIAL', 'NONE', 'UNKNOWN'))
);

CREATE TABLE dlp_monitor.case_actions (
    case_ref VARCHAR(140) NOT NULL
       REFERENCES dlp_monitor.review_cases(case_ref),
    source_ref VARCHAR(120) NOT NULL,
    action_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (case_ref, source_ref, action_ref),
    FOREIGN KEY (source_ref, action_ref)
       REFERENCES dlp_monitor.actions(source_ref, action_ref)
);
~~~

### Ý nghĩa schema

**actions** giữ một dòng theo logical action trong mỗi source; **rule_matches** giữ nhiều categories/rules cho action đó, vì vậy query muốn đếm distinct action không được dùng COUNT(*) sau join vào matches. **coverage_windows** lưu **eligible actions** từ một nguồn discovery đủ tin cậy, kể cả khi không phát action event; **review_cases** có thể gộp nhiều actions. Để đo thay đổi theo thời gian, case outcome phải có lịch sử versions, không nên overwrite kết luận cũ mà không audit.

### Những phần production phải bổ sung

- **Authentication and source identity**: source_ref được xác minh server-side, không lấy từ JSON client.
- **Idempotent event ingestion và collisions**: primary key trên logical action không đủ lưu mọi attempt; cần raw/source-event ID riêng nếu audit yêu cầu.
- **Schema partitioning, indexing, retention and secure backups** theo quy mô.
- **Column/role access**: reviewer thường chỉ thấy aggregated metrics, không tùy ý query actor-level events.
- **Restricted identity mapping**: actor/tenant refs có thể nhận diện, không coi UUID là public.
- **Integrity/correctness checks** cho action state, triage timeline và coverage counter consistency.
- **Metric freshness**: event-time windows có watermark, source gaps/backfill và reprocessing records.

### Không đưa raw content vào bảng

Không có các cột **matched_value, raw_email, phone, file_bytes, raw_secret, prompt_body, full_sql, bearer_token**. Trường **evidence_ref** dẫn tới restricted incident evidence khi thật cần và có authority. Field như actor_ref/recipient_class vẫn có thể nhạy cảm; xem access/retention riêng.

## 24. SQL: tỷ lệ DLP match và block theo ngày/kênh

Query này nhóm **một action một dòng** và dùng EXISTS để tránh nhân số actions vì nhiều matched rules. Kết quả là trend **trong tập actions đã có event**; không tự thay mẫu số eligible nguồn discovery khi các nguồn không gửi hết actions.

~~~sql
WITH daily AS (
    SELECT
        (a.action_time AT TIME ZONE 'UTC')::date AS day_utc,
        a.channel,
        a.policy_ref,
        a.policy_version,
        COUNT(*) FILTER (
            WHERE a.inspection_state = 'INSPECTED'
        ) AS inspected_actions,
        COUNT(*) FILTER (
            WHERE a.inspection_state = 'INSPECTED'
              AND EXISTS (
                  SELECT 1
                  FROM dlp_monitor.rule_matches AS m
                  WHERE m.source_ref = a.source_ref
                    AND m.action_ref = a.action_ref
              )
        ) AS matched_actions,
        COUNT(*) FILTER (
            WHERE a.inspection_state = 'INSPECTED'
              AND a.policy_decision = 'BLOCK'
        ) AS block_decisions,
        COUNT(*) FILTER (
            WHERE a.transfer_outcome = 'DELIVERED_OBSERVED'
        ) AS observed_deliveries,
        COUNT(*) FILTER (
            WHERE a.transfer_outcome = 'UNKNOWN'
        ) AS unknown_outcomes
    FROM dlp_monitor.actions AS a
    WHERE a.action_time >= :window_start
      AND a.action_time < :window_end
      AND a.source_ref = :approved_source_ref
    GROUP BY
        (a.action_time AT TIME ZONE 'UTC')::date,
        a.channel, a.policy_ref, a.policy_version
)
SELECT
    day_utc, channel, policy_ref, policy_version,
    inspected_actions, matched_actions, block_decisions,
    observed_deliveries, unknown_outcomes,
    ROUND(
      1000.0 * matched_actions /
      NULLIF(inspected_actions, 0), 3
    ) AS matches_per_1000_inspected
FROM daily
ORDER BY day_utc, channel, policy_ref;
~~~

### Giới hạn

Nếu một channel có **inspection_state=UNINSPECTED** nhưng không có action record vì sensor không báo, các actions đó vắng trong query. Để đo **coverage**, kết hợp bảng **coverage_windows** và so sánh discovered eligible/inspected. **Block decisions** chưa phải exact count prevented egress nếu enforcement stage có race; muốn có prevention metric phải đối soát outcome PREVENTED và semantics source.

### Không đếm block rate trên matched actions trừ khi định nghĩa rõ

**Blocked / matched** trả câu hỏi trong những actions detector match bao nhiêu bị chặn; **blocked / eligible** trả mức block occurrence trên toàn hoạt động cần kiểm tra; hai tỷ lệ có mẫu số và ý nghĩa khác nhau, không đặt chung label “DLP rate”.

## 25. SQL: coverage, weekly deltas và policy-version breaks

### 25.1. Tỷ lệ inspect từ coverage windows

~~~sql
SELECT
    source_ref, channel, window_start, window_end,
    eligible_actions, inspected_actions,
    uninspected_actions, dropped_event_count,
    source_heartbeat_state, source_policy_version,
    last_watermark_at,
    ROUND(
      100.0 * inspected_actions /
      NULLIF(eligible_actions, 0), 2
    ) AS inspected_pct
FROM dlp_monitor.coverage_windows
WHERE window_start >= :window_start
  AND window_end <= :window_end
ORDER BY window_start, source_ref, channel;
~~~

**NULL inspected_pct** khi denominator không có/0 là thông tin có nghĩa: không ép 0% hoặc 100%. Nếu **eligible_actions/inspected_actions** được tính khác unit hoặc source heartbeat thất bại, đánh dấu **INVALID/NO_DATA**, không để chart tự tính. Có thể thêm constraint **inspected ≤ eligible** khi chắc counters cùng scope, nhưng nhiều vendor counters khác semantics cần normalization trước.

### 25.2. Weekly trend trong cùng policy version

~~~sql
WITH w AS (
  SELECT
      DATE_TRUNC('week', a.action_time AT TIME ZONE 'UTC')
        AS week_start_utc,
      a.source_ref, a.channel, a.policy_ref, a.policy_version,
      COUNT(*) FILTER (
        WHERE a.inspection_state = 'INSPECTED'
      ) AS inspected,
      COUNT(*) FILTER (
        WHERE a.inspection_state = 'INSPECTED'
          AND EXISTS (
            SELECT 1 FROM dlp_monitor.rule_matches AS m
            WHERE m.source_ref = a.source_ref
              AND m.action_ref = a.action_ref
          )
      ) AS matched
  FROM dlp_monitor.actions AS a
  WHERE a.action_time >= :approved_start
    AND a.action_time < :approved_end
  GROUP BY 1, 2, 3, 4, 5
),
rates AS (
  SELECT *,
      1000.0 * matched / NULLIF(inspected, 0) AS match_rate
  FROM w
)
SELECT
    week_start_utc, source_ref, channel,
    policy_ref, policy_version,
    inspected, matched, ROUND(match_rate, 3) AS match_rate,
    ROUND(
      match_rate - LAG(match_rate) OVER (
        PARTITION BY source_ref, channel, policy_ref, policy_version
        ORDER BY week_start_utc
      ), 3
    ) AS delta_per_1000_vs_previous_observed_week
FROM rates
ORDER BY source_ref, channel, policy_ref, week_start_utc;
~~~

**LAG** so sánh với tuần **có dữ liệu** trước đó, không tự nhận biết tuần bị mất. Nếu yêu cầu so đúng các tuần liên tục, cần **calendar series/gap fill với NO_DATA status**, không điền 0 alerts khi source offline. Việc partition theo policy version ngăn trộn rule khác semantics, nhưng còn **channel mix, agent coverage, denominator mismatch, triage changes**; đánh giá thêm.

### 25.3. Audit backlog và p95 investigation SLA

~~~sql
SELECT
    owner_ref, severity_ref,
    COUNT(*) AS open_cases,
    COUNT(*) FILTER (
      WHERE triage_state = 'PENDING'
    ) AS pending_review,
    COUNT(*) FILTER (
      WHERE incident_state = 'UNKNOWN'
    ) AS unknown_incident_outcomes,
    MAX(case_updated_at) AS most_recent_update
FROM dlp_monitor.review_cases
WHERE triage_state IN ('PENDING', 'INCONCLUSIVE')
GROUP BY owner_ref, severity_ref
ORDER BY open_cases DESC;
~~~

Để tính **time-to-acknowledge hoặc p95 remediation**, cần các timestamps chuyên biệt **first_alerted_at, acknowledged_at, resolved_at, verified_at** và metric policy về eligibility. **case_updated_at** không đủ để suy SLA; không phát minh precision từ những cột không có.

## 26. Java/Spring Boot: DTO và service chuẩn hóa signal an toàn

Ứng dụng Spring Boot có thể chuyển adapter-specific events thành **safe normalized metadata**, sau đó dùng idempotent store và metrics aggregator. Phải tách nguồn tin cậy server-side khỏi dữ liệu client-controlled. Mã sau minh họa interface/contract, **không biên dịch độc lập** nếu chưa triển khai các abstractions.

### DTO event đầu ra

~~~java
package com.example.dlpmonitoring;

import java.time.Instant;
import java.util.Set;

public record SafeDlpActionEvent(
    String authenticatedSourceRef,
    String sourceEventRef,
    String logicalActionRef,
    Instant actionTime,
    Instant receivedAt,
    String channel,
    String policyRef,
    String policyVersion,
    String detectorVersion,
    String verifiedTenantScopeRef,
    String businessPurposeRef,
    String classificationRef,
    Set<String> matchCategoryRefs,
    String inspectionState,
    String enforcementMode,
    String policyDecision,
    String transferOutcome,
    String evidenceRef,
    int metricDefinitionVersion
) {}
~~~

### Service nhận event theo source identity

~~~java
package com.example.dlpmonitoring;

import org.springframework.stereotype.Service;

@Service
public class DlpSignalIngestionService {

    private final TrustedDlpSourceAuthenticator authenticator;
    private final DlpEventContractValidator validator;
    private final DlpEventNormalizer normalizer;
    private final IdempotentSafeEventRepository events;
    private final SourceCoverageLedger coverage;
    private final SafeDlpAuditWriter audit;

    public DlpSignalIngestionService(
        TrustedDlpSourceAuthenticator authenticator,
        DlpEventContractValidator validator,
        DlpEventNormalizer normalizer,
        IdempotentSafeEventRepository events,
        SourceCoverageLedger coverage,
        SafeDlpAuditWriter audit
    ) {
        this.authenticator = authenticator;
        this.validator = validator;
        this.normalizer = normalizer;
        this.events = events;
        this.coverage = coverage;
        this.audit = audit;
    }

    public void ingest(
        TrustedTransportContext transport,
        VendorDlpEvent vendorEvent
    ) {
        VerifiedDlpSource source =
            authenticator.requireKnownSource(transport);

        validator.requireCurrentSchemaAndBoundedPayload(
            source, vendorEvent
        );

        // Do not serialize the original vendor event to general logs.
        SafeDlpActionEvent safe =
            normalizer.toSafeEvent(source, vendorEvent);

        validator.requireNoRawMatchedValuesOrSecrets(safe);
        events.upsertIdempotentlyByVerifiedSourceEventRef(safe);
        coverage.recordValidatedEventOrKnownGap(source, safe);
        audit.recordSourceAndContractOutcome(
            source.sourceRef(), safe.sourceEventRef(), "INGESTED"
        );
    }
}
~~~

**Các abstractions chưa có implementation:** TrustedDlpSourceAuthenticator, DlpEventContractValidator, DlpEventNormalizer, IdempotentSafeEventRepository, SourceCoverageLedger, SafeDlpAuditWriter và source types. Production cần **authenticated transport, signature verification khi phù hợp, event schema/version handling, quarantine bad input, rate/capacity limits, retry/dedup, aggregation watermarks, access policy, metrics correctness và delivery observability**.

### Hai điều không nên làm

**Không log VendorDlpEvent raw** khi validation fail, vì payload có thể chứa secret/PII. **Không dùng presence của a DLP hit** để đổi authorization của một business object; DLP decision và actual access control phải có trusted PDP/PEP riêng. Source events có thể hỗ trợ detection nhưng không được tự cấp quyền.

### Aggregation tách event receipt và outcome

Hệ ingest nhận event thành công không có nghĩa đã **tạo case, xử lý false positive hoặc xác nhận transfer delivered**. Các bước này phải có state/evidence riêng để metrics không tính success quá sớm.

## 27. YAML: policy cho DLP trend monitoring

Đây là **policy-as-data minh họa**, không phải cấu hình tự chạy cho bất kỳ sản phẩm DLP nào. Một policy muốn enforce cần mapping sang **agent/gateway/SaaS/DB/AI gateway, collector, event schema, IAM, case workflow, dashboard và lifecycle** tương ứng; nếu sensor không hỗ trợ một chức năng, phải ghi **UNSUPPORTED/UNKNOWN**.

~~~yaml
policy_ref: dlp_trend_monitoring_demo
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
topic: DLP trend
default_data_sharing_decision: deny_unknown_sensitive_egress
owners:
  security: security_detection_owner
  privacy: data_protection_governance
  business_data: data_owner
  observability: monitoring_platform_owner
  risk: security_risk_owner
scope:
  required_channels:
    - email
    - managed_endpoints
    - cloud_saas_share
    - database_export
    - application_api_egress
    - approved_ai_gateway
    - logs_and_dev_ci
  classify_unmanaged_channels_as: coverage_gap
  require_source_inventory_and_owner: true
  do_not_assume_unknown_traffic_zero: true
semantics:
  count_unit: distinct_logical_action
  metric_definition_version: 4
  required_event_fields:
    - authenticated_source_ref
    - logical_action_ref
    - action_time
    - collector_received_at
    - channel
    - policy_version
    - detector_version
    - inspection_state
    - enforcement_mode
    - policy_decision
    - transfer_outcome
  optional_verified_context:
    - tenant_scope_ref
    - business_purpose_ref
    - recipient_class
    - classification_ref
  unknown_fields: quarantine_or_explicit_unknown
  deduplicate_by_authenticated_source_and_event_ref: true
  separate_rule_hits_actions_cases_and_incidents: true
coverage:
  denominator_source_ref: independently_discovered_eligible_actions
  require_eligible_and_inspected_units_to_match: true
  monitor_heartbeat_and_drop_counters: true
  account_for_unscannable_file_types: true
  mark_missing_source_as_no_data: true
  low_denominator_requires_explicit_status: true
  record_event_time_watermark_and_late_backfills: true
metrics:
  - ref: match_rate_per_1000_inspected
    numerator: unique_inspected_actions_with_match
    denominator: inspected_actions
    multiplier: 1000
    breakdowns:
      - channel
      - data_class
      - policy_version
  - ref: inspection_coverage
    numerator: successfully_inspected_eligible_actions
    denominator: eligible_actions_discovered
    multiplier: 100
    unit: percent
  - ref: block_rate_per_1000_eligible
    numerator: unique_eligible_actions_blocked_by_policy
    denominator: eligible_actions_discovered
    multiplier: 1000
  - ref: confirmed_policy_violation_fraction
    numerator: conclusive_reviewed_cases_confirmed_violation
    denominator: conclusive_reviewed_cases
    multiplier: 100
    unit: percent
  - ref: over_sharing_rate
    numerator: checked_messages_violating_field_contract
    denominator: current_contract_checked_messages
    multiplier: 100
    unit: percent
  - ref: unknown_label_rate
    numerator: discovered_fields_without_current_label
    denominator: discovered_fields_in_scope
    multiplier: 100
    unit: percent
trend:
  event_time_zone: UTC
  supported_windows:
    - day
    - week
    - month
  baseline_ref: approved_segmented_baseline
  do_not_rebaseline_during_unresolved_incident: true
  report_policy_and_sensor_change_points: true
  require_minimum_denominator_for_rate_alert: true
  show_preliminary_or_finalized_watermark: true
  compare_like_for_like_cohorts: true
triage:
  unknown_and_inconclusive_are_not_confirmed_incidents: true
  deduplicate_multiple_rules_within_action: true
  require_reviewed_reason_codes: true
  preserve_versioned_case_outcomes: true
  prioritize_restricted_data_and_active_secrets: true
  require_correlation_with_transfer_outcome_if_claiming_exposure: true
privacy:
  do_not_store_raw_match_values_in_general_metrics: true
  prohibit_raw_secret_or_customer_payload_in_alerts: true
  use_scoped_opaque_identifiers: true
  protect_small_cell_groups: true
  restrict_investigator_drilldown: true
  protected_evidence_store_required_for_exception: true
  audit_access_to_audit_and_dlp_data: true
retention:
  safe_events_schedule_ref: approved_dlp_event_schedule
  case_evidence_schedule_ref: approved_incident_evidence_schedule
  raw_forensic_exception_requires_short_ttl: true
  quarantine_and_backup_copy_registry: true
  review_current_hold_before_deletion: true
  restore_guard_for_expired_sensitive_evidence: true
alerting:
  health_loss_is_independent_signal: true
  severe_unapproved_transfer_requires_immediate_review: true
  sudden_normalized_rate_change_requires_coverage_check: true
  contract_over_sharing_requires_source_fix: true
  thresholds_ref: risk_reviewed_dlp_alert_thresholds
change_review_triggers:
  - new_detector_or_sensitive_label
  - new_channel_or_subprocessor
  - new_business_field_or_schema
  - policy_enforcement_mode_change
  - telemetry_loss_or_backfill
  - business_cycle_or_baseline_reset
  - high_impact_incident_or_root_cause
  - retention_or_evidence_access_change
~~~

### Chính sách không thay nguồn quan sát

Nếu YAML nói **coverage=required** mà endpoint unmanaged không có agent, báo **coverage gap** chứ không điền inspected. Nếu metrics không có numerator hoặc denominator đáng tin, **rate=NO_DATA**. Nếu vendor không cung cấp per-record export outcome, không tự nói **zero delivery** vì các request đã block ở kênh khác.

### Mục đích kiểm soát cần gắn chủ sở hữu

Người quản trị policy, nhóm phát triển, data owner và incident responder có trách nhiệm khác nhau. Không cho cùng một tài khoản **tự sửa threshold, xóa logs và phê duyệt risk acceptance** mà không có audit/SoD phù hợp.

## 28. JSON: safe DLP event và metric fact

Ví dụ sự kiện với **định danh giả**, dùng để giải thích schema, không chứa PII thật:

~~~json
{
  "schema": "SafeDlpActionEvent:v4",
  "event_ref": "dlp-event-demo-031",
  "authenticated_source_ref": "api-egress-gateway-demo",
  "logical_action_ref": "upload-demo-031",
  "action_time": "2026-11-30T09:00:00Z",
  "collector_received_at": "2026-11-30T09:00:02Z",
  "channel": "API_EGRESS",
  "policy_ref": "approved_customer_data_egress",
  "policy_version": "v6",
  "detector_version": "pii-scanner-demo-v5",
  "verified_tenant_scope_ref": "tenant-demo-A",
  "business_purpose_ref": "approved_support_ticket",
  "recipient_class": "UNAPPROVED_EXTERNAL",
  "classification_ref": "Confidential",
  "inspection_state": "INSPECTED",
  "enforcement_mode": "BLOCK",
  "policy_decision": "BLOCK",
  "transfer_outcome": "PREVENTED",
  "matched_categories": ["PERSONAL_EMAIL", "CONTACT_PHONE"],
  "matched_values_included": false,
  "size_band": "SMALL",
  "evidence_method": "OBSERVED",
  "safe_evidence_ref": "dlp-protected-evidence-demo-031",
  "metric_definition_version": 4
}
~~~

Một báo cáo tuần có thể dùng **metric facts**:

~~~json
{
  "schema": "DlpTrendMetricFact:v3",
  "metric_ref": "match_rate_per_1000_inspected",
  "metric_definition_version": 4,
  "channel": "API_EGRESS",
  "policy_ref": "approved_customer_data_egress",
  "policy_version": "v6",
  "window_start": "2026-11-23T00:00:00Z",
  "window_end": "2026-11-30T00:00:00Z",
  "source_ref": "api-egress-gateway-demo",
  "inspected_actions": 12000,
  "distinct_matched_actions": 84,
  "match_rate_per_1000": 7.0,
  "discovered_eligible_actions": 12600,
  "inspection_coverage_percent": 95.24,
  "metric_status": "PRELIMINARY",
  "event_time_watermark": "2026-11-29T23:40:00Z",
  "coverage_notes": [
    "late_events_possible",
    "some_unsupported_file_types_excluded_from_inspected"
  ],
  "triage_state": "NOT_AN_INCIDENT_COUNT",
  "evidence_ref": "trend-validation-demo-031"
}
~~~

### Ví dụ phải được đọc đúng

**84 matches/12.000 inspected** cho rate 7/1.000, không có nghĩa **84 rò rỉ**, cũng không có nghĩa tất cả **12.600 eligible** đã được scan. Metric **PRELIMINARY** còn cập nhật bởi late events. Trường recipient/actor có thể là sensitive metadata và không được dùng như **public directory**.

### Một event có thể có nhiều categories

Mảng matched_categories hữu ích cho drill-down nhưng tổng counts theo từng category sẽ lớn hơn số distinct matched actions. Giao diện nên hiển thị **actions, rule hits, cases** thành các series khác nhau và nêu rõ khi các category series có overlap.

## 29. Thiết kế dashboard theo từng người dùng

| Người xem | Cần thấy | Không nên mặc định thấy |
| --- | --- | --- |
| **Executive/risk owner** | Trend risk tiers, coverage, severe cases, remediation aging và known unknowns. | Tên nhân viên, raw event bodies, customer contacts. |
| **Security operations** | Event cohorts, source/rule health, triage, policy incidents, evidence refs. | Bulk raw PII không có case. |
| **Privacy/data governance** | Sensitive categories, purpose-to-field breaches, retention/copy and third-party gaps. | Credentials, full customer-level events không cần. |
| **Data/product owner** | Flow-specific violations, root causes, approved contract drift. | Incidents của tenant/team khác không thuộc quyền. |
| **Platform/SRE** | Collector lag, agent health, parsing errors, delivery/dedup. | Sensitive match content. |
| **Compliance/internal audit** | Policy version, control coverage, evidence traceability, exceptions. | Tự có quyền đổi policy hoặc xem raw incident data. |

### Layout dashboard đề xuất

1. **Header:** assessment window, timezone, watermark, source/metric definition versions, data quality status.
2. **Coverage strip:** discovered eligible, inspected, skipped/unsupported, dropped, unknown sources.
3. **Normalized risk signals:** matched-action rate/1.000 theo channel và classification, with baseline/bands.
4. **Outcomes:** blocked/prevented vs allowed/observed delivered vs unknown; không gộp.
5. **Triage:** pending, false positive, confirmed, inconclusive, severe backlog và SLA.
6. **Root causes:** top field contracts, connector versions, mislabels, unapproved destinations, raw logging.
7. **Policy timeline:** version changes, new sensors, feature/tenant rollout, outages và backfills.
8. **Lifecycle:** quarantine TTL, forensic evidence expiry, copied data deletion/restore outcomes.
9. **Review gaps:** unknown/unsupported with owner/due date, không biến mất khỏi summary.

### Không dùng màu sắc che bất định

Một trend có thể giảm nhưng quality trạng thái **PARTIAL** do mất telemetry; dashboard không nên chỉ hiển thị “green improving”. Gắn status **OBSERVED, PRELIMINARY, NO_DATA, COVERAGE_GAP, UNKNOWN** và tooltip giải thích numerator/denominator. Với một số nhạy cảm bị hạn hiển thị, dùng **small-cell suppression** và drill-down qua điều tra có quyền.

### Bảng số liệu minh họa

| Channel | Eligible | Inspected | Matched distinct | Match/1.000 inspected | Confirmed cases | Quality |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Email | 60.000 | 59.000 | 295 | 5,00 | 4 | Coverage reviewed |
| Cloud SaaS | 18.000 | 14.400 | 144 | 10,00 | 3 | Coverage gap |
| API egress | 12.600 | 12.000 | 84 | 7,00 | 1 | Preliminary |
| Unmanaged device | Unknown | Unknown | 0 observed | N/A | Unknown | NO_DATA |

**Không thể kết luận** unmanaged device là an toàn hơn chỉ vì observed alerts=0. Các số liệu giả định này không phải benchmark ngành hay trạng thái hệ thống thật.

## 30. Thiết kế cảnh báo dựa vào trend và risk

Alerting nên tách **security critical hard rules** khỏi **statistical anomaly**, để tránh bỏ sót hành vi nghiêm trọng chỉ vì baseline chưa đủ.

| Loại alert | Trigger gợi ý theo risk | Điều kiện chống báo sai |
| --- | --- | --- |
| **Critical restricted exposure** | Confirmed/strong evidence of high-risk unapproved transfer. | Source identity, recipient/permission và outcome review. |
| **Active secret detected** | Production credential/token appears in unapproved log/export/commit. | Validate test fixture vs active secret, rotate/revoke securely. |
| **Rate anomaly** | Matched-action rate vượt baseline band trên cohort ổn định. | Minimum inspected denominator, policy/version and coverage checks. |
| **Inspection coverage drop** | Inspected/eligible giảm bất thường. | Distinguish legitimate quiet hours vs sensor failure. |
| **Source heartbeat missing** | Critical collector/agent không report theo heartbeat policy. | Do not infer zero events; owner incident. |
| **Field-contract drift** | New/unknown field sent through approved connector. | Schema version, verified allowed field set, release gate. |
| **Public share spike** | Restricted files externally shared beyond expected. | Dedup links, planned approved campaign review. |
| **Quarantine expiry overdue** | Sensitive retained artifacts past permitted date. | Check valid hold and actual storage lifecycle. |
| **Backlog/SLA breach** | Severe cases chưa triage hoặc remediation quá hạn. | Priority/ownership/version correctly assigned. |
| **Detector/rule disabled** | Rule intentionally or unexpectedly changes enforcement mode. | Change approval/effective window and compensating control. |

### Quy tắc cảnh báo hai giai đoạn

Đầu tiên xác định **threshold candidate**, rồi kiểm tra **data quality, denominator, stable cohort, policy change và recent incident**. Nếu thiếu telemetry, tạo **health/gap alert riêng** thay vì dập tất cả alerts. Với critical issues (valid production secret, cross-tenant leak), không yêu cầu số lượng lớn mới alert.

### Risk-based routing

Critical unauthorized export → **security incident on-call**; unknown-label fields → **data owner/classification team**; missing agent/collector → **platform/SRE**; expired quarantine → **storage/privacy owner**. Mọi alert có **owner, severity, evidence_ref, rule version, triage due**; không gửi raw PII hoặc secret vào email/pager body.

## 31. Runbook: phát hiện xu hướng DLP bất thường

Ví dụ một alert cho biết **API_EGRESS matched-action rate** tăng từ 6 lên 25/1.000. Đây là **tín hiệu cần điều tra**, không phải kết luận rò rỉ bốn lần.

### Giai đoạn A: xác thực dữ liệu và phạm vi

1. **Đóng khung thời gian:** action_time window, ingest watermark, timezone, completeness.
2. **Kiểm tra denominator:** eligible, inspected, skipped, unscannable, new devices/channels.
3. **Kiểm tra collector health:** heartbeat, lag, dropped/duplicate events, backfill, schema failures.
4. **Xác định metric definition/version:** rule/detector/policy changes và enforcement mode.
5. **Phân khúc:** channel, classification, recipient class, tenant/workload, approved bulk activity.
6. **Đối chiếu baseline cùng cohort:** seasonality, minimum volume, expected business schedule.

### Giai đoạn B: xác minh security facts

7. **Lấy sample theo quyền và cách chọn mẫu được duyệt:** không dump raw PII vào dashboard.
8. **Correlate labels/purpose/recipient:** field contract, actor, authorization và business reason.
9. **Phân biệt TP/FP/UNKNOWN:** detector match chưa tự là incident.
10. **Kiểm tra action outcome:** blocked, quarantined, delivered observed, failed hoặc unknown.
11. **Tra actual copy/recipient evidence:** file share/download, SaaS/partner, DB export, backup, queue.
12. **Ước lượng observed/potential impact:** chủ thể/tenants/categories và blind spots.

### Giai đoạn C: containment và remediation

13. Khi có bằng chứng nghiêm trọng, **contain theo authority**: revoke link/scope, block recipient, disable unsafe flow, rotate compromised secrets và preserve evidence.
14. **Sửa nguyên nhân gốc:** field projection, masking/redaction, label policy, egress approval, logging/config.
15. **Xử lý bản sao:** quarantine/expire/export deletion/partner follow-up có per-target outcomes; không giả xóa mọi nơi.
16. **Retest synthetic canaries:** positive/negative controls, integration and regression, performance impact.
17. **Phát hành evidence-linked incident/triage outcome:** source versions, reason, owner, residual risk.
18. **Theo dõi trend sau fix:** comparable cohort, coverage retained, no channel displacement.

### Khi thực sự là telemetry failure

Nếu toàn bộ detector ngừng report, vấn đề chính là **loss of detection and preventive capability**. Ghi **NO_DATA/COVERAGE_GAP**, kích hoạt health incident và theo failure policy; không gọi 0 alert là “đã giảm rủi ro”. Sau khi phục hồi, backfill và chú thích historical chart.

### Incident facts và dữ liệu nhân viên

Không tự quy trách nhiệm cá nhân chỉ vì họ xuất hiện trong match trend. Shared device, delegated workflow, automation, context missing và false positives đều có thể làm attribution sai. Việc dùng dữ liệu hành vi nhân viên cần **appropriate role, purpose, controls, documented evidence và review**, tránh public leaderboard gắn nhãn rủi ro cá nhân.

## 32. Retention, legal hold, DSAR và phục hồi DLP monitoring data

DLP monitoring ghi metadata có thể nhận diện **người dùng, thiết bị, tài liệu, tenant, hành vi truy cập và incident**. Đây là dữ liệu cần phân loại/retention riêng, kể cả khi không lưu giá trị được quét.

| Loại tài sản | Nội dung có thể chứa | Quản trị vòng đời |
| --- | --- | --- |
| **Normalized safe action events** | Actor/workload/correlation refs, classification, time. | Purpose-based retention, IAM và aggregation/tiering. |
| **Rule match metadata** | Categories, rule names, potential resource IDs. | Restricted query, no raw match value, expire by schedule. |
| **Quarantine artifacts** | Nội dung file/attachment/prompt bị chặn có thể còn raw. | Strong isolation, short TTL, hold exceptions, delete receipts. |
| **Forensic evidence** | Nội dung nhạy cảm nếu đã được duyệt lưu phục vụ case. | Separate high-restriction store, chain of custody, case retention. |
| **Case management notes** | Reviewer identity, root cause, incident findings. | Safe narrative/refs; tránh copy record/secret vào comments. |
| **Aggregation facts** | Counts/bands, cohorts, trend versions. | Small-cell controls và retention by analysis purpose. |
| **Exports/screenshots** | Reports, dashboards, downloaded CSVs. | Recipient/access inventory, no unrestricted sharing. |
| **Queues, DLQ and logs** | In-flight DLP event payloads. | TTL, error redaction, replay guards, cleanup. |
| **Backups and replicas** | Historical events/quarantine states. | Restricted restore, immutable expiry, retention/deletion reconciliation. |

### Một quyết định xóa dữ liệu nguồn không đồng nghĩa xóa hết audit

Data subject request hoặc hết retention ở business table có thể dẫn đến **giới hạn hoặc xóa dữ liệu nghiệp vụ**, trong khi **safe security audit metadata** có thể còn cần giữ theo mục đích hợp lệ, obligations, incident evidence và retention khác. Nhưng điều đó **không cho phép DLP warehouse giữ full source record** vô thời hạn; phải đánh giá **purpose, identity linkage, limitation, target-by-target disposition**.

### Legal hold không phải quyền xem rộng

Nếu một case có hold hợp lệ, tập events/forensic artifacts được giữ **theo scope**, với owner, reason/ref, review/release date và access restrictions. Các dashboards không tự được quyền đọc toàn incident store vì data đang under hold. Khi hold kết thúc, **recompute expiry** và có cleanup evidence.

### Backup và restore

Một backup DLP logs cũ có thể có **raw match values** từ trước khi policy redaction được cải thiện. Restore vào analytics/search environment phải **kiểm tra current retention, expired evidence, revoked permissions, data classification, schema deprecation và key controls** trước khi mở access. Không tự “hồi sinh” raw PII logs hết thời hạn để debug.

### Redaction và correction của case history

Nếu một event bị gắn nhãn sai, có thể **append correction/reclassified event** với reviewer/evidence thay vì âm thầm sửa mọi dấu vết gốc. Nếu raw content không cần giữ, loại khỏi forensic store theo approved lifecycle; event metadata có thể giữ **code cho loại correction**, không lưu raw source để chứng minh.

### Vendor logging và copy inventory

Một DLP platform bên thứ ba có thể lưu **matched content samples, quarantined email/files, diagnostic logs, backups hoặc threat intelligence features**. Cần review **subprocessor/region/data-use settings, retention và deletion capabilities** cho chính hệ thống DLP; không coi dữ liệu DLP tự động an toàn hơn data business.

## 33. Ma trận kiểm thử DLP trend từ nguồn tới dashboard

Bộ test phải kiểm tra **numerator, denominator, dedup, time, control behavior, privacy, policy drift, operational outcomes**. Dùng **synthetic fixtures** và event simulator được phê duyệt; không phát tán real PII hoặc active credentials để test detector.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Unit of count** | Một action khớp email + phone + label. | 3 rule/category matches, 1 distinct matched action. |
| **Repeated vendor event** | Nguồn gửi lại cùng source_event_ref sau timeout. | Idempotent ingest, không double count. |
| **Same action IDs across source** | Hai sources cùng dùng action_ref=42. | Scope bằng verified source; không gộp nhầm. |
| **Same business action multiple attempts** | Retry upload có attempt refs khác. | Metric logical action và attempt tách riêng. |
| **Case merging** | Ba actions được review trong cùng case. | 1 case, 3 actions; case counts không bằng action counts. |
| **Case split/correction** | Một case bị split sau triage. | Revision và metric backfill có audit/evidence. |
| **Eligible vs inspected** | 100 eligible, 80 inspected. | Coverage 80%, 20 uninspected theo đúng scope. |
| **Missing denominator** | Chỉ có 20 match alerts, không có eligible traffic. | Match rate unavailable/NO_DATA, không tự 20/20. |
| **Zero denominator** | Kênh không có eligible events trong window. | Rate N/A/NOT_APPLICABLE, không 0 hoặc 100% bịa. |
| **Very small denominator** | 1 match trên 2 actions. | Báo low-sample/confidence, không xếp hạng nguy hiểm đơn giản. |
| **Unscannable file** | File encrypted ZIP chưa có hỗ trợ scan. | UNSUPPORTED/QUARANTINE per policy, không NO_MATCH. |
| **Agent offline** | Endpoint không heartbeat và alerts=0. | COVERAGE_GAP, sensor health alert. |
| **Collector lag** | 1.000 events tới trễ. | Ingest backlog spike, event-time trend đúng khi backfill. |
| **Lost events** | Queue full làm drop counter tăng. | Gap/loss visible, metric coverage downgraded. |
| **Schema mismatch** | Vendor event thêm field/mới định dạng. | Quarantine safely, parser alert, không silent discard. |
| **Policy disabled** | Rule BLOCK chuyển MONITOR_ONLY. | Mode timeline và preventive coverage loss alert. |
| **Rule new version** | Regex mới match thêm false positives. | Policy-version split + review precision. |
| **Rule sensitivity relaxed** | Alerts giảm, synthetic secret marker bị bỏ sót. | Regression fail, không báo risk improved. |
| **Source onboarding** | Bật DLP cho SaaS mới, matches tăng. | Coverage/new cohort annotated, no causal leak claim. |
| **Source offboarding** | Endpoint agent bị gỡ khỏi 10% máy. | Denominator/asset inventory và gap visible. |
| **Channel shift** | Exports giảm ở email, tăng ở cloud link. | Segmented trend phát hiện redistribution. |
| **Simpson's paradox** | Tổng rate giảm nhưng mỗi channel tăng. | Cohort-fixed/segmented comparison cảnh báo mix effect. |
| **Seasonality** | Payroll làm secure email traffic tăng. | Baseline weekday/campaign context, not auto incident. |
| **Approved bulk export** | Job hợp lệ theo change ref. | Match được context review; outcome/recipient verified. |
| **Unauthorized export** | Unknown destination với Confidential rows. | Risk triage ngay cả khi chỉ một action. |
| **Blocked request** | PEP từ chối trước egress. | PREVENTED stage, không ghi DELIVERED. |
| **Async accepted** | Provider 202 nhưng job fail. | ACCEPTED vs DELIVERY_FAILED, không overclaim. |
| **Partial upload** | Proxy block sau khi chunk đã lưu tạm. | Temp copy/cleanup impact review; not blindly prevented everywhere. |
| **True positive review** | Investigator có bằng chứng gửi ngoài quyền. | Triage TP/incident decision versioned và evidence-ref. |
| **False positive** | Synthetic test code giống secret. | FP reason, detector tuning test không tắt toàn rule. |
| **Inconclusive** | Thiếu destination logs. | INCONCLUSIVE/UNKNOWN, không TP/FP tùy ý. |
| **Triage sample bias** | Chỉ high-severity được review. | Precision label nêu cohort, không suy toàn production. |
| **False negative canary** | Test document chứa synthetic phone ở nested JSON. | Detector bắt hoặc regression gap documented. |
| **OCR support** | Scanned PDF chứa synthetic marker. | Supported coverage measured; unsupported explicit. |
| **Unicode variants** | Email/secret encoded/mixed script. | Corpus-specific detection results, no blanket recall claim. |
| **Unknown label** | DB thêm customer_private_note. | Label/field contract drift alert. |
| **Wrong label** | Restricted file bị hạ Public. | Label-override governance và detection test. |
| **Derived data** | AI summary chứa data category nhạy cảm. | Classification/risk xét output, không bỏ qua derived content. |
| **Purpose mismatch** | Support partner nhận full profile ngoài contract. | Over-sharing event even when regex misses. |
| **Tenant isolation** | Caller tenant A upload record tenant B. | Authz denial before transfer, high-severity incident candidate. |
| **Client spoofed tenant** | Event mang tenant_ref do client sửa. | Không tin như verified scope; reject/correlate auth source. |
| **Data volume** | Full-sync tăng 50 lần số hàng. | Normalized volume anomaly + contract review. |
| **Multiple match categories** | Một action có PII + financial match. | Category counts may overlap; distinct total correct. |
| **Time window boundary** | Action 23:59 UTC, received next day. | Event-time grouping, watermark/backfill status. |
| **Clock skew** | Client clock đi trước 10 phút. | Time quality warning/collector time, no false ordering. |
| **Metric version change** | Dedup logic v2 thay v1. | Metadata/version, bridge/backfill or incomparable marking. |
| **Rule exception expires** | Exemption không còn hợp lệ. | New action bị policy theo current version, no stale allowance. |
| **Confirmed vs potential** | DB role có broad SELECT nhưng chỉ 100 rows observed. | Observed vs potential separately, no invented transferred total. |
| **DLP log leak** | Scanner exception in nguyên fake token. | Safe logs/alerts, event privacy gate fail. |
| **Alert email** | Notification template chèn raw PII. | Notification redaction test, no real contact. |
| **Small cohort** | Một nhân viên thuộc team size=1. | Suppress/authorized drill-down, no public naming. |
| **Quarantine TTL** | File bị chặn tồn tại quá expiry. | Retention/hold review and cleanup alert. |
| **Forensic access** | Analyst export raw restricted evidence. | Case-scoped IAM và audit-of-audit. |
| **Valid hold** | Incident evidence có approved hold. | Scoped defer, no unrelated reuse. |
| **Historical restore** | Backup logs cũ chứa raw match text. | Isolated restore and current retention/access checks. |
| **DLP vendor data-use** | Provider thay cloud diagnostics subprocessor. | Copy/recipient/region review; metric privacy risk updated. |
| **High volume alert storm** | Bug tạo hàng nghìn duplicate matches. | Dedup, backpressure, separate loss counters. |
| **Incident during baseline update** | Spike kéo dài một tuần. | Baseline guard tránh normalizing active incident. |
| **Post-fix improvement** | DTO thu từ 40 xuống 5 fields. | Field contract and incident rate improve with healthy coverage. |
| **Unknown external copy** | Share link revoke sau khi download. | Managed link vs offline copy outcome distinct. |
| **Deleted source data** | DLP event references previously deleted customer. | Legitimate audit retention reviewed, no raw shadow record. |
| **Test environment** | Security test upload fake PII. | Test marker identified as synthetic, no production incident inflation. |

### Thiết kế expected outcomes ở ba tầng

Với một action trái quyền, kiểm tra **(a) authorization/egress decision**, **(b) event/metric phản ánh quyết định**, **(c) absence of unauthorized downstream side effects**. Đừng chỉ khẳng định API trả 403; kiểm tra vendor object, queue/DLQ và copy audit trong phạm vi test nếu có.

### Không kiểm chứng bằng dữ liệu thật

Test detector có thể dùng **synthetic email/phone/secret patterns được gắn canary**, test tenant hoặc môi trường sandbox. Không tạo real customer export hoặc gửi active production API key ra một SaaS chỉ để xem rule có match.

## 34. Gherkin: tiêu chí nghiệm thu DLP trend đáng tin

~~~gherkin
Feature: Reliable and privacy-preserving DLP trend monitoring

  Scenario: A multi-match action is counted once
    Given one eligible inspected upload matches an email rule and a phone rule
    When the weekly matched-action trend is calculated
    Then the action counts once in distinct matched actions
    And the two rule matches remain available as overlapping categories

  Scenario: An unknown denominator does not create a fabricated rate
    Given a channel reports only positive detection events
    And eligible or inspected action totals are unavailable
    When a trend metric is produced
    Then the denominator-dependent rate is marked NO_DATA
    And no 0 percent or 100 percent value is invented

  Scenario: A loss of DLP telemetry does not appear as risk improvement
    Given a managed endpoint source stops sending heartbeat events
    When the alert count falls to zero
    Then the source is marked as a coverage gap
    And the chart does not claim a confirmed reduction in leaks

  Scenario: Policy changes preserve comparison context
    Given a DLP policy adds a new financial identifier rule
    When the new rule increases total matches
    Then the trend shows the new effective policy version
    And a comparable cohort or explicit non-comparability is reported

  Scenario: Source onboarding is distinguished from behavior change
    Given cloud SaaS traffic previously had no DLP sensor
    When the channel receives new inspection coverage
    Then the dashboard updates eligible and inspected sources
    And the resulting match increase is not automatically a leak surge

  Scenario: One case can include multiple actions
    Given three distinct actions are correlated into one investigation
    When confirmed cases and matched actions are reported
    Then the case is counted once and actions three times
    And a case closure does not erase the source action events

  Scenario: A confirmed false positive is not an incident
    Given a synthetic test marker triggers a pattern-based detection
    And the reviewer confirms the allowed test purpose
    When the review outcome is finalized
    Then its match remains in detector metrics as appropriate
    And it is not counted as a confirmed policy-violation incident

  Scenario: A skipped encrypted archive does not become NO_MATCH
    Given an uploaded archive cannot be inspected by the configured engine
    When the inspection status is normalized
    Then it is marked UNSUPPORTED or UNKNOWN as appropriate
    And coverage and failure policy are evaluated independently

  Scenario: Transfer acceptance is not delivery confirmation
    Given a downstream provider accepts a transfer request
    But the job fails before any verified delivery
    When the DLP event is reconciled
    Then policy decision and transfer outcome remain separate
    And the event is not labeled confirmed delivered

  Scenario: A blocked action is not called successful exfiltration
    Given an egress control blocks a sensitive file before outbound delivery
    When the action is included in DLP trends
    Then blocked prevention is recorded with the supported evidence
    And the action is not counted as observed delivered data

  Scenario: A delivered copy remains relevant after revocation
    Given a user downloaded a restricted document before the share link was revoked
    When the retention or remediation state is reviewed
    Then managed link revocation is tracked
    And the external offline copy is marked pending or unknown if unverified

  Scenario: A valid production secret is prioritized
    Given a detector finds a synthetic marker representing a high-impact secret scenario
    When risk-based routing runs in a safe test environment
    Then the high-severity path is tested independently from volume thresholds
    And no active production credential is used as a test input

  Scenario: A business-purpose field contract can detect over-sharing
    Given a support connector is authorized to send five specific fields
    And a new version attempts to send an unrelated confidential field
    When the contract enforcement and DLP controls run
    Then the unknown field is rejected before transfer
    And a field-contract drift signal is recorded

  Scenario: A new label changes trends without proving more incidents
    Given an inventory asset changes classification from Internal to Confidential
    When label-based findings increase after deployment
    Then label and policy versions are shown on the trend
    And confirmed incident counts require separate investigation evidence

  Scenario: A late vendor batch is grouped by event time
    Given old events arrive after a collector outage
    When the pipeline backfills a preliminary weekly trend
    Then action time determines the selected event-time window
    And the backfill and watermark changes are auditable

  Scenario: Mixed-channel composition cannot conceal rising risk
    Given each stable channel's match rate rises
    But the enterprise aggregate falls because the traffic mix changes
    When analysts compare the trend
    Then channel-level and comparable-weight trends are displayed
    And the aggregate decline is not treated as proof of improvement

  Scenario: Missing coverage is not inferred as zero activity
    Given an unmanaged device has no supported inspection source
    When a department risk dashboard is generated
    Then its DLP signal status is NO_DATA or COVERAGE_GAP
    And any potential exposure is described separately from observed events

  Scenario: A raw secret does not enter general DLP analytics logs
    Given a synthetic credential-like canary is inside an inspected payload
    When the detector logs and alert notifications are produced
    Then only safe category and evidence metadata are retained generally
    And the canary value is not echoed into unapproved logs or tickets

  Scenario: Monitoring users cannot drill down without current permission
    Given an analyst opens a trend containing small employee cohorts
    When an individual-level inspection is requested
    Then case-scoped access and authorized purpose are required
    And the data lookup itself is audited

  Scenario: Quarantine has an independent retention and deletion process
    Given a blocked test file is stored in a quarantine area
    When its approved retention period ends
    Then hold decisions and copy locations are checked
    And managed cleanup outcome is recorded separately from the DLP block

  Scenario: Restoring old DLP logs does not restore expired raw evidence
    Given a backup contains data from an earlier unsafe logging configuration
    When the backup is restored in an isolated environment
    Then current access and retention restrictions are reapplied
    And expired raw samples are not automatically exposed in dashboards

  Scenario: Reduction after a fix retains equal monitoring coverage
    Given a connector previously sent forty fields and now sends five approved fields
    When before and after trends are compared
    Then the field contract tests demonstrate a narrower payload
    And the monitoring coverage and cohort changes are explicitly checked
~~~

**Các scenarios là acceptance criteria mẫu, chưa phải tests đã chạy.** Khi triển khai cần map **synthetic fixtures, expected source events, release/coverage evidence, policy version, time windows, privacy side effects và owner**. Một tính năng vendor không có API kiểm chứng không được đánh PASS bằng event tự tạo.

## 35. Tình huống xuyên suốt: DLP alerts tăng sau triển khai SaaS mới

### 35.1. Bối cảnh

Một nền tảng bán hàng đa tenant có:

- **Customer API** lưu contact, address, order status và support ticket.
- **Support SaaS** dùng cloud search, AI summarizer tùy chọn và diagnostic logs.
- **Email provider** gửi thông báo giao dịch.
- **Reporting Worker** xuất aggregate tới đối tác được duyệt.
- **Developer CI** chạy synthetic fixtures và secret scanning.
- **DLP sensors** trên email, managed endpoints, cloud SaaS sharing, API outbound và AI gateway.
- **Incident/copy ledger** ghi access/export, quarantine, link revoke và downstream outcomes.

Data classes gồm **Internal status, Confidential contact/address, Restricted credentials/tokens, free-text ticket notes và derived AI summaries**. Business contract quy định AI chỉ cần **redacted issue text + scoped case reference**, không cần customer profile.

### 35.2. Tín hiệu ban đầu

SOC nhận cảnh báo: “Raw DLP rule hits tuần này tăng 85%”. Một nhóm kết luận nhân viên chia sẻ quá nhiều dữ liệu; nhóm khác cho là false positives. Cả hai kết luận đều chưa đủ căn cứ.

~~~text
Week A: 1,000 raw rule hits
Week B: 1,850 raw rule hits
Claim: Risk worsened by 85 percent (NOT YET SUPPORTED)
~~~

Thực tế có nhiều thay đổi: SaaS connector mới bật giữa tuần B, detector thêm rule cho JSON/note, một integration chuyển từ **5 approved fields sang full DTO 32 fields**, endpoint coverage tăng, một phần event tuần A backfill muộn và nhiều matches nằm trong cùng action.

### 35.3. Chuẩn hóa dữ liệu và hiện tượng Simpson

Sau khi loại duplicate rules, phân tích trong **cohorts có metrics cùng định nghĩa**:

| Channel | A inspected | A matched actions | A rate/1.000 | B inspected | B matched actions | B rate/1.000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Email** | 90.000 | 900 | 10,0 | 10.000 | 110 | 11,0 |
| **SaaS sharing** | 10.000 | 10 | 1,0 | 90.000 | 180 | 2,0 |
| **Aggregate** | 100.000 | 910 | 9,1 | 100.000 | 290 | 2,9 |

**Đây là số liệu giả lập độc lập để minh họa Simpson's paradox**, không phải raw rule hits ở bảng đầu. **Cả hai channel đều tăng tỷ lệ** (email 10→11; SaaS 1→2) nhưng **aggregate giảm 9,1→2,9** do tỷ trọng traffic đổi. Không thể nói rủi ro giảm từ aggregate. Cần đánh giá **cohort mix, sensor coverage, policy versions, approval context và seasonality**.

### 35.4. Coverage mới cũng có thể tăng match count

| Metric giả lập | Trước rollout | Sau rollout | Diễn giải |
| --- | ---: | ---: | --- |
| **Discovered eligible actions** | 10.000 | 10.000 | Cùng scope giả định. |
| **Inspected** | 5.000 | 8.000 | Coverage 50%→80%. |
| **Distinct matched actions** | 100 | 240 | Count tăng 140. |
| **Matches per 1.000 inspected** | 20,0 | 30,0 | Rate cũng tăng trong observed cohorts. |
| **Confirmed incidents** | 2 | 3 | Cần kiểm tra review/incident method. |
| **Uninspected** | 5.000 | 2.000 | Vùng mù giảm, chưa biến mất. |

Không quy toàn bộ tăng match cho **hành vi xấu hơn** khi inspected population thay đổi; nhưng cũng không được bỏ qua match rate tăng. Cần so cohort sensor cũ, agent health và thực tế field over-sharing.

### 35.5. Điều tra root cause

Triage phát hiện một connector gửi **full customer object** cho AI summary endpoint khi developer thêm chức năng mới.

~~~text
Contract approved:
  scoped_case_ref
  redacted_issue_text
  issue_category
  language_code
  safe_status

Actual payload after release:
  5 approved fields
  direct_customer_contact
  delivery_address
  support_internal_note
  24 other fields not required by AI summarizer
~~~

Đây là **purpose-to-field violation** dù DLP count có thể đổi theo rule. SOC cần xác minh **flow active ở tenants/accounts nào, số requests, recipients, PEP block/allow, vendor accepted, vendor prompts/logs/copies và unknowns**. Không đưa raw JSON vào general incident ticket.

### 35.6. Correlation giữa quyết định và copy outcomes

~~~mermaid
sequenceDiagram
    participant APP as Customer support API
    participant PEP as Field-purpose authorization
    participant DLP as AI egress gateway
    participant V as Approved AI vendor
    participant S as Security investigation
    participant M as Trend metrics
    APP->>PEP: Current case summary request
    PEP-->>DLP: Allowed field contract and payload category
    DLP->>DLP: Check unknown fields and content
    DLP-->>APP: Block, allow or quarantine
    DLP->>M: Safe coverage and outcome metadata
    DLP-->>S: Contract drift candidate
    S->>V: Request supported transfer/copy evidence
    V-->>S: Observed or declared data and gaps
    S->>M: Versioned triage determination
    S->>APP: Field projection and regression changes
~~~

Nếu gateway chặn **trước external transfer**, ghi **PREVENTED trong phạm vi được chứng minh**; nếu request đã tới vendor, cần **copy/data-use reconciliation**, không tự coi sửa code là xóa bản cũ. Các logs thiếu được ghi **POTENTIAL/UNKNOWN**.

### 35.7. Remediation đo được

1. Sửa source projection chỉ xuất 5 approved fields.
2. Thêm **unknown-field reject và schema contract CI test**.
3. Chạy DLP gateway với synthetic canaries trên AI egress.
4. Rà soát **vendor data-use, prompt/log retention, subprocessor copies** theo account/plan.
5. Gỡ raw JSON logging, hạn quyền forensic case store.
6. Tìm những requests có thể đã accepted trước fix và actual recipients/copies.
7. Xử lý deletion/quarantine/vendor follow-up theo policy với per-target outcomes.
8. So before/after trên cohort và sensor version tương đồng; giữ coverage và investigation metrics.

### 35.8. Kết luận báo cáo điều hành

Một báo cáo có thể nêu: “Sau mở rộng sensor, raw hits tăng; đã xác nhận một connector gửi fields vượt purpose contract; trạng thái delivery/vendor copy đang được đối soát theo nguồn; đã sửa DTO và thêm regression. Không thể suy tổng số data leaks từ số alerts.” Không cần raw PII hoặc chắc chắn giả về downstream copies. Tách **CONFIRMED ROOT CAUSE, OBSERVED ACTIONS, POTENTIAL EXPOSURE, CONTROL IMPROVEMENT và UNKNOWN/PENDING**.

## 36. Bài tập thực hành: DLP trend cho nền tảng tài chính đa kênh

### 36.1. Đề bài

Một hệ tài chính nội bộ có **customer API, support SaaS, partner exports, DB reporting, managed endpoints, email gateway, CI/CD và AI assistant**. Những loại dữ liệu:

~~~text
tenant_ref, customer_ref, account_reference,
contact_email, phone, mailing_address,
transaction_status, transaction_amount,
support_note, payment_instrument_token,
device_ip, assigned_support_agent_ref,
retention_ref, deletion_version, updated_at
~~~

Hệ trước đây chủ yếu bật email DLP; API egress và partner reports thiếu coverage. Detector mới tìm **PII, confidential financial references, secrets và unknown-label fields**. Một số SaaS chỉ cung cấp alert events, không có eligible-action counters. Ban quản lý muốn chứng minh tiến bộ trong ba tháng mà không mở rộng quyền xem raw customer data.

### 36.2. Dữ liệu synthetic để tính

| Nguồn | Eligible tuần X | Inspected tuần X | Distinct matched | Block decisions | Confirmed cases |
| --- | ---: | ---: | ---: | ---: | ---: |
| Email | 20.000 | 19.000 | 95 | 40 | 2 |
| Managed endpoint | 5.000 | 4.000 | 80 | 30 | 1 |
| API gateway | 12.000 | 12.000 | 36 | 10 | 1 |
| Partner SaaS | Unknown | Unknown | 12 observed alerts | Unknown | Unknown |

Từ đó tính:

~~~text
Email:
  coverage = 19000 / 20000 = 95 percent
  matches_per_1000 = 95 / 19000 * 1000 = 5.0

Managed endpoint:
  coverage = 4000 / 5000 = 80 percent
  matches_per_1000 = 80 / 4000 * 1000 = 20.0

API gateway:
  coverage = 12000 / 12000 = 100 percent
  matches_per_1000 = 36 / 12000 * 1000 = 3.0

Partner SaaS:
  coverage = UNKNOWN
  matches_per_1000 = NO_DATA
~~~

**Block decisions** chưa tự là số prevented leaks; **confirmed cases** không phải số people exposed. Không cộng 12 SaaS alerts vào matched distinct actions toàn doanh nghiệp khi chưa biết rule/dedup semantics.

### 36.3. Yêu cầu thiết kế

1. Lập inventory các data classes trên API, support, partner, DB, CI và AI egress.
2. Vẽ channel/recipient/purpose map và đánh dấu gaps.
3. Định nghĩa **attempted, inspected, matched, blocked, delivered, confirmed**.
4. Chọn **source event, logical action và case keys** cùng dedup/retry semantics.
5. Xây metric dictionary gồm unit, numerator, denominator, status, window, scope, version.
6. Tính coverage và matches-per-1.000; ghi nơi **NO_DATA**.
7. Lập dashboard risk, control coverage và operations theo vai trò.
8. Thiết kế baseline theo channel/rule version, có seasonality payroll.
9. Tạo ví dụ **channel-mix Simpson's paradox** và cách báo comparable trends.
10. Viết SQL schema/query cho source coverage, actions và matches.
11. Tạo YAML monitoring policy và JSON normalized safe-event/metric fact.
12. Thiết kế Java/Spring Boot event intake với source authentication và privacy-safe logging.
13. Tạo synthetic canary suite cho email, JSON, file, OCR, secret, unknown field.
14. Phân loại **FP/FN/INCONCLUSIVE** với sampling protocol tránh selection bias.
15. Phát hiện field-contract violation khi partner cần 4 fields nhưng nhận 20.
16. Đặt alert rule riêng cho active secret, cross-tenant export, rate anomaly, source offline, rule disabled.
17. Phân biệt policy BLOCK với actual observed recipient delivery.
18. Lập incident runbook cho partner export chứa Restricted financial info.
19. Đề xuất root cause remediation thay vì mở rộng regex exceptions hàng loạt.
20. Thiết kế retention và audit-of-audit cho DLP events, quarantine, evidence và backups.
21. Thiết kế deletion/DSAR impact khi DLP event còn opaque record_ref nhưng business record hết vòng đời.
22. Viết tối thiểu 20 test cases gồm source gap, late event, policy drift và no raw PII logs.
23. Tạo KPI scorecard không bị “cải thiện” bằng cách tắt detector.
24. Nêu những điều **không thể khẳng định** về leak nếu thiếu partner/copy/recipient evidence.

### 36.4. Rubric

| Tiêu chí | Điểm kiểm tra |
| --- | --- |
| **Metric semantics** | Rule hits khác actions/cases/incidents. |
| **Coverage and quality** | Có eligible/inspected/dropped/gap/NO_DATA/time/version. |
| **Security/privacy** | Minimized logs, risk semantics và impact scope chính xác. |
| **Operations** | Alert owner, triage, root cause và post-fix evaluation. |
| **Technical examples** | SQL/Java/YAML/JSON thống nhất với định nghĩa. |
| **Transparency** | Không khẳng định delivery khi mới có accepted/attempted. |

Sản phẩm nộp gồm **metric dictionary, data-flow diagram, SQL queries, normalized event schema, executive/SOC dashboards, test matrix, investigation runbook và known-limitations register**. Một bài làm không đạt nếu coi **12 Partner SaaS alerts với unknown activity** là tỷ lệ phát hiện 100% hoặc sử dụng raw customer data để minh họa.

## 37. Anti-pattern phổ biến khi phân tích DLP trend

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| **Ít alerts = ít rủi ro.** | Sensor mất hoặc kênh không giám sát vẫn có thể rò. | Coverage, health, incident outcomes và denominator. |
| **Alerts = confirmed leaks.** | FP, blocked và legitimate transfers bị đếm sai. | Match, case, incident, exposure states tách riêng. |
| **Mỗi rule hit là một incident.** | Một upload 5 rules thành 5 vụ việc. | Dedup logical action/case theo source/correlation. |
| **Một case luôn bằng một action.** | Gộp/split sai những hành động liên quan. | Case-action mapping và versioned triage. |
| **COUNT(*) trên join rule_matches.** | Nhân số events khi nhiều rule matches. | EXISTS hoặc DISTINCT action refs theo scope. |
| **Denominator lấy từ alert table.** | Những lần NO_MATCH không tồn tại nên rate sai. | Independent eligible/inspected counts. |
| **0/0=0% hoặc 100%.** | Biến thiếu dữ liệu thành certainty. | NO_DATA/NOT_APPLICABLE và source quality. |
| **Gộp email, endpoint, SaaS rates không chuẩn hóa.** | Mẫu số khác semantics, tổng vô nghĩa. | Segmented/cohort-aware metrics. |
| **Không biết cohort mix.** | Simpson's paradox bị hiểu sai. | Stable cohorts, fixed weights khi phù hợp. |
| **Rule version mới vẫn vẽ chung không chú thích.** | Changes do detector bị coi là behavior. | Version-aware chart, change markers. |
| **Giảm sensitivity để đạt KPI alerts thấp.** | False negatives tăng, risk bị che. | Canary regression, control health. |
| **Bật monitor-only nhưng báo số files đã chặn.** | Nói quá preventive control. | Enforcement mode và action outcome riêng. |
| **HTTP 202 Accepted = dữ liệu delivered.** | Không biết async job thực gửi được chưa. | Delivery/artifact/recipient evidence. |
| **BLOCK = không có bản copy nào.** | Temp/chunks/cache và kênh khác có thể còn. | Failure boundary và downstream copy checks. |
| **Source no heartbeat = zero activity.** | Mất detection coverage. | Health/gap alert, unavailable rate. |
| **Unscannable archive = clean.** | Unsupported input bị coi safe. | UNSUPPORTED/QUARANTINE/fail policy. |
| **DLP tool thấy mọi cloud-to-cloud flow.** | Vendor internal và unmanaged paths bỏ sót. | Discovery và source/channel coverage matrix. |
| **Event-time và ingest-time dùng lẫn.** | Backfill tạo spike hoặc trend sai ngày. | Dual time fields, watermarks và revisions. |
| **Clock đồng bộ hoàn hảo mặc định.** | Incident ordering sai. | Source/collector times, correlation/sequence. |
| **Tất cả events mới đều cùng thời điểm.** | Late vendor events bị gán sai tuần. | Event-time grouping và completeness state. |
| **Policy disabled và trend giảm = improvement.** | Control bị suy yếu. | Enforce-mode monitoring, rule drift alerts. |
| **Regex match luôn là personal data thật.** | False positives, operations noise. | Ground truth, purpose and contextual review. |
| **Regex miss = không có PII.** | OCR, nested JSON, alias/encoded/multimedia blind spots. | Format/label/contract tests và limitations. |
| **Precision chỉ lấy các high-severity cases đã review.** | Selection bias khi khái quát toàn population. | Sampling protocol/strata và cohort reporting. |
| **Không đo false negatives.** | Detector miss không bị nhận ra. | Synthetic canaries, independent discoveries. |
| **Mọi FP đều được auto allow forever.** | Exception rộng và stale. | Narrow purpose/recipient/time-bound exception review. |
| **Confirmed TP = delivered to unauthorized recipient.** | Attempt blocked cũng có thể là TP policy violation. | Incident and delivery semantics riêng. |
| **Một Secret hit giống một Email hit.** | Không phản ánh blast radius. | Severity, secret validity/privilege và incident urgency. |
| **Volume leak = số matched-value occurrences.** | Duplicate values/events không đồng nghĩa affected subjects. | Verified object/recipient and subject impact analysis. |
| **Client-declared tenant/purpose coi là verified.** | Spoofing, wrong attribution. | Server-side trusted policy/source correlation. |
| **Quá ít nguồn nhưng tính enterprise coverage 100%.** | Asset inventory và eligible denominator thiếu. | Source discovery/unknowns và coverage gaps. |
| **Thêm nguồn telemetry mà không đổi metric version.** | Historical comparisons sai. | Metric/schema/source version annotations. |
| **Chỉ xem chart tổng công ty.** | Một team/channel nguy hiểm bị trộn mất. | Segmentation và small-cell protections. |
| **Public leaderboard DLP theo nhân viên.** | Intrusive privacy, misattribution và FP. | Legitimate role/purpose, restricted investigation. |
| **Lưu raw match text trong dashboard.** | DLP analytics thành shadow PII/secret store. | Category-level safe metadata. |
| **Chép full prompt/email vào incident ticket.** | Tạo một recipient/copy mới. | Restricted evidence refs và scoped review. |
| **Hash email/phone = anonymous.** | Dictionary attack và cross-dataset linkability. | Opaque scoped refs và data minimization. |
| **Chỉ xử lý DLP alert, không sửa source.** | Connector tiếp tục serialize full DTO. | Root-cause field/purpose contract fix. |
| **Có DLP nên không cần data classification.** | Unknown/derived labels và wrong fields. | Classification + content/contract controls. |
| **Có label nên không cần DLP content scan.** | Unlabeled secrets/embedded text vẫn đi ra ngoài. | Multiple independent controls. |
| **DLP không cần biết approved recipient.** | Chặn legitimate flows hoặc cho qua wrong vendor. | Recipient/purpose allowlists và conditions. |
| **Anomaly có nghĩa nguyên nhân đã rõ.** | Change point không chứng minh leak. | Correlation, triage và cause verification. |
| **Rolling baseline tự học trong incident.** | Incident kéo dài thành mức bình thường mới. | Freeze/review baseline, separate high-severity rules. |
| **Tự tắt critical alert vì quá nhiều noise.** | Miss real severe cases. | Rule tuning, grouping và protected priority. |
| **Chặn mọi traffic khi audit sink lag không review.** | Outage và workaround shadow paths. | Approved failure policy, durable buffer, capacity. |
| **Quarantine không phải data copy.** | Sensitive files giữ lâu, dễ xem lại. | Classified quarantine asset, TTL/access/audit. |
| **API delete DLP event = mọi backup đã xóa.** | Restore có thể đem raw samples trở lại. | Backup lifecycle và current restore guard. |
| **Log audit vô thời hạn vì security.** | Over-retention, privacy và cost. | Purpose-specific schedules và valid holds. |
| **Không audit người xem event store.** | Insider bulk query/export không dấu vết. | Audit-of-audit, JIT, case scope. |
| **Vendor DLP tự quản lý mọi subprocessors.** | Có thể có log/AI/backup chains khác. | Vendor data-use/location/retention review. |
| **Không có incident confirmed = không có exposure.** | Triage backlog/gaps, missing delivery evidence. | Pending/unknown, confidence và investigation SLA. |
| **Cộng categories thành tổng actions.** | Multi-label overlap làm total phình. | Non-additive category note, distinct action total. |
| **Đánh dấu GREEN dù coverage gap.** | Mất khả năng đánh giá control. | Chart quality state và explicit unknowns. |
| **Dùng production secret để test detector.** | Chính bài test gây leak. | Synthetic secret canary và sandbox. |

## 38. Checklist triển khai và vận hành DLP trend

### A. Phạm vi, mục đích và owner

1. **Đã định nghĩa DLP trend dùng để đo risk, detection, prevention hay operations chưa?**
2. **Data owner, security, privacy, platform và reviewer responsibilities đã rõ chưa?**
3. **Đã kiểm kê email, endpoint, cloud SaaS, API, DB/export, CI, logs, AI và vendor channels chưa?**
4. **Có ghi enabled/unsupported/unmanaged sources và unknown traffic không?**
5. **Có purpose-to-field, recipient và tenant scope cho các business flows không?**
6. **Có classification labels và unknown-field handling cho structured/unstructured/derived data không?**
7. **Có threat model cho insider, compromised credential, misconfig, copy restore và unobserved channels không?**
8. **Không dùng metric đơn lẻ để thay hard deny cho unauthorized Restricted transfer chứ?**

### B. Event semantics và công thức

9. **Có định nghĩa riêng action, attempt, rule hit, case, incident và copy không?**
10. **Có tách eligible, inspected, skipped, unsupported và lost events không?**
11. **Có nguồn denominator đáng tin và đúng unit/scope không?**
12. **Có distinct action dedup theo authenticated source/logical key không?**
13. **Multi-rule matches có không làm double count total actions không?**
14. **Có tách BLOCK/WARN/ALLOW/QUARANTINE khỏi DELIVERED/PREVENTED/UNKNOWN không?**
15. **Một case có thể gộp nhiều actions và có versioned decisions không?**
16. **Có metric_definition_version và document numerator/denominator/scope/window không?**
17. **Khi denominator=0 hoặc unknown có báo N/A/NO_DATA thay bịa phần trăm không?**
18. **Có công bố overlapping categories và non-additive counts không?**
19. **Metric incidents có dựa conclusive triage chứ không đếm every hit không?**
20. **Severity có xem data class, volume, recipient, key privilege và evidence không?**

### C. Trend validity và chất lượng sensor

21. **Có event time và collector time riêng, timezone/watermark/backfill handling không?**
22. **Có kiểm tra heartbeat, collector lag, drop counts và parser failures không?**
23. **Có theo dõi agent/sensor coverage, unsupported formats và rule-disable windows không?**
24. **Có baseline seasonality/cohort, minimum denominator và review rule không?**
25. **Có chú thích policy/detector/schema/source version changes trên chart không?**
26. **Đã xét Simpson's paradox và shifts giữa channels trước khi nói giảm rủi ro chưa?**
27. **Có đánh giá FP/FN trên sample/corpus với selection bias disclosed không?**
28. **Có synthetic secret/PII/file tests cho detector regression không?**
29. **Không tự learning baseline khi unresolved high-severity incident đang xảy ra chứ?**
30. **Không coi missing telemetry hoặc failed scan là no-match chứ?**
31. **Có audit change-to-policy, thresholds, exceptions và sensor configuration không?**

### D. Vận hành, investigation và actions

32. **Alert high-risk có owner, route, response SLA, evidence và reason code không?**
33. **Coverage/gap alerts độc lập với content/behavior alerts không?**
34. **Có incident runbook tìm actual delivery, potential scope và vendor copies không?**
35. **Có link với approved recipient/case/purpose và deny unauthorized fields không?**
36. **Có tracking root causes thay vì chỉ đóng từng cảnh báo không?**
37. **Remediation có verify source-side minimization, masking, label hoặc IAM fix không?**
38. **Có kiểm tra copy/quarantine/backup retention và stale replay không?**
39. **Có post-fix comparable trend và coverage quality checks không?**
40. **Có pending/unknown cases, unreviewed backlog và owner/next-review date không?**

### E. Privacy, retention và assurance

41. **Safe DLP event có field allowlist và không lưu raw PII/secret/payload trong general analytics không?**
42. **Có case-scoped restricted forensic evidence store với TTL và chain-of-custody không?**
43. **Actor/tenant/device refs được coi có thể liên kết cá nhân và có IAM không?**
44. **Có small-cell suppression và access controls cho employee/team drill-down không?**
45. **Có audit-of-audit cho analyst access, event export và policy/retention change không?**
46. **Có retention schedules riêng cho metrics, event metadata, quarantine, case và backups không?**
47. **Legal/incident hold có scope, owner, review và release process không?**
48. **DSAR/source deletion impact được xem theo purpose thay vì giữ raw audit mãi mãi không?**
49. **Restore DLP logs cũ có áp current access/expiry và không hồi sinh raw evidence không?**
50. **DLP vendor/subprocessor/data-use/region/diagnostics copies đã được review không?**

### F. Kiểm thử và quyết định quản trị

51. **Có negative test missing denominators, duplicate events và mixed units không?**
52. **Có tests event-time boundary, late batch, clock skew và metric correction không?**
53. **Có tests rule/label change, monitor-only mode và false-negative regression không?**
54. **Có test blocked vs delivered semantics và absence of unauthorized side effects không?**
55. **Có test nested JSON, OCR/PDF, unscannable content và unknown fields không?**
56. **Có test stale queue/backup restore và quarantine cleanup không?**
57. **Có dashboard data-quality labels OBSERVED/PRELIMINARY/UNKNOWN/NO_DATA không?**
58. **Có test KPI chống game bằng disabled sensors hoặc relaxed thresholds không?**
59. **Có benchmark event volume, queue capacity, dedup và privacy-safe alerting không?**
60. **Có kế hoạch xử lý unknown coverage với owner, due date và risk treatment không?**

## 39. Tổng kết

**DLP trend** là phép phân tích **xu hướng tín hiệu, hành vi và khả năng kiểm soát rủi ro thất thoát dữ liệu**, không chỉ là một biểu đồ số cảnh báo. Nó phải tách **eligible traffic, inspected actions, rule matches, blocked/allowed decisions, observed delivery, investigated cases, confirmed incidents và unknown exposure**. Một lượng alerts tăng có thể phản ánh **coverage tốt hơn**, còn alerts giảm có thể phản ánh **sensor mất, rule thay đổi hoặc channel displacement**.

Để so sánh công bằng cần **metric dictionary với numerator/denominator, dedup unit, version, event time/window/watermark, phân khúc theo channel/classification/purpose, baseline, seasonality, FP/FN và source health**. **Simpson's paradox**, backfill và policy drift đều có thể đảo chiều ý nghĩa aggregate chart. Không biết mẫu số thì báo **NO_DATA**, không thể scan file thì **UNSUPPORTED**, chưa có vendor delivery evidence thì **UNKNOWN/POTENTIAL**, không biến các trạng thái này thành zero incidents.

Với module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, công dụng quan trọng nhất của monitoring là thúc đẩy **biện pháp giảm dữ liệu tại nguồn**: bỏ field không cần, masking/redaction trước onward sharing, hạn đối tác/recipient, sửa authorization, gắn nhãn chính xác, giảm raw logging và quản lý retention/copies. DLP telemetry cũng cần **data classification, least privilege, minimization, protected investigation evidence, audit-of-audit và deletion/restore controls**.

Mục tiêu cuối cùng là có thể nói một cách **kiểm chứng được**: hoạt động nào đã được quan sát, tỷ lệ phát hiện thay đổi dưới điều kiện nào, trường dữ liệu/mục đích/recipient nào có vấn đề, sự cố nào đã được chứng minh, biện pháp khắc phục nào đã giảm risk trong phạm vi nào và **những đường dữ liệu nào vẫn chưa thể quan sát**. Khi còn thiếu evidence, ghi **PARTIAL/UNKNOWN với owner và kế hoạch xử lý**, không tuyên bố một dashboard đẹp đồng nghĩa toàn bộ dữ liệu đã an toàn.
