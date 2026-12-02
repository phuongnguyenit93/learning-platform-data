# Bàn giao hệ thống sau triển khai và xử lý việc còn dang dở

Một release có thể đã triển khai thành công nhưng nhóm thực hiện dự án vẫn còn nhiều việc cần chuyển cho đội vận hành: dashboard cần theo dõi, cảnh báo cần hiệu chỉnh, quyền truy cập cần bàn giao, tài liệu cần cập nhật, lỗi đã biết cần workaround và các action chưa hoàn tất cần người chịu trách nhiệm. Nếu chỉ thông báo “deploy thành công” rồi kết thúc dự án, đội hỗ trợ có thể tiếp nhận một hệ thống mà họ chưa đủ thông tin hoặc quyền để vận hành an toàn.

Operational handover là quá trình chuyển giao có kiểm soát từ nhóm triển khai hoặc phát triển sang nhóm chịu trách nhiệm vận hành và hỗ trợ hệ thống. Bàn giao cần làm rõ ai sở hữu dịch vụ, cách phát hiện và xử lý sự cố, trạng thái hiện tại của hệ thống, các rủi ro còn mở, những việc chưa hoàn thành và điều kiện để bên tiếp nhận xác nhận trách nhiệm.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào bàn giao hệ thống sau triển khai và xử lý việc còn dang dở. Nội dung bao gồm operational readiness, acceptance criteria, ownership/RACI, runbook, known issues, open actions, monitoring, access, support model, hypercare và xác minh sau khi chuyển giao.

## 1. Operational handover là gì?

Operational handover là việc chuyển giao thông tin, quyền hạn, quy trình và trách nhiệm cần thiết để một nhóm có thể vận hành dịch vụ sau khi release hoặc dự án kết thúc. Bên bàn giao có thể là nhóm phát triển, delivery, platform hoặc nhà cung cấp; bên tiếp nhận thường là SRE, operations, service desk hoặc một nhóm product engineering chịu trách nhiệm lâu dài.

Handover không chỉ là gửi tài liệu. Bên tiếp nhận cần chứng minh họ có thể:

- Nhận biết dịch vụ đang ở trạng thái nào.
- Xác định release, artifact và cấu hình đang chạy.
- Theo dõi SLI/SLO và các cảnh báo quan trọng.
- Phân loại và xử lý các lỗi vận hành thường gặp.
- Tìm đúng runbook, dashboard và dependency owner.
- Escalate đến đúng nhóm khi vượt phạm vi hỗ trợ.
- Thực hiện thao tác an toàn hoặc biết khi nào cần dừng và yêu cầu hỗ trợ.
- Theo dõi rủi ro, known issue và action còn mở.

### 1.1. Phân biệt deployment completion và operational acceptance

| Mốc | Ý nghĩa | Bằng chứng |
|---|---|---|
| Deployment complete | Artifact đã được triển khai theo kế hoạch | Deployment record, runtime identity |
| Technical verification complete | Health, smoke test và kiểm tra kỹ thuật đạt | Verification report, metric |
| Operational readiness | Có đủ công cụ, quy trình, owner và năng lực hỗ trợ | Readiness checklist, runbook, alert test |
| Handover accepted | Nhóm tiếp nhận xác nhận đã hiểu và nhận trách nhiệm | Acceptance record, owner và thời điểm hiệu lực |
| Hypercare complete | Giai đoạn hỗ trợ tăng cường kết thúc theo tiêu chí | Exit criteria và review |

Một hệ thống có thể đã chạy production nhưng chưa sẵn sàng để chuyển giao. Ví dụ, chỉ nhóm triển khai mới biết cách phục hồi một queue consumer, dashboard chưa có owner hoặc credential production vẫn nằm trong pipeline cá nhân.

### 1.2. Handover là một quá trình hai chiều

Bên bàn giao phải cung cấp thông tin và hỗ trợ giải đáp; bên tiếp nhận phải review, đặt câu hỏi, thử quy trình và xác nhận khoảng trống. Việc gửi một thư mục tài liệu không chứng minh người nhận có thể vận hành dịch vụ.

Handover nên có thời gian cho:

- Walkthrough kiến trúc và luồng nghiệp vụ.
- Demo dashboard, alert và runbook.
- Thực hành một số thao tác vận hành trong môi trường an toàn.
- Kiểm tra quyền truy cập.
- Review known issues và rủi ro còn mở.
- Xác nhận escalation và support coverage.

## 2. Phạm vi bàn giao

Phạm vi cần được xác định theo service boundary và trách nhiệm vận hành thực tế. Một dịch vụ có thể phụ thuộc vào database, message broker, identity provider, DNS, object storage, payment gateway hoặc API của nhà cung cấp.

