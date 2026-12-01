# Cập nhật hồ sơ từ các khác biệt phát hiện trong vận hành ban đầu

Sau khi một dịch vụ đi vào production, cách hệ thống hoạt động thực tế thường bộc lộ những chi tiết chưa xuất hiện trong thiết kế, rehearsal hoặc staging. Traffic có thể tập trung vào một endpoint ít được dự đoán; một dependency có độ trễ khác với số liệu thử nghiệm; operator phải dùng một bước thủ công chưa có trong runbook; alert phát ra nhiều hơn dự kiến; một vendor contact không còn đúng; hoặc một giả định về quyền truy cập, dữ liệu và capacity không còn phù hợp. Những khác biệt này cần được ghi nhận và chuyển thành cập nhật hồ sơ có kiểm soát.

Cập nhật hồ sơ từ vận hành ban đầu là vòng phản hồi giữa production và tài liệu vận hành. Mục tiêu là làm cho hồ sơ phản ánh trạng thái đã xác minh, giúp người trực và owner ra quyết định đúng, giảm phụ thuộc vào trí nhớ cá nhân và giữ cho các lần thay đổi tiếp theo dựa trên thông tin hiện hành. Việc cập nhật không chỉ là sửa câu chữ: có thể cần điều chỉnh architecture view, dependency map, service catalog, runbook, alert, SLI/SLO, capacity assumptions, support contact, recovery procedure, known issue hoặc risk register.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hoạt động này duy trì readiness sau go-live. Service owner cần kết nối phát hiện từ monitoring, incident, support, on-call, vendor và người dùng với bằng chứng, người chịu trách nhiệm, quyết định thay đổi và kết quả kiểm chứng. Một hồ sơ chỉ được xem là cập nhật khi thay đổi đã được review, lưu đúng nơi, thông báo đến người sử dụng và kiểm tra rằng nội dung mới phù hợp với hành vi production.

## 1. Mục tiêu và phạm vi cập nhật hồ sơ

Cập nhật hồ sơ nhằm:

- Phản ánh cách service thực sự chạy trong production.
- Sửa các giả định sai hoặc không còn đúng sau khi quan sát traffic và dependency.
- Bổ sung bước vận hành, recovery hoặc escalation mà operator cần dùng.
- Điều chỉnh monitoring, alert và dashboard dựa trên tín hiệu thực tế.
- Cập nhật ownership, contact, quyền truy cập và ranh giới hỗ trợ.
- Ghi nhận known issue, workaround, residual risk và giới hạn đã xác minh.
- Giữ architecture, data flow, configuration và inventory nhất quán.
- Cung cấp bằng chứng cho review, audit, change và quyết định readiness tiếp theo.
- Truyền đạt thay đổi đến on-call, support, engineering và stakeholder có liên quan.

Phạm vi gồm hồ sơ mô tả service, vận hành, kiến trúc, bảo mật, dữ liệu, dependency, hỗ trợ, phục hồi và quyết định quản trị. Không phải mọi khác biệt đều dẫn đến sửa tài liệu ngay lập tức. Một tín hiệu đơn lẻ có thể là nhiễu hoặc một tình huống chưa đủ dữ liệu; cần xác minh trước khi thay đổi hồ sơ chính thức.

### Các nhóm hồ sơ thường chịu ảnh hưởng

| Nhóm hồ sơ | Nội dung có thể cần cập nhật |
|---|---|
| Service profile/catalog | Mục đích, owner, tier, user journey, environment, support hours |
| Architecture | Component, trust boundary, network path, failure domain, data flow |
| Dependency inventory | Provider, product, endpoint, region, quota, owner, support contact |
| Configuration | Config key, source of truth, default, override, rollout behavior |
| Runbook | Diagnosis, mitigation, recovery, validation, escalation, stop condition |
| Monitoring/alert | Metric, threshold, routing, dashboard, suppression, action |
| SLI/SLO | Indicator, measurement window, target, exclusions, error budget |
| Capacity/performance | Traffic profile, headroom, limit, scaling, saturation |
| Security/access | Role, principal, access path, secret reference, audit and revocation |
| Backup/recovery | Backup scope, restore order, RTO/RPO, validation, dependency |
| Incident/support | Severity, contact tree, handoff, communication and vendor case |
| Known issues/risks | Symptom, impact, workaround, owner, expiry, acceptance |
| Release/cutover | Deployment sequence, rollback boundary, compatibility, guardrail |
| Handover | Responsibility matrix, tool access, open actions and training |

Cần xác định rõ tài liệu nào là source of truth. Một thông tin như owner có thể xuất hiện trong service catalog, runbook và dashboard; nếu mỗi nơi tự sửa riêng, chúng sẽ nhanh chóng lệch nhau.

## 2. Phân biệt khác biệt vận hành với lỗi tài liệu

Không phải mọi sai lệch quan sát được đều là lỗi của hồ sơ. Có thể hệ thống đang chạy sai thiết kế, tài liệu sai, hoặc yêu cầu ban đầu chưa phù hợp với thực tế.

| Loại phát hiện | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Documentation defect | Hồ sơ mô tả sai trạng thái đã được xác minh | Sửa nội dung và cập nhật phiên bản |
| Operational drift | Runtime/config đã lệch khỏi trạng thái được phê duyệt | Điều tra change, khôi phục hoặc phê duyệt thay đổi |
| Design assumption gap | Giả định trong thiết kế không phù hợp production | Đánh giá thiết kế và risk; cập nhật architecture nếu chấp thuận |
| Procedure gap | Operator cần thao tác chưa có trong runbook | Xác minh thao tác, thêm hướng dẫn và kiểm thử |
| Observability gap | Không có tín hiệu để phát hiện/định vị vấn đề | Bổ sung metric/log/trace/alert và kiểm tra |
| Ownership gap | Người hoặc nhóm chịu trách nhiệm không rõ | Cập nhật responsibility matrix và service catalog |
| External change | Vendor, API, contract hoặc dependency thay đổi | Xác minh nguồn và cập nhật inventory/plan |
| Unknown behavior | Chưa đủ evidence để kết luận | Mở investigation, ghi uncertainty và giới hạn |

Ví dụ: runbook ghi endpoint database là db-a nhưng runtime đang kết nối db-b. Có thể tài liệu đã cũ sau migration, hoặc config drift khiến ứng dụng đi sai endpoint. Chỉ sửa runbook thành db-b trước khi điều tra có thể hợp thức hóa một thay đổi chưa được phê duyệt.

### Câu hỏi phân loại

- Hành vi thực tế có được phê duyệt không?
- Có change record hoặc release nào giải thích sai lệch không?
- Runtime state lấy từ nguồn nào và thời điểm nào?
- Hồ sơ hiện tại có đúng tại thời điểm phát hành không?
- Sai lệch có gây impact, security exposure hoặc data integrity concern không?
- Cần sửa hệ thống, tài liệu hay cả hai?
- Có thể xác minh bằng test hoặc telemetry nào?

