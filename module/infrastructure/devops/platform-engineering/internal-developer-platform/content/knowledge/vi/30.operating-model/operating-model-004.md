# Tách lỗi nền tảng khỏi lỗi ứng dụng để định tuyến hỗ trợ đúng nơi

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. IDP kết nối service catalog, templates, self-service APIs, guardrails, shared infrastructure, deployment workflows và developer support.  
> **Trọng tâm:** Phân loại sự cố theo service boundary và bằng chứng kỹ thuật để phân biệt lỗi platform, application, infrastructure/provider, integration, identity/security và data; định tuyến đúng owner, giữ incident ownership xuyên suốt và khôi phục developer/user journey.  
> **Quy ước:** Tên service, log, mã lỗi, sơ đồ và tình huống trong bài là ví dụ giả định. Mỗi tổ chức cần điều chỉnh taxonomy, severity và routing theo hệ thống thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi platform với lỗi application dựa trên component và contract bị lỗi.
2. Nhận diện các nhóm lỗi infrastructure/provider, integration, identity/security, data và configuration.
3. Phân biệt symptom, trigger, contributing factor và root cause.
4. Xác định service boundary, primary owner, resolver và incident commander.
5. Thu thập evidence từ operation IDs, logs, metrics, traces, events, deployment history và provider status.
6. Dùng decision tree để định tuyến mà không bắt developer tự đoán team.
7. Phân biệt lỗi portal/control plane với lỗi workload/data plane.
8. Xác định khi nào lỗi platform gây ra lỗi ứng dụng và cần phối hợp nhiều nhóm.
9. Chuẩn hóa error taxonomy, API response, correlation IDs và user-facing messages.
10. Thiết kế triage, escalation, handoff và verification runbooks.
11. Tránh misrouting, ticket ping-pong và đóng incident khi user journey chưa phục hồi.
12. Đo routing accuracy, time to assign, MTTR, recurrence và developer effort.
13. Áp dụng mô hình vào các tình huống portal, provisioning, deployment, identity và runtime.
14. Xây checklist vận hành để incident được giao đúng owner ngay từ lần đầu.

## 1. Vì sao cần tách lỗi platform khỏi lỗi application?

Một developer dùng IDP tạo service và deploy lên Kubernetes. Pipeline báo thành công nhưng application không nhận traffic. Developer báo “platform bị lỗi” vì họ thao tác qua portal. Platform team kiểm tra portal và thấy API vẫn healthy. Application team cho rằng cluster hoặc network có vấn đề. Infrastructure team lại thấy cluster xanh.

Cả ba nhận định có thể đúng ở phạm vi riêng, nhưng chưa trả lời được câu hỏi quan trọng: **đâu là boundary đầu tiên không thực hiện đúng contract và ai phải hành động tiếp theo?**

Nếu không phân biệt rõ, tổ chức thường gặp:
- Ticket bị chuyển qua lại giữa platform, infrastructure và application teams.
- Incident commander không được chỉ định vì mỗi team chờ team khác nhận.
- Developer phải cung cấp lại cùng thông tin cho nhiều nhóm.
- Symptom được xử lý tạm thời nhưng root cause nằm ở integration hoặc template.
- Application bị ảnh hưởng bởi platform change nhưng incident bị gán nhầm cho app owner.
- Platform team bị kéo vào debug business logic không thuộc phạm vi.
- Infrastructure team nhận ticket thiếu resource ID, evidence và scope.
- Báo cáo incident phân loại sai, làm metrics và cải tiến sai hướng.

### 1.1. Mục tiêu là định tuyến theo bằng chứng

Phân loại tốt cần trả lời:
1. Người dùng thấy symptom gì?
2. Service hoặc user journey nào bị ảnh hưởng?
3. Operation/component nào thực hiện bước thất bại?
4. Contract nào bị vi phạm?
5. Evidence nào xác nhận boundary đó?
6. Ai sở hữu boundary và có quyền khắc phục?
7. Có nhiều layer cùng lỗi hay không?
8. Làm sao xác minh toàn bộ journey đã phục hồi?

### 1.2. Nơi phát hiện lỗi không nhất thiết là nơi gây lỗi

Portal có thể hiển thị error từ cloud provider. CI pipeline có thể báo lỗi do application test. Application có thể trả HTTP 503 vì database shared outage. Alert phát ra từ Kubernetes nhưng root cause là image do application team build.

**Kênh phát hiện, nơi hiển thị symptom và component gây lỗi có thể khác nhau.** Định tuyến theo nơi developer bấm nút thường dẫn tới sai owner.

## 2. Xác định các service boundary trong IDP

Một IDP thường có nhiều lớp độc lập nhưng liên kết với nhau.

| Layer | Thành phần điển hình | Contract chính |
| --- | --- | --- |
| Developer experience | Portal, catalog, docs, search | UI/API và khả năng tìm kiếm |
| Platform control plane | Provisioning workflow, orchestration, policy | Operation lifecycle và state |
| Platform capability | Template, deployment, resource provisioning | Capability input/output và SLO |
| Integration | Provider adapters, webhooks, API clients | Protocol, schema, auth, retry |
| Infrastructure | Cloud account, network, cluster, storage | Capacity, availability, network/runtime |
| Identity/security | IAM, secrets, certificates, policy engine | Authentication, authorization, trust |
| Application | Code, runtime, API, business logic | Application contract và user behavior |
| Data | Database, queue, object storage, data pipeline | Data integrity, retention, delivery |

~~~mermaid
flowchart TB
    DEV["Developer / product team"] --> UX["Developer experience: portal and catalog"]
    UX --> CP["Platform control plane: workflow and policy"]
    CP --> INT["Integration: provider and system adapters"]
    INT --> INF["Infrastructure: network, cluster and storage"]
    INF --> APP["Application workload and data plane"]
    APP --> DATA["Business APIs and data behavior"]
    IAM["Identity and security controls"] -.-> UX
    IAM -.-> CP
    IAM -.-> INF
    IAM -.-> APP
~~~

### 2.1. Control plane và data plane

- **Control plane:** nhận request, kiểm tra policy, điều phối provisioning, ghi trạng thái và quản lý lifecycle.
- **Data plane:** thực thi workload, xử lý request người dùng, truyền dữ liệu và chạy business logic.

