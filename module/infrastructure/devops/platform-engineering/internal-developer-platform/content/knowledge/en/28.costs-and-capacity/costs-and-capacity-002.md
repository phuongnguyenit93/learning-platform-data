# Distinguishing Shared Platform Costs from Application Resource Costs

A company operates hundreds of services on a shared Kubernetes platform. The platform team pays for the cluster, ingress, service mesh, observability, CI runners, and the developer portal. Application teams additionally provision databases, caches, object storage, queues, and compute for individual services. When reviewing the bill, the checkout team assumes their costs are just their databases and pods, while the platform team books the entire cluster under its own budget. Finance sees that total spend reconciles, yet cannot explain which service consumes capacity, which portion is shared platform cost benefiting everyone, and which portion arises from a specific application.

This is the challenge of distinguishing **shared platform costs** from **application resource costs**. The two groups are interrelated, yet should neither be lumped together nor pushed entirely onto one side. Treating every shared service as platform overhead makes application economics appear artificially low. Charging every platform cost down to applications can strip the platform team of its ability to invest in shared capabilities. Counting both node bills and pod usage as separate charges causes the organization to double-count the same spend.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is designed as **an internal product** helping developers self-create services, provision resources, and deploy via golden paths. The service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience metrics must deliver an understandable cost model: who owns a capability, who consumes resources, what gets allocated, and who is accountable for optimization.

Core principle:

> **Classify costs by function and consumption scope before allocating. Dedicated costs attach directly to the owning application or platform; shared costs sit in cost pools with clear owners and drivers; every dollar is counted exactly once in total spend.**

## 1. Why Separate the Two Cost Groups?

Platform and application teams view the same infrastructure from two different angles:

- **Platform team** builds and operates shared capabilities: clusters, networking, identity, CI/CD, service catalog, policy, observability, and automation.
- **Application team** builds products: APIs, workers, databases, queues, storage, caches, and integrations serving business domains.
- **Finance/FinOps** needs total costs, cost centers, allocation rules, budgets, and forecasts.
- **Engineering leadership** needs to distinguish costs that build shared capabilities from costs that scale with a specific application's traffic or features.

Without a clear separation:

1. The platform team may be viewed as a "cost center burning money" because it holds the entire shared cluster bill.
2. Application teams fail to see the true cost of shared databases, gateways, logs, or CI.
3. Optimizing an application might merely shift costs into the platform pool without lowering total spend.
4. Budgets and quotas fail to reflect who actually controls consumption decisions.
5. Services become hard to compare because teams account for shared costs differently.

The goal is **transparent accountability and cost drivers**, not creating extra internal invoices. Showback may suffice for some organizations; chargeback demands tighter controls and accuracy.

## 2. Separating Along Two Axes: Function and Consumption Scope

A common mistake is equating "platform cost" with "shared cost" and "application cost" with "dedicated cost." In reality, there are four cases:

| Function | Consumption Scope | Example | Treatment |
| --- | --- | --- | --- |
| **Platform** | Dedicated | Dedicated control-plane database, build runner serving only the platform team. | Attributed directly to platform cost. |
| **Platform** | Shared | Developer portal, policy engine, shared cluster control plane. | Held in platform pool or partially allocated per policy. |
| **Application** | Dedicated | Dedicated database for orders-api, dedicated bucket for a service. | Attributed directly to application cost. |
| **Application** | Shared | Database cluster shared across multiple application services, shared cache. | Placed in an application resource pool and allocated by consumer usage. |

**Platform/application describes function and ownership; dedicated/shared describes consumption scope.** These two axes must be stored separately in metadata and the cost model.

### Example

A managed PostgreSQL cluster operated by the platform team to provide database-as-a-service is a platform-managed capability. However, each database/schema inside it may be used exclusively by one application service. The cluster baseline can be a platform shared cost; per-database compute/storage/query consumption can be allocated as application resource costs.

## 3. Defining the Cost Groups

The following taxonomy can be used:

| Group | Definition | Example |
| --- | --- | --- |
| **Platform baseline** | Minimum cost required to provide platform capabilities. | Control plane, portal, minimum cluster capacity. |
| **Platform variable** | Costs scaling with consumer count or platform capability usage. | Build minutes, policy requests, platform-service log ingestion. |
| **Application direct** | Resources dedicated to a single application/environment. | Dedicated DB, bucket, VM, load balancer. |
| **Application shared** | Resources owned by an application domain or pool but consumed by multiple services. | Shared database cluster for a domain. |
| **Shared infrastructure** | Organization-wide infrastructure serving multiple platform/application domains. | Transit network, central DNS, security logging. |
| **Unallocated/unknown** | Owner, consumer, or allocation driver not yet determined. | Billing line item lacking resource mapping. |
| **Retained/idle** | Resources still incurring costs despite low activity or policy holds. | Snapshots, idle DBs, incident evidence stores. |

You do not need exactly seven accounting cost centers. These are **analytical cost pools**; mapping to finance cost centers varies by organization.

## 4. Who Owns, Who Operates, and Who Consumes?