Nếu runtime đang sai so với thiết kế, ưu tiên kiểm soát rủi ro và xử lý change. Tài liệu phải phản ánh trạng thái được phê duyệt sau khi quyết định, không dùng để che giấu drift.

## 3. Nguồn phát hiện trong vận hành ban đầu

Khác biệt có thể xuất hiện từ dữ liệu kỹ thuật và phản hồi con người.

### Nguồn tự động

- Metrics, logs, traces và alert events.
- SLI/SLO report và error budget consumption.
- Deployment, configuration và audit events.
- Health/readiness transition, restart và crash history.
- Queue lag, retry, dead-letter queue và reconciliation.
- Database query, connection pool và failover logs.
- Capacity, autoscaling, quota và cost telemetry.
- Security findings, IAM audit và certificate/secret inventory.
- Vendor status, API response, rate-limit và support case.
- Backup job, restore result và recovery timeline.

### Nguồn từ con người

- On-call notes và shift handover.
- Incident review và postmortem.
- Support ticket và customer feedback.
- Operator walkthrough và runbook feedback.
- Business operation và reconciliation report.
- Vendor engineer hoặc partner feedback.
- Security, privacy, compliance và audit review.
- Hypercare checkpoint và release retrospective.
- Training, shadowing và reverse-shadowing observation.

### Ghi nguồn có thể truy vết

Mỗi phát hiện nên có reference đến nguồn gốc: alert ID, incident ID, deployment ID, test run, support case, dashboard time range hoặc interview note. Ghi thời điểm, timezone, service version, environment, region và scope. Không chỉ ghi “on-call nói rằng thường bị timeout” nếu có thể gắn log/trace hoặc ticket đại diện.

Thông tin từ phỏng vấn vẫn có giá trị, nhưng nên ghi người cung cấp, vai trò, ngày và cách xác minh. Nếu chưa có telemetry, phát hiện đó có thể trở thành action bổ sung observability.

## 4. Thu thập và mô tả chênh lệch

Một finding cần mô tả cả điều được mong đợi và điều quan sát được. Cấu trúc đơn giản:

- **Expected:** hồ sơ hoặc tiêu chí hiện tại nói điều gì.
- **Observed:** production thể hiện điều gì.
- **Evidence:** dữ liệu chứng minh, nguồn và thời gian.
- **Impact:** ảnh hưởng đến vận hành, người dùng hoặc risk.
- **Scope:** service, component, environment, region, tenant hoặc workflow.
- **Decision needed:** cần sửa hồ sơ, hệ thống, policy hay điều tra thêm.
- **Owner:** người chịu trách nhiệm triage.

Ví dụ:

“Runbook hiện tại ghi database failover hoàn tất trong khoảng 2 phút. Trong hai lần failover production ở region-a, ứng dụng mất 7–9 phút để pool connection phục hồi và synthetic order transaction chỉ thành công sau 8 phút. Evidence gồm DB event, application log, connection pool metric và synthetic result trong incident INC-1042 và INC-1088. Cần xác minh timeout/reconnect policy, cập nhật recovery expectation và đánh giá tác động đến RTO.”

Tránh mô tả như “database hay chậm” hoặc “runbook không chính xác”. Một phát hiện có phạm vi, thời điểm và bằng chứng cụ thể sẽ dễ triage hơn.

### Phân biệt facts và hypotheses

Ghi riêng:
- Fact: metric hoặc event đã quan sát.
- Hypothesis: lời giải thích có thể đúng nhưng chưa được kiểm chứng.
- Assumption: điều đang được dùng để lập kế hoạch.
- Unknown: điều chưa có dữ liệu để kết luận.

Không đưa hypothesis vào tài liệu chính thức như một sự thật. Nếu cần cảnh báo tạm thời, ghi rõ trạng thái điều tra và ngày review.

## 5. Đánh giá chất lượng bằng chứng

Bằng chứng tốt cần đủ tin cậy để reviewer khác có thể kiểm tra lại.

Đánh giá theo các chiều:

- **Authenticity:** đến từ hệ thống hoặc người có nguồn gốc xác định.
- **Relevance:** trực tiếp liên quan đến finding và scope.
- **Freshness:** đủ mới để phản ánh phiên bản/runtime hiện tại.
- **Completeness:** có đủ thời gian, region, version và context.
- **Representativeness:** phản ánh workload và tình huống cần đánh giá.
- **Integrity:** giữ được nội dung gốc hoặc có checksum/version khi cần.
- **Independence:** không chỉ do chính người thực hiện action tự xác nhận.
- **Accessibility:** reviewer và operator có quyền truy cập phù hợp.

### Ví dụ evidence

- Metric snapshot trong một time window có traffic đủ lớn.
- Trace liên kết request ID với dependency call.
- Audit log cho thấy principal và action thực tế.
- Deployment record thể hiện config/image version.
- Incident timeline và support case.
- Synthetic test sau khi cập nhật runbook.
- Restore drill report và reconciliation result.
- Contact verification record từ vendor portal.

Một screenshot dashboard có thể hỗ trợ nhưng không thay thế truy vấn dữ liệu hoặc log khi cần xác định xu hướng. Một lần thành công không chứng minh behavior luôn ổn định; cần xem sample, độ biến động và điều kiện thử.

### Bảo vệ bằng chứng

- Redact secret, token, private key và payload cá nhân không cần thiết.
- Không copy dữ liệu khách hàng vào tài liệu phổ biến rộng.
- Giữ raw evidence theo retention policy.
- Dùng link có phân quyền thay vì đính kèm bản sao không kiểm soát.
- Ghi rõ nếu evidence đã được redaction hoặc tổng hợp.
- Giữ timestamp/timezone và nguồn tạo.
- Áp dụng legal hold/incident retention nếu liên quan.

## 6. Triage và ưu tiên khác biệt

Không nên cập nhật tất cả phát hiện theo thứ tự nhận được. Triage xác định vấn đề nào cần xử lý ngay, vấn đề nào cần điều tra, và hồ sơ nào cần thay đổi.

### Các chiều đánh giá

- Mức độ ảnh hưởng đến availability, integrity, confidentiality và recovery.
- Có ảnh hưởng service critical path hoặc nhiều tenant/region không.
- Có thể gây thao tác sai khi operator làm theo tài liệu hiện tại không.
- Có tạo risk bảo mật hoặc vi phạm nghĩa vụ không.
- Có làm sai quyết định go/no-go hoặc risk acceptance không.
- Tần suất xuất hiện và thời gian phơi nhiễm.
- Có workaround đã được kiểm chứng không.
- Mức độ chắc chắn của evidence.
- Có thay đổi runtime cần change approval không.
- Có phụ thuộc vendor, procurement hoặc nhóm khác không.

### Mức ưu tiên tham khảo