Ví dụ:
- Portal và provisioning API thuộc control plane.
- Kubernetes workload và application traffic thuộc data plane.
- Kubernetes API/control plane có thể là infrastructure/runtime service; application pod là workload.
- Một control-plane operation có thể thành công trong khi data-plane readiness chưa đạt.

Không đồng nhất “resource đã tạo” với “application đã hoạt động”.

### 2.2. Boundary phải có owner và evidence

Mỗi boundary cần:
- Service/capability ID.
- Owner và support route.
- Input/output contract.
- SLI/SLO.
- Dependency list.
- Logs/metrics/traces.
- Error taxonomy.
- Runbook.
- Change/version history.

Nếu thiếu các trường này, routing sẽ phụ thuộc vào kiến thức cá nhân.

## 3. Phân loại lỗi platform

Lỗi platform xảy ra khi một capability hoặc control-plane component không thực hiện đúng contract mà developer tiêu thụ.

### 3.1. Developer portal và catalog

Ví dụ:
- Portal không đăng nhập được dù identity provider healthy.
- Catalog search trả kết quả sai hoặc không tìm thấy service tồn tại.
- Owner/dependency metadata hiển thị stale.
- Portal gọi API sai hoặc không render operation state.
- Permission check của portal bị lỗi.
- UI báo thành công dù backend operation thất bại.

Primary owner thường là portal/catalog capability owner. Nếu symptom do upstream identity hoặc catalog source system, cần route thêm integration/system owner.

### 3.2. Provisioning workflow và orchestration

Ví dụ:
- Workflow không chuyển state sau provider response.
- Retry tạo duplicate resources.
- Operation treo ở WAITING hoặc FAILED nhưng không có reason.
- Compensation/cleanup không chạy.
- Idempotency key xử lý sai.
- Resource tạo xong nhưng binding không được ghi.
- Policy evaluation dùng metadata sai.
- Workflow báo COMPLETE trước khi readiness checks đạt.

Primary owner là capability/workflow owner; provider adapter hoặc infrastructure owner tham gia khi evidence chỉ ra boundary tương ứng.

### 3.3. Template và paved road

Ví dụ:
- Template sinh cấu hình sai hoặc thiếu required files.
- Generated pipeline dùng action/version không còn hỗ trợ.
- Default resource request vi phạm policy.
- Health check hoặc observability instrumentation bị thiếu.
- Upgrade template làm breaking change ngoài compatibility policy.

Template owner chịu trách nhiệm artifact/template contract. Application owner vẫn phải review code/config được sinh ra và chịu trách nhiệm business logic; nhưng lỗi mặc định do template tạo ra cần được xử lý ở platform/template boundary.

### 3.4. Deployment capability

Ví dụ:
- Platform deployment workflow không submit manifest.
- Promotion state không cập nhật.
- Rollback action gọi sai revision.
- Environment approval không được thực thi.
- Workflow báo deploy thành công trước khi rollout hoàn tất.
- Platform adapter gửi sai namespace hoặc service account.

Nếu workflow đúng nhưng application image crash do code, route tới app owner. Nếu cluster không schedule pod do node/capacity failure, route tới infrastructure/runtime owner.

## 4. Phân loại lỗi application

Application error xảy ra khi workload hoặc business service không thực hiện đúng behavior mà application team sở hữu.

### 4.1. Code và business logic

Ví dụ:
- Unhandled exception.
- Invalid business calculation.
- API trả response sai schema.
- Request validation lỗi.
- Deadlock hoặc race condition trong application.
- Feature flag bật nhầm.
- Application tự trả 500 dù dependency healthy.

Primary owner là application/service owner.

### 4.2. Application configuration

Ví dụ:
- Sai environment variable.
- Connection string sai nhưng resource/binding hợp lệ.
- App trỏ nhầm database/schema.
- Timeout/retry config không phù hợp.
- Feature flag hoặc route config sai.
- App dùng image tag hoặc secret reference cũ.

Nếu platform binding contract trả đúng output nhưng app cấu hình sai cách sử dụng, application owner xử lý. Nếu platform tạo output sai hoặc tài liệu/template hướng dẫn sai, capability owner cùng tham gia.

### 4.3. Dependencies do application chọn

Ví dụ:
- Library upgrade gây regression.
- Driver không tương thích với engine version được support.
- Application query làm database quá tải.
- Retry storm từ client.
- Memory leak trong application process.
- Consumer xử lý message không idempotent.

Application team chịu trách nhiệm chọn, kiểm thử và vận hành dependency usage trong supported contract. Infrastructure/data team hỗ trợ nếu backend behavior vi phạm contract.

### 4.4. Business data correctness

Ví dụ:
- Schema migration sai.
- Duplicate transaction.
- Data mapping lỗi.
- Business invariant bị phá vỡ.
- Application ghi nhầm tenant.
- Restore xong nhưng app không reconcile state.

Data/platform infrastructure có thể cung cấp backup và restore capability; application/data owner xác nhận business correctness.

## 5. Phân loại lỗi infrastructure và provider

Infrastructure error xảy ra ở lớp cloud/runtime/network/storage/compute hoặc shared service mà infrastructure team sở hữu.

### 5.1. Compute và Kubernetes runtime

Ví dụ:
- Node unavailable.
- Cluster API outage.
- Scheduler không có capacity.
- CNI/plugin lỗi.
- CSI/storage mount lỗi.
- Node pressure hoặc runtime daemon lỗi.
- Shared ingress/load balancer outage.
- Cluster upgrade gây disruption ngoài maintenance contract.

Primary owner là runtime/infrastructure team. Application owner cung cấp workload context và xác minh sau mitigation.

### 5.2. Network, DNS và connectivity

Ví dụ:
- Route/firewall/security group chặn traffic.
- DNS resolver lỗi.
- Private endpoint không reachable.
- Load balancer backend health fail.
- Certificate chain ở network ingress không hợp lệ.
- Egress/NAT quota exhausted.

Network owner xử lý infrastructure boundary. Nếu application gọi sai hostname/port hoặc dùng protocol không đúng, application owner xử lý.

### 5.3. Storage và shared data services

Ví dụ:
- Persistent volume không attach.
- Shared PostgreSQL cluster failover.
- Broker cluster mất quorum.
- Object storage provider outage.
- Shared cache cluster unavailable.
- Backup service không tạo recovery point theo contract.

Primary owner theo service catalog. Nếu issue chỉ ở schema/query/client usage, app/data owner tham gia.