Ownership is not identical to consumption. The platform team may operate a database cluster while application teams consume databases. A cloud team may own the network account while both platform and applications use it.

| Role | Question to Answer | Example |
| --- | --- | --- |
| **Resource owner** | Who has authority to modify/delete the resource? | Platform database team. |
| **Operator** | Who patches, monitors, backs up, and handles incidents? | Database SRE. |
| **Capability owner** | Who defines the product/service and SLO? | Internal platform team. |
| **Consumer** | Who uses the capacity or API? | orders-api, catalog-api. |
| **Cost owner** | Who is accountable for budget and variance? | Finance-designated team/cost center. |
| **Data owner** | Who decides retention and data handling? | Domain dataset owner. |

One resource can have multiple consumers but only one resource owner. One cost pool can have a central budget owner while consumer owners are accountable for their allocated shares.

### Accountability Must Match Control

Do not charge a team by CPU usage if that team cannot adjust workload requests, scaling policies, or the code driving usage. Conversely, if an application owner chooses instance tiers and retention, those decisions must be reflected in their cost view.

## 5. Cost Relationship Model

~~~mermaid
flowchart TB
    ORG["Organization cloud spend"]
    PLATFORM["Platform cost pools"]
    APP["Application resource pools"]
    SHARED["Organization shared infrastructure"]
    PBASE["Platform baseline"]
    PVAR["Platform variable usage"]
    ADIRECT["Application dedicated resources"]
    ASHARED["Application shared resources"]
    ALLOC["Consumer allocation"]
    ORG --> PLATFORM
    ORG --> APP
    ORG --> SHARED
    PLATFORM --> PBASE
    PLATFORM --> PVAR
    APP --> ADIRECT
    APP --> ASHARED
    ASHARED --> ALLOC
    PVAR --> ALLOC
~~~

The diagram depicts analytical groupings; it does not imply all platform costs must be allocated to applications. Some baselines can stay in a central platform budget while variable consumption is allocated by usage.

### Consolidated Cost Model

\[
\text{Organization total}
=\text{Platform retained}
+\text{Application direct}
+\text{Application allocated}
+\text{Org shared retained}
+\text{Unallocated}
\]

Components must be mutually exclusive. If a portion of platform variable cost has been allocated down to services, it must not be added again inside platform retained totals.

## 6. Platform Baseline Costs

Platform baseline is the cost required to provide a capability at minimum readiness, even when usage is low.

Examples:

- Always-on control plane and developer portal.
- Minimum nodes or reserved capacity for a shared cluster.
- Policy engine, identity integration, and secrets integration.
- Catalog database, metadata store, and workflow controllers.
- Baseline observability for platform components.
- Network endpoints, gateways, or shared services with fixed charges.

### Who Bears the Baseline?

Three common models exist:

1. **Central funding:** the platform budget retains the baseline as an organization-wide strategic capability.
2. **Consumer allocation:** split baseline across supported services, teams, tenants, or tiers.
3. **Hybrid:** keep part centrally funded and allocate the rest by usage/capacity.

There is no single right model. Clarify whether the platform is treated as an internal product with its own budget or billed like a shared service into application economics.

## 7. Platform Variable Costs

Platform variable costs grow with usage or consumer count:

- CI runner minutes and build caches.
- Artifact registry storage/pulls.
- Developer portal/API requests.
- Provisioning workflow executions.
- Policy evaluations.
- Logs/metrics/traces emitted by platform components.
- Shared cluster capacity consumed by workloads.
- Support integrations or managed service usage.

If an application generates more builds, log volume, or environment provisioning, cost signals can be partially attributed to that application. Pick appropriate drivers and avoid counting the same usage in multiple pools.

### Example

A shared build platform has 10,000 runner minutes in a month. Team A uses 4,000 minutes, Team B uses 3,500 minutes, and the remainder is spent on platform maintenance and internal builds. Runner variable costs can be allocated by minutes; maintenance stays in the platform baseline/operations pool under a published rule.

## 8. Application Direct Resource Costs

These are resources provisioned specifically for one service or environment:

- Dedicated compute instance/node pool.
- Dedicated managed database instance.
- Dedicated cache/queue/broker.
- Dedicated object storage bucket.
- Dedicated load balancer, public IP, or CDN distribution.
- GPU/accelerator for a single workload.
- Persistent volumes and snapshots belonging to the environment.

Direct costs are straightforward to attribute when provider resource IDs and provisioning bindings are reliable.

### Application Direct Cost Formula

\[
\text{Application direct cost}_{s,e}
=\sum_{r\in R(s,e)}\text{Billed cost}_r
\]

Where \(R(s,e)\) is the set of verified resources belonging to service \(s\) and environment \(e\) during the billing period.

A dedicated resource may still hold shared data or have a retention hold. Direct attribution does not automatically grant deletion or chargeback authority without checking policy.

## 9. Application Shared Resource Costs

A resource can be managed jointly by an application domain or group of services:

- A database cluster hosting multiple databases for the same domain.
- A shared cache for a group of services.
- A messaging cluster dedicated to a product domain.
- A search cluster serving multiple services.
- A shared file/object store with per-tenant namespaces or prefixes.

Costs can be split by:

- CPU/IO/connection/query usage.
- Storage GB-month.
- Requests/messages/bytes.
- Reserved capacity.
- Tenant-specific provisioned capacity.
- Hybrid base fee + variable usage.

An application shared resource pool differs from a platform shared pool in **product scope and operational accountability**. For instance, a company-wide database platform is a platform capability; a database cluster operated by a domain team for three of its own services can be an application/domain shared resource.

## 10. Organization-Wide Shared Infrastructure

Some expenses belong neither exclusively to the platform nor to a single application:

- Transit gateways, VPC/VNet backbones, DNS resolvers.
- Enterprise identity providers and central secrets/KMS services.
- Security monitoring, audit log archives, and vulnerability scanning.
- Corporate networks, internet egress, and private connectivity.
- Central backup, disaster recovery, and compliance services.

These items may be:

- Retained in a central IT/security budget.
- Allocated to platform domains by capacity or account usage.
- Allocated directly to applications if reliable usage drivers exist.

Do not force all shared infrastructure into platform costs simply because the platform team handles integrations. Owners and beneficiaries must be identified separately.

## 11. Practical Classification Matrix

| Item | Platform Baseline/Variable | Application Resource | Recommended View |
| --- | --- | --- | --- |
| Developer portal | Platform baseline | No | Central platform cost. |
| Provisioning controller | Baseline + executions | No | Central baseline; executions may follow consumers. |
| Shared Kubernetes control plane | Platform baseline | No | Platform pool. |
| Worker nodes in shared cluster | Platform-managed capacity | Workload consumption | Split platform overhead and workload allocation. |
| Dedicated application node pool | Platform operates it | Application direct | Direct application cost; operator is platform. |
| Shared database service | Database capability baseline | Per-DB consumption | Hybrid pool + consumer allocation. |
| Dedicated orders DB | No | Application direct | Direct orders-api cost. |
| Shared ingress gateway | Platform capability | Per-service traffic | Baseline + measured variable. |
| Application-specific load balancer | No | Application direct | Direct. |
| Central observability | Platform/shared infra | Per-service ingest/retention | Baseline + usage allocation. |
| Application debug logs | No | Application variable | By ingest/retention driver. |
| CI runners | Platform capability | Per-project minutes | Baseline + variable by minutes. |
| Shared NAT gateway | Shared infrastructure | Per-service bytes/flows | Network pool allocation. |

Illustrative table. If an organization has a dedicated network platform team or a database service managed by a product domain, ownership mappings will differ.

## 12. Shared Kubernetes Clusters: Separating Node Bills, Workloads, and Overhead

A cluster may be managed by the platform team while serving multiple applications. Cloud invoices typically bill nodes/instances, disks, control plane, load balancers, and networking; they do not automatically know how much each pod consumes.

### Components to Separate

1. **Control plane:** cluster management and control service charges.
2. **Node capacity:** compute instances, GPUs, and attached disks.
3. **Workload consumption:** CPU/memory/GPU requests or actual usage.
4. **System overhead:** daemonsets, networking agents, logging, service mesh, security agents.
5. **Idle capacity:** headroom, fragmentation, and unallocated capacity.
6. **Storage/network:** PVCs, load balancers, egress, cross-zone traffic.

### An Allocation Approach

\[
\text{Node cost}
=\text{Application workload allocation}
+\text{Platform/system overhead}
+\text{Unallocated capacity}
\]

Workload allocation can use weighted CPU/memory requests, actual usage, or a hybrid approach. System overhead and idle capacity must be retained or allocated per policy. Never add pod allocation on top of the node bill as a separate invoice.

### Requests or Usage?

- **Requests:** reflects reserved capacity; appropriate when the platform must hold capacity as declared.
- **Actual usage:** reflects consumption; useful for spotting resource-heavy workloads.
- **Hybrid:** base allocation by requests plus variable allocation by usage.

Display both requests and usage so teams see over-requests, bursts, and headroom. A service with low CPU usage but huge memory requests still ties up capacity.

## 13. Shared Cluster Allocation Example

Suppose a monthly node pool cost is 12,000 USD. Under an agreed model:

- 70% is allocated to application workloads by weighted requests.
- 20% is retained for platform/system overhead.
- 10% is unallocated/idle capacity.

| Cost Pool | Share | Cost |
| --- | ---: | ---: |
| Application workloads | 70% | 8,400 USD |
| Platform/system overhead | 20% | 2,400 USD |
| Idle/unallocated capacity | 10% | 1,200 USD |
| **Total** | **100%** | **12,000 USD** |

Within the 8,400 USD application allocation, suppose `orders-api` accounts for 40%, `catalog-api` 35%, and `profile-api` 25%:

| Service | Share in Workload Pool | Cost |
| --- | ---: | ---: |
| orders-api | 40% | 3,360 USD |
| catalog-api | 35% | 2,940 USD |
| profile-api | 25% | 2,100 USD |

