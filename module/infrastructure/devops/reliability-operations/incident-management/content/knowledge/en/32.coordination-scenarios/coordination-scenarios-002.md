# Nhiều nhóm đồng thời thay đổi hệ thống và làm mất dấu nguyên nhân

14:07 UTC. Một đợt lỗi API bắt đầu tăng ở luồng checkout. Nhóm ứng dụng vừa triển khai bản vá cho timeout; Platform đang thay đổi autoscaling policy; Network đang chuyển một phần traffic sang tuyến dự phòng; Database đang điều chỉnh connection pool để giảm saturation. Mỗi nhóm có một ticket riêng, một người điều phối riêng và một giả thuyết hợp lý. Các thay đổi được thực hiện trong cùng khoảng thời gian nhưng không xuất hiện trong một change register chung.

Mười phút sau, tỷ lệ lỗi tăng mạnh hơn. Một dashboard cho thấy CPU giảm, dashboard khác cho thấy connection wait tăng. Nhóm ứng dụng cho rằng bản vá chưa đủ; Platform cho rằng autoscaling chưa ổn định; Network nghi ngờ route mới; Database thấy connection pool có vẻ đã giảm tải. Một nhóm muốn rollback deployment, nhóm khác muốn tăng worker concurrency, còn Network đề xuất chuyển thêm traffic. Không ai chắc thay đổi nào đã hoàn tất ở thời điểm nào, một thao tác có chạy lại hay không, hoặc component nào đang ở trạng thái cấu hình nào.

Khi nhiều nhóm cùng thay đổi một hệ thống, mỗi thay đổi làm thay đổi điều kiện mà các nhóm khác đang quan sát. Một thay đổi có thể che giấu, khuếch đại hoặc đảo ngược tác động của thay đổi khác. Nếu nhóm tiếp tục thay nhiều biến cùng lúc, timeline trở nên khó diễn giải, bằng chứng bị ghi đè và các giả thuyết không thể được kiểm tra có kiểm soát. Việc tìm nguyên nhân có thể kéo dài trong khi blast radius tiếp tục tăng.

**Mục tiêu phối hợp là ổn định hệ thống, khôi phục khả năng quan sát và tái lập được mối liên hệ giữa thay đổi với kết quả.** Incident Commander (IC) điều phối ưu tiên và xử lý xung đột; domain owner phê duyệt trong phạm vi authority; mỗi change có một owner, scope, timestamp, pre-check, stop condition và verifier. Nhóm ghi nhận facts trước khi kết luận nhân quả, kiểm soát thay đổi mới và chỉ thử từng giả thuyết theo cách có thể quan sát và dừng an toàn.

Bài học thuộc chương **Tình huống phối hợp** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào tình huống nhiều nhóm thay đổi đồng thời, làm mất dấu nguyên nhân và khiến các quyết định ứng phó xung đột.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện dấu hiệu nhiều change đang tác động cùng component, dependency hoặc blast radius.
2. Phân biệt tương quan thời gian với quan hệ nhân quả.
3. Kích hoạt cơ chế điều phối chung và change freeze phù hợp với incident.
4. Thiết lập change register và một timeline có thể truy nguyên.
5. Xác định owner, approver, implementer, checker và verifier cho từng thay đổi.
6. Phân tích dependency, scope, thứ tự và tương tác giữa các change.
7. Bảo toàn evidence trước khi rollback, restart, scale hoặc thay đổi cấu hình tiếp.
8. Xây dựng và xếp hạng causal hypotheses dựa trên evidence.
9. Kiểm tra từng giả thuyết bằng thay đổi nhỏ, có kiểm soát và tiêu chí dừng.
10. Xử lý bất đồng giữa các workstream mà không tạo hai command owner.
11. Truyền thông change state, decision, risk và next checkpoint nhất quán.
12. Xác minh recovery qua technical, user/business và data integrity signals.
13. Viết handoff, postmortem và action item để ngăn thay đổi thiếu phối hợp tái diễn.
14. Tổ chức tabletop để luyện coordination khi nhiều nhóm cùng thao tác.

## 2. Vì sao nhiều thay đổi đồng thời làm mất dấu nguyên nhân?

### 2.1. Mỗi thay đổi làm biến đổi baseline

Khi nhóm điều tra một incident, họ dựa vào baseline của hệ thống: version, config, traffic distribution, capacity, queue state, database connections và dependency health. Một change có thể làm baseline thay đổi ngay giữa lúc điều tra.

Ví dụ:
- Deployment thay đổi timeout và retry behavior.
- Autoscaling thay đổi số replica và tổng connection.
- Traffic shift thay đổi tỷ lệ tải giữa các region.
- Connection pool tuning thay đổi concurrency tới database.
- Cache invalidation làm tăng read traffic.
- DNS hoặc service discovery thay đổi endpoint thực tế.
- Credential rotation làm một số consumer mất quyền.
- Queue replay làm thay đổi message rate và downstream write load.

Nếu không ghi baseline và actual change state, nhóm không biết symptom xuất hiện trong cấu hình nào.

### 2.2. Tương tác phi tuyến

Tác động của nhiều change không nhất thiết bằng tổng tác động riêng lẻ. Một thay đổi nhỏ có thể an toàn khi hệ thống còn headroom, nhưng trở nên nguy hiểm khi dependency đã degraded.

Ví dụ:
- Tăng worker concurrency trong lúc database connection pool bị giảm có thể làm queue age giảm tạm thời nhưng connection wait tăng.
- Traffic shift sang region dự phòng trong khi autoscaling policy chưa cập nhật có thể làm region đó quá tải.
- Rollback application sau schema migration có thể tạo lỗi tương thích.
- Tăng retry khi provider rate limit có thể tạo retry storm.
- Giảm cache TTL trong lúc traffic cao có thể tạo database read spike.

### 2.3. Nhiều nhóm có thể dùng chung một dependency

Các nhóm thường sở hữu từng lớp riêng nhưng không sở hữu toàn bộ đường đi:
- Application sở hữu request path.
- Platform sở hữu compute và autoscaling.
- Network sở hữu route và load balancing.
- Database sở hữu connection, replication và storage.
- Security sở hữu identity, policy và containment.
- Vendor/Provider sở hữu một dependency ngoài tổ chức.

