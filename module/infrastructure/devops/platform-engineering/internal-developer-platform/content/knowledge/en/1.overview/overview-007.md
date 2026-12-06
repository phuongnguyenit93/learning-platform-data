# Boundaries Between the Shared Platform and Application Business Logic

When building an **Internal Developer Platform (IDP)**, a difficult yet critical architectural decision is determining **what should become a shared platform capability** and **what must remain under the control of application development teams**. If the boundary is drawn too narrowly, every team ends up configuring its own infrastructure, pipelines, observability, and policies, causing duplication. If it is drawn too broadly, the platform can turn into a central repository for multiple products' business logic, forcing every change to wait on the platform team.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is an **internal product** enabling developers to self-create services, provision resources, and deploy along standard paths. Components such as **service catalogs, software templates, self-service APIs, golden paths, guardrails, and operational observability** work best when delivering **shared technical capabilities** without taking over decisions about an application's **business rules, data, and customer experience**.

Core principle:

> **The platform standardizes how repeatable technical capabilities are delivered and operated; application teams own the decisions that differentiate their products.**

This boundary does not have to align strictly with repository, cluster, or team boundaries. Some platform capabilities run as standalone services, libraries, APIs, pipelines, or policies; some application decisions use shared infrastructure yet must still be determined by business owners.

## 1. Why establish clear boundaries?

Suppose an organization has ten backend teams. Each team writes its own Kubernetes manifests, CI/CD pipelines, dashboards, secret handling, backups, and logging conventions. These differences rarely create competitive advantage, yet they consume effort and introduce configuration risk. Platform Engineering can standardize them through an IDP.

Conversely, if the platform team starts deciding fee calculations, order approval rules, or refund logic across services, they have pulled **domain logic** from multiple applications into a shared system. This increases cross-team coupling and makes the platform hard to change safely.

| When the boundary is too narrow | When the boundary is too broad |
| --- | --- |
| Multiple teams rebuild pipelines, templates, and provisioning scripts. | Platform must understand business details of every product. |
| Security and observability become inconsistent. | Every domain change queues behind the platform team. |
| Developers must learn too many infrastructure tools. | Platform APIs turn into per-application exception lists. |
| Every service has different operational and recovery procedures. | A shared change can impact unrelated business domains. |
| Hard to measure and improve developer experience. | Application teams lose ownership of business outcomes and experimentation speed. |

**The goal is not concentrating everything in one team**, but placing **each type of decision where sufficient context and accountability for its consequences reside**.

## 2. Two questions to identify ownership

When a new feature or requirement arises, ask:

1. **Which parts repeat across multiple services without needing to know business rules?** Those are strong candidates for platform capabilities: repository creation, workload identity, secrets management, pipeline scaffolding, plan-based database provisioning, deployment, or telemetry delivery.
2. **Which parts can only be decided rightly by understanding the product, customers, data, or domain rules?** Those belong to the application: order processing, tax calculation, pricing tiers, refund approvals, choosing what data to store, and transaction state semantics.

A useful rule of thumb is **separating mechanism from policy or business decision**. Note, however, that "policy" has two meanings:

- **Platform/security policy:** technical or governance rules such as least privilege, encryption, quotas, data residency, and production change controls. The platform can **enforce** these according to policies approved by authoritative stakeholders.
- **Business policy:** discount rules, customer priority tiers, product transaction limits, and business approval rules. Application/domain teams generally **own** these decisions.

The platform team can supply **policy enforcement mechanisms**, yet that does not automatically make them owners of the **business meaning** of every rule.

## 3. High-level responsibility map

~~~mermaid
flowchart TB
    subgraph APP["Application teams: domain decisions"]
      DOMAIN["Business rules and domain models"]
      APPAPI["Application APIs and business data"]
      APPCODE["Code, tests, functional configs"]
      APPREL["Service ownership and production behavior"]
    end
    subgraph CONTRACT["Self-service boundary"]
      REQ["Templates / Git / Portal / CLI"]
      PLATFORMAPI["Platform API: capability contracts"]
      POL["IAM, quotas, policies, audit"]
    end
    subgraph PLATFORM["Shared platform: technical mechanisms"]
      WF["Provisioning and deployment workflows"]
      RUNTIME["Runtime / CI-CD / IaC"]
      OBS["Logging, metrics, tracing primitives"]
      CAT["Service catalog, docs, metadata"]
    end
    APPCODE --> REQ
    APPAPI --> PLATFORMAPI
    REQ --> PLATFORMAPI
    PLATFORMAPI <--> POL
    PLATFORMAPI --> WF
    WF --> RUNTIME
    WF --> OBS
    WF --> CAT
    DOMAIN --> APPCODE
    APPREL -->|"decides versions, configs, and rollbacks"| PLATFORMAPI
    OBS -. "operational signals" .-> APPREL
    CAT -. "owners and resources" .-> APPREL
