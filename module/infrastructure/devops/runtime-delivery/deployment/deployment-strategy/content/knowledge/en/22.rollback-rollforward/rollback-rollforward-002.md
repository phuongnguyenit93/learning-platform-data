# Xác định tín hiệu kích hoạt rollback và người có quyền quyết định

> **Chương:** Rollback và Roll-forward  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi một bản phát hành có dấu hiệu gây sự cố, đội vận hành phải quyết định nhanh: tiếp tục quan sát, pause rollout, chuyển traffic về phiên bản trước, hay sửa lỗi bằng một bản roll-forward. Quyết định chậm có thể làm tăng blast radius; quyết định vội có thể làm mất dữ liệu, tạo giao dịch trùng hoặc khiến hệ thống không thể phục hồi.

Một quy trình đáng tin cậy cần hai thứ được xác định trước: **tín hiệu nào đủ để kích hoạt hành động** và **ai có quyền ra quyết định ở từng mức độ**. Tín hiệu cần kết hợp metric kỹ thuật, SLO, dữ liệu nghiệp vụ, security, tương quan với release và bằng chứng về khả năng rollback. Quyền quyết định cần rõ giữa automation, on-call engineer, service owner, incident commander, database owner và business owner.

Sau bài học, người học có thể:

- Phân biệt pause, abort, rollback, roll-forward và mitigation.
- Xác định tín hiệu kích hoạt dựa trên SLO, error budget, health, business invariant và security.
- Phân biệt regression do release với sự cố dependency hoặc tải bên ngoài.
- Thiết kế ngưỡng, cửa sổ quan sát, mức nghiêm trọng và blast radius.
- Xác định ai có quyền dừng rollout, rollback tự động, phê duyệt roll-forward và quyết định phục hồi dữ liệu.
- Thiết kế quyền break-glass và cơ chế escalation khi người có thẩm quyền không phản hồi.
- Ghi lại bằng chứng, lý do, người quyết định và kết quả của từng hành động.
- Diễn tập decision path cho Rolling Update, Blue-Green, Canary và Recreate.

## 1. Phân biệt các hành động khi release gặp sự cố

Các hành động thường bị gọi chung là “rollback”, nhưng chúng có mục tiêu và tác động khác nhau.

| Hành động | Ý nghĩa | Khi dùng |
|---|---|---|
| `PAUSE` | Dừng tăng traffic hoặc tạo thêm replica/campaign wave | Cần thêm bằng chứng, metric thiếu hoặc có warning |
| `ABORT` | Kết thúc lần rollout hiện tại và không promotion candidate | Candidate không đáp ứng điều kiện phát hành hoặc có hard failure |
| `ROLLBACK` | Đưa traffic/artifact về phiên bản đã biết là tốt | Regression do release và phiên bản trước còn tương thích |
| `ROLL-FORWARD` | Phát hành bản sửa mới hoặc migration bù để đưa hệ thống tới trạng thái đúng | Rollback không an toàn, không khả thi hoặc không giải quyết được dữ liệu đã thay đổi |
| `MITIGATE` | Giảm tác động mà chưa thay version, ví dụ tắt feature flag hoặc giới hạn traffic | Cần khống chế sự cố nhanh trong khi chuẩn bị fix |
| `RESTORE` | Khôi phục dữ liệu từ backup/snapshot hoặc point-in-time recovery | Dữ liệu đã hỏng/mất và cần khôi phục theo RPO/RTO |

Pause thường là hành động ít rủi ro nhất khi chưa đủ bằng chứng. Rollback là một thay đổi production có tác động riêng; nó cần kiểm tra compatibility, state và side effect. Roll-forward không có nghĩa tiếp tục rollout như bình thường: đó là một bản sửa có kiểm soát, với gate và xác minh mới.

### 1.1. Vì sao phải tách quyết định?

Ví dụ candidate làm p99 tăng nhưng chưa gây lỗi dữ liệu:

- Pause ngăn traffic tăng thêm.
- Mitigation có thể giảm concurrency hoặc tắt một tính năng mới.
- Rollback đưa traffic về version trước nếu code/schema tương thích.
- Roll-forward có thể phù hợp nếu migration đã phá vỡ compatibility và bản cũ không thể chạy với schema hiện tại.

Một nút “rollback” duy nhất không thể biểu diễn các lựa chọn này một cách an toàn.

### 1.2. Quyết định theo hai trục

Đánh giá riêng:

1. **Mức độ ảnh hưởng:** severity, số người dùng/tenant/region bị ảnh hưởng, tốc độ lan rộng và tính chất dữ liệu.
2. **Khả năng đảo ngược:** version trước có chạy được với schema/config/message hiện tại không; thao tác đã commit có thể hoàn tác không; có backup/restore đã kiểm chứng không.

Sự cố nghiêm trọng nhưng rollback không an toàn vẫn cần mitigation ngay và một kế hoạch roll-forward/restore. Không được giả định rằng “phiên bản trước” luôn là phương án an toàn.

## 2. Các tín hiệu có thể kích hoạt rollback

