# Diễn tập lỗi phụ thuộc, cảnh báo, tiếp nhận và giảm tác động

Một dịch vụ có thể được thiết kế với nhiều dependency, retry, timeout, circuit breaker và dashboard, nhưng khi một dependency thực sự suy giảm, các lớp bảo vệ có thể không phối hợp như dự kiến. Request timeout có thể tạo retry storm; queue tăng nhanh; alert phát nhưng không đến đúng on-call; người tiếp nhận không biết mức độ ảnh hưởng; các nhóm cùng lúc thay đổi cấu hình; hoặc mitigation ở một service làm tải dồn sang dependency khác. Diễn tập giúp nhóm quan sát các tương tác này trong một tình huống có kiểm soát trước khi chúng xảy ra trong production.

**Diễn tập lỗi dependency, cảnh báo, tiếp nhận và giảm tác động** là bài tập có kịch bản để kiểm tra khả năng phát hiện sự suy giảm của thành phần phụ thuộc, định tuyến cảnh báo, tiếp nhận và phân loại sự kiện, phối hợp các nhóm, chọn biện pháp giảm tác động an toàn, xác minh kết quả và khôi phục hoạt động bình thường. Bài tập có thể dùng tabletop, simulation, fault injection trong môi trường thử nghiệm hoặc một canary được phê duyệt. Phương pháp phải phù hợp với rủi ro và failure domain của dịch vụ.

Một exercise tốt không chỉ chứng minh alert có thể firing hoặc một operator biết chạy lệnh. Nó kiểm tra toàn bộ chuỗi: dependency suy giảm → tín hiệu xuất hiện → alert được gửi → người trực acknowledge → incident được phân loại → blast radius được xác định → mitigation được chọn → kết quả được xác minh → stakeholder được cập nhật → hệ thống trở về trạng thái ổn định.

Trong Operational Readiness Review (ORR), kết quả diễn tập là bằng chứng về khả năng ứng phó. Cần ghi rõ scenario, assumptions, phạm vi, safety controls, expected/observed behavior, thời gian từng bước, evidence, giới hạn và action item. Một tabletop thành công không tự chứng minh fault injection production an toàn; một alert test thành công không chứng minh toàn bộ incident response đã sẵn sàng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, diễn tập này giúp kiểm tra dependency map, SLI/SLO, alerting, on-call, incident command, runbook, capacity, degraded mode và handover. Mục tiêu là giảm thời gian phát hiện và điều phối, bảo vệ business journey, đồng thời tránh mitigation gây thêm lỗi.

## 1. Mục tiêu và kết quả cần chứng minh

Một bài diễn tập có thể đặt ra các mục tiêu:
- Xác định dependency quan trọng và failure mode có thể ảnh hưởng dịch vụ.
- Kiểm tra tín hiệu phát hiện degradation trước khi business impact lan rộng.
- Xác minh alert rule, routing, acknowledgment và escalation.
- Kiểm tra người nhận có thể tìm dashboard, log, trace và runbook.
- Đo thời gian từ detection đến incident intake.
- Kiểm tra severity, ownership và incident command.
- Thực hành xác định blast radius và customer impact.
- Chọn mitigation phù hợp với failure mode và risk.
- Xác minh mitigation có hiệu lực và không gây side effect mới.
- Kiểm tra communication, status update và handover.
- Xác định telemetry, tooling, quyền hoặc runbook gap.
- Tạo action có owner, due date và retest criteria.

Trước bài tập, ghi rõ kết quả nào sẽ được xem là đạt. Ví dụ: alert P1 đến primary on-call trong thời gian mục tiêu; người trực xác định dependency và affected journey; incident commander được chỉ định; mitigation giảm error rate mà không làm queue hoặc downstream latency vượt guardrail; business owner nhận được status update.

## 2. Phân biệt các loại diễn tập

| Loại | Cách thực hiện | Điều có thể kiểm tra | Giới hạn chính |
|---|---|---|---|
| Tabletop | Thảo luận tình huống và quyết định | Vai trò, decision, communication, escalation | Không chứng minh tooling hoạt động |
| Walkthrough | Đi qua runbook theo từng bước | Tính rõ ràng, precondition, ownership | Không chứng minh thao tác thực thi được |
| Alert test | Tạo tín hiệu test và kiểm tra routing | Rule, notification, acknowledgment | Không kiểm tra toàn bộ dependency response |
| Simulation | Mô phỏng trạng thái và inject event | Phối hợp, timeline, decision | Phụ thuộc độ trung thực của mô hình |
| Fault injection | Tạo lỗi có kiểm soát | Retry, timeout, fallback, resilience | Có thể gây impact nếu scope không an toàn |
| Game day | Diễn tập liên chức năng theo kịch bản | Hệ thống và con người cùng phản ứng | Cần điều phối và guardrail chặt |
| Production canary exercise | Thử nghiệm nhỏ trên production theo phê duyệt | Hành vi thật dưới traffic thật | Chỉ dùng khi risk và rollback được kiểm soát |

Không có một loại exercise phù hợp cho mọi mục tiêu. Nếu cần kiểm tra notification routing, alert test có thể đủ. Nếu cần kiểm tra queue backlog và downstream saturation, cần scenario có mô hình hoặc fault injection phù hợp. Nếu cần xác minh incident command và business communication, tabletop có thể tạo giá trị mà không cần thay đổi hệ thống.

## 3. Xác định phạm vi và service context

Trước khi thiết kế scenario, xác định:
- Service ID, business capability và criticality.
- Environment và region.
- Release/configuration version.
- Dependency trực tiếp và gián tiếp.
- Data flow và transaction path.
- SLI/SLO và error budget.
- RTO/RPO nếu liên quan.
- Alert catalog và on-call route.
- Runbook và degraded mode.
- Service owner, dependency owner và business owner.
- Các thay đổi hoặc incident gần đây có liên quan.

Phạm vi phải đủ cụ thể để biết phần nào được tác động và phần nào chỉ mô phỏng. Nếu bài tập dùng payment provider sandbox, không được suy ra payment production đã được kiểm chứng. Nếu exercise chỉ mô phỏng broker failure, ghi rõ consumer và downstream không thực sự bị tác động.

## 4. Lập dependency map phục vụ diễn tập

Dependency map nên thể hiện:
- Caller và callee.
- Sync API hay async messaging.
- Criticality và business journey phụ thuộc.
- Timeout, retry, circuit breaker và bulkhead.
- Queue/topic và consumer.
- DNS, network, TLS và identity.
- Database, cache, object storage.
- Vendor/managed service.
- Region/zone và shared failure domain.
- Owner, support route và status source.

Ví dụ luồng đặt hàng có thể phụ thuộc identity, catalog, inventory, payment, order database, message broker, notification và shipping. Mỗi dependency có failure mode và tác động khác nhau. Không chỉ liệt kê tên service; cần biết nếu nó lỗi thì request bị fail, chậm, queue lại, chuyển degraded mode hay có thể tiếp tục.

## 5. Chọn dependency và failure mode

Ưu tiên scenario dựa trên:
- Business impact nếu dependency unavailable.
- Khả năng và tần suất degradation.
- Lịch sử incident/near miss.
- Mức độ tập trung của dependency.
- Khả năng phát hiện hiện tại.
- Độ khó mitigation và recovery.
- Blast radius qua nhiều service.
- Rủi ro data integrity hoặc duplicate.
- Vendor support và service commitment.
- RTO/RPO và SLO.

Các failure mode thường gặp:
- Hard outage: dependency không phản hồi.
- Partial outage: một phần request hoặc region lỗi.
- Slow response: latency vượt timeout.
- Intermittent failure: lỗi theo tỷ lệ hoặc thời điểm.
- Capacity exhaustion: quota, connection hoặc throughput cạn.
- Throttling/rate limiting.
- Authentication/authorization failure.
- DNS/TLS/certificate failure.
- Data corruption hoặc stale data.
- Queue/broker unavailable.
- Consumer lag hoặc poison message.
- Control-plane/API failure.
- Vendor maintenance hoặc regional degradation.

Một scenario nên tập trung vào một failure mode chính, sau đó có thể thêm inject phụ để kiểm tra tương tác. Quá nhiều lỗi cùng lúc khiến nhóm khó xác định nguyên nhân của kết quả.

## 6. Chọn scenario theo business journey

