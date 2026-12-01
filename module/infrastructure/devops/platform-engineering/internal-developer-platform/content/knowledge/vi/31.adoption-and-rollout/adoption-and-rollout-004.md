# Tiếp nhận dịch vụ đang chạy mà không buộc tạo lại toàn bộ

## 1. Vì sao IDP cần hỗ trợ dịch vụ đã tồn tại?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Một tổ chức thường đã có hàng trăm hoặc hàng nghìn dịch vụ trước khi IDP ra đời. Những dịch vụ này có lịch sử vận hành, người dùng, dữ liệu, pipelines, secrets, dashboards, cloud resources và các quyết định kiến trúc tích lũy qua nhiều năm.

Nếu IDP chỉ hỗ trợ tạo service mới, platform team sẽ phục vụ một phần nhỏ nhu cầu trong khi phần lớn hệ thống vẫn nằm ngoài catalog, policy, observability và self-service workflows. Ép mọi team tạo lại service để được onboard có thể gây downtime, thay đổi endpoint, di chuyển dữ liệu, đổi identity, viết lại pipeline và tăng rủi ro không cần thiết.

**Brownfield onboarding** là quá trình tiếp nhận một service đang chạy vào IDP theo từng bước có kiểm soát. Mục tiêu đầu tiên là làm cho service được khám phá, có owner, metadata và trạng thái đáng tin cậy. Sau đó mới bổ sung các capability phù hợp như policy checks, deployment integration, resource lifecycle và golden-path adoption. Service có thể tiếp tục dùng runtime, repository và toolchain hiện tại trong khi platform dần chuẩn hóa cách quản lý.

Ví dụ, một service thanh toán đang chạy trên Kubernetes với Helm, Jenkins, Vault và Grafana. Team không cần tạo service thứ hai hoặc chuyển ngay sang template mới. Có thể bắt đầu bằng cách xác minh owner, đăng ký catalog entity, liên kết repository và production deployment, hiển thị dashboard/runbook, sau đó bổ sung policy evidence và chuẩn hóa pipeline ở lần thay đổi tiếp theo. Khi có lý do rõ ràng, team mới cân nhắc chuyển một phần sang golden path.

Bài **“Tiếp nhận dịch vụ đang chạy mà không buộc tạo lại toàn bộ”** thuộc chương **Triển khai áp dụng** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học tập trung vào chiến lược brownfield adoption, phân biệt mức độ tiếp nhận, giữ nguyên source of truth, xác minh ownership và runtime state, kiểm soát rủi ro, migration từng phần và chuyển giao vận hành.

Sau bài học, người đọc có thể:

1. Phân biệt greenfield service creation với brownfield service onboarding.
2. Khám phá service, repository, workloads, dependencies và owners hiện có.
3. Đánh giá mức độ sẵn sàng và rủi ro của từng service.
4. Chọn mức adoption phù hợp: discover, register, observe, govern, orchestrate hoặc migrate.
5. Đưa service vào catalog mà không tạo duplicate identity hoặc ownership.
6. Liên kết CI/CD, runtime, observability, security và cloud resources với service.
7. Giữ source of truth và tránh dual-write trong quá trình tiếp nhận.
8. Chuẩn hóa dần policy, metadata, pipelines và lifecycle.
9. Lập kế hoạch migration, rollback, validation và operational handover.

> **Nguyên tắc:** Tiếp nhận service đang chạy trước hết là làm rõ identity, ownership, state và cách vận hành. Chỉ thay đổi runtime hoặc tái tạo service khi có lợi ích cụ thể, migration plan và bằng chứng cho thấy rủi ro nằm trong giới hạn chấp nhận.

## 2. Greenfield và brownfield adoption khác nhau

Greenfield bắt đầu từ một service mới, chưa có nhiều state hoặc dependency lịch sử. Brownfield phải làm việc với tài nguyên đang phục vụ người dùng và nhiều nguồn dữ liệu đã tồn tại.

| Dimension | Greenfield | Brownfield |
| --- | --- | --- |
| Service identity | Có thể tạo stable ID mới | Cần nhận diện và liên kết identity hiện hữu |
| Ownership | Khai báo từ đầu | Có thể thiếu, cũ hoặc mâu thuẫn |
| Runtime | Provision từ golden path | Đã tồn tại và đang phục vụ traffic |
| IaC | Có thể sinh từ template | Có thể thiếu, drift hoặc quản lý một phần |
| Pipeline | Chọn chuẩn từ đầu | Có scripts, runners và approvals cũ |
| Secrets | Provision theo baseline | Cần inventory và chuyển quyền an toàn |
| Observability | Bootstrap mặc định | Có dashboards/alerts/logging khác nhau |
| Policy | Enforce ngay khi tạo | Cần assess, evidence và remediation plan |
| Change risk | Thường giới hạn ở service mới | Có thể ảnh hưởng production và dữ liệu |
| Migration | Không có legacy state | Cần coexistence và rollback |

### 2.1. Onboard không đồng nghĩa migrate

Onboard là đưa service vào khả năng quản lý/quan sát của IDP. Migrate là thay đổi cách service được build, deploy, provision hoặc vận hành. Một service có thể được onboard đầy đủ mà không cần migrate runtime.

### 2.2. Catalog registration không phải control takeover

Đăng ký service vào catalog không tự động làm catalog trở thành authority cho mọi field hoặc cho phép IDP ghi vào provider. Cần xác định field nào chỉ được tham chiếu, field nào được đồng bộ và field nào có thể được quản lý sau khi owner chấp thuận.

### 2.3. Không lấy số service đã import làm adoption duy nhất

Một catalog có 500 entries nhưng owner sai, runtime mapping cũ và không có telemetry vẫn chưa phải 500 services được onboard tốt. Đo coverage, quality, ownership và khả năng sử dụng thực tế.

## 3. Các mức brownfield adoption

Không phải service nào cũng cần đạt cùng mức tích hợp. Dùng các maturity levels để chọn bước phù hợp.

| Level | Mục tiêu | Capability |
| --- | --- | --- |
| 0. Discovered | Biết service tồn tại | Inventory và candidate record |
| 1. Registered | Có identity và owner | Catalog, metadata, lifecycle contact |
| 2. Observable | Nhìn thấy trạng thái | Repo, deployment, dashboards, alerts |
| 3. Governed | Có evidence và guardrails | Policy status, ownership, security findings |
| 4. Orchestrated | IDP điều phối một số workflows | Deploy/provision/approval integration |
| 5. Standardized | Dần áp dụng golden path | Pipeline/template/profile migration |
| 6. Optimized | Quản lý lifecycle và continuous improvement | Automated reconciliation, SLO, cost and adoption |

### 3.1. Level không phải một thang bắt buộc

Một service có thể ở Level 3 về observability/governance nhưng vẫn dùng pipeline cũ. Một service khác có deployment orchestration qua IDP nhưng chưa thể migrate database provisioning. Ghi capability theo dimension thay vì gắn một badge tổng thể gây hiểu nhầm.

### 3.2. Mỗi bước cần outcome và owner

