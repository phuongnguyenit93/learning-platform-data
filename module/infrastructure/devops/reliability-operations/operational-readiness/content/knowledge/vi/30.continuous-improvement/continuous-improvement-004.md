# Đo thời gian xử lý khoảng thiếu cùng tải công việc vận hành

Một Operational Readiness Review (ORR) có thể phát hiện nhiều khoảng thiếu: runbook chưa hoàn chỉnh, alert chưa được thử, backup chưa có bằng chứng restore, quyền truy cập production chưa được xác nhận hoặc dependency chưa có owner. Nếu chỉ đếm số khoảng thiếu đã đóng, tổ chức không biết việc khắc phục có nhanh hay không, nhóm nào đang bị nghẽn và các khoảng thiếu quan trọng có bị chờ quá lâu hay không. Ngược lại, nếu chỉ đo ticket và incident đang xử lý, nhóm có thể không nhìn thấy công việc cải thiện readiness đang cạnh tranh cùng nguồn lực với vận hành hằng ngày.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, cần đo thời gian xử lý khoảng thiếu cùng tải công việc vận hành để hiểu năng lực cải thiện thực tế. Nhóm cần theo dõi vòng đời từng gap từ lúc phát hiện đến khi được xác minh đóng, tách thời gian làm việc khỏi thời gian chờ, phân loại theo mức độ ảnh hưởng và liên kết với incident, ticket, change, toil cùng năng lực của các nhóm phụ trách. Operational Readiness Review sử dụng số liệu này để đánh giá liệu các khoảng thiếu có thể được xử lý trước mốc phát hành, liệu công việc vận hành có làm chậm remediation và liệu phạm vi release cần được điều chỉnh.

Mục tiêu không phải thúc ép nhóm đóng gap nhanh bằng mọi giá. Một gap chỉ được coi là đóng khi biện pháp khắc phục đã được kiểm chứng và bằng chứng được lưu. Đo thời gian cần đi cùng chất lượng, mức độ rủi ro, workload và khả năng duy trì công việc sau go-live.

## 1. Hiểu khoảng thiếu trong readiness

Khoảng thiếu (readiness gap) là khác biệt giữa trạng thái hiện tại và điều kiện cần có để dịch vụ được phát hành, vận hành hoặc hỗ trợ an toàn. Gap có thể được phát hiện trong ORR, test, review kiến trúc, diễn tập, incident, security assessment hoặc quá trình bàn giao.

Ví dụ:

- Chưa có accountable owner cho một dependency critical.
- SLI/SLO chưa được định nghĩa hoặc chưa có baseline.
- Alert không route tới đúng on-call.
- Runbook thiếu bước xác minh hoặc rollback.
- Backup có cấu hình nhưng chưa có restore evidence.
- Capacity test chưa bao phủ peak workload.
- Secret rotation chưa được diễn tập.
- Quyền production chưa có quy trình cấp/thu hồi.
- Vendor support entitlement không đáp ứng thời gian hỗ trợ.
- Deployment artifact không khớp artifact đã kiểm thử.
- Incident exercise chưa chứng minh được escalation path.

### Phân biệt gap, defect, risk và action

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Gap | Điều kiện readiness còn thiếu hoặc chưa được chứng minh | Chưa có bằng chứng restore |
| Defect | Hành vi hoặc thành phần không đáp ứng yêu cầu | Restore test thất bại do backup hỏng |
| Risk | Khả năng và hậu quả của một sự kiện không mong muốn | Không thể khôi phục dữ liệu trong RTO |
| Action | Công việc cụ thể để xử lý hoặc giảm gap/risk | Thêm restore test và lưu report |
| Exception | Quyết định có thẩm quyền chấp nhận sai khác trong phạm vi/thời hạn | Tạm hoãn dashboard phụ với compensating control |

Một gap có thể tạo ra nhiều action và risk. Không gộp mọi loại thành một ticket chung nếu điều đó làm mất owner, severity hoặc bằng chứng cần thiết.

## 2. Đo vòng đời xử lý gap

Để đo thời gian, cần xác định các mốc timestamp thống nhất. Nếu mỗi nhóm ghi nhận thời điểm theo cách khác nhau, số liệu không thể so sánh.

### Các mốc vòng đời

1. **Detected:** Gap được phát hiện.
2. **Recorded:** Gap được ghi vào register với mô tả đủ rõ.
3. **Triaged:** Mức độ, phạm vi và ưu tiên được đánh giá.
4. **Assigned:** Có accountable owner và người thực hiện.
5. **Started:** Công việc remediation thực sự bắt đầu.
6. **Blocked/Waiting:** Công việc phải chờ dependency, approval, vendor hoặc lịch kiểm thử.
7. **Implemented:** Thay đổi hoặc biện pháp khắc phục đã được thực hiện.
8. **Verified:** Bằng chứng xác nhận biện pháp đáp ứng tiêu chí.
9. **Closed:** Gap được owner/approver đóng theo quy trình.

Không phải gap nào cũng cần tất cả trạng thái riêng. Tuy nhiên, tổ chức cần giữ đủ timestamp để phân tích thời gian chờ, thời gian thực hiện và thời gian xác minh.

### Các đại lượng thời gian

