# Đặt tiêu chí tiếp tục hoặc dừng (go/no-go) trước thời điểm quyết định

Trước khi đưa một dịch vụ vào production, đội dự án thường phải trả lời nhiều câu hỏi cùng lúc: quyền sở hữu đã rõ chưa, SLI/SLO có đo được không, capacity có đáp ứng tải dự kiến không, cảnh báo có tới đúng người không, runbook có thể thực hiện được không, quyền truy cập có an toàn không và phương án phục hồi đã được diễn tập chưa. Nếu chỉ thảo luận các câu hỏi này ngay trong cuộc họp cuối cùng, quyết định dễ bị chi phối bởi áp lực deadline, cảm nhận chủ quan hoặc một vài bằng chứng thuận lợi.

Go/no-go là quyết định có cấu trúc về việc có tiếp tục một bước quan trọng hay không, dựa trên tiêu chí được thống nhất trước và bằng chứng có thể kiểm tra. Trong operational readiness, quyết định có thể áp dụng cho việc bắt đầu production rollout, mở rộng traffic, bật một capability, chuyển giao sang đội vận hành hoặc kết thúc một giai đoạn phục hồi. “Go” có nghĩa các điều kiện bắt buộc đã đạt và rủi ro còn lại nằm trong phạm vi người có thẩm quyền chấp nhận. “No-go” có nghĩa một điều kiện chặn chưa đạt, bằng chứng chưa đủ hoặc rủi ro vượt giới hạn cho phép; đội cần dừng, thu hẹp phạm vi hoặc khắc phục trước khi đánh giá lại.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, go/no-go là điểm nối giữa hồ sơ readiness và hành động triển khai/bàn giao. Module học đánh giá mức sẵn sàng vận hành dịch vụ trước production, từ ownership, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Vì vậy, tiêu chí quyết định cần bao phủ cả kỹ thuật, dữ liệu, bảo mật, vận hành, con người và tác động nghiệp vụ. Operational Readiness Review (ORR) cung cấp bằng chứng; người có thẩm quyền dùng bằng chứng đó để quyết định tiếp tục, tiếp tục có điều kiện, hoãn hoặc dừng.

## 1. Mục đích và phạm vi của quyết định go/no-go

### 1.1. Go/no-go là một quyết định tại một cổng cụ thể

Một quyết định chỉ có ý nghĩa khi nêu rõ bước nào đang được xem xét. Ví dụ:

- Cho phép bắt đầu triển khai production.
- Cho phép mở canary traffic tới 1% người dùng.
- Cho phép tăng traffic từ 10% lên 50%.
- Cho phép bật ghi dữ liệu hoặc một chức năng nghiệp vụ mới.
- Cho phép chuyển ownership từ nhóm phát triển sang nhóm vận hành.
- Cho phép failover hoặc failback trong một incident.
- Cho phép kết thúc degraded mode và quay về hoạt động bình thường.

Một lần “Go” cho canary không tự động cho phép mở 100% traffic. Mỗi cổng cần có phạm vi, tiêu chí và người quyết định riêng. Khi điều kiện thay đổi giữa các giai đoạn, phải đánh giá lại.

### 1.2. Tách quyết định kỹ thuật và quyết định chấp nhận rủi ro

Đội kỹ thuật xác nhận trạng thái hệ thống và cung cấp bằng chứng. Service owner và business owner xác nhận tác động nghiệp vụ, mức chấp nhận degraded mode và các ngoại lệ. Security, data, platform hoặc compliance owner xác nhận các yêu cầu thuộc trách nhiệm của họ. Người phê duyệt cuối cùng chịu trách nhiệm quyết định theo quyền hạn đã được tổ chức giao.

Một người có thể đề xuất Go nhưng không nhất thiết có thẩm quyền chấp nhận mọi rủi ro. Ví dụ, technical lead có thể xác nhận một alert chưa hoạt động, nhưng chỉ người có quyền theo policy mới được chấp nhận rủi ro vận hành tương ứng; một rủi ro bảo mật hoặc dữ liệu có thể cần security/data owner phê duyệt riêng.

### 1.3. Quyết định phải gắn với phạm vi và thời gian

Ghi rõ quyết định áp dụng cho service, version, environment, region, tenant, traffic cohort và khoảng thời gian nào. Một Go có thể hết hiệu lực khi:

- Artifact hoặc configuration thay đổi.
- Phạm vi traffic/tenant/region tăng vượt mức đã duyệt.
- Dependency hoặc provider thay đổi contract.
- Một finding mới làm thay đổi mức rủi ro.
- SLI/SLO hoặc capacity baseline không còn đúng.
- Người trực, approver hoặc owner thiết yếu không còn sẵn sàng.
- Cửa sổ triển khai đã hết hoặc điều kiện môi trường thay đổi.

Quyết định cũ không phải giấy phép vô thời hạn. Nếu điều kiện đầu vào không còn giống lúc đánh giá, cần xem xét lại.

### 1.4. Go/no-go không phải một điểm số tổng hợp duy nhất

Một checklist có thể có 95% mục Pass nhưng vẫn chưa sẵn sàng nếu mục còn lại là backup không thể restore, không có owner chịu trách nhiệm hoặc quyền production bị cấp sai. Không nên cộng tất cả mục thành một tỷ lệ rồi dùng tỷ lệ đó thay cho đánh giá rủi ro.

Phân biệt điều kiện bắt buộc, điều kiện có thể chấp nhận có giới hạn và mục cải tiến. Các điều kiện chặn phải được đánh giá riêng, không được bù trừ bằng điểm cao ở hạng mục khác.

## 2. Xác định tiêu chí trước khi tới thời điểm quyết định

