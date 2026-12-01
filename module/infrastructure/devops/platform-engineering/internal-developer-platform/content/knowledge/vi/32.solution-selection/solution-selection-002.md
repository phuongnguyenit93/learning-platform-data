# So sánh tự xây, dùng sản phẩm có sẵn và kết hợp nhiều thành phần

## 1. Ba hướng lựa chọn cho Internal Developer Platform

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). IDP thường kết nối service catalog, software templates, self-service API, workflow orchestration, infrastructure provisioning, identity, secrets, policy và observability. Khi tổ chức quyết định triển khai IDP, có ba hướng kiến trúc và đầu tư phổ biến:

1. **Tự xây (build):** tổ chức tự phát triển experience layer và các capability nền tảng cần thiết.
2. **Dùng sản phẩm có sẵn (buy/adopt):** mua hoặc triển khai một sản phẩm/giải pháp đã có, sau đó cấu hình và tích hợp.
3. **Kết hợp nhiều thành phần (hybrid/compose):** dùng sản phẩm hoặc dự án có sẵn cho một số capability, tự xây phần khác và kết nối chúng thành một trải nghiệm thống nhất.

Không có hướng nào luôn tốt hơn. Quyết định phụ thuộc vào mức độ đặc thù của hành trình developer, capability hiện có, toolchain, quy mô, rủi ro, năng lực vận hành và khả năng đầu tư dài hạn. Một tổ chức có thể có đội platform mạnh nhưng vẫn nên mua catalog; tổ chức khác có thể cần tự xây một workflow đặc thù nhưng dùng managed identity, secret manager và CI/CD hiện tại.

Mục tiêu không phải sở hữu nhiều code nhất hoặc mua ít sản phẩm nhất. Mục tiêu là cung cấp một IDP có thể được developer sử dụng, platform team vận hành, security kiểm soát và tổ chức phát triển lâu dài với chi phí hợp lý.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt build, buy/adopt và hybrid/compose ở cấp capability.
2. Xác định phần nào tạo lợi thế khác biệt và phần nào nên dùng dịch vụ chuyên biệt.
3. Thiết kế ranh giới sở hữu giữa platform core, connector và system of record.
4. So sánh chi phí, staffing, vận hành, security, lock-in và tốc độ triển khai.
5. Chọn reference architecture phù hợp với tổ chức.
6. Xây mô hình TCO và phân tích sensitivity theo quy mô.
7. Lập kế hoạch migration/coexistence và tránh thay thế đồng loạt.
8. Thiết kế PoC, decision record và lộ trình triển khai theo giai đoạn.

## 2. Đặt đúng câu hỏi trước khi chọn mô hình

Một yêu cầu như “chúng ta cần developer portal” chưa đủ để quyết định build hay buy. Cần làm rõ tổ chức đang muốn giải quyết vấn đề nào:

- Developer không tìm được template và chuẩn kỹ thuật?
- Tạo repository, môi trường và pipeline đang cần nhiều ticket?
- Các hệ thống cấp resource không có API hoặc không có integration ổn định?
- Service catalog thiếu owner, dependency và lifecycle?
- Golden paths khác nhau giữa các team, gây khó bảo trì?
- Platform team phải hỗ trợ quá nhiều thao tác lặp lại?
- Security muốn kiểm soát identity, secret và policy ở một luồng nhất quán?
- Tổ chức muốn có một sản phẩm nội bộ riêng hay chỉ muốn điều phối toolchain hiện có?

Nếu vấn đề chính là thiếu ownership và dữ liệu service, mua một orchestration platform có thể không giải quyết được. Nếu vấn đề là các workflow lặp lại và có API rõ ràng, tự xây một workflow engine có thể tạo thêm gánh nặng không cần thiết.

### 2.1. Phân biệt outcome với implementation

| Outcome cần đạt | Implementation có thể cân nhắc |
| --- | --- |
| Developer tìm service và owner | Catalog có sẵn hoặc catalog mở rộng |
| Khởi tạo service theo chuẩn | Template/scaffolding engine |
| Provision resource theo policy | IaC, provider controller hoặc cloud API |
| Một trạng thái thống nhất cho workflow | Orchestration engine hoặc service API |
| Identity và secret an toàn | Identity provider, workload federation, secret manager |
| Portal phù hợp hành trình nội bộ | Portal có sẵn, extension hoặc custom UX |

Outcome nên ổn định qua nhiều lựa chọn kỹ thuật. Implementation có thể thay đổi khi PoC hoặc economics cho thấy phương án khác phù hợp hơn.

### 2.2. Xác định quyết định ở cấp nào

Build/buy/hybrid có thể áp dụng riêng cho:

- Toàn bộ IDP product.
- Developer portal và catalog.
- Template/scaffolding.
- Workflow orchestration.
- Provisioning và infrastructure control plane.
- Policy engine.
- Integration framework.
- Analytics và developer experience measurement.

Không nên ép tất cả capability dùng cùng một mô hình sở hữu. Có thể mua portal, dùng catalog engine mã nguồn mở, tự xây một số connector đặc thù và tiếp tục dùng CI/CD, IAM, secrets hiện tại.

## 3. Phân rã IDP thành capability trước khi phân bổ ownership

Để so sánh chính xác, hãy phân rã IDP thành các capability có mục tiêu, data owner và lifecycle riêng. Một sản phẩm có thể cung cấp nhiều capability nhưng không nhất thiết nên là system of record cho tất cả.

### 3.1. Capability map

| Capability | Vai trò | Câu hỏi ownership |
| --- | --- | --- |
| Developer experience | Portal, CLI, API và journey | UX nào cần tùy chỉnh sâu? |
| Service catalog | Metadata, owner, dependency, lifecycle | Nguồn dữ liệu chuẩn ở đâu? |
| Templates | Scaffolding và golden paths | Ai tạo, version và hỗ trợ template? |
| Self-service API | Request và orchestration entry point | Ai enforce authorization? |
| Workflow engine | State, retries, compensation | Có cần custom lifecycle không? |
| Provisioning | Resource creation/update/delete | System of record và state ở đâu? |
| Identity/access | User và workload identity | Có nên dùng IdP/IAM hiện tại? |
| Secrets/PKI | Credential và certificate lifecycle | Có secret manager/CA chuẩn chưa? |
| Policy/governance | Guardrails và exception | Policy source of truth là gì? |
| Observability | Telemetry, SLO, audit | Dùng platform hiện hữu hay tự làm? |
| Analytics | Adoption, journey metrics, cost | Event model và data ownership ra sao? |
| Support/lifecycle | Runbook, upgrade, decommission | Team nào chịu trách nhiệm lâu dài? |

### 3.2. Phân loại capability theo tính chất

**Differentiating capabilities** là phần tạo trải nghiệm hoặc lợi thế riêng cho tổ chức. Ví dụ workflow phê duyệt đặc thù, service lifecycle model, policy integration phức tạp hoặc trải nghiệm thống nhất giữa nhiều hệ thống nội bộ.

**Commodity capabilities** là phần có nhiều giải pháp trưởng thành, tiêu chuẩn hóa và không tạo lợi thế riêng đáng kể. Ví dụ identity federation, secret storage, metrics collection, source control hosting hoặc artifact registry.

**Context-specific capabilities** nằm giữa hai nhóm. Ví dụ service catalog có thể là commodity ở một tổ chức nhỏ, nhưng trở thành phần đặc thù nếu có hàng nghìn service, nhiều data source và ownership graph phức tạp.

### 3.3. Ma trận ownership

Với mỗi capability, ghi một trong các mô hình:

- **Own:** tổ chức sở hữu code, roadmap và vận hành.
- **Configure:** dùng sản phẩm có sẵn, cấu hình và quản trị.
- **Integrate:** sở hữu adapter/connector, không sở hữu system of record.
- **Consume:** sử dụng dịch vụ chuyên biệt qua API.
- **Delegate:** giao vận hành cho vendor hoặc team nền tảng khác.

Một capability có thể có nhiều vai trò: platform team own integration layer, nhưng consume identity service và delegate phần vận hành CA cho security team.

## 4. Hướng tự xây (build)

Tự xây có nghĩa tổ chức chịu trách nhiệm thiết kế, phát triển, kiểm thử, phát hành và vận hành phần mềm IDP. Điều này có thể chỉ áp dụng cho experience layer hoặc bao gồm cả catalog, API và orchestration.

### 4.1. Khi nào tự xây hợp lý

- Journey có nhiều quy trình đặc thù không được sản phẩm hiện có hỗ trợ.
- Tổ chức cần data model hoặc lifecycle khác biệt.
- Có yêu cầu tích hợp nội bộ sâu và API bên ngoài không đáp ứng.
- Cần kiểm soát UX, API contract hoặc deployment model.
- Có đội product/platform engineering ổn định.
- Có ngân sách duy trì qua nhiều năm, không chỉ làm prototype.

### 4.2. Giá trị của tự xây

