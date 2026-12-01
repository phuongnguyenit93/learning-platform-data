# Phân biệt hướng dẫn thao tác cụ thể (runbook) với hướng dẫn xử lý tình huống (playbook)

Khi một cảnh báo xuất hiện lúc trực production, người vận hành cần biết phải làm gì tiếp theo. Có tình huống chỉ cần thực hiện một quy trình đã xác định: kiểm tra trạng thái replica, xác minh dung lượng, chạy một lệnh read-only hoặc khởi động lại một worker theo điều kiện cho phép. Cũng có tình huống rộng và chưa rõ nguyên nhân: nhiều dịch vụ cùng suy giảm, người dùng không hoàn tất giao dịch, dependency bên ngoài chập chờn hoặc dữ liệu có dấu hiệu sai. Tình huống thứ hai cần phối hợp nhiều vai trò, thu thập bằng chứng, đưa ra quyết định theo tác động và điều chỉnh hành động khi thông tin mới xuất hiện.

**Runbook** là hướng dẫn thực hiện một tác vụ vận hành cụ thể theo các bước, điều kiện và kết quả mong đợi đã xác định. **Playbook** là hướng dẫn điều phối việc xử lý một tình huống hoặc nhóm tình huống, bao gồm cách đánh giá tác động, phân vai, ra quyết định, chọn nhánh xử lý và phối hợp nhiều quy trình. Runbook giúp thực hiện một thao tác đúng và an toàn; playbook giúp một nhóm xử lý một tình huống phức tạp có nhiều khả năng diễn biến.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, phân biệt và thiết kế đúng hai loại tài liệu là một phần của việc chuẩn bị runbook, ứng phó sự cố và bàn giao production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, hướng dẫn thao tác và Operational Readiness Review (ORR). Vì vậy, tài liệu vận hành cần giúp người trực xác định đúng tình huống, thực hiện các bước có kiểm soát, biết khi nào cần escalation và có bằng chứng xác nhận dịch vụ phục hồi.

## 1. Khác nhau ở mục tiêu và cách sử dụng

Hai loại tài liệu có thể liên kết với nhau nhưng trả lời những câu hỏi khác nhau.

| Tiêu chí | Runbook | Playbook |
|---|---|---|
| Mục tiêu | Thực hiện một thao tác/quy trình cụ thể đúng và lặp lại được | Điều phối xử lý một tình huống với nhiều bước và quyết định |
| Câu hỏi chính | “Làm thao tác này như thế nào, trong điều kiện nào?” | “Tình huống này cần được đánh giá, điều phối và xử lý ra sao?” |
| Phạm vi | Hẹp, có đầu vào và kết quả tương đối rõ | Rộng hơn, bao gồm nhiều hệ thống, vai trò hoặc nhánh xử lý |
| Cấu trúc | Preconditions, steps, expected result, verification, rollback | Trigger, severity, roles, assessment, decision points, workstreams, communication, recovery |
| Tính linh hoạt | Thường tuần tự, có điều kiện rõ | Có nhánh quyết định và thích ứng theo bằng chứng |
| Người dùng | Operator, on-call, DBA, platform engineer hoặc người thực hiện tác vụ | Incident Commander, service owner, on-call, domain owner và stakeholder |
| Kết quả | Một thao tác hoàn tất hoặc một trạng thái kỹ thuật được xác minh | Tình huống được điều phối, tác động được kiểm soát và dịch vụ được phục hồi |
| Ví dụ | Kiểm tra replica lag; drain node; rotate certificate | Xử lý suy giảm diện rộng; ứng phó database outage; điều phối data corruption |

Không nên phân biệt chỉ bằng độ dài. Một runbook có thể nhiều trang nếu thao tác phức tạp; một playbook có thể ngắn nếu tình huống có ít nhánh. Tiêu chí quan trọng là người đọc đang cần thực hiện một quy trình xác định hay cần điều phối phản ứng trước một tình huống có nhiều khả năng.

### 1.1. Ví dụ nhanh

**Runbook:** “Cách xác minh và xử lý queue consumer bị dừng”. Tài liệu chỉ rõ dashboard cần mở, trạng thái consumer cần kiểm tra, điều kiện được phép restart, cách xác minh offset và cách tránh replay trùng.

**Playbook:** “Xử lý giao dịch tạo đơn bị chậm hoặc không hoàn tất”. Tài liệu bắt đầu từ tác động người dùng, phân loại lỗi ở API/database/payment provider/message broker, chỉ định Incident Commander, chọn nhánh mitigation, điều phối thông báo và xác nhận backlog được xử lý.

Trong playbook thứ hai, người xử lý có thể mở runbook “Kiểm tra database connection pool” hoặc “Khôi phục consumer”. Playbook định hướng chọn quy trình nào và phối hợp chúng theo thứ tự phù hợp.

## 2. Khi nào nên viết runbook?

Viết runbook khi một tác vụ vận hành có thể mô tả thành các bước tương đối ổn định và cần được thực hiện an toàn, nhất quán.

Các dấu hiệu phù hợp:

- Tác vụ được thực hiện lặp lại bởi nhiều người hoặc nhiều ca trực.
- Có precondition, quyền hạn và kết quả mong đợi rõ.
- Thứ tự bước quan trọng; bỏ sót một bước có thể gây lỗi.
- Có lệnh, truy vấn, dashboard hoặc công cụ cụ thể cần dùng.
- Cần kiểm tra trước/sau thao tác để tránh side effect.
- Có quy trình rollback hoặc dừng nếu kết quả khác dự kiến.
- Người mới cần thực hiện mà không phụ thuộc trí nhớ của chuyên gia.

Ví dụ:

- Kiểm tra health và readiness của một service.
- Xác minh database replica lag và replication status.
- Drain một worker node trước bảo trì.
- Rotate một credential theo quy trình đã phê duyệt.
- Tăng consumer concurrency trong giới hạn capacity.
- Reprocess một message lỗi sau khi xác định nguyên nhân và idempotency.
- Xác minh backup gần nhất và kết quả restore test.
- Tạo hoặc thu hồi quyền truy cập theo quy trình IAM.

### 2.1. Khi runbook không phải lựa chọn duy nhất

Nếu tác vụ yêu cầu người thực hiện tự đánh giá rủi ro nghiệp vụ, điều phối nhiều team hoặc chọn giữa nhiều chiến lược khôi phục, chỉ có một danh sách lệnh là không đủ. Hãy tạo playbook để định hướng quyết định, rồi liên kết đến các runbook cho từng thao tác cụ thể.

Nếu một quy trình hoàn toàn tự động và không cần người vận hành can thiệp, có thể cần tài liệu thiết kế, contract và hướng dẫn giám sát thay vì runbook dài cho một thao tác mà con người không thực hiện. Tuy nhiên, vẫn cần runbook cho lỗi automation, rollback hoặc chế độ thủ công.

## 3. Khi nào nên viết playbook?

Viết playbook khi một tình huống có thể phát triển theo nhiều hướng, ảnh hưởng nhiều nhóm hoặc cần quyết định dựa trên tác động và bằng chứng.

Các dấu hiệu phù hợp:

- Nguyên nhân ban đầu chưa rõ.
- Có nhiều failure mode cùng biểu hiện một triệu chứng.
- Nhiều service hoặc dependency có thể liên quan.
- Cần phân vai Incident Commander, technical lead, communications lead hoặc domain owner.
- Có quyết định về mức độ nghiêm trọng, phạm vi, mitigation và escalation.
- Có nhiều phương án xử lý với trade-off khác nhau.
- Cần cập nhật stakeholder hoặc người dùng theo các mốc.
- Tình huống có thể kéo dài và cần chuyển giao giữa các ca trực.

Ví dụ:

- API critical suy giảm trên nhiều region.
- Database primary outage hoặc replication bất thường.
- Payment provider timeout gây giao dịch ở trạng thái không xác định.
- Nghi ngờ dữ liệu sai hoặc bị mất.
- Queue backlog tăng nhanh sau một release.
- Security incident ảnh hưởng credential hoặc quyền truy cập.
- Mất một availability zone hoặc một dependency nền tảng.
- SLO burn rate tăng mạnh và có nguy cơ vi phạm cam kết.

### 3.1. Playbook không phải kịch bản cứng cho mọi trường hợp

Playbook nên định nghĩa các điểm quyết định và thông tin cần thu thập, không giả định trước nguyên nhân. Ví dụ, “database outage” có thể do network partition, storage failure, credential expiry, failover không thành công hoặc connection exhaustion. Playbook giúp phân loại và giao việc; từng nhánh có thể gọi runbook cụ thể.

## 4. Cách hai loại tài liệu phối hợp

Trong vận hành thực tế, một playbook thường điều phối nhiều runbook. Alert có thể dẫn thẳng đến runbook cho tác vụ đơn giản hoặc dẫn đến playbook khi phạm vi chưa rõ.

```mermaid
flowchart TD
    A[Alert or operator report] --> B{Known, bounded task?}
    B -->|Yes| C[Open the relevant runbook]
    B -->|No / broad impact| D[Start the incident playbook]
    D --> E[Assess impact and assign roles]
    E --> F[Identify likely workstreams]
    F --> G[Runbook: inspect application]
    F --> H[Runbook: inspect database]
    F --> I[Runbook: inspect dependency]
    G --> J[Evidence and decision review]
    H --> J
    I --> J
    J --> K{Mitigation selected?}
    K -->|No| F
    K -->|Yes| L[Execute approved runbook]
    L --> M[Verify SLI and business recovery]
    M --> N[Close, hand off and record follow-ups]
```

### 4.1. Luồng tài liệu điển hình

1. Alert phát hiện một điều kiện cần chú ý.
2. Người trực đọc alert summary và xác định đây là thao tác đơn lẻ hay tình huống cần điều phối.
3. Nếu phạm vi hẹp, mở runbook tương ứng và thực hiện theo precondition.
4. Nếu tác động rộng hoặc nguyên nhân chưa rõ, kích hoạt playbook.
5. Playbook xác định severity, Incident Commander, workstream và nhịp cập nhật.
6. Các nhóm sử dụng runbook để thu thập bằng chứng hoặc thực hiện mitigation.
7. Incident Commander tổng hợp kết quả, chọn phương án và theo dõi tác động.
8. Nhóm xác minh SLI/SLO, dữ liệu và backlog đã phục hồi.
9. Playbook hướng dẫn đóng incident, chuyển giao và tạo follow-up.

