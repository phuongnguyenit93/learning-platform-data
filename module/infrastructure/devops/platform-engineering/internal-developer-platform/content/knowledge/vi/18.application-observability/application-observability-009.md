# Phân định nền tảng quan sát dùng chung với trách nhiệm theo dõi nghiệp vụ

Một tổ chức có hàng trăm dịch vụ nội bộ, nhiều nhóm phát triển và một Platform Team vận hành nền tảng observability dùng chung. Platform Team cung cấp OpenTelemetry Collector, metrics/logs/traces backends, dashboard templates, alert routing, service catalog integration và chính sách truy cập. Một ngày, dashboard cho thấy số giao dịch thanh toán thành công tăng mạnh, nhưng đội tài chính phát hiện doanh thu được ghi nhận thấp hơn nhiều. Telemetry platform vẫn xanh: Collector khỏe, query chạy tốt, không có alert hạ tầng. Vấn đề nằm ở cách billing-api phát business event: một nhánh xử lý mới ghi nhận thao tác được chấp nhận thay vì giao dịch đã commit.

Nếu Platform Team bị giao trách nhiệm “theo dõi mọi thứ”, họ có thể phải đoán ý nghĩa của hàng trăm quy trình nghiệp vụ mà không sở hữu code hoặc dữ liệu nguồn. Nếu service team tự xây toàn bộ pipeline, mỗi đội lại vận hành một hệ thống metrics, logs và alert khác nhau, làm tăng chi phí và rủi ro. Cần một ranh giới trách nhiệm rõ: **nền tảng cung cấp năng lực quan sát dùng chung và guardrails; đội sản phẩm sở hữu ngữ nghĩa, kết quả và rủi ro nghiệp vụ của dịch vụ mình**. Hai bên cùng chịu trách nhiệm về hợp đồng telemetry, khả năng chẩn đoán và phản ứng sự cố.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Service catalog quản lý danh tính, owner và dependency; templates/golden paths cung cấp instrumentation; self-service APIs và policy kiểm soát hành động; Platform Team vận hành các capability dùng chung. Chương **Quan sát ứng dụng** cần phân định rõ ai cung cấp đường đi, ai định nghĩa “dịch vụ tốt”, ai trực khi sự cố xảy ra và ai chịu trách nhiệm cải thiện kết quả người dùng.

Bài học này xây dựng operating model giữa Platform Team và product/service teams: phạm vi sở hữu, RACI, service catalog, telemetry contracts, business observability, SLI/SLO, dashboards, alerts, runbooks, incident handoff, data governance, cost allocation, exception management và cách đo hiệu quả. Các vai trò và cấu hình là mô hình tham khảo; tổ chức cần điều chỉnh theo quy mô, cơ cấu on-call, hệ thống quản lý dịch vụ và nghĩa vụ nội bộ.

## 1. Vì sao phải phân định trách nhiệm?

Observability là một chuỗi năng lực từ lúc code phát tín hiệu tới lúc người có trách nhiệm dùng bằng chứng để hành động. Chuỗi này có phần dùng chung và phần đặc thù theo từng sản phẩm.

**Nền tảng quan sát dùng chung** thường bao gồm:
- Collector, gateway, ingestion, storage, query, indexing và alert evaluation.
- SDK/instrumentation defaults, telemetry schema, service identity và resource metadata.
- Dashboard/alert templates, service catalog integration và discovery.
- RBAC/ABAC, tenant isolation, redaction, retention, query limits và audit.
- Pipeline SLO, capacity, upgrades, backup/restore và platform on-call.
- Tài liệu, golden paths, API/CLI và hỗ trợ developer.

**Theo dõi nghiệp vụ của dịch vụ** thường bao gồm:
- Định nghĩa giao dịch hoặc hành trình người dùng có ý nghĩa.
- Định nghĩa good/bad outcome, business event, correctness và freshness.
- Chọn SLI/SLO phù hợp với hợp đồng dịch vụ và người dùng.
- Instrument code paths, dependencies và asynchronous workflows.
- Dashboard sản phẩm, alert về user impact và runbook đặc thù.
- Phân tích tác động, mitigation và post-incident improvements.

| Câu hỏi | Nền tảng quan sát dùng chung | Product/service team |
|---|---|---|
| Ai vận hành Collector và backend? | Owner chính | Consumer, cung cấp yêu cầu |
| Ai định nghĩa business success? | Cung cấp framework | Owner chính |
| Ai duy trì SDK/schema mặc định? | Owner chính | Dùng, góp ý, nâng cấp |
| Ai quyết định SLO thanh toán? | Cung cấp công cụ/guidance | Owner chính cùng stakeholders |
| Ai phát hiện Collector outage? | Owner chính | Báo tác động và dùng fallback |
| Ai phát hiện giao dịch sai? | Cung cấp telemetry capability | Owner chính |
| Ai route alert tới on-call? | Vận hành routing engine | Đăng ký owner và lịch trực |
| Ai khắc phục lỗi code dịch vụ? | Hỗ trợ capability/shared dependency | Owner chính |
| Ai khắc phục lỗi query backend? | Owner chính | Cung cấp evidence/impact |
| Ai chịu trách nhiệm về dữ liệu telemetry nhạy cảm do app phát? | Guardrails và pipeline controls | Data minimization ở nguồn, semantics và compliance của domain |

**Sở hữu capability không đồng nghĩa sở hữu mọi kết quả mà capability đo được.** Platform Team chịu trách nhiệm để telemetry platform có thể nhận, lưu, truy vấn và bảo vệ dữ liệu theo hợp đồng. Product team chịu trách nhiệm bảo đảm tín hiệu nghiệp vụ của mình có ý nghĩa và phản ánh đúng kết quả mà người dùng nhận được.

## 2. Mô hình hai miền sở hữu và vùng trách nhiệm chung

Một cách dễ hiểu là chia thành ba miền:

1. **Platform-owned capabilities:** năng lực dùng chung và vận hành nền tảng.
2. **Service-owned observability:** instrumentation và cách diễn giải hành vi của từng dịch vụ.
3. **Joint contracts:** những quy tắc cần cả hai bên đồng ý để tích hợp và vận hành.

