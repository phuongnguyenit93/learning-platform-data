# Xác nhận trách nhiệm hỗ trợ sau bàn giao hoặc khi đổi nhóm sở hữu

Một dịch vụ có thể đã chạy ổn định trong production nhưng vẫn gặp rủi ro lớn nếu không ai biết ai chịu trách nhiệm khi có sự cố. Nhóm phát triển có thể nghĩ rằng đội vận hành đã tiếp nhận; đội vận hành lại cho rằng service owner vẫn phải xử lý lỗi ứng dụng. Khi chuyển giao giữa hai nhóm, cảnh báo có thể vẫn gửi đến lịch trực cũ, quyền truy cập vẫn thuộc nhóm cũ hoặc runbook chỉ có người cũ hiểu. Kết quả là incident bị chậm xử lý, thay đổi không được phê duyệt đúng người và các nghĩa vụ hỗ trợ bị bỏ trống.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, cần xác nhận trách nhiệm hỗ trợ sau bàn giao hoặc khi thay đổi nhóm sở hữu bằng một thỏa thuận vận hành có thể kiểm chứng. Thỏa thuận phải chỉ rõ service owner, nhóm tiếp nhận, phạm vi trách nhiệm, mô hình hỗ trợ, lịch trực, escalation, quyền truy cập, tài liệu, dependency và tiêu chí chấp nhận. Việc chuyển quyền sở hữu chỉ hoàn tất khi nhóm nhận xác nhận đã có năng lực và quyền cần thiết để vận hành, còn nhóm bàn giao chuyển giao đầy đủ tri thức và các nghĩa vụ đang mở.

## Phân biệt bàn giao kỹ thuật và chuyển trách nhiệm sở hữu

Hai hoạt động này liên quan nhưng không giống nhau:

- **Bàn giao kỹ thuật (technical handover):** chuyển tài liệu, cấu hình, kiến trúc, runbook, dashboard, quyền truy cập, quy trình deploy và kiến thức cần để vận hành.
- **Chuyển trách nhiệm sở hữu (ownership transfer):** xác định nhóm hoặc cá nhân chịu trách nhiệm cuối cùng cho kết quả vận hành, quyết định thay đổi, xử lý incident, duy trì SLO và quản lý vòng đời dịch vụ.

Có thể bàn giao tài liệu mà chưa chuyển ownership. Ví dụ, platform team cung cấp hướng dẫn triển khai cho một ứng dụng nhưng product engineering vẫn chịu trách nhiệm về lỗi logic và SLO của ứng dụng. Ngược lại, một nhóm có thể nhận ownership chính thức nhưng chưa đủ thông tin, quyền hoặc năng lực để thực hiện; khi đó việc chuyển giao chưa sẵn sàng.

Trước khi bắt đầu, phải xác định loại chuyển giao:

| Loại thay đổi | Điều cần xác nhận |
|---|---|
| Dự án sang vận hành thường xuyên | Ai tiếp nhận on-call, incident, release và bảo trì sau go-live? |
| Nhóm phát triển sang platform/operations | Phần nào là trách nhiệm của service team, phần nào là trách nhiệm nền tảng? |
| Một team sang team khác | Thời điểm hiệu lực, incident đang mở, quyền, lịch trực và backlog được chuyển thế nào? |
| Chia hoặc hợp nhất nhóm | Service nào thuộc owner mới, ai giữ trách nhiệm cho dependency dùng chung? |
| Chuyển sang nhà cung cấp hoặc managed service | Ranh giới hỗ trợ, thời gian phản hồi, quyền truy cập và nghĩa vụ hợp đồng là gì? |
| Thay đổi tổ chức hoặc giải thể team | Ai nhận từng dịch vụ và ai chịu trách nhiệm trong khoảng chuyển tiếp? |

Không coi việc đổi tên team, chuyển repository hoặc chuyển chi phí là bằng chứng ownership đã được chuyển.

## Xác định service owner và phạm vi trách nhiệm

Mỗi dịch vụ production cần có một owner chịu trách nhiệm cuối cùng về sức khỏe và khả năng vận hành của dịch vụ. Owner có thể là một vai trò hoặc một nhóm được chỉ định, nhưng phải có đầu mối cụ thể để ra quyết định và nhận escalation.

Service owner thường chịu trách nhiệm:

