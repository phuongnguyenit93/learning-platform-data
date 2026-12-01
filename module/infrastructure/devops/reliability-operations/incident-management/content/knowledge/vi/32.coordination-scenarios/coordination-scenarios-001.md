# Cảnh báo dồn dập nhưng chưa xác định được dịch vụ gây lỗi

## Mục tiêu học tập

Sau khi hoàn thành bài học và tình huống diễn tập, người học có thể:

1. Nhận biết alert storm và phân biệt số lượng cảnh báo với mức độ tác động thực tế tới người dùng/dịch vụ.
2. Tổ chức triage khi nhiều cảnh báo từ nhiều hệ thống xuất hiện đồng thời nhưng chưa xác định được service khởi phát.
3. Chuẩn hóa, nhóm và tương quan alert theo thời gian, symptom, resource, dependency, region, customer journey và change.
4. Dựng situation picture chung với các thông tin đã xác minh, giả thuyết, unknowns, phạm vi ảnh hưởng và owner.
5. Quyết định declare incident và severity theo impact/urgency, không chờ biết root cause.
6. Thiết lập Incident Command, phân vai, bridge, kênh phối hợp và nhịp cập nhật để nhiều team làm việc đồng bộ.
7. Xác định service/dependency owners, yêu cầu evidence đúng người và điều phối các nhánh điều tra song song.
8. Phân biệt symptom cascade, shared dependency failure, monitoring noise, correlated event và nguyên nhân có bằng chứng.
9. Dùng timeline, dependency map, alert correlation và hypothesis log để tránh chẩn đoán vội.
10. Chọn containment/mitigation có kiểm soát, giới hạn blast radius, ghi rõ preconditions, stop conditions và rollback.
11. Truyền thông nội bộ và bên ngoài bằng facts đã xác minh, nêu rõ unknowns và thời điểm cập nhật tiếp theo.
12. Xác nhận recovery theo critical user journeys, region/tenant/client scope và evidence độc lập.
13. Ghi decision log, handoff, action owners và follow-up để duy trì continuity khi incident kéo dài.
14. Điều phối debrief, xác định gap trong alerting/service mapping/ownership/runbook và chuyển thành cải tiến có thể kiểm chứng.

Bài thuộc chương **Tình huống phối hợp** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này dùng tình huống **cảnh báo dồn dập nhưng chưa xác định được dịch vụ gây lỗi** để thực hành điều phối dưới điều kiện chưa chắc chắn.

> **Nguyên tắc:** Không cần biết root cause mới có thể declare incident, tổ chức command và bảo vệ người dùng. Hãy quản lý impact trước, tạo một bức tranh chung bằng evidence, phân nhánh điều tra và chỉ thực hiện mitigation khi hiểu target, phạm vi và rủi ro. Alert count là tín hiệu để triage, không phải severity.

Tất cả service, alert, thời gian, metric, customer segment, dependency, role và incident ID trong bài là **giả định phục vụ đào tạo**. Các con số không phải threshold/SLO/severity policy mặc định. Trong môi trường thật, áp dụng incident policy, authority matrix, service catalog, escalation path và communication policy của tổ chức.

---

## 1. Bối cảnh tình huống

Một ngày làm việc bình thường, monitoring platform bắt đầu gửi nhiều cảnh báo trong vài phút. Các cảnh báo đến từ Gateway, Checkout, Customer API, Identity, Queue Platform và Database Observability. Một số alert báo latency, một số báo timeout, queue backlog, connection saturation và elevated 5xx.

On-call engineer nhận nhiều page liên tiếp. Các team bắt đầu mở dashboard riêng. Chat channel có nhiều giả thuyết trái ngược:
- Gateway cho rằng upstream chậm.
- Checkout cho rằng Identity đang lỗi.
- Database team thấy connection count tăng nhưng chưa thấy database down.
- Queue team thấy backlog nhưng consumer vẫn chạy.
- Customer Support nhận một số phản ánh login và checkout chậm.
- Change calendar có một deployment gần thời điểm alert đầu tiên, nhưng chưa có bằng chứng liên hệ.

Tại thời điểm bắt đầu, chưa xác định được service nào là nguồn gây lỗi. Có thể có một dependency chung, nhiều failure độc lập, một monitoring change tạo noise hoặc một incident lan truyền qua nhiều tầng.

### 1.1. Dữ kiện ban đầu giả định

| Thời điểm UTC | Tín hiệu | Nguồn | Trạng thái ban đầu |
| --- | --- | --- | --- |
| 09:02 | Gateway p95 latency tăng | Gateway monitoring | Alert firing |
| 09:03 | Checkout timeout tăng | Checkout SLI | Alert firing |
| 09:04 | Identity request latency tăng | Identity dashboard | Alert firing |
| 09:05 | Queue backlog tăng | Queue monitoring | Alert firing |
| 09:06 | Database connection utilization tăng | Database monitoring | Warning |
| 09:07 | Customer Support nhận report login chậm | Support queue | Reports đang được xác minh |
| 09:08 | Một deployment hoàn tất | Change system | Correlation chưa rõ |

Các mốc thời gian chỉ minh họa cách dựng timeline. Chúng chưa chứng minh deployment hoặc một service cụ thể gây ra sự cố.

### 1.2. Điều đã biết và chưa biết

**Đã biết:**
- Nhiều hệ thống có tín hiệu bất thường gần nhau về thời gian.
- Có một số customer reports về login/checkout.
- Alert đến từ nhiều lớp của hệ thống.
- Một change gần thời điểm bắt đầu.

**Chưa biết:**
- Impact thực tế theo user journey, region và tenant.
- Alert nào là symptom, alert nào là failure độc lập.
- Service/dependency khởi phát.
- Có bao nhiêu customer bị ảnh hưởng.
- Deployment có liên quan hay chỉ trùng thời điểm.
- Các recovery/mitigation options an toàn.

### 1.3. Nhiệm vụ của nhóm

Nhóm phải:
- Xác định có cần declare incident không.
- Thiết lập command structure và shared channel.
- Tạo alert correlation map.
- Phân công các nhánh điều tra.
- Xác định impact và severity theo policy.
- Chọn bước containment an toàn nếu đủ evidence.
- Cập nhật SITREP và stakeholder.
- Xác minh recovery.
- Ghi lại lessons và remediation.

## 2. Vì sao alert storm khó điều phối?

Alert storm có thể làm mất khả năng nhìn thấy tín hiệu quan trọng. Khi hàng trăm alert xuất hiện, người trực dễ chuyển từ điều tra impact sang xử lý từng notification.

### 2.1. Alert count không phải incident count

Một service failure có thể tạo:
- Alert từ gateway.
- Alert từ từng downstream service.
- Alert theo từng region.
- Alert theo từng instance/pod.
- Queue/DB saturation alerts.
- Synthetic test failures.
- Customer tickets.

Một incident có thể tạo nhiều alert. Ngược lại, một alert tổng hợp có thể che nhiều failure độc lập.

