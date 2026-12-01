# Xây tiêu chí lựa chọn từ hành trình người dùng và yêu cầu tích hợp

## 1. Bắt đầu từ công việc developer cần hoàn thành

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Một IDP có thể bao gồm service catalog, software templates, self-service API, workflow orchestration, policy guardrails, integrations và các capability vận hành. Khi lựa chọn hoặc xây dựng giải pháp, câu hỏi đầu tiên không phải là công cụ nào có nhiều tính năng nhất, mà là **developer đang cố hoàn thành công việc gì, đang mắc ở đâu và hệ thống cần kết nối với những gì để hoàn thành công việc đó**.

Ví dụ, một developer muốn tạo một service mới. Hành trình hiện tại có thể gồm xin repository, tìm template, yêu cầu namespace, tạo database, xin secret, cấu hình pipeline, đăng ký DNS, thêm dashboard, xin quyền production và chờ nhiều nhóm xử lý. Mỗi bước có portal, biểu mẫu và owner khác nhau. Một IDP có thể kết nối các bước này thành một luồng có hướng dẫn, trạng thái rõ ràng và policy nhất quán.

Nếu chỉ lựa chọn theo danh sách tính năng như “có catalog, có template, có Kubernetes integration”, tổ chức có thể chọn một sản phẩm có nhiều checkbox nhưng vẫn không hoàn thành được hành trình của developer. Catalog có thể không phản ánh owner thật; template có thể không tích hợp hệ thống cấp quyền; pipeline có thể không nhận workload identity; self-service API có thể tạo resource nhưng không đăng ký observability hoặc support ownership.

Vì vậy, tiêu chí lựa chọn cần bắt đầu từ **user journey, outcomes và integration requirements**, sau đó mới chuyển thành capability, quality attributes, constraints và bằng chứng kiểm chứng được.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định persona, job-to-be-done và hành trình developer cần cải thiện.
2. Thu thập pain points, baseline và outcome có thể đo lường.
3. Chuyển journey thành functional requirements và quality attributes.
4. Lập bản đồ tích hợp với source control, CI/CD, cloud, Kubernetes, IAM, secrets, observability và ITSM.
5. Phân biệt điều kiện bắt buộc, tiêu chí chấm điểm và giả định cần kiểm chứng.
6. Xây scoring model có trọng số, ngưỡng loại và nguồn bằng chứng.
7. So sánh build, buy, adopt và compose theo TCO, risk, capability và operating model.
8. Thiết kế PoC dựa trên journey thật và lập decision record có thể kiểm tra.

## 2. Vì sao lựa chọn theo hành trình người dùng

IDP là một sản phẩm nội bộ. Giá trị của nó thể hiện ở việc developer hoàn thành công việc nhanh hơn, ít phải chờ và ít phải hiểu chi tiết của từng nền tảng hạ tầng. Nếu thiết kế lựa chọn chỉ từ góc nhìn của platform team, giải pháp có thể tối ưu cho quản trị nhưng tạo thêm bước cho người dùng.

### 2.1. Feature checklist không mô tả outcome

Hai giải pháp đều có “service catalog”, nhưng một giải pháp có thể:

- Chỉ lưu metadata và link tới hệ thống khác.
- Có ownership, dependency, lifecycle, scorecard và action tích hợp.
- Đồng bộ từ repository và cloud resources.
- Hỗ trợ self-service workflow theo service context.

Tên tính năng giống nhau không có nghĩa capability và trải nghiệm giống nhau. Tiêu chí cần hỏi **developer có thể làm gì, trong bao lâu, với bao nhiêu bước và có cần rời khỏi hành trình hay không**.

### 2.2. Journey làm rõ điểm giao giữa nhiều hệ thống

Một hành trình tạo service thường đi qua:

1. Khám phá template và chuẩn kỹ thuật.
2. Khởi tạo repository và service metadata.
3. Cấp runtime, database, queue hoặc storage.
4. Tạo identity và secret bindings.
5. Tạo pipeline, build và deploy.
6. Thiết lập observability, alert và ownership.
7. Xin promotion/production access theo policy.
8. Vận hành, thay đổi, scale và decommission.

Mỗi bước có một hoặc nhiều hệ thống sở hữu. Journey giúp thấy nơi cần integration, dữ liệu nào phải trao đổi và ai là source of truth.

### 2.3. Giải pháp tốt không nhất thiết tự làm mọi thứ

Một IDP có thể điều phối công cụ chuyên biệt hiện có thay vì thay thế tất cả. Ví dụ:

- Source control tiếp tục quản lý repository và review.
- CI/CD tiếp tục build/test/deploy.
- Cloud provider tiếp tục quản lý resource.
- Secret manager tiếp tục lưu credential.
- Identity provider tiếp tục xác thực user/workload.
- Observability platform tiếp tục lưu metrics/logs/traces.

IDP cung cấp một experience và policy layer thống nhất, gọi API/automation của các hệ thống này. Tiêu chí lựa chọn phải đánh giá khả năng tích hợp và điều phối, không chỉ khả năng thay thế.

## 3. Xác định phạm vi quyết định lựa chọn

Trước khi chấm điểm, phải nói rõ tổ chức đang lựa chọn điều gì. “Chọn IDP” có thể có nhiều phạm vi khác nhau.

### 3.1. Các kiểu quyết định

| Phạm vi | Câu hỏi cần trả lời |
| --- | --- |
| **Platform product** | Mua/adopt một developer portal hay tự xây experience layer? |
| **Catalog** | Chọn catalog nào, hay dùng catalog hiện tại và mở rộng? |
| **Template/scaffolding** | Dùng template engine nào và quản lý version ra sao? |
| **Workflow/orchestration** | Dùng workflow engine, GitOps hay self-service API? |
| **Provisioning** | Dùng Terraform/OpenTofu, Crossplane, cloud APIs hay platform-specific controller? |
| **Policy** | Policy-as-code, admission controls, approval workflow và exception management thế nào? |
| **Integration layer** | Connector framework, event bus, API gateway hay adapter riêng? |
| **Operating model** | Team nào sở hữu platform, connectors, golden paths và support? |

### 3.2. Xác định in-scope và out-of-scope

Ví dụ một quyết định có thể chỉ chọn developer portal và catalog, trong khi CI/CD, cloud provisioning và secret manager đã được chuẩn hóa. Nếu không ghi rõ, nhà cung cấp có thể chấm điểm dựa trên tính năng không nằm trong quyết định, hoặc PoC bị mở rộng thành thay toàn bộ toolchain.

Ghi rõ:

- Capability sẽ được lựa chọn.
- Hệ thống hiện có sẽ giữ vai trò gì.
- Tích hợp nào là bắt buộc.
- Phần nào sẽ do tổ chức tự phát triển.
- Các environment/team nằm trong pilot.
- Những thay đổi tổ chức hoặc migration không thuộc phạm vi.

### 3.3. Phân biệt quyết định chiến lược và quyết định kỹ thuật

Quyết định chiến lược có thể chọn hướng adopt managed platform, build internal product hoặc compose nhiều thành phần. Quyết định kỹ thuật tiếp theo mới chọn API model, plugin, database, workflow engine, deployment pattern và integration adapters. Không nên chốt chi tiết kỹ thuật trước khi thống nhất outcomes và operating model.

## 4. Xác định persona và job-to-be-done

Một IDP phục vụ nhiều nhóm. Mỗi nhóm có mục tiêu, quyền hạn và kỳ vọng khác nhau. Tiêu chí lựa chọn cần phản ánh các persona chính, nhưng không cần xây một portal riêng cho từng người.

### 4.1. Persona thường gặp

| Persona | Công việc chính | Nhu cầu/điểm đau thường gặp |
| --- | --- | --- |
| **Application developer** | Tạo, chạy, thay đổi và debug service | Không biết bắt đầu ở đâu; chờ resource/access; thiếu hướng dẫn |
| **Tech lead/architect** | Chọn pattern, review design và chuẩn kỹ thuật | Khó biết service nào tuân chuẩn; khó tái sử dụng mẫu tốt |
| **Platform engineer** | Xây và vận hành platform capabilities | Ticket thủ công, connector rời rạc, khó quản lý drift |
| **SRE/operations** | Đảm bảo reliability, capacity và incident readiness | Thiếu owner, runbook, telemetry và lifecycle visibility |
| **Security/IAM** | Quản lý identity, policy, secrets và audit | Quyền không nhất quán, thiếu bằng chứng và exception tracking |
| **Engineering manager** | Quản lý năng suất, chi phí và delivery risk | Không có số liệu journey, adoption và bottleneck |
| **Service owner** | Chịu trách nhiệm service trong production | Khó tìm dependency, người trực và trạng thái lifecycle |

### 4.2. Viết job-to-be-done

Một job-to-be-done nên mô tả bối cảnh, động lực và outcome, ví dụ:

> Khi cần tạo một service mới cho một sản phẩm, developer muốn khởi tạo từ một template được hỗ trợ, có repository, runtime, secret bindings, pipeline và ownership đúng chuẩn, để có thể triển khai một thay đổi đầu tiên mà không phải tự tìm owner của từng hệ thống nền tảng.

Job này tốt hơn một yêu cầu như “cần portal có template wizard”, vì nó không áp đặt một giao diện hoặc công nghệ cụ thể.

### 4.3. Viết job theo nhóm người dùng

**Developer**

- Tìm template phù hợp với ngôn ngữ/runtime.
- Tạo service và môi trường.
- Cấp dependency theo policy.
- Triển khai và xem trạng thái.
- Tìm hướng dẫn xử lý lỗi.