- Định nghĩa mục tiêu dịch vụ, SLI/SLO và mức độ ưu tiên nghiệp vụ.
- Bảo đảm có người trực hoặc mô hình hỗ trợ phù hợp với criticality.
- Duy trì dashboard, alert, runbook và tài liệu vận hành.
- Quản lý rủi ro kỹ thuật, dependency và capacity.
- Xác nhận release, thay đổi và kế hoạch rollback theo chính sách.
- Điều phối xử lý incident và theo dõi action item sau sự cố.
- Đảm bảo backup, restore, security và compliance requirements được đáp ứng.
- Quản lý vòng đời service, bao gồm nâng cấp, thay thế và decommission.

Một service có thể có nhiều contributor nhưng chỉ nên có một vai trò accountable cho mỗi quyết định hoặc kết quả cụ thể. Nếu ownership được chia cho nhiều team, phải phân ranh giới theo component, control plane, dữ liệu, API hoặc nhiệm vụ để không có vùng trách nhiệm mơ hồ.

### Service owner không nhất thiết là người trực mọi sự cố

Service owner chịu trách nhiệm về kết quả tổng thể, nhưng việc phản hồi ban đầu có thể thuộc on-call engineer, NOC, support desk hoặc managed service provider. Runbook và escalation policy phải mô tả cách chuyển từ người nhận page đầu tiên đến owner có quyền quyết định.

Ví dụ:

- NOC nhận alert và xác minh tình trạng.
- Service on-call xử lý lỗi ứng dụng theo runbook.
- Database team xử lý lỗi database do họ quản lý.
- Service owner quyết định mức impact, ưu tiên và phương án thay đổi.
- Incident commander điều phối incident lớn và cập nhật các bên liên quan.

Nếu owner không trực 24/7, phải có người hoặc vai trò thay thế có thể đưa ra quyết định trong khung giờ cần hỗ trợ.

## Xây dựng ma trận trách nhiệm rõ ràng

RACI là cách biểu diễn vai trò:

- **Responsible:** trực tiếp thực hiện công việc.
- **Accountable:** chịu trách nhiệm cuối cùng và phê duyệt kết quả.
- **Consulted:** cung cấp chuyên môn hoặc ý kiến cần thiết.
- **Informed:** cần được cập nhật.

Mỗi hoạt động nên có một vai trò Accountable rõ ràng. Tránh gán A cho tất cả các team hoặc để trống người chịu trách nhiệm cuối cùng.

Ví dụ ma trận trách nhiệm cho một dịch vụ API:

| Hoạt động | Service team | Platform/Ops | Security | Business owner |
|---|---|---|---|---|
| SLI/SLO và business impact | R/A | C | I | C |
| Hạ tầng dùng chung | C | R/A | C | I |
| Lỗi ứng dụng và data contract | R/A | C | C | I |
| Cluster, network và runtime platform | C | R/A | C | I |
| IAM policy và security control | R | C | A | I |
| Release ứng dụng | R/A | C hoặc R theo mô hình | C | I |
| Incident điều phối | R theo service | R theo platform | R theo security incident | I/C |
| Chấp nhận rủi ro nghiệp vụ | C | C | C | A |
| Backup/restore của dữ liệu ứng dụng | R/A | R nếu quản lý nền tảng backup | C | I |

Đây chỉ là ví dụ. RACI thực tế cần được điều chỉnh theo operating model và ranh giới dịch vụ. Với mỗi thành phần dùng chung, ghi rõ team quản lý nền tảng và team chịu trách nhiệm sử dụng nó. Không giả định Platform/Ops chịu trách nhiệm cho mọi thứ chỉ vì service chạy trên hạ tầng của họ.

### Phân biệt trách nhiệm service và trách nhiệm nền tảng

Một ranh giới thường gặp:

| Lĩnh vực | Service team | Platform/Ops |
|---|---|---|
| Mã ứng dụng, API contract, business logic | Thiết kế, sửa lỗi, kiểm thử | Hỗ trợ nền tảng chạy ứng dụng |
| Runtime/cluster dùng chung | Xác định yêu cầu và cấu hình workload | Cung cấp, vá lỗi và vận hành nền tảng |
| Dashboard và alert | Định nghĩa SLI nghiệp vụ, service signals | Cung cấp telemetry platform và paging integration |
| Database | Schema, query, data correctness | Database engine/managed service nếu thuộc platform |
| Deploy | Artifact, release policy và validation | Deployment platform/controller và guardrails |
| Incident | Xử lý lỗi service, dependency do service quản lý | Xử lý lỗi hạ tầng hoặc nền tảng |
| Security | Bảo vệ ứng dụng, dependency và dữ liệu | IAM, network, host và control plane theo ranh giới |

Ranh giới phải được xác nhận bằng service catalog, architecture/dependency map, support contract và runbook. Khi một incident nằm ở vùng giao nhau, incident commander cần biết ai điều phối và ai thực hiện từng phần.

