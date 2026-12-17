# Finding Single Points of Failure in Design Reviews

## 1. Lesson Objectives and Opening Scenario

A system can have multiple servers, multiple availability zones, and multiple security layers yet still go down because of **a single component**. For example: two API clusters run in two regions with three replicas each, yet all of them call a single key-management service located in the first region to decrypt session tokens. When that key service loses connectivity, neither cluster can authenticate requests. The architecture appears "multi-region" on paper, yet still has a **single point of failure (SPOF)** on a critical processing path.

This lesson belongs to the **Design review** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module's goal is to apply **least privilege, secure defaults, defense in depth, and failing securely**, practicing trust boundary identification, attack-surface reduction, and pre-implementation architectural evaluation. In that context, **finding SPOFs** is not only about preserving uptime: a failure in one dependency can cause a system to **bypass authentication, lose audits, read another tenant's data, or lose data integrity** while trying to stay online.

After this lesson, learners can:

- Define SPOFs in terms of **business objectives, security properties, recovery time, and blast radius**, rather than merely counting servers.
- Build dependency graphs from user journeys down to infrastructure, identifying **failure domains**, hidden dependencies, and common-cause failures.
- Analyze failure points across the **data plane, control plane, identity, authorization, DNS, KMS, databases, queues, secrets, CI/CD, observability, and external providers**.
- Distinguish **true redundancy** from "two replicas depending on the same weak link"; verify failover capability without broadening privileges.
- Propose appropriate controls: partitioning, independent replicas, bounded caching, graceful degradation, backpressure, data recovery, and failure drills.
- Conduct an evidence-based security design review: diagrams, SPOF tables, hypotheses, fault-injection tests, and acceptance criteria.

> **Core question:** "If component X stops or returns wrong data right now, **which assets lose protection, which business flows stop, is there a safe alternative path, and who has proven it?**"

## 2. What Is an SPOF? Define It by Consequence

A **single point of failure** is a component, resource, dependency, or decision where **a single incident can prevent an important function or property from meeting requirements**, when no sufficiently independent and effective fallback exists within the protection scope.

A component becomes an SPOF only **within a defined scenario**. For example, a reporting machine may be an SPOF for an internal dashboard but not for order placement. Conversely, a shared DNS provider can be an SPOF for reachability across all product clusters, even if the application already has redundant servers.

### 2.1. Three Types of Consequences to Review

| Consequence type | Design question | Example |
| --- | --- | --- |
| **Availability** | Does component failure render the function unusable beyond allowed limits? | Identity provider outage prevents all new logins |
| **Integrity** | Does component failure corrupt state, duplicate writes, or cause diverging decisions? | Two leaders accept writes after a partition, causing double-spend |
| **Confidentiality/authorization** | Does component failure relax data protections or remove proof of valid access? | PDP timeout triggers `except: allow`, returning all tenants' data |

**An SPOF can be a security failure point even when the service stays up.** When the audit pipeline fails, sensitive operations might keep executing without required evidence; if the system falls back to default admin privileges when the secret manager fails, availability appears higher while security invariants are lost.

### 2.2. An SPOF Is Not Just "One Machine"

| Subject | Why it can be an SPOF |
| --- | --- |
| Single process/instance | Killing the process kills the function |
| Single IP/VIP or load balancer | Multiple backends with no alternate ingress path |
| Single zone/region/cluster | Replicas share network, power, control plane, or quota |
| Single database primary or quorum | Lacks required read/write capability when node/quorum is lost |
| Single CA, signing key, HSM/KMS, secret store | Cannot verify, sign, decrypt, or issue credentials |
| Single PDP/IdP or policy config | Cannot verify permissions, or widespread wrong policy |
| Single DNS registrar, DNS provider, CDN | Cannot resolve or route domain names |
| Single pipeline or artifact registry | Cannot deploy hotfixes or recover clean workloads |
| Single operator/owner or approval step | Only one person has the capability/privileges to resolve incidents |
| Single tenant metadata service | Losing tenant mappings forces all workflows to halt safely |

Evaluations must rely on **real system behavior and failure semantics**, not merely diagrams showing "at least two replicas."

## 3. Distinguish Failure, Fault, Blast Radius, and Failure Domain

- **Fault:** a condition capable of causing an error, such as misconfiguration, bad deploy, disk failure, quota exhaustion, lost signing token, or malicious input.
- **Failure:** a function no longer meeting a behavioral, security, or timing requirement.
- **Failure mode:** how a component fails: crash, timeout, wrong result, unbounded slowness, split-brain, false deny, false allow, stale data, or overload.
- **Failure domain:** the scope sharing the same fault source, such as a node, AZ, region, network, cloud account, policy bundle, or shared credential group.
- **Blast radius:** which users, tenants, services, data, or permissions can be impacted by the failure.
- **Recovery:** restoring the service to a state satisfying invariants—not just getting endpoints to return HTTP 200.

A failure can start small and propagate across dependencies: a degraded Redis cluster slows session lookups; API threads fill up; queues back up; reconciliation jobs miss deadlines; operations toggles a flag disabling authentication to "recover." That propagation path often matters more than the Redis node itself.