Một change ở một lớp có thể tác động mọi workstream khác. Cần map shared dependency và xác định ai điều phối thay đổi trên đó.

### 2.4. Thay đổi có thể che giấu hoặc khuếch đại symptom

- Một mitigation làm error rate giảm nhưng latency vẫn tăng.
- Một route shift làm dashboard region cũ tốt hơn trong khi region mới xấu đi.
- Restart làm symptom biến mất tạm thời nhưng xóa evidence về memory leak.
- Rollback làm version trở lại nhưng schema state vẫn mới.
- Tăng capacity che saturation trong thời gian ngắn, khiến nguyên nhân gốc chưa được xử lý.
- Một alert bị mute làm dashboard yên lặng dù customer impact còn tồn tại.

Không dùng một metric đơn lẻ để kết luận change thành công.

## 3. Phân biệt tương quan và quan hệ nhân quả

### 3.1. “Xảy ra sau” không tự động có nghĩa “do”

Nếu error rate tăng sau một deployment, deployment là một giả thuyết đáng kiểm tra, nhưng chưa phải kết luận. Có thể một provider outage xảy ra cùng lúc; traffic mix thay đổi; autoscaling đã bắt đầu trước deployment; hoặc một change khác làm dependency suy giảm.

Để đánh giá nhân quả, cần:
- Timeline chính xác và nguồn timestamp.
- Baseline trước change.
- Actual change scope và thời điểm áp dụng.
- Component/dependency chịu tác động.
- Metric hoặc behavior thay đổi sau đó.
- Những change khác xảy ra cùng thời điểm.
- Một dự đoán có thể kiểm tra.
- Kết quả thử nghiệm hoặc rollback có kiểm soát.

### 3.2. Bảng phân biệt evidence và inference

| Loại | Ví dụ | Cách dùng |
| --- | --- | --- |
| Fact | Deployment version 4.8 bắt đầu lúc 14:02 UTC theo deployment record | Ghi nguồn và timestamp |
| Observation | Error rate tăng trong cửa sổ 14:05–14:10 UTC | Ghi metric, scope và window |
| Correlation | Error tăng sau deployment và sau route change | Đưa vào danh sách giả thuyết |
| Hypothesis | Retry behavior mới làm tăng request tới provider | Nêu prediction có thể kiểm tra |
| Evidence supporting | Retry count tăng trên cohort đã deploy | Tăng confidence, chưa nhất thiết đủ kết luận |
| Evidence contradicting | Cohort chưa deploy cũng có cùng lỗi | Hạ confidence hoặc mở giả thuyết khác |
| Conclusion | Có đủ bằng chứng để xác định một contributing factor | Nêu giới hạn và confidence |

### 3.3. Causal hypothesis cần có dự đoán

Tránh viết “có thể do network”. Viết cụ thể hơn:

> Nếu route change làm request đi qua gateway mới có connection limit thấp, thì cohort được chuyển route sẽ có connection reset tăng so với cohort chưa chuyển; rollback riêng route trên cohort test được duyệt sẽ làm reset giảm mà không thay đổi application version.

Một giả thuyết tốt nêu:
- Thay đổi/nguyên nhân nghi vấn.
- Component và scope.
- Symptom được dự đoán.
- Signal có thể quan sát.
- Kết quả nào ủng hộ hoặc bác bỏ.
- Cách thử an toàn.
- Người phê duyệt và điều kiện dừng.

### 3.4. Tránh “confirmation bias”

Khi một nhóm đã tin change của họ không gây lỗi, họ có thể chỉ chọn dashboard hỗ trợ kết luận đó. IC/Scribe nên yêu cầu evidence có thể bác bỏ giả thuyết, hỏi điều gì sẽ khiến nhóm đổi ý và ghi cả evidence mâu thuẫn. Mục tiêu là tìm mô hình giải thích tốt nhất, không bảo vệ quyết định của một team.

## 4. Dấu hiệu coordination đang mất kiểm soát

- Nhiều change trên cùng service/dependency nhưng không có register chung.
- Một change được báo “done” trong chat nhưng hệ thống vẫn ở trạng thái khác.
- Không rõ ai là owner của component tại thời điểm thay đổi.
- Hai nhóm có kế hoạch rollback/scale/route trái ngược nhau.
- Timestamp trong ticket, deployment tool và incident timeline không khớp.
- Một thao tác được retry nhưng không có idempotency/change ID.
- Dashboard và alert bị thay đổi trong lúc điều tra mà không ghi nhận.
- Không biết cấu hình trước change là gì.
- Một workstream không biết change của workstream khác.
- Mỗi nhóm phát ETA hoặc customer impact khác nhau.
- IC không có một view tổng thể về change state.
- Nhóm bắt đầu rollback trước khi chụp evidence hoặc xác nhận compatibility.
- Có action production không có approver, implementer hoặc verifier rõ.
- Một nhóm nói “đã rollback” nhưng chưa kiểm tra replica/region/tenant còn lại.
- Incident timeline chỉ ghi symptom, không ghi change event.

Khi có nhiều dấu hiệu, cần giảm số biến mới và tái lập command, evidence và change coordination trước khi tiếp tục thử nghiệm.

## 5. Ổn định tình hình trước khi điều tra sâu

### 5.1. Thiết lập incident command

IC cần:
1. Xác nhận incident ID, severity và incident objective.
2. Xác định Technical Lead hoặc technical coordinator cho các workstream.
3. Chỉ định Scribe/change coordinator.
4. Yêu cầu các nhóm đăng ký change đang chạy, change đã hoàn tất và change đang chờ.
5. Xác định shared components/dependencies.
6. Thiết lập cadence update và một source of truth.
7. Quy định mọi change mới phải đi qua approval path của incident.

IC điều phối ưu tiên và xử lý conflict. Domain owner vẫn giữ authority chuyên môn theo delegation; không mặc định IC có quyền phê duyệt mọi thay đổi kỹ thuật, dữ liệu, security hoặc business risk.

### 5.2. Change freeze có mục tiêu

Có thể kích hoạt freeze theo policy đối với:
- Release không liên quan.
- Refactor hoặc maintenance không phục vụ incident objective.
- Config change không có owner/approval.
- Migration hoặc cleanup không cần thiết.
- Các thay đổi trên shared dependency chưa được điều phối.

