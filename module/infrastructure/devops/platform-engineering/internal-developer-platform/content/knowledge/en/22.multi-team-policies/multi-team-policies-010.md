# Evaluating When to Split Management Domains or Platform Systems

## 1. Why Decide Management Boundaries and Platform Boundaries?

An **Internal Developer Platform (IDP)** is an internal product helping developers self-create services, provision resources, and deploy via **golden paths**. A mature IDP typically serves multiple product tenants, teams, environments, and workload classes atop shared capabilities: service catalogs, self-service APIs, policy engines, workflow workers, Kubernetes, CI runners, secrets, observability, cloud accounts, and data stores.

As teams grow, architectural questions go beyond adding tenants or raising quotas. Organizations must decide **which teams can share a control plane, which workloads can share a data plane, and which boundaries require a separate governance domain or platform system**.

Splitting too early multiplies instances, policy copies, upgrade pipelines, and operating teams. Splitting too late risks letting one incident, misconfiguration, compromised tenant, or traffic surge disrupt the entire organization. Both extremes carry real cost.

For example, an organization might launch one shared IDP for development and staging. Later, it adds a regulated business unit with dedicated data residency mandates, a mission-critical production group requiring an independent failure domain, and a geographic region bound by local residency laws. At that stage, adding another tenant row in the same database may fall short — yet cloning the entire platform for every team is prohibitively expensive.

The lesson **"Evaluating When to Split Management Domains or Platform Systems"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It presents a framework for evaluating shared, logically isolated, dedicated, and federated IDPs, separating management boundaries from runtime boundaries, and planning migrations when splits are warranted.

After this lesson, readers can:

1. Distinguish logical tenant isolation, management domains, control planes, and data planes.
2. Recognize concrete signals that a shared domain no longer meets requirements.
3. Evaluate blast radius, trust boundaries, compliance, scale, SLOs, autonomy, and total cost.
4. Split selectively by capability rather than duplicating the entire platform by default.
5. Design shared, dedicated, cell-based, and federated topologies.
6. Define authority, identity, policy, catalog, and ownership across domains.
7. Plan migrations, data/identity transfers, coexistence, and rollbacks.
8. Measure split effectiveness and validate boundaries via game days.

> **Principle:** Split where a demonstrable risk, governance authority, data, capacity, or SLO boundary demands it. Keep layers shared wherever shared services still satisfy isolation, reliability, and governance at reasonable cost.

## 2. First, Distinguish the Types of Boundaries

"Splitting the platform" often conflates unrelated decisions. Without specifying which boundary moves, a team may spin up a separate cluster while still sharing identity, policy databases, and provider accounts — leaving the real blast radius wide open.

| Boundary | What Is Separated | Example |
| --- | --- | --- |
| Tenant boundary | Per-tenant permissions, quotas, and data | `checkout` cannot read `fulfillment` operations |
| Management domain | Authority and governance workflows | Business Unit A keeps dedicated policy approvers |
| Control plane | API, scheduler, policy, catalog, controllers | Two independent control planes |
| Data plane | Provisioned workloads and resources | Dedicated production cluster |
| Identity boundary | Principals, trust roots, federation | Dedicated workload identity for regulated tenant |
| Network boundary | Connectivity and traffic domains | Dedicated private network/account |
| Data boundary | Data stores, encryption keys, residency | Jurisdiction-isolated evidence store |
| Failure domain | Components that can fail together | Independent cell/region/cluster |
| Operational boundary | On-call, change windows, release authority | Dedicated accountable platform team |

### 2.1. Logical Isolation

Logical isolation shares underlying infrastructure while partitioning via tenant IDs, RBAC/ABAC, namespaces, database schemas, quotas, row-level access, or queue partitions. It fits when shared infrastructure reliably enforces boundaries.

### 2.2. Dedicated Resources

Dedicated resources carve out infrastructure slices per tenant or workload: namespaces, node pools, DB instances, provider accounts, or clusters — while the control plane may remain shared.

### 2.3. Dedicated Management Domain

A dedicated management domain holds its own authority, policy lifecycle, approvers, catalog scope, and operational ownership. It may still manage workloads on shared provider accounts if trust and compliance permit.

### 2.4. Dedicated Platform Instance

A separate platform instance deploys independent APIs, databases, workflows, policy engines, queues, controllers, and release lifecycles. This major split makes sense only when lighter boundaries cannot meet requirements.

### 2.5. Federation

A federated platform spans multiple management domains or platform instances while sharing standards, identity federation, capability contracts, catalog discovery, or governance reporting. Federation must explicitly state which authorities stay global and which belong locally.

## 3. Shared IDP: When Is a Single Shared Platform the Best Choice?

A shared IDP cuts duplication and standardizes how developers create, deploy, and operate services. It is typically the right starting point when teams share similar trust levels and policy baselines.

### 3.1. Benefits

- One service catalog and golden-path experience.
- One API contract and developer portal.
- One versioned policy engine.
- One workflow platform, observability stack, and support model.
- Higher shared capacity utilization and fewer idle resources.
- One release train, security baseline, and upgrade process.
- Easy adoption of shared standards and cross-team improvements.

### 3.2. Conditions for Shared Platforms to Stay Safe

Shared does not mean all tenants share permissions or uncontrolled data partitions. At minimum, ensure:
- Backend-verified tenant identity.
- Resource- and action-level authorization.
- Tenant-scoped data access and auditing.
- Quotas, rate limits, concurrency caps, and fair scheduling.
- Scoped secrets and workload identities.
- Authoritative policy bundles and exceptions.
- Bulkheads and capacity headroom on shared dependencies.
- Tenant-bound inventory, ownership, and evidence.
- Backup, restore, and incident drills testing cross-tenant isolation.

### 3.3. Shared Fits Well When

- Tenants share a common security/compliance baseline.
- One organization authority can govern identity and policies.
- Logical isolation and bulkheads contain failure impact.
- Quotas and fair scheduling distribute capacity effectively.
- SLOs align and maintenance windows can be coordinated.
- Data residency and encryption mandates are compatible.
- One platform team can effectively operate the shared service.

### 3.4. Shared Becomes Risky When

One tenant can read or alter another's data; policies diverge too sharply to share rollouts; one upgrade outage halts groups requiring independent availability; provider accounts or regions breach data boundaries; or one tenant keeps starving shared capacity despite quotas and fair scheduling.

Never jump to "split everything" after a single incident. First diagnose whether the root cause was configuration, quotas, a code bug, missing observability, or a true architectural boundary gap.

## 4. Signals That It Is Time to Split

Split decisions should rest on clear evidence and thresholds, not a vague sense that the platform feels crowded.

### 4.1. Trust and Security Boundaries

- Tenants belong to distinct trust domains.
- One group's admins or operators are barred from managing another tenant.
- Dedicated identity roots, key management, or network trust are mandated.
- A shared control plane can access data an isolated domain forbids.
- Threat models demand independent containment.
- Incident response must quarantine one domain without touching others.

### 4.2. Regulatory, Residency, and Data Governance

- Data must stay within separate jurisdictions or regions.
- Evidence/audit retention windows diverge.
- Encryption keys must be governed by separate authorities.
- Customer-managed keys or dedicated accounts are required.
- Auditors mandate isolated evidence stores or access boundaries.
- Data classifications cannot share one policy lifecycle.

### 4.3. Reliability and Blast Radius

- A single upgrade or config rollout can take down all tenants.
- Control-plane outages cut off management of critical workloads.
- A shared database/queue creates a single failure domain.
- Tenant noisy neighbors keep spilling over despite quotas and fair scheduling.
- Critical workloads require independent SLOs or maintenance windows.

### 4.4. Scale and Capacity