### 4.2. Tránh lặp nội dung

Không sao chép toàn bộ lệnh database vào mọi playbook có thể liên quan database. Đặt thao tác kỹ thuật trong một runbook có owner và version; playbook chỉ mô tả khi nào gọi runbook, thông tin đầu vào cần cung cấp và cách dùng kết quả để ra quyết định.

Nếu playbook chứa một bước đặc thù chỉ xuất hiện ở một tình huống, có thể mô tả trực tiếp. Nhưng các thủ tục có side effect, quyền hạn hoặc yêu cầu kiểm tra riêng nên có runbook chuyên biệt.

## 5. Cấu trúc của một runbook tốt

Runbook phải đủ rõ để người có năng lực phù hợp thực hiện tác vụ, kể cả khi họ không phải tác giả. Mỗi bước cần có hành động, điều kiện, kết quả mong đợi và cách xử lý khi kết quả khác dự kiến.

### 5.1. Các phần nên có

| Phần | Nội dung |
|---|---|
| Title/ID | Tên và định danh ổn định của quy trình |
| Purpose | Tác vụ giải quyết vấn đề gì |
| Scope | Service, environment, resource và trường hợp áp dụng |
| Owner | Team chịu trách nhiệm, reviewer và contact path |
| Trigger | Alert, ticket, lịch bảo trì hoặc yêu cầu nào dẫn đến runbook |
| Preconditions | Quyền, approval, trạng thái hệ thống, backup và công cụ cần có |
| Risk/impact | Side effect, downtime, dữ liệu hoặc dependency có thể bị ảnh hưởng |
| Procedure | Các bước tuần tự, lệnh/query và kết quả mong đợi |
| Decision/stop points | Điều kiện dừng, không tiếp tục hoặc escalation |
| Rollback/recovery | Cách hoàn nguyên hoặc xử lý trạng thái dở dang |
| Verification | Metric, SLI, log hoặc business invariant xác nhận kết quả |
| Evidence | Thông tin cần lưu vào change/incident record |
| References | Dashboard, architecture, playbook và tài liệu liên quan |
| Maintenance | Version, ngày review và lịch kiểm tra tiếp theo |

### 5.2. Viết từng bước có thể kiểm chứng

Một bước tốt có cấu trúc:

1. **Mục đích:** cần xác minh điều gì.
2. **Điều kiện:** chỉ thực hiện khi nào, cần quyền gì.
3. **Thao tác:** câu lệnh, query hoặc hành động cụ thể.
4. **Kết quả mong đợi:** giá trị/trạng thái nào là bình thường.
5. **Nếu khác:** dừng ở đâu, thu thập gì và gọi ai.

Ví dụ không đủ rõ: “Kiểm tra database và tăng pool nếu cần.”

Ví dụ tốt hơn: “Mở dashboard pool của service và region đang bị ảnh hưởng. So sánh active, idle, pending acquire và timeout với baseline. Nếu pending tăng đồng thời database CPU/lock wait đã cao, không tăng pool; chuyển sang runbook database saturation và escalation DBA. Chỉ thay pool limit khi database còn headroom và change đã được phê duyệt.”

### 5.3. Phân biệt read-only và thao tác thay đổi

Đánh dấu rõ bước chỉ đọc và bước có side effect. Các bước restart, failover, scale, replay, sửa dữ liệu, revoke credential hoặc thay network policy cần nêu quyền hạn và approval tương ứng.

Không đưa một lệnh nguy hiểm vào runbook mà không ghi:

- Môi trường và resource cần xác nhận.
- Phạm vi tác động.
- Điều kiện được phép chạy.
- Cách kiểm tra trước và sau.
- Cách dừng hoặc hoàn nguyên.
- Người có quyền phê duyệt nếu cần.

Không dùng placeholder mơ hồ như `PROD_CLUSTER` mà không chỉ cách xác nhận context. Một lệnh đúng ở staging có thể gây hậu quả lớn nếu người trực chạy nhầm production hoặc nhầm region.

## 6. Cấu trúc của một playbook tốt

Playbook cần giúp nhóm tổ chức phản ứng trước một tình huống, kể cả khi nguyên nhân chưa được biết. Nó cần xác định cách đánh giá, vai trò, workstream, decision point và tiêu chí kết thúc.

### 6.1. Các phần nên có

