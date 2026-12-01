# Tránh chuyển toàn bộ công việc vận hành ứng dụng sang nhóm nền tảng

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một nền tảng cung cấp portal, service catalog, template, CI/CD, môi trường runtime và công cụ quan sát, ranh giới trách nhiệm giữa nhóm nền tảng và nhóm phát triển ứng dụng cần được xác định rõ. Nếu ranh giới mơ hồ, mọi yêu cầu triển khai, cấu hình, xử lý cảnh báo và khắc phục sự cố có thể dồn về platform team. Nhóm này nhanh chóng trở thành một bộ phận vận hành tập trung, còn application team mất khả năng tự chủ đối với dịch vụ của mình.

Mô hình vận hành IDP hiệu quả phân chia trách nhiệm theo quyền kiểm soát và chuyên môn. Platform team sở hữu sản phẩm nền tảng, các capability dùng chung, đường đi chuẩn và độ tin cậy của chính nền tảng. Application team sở hữu hành vi, chất lượng, dữ liệu và vận hành của ứng dụng mà họ xây dựng. SRE, operations, security và các nhóm chuyên môn cung cấp năng lực, tiêu chuẩn và hỗ trợ theo phạm vi đã thống nhất. Tự phục vụ có nghĩa là đội ứng dụng có thể thực hiện công việc thông qua công cụ và guardrail chuẩn; nó không có nghĩa là platform team nhận toàn bộ trách nhiệm sau khi một service được tạo.

## Vì sao trách nhiệm vận hành dễ bị dồn về platform team?

Khi tổ chức bắt đầu xây IDP, platform team thường là nhóm hiểu rõ nhất về Kubernetes, cloud, pipeline, identity, networking và observability. Developer có thể chưa quen với các công cụ mới nên họ gửi yêu cầu qua chat hoặc ticket. Nếu platform team giải quyết mọi yêu cầu thủ công, hành vi đó tạo ra một vòng lặp:

1. Developer gặp vấn đề và chuyển ticket cho platform.
2. Platform engineer đăng nhập vào hệ thống, sửa cấu hình hoặc chạy lệnh thay developer.
3. Ứng dụng tiếp tục chạy nhưng owner không học được cách chẩn đoán hoặc xử lý.
4. Cùng vấn đề lặp lại ở service khác.
5. Platform team tăng nhân lực trực hỗ trợ nhưng không còn thời gian cải thiện nền tảng.

Kết quả là bottleneck chuyển từ đội vận hành cũ sang đội nền tảng. Self-service chỉ tồn tại ở bước tạo resource; các hoạt động deploy, quan sát, xử lý lỗi, scale và thay đổi cấu hình vẫn phụ thuộc vào người khác.

Một số nguyên nhân phổ biến:

- Ownership của service không rõ hoặc service catalog thiếu owner.
- Golden Path được hiểu như dịch vụ managed end-to-end dù phạm vi hỗ trợ chưa được công bố.
- Developer không có quyền hoặc công cụ để xem log, metric, deployment và trạng thái resource.
- Alert gửi về platform team dù chỉ phản ánh lỗi logic hoặc dependency của ứng dụng.
- Runbook chỉ có ở nhóm platform, không có hướng dẫn cho application team.
- Approval và exception được xử lý qua thao tác thủ công thay vì policy workflow.
- Không có support tier, giờ hỗ trợ hoặc tiêu chí escalation.
- Platform team nhận trách nhiệm về uptime ứng dụng nhưng không kiểm soát code, dữ liệu hoặc product decision.

## Nguyên tắc thiết kế operating model

### Platform là sản phẩm nội bộ

Platform team xây và vận hành một sản phẩm phục vụ developer. Nhóm này chịu trách nhiệm về trải nghiệm sử dụng, API/portal, template, automation, documentation, compatibility, security controls và reliability của các capability mà platform cung cấp.

Platform team cần hiểu developer là người dùng sản phẩm. Yêu cầu phổ biến nên được giải quyết bằng cải tiến API, template, workflow hoặc tài liệu để nhiều team cùng hưởng lợi. Yêu cầu đặc thù của một ứng dụng cần được đánh giá xem có thể trở thành capability dùng chung hay nên thuộc trách nhiệm của application team.

### Application team sở hữu ứng dụng từ đầu đến cuối

Team phát triển ứng dụng chịu trách nhiệm về:

- Code, dependency và cấu hình ứng dụng.
- Hành vi nghiệp vụ, API contract và dữ liệu.
- Kiểm thử, phát hành và tương thích phiên bản.
- SLO/SLI của ứng dụng và trải nghiệm người dùng cuối.
- Dashboard, alert và runbook ở cấp ứng dụng.
- Capacity request, autoscaling behavior và cost của workload.
- Incident do code, config, dependency hoặc data của ứng dụng.
- Backup, restore và retention của dữ liệu ứng dụng theo policy.
- Vá lỗi dependency, xử lý vulnerability và deprecation.
- Ownership, on-call và vòng đời service.

IDP làm cho các trách nhiệm này dễ thực hiện hơn bằng template, automation, policy và self-service. Việc platform team cung cấp Kubernetes cluster hoặc deployment pipeline không tự động chuyển quyền sở hữu ứng dụng sang platform.

### Platform team sở hữu lớp nền tảng

Platform team chịu trách nhiệm về capability mà họ trực tiếp cung cấp và vận hành:

- Developer portal, service catalog và self-service API.
- Golden Path, template, scaffolding và tài liệu chuẩn.
- Control plane, orchestration và provisioning workflow.
- Adapter và integration do platform quản lý.
- Shared runtime, cluster control plane hoặc managed platform service theo service boundary đã công bố.
- CI/CD platform, runner fleet và artifact service nếu nằm trong phạm vi platform.
- Shared identity integration, secret delivery mechanism và policy enforcement point.
- Platform-level observability, status page và incident communication.
- Compatibility, upgrade path, deprecation và release của platform capability.
- Platform SLO, capacity, security posture và cost-to-serve.

Nếu platform team vận hành shared Kubernetes cluster, họ chịu trách nhiệm về cluster health, node lifecycle, control plane, admission policy và shared networking theo hợp đồng dịch vụ. Application team vẫn chịu trách nhiệm về request/limit, readiness, workload configuration, application SLO, data correctness và xử lý lỗi trong code.

### Chia sẻ trách nhiệm theo quyền kiểm soát

Một nguyên tắc thực tế là đội nào có khả năng quan sát và thay đổi thành phần nào thì phải có trách nhiệm chính với thành phần đó. Trách nhiệm không thể chuyển bằng cách chuyển ticket nếu đội nhận không có quyền truy cập, quyền quyết định hoặc kiến thức để khắc phục.

Khi sự cố đi qua nhiều lớp, các nhóm phối hợp theo một incident process chung. Phối hợp không có nghĩa một nhóm phải sở hữu mọi phần của hệ thống.

## Ranh giới trách nhiệm giữa các nhóm

Bảng sau là mẫu khởi đầu. Tổ chức cần điều chỉnh theo topology, hợp đồng dịch vụ và mức độ quản lý của từng capability.

| Hoạt động | Application team | Platform team | SRE/Operations | Security |
| --- | --- | --- | --- | --- |
| Code và business logic | Accountable | Consulted | Informed | Consulted |
| Application tests | Accountable | Cung cấp test integration nếu thuộc platform | Consulted | Cung cấp security test standard |
| Service template | Chọn và phản hồi | Accountable | Consulted | Consulted |
| CI/CD platform | Dùng và cấu hình pipeline của service | Accountable cho shared runner/orchestrator | Consulted | Định nghĩa control liên quan |
| Application deployment config | Accountable | Cung cấp interface và guardrail | Consulted | Consulted |
| Shared cluster/control plane | Tuân thủ quota và workload contract | Accountable nếu platform sở hữu | Hỗ trợ theo operating agreement | Định nghĩa baseline |
| Application SLO | Accountable | Cung cấp telemetry capability | Hỗ trợ phương pháp/SLO review | Informed |
| Platform SLO | Informed | Accountable | Hỗ trợ reliability practice | Informed |
| Application alert/runbook | Accountable | Cung cấp integration và convention | Consulted | Informed |
| Platform alert/runbook | Informed | Accountable | Hỗ trợ incident practice | Informed |
| Application incident | Incident owner theo service | Hỗ trợ nếu platform dependency liên quan | Điều phối khi cần | Tham gia nếu có security impact |
| Platform incident | Cung cấp impact và phối hợp | Incident owner cho platform | Hỗ trợ/điều phối theo severity | Tham gia khi liên quan |
| Data backup/restore | Accountable cho data policy và test restore | Cung cấp storage capability nếu có | Hỗ trợ theo hợp đồng | Định nghĩa retention/control |
| Shared infrastructure backup | Tuân thủ contract | Accountable nếu thuộc platform | Có thể vận hành theo phân công | Consulted |
| Vulnerability trong app dependency | Accountable remediation | Cung cấp scanner và policy workflow | Informed | Định nghĩa policy/exception |
| Vulnerability trong platform component | Informed | Accountable remediation | Hỗ trợ change/patch | Theo dõi risk |
| Access request | Owner xác nhận nhu cầu | Vận hành self-service workflow nếu thuộc platform | Informed | Định nghĩa policy |
| Cost của workload | Accountable theo service/team | Cung cấp usage/cost data | Consulted | Informed |
| Cost của shared platform | Informed | Accountable | Consulted | Informed |