### 2.1. Các nhóm nội dung cần chuyển giao

| Nhóm | Nội dung |
|---|---|
| Service context | Mục đích, owner, user journey và business criticality |
| Architecture | Thành phần, data flow, network path và dependency |
| Runtime | Environment, cluster, namespace, region và resource |
| Release | Artifact digest, version, config revision và deployment history |
| Data | Schema, migration, backup, retention và reconciliation |
| Observability | Dashboard, SLI/SLO, alert, log, trace và telemetry owner |
| Operations | Runbook, routine tasks, maintenance và incident response |
| Security | Identity, access, secrets, certificates và audit |
| Support | Support hours, on-call, escalation và vendor contacts |
| Open work | Known issues, accepted risks, technical debt và pending actions |

### 2.2. Xác định ranh giới trách nhiệm

Không phải dependency nào cũng được chuyển quyền sở hữu cho nhóm nhận dịch vụ. Ví dụ, nhóm ứng dụng có thể chịu trách nhiệm vận hành integration với database nhưng database platform team vẫn sở hữu database service.

Với từng dependency, cần ghi:

- Tên hệ thống và mục đích.
- Owner/support group.
- Cách kiểm tra tình trạng.
- SLO hoặc cam kết hỗ trợ nếu có.
- Kênh liên hệ và escalation.
- Những thao tác nhóm ứng dụng được phép thực hiện.
- Điều kiện cần chuyển incident cho owner dependency.

Không để các quan hệ phụ thuộc chỉ tồn tại trong trí nhớ của người triển khai.

## 3. Ownership và ma trận trách nhiệm

Handover cần xác định rõ ai chịu trách nhiệm sau thời điểm chuyển giao. Nếu nhiều nhóm cùng được ghi là owner mà không phân biệt quyền quyết định, incident có thể bị chuyển qua lại.

### 3.1. Các vai trò điển hình

| Vai trò | Trách nhiệm sau bàn giao |
|---|---|
| Service Owner | Chịu trách nhiệm cuối cùng về sức khỏe, SLO, roadmap và rủi ro của dịch vụ |
| Operations/SRE Owner | Giám sát, phản ứng sự cố, capacity và reliability |
| Development Owner | Sửa lỗi ứng dụng, hỗ trợ phân tích code và phát hành bản sửa |
| Platform Owner | Hỗ trợ cluster, runtime, network và nền tảng dùng chung |
| Data/DB Owner | Quản lý schema, backup, restore, migration và data integrity |
| Security Owner | IAM, secret, certificate, vulnerability và security incident |
| Product/Business Owner | Xác nhận tác động nghiệp vụ và ưu tiên khôi phục |
| Vendor/Partner Owner | Điều phối hỗ trợ từ nhà cung cấp hoặc đối tác |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ. Dù vậy, tài liệu phải chỉ ra ai có quyền quyết định và ai thực hiện từng loại thao tác.

### 3.2. RACI cho hoạt động vận hành

RACI phân biệt:

- **R (Responsible):** người trực tiếp thực hiện.
- **A (Accountable):** người chịu trách nhiệm cuối cùng và xác nhận kết quả.
- **C (Consulted):** người được tham vấn.
- **I (Informed):** người cần được thông báo.

Ví dụ:

| Hoạt động | Service Owner | Operations/SRE | Development | Platform | Data Owner |
|---|---|---|---|---|---|
| Theo dõi SLO và alert | A | R | C | C | C |
| Incident triage | A | R | C | C | C |
| Sửa lỗi ứng dụng | A | C | R | I | C |
| Cluster/network incident | I | C | C | A/R | I |
| Database restore | A | C | C | C | R |
| Release approval | A | C | R/C | C | C |
| Capacity review | A | R | C | R/C | C |
| Review open risk | A | R | R/C | C | C |

Ma trận phải được điều chỉnh theo tổ chức. Mỗi hoạt động quan trọng nên có đúng một vai trò Accountable; nếu cần phê duyệt độc lập, ghi rõ bước approval riêng.

### 3.3. Service catalog và owner record

Service catalog hoặc hệ thống quản lý dịch vụ nên lưu:

- Service name và mô tả.
- Business owner và technical owner.
- Production environments.
- Criticality và support tier.
- Repository, pipeline và registry.
- Dashboard, alert và runbook links.
- Dependency owners.
- On-call rotation và escalation contacts.
- Ngày bàn giao và trạng thái operational acceptance.

Thông tin phải có owner cập nhật. Một catalog cũ có thể gây chậm trễ trong incident nếu liên hệ không còn đúng.

## 4. Operational readiness và acceptance criteria

