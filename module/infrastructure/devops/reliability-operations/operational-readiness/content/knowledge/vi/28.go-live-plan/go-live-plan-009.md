# Ghi nhận thời điểm hoàn tất và chuyển trách nhiệm theo dõi

Một đợt triển khai có thể kết thúc về mặt kỹ thuật nhưng dịch vụ vẫn chưa thực sự được bàn giao cho vận hành. Pipeline báo deploy thành công, traffic đã chuyển sang phiên bản mới, nhưng dashboard chưa được xác nhận, alert vẫn gửi đến nhóm triển khai, người trực chưa có runbook hoặc nhóm hỗ trợ chưa biết thời điểm phải nhận trách nhiệm. Nếu chỉ ghi một timestamp “deployment completed”, tổ chức không thể xác định chính xác khi nào dịch vụ đạt trạng thái sẵn sàng, ai chịu trách nhiệm theo dõi và ai phải phản ứng khi có sự cố sau go-live.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, cần ghi nhận riêng các mốc hoàn tất kỹ thuật, xác nhận dịch vụ, bắt đầu vận hành, kết thúc giai đoạn hỗ trợ tăng cường và chuyển trách nhiệm theo dõi. Mỗi mốc phải có định nghĩa, timestamp, timezone, nguồn bằng chứng, người xác nhận và phạm vi áp dụng. Việc chuyển trách nhiệm chỉ hoàn tất khi nhóm tiếp nhận có thông tin, quyền, công cụ, lịch trực và khả năng xử lý cần thiết; nhóm bàn giao và nhóm nhận cùng xác nhận thời điểm hiệu lực.

## Phân biệt các mốc hoàn tất trong go-live

“Go-live hoàn tất” thường được dùng cho nhiều sự kiện khác nhau. Nếu không định nghĩa, các nhóm có thể ghi cùng một thời điểm dù thực tế các hoạt động kết thúc ở những thời điểm khác nhau.

| Mốc | Ý nghĩa | Bằng chứng thường dùng |
|---|---|---|
| Deployment completed | Artifact/cấu hình đã được triển khai lên target theo kế hoạch | Pipeline run, deployment event, artifact digest |
| Technical validation completed | Health check, smoke test, dependency check và kiểm tra kỹ thuật đạt | Test report, health endpoint, deployment verification |
| Traffic cutover completed | Traffic hoặc workload đã chuyển sang phiên bản/môi trường mới theo phạm vi | Routing change, load balancer event, traffic metrics |
| Business go-live confirmed | Người dùng hoặc quy trình nghiệp vụ được phép sử dụng chức năng mới | Business acceptance, transaction evidence, go-live approval |
| Operational monitoring accepted | Nhóm vận hành xác nhận có thể theo dõi, nhận alert và xử lý theo support model | Test page, dashboard review, roster và runbook acceptance |
| Handover effective | Trách nhiệm theo dõi và phản ứng chuyển sang nhóm nhận theo thỏa thuận | Handover record, acceptance và effective timestamp |
| Hypercare completed | Giai đoạn hỗ trợ tăng cường kết thúc sau khi đạt exit criteria | Hypercare review, incident/action status, sign-off |
| Go-live closed | Hồ sơ triển khai được đóng sau khi điều kiện, action và trách nhiệm còn lại đã được xử lý | Closure record, evidence index, decision log |

Các mốc có thể trùng thời điểm trong một đợt triển khai đơn giản, nhưng vẫn phải được định nghĩa riêng. Ví dụ deployment có thể hoàn tất lúc 10:05, traffic cutover lúc 10:20, business owner xác nhận lúc 10:35 và operations nhận trách nhiệm lúc 11:00. Một timestamp duy nhất sẽ che mất khoảng thời gian mà nhóm triển khai vẫn phải điều phối.

### Không đồng nhất deployment success với operational acceptance

Pipeline xanh chỉ chứng minh các bước mà pipeline kiểm tra đã hoàn thành. Nó không tự chứng minh:

- Người dùng hoàn tất được hành trình nghiệp vụ.
- SLI/SLO đang nằm trong ngưỡng.
- Alert đến đúng on-call và được ACK.
- Dashboard, logs, traces và runbook truy cập được.
- Nhóm tiếp nhận có quyền cần thiết.
- Dependency và vendor support sẵn sàng.
- Incident hoặc action item đang mở có owner.
- Nhóm nhận đã chấp nhận trách nhiệm theo dõi.