Accountable ở đây nghĩa là chịu trách nhiệm cuối cùng cho kết quả trong phạm vi được giao. Consulted tham gia tư vấn hoặc review; Informed được cập nhật. Tránh để cùng một hoạt động có nhiều accountable mà không có người ra quyết định cuối cùng.

## Xác định service boundary và hợp đồng hỗ trợ

Mỗi capability của IDP nên có một service boundary được công bố. Boundary mô tả platform cung cấp gì, application team phải làm gì và cách hai bên phối hợp khi có vấn đề.

Một service contract tối thiểu cần nêu:

- Capability và use case được hỗ trợ.
- Interface: portal, API, CLI, event hoặc template.
- Owner và kênh liên hệ.
- SLO hoặc expectation về availability/latency.
- Support hours và severity definitions.
- Trách nhiệm vận hành của platform và consumer.
- Quota, capacity limit và fair-use rule.
- Security boundary và permission model.
- Data handling, retention và backup responsibility.
- Versioning, compatibility và deprecation policy.
- Escalation path và incident communication.
- Những gì không nằm trong phạm vi hỗ trợ.

Ví dụ, capability Kubernetes namespace có thể cam kết tạo namespace, gắn quota, policy và identity integration trong một khoảng thời gian mục tiêu. Nó không mặc nhiên cam kết platform team sẽ sửa mọi lỗi pod, tối ưu query hoặc xử lý memory leak trong ứng dụng của consumer.

### Support tier cần mô tả rõ

| Tier | Hình thức | Trách nhiệm platform |
| --- | --- | --- |
| Self-service | Portal, API, docs, runbook, diagnostics | Duy trì workflow và tài liệu; sửa lỗi platform |
| Guided | Office hours, onboarding session, clinic | Hướng dẫn team học cách dùng capability |
| Standard support | Ticket với SLA/response target đã công bố | Xử lý lỗi thuộc platform boundary, điều phối đúng owner |
| Incident support | Kênh incident theo severity | Khôi phục capability platform và phối hợp khi dependency chung bị ảnh hưởng |
| Managed service (nếu có) | Platform vận hành một capability theo hợp đồng riêng | Chịu thêm trách nhiệm cụ thể đã ghi trong service contract |

Không nên dùng nhãn managed service nếu chưa xác định rõ phạm vi, support coverage, SLO, data responsibility và cost model. Nếu một database được cung cấp dưới dạng managed database platform, contract có thể bao gồm patching engine hoặc backup infrastructure; application team vẫn cần sở hữu schema, query behavior, data lifecycle và restore validation theo nghiệp vụ.

## Golden Path không phải là chuyển giao ownership

Golden Path là đường đi đã được kiểm chứng để team tạo, kiểm thử, phát hành và vận hành một loại service. Nó cung cấp default an toàn, automation và tài liệu để giảm quyết định lặp lại.

Một Golden Path nên gồm:

- Template repository và cấu trúc code khởi đầu.
- CI workflow và security checks.
- Infrastructure/resource profile.
- Logging, metrics, tracing và alert conventions.
- Secret/config integration.
- Deployment strategy và rollback mechanism.
- Service catalog metadata và ownership.
- SLO starter, dashboard và runbook mẫu.
- Upgrade path và cách tùy biến trong phạm vi được hỗ trợ.

Application team chọn và sử dụng Golden Path vẫn sở hữu service được tạo ra. Platform team sở hữu chất lượng template, compatibility, automation và support cho capability nền tảng.