## Định nghĩa mô hình hỗ trợ và phạm vi dịch vụ

Một support model cần mô tả thời gian và kênh mà dịch vụ được hỗ trợ, loại sự cố được tiếp nhận và giới hạn trách nhiệm của từng nhóm.

Các câu hỏi phải trả lời:

- Dịch vụ được hỗ trợ 24/7, theo giờ làm việc hay theo lịch cụ thể?
- Có primary và secondary on-call không?
- Nhóm nào nhận page đầu tiên?
- Ai hỗ trợ ngoài giờ và ngày lễ?
- Các mức severity và thời gian ACK/response là gì?
- Loại yêu cầu nào thuộc incident, service request, problem hay change?
- Có phụ thuộc vào vendor hoặc managed service provider không?
- Ai được phép thực hiện hành động production?
- Kênh nào dùng cho page, ticket, incident bridge và trao đổi với khách hàng?
- Có giới hạn hoặc ngoại lệ hỗ trợ nào cần thông báo trước?

### Phân tầng hỗ trợ

Một mô hình phổ biến chia thành nhiều tầng:

| Tầng | Vai trò | Ví dụ công việc |
|---|---|---|
| L1 / Service desk / NOC | Tiếp nhận, phân loại, kiểm tra ban đầu, theo dõi page | Kiểm tra health check, xác nhận alert, tạo incident |
| L2 / Operations hoặc service on-call | Triage kỹ thuật, chạy runbook đã duyệt, mitigation ban đầu | Restart có kiểm soát, scale, failover theo quy trình |
| L3 / Engineering hoặc specialist | Điều tra lỗi sâu, sửa code, schema hoặc thiết kế | Fix bug, phân tích deadlock, sửa integration |
| Vendor / External provider | Hỗ trợ thành phần do bên ngoài quản lý | Provider outage, managed database issue, carrier/network |

Tầng hỗ trợ là mô hình phân công, không phải cách chuyển ticket tuần tự trong mọi incident. Với SEV-1, L1 có thể page trực tiếp L2/L3 và incident commander đồng thời. Không buộc incident critical chờ hết thời gian SLA của từng tầng trước khi gọi chuyên gia.

### Xác định giờ hỗ trợ

Nêu rõ múi giờ và lịch:

- 24x7 hoặc business hours.
- Ngày làm việc, cuối tuần và ngày lễ.
- Thời gian bảo trì dự kiến.
- Thời gian vendor support hoạt động.
- Kênh liên lạc khẩn cấp ngoài giờ.
- Quy trình khi không có người nhận hoặc coverage gap.

Nếu service critical nhưng chỉ có hỗ trợ giờ hành chính, phải ghi rõ rủi ro và phương án bù trừ, ví dụ NOC 24/7, fail-safe tự động, vendor support hoặc giảm phạm vi tính năng. Không mô tả “best effort” như một cam kết response có thời hạn.

## Thỏa thuận mức hỗ trợ và thời gian phản hồi

Support agreement có thể là tài liệu nội bộ hoặc phần vận hành của hợp đồng dịch vụ. Cần phân biệt:

- **Response time:** thời gian để người có trách nhiệm xác nhận và bắt đầu xử lý.
- **Mitigation time:** thời gian để giảm impact hoặc khôi phục chức năng chính.
- **Resolution time:** thời gian để xử lý nguyên nhân và xác minh hoàn tất.
- **Service restoration target:** mục tiêu khôi phục dịch vụ hoặc chức năng.
- **Communication cadence:** tần suất cập nhật incident cho stakeholder.

Ví dụ mục tiêu tham khảo:

| Severity | Impact minh họa | ACK mục tiêu | Cập nhật incident |
|---|---|---:|---|
| SEV-1 | Dịch vụ cốt lõi ngừng hoạt động, dữ liệu có nguy cơ mất/sai lệch | 5 phút | 15–30 phút hoặc theo major incident policy |
| SEV-2 | Chức năng quan trọng suy giảm lớn, SLO burn nhanh | 15 phút | 30–60 phút |
| SEV-3 | Impact giới hạn, có workaround | 30 phút trong giờ trực | Theo mốc đã thống nhất |
| SEV-4 | Yêu cầu nhỏ hoặc lỗi ít ảnh hưởng | Theo ticket policy | Theo lịch xử lý |

Các con số chỉ minh họa; phải được service owner, business owner và support team thống nhất. Nếu có cam kết hợp đồng với khách hàng hoặc vendor, policy nội bộ không được mâu thuẫn với cam kết đó.

