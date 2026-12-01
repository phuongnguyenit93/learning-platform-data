# Đánh giá lại quyết định khi điều kiện trước phát hành thay đổi

Quyết định phát hành thường được đưa ra dựa trên một tập hợp điều kiện tại một thời điểm: phiên bản phần mềm đã được kiểm thử, cấu hình production đã được review, dependency sẵn sàng, capacity đáp ứng dự báo, cảnh báo và runbook đã được xác minh, quyền truy cập đã được cấp đúng, các rủi ro còn lại đã được chấp nhận và người có thẩm quyền đã phê duyệt. Khi một trong các điều kiện đó thay đổi trước thời điểm triển khai hoặc trong lúc rollout, quyết định cũ có thể không còn phù hợp.

Đánh giá lại quyết định là quy trình xác định thay đổi có làm mất hiệu lực giả định, bằng chứng, điều kiện hoặc mức chấp nhận rủi ro đã dùng để phê duyệt hay không; từ đó quyết định tiếp tục, tiếp tục có điều kiện, tạm hoãn, thu hẹp phạm vi, quay lại bước kiểm chứng hoặc dừng phát hành. Việc đánh giá cần dựa trên tác động thực tế và bằng chứng mới, có người chịu trách nhiệm, thời hạn và tiêu chí rõ ràng. Không nên coi approval ban đầu là giấy phép vô thời hạn khi những điều kiện làm cơ sở cho approval đã đổi.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nội dung này kết nối quản lý rủi ro với quyết định đưa dịch vụ vào production. SERVICE_NAME xác định phạm vi học là đánh giá mức sẵn sàng vận hành trước production; SERVICE_NAME_DESCRIBE nhấn mạnh ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook, ứng phó sự cố và Operational Readiness Review (ORR) dựa trên bằng chứng. Vì vậy, mỗi quyết định phát hành phải có thể truy ngược đến điều kiện tiên quyết, bằng chứng đã review, rủi ro còn lại, người phê duyệt và trigger buộc phải xem xét lại.

## Vì sao quyết định phát hành có thể mất hiệu lực?

Một quyết định Go phản ánh trạng thái và hiểu biết tại thời điểm được đưa ra. Sau đó, hệ thống, môi trường, dữ liệu hoặc bối cảnh vận hành có thể thay đổi. Nếu thay đổi ảnh hưởng đến một giả định quan trọng, cơ sở của quyết định ban đầu không còn đầy đủ.

Ví dụ:

- Release candidate được thay bằng một build mới sau khi sửa lỗi. Test result cũ không tự động chứng minh build mới đã đạt.
- Database schema thay đổi sau khi rollback plan được phê duyệt. Khả năng quay về phiên bản trước có thể bị ảnh hưởng.
- Vendor thông báo maintenance hoặc incident ở region mà dịch vụ phụ thuộc. Dependency readiness có thể không còn đạt.
- Peak traffic forecast tăng mạnh sau một chiến dịch được xác nhận. Capacity test cũ có thể không còn đại diện.
- Alert route hoặc paging integration thay đổi, khiến đội trực không còn nhận được cảnh báo đã diễn tập.
- Primary on-call hoặc service owner thay đổi ngay trước phát hành mà chưa có handover và quyền truy cập.
- Một security finding mới được phát hiện trong artifact hoặc dependency. Risk acceptance trước đó có thể không bao phủ phát hiện này.
- Điều kiện bảo mật, certificate, key hoặc IAM policy thay đổi sau khi test.
- Một test quan trọng bị phát hiện chạy nhầm môi trường hoặc dùng dữ liệu không đại diện.
- SLO burn hoặc incident mới làm giảm error budget và thay đổi mức rủi ro của việc phát hành.

Điểm cần xem xét không chỉ là thay đổi có lớn hay nhỏ về mặt kỹ thuật. Một thay đổi nhỏ ở thành phần dùng chung có thể tác động đến nhiều service; một thay đổi lớn ở tài liệu không ảnh hưởng production có thể không cần mở lại toàn bộ quyết định. Cần xác định thay đổi có liên quan đến điều kiện đã phê duyệt, mức độ ảnh hưởng và độ tin cậy của bằng chứng.

### Quyết định gắn với điều kiện, không chỉ với thời gian

Approval nên ghi rõ phạm vi và điều kiện có hiệu lực, ví dụ:

- Áp dụng cho release ID, commit và artifact digest cụ thể.
- Áp dụng cho environment, account, region và rollout scope cụ thể.
- Dựa trên test run, dataset, workload và configuration version cụ thể.
- Chỉ có hiệu lực khi các dependency và vendor support route đã sẵn sàng.
- Yêu cầu alert, dashboard, runbook và on-call coverage giữ nguyên trạng thái đã kiểm tra.
- Có thời hạn hoặc trigger review lại.
- Chỉ cho phép mở traffic theo từng giai đoạn sau khi gate đạt.

Nếu quyết định chỉ ghi approved mà không nêu phạm vi, người vận hành khó biết một thay đổi sau đó có làm approval mất hiệu lực hay không.

## Phân biệt thay đổi, vấn đề mới và giả định không còn đúng

Không phải mọi thông tin mới đều làm thay đổi quyết định phát hành. Cần phân biệt loại sự kiện để chọn mức đánh giá phù hợp.

| Loại | Mô tả | Ví dụ | Cách xử lý ban đầu |
|---|---|---|---|
| Change | Một thành phần hoặc điều kiện đã thay đổi so với baseline | Build, config, schema, quota hoặc topology thay đổi | So sánh baseline, đánh giá impact và evidence bị ảnh hưởng |
| New finding | Phát hiện mới về rủi ro hoặc lỗi vốn đã tồn tại | Security finding, data inconsistency, alert gap | Xác định severity, scope và liệu control đã được đáp ứng không |
| Assumption invalidation | Giả định dùng trong quyết định không còn đúng | Forecast traffic, vendor coverage hoặc ownership thay đổi | Xem lại risk analysis và điều kiện approval |
| Evidence invalidation | Bằng chứng bị xác định sai, thiếu hoặc không còn đáng tin | Test chạy nhầm environment, report sai build | Thu thập lại hoặc xác minh độc lập |
| External event | Sự kiện ngoài nhóm làm thay đổi môi trường hoặc dependency | Vendor outage, cloud region advisory, regulatory notice | Đánh giá blast radius và contingency |
| Operational readiness drift | Năng lực vận hành thay đổi sau ORR | On-call thiếu coverage, paging route lỗi, runbook hết hiệu lực | Đánh giá khả năng support và điều kiện bàn giao |

Một thay đổi có thể thuộc nhiều loại. Ví dụ, một vendor thay đổi API version vừa là change vừa có thể làm invalid contract test evidence. Ghi rõ các loại liên quan giúp tránh bỏ sót impact.