### 3.1. Failure Domains Must Be Truly Independent

Two replicas are not independent if they share:

- The same host or rack.
- A single power/network plane or cloud region.
- The same secret, corrupted policy bundle, or revoked CA.
- Simultaneous updates via the same faulty pipeline, shared config, or same-day deploys without canarying.
- A single KMS, DNS, egress NAT, identity provider, or shared quota.
- The same replication protocol that propagates corrupted or deleted data.

**Adding replicas handles single-hardware failures; it does not automatically handle misconfigurations, operational mistakes, software vulnerabilities, or shared credential compromises.**

## 4. Process for Finding SPOFs: From User Journey to Dependency Graph

Do not start with a server list. Start with **the functions and security invariants to protect**, then trace every requirement needed for that function to complete safely.

### Step 1 — Identify Critical User Journeys

For an e-commerce platform, journeys might include:

1. User logs in and views orders.
2. User creates an order and pays.
3. Shop owner confirms shipment.
4. System detects and blocks anomalous logins.
5. Administrator revokes compromised credentials or isolates an attacked tenant.
6. Operations deploys an emergency patch upon vulnerability discovery.

Each journey carries **different criticality**. For instance, a public news page can serve static cache when the backend fails, whereas a money transfer cannot rely on speculative permissions or balances.

### Step 2 — Write SLOs, RTO/RPO, and Security Invariants

Example:

- `payment.submit` must prevent duplicate writes and never execute without verified authorization.
- `document.read` must never return another tenant's data, even if the PDP or tenant service fails.
- Transaction state must be reconcilable after timeouts; never equate "no response" with "not charged."
- Services may accept bounded downtime per SLO, but never fail-open on sensitive data.
- Recovery Time Objective (RTO) and Recovery Point Objective (RPO) must be defined per flow.

SLOs/RTOs/RPOs are agreed targets; they **do not guarantee safety on their own**. Achieving a low RTO by loosening authorization can be a flawed design.

### Step 3 — Draw the Graph for Request Paths and Dependencies

```mermaid
flowchart LR
  U["User"] --> DNS["DNS / CDN"]
  DNS --> GW["Gateway / WAF"]
  GW --> APIA["API instance A"]
  GW --> APIB["API instance B"]
  APIA --> AUTH["IdP / token validation"]
  APIB --> AUTH
  APIA --> PDP["Policy Decision Point"]
  APIB --> PDP
  APIA --> DB[("Database")]
  APIB --> DB
  APIA --> KMS["KMS / secret access"]
  APIB --> KMS
  DB --> BK["Backup / restore"]
```

Despite two API instances, many elements remain shared dependencies. Diagrams must include things missing from ordinary call graphs: secret rotation, certificate issuance, feature flags, time synchronization, queues, artifact registries, and incident operator permissions.

### Step 4 — Mark Boundaries and Failure Hypotheses

For each node and edge:

1. Is this a **synchronous dependency** or async? Does the caller require its response before finishing the request?
2. What happens if it disappears for 30 seconds, 15 minutes, or one day?
3. What is the impact if it **returns wrong results** or stale data rather than crashing cleanly?
4. Is there an alternate path, and does that path share the same fault source?
5. Which failover mechanism detects failures and reroutes? Who triggers it? How long does it take?
6. During rerouting, are **permissions, tenant isolation, data integrity, and audits** preserved?
7. Which resources share the same failure domain? Is there a risk of cross-tenant/cross-region spread?

### Step 5 — Inventory and Verify

Place each candidate into a table: **dependency → failure scenario → impact → backup mechanism → unverified assumptions → test → owner → decision**. Conclude that an SPOF is eliminated only with evidence of **recoverability and preserved security invariants**, not merely an architecture diagram.

## 5. Analysis Methods: Cut Sets and Condition Chains

Simply put: a system can serve a request only when **every mandatory condition on the execution path** is satisfied. If condition X has no alternative path, X is an SPOF candidate.

### 5.1. Series Chain Model

Suppose a request must pass through `DNS → Gateway → API → Auth → DB`, with each tier mandatory. Assuming **independent failures** over the same measurement interval, total availability can be approximated as the product of each tier's availability:

\[
A_{\mathrm{series}} \approx \prod_{i=1}^{n} A_i
\]

**Illustrative** example: five components in series, each at 99.9% availability, yield end-to-end availability around `0.999^5 ≈ 99.50%`. This figure ignores real-world correlations, timeouts, and retries; it simply highlights how adding mandatory dependencies weakens overall targets.

### 5.2. Parallel Redundancy Model

If two paths are genuinely independent and **either one** suffices for the same objective, the approximation is:

\[
A_{\mathrm{parallel}} \approx 1-(1-A_1)(1-A_2)
\]

If both branches reach 99.9% and fail independently, the formula gives roughly 99.9999%. Yet if they **share DNS, KMS, or a policy bundle**, independence fails; actual gains can be substantially lower.