| Chỉ số | Cách hiểu | Ý nghĩa |
|---|---|---|
| Detection-to-record | Recorded time trừ detected time | Độ trễ đưa phát hiện vào hệ thống theo dõi |
| Triage time | Triaged time trừ recorded time | Thời gian hiểu và phân loại gap |
| Assignment time | Assigned time trừ triaged time | Thời gian tìm đúng owner |
| Start delay | Started time trừ assigned time | Thời gian từ giao việc tới lúc bắt đầu |
| Active remediation time | Tổng khoảng thời gian thực sự làm việc | Effort kỹ thuật/kiểm soát cần thiết |
| Waiting time | Tổng thời gian ở trạng thái chờ | Phụ thuộc, approval, lịch, vendor hoặc tài nguyên |
| Verification time | Verified time trừ implemented time | Thời gian thu thập và đánh giá bằng chứng |
| Closure time | Closed time trừ detected time | Tổng elapsed time từ phát hiện tới đóng |
| Reopen interval | Reopened time trừ closed time trước đó | Thời gian trước khi gap tái xuất hiện |

### Elapsed time khác active work time

Elapsed time là thời gian lịch trôi qua. Active work time là thời gian thực sự dành cho remediation. Một gap có thể cần hai giờ thao tác nhưng mất ba tuần vì chờ quyền, lịch bảo trì hoặc vendor. Nếu chỉ báo active effort, tổ chức sẽ bỏ qua bottleneck; nếu chỉ báo elapsed time, nhóm có thể bị quy trách nhiệm cho thời gian chờ ngoài quyền kiểm soát.

Vì vậy, cần báo cáo cả hai và phân loại waiting reason.

## 3. Xác định quy tắc timestamp và đồng hồ đo

Một số quy tắc giúp số liệu nhất quán:

- Lưu timestamp theo UTC hoặc định dạng có timezone.
- Giữ thời điểm phát hiện ban đầu, không thay bằng thời điểm tạo ticket muộn hơn.
- Ghi thời điểm status change tự động từ workflow khi có thể.
- Phân biệt thời điểm bắt đầu làm việc với thời điểm nhận ticket.
- Không reset detected time khi chuyển nhóm hoặc đổi owner.
- Ghi reopen như một sự kiện mới nhưng vẫn liên kết gap gốc.
- Ghi waiting start/end và reason.
- Dùng cùng quy tắc lịch làm việc khi tính business hours.
- Giữ cả elapsed calendar time và business-hours time nếu cần.
- Không xóa lịch sử khi sửa metadata hoặc đổi severity.

### Calendar time và business time

Calendar time tính liên tục qua đêm, cuối tuần và ngày nghỉ. Business time chỉ tính các giờ làm việc theo lịch đã xác định. Với incident hoặc gap critical có SLA 24x7, calendar time có thể phù hợp hơn. Với action cần nhóm chuyên môn trong giờ hành chính, business time giúp phân biệt thời gian chờ ngoài lịch.

Không chọn cách tính có lợi cho kết quả. Ghi rõ loại đồng hồ trong metric, dashboard và báo cáo.

### Thay đổi severity

Severity có thể tăng hoặc giảm khi có thêm bằng chứng. Giữ lịch sử severity và timestamp thay đổi. Khi phân tích SLA, dùng severity tại từng giai đoạn hoặc quy tắc đã công bố; không ghi đè severity ban đầu để làm đẹp kết quả.

## 4. Phân loại gap để so sánh đúng

Không nên so sánh thời gian đóng của gap bảo mật critical với một việc cập nhật tài liệu nhỏ mà không phân nhóm.

### Nhóm theo chủ đề

- Ownership và support coverage.
- Architecture và dependency.
- SLI/SLO và capacity.
- Monitoring, alert và observability.
- Incident response và runbook.
- Security, IAM và secret.
- Data, backup và restore.
- Release, deployment và rollback.
- Vendor, contract và integration.
- Documentation, evidence và training.

### Nhóm theo mức độ ảnh hưởng

| Mức | Mô tả | Cách xử lý |
|---|---|---|
| Critical | Có thể gây mất dữ liệu, breach, outage nghiêm trọng hoặc không thể đáp ứng nghĩa vụ cốt lõi | Escalate ngay; thường là release blocker |
| High | Có thể làm suy giảm mạnh khả năng phục vụ, phát hiện hoặc phục hồi | Ưu tiên cao, có deadline và owner rõ |
| Medium | Tạo rủi ro có thể kiểm soát hoặc làm tăng effort vận hành | Lên kế hoạch và theo dõi |
| Low | Tác động hạn chế, có workaround rõ | Đưa vào backlog có thời hạn phù hợp |

Ngưỡng severity phải dựa trên policy, service tier, data classification, customer impact và risk appetite của tổ chức.

### Nhóm theo nguồn phát hiện

- ORR review.
- Automated policy/check.
- Performance/security test.
- Incident/postmortem.
- Game day/restore exercise.
- Customer support hoặc vendor notification.
- Architecture/change review.

Nguồn phát hiện giúp xác định liệu kiểm soát hiện tại có phát hiện gap đủ sớm hay không.

## 5. Xác định tiêu chí đóng gap

Không đóng gap chỉ vì task đã hoàn tất hoặc người thực hiện nói đã sửa. Trước khi remediation bắt đầu, cần xác định bằng chứng nào chứng minh gap được giải quyết.

Mỗi gap nên có:

- Mô tả trạng thái hiện tại.
- Trạng thái mong đợi và tiêu chí chấp nhận.
- Phạm vi service/environment/component.
- Risk và tác động nếu chưa xử lý.
- Owner chịu trách nhiệm.
- Người thực hiện và verifier nếu khác nhau.
- Bằng chứng cần nộp.
- Điều kiện reopen.

Ví dụ với gap “backup chưa có restore evidence”:

- Tiêu chí không phải “đã tạo backup job”.
- Cần chứng minh restore được vào môi trường đích.
- Kiểm tra dữ liệu, integrity và thời gian phục hồi.
- Ghi dataset, backup point, tool/version và report.
- Có owner xác nhận và lưu evidence reference.

### Definition of done

Một gap chỉ đóng khi:

- Biện pháp đã được triển khai trong đúng scope.
- Acceptance criteria đạt.
- Evidence được lưu và có thể truy vết.
- Side effect hoặc residual risk được đánh giá.
- Người có thẩm quyền xác nhận.
- Tài liệu, inventory hoặc runbook liên quan đã cập nhật.

Nếu remediation hoàn tất nhưng chưa có slot xác minh, trạng thái nên là “implemented/awaiting verification” thay vì closed.

## 6. Đo tải công việc vận hành

Operational workload gồm những công việc cần thiết để duy trì service, hỗ trợ người dùng, xử lý thay đổi và đáp ứng sự cố. Không chỉ đếm incident; các công việc nhỏ lặp lại có thể chiếm phần lớn năng lực.

### Các nguồn workload

- Incident và alert page.
- Service request và customer support ticket.
- Change, deployment và release support.
- Access request, credential rotation và certificate renewal.
- Backup, restore và data reconciliation.
- Capacity review, patching và vulnerability remediation.
- Vendor case và partner coordination.
- Manual operation và recurring task.
- Post-incident action và readiness remediation.
- Handoff, meeting, reporting và compliance evidence.

### Nhóm theo tính chất

| Nhóm | Ví dụ | Đặc điểm |
|---|---|---|
| Unplanned reactive | Incident, page, outage, urgent support | Khó dự báo, thường cần phản ứng nhanh |
| Planned operational | Patch, backup check, deployment, maintenance | Có thể lập lịch và phân bổ năng lực |
| Toil | Thao tác thủ công lặp lại, dễ tự động hóa | Tích lũy và làm giảm thời gian cải thiện |
| Improvement/remediation | Đóng gap, giảm risk, cải thiện runbook | Tạo năng lực vận hành tốt hơn trong tương lai |
| Coordination | Handoff, vendor case, cross-team review | Có thể tiêu tốn nhiều thời gian chờ và trao đổi |

### Không đếm mọi task như nhau

Một alert auto-resolve trong một phút khác với incident kéo dài nhiều giờ. Một ticket cần ba specialist khác với một request cấp quyền chuẩn. Cần ghi effort hoặc effort band, skill cần thiết và số lần handoff.

## 7. Đo toil và công việc lặp lại

Toil là công việc vận hành thủ công, lặp lại, có thể giảm bằng automation hoặc cải tiến thiết kế. Toil không đồng nghĩa mọi công việc vận hành; điều tra incident phức tạp hoặc thay đổi kiến trúc có thể cần phán đoán chuyên môn.

Dấu hiệu toil:

- Thao tác lặp lại theo checklist không thay đổi.
- Phải copy/paste dữ liệu giữa công cụ.
- Xử lý alert giống nhau nhiều lần.
- Manual retry hoặc replay message.
- Cấp quyền theo quy trình lặp lại.
- Thu thập evidence bằng tay.
- Khắc phục cùng một lỗi sau mỗi deployment.
- Làm sạch dữ liệu hoặc queue thường xuyên.

### Metric toil

- Giờ toil theo tuần/tháng.
- Tỷ lệ toil trên tổng giờ vận hành.
- Số lần thực hiện từng tác vụ lặp.
- Effort trung bình mỗi lần.
- Tỷ lệ automation và failure của automation.
- Số incident/ticket do cùng root cause.

### Ưu tiên tự động hóa

Không tự động hóa một quy trình chưa ổn định hoặc chưa hiểu rõ failure mode. Trước tiên chuẩn hóa thao tác, xác định guardrail và rollback, sau đó mới tự động hóa. Đo cả thời gian tiết kiệm lẫn lỗi mới do automation tạo ra.

## 8. Kết nối gap remediation với operational workload

Gap remediation và vận hành hằng ngày thường dùng chung người, quyền và lịch. Khi incident tăng, các action cải thiện có thể bị hoãn; khi remediation kéo dài, service tiếp tục tạo toil hoặc incident.

### Vòng lặp tác động

~~~mermaid
flowchart TD
    A[Operational workload rises] --> B[Less capacity for remediation]
    B --> C[Readiness gaps remain open]
    C --> D[More operational risk and toil]
    D --> E[Incidents and support demand]
    E --> A
    C --> F[Prioritize high-risk gap]
    F --> G[Reduce recurring cause or toil]
    G --> H[More capacity for improvement]
    H --> B
~~~

Đây là vòng lặp cần được phá vỡ bằng cách xử lý nguyên nhân lặp lại, bảo vệ capacity cho improvement và giảm phạm vi release khi gap critical chưa được giải quyết.

### Những câu hỏi phân tích

- Incident nào làm remediation bị gián đoạn nhiều nhất?
- Gap nào nếu đóng sẽ giảm nhiều toil hoặc ticket nhất?
- Nhóm nào đang có backlog cao và skill bottleneck?
- Có gap nào bị chờ approval/vendor lâu hơn thời gian thực hiện?
- Có action remediation nào tạo thêm operational workload?
- Tỷ lệ planned work bị displaced bởi unplanned work là bao nhiêu?
- Các gap tái mở có cùng root cause không?

### Ưu tiên theo leverage

Một gap về alert routing có thể giảm nhiều page bị bỏ lỡ; một automation backup check có thể giảm công việc lặp; một dependency timeout fix có thể giảm incident và queue backlog. Ưu tiên dựa trên risk reduction và workload reduction, không chỉ số lượng gap đóng.

