# Kích hoạt đánh giá lại khi đổi kiến trúc, tải, nhóm sở hữu hoặc phụ thuộc

Một dịch vụ có thể đã vượt qua Operational Readiness Review (ORR) và vận hành ổn định trong nhiều tháng, nhưng kết luận readiness không có giá trị vô thời hạn. Kiến trúc có thể chuyển từ một database sang sharding; lưu lượng có thể tăng gấp nhiều lần; nhóm on-call có thể được tổ chức lại; nhà cung cấp có thể thay đổi API hoặc ngừng một phiên bản; một region mới có thể được thêm vào. Những thay đổi này làm thay đổi giả định mà ORR trước đó dựa vào. Runbook cũ có thể không còn đúng, capacity có thể không đủ, alert có thể không tới đúng người và phương án phục hồi có thể không đáp ứng RTO/RPO mới.

Đánh giá lại readiness là hoạt động xem xét có chủ đích để xác định thay đổi mới làm ảnh hưởng tới khả năng vận hành an toàn ở mức nào, bằng chứng cũ còn hiệu lực hay không và có cần bổ sung kiểm thử, kiểm soát hoặc quyết định go/no-go mới hay không. Không phải thay đổi nào cũng yêu cầu chạy lại toàn bộ ORR. Phạm vi đánh giá phải tỷ lệ với tác động, blast radius, mức độ bất định và các yêu cầu bắt buộc bị ảnh hưởng.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, readiness được đánh giá từ ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook, bảo mật và ứng phó sự cố. Khi kiến trúc, tải, nhóm sở hữu hoặc dependency thay đổi, các mối liên hệ giữa những yếu tố này cũng có thể thay đổi. Ví dụ, thêm một message broker không chỉ ảnh hưởng sơ đồ kiến trúc mà còn ảnh hưởng retry, queue monitoring, incident ownership, data consistency và recovery drill. Đội dịch vụ cần thiết lập trigger rõ ràng để nhận biết khi nào phải đánh giá lại, chỉ định owner điều phối và lưu bằng chứng cho quyết định tiếp tục vận hành.

## 1. Vì sao kết luận readiness cần được đánh giá lại

### 1.1. Readiness gắn với một tập giả định cụ thể

Một kết luận ORR chỉ phản ánh trạng thái được kiểm tra tại một thời điểm và trong một phạm vi xác định. Phạm vi đó thường gồm:

- Kiến trúc, topology, data flow và failure domain.
- Traffic profile, workload mix, capacity và quota.
- Service owner, operations team, on-call coverage và escalation path.
- Dependency nội bộ, provider, contract và network path.
- SLI/SLO, alert threshold, dashboard và runbook.
- Data ownership, backup, restore, failover và security controls.
- Release process, deployment strategy và rollback compatibility.

Khi một giả định quan trọng thay đổi, bằng chứng liên quan có thể trở nên stale hoặc không còn đại diện. Ví dụ, kết quả load test trước khi thêm một bước synchronous call không chứng minh latency sau thay đổi; bài diễn tập failover trước khi chuyển sang database mới không chứng minh recovery của topology mới.

### 1.2. Readiness là trạng thái liên tục, không phải chứng nhận một lần

Dịch vụ tiếp tục thay đổi sau go-live: thêm chức năng, thay cấu hình, mở region, tăng tenant, đổi nhà cung cấp hoặc chuyển nhóm vận hành. Vì vậy, readiness cần được duy trì thông qua change management, observability, incident review và reassessment theo trigger.

Đội dịch vụ không cần tổ chức ORR đầy đủ cho mọi thay đổi nhỏ. Tuy nhiên, mọi thay đổi có khả năng làm sai giả định về an toàn vận hành phải được sàng lọc để quyết định mức đánh giá phù hợp.

### 1.3. Hậu quả khi không đánh giá lại

Nếu bỏ qua thay đổi có tác động, có thể xảy ra:

- Capacity hoặc quota không đủ khi traffic tăng.
- SLO/alert threshold không phản ánh hành trình hoặc tải mới.
- Runbook gọi sai component, command hoặc người liên hệ.
- On-call team mới không có quyền hoặc kiến thức để xử lý.
- Dependency mới tạo thêm failure mode hoặc single point of failure.
- Backup/restore không bao phủ data store hoặc event flow mới.
- Security boundary, secret access hoặc compliance scope thay đổi mà chưa review.
- Rollback không tương thích với schema, event hoặc dữ liệu mới.

Một dịch vụ có thể vẫn hoạt động trong điều kiện bình thường nhưng mất khả năng phục hồi khi có sự cố. Reassessment cần kiểm tra cả đường hoạt động thường lệ và các tình huống lỗi có liên quan.

## 2. Những thay đổi cần kích hoạt đánh giá lại

### 2.1. Thay đổi kiến trúc và topology

Kích hoạt impact assessment khi có thay đổi như:

- Tách service, gộp service, chuyển sang microservices hoặc thay đổi service boundary.
- Thêm/bỏ database, cache, broker, queue, search engine hoặc storage.
- Chuyển từ synchronous sang asynchronous processing hoặc ngược lại.
- Thay đổi data flow, source of truth, replication hoặc consistency model.
- Thêm region/zone, thay đổi active-active/active-passive hoặc failover topology.
- Thay đổi ingress, gateway, service mesh, DNS, routing hoặc network segmentation.
- Chuyển cloud account, cluster, runtime, platform hoặc hosting provider.
- Thay đổi deployment model, container base image, orchestration hoặc control plane.
- Thay đổi trust boundary, identity provider, authentication flow hoặc secret distribution.

Không chỉ đánh giá component mới. Xem cả quan hệ giữa các component, thứ tự khởi động, failure propagation, retry amplification, data ownership và khả năng cô lập lỗi.

