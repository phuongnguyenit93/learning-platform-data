# Phân định trách nhiệm giữa nhóm nền tảng, nhóm hạ tầng và nhóm ứng dụng

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để sản phẩm này vận hành ổn định, cần có sự phối hợp giữa ba nhóm chính: nhóm nền tảng xây dựng và cung cấp năng lực self-service; nhóm hạ tầng quản lý các nền tảng kỹ thuật dùng chung; nhóm ứng dụng phát triển và chịu trách nhiệm về dịch vụ nghiệp vụ.

Nếu ranh giới trách nhiệm không rõ, công việc dễ bị đẩy qua lại. Nhóm ứng dụng có thể cho rằng mọi vấn đề runtime thuộc nhóm hạ tầng; nhóm hạ tầng có thể cho rằng cấu hình workload là trách nhiệm của ứng dụng; nhóm nền tảng có thể bị biến thành đội tiếp nhận mọi yêu cầu thủ công. Khi xảy ra sự cố, không rõ ai quyết định, ai thực hiện và ai phải thông báo. Ngược lại, nếu mỗi nhóm chỉ tối ưu phần việc riêng, các điểm giao nhau như identity, network, deployment, observability và incident response có thể bị bỏ trống.

Operating model cần xác định rõ mục tiêu, quyền quyết định, trách nhiệm vận hành, giao diện phối hợp và cơ chế giải quyết xung đột. Nhóm nền tảng chịu trách nhiệm về trải nghiệm và năng lực của sản phẩm IDP; nhóm hạ tầng chịu trách nhiệm về nền tảng tài nguyên và các dịch vụ hạ tầng dùng chung; nhóm ứng dụng chịu trách nhiệm về mã nguồn, cấu hình và kết quả vận hành của service mình. Các nhóm cùng chịu trách nhiệm về độ tin cậy toàn hệ thống theo những hợp đồng đã thống nhất.

## 1. Ba nhóm và mục tiêu chính

### Nhóm nền tảng (Platform Team)

Nhóm nền tảng xây dựng IDP như một sản phẩm nội bộ. Người dùng trực tiếp của nhóm là developer, service owner và các team kỹ thuật sử dụng self-service capabilities.

Trách nhiệm chính:

- Xác định nhu cầu developer và ưu tiên product roadmap.
- Phát triển portal, service catalog, API, CLI và workflow tự phục vụ.
- Duy trì project templates, golden paths và capability packages.
- Chuẩn hóa quy trình tạo service, provision, deploy và vận hành.
- Tích hợp các dịch vụ hạ tầng vào trải nghiệm self-service.
- Xây dựng policy guardrails, authorization integration và audit.
- Cung cấp tài liệu, hướng dẫn, ví dụ và hỗ trợ onboarding.
- Đo adoption, developer experience, reliability và hiệu quả của IDP.

Nhóm nền tảng không sở hữu logic nghiệp vụ của mọi ứng dụng và không thay thế nhóm hạ tầng trong việc vận hành mọi tài nguyên nền tảng. Nhóm chịu trách nhiệm biến năng lực kỹ thuật thành giao diện và workflow nhất quán, có thể tự phục vụ.

### Nhóm hạ tầng (Infrastructure Team)

Nhóm hạ tầng cung cấp và vận hành các nền tảng kỹ thuật mà IDP và ứng dụng dựa vào, chẳng hạn compute, network, storage, Kubernetes, cloud landing zone, DNS, load balancer và các dịch vụ nền tảng dùng chung.

Trách nhiệm chính:

- Thiết kế kiến trúc hạ tầng, network và môi trường cloud.
- Quản lý cluster, node pool, storage, backup và connectivity.
- Duy trì capacity, quota provider và khả năng mở rộng.
- Quản lý baseline bảo mật ở tầng hạ tầng.
- Cung cấp API, module IaC hoặc service contract cho platform team.
- Vận hành hạ tầng dùng chung, patching, upgrade và disaster recovery.
- Theo dõi health, capacity, cost và reliability của hạ tầng.
- Xử lý incident ở tầng provider, network, cluster và shared infrastructure.

Nhóm hạ tầng cần cung cấp năng lực theo contract có thể tiêu thụ được. Nếu mỗi yêu cầu đều phải trao đổi thủ công, IDP khó đạt mục tiêu self-service. Infrastructure team cũng cần làm việc với platform team để biến các primitive kỹ thuật thành profile, quota và workflow có guardrail.

### Nhóm ứng dụng (Application Team)