Operational readiness là trạng thái dịch vụ có đủ điều kiện để nhóm vận hành tiếp nhận. Acceptance criteria cần được xác định trước release để nhóm triển khai biết phải chuẩn bị gì và nhóm vận hành biết cần kiểm tra gì.

### 4.1. Điều kiện kỹ thuật

- Artifact và deployment record có thể truy xuất.
- Runtime version/digest khớp release đã phê duyệt.
- Health, readiness và smoke test đạt.
- Resource request/limit và autoscaling có cấu hình phù hợp.
- Dependency và network path được xác minh.
- Database migration, backup và restore plan được hiểu rõ.
- Rollback/roll-forward procedure có precondition và postcondition.
- Không có lỗi nghiêm trọng chưa được xử lý hoặc có risk acceptance rõ.

### 4.2. Điều kiện vận hành

- Dashboard và alert có owner.
- SLI/SLO và error budget được định nghĩa.
- Runbook cho incident phổ biến đã được review.
- On-call và escalation path đã được kiểm tra.
- Log/trace có metadata đủ để truy vết release.
- Capacity và quota có người theo dõi.
- Maintenance, certificate và secret rotation có lịch.
- Support hours và vendor contact đã rõ.

### 4.3. Điều kiện bảo mật

- Human và workload identity có owner.
- Quyền production được giới hạn theo nhiệm vụ.
- Secret/certificate được lưu trong hệ thống quản lý phù hợp.
- Credential trong pipeline và runtime có vòng đời, rotation và revoke process.
- Audit log được bật và có quyền truy cập phù hợp.
- Image/artifact có nguồn gốc và kiểm tra bảo mật theo policy.
- Không còn tài khoản dùng chung hoặc quyền tạm chưa thu hồi.

### 4.4. Điều kiện tài liệu và con người

- Architecture/data flow được cập nhật.
- Runbook có bước kiểm tra và điều kiện dừng.
- Known issue và workaround có owner.
- Nhóm nhận đã tham gia walkthrough.
- Người trực đã biết cách tìm dashboard, log và escalation.
- Open action có deadline và trạng thái.

### 4.5. Tiêu chí chấp nhận cần đo được

Tránh các tiêu chí mơ hồ như “monitoring đầy đủ” hoặc “đã bàn giao tài liệu”. Hãy viết thành điều kiện có thể kiểm tra:

| Tiêu chí mơ hồ | Tiêu chí có thể xác minh |
|---|---|
| Có dashboard | Dashboard production hiển thị request rate, error rate, latency, saturation và version |
| Có alert | Alert test phát đúng kênh, có owner và runbook |
| Có rollback | Đã diễn tập hoặc xác minh runbook với artifact/config cũ và compatibility precheck |
| Đã bàn giao kiến thức | Nhóm tiếp nhận hoàn thành walkthrough và thực hiện được các thao tác mẫu |
| Có tài liệu | Tài liệu có owner, revision, ngày review và link truy cập |
| Không còn việc tồn đọng | Danh sách open action có owner, deadline và risk acceptance nếu cần |

## 5. Bộ tài liệu vận hành cần bàn giao

Tài liệu nên được tổ chức theo công việc người vận hành cần thực hiện, không chỉ theo cấu trúc của dự án phát triển.

### 5.1. Service overview

Tóm tắt:

- Dịch vụ giải quyết vấn đề gì.
- Nhóm người dùng và luồng nghiệp vụ quan trọng.
- Mức độ criticality.
- Owner và support hours.
- Môi trường production và region.
- Dependency chính.
- SLO và lịch maintenance.

### 5.2. Architecture và data flow

Sơ đồ cần thể hiện:

- Entry point và traffic routing.
- Service, worker và scheduled job.
- Database, cache, queue và object storage.
- Identity/authentication path.
- External API và vendor dependency.
- Network boundary và trust boundary.
- Data flow quan trọng và nơi lưu dữ liệu.

Sơ đồ cần có revision và ngày cập nhật. Một sơ đồ không còn khớp runtime có thể dẫn người vận hành đến thao tác sai.

### 5.3. Deployment và release history

Ghi:

- Repository và pipeline.
- Artifact registry và digest.
- Release version và source revision.
- Config/manifest revision.
- Migration liên quan.
- Deployment strategy.
- Approval/gate.
- Rollback target và compatibility note.

### 5.4. Runbook và playbook

Runbook mô tả thao tác kỹ thuật cụ thể; playbook mô tả cách điều phối một tình huống hoặc incident rộng hơn.

Mỗi runbook nên có:

- Mục đích và điều kiện sử dụng.
- Severity hoặc trigger.
- Precondition và quyền cần thiết.
- Bước kiểm tra trước khi thay đổi.
- Action theo thứ tự.
- Expected output/postcondition.
- Điều kiện dừng và escalation.
- Cách rollback thao tác nếu có.
- Owner và ngày review.

### 5.5. Operational calendar

Lịch vận hành có thể bao gồm:

- Certificate/key rotation.
- Secret rotation.
- Database maintenance và backup verification.
- Dependency upgrade.
- Capacity review.
- SLO review.
- Retention/cleanup.
- Disaster recovery exercise.
- Vendor maintenance window.

Mỗi mục cần owner, lịch và thông báo phù hợp.

## 6. Dashboard, alert và observability ownership

Nhóm nhận cần biết dashboard nào phản ánh sức khỏe dịch vụ, alert nào cần phản ứng và ai chịu trách nhiệm khi telemetry hỏng.

### 6.1. Dashboard tối thiểu

Dashboard vận hành thường cần:

- Request/transaction rate.
- Error rate và loại lỗi.
- Latency p50/p95/p99.
- CPU, memory, connection pool và queue depth.
- Dependency health và latency.
- Replica/instance count và rollout status.
- Version, environment, region và traffic cohort.
- SLI/SLO và error budget.

Với worker hoặc batch service, bổ sung job throughput, checkpoint age, retry, dead-letter và thời gian xử lý.

### 6.2. Alert catalog

Mỗi alert cần:

- Tên và mô tả.
- Query/condition và threshold.
- Severity.
- Owner/rotation.
- Kênh thông báo.
- Runbook.
- Điều kiện acknowledge và close.
- Lịch sử false positive hoặc suppression nếu có.

Alert không có owner hoặc runbook thường không giúp người trực hành động kịp thời.

### 6.3. Test alert trước khi handover

Không chỉ kiểm tra rule tồn tại. Cần tạo tín hiệu thử nghiệm hoặc diễn tập để xác minh:

1. Alert thực sự được kích hoạt.
2. Nội dung có service, environment và severity.
3. Đúng nhóm on-call nhận thông báo.
4. Link dashboard và runbook hoạt động.
5. Người nhận hiểu bước đầu tiên cần làm.
6. Alert có thể được acknowledge và đóng theo quy trình.

### 6.4. Ownership của telemetry

Ghi rõ ai chịu trách nhiệm cho:

- Instrumentation trong ứng dụng.
- Metrics pipeline và collector.
- Dashboard và alert rule.
- Log retention và access.
- Trace sampling và storage.
- SLO definition và review.

Nhóm vận hành không nên phải tự đoán ai sửa metric bị thiếu hoặc alert sai.

## 7. Bàn giao quyền truy cập và bảo mật

Bên nhận cần đủ quyền để vận hành, nhưng không nên nhận một bộ credential quản trị dùng chung. Quyền phải gắn với danh tính, nhiệm vụ và phạm vi tài nguyên.

### 7.1. Access handover

Kiểm tra:

- Named account và group membership.
- On-call/operator role.
- Read access đến log, trace và dashboard.
- Quyền deploy, pause hoặc rollback theo policy.
- Quyền đọc trạng thái database và migration.
- Quyền truy cập secret manager theo nhu cầu.
- Quyền vào cloud, cluster và registry.
- Quyền vendor portal nếu cần.

### 7.2. Thu hồi quyền của nhóm bàn giao

Sau thời điểm chuyển giao:

- Thu hồi quyền tạm được cấp cho dự án.
- Xóa hoặc vô hiệu hóa credential cá nhân không còn cần.
- Chuyển ownership của service account và automation.
- Xác nhận runner/agent không còn dùng secret cũ.
- Rotate credential nếu đã chia sẻ trong giai đoạn hỗ trợ.
- Lưu audit evidence cho các thay đổi quyền.

Nếu nhóm phát triển tiếp tục cần quyền hỗ trợ, hãy cấp theo JIT hoặc role có thời hạn và audit, thay vì để quyền quản trị lâu dài.

### 7.3. Secret và certificate inventory

Không ghi secret value trong handover document. Chỉ ghi metadata:

- Secret/certificate identifier.
- Mục đích và consumer.
- Owner.
- Nơi quản lý.
- Expiry/rotation date.
- Quy trình rotate/revoke.
- Dependency khi thay đổi.

Nhóm nhận cần kiểm tra quyền truy cập secret manager bằng identity của họ, không yêu cầu gửi password qua email hoặc chat.

## 8. Known issues, accepted risks và open actions

Đây là phần quan trọng nhất của bàn giao. Những việc chưa hoàn thành cần được công khai để bên nhận không nhầm rằng release đã hoàn toàn không còn rủi ro.