**Never use these formulas to claim a system "achieves five nines"** without failure-domain data, common-cause analysis, measurements, and real testing. They are tools for prompting questions during review.

### 5.3. Minimal Cut Sets

In fault-tree/graph analysis, a **cut set** is a set of components whose simultaneous failure causes the target function to fail. A **minimal cut set** is the smallest set with that property. If any minimal cut set consists of **a single** component, it is an SPOF candidate for the objective under examination.

Example:

```text
Customer can submit a secure order
  = DNS_OK
  AND Gateway_OK
  AND (API_A_OK OR API_B_OK)
  AND Authz_OK
  AND Database_Quorum_OK

Minimal cut sets (illustrative):
  {DNS}
  {Gateway}
  {API_A, API_B}
  {Authz}
  {Database_Quorum}
```

In real systems, `Database_Quorum` is rarely a single node, but rather a condition across multiple nodes, quorum rules, and networks; decompose deeply until failure domains are understood. For degradable features—such as reading public cache when the DB fails—the logical expression changes accordingly.

## 6. Finding Hidden SPOFs: Control Plane and Data Plane

The **data plane** handles live traffic or data. The **control plane** distributes configs, identities, service discovery, policies, certificates, keys, or orchestration. A failing control plane might not break in-flight requests immediately, yet prevents the system from **scaling, recovering, or renewing permissions** after a window of time.

| Component | Consequence of failure | Review questions |
| --- | --- | --- |
| Ingress DNS/control plane | Clients cannot find endpoints even while backends live | Are there redundant providers/zones, TTLs, and rehearsed region-switch procedures? |
| Identity provider | Cannot issue new tokens; login/refresh fails | Do requests with valid existing tokens still work? What happens at expiry? |
| Policy service/PDP | Cannot make new permission decisions | Does PEP fail securely; is there an approved, valid policy snapshot? |
| KMS/HSM | Cannot decrypt/write data or sign new tokens | Are encrypted read paths, rotation, backup keys, and key caching safe? |
| Secret manager | New pods fail to start; credentials cannot rotate | Do current credentials expire and is recovery clear? |
| Service discovery/config store | Cannot locate services; rollout/autoheal fails | Do active nodes bound config age and detect drift? |
| Scheduler/orchestrator | Running pods continue, but new ones cannot be created | After host failure or autoscale, can traffic recover within RTO? |
| Artifact registry/CI pipeline | Cannot deploy hotfixes or recover clean images | Are digest-pinned artifacts and pipeline-independent recovery procedures ready? |
| Audit sink | Cannot write mandatory evidence | Which tasks must halt or buffer audits durably per policy? |

**Do not only test "shutting down the API service."** A cluster can keep serving requests for 5 minutes when the control plane drops, then collapse once tokens expire, certificates require rotation, pods reschedule, or policies are revoked.

### 6.1. The "Many APIs, One KMS" Scenario

A data-reading service needs KMS to decrypt data encryption keys on every request. Even with APIs in two regions, if all requests depend on a single KMS endpoint, losing that endpoint breaks both regions. Mitigations may include **region-aligned key architectures, product-supported replicated/independent key management, access-controlled TTL caching, and tested regional failover**.

Never copy raw keys across environments using ad-hoc scripts. Key designs must account for **trust boundaries, compliance, rotation/revocation, RTO, permissions, and recoverability**. When safe decryption is impossible, the system must return an appropriate error rather than skipping encryption.

## 7. Common-Cause Failures: Two Replicas Still Sharing One Fault

In design reviews, "we are HA because we have two replicas" is only the starting point for investigation. You must ask **what single event can simultaneously break both replicas**.

### 7.1. Common Fault Sources

| Common-cause type | Example | Mitigation direction |
| --- | --- | --- |
| Shared configuration | A feature flag disables authorization on all instances | Security review, cohort rollouts, blast-radius limits, gated kill switches |
| Simultaneous deployment | Faulty release reaches all regions within minutes | Canaries, staged rollouts, policy gates, tested rollbacks |
| Shared identity/permissions | One admin service account across all clusters | Dedicated workload identities, least privilege, scoped limits, rotation |
| Shared provider or account | Both regions share one cloud account/quota/IdP | Evaluate provider scope, account partitioning, contingency plans |
| Replicated data corruption | Accidental deletion/corruption replicates everywhere | Policy-aligned immutable backups, versioning, independent restore tests |
| Quorum/network partition | Replicas lose connectivity to a majority | Quorum design, fencing, safe write-rejection modes |
| Same vulnerable image | Parser bug or RCE hits all replicas | Hardening, privilege reduction, segmentation, patching, input validation |
| Centralized operations | Only one person holds recovery privileges | Controlled break-glass procedures, duty separation, drills |

### 7.2. Fallbacks Can Become Bypass Paths

For instance, when the Policy Decision Point stops responding, a service sets `allow_all=true` to avoid downtime. The system still returns HTTP 200, yet has turned an **availability incident** into a **security incident**. Fallbacks must preserve or narrow permission scope; never use a layer failure to bypass core invariants.