Ví dụ, “registered” phải có stable service ID, owner được xác minh và repository/runtime references. “Observable” phải có telemetry links cập nhật và health semantics rõ. “Governed” phải có policy evidence, exceptions và remediation ownership.

### 3.3. Có thể dừng ở mức phù hợp

Một service sắp retirement có thể chỉ cần owner, dependencies, cost và decommission plan. Không cần đầu tư migration golden path cho service còn vòng đời ngắn nếu risk không yêu cầu.

## 4. Bắt đầu bằng inventory và discovery

Brownfield onboarding bắt đầu từ việc tìm service thật và các thành phần liên quan, không chỉ từ danh sách repository mà team gửi.

### 4.1. Các nguồn khám phá

- Git repositories và organization/group metadata.
- Kubernetes namespaces, workloads, labels và ingress.
- Cloud resources, accounts, projects và tags.
- CI/CD pipelines, deployment jobs và artifacts.
- DNS records, certificates và load balancers.
- Observability dashboards, alerts và service maps.
- Secrets manager paths/policies (chỉ metadata, không lấy secret values).
- Databases, queues, topics, buckets và caches.
- CMDB/service catalog hiện có.
- Incident/on-call records và runbooks.
- Billing/cost allocation exports.
- API gateway, service mesh và network flow inventory.

### 4.2. Không giả định một repository bằng một service

Một service có thể có nhiều repositories; một monorepo có thể chứa nhiều deployable services; một repository có thể là library hoặc infrastructure code. Cần xác định runtime boundary và ownership thay vì chỉ đếm repo.

### 4.3. Discovery record

| Field | Ý nghĩa |
| --- | --- |
| Candidate ID | ID tạm trong quá trình discovery |
| Name/aliases | Tên hiện tại và tên cũ |
| Repositories | Repo liên quan và vai trò |
| Runtime targets | Cluster/account/namespace/service |
| Environments | Dev, staging, production |
| Owners candidates | Team/individual được khai báo hoặc suy ra |
| Dependencies | DB, queue, APIs, secrets, external services |
| Deployment mechanism | CI/CD/GitOps/manual |
| Observability | Dashboards, logs, alerts, traces |
| Data classification | Loại dữ liệu và mức nhạy cảm |
| Lifecycle | Active, migrating, deprecated, unknown |
| Evidence | Source, timestamp và confidence |

### 4.4. Discovery bằng read-only trước

Ban đầu ưu tiên đọc inventory và metadata. Không tự động gắn labels, đổi permissions, sửa deployment manifests hoặc import state vào IaC khi chưa xác định authority. Discovery collector nên có least privilege và audit.

### 4.5. Đối chiếu nhiều nguồn

Git metadata có thể nói owner là team A, catalog cũ nói team B, cloud tag ghi cost center C. Ghi conflict thay vì tự chọn một giá trị dựa trên nguồn dễ đọc nhất. Xác minh với team directory, service owner và resource authority.

## 5. Xác định service identity và tránh tạo bản ghi trùng

Một trong những lỗi phổ biến là import cùng service nhiều lần dưới tên hoặc repository khác nhau.

### 5.1. Stable logical service ID

Tạo hoặc xác nhận một ID ổn định, độc lập với:
- Display name.
- Repository URL.
- Namespace.
- Cluster.
- Cloud resource ID.
- Team name.
- Deployment tool.

Những giá trị này có thể đổi trong lifecycle; logical service ID cần giữ để nối history.

### 5.2. Aliases và historical names

Lưu tên cũ, repo rename, namespace rename và legacy IDs như aliases có nguồn và thời điểm. Không tạo service mới chỉ vì repository đã đổi tên.

### 5.3. Mapping service tới resources

Một service có thể sở hữu nhiều runtime components và phụ thuộc resources. Phân biệt:
- Owned resources: service team chịu trách nhiệm.
- Shared resources: platform/shared service owner quản lý.
- Consumed dependencies: service sử dụng nhưng không sở hữu.
- External systems: dependency nằm ngoài tổ chức.

Không gán ownership cho service chỉ vì resource có tag chứa tên service.

### 5.4. Identity resolution

Dùng các evidence như deployment annotations, repository metadata, catalog references, IaC state và owner confirmation. Nếu confidence thấp hoặc có conflict, giữ trạng thái pending verification.

### 5.5. Duplicate detection

Có thể dùng composite signals:
- Runtime workload identity.
- Repository/deployment linkage.
- Stable labels/annotations.
- API/service name.
- Owner confirmation.
- Resource dependency graph.

Không auto-merge hai records chỉ dựa vào tên giống nhau. Merge cần audit và khả năng undo.

## 6. Ownership: xác minh ai chịu trách nhiệm

Service đang chạy có thể đã đổi team nhiều lần hoặc không còn người sở hữu rõ ràng.

### 6.1. Phân biệt các owner

- Service owner: chịu trách nhiệm lifecycle và outcome.
- Technical owner: duy trì code/runtime.
- Operational owner: on-call và incident response.
- Data owner: classification/access/retention.
- Platform owner: shared capability hoặc infrastructure.
- Cost owner: budget và allocation.

Một team có thể giữ nhiều vai trò, nhưng cần ghi rõ.

### 6.2. Xác minh ownership

Dùng team directory, repository CODEOWNERS, on-call schedule, incident history, deployment approvals và xác nhận từ engineering manager. Không coi commit gần nhất là bằng chứng duy nhất của ownership.

### 6.3. Owner unknown

Nếu không xác minh được owner:
- Gắn trạng thái OWNER_UNVERIFIED.
- Route tới service stewardship hoặc engineering management.
- Không cho phép destructive lifecycle actions.
- Hạn chế cấp thêm resource đặc quyền.
- Đặt deadline xác minh và giữ evidence.

### 6.4. Ownership transfer

Nếu service chuyển team trong lúc onboarding, cần transfer workflow: approver cũ/mới, effective date, access changes, cost center, alerts, secrets, runbooks và audit. Không chỉ đổi owner label.

### 6.5. Không biến catalog thành directory không được duy trì

Owner cần xác nhận theo chu kỳ hoặc khi có trigger như team rename, repository transfer, incident escalation hoặc HR/team directory change. Stale owner phải được phát hiện.

## 7. Đánh giá service trước khi chọn adoption path

Mỗi service cần assessment ngắn theo risk, complexity và readiness.

### 7.1. Assessment dimensions

| Dimension | Câu hỏi |
| --- | --- |
| Criticality | Ảnh hưởng nếu service gián đoạn? |
| Data | Có dữ liệu nhạy cảm hoặc stateful? |
| Ownership | Owner/on-call có xác minh? |
| Architecture | Monolith, microservice, batch, event-driven? |
| Runtime | VM, Kubernetes, serverless, managed platform? |
| Deployment | Pipeline tự động hay manual? |
| IaC | Resource có declarative state? |
| Security | Secrets, identity, network và scans ra sao? |
| Observability | Logs, metrics, traces, alerts đủ không? |
| Dependencies | DB, queue, external APIs, shared components? |
| Changeability | Có maintenance window và test coverage? |
| Lifecycle | Active, legacy, deprecated hay chuẩn bị retire? |