### 2.2. Thay đổi tải và workload profile

Các trigger thường gặp:

- Request rate, concurrent users hoặc transaction volume tăng đáng kể.
- Thêm tenant, region, customer segment hoặc workload mới.
- Traffic có burst, seasonality hoặc peak concentration khác trước.
- Payload lớn hơn, query phức tạp hơn hoặc số bước xử lý tăng.
- Tăng số consumer, scheduled jobs, batch size hoặc event fan-out.
- Storage growth, retention hoặc data cardinality tăng.
- Queue age, retry rate, connection pool hoặc resource saturation tiến gần giới hạn.
- SLO, latency target hoặc business throughput target thay đổi.
- Provider quota, rate limit hoặc pricing tier thay đổi.

Tải không chỉ là requests per second. Cần xem workload mix, read/write ratio, fan-out, payload size, concurrency, burst duration, background processing và hành vi retry. Hai hệ thống có cùng request rate có thể có mức tiêu thụ tài nguyên rất khác nhau.

### 2.3. Thay đổi nhóm sở hữu và mô hình hỗ trợ

Đánh giá lại khi:

- Service owner, technical owner hoặc accountable team thay đổi.
- Nhóm phát triển và nhóm vận hành được tách/gộp hoặc chuyển giao.
- On-call rotation, primary/secondary coverage hoặc escalation path thay đổi.
- Hợp đồng hỗ trợ, giờ trực hoặc mức hỗ trợ ngoài giờ thay đổi.
- Nhóm phụ trách database, network, security hoặc platform đổi.
- Vendor support contact hoặc service manager thay đổi.
- Quyền production, break-glass, JIT access hoặc quyền phê duyệt được điều chỉnh.
- Kiến thức vận hành tập trung ở một số cá nhân rời nhóm.

Đổi tên team không nhất thiết làm readiness thay đổi, nhưng đổi quyền quyết định, năng lực, coverage hoặc trách nhiệm thực tế thì có. Cần xác minh người nhận ownership đã nhận runbook, access, dashboard, backlog và trách nhiệm incident.

### 2.4. Thay đổi dependency và nhà cung cấp

Dependency có thể là service nội bộ, database platform, identity provider, DNS, certificate authority, message broker, cloud control plane, payment provider, SaaS hoặc đối tác tích hợp. Trigger gồm:

- API/schema/contract version thay đổi hoặc sắp bị deprecate.
- SLA, support window, quota, rate limit hoặc region availability thay đổi.
- Provider thay đổi endpoint, certificate, authentication hoặc callback behavior.
- Thêm dependency mới vào critical path.
- Dependency hiện tại có incident lặp lại, latency tăng hoặc error rate bất thường.
- Provider thay đổi data residency, security control hoặc subprocessor.
- Một dependency chuyển sang shared service làm tăng blast radius.
- Contract test, health check hoặc reconciliation không còn đạt.

Đánh giá cả chiều phụ thuộc: dịch vụ của mình gọi provider và provider có thể gọi callback/webhook vào hệ thống của mình. Xác định timeout, retry, idempotency, circuit breaker, fallback, data consistency và escalation với vendor.

### 2.5. Trigger từ incident, security và thay đổi mục tiêu

Không chỉ change request mới kích hoạt reassessment. Cần xem xét sau:

- Incident nghiêm trọng, near miss hoặc lỗi tái diễn.
- SLO burn bất thường hoặc error budget liên tục cạn.
- Security finding, credential exposure hoặc thay đổi threat model.
- Audit/compliance finding hoặc thay đổi nghĩa vụ hợp đồng.
- DR/restore/failover exercise không đạt mục tiêu.
- Thay đổi RTO/RPO, SLO, criticality hoặc business operating hours.
- Alert miss, paging failure hoặc runbook không thực hiện được.
- Vendor outage cho thấy giả định dependency không đúng.

Incident review cần tạo action để xác định phần readiness nào đã bị ảnh hưởng và liệu kết luận ORR hiện tại còn đáng tin hay không.

## 3. Định nghĩa trigger và ngưỡng kích hoạt

### 3.1. Event-based trigger

Event-based trigger được kích hoạt khi một thay đổi được đề xuất hoặc hoàn tất. Ví dụ: kiến trúc mới được duyệt, ownership được chuyển, provider thông báo deprecation, region mới được thêm hoặc một database migration được lên lịch.

Các trigger này nên được tích hợp vào workflow change/release, architecture review, service catalog, vendor management và team handover để reassessment xảy ra trước khi thay đổi đi vào production.

### 3.2. Threshold-based trigger

Threshold-based trigger được kích hoạt khi metric hoặc xu hướng vượt ngưỡng đã định. Ví dụ:

- Peak traffic vượt workload envelope đã được kiểm chứng.
- CPU, memory, storage, connection pool hoặc quota duy trì gần saturation.
- Queue oldest age hoặc backlog growth vượt giới hạn vận hành.
- Error rate/latency của dependency vượt baseline trong một cửa sổ xác định.
- SLO burn rate vượt ngưỡng cảnh báo trong nhiều cửa sổ.
- Tenant count hoặc data volume vượt phạm vi capacity forecast.
- On-call acknowledgement hoặc escalation time suy giảm.

Ngưỡng cần dựa trên baseline, SLO, capacity model và business impact. Không dùng một phần trăm chung cho mọi dịch vụ. Cần định nghĩa duration, aggregation window, denominator, scope và cách xử lý metric thiếu dữ liệu.

### 3.3. Periodic trigger

Một số giả định cần được rà soát định kỳ ngay cả khi chưa thấy thay đổi rõ ràng. Ví dụ:

- Service ownership và on-call contacts.
- Dependency inventory và vendor contacts.
- Backup/restore evidence và DR exercise.
- Access review, secret/certificate lifecycle.
- SLO, alert routing và runbook links.
- Capacity forecast và quota.

Chu kỳ phụ thuộc criticality, policy và tốc độ thay đổi. Periodic review không thay thế event-based reassessment; nó là cơ chế phát hiện drift hoặc thay đổi không được ghi nhận.

### 3.4. Trigger cần đánh giá ngay và trigger cần theo dõi

Phân biệt:

- **Immediate reassessment:** thay đổi có thể làm mất kiểm soát bắt buộc, ảnh hưởng critical journey, data integrity, security hoặc recovery path.
- **Planned reassessment:** thay đổi có thời gian chuẩn bị, cho phép đánh giá trước release/cutover.
- **Watch threshold:** xu hướng tiến gần ngưỡng, cần tăng monitoring hoặc lập kế hoạch trước khi vượt giới hạn.
- **Periodic confirmation:** rà soát lại giả định theo lịch.

Nếu trigger cho thấy rủi ro đang xảy ra, có thể cần incident/change control ngay; không chờ hoàn tất một cuộc ORR mới hành động.

### 3.5. Ví dụ trigger register

| Trigger | Tín hiệu | Hành động ban đầu | Owner thường phù hợp |
|---|---|---|---|
| Thêm database/shard | Architecture change approved | Data flow, backup, migration, monitoring và failover impact review | Service/data/platform owner |
| Traffic tăng | Forecast hoặc observed peak vượt workload envelope | Capacity review và load test | Service/SRE/platform owner |
| Team chuyển giao | Ownership/on-call record thay đổi | Handover, access, training và incident tabletop | Service owner/receiving lead |
| API provider deprecates | Notice hoặc contract date | Compatibility, migration, fallback và vendor escalation review | Integration owner |
| Region mới | New deployment/failure domain | Capacity, data residency, routing, DR và on-call coverage review | Platform/network/data owner |
| Incident lặp lại | Similar incident pattern hoặc SLO burn | Problem review và focused readiness reassessment | Service owner/SRE |
| RTO/RPO thay đổi | Business continuity target revised | Restore/failover evidence và recovery capacity review | Business/data/platform owner |

## 4. Sàng lọc tác động trước khi chọn phạm vi reassessment

### 4.1. Mô tả thay đổi và lý do

Mỗi trigger cần có change/event record gồm:

- Thay đổi gì, tại sao và khi nào có hiệu lực.
- Component, service, environment, region, tenant và journey liên quan.
- Trạng thái trước/sau và giả định thay đổi.
- Owner đề xuất và owner phê duyệt.
- Dependency hoặc team cần phối hợp.
- Bằng chứng hiện có và các câu hỏi chưa được trả lời.

Không bắt đầu bằng câu hỏi “có cần làm lại ORR không?” trước khi hiểu thay đổi. Bắt đầu bằng việc xác định giả định readiness nào bị tác động.

### 4.2. Dùng dependency graph và service map

Đối chiếu thay đổi với service map, architecture diagram, data flow, runtime inventory và dependency catalog hiện có. Xác định:

- Upstream và downstream service.
- Synchronous call, event, batch và callback.
- Data store, cache, queue và source of truth.
- Identity, secret, certificate và network path.
- Monitoring, paging và control plane.
- Failure domain, shared infrastructure và common-mode risk.

Nếu service map không đầy đủ hoặc không phản ánh production, đó là một gap cần ghi nhận. Không giả định một thay đổi chỉ ảnh hưởng component được sửa trực tiếp.

### 4.3. Phân tích blast radius

Đánh giá phạm vi có thể ảnh hưởng theo service, tenant, region, user journey, dữ liệu và thời gian. Một dependency dùng chung có thể mở rộng blast radius sang nhiều dịch vụ. Một thay đổi ownership có thể ảnh hưởng toàn bộ incident response dù code không thay đổi.

Ghi rõ worst credible impact, khả năng phát hiện, khả năng cô lập và phương án phục hồi. Với thay đổi khó đảo ngược hoặc không có rollback, nâng mức review.

### 4.4. Xác định các readiness domain bị ảnh hưởng

| Domain | Câu hỏi impact |
|---|---|
| Ownership/support | Ai chịu trách nhiệm mới? Coverage và escalation có thay đổi? |
| Architecture | Component, data flow, failure mode hoặc trust boundary nào thay đổi? |
| SLI/SLO | Journey, denominator, latency/error profile hoặc target có đổi? |
| Capacity | Workload envelope, quota, headroom và saturation có còn phù hợp? |
| Dependency | Contract, timeout, retry, availability hoặc support model có đổi? |
| Observability | Metric, log, trace, alert route và dashboard có còn đúng? |
| Runbook/incident | Trigger, command, contact, role và recovery step có đổi? |
| Security/data | Identity, access, secret, data classification, residency hoặc retention có đổi? |
| Release/change | Rollout, compatibility, rollback và approval có thay đổi? |
| Recovery/continuity | Backup, restore, failover, failback, RTO/RPO có còn đạt? |

### 4.5. Xác định phần không bị ảnh hưởng

Ghi rõ domain đã xem xét nhưng không bị tác động và lý do. Điều này giúp tránh lặp lại toàn bộ review và chứng minh phạm vi reassessment có chủ đích. N/A phải có rationale; không để trống các domain quan trọng.

## 5. Chọn mức độ đánh giá lại

### 5.1. Delta assessment

Delta assessment là kiểm tra tập trung vào giả định và evidence bị ảnh hưởng trực tiếp. Phù hợp với thay đổi có blast radius giới hạn, dễ đảo ngược và không ảnh hưởng điều kiện bắt buộc khác.