Support agreement cần nêu cách đo thời gian, mốc bắt đầu, giờ làm việc, tạm dừng đồng hồ nếu có, kênh hợp lệ và trường hợp ngoại lệ. ACK không được xem là resolution; ticket chuyển nhóm cũng không tự động dừng trách nhiệm của nhóm đang giữ incident cho đến khi người nhận xác nhận.

## Chuẩn bị gói bàn giao vận hành

Nhóm bàn giao phải cung cấp một gói thông tin đủ để nhóm nhận có thể vận hành mà không phụ thuộc vào trí nhớ của một vài cá nhân.

Gói bàn giao thường gồm:

- Service description, business purpose, criticality và owner.
- Architecture diagram, data flow và dependency map.
- API contract, integration endpoint và giới hạn sử dụng.
- Environment inventory, deployment topology và configuration model.
- Artifact registry, version/digest và release process.
- SLI/SLO, error budget, dashboard và alert inventory.
- Runbook cho thao tác thường xuyên, incident và recovery.
- On-call roster, support hours, escalation và contact tree.
- Access matrix, service identity, JIT/break-glass và quy trình revoke.
- Backup policy, restore evidence, RPO/RTO và data owner.
- Security control, threat/risk exception và vulnerability process.
- Capacity model, quota, scaling policy và known bottlenecks.
- Vendor/third-party support details và contract reference.
- Incident history, known errors, technical debt và backlog.
- Maintenance calendar, certificates, key rotation và lifecycle tasks.
- Change freeze, deployment constraints và rollback strategy.

Không đưa password, private key, token hoặc secret vào tài liệu bàn giao. Chỉ ghi vị trí secret manager, owner, quyền yêu cầu và cách rotation. Các liên kết cần được kiểm tra quyền truy cập từ tài khoản của nhóm nhận.

### Chuyển tri thức có xác nhận

Đọc tài liệu không đủ để chứng minh nhóm nhận có thể vận hành. Nên kết hợp:

- Walkthrough kiến trúc và dependency.
- Demo dashboard, alert và trace/log investigation.
- Thực hành runbook trong môi trường phù hợp.
- Diễn tập deploy, rollback, backup/restore hoặc failover theo phạm vi.
- Mô phỏng incident và escalation.
- Hỏi đáp về các failure mode đã biết.
- Xác nhận người nhận có thể tìm đúng tài liệu và thực hiện bước đầu.

Với thao tác nguy hiểm, nhóm nhận nên thực hành trong sandbox hoặc môi trường diễn tập. Không dùng production thật để kiểm tra kỹ năng nếu chưa có change/incident approval và guardrails.

## Tiêu chí chấp nhận bàn giao

Nhóm nhận cần có quyền từ chối hoặc chấp nhận có điều kiện nếu chưa đáp ứng tiêu chí. Một buổi họp bàn giao hoặc email thông báo không tự động chuyển trách nhiệm.

Các nhóm tiêu chí:

### Ownership và support

- Service owner và technical owner được ghi trong catalog.
- Nhóm nhận xác nhận trách nhiệm và thời điểm hiệu lực.
- RACI hoặc responsibility matrix được các nhóm liên quan chấp thuận.
- Primary/secondary on-call và escalation path hoạt động.
- Support hours, severity và response targets được thống nhất.
- Không có service hoặc dependency critical không có owner.

### Năng lực vận hành

- Nhóm nhận truy cập được dashboard, logs, traces, alert và incident tool.
- Runbook có thể thực hiện và đã được diễn tập.
- Có quyền cần thiết theo least privilege và biết cách yêu cầu JIT.
- Có thể deploy, rollback hoặc gọi đúng nhóm có quyền thực hiện.
- Backup/restore, DR và security procedures có bằng chứng.
- Capacity, quota và dependency failure modes đã được giải thích.

### Tài liệu và nghĩa vụ đang mở

- Tài liệu và link đã được chuyển, có quyền truy cập.
- Known issues, risk, exception và technical debt có owner.
- Incident đang mở có người giữ và kế hoạch tiếp tục.
- Change đang chờ, maintenance và vendor case được bàn giao.
- Lịch certificate, key rotation, backup review và support contract được cập nhật.
- Backlog và ưu tiên sau bàn giao được nhóm nhận chấp thuận.

### Kết quả chấp nhận

Có thể dùng ba trạng thái:

- **Accepted:** tiêu chí bắt buộc đạt, trách nhiệm chuyển vào thời điểm đã thống nhất.
- **Accepted with conditions:** nhóm nhận đồng ý tiếp quản nhưng còn action item có owner, deadline, biện pháp bù trừ và người chấp nhận rủi ro.
- **Rejected / Not ready:** thiếu owner, quyền, coverage, tài liệu hoặc khả năng xử lý rủi ro critical; chưa chuyển ownership.