~~~mermaid
flowchart TB
    subgraph SERVICE["Miền sở hữu của Product / Service Team"]
      A["Business events and domain semantics"]
      B["Service instrumentation and dependency context"]
      C["Service SLI/SLO and business dashboards"]
      D["Service alerts, runbooks and on-call"]
      A --> B --> C --> D
    end
    subgraph SHARED["Hợp đồng và trách nhiệm chung"]
      E["Service catalog identity and ownership"]
      F["Telemetry schema / profile / version"]
      G["Access, data classification and retention"]
      H["Incident handoff and dependency map"]
    end
    subgraph PLATFORM["Miền sở hữu của Platform Team"]
      I["SDK defaults / collectors / gateways"]
      J["Storage / query / alert infrastructure"]
      K["Golden paths / portal / API / CLI"]
      L["Platform SLO / capacity / upgrades"]
      I --> J
      K --> I
    end
    B <--> F
    C <--> E
    D <--> H
    G <--> J
    F <--> I
~~~

Ranh giới không nhất thiết trùng với sơ đồ tổ chức. Có tổ chức có Observability Platform Team riêng, có tổ chức để SRE Enablement trong Developer Platform. Điều quan trọng là **mỗi capability có một owner chịu trách nhiệm cuối cùng**, có consumer và quy trình phối hợp.

### 2.1. Platform Team không phải trung tâm NOC cho mọi dịch vụ

Nếu mọi alert từ product team đều chuyển đến Platform Team, service owners dần mất quyền sở hữu vận hành. Platform Team trở thành bottleneck và phải giải thích domain mà họ không có kiến thức đầy đủ.

Ngược lại, service team không nên tự quản lý một Collector cluster hoặc storage backend chỉ vì muốn có một dashboard riêng. Năng lực dùng chung nên được vận hành như sản phẩm nội bộ có SLA/SLO, roadmap, support channel và interface ổn định.

### 2.2. Không có một ranh giới tuyệt đối

Một dependency shared như managed database, identity service hoặc event broker có thể thuộc một platform/domain team riêng. Product team vẫn sở hữu trải nghiệm của caller; dependency owner sở hữu reliability của capability; Observability Platform cung cấp telemetry plumbing. Incident cần có coordinator và quy tắc chuyển giao rõ, thay vì tranh luận “đội nào sở hữu lỗi”.

## 3. Định nghĩa vai trò và đối tượng sở hữu

Một operating model tối thiểu có thể có các vai trò sau:

| Vai trò | Trách nhiệm chính | Quyết định được sở hữu |
|---|---|---|
| **Observability Platform Team** | Vận hành telemetry control/data plane và trải nghiệm truy cập | Backend, Collector, SDK defaults, query service, platform SLO |
| **Developer Platform Team** | Service catalog, templates, self-service workflows và paved roads | Golden paths, lifecycle, service onboarding, policy integration |
| **Product/Service Team** | Code, domain semantics, business outcomes và service reliability | Business events, service SLI/SLO, alerts, runbooks |
| **Service owner** | Accountable cho một service theo catalog | Owner metadata, operational readiness, risk acceptance |
| **On-call engineer** | Triage và mitigation theo quyền/ca trực | Quyết định vận hành trong incident scope |
| **Domain/data owner** | Ý nghĩa và chất lượng dữ liệu nghiệp vụ | Event correctness, data freshness/completeness |
| **Security/privacy/data governance** | Policy về dữ liệu, quyền và retention | Data classification, access constraints, retention obligations |
| **Incident commander/coordinator** | Điều phối incident nhiều nhóm | Severity, communication, action coordination |
| **Platform consumer/developer** | Dùng capability, phản hồi usability và lỗi tích hợp | Yêu cầu, feedback, tuân thủ contract |

Một người có thể giữ nhiều vai trò ở tổ chức nhỏ; không vì thế mà trách nhiệm bị nhập nhằng. Service catalog cần thể hiện **operational owner**, không chỉ tên người tạo repository hoặc manager.

### 3.1. Platform Team sở hữu sản phẩm quan sát

Nền tảng cần có:
- Product vision và roadmap.
- Supported telemetry profiles và compatibility policy.
- Service level objectives cho ingestion/query/availability.
- On-call và incident response cho shared platform.
- Documentation, onboarding và support.
- Cost model, quota và capacity planning.
- Security controls, retention và lifecycle.
- Deprecation/migration path cho SDK, schemas và APIs.

Platform Team cũng cần đo trải nghiệm của developer như một customer nội bộ: thời gian tích hợp, số bước, lỗi cấu hình, khả năng tự xử lý và mức độ tin cậy của dashboard.

### 3.2. Service team sở hữu câu hỏi nghiệp vụ

Service team cần trả lời:
- Người dùng gọi service để hoàn thành việc gì?
- Thế nào là kết quả đúng, sai, chậm hoặc thiếu?
- Request/job nào thuộc mẫu số của SLI?
- Các dependency nào ảnh hưởng outcome?
- Alert nào thực sự cần đánh thức on-call?
- Runbook nào có thể giảm tác động một cách an toàn?
- Dữ liệu nào được phép ghi và ai có quyền xem?

Không thể suy ra câu trả lời từ CPU, pod readiness hoặc HTTP status một cách tổng quát.

## 4. Service catalog là điểm nối giữa hai miền

Service catalog nên là nguồn sự thật có quản lý cho danh tính và trách nhiệm của service. Nó giúp Platform Team cung cấp telemetry tự động và giúp service team duy trì context chính xác.

Một catalog entry tối thiểu:

~~~yaml
# Pseudoconfiguration của service catalog.
service:
  id: svc_billing_01
  name: billing-api
  description: API xử lý thanh toán và hóa đơn
  lifecycle: production
  owner:
    teamId: team-payments
    operationalOwner: payments-oncall
    escalationPolicy: oncall://payments-primary
  repository: repo://payments/billing-api
  environments:
    - staging
    - production
  workloadProfiles:
    - http-service
    - async-worker
  dependencies:
    - serviceId: svc-auth_01
      relationship: synchronous
    - resourceId: db-payments-prod
      relationship: datastore
  observability:
    profile: http-service-v2
    dashboard: dashboard://svc_billing_01
    runbook: runbook://billing-api/production
    sloRef: slo://svc_billing_01/production
~~~

Các URI là định danh logic minh họa. Catalog phải có validation, owner review và lifecycle events; một YAML rỗng trong repository không đủ để bảo đảm routing chính xác.

### 4.1. Những trường nào do ai sở hữu?

| Catalog field | Owner chính | Contributor |
|---|---|---|
| Service ID/name/repository | Developer Platform/Catalog owner | Service team xác nhận |
| Operational owner/on-call | Service team | Platform tích hợp resolver |
| Workload profile | Service team chọn | Platform định nghĩa profile |
| Telemetry profile version | Platform phát hành | Service team nâng cấp |
| Business SLI/SLO reference | Service team | Platform cung cấp engine |
| Shared dependency map | Hai service owners | Catalog automation |
| Data classification | Data owner/service team | Security/privacy review |
| Dashboard/runbook links | Service team cho domain content | Platform cung cấp template |
| Lifecycle/retirement | Service team khai báo | Platform tự động hóa cleanup |