- Tenant counts, resource counts, event volumes, or API rates exceed the design envelope.
- DB partitioning, queue isolation, and worker pools no longer suffice.
- Provider API quotas or regional capacity create chronic contention.
- One tenant demands massive bursts vastly exceeding shared profiles.
- Fleet-wide inventory/evidence scans overload smaller tenants.

### 4.5. Governance and Autonomy

- A business unit needs autonomous control over approvers, policy rollouts, and change windows.
- Tenants require separate lifecycles or release cadences.
- The central platform team becomes a bottleneck for all changes.
- Autonomy must be delegated without granting edits to global invariants.

### 4.6. Economics and Operational Complexity

- Engineering cost of logical isolation and exception workarounds exceeds dedicated infrastructure cost.
- The shared platform accumulates fragile hacks to preserve compatibility.
- A dedicated platform lowers expected failure cost or audit overhead.
- Conversely, if multiplying instances overloads on-call, patching, backups, and security, splitting can actually degrade reliability.

### 4.7. Signals Insufficient to Justify a Platform Split

- A team simply wants a custom dashboard.
- A tenant exceeds quotas via request bursts solvable by admission controls.
- An incident stemmed from a fixable code bug and missing test.
- One service needs different node performance solvable with a dedicated node pool.
- One group wants different deploy hours solvable via release rings or change windows.

## 5. Decision Framework: Evaluating Risk, Boundaries, and Cost

A sound framework avoids mechanical point-scoring that auto-spawns clusters. It aligns stakeholders around shared criteria, surfaces assumptions, and picks the lightest boundary that meets requirements.

### 5.1. Evaluation Dimensions

| Dimension | Core Question | Evidence to Gather |
| --- | --- | --- |
| Trust boundary | Who may administer or read whose data? | Threat models, admin roles, access paths |
| Compliance | Are dedicated regions, keys, or retention required? | Regulatory mappings, audit controls |
| Data sensitivity | Can shared stores partition adequately? | Data classifications, access tests |
| Failure isolation | Can one fault cascade to other tenants? | Incident history, dependency graphs |
| SLOs | Do uptime targets and change windows diverge? | SLOs, error budgets |
| Capacity | Do fair share and quotas still hold? | Queue waits, saturation, noisy-neighbor metrics |
| Autonomy | Who needs policy/release change rights? | RACI, approval workflows |
| Scale | Do tenant workloads outgrow design envelopes? | Resource counts, throughput, growth forecasts |
| Operations | Who will staff dedicated instances? | On-call, upgrades, backups, DR readiness |
| Economics | Does dedicated cost beat risk/workaround cost? | TCO, staffing, cloud spend |
| Portability | Can workloads and evidence migrate cleanly? | Export/import, IaC, identity federation |
| Governance | How do global standards and local policies split? | Policy ownership, versioning, exceptions |

### 5.2. Risk-Based Decisions

Classify drivers as:
- **Low:** differences mainly in naming, dashboards, quotas, or support workflows.
- **Moderate:** requires dedicated resource pools, queue partitions, data partitions, or policy overlays.
- **High:** requires dedicated accounts/clusters/networks/data boundaries or operational domains.
- **Critical:** requires independent control planes, trust roots, key authorities, audit boundaries, or failure domains.

Security, platform, and product owners must validate risk ratings in context — never mark "critical" merely because a tenant wants deep customization.

### 5.3. Decision Records

Every split decision should document:
- Problem statement and affected tenants.
- Current topology and dependency map.
- Supporting evidence, metrics, and incident references.
- Required boundaries and controls.
- Options evaluated.
- Selected decision and rationale.
- Rejected alternatives and trade-offs.
- Owners, approvers, and cost centers.
- Migration plan, rollback, and success criteria.
- Review dates or re-evaluation triggers.

### 5.4. One Decision Need Not Cover the Entire Platform

You can keep catalogs, portals, and identity federation shared while splitting the production data plane, isolating evidence stores for regulated tenants, and separating workflow workers for high-risk actions. Choose boundaries capability by capability.

## 6. Separation Tiers: From Logical Isolation to Independent Platforms

| Tier | Isolation Model | What Is Dedicated | When Appropriate |
| --- | --- | --- | --- |
| 0 | Shared | Mostly shared, tenant authorization enforced | Teams sharing trust and policies |
| 1 | Logical tenant isolation | Schemas, namespaces, queues, quotas, RBAC/ABAC | Multiple tenants sharing a baseline |
| 2 | Dedicated resource pools | Node pools, worker pools, DB instances, provider projects | Diverging capacity/SLOs or noisy neighbors |
| 3 | Dedicated management domain | Policy authority, approvers, audit scope, catalog partition | Diverging autonomy/compliance |
| 4 | Dedicated control plane | Dedicated APIs, databases, queues, controllers | Control-plane failure/trust boundaries |
| 5 | Federated independent platforms | Multiple instances, shared standards/federation | Independent jurisdictions or org domains |

Tiers are not a mandatory maturity ladder. One tenant can sit at Tier 3 for policy management while using Tier 1 runtime data planes; a critical workload can use Tier 2 resources without a Tier 4 control plane.

### 6.1. Horizontal Splitting

Each cell or instance serves a bounded group of compatible tenants, partitioned by region, business unit, trust tier, or scale domain.

### 6.2. Vertical Splitting

Isolate specific layers — identity, secrets, data stores, workflows, provider accounts, or runtime clusters — while keeping remaining layers shared.

### 6.3. Splitting by Environment

Development/staging can share a platform while production runs stricter control planes, credentials, and approval flows. Never let dev credentials touch production merely because they share a portal.

### 6.4. Splitting by Jurisdiction

Each jurisdiction maintains dedicated data stores, keys, audit retention, and provider accounts; catalog discovery uses federation sharing only permitted metadata.

## 7. Reference Architectures

### 7.1. Shared Control Plane, Shared Data Plane with Logical Isolation

~~~mermaid
flowchart TD
    Dev["Developers / CI"] --> Portal["Shared portal and API"]
    Portal --> Auth["Tenant-aware identity and policy"]
    Auth --> Catalog["Shared service catalog"]
    Auth --> Queue["Shared queues with tenant partitions"]
    Queue --> Workers["Fair-scheduled workers"]
    Workers --> Shared["Shared Kubernetes / cloud resources"]
    Shared --> Data["Tenant-isolated namespaces and data"]
    Catalog --> Audit["Tenant-scoped audit and evidence"]
~~~

A simple, economical topology suited to aligned trust, compliance, and SLOs. Test authorization, queue fairness, data partitioning, and shared failure modes.

### 7.2. Shared Management, Dedicated Data Planes

~~~mermaid
flowchart TD
    Dev["Developers"] --> Portal["Shared developer portal"]
    Portal --> Control["Shared API / catalog / policy"]
    Control --> Router["Tenant and environment router"]
    Router --> DevPlane["Development and staging cluster"]
    Router --> ProdA["Dedicated production cell A"]
    Router --> ProdB["Dedicated production cell B"]
    Control --> Audit["Central governance metadata"]
    ProdA --> LocalA["Local runtime secrets and telemetry"]
    ProdB --> LocalB["Local runtime secrets and telemetry"]
~~~

Portal and catalog stay shared while production runtimes split by product or risk tier. Define precisely what permissions the central control plane holds on dedicated planes; if one central credential manages every cluster, control-plane blast radius stays high.

### 7.3. Dedicated Management Domains with Federation

~~~mermaid
flowchart TD
    Global["Global standards and identity federation"] --> DomainA["Management domain A"]
    Global --> DomainB["Management domain B"]
    Global --> DomainC["Management domain C"]
    DomainA --> PlatformA["Platform instance A"]
    DomainB --> PlatformB["Platform instance B"]
    DomainC --> PlatformC["Platform instance C"]
    PlatformA --> RuntimeA["Runtime and provider account A"]
    PlatformB --> RuntimeB["Runtime and provider account B"]
    PlatformC --> RuntimeC["Runtime and provider account C"]
    DomainA --> Discovery["Federated service discovery"]
    DomainB --> Discovery
    DomainC --> Discovery