### 5.4. Provider-managed service

Provider API có thể trả 429/5xx hoặc thay đổi behavior. Integration owner xác minh adapter/retry/error mapping; infrastructure/provider owner quản lý provider relationship, support case và backend impact.

Không tự gán provider error thành platform bug khi request vượt quota hoặc provider có incident đã công bố.

## 6. Phân loại lỗi integration

Integration failure xảy ra tại boundary kết nối hai hệ thống, kể cả khi hai hệ thống riêng lẻ vẫn healthy.

### 6.1. API/client integration

- Endpoint hoặc API version thay đổi.
- Token scope thiếu.
- Timeout quá ngắn.
- Retry policy tạo duplicate.
- Error mapping làm mất provider detail.
- Rate limit/throttling.
- Pagination hoặc schema parsing sai.
- TLS handshake/certificate mismatch.

Integration owner chịu trách nhiệm adapter/client contract; system owners chịu trách nhiệm API/service phía mình.

### 6.2. Event/webhook integration

- Webhook delivery thất bại.
- Signature verification lỗi.
- Event schema không tương thích.
- Consumer lag tăng.
- Message bị đưa vào DLQ.
- Ordering/partition assumption sai.
- Retry/replay tạo duplicate effects.
- Event được publish nhưng consumer không nhận.

Phải xác định producer, broker/transport và consumer boundaries. Publish success không chứng minh business processing success.

### 6.3. CI/CD integration

- Source control webhook không tới pipeline.
- Runner không lấy được artifact.
- Registry authentication lỗi.
- Deployment action gọi API sai.
- Artifact digest/tag mapping sai.
- Pipeline service healthy nhưng project-specific pipeline definition fail.

Platform CI integration owner xử lý shared integration. Application team xử lý project-specific build/test script. Infrastructure team xử lý runner/registry/network backend theo ownership.

## 7. Identity, security, policy và access errors

### 7.1. Authentication failure

Authentication trả lời “principal là ai?”. Ví dụ:
- Token expired hoặc issuer không được tin cậy.
- OIDC federation config sai.
- Certificate hết hạn.
- Service account không được tạo.
- Identity provider outage.

Route tới identity integration/system owner; nếu application tự xử lý token sai thì application owner tham gia.

### 7.2. Authorization failure

Authorization trả lời “principal có quyền làm việc này không?”. Ví dụ:
- IAM role thiếu permission.
- RBAC binding sai.
- Namespace policy chặn action.
- User không thuộc group được phép.
- Secret access policy deny.

Cần phân biệt policy deny đúng với policy engine/config bug. Một deny hợp lệ không phải incident platform; một policy evaluation sai hoặc identity mapping sai có thể là platform/security incident.

### 7.3. Security incident

Credential compromise, unauthorized access, data exposure hoặc suspected exfiltration phải dùng security incident route. Không đưa raw secret hoặc forensic details vào ticket thông thường.

Security authority điều phối containment; platform/infrastructure/application owners thực hiện remediation trong layer của mình.

## 8. Configuration và ownership mistakes

Một số lỗi khó phân loại vì config có thể được sinh bởi platform nhưng được chỉnh bởi consumer.

| Nguồn config | Ví dụ | Primary owner |
| --- | --- | --- |
| Platform default/template | Template sinh sai port hoặc health path | Template/capability owner |
| Platform workflow output | Binding trả sai endpoint | Capability/integration owner |
| Infrastructure baseline | Network policy mặc định sai | Infrastructure/security owner |
| Application manifest | App chọn sai port/replica/env | Application owner |
| Consumer override | Team sửa template-generated config sai | Application owner |
| Shared policy | Rule áp dụng nhầm tenant | Policy owner và affected system owner |

### 8.1. Provenance của configuration

Để route đúng, cần biết:
- Config do ai tạo?
- Có nguồn authoritative nào?
- Version nào sinh ra?
- Ai chỉnh sau đó?
- Drift có được phát hiện không?
- Supported override boundary là gì?

Nếu không có provenance, team có thể tranh cãi ai đã thay đổi giá trị.

### 8.2. Không mặc định consumer luôn sai

Một developer có thể sửa config vì template thiếu khả năng cần thiết. Nếu supported path không thể biểu diễn use case hợp lệ, đó có thể là capability gap. Triage cần xác định contract có đủ rõ và implementation có đúng contract không.

## 9. Symptom, trigger, contributing factor và root cause

Không dùng một error message làm kết luận root cause.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Symptom | Điều người dùng/monitor quan sát | Application trả 503 |
| Trigger | Sự kiện kích hoạt | Cluster node restart |
| Contributing factor | Điều làm sự cố nặng hơn | Pod disruption budget sai |
| Root cause | Lý do hệ thống cho phép failure xảy ra | Runtime upgrade không tương thích với plugin |
| Detection gap | Vì sao phát hiện chậm | Không có alert cho provisioning readiness |
| Recovery gap | Vì sao khôi phục chậm | Không có runbook hoặc rollback path |

### 9.1. Một incident có thể có nhiều root causes

Ví dụ:
- Platform template tạo timeout quá thấp.
- Application retry không có backoff.
- Shared database capacity đã gần giới hạn.
- Alert chỉ theo dõi database CPU, không theo dõi queueing.

Không ép incident vào một nhãn duy nhất nếu có nhiều contributing failures. Chọn primary cause để thống kê, nhưng giữ liên kết với các corrective actions khác.

### 9.2. Phân biệt root cause với owner

Root cause có thể nằm ở một component, nhưng owner cần phối hợp nhiều nhóm để khôi phục. Ownership không phải là phán xét lỗi cá nhân; nó là quyền và trách nhiệm hành động trong boundary.

## 10. Evidence cần thu thập trước khi định tuyến

### 10.1. Request và operation context

- Service/resource ID.
- Operation/request ID.
- Environment, region, namespace.
- Timestamp và timezone.
- Actor/service identity.
- API endpoint/action.
- Operation state và last successful step.
- Error code và sanitized message.
- Recent deployment/configuration version.

### 10.2. Runtime evidence

- Application logs.
- Platform workflow logs.
- Infrastructure/provider events.
- Metrics và SLI.
- Distributed traces.
- Kubernetes events/pod status.
- Network flow/DNS logs.
- IAM audit events.
- Queue depth/consumer lag.
- Database connection/query metrics.
- CI/CD run and artifact IDs.

