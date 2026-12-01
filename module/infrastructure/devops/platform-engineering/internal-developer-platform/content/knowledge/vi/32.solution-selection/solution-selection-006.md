# Đánh giá mô hình triển khai, danh tính, phân quyền và lưu trữ dữ liệu

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi lựa chọn giải pháp IDP, quyết định không chỉ nằm ở giao diện portal hay số lượng tính năng self-service. Mô hình triển khai, cách tích hợp danh tính, cơ chế phân quyền và nơi lưu trữ dữ liệu quyết định nền tảng có phù hợp với yêu cầu vận hành, bảo mật, tuân thủ và khả năng phát triển lâu dài hay không.

Một IDP có thể được cung cấp dưới dạng SaaS, tự host trong hạ tầng của tổ chức, dùng control plane do nhà cung cấp quản lý nhưng kết nối tới workload nội bộ, hoặc kết hợp nhiều mô hình. Mỗi lựa chọn tạo ra ranh giới trách nhiệm và luồng dữ liệu khác nhau. Cùng một sản phẩm có thể đáp ứng tốt về tính năng nhưng không phù hợp nếu cần lưu secret ở nơi nhà cung cấp không được phép truy cập, hoặc nếu mô hình identity không đáp ứng yêu cầu tách biệt giữa các team.

Đánh giá giải pháp cần bắt đầu từ yêu cầu bắt buộc, threat model và data flow; sau đó mới so sánh ưu điểm, chi phí và trải nghiệm. Mục tiêu là chọn được kiến trúc đáp ứng ràng buộc thực tế, có thể vận hành và kiểm chứng, đồng thời tránh xây dựng mức kiểm soát phức tạp hơn nhu cầu.

## 1. Xác định phạm vi quyết định và các capability cần có

Trước khi so sánh nhà cung cấp hoặc mô hình triển khai, cần xác định IDP sẽ chịu trách nhiệm tới đâu. Một nền tảng có thể chỉ cung cấp portal và catalog, hoặc điều phối cả provisioning, deployment, policy và runtime operations.

### Capability map tối thiểu

| Capability | Câu hỏi đánh giá |
|---|---|
| Developer portal/CLI | Người dùng bắt đầu và theo dõi yêu cầu ở đâu? |
| Service catalog | Service, owner, dependency và metadata được quản lý thế nào? |
| Templates/golden paths | Template được version hóa, review và cập nhật ra sao? |
| Self-service API | API có contract ổn định, auth và rate limit phù hợp không? |
| Workflow orchestration | Có durable execution, retry, approval và audit không? |
| Provisioning/IaC | Giải pháp tích hợp cloud, Kubernetes và IaC hiện tại thế nào? |
| CI/CD integration | Build, artifact, promotion và deployment state được nối ra sao? |
| Identity/access | Có SSO, group mapping, workload identity và delegated authorization không? |
| Policy/governance | Guardrail được đánh giá ở đâu và có thể kiểm thử không? |
| Secrets/certificates | Secret value nằm ở đâu, ai có thể truy cập và rotate? |
| Observability | Logs, metrics, traces, audit và incident được liên kết thế nào? |
| Cost/capacity | Usage được phân bổ theo team, service và environment ra sao? |

Không phải capability nào cũng cần nằm trong một sản phẩm. Có thể dùng IDP làm lớp điều phối, còn identity, secrets, CI, runtime và observability tiếp tục do hệ thống chuyên trách cung cấp. Vì vậy, đánh giá cần tính cả khả năng tích hợp và ranh giới ownership.

### Xác định workload và người dùng

Ghi rõ nhóm người dùng và loại workload dự kiến:

- Developer cần tạo service, môi trường và pipeline.
- Service owner cần quản lý metadata, quyền và lifecycle.
- Platform engineer cần quản trị template, adapter và policy.
- Security/Compliance cần kiểm soát identity, audit và dữ liệu.
- SRE/Operations cần quan sát, xử lý incident và khôi phục.
- Automation/workload principal cần gọi API và thực hiện provisioning.

Các nhóm này có quyền và nhu cầu dữ liệu khác nhau. Một mô hình triển khai phù hợp cho portal developer chưa chắc phù hợp cho workflow controller có quyền tạo cloud resource.

## 2. Thu thập yêu cầu và phân loại ràng buộc

Yêu cầu nên được chia thành ràng buộc bắt buộc, tiêu chí ưu tiên và giả định cần xác minh. Nếu không phân biệt, nhóm đánh giá dễ cộng điểm cho tính năng hấp dẫn nhưng bỏ qua một điều kiện khiến giải pháp không thể được chấp nhận.

### Ràng buộc bắt buộc

Ví dụ:

- Identity phải tích hợp với corporate identity provider.
- Production action phải có authorization và audit.
- Secret value không được lưu ở vùng dữ liệu hoặc hệ thống ngoài phạm vi cho phép.
- Dữ liệu thuộc một số phân loại phải ở region được phê duyệt.
- Tenant/team phải được cô lập theo yêu cầu threat model.
- Phải có khả năng export dữ liệu và xóa dữ liệu khi chấm dứt dịch vụ.
- RPO/RTO phải đáp ứng mức criticality đã xác định.
- Phải hỗ trợ private connectivity nếu hệ thống đích không public.
- Nhà cung cấp phải cung cấp bằng chứng bảo mật và quy trình xử lý incident phù hợp.

### Tiêu chí ưu tiên

- Time to onboard team.
- Developer experience và mức self-service.
- Số lượng integration sẵn có.
- Khả năng tùy biến template và workflow.
- Khả năng mở rộng và hiệu năng.
- Tổng chi phí sở hữu.
- Khả năng quan sát, quản trị và báo cáo.
- Mức độ phụ thuộc vendor và khả năng thay thế.

### Bảng requirement traceability