- Tùy chỉnh theo ngôn ngữ và quy trình của tổ chức.
- Chủ động roadmap và thứ tự ưu tiên.
- Tích hợp trực tiếp với hệ thống nội bộ đặc thù.
- Kiểm soát data model, API và lifecycle.
- Có thể tránh license theo user hoặc execution nếu economics phù hợp.
- Có thể phát triển capability tạo lợi thế riêng.

### 4.3. Chi phí và rủi ro

- Phải xây và vận hành auth, catalog, workflow, audit và UI/API.
- Phải xử lý retry, timeout, concurrency và provider failures.
- Phải duy trì connector khi API hệ thống thay đổi.
- Phải quản lý vulnerability, dependency và upgrade.
- Phải cung cấp docs, support, on-call và migration.
- Có nguy cơ trở thành hệ thống do một vài người hiểu.
- Prototype có thể nhanh, nhưng production readiness tốn nhiều thời gian.

### 4.4. Tự xây không có nghĩa tự viết mọi thành phần

Một đội có thể tự xây portal và orchestration domain, đồng thời dùng:

- OIDC provider cho user authentication.
- Secret manager cho secret storage.
- KMS/HSM cho key operations.
- CI/CD hiện có cho build/deploy.
- IaC engine cho resource provisioning.
- Observability platform cho metrics/logs/traces.

Tự xây nên tập trung vào domain model, workflow và UX tạo giá trị; tránh tự triển khai lại capability tiêu chuẩn nếu không có lý do rõ ràng.

## 5. Hướng dùng sản phẩm có sẵn (buy/adopt)

Buy thường là mua subscription hoặc license cho một sản phẩm thương mại. Adopt có thể là triển khai dự án mã nguồn mở hoặc nền tảng hiện có. Cả hai đều giảm lượng core capability cần tự phát triển, nhưng vẫn cần integration, configuration, governance và operation.

### 5.1. Khi nào buy/adopt phù hợp

- Journey tương đối phổ biến và sản phẩm trưởng thành đáp ứng.
- Cần time-to-value ngắn.
- Tổ chức thiếu năng lực xây và duy trì core platform.
- Vendor/community có roadmap, documentation và support tốt.
- Toolchain có connector phù hợp.
- Tổ chức chấp nhận giới hạn customization.

### 5.2. Giá trị của sản phẩm có sẵn

- Có sẵn core features và UX patterns.
- Có thể hưởng lợi từ kinh nghiệm của nhiều khách hàng.
- Có documentation, release process và ecosystem.
- Giảm effort phát triển một số capability phổ biến.
- Có thể có SLA, support và security process của vendor.
- Dễ thử nghiệm nhanh nếu deployment model phù hợp.

### 5.3. Chi phí và rủi ro

- License/subscription và pricing theo scale.
- Tùy chỉnh bị giới hạn hoặc cần plugin riêng.
- Roadmap và release phụ thuộc vendor/maintainer.
- API/schema proprietary làm tăng lock-in.
- Vendor outage hoặc deprecation ảnh hưởng journey.
- Managed SaaS có thể tạo constraint về data residency/network.
- Open-source cần nội bộ chịu trách nhiệm patch, upgrade và support.

### 5.4. Buy không đồng nghĩa không cần đội platform

Đội platform vẫn cần:

- Product owner xác định journey và roadmap.
- Integration engineers quản lý connectors.
- Security/IAM review permissions và data handling.
- SRE vận hành availability và incident.
- Owners quản lý templates, policies và documentation.
- Support model cho developer và vendor escalation.

Nếu không có ownership nội bộ, sản phẩm có thể được triển khai nhưng không phát triển theo nhu cầu tổ chức.

## 6. Hướng kết hợp (hybrid/compose)

Hybrid kết hợp các capability tự xây, mua, adopt hoặc consume. Mục tiêu là đặt ranh giới sở hữu theo giá trị và năng lực, đồng thời cung cấp một journey nhất quán.

### 6.1. Ví dụ kiến trúc kết hợp

~~~mermaid
flowchart TD
    DEV[Developer] --> UX[Portal and CLI]
    UX --> CAT[Catalog product]
    UX --> API[Custom self-service API]
    API --> WF[Workflow orchestration]
    WF --> TPL[Template engine]
    WF --> SCM[Source control]
    WF --> CICD[Existing CI/CD]
    WF --> IAC[Provisioning and IaC]
    IAC --> CLOUD[Cloud and Kubernetes]
    WF --> IAM[Existing IAM]
    WF --> SEC[Secret manager and PKI]
    WF --> POL[Policy engine]
    CAT --> OBS[Observability and ownership data]
    API --> AUD[Audit and analytics]
~~~

Ví dụ này có portal/catalog mua hoặc adopt, self-service API và orchestration tự xây, còn IAM, CI/CD, secrets và provisioning dùng các hệ thống chuyên biệt hiện có. Đây chỉ là một cách phân bổ; cần kiểm chứng integration contracts và operational ownership.

### 6.2. Lợi ích

- Chọn công cụ phù hợp từng capability.
- Tận dụng investment hiện tại.
- Tự xây phần có tính đặc thù.
- Thay thế từng thành phần mà không phải rewrite toàn bộ.
- Có thể triển khai theo giai đoạn.

### 6.3. Rủi ro

- Tăng số boundary và integration contracts.
- Khó xác định source of truth nếu data model không rõ.
- Debug xuyên nhiều hệ thống phức tạp.
- Mỗi connector có version, auth và failure behavior riêng.
- UX có thể bị phân mảnh.
- Tổng chi phí vận hành có thể lớn dù từng thành phần rẻ.

### 6.4. Hybrid cần một kiến trúc có chủ đích

Không nên chỉ ghép các công cụ đang có rồi gọi đó là IDP. Cần xác định:

- Domain model và service identity chung.
- API/event contract.
- System of record cho từng loại dữ liệu.
- Authorization context xuyên các thành phần.
- Workflow state và correlation ID.
- Error model và reconciliation.
- Ownership, on-call và upgrade responsibilities.

## 7. So sánh ba hướng theo tiêu chí chính

| Tiêu chí | Tự xây | Buy/adopt | Hybrid/compose |
| --- | --- | --- | --- |
| Customization | Rất cao | Theo extension points | Cao ở lớp kết hợp |
| Time to initial value | Thường lâu | Thường nhanh hơn | Phụ thuộc integration |
| Core engineering effort | Cao | Thấp hơn | Trung bình đến cao |
| Integration effort | Nội bộ xây | Theo connector có sẵn | Có thể cao |
| Roadmap control | Nội bộ | Vendor/maintainer | Chia theo component |
| Operational ownership | Nội bộ | Chia sẻ hoặc nội bộ | Nhiều owner |
| Vendor lock-in | Thấp hơn ở core, vẫn có dependency | Có thể cao | Phân tán nhưng phức tạp |
| TCO predictability | Phụ thuộc staffing | Phụ thuộc pricing | Phụ thuộc tổng integration |
| Security control | Linh hoạt, nội bộ chịu trách nhiệm | Theo khả năng sản phẩm | Cần thống nhất boundary |
| Upgrade burden | Nội bộ | Vendor/maintainer và config | Nhiều component |
| Exit/migration | Cần tự duy trì portability | Phụ thuộc export contract | Phụ thuộc coupling |

Không dùng bảng này như một kết luận tuyệt đối. Chấm theo bối cảnh cụ thể, bằng chứng PoC và operating model.

## 8. Chọn ownership theo capability thay vì theo sản phẩm

Một sai lầm thường gặp là chọn một sản phẩm rồi giao toàn bộ trách nhiệm IDP cho vendor hoặc một platform team. Trên thực tế, capability có data owner, risk và lifecycle khác nhau. Phân bổ ownership theo capability giúp tổ chức biết phần nào cần đầu tư, phần nào cần hợp đồng dịch vụ và phần nào cần integration.

### 8.1. Ví dụ phân bổ ownership

| Capability | Mô hình có thể chọn | Lý do |
| --- | --- | --- |
| Portal UX | Buy/adopt + customize | UX nền tảng phổ biến, nội dung nội bộ cần tùy chỉnh |
| Service catalog | Adopt hoặc buy | Có schema/relationship phổ biến, cần tích hợp nguồn dữ liệu |
| Golden path | Own | Phản ánh standards, architecture và policy của tổ chức |
| Self-service API | Own hoặc hybrid | Chứa authorization và domain-specific workflow |
| Workflow engine | Consume/adopt | Durable execution là capability chuyên biệt |
| Provisioning | Adopt/consume | Tận dụng provider ecosystem và state management |
| Identity | Consume | Dùng identity provider có thẩm quyền |
| Secrets/PKI | Consume | Tránh tự lưu/triển khai hệ thống bảo mật cốt lõi |
| Policy rules | Own | Tổ chức sở hữu risk appetite và policy |
| Connector adapters | Own/integrate | Cần mapping và lifecycle theo hệ thống nội bộ |
| Observability | Consume/integrate | Dùng telemetry platform hiện tại |
| Analytics | Hybrid | Dữ liệu event có thể vào data platform chung |

### 8.2. Cần phân biệt product ownership và technical ownership