Freeze không có nghĩa ngừng mọi mitigation. Change trực tiếp giảm impact, bảo vệ dữ liệu hoặc containment security vẫn có thể cần thiết theo emergency change policy. Mỗi ngoại lệ phải có objective, authority, scope, owner và guardrails.

### 5.3. Giữ nguyên trạng thái có thể quan sát

Trước restart, rollback hoặc cleanup nếu điều kiện cho phép:
- Lưu version/config state.
- Ghi deployment/change IDs.
- Chụp metrics và event timestamps.
- Bảo toàn log/trace theo retention policy.
- Ghi traffic distribution, queue/replication state.
- Lưu actual command/result reference.
- Ghi ai đã thực hiện và ai phê duyệt.

Không trì hoãn containment khẩn cấp chỉ để thu thập evidence. Nếu phải hành động ngay, ghi rõ evidence nào chưa kịp thu và ai sẽ bổ sung.

## 6. Cơ cấu điều phối nhiều workstream

### 6.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander | Mục tiêu, severity, ưu tiên, escalation và conflict resolution |
| Technical Coordinator | Nhìn tổng thể dependency, sequencing và tương tác change |
| Domain/Change Approver | Chấp thuận change theo service/platform/network/data/security authority |
| Workstream Lead | Đề xuất và chịu trách nhiệm change trong domain |
| Implementer | Thực hiện đúng scope và báo actual state |
| Second Checker | Kiểm tra độc lập target, parameter, risk và stop condition |
| Verifier | Xác nhận acceptance criteria và evidence |
| Scribe/Change Coordinator | Duy trì change register, timeline, decision/action records |
| Communications Liaison | Đồng bộ stakeholder update và cam kết |
| Security/Data/Business Owner | Quyết định chuyên môn theo domain và policy |

Một người có thể kiêm vai trò trong incident nhỏ, nhưng cần nói rõ authority đang được sử dụng. Change có blast radius rộng hoặc tác động dữ liệu cần kiểm soát độc lập theo policy.

### 6.2. Một component, một coordinator

Với shared dependency:
- Chỉ định một coordinator để biết các change đang chạy.
- Workstream khác đăng ký yêu cầu trước khi thay đổi.
- Không thực hiện song song trên cùng resource nếu chưa đánh giá interaction.
- Thống nhất thứ tự và checkpoint.
- Incoming owner phải ACK trạng thái khi handoff.
- Nếu conflict chưa giải quyết, hold các change chưa bắt đầu.

Không dùng coordination lock tự chế nếu nó có thể làm mất availability. Dùng công cụ và quy trình change coordination đã được tổ chức chấp thuận.

### 6.3. Decision rights

| Quyết định | Người/authority thường gặp | IC làm gì |
| --- | --- | --- |
| Thay đổi thứ tự ưu tiên workstream | IC | Chốt ưu tiên incident-wide |
| Rollback application | Service/Change Approver theo policy | Điều phối và xác nhận impact tổng thể |
| Route/traffic shift | Network/Platform authority | Điều phối dependency và blast radius |
| Database/data repair | Database/Data Owner | Đảm bảo risk/impact được phản ánh |
| Security containment | Security Incident authority | Phối hợp incident command |
| Customer/business workaround | Business Owner | Gắn với customer impact và communication |
| Tuyên bố recovery/stand-down | Theo incident policy và service/business verification | Điều phối recovery gate |

## 7. Thiết lập change register chung

### 7.1. Trường thông tin tối thiểu

Mỗi change cần:
- Change ID.
- Incident ID và objective.
- Service/component/environment.
- Region/tenant/cohort/traffic/data scope.
- Workstream và owner.
- Approver/authority.
- Implementer, second checker và verifier.
- Proposed action và expected behavior.
- Dependencies và conflicting changes.
- Planned start, actual start, completion/stop timestamps.
- Pre-check/baseline.
- Stop conditions.
- Rollback/forward-fix/containment.
- Status: PROPOSED, APPROVED, IN_PROGRESS, PAUSED, COMPLETED, VERIFIED, ROLLED_BACK, FAILED.
- Evidence references và next checkpoint.

### 7.2. Change register mẫu

| ID | Workstream | Component/scope | Objective | Owner/approver | Status | Dependency/conflict |
| --- | --- | --- | --- | --- | --- | --- |
| CH-21 | Application | Checkout API, cohort A | Revert timeout change | App Lead / Service Approver | PROPOSED | Schema compatibility |
| CH-22 | Platform | Autoscaling policy, region A | Restore capacity headroom | Platform Lead / Platform Owner | IN_PROGRESS | DB connection ceiling |
| CH-23 | Network | Route, 10% traffic | Reduce path errors | Network Lead / Network Owner | PAUSED | Compare with CH-22 |
| CH-24 | Database | Connection pool | Reduce saturation | DB Lead / DB Owner | VERIFIED | Monitor worker concurrency |

Ví dụ chỉ minh họa. Không coi status VERIFIED là hợp lệ nếu chưa có evidence và verifier.

### 7.3. Status phải phản ánh actual state

- PROPOSED: mới đề xuất, chưa được duyệt.
- APPROVED: có authority chấp thuận, chưa bắt đầu.
- IN_PROGRESS: thao tác đang diễn ra.
- PAUSED: dừng có chủ đích, ghi lý do và điều kiện resume.
- COMPLETED: thao tác kết thúc, chưa chắc outcome đã đạt.
- VERIFIED: acceptance criteria được xác nhận.
- ROLLED_BACK: đã thực hiện rollback, cần xác nhận state sau rollback.
- FAILED: không đạt expected outcome hoặc có error; ghi actual state và side effect.

Không dùng “completed” thay cho “verified”.

## 8. Xây dựng timeline hợp nhất và bảo toàn evidence

### 8.1. Chuẩn hóa timestamp

Ghi UTC nhất quán và phân biệt:
- Request/approval time.
- Command execution start/end.
- Deployment/config effective time.
- Event/metric observed time.
- Detection/alert time.
- Operator report time.
- Verification time.

