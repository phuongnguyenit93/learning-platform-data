# Defining Service Packages with Clear Capabilities, Support Levels, and Boundaries

> **Chapter:** Shared Services  
> **Context:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Designing self-service packages as internal products with committed capabilities, applicability scope, support levels, technical limits, and transparent operational responsibilities.  
> **Running Example:** Databases, caches, queues, and object storage provisioned through a service catalog, software templates, and self-service APIs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **platform capability**, **service offering/package**, **tier**, **service instance**, and **tool/provider**.
2. Define a service package around **Jobs to Be Done** and the outcomes users receive, rather than just a list of infrastructure parameters.
3. Describe supported capabilities on **day one** and across the **post-provisioning lifecycle**: create, connect, modify, scale, monitor, recover, and decommission.
4. Tier support levels, distinguishing **permitted to use**, **platform-supported**, **SLO-backed**, and **on the roadmap**.
5. Define boundaries by environment, region, workload, data classification, size, quota, throughput, retention, availability, and lifecycle.
6. Write a self-service contract covering eligibility, inputs, defaults, guardrails, outputs, READY state, errors, idempotency, support routes, and cost.
7. Design the service catalog, templates, and APIs so users pick the right package, understand trade-offs, and do not misinterpret commitment levels.
8. Divide responsibilities across application teams, platform teams, data/SRE teams, and providers.
9. Establish criteria for releasing, upgrading, changing packages, deprecating, and measuring real value metrics.
10. Practice defining PostgreSQL, cache, queue, and object storage packages with service levels suited to dev/test and production needs.

## 1. Why Is a Resource Not Yet a Service Package?

A developer needing a database for an application can spin up an instance in the cloud. Yet after the **Create** button reports success, critical questions remain:

- Can the application connect, using which identity and over which network?
- In which region is the data stored, and is it encrypted, backed up, and restorable?
- What are the limits on resource size, quota, connections, and cost?
- If the database slows down, who is responsible for investigating?
- Can the engine be upgraded, storage expanded, or credentials rotated?
- When no longer used, what must be done so data and bills are not left behind?
- Is this same package allowed for production or sensitive data?

An Internal Developer Platform creates value when it turns those questions into a **product promise with explicit scope and operational procedures**.

If a catalog page merely says "Redis — click to deploy," that is a provisioning function. When the page states "Cache Dev Standard — creates a quota-bound private cache for reproducible data, with identity, binding, metrics, TTL, and a deletion path; no permanent data durability promised," only then can users evaluate whether it fits.

### 1.1. Defining a Service Package

In this lesson, a **service package/offering** is a product unit published by an IDP with:

- **Capabilities and outcomes:** what job the user can accomplish.
- **Audience and scope:** who, which workloads, which environments, and which regions can use it.
- **Operational contract:** supported actions and success criteria.
- **Support level:** quality, support channels, accountability, and lifecycle.
- **Boundaries:** quotas, sizes, features, data policies, permissions, cost.
- **Evidence:** resource status, auditing, observability, readiness checks, and documentation.

A package can rely on an existing managed service or operator underneath. An IDP does not need to rebuild databases, brokers, or object stores to offer a valuable package.

### 1.2. A Concrete Promise Matters More Than a Technology Name

| Insufficient Description | Product-Package Description |
| --- | --- |
| "PostgreSQL available" | "PostgreSQL Dev Standard: dedicated team database, app connection permissions, storage within quota, dev/test environment" |
| "Redis available" | "Cache Dev: stores reproducible data, with TTL/presets and private binding; not intended for durable transaction storage" |
| "Kafka available" | "Event Stream Standard: topic in supported namespace, with publish/consume rights, retention, and lag dashboard" |
| "S3 available" | "Private Object Storage: private bucket, workload permissions, encryption, lifecycle policy, and usage-based cost" |

Technology names remain useful for advanced users, but **capabilities and boundaries** determine whether a package meets the need.

## 2. Separating Capability, Offering, Tier, Instance, and Provider

Conflating five concepts into one makes a service catalog hard to govern.

| Concept | Abstraction Level | Example | Who Cares |
| --- | --- | --- | --- |
| **Capability** | User need to fulfill | Store relational data with transactions | Product/Platform |
| **Offering / package** | Standard package to consume a capability | PostgreSQL Dev Standard | Developer |
| **Tier / class** | Quality, operational, or capacity level | Dev, Production Standard, Production Critical | Developer, SRE, FinOps |
| **Instance** | Provisioned resource for a team/app | orders-db-dev-01 | Application owner, operations |
| **Provider / implementation** | Specialized execution system | Managed PostgreSQL or managed operator | Platform, DB team |

A **capability** can be realized by multiple offerings. An **offering** can have one or more size presets. An **instance** is created from an offering and has its own owner, status, and cost. A **provider** may change over time while offering-level outcomes remain stable within committed bounds.

### 2.1. A Linking Model

~~~mermaid
flowchart TD
    A["Need: store order transactions"] --> B["Capability: relational data store"]
    B --> C["Offering: PostgreSQL Dev Standard"]
    B --> D["Offering: PostgreSQL Production HA"]
    C --> E["Instance: orders-db-dev"]
    D --> F["Instance: orders-db-prod"]
    E --> G["Managed provider / IaC"]
    F --> G
    E --> H["Owner + catalog + billing"]
    F --> H
~~~

The diagram is conceptual; the same provider can back two offerings, yet they **do not necessarily share the same RPO, RTO, backups, on-call, or budget**.

### 2.2. Why Not Turn Every Size into a New Package?

If small, medium, and large share the same support contract and differ only by quota, the three sizes can be **presets** inside one offering. Conversely, if production has different backup mechanisms, HA, sensitive data handling, and support contracts than dev, it warrants a **separate offering/tier** even when both use the same engine.

Pragmatic rules:

- **Significant difference in value or operational responsibility:** consider a separate offering/tier.
- **Differs only by a valid technical parameter:** use a parameter/preset within the package.
- **Differs in approval/risk requirements:** describe a support route or an assisted package.
- **No operational support capacity:** do not advertise it as a supported option.

The goal is **enough packages to decide clearly**—neither so few that they mislead, nor so many that the catalog becomes a raw cloud configuration spreadsheet.

## 3. Starting from Jobs to Be Done and Completion Criteria

Packages should be designed from user jobs, not from a list of provider features.

### 3.1. Four Sample Jobs

**Database:**

> When developing an order service in dev/test, I need a relational data store where I can test migrations and connect via application identity, so I can deploy the service without asking a DBA for manual provisioning.

**Cache:**

> When a frequently read data endpoint becomes slow, I need a private cache with suitable capacity/TTL, so I can reduce latency while keeping a fallback path when the cache is unavailable.

**Queue:**

> When sending emails after order creation, I need a work queue with retries, DLQ, and separate producer/consumer permissions, so I do not slow down HTTP transactions and can handle failed messages.

**Object storage:**

> When the application stores user-uploaded documents, I need a private bucket with encryption, scoped access, and lifecycle rules, so I can manage files without storing blobs inside the transactional database.

### 3.2. Outcomes and Boundaries to Verify

| Job | User Outcome | Scope to State Clearly |
| --- | --- | --- |
| Dev database | Instance with valid connection, right engine/version, owner, and data policies applied | Dev/test, quota, region, backup tier, data types |
| Cache | Reads/writes succeed per contract, with endpoint and metrics | Reproducible data, eviction, size, TTL, network |
| Work queue | Producer publishes and consumer receives per permissions, with retry/DLQ visibility | Retention, payload, ordering, retry, throughput |
| Object storage | Authorized workload uploads/downloads private objects per policy | Region, class, retention, public access, egress |

Completion criteria should describe **real usability**. An API accepting a request or a provider reporting "instance created" is insufficient if networking, identity, and bindings are not working yet.

### 3.3. Where to Discover Demand

Combine:

- Resource request tickets and wait times.
- Interviews with teams running standard workloads and teams outside scope.
- Existing instance counts and cost profiles.
- Incidents related to permissions, connectivity, quotas, backups, DLQs, or object permissions.
- Service catalog metadata: owner, environment, data class.
- Telemetry from workflows and providers.
- Security, SRE, FinOps, and data-obligation needs.

Do not prioritize a package just because a provider has an easy-to-call API. If demand is rare, support costs are high, or data requires specialized controls, an **assisted** path may fit better than broad self-service from the start.

## 4. Three Pillars of a Package: Capabilities, Support, Boundaries

Every package answers three groups of questions.

| Pillar | What Must Be Stated | Missing It Leads To |
| --- | --- | --- |
| **Capability** | What can be created, connected, accessed, scaled, monitored, restored, or deleted? | Users mistakenly assuming unimplemented features exist |
| **Service level** | Who supports it, during what hours, target quality, owner, incidents, maintenance? | Users relying on preview features as production |
| **Limits** | Who can use it, regions/environments, quotas, sizes, throughput, retention, policies, exclusions? | Out-of-scope requests, over-privileging, cost risks |

### 4.1. A Good Package Also States What It Does **Not** Promise

Example:

> "Cache Dev Small supports dev/test applications with reproducible data. The platform provides a private instance, binding, basic monitoring, and a deletion path. The package **does not promise data retention across all failures**, does not support public internet access, and is not intended for critical sessions unless the application has evaluated failure semantics."

Such an exclusion clause does not make the package unattractive; it helps users avoid improper dependencies and reduces incidents.

### 4.2. "Not on the Roadmap" Differs from "Not Allowed"