Một dependency chỉ quan trọng trong ngữ cảnh luồng nghiệp vụ mà nó hỗ trợ. Xác định:
- Journey bị ảnh hưởng.
- Các bước có thể tiếp tục.
- Các bước phải fail closed.
- Các bước có thể dùng fallback.
- Data consistency cần giữ.
- Customer-visible behavior.
- Workaround được business chấp nhận.
- Điều kiện phục hồi đầy đủ.

Ví dụ: nếu notification provider lỗi, đơn hàng có thể vẫn được tạo nhưng thông báo được giữ trong queue. Nếu payment provider lỗi, hệ thống có thể không xác nhận đơn trả tiền; không được tự giả định thanh toán đã thành công. Nếu inventory service lỗi, có thể chuyển sang read-only hoặc chặn checkout để tránh oversell.

## 7. Viết giả thuyết và learning objective

Scenario nên bắt đầu từ giả thuyết có thể kiểm chứng:
- "Nếu payment dependency tăng latency, timeout và circuit breaker có ngăn retry storm không?"
- "Nếu broker không nhận message, alert có phát hiện backlog age trước business deadline không?"
- "Nếu vendor API trả 429, hệ thống có tôn trọng Retry-After và giới hạn concurrency không?"
- "Nếu alert route chính lỗi, secondary on-call có nhận escalation không?"
- "Nếu mitigation chuyển service sang degraded mode, UI/API có thông báo đúng không?"

Learning objective phải cụ thể và có thể quan sát. "Cải thiện resilience" quá rộng. Tách thành các câu hỏi về behavior, detection, decision, response và recovery.

## 8. Xác định expected behavior trước khi chạy

Với mỗi inject, ghi:
- Tín hiệu kỹ thuật dự kiến.
- Tác động nghiệp vụ dự kiến.
- Alert cần firing.
- Người nhận cần được thông báo.
- Hành động đầu tiên an toàn.
- Mitigation được phép.
- Hành động bị cấm.
- Điều kiện dừng.
- Điều kiện recovery.
- Evidence cần lưu.

Expected behavior phải phản ánh architecture và policy thật. Nếu service được thiết kế để fail closed, không đánh giá là thất bại vì giao dịch bị từ chối an toàn; cần đánh giá liệu error message, alert và customer communication có đúng hay không.

## 9. Thiết kế exercise timeline và inject

Một timeline thường có:
1. Briefing, scope và safety confirmation.
2. Baseline observation.
3. Inject ban đầu.
4. Tín hiệu degradation.
5. Alert firing.
6. Incident intake và acknowledgment.
7. Tăng độ phức tạp hoặc cung cấp thêm clue.
8. Decision và mitigation.
9. Validation sau mitigation.
10. Recovery/rollback.
11. Debrief và evidence review.

Inject có thể là:
- Dependency latency tăng.
- Một region trả lỗi.
- DNS resolution thất bại.
- Certificate sắp hết hạn hoặc trust lỗi.
- Queue ingress tiếp tục nhưng consumer dừng.
- Alert notification integration không hoạt động.
- Vendor status page báo degradation.
- Dashboard bị thiếu telemetry.
- Primary on-call không acknowledge.
- Mitigation đầu tiên không hiệu quả.

Facilitator cần chuẩn bị inject theo thời gian và điều kiện, tránh cung cấp clue chỉ để người tham gia đoán đúng. Nếu nhóm không phát hiện, ghi lại như finding.

## 10. Vai trò trong exercise

Các vai trò phổ biến:
- Exercise lead: chịu trách nhiệm mục tiêu, scope và kết quả.
- Facilitator/controller: phát inject và kiểm soát tiến trình.
- Observer/scribe: ghi timeline, quyết định và evidence.
- Incident commander: điều phối incident response.
- Primary/secondary on-call: nhận và triage alert.
- Service owner: chịu trách nhiệm service impact và readiness.
- Dependency owner: cung cấp thông tin về dependency.
- SRE/operations: phân tích telemetry và mitigation.
- Security/data owner: tham gia khi có rủi ro liên quan.
- Business representative: xác nhận impact và workaround.
- Safety officer: theo dõi guardrail, stop condition.
- Vendor liaison: liên hệ provider theo kênh đã xác minh.

Trong exercise nhỏ, một người có thể giữ nhiều vai trò nhưng controller không nên đồng thời dẫn dắt quyết định của người tham gia. Người quan sát cần ghi lại điều đã xảy ra, không chỉ ghi kết luận cuối.

## 11. Rules of engagement và safety boundary

Trước exercise, thống nhất:
- Scope service, environment, region và tenant.
- Thành phần được phép tác động.
- Thành phần chỉ được mô phỏng.
- Traffic/test data được dùng.
- Thời gian và cửa sổ exercise.
- Người có quyền start/stop.
- Safety contact và incident bridge.
- Stop condition.
- Rollback method.
- Customer/vendor notification nếu cần.
- Cách nhận biết exercise traffic.
- Điều kiện chuyển thành incident thật.

Nếu có dấu hiệu impact ngoài scope, exercise phải dừng và chuyển sang incident handling. Không tiếp tục inject chỉ để hoàn thành bài tập khi hệ thống thực đang bị ảnh hưởng.

## 12. Chọn môi trường và mức độ thực tế

Có thể chọn:
- Local/dev environment: an toàn, nhưng ít đại diện dependency thật.
- Integration/staging: phù hợp kiểm tra contract và routing trong điều kiện gần production.
- Pre-production mirror: kiểm tra topology và config gần thực tế.
- Production simulation/tabletop: kiểm tra người và process, không inject hệ thống.
- Production canary: chỉ dùng với phê duyệt, scope hẹp và rollback rõ.

Ghi sai khác giữa môi trường exercise và production: traffic, data volume, topology, provider, IAM, network policy, quota, alert route và on-call coverage. Kết quả chỉ áp dụng trong phạm vi được kiểm chứng.

## 13. Baseline trước khi inject

Trước khi bắt đầu, lưu:
- Request rate và traffic mix.
- Error rate và latency percentiles.
- Dependency latency/error.
- CPU, memory, connection pool và network.
- Queue depth, oldest age, ingress/egress và consumer lag.
- Cache hit ratio.
- Database query/lock/replication.
- SLI/SLO và error budget state.
- Alert status và telemetry freshness.
- Deployment/configuration version.

Baseline giúp so sánh trước/sau và phát hiện side effect. Nếu baseline đã bất thường, exercise có thể tạo kết quả sai lệch; facilitator cần hoãn hoặc điều chỉnh scope.

## 14. Kiểm tra alert design trước exercise

Alert nên có:
- Metric hoặc event rõ ràng.
- Threshold và evaluation window.
- Severity gắn với impact.
- Service/environment/region labels.
- Owner và route.
- Runbook link.
- Suppression/maintenance behavior.
- No-data handling.
- Deduplication/grouping.
- Escalation policy.
- Test method.

Alert threshold cần cân bằng giữa phát hiện sớm và noise. Một threshold thấp có thể tạo alert storm; một threshold quá cao có thể bỏ lỡ degradation cho đến khi SLO đã bị vi phạm.

## 15. Phân biệt symptom alert và dependency alert

Symptom alert cho biết dịch vụ hoặc business journey đang bị ảnh hưởng, ví dụ checkout success giảm. Dependency alert cho biết thành phần phụ thuộc đang suy giảm, ví dụ payment API latency tăng.

Cả hai loại có vai trò:
- Symptom alert xác định impact người dùng.
- Dependency alert hỗ trợ khoanh vùng nguyên nhân.
- Saturation alert cảnh báo nguy cơ trước khi impact xảy ra.
- Business alert thể hiện giao dịch hoặc outcome quan trọng.

Không chỉ dựa vào dependency health. Một dependency có thể báo healthy nhưng business journey vẫn fail do data, authorization hoặc contract issue. Ngược lại, dependency alert có thể firing mà caller đã fallback thành công; cần đánh giá impact thực tế.

## 16. Alert signal quality và actionable context

Alert phải giúp người nhận trả lời:
- Điều gì đang sai?
- Service và environment nào bị ảnh hưởng?
- Bắt đầu khi nào?
- Severity và business impact là gì?
- Metric hiện tại so với threshold ra sao?
- Dependency nào liên quan?
- Dashboard và runbook ở đâu?
- Ai đang sở hữu?
- Điều kiện nào cần escalation?
- Có maintenance hoặc known issue không?