| Requirement ID | Yêu cầu | Loại | Bằng chứng cần có | Owner |
|---|---|---|---|---|
| ID-01 | SSO qua identity provider hiện tại | Bắt buộc | Demo OIDC/SAML, test group mapping | IAM |
| AUTH-02 | Tách quyền theo team/service/environment | Bắt buộc | Policy tests và API negative tests | Security/Platform |
| DATA-03 | Xác định region lưu từng loại dữ liệu | Bắt buộc | Data flow và contract | Security/Legal |
| SEC-04 | Secret value không lộ trong portal/log | Bắt buộc | Threat model và test | Security |
| OPS-05 | Có backup/restore và RPO/RTO rõ | Bắt buộc | DR evidence hoặc test report | Operations |
| DX-06 | Developer tự tạo môi trường qua workflow chuẩn | Ưu tiên cao | Pilot task completion | Platform Product |
| COST-07 | Chi phí theo team/service có thể đối chiếu | Ưu tiên | Billing/usage export | FinOps |

Mỗi requirement cần tiêu chí pass/fail có thể kiểm chứng. Câu trả lời “có hỗ trợ” trong tài liệu marketing chưa phải bằng chứng về behavior thực tế.

## 3. So sánh các mô hình triển khai

Mô hình triển khai quyết định thành phần nào do nhà cung cấp vận hành, thành phần nào nằm trong hạ tầng tổ chức, và dữ liệu nào đi qua ranh giới mạng hoặc pháp lý.

### SaaS control plane

Nhà cung cấp vận hành portal, catalog, workflow và một phần control plane. Tổ chức kết nối IDP với identity provider, cloud account, cluster hoặc toolchain hiện có.

Ưu điểm:

- Thời gian triển khai ban đầu thường ngắn.
- Nhà cung cấp chịu trách nhiệm patching và vận hành phần lớn control plane.
- Có thể giảm gánh nặng quản trị hạ tầng và nâng cấp.
- Có thể mở rộng theo mô hình dịch vụ của nhà cung cấp.

Điểm cần kiểm tra:

- Data residency, backup location và subprocessor.
- Cách provider access vào control plane và customer environment.
- Private connectivity, outbound agent hoặc connector model.
- Tenant isolation và ranh giới dữ liệu giữa khách hàng.
- Khả năng export catalog, workflow history và audit.
- SLA, incident notification, support access và exit plan.

### Self-hosted

Tổ chức triển khai và vận hành IDP trong hạ tầng của mình, có thể trên Kubernetes, VM hoặc nền tảng nội bộ.

Ưu điểm:

- Kiểm soát vị trí dữ liệu, network boundary và runtime environment.
- Có thể tích hợp sâu với hệ thống nội bộ.
- Có thể tùy biến deployment, storage và identity theo yêu cầu.
- Tổ chức chủ động lịch nâng cấp và cấu hình vận hành.

Điểm cần kiểm tra:

- Ai chịu trách nhiệm patch, upgrade, backup và disaster recovery.
- Năng lực vận hành database, queue, workflow engine và portal.
- Khả năng scale, HA, monitoring và on-call.
- Chi phí hạ tầng và nhân lực vận hành dài hạn.
- Quy trình phát hành security fix và xử lý CVE.

Self-hosted không tự động an toàn hơn SaaS. Nếu thiếu patching, backup hoặc phân quyền vận hành, rủi ro có thể cao hơn dịch vụ được vận hành chuyên nghiệp.

### Managed control plane với data plane nội bộ

Một mô hình kết hợp là nhà cung cấp vận hành portal/control plane, còn connector, runner hoặc agent thực thi trong network của tổ chức. Workload, secret và một phần dữ liệu có thể ở nội bộ; control plane nhận metadata hoặc execution status theo contract.

Ưu điểm:

- Giảm công sức vận hành portal.
- Giữ một số thao tác và credential trong network nội bộ.
- Có thể kết nối cluster private mà không mở inbound access rộng.

Điểm cần kiểm tra:

- Agent outbound kết nối tới đâu và dùng identity nào.
- Control plane có thể gửi command nào xuống agent.
- Agent có quyền truy cập namespace/account nào.
- Metadata và logs nào được gửi về provider.
- Khi SaaS unavailable, agent và workload đang chạy behavior ra sao.
- Cập nhật agent, revocation và remote support được kiểm soát thế nào.

### Hybrid hoặc multi-region

Hybrid có thể dùng nhiều control plane hoặc region cho workload khác nhau. Mô hình này hữu ích khi có yêu cầu data residency, network isolation hoặc các đơn vị vận hành độc lập.

Rủi ro gồm:

- Nhiều nơi lưu catalog và policy.
- Identity/group mapping không nhất quán.
- Khó xác định nguồn sự thật.
- Tăng chi phí vận hành, upgrade và support.
- Cross-region failover và data synchronization phức tạp.

Không nên chọn hybrid chỉ vì muốn “có cả hai”. Mỗi boundary cần có lý do và owner rõ ràng.

### Bảng so sánh tổng quan

| Tiêu chí | SaaS | Self-hosted | Managed control plane + internal execution | Hybrid |
|---|---|---|---|---|
| Thời gian khởi đầu | Thường nhanh | Phụ thuộc năng lực vận hành | Trung bình/nhanh | Thường dài |
| Kiểm soát hạ tầng | Thấp hơn | Cao | Chia sẻ | Cao nhưng phân tán |
| Vận hành control plane | Provider | Tổ chức | Provider | Chia sẻ |
| Data residency | Phụ thuộc hợp đồng/region | Tổ chức kiểm soát nhiều hơn | Phụ thuộc loại dữ liệu gửi đi | Có thể linh hoạt |
| Private network access | Connector/private link tùy sản phẩm | Nội bộ | Agent/connector | Nhiều mô hình |
| Upgrade responsibility | Chủ yếu provider | Tổ chức | Chia sẻ | Phức tạp hơn |
| Tùy biến | Theo giới hạn sản phẩm | Cao hơn | Theo contract | Cao nhưng tốn công |
| Operational burden | Thấp hơn cho control plane | Cao hơn | Trung bình | Cao |
| Exit/data portability | Phụ thuộc provider contract | Phụ thuộc kiến trúc tự xây | Cần export cả control và execution data | Cần kế hoạch đa miền |