A production workload needs PostgreSQL while the IDP currently supports only dev/test. That may be **out of offering scope**, which does not mean the organization forbids production PostgreSQL. The portal should point to how to request a production package, another resource process, or an assisted review.

Conversely, requesting to store plaintext secrets in a repository is a **guardrail violation** under policy; it cannot be solved simply by choosing another offering.

## 5. Product Profile Template for a Service Package

A **service offering card** should be concise enough for users to make a decision while linking to the detailed contract and runbooks.

| Required Product Field | Example for PostgreSQL Dev Standard |
| --- | --- |
| ID, name, and version | data-postgres-dev / v1 |
| Value proposition | Transactional SQL database for dev/test applications |
| Target audience | Onboarded application teams |
| Intended jobs | Creating test environments, testing migrations |
| Unsuitable jobs | Critical production workloads |
| Environment / region | Dev/test in published regions |
| Engine/version | Managed version list and support windows |
| Size and capacity | Small/medium presets, storage/quota by tier |
| Data | Synthetic data or permitted classifications |
| Day-1 capabilities | Create, bind, query smoke test, status, monitoring |
| Day-2 | Scale within limits, rotate, backup/restore if tier supports, delete |
| Guardrails | Owner, IAM, private network, encryption, quota, audit |
| READY | Provider available, valid binding, connectivity and policy checks pass |
| SLA/SLO | Explicitly stated if applicable; never inferred from provider |
| Support | Accountable team, hours, channel, and incident route |
| Cost | Allocation mechanism, usage/backup/egress components |
| Lifecycle | Supported/preview/deprecated and upgrade paths |

### 5.1. Internal vs. User-Facing Fields

A package has two faces:

- **Public contract (internal to the org):** what users need to choose and use: outcomes, scope, boundaries, defaults, status, support path, responsibilities.
- **Implementation contract:** provider adapter, IaC module version, network topology, monitoring implementation, rotation mechanics, reconciler, backup jobs.

Do not expose all implementation details onto the form. Yet do not hide facts that affect user decisions such as connection limits, retention, restore capability, or data regions.

### 5.2. Do Not Invent "Fully Managed" Commitments

"Managed" might only mean the provider handles infrastructure, not that the application is relieved of responsibility. For a database:

- The provider may manage compute, underlying patching, and storage.
- The platform team manages IDP workflows, IAM, bindings, and policies.
- The application team may still own schemas, queries, migrations, and data classification.
- The data/SRE team may operate restores, tuning, or incidents by agreement.

Thus, "managed database" is insufficient to describe accountability. An offering **ownership matrix** is required.

## 6. Building a Minimal Package Set Covering Multiple Segments

A typical catalog can start with a small number of packages:

| Group | Candidate Package | Segment | Key Conditions |
| --- | --- | --- | --- |
| Database | PostgreSQL Dev Standard | Dev/test, synthetic data | Storage limit, backup policy, TTL |
| Database | PostgreSQL Production Standard | General production | Backup/restore, SLO, on-call owner |
| Cache | Cache Dev Shared | Dev/test, reproducible data | TTL, eviction, quota, no durability promise |
| Cache | Cache Production Standard | Prod with suitable SLO | Availability, monitoring, failover per contract |
| Queue | Work Queue Standard | Background processing | Retry, DLQ, retention, identity |
| Stream | Event Stream Standard | Multi-consumer/replay | Partitions, ordering, schema, lag |
| Object storage | Private Bucket Dev | Test files/images | Access policy, lifecycle, TTL |
| Object storage | Private Bucket Production | Eligible production data | Data policy, versioning, retention, audit |

This is only a **catalog structure example**, not a recommendation to ship all eight packages immediately. Start from common JTBD, demand levels, and existing operational capability.

### 6.1. Avoiding Package Proliferation

If every combination of engine × version × size × region × environment × support class becomes its own package, the catalog grows huge and hard to maintain.

Separate instead:

- **Offering:** distinct outcomes and operational commitments.
- **Tier:** groupings of quality/reliability/backup requirements meaningful to users.
- **Preset:** allowed size/TTL/throughput choices within a tier.
- **Parameter:** specific values that do not alter the quality contract.
- **Policy:** mandatory boundaries, not a product type.
- **Exception/assisted:** cases needing approval that do not qualify for standard self-service.

Less experienced users need to see "small dev is for testing, no production HA"; advanced users can still open detailed specs before confirming.

### 6.2. Should It Be Shared or Dedicated?

A shared package may share a cluster, broker, cache, or account across multiple teams. A dedicated package may create tenant-isolated resources.

| Factor | Shared | Dedicated |
| --- | --- | --- |
| Utilization efficiency | Often utilizes resources well | May require dedicated capacity |
| Isolation | Needs strict tenant isolation and quotas | Clearer isolation at certain layers |
| Blast radius | Shared incidents can affect multiple tenants | Can be bounded per instance |
| Fixed cost | Spread broadly | Often higher |
| Permissions and data | Must be tested in detail | Still requires IAM and policies |
| Support/changes | Shared maintenance schedule | Can be separate per contract |

Do not assert that shared is always cheap or dedicated is always safe; cost structure and isolation depend on provider, configuration, and workload. Tenant isolation must be tested when supporting multiple teams.

## 7. Tiering Support Levels with Accurate Semantics

Two axes must be separated:

1. **Product lifecycle/availability:** experimental, preview, supported, deprecated, retired.
2. **Service tier/quality:** dev, standard production, critical production, or another suitable taxonomy.

A package can be in **preview** even if it uses a strong provider. A package **supported** for dev does not automatically carry production quality.

### 7.1. Product Lifecycle States

| State | Promise to Users | What Must Be Recorded |
| --- | --- | --- |
| **Discovery** | No usable feature yet | Team is studying demand, no commitment |
| **Experimental** | Limited trial possible, API stability not guaranteed | Audience, data, deletion method |
| **Preview/Beta** | Pilot users onboard, subject to change | Scope, risks, feedback channel |
| **Supported** | Has contract, runbook, owner, support, and scoped operations | SLIs/SLOs or support targets if published |
| **Deprecated** | Transition window active, new creation discouraged | Dates/milestones, migration, accountability |
| **Retired** | No new creation and support ended as planned | Handling remaining consumers/resources |

The **supported** state must be backed by operational readiness, not merely a successful instance-creation demo.

### 7.2. Quality Tiering as a Promise

| Dimension | Dev/Experiment | Production Standard | Production Critical |
| --- | --- | --- | --- |
| Purpose | Development and testing | Production workloads in scope | Workloads with strict requirements, if org has capacity |
| Availability | No default HA | Measured target and suitable architecture | Tested failover and higher protection per contract |
| Backup | Per data tier, may be limited | Clear backup/restore and retention | RPO/RTO/DR per drill results |
| Support | Usually business hours | Per severity/incident contract | Higher escalation/on-call if committed |
| Data | Synthetic/permitted data | Classified production data | Additional classification and governance |
| Change | May be faster, risk-bounded | Maintenance and version notices | Tighter risk-based change control |
| Cost | Small presets, suitable TTL | Based on workload and SLO | Higher protection cost can be substantial |

Do not slap an SLO like "99.99%" onto a critical package just because the name sounds serious. Architecture, staffing, testing, and actual measurement must exist before publishing specific numbers.

### 7.3. Standard, Assisted, and Out-of-Scope

Alongside quality, there are three delivery paths:

- **Standard self-service:** eligible and within quota, executed automatically via API/templates.
- **Assisted:** feasible, but requires separate review of data, capacity, permissions, or operations.
- **Out of scope:** not yet supported by the platform; provide alternatives and an intake path.

For example, a team requests a production database with cross-region recovery while the current package supports only a single region. This may be an assisted/new-offering path rather than silently using the standard tier and promising an unachievable RTO.

## 8. Day-1 Capabilities and Day-2 Operations Must Be Separated

A package that supports only **create** without scale/restore/delete paths creates long-term burden for both developers and the platform team.

### 8.1. Lifecycle Map

| Stage | Expected Actions | Must Be in Contract |
| --- | --- | --- |
| **Discover** | Find, compare, and pick the right package | Scope, exclusions, cost, support |
| **Request** | Declare intent and owner | Eligibility, inputs, defaults, approvals |
| **Provision** | Create resource per policy | Async status, idempotency, quotas |
| **Bind** | Grant permissions and configure workload | Identity, secret ref, network, endpoint |
| **Verify READY** | Confirm service is usable | Probes/health, audits, output refs |
| **Operate** | Monitor, alert, troubleshoot | SLIs, dashboards, runbooks, support |
| **Modify** | Scale, rotate, upgrade, change applicable policies | APIs, limits, timing, and consequences |
| **Recover** | Backup, restore, failover, replay if supported | RPO/RTO or explicit behavior |
| **Deprovision** | Reclaim and handle data | Permissions, retention, backups, audits |
| **Retire package** | Migration/deprecation | Versions, owner, deadlines |

### 8.2. Unsupported Capabilities Must Be Published

Example:

> Package **PostgreSQL Dev Standard v1** supports create, connect, query, basic monitoring, preset size scaling, and TTL-based deletion. **Point-in-Time Recovery** is not included in the package; if testing requires restoring to an exact point in time, another tier/path with an appropriate contract must be chosen.

Saying "managed by cloud" does not replace an action list. A managed service may support PITR at the provider level while the IDP has not yet provided permissions, procedures, and support for users to perform it themselves.

### 8.3. Support Level per Action

For each API/action, state:

| Action | Permissions/Conditions | Status | Owner |
| --- | --- | --- | --- |
| Create | Onboarded team, sufficient quota, valid data class | PENDING → READY/FAILED | Platform workflow |
| Scale | Supported presets only, within quota | UPDATING → READY/FAILED | Platform + provider |
| Rotate | Compatible workload identity and consumers | ROTATING → READY | Identity/service owner |
| Restore | Backup available, valid scope/approval | RESTORING → READY/FAILED | Data/SRE per tier |
| Delete | Owner, retention, legal hold, and dependencies resolved | DELETING → DELETED | Platform + app owner |

Do not let the **Delete** button operate on production data under the same simple rules used to delete a test cache.

## 9. Input Contract: Ask Only What Users Should Decide

A backing-service provisioning form can easily become a clone of the cloud console screen. This pushes technical decision-making burden onto developers and erodes IDP value.

### 9.1. Input Categories

| Group | Examples | Principle |
| --- | --- | --- |
| Identity/ownership | serviceId, ownerTeam | Pull from trusted source whenever possible |
| Intent | offeringId, workloadKind, purpose | Tied to the job, not provider APIs |
| Environment/data | dev/test/prod, dataClass | Triggers properly scoped policies |
| Capacity | sizePreset, storageBudget, throughputClass | Choose from approved presets |
| Lifecycle | expiration, retentionTier | Matches environment and data |
| Placement | region, networkProfile | Only supported regions/profiles |
| Binding | workloadIdentity, consumerService | Least privilege and clear connection |
| Exception | reason, approver, expiry when needed | Distinct path from valid overrides |

### 9.2. Mandatory Standards Differ from Recommended Defaults

Example object storage package:

- **Mandatory:** private access per data policy, valid owner, encryption, allowed region, auditing, within entitlement.
- **Default:** standard storage class, test-data lifecycle, versioning per preset.
- **Supported alternatives:** different storage tier, different retention within limits and data requirements.
- **Assisted:** controlled public delivery request, regulated data, or cross-region.
- **Out of scope:** unoperated features without a support owner.

A user changing a valid default does not need to "request a security exception." Conversely, wanting to exceed a mandatory boundary must follow policy and may be rejected outright.

### 9.3. Proper Processing Order

~~~text
request
  -> authenticate actor
  -> find versioned offering
  -> check eligibility, owner, scope
  -> resolve missing values from defaults
  -> validate effective configuration
  -> evaluate mandatory policies and quota
  -> record audit + policy version
  -> start provisioning workflow
  -> reconcile provider state
  -> create binding and verify readiness
  -> return READY or actionable failure
~~~

Portal input validation catches errors early; **security decisions** must be enforced server-side/provider-side because clients can be bypassed.

## 10. Output Contract and READY Conditions

A package should not be called ready if the resource was just created while the workload still lacks permissions or a network route.

### 10.1. READY by Service Type

| Package | Basic READY Evidence | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| PostgreSQL | Healthy instance/provider, private endpoint, workload permissions, TLS/binding, permitted probe | Optimal business queries, app migrations complete |
| Cache | Private endpoint, identity, scoped read/write probe, metrics | Application data is never stale |
| Work Queue | Queue exists, producer/consumer permissions, safe send/receive test | Business side effects are exactly-once |
| Event Stream | Topic, ACLs, scoped schema/partitions, producer/consumer test | App solves all ordering and replay issues automatically |
| Object Storage | Bucket in right region, private policy, encryption, scoped read/write test | File contents are safe or satisfy app-specific obligations |

Probes must avoid mutating business data or producing messages that production consumers mistakenly process. Use safe test resources/namespaces with cleanup.

### 10.2. Request Acceptance Differs from Completion

A self-service API might return:

~~~http
POST /v1/service-instances
Idempotency-Key: orders-postgres-dev-001
Content-Type: application/json