### 10.3. Change correlation

Kiểm tra thay đổi gần thời điểm bắt đầu:
- Platform release/template version.
- Infrastructure maintenance/cluster upgrade.
- Provider API/region incident.
- Application deployment/config change.
- IAM/secret/certificate rotation.
- Network/policy update.
- Schema/event contract change.

Thời điểm trùng nhau là clue, không tự động chứng minh causation.

### 10.4. Evidence hygiene

- Mask secrets/tokens.
- Không đính kèm raw customer data nếu không cần.
- Giữ timestamps và correlation IDs.
- Ghi source và thời điểm thu thập.
- Tách confirmed facts khỏi hypotheses.
- Dùng restricted security channel cho sensitive evidence.

## 11. Decision tree để phân loại và route

~~~mermaid
flowchart TD
    A["Report symptom and capture IDs"] --> B["Identify affected journey and scope"]
    B --> C{"Security or data exposure suspected?"}
    C -->|Yes| SEC["Security incident route"]
    C -->|No| D{"Which contract failed first?"}
    D -->|Portal/catalog/workflow| P["Platform capability owner"]
    D -->|API/webhook/provider adapter| I["Integration owner"]
    D -->|Cluster/network/storage/provider| INF["Infrastructure/provider owner"]
    D -->|Code/schema/business behavior| APP["Application owner"]
    D -->|Identity/access/policy| ID["Identity/security/policy owner"]
    D -->|Unknown| TRIAGE["Intake owner keeps incident and gathers evidence"]
    P --> E["Check dependent boundaries and recent changes"]
    I --> E
    INF --> E
    APP --> E
    ID --> E
    TRIAGE --> E
    SEC --> F["Contain, coordinate and preserve evidence"]
    E --> G{"Multiple layers or broad impact?"}
    G -->|Yes| IC["Assign incident commander"]
    G -->|No| H["Primary resolver continues"]
    IC --> J["Mitigate and verify end-to-end journey"]
    H --> J
    F --> J
~~~

### 11.1. Câu hỏi đầu tiên: contract nào fail đầu tiên?

Ví dụ:
- Portal API trả 500 trước khi gửi provisioning request → platform portal boundary.
- Workflow gọi provider API và nhận 429 → provider/integration boundary, kiểm tra quota/retry.
- Database được tạo nhưng binding API trả endpoint sai → provisioning/binding capability hoặc integration.
- Pod chạy nhưng app trả business 500 → application boundary, kiểm tra dependencies.
- Pod không schedule vì node capacity → infrastructure/runtime.
- App nhận 403 vì IAM role thiếu scope → identity/policy boundary hoặc consumer configuration.

### 11.2. Khi chưa biết boundary

Không yêu cầu developer tự phân loại. Intake owner giữ ticket, thu thập evidence và mời primary resolver phù hợp. Nếu P1/P2 hoặc impact rộng, chỉ định incident commander sớm.

## 12. Symptom-to-owner routing matrix

| Symptom | Evidence đầu tiên | Primary route |
| --- | --- | --- |
| Portal 5xx diện rộng | Portal logs, gateway metrics | Platform portal on-call |
| Catalog sai owner/dependency | Catalog source, sync job | Catalog capability owner |
| Provisioning operation treo | Operation state, workflow logs | Provisioning capability owner |
| Provider API 429/5xx | Provider response, quota, status | Integration/provider owner |
| Database create thành công, app không connect | Binding, DNS, network, IAM | Capability + network/identity/app owners |
| Pod không schedule | Scheduler events, node capacity | Runtime/infrastructure |
| Pod chạy nhưng process crash | Container logs, exit code | Application owner |
| App trả 500 với DB healthy | App traces/query/errors | Application owner |
| Secret access denied | Principal, policy decision, audit | Identity/secrets owner |
| Policy deny hợp lệ | Policy rule, request metadata | Consumer owner nếu request sai |
| Policy engine đánh giá sai | Policy version, evaluation trace | Policy capability/security owner |
| Webhook không tới pipeline | Delivery logs, signature, endpoint | Integration owner |
| CI test fail do assertion | Test output và commit | Application owner |
| Shared cluster mất quorum | Cluster/provider telemetry | Infrastructure owner |
| Một tenant bị lỗi do shared policy | Tenant metadata, policy evaluation | Policy/infrastructure owner |
| Data sai sau restore | Restore record, app invariants | Data owner + application owner |

### 12.1. Routing không phải chuyển ticket rồi quên

Primary route nhận trách nhiệm triage và phải:
- Acknowledge.
- Xác nhận impact/scope.
- Ghi evidence và hypothesis.
- Chỉ định resolver.
- Gọi owner khác nếu boundary liên quan.
- Cập nhật reporter.
- Giữ incident tới khi receiving owner chấp nhận handoff.

## 13. Chẩn đoán theo từng layer

### 13.1. Portal/catalog

Kiểm tra:
- Portal availability và frontend errors.
- API gateway status.
- Auth/session/token.
- Catalog query/source sync.
- Browser/client compatibility.
- Recent UI/API release.
- Feature flag.
- Tenant/permission filter.

Không kết luận portal lỗi nếu chỉ một user thiếu quyền hợp lệ.

### 13.2. Platform workflow

Kiểm tra:
- Operation ID và state transitions.
- Queue/worker health.
- Idempotency key.
- Last successful step.
- Retry count/backoff.
- Compensation/cleanup.
- Provider response.
- Workflow schema/version.
- Correlation giữa portal, orchestrator và adapter.

### 13.3. Integration/provider

Kiểm tra:
- Endpoint/API version.
- Authentication scopes.
- Provider request ID.
- Rate limit/quota.
- Timeout/retry.
- Schema response.
- TLS/DNS/network.
- Provider status/case.
- Adapter release và compatibility.

### 13.4. Infrastructure/runtime

Kiểm tra:
- Cluster/node health.
- Scheduler events.
- CNI/CSI/ingress.
- Capacity/quota.
- Network flow.
- DNS resolver.
- Storage backend.
- Shared service SLO.
- Maintenance/change events.

### 13.5. Application

Kiểm tra:
- Release/commit/image digest.
- App logs and stack traces.
- Config/feature flags.
- Health/readiness probes.
- Dependency calls.
- Resource limits.
- Query/transaction behavior.
- Business metrics.
- Application SLO.

