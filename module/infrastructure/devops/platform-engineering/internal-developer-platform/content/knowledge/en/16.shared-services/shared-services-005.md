# Distinguishing Dedicated Resources from Multi-Application Shared Services

> **Chapter:** Shared Services  
> **Module Scope:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform (IDP) as an internal product so developers can create services, provision resources, and deploy via golden paths; linking service catalog, software templates, self-service APIs, guardrails, operations, and measuring developer experience.  
> **Focus:** Distinguishing dedicated resources from shared services across multiple applications, particularly for databases, caches, queues/event streams, and object storage; choosing sharing models based on permissions, data, reliability, cost, lifecycle, and operational responsibility.  
> **Convention:** Architectures, accounts, pricing, SLOs, and metrics in this lesson are hypothetical examples. Do not treat them as commitments or default configurations of any specific provider.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **platform-operated shared services**, **resources shared by multiple applications**, **logical tenants**, and **resources dedicated to a single tenant/application**.
2. Explain why sharing a broker, cluster, or managed service **does not imply** sharing data or access permissions—and why dedicated **does not automatically** provide absolute physical isolation.
3. Compare isolation models at the account/project, network, cluster, instance, database/schema, queue/topic, bucket/prefix, and application-record levels.
4. Select architectures based on data classification, compliance, isolation, workload, SLO, failure domain, performance, workload volatility, and operational capability.
5. Design access profiles and service bindings with accurate owners, identities, and action/resource scopes for applications sharing infrastructure.
6. Establish quotas, rate limiting, fairness, capacity planning, and noisy-neighbor observability to protect shared applications.
7. Analyze blast radius, backup/restore, incident response, upgrades, and configuration changes for shared vs. dedicated models.
8. Build illustrative TCO models, marginal cost, and cost attribution without assuming shared is always cheap or dedicated is always expensive.
9. Design service offerings in the catalog, self-service workflows, and thresholds requiring dedicated or assisted paths.
10. Plan migrations from shared to dedicated and vice versa with controlled data, permissions, downtime, and rollback feasibility.
11. Measure coverage, self-service completion, inter-tenant fairness, per-tenant SLOs, costs, and guardrails.
12. Practice defensible decision-making based on a multi-team scenario across multiple backing services.

## 1. The Key Question Is Not Simply "Shared or Dedicated?"

A company with 30 application teams has invested in an Internal Developer Platform. The portal lets teams create PostgreSQL, caches, queues, and buckets. Two teams have different needs:

- **Team A** builds an experimental HTTP service with synthetic data, low traffic, used for two weeks.
- **Team B** processes production orders with more sensitive data, strict uptime requirements, and controlled backup/recovery needs.

If every request provisions a large, completely isolated cluster/instance, resources may be underutilized while costs and operational toil climb. If everyone shares a single instance or admin role, one misconfiguration, heavy query, or shared outage can disrupt many applications.

The product problem is choosing the **right sharing level for each workload type** and giving users a clear contract:

- Which layers are shared: engine, compute, storage, network, control plane, broker, cluster, or merely the provisioning interface?
- Which layers are isolated: identity, data, schemas, permissions, queues, compute resources, backups, billing?
- Who creates, grants permissions, modifies, recovers, and deletes?
- Which metrics prove users receive the promised quality?
- When needs exceed scope, can they transition to dedicated or controlled assistance?

**Core conclusion:** Shared and dedicated are **design levels of isolation and accountability**, not two interchangeable labels for all architectures.

### 1.1. An Easily Misunderstood Example

A managed PostgreSQL provider may run multiple customers on its own infrastructure while a customer creates a logically isolated database instance for one application. To the app team, that may be called a **dedicated instance**, yet it **does not** mean they own isolated physical hardware.

A shared broker may host separate queues per team with isolated ACLs, per-tenant quotas, and separate metrics. That is a **shared broker**, yet teams **do not necessarily share messages**.

Conversely, two microservices on the same team intentionally sharing a database schema and tables can create tight coupling and ownership risks even if the database instance belongs solely to that team.

## 2. Consistent Terminology

| Term | Meaning in an IDP | Example |
| --- | --- | --- |
| **Shared platform service** | Capability operated by one platform team for many consumers | A PostgreSQL offering used across many teams |
| **Shared infrastructure** | Multiple tenants share certain underlying components | Same broker cluster, database server, cache cluster |
| **Dedicated resource** | Logical/management-level resource reserved for a published scope | Dedicated PostgreSQL instance for order-api |
| **Tenant** | Accountable unit with permission/monitoring boundaries | Team, application, business unit, or customer |
| **Multi-tenancy** | Multiple tenants sharing infrastructure/service tier with separation controls | Multiple queues on a broker with ACLs and quotas |
| **Isolation boundary** | Controlled boundary preventing cross-tenant access/impact | Account, instance, database, schema, bucket |
| **Failure domain** | Set of applications potentially impacted by the same failure | Shared broker cluster outage stops multiple queues |
| **Noisy neighbor** | Tenant whose resource usage degrades other tenants | One team runs heavy queries increasing latency |
| **Service offering** | Promise of capabilities, support level, and limits | Cache Dev Shared, Database Production Dedicated |
| **Service instance** | Specific resource with owner, lifecycle, and cost | db-orders-prod-01 |
| **Binding** | Permissions/connection between consumer identity and resource | order-api granted SELECT/INSERT on DB |
| **Tier** | Operational, reliability, and support level | Dev Standard, Production Standard |
| **Preset** | Configuration within a tier | small, medium, throughput class |
| **Control plane** | Management/provisioning functionality | IDP API, IaC, provider management |
| **Data plane** | Where workloads actually consume the service | SQL connections, queue publish, object PUT/GET |

### 2.1. First Question: Who Is the Tenant?

If one team operates three applications and intentionally shares one database, **the tenant may be the team**; runtime permissions should still be granular by **workload identity**.

If a SaaS application serves many external customers, **the tenant may be the customer**, even when the service instance is owned by one application team. In that case, isolation must be designed **at the business data layer**, not merely at the cloud resource level.

Do not confuse an **IDP tenant** (application team) with a **SaaS product tenant** (end customer). Both layers can exist simultaneously and require independent controls.

### 2.2. Dedicated at Which Layer?

Asking "is it dedicated?" is insufficient. Clarify further:

- Dedicated **database/schema** sharing the same server?
- Dedicated **instance** sharing the same managed cluster or shared storage?
- Dedicated **broker/cluster**, or just dedicated queues?
- Dedicated **bucket**, yet inside the same account?
- Dedicated **cloud account/project** or private networking?
- Dedicated **encryption key** or separate key policy?
- Dedicated **operations/support/maintenance window**?

The answer at each layer affects isolation, pricing, and accountability differently.

## 3. A Spectrum of Choices Rather Than a Binary Opposition

Systems typically offer several sharing levels:

1. **Logical sharing:** multiple apps share one namespace/schema/topic/bucket with record-, key-, or prefix-level permissions.
2. **Separate logical resources on a shared instance:** each app gets its own schema/database/queue/keyspace while sharing CPU, memory, network, and failure domain.
3. **Separate managed instances on shared provider infrastructure:** each team gets its own resource instance while still depending on shared provider/control plane or account.
4. **Separate clusters/planes:** separate clusters or brokers with more independent network/IAM/backup boundaries and maintenance schedules.
5. **Higher-level isolation:** separate accounts/projects, regions, or specialized physical requirements when policy genuinely demands them and the provider supports them.

~~~mermaid
flowchart TB
    P["Internal Developer Platform: catalog + policies + APIs"]
    P --> A["Shared Offering"]
    P --> B["Dedicated Offering"]
    A --> A1["Shared cluster / broker / instance"]
    A1 --> A2["Tenant A: schema/queue/keyspace + identity + quota"]
    A1 --> A3["Tenant B: schema/queue/keyspace + identity + quota"]
    B --> B1["Instance reserved for tenant A"]
    B --> B2["Instance reserved for tenant B"]
    B1 --> C["Provider may still use shared infrastructure"]
    B2 --> C
~~~

**No single separation level is automatically optimal.** Finer logical resource boundaries often improve utilization; stronger isolation can mitigate certain cross-tenant impacts while increasing fixed costs, resource sprawl, and operational burden.

### 3.1. Sharing a Control Plane Still Shares Risk

Two separate database instances can still share dependencies on:

- One provider region/availability zone or control plane.
- Shared network gateways, DNS, or identity providers.
- Shared backup controllers or account quotas.
- The same on-call team and version rollout pipeline.

Thus "two separate instances" does not automatically eliminate **common-mode failure**. Map failure domains across every genuinely shared dependency.

### 3.2. Do Not Conflate Permissions with Reliability

Dedicated resources can avoid noisy-neighbor contention at a given capacity layer; yet if the app holds an overly broad admin role, accidental deletion risk remains high. Shared resources can achieve sound data isolation if IAM/ACL/RLS/networking truly enforce boundaries.

Quality must be evaluated against **specific security, operational, and workload requirements**, not inferred from tier marketing labels.

## 4. Two Dimensions: Isolation and Ownership

A common mistake is treating "shared" as "ownerless."

| Model | Resource Owner | Consumers | Decisions Required |
| --- | --- | --- | --- |
| **Dedicated app resource** | One application/team | Usually one app, possibly multiple workloads of it | How does the team handle data and lifecycle? |
| **Team-shared resource** | One team | Multiple apps within that team | Which app gets which permissions, who approves deletion? |
| **Platform-managed shared service** | Platform/DBA/SRE operates infra | Many teams with logical resources | Tenant isolation, quotas, chargeback, and support |
| **Cross-team shared data resource** | One specific data owner | Many teams | Sharing contract, data classification, read-only scope |
| **External managed resource** | Provider operates infra layer | IDP/platform/app per contract | Support boundaries, SLA/SLO, backups, access |

A resource can be a **platform-operated shared cluster** containing databases owned by individual teams. That requires two ownership levels:

- **Infrastructure owner:** decides cluster capacity, patching, and infrastructure monitoring.
- **Data/resource owner:** decides data contents, consumer permissions, retention, and purpose.

### 4.1. Intentional Data Sharing Differs from Co-Location

If analytics-service reads data produced by order-api:

- **Co-location:** two services host resources on the same cluster without sharing tables.
- **Data sharing:** analytics holds a read-permission contract, data is classified, and the owner approves.
- **Service API:** sometimes dedicated APIs/events are cleaner than letting other apps read an app's schema directly.

Sharing a database across microservices creates schema/migration and ownership coupling. Never choose "one database for all" just to minimize instance count.

## 5. Decision Criteria Before Choosing a Model

Use ordered questions. Some criteria are **mandatory constraints**, not scores that can be averaged away.