~~~

Each domain governs its own policies/approvals and runtimes while the global layer distributes standards, capability contracts, and approved discovery metadata. Federation never means replicating raw resource data or audit evidence across every domain.

## 8. Selecting the Right Components to Split

No single "split the platform" decision fits all layers. Evaluate each capability and failure dependency.

| Capability | Keep Shared When | Split When |
| --- | --- | --- |
| Portal/UI | Presentation only, authz server-side | Branding, network access, or uptime genuinely diverge |
| Service catalog | Metadata partitioned with field-level access | Data residency, catalog authority, or discovery scope diverges |
| Identity | Trusted federation and scoped claims work | Incompatible trust roots/admin domains |
| Policy engine | Scoped/versioned rules and isolated evaluators | Independent policy authorities, data, or release cadences |
| Evidence store | Tenant ACLs, encryption, and retention suffice | Dedicated audit/residency/key ownership required |
| Workflow queues | Per-tenant fairness and bulkheads hold | Backlog/failure isolation demands dedicated queues/brokers |
| Worker pools | Concurrency caps and scoped identities hold | Criticality or trust demands execution boundaries |
| Kubernetes | Namespaces, network, quotas, node pools suffice | Kernel/node trust, compliance, or blast radius requires separate clusters |
| Provider accounts | IAM boundaries and quotas suffice | Dedicated billing, keys, quotas, regions, or admin scope needed |
| Secrets/KMS | Per-tenant keys/ACLs and audits suffice | Independent key authority or cryptographic isolation required |
| Observability | Tenant-scoped access and ingestion quotas hold | Log residency, retention, or access rules diverge |
| CI runners | Ephemeral runners, isolated identities/caches | Untrusted builds demand compute/network trust boundaries |
| Databases | Schema/row isolation and backup policies fit | Workload contention, residency, or key isolation demands separation |
| DNS/network | Shared services with scoped zones/policies | Routing, connectivity, or failure domains diverge |

### 8.1. Splitting Data Planes Does Not Fix Control-Plane Compromise

If a central controller retains `cluster-admin` or `cloud-admin` credentials across all dedicated clusters, a bug in that controller still hits everything. Constrain credentials, delegation, and automation blast radius.

### 8.2. Splitting Control Planes Does Not Automatically Isolate Data

Two portal/API instances reading an unpartitioned database, sharing secrets, or assuming the same role still share a blast radius. Trace data paths and privilege paths end-to-end.

### 8.3. Evaluating the Dependency Graph

Trace:
- Control plane → identity → policy → registry.
- Workflow → queue → worker → provider adapter.
- Runtime → secrets/KMS → database/network.
- Evidence → collectors → stores → evaluator.
- Audit → retention store → reporting.

Splitting one node while keeping a shared critical dependency may barely shrink blast radius.

## 9. Trust Boundaries, Identity, and Credential Design

Management boundaries only hold when identities and credentials are constrained along the same seams.

### 9.1. Human Identity Federation

One identity provider can serve multiple domains using domain-specific groups, claims, and authorization policies. Across distinct trust roots, federation must define issuers, audiences, token lifetimes, claim mappings, revocation, and auditing.

### 9.2. Workload Identities

- Each platform instance uses dedicated workload identities.
- Credentials grant permissions only on managed accounts/clusters.
- Avoid one global service principal holding admin rights across all domains.
- Rotate/revoke credentials independently.
- Separate CI build identities from deployment identities.
- Bind audiences and workload provenance.

### 9.3. Break-Glass

Each management domain needs explicit emergency access paths and authorities. Break-glass in Domain A must never unlock Domain B by default. Send audits and post-incident records to storage surviving a single domain compromise.

### 9.4. Cross-Domain Operations

A service may call APIs in another domain. Require explicit consumer/provider contracts, service identities, mTLS/OAuth scopes, network policies, and data-sharing approvals. Never share an admin token to simplify integration.

### 9.5. Revocation and Decommissioning

After splitting a domain, revoke legacy credentials, rotate shared secrets, update trust mappings, and confirm no workloads retain old identities. Splitting while old credentials stay active leaves migration incomplete.

## 10. Policy Governance Across Global and Local Domains

Federation requires a two-tier policy model: organization-wide invariants and domain-owned policies.

### 10.1. Global Invariants

May cover:
- Minimum encryption and key management standards.
- Identity authentication mandates.
- Minimum audit integrity and retention.
- Prohibited network exposures.
- Supply-chain verification.
- Tenant isolation baselines.
- Mandatory metadata and ownership.
- Incident notification obligations.

### 10.2. Domain Policies

Domains may independently manage:
- Resource profiles.
- Quota allocations.
- Approval matrices.
- Deployment windows.
- Local retention exceeding global minimums.
- Environment topologies.
- Subsets of the capability catalog.
- Operational SLOs exceeding baselines.

### 10.3. Policy Precedence

A clean precedence order:
1. Legal/regulatory invariants.
2. Organization mandatory controls.
3. Domain policies.
4. Product/team constraints.
5. User-selected overrides within allowed bounds.

Child policies never relax global invariants. Amending an invariant requires the proper governance authority, never tenant-local config.

### 10.4. Policy Distribution and Drift

Global policy bundles need versioning, signatures, rollout rings, and compatibility checks. Domains report active versions, rollout lag, and exceptions. If a domain loses connectivity, pre-define cached-policy semantics and which actions may continue offline.

### 10.5. Prevent Federation from Becoming Unbounded Policy Forking

Domains may add scoped rules while retaining shared taxonomies and conformance tests. If each domain forks all golden paths and controls, the organization loses upgradeability and comparable assurance.

## 11. Data Residency, Evidence, and Audit Boundaries

A primary driver for splitting management domains is that governance data itself can be sensitive.

### 11.1. Classifying Data-Plane vs. Governance Data

Governance data spans:
- Service/resource metadata.
- Owner/team memberships.
- Policy decisions and exceptions.
- Evidence artifacts.
- Security findings.
- Audit events.
- Cost and usage.
- Deployment metadata.
- Operational telemetry.

Not all governance data belongs in a single global store. Running workloads in Region A while shipping evidence containing IPs, principals, or customer metadata to Region B can still breach data policies.

### 11.2. Metadata Federation

Minimal shareable metadata may include:
- Stable service identifier.
- Owning domain reference.
- Capability type.
- Org-public service description.
- Approved health summary.
- Contract/version references.

Raw logs, vulnerability details, customer identifiers, evidence payloads, and secrets stay in the authoritative domain or share strictly under explicit policy.

### 11.3. Audit Aggregation

Central reporting can aggregate event summaries or signed attestations while raw audit logs stay inside domains. Retain event IDs, digests, sources, timestamps, signers, and access-controlled links back to evidence.

### 11.4. Retention and Deletion

Each domain enforces its own retention policies, legal holds, deletion workflows, and backup lifecycles. Federation must honor deletion/retention rules without retaining unbounded copies in global analytics.

### 11.5. Key Ownership

Splitting data stores while sharing one broad global encryption key weakens the boundary. Specify key owners, decryption rights, key backup locations, and revocation/rotation steps if a domain is compromised.

## 12. Reliability, SLOs, and Blast-Radius Design

Splitting only helps when it isolates a concrete failure mode.

### 12.1. Failure Domains

- Region/account/cluster.
- Control-plane API/database.
- Queue/broker/worker pool.
- Identity provider and token issuer.
- Policy/evidence stores.
- Secrets/KMS.
- Network connectivity.
- Release pipelines and config distribution.
- Human on-call/approval processes.