Không có một metric duy nhất phù hợp cho mọi service. Tín hiệu phải được chọn theo SLO, rủi ro nghiệp vụ và đặc tính kiến trúc.

### 2.1. Tín hiệu về availability và lỗi request

- Tỷ lệ 5xx/timeout tăng vượt hard limit.
- Request success rate giảm dưới SLO hoặc burn rate tiêu thụ error budget quá nhanh.
- Readiness fail hàng loạt, Pod crash loop hoặc process restart liên tục.
- Tỷ lệ request bị reset, connection refused hoặc upstream unavailable tăng sau release.
- Một endpoint quan trọng mất khả năng phục vụ dù health tổng thể vẫn xanh.

Phải phân biệt lỗi do candidate với lỗi gateway, network, dependency hoặc traffic spike. Nếu stable và candidate cùng lỗi ở cùng mức, rollback candidate có thể không giải quyết được nguyên nhân.

### 2.2. Tín hiệu về latency và saturation

- p95/p99 vượt SLO hoặc tăng mạnh so với stable cohort.
- CPU, memory, thread pool, connection pool hoặc disk I/O chạm giới hạn.
- Queue lag, consumer backlog hoặc retry rate tăng không kiểm soát.
- Database lock wait, deadlock, query amplification hoặc replication lag tăng sau release.
- Autoscaling không theo kịp, Pod pending hoặc node capacity cạn.

Latency tăng đơn lẻ có thể do tải ngoài dự kiến. Cần đối chiếu offered load, throughput, dependency latency và candidate/stable comparison. Nếu candidate làm số query trên mỗi request tăng, đó là bằng chứng mạnh hơn một biểu đồ CPU tổng.

### 2.3. Tín hiệu nghiệp vụ và tính toàn vẹn dữ liệu

Các tín hiệu này thường có mức ưu tiên cao, kể cả khi số request bị ảnh hưởng nhỏ:

- Thanh toán bị ghi nhận thành công nhưng provider từ chối hoặc không có giao dịch tương ứng.
- Đơn hàng, tồn kho hoặc số dư bị cập nhật trùng/mất.
- Một invariant quan trọng bị vi phạm, ví dụ tổng debit/credit không cân bằng.
- Tỷ lệ giao dịch duplicate, orphan record hoặc sai trạng thái vượt ngưỡng.
- Migration làm dữ liệu không thể đọc/ghi bởi phiên bản đang chạy.
- Event/message mới khiến consumer cũ thực hiện side effect sai.

Không đợi error rate tổng thể vượt ngưỡng nếu đã xác minh một lỗi integrity nghiêm trọng. Một giao dịch sai có thể quan trọng hơn hàng nghìn request thành công.

### 2.4. Tín hiệu bảo mật và tuân thủ

- Phát hiện authorization bypass, lộ dữ liệu hoặc truy cập cross-tenant.
- Secret/token bị log hoặc trả về client.
- Thay đổi làm vô hiệu hóa audit trail hoặc encryption control.
- Dependency/artifact bị xác định có lỗ hổng nghiêm trọng đang bị khai thác.
- Chính sách compliance hoặc data residency bị vi phạm.

Security incident có thể cần cô lập traffic/feature ngay, thu thập bằng chứng và phối hợp incident commander/security owner. Rollback binary không tự động xóa dữ liệu đã bị truy cập hoặc khắc phục credential bị lộ; cần containment và remediation riêng.

### 2.5. Tín hiệu về khả năng phục hồi và vận hành

- Rollout không đạt readiness trong thời hạn đã định.
- Health gate không có dữ liệu hoặc telemetry bị stale kéo dài.
- Candidate làm tăng restart, OOM, failed probe hoặc deployment timeout.
- Control plane, traffic router hoặc migration job ở trạng thái không xác định.
- Không thể xác nhận phiên bản nào đang nhận traffic hoặc schema version nào đã áp dụng.

Thiếu telemetry không đồng nghĩa candidate tốt. Nếu không thể đánh giá an toàn, chuyển sang `HOLD`/`INCONCLUSIVE`, ngừng promotion và khôi phục observability trước khi tiếp tục.

## 3. Kết hợp tín hiệu tuyệt đối và so sánh baseline

### 3.1. Ngưỡng tuyệt đối

Absolute threshold là giới hạn không được vượt, lấy từ SLO, capacity, business invariant hoặc security policy. Ví dụ minh họa:

| Metric | Ngưỡng minh họa | Hành động gợi ý |
|---|---:|---|
| API 5xx rate | Trên 1% trong 5 phút và đủ mẫu | Pause; rollback nếu gắn với candidate và xác nhận regression |
| p99 latency | Trên 800 ms trong 2 cửa sổ | Hold/pause và điều tra saturation |
| Payment integrity violation | Bất kỳ event được xác minh | Abort/contain ngay, incident escalation |
| Pod OOM/restart | Vượt giới hạn candidate đã định | Pause rollout, kiểm tra memory profile |
| Queue lag | Tăng liên tục và vượt SLA xử lý | Giảm rollout/consumer load, điều tra downstream |