### 8.1. Phân loại việc còn dang dở

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Known issue | Lỗi đã biết, có thể đang tồn tại | Một route có latency cao trong giờ cao điểm |
| Workaround | Cách giảm tác động tạm thời | Tắt một feature flag khi dependency lỗi |
| Open corrective action | Công việc sửa hoặc phòng ngừa chưa xong | Bổ sung contract test cho client cũ |
| Technical debt | Hạn chế kỹ thuật được chấp nhận trong thời gian nhất định | Một job còn chạy thủ công |
| Accepted risk | Rủi ro đã được người có thẩm quyền chấp nhận | Chưa tự động hóa một bước phục hồi ít xảy ra |
| Deferred scope | Hạng mục được hoãn khỏi release | Dashboard phụ sẽ hoàn thiện ở iteration sau |
| Dependency blocker | Việc chờ nhóm hoặc nhà cung cấp khác | API partner chưa hỗ trợ field mới |

Không nên gộp mọi thứ vào một mục “pending”. Mỗi loại có cách theo dõi, mức độ ưu tiên và người phê duyệt khác nhau.

### 8.2. Trường thông tin cho open item

Mỗi item nên có:

- ID và mô tả.
- Phân loại và severity/risk.
- Ảnh hưởng hoặc failure mode liên quan.
- Workaround hoặc mitigation hiện có.
- Owner duy nhất.
- Nhóm phụ thuộc.
- Due date hoặc review date.
- Trạng thái.
- Điều kiện hoàn thành.
- Bằng chứng xác minh.
- Người chấp nhận rủi ro nếu item chưa được xử lý.

### 8.3. Accepted risk phải có giới hạn

Risk acceptance không phải cách đóng issue để hoàn thành thủ tục. Nó cần:

- Mô tả rủi ro và tác động có thể xảy ra.
- Lý do chưa xử lý ngay.
- Người có thẩm quyền chấp nhận.
- Biện pháp giảm thiểu tạm thời.
- Thời hạn hoặc ngày review.
- Trigger buộc phải xử lý sớm hơn.

Khi hết hạn, rủi ro cần được xem xét lại. Không tự động gia hạn chỉ vì chưa có nguồn lực.

### 8.4. Không chuyển việc mà không chuyển ownership

Nếu một action chưa hoàn thành, phải có người hoặc nhóm tiếp nhận trách nhiệm. Một dòng trong spreadsheet không có owner không phải là handover hoàn chỉnh.

## 9. Support model và escalation

Nhóm tiếp nhận cần biết ai phản ứng khi có sự cố, thời gian hỗ trợ và ranh giới giữa support level.

### 9.1. Support tiers

Ví dụ mô hình:

- **L1/Service Desk:** tiếp nhận yêu cầu, xác nhận impact, kiểm tra dashboard cơ bản và chuyển tuyến.
- **L2/Operations:** triage, chạy runbook được phê duyệt, kiểm tra hạ tầng và điều phối dependency.
- **L3/Engineering:** điều tra code, sửa lỗi ứng dụng và chuẩn bị release.
- **Platform/Data/Security specialists:** xử lý vấn đề thuộc nền tảng, database hoặc bảo mật.
- **Vendor support:** hỗ trợ sản phẩm/dịch vụ bên ngoài theo hợp đồng.

Tên tier khác nhau tùy tổ chức. Điều quan trọng là xác định việc nào mỗi nhóm có thể tự xử lý và khi nào cần escalate.

### 9.2. Escalation matrix

| Tình huống | Nhóm đầu tiên | Escalation |
|---|---|---|
| API error/latency sau release | Operations/SRE | Development Owner, Service Owner |
| Pod scheduling hoặc node issue | Platform/Operations | Cluster/platform on-call |
| Database integrity hoặc restore | Data/DB Owner | Service Owner và incident commander |
| Credential/unauthorized access | Security on-call | Security lead và incident commander |
| Partner API outage | Operations | Integration owner, vendor support |
| Business transaction sai | Service Owner/Operations | Product/Business Owner và Data Owner |

Escalation record cần có kênh liên hệ, giờ hỗ trợ, response expectation và thông tin cần gửi khi chuyển incident.

### 9.3. On-call readiness

Trước khi bàn giao:

- Xác nhận rotation có người trực.
- Xác nhận alert routing đến đúng rotation.
- Kiểm tra contact và backup contact.
- Xác định người thay thế khi primary không phản hồi.
- Xác định support hours và ngày nghỉ.
- Diễn tập một lần escalation.

Không nên ghi số điện thoại cá nhân hoặc thông tin nhạy cảm trong tài liệu công khai. Dùng hệ thống danh bạ/rotation được kiểm soát.

## 10. Hypercare sau triển khai