Nhóm ứng dụng sở hữu service hoặc sản phẩm nghiệp vụ được xây dựng và triển khai thông qua IDP. Nhóm hiểu hành vi, dữ liệu, dependency và yêu cầu của người dùng cuối.

Trách nhiệm chính:

- Phát triển, kiểm thử và phát hành mã nguồn ứng dụng.
- Quản lý cấu hình, dependency và schema thuộc service.
- Xác định SLO, criticality, data classification và owner.
- Chọn platform package/profile phù hợp với workload.
- Duy trì health check, telemetry, alert và runbook của service.
- Xử lý lỗi ứng dụng, performance và incident thuộc phạm vi service.
- Quản lý migration, backup/restore ở tầng dữ liệu theo hợp đồng.
- Theo dõi chi phí và capacity của service; thực hiện rightsizing.
- Giữ service tuân thủ các policy của tổ chức và platform.

Nhóm ứng dụng không phải tự quản lý mọi chi tiết của cloud provider hoặc cluster control plane. Nhóm cần hiểu contract mà nền tảng cung cấp, cấu hình service theo contract và chủ động vận hành phần thuộc quyền sở hữu của mình.

## 2. Phân biệt ownership theo lớp kỹ thuật

Một cách hữu ích để tránh khoảng trống là xác định ownership theo lớp:

| Lớp | Owner chính | Trách nhiệm điển hình |
|---|---|---|
| Developer experience và IDP product | Platform team | Portal, catalog, API, templates, workflows |
| Cloud landing zone và network foundation | Infrastructure team | Account, VPC/VNet, routing, firewall, connectivity |
| Cluster và shared runtime | Infrastructure team | Cluster lifecycle, node pool, control plane, storage integration |
| Platform controllers và self-service adapters | Platform team, phối hợp Infrastructure | Operator, workflow, provider integration, policy enforcement |
| Service source code và business logic | Application team | Code, tests, release, application configuration |
| Workload deployment contract | Platform team định nghĩa; Application team sử dụng | Golden path, deployment policy, resource profile |
| Runtime behavior của service | Application team | Health, performance, logs, error handling |
| Shared observability platform | Platform/Infrastructure theo kiến trúc | Collector, backend, retention, tenancy |
| Service dashboards và alerts | Application team | Service-level SLI, alert thresholds, runbook |
| Identity foundation | Infrastructure/Security | Identity provider, federation, directory |
| Platform authorization model | Platform team, phối hợp Security | Role mapping, resource scope, policy integration |
| Application access policy | Application team trong guardrails | Business authorization và service-level permissions |

Bảng này là điểm bắt đầu. Mỗi tổ chức cần xác định cụ thể ai sở hữu từng component và service. Có thể một nhóm khác chịu trách nhiệm security, database platform hoặc SRE; khi đó cần thêm họ vào operating model và tránh để trách nhiệm mặc định rơi vào một trong ba nhóm.

## 3. Platform team sở hữu sản phẩm IDP

IDP nên được quản lý như sản phẩm có người dùng, roadmap, support model và kết quả đo lường. Platform team cần hiểu developer journey từ lúc tạo service tới khi vận hành, thay vì chỉ hoàn thành một tập hợp công cụ.

Platform team chịu trách nhiệm:

- Xác định nhóm người dùng và vấn đề cần giải quyết.
- Thu thập feedback qua developer interviews, support tickets và usage telemetry.
- Thiết kế các capability có API contract và UX nhất quán.
- Cung cấp catalog để người dùng khám phá dịch vụ và template.
- Giảm bước thủ công trong bootstrap, provisioning và deployment.
- Tích hợp policy vào workflow ở thời điểm phù hợp.
- Quản lý version của API, schema, template và capability packages.
- Duy trì compatibility, migration và deprecation policy.
- Đo lead time, self-service success rate, adoption và satisfaction.
- Quản lý platform SLO và incident của chính IDP.

Một platform capability chỉ được xem là sẵn sàng khi có owner, tài liệu, support path, metrics, policy và lifecycle rõ ràng. Một API hoạt động nhưng không có hướng dẫn, không có observability và không có cách xử lý lỗi chưa phải capability hoàn chỉnh.

## 4. Infrastructure team sở hữu nền tảng tài nguyên

Infrastructure team cần cung cấp một lớp tài nguyên có thể dự đoán, an toàn và có capacity rõ ràng. Platform team có thể xây dựng portal và workflow, nhưng không thể đảm bảo trải nghiệm tốt nếu hạ tầng thiếu quota, thay đổi ngoài kế hoạch hoặc không có contract.