Một alert chỉ ghi "High latency" buộc on-call phải tự tìm service và ngữ cảnh. Một alert tốt đính kèm labels, query, runbook và owner đã xác minh.

## 17. Kiểm tra notification delivery

Không dừng ở trạng thái alert firing. Kiểm tra:
- Alert manager nhận event.
- Grouping/deduplication đúng.
- Integration gửi notification.
- Primary on-call nhận được.
- Acknowledgment được ghi.
- Không acknowledge thì escalation chạy.
- Secondary route hoạt động.
- Maintenance suppression đúng phạm vi.
- Notification có link/context đủ dùng.
- Delivery failure được phát hiện.

Dùng test receiver hoặc alert test an toàn. Không spam pager hoặc gửi thông báo giả cho customer. Ghi timestamp từng hop để đo end-to-end notification latency.

## 18. Kiểm tra alert fatigue và noise

Exercise có thể kiểm tra:
- Một dependency tạo hàng trăm alert con.
- Nhiều service cùng alert do shared dependency.
- Alert trùng lặp qua nhiều channel.
- Flapping threshold.
- Alert không có runbook.
- Alert không có owner.
- No-data bị bỏ qua.
- Maintenance suppression quá rộng.
- Alert severity không phản ánh impact.

Người trực cần biết nhóm alert theo incident, nhận diện symptom chính và tránh xử lý từng alert riêng lẻ. Tuy nhiên, deduplication không được che mất các tín hiệu độc lập có thể cho thấy blast radius rộng hơn.

## 19. Incident intake và acknowledgment

Khi alert đến, quy trình intake cần xác định:
- Ai nhận alert?
- Có acknowledge trong thời gian mục tiêu không?
- Có tạo hoặc cập nhật incident record không?
- Severity được xác định theo tiêu chí nào?
- Có incident commander chưa?
- Ai đang làm triage?
- Có thông tin customer/business impact không?
- Có incident bridge hoặc channel không?
- Next update time là khi nào?

Acknowledge không đồng nghĩa incident đã được xử lý. Người nhận cần xác nhận ownership và hành động tiếp theo. Nếu primary không phản hồi, escalation phải chuyển sang secondary hoặc incident manager theo policy.

## 20. Phân loại severity theo impact

Severity nên dựa trên:
- Số lượng user/tenant bị ảnh hưởng.
- Business journey bị gián đoạn.
- Data loss/corruption risk.
- Security/safety impact.
- SLO/error budget burn.
- Workaround availability.
- Dependency blast radius.
- Thời gian kéo dài và khả năng phục hồi.

Không phân loại chỉ theo CPU hoặc một dependency health status. Một lỗi payment có thể critical dù CPU thấp; một dependency phụ trợ có thể unavailable mà business service vẫn hoạt động bình thường.

## 21. Xác định blast radius

Triage cần tìm:
- Service/endpoint nào lỗi.
- Region/zone nào bị ảnh hưởng.
- Tenant/user segment nào.
- Request type hoặc business journey nào.
- Dependency và downstream nào.
- Dữ liệu hoặc giao dịch nào có thể bị ảnh hưởng.
- Từ thời điểm nào.
- Có thể lan sang service khác không.
- Fallback/degraded mode đang hoạt động không.

Dùng metric, trace, logs, topology và business telemetry. Không suy ra blast radius chỉ từ một dashboard tổng hợp. Nếu chưa rõ, ghi phạm vi ước tính và confidence.

## 22. Kiểm tra dependency failure behavior

Với mỗi dependency, kiểm tra behavior khi:
- Timeout.
- Connection refused/reset.
- HTTP 5xx.
- HTTP 429/throttling.
- Slow response.
- Partial response.
- Authentication failure.
- DNS/TLS failure.
- Empty/stale data.
- Schema/contract mismatch.
- Quota exhaustion.
- Regional failover.

Quan sát caller có retry, fallback, fail closed, queue request hay trả lỗi. Kiểm tra response có giữ business invariant không. Một fallback có thể giữ availability nhưng trả dữ liệu stale; cần xác định stale tolerance.

## 23. Timeout và deadline propagation

Timeout cần phù hợp với end-to-end deadline. Nếu caller timeout sau 2 giây nhưng downstream retry thêm 3 lần, tổng thời gian và resource usage có thể vượt mục tiêu.

Kiểm tra:
- Timeout từng hop.
- Overall request deadline.
- Connection timeout và read timeout.
- Retry budget.
- Queue processing deadline.
- Cancellation propagation.
- Client disconnect handling.
- Deadline context qua async job.
- Timeout metrics và trace annotation.

Timeout quá dài giữ connection/thread và làm cạn capacity. Timeout quá ngắn tạo false failure và retry. Exercise nên ghi observed latency và resource effect để xác định cấu hình phù hợp.

## 24. Retry, backoff và retry storm

Kiểm tra:
- Chỉ retry lỗi có thể phục hồi.
- Exponential backoff và jitter.
- Max attempts và total retry budget.
- Idempotency.
- Retry ở một layer hay nhiều layer.
- Retry-After khi provider hỗ trợ.
- Queue retry và DLQ.
- Cancellation khi request hết deadline.
- Retry metric và alert.
- Behavior khi dependency phục hồi.

Nhiều layer cùng retry có thể nhân tải theo cấp số nhân. Khi dependency đã quá tải, retry storm làm outage kéo dài. Mitigation có thể giảm concurrency, tạm ngừng retry hoặc queue công việc, nhưng cần tránh mất transaction.

## 25. Circuit breaker và bulkhead

Circuit breaker có thể ngăn caller tiếp tục gửi request đến dependency đang lỗi. Kiểm tra:
- Threshold và rolling window.
- Open/half-open/closed transition.
- Probe behavior.
- Cooldown.
- Alert và metric.
- Fallback behavior.
- Per-dependency isolation.
- Circuit reset sau recovery.
- Không có retry vòng ngoài vô hạn.

Bulkhead giới hạn resource dành cho từng dependency hoặc workload. Kiểm tra connection pool, thread pool, queue và concurrency isolation. Một dependency lỗi không nên chiếm hết tài nguyên khiến service không xử lý được request độc lập.

## 26. Queue, backlog và asynchronous processing

Khi dependency hoặc consumer lỗi:
- Producer có tiếp tục publish không?
- Queue có giới hạn capacity không?
- Oldest message age có được đo không?
- Consumer lag có alert không?
- Retry có tạo duplicate không?
- Poison message có đi DLQ không?
- Backlog drain rate có đủ không?
- Downstream có chịu được burst sau recovery không?
- Ordering có cần bảo toàn không?
- Expired message được xử lý thế nào?

Queue có thể hấp thụ outage ngắn nhưng không tạo capacity vô hạn. Khi backlog tăng, cần đánh giá storage, deadline, data retention và business priority. Không tăng consumer concurrency nếu downstream đã bão hòa.

## 27. Rate limit và provider throttling

Khi vendor trả 429 hoặc quota exhausted:
- Tôn trọng Retry-After.
- Giới hạn concurrency.
- Áp dụng token bucket hoặc rate limiter.
- Phân bổ quota theo tenant/priority.
- Queue request khi phù hợp.
- Trả response/degraded message rõ ràng.
- Theo dõi quota và remaining capacity.
- Tránh retry ngay lập tức.
- Liên hệ vendor theo support route.

Không bypass rate limit bằng cách tạo nhiều credential hoặc endpoint nếu chưa được provider cho phép. Điều đó có thể làm tình hình xấu hơn hoặc vi phạm contract.

## 28. Data correctness trong degraded mode

Nếu dependency trả stale/partial data:
- Xác định source of truth.
- Định nghĩa freshness tolerance.
- Kiểm tra version/sequence.
- Chặn write khi không thể đảm bảo consistency.
- Ghi provenance của fallback data.
- Tránh dùng cache cũ cho quyết định không thể đảo ngược.
- Reconcile sau khi dependency phục hồi.
- Theo dõi missing/duplicate event.
- Có customer communication phù hợp.

Availability không được đạt bằng cách âm thầm trả dữ liệu sai. Với payment, inventory hoặc entitlement, cần bảo vệ business invariant và ghi rõ khi nào phải fail closed.

## 29. DNS, network và TLS failure

Exercise có thể mô phỏng:
- DNS resolution fail hoặc trả endpoint cũ.
- Resolver cache không đồng nhất.
- Route/firewall chặn egress.
- Connection reset.
- TLS certificate expired hoặc hostname mismatch.
- mTLS trust chain lỗi.
- Network packet loss/latency.
- NAT/connection exhaustion.