| Dimension | Question | Favors Shared | Favors Dedicated / Assisted |
| --- | --- | --- | --- |
| Data classification | Is data forced into isolation or separate keys? | Synthetic data; policy allows co-tenancy | Data policy mandates stronger boundaries |
| Trust boundary | Do tenants share the same org/trust level? | Onboarded principals with enforceable IAM | High trust risk or separation |
| Performance variability | Is load steady and predictable? | Small workloads with quotas/fairness | Large spikes, strict latency |
| Availability | Is a shared failure domain acceptable? | Dev/test tiers or fault-tolerant workloads | Blast radius must be tightly bounded |
| Operations | Who has capacity for on-call/maintenance? | Platform has strong shared-ops team | Party needs independent schedule/control |
| Data lifecycle | Are backup, restore, and TTL compatible? | Shared retention and suitable restore isolation | Independent restores/holds/migrations |
| Capacity utilization | Is usage low, needing pooling? | Small/uneven demand | Sustained high utilization |
| Governance | Can quotas and chargeback attribute tenants? | Measurable/enforceable per tenant | Cannot enforce or audit per tenant |
| Cost | Full lifecycle TCO and uncertainty? | Pooling helps and overhead stays moderate | Shared ops/isolation overhead dominates |
| Migration | Can the model change later? | Workload has data portability and bindings | Heavy data/coupling; decide early |

### 5.1. Hard-Constraint Precedence Rule

If policy mandates data residency or isolation at a level a shared offering lacks, **do not choose shared because it scores lower on cost**. That is a scope requirement, not a parameter to average out.

Likewise, do not choose dedicated if the organization **cannot operate it safely**—lacking tiered backups, runbooks, owners, or support. Pick another option or an assisted review.

### 5.2. Decide Based on Workload, Not Org Size

A small startup may still require dedicated isolation for a sensitive workload. A large enterprise may run shared infrastructure for hundreds of test environments if quotas/isolation/cleanup are strong. Company size never replaces risk assessment.

## 6. Multi-Layered Isolation Models

To evaluate whether shared is safe, identify which layers are genuinely isolated.

| Layer | Boundary Example | Risk If Missing |
| --- | --- | --- |
| **Identity** | Separate workload identity/ServiceAccount/role | App A impersonates or uses App B's permissions |
| **Authorization** | IAM, ACLs, DB grants, row policies | Unauthorized access to data/actions |
| **Network** | Private endpoints, egress/ingress, account/VPC | Unintended access from other tenants |
| **Compute/Memory** | Resource limits, workload capacity reservations | Noisy neighbor, OOM, throttling |
| **Storage** | Volume/database/bucket/prefix isolation | Data mixing, disk quota exhaustion |
| **Data semantics** | Schema/record-level tenant filtering, encryption | Returning wrong tenant's data, accidental delete |
| **Control plane** | Scoped provisioning identity, approvals | IDP provisions or deletes across owners |
| **Failure domain** | Cluster/instance/zone/account separation | One outage impacts many apps |
| **Observability** | Per-tenant metrics, log access boundaries | Unable to troubleshoot or log data leaks |
| **Billing & lifecycle** | Cost tags, per-tenant usage, TTL, owners | Nobody accountable for costs or cleanup |

### 6.1. Security Boundaries Must Be Enforced at Trusted Points

Hiding a "View other team's database" button in the portal is worthless if the API still lets callers query by that database's ID. Omitting large sizes from a form does not replace provider quotas or IAM policies.

Place controls at trusted layers:

- IDP server-side authz, eligibility, quotas, owner validation.
- Cloud IAM/provider ACLs/DB grants and secret access control.
- Network segmentation and TLS.
- Runtime identity, application authorization, and data filtering.
- Auditing, policy versioning, and periodic access reviews.

### 6.2. RLS Is Not Multi-Tenant Magic

With relational databases, a SaaS application may use Row-Level Security (RLS) or a tenant ID on every query. Test how policies behave across roles, owner privileges, bypass privileges, connection pools, session contexts, and special queries.

If the app connects as a superuser or a policy-exempt role, RLS will not protect as expected. Never advertise "shared schema with RLS is enough" without negative authorization tests and reviewing real access paths.

### 6.3. Encryption and Key Boundaries

Provider-level encryption at rest mitigates many risks yet does not prevent an application from reading another tenant's data if the app shares decryption rights. Some workloads require separate keys, key policies, and key audits; incorporate those into the decision matrix and cost.

Dedicated encryption keys add rotation, grant management, and disaster-recovery responsibilities. Do not use key-per-tenant as window dressing without operational processes.

## 7. Setting Ownership Boundaries by Microservice and Data Contract

Two separate questions exist:

1. **On what infrastructure is a data service provisioned?**
2. **Who owns the schema, data, write permissions, and breaking changes?**

A shared database server serving multiple microservices can give each bounded context its own database/schema. That is fundamentally different from multiple microservices writing to the same shared table without an owner.

### 7.1. Data-Sharing Models

| Model | Benefit | Price Paid |
| --- | --- | --- |
| One application owns its own database | Clear ownership boundary, independent migrations | More instances/backups/cost if split per instance |
| Multiple apps use separate schemas on same instance | Pools compute/storage with schema boundaries | Shared failure domain, capacity, and engine version |
| Multiple apps share the same schema/tables | Immediate data sharing | Schema, permission, migration, and correctness coupling |
| Other apps read via APIs/events | Clearer domain and permission boundaries | Integration cost, eventual consistency, operations |
| Shared analytical data platform | Optimized queries and shared data modeling | Data governance, lineage, retention, cost |

**Shared compute does not require shared data ownership.** When choosing multiple schemas/databases on one instance, preserve schema owners, migration identities, and separate read-only access mechanisms.

### 7.2. Do Not Use Database Sharing to Bypass API Contracts

If both order-api and billing-api modify the orders table directly, a migration from one can break the other even if they run on a dedicated instance. Decide bounded contexts, contracts, and data-change processes; swapping instances alone does not fix logical coupling.

## 8. PostgreSQL and Databases: Practical Sharing Spectrum

A database offering can span several levels:

| Model | Example | Isolation | Trade-Off |
| --- | --- | --- | --- |
| **Shared instance, shared DB/schema** | Multiple apps using the same table set | Requires strict app/RLS/DB grants | High data coupling |
| **Shared instance, separate databases** | orders-db and billing-db on same server/instance | DB grants and logical separation | Shared CPU/IO/storage/failures/upgrades |
| **Shared instance, separate schemas** | team_orders, team_billing | Schema/role grants | Shared DB context and admin/error domain |
| **Dedicated DB instance** | Instance reserved for order-api | Clearer capacity/config/maintenance | Higher fixed/ops cost |
| **Dedicated cluster/account** | Critical production with strong isolation | Reduces shared failure domains | Overhead, network/HA/backup cost |

Providers organize DB instances and clusters differently; check actual primitives rather than forcing this table as a rigid config.

### 8.1. When Sharing an Instance Works

Better suited when:

- Teams/apps share compatible data classes and policy permits.
- DB/schema permissions are enforced and verified with negative tests.
- Contention over CPU, memory, connections, IOPS, and temp storage is observable.
- Backup/restore can handle individual tenants if required by contract.
- Consumers accept a shared engine maintenance schedule.
- No independent performance envelope or failover exceeds shared capability.
- Shared operational cost and usage attribution make sense.

### 8.2. Risk of "One App Filling the Shared Database"

Suppose team A imports massive test data, nearly filling the shared storage volume. Team B runs out of space to write transactions even though B never exceeded its logical quota. Mitigate with:

- Per-schema/database quotas/limits where the engine genuinely enforces them, or alternative capacity reservations.
- Early alerts on both total usage and per-owner usage.
- Appropriate connection/statement/concurrency limits.
- Query monitoring and slow-query attribution.
- Shared-instance capacity incident runbooks.
- Plans to split tenants out as usage grows.

Never promise per-schema storage quotas if the engine/provider lacks reliable enforcement.

### 8.3. Per-Tenant Backup and Restore Can Be Hard

An instance-wide snapshot can contain many tenants' data. When only team A needs recovery:

- Restoring the whole instance overwrites team B's data, which may be unacceptable.
- Recovery requires restoring to a secondary instance, extracting needed data, and importing it back to the right tenant.
- Logical backups/exports or suitable PITR mechanisms may be necessary.
- Access to team B's data inside the recovery environment must be restricted.
- Cost and recovery time can exceed dedicated-database operations.
- Per-tenant RPO/RTO should be published only with drill evidence.

This is why recovery requirements weigh heavily when choosing shared vs. dedicated—not just normal-state performance.

### 8.4. Separate Migration Identities per Application

When multiple apps share one DB instance:

- App A's migration role must not hold DDL rights in schema B by default.
- Runtime roles hold only needed DML, never SUPERUSER.
- Engine upgrades on the shared instance require compatibility review across **all** consumers.
- Resource owner and schema owner must be recorded clearly in the catalog.
- Deleting one application revokes only its schema/bindings and data per policy—never the shared instance.

## 9. Caches: Efficient Shared Memory, Prone to Noisy Neighbors

Caches are often shared to pool memory, yet latency, eviction, and source-database load can suffer cross-tenant impacts.

### 9.1. Three Cache Models

| Model | Usage Pattern | Suitable When |
| --- | --- | --- |
| Shared cache instance, key namespaces | Each app uses prefixes/namespaces | Low-risk data, ACL/tenant separation truly enforced |
| Shared cluster with logical databases/users | App has engine-level user/ACL/namespace | Suitable permission/quota isolation, shared capacity accepted |
| Dedicated cache instance/cluster | Dedicated to app or team | Heavy workload, performance or security needs independent control |

A key prefix like `team-A:` **does not create a security boundary** if all apps share a full-access credential. Know whether the provider supports key/command ACLs or requires instance isolation.

### 9.2. Noisy Neighbors in Caches

- Team A loads large keys, increasing memory pressure.
- Evictions drop team B's hit rate.
- B falls back to its source database, driving extra CPU/connection load.
- Both A and B suffer higher latency; even the DB may overload.
- Adding nodes does not always solve hot keys or poor cache policies.

Guardrails:

1. Provider-supported memory quotas/budgets or real isolation.
2. Keyspace and command ACLs, never shared admin credentials.
3. Per-tenant hit/miss/eviction attribution where available.
4. Rate limits and SDK/app retry/backpressure.
5. Owned TTL/invalidation strategies.
6. Failover and fallback plans that do not crash source databases.

### 9.3. Durable State in Caches Should Not Be Treated as Ordinary Cache

If an app stores unrecoverable sessions or uses distributed locks, understand engine semantics, expiration, consistency, and failover. Never bundle those cases into "shared dev cache" just because they speak a Redis-compatible protocol.