~~~

This diagram is a **conceptual model**, not a mandatory deployment architecture. One organization uses PaaS, another uses Kubernetes; some platforms run centralized CI/CD, while in others application teams run pipelines atop platform-standardized infrastructure. **Creation, provisioning, deployment, and observability** mechanisms still require clear contracts and ownership boundaries.

## 4. Comparison across architectural layers

| Layer | Platform typically provides | Application team typically decides and owns |
| --- | --- | --- |
| **Service initialization** | Templates, baseline structure, sample CI, metadata, repo standards. | Suitable app type, domain model, source code, and features. |
| **Build & CI** | Pipeline building blocks, runners, artifact management, scans, shared standards. | Business test suites, code quality, dependencies, fixing build errors. |
| **Deploy** | API/CI-CD/GitOps, supported rollout strategies, status, rollback mechanics. | Release timing, change fitness, feature flags, accepting business risk. |
| **Compute/runtime** | Cluster/PaaS, network baseline, workload identity, autoscaling capability. | Recommended sizing, load behavior, business timeouts, serving limits, app error handling. |
| **Data services** | Database/bucket/queue provisioning, backup primitives, secrets, quotas, permissions. | Schemas, data quality, migrations, business retention, permitted data processing. |
| **Security** | IAM, policy as code, audit, secret storage, encryption, baseline checks. | End-user authorization, business validation, actual service data classification. |
| **Observability** | Telemetry pipelines, dashboard templates, alerting frameworks. | SLI semantics, business alerts, critical trace spans, domain-specific runbooks. |
| **Catalog** | Mechanisms managing service IDs, owners, repo/deployment/resource links. | Service description, accurate owner, actual dependencies, operational info. |
| **Reliability** | Health check templates, rollout safety, runtime SLOs, recovery mechanisms. | User-facing app SLOs, incident priority, business risk, proper fixes. |
| **Support** | Supporting shared capabilities, workflow status, escalation paths. | Investigating code, data, APIs, and domain-layer failures. |

The word "typically" is important: actual ownership must be agreed upon by service type, operating model, and organization. If an infrastructure team runs databases as a fully managed service, patching and backups may sit with them; if an application team self-manages a specialized database, accountability differs.

## 5. Shared mechanisms vs. business rules: decomposition examples

A commonly confused case is **message queues**. The platform can provide queues, topics, quotas, retry mechanics, and dead-letter queues. Yet the **meaning of an event** such as `OrderPaid` or `RefundApproved`, how it is interpreted, and how duplicate transactions are handled belong to the domain.

| Need | Platform capability | Application/domain responsibility |
| --- | --- | --- |
| Publishing events | Provision topic, producer IAM, telemetry, retention plan. | Event payload, emission timing, domain schema versioning, failure business handling. |
| Consuming events | Consumer credentials, queue/stream runtime, retry/DLQ primitives. | Semantic event handling, business idempotency, ordering, compensating transactions. |
| Data storage | PostgreSQL instance, backups, encryption, networking, secret reference. | Tables, keys, migrations, business invariants, queries. |
| HTTP API | Gateway/TLS/routing, rate-limiting capability, default logging. | Endpoint semantics, business validation, record-level authorization. |
| Caching | Managed cache, quotas, resource observability. | What data to cache, cache keys, business-valid TTLs, invalidation. |
| Scheduled jobs | Scheduler/workload template, credentials, observability. | Data selection rules, business schedules, holiday handling, result correctness. |

### Payment processing example

A payments team needs to calculate the **final total** of an order.

**Platform candidates:** build tools, runtimes, databases, encryption keys, secrets manager, API gateway, and event delivery infrastructure.

**Do not put in the shared platform:** customer pricing tiers, coupon rules, refund limit checks, revenue recognition conditions, or transaction business states.

