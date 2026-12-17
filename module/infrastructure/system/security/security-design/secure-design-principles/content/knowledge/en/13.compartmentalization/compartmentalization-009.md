# Trading Off Isolation vs Complexity

> **Chapter:** Compartmentalization  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Selecting an isolation level matched to risk and operational capacity, rather than assuming finer splitting always makes a system safer. Applying least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction in pre-deployment architectural decisions.

## 1. The problem: is stronger isolation always better?

A multi-organization SaaS platform can store all data in one database, run one shared application cluster, and use one worker pool for every customer's requests. This model is easy to deploy and optimizes resource utilization, yet if an authorization bug lets a worker read another organization's data, the impact scope can be massive.

The architecture team proposes splitting **one database, one worker set, and one infrastructure cluster per tenant**. This can bound impact across more edges, yet also creates more accounts, secrets, pipelines, policies, backups, patching workflows, and misconfiguration points. As tenant counts grow, maintaining isolated environments can itself become a new source of risk.

This is the **isolation vs complexity trade-off**. The goal is not maximizing barrier layers, but designing **compartments** independent enough that a failure or compromise in one zone does not spread automatically to others, while remaining simple enough to verify, patch, monitor, and recover.

An isolation decision is valuable when it answers:

- **Isolate from whom or what?** Other tenants' users, exploited processes, operators, failing services, or traffic spikes?
- **Protect which assets?** Data, keys, control authority, service availability, or task integrity?
- **Which boundary actually blocks the behavior?** DB roles, process identities, sandboxes, network policies, cloud accounts, separate keys, or control-plane rights?
- **Which risks shrink and which grow?** Blast radius may shrink, while config drift, concentrated admin rights, distributed dependencies, and operational cost may rise.
- **Can it be proven?** Test a compromised compartment, probe bypass paths, and measure safe operability.

### Learning outcomes

After this lesson, learners can:

1. Distinguish isolation across data, identity, processes, networks, secret keys, admin privileges, and operational failures.
2. Compare isolation levels for multi-tenant SaaS and multi-workload systems without conflating them.
3. Estimate blast radius, shared dependencies, and configuration, operational, and recovery costs.
4. Spot **cosmetic isolation**: per-tenant databases sharing one admin credential, or containers in separate namespaces holding broad host privileges.
5. Design an incremental isolation plan backed by ADRs, negative tests, and operational criteria.

## 2. What do compartmentalization and isolation actually mean?

**Compartmentalization** splits a system into zones with clear boundaries to reduce the chance that a bug, leaked secret, or limited-privilege user can access assets outside their authorized zone. **Isolation** is the degree of separation enforced between those zones by concrete mechanisms.

Never treat "two services," "two namespaces," or "two databases" as automatically creating two independent security zones. Inspect **effective privileges** and **connectivity paths** between them.

| Isolation type | Questions to ask | Example mechanisms | What it does not guarantee alone |
|---|---|---|---|
| **Data** | Which data can each subject read/write? | Tenant predicates, DB roles, RLS, separate schemas or DBs | Does not stop an app holding broad credentials from reading wrong data when compromised |
| **Identity & privilege** | Do processes/services/tenants share credentials? | Workload identities, separate accounts, IAM scopes, token audiences | Does not block access if one role holds privileges across all zones |
| **Process & compute** | How does code execution in one process affect others? | Separate OS users, sandboxes, containers, VMs, dedicated hosts | Containers are not absolute boundaries; shared kernel/runtime risks remain |
| **Network** | Which workloads can reach which ports/services? | Network policies, firewalls, segments, egress allowlists | Does not enforce row-level DB authorization or end-user permissions |
| **Secrets & keys** | Who can read or use another zone's keys? | Secret stores, KMS key policies, scope-bound keys | Ineffective if one service holds rights to decrypt every zone's keys |
| **Control plane** | Who can alter config and bypass other isolation layers? | Separate admin roles, accounts/projects, SoD, JIT | Does not protect if one global admin can rewrite all policies |
| **Resources & faults** | Can one tenant exhaust CPU, queues, quotas, or cause outages for others? | Separate pools/queues, quotas, rate limits, bulkheads, cells | Does not necessarily protect data confidentiality |
| **Operations & backups** | Do backups, logs, analytics, deploys, and restores cross boundaries? | Separate stores, export limits, restore permissions, zoned deploy environments | Fails if copies still consolidate all data into one broad-access place |

Thus, isolation is a **set of threat-verified guarantees**, not a technology label. Define "isolate what, from whom, under which conditions" before choosing containers, VMs, dedicated databases, or separate cloud accounts.

### 2.1. Distinguishing isolation goals

- **Confidentiality:** if tenant A's process is compromised, can it read tenant B's data?
- **Integrity:** can tenant A or worker A alter B's jobs, keys, or data?
- **Availability:** can extreme load or faults in A take down B's service?
- **Control-plane integrity:** can a user or service rewrite policies to erase all boundaries?
- **Recoverability:** can A be isolated and recovered without restoring or halting all of B?

A design can achieve strong availability isolation yet weak confidentiality—for example, two separate worker pools with quotas sharing one DB account that reads all tenants. Conversely, DB-per-tenant keeps data separated while all tenants still rely on one API gateway or identity provider, leaving a **common point of failure** for availability.

## 3. Start with a threat model and trust boundaries

Do not pick isolation levels from a deployment diagram alone. Select at least three representative threat scenarios:

1. **A tenant A user attempts to read/modify tenant B resources.** This is an object-, tenant-, and state-level authorization problem; network isolation will not solve it alone.
2. **An attacker achieves code execution inside an API/worker.** Assume they hold the process's privileges, read any secrets accessible to that process, and make calls using its credentials. Process/DB/IAM/storage boundaries must bound the blast radius.
3. **An administrative privilege or deployment system is abused.** A pipeline or administrator could alter policies, swap artifacts, mint credentials, or merge data copies; inspect the control plane and approval workflows.

Add **noisy-neighbor** cases, dependency outages, misdirected tenant backups/restores, and post-deployment drift.

```mermaid
flowchart LR
    UA["Tenant A user"] --> A["API / Worker A"]
    UB["Tenant B user"] --> B["API / Worker B"]
    A --> DA[("Data A")]
    B --> DB[("Data B")]
    A -. "Lateral attempts: credential / network / permission" .-> DB
    B -. "Lateral attempts: credential / network / permission" .-> DA
    CP["Control plane / CI-CD / IAM"] --> A
    CP --> B
    CP --> DA
    CP --> DB
```

Dashed arrows represent **paths that must be proven restricted**, not claims that they always exist. Arrows from the control plane remind us that isolated zones can be broken from the **top down** even when two workloads never communicate directly.

### 3.1. Threat-based privilege matrix

| Assumed subject/capability | Inside-zone assets | Outside-zone assets | Expected permission level |
|---|---|---|---|
| Valid user A | Authorized A resources | B's data | Only permitted actions on A; denied on B |
| Compromised API process A | Dataset and resources needed by process | B's DB, keys, storage, and admin APIs | Zero admin rights or cross-zone credentials; any broad remaining rights logged as risk |
| Worker A processing a job | A's objects/result queue | B's jobs and results | Acts only on verified job and within worker privilege scope |
| Tenant A sending traffic spike | A's quota/limits | B's CPU, queues, and availability | Cannot consume past boundaries protecting B per design |
| Regular operator | Systems within operational scope | Other zones' policies and secrets | Task-, time-, and approval-scoped privileges |
| Global administrator | Broad-impact administrative power | Many or all zones | High-risk privilege; requires controls, audit, and practical limits if feasible |

The essential question is **"If compromised right here, which capabilities does the adversary gain immediately?"** Never discount real permissions just because a procedure tells operators "not to use them" or because a service is "only internal."

## 4. Isolation tiers and accompanying costs

A SaaS product can choose across several data and compute separation tiers. The models below are **architectural patterns**, not an absolute security ranking:

| Option | Potential benefits | Added complexity / cost | Risk paths to verify |
|---|---|---|---|
| **Shared DB, shared schema, `tenant_id`** | Simple operations, efficient resource use, fewer per-tenant migrations | Easy to miss tenant filter; authorization must cover every query | Unfiltered queries, SQL injection, DB account able to read all rows |
| **Shared DB, RLS/row permissions** | Pushes invariants into DB; reduces missed-handler-filter bugs | Policy management, connection context, roles, views/functions, pool testing | Owner/`BYPASSRLS` roles, unset or forged session context |
| **Separate schema per tenant** | Cleanly separates object namespaces, some migrations, and backups | Many schemas, version drift, `search_path` privileges, complex tooling | Single DB account may still access all schemas; compute stays shared |
| **Separate database per tenant** | Easier per-tenant credentials/backups/restores; reduces data-bug impact inside one DB | Many DBs/connections, credentials, migrations, quotas, monitoring, recovery | Shared admin/accounts, service holding all credentials, shared DB server |
| **Cell/shard per tenant cohort** | Bounds compute/data outages to one cohort; scales cleanly by cell | Tenant routing, load balancing, multi-cell observability, tenant moves | Shared router/identity/control plane, wrong-cell replication, version drift |
| **Dedicated workload/VM/account per tenant or customer** | Can strengthen process, privilege, network, and control-plane isolation if properly configured | Resource cost, multiplied deploys/patching/backups, harder drift detection | Global admins, shared pipelines, shared secrets, hypervisor or underlying infra |

**Never equate data separation with compute separation.** Dedicated databases can still be served by one shared API process holding credentials to every database. A dedicated tenant VM can still use a broad object bucket or KMS role. In both cases, calling it an "isolated tenant" misrepresents the true blast radius if the shared process is compromised.

### 4.1. Containers, VMs, and Kubernetes namespaces

- **Containers** provide isolation via namespaces, cgroups, and OS mechanisms, yet containers on the same host normally **share a kernel**; actual isolation depends on privilege flags, runtime, filesystem mounts, and supplementary policies.
- **VMs** enforce a hypervisor boundary and separate guest OS, reducing certain shared-kernel paths compared to co-located containers, yet are not immune to hypervisor bugs, misconfigurations, or control-plane compromises.
- **Kubernetes namespaces** organize resources, RBAC, quotas, and network policies by deployment scope; **a single namespace alone is not a strong security boundary** between mutually untrusted tenants. Inspect pod security, nodes, service accounts, secrets, cluster privileges, and network access.
- **Dedicated hosts/accounts** fit high isolation mandates, yet must account for centralized admin privileges, image lifecycles, and uniform patching.

When picking a mechanism, state precisely what that layer protects in your environment; never jump from "we use containers" to "we are safe against all cross-tenant behavior."

## 5. Blast radius: what damage does isolation actually reduce?

**Blast radius** is the set of assets, users, data, or services affected by an incident. An isolation design is valuable if it **shrinks impact under the threat scenarios you care about**, not merely if it rearranges diagrams.