### Quy định extension point và escape hatch

Template nên cho phép tùy biến có kiểm soát:

- Tham số được hỗ trợ và validation.
- Extension point có contract và test.
- Cấu hình override có owner và audit.
- Policy bắt buộc không thể bị bỏ qua bằng một tham số thông thường.
- Escape hatch cho use case đặc biệt với review, owner và expiry.

Nếu team rời Golden Path, họ cần hiểu phần nào vẫn được platform hỗ trợ và phần nào trở thành trách nhiệm riêng. Escape hatch không nên đồng nghĩa với việc platform team phải bảo trì mọi cấu hình tùy biến vô thời hạn.

## Phân chia trách nhiệm theo vòng đời ứng dụng

### Design

Application team xác định domain, data classification, dependency, availability target, capacity need và security requirement. Platform team cung cấp reference architecture, catalog capability, template và policy guardrail. Security/SRE tư vấn cho hệ thống có rủi ro hoặc criticality cao.

### Build

Application team chịu trách nhiệm source, dependency, test và chất lượng artifact. Platform team chịu trách nhiệm build service, runner, artifact registry và pipeline template trong phạm vi cung cấp. Security định nghĩa scanning policy và exception process.

### Ship

Application team sở hữu release readiness, migration plan, application config và quyết định phát hành theo policy. Platform team đảm bảo deployment mechanism, rollout control, environment integration và platform-level release safety.

### Run

Application team theo dõi application SLI, xử lý lỗi nghiệp vụ, dependency, memory leak, query, scaling signal và incident của service. Platform team theo dõi health của shared platform, cluster, control plane, adapter và các capability do mình vận hành. SRE hỗ trợ reliability review, capacity planning và incident practice theo mô hình tổ chức.

### Improve

Application team cải thiện code, test, architecture, performance và runbook của service. Platform team cải thiện self-service, automation, DX, reliability, cost-to-serve và khả năng mở rộng của platform product.

### Retire

Application team xác nhận service không còn consumer, dữ liệu đã được lưu trữ hoặc xóa theo policy, dependency đã được chuyển và owner chấp thuận decommission. Platform team cung cấp workflow decommission, cleanup resource và cập nhật catalog. Security/Compliance xác nhận retention hoặc audit requirement khi cần.

~~~mermaid
flowchart LR
    D[Design] --> B[Build]
    B --> S[Ship]
    S --> R[Run]
    R --> I[Improve]
    I --> D
    R --> X[Retire]
    subgraph Application team
      D
      B
      S
      R
      I
      X
    end
    subgraph Platform product
      P1[Templates and self-service]
      P2[Shared runtime and integrations]
      P3[Platform SLO and support]
    end
    P1 -. enables .-> D
    P1 -. enables .-> B
    P2 -. enables .-> S
    P2 -. enables .-> R
    P3 -. supports .-> R
~~~

Sơ đồ thể hiện application team duy trì ownership xuyên suốt vòng đời, còn platform product cung cấp capability và hỗ trợ ở các điểm tích hợp.

## Thiết kế mô hình hỗ trợ mà không tạo ticket bottleneck

Support model tốt giúp developer tự chẩn đoán trước, đồng thời có đường escalation rõ khi lỗi thuộc platform hoặc vượt khả năng của team.

### Cấp 0: self-service information

Portal nên cung cấp:

- Hướng dẫn theo loại journey.
- Trạng thái operation và lịch sử thay đổi.
- Lỗi validation có nguyên nhân và cách sửa.
- Link đến log, event, dashboard và trace phù hợp.
- Runbook theo role.
- Ownership và escalation contact.
- Status page cho platform dependency.

### Cấp 1: developer team

Application team kiểm tra:

- Code/config gần đây.
- Deployment status và application health.
- Logs, metrics, traces và dependency.
- Resource quota và actual usage.
- Secret/config reference và quyền của workload.
- Runbook và known issue.

### Cấp 2: platform support

Platform team tiếp nhận khi evidence cho thấy lỗi thuộc platform API, template, adapter, control plane, shared runtime hoặc shared integration. Ticket cần có journey/operation ID, timestamp, service ID, environment, error code và diagnostic link để giảm thời gian hỏi lại.

### Cấp 3: specialist escalation