Ví dụ: thay đổi một dashboard label nhưng query/alert semantics không đổi có thể chỉ cần kiểm tra dashboard và runbook reference. Tuy nhiên, nếu label là dimension dùng để route alert theo tenant, cần kiểm tra paging và alert coverage.

### 5.2. Focused readiness review

Focused review xem xét một hoặc vài readiness domain có quan hệ với nhau. Phù hợp khi thêm dependency, thay ownership, tăng tải đáng kể hoặc thay đổi data flow nhưng phần còn lại của dịch vụ vẫn giữ nguyên.

Ví dụ: chuyển sang broker mới cần review contract/event semantics, queue capacity, observability, retry/DLQ, on-call runbook và recovery/replay. Không nhất thiết phải lặp lại toàn bộ security assessment nếu trust boundary và identity không thay đổi, nhưng phải ghi rationale.

### 5.3. Full ORR hoặc re-certification

Full ORR cần xem xét khi thay đổi làm thay đổi đáng kể mô hình vận hành hoặc nhiều giả định cốt lõi cùng lúc, ví dụ:

- Tái kiến trúc lớn hoặc chuyển platform/cloud/provider.
- Thay đổi data store/source of truth và recovery architecture.
- Chuyển service ownership kèm thay đổi support/on-call model và operational process.
- Mở region hoặc thị trường mới với data residency/security/compliance khác.
- Thay đổi criticality, SLO, RTO/RPO hoặc business operating model.
- Incident nghiêm trọng cho thấy nhiều readiness controls không hoạt động.

Full ORR cũng có thể được yêu cầu bởi policy hoặc người có thẩm quyền dù impact assessment ban đầu cho rằng scope nhỏ.

### 5.4. Quy tắc chọn mức review

| Điều kiện | Mức review gợi ý |
|---|---|
| Không ảnh hưởng readiness assumption, thay đổi nhỏ và có evidence rõ | Change verification thông thường, ghi rationale |
| Một giả định cụ thể bị ảnh hưởng, blast radius nhỏ, rollback rõ | Delta assessment |
| Một hoặc vài domain liên quan bị ảnh hưởng, dependency hoặc ownership thay đổi đáng kể | Focused readiness review |
| Nhiều domain/core assumption thay đổi hoặc service model thay đổi lớn | Full ORR/re-certification |
| Không hiểu rõ impact hoặc service map/evidence thiếu | Tạm chọn scope rộng hơn cho tới khi giảm bất định |

Không chọn review nhẹ chỉ để đáp ứng deadline. Nếu thiếu thông tin làm impact chưa rõ, mức bất định là một yếu tố rủi ro.

## 6. Đánh giá lại khi kiến trúc thay đổi

### 6.1. Cập nhật architecture và data flow

Xác minh sơ đồ phản ánh topology mới, protocol, sync/async path, source of truth, trust boundary và failure domain. Ghi component mới, component bị loại bỏ, shared service và đường dữ liệu nhạy cảm.

Kiểm tra các câu hỏi:

- Có thêm hop hoặc synchronous dependency nào trên critical path?
- Có thay đổi retry, timeout, ordering hoặc idempotency semantics?
- Có thêm cache hoặc replica làm thay đổi consistency?
- Có component nào trở thành single point of failure?
- Có thay đổi network egress, DNS, TLS hoặc service identity?
- Có dữ liệu nào chuyển sang region/account/provider khác?

### 6.2. Cập nhật failure mode và resilience controls

Đánh giá timeout budget, retry amplification, circuit breaker, bulkhead, rate limit, load shedding, fallback và degraded mode. Một dependency mới có thể tạo failure mode dây chuyền ngay cả khi nó hiếm khi lỗi.

Nếu thay đổi topology hoặc stateful component, kiểm tra lại backup/restore, replication, failover/failback, fencing và data reconciliation. Đừng coi bài DR cũ là đủ nếu data path hoặc recovery order đã đổi.

### 6.3. Cập nhật SLI/SLO và observability

Kiểm tra metric có còn đại diện cho journey không. Một service được tách thành hai component có thể cần SLI cho end-to-end completion và component-level diagnosis. Cập nhật labels, dashboard, alert threshold, log/trace propagation và runbook links.

Tránh thêm metric mới mà không có owner hoặc alert mới mà không có người nhận. Kiểm tra telemetry không làm lộ dữ liệu nhạy cảm qua label hoặc span attribute.

### 6.4. Cập nhật release và rollback

Đánh giá schema/event/API compatibility giữa version cũ và mới, migration order, canary, rollback/roll-forward và point of no return. Nếu topology mới không hỗ trợ rollback về version trước, ghi rõ forward recovery và điều kiện go/no-go.

### 6.5. Evidence tối thiểu cho architectural change

- Architecture/data flow diff đã được review.
- Dependency/failure mode và blast radius analysis.
- Contract/compatibility test.
- Capacity/load evidence nếu thay đổi ảnh hưởng latency hoặc resource.
- Updated dashboard/alert và runbook.
- Recovery/rollback evidence cho stateful change.
- Security/data review nếu trust boundary hoặc data flow thay đổi.

## 7. Đánh giá lại khi tải thay đổi

### 7.1. Cập nhật workload envelope

Workload envelope mô tả phạm vi tải đã được kiểm chứng: request rate, concurrency, payload, read/write ratio, burst duration, tenant distribution, batch/event rate và peak profile. Khi traffic thay đổi, cập nhật forecast và so sánh với envelope hiện tại.

Không chỉ lấy trung bình theo ngày. Peak ngắn, tenant lớn hoặc một nhóm request tốn tài nguyên có thể gây saturation dù average traffic còn thấp.