**Platform engineer**

- Tạo và version golden paths.
- Quản lý connector, policy và template.
- Quan sát workflow failures.
- Phát hành thay đổi an toàn.

**Security/SRE**

- Xem owner, access, dependency và compliance evidence.
- Áp dụng guardrails.
- Xử lý exception và incident.
- Thu hồi resource/identity khi decommission.

### 4.4. Tránh persona chung chung

“Developer” không phải một persona duy nhất. Một team mới tạo service, một team migrate legacy app và một team vận hành hàng trăm workload có nhu cầu khác nhau. Cần phân biệt novice/expert, greenfield/migration, stateless/stateful, cloud-native/legacy và mức criticality.

## 5. Khám phá hành trình hiện tại

Journey mapping phải dựa trên công việc thực tế. Phỏng vấn và workshop hữu ích, nhưng cần đối chiếu ticket, pipeline logs, provisioning timestamps, support requests và quan sát người dùng.

### 5.1. Thu thập bằng chứng

- Phỏng vấn developer, tech lead, platform, SRE và security.
- Quan sát một developer thực hiện task từ đầu tới cuối.
- Xem ticket/request và thời gian chờ approval.
- Đo thời gian tạo repository/resource/pipeline.
- Phân tích pipeline failures và manual retries.
- Xem số lần chuyển hệ thống hoặc đổi context.
- Thu thập pain points theo service type và environment.

Không chỉ hỏi “bạn muốn tính năng gì?”. Hỏi lần gần nhất họ hoàn thành tác vụ, bước nào chậm, phải hỏi ai, lỗi gì xuất hiện và họ dùng workaround nào.

### 5.2. Journey map mẫu: tạo service mới

| Stage | Developer làm gì | Hệ thống/đội liên quan | Pain point có thể gặp |
| --- | --- | --- | --- |
| Discover | Tìm chuẩn và template | Wiki, portal, platform team | Không biết mẫu nào được hỗ trợ |
| Bootstrap | Tạo repo và metadata | Source control, catalog | Nhập lại thông tin nhiều lần |
| Provision | Xin namespace/database/queue | Cloud, Kubernetes, ticketing | Chờ nhiều owner, thiếu status |
| Secure | Xin identity và secret | IAM, PKI, secret manager | Credential thủ công, scope khó hiểu |
| Build | Tạo pipeline và test | CI/CD, registry | Cấu hình khác nhau giữa repo |
| Deploy | Đẩy lên environment | CD/GitOps, cloud | Không biết lỗi nằm ở đâu |
| Operate | Dashboard, alert, ownership | Observability, on-call | Thiếu metadata và runbook |
| Retire | Xóa service/resource | Cloud, IAM, data owners | Credential và resource bị bỏ sót |

### 5.3. Đo từng stage

Với mỗi stage, ghi:

- Start/end event có thể quan sát.
- Active time và waiting time.
- Số lần chuyển hệ thống.
- Số lần nhập lại dữ liệu.
- Manual intervention và approval.
- Failure/retry rate.
- Owner và dependency.
- Mức độ hài lòng hoặc perceived effort.

Tách active time khỏi elapsed time. Một thao tác mất 10 phút nhưng chờ approval 2 ngày cần được ưu tiên khác với thao tác mất 2 giờ nhưng hoàn toàn tự động.

### 5.4. Journey tương lai

Thiết kế target journey từ outcome:

1. Developer chọn loại service và environment.
2. IDP hiển thị template/policy phù hợp.
3. Developer cung cấp thông tin tối thiểu.
4. IDP xác thực identity và quyền.
5. Workflow gọi connector cấp repository/resource/secret.
6. Pipeline được cấu hình và deploy.
7. Catalog cập nhật owner/dependency/status.
8. Developer nhận trạng thái, lỗi và next action.

Không bắt buộc tất cả phải là một click. Một approval có kiểm soát vẫn có thể nằm trong golden path nếu người dùng biết lý do, owner và trạng thái chờ.

## 6. Chuyển pain points thành outcomes và measures

Tiêu chí lựa chọn cần gắn với một outcome có thể kiểm chứng. Nếu không có baseline, nhóm có thể đánh giá dựa trên cảm nhận hoặc demo đẹp.

### 6.1. Outcome statement

Ví dụ:

- Giảm elapsed time từ service request tới deploy đầu tiên.
- Giảm số ticket thủ công cần để tạo service chuẩn.
- Tăng tỷ lệ service có owner, dashboard và runbook ngay khi provision.
- Giảm lỗi do cấu hình pipeline/identity không nhất quán.
- Tăng tỷ lệ resource được decommission cùng credential liên quan.
- Giảm thời gian platform team xử lý request lặp lại.

### 6.2. Metric gắn với journey

| Outcome | Metric gợi ý | Cách diễn giải |
| --- | --- | --- |
| Onboarding nhanh hơn | Time to first successful deploy | Tính từ request/creation tới deploy đạt |
| Ít thao tác thủ công | Manual handoffs per service | Số lần chuyển cho người/đội khác |
| Self-service tốt hơn | Self-service completion rate | Tỷ lệ workflow hoàn tất không cần ticket thủ công ngoài policy |
| Ít lỗi hơn | Provisioning failure/retry rate | Lỗi theo stage và nguyên nhân |
| Vận hành tốt hơn | Owner/observability coverage | Service có owner, dashboard, alert và runbook |
| Security tốt hơn | Policy compliance at creation | Tỷ lệ resource đáp ứng guardrails ngay từ đầu |
| Lifecycle tốt hơn | Decommission completeness | Credential/resource riêng được thu hồi có bằng chứng |
| Developer effort thấp hơn | Developer satisfaction/effort score | Cảm nhận theo tác vụ, không chỉ khảo sát chung |

### 6.3. Định nghĩa metric rõ ràng

Với mỗi metric, ghi:

- Event bắt đầu và kết thúc.
- Population và exclusion.
- Environment/service type.
- Data source và owner.
- Sampling/aggregation.
- Baseline, target và review period.
- Các yếu tố có thể làm metric sai lệch.

Ví dụ **time_to_first_deploy** không nên tính từ lúc tạo repository nếu một số team đã có repository trước đó. Cần định nghĩa một điểm bắt đầu nhất quán và phân biệt deploy đầu tiên thành công với deploy đầu tiên được thử.

### 6.4. Không tối ưu metric gây hại

Nếu chỉ tối ưu tốc độ provision, platform có thể bỏ qua security approval hoặc cấp quyền quá rộng. Nếu chỉ tối ưu adoption, team có thể bị ép dùng golden path không phù hợp. Cần cân bằng developer speed, reliability, security, operability, cost và user autonomy.

## 7. Chuyển journey thành yêu cầu có thể kiểm chứng

Sau khi hiểu journey và outcome, chuyển từng pain point thành requirement. Requirement tốt mô tả hành vi hoặc thuộc tính có thể quan sát; tránh mô tả implementation quá sớm.

### 7.1. Functional requirements

Functional requirements mô tả capability mà giải pháp cần cung cấp:

- Tìm và xem service/template theo loại, owner, maturity và supported runtime.
- Khởi tạo service từ template có version và lifecycle.
- Tạo repository, metadata và ownership.
- Provision infrastructure qua API hoặc IaC.
- Cấp workload identity, secret binding và certificate theo policy.
- Khởi tạo CI/CD và deploy theo environment.
- Hiển thị workflow state, logs đã redact và next action.
- Quản lý approval, exception và policy decision.
- Đồng bộ dependency, resource status và owner vào catalog.
- Hỗ trợ update, scale, rotate, decommission và audit.

### 7.2. Quality attributes

Quality attributes mô tả giải pháp phải hoạt động tốt như thế nào:

| Attribute | Câu hỏi lựa chọn |
| --- | --- |
| Usability | Developer có hoàn thành task mà không cần biết internals không? |
| Reliability | Workflow có retry, recovery và idempotency không? |
| Availability | Portal/API/control plane có đáp ứng mục tiêu vận hành không? |
| Performance | Search, catalog và self-service action có latency phù hợp không? |
| Security | Identity, authorization, secrets và audit có đáp ứng threat model không? |
| Scalability | Có phục vụ số service, team, workflow và event dự kiến không? |
| Extensibility | Có thể thêm template/connector mà không fork core không? |
| Operability | Có metrics, logs, traces, runbook và upgrade path không? |
| Portability | Có giảm phụ thuộc không cần thiết vào một vendor/platform không? |
| Accessibility | Giao diện và CLI/API có thể dùng được với nhóm người dùng đa dạng không? |

### 7.3. Constraint và assumption

Constraint là giới hạn phải tuân thủ, ví dụ:

- Chỉ được chạy trong network/region nhất định.
- Phải tích hợp identity provider hiện tại.
- Không được đưa secret plaintext qua control plane.
- Phải hỗ trợ Kubernetes và một số legacy deployment.
- Dữ liệu catalog/audit phải lưu ở vị trí được phép.

Assumption là điều đang giả định nhưng cần xác minh, ví dụ API của một hệ thống nội bộ sẽ ổn định, team IAM có thể cung cấp workload federation hoặc vendor hỗ trợ plugin version hiện tại. Không biến assumption thành requirement đã được xác nhận.

### 7.4. Requirement có acceptance criteria

Ví dụ:

**Requirement:** Developer có thể tạo service web từ template được hỗ trợ và triển khai staging mà không tạo ticket thủ công cho từng hệ thống nền tảng.

**Acceptance criteria:**