Vì vậy, deployment record và handover record cần liên kết với nhau nhưng có trạng thái riêng.

## Định nghĩa “hoàn tất” theo tiêu chí có thể kiểm chứng

Trước khi triển khai, nhóm cần xác định tiêu chí cho từng milestone. Tránh ghi “hoàn tất khi mọi thứ ổn định” nếu không có metric, observation window và người có quyền xác nhận.

### Deployment completed

Chỉ ghi mốc này khi:

- Tất cả target nằm trong phạm vi change đã được xử lý hoặc có ngoại lệ được ghi.
- Artifact/version/digest đúng với release được phê duyệt.
- Pipeline/deployment controller báo kết quả cuối cùng.
- Không còn rollout hoặc migration bắt buộc đang chạy mà chưa được ghi nhận.
- Trạng thái target được kiểm tra từ nguồn runtime phù hợp.
- Các target thất bại, bị bỏ qua hoặc đang ở trạng thái unknown có owner và disposition.

Nếu rollout chỉ thành công một phần, ghi trạng thái partial và danh sách target cụ thể. Không ghi deployment completed cho toàn service khi còn một nhóm instance chưa được xử lý.

### Technical validation completed

Kiểm tra ít nhất:

- Health/readiness và smoke test.
- Kết nối dependency, database, queue, cache và external API.
- Error rate, latency, throughput và saturation.
- Data integrity hoặc transaction correctness theo phạm vi.
- Alert, dashboard, logs và traces.
- Backup, rollback hoặc recovery readiness nếu change yêu cầu.
- Security baseline và access policy.

Mỗi test cần có kết quả, thời điểm, môi trường, version và người xác nhận. Nếu một test không áp dụng, ghi N/A và lý do; không bỏ trống để người đọc đoán.

### Business go-live confirmed

Business owner hoặc người được ủy quyền xác nhận:

- Chức năng được mở cho nhóm người dùng hoặc quy trình đã định.
- Các business journey trọng yếu đạt tiêu chí.
- Dữ liệu hoặc giao dịch được ghi nhận đúng.
- Giới hạn tính năng, tenant, region hoặc traffic được thông báo.
- Workaround và customer communication sẵn sàng nếu có degraded mode.
- Các điều kiện còn mở đã được chấp thuận đúng thẩm quyền.

Business go-live có thể xảy ra trước khi toàn bộ rollout kết thúc nếu mô hình progressive delivery cho phép một cohort sử dụng trước. Khi đó, ghi rõ cohort, tỷ lệ traffic và điều kiện mở rộng.

### Operational monitoring accepted

Nhóm vận hành phải xác nhận:

- Dashboard cần thiết truy cập được và thể hiện đúng service/version/environment.
- Alert rule đã bật, đúng severity và có route đến roster hiện hành.
- Test page hoặc test notification đến đúng primary/secondary và có ACK.
- Runbook liên kết từ alert, có hướng dẫn triage và escalation.
- Logs/traces/metrics có quyền truy cập phù hợp.
- On-call coverage và specialist contact có hiệu lực.
- Nhóm nhận biết cách mở incident, tham gia bridge và cập nhật stakeholder.
- Quyền thao tác production được cấp theo least privilege/JIT.

Một alert được cấu hình không có nghĩa là monitoring đã được tiếp nhận. Phải kiểm tra đường đi từ signal đến notification, người nhận, ACK và hành động đầu tiên.

## Ghi nhận timestamp có thể truy vết

Timestamp dùng để dựng timeline go-live, đo thời gian triển khai, xác định trách nhiệm và phân tích incident. Một mốc thời gian cần có đủ thông tin để tránh hiểu nhầm.

### Trường timestamp bắt buộc

- Tên sự kiện/milestone.
- Thời điểm xảy ra theo định dạng chuẩn.
- Timezone hoặc UTC offset.
- Nguồn phát sinh timestamp.
- Record/event ID.
- Service, release, environment và phạm vi target.
- Người hoặc hệ thống ghi nhận.
- Người xác nhận nếu đây là milestone cần approval.
- Trạng thái và ghi chú nếu có ngoại lệ.

Khuyến nghị lưu timestamp chuẩn hóa theo UTC, đồng thời hiển thị timezone địa phương cho người vận hành khi cần. Ví dụ:

~~~text
2026-12-01T10:20:00+07:00
2026-12-01T03:20:00Z
~~~