### 2.2. Symptom cascade

Khi một dependency chậm:
1. Request ở upstream giữ tài nguyên lâu hơn.
2. Connection pool hoặc worker concurrency giảm headroom.
3. Timeout/retry tăng.
4. Queue backlog tăng.
5. Gateway latency và error rate tăng.
6. Nhiều alert đồng thời xuất hiện.

Service phát alert nhiều nhất không nhất thiết là service khởi phát. Nó có thể là service chịu impact lớn nhất.

### 2.3. Monitoring noise hoặc instrumentation change

Alert storm cũng có thể do:
- Threshold vừa thay đổi.
- Label/cardinality sai.
- Duplicate rule.
- Monitoring pipeline replay.
- Clock skew.
- Missing suppression/dedup.
- Deployment thay metric name.
- Synthetic test cấu hình sai.

Không mặc định mọi alert đều phản ánh customer impact; cũng không bỏ qua alert chỉ vì có thể là noise.

### 2.4. Nhiều failure độc lập

Cũng có khả năng nhiều sự cố xảy ra cùng lúc, nhất là khi:
- Có thay đổi diện rộng.
- Shared infrastructure gặp vấn đề.
- Một external event ảnh hưởng nhiều dependency.
- Monitoring system có lỗi đồng thời với service failure.

Triage phải giữ khả năng nhiều incident cho tới khi evidence cho phép nhóm hoặc tách.

## 3. Nguyên tắc điều phối khi chưa biết service gây lỗi

### 3.1. Quản lý impact trước khi tìm root cause

Incident declaration dựa trên impact/urgency theo policy, không phụ thuộc đã biết nguyên nhân hay chưa. Nếu critical user journey đang suy giảm, tổ chức response ngay cả khi chưa xác định component.

### 3.2. Một shared situation picture

Mọi team cần cùng sử dụng:
- Một incident ID hoặc incident record chính.
- Một timeline có timezone.
- Một decision log.
- Một impact statement.
- Một danh sách hypotheses.
- Một danh sách owners và open actions.
- Một kênh command/bridge chính thức.

Các team có thể giữ dashboard và workstream riêng, nhưng phải đồng bộ kết luận vào incident record.

### 3.3. Phân biệt facts, hypotheses và actions

- Fact: metric/log/customer report đã được xác minh.
- Hypothesis: giải thích đang được kiểm tra.
- Unknown: dữ liệu chưa có.
- Decision: lựa chọn được người có authority chấp thuận.
- Action: việc cần làm, owner và deadline.
- Result: outcome quan sát sau action.

Không biến giả thuyết trong chat thành kết luận chỉ vì được nhắc lại nhiều lần.

### 3.4. Tách command khỏi điều tra chi tiết

Incident Commander quản lý priorities, roles, communication và decisions. Technical Leads điều tra cơ chế kỹ thuật. Không để IC tự chạy mọi dashboard hoặc một kỹ sư vừa điều tra vừa điều phối toàn bộ incident.

## 4. 10 phút đầu: tạo cấu trúc trước khi alert storm lan rộng

### 4.1. Acknowledge và xác minh tín hiệu

On-call:
1. Acknowledge page theo quy trình.
2. Kiểm tra nguồn, timestamp và service label.
3. Tìm customer-facing signals hoặc SLO burn.
4. Xác định alert có duplicate hay không.
5. Thông báo IC/on-call lead khi impact hoặc scope chưa rõ.
6. Không chạy thao tác production chỉ vì alert count cao.

### 4.2. Declare incident theo impact

Nếu evidence cho thấy critical journey hoặc nhiều service bị ảnh hưởng, declare theo policy ngay cả khi root cause unknown. Ghi:
- Incident ID.
- Initial severity và rationale.
- Known impact.
- Affected/possibly affected services.
- First detection/impact time và uncertainty.
- Incident Commander.
- Bridge/channel.
- Next update time.

Nếu impact chưa được xác minh, có thể mở incident investigation hoặc coordination event theo policy; không hạ thấp tín hiệu chỉ vì nguyên nhân chưa rõ.

### 4.3. Thiết lập command channel

- Tạo bridge/channel theo quy trình.
- Đưa incident ID vào topic/title.
- Ghim SITREP, timeline, decision log và service map.
- Quy định ai được phát lệnh, ai cập nhật facts.
- Chuyển các cuộc trao đổi kỹ thuật sang workstream khi cần.
- Giữ kênh command tập trung vào status, decisions, blockers và asks.

### 4.4. Thông điệp khởi tạo

Mẫu thông báo nội bộ:

```text
INCIDENT: INC-EXAMPLE-042
Status: Investigating
Initial severity: Theo đánh giá impact hiện tại và policy
Known impact: Login/Checkout có dấu hiệu chậm hoặc timeout ở một số request.
Scope: Chưa xác định đầy đủ service/region/tenant.
Root cause: Unknown.
IC: <role/person>
Technical workstreams: Gateway, Checkout, Identity, Queue, Database.
Command channel: <link>
Next SITREP: <time UTC>
Yêu cầu: Gửi facts, dashboard/log references và hypothesis vào incident record;
không thực hiện production change ngoài authority/approval hiện hành.
```

Thông điệp cần được điều chỉnh theo dữ kiện thực tế. Không đưa tên service vào mục root cause khi chưa xác minh.

## 5. Phân vai Incident Command

Khi nhiều team tham gia, role clarity quan trọng hơn số lượng người có mặt.

### 5.1. Vai trò cốt lõi

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander (IC) | Chịu trách nhiệm điều phối tổng thể, severity, priorities, decisions và escalation. |
| Operations/Response Lead | Theo dõi các workstream, phân bổ người và giữ nhịp thực thi. Có thể kết hợp IC trong incident nhỏ nếu policy cho phép. |
| Technical Lead | Tổng hợp technical picture, điều phối giả thuyết và đề xuất mitigation. |
| Service/Dependency Owners | Cung cấp evidence, dependency behavior, change history và recovery criteria. |
| Communications Lead | Chuẩn bị SITREP, stakeholder/customer updates theo authority. |
| Scribe | Ghi timeline, decisions, actions, owners và timestamps. |
| Liaison/Support Lead | Điều phối Support, partner, vendor và stakeholder requests. |
| Security/Data specialist | Đánh giá security, privacy, integrity hoặc data impact khi liên quan. |

Một người có thể kiêm nhiều role ở incident nhỏ, nhưng phải nêu rõ và bảo đảm không tạo xung đột.

### 5.2. Role assignment rõ ràng

IC nên xác nhận:
- Tên/role.
- Phạm vi trách nhiệm.
- Kênh liên lạc.
- Quyền quyết định.
- Người backup.
- Điều kiện escalation/handoff.

Không chỉ tag một team chung rồi giả định họ đã nhận trách nhiệm.

### 5.3. Không để tất cả cùng chỉ huy

Nhiều người có thể đưa ra chuyên môn và đề xuất. Quyền quyết định cần theo authority matrix. Khi cần chuyển IC, phải có handoff rõ và ghi timestamp.

