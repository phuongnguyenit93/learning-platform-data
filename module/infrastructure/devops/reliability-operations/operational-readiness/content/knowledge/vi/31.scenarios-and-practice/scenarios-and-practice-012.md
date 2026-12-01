# Bàn giao hồ sơ, hướng dẫn thao tác và kế hoạch cải tiến cho người nhận

Một dịch vụ có thể đã triển khai thành công, dashboard hiển thị dữ liệu và runbook đã được lưu trong kho tài liệu, nhưng đội vận hành vẫn chưa sẵn sàng tiếp nhận. Người trực có thể không biết service phụ thuộc vào hệ thống nào, không có quyền mở dashboard, không rõ ai phê duyệt thao tác khôi phục hoặc không thể thực hiện một bước trong runbook. Hồ sơ bàn giao thiếu owner, trạng thái dữ liệu hoặc các rủi ro còn mở cũng khiến đội nhận phải tự tìm lại thông tin trong lúc có sự cố.

**Bàn giao hồ sơ, hướng dẫn thao tác và kế hoạch cải tiến cho người nhận** là hoạt động chuyển giao có kiểm chứng giữa nhóm triển khai và nhóm chịu trách nhiệm vận hành. Nhóm bàn giao cung cấp hồ sơ kỹ thuật/nghiệp vụ, hướng dẫn các thao tác thường lệ và ứng phó, cùng các vấn đề còn tồn tại. Nhóm nhận thực hành trên tình huống đại diện, xác nhận quyền truy cập, làm rõ trách nhiệm và thống nhất kế hoạch cải tiến có owner, deadline, tiêu chí hoàn thành. Việc bàn giao chỉ được chấp nhận khi người nhận có đủ thông tin, quyền hạn và năng lực để vận hành trong phạm vi đã thỏa thuận.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bài thực hành nối ORR với trách nhiệm production sau khi phát hành. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy hồ sơ bàn giao phải cho thấy ai sở hữu service, cách đo độ tin cậy, dependency nào cần theo dõi, cảnh báo nào cần phản ứng, quy trình nào được phép thực hiện và rủi ro nào cần tiếp tục quản lý. Bàn giao là một quyết định vận hành dựa trên evidence, không chỉ là gửi link tài liệu hoặc tổ chức một buổi giới thiệu.

## 1. Mục tiêu và phạm vi bàn giao

Một lần bàn giao hoàn chỉnh cần giúp người nhận trả lời được:

1. Dịch vụ cung cấp capability nào, phục vụ ai và ranh giới trách nhiệm ở đâu?
2. Ai là Service Owner, Operations Owner, Data Owner, dependency owner và on-call?
3. Kiến trúc, luồng dữ liệu, dependency và failure domain quan trọng là gì?
4. SLI/SLO, dashboard và alert nào phản ánh sức khỏe dịch vụ?
5. Khi có alert hoặc incident, người trực cần kiểm tra và thực hiện bước nào?
6. Những thao tác nào được phép tự thực hiện, thao tác nào cần approval hoặc specialist?
7. Backup, restore, rollback, failover và data reconciliation được thực hiện ra sao?
8. Rủi ro, known issue, workaround và action nào còn mở?
9. Đội nhận đã thực hành và chứng minh được các thao tác quan trọng chưa?
10. Sau bàn giao, ai theo dõi cải tiến và ai có quyền chấp nhận residual risk?

### 1.1. Bàn giao những gì?

| Nhóm | Nội dung bàn giao | Câu hỏi người nhận cần trả lời |
|---|---|---|
| Service context | Mục đích, user journey, service tier, owner và support model | Dịch vụ làm gì và ai chịu trách nhiệm? |
| Architecture | Sơ đồ, runtime components, network boundary và failure domain | Request/data đi qua đâu? |
| Dependencies | Internal service, platform, vendor, quota và escalation | Thành phần nào có thể làm service suy giảm? |
| Reliability objectives | SLI/SLO, error budget, RTO/RPO và capacity target | Healthy được định nghĩa thế nào? |
| Observability | Dashboard, metric, log, trace, alert và routing | Phát hiện và định vị vấn đề ở đâu? |
| Runbooks | Routine operation, incident response, recovery và maintenance | Thực hiện thao tác an toàn ra sao? |
| Data operations | Data ownership, backup, restore, migration và reconciliation | Dữ liệu được bảo vệ và phục hồi thế nào? |
| Security/access | Role, privileged access, secrets ownership và audit | Ai được phép làm gì? |
| Release/change | Deploy, feature flag, rollback/roll-forward và change window | Thay đổi production theo quy trình nào? |
| Open items | Defect, known issue, exception, risk và action | Việc gì còn tồn tại và ai xử lý? |
| Support/communication | On-call, service desk, incident bridge và vendor contact | Gọi ai khi cần hỗ trợ? |

### 1.2. Xác định phạm vi được nhận

Hồ sơ cần ghi service, component, release/version, environment, region, tenant/cohort và capability thuộc phạm vi bàn giao. Nếu một platform hoặc vendor vẫn do nhóm khác quản lý, ghi rõ ranh giới và cách phối hợp. Không dùng câu “Operations sở hữu toàn bộ hệ thống” khi quyền vận hành thực tế chỉ bao phủ một số component.