## Baseline quyết định và hồ sơ điều kiện phát hành

Trước khi có thể đánh giá lại, nhóm cần biết quyết định ban đầu dựa trên những gì. Baseline là tập hợp trạng thái, điều kiện, bằng chứng và giả định đã được review tại thời điểm phê duyệt.

### Thành phần của baseline

Một release decision package nên chứa:

- Service ID, service owner và release ID.
- Source commit, build ID, artifact/image digest.
- Environment, account, region, cluster và rollout scope.
- Schema, migration, config và feature flag version.
- Dependency map và trạng thái các dependency quan trọng.
- SLI/SLO, error budget và capacity assumptions.
- Test plan, test run, dataset và workload profile.
- Security findings, access review và risk assessment.
- Alert rules, dashboard, paging route và runbook version.
- On-call rota, escalation path và vendor support entitlement.
- Backup/restore, failover, rollback và data reconciliation evidence.
- ORR findings, exceptions và residual risk acceptance.
- Approval decision, approver, timestamp, conditions và expiry/review trigger.

Baseline cần đủ chi tiết để xác định chính xác cái gì đã được kiểm tra. Không nhất thiết sao chép tất cả dữ liệu vào một file; có thể liên kết đến source of truth, miễn là reference ổn định, có quyền truy cập và chỉ đúng version.

### Điều kiện tiên quyết (preconditions)

Precondition là điều kiện phải đúng trước khi thực hiện một bước phát hành. Ví dụ:

| Nhóm | Điều kiện trước phát hành | Bằng chứng cần có |
|---|---|---|
| Release identity | Artifact được triển khai đúng build đã kiểm thử | Build ID, commit, digest, deployment manifest |
| Quality | Critical test và regression đạt | Test run, report, defect disposition |
| Data | Migration tương thích và có phương án phục hồi | Schema version, migration test, backup/restore evidence |
| Capacity | Hệ thống đáp ứng tải dự kiến và có headroom | Load test, capacity forecast, saturation dashboard |
| Dependency | Dependency quan trọng hoạt động và có fallback | Dependency check, vendor status/support route |
| Security | Finding nghiêm trọng được xử lý hoặc chấp nhận đúng thẩm quyền | Scan, review, exception/risk acceptance |
| Observability | Alert và dashboard phát hiện được lỗi quan trọng | Alert exercise, query, receiver acknowledgement |
| Operations | Có owner, rota, quyền truy cập và runbook | Service catalog, on-call schedule, access test |
| Recovery | Rollback/failover/restore có thể thực hiện | Exercise report, recovery time, validation |
| Governance | Các approval và change record còn hiệu lực | Change ticket, ORR decision, approver record |

Precondition cần được viết theo dạng có thể xác minh: ai kiểm tra, kiểm tra bằng gì, phạm vi nào, kết quả nào được coi là pass và đến thời điểm nào. Câu “monitoring ready” quá chung; “alert cho checkout error rate được kích hoạt trong test, page đến primary trong thời gian mục tiêu và secondary escalation hoạt động” có thể kiểm chứng hơn.

### Giả định và giới hạn

Quyết định thường dựa trên giả định như traffic không vượt forecast, vendor support có coverage, dependency latency nằm trong một dải, dữ liệu migration giữ backward compatibility hoặc một workaround có thể được kích hoạt. Ghi từng giả định, nguồn và mức tin cậy. Nếu giả định thay đổi, đánh giá lại phần rủi ro liên quan.

Không biến giả định thành fact chỉ vì nó đã xuất hiện trong nhiều lần review. Nếu chưa có bằng chứng, đánh dấu rõ ASSUMED, UNVERIFIED hoặc trạng thái tương đương theo quy ước tổ chức.

## Trigger bắt buộc đánh giá lại

Trigger là sự kiện khiến nhóm phải kiểm tra xem quyết định cũ còn phù hợp hay không. Trigger nên được định nghĩa trước và liên kết với change management, release pipeline, ORR và incident process.

### Thay đổi phần mềm và artifact

- Source commit, build hoặc artifact digest thay đổi sau khi test.
- Dependency library, base image, runtime hoặc toolchain thay đổi.
- Feature flag, configuration, environment variable hoặc startup parameter thay đổi.
- API contract, event schema, database schema hoặc migration plan thay đổi.
- Release được cherry-pick, rebuild hoặc repackage theo cách có thể thay đổi binary.
- Hotfix được thêm sau khi approval ban đầu.

Thay đổi source không nhất thiết có cùng tác động với thay đổi comment hoặc tài liệu. Tuy nhiên, nếu artifact cuối khác artifact đã test, phải xác minh quy trình build và phạm vi test lại. Không dùng cùng tên version để giả định binary giống nhau; so sánh digest.

### Thay đổi hạ tầng và dependency

- Compute class, node count, autoscaling, storage, network hoặc topology thay đổi.
- Region/zone, routing, DNS, load balancer, firewall hoặc service mesh thay đổi.
- Database engine/version, parameter, replica, backup policy hoặc storage tier thay đổi.
- Broker, queue, partition, retention hoặc consumer concurrency thay đổi.
- Identity provider, KMS, secret, certificate, IAM policy hoặc access boundary thay đổi.
- External API, vendor version, support entitlement, quota hoặc maintenance window thay đổi.
- Dependency mới được thêm hoặc dependency cũ mất fallback.

Một thay đổi hạ tầng có thể ảnh hưởng performance, resilience, security và recovery cùng lúc. Hãy xem dependency graph và shared failure domain để xác định blast radius.

### Thay đổi dữ liệu và workload

- Dataset hoặc data profile dùng cho test thay đổi.
- Dữ liệu production tăng nhanh hoặc có skew mới.
- Forecast traffic, peak, burst hoặc growth thay đổi.
- Workload mix, retry behavior, background jobs hoặc batch schedule thay đổi.
- Migration, backfill, replay hoặc retention operation được thêm.
- RPO, recovery point hoặc consistency assumption thay đổi.

Nếu traffic forecast tăng, cần xem lại capacity, autoscaling, quota, downstream rate limit và alert thresholds. Nếu dữ liệu lớn hơn, cần xem query performance, storage, backup, restore và migration duration.

### Thay đổi readiness và con người

- Service owner, technical owner, on-call primary/secondary hoặc incident commander coverage thay đổi.
- Rota thiếu người, người trực chưa hoàn tất onboarding hoặc quyền production không còn.
- Paging integration, escalation policy hoặc contact route thay đổi.
- Runbook, architecture, dependency map hoặc rollback instruction bị sửa.
- Alert bị mute, receiver thay đổi hoặc dashboard không còn phản ánh SLI.
- Backup/restore, failover hoặc rollback exercise thất bại.
- Vendor support plan hết hạn hoặc contact khẩn cấp không còn hợp lệ.

