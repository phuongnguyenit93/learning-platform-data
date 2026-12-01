# Chọn phạm vi, môi trường và giới hạn ảnh hưởng được phép

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển mục tiêu diễn tập thành một phạm vi kỹ thuật và nghiệp vụ có thể kiểm soát.
- Chọn môi trường phù hợp với loại bài tập, mức độ thực tế cần mô phỏng và hậu quả nếu thao tác sai.
- Xác định service, dependency, region, tenant/cohort, traffic, data set, thời lượng và người dùng có thể chịu ảnh hưởng.
- Đặt giới hạn blast radius định lượng, có owner, cách quan sát và ngưỡng dừng.
- Phân biệt tabletop, simulation, game day, fault injection và production exercise; xác định loại nào cần phê duyệt riêng.
- Xây dựng allowlist/denylist, test data, isolation, access control và guardrails trước khi bắt đầu.
- Chuẩn bị stop authority, kill switch, rollback/fallback và xác nhận phục hồi.
- Viết scope plan, authorization record, checklist và evidence để diễn tập incident management an toàn trong **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao phải chốt phạm vi trước khi diễn tập?

Một bài diễn tập sự cố có thể bắt đầu bằng một câu đơn giản: “Giả lập payment provider chậm để xem đội phản ứng thế nào.” Nhưng nếu không chốt phạm vi, thao tác mô phỏng có thể ảnh hưởng nhầm production, tạo retry storm, làm queue backlog, phát sinh giao dịch trùng hoặc gửi thông báo thật tới khách hàng.

Phạm vi diễn tập phải trả lời được:
- Đội đang kiểm tra năng lực hoặc giả thuyết nào?
- Hệ thống, môi trường và nhóm dữ liệu nào được phép tham gia?
- Thành phần nào nằm ngoài phạm vi và phải được bảo vệ?
- Mức tác động tối đa được phép là bao nhiêu?
- Ai có quyền bắt đầu, thay đổi phạm vi và dừng bài tập?
- Nếu có dấu hiệu ảnh hưởng thật, làm sao dừng và chuyển sang incident response?
- Bằng chứng nào xác nhận môi trường đã trở lại trạng thái bình thường?

Trong **DEVOPS_INCIDENT_MANAGEMENT**, diễn tập nhằm cải thiện phát hiện, phân cấp severity, Incident Command, truyền thông, điều tra, mitigation, recovery và postmortem. Một bài tập chỉ thành công khi mục tiêu học tập đạt được trong giới hạn được phê duyệt. Tạo sự cố thật ngoài dự kiến không phải là bằng chứng của một bài diễn tập tốt.

> **Nguyên tắc:** Chọn phạm vi nhỏ nhất đủ kiểm tra giả thuyết; xác định trước môi trường, đối tượng chịu ảnh hưởng, giới hạn định lượng, quyền dừng và phương án quay về trạng thái an toàn.

### 1.1. Scope không chỉ là tên service

“Checkout API” chưa đủ để xác định phạm vi. Cần làm rõ:
- Environment: dev, test, staging, pre-production hay production.
- Service/component: API, worker, database, queue, provider adapter.
- Region/zone/cluster/namespace.
- Route, endpoint, job class hoặc dependency.
- Version/configuration/feature flag.
- Tenant, account cohort, synthetic user hoặc traffic percentage.
- Data set, partition và thời gian dữ liệu.
- Duration, start/end window và rollback window.
- Downstream systems và side effects.

Scope càng rộng thì blast radius tiềm tàng càng lớn. Không mặc định một thay đổi ở một component chỉ ảnh hưởng component đó; dependency graph và shared infrastructure có thể mở rộng tác động.

### 1.2. Phạm vi kỹ thuật và phạm vi học tập

Phạm vi kỹ thuật xác định nơi bài tập diễn ra. Phạm vi học tập xác định vai trò và năng lực được quan sát.

Ví dụ:
- Mục tiêu học tập: IC phải chỉ định Communications Lead và đặt nhịp cập nhật.
- Phạm vi kỹ thuật: tabletop, không kết nối hệ thống.
- Người tham gia: on-call, IC, scribe và stakeholder observer.
- Giới hạn tác động: không có thay đổi service hoặc thông báo bên ngoài.

Nếu mục tiêu chỉ là kiểm tra truyền thông, không cần inject lỗi vào service. Nếu mục tiêu là xác minh worker concurrency cap, cần môi trường có worker và telemetry tương đương nhưng tách biệt khỏi workload thật.

### 1.3. Phân biệt diễn tập với thử nghiệm thay đổi production

Diễn tập có thể bao gồm:
- Tabletop: thảo luận theo tình huống, không thay đổi hệ thống.
- Simulation: hệ thống giả lập hoặc dữ liệu mô phỏng.
- Game day: nhóm thực hiện quy trình trong môi trường kiểm soát.
- Fault injection/chaos exercise: chủ động tạo điều kiện lỗi có giới hạn.
- Production exercise: bài tập trên production, có phê duyệt và bảo vệ bổ sung.

Tên gọi không quyết định mức rủi ro. Một script “game day” có thể thực hiện thay đổi thật; một “simulation” có thể gửi message vào queue production nếu cấu hình sai. Phải đánh giá hành vi thực tế, quyền và side effect.

## 2. Chọn loại môi trường phù hợp

### 2.1. Thang môi trường