Các con số chỉ để minh họa cách diễn đạt policy. Ngưỡng thật phải được xác định từ SLO, traffic, workload và risk tolerance của service.

### 3.2. Ngưỡng so sánh với stable/baseline

Relative threshold phát hiện regression trước khi chạm hard limit. Ví dụ:

- Candidate error rate cao hơn stable 0,2 điểm phần trăm.
- p95 candidate tăng hơn 20% so với stable cùng thời điểm.
- Candidate dùng nhiều hơn 25% database query trên mỗi request.
- Business success rate giảm hơn mức cho phép so với cohort stable.

So sánh phải dùng cohort tương đồng về region, endpoint, tenant, request mix và thời gian. Nếu candidate và stable dùng chung dependency, một lỗi có thể lan sang cả hai nhóm và làm mất khả năng phân biệt nguyên nhân.

### 3.3. Minimum sample và confidence

Không rollback chỉ vì tỷ lệ trên một vài request dao động mạnh, trừ khi đó là event critical như data corruption hoặc security breach. Đặt minimum sample cho từng metric; khi chưa đủ mẫu, kết quả là `INCONCLUSIVE`, không phải `PASS`.

Với error rate/business success, cân nhắc confidence interval. Với latency, dùng percentile/phân phối phù hợp. Không diễn giải “không thấy khác biệt có ý nghĩa thống kê” thành “candidate an toàn” nếu mẫu còn nhỏ.

### 3.4. Quy tắc kết hợp

- Một hard safety event đã xác minh có thể kích hoạt abort/contain ngay (logic OR).
- Promotion chỉ được phép khi tất cả gate bắt buộc đạt (logic AND).
- Relative regression cần mức lệch đủ lớn và dữ liệu đủ tin cậy.
- Warning kéo dài có thể chuyển thành Hold.
- Telemetry thiếu hoặc baseline không hợp lệ không được tính là Pass.

## 4. Ma trận severity và hành động

Severity cần gắn với tác động thật, không chỉ với màu dashboard.

| Mức | Ví dụ | Hành động ban đầu | Quyết định tiếp theo |
|---|---|---|---|
| SEV-0/Critical | Lộ dữ liệu, authorization bypass, sai lệch tài chính nghiêm trọng | Contain/stop traffic liên quan ngay; gọi incident response | Incident commander cùng security/business/data owner quyết định rollback, roll-forward hoặc restore |
| SEV-1/High | API cốt lõi unavailable, SLO burn rất nhanh, lỗi ảnh hưởng nhiều tenant | Pause/abort rollout; giảm blast radius | On-call lead/incident commander chọn rollback nếu an toàn; nếu không, mitigation và roll-forward |
| SEV-2/Moderate | Latency/error tăng ở một phần traffic, chức năng phụ suy giảm | Hold promotion, giữ hoặc giảm canary | Service owner/on-call đánh giá thêm mẫu và chọn fix/rollback |
| SEV-3/Low | Metric warning nhỏ, không ảnh hưởng SLO/business | Tiếp tục quan sát hoặc kéo dài bake time | Release owner quyết định promotion khi gate đạt |
| UNKNOWN | Metric thiếu, telemetry stale, không xác định được version/traffic | Hold rollout và khôi phục khả năng quan sát | Incident/release lead phân công xác minh; không tự promotion |

Mức severity và ngưỡng phải được định nghĩa trong runbook của tổ chức. Bảng trên là mẫu để xây dựng policy, không thay thế quy trình incident hiện hành.

## 5. Phân biệt lỗi do release với sự cố bên ngoài

Một rollback chỉ có ích khi candidate là nguyên nhân hoặc góp phần đáng kể vào sự cố. Cần kiểm tra tương quan thời gian, phạm vi ảnh hưởng và nhóm đối chứng.

### 5.1. Bằng chứng ủng hộ giả thuyết release-induced

- Metric xấu đi ngay sau khi candidate nhận traffic.
- Candidate cohort xấu hơn stable cohort cùng thời điểm.
- Regression tập trung ở endpoint/code path mới.
- Log/trace chỉ ra exception, query hoặc dependency call mới.
- Rollback traffic về stable làm metric cải thiện theo dự đoán.
- Lỗi tái hiện được với artifact/config candidate.

### 5.2. Bằng chứng ủng hộ nguyên nhân bên ngoài

- Stable và candidate cùng xấu đi đồng thời.
- Dependency chung có incident hoặc throttling.
- Traffic tăng bất thường ở cả version.
- Network/DNS/region outage ảnh hưởng nhiều service.
- Không có thay đổi release tương ứng, nhưng lỗi xuất hiện theo một sự kiện ngoài hệ thống.

### 5.3. Khi chưa biết nguyên nhân

Không cần chờ root cause đầy đủ mới giảm blast radius. Có thể pause rollout, giảm candidate traffic, bật feature flag off hoặc chuyển traffic về stable nếu tương thích. Đồng thời thu thập log/trace/metric trước khi thay đổi làm mất bằng chứng.