- Developer được xác thực bằng identity tổ chức.
- Template tạo repository và catalog entity có owner.
- Provisioning gọi API/IaC đã được duyệt.
- Secret được tham chiếu qua binding, không xuất hiện trong output.
- Pipeline build/test/deploy thành công.
- Catalog hiển thị status, owner và links tới logs/dashboard.
- Lỗi có reason code, correlation ID và hướng xử lý.

### 7.5. Phân biệt requirement và solution

| Requirement | Implementation có thể có |
| --- | --- |
| Developer tìm service và owner | Catalog, search index, metadata ingestion |
| Tạo service theo chuẩn | Template/scaffolder |
| Cấp resource theo policy | Terraform/OpenTofu, Crossplane, cloud API |
| Theo dõi workflow | Workflow engine, event model, status API |
| Kiểm soát quyền | OIDC, RBAC/ABAC, policy engine |
| Quan sát service | Metrics/logs/traces integration |

Không nên viết requirement là “phải dùng sản phẩm X” trừ khi đó là constraint đã được quyết định từ trước.

## 8. Lập bản đồ yêu cầu tích hợp

IDP hiếm khi thay thế toàn bộ toolchain. Khả năng tích hợp quyết định liệu platform có nối được các hệ thống hiện có thành một hành trình nhất quán hay không.

### 8.1. Integration map tổng thể

~~~mermaid
flowchart LR
    D[Developer] --> P[IDP Portal / CLI / API]
    P --> C[Service Catalog]
    P --> W[Workflow Orchestrator]
    W --> SCM[Source Control]
    W --> CI[CI/CD]
    W --> IAC[Provisioning / IaC]
    IAC --> K8S[Kubernetes / Cloud]
    W --> IAM[Identity / IAM]
    W --> SM[Secret Manager / PKI]
    W --> POL[Policy Engine]
    C --> OBS[Observability]
    C --> ITSM[ITSM / Change]
    W --> AUD[Audit / Event Store]
    CI --> REG[Artifact Registry]
    CI --> K8S
~~~

Sơ đồ là mô hình khái niệm. Trong thực tế, hệ thống có thể trao đổi trực tiếp qua API, event bus, GitOps hoặc provider controllers. Điều quan trọng là xác định data owner, authentication, failure semantics và cách đối soát.

### 8.2. Source control integration

Đánh giá:

- Tạo repository/project và cấu hình branch protections.
- Tạo webhook/app installation với scope hẹp.
- Đồng bộ catalog metadata từ repository.
- Hỗ trợ monorepo, multi-repo, fork và template repository.
- Quản lý deploy keys/tokens/OIDC trust.
- Nhận event từ PR, merge, branch delete và release.
- Hỗ trợ audit và ownership transfer.

### 8.3. CI/CD và artifact integration

- Tạo pipeline từ template hoặc reusable workflow.
- Trigger build/test/deploy và theo dõi status.
- Truyền workload identity hoặc short-lived token.
- Quản lý artifact registry, provenance và SBOM metadata.
- Hỗ trợ approval/promotion theo environment.
- Thu thập logs/metrics mà không lộ secrets.
- Xử lý cancellation, retry, timeout và rerun.
- Đồng bộ deployment state về catalog.

### 8.4. Cloud, Kubernetes và provisioning

- Tạo namespace/project/account/resource qua API/IaC.
- Quản lý quota, capacity và region constraints.
- Hỗ trợ multiple clusters/cloud accounts nếu cần.
- Drift detection và reconciliation.
- Teardown theo dependency.
- Quản lý state backend và provider credentials.
- Hỗ trợ workload identity và resource tagging.
- Hiển thị provision status và chi phí/owner metadata.

### 8.5. Identity, IAM, secrets và PKI

- OIDC/SSO và group/team mapping.
- RBAC/ABAC và delegation.
- Workload identity federation.
- Secret references/bindings và runtime delivery.
- Certificate issuance/renewal/revocation.
- KMS/HSM key references và permissions.
- Audit events và least privilege.
- Rotation, decommission và emergency revoke.

### 8.6. Observability, incident và ITSM

- Tự động đăng ký service với monitoring/logging/tracing.
- Gắn service/environment/owner labels.
- Tạo dashboard, alert và SLO templates.
- Liên kết runbook, on-call và incident management.
- Tạo change/request record khi policy yêu cầu.
- Đồng bộ incident/deployment status.
- Tránh ghi credential hoặc dữ liệu nhạy cảm vào telemetry.

### 8.7. Developer communication và documentation

- Hiển thị docs theo template/version.
- Hướng dẫn next action và troubleshooting.
- Notification có link tới operation và owner.
- Tích hợp chat/ticket theo policy.
- Không gửi secret hoặc raw provider response qua notification.

## 9. Đánh giá chất lượng integration, không chỉ số lượng connector

Một sản phẩm có nhiều connector vẫn có thể tích hợp yếu nếu connector chỉ đọc dữ liệu, không hỗ trợ lifecycle hoặc không xử lý lỗi.

### 9.1. Các chiều đánh giá

| Chiều | Câu hỏi |
| --- | --- |
| Coverage | Có kết nối hệ thống bắt buộc và use case thực tế không? |
| Depth | Chỉ read-only hay hỗ trợ create/update/rotate/revoke? |
| Authentication | OAuth/OIDC, workload identity, mTLS hay static token? |
| Authorization | Có scope theo team/service/environment/resource không? |
| Data model | Mapping metadata, owner, status và relationship có rõ không? |
| Eventing | Webhook/event có retry, signature, ordering và replay không? |
| Failure handling | Timeout, rate limit, partial failure và provider outage được xử lý ra sao? |
| Reconciliation | Có phát hiện drift và đối soát trạng thái provider không? |
| Audit | Có actor, operation ID, correlation ID và result không? |
| Maintainability | Ai cập nhật connector khi API thay đổi? |

### 9.2. Integration contract

Với mỗi hệ thống, ghi:

- System of record và data owner.
- Objects/entities được đồng bộ.
- Read/write operations.
- API version và authentication.
- Authorization scopes.
- Rate limits, quotas và pagination.
- Event/webhook semantics.
- Retry/idempotency behavior.
- Error mapping và support owner.
- Audit/observability requirements.

### 9.3. Source of truth và data ownership

Không nên để nhiều hệ thống cùng ghi một trường mà không có quy tắc. Ví dụ owner của service có thể đến từ catalog hoặc source control CODEOWNERS; environment status có thể đến từ deployment controller; cost owner có thể đến từ cloud tags. Phải xác định:

- Trường nào do hệ thống nào sở hữu.
- Hệ thống nào được phép ghi.
- Cách xử lý conflict.
- Cách phát hiện stale metadata.
- Cách đồng bộ lại sau outage.

### 9.4. Eventual consistency và lifecycle

Catalog có thể cập nhật trễ sau khi resource provision hoặc deploy. Tiêu chí cần quy định freshness target, event lag, reconciliation frequency và cách hiển thị các trạng thái **ready**, **pending**, **stale** hoặc **unknown**. Không hiển thị ready khi chỉ mới nhận request.

### 9.5. Connector lifecycle

Connector cũng là phần mềm cần owner và lifecycle:

- Versioning và compatibility.
- Credential rotation cho connector.
- API deprecation handling.
- Contract/integration tests.
- Rate limiting và circuit breaker.
- Observability và on-call.
- Security review và dependency updates.
- Rollback/disable connector khi lỗi.

## 10. Xác định yêu cầu bảo mật và governance

IDP thường được cấp quyền tạo resource và credential. Nếu platform có quyền rộng nhưng không enforce authorization theo context, nó có thể trở thành đường tắt vượt qua controls hiện tại.

### 10.1. Identity và access model

Tiêu chí lựa chọn nên xem:

- SSO/OIDC/SAML support theo hệ thống tổ chức.
- User, group, team và service identity mapping.
- RBAC/ABAC theo service, environment, action và resource.
- Delegation và ownership transfer.
- Workload identity và short-lived credentials.
- Break-glass và dual approval.
- Access review và deprovisioning.

### 10.2. Policy-as-code và guardrails

- Policy versioning và test.
- Evaluation trước khi provision/deploy.
- Enforcement ở API/provider boundary.
- Exception có owner, lý do, expiry và audit.
- Policy decision trace có reason code.
- Policy rollout theo environment/cohort.
- Fail-open/fail-closed behavior được định nghĩa.

### 10.3. Secret handling

- Secret values không xuất hiện trong catalog, logs, traces hoặc workflow history.
- Connector dùng workload identity hoặc scoped credentials.
- Secret delivery hỗ trợ runtime và rotation.
- Output redaction và marker tests.
- KMS/HSM integration nếu cần.
- Decommission/revoke có bằng chứng.

### 10.4. Audit và compliance

- Ai khởi tạo request và ai approve?
- Policy nào được áp dụng?
- Provider action nào đã chạy?
- Operation thành công/thất bại ra sao?
- Resource/credential version nào bị thay đổi?
- Có thể truy vấn theo service, owner, environment và incident không?
- Audit retention và integrity được bảo vệ thế nào?

### 10.5. Multi-tenancy và blast radius

Đánh giá tenant/team isolation, namespace/account boundaries, data access, plugin permissions và connector credentials. Một lỗi plugin không nên cho phép truy cập secrets hoặc resources của mọi team. Scope của platform operator cũng cần được giới hạn.

## 11. Yêu cầu vận hành và độ tin cậy

Một IDP có thể trở thành critical dependency cho developer workflows. Cần đánh giá cách nó vận hành khi các hệ thống nền tảng hoặc chính IDP gặp sự cố.