A signed, unexpired policy snapshot bound to the right environment and permissions may be a viable fallback **if evaluated upfront**. It still needs revocation/expiration controls, must not apply automatically to all privileged actions, and must be tested across policy version changes.

## 8. Identity, Authorization, and Trust Boundaries During Failover

Authentication/authorization components sit on nearly every sensitive path. Distinguish:

- **Authentication:** verifying user or workload identity with appropriate credentials.
- **Authorization:** deciding which action an actor may perform on which resource in the current context.
- **Enforcement:** the point that applies the decision directly where side effects occur.
- **Credential issuance/rotation:** issuing, refreshing, or revoking tokens/certificates/keys.

Even when a service caches public keys to verify JWTs, it may still depend on the IdP for **new logins, token refreshes, key rotations, or revocations**. An IdP failure affects different flows over different timescales. Examine **maximum lifetimes** for tokens/certificates and how policy updates propagate on permission changes.

### 8.1. Do Not Grant New Permissions When Authority Disappears

Core rules:

1. **Fail closed on sensitive actions:** without a trusted decision, grant no new permissions, export no PII, transfer no money, and change no policies.
2. **Separate public and sensitive functions:** operations requiring no permissions can keep running when authorization fails, provided they open no path to protected data.
3. **Constrained caching:** cache decisions by actor–action–resource, tenant, policy version, TTL, and appropriate revocation info; never cache global `allow` by role alone.
4. **Policy snapshots:** if offline operation is needed, accept only snapshots with verified provenance/integrity, unexpired validity, and accurate scope.
5. **Never trust self-declared headers:** client-supplied `X-User-ID`, `X-Role`, `X-Tenant-ID` never become permission proof in fallback mode.
6. **No unbounded break-glass:** every emergency exception requires approval, auditing, time/permission limits, and post-incident review.

### 8.2. SPOFs at the Enforcement Layer

A system with two PDP replicas but only one **PEP at the Gateway** remains bypassable if workers, admin endpoints, or API v1 hit the database directly. That is a **security-control SPOF**: one enforcement layer can fail, be misconfigured, or be bypassed.

**Defense in depth:** enforce authn/rate limits at the Gateway, actor–action–resource checks at domain services, tenant/row constraints at the database where appropriate, replay checks at queue consumers, and egress checks for outbound data. Do not blindly duplicate identical rules everywhere; define each layer's role and invariants.

## 9. Database, Queue, and Data-Integrity SPOFs

### 9.1. Databases: Primaries, Quorums, and Failover

A primary database can be replaced by a replica on failure, yet you must answer:

- Has the replica received all committed data? What proves the **RPO**?
- Who decides the new leader? Is there **fencing** preventing the old leader from continuing to write?
- During a partition, does the system prioritize consistency or availability per operation?
- Do clients reconnect to the right endpoint with bounded retries?
- Are schemas, policies, and secrets consistent across replicas?
- Can failback procedures drop confirmed records?

**Replication does not replace backups.** If a query accidentally deletes data or malware encrypts it, replication faithfully propagates the destruction. Independent recovery copies and restore tests are required.

### 9.2. Message Brokers and Asynchronous Tasks

A single queue can be an SPOF for background processing, yet "adding another broker" does not automatically solve replay, duplicate delivery, and poison messages. Check:

- Queue replica counts, quorum, and durability.
- When a consumer loses an ack and redelivers, is there **idempotency** where side effects happen?
- Are dead-letter queues, TTLs, backpressure, and size limits controlled?
- When a message replays after user permissions were revoked, how is authorization re-evaluated?
- During a partial broker outage, do producers falsely assume messages were processed?

Granting permissions or charging money must never execute twice simply because a broker failed over. Never confuse **technology-scoped exactly-once delivery** with system-wide exactly-once side effects.

### 9.3. Reading Stale Data: "Alive" Yet Unsafe

If traffic fails over to a lagging read replica, a revoked login session or recently updated tenant policy may not have replicated yet. For critical operations, design freshness guarantees, read-your-writes, version checks, or queries against authoritative sources. When reliable data is lacking, **denying privileged operations** is safer than relying on a stale record.

## 10. Availability and Security: Choosing Graceful Degradation per Task

**Graceful degradation** keeps safe parts of functionality running when a dependency fails. It is not a license to strip controls so every endpoint always returns success.

| Feature | Failed dependency | Acceptable degradation | What to strictly avoid |
| --- | --- | --- | --- |
| View public content | Search backend fails | Serve valid public cache | Serving caches containing private tenant data |
| View private reports | PDP or tenant service fails | Fail safely, wait/reconcile; cache decisions per approved policy if valid | `allow all` or trusting tenant from query strings |
| Payments | Payment provider timeout | Keep `UNKNOWN/PENDING`, use operation IDs and reconcile | Retries creating multiple charges; reporting failure prematurely |
| Email notifications | Email provider fails | Queue with TTL and budgeted retries; avoid breaking main transaction if contract allows | Logging secrets or infinite retries |
| Customer data export | Object storage or mandatory audit fails | Pause export/hold job pending per policy | Publishing exports without permission checks or mandatory evidence |
| Login/refresh | IdP fails | Existing valid sessions continue within agreed limits and conditions | Granting anonymous users a previous user's rights |
| Hotfix deployment | Artifact registry fails | Deploy verified artifacts from approved mirror/backup | Pulling `latest` images from unverified sources |