| Phần | Nội dung |
|---|---|
| Scenario/ID | Tình huống, phạm vi và định danh playbook |
| Purpose | Kết quả cần đạt khi xử lý tình huống |
| Activation criteria | Trigger, severity hoặc dấu hiệu kích hoạt |
| Initial assessment | Câu hỏi đánh giá tác động và mức độ khẩn cấp |
| Roles | Incident Commander, technical lead, communications lead, service/domain owners |
| Workstreams | Các luồng điều tra hoặc mitigation song song |
| Decision points | Điều kiện chọn nhánh, tiếp tục, rollback hoặc escalate |
| Communications | Ai cập nhật ai, qua kênh nào và theo nhịp nào |
| Mitigation options | Các lựa chọn, trade-off và giới hạn |
| Linked runbooks | Quy trình cụ thể được gọi ở từng nhánh |
| Recovery criteria | SLI/SLO, correctness, backlog và dependency cần phục hồi |
| Handoff/closure | Chuyển giao, đóng incident và follow-up |
| Evidence/timeline | Quyết định, dữ liệu và mốc thời gian cần lưu |
| Maintenance | Owner, version, exercise và review date |

### 6.2. Định nghĩa trigger và phạm vi

Playbook không nên kích hoạt chỉ vì một metric đơn lẻ vượt ngưỡng nếu chưa có tiêu chí phù hợp. Ghi rõ trigger từ alert, SLI/SLO, báo cáo người dùng, security event hoặc quyết định của Incident Commander.

Phạm vi ban đầu có thể chưa chính xác. Playbook cần yêu cầu cập nhật phạm vi khi có bằng chứng mới: service, region, tenant, operation, version, dependency và khoảng thời gian bị ảnh hưởng.

### 6.3. Phân vai rõ ràng

Các vai trò thường gặp:

- **Incident Commander (IC):** điều phối, đặt ưu tiên, quản lý decision log và tránh nhiều nhóm đưa ra chỉ đạo mâu thuẫn.
- **Technical Lead:** điều phối điều tra kỹ thuật và đề xuất mitigation.
- **Service Owner:** chịu trách nhiệm hành vi và SLI của dịch vụ.
- **Domain/Data Owner:** đánh giá correctness và tác động nghiệp vụ/dữ liệu.
- **Communications Lead:** cập nhật stakeholder và thông báo theo policy.
- **Scribe/Recorder:** ghi timeline, evidence, quyết định và action item.
- **On-call/Operators:** thực hiện các runbook được giao và báo kết quả.

Với incident nhỏ, một người có thể đảm nhiệm nhiều vai trò. Khi tác động tăng, cần tách vai trò để người điều phối không bị cuốn vào một thao tác kỹ thuật duy nhất.

### 6.4. Workstream và decision point

Playbook nên cho phép điều tra song song nhưng phải có điểm tổng hợp. Ví dụ trong database outage:

- Một nhóm kiểm tra connectivity và failover state.
- Một nhóm kiểm tra application error, pool và timeout.
- Một nhóm xác minh replication, backup và data integrity.
- IC tổng hợp evidence trước khi chọn failover, traffic reduction hoặc degraded mode.

Không cho các nhóm tự thực hiện nhiều thay đổi có thể xung đột. Các hành động ảnh hưởng cùng resource cần có một owner/approver rõ.

## 7. So sánh qua một số tình huống

| Tình huống | Runbook phù hợp | Playbook phù hợp |
|---|---|---|
| Certificate sắp hết hạn | Xác minh certificate, rotate và kiểm tra chain | Ứng phó outage TLS diện rộng nếu rotation thất bại |
| Queue backlog | Kiểm tra consumer, partition, lag và scale trong giới hạn | Điều phối backlog gây trễ workflow trên nhiều service |
| Database | Kiểm tra replica lag, connection pool hoặc backup | Xử lý database outage, failover và xác minh dữ liệu |
| Release | Rollback một deployment theo điều kiện đã duyệt | Điều phối incident do release ảnh hưởng nhiều service/region |
| Security | Thu hồi một credential theo quy trình | Ứng phó nghi ngờ credential compromise trên nhiều hệ thống |
| Data integrity | Chạy một truy vấn reconciliation đã xác định | Điều phối điều tra và khắc phục dữ liệu sai trên nhiều domain |

Một tình huống có thể cần cả hai. Ví dụ, playbook database outage có thể gọi runbook kiểm tra replication, runbook failover, runbook chuyển traffic và runbook xác minh dữ liệu sau failover.

## 8. Ví dụ runbook: kiểm tra và xử lý consumer bị dừng

### 8.1. Mục đích

Xác định vì sao một consumer group không xử lý message và khôi phục xử lý an toàn mà không tạo duplicate side effect hoặc làm downstream quá tải.

### 8.2. Trigger và preconditions

Trigger có thể là alert consumer unavailable, processing rate bằng 0 trong khi arrival rate lớn hơn 0, hoặc oldest message age vượt deadline.

Trước khi thao tác:

- Xác nhận environment, cluster, topic/queue và consumer group.
- Xác nhận owner và quyền truy cập.
- Mở dashboard backlog, worker health, DLQ và downstream capacity.
- Xác định có message đang xử lý hoặc transaction in-flight không.
- Kiểm tra release/config change gần thời điểm dừng.

### 8.3. Các bước