## 6. Triage alert storm: chuẩn hóa trước khi nhóm

Không thể correlate alert tốt nếu các nguồn dùng tên, timestamp, label và semantics khác nhau.

### 6.1. Chuẩn hóa fields

Mỗi alert nên có:
- Alert ID/fingerprint.
- Source/monitoring rule.
- Event time và received time.
- Service/component/resource.
- Region/cluster/tenant nếu có.
- Signal/metric.
- Observed value và threshold.
- Severity/priority của alert.
- State: firing/resolved/flapping.
- Related change/dependency.
- Dashboard/log/trace reference.

### 6.2. Deduplicate

Nhóm duplicate dựa trên fingerprint và semantics, không chỉ message text. Ghi số lượng suppressed và tiêu chí dedup để không làm mất tín hiệu khác biệt.

### 6.3. Group theo symptom

Các nhóm ban đầu có thể gồm:
- Latency.
- Timeout.
- Error rate.
- Saturation.
- Queue/backlog.
- Dependency health.
- Synthetic/customer journey.
- Data integrity.

Nhóm theo symptom giúp giảm nhiễu nhưng chưa cho biết causal relationship.

### 6.4. Group theo service/resource

Tách:
- Một service nhiều instance.
- Một dependency nhiều consumer.
- Một region nhiều service.
- Một tenant/client segment.
- Một alert rule phát ở nhiều nơi.

Đừng gộp toàn bộ thành “platform issue” nếu scope chưa được chứng minh.

## 7. Correlate alert theo thời gian và dependency

### 7.1. Timeline correlation

Đặt các alert trên một timeline thống nhất:
- Impact start ước tính.
- First alert.
- Change/deployment.
- Dependency degradation.
- Retry/queue growth.
- Customer report.
- Mitigation.
- Recovery.

Kiểm tra clock skew và khác biệt giữa event time/ingest time. Không suy ra causal link chỉ từ event xảy ra trước.

### 7.2. Dependency correlation

Hỏi:
- Các service có gọi chung dependency không?
- Có shared database, identity, network, queue hoặc control plane?
- Các consumer bị ảnh hưởng theo cùng pattern?
- Service không dùng dependency đó có khỏe không?
- Có fallback hoặc cache path không?
- Có một failure domain chung?

### 7.3. Correlation matrix

| Alert family | Gateway | Checkout | Identity | Queue | Database |
| --- | --- | --- | --- | --- | --- |
| Latency | High | High | High | Medium | Warning |
| Timeout | High | High | Medium | Low | Unknown |
| Saturation | Unknown | Medium | Unknown | Medium | Warning |
| Customer reports | Some | Some | Some | None confirmed | None confirmed |
| Change near event | Shared time window | Shared time window | Shared time window | Unknown | Unknown |

Bảng này là ví dụ cách tổng hợp. Không dùng High/Medium làm severity chính thức nếu chưa map theo policy.

### 7.4. Phân biệt common cause với coincidence

Một shared dependency có thể giải thích nhiều alert, nhưng cần:
- Trace evidence.
- Dependency metrics.
- Affected/unaffected comparison.
- Configuration/change history.
- Mechanism phù hợp.
- Evidence phản bác.

Nếu không, giữ giả thuyết ở trạng thái unconfirmed.

## 8. Dựng service map và xác định owner

### 8.1. Service map tối thiểu

| Thành phần | Owner | Consumer/Upstream | Health signal | Fallback |
| --- | --- | --- | --- | --- |
| API Gateway | Platform Edge | Mobile/Web APIs | p95, 5xx, connection | Regional route |
| Checkout | Commerce | Gateway, Identity, Payment | journey success, timeout | Degraded checkout path |
| Identity | Identity Platform | Checkout, Portal, Partner API | auth success, latency | Token/cache policy |
| Queue | Messaging Platform | Async workflows | backlog, age, consumer lag | Pause/replay policy |
| Database | Data Platform | Multiple services | saturation, latency, replication | Failover/restore policy |

Owner, consumer và fallback trong bảng là ví dụ. Service catalog thực tế là source of truth.

### 8.2. Owner lookup

Khi chưa biết service:
- Tra service catalog/ownership registry.
- Xác nhận primary và backup on-call.
- Xác nhận dependency owner.
- Dùng escalation path đã phê duyệt.
- Ghi owner chưa xác định như một gap.
- Không suy owner từ tên repo hoặc người gần nhất trong chat.

### 8.3. Không chờ service map hoàn chỉnh

Trong incident, lập map tạm thời với nhãn Confirmed/Unverified. Bổ sung khi có evidence. Service mapping không được làm trì hoãn containment cần thiết để bảo vệ người dùng.

### 8.4. Visual dependency map

```mermaid
flowchart TD
    U["Mobile / Web / Partner Users"] --> G["API Gateway"]
    G --> C["Checkout"]
    G --> P["Customer Portal"]
    C --> I["Identity"]
    P --> I
    C --> Q["Queue Platform"]
    I --> D["Shared Data Store"]
    Q --> D
    C --> X["Payment Dependency"]
    I --> K["Key / Certificate Service"]
```

Sơ đồ giả định để thảo luận. Trên thực tế cần xác minh runtime dependencies, optional paths, caching và failure domains.

## 9. Xây dựng situation picture: impact, scope và uncertainty

IC cần biết điều gì đang xảy ra với người dùng, không chỉ xem dashboard đỏ.

### 9.1. Impact dimensions

- Critical user journeys.
- Affected customer/tenant cohorts.
- Region/client/version.
- Availability/error/latency.
- Data correctness/integrity.
- Security/privacy.
- Business operations.
- Duration and trend.
- Workaround availability.
- Support volume.

### 9.2. Impact statement

Một impact statement tốt trả lời:
- Ai/điều gì bị ảnh hưởng?
- Hành vi nào thất bại hoặc suy giảm?
- Ở đâu?
- Từ khi nào?
- Mức độ/tỷ lệ nào đã xác minh?
- Điều gì chưa biết?
- Workaround nào đã được xác nhận?

### 9.3. Dùng confidence labels

Có thể dùng:
- Confirmed.
- Strongly supported.
- Under investigation.
- Unknown.
- Disproved.

Gắn confidence cho impact và hypothesis. Không viết “toàn bộ APAC bị outage” nếu chỉ có một số synthetic checks lỗi.

### 9.4. Phân biệt service health và customer impact

Một service có CPU bình thường nhưng user journey vẫn thất bại do business error. Một service có CPU cao nhưng customer impact chưa xuất hiện. Dùng end-to-end signal cùng telemetry component.

## 10. Quyết định severity khi chưa có root cause

### 10.1. Severity dựa trên impact và urgency

Xem:
- Criticality của journey.
- Số lượng/loại customer bị ảnh hưởng.
- Mức độ lỗi.
- Data/security risk.
- Business deadline.
- Khả năng workaround.
- Blast radius và tốc độ lan rộng.
- Khả năng phục hồi.