## 10. Queues, Pub/Sub, and Event Streams: Shared Broker Does Not Mean Shared Messages

A platform can operate a shared message broker cluster for many teams. However, consumers should see only the queues/topics and messages they are authorized to access.

### 10.1. Sharing Levels

| Model | Shared Resources | Isolated/Distinguished Resources |
| --- | --- | --- |
| Shared broker, per-app queues | Broker/cluster/compute | Queues, ACLs, DLQs, owners/consumers |
| Shared broker, per-team topics | Broker, network, monitoring | Topics/partitions, schemas, ACLs |
| Shared topic, multiple consumer groups | Topic and event log | Offsets/consumer groups, permissions, business contracts |
| Dedicated broker/cluster | Fewer shared data components | Broker capacity, upgrades, tiered monitoring |

In a shared topic, **multiple consumers receiving events** may be intentional by business design, not an isolation flaw. Still, clear data contracts covering content, data classification, and consumer entitlements are needed.

### 10.2. Typical Noisy-Neighbor Sources

- One producer publishes huge bursts, saturating broker throughput.
- Consumer lag drives up retention/disk usage.
- Retry storms or poison messages generate excessive load.
- A topic's hot partition causes skew.
- One tenant raises partitions or retention, straining cluster capacity.
- Ownerless DLQs accumulate backlogs and raise costs.

Set produce/consume quotas, size, retention, partition limits, and per-tenant alerts where technology supports. If the provider cannot isolate usage well, do not promise per-tenant performance isolation.

### 10.3. Do Not Promise Exactly-Once Across All Side Effects

Queues/brokers may support once-only mechanics within a narrow technical scope, yet consumers sending emails, charging payments, or writing to external systems can still produce duplicate side effects. Apps need idempotency, retries, acks, outbox/inbox, or matching patterns.

A shared queue does not mix tenant messages if ACLs and routing are built properly, yet **shared consumer code or misrouting** can still break data boundaries. Negative tests must cover both permissions and routing.

### 10.4. Evaluating a Dedicated Broker

A dedicated broker is worth considering when workloads:

- Are huge, highly spiky, or have distinct retention/throughput needs.
- Hold data or trust domains requiring isolation.
- Require independent version upgrades and maintenance schedules.
- Cannot share a failure domain with other tenants.
- Require independent capacity control and justify the cost.

Dedicated brokers also add minimum broker sizing, patching, backup/recovery, monitoring, and on-call costs. Verify operational capacity rather than assuming dedicated automatically improves reliability.

## 11. Object Storage: Separate Buckets or Shared Prefixes?

Object storage typically shares massive provider backends at scale. The practical choice is the **bucket/account/prefix/IAM boundary**, not "does every app need its own storage cluster?"

### 11.1. Common Models

| Model | Example | Benefits | Risks/Controls Needed |
| --- | --- | --- | --- |
| One bucket, per-app prefix | uploads/team-a, uploads/team-b | Fewer bucket/policy objects, shared lifecycle when fitting | Prefix IAM, listing, cross-tenant retention |
| Per-app/team bucket | orders-files, billing-files | Clearer isolation and lifecycle/billing | More buckets/policies, quota management |
| Per-team account/project | Object storage in dedicated account | Stronger account/chargeback boundary | Cross-account IAM, networking, and cost |
| Multi-consumer dataset/bucket | Shared reports, media | Intentional data reuse | Governance, entitlements, lineage |

### 11.2. Prefixes Are Not Automatically Absolute Boundaries

With a shared bucket, check:

- IAM policies constrain exact object keys and actions.
- List-bucket rights have suitable prefix conditions.
- Applications do not hold credentials for the whole bucket.
- Retention, versioning, and lifecycle can be governed independently if needed.
- Logs and costs can attribute owners/prefixes.
- Deleting a prefix cannot accidentally wipe another tenant's data due to naming/scope errors.
- Data residency and encryption key requirements align across apps.

For many requirements, **separate buckets** simplify data policies, lifecycles, and accountability. Still, separate buckets within one account/provider share some control-plane/network layers and provider outages.

### 11.3. Data and Signed URLs

An app issuing presigned URLs for upload/download must verify end-user business authorization first. An active URL acts as a bearer capability; if leaked, whoever holds it can execute the signed action within its scope/time.

Shared buckets must guarantee signers cannot mint URLs for another app's prefix. Do not treat "private bucket" as sufficient when apps sign URLs using overly broad roles.

### 11.4. Lifecycle Policies Can Conflict Across Tenants

If app A wants test files deleted after 7 days while app B must retain records for 5 years, a bucket-wide lifecycle rule ignoring data class will either delete prematurely or retain too long. Separate buckets, use prefix policies (if accurately provider-enforced), or offer separate packages depending on technical limits.

**Shared resources are safe only when all tenants' retention, permission, and restore semantics can coexist.**

## 12. Dedicated Does Not Mean Unshared, and Shared Does Not Mean Public

Statements to verify rigorously:

- A dedicated DB instance can still share networks, IAM/STS, accounts, and control planes across apps.
- A shared cluster can enforce database roles/queue ACLs/bucket IAM tightly enough that tenant A cannot read B's data.
- A dedicated resource can still be accessed by multiple workloads under the same owner.
- A shared resource does not mean every workload in the org has access.
- Multiple dedicated instances in the same region remain exposed to the same regional outage.
- A dedicated service does not protect against leaked admin credentials, ransomware, accidental deletion, or app logic bugs.
- A shared service does not automatically support per-tenant usage attribution, quotas, or restores if the provider lacks them.

### 12.1. Example: "Dedicated Database" Does Not Fix Shared App Schemas

order-api and billing-api share a dedicated database instance owned by team-orders, yet both hold write rights to the payment and order tables. A schema migration from billing-api can still break order-api.

Isolating the instance from other teams **does not** resolve coupling between those two internal apps. Define data ownership and schema-change contracts clearly.

### 12.2. Example: Shared Broker Still Achieves Sound Isolation

A dev broker hosts separate queues:

- order-api can publish only to `orders-email-queue`.
- email-worker can consume/ack only from that queue.
- team-billing has `billing-email-queue` and separate ACLs.
- Quotas, retries/DLQs, and metrics are separated by team.
- A failure in one queue does not expose another queue's messages.

Still check shared broker capacity and failure domains. Access isolation may be sound while performance isolation remains insufficient.

## 13. Service Bindings and IAM in Multi-Tenant Architectures

A service binding specifies **which consumer may use which resource with which actions**, rather than simply holding an endpoint and password.

### 13.1. Two Permission Layers

**Control-plane permissions:** Can a developer create, resize, delete an instance, or bind a new workload?

**Data-plane permissions:** Can a workload identity CONNECT/SELECT/INSERT on a database, GET/SET on a cache, publish/consume on a queue, or GET/PUT objects?

Never use admin-privileged provisioning credentials as runtime credentials across apps.

### 13.2. Access Profile Patterns by Resource

| Resource | Consumer | Minimum Permissions | Never Grant by Default |
| --- | --- | --- | --- |
| DB schema orders | order-api | CONNECT + DML within permitted schema | SUPERUSER, DROP DATABASE |
| DB analytics view | analytics-reader | SELECT on approved views | UPDATE/INSERT |
| Shared cache | product-api | Key actions within enforced namespace/ACL | FLUSHALL and admin |
| Shared broker queue | order-api | PUBLISH to email-jobs queue | CONSUME across all queues |
| Shared broker queue | email-worker | RECEIVE/ACK on email-jobs queue | PURGE broker |
| Shared bucket | invoice-service | PUT/GET within scoped prefix | LIST whole account, edit bucket policy |
| Dedicated bucket | export-job | READ/WRITE per bucket and data class | Delete encryption key or account IAM |

### 13.3. Illustrative Binding Contract

~~~yaml
# Illustrative logical schema, not an off-the-shelf Kubernetes CRD.
apiVersion: platform.example.org/v1
kind: SharedServiceBinding
metadata:
  id: order-api-cache-dev
  ownerTeam: team-orders
spec:
  consumer:
    serviceId: order-api
    environment: dev
    workloadIdentity: workload/team-orders/order-api/dev
  target:
    offeringId: cache-dev-shared
    instanceRef: cache-dev-cluster-01
    tenantNamespace: team-orders
  accessProfile:
    name: cache-read-write
    scope: tenant-namespace
  network:
    profile: private-dev
    tlsRequired: true
  credential:
    strategy: workload-identity-or-managed-secret
    reference: secrets/team-orders/cache-order-api
  lifecycle:
    revokeOnConsumerRetirement: true
    reviewPeriodDays: 90
  observability:
    ownerCostTag: team-orders
    tenantMetricKey: team-orders
~~~

This is a teaching model. Adapters must translate `accessProfile` into concrete engine ACLs/roles. **`tenantNamespace` does not create isolation** if the backend merely prefixes keys without enforcing prefix permissions.

### 13.4. Cross-Team Shared Data Needs Explicit Approval

Suppose team-analytics's reporting-job needs to read team-orders's database. Require:

1. Verified data/resource owner.
2. Consumer owner and stated purpose.
3. Data classification allowing sharing.
4. Read permissions scoped to specific schemas/views; restrict DDL.
5. Access expiration or periodic review.
6. Revocation path when the sharing agreement ends.
7. Observability and query/egress cost attribution if impacting the owner.
8. Migration/compatibility contract for schema changes.

Sharing infrastructure **does not grant default permission to share data**. If direct DB reads create tight coupling, consider APIs or contracted events/data products.

## 14. Network Connectivity in Shared vs. Dedicated Models

Two apps sharing a broker instance still need **workload-scoped connectivity and permissions**. A dedicated resource still needs private networking, TLS, and suitable ingress/egress controls.

### 14.1. Network Boundaries to Define

| Component | Shared Service | Dedicated Service |
| --- | --- | --- |
| Endpoint | May be a shared endpoint; tenant identity governs rights | Dedicated endpoint per resource/instance |
| DNS | Multiple apps resolve one hostname | Each app holds resource-specific references |
| Network segmentation | Separate sources/destinations or endpoints/access where possible | Still needs network isolation and client scoping |
| TLS | Server verification and encryption per connection | Same rules; never skip TLS |
| Service mesh/proxy | Can enforce traffic policy/identity | Also usable; adds operational dependency |
| Cross-account/region | Complex trust/routing/egress | Simpler if same account; not guaranteed |
| Access reviews | Audit which tenants may connect | Audit remaining apps/consumers and grants |

### 14.2. Network Access Does Not Replace Resource Authorization