Các nhận định là xu hướng chung; phải xác minh theo sản phẩm, hợp đồng và kiến trúc thực tế.

### Ranh giới triển khai và luồng kết nối

~~~mermaid
flowchart LR
    DEV["Developer"] --> IDP["Corporate Identity Provider"]
    IDP --> CP["IDP Control Plane"]
    subgraph PROVIDER["Provider environment (SaaS model)"]
        CP
    end
    subgraph CUSTOMER["Customer private environment"]
        AGENT["Connector / Runner"]
        TOOLS["SCM / CI / IaC / Cloud / Kubernetes"]
        SECRETS["Customer Secret Manager"]
        RUNTIME["Application workloads"]
        AGENT --> TOOLS
        AGENT --> SECRETS
        TOOLS --> RUNTIME
    end
    CP -->|"Scoped command / workflow"| AGENT
    AGENT -->|"Approved status and metadata"| CP
    SELF["Self-hosted control plane"] -. "alternative placement" .-> AGENT
~~~

Sơ đồ minh họa một cách kết nối SaaS control plane với connector trong network khách hàng. Với self-hosted, control plane được đặt trong customer environment; với managed control plane, cần xác định chính xác dữ liệu nào được gửi về provider và quyền nào được thực thi qua connector. Đường kết nối thực tế phải được kiểm tra về hướng network, identity, egress, audit và behavior khi mất kết nối.

## 4. Phân tích luồng dữ liệu trước khi chọn deployment model

Không thể đánh giá data residency chỉ bằng vị trí portal hoặc database chính. Dữ liệu có thể xuất hiện trong logs, traces, audit, backups, support bundles, analytics, webhook payload và telemetry.

### Phân loại dữ liệu IDP

| Loại dữ liệu | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Identity metadata | User ID, group, team, role | Có dữ liệu cá nhân nào được đồng bộ? |
| Service metadata | Owner, repo URL, environment, dependency | Có thông tin nhạy cảm về kiến trúc không? |
| Workflow metadata | Request, execution state, approval | Có chứa parameter hoặc dữ liệu nghiệp vụ không? |
| Secrets | Token, password, private key | Secret value nằm ở secret manager nào? |
| Artifact references | Digest, registry path, provenance | Có cần lưu artifact hoặc chỉ reference? |
| Logs/traces | Error, command output, request metadata | Có thể chứa PII hoặc secret vô tình không? |
| Audit | Actor, action, resource, decision | Retention và integrity ra sao? |
| Configuration/state | Desired state, IaC state, deployment config | Có credential hoặc topology nhạy cảm không? |
| Billing/usage | Cost center, resource usage | Dữ liệu có thể định danh team hoặc workload nào? |
| Backup/DR | Database snapshot, object backup | Backup nằm ở region và account nào? |

### Vẽ data flow

Với mỗi luồng, ghi:

1. Nguồn phát sinh.
2. Thành phần nhận và xử lý.
3. Vị trí lưu tạm và lưu lâu dài.
4. Region, account và network boundary.
5. Principal hoặc service identity có thể truy cập.
6. Mục đích sử dụng.
7. Retention và deletion behavior.
8. Subprocessor hoặc hệ thống downstream.

Không nên coi dữ liệu là “không nhạy cảm” chỉ vì nó không chứa secret. Repository URL, service dependency, deployment history và incident details có thể tiết lộ kiến trúc nội bộ.

### Data minimization

IDP chỉ nên lưu dữ liệu cần cho catalog, workflow, policy và audit. Secret value nên nằm trong secret manager; artifact nên ở registry; logs chi tiết nên ở observability backend. Portal có thể giữ reference và trạng thái đã chuẩn hóa.

## 5. Đánh giá danh tính người dùng và federation

IDP cần nhận diện developer bằng identity đã được tổ chức quản lý, thay vì tạo một kho tài khoản độc lập không đồng bộ với vòng đời nhân sự.

### Các cơ chế phổ biến

| Cơ chế | Vai trò | Điểm cần đánh giá |
|---|---|---|
| SAML 2.0 | Federation đăng nhập với enterprise IdP | Attribute mapping, session và logout behavior |
| OpenID Connect (OIDC) | Authentication dựa trên token | Issuer, audience, signature, nonce và token lifetime |
| SCIM | Provision/deprovision user và group | Sync delay, group lifecycle và deactivation |
| LDAP/Directory integration | Tra cứu identity/group trong môi trường nội bộ | Network, bind identity, query scope và cache |
| OAuth 2.0 | Delegated authorization/API access | Grant type, scope, audience và token handling |
| Workload identity federation | Xác thực pipeline/service không dùng key tĩnh | Issuer, subject, audience và trust conditions |

### Human identity lifecycle

Đánh giá cần bao phủ:

- Joiner: user mới được tạo và nhận team membership phù hợp.
- Mover: user chuyển team, role và quyền cũ được cập nhật.
- Leaver: account, session và binding bị thu hồi.
- Temporary access: quyền có TTL và hết hạn tự động.
- Emergency access: có kiểm soát, approval, audit và review.

Đặc biệt, cần xác định thời gian từ lúc directory thay đổi tới khi IDP và downstream tools ngừng chấp nhận quyền cũ.

### Token validation

Với OIDC/OAuth, cần xác minh issuer, audience, signature, expiry, not-before và claims cần thiết. Không tin group hoặc team claim nếu token đến từ issuer không được phê duyệt. Token phải có scope và audience phù hợp với API đích.

Không nên chuyển access token người dùng tới mọi adapter. Có thể dùng token exchange hoặc delegated authorization; service identity của adapter cần được giới hạn quyền độc lập.