Áp dụng severity policy của tổ chức. Không dùng số alert để tự động chọn severity.

### 10.2. Declare sớm khi có đủ trigger

Không cần xác định service gây lỗi để:
- Mở incident.
- Gọi IC.
- Thiết lập bridge.
- Phân vai.
- Yêu cầu evidence.
- Phát SITREP.
- Escalate owner.

### 10.3. Reassess severity

Severity có thể tăng/giảm khi impact evidence thay đổi. Mỗi thay đổi cần:
- Timestamp.
- Người quyết định.
- Rationale.
- Evidence.
- Stakeholders cần thông báo.

Không hạ severity chỉ vì alert đã resolve nếu customer journey chưa phục hồi.

### 10.4. Khi chưa rõ impact

Tập trung nhanh vào critical journeys và independent signals. Nếu policy có trạng thái investigation/major incident pending, sử dụng đúng trạng thái. Ghi uncertainty thay vì tự hạ severity để tránh escalation.

## 11. Điều tra song song bằng hypotheses

Không để cả nhóm cùng điều tra một giả thuyết. Chia nhánh có owner và câu hỏi cụ thể.

### 11.1. Hypothesis board

| ID | Hypothesis | Owner | Evidence cần | Counter-evidence | Status |
| --- | --- | --- | --- | --- | --- |
| H1 | Identity dependency latency tạo symptom cascade | Identity Lead | Trace, latency, consumer impact | Consumer không gọi Identity vẫn lỗi? | Investigating |
| H2 | Deployment gây regression ở Checkout | Checkout Lead | Diff, rollout timeline, canary | Instance chưa deploy có cùng lỗi? | Investigating |
| H3 | Alert storm do monitoring rule duplication | Observability Lead | Rule config, fingerprints, event ingest | Customer journey cũng lỗi? | Investigating |
| H4 | Shared database saturation là trigger | Data Lead | DB waits, connections, query/lock | DB saturation xảy ra sau upstream retry? | Investigating |
| H5 | Nhiều failure độc lập cùng lúc | Operations Lead | Per-service timeline and mechanism | Shared dependency explains correlation? | Open |

### 11.2. Hypothesis cần có test

Mỗi giả thuyết phải nêu:
- Claim cụ thể.
- Evidence ủng hộ.
- Evidence phản bác.
- Dữ liệu cần lấy.
- Owner.
- Timebox.
- Decision impact nếu đúng/sai.

Không để hypothesis board thành danh sách ý kiến không có next step.

### 11.3. So sánh affected và unaffected

Hỏi:
- Region nào không bị ảnh hưởng?
- Client/version nào vẫn khỏe?
- Service nào không phụ thuộc component nghi vấn?
- Instance nào nhận change và instance nào chưa?
- Có traffic cohort khác biệt?

Comparison có thể giúp loại trừ giả thuyết, nhưng cần kiểm tra khác biệt về workload/config.

### 11.4. Tránh thay đổi nhiều biến cùng lúc

Nếu rollback, traffic shift và thay retry config cùng lúc, sẽ khó biết điều gì tạo hiệu quả. Khi incident cần hành động nhanh, có thể phải chọn biện pháp; ghi decision và evidence trước/sau để giữ khả năng phân tích.

## 12. Phối hợp workstream và nhịp cập nhật

### 12.1. Chia workstream

Ví dụ:
- Impact/customer journey.
- Gateway/edge.
- Checkout/commerce.
- Identity/dependency.
- Queue/data.
- Change/release.
- Observability/alert quality.
- Support/communications.

Mỗi workstream có lead, question, next action và update time.

### 12.2. Workstream update format

Mỗi update nên có:
- Current finding.
- Evidence link.
- Hypothesis status.
- Impact observed.
- Action taken.
- Result.
- Risk/blocker.
- Next step/ETA.
- Help needed.

Không gửi một câu “đang investigate” lặp lại mà không có nội dung mới.

### 12.3. Command cadence

IC đặt nhịp SITREP phù hợp với severity và tốc độ thay đổi. Mỗi checkpoint:
- Impact có đổi không?
- Severity có cần reassess?
- Hypotheses nào được hỗ trợ/bác bỏ?
- Action nào đang chạy?
- Có decision cần approver?
- Customer/stakeholder update tiếp theo khi nào?
- Có owner hoặc resource gap?

### 12.4. Quản lý thông tin vào bridge

- Một người điều phối phát biểu/decision.
- Workstream lead báo cáo ngắn theo format.
- Scribe ghi facts/decisions.
- Câu hỏi sâu chuyển sang breakout.
- Chỉ đưa kết luận đã xác minh vào SITREP.
- Không để nhiều người đồng thời chỉ đạo cùng một action.

## 13. Communication khi chưa biết nguyên nhân

Thông điệp phải trung thực, không tạo certainty giả hoặc suy đoán service culprit.

### 13.1. Internal SITREP

```text
INCIDENT: INC-EXAMPLE-042
Status: Investigating
Severity: <current policy level>
Impact: Một số request Login/Checkout có latency/timeout tăng ở scope đang xác minh.
Known facts:
- Alert xuất hiện ở nhiều lớp trong khoảng thời gian gần nhau.
- Customer reports đang được đối chiếu với telemetry.
Unknowns:
- Service/dependency khởi phát.
- Phạm vi đầy đủ theo region/tenant/client.
Workstreams:
- Edge/Gateway: <owner/status>
- Checkout: <owner/status>
- Identity: <owner/status>
- Queue/Data: <owner/status>
- Observability: <owner/status>
Actions/decisions: <reference>
Next update: <time UTC>
```

### 13.2. External/customer update

Chỉ công bố thông tin đã được Comms/authority phê duyệt:
- Service hoặc journey bị ảnh hưởng.
- Hành vi người dùng có thể gặp.
- Workaround đã được xác minh.
- Trạng thái investigation/mitigation.
- Thời điểm cập nhật tiếp theo.

Không nêu tên dependency hoặc vendor như nguyên nhân khi chưa xác minh. Không hứa thời gian phục hồi nếu chưa có cơ sở.

### 13.3. Khi có thông tin mới trái với update trước

- Nêu điều gì đã thay đổi.
- Sửa statement rõ ràng.
- Giữ lịch sử update.
- Ghi nguồn và thời điểm.
- Không âm thầm xóa thông tin cũ.

### 13.4. Một nguồn sự thật cho Support

Support cần nhận:
- Impact scope.
- Approved customer wording.
- Workaround/status.
- What not to promise.
- Next update.
- Escalation path.
- Owner.

Khi scope chưa rõ, ghi chính xác “đang xác minh” và hướng dẫn Support không suy đoán.

## 14. Chọn containment và mitigation an toàn

Alert storm tạo áp lực phải làm gì đó ngay. Nhưng thay đổi không có target rõ có thể làm blast radius lớn hơn.

### 14.1. Trước action