Trách nhiệm hạ tầng thường gồm:

- Cloud account/subscription/project structure.
- Network topology, routing, DNS, firewall và private connectivity.
- Kubernetes/control plane, node pool và runtime foundation.
- Storage class, persistent volume, backup infrastructure.
- Load balancer, ingress và shared gateway ở tầng hạ tầng.
- Base image, host patching và node security.
- Capacity planning, quota request và provider relationship.
- Shared infrastructure monitoring và incident response.
- Disaster recovery cho các thành phần hạ tầng dùng chung.

Infrastructure team nên cung cấp service catalog hoặc API cho những primitive hạ tầng thường dùng. Platform team tiêu thụ các primitive này để tạo workflow và profile phù hợp với developer. Khi cần thay đổi hạ tầng có ảnh hưởng tới contract, infrastructure team cần thông báo và phối hợp migration với platform team trước khi rollout.

## 5. Application team sở hữu service và kết quả nghiệp vụ

Application team chịu trách nhiệm về service mà họ phát triển, kể cả khi service chạy trên hạ tầng do nhóm khác quản lý. Việc dùng IDP không chuyển ownership ứng dụng sang platform team.

Application team cần:

- Khai báo service identity, owner, dependencies và criticality.
- Duy trì source code, test, build và release.
- Quản lý API contract và compatibility với consumer.
- Thiết kế health/readiness/liveness phù hợp.
- Instrument logs, metrics và traces theo chuẩn.
- Xác định SLI/SLO và alert actionable.
- Quản lý secret reference và quyền workload theo policy.
- Đảm bảo resource requests/limits phù hợp workload.
- Duy trì runbook, recovery procedure và escalation contact.
- Phản hồi finding về security, compliance, reliability và cost.

Application team cần gọi đúng support path khi gặp sự cố. Ví dụ, lỗi business logic thuộc application team; cluster API unavailable thuộc infrastructure team; workflow IDP không tạo được deployment request có thể thuộc platform team. Nếu sự cố đi qua nhiều lớp, incident commander điều phối và các nhóm cùng xử lý theo evidence.

## 6. Xác định quyền quyết định

Ownership không chỉ là ai thực hiện công việc. Cần chỉ rõ ai có quyền đưa ra quyết định cuối cùng đối với từng loại thay đổi.

Ví dụ:

- Platform team quyết định UX, API contract và roadmap của IDP trong guardrails được phê duyệt.
- Infrastructure team quyết định topology và lifecycle của hạ tầng trong kiến trúc và policy tổ chức.
- Application team quyết định implementation và release của service trong contract platform.
- Security/compliance owner quyết định baseline và mức chấp nhận ngoại lệ theo thẩm quyền.
- Architecture governance quyết định các chuẩn có ảnh hưởng liên miền.
- Incident commander điều phối ưu tiên và quyết định operational trong incident theo runbook.

Một quyết định cần có owner rõ ràng, người được tham vấn và nhóm cần được thông báo. Không nên yêu cầu mọi nhóm phê duyệt mọi thay đổi; điều đó tạo bottleneck. Thay vào đó, xác định decision boundary và escalation khi thay đổi vượt boundary.

## 7. Dùng RACI để làm rõ trách nhiệm

RACI giúp mô tả vai trò trong một hoạt động:

- **Responsible (R):** trực tiếp thực hiện.
- **Accountable (A):** chịu trách nhiệm cuối cùng và bảo đảm kết quả.
- **Consulted (C):** được tham vấn trước quyết định.
- **Informed (I):** được thông báo về kết quả hoặc thay đổi.

Mỗi hoạt động nên có một Accountable rõ ràng. Có thể có nhiều Responsible hoặc Consulted. Không nên biến RACI thành bảng quá chi tiết cho từng thao tác nhỏ; chỉ dùng cho hoạt động có giao thoa giữa nhóm.

Ví dụ RACI:

| Hoạt động | Platform | Infrastructure | Application |
|---|---|---|---|
| Roadmap IDP portal/API | A/R | C | C |
| Vận hành cloud landing zone | C | A/R | I |
| Nâng cấp Kubernetes control plane | C | A/R | I |
| Phát hành project template | A/R | C | C |
| Phát triển business logic | I | I | A/R |
| Khai báo SLO service | C | C | A/R |
| Vận hành platform workflow | A/R | C | I |
| Vận hành network foundation | I | A/R | C |
| Service-level incident | C | C | A/R |
| Cluster-wide incident | C | A/R | C |
| IDP API incident | A/R | C | I |
| Rightsizing workload | C | C | A/R |
| Capacity planning cluster | C | A/R | C |
| Thay đổi policy dùng chung | R | C | C; Security/Policy owner A |