Hai giá trị trên biểu diễn cùng một thời điểm. Không ghi thời gian như “10:20 sáng” mà thiếu ngày và timezone. Với hệ thống phân tán, đồng bộ clock bằng NTP hoặc cơ chế tương đương và lưu nguồn timestamp để biết mốc nào do pipeline, monitoring hay con người tạo.

### Phân biệt event time và recorded time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nguồn phát sinh.
- **Recorded time:** thời điểm record được tạo hoặc đồng bộ vào hệ thống quản lý.
- **Acknowledged time:** thời điểm người nhận xác nhận đã nhận trách nhiệm/thông báo.
- **Effective time:** thời điểm quyết định hoặc chuyển trách nhiệm có hiệu lực.

Ví dụ pipeline kết thúc lúc 10:05 nhưng webhook chỉ được ghi vào change system lúc 10:07. Event time là 10:05; recorded time là 10:07. Không thay event time bằng recorded time để tính deployment duration.

Với xác nhận bằng tay, ghi cả thời điểm người xác nhận và nguồn xác nhận. Nếu người xác nhận nhập record muộn, không sửa timestamp để làm như sự kiện xảy ra sớm hơn.

### Độ chính xác và tính toàn vẹn

Độ chính xác timestamp cần tương xứng với mục đích:

- Đo thời gian pipeline có thể cần độ chính xác đến giây.
- Handover giữa ca trực cần timestamp đủ rõ đến phút và timezone.
- SLA/incident cần quy tắc rõ về mốc bắt đầu, ACK và resolution.

Giữ event log gốc hoặc ID có thể truy xuất. Không chỉnh sửa âm thầm các timestamp sau khi đã dùng để báo cáo SLA hoặc quyết định readiness; nếu cần sửa do clock skew hoặc nhập sai, ghi revision, lý do, người sửa và giá trị cũ/mới.

## Xây dựng go-live timeline

Go-live timeline là chuỗi sự kiện theo thời gian từ trước triển khai đến khi vận hành tiếp nhận và hypercare kết thúc. Timeline cần dùng cùng một release ID, change ID và service ID để có thể đối chiếu.

### Các mốc trước khi triển khai

- Readiness review completed và decision authority.
- Change approved, maintenance window và communication sent.
- Pre-deployment baseline captured.
- Backup/snapshot/recovery point verified khi phù hợp.
- On-call, bridge và escalation roster confirmed.
- Deployment start và target scope confirmed.

### Các mốc trong triển khai

- Artifact promoted và digest verified.
- Deployment started/completed theo từng batch.
- Migration/configuration change completed.
- Canary started, observation và decision mở rộng.
- Traffic cutover hoặc feature enablement.
- Technical validation và business validation.
- Rollback/abort nếu có, cùng thời điểm và người quyết định.

### Các mốc sau triển khai

- Business go-live confirmed.
- Operations monitoring accepted.
- Handover effective và nhóm nhận ACK.
- Hypercare start, review checkpoints và exit decision.
- Action/risk được đóng hoặc chuyển owner.
- Hypercare completed và go-live closure.

### Timeline cần phản ánh partial rollout

Nếu release được triển khai theo region hoặc cohort, ghi mốc cho từng nhóm:

| Scope | Deployment complete | Traffic cutover | Validation | Monitoring owner |
|---|---|---|---|---|
| Internal cohort | 09:15 +07 | 09:20 +07 | 09:30 +07 | Release team |
| Region A | 10:05 +07 | 10:20 +07 | 10:40 +07 | Region A operations |
| Region B | 11:00 +07 | 11:15 +07 | 11:35 +07 | Region B operations |

Đây là ví dụ minh họa. Không dùng một mốc global nếu các region hoặc cohort có thời điểm chuyển traffic và owner khác nhau. Một service có thể đã go-live cho cohort A nhưng chưa go-live cho cohort B.

## Chuyển trách nhiệm theo dõi là một handover có xác nhận

Monitoring handover là thời điểm nhóm vận hành hoặc nhóm hỗ trợ nhận trách nhiệm theo dõi tín hiệu, nhận cảnh báo, triage và điều phối xử lý theo support model. Handover phải có người bàn giao và người nhận, phạm vi, thời điểm hiệu lực và các ngoại lệ.

### Trách nhiệm của nhóm bàn giao

Nhóm triển khai/service team cần:

- Cung cấp release summary, artifact/version và thay đổi cấu hình.
- Xác nhận target đã triển khai và kết quả validation.
- Giải thích thay đổi về architecture, dependency và failure mode.
- Chuyển dashboard, alert, runbook, logs/traces và link evidence.
- Hướng dẫn cách triage alert mới hoặc thay đổi.
- Bàn giao incident, known issue, risk và action item đang mở.
- Xác nhận access cần thiết và cách yêu cầu quyền khẩn cấp.
- Hỗ trợ nhóm nhận trong khoảng transition/hypercare đã thống nhất.

### Trách nhiệm của nhóm tiếp nhận

Nhóm operations/on-call cần:

- Kiểm tra dashboard, alert route và test page.
- Xác nhận primary/secondary roster và escalation.
- Đọc runbook, hiểu mức độ impact và bước triage đầu tiên.
- Xác nhận quyền truy cập monitoring, incident tool và production theo policy.
- Biết gọi service owner, engineering specialist, platform và vendor.
- Chấp nhận hoặc từ chối handover dựa trên tiêu chí đã thống nhất.
- Ghi nhận các gap, điều kiện và thời điểm nhận trách nhiệm.

### Handover acceptance

Handover chỉ được đánh dấu accepted khi:

- Scope service/component/environment được xác định.
- Người nhận có coverage phù hợp với criticality.
- Alert đã được route đến roster đúng và kiểm thử.
- Dashboard/runbook/evidence có thể truy cập.
- Nhóm nhận hiểu release change và known issue.
- Incident đang mở có owner và next update.
- Quyền cần thiết đã được cấp hoặc có quy trình JIT khả dụng.
- Điều kiện còn lại được ghi, có risk owner và deadline.
- Effective timestamp và người xác nhận được ghi trong record.

Nếu nhóm nhận chưa thể thực hiện bước triage hoặc không nhận được page, không ghi handover accepted chỉ vì đã gửi email thông báo.

## Phân định trách nhiệm trước, trong và sau handover

Trong giai đoạn chuyển tiếp, trách nhiệm phải được phân chia để tránh khoảng trống hoặc hai nhóm cùng giả định nhóm kia đang xử lý.

| Giai đoạn | Release/engineering team | Operations/on-call | Service owner |
|---|---|---|---|
| Trước cutover | Chịu trách nhiệm deployment và validation | Chuẩn bị dashboard, alert, roster và runbook | Quyết định readiness và xử lý blocker |
| Sau cutover, trước acceptance | Giữ trách nhiệm điều phối release và lỗi liên quan release | Shadow, quan sát, xác minh alert và chuẩn bị nhận | Theo dõi risk, quyết định rollback/escalation |
| Sau handover effective | Hỗ trợ L3 theo support agreement | Primary monitoring, ACK, triage và incident coordination theo mô hình | Accountable về sức khỏe service và risk |
| Trong hypercare | Specialist support và fix lỗi release | Theo dõi, triage và điều phối theo thỏa thuận | Review điều kiện và quyết định exit |
| Sau hypercare | Hỗ trợ theo quy trình L3 thông thường | Vận hành theo BAU support model | Duy trì ownership, SLO và lifecycle |

Mô hình thực tế có thể khác. Với service team tự trực 24/7, release team và operations có thể là cùng một nhóm. Dù vậy, vẫn cần ghi rõ vai trò và mốc chuyển từ release command sang BAU monitoring.

### Không để khoảng trống trách nhiệm

Một transition record phải trả lời:

- Ai đang theo dõi alert ngay bây giờ?
- Ai ACK page đầu tiên?
- Ai điều phối incident nếu có impact?
- Ai có quyền rollback hoặc tắt feature?
- Ai xử lý lỗi code và ai xử lý platform/dependency?
- Ai cập nhật stakeholder?
- Ai giữ trách nhiệm với incident mở trước thời điểm handover?

Nếu có hai nhóm cùng tham gia, xác định primary coordinator và quy tắc chuyển quyền. Không để cả hai nhóm cùng thực hiện thay đổi production mà không có một người điều phối.

## Thiết kế giai đoạn hypercare và tiêu chí kết thúc

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live, trong đó nhóm triển khai, engineering và operations phối hợp sát hơn bình thường để phát hiện và xử lý vấn đề sớm.

Hypercare không phải một khoảng thời gian cố định cho mọi service. Thời lượng phụ thuộc criticality, thay đổi, traffic, dữ liệu, số lượng dependency và mức độ tự tin của operations.