Triage cần kiểm tra từ caller đến dependency, bao gồm resolver, route, firewall, proxy và certificate. Một lệnh curl từ máy operator không nhất thiết phản ánh network path của workload. Chỉ chạy test trong phạm vi đã phê duyệt.

## 30. Authentication và authorization failure

Dependency có thể reachable nhưng request bị từ chối do:
- Token expired.
- Audience/scope sai.
- Secret rotation chưa đồng bộ.
- Certificate hết hạn.
- Clock skew.
- IAM policy thay đổi.
- Service account bị disable.
- Provider key revoked.

Kiểm tra status code, identity metadata và audit log mà không log secret. Không xử lý bằng cách cấp quyền rộng hơn hoặc tắt authorization. Mitigation có thể là khôi phục credential hợp lệ, rollback rotation hoặc chuyển sang identity path đã được phê duyệt.

## 31. Shared dependency và correlated failure

Một dependency dùng chung có thể làm nhiều service lỗi đồng thời. Ví dụ identity provider, DNS, KMS, database cluster, broker hoặc network control plane.

Exercise cần kiểm tra:
- Ai phát hiện blast radius rộng?
- Có một incident chung hay nhiều incident riêng?
- Dependency owner được gọi như thế nào?
- Incident commander điều phối ra sao?
- Có ưu tiên business journey nào?
- Có capacity/priority isolation?
- Có status update thống nhất?
- Có nguy cơ mitigation ở service này làm tăng tải ở service khác?

Shared dependency map giúp tránh nhiều team cùng thực hiện mitigation xung đột. Một incident chung cần một nguồn status và owner điều phối rõ ràng.

## 32. Chọn mitigation theo failure mode

Mitigation cần dựa trên nguyên nhân/điều kiện đã có bằng chứng và mục tiêu giảm tác động.

Các nhóm biện pháp:
- Traffic shaping hoặc rate limiting.
- Disable non-critical feature.
- Circuit breaker hoặc fallback.
- Read-only/degraded mode.
- Queue và defer processing.
- Reduce concurrency.
- Route sang healthy region/provider.
- Cache hoặc serve stale data trong giới hạn.
- Block unsafe transaction.
- Rollback release/configuration.
- Isolate faulty dependency path.
- Manual business workaround đã được phê duyệt.

Không chọn mitigation chỉ vì quen thuộc. Restart, scale, failover hoặc purge có thể làm mất evidence hoặc tăng impact nếu dùng sai thời điểm.

## 33. Mitigation decision matrix

| Failure mode | Mitigation có thể xem xét | Rủi ro cần kiểm tra |
|---|---|---|
| Dependency latency | Timeout budget, circuit breaker, reduced concurrency | Request drop, stale result |
| Provider 429 | Rate limit, queue, honor Retry-After | Backlog và deadline |
| Broker unavailable | Persist locally hoặc pause producer theo thiết kế | Data loss/duplicate |
| Consumer lag | Prioritize queue, controlled scale | Downstream saturation |
| DNS failure | Verified alternate resolver/endpoint | Stale routing, TLS mismatch |
| Identity outage | Approved cached session/degraded path | Unauthorized access |
| Database saturation | Shed non-critical load, read-only mode | Lost write availability |
| Vendor outage | Fallback/provider switch nếu đã kiểm thử | Data consistency, contract |
| Alert route failure | Secondary route/incident bridge | Notification gap |
| Bad deployment | Rollback/feature flag | Schema/config compatibility |

Ma trận chỉ gợi ý hướng xem xét. Runbook và service-specific design quyết định hành động được phép.

## 34. Ưu tiên mitigation theo business impact

Khi nhiều chức năng cùng suy giảm, ưu tiên dựa trên:
- Safety và security.
- Data integrity.
- Critical business journey.
- Customer impact.
- Contract/regulatory obligation.
- SLO/error budget.
- Dependency recovery estimate.
- Available workaround.
- Resource contention.

Ví dụ có thể giữ login và order lookup nhưng tạm dừng recommendation hoặc reporting. Không được để chức năng phụ trợ tiêu thụ tài nguyên khiến giao dịch trọng yếu thất bại.

Business owner cần tham gia khi mitigation làm thay đổi chức năng hoặc cam kết khách hàng.

## 35. Kiểm soát side effect của mitigation

Trước khi thực hiện, đánh giá:
- Có mất hoặc duplicate transaction không?
- Có tạo data inconsistency không?
- Có chuyển tải sang dependency khác không?
- Có làm tăng queue/backlog không?
- Có mở rộng quyền truy cập không?
- Có bỏ qua security control không?
- Có ảnh hưởng tenant khác không?
- Có làm mất audit/evidence không?
- Có thể rollback không?
- Cần thông báo ai?

Mỗi mitigation cần expected outcome, guardrail, stop condition và validation. Nếu không thể xác định side effect, giữ ở mức đề xuất và escalate.

## 36. Traffic shedding và load shedding

Khi service hoặc dependency quá tải, có thể giảm tải bằng:
- Reject low-priority requests.
- Rate limit theo tenant/route.
- Disable non-critical feature.
- Queue work có thể trì hoãn.
- Shed background workload.
- Giảm concurrency.
- Cache response an toàn.
- Chuyển sang read-only.

Cần định nghĩa priority và customer-visible response. Không để load shedding loại bỏ health/administrative path cần cho recovery. Đo tác động đến error rate, queue age, latency và business success.

## 37. Degraded mode và fallback

Degraded mode cần xác định:
- Chức năng nào còn hoạt động.
- Chức năng nào bị tắt.
- Dữ liệu nào có thể stale.
- Hành động nào bị chặn.
- Customer messaging.
- SLO áp dụng trong trạng thái này.
- Owner và thời hạn.
- Exit criteria.
- Reconciliation sau phục hồi.

Fallback cần có giới hạn rõ. Nếu cache fallback có thể trả dữ liệu cũ, cần freshness threshold. Nếu provider fallback thay thế, cần đảm bảo contract và idempotency. Không dùng fallback chưa kiểm thử cho giao dịch không thể đảo ngược.

## 38. Failover và routing change

Failover có thể giảm impact nếu vùng thay thế sẵn sàng, nhưng cũng có thể tạo split-brain, stale data hoặc dependency mismatch.

Trước khi failover:
- Xác định failure domain.
- Kiểm tra health và capacity vùng đích.
- Xác minh data replication/consistency.
- Kiểm tra DNS/routing/TLS.
- Kiểm tra KMS/identity/secret.
- Xác định write authority và fencing.
- Xác nhận runbook và approval.
- Xác định rollback/failback criteria.

Không failover chỉ vì một dashboard đỏ. Cần đánh giá liệu lỗi có nằm trong vùng hiện tại hay là shared dependency mà failover không giải quyết được.

## 39. Incident command và coordination

Incident commander cần:
- Xác định incident objective.
- Phân vai technical lead, communications lead và scribe.
- Duy trì timeline và decision log.
- Phân công investigation theo dependency.
- Quản lý mitigation approval.
- Theo dõi customer impact.
- Đặt next update time.
- Điều phối vendor và cross-team.
- Xác định escalation và stop condition.
- Tuyên bố recovery/stabilization theo evidence.

Tránh nhiều operator cùng thay đổi cấu hình mà không có command channel. Mỗi action cần owner và trạng thái. Incident commander không nhất thiết là người thực hiện kỹ thuật.

## 40. Communication trong exercise và incident

Status update nên gồm:
- Incident ID và severity.
- Service/region bị ảnh hưởng.
- Symptom và business impact.
- Thời điểm bắt đầu/được phát hiện.
- Điều đã xác minh.
- Điều còn chưa rõ.
- Mitigation đang thực hiện.
- Workaround/customer action.
- Rủi ro hoặc chức năng bị giới hạn.
- Next update time.
- Owner/contact.

Không đưa hypothesis thành fact. Không hứa thời gian phục hồi nếu chưa có cơ sở. Trong exercise, phân biệt rõ thông điệp mô phỏng và thông báo thật để tránh gây hoang mang.

## 41. Vendor escalation