Nếu lỗi đang gây tổn hại nghiêm trọng, containment ưu tiên hơn việc giữ nguyên trạng thái để điều tra. Ghi lại timestamp và hành động để đội điều tra có thể tái dựng sự kiện.

## 6. Ai có quyền quyết định?

Quyền quyết định phải được phân tầng. Một người có thể giữ nhiều vai trò trong đội nhỏ, nhưng trách nhiệm vẫn cần được nêu rõ.

### 6.1. Vai trò chính

| Vai trò | Trách nhiệm | Quyền điển hình |
|---|---|---|
| Release owner | Điều phối phát hành, theo dõi gate và rollout state | Pause rollout, đề xuất promote/rollback theo policy |
| On-call engineer | Phát hiện và xử lý sự cố trực tiếp | Dừng rollout/giảm traffic khẩn cấp theo runbook; gọi escalation |
| Service owner/tech lead | Hiểu kiến trúc, compatibility và khả năng phục hồi | Quyết định kỹ thuật rollback/roll-forward trong phạm vi service nếu được ủy quyền |
| Incident commander (IC) | Điều phối incident, phân công và quản lý timeline | Chỉ huy containment và quyết định incident action theo authority policy |
| Database/data owner | Đánh giá schema, migration, backup, consistency và restore | Phê duyệt thao tác dữ liệu/restore có rủi ro cao |
| Security incident lead | Đánh giá breach, containment, evidence và nghĩa vụ thông báo | Chỉ đạo hành động security theo policy |
| Business/product owner | Đánh giá tác động nghiệp vụ, customer impact và chấp nhận downtime | Phê duyệt trade-off nghiệp vụ hoặc tắt capability quan trọng |
| SRE/platform owner | Đánh giá hạ tầng, routing, capacity và deployment controller | Thực thi/ủy quyền thay đổi platform và traffic routing |

### 6.2. Người phát hiện có quyền dừng an toàn

On-call engineer hoặc người đang trực tiếp quan sát sự cố cần có quyền **pause rollout và ngăn promotion** ngay khi phát hiện tín hiệu đáng tin cậy. Không nên yêu cầu chờ một cuộc họp để dừng việc tăng blast radius.

Rollback tự động hoặc rollback có tác động rộng hơn cần tuân theo policy được phê duyệt trước. Với hard safety event, automation có thể tự động abort/rollback nếu điều kiện, phạm vi và rollback compatibility đã được kiểm chứng. Với dữ liệu/schema hoặc security incident phức tạp, cần escalation tới owner phù hợp.

### 6.3. Incident commander điều phối, không làm thay chuyên môn

IC chịu trách nhiệm điều phối quyết định, timeline, communication và escalation. Service owner giải thích tác động code/traffic; database owner đánh giá data safety; security lead đánh giá containment; business owner quyết định trade-off với khách hàng. IC bảo đảm có một quyết định thống nhất và người chịu trách nhiệm thực hiện.

Trong sự cố nhỏ không cần kích hoạt IC chính thức, on-call lead có thể giữ vai trò điều phối theo runbook.

## 7. Ma trận quyền quyết định (RACI gợi ý)

RACI dưới đây là mẫu. Tổ chức phải thay bằng tên vai trò thực tế và chỉ định một người Accountable cho từng quyết định.

| Quyết định | On-call | Release owner | Service owner | IC | DB/data owner | Security lead | Business owner |
|---|---|---|---|---|---|---|---|
| Pause rollout | R/A theo runbook | R | C | I/C | I | I | I |
| Abort candidate trước promotion | R | R/A | C | C khi có incident | I | I | I |
| Rollback binary tương thích | R theo policy | R | A | C | C nếu có schema/data | C nếu security | I/C |
| Roll-forward code fix | R | R | A | C | C nếu có migration | C nếu security | C |
| Schema rollback/restore | I/R theo runbook | I | C | C | A | C nếu liên quan | C nếu tác động nghiệp vụ |
| Data restore/PITR | I | I | C | C | A | C | C (phê duyệt trade-off nghiệp vụ nếu cần) |
| Security containment | R | I | C | C | C | A | I/C |
| Chấp nhận downtime/disable capability | R/C | C | C | C | C | C | A |
| Resume rollout sau incident | R | R | A | C | C | C | C khi ảnh hưởng nghiệp vụ |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm quyết định cuối), C = Consulted, I = Informed. Bảng thể hiện authority mặc định và chỉ có một A cho mỗi quyết định. Nếu incident charter chuyển quyền A ở cấp incident cho IC, phải ghi rõ người A thay thế trong decision record; không để service owner và IC cùng là A cho một quyết định.

## 8. Quyền tự động hóa và giới hạn của automation

Automation có thể phản ứng nhanh và nhất quán, nhưng chỉ nên thực hiện hành động đã có điều kiện rõ ràng, phạm vi giới hạn và khả năng kiểm chứng.

### 8.1. Hành động có thể tự động