### Thiết lập hypercare

Record cần nêu:

- Thời điểm bắt đầu và dự kiến kết thúc.
- Primary incident coordinator và escalation path.
- Nhóm engineering/platform/database/security tham gia.
- Kênh bridge và tần suất status update.
- Dashboard và metric được theo dõi.
- Điều kiện gọi specialist hoặc vendor.
- Phạm vi support ngoài giờ.
- Các known issue và risk đang mở.
- Tiêu chí exit và người phê duyệt.

### Tiêu chí exit hypercare

Không chỉ kết thúc hypercare vì đã hết số ngày. Cần xác minh:

- SLI/SLO và business metrics ổn định trong observation window đã định.
- Không có incident critical/high chưa có mitigation và owner.
- Alert volume, false positive và routing đã được điều chỉnh.
- Runbook và dashboard phản ánh release hiện tại.
- Operations đã thực hành triage và biết escalation.
- Action item bắt buộc đã hoàn tất hoặc được chấp nhận có điều kiện đúng thẩm quyền.
- Capacity, queue, database và dependency không có dấu hiệu suy giảm bất thường.
- Business owner xác nhận quy trình vận hành đạt yêu cầu.
- Service owner và operations lead chấp thuận chuyển sang BAU.

Nếu điều kiện chưa đạt, có thể kéo dài hypercare, giới hạn traffic hoặc quay lại decision authority. Mọi gia hạn cần có owner, lý do, thời hạn mới và risk review.

## Bàn giao incident, risk và action item đang mở

Handover phải chuyển cả bối cảnh, không chỉ danh sách ticket. Với mỗi incident/action:

- ID và severity/priority.
- Impact hiện tại và cohort/region bị ảnh hưởng.
- Timeline và quyết định đã thực hiện.
- Mitigation đang áp dụng.
- Hypothesis hoặc nguyên nhân đang điều tra.
- Người đang giữ ownership.
- Việc tiếp theo và thời điểm cập nhật.
- Điều kiện stop/rollback.
- Evidence và link runbook.
- Nhóm specialist/vendor đang tham gia.

Đối với risk và exception:

- Risk statement và residual risk.
- Người chấp nhận và thời hạn.
- Compensating control đang hoạt động.
- Trigger khiến risk phải escalates.
- Action remediation, owner và due date.

Nhóm nhận phải xác nhận đã nhận trách nhiệm cho từng mục hoặc chỉ rõ mục nào còn thuộc nhóm cũ theo support agreement. Không chuyển tất cả ticket sang queue mới rồi coi trách nhiệm đã được bàn giao.

## Ghi nhận monitoring handover record

Một record nên lưu các thông tin sau:

| Nhóm thông tin | Trường |
|---|---|
| Nhận dạng | Handover ID, service ID, release ID, change ID |
| Phạm vi | Component, environment, region, tenant/cohort |
| Nhóm bàn giao | Team, contact, accountable owner |
| Nhóm nhận | Team, primary/secondary roster, service owner |
| Thời điểm | Handover requested, accepted, effective, hypercare start/end |
| Monitoring | Dashboard, alert, synthetic check, logs/traces |
| Support | Coverage, severity, ACK target, escalation |
| Open work | Incident, risk, exception, action và vendor case |
| Acceptance | Accepted/conditional/rejected, điều kiện và approver |
| Evidence | Test page, validation, link, timestamp và reviewer |

### Ví dụ YAML

~~~yaml
monitoring_handover:
  handover_id: HDO-ORDERS-2026-009
  service_id: svc-orders-prod
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  scope:
    environments:
      - production
    components:
      - orders-api
      - orders-worker
    regions:
      - ap-southeast-1
  handover:
    requested_at: "2026-12-01T10:30:00+07:00"
    accepted_at: "2026-12-01T10:55:00+07:00"
    effective_at: "2026-12-01T11:00:00+07:00"
    status: accepted_with_conditions
  from:
    team: commerce-engineering
    accountable: release-lead
  to:
    team: order-reliability
    accountable: operations-lead
    primary_roster: orders-primary
    secondary_roster: orders-secondary
  monitoring:
    dashboard: orders-production-overview
    alert_policy: orders-production-alerts
    test_page:
      sent_at: "2026-12-01T10:48:00+07:00"
      acknowledged_at: "2026-12-01T10:49:12+07:00"
      result: passed
  support:
    coverage: 24x7
    escalation_policy: orders-escalation
    engineering_l3: commerce-engineering
  open_items:
    - id: ACT-ORDERS-2026-088
      owner: database-owner
      due_date: "2026-12-05"
      condition: "Complete and verify restore exercise"
  approvals:
    service_owner: approved
    release_lead: approved
    operations_lead: approved
  hypercare:
    started_at: "2026-12-01T11:00:00+07:00"
    planned_exit_review: "2026-12-08T11:00:00+07:00"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Không dùng tên người hoặc roster giả định trong hệ thống thật; thay bằng định danh chính thức. Handover có điều kiện phải liên kết với risk/decision record, owner và expiry. Các timestamp phải lấy từ nguồn sự kiện tương ứng và có timezone.