### 7.2. Risk classification

Có thể chia:
- Low: stateless, staging/non-critical, owner rõ, deployment lặp lại.
- Medium: production service có rollback và observability, dependencies đã hiểu.
- High: stateful, critical, restricted data, owner conflict hoặc manual operations.
- Unknown: thiếu evidence về runtime, data hoặc ownership.

Unknown không có nghĩa low risk. Với high/unknown, bắt đầu bằng read-only discovery và owner verification.

### 7.3. Adoption suitability

Một service có thể phù hợp register/observe nhưng chưa phù hợp automate deployment. Ghi riêng readiness theo capability:
- Catalog.
- Observability.
- Policy.
- Provisioning.
- CI/CD.
- Secrets/identity.
- Lifecycle.

### 7.4. Service cohorting

Nhóm service theo pattern và risk:
- Stateless HTTP services.
- Stateful APIs.
- Batch workers.
- Event consumers/producers.
- Legacy VM services.
- Regulated/critical services.
- Deprecated services.

Cohorting giúp tái sử dụng onboarding playbook mà không áp một template cho mọi service.

## 8. Chọn adoption path theo hiện trạng

Có nhiều con đường để tiếp nhận; không có một migration template duy nhất.

| Path | Mô tả | Khi phù hợp |
| --- | --- | --- |
| Register only | Đăng ký identity, owner, docs và lifecycle | Service ổn định, ít thay đổi |
| Observe first | Liên kết runtime, deploy, telemetry | Cần visibility trước governance |
| Govern in place | Thêm metadata, policy evidence và findings | Service cần kiểm soát nhưng chưa migrate |
| Integrate existing pipeline | Kết nối CI/CD hiện tại | Toolchain đáp ứng yêu cầu |
| Adopt IaC gradually | Import hoặc quản lý từng resource | Cần lifecycle automation từng phần |
| Move to golden path | Chuyển pipeline/template/profile | Có value và migration window |
| Replatform | Chuyển runtime/platform | Có lý do reliability/cost/security |
| Retire | Đưa vào lifecycle decommission | Không còn nhu cầu hoặc có replacement |

### 8.1. Register trước, thay đổi sau

Với service production, registration và observability thường là bước rủi ro thấp. Chúng tạo visibility và ownership để các thay đổi sau có người chịu trách nhiệm.

### 8.2. Integrate current pipeline

Nếu pipeline hiện tại có quality gates, approvals, artifact provenance và rollback phù hợp, hãy liên kết status và metadata trước khi thay pipeline.

### 8.3. Adopt IaC theo resource boundary

Có thể import một namespace hoặc database vào IaC sau khi xác minh state, nhưng không cần import toàn bộ account/cluster. Mỗi resource cần owner và plan review.

### 8.4. Replatform chỉ khi có driver rõ

Ví dụ end-of-life runtime, unacceptable security risk, cost inefficiency hoặc SLO gap. Không replatform chỉ để service nhìn giống template mới.

~~~mermaid
flowchart TD
    Candidate["Existing service discovered"] --> Owner{"Identity and owner verified?"}
    Owner -->|No| Resolve["Resolve ownership and identity"]
    Resolve --> Owner
    Owner -->|Yes| Risk{"Risk and runtime mapping understood?"}
    Risk -->|No| Observe["Read-only discovery and assessment"]
    Observe --> Risk
    Risk -->|Yes| Need{"What outcome is needed?"}
    Need -->|Visibility| Register["Register and observe in place"]
    Need -->|Governance| Govern["Add evidence and progressive controls"]
    Need -->|Workflow automation| Integrate["Integrate existing CI/CD and tools"]
    Need -->|Material platform gap| Migrate["Plan bounded migration with rollback"]
    Register --> Validate["Owner acceptance and reconciliation"]
    Govern --> Validate
    Integrate --> Validate
    Migrate --> Validate
~~~

## 9. Brownfield onboarding lifecycle

Một lifecycle tham khảo giúp chia việc thành các cổng có thể kiểm chứng.

~~~mermaid
flowchart TD
    Discover["Discover service and resources"] --> Resolve["Resolve identity and ownership"]
    Resolve --> Assess["Assess risk and readiness"]
    Assess --> Plan["Choose adoption path and change plan"]
    Plan --> Register["Register catalog and metadata"]
    Register --> Observe["Connect runtime, CI/CD and telemetry"]
    Observe --> Govern["Apply policy evidence and guardrails"]
    Govern --> Integrate["Automate selected workflows"]
    Integrate --> Validate["Validate state, SLO and owner acceptance"]
    Validate --> Mature["Adopt more golden-path capabilities"]
    Assess -->|High risk or unknown| ReadOnly["Read-only inventory and remediation plan"]
    ReadOnly --> Resolve
~~~

### 9.1. Gate 1: identity and ownership

Không tiến hành resource mutations nếu service identity hoặc owner chưa được xác minh.

### 9.2. Gate 2: runtime mapping

Xác nhận production/staging targets, dependencies và deployment mechanism. Nếu mapping chưa chắc chắn, chỉ hiển thị candidate links.

### 9.3. Gate 3: safe integration

Đọc status trước; sau đó mới thử operation không destructive ở staging. Kiểm tra permission, idempotency, event delivery và rollback.

### 9.4. Gate 4: owner acceptance

Service owner xác nhận catalog data, links, policy findings và support path. Platform không tự tuyên bố service đã onboard chỉ vì import job hoàn tất.

### 9.5. Gate 5: ongoing lifecycle

Sau onboarding, reconciliation và owner reviews tiếp tục phát hiện drift, stale metadata và orphan resources.

## 10. Service catalog: đăng ký hiện trạng mà không chiếm quyền

Catalog là điểm khám phá và quản lý service identity, nhưng cần phân biệt metadata do team sở hữu và dữ liệu được đồng bộ từ hệ thống khác.

### 10.1. Metadata tối thiểu

- Stable service ID.
- Display name và description.
- Owning team/service owner.
- Lifecycle state.
- Criticality/environment.
- Repository links.
- Runtime/deployment references.
- API/documentation/runbook links.
- Dependencies.
- Data classification.
- Cost center hoặc billing reference.
- On-call/incident contact.

### 10.2. Field-level authority

| Field | Authority gợi ý | Cách IDP sử dụng |
| --- | --- | --- |
| Service ID | Catalog registry | Stable key |
| Owner team | Team directory + owner approval | Verified reference |
| Repository URL | Git provider | Synchronized link |
| Runtime target | Kubernetes/cloud inventory | Observed mapping |
| Deployment revision | CD/GitOps system | Read-only status |
| Lifecycle | Service owner/catalog workflow | Governed update |
| Cost actual | Billing system | Read-only projection |
| Classification | Data governance authority | Policy input |
| On-call | Incident management | Link/route |
| Docs/runbook | Repository/docs system | Link and freshness |

### 10.3. Imported versus managed fields