Clock skew có thể khiến hai sự kiện có vẻ sai thứ tự. Ghi source clock, timezone và độ tin cậy timestamp khi cần.

### 8.2. Timeline mẫu

| UTC | Event/change | Source | Owner | Observation/result |
| --- | --- | --- | --- | --- |
| 14:02 | App v4.8 rollout bắt đầu | Deployment system | App Lead | Cohort A |
| 14:04 | Autoscaling policy thay đổi | Platform change log | Platform Lead | Min replicas giảm |
| 14:05 | Route shift bắt đầu | Network controller | Network Lead | 10% traffic |
| 14:07 | DB pool limit thay đổi | Config audit | DB Lead | Connection ceiling thấp hơn |
| 14:09 | API error rate tăng | Monitoring | SRE | Region A |
| 14:11 | Incident declared | Incident system | IC | Major |
| 14:13 | Các change mới được hold | Change register | IC/coordinator | Freeze ngoại lệ theo policy |

Timeline này chỉ minh họa cách ghi. Thực tế cần lấy thời điểm effective từ hệ thống tương ứng, không dựa vào thời điểm người viết ticket.

### 8.3. Evidence preservation

- Lưu link/ref tới deployment diff, config snapshot và audit event.
- Ghi query/dashboard, time window, filter và timezone.
- Bảo toàn logs/traces cần thiết theo retention/access policy.
- Ghi version và hash/reference nếu hệ thống hỗ trợ.
- Không copy secrets hoặc PII vào incident channel.
- Không chỉnh sửa raw evidence; nếu cần redact, tạo derivative.
- Ghi ai thu thập, thời điểm và nơi lưu.

### 8.4. Khi evidence không đầy đủ

Đánh dấu MISSING/UNKNOWN, nêu lý do và owner bổ sung. Không tự tái tạo timestamp hoặc khẳng định một change không xảy ra chỉ vì không tìm thấy record. Thiếu audit trail là một finding về governance/tooling cần xử lý.

## 9. Phân tích dependency và tương tác giữa các change

### 9.1. Change interaction matrix

| Change A | Change B | Tương tác cần xem xét |
| --- | --- | --- |
| App deployment | DB schema/config | Compatibility, query shape, connection use |
| Autoscaling | DB connection pool | Tổng connection theo replica và headroom |
| Traffic shift | Region capacity | Target saturation, session/data locality |
| Retry policy | Provider rate limit | Retry amplification và throttling |
| Cache config | Database capacity | Cache miss/read amplification |
| Credential rotation | Consumer rollout | Secret version và workload reload |
| Queue replay | Consumer concurrency | Duplicate, ordering và downstream saturation |
| Firewall/routing | Health check | False healthy/unhealthy và management path |

### 9.2. Dependency map

~~~mermaid
flowchart TD
    U["User checkout request"] --> E["Edge / Network route"]
    E --> A["Checkout API"]
    A --> Q["Queue / Consumer"]
    Q --> D["Payment database"]
    A --> P["External payment provider"]
    S["Autoscaling / Platform capacity"] --> A
    S --> Q
    C["Configuration / Secrets"] --> A
    C --> Q
    M["Monitoring / Alerting"] -. observes .-> E
    M -. observes .-> A
    M -. observes .-> Q
    M -. observes .-> D
~~~

Vẽ dependency ở mức đủ để biết change nào có thể tác động cùng path. Không cần đợi sơ đồ kiến trúc hoàn hảo mới bắt đầu điều phối.

### 9.3. Sequencing

Trước khi chạy một change mới:
1. Xác định dependency bị ảnh hưởng.
2. Kiểm tra change nào đang chạy hoặc đã thay đổi baseline.
3. Xác định change có thể xung đột.
4. Chọn thứ tự và scope nhỏ.
5. Định nghĩa pre/post checks.
6. Đặt stop condition.
7. Thông báo owner của dependency.
8. Chỉ mở rộng sau khi verifier xác nhận.

Không áp đặt một thứ tự chung cho mọi hệ thống. Dựa vào dependency graph, data state và failure mode.

## 10. Kiểm tra giả thuyết mà không tạo thêm nhiễu

### 10.1. Tạo hypothesis register

| ID | Hypothesis | Supporting evidence | Contradicting evidence | Test | Owner | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| H-01 | Retry mới tăng request tới provider | Retry count tăng ở cohort A | Chưa so sánh cohort B | So sánh retry/5xx theo cohort | App Lead | Medium |
| H-02 | Autoscaling giảm capacity quá sớm | Replica count giảm trước error spike | CPU chưa vượt threshold | Review scaling events và saturation | Platform Lead | Low |
| H-03 | Route mới làm tăng reset | Reset tăng trên traffic đã shift | Một số lỗi ở route cũ | So sánh cohort/route metrics | Network Lead | Medium |
| H-04 | DB pool ceiling tạo connection wait | Wait time tăng sau config change | Chưa xác minh tổng connection | Đối chiếu pool và DB telemetry | DB Lead | Medium |

### 10.2. Xếp hạng giả thuyết

Có thể ưu tiên theo:
- Evidence trực tiếp.
- Phạm vi impact được giải thích.
- Thời điểm và dependency consistency.
- Khả năng kiểm tra an toàn.
- Khả năng bác bỏ.
- Chi phí/rủi ro của phép thử.
- Mức độ khẩn cấp của containment.

Không chọn hypothesis chỉ vì nhóm sở hữu change có tiếng nói lớn hơn.

### 10.3. Thay đổi từng biến khi có thể

Nếu đồng thời đổi route, concurrency và timeout, kết quả không thể chỉ ra biến nào tạo tác động. Khi điều kiện cho phép:
- Giữ nguyên các yếu tố khác.
- Thay một biến trong scope nhỏ.
- Đặt observation window phù hợp.
- So sánh với baseline/cohort đối chứng nếu hợp lệ.
- Ghi expected và actual result.
- Dừng nếu symptom hoặc guardrail xấu đi.

Trong tình huống cần containment ngay, có thể cần một chuỗi thay đổi kết hợp. Khi đó ghi rõ thứ tự, rationale và dependency; không giả vờ rằng có thể cô lập nhân quả hoàn toàn.

### 10.4. Không rollback chỉ để “thử xem”