### 12.2. SLO Independence

If Domain A demands 99.99% control-plane uptime while Domain B requires 99.9%, sharing releases or databases caps the higher-tier SLO. Splitting failure domains, deployment rings, and critical dependencies reduces correlated outages.

### 12.3. Blast-Radius Budgets

Ask:
- How many tenants can one bad deploy break?
- How many accounts does one leaked credential unlock?
- How many domains does one database corruption hit?
- How many production ops can one queue backlog stall?
- How many resources can one buggy policy rollout deny?

Set caps on tenants per cell, accounts per controller identity, and resources per control-plane shard.

### 12.4. Shared Global Services Remain Correlated Failure Points

Federated platforms often still share an identity provider, DNS, artifact registry, policy distributor, or global catalog. Define degraded modes, caches, failovers, and offline behavior for every shared dependency.

### 12.5. Recovery and Disaster Recovery

Each domain needs tailored RTO/RPO, independent backup/restore, and rebuildability from declarative config. Central federation registries also need DR plans — if a global registry is a SPOF, domains may lose discovery or authentication.

## 13. Scale, Capacity, and Cell-Based Architecture

As tenant counts and workloads grow, partitioning the platform into **cells** balances shared efficiency with failure isolation.

### 13.1. Cell Model

Each cell serves a bounded tenant slice with dedicated:
- API/control-plane replicas.
- Local database/schema shard.
- Queues and worker pools.
- Provider adapters.
- Runtime clusters/accounts if needed.
- Local observability/evidence collection.
- Independent rollouts/rollbacks.

A thin global layer handles tenant placement, standards, and discovery.

### 13.2. Choosing Cell Keys

Partition by:
- Region/jurisdiction.
- Business unit.
- Trust tier.
- Environment/criticality.
- Workload scale.
- Provider account boundary.

Never partition by display name or volatile attributes. Cell placement requires stable IDs and migration workflows.

### 13.3. Cell Sizing and Rebalancing

Oversized cells widen blast radius; tiny cells inflate operational overhead. Size using:
- Peak resource consumption.
- Tenant growth forecasts.
- Queue throughput.
- Database size/connection load.
- Provider quotas.
- Failure impact.
- On-call capacity.
- Upgrade durations.

Rebalancing must migrate tenants/workloads via a controlled plan, never just flipping a routing record.

### 13.4. Cell Independence

Cells should keep executing already-authorized workflows during brief global discovery outages within policy/cache bounds. However, never execute actions needing fresh authority if permissions or policy freshness cannot be verified.

### 13.5. Cell-Level SLOs

Track capacity, error rates, queue waits, upgrade status, and correlated failures per cell. Global averages hide a saturated cell.

## 14. Migrating from Shared to Dedicated or Federated

Splitting a platform impacts identity, ownership, state, audits, credentials, developer workflows, and support. Never start by spinning up a new instance and flipping DNS. Plan migrations by capability and dependency.

### 14.1. Defining the Migration Unit

Migrate by:
- One tenant and all its services/resources.
- One environment (e.g., production).
- One resource class (e.g., database provisioning).
- One capability (e.g., evidence collection).
- One trust domain or business unit.
- One cell covering a defined tenant group.

Choose the smallest verifiable unit that achieves the target boundary.

### 14.2. Pre-Migration Inventory

Gather:
- Tenants, teams, services, and ownership.
- Logical resource IDs and provider external IDs.
- Repositories, templates, and deployment pipelines.
- Workload identities, secrets, and trust relationships.
- Quotas, reservations, active operations, and queues.
- Policies, exceptions, approvals, and audit links.
- Evidence artifacts, retention, and data residency.
- Dependencies, consumers, DNS, network routes, and integrations.
- SLOs, alerts, runbooks, and on-call ownership.

Never rely solely on the service catalog; reconcile against provider inventory to catch uncataloged resources.

### 14.3. State Ownership During Transition

Every entity needs exactly one write authority at any point:
- Pre-cutover: shared registry is source of truth.
- During transfer window: migration controller owns state transitions.
- Post-cutover: destination registry assumes authority.
- Source retains only a read-only tombstone/reference.

Never let two platform instances reconcile and mutate the same resource or provider tag simultaneously.

### 14.4. Preparing the Destination

- Provision infrastructure and networking.
- Configure identity federation and workload identities.
- Provision databases/queues/evidence stores.
- Import policy baselines and capability contracts.
- Set up auditing, backups, restores, and monitoring.
- Configure provider account permissions.
- Run conformance tests.
- Test restores and rollbacks.
- Register the destination cell/domain in the global registry.

### 14.5. Data Migration

For catalogs, operations, quotas, and evidence:
- Decide what data copies vs. stays linked by reference.
- Preserve stable IDs or traceable mappings.
- Preserve original timestamps, actors, and provenance.
- Validate counts, checksums, and referential integrity.
- Enforce access policies during transfer.
- Re-issue secrets cleanly rather than copying where possible.
- Never transfer raw evidence out of restricted jurisdictions.
- Define post-cutover source retention and deletion.

### 14.6. Resource Migration Does Not Always Mean Recreating

Some resources keep their provider external IDs and only switch management bindings. Others require snapshot/restore, replication, or recreation. Evaluate data loss, downtime, IP/DNS shifts, credentials, encryption keys, backups, and consumer compatibility.

## 15. Coexistence, Cutover, and Rollback

In large migrations, shared and dedicated platforms coexist for a period. Coexistence requires crisp routing and ownership.

### 15.1. Migration Phases

~~~mermaid
flowchart TD
    Inventory["Inventory and classify tenants/resources"] --> Design["Approve target boundary and decision record"]
    Design --> Build["Build destination domain/cell"]
    Build --> Validate["Conformance, security, DR and load tests"]
    Validate --> Shadow["Shadow read / metadata sync"]
    Shadow --> Freeze["Freeze source writes for migration unit"]
    Freeze --> Transfer["Transfer state, identities and resource bindings"]
    Transfer --> Cutover["Switch routing and operational ownership"]
    Cutover --> Observe["Observe SLO, audit, quota and runtime"]
    Observe --> Stable{"Success criteria met?"}
    Stable -->|Yes| Retire["Retire source bindings and old credentials"]
    Stable -->|No| Rollback["Rollback using recorded source of truth"]
~~~

### 15.2. Shadow Mode

The destination reads and evaluates state in parallel without performing destructive actions. Compare:
- Catalog/resource counts.
- Policy evaluation results.
- Ownership mappings.
- Quota usage.
- Evidence freshness.
- Provider observed state.
- API responses and latencies.

Shadow mode catches mapping bugs before the destination becomes writer.

### 15.3. Cutover

A cutover plan specifies:
- Migration unit and start/end windows.
- Change freeze or write coordination.
- Source/destination writer authority.
- Routing switches.
- Handling of in-flight operations.
- Quota reservation transfers.
- Credential revocations/rotations.
- Validation checklists.
- Decision owner and rollback authority.

### 15.4. In-Flight Operations

Never duplicate a running job across two workers. Choose to:
- Drain before cutover.
- Pause and hand off via checkpoints.
- Cancel/recreate if idempotent.
- Finish at source then transfer resource ownership.
- Recover manually if provider state is ambiguous.

Every operation needs one execution owner and an idempotency key. A resource creation must never execute twice because queues migrated.

### 15.5. Rollbacks Require Explicit Conditions

Rolling back is rarely as simple as flipping routing back to the source:
- Destination may have accepted new writes.
- Provider resources may have mutated.
- Legacy identities/credentials may be revoked.
- Data stores may have diverged.
- Quotas and cost allocations transferred.
- Newer policy versions may conflict.

Decision records must define rollback boundaries, data reconciliation, and points of no return. Past that point, forward-fix rather than rolling back.