Không dùng Accepted with conditions để hợp thức hóa thiếu hụt không có phương án kiểm soát, chẳng hạn không có người nhận page SEV-1 hoặc không có cách khôi phục dữ liệu critical.

## Thiết kế giai đoạn chuyển tiếp và thời điểm hiệu lực

Đối với dịch vụ quan trọng, nên có giai đoạn chuyển tiếp thay vì đổi owner đột ngột. Trong giai đoạn này, nhóm cũ và nhóm mới cùng tham gia để kiểm tra kiến thức và trách nhiệm.

Một quy trình mẫu:

~~~mermaid
flowchart TD
    A[Khởi tạo chuyển giao] --> B[Chốt phạm vi và owner mới]
    B --> C[Chuẩn bị handover package]
    C --> D[Walkthrough và thực hành]
    D --> E[Kiểm tra quyền, alert, runbook và coverage]
    E --> F{Đạt tiêu chí bắt buộc?}
    F -- Không --> G[Action plan hoặc hoãn chuyển giao]
    G --> C
    F -- Có --> H[Shadow period]
    H --> I[Reverse shadow: nhóm mới chủ trì]
    I --> J{Nhóm nhận chấp thuận?}
    J -- Không --> G
    J -- Có --> K[Chốt thời điểm ownership transfer]
    K --> L[Theo dõi sau chuyển giao]
    L --> M[Đóng transition và archive evidence]
~~~

### Shadow period

Trong shadow period, nhóm mới quan sát nhóm cũ xử lý công việc thực tế. Mục tiêu là hiểu quy trình, dashboard, quyết định và các ngoại lệ thường gặp. Nhóm cũ vẫn chịu trách nhiệm chính theo thỏa thuận giai đoạn này.

### Reverse shadow

Trong reverse shadow, nhóm mới thực hiện triage hoặc vận hành dưới sự quan sát của nhóm cũ. Nhóm cũ chỉ can thiệp khi có nguy cơ vượt guardrail hoặc cần kiến thức chưa chuyển giao. Đây là cách kiểm tra nhóm mới có thể tự vận hành hay không.

### Xác định thời điểm chuyển trách nhiệm

Ghi một mốc hiệu lực cụ thể, bao gồm:

- Ngày giờ và timezone.
- Service/component/environment nằm trong phạm vi.
- Nhóm cũ và nhóm mới.
- Người phê duyệt/chấp thuận.
- Nhóm chịu trách nhiệm cho incident được tạo trước mốc.
- Cách xử lý incident đang mở và ticket đang chờ.
- Thời điểm cập nhật service catalog, alert route, roster và access group.

Không để một khoảng thời gian mà cả hai nhóm đều nghĩ nhóm kia chịu trách nhiệm. Cũng không để hai nhóm cùng thực hiện thay đổi production mà không có một người điều phối và quyền quyết định rõ ràng.

## Bàn giao incident, backlog và công việc định kỳ

Ownership transfer phải xử lý trạng thái công việc đang diễn ra, không chỉ trạng thái service tại thời điểm bàn giao.

Với incident đang mở, ghi:

- Incident ID, severity và impact.
- Incident commander và current owner.
- Timeline, giả thuyết đã kiểm tra và bằng chứng.
- Mitigation đang áp dụng, risk và stop condition.
- Việc đang chờ, specialist/vendor đã liên hệ.
- Thời điểm cập nhật tiếp theo.
- Người nhận xác nhận ownership.

Với backlog và công việc định kỳ, ghi:

- Ticket ưu tiên cao và deadline.
- Known error và workaround.
- Change đã duyệt hoặc đang chờ.
- Maintenance, patch và upgrade sắp đến hạn.
- Backup/restore test, DR exercise và access review.
- Certificate/key rotation và license/contract renewal.
- Vulnerability remediation và security exception.
- Capacity action, quota request và cost concern.

Nhóm cũ cần chuyển cả nghĩa vụ chưa hoàn thành và bối cảnh quyết định, không chỉ chuyển danh sách ticket. Nhóm mới cần xác nhận thứ tự ưu tiên và năng lực nhận việc.

## Chuyển quyền truy cập và công cụ an toàn

Khi đổi nhóm sở hữu, quyền của nhóm mới phải sẵn sàng đúng thời điểm; quyền của nhóm cũ cần được thu hồi hoặc giảm theo phạm vi sau khi hết trách nhiệm.

Checklist:

- Cập nhật service catalog, team alias và ownership metadata.
- Cập nhật alert routing, paging schedule và escalation contact.
- Thêm nhóm mới vào dashboard, logs, traces và incident tooling theo least privilege.
- Cấp quyền deploy/operate thông qua pipeline hoặc JIT đúng scope.
- Xác nhận quyền truy cập cloud, Kubernetes, database, network và secret manager.
- Chuyển quyền quản lý repository, CI/CD, artifact registry và configuration.
- Cập nhật quyền quản lý backup, restore, DR và key rotation.
- Chuyển quyền quản lý vendor portal hoặc support case nếu cần.
- Kiểm tra automation, bot token, webhook và service account có owner mới.
- Thu hồi quyền không còn cần của nhóm cũ theo lịch đã phê duyệt.
- Xác minh effective permission và thử hành động được phép/bị từ chối.

Không chuyển secret bằng cách gửi qua email/chat hoặc chép vào tài liệu. Nếu service identity phải thay đổi, dùng quy trình rotation có overlap và validation để tránh downtime. Xác định rõ ai chịu trách nhiệm trong khoảng cả credential cũ và mới cùng tồn tại.

## Cập nhật hệ thống quản lý và định tuyến hỗ trợ

Một trong các lỗi phổ biến nhất là tài liệu ghi owner mới nhưng hệ thống vận hành vẫn gọi owner cũ.

Các nơi cần đồng bộ:

- Service catalog/CMDB và repository ownership metadata.
- Alert labels, notification routes và paging schedules.
- Incident management tool và support queue.
- Runbook links và dashboard annotations.
- CI/CD approval groups và deployment permissions.
- Change management, release approval và maintenance calendar.
- Vendor support contacts và contract owner.
- Access review, IAM groups và emergency contact tree.

Sau khi cập nhật, kiểm tra bằng một test page có kiểm soát hoặc diễn tập routing. Không chỉ xem tên nhóm trong giao diện; xác minh notification thực sự đến đúng người và escalation hoạt động khi primary không ACK.

## Mẫu ownership transfer record

Một record chuyển giao nên lưu phạm vi, người nhận, thời điểm và trạng thái chấp nhận:

~~~yaml
ownership_transfer:
  transfer_id: OTR-ORDERS-2026-004
  service: orders-api
  scope:
    environments: [production, staging]
    components:
      - orders-api
      - orders-worker
    exclusions:
      - shared-kubernetes-platform
  previous_owner:
    team: commerce-engineering
    accountable: previous-service-owner
  new_owner:
    team: order-reliability
    accountable: new-service-owner
  effective_at: "2026-12-15T09:00:00+07:00"
  support_model:
    coverage: 24x7
    primary_roster: orders-primary
    secondary_roster: orders-secondary
    escalation_policy: orders-escalation
  acceptance:
    status: accepted_with_conditions
    conditions:
      - action: complete_restore_exercise
        owner: order-reliability
        due: "2026-12-20"
      - action: revoke_previous_team_write_access
        owner: iam-operations
        due: "2026-12-16"
  open_work:
    incidents: []
    changes:
      - CHG-2026-118
    risks:
      - "Vendor payment latency has no automated failover"
  approvals:
    previous_owner: approved
    new_owner: approved
    business_owner: approved
~~~

Đây là mẫu minh họa. Không ghi thông tin xác thực hoặc dữ liệu cá nhân. Trường effective_at cần có timezone; scope phải nêu rõ thành phần bị loại trừ để không hiểu nhầm ownership của nền tảng dùng chung. Mỗi condition cần có owner và deadline thực tế; trạng thái accepted_with_conditions phải liên kết với risk acceptance khi policy yêu cầu.

## Ví dụ: chuyển ownership dịch vụ đơn hàng sang nhóm Reliability

Một ứng dụng orders-api ban đầu do Commerce Engineering xây dựng và trực. Tổ chức quyết định chuyển vận hành thường xuyên sang Order Reliability để Commerce Engineering tập trung phát triển tính năng.

### Phạm vi chuyển giao

- Order Reliability nhận primary/secondary on-call, dashboard, runbook, incident coordination và release operation theo policy.
- Commerce Engineering tiếp tục chịu trách nhiệm sửa business logic, API contract và lỗi code L3 trong thời gian hỗ trợ đã thỏa thuận.
- Platform team tiếp tục sở hữu Kubernetes cluster, network và shared observability.
- Database team sở hữu managed PostgreSQL engine; Order Reliability chịu trách nhiệm phối hợp với họ và kiểm tra SLI của service.
- Business owner chịu trách nhiệm chấp nhận rủi ro nghiệp vụ và ưu tiên khi checkout bị ảnh hưởng.