## 9. Đo effort theo skill và nhóm phụ trách

Tổng số giờ của toàn tổ chức có thể che giấu bottleneck. Một nhóm có nhiều năng lực chung nhưng thiếu database specialist vẫn có thể làm restore gap chờ hàng tuần.

Ghi nhận:

- Team/owner chịu trách nhiệm.
- Skill cần thiết.
- Người thực hiện và verifier.
- Effort estimate/actual.
- Số lần handoff.
- Waiting reason.
- Work item liên quan.
- Mức độ có thể thay thế hoặc backup.

### Skill capacity matrix

| Skill/domain | Demand chính | Bottleneck thường gặp | Cách xử lý |
|---|---|---|---|
| Application | Code fix, config, test, runbook | Specialist hiểu sâu một service | Pairing, backup owner, documentation |
| Platform/IaC | Cluster, network, deployment | Approval hoặc quyền production | Chuẩn hóa change và access workflow |
| Database/data | Migration, backup, restore | Ít người có quyền và kinh nghiệm | Rehearsal, runbook, secondary specialist |
| Security/IAM | Threat review, policy, secret | Security review queue | Đặt lịch review và risk-based intake |
| Observability | SLI, dashboard, alert | Metric/query ownership tập trung | Reuse template và đào tạo |
| Vendor/integration | API, quota, support case | Chờ phản hồi bên ngoài | Escalation agreement và workaround |
| Operations/incident | Triage, on-call, coordination | Incident đồng thời và fatigue | Secondary coverage, IC và workload guardrail |

### Handoff cost

Mỗi lần chuyển việc có thể cần giải thích bối cảnh, chờ phản hồi và lặp lại điều tra. Theo dõi số handoff và thời gian giữa các lần nhận việc. Giảm handoff bằng cách làm rõ ownership, acceptance criteria và quyền quyết định.

## 10. Ước lượng năng lực khả dụng

Capacity phải phản ánh thời gian thực sự có thể dành cho công việc, không phải tổng giờ lịch.

~~~text
net_available_hours =
    scheduled_work_hours
    - leave_and_holidays
    - recurring_meetings
    - existing_service_operations
    - training_and_handover

planned_work_capacity =
    net_available_hours
    * improvement_allocation_factor

workload_utilization =
    actual_or_forecast_work_hours
    / net_available_hours
~~~

Các hệ số và cách phân loại phải được định nghĩa nhất quán. Không dùng improvement allocation như cam kết tuyệt đối nếu incident response có quyền ưu tiên cao hơn.

### Bảo vệ capacity cho remediation

Một tổ chức có thể dành block thời gian hoặc rotation cho readiness work. Cách phân bổ phụ thuộc service tier và incident profile. Nếu unplanned work thường xuyên chiếm hết block, cần xử lý nguyên nhân thay vì tiếp tục lập kế hoạch trên capacity không tồn tại.

### Buffer cho sự cố

Không lập kế hoạch sử dụng 100% capacity. Cần giữ buffer cho incident, escalation, urgent patch và vendor issue. Mức buffer phải dựa trên lịch sử workload và criticality, không áp dụng một tỷ lệ chung cho mọi nhóm.

## 11. Phân tích thời gian chờ và bottleneck

Gap cycle time dài không nhất thiết do remediation khó. Có thể do chờ quyền, review, môi trường, vendor, lịch maintenance hoặc người xác minh.

### Phân loại waiting reason

- Chờ owner hoặc specialist.
- Chờ approval/change window.
- Chờ vendor hoặc partner.
- Chờ môi trường/test data.
- Chờ security/legal/procurement review.
- Chờ budget hoặc capacity.
- Chờ evidence từ team khác.
- Chờ lịch diễn tập hoặc maintenance.
- Chờ quyết định risk acceptance.

### Phân tích thời gian theo trạng thái

So sánh:

- Active remediation time.
- Waiting time theo từng reason.
- Verification queue time.
- Time to assign.
- Reopen rate và rework time.

Nếu active time thấp nhưng elapsed time cao, cải thiện chính có thể là ownership, approval hoặc coordination. Nếu active time cao, cần xem độ phức tạp, thiếu kỹ năng, tooling hoặc chất lượng yêu cầu.

### Không che giấu blocked time

Blocked item vẫn là gap đang mở. Không dừng đồng hồ chỉ vì chuyển sang trạng thái blocked trừ khi metric được định nghĩa rõ là active work time. Báo cáo cycle time phải giữ elapsed time đầy đủ.

## 12. Ưu tiên backlog gap

Backlog cần được sắp theo risk và deadline thay vì chỉ theo tuổi hoặc người tạo.

### Các yếu tố ưu tiên

- Mức ảnh hưởng nếu gap tồn tại khi go-live.
- Khả năng xảy ra và exposure.
- Blast radius và số tenant/service liên quan.
- Data, security, compliance và customer impact.
- Có workaround/compensating control không.
- Thời gian cần để khắc phục và xác minh.
- Dependency/critical path.
- Release date và thời gian còn lại.
- Workload hiện tại và skill availability.

### Ma trận ưu tiên minh họa

| Risk/urgency | Năng lực khắc phục | Hành động |
|---|---|---|
| Critical, release blocker | Có thể xử lý ngay | Dành specialist và xử lý trước |
| Critical, phụ thuộc bên ngoài | Chờ vendor/approval | Escalate, tạo workaround, xem xét dừng release |
| High, ảnh hưởng nhiều service | Có owner nhưng thiếu capacity | Lập kế hoạch liên nhóm và bảo vệ capacity |
| Medium, toil cao | Dễ tự động hóa | Ưu tiên nếu giảm workload lặp đáng kể |
| Low, không ảnh hưởng release | Capacity hạn chế | Đưa vào backlog có deadline |