Operational readiness là trạng thái vận hành tại một thời điểm. Nếu người chịu trách nhiệm, quyền hoặc công cụ thay đổi, cần xác nhận người mới có thể tiếp quản trước khi phát hành.

### Sự kiện mới và rủi ro bên ngoài

- Incident nghiêm trọng hoặc near miss xảy ra trong service/dependency.
- Security advisory, vulnerability hoặc credential compromise được công bố.
- Vendor/cloud provider thông báo outage, degradation hoặc maintenance.
- Policy, contract, compliance requirement hoặc risk appetite thay đổi.
- Một service dùng chung đang trong trạng thái incident hoặc degraded.
- Có thay đổi business priority hoặc deadline khiến rollout scope khác ban đầu.

### Trigger từ bằng chứng

- Test result bị invalidated, flaky hoặc phát hiện chạy sai environment.
- Dashboard/query sai filter hoặc metric definition thay đổi.
- Evidence link không truy cập được, hash không khớp hoặc artifact bị sửa.
- Approval hết hạn hoặc approver rút lại.
- Finding chưa được đóng đúng tiêu chí.
- Một control được đánh dấu pass nhưng bằng chứng mới cho thấy không đáp ứng.

Evidence invalidation cần được xử lý nghiêm túc. Không tiếp tục dựa vào report đã biết là sai chỉ vì report đó từng được dùng để phê duyệt.

## Đánh giá tác động của thay đổi

Sau khi nhận trigger, không nên tự động hủy toàn bộ release hoặc mặc định thay đổi không quan trọng. Hãy đánh giá có hệ thống xem thay đổi ảnh hưởng đến điều kiện nào, bằng chứng nào và mức rủi ro nào.

### Quy trình impact assessment

1. **Ghi nhận trigger:** mô tả thay đổi/sự kiện, nguồn, thời điểm và người phát hiện.
2. **Xác định baseline:** lấy release decision package và điều kiện đã phê duyệt.
3. **So sánh trạng thái:** xác định before/after bằng diff, version, telemetry hoặc owner confirmation.
4. **Tìm quan hệ phụ thuộc:** xác định component, capability, control và failure domain liên quan.
5. **Đánh giá điều kiện bị ảnh hưởng:** pass, invalidated, unknown hoặc not applicable.
6. **Đánh giá tác động nghiệp vụ:** user journey, data, SLI/SLO, RTO/RPO, customer và support impact.
7. **Đánh giá rủi ro:** likelihood, impact, exposure, detectability, reversibility và residual risk.
8. **Xác định evidence bổ sung:** test, review, exercise, vendor confirmation hoặc production observation cần thiết.
9. **Đề xuất disposition:** tiếp tục, conditional go, hold, rework, reduce scope hoặc cancel.
10. **Giao owner và deadline:** mỗi gap/action phải có người chịu trách nhiệm và tiêu chí hoàn thành.
11. **Xin quyết định đúng thẩm quyền:** approver xem evidence, risk và phương án.
12. **Cập nhật release plan:** ghi điều kiện mới, rollout gate, monitoring và rollback trigger.

### Ma trận thay đổi và bằng chứng bị ảnh hưởng

| Thay đổi | Điều kiện cần xem lại | Evidence thường cần thu thập lại |
|---|---|---|
| Build/digest mới | Quality, security, compatibility | Build provenance, affected tests, scan |
| Config/IAM change | Access, security, runtime behavior | Config diff, policy test, access review |
| Schema migration | Data compatibility, rollback, consistency | Migration test, restore/rollback exercise |
| Capacity/topology change | Performance, resilience, cost | Load/failover test, capacity model |
| Vendor/API change | Dependency readiness, support, contract | Contract test, sandbox validation, vendor notice |
| Traffic forecast tăng | Capacity, quota, alert threshold | Updated load profile, quota confirmation |
| Alert route đổi | Detection, escalation, on-call | Paging exercise, acknowledgement evidence |
| On-call owner đổi | Ownership, access, handover | Rota, access test, handover confirmation |
| Security finding mới | Security risk, exploitability, exposure | Triage, mitigation, retest, risk approval |
| Test evidence invalid | Confidence in release criteria | Re-run with correct build/environment/data |

Bảng là hướng dẫn chọn phạm vi, không phải danh sách bắt buộc cho mọi thay đổi. Một thay đổi có thể ảnh hưởng nhiều hàng; một số evidence có thể vẫn hợp lệ nếu chứng minh được không phụ thuộc vào phần thay đổi.

### Phân tích blast radius

Blast radius là phạm vi service, component, tenant, region, data flow và người dùng có thể bị ảnh hưởng. Xác định cả tác động trực tiếp và bắc cầu qua dependency dùng chung.

Câu hỏi cần trả lời:

- Component nào thay đổi và ai sở hữu?
- Những service/capability nào phụ thuộc vào nó?
- Thay đổi có ảnh hưởng shared infrastructure hoặc control plane không?
- Có tenant, region hoặc cohort nào có hành vi khác?
- Data flow, replication hoặc event contract nào bị ảnh hưởng?
- Có vendor hoặc team bên ngoài cần phối hợp?
- Failure có thể lan rộng qua retry, queue, cache hoặc autoscaling không?
- Có thể giới hạn rollout theo region, tenant hoặc percentage không?

Nếu blast radius chưa rõ, coi đó là uncertainty cần xử lý. Không đánh giá impact thấp chỉ vì chưa có telemetry chứng minh ảnh hưởng.

## Đánh giá lại rủi ro và điều kiện chấp nhận

Risk assessment cần phản ánh thay đổi mới và bối cảnh tại thời điểm quyết định. Có thể dùng ma trận định tính hoặc scoring của tổ chức, nhưng phải giữ cách đánh giá nhất quán và không tạo độ chính xác giả.

### Các chiều đánh giá rủi ro

- **Likelihood:** khả năng sự kiện hoặc failure xảy ra trong phạm vi rollout.
- **Impact:** ảnh hưởng đến availability, latency, data integrity, security, customer và business.
- **Exposure:** lượng traffic, tenant, region hoặc thời gian chịu rủi ro.
- **Detectability:** khả năng alert/monitoring phát hiện trước khi tác động lan rộng.
- **Recoverability:** khả năng rollback, failover, restore hoặc chuyển degraded mode.
- **Reversibility:** thay đổi có thể đảo ngược an toàn hay có side effect không thể thu hồi.
- **Dependency uncertainty:** mức độ chưa rõ về vendor, platform hoặc component ngoài quyền kiểm soát.
- **Evidence confidence:** chất lượng, freshness, scope và integrity của bằng chứng.
- **Operational capacity:** khả năng đội trực nhận page, điều tra và thực hiện recovery.