### 15.6. Retiring the Source

Retire only after confirming:
- Zero active operations remain.
- Destination is verified.
- Provider resources carry accurate owners.
- Audit/evidence links resolve.
- Old credentials are revoked.
- Legacy routing and DNS are closed.
- Backup/retention rules are satisfied.
- On-call and runbooks have transitioned.

## 16. Service Catalog, APIs, and Developer Experience Across Multiple Domains

Splitting management domains must not force developers to navigate internal plumbing. A shared portal can offer a single entry point routing requests via tenant/service metadata.

### 16.1. Global Catalog vs. Local Catalog

Global discovery may surface:
- Service name and stable ID.
- Owning domain/team.
- Capability type.
- Permitted documentation/runbook links.
- API contracts/versions.
- Approved health summaries.
- Request paths and support contacts.

Local catalogs keep:
- Granular resource identifiers.
- Policies/evidence.
- Cost breakdowns.
- Security findings.
- Secret references.
- Sensitive deployment/runtime metadata.

### 16.2. API Routing

API gateways resolve `tenant → management domain/cell → local API`. Enforce:
- Signed routing metadata or authoritative registry lookups.
- Audience and tenant verification at destination.
- Idempotency keys preserved across routing.
- Stable operation IDs or traceable mappings.
- Clear timeout/retry semantics.
- Per-domain rate limits.
- Zero fallback to another domain when tenant verification fails.

### 16.3. Shared API Contracts, Independent Implementations

Federated instances should implement shared capability contracts:
- Resource create/update/delete.
- Operation status and cancellation.
- Quota/admission responses.
- Metadata schemas.
- Policy decision references.
- Error codes.
- Audit correlations.
- Lifecycle events.

Domains need not share identical databases or deployment engines. Compatibility tests and contract versioning form the glue.

### 16.4. Developer Experience

Developers need visibility into:
- Which domain/cell hosts their service.
- Available capabilities.
- Appropriate routing info for requests.
- Quotas, queues, and statuses.
- Required policies/approvals.
- Support owners.
- Migration/deprecation notices.

Never expose internal network topology, account IDs, or security internals unless required for work.

### 16.5. Never Let Every Domain Invent a Different Golden Path

Golden paths may vary in provider/region implementation while keeping consistent interfaces, docs, metadata, and lifecycles. Where real differences are required, catalogs must document capabilities and constraints explicitly.

## 17. Operations: Running Multiple Management Domains

Multiple instances help only if the organization can operate them consistently.

### 17.1. Platform Fleet Management

Maintain a fleet inventory per domain/cell tracking:
- Instance ID, region, and trust tier.
- Software version and policy bundle version.
- Owners/on-call.
- Capacity, tenant counts, and resource counts.
- Dependencies and shared services.
- Backup/restore status.
- Certificate/key expirations.
- SLOs/error budgets.
- Upgrade status and drift.

### 17.2. Release Rings

Roll out platform releases progressively:
1. Test/sandbox cell.
2. Internal development cell.
3. Low-risk tenant cells.
4. General production cells.
5. Regulated/critical cells after conformance checks.

Domains can keep independent release cadences within policy minimums and security patch deadlines. Never let "independence" become an excuse to delay critical patches indefinitely.

### 17.3. Configuration Management

- Versioned global defaults.
- Declared and reviewed domain overrides.
- No secrets copied through config repos.
- Drift detection between declared and deployed configs.
- Canaries and rollbacks on rollouts.
- Reject or quarantine unknown configurations by risk.

### 17.4. On-Call and Escalation

Each domain needs primary/secondary on-call, incident commander paths, and dependency escalations. The global platform team needs fleet-level visibility to spot correlated incidents without accessing raw tenant data outside its authority.

### 17.5. Shared Support Model

A single support portal can route tickets to domain owners. Cross-domain incidents require coordination protocols and one incident lead — never let teams improvise independently when outages hit shared identity, DNS, or artifact registries.

### 17.6. Upgrade Burden

Every instance requires:
- OS/runtime/dependency patching.
- Database/broker upgrades.
- Certificate/key rotation.
- Policy bundle updates.
- Backup/restore testing.
- Security scanning.
- Capacity planning.
- Incident drills.

Without automation and fleet management, multiplying instances multiplies toil and configuration drift.

## 18. TCO: Costs of Shared vs. Dedicated

Comparing cloud bills alone ignores staffing, risk, and engineering complexity.

### 18.1. Cost Components

| Cost | Shared | Dedicated/Federated |
| --- | --- | --- |
| Compute/storage baseline | High sharing efficiency | Potential idle capacity per instance |
| Control-plane operations | One smaller fleet | Many DBs, queues, controllers |
| Security | One large boundary to harden | Multiple trust boundaries and key lifecycles |
| Upgrades | One release train | Fleet rollouts, compatibility, drift |
| On-call | Shared team yet wide blast radius | Domain teams or fleet support |
| Compliance | Simpler central controls | Local evidence/retention and audit mappings |
| Customization | Constrained to common denominator | High autonomy, higher fork risk |
| Incident cost | Can impact many tenants | Can shrink blast radius |
| Integration | Fewer endpoints | Federation, routing, identity complexity |
| Migration | Fewer initial moves | Setup cost and ongoing migrations |

### 18.2. TCO Model

Express total cost conceptually as:

\[
TCO = Infrastructure + Operations + Security + Compliance + Integration + ExpectedFailureCost
\]

`ExpectedFailureCost` estimates incident probability × impact, requiring explicit assumptions rather than false precision.

### 18.3. Hidden Costs of Dedicated

- Idle compute/database capacity.
- 24/7 on-call coverage across multiple instances.
- Patch lag when teams fall behind.
- Policy divergence and conformance overhead.
- Duplicated catalogs/inventories.
- Federation outages.
- Cross-domain support coordination.
- Backup/restore complexity.
- Licensing/provider account overhead.

### 18.4. Hidden Costs of Shared

- Tenant-specific exceptions and workarounds.
- Complex, hard-to-test authorization matrices.
- Contention on shared dependencies.
- Correlated failures and wide blast radii.
- Harder compliance proof.
- Releases blocked by one tenant's special constraint.
- Central platform team becoming a bottleneck.

### 18.5. Break-Even Is Not Just Utilization

Dedicated infrastructure may burn more compute while lowering expected incident costs or satisfying legal mandates. Shared platforms may look cheaper on paper yet create heavy engineering toil and slow approvals. Weigh total cost against risk appetite.

## 19. Governance and Ownership Across Multiple Domains

Federation requires clarity on who owns global standards, local execution, and cross-domain decisions.

### 19.1. Roles

| Role | Responsibility |
| --- | --- |
| Global platform governance | Capability contracts, baseline standards, fleet conformance |
| Domain platform owner | Instance lifecycle, local ops, capacity |
| Product owner | Tenant requirements, service ownership, budgets |
| Security authority | Trust boundaries, identity, mandatory controls |
| Data governance | Residency, classification, evidence handling |
| SRE/operations | SLOs, incident coordination, DR |
| Finance | Cost allocation and provider commitments |
| Developer experience | Consistent portals/catalogs/golden paths |

### 19.2. Global Standards

Global standards can govern:
- Required identity claims.
- Minimum security baselines.
- Audit/evidence contracts.
- Metadata taxonomies.
- API compatibility.
- Incident reporting.
- Backup/restore verification.
- Release security and patch deadlines.

### 19.3. Local Authority

Domain owners may:
- Manage local teams/approvers.
- Pick capacity profiles inside global bounds.
- Set local deployment windows.
- Add stricter policies.
- Coordinate local incident response.
- Manage local evidence retention meeting global minimums.

### 19.4. Cross-Domain Dependency Governance