Illustrative numbers. The 70/20/10 split must come from telemetry and allocation policy, not fixed ratios applied blindly to every cluster. Total allocated + platform + idle must still reconcile to 12,000 USD.

## 14. Database-as-a-Service: Platform Capability vs. Application Consumption

The platform team may offer database-as-a-service with:

- Control plane and provisioning automation.
- Shared database clusters or managed instance pools.
- Backups, patching, monitoring, and security baselines.
- Connection proxies, credentials, and secret integration.
- Self-service database creation and deletion.

Application consumers can create databases/schemas and pick tiers. Separate:

| Cost Component | Suggested Classification |
| --- | --- |
| Database control plane/automation | Platform baseline |
| Minimum cluster capacity | Platform baseline or shared DB pool |
| Database CPU/IO attributed to tenant | Application shared allocation |
| Dedicated instance/tier | Application direct |
| Per-database storage | Application direct/allocated |
| Central backup tooling | Platform baseline |
| Backup storage per database | Application allocation |
| Shared monitoring/maintenance | Platform overhead or hybrid allocation |

If the database service uses a shared cluster, application teams need visibility into storage, I/O, connections, and capacity share. With dedicated instances, direct costs are clearer, though fleet-wide utilization may be lower.

## 15. Ingress, Service Mesh, and Network Platform

A gateway/service mesh can comprise:

- Gateway control plane/configuration.
- Data plane proxies.
- Shared load balancers.
- Certificates and identity integration.
- Cross-zone traffic and egress.
- Logs/traces/metrics.

The control plane baseline is typically a platform cost. Data plane capacity and traffic can be allocated by requests, bytes, connections, or provisioned throughput. If an application spins up its own dedicated load balancer, that is an application direct resource cost even if the platform provided the IaC module.

Network allocation should avoid using request count uniformly across all traffic types. A 1 KB payload request and a 1 GB streaming request carry vastly different costs.

## 16. Observability: Platform Service vs. App-Generated Volume

The observability platform is a shared capability, yet log/metric/trace volumes are largely generated by individual applications.

### Separating Cost Pools

- Platform ingestion/control plane baseline.
- Shared storage/indexing capacity.
- Application log ingest GB.
- Metrics series/samples per service.
- Trace spans/bytes and retention.
- Query volume if the provider bills per query.
- Per-service retention extensions or archives.

Application owners need to see their own service's volume and retention. Platform owners are accountable for optimizing shared storage/indexing architecture, tiering, and platform overhead.

Do not charge an application by raw log bytes if the platform ingests duplicate data or adds collector overhead. Clearly define measurement points and policies for system-generated telemetry.

## 17. CI/CD and Developer Productivity Platform

CI/CD clearly illustrates platform baseline plus variable consumption:

| Component | Cost Pool |
| --- | --- |
| CI control plane/licenses | Platform baseline |
| Minimum runner fleet capacity | Platform baseline |
| Build minutes by repository/team | Application/project variable |
| Artifact storage by project | Application/project allocation |
| Shared cache | Shared platform; split by storage/traffic |
| Platform maintenance builds | Platform operations |
| Deployment controller | Platform baseline |
| Per-service deployment executions | Allocatable by execution count or workload |

Do not charge purely by pipeline count if run durations or runner sizes vary. Runner minutes may need weighting by vCPU/RAM/GPU class.

## 18. Selecting Allocation Drivers by Cost Causation

A good driver correlates with what actually causes the cost.

| Cost Pool | Potentially Appropriate Drivers |
| --- | --- |
| Compute/node pool | CPU/memory requests, usage, GPU-hours, pod-hours |
| Database | CPU/IO, storage GB-month, provisioned tier, connections |
| Object storage | GB-month, object requests, retrieval, replication |
| Network egress | Bytes by source/destination/service |
| Logs | Ingested GB, indexed GB, retention days |
| Metrics | Active series, samples, retention |
| Traces | Spans/bytes, sampling volume |
| CI runners | Weighted runner minutes |
| Artifact registry | Stored GB, pulls, replication |
| Developer portal/API | Requests, active tenants, baseline capacity |
| Policy engine | Evaluations/requests or central baseline |

When reliable telemetry is unavailable, a temporary fixed percentage or equal split can be used, provided assumptions, owner, and a review date are documented. Never let a fallback turn into a permanent rule.

## 19. Fixed Baseline, Reserved Capacity, and Variable Consumption

Shared services often combine fixed and variable costs:

- Fixed baseline: minimum nodes, control plane, licenses, standby capacity.
- Reserved capacity: capacity held for SLOs, failover, or bursts.
- Variable consumption: requests, bytes, compute usage, storage growth.
- Idle/unallocated: capacity paid for without a current consumer.

### Hybrid Allocation

\[
\text{Consumer cost}_i
=\text{Base share}_i
+\text{Variable usage cost}_i
\]

Base share can follow service tier, tenant count, or reserved capacity. Variable cost follows a usage driver. Idle/unallocated capacity is shown separately or kept in the platform pool per policy.

### Example