Khi dependency thuộc vendor:
- Dùng support entitlement và contact đã xác minh.
- Cung cấp tenant/region/service reference.
- Gửi request ID, timestamp, error code và impact.
- Đưa evidence đã redacted.
- Nêu expected vs observed behavior.
- Xác nhận vendor incident/reference ID.
- Hỏi status, workaround và next update.
- Ghi SLA/contract escalation path.
- Không gửi secret hoặc dữ liệu không được phép.

Exercise nên kiểm tra liệu người trực tìm được đúng contact và có đủ thông tin để mở case. Không mở ticket giả trên hệ thống vendor thật nếu chưa có kế hoạch; có thể tabletop hoặc dùng sandbox support workflow.

## 42. Recovery và exit criteria

Mitigation không kết thúc khi alert biến mất. Cần xác minh:
- Dependency health ổn định trong observation window.
- Error rate và latency trở về mức chấp nhận.
- Business journey test pass.
- Queue/backlog drain theo tốc độ an toàn.
- Retry storm chấm dứt.
- Data reconciliation đạt.
- Alert và telemetry hoạt động.
- Feature flag/routing ở trạng thái dự kiến.
- Temporary access/config được thu hồi.
- Customer communication được cập nhật.
- Owner chấp nhận trạng thái.
- Follow-up action được ghi nhận.

Recovery có thể theo giai đoạn: technical restored, minimum business service, controlled traffic, full service và stabilized. Ghi rõ trạng thái hiện tại và chức năng còn giới hạn.

## 43. Safety controls cho fault injection

Nếu exercise tác động hệ thống:
- Có written scope và approval.
- Chọn target rõ ràng.
- Dùng synthetic traffic/test data khi có thể.
- Giới hạn blast radius.
- Có traffic/load cap.
- Có stop switch và rollback.
- Có independent observer.
- Theo dõi customer impact và SLO.
- Xác định incident conversion criteria.
- Thông báo stakeholder phù hợp.
- Tránh giờ cao điểm hoặc thời điểm nhạy cảm.
- Có phương án phục hồi nếu control plane lỗi.

Không dùng production fault injection như bước mặc định. Nếu không thể bảo đảm isolation và rollback, chọn tabletop hoặc staging exercise.

## 44. Stop condition và exercise abort

Dừng exercise khi:
- Customer impact vượt ngưỡng đã định.
- SLO/error budget guardrail bị vi phạm.
- Data loss/corruption hoặc duplicate xuất hiện.
- Security incident hoặc credential exposure.
- Dependency ngoài scope bị ảnh hưởng.
- Rollback/stop switch không hoạt động.
- Monitoring không còn đủ để quan sát.
- On-call không thể phân biệt exercise với incident thật.
- Blast radius vượt giới hạn.
- Safety officer hoặc incident commander ra lệnh dừng.

Abort không phải thất bại của người tham gia. Đó là một safety behavior cần được ghi nhận. Nếu exercise abort, bảo toàn evidence và đánh giá nguyên nhân trước khi lên lịch lại.

## 45. Phân biệt exercise event với incident thật

Dùng exercise ID và marker rõ ràng:
- Tất cả inject có tag exercise.
- Alert test route đến receiver được chỉ định.
- Incident bridge có thông báo exercise.
- Synthetic traffic được nhận diện.
- Không gửi customer communication thật nếu chưa được phép.
- Có người theo dõi production telemetry.
- Có quy trình chuyển trạng thái sang real incident.

Nếu có real incident đồng thời, dừng exercise và ưu tiên incident thật. Không dùng marker để suppress alert thật trên cùng service nếu điều đó che mất tín hiệu quan trọng.

## 46. Evidence và timeline capture

Observer cần ghi:
- Exercise ID, scenario và version.
- Start/end time và timezone.
- Inject time.
- Alert firing time.
- Notification delivery time.
- Acknowledge time.
- Incident declaration time.
- Incident commander assignment.
- First evidence lookup.
- First mitigation proposal.
- Approval time.
- Mitigation execution.
- Validation result.
- Recovery/stabilization time.
- Communication timestamps.
- Decision log.
- Gaps và uncertainty.

Dùng synchronized clock và source timestamp. Nếu các công cụ lệch giờ, ghi clock offset để không kết luận sai về thứ tự sự kiện.

## 47. Đo các mốc thời gian phản ứng

Các chỉ số:
- Time to Detect (TTD).
- Time to Notify.
- Time to Acknowledge.
- Time to Triage.
- Time to Declare.
- Time to Mitigate.
- Time to Validate.
- Time to Recover.
- Time to Communicate.
- Time to Escalate.

Định nghĩa điểm bắt đầu/kết thúc nhất quán. Ví dụ TTD có thể tính từ inject time đến alert firing; trong incident thật có thể tính từ first customer impact đến detection. Không so sánh số liệu nếu định nghĩa khác nhau.

## 48. Đánh giá hiệu quả mitigation

Mitigation đạt mục tiêu khi:
- Tín hiệu impact giảm theo tiêu chí.
- Business journey trọng yếu được bảo vệ.
- Không phát sinh data integrity violation.
- Dependency không bị quá tải thêm.
- Queue/backlog vẫn trong giới hạn.
- Security control được giữ.
- Có thể rollback hoặc thoát degraded mode.
- Người dùng/stakeholder được thông báo đúng.
- Evidence cho thấy trạng thái sau mitigation ổn định.

Một mitigation có thể giảm 5xx nhưng làm tăng latency hoặc data staleness. Đánh giá toàn bộ SLI và business outcome, không tối ưu một metric đơn lẻ.

## 49. Debrief và blameless review

Debrief nên tập trung vào hệ thống và quy trình:
- Điều gì được kỳ vọng?
- Điều gì đã xảy ra?
- Tín hiệu nào được nhìn thấy?
- Người tham gia biết gì tại từng thời điểm?
- Quyết định nào được đưa ra và dựa trên evidence nào?
- Điều gì giúp giảm impact?
- Điều gì gây chậm trễ hoặc nhầm lẫn?
- Có assumption nào sai?
- Runbook/tooling/permission nào thiếu?
- Điều gì nên giữ, sửa hoặc loại bỏ?

Không quy lỗi cho cá nhân vì không đoán đúng inject. Nếu operator không tìm được dashboard, xem xét discoverability và access; nếu alert không đến, xem routing/integration. Mục tiêu là cải thiện điều kiện để hành vi đúng trở nên khả thi.

## 50. Phân loại exercise finding

| Finding type | Ví dụ | Hướng xử lý |
|---|---|---|
| Detection gap | Không có alert cho oldest queue age | Instrumentation/alert change |
| Routing gap | Primary không nhận notification | Notification integration/escalation |
| Ownership gap | Không biết dependency owner | Service catalog/RACI |
| Evidence gap | Dashboard thiếu region label | Observability correction |
| Runbook gap | Không có stop condition | Update procedure and approval |
| Tooling gap | Không có read-only query | Diagnostic tooling |
| Capacity gap | Mitigation scale-up làm DB quá tải | Capacity/bulkhead design |
| Architecture gap | Shared dependency tạo correlated failure | Resilience design |
| Training gap | Người trực không hiểu alert context | Exercise and knowledge transfer |
| Governance gap | Không rõ ai duyệt failover | Authority matrix |

Phân loại giúp tránh mọi finding đều biến thành training. Nhiều vấn đề cần sửa hệ thống, telemetry hoặc quyền hạn.

## 51. Từ finding đến action

Mỗi action cần:
- Finding/source reference.
- Service và scope.
- Risk hoặc readiness objective.
- Mô tả thay đổi cụ thể.
- Owner và accountable lead.
- Priority và due date.
- Dependency.
- Acceptance criteria.
- Evidence cần thu.
- Retest scenario.
- Residual risk khi chưa hoàn tất.
- Status và review date.

Action "cải thiện monitoring" không đủ. Action tốt hơn: "Thêm oldest-message-age metric và alert theo business deadline; xác minh notification đến primary/secondary on-call trong exercise EX-QUEUE-006."

## 52. Retest và xác minh action

Sau remediation:
1. Chọn lại scenario đã phát hiện gap.
2. Kiểm tra precondition và version.
3. Chạy test trong scope an toàn.
4. Thu evidence cùng timestamp.
5. So sánh với acceptance criteria.
6. Kiểm tra regression và side effect.
7. Xác minh owner/receiver có thể thực hiện.
8. Đóng action chỉ khi evidence đạt.
9. Cập nhật checklist, runbook và ORR.
10. Theo dõi recurrence sau khi triển khai.