Không chỉ nhân likelihood với impact rồi bỏ qua các yếu tố khác. Một failure có xác suất thấp nhưng không thể phục hồi hoặc gây mất dữ liệu có thể cần điều kiện nghiêm ngặt. Một risk có impact cao nhưng được giới hạn bằng canary, strong detection và rollback đã kiểm chứng có thể được xử lý theo một disposition có điều kiện nếu policy cho phép.

### Residual risk và risk owner

Residual risk là rủi ro còn lại sau mitigation. Mỗi residual risk cần:

- Mô tả và phạm vi.
- Impact và likelihood theo phương pháp đã chọn.
- Mitigation hiện có và bằng chứng hiệu lực.
- Điều chưa được giải quyết.
- Risk owner chịu trách nhiệm theo dõi.
- Người có thẩm quyền chấp nhận.
- Thời hạn, review trigger và điều kiện thu hồi acceptance.
- Contingency nếu risk xảy ra.

Risk acceptance không chuyển trách nhiệm vận hành sang người phê duyệt và không thay thế việc thực hiện control bắt buộc. Một exception cần scope hẹp, expiry rõ và action để giảm rủi ro. Không dùng risk acceptance chung chung để bỏ qua một finding chưa được hiểu.

### Không dùng điểm số như quyết định tự động

Scoring có thể hỗ trợ ưu tiên nhưng không tự quyết định Go/No-Go. Một finding liên quan đến data loss, unauthorized access hoặc không thể rollback có thể cần dừng dù tổng điểm thấp. Người quyết định cần đọc bản chất risk, bằng chứng và giới hạn của scoring.

## Chọn disposition sau khi đánh giá

Sau impact/risk assessment, nhóm cần ghi một kết quả rõ ràng. Tên trạng thái có thể khác theo quy trình tổ chức; các lựa chọn sau là mô hình tham khảo.

| Disposition | Khi sử dụng | Điều kiện tiếp theo |
|---|---|---|
| GO | Các precondition vẫn đạt; thay đổi không ảnh hưởng điều kiện trọng yếu hoặc đã được kiểm chứng | Thực hiện rollout theo kế hoạch và guardrail |
| CONDITIONAL GO | Rủi ro còn lại được giới hạn và chấp nhận đúng thẩm quyền | Nêu điều kiện, scope, expiry, owner, monitoring và stop trigger |
| HOLD / DEFER | Chưa đủ evidence hoặc điều kiện chưa đạt | Chờ bổ sung evidence, khắc phục hoặc vendor confirmation |
| REWORK / REVALIDATE | Thay đổi làm một phần test/control mất hiệu lực | Sửa, chạy lại test/review bị ảnh hưởng và đánh giá lại |
| REDUCE SCOPE | Chỉ một phần capability/region/tenant đủ điều kiện | Giới hạn rollout, feature hoặc traffic theo phạm vi đã duyệt |
| NO-GO / CANCEL | Risk không chấp nhận được, precondition bắt buộc thất bại hoặc không có phương án an toàn | Dừng release, xử lý gap và tạo quyết định mới |
| ROLLBACK / ABORT ROLLOUT | Rollout đã bắt đầu và guardrail hoặc điều kiện an toàn bị vi phạm | Thực hiện rollback/mitigation theo runbook và xác minh phục hồi |

### GO

GO chỉ hợp lệ trong scope đã xác định. Nếu thay đổi được chứng minh không ảnh hưởng các control đã kiểm tra, ghi rationale và evidence. Không cần chạy lại toàn bộ suite cho một thay đổi tài liệu không ảnh hưởng runtime, nhưng cần chứng minh tính không ảnh hưởng.

### CONDITIONAL GO

Conditional Go phải cụ thể. Điều kiện không được là câu chung như “theo dõi thêm”. Ghi:

- Scope được phép triển khai.
- Traffic/tenant/region tối đa ban đầu.
- Guardrail và alert cần theo dõi.
- Người chịu trách nhiệm quan sát.
- Thời hạn hoặc checkpoint.
- Điều kiện dừng/rollback.
- Action còn mở, owner và deadline.
- Người chấp nhận residual risk.
- Điều kiện khiến conditional approval hết hiệu lực.

Không dùng Conditional Go để né một precondition bắt buộc theo policy hoặc để chấp nhận rủi ro ngoài thẩm quyền.

### HOLD / REWORK

Hold phù hợp khi thông tin chưa đủ hoặc một điều kiện cần được xác minh. Rework phù hợp khi có thay đổi kỹ thuật cần sửa và test lại. Nêu rõ điều gì phải hoàn thành để chuyển trạng thái; tránh trạng thái hold không có owner hoặc deadline.

### NO-GO

No-Go cần ghi lý do, bằng chứng và điều kiện mở lại đánh giá. Ví dụ: artifact không đúng build đã test; migration không có phương án recovery; security finding nghiêm trọng chưa được xử lý; on-call không thể truy cập production; dependency cốt lõi đang unavailable và không có fallback. Quyết định dừng cần được truyền đến release owner và các nhóm liên quan theo quy trình nội bộ.

### Rollback sau khi rollout bắt đầu

Nếu trigger xuất hiện sau khi traffic đã được mở, quyết định không còn chỉ là Go/No-Go trước phát hành. IC và release owner cần đánh giá guardrail, impact, rollback safety, data compatibility và recovery path. Rollback có thể không an toàn nếu migration đã thay đổi dữ liệu hoặc side effect đã xảy ra; khi đó cần forward fix hoặc degraded mode theo runbook. Quyết định phải được ghi cùng người có thẩm quyền và evidence.

## Thẩm quyền và trách nhiệm khi quyết định thay đổi

Đánh giá lại cần người chịu trách nhiệm rõ ràng. Không nên để người phát hiện thay đổi tự quyết định mọi thứ, nhưng cũng không tạo quy trình phê duyệt khiến incident hoặc release risk không được xử lý kịp thời.

| Vai trò | Trách nhiệm |
|---|---|
| Release owner | Giữ release scope, baseline và điều phối đánh giá lại |
| Service owner | Chịu trách nhiệm readiness tổng thể và chấp nhận rủi ro trong thẩm quyền |
| Technical lead | Phân tích impact kỹ thuật, dependency, compatibility và mitigation |
| SRE/Operations | Đánh giá SLI/SLO, capacity, alert, runbook, on-call và recovery |
| Security/Privacy | Đánh giá security/privacy finding, access và data handling |
| Data owner | Đánh giá schema, consistency, RPO, migration và data loss risk |
| Product/business owner | Đánh giá business impact, priority và degraded capability |
| Vendor/account owner | Xác minh entitlement, vendor incident, support path và external commitment |
| Change/release approver | Phê duyệt disposition theo policy và scope |
| Incident Commander | Điều phối nếu có incident hoặc rollout impact đang diễn ra |
| Risk owner | Theo dõi residual risk và điều kiện acceptance |