### 4.2. Owner resolution phải có fallback

Nếu owner không hợp lệ hoặc ca trực chưa được đăng ký, alert không được biến mất. Catalog cần fallback triage rõ ràng, finding về metadata quality và cơ chế yêu cầu sửa. Platform Team có thể chịu trách nhiệm cho resolver và delivery; service team vẫn phải giữ thông tin owner đúng.

## 5. Platform observability contract và service observability contract

Hai bên cần một hợp đồng tích hợp có version, thay vì một danh sách mong muốn không có kiểm thử.

### 5.1. Platform contract

Platform công bố:
- Supported SDKs/export protocols và version.
- Required resource attributes/service identity.
- Collector endpoint, auth và network requirements.
- Metric/log/trace schema constraints.
- Quotas, payload/attribute limits và cardinality guidance.
- Ingestion/query freshness expectations.
- Retention, access model và data classification.
- Dashboard/alert APIs, links, status và error semantics.
- Deprecation, compatibility và support windows.

### 5.2. Service contract

Service team công bố:
- Service identity và workload profile.
- Business events/outcomes và definitions.
- Service metrics, logs, spans có ý nghĩa.
- SLI/SLO, eligible population và exclusions.
- Owner/on-call, alerts và runbooks.
- Data minimization/classification.
- Expected cadence, freshness/completeness và business deadlines.
- Dependency map và impact propagation.

### 5.3. Hợp đồng tích hợp minh họa

~~~yaml
observabilityContract:
  version: 2
  service:
    catalogEntityId: svc_billing_01
    ownerTeamId: team-payments
    workloadProfile: http-service
  platformRequirements:
    telemetryProtocol: otlp
    requiredResourceAttributes:
      - service.name
      - service.namespace
      - deployment.environment.name
    maxAttributeBytes: 4096
    metricsLabelPolicy: bounded-labels-v2
    accessPolicy: service-scope-v3
    retentionProfile: production-operational-v2
  serviceResponsibilities:
    businessOutcomeMetric: billing_payment_operations_total
    sliDefinitionRef: sli://billing/payment-completion-v1
    sloDefinitionRef: slo://billing/payment-completion-v1
    runbookRef: runbook://billing/payment-failure/v2
    onCallPolicyRef: oncall://payments-primary
  validation:
    - catalogIdentityVerified
    - telemetrySchemaValid
    - ownerResolvable
    - businessSliDefined
    - runbookAccessible
~~~

Đây là pseudo-schema. Platform phải định nghĩa validator và báo lỗi cụ thể. Ví dụ, thiếu business SLI có thể ngăn promotion lên production nếu policy quy định; thiếu dashboard tùy loại service có thể là warning trong giai đoạn onboarding.

## 6. Shared signals và business signals

Không phải mọi metrics đều thuộc cùng một miền ý nghĩa.

| Signal | Ví dụ | Owner nội dung | Nền tảng hỗ trợ |
|---|---|---|---|
| **Infrastructure health** | Node CPU, memory, disk, Collector queue | Platform/infra owner theo resource | Ingest, dashboard, alerting |
| **Runtime health** | GC pause, thread pool, pod restarts | Service/runtime owner; platform cung cấp agent | SDK/exporter/schema |
| **Service behavior** | Request rate, errors, latency | Service team | RED templates, storage, query |
| **Business outcome** | Payment committed, invoice issued, order fulfilled | Domain/product team | Event pipeline, metric API, dashboard |
| **Data quality/freshness** | Ledger completeness, output age | Data/domain owner | Pipeline health capability |
| **Platform health** | Ingest success, query latency, rule evaluation lag | Observability Platform Team | Backend and SLO tooling |
| **Security/audit** | Access decisions, policy violations | Security/data owner | Protected storage, access audit |

### 6.1. Shared infrastructure signal không thay thế business outcome

Ví dụ:
- Collector export thành công không chứng minh payment được commit.
- Database connection pool còn dư không chứng minh số dư tài khoản đúng.
- HTTP 200 không chứng minh invoice đã được phát hành.
- Queue depth thấp không chứng minh producer đang gửi đủ event.
- Dashboard query trả nhanh không chứng minh dữ liệu đầy đủ.

Platform có thể cung cấp cách thu thập business metrics, nhưng **domain owner định nghĩa ý nghĩa và nguồn sự thật**.

### 6.2. Business signals không nên bị ép thành generic labels

Một payment có trạng thái nghiệp vụ riêng, một shipment có deadline và một data pipeline có completeness. Không biến mọi domain thành các label tùy ý trên một metric chung. Hãy có schema bounded, event taxonomy và owner chịu trách nhiệm versioning.

## 7. Phân biệt SLO của observability platform và SLO của service

Một lỗi thường gặp là dùng cùng một SLO để đánh giá cả telemetry platform và dịch vụ được quan sát. Hai loại SLO có mục tiêu khác nhau.

| SLO | Đối tượng | Ví dụ |
|---|---|---|
| **Platform ingestion SLO** | Khả năng nhận telemetry | 99,9% records hợp lệ được chấp nhận trong điều kiện contract |
| **Platform query SLO** | Khả năng truy vấn | 99,9% query trong giới hạn trả kết quả dưới ngưỡng |
| **Platform freshness SLO** | Độ trễ telemetry | 99% signals thuộc profile được searchable trong budget |
| **Service availability SLO** | Hành vi service với caller | 99,9% eligible requests thành công |
| **Business completion SLO** | Kết quả domain | 99% thanh toán hợp lệ được commit đúng hạn |
| **Data freshness SLO** | Tính mới của dữ liệu đầu ra | 99% batch output mới trước deadline |

Ví dụ, platform query SLO có thể đạt trong khi billing-api không phát business events. Ngược lại, payment service có thể hoạt động tốt nhưng telemetry backend bị lỗi. Dashboard phải thể hiện **service impact và confidence/data availability** riêng.

### 7.1. Platform SLO không phải cam kết nhìn thấy mọi lỗi

Observability platform có thể bảo đảm nhận và lưu các record hợp lệ trong contract, nhưng không thể bảo đảm service phát đúng event nghiệp vụ nếu code không instrument. Cần nói rõ ranh giới này trong tài liệu service onboarding.