If multiple products genuinely share a payments domain, the organization can build a **shared payments service**. However, that service is a **domain service** with its own owner and business contract—not automatically an IDP feature merely because several teams call it.

## 6. A shared domain service is not synonymous with a platform capability

The source of confusion: both are "shared," yet their purposes differ.

| Criterion | Platform capability | Shared domain service |
| --- | --- | --- |
| Consumers | Developers, pipelines, ops teams, or workloads. | Applications requiring a business capability. |
| Outcome | Creating/operating software, resources, and technical workflows. | Executing business behavior like tax calculation or inventory checks. |
| Contract language | Service, environment, plan, deployment, resource, policy. | Order, payment, invoice, customer, inventory. |
| Change decision-makers | Platform product owner with infra/security/SRE and internal users. | Domain/product owners and relevant business teams. |
| Metrics | Time to first deployment, provisioning success, DX, platform reliability. | Business correctness, conversion, order throughput, business API SLOs. |

Examples:

- **Provisioning PostgreSQL with backups:** platform capability.
- **Providing tax calculation for multiple apps:** shared domain service.
- **Developer login to cloud:** typically a platform/IT identity capability.
- **Customer login to a retail app:** typically a product capability or a clearly owned shared identity domain service.

One team might operate both types of services, yet it must avoid blending backlogs, contracts, and ownership to the point where nobody knows who owns business semantics.

## 7. Designing boundaries through contracts

Durable boundaries do not live only on org charts; they live in **APIs and input/output contracts**. Application teams declare **declarative technical intent**; the platform validates and fulfills it under published policies.

### A sensible self-service contract

~~~yaml
# Illustrative example; not a universal standard of any IDP product.
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: order-processing-api
spec:
  owner: team-orders
  workloadType: http-service
  environment: staging
  template:
    name: http-api
    version: "4"
  resources:
    database:
      engine: postgresql
      plan: small
    messageQueue:
      plan: standard
  observability:
    profile: default
~~~

This contract **does not require the platform to understand what constitutes a "valid order."** It carries only the data needed to create the workload, resources, permissions, and baseline telemetry. The record should retain actor, owner, environment, request ID, policy decisions, and resource links.

### Contracts that should not mix business rules

The following example signals that a platform API is being pulled into the orders domain:

~~~yaml
# Design example that should NOT be placed in a shared service-creation API.
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: order-processing-api
spec:
  environment: staging
  discountRule: "vip-customer-15-percent"
  refundApprovalThreshold: 5000000
  orderFulfillmentPolicy: "ship-after-payment"
~~~

Fields for discounts, refunds, and shipping conditions belong to **applications or domain services**. A platform API may pass generic config references without interpreting business rules, yet it should never own schemas for every business domain.

### Return clear results without usurping application ownership

A provisioning API might return:

~~~json
{
  "requestId": "req-demo-814",
  "status": "succeeded",
  "serviceId": "order-processing-api",
  "environment": "staging",
  "resources": {
    "databaseId": "pg-stg-814",
    "queueId": "mq-stg-814",
    "secretRef": "secret://team-orders/order-processing-api"
  },
  "links": {
    "catalog": "https://platform.example.org/catalog/order-processing-api",
    "deployment": "https://platform.example.org/deployments/dep-814"
  }
}
~~~

URLs and identifiers are illustrative. The platform delivers **usable resources and status**; the application team builds **data models, order-processing logic, and business APIs** atop those resources.

## 8. Abstraction: hide unnecessary details without hiding critical decisions

An IDP can hide concrete cluster names, namespaces, IaC modules, secret-creation commands, or internal pipeline scripts. Developers want "small staging PostgreSQL," not necessarily to memorize provider APIs or every Terraform parameter.

Yet abstractions must preserve **information that alters application behavior or risk**:

| Can be defaulted by the platform | Must be understood or decided by the application |
| --- | --- |
| Namespace naming conventions and cost tags. | Expected load and latency requirements. |
| Default workload identity issuance mechanism. | Which external services or datasets the business logic needs to access. |
| How telemetry collectors attach. | Business SLIs and events that need observability. |
| Suitable build pipeline and container registry. | How to run domain tests, migrations, and feature releases. |
| TLS configs and baseline networking. | Mandatory data residency regions, sensitivity levels, isolation needs. |
| Plan's default backup profile. | RPO/RTO by business impact; regulatory/business data retention and deletion. |