Product owner chịu trách nhiệm outcomes, user research, prioritization và adoption. Technical owner chịu trách nhiệm architecture, implementation, reliability và security. Vendor manager/procurement chịu trách nhiệm commercial terms, renewal và escalation. Một capability có thể có nhiều vai trò, nhưng không nên để trách nhiệm mơ hồ.

### 8.3. Ranh giới hợp đồng giữa capability

Với mỗi boundary, định nghĩa:

- API hoặc event contract.
- Data schema và version.
- Identity và authorization context.
- Timeout, retry và error semantics.
- Idempotency và reconciliation.
- Ownership và support hours.
- SLO và incident escalation.
- Upgrade/deprecation policy.

Boundary rõ giúp thay một thành phần mà không cần viết lại các thành phần còn lại.

## 9. Reference architecture cho hướng tự xây

Tự xây phù hợp khi tổ chức muốn kiểm soát experience/domain layer. Một reference architecture tốt nên reuse hệ thống chuyên biệt và tránh biến IDP thành một monolith có quyền truy cập mọi thứ.

### 9.1. Các lớp kiến trúc

1. **Experience layer:** portal, CLI, API và documentation.
2. **Domain layer:** service model, ownership, environment, lifecycle và policy context.
3. **Orchestration layer:** durable workflow, state, retries, compensation và events.
4. **Integration layer:** adapters tới SCM, CI/CD, cloud, IAM, secrets và observability.
5. **Systems of record:** provider platforms và enterprise systems.
6. **Control/telemetry layer:** audit, metrics, logs, traces và analytics.

### 9.2. Ranh giới dữ liệu

IDP có thể lưu service metadata và operation state, nhưng không nên tự trở thành source of truth cho mọi resource hoặc credential. Ví dụ:

- Repository source of truth ở SCM.
- Cloud resource state ở provider/IaC state backend.
- Secret value ở secret manager.
- User identity ở organization IdP.
- Certificate status ở PKI.
- Deployment state ở CD/GitOps platform.
- Service ownership có thể ở catalog nếu catalog được chỉ định làm system of record.

### 9.3. Quyền truy cập

Không nên dùng một credential admin duy nhất cho mọi connector. Tách:

- User identity dùng để xác thực và authorize request.
- Platform service identity để vận hành control plane.
- Per-connector identity với scope cụ thể.
- Workload identity cho runtime.
- Break-glass identity cho emergency operations.

Authorization cần được kiểm tra tại self-service API và provider boundary. Portal chỉ là giao diện; ẩn action trong UI không thay thế kiểm tra quyền ở server.

### 9.4. Workflow state và event model

Workflow cần lưu operation ID, target resource reference, generation, actor, state và evidence reference. Không lưu secret values hoặc raw provider response. Event model nên cho phép:

- Theo dõi trạng thái qua nhiều connector.
- Reconcile sau timeout.
- Phát hiện duplicate event.
- Retry có kiểm soát.
- Audit theo service/environment.
- Phục hồi sau worker restart.

### 9.5. Tách control plane khỏi runtime

Developer portal hoặc workflow engine có thể tạm thời unavailable mà workload production vẫn phải tiếp tục chạy. Runtime nên lấy credential và cấu hình theo đường được thiết kế cho workload, không cần gọi portal cho từng request nghiệp vụ.

## 10. Reference architecture cho hướng mua/adopt

Khi dùng sản phẩm có sẵn, kiến trúc cần làm rõ phần nào do sản phẩm sở hữu, phần nào do tổ chức cấu hình và phần nào vẫn do hệ thống khác chịu trách nhiệm.

### 10.1. Kiểm tra deployment model

- SaaS, self-hosted hay hybrid control plane?
- Data plane có chạy trong network của tổ chức không?
- Vendor có thể truy cập metadata hoặc resource nào?
- Plugin/connector chạy ở đâu?
- Secret/credential được giữ hoặc truyền qua những boundary nào?
- Có hỗ trợ private connectivity và network egress control không?
- Backup, retention và region được cấu hình ra sao?

### 10.2. Kiểm tra extension model

- Có public API và SDK không?
- Plugin có lifecycle và permission model rõ không?
- Có thể thay theme, form, workflow và catalog schema không?
- Customization có nằm trong supported extension points không?
- Upgrade có làm mất customizations không?
- Có thể test extension độc lập không?

### 10.3. Kiểm tra product boundaries

Hỏi rõ sản phẩm sở hữu:

- Catalog data và search index.
- Workflow definitions và execution history.
- Template source/version.
- Secrets hoặc chỉ secret references.
- Identity mappings và permissions.
- Audit records và analytics.

Nếu một sản phẩm vừa lưu metadata vừa gọi provider APIs, cần hiểu nó giữ credential nào và có thể truy cập resource nào.

### 10.4. Managed service không loại bỏ trách nhiệm tổ chức

Tổ chức vẫn cần quản lý:

- Tenant configuration và access.
- Data classification và retention.
- Vendor support/escalation.
- Integration secrets và scopes.
- Plugin security.
- Template/policy governance.
- Exit/export strategy.

### 10.5. Open-source adoption

Với dự án mã nguồn mở, đánh giá:

- Maintainer activity và governance.
- Release cadence và security advisories.
- License obligations.
- Dependency health.
- Extension ecosystem.
- Compatibility policy.
- Commercial support options.
- Khả năng fork/upgrade nếu upstream thay đổi.

Việc source code có thể đọc không có nghĩa tổ chức có năng lực duy trì fork lâu dài.

## 11. Reference architecture cho hướng hybrid/compose

Hybrid cần một integration backbone và domain model đủ ổn định để nhiều component cùng tham gia một journey.

### 11.1. Các pattern kết hợp

**Portal + custom workflow**

Portal/catalog có sẵn cung cấp discovery và UX; custom service điều phối các quy trình nội bộ. Phù hợp khi catalog phổ biến nhưng workflow có policy đặc thù.

**Custom portal + managed services**

Tổ chức sở hữu UX và domain model, nhưng consume identity, secrets, CI/CD, provisioning và observability. Phù hợp khi experience là khác biệt chính.

**Catalog federation**

Nhiều hệ thống vẫn giữ source of truth của mình; catalog tổng hợp service metadata và relationships. Phù hợp với tổ chức nhiều team/cloud nhưng cần data freshness và conflict rules.

**Workflow composition**

Một orchestration layer điều phối workflow engines và provider controllers hiện có. Phù hợp khi không muốn thay provisioning/CI engines nhưng cần lifecycle thống nhất.

### 11.2. Integration backbone

Có thể dùng API gateway, event bus hoặc adapter layer. Lựa chọn phụ thuộc vào:

- Có cần synchronous request/response hay asynchronous events.
- Event volume và ordering.
- Retry/replay requirements.
- Authentication và authorization propagation.
- Observability/correlation.
- Backpressure và failure isolation.

Không cần đưa event bus vào mọi kiến trúc. Một vài API đồng bộ có thể đủ cho pilot; eventing trở nên quan trọng khi có nhiều producer/consumer và workflow dài.

### 11.3. Canonical domain model

Một model tối thiểu có thể gồm:

- Service.
- Component.
- Team/owner.
- Environment.
- Resource.
- Dependency.
- Credential binding reference.
- Deployment.
- Workflow operation.
- Policy decision.

Không ép mọi hệ thống nguồn phải dùng cùng schema. Adapter có thể map schema bên ngoài vào canonical model và giữ source reference.

### 11.4. Chống coupling xuyên component

- Không để portal gọi trực tiếp mọi provider API.
- Không để catalog sở hữu workflow execution state nếu không có lifecycle rõ.
- Không để workflow engine trở thành secret store.
- Không để connector ghi metadata vào system of record ngoài quyền được cấp.
- Không để component phụ thuộc vào database schema nội bộ của component khác.
- Dùng API/event contract và compatibility tests.

## 12. Operating model và năng lực đội ngũ

Build/buy/hybrid khác nhau rõ nhất ở trách nhiệm vận hành sau ngày go-live. Đánh giá cần tính năng lực hiện có và khả năng giữ người, không chỉ số lượng engineer ban đầu.

### 12.1. Các vai trò cần có

| Vai trò | Công việc |
| --- | --- |
| Platform product manager | Research, roadmap, outcomes và prioritization |
| Platform architect | Target architecture, standards và integration boundaries |
| Platform engineers | Core, API, workflow và runtime |
| Integration engineers | Connector, adapters, contract tests |
| Developer experience engineer | Portal/CLI/docs/usability |
| Platform SRE | Availability, capacity, on-call và DR |
| Security engineer | Threat model, IAM, secrets, policy và audit |
| Template/golden path owner | Version, docs, support và migration |
| Vendor/service manager | Contract, support, renewal và escalation |

Một nhóm nhỏ có thể kiêm nhiều vai trò, nhưng cần xác định ai chịu trách nhiệm cho mỗi capability.

### 12.2. Staffing theo mô hình

**Build:** cần đội product và engineering bền vững, gồm core/API, integrations, UX, SRE và security. Không ước lượng chỉ dựa trên số người viết prototype.

**Buy/adopt:** cần ít core developers hơn, nhưng vẫn cần product owner, integration/extension owners, security review, SRE và vendor support owner.