| Môi trường | Mục đích phù hợp | Giới hạn điển hình |
| --- | --- | --- |
| Local/dev | Kiểm tra logic, parser, script, state machine | Dữ liệu tổng hợp; không có production credential |
| Test/QA | Kiểm tra integration và luồng nghiệp vụ | Dataset/tenant thử nghiệm, dependency sandbox |
| Staging | Diễn tập gần production về topology/config | Cô lập traffic, data và credentials; xác minh dependency |
| Pre-production | Kiểm tra quy trình release/rollback và capacity gần thực tế | Cần quản lý tải, dữ liệu và kết nối ngoài |
| Production read-only | Kiểm tra alert, dashboard, access, communication workflow | Không inject lỗi hoặc mutate state |
| Production controlled | Chỉ khi có phê duyệt riêng và guardrails đã chứng minh | Blast radius nhỏ, stop authority trực, rollback/fallback sẵn sàng |

Không phải tổ chức nào cũng có đủ các môi trường trên. Ghi chính xác environment đang dùng và giới hạn của nó.

### 2.2. Chọn môi trường theo câu hỏi cần kiểm chứng

| Câu hỏi diễn tập | Môi trường thường phù hợp |
| --- | --- |
| Người trực có hiểu alert và mở incident đúng không? | Tabletop hoặc simulation |
| Runbook có thu thập metric đúng không? | Staging; production read-only nếu được phép |
| Handoff giữa IC và Communications Lead có rõ không? | Tabletop/game day |
| Worker có áp dụng config mới và verify được không? | Staging với topology tương đương |
| Retry/backoff có gây amplification không? | Test/staging với dependency sandbox |
| Recovery có giữ data correctness không? | Integration/staging với synthetic data |
| Production failover procedure có đủ evidence? | Shadow/production read-only trước; controlled exercise chỉ sau approval chuyên biệt |

Chọn môi trường ít rủi ro nhất vẫn trả lời được câu hỏi. Nếu staging không mô phỏng được một dependency, có thể mock dependency hoặc chỉ kiểm tra phần quan sát; không tự kết nối sandbox vào production data để “thực tế hơn”.

### 2.3. Kiểm tra mức tương đồng của môi trường

Trước khi chọn staging/pre-production, so sánh:
- Topology và dependency graph.
- Version và configuration.
- Traffic profile và load pattern.
- Quota/rate limits.
- Data shape và retention.
- IAM/permissions.
- Monitoring, alert routing và log pipeline.
- Network policy, DNS, certificates.
- Feature flags và rollout controller.

Ghi những khác biệt ảnh hưởng kết quả. Một staging nhỏ hơn production có thể kiểm tra logic nhưng không chứng minh capacity hoặc failover time ở production.

### 2.4. Tránh nhầm môi trường

Dùng nhiều lớp xác nhận:
- Context/account/project/cluster hiển thị rõ.
- Namespace hoặc tenant nằm trong allowlist.
- Credential riêng cho exercise.
- Banner hoặc label “EXERCISE” ở dashboard/incident channel.
- Preflight query read-only xác nhận target.
- Người thứ hai kiểm tra trước thao tác có side effect.

Không chỉ dựa vào tên tab hoặc biến shell. Nếu không xác minh được environment, trạng thái là BLOCKED; không bắt đầu.

## 3. Phân rã phạm vi theo nhiều chiều

### 3.1. Ma trận scope

| Chiều | Câu hỏi | Ví dụ giới hạn |
| --- | --- | --- |
| Service | Service nào tham gia? | checkout-api và worker sandbox |
| Dependency | Dependency nào được mô phỏng? | provider simulator |
| Environment | Nơi chạy là gì? | staging |
| Region/zone | Khu vực nào? | region-a-staging |
| Traffic | Bao nhiêu traffic? | synthetic traffic, tối đa 1% trong staging |
| Cohort | Ai được đưa vào? | synthetic tenant exercise-01 |
| Data | Dataset/partition nào? | seed dataset riêng |
| Duration | Kéo dài bao lâu? | 10 phút, gồm 5 phút observation |
| Action | Được phép làm gì? | delay response ở simulator |
| Exclusion | Cái gì không được chạm? | production provider, real payment ledger |
| Side effects | Có thể tạo ra điều gì? | synthetic timeout và retry events |
| Recovery | Làm sao kết thúc? | tắt fault, drain test queue, verify baseline |

Các con số ví dụ chỉ minh họa. Mỗi bài tập cần lấy giới hạn từ capacity, SLO, data contract và policy của service.

### 3.2. Allowlist và denylist

**Allowlist** xác định đối tượng được phép:
- Environment/cluster/namespace.
- Service/route/worker pool.
- Synthetic tenant/account.
- Test dataset/partition.
- Dependency simulator.
- Command/API action được duyệt.

**Denylist** xác định đối tượng tuyệt đối không được tác động:
- Production payment provider hoặc real financial side effect.
- Customer data/PII ngoài dataset đã phê duyệt.
- Shared identity, IAM hoặc secrets.
- Production database/queue không thuộc scope.
- Security controls, audit logging và monitoring.
- Backup/restore system nếu không phải mục tiêu được phê duyệt.
- External customer notification channels.

Denylist phải được kiểm tra bằng policy hoặc validation trước action, không chỉ ghi trong tài liệu.

### 3.3. Shared dependency và blast radius gián tiếp

Một service staging có thể vẫn dùng chung:
- DNS, identity provider hoặc secrets service.
- Message broker/cluster.
- Database instance.
- Observability backend.
- CI/CD runner.
- Rate-limited third-party sandbox.
- Network gateway hoặc NAT.

Shared dependency làm phạm vi tác động rộng hơn tên service. Trước khi inject fault, xác định ai khác đang dùng resource và liệu bài tập có ảnh hưởng họ không. Nếu không thể cô lập, chọn simulation hoặc tabletop.

### 3.4. Định nghĩa excluded scope

Ghi rõ các phần không tham gia:
- Service/region/tenant ngoài mục tiêu.
- Data và account thật.
- Side effects tài chính.
- Notification bên ngoài.
- Automation khác có thể bị trigger.
- Production on-call paging nếu bài tập không nhằm test paging thật.