Consider the same code-execution bug in a worker:

| Existing boundary | What can an attacker do with worker privileges? | What still must be verified |
|---|---|---|
| Shared worker, DB superuser | Can impact multi-tenant data and DB structure | API isolation does nothing if the worker bypasses the API |
| Shared worker, low-privilege DB role reading all tenants | Harder to alter schema, yet can still read many tenants | Is `SELECT` overly broad at row level? |
| Cell-scoped worker, role reads only cell's data | Data scope may drop to one cell | Do secrets/storage/network allow reading other cells or altering IAM? |
| Per-tenant worker, dedicated identity and secrets | Can narrow impact down to one tenant | Are global control plane, storage/KMS rights, and copies still shared? |

The goal is restricting **real reachability** when a zone is compromised. If one KMS key or backup account can decrypt every tenant's data, system-wide concentration risk remains along that path regardless of runtime splits.

### 5.1. Hunting for common-mode failures

Even when two cells share no DB, they may still share:

- Identity provider or token-issuance mechanism.
- CI/CD pipelines, image registries, secret stores, and signing keys.
- DNS, gateways, global routers, or the cloud control plane.
- Logging, queues, backups, administration, and operational tooling.
- A shared authorization library or identically pushed policy config.

These **common-mode failures** can impact multiple zones at once. You do not have to duplicate every dependency—replication can be prohibitively costly—yet **remaining shared dependencies must be explicitly listed in architectural decisions**, with matching controls and recovery plans.

```mermaid
flowchart TD
    CP["Shared control plane / IAM / deploy"]
    ROUTER["Verified tenant router"]
    ROUTER --> CA["Cell A: workload + DB + queue"]
    ROUTER --> CB["Cell B: workload + DB + queue"]
    ROUTER --> CC["Cell C: workload + DB + queue"]
    CP --> CA
    CP --> CB
    CP --> CC
    CA -. "No direct privilege" .-> CB
    CB -. "No direct privilege" .-> CC
    SH["Shared identity / monitoring / backup"] -. "Shared dependency needing review" .-> CA
    SH -. "Shared dependency needing review" .-> CB
    SH -. "Shared dependency needing review" .-> CC
```

Cells contain certain runtime faults and privileges, while the diagram highlights where broad-impact risk resides: router, IAM, deploy, and auxiliary systems.

## 6. The cost of isolation: more than infrastructure spend

Splitting a system increases the **number of managed objects** and **cross-zone protocols**. If operational discipline fails to keep pace, a theoretically "strongly isolated" system can become less secure in practice.

| Complexity dimension | As compartments multiply | Resulting security / ops risk |
|---|---|---|
| **Identities & secrets** | More accounts, tokens, roles, keys, and rotation workflows | Unrevoked stale credentials, mis-scoped rights, services holding multi-zone credentials |
| **Policies** | Many independent IAM/RLS/network policies | Drift, conflicts, misapplied templates, missing policies on new zones |
| **Deploys & upgrades** | Multiple versions, deploy paths, rollback flows | Unpatched cells, out-of-sync migrations, unreviewed artifact differences |
| **Monitoring & forensics** | Fragmented logs/metrics/traces | Harder to spot widespread incidents, missing correlation, broad audit access |
| **Availability** | More connections, endpoints, and dependency links | Routing bugs, circuit-breaker cascades, retry storms, inconsistent state |
| **Data & operations** | Multiple databases, indexes, backups, migrations | Test overhead, wrong-tenant delete/restore, schema version drift |
| **Organization** | More owners and exception workflows | Unclear accountability, emergency bypasses to fix outages |
| **Performance** | Cross-network/service hops and repeated token issuance | Latency, serialization cost, higher timeout errors |

**Complexity is not just module count or lines of code.** A monolithic service with hundreds of murky permission roles can be harder to verify than a small system of a few clearly bounded services. Yet splitting a purely internal feature into multiple microservices **solely to "be safer"** can introduce extra interfaces and secrets without changing the primary threat.

### 6.1. Qualitative thinking formula

Use a conceptual evaluation model, not a literal probability equation:

```text
Isolation value
  = Consequence scope reduced under the threat model
  - Added risk from configuration, operations, dependencies, and exceptions
  - Unacceptable performance, resource, and recovery costs
```

When comparing options, support each item with **evidence or testable assumptions**. Never sum arbitrary gut scores to declare "Option B is 37% safer" without quantitative grounding.

## 7. End-to-end scenario: multi-tenant SaaS architecture

Suppose a financial-records platform serves two customer tiers:

- **Standard tier:** moderate traffic, standard product data-protection needs.
- **Sensitive tier:** high processing volumes, higher-risk data, or explicitly contracted isolation requirements.

The initial model shares API, queue, workers, DB, and object storage. Security discovers workers hold read rights across all tenants; one worker flaw could affect many customers.

### 7.1. Three options to compare

**Option A — Well-controlled shared stack**

Shared application and database enforcing resource-level authorization, DB tenant policies where suitable, low-privilege workload credentials, quotas, and access checks. Benefit is lower operational overhead. Residual risk is multiple tenants still sharing processes or accounts able to reach wide datasets if any layer slips.

**Option B — Cell-based isolation**

Partition tenants into cells, each with its own scoped worker pool, queue, data store, and credentials. A verified API/tenant router maps tenants to cells; cell privileges never extend to other cells. This shrinks blast radius from system-wide to a tenant cohort, requiring routing, multi-cell deployment, and shared-dependency governance.