## 6. Đánh giá workload identity và machine-to-machine access

IDP có nhiều thành phần tự động: provisioning controller, CI runner, deployment agent, webhook consumer và integration adapter. Các thành phần này cần danh tính riêng và quyền tối thiểu.

### Workload identity cần có

- Identity riêng theo workload hoặc integration.
- Issuer và audience được xác minh.
- Subject condition giới hạn repository, branch, environment hoặc service account.
- Token ngắn hạn và khả năng refresh/revoke.
- Scope giới hạn theo action/resource.
- Audit liên kết được workload identity với request/user gốc.

### So sánh credential tĩnh và federation

| Tiêu chí | Static key/secret | Workload identity federation |
|---|---|---|
| Vòng đời | Cần tạo, lưu, rotate và revoke | Token thường được cấp động và ngắn hạn |
| Rủi ro rò rỉ | Có thể tồn tại lâu trong config/log | Giảm tồn tại secret dài hạn nhưng vẫn cần bảo vệ token |
| Phạm vi quyền | Phụ thuộc cấu hình key/role | Có thể giới hạn bằng subject/audience/condition |
| Vận hành | Rotation và phân phối phức tạp | Cần trust setup và issuer availability |
| Audit | Có thể khó phân biệt workload dùng chung key | Có thể định danh workload rõ hơn |

Federation không tự động an toàn. Trust condition quá rộng có thể cho phép pipeline không tin cậy lấy token production. Cần test fork, branch, repository, runner và environment boundary.

### Adapter credentials

Mỗi adapter cần credential riêng theo capability. Ví dụ, adapter đọc build status không cần quyền xóa repository; adapter tạo namespace không cần quyền đọc secret value của mọi workload. Credential cần được quản lý, rotate và audit qua hệ thống chuyên trách.

## 7. Thiết kế phân quyền theo user, team, service và environment

Authorization phải xác định ai được thực hiện action nào trên resource nào trong context nào. Một role toàn cục như admin/developer thường không đủ để mô tả ranh giới của IDP đa nhóm.

### RBAC và ABAC

- RBAC gán permission thông qua role.
- ABAC đánh giá thuộc tính principal, resource, action và context.
- Relationship-based authorization có thể biểu diễn quan hệ owner, maintainer, consumer hoặc dependency.

Một quyết định có thể yêu cầu principal có role service-developer, resource thuộc owner team của principal và environment nằm trong danh sách cho phép. Production deploy có thể cần thêm approval, artifact verification và change window.

### Resource hierarchy và scope

Các scope thường gặp:

- Organization/platform.
- Team.
- Service.
- Environment.
- Resource cụ thể như namespace, database hoặc secret reference.

Quyền ở scope cha không nên tự động mở rộng quá mức xuống mọi child resource. Cần xác định inheritance, explicit deny và cách xử lý khi owner hoặc team membership thay đổi.

### Default-deny và separation of duties

Với action nhạy cảm, thiếu bằng chứng quyền nên dẫn tới deny. Người tạo production change không nhất thiết được tự approve chính change đó. Platform operator, service owner, security approver và break-glass operator có trách nhiệm riêng.

### Authorization matrix minh họa

| Principal | Service thuộc team | Development | Staging | Production |
|---|---|---|---|---|
| Team developer | Đọc, tạo request và deploy theo policy | Allow | Theo policy | Deny mặc định |
| Service owner | Quản lý metadata và lifecycle | Allow | Allow | Request/approve theo role |
| Release approver | Service/environment được giao | Không mặc định | Không mặc định | Approve/reject |
| Platform operator | Platform scope được giao | Theo scope | Theo scope | Emergency/change policy |
| Workload pipeline | Service/repository được trust | Theo environment | Theo trust condition | Chỉ khi có trust và policy riêng |

Ma trận thực tế cần được chuyển thành policy test, bao gồm cả negative case như cross-team access, staging token dùng ở production và role hết hạn.

## 8. Cô lập tenant và blast radius

Trong IDP, tenant có thể là khách hàng SaaS, business unit, team hoặc workload boundary. Cần xác định chính xác tenant isolation bảo vệ những gì: dữ liệu catalog, workflow, secret, logs, network, compute hay cả control plane.

### Các lớp cô lập

- **Logical isolation:** tenant ID, row-level access và authorization ở application layer.
- **Database isolation:** schema/database riêng hoặc row-level security.
- **Compute isolation:** worker pool, namespace, cluster hoặc account riêng.
- **Network isolation:** private endpoint, VPC/VNet, egress policy và network segmentation.
- **Identity isolation:** tenant-aware issuer, role binding và service identity.
- **Storage isolation:** bucket/key riêng, encryption context và access boundary.
- **Operational isolation:** support access, audit và administrative boundary.

Không phải mọi workload cần physical isolation. Logical isolation có thể phù hợp nếu implementation được kiểm chứng và threat model chấp nhận. Với dữ liệu hoặc workload có rủi ro cao, có thể cần account, cluster, key hoặc region riêng.

### Câu hỏi cần đặt cho nhà cung cấp

- Tenant ID được kiểm tra ở mọi API và background job như thế nào?
- Có kiểm thử cross-tenant access và isolation regression không?
- Support staff có thể truy cập tenant data trong trường hợp nào?
- Có customer-managed key hoặc per-tenant key không?
- Backup, logs, analytics và support bundle có giữ ranh giới tenant không?
- Có shared queue/cache/storage nào chứa dữ liệu nhiều tenant?
- Khi tenant bị xóa, dữ liệu bản sao và backup được xử lý ra sao?

### Blast radius

Đánh giá phạm vi tác động khi một credential, adapter hoặc control-plane component bị compromise. Một integration identity có quyền trên mọi team tạo blast radius lớn. Tách credential, account, worker pool và policy scope có thể giảm tác động.

## 9. Lưu trữ dữ liệu, residency và sovereignty