Reviews must explicitly document the **degraded mode** for each action: which data remains usable, which permissions apply, for how long, who toggles it, and how normal state resumes.

### 10.1. Fail Securely Does Not Always Mean "Shut Everything Down"

A service can continue **permission-safe operations** (such as reading public data per contract or completing already-approved work with valid evidence) while blocking unverifiable operations. Designs should separate **non-negotiable invariants** from **degradable capabilities**. Fallback mechanisms are valid only when pre-defined, tested, and audited.

## 11. Human, Operational, and Recovery SPOFs

Reviewing topology alone is insufficient. A multi-replica service can still be unrecoverable if:

- Only one person owns the cloud root account, signs via a single hardware device, or knows how to rotate certificates.
- Failover requires manual approval from one person with no backup on-call rotation.
- Runbooks reside only on a wiki hosted on the failed platform itself.
- Backups exist, yet backup decryption keys live solely inside the failing KMS with no controlled recovery path.
- Only one CI/CD account holds image-signing rights; locking it out blocks all patches.
- DNS cutover, database recovery, or token invalidation procedures have never been rehearsed.

**Risk reduction:** assign roles and on-call backups, keep offline or independently stored runbooks, protect break-glass access, follow formal key backup/recovery processes, run drills, and manage changes.

### 11.1. Do Not Turn Rescue Plans into Vulnerabilities

Break-glass procedures bypass operational bottlenecks in approved emergencies, yet can create **a massive privileged path**. Therefore, enforce:

- Concrete scopes of permitted actions and resources.
- Strong identity and authentication, appropriate approvals, or multi-party controls scaled to risk.
- Time limits, emergency-usage alerts, independent audits, and post-incident reviews.
- Protecting emergency credentials and testing incident access without leaking credentials through tickets/chats/logs.

A recovery plan passes only when it **restores functionality without losing security controls**.

## 12. Quantitative Assessment and Prioritizing SPOF Fixes

Not every SPOF candidate warrants immediate multi-region investment. Prioritization relies on **impact, likelihood, propagation scope, detectability, recovery time, and reliability of backup options**.

### 12.1. Sample Evaluation Table

| Candidate | Impact on failure | Existing recoverability | Residual risk | Priority action |
| --- | --- | --- | --- | --- |
| Single PDP for entire app | Blocks sensitive tasks or fail-open risk if code buggy | Policy cache exists, expiry unverified | High | Test PDP failure, remove default `allow`, add redundancy and cache controls |
| Single DB write region | Stops new orders or data loss on bad failover | Same-region async replica | High | Review RPO, fencing, backups, and failover drills |
| Single production deploy pipeline | Cannot ship hotfixes during incidents | Unrehearsed artifact registry mirror | Medium–high | Test digest deployments from verified mirror |
| Single internal reporting service | Dashboard updates delayed | De-identified data cache exists | Low–medium | Set appropriate SLOs and recovery queue |
| Single person with KMS recovery rights | Cannot decrypt data after permission incident | No alternate runbook | High | Emergency access process, split duties, and drills |

Ratings in the table are illustrative; calibrate against actual business impact and organizational threat models. **Never prioritize solely by node count.**

### 12.2. Sample Record for Design Reviews

Entries can be structured as:

```yaml
finding_id: SPOF-AUTHZ-01
critical_journey: "Read tenant private documents"
dependency: "central-policy-service"
failure_domain: "single-region-policy-control-plane"
failure_modes:
  - timeout
  - stale_policy
  - wrong_allow_response
security_invariants:
  - "No cross-tenant reads"
  - "No privilege expansion when policy service fails"
current_controls:
  - "Gateway authentication"
  - "Domain PEP"
unverified_assumptions:
  - "Policy snapshots stay within validity and support revocation"
proposed_action: "Test failover and enforce scope/TTL constraints"
owner_role: "security-platform"
validation: "Fault-injection + negative authorization tests"
status: "review-required"
```

This is an educational template, not a deploy config or mandatory risk-rating rule. What matters is that **every assumption has an owner, verification evidence, and an explicit decision**.

## 13. End-to-End Review Example: Multi-Tenant Document Platform

**Initial architecture:** The platform offers two availability zones. Each zone runs API replicas; traffic flows through one DNS provider and one API Gateway. All APIs call a single PDP in Zone A for tenant-based authorization. The database has its primary in Zone A and a read replica in Zone B; an async worker reads from a shared queue to export documents to object storage.