Một người có thể giữ nhiều vai trò ở release nhỏ, nhưng quyền quyết định và trách nhiệm cần được ghi rõ. Nếu người phê duyệt ban đầu không còn vai trò hoặc không sẵn sàng, cần dùng người thay thế theo approval matrix; không mặc định approval của người cũ chuyển sang người mới.

### Quyền dừng phát hành

Quy trình cần xác định ai có thể kích hoạt hold hoặc stop khi phát hiện nguy cơ nghiêm trọng. Có thể cho phép on-call, security responder hoặc release operator dừng rollout theo guardrail đã phê duyệt, sau đó báo người có thẩm quyền. Không yêu cầu chờ cuộc họp nếu có dấu hiệu data loss, security breach hoặc impact vượt ngưỡng.

### Xử lý bất đồng

Nếu technical lead đánh giá rủi ro cao nhưng business muốn giữ deadline, cần ghi các phương án, evidence, trade-off và người có thẩm quyền quyết định. Không xóa bất đồng khỏi decision record. Nếu policy quy định veto hoặc mandatory control, phải tuân theo policy và ghi escalation route.

## Evidence cần thu thập khi đánh giá lại

Evidence mới cần tập trung vào phần bị ảnh hưởng. Không cần thu thập lại mọi thứ nếu chứng minh được một số control không bị tác động, nhưng kết luận này phải có cơ sở.

### Các nhóm evidence

- Change record và before/after diff.
- Release/build provenance và artifact digest.
- Config/schema/feature flag snapshot.
- Test result được chạy lại cho scope ảnh hưởng.
- Dependency health, vendor advisory hoặc support case.
- Updated capacity forecast, load test hoặc quota confirmation.
- SLI/SLO/error budget và dashboard snapshot.
- Alert/paging test và on-call coverage.
- Runbook/rollback/recovery exercise.
- Security scan, threat review, access audit hoặc exception.
- Data integrity, migration, backup/restore và reconciliation result.
- Updated risk register, owner, mitigation và approval.
- ORR finding, decision log và communication record.

### Tiêu chí chất lượng evidence

Mỗi evidence item cần có:
- ID hoặc reference ổn định.
- Source system và phương pháp thu thập.
- Captured time, event time và timezone khi liên quan.
- Service, component, environment, region và release scope.
- Version của build, config, schema, test suite hoặc policy.
- Người/hệ thống tạo, người thu thập và reviewer.
- Hash/signature hoặc audit reference nếu cần.
- Classification, access và retention.
- Giới hạn, deviation và trạng thái freshness.

Nếu evidence không đủ scope hoặc đã stale, ghi rõ và thu thập lại. Không dùng ảnh chụp dashboard cũ để khẳng định tình trạng hiện tại sau khi config thay đổi.

## Phạm vi retest theo loại thay đổi

Retest cần theo impact assessment. Mục tiêu là xác minh các điều kiện bị ảnh hưởng và các tương tác quan trọng, không chạy lại tất cả test một cách máy móc.

| Thay đổi | Retest/review tối thiểu cần cân nhắc |
|---|---|
| Build mới không thay đổi contract | Build provenance, regression/affected tests, security scan theo policy |
| Dependency library/runtime | Compatibility, functional, performance/security tùy component |
| Config timeout/retry/pool | Integration, resilience, load và alert behavior |
| Database schema/migration | Migration, backward/forward compatibility, rollback/restore, data integrity |
| Network/DNS/TLS | Connectivity, certificate, failover, latency và monitoring |
| IAM/secret/KMS | Authentication, authorization, rotation, audit và break-glass |
| Autoscaling/node/storage | Capacity, scale behavior, saturation, failover và cost guardrail |
| Vendor API/version/quota | Contract, sandbox, error handling, quota, support path |
| Alert/paging change | Trigger test, routing, acknowledgement và escalation |
| On-call/runbook change | Access test, tabletop, handover và recovery exercise |
| Traffic forecast/workload mix | Load/capacity test, quota, downstream limits và alert thresholds |
| Security finding | Triage, mitigation, retest và residual risk approval |

Retest report cần ghi vì sao chọn scope đó và tại sao các test khác không cần chạy lại. Nếu dependency graph hoặc data flow cho thấy tác động bắc cầu, mở rộng test tương ứng.

## Quản lý thời hạn và hết hiệu lực của approval

Một approval có thể bị giới hạn bởi thời gian, release scope hoặc điều kiện. Thời hạn nên dựa trên volatility và risk, không áp dụng một con số chung cho mọi service.

### Expiry và review trigger

Approval có thể hết hiệu lực khi:
- Đến thời điểm expiry ghi trong decision.
- Release/build/config/schema thay đổi ngoài phạm vi đã duyệt.
- Precondition bị vi phạm.
- Evidence nền tảng bị invalidated hoặc stale.
- Risk owner rút lại acceptance.
- Vendor/support/dependency thay đổi đáng kể.
- Incident hoặc security advisory mới làm thay đổi risk.
- Rollout scope vượt giới hạn đã phê duyệt.

### Approval có điều kiện

Conditional approval nên có:
- Decision ID và version.
- Exact release/artifact/environment scope.
- Conditions to proceed.
- Conditions to stop or revoke.
- Residual risk, owner và approver.
- Expiry/review time.
- Monitoring/guardrail và escalation route.
- Evidence required to close each condition.

Không kéo dài approval bằng cách sửa ngày expiry mà không review lại risk và evidence. Nếu điều kiện chưa hoàn tất, cần quyết định gia hạn theo thẩm quyền hoặc chuyển về Hold.

## Kiểm soát rollout theo giai đoạn

Khi có uncertainty nhưng policy cho phép rollout có kiểm soát, có thể dùng canary, ring hoặc progressive delivery để giới hạn exposure. Đây không phải cách thay thế một precondition bắt buộc; chỉ áp dụng khi có guardrail, monitoring, rollback/abort và người theo dõi.

### Rollout gate

Mỗi giai đoạn cần xác định:
- Scope/percentage/tenant/region.
- Thời gian quan sát tối thiểu hoặc số lượng transaction.
- SLI/SLO và business KPI.
- Error rate, latency, saturation, queue age và dependency health.
- Alert threshold và người nhận page.
- Điều kiện mở rộng, giữ nguyên hoặc dừng.
- Rollback/forward recovery path.
- Người có thẩm quyền chuyển giai đoạn.