Ghi field provenance: source, observedAt, sync method và confidence. Field imported có thể read-only; field managed cần workflow và audit. Không để người dùng sửa một projection rồi tưởng đã đổi source.

### 10.4. Catalog reconciliation

Đối chiếu catalog với Git/runtime/provider inventory để tìm:
- Service không có runtime.
- Runtime không có service record.
- Repository trỏ sai service.
- Owner stale.
- Duplicate records.
- Resources không được quản lý.

### 10.5. Catalog status

Phân biệt DISCOVERED, REGISTERED, VERIFIED, STALE, OWNER_UNVERIFIED và RETIRING. Tránh một boolean onboarded che mất mức độ tin cậy.

## 11. Kết nối repository và CI/CD hiện có

Không buộc team chuyển source control hoặc pipeline chỉ để xuất hiện trong IDP.

### 11.1. Repository linkage

Lưu provider, organization/project, repository ID, URL, default branch và ownership evidence. Ưu tiên immutable repository ID hơn URL vì URL có thể đổi khi rename hoặc transfer.

### 11.2. Pipeline discovery

Tìm pipeline theo repository, service metadata, deployment target và artifact digest. Không match chỉ bằng tên job vì có thể trùng giữa nhiều projects.

### 11.3. Status integration

Hiển thị:
- Last successful build.
- Current pipeline run.
- Artifact digest.
- Deployment revision.
- Approval status.
- Last observedAt.
- Link tới CI/CD system.

Status stale phải được đánh dấu; pipeline success không đồng nghĩa runtime healthy.

### 11.4. Giữ pipeline hiện tại

Có thể tích hợp pipeline cũ bằng webhook, API hoặc polling. Sau khi có evidence về pain và capability gaps, chuẩn hóa từng stage hoặc chuyển sang shared pipeline library.

### 11.5. Tránh trigger ngoài ý muốn

Onboarding chỉ đọc pipeline metadata trước. Không tự trigger production deployment, đổi branch protection hoặc tạo webhook có quyền ghi rộng nếu chưa được owner duyệt.

## 12. Kết nối runtime và cloud resources

Runtime mapping là phần nhạy cảm vì nhầm resource có thể làm dashboard sai hoặc khiến automation tác động nhầm production.

### 12.1. Runtime references

Lưu:
- Provider/account/project.
- Region/zone.
- Cluster/namespace.
- Workload kind/name.
- Stable labels/annotations.
- External resource IDs.
- Environment.
- ObservedAt/source.

Không expose credential hoặc internal topology ngoài scope.

### 12.2. Verify mapping

Dùng deployment manifests, GitOps application, workload labels, service endpoints, provider tags và owner confirmation. Với critical service, yêu cầu hai evidence sources độc lập hoặc owner attestation.

### 12.3. Read-only first

Bước đầu chỉ đọc resource inventory, status và health. Không patch labels, annotations, replicas, network policies hoặc IAM permissions để “làm sạch” metadata.

### 12.4. Shared resources

Một database cluster hoặc ingress controller có thể phục vụ nhiều services. Catalog cần thể hiện relationship consumed/shared/owned. Không gán toàn bộ shared resource cho một service.

### 12.5. Runtime state và desired state

Desired state có thể nằm trong Git/IaC; observed state nằm trong provider/Kubernetes. Giữ hai trạng thái riêng và hiển thị drift thay vì tự đồng bộ theo nguồn mới import.

## 13. Observability onboarding cho service đang chạy

Khi service đã có telemetry, ưu tiên liên kết và xác minh trước khi thay hệ thống monitoring.

### 13.1. Liên kết telemetry

- Logs query hoặc service label.
- Metrics dashboard.
- Distributed traces.
- SLO/error budget dashboard.
- Alerts và routing.
- On-call schedule.
- Runbook.
- Incident history.

### 13.2. Kiểm tra completeness

Service owner xác nhận:
- Có request/error/latency metrics?
- Có health signals?
- Logs có correlation IDs?
- Alerts route đúng team?
- Dashboard có environment filter?
- Runbook xử lý lỗi thường gặp?
- Telemetry retention phù hợp?

### 13.3. Không tạo dashboard duplicate

IDP có thể cung cấp link và summary. Chỉ tạo dashboard mới nếu có gap cụ thể hoặc cần standard view cho nhiều services.

### 13.4. Alert ownership

Một alert không có owner hoặc route tới team đã giải thể là operational gap. Onboarding nên phát hiện và tạo remediation item; không tự đổi paging policy khi chưa có owner approval.

### 13.5. SLO baseline

Nếu service đã có SLO, import reference và xác minh semantics. Nếu chưa có, bắt đầu với service owner xác định user-facing indicators và đo baseline trước khi đặt target.

## 14. Security và policy cho brownfield services

Service đang chạy có thể chưa đạt toàn bộ platform baseline. Cần phân biệt phát hiện, exception, remediation và enforcement.

### 14.1. Assessment trước enforcement

Thu thập:
- Workload identity và permissions.
- Secrets usage/rotation.
- Network exposure.
- Image provenance/vulnerability.
- Runtime security context.
- Data classification.
- Audit logging.
- Backup/restore evidence.
- Owner/on-call.

Không bật policy enforcement có thể block workload production trước khi hiểu tác động.

### 14.2. Observe mode

Có thể chạy policy ở audit/observe mode để tìm findings. Gắn severity, evidence, owner và remediation deadline. Không coi “policy evaluated” là “policy passed”.

### 14.3. Exception có thời hạn

Nếu service chưa thể đáp ứng control:
- Ghi control/resource/scope.
- Lý do và evidence.
- Approver.
- Compensating controls.
- ExpiresAt và review date.
- Remediation plan.

Exception không được xóa observed violation khỏi dashboard.

### 14.4. Progressive enforcement

Có thể đi theo:
1. Observe only.
2. Warn và tạo finding.
3. Block new unsafe changes.
4. Enforce cho resources mới.
5. Migrate existing resources theo cohort.
6. Enforce đầy đủ sau remediation window.

Critical security exposure có thể cần containment ngay theo incident process; progressive rollout không phải lý do trì hoãn ứng phó.

### 14.5. Không tạo compliance giả

Missing evidence, stale scanner result hoặc owner unknown không được tự đánh dấu PASS. Hiển thị UNKNOWN/STALE và yêu cầu khôi phục visibility.

## 15. IaC adoption: import state từng phần

Đưa resource hiện có vào IaC có thể giúp versioning và lifecycle management, nhưng import sai có thể dẫn tới replacement hoặc destructive plan.

### 15.1. Trước khi import

- Xác định resource external ID.
- Xác nhận resource owner và change authority.
- Backup state/configuration.
- Đọc provider schema/version.
- So sánh actual state với desired configuration.
- Xác định immutable/replace-only attributes.
- Thử import trong sandbox hoặc non-production.
- Kiểm tra plan phải không có unintended changes.

### 15.2. Import không phải apply

Import liên kết resource hiện có với IaC state. Nó không tự chứng minh configuration đã chuẩn hoặc an toàn. Sau import, cần viết configuration phản ánh actual state trước rồi mới đề xuất thay đổi.