### 1.3. Bàn giao trách nhiệm khác với chuyển quyền sở hữu tài sản

Một số resource có thể vẫn thuộc account, subscription hoặc platform team khác. Điều cần chuyển là trách nhiệm vận hành đã được thỏa thuận: ai theo dõi, ai xử lý, ai phê duyệt và ai chịu trách nhiệm cuối cùng. Nếu ownership kỹ thuật, data ownership và business accountability thuộc các bên khác nhau, phải thể hiện riêng trong service catalog/RACI.

## 2. Chuẩn bị hồ sơ bàn giao

Hồ sơ cần được tập hợp trước buổi walkthrough để người nhận có thời gian đọc và nêu câu hỏi. Tài liệu phải có owner, version, ngày cập nhật và nguồn tham chiếu.

### 2.1. Service overview và ownership

Gồm:

- Tên service, mục đích, capability và critical user journey.
- Business owner, Service Owner, Operations Owner và domain owners.
- Service tier/criticality và support hours.
- Production environments, regions, tenants và deployment model.
- Repo/artifact/configuration references và release version đang chạy.
- Ranh giới trách nhiệm với platform, security, data và vendor.
- On-call schedule, escalation contacts và incident command path.

### 2.2. Architecture và dependency map

Sơ đồ nên thể hiện:

- Entry point/API gateway và luồng request.
- Application components, worker, scheduler và data store.
- Queue/topic/event stream và background workflow.
- Identity, secrets, network và certificate dependencies.
- External API/vendor, quota và failure mode.
- Region/zone, replication và failover boundary.
- Telemetry pipeline và alerting path.

Ghi ngày xác minh và đánh dấu dependency đã xác nhận, suy luận hoặc chưa rõ. Sơ đồ cũ không nên được xem là bằng chứng hiện trạng nếu production đã thay đổi.

### 2.3. Reliability objectives và capacity

Bàn giao:

- SLI definition, measurement boundary và dashboard.
- SLO/availability/latency/completion target.
- Error budget policy và burn-rate alert.
- RTO/RPO theo business/data class.
- Capacity baseline, peak profile, quota và headroom.
- Scaling behavior, saturation indicators và known bottleneck.
- Dependency budget, timeout và retry contract nếu có.

Người nhận cần hiểu mục tiêu nào là cam kết, mục tiêu nào là guardrail nội bộ và metric nào chỉ dùng chẩn đoán.

### 2.4. Monitoring và alert catalog

Mỗi alert quan trọng cần có:

- Alert ID/name và symptom được phát hiện.
- Severity, condition, threshold/window và resolve behavior.
- Service/environment/region/operation scope.
- Owner/team route, primary/secondary escalation.
- Dashboard/query link và time range hữu ích.
- Runbook link, first safe action và stop condition.
- Known false positive, silence policy và expiry nếu có.

Đưa cả cảnh báo mất telemetry/collector heartbeat vào hồ sơ. Không được hiểu dashboard không có dữ liệu là hệ thống khỏe mạnh.

### 2.5. Runbook và operating procedures

Chia theo nhóm:

- Routine operation: kiểm tra health, rotate, scale, backup status và housekeeping.
- Alert triage: xác định scope, xem dashboard/log/trace và phân loại severity.
- Incident response: escalation, containment, communication và recovery.
- Data operations: backup/restore, replay, reconciliation và correction.
- Release/change: deploy, feature flag, rollback/roll-forward và verification.
- Security/access: access review, privileged action và break-glass.
- Vendor/dependency: kiểm tra status, mở case và escalation.

Runbook cần nêu precondition, quyền, bước thực hiện, expected result, stop condition, approval và recovery verification. Lệnh destructive hoặc thay đổi dữ liệu cần cảnh báo rõ và yêu cầu xác nhận phù hợp.

### 2.6. Data và recovery package

Ghi:

- Data Owner và source of truth.
- Data classification, retention và sensitivity.
- Backup policy, retention, encryption và restore evidence.
- RTO/RPO và recovery point hiện tại.
- Data migration/cutover state, watermark và reconciliation report.
- Queue/consumer offset, DLQ và replay boundary.
- Transaction unknown, mismatch và data correction process.

Không đưa secret, raw customer data hoặc credential vào bộ hồ sơ. Dùng link có RBAC và reference đã mask.

### 2.7. Known issues, risks và exceptions

Mỗi mục còn mở cần có:

- ID và mô tả tác động.
- Severity/priority và phạm vi ảnh hưởng.
- Workaround đã được phê duyệt (nếu có).
- Risk owner, action owner và approver nếu có acceptance.
- Deadline, expiry và reassessment trigger.
- Evidence cần để đóng.

Phân biệt defect chưa sửa, risk acceptance, N/A, NOT_TESTED và improvement backlog. Không ghi tất cả thành “known limitation” mà không có trạng thái và owner.