A shared API gateway has a 500 USD/month baseline and 200 USD/month in variable metering. Three services hold base shares of 40/30/30 and variable traffic shares of 50/30/20.

| Service | Base Allocation | Variable Allocation | Total |
| --- | ---: | ---: | ---: |
| orders-api | 200 | 100 | 300 USD |
| catalog-api | 150 | 60 | 210 USD |
| profile-api | 150 | 40 | 190 USD |
| **Total** | **500** | **200** | **700 USD** |

Illustrative example. If the baseline is centrally funded, do not allocate the 500 USD down to applications; dashboards can still show consumer benefit without charging for it.

## 20. Avoiding Double Counting Between Platform and Application

Double counting occurs when a single bill is placed into multiple cost pools as if they were separate expenses.

Incorrect example:

- Cloud invoice shows a 10,000 USD node pool.
- Cost pipeline computes 7,000 USD in pod usage and adds it to total organization spend.
- The platform dashboard still keeps the 10,000 USD node cost.
- Application dashboards add the 7,000 USD pod cost.

Pod usage is an **allocation driver** for the 10,000 USD node bill, not a new bill. The organization total remains 10,000 USD (plus other items), split into app allocations and platform/idle remainders.

### Conservation Rule

\[
\text{Source pool cost}
=\sum \text{Consumer allocations}
+\text{Platform retained}
+\text{Unallocated remainder}
\]

Each billing line item must have a single accounting treatment in the consolidated total. Persona-specific dashboards may present the same spend from different angles, but those views must never be summed together.

## 21. Calculating Full Application Cost

A service cost view should separate:

1. Direct application resources.
2. Application shared resources.
3. Allocated platform variable costs.
4. Allocated shared infrastructure costs (if policy requires).
5. Unallocated/excluded amounts displayed separately.

An illustrative formula:

\[
\begin{aligned}
\text{Application TCO}_s ={}&
\text{Direct resources}_s\\
&+\text{Shared app resources allocated}_s\\
&+\text{Platform variable allocation}_s\\
&+\text{Org shared allocation}_s
\end{aligned}
\]

Centrally funded platform baselines may be excluded from application TCO used for chargeback, yet still surfaced as "platform cost supported" or a "fully loaded view." Label views clearly so two services using different cost bases are never compared directly.

## 22. Platform Cost View

The platform team needs its own dashboard to manage:

- Baseline costs by capability.
- Variable costs by consumer/service.
- Shared cluster overhead and idle capacity.
- Control plane, automation, CI/CD, and observability costs.
- Platform SLOs and capacity headroom.
- Forecasts and commitments.
- Unallocated costs and mapping quality.

The platform team can be accountable for optimizing node utilization, shared caches, logging pipelines, and the control plane. Application teams are accountable for workload requests, log volumes, DB tiers, and service data retention. **A single cost pool can have a different operator and consumer; dashboards must reflect both.**

## 23. Temporary Environments and Lifecycle Costs

Preview/staging environments generate both application direct resources and shared platform consumption:

- Dedicated DB/storage/load balancer: application direct.
- Shared cluster CPU/memory: application allocation by workload.
- Shared ingress/observability/CI: variable allocation by traffic/minutes/volume.
- Platform control plane: platform baseline.
- Post-cleanup snapshots: retained cost with owner/expiry.

Each environment should have an owner, purpose, TTL, profile, resource inventory, and cost estimate. Upon expiry, the lifecycle controller cleans up the right dedicated resources and detaches bindings while shared parent resources stay intact. Costs for retained snapshots or logs must continue to map to an owner/cost center.

### Cost per Environment-Hour

\[
\text{Environment-hour cost}
=\frac{\text{Direct + allocated costs in period}}
{\text{Number of environment-hours}}
\]

This metric is useful for comparing preview profiles, provided it clearly specifies whether retained storage and shared baselines are included.

## 24. Capacity Planning: Who Decides Headroom?

Spare capacity is not necessarily waste. The platform needs headroom for:

- Failover and node disruptions.
- Autoscaling bursts.
- Rolling deployments.
- Peak traffic and release events.
- Security/observability agents.
- Tenant onboarding and growth.

### Responsibilities

- The platform team decides shared pool sizing, resilience margins, and scaling policies.
- Application teams provide demand forecasts, requests, SLOs, and workload profiles.
- Finance/FinOps sets budget/commitment constraints.
- Engineering leadership decides reliability/cost trade-offs.

Do not charge all idle headroom to a single application if that headroom is held to meet platform SLOs for multiple consumers. It can remain in the platform baseline or be allocated across reserved capacity tiers.

## 25. Showback and Chargeback Between Platform and Application Teams

### Showback

Show developers and service owners:

- Direct resource costs.
- Shared application resource allocations.
- Platform variable allocations.
- Centrally funded platform baseline.
- Unallocated/unknown costs.
- Cost drivers, usage, and optimization actions.

### Chargeback

Before implementing chargeback, align on:

- Cost basis (net, amortized, gross).
- Which cost pools are allocated.
- Drivers, fallbacks, and rounding.
- Who bears the platform baseline.
- Effective dates and owner changes.
- Dispute/appeal process.
- Finance close/reconciliation.