### 15.3. Ví dụ quy trình Terraform minh họa

~~~bash
# 1. Xác nhận resource ID và provider/account/region trước
terraform init

# 2. Import resource hiện có vào địa chỉ state đã chuẩn bị
terraform import module.service.aws_instance.legacy i-0123456789abcdef0

# 3. Đọc state và viết configuration phản ánh actual settings
terraform state show module.service.aws_instance.legacy

# 4. Tạo plan để review; không apply nếu còn replacement ngoài dự kiến
terraform plan -out=onboarding.tfplan
terraform show onboarding.tfplan
~~~

Đây là ví dụ minh họa; địa chỉ resource, provider và import syntax phụ thuộc module/version. Không chạy các lệnh này trực tiếp trên production chỉ vì đang làm onboarding. Change approval và backup phải theo quy trình của tổ chức.

### 15.4. Chia resource boundary

Có thể import resource độc lập trước: namespace, DNS record hoặc managed database. Tránh import toàn bộ account hoặc shared cluster vào một state lớn nếu ownership không rõ.

### 15.5. Drift sau import

Nếu plan đề xuất thay đổi ngoài dự kiến:
- Dừng apply.
- Xác định actual writer.
- Kiểm tra provider defaults và computed fields.
- Cập nhật configuration hoặc tách resource ownership.
- Review lại plan.
- Lưu decision và audit.

## 16. Chuẩn hóa pipeline và golden path theo từng bước

Một service cũ không nhất thiết phải chuyển toàn bộ CI/CD ngay khi onboard.

### 16.1. Bắt đầu bằng visibility

Liên kết repository, pipeline, artifact và deployment. Xác định stage nào đã có quality/security gates, stage nào thiếu evidence hoặc đang manual.

### 16.2. Chuẩn hóa phần ít rủi ro

Có thể thêm:
- Shared lint/test steps.
- Standard metadata labels.
- Build provenance.
- SBOM/artifact signing.
- Deployment annotations.
- Health checks.
- Standard telemetry links.

Thực hiện qua pull request và review của service owner.

### 16.3. Giữ deployment mechanism cho tới khi có lý do chuyển

Nếu Jenkins/Argo CD hiện tại đáng tin cậy, IDP có thể trigger hoặc theo dõi chúng. Chuyển sang pipeline mới chỉ khi có lợi ích như reliability, security, maintainability hoặc developer workflow được chứng minh.

### 16.4. Template adoption không nhất thiết regenerate repository

Có thể dùng template compliance checks, reusable workflows hoặc upgrade PR để đưa standards vào code hiện có. Không ghi đè custom code bằng cách regenerate toàn bộ repository.

### 16.5. Compatibility và deprecation

Nếu chuyển pipeline:
- Chạy parallel validation.
- So sánh artifacts và test outcomes.
- Giữ rollback path.
- Chọn cutover window.
- Theo dõi deployment success.
- Retire pipeline cũ sau khi dependencies được chuyển.

## 17. Secrets, identity và access transition

Secrets và permissions thường là phần khó nhất của brownfield onboarding vì chúng có thể tồn tại trong nhiều nơi và có tác động production.

### 17.1. Inventory metadata, không dump secret values

Tìm secret references, consumers, owners, rotation dates và access policies. Không xuất giá trị secrets vào catalog hoặc onboarding report.

### 17.2. Workload identity

Nếu service đang dùng static credentials, có thể lập kế hoạch chuyển sang workload identity. Bắt đầu ở staging, xác minh audience/subject, permissions và token refresh trước khi đổi production.

### 17.3. Dual credential window

Nếu cần chuyển credential:
- Tạo credential mới với scope tối thiểu.
- Cấu hình consumer hỗ trợ cả hai trong thời gian ngắn nếu an toàn.
- Verify traffic/action dùng credential mới.
- Revoke credential cũ.
- Kiểm tra logs và failed auth.
- Xóa secret cũ theo retention.

Không duy trì dual credentials vô thời hạn.

### 17.4. Least privilege

Không dùng onboarding service account có quyền admin toàn cluster/account. Adapter chỉ cần read scopes trong discovery; write scopes được cấp riêng cho operation cụ thể sau approval.

### 17.5. Ownership transfer

Khi service chuyển owner, rà soát repository teams, CI secrets, cloud roles, Vault policies, alerts và incident routing. Catalog owner update đơn lẻ chưa hoàn thành transfer.

## 18. Dependencies và service graph

Một service không thể được tiếp nhận chính xác nếu không biết nó phụ thuộc và được tiêu thụ bởi những gì.

### 18.1. Dependency types

- Runtime call dependency.
- Database/storage dependency.
- Queue/topic dependency.
- Identity/authorization dependency.
- Shared platform dependency.
- External vendor/API.
- Network/DNS/certificate.
- Build/deploy dependency.

### 18.2. Evidence sources

Dùng service mesh/trace, API gateway, network flow, manifests, configuration references, CI/CD, IaC và owner confirmation. Mỗi source có blind spots; dependency không có traffic trong một window chưa chắc không tồn tại.

### 18.3. Producer/consumer ownership

Service A gọi service B không làm A sở hữu B. Catalog cần thể hiện consumes/provides, contract, criticality và owner của hai phía.

### 18.4. Dependency health

Liên kết SLO/status và incident context của critical dependencies. Khi service onboarding, xác định dependency nào có thể làm journey hoặc runtime fail.

### 18.5. Vòng đời dependency

Nếu dependency bị deprecate, service owner cần nhận notification và migration guidance. Service graph giúp phát hiện impact trước khi retire một shared tool.

## 19. Cost attribution và resource hygiene

Onboarding là cơ hội liên kết service với cloud spend, nhưng phải tránh gán cost sai.

### 19.1. Resource mapping

Map resource tới service bằng stable IDs, provider tags, account/namespace mapping và ownership evidence. Shared resources cần allocation rule riêng.

### 19.2. Cost source of truth

Billing export/provider billing là authority cho actual spend; catalog owner/cost center là metadata. IDP có thể hiển thị projection nhưng phải nêu billing period và freshness.

### 19.3. Missing tags

Không tự gán resource cost cho service chỉ dựa trên tên. Tạo finding, route tới owner và sửa qua approved workflow.

### 19.4. Orphan resources

Resource không có owner/service mapping cần:
- Discover.
- Assess whether still active.
- Identify consumers.
- Assign temporary steward.
- Plan owner resolution or retirement.
- Never delete solely because catalog has no record.

### 19.5. Cost hygiene

Theo dõi idle resources, duplicate environments, oversized profiles, unattached volumes và retention. Remediation cần owner approval khi có khả năng ảnh hưởng workload.

## 20. Brownfield onboarding workflow và automation boundaries

Có thể tự động hóa discovery, linking và validation dần dần; mutation phải có authority và guardrails.