| Mức | Đặc điểm | Hành động |
|---|---|---|
| P0 / Critical | Hồ sơ sai có thể dẫn đến mất dữ liệu, thao tác phá hủy, compromise hoặc outage nghiêm trọng | Cảnh báo ngay, ngăn dùng hướng dẫn sai, kích hoạt incident/risk process |
| P1 / High | Ảnh hưởng capability quan trọng hoặc khiến response/recovery chậm | Giao owner và deadline gần, review theo nhịp ngắn |
| P2 / Medium | Có workaround, phạm vi giới hạn hoặc giảm hiệu quả vận hành | Lên backlog có owner và kế hoạch |
| P3 / Low | Lỗi trình bày hoặc cải tiến không ảnh hưởng hành động trọng yếu | Sửa theo chu kỳ tài liệu |

Dùng taxonomy chính thức của tổ chức nếu có. Không hạ ưu tiên vì tài liệu khó sửa hoặc owner đang bận.

### Tách remediation hệ thống khỏi documentation update

Một finding có thể cần hai action:
1. Sửa runtime/config hoặc control để đưa service về trạng thái an toàn.
2. Cập nhật hồ sơ sau khi trạng thái đích được phê duyệt và xác minh.

Không đóng finding bằng cách chỉ sửa tài liệu khi nguyên nhân là lỗi production. Ngược lại, sau khi sửa hệ thống vẫn cần cập nhật runbook/architecture nếu nội dung cũ không còn đúng.

## 7. Quy trình cập nhật hồ sơ có kiểm soát

Vòng đời khuyến nghị:

~~~mermaid
flowchart TD
    A[Phát hiện khác biệt trong vận hành] --> B[Thu thập evidence và scope]
    B --> C[Triage: defect, drift, design gap hay unknown]
    C --> D[Đánh giá impact, priority và risk]
    D --> E{Có cần thay đổi runtime/control?}
    E -->|Có| F[Change plan và approval]
    E -->|Không| G[Soạn document change]
    F --> H[Thực hiện và xác minh runtime]
    H --> G
    G --> I[Review nội dung và source of truth]
    I --> J[Publish version và thông báo owner]
    J --> K[Walkthrough / test / confirm usability]
    K --> L[Close finding và cập nhật risk register]
    L --> M[Theo dõi recurrence và stale content]
~~~

Các bước:

1. Ghi nhận phát hiện và reference nguồn.
2. Xác minh sai lệch và trạng thái runtime.
3. Phân loại documentation defect, drift, design gap hoặc unknown.
4. Đánh giá impact và ưu tiên.
5. Xác định tài liệu/source of truth bị ảnh hưởng.
6. Xác định có cần runtime change, approval hoặc security review không.
7. Soạn thay đổi và liên kết evidence.
8. Review kỹ thuật và review của người vận hành.
9. Thực hiện change riêng nếu có thay đổi runtime.
10. Publish đúng repository/catalog và cập nhật version.
11. Thông báo nhóm bị ảnh hưởng và thực hiện knowledge transfer nếu cần.
12. Kiểm tra nội dung mới bằng walkthrough hoặc test.
13. Đóng finding khi acceptance criteria đạt.
14. Cập nhật risk, known issue và review date.
15. Theo dõi xem sai lệch có tái diễn không.

### Không sửa hồ sơ trước khi xác minh trạng thái đích

Nếu runtime đang drift, trước tiên phải quyết định đưa runtime về thiết kế hay phê duyệt một trạng thái mới. Sau quyết định và kiểm chứng, cập nhật hồ sơ để phản ánh trạng thái được chấp thuận. Điều này ngăn tài liệu trở thành bản ghi của cấu hình không được quản lý.

## 8. Xác định tài liệu bị ảnh hưởng và source of truth

Một khác biệt có thể ảnh hưởng nhiều tài liệu. Trước khi sửa, lập danh sách artifact và xác định nơi quản lý dữ liệu chuẩn.

Ví dụ thông tin owner có thể xuất hiện trong:
- Service catalog.
- On-call schedule.
- Incident runbook.
- Escalation matrix.
- Handover package.
- Dashboard annotation.

Nếu service catalog là source of truth cho owner, các tài liệu khác nên tham chiếu hoặc được cập nhật theo quy trình đồng bộ. Không tạo một owner list mới trong mỗi runbook.

### Source of truth matrix

| Thông tin | Nguồn chuẩn thường gặp | Tài liệu tham chiếu |
|---|---|---|
| Service owner/tier | Service catalog | Runbook, ORR, dashboard |
| Architecture/component | Architecture repository | Dependency map, recovery plan |
| Runtime configuration | Config repository/platform | Runbook, deployment guide |
| Secret reference | Secret manager | Integration record, runbook |
| Certificate status | PKI/certificate manager | Service inventory |
| Vendor entitlement | Contract/vendor management | Support runbook |
| On-call routing | Paging platform/schedule | Incident runbook |
| SLI/SLO | SLO repository/service catalog | Dashboard, ORR |
| Capacity limit | Platform/cloud quota source | Capacity plan |
| Backup/restore policy | Backup platform/policy repository | Recovery runbook |
| Risk acceptance | Risk register/GRC system | ORR decision record |

Tên công cụ có thể khác nhau theo tổ chức. Quan trọng là biết nguồn chuẩn, owner, quyền cập nhật và cách phát hiện bản sao đã stale.

## 9. Cập nhật service profile và service catalog

Service profile giúp người đọc hiểu service làm gì, ai sở hữu, ai sử dụng và cách nhận hỗ trợ.

Sau vận hành ban đầu, kiểm tra:

- Service name, purpose và business capability.
- Service tier/criticality.
- Business owner, service owner, technical owner và backup.
- User/tenant scope và supported region.
- Production endpoint và support hours.
- On-call group, escalation path và service desk queue.
- Upstream/downstream dependency.
- Data classification và trust boundary.
- SLI/SLO và service status dashboard.
- Known issue, maintenance window và lifecycle state.

Nếu service thực tế có thêm consumer, tenant hoặc workflow so với thiết kế, cập nhật scope và dependency. Nếu owner thay đổi, đồng bộ source of truth và các đường dẫn tham chiếu.

Không đưa thông tin nhạy cảm như secret, internal admin credential hoặc dữ liệu khách hàng vào service catalog mở rộng quyền.

## 10. Cập nhật architecture và dependency map

Production có thể bộc lộ network path, failure domain hoặc integration khác với diagram thiết kế.

Các thông tin cần xem xét:
- Component thực tế và phiên bản.
- Request/event flow.
- Network path, ingress/egress, proxy và private endpoint.
- DNS, certificate, mTLS và trust boundary.
- Database, cache, queue, object storage và region.
- External provider, subprocessor và service tier.
- Failover path, shared dependency và single point of failure.
- Data flow và retention boundary.
- Control plane/runtime dependency.
- Recovery dependency và order.

### Khi nào cần cập nhật sơ đồ

- Một service mới xuất hiện trong trace hoặc network flow.
- Traffic thực tế đi qua gateway/proxy khác.
- Provider thay đổi endpoint hoặc region.
- Một component được chuyển sang managed service.
- Failover dùng path khác với primary.
- Một dependency có blast radius lớn hơn dự đoán.
- Data flow hoặc trust boundary thay đổi.
- Một workaround trở thành hoạt động vận hành lặp lại.