**Hybrid:** cần năng lực ở cả platform core và integration lifecycle. Có nguy cơ cần nhiều người hơn nếu ranh giới không rõ hoặc customizations tăng nhanh.

### 12.3. Bus factor và continuity

Đánh giá:

- Có bao nhiêu người hiểu core architecture?
- Có runbook, ADR và integration contracts không?
- Có quy trình onboarding maintainer mới?
- Có automated tests và reproducible environments không?
- Vendor escalation có phụ thuộc một contact?
- Connector/template có owner dự phòng không?

Một hệ thống chỉ một người biết cách deploy hoặc debug là rủi ro bất kể build hay buy.

### 12.4. Support model

Định nghĩa:

- L1: docs, self-service help và known issues.
- L2: platform support và connector troubleshooting.
- L3: product/vendor/provider engineering.
- On-call và escalation severity.
- Support hours và expected response.
- Incident communication và status page.

Nếu vendor cung cấp SLA cho product core, SLA đó không tự động bao gồm lỗi do connector nội bộ hoặc provider downstream.

## 13. Tính TCO theo vòng đời

Chi phí IDP phải được tính trên một horizon đủ dài, thường nhiều năm. Chi phí build ban đầu thấp hơn license không có nghĩa tổng chi phí thấp hơn.

### 13.1. Nhóm chi phí

| Nhóm | Build | Buy/adopt | Hybrid |
| --- | --- | --- | --- |
| Product/core engineering | Cao | Thấp hơn | Trung bình |
| License/subscription | Thấp hoặc không có | Có thể cao | Có thể có |
| Infrastructure | Nội bộ | SaaS hoặc self-hosted | Kết hợp |
| Integration | Tự phát triển | Connector/config | Nhiều adapter |
| Upgrade/security patch | Nội bộ | Vendor/maintainer + config | Nhiều component |
| Support/on-call | Nội bộ | Chia sẻ/vendor | Nhiều owner |
| Migration/exit | Tự kiểm soát nhưng vẫn tốn | Theo export contract | Theo từng boundary |
| Developer effort còn lại | Phụ thuộc journey | Phụ thuộc fit | Phụ thuộc integration quality |

### 13.2. Công thức TCO

\[
\text{TCO}_{N\ năm} =
\text{Build/Implementation}+
\text{License}+
\text{Infrastructure}+
\text{Integration}+
\text{Operations}+
\text{Support}+
\text{Migration/Exit}
\]

Tính cùng một horizon và cùng giả định về số developer, service, workflow, environment, connector và mức support.

### 13.3. Chi phí build

Bao gồm:

- Research/product design.
- Architecture và core implementation.
- Catalog/data model.
- Workflow/API.
- Connectors và tests.
- Security review và threat modeling.
- CI/CD, deployment và observability.
- Docs, onboarding và support.
- Maintenance, patching, upgrades và migration.

Prototype chỉ là một phần nhỏ. TCO production phải tính cả chi phí duy trì capability trong suốt vòng đời.

### 13.4. Chi phí buy/adopt

Bao gồm:

- License/subscription và pricing tiers.
- Self-hosted infrastructure nếu có.
- Implementation/consulting.
- Connector customization.
- Training và change management.
- Premium support.
- Upgrade compatibility.
- Data export và exit.

Với open-source, không có license fee không đồng nghĩa không có chi phí; cần tính platform operations, patching và support.

### 13.5. Chi phí hybrid

Bao gồm:

- License của component được mua.
- Core integration/domain layer.
- Adapter và contract tests.
- Vận hành từng component.
- Cross-system observability.
- Incident coordination.
- Upgrade sequencing và compatibility.
- Migration của nhiều data model.

Chi phí lớn nhất đôi khi là debug và thay đổi xuyên nhiều boundary, không phải license.

### 13.6. Cost of not solving

Đưa vào mô hình:

- Ticket thủ công và giờ platform team.
- Developer waiting time.
- Rework do cấu hình không nhất quán.
- Resource idle hoặc orphaned.
- Incident impact do thiếu owner/metadata.
- Audit/compliance effort.

Không cộng toàn bộ thời gian chờ thành chi phí tiền mặt nếu không có cơ sở. Dùng range và công khai assumption.

## 14. Mô hình kinh tế theo quy mô

Mô hình có thể tốt ở 50 service nhưng không còn phù hợp ở 2.000 service. Ngược lại, một platform tự xây có thể chưa hợp lý ở giai đoạn đầu nhưng hiệu quả khi quy mô và đặc thù tăng.

### 14.1. Các biến số

- Số developer active.
- Số team và service.
- Số environment/service.
- Số workflow executions.
- Số connector và provider.
- Số template/golden paths.
- Tỷ lệ self-service success.
- Effort vận hành và support.
- License tier và unit pricing.

### 14.2. Chi phí tăng theo user và execution

Một số sản phẩm tính theo user, một số theo workflow execution, resource hoặc connector. Cần mô hình hóa nhiều kịch bản:

- Tăng trưởng bình thường.
- Onboarding/migration burst.
- Nhiều preview environments.
- Workflow retry tăng khi provider lỗi.
- Thêm cloud/region/team.

Pricing theo execution có thể tăng bất ngờ khi workflow có retry loop hoặc preview environment được tạo liên tục.

### 14.3. Economies of scale và complexity

Khi số service tăng, template và automation tốt có thể giảm marginal cost. Nhưng số connector, exception, data source và service archetype cũng có thể tăng complexity. Không giả định cost per service luôn giảm.

### 14.4. Break-even analysis

So sánh:

- Chi phí cố định đầu tư ban đầu.
- Chi phí biến đổi theo user/service/workflow.
- Cost avoided từ manual work.
- Chi phí integration và maintenance.
- Chi phí migration/exit.

Điểm hòa vốn chỉ có ý nghĩa khi giả định adoption và usage thực tế. Nếu developer không sử dụng platform, benefit dự kiến không thành hiện thực.

## 15. Rủi ro và khả năng quản lý lock-in

Build, buy và hybrid đều có dependency. Tự xây có thể lock-in vào data model và code nội bộ; buy có thể lock-in vào vendor; hybrid có thể lock-in vào integration graph.

### 15.1. Vendor lock-in

- Proprietary API/schema.
- Pricing và renewal terms.
- Workflow definition format.
- Plugin SDK và extension runtime.
- Identity/permission model.
- Export limitations.
- Data egress và support dependency.

### 15.2. Internal lock-in

- Core chỉ có một maintainer.
- Custom code không có test hoặc docs.
- Domain model gắn chặt với một provider.
- Workflow logic phân tán trong scripts không versioned.
- Không có migration path hoặc API compatibility.
- Chỉ một người có quyền vận hành.

### 15.3. Integration lock-in

- Component phụ thuộc trực tiếp database schema của nhau.
- Connector dùng proprietary event format.
- Shared credentials làm thay một provider rất khó.
- Workflow engine lưu state không export được.
- Catalog ID không có mapping tới source systems.

### 15.4. Portability strategy

- Giữ service identity và resource references ổn định.
- Version canonical metadata schema.
- Export catalog, relationships và workflow definitions.
- Tách secrets khỏi platform; chỉ lưu binding references.
- Dùng API contracts và adapters.
- Giữ IaC/source definitions trong repository do tổ chức kiểm soát.
- Test export/migration định kỳ.

### 15.5. Chấp nhận lock-in có chủ đích

Không cần loại mọi vendor-specific feature. Hãy ghi:

- Giá trị nhận được.
- Phạm vi phụ thuộc.
- Chi phí thay thế.
- Điều kiện exit.
- Dữ liệu có thể export.
- Thời gian migration ước lượng.
- Người chịu trách nhiệm.

## 16. Security và compliance theo mô hình sở hữu

Mỗi mô hình tạo ra một ranh giới trách nhiệm khác nhau. Tổ chức cần hiểu ai vận hành component, ai giữ dữ liệu, ai có quyền truy cập và ai chịu trách nhiệm khi có incident.

### 16.1. Build

Tổ chức chịu trách nhiệm thiết kế và vận hành:

- Authentication/authorization.
- Secure development lifecycle.
- Dependency/vulnerability management.
- Secret handling và key management.
- Audit, retention và data protection.
- Incident response và disaster recovery.

Build tăng quyền kiểm soát nhưng cũng tăng trách nhiệm.

### 16.2. Buy/managed service

Kiểm:

- Shared responsibility model.
- Vendor access và support access.
- Data processing/location/retention.
- Encryption và key ownership.
- Tenant isolation.
- Audit export.
- Incident notification và breach handling.
- Subprocessors và supply chain.

Không giả định vendor certification tự động chứng minh mọi use case của tổ chức đã an toàn.

### 16.3. Open-source adoption

Kiểm:

- License và provenance.
- Dependency scanning.
- Release/security response.
- Image/build integrity.
- Maintainer access.
- Plugin trust.
- Patch turnaround và support.

### 16.4. Hybrid

Security boundary có thể đi qua nhiều team/vendor. Cần:

- End-to-end identity propagation.
- Per-connector credentials.
- Data classification xuyên event/log.
- Central audit correlation.
- Shared incident runbook.
- Ownership rõ khi lỗi nằm giữa hai provider.

### 16.5. Threat model theo kiến trúc

Hỏi:

- Component nào có quyền provision/delete resource?
- Component nào có thể đọc secret references hoặc values?
- Plugin có thể truy cập gì?
- Nếu catalog bị sửa owner thì authorization có bị ảnh hưởng không?
- Nếu workflow bị replay, có tạo duplicate hoặc privilege escalation không?
- Nếu connector credential bị lộ, blast radius là gì?
- Nếu vendor/operator account bị compromise thì containment ở đâu?

## 17. Migration, coexistence và tránh thay thế đồng loạt

Build, buy hoặc hybrid đều cần chuyển từ cách làm hiện tại sang target model. Một chương trình IDP có thể thất bại nếu cố thay portal, catalog, provisioning, CI/CD và IAM trong một lần.

### 17.1. Phân loại tài sản hiện có

Với mỗi hệ thống/capability, xác định:

- Giữ nguyên và tích hợp.
- Mở rộng hệ thống hiện tại.
- Thay thế bằng sản phẩm mới.
- Tự xây adapter hoặc capability bổ sung.
- Retire sau khi consumer đã migrate.

Không mặc định hệ thống cũ phải bị thay thế chỉ vì đã chọn IDP.

### 17.2. Coexistence model

Trong thời gian chuyển đổi:

- Catalog mới có thể ingest metadata từ nhiều nguồn.
- Team hiện hữu tiếp tục dùng pipeline cũ.
- Golden path mới chỉ áp dụng cho service type đã hỗ trợ.
- Workflow có thể gọi cả API cũ và mới.
- Legacy service được onboard theo maturity level.
- Manual path có thể tồn tại có kiểm soát trong thời gian migration.

### 17.3. Migration sequence

1. Chuẩn hóa service identity, owner và metadata.
2. Tích hợp catalog/discovery.
3. Chọn một journey có giá trị cao để tự động hóa.
4. Tích hợp provisioning và CI/CD.
5. Bổ sung identity, secrets, policy và observability.
6. Đo adoption, failure và developer effort.
7. Mở rộng sang service archetypes khác.
8. Retire manual paths khi replacement đã được chứng minh.

### 17.4. Điều kiện retire hệ thống cũ

- Consumer đã chuyển hoặc có owner chấp nhận exception.
- Data/resource ownership đã được xác định.
- Audit/history cần giữ đã được export.
- Credential/integration cũ đã revoke.
- Rollback window đã qua.
- Support và runbook mới hoạt động.
- Chi phí vận hành cũ thực sự được loại bỏ.

Nếu vẫn duy trì cả hệ thống cũ và mới lâu dài, phải tính chi phí coexistence vào TCO.

## 18. Template và golden path trong từng mô hình

Template thường là nơi build/buy/hybrid gặp nhau. Dù dùng portal nào, tổ chức vẫn phải sở hữu standards và quyết định template nào được hỗ trợ.

### 18.1. Template ownership

Tổ chức nên sở hữu:

- Supported service archetypes.
- Default security/reliability configuration.
- Versioning và deprecation.
- Documentation và examples.
- Owner và support route.
- Migration guidance.

Vendor có thể cung cấp template engine hoặc starter templates, nhưng không nên tự quyết định standards nội bộ.

### 18.2. Build

Có thể tự phát triển template engine nếu cần domain-specific generation hoặc workflow đặc thù. Cần quản lý template schema, validation, version compatibility, secrets-safe output và generated code lifecycle.

### 18.3. Buy/adopt

Đánh giá khả năng:

- Template parameters và conditional forms.
- Dynamic lookup từ catalog/API.
- Validation và policy evaluation.
- Version pinning và update.
- Generated repository lifecycle.
- Hook/extension security.
- Migration giữa template versions.

### 18.4. Hybrid

Có thể dùng scaffolding product nhưng lưu templates trong repository do tổ chức quản lý. Workflow custom có thể gọi template engine, sau đó provision resource qua hệ thống hiện có. Cần đảm bảo template không phụ thuộc vào private plugin khó thay thế.

### 18.5. Đo chất lượng golden path

- Tỷ lệ developer hoàn tất journey.
- Tỷ lệ generated service còn tuân chuẩn.
- Số exception phát sinh.
- Thời gian cập nhật template.
- Tỷ lệ service nâng cấp theo supported version.
- Support tickets theo template.

## 19. Catalog và data model: mua, dùng hay tự xây?

Service catalog thường là capability đầu tiên được cân nhắc khi chọn IDP, nhưng catalog chỉ có giá trị nếu dữ liệu đáng tin và gắn với lifecycle.

### 19.1. Dùng catalog có sẵn khi

- Entity model đáp ứng service, component, API, resource và ownership.
- Có ingestion từ SCM, cloud, CI/CD và observability.
- Có relationship/dependency model đủ dùng.
- Search và permission phù hợp.
- Có lifecycle metadata và API.

### 19.2. Mở rộng catalog khi

- Core entity model tốt nhưng thiếu một số field/relationship.
- Cần scorecard hoặc workflow action đặc thù.
- Có API/plugin model được hỗ trợ.
- Customization không làm fork core hoặc gây upgrade drift.

### 19.3. Tự xây catalog khi

- Domain model thực sự đặc thù.
- Catalog có logic graph/lifecycle không thể mở rộng hợp lý.
- Có năng lực search, data ingestion, schema evolution và operations.
- TCO dài hạn có cơ sở.

### 19.4. Data governance

- Mỗi field có source of truth.
- Owner có thể được xác minh và transfer.
- Relationship có provenance.
- Stale data có trạng thái rõ.
- Duplicate entities được xử lý.
- Deleted resource có tombstone nếu cần.
- Access control áp dụng cả UI và API.

### 19.5. Federation hay centralization

Central catalog có thể giúp tìm kiếm và analytics, nhưng không nhất thiết sở hữu mọi dữ liệu. Federation cho phép từng domain giữ source of truth và chia sẻ metadata. Chọn theo freshness, ownership, query needs và failure behavior.

## 20. Provisioning và orchestration: ranh giới cần cân nhắc

Một IDP không nên tự triển khai lại provisioning engine nếu IaC/provider controllers hiện tại đã trưởng thành. Tuy nhiên, chỉ gọi một API tạo resource cũng chưa đủ để quản lý lifecycle.

### 20.1. Dùng provisioning engine có sẵn khi

- Có provider coverage phù hợp.
- State management và drift detection đáp ứng.
- Có module/provider governance.
- Có policy checks và secure credential handling.
- Hỗ trợ plan/apply/destroy theo approval.

### 20.2. Tự xây orchestration khi

- Workflow nối nhiều system of record.
- Có domain-specific approvals và lifecycle.
- Cần trạng thái tổng hợp, retry và compensation.
- Có nhu cầu self-service API riêng.

### 20.3. Tránh xây lại IaC engine

Nếu tự viết resource state, dependency graph, drift detection và provider abstraction, tổ chức đang tạo một provisioning platform mới. Cần chứng minh capability gap và cost trước khi chọn.

### 20.4. Workflow orchestration khác provisioning

Workflow orchestration quản lý chuỗi bước, approval, timeout và trạng thái tổng thể. Provisioning engine quản lý desired state của resource. Chúng có thể phối hợp:

- Workflow nhận request và authorize.
- Policy đánh giá request.
- Provisioner thực thi resource change.
- Workflow theo dõi operation và reconcile.
- Catalog cập nhật metadata.

### 20.5. Failure semantics

Tiêu chí phải kiểm:

- Timeout sau khi provider đã tạo resource.
- Retry không tạo duplicate.
- Cancel operation có dọn partial resources không.
- Provider rate limit/outage được xử lý thế nào.
- Drift có được reconcile không.
- Delete có kiểm shared dependencies không.
- Audit có correlation ID xuyên các bước không.

## 21. Commercial, procurement và vendor management

Buy/adopt thường cần đánh giá hợp đồng và vendor risk. Những điều này có thể ảnh hưởng khả năng vận hành và exit nhiều hơn tính năng trên brochure.

### 21.1. Commercial model

Kiểm:

- Pricing unit và volume tiers.
- Minimum commitment và renewal.
- Overage charges.
- Support tiers.
- Professional services.
- Training và sandbox license.
- Data egress và export fees.
- Price protection và termination terms.

### 21.2. Service commitments

- Availability SLO/SLA và exclusions.
- Support response theo severity.
- Maintenance windows.
- Incident notification.
- Recovery objectives.
- API rate limits.
- Deprecation notice.
- Upgrade windows và backward compatibility.

### 21.3. Vendor risk

- Financial/operational viability.
- Security certifications và audit reports.
- Subprocessors và supply chain.
- Data handling/residency.
- Access by vendor support personnel.
- Vulnerability disclosure and remediation.
- Business continuity và disaster recovery.

### 21.4. Exit clauses

Hợp đồng nên làm rõ:

- Data export format và timeframe.
- Deletion certification.
- Transition support.
- Continued read-only access nếu cần.
- Pricing khi chuyển tiếp.
- Ownership của custom extensions và data.
- Notice period và renewal deadlines.

### 21.5. Open-source license

Review license obligations, redistribution, modification, attribution, patent clauses và dependency licenses. Khi cần, nhờ legal/procurement review. Không suy ra quyền thương mại hoặc nghĩa vụ phân phối chỉ từ việc repository public.

## 22. Framework quyết định theo bối cảnh

Có thể dùng một chuỗi câu hỏi để chọn mô hình trước khi đi vào vendor shortlist.

### 22.1. Câu hỏi chiến lược

1. Journey nào tạo giá trị lớn nhất?
2. Capability nào thực sự khác biệt?
3. Hệ thống hiện tại có thể được tái sử dụng?
4. Có API/integration ổn định không?
5. Đội ngũ có đủ năng lực vận hành core platform không?
6. Data/security constraints có loại trừ SaaS hoặc một số mô hình không?
7. TCO theo quy mô và horizon ra sao?
8. Exit/migration có khả thi không?

### 22.2. Decision tree tham khảo

~~~mermaid
flowchart TD
    A[Define journey and outcomes] --> B{Existing product meets mandatory needs?}
    B -- No --> C{Distinctive capability justifies internal ownership?}
    C -- Yes --> D[Build the missing domain capability]
    C -- No --> E[Search/adopt another component or redesign scope]
    B -- Yes --> F{Existing toolchain integration is adequate?}
    F -- Yes --> G[Buy/adopt and configure]
    F -- No --> H{Can integration layer close the gap?}
    H -- Yes --> I[Hybrid: adopt core and own adapters/workflows]
    H -- No --> J[Build or replace the constrained capability]
~~~

Đây là heuristic để cấu trúc thảo luận, không phải công thức tự động. Security gates, operating capacity và TCO có thể thay đổi kết quả.

### 22.3. Khi nào nên chọn build

- Capability tạo khác biệt rõ.
- Product fit gap lớn và có bằng chứng.
- Team có năng lực product/engineering/SRE/security.
- Có ngân sách duy trì dài hạn.
- Giá trị kiểm soát/customization vượt cost và risk.

### 22.4. Khi nào nên chọn buy/adopt

- Journey phổ biến và product fit cao.
- Time-to-value quan trọng.
- Vendor/maintainer có support và roadmap đáng tin.
- Tùy chỉnh trong extension points là đủ.
- TCO và exit terms chấp nhận được.

### 22.5. Khi nào nên chọn hybrid

- Một số capability phổ biến đã có sản phẩm tốt.
- Journey cần integration hoặc policy đặc thù.
- Có thể thiết kế boundary và canonical model rõ.
- Team có năng lực duy trì integration layer.
- Có thể triển khai/migrate theo từng capability.

## 23. Không chọn mô hình theo quy mô đơn thuần

Quy mô ảnh hưởng economics nhưng không quyết định một mình. Một tổ chức nhỏ có regulatory constraints và workflow rất đặc thù có thể cần tự xây một lớp điều phối. Một tổ chức lớn có thể buy/adopt nếu sản phẩm đáp ứng tốt và toolchain chuẩn hóa.

### 23.1. Tổ chức nhỏ hoặc mới xây platform

Ưu tiên:

- Time-to-value.
- Ít operational burden.
- Toolchain đơn giản.
- Managed capabilities nếu phù hợp policy.
- Một hoặc hai golden paths có outcome rõ.

Không xây catalog, workflow engine và identity service cùng lúc khi chưa có nhu cầu chứng minh.

### 23.2. Tổ chức đang tăng trưởng

Ưu tiên:

- Chuẩn hóa service model.
- Tích hợp các system of record.
- Ownership và support.
- Template governance.
- Automation cho request lặp lại.
- Metrics và cost visibility.

Hybrid có thể hợp lý nếu đã có nhiều nền tảng và không muốn migration đồng loạt.

### 23.3. Tổ chức lớn/regulated

Ưu tiên:

- Isolation và delegated administration.
- Audit, data residency và policy enforcement.
- Multi-region/multi-cloud.
- Lifecycle và exception governance.
- Vendor risk và exit.
- Integration ownership và incident model.

Không giả định enterprise product tự động giải quyết các yêu cầu đặc thù; cần PoC và evidence.

## 24. Quyết định dựa trên capability gap

Một cách thực tế là đánh giá mỗi capability theo fit hiện tại, gap, criticality và cost to close.

### 24.1. Capability fit matrix

| Capability | Current state | Gap | Criticality | Candidate response |
| --- | --- | --- | --- | --- |
| Catalog | Có metadata cơ bản | Thiếu dependency/lifecycle | High | Adopt/extend |
| Template | Repo templates rời rạc | Thiếu version governance | High | Own templates, use engine |
| Workflow | Manual tickets | Thiếu orchestration | High | Adopt engine + custom workflow |
| IAM/secrets | Enterprise services | Integration chưa đủ | Critical | Consume and integrate |
| Observability | Tool hiện hữu | Metadata không đồng bộ | High | Integrate |
| Analytics | Không có baseline | Thiếu event model | Medium | Build metrics layer |

### 24.2. Ước lượng gap closure

Với từng gap, ghi:

- Có thể cấu hình không?
- Có extension point không?
- Cần adapter hay custom core?
- Effort initial và maintenance?
- Risk/security impact?
- Có làm khó upgrade không?
- Có thể giải quyết bằng thay đổi journey thay vì thêm code không?

### 24.3. Chọn nơi đầu tư

Ưu tiên tự sở hữu capability khi:

- Gap ảnh hưởng outcome chiến lược.
- Không có sản phẩm phù hợp.
- Có domain knowledge nội bộ quan trọng.
- Có năng lực vận hành.
- Đầu tư tạo giá trị qua nhiều journey.

Ưu tiên consume capability khi:

- Có chuẩn hoặc dịch vụ trưởng thành.
- Tự xây không tạo khác biệt.
- Rủi ro vận hành cao.
- Có API và support đáp ứng.

## 25. Tình huống A: tổ chức mới bắt đầu xây IDP

### 25.1. Bối cảnh

Một tổ chức có 12 team engineering, khoảng 80 service và một cụm Kubernetes chính. Developer tạo repository qua source control, deploy bằng CI/CD hiện tại và xin namespace/database qua ticket. Chưa có service catalog đáng tin, nhưng đã có enterprise IAM, secret manager và observability.

### 25.2. Capability gaps

- Catalog/ownership: chưa có system of record rõ.
- Template: có một số repository mẫu nhưng không có version governance.
- Workflow: request thủ công và không có trạng thái chung.
- Provisioning: đã có IaC modules và cloud team quản lý.
- IAM/secrets: đã có hệ thống chuẩn, cần integration.
- Observability: có nền tảng, cần đăng ký service metadata.

### 25.3. Hướng phù hợp

Một hướng hybrid có thể phù hợp:

- Adopt catalog/portal đã trưởng thành.
- Tổ chức tự sở hữu golden paths và service metadata conventions.
- Dùng workflow engine hiện có hoặc dịch vụ orchestration.
- Gọi IaC modules đã được phê duyệt.
- Consume IAM, secret manager và observability hiện tại.

Tổ chức chưa cần tự xây toàn bộ portal hoặc provisioning engine. Capability cần đầu tư đầu tiên là ownership, template governance và workflow nối các ticket lặp lại.

### 25.4. Pilot

Chọn một journey tạo service web staging. Đo time-to-first-deploy, số manual handoffs, success rate và developer effort. Nếu catalog ingestion và workflow không đáp ứng được service model, thử extension hoặc một component khác trước khi viết custom core.

## 26. Tình huống B: nhiều cloud, nhiều CI/CD và hệ thống nội bộ

### 26.1. Bối cảnh

Một tổ chức lớn có workload trên hai cloud, Kubernetes self-managed và VM legacy. Các đơn vị dùng nhiều CI/CD engines, nhiều identity boundaries và các quy trình production approval khác nhau.

### 26.2. Rủi ro của một sản phẩm all-in-one

Một sản phẩm có thể hỗ trợ một cloud/CI engine rất tốt nhưng chỉ hỗ trợ read-only hoặc connector hạn chế cho các hệ thống khác. Nếu ép chuẩn hóa toàn bộ trước khi có migration plan, dự án IDP sẽ biến thành chương trình thay toolchain kéo dài.

### 26.3. Hướng phù hợp

Hybrid/compose có thể giữ:

- Một portal/catalog experience chung.
- Canonical service metadata và ownership model.
- Adapter riêng cho từng cloud và CI/CD.
- Existing IAM và secret managers theo trust boundary.
- Policy layer chung cho các mandatory controls.
- Golden paths theo service archetype và platform domain.

### 26.4. Ranh giới cần thiết

- Không gom mọi cloud credential vào một admin account.
- Không ép tất cả CI engine vào cùng một abstraction nếu semantics khác nhau.
- Catalog giữ source references và freshness metadata.
- Connector có owner và contract tests riêng.
- Workflow có correlation ID xuyên nhiều hệ thống.
- Provider-specific capability được biểu diễn có kiểm soát.