~~~mermaid
sequenceDiagram
    participant Owner as Service owner
    participant IDP as IDP onboarding
    participant Inventory as Read-only collectors
    participant Catalog as Service catalog
    participant Policy as Policy evaluator
    participant Ops as Platform operator
    Owner->>IDP: Request onboarding
    IDP->>Inventory: Discover candidate resources
    Inventory-->>IDP: Evidence and confidence
    IDP->>Owner: Confirm identity, owner and runtime mapping
    Owner-->>IDP: Confirm or correct references
    IDP->>Catalog: Register verified service
    IDP->>Policy: Evaluate controls in observe mode
    Policy-->>IDP: Findings, unknowns and exceptions
    IDP->>Owner: Present adoption plan
    Owner->>Ops: Approve selected changes
    Ops->>IDP: Execute bounded integration steps
    IDP-->>Owner: Status, evidence and next actions
~~~

### 20.1. Automation suitable early

- Read-only discovery.
- Candidate matching.
- Metadata validation.
- Link verification.
- Observability deep links.
- Stale data detection.
- Policy evaluation in observe mode.
- Report generation.

### 20.2. Automation needing approval

- Repository webhook creation.
- Branch protection changes.
- Pipeline edits.
- Runtime labels/annotations.
- IAM/secret changes.
- IaC import/state mutation.
- Production deployment integration.
- Resource cleanup or deletion.

### 20.3. Automation that should be blocked without authority

- Deleting unrecognized resources.
- Replacing production workloads.
- Rotating secrets without consumer coordination.
- Changing network exposure.
- Transferring resource ownership.
- Applying Terraform plans with replacement/destruction.
- Disabling legacy pipeline before cutover validation.

### 20.4. Idempotency and reconciliation

Mỗi onboarding step cần stable operation ID, idempotency key và checkpoint. Retry không được tạo duplicate catalog entities hoặc webhooks. Reconciliation phải phân biệt expected transition với drift.

## 21. Migration strategy: từ adopt-in-place tới gradual modernization

Một service có thể ở lại runtime cũ lâu dài hoặc chuyển dần sang golden path. Chọn theo driver và risk.

### 21.1. Adopt-in-place

Giữ code, runtime và pipeline; bổ sung catalog, ownership, observability, policy evidence và workflow links. Đây thường là lựa chọn ít rủi ro để bắt đầu.

### 21.2. Incremental modernization

Thay từng capability độc lập:
- Static credentials → workload identity.
- Manual namespace → managed namespace.
- Custom CI scripts → shared pipeline library.
- Ad hoc dashboards → standard observability profile.
- Manual resource creation → approved self-service workflow.

Mỗi thay đổi có baseline, owner, rollback và verification.

### 21.3. Strangler pattern

Tạo capability mới bên cạnh legacy path, route một cohort hoặc workflow mới qua path mới, rồi chuyển dần khi behavior tương đương. Không chuyển toàn bộ traffic hoặc ownership trong một bước nếu chưa có evidence.

### 21.4. Replatform/recreate

Chỉ chọn khi:
- Runtime hết hỗ trợ.
- Security risk không thể khắc phục tại chỗ.
- SLO/cost/performance có gap lớn.
- Data architecture cần thay đổi.
- Legacy dependencies cản trở vận hành.
- Business roadmap yêu cầu capability mới.

Cần migration plan riêng cho data, DNS, certificates, identities, traffic, dependencies và rollback.

### 21.5. Không bắt buộc mọi service đạt cùng chuẩn trong cùng thời hạn

Có thể đặt minimum mandatory controls cho mọi service, còn advanced golden-path capabilities theo cohort, criticality và lifecycle. Công khai exceptions và sunset dates.

## 22. Cutover, rollback và continuity cho service đang phục vụ traffic

Brownfield changes cần bảo vệ user-facing availability và data integrity.

### 22.1. Change plan

Ghi:
- Service/resources bị ảnh hưởng.
- Current/target state.
- Owner và approvers.
- Dependencies.
- Change window.
- Pre-checks.
- Execution steps.
- Success/stop criteria.
- Rollback/forward-fix.
- Communication plan.

### 22.2. Pre-change checks

- Backup/restore được xác minh nếu stateful.
- Traffic/health baseline ổn.
- Current configuration snapshot có.
- Deployment revision được pin.
- Credentials và permissions sẵn sàng.
- Rollback path tested.
- On-call và service owner có mặt.

### 22.3. Canary và progressive rollout

Với pipeline, agent hoặc runtime changes, thử ở staging hoặc một instance/replica/canary cohort. Theo dõi errors, latency, saturation và business signals trước khi mở rộng.

### 22.4. Rollback không chỉ là revert code

Có thể cần:
- Restore config.
- Revoke new credentials.
- Restore previous routing.
- Reconcile IaC state.
- Revert webhook/branch settings.
- Restore data hoặc replay events.
- Reopen legacy workflow.

Xác định point-of-no-return cho data migrations.

### 22.5. No downtime assumption

Không tuyên bố zero downtime nếu chưa kiểm tra protocol, state, session, connection draining và dependency behavior. Nếu change cần downtime, thông báo và xin approval theo policy.

## 23. Validation sau onboarding

Service chỉ được đánh dấu ở mức adoption tương ứng khi evidence chứng minh các liên kết và workflows hoạt động.

### 23.1. Identity validation

- Stable service ID không trùng.
- Repository/runtime bindings đúng.
- Owner team active và đã xác nhận.
- Environment mapping đúng.
- Shared/owned dependencies được phân biệt.

### 23.2. Operational validation

- Deployment status phản ánh source thật.
- Dashboards/alerts route đúng owner.
- Runbook mở được và cập nhật.
- On-call contact hợp lệ.
- Logs/traces có thể tìm bằng service identity.
- Incident links không lộ dữ liệu ngoài scope.

### 23.3. Governance validation

- Required metadata đủ.
- Policy evaluation có evidence và version.
- Exceptions có scope/expiry.
- Findings có owner và remediation.
- Secrets không bị export.
- Audit có actor/correlation.
- Stale/unknown được hiển thị đúng.

### 23.4. Runtime validation

- Health check đạt.
- Traffic không bị ảnh hưởng ngoài threshold.
- Deployment revision khớp.
- Resource mapping được xác minh.
- SLO không regression.
- Cost allocation có freshness.

### 23.5. Owner acceptance

Service owner xác nhận:
- Catalog identity và metadata.
- Runtime/repository/deployment references.
- Dashboard/runbook/on-call.
- Policy findings/exceptions.
- Những thao tác IDP được phép thực hiện.
- Adoption roadmap và support expectations.

## 24. Operational handover và lifecycle sau khi onboard

Onboarding không kết thúc khi catalog entity được tạo. Service cần tiếp tục được vận hành và cập nhật.

### 24.1. Handover package

- Stable service ID và owner.
- Runtime/repository/resource bindings.
- Dependency graph.
- Current deployment/pipeline mechanism.
- Observability links.
- Security findings/exceptions.
- Cost attribution.
- Runbooks/on-call.
- Known limitations.
- Adoption level và next actions.

### 24.2. Ongoing reconciliation