Data residency là vị trí địa lý nơi dữ liệu được lưu hoặc xử lý theo yêu cầu. Data sovereignty còn liên quan tới luật, quyền truy cập và thẩm quyền pháp lý áp dụng cho dữ liệu. Chỉ biết region của database chính chưa đủ để kết luận.

### Xác định data location

Kiểm tra riêng:

- Primary database và read replica.
- Object storage và artifact cache.
- Logs, metrics, traces và analytics.
- Audit archive.
- Backup, snapshot và disaster recovery replica.
- Search index, cache và queue.
- Support bundle và diagnostic export.
- Subprocessor và hệ thống telemetry của nhà cung cấp.

Hợp đồng cần làm rõ region, subprocessor, mục đích xử lý, thời gian lưu, quyền support và thông báo khi có thay đổi. Cần có bằng chứng kỹ thuật hoặc cấu hình xác minh, không chỉ dựa vào tuyên bố marketing.

### Data classification

Một taxonomy có thể gồm public, internal, confidential và restricted. Tổ chức phải định nghĩa ví dụ và yêu cầu kiểm soát tương ứng. Repository URL hoặc topology có thể là internal/confidential dù không phải secret; credential và private key thuộc mức bảo vệ cao hơn.

### Data minimization và pseudonymization

Chỉ gửi metadata cần thiết tới control plane. Có thể dùng stable internal ID thay vì email hoặc tên đầy đủ nếu dashboard không cần định danh trực tiếp. Nếu cần analytics, xem xét pseudonymization và giới hạn quyền truy cập dữ liệu chi tiết.

## 10. Encryption, key management và secrets

Encryption cần được đánh giá ở trạng thái lưu trữ, truyền tải và khi xử lý. Quan trọng hơn là ai kiểm soát key, ai có thể yêu cầu decrypt và key được rotate/revoke ra sao.

### Encryption at rest và in transit

- Database, object storage, backup và queue cần encryption at rest.
- Kết nối giữa portal, adapter, provider và agent cần TLS phù hợp.
- Internal service-to-service traffic cần xác thực peer khi threat model yêu cầu.
- Key, certificate và trust bundle cần lifecycle và rotation.

### Provider-managed key và customer-managed key

| Tiêu chí | Provider-managed key | Customer-managed key |
|---|---|---|
| Vận hành | Nhà cung cấp quản lý phần lớn lifecycle | Khách hàng quản lý key policy và lifecycle |
| Kiểm soát | Ít tùy biến hơn | Có thể kiểm soát access, rotation và revocation |
| Tác động outage | Phụ thuộc key service của provider | Có thể phụ thuộc KMS của khách hàng |
| Trách nhiệm | Provider theo contract | Khách hàng phải bảo đảm key availability |
| Exit/revocation | Theo khả năng provider | Có thể revoke nhưng cần hiểu tác động dữ liệu |

Customer-managed key không tự động bảo đảm rằng provider không thể truy cập plaintext khi ứng dụng đang xử lý dữ liệu. Cần hiểu encryption boundary và support access thực tế.

### Secrets

- IDP nên lưu secret reference và policy metadata, không lưu secret value trong catalog.
- Secret value nằm trong secret manager được phê duyệt.
- Workload identity nên được ưu tiên khi có thể thay static key.
- Secret access cần scope, audit, TTL và rotation.
- Log, event và support bundle phải redaction credential.
- Production secret access cần kiểm soát riêng và có thể cần approval.

## 11. Backup, retention, deletion và disaster recovery

Data lifecycle cần được đánh giá từ lúc tạo tới khi xóa, bao gồm bản sao, backup và dữ liệu do subprocessor lưu.

### Retention theo loại dữ liệu

| Dữ liệu | Câu hỏi retention |
|---|---|
| Catalog metadata | Cần giữ bao lâu sau decommission để audit và dependency history? |
| Workflow history | Có cần phục vụ điều tra và compliance không? |
| Audit events | Thời hạn và tính bất biến được yêu cầu thế nào? |
| Logs/traces | Có thể giảm retention hoặc lọc dữ liệu nhạy cảm không? |
| Secret metadata | Khi resource bị xóa, reference và lease được revoke thế nào? |
| Backup | Backup hết hạn và bị xóa theo lịch nào? |
| User/group data | Deprovisioning và deletion request được xử lý ra sao? |

### RPO và RTO

- RPO là lượng dữ liệu tối đa có thể mất khi khôi phục.
- RTO là thời gian mục tiêu để dịch vụ trở lại hoạt động.

RPO/RTO cần được định nghĩa riêng cho portal, catalog, workflow state, audit và các dependency. Portal có thể chấp nhận downtime lâu hơn workflow state hoặc audit store nếu yêu cầu tổ chức khác nhau.

### Restore test

Yêu cầu nhà cung cấp hoặc đội vận hành chứng minh:

- Backup có thể được restore, không chỉ được tạo thành công.
- Encryption key vẫn khả dụng trong DR.
- Workflow đang chạy được khôi phục hoặc xử lý lại an toàn.
- Catalog và provider observed state được reconcile.
- Audit không bị mất hoặc sửa ngoài ý muốn.
- Recovery không gây side effect lặp hoặc xóa resource mới hơn snapshot.

### Deletion và exit

Khi chấm dứt dịch vụ, cần biết cách export catalog, workflow, audit và cấu hình; xóa dữ liệu primary/replica; xử lý backup theo retention; revoke credential; gỡ connector/agent; và xác nhận deletion. Exit plan cần được xem xét trước khi ký hợp đồng.

## 12. Threat model cho IDP và các integration

IDP thường có quyền tạo repository, cấp cloud resource, deploy workload và đọc metadata nhạy cảm. Do đó, nó là một control plane có giá trị cao đối với kẻ tấn công.

### Tài sản cần bảo vệ