### Ví dụ guardrail

- Checkout success không giảm dưới ngưỡng được phê duyệt.
- p95/p99 latency không vượt SLO guardrail.
- Error budget burn không vượt ngưỡng release policy.
- Database connection, CPU, memory và storage còn headroom.
- Queue age và consumer lag không tăng mất kiểm soát.
- Không xuất hiện duplicate payment/order hoặc data integrity mismatch.
- Alert phát hiện và page đến đúng người.
- Không có security finding mới vượt ngưỡng chấp nhận.

Các ngưỡng cần lấy từ SLO/capacity plan đã được phê duyệt. Không sao chép các con số ví dụ thành ngưỡng mặc định.

### Điều kiện dừng ngay

Dừng rollout hoặc kích hoạt incident process khi:
- Có dấu hiệu mất hoặc sai lệch dữ liệu.
- Security control bị bypass hoặc credential bị lộ.
- Critical user journey bị gián đoạn vượt guardrail.
- Error rate/latency vượt ngưỡng trong thời gian xác định.
- Dependency outage gây cascade failure.
- Alert/paging không hoạt động khiến nhóm không thể phát hiện impact.
- Rollback không an toàn hoặc không thể xác minh trạng thái.
- Traffic thực tế vượt phạm vi đã được phê duyệt.

Sau khi dừng, ghi trạng thái thực tế, traffic đã phục vụ, transaction pending, side effect, action và decision. Không giả định rollback đã hoàn tất chỉ vì deployment tool báo success.

## Ví dụ thực tế: traffic forecast thay đổi trước ngày phát hành

Một service xử lý đơn hàng đã hoàn thành ORR và được phê duyệt rollout 10% traffic, sau đó tăng dần lên 100%. Capacity test được thực hiện theo peak forecast của tháng trước. Hai ngày trước release, marketing xác nhận chiến dịch lớn hơn dự kiến và forecast peak tăng đáng kể. Vendor database cũng thông báo quota hiện tại sẽ không tăng kịp trước ngày chiến dịch.

### Nhận diện trigger

Release owner ghi nhận forecast mới và vendor notice thành hai trigger. Baseline ban đầu gồm peak profile cũ, quota cũ, load test report, SLO target và rollout plan. Nhóm xác định điều kiện capacity và dependency quota đã thay đổi.

### Phân tích impact

SRE so sánh forecast mới với throughput/latency và saturation trong load test. DBA kiểm tra connection limit, storage IOPS và quota. Application team đánh giá retry, pool size và queue behavior. Product owner xác định capability có thể giới hạn trong giai đoạn đầu. Vendor owner mở case để xác nhận khả năng tăng quota và thời gian hiệu lực.

Nhóm nhận thấy load test cũ không chứng minh được peak mới; quota vendor là constraint trên critical path. Alert threshold cũng cần xem lại vì tải nền cao hơn có thể tạo noise hoặc bỏ lỡ saturation.

### Disposition

Release approver chuyển quyết định từ GO sang HOLD cho rollout 100%. Nhóm xem xét REDUCE SCOPE: chỉ mở một cohort nhỏ ngoài thời gian chiến dịch, giữ giới hạn traffic và tắt một số chức năng phụ trợ nếu business owner chấp thuận. Điều kiện để xem xét lại gồm load test theo workload mới, quota confirmation, alert validation và capacity headroom.

### Evidence và quyết định mới

Test run mới được liên kết với workload profile mới, environment manifest và release digest. Vendor case reference, quota confirmation và capacity model được thêm vào package. ORR review lại các finding liên quan và approver ghi quyết định mới với scope, expiry, monitoring và stop conditions.

Ví dụ này cho thấy quyết định cũ không sai tại thời điểm đưa ra; điều kiện nền đã thay đổi nên cần đánh giá lại. Giữ nguyên approval ban đầu mà không cập nhật sẽ tạo cảm giác an toàn không có cơ sở.

## Ví dụ thực tế: artifact thay đổi sau approval

Một release được kiểm thử và phê duyệt với image digest A. Sau đó nhóm build lại để cập nhật một thư viện logging, nhưng vẫn giữ release tag cũ. Build mới tạo digest B và được đưa vào pipeline phát hành.

Release owner phát hiện digest khác baseline. Nhóm không được dùng report của digest A để chứng minh digest B đã qua test. Technical lead đánh giá dependency và phạm vi thay đổi, kiểm tra SBOM, scan và regression test bị ảnh hưởng. Nếu build pipeline xác minh được source và thay đổi chỉ nằm ở logging library, có thể chọn retest theo impact; nhưng quyết định phải dựa trên evidence của digest B. Nếu không thể chứng minh artifact identity hoặc dependency provenance, chuyển về HOLD cho đến khi build được xác minh.

Decision record cần liên kết cả digest A (đã phê duyệt trước đó) và digest B (candidate mới), nêu rõ vì sao approval cũ không còn áp dụng và test nào được chạy lại. Không sửa report cũ để thay digest.

## Ví dụ thực tế: on-call và paging route thay đổi

Một ngày trước phát hành, nhóm vận hành thay paging provider và cập nhật escalation policy. ORR trước đó đã kiểm thử alert route đến primary và secondary qua provider cũ. Thay đổi mới có thể làm mất khả năng nhận page.

Release owner mở lại điều kiện operational readiness. Operations team chạy test alert trên environment phù hợp, xác minh route, acknowledgement, escalation timeout, quiet hours và fallback contact. Người trực xác nhận quyền truy cập dashboard/runbook. Nếu test không page được hoặc không có fallback, phát hành bị Hold cho đến khi khôi phục route hoặc có phương án bù trừ được chấp nhận theo policy. Không coi việc alert rule vẫn tồn tại là bằng chứng paging hoạt động.

## Mẫu change impact và reassessment record

Có thể dùng một record thống nhất để ghi nhận trigger và kết quả đánh giá. Đây là schema minh họa, tổ chức có thể ánh xạ vào change/release/ORR platform.

    reassessment:
      id: RAR-2026-0017
      service: orders-api
      release_id: REL-2026.12.4
      original_decision_id: DEC-ORR-2026-008
      opened_at: 2026-12-01T08:30:00Z
      opened_by: release-owner
      trigger:
        type: traffic-forecast-change
        source_reference: business-forecast-reference
        observed_at: 2026-12-01T08:15:00Z
        summary: peak demand forecast increased
      baseline:
        artifact_digest: sha256:approved-digest-reference
        workload_profile: peak-profile-v2
        environment_manifest: env-manifest-v5
        capacity_evidence: load-test-run-184
        dependency_quota: vendor-quota-reference
      impact:
        affected_conditions:
          - capacity-headroom
          - database-quota
          - alert-thresholds
        unaffected_conditions:
          - source-ownership
          - access-review
        blast_radius: checkout-and-order-processing
        uncertainty: vendor-quota-confirmation-pending
      risk:
        likelihood: reassessed
        impact: high
        residual_risk: pending
        risk_owner: service-owner
      required_evidence:
        - updated-load-test
        - vendor-quota-confirmation
        - alert-threshold-validation
      disposition:
        status: HOLD
        scope: no-production-rollout
        conditions: []
        expiry: null
        approver: release-approver
      actions:
        - id: ACT-001
          owner: performance-test-owner
          due_at: 2026-12-02T12:00:00Z
          status: open
          completion_criteria: updated workload test meets approved capacity criteria