**Option C — Dedicated environments for special tenants**

Sensitive tenants receive dedicated workloads, databases, accounts/privileges, and controls per mandate. Certain boundaries can be much stronger, yet operational work climbs steeply: patching, backups, access control, monitoring, incident response, and product rollouts per environment.

| Criterion | A: Shared stack | B: Cell-based | C: Dedicated |
|---|---|---|---|
| **Compromised compute scope** | Can affect many tenants in shared workload | Usually bounded to cell if credentials/network hold | Can approach one tenant if boundaries are genuinely independent |
| **Data separation** | Relies on app logic/DB policies and access rights | DB/roles/namespaces per cell | DB/privileges per tenant as mandated |
| **Noisy neighbor** | Needs quotas to stop broad impact | Load isolated by cell, still needs internal quotas | Cuts direct compute sharing; platform dependencies remain |
| **Migrations & upgrades** | Typically single rollout path | Needs multi-cell version control | Many environments, potentially custom upgrade schedules |
| **Secret/policy count** | Fewer, yet risks shared privileges | Scales with cell count | Scales with tenant count |
| **Infrastructure cost** | Higher resource efficiency | Partitioning and redundancy cost | Potentially higher due to dedicated allocation and idle headroom |
| **Shared control-plane risk** | High if privileges are centralized | Persists if IAM/router/deploy are shared | Shrinks only if control plane and admin rights are also separated |
| **Operational complexity** | Lower, yet demands strict logic verification | Medium to high depending on cell count | High at large tenant counts without strong automation |

"High/low" ratings above are **relative** and depend on concrete architecture. Do not use this table to certify security; test with real credentials and access paths.

### 7.2. Practical choices can be hybrid

You need not choose one option for every tenant. An architecture can run a controlled shared stack for standard tiers, cells for similar risk/traffic cohorts, and dedicated environments where justified.

The prerequisite is that tiering, migration, and routing policies are **explicit, verifiable, and bypass-free**. For example, if a tenant upgrades to dedicated yet old copies remain readable inside a shared analytics bucket, migration has failed its data-protection goal.

## 8. Data boundaries: RLS, separate schemas, and separate databases

Data separation often carries inflated expectations. Verify **privilege mechanics and the source of tenant context**, not merely database names.

### 8.1. Shared database with Row-Level Security

Illustrative **PostgreSQL** example, assuming `tenant_id` is text and context is verified by the application before use:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_boundary
ON documents
FOR ALL
TO app_runtime
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

This is only a **policy concept sample**, not a complete production setup:

- `app_runtime` must be a non-bypass role, never table owner or superuser for handling requests; fully verify effective roles and grants.
- In this example, `app.tenant_id` is set by **the DB connection itself**. If a compromised process can issue SQL switching it to another tenant, this policy does not stop that attack. It mainly guards against routine query bugs under an appropriate trust model.
- With connection pools, per-request context must be set, used, and cleared strictly per session/transaction scope to avoid **tenant context leakage** to subsequent requests. Using `SET LOCAL` inside a transaction must match the pool mode and execution model.
- Inspect privileges on views, functions, sequences, exports, replicas, and `BYPASSRLS` roles. RLS protects configured tables, not automatically every copy of the data.
- `USING`/`WITH CHECK` policies must align with operations and business rules; multiple roles or policies can combine into wider access than intended.

RLS is a helpful defense **when the threat model and effective privileges match**, not automatic proof that tenants are physically isolated.

### 8.2. Dedicated databases can still be insufficient

Suppose `tenant-A-db` and `tenant-B-db` are two independent DBs. If one shared API process holds:

```text
DB_A_PASSWORD
DB_B_PASSWORD
DB_C_PASSWORD
... all tenants ...
```

then code execution in the API can extract all credentials and reach every DB. **Separate DBs improve operational split**, yet do not isolate data from a **compromised shared process**.

To shrink real scope:

- Partition workloads or credential-access mechanisms by cell/tenant so no single unnecessary process reads all secrets.
- Restrict network reachability and DB privileges per zone.
- Separate admin and backup accounts; avoid one runtime account owning every DB.
- Verify restore, analytics, replication, and migration paths do not re-aggregate data under unchecked privileges.
- Protect the tenant router against spoofing and mis-mapping; DB selection must derive from verified tenant identity, never self-declared headers.

### 8.3. What do per-tenant keys achieve?

Per-tenant keys limit blast radius if one key leaks, and support lifecycle control and selective revocation. However, if one service holds rights to **call KMS decrypt across every key**, compromising that service still exposes multiple tenants. Inspect **key-usage rights, key-policy edit rights, credential issuance, and where plaintext is handled**.

Encryption strengthens data protection; it does not fix broken authorization, tenant routing, or overly broad credentials.

## 9. Compute, network, secret boundaries, and bypass paths

A cell can have its own DB while its workloads still talk to every other cell. A worker parsing untrusted files may need stronger sandboxing than an API handling authenticated data. Choose isolation by **granted capabilities and input trustworthiness**.