**Good abstraction eliminates unnecessary choices** without erasing decisions the application must remain accountable for.

### Paved roads and escape hatches

**Golden paths** should optimize for common workloads. A batch job needing GPUs or a service with special isolation demands may not fit a standard HTTP template.

In those cases, provide **controlled exception mechanisms**: plan extension requests, specialized capabilities, monitored self-managed models, or architecture/security reviews. Forcing every team into a single mold encourages "shadow paths" and ungoverned configurations.

## 9. Databases: platform owns infrastructure, application owns data semantics

Data boundaries carry high risk when misassigned.

| Activity | Accountability typically with platform/DB ops | Accountability typically with application/domain |
| --- | --- | --- |
| Provision instance | Machine/service provisioning, network, backups, encryption, IAM, plan monitoring. | Declaring needs, load level, data region, owner, and business constraints. |
| Schema design | May provide migration tooling, naming rules, change-safety checks. | Tables, keys, data relationships, and domain correctness. |
| Migrations | Provide pipelines, verification hooks, execution, and logs. | Writing/testing migrations, schema compatibility, business rollback readiness. |
| Backup/restore | Tooling for backups, snapshots, restores, periodic testing. | Defining suitable RPO/RTO; verifying data correctness post-restore. |
| Data retention | Provide TTLs, policy engines, deletion/anonymization operations by contract. | Data classification, real retention periods, legal/business rules, data requests. |
| Query performance | Monitor resources, DB metrics, alerts, recommendations. | Query design, indexing, transactions, data access patterns, load testing. |
| Resource deletion | Verify permissions, backups, dependencies, platform lifecycle. | Confirm no retained data remains, consumer sign-off, business impact. |

If a developer asks for 7-day backups while business regulations demand longer retention, the platform cannot guess data obligations on its own. Conversely, application teams must not disable encryption or backups to save costs when baseline controls are mandatory.

### Shared databases

A database may serve multiple services or teams. **Resource owner**, **schema owner**, **consumers**, **access permissions**, and **deletion approver** can differ. The service catalog should capture these relationships; decommission workflows must never drop a database just because the service that first requested it is retired.

## 10. Security: shared guardrails vs. business controls

Security also spans two layers of decision-making:

**Platform/shared security controls** protect infrastructure and technical operations: API caller authentication, IAM boundaries, secrets managers, image scanning, network policies, quotas, auditing, encryption, and data residency policies.

**Application/domain security controls** protect product behavior: which end user can view an order, who can issue a refund, which customer can access a contract, which fields are masked, and whether an action is valid given transaction state.

~~~mermaid
flowchart LR
    USER["Developer / Workload"]
    PAPI["Platform API"]
    IAM["IAM + policy + quota"]
    RUNTIME["Runtime / resource"]
    CLIENT["End-user"]
    APP["Application API"]
    DOMAIN["Business authorization + domain rules"]
    USER --> PAPI --> IAM --> RUNTIME
    CLIENT --> APP --> DOMAIN
    APP --> RUNTIME
~~~

A **"Create staging database"** call must be authorized by the platform against team and environment. A **"Refund customer"** call must be checked by the application/domain against identity, business role, limits, transaction state, and evidence. Business authorization can never be replaced by Kubernetes or cloud IAM permissions.

### Intersections requiring collaboration

- Platform supplies **workload identity** and integrates identity providers.
- Applications define end-user **data and transaction permissions**.
- Security teams set minimum control baselines, data classification, and review exceptions.
- Platform enforces controls in backends/IAM/runtimes; applications enforce domain checks in their APIs/logic.

**Never assume hiding a portal button suffices**: critical policies must be enforced at authoritative enforcement points.

## 11. Observability and reliability: shared primitives, contextual SLOs

An IDP can provide default instrumentation, links to logs, metrics, traces, dashboard templates, alerting frameworks, health checks, and rollout safety. Yet actual reliability targets must follow each application's **user behavior**.