Service A in Domain X calling Service B in Domain Y needs:
- Consumer/provider owners.
- API contract and version.
- Identity and authorization.
- Network connectivity.
- Data-sharing classification.
- Rate limits and SLOs.
- Incident contacts.
- Deprecation/migration plans.

### 19.5. Exceptions Do Not Propagate Across Federation

An exception in Domain A does not apply in Domain B. When resources move domains, re-evaluate policies, evidence, ownership, and authority at the destination. Global invariants remain enforced everywhere.

## 20. Decision Matrix: Matching Isolation Level to Requirements

Use this table as a starting guide, not an automated decision.

| Requirement | Logical Isolation | Dedicated Resource Pool | Dedicated Management Domain | Independent Platform |
| --- | --- | --- | --- | --- |
| Per-team quotas | Fits | Often overkill | Usually unnecessary | Unnecessary |
| Noisy-neighbor workloads | Try quotas/fairness first | Usually fits | If queues/control plane also choke | Only for broad failure/trust gaps |
| Higher production SLO | May fall short | Dedicated node/worker pools | Potentially needed | When control plane needs independence |
| Different data residency | Only if data store supports regional partitioning | Dedicated region/account may suffice | When governance data must also split | When multiple control/data systems must isolate |
| Separate admin/trust roots | Usually insufficient | Insufficient if control plane shared | May fit | Required if both trust root and control plane must split |
| Dedicated policy approvers | Policy scopes may suffice | Unnecessary | Fits | Not by default |
| Separate audit/evidence retention | Partitions/ACLs may suffice | Dedicated store may suffice | Fits | When audit boundaries must be fully independent |
| Very large tenant scale | Sharding/cells | Cells/dedicated pools | Per scale domain | When one domain breaks capacity envelope |
| Independent upgrade cadence | Release rings may suffice | Not strictly required | Fits | When API/control-plane versions must diverge |
| Regulatory admin separation | Hard if global admins have access | Insufficient | May be needed | If shared control plane retains privileged access |
| Custom developer branding | Portal config | Unnecessary | Unnecessary | Overkill |
| Provider account quotas | Quotas/adapters | Dedicated account/project | Possibly unnecessary | Not by default |

### 20.1. Minimum-Sufficient Split Rule

1. Identify the exact control or failure mode to prevent.
2. Locate the first layer able to enforce that boundary reliably.
3. Inspect shared dependencies behind that boundary.
4. Confirm identities and credentials cannot cross it.
5. Measure residual risk.
6. Escalate isolation only if residual risk exceeds appetite or compliance mandates it.

### 20.2. Hybrid Decisions

For example:
- Shared portal and catalog.
- Shared identity federation paired with domain-scoped workload identities.
- Shared policy invariants paired with local policy bundles.
- Regional raw evidence stores feeding signed summaries upward.
- Dedicated production clusters and provider accounts.
- Shared documentation and capability contracts.

Hybrids reduce cost compared to full duplication while honoring hard boundaries.

## 21. Real-World Example: Splitting a Production Domain for Regulated Workloads

### 21.1. Context

Northstar Retail operates three workload groups:
- `checkout` and `fulfillment` share an IDP for dev/staging.
- A regulated business unit handling `restricted` data needs dedicated approved regions, key ownership, and evidence retention.
- Production `checkout` requires high SLOs and independent maintenance windows.

The shared IDP already enforces tenant isolation, RBAC, quotas, and per-tenant queues. However:
- Global platform operators hold admin rights on the shared production cluster.
- Evidence collectors ship raw metadata to a central store outside regions approved for regulated data.
- A past control-plane upgrade paused production provisioning alongside staging.
- Production worker pools share cloud account API quotas with previews.

### 21.2. Assessment

No need to duplicate everything at once. Categorize:
- Global capability contracts, portal shell, and developer docs can stay shared.
- Regulated evidence/raw audit logs require dedicated local stores and key authorities.
- Production runtimes need dedicated accounts/clusters and network boundaries.
- Production workflow workers/provider adapters need separation or strong execution-identity/queue boundaries.
- Identity federation can share an issuer if claims, admin roles, and token trust satisfy boundaries; workload credentials must split.
- Global policy invariants distribute versioned; regulated domains govern local policies/approvers.

### 21.3. Target Topology

1. Shared developer portal with tenant-aware routing.
2. Global service discovery sharing only authorized metadata.
3. Dedicated regulated management domain with local catalog/evidence.
4. Dedicated production control/workflow cell for critical workloads.
5. Dedicated provider accounts, KMS keys, and clusters.
6. Global conformance reporting receiving signed summaries, zero raw `restricted` evidence.
7. Local on-call, backups/restores, and incident runbooks.

### 21.4. Migration Sequence

- Stand up destination domain and verify trust/keys/networking.
- Import service metadata and policy baselines.
- Shadow-evaluate resources and compare evidence.
- Migrate one staging workload to verify end-to-end.
- Migrate production workloads during maintenance windows.
- Transfer provider bindings and ownership.
- Switch routing and operational control.
- Verify SLOs, audits, costs, and access controls.
- Revoke legacy source credentials.
- Retire source bindings once evidence/retention checks pass.

### 21.5. Success Criteria

- Global operators cannot read raw `restricted` evidence.
- Production failures never take down the staging control plane.
- Production provider quotas cannot be starved by preview bursts.
- Evidence stays inside approved regions and key authorities.
- Developers retain one consistent entry point and capability contract.
- Policy/upgrade drift across domains is surfaced automatically.
- On-call teams can operate and recover each domain independently.

## 22. Technical Questions Before Approving a Split

### 22.1. Identity and Access

- Who holds admin rights on source and destination?
- Can any global credentials or break-glass paths cross the boundary?
- How are workload identities, secrets, and keys re-issued?
- How are token audiences, issuers, and revocations handled?
- How are cross-domain calls authorized?

### 22.2. Data and State

- Which entities carry stable IDs?
- Where is the source of truth pre-, during, and post-cutover?
- Can raw evidence/audit logs replicate?
- Are backup/restore and retention compatible?
- How do quota reservations and active operations transfer?
- How is data divergence detected and reconciled?

### 22.3. Runtime and Providers

- Must provider accounts, regions, networks, and DNS split?
- Do shared KMS, registries, artifact stores, or observability still create correlated failures?
- What privileges do controllers hold at the destination?
- Are provider external IDs preserved or recreated?
- How is provider quota headroom allocated?

### 22.4. Operations

- Who is on-call?
- Who patches and upgrades?
- Who owns vulnerability remediation?
- Are backup/restore tests executed independently?
- Are SLOs/error budgets measured per domain?
- Can fleet dashboards detect domain drift?
- Do cross-domain incidents have designated commanders and escalation paths?

### 22.5. Economics and Exit

- What is 3-year TCO including staffing and operations?
- Is staffing sufficient to run dedicated domains?
- When could domains re-merge if needs shift?
- What is the exit plan for providers/accounts/licenses?
- Can catalogs, policies, evidence references, and resource bindings export/import cleanly?

## 23. Failure Modes and Mitigations

| Failure Mode | Consequence | Control |
| --- | --- | --- |
| Global identity provider outage | Multiple domains fail to authenticate | TTL-bounded cached claims, emergency paths, clear degraded modes |
| Federation registry outage | Cannot route tenants/services | Signed local routing caches, bounded offline behavior |
| Global policy distribution outage | Domains miss new policies | Version pinning, freshness bounds, local mandatory baselines |
| Shared DNS outage | Multiple instances unreachable | Redundant DNS, local resolution, failover |
| Artifact registry outage | Deployments blocked | Replication/caches, signed artifacts, local mirrors |
| Single cell DB failure | Cell tenants lose control plane | Cell DR, backups/restores, automated rebuilds |
| Central portal outage | Developers cannot submit new requests | Local API/CLI paths if policy allows |
| Credential leak in Domain A | Attackers impact A | Scoped credentials, rotation, zero global admins |
| Policy version divergence | Uneven assurance | Fleet conformance, version alerts, rollout deadlines |
| Evidence replication lag | Global dashboard stale | Freshness metadata, authoritative local views |
| Cross-domain network partition | Service dependencies fail | Explicit degraded contracts, retries/backpressure |
| Migration split-brain | Two instances manage one resource | Single-writer leases/authority, fencing tokens |
| Understaffed dedicated domain | Slow patching/incident response | Readiness gates, shared SRE support, consolidation plans |