### 7.2. Capacity và headroom

Đánh giá compute, memory, storage, network, connection pool, thread pool, database IOPS, queue throughput, provider quota và autoscaling limit. Kiểm tra cả capacity khi một node/zone/region mất và khi dependency chậm.

Headroom phải được định nghĩa theo policy/criticality. Nếu chỉ đạt tải mục tiêu khi mọi replica khỏe, service có thể không chịu được failure mode bình thường.

### 7.3. Load, stress, spike và soak test

Chọn test phù hợp với thay đổi:

- Load test xác minh tải dự kiến.
- Stress test xác định điểm bão hòa và hành vi khi vượt capacity.
- Spike test kiểm tra burst đột ngột.
- Soak test phát hiện leak, storage growth và degradation theo thời gian.
- Failover-under-load test kiểm tra capacity khi mất failure domain.

Ghi workload profile, dataset, environment, version, warm-up, duration, metric và giới hạn khi suy rộng kết quả.

### 7.4. SLI/SLO và alert threshold

Traffic tăng có thể làm thay đổi baseline và error budget consumption. Kiểm tra SLI denominator, aggregation window, percentile, queue age và journey completion. Không nới alert threshold chỉ để giảm noise nếu điều đó che mất suy giảm thực tế.

### 7.5. Tự động kích hoạt theo metric

Có thể tạo trigger khi observed/forecast load tiến gần workload envelope, storage runway ngắn hơn thời gian cần mở rộng hoặc quota không đủ cho peak. Trigger cần có duration, owner, action và escalation. Một lần spike ngắn có thể cần triage khác với xu hướng tăng liên tục.

## 8. Đánh giá lại khi nhóm sở hữu thay đổi

### 8.1. Xác minh ownership và decision rights

Khi chuyển owner/team, cập nhật:

- Service owner và accountable team.
- Operational responsibility theo domain.
- Người quyết định release, rollback, failover và risk acceptance.
- Incident Commander, primary/secondary on-call và escalation.
- Support hours, customer communication và vendor coordination.
- Owner của dashboard, alert, runbook, backup, secrets và access.

Không chỉ cập nhật tên team trong catalog. Xác minh người mới hiểu trách nhiệm, có quyền và có thể thực hiện các thao tác quan trọng.

### 8.2. Access và separation of duties

Kiểm tra JIT/least privilege, production access, break-glass, audit, approval và quyền của người rời nhóm. Thu hồi quyền không còn cần; cấp quyền mới theo role và thời hạn. Đảm bảo người trực có đủ quyền chẩn đoán/mitigate nhưng không cấp admin rộng để giải quyết thiếu quy trình.

### 8.3. Knowledge transfer và năng lực

Bàn giao dashboard, runbook, known issues, dependency map, incident history, change calendar, recovery procedure và backlog mở. Người tiếp nhận cần thực hiện tabletop hoặc thao tác có giám sát để chứng minh hiểu quy trình.

Nếu chỉ có một cá nhân hiểu cách restore hoặc failover, ghi key-person risk và kế hoạch giảm phụ thuộc.

### 8.4. On-call và escalation test

Thử paging tới primary/secondary, acknowledgement, escalation và bridge access. Xác nhận lịch trực, timezone, coverage ngày nghỉ và người thay thế. Kiểm tra người trực mới có thể tìm đúng runbook và liên hệ dependency owner.

### 8.5. Acceptance của đội tiếp nhận

Receiving team xác nhận scope, ownership, access, open findings, support expectation và điều kiện chưa hoàn tất. Nếu họ không nhận một trách nhiệm hoặc không có năng lực xử lý, escalate trước khi coi handover hoàn tất.

## 9. Đánh giá lại khi dependency thay đổi

### 9.1. Contract và compatibility

Kiểm tra API/schema/event version, required/optional fields, enum expansion, ordering, idempotency và deprecation schedule. Cập nhật consumer-driven contract test hoặc integration test. Xác định cách xử lý khi provider trả response không hợp lệ hoặc thay đổi semantics.

### 9.2. Reliability behavior

Đánh giá latency distribution, timeout budget, retry/backoff/jitter, circuit breaker, rate limit, bulkhead, fallback và unknown outcome. Dependency mới cần có error classification và stop condition; không retry mọi lỗi một cách mặc định.

### 9.3. Security và trust

Kiểm tra authentication, authorization, certificate, secret rotation, network allowlist, data residency, encryption và audit. Một provider chuyển region hoặc đổi identity model có thể làm thay đổi threat boundary.

### 9.4. Observability và support

Xác nhận health/status signal, provider error mapping, request correlation, dashboard, alert owner, vendor support contact, SLA và escalation. Có runbook khi provider chậm, rate-limited, unavailable hoặc trả kết quả không xác định.

### 9.5. Exit và contingency plan

Với dependency critical, xác định có thể chuyển provider, tắt capability, queue request hay chuyển degraded mode không. Kiểm tra data export, portability, contract termination, credential revocation và cách reconcile khi chuyển đổi.

## 10. Quy trình reassessment end-to-end

### Bước 1: Nhận trigger và mở record

Ghi event/change/metric/incident tạo trigger, thời điểm, service và người đề xuất. Xác định có cần hành động containment ngay không.

### Bước 2: Xác nhận thay đổi và giả định bị ảnh hưởng

So sánh trạng thái trước/sau, dependency map và ownership. Liệt kê các readiness assumption có thể không còn đúng.

### Bước 3: Đánh giá impact và blast radius

Xác định journey, data, region, tenant, security boundary, failure mode và operational team chịu tác động.

### Bước 4: Chọn mức review

Chọn delta assessment, focused review hoặc full ORR dựa trên scope, criticality, uncertainty, reversibility và policy.