Các giá trị trong ví dụ chỉ minh họa. Không nhập release ID, digest, thời gian, risk rating hoặc approver giả vào hệ thống thật. Các trạng thái và field cần theo schema/policy của tổ chức; nếu một giá trị chưa biết, ghi unknown hoặc pending thay vì suy đoán.

## Mẫu decision record sau đánh giá lại

Decision record cần lưu kết luận và lý do để người trực hiểu được trạng thái hiện tại mà không phải tái dựng toàn bộ cuộc họp.

    decision:
      id: DEC-2026-019
      reassessment_id: RAR-2026-0017
      service: orders-api
      release: REL-2026.12.4
      decided_at: 2026-12-02T14:00:00Z
      disposition: CONDITIONAL_GO
      scope:
        regions:
          - region-a
        traffic_limit: approved-cohort
        features:
          - core-order-read
          - limited-checkout
      rationale:
        - updated-load-test evidence reviewed
        - vendor quota confirmed for approved scope
        - alert and paging exercise passed
      residual_risks:
        - full campaign peak not yet exercised
      conditions:
        - owner: release-owner
          action: maintain traffic cap
          due_at: 2026-12-03T00:00:00Z
        - owner: sre-oncall
          action: monitor database saturation and checkout SLO
          review_at: 2026-12-02T18:00:00Z
      stop_conditions:
        - checkout success below approved guardrail
        - database saturation above approved limit
        - paging route unavailable
      approved_by:
        - service-owner
        - release-approver
      evidence:
        - updated-load-test-run
        - vendor-case-confirmation
        - paging-exercise-record
      expires_at: 2026-12-03T00:00:00Z

Conditional Go trong ví dụ chỉ cho phép scope giới hạn. Khi expiry đến, nếu chưa có quyết định mới thì không tự động mở rộng traffic. Điều kiện phải được theo dõi và đóng bằng evidence.

## Giao tiếp và bàn giao khi quyết định thay đổi

Khi disposition thay đổi, tất cả nhóm liên quan cần nhận được một trạng thái duy nhất và có thể truy xuất. Tránh để release calendar, chat, ticket và pipeline hiển thị các quyết định khác nhau.

Thông tin cần truyền:
- Release ID, service và scope bị ảnh hưởng.
- Decision ID cũ và decision ID mới.
- Trigger, thời điểm phát hiện và nguồn.
- Disposition hiện tại và rationale.
- Điều kiện được phép tiếp tục hoặc phải dừng.
- Owner/action/deadline và checkpoint.
- Rollout status thực tế, traffic đã mở và rollback status nếu có.
- Evidence link và risk owner.
- Người có thẩm quyền đã phê duyệt.

Pipeline hoặc deployment tool nên nhận trạng thái hold/no-go khi có thể tích hợp, nhưng phải xác định source of truth và cách xử lý khi integration lỗi. Không để trạng thái pipeline màu xanh ghi đè quyết định governance mới hơn.

### Handover xuyên ca

Nếu reassessment kéo dài qua ca trực, handover phải nêu:
- Trigger và impact assessment hiện tại.
- Decision cũ còn hiệu lực phần nào.
- Disposition mới và scope được phép.
- Action còn mở, owner và deadline.
- Evidence cần chờ hoặc cần thu thập.
- Vendor case, dependency status và next update.
- Guardrail, stop condition và rollback path.
- Người có quyền đưa ra quyết định tiếp theo.

Người nhận phải xác nhận đã hiểu trạng thái và nhận trách nhiệm. Không chỉ gửi một đoạn chat hoặc để thông tin trong lịch phát hành.

## Đóng reassessment và cập nhật hồ sơ

Reassessment kết thúc khi có một disposition rõ, các điều kiện được ghi nhận và trạng thái release đã đồng bộ. Việc đóng reassessment không nhất thiết có nghĩa release đã triển khai; một quyết định Hold hoặc No-Go cũng có thể được đóng khi đã chuyển action sang backlog/change record và chỉ rõ điều kiện mở lại.

Trước khi đóng:
- Xác minh trigger và scope đã được ghi.
- Xác định điều kiện nào giữ nguyên, điều kiện nào invalidated.
- Liên kết evidence mới và evidence cũ.
- Ghi retest scope và kết quả.
- Ghi residual risk, owner và acceptance.
- Ghi decision, approver, timestamp, scope và expiry.
- Cập nhật release/change/ORR record.
- Đồng bộ pipeline/calendar/communication source.
- Chuyển action chưa hoàn thành cho owner và deadline.
- Ghi điều kiện mở lại reassessment nếu có trigger mới.

Không xóa decision ban đầu. Giữ chuỗi quyết định để người xem biết bối cảnh đã thay đổi ra sao.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh tổ chức có khả năng nhận diện và đánh giá lại quyết định khi precondition thay đổi. Người đánh giá nên kiểm tra:

1. Release decision có baseline, scope, artifact identity và evidence references không?
2. Preconditions có thể kiểm chứng, có owner và pass criteria không?
3. Assumptions, constraints và residual risks có được ghi rõ không?
4. Trigger reassessment bao phủ build, config, schema, infrastructure, dependency, data, traffic, security và operational readiness không?
5. Change management hoặc release pipeline có phát hiện thay đổi sau approval không?
6. Có quy trình impact assessment và blast-radius analysis không?
7. Có cách xác định evidence nào còn hợp lệ và evidence nào phải thu thập lại không?
8. Retest scope có dựa trên dependency và risk không?
9. Disposition GO, CONDITIONAL GO, HOLD, REWORK, REDUCE SCOPE, NO-GO và ROLLBACK có định nghĩa không?
10. Conditional approval có scope, expiry, owner, monitoring và stop conditions không?
11. Decision authority, veto/stop authority và escalation path có rõ không?
12. Risk acceptance có residual risk owner và thời hạn không?
13. Rollout gate có SLI/SLO, capacity, data integrity, alert và recovery guardrail không?
14. Decision record mới được liên kết với baseline và evidence package không?
15. Handover và communication có đồng bộ trạng thái giữa release, operations và stakeholders không?
16. Đã diễn tập một kịch bản thay đổi trước phát hành và một kịch bản trong rollout chưa?