Theo dõi:
- Owner/team changes.
- Repository rename/transfer.
- Runtime drift.
- New resources.
- Pipeline changes.
- Alert routing.
- Data classification.
- Cost tags/billing.
- Lifecycle state.
- Evidence freshness.

### 24.3. Review cadence

Service critical có thể cần review thường xuyên hơn service internal low-risk. Trigger event như owner transfer, production migration, new database, security incident hoặc provider account change cũng cần re-assessment.

### 24.4. Support boundaries

Nêu rõ platform team chịu trách nhiệm cho IDP control plane/adapters; service team chịu trách nhiệm code/runtime; shared service owners chịu trách nhiệm dependencies. Không làm mờ ownership khi một issue đi qua nhiều hệ thống.

### 24.5. Lifecycle transitions

Catalog có thể thể hiện DISCOVERED, REGISTERED, VERIFIED, ACTIVE, DEPRECATED, RETIRING và RETIRED. Mỗi transition cần authority, evidence và actions tương ứng.

## 25. Metrics cho brownfield adoption

Đo số lượng service là chưa đủ. Cần đo coverage, quality, risk reduction và developer outcome.

| Metric | Ý nghĩa |
| --- | --- |
| Discovery coverage | Tỷ lệ active services đã được phát hiện |
| Registration coverage | Tỷ lệ services có catalog identity |
| Owner verification rate | Tỷ lệ services có owner được xác nhận |
| Runtime mapping confidence | Tỷ lệ bindings đã verify |
| Observability coverage | Tỷ lệ services có telemetry links/health |
| Policy evidence coverage | Tỷ lệ required controls có evidence |
| Unknown/stale rate | Tỷ lệ metadata/evidence không đủ mới |
| Adoption by capability | Mức dùng CI, provisioning, policy, lifecycle integration |
| Manual intervention rate | Mức platform operator phải làm thay |
| Orphan resource count | Resources chưa có owner mapping |
| Drift detection/remediation time | Tốc độ phát hiện và xử lý sai lệch |
| SLO regression | Tác động onboarding tới service availability |
| Migration success/rollback rate | Chất lượng các thay đổi tiếp theo |
| Developer satisfaction | Mức dễ tìm và vận hành service |

### 25.1. Segment theo risk và lifecycle

Không so sánh trực tiếp tỷ lệ adoption của legacy critical systems với stateless internal tools. Báo cáo theo cohort, criticality, environment và adoption path.

### 25.2. Đo chất lượng metadata

Một service registered nhưng owner invalid hoặc runtime link stale không nên tính là fully onboarded. Tách registered coverage khỏi verified coverage.

### 25.3. Đo value

Có thể theo dõi thời gian tìm owner, incident routing accuracy, provisioning lead time, audit preparation effort, support tickets và cost attribution completeness.

### 25.4. SLO cho onboarding

Ví dụ:
- 100% catalog records được tạo có stable ID.
- 100% write operations có owner approval và audit.
- 99% runtime projections hiển thị observedAt/source.
- Không có destructive operation từ read-only discovery.
- Critical service không có SLO regression do onboarding.
- Owner verification backlog được route và có SLA.

Điều chỉnh target theo baseline và risk appetite; không dùng các con số này như cam kết mặc định.

## 26. Tình huống: onboard một payment service cũ vào IDP

### 26.1. Bối cảnh

Northstar Retail có service payment-api đã chạy ba năm:
- Repository trên GitLab.
- Jenkins pipeline với scripts riêng.
- Kubernetes production/staging.
- PostgreSQL managed database.
- Vault static credentials.
- Prometheus/Grafana dashboards.
- On-call qua PagerDuty.
- Một catalog cũ có owner chưa cập nhật.

Platform team muốn đưa service vào IDP để tăng visibility và chuẩn hóa dần controls. Product team không chấp nhận downtime hoặc recreate database.

### 26.2. Discovery

- Xác minh repo ID, deploy manifests và runtime labels.
- Đối chiếu owner từ GitLab, on-call và team directory.
- Xác nhận payment-api stable identity.
- Map PostgreSQL là dependency owned bởi data platform.
- Xác định Vault paths/consumers nhưng không đọc secret values.
- Liên kết Jenkins job và deployment revision.
- Xác nhận dashboard/alerts/runbook.
- Đánh giá data classification và criticality.

### 26.3. Adoption plan

Phase 1:
- Register service.
- Xác nhận owner.
- Liên kết repositories, runtime, CI/CD, dashboards và on-call.
- Chạy read-only inventory.
- Hiển thị stale/conflicting metadata.

Phase 2:
- Policy observe mode.
- Tạo findings cho static credentials, missing provenance và owner metadata.
- Lập exception/remediation plan.
- Không thay pipeline hoặc runtime.

Phase 3:
- Thử workload identity ở staging.
- Thêm build provenance và deployment correlation.
- Chuẩn hóa một CI stage qua pull request.
- Verify dashboards và alerts.

Phase 4:
- Chuyển một deployment workflow sang IDP orchestration nếu owner đồng ý.
- Canary, monitor SLO và rollback.
- Đánh giá có cần replatform hay tiếp tục adopt-in-place.

### 26.4. Tiêu chí thành công

- Service có stable ID và verified owner.
- Runtime/repository/pipeline links đúng.
- Catalog không tạo duplicate service.
- Policy findings có evidence và owner.
- Không có production downtime do onboarding.
- Secrets không bị lộ.
- Developer tìm được deployment, logs và runbook.
- Team biết những capability IDP có thể và chưa thể thực hiện.

### 26.5. Bài học

- Brownfield adoption có thể tạo value trước khi migrate.
- Ownership và identity cần xác minh trước automation.
- Read-only integration giảm risk và tạo baseline.
- Policy observe mode giúp lập remediation plan.
- Replatform là quyết định riêng, không phải điều kiện để onboard.

## 27. Bài tập: xây kế hoạch tiếp nhận service đang chạy

**Bối cảnh:** IDP đang phục vụ service mới nhưng chưa có quy trình brownfield. Tổ chức có:
- Một monolith trên VM.
- Một nhóm microservices trên Kubernetes.
- Một batch service chạy theo lịch.
- Một payment service có dữ liệu restricted.
- Một service không còn owner rõ.
- Nhiều CI/CD tools và catalogs khác nhau.

### 27.1. Nhiệm vụ

1. Xác định nguồn inventory và discovery.
2. Đề xuất stable service identity và duplicate detection.
3. Xác minh ownership/operational ownership.
4. Đánh giá risk và readiness từng service.
5. Chọn adoption path phù hợp theo capability.
6. Thiết kế catalog metadata và field authority.
7. Liên kết repository, pipeline, runtime và observability.
8. Định nghĩa policy observe/enforce progression.
9. Chọn resource boundary để import IaC an toàn.
10. Lập kế hoạch secrets/workload identity transition.
11. Map dependencies và shared resources.
12. Xây migration/cutover/rollback plan nếu cần.
13. Đặt owner acceptance và validation criteria.
14. Định nghĩa metrics/SLO cho adoption.
15. Thiết kế operational handover và lifecycle review.

### 27.2. Gợi ý hướng giải