Bảng minh họa cần được điều chỉnh nếu tổ chức có SRE, Security, DBA hoặc Cloud Center of Excellence. Quan trọng là không để một hoạt động có nhiều Accountable hoặc không có ai chịu trách nhiệm cuối cùng.

## 8. Xây dựng service contract giữa các nhóm

Service contract mô tả một nhóm cung cấp gì, nhóm tiêu thụ phải đáp ứng điều kiện nào và cách hai bên xử lý lỗi.

Một contract giữa infrastructure và platform có thể nêu:

- API hoặc module IaC được hỗ trợ.
- Resource types và region khả dụng.
- Quota, rate limit và capacity.
- SLO/availability của dịch vụ hạ tầng.
- Authentication và authorization.
- Versioning và deprecation.
- Error model, timeout và retry semantics.
- Maintenance window và thông báo thay đổi.
- Incident escalation và support hours.
- Cost allocation và metadata bắt buộc.

Contract giữa platform và application có thể nêu:

- Template, API và golden path được hỗ trợ.
- Parameter schema và resource profile.
- SLO của platform workflow.
- Policy và guardrail bắt buộc.
- Trách nhiệm về code, config và runtime.
- Logging/metrics/tracing requirements.
- Secret handling và workload identity.
- Support boundary và escalation path.
- Version support và migration notice.

Contract không nhất thiết là một tài liệu pháp lý dài. Nó có thể gồm API schema, SLO, runbook, ownership metadata và support agreement, miễn là người dùng tìm được và hiểu được.

## 9. Ma trận trách nhiệm theo vòng đời service

Trách nhiệm thay đổi theo giai đoạn của service. Có thể mô hình hóa vòng đời như sau:

~~~mermaid
flowchart LR
    A[Discover and Design] --> B[Bootstrap]
    B --> C[Build and Test]
    C --> D[Provision]
    D --> E[Deploy]
    E --> F[Operate]
    F --> G[Improve and Scale]
    G --> H[Retire]
~~~

| Giai đoạn | Platform team | Infrastructure team | Application team |
|---|---|---|---|
| Discover/design | Catalog, template, standards | Hạ tầng khả dụng và constraints | Requirements, architecture, ownership |
| Bootstrap | Portal, project template, workflow | Account/network prerequisites | Chọn template, cung cấp metadata |
| Build/test | CI integration, runner interface | Runner infrastructure nếu sở hữu | Code, tests, dependency |
| Provision | API, workflow, policy | Resource primitives, quota | Chọn profile, cấu hình service |
| Deploy | Deployment workflow, guardrails | Cluster/runtime availability | Release artifact và rollout config |
| Operate | Platform observability/workflow | Shared infrastructure health | Service SLO, alerts, incident |
| Improve/scale | Product roadmap và capability | Capacity và topology | Rightsizing, performance, growth |
| Retire | Workflow cleanup và catalog lifecycle | Xóa/giải phóng hạ tầng | Data retention, owner approval |

Các giai đoạn có thể chồng lấn. Trách nhiệm quan trọng là xác định điểm chuyển giao và bằng chứng hoàn tất. Ví dụ, platform workflow có thể tạo deployment nhưng application team vẫn phải xác minh service health và nghiệp vụ sau release.

## 10. Quản lý ownership metadata trong Service Catalog

Service catalog là nguồn thông tin quan trọng để tìm đúng owner khi có incident, policy finding hoặc thay đổi. Mỗi service nên khai báo:

- Service ID và tên hiển thị.
- Business owner và technical owner.
- Team chịu trách nhiệm vận hành.
- Repository và pipeline.
- Runtime/environment.
- Dependencies và consumers.
- Criticality và data classification.
- SLO và support tier.
- On-call/escalation contact.
- Runbook và dashboard.
- Cost center và lifecycle state.

Metadata cần được cập nhật theo vòng đời service. Nếu owner chuyển team hoặc service được chuyển giao, catalog phải phản ánh thay đổi và audit lại người xác nhận. Không nên để owner chỉ nằm trong file README hoặc một danh sách email không được quản lý.