Architecture diagram cần ghi scope, environment, version/as-of date và owner. Nếu chỉ phản ánh một region, không trình bày như topology toàn hệ thống.

### Xác minh sơ đồ

Đối chiếu với deployment manifest, cloud inventory, network policy, trace, DNS và owner xác nhận. Không lấy một trace đơn lẻ làm topology hoàn chỉnh; cần phân biệt đường đi theo request class, region và failure mode.

## 11. Cập nhật runbook theo thao tác thực tế

Runbook là nơi khác biệt vận hành có thể gây hậu quả trực tiếp. Nếu operator làm theo bước sai, có thể kéo dài outage hoặc làm mất dữ liệu.

Các nguồn cập nhật:
- Bước diagnosis không đủ để phân biệt nguyên nhân.
- Lệnh không còn đúng với version/runtime.
- Quyền cần thiết khác với mô tả.
- Một thao tác cần thêm precondition.
- Recovery mất thời gian khác dự kiến.
- Workaround đã được dùng trong incident.
- Alert mới cần procedure.
- Vendor support yêu cầu thông tin cụ thể.
- Một bước có side effect hoặc rollback boundary chưa được ghi.

### Cấu trúc runbook update

Mỗi thay đổi nên ghi:
- Trigger và symptom.
- Scope/impact.
- Precondition và access.
- Diagnosis steps.
- Expected output và cách diễn giải.
- Action/command đã được kiểm chứng.
- Timeout/retry và giới hạn.
- Stop condition.
- Rollback/recovery.
- Post-check và business validation.
- Escalation và communication.
- Evidence/source và version áp dụng.

### Kiểm thử runbook

Sau khi sửa:
1. Người viết hoặc SME kiểm tra tính đúng kỹ thuật.
2. Một operator khác walkthrough theo nội dung.
3. Thực hiện trong môi trường phù hợp nếu có thao tác.
4. So sánh expected với actual.
5. Kiểm tra quyền truy cập link và công cụ.
6. Ghi gap còn lại.
7. Publish và thông báo.

Không dùng production để thử lệnh phá hủy hoặc thao tác chưa rõ. Dùng staging, dry-run hoặc bản sao cô lập khi phù hợp.

## 12. Cập nhật monitoring, alert và dashboard

Vận hành ban đầu giúp nhận ra tín hiệu nào hữu ích, tín hiệu nào gây noise và nơi còn thiếu khả năng phát hiện.

### Những khác biệt thường gặp

- Alert threshold quá nhạy gây paging liên tục.
- Threshold quá cao khiến người dùng thấy lỗi trước on-call.
- Metric không phân biệt region, tenant, version hoặc dependency.
- Dashboard thiếu queue age, saturation hoặc business outcome.
- Alert không có owner hoặc route sai nhóm.
- Alert không có runbook/action.
- Telemetry bị mất khi service degraded.
- Metric cardinality tăng do label không kiểm soát.
- Synthetic check xanh nhưng transaction thật lỗi.
- Alert suppression che mất một failure mode khác.

### Quy trình cập nhật

1. Xác định symptom hoặc blind spot bằng incident/metric.
2. Xác định tín hiệu cần có và mục đích của nó.
3. Chọn metric/log/trace hoặc synthetic check.
4. Định nghĩa scope, unit, aggregation, window và threshold.
5. Xác định owner, route, severity và runbook.
6. Kiểm tra alert bằng test event hoặc fault scenario.
7. Theo dõi false positive/false negative trong observation window.
8. Cập nhật dashboard, alert catalog và documentation.
9. Thông báo on-call và review sau một chu kỳ vận hành.

### Alert phải hành động được

Alert cần cho biết service/component, environment, region, severity, symptom, owner và runbook. Nếu một alert chỉ nói “latency high”, operator phải có cách phân biệt app, network hay dependency. Không đưa secret hoặc raw personal data vào label.

## 13. Cập nhật SLI/SLO và error budget

Dữ liệu production có thể cho thấy SLI đo chưa đúng hành trình người dùng hoặc SLO không phản ánh mục tiêu service.

Kiểm tra:
- SLI có đo outcome người dùng quan tâm không?
- Denominator có bao gồm đúng request/transaction không?
- Loại request lỗi hoặc synthetic có được xử lý nhất quán không?
- Measurement window và aggregation có phù hợp không?
- Có phân biệt internal failure với dependency/provider failure không?
- SLO target có dựa trên business requirement và khả năng thực tế không?
- Error budget alert có route đúng owner không?
- Burn-rate có bị nhiễu do traffic thấp hoặc batch window không?
- Dashboard có annotation cho deploy/incident không?

### Không thay SLO chỉ để làm báo cáo đẹp

Nếu production data cho thấy SLO không đạt, cần điều tra nguyên nhân và business impact. Thay target cần approval theo governance và rationale. SLI có thể cần sửa nếu phép đo sai, nhưng phải giữ historical interpretation và ghi thời điểm thay đổi để không làm mất khả năng so sánh.

Ví dụ, SLI availability trước đây tính HTTP 2xx của gateway nhưng bỏ qua giao dịch bị lỗi ở downstream. Nếu người dùng vẫn không hoàn thành được checkout, metric đó không đại diện success của hành trình. Cần định nghĩa lại business transaction success, backfill nếu có thể và ghi giới hạn so sánh trước/sau.

## 14. Cập nhật capacity và performance assumptions

Traffic production thường khác load test. Cần cập nhật các giả định từ quan sát đủ đại diện.

Thông tin cần xem:
- Peak và average request/transaction rate.
- Traffic mix theo endpoint, tenant, region và giờ.
- Payload size, concurrency và connection churn.
- CPU, memory, disk, network và database saturation.
- Queue arrival/processing rate và oldest message age.
- Cache hit/miss và cold start effect.
- Retry amplification và reconnect burst.
- Vendor quota, rate limit và cost.
- Autoscaling delay, warm-up và minimum replica.
- Headroom trong rolling restart/failover.

### Khi cập nhật capacity plan

Ghi thời gian quan sát, release version, workload mix, sample size và điều kiện. Phân biệt một peak bất thường với baseline mới. Nếu capacity threshold thay đổi, kiểm tra autoscaler, alert, quota và cost guardrail. Không tăng limit mà chưa đánh giá ảnh hưởng đến downstream dependency.

## 15. Cập nhật configuration và runtime behavior

Production có thể dùng override, environment variable hoặc platform default khác staging. Cần ghi rõ cấu hình có hiệu lực và source of truth.

Cập nhật khi phát hiện:
- Config key không còn dùng.
- Default value khác runtime.
- Environment override bị thiếu.
- Feature flag khác với plan.
- Timeout/retry/circuit breaker chưa phản ánh actual behavior.
- Secret/certificate version không được reload.
- Config drift giữa replica/region.
- Config change không có audit hoặc rollback.