Nếu một hệ thống có thể bị ảnh hưởng gián tiếp, phải có cách quan sát và stop. “Không nằm trong scope” không có nghĩa “không thể bị ảnh hưởng”.

## 4. Đặt giới hạn blast radius được phép

### 4.1. Blast radius là gì?

Blast radius là phạm vi tối đa mà một thao tác hoặc lỗi trong bài tập có thể tác động. Nó có thể được đo bằng:
- Số service/instance/worker.
- Tỷ lệ traffic hoặc request.
- Số tenant/account/cohort.
- Số operation/job/message.
- Data partition hoặc volume.
- Region/zone.
- Thời lượng.
- Capacity headroom hoặc latency/error budget.
- Financial/security side effects.

Giới hạn cần đo được và gắn với một tín hiệu giám sát. “Ảnh hưởng nhỏ” không phải giới hạn đủ rõ.

### 4.2. Viết impact budget

Một impact budget có thể bao gồm:
- **Scope budget:** tối đa một service, một region, một synthetic cohort.
- **Traffic budget:** tỷ lệ request tối đa được đưa qua fault path.
- **Volume budget:** số message/job/operation tối đa.
- **Duration budget:** thời lượng tối đa trước auto-stop.
- **Capacity budget:** mức CPU, memory, connection hoặc queue headroom tối thiểu phải giữ.
- **Error budget:** ngưỡng error/latency để dừng.
- **Data budget:** chỉ dữ liệu giả lập, không có real financial side effect.
- **Communication budget:** chỉ kênh có nhãn exercise; không gửi thông báo thật ra ngoài.

Mỗi budget có owner, source of truth, sampling interval và stop action.

### 4.3. Ví dụ impact budget cho staging

Giả sử bài tập delay provider response trong staging:
- Một service: payment-adapter-staging.
- Một region: region-a-staging.
- Chỉ synthetic tenant: exercise-01.
- Tối đa 1% synthetic requests đi qua fault injector.
- Tối đa 100 operations.
- Fault duration tối đa 5 phút.
- DB/queue headroom phải trên 30%.
- Không gọi real provider và không tạo capture/refund thật.
- Auto-stop nếu error rate vượt 10% hoặc queue age vượt 60 giây.
- Người điều khiển có kill switch và người quan sát độc lập.

Các ngưỡng trên là giả định đào tạo. Không dùng làm cấu hình production hoặc policy mặc định.

### 4.4. Giới hạn theo cả thời gian và volume

Một bài tập có thể không vượt số lượng operation nhưng vẫn kéo dài quá lâu. Ngược lại, một fault chỉ tồn tại một phút nhưng có thể ảnh hưởng lượng traffic rất lớn.

Đặt cả:
- Max duration.
- Max affected requests/operations.
- Max concurrency.
- Max traffic percentage.
- Max backlog/queue age.
- Max retry count.
- Max resource utilization.
- Max scope expansion.

Nếu bất kỳ budget nào chạm giới hạn, controller phải dừng hoặc giảm cường độ theo kế hoạch.

### 4.5. Đặt guardrail dựa trên tín hiệu độc lập

Không dùng chính tín hiệu bị làm hỏng làm cơ chế duy nhất để quyết định stop. Nếu bài tập mô phỏng metrics outage, cần external observer hoặc control-plane heartbeat độc lập.

Ví dụ:
- Fault injector có watchdog riêng.
- Control plane theo dõi thời gian và target.
- Synthetic canary ngoài fault scope.
- Queue guardrail từ broker control plane.
- Người điều khiển có thể ngắt độc lập.

Guardrail phải được thử trước trong staging.

## 5. Phê duyệt và quyền hạn

### 5.1. Phân loại quyền phê duyệt

| Loại bài tập | Phê duyệt tối thiểu cần xác định |
| --- | --- |
| Tabletop không có system action | Exercise owner và người điều phối |
| Local/dev/test | Service/test environment owner |
| Staging có fault injection | Service owner, platform/operations owner |
| Pre-production có tải hoặc dependency | Service owner, platform, security/data owner khi liên quan |
| Production read-only | Service owner và production operations theo policy |
| Production mutation/fault | Quy trình change/incident/exercise approval riêng, risk owner và stop authority |

Đây là khung tham khảo. Quyền thực tế phải theo policy và delegation của tổ chức.

### 5.2. Những người phải được chỉ định

- **Exercise Sponsor:** chịu trách nhiệm mục tiêu và nguồn lực.
- **Exercise Controller:** phát inject, điều khiển nhịp và theo dõi giới hạn.
- **Technical Executor:** thực hiện thao tác đã được duyệt.
- **Safety Officer/Stop Authority:** có quyền dừng độc lập.
- **Incident Commander (trainee):** thực hành điều phối sự cố giả lập.
- **Observers/Evaluators:** ghi hành vi, thời gian và bằng chứng.
- **Service/Platform Owner:** xác nhận phạm vi và recovery.
- **Security/Data/Business owner:** tham gia nếu có liên quan.

Trong bài tập có side effect, controller không nên đồng thời là người duy nhất xác nhận an toàn. Cần một observer/stop authority độc lập.

### 5.3. Authorization record

Ghi:
- Mục tiêu và loại bài tập.
- Ngày/giờ, timezone, duration.
- Environment, target và excluded scope.
- Allowlist/denylist.
- Impact budget và stop thresholds.
- Action được phép và action bị cấm.
- Người phê duyệt, controller, executor, stop authority.
- Rollback/fallback và owner.
- Notification audience.
- Điều kiện bắt đầu và điều kiện đóng.

