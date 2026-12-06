# Managing Shared Resources and Ownership Boundaries

An **Internal Developer Platform (IDP)** can let developers create services, provision resources, and deploy with just a few clicks in a portal. However, actions like “create queue”, “connect database”, or “use Redis” do not necessarily map to **dedicated physical infrastructure for a single service**. One PostgreSQL cluster can host many logical databases, one message broker can serve dozens of topics, one Kubernetes cluster can run hundreds of workloads, and one API gateway can route traffic for many teams.

Shared resources improve utilization, lower costs, and centralize operations. Yet they introduce far harder questions than “who owns this resource?”:

- Who is accountable when **shared infrastructure** fails?
- Who is permitted to create **logical resources** or **bindings** on that infrastructure?
- To what extent can one team read another team's data or impact their performance?
- Who bears the cost of shared capacity versus per-consumer traffic?
- When one service is **retired**, can the platform delete the broker or database cluster?
- When upgrading versions, switching regions, or changing providers, who approves and which consumers must be notified?

This lesson belongs to the **Resource Model** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Treating the IDP as an **internal product**, the platform team provides a service catalog, templates, self-service APIs, golden paths, and guardrails so developers can self-serve without learning every infrastructure detail. Managing shared resources must become **an integral part of the product model, relationships, and policies**, rather than a spreadsheet listing which teams share infrastructure.

All entity names, APIs, YAML snippets, and policies below are **illustrative designs** for reasoning through tradeoffs; they are neither universal standards for all IDPs nor drop-in cloud/Kubernetes configurations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **shared infrastructure**, **shared platform product**, **logical resource**, **resource instance**, and **consumer binding**.
2. Properly assign **accountable owner**, **operator**, **data owner**, **consumer owner**, **support team**, and **change approvers**.
3. Model many-to-many consumption in the service catalog without equating owners with consumers.
4. Define **tenant, environment, identity, network, data, and quota** boundaries for shared resources.
5. Design self-service APIs to request usage access, update, and revoke bindings conditionally.
6. Enforce policies preventing cross-tenant access, quota exhaustion, cascading change outages, and accidental deletion of shared resources.
7. Establish workflows for change management, version upgrades, incident response, cost allocation, and migrations.
8. Test isolation, readiness conditions, blast radius, and developer experience.

## 2. Running Scenario: Booking and Notification Platform

Suppose the <code>rental-core</code> system has three services:

- <code>booking</code>: creates, updates, and confirms bookings; owned by <code>team-rentals</code>.
- <code>notification</code>: sends email/push notifications; owned by <code>team-messaging</code>.
- <code>reporting</code>: runs scheduled data analytics; owned by <code>team-analytics</code>.

All three run in production. The platform team operates a shared **managed message broker**. <code>booking</code> publishes <code>BookingConfirmed</code> events; <code>notification</code> and <code>reporting</code> consume them for their own purposes.

~~~mermaid
flowchart TD
    PLAT["Platform team: broker operator"] --> BROKER["Shared broker instance: event-prod"]
    BOOK["Service: booking / team-rentals"] --> TOPIC["Logical topic: booking-confirmed"]
    TOPIC --> BROKER
    BOOK --> PUB["Producer binding"]
    PUB --> TOPIC
    TOPIC --> SUB1["Consumer binding: notification"]
    TOPIC --> SUB2["Consumer binding: reporting"]
    SUB1 --> NOTI["Service: notification / team-messaging"]
    SUB2 --> REP["Service: reporting / team-analytics"]
~~~

This illustrates **shared infrastructure without identical business accountability**:

- The platform team operates the broker, managing capacity, upgrades, monitoring, and infrastructure support.
- Team rentals owns the **event contract** and changes to topics they own.
- Team messaging and team analytics own their consumers, handling retries, idempotency, data processing, and consumer lag monitoring.
- Data governance may set rules on classification, retention, and which consumers are authorized to receive event payloads.

If the broker goes down, the platform team fixes the shared infrastructure. If the <code>BookingConfirmed</code> payload has broken semantics, the event producer owner must resolve it. If reporting lags and accumulates backlog, the reporting team fixes its consumer unless the root cause is shared infrastructure.

## 3. Common Patterns of “Sharing”

Not every resource called “shared” shares the same structure.

| Sharing pattern | Example | Common isolation unit | Risks to verify |
| --- | --- | --- | --- |
| **Shared compute** | Kubernetes cluster serving multiple namespaces | Namespace, workload identity, network policy, node pool | Noisy neighbors, privilege leaks, capacity exhaustion |
| **Shared data platform** | PostgreSQL server or database cluster | Database/schema/role, sometimes separate instances | Cross-access, contention, coupled backups/restores |
| **Shared messaging** | Kafka-like broker, managed queue service | Topic/queue, consumer group, ACL | Misconfigured ACLs, backlogs, retention, event contracts |
| **Shared cache** | Shared Redis cluster | Namespace/key prefix, logical DB, or instance | Key collisions, evictions, memory exhaustion, mixed data |
| **Shared ingress** | API gateway or ingress controller | Route/hostname, certificates, policies | Route conflicts, rate limits, TLS changes |
| **Shared observability** | Logging, tracing, metrics backend | Tenant/project, index, access filter | Sensitive data in logs, retention, expensive queries |
| **Shared identity/secrets** | Identity provider, secrets manager | Principal, path, role, scope | Credential exposure, overly broad permissions |
| **Shared network/platform** | VPC, DNS, service mesh, NAT | Policy/routing boundary | Cross-impact, cost, single point of failure |

A multi-tenant broker can still isolate **logical topics**. A shared database server does not mean two services share the same database or schema; that depends on data requirements and isolation policies. Describe the **exact sharing level** rather than slapping on a vague <code>shared=true</code> label.

### 3.1. Four Entity Layers to Separate

1. **Platform product:** capability published to developers, e.g., <code>Messaging Standard</code>.
2. **Shared provider instance:** actual broker, cluster, or gateway operated by the platform.
3. **Logical resource:** topic, queue, database, bucket, or route with its own identity and contract.
4. **Binding/entitlement:** conditional relationship granting specific permissions between a consumer/producer and a logical resource.

Separating these four layers lets the platform migrate a topic onto a new broker without changing service IDs or forcing developers to track external broker hostnames.

### 3.2. “One Shared Box” Is Not One Ownership Unit

One cluster can have one platform owner while each namespace belongs to a different team. One topic can have one data producer owner while serving many independent consumers. Never design a <code>resource.owner</code> column holding comma-separated emails and treat every consumer as an owner of the broker.