### Aging và escalation

Đặt ngưỡng tuổi gap theo severity và service tier. Khi vượt ngưỡng:

- Xác minh owner và trạng thái.
- Phân tích waiting reason.
- Đánh giá lại risk và release impact.
- Escalate tới risk owner/manager.
- Quyết định thêm capacity, đổi scope hoặc chấp nhận risk có thời hạn.

Không tự động hạ severity chỉ vì gap đã mở lâu.

## 13. Đo chất lượng remediation

Tốc độ đóng gap không đủ để đánh giá hiệu quả. Cần đo liệu gap có được xử lý đúng và có tái xuất hiện không.

Metric gợi ý:

- First-pass verification rate.
- Reopen rate.
- Rework hours.
- Evidence completeness.
- Acceptance criteria pass rate.
- Recurrence rate theo root cause.
- Residual risk sau remediation.
- Tỷ lệ action quá hạn.
- Tỷ lệ gap không có owner.
- Tỷ lệ gap được phát hiện lại trong audit/test.

### First-pass verification

Nếu nhiều gap bị trả lại vì thiếu bằng chứng hoặc biện pháp chưa đạt, vấn đề có thể nằm ở tiêu chí đóng không rõ, test design yếu hoặc người thực hiện chưa có đủ thông tin.

### Reopen không phải lúc nào cũng là thất bại

Gap có thể mở lại vì scope mới hoặc bằng chứng mới cho thấy rủi ro rộng hơn. Cần phân biệt:

- Remediation không hiệu quả.
- Verification ban đầu không đủ.
- Phạm vi gap ban đầu quá hẹp.
- Điều kiện môi trường thay đổi.
- Một root cause mới xuất hiện.

Giữ lịch sử để phân tích, không xóa lần đóng trước.

## 14. Chỉ số thời gian và workload nên theo dõi

Một dashboard cân bằng có thể gồm:

| Nhóm | Metric | Cách đọc |
|---|---|---|
| Gap flow | Open gaps by severity | Khối lượng rủi ro còn tồn |
| Gap flow | Median/p90 closure time | Thời gian xử lý điển hình và đuôi dài |
| Gap flow | Age of oldest critical gap | Gap critical lâu nhất còn mở |
| Gap flow | Time to assign/triage | Độ trễ ownership và phân loại |
| Gap flow | Active vs waiting time | Phân biệt effort và bottleneck |
| Quality | Reopen/first-pass verification | Chất lượng remediation |
| Operations | Incident/page/ticket volume | Demand phản ứng |
| Operations | Unplanned work hours | Mức độ công việc ngoài kế hoạch |
| Toil | Repetitive manual hours | Cơ hội automation |
| Capacity | Available vs committed hours by skill | Bottleneck và headroom |
| Delivery | Planned work displaced | Mức độ remediation bị gián đoạn |
| Outcome | Recurring incident/toil reduction | Hiệu quả sau khi đóng gap |

### Median và percentile

Average dễ bị ảnh hưởng bởi một số gap rất dài. Dùng median để mô tả gap điển hình và p90/p95 để quan sát đuôi dài. Luôn hiển thị sample size và phân nhóm severity/type; percentile từ vài record không có ý nghĩa ổn định.

### Backlog trend

Đếm gap mới, gap đóng và net change theo thời gian. Backlog giảm không nhất thiết là tốt nếu nhóm đóng gap bằng cách hạ severity hoặc chuyển sang nơi khác. Kết hợp với reopen, evidence quality và risk exposure.

## 15. Tránh metric gaming và hành vi sai lệch

Khi metric trở thành mục tiêu cứng, nhóm có thể vô tình hoặc cố ý làm số liệu đẹp hơn mà readiness không tăng.

Các anti-pattern:

- Chia một gap thành nhiều task nhỏ để giảm cycle time.
- Đóng gap khi implementation xong nhưng chưa verification.
- Chuyển gap sang backlog khác để bỏ khỏi dashboard.
- Hạ severity để đạt target.
- Không ghi gap khó hoặc gap phụ thuộc vendor.
- Dừng đồng hồ trong blocked state.
- Tính active effort như toàn bộ thời gian xử lý.
- Ưu tiên gap dễ đóng thay vì gap giảm risk lớn.
- Tạo quá nhiều ticket nhỏ làm mất bức tranh end-to-end.

### Guardrail cho metric

- Giữ immutable detected timestamp.
- Theo dõi trạng thái reopen và transfer.
- Công bố cách tính elapsed/business/active time.
- Phân nhóm theo severity và loại gap.
- Review sample evidence định kỳ.
- Theo dõi số gap mới và gap bị phát hiện lại.
- Kết hợp metric flow với risk outcome.
- Không dùng một chỉ số cycle time làm đánh giá cá nhân.

## 16. Dự báo khả năng đóng gap trước release

ORR cần biết backlog còn lại có thể được xử lý và xác minh trước mốc go-live hay không.

### Các yếu tố dự báo

- Số gap theo severity và loại.
- Effort còn lại theo skill.
- Active remediation capacity.
- Verification capacity.
- Waiting dependency và approval.
- Release deadline và change window.
- Workload incident/ticket dự kiến.
- Khả năng phát sinh gap mới từ test.

### Forecast không chỉ dựa trên velocity