### 7.2. Service SLO không nên bị tính lỗi vì platform mất telemetry một cách âm thầm

Nếu SLI dựa trên telemetry platform và pipeline mất dữ liệu, service SLO có thể không đủ bằng chứng. Cần định nghĩa missing-data semantics, nguồn độc lập hoặc reconciliation; không tự động coi cửa sổ không có sample là 100% good hay loại khỏi denominator mà không công bố.

## 8. Ai định nghĩa SLI/SLO và ai vận hành công cụ?

Một mô hình hiệu quả:

- Platform Team cung cấp SLO engine, recording rules framework, dashboard templates, query semantics và cách biểu diễn error budget.
- Service team xác định user journey, eligible requests, good/bad events, objective và exclusions.
- Product/domain stakeholders xác nhận mức chất lượng có ý nghĩa với người dùng.
- Service owner chịu trách nhiệm duy trì định nghĩa khi contract hoặc workflow thay đổi.
- Platform team chịu trách nhiệm engine tính toán đúng theo contract và thông báo khi pipeline không đủ dữ liệu.

Ví dụ business SLI:

~~~text
Eligible payment:
  Payment request hợp lệ, qua validation và có payment intent duy nhất.

Good outcome:
  Ledger commit thành công đúng một lần trong 30 giây,
  không tính thao tác bị từ chối do dữ liệu đầu vào không hợp lệ.

SLI:
  Good eligible payment intents / all eligible payment intents.

SLO:
  99.95% trong rolling 28-day window (giả định).
~~~

Phần này thuộc service/domain owner. Platform chỉ cung cấp công cụ để đếm, query và báo cáo. Đội tài chính/product có thể xác nhận event ledger là nguồn sự thật; không nên để Observability Platform tự quyết định rằng HTTP 202 là một payment thành công.

## 9. Instrumentation: platform cung cấp defaults, service team cung cấp semantics

Instrumentation cần chuẩn hóa đủ để platform vận hành được, nhưng không nên ép một business model chung cho mọi service.

### 9.1. Platform-provided defaults

- SDKs và auto-instrumentation được hỗ trợ.
- Resource attributes và service identity.
- HTTP/RPC/database/queue instrumentation baseline.
- Structured logging format và correlation.
- Propagation policy và exporter configuration.
- Sampling defaults, payload/attribute limits.
- Health endpoints và telemetry self-checks.
- Dashboard base profile và runbook skeleton.

### 9.2. Service-owned instrumentation

- Business transaction boundaries.
- Domain event names/outcomes.
- Correctness, idempotency và terminal job status.
- Domain-specific dependency semantics.
- SLI numerator/denominator.
- Business dashboards và actionable alerts.
- Safe logs và data classification cho domain.
- Runbook mitigation đặc thù.

### 9.3. Ví dụ event nghiệp vụ

~~~json
{
  "event.name": "billing.payment.completed",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "payment.outcome": "committed",
  "payment.channel": "card",
  "duration_ms": 842,
  "operation_ref": "op_8b42f0",
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31"
}
~~~

Event này chỉ là minh họa. Không phát payment/customer identifiers vào metric labels hoặc logs nếu không cần và không được phép. Domain owner cần định nghĩa thế nào là completed, source of truth và cách chống double-count khi retry.

## 10. Dashboard: nền tảng cung cấp khung, service team cung cấp câu chuyện

Một dashboard tốt có hai lớp:

**Platform-generated overview**:
- Service identity, owner, environment và profile.
- Traffic/error/latency panels cơ bản.
- Resource/runtime health.
- Pipeline freshness và telemetry status.
- Deployment markers, links tới logs/traces/runbook.
- Data quality/access status.

**Service-owned domain view**:
- Business outcomes và funnel.
- Transaction correctness, completion và freshness.
- Domain-specific dependencies.
- Các workflow quan trọng và trạng thái cuối.
- Những phân rã cần cho product/operations.

| Panel | Owner | Câu hỏi trả lời |
|---|---|---|
| Collector export lag | Platform | Telemetry có tới backend đúng hạn? |
| Query latency | Platform | Dashboard có thể được truy vấn? |
| CPU/memory/pod health | Runtime/infra owner | Workload có dấu hiệu saturation? |
| HTTP RED | Service team, template do platform cung cấp | API có đáp ứng caller? |
| Payment completion | Product/domain team | Thanh toán có được ghi nhận đúng? |
| Invoice freshness | Data/service owner | Dữ liệu mới nhất có đúng deadline? |
| Dependency latency | Dependency owner + caller | Thành phần phụ thuộc có chậm? |
| SLO/error budget | Service owner | User-facing objective có đạt? |

### 10.1. Tránh dashboard trung tâm quá tải

Platform Team nên cung cấp dashboard base và extension slots. Không cần đưa mọi domain metric vào một dashboard toàn công ty. Service team sở hữu dashboard nghiệp vụ, còn catalog tạo navigation và context nhất quán.

### 10.2. Dashboard có contract

Mỗi panel cần có owner, unit, query scope, freshness semantics, labels, no-data behavior và mục đích. Nếu một metric đổi tên hoặc SLI version thay đổi, dashboard cần migration rõ ràng; không để chart trống rồi hiển thị xanh.

## 11. Alerting: phân biệt platform alerts và service/business alerts

| Alert family | Ví dụ | Primary owner | Routing |
|---|---|---|---|
| Telemetry ingestion | Collector queue, exporter failure | Observability Platform | Platform on-call |
| Backend availability | Storage/query outage | Observability Platform | Platform on-call |
| Alert engine | Rule evaluation lag | Observability Platform | Platform on-call |
| Service SLO burn | API errors/latency | Service team | Service on-call |
| Business outcome | Payment completion drop | Product/service team | Domain on-call |
| Data freshness | Invoice output quá hạn | Data/service owner | Data pipeline on-call |
| Shared dependency | Database/broker degradation | Dependency owner | Dependency on-call + affected services |
| Data contract violation | Missing/invalid event schema | Producer/service owner | Service team, platform hỗ trợ pipeline |

### 11.1. Alert engine có thể gửi alert nhưng không sở hữu mọi alert

Platform Team sở hữu alert evaluation/routing infrastructure, delivery và dedup. Họ không tự động là người chịu trách nhiệm khắc phục mỗi alert được engine gửi. **Owner của rule và owner của hệ thống thực thi rule là hai vai trò khác nhau.**

### 11.2. Service team phải có alert có hành động

Service team không nên đẩy một alert “business transaction failed” sang Platform Team chỉ vì dashboard được platform host. Rule phải gắn owner domain, runbook, severity, SLI và evidence.