### 26.5. Điều kiện chọn

Chỉ chọn hybrid nếu có đội integration/platform đủ năng lực duy trì adapter và xử lý incident xuyên hệ thống. Nếu không, giới hạn scope ở một số journey phổ biến trước, sau đó mở rộng theo domain.

## 27. Tình huống C: legacy estate và nhiều mức trưởng thành

### 27.1. Bối cảnh

Một tổ chức có service mới trên Kubernetes, ứng dụng trên VM, batch jobs và hệ thống on-premises. Một số team có pipeline tự động, một số team vẫn release thủ công. Không thể chuyển tất cả workload cùng lúc.

### 27.2. Hướng lựa chọn

Catalog và discovery có thể là capability chung; provisioning và deployment path cần theo archetype. IDP không cần ép mọi workload dùng cùng runtime. Có thể adopt catalog, own metadata conventions và compose workflow theo loại service.

### 27.3. Migration theo maturity

| Maturity | Capability IDP |
| --- | --- |
| Level 0: unknown | Đăng ký service, owner và support contact |
| Level 1: discoverable | Catalog, dependencies, docs và runbook |
| Level 2: standardized | Template, CI/CD conventions và observability |
| Level 3: self-service | Provisioning, identity và workflow automation |
| Level 4: governed lifecycle | Policy, scorecard, rotation và decommission automation |

Đây là ví dụ phân tầng. Tổ chức cần định nghĩa maturity dựa trên standards và risk của mình.

### 27.4. Không nhầm catalog coverage với automation maturity

Một service được ghi vào catalog không có nghĩa đã được self-service. Catalog cần thể hiện capability/maturity thực tế và nguồn dữ liệu. Nếu không, dashboard adoption sẽ phóng đại mức độ thành công.

### 27.5. Exit criteria cho legacy migration

- Owner và dependency rõ.
- Runtime/deployment path có support owner.
- Credential và resource lifecycle được kiểm soát.
- Runbook và observability đủ dùng.
- Có plan chuyển hoặc retire manual workflow.
- Exception còn lại có owner và review date.

## 28. Thiết kế PoC so sánh ba mô hình

PoC cần kiểm tra giả thuyết build/buy/hybrid với cùng journey và cùng acceptance criteria. Không để mỗi phương án demo một use case khác nhau.

### 28.1. Chọn một journey chuẩn

Ví dụ: developer tạo service API mới từ template, provision staging, cấp workload identity/secret binding, deploy pipeline và xuất hiện đầy đủ trong catalog.

### 28.2. So sánh cách triển khai

**Option A — Build**

- Tự phát triển portal/API/catalog/workflow cần thiết.
- Reuse identity, secrets, CI/CD và IaC hiện tại.
- Ghi effort implementation và maintenance.

**Option B — Buy/adopt**

- Dùng sản phẩm hoặc dự án có sẵn cho portal/catalog/workflow.
- Cấu hình connector và templates.
- Ghi giới hạn extension và license/operations.

**Option C — Hybrid**

- Dùng catalog/portal có sẵn.
- Tự xây domain workflow/API và một số adapters.
- Reuse provider systems và IaC.

### 28.3. Giữ điều kiện thử nghiệm nhất quán

- Cùng service archetype và environment.
- Cùng identity, permission và policy.
- Cùng source control/CI/CD/provisioning systems.
- Cùng acceptance criteria.
- Cùng số lượng developer tham gia.
- Cùng failure scenarios.
- Ghi rõ phần mocked hoặc chưa tích hợp.

### 28.4. PoC scenarios

| Scenario | Điều cần chứng minh |
| --- | --- |
| Happy path | Tạo service và deploy thành công |
| Unauthorized request | Server-side authorization hoạt động |
| Provider timeout | Workflow reconcile và không duplicate |
| Partial failure | Có thể cleanup/continue đúng |
| Secret handling | Không lộ marker trong logs/output/history |
| Template update | Versioning và migration |
| Catalog drift | Source-of-truth và reconciliation |
| Decommission | Identity/resource riêng được thu hồi |
| Platform outage | Workflow state và runtime degradation |

### 28.5. Đo cả build effort và operate effort

Ghi:

- Thời gian setup và integration.
- Số dòng custom code chỉ như thông tin tham khảo, không phải outcome.
- Số connector cần tự duy trì.
- Thời gian debug lỗi.
- Thời gian upgrade/configuration.
- Staffing cần để on-call.
- Developer task completion và satisfaction.
- TCO range theo 1, 3 và 5 năm nếu phù hợp.

## 29. Mẫu decision matrix

Một decision matrix nên tách mandatory gates, weighted criteria, evidence confidence và remediation cost.

### 29.1. Mandatory gate table

| Gate | Build | Buy/adopt | Hybrid |
| --- | --- | --- | --- |
| Organization SSO | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Scoped authorization | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Secret-safe workflow | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Required integrations | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Audit export | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |
| Data/hosting constraints | Pass/Fail + evidence | Pass/Fail + evidence | Pass/Fail + evidence |

### 29.2. Weighted criteria table

| Criterion | Weight | Build score | Buy/adopt score | Hybrid score |
| --- | ---: | ---: | ---: | ---: |
| Journey fit | 20 |  |  |  |
| Integration depth | 20 |  |  |  |
| Security/governance | 15 |  |  |  |
| Reliability/operability | 15 |  |  |  |
| Extensibility | 10 |  |  |  |
| TCO | 10 |  |  |  |
| Portability/exit | 5 |  |  |  |
| Time to value | 5 |  |  |  |
| **Total** | **100** |  |  |  |

Điểm phải đi kèm evidence reference và confidence. Nếu một phương án fail gate, không xếp hạng nó bằng điểm tổng.

### 29.3. Ghi trade-off

Với mỗi phương án, ghi:

- Lợi ích lớn nhất.
- Gap lớn nhất.
- Rủi ro không thể giảm hoàn toàn.
- Chi phí custom/remediation.
- Năng lực vận hành cần có.
- Điều kiện exit.
- Lý do chấp nhận hoặc loại.

## 30. Decision record cho lựa chọn build/buy/hybrid

Mẫu dưới đây giúp lưu bối cảnh, alternatives, decision và điều kiện review.

~~~yaml
decision:
  id: idp-build-buy-hybrid-001
  title: Choose an IDP ownership and sourcing model
  status: proposed
context:
  primary_journey: create-provision-secure-deploy-service
  outcomes:
    - reduce_time_to_first_deploy
    - reduce_manual_handoffs
    - improve_service_ownership
    - preserve_security_and_audit
capability_strategy:
  portal: adopt
  catalog: adopt_and_extend
  golden_paths: own
  workflow_domain: own
  orchestration_engine: consume
  provisioning: consume_existing_iac
  identity_and_secrets: consume_enterprise_services
  integrations: own_adapters
alternatives:
  - build
  - buy_or_adopt
  - hybrid_compose
decision:
  selected_model: hybrid_compose
  rationale:
    - existing_toolchain_is_retained
    - internal_workflows_need_customization
    - core_capabilities_are_available
risks:
  - connector_maintenance
  - cross_system_observability
  - catalog_data_consistency
mitigations:
  - assign_connector_owners
  - version_integration_contracts
  - test_reconciliation
review:
  owner: platform_product_owner
  date: to_be_set
  next_checkpoint: pilot_exit_review
~~~

Mẫu chỉ mang tính minh họa, không phải quyết định mặc định. Decision record thật cần alternatives considered, mandatory gate evidence, TCO, staffing, risk acceptance, approvers và ngày review.

## 31. Kế hoạch triển khai theo giai đoạn

### 31.1. Giai đoạn 1 — Discovery và architecture

- Chọn journey và persona ưu tiên.
- Đo baseline.
- Lập capability map và current-state inventory.
- Xác định system of record và integration constraints.
- Chấm capability gaps.
- Đề xuất build/buy/hybrid theo capability.

### 31.2. Giai đoạn 2 — PoC và decision

- Chọn shortlist.
- Chạy cùng journey và acceptance tests.
- Kiểm mandatory gates.
- Ước lượng TCO/staffing.
- Kiểm vendor/maintainer risk.
- Ghi decision record.

### 31.3. Giai đoạn 3 — Foundation

- Thiết lập identity, authorization và audit.
- Chuẩn hóa service metadata.
- Thiết lập connector contracts.
- Chọn workflow/provisioning boundaries.
- Xây hoặc cấu hình một golden path.
- Tạo observability và support model.

### 31.4. Giai đoạn 4 — Pilot

- Onboard cohort đại diện.
- Đo task success, elapsed time và handoffs.
- Kiểm provider failures và recovery.
- Thu feedback.
- Đóng các security/operational gaps.

### 31.5. Giai đoạn 5 — Scale and optimize

- Mở rộng service archetypes.
- Mở rộng connectors theo ưu tiên.
- Retire manual workflows đã được thay thế.
- Tối ưu TCO và reliability.
- Review vendor contracts/upgrade.
- Đo outcome theo chu kỳ.

## 32. Quản lý thay đổi và adoption