If all Pods in a dev cluster have a route to shared PostgreSQL, apps still need exact database roles. Conversely, holding a DB role does not allow a production Pod to cross private network boundaries into a dev DB.

Verify both:

- **Positive path:** workload A reaches resource A with valid IAM/ACL and TLS.
- **Negative path:** workload A cannot touch resource B or disallowed data scopes.

Never run destructive queries or delete production resources to test negative paths. Use test resources, policy simulations, and safe probes.

### 14.3. Example Connectivity Verification Flow

~~~mermaid
sequenceDiagram
    participant App as Workload A
    participant ID as Workload Identity / Secret Manager
    participant DNS as Private DNS / Network
    participant Res as Shared Resource
    App->>ID: Fetch scoped credential/reference
    ID-->>App: Credential with permissions and lifetime
    App->>DNS: Resolve endpoint and establish route/TLS
    DNS-->>App: Valid network path or failure
    App->>Res: Authorized action with tenant identity
    alt Tenant, action, resource match
      Res-->>App: Success
    else Insufficient permissions
      Res-->>App: Denied + audit
    end
~~~

In practice, issuer/STS, network policy, and backend ACLs may live across different systems. **READY** at the service-binding level must be defined via application-identity checks, not merely provider available status.

## 15. Quotas, Rate Limits, and Preventing Noisy Neighbors

A shared service gains efficiency from pooling capacity. Yet when one tenant hogs resources, other users suffer degraded experiences despite unchanged workloads.

### 15.1. Forms of Contention

| Resource | Shared Capacity | How One Tenant Impacts Others |
| --- | --- | --- |
| PostgreSQL server | CPU, RAM, IOPS, disk, connections, locks | Heavy queries spike latency or exhaust connections |
| Cache cluster | Memory, CPU, bandwidth, eviction pool | Large keys evict other tenants' cached entries |
| Broker | Disk, partition/queue capacity, network throughput | Publish spikes, lag, or growing retention |
| Object storage account | Requests, account-level quotas, network/egress | Throttling or unexpected cost spikes |
| Shared observability | Metrics cardinality, log ingestion, dashboards | One chatty service inflates logging costs |
| Shared identity gateway | Token requests, connection/auth rate | Retry storms degrade credential issuance |

### 15.2. Types of Quotas

1. **Hard quota:** limit strictly enforced at the enforcement point.
2. **Soft quota/budget alert:** warns or suggests requesting an increase.
3. **Rate limit:** requests/sec cap within a window.
4. **Concurrency limit:** cap on simultaneously running tasks.
5. **Capacity reservation:** capacity dedicated to a tenant/tier where enforceable.
6. **Burst allowance:** temporary spikes permitted within bounds and duration.
7. **Fair scheduling:** distributing processing turns across tenants.
8. **Resource TTL:** preventing temporary test resources from lingering needlessly.

Not every provider supports all these primitives at tenant granularity. A **quota shown in the UI yet unenforced** becomes a false promise of fairness.

### 15.3. Three Isolation Levels to Measure Separately

| Level | Question | Test Example |
| --- | --- | --- |
| **Security isolation** | Can Tenant A read/write B's data? | Cross-tenant denial tests |
| **Performance isolation** | Does A spiking load push B's p95 latency past target? | Load test with bursty workload A |
| **Operational isolation** | Does A upgrading or deleting interrupt B? | Change simulation, blast-radius test |

A system can pass security isolation while failing performance isolation. Never let a single `"tenant isolated=true"` flag cover all three layers.

### 15.4. Controlled Noisy-Neighbor Experiment

Suppose a shared dev cache serves three apps. In a sandbox, app A increases writes:

- Record baseline p50/p95 latency, hit rates, and evictions per app.
- Keep workloads B/C relatively steady to observe impact.
- Ramp A's load within safe caps without disturbing production.
- Measure CPU/memory/network and quota/throttling behavior.
- Check whether alerts trigger before B/C breach thresholds.
- Reduce load and confirm recovery.
- Record the decision: tune quotas, split namespaces/instances, or use another tier.

Never run ad-hoc stress tests on a shared production cluster without a plan and authorization.

### 15.5. When Fairness Cannot Be Enforced

If an engine lets one tenant consume the entire connection pool, lacks per-tenant limits, or hides per-tenant usage, the platform team can:

- Restrict the shared offering to dev/test or small trust scopes.
- Introduce tested proxies/poolers/ACLs/capacity partitions if appropriate.
- Move heavy workloads to dedicated instances.
- Apply admission/usage quotas upstream where helpful.
- Avoid advertising per-tenant latency SLOs without evidence.

An honest shared offering publishes its isolation limits rather than just its low price.

## 16. Reliability, Blast Radius, and Per-Tenant SLOs

### 16.1. One Failure Domain Can Affect Many Applications

~~~mermaid
flowchart TD
    A["Shared broker cluster"] --> B["Queue App A"]
    A --> C["Queue App B"]
    A --> D["Stream App C"]
    E["Broker-level failure"] -.-> A
    F["Dedicated cluster App D"] --> G["Queue App D"]
    H["Provider region / identity / network dependencies"] -.-> A
    H -.-> F
~~~

The diagram shows:

- A shared-cluster outage affects A/B/C.
- Dedicated cluster D avoids internal broker failures of the shared cluster.
- Both shared and dedicated remain vulnerable to regional, identity, or network outages.

State failure domains explicitly at the **instance/cluster/zone/region/account/control-plane** levels rather than just slapping on a "dedicated" label.

### 16.2. Service SLIs Do Not Automatically Equal Application SLIs

| Layer | Example SLI | Who Monitors Primarily? |
| --- | --- | --- |
| IDP provisioning | Rate of binding requests reaching READY with right permissions | Platform product team |
| Managed resource | Availability, errors, replication, broker health | Provider/SRE/platform service owner |
| Tenant experience | Per-consumer latency, throttled requests, queue lag | App team + platform |
| Application business | Successful orders, accurate email delivery | Application owner |

A shared broker may hit its availability target while tenant B is throttled constantly. Watching only broker-level SLIs misses consumers failing to get service.

### 16.3. Defining SLOs for Shared Services

Illustrative example for a shared dev cache:

> "Over a 28-day window, requests from in-scope apps within quota meet published per-tenant availability/latency targets; provider/broker/shared-capacity errors are classified and counted per a unified contract."

Measurement conditions must be explicit:

- Measured per tenant or only in aggregate?
- Which requests count and which telemetry sources are trusted?
- When a tenant exceeds quota, is throttling counted as working by design?
- Does a shared-resource incident affect all in-scope consumers?
- Can availability be reported while ignoring data correctness?
- Do dedicated resources have different SLOs or just stronger capacity isolation?

Concrete SLO figures must be backed by infrastructure, load tests, runbooks, and real support—never lift provider marketing availability as an application promise.

### 16.4. Blast Radius and Recovery Prioritization

When a shared resource fails:

1. Identify affected tenants/apps and data.
2. Communicate status on a shared incident rather than leaving teams filing isolated unlinked tickets.
3. Evaluate workarounds/backpressure and failover per contract.
4. Prioritize recovery by impact severity and commitments, not merely who yelled first.
5. Investigate root cause: provider, noisy neighbor, config, tenant misuse, or policy.
6. Gather evidence to strengthen fairness/isolation or split tiers.

Sharing **does not mean** every tenant gets identical support if the contract defines tiers; yet prioritization decisions must be transparent rather than arbitrary.

## 17. Backup, Restore, Retention, and Data Obligations

Individual backup/restore capability is a decisive criterion—sometimes outweighing resource price.

### 17.1. Shared Databases and Single-Tenant Restores

When snapshots cover the entire instance:

- Restoring the whole snapshot rolls back other tenants' data.
- Recovering tenant A alone may require restoring to a side instance and exporting/importing.
- Other tenants' data may exist in the recovery environment; enforce strict access isolation.
- Meeting a tight RTO for A alone may be hard if manual steps are complex.
- Backup retention must satisfy the strictest data obligation inside the instance.

Promising "per-tenant restore" without the tooling and drills to execute it is an unproven promise.

### 17.2. RPO/RTO Concepts

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time when an incident occurs.
- **RTO (Recovery Time Objective):** target duration to restore service.
- **Backup:** mechanism preserving recoverable copies/points.
- **Restore drill:** executing recovery and verifying data/permissions/apps under defined conditions.

Replicas assist failover or reads yet do not protect against accidental deletion/logic corruption. Object versioning alone also does not replace a full backup and key-management strategy.

### 17.3. Conflicting Tenant Retention

Suppose:

- Team A keeps test assets up to 14 days.
- Team B stores records required for 3 years.
- Both place objects into the same bucket with a single lifecycle rule.

If the bucket policy deletes everything after 14 days, B's data is wrongfully wiped. If everything stays 3 years, A's data is kept beyond purpose. Evaluate provider-supported bucket/prefix lifecycles, tagging/retention rules, or separate resources by data class.

### 17.4. Encryption Key and Backup Ownership

In shared setups:

- Who manages keys for multi-tenant backups/snapshots?
- How far does each tenant's authority to request restores/exports extend?
- Who can view backup metadata or recovered environments?
- If team B needs a legal hold, does it disrupt team A unduly?
- When a tenant requests erasure, how are backups still containing their data handled under policy?

No single answer fits all laws or data types. Route complex cases to data-governance/security reviews instead of claiming shared handles everything.

## 18. Day-2 Operations: Sharing Changes How Upgrades and Maintenance Work

When multiple apps share one resource, an operator change can trigger a wide outage.

### 18.1. Operations with Different Impact

| Operation | Shared | Dedicated |
| --- | --- | --- |
| Engine upgrade | Can impact all tenants; needs broad compatibility review | Narrower app/instance scope, still has provider dependencies |
| Resize | Tenants may share benefits or disruptions | Decided per individual workload |
| Credential rotation | Avoid changing shared admin creds and breaking all consumers | Still needs rotation, yet owner/consumers are clearer |
| Backup/restore | May span multiple tenants' data | Clearer instance-scoped recovery |
| Delete | Never delete shared cluster when one tenant retires | Can delete dedicated resource after preflight |
| Monitoring | Requires per-tenant attribution and alerting | Resource metrics more direct |
| Capacity planning | Aggregate demand and fairness | Demand of one workload or team |
| Incident response | Many stakeholders and broad blast radius | Usually fewer stakeholders at instance level |

### 18.2. Shared Upgrades Need Reliable Consumer Inventories

Planning a broker or database engine upgrade on a shared instance requires:

1. List of tenants/apps/consumer bindings, owners, and contacts.
2. Client/driver/schema/extension versions in use.
3. Security/compatibility constraints across every consumer.
4. Migrations/canaries or a test environment with representative workloads.
5. Maintenance window, notices, and escalation.
6. Suitable backup/recovery plan; identify irreversible steps.
7. Per-tenant before/after outcome monitoring.
8. Decision log of residual risks.