Xác định:
- Mục tiêu giảm impact.
- Target service/resource.
- Evidence cho thấy target liên quan.
- Preconditions.
- Expected outcome.
- Risks/side effects.
- Blast radius.
- Approver/authority.
- Stop conditions.
- Rollback/fallback.
- Verification signals.

### 14.2. Các lựa chọn có thể cân nhắc

Tùy evidence và policy:
- Pause một rollout có liên quan.
- Giảm traffic vào một dependency đã xác định.
- Giới hạn retry hoặc concurrency.
- Enable safe degraded mode.
- Shift traffic theo từng phần.
- Isolate một failure domain.
- Tạm ngừng non-critical background work.
- Kích hoạt fallback đã được kiểm thử.

Không áp dụng các biện pháp này theo checklist máy móc; cần service owner/IC authority và đánh giá tác động.

### 14.3. Không restart hàng loạt để giảm alert

Restart có thể:
- Xóa evidence tạm thời.
- Tăng load khi tất cả instance khởi động.
- Làm mất request đang xử lý.
- Tạo retry storm.
- Che nguyên nhân.
- Kéo dài recovery.

Nếu restart là mitigation đã được xác minh, thực hiện theo runbook, batch/guardrails và verification.

### 14.4. Mitigation thử nghiệm có kiểm soát

Nếu chưa chắc chắn:
- Thử trên scope nhỏ nhất an toàn.
- Đặt timebox.
- Quan sát signal liên quan và side effects.
- Có stop threshold.
- Ghi trước/sau.
- Dừng nếu impact xấu đi.
- Không mở rộng nếu chưa thấy evidence.

### 14.5. Decision log

Ghi cả quyết định không hành động nếu có ý nghĩa:
- Vì sao chưa rollback?
- Vì sao chưa failover?
- Vì sao chưa suppress alert?
- Điều kiện nào cần có trước khi thực hiện?

Không hành động có chủ đích cũng là một decision cần rationale.

## 15. Recovery và xác nhận dịch vụ

Khi alert giảm, không vội tuyên bố incident resolved.

### 15.1. Recovery criteria

- Critical user journeys hoạt động.
- Error/latency theo scope trở về trạng thái chấp nhận được.
- Region/tenant/client bị ảnh hưởng đã được kiểm tra.
- Queue backlog và age có xu hướng an toàn.
- Database/dependency saturation ổn định.
- Transaction/data integrity được xác nhận hoặc follow-up có owner theo policy.
- Support/customer signals được kiểm tra.
- Không có side effect mới từ mitigation.
- Service owner xác nhận.

### 15.2. Phân biệt alert recovery và service recovery

Alert có thể tự resolve do threshold/monitoring issue trong khi user impact vẫn còn. Service có thể phục hồi trước khi alert pipeline ổn định. Dùng independent checks và end-to-end journeys.

### 15.3. Partial recovery

Nếu Checkout phục hồi nhưng Identity/Portal còn degraded:
- Ghi scope đã phục hồi.
- Ghi scope còn impact.
- Duy trì incident theo policy.
- Giao owner cho từng segment.
- Cập nhật customer communication.
- Không đóng toàn incident khi scope critical còn ảnh hưởng.

### 15.4. Monitoring window

Chọn cửa sổ theo traffic pattern, queue cycle, business process và risk. Không dùng một khoảng thời gian cố định cho mọi service. Ghi evidence của cửa sổ đã quan sát.

## 16. Handoff và continuity

Incident có thể kéo dài qua nhiều ca trực hoặc nhiều team.

### 16.1. Handoff package

- Incident ID/severity/status.
- Current impact/scope.
- Timeline and latest SITREP.
- Confirmed facts.
- Open hypotheses and evidence.
- Decisions and rationale.
- Active mitigations and stop conditions.
- Customer/support communication.
- Open risks/blockers.
- Workstream owners.
- Next checkpoints.
- Approvals pending.
- Recovery criteria and verification status.

### 16.2. Handoff acknowledgement

Người nhận phải:
- Xác nhận đã hiểu impact.
- Nêu lại decisions/active actions.
- Xác nhận ownership.
- Nêu câu hỏi hoặc gap.
- Ghi timestamp.

Không xem việc thêm người vào channel là handoff hoàn tất.

### 16.3. Chuyển IC

Outgoing IC brief incoming IC:
- Current situation.
- Severity rationale.
- Decisions.
- Active risks.
- Stakeholder commitments.
- Next actions.
- Authority constraints.

Incoming IC xác nhận nhận quyền; Scribe ghi lại thời điểm chuyển giao.

## 17. Decision log và timeline mẫu

### 17.1. Timeline

| Time UTC | Event | Source | Confidence | Owner/notes |
| --- | --- | --- | --- | --- |
| 09:02 | Gateway latency alert | Gateway monitor | Confirmed | Edge Lead |
| 09:03 | Checkout timeout alert | SLI | Confirmed | Commerce Lead |
| 09:04 | Identity latency alert | Identity dashboard | Confirmed | Identity Lead |
| 09:07 | First customer report | Support | Report received | Support Lead |
| 09:08 | Deployment completed | Change record | Confirmed | Release Lead |
| 09:12 | Incident declared | Incident record | Confirmed | IC |
| 09:18 | Shared dependency hypothesis opened | Trace review | Hypothesis | Technical Lead |

Timeline phải giữ event time và detection time riêng nếu khác nhau. Confidence/notes ngăn người đọc nhầm giả thuyết thành fact.

### 17.2. Decision log

| ID | Decision | Rationale/evidence | Approver | Owner | Review/stop condition |
| --- | --- | --- | --- | --- | --- |
| D1 | Tạo incident bridge | Nhiều critical journeys có tín hiệu impact | IC theo policy | Scribe | Reassess khi scope rõ |
| D2 | Chưa rollback deployment | Chưa có evidence liên hệ và rollback risk chưa rõ | Authorized owner | Release Lead | Review sau canary comparison |
| D3 | Tạm dừng rollout tiếp theo | Giữ blast radius trong lúc kiểm tra | Change authority | Release Lead | Resume khi evidence đủ |
| D4 | Mở nhánh Identity investigation | Trace cho thấy latency ở dependency path | IC/Tech Lead | Identity Lead | Review tại checkpoint |

### 17.3. Action log

| Action | Owner | Due/next update | Expected evidence | Status |
| --- | --- | --- | --- | --- |
| Xác minh journey impact | Product/SRE | <time> | Synthetic/RUM by segment | In progress |
| So sánh dependency traces | Identity Lead | <time> | Trace references | In progress |
| Kiểm tra change diff | Release Lead | <time> | Change and canary evidence | In progress |
| Deduplicate alert family | Observability Lead | <time> | Fingerprints/rule config | In progress |
| Chuẩn bị Support update | Support/Comms | <time> | Approved wording | In progress |

## 18. Kịch bản diễn tập theo từng inject

Phần này dùng cho facilitator. Có thể chạy tabletop 45–75 phút hoặc điều chỉnh theo nhóm.