1. Kiểm tra consumer group membership và số consumer active.
2. So sánh arrival rate, processing rate, queue depth và oldest message age.
3. Kiểm tra worker logs theo error class, partition và release version.
4. Kiểm tra dependency như database/provider có timeout hoặc rate limit không.
5. Nếu worker crash do lỗi đã biết và downstream khỏe, thực hiện restart theo cơ chế orchestration đã phê duyệt.
6. Nếu poison message làm consumer dừng lặp lại, xác định message và áp dụng quy trình quarantine/DLQ; không skip message nghiệp vụ quan trọng nếu chưa có owner chấp thuận.
7. Nếu cần tăng concurrency, kiểm tra partition count, ordering requirement và downstream headroom trước.
8. Theo dõi consumer group rebalance, processing rate và backlog drain.
9. Xác minh message được xử lý đúng, không có duplicate side effect và completion SLI phục hồi.

### 8.4. Stop conditions

Dừng thao tác và escalation nếu không xác định được trạng thái commit của message, DLQ chứa dữ liệu critical, tăng concurrency làm downstream bão hòa hoặc xuất hiện duplicate/invariant violation.

### 8.5. Kết quả cần ghi

Lưu queue/group, partition, thời điểm, worker version, nguyên nhân đã xác nhận, action, số message xử lý/retry/DLQ và bằng chứng recovery. Nếu đây là một phần của incident lớn, cập nhật playbook/incident record thay vì chỉ đóng ticket của consumer.

## 9. Ví dụ playbook: dịch vụ suy giảm diện rộng

### 9.1. Mục tiêu và trigger

Playbook được kích hoạt khi SLI của một dịch vụ critical suy giảm đáng kể, nhiều operation lỗi hoặc tác động lan sang nhiều region/tenant. Trigger có thể đến từ alert Critical/High, báo cáo từ nhiều khách hàng hoặc quyết định của on-call theo policy.

Mục tiêu là giảm tác động người dùng, xác định phạm vi, chọn mitigation an toàn, duy trì cập nhật và xác minh phục hồi.

### 9.2. Giai đoạn 1 — xác nhận và đánh giá tác động

1. Xác nhận alert/triệu chứng bằng dashboard SLI và telemetry freshness.
2. Xác định service, operation, region, tenant class và version bị ảnh hưởng.
3. Xác định thời điểm bắt đầu và mức suy giảm so với baseline/SLO.
4. Kiểm tra correctness/data loss/security signal; hard invariant cần được ưu tiên.
5. Kích hoạt incident severity phù hợp và chỉ định IC nếu vượt ngưỡng.
6. Tạo incident timeline và kênh điều phối.

### 9.3. Giai đoạn 2 — tổ chức điều tra song song

IC giao workstream:

- Application: error class, trace, thread/GC và release changes.
- Data: query latency, lock, replication, connection và correctness.
- Dependency: provider status, timeout, quota và circuit breaker.
- Platform/network: node, DNS, TLS, routing và capacity.
- Business: workflow completion, pending/unknown transaction và customer impact.

Mỗi nhóm báo lại evidence, phạm vi và đề xuất. Không thực hiện failover, replay hoặc rollback chỉ dựa trên giả thuyết chưa xác minh nếu hành động có thể gây side effect lớn.

### 9.4. Giai đoạn 3 — chọn mitigation

Tùy bằng chứng, lựa chọn có thể gồm:

- Pause rollout hoặc rollback release nếu regression có liên hệ rõ và schema/data tương thích.
- Tắt feature flag hoặc chuyển degraded mode.
- Giảm producer rate hoặc giới hạn workload không thiết yếu.
- Chuyển traffic khỏi region/instance lỗi nếu health và data consistency cho phép.
- Failover dependency theo runbook nếu điều kiện đã xác nhận.
- Tạm dừng job/batch đang làm cạn tài nguyên.
- Kích hoạt quy trình data reconciliation nếu trạng thái nghiệp vụ không chắc chắn.

IC ghi quyết định, người phê duyệt, rủi ro và điều kiện dừng. Mỗi thao tác cụ thể được thực hiện bằng runbook tương ứng.

### 9.5. Giai đoạn 4 — xác minh phục hồi

Không chỉ dựa vào alert chuyển sang resolved. Kiểm tra:

- SLI availability, latency, completion và correctness.
- Error rate theo operation/region/tenant.
- Queue backlog và oldest age.
- Database/replica/dependency health.
- Các giao dịch pending/unknown và reconciliation.
- Tác động phụ do mitigation như retry storm hoặc reconnect storm.
- Tín hiệu trong một cửa sổ đủ dài sau khi thay đổi.

### 9.6. Giai đoạn 5 — đóng và chuyển giao

IC xác nhận tác động đã được kiểm soát, stakeholder đã được cập nhật, action item có owner/deadline và các ca trực tiếp theo biết trạng thái. Post-incident review được lên lịch theo policy; playbook/runbook được cập nhật nếu phát hiện bước thiếu hoặc không còn phù hợp.

## 10. Cách viết decision point trong playbook

Một decision point tốt nêu rõ bằng chứng cần có, người ra quyết định và nhánh hành động.

Ví dụ:

| Câu hỏi quyết định | Bằng chứng cần có | Nhánh xử lý |
|---|---|---|
| Có phải release gây regression? | Canary vs stable SLI, release timeline, trace/error fingerprint | Nếu có tương quan mạnh và rollback tương thích: pause/rollback; nếu chưa rõ: hold và điều tra |
| Database có thể failover an toàn? | Primary/replica state, replication lag, quorum/consistency, backup/recovery state | Chỉ failover theo runbook và approval; nếu dữ liệu không nhất quán, escalation DBA/domain owner |
| Có nên tăng worker concurrency? | Arrival/processing rate, downstream headroom, partition/order constraints | Tăng theo bước trong budget hoặc giữ giới hạn và giảm producer |
| Có thể replay message? | Commit state, idempotency key, DLQ reason, downstream side effect | Replay có giới hạn nếu idempotent; unknown state thì reconcile trước |
| Có thể đóng incident? | SLI, correctness, backlog, customer impact và mitigation stability | Đóng khi recovery criteria đạt; nếu chưa, tiếp tục incident hoặc chuyển giao |

Không viết “nếu cần thì rollback” mà không chỉ rõ ai quyết định, bằng chứng nào cần xem và điều kiện tương thích nào phải đạt.

## 11. Quyền hạn, approval và ranh giới tự động hóa

Runbook và playbook cần làm rõ ai có quyền thực hiện từng hành động. Người trực có thể được phép restart một worker nhưng không được phép failover database hoặc sửa ledger. Incident Commander điều phối nhưng không nhất thiết có quyền kỹ thuật để thực hiện mọi thao tác.

Phân loại hành động:

- **Read-only:** xem metric, log, trace, trạng thái resource hoặc truy vấn kiểm tra.
- **Low-risk reversible:** pause một consumer, giảm traffic hoặc tắt feature flag có thể bật lại, nếu đã được phê duyệt trước.
- **High-impact:** failover, thay đổi schema, replay lượng lớn, sửa dữ liệu, rotate/revoke credential hoặc thay network policy.
- **Irreversible/compensating:** xóa dữ liệu, gửi giao dịch/notification không thể thu hồi hoặc thay đổi trạng thái nghiệp vụ.

Với hành động high-impact, tài liệu phải nêu approver, precondition, blast radius, cách xác minh và phương án phục hồi. Không tự động hóa một thao tác chỉ vì có thể viết script; automation cần quyền tối thiểu, audit, guardrail và cơ chế dừng.

## 12. Liên kết tài liệu và metadata

Để người trực tìm đúng tài liệu, dùng ID ổn định và catalog có ownership.

Một catalog có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `document_id` | ID ổn định của runbook/playbook |
| `document_type` | `runbook` hoặc `playbook` |
| `title` | Tên tài liệu |
| `service/domain` | Phạm vi áp dụng |
| `owner` | Team chịu trách nhiệm |
| `trigger/alert_ids` | Alert hoặc tình huống dẫn đến tài liệu |
| `severity` | Mức độ áp dụng nếu có |
| `related_documents` | Tài liệu liên kết |
| `version` | Phiên bản nội dung |
| `last_reviewed` | Ngày review gần nhất |
| `next_review` | Mốc review tiếp theo |
| `approval` | Người/role phê duyệt nếu cần |

Alert có thể link đến runbook cho tác vụ cụ thể hoặc playbook cho incident rộng. Tài liệu nên link hai chiều khi có quan hệ rõ: playbook trỏ đến runbook; runbook nêu tình huống/alert nào có thể yêu cầu kích hoạt playbook.

Không dùng URL cá nhân, file cục bộ hoặc link không có quyền truy cập cho on-call. Kiểm tra RBAC và link bằng tài khoản của người trực thực tế.

## 13. Quản lý version và vòng đời tài liệu

Runbook và playbook là tài liệu vận hành có thể lỗi thời khi hệ thống, quyền hạn hoặc dependency thay đổi.

### 13.1. Sự kiện cần review

- Thay đổi kiến trúc, topology hoặc dependency.
- Đổi alert threshold, metric, dashboard hoặc SLO.
- Thay đổi release, migration, rollback hoặc recovery mechanism.
- Đổi owner, on-call schedule hoặc escalation policy.
- Thay đổi quyền truy cập, secret management hoặc security policy.
- Incident/game day phát hiện bước thiếu hoặc gây nhầm lẫn.
- Tooling hoặc command syntax thay đổi.

### 13.2. Review định kỳ

Mỗi tài liệu cần owner và chu kỳ review theo mức độ rủi ro. Tài liệu dùng trong incident Critical cần được kiểm tra thường xuyên hơn một quy trình ít dùng. Review không chỉ đọc lại câu chữ; cần xác minh dashboard, link, quyền, lệnh, output và rollback còn hoạt động.

### 13.3. Không sửa lịch sử một cách âm thầm

Lưu version hoặc change history để biết người trực đã dùng hướng dẫn nào tại thời điểm incident. Nếu một thao tác nguy hiểm thay đổi, thông báo và retire phiên bản cũ; không để hai bản có nội dung khác nhau cùng được tìm thấy qua alert.

## 14. Kiểm thử runbook và playbook

Tài liệu chỉ có giá trị khi người dùng có thể thực hiện theo nó.

### 14.1. Kiểm thử runbook