Not knowing which tenants still use an instance is **a governance problem to solve before upgrading**, not an excuse to click Upgrade and hope.

### 18.3. Deleting a Tenant Is Not Deleting the Shared Backend

When team-orders retires:

- Revoke team-orders's service bindings.
- Handle databases/schemas/queues/topics/bucket prefixes **per ownership and retention**.
- Account for queues with messages, old bucket versions, backups, and legal holds.
- Keep the shared instance/cluster running if team-billing or other tenants still use it.
- Re-evaluate capacity, quotas, and chargeback after the tenant departs.
- Keep appropriate audits/tombstones and reconcile residual costs.

A portal Delete action must state **the exact resource scope**. "Delete my database" may mean dropping a logical database on a shared instance, not deleting the entire server.

### 18.4. Dedicated Decommissioning Must Avoid Orphans

Dedicated resources can be left behind when apps are deleted, especially separate backups or networks. Maintain owner/resource inventory, TTLs, deletion approvals, dependency checks, secret/network/backup cleanup, and billing reviews. Dedicated does not exempt lifecycle management.

## 19. Ownership, Support, and Operating Models

### 19.1. Responsibility Matrix

| Work | Application Team | Platform Team | DBA/SRE/Data Team | Provider |
| --- | --- | --- | --- | --- |
| Choose shared/dedicated | States workload, data, SLO, cost | Provides offerings and guidance | Assesses risk/supportability | Provides features/limits |
| Provision resource | Declares owner and intent | Eligibility, policies, workflows | Operates specialized components | Provisions backend |
| Tenant IAM/binding | Picks consumer and permissions | Enforces access profiles/audits | Reviews data access when needed | Enforces IAM/ACLs |
| Data/schema | Designs and manages app data | Templates and catalog refs | Advises/tunes per contract | Engine semantics |
| Shared capacity | Stays within quota, avoids unbounded load | Quotas/usage/fairness, capacity policy | Monitors, scales backend | Supplies capacity |
| Incidents | Reports app impact, throttles retries | Triages IDP and communicates | Restores cluster/broker/DB | Provider support |
| Restores | Identifies data and verifies business state | Requests/audits, workflow | Executes restore per ownership | Backup/restore mechanism |
| Cost | Evaluates usage/explains workload | Chargeback, budgets, lifecycle | Optimizes capacity | Billing facts |
| Tenant retirement | Confirms consumers/data | Revokes and cleans scoped resources | Retention/decommission as needed | Deletes backend |

For shared resources, assign both a **platform/infrastructure owner** and a **tenant/data owner**. In small setups one team might hold both hats, yet record the duties separately so deletion or restore authority stays unambiguous.

### 19.2. Multi-Tenant Support Contracts

A shared offering should clearly state:

- Single support entry point and incident channel.
- Who handles application logic bugs vs. cluster issues.
- SLOs/support hours and differences between dev/prod.
- Prioritization during noisy-neighbor events or major outages.
- Who approves higher limits and shared-to-dedicated migrations.
- Who can view per-tenant metrics and billing.
- When tickets escalate to provider/DBA/SRE.
- Incident communication rules protecting tenant privacy.

Never expose team B's logs to team A simply because both share one broker.

## 20. Designing Offerings in the Service Catalog

A useful catalog lets developers **choose by need** without memorizing provider topologies.

### 20.1. Sample Offerings

| Offering | Suitable Job | Committed Isolation | Clear Limits |
| --- | --- | --- | --- |
| **PostgreSQL Dev Shared** | Test databases, light load | Logical DB/schema + engine-scoped role | Shared compute/maintenance, quota, non-production |
| **PostgreSQL Production Dedicated** | Transactional workloads needing strong isolation | Instance/backup/tier per contract | No automatic multi-region or zero-downtime guarantee |
| **Cache Dev Shared** | Reproducible data, lower latency | ACL/keyspace if enforceable | Shared eviction/capacity, no durability promise |
| **Cache Dedicated Standard** | Caches with dedicated load/latency needs | Tiered instance/capacity | Higher cost, still requires fallback |
| **Work Queue Shared Broker** | Background jobs across dev teams | Queue ACLs/consumer identity | Shared broker, throughput/retention quotas |
| **Event Stream Dedicated Cluster** | Heavy load, separate maintenance/data controls | Scoped broker/cluster boundary | Complexity/TCO and on-call owner |
| **Private Object Bucket Shared Account** | File data fitting account policy | Per-team/app bucket and separate IAM | Shared account quotas and control plane |
| **Object Storage High-Isolation** | Data needing dedicated account/key boundaries | Account/project/key policy per contract | Cross-account ops/cost and availability dependencies |

Names are illustrative. **Never label an offering Production Dedicated if production support does not yet exist** just to make the catalog look impressive.

### 20.2. Minimum Package Card

Every offering needs:

- ID/version, owner team, supported/preview status.
- Intended job and unsuitable cases.
- Isolation boundary: what is shared, what is dedicated.
- Scope: runtime, environment, data class, region, tenant.
- Access profiles, networking, secret strategy, and key policy.
- Quotas/capacity, expected behavior when hitting limits.
- SLOs/reliability/failure domains and support owner.
- Backup/restore, data retention, lifecycle/TTL.
- Cost model, billing owner, and usage visibility.
- Create/bind/scale/upgrade/migrate/delete actions.
- Migration path when dedicated is needed or to reduce cost.
- Exclusions and assisted route.

### 20.3. Never Show Only "Shared Is Cheaper"

Developers need to know:

1. Does shared meet latency and quota limits?
2. Is this data allowed to co-reside with other tenants?
3. What are the shared upgrade schedule, failure domain, and backups?
4. If load grows, does moving to dedicated incur downtime/data migration?
5. Does dedicated actually provide dedicated on-call/SLOs?
6. Who pays and how can they see their own usage?

A price chart cannot substitute for a contract.

### 20.4. Recommended Defaults

Shared dev can be the default for experimental workloads with synthetic data, low capacity, and tolerance for shared failure domains. Yet whenever data classification, capacity, or SLOs exceed scope, the system should steer users toward dedicated/assisted options per policy.

**Defaults guide; they are not immutable rules.** Mandatory boundaries must be enforced server-side.

## 21. Self-Service APIs for Both Resource Types

A strong IDP can share one intent-driven API pattern while preserving meaningful differences in isolation.

### 21.1. Requesting a Shared Logical Database

~~~http
POST /v1/service-instances
Idempotency-Key: orders-db-shared-dev-001
Content-Type: application/json

{
  "offeringId": "postgresql-dev-shared",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "dataClassification": "synthetic",
  "sizePreset": "small",
  "tenantIsolationProfile": "database-per-service"
}
~~~

### 21.2. Requesting a Dedicated Instance

~~~http
POST /v1/service-instances
Idempotency-Key: orders-db-dedicated-prod-001
Content-Type: application/json

{
  "offeringId": "postgresql-production-dedicated",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "production",
  "dataClassification": "approved-production",
  "sizePreset": "production-standard",
  "isolationProfile": "dedicated-managed-instance",
  "recoveryTier": "approved-production-tier"
}
~~~

These payloads are illustrative; production requests may require approvals, quotas, recovery/maintenance contracts, and extra policies. Never accept a user submitting `isolationProfile=dedicated` as proof of an isolated resource.

### 21.3. Accepted Differs from READY

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-tenant-214
Content-Type: application/json

{
  "operationId": "op-tenant-214",
  "state": "PENDING",
  "offeringId": "postgresql-dev-shared",
  "statusUrl": "/v1/operations/op-tenant-214"
}
~~~

Declaring READY requires verifying:

- Resource/logical tenant created with the exact isolation profile.
- Owner/catalog/usage mappings registered.
- Quotas/capacity and data policies valid.
- IAM/DB grants and network/TLS accurate.
- Consumer identity connects with required permissions.
- Negative access checks confirm no cross-tenant touch via safe tests.
- Backups/lifecycle/monitoring attached per contract.

Provider reporting "cluster healthy" is not application READY.

### 21.4. Placement Branching Workflow

~~~mermaid
flowchart TD
    A["Developer requests resource"] --> B["Verify owner, workload, data class"]
    B --> C{"Mandatory isolation / recovery requirements?"}
    C -->|Shared insufficient| D["Dedicated / Assisted offering"]
    C -->|Shared eligible| E["Evaluate usage, quota, SLO, cost"]
    E --> F{"Shared fits and capacity sufficient?"}
    F -->|Yes| G["Shared logical tenant + binding"]
    F -->|No| D
    D --> H["Provision dedicated isolation profile"]
    G --> I["Verify permissions + connectivity + quota"]
    H --> I
    I --> J{"READY contract met?"}
    J -->|Yes| K["Register instance, metrics, owner, support"]
    J -->|No| L["FAILED/PARTIAL + reconcile + remediation"]
~~~

**Never silently auto-place** workloads in ways that change data residency or trust domains unexpectedly. When choices affect residency, cost, and support, surface them in requests/decision logs with appropriate approvals.

### 21.5. Idempotency, Partial Failures, and Concurrency

- Retrying the same request must not spawn duplicate schemas, broker namespaces, or dedicated clusters.
- If creating a logical tenant on a shared instance succeeds while binding fails, record partial state and retry binding safely.
- If a dedicated provider times out, inspect actual resources before recreating.
- If a tenant changes owners, evaluate policy shifts before acting.
- Scaling a shared cluster must consider all tenants and concurrency, never allowing one user to bypass change controls.
- Deleting a tenant removes only that tenant's logical resources after dependency checks.
- While a shared cluster is upgrading, lock incompatible changes and publish clear status.

## 22. TCO and the Economics of Shared vs. Dedicated

Compute billing alone does not tell the whole story. Factor in operations, headroom, backups, recovery, isolation controls, capacity buffers, and migration costs.

### 22.1. Cost Components

| Component | Shared | Dedicated |
| --- | --- | --- |
| Fixed compute/storage | Pooling spreads overhead | Each instance has minimum baseline capacity |
| Spare/headroom | Needed across many tenants and bursts | Sized per individual workload/tier |
| Backup/restore | Complex for per-tenant recovery | Clearer restore scope, yet more backups/jobs |
| IAM/policy isolation | Tenant ACLs/quotas to test and maintain | Still requires scoped IAM/networking |
| Observability | Needs per-tenant attribution and fairness | Resource-level metrics simpler |
| Ops/on-call | One incident impacts many tenants | More instances and versions to manage |
| Maintenance | Shared changes need broad coordination | Independent scheduling, yet more changes |
| Data migration | Splitting tenants can be complex | Rehoming/dedicated-to-shared also needs validation |
| Billing/chargeback | Must allocate usage/fixed costs transparently | Resource costs more direct |
| Support/incident impact | Noisy neighbors and common outages | Can narrow certain blast radii |