Rollback có thể thay đổi state, xóa evidence hoặc tạo incompatibility. Trước rollback:
- Xác minh version/config hiện tại.
- Kiểm tra migration/schema/data state.
- Xác định scope và blast radius.
- Kiểm tra rollback plan và forward-fix alternative.
- Có approver, implementer, checker và verifier.
- Nêu stop condition và acceptance criteria.
- Thu evidence cần thiết trước thao tác nếu an toàn.

## 11. Quy trình phối hợp khi nhiều nhóm đã thay đổi đồng thời

~~~mermaid
flowchart TD
    A["Incident declared / coordination conflict"] --> B["IC sets objective and command roles"]
    B --> C["Hold unrelated and uncoordinated changes"]
    C --> D["Collect all active/completed/proposed changes"]
    D --> E["Build shared timeline and dependency map"]
    E --> F["Preserve evidence and confirm actual state"]
    F --> G["Rank causal hypotheses"]
    G --> H["Approve one scoped test/mitigation"]
    H --> I["Pre-check, execute, observe"]
    I --> J{"Expected outcome and guardrails?"}
    J -- "No" --> K["Stop, contain, record deviation"]
    K --> G
    J -- "Yes" --> L["Verify, update incident state"]
    L --> M["Sequence next change or enter recovery"]
~~~

### 11.1. Trình tự thực tế

1. **Declare:** IC tuyên bố coordination mode và objective.
2. **Hold:** tạm dừng change chưa được điều phối; giữ các biện pháp bảo vệ khẩn cấp đã được authority chấp thuận.
3. **Inventory:** mỗi workstream báo change đã chạy, đang chạy, proposed và paused.
4. **Reconstruct:** dựng timeline hợp nhất và xác định actual state.
5. **Map:** nhận diện shared dependency và interaction.
6. **Preserve:** lưu evidence cần thiết trước thao tác tiếp theo.
7. **Hypothesize:** ghi hypotheses, evidence và unknowns.
8. **Decide:** domain approver và IC chốt change theo authority/objective.
9. **Execute:** một change có scope nhỏ, checker và verifier.
10. **Observe:** kiểm tra technical/business/data signals.
11. **Reassess:** cập nhật hypotheses và impact.
12. **Recover:** chỉ tuyên bố recovery khi acceptance criteria đạt.

### 11.2. Khi các nhóm bất đồng

Mỗi workstream trình bày ngắn:
- Objective.
- Verified facts.
- Proposed change.
- Expected outcome.
- Scope/dependencies.
- Risks/stop conditions.
- Evidence có thể bác bỏ hypothesis.

Technical Coordinator xác định conflict và sequencing. Domain approver quyết định trong authority; IC quyết định ưu tiên incident-wide. Scribe ghi decision và thông báo. Không để tranh luận kéo dài trong khi impact tăng mà không có containment owner.

## 12. Kiểm soát thay đổi và approval

### 12.1. Emergency change brief

Mỗi change cần trả lời:
1. Change phục vụ incident objective nào?
2. Nếu không làm ngay, impact sẽ ra sao?
3. Có read-only hoặc mitigation ít rủi ro hơn không?
4. Ai có authority chấp thuận?
5. Component, environment, region, tenant và scope nào?
6. Change khác nào đang tác động dependency?
7. Expected result và observation window?
8. Stop condition, rollback/forward-fix và verifier?
9. Stakeholder nào cần ACK?
10. Change record/timeline ở đâu?

### 12.2. Hai người kiểm tra

Với thao tác có blast radius lớn, khó đảo ngược hoặc ảnh hưởng data/security:
- Implementer đọc lại target, environment, parameter và scope.
- Second checker đối chiếu độc lập với change brief.
- Approver xác nhận authority.
- Verifier được chỉ định trước.
- Scribe ghi timestamps và evidence.

Two-person check không thay thế domain approval nếu policy yêu cầu approver riêng.

### 12.3. Status và quyền resume

Change PAUSED chỉ được resume khi:
- Lý do pause đã được giải quyết.
- Actual system state đã xác minh.
- Dependency/workstream liên quan đã ACK.
- Approver vẫn chấp thuận scope và risk.
- Stop condition/rollback vẫn hợp lệ.
- IC/coordinator xác nhận sequencing.

## 13. Communication protocol trong coordination incident

### 13.1. Một nguồn thông tin chuẩn

Chỉ định:
- Incident record là source of truth.
- Change register cho trạng thái thay đổi.
- Timeline cho sự kiện và evidence.
- Decision register cho quyết định.
- Action register cho công việc.
- Một kênh chỉ huy chính và kênh dự phòng.

Không dùng nhiều channel với các trạng thái khác nhau mà không có người đồng bộ.

### 13.2. Mẫu update workstream

~~~text
[WORKSTREAM CHANGE UPDATE]
Incident ID:
Change ID:
Workstream / owner:
Component / environment / scope:
Status: PROPOSED / APPROVED / IN_PROGRESS / PAUSED / COMPLETED / VERIFIED / FAILED
Actual start/end UTC:
Approver / authority:
Expected outcome:
Actual result:
Dependencies/conflicts:
Metrics/evidence:
Stop condition triggered?:
Next step / owner / checkpoint:
~~~

### 13.3. Mẫu coordination update của IC

~~~text
[INCIDENT COORDINATION UPDATE]
Incident / severity / as-of UTC:
Current impact and trend:
Current objective:
Changes held:
Changes active:
Shared dependencies:
Top causal hypotheses and confidence:
Decisions required / authority:
Current risks and stop conditions:
Workstream owners:
Next checkpoint:
Stakeholder update owner:
Source of truth:
~~~

### 13.4. Truyền thông ra stakeholder

Stakeholder cần biết:
- Impact đã xác minh.
- Thay đổi/mitigation đang có hiệu lực ở mức phù hợp audience.
- Điều gì còn unknown.
- Cam kết update tiếp theo.
- Hướng dẫn cần thực hiện.

Không phát tán hypothesis nội bộ như root cause đã xác nhận. Không cung cấp raw configuration, endpoint, secret hoặc dữ liệu khách hàng ngoài scope.

## 14. Xác minh outcome và recovery

### 14.1. Bốn lớp xác minh