Hypercare là giai đoạn hỗ trợ tăng cường sau khi release hoặc chuyển hệ thống sang vận hành. Nhóm triển khai thường vẫn tham gia sâu để giải đáp, xử lý lỗi phát sinh và hỗ trợ nhóm nhận làm quen với dịch vụ.

### 10.1. Mục tiêu

- Theo dõi sát health, business metric và user feedback.
- Xử lý nhanh vấn đề phát sinh từ release.
- Hỗ trợ vận hành thực hành runbook.
- Xác nhận dashboard, alert và escalation hoạt động.
- Hoàn tất các việc bàn giao còn phụ thuộc nhóm triển khai.
- Đưa hệ thống về support model bình thường.

### 10.2. Thời lượng và phạm vi

Hypercare có thể kéo dài vài ngày hoặc vài tuần tùy mức độ phức tạp và rủi ro. Thời lượng cần được xác định trước và điều chỉnh theo exit criteria, không chỉ dựa vào lịch dự án.

Trong giai đoạn này, cần có:

- Named contacts của nhóm triển khai và vận hành.
- Nhịp review health và open issue.
- Kênh trao đổi incident riêng nếu cần.
- Quy tắc chuyển owner cho từng issue.
- Mốc đánh giá readiness và kết thúc hypercare.

### 10.3. Exit criteria

Có thể kết thúc hypercare khi:

- SLI/SLO ổn định trong khoảng quan sát đã thống nhất.
- Không còn incident nghiêm trọng chưa được kiểm soát.
- Alert và runbook đã được xác minh.
- Nhóm vận hành tự xử lý được tình huống phổ biến.
- Open issue có owner và risk acceptance phù hợp.
- Access và escalation đã chuyển xong.
- Service Owner và Operations Owner xác nhận tiếp nhận.

Không nên kết thúc hypercare chỉ vì đã hết số ngày dự kiến nếu điều kiện vận hành chưa đạt.

## 11. Quy trình handover theo từng giai đoạn

Một quy trình có thể chia thành năm giai đoạn:

### Giai đoạn 1: Chuẩn bị

- Xác định bên bàn giao và bên nhận.
- Chốt scope và service boundary.
- Lập danh sách tài liệu, access, dashboard, runbook và open item.
- Định nghĩa acceptance criteria và thời hạn.
- Chỉ định owner cho từng nội dung.

### Giai đoạn 2: Knowledge transfer

- Walkthrough kiến trúc và data flow.
- Giải thích release/deployment history.
- Demo dashboard, alert và incident response.
- Review backup/restore, migration và rollback.
- Thực hành các thao tác thường gặp.
- Trả lời câu hỏi và cập nhật tài liệu thiếu.

### Giai đoạn 3: Operational validation

- Bên nhận tự truy cập dashboard và log.
- Chạy smoke/health verification theo runbook.
- Thử alert routing.
- Diễn tập escalation.
- Xác minh quyền cần thiết.
- Review known issue và open action.

### Giai đoạn 4: Acceptance và chuyển owner

- Review acceptance checklist.
- Ghi ngoại lệ và accepted risk.
- Xác nhận owner, on-call và support hours.
- Chuyển service catalog và automation ownership.
- Thu hồi quyền tạm của nhóm bàn giao.
- Ghi thời điểm effective handover.

### Giai đoạn 5: Hypercare và closure

- Theo dõi health và open issue.
- Hỗ trợ nhóm nhận xử lý incident thực tế.
- Đánh giá exit criteria.
- Chuyển support về mô hình bình thường.
- Lưu handover record và lessons learned.

~~~mermaid
flowchart TD
    A["Chuẩn bị scope, owner và acceptance criteria"] --> B["Knowledge transfer"]
    B --> C["Bên nhận kiểm tra dashboard, access và runbook"]
    C --> D{"Operational readiness đạt?"}
    D -->|Chưa| E["Ghi gap, owner và due date"]
    E --> B
    D -->|Đạt| F["Acceptance và chuyển ownership"]
    F --> G["Hypercare"]
    G --> H{"Exit criteria đạt?"}
    H -->|Chưa| I["Xử lý open issue và đánh giá lại"]
    I --> G
    H -->|Đạt| J["Đóng handover và support bình thường"]
~~~

## 12. Handover record và mẫu theo dõi open items

Handover record là bản ghi chính thức về phạm vi, người tham gia, trạng thái và điều kiện chuyển giao.

### 12.1. Nội dung handover record

- Service và release.
- Environment/region được bàn giao.
- Bên bàn giao và bên tiếp nhận.
- Service Owner và Operations Owner.
- Effective handover date/time.
- Tài liệu và hệ thống liên quan.
- Acceptance criteria và kết quả.
- Known issues và accepted risks.
- Open actions và owner.
- Hypercare period và exit criteria.
- Ngoại lệ hoặc nội dung chưa được chấp nhận.