## 3. Chuẩn hóa cấu trúc hồ sơ và source of truth

Hồ sơ bàn giao cần dễ tìm và không tạo nhiều bản khác nhau cùng được coi là bản chính thức.

### 3.1. Tổ chức theo service

Một cấu trúc tham khảo:

```text
service-handover/
  overview/
    service-profile.md
    ownership-and-support.md
  architecture/
    architecture-diagram.pdf
    dependency-register.md
    data-flow.md
  reliability/
    sli-slo.md
    capacity-profile.md
    dashboard-catalog.md
    alert-catalog.md
  operations/
    routine-operations.md
    incident-runbook.md
    recovery-runbook.md
    release-and-rollback.md
  data/
    backup-restore.md
    migration-reconciliation.md
  security/
    access-model.md
    privileged-operations.md
  handover/
    open-items.md
    walkthrough-record.md
    acceptance-record.md
    improvement-plan.md
```

Đây là cách sắp xếp minh họa; dùng repository/document system chính thức của tổ chức. Không tạo bản sao không đồng bộ nếu đã có service catalog hoặc knowledge base làm source of truth.

### 3.2. Metadata cho từng tài liệu

Nên có:

- Document ID/title.
- Service/component và scope.
- Owner/maintainer.
- Version/revision và last verified date.
- Reviewer/approver khi cần.
- Related runbook/alert/change/risk IDs.
- Access classification và retention policy.
- Next review date hoặc update trigger.

### 3.3. Link và quyền truy cập

Người nhận phải mở được tài liệu bằng identity/role vận hành thực tế. Kiểm tra link không trỏ tới workspace cá nhân của người rời dự án, quyền không phụ thuộc tài khoản tạm và tài liệu nhạy cảm chỉ mở cho nhóm phù hợp.

## 4. Lập kế hoạch knowledge transfer

Một buổi trình bày không đủ để chứng minh người nhận có thể vận hành. Kế hoạch cần kết hợp đọc trước, walkthrough, thực hành có giám sát và xác nhận năng lực.

### 4.1. Các hình thức chuyển giao

- **Document review:** người nhận đọc hồ sơ và ghi câu hỏi.
- **Architecture walkthrough:** người thiết kế giải thích luồng request/data và failure domain.
- **Operational walkthrough:** người triển khai trình diễn routine operation và incident triage.
- **Shadow:** người nhận quan sát người bàn giao thực hiện.
- **Reverse-shadow:** người nhận tự thực hiện, người bàn giao quan sát và chỉ can thiệp khi cần.
- **Tabletop exercise:** diễn tập quyết định/communication theo một incident giả định.
- **Hands-on exercise:** thực hiện thao tác an toàn trong staging/sandbox hoặc môi trường được phê duyệt.

### 4.2. Ma trận năng lực

| Năng lực | Mức cần đạt | Cách xác minh |
|---|---|---|
| Tìm service owner/dependency owner | Biết đúng contact và escalation | Tra cứu service catalog và contact path |
| Đọc SLI/SLO dashboard | Giải thích trạng thái và xu hướng | Phân tích một tình huống mẫu |
| Triage alert | Xác định scope/severity và mở đúng runbook | Reverse-shadow alert exercise |
| Routine operation | Thực hiện thao tác thường lệ đúng quyền | Hands-on walkthrough |
| Incident escalation | Gọi đúng vai trò và ghi timeline | Tabletop/notification test |
| Recovery | Hiểu precondition, approval và verification | Restore/recovery exercise phù hợp |
| Data reconciliation | Đọc mismatch và xác định owner | Walkthrough report/query |
| Release/rollback | Biết gate và point of no return | Tabletop hoặc rehearsal |
| Security/access | Dùng role và privileged path đúng policy | Access verification và audit review |

Mức năng lực phải phù hợp vai trò. Service Desk không cần quyền sửa database; Operations có thể cần triage và chạy runbook được ủy quyền; DBA/Data Owner chịu trách nhiệm các thao tác dữ liệu chuyên sâu.

### 4.3. Ghi nhận câu hỏi và gap

Mỗi câu hỏi chưa giải đáp cần được ghi vào issue/action register, có người trả lời và deadline. Không coi “đã giải thích trong buổi họp” là bằng chứng nếu runbook/tài liệu vẫn chưa cập nhật.

## 5. Walkthrough thao tác vận hành

Walkthrough phải bám vào thao tác thật và thể hiện cả điều kiện không được tiếp tục.

### 5.1. Routine health check

Người nhận thực hiện:

1. Mở service dashboard và xác nhận time range/data freshness.
2. Kiểm tra SLI, SLO và error budget trend.
3. Kiểm tra capacity, saturation và dependency status.
4. Kiểm tra queue/backlog, scheduled jobs và data freshness nếu có.
5. Kiểm tra alert firing/resolved và telemetry pipeline.
6. Ghi nhận deviation và escalation theo threshold.

### 5.2. Alert triage

Với một alert đại diện:

1. Xác nhận alert ID, service, environment, region và severity.
2. Kiểm tra alert có phải test/silence/known issue không.
3. Mở dashboard/query từ alert và kiểm tra tín hiệu gốc.
4. Xác định user/business impact và blast radius.
5. Mở runbook và kiểm tra precondition/quyền.
6. Chọn hành động an toàn hoặc escalation; không chạy lệnh ngoài authority.
7. Ghi timeline và evidence.
8. Xác minh service recovery bằng SLI/business signal.

### 5.3. Thao tác cần approval

Ví dụ: failover, data restore, replay hàng loạt, thay đổi network policy, xóa dữ liệu, rotate credential production hoặc tắt security control. Người nhận phải biết:

- Ai có quyền phê duyệt?
- Bằng chứng nào cần trước khi thực hiện?
- Blast radius và side effect là gì?
- Cách rollback/compensation?
- Audit record cần lưu ở đâu?

Không thực hiện thao tác destructive chỉ để chứng minh đã đọc runbook. Dùng sandbox hoặc rehearsal được phê duyệt.

### 5.4. Đánh giá khả năng sử dụng runbook

Runbook được xem là usable khi operator có thể tìm, hiểu và thực hiện bước được ủy quyền mà không cần kiến thức ngầm của tác giả. Ghi lại:

- Link hỏng hoặc quyền thiếu.
- Thiếu command/query cụ thể.
- Expected result không rõ.
- Thiếu stop condition hoặc approval.
- Lệnh không còn phù hợp với version hiện tại.
- Thiếu recovery verification hoặc cleanup.

## 6. Diễn tập incident và recovery khi bàn giao

Chọn một số tình huống đại diện theo criticality và failure mode.

### 6.1. Tabletop incident

Ví dụ: latency tăng do payment dependency, queue backlog tăng, database replication lag hoặc alert không được acknowledge. Người nhận cần xác định:

- Ai là Incident Commander?
- Ai kiểm tra service/dependency/data?
- Severity và customer impact được xác định thế nào?
- Khi nào cần page secondary hoặc vendor?
- Ai có quyền pause rollout, failover hoặc rollback?
- Thông tin nào cần truyền cho business/support?
- Evidence nào xác nhận phục hồi?

### 6.2. Hands-on exercise

Ưu tiên thao tác ít rủi ro trong staging/sandbox: mở dashboard, chạy read-only query, kiểm tra queue, xác minh alert route hoặc thực hiện synthetic transaction. Nếu test production path, phải có approval, target scope, stop condition và người giám sát.

### 6.3. Recovery exercise

Với service có dữ liệu bền vững, kiểm tra ít nhất khả năng truy cập backup/restore evidence và hiểu quy trình. Khi policy yêu cầu thực hành restore, thực hiện trong môi trường được phê duyệt, đo RTO/RPO và xác minh data integrity. Không thay thế restore test bằng việc đọc tài liệu.

### 6.4. Đánh giá kết quả

Mỗi exercise có trạng thái `PASS`, `FAIL`, `BLOCKED` hoặc `NOT_TESTED`, kèm evidence và action. Nếu người nhận cần tác giả hướng dẫn từng bước, kết quả có thể là shadow complete nhưng reverse-shadow chưa đạt.

## 7. Chuyển giao ownership và quyền truy cập

Hồ sơ chỉ có giá trị khi người nhận có thể truy cập và thực hiện trách nhiệm được giao.

### 7.1. Ownership matrix

Xác định rõ:

- Service Owner: trách nhiệm tổng thể và SLO.
- Operations Owner: routine operations và incident response trong phạm vi được giao.
- Technical/Engineering Owner: code, release và defect remediation.
- Data Owner: data definition, integrity, access và correction approval.
- Platform Owner: shared runtime/network/storage/observability.
- Security Owner: security control và incident escalation.
- Vendor Owner: contract, support entitlement và provider escalation.
- Business Owner: business impact, priority và acceptance authority theo policy.

### 7.2. Access handover

Kiểm tra:

- Người nhận có role cần thiết cho dashboard, logs, traces, ticketing và deployment status.
- Privileged access theo JIT/break-glass và approval.
- On-call paging và escalation channel hoạt động.
- Service account/workload identity có owner và rotation process.
- Secret/certificate không phụ thuộc tài khoản cá nhân.
- Quyền của thành viên rời dự án được thu hồi theo quy trình.
- Audit trail cho thao tác nhạy cảm được bật.

Không gửi password, token hoặc private key trong tài liệu bàn giao. Chuyển quyền qua identity/access management chính thức.

### 7.3. Xác nhận quyền bằng thao tác

Không chỉ xem group membership. Người nhận cần mở dashboard, xem log/trace, tạo/nhận ticket hoặc thực hiện read-only operation bằng account của họ. Với quyền high-impact, xác nhận approval path mà không cần thực hiện thay đổi nguy hiểm.

## 8. Bàn giao rủi ro, known issues và action còn mở

Những vấn đề chưa hoàn tất cần chuyển giao có kiểm soát.

### 8.1. Open item register

Mỗi mục ghi:

- ID, mô tả và loại: defect/risk/exception/technical debt/improvement.
- Severity/priority và ảnh hưởng.
- Scope/service/version/tenant.
- Workaround/containment đã được phê duyệt.
- Risk owner, action owner và team chịu trách nhiệm.
- Due date, expiry và review cadence.
- Acceptance criteria và evidence cần nộp.
- Escalation nếu trễ hoặc điều kiện xấu đi.

### 8.2. Không chuyển rủi ro bằng một dòng ghi chú

Nếu gap cần risk acceptance, phải có risk record, người có thẩm quyền, điều kiện, guardrail và expiry. Đội nhận được thông tin về risk không đồng nghĩa đội đó đã chấp nhận trách nhiệm/rủi ro.

### 8.3. Known issue và workaround

Workaround cần nêu khi nào được dùng, ai được dùng, side effect, điều kiện dừng và cách hoàn nguyên. Gắn workaround với defect/fix plan. Nếu workaround tạo security/data risk, cần review tương ứng.

## 9. Lập kế hoạch cải tiến sau bàn giao

Bàn giao không nên biến mọi gap thành backlog không thời hạn. Kế hoạch cải tiến cần ưu tiên các việc giúp giảm rủi ro và tăng khả năng tự vận hành.

### 9.1. Phân loại cải tiến

- Reliability: cải thiện SLI/SLO, resilience, capacity và dependency isolation.
- Observability: bổ sung metric, dashboard, alert và telemetry freshness.
- Response: cải thiện paging, escalation, incident role và communication.
- Runbook: làm rõ thao tác, quyền, stop condition và recovery verification.
- Data: reconciliation, backup/restore, retention và data quality.
- Security/access: least privilege, JIT, secret ownership và audit.
- Automation: giảm thao tác thủ công có rủi ro và tăng tính lặp lại.
- Documentation: cập nhật architecture, service catalog và dependency map.
- Knowledge: đào tạo, tabletop, reverse-shadow và diễn tập định kỳ.

### 9.2. Ưu tiên theo rủi ro và giá trị

Đánh giá:

- Tác động nếu không làm.
- Khả năng xảy ra/tái diễn.
- Phạm vi ảnh hưởng và blast radius.
- Mức giảm risk khi hoàn thành.
- Effort, dependency và thời gian.
- Nghĩa vụ policy/hợp đồng.
- Khả năng kiểm chứng hiệu quả.

Action chặn incident critical, data loss hoặc thiếu alert/on-call thường có ưu tiên cao hơn cải thiện tiện ích ít tác động. Không dùng điểm số đơn lẻ để thay thế judgment và authority policy.

### 9.3. Action phải có acceptance criteria

Ví dụ action tốt:

> Thêm alert cho queue oldest age theo SLO, route tới messaging on-call, bổ sung runbook triage/replay có idempotency check và diễn tập non-ack escalation. Hoàn thành khi alert firing đúng, page được acknowledge/escalate theo policy và người nhận thực hiện được reverse-shadow.

Action yếu: “Cải thiện monitoring” hoặc “Đào tạo Operations”. Những câu này không nói rõ thay đổi nào, ai chịu trách nhiệm và bằng chứng nào chứng minh đã hoàn tất.

### 9.4. Chia kế hoạch theo thời hạn

| Nhóm | Thời hạn tham khảo | Ví dụ |
|---|---|---|
| Immediate/exit blocker | Trước khi chấp nhận bàn giao hoặc trước khi mở rộng production | Bổ sung owner/on-call, sửa alert critical, xử lý data integrity issue |
| Short-term | Trong chu kỳ cải tiến đầu sau bàn giao | Hoàn thiện runbook, dashboard, reverse-shadow, capacity alert |
| Medium-term | Theo roadmap reliability | Tự động hóa recovery, cải thiện architecture/dependency isolation |
| Continuous | Review định kỳ | Game day, SLO review, access review, dependency review |

Thời hạn cụ thể phải theo risk, service tier và nguồn lực được phê duyệt.

## 10. Tiêu chí chấp nhận bàn giao

Người nhận cần có quyền từ chối hoặc yêu cầu bàn giao có điều kiện khi hồ sơ hoặc năng lực chưa đủ.

### 10.1. Nhóm tiêu chí

| Nhóm | Điều kiện chấp nhận |
|---|---|
| Documentation | Hồ sơ đúng version, có owner, link truy cập được và đủ nội dung thiết yếu |
| Ownership | RACI, on-call, escalation và ranh giới trách nhiệm rõ |
| Observability | Dashboard/alert/telemetry hoạt động và người nhận truy cập được |
| Runbook | Thao tác đại diện được walkthrough/reverse-shadow; quyền và stop condition rõ |
| Recovery | Backup/restore/rollback/failover evidence phù hợp với service tier |
| Data | Data Owner, source of truth, reconciliation và open transaction được ghi |
| Security | Access model, privileged process và secret ownership được xác nhận |
| Open risks | Risk/exception có authority, owner, guardrail, expiry và deadline |
| Competency | Người nhận chứng minh được năng lực theo vai trò |
| Improvement | Action plan có priority, owner, due date và acceptance criteria |

### 10.2. Các quyết định có thể đưa ra