### 2.1. Bắt đầu từ mục tiêu và criticality của dịch vụ

Tiêu chí go/no-go phụ thuộc vào mức độ quan trọng và hành trình nghiệp vụ của dịch vụ. Xác định:

- Critical business journeys và completion condition.
- Nhóm người dùng, tenant, region và dữ liệu bị ảnh hưởng.
- SLI/SLO, error budget và mức chất lượng tối thiểu.
- RTO/RPO và mục tiêu phục hồi.
- Dependency nội bộ/bên ngoài và failure domain.
- Nghĩa vụ bảo mật, quyền riêng tư, hợp đồng và tuân thủ.
- Mức độ hỗ trợ, lịch trực và khả năng escalation.

Một dịch vụ nội bộ chỉ dùng cho báo cáo cuối ngày có thể chấp nhận một số degraded mode khác với hệ thống thanh toán hoặc xác thực. Tuy nhiên, cả hai vẫn cần owner, khả năng quan sát và quy trình xử lý lỗi phù hợp với tác động của chúng.

### 2.2. Chuyển yêu cầu thành điều kiện kiểm chứng

Mỗi tiêu chí nên mô tả trạng thái cần đạt và cách chứng minh. Ví dụ:

| Câu hỏi chung | Tiêu chí có thể kiểm chứng |
|---|---|
| Có monitoring chưa? | Dashboard có dữ liệu mới; alert thử nghiệm được nhận bởi primary/secondary; có runbook link và owner |
| Có backup chưa? | Restore exercise hoàn tất; recovery point và thời gian thực tế nằm trong mục tiêu; invariant dữ liệu đạt |
| Có đủ capacity không? | Load test hoặc capacity evidence chứng minh tải mục tiêu và headroom trong điều kiện dependency degradation |
| Có ownership không? | Service owner, primary/secondary on-call, escalation và người thay thế được ghi trong service record |
| Có bảo mật không? | Access review, secret handling, threat findings và các approval bắt buộc đã hoàn tất |
| Có thể rollback không? | Rollback/roll-forward được diễn tập trên artifact/schema tương thích và đạt tiêu chí sau thay đổi |

Tránh tiêu chí mơ hồ như “monitoring đầy đủ”, “security ổn” hoặc “runbook tốt”. Reviewer phải biết cần mở nguồn nào, kiểm tra trường nào và điều kiện nào được coi là đạt.

### 2.3. Viết tiêu chí có thể quan sát và tái hiện

Một tiêu chí tốt thường có:

- **Điều kiện:** trạng thái hoặc kết quả cần đạt.
- **Phạm vi:** service/version/region/tenant hoặc journey liên quan.
- **Ngưỡng:** giá trị định lượng hoặc quy tắc rõ ràng.
- **Nguồn:** dashboard, test report, access record, runbook hoặc approval.
- **Thời điểm:** bằng chứng được tạo khi nào và còn hiệu lực tới khi nào.
- **Owner:** người cung cấp và người xác nhận.
- **Hành động khi không đạt:** dừng, sửa, thu hẹp hoặc escalation.

Ví dụ: “Trong bài failover gần nhất, critical order journey hoàn tất tại region-b trong RTO đã được service owner phê duyệt; không có mismatch chưa phân loại; người trực có thể mở dashboard và runbook.” Câu này rõ hơn “DR đã sẵn sàng”.

### 2.4. Xác định nguồn bằng chứng được chấp nhận

Ưu tiên evidence từ hệ thống có nguồn gốc và thời điểm rõ: monitoring platform, CI/CD, access audit, backup/restore report, incident record, change management, contract test và xác nhận của owner. Ghi reference, query/filter, time range và phiên bản nếu cần.

Ảnh chụp màn hình có thể hỗ trợ nhưng không phải lúc nào cũng đủ. Nếu ảnh không cho biết time range, environment hoặc metric definition, reviewer khó xác minh. Với quyết định rủi ro cao, dùng nguồn có thể truy vấn lại hoặc report có provenance.

## 3. Phân loại tiêu chí: blocker, conditional và improvement

### 3.1. Điều kiện chặn (mandatory blocker)

Mandatory blocker là điều kiện chưa đạt thì không được tiếp tục phạm vi đang xét, trừ khi policy có cơ chế ngoại lệ rõ ràng và người có thẩm quyền phê duyệt. Ví dụ:

- Không có service owner hoặc người chịu trách nhiệm khi xảy ra incident.
- Không có đường nhận alert cho critical service.
- Không thể xác định dữ liệu nguồn chuẩn hoặc có nguy cơ mất dữ liệu vượt RPO.
- Secret/credential bị lộ hoặc quyền production vượt mức cho phép.
- Critical business journey thất bại và không có degraded mode được chấp thuận.
- Không có phương án phục hồi/rollback phù hợp với thay đổi có rủi ro cao.
- Có security finding nghiêm trọng chưa được xử lý hoặc chấp nhận theo policy.
- Không có evidence đủ để xác nhận một yêu cầu bắt buộc.

Không hạ một blocker thành “minor” chỉ để giữ ngày phát hành. Nếu tiêu chí bắt buộc chưa đạt, ghi No-go cho phạm vi liên quan và nêu điều kiện để đánh giá lại.

### 3.2. Điều kiện có thể tiếp tục có giới hạn (conditional)

Một finding có thể được chấp nhận tạm thời nếu tác động được hiểu, giới hạn rõ, có biện pháp bù, owner và deadline. Ví dụ:

- Một dashboard phụ chưa có biểu đồ lịch sử dài nhưng dashboard SLI chính và alert thiết yếu hoạt động.
- Một chức năng không trọng yếu đang ở degraded mode có thời hạn và thông báo rõ.
- Một tài liệu tham khảo cần cập nhật nhưng runbook ứng phó critical path đã được xác minh.
- Một alert cảnh báo sớm chưa tối ưu, nhưng paging cho sự cố ảnh hưởng người dùng đã được thử thành công.