### Nội dung cần ghi

- Tên config và mục đích.
- Source of truth và owner.
- Default/allowed range.
- Environment/region override.
- Runtime effective value hoặc cách xác minh.
- Change process và approval.
- Secret reference (không ghi secret value).
- Validation và rollback.
- Tác động nếu sai.

Nếu runtime value khác hồ sơ, điều tra change/audit trước. Không đưa giá trị production nhạy cảm vào tài liệu có quyền truy cập rộng.

## 16. Cập nhật security, access và data handling

Operational learning có thể phát hiện role quá rộng, remote access không có audit, dữ liệu thực tế nhạy cảm hơn dự kiến hoặc credential rotation ảnh hưởng consumer.

Cập nhật:
- Principal, role, resource scope và owner.
- JIT/break-glass procedure.
- Approval và audit evidence.
- Vendor access/session control.
- Secret/certificate reference và rotation dependency.
- Data classification, flow, retention và residency.
- Logging/redaction requirement.
- Security incident contact và notification path.
- Revocation/decommission procedure.
- Access review cadence.

Không ghi credential hoặc nội dung điều tra nhạy cảm vào tài liệu chung. Nếu phát hiện compromise, kích hoạt security incident process trước khi sửa documentation. Hồ sơ sau đó ghi kết quả đã được phép công bố, control và link restricted evidence.

## 17. Cập nhật dependency, vendor và contact

Vendor/API/partner có thể thay đổi behavior, support tier, endpoint, quota hoặc contact sau go-live.

Kiểm tra:
- Product/service/edition đang dùng.
- Account, tenant, region và endpoint.
- API/SDK version và deprecation notice.
- Quota, rate limit và support entitlement.
- Primary/backup contact và emergency channel.
- Status page và maintenance notification.
- Data processing/subprocessor.
- Vendor case ID và response behavior.
- Fallback và escalation path.

Nếu contact không phản hồi hoặc entitlement khác hợp đồng, ghi finding và giao vendor relationship owner xác minh. Không tự thay contact bằng địa chỉ tìm thấy trên Internet khi chưa xác thực quyền hỗ trợ.

## 18. Cập nhật backup, restore và recovery procedure

Sau restore drill hoặc incident, thời gian và trình tự phục hồi thực tế có thể khác tài liệu.

Cập nhật:
- Backup scope, frequency và retention.
- Restore point và source of truth.
- Recovery order giữa database, key, identity, network và application.
- Access/approval cần thiết.
- RTO/RPO target và actual result.
- Provisioning time, data retrieval và replay.
- Integrity check và business reconciliation.
- Failover/failback condition.
- Vendor dependency và support escalation.
- Recovery limitation và known issue.

Không điều chỉnh RTO/RPO trong tài liệu chỉ vì một lần diễn tập không đạt. Ghi actual result, tìm nguyên nhân và đưa corrective action. Target chỉ thay đổi qua quyết định có thẩm quyền và business impact assessment.

## 19. Cập nhật incident, support và known issues

Incident đầu tiên thường bộc lộ những symptom, query hoặc workaround chưa có trong runbook. Sau post-incident review, cập nhật hồ sơ phù hợp.

Một known issue record cần:
- ID, title và service/version.
- Symptom và cách nhận biết.
- Scope/impact.
- Trigger hoặc điều kiện xuất hiện.
- Workaround đã xác minh.
- Rủi ro và giới hạn của workaround.
- Owner và escalation.
- Fix status/target version nếu đã biết.
- Review/expiry date.
- Evidence và incident reference.

Không ghi workaround chưa kiểm chứng như một bước chuẩn. Đánh dấu rõ temporary, có giới hạn và người phê duyệt. Khi fix được phát hành, kiểm tra version, regression và retire known issue theo quy trình.

### Support feedback

Phân tích ticket theo category, thời gian xử lý, lần chuyển nhóm và câu hỏi lặp lại. Nếu support thường xuyên hỏi cách reset token hoặc xác định tenant, có thể cần bổ sung runbook hoặc service catalog field. Không copy dữ liệu cá nhân của khách hàng vào tài liệu dùng chung.

## 20. Cập nhật ownership và responsibility matrix

Vận hành ban đầu có thể cho thấy một task không thuộc nhóm nào, hai nhóm cùng nghĩ nhóm kia chịu trách nhiệm hoặc người trực không có quyền thực hiện.

Cập nhật:
- Service owner và accountable role.
- Technical component owner.
- Operational/on-call owner.
- Data/security/vendor owner.
- Primary/secondary/backup contact.
- Decision authority và escalation.
- Support hours và coverage.
- Handover boundary giữa nhóm phát triển và vận hành.

Một finding về ownership cần có quyết định phân công, không chỉ thay tên trong tài liệu. Xác minh người/nhóm nhận nhiệm vụ đồng ý, có quyền, kỹ năng và coverage cần thiết.

## 21. Quản lý tài liệu như một artifact có vòng đời

Mỗi hồ sơ cần có owner, trạng thái, version, ngày review và liên kết đến nguồn chuẩn.

Metadata khuyến nghị:
- Document ID/title.
- Service/component và scope.
- Owner/maintainer.
- Reviewer/approver nếu cần.
- Version và change reference.
- Created/updated/reviewed date.
- Status: draft, reviewed, published, superseded, retired.
- Source of truth và related artifacts.
- Classification/access level.
- Review cadence/trigger.
- Evidence reference.

Không cần thêm metadata trùng lặp nếu repository đã quản lý tự động. Điều quan trọng là người đọc biết tài liệu hiện hành ở đâu và ai chịu trách nhiệm.

### Version và lịch sử

- Mỗi thay đổi có commit/change record hoặc revision history.
- Mô tả ngắn nội dung và lý do.
- Liên kết finding/incident/test liên quan.
- Giữ bản cũ theo retention policy.
- Đánh dấu superseded khi thay thế.
- Không sửa lặng lẽ nội dung có ảnh hưởng đến thao tác production.

## 22. Review và phê duyệt thay đổi hồ sơ

Mức review phụ thuộc nội dung và tác động. Sửa typo có thể chỉ cần owner review; thay đổi command restore, access role hoặc security procedure cần chuyên gia và approval phù hợp.

### Ma trận review tham khảo

| Loại thay đổi | Reviewer thường cần |
|---|---|
| Service profile/owner | Service owner, support/operations |
| Architecture/dependency | Technical/architecture owner, platform |
| Runbook thao tác production | Operator/SME, service owner |
| Backup/restore | Database/data owner, recovery owner |
| Security/access/data flow | Security/IAM/privacy owner |
| SLI/SLO/alert | SRE/service owner/on-call |
| Capacity/quota | Platform/performance/finance khi cần |
| Vendor/support | Vendor relationship/procurement |
| Customer communication | Business/support/communications |
| Risk/exception | Risk owner và approver theo authority |

### Review checklist