Security, network, database, cloud provider hoặc SRE specialist tham gia khi issue nằm trong phạm vi chuyên môn tương ứng. Cần xác định incident lead và owner action để tránh nhiều nhóm cùng chờ nhau.

Không nên yêu cầu developer tự xử lý sự cố của platform control plane. Ngược lại, không chuyển mọi application error về platform chỉ vì deployment được thực hiện qua IDP.

## On-call và incident ownership

On-call phải đi theo service ownership và phạm vi có thể kiểm soát. Application team nên có người chịu trách nhiệm phản ứng với alert của ứng dụng theo criticality và support model. Platform team có on-call cho capability nền tảng mà họ sở hữu.

### Phân loại alert

| Alert | Owner chính | Ví dụ |
| --- | --- | --- |
| Application symptom | Application team | Tỷ lệ HTTP 5xx, business transaction failure, queue backlog riêng service |
| Platform symptom | Platform team | Provisioning API unavailable, runner fleet down, control plane latency |
| Shared dependency | Owner của dependency, phối hợp consumer | Cluster networking, shared database, identity provider |
| Security event | Security incident process và affected owner | Credential compromise, policy bypass, suspicious access |
| Capacity signal | Owner của lớp gây nghẽn | App saturation thuộc app team; shared node pool exhaustion thuộc platform |

Một metric có thể có nhiều consumer. Ví dụ cluster CPU saturation cần platform theo dõi capacity của node pool, trong khi application team theo dõi CPU throttling của workload. Alert nên gửi tới owner có khả năng hành động tương ứng.

### Incident phối hợp

Khi lỗi đi qua nhiều lớp:

1. Incident được mở với severity và impact rõ.
2. Chỉ định incident commander hoặc incident lead.
3. Xác định symptom, affected service, environment và thời điểm bắt đầu.
4. Application owner kiểm tra hành vi ứng dụng; platform owner kiểm tra shared capability.
5. Chia workstream theo component owner, giữ một timeline chung.
6. Chọn mitigation có blast radius thấp và rollback rõ.
7. Khôi phục dịch vụ, xác minh SLI và thông báo stakeholder.
8. Tổ chức post-incident review và giao action cho owner phù hợp.

Post-incident review không nhằm tìm người để đổ lỗi. Mục tiêu là sửa lỗi thiết kế, thiếu telemetry, runbook hoặc ranh giới trách nhiệm khiến incident kéo dài.

### Khi nào platform team phải tham gia incident ứng dụng?

Platform team tham gia khi:

- Có bằng chứng shared platform hoặc adapter gây ra impact.
- Nhiều service bị ảnh hưởng bởi cùng capability.
- Application team không thể tiếp tục vì platform control plane hoặc runtime không hoạt động.
- Cần thay đổi shared configuration hoặc policy do platform sở hữu.
- Incident cần specialist knowledge của platform để giảm impact.

Platform team không cần trở thành primary owner cho lỗi business logic, application dependency hoặc data correctness nếu các thành phần đó thuộc application team. Họ vẫn có thể hỗ trợ bằng cách cung cấp telemetry, platform diagnostics hoặc phối hợp incident.

## Guardrail, policy và exception

Guardrail giúp application team tự chủ trong phạm vi an toàn. Policy nên được thực thi tự động ở thời điểm thích hợp:

- Template validation khi tạo service.
- Resource quota khi provision.
- Security policy khi build và deploy.
- Identity/authorization tại API và runtime.
- Cost limit và budget alert.
- Required ownership và metadata trong service catalog.
- SLO/alert baseline cho service quan trọng.
- Decommission policy và data retention.

Platform team sở hữu policy enforcement mechanism nếu nằm trong platform; policy owner có thể là security, architecture hoặc governance function. Application team chịu trách nhiệm cấu hình service đáp ứng policy và xử lý exception của service.

### Exception có vòng đời

Exception cần:

- Service và owner chịu tác động.
- Policy/control được xin ngoại lệ.
- Lý do và risk assessment.
- Compensating control nếu có.
- Người có quyền phê duyệt.
- Ngày hết hạn.
- Kế hoạch khắc phục hoặc gia hạn có review.
- Audit record và thông báo.

Platform engineer không nên tự ý cấp ngoại lệ cho policy thuộc quyền security chỉ để unblock một deployment. Workflow IDP có thể giúp gửi request, thu thập evidence và áp dụng quyết định đã được phê duyệt.