Chargeback does not mean every platform cost must be passed onto application teams. Central funding can be a strategic choice to encourage adoption and reduce friction.

## 26. Budgets and Guardrails by Cost Category

Budgets can be separated into:

- Platform baseline budget.
- Platform variable budget.
- Application direct budgets.
- Application shared pool budgets.
- Organization shared infrastructure budget.
- Unallocated remediation reserve.

The IDP can enforce guardrails:

- Choosing profiles by cost tier.
- Limiting concurrent previews.
- TTLs on temporary resources.
- Approvals for GPUs/large DBs/long retention.
- Alerts when service variable costs exceed forecast.
- Blocking creation of resources lacking an owner/cost center.

Never auto-stop production solely because of a budget alert. Cost guardrails must respect SLOs, incident state, business criticality, and decision-maker authority.

## 27. Service Catalog and Metadata for Cost Ownership

The catalog should store:

- Service ID, owner team, and cost center.
- Environment profiles and lifecycle policies.
- Consumed platform capabilities.
- Resource bindings and ownership class.
- Direct/shared cost treatment.
- Allocation rule IDs/versions.
- Budget owner, escalation, and cost dashboard links.

The catalog is the source of ownership/service relationships. It does not replace the billing system or provider inventory. If owner mappings go stale, dashboards must show stale/unknown status and the last sync timestamp.

### Resource Metadata Contract

~~~yaml
serviceId: orders-api
environmentId: orders-staging
ownerTeamId: team-checkout
costCenterId: CC-042
resource:
  providerResourceId: db-628
  resourceType: managed-database
  function: application
  consumptionScope: dedicated
  operatorTeamId: team-platform-db
  costTreatment: direct
  allocationRuleRef: null
~~~

This example shows an application resource operated by a platform team while its cost is attributed directly to the application. Schemas must be validated on the backend; clients must never self-assign `costTreatment` to alter chargeback.

## 28. Self-Service APIs and Cost Explanations

When a developer creates an environment, the IDP can:

1. Read the service owner/cost center from the catalog.
2. Read the profile and resource tiers.
3. Estimate direct resources.
4. Estimate shared platform consumption from historical usage.
5. Display the centrally funded baseline alongside variable allocations.
6. Check quotas/budgets.
7. Provision resources with tags/bindings.
8. Publish actual costs as billing data updates.

### Cost Estimates Must State Assumptions

An estimate should state:

- Profile/tier and expected lifetime.
- Included direct resources.
- Shared cost assumptions/drivers.
- Currency, cost basis, and pricing snapshot date.
- Excluded items (taxes, egress, credits, retained snapshots).
- Data freshness and confidence.

An estimate is a pre-provisioning decision aid, not a final price guarantee.

## 29. Unit Economics for Platform and Applications

The platform can measure:

- Cost per active service onboarded.
- Cost per successful provisioning.
- Cost per deployment.
- Cost per CI runner minute.
- Cost per environment-hour.
- Cost per supported developer/team.

Applications can measure:

- Cost per 1,000 requests.
- Cost per successful order.
- Cost per active user.
- Cost per GB processed.
- Cost per transaction/job.

### Example

The platform team spends 18,000 USD/month on provisioning capabilities, the portal, and shared automation. During the month, 600 environments are successfully created.

\[
\text{Provisioning cost per environment}
=\frac{18{,}000}{600}=30\text{ USD}
\]

This is an illustrative example and is only valid if the 18,000 USD scope truly belongs to the provisioning capability and 600 environments is a consistent denominator. If the spend also covers portal, security, or shared cluster baselines, separate them before calling this the unit cost of provisioning.

## 30. Governance: Which Decisions Belong to Platform, App, and Finance?

| Decision | Platform Team | Application Owner | Finance/FinOps |
| --- | --- | --- | --- |
| Shared platform architecture | Accountable | Consulted | Informed |
| Resource profiles/golden paths | Accountable | Consulted | Consulted |
| Application DB tier | Guardrails/operator | Accountable | Budget policy |
| Workload requests/limits | Policy/enablement | Accountable | Showback |
| Shared allocation driver | Propose/measure | Consulted | Approve financial treatment |
| Cost center mapping | Consume | Validate owner | Accountable |
| Platform baseline funding | Propose | Consulted | Approve |
| Production capacity trade-offs | Joint decision | Joint decision | Budget input |
| Chargeback disputes | Evidence | Explain usage | Resolve policy |

Exact RACI depends on the organization. The table highlights the need for a clear **decision owner** per cost pool, preventing platform teams from setting chargeback rules without finance approval or finance from guessing workload usage.

## 31. Data Quality and Reconciliation

A cost model must ensure:

1. Billing source totals match invoices under the chosen cost basis.
2. Each resource mapping carries provider/account/region identity.
3. Platform/app function and dedicated/shared scope are stored independently.
4. Shared allocations carry drivers, versions, and effective dates.
5. Sum of consumer allocations + retained pools + unallocated equals the source pool.
6. Nothing is double-counted between node bills and pod usage.
7. Owner/cost center changes are processed by effective dates.
8. Billing corrections/credits are recorded.
9. Unknown/conflict items have an owner and remediation SLA.