- Nội dung phản ánh trạng thái đã phê duyệt chưa?
- Evidence và source có thể truy cập không?
- Scope/version/environment có rõ không?
- Bước thao tác có precondition và stop condition không?
- Có tạo risk mới hoặc mâu thuẫn tài liệu khác không?
- Link, command, contact và owner còn hoạt động không?
- Có secret hoặc dữ liệu nhạy cảm không?
- Operator khác có thể dùng nội dung không cần hỏi tác giả không?
- Có cần đào tạo hoặc thông báo không?

## 23. Xác minh tài liệu sau khi cập nhật

Review nội dung là cần thiết nhưng chưa đủ. Phải kiểm tra khả năng sử dụng trong tình huống thực tế.

### Phương pháp xác minh

- **Desk review:** SME kiểm tra logic và nguồn.
- **Walkthrough:** operator lần theo các bước và chỉ ra thiếu sót.
- **Tabletop:** dùng scenario để kiểm tra quyết định và escalation.
- **Technical test:** chạy lệnh/query/health check trong môi trường an toàn.
- **Synthetic validation:** kiểm tra alert, route và business flow.
- **Rehearsal:** diễn tập toàn bộ quy trình với vai trò thực tế.
- **Link/access test:** xác nhận người dùng mục tiêu có thể mở tài liệu và công cụ.

### Tiêu chí hoàn tất

- Nội dung đúng với version và scope.
- Tất cả link và reference quan trọng truy cập được.
- Command hoặc query được kiểm tra trong môi trường phù hợp.
- Owner/backup và escalation path đã xác nhận.
- Expected result và failure branch rõ.
- Operator không cần kiến thức ngầm của tác giả.
- Evidence được lưu và finding liên quan cập nhật.
- Người dùng mục tiêu được thông báo hoặc đào tạo nếu cần.

Nếu không thể test một bước vì thiếu môi trường, ghi rõ chưa xác minh, không đánh dấu verified.

## 24. Publish và truyền thông thay đổi

Tài liệu mới chỉ có tác dụng khi người cần dùng biết nó đã thay đổi và có thể truy cập đúng bản.

### Publish

- Đưa nội dung vào repository/catalog chuẩn.
- Kiểm tra version, title, scope và owner.
- Cập nhật link từ service catalog/runbook index.
- Đánh dấu bản cũ superseded hoặc retired.
- Xác minh permission và discoverability.
- Lưu change/evidence reference.

### Thông báo

Thông báo cho:
- On-call và support đang trực.
- Service/component owner.
- SRE/platform/security/data team liên quan.
- Vendor coordinator nếu có thay đổi liên hệ.
- Business operation nếu quy trình người dùng thay đổi.
- Nhóm khác có dependency.

Nội dung thông báo cần nêu điều gì thay đổi, lý do, khi nào hiệu lực, ai bị ảnh hưởng, action cần thực hiện và nơi xem bản hiện hành. Với thay đổi khẩn cấp, dùng kênh incident/change theo policy và bổ sung revision chính thức sau đó.

## 25. Quản lý tài liệu stale và nội dung không còn áp dụng

Tài liệu stale có thể nguy hiểm hơn tài liệu thiếu vì operator tin rằng nội dung đã được xác nhận.

Dấu hiệu:
- Owner không còn ở nhóm.
- Link hoặc portal không truy cập được.
- Endpoint, command hoặc API version đã thay đổi.
- Contact/entitlement hết hạn.
- Runbook có bước không còn tồn tại.
- Architecture không khớp runtime.
- SLI/SLO hoặc alert không còn được dùng.
- Document chưa review sau incident/change lớn.

### Cách xử lý

1. Đánh dấu needs-review hoặc stale theo workflow.
2. Xác định mức độ rủi ro nếu tiếp tục dùng.
3. Cảnh báo operator nếu nội dung có thể gây thao tác sai.
4. Giao owner và review deadline.
5. Cập nhật, supersede hoặc retire.
6. Xác minh link tham chiếu và người dùng.
7. Ghi lịch sử và đóng finding.

Không xóa tài liệu cũ nếu cần giữ lịch sử audit; đánh dấu trạng thái và trỏ đến bản thay thế.

## 26. Theo dõi action và residual risk phát sinh từ production

Không phải khác biệt nào cũng được xử lý ngay. Một số cần remediation, một số cần workaround hoặc risk acceptance.

Mỗi action cần:
- Finding/risk ID.
- Expected/observed/evidence.
- Severity/impact và uncertainty.
- Một accountable owner.
- Due date và milestone.
- Dependency/blocker.
- Acceptance criteria.
- Verification owner.
- Risk approver nếu cần.
- Review/expiry date.
- Status và audit trail.

### Trạng thái tham khảo

- New: mới ghi nhận.
- Triaging: đang xác minh và phân loại.
- Planned: có owner và kế hoạch.
- In progress: đang thực hiện.
- Blocked: phụ thuộc điều kiện cụ thể.
- Ready for verification: thay đổi đã hoàn thành.
- Verified: tiêu chí đạt và có evidence.
- Accepted risk: có quyết định hợp lệ và thời hạn.
- Reopened: kiểm chứng thất bại hoặc vấn đề tái xuất.
- Closed: kết thúc theo quy trình, giữ lịch sử.

Không đóng action chỉ vì tài liệu đã được sửa. Nếu nội dung mô tả procedure mới, cần walkthrough hoặc test để chứng minh operator có thể dùng.

## 27. Cập nhật theo chu kỳ và theo sự kiện

Một số hồ sơ cần review theo cadence; một số cần cập nhật ngay khi có trigger.

### Review định kỳ

Có thể theo tháng/quý hoặc cadence được tổ chức quy định:
- Service profile và owner.
- Architecture/dependency map.
- Vendor contact/entitlement.
- Runbook và link.
- Alert inventory và routing.
- Capacity assumptions.
- Recovery/RTO/RPO.
- Access and secret lifecycle.
- Known issues và residual risk.

### Trigger review ngay

- Incident hoặc near miss.
- Release, migration hoặc architecture change.
- Thay đổi SLI/SLO hoặc traffic pattern.
- Vendor/API/contract/region change.
- Security finding hoặc access anomaly.
- Restore/failover exercise.
- On-call/ownership change.
- Customer journey hoặc product feature change.
- Audit finding hoặc regulatory update.
- Runbook walkthrough phát hiện bước sai/thiếu.

Review cadence không thay thế trigger-based update. Một runbook có thao tác sai cần sửa ngay, không đợi đến kỳ review hàng quý.

## 28. Đo lường chất lượng cập nhật hồ sơ

Metrics giúp biết vòng phản hồi có hoạt động không và tài liệu có được duy trì.