### 12.2. Ví dụ open-item register

~~~yaml
service: orders-api
handover_release: 5.7.0
effective_owner: operations-orders
open_items:
  - id: OPS-241
    type: corrective_action
    description: "Add alert for delayed order-consumer checkpoint"
    impact: "Delayed processing may not be detected promptly"
    mitigation: "Review queue lag dashboard each shift"
    owner: "orders-platform-owner"
    due_date: "2026-12-12"
    status: in_progress
    verification: "Alert test reaches orders on-call"
  - id: OPS-248
    type: accepted_risk
    description: "Manual reconciliation remains required for one legacy feed"
    impact: "Recovery requires operator intervention"
    mitigation: "Daily reconciliation and documented runbook"
    owner: "service-owner"
    review_date: "2027-01-15"
    status: accepted
~~~

Đây là ví dụ minh họa. Owner, ngày và trạng thái phải được thay bằng thông tin thực tế. Handover document không nên chứa secret value hoặc dữ liệu cá nhân.

### 12.3. Version hóa tài liệu

Tài liệu cần có:

- Document owner.
- Revision hoặc version.
- Last reviewed date.
- Next review date.
- Service/release applicability.
- Link đến nguồn chuẩn.

Nếu runbook được lưu ở nhiều nơi, chỉ rõ nguồn chuẩn để tránh các bản sao mâu thuẫn.

## 13. Xử lý việc còn dang dở sau bàn giao

Sau khi chuyển owner, open action cần tiếp tục được quản lý như một phần backlog vận hành hoặc product. Không nên để các action hậu release biến mất khi dự án đóng.

### 13.1. Chuyển action vào hệ thống theo dõi

Mỗi action cần:

- Ticket hoặc work item ID.
- Service/component liên quan.
- Finding hoặc risk nguồn.
- Priority và impact.
- Owner và team.
- Due date hoặc review date.
- Dependency/blocker.
- Acceptance/verification criteria.
- Link evidence và incident/release record.

### 13.2. Phân loại ưu tiên

- **Critical:** rủi ro mất dữ liệu, bảo mật hoặc mất dịch vụ cần mitigation ngay.
- **High:** có thể gây incident đáng kể hoặc làm giảm khả năng phục hồi.
- **Medium:** hạn chế vận hành có workaround và phạm vi ảnh hưởng kiểm soát được.
- **Low:** cải thiện tài liệu, tự động hóa hoặc technical debt ít tác động trực tiếp.

Priority cần được thống nhất với risk appetite và chính sách tổ chức. Một việc nhỏ nhưng liên quan credential bị lộ có thể quan trọng hơn một feature enhancement lớn.

### 13.3. Blocked item

Nếu action bị chặn bởi team khác hoặc vendor:

- Ghi rõ dependency và người liên hệ.
- Ghi ngày bắt đầu blocked.
- Định nghĩa workaround.
- Đặt ngày review tiếp theo.
- Escalate khi vượt deadline hoặc risk tăng.

Không để trạng thái blocked kéo dài mà không có người theo dõi.

### 13.4. Đóng action bằng evidence

Action chỉ nên được đánh dấu done khi acceptance criteria đạt. Ví dụ, ticket “bổ sung alert” chỉ hoàn tất khi alert được triển khai, test phát đúng kênh, có owner và runbook hoạt động.

## 14. Những lỗi thường gặp khi bàn giao

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ gửi tài liệu qua email | Bên nhận chưa hiểu hoặc chưa kiểm tra được nội dung | Walkthrough và operational validation |
| Không xác định Service Owner | Incident và quyết định bị chuyển vòng quanh | Ghi owner duy nhất cho từng trách nhiệm |
| Không bàn giao artifact/config identity | Khó xác định release đang chạy | Lưu digest, version và config revision |
| Dashboard không có owner | Metric sai hoặc thiếu không được sửa | Gán telemetry ownership |
| Alert chưa được test | On-call có thể không nhận cảnh báo | Diễn tập alert routing trước acceptance |
| Runbook thiếu precondition | Người trực thao tác sai trong incident | Thêm precondition, postcondition và stop condition |
| Open issue không có owner | Việc còn dang dở bị bỏ quên | Open-item register có owner và due date |
| Accepted risk không có expiry | Rủi ro tồn tại vô thời hạn | Người phê duyệt và ngày review |
| Chia sẻ credential qua chat | Khó kiểm soát và thu hồi | Secret manager và named identity |
| Không thu hồi quyền dự án | Quyền production tồn tại quá lâu | Access review và revoke sau handover |
| Kết thúc hypercare theo lịch cứng | Hệ thống chưa ổn định đã chuyển support | Exit criteria dựa trên bằng chứng |
| Không có escalation path | Incident bị chậm do không biết gọi ai | Support matrix và diễn tập |