## 4. Ownership Roles and Responsibilities

Shared resources require distinct responsibilities without **ambiguity around final decision authority**.

| Role | Primary responsibility | Example for the broker |
| --- | --- | --- |
| **Platform product owner** | Defines service classes, limits, roadmap, and support for the internal product | Product owner of Messaging Platform |
| **Accountable infrastructure owner** | Final accountability for the shared instance | Messaging platform team |
| **Operator** | Provisioning, patching, backups, capacity, monitoring, infra incidents | SRE / platform operator |
| **Logical resource owner** | Manages topic/queue contract and logical resource lifecycle | <code>team-rentals</code> |
| **Producer owner** | Ensures quality and correctness of emitted messages | Booking team |
| **Consumer owner** | Manages consuming app, offsets/acks, retries, data processing | Messaging or Analytics team |
| **Data owner/steward** | Defines data classification, sharing permissions, retention, and approved purpose | Unit accountable for booking data |
| **Support/on-call owner** | Handles intake and coordinates incidents within scope | Platform on-call and per-service on-call |
| **Security/policy authority** | Defines guardrails, exceptions, and permission boundaries | Security/governance team |

One team can wear multiple hats, yet never assume:

- Broker operators **can read customer payloads** simply because they administer the infrastructure.
- Consumers **can alter topic schema or retention** simply because they consume from it.
- Service teams **can delete a shared instance** owned by the platform.
- The platform team **is accountable for the business correctness** of every message passing through the broker.

### 4.1. Single Point of Accountability per Entity

Every significant entity should have **one primary accountable owner** (usually a stable Team ID) plus supporting roles. When multiple groups jointly “own” a shared instance without a clear final decision-maker, patching, cost, incidents, and change approvals get passed around.

Example:

~~~yaml
# Hypothetical shared instance record
apiVersion: idp.example/v1
kind: SharedResourceInstance
metadata:
  id: shared-instance-event-prod-01
  tenant: org-rental
  name: event-prod
spec:
  productRef: platform-product:org-rental/messaging-standard
  environmentRef: environment:org-rental/production
  ownership:
    accountableTeamRef: team:org-rental/team-platform-messaging
    operatorTeamRef: team:org-rental/team-platform-messaging
    supportTeamRef: team:org-rental/team-platform-oncall
  isolationProfileRef: isolation-profile:messaging-prod
  lifecycle:
    phase: active
~~~

This is not a live cloud/Kubernetes manifest. <code>Ref</code> fields are internal references resolved and permission-checked by the registry.

### 4.2. Separating Data Owner from Operator

For a managed database storing booking records, the booking team or business unit owns **data purpose and classification**, even when the platform team holds server admin access. Infrastructure admin access must be scoped to operational needs; reading application data requires separate authorization, logging, and controls.

### 4.3. Owner Does Not Equal Cost Payer

A cost center may belong to a different business unit than the accountable owner. For instance, the platform team operates a shared gateway while request costs are allocated across consuming services. Store **ownership** and **cost allocation** relationships separately so neither report gets distorted.

## 5. Relationship Model and Identity Scopes