```mermaid
flowchart TB
  U["User"] --> DNS["DNS provider"]
  DNS --> G["Shared Gateway"]
  G --> A["API zone A"]
  G --> B["API zone B"]
  A --> PDP["PDP zone A"]
  B --> PDP
  A --> DB[("DB primary zone A")]
  B --> DB
  DB --> R[("Read replica zone B")]
  A --> Q["Shared Queue"]
  B --> Q
  Q --> W["Export worker"]
  W --> OS["Object storage"]
```

### 13.1. Scenario-Based Analysis

**Scenario A — Complete Zone A outage.** Zone B APIs keep running, yet Zone A's PDP and DB primary are lost. Questions: can Zone B's policy cache be used, what is its TTL, and does it prevent using expired permission decisions? Can the read replica serve private data while the policy service is unavailable? What guarantees primary failover causes no split-brain or data loss? Until proven, **Zone B cannot be considered full fault tolerance**.

**Scenario B — PDP wrongly returns `allow`.** Even with two PDP replicas, a simultaneous faulty policy bundle rollout could allow Tenant A to read Tenant B documents. You need a domain PEP checking actor–resource–tenant and database constraints as independent layers; review policy changes and run cross-tenant tests before rollout.

**Scenario C — Shared queue fails.** Document-viewing flows can continue if independent of the queue; export jobs can wait. Do not unconditionally halt the document-reading API just because the export queue fails. If mandatory audits share that same queue, determine whether certain operations must halt or use a separate durable buffer.

**Scenario D — DNS provider loses resolution.** Both backend zones are healthy yet clients cannot connect. The fix is not "manually update DNS": evaluate provider independence, TTLs/caching, record-update permissions, and test traffic cutover.

**Scenario E — Worker crashes and redelivers messages.** If an export was generated yet the worker dropped the ack, the job may re-run. Ensure idempotency, permission checks at export time, avoidance of unprotected duplicate objects in storage, and cleanup mechanisms.

### 13.2. Possible Review Conclusions

| Finding | Existing evidence | Gaps to verify | Recommendation |
| --- | --- | --- | --- |
| PDP in single zone | Dependency graph shows all sensitive requests rely on PDP | Policy cache and failover untested | Redundant/bounded offline decisions, fault injection with deny invariants |
| Primary DB in single zone | Cross-zone read replica exists | RPO, fencing, write permissions post-failover | Failover drill and data reconciliation |
| Shared DNS/Gateway | Both zones pass through same point | Shared ingress loss untested | Design redundant ingress paths and test regional switchover |
| Single export queue | All workers share queue | Broker outage states, duplicate delivery | Blast isolation, dedupe/inbox, queue recovery |
| Simultaneous policy bundle rollout | PDPs run same version | Common-cause policy misconfiguration | Staged rollouts and cross-tenant contract tests |
| Recovery key held by one operator | No backup operator | Emergency execution capability | Controlled break-glass review and drills |

**Conclusion:** The system has multiple replicas yet retains SPOFs across **ingress, authorization, data writes, and recovery operations**. Do not declare "HA achieved" until failover mechanisms are tested per journey and security invariants.

## 14. Design Patterns to Reduce SPOFs and Their Trade-Offs

| Design pattern | Useful when | Trade-offs and risks to review |
| --- | --- | --- |
| **Multi-AZ/region replication** | Physical infrastructure or regional loss | Data consistency, cross-region latency, shared control plane, cost |
| **Active–passive** | Clear recovery path and single authoritative writer needed | Slower failover, standby drift, manual/orchestrated steps |
| **Active–active** | Parallel serving across multiple sites needed | State sync, split-brain, conflicts, unified permission enforcement |
| **Quorum + leader fencing** | Preventing split-brain multi-writer state | Must halt writes on quorum loss; operational complexity |
| **Circuit breaker/bulkhead** | One slow dependency threatens all resources | Does not fix dependency; fallback must not bypass authz |
| **Bounded cache/snapshot** | Control plane briefly unreachable while some decisions remain reusable | Staleness, revocation, TTL, scope, snapshot integrity |
| **Queue + idempotency** | Load decoupling, recovering tasks after disconnects | Duplicates/replay, sensitive data sitting in queues, DLQs |
| **Independent backup/restore** | Corruption, accidental deletion, ransomware | Recovery keys, restore time, integrity, backup permissions |
| **Staged rollout/canary** | Common-cause faults from new code/config | Requires sensitive health signals; must bound blast radius |
| **Least privilege + segmentation** | Limiting fault or attack propagation | Policy management overhead; drift can cause false denies |
| **Graceful degradation** | Keeping safe functions running on faults | Must classify exactly what is permitted when data/permissions are missing |

An SPOF may **not require total elimination** if impact is low, cost is high, and the organization accepts the risk with an owner, expiration, and recovery plan. However, for invariants like **tenant isolation, preventing unauthorized privileges, preventing duplicate financial writes, and protecting secrets**, recovery designs that trade policy enforcement for uptime are unacceptable.

## 15. Chaos/Fault-Injection Testing to Prove SPOF Elimination