- Monolith VM có thể bắt đầu register/observe, chưa cần replatform.
- Kubernetes microservices có thể adopt catalog, telemetry và policy evidence trước.
- Batch service cần map scheduler, data inputs/outputs và completion signals.
- Payment service cần data/security review, observe mode và change approval.
- Service không owner cần stewardship trước destructive automation.
- Chọn adoption theo risk và value, không ép mọi service đi cùng tốc độ.

## 28. Game day: onboarding sai runtime mapping

### 28.1. Giả thuyết

“Khi một service được liên kết nhầm với runtime resource của service khác, IDP phát hiện conflict trước khi enable automation và không thực hiện mutation lên resource production.”

### 28.2. Chuẩn bị

- Hai staging services có owner khác nhau.
- Catalog candidate records.
- Read-only discovery collector.
- Runtime mapping evidence và audit.
- Một integration action test có dry-run.
- Stop condition nếu có production side effect.

### 28.3. Các bước

1. Discover hai services và resources.
2. Cố ý gán candidate runtime ID của service A sang service B.
3. Chạy identity/ownership consistency checks.
4. Xác minh mapping chuyển CONFLICT/UNVERIFIED.
5. Kiểm tra portal không đánh dấu verified.
6. Thử gọi dry-run provisioning/deployment action.
7. Xác minh action bị chặn do unresolved mapping.
8. Sửa mapping bằng evidence đúng và owner confirmation.
9. Reconcile catalog với provider inventory.
10. Kiểm tra audit giữ cả mapping cũ và quyết định sửa.
11. Xác minh không có resource mutation ngoài ý muốn.
12. Ghi action items về discovery signals và confidence threshold.

### 28.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Identity safety | Không merge service chỉ dựa trên tên |
| Ownership | Conflict được phát hiện và route |
| Read-only boundary | Discovery không mutate runtime |
| Automation guardrail | Unverified mapping chặn write action |
| Auditability | Mapping change có actor/evidence |
| Reconciliation | Catalog và provider inventory hội tụ |
| Developer clarity | UI nêu lý do và next action |
| No downtime | Không ảnh hưởng production workload |
| Rollback | Mapping sai có thể sửa/khôi phục |
| Learning | Confidence rules được cập nhật từ game day |

## 29. Anti-pattern khi tiếp nhận dịch vụ đang chạy

### 29.1. Bắt buộc recreate service để được onboard

Tăng migration risk và trì hoãn adoption. **Đăng ký identity và quan sát trước**.

### 29.2. Import hàng loạt chỉ dựa trên repository names

Dễ tạo duplicate hoặc link nhầm runtime. **Xác minh bằng nhiều evidence và owner**.

### 29.3. Catalog registration được coi là ownership transfer

Có thể đổi authority ngoài ý muốn. **Tách registration khỏi transfer workflow**.

### 29.4. Tự sửa production labels trong discovery

Có thể ảnh hưởng selectors, policy hoặc automation. **Read-only first, mutation có approval**.

### 29.5. Import Terraform rồi apply ngay

Plan có thể đề xuất replace/destroy resource. **Import, inspect state, review plan và change approval**.

### 29.6. Bật policy enforcement ngay trên toàn fleet

Có thể block workload đang chạy. **Observe, assess, remediate và progressive enforcement**.

### 29.7. Copy secret values vào catalog

Tăng blast radius và data exposure. **Lưu references và metadata, không lưu secret values**.

### 29.8. Một service record sở hữu mọi dependency

Sai cost, ownership và lifecycle. **Phân biệt owned, shared và consumed resources**.

### 29.9. Status cũ được coi là runtime health

Webhook/polling có thể stale. **Hiển thị observedAt và source freshness**.

### 29.10. Tự động cleanup resources không thấy trong catalog

Có thể xóa resource hợp lệ hoặc shared. **Discover, identify consumers, owner review rồi mới retire**.

### 29.11. Migrate toàn bộ pipeline cùng lúc

Tăng change risk và khó rollback. **Chuẩn hóa từng stage hoặc cohort**.

### 29.12. Không có owner sau onboarding

Catalog trở thành inventory không ai duy trì. **Owner verification và lifecycle review định kỳ**.

### 29.13. Gọi mọi service là fully onboarded

Che thiếu hụt về policy, telemetry hoặc ownership. **Báo adoption level theo capability**.

### 29.14. Không giữ legacy path trong migration window

Có thể làm gián đoạn delivery. **Coexistence có bounded window và single writer authority**.

## 30. Checklist trước khi đánh dấu service đã onboard

1. Stable service ID đã được xác nhận?
2. Duplicate records/aliases đã kiểm tra?
3. Owner/service team/on-call đã xác minh?
4. Repository IDs và links đúng?
5. Runtime targets/environment mapping đúng?
6. Owned/shared/consumed resources được phân biệt?
7. Dependencies và critical consumers được map?
8. CI/CD status có source và freshness?
9. Deployment revision khớp runtime?
10. Dashboards/logs/traces/alerts/runbooks truy cập được?
11. Data classification được xác nhận?
12. Secrets chỉ dùng references và access policies?
13. Policy evidence/unknowns/exceptions hiển thị đúng?
14. Cost mapping có authority và freshness?
15. Catalog fields có provenance?
16. Automation scopes và write permissions được review?
17. No destructive action chạy trong read-only discovery?
18. IaC import/plan được review nếu có?
19. Rollback/change plan có cho mutations?
20. Service owner đã acceptance?
21. Support/on-call boundaries rõ?
22. Reconciliation và stale detection hoạt động?
23. Adoption level phản ánh capability thật?
24. Known gaps và next actions có owner?
25. Lifecycle review date/trigger được đặt?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tiếp nhận dịch vụ đang chạy là con đường quan trọng để IDP tạo giá trị trên toàn bộ estate hiện có. Brownfield onboarding không cần bắt đầu bằng việc tạo lại repository, pipeline, database hoặc runtime. Hãy khám phá service và resources, xác minh stable identity và ownership, đánh giá risk, rồi chọn adoption path phù hợp: register, observe, govern, integrate, automate từng phần hoặc migrate khi có lý do.

Quy trình đáng tin cậy đi theo chuỗi **read-only discovery → identity/owner resolution → risk/readiness assessment → adoption plan → catalog registration → runtime/CI/CD/observability linkage → policy evidence → approved automation → validation/owner acceptance → reconciliation và lifecycle review**. Giữ source of truth theo từng field, phân biệt desired/observed state, bảo vệ secrets và không cho automation tác động resource khi mapping chưa được xác minh. IaC import, identity transition, pipeline migration và replatform cần change plan, canary, rollback và owner approval riêng.

Mục tiêu là giúp developer tìm thấy service, hiểu ai chịu trách nhiệm, xem trạng thái thực tế và dần sử dụng self-service capabilities mà không làm gián đoạn workload. Khi adoption được chia theo mức độ, có evidence và có quyền quyết định rõ, IDP có thể mở rộng từ service mới sang cả hệ thống legacy mà không biến migration thành điều kiện bắt buộc cho mọi team.