Conditional Go chỉ áp dụng nếu finding không vi phạm policy hoặc tiêu chí bắt buộc. Cần xác định phạm vi được phép, giới hạn thời gian, trigger dừng và điều kiện đóng finding.

### 3.3. Cải tiến không chặn (improvement)

Improvement là việc nên làm nhưng không ảnh hưởng đáng kể tới khả năng vận hành an toàn trong phạm vi quyết định. Ví dụ, cải thiện dashboard layout, bổ sung biểu đồ xu hướng phụ hoặc tự động hóa một báo cáo hiện đang có quy trình thủ công đáng tin cậy.

Không nên dùng nhãn improvement để né một rủi ro chưa đánh giá. Nếu thiếu bằng chứng khiến không thể xác định tác động, phân loại là Inconclusive hoặc Blocked cho tới khi có thêm thông tin.

### 3.4. Inconclusive – chưa đủ bằng chứng

Inconclusive nghĩa là chưa thể kết luận tiêu chí đạt hay không đạt vì evidence thiếu, stale, sai scope hoặc không đáng tin. Ví dụ, có báo cáo backup thành công nhưng chưa có restore test; có dashboard nhưng dữ liệu đã stale; có danh sách role nhưng chưa kiểm tra effective permission.

Với tiêu chí trọng yếu, Inconclusive thường phải xử lý như blocker cho đến khi có evidence phù hợp. Không mặc định “không thấy lỗi” là Pass.

### 3.5. Ma trận phân loại

| Trạng thái | Ý nghĩa | Quyết định thông thường |
|---|---|---|
| Pass | Tiêu chí đạt và có evidence hợp lệ | Có thể tiếp tục xét các tiêu chí khác |
| Fail/Blocker | Điều kiện bắt buộc không đạt | No-go cho phạm vi bị ảnh hưởng |
| Conditional | Có rủi ro giới hạn, biện pháp bù và approval hợp lệ | Conditional Go trong scope/time limit đã ghi |
| Improvement | Không chặn readiness, có thể xử lý sau | Go nếu các điều kiện bắt buộc khác đạt |
| Inconclusive | Evidence chưa đủ hoặc không đáng tin | Bổ sung evidence; không tự coi là Pass |
| Not applicable | Không áp dụng với lý do có thể kiểm tra | Reviewer xác nhận rationale và scope |

## 4. Xây dựng readiness gates theo lĩnh vực

### 4.1. Ownership và hỗ trợ

Điều kiện cần xem xét:

- Service owner và người thay thế được xác định.
- Team chịu trách nhiệm từng dependency quan trọng đã rõ.
- Lịch on-call primary/secondary và escalation hoạt động.
- Người trực có quyền, thiết bị và công cụ cần thiết.
- Quy trình handoff, incident commander và communications lead được định nghĩa.
- Support/customer communication owner biết cách nhận và chuyển vấn đề.

Nếu dịch vụ không có người chịu trách nhiệm sau giờ làm việc, cần xác định phạm vi hỗ trợ được cam kết và cách giảm thiểu trước khi quyết định.

### 4.2. SLI/SLO và hành trình nghiệp vụ

Kiểm tra:

- SLI phản ánh user-facing journey và có định nghĩa/nguồn dữ liệu.
- SLO, error budget và alert threshold được owner chấp thuận.
- Dashboard có dữ liệu mới, đúng service/environment và có owner.
- Alert được thử và tới đúng người nhận.
- Critical journey hoàn tất với business invariant hợp lệ.
- Degraded mode có giới hạn, thông báo và exit condition.

Một API trả HTTP 200 không đủ chứng minh hành trình hoàn tất nếu các bước bất đồng bộ hoặc provider side effect còn pending.

### 4.3. Architecture, dependency và capacity

Kiểm tra:

- Architecture/dependency map phản ánh topology thực tế.
- Failure domain, single point of failure và external dependency đã được đánh giá.
- Timeout, retry, circuit breaker, bulkhead và rate limit phù hợp.
- Load/capacity evidence đáp ứng traffic dự kiến và headroom.
- Quota, storage growth, connection pool và backlog capacity được tính.
- Có phương án degraded mode hoặc dependency fallback đã kiểm thử.

Nếu capacity chỉ đạt trong điều kiện lý tưởng nhưng không chịu được một dependency chậm, quyết định cần xem xét scope hoặc giới hạn traffic.

### 4.4. Security và access control

Kiểm tra:

- Danh tính, MFA, least privilege và JIT access.
- Secret/certificate được quản lý, có rotation và expiry monitoring.
- Quyền admin/production được review và audit.
- Security findings được xử lý hoặc chấp nhận theo thẩm quyền.
- Logging/redaction và evidence handling không làm lộ dữ liệu nhạy cảm.
- Break-glass có trigger, scope, audit và post-use review.

Rủi ro có thể ảnh hưởng tới confidentiality, integrity hoặc compliance thường cần owner chuyên trách xác nhận, không chỉ service team tự chấp thuận.

### 4.5. Data, backup và recovery

Kiểm tra:

- Source of truth, data ownership và retention rõ.
- Backup/PITR có thể restore; RPO thực tế được đo.
- Restore/failover giữ business invariant và có reconciliation.
- RTO được đo ở cấp journey khi cần.
- Queue replay, idempotency và unknown outcome có quy trình.
- Rollback/roll-forward tương thích với schema và dữ liệu.

Backup job xanh nhưng chưa từng restore là evidence chưa đủ cho tiêu chí phục hồi.