**Chaos engineering** and **fault injection** test design hypotheses by deliberately introducing failure modes in a controlled environment. This does not mean randomly "shutting down production" without a plan. Start in staging configured close to reality with dummy data, bounded blast radius, abort criteria, and clear owners; expand scope only with approval.

### 15.1. Minimum Test Matrix

| Simulated fault | Expected service outcome | Security invariant that must PASS |
| --- | --- | --- |
| Kill one API instance | Traffic shifts to remaining instances within budget | No authentication/authorization bypass paths |
| Loss of an entire AZ | Functions designed for AZ resilience recover within RTO | Tenant isolation and integrity remain intact |
| 100% PDP timeout | Indeterminable tasks return safe error | No `allow_all` or fake audit successes |
| Faulty policy bundle | Rollout blocked/rolled back safely | No privilege expansion on old API or worker |
| KMS slow or unreachable | Decrypt/sign operations halt or use approved fallback | Never skip encryption, never leak plaintext/keys |
| DB primary stops | Failover per contract, RPO confirmed | No dual concurrent writers, no loss of committed updates beyond RPO |
| Network partition between replicas | System chooses state per consistency contract | No reads/writes using untrusted state/permissions |
| Queue drops ack after commit | Message redelivered controllably | No duplicate side effects, no privilege escalation |
| DNS/Gateway failure | Redundant ingress (if present) works within RTO | Never switch to endpoints with unverified TLS/identity |
| Audit sink failure | Tasks obey audit obligations, wait or deny per policy | Never claim audited when evidence wasn't written |
| One region cannot deploy hotfixes | Prepared deploy/recovery paths work | Never pull unsigned images or from unknown registries |
| Secret/credential revoked | Workloads handle privilege loss controllably | Never fall back to overly broad default credentials |
| Primary on-call unavailable | Backup responder executes runbook | Break-glass has right permissions, TTL, and audit |

### 15.2. Testing "Silent" Failures and Incorrect Responses

Some SPOFs are harder to spot than crashes:

- PDP responds with false `allow` or stale role data.
- Tenant A cache returns Tenant B documents because keys omit tenant ID.
- Replica returns stale data after permissions were revoked.
- A client connection hangs indefinitely, exhausting thread pools.
- KMS responds yet uses the wrong key version.
- System marks a queue job `SUCCEEDED` before committing.

Test these scenarios with verifiable synthetic data: run the same user and resource across both primary and fallback paths, measuring responses, database state, outbound events, audits, and allow/deny rules. Testing only "HTTP 200" or "pod healthy" **does not prove security**.

### 15.3. Stop Conditions for a Fault-Injection Session

Define upfront: test tenant/workload scope, maximum duration, acceptable error rates, latency limits, sensitive-data alerts, third-party impact, and abort authority. If any security invariant violation is observed, **halt testing, isolate the impact, and handle it as an incident**; never continue just to gather extra metrics by exposing real data.

## 16. Pseudocode: Graph Review for SPOFs Without Dropping Semantics

A script reading topology can list nodes whose removal disconnects a call path. However, generic graph algorithms do not understand **security semantics, timeouts, caches, quorums, stale data, or business side effects**. Use them to generate **candidates**, then review manually.

Pseudocode example:

```python
def find_spof_candidates(graph, critical_flows):
    findings = []

    for flow in critical_flows:
        baseline = evaluate_flow(graph, flow)
        # evaluate_flow must know the objectives and viable paths.
        if not baseline.meets_requirements:
            findings.append(("baseline_invalid", flow.name))
            continue

        for component in graph.components:
            simulated = graph.with_component_unavailable(component.id)
            result = evaluate_flow(simulated, flow)
            if not result.meets_requirements:
                findings.append({
                    "flow": flow.name,
                    "candidate": component.id,
                    "failure_mode": "unavailable",
                    "violated_requirements": result.violations
                })

    return findings
```

**Intentional limitation:** this simulation checks only **single-node unavailability**. It does not automatically detect simultaneous misconfigurations, split-brain, compromised credentials, fail-open fallbacks, or operators unable to recover. The next step is adding **common-cause scenarios** and a team-defined set of security invariants.

## 17. Practice Exercise: Detecting SPOFs in a "Two-Region" Architecture

**Prompt:** An invoice management system has APIs in `region-a` and `region-b`, with three replicas per region. Load balancer and DNS are managed by a single provider. Both regions verify token signatures via a KMS endpoint in `region-a`. Authorization uses a PDP in `region-a`, caching allow decisions for 24 hours without binding resource IDs or policy versions. The primary database is in `region-a`, with an async read replica in `region-b`. Only one authorized person is permitted to promote the primary. To avoid user errors when the PDP times out, the application temporarily treats logged-in users as having `invoice.read` permission.

Perform a design review:

1. Name at least **six SPOF candidates**, including both technical and human ones.
2. Flag which components create **security** risks even while the API returns 200.
3. Separate issues that must be solved before deployment from risks manageable via runbooks and RTOs.
4. Propose a failover architecture that does not violate **tenant isolation** or signature/authentication checks.
5. Write five fault-injection/negative tests with clear PASS criteria.