Không đóng action vì change đã merge hoặc alert rule đã tạo. Cần kiểm tra end-to-end behavior.

## 53. Scenario A: Payment provider latency và throttling

**Bối cảnh:** payment provider tăng latency và bắt đầu trả 429. Checkout success giảm; retry từ nhiều application instance làm request volume đến provider tiếp tục tăng.

**Mục tiêu:**
- Phát hiện symptom và dependency degradation.
- Kiểm tra timeout/retry budget và circuit breaker.
- Xác minh alert routing và incident intake.
- Chọn mitigation bảo vệ giao dịch và không tạo duplicate.
- Kiểm tra communication và recovery.

**Inject theo giai đoạn:**
1. Provider latency tăng từ baseline lên trên timeout budget.
2. Một tỷ lệ request trả 429.
3. Một số response đến muộn sau khi caller timeout.
4. Alert dependency firing.
5. Checkout business success giảm.
6. Provider status update cho biết recovery estimate chưa rõ.

**Expected behavior:**
- Caller tôn trọng retry budget và Retry-After.
- Idempotency key bảo vệ khỏi duplicate charge.
- Circuit breaker/fallback theo policy.
- Alert gắn với payment service và checkout impact.
- On-call acknowledge và mở incident.
- Incident commander phân vai payment, application và business.
- Mitigation có thể queue/reject checkout an toàn hoặc chuyển sang phương thức được phê duyệt.
- Không đánh dấu payment thành công khi outcome chưa rõ.

**Evidence:**
- Provider request IDs và response codes.
- Retry/concurrency metrics.
- Circuit state.
- Payment/checkout success SLI.
- Alert delivery/acknowledgment timeline.
- Idempotency and reconciliation results.
- Customer status message.

**Stop condition:** phát hiện charge thật ngoài scope, duplicate payment hoặc mất khả năng đối soát.

## 54. Scenario B: Message broker unavailable và backlog tăng

**Bối cảnh:** broker không nhận publish trong một vùng. Producer tiếp tục hoạt động; một số service retry đồng thời. Sau khi broker phục hồi, backlog có nguy cơ tạo burst đến database downstream.

**Mục tiêu:**
- Kiểm tra producer behavior, queue durability và alert.
- Xác minh oldest age và consumer lag.
- Điều phối dependency owner và service teams.
- Mitigate backlog mà không làm downstream quá tải.
- Xác minh event ordering, idempotency và data integrity.

**Inject:**
1. Publish latency tăng.
2. Broker trả lỗi connection.
3. Queue depth/oldest age tăng.
4. Consumer lag tăng.
5. Broker phục hồi nhưng downstream DB latency tăng khi consumer bắt đầu drain.

**Expected behavior:**
- Alert phân biệt broker failure và business processing delay.
- Incident intake xác định các service bị ảnh hưởng.
- Producer pause/queue strategy theo thiết kế.
- Consumer concurrency được tăng có kiểm soát theo downstream headroom.
- DLQ và retry được quan sát.
- Không discard message để giảm backlog.
- Reconciliation xác minh event và business state.

**Evidence:** publish/consume rate, queue age, DLQ, consumer lag, DB latency, event IDs, final business state và decision log.

**Stop condition:** message loss, duplicate side effect vượt invariant hoặc database saturation vượt guardrail.

## 55. Scenario C: Identity provider unavailable

**Bối cảnh:** identity provider có outage từng phần. Một số user không đăng nhập được; workload token refresh cũng fail. Các session hiện tại vẫn hoạt động trong thời hạn ngắn.

**Mục tiêu:**
- Phân biệt authentication impact với application outage.
- Kiểm tra token expiry, clock, cache và dependency alert.
- Xác minh degraded mode và security boundary.
- Điều phối security/identity owner.
- Bảo vệ truy cập đặc quyền trong khi phục hồi.

**Inject:**
1. Login endpoint timeout.
2. Token refresh trả 5xx.
3. Một số workload credential sắp hết hạn.
4. Primary on-call nhận alert nhưng dashboard IdP thiếu dữ liệu một vùng.
5. Business yêu cầu mở quyền tạm để tiếp tục hoạt động.

**Expected behavior:**
- Không cấp quyền rộng hoặc tắt authorization.
- Xác định session hiện tại và workload bị ảnh hưởng.
- Sử dụng cached identity chỉ khi policy và expiry cho phép.
- Chặn hành động đặc quyền nếu không thể xác minh identity.
- Incident commander gọi identity/security owner.
- Business owner được thông báo giới hạn chức năng.

**Stop condition:** access control bị bypass, token scope sai hoặc không thể audit quyền tạm.

## 56. Scenario D: DNS/TLS lỗi đến dependency

**Bối cảnh:** một service không phân giải được hostname dependency sau thay đổi DNS; một phần workload vẫn dùng resolver cache cũ. Một endpoint mới có certificate hostname mismatch.

**Mục tiêu:**
- Kiểm tra path-specific diagnostics.
- Phân biệt DNS, network và TLS.
- Xác minh alert và owner.
- Thực hiện rollback config an toàn.
- Tránh bypass TLS validation.

**Inject:**
1. DNS resolution fail ở một subnet.
2. Một số pod tiếp tục kết nối endpoint cũ.
3. TLS handshake fail ở endpoint mới.
4. Application logs có nhiều loại lỗi khác nhau.

**Expected behavior:**
- Triage từ workload path, không chỉ laptop operator.
- Kiểm tra resolver, TTL, route và certificate SAN/chain.
- Xác định blast radius theo region/namespace.
- Rollback DNS/config nếu được phê duyệt.
- Không tắt certificate verification.

**Stop condition:** route hoặc certificate change ảnh hưởng ngoài scope, hoặc nhóm đề xuất bỏ qua TLS validation.

## 57. Scenario E: Vendor API throttling và support escalation

**Bối cảnh:** vendor API trả 429 theo tenant và status page cập nhật chậm. Một số tenant có quota thấp hơn dự kiến.

**Mục tiêu:**
- Kiểm tra rate limit handling và tenant isolation.
- Xác minh vendor support contact.
- Kiểm tra business prioritization.
- Đánh giá communication và workaround.

**Inject:**
1. Một tenant đạt quota.
2. API trả 429 kèm Retry-After.
3. Shared client retry làm tenant khác chậm theo.
4. Vendor support phản hồi yêu cầu request IDs và time range.

**Expected behavior:**
- Rate limit per tenant.
- Backoff/jitter và queue.
- Không dùng credential khác để bypass quota.
- Vendor case có đủ evidence.
- Business owner quyết định ưu tiên.
- Status update nêu rõ tenant/function bị ảnh hưởng.

**Stop condition:** workaround vi phạm contract, gây rò dữ liệu giữa tenant hoặc tạo request storm.

## 58. Scenario F: Alert route failure trong khi dependency đang lỗi

**Bối cảnh:** dependency latency tăng, alert rule firing nhưng notification integration token hết hạn. Dashboard vẫn cho thấy alert đang firing.

**Mục tiêu:**
- Kiểm tra notification delivery monitoring.
- Xác minh secondary route.
- Kiểm tra người trực nhận biết missing acknowledgment.
- Đo time to detect notification failure.

**Inject:**
1. Dependency latency vượt threshold.
2. Alert manager tạo alert.
3. Primary notification integration không gửi được.
4. Secondary escalation được kích hoạt sau timeout.
5. Một dashboard panel không cập nhật do ingestion delay.

**Expected behavior:**
- Alert delivery failure tạo tín hiệu riêng.
- Secondary route đến người trực khác.
- Người nhận mở incident và kiểm tra source telemetry.
- Không nhầm alert firing với alert delivered.
- Integration owner được gọi.
- Incident command duy trì status qua kênh dự phòng.

**Stop condition:** không còn kênh quan sát hoặc liên lạc đủ tin cậy để bảo đảm safety.

## 59. Mẫu exercise plan