### Giai đoạn chuẩn bị

Commerce Engineering bàn giao architecture diagram, service dependency map, release pipeline, artifact digest policy, SLI/SLO, dashboard, alert inventory, runbook và known issue. Order Reliability xác nhận có quyền xem log/trace, nhận page, chạy thao tác được phê duyệt và gọi đúng specialist.

Hai nhóm thực hiện walkthrough về:

- Checkout flow và các failure mode đã biết.
- Payment provider timeout, retry budget và circuit breaker.
- Queue backlog và cách xử lý message bị kẹt.
- Database connection pool, replication lag và migration constraints.
- Rollback ứng dụng và giới hạn rollback khi schema đã thay đổi.

### Shadow và reverse shadow

Trong một tuần shadow, Order Reliability quan sát Commerce Engineering xử lý page và change. Trong reverse shadow, Order Reliability chủ trì một bài diễn tập payment degradation và một lần deploy canary ở staging; Commerce Engineering quan sát và hỗ trợ khi được gọi.

### Acceptance và hiệu lực

Nhóm mới chấp nhận ownership sau khi test page đến đúng roster, runbook thực hiện được, quyền JIT hoạt động và incident handover có xác nhận. Một restore exercise còn thiếu được ghi thành condition với owner và deadline. Hai nhóm thống nhất Order Reliability nhận primary responsibility từ thời điểm hiệu lực; Commerce Engineering giữ L3 escalation theo support agreement.

Sau mốc hiệu lực, alert route và service catalog được cập nhật, quyền write thường trực của nhóm cũ được thu hồi theo kế hoạch, còn quyền hỗ trợ L3 được cấp qua quy trình JIT. Incident đang mở tại thời điểm chuyển được chỉ định owner riêng trong transfer record.

## Xử lý khi nhóm sở hữu thay đổi đột ngột

Không phải mọi thay đổi tổ chức đều có đủ thời gian cho shadow period. Team có thể giải thể, nhà cung cấp kết thúc hợp đồng hoặc nhân sự chủ chốt rời đi đột ngột. Khi đó cần một quy trình continuity:

1. Chỉ định interim service owner có quyền quyết định.
2. Xác định danh sách service, dependency và nghĩa vụ đang không có owner.
3. Chuyển page và escalation đến một roster tạm thời đã xác nhận.
4. Bảo toàn quyền truy cập cần thiết; thu hồi tài khoản cá nhân không còn hợp lệ.
5. Kiểm kê secret, certificate, service account, automation và vendor portal.
6. Xác định incident, change, backup/restore và maintenance đang mở.
7. Ghi risk acceptance và giới hạn thay đổi cho đến khi nhóm mới sẵn sàng.
8. Tạo kế hoạch chuyển giao chi tiết và thời hạn kết thúc interim ownership.

Nếu chưa có nhóm đủ năng lực tiếp nhận, phải ghi rõ ai đang giữ trách nhiệm tạm thời và biện pháp giảm rủi ro. Không để service không owner chỉ vì sơ đồ tổ chức chưa được cập nhật.

## Theo dõi sau khi chuyển giao

Trong giai đoạn ổn định sau chuyển giao, theo dõi:

- Số page không ACK hoặc route sai.
- Incident được chuyển nhầm team hoặc không có owner.
- Thời gian triage và mitigation so với baseline.
- Số thao tác phải nhờ nhóm cũ vì thiếu quyền/tài liệu.
- Runbook không còn đúng hoặc dashboard link bị hỏng.
- Thay đổi production bị trì hoãn do approval/ownership mơ hồ.
- Backlog, known issue và action item quá hạn.
- Chất lượng phối hợp với vendor và shared platform teams.

Đặt một mốc review sau chuyển giao, ví dụ sau 2–4 tuần tùy criticality và tần suất thay đổi. Review phải kiểm tra dữ liệu thực tế và phản hồi của người trực. Nếu phát hiện lỗ hổng, cập nhật transfer record, giao owner và quyết định có cần kéo dài transition support hay không.