- Kiểm tra link và quyền truy cập.
- Chạy các bước read-only và xác nhận output mong đợi.
- Diễn tập thao tác có side effect trong môi trường phù hợp.
- Kiểm tra precondition và stop condition.
- Xác minh rollback/recovery procedure.
- Đo thời gian thực hiện và xác định bước mơ hồ.
- Nhờ người không phải tác giả thực hiện để kiểm tra tính dễ hiểu.

### 14.2. Kiểm thử playbook

- Tabletop exercise với một kịch bản và inject thông tin theo thời gian.
- Kiểm tra kích hoạt severity, chỉ định IC và phân vai.
- Đánh giá cách workstream báo evidence và tổng hợp quyết định.
- Diễn tập communications và handoff giữa ca.
- Kiểm tra decision point khi giả thuyết ban đầu sai.
- Xác minh recovery criteria và cách đóng incident.
- Ghi lại thời gian phát hiện, xác nhận, mitigation và phục hồi.

### 14.3. Game day và fault injection

Game day có thể kiểm tra cả runbook và playbook trong môi trường kiểm soát. Cần có phạm vi, safety guardrail, người điều phối, điều kiện dừng và cách khôi phục môi trường. Không gây outage production thật nếu chưa có phê duyệt và kế hoạch bảo vệ người dùng.

## 15. Đo chất lượng tài liệu vận hành

Đừng chỉ đo số lượng runbook/playbook được tạo. Đo khả năng sử dụng và hiệu quả của chúng.

Các chỉ số có thể theo dõi:

- Tỷ lệ alert quan trọng có runbook/playbook phù hợp.
- Tỷ lệ tài liệu có owner và review date còn hiệu lực.
- Tỷ lệ link/dashboard/command được xác minh.
- Tỷ lệ runbook hoàn thành trong diễn tập mà không cần hỏi tác giả.
- Thời gian từ alert đến xác định phạm vi.
- Thời gian từ xác định nguyên nhân đến mitigation.
- Số lần tài liệu dẫn đến hành động sai hoặc không an toàn.
- Số bước lỗi thời được phát hiện sau incident.
- Tỷ lệ action item từ post-incident review được cập nhật vào tài liệu.

Không dùng MTTR đơn lẻ để kết luận tài liệu tốt hay kém. Mức độ nghiêm trọng, độ phức tạp và dependency có thể khác nhau. Kết hợp dữ liệu định lượng với phản hồi của người trực và kết quả diễn tập.

## 16. Mẫu runbook

```yaml
document:
  id: RB-DB-POOL-001
  type: runbook
  title: "Kiểm tra và xử lý database connection pool saturation"
  service: order-api
  owner: order-platform
  trigger:
    alert_ids:
      - DB-POOL-001
  scope:
    environments: [production]
    operations: [database_access]
  preconditions:
    - "Xác nhận đúng cluster, region và service"
    - "Có quyền read-only để kiểm tra pool và database"
    - "Approval trước khi thay đổi pool hoặc restart"
  steps:
    - id: inspect-pool
      action: "Kiểm tra active, idle, pending và acquire timeout"
      expected: "Các giá trị có thể so sánh với baseline"
      on_unexpected: "Tiếp tục kiểm tra DB sessions và lock wait"
    - id: inspect-database
      action: "Kiểm tra CPU, active sessions, query latency và lock wait"
      expected: "Database còn headroom theo capacity budget"
      on_unexpected: "Không tăng pool; escalation database-oncall"
  stop_conditions:
    - "Không xác định được blocker hoặc transaction owner"
    - "Database đã bão hòa"
    - "Thao tác cần approval chưa được phê duyệt"
  recovery_verification:
    - "Pending acquire và timeout trở về ngưỡng bình thường"
    - "API SLI phục hồi"
  evidence:
    - "Alert ID, time range và dashboard snapshot/reference"
    - "Action, actor, approval và kết quả"
```

Mẫu minh họa cấu trúc, không phải cấu hình tự chạy. Lệnh và ngưỡng thật phải được lấy từ hệ thống, capacity budget và policy đã phê duyệt.

## 17. Mẫu playbook

```yaml
document:
  id: PB-SERVICE-DEGRADATION-001
  type: playbook
  title: "Điều phối xử lý suy giảm dịch vụ diện rộng"
  owner: reliability-operations
  activation:
    signals:
      - "Critical SLI breach"
      - "Multiple critical operations degraded"
      - "Confirmed data/security invariant violation"
  initial_assessment:
    questions:
      - "Người dùng và workflow nào bị ảnh hưởng?"
      - "Phạm vi theo region, tenant, version và dependency?"
      - "Có data loss, correctness hoặc security risk không?"
  roles:
    incident_commander: "[on-call role]"
    technical_lead: "[service/platform role]"
    communications_lead: "[communications role]"
    scribe: "[incident recorder]"
  workstreams:
    - name: application
      runbooks: ["[application diagnostics runbook]"]
    - name: data
      runbooks: ["[database and reconciliation runbooks]"]
    - name: dependency
      runbooks: ["[provider/dependency runbooks]"]
  decisions:
    - question: "Release regression confirmed?"
      evidence: "Canary/stable SLI, release timeline, error fingerprint"
      actions: [pause_rollout, rollback_if_compatible, continue_investigation]
    - question: "Can traffic be failed over safely?"
      evidence: "Health, consistency, replication and capacity"
      actions: [approved_failover, degraded_mode, escalate]
  recovery_criteria:
    - "Critical SLI returns within approved range"
    - "Business correctness and backlog are verified"
    - "No secondary saturation from mitigation"
  closure:
    - "Stakeholders updated"
    - "Decision log and timeline complete"
    - "Follow-up owners and due dates assigned"
```