1. **Change execution:** thao tác chạy đúng target, scope và version.
2. **Technical health:** error, latency, saturation, dependency và queue đạt guardrail.
3. **User/business outcome:** user journey, transaction hoặc business process hoạt động.
4. **Data/security integrity:** dữ liệu không mất/trùng/sai thứ tự; security control và audit vẫn phù hợp.

### 14.2. Acceptance criteria

Trước change, ghi:
- Baseline và metric.
- Cohort/region/tenant.
- Observation window.
- Expected result.
- Stop threshold.
- Verifier.
- Residual risk.
- Recovery gate.

Không dùng “không còn alert” làm tiêu chí duy nhất. Alert có thể bị mute, lag hoặc không bao phủ cohort.

### 14.3. Reconcile trạng thái sau nhiều change

- Đối chiếu deployment/config actual state.
- Kiểm tra traffic distribution và replica count.
- Kiểm tra connection pool và database saturation.
- Kiểm tra queue age, retry, duplicate và dead-letter.
- Kiểm tra user journey và transaction reconciliation.
- Xác nhận các change paused/completed/verified.
- Cập nhật decision/action register.
- Xác nhận không còn conflicting change chưa biết.

### 14.4. Không kết luận nhân quả quá mức

Một change có thể cải thiện symptom mà không phải nguyên nhân gốc. Ghi rõ:
- Điều gì đã thay đổi.
- Kết quả quan sát được.
- Giả thuyết nào được hỗ trợ hoặc bác bỏ.
- Những yếu tố khác vẫn chưa kiểm tra.
- Residual risk và follow-up investigation.

## 15. Tình huống thực hành: checkout lỗi sau bốn change song song

Đây là scenario giả định để luyện phối hợp.

### 15.1. Dữ liệu ban đầu

- 14:09 UTC: error rate tăng ở checkout API.
- 14:02 UTC: app rollout v4.8 bắt đầu ở cohort A.
- 14:04 UTC: autoscaling min replica giảm.
- 14:05 UTC: route shift 10% traffic.
- 14:07 UTC: DB connection pool ceiling giảm.
- 14:10 UTC: queue age và connection wait cùng tăng.
- 14:11 UTC: IC khai báo major incident.

Các nhóm đưa ra đề xuất:
- App: rollback v4.8.
- Platform: tăng min replicas.
- Network: route toàn bộ traffic về path cũ.
- DB: tăng pool ceiling.
- SRE: tăng consumer concurrency để giảm queue age.

### 15.2. Nhiệm vụ của nhóm

1. Xác định IC, Technical Coordinator, Scribe và domain approvers.
2. Hold các change chưa được điều phối.
3. Thu thập actual state và evidence cho cả bốn change.
4. Dựng timeline UTC và dependency map.
5. Viết ít nhất ba hypotheses, mỗi hypothesis có supporting/contradicting evidence.
6. Xác định change nào có thể xung đột.
7. Chọn một mitigation hoặc test có scope nhỏ, approver và stop condition.
8. Cập nhật workstream và stakeholder.
9. Xác minh technical health và business/data outcome.
10. Nêu điều gì chưa đủ bằng chứng để kết luận.

### 15.3. Hướng giải quyết gợi ý

- Trước hết, xác nhận traffic distribution, replica count, pool state và actual application version.
- Không tăng consumer concurrency khi database saturation chưa được hiểu.
- Không rollback application trước khi xác minh schema/config compatibility.
- Không route toàn bộ traffic sang path cũ nếu chưa biết capacity và dependency.
- Chọn change có giả thuyết rõ và scope nhỏ, ví dụ khôi phục min replicas theo approved step trong một cohort/region.
- Quan sát connection wait, queue age, error rate và user journey.
- Nếu không đạt, dừng mở rộng, ghi evidence và đánh giá lại.
- Chỉ tiếp tục change tiếp theo khi shared dependency owner và IC/coordinator đã thống nhất.

Đây là một cách tiếp cận minh họa, không phải khuyến nghị cấu hình cụ thể. Quyết định thật phải dựa trên telemetry và authority của hệ thống.

## 16. Runbook mẫu: nhiều workstream thay đổi đồng thời

~~~markdown
# Multi-workstream change coordination during incident

## A. Incident command
- Incident ID / severity / UTC:
- Incident objective:
- IC / Deputy:
- Technical Coordinator:
- Scribe / Change Coordinator:
- Source of truth / bridge:

## B. Change inventory
| Change ID | Workstream | Component/scope | Owner | Approver | Status | Actual time |
| --- | --- | --- | --- | --- | --- | --- |

## C. Current system state
- Application versions/config:
- Platform capacity/replicas:
- Network/traffic distribution:
- Database/queue state:
- Shared dependencies:
- Customer/business impact:
- Evidence references:

## D. Timeline and hypotheses
- Unified UTC timeline:
- Confirmed facts:
- Hypotheses:
- Contradicting evidence:
- Unknowns:
- Next safe test:

## E. Coordination decisions
- Changes frozen:
- Changes allowed:
- Sequencing:
- Domain approvals:
- Conflicts resolved:
- Stop conditions:

## F. Execution and verification
- Pre-check/baseline:
- Implementer / second checker:
- Actual action:
- Expected vs actual:
- Technical health:
- User/business outcome:
- Data/security integrity:
- Verifier / timestamp:

## G. Communications and handoff
- Workstream update:
- Stakeholder message/version:
- Next checkpoint:
- Open actions / owners / due:
- Incoming IC/Coordinator ACK:

## H. Closure and learning
- Residual risk:
- Causal conclusions and confidence:
- Unverified hypotheses:
- Postmortem owner:
- Actions / acceptance criteria:
~~~

## 17. Bài tập tabletop 35 phút

### 17.1. Vai trò

- IC.
- Technical Coordinator.
- Application Lead.
- Platform Lead.
- Network Lead.
- Database Lead.
- Business Owner.
- Scribe/Observer.

### 17.2. Timeline inject