Số gap đóng mỗi tuần có thể không phản ánh độ khó. Nếu tuần này đóng nhiều gap tài liệu, không có nghĩa nhóm có thể xử lý một gap restore hoặc security critical trong cùng thời gian.

Phân tích theo class of service và effort band:

- Critical blocker.
- High-risk technical.
- Security/compliance.
- Operational documentation.
- Automation/toil reduction.
- Vendor/third-party dependent.

### Kịch bản dự báo

| Kịch bản | Giả định | Cách dùng |
|---|---|---|
| Optimistic | Không phát sinh incident lớn, approval đúng hạn, specialist sẵn sàng | Giới hạn trên, không dùng làm cam kết duy nhất |
| Expected | Workload và throughput gần baseline | Kế hoạch chính |
| Constrained | Incident tăng, vendor chậm, specialist bận hoặc verification backlog | Quyết định giảm scope/dời release |

### Quyết định khi không đủ capacity

- Giảm phạm vi release hoặc chia wave.
- Dời go-live để đóng blocker.
- Bổ sung specialist/temporary capacity.
- Giảm toil hoặc dừng công việc ít ưu tiên.
- Tạo compensating control có owner và expiry nếu policy cho phép.
- Không release nếu residual risk vượt thẩm quyền chấp nhận.

## 17. Tích hợp gap tracking với incident và problem management

Incident tạo ra action; problem management tìm root cause; readiness review kiểm tra điều kiện trước phát hành. Nếu các hệ thống này tách rời, cùng một vấn đề có thể được ghi nhiều lần hoặc bị bỏ sót.

### Liên kết record

- Gap ID liên kết ORR finding.
- Incident ID liên kết sự cố đã xảy ra.
- Problem ID liên kết root cause.
- Change ID liên kết remediation deployment.
- Test/evidence ID liên kết verification.
- Risk ID liên kết residual risk và acceptance.

### Ví dụ

Một incident do queue backlog có thể tạo:

- Problem record về consumer throughput.
- Gap về thiếu alert oldest-message-age.
- Action tăng capacity và backpressure.
- Action cập nhật runbook drain/replay.
- Test evidence từ load/fault exercise.

Các record cần liên kết nhưng không nhất thiết gộp thành một. Mỗi record có lifecycle và owner phù hợp.

### Học từ incident

Đo thời gian từ incident tới action được tạo, action tới implementation và implementation tới verification. Nếu postmortem action thường xuyên quá hạn, xem xét workload, ownership và mức ưu tiên.

## 18. Bảo vệ năng lực cải tiến liên tục

Nếu mọi capacity đều dành cho vận hành phản ứng, gap sẽ tồn tại lâu và tạo thêm incident/toil. Tổ chức cần một cơ chế bảo vệ improvement work.

Các cách thực hiện:

- Dành block thời gian cải tiến trong lịch nhóm.
- Rotation chuyên trách toil reduction.
- Đặt owner cho top recurring incident.
- Tách maintenance window khỏi release window.
- Giảm alert noise và manual ticket trước khi mở rộng scope.
- Tự động hóa evidence collection có kiểm soát.
- Đào tạo backup specialist để giảm single-person dependency.
- Review backlog theo risk và tuổi định kỳ.

### Đo việc bảo vệ capacity

- Planned improvement hours so với actual.
- Planned work bị displaced bởi incident.
- Tỷ lệ gap critical được xử lý đúng hạn.
- Toil hours giảm sau automation.
- Incident recurrence sau remediation.
- Skill coverage và backup readiness.

Nếu improvement allocation liên tục bị lấn át, cần điều chỉnh staffing, service scope hoặc reliability investment.

## 19. Quy trình review backlog gap cùng workload

Một buổi review nên tập trung vào quyết định và bottleneck, không chỉ đọc từng ticket.

### Chuẩn bị

- Snapshot gap register theo severity/age.
- Incident, page, ticket và change workload.
- Effort và waiting reason.
- Capacity/roster theo skill.
- Release milestone và dependency deadline.
- Reopen, overdue và verification backlog.

### Nội dung review

1. Xem gap critical/high mới và gap sắp quá hạn.
2. Kiểm tra gap không owner hoặc chưa triage.
3. Xác định waiting bottleneck và quyết định escalation.
4. So sánh unplanned work với improvement capacity.
5. Xem toil/incident lặp lại và action có leverage cao.
6. Dự báo khả năng đóng gap trước release.
7. Quyết định đổi owner, thêm capacity, giảm scope hoặc dời mốc.
8. Ghi decision, risk acceptance và next review date.

### Cadence

Cadence phụ thuộc service tier và release phase. Trước go-live, gap critical có thể cần review thường xuyên hơn; trong normal operations, review theo chu kỳ phù hợp với backlog và risk. Không áp dụng lịch cố định nếu nó không hỗ trợ ra quyết định.

## 20. Ví dụ: gap restore test bị chậm do incident workload

Một service có gap critical: chưa có bằng chứng restore database đạt recovery objective. Database owner đã nhận action nhưng trong hai tuần liên tiếp bị gọi xử lý incident production. Restore test cần một môi trường cô lập và security reviewer để xác nhận quyền truy cập dữ liệu.

**Đo vòng đời:** Gap được phát hiện ở ORR, ghi nhận cùng ngày, triage là critical và assigned sau một ngày. Active remediation effort ước tính một ngày làm việc, nhưng elapsed time tăng vì hai incident và lịch môi trường test chưa có. Waiting time được ghi theo reason: incident interruption, environment scheduling và security review.