### Mapping Statuses

| Status | Meaning |
| --- | --- |
| Verified direct | Resource and owner verified, directly attributed. |
| Verified shared | Consumer/usage and allocation rule verified. |
| Estimated | Driver or usage is estimated. |
| Central-funded | Cost retained in platform/central budget per policy. |
| Unallocated | Missing owner/consumer mapping. |
| Conflict | Data sources disagree. |
| Excluded | Excluded per justified policy and approver. |

Do not fold estimated/shared allocations into verified direct metrics. Dashboards should surface mapping quality and freshness.

## 32. Practical Scenario: Allocating Shared Kubernetes and Platform Service Costs

A company has 12 application teams and one IDP. The platform team operates:

- A shared Kubernetes cluster.
- Shared ingress and service mesh.
- Central logging/metrics/tracing.
- A CI runner fleet and artifact registry.
- Developer portal, catalog, and provisioning controllers.
- A shared database service.

Application teams create databases, buckets, queues, and workloads. This month:

- Kubernetes node bill is 30,000 USD; control plane and system overhead is 4,000 USD.
- Workload weighted requests occupy 75% of the node pool; the rest is idle/headroom.
- Ingress has a 2,000 USD baseline and 1,000 USD in traffic variable costs.
- Logs platform has a 1,500 USD baseline; application ingestion is 6,500 USD.
- CI runner fleet has a 1,000 USD baseline and 4,000 USD in runner minutes.
- `orders-api` has a 1,200 USD dedicated DB and 300 USD in shared database usage.
- A 150 USD preview bucket still exists after its PR closed.
- Finance wants to know how much cost the platform team retains and how much application teams bear.

### Tasks

1. Classify each cost pool by function and consumption scope.
2. Separate the Kubernetes node bill, control plane/system overhead, workload allocation, and idle/headroom.
3. Choose drivers for ingress baseline/traffic, logs baseline/ingest, and CI baseline/runner minutes.
4. Distinguish `orders-api`'s dedicated DB from shared DB usage.
5. Determine whether the preview bucket is application direct or retained/idle, along with its lifecycle owner.
6. Build a formula conserving total cost without double-counting.
7. Identify centrally funded platform baselines vs. variable costs eligible for showback.
8. Define budget owners and guardrails.
9. Select metrics covering platform unit cost, app unit cost, allocation coverage, and DX.

### Reference Solution Approach

The 30,000 USD Kubernetes node bill is one source pool. If 75% of weighted requests are allocated to applications, the workload pool is 22,500 USD; the remaining 7,500 USD must be broken down into system overhead and idle/headroom via telemetry—never automatically add the 4,000 USD control plane if it is already included inside the 30,000 USD. The 2,000 USD ingress baseline can be centrally funded or split by service tier; the 1,000 USD variable traffic allocates by appropriate bytes/requests. The 1,500 USD logs baseline stays with the platform; the 6,500 USD ingest allocates by per-service volume/retention. The 1,000 USD CI baseline stays with the platform; the 4,000 USD runner variable allocates by weighted runner minutes. The 1,200 USD dedicated DB attaches directly to `orders-api`; the 300 USD shared DB usage is an application shared allocation. The 150 USD preview bucket maps to owner `orders-api` but requires TTL/retention inspection and cleanup. Dashboards show direct, shared allocated, platform variable, and centrally funded baseline separately.

**You cannot add all numbers into a single total without first verifying whether the 4,000 USD control plane/system overhead sits inside the 30,000 USD node bill or is an independent line item.** Always establish billing sources and eliminate overlaps first.

## 33. Implementation Roadmap

### Phase 1 — Define Taxonomy and Owners

- Align on platform/application/shared infrastructure cost pools.
- Separate function from dedicated/shared scope.
- Identify resource owner, operator, consumer, and cost owner.
- Assign service/team/cost-center IDs.

### Phase 2 — Direct Attribution

- Ingest billing and resource inventory.
- Link provider IDs to provisioning records/service catalog.
- Attribute direct application resources and platform dedicated resources.
- Stand up an unallocated queue.

### Phase 3 — Shared Allocation

- Define shared pools: Kubernetes, DB, network, observability, CI.
- Select appropriate drivers and measure usage.
- Separate baseline, reserved capacity, variable, and idle.
- Version rules, conserve total source cost, and display confidence.

### Phase 4 — Developer-Facing Showback

- Display direct/shared/platform variable/centrally funded costs.
- Surface cost estimates during profile selection.
- Enable budget/quota and lifecycle alerts.
- Provide links to resource inventory and allocation explanations.

### Phase 5 — Governance and Optimization

- Finance approves chargeback policy once data quality is sufficient.
- Track unit economics and capacity headroom.
- Optimize golden paths, profiles, and shared platform architecture.
- Measure DX, reliability, and actual cost savings together.