- Identity và role binding.
- Service catalog và ownership metadata.
- Template, workflow và IaC definitions.
- Provisioning credentials và workload tokens.
- Secret references và secret values trong hệ thống nguồn.
- Artifact provenance và deployment approval.
- Audit logs và policy configuration.
- Tenant data và workflow execution state.

### Threat scenarios

| Threat | Tác động | Kiểm soát cần đánh giá |
|---|---|---|
| Account takeover | Kẻ tấn công tạo hoặc deploy resource | MFA/SSO, session policy, anomaly detection |
| Privilege escalation | Developer vượt quyền team/environment | Default-deny, scope tests, approval separation |
| Malicious template | Template tạo backdoor hoặc exfiltrate secret | Review, signing, provenance và controlled publishing |
| Compromised adapter | Truy cập nhiều hệ thống bằng credential mạnh | Least privilege, isolation, rotation và audit |
| Cross-tenant data leak | Dữ liệu team/tenant khác bị lộ | Tenant isolation tests và access boundary |
| Supply-chain compromise | Artifact không đáng tin được deploy | Digest pinning, provenance và signature verification |
| Webhook spoof/replay | Workflow bị kích hoạt sai hoặc lặp | Signature, timestamp, deduplication |
| Metadata tampering | Owner/environment bị đổi để vượt policy | Source of truth, field-level authorization và audit |
| Support access misuse | Provider/operator xem dữ liệu ngoài phạm vi | Just-in-time access, approval và session audit |
| Data exfiltration | Logs/metadata/secret bị gửi ra ngoài | Egress control, minimization và DLP theo nhu cầu |

### Shared responsibility

Với SaaS hoặc managed service, cần lập ma trận trách nhiệm:

- Provider chịu trách nhiệm cho hạ tầng, patch và bảo mật dịch vụ nào?
- Customer chịu trách nhiệm cấu hình SSO, role, network và data classification nào?
- Ai quản lý connector, runner, secret và cloud permission?
- Ai điều tra incident và cung cấp evidence?
- Ai thông báo breach, trong thời gian nào?

Không nên giả định chứng nhận của provider thay thế việc kiểm tra cấu hình tenant hoặc trách nhiệm bảo vệ credential của tổ chức.

## 13. Đánh giá khả năng tích hợp và ranh giới vận hành

Mô hình triển khai chỉ khả thi nếu IDP kết nối được tới toolchain và runtime trong ranh giới mạng hiện tại.

### Network và connectivity

- Inbound hay outbound connector?
- Private link, VPN hoặc peering có được hỗ trợ?
- Egress destination có thể allowlist không?
- DNS, proxy và certificate trust được cấu hình ra sao?
- Agent có cần quyền truy cập toàn cluster hay chỉ namespace cụ thể?
- Network partition ảnh hưởng control plane và workload đang chạy thế nào?

### API và integration contracts

- API có versioning, rate limit và idempotency không?
- Webhook có signature và retry semantics không?
- Có event delivery guarantee hay cần polling?
- Có sandbox để test integration?
- Có thể export trạng thái và audit qua API?
- Adapter có thể chạy trong customer network không?

### Operational ownership

| Thành phần | Owner cần xác định |
|---|---|
| Portal/control plane | Provider hoặc platform operations |
| Identity federation | IAM team |
| Adapter/connector | Platform integration team |
| Cloud/IaC credentials | Cloud platform/security |
| Secret manager | Secrets/platform security |
| Catalog ownership data | Platform product/service owners |
| Workflow state/queue | Provider hoặc platform operations |
| Audit/observability | Security/SRE |
| Backup/DR | Owner theo data store và service boundary |

Một thành phần không có owner, dashboard, runbook và escalation path sẽ trở thành rủi ro vận hành dù kiến trúc trên giấy hợp lý.

## 14. Đánh giá vendor, hợp đồng và khả năng thoát

Với sản phẩm thương mại hoặc managed service, cần đánh giá cả kỹ thuật và điều khoản cung cấp.

### Due diligence

- Security architecture và threat model.
- Báo cáo kiểm toán/chứng nhận phù hợp phạm vi sử dụng.
- Subprocessor list và thông báo thay đổi.
- Data processing terms và residency.
- Support access và privileged operation.
- Vulnerability disclosure và patch SLA.
- Incident notification và cooperation.
- SLA, service credits và maintenance windows.
- Backup, restore và DR evidence.
- API limits, export và data portability.

### Exit strategy

Trước khi chọn, cần xác định:

- Catalog và ownership metadata export theo format nào?
- Workflow definitions và execution history có export được không?
- Policy, template và integration configuration có thể chuyển sang hệ thống khác không?
- Audit cần giữ ở đâu và có thể chứng minh integrity không?
- Secret và credential được revoke thế nào?
- Connector/agent được gỡ và xác nhận không còn truy cập ra sao?
- Dữ liệu primary, replica và backup bị xóa theo thời hạn nào?

Khả năng export không chỉ là tải một file CSV. Dữ liệu cần đủ cấu trúc và quan hệ để có thể tiếp tục vận hành hoặc đáp ứng audit sau migration.

## 15. Xây dựng decision matrix và scoring model

Sau khi loại các lựa chọn vi phạm hard constraint, có thể dùng scoring model để so sánh các giải pháp còn lại. Không nên dùng weighted score để bù cho một yêu cầu bắt buộc không đạt.

### Hai bước đánh giá

**Bước 1 — Gate bắt buộc:** đánh dấu pass/fail cho identity integration, data residency, authorization, tenant isolation, audit, backup/DR, connectivity và exit requirement.

**Bước 2 — Scoring ưu tiên:** chấm điểm các tiêu chí như developer experience, integration readiness, time to value, customization, TCO và operational effort.

### Ví dụ trọng số

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Security và authorization quality | 20% |
| Identity integration | 10% |
| Data residency/storage controls | 15% |
| Reliability và recovery | 15% |
| Developer experience | 15% |
| Integration/toolchain fit | 10% |
| TCO và operational effort | 10% |
| Portability/exit | 5% |
| **Tổng** | **100%** |