| Topic | Shared platform | Application/domain team |
| --- | --- | --- |
| Telemetry | Collectors, baseline sampling policies, storage, template dashboards. | Business metrics, custom traces, domain tags, sensitive fields excluded from logs. |
| Health | Readiness/liveness templates, rollout gates, runtime telemetry. | True application readiness criteria, critical dependencies, when to stop traffic. |
| SLOs | SLI/SLO calculators, alert routing, error-budget dashboards. | Choosing SLIs/SLOs from user needs and service criticality. |
| Incidents | Catalog owners, on-call integration, runbook templates, recovery infra. | Code/business data diagnosis; mitigation/rollback decisions by product risk. |
| Capacity | Resource plans, quotas, autoscaling capabilities, reporting. | Performance profiles, load testing, business growth forecasting. |
| Platform SLOs | Reliability of provisioning APIs, workflow engine, catalog, shared CI/CD. | Not implicitly liable for SLAs of every service running on the platform. |

### Two distinct SLOs

An IDP might target **99.9% of valid provisioning requests** accepted per contract within a given window. An application like `orders-api` might set its own target for **successful order-placement request rate**. Both SLOs interact, yet neither substitutes for the other.

When the platform API works fine while `orders-api` returns pricing calculation errors, that is not evidence of a platform outage. Conversely, `orders-api` may serve traffic smoothly while new-service creation workflows are down; the platform is degraded even though existing apps remain healthy.

## 12. Shifting boundaries across the lifecycle: create, deploy, run, retire

A practical way to assign accountability is asking **who decides, who executes, and who is accountable** at each moment.

~~~mermaid
sequenceDiagram
    actor Dev as Application Developer
    participant API as Platform API
    participant Pol as Platform Policy
    participant W as Platform Workflow
    participant Infra as CI-CD / IaC / Runtime
    participant Obs as Logs / Metrics / Catalog

    Dev->>API: Select template, owner, and staging
    API->>Pol: Check permissions, quota, environment
    alt Invalid
      Pol-->>API: Reject + reason
      API-->>Dev: Remediation or exception path
    else Permitted
      Pol-->>API: Allow
      API->>W: Create workflow run with request ID
      API-->>Dev: Accepted + status
      W->>Infra: Create repo, provision resources, deploy
      Infra-->>W: Per-step status
      W->>Obs: Register service, owner, dashboard
      W-->>API: Verified result
      API-->>Dev: Repo, endpoint, resources, and logs
      Dev->>Dev: Build domain logic, test, decide release
      Dev->>API: Request deploy of new version
      API->>Pol: Check release policies
      API->>W: Roll out approved version
      W->>Infra: Deploy and check readiness
      Infra-->>W: Deployment healthy or failed
      W-->>Dev: Status and recovery path
    end
~~~

In this model:

**At creation,** the platform decides initialization mechanics and contract execution; the application picks the right workload, owner, and meaningful service parameters.

**During development,** the application owns code, schemas, domain tests, and data handling; the platform supports pipelines, environments, identity, and tooling.

**During deployment,** the application owns release decisions and product impact; the platform provides rollout/rollback mechanics and enforces shared guardrails.

**During operations,** both sides collaborate according to failure root cause and support agreements. Code/logic failures are led by the application team; shared provisioning workflow or runtime failures are led by the platform team; SRE/security join per agreed roles.

**At decommissioning,** the application confirms business impact, retained data, and consumers; the platform executes teardown workflows checking dependencies, backups, permissions, and auditing.

## 13. Responsibility matrix to prevent "ticket ping-pong"

The letters **O** (Owner/Primary), **C** (Collaborator), and **U** (User/Beneficiary) in the table below are instructional notation only, not a mandatory RACI template. Every organization must assign a real owner per capability and workload.

| Activity | Application team | Platform team | SRE / Security |
| --- | --- | --- | --- |
| Design domain APIs and business rules | **O** | U | C when reliability/security requirements apply |
| Define self-service capability inputs/outputs | C | **O** | C |
| Provision database via standard plan | U: declares needs, owner, data class | **O:** provisioning and support | C: backups, security, capacity |
| Decide schema and business migrations | **O** | C: provides tooling | C when high risk |
| Provide shared runtime and CI/CD | U, co-owns app testing | **O** per contract | C |
| Define application SLOs | **O** | C: dashboards and telemetry | C: reliability methodology |
| Shared platform API/runner/IaC incidents | U: describes impact | **O** | C |
| Incidents from miscalculated prices/orders | **O** | C if platform-related | C |
| Baseline security policies | Complies and supplies context | C: integrates enforcement | **O/C:** security defines controls |
| Decommission services and data | **O:** confirms business & retention | **O:** executes technical teardown | C |