### Bước 5: Chỉ định owner và reviewer

Service owner điều phối; domain owner đánh giá phần của mình; reviewer độc lập kiểm tra evidence ở domain critical. Xác nhận người có thẩm quyền đưa ra quyết định.

### Bước 6: Thu thập và xác minh evidence

Kiểm tra freshness, scope, provenance và khả năng tái hiện. Tạo test mới nếu evidence cũ không còn đại diện.

### Bước 7: Đánh giá gap và risk

Phân loại Pass, Fail/Blocker, Conditional, Improvement, Inconclusive hoặc Not applicable. Ghi mitigation, owner, deadline và risk acceptance nếu được phép.

### Bước 8: Quyết định và cập nhật tài liệu vận hành

Quyết định Go, Conditional Go, Defer hoặc No-go cho phạm vi thay đổi. Cập nhật service catalog, architecture map, SLI/SLO, alert, runbook, recovery plan và ownership record.

### Bước 9: Theo dõi sau thay đổi

Tăng monitoring trong hypercare, kiểm tra metric và incident signal, xác minh mitigation và đóng action theo evidence. Nếu điều kiện thay đổi hoặc stop threshold bị vi phạm, đánh giá lại hoặc kích hoạt incident/change process.

## 11. Ví dụ thực tế

### 11.1. Ví dụ A – lưu lượng tăng gấp đôi trước mùa cao điểm

Order API dự kiến tăng traffic từ 2.000 lên 4.000 request/second. Workload cũ được kiểm thử ở 2.500 request/second; database connection pool và payment provider quota đang gần giới hạn.

**Trigger:** forecast vượt workload envelope đã kiểm chứng.

**Impact review:** kiểm tra request mix, tenant skew, write ratio, provider rate limit, queue growth, database IOPS, autoscaling và capacity khi mất một zone.

**Reassessment:** focused review về capacity, SLI/SLO, dependency behavior, alert threshold và runbook load shedding. Chạy load/spike/failover-under-load test.

**Decision:** chỉ mở traffic theo giai đoạn khi headroom, provider quota và queue drain đạt ngưỡng; nếu không, giới hạn traffic hoặc hoãn campaign. Kết quả load test và stop threshold được lưu trong readiness record.

### 11.2. Ví dụ B – chuyển từ database đơn sang sharded database

Một dịch vụ chuyển từ database đơn sang nhiều shard để mở rộng. Query routing, migration, backup, restore và data ownership thay đổi.

**Trigger:** architecture/data topology thay đổi.

**Impact review:** xác định shard key, cross-shard query, hot partition, transaction semantics, replication, backup consistency, restore order, connection pools và observability.

**Reassessment:** focused review hoặc full ORR tùy mức thay đổi. Cần migration rehearsal, rollback/roll-forward compatibility, restore từng shard và business reconciliation.

**Decision:** không mở production write nếu chưa chứng minh có thể phục hồi dữ liệu và xử lý partial migration. Runbook phải nêu rõ owner từng shard và thứ tự recovery.

### 11.3. Ví dụ C – chuyển ownership sang đội SRE mới

Đội phát triển trước đây trực tiếp on-call; tổ chức chuyển first-line operations sang SRE.

**Trigger:** thay đổi ownership và on-call model.

**Impact review:** kiểm tra RACI, paging, access, runbook, escalation, incident command, vendor contact, backlog và quyền quyết định rollback.

**Reassessment:** focused operational handover review. SRE thực hiện tabletop, truy cập dashboard, triage một alert thử nghiệm và xác minh JIT access.

**Decision:** chỉ chuyển primary on-call khi SRE nhận scope, có quyền và hoàn thành knowledge transfer. Engineering giữ escalation cho code-level diagnosis trong giai đoạn chuyển tiếp.

### 11.4. Ví dụ D – payment provider đổi API version

Provider thông báo API version hiện tại sẽ hết hỗ trợ trong 90 ngày và enum payment status mới được thêm.

**Trigger:** dependency contract/deprecation thay đổi.

**Impact review:** kiểm tra consumer parsing, unknown enum handling, webhook ordering, idempotency, timeout/retry, reconciliation, sandbox test và vendor escalation.

**Reassessment:** focused dependency review; cần contract test, canary và runbook khi provider trả status mới hoặc response không xác định.

**Decision:** không chuyển toàn bộ traffic trước khi consumer tương thích và reconciliation được xác minh. Theo dõi deadline deprecation như một trigger có hạn.

### 11.5. Ví dụ E – mở region mới

Dịch vụ thêm region thứ hai để giảm latency và tăng resilience.

**Trigger:** mở failure domain và data location mới.

**Impact review:** capacity, data residency, replication, consistency, DNS, certificate, identity, secrets, on-call timezone, vendor endpoint và failback.

**Reassessment:** thường cần focused review rộng hoặc full ORR vì nhiều domain cùng thay đổi. Diễn tập failover/failback và kiểm tra data integrity.

**Decision:** mở traffic theo cohort sau khi fencing, recovery và business journey đạt tiêu chí; ghi rõ region nào là source of truth cho từng loại dữ liệu.

## 12. Mẫu trigger register và reassessment record

### 12.1. Mẫu trigger register

```yaml
readiness_trigger:
  id: <trigger-id>
  service: <service-name>
  trigger_type: <architecture-load-ownership-dependency-incident-security-periodic>
  source: <change-record-metric-alert-incident-vendor-notice>
  detected_at: <timestamp-with-timezone>
  detected_by: <role-or-system>
  change_summary: <what-changed>
  affected_scope:
    components: <component-list>
    regions: <region-list>
    tenants_or_journeys: <scope>
  assumptions_to_review:
    - <readiness-assumption>
  initial_impact: <impact-summary>
  immediate_action_required: <yes-no-and-reference>
  coordinator: <service-owner-or-delegate>
  review_due: <date-or-event>
```