## Quy trình ghi nhận mốc và chuyển trách nhiệm

~~~mermaid
flowchart TD
    A[Readiness decision và change approval] --> B[Capture baseline và xác nhận roster]
    B --> C[Deploy theo batch/canary]
    C --> D[Record deployment completion]
    D --> E[Traffic cutover và technical/business validation]
    E --> F{Validation đạt?}
    F -- Không --> G[Abort/rollback hoặc incident]
    G --> H[Record decision và timeline]
    F -- Có --> I[Operations kiểm tra monitoring và test page]
    I --> J{Handover criteria đạt?}
    J -- Không --> K[Giữ trách nhiệm transition, lập action]
    K --> I
    J -- Có --> L[Hai nhóm xác nhận effective time]
    L --> M[Hypercare và theo dõi guardrails]
    M --> N{Exit criteria đạt?}
    N -- Không --> O[Gia hạn/mitigate/re-review]
    O --> M
    N -- Có --> P[Chuyển BAU và đóng go-live record]
~~~

### Trình tự thực hiện

1. **Chốt định nghĩa milestone:** thống nhất deployment complete, validation complete, business go-live, handover effective và hypercare exit.
2. **Chuẩn bị timeline:** tạo release/change ID và xác định nguồn timestamp cho từng sự kiện.
3. **Xác nhận người trực:** kiểm tra primary/secondary, specialist và escalation trước khi mở traffic.
4. **Triển khai và ghi event:** pipeline/runtime tool ghi deployment start/end, target và artifact digest.
5. **Xác minh kỹ thuật/nghiệp vụ:** lưu kết quả smoke test, SLI, transaction và business approval.
6. **Kiểm tra monitoring handover:** test dashboard, alert route, ACK, runbook và access.
7. **Xác nhận handover:** hai bên xác nhận scope, open items, acceptance status và effective timestamp.
8. **Theo dõi hypercare:** review metric, incident, action và risk theo cadence.
9. **Xác nhận exit:** kiểm tra exit criteria, ký xác nhận và chuyển sang BAU.
10. **Đóng hồ sơ:** liên kết timeline, decision, evidence, action và owner hiện tại.

## Xử lý khi handover bị trì hoãn hoặc không được chấp nhận

Nếu nhóm nhận từ chối handover, record phải nêu lý do cụ thể. Các blocker thường gặp:

- Không có primary/secondary coverage.
- Test page không đến đúng người hoặc không có ACK.
- Dashboard/alert thiếu hoặc sai service label.
- Runbook không mô tả release mới.
- Nhóm nhận không có quyền truy cập hoặc thao tác cần thiết.
- Dependency/vendor contact chưa được xác nhận.
- Incident critical đang mở nhưng chưa có người điều phối.
- SLI/business validation chưa đạt.
- Risk hoặc exception chưa có người chấp nhận.

### Trạng thái handover

- **Pending:** đang chuẩn bị, trách nhiệm vẫn theo transition agreement.
- **Accepted:** nhóm nhận đã đáp ứng tiêu chí và xác nhận effective time.
- **Accepted with conditions:** nhóm nhận tiếp quản trong phạm vi/guardrail cụ thể, với risk acceptance và action có owner/deadline.
- **Rejected:** chưa đủ điều kiện; nhóm bàn giao giữ trách nhiệm theo thỏa thuận.
- **Superseded:** record bị thay bởi handover mới do đổi scope hoặc owner.

Không để trạng thái pending kéo dài mà không có người chịu trách nhiệm theo dõi. Chỉ định một transition owner, thời hạn giải quyết và escalation nếu quá hạn.

### Trách nhiệm khi handover bị trì hoãn