Cells with multiple "O" entries must be clarified by **distinct types of accountability**: the application team owns **business decisions**, while the platform team owns **safe technical execution**. Spell these out explicitly in documentation rather than relying on abbreviations alone.

### Determining responsibility during an incident

Suppose a staging deployment of `orders-api` fails. Never assume "Kubernetes is involved so platform owns it" or "it's application code so application handles everything."

Determine:

1. **Where did the failure occur?** Pipeline runner, container registry, policy, image, runtime quota, health check, or app logic?
2. **Who owns the failing component?** Shared runners belong to platform; migrations and order logic belong to the application.
3. **Who holds recovery permissions?** Platform may need to adjust quotas while application fixes config or rolls back.
4. **Who communicates with impacted stakeholders?** According to incident ownership, not whoever first received the ticket.

Teams investigate together while data is missing, then route remediation by **root cause** rather than assuming an entire tool category "belongs to DevOps."

## 14. Evaluating where a new capability belongs

When someone proposes adding a feature to the IDP, apply **seven criteria**:

| Criterion | Question | Signal to put in platform | Signal to keep with application/domain |
| --- | --- | --- | --- |
| **Reusability** | Do multiple teams share the same mechanism need? | Identical provisioning, telemetry, rollout needs. | Only one domain has bespoke rules. |
| **Domain dependency** | Must you understand customer behavior to decide rightly? | Not needed; technical metadata suffices. | Requires defining order/payment/fulfillment. |
| **Standardizability** | Are contracts and defaults stable enough? | Clear inputs/outputs, plans, quotas, errors. | Decisions shift frequently with product strategy. |
| **Economies of scale** | Does sharing lower total cost? | Eliminates many duplicated pipelines/CLIs/scripts. | Centralizing creates more exceptions than savings. |
| **Risk** | Is a shared enforced control needed? | IAM, auditing, encryption, network baseline. | Deciding whether to approve a customer transaction. |
| **Rate of change** | Do features change together or independently? | Shared mechanism can be versioned and supported. | Domain must release independently per roadmap. |
| **Operational ownership** | Who has the context and ability to support it? | Platform can commit SLOs, runbooks, and support. | Only domain owners understand result correctness. |

### Reference decision flowchart

~~~mermaid
flowchart TD
    NEED["New need"]
    Q1{"Requires understanding business rules?"}
    DOM["Owned by application or shared domain service"]
    Q2{"Repeats across teams and standardizable?"}
    APP["Keep in application; platform may supply primitives"]
    Q3{"Clear contract, owner, quota, policy, and lifecycle?"}
    READY["Build versioned, supported platform capability"]
    DESIGN["Clarify contract + pilot before expanding"]
    NEED --> Q1
    Q1 -->|"Yes"| DOM
    Q1 -->|"No, mostly technical mechanism"| Q2
    Q2 -->|"No"| APP
    Q2 -->|"Yes"| Q3
    Q3 -->|"Yes"| READY
    Q3 -->|"Not yet"| DESIGN
~~~

This flowchart supports discussion. Not every feature with a domain element is excluded from the platform: the platform can provide **extension points** or frameworks where applications plug in their own logic while domain owners still control its meaning and testing.

## 15. Designing extension points instead of accumulating exceptions

A good golden path offers **strong defaults and minimal choices**, yet provides extension points for legitimate needs.

For instance, the platform offers a standard deploy workflow:

- Build and scan artifact.
- Verify service owner, environment, quota, policy.
- Deploy via a supported strategy.
- Await readiness and emit telemetry.
- Return status alongside rollback paths.

An application might need to run **database migrations** pre-rollout, execute **contract tests** against dependent services, or run **business smoke tests** post-deploy.

Rather than having the platform team write per-domain migration logic, offer a **contracted hook**: declared command/image, timeout, permissions, outputs, retry policy, audit, and rollback triggers. Applications write the hook contents and own correctness; the platform manages safe execution.

### Illustrative manifest example

~~~yaml
# Hypothetical example: application supplies its own smoke test logic.
apiVersion: platform.example.org/v1alpha1
kind: DeploymentRequest
metadata:
  name: order-processing-api
spec:
  serviceId: order-processing-api
  environment: staging
  artifactDigest: "sha256:0123456789abcdef"
  strategy: rolling
  checks:
    - type: standard-readiness
    - type: application-smoke-test
      command:
        - "./scripts/check-order-flow.sh"
      timeoutSeconds: 120