- Pause campaign khi telemetry thiếu hoặc minimum sample chưa đạt.
- Ngừng promotion khi relative regression vượt threshold.
- Abort candidate khi hard guardrail được xác nhận.
- Rollback traffic của Canary về stable nếu policy đã kiểm tra compatibility và route rollback là an toàn.
- Tắt feature flag không phá dữ liệu khi có hard failure.
- Gửi cảnh báo và mở incident record với bằng chứng.

### 8.2. Hành động cần con người hoặc chuyên môn được ủy quyền

- Restore database từ backup/PITR.
- Chạy migration ngược có nguy cơ mất dữ liệu.
- Chuyển primary database hoặc thay đổi replication topology.
- Xóa queue/message hoặc replay side effect không idempotent.
- Thay đổi quyền truy cập, credential hoặc encryption key trong security incident.
- Chấp nhận downtime hoặc tắt chức năng tạo doanh thu/ảnh hưởng hợp đồng.

Các thao tác trên có thể được tự động hóa ở tổ chức trưởng thành, nhưng phải có runbook, test, approval model và audit được phê duyệt trước; không bật auto action chỉ vì có thể gọi API.

### 8.3. Guardrail cho auto rollback

Trước khi cho phép auto rollback, xác nhận:

- Artifact stable đã biết và còn sẵn sàng.
- Schema/config/message tương thích với stable.
- Không có migration irreversible đã làm phiên bản cũ không thể chạy.
- Traffic router có thể chuyển ngược trong giới hạn.
- Hành động idempotent và có concurrency/fencing để tránh hai controller quyết định trái ngược.
- Có timeout, retry và fallback nếu rollback command thất bại.
- Có notification, audit record và người trực chịu trách nhiệm.

Nếu bất kỳ điều kiện quan trọng nào không xác định, automation nên `HOLD` và escalate thay vì giả định rollback an toàn.

## 9. Quy trình ra quyết định theo từng bước

### 9.1. Xác nhận tín hiệu

1. Kiểm tra metric có fresh và đúng query/version không.
2. Xác nhận sample count, window và cohort.
3. Đối chiếu candidate với stable/historical baseline.
4. Kiểm tra business invariant và security signal.
5. Xác định phạm vi: Pod, version, tenant, region hay toàn service.

### 9.2. Giảm blast radius

1. Pause rollout/promotion.
2. Nếu cần, giảm candidate traffic hoặc tắt feature flag.
3. Giữ đủ stable capacity và tránh scale down version tốt.
4. Ngăn job/migration mới làm thay đổi thêm state.
5. Ghi lại version, traffic split, schema version và thời điểm.

### 9.3. Đánh giá rollback compatibility

- Binary cũ có đọc được schema mới không?
- Consumer cũ có đọc message mới đã publish không?
- Config/secret/API contract có tương thích không?
- Data migration đã ghi dữ liệu theo format mới chưa?
- Có side effect đã commit cần compensation không?
- Traffic/session đang mở có thể chuyển về version cũ không?

### 9.4. Chọn hành động

- Nếu regression gắn với candidate và rollback an toàn: rollback theo runbook.
- Nếu regression gắn với feature độc lập và flag có thể tắt an toàn: mitigation trước, sau đó quyết định rollback.
- Nếu rollback binary không tương thích: giữ traffic ở mức an toàn, roll-forward bản sửa tương thích hoặc chạy migration bù.
- Nếu dữ liệu đã hỏng: containment, dừng write liên quan, xác định phạm vi và dùng data repair/restore plan.
- Nếu nguyên nhân là dependency bên ngoài: giữ/pause rollout, bảo vệ dependency và không rollback máy móc.

### 9.5. Xác minh sau hành động

Rollback command thành công không đồng nghĩa hệ thống đã phục hồi. Xác nhận:

- Traffic thực tế về đúng version.
- Error rate, latency và business success trở lại mức chấp nhận.
- Không còn request/connection tới candidate ngoài rollback window.
- Queue lag, retry, DLQ và in-flight job ổn định.
- Schema/data invariant và giao dịch pending được đối soát.
- Không có side effect trùng do retry hoặc replay.

## 10. Khi nào rollback, khi nào roll-forward?

### 10.1. Rollback thường phù hợp khi

- Lỗi được đưa vào bởi code/config mới.
- Phiên bản trước đã biết là tốt.
- Schema, dữ liệu, message và config vẫn tương thích ngược.
- Traffic có thể chuyển về mà không tạo side effect nguy hiểm.
- Thời gian rollback đáp ứng mục tiêu khôi phục.

### 10.2. Roll-forward thường phù hợp khi

- Migration đã xóa/đổi semantics khiến code cũ không thể chạy.
- Dữ liệu mới đã được ghi theo format mà phiên bản cũ không hiểu.
- Bug nằm trong migration hoặc state machine và down migration không thể đảo ngược an toàn.
- Một security fix phải được giữ vì rollback sẽ tái mở lỗ hổng.
- Phiên bản cũ có bug khác nghiêm trọng hơn hoặc không tương thích dependency hiện tại.