### 11.1. Reliability của workflow

- Idempotent operations.
- Durable workflow state.
- Retry với exponential backoff và jitter.
- Timeout/cancellation semantics.
- Partial failure và compensation.
- Reconciliation sau provider outage.
- Queue/backpressure và rate limiting.
- Correlation ID xuyên các connector.

### 11.2. Availability và degradation

Hỏi:

- Nếu portal down, CLI/API còn dùng được không?
- Nếu catalog search down, developer có thể deploy service hiện có không?
- Nếu workflow engine down, operation đang chạy được phục hồi thế nào?
- Nếu cloud provider API down, state có được đánh dấu pending/unknown không?
- Nếu secret manager down, workload hiện tại tiếp tục chạy ra sao?
- Có break-glass path được kiểm soát không?

IDP không nên làm mọi hoạt động runtime phụ thuộc vào portal luôn sẵn sàng. Phân biệt control plane actions với data plane/runtime behavior.

### 11.3. Operability

- Health/readiness và dependency checks.
- Metrics cho workflow duration, failures, queue age.
- Logs/traces có redaction và correlation.
- Runbooks và on-call ownership.
- Backup/restore và disaster recovery.
- Upgrade/rollback strategy.
- Capacity planning và cost monitoring.

### 11.4. Scalability và performance

Đánh giá:

- Số developer/team/service/environment.
- Catalog entities và event volume.
- Concurrent workflows và provisioning rate.
- Connector API quotas.
- Search latency và page load.
- Workflow queue throughput.
- Multi-region/tenant growth.

Không chỉ dùng số service hiện tại; hãy mô hình hóa tăng trưởng và burst, ví dụ sau đợt onboarding hoặc migration.

### 11.5. Lifecycle của platform

Giải pháp cần hỗ trợ versioning/migration cho:

- Platform core và plugin.
- Template và golden path.
- Policy bundle.
- Connector/API integration.
- Catalog schema.
- Workflow definitions.

Một template cũ có thể tạo ra service không còn an toàn. Cần deprecation, migration guidance và compatibility policy.

## 12. Phân loại tiêu chí: bắt buộc, quan trọng và tùy chọn

Không nên đưa mọi mong muốn vào một bảng weighted scoring rồi để điểm cao bù cho một lỗ hổng bảo mật hoặc integration bắt buộc. Cần tách **gates** khỏi **scored criteria**.

### 12.1. Mandatory gates

Mandatory gate là điều kiện pass/fail. Nếu không đạt, phương án bị loại hoặc phải có remediation được chấp thuận trước khi tiếp tục. Ví dụ:

- SSO/identity integration đáp ứng security baseline.
- Không yêu cầu lưu secret plaintext trong IDP control plane.
- Tích hợp được source control và CI/CD đang sử dụng.
- Có khả năng giới hạn quyền theo service/environment.
- Audit được privileged actions.
- Có data residency/hosting phù hợp.
- Có cách export metadata và tài sản cần giữ.
- Đáp ứng legal/compliance constraints áp dụng.

Gate phải có acceptance test hoặc evidence. Tránh dùng từ “hỗ trợ” mà không nói rõ hỗ trợ tới mức nào.

### 12.2. Scored criteria

Scored criteria là yếu tố có thể so sánh theo mức độ đáp ứng:

- Mức giảm effort trong journey.
- Chất lượng catalog và discovery.
- Template lifecycle và extensibility.
- Workflow UX và status visibility.
- Integration depth.
- Reliability/operability.
- Customization và developer autonomy.
- TCO và tốc độ triển khai.
- Khả năng migration và portability.

### 12.3. Desirable capabilities

Các capability có thể hữu ích trong tương lai nhưng không cần cho quyết định hiện tại:

- AI-assisted template selection.
- Advanced scorecards.
- Multi-region catalog federation.
- Custom analytics.
- Marketplace nội bộ.

Đưa chúng vào roadmap hoặc future option, không để chúng làm lệch lựa chọn khỏi journey ưu tiên.

### 12.4. Ghi lý do cho mỗi gate

| Gate | Lý do | Cách kiểm |
| --- | --- | --- |
| OIDC/SSO | Tích hợp identity tổ chức | Login, group mapping, logout/session test |
| Scoped authorization | Tránh quyền cross-team | Negative test giữa hai team |
| Secret-safe workflow | Không làm lộ credential | Marker test trên logs/output/history |
| API lifecycle | Provision/cleanup phải thực thi thật | Create/update/revoke test |
| Audit | Truy vết privileged action | Query theo actor/operation/resource |
| Exportability | Tránh mất metadata khi thay giải pháp | Export sample và import/read test |

## 13. Xây bộ tiêu chí từ journey

Một tiêu chí nên có tên, mô tả, lý do, mức ưu tiên, cách đo và bằng chứng. Điều này giúp các reviewer hiểu cùng một điều.

### 13.1. Mẫu criterion card

~~~yaml
criterion:
  id: INT-04
  name: Provisioning integration depth
  journey_stage: provision
  user_outcome: developer can create approved resources without manual tickets
  requirement: platform invokes the approved provisioning API and tracks result
  priority: mandatory
  acceptance:
    - supports scoped workload identity
    - records operation and resource references
    - reconciles timeout and partial failure
  evidence:
    - live integration test
    - audit event
    - recovery demonstration
  owner: platform-engineering
~~~

Mẫu chỉ minh họa cấu trúc. Trong bộ tiêu chí thật, dùng ngôn ngữ và ngưỡng phù hợp với tổ chức.

### 13.2. Tiêu chí cần kiểm chứng bằng hành vi

Thay vì hỏi “có workflow engine không?”, hãy kiểm:

- Có thể provision một resource qua connector thật không?
- Timeout sau khi provider đã tạo resource có được reconcile không?
- Có thể cancel operation và xử lý resource đã tạo một phần không?
- Có thể hiển thị reason code và owner cho bước bị block không?
- Có thể retry mà không tạo duplicate resource không?

### 13.3. Không đếm trùng một capability

Ví dụ usability có thể đã được đo qua task completion time và task success rate. Nếu đưa cùng một hiệu ứng vào “developer experience”, “ease of use” và “workflow simplicity” với trọng số lớn, scoring sẽ đếm trùng. Mỗi criterion nên đo một khía cạnh riêng, có mô tả khác biệt.

### 13.4. Phân biệt coverage và depth

Một giải pháp có 20 connector read-only không nhất thiết tốt hơn giải pháp có 8 connector nhưng hỗ trợ create, update, revoke và reconcile cho các hệ thống cốt lõi. Chấm riêng coverage và depth theo journey thực tế.

## 14. Xây weighted scoring model

Sau khi loại phương án không đạt mandatory gates, có thể dùng weighted scoring để so sánh phần còn lại. Điểm số giúp cấu trúc thảo luận; nó không thay thế judgement hoặc evidence.

### 14.1. Chọn nhóm tiêu chí

Một bộ nhóm tham khảo:

| Nhóm | Nội dung |
| --- | --- |
| Developer journey | Task completion, discoverability, status, docs, accessibility |
| Functional fit | Catalog, templates, workflows, lifecycle, scorecards |
| Integration | Coverage, depth, API/event model, identity, reconciliation |
| Security/governance | AuthN/AuthZ, secrets, policy, audit, isolation |
| Reliability/operations | Availability, workflow resilience, observability, DR |
| Extensibility | Plugin model, APIs, SDK, customization, upgrade compatibility |
| Economics | License, implementation, operations, migration, support |
| Strategic fit | Skills, roadmap, portability, vendor dependency |

### 14.2. Thang điểm

Ví dụ thang 1–5:

| Điểm | Ý nghĩa |
| --- | --- |
| 1 | Không đáp ứng hoặc cần custom work lớn |
| 2 | Đáp ứng một phần, có gap/risk đáng kể |
| 3 | Đáp ứng yêu cầu cơ bản với workaround chấp nhận được |
| 4 | Đáp ứng tốt, integration/operation đã chứng minh |
| 5 | Đáp ứng đầy đủ, có bằng chứng mạnh và ít operational burden |

Có thể dùng N/A khi criterion không áp dụng, nhưng phải ghi lý do và quy tắc tính lại trọng số. Không đổi N/A thành điểm 5.

### 14.3. Tính điểm

Với trọng số \(w_i\) và điểm \(s_i\) trên thang 1–5:

\[
\text{Weighted Score}=\frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Trọng số có thể biểu diễn bằng phần trăm, tổng bằng 100. Nếu có mandatory gates, phương án fail gate không được cứu bởi weighted score.

### 14.4. Ví dụ trọng số

| Nhóm | Trọng số minh họa |
| --- | ---: |
| Developer journey | 25% |
| Integration | 20% |
| Security/governance | 15% |
| Reliability/operations | 15% |
| Functional fit | 10% |
| Extensibility | 5% |
| Economics | 5% |
| Strategic fit | 5% |
| **Tổng** | **100%** |

Đây chỉ là ví dụ. Một tổ chức có regulatory constraints mạnh có thể nâng security/governance và data residency thành mandatory gates. Tổ chức có toolchain phức tạp có thể tăng trọng số integration.

### 14.5. Ví dụ so sánh minh họa

Giả sử ba phương án A, B và C đều qua mandatory gates:

| Nhóm | Trọng số | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Developer journey | 25 | 4 | 3 | 5 |
| Integration | 20 | 4 | 5 | 3 |
| Security/governance | 15 | 4 | 4 | 3 |
| Reliability/operations | 15 | 4 | 3 | 4 |
| Functional fit | 10 | 4 | 5 | 4 |
| Extensibility | 5 | 3 | 4 | 5 |
| Economics | 5 | 4 | 3 | 4 |
| Strategic fit | 5 | 4 | 4 | 3 |

Kết quả điểm tổng có thể giúp sắp xếp thứ tự, nhưng reviewer vẫn cần xem criterion nào tạo ra chênh lệch và bằng chứng nào hỗ trợ điểm. Không dùng bảng minh họa này để khẳng định sản phẩm cụ thể nào tốt hơn.

### 14.6. Ghi confidence cùng điểm

Điểm 4 dựa trên demo của vendor có confidence thấp hơn điểm 4 đã được chứng minh qua integration test và reference deployment. Ghi confidence/evidence grade riêng:

- **High:** test độc lập trong môi trường đại diện, có log/evidence.
- **Medium:** PoC giới hạn hoặc reference được xác minh.
- **Low:** slide, roadmap promise hoặc lời khẳng định chưa kiểm.

## 15. Trọng số phải phản ánh ưu tiên chiến lược

Trọng số không phải con số khách quan tự xuất hiện. Nó thể hiện trade-off của tổ chức. Cần có stakeholder đại diện và ghi lại lý do.

### 15.1. Xây trọng số từ pain points

1. Xếp hạng pain points theo tần suất và impact.
2. Ước lượng số persona/service chịu ảnh hưởng.
3. Đánh giá rủi ro nếu không giải quyết.
4. Liên hệ với outcome chiến lược.
5. Chuyển thành nhóm criterion và trọng số.
6. Kiểm tra sensitivity khi trọng số thay đổi.

### 15.2. Ai tham gia đặt trọng số

- Developer đại diện các loại service/team.
- Platform engineering.
- SRE/operations.
- Security/IAM.
- Architecture.
- Engineering management/finance khi TCO quan trọng.
- Procurement/legal khi lựa chọn vendor.

Không để vendor tự đặt trọng số hoặc tự chấm điểm phần lớn tiêu chí.

### 15.3. Sensitivity analysis

Nếu chỉ thay trọng số integration từ 20% lên 25% là thứ hạng đảo ngược, quyết định nhạy với assumption này. Hãy:

- Tính lại với một số kịch bản trọng số hợp lý.
- Xác định nhóm tiêu chí tạo thay đổi.
- Tăng bằng chứng cho các tiêu chí nhạy cảm.
- Thảo luận trade-off với decision owner.

Nếu kết quả thay đổi mạnh khi điểm một criterion dịch một mức, criterion đó cần PoC sâu hơn.

### 15.4. Không dùng điểm tổng che gap quan trọng

Luôn kèm:

- Mandatory gate result.
- Top strengths và gaps.
- High-risk assumptions.
- Cost/risk range.
- Confidence/evidence level.
- Remediation effort.

Một giải pháp đạt 4.2 điểm nhưng cần custom adapter bảo mật lớn có thể kém phù hợp hơn giải pháp 3.9 điểm với integration chuẩn và vận hành đơn giản.

## 16. So sánh build, buy, adopt và compose

Không phải lựa chọn nào cũng là mua sản phẩm hoàn chỉnh hoặc tự viết toàn bộ. Có thể adopt một nền tảng có sẵn, build một số capability khác biệt hoặc compose các thành phần chuyên biệt.

### 16.1. Build

Phù hợp khi:

- Journey hoặc policy có yêu cầu đặc thù khó đáp ứng bằng sản phẩm có sẵn.
- Tổ chức cần kiểm soát sâu data model, workflow hoặc UX.
- Có đội ngũ product/platform engineering đủ năng lực sở hữu lâu dài.
- Lợi ích khác biệt lớn hơn chi phí duy trì.

Rủi ro:

- Phải tự xây catalog, auth, workflow, connector, audit và upgrade.
- Dễ tạo một portal nội bộ chỉ có vài owner hiểu.
- Chi phí vận hành và security maintenance bị đánh giá thấp.

### 16.2. Buy

Phù hợp khi:

- Sản phẩm có capability phù hợp và integration cần thiết.
- Tốc độ triển khai quan trọng.
- Vendor có support, roadmap và security posture đáp ứng yêu cầu.
- Tổ chức chấp nhận licensing và dependency.

Rủi ro:

- Feature/roadmap phụ thuộc vendor.
- Customization có thể bị giới hạn.
- License hoặc pricing thay đổi theo scale.
- Export/migration có thể khó.

### 16.3. Adopt open-source hoặc platform hiện có

Phù hợp khi:

- Có dự án trưởng thành đáp ứng phần lớn journey.
- Tổ chức có năng lực vận hành, upgrade và security patch.
- Ecosystem/plugin phù hợp.
- License và community/maintainer model chấp nhận được.

Rủi ro:

- Cần tự tích hợp, nâng cấp và support.
- Plugin cộng đồng có chất lượng không đồng đều.
- Fork sâu có thể làm tăng chi phí upgrade.
- Community roadmap không bảo đảm SLA nội bộ.

### 16.4. Compose

Compose kết hợp catalog, workflow engine, IaC, policy engine, identity, secrets và observability hiện có thành experience layer thống nhất.

Ưu điểm:

- Tận dụng investment và system of record hiện có.
- Chọn công cụ phù hợp từng capability.
- Giảm thay thế đồng loạt.

Rủi ro:

- Nhiều integration boundary và owner.
- Data model/event semantics có thể không thống nhất.
- Platform team phải duy trì connector và workflow.
- End-to-end experience có thể bị phân mảnh nếu orchestration yếu.

### 16.5. Ma trận build/buy/adopt/compose

| Yếu tố | Build | Buy | Adopt | Compose |
| --- | --- | --- | --- | --- |
| Time to initial value | Thường dài | Có thể nhanh | Trung bình | Tùy integration |
| Customization | Cao | Theo product limits | Cao trong giới hạn source | Cao theo từng component |
| Internal ownership | Rất cao | Thấp hơn ở core | Cao | Cao ở integration layer |
| Vendor dependency | Thấp hơn, nhưng có dependency khác | Cao | Thấp hơn hoặc phụ thuộc maintainer | Phân tán |
| Operational burden | Cao | Có thể thấp hơn | Cao | Cao ở integration |
| Upgrade responsibility | Nội bộ | Chia sẻ theo contract | Nội bộ | Nhiều component |
| Exit/migration | Nội bộ kiểm soát nhưng phải tự xây | Cần kiểm portability/export | Phụ thuộc data model | Phụ thuộc coupling |

Không có phương án mặc định tốt nhất. Chọn theo capability gap, journey, integration complexity, operating model và TCO.

## 17. Tính Total Cost of Ownership

Giá license hoặc chi phí hạ tầng không phản ánh toàn bộ chi phí IDP. TCO cần bao gồm triển khai, integration, vận hành, migration và chi phí developer tiếp tục chịu khi platform chưa giải quyết được journey.

### 17.1. Thành phần chi phí

| Nhóm | Ví dụ |
| --- | --- |
| License/subscription | Theo user, service, execution, environment hoặc feature |
| Infrastructure | Compute, storage, database, network, logging và backup |
| Implementation | Setup, integration, migration và customization |
| Platform team | Product management, engineering, SRE, security và support |
| Connector maintenance | API changes, auth updates, tests và incident handling |
| Training/change | Onboarding, docs, workshops và adoption support |
| Vendor support | Premium support, consulting và professional services |
| Exit/migration | Data export, replacement integration và contract termination |
| Developer time | Manual work, waiting, context switching và workaround còn lại |

### 17.2. Chi phí trực tiếp và chi phí ẩn

Một giải pháp rẻ license nhưng cần nhiều custom connector có thể đắt hơn managed option. Một platform có giá cao nhưng giảm nhiều ticket lặp lại và thời gian onboarding có thể có business case tốt hơn. Phải ước lượng cả chi phí vận hành lẫn effort developer.

### 17.3. Công thức TCO đơn giản

\[
\text{TCO}_{năm} =
\text{License}+\text{Infrastructure}+\text{Operations}+
\text{Integration}+\text{Support}+\text{Migration}
\]

Để so sánh dài hạn, tính theo khoảng thời gian nhất quán, ví dụ 3 năm, và đưa tăng trưởng user/service, pricing tier, inflation và refresh cycle vào assumption.

### 17.4. Ước lượng benefit

Có thể ước lượng:

- Số giờ developer tiết kiệm trên mỗi service onboarding.
- Số ticket provisioning giảm.
- Thời gian platform engineer dành cho manual requests giảm.
- Tỷ lệ lỗi cấu hình và rework giảm.
- Thời gian phát hiện owner/dependency trong incident giảm.
- Chi phí resource idle do decommission thiếu sót giảm.

Không quy đổi mọi phút tiết kiệm thành tiền mặt nếu chưa có giả định hợp lý. Nêu range và confidence.

### 17.5. Cost per onboarded service

Một metric tham khảo:

\[
\text{Cost per onboarded service} =
\frac{\text{Platform cost in period}}{\text{Services successfully onboarded}}
\]

Metric này cần đi cùng service complexity và quality. Onboard nhanh nhiều service nhưng không có owner, monitoring hoặc security guardrails không phải outcome tốt.

## 18. Rủi ro, lock-in và khả năng rời giải pháp

Một lựa chọn IDP thường gắn với catalog schema, template, workflow definitions, plugin và resource metadata. Exit strategy cần được xem ngay khi chọn, không đợi tới lúc hợp đồng sắp hết.

### 18.1. Các dạng lock-in

- **Data lock-in:** catalog metadata, workflow history hoặc scorecards ở proprietary format.
- **Workflow lock-in:** template/workflow chỉ chạy trên một engine.
- **Integration lock-in:** connector dùng API/SDK đặc thù.
- **Identity lock-in:** service identity hoặc authorization phụ thuộc vendor.
- **Operational lock-in:** chỉ vendor có thể debug hoặc upgrade.
- **Commercial lock-in:** pricing, renewal hoặc egress cost khó dự đoán.

### 18.2. Portability criteria

- Export service catalog và relationships.
- Export template/source/workflow definitions.
- API có versioning và documentation.
- Secret values không bị khóa trong platform; platform chỉ giữ reference/binding.
- Audit data export được theo retention.
- Resource ownership và provider IDs được giữ.
- Có thể thay connector hoặc workflow engine theo từng capability.
- Có migration path cho user/group/permission mappings.

### 18.3. Không cần tránh mọi lock-in

Một mức dependency có thể chấp nhận nếu tạo ra giá trị và giảm burden. Mục tiêu là biết mình phụ thuộc vào điều gì, mức độ thay thế và chi phí exit. Không đánh đổi trải nghiệm chỉ để đạt portability tuyệt đối.

### 18.4. Risk register

| Risk | Xác suất/impact | Mitigation | Owner |
| --- | --- | --- | --- |
| Connector API không ổn định | Medium/High | Contract tests, version pinning, adapter isolation | Integration owner |
| Vendor pricing tăng theo scale | Medium/High | Pricing scenarios, cap/exit clauses | Procurement |
| Plugin thiếu security maintenance | Medium/High | Plugin review, allowlist, ownership | Platform security |
| Catalog data không portable | Low/High | Export test và schema documentation | Platform product |
| Workflow outage chặn onboarding | Medium/High | Durable state, retry, manual fallback | Platform SRE |
| Customization gây upgrade drift | Medium/Medium | Extension points, avoid core forks | Platform engineering |

## 19. Thiết kế Proof of Concept dựa trên journey

PoC cần chứng minh một số journey quan trọng end-to-end. Một demo giao diện hoặc một connector giả lập không đủ để xác minh tích hợp và vận hành.

### 19.1. Chọn journey đại diện

Một pilot có thể gồm:

**Journey A — tạo service web mới**

- Developer chọn template.
- Tạo repository và catalog entity.
- Provision namespace/resource.
- Tạo workload identity và secret binding.
- Tạo pipeline, deploy staging.
- Catalog hiển thị owner, status, dashboard và runbook.

**Journey B — thay đổi và vận hành**

- Developer cập nhật service metadata/template.
- Thực hiện deploy mới.
- Xem workflow status và lỗi.
- Kiểm tra audit và policy.

**Journey C — decommission**

- Dừng workload.
- Thu hồi identity/secret riêng.
- Deprovision resource.
- Giữ audit/tombstone.
- Xác minh credential cũ không còn hiệu lực.

### 19.2. PoC phải dùng integration thật ở điểm quan trọng

Mock có thể dùng cho hệ thống chưa được phép kết nối, nhưng không chứng minh API authentication, permission, rate limit, webhook semantics hoặc provider failure handling. Ghi rõ phần nào mocked, phần nào real.

### 19.3. Thiết kế test cases

| Test | Mục đích | Evidence |
| --- | --- | --- |
| Happy path service creation | Kiểm end-to-end journey | Workflow trace và resource refs |
| Unauthorized request | Kiểm access boundary | Deny result và audit |
| Provider timeout | Kiểm retry/reconciliation | State history, không duplicate |
| Partial provision failure | Kiểm compensation | Resource inventory và cleanup |
| Secret marker | Kiểm secret-safe output | Scan logs/history/artifacts |
| Catalog drift | Kiểm sync/reconcile | Before/after state |
| Decommission | Kiểm lifecycle closure | Revoke/provider state và tombstone |
| Template upgrade | Kiểm version/migration | Compatibility and migration result |

### 19.4. Kiểm tra usability với developer thật

Giao task cho người dùng đại diện, không hướng dẫn từng click. Quan sát:

- Có tìm được template đúng không?
- Có hiểu field/policy/approval không?
- Có biết operation đang ở đâu không?
- Có tự xử lý được lỗi hoặc tìm owner không?
- Có cần rời portal để hoàn thành tác vụ không?
- Thời gian, số bước và mức effort so với baseline?

Ghi cả task success và perceived effort. Một demo do vendor dẫn dắt có thể che giấu độ phức tạp thật.

### 19.5. Exit criteria của PoC

- Tất cả mandatory gates được test hoặc có evidence rõ.
- Journey ưu tiên đạt acceptance criteria.
- Critical integrations chạy qua auth/permission thật.
- Failure/recovery cases được thử.
- Security review không còn blocker chưa được chấp thuận.
- TCO/operating model có estimate.
- Developer feedback được thu thập.
- Gaps/remediation và assumptions được ghi.

## 20. Đánh giá bằng chứng và quản lý vendor claims

Mỗi điểm trong scoring phải có nguồn. Phân biệt khả năng đã chứng minh, khả năng có trong roadmap và khả năng chỉ được mô tả trong marketing.

### 20.1. Evidence hierarchy

Từ mạnh tới yếu:

1. Test độc lập trong môi trường đại diện.
2. PoC end-to-end với integration thật và failure tests.
3. Reference customer được xác minh và phù hợp use case.
4. Tài liệu kỹ thuật/API chính thức và architecture review.
5. Demo có kịch bản giới hạn.
6. Slide, brochure hoặc roadmap statement.

### 20.2. Vendor questionnaire

Hỏi cụ thể:

- API nào được dùng cho từng integration?
- Connector do vendor, partner hay khách hàng duy trì?
- Có hỗ trợ write operations, revoke và reconciliation không?
- Authentication/authorization scope hoạt động thế nào?
- Plugin có quyền truy cập gì?
- Data nào lưu trong SaaS/control plane?
- Audit export và retention ra sao?
- Upgrade/deprecation policy?
- SLA/support escalation?
- Pricing theo user, service, workflow hay connector?
- Exit/export format và migration support?

### 20.3. Reference checks

Trao đổi với khách hàng tham chiếu về:

- Thời gian triển khai thực tế.
- Số integration phải custom.
- Effort vận hành hàng tháng.
- Upgrade/incident history.
- Developer adoption và feedback.
- Pricing thay đổi theo scale.
- Những capability không như kỳ vọng.

Ưu tiên tổ chức có quy mô, toolchain và governance tương tự.

### 20.4. Ghi gap và remediation

Với mỗi gap, ghi:

- Requirement bị ảnh hưởng.
- Mức độ nghiêm trọng.
- Workaround/custom build cần thiết.
- Effort, owner và timeline.
- Risk sau remediation.
- Có ảnh hưởng upgrade/vendor support không.

Không chấm điểm 5 cho một tính năng “có thể custom” nếu chưa ước lượng chi phí và chứng minh khả năng triển khai.

## 21. Ra quyết định và governance

Lựa chọn giải pháp là quyết định liên chức năng. Cần một decision owner, reviewer có trách nhiệm và hồ sơ ghi rõ trade-off. Không nên quyết định chỉ bằng một bảng điểm do một nhóm tự điền.

### 21.1. Vai trò trong decision process

| Vai trò | Trách nhiệm |
| --- | --- |
| Decision owner | Chịu trách nhiệm cuối cùng về lựa chọn và trade-off |
| Platform product owner | Định nghĩa journey, outcomes và roadmap |
| Platform engineering | Đánh giá architecture, integration và operability |
| Developer representatives | Kiểm chứng usability và workflow thực tế |
| Security/IAM | Mandatory gates, identity, secrets, policy và audit |
| SRE/operations | Reliability, support, DR và incident model |
| Architecture | Fit với architecture principles và target state |
| Finance/procurement | TCO, commercial terms và vendor risk |
| Legal/compliance | Contract, data handling và regulatory constraints |

### 21.2. Quy trình lựa chọn

~~~mermaid
flowchart TD
    A[Define scope and decision owner] --> B[Research personas and current journeys]
    B --> C[Set outcomes and baseline]
    C --> D[Write requirements and integration map]
    D --> E[Define mandatory gates and weights]
    E --> F[Longlist and shortlist options]
    F --> G[PoC and evidence collection]
    G --> H[Score, sensitivity and TCO]
    H --> I[Risk and architecture review]
    I --> J[Decision record and approval]
    J --> K[Pilot, rollout and measure outcomes]
~~~

### 21.3. Longlist và shortlist

Longlist có thể gồm:

- Developer portal/platform products.
- Open-source portal/catalog.
- Existing internal portal extension.
- Workflow/provisioning platform.
- Composed architecture.

Shortlist nên giữ số phương án đủ nhỏ để có PoC sâu, nhưng vẫn đủ đa dạng để so sánh các mô hình. Đừng đưa một giải pháp chỉ để tạo vẻ cạnh tranh nếu nó đã fail mandatory gate.

### 21.4. Decision review

Trước khi phê duyệt, trình bày:

- Journey và outcomes cần cải thiện.
- Mandatory gate results.
- Weighted scores và evidence confidence.
- TCO range và assumptions.
- Architecture/integration fit.
- Security, operational và vendor risks.
- Gaps/remediation.
- Exit strategy.
- Pilot scope và success criteria.

### 21.5. Decision record

Một decision record có thể gồm:

~~~yaml
decision:
  id: idp-solution-001
  title: Select an internal developer platform approach
  status: proposed
context:
  primary_journey: create-and-deploy-a-new-service
  target_users:
    - application-developers
    - platform-engineers
    - sre
  outcomes:
    - reduce_time_to_first_successful_deploy
    - reduce_manual_provisioning_handoffs
    - improve_owner_and_observability_coverage
scope:
  in_scope:
    - catalog
    - templates
    - self_service_workflows
    - core_integrations
  out_of_scope:
    - replacing_existing_ci_engine
mandatory_gates:
  - organization_sso
  - scoped_authorization
  - secret_safe_workflows
  - audit_export
  - required_integrations
selected_approach: compose_with_managed_portal
risks:
  - connector_maintenance
  - catalog_data_consistency
next_step: pilot
~~~

Đây là mẫu minh họa. Decision record thật cần có owner, reviewer, date, alternatives considered, evidence references, TCO, risk acceptance và approval.

## 22. Lập kế hoạch pilot và rollout

Lựa chọn không kết thúc khi ký hợp đồng hoặc deploy portal. Cần xác minh giải pháp trong môi trường thực, đo outcomes và điều chỉnh trước khi mở rộng.

### 22.1. Chọn pilot cohort

Chọn một nhóm đủ đại diện:

- Một hoặc hai service type phổ biến.
- Team developer có mức kinh nghiệm khác nhau.
- Một platform engineer và SRE owner.
- Staging hoặc sandbox environment.
- Hệ thống integration thực nhưng phạm vi an toàn.

Tránh chọn duy nhất một team có kiến thức sâu về platform hoặc một service quá đơn giản.

### 22.2. Success criteria

- Journey task completion đạt mục tiêu.
- Time to first successful deploy cải thiện so với baseline.
- Manual handoffs giảm.
- Provisioning success và recovery đạt ngưỡng.
- Security gates/audit đạt.
- Catalog metadata và ownership đủ chính xác.
- Developer feedback đạt mức chấp nhận.
- Platform team có thể vận hành và hỗ trợ.

### 22.3. Rollout stages

1. **Sandbox:** thử integration và guardrails.
2. **Pilot:** chạy journey thực với một nhóm nhỏ.
3. **Early adopters:** mở rộng service type và template.
4. **General availability:** công bố supported golden paths và support model.
5. **Optimization:** đo adoption, retire manual paths và cải thiện bottleneck.

### 22.4. Migration và coexistence

Không phải team nào cũng migrate cùng lúc. Cần:

- Cho phép service hiện hữu tiếp tục dùng toolchain phù hợp.
- Có onboarding path cho legacy services.
- Đồng bộ catalog từ nguồn hiện có.
- Tránh ép migrate chỉ để tăng adoption metric.
- Có thời hạn và owner cho manual path sẽ retire.
- Có kế hoạch rollback nếu platform chưa đạt reliability.

### 22.5. Feedback loop

Thu thập feedback từ:

- Task observation và user interviews.
- Support tickets và search queries.
- Workflow failure reasons.
- Template adoption/version distribution.
- Time-to-outcome metrics.
- Developer satisfaction và effort score.

Đưa feedback vào backlog theo impact và frequency, không chỉ theo yêu cầu của người có tiếng nói lớn nhất.

## 23. Tình huống A: lựa chọn giải pháp cho journey tạo service mới

### 23.1. Bối cảnh

Một tổ chức có nhiều team phát triển microservices trên Kubernetes. Developer phải tạo repository, yêu cầu namespace, cấu hình pipeline, xin secret và đăng ký dashboard qua các hệ thống riêng. Thời gian từ yêu cầu tới deploy đầu tiên dao động nhiều ngày.

### 23.2. Journey và outcomes

**Journey ưu tiên:** developer tạo một service web từ template và triển khai staging.

**Outcomes:**

- Giảm elapsed time tới deploy đầu tiên.
- Giảm ticket provisioning lặp lại.
- Đảm bảo owner, secret binding và observability có ngay khi tạo.
- Tăng khả năng tự xử lý workflow failures.

### 23.3. Mandatory gates

- Tích hợp SSO/organization identity.
- Source control và CI/CD thật.
- Provisioning qua IaC/API được tổ chức phê duyệt.
- Workload identity/secret references, không truyền plaintext.
- Audit cho privileged operations.
- Catalog metadata có owner và environment.

### 23.4. Scored criteria

| Criterion | Trọng số ví dụ | Cách kiểm |
| --- | ---: | --- |
| Task completion | 20 | Developer tự thực hiện journey |
| Integration depth | 20 | Provision, deploy và status sync |
| Workflow resilience | 15 | Timeout, retry, partial failure |
| Catalog quality | 10 | Owner, dependency, lifecycle |
| Security/governance | 15 | Policy, secrets, audit |
| Extensibility | 10 | Thêm template/connector |
| TCO/operability | 10 | Estimate và runbook review |

### 23.5. PoC

Cho developer đại diện tạo service. Dùng repository, Kubernetes sandbox, secret manager và CI/CD thật. Test cả happy path và provider timeout. Quan sát họ có hiểu trạng thái và xử lý lỗi không. Đo baseline và kết quả sau pilot.

### 23.6. Quyết định

Chọn phương án có thể điều phối hệ thống hiện có, giảm handoffs và đáp ứng security gates. Nếu một sản phẩm có catalog đẹp nhưng không provision/track resource, phải ghi rõ integration gap và cost custom.

## 24. Tình huống B: tổ chức có nhiều cloud và nhiều CI/CD

### 24.1. Bối cảnh

Một tổ chức có một phần workload trên cloud A, một phần trên cloud B, Kubernetes self-managed và một số ứng dụng legacy. Các team dùng hai CI/CD engines khác nhau. Mục tiêu là thống nhất discovery và self-service mà không thay toàn bộ toolchain trong một lần.

### 24.2. Journey cần hỗ trợ

- Developer tìm service, owner, environment và dependencies.
- Developer chọn golden path phù hợp với runtime/cloud.
- IDP tạo metadata và gọi provisioning adapter tương ứng.
- Pipeline engine được chọn theo service/team policy.
- Identity và secrets được cấp theo trust boundary.
- Catalog đồng bộ deployment/resource state.

### 24.3. Tiêu chí tích hợp quan trọng

- API/event abstraction không khóa vào một provider.
- Connector có auth scope theo account/project/namespace.
- Mapping metadata nhất quán giữa cloud và CI systems.
- Retry/reconciliation khi provider API khác nhau.
- Catalog có thể hiển thị resource và owner thống nhất.
- Template có thể chọn pipeline/runtime theo policy.
- Có thể thêm provider mới mà không fork platform core.

### 24.4. Rủi ro

Abstraction quá sớm có thể che mất khác biệt của provider và làm mất khả năng dùng capability riêng. Connector tùy biến có thể tăng chi phí support. Cần bắt đầu từ những journey chung, giữ provider-specific options có kiểm soát và chỉ trừu tượng hóa nơi có giá trị.

## 25. Tình huống C: mở rộng IDP cho legacy services

### 25.1. Bối cảnh

Một số service chạy trên VM, database on-premises và pipeline tự quản lý. Team chưa thể chuyển sang Kubernetes hoặc cloud-native templates ngay.

### 25.2. Journey

- Đăng ký service hiện hữu vào catalog.
- Khai báo owner, runtime, environment và dependencies.
- Liên kết pipeline/deployment hiện tại.
- Tích hợp observability và runbook.
- Tạo access/secret bindings theo policy.
- Bổ sung lifecycle và decommission metadata.

### 25.3. Tiêu chí lựa chọn

- Catalog ingestion từ API/file/repository.
- Hỗ trợ custom entity/schema.
- Plugin/connector tới legacy systems.
- Không ép mọi service dùng cùng provisioning engine.
- Có cách đo maturity/compliance mà không giả định mọi capability đã tự động hóa.
- Có migration roadmap và deprecation path.

### 25.4. Cách rollout

Bắt đầu bằng discoverability, ownership và operational metadata. Sau đó tự động hóa các bước lặp lại có giá trị cao. Không biến việc đăng ký catalog thành một dự án nhập liệu lớn mà không có owner hoặc nguồn đồng bộ.

## 26. Các sai lầm thường gặp khi xây tiêu chí lựa chọn

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Bắt đầu từ danh sách sản phẩm | Journey và pain points bị điều chỉnh để khớp công cụ | Bắt đầu từ task và outcome |
| Chỉ phỏng vấn platform team | Bỏ qua effort thực của developer | Quan sát người dùng đại diện |
| Dùng persona “developer” chung chung | Bỏ sót greenfield, legacy và service criticality | Phân nhóm theo job và context |
| Viết requirement theo tên tính năng | Demo checkbox nhưng không chứng minh hành vi | Viết acceptance criteria |
| Đếm số connector | Bỏ qua depth, auth và failure handling | Đánh giá integration contract |
| Không xác định source of truth | Catalog drift và ownership conflict | Gán data owner cho từng field |
| Weighted score bù cho security gap | Chọn phương án fail constraint | Dùng mandatory gates |
| Trọng số không có lý do | Điểm số phản ánh ý kiến cá nhân | Liên hệ với impact/outcome |
| Đếm trùng usability | Một lợi ích được nhân trọng số nhiều lần | Định nghĩa criterion không chồng lấn |
| Chấm điểm từ slide/demo | Confidence thấp nhưng được xem như evidence | PoC và reference checks |
| PoC chỉ happy path | Không biết behavior khi timeout/outage | Test partial failure và recovery |
| Dùng mock cho integration bắt buộc | Không chứng minh auth/permission thật | Phân biệt mock và real integration |
| Bỏ qua connector ownership | API thay đổi làm workflow hỏng | Gán owner, tests và support |
| Chỉ tính license | TCO bị đánh giá thấp | Tính integration, operations và exit |
| Không xem lock-in | Khó export/migrate khi thay đổi | Kiểm portability sớm |
| Ép tất cả service dùng golden path | Tạo workaround và phản kháng | Cho phép supported paths theo archetype |
| Chỉ đo adoption | Dùng nhiều nhưng journey không tốt | Đo outcome, success và effort |
| Không có exit criteria | Pilot kéo dài mà không quyết định | Định nghĩa pass/fail và deadline |
| Không có decision owner | Không ai chịu trách nhiệm trade-off | Gán decision owner rõ |
| Không xem operating model | Tool được mua nhưng không ai vận hành | Đánh giá staffing/on-call/upgrades |

## 27. Worksheet: từ journey tới decision criteria

Worksheet này có thể dùng trong workshop để chuyển một journey cụ thể thành tiêu chí có thể đánh giá.

### 27.1. Mẫu journey statement

~~~yaml
journey:
  name: create-and-deploy-a-service
  persona: application-developer
  trigger: a team needs a new web service
  desired_outcome: first successful staging deployment
  current_blockers:
    - manual_repository_request
    - separate_resource_approval
    - secret_setup_by_ticket
    - pipeline_configuration_repeated
  baseline:
    elapsed_time: measured_in_days
    manual_handoffs: to_be_measured
    failure_rate: to_be_measured
  target:
    elapsed_time: agreed_after_baseline
    self_service_completion: agreed_target
    policy_compliance: required
~~~

### 27.2. Mẫu requirement backlog

| ID | Journey stage | Requirement | Priority | Acceptance evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| J-01 | Discover | Tìm template theo runtime và maturity | Scored | Developer task test | Product |
| J-02 | Bootstrap | Tạo repo và catalog entity có owner | Mandatory | Live integration | Platform |
| J-03 | Provision | Cấp resource qua approved API/IaC | Mandatory | Provider audit | Platform |
| J-04 | Secure | Secret binding không lộ plaintext | Mandatory | Marker test | Security |
| J-05 | Deploy | Pipeline deploy staging và sync status | Mandatory | End-to-end run | CI/CD owner |
| J-06 | Operate | Catalog liên kết dashboard/runbook/on-call | Scored | Service review | SRE |
| J-07 | Retire | Thu hồi identity/resource riêng có evidence | Scored/Mandatory | Decommission test | Platform |

### 27.3. Mẫu integration inventory

| System | System of record | Operations | Auth model | Failure/reconcile | Owner |
| --- | --- | --- | --- | --- | --- |
| Source control | Repository platform | Create/read/webhook | App/OIDC | Webhook replay | SCM owner |
| CI/CD | Pipeline platform | Create/trigger/status | Workload identity | Retry/status poll | CI owner |
| Cloud/IaC | Cloud provider/state backend | Provision/update/delete | Scoped role | State reconcile | Cloud platform |
| IAM | Identity provider | User/workload mapping | OIDC/federation | Token expiry | IAM owner |
| Secrets/PKI | Secret manager/CA | Bind/rotate/revoke | Workload identity | Version reconcile | Security platform |
| Observability | Telemetry platform | Register/link/query | Service identity | Metadata resync | SRE |

### 27.4. Mẫu scoring record

~~~yaml
score:
  option: option-a
  criterion: integration-depth
  weight: 20
  score_1_to_5: 4
  evidence_grade: medium
  evidence_refs:
    - poc-run-17
    - api-contract-review
  gaps:
    - external_partner_webhook_replay_not_tested
  remediation:
    owner: integration-team
    estimate: medium
  reviewer: platform-architecture
~~~

### 27.5. Cách sử dụng worksheet

1. Chọn một journey có tần suất và impact cao.
2. Xác định persona, trigger và desired outcome.
3. Đo baseline từ dữ liệu thực.
4. Liệt kê stage, pain point và dependency.
5. Viết requirement và acceptance criteria.
6. Gắn system of record, integration owner và failure behavior.
7. Đánh dấu mandatory/scored/desirable.
8. Chọn trọng số và evidence plan.
9. Chạy PoC với developer đại diện.
10. Ghi decision, gaps và next steps.

## 28. Câu hỏi tự kiểm tra

1. Vì sao lựa chọn IDP nên bắt đầu từ user journey thay vì feature checklist?
2. Job-to-be-done khác một yêu cầu giao diện như thế nào?
3. Vì sao cần phân biệt active time và waiting time?
4. Làm thế nào chuyển pain point thành outcome đo được?
5. Functional requirement khác quality attribute ra sao?
6. Vì sao phải xác định source of truth cho catalog metadata?
7. Integration coverage khác integration depth như thế nào?
8. Tại sao connector cần idempotency, reconciliation và owner?
9. Mandatory gate khác scored criterion như thế nào?
10. Vì sao weighted score không được bù cho security gate fail?
11. Cách chọn trọng số và sensitivity analysis?
12. Vì sao confidence/evidence grade cần tách khỏi score?
13. Build, buy, adopt và compose có trade-off nào?
14. TCO cần bao gồm những chi phí nào ngoài license?
15. Lock-in có những dạng nào và kiểm portability ra sao?
16. PoC cần test những failure cases nào?
17. Vì sao developer thật cần tự thực hiện task trong usability test?
18. Khi nào một platform nên hỗ trợ legacy service?
19. Ai nên là decision owner và những stakeholder nào cần tham gia?
20. Điều kiện nào cho phép chuyển từ pilot sang general availability?

## 29. Checklist nghiệm thu bộ tiêu chí lựa chọn

### 29.1. User journey và outcomes

- [ ] Có persona đại diện developer, platform, SRE và security.
- [ ] Job-to-be-done mô tả context và desired outcome.
- [ ] Journey hiện tại được quan sát hoặc đối chiếu với bằng chứng.
- [ ] Active time, waiting time, handoffs và failure points được phân biệt.
- [ ] Baseline và target metric có định nghĩa, source và owner.
- [ ] Target journey không ép một implementation cụ thể khi chưa có lý do.

### 29.2. Requirements và integration

- [ ] Functional requirements và quality attributes được tách.
- [ ] Constraints và assumptions được ghi rõ.
- [ ] Requirement có acceptance criteria kiểm chứng được.
- [ ] Integration map bao gồm hệ thống cần thiết cho journey.
- [ ] System of record và data owner được xác định.
- [ ] Integration depth, authentication, authorization và event semantics được đánh giá.
- [ ] Retry, timeout, partial failure, idempotency và reconciliation được kiểm.
- [ ] Connector có owner, support và upgrade lifecycle.

### 29.3. Security, reliability và governance

- [ ] Mandatory security/compliance gates có test/evidence.
- [ ] Identity, scoped authorization và multi-tenancy được đánh giá.
- [ ] Secret handling và audit đáp ứng policy.
- [ ] Workflow reliability, availability và degradation được kiểm.
- [ ] Observability, on-call, backup/DR và upgrade path được đánh giá.
- [ ] Shared resource, decommission và incident paths được xem xét.

### 29.4. Scoring và economics

- [ ] Mandatory gates tách khỏi weighted scoring.
- [ ] Criteria không đếm trùng capability.
- [ ] Trọng số có lý do và stakeholder đồng thuận.
- [ ] Score có evidence/confidence grade.
- [ ] Sensitivity analysis được thực hiện.
- [ ] TCO gồm license, infrastructure, integration, operations, support và exit.
- [ ] Lock-in, exportability và migration cost được đánh giá.
- [ ] Risk register có owner và mitigation.

### 29.5. PoC và decision

- [ ] PoC bao gồm journey end-to-end với integration thật ở điểm bắt buộc.
- [ ] Có negative tests và failure/recovery scenarios.
- [ ] Developer đại diện tự thực hiện usability tasks.
- [ ] Gaps/custom work có estimate và owner.
- [ ] Reference checks và vendor claims được xác minh.
- [ ] Decision owner, alternatives và trade-offs được ghi.
- [ ] Pilot success criteria và rollout stages được xác định.
- [ ] Có kế hoạch coexistence/migration/exit.

## 30. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, lựa chọn giải pháp là quyết định về trải nghiệm developer, khả năng điều phối toolchain và mô hình vận hành nền tảng. Bắt đầu từ hành trình thật giúp xác định nơi developer mất thời gian, phải chờ hoặc dùng workaround. Chuyển pain points thành outcomes và requirements có acceptance criteria giúp nhóm đánh giá giải pháp theo hành vi thực tế thay vì số lượng tính năng.

Yêu cầu tích hợp cần xem coverage, depth, authentication, authorization, source of truth, event semantics, failure handling và connector lifecycle. Security, reliability và compliance nên có mandatory gates; weighted scoring dùng để so sánh các phương án đã qua gate, đi kèm evidence confidence, TCO, risk và sensitivity analysis. PoC phải dùng developer thật, hệ thống tích hợp thật và failure scenarios đại diện.

Một lựa chọn tốt không nhất thiết thay thế mọi công cụ hiện có. Nó có thể điều phối những hệ thống chuyên biệt qua service catalog, templates, self-service API và policy layer, đồng thời làm cho journey có trạng thái rõ, ownership rõ và lifecycle có thể kiểm soát. **Tiêu chí cuối cùng là developer hoàn thành công việc tốt hơn, còn platform team có thể vận hành, bảo vệ và phát triển giải pháp một cách bền vững.**