Platform team sở hữu schema và trải nghiệm catalog; application team duy trì metadata của service; infrastructure team cung cấp metadata của resource do họ quản lý. Cần có validation và reminder để tránh dữ liệu lỗi thời.

## 11. Phân định trách nhiệm về bảo mật và quyền truy cập

Bảo mật là trách nhiệm chung nhưng từng lớp cần có owner:

- Security/identity foundation: identity provider, federation, authentication, directory và tổ chức policy.
- Infrastructure team: network segmentation, host/node security, cloud IAM baseline và encryption foundation.
- Platform team: authorization trong portal/API, workflow policy enforcement, audit và secret integration.
- Application team: business authorization, service-level access, data protection và xử lý secret trong ứng dụng.

Ví dụ, infrastructure team cung cấp workload identity federation và role nền tảng. Platform team tích hợp cơ chế này vào golden path, đảm bảo worker chỉ nhận scope cần thiết. Application team khai báo service identity và không nhúng credential dài hạn vào source code.

Khi phát hiện credential bị lộ, security incident owner điều phối; application team xác định nơi sử dụng; platform team hỗ trợ secret rotation workflow; infrastructure team thu hồi quyền hoặc credential ở provider nếu thuộc phạm vi của họ. Một incident có thể cần nhiều nhóm nhưng phải có một incident commander và một owner điều phối.

## 12. Phân định trách nhiệm về reliability và SLO

Cần tách SLO của IDP, shared infrastructure và application service:

- Platform team sở hữu SLO của portal, API, catalog, workflow engine và self-service journey.
- Infrastructure team sở hữu SLO của cluster, network, storage và shared infrastructure service.
- Application team sở hữu SLO của business service, API và data processing.
- Các nhóm cùng thống nhất dependency SLO và error budget khi một service phụ thuộc vào thành phần dùng chung.

Nếu deployment workflow thành công nhưng ứng dụng không đạt readiness, platform team có thể đã hoàn thành trách nhiệm orchestration; application team cần xử lý lỗi ứng dụng. Nếu nhiều workload cùng mất kết nối do network outage, infrastructure team điều tra nền tảng network. Nếu portal không thể tạo request do bug API, platform team chịu trách nhiệm.

SLO cần được đo ở góc nhìn người dùng. Một API khỏe không đủ nếu toàn bộ journey tạo service thất bại do workflow hoặc provider adapter.

## 13. Phân định trách nhiệm về observability

Observability cần có chuẩn chung và ownership ở từng lớp:

| Thành phần | Owner | Nội dung |
|---|---|---|
| Telemetry backend và collector | Platform/Infrastructure theo kiến trúc | Ingestion, storage, tenancy, retention |
| Instrumentation convention | Platform team | Naming, labels, trace context, SDK |
| Service metrics và business indicators | Application team | Latency, error, throughput, business health |
| Cluster/node metrics | Infrastructure team | CPU, memory, network, storage, node health |
| Platform workflow metrics | Platform team | Queue, operation duration, failure, adoption |
| Dashboard và alert service | Application team | Service SLO và actionable alerts |
| Dashboard hạ tầng | Infrastructure team | Shared infrastructure health |
| Dashboard IDP | Platform team | Developer journey và platform SLO |

Platform team nên cung cấp SDK, collector config và dashboard template để giảm công sức. Application team vẫn phải chọn metric phản ánh đúng hành vi nghiệp vụ và duy trì alert/runbook của service.

## 14. Phân định trách nhiệm về chi phí và capacity

Chi phí hạ tầng cần được gắn với owner và workload. Infrastructure team quản lý capacity và cost của nền tảng dùng chung; platform team cung cấp package, profile, quota và showback trong IDP; application team chịu trách nhiệm theo dõi và tối ưu tài nguyên service của mình.

Ví dụ:

- Infrastructure team dự báo cluster capacity, provider quota và shared storage.
- Platform team công bố resource profile, quota policy và cost estimate.
- Application team chọn profile, theo dõi usage, rightsizing và cleanup environment không còn dùng.
- Finance/FinOps định nghĩa rate card và cost allocation policy nếu tổ chức có vai trò này.

Khi cluster thiếu capacity, infrastructure team xác định giới hạn vật lý/provider; platform team áp admission control và thông báo quota; application team điều chỉnh workload hoặc thời gian triển khai. Không nên để platform team tự hứa capacity mà infrastructure chưa xác nhận.

## 15. Quản lý change và compatibility giữa các nhóm