{
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "sizePreset": "small",
  "dataClassification": "test"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-204
Content-Type: application/json

{
  "requestId": "req-204",
  "state": "PENDING",
  "statusUrl": "/v1/requests/req-204"
}
~~~

This is a **hypothetical API for learning design**, not an off-the-shelf product API. HTTP 202 means the request was accepted, not that the instance is connectable.

### 10.3. READY Records Do Not Contain Secrets

~~~json
{
  "requestId": "req-204",
  "state": "READY",
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "instanceId": "db-orders-dev-01",
  "ownerTeam": "team-orders",
  "connection": {
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secret-manager/team-orders/db-orders-dev-01",
    "identityReference": "workload/team-orders/order-api",
    "tlsRequired": true
  },
  "operations": {
    "dashboardUrl": "https://observe.example.org/db-orders-dev-01",
    "documentationUrl": "https://docs.example.org/data/postgresql-dev",
    "supportRoute": "platform-data-help"
  }
}
~~~

Do not return passwords or plaintext tokens in the API. References and metadata must also be access-controlled by actor and scope.

## 11. Support Boundaries by Workload, Data, and Environment

A package must clearly state **coverage** and **exclusions** to avoid setting false expectations.

| Dimension | Questions and Example Choices |
| --- | --- |
| Audience | Which teams are eligible? Are there pilot groups? |
| Runtime/client | Java, Node, Python; which drivers/protocols/versions are tested? |
| Workload kind | Stateless HTTP, worker, batch, stateful, streaming? |
| Environment | Do dev/test, staging, and production share the same contract? |
| Data classification | Synthetic, internal, sensitive, regulated? |
| Region | Which regions are permitted by data policy and network? |
| Network | Private endpoints, VPC/cluster segmentation, cross-network access? |
| Resource dimensions | Size, storage, throughput, partitions, connection limits? |
| Availability | HA/failover or single instance only? |
| Retention | Over what range are data/messages/objects retained? |
| Recovery | Are backup/restore/PITR and RPO/RTO supported? |
| Version | Which engines, SDKs, APIs, templates, and policy bundles? |
| Maintenance | Maintenance windows, possible interruptions, and published schedules? |
| Lifecycle | Are resize, rotate, migrate, restore, and delete permitted? |

A package lacking **data-class** boundaries is easily used for inappropriate data. Yet do not merely ask the user to pick "non-sensitive" as sufficient proof; apply classification sources and controls aligned with organizational obligations.

### 11.1. Quotas Are Not Guaranteed Performance

A quota is a permitted usage cap, not a promise that the workload will hit a specific latency/throughput. For example:

- Allowing up to 20 GB of storage does not mean every query is fast.
- Allowing 100 connections does not prove the database will serve 100 heavy concurrent queries.
- Allowing 1,000 messages/second does not guarantee consumers keep up if side effects are slow.
- A high-capacity bucket does not promise per-app request latency in every region.

If a **performance envelope** is published, specify workload type, benchmark, conditions, and guarantee level. Do not copy a provider's marketing numbers into a package SLO without testing network and application-binding impacts.

## 12. Support Contract: Who Helps, When, and How Far?

In self-service, "supported" means more than "documented." A supported package needs an accountable owner and an actionable incident path.

### 12.1. Minimum Information

| Component | Example Description |
| --- | --- |
| Support owner | Platform Data Team; contact path in catalog |
| Support hours | Business hours for dev/test; separate on-call if production contract exists |
| How-to | Docs, FAQ, office hours, or help channel |
| Operational incident | Incident route, priority levels, status page |
| Request response | Ticket/triage acknowledgment time per support rules |
| Recovery handling | Who performs restores and confirms data usability |
| Maintenance | Who announces patches/upgrades, who coordinates apps |
| Escalation | Route to DB/SRE/provider, conditions to raise severity |
| Out-of-scope | Suggest another offering or assisted review |
| Version EOL | When and how to migrate off old packages/engines |

### 12.2. SLI, SLO, SLA, and Support Targets

- **SLI (Service Level Indicator):** measurement, e.g., percentage of in-scope provisioning requests that succeed.
- **SLO (Service Level Objective):** target with a measurement window, e.g., most valid requests reach READY within a published time.
- **SLA (Service Level Agreement):** formal agreement with obligations; not automatically synonymous with SLO.
- **Support response target:** initial response/triage time, not resolution time or feature delivery time.
- **RPO/RTO:** data loss and recovery time targets, distinct from uptime SLAs and new-provisioning time.

Here **RPO (Recovery Point Objective)** is maximum acceptable data loss, typically expressed as time since the last recovery point; **RTO (Recovery Time Objective)** is the target maximum time to restore service after disruption. These are **targets that must be tested**, not automatically guaranteed merely by enabling backups or using a managed service.

**Illustrative** writing example:

> "For PostgreSQL Dev Standard, the indicator is the percentage of valid requests within quota and published scope reaching READY within 30 minutes, measured over a 28-day window. Pilot target is 95%. Support is during business hours; data recovery is strictly within the published backup policy, with no production RPO/RTO commitment."

This is a self-set target example, **not a mandatory SLO or a validated number for any specific platform**. What matters is defining the denominator, valid exclusions, measurement source, and action when an SLO is missed.

### 12.3. Provider Uptime Targets Differ from Offering Outcomes

A managed database can be healthy while an application cannot connect due to an incorrect identity binding. In that case, the user experience fails despite green infrastructure metrics.

Separate:

1. **Provisioning SLI:** eligible requests reach READY with usable bindings.
2. **Managed service SLI:** resource/provider health meets commitment.
3. **Application SLI:** app business functions relying on the resource operate properly.

A platform team should not claim the entire application SLA as its own responsibility just for provisioning the database. Nor should it shirk responsibility for broken bindings or misconfigured policies preventing apps from using the service.

### 12.4. Distinguishing Response from Resolution

Hypothetical support table:

| Type | Entry Point | Initial Response | Expected Outcome |
| --- | --- | --- | --- |
| How-to questions | Docs/help channel | Business hours per policy | Guidance or doc update |
| Provisioning API error | Ticket with requestId | Triaged by severity | Fix or clear workaround |
| Production incident | On-call/status page if package supports | Per severity contract | Restoration and updates |
| Restore request | Authorized workflow and data review | Verify scope/approval | Restore per tier/capability |
| Out-of-scope need | Product intake | Acknowledge/review on cadence | Prioritization decision, no delivery date promise |

Do not write "will resolve in 4 hours" if the organization can truly only **respond** in 4 hours. The two commitments carry different costs and expectations.

## 13. Recovery Support Levels and Data Characteristics

Backing services cannot be defined solely by CPU/RAM. Each type has unique storage or data-transport properties affecting support levels.

### 13.1. Databases

Choices that change tiers:

- Single instance vs. HA, read replicas, or failover.
- Backup presence, frequency, retention, and location.
- Whether PITR is supported via platform workflow or provider-only.
- Restore to new instance vs. overwrite; who approves.
- Engine versions, maintenance, upgrades, and rollbacks.
- Storage growth, connection limits, read/write performance envelope.
- RPO/RTO, restore drills, and verification proof.

**Backup enabled** does not prove restore succeeds. A production package promising recoverability should have restore drills and an accountable person, not just an enabled checkbox.

### 13.2. Caches

Specify clearly:

- Can cached data **be lost or evicted**?
- Does the cache have persistence or replication per tier, and where are those properties limited?
- TTL, eviction, memory quota, hit/miss metrics.
- On cache failover, must the app handle cache misses/fallback?
- May the cache be used as a session store or lock, and under what conditions?

Do not call a cache a "durable database" if the offering lacks matching guarantees. A cache for speeding up reads differs from a store holding critical order state.

### 13.3. Queues and Event Streams

Specify clearly:

- Work queue, pub/sub, or stream/replay model.
- Ordering unit: whole queue, group/partition, or unguaranteed.
- Delivery semantics per provider/tier, duplicates/retries.
- Ack/visibility timeout, DLQ, and replay permissions.
- Retention, payload size, throughput, partition quota.
- Schema compatibility and producer/consumer ownership.

**Exactly-once** is an easily misunderstood promise. A provider may have once-only mechanics within a technical boundary, yet that does not automatically ensure business side effects (sending email, charging payment) occur strictly once. Consumers still need idempotency and suitable data design.

### 13.4. Object Storage

Specify clearly:

- Private/public policy and scoped identity.
- Region, encryption, and key management.
- Versioning, retention, lifecycle, delete protection/legal hold.
- Storage tier, request/retrieval, and egress cost.
- Latency, throughput, consistency per provider.
- Permissions to generate presigned URLs, duration limits, and action scope.

A **Private Bucket package** does not promise every file is safe. Application teams must still validate uploads, business authorization, and data deletion/retention obligations.

## 14. A Comparison Matrix for the Four Package Types

To help users decide, a short comparison can appear directly in the catalog.

| Dimension | Relational DB | Cache | Work Queue / Stream | Object Storage |
| --- | --- | --- | --- | --- |
| Data type | Schema-bound records, transactions | Fast-access key/value | Asynchronous messages/events | Files/blobs/objects |
| Primary need | Store business state | Speed up access | Decoupling, background work, replay if supported | Store and access objects |
| Can data be lost? | Usually no, per durability tier | Must usually design for loss on eviction | Depends on ack/retention/delivery contract | Per durability, lifecycle, and policy |
| Quality to watch | Backups, RPO/RTO, connections | Misses, eviction, memory, availability | Lag, DLQ, retries, ordering, retention | Access, retention, egress, lifecycle |
| Key guardrails | IAM, network, secrets, backups | Network, credentials, quotas | Publish/consume ACLs, retention, DLQ | Private access, encryption, scoped IAM |
| App responsibility | Schema/queries/migrations | Invalidation/fallback | Idempotent handlers/schema | File contents/business permissions |
| Out-of-scope example | Critical prod when package is dev-only | Data requiring ledger-like durability | Cross-system atomic side effects without patterns | SQL joins and multi-record transactions |

Do not use this table as a universal claim that a given technology always fits every context. Each provider/engine/tier has specific properties requiring detailed documentation.

## 15. Specifying a Versionable Service Package

A package specification should be structured enough to share across the catalog page, portal form, documentation, and self-service API. However, **do not treat YAML as the entire contract**: fields must still tie to owners, rules, docs, real operations, and tests.

### 15.1. Example: PostgreSQL Dev Standard

~~~yaml
# Illustrative schema: not a mandatory schema for any specific IDP.
apiVersion: developer.example.org/v1
kind: PlatformServiceOffering
metadata:
  id: postgresql-dev-standard
  displayName: PostgreSQL Dev Standard
  version: "1.2"
  ownerTeam: platform-data
  lifecycleState: supported
spec:
  valueProposition: >
    Provides private PostgreSQL databases for dev/test applications,
    with clear identity, binding, status, metrics, and lifecycle.
  audience:
    - onboarded-application-teams
  intendedJobs:
    - develop-sql-backed-service
    - test-database-migrations
  scope:
    environments: [dev, test]
    regions: [approved-dev-region]
    workloads: [http-service, worker, batch]
    allowedDataClasses: [synthetic, approved-test-data]
    excluded:
      - production-critical
      - regulated-sensitive-data
      - cross-region-recovery
  capabilities:
    create: self-service
    bind: self-service
    getStatus: self-service
    resize: self-service-within-presets
    rotateCredentials: supported-with-procedure
    backup: per-tier-policy
    restore: assisted
    delete: self-service-with-confirmation
  parameters:
    engineVersion:
      allowed: ["supported-major-A", "supported-major-B"]
      default: "supported-major-B"
    sizePreset:
      allowed: [small, medium]
      default: small
    storageGb:
      min: 5
      max: 50
      default: 10
    expirationDays:
      min: 1
      max: 30
      default: 14
  guardrails:
    mandatory:
      - owner-must-exist
      - entitlement-for-environment
      - private-network-only
      - approved-data-class
      - least-privilege-identity
      - resource-quota
      - encryption-at-rest
      - audit
  readyContract:
    checks:
      - provider-available
      - application-identity-bound
      - network-access-validated
      - encrypted-connection-verified
      - catalog-instance-registered
    outputReferences:
      - instanceId
      - endpointReference
      - credentialReference
      - dashboardUrl
  reliability:
    provisioningObjectiveRef: slos/postgres-dev-provision
    backupPolicyRef: backup-policies/postgres-dev
    productionSloOffered: false
  support:
    channel: platform-data-help
    hours: business-hours
    incidentRoute: platform-incident-router
    operationsRunbook: https://docs.example.org/data/postgres-dev
  cost:
    billingModel: chargeback-by-owner-and-usage
    quotaPolicyRef: quota-policies/dev-database
  lifecycle:
    deprovision: supported
    defaultTtlDays: 14
    migrationGuide: https://docs.example.org/data/postgres-migration
~~~

The hypothetical engine/version names here illustrate **format and accountability**, not which PostgreSQL versions an organization supports. Real implementations must use version lists backed by maintenance, testing, and EOL evidence rather than placeholder strings.

### 15.2. Testing Whether the Contract Is Actionable

After reading the YAML, try asking:

- Can you tell **who is eligible** to click Create?
- Is a production application clearly blocked before submitting a request?
- If a user picks 75 GB storage, does the error explain the 50 GB limit and alternatives?
- Is it clear that **restore is assisted**, not a self-service API?
- Is there a way to tell an instance is READY without using admin credentials?
- When TTL expires, who is notified and who authorizes data deletion?
- Is it clear how cost is shown and how to reach support?
- When an engine version is removed from the list, how are existing consumers handled?

If these cannot be answered, enrich the contract or documentation rather than adding arbitrary metadata.

### 15.3. One Package Can Be Implemented by Multiple Systems

The product contract need not expose vendor details. For instance, a dev database package might use different managed services or operators by region, provided:

- Both satisfy the published scope and guardrails.
- READY state is checked equivalently.
- Backup, restore, versioning, and support behaviors are never promised beyond the weaker implementation.
- Swapping providers does not unexpectedly alter consumer endpoints, permissions, or behavior.
- Migration, observability, and recovery mechanisms exist if compatibility breaks.

**Usage-outcome abstraction** is better than an abstraction that hides real differences in consistency, durability, RPO/RTO, or IAM.

## 16. Designing the Service Catalog So Users Pick the Right Package

The service catalog is the surface for discovering, comparing, and acting on offerings—not just a page of icons.

### 16.1. Package Summary Page

A catalog card can display:

| Key Information | Example |
| --- | --- |
| Name and status | PostgreSQL Dev Standard — Supported |
| Purpose | SQL database for dev/test |
| Where usable | Dev/test, approved dev region |
| Suitable data | Approved synthetic/test data |
| Provisioning time/method | Created via self-service API; asynchronous status |
| Backup/restore | Per dev policy; assisted restore |
| Support level | Business hours; incident route per policy |
| Cost | Based on storage/compute/backup, owner-attributed |
| Prominent limits | Not for critical production |
| Actions | View details, create instance, view my instances |

Do not put a **Create Production** button on a dev offering and only explain the limitation on the last step of the form. Users need to know early to avoid planning mistakes.

### 16.2. "Compare Packages" Must Highlight Meaningful Differences

Example comparison table between two database tiers:

| Question | Dev Standard | Production Standard |
| --- | --- | --- |
| Auto-provisioned? | Yes, with permissions and quota | Conditional, per policy |
| Data class | Synthetic/test data | Evaluated production classifications |
| HA | Not committed by default | Per verified architecture |
| Backup | Dev policy, restore may be assisted | Retention/PITR per contract |
| On-call | Business-hours support | Per published incident/support contract |
| Lifetime | Recommended TTL | Matches business lifecycle |
| Cost | Optimized small and easy to clean up | May be higher for HA/backup |
| Right choice when | Development, testing | Production accountability is established |

The above is a **structural example**. Do not attach the Production Standard label until ownership, support, restore capability, and observability are adequate.

### 16.3. User Path When a Request Does Not Fit

If a user requests a production database with cross-region recovery while the current offering supports only one region:

1. Show "Out of scope for this package" and the specific reason.
2. Link to another offering if one exists.
3. If none exists, route to **assisted request/product intake** with a problem-oriented form.
4. Ask the user to describe RPO/RTO, data, usage rate, frequency, and owner.
5. Send to the owner for review; do not label it a policy violation.
6. Communicate the decision and review cadence; do not promise a release date until committed.

If a configuration genuinely violates a mandatory policy, the message must differ: policy ID, violated condition, remediation steps, and exception path if permitted.

## 17. Integrating Packages into Templates, CLI, and Self-Service APIs

A service package may be invoked from the portal, CLI, or automation. Maintain **one server-side contract** so surfaces do not have differing permissions and limits.

### 17.1. A Simple Flow

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Portal / CLI
    participant API as IDP API
    participant Policy as IAM / Policy / Quota
    participant Flow as Workflow + IaC
    participant Data as Managed Data Provider
    participant Catalog as Service Catalog
    Dev->>Portal: Choose offering + preset
    Portal->>API: Submit request + idempotency key
    API->>Policy: Check scope, entitlement, quota
    alt Invalid
        Policy-->>API: DENY + reason
        API-->>Portal: Error and remediation
    else Valid
        Policy-->>API: ALLOW
        API-->>Portal: 202 + requestId
        API->>Flow: Provision and binding
        Flow->>Data: Create resource per offering
        Data-->>Flow: Resource state / reference
        Flow->>Flow: Verify binding + READY
        Flow->>Catalog: Record instance, owner, links
        Flow-->>API: READY or FAILED
        API-->>Portal: Result + refs + support
    end
~~~

**Do not treat catalog entries or workflow state as the sole source of truth for actual resources.** References and reconciliation with the provider are needed.

### 17.2. A Useful User-Facing Status Contract

| State | Meaning | What Users See |
| --- | --- | --- |
| PENDING | Request accepted | Request ID, where to track |
| VALIDATING | Evaluating permissions, policy, quota | Errors if ineligible |
| PROVISIONING | Creating resources | Evidence-backed steps and progress |
| BINDING | Configuring permissions and connectivity | Appropriate identity/network/secret refs |
| READY | Completion criteria met | Instance ref and usage guidance |
| FAILED | A step failed | Error code, step, retry/cleanup |
| DEGRADED | Resource exists but service degraded | Alerts, runbooks, and support |
| UPDATING | Scaling, rotating, or upgrading | Active operation and risks |
| DELETING | Decommissioning in a controlled way | Data impact and progress |
| DELETED | Reclaimed per policy | Appropriate audit and retention metadata |

Providers have their own states; the IDP should map them clearly without pretending all systems share identical semantics.

### 17.3. Idempotency and Partial Failure

A database creation request can time out after the provider already succeeded. If the client retries, the workflow must:

- Verify the idempotency key and associated payload/actor.
- Look up the durable request-resource mapping.
- Reconcile with the provider before deciding to create anew.
- Resume unfinished binding or catalog steps if safe.
- Never auto-delete a database holding data because a post-provisioning step failed.
- Return FAILED/PARTIAL state with resource refs and permitted remediation steps.

**One Create click can incur real cost and state.** That is why retry, timeout, cleanup, and audit contracts must be designed prior to launch.

### 17.4. Actionable Error Example

~~~json
{
  "requestId": "req-204",
  "state": "FAILED",
  "failedStep": "quota-validation",
  "error": {
    "code": "STORAGE_QUOTA_EXCEEDED",
    "policyReference": "quota-policies/dev-database",
    "message": "Requested storage exceeds remaining team quota",
    "remediation": "Choose a smaller preset or submit a quota increase request",
    "retryable": false
  },
  "supportRoute": "platform-data-help"
}
~~~

A quota error should not be returned as "500 Internal Server Error," forcing users to contact operations engineers to learn they need a smaller preset. Conversely, provider errors or unverifiable states must not be disguised as user errors merely to keep backend success metrics looking good.

## 18. Guardrails and Protection Policies Attached to Packages

Self-service packages can grant access to data, billable resources, and network paths. Guardrails must not exist only in the UI.

### 18.1. Risk and Control Matrix

| Risk | Control | Trusted Enforcement Point |
| --- | --- | --- |
| Creating resources for another team | Authn/Authz/owner verification | IDP API + provider IAM |
| Exceeding quota/budget | Quota policy, approvals, rate limits | API, IaC, provider, and billing checks |
| Database/bucket exposed to internet | Network profile/private access policy | Provider/network policy, admission |
| Leaked secrets | Secret manager, workload identity, log redaction | Identity/secret service, CI/CD, runtime |
| Sensitive data in wrong region | Data class and allowed-region policy | API + provider placement |
| Ownerless resources | Owner in registry, labels, catalog refs | API + reconcile/inventory |
| Misconfigured backup/retention | Data-tier policy, retention, and restore procedures | Provider, backup controller |
| Unintended data deletion | Delete protection, confirmations, approvals | API + provider lifecycle |
| Unprocessed queue messages | DLQ/lag alerts, consumer ownership | Broker/monitoring |
| Expired TTL still accruing charges | Expiry policy + reconcile/notifications | Lifecycle controller + cost review |

### 18.2. Mandatory Conditions and Default Choices

**Mandatory conditions** may include private networking, least privilege, encryption, valid owner, data class, quota, and auditing per policy.

**Recommended defaults** may include small size, suitable default region, adjustable storage/TTL, dashboard presets, and retention within supported bounds.

If a user chooses medium within quota, that is a valid override. If they request disabling auditing when policy mandates it, that is a violation. If they want a region not yet supported by the offering without violating org rules, that may be out-of-scope rather than a security exception.

### 18.3. Time-Bound Exception Model

Cases requiring limit overrides must specify:

- Affected policy or quota.
- Business rationale/technical feasibility.
- Accountable team and workload.
- Relevant environment, data type, region, and resource.
- Approval authority and risk assessment.
- Compensating controls, expiration, and review process.
- Auditing and revocation path upon expiration.

**Not every policy allows exceptions.** A package that "helps users self-serve" does not mean every constraint can be bypassed with a ticket.

## 19. Capacity, Quota, Throughput, and Contract Limits

Limits must be presented in **units users understand** and aligned with enforcement points.

### 19.1. Four Distinct Limit Groups

1. **Input constraints:** name, preset, engine version, region, retention, data class.
2. **Entitlement/quota:** how many instances, capacity, or message rate a team may create.
3. **Provider capacity:** whether actual resources are available to fulfill requests in the period.
4. **Service performance envelope:** measured latency/throughput boundaries or quality levels with evidence.

For example:

- A package allowing up to 50 GB database storage is an **input/quota limit**.
- A provider might temporarily lack capacity in a region even when the request is within quota.
- 50 GB of storage does not mean every query finishes in 5 ms.
- A queue package allowing many messages/sec does not prove consumers will keep up if the app calls a slow external API.

### 19.2. Hard Limits, Soft Limits, and Support Escalation

| Type | Behavior | Expected Experience |
| --- | --- | --- |
| **Hard limit** | Cannot be exceeded due to policy, provider, or scope | Clear rejection explaining alternatives |
| **Soft limit / increasable quota** | Additional capacity can be requested upon review | Show usage and quota increase form |
| **Recommended default** | Initial value that can be changed | Allow selecting other valid presets |
| **Capacity unavailable** | Provider cannot currently fulfill despite valid request | Retry/backoff, status, and support path |
| **Unsupported size class** | No contract exists for this configuration | Another offering or assisted review |

Do not return "quota exceeded" when the true cause is "provider unavailable"; they require different actions.

### 19.3. Limits Need Defined Measurement and Enforcement Points

A package should publish:

- Quota calculation rules per team or billing account.
- Calculation window: instantaneous, monthly, burst, or existing resources.
- Units: GB, GiB, requests/sec, instance count, partitions, connections.
- Behavior upon hitting limits: reject, throttle, scale, alert, or require approval.
- How to view remaining quota, updates, and measurement lag.
- Tier-upgrade path and cost impact.

If two teams share a broker, policies must ensure one tenant cannot exhaust another tenant's capacity beyond published constraints.

## 20. Pricing and TCO Must Reflect the Package Lifecycle

Backing services incur cost not only at creation but throughout maintenance.

| Cost Category | Database | Cache | Queue/Stream | Object Storage |
| --- | --- | --- | --- | --- |
| Compute/capacity | Engine instances, replicas | Nodes/memory | Brokers, partitions/throughput | Storage classes/requests |
| Data storage | Storage, logs, backups | Persistence where applicable | Message retention | Object bytes, old versions |
| Network | Cross-zone/region, egress | Network traffic | Message transfer | Downloads/egress |
| Reliability | HA, backups, DR | Replicas/failover | Redundancy/retention | Replication/versioning |
| Operations | Upgrades, tuning, restores | Eviction/tuning | Lag/DLQ, replay | Lifecycle/audits |
| IDP layer | API/workflows, IAM, catalog | Same | Same | Same |

### 20.1. Defining a Cost Envelope

An offering can show users:

- **Estimated monthly cost** by preset and usage assumptions.
- **Variable costs** that can grow with requests, data, egress, or retained backups.
- **Cost payer:** team, cost center, or platform budget.
- **Quotas/alerts** when approaching budgets.
- **Lifecycle impact:** stopping resources, deletion, backup retention, TTL, and tier migration.

Never assert a fixed price if the provider bills dynamically by usage. Use ranges, assumptions, and links to trusted cost sources.

### 20.2. Calculation Example to Avoid Misunderstanding

Assume:

- There are 10 dev databases, each costing **12 currency units/30 days** when present for the full period.
- Each database is actually needed for only 10 days.
- Costs are assumed linear with time, with no minimum fees or retained backups.

Without cleanup:

\[
C_{\text{full}}=10\times12=120
\]

With deletion after 10 days:

\[
C_{\text{ttl}}=10\times12\times10/30=40
\]

The hypothetical difference is **80 currency units**.

The example shows the value of lifecycle management. Real costs may be non-linear, with lingering backups, networking, or post-deletion storage; claim real savings only after reconciling corresponding billing data.

### 20.3. TCO of the Package Itself

Beyond provider bills, the platform pays for:

- Contract design, security, IaC/API integration.
- Testing and maintaining templates/SDKs.
- Alerts, runbooks, support, on-call, incidents.
- Version upgrades, rotations, backup/restore drills.
- Migrations, deprecation, and cleanup.
- Data governance, auditing, telemetry storage.
- Managing exceptions.

A package with only a handful of users yet requiring complex production on-call may not suit standard self-service. An assisted path or partnering with a specialist team may make more sense.

## 21. Responsibility Matrix for a Service Package

"We use a managed service" does not answer who is accountable when an application cannot connect, data cannot be restored, or messages are duplicated.

| Activity | Platform Team | Application Team | Data/SRE/Provider |
| --- | --- | --- | --- |
| Package contract & docs | Defines scope, API, support, versions | Contributes JTBD feedback | Reviews risk/operations |
| Provision & binding | Workflows, guardrails, status, IAM mapping | Picks valid config, owner | Backend provisioning/provider |
| Database schema/queries | Guides, SDKs/templates if committed | Designs schemas, migrations, queries, data | DBA support per contract |
| Cache invalidation | Presets, monitoring, engine availability | Business TTL, fallback, key strategy | Cache engine/infra health |
| Queue consumers | Queue ACLs, DLQ/metrics, retry presets | Idempotency, ack, handlers, side effects | Broker health/capacity |
| Object contents | Bucket policies, encryption/lifecycle controls | Contents, file validation, business authz | Durability/provider operations |
| Backup & restore | Publishes tiers, workflows, audits | Picks right tier, verifies restored data | Executes/operates restores per ownership |
| Credential rotation | Bindings, secret refs, policies | Client reconnect and appropriate rollout | IAM/secret provider |
| Incidents | Triages IDP portion and communications | Triages app and supplies correlation IDs | Provider/service restoration |
| Cost | Quotas, tags, usage visibility, policies | Sizing, usage, deleting unneeded instances | Billing and infrastructure control |
| Delete/retire | Workflows and delete protection | Data lifecycle approval / detaching consumers | Provider deprovision/retention |

Each organization must tailor the matrix to its support model. A database might be owned by a central data team while Platform Engineering solely provides the self-service path. **Developer contracts must point to the right support route**, rather than hiding internal boundaries.

### 21.1. App–Platform Boundaries During an Incident

Suppose a database is healthy at the provider while the application fails:

- **Role/binding error from faulty workflow generation:** responsibility of the platform or identity manager.
- **Slow queries from N+1 or missing indexes:** primarily application team / DBA per contract.
- **Provider zone outage:** resource-owning team coordinates with vendor and updates status.
- **Backup fails to restore at the committed level:** package incident requiring a clear owner; never just say "the cloud provider has backups."
- **Application schema migration failure:** application responsibility, or shared workflow if the platform committed to supporting migrations.

Users do not need to memorize org charts. There can be **one support entry point**, routed internally via the responsibility matrix.

## 22. Criteria to Graduate from Preview to Supported

A package does not become supported simply because it ran successfully once.

### 22.1. Operational Readiness Checklist

| Pillar | Pre-Release Check |
| --- | --- |
| **Product fit** | Clear JTBD, cohort, exclusions, offering card |
| **Technical contract** | Input/output, READY, API version, idempotency, errors |
| **Security** | IAM, secrets, network, encryption, audits, tested policies |
| **Reliability** | Workflow retry/reconcile, timeouts, stuck-state alerts |
| **Lifecycle** | Create, bind, update, deprovision tested within scope |
| **Data safety** | Tiered backup/retention/restore backed by evidence |
| **Observability** | Necessary metrics, traces/logs, correlation IDs |
| **Support** | Owner, channel, hours, incidents, escalation, runbooks |
| **Capacity/FinOps** | Quotas, usage, cost allocation, limits, cleanup |
| **Documentation** | Selection docs, usage guide, errors, boundaries |
| **Compatibility** | Engine/client/template versions, EOL, migrations |
| **Pilot** | Real users completed jobs, guardrails held |
| **Decision** | Authorized party approves supported status |

### 22.2. Verification Tests by Package

**Database:** Can create and connect using application identity, provider interruptions are observed, restore drills pass within committed scope, no leaked credentials.

**Cache:** Test memory pressure/eviction/failover if promised, observe hit/miss, clients have fallback guidance when cache is lost.

**Queue/stream:** Test duplicate delivery, consumer restarts, retry/DLQ, lag, and retention; distinguish provider behavior from business side effects.

**Object storage:** Test unauthorized access denial, private access policies, lifecycle rules, versioning/retention where applicable, and binding revocation.

**All packages:** Test quota exceeded, idempotent retries, provider timeout after resource creation, binding failures, revoked owner permissions, delete with existing data, and missing telemetry. Not every failure mode must be supported, but committed scenarios must have clear behavior and support paths.

### 22.3. Do Not Mistake a Passing Pilot for Production Readiness

A dev/test PostgreSQL pilot with high completion does not prove the package fits production. Real data handling, RPO/RTO, HA, incident response, on-call, maintenance, backup/restore, and cost still require evaluation.

**Dev Standard** can be promoted to supported within its verified scope without opening Production Standard. This delivers early value while staying transparent.

## 23. Managing Versions and Changes to the Package Contract

A package changes when providers upgrade engines, security policies shift, templates improve, or environments expand. Without versioning, users struggle to understand why identical requests yield different outcomes.

### 23.1. Four Important Version Layers

| Layer | Example | Impact |
| --- | --- | --- |
| Offering contract | PostgreSQL Dev Standard v1 → v2 | Scope, capabilities, inputs/outputs, support |
| IaC/operator/provider adapter | Backend module version bump | Implementation, state, reconciliation |
| Engine/client | DB engine version, drivers/SDKs | Application compatibility |
| Policy/defaults | New quotas, encryption controls, changed presets | Request permissions and configuration |

**Not every provider change requires bumping the offering version**, yet any change altering committed behavior may require versioning, migration, or appropriate notice.

### 23.2. Compatibility During Package Upgrades

Check:

- Does the API introduce breaking changes for existing automation?
- Are old fields removed or changed in meaning?
- Are existing instances upgraded automatically or only newly created ones?
- Do READY conditions change?
- Do new defaults apply to old instances?
- Do backup/restore, retention, or IAM changes affect data?
- Can it be rolled back/migrated safely?
- Have consumer owners been notified with a support channel?

Do not treat changing a default as forcing every old instance to switch immediately. Conversely, when a mandatory policy changes and applies to the existing fleet, establish a compliance assessment and transition plan with concrete milestones.

### 23.3. Lifecycle-Based Deprecation

A responsible path:

1. Identify the package/version retiring and why.
2. Count dependent instances and consumers; verify owners.
3. Announce impact scope and the replacement.
4. Provide a migration path, data checklist, and connectivity verification.
5. Set dates/conditions to stop new creation and authorized support deadlines.
6. Track migration progress and handle hard cases.
7. Execute deprovisioning/resource retirement per retention and auditing.
8. Update the catalog so retired packages are no longer promoted as new offerings.

**Retiring a package does not mean immediately deleting every instance's data.** Data lifecycle and owner rights must be handled separately.

## 24. Measuring Whether a Service Package Truly Delivers Value

A package can ship yet deliver little value if few eligible teams know about it, workflows fail often, or apps need support just to connect. Measure **coverage**, **adoption**, **end-of-journey outcomes**, **operational quality**, and **cost**.

### 24.1. Per-Offering Funnel

For a given package, define:

- **Demand:** number of jobs truly needing a service type, deduplicated of duplicates/retries.
- **Eligible:** number of jobs within package scope and conditions.
- **Adopted:** number of eligible jobs choosing IDP self-service.
- **Ready:** number of requests whose resources/bindings meet final criteria.
- **Self-served:** number of jobs completed without the platform team operating on the user's behalf.
- **Out of scope:** demand not yet supported by an offering; not automatically a policy violation.
- **Denied:** demand rejected for violating mandatory conditions.
- **Failed:** workflow or provider did not complete despite an accepted request.

Suppose in one month there are 140 requests to provision standard dev/test databases and caches (deduplicated of retries):

- 100 requests fall within current offering scope.
- 80 of 100 choose self-service.
- 68 of 80 reach READY with verified bindings without intervention.

| Metric | Formula | Result |
| --- | --- | ---: |
| **Coverage** | 100 / 140 | **71.4%** |
| **In-scope adoption** | 80 / 100 | **80%** |
| **Success among IDP starts** | 68 / 80 | **85%** |
| **In-scope self-service completion** | 68 / 100 | **68%** |
| **Share of total demand self-served** | 68 / 140 | **48.6%** |

Reporting only "85% success" hides 40 out-of-scope requests and 20 requests that avoided the IDP. Reporting 48.6% without scope analysis can hide real gains within existing offerings. Present denominators together.

### 24.2. Metric Contract for an Offering

| Field | Example |
| --- | --- |
| Metric name | postgresql-dev-verified-ready-rate |
| Population | Eligible requests to create PostgreSQL Dev Standard |
| Numerator | Requests reaching READY with passing probe/binding |
| Denominator | Valid accepted requests, deduplicated by job |
| Measurement window | 28 days, start/end timestamps defined |
| Segments | Team, size preset, environment, version, region |
| Sources | API events, workflow state, provider reconcile, support interventions |
| Quality checks | Missing IDs, dropped events, duplicate retries, provider lag |
| Owner | Platform Data capability owner |
| Decision | Improve provisioning or expand packages |

An API availability metric does not replace verified-ready-rate. Nor can every request returning 202 be counted as a completed self-service journey.

### 24.3. Balanced Scorecard

| Perspective | Metric | Signal for Action |
| --- | --- | --- |
| **Developer** | p75 request-to-READY, including binding | Which step causes delay? |
| **Developer** | Self-service completion rate | Do users still need human help? |
| **Developer** | Retries and tickets per 100 journeys | Do error messages help self-resolution? |
| **Product** | Coverage, adoption, and out-of-scope requests | Which packages are missing or hard to find? |
| **Reliability** | Stuck workflows, provider failures, restore drills | Is the contract holding? |
| **Security** | True/false policy denials, bypasses, secret incidents | Are guardrails strong without false errors? |
| **Governance** | Ownerless resources, expired TTLs | Is the lifecycle trustworthy? |
| **FinOps** | Cost/resource, unused resources, TCO per successful job | Is self-service inflating bills? |
| **Operations** | On-call toil, escalations, incident severity | Can support scale? |

Segment scorecards by offering/tier: a dev cache does not need the same RPO as a production database; combining them into a single "shared services healthy" SLO hides risk.

### 24.4. Qualitative Feedback Complementing Telemetry

Interview developers after a journey:

- Can they distinguish the dev and production tiers?
- Do they understand why a package does not support sensitive data?
- Can they view their quotas and estimate costs themselves?
- When a workflow fails, do they know the request ID and next steps?
- Do they know who handles backup/restore or DLQs?
- When about to delete a resource, do they understand the data impact?

These questions test **product-promise quality**, not just API quality.

## 25. Running Scenario: Defining Four Packages for an IDP

**Hypothetical context:** Binh Hai Company has 20 application teams, many building stateless HTTP services. The organization uses Git, CI/CD, IaC, SSO, a secret manager, managed PostgreSQL, cache, queues, and object storage. Developers currently file tickets for resources, sometimes unsure who handles backups or cleanup.

Platform Engineering wants to bring these capabilities into the IDP with a golden path to "create app, provision resources, deploy, and operate." Instead of exposing the entire cloud provider menu, they define four packages around common needs.

### 25.1. Initial-Phase Scope

| Package | Core Capability | Initial Support Level | Explicit Boundaries |
| --- | --- | --- | --- |
| **PostgreSQL Dev Standard** | SQL transactions, private DB, app binding, status | Supported in dev/test after pilot | No production, no sensitive data, storage/size in quota |
| **Cache Dev Small** | Private key/value cache, TTL/presets, metrics | Supported in dev/test | Reproducible data, no database-like durability promise |
| **Work Queue Dev Standard** | Async jobs, publish/consume rights, retry/DLQ | Supported in dev/test | Payload, retention, and throughput within limits |
| **Private Object Bucket Dev** | Store test files, private IAM, lifecycle | Supported in dev/test | Region/data class/retention and quota per policy |

Each package has a form, status, owner, and support route. For production, the team states explicitly that **a separate review and offering are required**, rather than hiding a button while quietly letting dev tier serve production.

### 25.2. Choices for the Ordering Application

An application team wants to build **order-api**:

- Store orders: PostgreSQL Dev Standard because transactions and schemas are needed.
- Speed up product views: Cache Dev Small because results are reproducible; app must handle misses/invalidation.
- Send emails: Work Queue Dev Standard; app must implement idempotent consumers against duplicate processing.
- Store synthetic PDF invoices: Private Object Bucket Dev with scoped identity and lifecycle.

A cache might be unnecessary in version one if no measurements justify it yet. **An available package does not create an obligation to use it.** A good API suggests dependencies by job while avoiding unnecessary resource creation.

### 25.3. Packages Must Describe Which Dependencies Are Mandatory

| Dependency | Needed for Which Feature? | If Not READY |
| --- | --- | --- |
| PostgreSQL | Reading and writing orders | Cannot declare the whole service READY |
| Work Queue | Background email per current requirements | App might run HTTP with missing features; report PARTIAL if contract supports |
| Object Storage | Test documents/invoices | File features unavailable |
| Cache | Read latency optimization | Can fall back to database if app is designed appropriately |

If a user creates a service bundle with three mandatory resources, the IDP must agree on when **bundle READY** vs. **PARTIAL/FAILED** applies. Do not return "All resources created successfully" if the queue binding still lacks consume permission.

### 25.4. A Simulated Real Failure

The workflow creates PostgreSQL and the bucket successfully, but the queue provider times out after accepting the request. Meanwhile, the database secret binding is not yet verified.

Good behavior:

1. Return the request ID and incomplete status.
2. Record created resource refs to avoid duplicate provisioning on retry.
3. Reconcile the queue by idempotency key before creating anew.
4. Check identity/network binding for the database.
5. Mark each dependency READY/FAILED/PENDING.
6. Do not auto-delete the database if the app has already written data into it.
7. Provide controlled retry or cleanup and a support owner.
8. Mark the golden path READY only when actual completion criteria are satisfied.

If three days later the dev bucket still exists after the app retired, lifecycle automation should notify and clean up per TTL/data policy. A good package makes both **fast creation and safe reclamation** easy.

### 25.5. Evaluating Results Before Expanding

After the pilot, suppose 30 eligible independent resource journeys run:

- 24 complete self-service to READY.
- 3 fail due to network/identity configuration.
- 2 fail due to quota where the form did not surface information early enough.
- 1 gets stuck on a provider timeout.
- 4 dev caches are past TTL and not yet cleaned up.

The pilot cohort completion rate is:

\[
24/30=80\%
\]

This is encouraging, yet **insufficient to open production**. The team should prioritize fixing bindings, quota feedback, stuck-state recovery, and cleanup, then test backup/restore, HA/on-call, and data policies before defining a production tier.

### 25.6. Publishing an Honest Conclusion

A report might say:

> "Four dev/test packages were piloted with eligible teams. Cohort self-service completion reached 80%. Failures clustered around bindings, quotas, and provider timeouts; cleanup mechanisms still need improvement. The team will fix these items and continue measuring before expanding. No production commitment yet."

Users receive **evidence, limits, and next decisions**, rather than a sweeping claim that "the platform now supports all data services."

## 26. Feedback-Driven Package Improvement Loop

A service package is a lifecycle product; the initial definition is rarely perfect.

~~~mermaid
flowchart LR
    A["Feedback / telemetry / support"] --> B["Verify JTBD and bottlenecks"]
    B --> C["Hypothesize package / tier / default"]
    C --> D["Bounded change pilot"]
    D --> E["Measure completion, cost, and guardrails"]
    E --> F["Decide: keep, fix, expand, stop"]
    F --> G["Version offering + docs + notify"]
    G --> A
~~~

### 26.1. Decision Questions When Demand Grows

Suppose multiple teams ask for a larger cache package:

- Is this a preset change within quota or demand for a new support tier?
- Do availability and failover need to differ?
- What are the shared/dedicated costs and impacts on other tenants?
- Can existing instances be scaled safely?
- Is additional monitoring/alerting needed?
- How many teams benefit, at what frequency, and what is current self-service level?
- Can it be tested in dev/test before committing to production?

Sometimes adding a medium preset is enough; not every capacity request justifies inventing a dedicated "Cache Enterprise" package.

### 26.2. When to Retire or Consolidate Packages?

Consider deprecating/consolidating if:

- The package has low demand and high maintenance cost.
- Provider/engine reaches EOL or fails policy.
- Multiple packages share the same contract and users frequently pick the wrong one.
- Demand is better met by another offering.
- SLOs or support are no longer feasible within budget/operations capacity.

Retirement requires migration and handling data/consumers, not simply removing from the catalog. **Low utilization is not the sole criterion**: a rarely used package may still serve a critical obligation or infrequent high-impact scenario.

## 27. Common Mistakes When Packaging Backing Services

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| Naming packages after vendors without stating outcomes | Users have to guess capabilities | Describe JTBD, outcomes, and scope |
| Calling every resource "production ready" | Misleading operational promise | Separate tiers, SLOs, runbooks, and readiness gates |
| Supporting only Create | Resources exist without operations/reclamation | Day-2 operations and lifecycle contract |
| Calling HTTP 202 success | App might not be able to connect yet | READY with probes/bindings |
| Exposing every provider parameter on the form | Developers do the infra team's work | Job-based presets and meaningful choices |
| Treating every default as mandatory | Users blocked unreasonably | Separate recommended from mandatory |
| Granting broad admin permissions in bindings | Cross-team data over-privilege | Workload identity and scoped permissions |
| No owner in the catalog | Nobody receives alerts or bills | Verified owner at creation and update |
| Using dev package for production due to same engine | Missing backups, on-call, policies | Separate scope and tiers |
| Publishing only quotas without performance context | Users assume quota guarantees speed | Separate hard limits, capacity, envelope |
| Claiming backups exist without testing restores | Recovery cannot be trusted | Restore drills and tiered RPO/RTO |
| Promising queue exactly-once for all business side effects | Duplicate business processing | Message contract, idempotent consumers |
| Omitting retention/DLQ limits | Accumulating messages, rising costs | Retention, DLQ owner, and replay runbook |
| Public buckets by default | Data leaks | Private access, encryption, policies |
| Retrying by creating a new resource after timeout | Duplicate instances, cost, and drift | Idempotency, reconciliation |
| Auto-deleting stateful resources when a step fails | Data loss | Partial status, authorized compensation |
| Treating provider SLO as application SLO | Disputes over responsibility boundaries | Layer provider/IDP/app SLOs |
| One package for all environments/data | Uncontrolled risk | Scope by environment and data class |
| Omitting support and migration from TCO | Artificially low price | Multi-period lifecycle TCO |
| Not versioning offerings/APIs | Breaks consumers silently | Contract versioning, changelogs, migrations |
| Counting created instances as product success | Ignores actual value and cost | Coverage/adoption/verified READY/guardrails |

## 28. Exercise: Define Packages Before Writing Automation

**Hypothetical context:** An organization runs managed PostgreSQL, cache, queues, and object storage in the cloud; it has IAM, a secret manager, a service catalog, IaC, and CI/CD. Application teams want self-service, yet the platform team only has capacity to support two initial dev/test packages. Production databases require DBA/SRE involvement, while several teams want additional storage regions.

In one month, there are 160 backing-service provisioning needs after deduplicating retries. 112 fall within the scope of the two piloted offerings. Of those 112, 84 choose self-service; 70 reach READY without platform intervention. 6 requests hit quota issues, 5 fail on binding, and 3 time out; these account for the 14 incomplete requests among the 84 started. Additionally, 9 dev instances are past TTL and 2 production database requests require cross-region recovery.

### Assignment

1. Choose the two dev/test offerings to pilot **based on evidence to gather**, not just because a provider API is easy to call. Explain why.
2. Write a **package card** for PostgreSQL Dev Standard or Private Object Bucket Dev: capability, audience, scope, actions, presets, guardrails, READY, support, lifecycle, cost.
3. Distinguish **tier** from **size preset** and **service instance** with concrete examples.
4. Design a cache package with reasonable TTL and size while clarifying what is **not** guaranteed about durability.
5. Design a work queue with retry, DLQ, retention, and publisher/consumer separation; who owns consumer idempotency?
6. Build a decision table for: valid preset override, exceeding quota, out-of-scope data class request, provider capacity unavailable, and missing owner.
7. Design an asynchronous API with requestId, idempotency, READY, FAILED, and error remediation. Explain how to handle a provider timeout when the resource might already exist.
8. Create a responsibility matrix for app, platform, and provider; state who manages database schema, backup/restore, IAM, cost, incidents, and object data.
9. Calculate **coverage**, **in-scope adoption**, **success among IDP starts**, **in-scope self-service completion**, and **overall self-served demand**.
10. List five criteria before promoting a package to supported and five additional conditions before opening production.
11. Write a response to the two cross-region recovery database requests: are they policy violations or out of scope, and what handling path applies?
12. Make a post-pilot decision when completion is strong yet TTL cleanup is still unreliable.

### 28.1. Calculation Guide

\[
\text{Coverage}=112/160=70\%
\]

\[
\text{In-scope adoption}=84/112=75\%
\]

\[
\text{Success among IDP starts}=70/84\approx83.3\%
\]

\[
\text{In-scope self-service completion}=70/112=62.5\%
\]

\[
\text{Overall self-served demand}=70/160=43.75\%
\]

**Interpretation:** 83.3% success does not mean over 80% of all organizational demand is self-served. There remain 48 out-of-scope requests, 28 eligible requests that did not choose the IDP, and 14 incomplete journeys.

### 28.2. Solution Structure Hints

**Package selection:** If tickets and data show many teams need dev PostgreSQL and private buckets, those two may be good candidates. If queues appear more frequently, adjust selection based on evidence. Weigh frequency, time saved, support cost, risk level, and provider readiness.

**Package card:** PostgreSQL Dev Standard specifies owner, version, dev/test scope, permitted data classes, approved engines/versions, quota-bound sizes, create and bind, dashboards, status, tiered backups, delete/TTL, support, and explicit exclusions. Do not promise production RPO/RTO without verification.

**Decisions:** Medium overrides within quota are accepted; exceeding quota triggers a policy/quota denial or increase request path; out-of-scope data class requires another offering or review; exhausted provider capacity is a provisioning error requiring retry/escalation; missing owner must fix ownership first.

**Provider timeout:** Use the idempotency key and inspect actual state before retrying; if the instance exists, continue binding/reconciliation. Never create duplicate instances or delete stateful data in an uncontrolled way.

**Pilot:** Keep APIs and templates already delivering value, but prioritize fixing stuck states, bindings, and TTL cleanup before expanding. For production databases with cross-region recovery, analyze data class, RPO/RTO, DR tests, backups, cost, and on-call capacity; when the package is dev/test only, this request is **out of scope**, not sufficient grounds to call it a policy violation.

## 29. Checklist Before Publishing a Service Package

| Question | Passing Evidence |
| --- | --- |
| Are JTBD and usable outcomes defined? | Clear need, verifiable READY |
| Are capability/offering/tier/instance separated? | Unambiguous metadata and catalog |
| Does every package have an owner and version? | ID, version, and accountable person |
| Does scope cover audience and environment? | Testable eligibility |
| Are data class, region, and network clear? | Not misused for sensitive data |
| Are exclusions stated? | Out-of-scope surfaced up front |
| Are presets and quotas defined? | Units, limits, and increase path |
| Are mandatory rules separated from defaults? | Valid overrides require no exception |
| Is there an action contract? | Create, bind, status, update, delete, restore if supported |
| Is READY checked at the app-binding level? | Not just provider available |
| Are idempotency, retry, and reconciliation present? | No duplicate resources, stuck states handled |
| Are errors explainable? | Code, step, remediation, and support route |
| Are secrets protected from exposure? | Identity/refs and least privilege |
| Are backup/restore aligned with tier? | Tested restores if recovery is promised |
| Are message semantics accurate? | Clear retry, duplicates, DLQ, ordering |
| Are object lifecycle and privacy protected? | Private, encryption, retention, approvals |
| Are SLI/SLO and support contract appropriate? | Scope, denominators, hours, owner, on-call if applicable |
| Are platform/app/provider boundaries clear? | Responsibility matrix and escalation |
| Does the cost model span the full lifecycle? | Usage, backup, egress, support, TTL, and TCO |
| Is there telemetry per offering/cohort? | Coverage, adoption, completion, reliability |
| Do guardrails accompany outcomes? | IAM, owner, quotas, incidents, orphan costs |
| Were failures and partial states tested? | Timeout after create, binding failure, delete with data |
| Are lifecycle and versioning in place? | Upgrade, migration, deprecation, retirement |
| Is there selection guidance for new developers? | Package comparisons, what packages do not do |
| Was the pilot accepted? | Real users achieved outcomes, risks bounded |

## 30. Key Takeaways

- **A service package** is a verifiable promise of **capabilities, support levels, and boundaries**, not just a technology name or provisioning command.
- Separate **capability → offering → tier/preset → instance → provider** to design a catalog that is both easy to understand and operable.
- Start from **application teams' JTBD**, describe usable outcomes and real READY conditions, and never treat HTTP 202 or provider-available state as success.
- Every offering needs explicit scope by **audience, environment, workload, data class, region, permissions, quotas, retention, and lifecycle**. State clearly what is not supported.
- Separate **mandatory guardrails** from **recommended defaults**. Allow valid configuration changes while enforcing policy at trusted boundaries.
- **Supported** is an operational commitment with an owner, support channel, telemetry, runbooks, and incident procedures; it differs from preview, experimental, or a roadmap item.
- Distinguish **SLI, SLO, SLA, support response time, and RPO/RTO**; never copy a cloud provider's SLO into an end-to-end application commitment.
- Databases, caches, queues/streams, and object storage have distinct data semantics. Do not erase real differences in **durability, duplicates, ordering, retention, security, or recovery** when designing abstractions.
- A package carries day-2 obligations: **scale, rotate, monitor, restore where supported, upgrade, deprovision, and data lifecycle**. Do not abandon instances after provisioning.
- Self-service can increase cloud costs and operational toil. Measure **coverage, adoption, verified completion, support, cost, and guardrails** with accurate denominators.
- Packages must be **versioned, tested, released, upgraded, and deprecated in a planned manner**, always notifying dependent application teams.
- An IDP delivers value when developers **know how to choose the right package, get the right outcome, understand boundaries, and have a reliable operational path**, not when the catalog simply has lots of Create buttons.

**Self-check question:** If a "PostgreSQL Standard" package lets you create a database in 5 minutes yet fails to publish backup/restore, data regions, READY conditions, support owners, or production limits, should you mark it Supported? Rewrite the minimum contract, list the missing checks, and propose a safe pilot scope.