| Boundary | Required decision | Bypass paths to inspect |
|---|---|---|
| **Process/container** | Run non-root where possible, drop unnecessary capabilities, limit filesystem and secrets | `privileged`, host mounts, container runtime sockets, host credentials |
| **Network** | Allow egress/ingress only to needed dependencies; separate cells by source/destination | Default allow, shared DNS/egress proxies, admin ports, internal APIs |
| **Workload identity** | One task/cell-scoped role with appropriate scope and lifetime | Shared accounts, broad forwarded tokens, rights to create new roles |
| **Secret store** | Process reads only its own task's secrets | Cluster-wide secret mounts, admin creds in images, tokens in logs |
| **DB/storage** | Matching role/table/object policies; private stores by default | Shared DB owner, broad bucket policies, unbounded download URLs |
| **Admin/control plane** | Restrict who alters IAM, routes, policies, keys, and isolation configs | Unaudited global admins, CI/CD deploying to wrong zones, unbounded break-glass |
| **Observability & backups** | Minimal fields, tiered access controls, retention | Logs capturing multi-tenant sensitive data; backups downloadable by regular accounts |

**Never mistake network isolation for business authorization.** A network policy can block cell A from reaching DB B, yet cannot prevent user A from reading B's data if the same API or DB account holds a legitimate connection. Conversely, object-level PEPs enforce access logic yet cannot stop a compromised process from calling other internal services.

### 9.1. Isolation must cover authority to change isolation

If worker A cannot read DB B yet holds permissions to edit firewalls/IAM or mint B credentials for itself, the boundary will not hold. Review:

```text
1. Who performs normal operations?
2. Who can grant them additional privileges?
3. Who can change routing, network policies, or storage ACLs?
4. Who can read another zone's secrets, keys, or backups?
5. Who can disable auditing or alter policy-checking pipelines?
```

That is why **separation of duties**, time-bound admin rights, and independent auditing keep isolation durable in operations.

## 10. Availability compartments: bulkheads, quotas, and cascading failures

Isolation does not only protect data. One tenant can enqueue millions of jobs, saturate CPUs/connections, or trigger retry storms that take down other tenants.

### 10.1. Shared queues and bulkheads

If all tenants share one unbounded queue and worker pool, one tenant can occupy every slot. Design:

- Quotas and rate limits by tenant or service tier.
- Separate worker pools/queues for differing risk tiers or SLA requirements.
- Bounded timeouts and retries with proper backoff, never infinite retries.
- Circuit breakers or bulkheads so dependency outages in one zone do not exhaust shared capacity.
- Prioritization and job caps by task type, size, or data source.

Splitting every queue and worker per tenant is an option, **not a default**. Many systems achieve sufficient load isolation via quotas and fair scheduling over shared resources, avoiding heavy operational overhead.

### 10.2. Over-splitting can introduce coordination failures

When a single task must cross many compartments, you risk:

- Network latency, timeouts, and partial disconnects.
- Inconsistent data state across zones.
- Retries causing duplicate side effects and idempotency conflicts.
- Difficulty locating fault origins and coordinating rollbacks.
- Overly permissive fallbacks added to "keep things running."

Pick **only necessary boundaries** and define explicit contracts at each: permitted data, caller identity, authorization criteria, timeouts, retries, integrity, and indeterminate-state handling.

## 11. Operational complexity can erase security gains

A design with hundreds of isolated environments is not automatically secure if the team cannot patch uniformly, revoke secrets rapidly, or detect config drift.

### 11.1. Example of drift over time

Initially 20 cells deploy from one secure template. Months later:

1. Cell 3 needs an exception and receives a broad data-read role.
2. Cell 9 drops its network policy during an outage and never restores it.
3. Cell 14 lags on runtime upgrades due to independent migrations.
4. A pipeline acquires a global credential to "deploy fast" across all cells.
5. A shared dashboard logs personal data from restricted cells.

Each cell still looks independent, yet **uniform verifiability has eroded**. Operational divergence creates bypass paths, some with larger blast radius than the old architecture.

### 11.2. Controls that must accompany isolation

| Activity | Minimum required evidence |
|---|---|
| **Provisioning** | Every new cell/tenant built from policy-checked templates with clear owners |
| **Access grants** | Scoped credentials/roles, expirations, inventory of effective privileges |
| **Deployment** | Artifact digests, versions, change checks, per-zone rollout status |
| **Patching** | Version inventory, unpatched zones, risk-prioritized remediation plan |
| **Observability** | Telemetry adequate for reconciliation without over-collecting secrets/tenant data |
| **Recovery** | Rehearsed single-zone restore/rollback without leaking or overwriting other zones |
| **Revocation** | Mechanism to disable credentials, quarantine compromised cells, and inspect live sessions |
| **Drift detection** | Comparing live configuration against desired policy; alerting on sensitive changes |

No option deserves to be called "low risk" without clear operational ownership and evidence that controls remain intact across deployments.

## 12. Risk-driven decisions: do not maximize isolation at any cost

Follow a structured assessment flow:

1. **Identify assets and impact tiers:** which data is sensitive? How many tenants down constitutes a severe outage?
2. **Identify actors and assumed footholds:** cross-tenant users, RCE in workers, leaked DB credentials, administrators, failing dependencies.
3. **Catalog effective privileges and access paths:** DB, storage, KMS, network, queues, control plane, backups, logs, and data copies.
4. **Select the smallest boundary solving the threat:** object authorization, RLS, per-cell roles, sandboxes, or dedicated infrastructure.
5. **Account for new-boundary costs:** secrets, policies, deployments, backups, observability, latency, upgrades, recovery, and ownership.
6. **Locate shared dependencies:** routers, IdP, global admins, pipelines, and anything able to break multiple compartments.
7. **Define verification and acceptance criteria:** invariant tests, blast-radius bounds, revocation, and availability targets.
8. **Decide and plan incremental rollout:** include safe rollback without creating transition bypasses.