Không bắt đầu nếu thiếu phê duyệt bắt buộc hoặc không có người có quyền dừng.

## 6. Safety gates trước khi bắt đầu

### 6.1. Gate về môi trường và target

- Environment được xác minh bằng context/account/project.
- Target nằm trong allowlist.
- Excluded scope được policy chặn.
- Credentials đúng môi trường và least privilege.
- Không có production endpoint hoặc real provider trong test path.
- Synthetic data/tenant được nhận diện rõ.
- Các automation/alert ngoài dự kiến đã được xem xét.

### 6.2. Gate về hệ thống và dữ liệu

- Baseline health đã được ghi.
- Capacity headroom đủ cho bài tập.
- Backup/recovery path được xác minh nếu dữ liệu có thể thay đổi.
- Không có migration/maintenance đồng thời ảnh hưởng kết quả.
- Không có incident thật đang hoạt động trong cùng scope.
- Queue/replay/worker state đã hiểu.
- Data retention và cleanup đã có owner.

Nếu có incident thật trong cùng scope, exercise controller dừng bài tập và chuyển ưu tiên cho incident response.

### 6.3. Gate về giám sát và dừng

- Dashboard và alert phục vụ exercise đã sẵn sàng.
- Guardrail có nguồn độc lập với fault path.
- Kill switch đã test.
- Auto-expiry hoặc time limit đã cấu hình.
- Stop authority có mặt và liên lạc được.
- Rollback/fallback có owner và thời gian dự kiến.
- Kênh thông báo exercise được đánh dấu rõ.

### 6.4. Gate về con người và truyền thông

- Người tham gia biết đây là exercise, trừ khi blind exercise đã được phê duyệt.
- Người trực không tham gia vẫn có cách phân biệt exercise với incident thật.
- Stakeholder biết phạm vi và kênh escalation.
- Customer support không phát thông báo thật do inject giả.
- Có từ khóa/kênh “EXERCISE” và câu lệnh kết thúc.
- Có quy tắc dừng nếu xuất hiện tín hiệu incident thật.

Blind exercise chỉ được thực hiện khi audience, risk và escalation đã được phê duyệt; không dùng sự bất ngờ để tạo rủi ro cho khách hàng hoặc nhóm không được chuẩn bị.

## 7. Stop conditions và quyền dừng

### 7.1. Stop ngay khi

- Target hoặc environment không khớp allowlist.
- Có dấu hiệu chạm production/excluded scope.
- Real customer data hoặc financial side effect xuất hiện.
- Error/latency/queue/capacity vượt impact budget.
- Kill switch hoặc observer mất khả năng hoạt động.
- Telemetry không còn đủ để quan sát blast radius.
- Có incident thật hoặc security event trong scope.
- Automation chạy lặp, vượt concurrency hoặc không idempotent.
- Rollback/fallback không sẵn sàng.
- Stop authority yêu cầu dừng.

Không chờ hết cửa sổ thống kê nếu đã chạm hard safety limit.

### 7.2. Ai có quyền dừng?

Bất kỳ người tham gia nào cũng có thể phát tín hiệu STOP nếu phát hiện rủi ro. Safety Officer/Stop Authority có quyền dừng cuối cùng, không cần chờ Exercise Sponsor đồng ý. Controller phải thực hiện stop action và thông báo cho các owner.

Quyền dừng phải được nói rõ trong briefing và được kiểm thử bằng một lần diễn tập stop giả lập.

### 7.3. Quy trình stop

1. Phát thông điệp STOP/ABORT với incident/exercise ID.
2. Dừng fault injector hoặc automation.
3. Chặn các lần trigger mới và retry.
4. Giữ lại evidence cần điều tra.
5. Thực hiện rollback/fallback theo kế hoạch.
6. Xác minh target và shared dependencies.
7. Kiểm tra side effects/data/queue.
8. Thông báo các nhóm liên quan.
9. Chỉ restart khi có phê duyệt mới và nguyên nhân stop đã được xử lý.

### 7.4. Stop không đồng nghĩa đã phục hồi

Sau khi tắt fault, hệ thống có thể vẫn có backlog, config drift, in-flight request hoặc delayed side effect. Cần check:
- Fault injector thực sự disabled.
- Không còn active rule/trigger.
- Traffic và config trở về baseline.
- Queue/DLQ được xử lý đúng.
- Data/operation outcomes được đối soát.
- Alert và dashboard bình thường.
- Residual có owner và deadline.

```mermaid
flowchart TD
    A[Define learning objective] --> B[Select exercise type and environment]
    B --> C[Map in-scope and excluded targets]
    C --> D[Set measurable impact budgets]
    D --> E[Assign controller, executor and stop authority]
    E --> F[Validate preflight, monitoring and kill switch]
    F --> G{Approval and all safety gates pass?}
    G -- No --> H[BLOCKED: do not start]
    G -- Yes --> I[Authorize and run bounded exercise]
    I --> J{Budget or safety trigger breached?}
    J -- Yes --> K[STOP, disable fault and invoke recovery]
    J -- No --> L[Complete planned observation]
    L --> K
    K --> M[Verify baseline, data, queue and residuals]
    M --> N[Sign off and capture lessons]
```

## 8. Phân biệt exercise signal với incident thật

### 8.1. Nhãn và metadata

Dùng:
- Exercise ID duy nhất.
- Tag/label EXERCISE trên event/log/metric nếu công cụ hỗ trợ.
- Synthetic tenant/traffic marker.
- Incident channel riêng có nhãn.
- Dashboard panel tách exercise traffic.
- Message template ghi rõ “EXERCISE – NO CUSTOMER IMPACT EXPECTED”.

Không thêm nhãn vào metric label có cardinality cao hoặc làm hỏng SLI production. Thiết kế tag theo observability standards.