**Đo workload:** Dashboard cho thấy database specialist có nhiều page ngoài giờ, cùng lúc giữ backup/restore, migration và production support. Planned improvement work liên tục bị displaced. Tổng headcount của team không phản ánh bottleneck vì chỉ một người có quyền và kinh nghiệm thực hiện restore.

**Quyết định:** Service owner và operations lead dành một restore window có specialist backup, chuẩn bị environment trước, security reviewer tham gia theo lịch và tạm hoãn một change ít ưu tiên. Nếu không thể tạo bằng chứng trước release gate, release scope bị giữ lại hoặc dời lịch; gap không được đóng bằng cách chỉ cập nhật tài liệu.

**Xác minh:** Restore được thực hiện, kiểm tra integrity và thời gian, lưu report, người độc lập review và gap được đóng. Sau đó nhóm cập nhật runbook, bổ sung backup specialist và đưa restore rehearsal vào cadence để tránh tái diễn.

Ví dụ cho thấy cycle time cần tách active effort khỏi waiting time, đồng thời workload phải được phân theo skill. Cải thiện readiness có thể cần thay đổi lịch, coverage và cách tổ chức công việc chứ không chỉ giao thêm ticket.

## 21. Mẫu readiness gap record

~~~yaml
readiness_gap:
  id: "GAP-2026-041"
  service: "order-service"
  source: "operational-readiness-review"
  detected_at: "[timestamp with timezone]"
  recorded_at: "[timestamp with timezone]"
  category: "backup-and-restore"
  severity:
    current: "critical"
    history:
      - value: "high"
        changed_at: "[timestamp]"
        reason: "[new impact evidence]"
  statement:
    current_state: "Restore evidence is missing"
    expected_state: "Restore is tested and meets approved recovery objectives"
    impact: "[risk if not resolved]"
  ownership:
    accountable_owner: "[owner]"
    assignee: "[assignee]"
    verifier: "[independent reviewer]"
  lifecycle:
    status: "assigned"
    triaged_at: "[timestamp]"
    assigned_at: "[timestamp]"
    started_at: null
    implemented_at: null
    verified_at: null
    closed_at: null
  waiting:
    - reason: "environment-scheduling"
      started_at: "[timestamp]"
      ended_at: null
  acceptance:
    criteria: "[verification criteria]"
    evidence_reference: "[controlled evidence reference]"
  release_impact:
    release_id: "[release ID]"
    blocker: true
  review:
    next_review_at: "[timestamp]"
~~~

## 22. Mẫu operational workload snapshot

~~~yaml
operational_workload:
  service: "order-service"
  period:
    start: "[period start]"
    end: "[period end]"
    timezone: "UTC"
  reactive:
    incidents_by_severity:
      critical: "[count]"
      high: "[count]"
      medium: "[count]"
    pages: "[count]"
    support_tickets: "[count]"
    vendor_cases: "[count]"
  planned:
    changes: "[count]"
    maintenance_hours: "[hours]"
    access_and_security_tasks: "[hours]"
  toil:
    recurring_tasks: "[count]"
    manual_hours: "[hours]"
    top_causes:
      - "[recurring task/root cause]"
  improvement:
    gap_actions_opened: "[count]"
    gap_actions_closed: "[count]"
    hours_committed: "[hours]"
    hours_displaced: "[hours]"
  capacity:
    available_hours_by_skill:
      database: "[hours]"
      platform: "[hours]"
      application: "[hours]"
      security: "[hours]"
    verification_queue: "[count]"
  notes:
    assumptions: "[measurement assumptions]"
    data_limitations: "[known limitations]"
~~~

## 23. Mẫu gap cycle-time report

~~~yaml
gap_cycle_time_report:
  period: "[report period]"
  filters:
    service: "order-service"
    severity: "critical-and-high"
  measures:
    open_at_start: "[count]"
    new_gaps: "[count]"
    verified_closed: "[count]"
    reopened: "[count]"
    overdue: "[count]"
    median_elapsed_days: "[measured value]"
    p90_elapsed_days: "[measured value]"
    median_active_hours: "[measured value]"
    median_waiting_days: "[measured value]"
    median_verification_days: "[measured value]"
  waiting_reasons:
    - reason: "specialist-availability"
      elapsed_days: "[measured value]"
      gap_count: "[count]"
    - reason: "external-approval"
      elapsed_days: "[measured value]"
      gap_count: "[count]"
  quality:
    first_pass_verification_rate: "[measured rate]"
    reopen_rate: "[measured rate]"
    evidence_completeness: "[measured rate]"
  decision:
    bottleneck: "[evidence-based finding]"
    action: "[capacity/scope/process change]"
    owner: "[decision owner]"
~~~

Các mẫu trên chỉ mô tả cấu trúc. Dùng timestamp và số đo thực tế; ghi rõ calendar/business time, effort estimate hay actual, phạm vi dữ liệu và giới hạn đo lường. Không đưa secret hoặc dữ liệu cá nhân vào record.