### 22.2. Illustrative Quantitative Model

Suppose **8 dev/test application teams** each need a small database for one month.

**Option A: dedicated instance per team** (illustrative currency units):

- Compute/storage per instance: 50 units/period.
- Amortized operations/monitoring per instance: 8 units/period.
- Total: 8 × (50 + 8) = **464 units/period**.

**Option B: shared database server with separate logical DBs**:

- Shared cluster capacity: 220 units/period.
- Operations/backups/monitoring: 75 units/period.
- Extra isolation/usage attribution and support: 35 units/period.
- Total: 220 + 75 + 35 = **330 units/period**.

Hypothetical difference:

\[
464-330=134\ \text{units/period}
\]

Meaning shared in this example costs less by roughly:

\[
\frac{134}{464}\times100\%\approx28.9\%
\]

**Model conditions:** Both options satisfy the same dev/test requirements and compatible data protection; no uncounted major incidents, migrations, egress, or surcharges occurred. Never apply these sample numbers to real products or clouds.

### 22.3. When Shared Can Cost More

Suppose two workloads sustain heavy load, forcing the shared cluster onto a higher tier with heavier guardrails/monitoring/custom quotas, raising total cost from 330 to 560 units/period. If dedicated still held at 464 under initial assumptions, shared now costs **96 units/period more**.

Yet assuming "dedicated cost stays unchanged" may also be unrealistic if those same two workloads needed larger dedicated instances too. Compare **at equivalent load and SLAs**, rather than holding old prices fixed after workloads shift.

### 22.4. Fair Shared-Cost Allocation

Illustrative formula:

\[
C_i=C_{\text{variable},i}+w_i\times C_{\text{fixed shared}}
\]

Where \(w_i\) is a fixed allocation weight summing to 1 across relevant tenants. Weights can reflect:

- Measured usage (CPU, storage, requests, bytes).
- Reserved capacity/quotas per tenant.
- Equal split for shared platform baseline when appropriate.
- Minimum platform fee plus variable usage.

Never allocate shared costs by an unrelated metric—such as charging all database costs by API call counts when storage dominates the bill. State clearly which shared costs cannot be metered separately and avoid double-counting.

### 22.5. Multi-Period TCO and the Cost of Change

A shared cluster may look cheap in month one yet require expensive tenant-splitting a year later if apps shared schemas. A dedicated instance may cost more initially yet cut migration risk and effort for isolation-sensitive workloads.

A 12–24 month evaluation can include:

- Build/integration and isolation architecture.
- Quarterly capacity forecasts.
- Backup/restore drills and retained backup costs.
- On-call/support/incidents.
- Software version EOL/migrations.
- Security audits and sensitive data controls.
- Opportunity cost during paused rollouts.
- Cost of moving from shared to dedicated when load shifts.

**TCO is more than the provider invoice.** However, when converting engineering hours into money, separate capacity released from real avoided spend to avoid inflated ROI claims.

## 23. Migrating Between Shared and Dedicated

A workload may start on shared dev and grow, or consolidate from dedicated to shared to optimize costs after load drops. Migration must be a **conditioned product journey**, not an arbitrary endpoint swap.

### 23.1. Signals to Split Off Shared

- Repeated quota breaches where the shared cluster cannot scale fairly.
- Proven noisy-neighbor SLO misses.
- Data class/retention/restore needs demanding a different boundary.
- Independent version/maintenance schedules becoming vital.
- Volume large enough that dedicated achieves better TCO.
- Security policies or audits mandating separation.
- One tenant dominates load and threatens peers.

### 23.2. Stateful Tenant Migration Steps

~~~mermaid
flowchart TD
    A["Assess rationale and owner"] --> B["Backups/consistency, data class, RPO/RTO"]
    B --> C["Create target dedicated/shared per policy"]
    C --> D["Bind identity, network, keys + monitor"]
    D --> E["Initial data copy / replay / migration"]
    E --> F["Sync/catch-up + validation"]
    F --> G["Canary/readiness + cutover approval"]
    G --> H["Switch endpoint/binding or routing"]
    H --> I["Monitor app, data integrity, cost"]
    I --> J{"Criteria met?"}
    J -->|Yes| K["Retire old tenant per retention"]
    J -->|No| L["Recovery / rollback per real feasibility"]
~~~

### 23.3. Verification Points

| Topic | Risk | Control |
| --- | --- | --- |
| Data consistency | Split writes and missing/duplicate records | Replication/cutover strategy, validation |
| Schema/client | Incompatible engine/version/driver | Preflight, integration tests |
| Identity | Consumers still use old creds/excess rights | Planned rebind/rotate/revoke |
| Network/TLS | New endpoint uses different route/cert | Runtime connectivity probes |
| Queues | Lingering messages, offsets/DLQs | Drain/replay/idempotency per semantics |
| Caches | Warm-up spikes source load | Warm-up/fallback and rate controls |
| Object storage | Keys/versions/retention/metadata change | Checksums, ACLs, lifecycle audits |
| Backups | Recovery points or legal holds dropped | Data owner sign-off, test restores |
| Billing | Old and new run concurrently | Dual-run budget and decommission milestone |
| Rollback | Cannot revert to old state post-cutover | Publish limits and recovery plan |

### 23.4. Cutover Is Not Always Reversible

Once an app writes to a new database, rolling back to the old database without reverse sync loses data. Once queue consumers ack messages on a new broker, flipping endpoints back can duplicate or drop processing.

Never write "rollback: flip DNS back" as a blanket guarantee. Define when rollback stays safe and when you must switch to **forward-fix/recovery**.

### 23.5. Consolidating Dedicated Back into Shared

Check especially carefully:

- Does data classification allow co-residency?
- Do key policies, backup retention, and restore granularity fit?
- Do existing tenant names collide?
- Can per-tenant usage be measured and quota-enforced?
- Can the workload tolerate a shared failure domain or maintenance schedule?
- Did the app owner agree to the revised SLO/cost/operational contract?

Never move a workload to shared solely because CPU ran low for a couple of weeks.

## 24. A Decision Process Combining Hard Gates and Scoring

Use a **two-tier decision process**:

1. **Mandatory gates:** security/data policy, tenancy isolation, ownership, backup/recovery, support capability, data residency.
2. **Trade-off comparison:** usage, SLOs, capacity, cost, blast radius, operations, and migration complexity.

### 24.1. Mandatory Gates

~~~text
function chooseOffering(workload):
    if not hasTrustedOwner(workload):
        return "NEEDS_OWNER"

    if not dataPolicyApproved(workload):
        return "REVIEW_DATA_POLICY"

    eligible = listOfferingsSupporting(workload.environment,
                                      workload.dataClass,
                                      workload.requiredIsolation,
                                      workload.requiredRecovery)

    if eligible is empty:
        return "ASSISTED_OR_NEW_OFFERING"

    return compareOptions(eligible,
                          workload.capacity,
                          workload.sloNeeds,
                          workload.totalCost,
                          workload.operationalRisks)
~~~

This is product-decision pseudocode, not a production policy engine. Real systems must also check identities, allowed regions, quotas, runtimes, change controls, TTLs, and decision logs.

### 24.2. Weighted Matrices Are Secondary Tools

After passing gates, score fit from 1–5 across dimensions such as:

| Criterion | Example Weight | Shared Option | Dedicated Option |
| --- | ---: | ---: | ---: |
| Cost/TCO | 25% | 5 | 2 |
| Isolation/failure domain | 25% | 3 | 5 |
| Steady performance | 20% | 3 | 5 |
| Operational ease | 15% | 4 | 3 |
| Change/migration flexibility | 15% | 3 | 4 |

Illustrative scores:

\[
S_{\text{shared}}=0.25\times5+0.25\times3+0.20\times3+
0.15\times4+0.15\times3=3.65
\]

\[
S_{\text{dedicated}}=0.25\times2+0.25\times5+0.20\times5+
0.15\times3+0.15\times4=3.80
\]

Here dedicated leads by **0.15 points**—a margin narrow enough to test sensitivity and review evidence before committing heavily. **Scores can never override mandatory gates**, and 1–5 ratings are subjective assumptions that must be documented.

### 24.3. Sensitivity Testing Instead of Blindly Trusting One Number

If shared costs rise upon cluster upgrade, the winner can flip. If the workload is interruptible dev/test, isolation/performance weights might be lower. If data policy mandates account isolation, no scoring table makes a shared account valid.

Decision records should capture:

- Requirement evidence.
- Checked gates/constraints.
- Uncertain assumptions.
- Selected option and rejected alternatives.
- Criteria to revisit when needs evolve.
- Owner and authorized approver.

## 25. Measuring Shared/Dedicated Value by Tenant and Job Outcome

A shared offering can see high adoption due to low cost, yet if small tenants suffer throttling or slow restores, **high adoption does not prove value**. A dedicated offering may have lower creation counts while reliably serving workloads requiring strong isolation.

### 25.1. Building a Usable-Outcome Funnel

| Quantity | Meaning | How to Count |
| --- | --- | --- |
| **Demand** | Independent resource/job need | Deduplicate retries, classify resource and purpose |
| **Eligible scope** | Need fitting offering and data policy | Include needs not yet using the IDP |
| **Adopted** | User selects self-service | By journey ID, not clicks |
| **Verified READY** | Resource/binding/isolation meet criteria | Provider + workload identity + guardrails |
| **Self-service completed** | Completed without platform engineers acting for user | Track support interventions separately |
| **Out of scope** | No fitting offering yet | Do not treat as policy violations |
| **Denied** | Request violates mandatory rules | Measure decision correctness |
| **Migration completed** | Cut over and verified, source handled properly | Not merely target instance exists |
| **Decommission completed** | Deleted at right scope, residuals resolved | Do not count DELETE accepted as done |

### 25.2. Example Denominator Chain

In a month, there are **240 resource-creation requests** from application teams, deduplicated of retries:

- 180 fall within supported shared/dedicated packages.
- 135 of 180 choose IDP self-service.
- 117 of 135 reach READY with the proper isolation profile without platform intervention.
- 18 IDP journeys fail on binding, quota, or provider errors.
- 60 needs lie out of scope, such as unsupported data classes or regional DR.

| Metric | Formula | Result |
| --- | --- | ---: |
| Coverage | 180 / 240 | **75%** |
| In-scope adoption | 135 / 180 | **75%** |
| Success among IDP starts | 117 / 135 | **86.7%** |
| In-scope self-service completion | 117 / 180 | **65%** |
| Share of total demand self-served | 117 / 240 | **48.75%** |