### 4.6. Incident, runbook và observability

Kiểm tra:

- Runbook có owner, version, trigger, steps, stop condition và escalation.
- Người trực khác tác giả có thể thực hiện tabletop.
- Alert có severity, recipient, acknowledgement và escalation.
- Incident roles, decision log, communications và handoff rõ.
- Dashboard/log/trace có quyền truy cập và dữ liệu đủ mới.
- Các lỗi thường gặp và dependency failure đã được diễn tập.

### 4.7. Release, rollback và change management

Kiểm tra:

- Artifact/version và release provenance xác định được.
- Deployment strategy và canary criteria rõ.
- Rollback/roll-forward đã diễn tập với schema/data compatibility.
- Change record, approval, maintenance window và stop condition sẵn sàng.
- Có người trực theo dõi rollout và có quyền dừng.
- Post-deploy validation và traffic ramp có tiêu chí.

## 5. Định nghĩa ngưỡng và điều kiện dừng

### 5.1. Dùng ngưỡng định lượng khi có thể

Ngưỡng cần dựa trên SLO, baseline, capacity và business impact. Ví dụ minh họa:

- Error rate của critical journey không vượt ngưỡng đã thống nhất trong cửa sổ canary.
- p95/p99 latency nằm trong mục tiêu ở tải dự kiến.
- Queue oldest age không vượt deadline nghiệp vụ.
- Replication lag không vượt giới hạn RPO.
- Không có mismatch dữ liệu chưa phân loại sau recovery exercise.
- Alert acknowledgement và escalation đạt thời gian mục tiêu.

Không lấy một con số chung áp dụng cho mọi dịch vụ. Ghi rõ query, aggregation window, denominator, cohort và nguồn metric để reviewer tái hiện.

### 5.2. Kết hợp ngưỡng định lượng với điều kiện định tính

Một số điều kiện không thể rút gọn thành số: owner có hiểu trách nhiệm không, runbook có thể thực hiện không, approval có hợp lệ không, hay một degraded mode có giữ business invariant không. Dùng tabletop, peer review và xác nhận của owner để đánh giá; lưu người xác nhận và evidence.

### 5.3. Stop conditions trong rollout

Trước khi bắt đầu, xác định khi nào phải pause hoặc rollback:

- Canary error/latency vượt threshold trong cửa sổ quan sát.
- Critical journey completion giảm hoặc business invariant bị vi phạm.
- Saturation, database lock hoặc dependency throttling vượt giới hạn.
- Security alert hoặc quyền ngoài scope xuất hiện.
- Data mismatch, duplicate side effect hoặc replication lag tăng bất thường.
- Monitoring không còn đủ dữ liệu để quyết định.

Stop condition cần gắn với hành động: pause rollout, disable feature flag, giữ traffic ở mức hiện tại, rollback hoặc kích hoạt incident. Nêu rõ ai có quyền ra lệnh và ai thực thi.

### 5.4. Stop conditions trong recovery/failover

Failover cần dừng nếu không chứng minh được fencing, source of truth hoặc writer ownership; replication lag vượt RPO; region dự phòng thiếu capacity; hoặc business validation thất bại. Trong một số trường hợp, giữ read-only/degraded mode an toàn hơn tiếp tục chuyển đổi.

## 6. Đánh giá chất lượng và độ mới của evidence

### 6.1. Evidence phải đúng scope

Một load test ở staging không tự chứng minh production capacity nếu cấu hình, dataset, traffic mix và dependency khác biệt đáng kể. Ghi rõ môi trường, version, region, workload profile và các giới hạn khi suy rộng kết quả.

### 6.2. Evidence phải còn hiệu lực

Kiểm tra thời điểm tạo evidence và thay đổi xảy ra sau đó. Access review cũ có thể không phản ánh quyền hiện tại; restore report cũ có thể không áp dụng sau migration; dashboard screenshot cũ không chứng minh alert đang hoạt động hôm nay.

Đặt freshness window theo loại evidence và mức rủi ro. Nếu không có quy định sẵn, reviewer cần nêu lý do tại sao evidence vẫn đại diện cho trạng thái hiện tại.

### 6.3. Evidence phải có nguồn gốc

Mỗi mục nên có evidence ID/link, source system, timestamp, owner, scope, query/filter hoặc phương pháp và kết quả. Với artifact quan trọng, ghi version/checksum hoặc release ID để liên kết chính xác với thứ được đánh giá.

### 6.4. Evidence thiếu hoặc mâu thuẫn

Nếu hai nguồn khác nhau, xác định source of truth, thời điểm và scope của từng nguồn. Ví dụ, dashboard báo alert resolved nhưng incident record còn mở; deployment console báo version mới trong khi runtime inventory còn instance cũ. Không chọn nguồn thuận lợi hơn mà không điều tra.

Nếu chưa thể giải quyết mâu thuẫn, ghi Inconclusive hoặc Blocked theo mức độ và yêu cầu owner bổ sung bằng chứng.

### 6.5. Bảo vệ dữ liệu trong evidence

Chỉ thu thập dữ liệu cần để chứng minh tiêu chí. Redact secret, token, customer identifier và payload không cần thiết. Lưu evidence trong repository có access control, retention và audit. Link chia sẻ phải có người nhận và thời hạn; không gửi raw production data qua kênh không được phê duyệt.

## 7. Quy trình ra quyết định go/no-go

### Bước 1: Xác định cổng và phạm vi

Nêu rõ quyết định đang xét: deploy, mở traffic, chuyển ownership, failover hay kết thúc degraded mode. Ghi service/version/region/tenant và giới hạn phạm vi.

### Bước 2: Chốt tiêu chí trước khi review