## 24. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh gap được theo dõi tới khi có bằng chứng đóng, thời gian xử lý phản ánh đúng các giai đoạn và workload vận hành không làm các rủi ro quan trọng bị bỏ quên.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Gap register | ID, statement, category, severity và owner | Có biết khoảng thiếu nào còn tồn tại không? |
| Lifecycle timestamps | Detected, triaged, assigned, started, implemented, verified, closed | Có đo được vòng đời end-to-end không? |
| Time decomposition | Active, waiting, verification và business/calendar time | Bottleneck nằm ở thực hiện hay chờ đợi? |
| Closure quality | Acceptance criteria, evidence và verifier | Gap có thực sự được giải quyết không? |
| Backlog health | Age, overdue, reopen và net change | Có gap critical bị tồn đọng hoặc tái xuất hiện không? |
| Operational workload | Incident, page, ticket, change và vendor case | Công việc vận hành đang chiếm bao nhiêu capacity? |
| Toil | Recurring task, manual hours và root cause | Có thể giảm công việc lặp lại không? |
| Skill capacity | Roster, available hours và specialist bottleneck | Có đúng năng lực vào đúng thời điểm không? |
| Waiting reasons | Approval, vendor, environment và dependency wait | Có thể tháo gỡ điểm nghẽn nào? |
| Forecast | Remaining effort, capacity và release milestone | Có thể đóng và verify blocker trước release không? |
| Governance | Priority, escalation, risk acceptance và decision record | Ai có quyền đổi scope hoặc chấp nhận risk? |
| Continuous improvement | Toil reduction, recurrence và post-incident action | Remediation có giảm workload/risk về lâu dài không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi ORR kết luận backlog gap có thể quản lý được, cần chứng minh:

- Mỗi gap có statement, severity, owner và acceptance criteria.
- Lifecycle timestamp được ghi nhất quán.
- Elapsed time được tách khỏi active effort và waiting time.
- Gap critical/high có deadline, escalation và release impact rõ.
- Gap chỉ đóng sau khi verification và evidence đạt.
- Reopen và rework được ghi nhận.
- Operational workload gồm incident, ticket, change, vendor và toil.
- Capacity được phân theo skill và có buffer cho unplanned work.
- Bottleneck và waiting reason có action/owner.
- Forecast tính cả verification capacity và gap mới có thể phát sinh.
- Quyết định scope/date/risk acceptance có thẩm quyền và bằng chứng.
- Action cải tiến có cách đo outcome sau khi triển khai.

Nếu gap critical không thể được xác minh trước release gate, không dùng số lượng gap đóng hoặc active effort thấp để kết luận readiness đạt. Cần xử lý blocker, thay đổi phạm vi hoặc có quyết định risk acceptance hợp lệ theo policy.

## 25. Những sai lầm thường gặp

**Chỉ đo số gap đã đóng.** Không cho biết gap mất bao lâu hoặc có được verify không. Đo cycle time và closure quality.

**Đồng nhất elapsed time với effort.** Thời gian chờ approval/vendor không giống thời gian thực hiện. Tách active và waiting.

**Dừng đồng hồ khi blocked.** Làm cycle time đẹp giả tạo và che bottleneck. Giữ elapsed time đầy đủ.

**Đóng gap khi implementation xong.** Chưa chứng minh tiêu chí đạt. Dùng trạng thái awaiting verification.

**Gộp mọi gap vào một backlog.** Critical security gap bị lẫn với việc tài liệu nhỏ. Phân loại severity và domain.

**Đếm headcount thay cho capacity.** Thiếu skill, quyền hoặc lịch trực vẫn tạo bottleneck. Tính theo skill và thời điểm.

**Không tính toil.** Công việc thủ công lặp lại tiếp tục lấy mất thời gian cải thiện. Đo giờ và nguyên nhân toil.

**Dùng velocity chung để dự báo.** Gap khác nhau về effort và dependency. Forecast theo class of service/skill.

**Tối ưu cycle time bằng cách chọn việc dễ.** Risk lớn vẫn tồn tại. Ưu tiên theo impact và release criticality.

**Không liên kết incident với readiness gap.** Cùng root cause tiếp tục tạo incident và action rời rạc. Liên kết record.

**Dùng metric làm chỉ tiêu cá nhân.** Có thể tạo hành vi đóng sớm hoặc hạ severity. Dùng metric để cải thiện hệ thống làm việc.

**Không đo outcome sau automation.** Automation có thể tạo lỗi mới hoặc chỉ chuyển toil sang nơi khác. Đo tiết kiệm thực và failure rate.

## 26. Checklist kết thúc đánh giá

Trước khi ORR xác nhận thời gian xử lý gap và operational workload được kiểm soát, hãy kiểm tra:

- Gap có ID, statement, category, severity và accountable owner.
- Detected, triaged, assigned, started, implemented, verified và closed timestamps rõ.
- Calendar time, business time, active effort và waiting time được phân biệt.
- Waiting reason và handoff được ghi.
- Acceptance criteria và verifier xác định trước khi đóng.
- Evidence có reference và truy vết được.
- Backlog được phân theo severity, age và domain.
- Reopen, rework, overdue và gap mới được theo dõi.
- Incident, page, ticket, change, vendor case và toil được tính vào workload.
- Effort và capacity được phân theo skill.
- Unplanned work, buffer và planned-work displacement được quan sát.
- Bottleneck có owner và action.
- Forecast xét remaining effort, verification và release deadline.
- Gap critical không được đóng chỉ để đạt target cycle time.
- Decision về scope, date và residual risk có approver.
- Outcome sau remediation/automation được đo.

Đo thời gian xử lý khoảng thiếu cùng tải công việc vận hành giúp tổ chức hiểu liệu readiness đang được cải thiện với tốc độ phù hợp hay backlog chỉ đang chuyển từ trạng thái này sang trạng thái khác. Khi lifecycle timestamp, active effort, waiting reason, quality of closure và workload theo skill được nhìn cùng nhau, nhóm có thể tìm đúng bottleneck, bảo vệ capacity cho remediation và ưu tiên việc giảm rủi ro lâu dài. Quyết định go-live cần dựa trên gap đã được xác minh, năng lực còn lại và workload thực tế, không chỉ dựa vào số lượng task đã đóng.