Trọng số cần được thống nhất trước khi chấm. Một tổ chức có yêu cầu data sovereignty cao có thể tăng trọng số data control; tổ chức đã có đội vận hành mạnh có thể chấp nhận self-hosted hơn.

### Thang điểm

| Điểm | Diễn giải |
|---:|---|
| 1 | Không đáp ứng hoặc cần thay đổi lớn |
| 2 | Đáp ứng một phần, còn gap quan trọng |
| 3 | Đáp ứng yêu cầu cơ bản, cần một số workaround |
| 4 | Đáp ứng tốt, có bằng chứng rõ |
| 5 | Đáp ứng đầy đủ, đã kiểm chứng trong pilot hoặc reference phù hợp |

### Công thức

\[
WeightedScore = \sum_{i=1}^{n} Weight_i \times Score_i
\]

Điểm số chỉ hỗ trợ so sánh. Cần ghi evidence, assumption, confidence và risk cho từng tiêu chí. Không nên coi chênh lệch nhỏ trong tổng điểm là bằng chứng chắc chắn giải pháp này tốt hơn.

## 16. Ví dụ đánh giá ba phương án

Giả sử tổ chức có identity provider tập trung, Kubernetes private, yêu cầu giữ secret và dữ liệu vận hành nhạy cảm trong phạm vi nội bộ, nhưng muốn giảm công sức duy trì portal.

Ba phương án:

- A: SaaS control plane, tích hợp cloud và cluster qua connector.
- B: Self-hosted IDP trong Kubernetes nội bộ.
- C: Managed control plane, workflow runner và secret integration chạy trong network nội bộ.

### Gate bắt buộc

| Requirement | A: SaaS | B: Self-hosted | C: Managed + internal execution |
|---|---|---|---|
| SSO và group mapping | Cần kiểm chứng | Có thể tích hợp | Cần kiểm chứng |
| Secret value ở nội bộ | Phụ thuộc connector và secret model | Có thể kiểm soát | Có thể giữ trong internal secret manager |
| Private cluster access | Connector/private link | Nội bộ | Internal runner/agent |
| Tenant/team isolation | Cần test và evidence provider | Do tổ chức thiết kế/vận hành | Cần test cả control plane và agent |
| Audit export | Theo contract provider | Tổ chức tự thiết kế | Cần export từ cả control plane và runner |
| Backup/DR | Theo provider SLA/evidence | Tổ chức chịu trách nhiệm | Chia sẻ trách nhiệm |

Nếu một phương án không đáp ứng một hard requirement, không tiếp tục cộng điểm như thể nó vẫn là ứng viên hợp lệ. Cần làm rõ gap và quyết định có thể khắc phục bằng cấu hình/hợp đồng hay không.

### So sánh vận hành

| Khía cạnh | A: SaaS | B: Self-hosted | C: Managed + internal execution |
|---|---|---|---|
| Công sức vận hành portal | Thấp hơn | Cao hơn | Thấp hơn |
| Control over data plane | Qua connector | Nội bộ | Internal execution |
| Upgrade control plane | Provider | Tổ chức | Provider |
| Khả năng tùy biến | Theo product boundary | Cao | Theo extension/agent boundary |
| Dependency chính | Provider availability/connectivity | Nội bộ operations | Provider + connector availability |
| DR responsibility | Provider và customer integration | Customer | Chia sẻ |

Trong ví dụ này, phương án C có thể là ứng viên cân bằng nếu connector boundary, data flow và audit đáp ứng yêu cầu. Đây chưa phải kết luận chọn sản phẩm; cần kiểm chứng bằng prototype, contract review và pilot với workload đại diện.

## 17. Proof of concept và pilot có mục tiêu

Một demo đẹp không chứng minh giải pháp phù hợp với production. PoC cần kiểm tra các rủi ro kiến trúc có khả năng làm thay đổi quyết định.

### Kịch bản PoC

1. Đăng nhập qua identity provider thật hoặc sandbox tương đương.
2. Đồng bộ group/team và kiểm tra user joiner/mover/leaver.
3. Tạo service và environment cho hai team độc lập.
4. Kiểm tra cross-team và cross-environment negative access.
5. Thực hiện một workflow provisioning có side effect.
6. Xác minh secret value không đi vào catalog, logs hoặc telemetry.
7. Kiểm tra data flow, region và egress.
8. Mô phỏng provider/connector outage và xem trạng thái workflow.
9. Export catalog, audit và workflow metadata.
10. Restore backup hoặc xác minh DR evidence theo scope.
11. Thu hồi identity và credential, kiểm tra propagation.
12. Đo task completion, manual intervention và support effort.

### Tiêu chí thành công

- Hard constraints được chứng minh bằng test hoặc evidence.
- Không có cross-team/tenant access ngoài policy.
- Workflow có thể phục hồi từ timeout và partial failure.
- Data flow phù hợp classification và residency.
- Secret handling đúng boundary.
- Audit nối được actor, action, resource và kết quả.
- Developer hoàn thành tác vụ đại diện với thời gian và effort chấp nhận được.
- Platform team có thể vận hành, quan sát và hỗ trợ.

PoC nên giới hạn dữ liệu và quyền. Không dùng production secret hoặc cấp quyền admin rộng chỉ để demo.

## 18. Kế hoạch migration và rollout sau khi chọn

Sau khi chọn giải pháp, triển khai theo từng capability và cohort. Không cần chuyển toàn bộ toolchain, identity hoặc resource trong một lần.

### Các giai đoạn

1. **Foundation:** identity, network, audit, catalog và data boundary.
2. **Integration pilot:** kết nối một CI tool, một runtime target và một service catalog flow.
3. **Design partner:** onboard vài team đại diện, thu thập feedback và outcome.
4. **Limited production:** mở rộng tới workload có rủi ro được kiểm soát.
5. **Broad adoption:** chuẩn hóa template, policy và support.
6. **Optimization:** cải thiện cost, reliability, integration và developer experience.
7. **Legacy retirement:** chỉ tắt thành phần cũ khi consumer, data và rollback plan đã được xử lý.