### 13.6. Identity/security

Kiểm tra:
- Principal/issuer/audience.
- Token expiry.
- Role bindings/scopes.
- Policy decision and version.
- Secret/certificate status.
- Audit events.
- Trust relationship.
- Recent rotation/change.

## 14. Error taxonomy và API response contract

### 14.1. Error fields

Một platform API response nên có:
- Stable error code.
- Safe human-readable message.
- Category/layer.
- Retryability.
- Correlation/operation ID.
- Remediation hint.
- Documentation reference.
- Support route hoặc owner ID nếu phù hợp.

Không trả stack trace, secret hoặc provider credential cho developer.

### 14.2. Error taxonomy mẫu

| Code | Category | Meaning | Typical route |
| --- | --- | --- | --- |
| PLATFORM_VALIDATION_FAILED | Platform | Request metadata không hợp lệ | Consumer/platform docs |
| PLATFORM_WORKFLOW_FAILED | Platform | Orchestration step thất bại | Capability owner |
| PLATFORM_STATE_CONFLICT | Platform | Operation/resource state conflict | Capability owner |
| PROVIDER_RATE_LIMITED | Integration/provider | Provider throttling | Integration owner |
| PROVIDER_UNAVAILABLE | Integration/provider | Provider không sẵn sàng | Integration/provider owner |
| NETWORK_UNREACHABLE | Infrastructure | Endpoint/route không reachable | Network owner |
| RUNTIME_CAPACITY_EXHAUSTED | Infrastructure | Không có capacity | Runtime owner |
| IDENTITY_AUTHENTICATION_FAILED | Identity | Principal/token không hợp lệ | Identity owner/consumer |
| AUTHORIZATION_DENIED | Security/policy | Policy từ chối action | Policy owner/consumer |
| APPLICATION_HEALTH_FAILED | Application | Workload không healthy | Application owner |
| APPLICATION_CONFIGURATION_INVALID | Application | Runtime config sai | Application owner |
| DEPENDENCY_TIMEOUT | Depends on evidence | App/integration/backend dependency timeout | Trace tới boundary |
| DATA_INTEGRITY_VIOLATION | Data | Data invariant bị vi phạm | Data/application owner |

Một error code không thể thay thế evidence. Ví dụ DEPENDENCY_TIMEOUT cần trace để xác định dependency nào và boundary nào hết timeout.

### 14.3. HTTP status semantics

- 400: request syntax/validation sai.
- 401: authentication cần thiết hoặc không hợp lệ.
- 403: authenticated nhưng không được phép.
- 404: resource không tồn tại hoặc không được phép tiết lộ.
- 409: state conflict/idempotency conflict.
- 422: request hợp lệ về cú pháp nhưng không thỏa business/policy validation.
- 429: rate limit/quota.
- 500: lỗi nội bộ không dự kiến.
- 502/503/504: upstream/service unavailable/gateway timeout tùy contract.

Không dùng HTTP 500 cho mọi lỗi để developer không phân biệt được input, policy, provider và internal failures.

### 14.4. Response example

~~~json
{
  "error": {
    "code": "PROVIDER_RATE_LIMITED",
    "category": "integration",
    "message": "The database provider is temporarily throttling requests.",
    "retryable": true,
    "retryAfterSeconds": 30,
    "operationId": "op-2048",
    "correlationId": "corr-9f31",
    "remediation": "Wait for the retry window or contact the database platform support route if the operation remains pending."
  }
}
~~~

Message phải giúp developer biết bước tiếp theo, nhưng không đổ lỗi cho provider nếu chưa có evidence.

## 15. Observability và correlation xuyên boundary

### 15.1. Correlation IDs

Mỗi workflow nên mang:
- Request ID từ portal.
- Operation ID từ provisioning.
- Trace ID qua service calls.
- Provider request ID.
- Deployment/run ID.
- Resource ID.
- Incident ID.

ID phải được truyền qua logs, events và support tickets theo quy ước. Không dùng token hoặc user secret làm correlation identifier.

### 15.2. Distributed traces

Trace có thể cho biết:
- Portal API latency.
- Orchestrator queue wait.
- Policy evaluation time.
- Provider API latency.
- Network/binding step.
- Readiness check.
- Application startup/health.

Một span lỗi là clue về boundary, nhưng cần kết hợp metrics/logs và contract semantics.

### 15.3. Metrics theo layer

| Layer | Useful signals |
| --- | --- |
| Portal | Request rate, 4xx/5xx, latency, login failures |
| Workflow | Queue age, state duration, retry, stuck operations |
| Capability | Success rate, provisioning time, readiness failures |
| Integration | Provider error, throttling, timeout, schema failures |
| Infrastructure | Node/network/storage/database health, capacity |
| Identity/security | Auth failures, policy denies, token/cert expiry |
| Application | Error rate, latency, saturation, business success |

### 15.4. Alert phải chỉ ra action owner

Một alert tốt có:
- Service/capability ID.
- Severity.
- Impact signal.
- Runbook.
- Primary owner/on-call.
- Relevant dashboard.
- Correlation/resource IDs.
- Escalation route.

Alert “CPU high” không đủ nếu không nói workload/service nào và ai cần hành động.

## 16. Ownership, triage và handoff

### 16.1. Vai trò

- **Reporter:** mô tả symptom, impact và cung cấp evidence an toàn.
- **Intake owner:** tạo record, xác nhận nhận, phân loại sơ bộ và route.
- **Primary resolver:** nhận trách nhiệm điều tra boundary đầu tiên.
- **Component owner:** sửa component thuộc phạm vi.
- **Incident commander:** điều phối nhiều team và communication.
- **Service owner:** xác minh user journey và quyết định service restored.
- **Problem owner:** theo dõi root-cause corrective actions.

### 16.2. RACI tham chiếu

| Hoạt động | Intake | Platform | Infrastructure | Application | Security |
| --- | --- | --- | --- | --- | --- |
| Create incident record | A/R | I | I | I | I |
| Initial classification | R | C | C | C | C |
| Portal/workflow triage | C | A/R | C | I | C |
| Provider adapter triage | C | A/R hoặc R theo charter | R/C | I | C |
| Cluster/network triage | C | C | A/R | C | C |
| Application behavior triage | C | C | C | A/R | C |
| Security incident command | I | R/C | R/C | R/C | A |
| Cross-team coordination | R/C | R | R | R | C |
| End-to-end restoration verification | C | R/C | R/C | A/R theo service | C |
| Post-incident actions | C | A/R theo action | A/R theo action | A/R theo action | A/R theo action |