IDP là thay đổi cách developer làm việc. Dù giải pháp kỹ thuật tốt, adoption vẫn có thể thấp nếu quy trình chuyển đổi không có người hỗ trợ.

### 32.1. Adoption plan

- Xác định early adopters và champion.
- Công bố supported golden paths và giới hạn.
- Cung cấp quickstart và troubleshooting.
- Có office hours hoặc support channel.
- Thu feedback theo journey.
- Công khai roadmap và known issues.

### 32.2. Không ép adoption bằng policy trước khi platform sẵn sàng

Chỉ bắt buộc dùng golden path khi:

- Path đã được hỗ trợ và có owner.
- Security/reliability controls đã kiểm.
- Có migration path cho service hiện hữu.
- Có exception process hợp lý.
- Có support và escalation.

### 32.3. Retire manual path

Để tránh duy trì hai cách làm mãi mãi:

- Xác định manual path và owner.
- Công bố ngày retire.
- Đo usage và blockers.
- Hỗ trợ migration.
- Chỉ retire khi replacement đạt acceptance.

## 33. Các sai lầm thường gặp khi so sánh build, buy và hybrid

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chọn theo xu hướng hoặc thương hiệu | Mô hình không giải quyết pain point | Bắt đầu từ journey và capability gaps |
| So sánh toàn bộ platform như một khối | Bỏ lỡ cơ hội phân bổ ownership theo capability | Phân rã capability |
| Cho rằng build không có license cost là rẻ | Bỏ qua staffing, support và upgrades | Tính TCO theo vòng đời |
| Cho rằng buy không cần platform team | Không ai sở hữu integrations và roadmap | Gán product/technical owners |
| Gọi ghép nhiều công cụ là hybrid | Integration thiếu contract và support | Thiết kế domain model và boundaries |
| Tự xây identity/secret storage không cần thiết | Tăng security risk và maintenance | Consume hệ thống chuyên biệt |
| Dùng một admin credential cho mọi connector | Blast radius lớn | Per-connector identity và scope |
| Custom fork core của vendor | Upgrade khó và support bị ảnh hưởng | Dùng extension points |
| Đánh giá open-source chỉ theo stars | Bỏ qua maintainer, license và support | Kiểm governance và release health |
| Không tính chi phí coexistence | TCO thấp giả tạo | Tính migration/dual-run |
| Thay toàn bộ toolchain một lần | Dự án kéo dài, adoption thấp | Rollout theo journey/capability |
| Không có exit strategy | Lock-in khó xử lý | Export/migration test từ đầu |
| Không thử failure scenarios | Demo thành công nhưng production dễ lỗi | Test timeout, partial failure, retry |
| Không đo developer effort | Chỉ biết platform đã cài | Đo journey outcomes |
| Không có decision owner | Trade-off không được chốt | Gán người quyết định |

## 34. Workshop: chọn mô hình cho một IDP

### 34.1. Bối cảnh

Một tổ chức có 40 team, 600 service, hai cloud providers, Kubernetes và VM legacy. Có enterprise IAM, secret manager, CI/CD và observability. Developer phải mở nhiều ticket để tạo service; platform team có 6 engineer và không thể vận hành thêm nhiều hệ thống cốt lõi.

### 34.2. Nhiệm vụ nhóm

1. Chọn ba journey có impact cao.
2. Lập capability map và phân loại differentiating/commodity/context-specific.
3. Xác định system of record hiện tại.
4. Phân bổ Own, Configure, Integrate, Consume hoặc Delegate.
5. Thiết kế một reference architecture build, một buy/adopt và một hybrid.
6. Ước lượng staffing/TCO trong ba năm.
7. Chọn PoC journey và failure scenarios.
8. Ghi mandatory gates và decision owner.

### 34.3. Các câu hỏi thảo luận

- Có cần tự xây portal không?
- Catalog có thể adopt và extend không?
- Workflow nào thực sự đặc thù?
- Có thể giữ CI/CD và IaC hiện tại không?
- Ai sẽ sở hữu connector?
- Có đủ capacity cho on-call và upgrades không?
- Nếu vendor tăng giá hoặc ngừng dịch vụ thì sao?
- Nếu service legacy không thể migrate thì IDP hỗ trợ thế nào?

### 34.4. Deliverables

- Capability ownership map.
- Three-option architecture diagrams.
- TCO/staffing assumptions.
- Risk register.
- PoC plan và acceptance criteria.
- Decision record.

## 35. Câu hỏi tự kiểm tra

1. Build, buy/adopt và hybrid khác nhau ở trách nhiệm nào?
2. Vì sao cần phân rã IDP thành capability trước khi chọn mô hình?
3. Differentiating capability và commodity capability khác nhau thế nào?
4. Vì sao tự xây portal không có nghĩa tự xây identity/secret manager?
5. Buy/adopt vẫn cần những vai trò nội bộ nào?
6. Rủi ro lớn nhất của hybrid/compose là gì?
7. Canonical domain model giúp giảm coupling ra sao?
8. Vì sao phải tách control plane khỏi runtime?
9. TCO cần tính những chi phí nào theo vòng đời?
10. Break-even analysis phụ thuộc những giả định nào?
11. Vendor lock-in, internal lock-in và integration lock-in khác nhau ra sao?
12. Shared responsibility model cần được xem xét thế nào?
13. Migration/coexistence giúp giảm rủi ro gì?
14. Khi nào nên giữ legacy service trong IDP?
15. PoC phải dùng cùng journey và acceptance criteria vì sao?
16. Làm thế nào đo build effort và operate effort?
17. Vì sao không nên dùng một admin credential cho mọi connector?
18. Khi nào nên retire manual path?
19. Ai là decision owner và ai cần tham gia review?
20. Điều kiện nào cho phép scale pilot?

## 36. Checklist nghiệm thu lựa chọn build/buy/hybrid

### 36.1. Strategy và capability

- [ ] Journey, persona và outcome được xác định.
- [ ] Scope quyết định được ghi rõ.
- [ ] IDP được phân rã thành capability.
- [ ] Differentiating, commodity và context-specific capabilities được phân loại.
- [ ] Ownership được gán theo capability.
- [ ] System of record và data owner được xác định.

### 36.2. Architecture và integration

- [ ] Có reference architecture cho phương án được chọn.
- [ ] API/event contracts và canonical model được định nghĩa.
- [ ] Identity và authorization được phân scope.
- [ ] Connector có owner, tests và lifecycle.
- [ ] Workflow có retry, idempotency và reconciliation.
- [ ] Control plane được tách khỏi runtime.
- [ ] Data ownership và failure boundaries rõ.

### 36.3. Economics và operating model

- [ ] TCO tính license, build, integration, operations, support và exit.
- [ ] Staffing và on-call được ước lượng.
- [ ] Bus factor và continuity được đánh giá.
- [ ] Pricing theo user/service/execution được mô hình hóa.
- [ ] Break-even assumptions được ghi.
- [ ] Cost of not solving được ước lượng thận trọng.

### 36.4. Security và risk

- [ ] Shared responsibility và vendor access được review.
- [ ] Secret/identity/key boundaries được kiểm.
- [ ] Plugin/connector permissions có scope.
- [ ] Audit, retention và incident handling có owner.
- [ ] Vendor, internal và integration lock-in được đánh giá.
- [ ] Portability/export được test.
- [ ] Risk register có mitigation và owner.

### 36.5. PoC, decision và rollout

- [ ] Các phương án dùng cùng journey và acceptance criteria.
- [ ] Happy path và failure/recovery scenarios đã chạy.
- [ ] Developer đại diện tự thực hiện task.
- [ ] Build/operate effort và TCO được ghi.
- [ ] Decision record nêu alternatives và rationale.
- [ ] Pilot success/exit criteria được xác định.
- [ ] Migration/coexistence và legacy paths có kế hoạch.
- [ ] Support, docs và adoption plan sẵn sàng.

## 37. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, lựa chọn giữa tự xây, dùng sản phẩm có sẵn và kết hợp nhiều thành phần là quyết định về ownership, capability và operating model. Tự xây phù hợp khi tổ chức cần kiểm soát sâu một capability khác biệt và có đội ngũ duy trì. Buy/adopt phù hợp khi sản phẩm trưởng thành đáp ứng journey và giảm đáng kể thời gian tạo giá trị. Hybrid phù hợp khi tổ chức có toolchain và hệ thống chuyên biệt cần giữ lại, nhưng vẫn cần một experience và workflow thống nhất.

Không nên chọn một mô hình cho toàn bộ IDP chỉ vì nó dễ giải thích. Hãy phân rã capability, xác định source of truth, phân bổ Own/Configure/Integrate/Consume/Delegate, thiết kế integration contracts và tính TCO theo vòng đời. PoC cần cùng journey, cùng điều kiện và failure tests; decision record cần ghi trade-off, staffing, risk, exit và owner.

**Một IDP bền vững sở hữu đúng phần tạo giá trị khác biệt, tiêu dùng những capability chuyên biệt đã trưởng thành và kết nối các thành phần bằng ranh giới dữ liệu, quyền truy cập và trách nhiệm vận hành rõ ràng.**