Do not cite **86.7% success** alone as proof that nearly 90% of all needs are served. Segment shared and dedicated from the start: if dedicated journeys are few, a high shared success rate hides dedicated package quality.

### 25.3. Three-Dimensional Scorecard

| Dimension | Metric | Product Question |
| --- | --- | --- |
| **Experience** | p75 request-to-READY | How long before a developer can use the resource? |
| **Experience** | First-try right-offering selection rate | Does the catalog explain isolation/limits clearly? |
| **Experience** | Self-resolution rate on policy/quota errors | Is remediation concrete enough? |
| **Isolation** | Confirmed cross-tenant access violations | Are permissions truly separating tenants? |
| **Isolation** | Policy false-positive count | Are guardrails blocking valid requests? |
| **Isolation** | B's SLO misses during A's bursts | Are noisy neighbors managed? |
| **Isolation** | Incidents with multi-tenant blast radius | Is the shared failure domain acceptable? |
| **Reliability** | p95 latency, per-tenant throttling, queue lag | Are tenants meeting service targets? |
| **Reliability** | Per-tenant restore drill success | Is data protected at the right scope? |
| **Operations** | On-call toil and change-related incidents | Does sharing complicate support? |
| **Cost** | Resource utilization and cost per successful job | Is pooling delivering value? |
| **Cost** | Idle/expired resources, backup residual costs | Are cleanup/lifecycle effective? |
| **Governance** | Tenant resources with owner, quota, data class | Is ownership accurate? |
| **Migration** | Shared/dedicated migrations passing cutover & cleanup | Is there operational lock-in? |

### 25.4. Per-Tenant SLIs Need a Reliable Measurement Source

When providers expose only cluster-wide metrics, exercise caution before claiming "each tenant's latency is guaranteed." Some systems measure via proxies, query tags, consumer groups, app spans, or resource-level metrics; each carries trade-offs in accuracy and cost.

A solid metric contract needs:

- Numerator/denominator and measurement window.
- Authorized tenant resource identity or labels.
- Included and excluded operations.
- Sampling limits and missing-telemetry handling.
- Metric owner, alerts, and threshold actions.
- Privacy: never leak another tenant's data or traces.

### 25.5. Qualitative Evaluation of Experience

Ask developers:

- Why did they choose shared or dedicated?
- Do they understand which layers are shared and which are dedicated?
- When throttled, can they distinguish quota enforcement from provider outages?
- Does the catalog describe backups, restores, and maintenance accurately?
- Do they have a path to switch tiers?
- When another tenant triggers an incident, do they know which support channel to use?

Provider metrics never replace observing real user tasks.

## 26. Comprehensive Scenario: Designing Three Service Layers for a Multi-Team Org

**Hypothetical context:** Hai Dang Company has 24 application teams; the platform offers a service catalog, templates, self-service APIs, managed databases, caches, brokers, and object storage. Four teams present distinct profiles:

| Team | Workload | Characteristics |
| --- | --- | --- |
| **team-lab** | Many preview environments for sample APIs | Synthetic data, frequent create/delete, low load |
| **team-orders** | Production ordering | Durable transactions, high reliability and recovery needs |
| **team-media** | Product image uploads and background processing | Large object storage, bursty queues, many workers |
| **team-analytics** | Reporting and read analytics | Needs approved data access; scheduled workloads |

Platform contracts define two primary tiers:

- **Dev Shared:** shared backend in dev/test; quotas and synthetic data; business-hours support per offering.
- **Production Dedicated/High-Isolation:** for workloads with specific isolation, recovery, and support needs; never implies multi-region DR unless proven.

Packages must pass security/data review, piloting, and operational readiness before being called supported.

### 26.1. Per-Resource Decisions

| Need | Suggested Approach | Rationale | Guardrails |
| --- | --- | --- | --- |
| team-lab test DBs | Shared PostgreSQL server, separate DB/schema | Many small environments, cost pooling | Roles, per-team quotas, TTL, dev backup policy |
| team-orders production DB | Dedicated managed DB instance | Independent data/restore/capacity needs | Private IAM, DR plan, restore drills, owner |
| team-lab cache | Shared cache with enforced ACLs | Reproducible data, low load | TTL, memory/quotas, fallback |
| team-media image queue | Shared broker with dedicated queue if load tests pass | Bursts manageable via quotas | Producer/consumer ACLs, rate limits, DLQ |
| team-media object storage | Dedicated bucket in supported account | Clear lifecycle/retention and access policy | Encryption, private, scoped identity, egress budget |
| team-analytics reports | Read-only data contract instead of DB admin rights | Data requires owner approval | Approved view/replica/API, expiry, audit |

If team-media's queue drives excessive load causing peers to miss SLOs, they can migrate to a dedicated broker/higher tier. **Decisions are not permanent**, yet migration cost should be factored in up front.

### 26.2. A Day with a Noisy-Neighbor Incident

Assume:

1. team-media ships a new image-processing feature, multiplying message volume into the shared broker.
2. Disk/network pressure builds on the broker; team-lab's dev queue suffers high latency.
3. team-lab contacts support about queue slowness while the provider reports the cluster is still up.
4. The shared dashboard lacks per-tenant metrics, delaying identification of the load source.
5. The platform team mitigates via quota/rate controls and coordinating burst throttling without arbitrarily deleting messages.
6. Post-incident, they add per-tenant attribution, lag alerts, and capacity reviews.

**Lesson:** Incidents occur even when cross-tenant data ACLs are completely accurate. Security isolation and performance isolation must be measured separately.

### 26.3. Post-Incident Design Options

The platform team evaluates three choices:

| Option | Benefit | Risk/Cost |
| --- | --- | --- |
| Keep shared broker + add quotas/fairness | Avoids moving many consumers | Requires enforceable controls and load tests |
| Split high-volume queue to dedicated broker | Shields internal shared broker | New broker cost, migration, on-call |
| Move workload to another supported managed queue | May suit workload patterns better | API/semantics, IAM, and operations change |

Decide based on measured throughput, per-tenant p95 latency, retries/DLQ, SLOs, and TCO. Never spin up a new broker solely as a knee-jerk postmortem reaction, nor deny splitting when risk evidence is clear.

### 26.4. An Illustrative Migration for team-orders

team-orders prototyped on shared dev PostgreSQL and prepares for production.

Instead of just bumping size on the shared resource:

1. Choose the Production Dedicated offering with verified backups/restores.
2. Create a production workload identity separate from dev.
3. Use approved migration data; never copy sensitive production data casually back to dev.
4. Create the dedicated production DB; check schemas/drivers.
5. Bind production order-api with proper DML rights; migration jobs hold separate DDL rights.
6. Configure monitoring, backups, and restore drills per tier.
7. Test failover/connection behavior within policy bounds.
8. Shift traffic in a controlled way and monitor business outcomes.
9. Revoke unneeded permissions; retain the old resource per retention, then clean up.

**Production is not shared dev plus extra CPU.** Data policies, reliability, IAM, support, and recovery contracts must all be defined.

### 26.5. Product Review After One Cycle

Suppose 40 eligible resource requests ran in the pilot:

- 32 self-served to READY.
- 5 failed on IAM/binding/networking.
- 3 slowed down due to shared capacity.
- 2 cross-tenant access tests were rightly denied.
- 4 expired dev instances remained uncleaned.
- One new production database type still lacked a restore drill.

Do not simply report "80% completion, launch production now." Instead:

- Fix binding failures and shared capacity first.
- Complete TTL cleanup and ownership checks.
- Prove cross-tenant denial across all critical actions.
- Run restore drills before claiming production recovery support.
- Define per-tenant SLOs and over-quota behavior.
- Keep the pilot scoped until guardrails pass.

**80% here = 32/40**, an illustrative cohort outcome, not proof that the entire org gets the same rate.

## 27. Incident Response and Runbooks for Shared Capacity

When one tenant disrupts a shared cluster, avoid two mistakes: **blaming a team without evidence** and **opening broad permissions to recover faster**.

### 27.1. Minimum Runbook

1. Confirm incident scope: affected tenants, resource type, operations, and business impact.
2. Check provider-level health and tenant-level indicators.
3. Identify time windows, workload spikes, deploys, and quota breaches.
4. Separate capacity exhaustion, IAM failures, network disruptions, and app bugs.
5. Apply mitigations within approved permissions and runbooks.
6. Never delete another tenant's queue messages, cache keys, or DB data to "free capacity" without data evaluation.
7. Notify affected tenants without leaking sensitive info from the load-causing tenant.
8. Verify recovery via per-tenant/app SLIs, not merely cluster healthy status.
9. Document timeline, root-cause hypotheses, contributing factors, and uncertainties.
10. Assign action owners: quotas, isolation tiers, dashboards, load tests, offering scopes, and migrations if needed.

### 27.2. Incident Classification

| Signal | Hypothesis | Check Needed |
| --- | --- | --- |
| High shared DB CPU, all apps slow | Query/capacity contention | Per-owner query/connection attribution |
| Broker healthy yet one queue lags | Slow consumer/downstream | Consume rate, retries, DLQ, downstream limits |
| All queues lag together | Broker capacity/network | Ingest/egress, disk, provider status |
| Cache misses rise across apps | Shared eviction or failover | Memory, key churn, source load |
| Bucket requests return 403 for one team | IAM/prefix/credentials | Role, action, expiry, owner |
| Cluster outage hits all tenants | Shared failure domain | Provider, network, DNS, shared dependencies |
| One app suddenly sees another team's data | Security isolation incident | Revoke/isolate, incident process, audit |

### 27.3. User Communication

A transparent notice might say:

> "The shared dev queue service is experiencing elevated processing latency affecting some consumers. We have isolated the issue to broker capacity and are applying load controls per runbook. Messages may be redelivered under the offering's delivery semantics; applications should maintain idempotency. Please check the linked dashboard and support route for per-queue status."

Never claim zero data loss, confirmed loss, or recovery ETA without evidence. Never disclose another tenant's sensitive identity or traffic unnecessarily.

## 28. Anti-Patterns: Decisions That Look Simple Yet Are Hard to Undo