### 12.2. Mẫu reassessment record

```yaml
readiness_reassessment:
  id: <reassessment-id>
  service: <service-name>
  trigger_reference: <trigger-id-or-change-id>
  scope: <delta-focused-full-orr>
  baseline_readiness_reference: <previous-orr-id>
  coordinator: <service-owner>
  reviewers:
    - <operations-platform-security-data-business-owner>
  impact:
    architecture: <affected-not-affected-unknown>
    workload_capacity: <affected-not-affected-unknown>
    ownership_support: <affected-not-affected-unknown>
    dependencies: <affected-not-affected-unknown>
    observability_runbooks: <affected-not-affected-unknown>
    security_data_recovery: <affected-not-affected-unknown>
  evidence:
    - criterion: <criterion-id>
      reference: <evidence-id-or-link>
      freshness: <current-stale-needs-refresh>
      result: <pass-fail-conditional-inconclusive-na>
  findings:
    - id: <finding-id>
      risk: <risk-description>
      owner: <accountable-owner>
      due_date: <date>
      mitigation: <control-or-none>
  decision:
    status: <go-conditional-go-defer-no-go>
    approver: <authorized-role>
    scope_constraints: <limits>
    stop_conditions: <measurable-triggers>
    next_review_trigger: <date-or-event>
```

### 12.3. Mẫu impact matrix

| Readiness domain | Trước thay đổi | Sau thay đổi | Evidence cần cập nhật | Owner |
|---|---|---|---|---|
| Architecture | `<baseline>` | `<new-state>` | Diagram/data flow/failure analysis | `<owner>` |
| Workload/capacity | `<baseline envelope>` | `<new workload>` | Forecast/load/capacity test | `<owner>` |
| Ownership/on-call | `<old team/model>` | `<new team/model>` | RACI/paging/tabletop/access | `<owner>` |
| Dependency | `<old contract>` | `<new contract>` | Contract test/SLA/fallback | `<owner>` |
| SLI/SLO/alerts | `<current signals>` | `<new signals/thresholds>` | Dashboard/alert test | `<owner>` |
| Runbook/recovery | `<old procedure>` | `<new procedure>` | Tabletop/restore/failover evidence | `<owner>` |

## 13. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Trigger coverage | Trigger register, event sources và thresholds | Tabletop thay đổi kiến trúc/tải/ownership/dependency |
| Impact analysis | Before/after, dependency map, blast radius và assumptions | Reviewer truy vết các domain bị ảnh hưởng |
| Review scope | Rationale chọn delta/focused/full ORR | Kiểm tra scope tương ứng với impact và uncertainty |
| Architecture | Diagram, data flow, failure mode và trust boundary | Technical/platform/security owner review |
| Capacity | Workload envelope, forecast, quota và load evidence | So sánh tải mới với headroom và failure condition |
| Ownership | Service catalog, RACI, on-call, access và acceptance | Receiving team thực hiện tabletop và xác nhận nhận trách nhiệm |
| Dependency | Contract/version, SLA, vendor notice và fallback | Contract test và dependency failure exercise |
| Observability | SLI/SLO, dashboard, alert route và runbook | Synthetic alert/test event tới đúng người nhận |
| Recovery | Backup/restore, failover/failback, RTO/RPO | Diễn tập trên topology/dữ liệu mới |
| Decision | Reassessment record, finding, risk acceptance và approval | Tái dựng được rationale và phạm vi quyết định |
| Follow-up | Backlog, owner, due date và next review trigger | Kiểm tra action closure và trigger monitoring |

### 13.1. Tiêu chí sẵn sàng

Quy trình kích hoạt đánh giá lại có thể được xem là sẵn sàng khi:

- Có danh sách trigger theo event, threshold, periodic review và incident.
- Trigger có source, owner, scope, action và escalation.
- Thay đổi được đối chiếu với service/dependency map và readiness assumptions.
- Blast radius, uncertainty và domain bị ảnh hưởng được ghi nhận.
- Mức review delta/focused/full được chọn có rationale.
- Evidence cũ được kiểm tra freshness và scope; evidence stale được tạo lại.
- Architecture, capacity, ownership và dependency changes có domain owner review.
- Runbook, alert, SLI/SLO, access và recovery plan được cập nhật khi cần.
- Quyết định có approver, scope, constraints và stop conditions.
- Action items có accountable owner, deadline và acceptance criteria.
- Có monitoring sau thay đổi và trigger reassessment tiếp theo.
- Kết quả được liên kết với ORR/change/incident record chính thức.

Nếu thay đổi đã đi vào production nhưng chưa xác định được các readiness assumptions bị ảnh hưởng, cần mở reassessment và đánh giá rủi ro ngay; không mặc định ORR cũ vẫn còn hiệu lực.

## 14. Checklist kích hoạt và hoàn tất reassessment

### Khi nhận trigger

- [ ] Trigger source, thời điểm và người phát hiện được ghi.
- [ ] Thay đổi và lý do được mô tả rõ.
- [ ] Có xác định cần containment/incident action ngay không.
- [ ] Service owner/coordinator được chỉ định.
- [ ] Scope, component, region, tenant và journey được xác định.

### Khi phân tích impact

- [ ] Before/after architecture, workload, ownership hoặc dependency được đối chiếu.
- [ ] Dependency graph và blast radius được kiểm tra.
- [ ] Readiness domains bị ảnh hưởng và không bị ảnh hưởng được ghi.
- [ ] Evidence cũ được đánh giá freshness/representativeness.
- [ ] Uncertainty và assumption chưa xác minh được ghi.
- [ ] Mức delta/focused/full review có rationale.