~~~

This snippet illustrates the interface idea only, not a schema supported out of the box by all IDPs. The platform must validate commands/scripts and constrain permissions of extension steps; applications must write, review, and test smoke tests. **Never execute arbitrary user-supplied scripts with cloud admin privileges** simply because they appear in a manifest.

### Versioning and compatibility

When templates or workflows upgrade, the platform must verify whether existing services on older versions are impacted. Changes like dropping contract fields, altering timeout semantics, or requiring new permissions can break many apps. Maintain versions, deprecation notices, compatibility testing, and migration guides.

## 16. Signs the platform has overstepped its boundary

| Sign | Impact | Adjustment |
| --- | --- | --- |
| Platform API includes product-specific discount, refund, or shipping policy fields. | Core platform couples to business rules and domain roadmaps. | Move logic to apps/domain services; platform supplies primitives. |
| Every new business feature requires editing shared templates/backends. | Release bottleneck and cross-team blast radius. | Provide extension points, libraries, or adequately generic capabilities. |
| Platform team decides schema migrations without understanding data. | Logic bugs, data loss, or compatibility breaks. | App owners author migrations; platform supplies execution and controls. |
| Platform owns all product alerts and must interpret business metrics. | Alert noise without context to resolve. | Platform supplies observability; domain owners choose signals and actions. |
| One shared rules table lists hardcoded exceptions for dozens of services. | Tight coupling; impossible to upgrade domains independently. | Define shared profiles and owner-scoped extensions. |
| Platform takes every incident whenever an app runs on Kubernetes. | Platform team overloaded; application ownership erodes. | Route investigations by root cause and runbooks. |

### Signs the platform is still too thin

| Sign | Consequence | Capabilities worth standardizing |
| --- | --- | --- |
| Every team writes nearly identical pipelines. | Duplication and hard to roll out new policies. | Reusable CI templates and deployment capabilities. |
| Staging database creation still needs tickets. | Waiting and missing status. | Plan/quota-based self-service provisioning. |
| Every service has different logging/health setups. | Difficult diagnosis and support. | Telemetry and health defaults. |
| Unclear who owns repositories or databases. | Hard investigations, orphaned resources. | Service catalog and resource ownership metadata. |
| Permissions granted ad hoc in chat without audit. | Over-privileged access and poor traceability. | Managed identity, IAM, and approval workflows. |

Optimal boundaries are usually discovered **iteratively through journeys and usage data**, not solely drawn on paper.

## 17. Measuring the impact of clear boundaries

Dividing responsibilities is not for pretty org charts; it must make developers **more autonomous** without eroding safety or operability.

| Dimension | Reference metrics | What to understand |
| --- | --- | --- |
| **Self-service** | Share of service creations, provisioning, and deploys completed without manual tickets. | Does the platform eliminate repetitive work? |
| **Time to first deployment** | p50/p90 time from valid request to first deployment meeting criteria. | Do golden paths cut wait times? |
| **Application autonomy** | Domain changes released independently; waits on platform for business features. | Are boundaries creating coupling and bottlenecks? |
| **Platform support load** | Repetitive ticket rate, support hours, capability failure rate. | Does the platform team have time for product work vs. handling requests? |
| **Reliability** | API/workflow success rate; platform and service SLOs by owner. | Are both layers meeting commitments? |
| **Guardrail compliance** | Resources with owners, valid IAM, complete audit, valid quotas/backups. | Does self-service preserve safety? |
| **Cognitive load / DX** | Ease-of-use surveys, number of tools/steps remembered per journey. | Can developers focus more on domain work? |
| **Cost / resource lifecycle** | Orphaned resources, untagged spend, proper reclamation rate. | Is resource accountability clear? |

Metrics should be segmented **by journey type and environment**. For instance, self-service staging databases differ from sensitive production ones; do not treat mandatory controls as UX failures merely because they add time.

### Two complementary checks

**Measuring a good platform:** a developer can scaffold a service from a template, get a database, and deploy to staging via API with low wait time and policy-compliant outputs.

**Measuring application autonomy:** that same developer can add an order-processing rule, run domain tests, deploy, and roll back a release **without asking the platform team to write or approve business logic**.

If the first measure improves while the second worsens, the platform may be replacing old dependencies with new ones.

## 18. How to establish boundaries in an organization