Service owner, operations, security, data và business owner thống nhất mandatory criteria, conditional criteria, ngưỡng, evidence source và quyền phê duyệt. Không thay tiêu chí sau khi đã thấy kết quả chỉ để hợp thức hóa Go.

### Bước 3: Thu thập và kiểm tra evidence

Mỗi owner cung cấp evidence có nguồn, thời điểm, scope và trạng thái. Reviewer xác minh trực tiếp hoặc tái hiện khi cần. Đánh dấu Pass, Fail/Blocker, Conditional, Improvement, Inconclusive hoặc Not applicable.

### Bước 4: Đánh giá rủi ro còn lại

Với từng finding, ghi likelihood, impact, blast radius, detectability, mitigation, owner và deadline. Phân biệt rủi ro kỹ thuật, dữ liệu, bảo mật, vận hành và nghiệp vụ. Không dùng risk score thay cho điều kiện policy bắt buộc.

### Bước 5: Xem xét phương án

Các phương án có thể gồm:

- Go theo toàn bộ scope.
- Conditional Go với scope/traffic/feature giới hạn.
- Defer để khắc phục và review lại.
- No-go cho tới khi blocker được xử lý.
- Chia nhỏ release hoặc bật capability theo giai đoạn.
- Chấp nhận một rủi ro cụ thể theo exception process nếu policy cho phép.

### Bước 6: Người có thẩm quyền quyết định

Người phê duyệt xem xét evidence, blocker, ngoại lệ, owner và điều kiện. Các owner chuyên môn xác nhận phần thuộc trách nhiệm của mình. Ghi người quyết định, thời điểm, rationale và scope.

### Bước 7: Truyền đạt quyết định

Thông báo quyết định tới release team, operations/on-call, support, stakeholder và các nhóm liên quan. Nêu rõ được phép làm gì, chưa được làm gì, giới hạn, thời điểm hết hiệu lực và trigger đánh giá lại.

### Bước 8: Theo dõi điều kiện sau Go

Với Conditional Go hoặc rollout theo giai đoạn, theo dõi trigger, deadline, SLI/SLO, owner và evidence đóng finding. Nếu điều kiện bị vi phạm, dừng mở rộng hoặc kích hoạt phương án đã định.

## 8. Ma trận quyết định

| Trạng thái tổng thể | Điều kiện | Hành động |
|---|---|---|
| Go | Tất cả mandatory criteria Pass; rủi ro còn lại trong ngưỡng; owner/approval/evidence đầy đủ | Tiếp tục đúng scope đã duyệt và theo dõi guardrail |
| Conditional Go | Mandatory criteria đạt; ngoại lệ giới hạn có mitigation, owner, deadline và approval hợp lệ | Tiếp tục trong scope/time limit; không tự mở rộng |
| Defer | Chưa có blocker đã xác định nhưng evidence hoặc một điều kiện cần thêm thời gian | Hoãn cổng, bổ sung evidence/khắc phục rồi review lại |
| No-go | Có blocker, rủi ro vượt ngưỡng, vi phạm policy hoặc không có recovery path chấp nhận được | Dừng phạm vi; khắc phục và tổ chức quyết định mới |
| Inconclusive | Evidence mâu thuẫn/thiếu tới mức không thể đánh giá | Không coi là Go; làm rõ nguồn và đánh giá lại |

### 8.1. Conditional Go phải có giới hạn rõ

Một quyết định có điều kiện cần ghi:

- Finding/risks được chấp nhận.
- Scope được phép tiếp tục (cohort, feature, region hoặc traffic percentage).
- Biện pháp bù và guardrail.
- Owner chịu trách nhiệm khắc phục.
- Deadline hoặc thời điểm hết hiệu lực.
- Metric/trigger buộc phải pause, rollback hoặc chuyển No-go.
- Người phê duyệt và cơ sở thẩm quyền.
- Cách xác minh finding đã đóng.

Không dùng “theo dõi thêm” làm mitigation nếu không có metric, owner, cadence và trigger hành động.

### 8.2. No-go cần có đường quay lại quyết định

No-go không phải kết thúc dự án. Ghi rõ blocker, evidence cần bổ sung, owner, thời hạn mục tiêu, phụ thuộc và tiêu chí để mở lại review. Khi blocker đã xử lý, kiểm tra lại cả tiêu chí liên quan lẫn các giả định bị ảnh hưởng.

### 8.3. Not applicable cần rationale

Không áp dụng chỉ hợp lệ khi có lý do dựa trên kiến trúc/phạm vi. Ví dụ, backup database có thể N/A với service stateless không lưu dữ liệu, nhưng cần bằng chứng rằng không có state cần khôi phục và dependency state đã được xem xét. Reviewer phải chấp nhận rationale.

## 9. Quyền hạn, ngoại lệ và chấp nhận rủi ro

### 9.1. Risk acceptance có owner và thời hạn

Risk acceptance cần ghi:

- Mô tả rủi ro và nguyên nhân.
- Tài sản, hành trình và người dùng bị ảnh hưởng.
- Likelihood/impact và blast radius.
- Biện pháp hiện có và rủi ro còn lại.
- Phương án giảm thiểu, trigger và deadline.
- Người chịu trách nhiệm và người chấp nhận theo thẩm quyền.
- Ngày hết hiệu lực hoặc thời điểm review lại.

Rủi ro không có owner hoặc không có thời hạn review dễ trở thành ngoại lệ vĩnh viễn.

### 9.2. Không chấp nhận trái policy

Một số yêu cầu có thể không được phép waiver, ví dụ kiểm soát pháp lý, bảo mật bắt buộc hoặc quy tắc an toàn dữ liệu. Người phê duyệt go/no-go không thể tự ý bỏ qua policy ngoài thẩm quyền. Khi có xung đột, escalate tới vai trò có quyền quyết định hoặc dừng triển khai.