### 10.3. Rollback traffic có thể khác rollback schema

Blue-Green có thể chuyển traffic về blue trong vài giây, nhưng database dùng chung vẫn giữ schema mới. Đây có thể là rollback traffic thành công mà schema không được rollback. Phải ghi riêng trạng thái artifact, routing, schema và data migration.

### 10.4. Restore là quyết định riêng

Restore database có thể gây mất write sau thời điểm backup hoặc yêu cầu replay log. Chỉ chọn khi đã đánh giá RPO/RTO, phạm vi dữ liệu và consistency giữa các hệ thống. Không restore toàn database chỉ vì một code release lỗi nếu dữ liệu vẫn còn đúng.

## 11. Quyền quyết định theo chiến lược triển khai

| Chiến lược | Quyền dừng | Hành động thường dùng | Người chịu trách nhiệm quyết định |
|---|---|---|---|
| Recreate | On-call có quyền dừng/giữ maintenance theo runbook | Không khởi động version mới hoặc khôi phục artifact cũ; kiểm tra downtime và schema | Service owner/IC; DB owner nếu có migration |
| Rolling Update | On-call/release owner pause rollout | Dừng rollout, giữ replica cũ, rollback Deployment revision nếu tương thích | Service owner hoặc IC khi incident |
| Blue-Green | On-call có thể giữ traffic ở màu hiện tại | Chuyển route về blue hoặc giữ green ở mức zero traffic | Release owner/service owner; IC nếu incident |
| Canary | Automation/on-call pause promotion ngay | Giữ/reduce traffic, abort candidate, route về stable | Policy tự động trong giới hạn; service owner/IC cho quyết định mở rộng |

### 11.1. Recreate

Do phiên bản cũ có thể đã dừng trước khi phiên bản mới Ready, quyết định rollback có thể yêu cầu khởi động lại artifact cũ và tạo downtime. Release owner cần xác nhận:

- Artifact cũ còn truy cập được và config/secret còn hợp lệ.
- Schema migration đã chạy đến bước nào.
- Có cần restore hoặc roll-forward thay vì khởi động lại app cũ.
- Business owner có chấp nhận downtime kéo dài nếu startup cũ thất bại.

### 11.2. Rolling Update

Controller có thể tự dừng rollout khi `progressDeadlineSeconds` bị vượt, nhưng trạng thái Deployment không tự xác định root cause hoặc bảo đảm rollback đúng. On-call/release owner cần kiểm tra ReplicaSet, readiness, event và metric trước khi chọn revision.

Không scale xuống tất cả Pod mới nếu chúng đang xử lý state không thể chuyển tiếp. Kiểm tra graceful shutdown, session, queue consumer và in-flight request.

### 11.3. Blue-Green

Traffic switch thường có thể đảo nhanh, nhưng chỉ an toàn nếu blue còn chạy và schema/data vẫn tương thích. Giữ blue trong rollback window theo policy; không xóa blue ngay sau cutover. IC quyết định nếu cần giữ trạng thái tạm thời để điều tra.

### 11.4. Canary

Canary phù hợp để tự động pause/abort theo gate vì blast radius ban đầu nhỏ. Tuy nhiên, message, event hoặc dữ liệu đã phát/ghi bởi candidate có thể tồn tại sau khi traffic chuyển về stable. Release owner phải xác nhận compatibility và xử lý side effect trước khi coi rollback hoàn tất.

## 12. Escalation và break-glass

### 12.1. Khi người có thẩm quyền không phản hồi

Runbook cần có escalation path theo thời gian và severity:

- SEV-0/1: gọi IC/on-call lead ngay; nếu không phản hồi trong thời hạn quy định, escalate tới engineering manager/incident commander dự phòng.
- SEV-2: release owner/service owner; nếu không phản hồi, on-call lead có quyền giữ rollout ở trạng thái pause.
- Schema/data action: gọi database owner hoặc người trực dự phòng; không tự chạy destructive migration.
- Security: gọi security incident lead; containment khẩn cấp theo policy có thể được thực hiện trước khi có đầy đủ phê duyệt.

Thời gian escalation phải do tổ chức định nghĩa theo trực ca và severity. Không đặt một khoảng chờ chung cho mọi incident.

### 12.2. Break-glass

Break-glass cho phép người được ủy quyền thực hiện hành động khẩn cấp khi quy trình thông thường không đáp ứng thời gian phản ứng. Cần:

- Identity cá nhân, quyền tạm thời và phạm vi giới hạn.
- Lý do, incident ID và action được ghi trước hoặc ngay sau hành động.
- Audit log không thể bị sửa bởi người thực hiện.
- Thông báo cho owner và người phê duyệt sau hành động.
- Thu hồi quyền tạm thời và review sau incident.

Break-glass không phải quyền dùng chung hoặc bỏ qua audit. Không đưa credential khẩn cấp vào manifest, script hoặc chat log.

### 12.3. Quyền dừng và quyền khôi phục không nhất thiết giống nhau