- **ACCEPT:** các điều kiện bắt buộc đạt; đội nhận xác nhận ownership.
- **ACCEPT WITH CONDITIONS:** chỉ còn gap được phép quản lý theo risk acceptance, scope/guardrail/expiry và authority rõ.
- **DEFER:** cần thêm hồ sơ, quyền, exercise hoặc evidence trước khi nhận.
- **REJECT/NO-GO:** còn gap critical, nghĩa vụ bắt buộc chưa đáp ứng hoặc không có owner/response path an toàn.

Tên trạng thái phải khớp governance của tổ chức. Người nhận không nên bị yêu cầu chọn ACCEPT khi thực tế chưa có quyền, coverage hoặc tài liệu tối thiểu.

### 10.3. Handoff không xóa trách nhiệm cũ

Sau khi bàn giao, project/engineering team vẫn có thể chịu trách nhiệm về defect warranty, code remediation hoặc vendor contract theo thỏa thuận. Ghi rõ trách nhiệm còn lại và thời gian hỗ trợ. Chuyển Operations ownership không tự động chuyển mọi business, data, security hoặc risk accountability.

## 11. Quy trình bàn giao theo từng bước

1. **Scope:** xác định service, release, component và trách nhiệm được chuyển.
2. **Inventory:** liệt kê hồ sơ, dashboard, alert, runbook, access và open items.
3. **Prepare:** cập nhật version, owner, source of truth và quyền truy cập.
4. **Read-ahead:** gửi hồ sơ cho người nhận và thu thập câu hỏi.
5. **Walkthrough:** giải thích architecture, SLI/SLO, dependency, incident và recovery.
6. **Practice:** thực hiện shadow/reverse-shadow/tabletop/hands-on phù hợp.
7. **Verify:** kiểm tra access, alert routing, runbook và evidence.
8. **Transfer:** xác nhận ownership, on-call, escalation và open risk.
9. **Plan:** thống nhất improvement backlog, owner, priority và deadline.
10. **Decide:** ACCEPT, ACCEPT WITH CONDITIONS, DEFER hoặc REJECT theo authority.
11. **Record:** lưu handoff acceptance, evidence và decision log.
12. **Follow up:** theo dõi action, review date và hiệu quả sau bàn giao.

```mermaid
flowchart TD
    A[Define handover scope and owners] --> B[Inventory documents, tools, access and open items]
    B --> C[Prepare and share evidence package]
    C --> D[Architecture and operations walkthrough]
    D --> E[Shadow and reverse-shadow exercises]
    E --> F[Verify access, alerts, runbooks and recovery evidence]
    F --> G[Agree ownership and improvement plan]
    G --> H{Receiving team ready?}
    H -->|Yes| I[Accept handover and record conditions]
    H -->|Conditional| J[Approve bounded conditions and track actions]
    H -->|No| K[Defer or reject; resolve blockers]
    I --> L[Track improvements and review]
    J --> L
```

## 12. Bài thực hành: bàn giao service xử lý đơn hàng

Một nhóm dự án vừa phát hành `order-service` cho production. Service nhận request tạo/cập nhật đơn hàng, lưu database, publish event sang notification worker và gọi payment provider. Đội Operations sẽ nhận trực sau khi hoàn tất giai đoạn hỗ trợ tăng cường.

### 12.1. Hồ sơ cần chuẩn bị

- Service profile và ownership matrix.
- Architecture/data-flow diagram và dependency register.
- SLI/SLO cho order create/update, payment completion và latency.
- Dashboard cho API, database, queue, worker và provider.
- Alert catalog có route tới order on-call và payment escalation.
- Runbook cho latency, database saturation, queue backlog và payment unknown state.
- Backup/restore reference, migration watermark và reconciliation report.
- Release/rollback plan và feature flag state.
- Known issue: một số payment callback có thể đến muộn; có reconciliation job.
- Risk/action register với owner và deadline.

### 12.2. Walkthrough

Người bàn giao trình bày:

1. Request đi qua gateway, order service, database, outbox/queue và payment provider.
2. SLI nào phản ánh order accepted và payment completed.
3. Alert nào báo queue oldest age, database pool wait và payment timeout.
4. Khi payment timeout, vì sao không retry mù và cách tra operation ID.
5. Khi worker backlog tăng, cách kiểm tra consumer lag, DLQ và replay boundary.
6. Khi database failover, ai phê duyệt và cách xác minh RPO/data consistency.

### 12.3. Reverse-shadow

Operations tự thực hiện một bài diễn tập staging:

- Tìm alert mẫu và xác định đúng service/cohort.
- Mở dashboard/trace và xác định payment dependency chậm.
- Kiểm tra trạng thái payment operation mà không tạo transaction thật.
- Dùng runbook xác định khi nào cần escalation.
- Ghi incident timeline và thông tin cần gửi cho business/support.
- Xác minh synthetic workflow phục hồi.

Người bàn giao quan sát và ghi những bước cần trợ giúp. Nếu Operations không thể truy cập trace hoặc không biết ai phê duyệt reconciliation, tạo action thay vì đánh dấu hoàn thành.