Trước effective timestamp, nhóm bàn giao hoặc release owner vẫn giữ trách nhiệm điều phối theo transition plan. Nhóm nhận có thể shadow và hỗ trợ nhưng chưa được coi là primary owner nếu chưa chấp nhận. Nếu có incident, incident commander xác định người điều phối và specialist theo incident process; không chờ tranh luận ownership.

Nếu quyết định go-live có điều kiện, ghi rõ có được phép mở traffic hay không, giới hạn cohort, ai theo dõi và điều kiện dừng. Handover rejected không tự động có nghĩa phải rollback; quyết định triển khai và quyết định chuyển support là hai quyết định liên quan nhưng khác nhau.

## Đo lường chất lượng bàn giao

Theo dõi các chỉ số giúp phát hiện vấn đề trong quy trình:

- Thời gian từ deployment completed đến technical validation completed.
- Thời gian từ business go-live đến monitoring accepted.
- Thời gian từ handover request đến effective timestamp.
- Tỷ lệ handover accepted ngay lần đầu.
- Số lần test page sai route hoặc không ACK.
- Số incident sau go-live bị chuyển nhầm team.
- Số alert không có runbook hoặc owner.
- Số action/risk bị bỏ sót khi chuyển giao.
- Tỷ lệ hypercare exit đúng tiêu chí.
- Số incident phát sinh trong hypercare và thời gian mitigation.
- Tỷ lệ evidence/timestamp có nguồn và timezone đầy đủ.

Không tối ưu chỉ số bằng cách đặt effective timestamp sớm hơn thực tế hoặc chấp nhận handover khi chưa đủ điều kiện. Chỉ số phải phản ánh trải nghiệm vận hành và độ rõ trách nhiệm.

## Ví dụ: go-live orders-api và chuyển monitoring

Một release orders-api được triển khai theo canary. Pipeline hoàn tất lúc 10:05, nhưng traffic chỉ bắt đầu chuyển lúc 10:20. Smoke test đạt lúc 10:30; business owner xác nhận checkout flow lúc 10:40. Operations kiểm tra dashboard và test page lúc 10:48, primary ACK lúc 10:49:12. Hai nhóm thống nhất monitoring handover có hiệu lực lúc 11:00.

Trong handover, nhóm nhận phát hiện restore exercise còn một action chưa hoàn tất. Hai bên ghi action owner là database team, deadline và biện pháp bù trừ. Nếu risk được chấp nhận theo policy, record phải dẫn đến decision/risk acceptance riêng. Hypercare kéo dài một tuần với review hằng ngày.

Đến ngày exit review, nhóm kiểm tra:

- SLI availability, latency và error rate ổn định trong observation window.
- Không có incident critical/high đang mở.
- Alert routing đúng roster và runbook được cập nhật.
- Queue age, database lag và capacity trong giới hạn.
- Action restore đã có evidence và được xác minh.
- Operations có thể triage và gọi specialist.
- Business owner xác nhận các hành trình trọng yếu.

Nếu tất cả tiêu chí đạt, service owner và operations lead xác nhận hypercare completed, chuyển support sang BAU và ghi timestamp closure. Nếu action restore chưa đạt, có thể gia hạn hypercare hoặc giữ điều kiện/risk theo thẩm quyền; không tự đóng chỉ vì lịch đã hết một tuần.

## Lưu trữ timeline và evidence

Go-live record nên liên kết:

- Service catalog và ownership record.
- ORR decision và readiness evidence.
- Change ID, release ID, artifact digest và deployment events.
- Traffic cutover và validation test.
- Business acceptance.
- Monitoring handover record và test page evidence.
- Incident, risk, exception và action item.
- Hypercare review và exit decision.
- Final closure timestamp và người xác nhận.

Giữ event log gốc và decision history theo retention policy. Nếu timeline được tổng hợp thủ công, nêu rõ nguồn của từng mốc. Không chép một chuỗi timestamp vào nhiều tài liệu rồi cập nhật từng bản riêng; nên duy trì một timeline chuẩn và để các hồ sơ khác tham chiếu.

### Bảo vệ thông tin

Handover record có thể chứa contact, cấu trúc hạ tầng, alert route và chi tiết bảo mật. Áp dụng:

- Access control theo vai trò.
- Không đưa secret, token, private key hoặc password vào record.
- Dùng ID và link đến hệ thống có kiểm soát quyền.
- Ghi audit trail khi thay đổi effective time hoặc acceptance.
- Lưu timezone và nguồn timestamp.
- Giữ bản lịch sử để điều tra incident/audit.
- Thu hồi quyền của nhóm cũ theo transition plan sau khi hết trách nhiệm.