Mẫu này cho thấy playbook điều phối vai trò và decision point, trong khi các thao tác cụ thể được giao cho runbook. Tên role, trigger, action và recovery criteria cần được điều chỉnh theo service thực tế.

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi mọi tài liệu là runbook | Tài liệu tình huống thiếu điều phối và decision point | Phân loại theo tác vụ cụ thể hay tình huống nhiều nhánh |
| Playbook chỉ là danh sách lệnh | Không có đánh giá tác động, vai trò hoặc quyết định | Thêm activation, roles, workstreams và recovery criteria |
| Runbook chỉ nói “kiểm tra” | Người trực không biết xem gì hoặc kết quả nào là bất thường | Ghi dashboard/query, expected result và next step |
| Không có precondition | Lệnh được chạy sai môi trường hoặc thiếu approval | Xác nhận scope, quyền và trạng thái trước thao tác |
| Không phân biệt read-only và side effect | Có thể gây thay đổi không chủ ý | Đánh dấu risk, approval và rollback |
| Playbook giả định sẵn root cause | Điều tra bị lệch khi giả thuyết ban đầu sai | Dùng decision point dựa trên evidence |
| Sao chép lệnh vào nhiều tài liệu | Nội dung lệch version và khó bảo trì | Dùng runbook chuyên biệt và liên kết từ playbook |
| Không có Incident Commander | Nhiều nhóm đưa ra chỉ đạo xung đột | Quy định role và escalation theo severity |
| Không có recovery criteria | Đóng incident khi người dùng/dữ liệu chưa phục hồi | Xác minh SLI, correctness và backlog |
| Tài liệu không được diễn tập | Bước lỗi thời chỉ lộ ra khi sự cố thật | Tabletop, game day và review sau incident |
| Không có owner/version | Tài liệu lỗi thời và không ai chịu trách nhiệm | Catalog, review cycle và change history |

## 19. Checklist ORR cho runbook và playbook

Reviewer cần xác nhận:

1. Alert và tình huống critical có tài liệu vận hành phù hợp.
2. Runbook được dùng cho thao tác cụ thể; playbook được dùng cho tình huống cần điều phối và quyết định.
3. Mỗi tài liệu có ID, owner, scope, version và review date.
4. Runbook có trigger, precondition, steps, expected result, stop condition và verification.
5. Hành động có side effect nêu rõ quyền, approval, blast radius và cách phục hồi.
6. Playbook có activation criteria, initial assessment, severity, roles và communications.
7. Playbook có workstream, decision point, linked runbooks và recovery criteria.
8. Service owner, domain owner, dependency owner và on-call được xác định.
9. Dashboard, alert, runbook và playbook link mở được bằng quyền của người trực.
10. Có cách ghi evidence, decision log, timeline và handoff.
11. Runbook đã được thực hiện thử bởi người không phải tác giả.
12. Playbook đã được tabletop/game day với các nhánh quan trọng.
13. Có quy trình cập nhật tài liệu sau release, architecture change và incident review.
14. Các hành động tự động có guardrail, audit và cách dừng.

Các thiếu sót có thể chặn phát hành gồm: thao tác production quan trọng không có hướng dẫn an toàn; tình huống Critical không có playbook hoặc người điều phối; không có owner/approval cho hành động high-impact; thiếu tiêu chí xác minh phục hồi; hoặc tài liệu chưa được kiểm tra bằng tài khoản on-call. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 20. Tiêu chí hoàn thành

Một bộ tài liệu vận hành có thể đưa vào ORR khi người trực trả lời được:

- Đây là một thao tác cụ thể hay một tình huống cần điều phối?
- Tôi phải mở runbook hay kích hoạt playbook?
- Tôi có đúng quyền và đúng phạm vi trước khi thực hiện không?
- Kết quả nào chứng minh mỗi bước thành công?
- Khi nào phải dừng và gọi owner/approver?
- Playbook phân vai và tổng hợp bằng chứng như thế nào?
- Runbook nào được gọi ở từng nhánh?
- SLI, dữ liệu và backlog nào cần phục hồi trước khi đóng?
- Ai chịu trách nhiệm cập nhật tài liệu sau thay đổi hoặc incident?

Runbook và playbook bổ sung cho nhau: runbook làm cho thao tác cụ thể có thể lặp lại và kiểm soát; playbook giúp nhóm tổ chức phản ứng có kỷ luật trước tình huống phức tạp và chưa chắc chắn. Khi cả hai được liên kết với alert, dashboard, owner, quyền hạn và recovery evidence, nhóm có thể ứng phó production nhất quán hơn và chứng minh khả năng vận hành trong ORR.