### 11.3. Shared dependency alerts cần impact context

Database owner có thể nhận alert storage saturation; các caller có thể nhận alert user-facing SLO. Incident coordinator cần liên kết các triệu chứng mà không xóa trách nhiệm từng service trong việc giảm impact người dùng.

## 12. Runbook: platform runbook và service runbook

Hai loại runbook bổ sung nhau.

| Loại | Nội dung | Owner |
|---|---|---|
| Platform runbook | Collector down, ingestion lag, storage full, query unavailable, alert engine failure | Observability Platform |
| Service runbook | Payment failure, API latency, business event mismatch, queue backlog | Service/product team |
| Dependency runbook | DB failover, broker lag, identity outage | Dependency owner |
| Cross-team incident guide | Escalation, coordinator, communication, evidence handoff | Incident management / participating teams |

Một service runbook có thể có bước “kiểm tra Collector health” và link tới platform runbook. Nhưng service team vẫn phải mô tả user impact, safe mitigation và recovery criteria.

### 12.1. Handoff phải có bằng chứng

Khi nghi ngờ lỗi platform, service team nên gửi:
- Service ID/environment và time window.
- Signal type và expected cadence.
- Last event/observed/ingest timestamps.
- Trace/log correlation refs được phép chia sẻ.
- User-facing impact và synthetic result.
- Deployment/collector version.
- Query error hoặc pipeline finding.

Platform Team phản hồi bằng trạng thái ingest/query/collector và phạm vi ảnh hưởng. Không bắt service team gửi raw customer payload vào ticket chung.

## 13. Incident response: người sở hữu tác động và người sở hữu dependency

Một incident có thể có nhiều nhóm cùng tham gia, nhưng phải có một người điều phối và quyết định rõ.

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant Svc as Service On-call
    participant Plat as Observability Platform
    participant Dep as Dependency Owner
    participant IC as Incident Coordinator

    User->>Svc: Báo lỗi thanh toán
    Svc->>Svc: Xác minh business SLI và impact
    Svc->>Plat: Báo telemetry freshness/query evidence
    Plat-->>Svc: Xác nhận ingest và query path khỏe
    Svc->>Dep: Escalate database latency evidence
    Dep-->>Svc: Điều tra dependency
    Svc->>IC: Mở incident phối hợp nếu nhiều nhóm
    IC->>Svc: Điều phối mitigation và communication
    IC->>Plat: Theo dõi telemetry integrity
    IC->>Dep: Theo dõi dependency recovery
    Svc-->>User: Xác minh business outcome phục hồi
~~~

### 13.1. Nguyên tắc điều phối

- **Service owner** chịu trách nhiệm xác nhận user impact và bảo vệ caller.
- **Platform owner** chịu trách nhiệm khắc phục lỗi telemetry platform và thông báo blind spots.
- **Dependency owner** chịu trách nhiệm reliability của shared dependency.
- **Incident coordinator** quản lý severity, communication, timeline và action ownership.
- Mỗi nhóm xác nhận rõ “đã xử lý phần mình” bằng evidence; không đóng toàn bộ incident chỉ vì một subsystem xanh.

### 13.2. Hai sự cố xảy ra cùng lúc

Nếu billing-api lỗi và telemetry backend cũng lỗi, có thể cần nhiều nguồn bằng chứng: synthetic checks, client-side reports, dependency metrics hoặc business reconciliation. Platform Team không thể tự khẳng định service healthy vì backend của họ unavailable. Service team cần dùng fallback evidence đã thiết kế và ghi rõ confidence.

## 14. RACI cho các hoạt động quan sát

RACI giúp phân biệt Responsible (thực hiện), Accountable (chịu trách nhiệm cuối), Consulted (được tham vấn), Informed (được thông báo). Mỗi hoạt động chỉ nên có một Accountable rõ ràng theo mô hình quản trị đã chọn.

| Hoạt động | Observability Platform | Developer Platform | Service team | Domain/data owner | Security |
|---|---|---|---|---|---|
| Collector/backend operations | A/R | C | I | I | C |
| SDK/telemetry schema defaults | A/R | R/C | C | I | C |
| Service catalog lifecycle | C | A/R | R | I | I |
| Service identity mapping | R | A | R | I | C |
| Business event semantics | I | I | R | A | C |
| Service SLI/SLO | C | I | A/R | C/A theo domain | I |
| Platform SLO | A/R | C | I | I | C |
| Service dashboard/runbook | C | I | A/R | C | I |
| Platform dashboard/runbook | A/R | C | I | I | C |
| Alert routing engine | A/R | R/C | C | I | I |
| Alert rule nghiệp vụ | C | I | A/R | C | I |
| Access/retention guardrails | R | C | R | C | A/C |
| Cost allocation model | R | A/C | C | I | I |
| Service cost remediation | C | I | A/R | I | I |
| Shared dependency incident | C | I | R | I | I |
| Platform incident | A/R | C | I | I | C |
| Service incident | C | I | A/R | C | I |
| Telemetry data leak | R | C | R | C | A |

Bảng là mô hình khởi đầu. Trong thực tế, Accountable cho data governance, service catalog và chargeback có thể thuộc các bộ phận khác. **Đừng dùng RACI để né trách nhiệm incident thực tế**; phải có escalation và owner theo từng hệ thống.

## 15. Self-service API: nền tảng cung cấp capability, service team đăng ký intent

IDP có thể cung cấp APIs để đăng ký observability profile, dashboard và alert configuration. API phải kiểm tra quyền và policy; không cho consumer tùy ý tạo query không giới hạn hoặc route alert tới nhóm bất kỳ.

### 15.1. Đăng ký telemetry contract

~~~http
POST /v1/services/svc_billing_01/observability-contracts
Authorization: Bearer <service-owner-token>
Content-Type: application/json

{
  "environment": "production",
  "workloadProfile": "http-service-v2",
  "businessSignals": [
    {
      "metric": "billing_payment_operations_total",
      "purpose": "payment-completion-sli",
      "ownerTeamId": "team-payments"
    }
  ],
  "sloRef": "slo://svc_billing_01/production/payment-completion-v1",
  "runbookRef": "runbook://billing-api/production"
}
~~~

Server cần xác minh:
- Actor có quyền quản lý observability contract của service không?
- Service/environment có tồn tại và active không?
- Metric schema có tuân thủ label/data policy?
- SLO reference có định nghĩa và owner không?
- Runbook có truy cập được và có nội dung tối thiểu?
- Quota, retention và sampling có hợp lệ?
- Thay đổi có cần review/approval không?