## Những sai lầm thường gặp

- **Chỉ ghi deployment completed:** không biết validation, business go-live và handover đã xảy ra chưa.
- **Dùng một timestamp cho mọi milestone:** che mất thời gian transition và khoảng trống trách nhiệm.
- **Thiếu timezone:** timeline giữa nhóm hoặc hệ thống bị lệch.
- **Dùng recorded time thay event time:** số liệu deployment duration và SLA sai.
- **Không kiểm tra test page:** alert được cấu hình nhưng không đến đúng người.
- **Coi gửi tài liệu là acceptance:** nhóm nhận chưa chứng minh có thể vận hành.
- **Không ghi open incident/action:** bối cảnh và nghĩa vụ bị mất khi đổi nhóm.
- **Không xác định owner trước effective time:** hai nhóm cùng nghĩ nhóm kia đang theo dõi.
- **Hypercare kết thúc theo lịch:** bỏ qua SLI, incident và điều kiện còn mở.
- **Accepted with conditions không có risk owner:** điều kiện trở thành khoản nợ không ai theo dõi.
- **Không cập nhật roster và routing:** dashboard ghi owner mới nhưng page vẫn đến nhóm cũ.
- **Đóng go-live khi chưa có evidence:** không thể chứng minh dịch vụ đã được tiếp nhận.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Định nghĩa và tiêu chí hoàn tất cho từng milestone go-live.
- Timeline có service/release/change ID, event time, recorded time, timezone và nguồn.
- Deployment target, artifact/version và trạng thái partial/success được ghi chính xác.
- Technical validation có test result và metric theo phạm vi.
- Business go-live có người có thẩm quyền và evidence.
- Monitoring handover có nhóm bàn giao, nhóm nhận, scope và effective timestamp.
- Dashboard, alert, test page, ACK, runbook và access đã được kiểm tra.
- Primary/secondary roster, escalation và specialist/vendor coverage hoạt động.
- Incident, risk, exception và action đang mở có owner và next update.
- Trách nhiệm trước/sau handover và trong hypercare được phân định.
- Hypercare có start, review cadence, exit criteria và exit approver.
- Go-live with conditions có guardrail, stop condition, owner, deadline và risk acceptance.
- Handover record được hai bên xác nhận và có link đến evidence gốc.
- Final closure chỉ xảy ra khi điều kiện bắt buộc đã được xác minh hoặc xử lý theo authority.
- Timeline và decision history có thể truy xuất sau khi service đi vào BAU.

Nếu không chứng minh được thời điểm nhóm nhận bắt đầu chịu trách nhiệm, ai nhận alert hoặc ai giữ incident đang mở, việc chuyển sang vận hành chưa hoàn tất. ORR cần ghi rõ milestone còn thiếu, owner hiện tại, điều kiện bàn giao và người có quyền xác nhận effective time.

## Duy trì trách nhiệm theo dõi sau go-live

Service owner tiếp tục accountable về sức khỏe và lifecycle của service; operations/on-call nhận trách nhiệm monitoring theo effective time; engineering giữ support L3 theo agreement; incident commander điều phối khi có major incident; business owner xác nhận tác động và hành trình nghiệp vụ; release owner bảo đảm hồ sơ triển khai và các nghĩa vụ còn lại được đóng.

Rà soát lại monitoring handover khi thay đổi roster, alert route, dashboard, service owner, support hours, dependency hoặc release topology. Sau mỗi go-live, kiểm tra timeline có đầy đủ event source, hypercare exit có evidence và các action còn lại đã được chuyển đúng owner. Khi service chuyển sang BAU, cập nhật service catalog và paging platform theo cùng effective time; khi trách nhiệm thay đổi lần nữa, tạo handover record mới liên kết record cũ.

Ghi nhận thời điểm hoàn tất và chuyển trách nhiệm theo dõi giúp tổ chức biết chính xác điều gì đã hoàn tất, khi nào nhóm vận hành nhận trách nhiệm và ai phải hành động nếu dịch vụ suy giảm. Khi milestone có định nghĩa, timestamp có nguồn và timezone, handover có acceptance, hypercare có exit criteria và các nghĩa vụ còn lại có owner, quá trình go-live có thể được kiểm chứng và bàn giao an toàn.