### Khi đánh giá và quyết định

- [ ] Domain owner và reviewer phù hợp tham gia.
- [ ] Evidence mới được thu thập, có source/time/scope.
- [ ] Finding được phân loại và có owner/deadline.
- [ ] Mitigation, risk acceptance và expiry được xác định khi cần.
- [ ] Go/Conditional Go/Defer/No-go được phê duyệt đúng thẩm quyền.
- [ ] Stop condition và next review trigger được ghi.

### Sau thay đổi

- [ ] Service catalog, architecture map và dependency inventory cập nhật.
- [ ] SLI/SLO, dashboard, alert và runbook được cập nhật.
- [ ] Ownership, on-call, access và escalation được xác nhận.
- [ ] Recovery/rollback evidence phù hợp topology mới.
- [ ] Hypercare/monitoring xác minh metric và business journey.
- [ ] Action items được theo dõi và closure có evidence.

## 15. Những sai lầm thường gặp

**Coi ORR là chứng nhận dùng mãi.** Kiến trúc, tải và ownership thay đổi làm bằng chứng cũ mất hiệu lực. Đặt trigger và kiểm tra giả định theo vòng đời.

**Chỉ reassess khi có release.** Provider deprecation, team restructure, traffic growth hoặc incident cũng có thể làm readiness thay đổi. Kết nối trigger với nhiều quy trình vận hành.

**Chạy full ORR cho mọi thay đổi nhỏ.** Điều này tạo review fatigue và làm chậm công việc. Chọn delta/focused/full theo impact, uncertainty và policy.

**Chọn review nhẹ khi impact chưa rõ.** Thiếu thông tin không đồng nghĩa rủi ro thấp. Mở rộng assessment cho tới khi giảm bất định.

**Chỉ xem component được sửa trực tiếp.** Dependency, data flow, alert và runbook downstream có thể bị ảnh hưởng. Dùng service map và blast radius.

**Dùng traffic trung bình làm capacity evidence.** Peak, burst, tenant skew và failover load có thể vượt giới hạn. Kiểm tra workload envelope đầy đủ.

**Chỉ đổi tên owner trong catalog.** Team mới có thể chưa có access, knowledge hoặc quyền quyết định. Yêu cầu acceptance, paging test và tabletop.

**Không review contract của provider.** API vẫn trả response nhưng semantics, enum hoặc rate limit đã đổi. Dùng contract test và theo dõi deprecation.

**Không làm mới evidence.** Dashboard, restore report hoặc access review cũ có thể không đại diện trạng thái mới. Đặt freshness rule theo domain.

**Không cập nhật runbook và alert sau thay đổi.** Người trực nhận tín hiệu nhưng làm theo bước cũ. Đưa documentation/observability vào acceptance criteria.

**Đóng reassessment ngay sau deployment.** Queue, replication hoặc user journey có thể chỉ bộc lộ lỗi sau một thời gian. Có hypercare và post-change validation.

## 16. Duy trì trigger và cải tiến quy trình

Service owner cần duy trì trigger register cùng service catalog, dependency map, change management, capacity planning, vendor management và incident/problem management. Mỗi trigger cần owner, nguồn tín hiệu, mức ưu tiên, hành động ban đầu và thời hạn reassessment. Với trigger tự động, cần kiểm tra chất lượng dữ liệu và tránh alert fatigue; một metric sai hoặc thiếu label không nên tự động tạo hàng loạt review không cần thiết.

Định kỳ kiểm tra trigger có phát hiện thay đổi thực tế không. So sánh các thay đổi đã triển khai với reassessment record để tìm trường hợp bị bỏ sót. Sau incident, xem liệu trigger có thể phát hiện sớm hơn hay không. Nếu một loại thay đổi thường xuyên làm runbook hoặc capacity lỗi thời, đưa reassessment vào checklist bắt buộc của workflow tương ứng.

Theo dõi các chỉ số như thời gian từ trigger tới triage, tỷ lệ trigger được đánh giá đúng hạn, số thay đổi production không có reassessment khi cần, tỷ lệ evidence stale, số finding tái diễn và số lần phải rollback do giả định readiness sai. Dùng số liệu để cải thiện trigger coverage, service map, ownership và automation; không tối ưu bằng cách giảm số lần review một cách máy móc.

Khi reassessment hoàn tất, cập nhật phiên bản readiness baseline: ngày đánh giá, scope, kiến trúc, workload envelope, owner, dependency, SLI/SLO và evidence reference. Baseline mới giúp lần thay đổi sau biết điều gì đã được kiểm chứng và điều gì đã đổi. Giữ liên kết với ORR trước, change record, incident và action backlog để có thể truy vết lịch sử quyết định.

Service owner điều phối reassessment; architecture/platform owner đánh giá topology và failure domain; SRE/operations xác nhận capacity, observability và runbook; data/security owner xem xét dữ liệu và trust boundary; team owner xác nhận on-call và handover; integration/vendor owner xác minh contract và support; business owner xác nhận critical journey và mức chấp nhận degraded mode. Người có thẩm quyền quyết định phạm vi tiếp tục hoặc dừng theo policy.

Đánh giá lại đúng lúc giúp dịch vụ duy trì trạng thái vận hành có thể kiểm chứng khi môi trường thay đổi. Khi trigger được kết nối với change, metric, ownership và dependency; impact được sàng lọc theo blast radius; evidence được làm mới theo phạm vi; và quyết định có owner cùng điều kiện rõ ràng, ORR trở thành một phần của vòng đời cải tiến liên tục thay vì một thủ tục chỉ thực hiện trước ngày go-live.