## Service catalog là nguồn ownership

Service catalog không chỉ là danh sách repository. Nó cần là nơi tra cứu owner, dependency, runtime, lifecycle và support boundary của từng service.

Metadata tối thiểu:

- Service ID và tên service.
- Owner team và contact.
- Business criticality hoặc tier.
- Repository và artifact reference.
- Runtime, environment và deployment target.
- Dependency nội bộ và bên ngoài.
- SLO/dashboard/alert/runbook links.
- Data classification và backup/retention profile.
- Cost center hoặc billing owner.
- Golden Path/template version.
- On-call route và escalation path.
- Lifecycle state: proposed, active, deprecated hoặc retired.

Khi thiếu owner, IDP nên chặn hoặc yêu cầu hoàn tất metadata trước khi tạo production service. Không nên mặc định platform team là owner chỉ vì service được tạo bằng platform template.

### Ownership phải được cập nhật

Team có thể đổi tên, chuyển service hoặc ngừng hoạt động. Cần quy trình transfer ownership với xác nhận của team cũ/mới, cập nhật catalog, on-call, access, cost allocation và dependency contact. Service không có owner cần được đánh dấu orphan và có quy trình remediation rõ.

## Năng lực vận hành cần cung cấp cho application team

Để không chuyển mọi thao tác về platform, IDP cần cung cấp capability đủ tốt:

| Capability | Năng lực self-service | Trách nhiệm vẫn thuộc application team |
| --- | --- | --- |
| Observability | Dashboard, logs, traces, alert templates | Diễn giải application behavior và sửa code |
| Deployment | Pipeline, rollout, rollback mechanism | Release decision, config và validation |
| Runtime | Namespace, quota, autoscaling primitives | Resource requests, limits và workload behavior |
| Secrets | Secret reference, rotation mechanism, access policy | Chọn secret cần dùng và bảo vệ ứng dụng khỏi lộ secret |
| Database | Provision profile, connection metadata, backup capability theo contract | Schema, query, data lifecycle và restore validation |
| Security | Scanner, policy feedback, identity integration | Sửa vulnerability trong code/dependency và xử lý app risk |
| Cost | Usage dashboard, budget alert và allocation metadata | Right-size workload và chịu trách nhiệm usage của service |
| Incident | Correlation ID, diagnostics, status và runbook framework | Primary response cho application symptom |
| Decommission | Workflow cleanup và resource inventory | Xác nhận consumer/data đã được xử lý |

Self-service cần có cả khả năng quan sát và hành động. Một portal chỉ có nút Create nhưng không cho xem operation status, logs, quota hoặc lỗi provider sẽ khiến developer phải hỏi platform team ở bước tiếp theo.

## Đo mức độ phụ thuộc vào platform team

Không thể đánh giá operating model chỉ bằng số lượng service được tạo. Cần đo developer có tự hoàn tất và vận hành service hay không.

### Chỉ số về ownership và self-service

- Self-service completion rate.
- First-pass success rate.
- Tỷ lệ journey cần platform engineer can thiệp.
- Số ticket platform trên mỗi 100 journey.
- Human minutes trên mỗi service onboarding.
- Tỷ lệ service có owner, runbook, dashboard và on-call.
- Tỷ lệ incident có primary owner được xác định.
- Tỷ lệ application alert được route đúng team.

### Chỉ số về platform product

- Availability và latency của portal/API/control plane.
- Provisioning success rate và time to ready.
- Golden Path adoption và upgrade success.
- Adapter error rate và reconciliation drift.
- Platform toil và time spent on manual request.
- Số capability có service contract và SLO.
- Developer satisfaction và feedback themes.

### Chỉ số về application operations

- Application SLO attainment.
- Mean time to detect và restore theo service.
- Change failure rate và rollback success.
- Alert noise và actionable alert ratio.
- Incident recurrence và post-incident action completion.
- Cost per service và capacity efficiency.

Một tín hiệu cảnh báo operating model là platform ticket tăng theo số service gần tuyến tính. Điều đó có thể cho thấy self-service chưa bao phủ các bước quan trọng hoặc ownership chưa được chuyển giao đúng. Cần phân tích ticket type trước khi tăng nhân sự hỗ trợ.

## Phân tích ví dụ: deployment thất bại