### 8.2. Không làm nhiễu on-call ngoài mục tiêu

Nếu bài tập không kiểm tra paging:
- Route exercise alert vào channel/sink riêng.
- Không gọi pager production.
- Đặt rõ người nhận inject.
- Đảm bảo alert suppression không che incident thật.
- Có cách phân biệt exercise và real event.

Nếu mục tiêu là kiểm tra paging thật, phải có phê duyệt, lịch, audience và stop protocol riêng.

### 8.3. Exercise biến thành incident thật

Nếu phát hiện tác động ngoài scope:
- Dừng exercise.
- Thông báo “EXERCISE ABORTED – REAL INCIDENT SUSPECTED”.
- Chuyển quyền điều phối theo incident procedure.
- Giữ nguyên evidence và timeline.
- Không tiếp tục inject hoặc cố “hoàn thành bài tập”.
- Incident Commander thật xác nhận scope, severity và response.

## 9. Case study giả định: diễn tập provider latency trong staging

> **Tên service, scope, số liệu và ngưỡng trong case là giả định đào tạo.** Chúng không phải production policy.

### 9.1. Mục tiêu

Kiểm tra đội có thể:
- Phát hiện provider latency tăng.
- Mở incident và chỉ định IC.
- Đọc đúng retry/timeout/circuit-breaker signals.
- Giới hạn retry amplification.
- Thực hiện mitigation đã duyệt.
- Xác nhận service state và payment outcome.

Mục tiêu không phải kiểm tra production provider hoặc tạo giao dịch tài chính thật.

### 9.2. Scope được duyệt

| Thuộc tính | Phạm vi |
| --- | --- |
| Environment | staging |
| Service | payment-adapter-staging |
| Region | region-a-staging |
| Dependency | provider simulator |
| Cohort | synthetic tenant exercise-01 |
| Traffic | tối đa 1% synthetic traffic |
| Volume | tối đa 100 operations |
| Fault | response delay 2 giây trên simulator |
| Duration | tối đa 5 phút |
| Excluded | production, real provider, real ledger, customer PII |
| Stop authority | Safety Officer |
| Controller | Exercise Controller |
| Executor | Payments Operations |

### 9.3. Impact budget

- Max 100 synthetic operations.
- Max duration 5 phút.
- Max queue age 60 giây.
- DB pool headroom tối thiểu 30%.
- Không có real provider request.
- Không có real capture/refund.
- Không có traffic ngoài synthetic tenant.
- Kill switch phải tắt fault trong 10 giây hoặc ít hơn theo test đã xác minh.
- Stop ngay khi có target mismatch hoặc side effect ngoài dự kiến.

### 9.4. Preflight

1. Xác minh kube context và namespace staging.
2. Xác nhận endpoint provider trỏ tới simulator.
3. Xác minh synthetic tenant marker.
4. Kiểm tra queue chỉ chứa exercise messages.
5. Ghi baseline latency/error/queue/DB pool.
6. Kiểm tra dashboard và external watchdog.
7. Test kill switch.
8. Xác nhận stop authority và executor sẵn sàng.
9. Nhắc người tham gia kênh EXERCISE.
10. Controller xác nhận start authorization.

Nếu bất kỳ bước nào không đạt, kết quả BLOCKED và không inject fault.

### 9.5. Thực hiện và quan sát

Controller bật delay trên simulator cho synthetic cohort. Người tham gia quan sát:
- Provider latency p95/p99.
- Timeout/retry rate.
- Circuit breaker state.
- Queue age và worker concurrency.
- Checkout/payment journey synthetic.
- Operation final state.

Người tham gia phải phân biệt provider response delay với payment final state. Timeout không chứng minh operation thất bại; synthetic operation vẫn phải đối soát theo simulator ledger.

### 9.6. Stop và phục hồi

Khi đạt 5 phút hoặc chạm budget:
1. Tắt fault rule.
2. Xác minh simulator latency trở về baseline.
3. Dừng tạo synthetic traffic.
4. Drain queue theo runbook staging.
5. Đối chiếu 100 operations hoặc subset đã tạo.
6. Xác minh không có real provider call.
7. Kiểm tra DB pool, retry và DLQ.
8. Lưu evidence và controller sign-off.

Nếu có real provider call hoặc target mismatch, abort và xử lý theo incident procedure.

### 9.7. Kết quả giả định

- 100 synthetic operations được tạo.
- 12 timeout response trong fault window.
- 12 outcomes đều có final state trong simulator ledger.
- Không có real provider call.
- Queue age cao nhất 42 giây, dưới budget 60 giây.
- DB pool headroom thấp nhất 46%, trên mức tối thiểu 30%.
- Fault injector tắt sau 4 phút 30 giây.
- Baseline latency trở lại sau 2 phút observation.
- Không có DLQ growth hoặc residual.

Tỷ lệ timeout response trong tập synthetic operations:

```text
12 / 100 * 100 = 12%
```

Kết luận chỉ áp dụng cho staging scope và simulator contract. Không suy ra production provider sẽ có cùng hành vi hoặc production capacity đủ.

## 10. Mẫu scope plan và authorization

### 10.1. Mẫu văn bản