Nhiều người nên có quyền pause/stop để giảm rủi ro. Quyền restore dữ liệu, chạy migration destructive hoặc chấp nhận mất dữ liệu cần giới hạn hơn và yêu cầu chuyên môn/ủy quyền tương ứng.

## 13. Decision record và bằng chứng cần lưu

Mỗi lần pause, abort, rollback, roll-forward hoặc restore cần có decision record.

Thông tin tối thiểu:

- Incident ID, release/campaign ID và service.
- Artifact digest/version, config version và rollout strategy/step.
- Timestamp, region/tenant và traffic split.
- Trigger metric, query version, window, sample count và threshold.
- Baseline/stable comparison và confidence nếu có.
- Business/security/data evidence và phạm vi ảnh hưởng.
- Người phát hiện, người quyết định, người thực hiện và người được thông báo.
- Lý do chọn hành động; lý do loại trừ lựa chọn khác.
- Compatibility check cho schema, message, data và config.
- Command/action ID, kết quả, lỗi và thời gian hoàn tất.
- Verification sau hành động và điều kiện đóng incident.

Không ghi token, secret, dữ liệu cá nhân hoặc payload nhạy cảm vào decision record. Dùng ID tham chiếu tới log/trace có kiểm soát truy cập.

### 13.1. Ví dụ decision record

```yaml
decision:
  incidentId: INC-2026-042
  releaseId: checkout-2026.11.30-3
  service: checkout-api
  candidate: sha256:REPLACE_WITH_CANDIDATE_DIGEST
  stable: sha256:REPLACE_WITH_STABLE_DIGEST
  scope:
    region: ap-southeast-1
    trafficPercent: 10
  trigger:
    metric: payment_success_ratio
    candidateValue: 0.982
    stableValue: 0.997
    minimumSamplesMet: true
    window: 10m
  severity: SEV-1
  action: PAUSE_THEN_ROLLBACK_TRAFFIC
  decidedBy: incident-commander-on-duty
  consulted:
    - checkout-service-owner
    - payment-data-owner
  compatibility:
    applicationRollback: verified
    schemaRollback: not-required
    messageCompatibility: verified
  result:
    trafficStablePercent: 100
    candidatePercent: 0
    businessMetricRecovered: true
```

Đây là ví dụ cấu trúc minh họa. Không dùng giá trị giả trong production; ghi ID và kết quả thực tế từ hệ thống release/incident.

## 14. Runbook ra quyết định rollback/roll-forward

1. **Phát hiện:** alert hoặc người trực phát hiện tín hiệu bất thường; tạo incident/release record.
2. **Xác thực:** kiểm tra metric freshness, sample, cohort, version và phạm vi ảnh hưởng.
3. **Contain:** pause rollout, giảm candidate traffic hoặc tắt feature có thể đảo ngược.
4. **Phân loại:** xác định availability, latency, business integrity, security hay data migration.
5. **Escalate:** gọi service owner/IC và owner dữ liệu/security/business theo loại rủi ro.
6. **Kiểm tra rollback compatibility:** binary, schema, message, data, config, session và side effect.
7. **Chọn hành động:** rollback traffic/artifact, roll-forward fix, mitigation hoặc restore theo policy.
8. **Thực thi:** một người/automation chịu trách nhiệm; tránh nhiều controller đồng thời thực hiện action trái ngược.
9. **Verify:** health, SLO, business invariant, queue, data consistency và traffic thực tế.
10. **Thông báo:** ghi quyết định, tác động và trạng thái cho các owner liên quan.
11. **Đóng incident hoặc tiếp tục:** chỉ đóng khi có bằng chứng ổn định; tạo follow-up cho root cause và prevention.

## 15. Ví dụ tình huống và người quyết định

### 15.1. Canary làm tăng p99 nhưng chưa vượt SLO

Candidate p99 tăng 25% so với stable, error rate chưa vượt hard limit và đủ sample. Release owner/on-call pause promotion, service owner kiểm tra trace và DB query. Nếu regression được xác nhận, service owner quyết định rollback theo policy; nếu chỉ do traffic mix khác, điều chỉnh cohort và tiếp tục quan sát.

### 15.2. Phát hiện giao dịch thanh toán sai

Một giao dịch có dấu hiệu ghi nhận sai trạng thái. On-call dừng candidate/feature liên quan và gọi IC; payment/data owner kiểm tra ledger và provider state. Security lead tham gia nếu có dấu hiệu truy cập trái phép. Không đợi error rate tổng thể. Nếu binary rollback không ảnh hưởng ledger, có thể rollback app; nếu dữ liệu đã commit sai, cần reconciliation/compensating transaction hoặc restore theo quyết định data owner.

### 15.3. Schema đã thay đổi, phiên bản cũ không tương thích

Migration đã drop cột cũ và candidate đang ghi cột mới. Traffic rollback về binary cũ sẽ làm request lỗi. On-call pause traffic increase và giữ hệ thống ở trạng thái ổn định nhất; service owner cùng DB owner chọn roll-forward bridge hoặc migration bù. Không chạy down migration phá hủy dữ liệu chỉ để khôi phục binary cũ.