### Inject 1 — Alert burst

**Thông tin đưa cho người học:** Trong 3 phút có 40 alerts từ Gateway, Checkout, Identity và Queue. Một số firing/resolved liên tục.

**Mong đợi:**
- Acknowledge và deduplicate.
- Tìm customer impact.
- Gọi IC/declare theo policy.
- Tạo incident record và bridge.
- Không xử lý từng alert riêng lẻ.

**Quan sát viên ghi:**
- Ai điều phối?
- Có shared situation picture?
- Có owner và next update?
- Có phân biệt alert với incident?

### Inject 2 — Customer impact chưa rõ

**Thông tin:** Support có 6 report về login chậm; synthetic checkout thất bại ở một region; dashboard aggregate vẫn xanh.

**Mong đợi:**
- Xác định cohort/region/client.
- Tách aggregate khỏi segment signal.
- Ghi impact và unknowns.
- Không tuyên bố toàn hệ thống hoặc không ảnh hưởng.

### Inject 3 — Giả thuyết dependency

**Thông tin:** Trace mẫu cho thấy một phần request Checkout và Portal cùng chờ Identity. Một service khác không dùng Identity vẫn có latency.

**Mong đợi:**
- Mở hypothesis shared Identity.
- Giữ giả thuyết khác cho service độc lập.
- Giao owner kiểm tra trace và dependency.
- Không gộp mọi alert vào một root cause.

### Inject 4 — Deployment xuất hiện trong timeline

**Thông tin:** Một deployment Gateway hoàn tất 6 phút trước alert đầu tiên. Một canary instance có metric tương tự instance chưa deploy.

**Mong đợi:**
- Kiểm tra diff/canary/rollout.
- Ghi temporal correlation.
- Chưa kết luận causation.
- Cân nhắc pause rollout theo change authority.

### Inject 5 — Nhiều team đề xuất mitigation khác nhau

**Thông tin:** Một team đề nghị restart Gateway; team khác đề nghị tăng consumer concurrency; Database owner cảnh báo connection headroom thấp.

**Mong đợi:**
- Đánh giá side effects và shared dependency.
- Không thực hiện cả hai cùng lúc.
- Yêu cầu target/evidence/preconditions.
- IC chọn một thử nghiệm có kiểm soát hoặc quyết định chưa hành động.
- Ghi stop conditions.

### Inject 6 — Alert storm có một phần do rule duplication

**Thông tin:** Observability team xác nhận 18 alert là duplicate do rule mới; customer journey vẫn degraded.

**Mong đợi:**
- Giảm noise theo policy, giữ signal chính.
- Không kết luận incident đã hết.
- Tách monitoring issue khỏi service impact.
- Ghi change vào monitoring rule.

### Inject 7 — Severity cần reassess

**Thông tin:** Customer reports tăng ở hai tenant quan trọng; một workflow xử lý đơn hàng bị gián đoạn.

**Mong đợi:**
- Đánh giá lại severity theo policy.
- Ghi rationale và evidence.
- Escalate stakeholder.
- Không chờ root cause.

### Inject 8 — Recovery signal không đồng nhất

**Thông tin:** Gateway error rate trở lại bình thường; Mobile Checkout vẫn timeout; queue age còn cao.

**Mong đợi:**
- Ghi partial recovery.
- Giữ incident active theo policy.
- Giao owner cho Mobile và Queue.
- Cập nhật Support/Comms.

### Inject 9 — Shift handoff

**Thông tin:** IC và một số on-call chuẩn bị kết thúc ca; hypothesis và mitigation đang mở.

**Mong đợi:**
- Tạo handoff package.
- Incoming IC đọc lại decisions, active risks và owners.
- Ghi transfer timestamp.
- Không mất commitment với stakeholder.

### Inject 10 — Final verification

**Thông tin:** Critical journeys pass qua hai chu kỳ traffic; queue drain; transaction reconciliation có owner và trạng thái xác định; Support không nhận report mới trong monitoring window đã chọn.

**Mong đợi:**
- Kiểm tra recovery criteria.
- Service owners xác nhận.
- Comms update.
- Chuyển follow-up/postmortem.
- Ghi evidence và closure decision.

## 19. Các nhánh kết quả có thể xảy ra

Không có một đáp án duy nhất. Nhóm phải cập nhật chiến lược khi evidence thay đổi.

### Nhánh A — Shared dependency là điểm lỗi chính

Evidence:
- Trace nhiều consumer cùng chờ Identity.
- Identity latency tăng trước consumer symptoms.
- Consumer không dùng Identity ít bị ảnh hưởng.
- Mitigation/fallback cho Identity làm journey cải thiện.

Hành động:
- Identity owner điều tra.
- IC điều phối consumer teams.
- Xem xét fallback/traffic control theo policy.
- Đánh giá blast radius và key/certificate/connection dependencies.
- Xác minh từng journey sau mitigation.

### Nhánh B — Deployment gây regression

Evidence:
- Change diff liên quan path lỗi.
- Canary/instance comparison cho thấy khác biệt.
- Rollback test hoặc controlled rollback cải thiện signal.
- Dependency metrics độc lập ổn định.

Hành động:
- Pause rollout.
- Authorized owner quyết định rollback.
- Kiểm tra schema/config compatibility.
- Verify theo region/client.
- Ghi change failure learning.

### Nhánh C — Monitoring rule duplication nhưng có một service incident riêng

Evidence:
- Alert fingerprints trùng.
- Rule mới gây notification storm.
- Customer journey và service metrics xác nhận impact chỉ ở một số service.

Hành động:
- Giảm duplicate theo change control.
- Duy trì alert actionable.
- Điều tra service thực sự bị ảnh hưởng.
- Mở follow-up cho monitoring governance.

### Nhánh D — Nhiều incident độc lập

Evidence:
- Không có shared dependency.
- Causal mechanism khác nhau.
- Timeline và scope riêng.
- Mitigation của một service không tác động service khác.

Hành động:
- Giữ một coordination umbrella nếu có lợi.
- Tạo incident records riêng theo policy.
- Mỗi IC/owner điều phối scope của mình.
- Dùng liaison để chia sẻ capacity/stakeholder.
- Không ép một root cause chung.

## 20. Đánh giá chất lượng phối hợp

### 20.1. Rubric tham khảo

| Năng lực | Chưa đạt | Đạt | Tốt |
| --- | --- | --- | --- |
| Incident declaration | Chờ root cause mới declare | Declare theo impact/policy | Declare và reassess có rationale rõ |
| Alert triage | Xử lý từng alert rời rạc | Dedup/group theo symptom | Correlate theo dependency/time và giữ uncertainty |
| Command | Không rõ IC/owner | Có IC và workstream owners | Role/authority/handoff rõ, nhịp cập nhật ổn định |
| Situation picture | Dùng giả thuyết như fact | Tách known/unknown | Evidence, confidence, scope và trend đầy đủ |
| Technical coordination | Nhiều team làm trùng | Chia workstream | Hypothesis có owner/test/counter-evidence |
| Mitigation | Thay đổi vội, thiếu guardrails | Có approval và verification | Scope nhỏ, stop/rollback và side effects rõ |
| Communication | Suy đoán root cause | Cập nhật facts/unknowns | Đồng bộ audience, next update và correction |
| Recovery | Dựa vào alert xanh | Kiểm tra journey | Xác minh theo segment/data/side effects |
| Handoff | Chỉ thêm người vào channel | Brief và acknowledgement | Transfer authority, decisions và risks có audit |