Bằng chứng có thể gồm release decision package, precondition checklist, change record, before/after diff, impact assessment, retest report, updated capacity/vendor evidence, decision log, conditional approval, stop/rollback exercise, handover record và ORR minutes. Bằng chứng phải chỉ rõ release, environment, thời điểm và người có thẩm quyền.

Nếu không có baseline, nhóm không thể xác định điều kiện nào đã thay đổi. Nếu không có trigger, một thay đổi có thể bị bỏ qua. Nếu không có người chịu trách nhiệm, reassessment dễ dừng ở trao đổi mà không dẫn đến quyết định. Những khoảng trống này cần được xử lý trước khi coi quy trình release governance là sẵn sàng.

## Checklist đánh giá lại quyết định phát hành

- [ ] Release decision có ID, approver, timestamp, scope và điều kiện hiệu lực.
- [ ] Baseline gắn đúng service, release, commit, build và artifact digest.
- [ ] Preconditions có owner, pass criteria và evidence reference.
- [ ] Assumptions, constraints và residual risks được ghi rõ.
- [ ] Trigger bao phủ software, configuration, infrastructure, dependency, data, traffic, security và operations.
- [ ] Có source of truth để phát hiện thay đổi sau approval.
- [ ] Trigger được ghi với nguồn, thời điểm và người phát hiện.
- [ ] Impact assessment so sánh before/after với baseline.
- [ ] Blast radius bao gồm dependency trực tiếp, bắc cầu và shared failure domain.
- [ ] Ảnh hưởng đến business capability, SLI/SLO, RTO/RPO và capacity được xem xét.
- [ ] Evidence invalid/stale/scope mismatch được nhận diện và thu thập lại.
- [ ] Retest scope có rationale và bao phủ tương tác liên quan.
- [ ] Risk assessment xem likelihood, impact, exposure, detectability, reversibility và recoverability.
- [ ] Residual risk có owner, approver, expiry và review trigger.
- [ ] Disposition có trạng thái, rationale và scope rõ.
- [ ] Conditional Go có guardrail, stop condition, owner, deadline và expiry.
- [ ] No-Go/Hold có điều kiện mở lại và action owner.
- [ ] Rollback/abort path đã được kiểm tra trong scope hiện tại.
- [ ] Decision authority và quyền dừng rollout được xác định.
- [ ] Decision mới liên kết decision cũ, evidence mới và evidence đã invalidated.
- [ ] Release pipeline, calendar, operations và stakeholder communication được đồng bộ.
- [ ] Handover xuyên ca có xác nhận ownership và checkpoint.
- [ ] Đã diễn tập trigger trước phát hành và trigger trong rollout.
- [ ] Finding từ diễn tập có owner, deadline, retest và closure evidence.

Mục không áp dụng cần ghi lý do. Mục đạt phải có record, test hoặc evidence có thể truy xuất. Không đánh dấu đạt chỉ vì đã có một cuộc họp review; cần chứng minh thay đổi được phát hiện, impact được phân tích, người có thẩm quyền đưa ra disposition và các hệ thống liên quan phản ánh quyết định đó.

## Những sai lầm thường gặp

- **Coi approval là vĩnh viễn:** điều kiện nền đã thay đổi nhưng vẫn triển khai. Gắn approval với scope, version, expiry và trigger.
- **Không lưu baseline:** không biết build, config hoặc test nào được phê duyệt. Tạo release decision package.
- **Trigger chỉ bao gồm code change:** bỏ sót quota, vendor, on-call, alert, traffic và security. Dùng trigger matrix rộng theo readiness.
- **Đánh giá thay đổi theo kích thước diff:** thay đổi nhỏ có thể ảnh hưởng shared dependency. Phân tích dependency và blast radius.
- **Hủy toàn bộ release khi có bất kỳ thay đổi nào:** tạo rework không cần thiết. Xác định evidence/control thực sự bị ảnh hưởng.
- **Giữ nguyên test report cho build mới:** mất liên kết giữa artifact và kết quả. So sánh digest và chạy retest phù hợp.
- **Chỉ xem likelihood và impact:** bỏ qua recoverability, detectability và reversibility. Đánh giá nhiều chiều.
- **Dùng Conditional Go không có điều kiện cụ thể:** không ai biết khi nào phải dừng. Ghi scope, guardrail, expiry và owner.
- **Chấp nhận risk không đúng thẩm quyền:** người không có quyền quyết định nhận rủi ro thay tổ chức. Dùng approval matrix.
- **Không có quyền dừng rollout:** team biết rủi ro nhưng vẫn tiếp tục vì quy trình phê duyệt chậm. Định nghĩa stop authority.
- **Không cập nhật pipeline và lịch phát hành:** hệ thống vẫn hiển thị Go sau khi decision đã chuyển Hold. Đồng bộ source of truth.
- **Nhầm response target vendor với resolution commitment:** đánh giá sai khả năng phục hồi. Đọc đúng entitlement và contract.
- **Bỏ qua thay đổi on-call:** alert có thể không đến người trực sau khi đổi rota/provider. Kiểm thử paging và handover.
- **Không kiểm tra data compatibility khi rollback:** binary có thể quay lại nhưng schema/data không tương thích. Đánh giá forward/backward compatibility.
- **Không ghi bất đồng và giả định:** mất dấu lý do quyết định. Lưu evidence, trade-off và approver.
- **Đóng reassessment nhưng bỏ action:** gap vẫn tồn tại mà không có owner. Chuyển action và xác định điều kiện mở lại.
- **Xóa hoặc ghi đè quyết định cũ:** không thể tái dựng lịch sử. Giữ decision chain và liên kết phiên bản.
- **Coi cuộc họp ORR là bằng chứng:** không có record, test hoặc owner để xác minh. Lưu artifact và decision log.

Đánh giá lại quyết định khi điều kiện trước phát hành thay đổi giúp tổ chức giữ cho quyết định Go/No-Go luôn gắn với trạng thái thực tế của dịch vụ. Khi baseline và precondition rõ, trigger được phát hiện, impact và risk được phân tích theo dependency, evidence được thu thập đúng scope, và disposition có người chịu trách nhiệm cùng điều kiện hiệu lực, nhóm có thể điều chỉnh release an toàn mà vẫn giữ được lịch sử quyết định. Đây là năng lực thiết yếu để ORR hỗ trợ triển khai và bàn giao production bằng bằng chứng có thể truy xuất và kiểm chứng.