Một team tạo service từ Golden Path và deploy phiên bản mới. Deployment bị lỗi readiness probe.

**Cách phân chia trách nhiệm phù hợp:**

1. Developer xem deployment status và event trong portal.
2. Application team kiểm tra endpoint health, startup time, config, dependency và probe path.
3. Nếu pod không được schedule do namespace quota hoặc node pool lỗi, platform team kiểm tra shared runtime và quota enforcement.
4. Nếu pipeline không gửi đúng manifest hoặc deployment controller lỗi, platform team xử lý adapter/pipeline.
5. Nếu image khởi động nhưng crash do code hoặc secret/config của service, application team khắc phục.
6. Sau khi sửa, application team phát hành lại và xác minh application SLI.
7. Platform team cải thiện error message hoặc template nếu lỗi phổ biến có thể được ngăn ngừa ở Golden Path.

~~~mermaid
flowchart TD
    A[Deployment fails] --> B[Collect operation ID and diagnostics]
    B --> C{Where is the failure?}
    C -->|Application code/config| D[Application team investigates and fixes]
    C -->|Platform API/adapter| E[Platform team investigates and fixes]
    C -->|Shared runtime/network| F[Platform or infrastructure owner]
    C -->|Security policy| G[Security policy owner with service team]
    D --> H[Application team redeploys and validates SLI]
    E --> I[Platform restores capability and updates platform]
    F --> J[Shared incident coordination]
    G --> K[Approve remediation or time-bound exception]
    I --> J
    J --> H
    K --> H
~~~

Nếu platform team chỉ nhận ticket và tự sửa readiness probe cho developer, lỗi được giải quyết một lần nhưng ownership không được củng cố. Nếu portal cung cấp event, log, probe guidance và runbook, application team có thể xử lý vấn đề tương tự trong tương lai.

## Mô hình trách nhiệm khi platform cung cấp managed capability

Một số capability có thể được vận hành như managed service. Ví dụ, platform team có thể cung cấp managed database hoặc managed message broker. Điều này mở rộng trách nhiệm platform nhưng vẫn cần contract.

Ví dụ với managed database:

| Công việc | Platform/provider | Application team |
| --- | --- | --- |
| Provision database instance | Vận hành provisioning và lifecycle theo profile | Chọn profile và cung cấp yêu cầu |
| Engine patching | Theo contract đã công bố | Kiểm thử tương thích ứng dụng |
| Instance availability | Theo SLO của managed capability | Theo dõi application behavior |
| Backup mechanism | Cấu hình và vận hành backup platform | Xác định RPO/RTO nghiệp vụ và kiểm tra restore |
| Schema migration | Cung cấp kết nối và automation nếu có | Sở hữu migration và compatibility |
| Query performance | Cung cấp metric hạ tầng | Tối ưu query/index và connection behavior |
| Data retention | Cung cấp policy/control | Xác định lifecycle và compliance nhu cầu dữ liệu |
| Incident | Xử lý lỗi database platform | Xử lý lỗi query, schema hoặc application usage |

Tên managed không có nghĩa mọi trách nhiệm được chuyển giao. Contract cần nêu rõ backup có bao gồm restore test hay không, ai thực hiện failover, ai quyết định maintenance window và ai thông báo người dùng cuối.

## Chuyển đổi từ mô hình ticket sang product operating model

Không thể chuyển ownership chỉ bằng một thông báo. Cần triển khai từng bước:

1. **Inventory service:** xác định service, owner, criticality, runtime và support dependency.
2. **Phân loại ticket:** tách platform defect, application issue, how-to, access request và policy exception.
3. **Định nghĩa service boundary:** viết contract cho các capability có nhiều consumer.
4. **Bổ sung self-service diagnostics:** operation status, logs, metrics, quota, event và error guidance.
5. **Chuẩn hóa ownership metadata:** yêu cầu owner, runbook, dashboard và on-call route.
6. **Đưa Golden Path vào sử dụng:** cung cấp template, pipeline, deployment và observability baseline.
7. **Thiết lập support tier:** docs, office hours, ticket, incident và specialist escalation.
8. **Đào tạo application team:** hướng dẫn vận hành service, incident, cost và security.
9. **Đo manual intervention:** ghi loại công việc và effort để tìm toil có thể tự động hóa.
10. **Giảm ticket lặp lại:** chuyển câu hỏi phổ biến thành docs, diagnostics hoặc product feature.
11. **Chuyển alert về owner:** đảm bảo application alert đến application team và platform alert đến platform on-call.
12. **Review định kỳ:** điều chỉnh boundary, SLO, support coverage và exception theo dữ liệu.