### 12.1. Qualitative assessment rubric

| Question | High risk when... | Desired evidence |
|---|---|---|
| If worker A is compromised, can B's data be read? | Shared DB credentials/paths or shared keys | Read attempt on B using A's identity fails |
| If tenant A overloads, does B keep running? | Missing quotas/bulkheads or overly wide shared cell | Bounded load test tracking B's latency/SLO |
| If one cell is misconfigured, does it spread system-wide? | Global role/pipeline edits all cells | Policy review, control-plane privilege test |
| If an urgent patch is needed, how fast are all zones covered? | No version inventory or controlled rollout | Patch-coverage report, single-cell rollback test |
| If a DB breaks, does restore affect other tenants? | Mixed-resource backups/restores | Per-zone restore drill with synthetic data |
| If policy/IdP fails, what happens? | Falls back to allow-all or shared admin account | Timeout/error test on sensitive operations |

**Avoid mechanical scoring.** One severe risk may compel stronger isolation despite high cost; equally, a simpler control may fully address the real threat and operate far more reliably.

## 13. Measuring trade-offs without false precision

During reviews, track indicators such as:

| Group | Observable indicator | Interpretation limit |
|---|---|---|
| **Blast radius** | Tenants/datasets/resources reachable by a simulated compromised credential or process | Test scenarios do not cover every attack class |
| **Effective privileges** | Zones, schemas, buckets, keys, and actions accessible to a role | One admin privilege can outweigh many narrow read rights |
| **Configuration** | Policy exceptions, non-compliant cells, stale credentials, drift | Fewer policies does not imply stronger protection |
| **Operations** | Time to patch all zones, credential revocation latency, single-cell recovery time | Depends on automation maturity and service targets |
| **Availability** | B's SLO impact when A spikes or fails | Splitting zones does not remove shared-infra dependencies |
| **Performance** | p95/p99 latency, job duration, cross-zone call count | Must measure under representative real loads |
| **Cost** | Infrastructure, storage, backups, logs, ops engineering, support | Never compare server bills alone |

### Illustrative partitioning-granularity example

Suppose **120 tenants** run under workers authorized only for their assigned zone:

- Single shared zone: **up to 120 tenants** fall within a compromised worker's scope.
- **12 cells of 10 tenants each**, with genuinely independent roles and data paths: direct data reach of one cell worker's credential drops to **10 tenants**.
- Per-tenant zone: dedicated worker credentials can drop scope to **1 tenant**, provided other paths stay narrow.

**All figures are hypothetical**, not a product security score. Critically, if a global credential, unrestricted shared backup, or compromised control plane exists, impact scope snaps right back to **120 tenants**. Technical reachability must be proven via effective permissions—never divide tenant count by cell count and call it proof.

Costs likewise rarely scale linearly with cells. Automation, bin-packing, spare headroom, backup schemes, and cloud pricing alter curves. Measure at target scale and SLOs when writing an ADR.

## 14. Layering isolation progressively, not by slogans

A sound strategy applies **least privilege first**, then adds partitioning when the threat model and evidence demand it:

### Tier 1 — Business and data controls

Authenticate callers; enforce subject–action–resource–tenant authorization; narrow DB roles; private storage; strict input schemas; bounded logs and data minimization. Serves as the **mandatory baseline** for every model, including dedicated environments.

### Tier 2 — Task-scoped workload and secret separation

Give APIs, file workers, report jobs, and migrations matched service accounts, data rights, and secrets. Run untrusted-data workers inside sandboxes/environments with tight network and filesystem bounds. Shrinks blast radius without needing full per-tenant separation.

### Tier 3 — Cell or data/compute zone separation

When cross-tenant or noisy-neighbor risks remain high, partition into cells with dedicated data, queues, and credentials. Build trusted routing, tenant-migration workflows, cross-cell access tests, and shared-service governance.

### Tier 4 — Dedicated environments for special mandates

Select when explicit security, reliability, contractual, or operational grounds exist alongside capacity to sustain them. Include separating accounts/IAM/control planes, keys, networks, backups, and ops teams; a separate VM with shared admin rights may still miss the goal.

**You do not have to climb all four tiers sequentially.** One particularly dangerous file-processing workload may need its own sandbox/VM immediately even while business data uses a protected shared DB. One special tenant may merit a dedicated environment under independent requirements while standard features share a stack.

## 15. Designing transitions without opening security gaps

Moving from a shared stack to cells or dedicated environments creates a **dual-path window**. Left uncontrolled, migration itself introduces bypasses.

```mermaid
flowchart TD
    START["Initial shared platform"] --> INV["Inventory data, privileges & dependencies"]
    INV --> NEW["Build new cell with narrow policies/credentials"]
    NEW --> TEST["Test privileges & data paths with real identities"]
    CUT["Controlled routing cutover"]
    TEST --> CUT
    CHECK["Reconcile tenant, data & copies"]
    CUT --> CHECK
    REVOKE["Revoke legacy credentials & paths"]
    CHECK --> REVOKE
    REVOKE --> MON["Monitor drift, backups & recovery"]
    TEST -->|"Fail"| FIX["Fix config, hold traffic"]
    FIX --> TEST
```

### 15.1. Migration invariants