Chỉ số tham khảo:
- Tỷ lệ finding có evidence, scope và owner.
- Thời gian từ phát hiện đến triage.
- Thời gian từ xác minh đến publish.
- Tỷ lệ action được đóng sau verification.
- Tỷ lệ runbook critical được walkthrough trong kỳ.
- Tỷ lệ owner/contact đã xác minh.
- Tỷ lệ link/tài liệu còn truy cập được.
- Số hồ sơ stale theo criticality.
- Số incident liên quan documentation defect.
- Số recurrence của cùng finding.
- Tỷ lệ change có tài liệu đồng bộ.
- Tỷ lệ on-call/support nhận thông báo thay đổi.
- Số known issue quá hạn review.
- Tỷ lệ alert có runbook và owner.

Không tối ưu số lượng document update hoặc tốc độ publish bằng cách bỏ review. Đo cả chất lượng và hiệu quả: operator có tìm được thông tin, xử lý nhanh hơn và tránh lỗi lặp lại hay không.

## 29. Ví dụ: runbook database failover khác thực tế

Sau go-live, database failover diễn ra thường xuyên hơn dự kiến. Runbook ghi ứng dụng tự phục hồi trong 2 phút; telemetry cho thấy pool connection cũ mất 7 phút để hết timeout, và worker tiếp tục retry trong lúc database primary đổi node.

### Phát hiện

- Expected: API và worker phục hồi trong 2 phút.
- Observed: synthetic order transaction phục hồi sau 8 phút.
- Evidence: database failover event, pool metrics, retry logs, worker lag và synthetic trace.
- Impact: user request timeout và queue age tăng; recovery vượt target nội bộ.
- Hypothesis: pool validation và reconnect backoff chưa phù hợp với failover behavior.

### Xử lý

1. Mở finding liên kết các incident tương ứng.
2. DBA xác nhận failover timeline và endpoint behavior.
3. Application owner kiểm tra pool validation, connect timeout và retry budget.
4. SRE xác định SLI phục hồi và alert cho recovery duration.
5. Thử thay đổi trong staging với failover simulation.
6. Xác minh request/job không bị duplicate và connection storm không xảy ra.
7. Qua change approval và rollout có kiểm soát.
8. Cập nhật runbook với symptom, query, action, stop condition và expected recovery.
9. Cập nhật recovery expectation dựa trên evidence và quyết định SLO/RTO có thẩm quyền.
10. Operator khác walkthrough và xác nhận bản mới dùng được.

Không chỉ thay con số 2 phút thành 8 phút. Cần xử lý nguyên nhân nếu có thể và phân biệt target với actual recovery time.

## 30. Ví dụ: traffic thực tế làm thay đổi capacity và alert

Trong hypercare, service nhận traffic tập trung vào một tenant lớn. Average request rate thấp hơn dự báo nhưng burst concurrency và payload size cao hơn load test. Alert CPU không kích hoạt, trong khi connection pool wait và queue age tăng.

### Khác biệt phát hiện

- Workload mix không đại diện trong load test.
- Dashboard không có dimension tenant/cohort.
- Alert dựa trên CPU nhưng bottleneck là connection acquisition.
- Capacity plan không tính burst và retry amplification.
- Runbook chưa có cách xác định tenant gây pressure.

### Cập nhật hồ sơ

- Ghi traffic profile theo tenant với dữ liệu đã tổng hợp và kiểm soát quyền.
- Bổ sung connection pool wait, queue age và saturation signals.
- Cập nhật dashboard và alert owner/route.
- Cập nhật capacity model, burst assumptions và headroom.
- Bổ sung runbook triage tenant, throttling và escalation.
- Kiểm thử alert bằng workload đại diện.
- Đánh giá fairness và business impact trước khi giới hạn tenant.

Nếu thay đổi threshold hoặc throttle policy, cần change approval và communication phù hợp. Không thêm label chứa customer identifier nhạy cảm vào metric nếu có nguy cơ cardinality hoặc privacy issue.

## 31. Ví dụ: support phát hiện contact và escalation đã stale

Trong incident đầu tiên, support mở ticket với vendor qua contact cũ; email bounce và portal yêu cầu account reference khác. Internal owner cũng đã chuyển nhóm.

### Xử lý

1. Ghi incident reference và thời gian chậm escalation.
2. Vendor relationship owner xác minh portal, account và entitlement.
3. Procurement đối chiếu hợp đồng và support tier hiện hành.
4. Service owner xác định internal primary/backup owner.
5. Cập nhật vendor inventory source of truth và support runbook reference.
6. Thử quyền mở case bằng account tổ chức theo quy trình an toàn.
7. Kiểm tra emergency channel và escalation path.
8. Thông báo on-call/support và thu hồi link cũ.
9. Thêm contact verification vào cadence và renewal trigger.
10. Đóng finding sau khi contact được xác minh và operator walkthrough đạt.

Không lưu email cá nhân hoặc thông tin nhạy cảm rộng hơn nhu cầu. Dùng role mailbox/portal và phân quyền phù hợp.

## 32. Mẫu discrepancy và documentation change record

Có thể dùng cấu trúc dữ liệu hoặc ticket tương đương:

~~~yaml
discrepancy:
  id: OPS-DOC-2026-018
  service: order-service
  source:
    type: incident
    reference: INC-1088
    environment: production
    observed_at: "2026-11-29T10:14:00+07:00"
  document:
    id: RUNBOOK-DB-FAILOVER
    version: "2.3"
    section: "Connection recovery"
  expected: "Connection pool phục hồi trong 2 phút"
  observed: "Synthetic transaction phục hồi sau 8 phút"
  evidence:
    - "evidence://incident/INC-1088/timeline"
    - "evidence://metrics/order-db-pool"
  impact: "API timeout và queue age tăng trong failover"
  classification: operational-gap
  priority: high
  owner: order-service-owner
  action:
    - "Kiểm tra pool validation và reconnect policy"
    - "Diễn tập failover trong staging"
    - "Cập nhật runbook sau khi behavior được xác minh"
  acceptance_criteria:
    - "Failover test đạt recovery target đã phê duyệt"
    - "Không có duplicate side effect"
    - "Operator walkthrough đạt"
  verification_owner: sre-reviewer
  status: in_progress

documentation_change:
  id: DOC-CHANGE-2026-041
  artifact: RUNBOOK-DB-FAILOVER
  source_of_truth: "operations-repository"
  reason: "Cập nhật theo evidence từ INC-1088"
  reviewers:
    - database-owner
    - application-owner
    - oncall-representative
  approval: change-record://CHG-2041
  version_from: "2.3"
  version_to: "2.4"
  published_at: null
  validation:
    method: operator-walkthrough
    status: pending
~~~

Ví dụ minh họa. Link evidence, ID, owner, approval và version cần trỏ đến hệ thống thực. Không đưa secret, raw customer payload hoặc nội dung restricted vào record dùng chung.

## 33. Những sai lầm thường gặp