### 23.1. Split-Brain

A critical migration hazard: two controllers believing they own the same resource create duplicates, overwrite tags, or trigger destructive deletes. Use writer leases, fencing tokens, ownership epochs, and idempotent provider ops. Only one authority may mutate a resource at a time.

### 23.2. Global Outages vs. Local Autonomy

A domain can keep operating pre-authorized tasks during global-layer outages within strict bounds:
- Cached policies remain within validity windows.
- Identity claims remain valid.
- Local audits continue recording.
- Never mint new trust or change global invariants offline.
- Reconcile events upon reconnection.

### 23.3. Dedicated Domains Without Operators

Never launch a dedicated production domain without on-call coverage, patching, backup/restore, and incident capability. Dedicated infrastructure never automatically boosts reliability.

## 24. Governance Metrics and Fleet SLOs

Across multiple domains, monitor both per-domain health and fleet-wide consistency.

| Metric | Meaning |
| --- | --- |
| Domains/cells by tier | Architectural fragmentation |
| Tenants per cell | Blast radius and density |
| Cross-domain dependency count | Coupling level |
| Policy conformance rate | Domain adherence to global baselines |
| Version skew | Drift in platform/policy versions |
| Upgrade lead time | Fleet rollout speed |
| Failed upgrade/rollback rate | Release quality |
| Domain SLO/error budgets | Reliability per boundary |
| Correlated incident counts | Failures still propagating via shared dependencies |
| Credential scope violations | Breached trust boundaries |
| Evidence residency violations | Governance data sitting in wrong locations |
| Fleet operational toil | Staffing cost of running multiple instances |
| Idle capacity ratio | Over-provisioning from splitting |
| Migration success/rollback rate | Domain-transfer reliability |
| Cross-domain API availability | Federation reliability |

### 24.1. Illustrative SLOs

- 100% of domains have assigned owners/on-call and backup/restore runbooks.
- 100% of domains report policy/software versions and conformance.
- Critical security patches roll out within defined deadlines.
- Zero workload credentials hold cross-domain admin rights absent governed exceptions.
- 100% of migrations enforce single-writer rules and rollback/forward-fix plans.
- Global discovery never exposes `restricted` raw metadata.
- Cross-domain dependency outages have tested degraded modes.

Targets should match risk appetite and operational capacity. Never set SLOs on instance counts; measure outcomes and residual risk.

### 24.2. Periodic Topology Reviews

Review on schedule or upon triggers:
- Tenant growth exceeding cell capacity.
- New regulatory mandates.
- Incidents revealing wider-than-assumed blast radius.
- Domain staffing shortfalls.
- New shared dependencies emerging.
- Material shifts in TCO or idle capacity.
- Platform version divergence crossing thresholds.

## 25. Architecture Boundary Test Suite

### 25.1. Isolation and Identity

1. Tenant A cannot read Tenant B's resources/evidence.
2. Domain A's workload identity cannot assume roles in Domain B.
3. Global portal cannot bypass destination authorization.
4. Break-glass in Domain A cannot unlock Domain B.
5. Revoked user/group claims do not retain permissions indefinitely.
6. Cross-domain API calls enforce explicit audience/scope.
7. Resource transfers leave zero permission gaps or overlaps.
8. Destinations reject operations carrying mismatched tenant/domain bindings.

### 25.2. Control Plane and Policy

9. Upgrading Cell A does not make Cell B unavailable.
10. Global policy updates carry versions/signatures and staged rollouts.
11. Domain policies cannot relax global invariants.
12. Policy distribution outages honor freshness/degraded rules.
13. One cell DB outage leaves other cells' local state intact.
14. Shared catalogs show only permitted metadata.
15. Evaluator versions report cleanly and pass conformance tests.

### 25.3. Data/Evidence Residency

16. Raw `restricted` evidence never replicates outside approved regions.
17. Domain A's keys cannot decrypt Domain B's data.
18. Global reporting receives only approved summaries/attestations.
19. Retention/deletion enforces at domain authorities.
20. Evidence exports carry audits and authorization.
21. Backups/restores honor data residency and key controls.

### 25.4. Migration and Split-Brain

22. Source and destination never mutate the same resource simultaneously.
23. Fencing tokens block stale controllers post-cutover.
24. In-flight operations never double-execute.
25. Quota reservations transfer once or reconcile cleanly.
26. Rollbacks after partial cutover preserve data consistency.
27. Source credentials revoke after successful cutover.
28. Provider external IDs map accurately.
29. Audit histories retain original actors/timestamps/provenance.
30. Destinations rebuild from backups and declarative configs.

### 25.5. Reliability and Scale

31. Cell failures stay within blast-radius budgets.
32. Global identity outages follow tested degraded modes.
33. Cell A queue/provider bursts do not throttle Cell B.
34. Autoscaling honors downstream caps.
35. Fleet upgrades support canaries/rollbacks.
36. Shared DNS/artifact/registry dependencies have tested failure modes.

Acceptance tests must prove boundaries across real authorization paths and provider operations — inspecting Terraform configs or network diagrams alone is insufficient.

## 26. Exercise: Choosing a Topology for a Multi-Business-Unit IDP

**Context:** Northstar Retail has:
- `checkout` and `fulfillment` sharing dev/staging.
- `analytics` running heavy batch workloads.
- One regulated unit needing dedicated data residency and key authority.
- Production `checkout` needing high SLOs and independent maintenance windows.
- A shared global service catalog and portal used across teams.
- One central platform team plus domain teams with varying operational maturity.

### 26.1. Tasks

1. Graph dependencies across portal, catalog, identity, policy, evidence, workflows, and runtimes.
2. Define trust boundaries and global invariants.
3. Separate requirements met by quotas/namespaces from those needing dedicated resource pools.
4. Pick components to split: evidence, keys, provider accounts, clusters, queues, workers, policy authorities.
5. Propose shared-management/dedicated-data-plane or federated topologies.
6. Define global/local policy ownership and precedence.
7. Design identity federation and workload credentials.
8. Write a decision record covering risks, TCO, assumptions, and review triggers.
9. Build a migration sequence: shadow mode, cutover, and rollback.
10. Handle in-flight operations and quota reservations.
11. Set SLOs per domain and for shared dependencies.
12. Write tests for split-brain, cross-domain access, and evidence residency.
13. Design fleet dashboards, upgrade rings, and on-call.
14. Define criteria for when to re-merge or spin up another cell.

### 26.2. Solution Hints

- Keep the global portal and capability contracts shared for consistent DevEx.
- Use logical tenant isolation for teams with aligned trust/policies.
- Split evidence/key authorities for regulated domains when data boundaries demand it.
- Dedicate production accounts/clusters/worker pools when SLOs and blast radius diverge.
- Adopt cell-based architecture for scale and failure isolation.
- Federate standards and minimal metadata; never arbitrarily replicate raw evidence.
- Enforce a single writer authority during migrations.
- Use conformance tests and fleet management to prevent policy/version drift.
- Gate dedicated domain launches on staffing, DR, and operational readiness.

## 27. Game Day: Isolating a Cell and Verifying Blast Radius

### 27.1. Hypothesis