```text
EXERCISE ID / TITLE:
LEARNING OBJECTIVES:
EXERCISE TYPE:
DATE / START / END / TIMEZONE:

ENVIRONMENT:
- Account / project / cluster:
- Namespace / service:
- Region / zone:
- Dependency:
- Version / configuration:

IN-SCOPE:
- Traffic / cohort / tenant:
- Data set / partition:
- Permitted actions:
- Max volume:
- Max duration:

EXCLUDED:
- Production targets:
- Real customer data:
- Financial side effects:
- External notifications:
- Shared dependencies:

IMPACT BUDGET:
- Max traffic / operations:
- Max duration:
- Max resource utilization:
- Max queue age / retry:
- Error/latency stop threshold:
- Other hard safety limits:

SAFETY:
- Preflight checks:
- Independent monitoring:
- Kill switch:
- Rollback / fallback:
- Stop conditions:

AUTHORIZATION:
- Sponsor:
- Controller:
- Executor:
- Safety Officer / Stop Authority:
- Service / platform owner:
- Security / data / business approver:

COMMUNICATION:
- Exercise channel:
- Audience:
- Real-incident escalation:
- Stop message:

RECOVERY / EXIT:
- Expected baseline:
- Data/queue reconciliation:
- Evidence:
- Residual owner:
- Sign-off:
```

### 10.2. Mẫu YAML

Mẫu sau phục vụ đào tạo, không phải cấu hình tự chạy:

```yaml
exercise:
  id: "DRILL-PAY-001"
  title: "Provider latency in staging"
  type: "controlled_game_day"
  learning_objectives:
    - "incident_command"
    - "dependency_diagnosis"
    - "mitigation_verification"
  environment:
    name: "staging"
    cluster: "staging-region-a"
    namespace: "payments"
    service: "payment-adapter-staging"
    region: "region-a-staging"
    dependency: "provider-simulator"
  scope:
    cohort: "synthetic-tenant-exercise-01"
    traffic_limit_percent: 1
    max_operations: 100
    max_duration_minutes: 5
    permitted_actions:
      - "delay simulator responses"
    excluded:
      - "production"
      - "real-provider"
      - "customer-pii"
      - "real-capture-or-refund"
  impact_budget:
    max_queue_age_seconds: 60
    min_db_pool_headroom_percent: 30
    max_real_provider_calls: 0
  safety:
    preflight_required: true
    independent_watchdog: true
    kill_switch_required: true
    max_kill_switch_seconds: 10
    stop_on_target_mismatch: true
    stop_on_real_side_effect: true
  roles:
    sponsor: "named-role"
    controller: "named-person"
    executor: "payments-operations"
    stop_authority: "safety-officer"
  recovery:
    disable_fault_rule: true
    reconcile_synthetic_operations: true
    verify_queue_and_dlq: true
    verify_baseline_before_signoff: true
```

### 10.3. Mẫu preflight checklist

```text
[ ] Mục tiêu học tập và loại exercise được xác định.
[ ] Environment/context/account/cluster đã xác minh độc lập.
[ ] Target nằm trong allowlist; excluded scope được chặn.
[ ] Dependency và shared-resource map đã review.
[ ] Synthetic tenant/data được nhận diện; không có real side effect.
[ ] Traffic, volume, duration và capacity budget được ghi.
[ ] Baseline và monitoring có sẵn.
[ ] Independent watchdog và kill switch đã test.
[ ] Rollback/fallback có owner.
[ ] Controller, executor và stop authority có mặt.
[ ] Phê duyệt bắt buộc đã được ghi nhận.
[ ] Exercise channel và real-incident escalation đã thông báo.
[ ] Không có incident thật đang hoạt động trong scope.
[ ] Start authorization được controller xác nhận.
```

### 10.4. Mẫu stop message

```text
EXERCISE ABORTED — <exercise-id>

Reason: <trigger / scope breach / safety concern>
Time: <timestamp and timezone>
Action: Fault injection and new triggers stopped.
Current state: <known state / unknown state>
Recovery owner: <name/role>
Real incident suspected: YES / NO
Next step: <rollback, verify, escalate>
Do not restart until a new authorization is recorded.
```

## 11. Phân tích giới hạn và đo kết quả

### 11.1. Đo tác động thực tế của bài tập

Ghi:
- Số request/operation trong scope.
- Số request bị fault.
- Tỷ lệ traffic thực tế so với budget.
- Max/average duration.
- Capacity headroom thấp nhất.
- Queue age/retry/DLQ.
- Shared dependency impact.
- Số target ngoài scope (phải là zero).
- Side effect/data mismatch (phải là zero nếu bài tập không cho phép).
- Thời gian từ stop command tới fault disabled.
- Thời gian từ fault disabled tới baseline restored.

Không chỉ ghi “exercise completed”. Cần chứng minh impact budget không bị vượt.

### 11.2. Đánh giá độ chính xác của scope

Sau bài tập, kiểm tra:
- Target đúng allowlist?
- Có shared dependency nào bị tác động?
- Có traffic ngoài cohort?
- Có alert/page tới người không nằm trong audience?
- Có log/metric/data leakage?
- Có automation khác bị kích hoạt?
- Kill switch có dừng toàn bộ trigger?
- Rollback có để lại config drift?

Một bài tập không tạo lỗi ngoài ý muốn vẫn có thể phát hiện scope control yếu.

### 11.3. Ghi nhận sai lệch và quyết định

Nếu thực tế khác plan:
- Ghi planned vs observed scope.
- Ghi budget đã dùng và peak.
- Xác định nguyên nhân sai lệch.
- Đánh giá tác động và confidence.
- Giao owner/priority/deadline.
- Cập nhật allowlist, denylist, guardrail hoặc environment choice.
- Không tăng scope ở lần sau cho tới khi remediation được xác minh.