A practical six-step method:

1. **Pick a concrete journey.** E.g., "create an HTTP service with staging PostgreSQL and deploy the first version."
2. **Separate shared technical decisions from domain decisions.** Document steps requiring business knowledge vs. steps standardizable from metadata.
3. **Define ownership and sources of truth.** Who owns the service, database, deployment, IAM policy, data schema, SLOs, and business rules?
4. **Design capability contracts.** Put only necessary technical inputs in platform APIs; define outputs, status, errors, retries, policies, audit, and lifecycle.
5. **Choose extension points.** Let application teams plug bespoke logic into workflows through bounded, versioned, testable interfaces.
6. **Measure and adjust.** Monitor lead time, support load, handoffs, self-service rate, reliability, and application release independence.

### Minimum agreement table

| Item | Questions that must be documented |
| --- | --- |
| **Capability owner** | Who owns the API, templates, workflows, and availability? |
| **Service owner** | Who owns business logic, data, SLOs, and end-user impact? |
| **Policy authority** | Who defines guardrails and approves exceptions? |
| **Input/output contract** | What do developers declare; when is the output usable? |
| **Failure escalation** | Where do code, policy, runtime, cloud, or API failures route? |
| **Change management** | Who can change contracts; how are old versions supported and upgraded? |
| **Decommissioning** | Who confirms data/dependencies; who performs teardown and audit? |

Responsibility agreements should be easy to find in the catalog, capability docs, and runbooks. If kept only in an unmaintained org chart, incidents will still trigger ticket ping-pong.

## 19. Case study exercise: a platform starting to take on too much

Organization A runs an IDP for six application teams. The platform team built solid HTTP templates, a PostgreSQL provisioning API, and staging deployments. Later, aiming to "standardize everything," they added parameters to the service-creation workflow:

- Refund thresholds for the payments team.
- Order confirmation rules for the commerce team.
- VIP customer classification rules.
- Regional accounting reconciliation schedules.

Whenever business teams change policies, the platform team must edit the API and redeploy shared workflows. Meanwhile, several services still create non-standard secrets and have to ping SRE in chat to enable dashboards.

**Prompts:**

1. Classify the items above into **platform capabilities**, **application/domain responsibilities**, and **cross-cutting gaps**.
2. Explain why placing refund/reconciliation parameters in the service-creation API increases coupling and release risk.
3. Redesign an HTTP service creation request containing only technical metadata: owner, environment, template, plan, workload identity, and observability.
4. Propose an extension point for smoke tests or migrations without requiring the platform team to understand business semantics.
5. Assign accountability when (a) PostgreSQL provisioning fails; (b) application code miscalculates money; (c) a workload token receives excessive permissions; (d) a dashboard lacks a key business metric.
6. Pick four metrics to prove the platform receives fewer repetitive tickets while application teams release domain logic more independently.
7. Give an example where a **shared domain service** genuinely makes sense, and explain why it still is not a core IDP capability.

**Evaluation criteria:** a strong answer identifies **who holds decision context**, **which contracts must stay stable**, **which mechanisms are shared**, **how dangerous configs are prevented**, and **who owns operations post-creation**.

## 20. Key takeaways

- **An IDP** is an internal product offering a service catalog, templates, golden paths, self-service APIs, guardrails, and operational mechanisms so developers can focus on product value.
- **The platform owns shared technical mechanisms** such as provisioning, runtimes, deployments, identity, telemetry primitives, and lifecycles within published contracts.
- **Application/domain teams own business logic** such as transaction rules, data models, API semantics, business tests, and product decisions.
- **A shared domain service is not automatically a platform capability.** Separate business contracts from technical contracts and their respective owners.
- **Good abstractions** hide unneeded details while preserving choices impacting behavior, security, and reliability. Golden paths provide sensible defaults and clear exception paths.
- **Guardrails span multiple layers:** platform enforces permissions/quotas/IaC; applications enforce authorization and business invariants; teams collaborate where risks intersect.
- **Proper boundaries are measurable** through self-service rate, deployment time, domain change independence, reliability, support load, and compliance.

**Self-review question:** If an application team wants to add a rule that "orders above a monetary threshold require approval" while simultaneously needing a new production PostgreSQL instance, **which team should own each decision**, what data should the platform API accept, which guardrails must be enforced, and how should the change ship without turning the IDP into a container for business rules?