### 9.3. Emergency exception

Trong incident, có thể cần hành động trước khi hoàn tất quy trình thông thường nếu policy cho phép. Ghi trigger, incident ID, người kích hoạt, phạm vi, thời hạn quyền, kiểm soát bù và post-use review. Emergency exception không được biến thành cách phát hành thường lệ.

### 9.4. Xử lý bất đồng

Nếu service team cho rằng sẵn sàng nhưng security/data/operations owner phản đối, ghi rõ evidence và tiêu chí đang tranh chấp. Người quyết định cần xác định thẩm quyền, policy và tác động. Không giải quyết bất đồng bằng cách bỏ phiếu hoặc dựa vào chức danh nếu tiêu chí bắt buộc chưa đạt.

## 10. Go/no-go theo từng giai đoạn rollout

### 10.1. Pre-production readiness gate

Trước khi bắt đầu production, kiểm tra mandatory readiness: ownership, access, observability, runbook, capacity, security, backup/recovery và support coverage. Đây là cổng cho phép bắt đầu rollout ở phạm vi đầu tiên.

### 10.2. Canary gate

Sau khi mở cohort nhỏ, quan sát error rate, latency, saturation, dependency, business journey completion và security signal. Chỉ mở rộng nếu metric đạt trong cửa sổ quan sát đủ đại diện và không có blocker mới.

### 10.3. Progressive traffic gates

Ở mỗi mức traffic, đánh giá lại:

- Tải thực tế so với capacity và quota.
- SLI/SLO, error budget burn và latency distribution.
- Queue/backlog và downstream saturation.
- Phân bố lỗi theo region, tenant và cohort.
- Support ticket, customer impact và incident signal.
- Khả năng on-call xử lý và escalation.

Không tự động mở rộng chỉ vì canary đầu tiên thành công nếu cohort tiếp theo có đặc tính tải hoặc dữ liệu khác.

### 10.4. Full rollout và handoff gate

Trước khi hoàn tất rollout/bàn giao, xác nhận toàn bộ scope được phục vụ, các finding có điều kiện đã được đóng hoặc còn trong giới hạn, runbook và ownership đã chuyển giao, dashboard/alert có người nhận và support biết trạng thái. Ghi rõ ai nhận trách nhiệm vận hành sau release.

### 10.5. Re-evaluation trigger

Đánh giá lại nếu rollout kéo dài qua cửa sổ đã duyệt, artifact/config thay đổi, SLI vượt ngưỡng, incident mới xuất hiện, dependency/provider thay đổi hoặc người chịu trách nhiệm không còn sẵn sàng. Re-evaluation có thể chỉ tập trung vào tiêu chí bị ảnh hưởng nhưng phải ghi rationale.

## 11. Ví dụ: quyết định Go/No-go cho Order API

Giả sử Order API chuẩn bị mở production traffic. Dịch vụ có hai region, database, message broker và payment provider. Critical journey là tạo đơn, giữ tồn kho, xác định payment state và phát fulfillment event.

### 11.1. Evidence ban đầu

| Lĩnh vực | Kết quả | Nhận xét |
|---|---|---|
| Ownership/on-call | Pass | Có service owner, primary/secondary và escalation đã thử |
| SLI/SLO | Pass | Journey completion và latency có dashboard, alert có người nhận |
| Capacity | Pass có giới hạn | Load test đạt tải mục tiêu nhưng headroom ở region-b thấp hơn kế hoạch |
| Security/access | Pass | Least privilege, MFA và JIT đã review |
| Backup/restore | Pass | Restore test đạt RPO; business invariant đã đối chiếu |
| Failover | Conditional | Traffic failover đã thử; backlog drain cần thêm thời gian ở tải cao |
| Runbook | Pass | Người trực khác tác giả đã thực hiện tabletop |
| Payment dependency | Pass có guardrail | Timeout, idempotency, circuit breaker và unknown outcome đã kiểm thử |

### 11.2. Xác định quyết định

Không nên kết luận Go cho toàn bộ traffic chỉ dựa vào các mục Pass. Headroom region-b và backlog drain là rủi ro cần xem xét trong scope. Nếu business owner chấp nhận, có thể đề xuất Conditional Go cho canary và traffic giới hạn, giữ tỷ lệ tối đa dưới mức capacity đã xác minh, theo dõi queue age và journey completion, đồng thời hoàn thành load/recovery test trước khi mở rộng.

Nếu policy yêu cầu failover capacity phải đạt ngưỡng tối thiểu trước production, đây là blocker và quyết định phải là No-go cho tới khi có evidence mới. Risk acceptance không được dùng để vượt một điều kiện bắt buộc.

### 11.3. Điều kiện của Conditional Go

- Chỉ mở canary ở region/cohort đã được kiểm tra.
- Không tăng traffic vượt capacity ceiling đã xác nhận.
- Theo dõi queue oldest age, payment unknown outcome và journey completion liên tục.
- Có người trực platform và service trong toàn bộ cửa sổ.
- Pause rollout nếu queue age hoặc saturation vượt threshold.
- Hoàn tất recovery exercise ở tải mục tiêu trước khi mở rộng.
- Conditional approval hết hiệu lực tại thời điểm đã ghi; phải review lại trước giai đoạn tiếp theo.

### 11.4. Ghi quyết định

Biên bản ghi người quyết định, owner, scope, evidence ID, finding được chấp nhận, guardrail, deadline và trigger No-go. Khi recovery test đạt và backlog drain được chứng minh, tổ chức cổng quyết định tiếp theo để mở rộng traffic. Ví dụ cho thấy cùng một dịch vụ có thể nhận Go cho một giai đoạn và No-go cho giai đoạn khác tùy scope và evidence.