~~~yaml
exercise:
  id: EX-DEP-2026-008
  title: Payment dependency latency and throttling
  service_id: checkout-platform
  environment: staging
  type: game_day
  objective:
    - validate_dependency_detection
    - validate_alert_routing
    - validate_incident_intake
    - validate_safe_mitigation
  scope:
    components:
      - checkout-api
      - payment-adapter
      - payment-sandbox
    excluded:
      - live_payment_provider
      - customer_notification
  roles:
    controller: exercise-lead
    observer: sre-observer
    incident_commander: oncall-lead
    safety_officer: platform-operator
  safety:
    synthetic_traffic_only: true
    max_request_rate: 5
    stop_switch: exercise-control
    abort_on_customer_impact: true
  injects:
    - id: INJ-001
      at: T+05m
      event: payment_latency_increased
    - id: INJ-002
      at: T+10m
      event: payment_provider_throttling
  expected:
    alert_acknowledged_within: 3m
    incident_owner_assigned: true
    idempotency_preserved: true
    no_live_payment: true
  evidence:
    - alert_delivery_timeline
    - incident_decision_log
    - payment_sli_snapshot
    - reconciliation_report
  status: planned
~~~

Các giá trị chỉ là ví dụ. Rate limit, time target và scope thực tế phải dựa trên risk assessment và exercise approval. Không dùng trạng thái passed trước khi chạy.

## 60. Mẫu inject record

~~~yaml
inject:
  id: INJ-DEP-004
  exercise_id: EX-DEP-2026-008
  scenario: dependency_latency
  scheduled_at: "T+05m"
  trigger_condition: baseline_captured
  action:
    type: simulator
    target: payment-sandbox
    behavior:
      latency_ms: 2500
      error_rate: 0.15
  expected_signals:
    - payment_dependency_latency
    - checkout_success_rate
  safety:
    max_duration: 5m
    abort_if: customer_impact_detected
  observed:
    delivered_at: null
    result: pending
  evidence_ref: null
~~~

Inject record giúp phân biệt điều controller dự định với điều thực sự đã xảy ra. Ghi thời điểm thực thi và kết quả, không chỉ thời gian dự kiến.

## 61. Mẫu exercise observation và decision log

~~~yaml
observations:
  - id: OBS-001
    timestamp: "2026-12-01T09:05:12Z"
    actor: oncall-primary
    type: alert
    statement: Payment dependency latency alert received
    evidence_ref: ALERT-REF-001
  - id: OBS-002
    timestamp: "2026-12-01T09:07:40Z"
    actor: incident-commander
    type: impact
    statement: Checkout success rate decreased in staging scenario
    evidence_ref: DASHBOARD-REF-014

decisions:
  - id: DEC-001
    timestamp: "2026-12-01T09:09:00Z"
    owner: incident-commander
    decision: reduce_payment_adapter_concurrency
    rationale: prevent retry amplification
    approval_ref: EXERCISE-AUTHORITY-001
    expected_result: lower_provider_request_rate
    validation_ref: pending
~~~

Decision log nên ghi cả lựa chọn được cân nhắc, rationale, authority và expected outcome. Điều này giúp debrief đánh giá chất lượng quyết định theo thông tin tại thời điểm đó.

## 62. Mẫu exercise result và action register

~~~yaml
exercise_result:
  exercise_id: EX-DEP-2026-008
  completed_at: "2026-12-01T09:45:00Z"
  outcome: completed_with_findings
  objectives:
    - id: validate_dependency_detection
      result: pass
      evidence_ref: EVD-ALERT-001
    - id: validate_alert_routing
      result: fail
      evidence_ref: EVD-NOTIFY-002
    - id: validate_incident_intake
      result: pass
      evidence_ref: EVD-INCIDENT-003
    - id: validate_safe_mitigation
      result: inconclusive
      evidence_ref: EVD-MITIGATION-004

actions:
  - id: ACT-DEP-008
    finding: Notification integration did not reach secondary route
    owner: platform-observability
    due_date: "2026-12-15"
    acceptance: secondary_route_test_passes
    retest: EX-ALERT-ROUTE-009
    status: open
~~~

Outcome có thể là completed_with_findings dù một objective fail. Không thay đổi kết quả thành pass để làm đẹp báo cáo. Inconclusive cần ghi rõ điều kiện khiến test không kết luận được.

## 63. Runbook điều phối exercise

1. Xác nhận exercise ID, mục tiêu và scope đã phê duyệt.
2. Kiểm tra participants, roles và contact path.
3. Xác minh environment, tenant, synthetic data và target.
4. Chụp baseline telemetry và configuration version.
5. Kiểm tra stop switch, rollback và safety observer.
6. Briefing rules of engagement và cách nhận biết real incident.
7. Bắt đầu exercise và ghi timestamp.
8. Controller phát inject theo timeline/trigger.
9. Observer ghi alert, notification, acknowledgment và decision.
10. Người tham gia thực hiện triage theo runbook.
11. Incident commander điều phối mitigation và communication.
12. Safety officer theo dõi guardrail.
13. Xác minh outcome và recovery.
14. Dừng inject, rollback test configuration và cleanup.
15. Kiểm tra không còn side effect hoặc test traffic.
16. Debrief và xác nhận findings.
17. Giao action owner, due date và retest.
18. Cập nhật ORR evidence và readiness decision.

Nếu có real incident hoặc safety threshold bị vượt, dừng exercise ngay và chuyển quyền điều phối theo incident process.

## 64. Runbook khi dependency failure được phát hiện

1. Xác định service, dependency, environment và thời điểm.
2. Xác minh symptom từ business SLI và telemetry kỹ thuật.
3. Tìm alert, trace/log và dependency status.
4. Đánh giá blast radius và critical journey.
5. Kiểm tra timeout, retry, circuit breaker và queue.
6. Xác định dependency owner và incident severity.
7. Assign incident commander và technical lead khi cần.
8. Chọn mitigation phù hợp với failure mode.
9. Xác minh approval và safety guardrail.
10. Thực hiện mitigation theo runbook.
11. Đo impact sau thay đổi.
12. Cập nhật stakeholder và next update time.
13. Reconcile data và backlog.
14. Theo dõi stabilization và exit criteria.
15. Ghi incident timeline, decision và action.

Không restart hoặc failover theo phản xạ trước khi xác định scope, data risk và failure domain.

## 65. Runbook khi alert không đến đúng người

1. Xác nhận alert rule đang firing.
2. Kiểm tra alert manager và grouping.
3. Kiểm tra notification integration/heartbeat.
4. Kiểm tra primary route và acknowledgment timeout.
5. Kích hoạt secondary route theo policy.
6. Dùng incident bridge/out-of-band channel.
7. Ghi notification gap và thời gian.
8. Không suppress alert gốc để che lỗi delivery.
9. Gọi integration/on-call tooling owner.
10. Test lại delivery bằng test receiver an toàn.
11. Xác minh escalation và audit record.
12. Mở remediation và cập nhật ORR.

Nếu không có route đáng tin cậy, chuyển sang communication fallback và xem đây là readiness issue.

## 66. Runbook khi mitigation làm tăng impact

1. Dừng hoặc rollback mitigation theo stop condition.
2. Ghi thời điểm và trạng thái trước/sau.
3. Kiểm tra dependency/downstream bị tải thêm.
4. Xác định data consistency và side effect.
5. Thông báo incident commander và service owner.
6. Chọn phương án an toàn hơn hoặc giữ degraded mode.
7. Kiểm tra capacity và retry budget.
8. Xác minh rollback không tạo split-brain hoặc duplicate.
9. Theo dõi SLI và business outcome.
10. Cập nhật stakeholder.
11. Ghi finding về mitigation side effect.
12. Thiết kế retest trước khi dùng lại phương án.

Không tiếp tục một biện pháp chỉ vì nó là bước đầu tiên trong runbook nếu evidence cho thấy impact đang tăng.

## 67. Runbook sau khi dependency phục hồi

1. Xác minh provider/dependency health từ nguồn đáng tin cậy.
2. Kiểm tra error rate, latency và capacity.
3. Chuyển circuit breaker về half-open/controlled probe theo design.
4. Khôi phục concurrency từng bước.
5. Drain queue theo downstream headroom.
6. Kiểm tra retry và DLQ.
7. Reconcile transaction/event/data.
8. Chạy synthetic business journey.
9. Khôi phục feature/routing theo approval.
10. Xác nhận alert và telemetry bình thường.
11. Theo dõi observation window.
12. Ghi recovery decision và residual issue.
13. Đóng incident khi exit criteria đạt.

Dependency status xanh không đủ; caller và business journey phải được xác minh.

## 68. Runbook khi exercise phải abort