Thay đổi ở một lớp có thể phá consumer của lớp khác. Cần có change process phù hợp với mức tác động:

- Infrastructure team thông báo trước thay đổi cluster API, network, storage class hoặc provider quota.
- Platform team đánh giá ảnh hưởng tới API, templates, workflows và capability packages.
- Application team kiểm tra service compatibility và thực hiện migration khi cần.
- Security/compliance owner đánh giá thay đổi policy có tác động tới baseline.
- Owner thay đổi duy trì migration guide, deprecation window và rollback/forward-fix plan.

Không phải mọi thay đổi cần họp nhiều bên. Thay đổi nội bộ không ảnh hưởng contract có thể do owner tự triển khai. Thay đổi contract, security boundary, shared resource hoặc production availability cần tham vấn đúng nhóm và có kế hoạch truyền thông.

Versioning cần có compatibility matrix và consumer inventory để biết service nào đang dùng contract cũ. Không nên cập nhật shared platform rồi kỳ vọng mọi application tự thích nghi mà không có cảnh báo.

## 16. Incident management và escalation

Khi xảy ra incident liên quan nhiều lớp, cần phân biệt:

- Incident commander: điều phối, xác định ưu tiên, cập nhật trạng thái và quyết định escalation.
- Technical lead: dẫn dắt điều tra kỹ thuật.
- Service owner: xác định ảnh hưởng nghiệp vụ và consumer.
- Communications owner: truyền thông tới người dùng và stakeholder.
- Scribe: ghi timeline, quyết định và hành động.

Một nhóm có thể đảm nhiệm nhiều vai trò trong incident nhỏ. Incident lớn cần phân công rõ để tránh nhiều người cùng điều phối hoặc không ai cập nhật status.

### Ví dụ phân loại incident

| Triệu chứng | Nhóm dẫn dắt ban đầu | Nhóm phối hợp |
|---|---|---|
| Portal/API IDP lỗi | Platform | Infrastructure, application representatives |
| Cluster control plane unavailable | Infrastructure | Platform, affected application teams |
| Một service trả 5xx do bug | Application | Platform, infrastructure nếu cần |
| Nhiều service mất kết nối do network | Infrastructure | Application, platform |
| Template sinh pipeline lỗi | Platform | Application, security |
| Provider quota cạn | Infrastructure/Cloud owner | Platform, application |
| Secret rotation workflow lỗi | Platform | Infrastructure, application, security |

Đây là phân loại ban đầu, không thay thế incident command. Nếu nguyên nhân chưa rõ, nhóm nhận alert cần giữ trách nhiệm điều phối ban đầu cho tới khi chuyển giao rõ ràng.

## 17. Phối hợp xử lý incident theo evidence

Một incident nhiều lớp cần dùng dữ liệu chung:

1. Xác định service/resource và owner từ catalog.
2. Lấy operation ID, deployment revision và change timeline.
3. Đối chiếu application metrics, platform workflow và infrastructure health.
4. Xác định dependency và failure domain.
5. Chọn mitigation có blast radius thấp.
6. Thông báo các nhóm bị ảnh hưởng.
7. Xác minh service và journey phục hồi.
8. Ghi lại nguyên nhân và action item theo owner.

Không nên bắt đầu bằng việc chuyển ticket sang nhóm khác chỉ vì alert nằm ở hệ thống của họ. Cần phân biệt nơi phát hiện, nơi gây ra và nơi có khả năng khắc phục. Nhóm phát hiện vẫn hỗ trợ cung cấp evidence và duy trì thông tin cho tới khi owner mới nhận việc.

## 18. Hỗ trợ developer và phân cấp support

IDP cần support model giúp developer biết nên tìm trợ giúp ở đâu:

- **Self-service documentation:** hướng dẫn, FAQ, template và runbook.
- **Platform support:** lỗi portal, API, catalog, workflow, template và policy integration.
- **Infrastructure support:** cluster, network, storage, cloud account và shared resource.
- **Application on-call:** lỗi business service, data và runtime behavior.
- **Security escalation:** credential exposure, access violation hoặc policy exception.
- **Incident channel:** sự cố ảnh hưởng nhiều service hoặc shared platform.

Ticket hoặc support request nên có service ID, environment, operation ID, timestamp, correlation ID và mô tả tác động. Không yêu cầu người dùng gửi secret hoặc token. Portal có thể tự đính kèm metadata không nhạy cảm để giảm trao đổi qua lại.

## 19. Quản lý thay đổi ownership và handover service