Không nên giữ nhóm cũ trong vai trò “hỗ trợ mọi thứ” vô thời hạn. Hãy ghi rõ phạm vi L3, thời hạn hỗ trợ, điều kiện gọi và cách kết thúc. Nếu nhóm mới liên tục phải nhờ nhóm cũ cho thao tác cơ bản, tiêu chí chấp nhận hoặc knowledge transfer đã chưa đầy đủ.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Service owner, technical owner và nhóm nhận hỗ trợ được định danh rõ.
- Ownership scope có service/component/environment và exclusions.
- RACI hoặc responsibility matrix có một accountable owner cho từng kết quả.
- Support model nêu coverage, giờ hỗ trợ, severity, ACK/response và escalation.
- Primary/secondary roster, fallback và contact tree đã được kiểm thử.
- Handover package đầy đủ và các link truy cập được bởi nhóm nhận.
- Architecture, dependency, SLI/SLO, dashboard, alert và runbook đã được walkthrough.
- Nhóm nhận đã thực hành các thao tác quan trọng và diễn tập incident.
- Quyền truy cập và automation identity được cấp đúng scope; quyền cũ có kế hoạch thu hồi.
- Incident, change, backlog, known issue, maintenance và vendor case đang mở được bàn giao.
- Ngày giờ hiệu lực, timezone, approver và người nhận được ghi trong transfer record.
- Shadow/reverse-shadow hoặc phương án tương đương đã hoàn tất.
- Acceptance status và các điều kiện còn lại có owner, deadline và risk acceptance.
- Service catalog, alert route, paging schedule, incident tool và access groups đã cập nhật.
- Interim ownership và continuity plan có sẵn khi nhóm cũ không thể hỗ trợ.
- Có mốc review sau chuyển giao và tiêu chí kết thúc transition support.

Nếu chưa xác định được ai chịu trách nhiệm nhận page, ai có quyền quyết định thay đổi hoặc ai chịu trách nhiệm cho dependency critical, ownership chưa rõ ràng. Nếu nhóm mới chưa có quyền hoặc chưa thực hành runbook, việc chuyển giao chưa đủ điều kiện được chấp nhận. ORR cần ghi rõ khoảng trống, impact, owner và điều kiện phải hoàn tất.

## Những sai lầm thường gặp

- **Coi gửi tài liệu là bàn giao:** nhóm nhận chưa chứng minh có thể vận hành.
- **Chuyển ownership chỉ bằng đổi team trong catalog:** alert, roster và quyền vẫn trỏ về nhóm cũ.
- **Không xác định accountable owner:** nhiều nhóm cùng tham gia nhưng không ai ra quyết định.
- **Mặc định Platform/Ops chịu mọi trách nhiệm:** lỗi ứng dụng và business logic không có owner.
- **Không chuyển incident đang mở:** incident bị mất ownership giữa hai nhóm.
- **Không kiểm tra link và quyền:** tài liệu tồn tại nhưng nhóm nhận không truy cập được.
- **Giữ quyền cũ vô thời hạn:** nhóm cũ vẫn có quyền production sau khi hết trách nhiệm.
- **Thu hồi quyền quá sớm:** nhóm mới chưa có quyền và dịch vụ không thể được hỗ trợ.
- **Không diễn tập escalation:** page vẫn đến roster cũ hoặc không ai ACK.
- **Accepted with conditions không có deadline:** action item trở thành khoản nợ không được xử lý.
- **Không có interim owner:** thay đổi tổ chức tạo ra service không người chịu trách nhiệm.
- **Không giới hạn transition support:** nhóm cũ bị giữ làm tuyến hỗ trợ không chính thức vô thời hạn.

## Duy trì ownership sau khi bàn giao

Service owner mới chịu trách nhiệm duy trì service record, SLI/SLO, support model và các nghĩa vụ vận hành. Team lead bảo đảm roster và nguồn lực; SRE/operations duy trì incident process, dashboard và runbook; IAM/security quản lý quyền và audit; platform/dependency owners duy trì ranh giới hỗ trợ; business owner xác nhận criticality và mức rủi ro chấp nhận.

Rà soát ownership khi tái cấu trúc team, thay đổi nhà cung cấp, thêm hoặc bỏ dependency, chuyển region, thay support hours hoặc thay mức criticality. Định kỳ xác minh owner trong service catalog có khớp với alert route, paging schedule, repository, deployment approval và vendor contact. Sau incident, kiểm tra có chậm trễ do ranh giới trách nhiệm hoặc thiếu quyền hay không và cập nhật RACI/support agreement.

Xác nhận trách nhiệm hỗ trợ sau bàn giao hoặc khi đổi nhóm sở hữu giúp bảo đảm dịch vụ luôn có người chịu trách nhiệm từ lúc tiếp nhận page đến khi giải quyết và cải tiến sau sự cố. Khi ownership scope, RACI, support model, handover evidence, quyền, lịch trực và thời điểm hiệu lực được thống nhất, tổ chức có thể chứng minh rằng việc chuyển giao đã sẵn sàng và không tạo ra khoảng trống vận hành trong production.