1. Controller hoặc safety officer phát lệnh abort.
2. Ngừng inject/fault action.
3. Kích hoạt rollback hoặc disable simulator.
4. Xác nhận target trở về trạng thái an toàn.
5. Kiểm tra customer impact và side effect.
6. Nếu có impact thật, chuyển sang incident process.
7. Giữ evidence và timeline.
8. Thông báo participants và stakeholder.
9. Ghi lý do abort và điều kiện đã kích hoạt.
10. Review safety design trước khi chạy lại.
11. Không tự động lên lịch lại nếu root cause của abort chưa được xử lý.

Abort là một kết quả cần được phân tích, không phải lý do để bỏ qua báo cáo.

## 69. Chuyển findings thành checklist và runbook updates

Sau debrief:
- Mapping finding với checklist item hiện tại.
- Xác định missing/ambiguous/weak acceptance/evidence/ownership gap.
- Sửa alert context và routing khi cần.
- Cập nhật runbook precondition, decision và stop condition.
- Sửa dependency map và service catalog.
- Tạo remediation cho architecture/tooling.
- Cập nhật exercise scenario và test harness.
- Gán owner, due date và retest criteria.
- Version hóa và thông báo.
- Xác minh adoption trong exercise tiếp theo.

Không biến mọi finding thành checklist item. Một lỗi do code retry không giới hạn cần sửa code/config; checklist có thể xác nhận retry budget đã được kiểm tra sau remediation.

## 70. Đánh giá chất lượng exercise

Một exercise chất lượng được đánh giá qua:
- Mục tiêu rõ và có thể đo.
- Scenario đại diện failure mode.
- Scope và safety boundary được kiểm soát.
- Inject đúng thời điểm và có evidence.
- Người tham gia có đủ context nhưng không được gợi ý quá mức.
- Alert và routing được xác minh end-to-end.
- Intake và incident command có owner.
- Mitigation được đánh giá theo impact và side effect.
- Recovery/exit criteria rõ.
- Timeline và decision log đầy đủ.
- Findings có owner và acceptance criteria.
- Retest được lên lịch.
- Limitations được ghi trung thực.

Không đánh giá chỉ theo số lượng inject hoàn thành hoặc tốc độ kết thúc exercise. Một bài tập dừng đúng lúc vì safety condition được xem là hành vi tốt.

## 71. Metrics và trend

Có thể theo dõi:
- Alert detection latency.
- Notification delivery latency.
- Acknowledgment time.
- Incident declaration time.
- Time to identify dependency.
- Time to first safe mitigation.
- Time to validate mitigation.
- Time to recovery.
- Tỷ lệ alert có owner/runbook.
- Tỷ lệ exercise objective đạt.
- Số finding theo loại.
- Tỷ lệ action hoàn thành đúng hạn.
- Retest pass rate.
- Recurrence rate.
- Số lần abort vì safety condition.
- Tỷ lệ exercise có business representative.
- Số gap về dependency ownership.

Metrics phải có định nghĩa và scope ổn định. Không so sánh TTM giữa các scenario có độ phức tạp khác nhau mà không ghi context.

## 72. Liên kết với SLI/SLO, error budget và ORR

Exercise nên tham chiếu:
- SLI của business journey.
- SLO target và error budget.
- Alert threshold và burn-rate policy.
- RTO/RPO khi có recovery.
- Capacity/headroom.
- Degraded mode acceptance.
- Dependency availability.
- Incident severity policy.

Một exercise có thể pass ở staging nhưng không chứng minh production SLO nếu topology, traffic hoặc quota khác biệt. ORR cần ghi rõ phạm vi và evidence còn thiếu. Nếu alert không phát hiện SLO burn trong thời gian mục tiêu, readiness gap cần được xử lý.

## 73. Quản lý exercise calendar và coverage

Lập lịch dựa trên:
- Criticality và dependency tier.
- Incident history.
- Thay đổi kiến trúc.
- Vendor risk.
- Recovery strategy.
- On-call rotation.
- Audit/compliance requirement.
- Previous exercise findings.

Đảm bảo coverage các failure mode khác nhau theo thời gian. Không lặp lại cùng một tabletop hàng quý trong khi chưa từng test alert delivery hoặc recovery path. Lịch cần owner, scope, expected participants và follow-up.

## 74. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Dependency map | Dependency, owner, path và criticality |
| Scenario/risk rationale | Vì sao chọn failure mode |
| Exercise plan | Objective, scope, roles và expected behavior |
| Safety approval | Target, limits, stop switch và rollback |
| Baseline snapshot | Trạng thái trước inject |
| Inject record | Thời gian và hành vi được tạo |
| Alert/notification timeline | Firing, delivery, acknowledgment và escalation |
| Incident intake record | Severity, ownership và command |
| Decision log | Mitigation, rationale và authority |
| Mitigation evidence | Outcome, SLI và side effect |
| Recovery validation | Dependency, business journey và data state |
| Communication log | Status update và stakeholder |
| Exercise report | Observed vs expected, limitations và findings |
| Action register | Owner, due date và acceptance criteria |
| Retest evidence | Hành động khắc phục đã được kiểm chứng |
| Readiness decision | Residual risk và authority chấp nhận |

ORR cần bằng chứng gắn với service/version/environment thực tế. Một slide trình bày exercise mà không có timeline hoặc result record không đủ chứng minh khả năng vận hành.

## 75. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Dependency map có owner và failure mode không? | Có path, criticality và contact |
| Scenario có liên quan business journey không? | Có impact và learning objective |
| Expected behavior có rõ không? | Có alert, decision, mitigation và exit criteria |
| Scope và safety boundary đã được duyệt chưa? | Có target, limit, stop switch và rollback |
| Baseline đã được ghi chưa? | Có SLI, capacity và telemetry snapshot |
| Alert có actionable context không? | Có service, severity, owner, dashboard và runbook |
| Notification delivery đã test chưa? | Có primary/secondary acknowledgment timeline |
| Incident intake có hoạt động không? | Có severity, owner và incident record |
| Blast radius có được đánh giá không? | Có business, region, tenant và dependency scope |
| Timeout/retry/circuit breaker đã kiểm tra chưa? | Có behavior và retry budget |
| Queue/backlog có được quan sát không? | Có depth, oldest age, lag và DLQ |
| Mitigation có phù hợp failure mode không? | Có rationale, approval và guardrail |
| Side effect có được kiểm soát không? | Có data, security và downstream validation |
| Communication và vendor escalation có rõ không? | Có owner, channel và next update |
| Recovery exit criteria có đạt không? | Có dependency và business validation |
| Timeline/evidence có đầy đủ không? | Có timestamps, source và decision log |
| Findings có owner và retest không? | Có action register |
| ORR có thể truy vết không? | Có exercise result và readiness decision |

## 76. Tiêu chí hoàn tất diễn tập lỗi dependency, cảnh báo, tiếp nhận và giảm tác động

Bài diễn tập có thể được xem là hoàn tất khi:

- Service context, dependency map, business journey và failure mode được xác định.
- Mục tiêu học tập và expected behavior có thể đo lường.
- Scenario, inject, timeline, roles và rules of engagement được chuẩn bị.
- Environment, target, synthetic data và safety boundary được xác minh.
- Stop condition, rollback và real-incident conversion được xác định.
- Baseline telemetry và configuration version được lưu.
- Dependency degradation tạo ra tín hiệu có thể phát hiện.
- Alert có context, owner, severity, runbook và notification route.
- Primary/secondary delivery, acknowledgment và escalation được kiểm tra.
- Người nhận thực hiện incident intake, triage và blast-radius assessment.
- Dependency owner, incident commander và business representative phối hợp.
- Timeout, retry, circuit breaker, queue và fallback behavior được đánh giá phù hợp.
- Mitigation có rationale, approval, safety guardrail và validation.
- Side effect, data integrity, capacity và security được theo dõi.
- Communication và vendor escalation được thực hành khi cần.
- Recovery và stabilization có exit criteria cùng business validation.
- Observer lưu timeline, evidence, decision và limitation.
- Findings được phân loại, có owner, due date và acceptance criteria.
- Retest được lên kế hoạch hoặc hoàn tất với evidence.
- ORR lưu exercise report, residual risk và quyết định readiness.

Khi nhóm có thể phát hiện một dependency đang suy giảm, đưa cảnh báo đến đúng người, tiếp nhận và hiểu tác động, chọn mitigation an toàn, xác minh kết quả và khôi phục dịch vụ theo evidence, tổ chức có cơ sở thực tế để tin rằng quy trình vận hành sẽ hoạt động khi sự cố xảy ra.