| Mistake | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| Shared means all apps share one credential | Zero data/ACL boundaries | Separate identities and permission profiles |
| Dedicated means isolated physical server | Misrepresents isolation | Publish actual instance/cluster/account layer |
| Relying on cache key prefixes as security boundary | Prefixes may go unenforced | Real ACLs, negative tests, or separate instances |
| Sharing one DB schema across all microservices | Schema/migration and write coupling | Clear data owners, schema/DB/API contracts |
| Tenants sharing a DB admin role | Can alter other tenants' data | Least-privilege roles and migration identities |
| Treating shared broker as a public topic | Data leaks and misrouting | Scoped ACLs/retention/consumer groups |
| Adding workers on queue lag without checking downstream | Retry storms and wasted resources | Backpressure, processing metrics |
| One shared bucket with conflicting retention | Premature wipes or over-retention | Data-class policies and proper isolation |
| Measuring only cluster availability | Hides per-tenant noisy neighbors | Per-tenant SLIs/quotas/latency |
| Enforcing quotas only in the form | Clients can bypass; capacity unprotected | Server/provider enforcement |
| Giving shared and dedicated identical SLOs when reality differs | False expectations | Evidence-backed tiered contracts |
| Dedicated cluster for every dev app | Underutilization, cost, and ops toil | Guardrailed shared dev packages |
| Making every production app shared to save money | Fails risk/availability needs | Hard gates and scenario reviews |
| Splitting shared bills equally across all teams | Chargeback ignores load/quotas | Transparent fixed + variable attribution |
| Backing up shared instance while promising 10-min per-tenant restore | Fake RTO | Drills, export/restore paths, or dedicated |
| No owner on shared resources | Nobody approves changes/deletions | Infra owner and data/tenant owners |
| Allowing one team to delete a shared cluster via self-service | Huge blast radius | Tenant-scoped deletion and approvals |
| Upgrading shared engine without knowing consumers | Breaks compatibility | Dependency inventory, phased upgrades |
| Moving a tenant to dedicated just by flipping DNS | Data inconsistency and credential issues | Planned migration, verification, cutover |
| Shared incidents masked by aggregate averages | Harmed cohorts stay invisible | Segmented scorecards and incident reviews |
| Choosing by score even when policy forbids | Bypasses mandatory constraints | Mandatory gates before trade-offs |
| Not publishing isolation limits | Developers misunderstand guarantees | Offering card: shared/dedicated per layer |
| Deleting dev data on TTL without checking owners | Can break batches/DR/tests | Confirmations, retention, lifecycle reviews |

## 29. Exercise: Choosing Architectures for Four Workloads

**Hypothetical context:** A company has 18 application teams, managed PostgreSQL, cache, a message broker, and object storage. The IDP has SSO, workload identities, a service catalog, templates, IaC, quotas, and telemetry, yet **still lacks a per-tenant latency dashboard** for the broker.

New requirements:

- **A — Sandbox API:** 10 test environments per month, synthetic data, no HA needed, wants auto-deletion after 14 days.
- **B — Order Production:** transactions with protected data, requires independent restores and maintenance isolated from other apps.
- **C — Media Processor:** 4 apps publish to a queue in bursts; consumers process images and call a rate-limited downstream API.
- **D — Analytics:** needs to read approved views from the order domain, forbidden from modifying schemas.
- **E — File Archive:** data must be kept long-term per data policy, whereas the shared bucket currently deletes test objects after 30 days.

In one period, there are 160 resource-creation requests after deduplicating retries: 120 fall under supported packages, 90 of 120 choose the IDP, and 72 of 90 reach READY with the right permission/isolation profile without platform intervention.

### 29.1. Tasks

1. Choose shared or dedicated for A's and B's databases; state clearly **shared/dedicated at which layer**.
2. For B, list **mandatory** criteria on data policy, backup/restore, failure domain, and support before considering price.
3. Design a queue offering for C: topology, producer/consumer ACLs, quotas, fairness, DLQs, and monitoring.
4. Distinguish sharing D's **data** from co-locating on a database instance; propose permissions/read contract.
5. For E, explain why the current lifecycle fails and propose another boundary/retention model.
6. Design one negative authorization test each for database, cache, queue, and object storage without real deletions.
7. Build a comparison table for shared vs. dedicated across cost, SLO, isolation, blast radius, backups, migrations, and owners.
8. Calculate coverage, in-scope adoption, success on IDP starts, in-scope self-service completion, and share of total demand self-served.
9. If the broker suffers a noisy-neighbor incident, define four SLIs/guardrails to measure and a short remediation runbook.
10. Design API requests for a shared queue and a dedicated database; highlight idempotency, ownership, and READY.
11. Propose a plan to migrate C's queue from shared to dedicated if load tests prove shared cannot keep up.
12. Build a hypothetical TCO for 6 teams using shared vs. dedicated DBs, noting fixed/variable costs and at least two uncertain assumptions.
13. Distinguish deleting one tenant's logical database from deleting a shared cluster, and list retention/dependency checks.
14. State criteria for when **not** to create a new offering, instead adjusting quotas/presets or fixing UX.

### 29.2. Calculation Hints

\[
Coverage=120/160=75\%
\]

\[
Adoption_{\text{scope}}=90/120=75\%
\]

\[
Success_{\text{started}}=72/90=80\%
\]

\[
SelfService_{\text{scope}}=72/120=60\%
\]

\[
SelfService_{\text{overall}}=72/160=45\%
\]

80% success among IDP selectors does not mean 80% of total org demand is served. If most dedicated requests were rejected due to a missing supported tier, surface that by segmenting per offering rather than hiding it under a shared percentage.

### 29.3. Solution Hints

**A:** Shared dev DB/schema/instance within quota is a strong fit if isolation is enforced, data is synthetic, and TTL/cleanup are safe. Not every preview environment requires its own cluster.

**B:** A dedicated production instance or stronger boundary fits when independent restores, failure domains, and governance are verified. Still check shared dependencies and real recovery feasibility; "dedicated" does not create an SLA by itself.

**C:** A shared broker works only if quotas, per-tenant metrics, fairness, and downstream rate limits are managed. If C's bursts hurt peers, there is evidence to split or use a specialized package; still handle consumer idempotency/DLQs.

**D:** Use a read-only view/API/data-sharing contract approved by the resource owner, with a separate identity, audit, and expiration. Never use order-api's runtime DB credentials.

**E:** Needs a separate boundary/lifecycle or retention rules accurately enforced by data class; a 30-day wipe rule cannot apply to long-retention records.

**TCO:** Compare at equivalent service scope and reliability, including fixed capacity, variable usage, monitoring, security, backup/restore, support, migration, and lifecycle. Never call shared cheaper solely because instance count is lower.

## 30. Checklist Before Publishing a Shared/Dedicated Offering

| Question | Required Evidence |
| --- | --- |
| Are tenants defined consistently? | Clear team/app/customer identity and owner |
| Is shared platform distinguished from shared data? | Contract states exact shared layers |
| Dedicated at which level? | Logical DB, instance, cluster, account, or key |
| Are scope and exclusions clear? | Environment, data class, runtime, region, tier |
| Are mandatory isolation gates enforced? | Policies evaluated before creation |
| Are trust boundaries and data-owner reviews present? | Authn/Authz, approvals for cross-team |
| Do service bindings have dedicated identities? | Consumer, resource, action, and lifecycle |
| Are shared admin credentials avoided? | Least privilege and secret management |
| Are network/TLS/private access accurate? | Positive connectivity and negative tests |
| Does shared DB enforce schema/role isolation? | Grants, owner, and forbidden actions denied |
| Can shared cache enforce ACLs/quotas? | Command/keyspace and noisy-neighbor tests |
| Does shared broker enforce queue/topic/consumer entitlements? | Publish/consume ACLs, DLQ, and retention |
| Does shared bucket enforce prefix/bucket IAM? | Object permissions and per-class lifecycles |
| Are per-tenant usage/metrics measurable? | Latency, throughput, errors, throttling |
| Were capacity and noisy neighbors tested? | Load tests within safe bounds |
| Are SLOs and failure domains published? | Per tenant/tier, not just provider SLA |
| Was backup/restore isolation verified? | Restore drills and retention contracts |
| Are infrastructure and data owners defined? | Infra owner, data/tenant owner, and support route |
| Are capacity headroom and quotas present? | Enforced limits and increase path |
| Does TCO include support and migration? | Fixed, variable, backup, and residual costs |
| Are shared chargeback assumptions explicit? | Usage metrics and allocation method |
| Do APIs include idempotency and READY verification? | Retries do not duplicate or misgrant |
| Does deleting a tenant differ from deleting a cluster? | Scope, dependencies, data safety, and approvals |
| Is there a tier-transition path? | Migration/cutover/rollback limits |
| Is there a version/upgrade plan for shared consumers? | Compatibility inventory and notices |
| Is cost fairness checked? | Noisy tenants do not inflate peers' bills unfairly |
| Are incident communications scoped properly? | Tenant impact without cross-tenant leaks |
| Are scorecards segmented by offering/cohort? | Coverage, adoption, completion, SLO, cost |
| Are scores prevented from overriding security policies? | Mandatory gates never offset by points |
| Did pilot and guardrails pass? | Developers completed jobs with isolation proof |

## 31. Key Takeaways

- **Shared vs. dedicated is not a binary choice across all layers.** Specify whether **instances, clusters, accounts, networks, keys, schemas, queues, buckets**, or only management planes are shared.
- **Sharing infrastructure does not automatically permit sharing data.** Identities, ACLs/IAM, networking, policies, ownership, and app authorization must be enforced independently.
- **Dedicated does not mean isolated physical servers, absolute security, or zero common-mode failures.** Evaluate actual boundaries and remaining shared dependencies.
- Selection must pass **mandatory gates for data policy, trust, isolation, recovery, and support** before comparing cost/performance.
- Shared databases can isolate DBs/schemas while sharing CPU/IO/connections, upgrades, and restores; shared caches need eviction/fairness controls; shared brokers need queue/topic ACLs and capacity; object storage needs compatible bucket/prefix policies and retention.
- **Noisy neighbor** is a performance-isolation failure that occurs even when access isolation works. Use quotas, rate limiting, per-tenant telemetry, capacity planning, and load testing.
- Shared SLOs should reflect **per-tenant experience**, not just cluster health. Know the blast radius and recovery constraints.
- Backup/restore, retention, migrations, and deletions differ between shared and dedicated. Never delete a shared backend just because one application stops using it.
- The service catalog must publish **isolation profiles, permissions, quotas, tiers, SLOs/support, failure domains, costs, and migration paths** so developers choose wisely.
- **TCO** includes fixed/variable usage, security, support, backups, incidents, migrations, and lifecycles. Never claim shared is always cheaper or dedicated is always more reliable.
- A mature IDP provides self-service paths to **create, bind, scale, switch tiers, operate, and decommission** with clear owners, without trading guardrails for adoption.

**Self-check question:** Two applications have isolated data permissions on a shared broker, yet when one multiplies publishing tenfold, the other's consumers routinely breach latency targets. What additional evidence, limits, SLIs, and architectural decisions do you need before concluding they must split onto a dedicated broker?