### 12.4. Quyết định bàn giao

Giả sử dashboard, alert và routine runbook đã đạt; nhưng restore exercise chưa hoàn tất và một data correction procedure chưa được Data Owner phê duyệt. Nhóm không nên đánh dấu ACCEPT vô điều kiện. Có thể DEFER cho tới khi hoàn tất, hoặc xem xét ACCEPT WITH CONDITIONS chỉ khi policy cho phép, risk authority chấp nhận đúng thẩm quyền, scope/guardrail/expiry và owner được ghi rõ. Nếu data integrity/recovery là control bắt buộc, phải giải quyết trước khi bàn giao.

## 13. Mẫu handover package index

```yaml
handover_package:
  service: "[service name]"
  release: "[version/change reference]"
  scope:
    environments: [production]
    regions: ["[region list]"]
    components: ["[components] "]
  owners:
    service_owner: "[role/team]"
    operations_owner: "[role/team]"
    data_owner: "[role/team]"
    platform_owner: "[role/team]"
    security_contact: "[role/team]"
  documents:
    service_profile: "[document reference]"
    architecture: "[document reference]"
    dependency_register: "[document reference]"
    sli_slo: "[document reference]"
    dashboards: "[catalog reference]"
    alerts: "[catalog reference]"
    runbooks: ["[runbook references]"]
    backup_restore: "[document reference]"
    release_rollback: "[document reference]"
    access_model: "[document reference]"
  exercises:
    - name: "[exercise name]"
      result: "[PASS/FAIL/BLOCKED/NOT_TESTED]"
      evidence: "[reference]"
  open_items:
    - id: "[risk/defect/action ID]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
  source_of_truth: "[approved service knowledge location]"
  prepared_by: "[role/identity]"
  verified_at: "[UTC timestamp]"
```

## 14. Mẫu walkthrough và competency record

| Trường | Nội dung |
|---|---|
| Exercise ID | Định danh bài walkthrough |
| Scenario | Alert/operation/recovery được chọn |
| Scope/environment | Service, region, tenant và môi trường |
| Participant | Người thực hiện và người quan sát |
| Preconditions | Access, data/test fixture và approval |
| Expected steps | Các bước trong runbook |
| Actual steps | Những gì người nhận thực hiện |
| Assistance needed | Điểm cần tác giả/specialist trợ giúp |
| Result | PASS/FAIL/BLOCKED/NOT_TESTED |
| Evidence | Dashboard, query, ticket hoặc exercise record |
| Gap/action | Mô tả, owner, due date và retest |
| Reviewer | Người xác nhận năng lực theo role |

## 15. Mẫu improvement plan

| ID | Vấn đề/gap | Ưu tiên | Hành động cụ thể | Owner | Due date | Acceptance criteria/evidence |
|---|---|---|---|---|---|---|
| IMP-01 | [gap] | Critical/High/Medium/Low | [change] | [team/role] | [date] | [measurable evidence] |
| IMP-02 | [gap] | Critical/High/Medium/Low | [change] | [team/role] | [date] | [measurable evidence] |

Mỗi action cần liên kết với risk/incident/ORR criterion nếu có. Action overdue phải có escalation và đánh giá residual risk.

## 16. Mẫu handover acceptance record

```yaml
handover_acceptance:
  handover_id: HO-[identifier]
  service: "[service name]"
  release: "[release/version]"
  scope: "[accepted components/environments/regions]"
  receiving_team: "[operations team]"
  transferring_team: "[project/engineering team]"
  reviewed_at: "[UTC timestamp]"
  evidence:
    package_index: "[package reference]"
    walkthrough_record: "[exercise reference]"
    access_verification: "[access review reference]"
    alert_test: "[alert/on-call test reference]"
    recovery_evidence: "[restore/recovery reference]"
  open_items:
    - id: "[risk/defect/action ID]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      condition: "[workaround/guardrail/expiry]"
  decision:
    status: pending  # accepted | accepted_with_conditions | deferred | rejected
    receiving_owner: "[authorized role/identity]"
    service_owner: "[authorized role/identity]"
    risk_approval: "[approval reference or none]"
    rationale: "[evidence-based decision]"
    conditions: ["[condition if any]"]
```

Đây là mẫu metadata tham khảo. Dùng trạng thái, approval workflow và role theo governance thực tế. Không ghi `accepted` trước khi người có thẩm quyền xác nhận và hồ sơ được lưu.