RACI phải được điều chỉnh để mỗi quyết định có một accountable owner. Incident commander là vai trò điều phối, không thay thế component accountability.

### 16.3. Handoff acceptance

Handoff chỉ hoàn tất khi receiving team:
- Xác nhận nhận ownership.
- Có incident ID, severity và impact.
- Có timeline, evidence và changes.
- Biết action đã thử.
- Biết workaround và residual risk.
- Có next update deadline.

Không chuyển ticket chỉ vì một team cho rằng lỗi “có vẻ” thuộc team khác.

~~~mermaid
sequenceDiagram
    participant R as Reporter / intake
    participant P as Primary resolver
    participant I as Incident commander
    participant S as Supporting owner
    participant O as Service owner
    R->>P: Incident ID, impact and evidence
    P->>P: Confirm first failing boundary
    alt Single boundary
        P-->>R: Acknowledge ownership and next update
    else Multiple boundaries or broad impact
        P->>I: Request cross-team coordination
        I->>S: Assign supporting investigation
        S-->>I: Findings, mitigation and evidence
        I->>O: Coordinate end-to-end restoration check
        O-->>I: User journey verified
        I-->>R: Status and next update / resolution
    end
~~~

## 17. Shared incident và platform-induced application failure

### 17.1. Platform có thể gây lỗi trong application

Ví dụ:
- Template sinh liveness probe sai khiến pod restart liên tục.
- Deployment workflow truyền sai environment variable.
- Secret binding cấp reference sai version.
- Network policy update chặn traffic.
- Runtime upgrade thay đổi behavior.
- Provisioning tạo database tier không đủ capacity.
- Policy engine áp nhầm namespace.

Application là nơi symptom xuất hiện, nhưng cause có thể thuộc platform/infrastructure. App owner vẫn có vai trò bảo vệ người dùng và cung cấp evidence; platform/infrastructure owner sửa nguồn gây lỗi.

### 17.2. Application có thể gây tải lên platform

Ví dụ:
- Retry storm làm provisioning API quá tải.
- Một pipeline gửi hàng nghìn requests.
- Application tạo quá nhiều resources.
- Log volume làm telemetry backend quá tải.
- Client polling quá nhanh.

Có thể có trách nhiệm shared: app team sửa client behavior; platform team bổ sung rate limit, quota, backpressure và feedback.

### 17.3. Một incident, nhiều component owners

Đặt một incident commander, nhưng tạo actions theo layer:
- Mitigate immediate user impact.
- Fix platform/infrastructure boundary.
- Fix application usage.
- Add guardrails/observability.
- Update contract/docs.
- Verify no recurrence.

Không gán blame cho team chỉ vì component của họ nằm trong trace path.

## 18. Ví dụ thực tế: phân loại các tình huống thường gặp

### 18.1. Portal không đăng nhập được

Evidence:
- Portal frontend trả 502.
- Identity provider health bình thường.
- Portal backend không kết nối được session store.

Route:
- Platform portal owner là primary resolver.
- Infrastructure/session-store owner tham gia nếu backend dependency lỗi.
- Identity team chỉ tham gia nếu token/issuer evidence chỉ ra auth issue.

### 18.2. Provisioning database báo FAILED

Evidence:
- Workflow log cho thấy provider trả 429.
- Provider request ID và quota response có.
- Retry queue tăng.

Route:
- Database provisioning capability owner điều phối.
- Cloud DB integration owner xử lý throttling/retry/backoff.
- Provider/infrastructure owner kiểm tra quota và support case.
- Developer không cần mở ticket riêng cho từng layer.

### 18.3. Database tạo thành công nhưng application không kết nối

Evidence cần phân biệt:
- Binding endpoint đúng không?
- DNS resolve được từ workload không?
- Network flow có bị deny?
- IAM principal có grant?
- TLS certificate trust đúng?
- Application dùng đúng port/database name không?

Route:
- Capability owner kiểm tra output/binding contract.
- Network/identity owners xử lý nếu boundary tương ứng fail.
- Application owner xử lý client/config nếu platform output đúng.
- Incident commander điều phối nếu production impact rộng.

### 18.4. Deployment thành công nhưng pod crash

Evidence:
- Image pull thành công.
- Pod được schedule.
- Container exit code 1.
- Stack trace chỉ ra missing application config.

Route: application owner. Nếu missing config do template hoặc binding contract không cung cấp field đã cam kết, platform owner tham gia.

### 18.5. Pod pending do cluster capacity

Evidence:
- Scheduler events: insufficient CPU.
- Node pool hết capacity.
- Application request nằm trong quota đã công bố.

Route: infrastructure/runtime owner. Nếu app request vượt quota hoặc sizing sai, application owner xử lý. Nếu platform hiển thị quota sai, capability owner tham gia.

### 18.6. Policy từ chối tạo production resource

Evidence:
- Policy engine trả deny với rule ID.
- Request thiếu owner hoặc data classification.

Route: consumer/application owner bổ sung metadata nếu deny đúng. Nếu metadata có nhưng engine mapping sai, policy capability/security owner xử lý. Deny đúng không phải platform outage.

### 18.7. Một webhook không kích hoạt pipeline

Evidence:
- Source control ghi delivery 200.
- IDP webhook receiver không có event.
- Gateway logs cho thấy TLS failure.

Route: integration owner và network/certificate owner. CI pipeline owner chỉ tham gia nếu event đã tới nhưng pipeline không chạy.

## 19. Runbook định tuyến lỗi

### 19.1. Intake checklist

1. Tạo incident/ticket ID.
2. Ghi service/capability/resource ID.
3. Ghi environment, region và thời điểm.
4. Xác định user/business impact.
5. Thu operation/request/trace IDs.
6. Hỏi recent changes.
7. Kiểm tra security/data risk.
8. Gán severity sơ bộ.
9. Tra owner và support tier trong catalog.
10. Route tới primary resolver.
11. Đặt next update time.
12. Giữ ticket nếu chưa có owner nhận.

### 19.2. Resolver checklist