## 12. Mẫu decision record và readiness matrix

### 12.1. Mẫu decision record

```yaml
readiness_decision:
  decision_id: <decision-id>
  service: <service-name>
  gate: <pre-production-canary-progressive-rollout-handoff>
  scope:
    version: <artifact-or-release-version>
    environment: production
    regions: <approved-regions>
    traffic_or_cohort: <approved-scope>
  decided_at: <timestamp-with-timezone>
  expires_at: <timestamp-or-review-trigger>
  status: <go-conditional-go-defer-no-go-inconclusive>
  decision_owner: <authorized-role>
  consulted_owners:
    - <service-operations-security-data-business>
  criteria:
    - id: <criterion-id>
      status: <pass-blocker-conditional-improvement-inconclusive-na>
      evidence: <evidence-reference>
      owner: <criterion-owner>
  accepted_risks:
    - risk: <risk-description>
      impact: <impact-and-blast-radius>
      mitigation: <guardrail-or-control>
      owner: <risk-owner>
      due_date: <date>
      approver: <authorized-approver>
  constraints:
    - <scope-or-traffic-limit>
  stop_conditions:
    - <measurable-trigger-and-action>
  next_review:
    trigger: <date-or-event>
    owner: <review-owner>
```

### 12.2. Mẫu readiness matrix

| ID | Lĩnh vực | Tiêu chí | Trạng thái | Evidence | Owner | Blocker/Action |
|---|---|---|---|---|---|---|
| OR-01 | Ownership | Service owner và on-call coverage xác nhận | Pass/Fail | Link/ID | Service owner | Action nếu chưa đạt |
| OR-02 | SLI/SLO | Journey SLI và alert có người nhận | Pass/Fail | Dashboard/test | SRE/Operations | Action nếu chưa đạt |
| OR-03 | Capacity | Tải mục tiêu và headroom được chứng minh | Pass/Conditional | Load report | Platform owner | Giới hạn traffic |
| OR-04 | Security | Access, secret và findings đạt policy | Pass/Blocker | Access review | Security owner | No-go nếu vi phạm |
| OR-05 | Recovery | Restore/failover đạt RTO/RPO và invariant | Pass/Blocker | Exercise report | Data/Platform owner | Khắc phục trước Go |
| OR-06 | Incident | Alert, runbook, role và escalation đã thử | Pass/Fail | Tabletop record | Operations owner | Action/No-go |

Mẫu cần được điều chỉnh theo criticality và policy của tổ chức. Không điền trạng thái Pass nếu evidence chưa được kiểm tra.

## 13. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Decision scope | Gate, version, region, cohort, traffic và expiry | Người tham gia hiểu chính xác quyết định cho phép điều gì |
| Criteria | Mandatory/conditional/improvement criteria và threshold | Review tiêu chí trước khi xem kết quả |
| Ownership | Service, operations, security, data và business owner | Xác nhận người có quyền và người thay thế |
| SLI/SLO | Journey metric, dashboard, alert và error budget | Kiểm tra query, time range và test notification |
| Capacity/dependency | Load report, quota, dependency map và failure test | Đối chiếu tải dự kiến với headroom và degraded mode |
| Security/data | Access review, secret controls, data integrity và policy findings | Owner chuyên môn xác nhận evidence |
| Recovery/release | Rollback, restore, failover/failback và RTO/RPO exercise | Kiểm tra kết quả thực tế và compatibility |
| Incident/runbook | Role, paging, escalation, runbook và tabletop | Người trực khác tác giả thực hiện kịch bản |
| Risk acceptance | Risk owner, impact, mitigation, approver và expiry | Kiểm tra thẩm quyền và điều kiện đóng |
| Decision record | Status, rationale, constraints, stop condition và next review | Tái dựng được vì sao quyết định được đưa ra |
| Follow-up | Action item, owner, due date và acceptance criteria | Kiểm tra tiến độ và bằng chứng đóng finding |

### 13.1. Tiêu chí sẵn sàng

Quy trình go/no-go có thể được xem là sẵn sàng khi:

- Gate, scope và thời điểm quyết định được xác định trước.
- Mandatory, conditional, improvement và N/A criteria được phân loại rõ.
- Mỗi tiêu chí có ngưỡng/acceptance condition và evidence source.
- Evidence đúng scope, còn hiệu lực, có provenance và được bảo vệ.
- Blocker không bị bù trừ bằng điểm tổng hợp hoặc áp lực deadline.
- Người quyết định có thẩm quyền và các owner chuyên môn đã được tham vấn.
- Conditional Go có scope, mitigation, owner, expiry và stop trigger.
- No-go có remediation path và điều kiện mở lại review.
- Rollout có các gate riêng cho canary, progressive traffic và handoff.
- Quyết định được ghi, truyền đạt và có thể audit.
- Có trigger đánh giá lại khi artifact, config, dependency hoặc rủi ro thay đổi.
- Action items được theo dõi đến khi có evidence đóng.

Nếu không thể truy vết từ quyết định tới tiêu chí và evidence, hồ sơ go/no-go chưa đủ để hỗ trợ bàn giao có trách nhiệm.

## 14. Checklist tổ chức cuộc họp go/no-go

### Trước cuộc họp

- [ ] Gate, scope, version và quyết định cần đưa ra đã rõ.
- [ ] Mandatory/conditional criteria được chốt trước.
- [ ] Evidence được gửi trước, có owner và thời điểm tạo.
- [ ] Blocker, Inconclusive và risk acceptance được liệt kê.
- [ ] Đúng người có thẩm quyền và owner chuyên môn tham gia.
- [ ] Có phương án No-go/defer và remediation owner.