## 17. Những lỗi thường gặp khi bàn giao

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ gửi link tài liệu | Người nhận không biết tài liệu nào là source of truth hoặc đã lỗi thời | Package index, owner, version và walkthrough |
| Tài liệu nằm trong workspace cá nhân | Mất quyền truy cập khi người bàn giao rời team | Lưu vào kho chính thức và kiểm tra RBAC |
| Chỉ thuyết trình, không thực hành | Không biết người nhận có thể thao tác độc lập không | Reverse-shadow và competency evidence |
| Không bàn giao alert routing | Alert firing nhưng không ai chịu trách nhiệm | Kiểm tra route, schedule và escalation |
| Runbook thiếu quyền/stop condition | Người trực không thể thực hiện hoặc gây side effect | Walkthrough bằng role thực tế và approval path |
| Không ghi open risk/action | Rủi ro bị bỏ lại sau khi project team rời đi | Risk/action register có owner và deadline |
| Chuyển mọi trách nhiệm cùng lúc | Operations nhận cả phần không có quyền kiểm soát | Ownership matrix và boundary rõ |
| Không kiểm tra data/recovery | Không biết cách xử lý mismatch hoặc restore | Data Owner sign-off và recovery evidence |
| Chấp nhận có điều kiện nhưng thiếu expiry | Exception trở thành vĩnh viễn | Guardrail, expiry, review date và authority |
| Kế hoạch cải tiến chỉ có khẩu hiệu | Không đo được tiến độ/hiệu quả | Action cụ thể, acceptance criteria và retest |
| Ép người nhận ký | Trách nhiệm không được chấp nhận thực chất | Cho phép defer/reject và xử lý blocker |

## 18. Checklist ORR cho bàn giao hồ sơ và năng lực

Reviewer cần xác nhận:

1. Scope, version, environment, region và component được bàn giao rõ.
2. Service overview, architecture, dependency map và data-flow có owner/version.
3. Service Owner, Operations Owner, Data Owner, Platform Owner và escalation contact được xác định.
4. SLI/SLO, error budget, RTO/RPO và capacity profile được giải thích.
5. Dashboard, alert catalog, routing và telemetry freshness được kiểm tra.
6. Runbook có precondition, quyền, expected result, stop condition và recovery verification.
7. Backup/restore, migration, reconciliation và transaction unknown được bàn giao.
8. Access, privileged workflow, secrets ownership và audit được xác minh.
9. Release/change/rollback/roll-forward và point of no return được giải thích.
10. Known issues, risk acceptance, exception và open actions có owner/deadline/expiry.
11. Người nhận đã hoàn tất read-ahead, walkthrough và exercise phù hợp.
12. Reverse-shadow chứng minh người nhận thực hiện được thao tác đại diện.
13. Người nhận mở được tài liệu/tooling bằng role thực tế.
14. Improvement plan có priority, owner, due date và acceptance criteria.
15. Handoff decision có scope, evidence, conditions và authority.
16. Mô hình hỗ trợ sau bàn giao và trách nhiệm còn lại của project/vendor được xác nhận.

Các thiếu sót có thể chặn bàn giao gồm: không có Operations Owner/on-call; thiếu quyền truy cập thiết yếu; alert critical không route; runbook không thể thực hiện an toàn; data/recovery responsibility không rõ; risk critical không có authority/guardrail; hoặc người nhận chưa thể thực hiện thao tác tối thiểu theo role. Khi chưa đạt, ghi DEFER/REJECT hoặc acceptance có điều kiện nếu policy cho phép.

## 19. Tiêu chí hoàn thành bài thực hành

Bài thực hành đạt yêu cầu khi người nhận có thể:

- Tìm và giải thích hồ sơ service, architecture, dependency và ownership.
- Đọc SLI/SLO dashboard và xác định deviation cần escalation.
- Triage một alert đại diện bằng runbook và quyền hiện có.
- Mô tả incident command, primary/secondary on-call và vendor escalation.
- Xác định thao tác cần approval, stop condition và recovery verification.
- Giải thích backup/restore, data reconciliation và các transaction còn chưa rõ.
- Nêu known issue, risk/exception và người chịu trách nhiệm.
- Thực hiện reverse-shadow phù hợp với vai trò.
- Thống nhất improvement plan có owner, deadline và evidence.
- Ký nhận đúng scope hoặc ghi rõ lý do defer/reject.

## 20. Tiêu chí hoàn thành

Một lần bàn giao có chất lượng khi reviewer độc lập xác minh được:

- Hồ sơ đầy đủ, đúng version, có owner và truy cập được.
- Ranh giới service, dependency và trách nhiệm không còn mơ hồ.
- Người nhận hiểu SLI/SLO, dashboard, alert và escalation.
- Runbook và recovery procedure đã được walkthrough/thực hành phù hợp.
- Quyền truy cập đáp ứng least privilege và thao tác cần thiết.
- Open risks, defects và exceptions có owner, deadline, guardrail và authority.
- Improvement plan có hành động đo được và cơ chế theo dõi.
- Handoff decision được ghi nhận với scope và evidence rõ.
- Hỗ trợ sau bàn giao và phần trách nhiệm còn lại được thống nhất.

Bàn giao hồ sơ và năng lực là bước xác nhận rằng tổ chức có thể tiếp tục vận hành dịch vụ sau khi nhóm triển khai rút khỏi vai trò hỗ trợ thường xuyên. Khi tài liệu có source of truth, người nhận thực hành được thao tác, quyền và ownership rõ ràng, rủi ro còn mở được quản lý và kế hoạch cải tiến có thể kiểm chứng, dịch vụ mới có cơ sở để chuyển sang vận hành production một cách an toàn.