### 15.2. API status cho consumer

~~~http
GET /v1/services/svc_billing_01/observability/status?environment=production
Authorization: Bearer <access-token>
~~~

~~~json
{
  "serviceId": "svc_billing_01",
  "environment": "production",
  "platformTelemetry": {
    "ingestion": "FRESH",
    "query": "AVAILABLE",
    "lastSuccessfulExport": "2026-12-01T09:15:00Z"
  },
  "serviceObservability": {
    "instrumentationContract": "VALID",
    "businessSli": "DEFINED",
    "slo": "ACTIVE",
    "runbook": "AVAILABLE"
  },
  "ownership": {
    "teamId": "team-payments",
    "onCall": "RESOLVABLE"
  }
}
~~~

Response tách platform telemetry status và service observability readiness. Nó không tuyên bố payment business outcome đang tốt; đó là SLI riêng có dashboard/query của domain.

## 16. Golden paths: đưa trách nhiệm vào trải nghiệm onboarding

Một golden path nên giúp developer hoàn thành phần việc của mình và hiểu rõ phần nền tảng đã cung cấp.

### 16.1. Quy trình onboarding

~~~mermaid
flowchart TD
    A["Developer chọn service template"] --> B["Catalog tạo service ID và owner"]
    B --> C["Platform gắn SDK, Collector config và base dashboard"]
    C --> D["Service team thêm domain events và SLI"]
    D --> E["Contract validation: schema, access, retention, labels"]
    E --> F{"Operational readiness đạt?"}
    F -->|No| G["Portal chỉ rõ thiếu sót và owner"]
    G --> D
    F -->|Yes| H["Deploy qua pipeline"]
    H --> I["Synthetic + telemetry freshness checks"]
    I --> J["Service dashboard và on-call route active"]
    J --> K["Developer tự vận hành và feedback"]
~~~

### 16.2. Không bắt buộc mọi service có cùng business SLI

Một HTTP API, scheduled batch và preview environment có nhu cầu khác nhau. Golden path cung cấp profile theo workload, còn domain team xác định outcome. Một preview không cần production payment SLO; một batch data product cần completeness/deadline SLI thay request availability.

### 16.3. Operational readiness checklist theo profile

- HTTP API: request RED, business outcome, SLO, synthetic probe, dependency map.
- Worker: terminal job result, queue age, retry/dead-letter, completion deadline.
- Batch: schedule, run start/complete, data freshness, completeness.
- Preview: provision time, smoke tests, TTL, cleanup and owner.
- Shared platform service: platform SLO, capacity, multi-tenant isolation, escalation.

## 17. Data governance: Platform guardrails, domain ownership

Observability Platform có thể thực thi redaction, retention, RBAC/ABAC, cardinality và export controls. Nhưng service/domain owner cần quyết định **dữ liệu nào có ý nghĩa và có được phép phát hay không**, theo chính sách tổ chức.

| Quyết định | Platform | Service/domain owner |
|---|---|---|
| Structured logging schema | Cung cấp chuẩn và validator | Chọn fields an toàn cần dùng |
| Secret/PII minimization | SDK/Collector guardrails, detection | Ngăn dữ liệu nhạy cảm tại nguồn |
| Data classification | Enforce labels/policy engine | Khai báo domain sensitivity |
| Retention engine | Vận hành TTL/archive/deletion capability | Xác nhận mục đích và yêu cầu dữ liệu |
| Access control | IAM integration, PEP/PDP, audit | Xác định role cần cho service/domain |
| Metrics cardinality | Limit/monitor/budget | Chọn dimensions bounded |
| Cross-service traces | Viewer capability và tenant isolation | Thỏa thuận diagnostic contract với dependency |
| Business event correctness | Hạ tầng ingest/reconciliation tools | Sở hữu semantics và source of truth |

Không để platform team tự quyết định PII trong payment payload; cũng không cho service team bypass retention/access controls vì muốn debug nhanh. Ngoại lệ phải có owner, lý do, phạm vi, thời hạn và audit.

## 18. Chi phí và showback: shared platform cost khác service telemetry cost

Chi phí observability có thể chia thành:
- **Shared platform baseline:** control plane, HA backend, Collector fleet, alert engine, common dashboards, platform on-call.
- **Service-attributed consumption:** ingest bytes, active series, spans, query compute, retention tier, export.
- **Domain-specific additions:** custom dashboards, extended retention, high-volume event telemetry, special profiles.
- **Unattributed/inefficient consumption:** thiếu service identity, duplicate exporters, high-cardinality labels.

### 18.1. Phân vai quản lý chi phí

| Hoạt động | Platform | Service team |
|---|---|---|
| Đo và công bố unit cost | A/R | I |
| Cấp default budget/profile | A/R | C |
| Gắn tiêu thụ với service ID | R | A/R cho metadata đúng |
| Phát hiện cardinality/volume anomaly | A/R cho detection | R cho instrumentation remediation |
| Giải thích nhu cầu domain đặc biệt | C | A/R |
| Phân bổ shared cost | R/C | I/C |
| Tối ưu noisy logs/custom labels | Hỗ trợ | A/R |
| Điều chỉnh platform inefficiency | A/R | I |

### 18.2. Không chargeback một cách mù quáng

Nếu template mặc định tạo quá nhiều spans, không công bằng khi tính toàn bộ chi phí cho service team. Nếu service phát customer ID làm metric label, service team cần sửa instrumentation. Nếu incident làm volume tăng trong thời gian xử lý, cost report nên gắn ngữ cảnh. Showback minh bạch thường là bước tốt trước chargeback.

## 19. Quản lý thay đổi và tương thích

Observability contracts thay đổi cùng code, SDK, backend, business process và policy. Cần quy trình versioning rõ.

### 19.1. Ai thay đổi cái gì?

- Platform version hóa SDK, Collector config, telemetry schema, dashboard base và query API.
- Service team version hóa business event taxonomy, SLI/SLO, alert rules và runbooks.
- Cả hai review breaking changes ảnh hưởng field names, labels, retention hoặc access.
- Domain/data owner tham gia khi business semantics hoặc data classification thay đổi.
- Security/privacy review khi có data class, recipient hoặc processing purpose mới.

### 19.2. Compatibility và deprecation

1. Công bố version, changelog và affected profiles.
2. Kiểm tra consumers/service catalog đang dùng version nào.
3. Có migration guide và thời gian chuyển tiếp.
4. Chạy contract tests ở staging.
5. Rollout progressive và theo dõi failures.
6. Hỗ trợ rollback trong cửa sổ được định nghĩa.
7. Ngừng version cũ sau khi owner đã xác nhận hoặc xử lý exception.