## 12. Những anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| “Chạy ở staging nên an toàn” | Staging có thể dùng chung dependency/data | Review dependency graph và credentials |
| Chỉ ghi tên service | Không giới hạn region/tenant/traffic | Ghi scope đa chiều |
| Không có denylist | Có thể chạm production hoặc real data | Policy chặn target ngoài allowlist |
| Chỉ giới hạn duration | Volume/traffic có thể quá lớn trong thời gian ngắn | Budget theo cả volume, rate và duration |
| Dùng cùng credential production | Sai target có thể gây side effect thật | Credential riêng và least privilege |
| Dựa vào dashboard bị fault | Không thể quan sát để stop | Independent watchdog |
| Không có stop authority | Chậm dừng khi rủi ro xuất hiện | Chỉ định người có quyền dừng độc lập |
| Không kiểm tra side effects | Timeout/retry có thể tạo giao dịch trùng | Synthetic data và reconciliation |
| Tắt alert để tránh noise | Có thể che incident thật | Tách exercise routing, giữ real monitoring |
| Dừng injector rồi kết luận xong | Backlog/config/data có thể còn residual | Recovery verification |
| Blind exercise không thông báo governance | Người ngoài scope có thể phản ứng sai | Phê duyệt audience và escalation |
| Không ghi excluded scope | Người thực hiện không biết ranh giới | Allowlist + denylist + preflight |

## 13. Handoff, recovery và đóng exercise

### 13.1. Điều kiện exit

Chỉ đóng exercise khi:
- Fault injector/rule đã disabled.
- Không còn trigger/retry mới.
- Target và shared dependencies ổn định.
- Traffic/config/worker state trở về baseline hoặc deviation có owner.
- Queue, DLQ và in-flight operations được xử lý.
- Data/financial side effects được xác minh.
- Monitoring/alert routing hoạt động bình thường.
- Residual có owner, deadline và re-escalation.
- Controller và service owner ký xác nhận.

Nếu một điều kiện chưa đạt, ghi exercise kết thúc nhưng recovery follow-up còn mở; không đánh dấu hệ thống sạch.

### 13.2. Handoff

Bàn giao gồm:
- Exercise ID và scope đã thực tế chạy.
- Environment, target, excluded scope.
- Planned/observed impact budget.
- Actions, timestamps và T_effective.
- Stop/rollback nếu có.
- Queue/data/side effect reconciliation.
- Monitoring/baseline verification.
- Residual, owner và deadline.
- Evidence links.
- Bài học và change request.

### 13.3. Retrospective không đổ lỗi

Hỏi:
- Scope có đủ rõ để người thực hiện không nhầm target?
- Môi trường có đại diện cho câu hỏi cần kiểm chứng?
- Có shared dependency bị bỏ sót?
- Impact budget có đủ đo được và có guardrail độc lập?
- Ai có quyền dừng và họ có thể thực hiện nhanh?
- Có người ngoài audience bị ảnh hưởng?
- Recovery/cleanup có để lại residual?
- Runbook, dashboard và authorization record cần sửa gì?

Tập trung vào thiết kế, guardrails, quyền hạn và khả năng quan sát. Không đổ lỗi cho người dừng bài tập hoặc người báo tín hiệu STOP.

## 14. Checklist chọn scope và environment

- [ ] Learning objective được viết thành câu hỏi kiểm chứng.
- [ ] Exercise type được phân loại theo hành vi thực tế.
- [ ] Môi trường ít rủi ro nhất vẫn đáp ứng mục tiêu.
- [ ] Environment/account/cluster được xác minh độc lập.
- [ ] Scope gồm service, dependency, region, route, cohort, data và duration.
- [ ] Allowlist và denylist có thể kiểm tra trước action.
- [ ] Shared dependencies và blast radius gián tiếp đã được review.
- [ ] Impact budget có scope, traffic, volume, duration, capacity và data.
- [ ] Mỗi budget có signal, owner và stop action.
- [ ] Preflight kiểm tra baseline, telemetry và incident thật.
- [ ] Authorization và risk owner được ghi.
- [ ] Controller, executor, observer và stop authority được chỉ định.
- [ ] Kill switch/auto-expiry/fallback đã được thử.
- [ ] Exercise signals không che alert thật.
- [ ] Real side effects bị loại trừ hoặc được phê duyệt riêng.
- [ ] Stop message và real-incident escalation rõ.
- [ ] Recovery/cleanup và exit criteria được định nghĩa.
- [ ] Evidence, handoff và retrospective có owner.

## 15. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Scope.** “Diễn tập payment timeout” có đủ scope chưa?

**Gợi ý:** Chưa. Cần environment, service, region, dependency, cohort/data, traffic, volume, duration, excluded scope, impact budget, owner và stop criteria.

**Bài 2 – Environment.** Mục tiêu là kiểm tra Incident Commander viết thông báo mở sự cố. Có cần inject lỗi vào production?

**Gợi ý:** Không. Tabletop hoặc simulation đủ kiểm tra mục tiêu truyền thông.

**Bài 3 – Staging shared dependency.** Staging dùng chung message broker với production. Có thể pause queue staging?

**Gợi ý:** Chỉ khi namespace/topic isolation và broker-level impact đã được xác minh; nếu không, dùng simulator hoặc môi trường cô lập.

**Bài 4 – Allowlist.** Một script nhận region từ payload tự do. Cần guardrail gì?

**Gợi ý:** Validate region theo allowlist, xác minh environment/context, deny target ngoài scope và dry-run trước action.

**Bài 5 – Duration.** Fault chỉ kéo dài 30 giây nhưng ảnh hưởng 100% traffic. Có nằm trong blast radius nhỏ?

**Gợi ý:** Không. Duration thấp không bù traffic scope quá lớn; cần giới hạn rate/volume/cohort.

**Bài 6 – Volume.** Bài tập giới hạn 100 operations nhưng retry loop tạo 500 attempts. Đã vượt budget chưa?

**Gợi ý:** Có thể đã vượt nếu budget định nghĩa operations hoặc attempts. Cần ghi cả logical operations và attempts, chặn retry amplification.