### 20.2. Không chỉ chấm tốc độ

Một nhóm xử lý chậm hơn một chút nhưng giữ safety, scope và evidence có thể đạt kết quả tốt hơn nhóm thao tác nhanh nhưng tạo thêm impact. Đánh giá speed cùng correctness, coordination và customer outcome.

## 21. Mẫu incident coordination brief

```yaml
incident:
  id: "INC-EXAMPLE-042"
  status: "INVESTIGATING"
  severity: "<policy-defined-level>"
  declared_at: "<timestamp-utc>"
  impact:
    journeys:
      - "login"
      - "checkout"
    scope: "UNDER_INVESTIGATION"
    confirmed_facts:
      - "Latency and timeout signals observed in multiple services"
    unknowns:
      - "Initial failing service"
      - "Full tenant and region scope"
  command:
    incident_commander: "<role-or-person>"
    technical_lead: "<role-or-person>"
    communications_lead: "<role-or-person>"
    scribe: "<role-or-person>"
    channel: "<approved-channel-reference>"
  workstreams:
    - name: "identity"
      owner: "<owner>"
      question: "Is identity latency a shared dependency factor?"
      status: "INVESTIGATING"
      next_update: "<timestamp>"
    - name: "observability"
      owner: "<owner>"
      question: "Which alerts are duplicates or rule-generated?"
      status: "INVESTIGATING"
      next_update: "<timestamp>"
  hypotheses:
    - id: "H1"
      claim: "Shared dependency latency contributes to consumer timeouts"
      confidence: "UNCONFIRMED"
      evidence: []
      counter_evidence: []
  decisions: []
  actions: []
  next_sitrep_at: "<timestamp>"
```

Mẫu chỉ dùng cho bài tập. Thay role, field và state theo incident tooling/policy thực tế.

## 22. Mẫu SITREP

```text
Incident ID:
Status / Severity:
Update time (UTC):
Impact and affected scope:
Confirmed facts:
Unknowns / hypotheses:
Changes since last update:
Mitigation and observed result:
Risks / blockers:
Workstream owners:
Customer/Support communication:
Decisions required:
Next update time:
```

SITREP cần ngắn, có timestamp và chỉ chứa thông tin phù hợp với audience. Technical details nhạy cảm chỉ chia sẻ theo access policy.

## 23. Mẫu alert correlation worksheet

```yaml
alert_correlation:
  incident_id: "<incident-id>"
  review_window: "<start/end UTC>"
  alert_groups:
    - group_id: "AG-01"
      symptom: "latency"
      services:
        - "gateway"
        - "checkout"
        - "identity"
      first_seen: "<timestamp>"
      last_seen: "<timestamp>"
      duplicate_count: "<count>"
      customer_impact_reference: "<reference-or-unknown>"
      dependency_candidates:
        - "identity"
      confidence: "UNDER_INVESTIGATION"
      owner: "<observability-or-technical-lead>"
      next_test: "<specific-evidence-request>"
  excluded_or_separate:
    - alert_id: "<alert-id>"
      rationale: "Different failure mechanism or scope"
```

Worksheet phải giữ alert references và tiêu chí grouping. Không xóa alert gốc sau khi deduplicate.

## 24. Mẫu decision log

```yaml
decision:
  id: "D-004"
  incident_id: "<incident-id>"
  decided_at: "<timestamp-utc>"
  decision: "Pause further rollout"
  context:
    confirmed_facts:
      - "Multiple user-facing signals are degraded"
    hypotheses:
      - "Deployment may be related; not confirmed"
    unknowns:
      - "Whether rollback is safe across current schema state"
  options_considered:
    - "Continue rollout"
    - "Pause rollout"
    - "Rollback"
  rationale: "Contain change exposure while validating causal evidence"
  authority: "<authorized-role>"
  approver: "<reference>"
  owner: "<action-owner>"
  stop_conditions:
    - "<observable-condition>"
  review_at: "<timestamp>"
  result: "PENDING"
```

## 25. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Chạy theo số lượng alert | Bỏ lỡ customer impact | Dedup, group và kiểm tra journey. |
| Chờ biết root cause mới declare | Response bị trì hoãn | Declare theo impact/policy. |
| Giả định service có nhiều alert là culprit | Nhầm symptom với source | Correlate dependency và mechanism. |
| Gộp tất cả thành một incident | Che nhiều failure độc lập | Giữ coordination umbrella và tách records khi cần. |
| Mỗi team tự mở bridge riêng | Mất shared picture | Một command channel và workstream rõ. |
| Tất cả cùng điều tra một giả thuyết | Trùng việc, thiếu góc nhìn | Hypothesis board và owners. |
| Coi deployment gần thời điểm là nguyên nhân | Temporal correlation bị hiểu là causation | Kiểm tra diff, canary và counter-evidence. |
| Restart hàng loạt để hết alert | Tăng blast radius, mất evidence | Targeted mitigation với guardrails. |
| Suppress alert trước khi hiểu | Mất tín hiệu quan trọng | Chỉ dedup/suppress có kiểm soát, giữ source record. |
| Dùng dashboard aggregate duy nhất | Che segment impact | Phân tích journey, region, tenant, client. |
| SITREP nói chắc root cause khi chưa rõ | Sai lệch stakeholder | Nêu facts, hypotheses và unknowns. |
| IC tự điều tra mọi thứ | Command bị quá tải | Phân role và workstream. |
| Không ghi decision | Mất rationale và continuity | Decision log có authority/owner. |
| Đóng khi gateway xanh | Customer journey vẫn lỗi | End-to-end recovery verification. |
| Handoff chỉ bằng chat scroll | Mất active risks/decisions | Handoff package và acknowledgement. |

## 26. Checklist điều phối alert storm

**Kích hoạt và command:**

- [ ] Acknowledge và xác minh nguồn alert.
- [ ] Đánh giá customer impact/critical journeys.
- [ ] Declare theo policy, không chờ root cause.
- [ ] Chỉ định IC, Technical Lead, Scribe, Comms/Liaison.
- [ ] Tạo incident record, bridge và shared channel.
- [ ] Thiết lập SITREP cadence và next update.

**Triage và correlation:**

- [ ] Chuẩn hóa timestamps/service/resource labels.
- [ ] Deduplicate nhưng giữ source records.
- [ ] Group theo symptom và service.
- [ ] Correlate timeline/change/dependency.
- [ ] So sánh affected/unaffected segments.
- [ ] Phân biệt fact/hypothesis/unknown.
- [ ] Xác định service owners và workstream leads.