Service có thể chuyển từ một team sang team khác, được tách/gộp hoặc chuyển trạng thái lifecycle. Handover cần bao gồm:

- Technical owner và business owner mới.
- Repository, pipeline và artifact access.
- Runtime environment và resource inventory.
- Dependency/consumer graph.
- SLO, alert, dashboard và runbook.
- Secret references và workload identity ownership.
- Backup, restore và data retention.
- Cost center, quota và package.
- Open incidents, known risks và exceptions.
- Quyền truy cập và escalation contacts.

Platform catalog nên yêu cầu xác nhận từ team nhận bàn giao và cập nhật ownership có audit. Không nên đổi owner field đơn lẻ rồi coi handover hoàn tất nếu quyền truy cập, on-call và tài liệu vẫn thuộc team cũ.

## 20. Cơ chế giải quyết xung đột và ngoại lệ

Xung đột có thể xảy ra khi application team cần cấu hình ngoài golden path, infrastructure team không hỗ trợ một resource profile hoặc platform team muốn thay đổi API nhưng consumer chưa sẵn sàng.

Một quy trình exception tốt cần:

- Mô tả nhu cầu và lý do không thể dùng standard path.
- Xác định resource, service và môi trường bị ảnh hưởng.
- Đánh giá security, reliability, cost và support impact.
- Chỉ định owner và người phê duyệt.
- Xác định compensating controls.
- Đặt thời hạn và điều kiện hết ngoại lệ.
- Ghi lại cách quay về standard path nếu có thể.

Không nên biến exception thành một đường triển khai không có owner. Mỗi ngoại lệ cần được đo để xem có nhu cầu chung đủ lớn để đưa thành capability chính thức hay không.

## 21. Operating cadence và diễn đàn phối hợp

Một operating model cần nhịp làm việc để các nhóm chia sẻ ưu tiên và rủi ro. Ví dụ:

- **Platform product review:** platform team xem adoption, developer feedback, roadmap và SLO.
- **Infrastructure capacity review:** infrastructure team xem quota, forecast, utilization và provider risks.
- **Service ownership review:** application teams rà soát owner, SLO, runbook, dependency và cost.
- **Architecture/change review:** xem thay đổi có ảnh hưởng contract hoặc security boundary.
- **Incident review:** phân tích incident và action item liên nhóm.
- **Quarterly service review:** xem package fit, lifecycle, exception và technical debt.

Cadence cần phục vụ quyết định cụ thể. Không nên tạo cuộc họp định kỳ chỉ để đọc dashboard. Mỗi diễn đàn cần owner, input, decision rights và action tracking.

## 22. Thiết kế RACI cho ví dụ tạo và vận hành một service

Giả sử team commerce tạo service mới bằng IDP. Quy trình gồm chọn template, tạo repository, cấp environment, deploy và vận hành.

| Bước | Platform team | Infrastructure team | Application team |
|---|---|---|---|
| Công bố template và parameter schema | A/R | C | C |
| Cung cấp cloud/network prerequisites | C | A/R | I |
| Chọn template và khai báo owner | I | I | A/R |
| Tạo repository qua workflow | A/R | I | C |
| Cấp runtime resource | R (workflow) | A (hạ tầng) | C |
| Viết business code và tests | I | I | A/R |
| Tích hợp telemetry convention | R (standard/tooling) | C (backend) | R (instrumentation) |
| Deploy qua golden path | R (orchestration) | C (runtime) | A (release/service outcome) |
| Xác minh business health | C | C | A/R |
| Xử lý lỗi portal/workflow | A/R | C | I |
| Xử lý lỗi cluster/network | C | A/R | C |
| Xử lý lỗi ứng dụng | C | C | A/R |
| Theo dõi cost và rightsizing | C (profile/report) | C (shared capacity) | A/R |

Bảng nhấn mạnh rằng tạo resource và vận hành service là hai trách nhiệm liên quan nhưng khác nhau. Platform workflow có thể thực hiện thao tác kỹ thuật thay mặt người dùng; application team vẫn chịu trách nhiệm về kết quả service; infrastructure team chịu trách nhiệm về nền tảng tài nguyên theo contract.

## 23. Đo lường hiệu quả operating model

Cần đo xem các ranh giới trách nhiệm có giúp công việc đi nhanh và đáng tin cậy hay tạo thêm handoff.