### 15.4. Dependency chung bị outage

Stable và candidate đều timeout database. On-call giữ/pause rollout, IC điều phối xử lý dependency; rollback candidate chỉ thực hiện nếu có bằng chứng release làm tình hình xấu hơn. Dùng backpressure, circuit breaker và load shedding để bảo vệ database khi phục hồi.

### 15.5. Security incident

Phát hiện candidate log token nhạy cảm. On-call/security lead ngừng rollout và cô lập đường log/feature liên quan; security lead quyết định containment, credential rotation và evidence preservation. Rollback code có thể cần thiết nhưng không thay thế việc thu hồi token đã lộ và kiểm tra truy cập lịch sử.

## 16. Bài thực hành: xây decision matrix và diễn tập rollback

Thực hiện trong staging với release giả lập. Không thực hiện restore hoặc destructive migration trên production.

1. **Chọn service.** Mô tả SLO, dependency, schema/data và chiến lược rollout.
2. **Liệt kê trigger.** Chọn ít nhất một trigger availability, latency, business integrity, security và telemetry failure.
3. **Đặt ngưỡng.** Ghi absolute threshold, baseline-relative threshold, window, minimum sample và severity.
4. **Xác định owner.** Gán Responsible/Accountable/Consulted/Informed cho pause, rollback binary, schema rollback, roll-forward và restore.
5. **Thiết kế automation.** Chỉ định hành động auto pause/abort/rollback được phép và điều kiện compatibility bắt buộc.
6. **Mô phỏng regression Canary.** Candidate tăng error/latency; xác minh gate pause và người trực nhận được alert.
7. **Mô phỏng lỗi integrity.** Tạo event giả lập; xác minh containment không chờ cửa sổ metric dài.
8. **Mô phỏng migration không tương thích.** Chứng minh rollback binary bị chặn và runbook chuyển sang roll-forward.
9. **Mô phỏng dependency outage.** Stable/candidate cùng lỗi; xác minh đội không rollback máy móc.
10. **Mô phỏng người quyết định vắng mặt.** Thực hiện escalation/break-glass theo policy.
11. **Thực hiện hành động trong staging.** Rollback traffic/artifact hoặc roll-forward fix; ghi action ID và timestamp.
12. **Verify và báo cáo.** Kiểm tra SLO, business invariant, queue/data consistency và decision record.

Bảng kết quả:

| Tình huống | Trigger | Hành động đầu tiên | Người A | Người R | Điều kiện tiếp theo |
|---|---|---|---|---|---|
| Error rate candidate tăng | … | … | … | … | … |
| p99 vượt ngưỡng | … | … | … | … | … |
| Data integrity violation | … | … | … | … | … |
| Security event | … | … | … | … | … |
| Dependency outage | … | … | … | … | … |
| Telemetry thiếu | … | … | … | … | … |
| Schema không tương thích | … | … | … | … | … |

**Tiêu chí hoàn thành:** người học xây được trigger matrix và authority matrix; chứng minh on-call có thể pause/contain theo policy; xác định đúng người phê duyệt thao tác dữ liệu/security; chọn rollback hay roll-forward dựa trên compatibility và bằng chứng; và lưu decision record có thể audit.

## 17. Checklist trước khi phát hành

- [ ] Mỗi release có owner và người trực chịu trách nhiệm.
- [ ] Trigger rollback/pause có metric, threshold, window, sample và scope rõ.
- [ ] Có hard trigger cho data integrity và security, không phụ thuộc error rate tổng.
- [ ] Có baseline/control để phân biệt regression với sự cố chung.
- [ ] Có trạng thái Inconclusive khi telemetry thiếu hoặc sample không đủ.
- [ ] On-call có quyền pause/stop rollout theo runbook.
- [ ] Quyền auto rollback chỉ bật khi compatibility và action đã được kiểm chứng.
- [ ] Service owner, IC, DB/data owner, security lead và business owner có trách nhiệm rõ.
- [ ] Có escalation path và người dự phòng khi approver không phản hồi.
- [ ] Break-glass có identity cá nhân, scope, audit và thu hồi quyền.
- [ ] Rollback plan xét binary, schema, data, message, config, session và side effect.
- [ ] Roll-forward/compensation/restore plan có điều kiện và owner riêng.
- [ ] Có capacity stable đủ để nhận traffic khi rollback.
- [ ] Có decision record và release marker.
- [ ] Đã diễn tập pause, abort, rollback, roll-forward, restore và resume trong staging.
- [ ] Sau hành động có bước verify health, SLO, business invariant và data consistency.

**Nguyên tắc vận hành:** người phát hiện sự cố cần có quyền ngăn rollout mở rộng; quyền thực hiện rollback phải dựa trên compatibility đã xác minh; còn thao tác dữ liệu, security và trade-off nghiệp vụ phải có owner được ủy quyền. Hãy định nghĩa trigger, authority và escalation trước khi release để lúc có sự cố, đội ngũ có thể hành động nhanh và giải thích được quyết định.