- Never allow **both old and new paths to hold wide privileges outside policy** just to move data faster.
- Routers must never let clients pick cells via self-declared headers without verifying actual tenant binding.
- Tenant read/write consistency holds: prevent overwrites, split-brain, duplicate jobs, and unauthorized stale reads.
- Temporary data, snapshots, backups, and migration logs are classified and protected.
- Old-zone secrets/roles are revoked on schedule once cutover succeeds; never keep them permanently "in case we revert."
- If migration fails, rollback restores a state that **preserves permission controls**; never use superusers or public buckets as fallbacks.

### 15.2. Defining meaningful rollback

"Rollback" is more than flipping DNS back to the old server. Answer:

1. How are writes performed in the new zone handled to avoid loss or duplication?
2. Which credentials remain valid, and which must be revoked or restored safely?
3. Are tenant policies identical across both zones and enforced when cut back?
4. Are newly created sensitive copies in the old/new zone deleted or locked down?
5. Who holds authority to trigger rollback and what evidence is recorded?

A rollback that restores availability while opening cross-tenant access is a **security failure**, even if it lasts only minutes.

## 16. Verifying isolation via failure and bypass scenarios

Do not stop at reviewing deployment manifests or account names. Test using **real identities and effective privileges** inside an authorized test environment.

| Test case | Action | Expected result |
|---|---|---|
| **Cross-tenant read** | User A requests B's record using a valid ID | Denied despite valid authentication |
| **Simulated compromised worker** | Cell A worker credential probes cell B DB/bucket/queue | Blocked by matching roles, secrets, and networks |
| **Spoofed tenant switch** | Client sends `X-Tenant-Id: B` on session belonging to A | Router and API refuse switching to B's privileges |
| **Connection pool context** | Alternate A/B requests on reused connections | No tenant session or data leaks between requests |
| **RLS bypass** | Runtime account tries owner/admin actions or out-of-scope rows | Holds no privilege bypassing defined policy |
| **Secret isolation** | Process A tries reading B's secret/key | Denied at secret/KMS source and mount paths |
| **Network lateral movement** | Workload A probes B's internal admin endpoints | Unreachable or unauthorized at endpoint |
| **Noisy neighbor** | Generate high load in A within test bounds | B meets availability SLO or impact stays clearly bounded |
| **Forged/replayed job** | Inject message with altered tenant, bad signature/source, or replay | Zero out-of-scope data or side effects |
| **Backup/restore** | Attempt restoring A's data in test environment | Neither overwrites, leaks, nor opens B's data |
| **Global admin/drift** | Runtime role tries altering shared network/IAM/bucket policies | Denied; legitimate changes audited/monitored |
| **PDP/IdP failure** | Simulate `UNKNOWN/ERROR` or timeout on sensitive access | Never auto-grants out-of-policy access |
| **Mid-migration failure** | Halt transfer while moving tenant across cells | Zero unauthorized paths opened; reconciliation/rollback works |
| **Direct download path** | Fetch B's object key bypassing API | Object key alone cannot download private data |
| **Single-cell recovery** | Isolate and restart cell A | Requires no system-wide privilege elevation; B unaffected |

### 16.1. Test results must verify final effects

Example:

```text
Test: compromised-worker-cell-A-to-cell-B
Actor: workload identity of worker A
Target: cell B's DB, object storage, queue, and secrets
Attempt: invoke APIs/queries within authorized test bounds
Expected: cannot read/write B data, fetch B secrets,
          alter grant policies, or enqueue B jobs
Evidence: effective privileges, responses, DB/storage/queue state, audit
PASS: zero out-of-scope side effects at targets, not just HTTP 403
```

If an API returns `403` after already enqueuing a job or writing an object, the test fails. Verify **DB, queue, storage, IAM, and audit states** for real side effects. Isolation testing must also cover valid functionality; a setup "secure" only because it blocks everything and cannot recover carries unacceptable availability costs.

## 17. ADR: choosing just-enough isolation for a financial SaaS

**Context:** Shared workers process records across many tenants. A code-execution flaw could expose a DB credential reading all tenants. Sensitive clients mandate stronger cross-tenant containment. The team wants smaller blast radius without automation capable of sustaining hundreds of independent environments.

| ADR Item | Details |
|---|---|
| **Assets** | Tenant financial records, processing outputs, secrets, DB, control privileges |
| **Primary threats** | Compromised worker or credential; wrong-tenant access; spikes or faults propagating across zones |
| **Invariants** | One cell's worker cannot read/write another cell's data or alter policies with its existing rights |
| **Option A** | Keep shared workers/DB; tighten API checks only |
| **Option B** | Partition into tenant-cohort cells with per-cell workers/DB/queues/secrets and bounded IAM/network |
| **Option C** | Immediate dedicated workload/DB/account per tenant |
| **Illustrative decision** | Choose B now; add controlled dedicated environments for special tenants when justified and operationally supported |
| **Rationale** | Cuts compromised-worker data reach compared to A while avoiding per-tenant infra/secret multiplication of C |
| **Trade-offs** | Needs authoritative router, multi-cell deploy/migrations, drift monitoring, cross-cell fault handling |
| **Residual risk areas** | Control plane, CI/CD, IdP, backups, and router remain shared dependencies; global admins need tight controls |
| **Verification** | Tests that A cannot read B, worker roles cannot manage IAM, separate storage paths, noisy neighbor, per-cell restore, policy timeouts, migration rollback |
| **Tracking metrics** | Zones reachable per credential, drift, patch/revocation times, p95/p99 latency, cell recovery time |
| **Review triggers** | Higher isolation mandates, cross-cell incidents, ops cost exceeding bounds, or scale/automation changes |
| **Owners** | System architecture, data owners, security/IAM, platform and operations |