Giai đoạn đầu có thể cần platform team đồng hành sát với một số team pilot. Mục tiêu của giai đoạn này là xây năng lực và tài liệu để application team tự chủ hơn, không tạo một dịch vụ hỗ trợ thủ công lâu dài.

## Anti-pattern cần tránh

- **Platform team là đội vận hành mọi ứng dụng:** không đủ quyền kiểm soát code và product decision nhưng phải chịu mọi sự cố.
- **Ticket-driven platform:** mọi yêu cầu phải qua con người dù có thể tự phục vụ.
- **Golden Path như managed service không có contract:** developer kỳ vọng platform xử lý cả business issue.
- **Không có service owner:** alert và incident không biết gửi cho ai.
- **Platform on-call nhận mọi alert:** tạo noise và trì hoãn người có khả năng sửa lỗi.
- **Handoff nhiều tầng:** mỗi nhóm chỉ chuyển ticket thay vì cùng điều tra theo component ownership.
- **Guardrail thủ công:** policy được review bằng chat và thao tác không audit.
- **Portal chỉ có nút tạo:** thiếu trạng thái, diagnostics, runbook và khả năng self-service sau provisioning.
- **Escape hatch không giới hạn:** platform team phải bảo trì vô thời hạn mọi cấu hình riêng.
- **Không đo toil:** support effort tăng nhưng được coi là công việc bình thường.
- **Managed service mơ hồ:** không biết ai chịu trách nhiệm backup, restore, patching hoặc data correctness.
- **Tối ưu số lượng service:** số service tăng nhưng application team không thể vận hành chúng.

## Checklist thiết kế operating model

1. Mỗi service có application owner và contact/on-call rõ ràng chưa?
2. Platform team có service catalog và service contract cho capability chính không?
3. Trách nhiệm application team và platform team có được mô tả theo design/build/ship/run/retire không?
4. Golden Path có nói rõ capability được hỗ trợ và phần application team phải sở hữu không?
5. Developer có thể xem operation status, event, log, metric và lỗi liên quan không?
6. Application team có quyền truy cập diagnostics cần thiết trong security boundary không?
7. Application alert có route đến application owner không?
8. Platform alert có route đến platform on-call không?
9. Có incident commander/escalation path cho shared dependency không?
10. Support tier, support hours và severity expectation đã được công bố chưa?
11. Có runbook cho application symptom và platform symptom không?
12. Exception có owner, approval, expiry và audit không?
13. Managed capability có contract về SLO, backup, restore, patching và support không?
14. Service catalog có dependency, cost owner, data classification và lifecycle không?
15. Có quy trình transfer ownership và xử lý orphan service không?
16. Có đo self-service completion, human intervention và support ticket rate không?
17. Có phân biệt application SLO với platform SLO không?
18. Platform team có thời gian cải thiện sản phẩm thay vì chỉ xử lý request không?
19. Application team được đào tạo để deploy, quan sát và xử lý incident của service không?
20. Có review định kỳ để phát hiện trách nhiệm đang bị dồn về platform không?

## Kết luận

Tránh chuyển toàn bộ công việc vận hành ứng dụng sang nhóm nền tảng bằng cách thiết kế ownership theo service boundary và quyền kiểm soát. Application team sở hữu ứng dụng, dữ liệu, application SLO, release và incident của service. Platform team sở hữu IDP như một sản phẩm nội bộ, gồm self-service capability, Golden Path, control plane, shared runtime và platform SLO. SRE, operations và security hỗ trợ theo phạm vi chuyên môn và policy đã thống nhất.

Golden Path, portal và automation cần giúp application team tự thực hiện công việc vận hành thường ngày, đồng thời làm rõ lúc nào cần platform support. Service contract, service catalog, support tier, on-call routing, incident process và metrics tạo nên cơ chế phối hợp có thể mở rộng. Khi platform team giảm được ticket lặp lại và application team có thể chịu trách nhiệm cho service của mình, IDP vừa tăng tốc độ phát triển vừa giữ được khả năng vận hành bền vững.