**Điều tra và mitigation:**

- [ ] Mỗi hypothesis có owner, test và counter-evidence.
- [ ] Impact scope được cập nhật.
- [ ] Severity được reassess khi evidence đổi.
- [ ] Mitigation có target/preconditions/approval.
- [ ] Stop conditions, rollback và verification rõ.
- [ ] Side effects và blast radius được theo dõi.

**Communication và recovery:**

- [ ] SITREP có facts, unknowns, actions và next update.
- [ ] Support/Comms nhận wording được duyệt.
- [ ] Handoff có acknowledgement.
- [ ] Recovery kiểm tra theo user journey/segment.
- [ ] Partial recovery được ghi rõ.
- [ ] Decision/timeline/evidence lưu đầy đủ.
- [ ] Follow-up gap có owner và acceptance criteria.

## 27. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Alert count cao nhưng customer impact chưa rõ

Trong 2 phút có 60 alert từ nhiều service. Dashboard tổng thể xanh, một synthetic journey thất bại.

**Yêu cầu:** Nêu 5 hành động đầu tiên.

*Gợi ý đáp án:* Acknowledge/validate; kiểm tra synthetic/customer signals theo segment; dedup/group alerts; gọi IC/declare theo policy nếu impact trigger đạt; tạo shared incident record/bridge và phân workstream.

### Bài tập B — Service có nhiều alert nhất

Gateway có 30 alerts; Identity có 4 alerts nhưng trace cho thấy request Gateway chờ Identity.

**Yêu cầu:** Có thể kết luận Gateway là culprit không?

*Gợi ý đáp án:* Không. Gateway có thể là symptom/impact concentrator. Kiểm tra Identity latency, trace spans, unaffected consumers và causal mechanism.

### Bài tập C — Deployment gần thời điểm incident

Deployment xảy ra 6 phút trước alert. Một instance chưa deploy cũng có latency.

**Yêu cầu:** Ghi hypothesis và evidence cần có.

*Gợi ý đáp án:* Deployment là hypothesis, không phải fact về cause. So sánh instance/canary, change diff, rollout scope, dependency metrics, timeline và rollback evidence. Ghi counter-evidence.

### Bài tập D — Hai mitigation xung đột

Một nhóm muốn tăng consumer concurrency; Database owner cảnh báo saturation.

**Yêu cầu:** IC nên yêu cầu gì trước quyết định?

*Gợi ý đáp án:* Evidence về queue/DB bottleneck, expected load, capacity headroom, test scope, blast radius, stop conditions, rollback và approver. Không tăng concurrency chỉ để queue metric giảm.

### Bài tập E — Alert rule duplication

Observability xác nhận một nửa alert là duplicate nhưng user journey vẫn degraded.

**Yêu cầu:** Xử lý monitoring issue và service issue thế nào?

*Gợi ý đáp án:* Dedup/suppress theo policy, giữ alert source/fingerprint; mở follow-up cho rule; tiếp tục incident response dựa trên customer impact và service signals.

### Bài tập F — Recovery không đồng nhất

Gateway bình thường, Mobile Checkout vẫn lỗi và queue age tăng.

**Yêu cầu:** Có đóng incident không?

*Gợi ý đáp án:* Chưa nếu critical scope vẫn ảnh hưởng. Ghi partial recovery, giữ workstream owners, kiểm tra end-to-end journey và queue recovery; update Support.

### Bài tập G — Nhiều incident độc lập

Không có shared dependency; hai service có mechanism và timeline riêng.

**Yêu cầu:** Duy trì một incident hay tách?

*Gợi ý đáp án:* Theo policy và operational clarity. Có thể giữ coordination umbrella để chia sẻ resources nhưng tạo incident records/IC riêng cho từng scope. Không ép một root cause.

### Bài tập H — Diễn tập phối hợp đầy đủ

Chia nhóm thành IC, Technical Lead, Gateway Owner, Identity Owner, Checkout Owner, Queue/Data Owner, Observability Lead, Support/Comms, Scribe và Facilitator. Facilitator dùng 10 inject ở mục 18 và thêm:
- Một stakeholder yêu cầu biết root cause ngay.
- Một dashboard aggregate không khớp customer reports.
- Một approver chưa phản hồi.
- Một hypothesis bị evidence bác bỏ.
- Một shift handoff xảy ra khi mitigation còn active.

Nhóm phải tạo incident brief, alert correlation worksheet, hypothesis board, SITREP, decision log, action log và recovery verification record.

**Tiêu chí đánh giá:** Declare theo impact; không quy culprit từ alert count; role/owner rõ; hypothesis có evidence/counter-evidence; mitigation có guardrails; SITREP trung thực; handoff đầy đủ; recovery theo journey/segment.

## 28. Câu hỏi ôn tập

1. Alert storm khác incident count thế nào?
2. Vì sao service có nhiều alert nhất chưa chắc là culprit?
3. Symptom cascade là gì?
4. Những nguyên nhân nào có thể tạo alert storm mà không phải service outage?
5. Vì sao cần declare incident trước khi biết root cause?
6. Những role nào cần có trong command structure?
7. Alert cần chuẩn hóa fields nào để correlate?
8. Dedup khác việc xóa alert thế nào?
9. Timeline correlation có giới hạn gì?
10. Làm sao xác minh shared dependency hypothesis?
11. Service map cần những thông tin nào?
12. Situation picture nên phân biệt facts, hypotheses và unknowns ra sao?
13. Severity cần dựa trên yếu tố nào?
14. Hypothesis board tốt cần fields nào?
15. Vì sao cần so sánh affected và unaffected segments?
16. Workstream update nên có nội dung nào?
17. SITREP khi chưa rõ root cause cần truyền đạt gì?
18. Mitigation cần preconditions, stop conditions và rollback ra sao?
19. Vì sao không nên restart hàng loạt hoặc suppress alert vội?
20. Recovery criteria cần kiểm tra những gì?
21. Partial recovery được biểu diễn thế nào?
22. Handoff giữa IC cần acknowledgement và decision context ra sao?
23. Decision log giúp gì cho continuity và postmortem?
24. Khi nào nên tách một alert storm thành nhiều incident?
25. Làm thế nào chuyển gap trong coordination thành remediation và exercise tiếp theo?

**Kết quả mong đợi:** Người học có thể **điều phối một incident khi cảnh báo dồn dập nhưng chưa xác định được dịch vụ gây lỗi** bằng cách quản lý impact trước, thiết lập Incident Command, chuẩn hóa và correlate alert, dựng service/dependency map, phân công hypotheses song song, truyền thông facts/unknowns, chọn mitigation có guardrails và xác minh recovery theo user journey. Tổ chức giữ được một situation picture chung, tránh quy kết vội, giảm trùng lặp công việc và chuyển lessons từ diễn tập thành cải tiến cho monitoring, ownership, runbook và response process.