This is an **illustrative ADR**, not a recommendation for cells in every organization. If a shared stack with proper authorization and thorough verification meets the threat model, adding compartments may inflate cost and operational error disproportionately. Conversely, when shared-process compromise risk or independence mandates run high, dedicated environments may be warranted despite complexity.

## 18. Scenario exercise: picking isolation before go-live

A record-management SaaS has **80 tenants**. Current architecture:

```text
Browser -> Shared Gateway -> Shared API -> Shared Queue
                                         -> Shared Worker
                                         -> Shared DB + tables with tenant_id
                                         -> Shared Object Bucket
Deployment pipeline -> manages entire environment
Backup job          -> backs up all data
```

The worker account can read all records and edit bucket policies. The API checks tenant membership yet several queries skip per-document authorization. Backups hold an admin credential accessible to many operators. The team proposes jumping immediately to **80 VMs, 80 databases, 80 queues, and 80 keys**—one full stack per tenant.

### Tasks

1. State **four distinct threats**: user privilege abuse, compromised worker, noisy neighbor, and leaked admin/pipeline access.
2. For each threat, what does a separate DB or VM solve, and which **shared risk paths remain**?
3. Propose at least two options with differing scope: tightened shared stack, cell partitioning, or dedicated tiers for justified tenants.
4. Build a comparison matrix covering confidentiality, integrity, availability, blast radius, secret/policy counts, patching time, backup/restore, cost, and complexity.
5. Design restrictions for workers, keys, object storage, and backups; explain why 80 separate DBs still fail if one API process holds all 80 credentials.
6. Define migration, rollback, and invariants while data temporarily resides in two places.
7. Write at least **six negative tests** using real identities in a test environment plus verification evidence from DB, storage, IAM, or logs.
8. Draft a short ADR stating your chosen option, trade-offs, residual risks, and re-evaluation thresholds.

### Solution guidance

- **Baseline fixes needed regardless of option:** enforce per-document and tenant authorization, drop worker rights, stop runtime from editing bucket policies, lock down secrets/backups, bound data and download paths, build cross-tenant tests.
- **Shared stack tier:** can suffice for some needs if object authorization, DB policies, and workload identities are strictly enforced, though RCE in a shared process remains a wide blast-radius point.
- **Cell tier:** reduces worker and resource privileges to tenant cohorts, scaling isolation cleanly; requires multi-cell routing, CI/CD, backups, and monitoring.
- **Per-tenant tier:** cuts certain fault/data blast radii yet multiplies accounts, policies, backups, pipelines, and drift risks; global admins or multi-credential processes remain bypass paths.
- **Selection criteria:** prove risk reduction with real tests, estimate ops cost against team capacity, measure latency/availability effects, and design recovery without dropping controls.

**Open question:** if one process parses untrusted attachments from all tenants, would you isolate first at the process/worker tier, the database tier, or both? Explain via **post-compromise attacker capability**: separate DBs with full credentials inside the same process still fail to block cross-reads; worker sandboxing and restricted identities shrink the attack path without requiring immediate full-stack separation.

## 19. Checklist: is isolation worth the complexity?

- [ ] Clearly stated assets, impact tiers, subjects, actions, and compromise assumptions requiring isolation?
- [ ] Distinguished isolation across data, compute, identity, network, keys, control plane, and availability?
- [ ] Verified trust boundaries and effective privileges rather than trusting VM/container/namespace/DB names?
- [ ] Explicit cross-tenant or cross-cell invariants with verification evidence?
- [ ] Evaluated state if a process/worker gains arbitrary code execution with all attached privileges?
- [ ] Application/API still enforces subject–action–object authorization even with dedicated databases?
- [ ] DB roles, RLS, session context, and connection pools tested under the right threat model?
- [ ] Can another workload read or use a cell/tenant's credentials and secrets?
- [ ] Storage, KMS, queues, networks, and IAM properly scoped; runtime cannot edit admin policies?
- [ ] Evaluated shared points like routers, IdP, CI/CD, registries, global admins, backups, and audits?
- [ ] Chosen design shrinks blast radius via real controls, not just fewer tenants drawn per box?
- [ ] Assessed noisy neighbors, quotas, bulkheads, timeouts, retries, and cascading dependencies?
- [ ] Compared secret/policy counts, environments, migrations, rollbacks, backups, and patching lifecycles?
- [ ] Have deployment tooling, drift detection, inventory, monitoring, and revocation across all zones?
- [ ] On policy, service, network, migration, or restore errors, does the system stay fail-secure rather than opening access?
- [ ] During old-to-new zone migrations, managed dual access paths, copies, and stale credentials?
- [ ] Tested cross-zone access, bad tokens, simulated compromised workers, control plane, backups, and direct download paths?
- [ ] Measured impact on latency, SLOs, costs, and recovery speed instead of guessing?
- [ ] ADR records chosen option, rationale, assumptions, owners, evidence, and re-evaluation triggers?

**Key takeaway:** *Compartmentalization* delivers value when isolation boundaries **genuinely bound privileges and actual incident consequences**. Spinning up more containers, databases, or accounts creates no security on its own if credentials, control planes, backups, or policies stay shared and overly broad. Prioritize defining threats, selecting just-enough isolation, maintaining least privilege and boundary authorization, staying fail-secure on errors, and balancing blast-radius reduction against configuration, observability, upgrade, and recovery costs. A good architecture is one that can be **proven, operated consistently, and safely corrected** before and after deployment.