Không thay metric name/label rồi để dashboards trống. Không thay SLI definition mà không version hóa lịch sử; reliability report phải biết định nghĩa nào được áp dụng ở thời điểm đó.

## 20. Exception management: đường lệch chuẩn phải có thời hạn

Không phải service nào cũng fit profile mặc định. Có thể cần custom sampling, retention, data source hoặc dashboard. Exception hợp lệ cần:
- Service/catalog ID và owner.
- Vấn đề profile mặc định không giải quyết được.
- Lý do nghiệp vụ/kỹ thuật và evidence.
- Data class, security/privacy impact.
- Cost estimate và budget owner.
- Thời hạn, review date và rollback/exit plan.
- Người phê duyệt theo policy.
- Test chứng minh exception không phá isolation/availability.

Exception không được trở thành một đường vòng vĩnh viễn để bỏ guardrails. Platform Team nên xem những exception lặp lại là tín hiệu cần cải tiến golden path.

## 21. Maturity model cho mô hình trách nhiệm

| Mức | Đặc điểm | Rủi ro còn lại |
|---|---|---|
| **1. Ad hoc** | Mỗi nhóm tự cài dashboard/agent, không rõ owner | Chi phí và độ tin cậy không nhất quán |
| **2. Shared tooling** | Có backend chung, nhưng alert/runbook/domain SLI rời rạc | Platform trở thành bottleneck |
| **3. Contract-based** | Catalog, profiles, identity, access, service SLI và runbook có contract | Cần cải thiện ownership và feedback |
| **4. Self-service** | Golden paths tự đăng ký telemetry, validate, dashboard và routing | Cần quản trị exception/cost |
| **5. Product operating model** | Đo developer experience, reliability, cost, data quality; cải tiến liên tục | Duy trì consistency khi quy mô tăng |

Không nên đánh giá maturity chỉ bằng số dashboard hoặc số metrics. Một nền tảng có hàng nghìn panels nhưng không ai biết owner hoặc no-data semantics vẫn ở mức trưởng thành thấp.

## 22. Đo hiệu quả của hai miền trách nhiệm

### 22.1. Platform metrics

- Platform ingestion/query availability và latency.
- Freshness/lag/drop/rejected telemetry.
- Collector/backend capacity và cost per unit.
- % services onboarded qua supported profiles.
- % contracts pass validation.
- % alerts có owner/runbook link resolvable.
- Time-to-onboard service.
- Platform incident frequency/recovery time.
- SDK/profile adoption và deprecation progress.
- Support ticket rate và self-service completion.

### 22.2. Service/domain metrics

- User-facing SLI/SLO và error budget.
- Business completion/correctness/freshness.
- Time-to-detect và time-to-mitigate service incidents.
- Dependency failure impact.
- % alerts actionable và runbook usefulness.
- Instrumentation coverage theo critical paths.
- Data quality và event reconciliation.
- Incident recurrence và post-incident actions.
- Developer/product user journey completion.

### 22.3. Joint metrics

| Chỉ số chung | Điều cần đánh giá |
|---|---|
| % production services có catalog owner và on-call hợp lệ | Ownership có đầy đủ? |
| % services có platform telemetry + business SLI | Có đủ hai góc nhìn? |
| Time from alert to first useful evidence | Tooling và domain context có kết nối? |
| % incidents có đúng service/dependency routing | Catalog/alert contract có hiệu quả? |
| % telemetry missing được phát hiện đúng | Có phân biệt platform failure với service failure? |
| % runbooks được kiểm thử định kỳ | Hướng dẫn có dùng được? |
| Developer time-to-diagnosis | IDP giảm toil? |
| Cost per onboarded service / per useful signal | Năng lực dùng chung có bền vững? |
| % exceptions hết hạn hoặc được hợp thức hóa | Guardrails có được quản trị? |

Các chỉ số cần được dùng để cải thiện hệ thống, không biến thành bảng xếp hạng cá nhân hoặc nhóm thiếu ngữ cảnh.

## 23. Anti-patterns khi phân định ownership

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Platform Team chịu trách nhiệm mọi alert | Bottleneck, mất domain ownership | Alert owner theo catalog/service |
| Service team tự vận hành toàn bộ telemetry backend | Duplicate tooling, security/cost risk | Shared platform capabilities |
| Platform định nghĩa business success thay product | SLI sai ngữ nghĩa | Domain owner định nghĩa outcome |
| Service team chỉ phát HTTP metrics | Không đo correctness/workflow | Business event and outcome SLI |
| Dashboard template được coi là monitoring hoàn chỉnh | Thiếu domain context | Base dashboard + service extension |
| Owner metadata không có lifecycle | Alert route sai hoặc bị mất | Catalog validation and fallback |
| Alert engine owner bị nhầm là incident owner | Handoff thất bại | Tách rule owner, platform operator, service on-call |
| Một SLO chung cho platform và service | Che lỗi ở một miền | Separate platform/service SLOs |
| Shared dependency outage đẩy hết cho một team | Không ai giảm impact caller | Dependency owner + affected service owners |
| Service team bypass data policy để debug | Rò rỉ dữ liệu | JIT access and policy exception |
| Platform áp profile không có feedback | Golden path không fit domain | Product discovery và exception feedback |
| Cost được chargeback thiếu attribution | Tranh chấp, hành vi tối ưu sai | Showback, shared cost drivers, dispute path |
| Metric/schema breaking change không version | Dashboard/alert âm thầm hỏng | Contract tests and deprecation |
| Missing telemetry bị hiểu là service healthy | False confidence | Freshness/coverage state and independent evidence |
| RACI có nhưng không có on-call | Không ai phản ứng ngoài giờ | Operational readiness gate |
| Exception không hết hạn | Guardrail bị vô hiệu hóa | Owner, TTL, review, exit plan |

## 24. Kịch bản thực hành: lỗi thanh toán và telemetry platform cùng lúc

Một tổ chức vận hành ba thành phần:
- **billing-api** do team-payments sở hữu, phục vụ payment intents.
- **invoice-worker** do team-payments sở hữu, xử lý event bất đồng bộ.
- **observability platform** do team-platform-observability vận hành, cung cấp Collector, storage, query và alerting.

Lúc 09:00, khách hàng báo thanh toán bị treo. Dashboard business completion cho thấy giảm mạnh, nhưng logs và traces của production bắt đầu stale do Collector queue tăng. Database dependency có latency cao. Service owner và Platform Team cần phối hợp.