| Nhóm | Chỉ số gợi ý | Owner chính |
|---|---|---|
| Developer experience | Time-to-first-deploy, self-service success rate, satisfaction | Platform |
| Platform reliability | API availability, workflow success, queue delay | Platform |
| Infrastructure reliability | Cluster/network/storage SLO, capacity headroom | Infrastructure |
| Application reliability | Service SLO, change failure rate, MTTR | Application |
| Ownership quality | Tỷ lệ service có owner, runbook và on-call hợp lệ | Application, Platform hỗ trợ |
| Handoff efficiency | Số lần chuyển ticket, thời gian xác định owner | Các nhóm phối hợp |
| Change safety | Change failure, rollback và compatibility issue | Owner của change |
| Security posture | Policy coverage, finding age, exception expiry | Security/Platform/Infrastructure/Application theo control |
| Cost efficiency | Cost per service/operation, idle resource, rightsizing | Application và Infrastructure, Platform hỗ trợ |
| Support quality | First response, resolution time, ticket recurrence | Nhóm support tương ứng |

Nên phân tích theo capability và loại incident. MTTR tổng thể không cho biết bottleneck nằm ở việc tìm owner, thiếu evidence, chờ approval hay chờ provider. Có thể đo thời gian ở từng giai đoạn để cải thiện operating model.

## 24. Những sai lầm cần tránh

- **Platform team bị biến thành đội làm thay mọi thứ:** self-service không phát triển và ownership ứng dụng bị mờ.
- **Infrastructure team chỉ cung cấp tài nguyên thủ công:** platform không thể tự động hóa các primitive ổn định.
- **Application team cho rằng dùng IDP đồng nghĩa chuyển giao trách nhiệm vận hành:** service owner vẫn chịu trách nhiệm về hành vi ứng dụng.
- **Không có Accountable rõ ràng:** nhiều nhóm cùng tham gia nhưng không ai quyết định.
- **RACI quá chi tiết:** tạo tài liệu khó duy trì và làm chậm công việc.
- **Không có service contract:** các nhóm dựa vào giả định về SLO, API và support.
- **Ownership metadata lỗi thời:** incident và finding bị chuyển sai nhóm.
- **Đưa mọi dependency vào một support queue:** khó phân loại và kéo dài thời gian xử lý.
- **Không phân biệt platform incident với application incident:** xử lý sai tầng.
- **Thay đổi shared contract không thông báo:** gây lỗi cho consumer cũ.
- **Không có handover khi chuyển team:** quyền, runbook và on-call bị bỏ sót.
- **Exception không có expiry:** đường ngoài chuẩn tồn tại vô thời hạn.
- **Đo hiệu quả theo số ticket đóng:** không phản ánh developer outcome hoặc reliability.
- **Chỉ tối ưu từng nhóm:** kết quả toàn bộ developer journey có thể vẫn kém.

## 25. Tiêu chí của một operating model IDP rõ ràng

Một operating model tốt thường đáp ứng:

- Platform team có product ownership, roadmap và SLO của IDP.
- Infrastructure team sở hữu shared infrastructure, capacity và lifecycle theo contract.
- Application team sở hữu source code, business behavior, service SLO và runtime configuration trong phạm vi được giao.
- Security, SRE, Data hoặc FinOps được đưa vào mô hình khi có trách nhiệm riêng.
- Ownership được xác định theo component, service và lifecycle.
- Decision rights và RACI rõ, mỗi hoạt động có một Accountable.
- Service contracts công bố API, SLO, quota, versioning và support boundary.
- Service catalog lưu owner, dependency, criticality, runbook và escalation.
- Security, reliability, observability và cost có trách nhiệm theo từng lớp.
- Incident command và escalation hoạt động xuyên nhóm.
- Change/deprecation có consumer inventory và migration plan.
- Service handover cập nhật quyền, tài liệu, on-call và cost.
- Exception có owner, approval, compensating control và expiry.
- Operating cadence tạo quyết định và action item cụ thể.
- Metrics phản ánh developer outcome, reliability, handoff và cost.

Khi trách nhiệm giữa nhóm nền tảng, nhóm hạ tầng và nhóm ứng dụng được phân định rõ, IDP có thể cung cấp trải nghiệm self-service nhất quán mà không làm mất ownership của service. Platform team tập trung cải thiện sản phẩm nội bộ; infrastructure team bảo đảm nền tảng tài nguyên có capacity và độ tin cậy; application team tập trung vào logic nghiệp vụ và kết quả vận hành. Các contract, RACI, catalog và quy trình incident kết nối ba nhóm thành một mô hình phối hợp có thể mở rộng.