- Boundary nào được kiểm tra?
- Contract nào không đạt?
- Evidence confirmed là gì?
- Hypothesis nào chưa xác nhận?
- Recent changes liên quan?
- Có consumer khác bị ảnh hưởng?
- Có workaround an toàn?
- Cần owner nào tham gia?
- Cần rollback/forward fix?
- Điều kiện để verify restoration?

### 19.3. Runbook template

~~~text
Incident ID:
Service / capability:
Primary owner:
Environment / region:
Severity:
User/business impact:
Symptom:
First failing boundary:
Evidence:
Recent changes:
Confirmed facts:
Open hypotheses:
Mitigation:
Supporting owners:
Next action and owner:
Next update time:
Restoration verification:
Follow-up actions:
~~~

### 19.4. Không thực hiện hành động phá hoại chỉ để phân loại

Không drop resource, revoke credential, purge queue, restart shared cluster hoặc disable policy trong production chỉ để xem lỗi có hết không. Dùng read-only diagnostics, policy simulation, staging, canary hoặc change process đã phê duyệt.

## 20. Escalation khi chưa xác định được owner

Nếu catalog thiếu owner hoặc evidence chưa đủ:
- Intake/service desk giữ incident.
- Platform service owner chỉ định interim coordinator.
- Tra dependency graph và ownership registry.
- Gọi các resolver theo symptom/evidence.
- Nếu impact lớn, chỉ định incident commander.
- Escalate tới engineering manager/domain owner.
- Cập nhật registry sau khi xác định boundary.

Không đóng incident với lý do “wrong team” trước khi receiving team chấp nhận.

## 21. Anti-patterns trong phân loại và routing

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Lỗi xuất hiện qua portal thì luôn là platform | Misroute application/provider issues | Route theo failing contract |
| Lỗi runtime thì luôn là application | Bỏ sót cluster/network/template cause | Kiểm tra pod, node, config provenance |
| HTTP 500 là đủ để route | Không biết layer và retryability | Error taxonomy + correlation |
| Developer phải tự tìm team | Tăng toil và delay | Catalog-driven routing |
| Chuyển ticket ngay khi nghi ngờ | Ticket ping-pong | Intake giữ ownership tới accepted handoff |
| Symptom bị coi là root cause | Fix sai layer | Tách symptom/trigger/contributing/root cause |
| Không có operation ID | Không trace workflow | Correlation xuyên boundary |
| Chỉ đọc app logs | Bỏ sót provider/network/policy | Multi-layer evidence |
| Provider 429 bị retry liên tục | Amplify outage | Backoff, quota và circuit breaker |
| Policy deny bị coi là incident | Bypass guardrails | Phân biệt deny đúng và evaluation bug |
| Platform-induced app failure bị đổ cho app | Không sửa nguồn lỗi | Trace config/template provenance |
| App retry storm bị coi là platform outage | Không xử lý consumer behavior | Shared remediation |
| Không có incident commander | Nhiều team triage rời rạc | Chỉ định command khi multi-layer |
| Đóng incident khi pod healthy | Business journey vẫn lỗi | End-to-end verification |
| Alert không có owner/runbook | Page không hành động được | Alert ownership metadata |
| Không liên kết change history | Mất clue quan trọng | Change correlation |
| Không bảo vệ sensitive evidence | Secret/data exposure | Sanitization và restricted channel |
| Một incident bị tách thành nhiều ticket không liên kết | Mất impact picture | Canonical incident và child links |
| Metrics chỉ đo MTTR | Bỏ qua routing và recurrence | Đo assign time, misroute, reopen |
| Không cập nhật catalog sau incident | Lặp lại misrouting | Ownership/contract corrective action |

## 22. Metrics đánh giá chất lượng routing

### 22.1. Routing accuracy

- First assignment accuracy.
- Misrouted ticket rate.
- Reassignment count.
- Time to identify primary owner.
- Time to accepted handoff.
- Percentage incidents with owner at creation.
- Percentage alerts with runbook/owner.

### 22.2. Incident effectiveness

- Time to acknowledge.
- Time to triage.
- Time to mitigation.
- Time to restore end-to-end journey.
- Reopen/recurrence rate.
- Cross-team incident duration.
- Provider-dependent waiting time.
- Post-incident action completion.

### 22.3. Developer experience

- Number of contacts required per incident.
- Time spent collecting repeated evidence.
- Developer effort score.
- Support satisfaction.
- Percentage incidents with useful status updates.
- Self-service diagnostics success.
- Time from report to actionable next step.

### 22.4. Platform/infrastructure/application quality

- Platform workflow failure rate.
- Infrastructure SLO impact.
- Application SLO impact.
- Integration error/timeout rate.
- Policy false-positive/false-negative rate.
- Config drift incidents.
- Shared dependency incident count.
- Change-related incidents.

### 22.5. Không tối ưu routing accuracy đơn độc

Một ticket có thể được route đúng ngay lần đầu nhưng mất nhiều giờ để restore. Cần nối routing metrics với impact, mitigation, recovery và recurrence.

## 23. Case study: production deployment fail sau platform template update

**Bối cảnh giả định:** Công ty Bình Minh có 28 application teams sử dụng IDP. Platform team vừa phát hành template version 4.2. Sau deployment, 6 services không nhận traffic; pods vẫn Running nhưng readiness probe fail.

Evidence:
- Cluster/node health bình thường.
- Image digest và application code không đổi.
- 6 services dùng template v4.2.
- Readiness path trong generated manifest đổi từ /healthz sang /ready.
- Một số app chỉ expose /healthz.
- Rollout bắt đầu ngay sau template release.

### 23.1. Phân loại ban đầu

Symptom là application readiness failure. Nhưng bằng chứng cho thấy config được template sinh ra đã thay đổi. Đây là platform/template regression gây application impact.

### 23.2. Routing

- Platform template owner: primary resolver và rollback template.
- Application owners: xác nhận health endpoint thực tế và validate service.
- Runtime/infrastructure: kiểm tra readiness probe behavior và ingress nếu cần.
- Incident commander: điều phối vì 6 production services bị ảnh hưởng.

### 23.3. Mitigation

1. Xác nhận affected template version và rollout window.
2. Stop further rollout.
3. Revert template default hoặc publish compatible patch.
4. Rollout lại manifests đã được review.
5. Verify readiness và traffic cho từng service.
6. Kiểm tra không có application-specific config khác bị thay đổi.
7. Thông báo impacted teams và next update.

### 23.4. Corrective actions