### 24.1. Phân định theo sự kiện

| Sự kiện | Owner chính | Việc phải làm |
|---|---|---|
| Payment completion giảm | Team-payments | Xác nhận impact từ business source, mở incident |
| Logs/traces stale | Observability Platform | Xác định ingest/queue/export lag và phạm vi |
| DB latency tăng | Database/dependency owner | Điều tra storage/query/connection pressure |
| Alert routing sai owner | Catalog/Developer Platform | Sửa mapping và fallback, giữ incident hiện tại |
| Dashboard query timeout | Observability Platform | Khôi phục query path, thông báo blind spot |
| Business event bị duplicate | Team-payments/domain owner | Reconcile ledger và sửa event semantics |
| Cross-team mitigation | Incident coordinator | Chọn thứ tự, blast radius và communication |

### 24.2. Trình tự xử lý

1. Service on-call xác nhận payment impact bằng business source/synthetic hoặc reconciliation độc lập.
2. Incident coordinator được chỉ định nếu nhiều nhóm hoặc nhiều dependency tham gia.
3. Observability Platform xác định Collector queue, exporter, ingest/index và query status.
4. Team-payments dùng bằng chứng còn đáng tin, tránh kết luận từ dashboard stale.
5. Database owner xác minh dependency health và cung cấp safe diagnostics.
6. Các nhóm thống nhất mitigation, quyền và owner cho từng action.
7. Sau khôi phục, service owner xác minh business completion; Platform xác minh telemetry freshness.
8. Post-incident review tách action theo owner: instrumentation, backend capacity, DB tuning, catalog routing hoặc runbook.

### 24.3. Tiêu chí kết thúc

Incident không được đóng chỉ vì Collector queue đã giảm hoặc database CPU đã bình thường. Cần xác minh:
- Payment business outcome trở lại mục tiêu và dữ liệu được reconcile.
- User-facing SLI/synthetic đạt trong cửa sổ xác minh.
- Logs/traces/metrics trở lại FRESH, không còn missing partitions.
- Dashboard/query có thể truy vấn và no-data semantics đúng.
- Các hành động follow-up có owner, deadline và evidence.

## 25. Checklist thiết lập mô hình trách nhiệm cho IDP

Trước khi mở observability self-service cho production, hãy xác nhận:

1. **Product boundary:** Platform Team cung cấp capability nào và service team sở hữu kết quả nào?
2. **Service catalog:** service ID, owner, on-call, lifecycle, environment và dependencies có đáng tin?
3. **Platform SLO:** ingestion, query, freshness và alert engine có mục tiêu vận hành?
4. **Service SLO:** business outcomes, denominator, correctness, freshness và deadlines đã được định nghĩa?
5. **Telemetry contract:** schema, SDK, attributes, sampling, limits và versioning có rõ?
6. **Business instrumentation:** critical user journeys và terminal outcomes có được đo?
7. **Dashboard:** base platform panels và domain-owned views có tách vai trò?
8. **Alerting:** platform alerts và service/business alerts có owner/routing/runbook riêng?
9. **Incident handoff:** có evidence contract, coordinator và fallback khi nhiều dependency?
10. **Access/data governance:** platform guardrails và domain data ownership có phối hợp?
11. **Cost:** shared baseline, service consumption, exceptions và showback có minh bạch?
12. **Golden path:** onboarding tự đăng ký telemetry và kiểm tra operational readiness?
13. **Lifecycle:** SDK/profile/schema deprecation, owner transfer và service retirement có quy trình?
14. **Exceptions:** có reason, approval, budget, expiry và exit plan?
15. **Developer experience:** người mới có thể tự biết cần làm gì, dashboard nào thuộc mình và khi nào cần Platform Team?
16. **Continuous improvement:** joint metrics, support feedback và post-incident actions có được review?

### Bài tập thực hành: thiết kế RACI và observability contract cho một service mới

IDP sắp đưa golden path cho **order-api**, **order-worker** và **nightly-reconciliation**. Platform Team đã có Collector, dashboard base, query API và alert engine. Product team sở hữu quy trình đặt hàng; Data Team sở hữu reconciliation output; một Database Platform Team cung cấp PostgreSQL dùng chung.

Hãy thiết kế:

**A — Boundary:** liệt kê capability Platform sở hữu, business outcomes Product/Data sở hữu và những contract phải thống nhất.

**B — Catalog:** khai service ID, operational owner, on-call, workload profiles, dependency map, SLO refs và runbook refs.

**C — Telemetry contract:** quy định SDK/schema/resource attributes, data classification, freshness cadence, labels, sampling, access và retention.

**D — SLI/SLO:** định nghĩa API success, order committed, worker terminal completion và reconciliation freshness; ghi numerator/denominator, deadline và source of truth.

**E — Dashboard/alerts:** tạo base platform dashboard, service dashboard và data product dashboard; route platform ingestion alerts, business impact alerts và DB dependency alerts tới đúng owner.

**F — RACI:** phân vai Platform, Developer Platform, Product, Data, Database Platform, Security và Incident Coordinator cho ít nhất mười hoạt động.

**G — Incident drill:** mô phỏng order API trả 202 nhưng worker không commit, đồng thời Collector ingest lag tăng. Nêu evidence, owner, mitigation và điều kiện đóng incident.

**H — DX/cost:** chọn chỉ số onboarding, time-to-first-useful-dashboard, time-to-diagnosis, telemetry cost và exception rate; đề xuất cách showback công bằng.

Đầu ra cần có sơ đồ ownership, RACI matrix, catalog record, telemetry contract, SLI/SLO definitions, routing matrix, runbook handoff và ít nhất mười kiểm thử contract/E2E. Đánh giá thành công khi developer biết rõ **Platform Team đảm bảo đường quan sát hoạt động; chính service/domain team đảm bảo dữ liệu và kết quả nghiệp vụ được theo dõi đúng**.

**Phân định nền tảng quan sát dùng chung với trách nhiệm theo dõi nghiệp vụ là điều kiện để IDP mở rộng mà không biến Platform Team thành nơi xử lý mọi vấn đề.** Platform Team vận hành một sản phẩm observability đáng tin, có contract, guardrails và trải nghiệm self-service; product/service teams sở hữu business semantics, SLI/SLO, alert và runbook của dịch vụ. Service catalog, telemetry contracts và incident handoff nối hai miền thành một hệ thống vận hành chung, nơi mỗi nhóm biết mình chịu trách nhiệm phần nào và có đủ bằng chứng để phối hợp.