### Migration checklist

- Identity/group mapping đã xác minh.
- Role binding và service ownership đã đối chiếu.
- Secret reference và credential đã chuyển hoặc tích hợp an toàn.
- Data classification, residency và retention đã được áp dụng.
- Workflow state và audit history có kế hoạch giữ/export.
- Connector/network permission có scope tối thiểu.
- Runbook, dashboard, on-call và escalation đã sẵn sàng.
- Backup/restore và rollback đã được kiểm tra.
- Owner và người dùng đã được thông báo.
- Exit/rollback criteria được xác định trước rollout.

## 19. Metrics theo dõi chất lượng lựa chọn và vận hành

Sau khi triển khai, cần kiểm tra giả định ban đầu bằng dữ liệu thực tế.

| Chỉ số | Ý nghĩa |
|---|---|
| Time to onboard a team | Thời gian từ yêu cầu tới khi team dùng được IDP |
| Identity provisioning latency | Thời gian đồng bộ user/group và quyền |
| Access denial accuracy | Tỷ lệ allow/deny đúng theo policy test |
| Cross-team isolation findings | Số lỗi truy cập vượt ranh giới |
| Secret exposure incidents | Số sự cố secret lộ trong portal/log/telemetry |
| Data residency compliance | Tỷ lệ data store/backup nằm đúng region |
| Audit completeness | Tỷ lệ action quan trọng có audit đầy đủ |
| Connector availability | Mức sẵn sàng của connector/agent |
| Workflow recovery rate | Tỷ lệ execution phục hồi sau lỗi tạm thời |
| Restore test success | Kết quả kiểm thử backup/restore |
| Data export completeness | Mức đầy đủ của dữ liệu export khi migration |
| TCO per onboarded service/team | Chi phí nền tảng theo đơn vị adoption phù hợp |
| Developer task completion | Tỷ lệ developer tự hoàn tất tác vụ |
| Manual intervention rate | Tỷ lệ workflow cần operator can thiệp |

Metrics cần có denominator, time window, owner và ngưỡng hành động. Không nên coi một dashboard xanh là bằng chứng thay thế cho security test, restore test hoặc audit review.

## 20. Những lỗi lựa chọn thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chọn theo số lượng feature | Bỏ sót hard constraint và operational fit | Requirement gates và PoC theo threat model |
| Coi SaaS luôn rẻ hơn | Bỏ qua license, egress, integration và exit cost | Tính TCO đầy đủ |
| Coi self-hosted luôn an toàn hơn | Bỏ qua patching, backup và vận hành yếu | Đánh giá shared responsibility và evidence |
| Chỉ kiểm tra region database chính | Logs, backup hoặc analytics có thể nằm nơi khác | Lập data flow cho mọi data store |
| Dùng một admin credential cho mọi adapter | Blast radius lớn, khó audit | Workload identity và least privilege |
| Chỉ test login thành công | Bỏ sót cross-team privilege escalation | Negative authorization tests |
| Tin label do client gửi | Metadata tampering làm đổi policy | Source of truth và field-level authorization |
| Không kiểm tra support access | Provider/operator có thể truy cập ngoài kỳ vọng | JIT access, approval và audit |
| Không kiểm tra deletion/exit | Dữ liệu còn tồn tại sau khi kết thúc hợp đồng | Export/deletion evidence và exit clause |
| Chấm điểm trước khi lọc hard constraints | Tổng điểm che giấu điều kiện không đạt | Gate pass/fail trước weighted scoring |
| PoC chỉ demo happy path | Không thấy outage, revoke và partial failure | Threat-driven PoC |
| Không có owner vận hành | Integration lỗi không ai chịu trách nhiệm | RACI, SLO, runbook và escalation |

## Câu hỏi tự kiểm tra

1. Những capability nào cần được đưa vào phạm vi đánh giá IDP?
2. Vì sao cần tách hard constraints khỏi weighted preferences?
3. SaaS, self-hosted, managed control plane và hybrid khác nhau về trách nhiệm vận hành và data boundary như thế nào?
4. Vì sao cần vẽ data flow cho logs, backups, analytics và support bundles ngoài database chính?
5. SAML, OIDC, SCIM và workload identity federation giải quyết những phần nào của identity lifecycle?
6. Vì sao không nên chuyển access token người dùng tới mọi adapter?
7. RBAC, ABAC, resource hierarchy và default-deny hỗ trợ phân quyền đa team ra sao?
8. Tenant isolation cần được kiểm tra ở database, compute, network, identity và storage như thế nào?
9. Data residency khác data sovereignty ở điểm nào?
10. Provider-managed key và customer-managed key có trade-off gì?
11. RPO, RTO, backup restore và deletion evidence cần được xác minh ra sao?
12. Threat model nào đặc biệt quan trọng với IDP có quyền provisioning và deployment?
13. Shared responsibility giữa provider và customer cần được ghi rõ những gì?
14. Decision matrix nên dùng hard gate và weighted scoring theo thứ tự nào?
15. PoC cần kiểm tra những failure mode nào ngoài happy path?
16. Những metric nào chứng minh giải pháp đang vận hành đúng như các giả định lúc lựa chọn?

Đánh giá mô hình triển khai, danh tính, phân quyền và lưu trữ dữ liệu giúp tổ chức nhìn IDP như một control plane có quyền và dữ liệu quan trọng. Khi yêu cầu được phân loại rõ, data flow được truy vết, identity và authorization được kiểm thử, tenant isolation có bằng chứng, storage/retention/DR được xác minh và quyết định được hỗ trợ bởi PoC cùng TCO, tổ chức có thể chọn mô hình phù hợp với rủi ro và năng lực vận hành thực tế.