- Contract test template với representative application profiles.
- Versioned template release và canary adoption.
- Breaking-change/deprecation notice.
- Generated config provenance trong catalog.
- Readiness validation trước khi báo deploy complete.
- Ownership và support route trên template entry.

Không kết luận application team gây lỗi chỉ vì pod readiness là symptom ở runtime.

## 24. Bài tập thực hành: phân loại và định tuyến incident

**Bối cảnh giả định:** IDP có portal, provisioning workflow, Kubernetes deployment, cloud database, secrets manager, network và observability. Trong một buổi release xảy ra các báo cáo:

1. Portal trả 502 cho mọi developer.
2. Một provisioning operation ở trạng thái RUNNING hơn 40 phút.
3. Provider API trả 429.
4. Một service deploy thành công nhưng pod crash do missing environment variable.
5. Một service khác không schedule được vì insufficient CPU.
6. Một workload nhận 403 khi đọc secret.
7. Policy engine deny một request production vì thiếu data classification.
8. Một webhook đã được source control gửi nhưng IDP không nhận.
9. Một app trả 500 do schema migration sai.
10. Shared database cluster có failover và nhiều applications tăng latency.

### 24.1. Nhiệm vụ

1. Gán layer/category cho từng symptom.
2. Xác định primary resolver và supporting owners.
3. Chọn evidence cần thu trước khi route.
4. Phân biệt lỗi do request/consumer với lỗi platform/backend.
5. Xác định incident nào cần incident commander.
6. Viết status update đầu tiên cho incident ảnh hưởng nhiều services.
7. Đề xuất error codes và retryability cho từng loại.
8. Xây runbook intake và handoff.
9. Chọn end-to-end verification cho từng incident.
10. Đề xuất 8 routing metrics.
11. Viết post-incident actions để giảm misrouting và recurrence.

### 24.2. Gợi ý hướng giải

| # | Primary route | Evidence then chốt |
| --- | --- | --- |
| 1 | Platform portal | Gateway/backend logs, identity health |
| 2 | Provisioning capability | Operation state, worker queue, last step |
| 3 | Cloud integration/provider | Provider request ID, quota, retry |
| 4 | Application, trừ khi template/binding sinh thiếu biến | Manifest provenance, app logs |
| 5 | Infrastructure/runtime hoặc app sizing | Scheduler events, node capacity, quota |
| 6 | Identity/secrets hoặc consumer config | Principal, secret policy, audit |
| 7 | Consumer owner nếu deny đúng; policy owner nếu evaluation sai | Rule ID, request metadata |
| 8 | Integration/network/certificate | Webhook delivery, gateway/TLS logs |
| 9 | Application/data owner | Migration logs, schema diff, invariants |
| 10 | Infrastructure/database owner; incident commander | Failover events, DB/network metrics, app SLO |

Không nhất thiết mỗi symptom là một incident riêng. Nếu cùng root cause hoặc shared failure domain, tạo một canonical incident và liên kết các affected services.

## 25. Checklist định tuyến lỗi platform và application

| Câu hỏi | Evidence cần có |
| --- | --- |
| Service/user journey nào bị ảnh hưởng? | Service ID, environment, impact |
| Symptom và thời điểm bắt đầu? | Timestamp/timezone |
| Operation/request/trace ID có chưa? | Correlation IDs |
| Boundary nào fail đầu tiên? | Trace, logs, state transitions |
| Portal/control plane có healthy? | Portal/API/workflow SLI |
| Provider/integration có lỗi? | Provider request ID, API response |
| Infrastructure/runtime có healthy? | Cluster/network/storage events |
| Application code/config có thay đổi? | Commit, image digest, config version |
| Template/config provenance rõ? | Template version, generated manifest |
| Identity/authz/policy có liên quan? | Principal, audit, rule ID |
| Có data/security risk? | Safe evidence, restricted route |
| Recent change nào tương quan? | Deployment/change/provider timeline |
| Error code có stable category? | API error contract |
| Primary owner và support route rõ? | Catalog/ownership registry |
| Severity/coverage được xác nhận? | Impact/urgency/tier |
| Incident commander cần thiết? | Multi-layer/broad impact |
| Handoff được receiving team chấp nhận? | Incident timeline/ack |
| Workaround an toàn? | Runbook/change approval |
| User journey đã phục hồi? | End-to-end smoke/SLI |
| Root cause và contributing factors được tách? | Post-incident review |
| Corrective actions có owner/deadline? | Action tracker |
| Catalog/runbook/error taxonomy cần cập nhật? | Ownership/contract changes |
| Developer đã nhận status update? | Communication record |

## 26. Ghi nhớ

- **Định tuyến theo boundary và contract bị lỗi, không theo nơi developer nhìn thấy symptom.**
- Platform lỗi khi portal, catalog, template, orchestration hoặc capability không thực hiện đúng contract.
- Application lỗi khi code, configuration, schema, dependency usage hoặc business behavior của workload sai.
- Infrastructure/provider, integration, identity/security và data là các boundary riêng; cần route theo evidence và ownership.
- Một lỗi platform có thể biểu hiện thành application failure; một application có thể gây tải ngược lên platform. Giữ nhiều owners khi có nhiều layer liên quan.
- Phân biệt symptom, trigger, contributing factor, root cause, detection gap và recovery gap.
- Thu thập operation/resource/request IDs, timestamps, traces, logs, metrics, provider events và recent changes trước khi kết luận.
- Error taxonomy cần category, stable code, retryability, correlation ID và remediation hint; không lộ secret/stack trace.
- Intake owner giữ ticket tới khi resolver nhận handoff. Multi-layer/broad incident cần incident commander.
- Khôi phục phải được xác minh bằng developer/user journey end-to-end, không chỉ bằng health của một component.
- Đo first assignment accuracy, misroute, time to owner, handoff delay, restoration, recurrence và developer effort.
- Incident review phải cập nhật service catalog, contracts, templates, runbooks và alert ownership để giảm lỗi lặp lại.

**Câu hỏi tự kiểm tra:** Một application bắt đầu trả 503 ngay sau khi platform template được nâng version. Pod vẫn Running, cluster healthy, database reachable, nhưng readiness probe path trong manifest đã đổi. Bạn sẽ thu thập evidence nào, route incident cho ai, ai giữ incident ownership và xác minh khôi phục ở cấp nào?