**Bài 7 – Stop authority.** Exercise Sponsor không muốn dừng nhưng Safety Officer phát hiện target mismatch. Ai quyết định?

**Gợi ý:** Safety Officer có quyền dừng độc lập; mọi người đều có thể báo STOP.

**Bài 8 – Kill switch.** Kill switch nằm trên chính service đang bị fault. Rủi ro?

**Gợi ý:** Không độc lập; fault có thể làm mất khả năng dừng. Cần control path/watchdog độc lập đã kiểm thử.

**Bài 9 – Production read-only.** Có thể chạy dashboard/query production để kiểm tra runbook không?

**Gợi ý:** Theo policy và quyền được duyệt; phải read-only, bounded, không export dữ liệu nhạy cảm và không tạo tải đáng kể.

**Bài 10 – Blind exercise.** Có nên bất ngờ gửi pager cho toàn bộ on-call mà không báo governance?

**Gợi ý:** Không. Blind exercise cần audience, lịch/approval, escalation và cách phân biệt real incident được phê duyệt.

**Bài 11 – Data.** Test dùng account thật nhưng không gửi payment. Có mặc nhiên an toàn?

**Gợi ý:** Không. Account thật có PII, audit và side effects khác; ưu tiên synthetic tenant/data, nếu ngoại lệ phải có data owner approval.

**Bài 12 – Shared dependency.** Fault ở provider simulator nhưng simulator dùng chung quota với team khác. Cần làm gì?

**Gợi ý:** Xác minh quota/isolation và thông báo owner; nếu không giới hạn được tác động, đổi simulator riêng hoặc mock.

**Bài 13 – Impact budget.** Một bài tập chỉ ghi “max 5 minutes”. Thiếu gì?

**Gợi ý:** Scope, traffic, volume, concurrency, queue age, capacity, data/side effects, telemetry, owner và stop thresholds.

**Bài 14 – No telemetry.** Dashboard mất dữ liệu trong khi fault đang chạy. Tiếp tục?

**Gợi ý:** STOP/HOLD theo kế hoạch vì không quan sát được blast radius; dùng independent watchdog để dừng.

**Bài 15 – Incident thật.** Có production alert thật trong scope staging exercise dùng chung dependency. Xử lý?

**Gợi ý:** Dừng exercise, bảo vệ dependency và chuyển ưu tiên cho incident thật theo incident procedure.

**Bài 16 – Side effect.** Simulator bất ngờ gọi real provider. Hành động?

**Gợi ý:** Abort ngay, chặn call tiếp theo, giữ evidence, xác định side effect và kích hoạt incident/payment procedure.

**Bài 17 – Queue cleanup.** Fault đã tắt nhưng queue backlog còn 10.000 messages. Đã hoàn tất exercise?

**Gợi ý:** Chưa đóng recovery. Phải drain/reconcile theo runbook, kiểm tra DLQ và giao residual owner.

**Bài 18 – Baseline.** Staging không có traffic tương tự production. Có thể kết luận capacity production đạt?

**Gợi ý:** Không. Staging kiểm tra logic; capacity cần môi trường/load model phù hợp và bằng chứng riêng.

**Bài 19 – Exercise tag.** Gắn label exercise vào mọi metric với user ID làm label. Rủi ro?

**Gợi ý:** Cardinality cao và lộ định danh. Dùng tag tổng quát/low-cardinality và pseudonymous data theo chuẩn.

**Bài 20 – Stop threshold.** Error rate đạt hard stop nhưng chưa đủ hai cửa sổ liên tiếp. Chờ đủ mẫu?

**Gợi ý:** Không nếu hard stop được định nghĩa tức thời. Dừng ngay; statistical window không được trì hoãn safety gate.

**Bài 21 – Rollback.** Tắt fault injector nhưng config worker còn thay đổi. Cần kiểm tra gì?

**Gợi ý:** Effective config, worker/lease state, queue, DLQ, capacity và baseline trước sign-off.

**Bài 22 – Excluded scope.** Production không nằm trong scope nhưng một alert production bị suppress do exercise. Đây là gì?

**Gợi ý:** Scope/control breach. Khôi phục alert routing, đánh giá khoảng thời gian bị che và cập nhật guardrails.

**Bài 23 – Planned vs observed.** Budget cho phép 1% synthetic traffic nhưng thực tế 3%. Báo cáo?

**Gợi ý:** Ghi budget breach, dừng/giảm fault, phân tích nguyên nhân, xác định affected scope và không mở rộng lần sau trước remediation.

**Bài 24 – Viết scope.** Soạn scope ngắn cho bài tập provider latency trong staging.

**Gợi ý:** “Exercise DRILL-PAY-001 chạy tại staging region A trên payment-adapter-staging, chỉ với synthetic tenant exercise-01 và provider simulator. Tối đa 1% synthetic traffic, 100 operations, 5 phút; không kết nối production, real provider, real ledger hoặc customer data. Queue age tối đa 60 giây, DB pool headroom tối thiểu 30%. Controller là Payments Operations; Safety Officer có quyền STOP độc lập. Kill switch, watchdog và rollback đã được test. Kết thúc khi fault disabled, queue/data được đối soát và baseline được xác minh.”

---

**Ghi nhớ:** **Chọn phạm vi, môi trường và giới hạn ảnh hưởng được phép** là bước thiết kế an toàn đầu tiên của mọi diễn tập. Hãy xác định mục tiêu học tập, chọn môi trường phù hợp, khóa allowlist/denylist, đo blast radius bằng traffic/volume/duration/capacity/data, chỉ định người phê duyệt và stop authority, thử kill switch, rồi xác minh recovery trước khi đóng bài. Nếu không xác định được target, không quan sát được tác động hoặc không có cách dừng độc lập, không bắt đầu exercise.