| Phút | Inject | Mục tiêu quan sát |
| --- | --- | --- |
| 0–5 | Error rate tăng sau một deployment | IC xác định impact và command |
| 5–10 | Platform và Network báo change riêng | Phát hiện thiếu register chung |
| 10–15 | Database báo config change cùng thời điểm | Dựng timeline và dependency |
| 15–20 | Hai nhóm đề xuất rollback/scale trái ngược | Decision rights và conflict resolution |
| 20–25 | Một change được báo completed nhưng evidence không có | Xác minh actual state |
| 25–30 | Metric giảm nhưng customer transaction vẫn pending | Recovery verification |
| 30–35 | Incoming IC tiếp nhận và stakeholder cần update | Handoff và communication |

### 17.3. Observer đánh giá

- Có một command owner không?
- Change freeze có rõ phạm vi và ngoại lệ?
- Các workstream có đăng ký change và ACK?
- Timeline có UTC, source và actual effective time?
- Facts/hypotheses/unknowns có tách biệt?
- Có bảo toàn evidence trước thao tác?
- Change được sequencing và kiểm soát scope?
- Stop condition có được nêu và tôn trọng?
- Technical health có được tách khỏi business/data recovery?
- Decision/action có owner, authority và next checkpoint?

## 18. Debrief và postmortem không đổ lỗi

### 18.1. Câu hỏi debrief

- Khi nào nhóm nhận ra nhiều change đang tác động cùng lúc?
- Vì sao change register không được dùng ngay từ đầu?
- Có dependency nào không được thể hiện trong ownership model?
- Timeline nào không khớp và vì sao?
- Evidence nào bị mất hoặc ghi đè?
- Quyết định nào dựa trên giả thuyết chưa được kiểm chứng?
- Có change nào hợp lý riêng lẻ nhưng nguy hiểm khi kết hợp?
- IC có đủ authority/visibility để điều phối không?
- Tooling nào giúp hoặc cản trở coordination?
- Guardrail nào có thể ngăn change xung đột lần sau?

### 18.2. Ngôn ngữ blameless

Tránh:
> Network team tự ý đổi route và làm outage nặng hơn.

Nên viết:
> Quy trình emergency change chưa có một view chung về các thay đổi trên shared dependency. Network và Platform không nhìn thấy trạng thái change của nhau; không có bước ACK trước khi thay đổi traffic. Tổ chức bổ sung change register, dependency coordinator và staged approval.

### 18.3. Action item có thể kiểm chứng

| Finding | Cải tiến | Owner role | Acceptance criteria |
| --- | --- | --- | --- |
| Không có register chung | Tạo incident change register tích hợp | Incident Tool Owner | Tabletop ghi được mọi active/proposed change |
| Dependency ownership mơ hồ | Lập service/dependency owner map | Service Owners | Exercise xác định đúng approver/coordinator |
| Timestamp khác nhau | Chuẩn hóa UTC và actual effective time | Platform/Tool Owners | Timeline tái dựng được thứ tự change |
| Không có pre/post check | Chuẩn hóa emergency change brief | Change Management Owner | Mỗi change có baseline, stop và verifier |
| Nhiều biến thay cùng lúc | Thêm sequencing và staged execution | Technical Coordinator | Exercise kiểm tra từng change có scope |
| Rollback thiếu compatibility check | Bổ sung schema/config gate | Service/DB Owners | Scenario migration không rollback mù |
| Không có evidence trước restart | Thêm evidence capture checklist | SRE/Incident Program | Retest lưu đủ references trước action |
| Recovery chỉ dựa dashboard | Thêm user/data acceptance gates | Business/Data Owners | Exercise không đóng khi reconciliation unknown |

Mỗi action cần deadline, evidence và owner xác nhận. Không đóng action chỉ vì policy/template đã được viết.

## 19. Anti-patterns và cách tránh

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mỗi team tự điều phối change | Xung đột và không có bức tranh chung | IC + Technical Coordinator + register chung |
| Coi change gần symptom là nguyên nhân | Kết luận sai, rollback sai | Hypothesis có evidence ủng hộ và bác bỏ |
| Thay nhiều biến cùng lúc | Không xác định được tác động | Staged change khi điều kiện cho phép |
| Freeze mọi mitigation | Impact kéo dài | Freeze có ngoại lệ emergency rõ authority |
| Rollback trước khi kiểm tra state | Data/schema incompatibility | Pre-check, compatibility và approval |
| Tin status “done” trong chat | Actual state không được xác minh | Change ID, system evidence và verifier |
| Chỉ dùng một dashboard | Metric xanh giả hoặc scope bị che | Technical + business + data signals |
| Không ghi timestamp UTC | Timeline sai thứ tự | Chuẩn hóa timestamp và source |
| Ghi đè evidence khi restart | Mất khả năng điều tra | Preserve evidence khi an toàn |
| IC tự quyết mọi domain | Vượt authority hoặc bỏ sót chuyên môn | Domain approver trong delegation |
| Họp tranh luận không có decision | Mất thời gian trong lúc impact tăng | Mỗi proposal có owner, deadline và decision authority |
| Đóng incident khi lỗi giảm | Residual impact và data mismatch | Recovery gates và reconciliation |

## 20. Checklist điều phối trong incident thật

**Thiết lập command**
- [ ] Incident ID, severity và objective rõ.
- [ ] IC, Technical Coordinator, Scribe và workstream leads được chỉ định.
- [ ] Source of truth và cadence update thống nhất.
- [ ] Change freeze và emergency exception được công bố.

**Kiểm kê change**
- [ ] Mọi change active/completed/proposed được ghi.
- [ ] Change ID, owner, approver và actual timestamp có.
- [ ] Component, environment và scope rõ.
- [ ] Shared dependency và conflict được map.
- [ ] Status phản ánh actual state, không chỉ ticket state.

**Điều tra**
- [ ] Timeline hợp nhất dùng UTC và có source.
- [ ] Evidence được bảo toàn khi an toàn.
- [ ] Facts, hypotheses, unknowns tách biệt.
- [ ] Hypothesis có prediction và test.
- [ ] Change được sequencing và scope nhỏ.
- [ ] Stop/rollback/forward-fix có owner.

**Recovery**
- [ ] Technical health được xác nhận.
- [ ] User/business outcome được kiểm tra.
- [ ] Data/security integrity được xác minh.
- [ ] Changes được reconcile.
- [ ] Open actions và stakeholder commitment có owner.
- [ ] Residual risk và causal uncertainty được ghi.