## 15. Checklist operational handover

### Service và ownership

- [ ] Service boundary và business criticality được ghi rõ.
- [ ] Service Owner, Operations Owner và dependency owner đã xác nhận.
- [ ] RACI cho incident, release, data và platform được thống nhất.
- [ ] Support hours, on-call và escalation path hoạt động.
- [ ] Service catalog được cập nhật.

### Kỹ thuật và release

- [ ] Architecture/data flow và dependency map được cập nhật.
- [ ] Artifact digest, release version và config revision có thể truy xuất.
- [ ] Runtime health, smoke test và business verification đạt.
- [ ] Migration/schema state và backup/restore plan được bàn giao.
- [ ] Rollback/roll-forward runbook có precondition/postcondition.
- [ ] Capacity, quota và scaling policy có owner.

### Observability và vận hành

- [ ] Dashboard có request, error, latency, saturation và version.
- [ ] Alert có severity, owner, route và runbook.
- [ ] Alert routing đã được test.
- [ ] Log/trace có metadata và quyền truy cập phù hợp.
- [ ] Incident response và routine operation runbook đã được walkthrough.
- [ ] Maintenance, rotation và backup schedule có lịch.

### Security và access

- [ ] Named identity và least-privilege role được cấp cho bên nhận.
- [ ] Secret/certificate inventory có owner và rotation date.
- [ ] Audit và credential revoke process được hiểu rõ.
- [ ] Quyền tạm của nhóm bàn giao đã được thu hồi hoặc có expiry.
- [ ] Không có secret value trong handover material.

### Open work và acceptance

- [ ] Known issue có impact, workaround và owner.
- [ ] Open action có ticket, owner, priority và due date.
- [ ] Accepted risk có người phê duyệt và review date.
- [ ] Blocker có escalation path.
- [ ] Hypercare có owner, thời lượng và exit criteria.
- [ ] Bên nhận hoàn thành operational validation.
- [ ] Acceptance record có thời điểm hiệu lực và ngoại lệ.

## 16. Đo lường chất lượng handover

Một số chỉ số hữu ích:

- **Handover acceptance lead time:** thời gian từ deployment complete đến operational acceptance.
- **Acceptance first-pass rate:** tỷ lệ handover đạt tiêu chí ngay lần review đầu.
- **Runbook validation coverage:** tỷ lệ runbook quan trọng đã được bên nhận thực hành.
- **Alert ownership coverage:** tỷ lệ alert quan trọng có owner và route hợp lệ.
- **Open action ownership coverage:** tỷ lệ việc còn dang dở có owner và deadline.
- **Overdue high-risk item count:** số rủi ro cao quá hạn.
- **Post-handover incident rate:** số incident trong giai đoạn sau chuyển giao.
- **Escalation accuracy:** tỷ lệ incident được chuyển đúng nhóm ngay lần đầu.
- **Hypercare exit readiness:** tỷ lệ exit criteria đạt trước khi kết thúc hỗ trợ tăng cường.
- **Documentation freshness:** tỷ lệ tài liệu được review trong chu kỳ yêu cầu.

Không nên tối ưu bằng cách rút ngắn handover bằng mọi giá. Handover nhanh nhưng thiếu readiness có thể làm tăng incident và thời gian phục hồi. Cần xem đồng thời tốc độ, chất lượng acceptance, số việc tồn đọng và khả năng tự vận hành của nhóm tiếp nhận.

## 17. Kết luận

Bàn giao hệ thống sau triển khai là quá trình chuyển giao trách nhiệm vận hành, kiến thức, quyền truy cập và các rủi ro còn mở. Deployment complete chỉ xác nhận thay đổi đã được đưa lên môi trường; operational acceptance cần bằng chứng rằng nhóm tiếp nhận có thể giám sát, xử lý và phục hồi dịch vụ.

Handover cần service ownership, RACI, dashboard/alert, runbook, access, dependency map, support model và open-item register. Mỗi known issue hoặc action còn dang dở phải có impact, workaround, owner, deadline và điều kiện xác minh; accepted risk cần người phê duyệt và ngày review. Hypercare kết thúc khi exit criteria đạt, không chỉ khi hết thời gian dự kiến. Khi bên nhận thực hành quy trình và xác nhận acceptance, dịch vụ có thể chuyển sang support model bình thường với trách nhiệm rõ ràng và khả năng truy vết.