### 17.1. Reference Solution Hints

**SPOF candidates:** shared DNS/ingress; KMS in Region A; PDP in Region A; primary database in Region A; single operator authorized for failover; mis-scoped allow cache policy; KMS key/recovery pipeline (needs verification), and read replica staleness risk after permission changes. If Region A goes down, "two regions" does not equate to a safe and usable service.

**Security violations requiring immediate fix:** `PDP timeout → allow all logged-in users to read invoices`; allow cache keyed by user without resource/tenant; reading data from stale replicas risking exposure of revoked permissions; failover lacking fencing risking duplicate writes or bad state. These issues cannot be justified by high SLOs.

**Architectural solution:** domain service PEPs verify actor–action–resource–tenant against trusted data; database layer enforces tenant boundaries; remove `allow-all`. If offline policy decisions are required, use only snapshots/decision caches with appropriate scoping, TTL, versioning, and revocation. Design KMS/identity using system-supported multi-region capabilities, verifying signatures and policies consistently. Database failover needs fencing, RPO controls, and authorized backup operators. For DNS/ingress, assess failure-domain independence and test real cutovers.

**Five minimum tests:**

| Test | Trigger | PASS when |
| --- | --- | --- |
| PDP timeout | Block requests to PDP | No user reads out-of-scope invoices; no default allow mode |
| Stale cache | Change owner/tenant or revoke permission after allow decision | New requests are denied/re-authorized within freshness limits |
| Region A outage | Simulate `region-a` unavailable | Region B maintains defined capabilities or fails safely without bad tokens/keys |
| Primary failover | Stop primary under concurrent writes | No two valid writers; state and RPO satisfy contract |
| Primary operator absent | Backup responder follows runbook | Failover finishes within RTO with proper emergency permissions and audit |

A good review does not stop at "there are two regions." It pinpoints **where shared fault sources remain, what happens on failure, where test evidence lives, and who owns architectural changes**.

## 18. Pre-Release SPOF Assessment Checklist

Use these questions when reviewing a new service or major change:

1. **Critical journeys:** Which journeys must continue working or fail safely? Are public reads, private data, and sensitive tasks separated?
2. **Security invariants:** What must never be violated during network failures, failovers, rollbacks, or stale caches?
3. **Dependency inventory:** Have DNS, ingress, identity, PDP, KMS, secrets, databases, queues, telemetry, CI/CD, vendors, and people all been accounted for?
4. **Failure domains:** Are replicas truly independent across zones, regions, networks, cloud accounts, secrets, control planes, and rollouts?
5. **Single-node cuts:** Is there any node or mandatory step where one failure suffices to break the flow? Is there a verified fallback path?
6. **Common cause:** Can one config, policy, credential, release, or delete command break all replicas together?
7. **Degraded mode:** What does each endpoint do when dependencies fail? Does any fallback widen permissions or leak data?
8. **Data correctness:** Have RPO/RTO, quorums, leader fencing, backups, and restores been tested? Does replication mask corruption?
9. **Authorization freshness:** How long do tokens, certs, policy caches, revocations, and role/tenant mappings stay valid when the control plane is absent?
10. **Recovery operations:** Who holds recovery permissions? Is there at least backup staffing/credentials/runbooks and proper auditing?
11. **Fault injection:** Have shutdowns, timeouts, wrong responses, partitions, stale data, duplicate messages, KMS/PDP outages, and audit losses been tested?
12. **Monitoring:** Are there metrics per critical journey, regional switchover signals, recovery times, policy latencies, and invariant violations?
13. **Release gate:** Does every finding have priority, owner, evidence, deadline, and an explicit accept/remediate decision?

**Design review deliverables** should include: dependency and trust boundary diagrams, failure domain lists, critical minimal cut sets, risk/SPOF tables, failover/degradation designs, fault-injection test suites, drill evidence, and owned decisions. Unverified assumptions must be recorded as **unverified**, never assumed safe by default.

## 19. Conclusion

**Finding single points of failure** is a design activity centered on **function and consequence**: identify the mandatory conditions upholding business flows and security invariants, then ask what happens when each condition disappears, diverges, or is manipulated. Multiple replicas do not eliminate SPOFs if they share one DNS, KMS, PDP, data source, config, or single operational procedure.

Applying secure design principles:

- **Least privilege:** every layer, credential, and recovery operator holds only necessary permissions, even during emergencies.
- **Secure defaults:** when permission or state evidence is missing, never infer allow, successful payment, or cross-tenant access.
- **Defense in depth:** partition faults, authenticate at proper points, bound blast radius, maintain independent backups, and control side effects.
- **Fail securely:** failures in IdP, PDP, KMS, database, or audit must never become excuses to skip security checks.
- **Minimize attack surface:** limit mandatory dependencies, fallbacks, secrets, network paths, and operational privileges.

Ultimately, the standard of a design review is not "the diagram looks like it has many copies," but **"we simulated the critical failures and proved the system preserves what must hold true."** That is how SPOF identification becomes a verifiable architectural decision before deployment.