The service catalog must represent **multiple services consuming a single resource**. Core relationships:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    TEAM ||--o{ SHARED_INSTANCE : operates
    SERVICE ||--o{ LOGICAL_RESOURCE : owns
    PLATFORM_PRODUCT ||--o{ SHARED_INSTANCE : provides
    SHARED_INSTANCE ||--o{ LOGICAL_RESOURCE : hosts
    LOGICAL_RESOURCE ||--o{ RESOURCE_BINDING : grants
    COMPONENT ||--o{ RESOURCE_BINDING : consumes
    ENVIRONMENT ||--o{ SHARED_INSTANCE : scopes
    ENVIRONMENT ||--o{ RESOURCE_BINDING : scopes
~~~

This is a conceptual model; real cases may move a logical resource from shared instance A to B, or allow a logical resource across environments per policy. Many-to-many relationships and migration histories belong in dedicated join tables/versioned records rather than being stuffed into a string field.

### 5.1. Stable Identifiers

- **Service ID:** unchanged when teams rename or repositories relocate.
- **Logical resource ID:** represents the requirement and resource contract, surviving backend migrations when semantics hold.
- **Shared instance ID:** identifies the physical broker/cluster/provider instance, distinct from logical IDs.
- **Binding ID:** identifies a specific consumption relationship and granted permissions; revoking access does not delete the logical resource.
- **Team ID:** resolved from the directory; never use personal email addresses as keys.
- **Environment ID:** separates staging/production even when they share underlying infrastructure accounts.

A hypothetical reference convention is <code>kind:tenant/name</code>; real systems may use UUIDs and aliases. For multi-tenant entities, enforce **tenant scope** in keys and authorization; never trust caller-supplied tenants blindly.

### 5.2. Cardinality and Invariants

Enforce invariants:

1. An active logical resource has a valid accountable owner.
2. A binding references exactly one consumer principal/component and one logical resource with explicit actions/scope.
3. A shared instance has one primary operator/accountable owner despite having many consumers.
4. No <code>active</code> binding can point to a <code>deleted</code> resource.
5. Cross-tenant bindings are denied by default unless backed by explicit contracts and approvals.
6. A physical resource is deleted only after zero dependencies remain, retention/approvals are cleared, and the provider confirms.
7. External provider IDs never replace canonical logical IDs in APIs.

### 5.3. Do Not Treat Resources as Owned by Every Consumer

If three services consume a topic, only the **topic owner** (or authorized workflow) can alter schema, retention, or publish policies. Consumers may create or revoke **their own bindings** within permissions. When a consumer stops using it, revoke only its binding—never delete the shared topic or broker.

## 6. Tenancy Boundaries and Isolation Levels

A **tenant** can be a company, business unit, team, or organizational space defined by the IDP. Never equate tenant with environment: team A and team B may both run in production while needing strict permission separation; the same team in staging and production still needs separate data boundaries.

### 6.1. Isolation Layers to Evaluate

| Layer | Design question | Common controls |
| --- | --- | --- |
| **Identity** | Which workload is actually calling? | Workload identity, service principals, short-lived credentials |
| **Authentication** | Has the caller been verified? | OAuth/OIDC, mTLS, or appropriate mechanisms |
| **Authorization** | Which actions on which resources are allowed? | Least-privilege RBAC/ABAC, scoped policies |
| **Network** | Which network paths are permitted? | Private networking, network policies, firewalls |
| **Data** | Can one tenant read/write/infer another's data? | Database/schema isolation, ACLs, row-level policies where suitable |
| **Compute/capacity** | Can one tenant exhaust shared resources? | CPU/memory quotas, rate limits, partitioning |
| **Operations** | Can a team restart, delete, or reconfigure a shared instance? | Admin role separation, workflow approvals |
| **Observability** | Can one team view another's logs, metrics, or traces? | Tenant-aware queries, access filters, redaction |
| **Billing** | Who generates usage and who pays? | Metering per identity/topic/tenant and allocation policies |

**Network isolation does not replace data isolation**; high-level API controls do not replace direct broker/database authorization. Even when workloads communicate inside a private VPC, they still need per-resource identities and permissions.

### 6.2. Isolation Tiers for Shared Resources

Options to offer:

- **Physical isolation:** dedicated instance/cluster for a tenant or critical service. Higher cost, stronger fault and governance boundaries.
- **Logical isolation:** shared instance with dedicated databases/topics/namespaces/roles, quotas, and ACLs. Must verify protection against cross-access and noisy neighbors.
- **Application-level isolation:** shared database/tables distinguished by tenant columns and app-layer policies. Carries query-bug risks and demands rigorous testing.

No single isolation level fits every resource. Platform products should publish their **isolation class**, limits, and sharing tradeoffs before developers choose them.

### 6.3. Do Not Assume “Namespaces Are Absolute Security Boundaries”

For example, a Kubernetes namespace is an organizational and policy scope, yet by itself does not guarantee total compute, network, or node isolation. Combine RBAC, pod security, workload identities, network policies, quotas, admission controls, and cluster operations.

Similarly, separate schemas inside one database do not guarantee isolation if database roles or credentials still carry overly broad permissions.

## 7. Designing Access via Bindings, Not Arbitrary Links

A consumer does not earn permission to use a resource merely by knowing its endpoint or Resource ID. Model access via **bindings carrying identity, environment, scope, and lifecycle**.

### 7.1. Illustrative Binding Contract

~~~yaml
apiVersion: idp.example/v1
kind: ResourceBinding
metadata:
  id: binding-booking-notification-01
  tenant: org-rental
  name: notification-consumes-booking-confirmed
spec:
  resourceRef: logical-topic:org-rental/booking-confirmed
  consumerRef: component:org-rental/notification-worker
  environmentRef: environment:org-rental/production
  access:
    actions:
      - consume
    consumerGroup: notification-booking-prod
  requestedByTeamRef: team:org-rental/team-messaging
  purpose: "Gui thong bao don dat cho"
  dataUsage:
    classification: internal
  expiresAt: null
status:
  phase: Ready
  observedGeneration: 1
  conditions:
    - type: AccessPolicyApplied
      status: "True"
      reason: BrokerAclVerified
    - type: ConsumerIdentityResolved
      status: "True"
      reason: WorkloadIdentityVerified
~~~

This example only shows **required fields**. In real systems, consumer groups and event schemas must align with broker semantics, and clients cannot self-submit Ready status.

### 7.2. Who Can Create a Binding?

A sound workflow:

1. The consumer owner submits a request to use a logical resource.
2. The API verifies caller identity, tenant, environment, and permissions on the consumer.
3. Verify the resource exists, lifecycle allows granting access, data classification, and intended purpose.
4. If producer/data owner policies require approval, trigger an approval workflow.
5. The platform provisions least-privilege principals/ACLs and bindings in the provider.
6. The controller verifies effective permissions and, if promised by the class, checks connectivity.
7. The catalog records the binding, owner, Ready conditions, and audit log.

Low-risk internal resources may skip manual approval per policy; automate those to cut friction. Still, **self-service** never means **self-granting arbitrary permissions**.

### 7.3. Producer and Consumer Permissions Must Be Separate

| Action | Producer owner | Consumer owner | Platform operator |
| --- | --- | --- | --- |
| Publish to topic | When authorized | Not by default | Only when operationally required |
| Consume from topic | Not by default | Once binding is approved | Not by default |
| Change schema/retention | Per ownership/workflow | Not by default | Executed when authorized |
| Create consumer group | Per resource permissions | Per policy and quota | Has management tooling |
| Alter shared broker config | Not by default | Not by default | Through change management |
| Delete broker instance | No | No | Only via lifecycle/approval and dependency checks |

Operators may hold technical privileges at the provider layer, yet platform APIs must record proper authorization and audits. Technical privilege never authorizes inspecting business payloads outside operational necessity.

## 8. Resource Catalog and Consumer Graph

For shared resources, the **relationship graph** is just as vital as the resource list. During outages or upgrade planning, the platform must query:

- Which services/components use the resource.
- Distinct producer, consumer, writer, reader, and admin relationships.
- Associated environments, tenants, identities, and owners.
- Each consumer's version/protocol/schema contract.
- Impacted SLAs/support routes and criticality.
- Bindings that are active, expired, or revocable.
- Cost attribution and capacity usage per consumer.

### 8.1. Querying Blast Radius

Suppose the <code>event-prod</code> broker is scheduled for an upgrade. Query all logical topics hosted on that broker, then trace every linked producer/consumer binding and live deployment.

~~~mermaid
flowchart TD
    PLAN["Planned change: event-prod broker"] --> INST["Shared instance event-prod"]
    INST --> T1["booking-confirmed topic"]
    INST --> T2["inventory-updated topic"]
    T1 --> B1["Producer: booking-api"]
    T1 --> B2["Consumer: notification-worker"]
    T1 --> B3["Consumer: reporting-worker"]
    T2 --> B4["Other consumers/producers"]
    B1 --> O1["team-rentals"]
    B2 --> O2["team-messaging"]
    B3 --> O3["team-analytics"]
    B4 --> O4["Owner per catalog"]
~~~

Do not notify only the broker owner; **consumers discovered through the binding graph** are the ones at risk of impact. At the same time, avoid leaking sensitive resource details to consumers not authorized to see them.

### 8.2. Trustworthiness of the Dependency Graph

Some consumers might connect directly to a broker without creating an IDP binding (shadow usage). Reconcile identity logs, inventory, telemetry, and provider ACLs to uncover **unregistered consumers**. Immediately revoking unregistered access can cause outages; classify risk and remediate per policy.

The catalog supplies **governed declarations**, while providers/runtimes validate how accurate those declarations are. Both can diverge and need clear reason codes.

## 9. Modeling Shared Platform Products

Developers should not pick broker hosts, subnets, or admin credentials when requesting a topic along the golden path. Instead, they choose **capability and environment** from the catalog.

~~~yaml
# Illustrative product definition
apiVersion: idp.example/v1
kind: PlatformProduct
metadata:
  id: platform-product-messaging-standard
  name: messaging-standard
spec:
  capability: publish-subscribe
  supportedEnvironments:
    - staging
    - production
  ownership:
    accountableTeamRef: team:org-rental/team-platform-messaging
    supportTeamRef: team:org-rental/team-platform-oncall
  serviceClasses:
    standard:
      isolationProfileRef: isolation-profile:messaging-standard
      quotaProfileRef: quota-profile:messaging-standard
      retentionPolicyRef: retention-policy:messaging-standard
  support:
    docsRef: docs:messaging-product
    runbookRef: docs:messaging-operations
~~~

Profile <code>Ref</code>s encapsulate product terms; users need documented **published behaviors** like retention, message size limits, ordering/delivery semantics, rate limits, and recovery guarantees. Calling a class “standard” does not prove equivalent behavior across providers.

### 9.1. Logical Resource Hosted on a Shared Instance

~~~yaml
apiVersion: idp.example/v1
kind: LogicalTopic
metadata:
  id: topic-booking-confirmed
  tenant: org-rental
  name: booking-confirmed
spec:
  environmentRef: environment:org-rental/production
  productRef: platform-product:org-rental/messaging-standard
  serviceRef: service:org-rental/booking
  ownerTeamRef: team:org-rental/team-rentals
  eventContractRef: event-contract:booking-confirmed-v1
  class: standard
  dataClassification: internal
  retentionIntent:
    maximumHours: 72
status:
  phase: Ready
  sharedInstanceRef: shared-instance:org-rental/event-prod
  observedGeneration: 1
~~~

Notice <code>sharedInstanceRef</code> sits in status as **confirmed placement**, not a developer-chosen spec field. This lets the platform swap backends while preserving the logical topic ID as long as the data contract holds.

## 10. Boundary Between Shared Data and Shared Infrastructure

A major governance mistake is equating “shared infrastructure” with “shared data”. In practice, there are at least three patterns:

1. **Shared infrastructure, private data:** multiple services share a database server, each with its own isolated database/role; cross-reading is forbidden.
2. **Shared data contract:** data or events have a published owner, and consumers read under approved contracts and purposes.
3. **Shared application state:** multiple apps write to the same tables or cache keys. Demands clear ownership, concurrency, schema evolution, and consistency rules; usually far more complex and tightly coupled.

In the rental system, <code>booking</code> can publish events for <code>notification</code> to consume. That **grants zero permission** for notification to query sensitive tables inside booking's database directly.

### 10.1. Data Contracts for Shared Resources

For shared events/topics or published datasets, define:

- Schema and version; required vs. optional fields.
- Event semantics and timestamp/ordering guarantees.
- Data classification, permitted purpose, retention, and consumer scope.
- Schema compatibility evolution policy.
- Producer owner, consumer owners, and support routes.
- Rules for replay, duplicate delivery, and idempotent processing.
- Handling malformed data, quality checks, logs, and incidents.

An existing topic on a broker does not prove consumers interpret its payload accurately. A **data contract** is a governance relationship distinct from a technical **resource binding**.

### 10.2. Avoid Shared Database Schemas Without Clear Boundaries

When two services mutate the same tables directly, ownership of migrations, rollbacks, locks, and data changes blurs. If a shared schema is unavoidable, designate one ultimate owner, a strict change process, backward compatibility rules, and explicit read/write rules. Never treat “same database namespace” as license for all services to alter any table.

## 11. Noisy Neighbors, Quotas, and Resource Fairness

Sharing infrastructure introduces the risk of one tenant degrading performance for everyone else. For example, a consumer replaying millions of events can saturate broker network, disk I/O, or CPU; a heavy reporting query can stall booking transactions on an unthrottled shared database.

### 11.1. Limits to Evaluate

| Category | What to limit | Tracking unit |
| --- | --- | --- |
| CPU/memory | Load and resource utilization | Workload/namespace/tenant |
| Database connections | Connection count and concurrent queries | Service principal / logical DB |
| Message throughput | Publish/consume rates, message size | Topic, consumer group, tenant |
| Storage | Stored volume, retention, growth | Topic/database/bucket owner |
| API gateway | Requests per second, burst, concurrency | Route, client principal, tenant |
| Cache | Memory, key count, request rate | Namespace/tenant or instance |
| Observability | Log ingestion, trace sampling, query cost | Team/service/environment |
| Network | Egress, connection limits | Service/tenant |

Quotas and rate limits must be **designed around blast radius**; a shared instance has finite capacity, so per-tenant quotas and oversubscription alert thresholds must be governed.

### 11.2. Reservation, Quota, and Usage

Distinguish:

- **Reservation:** capacity guaranteed/set aside for a tenant/service.
- **Quota:** maximum permitted usage.
- **Observed usage:** resources actually consumed.
- **Limit enforcement:** behavior when thresholds hit (throttle, reject, scale, alert).
- **Burst allowance:** temporary extra capacity if permitted by policy.

Never lump these into a unitless <code>capacity: 100</code> field. In self-service APIs, developers choose minimums or tiers; the platform resolves quotas/placement per policy and records observed usage.

### 11.3. Signals to Split Into a Higher Isolation Class

When a tenant shows spiky traffic, strict latency targets, highly sensitive data, or custom recovery needs, sharing may no longer fit. Offer a **dedicated class** or **higher tier** with a verified migration workflow rather than forcing every workload onto one shared broker.

## 12. Cost Allocation and Usage Accountability

Shared resources complicate cost attribution because many expenses are **fixed costs** while others scale with usage.

### 12.1. Common Allocation Methods

| Method | When suitable | Limitations |
| --- | --- | --- |
| Equal split by team | Small, steady shared costs | Ignores actual consumption |
| By measured usage | Broker throughput, storage, compute | Needs reliable telemetry; avoid double counting |
| By reservation/quota | Pre-allocated capacity | May diverge from actual usage |
| Weighted model | Blends fixed + variable costs | Requires published weights and rules |
| Central funding | Commonly funded platform services | Needs guardrails against waste |

Suppose a broker's monthly cost is 60% fixed capacity and 40% measured traffic. You might allocate the variable portion by bytes published/retained and the fixed portion by reservation or org policy. This is an **illustrative methodology**, not a universal split.

### 12.2. Avoiding Double Counting

If booking publishes one event and two consumers read it, never arbitrarily bill the full broker cost three times. Define clear measurement units and who pays for publishing, retention, egress, consumer processing, and baseline platform overhead. Allocation rules are **governance decisions** and must be explainable.

### 12.3. Metadata Supporting Cost Governance

Every binding/logical resource should trace to:

- Owning team, service, and cost center.
- Shared instance and product class.
- Quota/reservation and time-series usage.
- Versioned allocation formula.
- Anomalies: over-quota tenants, orphan resources, idle resources.

Prevent users from arbitrarily changing cost centers to shift bills onto other teams; apply permissions and audits just like other governance fields.

## 13. Self-Service API: Granting Access Is Not Creating an Instance

A clean flow separates:

- **Create logical resource:** create logical topic/queue/database under a service class.
- **Create binding:** grant a consumer/producer permission to use the resource.
- **Update logical contract:** adjust retention/schema/capacity within bounds.
- **Revoke binding:** remove a single consumer's access.
- **Retire logical resource:** end usage after handling dependencies.
- **Operate shared instance:** backend actions managed by platform operators.

### 13.1. Illustrative API Endpoints

~~~http
POST /api/v1/logical-topics
POST /api/v1/resource-bindings
GET  /api/v1/logical-topics/{logicalTopicId}/consumers
GET  /api/v1/resource-bindings/{bindingId}
POST /api/v1/resource-bindings/{bindingId}:revoke
POST /api/v1/logical-topics/{logicalTopicId}:retire
GET  /api/v1/shared-instances/{sharedInstanceId}/impact
~~~

These are proposed endpoints; paths and semantics must be standardized by your organization. Never expose <code>DELETE shared-instances</code> as a default developer self-service action.

### 13.2. Binding Request

~~~http
POST /api/v1/resource-bindings HTTP/1.1
Content-Type: application/json
Idempotency-Key: notification-booking-consume-001
Authorization: Bearer <access-token>

{
  "resourceRef": "logical-topic:org-rental/booking-confirmed",
  "consumerRef": "component:org-rental/notification-worker",
  "environmentRef": "environment:org-rental/production",
  "access": {
    "actions": ["consume"],
    "consumerGroup": "notification-booking-prod"
  },
  "purpose": "Notify booking confirmations"
}
~~~

This payload does not accept raw IAM credentials or broker admin config. The server resolves refs, checks owners and policies, and the controller provisions scoped permissions.

### 13.3. Asynchronous Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-binding-008

{
  "operationId": "op-binding-008",
  "bindingId": "binding-booking-notification-01",
  "phase": "Accepted",
  "links": {
    "operation": "/api/v1/operations/op-binding-008",
    "binding": "/api/v1/resource-bindings/binding-booking-notification-01"
  }
}
~~~

**Accepted is not Ready.** Broker ACLs may take time to propagate, identities may still be provisioning, or approvals may be pending. Controllers update observed conditions while clients track the operation/binding.

### 13.4. Policy Errors Must Explain Why

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": {
    "code": "CROSS_TENANT_BINDING_DENIED",
    "message": "Consumer is not authorized to use resources in the requested tenant scope.",
    "retryable": false,
    "fieldErrors": [
      {
        "path": "consumerRef",
        "reason": "SCOPE_NOT_AUTHORIZED"
      }
    ],
    "nextActions": [
      {
        "action": "REQUEST_ACCESS_REVIEW",
        "label": "Request cross-scope sharing review"
      }
    ],
    "requestId": "req-binding-008"
  }
}
~~~

HTTP status codes must fit your actual contract; authorization errors may return 403 or 404 depending on anti-enumeration policies. Never list another tenant's resources to “clarify” an error.

## 14. Guardrails: Separating Permissions Across Three Tiers

A helpful policy hierarchy:

1. **Shared infrastructure policy:** who can create, patch, upgrade, or delete clusters/brokers; capacity, isolation baselines, admin access.
2. **Logical resource policy:** who creates topics/DBs/routes, selects classes, changes schemas, retention, owners, and lifecycles.
3. **Binding policy:** who publishes/consumes/reads/writes; which consumer, which environment, with which permissions.

~~~text
ALLOW createBinding(caller, consumer, resource, requestedActions) when:
  caller is authorized to manage consumer;
  consumer and resource exist and lifecycles permit;
  tenant/environment scopes are valid;
  data owner/producer policy permits the stated purpose;
  requestedActions fall within allowed actions;
  quotas, security, and capabilities are satisfied;
  approval exists if this binding type requires approval.

DENY if:
  caller only knows endpoint without identity/binding;
  caller requests broker admin via developer privileges;
  cross-tenant/cross-environment violates policy;
  resource is retiring/deleting;
  data or service class forbids sharing of that type.
~~~

Portal policies guide users, yet **APIs and provider adapters must genuinely enforce them**. Clients can call APIs directly, and policies can shift between Accepted and binding execution.

### 14.1. Do Not Inherit Admin Privileges from Ownership

A service owner can manage logical resources belonging to that service, without gaining rights to reconfigure the shared broker instance. An operator team can configure infrastructure without gaining rights to inspect internal payloads arbitrarily. Access control needs at least **principal + action + resource + scope + conditions**, not just a role label.

### 14.2. Per-Environment Policies

Staging and production must not share permissions carelessly:

| Action | Staging | Production |
| --- | --- | --- |
| Create logical topic | Can be automatic within quota | Governed by production class/policy |
| Create consumer binding | Within permitted scope | May require data owner approval |
| Change retention | Within test bounds | Data and consumer impact analysis |
| Disable encryption | Should not weaken baseline | Disallowed against policy |
| Swap shared broker instance | Operator | Operator + change management |
| Delete logical resource | Check consumers | Check consumers, retention, audit/approval |

Organizations may tune policies differently, yet per-environment boundaries must be **declared and tested**, not merely written in wikis.

## 15. Lifecycles of Logical Resources, Bindings, and Shared Instances

All three entity types require **separate** lifecycles.

### 15.1. Logical Resource

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Provisioning: Admitted
    Provisioning --> Active: Ready
    Active --> Deprecated: Replacement / notice published
    Deprecated --> Retiring: No required consumers left
    Retiring --> Retired: Retention and bindings handled
    Retired --> Archived: Audit/tombstone
    Provisioning --> Blocked: Provider/policy failure
    Blocked --> Provisioning: Retry or fix request
~~~

A <code>deprecated</code> logical topic may keep serving legacy consumers during migration. Never jump straight to <code>retired</code> just because the owning team released a newer version.

### 15.2. Binding

A binding can follow <code>Requested → WaitingForApproval → Provisioning → Ready → Revoking → Revoked</code>, plus <code>Failed/Blocked</code> as designed.

**Revoke binding** means revoking **a specific consumer's access**, without deleting the logical resource or shared instance. Before revoking, check:

- Are there active message backlogs/offsets or running jobs?
- Are retention or audit rules required for received data?
- Does the consumer know access is being revoked?
- Have associated secrets/credentials been invalidated?
- Has the provider ACL been observed and confirmed removed?

### 15.3. Shared Instance

Platform-managed shared instances follow steps like <code>Planned → Active → Draining → Retired</code>. Before deprovisioning, locate **all dependent logical resources, bindings, and workloads**, migrate them elsewhere, or verify clean shutdown.

Never delete a shared broker simply because one team retired its last logical topic; logical resources or consumers from other teams may still rely on it.

## 16. Safe Deletion Workflows and Dependency Guards

Suppose <code>notification</code> stops consuming booking events. The proper workflow:

1. Team messaging requests revoking **notification-worker's binding**.
2. The API checks permissions and scope.
3. The IDP evaluates backlog, active streams, and retention rules.
4. The controller removes ACLs/credentials scoped to that binding.
5. Observe provider confirmation that access is revoked.
6. Catalog records <code>Revoked</code> and retains audits per policy.
7. Logical topic <code>booking-confirmed</code> continues running for reporting.

When a **topic owner** wants to retire a topic, check all consumers, producers, schema contracts, data, retention, and notices. When a **broker operator** wants to retire an instance, check all linked logical resources and bindings—including unregistered consumers discovered at runtime.

~~~mermaid
flowchart TD
    REQ["Request to retire shared instance"] --> AUTH["Verify operator permissions / approval"]
    AUTH --> GRAPH["Query all logical resources and bindings"]
    GRAPH --> LIVE{"Active consumers or retained data?"}
    LIVE -->|"Yes"| PLAN["Create migration/drain/retention plan"]
    PLAN --> MOVE["Move resources/bindings to new backend"]
    MOVE --> VERIFY["Test consumers and verify data"]
    LIVE -->|"No"| VERIFY
    VERIFY --> GATE{"All preconditions complete?"}
    GATE -->|"No"| STOP["Block deletion; report blockers and owners"]
    GATE -->|"Yes"| DELETE["Deprovision provider controllably"]
    DELETE --> AUDIT["Record outcome, audit, and tombstone"]
~~~

### 16.1. Behavior When a Resource Owner Becomes Invalid

If <code>team-rentals</code> dissolves while a topic still has consumers, the IDP must detect the invalid owner ref, start an ownership transfer workflow, and keep a fallback support route active. Never delete the topic or hand broker account control to consumers merely because the owner disappeared from the directory.

### 16.2. Tombstones and ID Reuse

When deleting a logical topic, consider keeping tombstones or name reservations for an appropriate window so stale clients do not accidentally connect to a newly created resource sharing the old name. Never reuse old canonical IDs; new provider resources must get fresh IDs and separate audit trails.

## 17. Changing Shared Instances: Blast Radius and Approvals

A change to a shared broker can affect many services simultaneously—upgrading broker versions, tightening TLS policies, moving regions, or changing default retention.

### 17.1. Change Impact Record

~~~yaml
# Illustrates a shared infrastructure change ticket
apiVersion: idp.example/v1
kind: SharedResourceChange
metadata:
  name: event-prod-version-upgrade
spec:
  sharedInstanceRef: shared-instance:org-rental/event-prod
  requestedByTeamRef: team:org-rental/team-platform-messaging
  changeType: version-upgrade
  reason: "Nang cap theo chu ky ho tro"
  targetWindow:
    start: "2027-01-15T02:00:00Z"
    end: "2027-01-15T04:00:00Z"
  impact:
    discoveryMode: dependency-graph-and-runtime-inventory
    notifyConsumerOwners: true
    verifyNoUnregisteredActiveConsumer: true
  rollout:
    strategy: staged
    precheckRef: test-plan:event-prod-upgrade
    rollbackPlanRef: docs:event-prod-rollback
~~~

Never treat a change record as an unconditional permit: right before execution, re-verify the graph, provider health, backups, and timing.

### 17.2. Responsible Change Sequence

1. **Impact discovery:** list logical resources, bindings, owners, criticality, and live consumers.
2. **Risk classification:** availability, data compatibility, backlog, security, cost, and blast radius.
3. **Testing:** staging or canary with equivalent contracts.
4. **Notification:** reach every consumer owner and incident support route.
5. **Approval:** aligned with criticality and organizational policy.
6. **Staged rollout:** preserve rollback or redirection paths where feasible.
7. **Verification:** not just “broker healthy”, confirm critical consumers still publish and consume.
8. **Closure and audit:** update catalog, runbooks, capability maps, and post-change reviews.

### 17.3. Never Promise “Zero Downtime” Without Proof

Broker, database engine, or gateway versions can differ in semantics, retry behavior, client compatibility, connection handling, and protocol support. Without verified zero-downtime proof, publish impact windows and recovery plans. A platform abstraction does not erase vendor risk.

## 18. Shared Resource Incidents: Routing Responders

Suppose the production broker experiences high latency, delaying booking event publishing and notification emails.

~~~mermaid
sequenceDiagram
    participant OBS as Observability
    participant ROUTE as Incident Router
    participant CAT as Service Catalog
    participant P as Platform On-call
    participant B as Booking Owner
    participant N as Notification Owner
    OBS->>ROUTE: Alert: broker latency spiked
    ROUTE->>CAT: Query shared instance and dependency graph
    CAT-->>ROUTE: Owners, consumers, criticality, runbooks
    ROUTE->>P: Trigger platform incident route
    ROUTE->>B: Notify affected producer
    ROUTE->>N: Notify affected consumer
    P->>OBS: Investigate capacity and infrastructure
    B->>OBS: Assess impact on booking
    N->>OBS: Assess notification backlog/delay
    P-->>ROUTE: Restore broker, update status
    ROUTE-->>B: Notify recovery
    ROUTE-->>N: Notify recovery
~~~

**Accountability is not erased by sharing**:

- Platform operators lead broker recovery and communicate infrastructure status.
- Each service owner evaluates business impact and applies app-level mitigations: queue buffering, circuit breakers, idempotent retries, load shedding, or degraded modes.
- If a data contract broke, producer/data owners coordinate restoring semantics.
- Incident commanders and communications follow incident procedures rather than guessing from a single owner field.

### 18.1. Computing Criticality of Shared Resources

Never blindly assign the highest consumer tier to the entire broker without analysis. Evaluate which dependencies sit on critical paths, whether buffering/fallbacks exist, and whether isolation limits blast radius. Still, because broker outages can hit multiple services at once, assess **aggregate impact** rather than looking at one owner in isolation.

### 18.2. Layered Runbooks

| Runbook | Primary user | Contents |
| --- | --- | --- |
| Shared broker operations | Platform on-call | Capacity, cluster health, networking, broker upgrades, restores |
| Topic/event contract | Logical resource owner | Schema, publish semantics, compatibility, retention |
| Consumer remediation | Consumer service owner | Retries, backlogs, dead-letter queues, offsets, idempotency |
| Incident coordination | Incident commander / support | Contacts, impact classification, escalation, communications |

Never put sensitive credentials or another tenant's data into general runbooks; scope document access by role.

## 19. Observability and Ready Conditions for Shared Resources

A shared instance can report <code>Ready=True</code> while a consumer binding fails ACLs. Conversely, one broken broker partition may affect only certain topics while other consumers keep serving.

Separate state tracking:

| Entity | Example conditions to observe |
| --- | --- |
| **Shared instance** | ProviderAvailable, CapacityHealthy, IsolationBaselineApplied, PlatformSupportRouteValid |
| **Logical resource** | TopicExists, ContractVersionSupported, RetentionApplied, ProducerPolicyApplied |
| **Binding** | PrincipalResolved, AccessPolicyApplied, ConnectionCheckPassed, LifecycleValid |
| **Consumer workload** | DeploymentReady, ProcessingHealthy, BacklogWithinObjective |
| **Cost/quota scope** | QuotaWithinLimit, UsageMeteringAvailable |

### 19.1. Ready Does Not Propagate Automatically

Broker Ready does not prove the notification binding is Ready. Binding Ready does not prove the application processes events correctly. The catalog should support drill-down across relationships and expose reason codes.

### 19.2. Desired/Effective/Observed per Layer

Example when a consumer requests production topic consume access:

~~~yaml
# Illustrates response after admission while ACL application is pending
metadata:
  id: binding-booking-notification-01
  generation: 2
spec:
  consumerRef: component:org-rental/notification-worker
  resourceRef: logical-topic:org-rental/booking-confirmed
  access:
    actions: [consume]
effective:
  policyVersion: messaging-binding-policy-v3
  resolvedGeneration: 2
  scope:
    environmentRef: environment:org-rental/production
status:
  phase: Configuring
  observedGeneration: 1
  conditions:
    - type: AccessPolicyApplied
      status: "False"
      reason: AclUpdatePending
~~~

The response shows the binding has not yet converged on the new generation even though the broker is running. **Status is updated only by controllers/providers**, never self-assigned by users.

### 19.3. Detecting Shadow Consumers

If provider logs show a principal using the broker without a corresponding catalog binding, emit an <code>UnregisteredConsumerDetected</code> condition or operational alert. Remediation may register it cleanly, migrate it to a proper identity, or revoke access controllably—avoid immediately cutting off live traffic before assessing outage impact.

## 20. Permission and Data Model Scenarios Worth Testing

Verify these scenarios **at both the API and actual backend**:

| Scenario | Expected outcome |
| --- | --- |
| Booking developer requests creating a topic in their service | Allowed if class/quota/policy permit |
| Reporting developer requests deleting the shared broker | Denied; restricted to operator/change workflow |
| Consumer with consume-only permission tries to publish | Provider must also reject |
| Staging consumer requests production binding | Denied if violating environment policy |
| Principal from another tenant knows a topic ID | Cannot read/write or view unauthorized metadata |
| Consumer approved, ACL not yet applied | Binding not Ready |
| Shared instance Ready, topic quota exhausted | Topic/operation reports quota condition; do not report overall Ready |
| One consumer spikes abnormal traffic | Rate limits/quotas protect other tenants |
| Topic owner wants breaking schema change | Change workflow and consumer impact checks |
| Consumer departs and revokes binding | Topic and broker remain intact |
| Logical topic retired while active consumers remain | Blocked or migrated per policy |
| Shared instance retired while topics remain | Blocked, listing clear dependencies |
| Operator edits ACL directly during incident | Drift/audit captured, valid emergency override handled |
| Cloud API times out creating topic | Reconcile external ID before retrying |
| Consumer owner dissolved | Invalid owner flagged, accountability transferred, no reckless deletion |
| Tenant A quotas and usage | Tenant B cannot view unauthorized sensitive usage data |

### 20.1. “Unauthorized” Tests Must Reach the Backend

An API might reject a consume binding while the provider still lets workloads connect using an overly broad shared credential. In that case, guardrails exist only on paper. Test live access using per-tenant principals over actual network paths and permissions.

### 20.2. Testing Noisy Neighbors

In a test environment, simulate consumer A spiking throughput or opening excessive connections; measure consumer B's latency/errors, quota enforcement, and alerts. Results determine whether the shared class meets guarantees or requires dedicated isolation.

## 21. Preventing Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Single <code>owner</code> field shared across broker, topic, consumer | Unclear accountability | Separate owners by tier and role |
| Personal email as sole owner | Turnover/transfers leave orphans | Stable Team IDs and fallback support |
| Letting consumers edit shared cluster config | Huge blast radius | Field-level authz and admin workflows |
| Knowing an endpoint suffices to connect | Unauthorized access | Workload identity + bindings + provider ACLs |
| One shared credential for all consumers | Cannot revoke or trace per-consumer access | Dedicated principals per workload/scope |
| Sharing data just because server is shared | Data leaks and tight coupling | Logical/data isolation and contracts |
| Cluster-wide quota only | One tenant starves everyone else | Per-consumer/tenant quotas and rate limits |
| Deleting topic when one team's last consumer leaves | Breaks other consuming teams | Reverse dependencies and separate lifecycles |
| Setting logical resource ID to broker external ID | Migrations break references | Stable logical IDs, separate instance IDs |
| Deleting shared broker using incomplete catalog | Breaks shadow consumers | Reconcile runtime/inventory before deleting |
| No cost allocation | Unknown who consumes shared capacity | Transparent metering and allocation |
| Operators change shared instances silently | Upgrades break consumers | Impact graphs, approvals, staged rollouts |
| Equating broker Ready with consumer Ready | Portal misleads on usability | Per-layer/binding conditions |
| Exposing raw provider admin APIs in self-service | Breaks guardrails, causes lock-in | Platform products + logical APIs |
| No exception process | Shadow infrastructure proliferates | Scoped, owned, audited escape hatches |

## 22. Practice: Designing a Shared Messaging Platform

**Context:** an organization runs a shared production broker serving <code>booking</code>, <code>notification</code>, and <code>reporting</code>. The platform team administers the broker. Booking publishes <code>BookingConfirmed</code> events; notification and reporting consume them. Reporting occasionally replays huge event volumes. The platform wants to publish a <code>Messaging Standard</code> product in the service catalog so developers can create topics and request bindings via self-service.

### 22.1. Task A — Entity Model and Ownership

1. Diagram **PlatformProduct → SharedInstance → LogicalTopic → ResourceBinding → Component/Service**.
2. Specify the accountable owner/operator of the broker, topic owner, each consumer owner, and data owner.
3. Propose stable IDs for the services, topic, instance, and two bindings.
4. Explain why the notification consumer cannot alter topic retention/schema or delete the broker.
5. Describe how to detect and safely handle unregistered consumers.

### 22.2. Task B — Self-Service Contracts

1. Write a logical topic manifest including owner, environment, contract version, classification, and retention intent.
2. Write a binding manifest for notification with <code>consume</code> permission, consumer group, and purpose.
3. Propose permission checks and approvals when reporting asks to read higher-classification data.
4. Define <code>Accepted</code>, <code>Provisioning</code>, and <code>Ready</code> states for a binding.
5. Design an error response when a caller requests cross-tenant access, including error code and next action.

### 22.3. Task C — Operations and Changes

1. Propose quotas/rate limits so reporting replays do not disrupt booking or notification.
2. Design a cost allocation formula splitting fixed and variable costs, stating assumptions.
3. Write an impact assessment for a planned broker version upgrade, identifying all teams to notify.
4. Describe the workflow to revoke notification's binding upon service retirement while keeping the topic alive for reporting.
5. Design a workflow to retire the broker when 30 active logical topics still exist.
6. Define 5 isolation tests and 3 developer experience metrics.

### 22.4. Reference Approach

**Ownership:** the shared broker's owner/operator is platform messaging; logical topic <code>booking-confirmed</code> belongs to team rentals; notification and reporting hold separate consumer bindings. Data owners govern shareable scope, distinct from operators.

**Bindings:** consumers request only <code>consume</code> on authorized topics and environments. The API checks identity, tenant, classification, purpose, quotas, and approvals where required. Controllers apply broker ACLs and verify connectivity before Ready.

**Quotas:** cap replay throughput and connections per consumer; distinguish total broker capacity, per-topic throughput, and per-consumer-group limits. When noisy-neighbor isolation cannot be guaranteed, offer higher classes or dedicated instances.

**Cost:** allocate fixed costs by reservations and variable costs by metered usage; avoid billing the same shared cost redundantly across producer and every consumer without documented rules.

**Change:** broker upgrades query the dependency graph, check for unregistered consumers, validate in staging/canary, notify owners, and prepare rollback plans. Retire shared instances only after every resource and binding is safely transitioned.

**Metrics:** time to usable binding, policy rejection clarity, and support requests per 100 requests make a strong baseline; supplement with noisy-neighbor incidents, orphan bindings, and quota failures as needed.

## 23. Self-Check Questions

**Question 1.** Multiple services share one broker. Can all services be listed as primary owners of the broker?  
**Answer:** No; assign one primary accountable owner/operator for the shared instance while keeping services as consumer/producer owners with scoped permissions.

**Question 2.** Does the platform team operating a database server automatically own the services' data?  
**Answer:** No. Separate infrastructure operators from data owners and intended data use.

**Question 3.** Does knowing a topic's endpoint grant permission to consume it?  
**Answer:** No. Identity, policies, and provider bindings/ACLs must be verified.

**Question 4.** The notification consumer stops using a topic. Should the topic be deleted immediately?  
**Answer:** No. Revoke only notification's binding; the topic may still serve reporting and other consumers.

**Question 5.** Does a Ready broker prove every binding is Ready?  
**Answer:** No. ACLs, identities, networking, or consumer-specific conditions can fail independently.

**Question 6.** Are Kubernetes namespaces alone enough to prevent all noisy-neighbor and data-leak risks?  
**Answer:** No. Combine RBAC, network policies, workload identities, quotas, and proper runtime controls.

**Question 7.** Why separate logical resource IDs from provider instance IDs?  
**Answer:** To keep identities and contracts stable across provider migrations or instance replacements.

**Question 8.** A consumer with consume-only access needs <code>publish</code> permission; should it be granted implicitly?  
**Answer:** No. New permissions must pass policy and approval checks.

**Question 9.** Should broker upgrades be planned using only one team's topic list?  
**Answer:** No. Query the full dependency graph, consumers across all teams, and runtime inventory.

**Question 10.** Do multi-tenant shared resources require separate cost tracking?  
**Answer:** Yes, measure and allocate per published rules without conflating ownership and cost attribution.

**Question 11.** A developer calls the binding API and gets HTTP 202. Do they definitely have connection access yet?  
**Answer:** Not yet. Wait for the operation and observed binding status to confirm provider ACL/identity enforcement.

**Question 12.** Why must cross-environment bindings be restricted?  
**Answer:** Because staging workloads accessing production data violates isolation and compliance policies.

**Question 13.** If a broker migrates from provider A to B, must service IDs and logical topic IDs change?  
**Answer:** No, if logical contracts stay intact; instance mappings and bindings transition under controlled migration.

**Question 14.** A team loses its owner while its logical topic still carries traffic. Can it be deleted automatically?  
**Answer:** No. Find a new owner, maintain fallback support, and manage dependencies through governance workflows.

**Question 15.** Does sharing infrastructure mean data is publicly shared?  
**Answer:** No. Data access requires explicit contracts, classification checks, and scoped authorization.

## 24. Summary and Implementation Direction

**Shared resources must be modeled by layer and by relationship**, never reduced to a flat <code>shared</code> tag. The platform team owns the shared product and infrastructure; service owners own logical resource requirements; producer/data owners govern semantics and data scope; consumer owners manage their workloads and bindings. Every binding needs identity, actions, scope, lifecycle, policy, and observable state.

A sound design unifies **stable IDs**, **layered permissions**, **tenant/environment isolation**, **anti-noisy-neighbor quotas**, **cost allocation**, **dependency graphs**, **change impact assessments**, **reconciliation**, and **guarded deprovisioning**. As a result, developers can self-provision topics, databases, or bindings along golden paths without risking unauthorized edits to shared clusters/brokers, while platform teams can upgrade, monitor, and support infrastructure with clear visibility into every impacted consumer.

When the **service catalog** accurately maps ownership and consumption, **templates** generate properly scoped requests, **self-service APIs** issue controlled bindings, and guardrails are enforced end-to-end at the backend, the IDP goes beyond saving clicks. It becomes a **reliable internal product** capable of governing change, protecting data, allocating costs, and measuring developer experience in multi-team shared environments.