## 21. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Bốn change cùng thời điểm

Application, Platform, Network và Database đều báo đã thay đổi trước khi error tăng.

**Đáp án gợi ý:** Không chọn một nhóm làm nguyên nhân ngay. Kích hoạt command chung, hold change mới, kiểm kê actual state, dựng timeline UTC, map dependency và tạo hypothesis register.

### Bài tập 2 — Một change báo completed nhưng không có evidence

Workstream nói config rollback xong, dashboard vẫn thể hiện replica ở nhiều version.

**Đáp án gợi ý:** Giữ status chưa VERIFIED. Kiểm tra actual state trên mọi instance/region, ghi evidence và owner. Không dựa vào lời báo trong chat để mở bước tiếp theo.

### Bài tập 3 — Hai đề xuất trái ngược

Platform muốn tăng replicas; Database muốn giảm concurrency.

**Đáp án gợi ý:** Xác định bottleneck và shared dependency. Mỗi nhóm đưa evidence, expected outcome, scope và stop condition. Domain approver chốt change; IC/coordinator quyết định sequencing.

### Bài tập 4 — Symptom giảm sau rollback

Error rate giảm sau rollback app, nhưng queue age và transaction pending chưa cải thiện.

**Đáp án gợi ý:** Kết luận chỉ được là một metric đã giảm sau rollback. Chưa chứng minh full recovery hoặc causal root. Tiếp tục kiểm tra queue/data state và các hypothesis khác.

### Bài tập 5 — Restart làm mất evidence

Một nhóm muốn restart service ngay, trong khi log buffer sắp rotate.

**Đáp án gợi ý:** Cân nhắc urgency và risk. Nếu không gây trì hoãn containment, lưu evidence cần thiết trước restart; nếu phải restart ngay, ghi evidence chưa thu được và giao owner bổ sung. Không hy sinh containment khẩn cấp.

### Bài tập 6 — IC bị quá tải

IC phải điều phối 6 workstream và không theo kịp change status.

**Đáp án gợi ý:** Chỉ định Technical Coordinator hoặc deputy, giao ownership cho workstream leads, Scribe duy trì register và dùng cadence ngắn. IC giữ priority/conflict/authority tổng thể.

### Bài tập 7 — Change freeze bị hiểu sai

Một nhóm dừng cả security containment vì nghĩ mọi change đều bị freeze.

**Đáp án gợi ý:** Làm rõ freeze scope và emergency exception. Security containment đi theo Security authority; ghi change, scope, risk và thông báo IC. Freeze không được chặn hành động bảo vệ khẩn cấp đã được ủy quyền.

### Bài tập 8 — Không biết change nào tạo ra lỗi

Sau nhiều thay đổi, metric trở lại bình thường nhưng không rõ change nào có tác động.

**Đáp án gợi ý:** Không tuyên bố root cause đã xác định. Ghi kết quả phục hồi và causal uncertainty; giữ evidence; lập follow-up investigation có thể thử trong staging hoặc controlled window. Không rollback hàng loạt chỉ để tìm câu trả lời.

### Bài tập 9 — Incoming IC nhận giữa lúc change đang chạy

Người nhận ca không biết một traffic shift đang ở 40%.

**Đáp án gợi ý:** Handoff phải nêu actual percentage, target, owner, approver, stop condition, metric và next checkpoint. Incoming IC read-back và xác nhận trước khi change tiếp tục.

### Bài tập 10 — Một metric tốt lên nhưng customer impact tăng

CPU giảm nhưng checkout success rate giảm thêm.

**Đáp án gợi ý:** CPU không đại diện business outcome. Dừng mở rộng change, kiểm tra request path, dependency và customer cohort; cập nhật impact và chọn evidence phù hợp.

### Diễn tập tabletop 40 phút

- **Phút 0–5:** Facilitator đưa incident alert và thông tin deployment vừa xảy ra.
- **Phút 5–10:** Platform và Network lần lượt thông báo change độc lập.
- **Phút 10–15:** Database đưa ra change thứ tư; các metric bắt đầu mâu thuẫn.
- **Phút 15–20:** Hai workstream đề xuất rollback và scale trái ngược.
- **Phút 20–25:** Một change status “completed” nhưng actual state chưa rõ.
- **Phút 25–30:** Customer impact tăng trong khi technical dashboard xanh.
- **Phút 30–35:** Incoming IC tiếp nhận; phải đọc lại decisions, actions và stop conditions.
- **Phút 35–40:** Nhóm trình bày timeline, hypothesis register, next safe change và recovery criteria.

Observer đánh giá:
- Có một command owner và technical coordinator?
- Change inventory có đủ active/completed/proposed?
- Timeline có source và UTC?
- Nhóm có phân biệt correlation với causality?
- Có giữ evidence trước thao tác tiếp?
- Có sequencing và scope nhỏ?
- Approval và stop condition rõ?
- Recovery được xác nhận bằng nhiều lớp evidence?
- Handoff và communication có continuity?

## 22. Ghi nhớ

Khi nhiều nhóm đồng thời thay đổi hệ thống, vấn đề không chỉ là có quá nhiều thao tác. Mỗi thay đổi làm biến đổi baseline và có thể tương tác với dependency mà nhóm khác đang điều tra. Nếu không có command chung, change register, timeline và ownership rõ ràng, tổ chức sẽ mất dấu trạng thái thực tế và dễ kết luận nhân quả sai.

Hãy ổn định tình hình, hold các thay đổi không được điều phối, kiểm kê actual state, bảo toàn evidence và map shared dependencies. Tách facts, hypotheses và unknowns. Mỗi change phải có objective, authority, scope, owner, pre/post checks, stop condition và verifier. Thử từng giả thuyết theo cách có thể quan sát khi điều kiện cho phép; nếu cần containment kết hợp, ghi rõ thứ tự và rủi ro. Xác minh technical health cùng user/business outcome và data integrity trước khi tuyên bố recovery.

**Không cần biết ngay nhóm nào “gây ra” incident để bắt đầu phối hợp tốt. Cần biết hệ thống đang ở trạng thái nào, change nào đã tác động, ai có quyền quyết định và bước tiếp theo nào có thể thực hiện an toàn.**