"When Cell A's control plane or worker pool fails, tenants in Cell B stay within platform SLOs; global discovery may degrade without leaking data; Cell A's recovery triggers zero split-brain or duplicate operations."

### 27.2. Preparation

- Two test cells A and B with dedicated tenants.
- One explicitly identified shared dependency (e.g., identity federation or artifact registry).
- Per-cell API, queue, worker, DB, SLO, and audit metrics enabled.
- Rollback, restore, and incident commander ready.
- Stop criteria defined if cross-cell data access or production-like impact occurs.

### 27.3. Steps

1. Run baseline requests and operations in both cells.
2. Build a workload backlog in Cell A.
3. Inject failures into Cell A's worker pool or local control-plane DB.
4. Confirm Cell B keeps accepting and completing operations.
5. Attempt to access Cell B's evidence/resources using Cell A's identity.
6. Test global portal/discovery while federation dependencies lag.
7. Revoke a Cell A workload identity and verify credentials fail immediately.
8. Recover Cell A from backup or failover per runbook.
9. Drain queues at bounded rates, verifying idempotency and fencing.
10. Reconcile resource inventory, quotas, audits, and evidence.
11. Review SLOs/correlated failures against the dependency graph.
12. Log action items wherever shared dependencies still couple both cells.

### 27.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Failure isolation | Cell B holds SLO while A fails |
| Identity boundaries | A cannot read/assume B's privileges |
| Data boundaries | Evidence/raw metadata never cross cells |
| Single writer | Zero duplicate controllers/mutations |
| Recovery | A recovers with consistent audits/state |
| Queue safety | Drains avoid thundering herds |
| Shared dependency visibility | Correlated dependencies identified |
| Operational readiness | On-call/restore/runbooks succeed |
| Governance | Policy versions/conformance continue reporting |
| Developer experience | Portal surfaces degraded states and next actions |

## 28. Anti-Patterns When Deciding to Split Platforms

### 28.1. Splitting Simply Because "Too Many Tenants"

Tenant count alone never proves dedicated instances are needed. **Measure resource scale, contention, and failure impact.**

### 28.2. Splitting Clusters While Sharing Global Admin Credentials

Blast radius stays global. **Split workload identities and privilege boundaries.**

### 28.3. Cloning the Entire Platform for One Minor Need

Creates needless operational overhead. **Split only the relevant capability or resource pool.**

### 28.4. Federation Without Global Invariants

Every domain invents its own security baseline. **Mandate standards, conformance, and versioning.**

### 28.5. Treating the Global Portal as Authority

Faulty UI routing risks cross-tenant leaks. **Destinations must always verify identity and tenant bindings.**

### 28.6. Two Controllers Managing One Resource

Causes duplicate creates/deletes and tag drift. **Enforce single writers, fencing tokens, and ownership epochs.**

### 28.7. Copying Raw Evidence into Global Stores

Violates residency/privacy or widens access. **Federate minimal metadata and signed summaries.**

### 28.8. Dedicated Domains Lacking On-Call/DR

Dedicated instances become unmaintained failure points. **Enforce readiness gates pre-launch.**

### 28.9. Local Policies Relaxing Global Invariants

Creates unsafe policy forks. **Enforce clear precedence for global mandatory controls.**

### 28.10. Migrating by Changing DNS Only

Identities, quotas, audits, in-flight ops, and provider bindings remain on the source. **Migrate state and authority, not just routing.**

### 28.11. Rolling Back Without Accounting for Data Divergence

Reverting to source loses newer destination writes. **Define points of no return and forward-fix plans.**

### 28.12. Too Many Tiny Cells

Multiplies idle capacity, patching, and on-call burden. **Size cells by blast radius and TCO.**

### 28.13. Lacking an Exit Strategy

Dedicated domains linger after needs vanish. **Define review triggers and merge/consolidation plans.**

## 29. Pre-Split Decision Checklist

1. Are the problem statement and affected tenants clear?
2. Do evidence, metrics, and incidents show the shared model fails requirements?
3. Are trust boundaries and threat models defined?
4. Have regulatory, data residency, and key mandates been verified?
5. Are control-plane and data-plane boundaries distinguished?
6. Are shared dependencies and correlated failures mapped?
7. Have current quotas, fairness, and bulkheads been evaluated?
8. Do SLOs and maintenance windows diverge materially?
9. Do identity, admin, or workload credentials require separate trust roots?
10. Do data, evidence, or audits need dedicated stores, keys, or retention?
11. Which exact capabilities truly need splitting?
12. Would logical isolation or dedicated resource pools suffice?
13. Does a dedicated management domain solve the exact authority issue?
14. Does an independent platform have sufficient justification and staffing?
15. Are global invariants and local policies cleanly delineated?
16. Are federation, API, and catalog contracts compatible?
17. Does TCO include infrastructure, staffing, compliance, and expected failure costs?
18. Does the destination have on-call, backup/restore, and patching capacity?
19. Are migration units, sources of truth, and single-writer plans clear?
20. Are in-flight operations, quotas, and resource bindings accounted for?
21. Are shadow mode and conformance tests prepared?
22. Do cutover/rollback/forward-fix plans have owners and stop criteria?
23. Are credential revocation/rotation and key ownership planned?
24. Are data residency, retention, and deletion preserved across migration?
25. Are fleet management and release rings ready?
26. Can SLO and blast-radius metrics be measured before and after?
27. Do cross-domain dependencies have degraded modes?
28. Are exit/consolidation triggers defined?
29. Are developer experience and support routing consistent?
30. Does the decision record capture approvers, review dates, and residual risks?

## 30. Post-Split Operations Checklist

1. Does every domain/cell have an owner and on-call rotation?
2. Are platform/policy versions inventoried across the fleet?
3. Are global conformance and local policy drift measured?
4. Are identity federation and workload credentials reviewed/rotated?
5. Are unnecessary global admin credentials eliminated?
6. Do evidence and raw data stay in authorized regions and key authorities?
7. Do shared dependencies have SLOs and failure drills?
8. Do cell capacities, queue waits, and utilization hold headroom?
9. Are upgrade rings and rollbacks verified?
10. Are backups/restores tested independently?
11. Do cross-domain APIs carry contracts, versions, and owners?
12. Does audit/evidence federation avoid leaking raw `restricted` data?
13. Are tenant routing and authorization verified at destinations?
14. Do in-flight migrations/transfers enforce single writers?
15. Are on-call and cross-domain incident coordination drilled?
16. Are TCO, idle capacity, and operational toil tracked?
17. Are shared-failure correlations analyzed?
18. Are review triggers for rebalancing, merging, or adding cells acted upon?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, deciding whether to split management domains or platform systems balances **trust, compliance, blast radius, SLOs, scale, autonomy, and total cost of ownership**. A shared IDP safely serves multiple teams when tenant isolation, identity, quotas, fairness, policies, and evidence are rigorously enforced. When diverging needs outgrow logical isolation or shared failure domains, organizations can split resource pools, management domains, control planes, or adopt federated cells.

The decision workflow moves from **defining boundaries to protect → gathering evidence and dependency graphs → evaluating isolation tiers → splitting minimal required components → designing identity/policy/data/operations → writing decision records → shadow migration/cutover → verifying SLOs and residual risk → managing the fleet and reviewing periodically**. Splitting clusters while keeping global credentials or shared evidence stores fails to shrink blast radius; spinning up multiple platform instances without staffing and fleet automation worsens reliability.

The goal is not maximizing platform instances. The goal is placing the right boundaries so every team gets appropriate autonomy, data and workloads stay protected, incidents stay contained within acceptable limits, and developers enjoy a consistent self-service experience. Grounded in evidence, clear ownership, and explicit transition/exit plans, an IDP can scale from one shared platform to a multi-domain model without sacrificing engineering standards or operability.