### Trong cuộc họp

- [ ] Xác nhận scope và assumptions hiện tại.
- [ ] Review từng blocker và evidence liên quan.
- [ ] Xác minh rủi ro dữ liệu, security và business impact.
- [ ] Xem xét điều kiện canary/traffic limit và stop trigger.
- [ ] Phân biệt fact, assumption và risk acceptance.
- [ ] Ghi rationale và bất đồng chưa giải quyết.
- [ ] Người có thẩm quyền công bố quyết định rõ ràng.

### Sau cuộc họp

- [ ] Decision record có status, scope, approver và timestamp.
- [ ] Conditional constraints/expiry được thông báo tới người thực hiện.
- [ ] No-go findings có owner, deadline và evidence cần bổ sung.
- [ ] Action item được theo dõi và có tiêu chí đóng.
- [ ] Rollout/on-call/support nhận được hướng dẫn phù hợp.
- [ ] Có trigger và owner cho lần đánh giá tiếp theo.

## 15. Những sai lầm thường gặp

**Đặt tiêu chí sau khi đã biết kết quả.** Điều này tạo thiên lệch xác nhận và hợp thức hóa quyết định mong muốn. Chốt mandatory criteria và ngưỡng trước khi review evidence.

**Dùng tỷ lệ Pass tổng thể để bỏ qua blocker.** Một lỗi bảo mật hoặc backup không restore được không thể bù bằng nhiều mục documentation đã hoàn thành. Đánh giá blocker riêng.

**Coi thiếu evidence là Pass.** Không có alert event hoặc restore report không chứng minh hệ thống hoạt động. Phân loại Inconclusive và bổ sung kiểm tra.

**Conditional Go không có thời hạn.** Ngoại lệ trở thành trạng thái thường trực. Ghi expiry, owner, guardrail và trigger dừng.

**Không giới hạn scope của Go.** Canary thành công bị hiểu nhầm là có thể mở toàn bộ traffic. Ghi rõ cohort, region, feature và traffic ceiling.

**Người đề xuất tự chấp nhận mọi rủi ro.** Quyết định có thể vượt thẩm quyền hoặc bỏ qua owner chuyên môn. Dùng authority matrix và approval đúng policy.

**Dùng risk score thay cho policy.** Điểm rủi ro thấp không cho phép bỏ qua kiểm soát bắt buộc. Phân biệt risk acceptance với compliance/security gate.

**Chỉ review tài liệu, không kiểm tra thực tế.** Runbook, alert và backup có thể tồn tại nhưng không hoạt động. Yêu cầu diễn tập hoặc tái hiện evidence phù hợp.

**Không đánh giá lại khi điều kiện thay đổi.** Artifact, config, dependency hoặc traffic thay đổi làm quyết định cũ mất hiệu lực. Đặt re-evaluation trigger.

**No-go không có đường khắc phục.** Đội không biết cần làm gì để mở lại quyết định. Gắn blocker với owner, deadline và acceptance evidence.

**Không truyền đạt quyết định cho đội vận hành.** Release team có thể tiếp tục mở traffic dù điều kiện chưa đạt. Công bố scope, hạn chế và stop condition tới đúng người.

## 16. Duy trì kỷ luật quyết định trong vòng đời dịch vụ

Go/no-go không chỉ diễn ra một lần trước ngày launch. Dịch vụ có thể cần quyết định lại khi mở region mới, thay database, thay provider, tăng traffic, bật chức năng nhạy cảm, đổi ownership hoặc kết thúc degraded mode. Mỗi thay đổi có thể làm thay đổi criticality, dependency, capacity, recovery path và rủi ro. Service owner cần duy trì bộ tiêu chí và trigger đánh giá lại theo vòng đời.

Sau mỗi release hoặc incident, xem lại tiêu chí nào đã dự báo đúng, tiêu chí nào quá rộng, evidence nào stale và blocker nào bị phát hiện muộn. Nếu Conditional Go thường xuyên kéo dài, cần cải thiện quy trình hoặc thiết kế hệ thống thay vì tiếp tục gia hạn ngoại lệ. Theo dõi thời gian đóng finding, số lần rollback, số decision reversal và tỷ lệ evidence phải làm lại để tìm điểm yếu trong readiness process.

Lưu decision record cùng release/change/incident record để có thể tái dựng lý do. Giữ version của criteria, evidence reference, người tham gia, rationale, risk acceptance và scope. Khi policy hoặc SLO thay đổi, cập nhật mẫu và hướng dẫn; không để nhiều nhóm dùng các định nghĩa Pass/Blocker khác nhau cho cùng một loại dịch vụ.

Service owner chịu trách nhiệm tổng thể về readiness; operations/SRE xác nhận khả năng trực và phục hồi; platform owner xác nhận capacity/hạ tầng; security/data owner xác nhận các kiểm soát thuộc phạm vi của họ; business owner chấp nhận tác động và degraded mode; release/change owner thực hiện đúng scope đã duyệt; người có thẩm quyền ra quyết định cuối cùng theo policy. Mỗi vai trò cần người thay thế và đường escalation.

Một quyết định go/no-go đáng tin cậy phải trả lời được ba câu hỏi: đang cho phép hành động nào trong phạm vi nào, bằng chứng nào chứng minh điều kiện đã đạt, và ai chịu trách nhiệm nếu điều kiện thay đổi. Khi tiêu chí được đặt trước, blocker được xử lý riêng, ngoại lệ có giới hạn và quyết định được ghi lại, đội ngũ có thể triển khai hoặc dừng đúng lúc dựa trên bằng chứng thay vì áp lực thời gian.