- **Sửa tài liệu theo một quan sát đơn lẻ:** biến nhiễu thành quy trình chính thức.
- **Cập nhật tài liệu để hợp thức hóa runtime drift:** che giấu thay đổi chưa được phê duyệt.
- **Chỉ sửa runbook mà không sửa nguyên nhân hệ thống:** vấn đề tiếp tục tái diễn.
- **Chỉ sửa runtime mà không cập nhật hồ sơ:** operator vẫn dùng hướng dẫn cũ.
- **Không xác định source of truth:** owner, endpoint và contact lệch giữa nhiều nơi.
- **Không ghi version/scope:** tài liệu đúng với một region bị hiểu là đúng toàn hệ thống.
- **Không giữ evidence:** không thể giải thích vì sao nội dung thay đổi.
- **Ghi hypothesis như fact:** tạo hướng xử lý sai.
- **Không kiểm thử runbook mới:** lệnh hoặc quyền có thể không hoạt động.
- **Không thông báo thay đổi:** on-call tiếp tục dùng bản cũ.
- **Để tài liệu stale không có cảnh báo:** operator tin vào hướng dẫn nguy hiểm.
- **Sửa SLO để làm đẹp báo cáo:** che giấu service chưa đạt mục tiêu.
- **Đưa secret hoặc dữ liệu khách hàng vào tài liệu:** mở thêm bề mặt rò rỉ.
- **Đóng finding khi đã publish:** chưa xác minh người dùng có thể áp dụng.
- **Không review sau incident:** cùng một sai lệch xuất hiện ở lần sau.
- **Chỉ cập nhật tài liệu theo lịch:** bỏ lỡ thay đổi khẩn cấp cần xử lý ngay.

## 34. Bằng chứng cần có trong Operational Readiness Review

ORR và các review sau go-live cần xác nhận vòng phản hồi từ production đến hồ sơ có hoạt động.

| Nhóm bằng chứng | Nội dung cần xem | Câu hỏi review |
|---|---|---|
| Operational findings | Expected/observed, source, time, scope và impact | Khác biệt có được ghi nhận cụ thể không? |
| Evidence provenance | Incident/alert/test/change reference và access | Có thể truy ngược nguồn và xác minh không? |
| Triage/risk | Classification, priority, uncertainty và decision | Có phân biệt drift với documentation defect không? |
| Source of truth | Artifact owner, canonical repository và related references | Biết nơi nào là bản chuẩn không? |
| Change control | Review, approval, version và change record | Thay đổi có được quản lý theo mức tác động không? |
| Runbook validation | Walkthrough, technical test và operator feedback | Người trực khác có thể làm theo không? |
| Monitoring update | Metric, threshold, route, dashboard và test result | Alert mới có phát hiện đúng symptom không? |
| Architecture/dependency | Diagram, data flow, endpoint, owner và failure domain | Hồ sơ phản ánh topology production đã xác minh chưa? |
| Security/access | Role, data flow, secret reference và audit | Quyền và dữ liệu được mô tả an toàn, chính xác không? |
| Capacity/recovery | Workload profile, headroom, RTO/RPO và drill result | Giả định có dựa trên vận hành thực tế không? |
| Ownership/vendor | Owner, backup, contact, entitlement và escalation | Người trực biết ai chịu trách nhiệm và liên hệ ai không? |
| Publication/communication | Version, link, audience và notification | Người dùng mục tiêu có biết và truy cập được bản mới không? |
| Staleness/metrics | Review date, stale status, recurrence và update lead time | Hồ sơ có được duy trì và kiểm soát độ cũ không? |
| Residual actions | Finding, owner, due date, verification và risk acceptance | Khoảng thiếu còn lại có được theo dõi không? |

Bằng chứng có thể gồm incident review, alert/test record, architecture diff, service catalog revision, runbook walkthrough, change approval, dashboard validation, access review, vendor contact verification và action register. Giữ quyền truy cập theo classification và không đưa dữ liệu nhạy cảm không cần thiết vào ORR pack.

### Câu hỏi review sau go-live

- Có quy trình thu thập khác biệt từ on-call, support, monitoring và business không?
- Finding có expected, observed, evidence, scope và impact không?
- Runtime drift có được phân biệt với documentation defect và design gap không?
- Tài liệu nào là source of truth cho owner, endpoint, SLO, contact và configuration?
- Mỗi finding có owner, priority, due date và decision không?
- Thay đổi runtime có change approval và verification riêng không?
- Architecture, runbook, monitoring, capacity, security và vendor inventory có được đồng bộ khi cần không?
- Runbook mới đã được operator khác walkthrough/test chưa?
- Alert/dashboard update có được kiểm tra routing và false positive/negative không?
- Nội dung mới đã publish đúng repository và thông báo đến on-call/support chưa?
- Tài liệu cũ được supersede hoặc retire có kiểm soát không?
- Known issue, residual risk và workaround có owner cùng review/expiry date không?
- Có metrics để phát hiện stale documentation và recurrence không?
- Incident/action sau go-live có được theo dõi đến khi verification đạt không?

## 35. Checklist cập nhật hồ sơ từ vận hành ban đầu

1. Khác biệt có source, timestamp, service version, environment và scope rõ không?
2. Expected và observed có được mô tả bằng facts và evidence không?
3. Hypothesis, assumption và unknown có được đánh dấu riêng không?
4. Đã phân loại documentation defect, operational drift, design gap hay unknown chưa?
5. Có đánh giá impact, priority, uncertainty và risk không?
6. Runtime state có được xác minh trước khi sửa hồ sơ không?
7. Đã xác định source of truth và tất cả artifact bị ảnh hưởng chưa?
8. Có owner và reviewer phù hợp cho từng loại thay đổi không?
9. Runtime/config/security change có approval và change record riêng không?
10. Service profile, architecture và dependency map có phản ánh trạng thái được phê duyệt không?
11. Runbook có trigger, precondition, step, expected result, stop condition và recovery không?
12. Monitoring/alert/SLO có metric, threshold, owner, route và test evidence không?
13. Capacity, quota, workload profile và recovery assumptions có được cập nhật theo dữ liệu đại diện không?
14. Security, access, data flow và vendor contact có được kiểm tra quyền và tính hiện hành không?
15. Known issue/workaround/risk có scope, owner, limitation và expiry/review date không?
16. Nội dung có version, change reference, source và review date không?
17. Operator khác đã walkthrough hoặc test các bước quan trọng chưa?
18. Tài liệu đã publish đúng source of truth và link cũ được xử lý chưa?
19. On-call, support và stakeholder cần thiết đã được thông báo/đào tạo chưa?
20. Finding chỉ được đóng sau khi acceptance criteria và evidence of effectiveness đạt chưa?
21. Stale content, recurrence và overdue action có được theo dõi không?

Cập nhật hồ sơ từ các khác biệt phát hiện trong vận hành ban đầu giúp tổ chức biến kinh nghiệm production thành thông tin có thể dùng lại. Khi mỗi sai lệch được xác minh bằng evidence, runtime drift được xử lý qua change control, source of truth được duy trì, runbook và monitoring được kiểm chứng, người vận hành nhận thông báo và action được đóng bằng kết quả thực tế, hồ sơ tiếp tục phản ánh dịch vụ đang chạy và hỗ trợ quyết định vận hành an toàn sau go-live.