~~~mermaid
flowchart LR
    TAX["Cost taxonomy + ownership"]
    DATA["Billing + inventory + usage"]
    DIRECT["Direct platform/app resources"]
    POOLS["Shared cost pools"]
    RULES["Baseline + variable allocation rules"]
    SHOW["Showback + budget + estimates"]
    IMPROVE["Optimize platform and application"]
    TAX --> DATA --> DIRECT --> POOLS --> RULES --> SHOW --> IMPROVE
    IMPROVE -. "review cost model" .-> TAX
~~~

## 34. Common Pitfalls

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Platform cost = all shared costs.** | Fails to distinguish network/database/application shared resources. | Classify by function and consumption scope. |
| **Application cost = dedicated resources only.** | Misses shared DB, cluster, logs, and gateway consumption. | Allocate shared application/platform variable costs. |
| **Platform team pays the entire cluster bill.** | App teams miss usage/capacity impacts. | Showback workload allocations and overhead separately. |
| **Splitting all shared costs equally.** | Ignores cost causation. | Use drivers by CPU, bytes, GB-month, runner minutes. |
| **Charging all idle capacity to applications.** | Penalizes teams for headroom held for platform resilience. | Separate platform reserves, workload allocation, and idle. |
| **Adding pod usage onto the node bill.** | Double counting. | Pod usage is the allocation driver for the node bill. |
| **Hiding the platform baseline.** | App TCO looks artificially low without context. | Surface centrally funded baselines separately. |
| **Allocating every baseline down to teams.** | Increases friction and can deter adoption. | Deliberately choose central/hybrid/consumer models. |
| **Defaulting operator as cost owner.** | Misassigns accountability to operations teams. | Separate resource owner, operator, consumer, and cost owner. |
| **Ignoring retained/idle resources.** | Costs persist after workloads end. | Lifecycle owner, TTL, and retention accounting. |
| **Mixing estimated and verified allocations.** | Dashboards project false precision. | Display mapping status/confidence and source lineage. |
| **Enabling chargeback without agreed policy.** | Disputes and loss of trust. | Showback first, then governance and reconciliation. |

## 35. Operational Checklist

### Classification and Ownership

- [ ] Platform/application/shared infrastructure are classified by function.
- [ ] Dedicated/shared/retained/unallocated are classified independently.
- [ ] Resource owner, operator, consumer, and cost owner are explicitly recorded.
- [ ] Services, environments, teams, and cost centers have stable IDs.
- [ ] Ownership changes carry effective dates.

### Cost Pools and Allocation

- [ ] Platform baseline, platform variable, and app direct/shared are separated.
- [ ] Kubernetes node bills, workloads, system overhead, and idle capacity are not double-counted.
- [ ] Databases, networks, observability, and CI have appropriate drivers.
- [ ] Shared rules have owners, versions, fallbacks, and review dates.
- [ ] Sum of allocations + retained + unallocated matches source cost.
- [ ] Centrally funded baselines are displayed separately.

### Developer Experience and Governance

- [ ] Portal explains direct/shared/platform variable/centrally funded costs.
- [ ] Estimates, actuals, and forecasts are clearly distinguished.
- [ ] Budgets/quotas include reason codes and exception paths.
- [ ] Finance and engineering align on cost basis and chargeback policy.
- [ ] Metrics track unit economics, capacity, allocation quality, and DX.

## 36. Key Takeaways

- **Platform cost and application cost describe function/ownership; shared and dedicated describe consumption scope.** Never collapse these two axes into one.
- **Platform baseline** maintains minimum IDP capabilities; **platform variable** scales with consumers/usage.
- **Application direct resources** link straight to a service/environment; **application shared resources** require usage or capacity allocation.
- **Organization-wide shared infrastructure** may be owned by central IT/security rather than defaulting to the platform team.
- **Resource owner, operator, capability owner, consumer, and cost owner** can be distinct groups.
- **Shared allocation needs drivers aligned with cost causation**, rule versions, and transparent fallbacks.
- **Kubernetes node bills must be partitioned into workload, platform overhead, and idle/headroom**; never add pod allocations as a second invoice.
- **Application TCO can include direct resources, shared app resources, and platform variable allocations.** Centrally funded baselines should be shown separately if not charged back.
- **Total allocations must conserve source cost**, without double-counting across dashboards/cost pools.
- **Budget and capacity decisions must balance cost, reliability, SLOs, security, and DX.**
- **The IDP is an internal product:** the cost model must live inside the catalog, templates, self-service APIs, guardrails, and developer workflows.

**Self-review question:** An organization operates shared Kubernetes, database-as-a-service, ingress, observability, and CI runners; each application also has dedicated databases, buckets, and workloads. Design the **platform baseline/variable, application direct/shared, shared infrastructure, and unallocated taxonomy; ownership matrix; allocation drivers; Kubernetes/database/logging/CI formulas; centrally funded vs. chargeback approach; rules to prevent double counting; and dashboards for developers/platform/finance**. How do you prove every cost pool is counted exactly once and teams can act on the costs they control?
