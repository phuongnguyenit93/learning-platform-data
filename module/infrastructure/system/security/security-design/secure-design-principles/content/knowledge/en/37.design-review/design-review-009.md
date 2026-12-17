# Documenting Assumptions and Trade-Offs

## 1. Why Document Assumptions and Trade-Offs in a Design Review?

A design may be sound on the day it is approved yet become insecure months later without anyone intentionally changing a security rule. Often the culprit is an **assumption** underlying a decision that drifted: the service no longer runs purely inside an internal network, permission caches live longer than expected, a new partner receives data-read rights, or tenant count grows until databases must be split.

For example, a team decides to authenticate at the API Gateway and let internal services trust the `X-User-Id` header. That decision silently rests on the assumption that **no path from untrusted sources reaches services directly**, and that the gateway always strips client-sent headers before attaching verified identity. If a service is later exposed for partner integration or proxy rules shift, the assumption breaks; an identity-spoofing path opens even while the gateway's token-validation code still works.

**Documenting assumptions and trade-offs** during a design review turns architectural reasoning into verifiable, operable, and revisitable evidence. Every decision must explain:

1. Which objectives is the system pursuing, and which **security invariants** must hold?
2. What does the team know as **verified fact**, and what is merely an assumption?
3. What are the viable options, and what does each gain/cost?
4. Why does the chosen option fit the current threat model?
5. How are residual risks mitigated, accepted, and monitored?
6. Which signals force the decision to **be re-reviewed**?

In the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, this connects directly to **least privilege, secure defaults, defense in depth, failing securely, trust boundary identification, minimizing attack surfaces, and pre-implementation architectural evaluation**. A decision may be approved for balancing performance, complexity, and availability, yet must never trade away a mandatory invariant merely by writing "risk accepted."

### Learning Objectives

After this lesson, learners can:

- Distinguish fact, assumption, constraint, unknown, decision, trade-off, and residual risk.
- Write **concrete, falsifiable** assumptions with owners, evidence, and expiration conditions.
- Build option comparison tables grounded in security invariants and operational conditions rather than technology preferences.
- Record decisions using ADRs (Architecture Decision Records) linked to an assumption ledger, threat models, tests, and releases.
- Separate risk mitigation, risk acceptance, and mandatory release blockers.
- Design triggers and telemetry to re-verify assumptions as the system evolves.
- Lead review sessions with sharp questions, clear conclusions, ownership, and action deadlines.

## 2. Shared Vocabulary Before the Review

| Concept | Practical definition | Architectural example |
| --- | --- | --- |
| **Fact / Evidence** | Something observed, tested, or proven within an explicit scope and timestamp | Tests confirm gateway strips external `X-User-Id` on the current release |
| **Assumption** | Statement temporarily used as decision basis, not yet or never absolutely guaranteed | All public ingresses pass through the managed gateway |
| **Constraint** | Boundary the design must obey | Tenant data must maintain isolated access scope; security keys stay out of logs |
| **Unknown** | Unresolved detail lacking data to conclude | Does the token issuer guarantee revocation across all regions? |
| **Decision** | Chosen option with scope and applicability conditions | Each service enforces object-level authorization at the data-access boundary |
| **Trade-off** | Benefits and costs of options when goals compete | Online permission checks raise latency yet shrink stale-permission windows |
| **Risk** | Likelihood and impact of an unwanted event in a given context | Worker uses stale entitlements to export data after permission revocation |
| **Mitigation / Control** | Measure reducing likelihood, impact, or propagation | Short-lived rights, worker PEP, revocation epochs, egress limits |
| **Residual risk** | Risk remaining after controls are applied | Jobs may still stall when the PDP is unavailable |
| **Acceptance** | Governance decision taking accountability for residual risk within scope | Risk owner approves bounded delay on public reads under approved conditions |

**Never conflate assumptions with facts.** A document stating "all traffic goes through the gateway" may be an assumption even if true in staging. Without verifying production ingress management, private links, jobs, or admin paths, evidence is insufficient to treat it as guaranteed.

**Never conflate constraints with trade-offs.** If organizational policy forbids unauthorized cross-tenant access, skipping tenant checks for lower latency is not a free trade-off; it is an option violating a mandatory constraint. Solutions must satisfy constraints—or escalate an authorized exception if eligible—never treating strong performance scores as compensating for a flaw.

### 2.1. Vendor Claims Are Not Automatically Facts

An external service may advertise "high availability," "encryption enabled," or "token revocation supported." Ask precisely about **scope**:

- Which layer applies encryption, who manages keys, and which metadata or copies sit outside scope?
- Is "high availability" measured at the API or also at the authorization source?
- Does revocation happen at session cancel, token expiry, or per-request introspection?
- Is the SLA a contractual guarantee or historical metric, and how does it behave under network partitions?

Until applicability conditions are verified, treat vendor claims as **inputs needing assessment**, not proof the entire system is secure.

## 3. Specify Assumptions So They Can Be Verified

A useful assumption is narrow enough to be proven **true, false, or lacking evidence**, with an owner and validity tracking. It must answer "**where does it hold, under what conditions, until when, and what breaks if it is false?**"

### 3.1. Structure of an Assumption Record

| Field | Meaning | Example |
| --- | --- | --- |
| `assumption_id` | Stable ID linking ADRs/tests/incidents | `ASM-014` |
| `statement` | Concrete, testable claim | No direct Internet ingress reaches `invoice-worker` |
| `scope` | Service, environment, tenant, action, timeframe | Production, `invoice-worker`, active regions |
| `reason` | Why the decision relies on this assumption | Design treats worker as receiving only trusted messages |
| `evidence` | Test outputs, diagrams, policies, sourced/timed observations | Network config audit + failed connect test on release R12 |
| `confidence` | Explained confidence level, not fabricated probability | Medium: new private-link route not yet tested |
| `impact_if_false` | Risk if the assumption fails | Can bypass API-level authentication |
| `owner` | Team/person accountable for checking | Platform Security |
| `valid_until/review_on` | Timestamp or event triggering re-check | Whenever ingress opens, routes change, or regions are added |
| `validation` | How to re-prove | Automated ingress enumeration + unauthorized access probe |
| `response_if_false` | Safe mitigation action | Block ingress, enforce authn/authz at worker, open incident |

**Confidence** should carry clear meaning: use `high/medium/low` with criteria; never write "95% secure" without solid quantitative methodology. Even solid evidence has **applicability limits**. Yesterday's integration test does not prove a newly exposed private endpoint today is blocked.

### 3.2. Write Testable Assumptions Instead of Slogans

| Vague assumption | Testable assumption |
| --- | --- |
| "Internal network is secure" | "In production, no route exists from Internet or partner networks to worker ports; ingress/egress are verified after every topology change" |
| "Tokens are always fresh" | "`invoice.export` operations verify current permission state at execution time; self-contained JWTs never serve as revocation proof" |
| "Nobody uses the old API" | "Zero valid traffic hits v1 endpoints over two release cycles, confirmed by logs and consumer owners" |
| "Data is deleted promptly" | "Copies are mapped in the inventory; deletion jobs verify outcomes and ensure restores do not reintroduce deleted records per policy" |
| "Dependencies are trustworthy" | "Builds pin digests and package sources; required artifacts have owners, provenance, and change reviews" |
| "Monitoring will catch incidents" | "Alerts fire if PEP policy digests drift from approved versions past allowed thresholds; runbooks are tested via fault injection" |

### 3.3. Turn Assumptions into Actionable Requirements

Recording assumptions without tests, monitoring, or triggers builds a **stale documentation graveyard**. A sound control loop:

~~~text
Assumption
   |
   +--> Affected boundaries / assets
   |
   +--> Existing evidence and gaps
   |
   +--> Tests or periodic checks
   |
   +--> Owner and re-evaluation triggers
   |
   +--> Contingency plan if false (block, fix, rollback, reassess risk)
~~~

If a key assumption lacks evidence, never fill `evidence` with "ops believes it's true." Record **unverified**, create an action item, and bound or block deployment by impact.

## 4. Harvest Assumptions from Trust Boundaries and Data Flows

In security design reviews, treat **trust boundaries** as assumption generators. Whenever one component trusts data, identities, policies, or state from another, the design makes a boundary assumption.

### 4.1. Multi-Service Flow Example

~~~text
[Browser/User]
    |
    | Token, request body, query parameters  [Untrusted]
    v
[API Gateway]
    |
    | Trusted identity context?             [Boundary B1]
    v
[Order Service] ----> [Entitlement Store]  [Boundary B2]
    |
    | Order reference + business event      [Boundary B3]
    v
[Queue] ---> [Export Worker] ---> [Object Store]  [Boundary B4]
                  |
                  +---> [Audit/Telemetry] [Boundary B5]
~~~

At each boundary, ask: who is the source of truth, can it be spoofed, where is it checked, are propagated rights appropriate, how long do copies survive, and how does it behave when dependencies are down?

| Boundary | Assumption to record | Controls / evidence |
| --- | --- | --- |
| B1 Client → Gateway → Service | Gateway authenticates identity and strips client-declared headers; service has no ingress bypass | Header injection tests, ingress inventory, workload auth |
| B2 Service → Entitlement Store | Read permissions update fast enough for sensitive actions | Revocation contract, epoch/online checks, fault injection |
| B3 Service → Queue | Messages carry neither permanent rights nor forged attributes | Producer auth, schemas, consumer re-authorization |
| B4 Worker → Storage | Worker reads/writes only within approved scope | IAM scopes, object-level authorization, cross-tenant tests |
| B5 Service → Telemetry | Logs omit secrets/PII outside investigative need | Schema allowlists, redaction and retention tests |

### 4.2. Common Assumption Categories to Hunt

1. **Identity:** token issuers, audiences, signatures, clock skew, sessions, and revocation.
2. **Authorization:** tenant isolation, object ownership, resource state, service account rights.
3. **Networking:** ingress/egress, network policies, private endpoints, mTLS, partitioning.
4. **Data:** sensitive data types, replication paths, backups, retention, and deletion rights.
5. **Dependencies:** registries, third-party code, install hooks, keys, and artifact sources.
6. **Availability:** timeouts, retries, queues, caches, degraded modes, and recovery ordering.
7. **People:** who edits policies, holds break-glass privileges, and owns audits.
8. **Lifecycle:** schema upgrades, policy versions, key rollovers, tenant changes, and vendor switches.

Never let this list replace drawing real flows. High-risk assumptions frequently hide in **handoffs between teams**: security assumes platform guards ingress, platform assumes services verify independently, and developers trust the gateway handled everything.

## 5. Design Review Core: Invariants First, Options Second

A review derails quickly when it opens with "which gateway or library should we pick?" before agreeing on **what must never happen**. Define testable invariants before weighing trade-offs.

### 5.1. Confidentiality, Integrity, and Availability Invariants

| Asset | Invariant | Example test |
| --- | --- | --- |
| Multi-tenant customer data | Never read another tenant's records without controlled cross-tenant rights | Send Tenant B resource ID as Tenant A user |
| Authorization policies | Never honor `allow` from invalid/revoked policies | Simulate bad signature or stale policy artifact |
| Financial transactions | Never approve missing required auth/assurance conditions | Time out evaluator and verify transaction never commits |
| Sensitive audits | Never lose or alter evidence undetected within required scope | Test audit delete permissions, lost collector, and alerts |
| User sessions | Revoked privileges never accepted past committed window | Replay unexpired tokens across nodes post-revocation |
| Public systems | Explicitly public read paths may keep running when sensitive authz fails | Test degraded mode allowing public paths only |

**Availability is also a security objective** when outages have severe consequences, yet controlled degradation differs from silently granting unauthorized access. Picking `fail open` to meet SLAs without safe scoping breaks confidentiality and integrity invariants.

### 5.2. Categorizing Requirements

To avoid "trading away everything," stratify requirements:

- **Mandatory:** tenant boundaries, permission checks on sensitive actions, secret protection, policy source verification.
- **Threshold targets:** P95 latency, acceptable permission sync lag, recovery time, per-transaction cost.
- **Soft preferences:** developer ergonomics, component count, familiar tech, operational ease.
- **Unknowns:** traffic growth, vendor behavior under partition, legacy API consumer counts.

Options failing mandatory requirements must be disqualified **before** ranking by soft preferences. Adjustable thresholds require owners and approvals rather than lowering bars merely to justify a chosen design.

### 5.3. Assumptions Embedded Inside Invariants

Even an invariant like "forbid data exports after permission revocation" hinges on definitions:

- Does `revocation_effective` mean when the admin clicks, when the DB commits, or post-acknowledgment?
- How are in-flight requests handled?
- Must JWTs, queues, and background workers re-check permissions?
- What may disconnected regions do?

Without recording those assumptions, two teams may both claim "revocation supported" where one means "30-minute token expiry" and the other means "every new decision denies post-commit."

## 6. Analyze Trade-Offs Without Obscuring Security Risk

A trade-off means **giving up one benefit to gain another**, not "anything goes to ship quickly." Useful comparisons evaluate **identical requirement scopes**, show invariant compliance, and articulate costs/risks for every option.

### 6.1. Evidence-Grounded Evaluation Matrix

Suppose an app checks `invoice.export` permissions with sensitive revocation needs:

| Criterion | A. Self-contained JWT + long TTL | B. Online PDP | C. Local policy + freshness proof |
| --- | --- | --- | --- |
| Post-revocation checks | May keep allowing within TTL window absent extra mechanisms | Can comply if PDP and entitlement store match consistency needs | Depends on freshness proofs and contract |
| Request-path latency | Generally lower; no external call | Adds network round trip and PDP dependency | Low in steady state; refresh overhead |
| Behavior on network loss | Can continue with old rights; risky for sensitive actions | Must deny/defer unverifiable operations | Permits only within approved staleness bounds |
| Operational complexity | Fewer online parts, hard to revoke immediately | Needs HA, capacity, timeouts, and observability | Needs epoch/lease management, distribution, and revocation |
| Auditability | Must log issuer, token claims, policies, and permission state | Logs explicit PDP decision IDs | Needs audit digests, epochs, proofs, and attribute sources |
| Validity conditions | Viable only if stale windows are acceptable or extra guardrails exist | Prove consistency/availability per action | Prove bounds, anti-rollback, and enforcement cutoffs |

This is an **assumption-based qualitative comparison**, not a performance benchmark. Claiming "P95 is 20 ms faster" requires measurements on relevant workloads noting build, hardware, sample size, distribution, and network conditions. Never cite illustrative numbers as real system evidence.

### 6.2. Do Not Swap "Average Latency" for Security Guarantees

A system with a 3-second P99 propagation delay can still have a node offline for minutes. If an invariant requires **every node** to deny post-revocation, percentiles do not prove a hard upper bound. Teams must distinguish:

- **Observed performance:** measurements from load tests or production.
- **SLO/target:** operational goal, not an automatic guarantee.
- **Security guarantee:** true/false property holding across all defined execution paths.
- **Residual risk:** unmitigated gap or approved exception condition.

Never present flattering latency numbers as proof that bypass paths are closed.

### 6.3. Common Trade-Offs

| Competing goals | Balanced choice | Invariant never dropped |
| --- | --- | --- |
| Latency ↔ live permission state | Bounded-TTL caches plus online checks for sensitive actions | Never `allow` revoked privileges beyond contract |
| Availability ↔ fail closed | Separate public/degraded endpoints from authz-required transactions | Never turn evaluator errors into granted access |
| Observability ↔ privacy | Structured logs, correlation IDs, time-boxed incident access | Never log unneeded raw secrets/PII |
| Cost ↔ defense in depth | Prioritize high-risk trust boundaries and compensating controls | Never leave sensitive data read paths unguarded |
| Dev speed ↔ dependency trust | Narrow adapters, vetted dependencies, and lockfiles | Never run untrusted packages with arbitrary secret access |
| Policy flexibility ↔ distributed consistency | Immutable bundles, scoped rollouts, mandatory guardrails | Never let old nodes perpetuate revoked flaws |
| User convenience ↔ minimal collection | Progressive collection and narrow verification outputs | Never collect sensitive data without concrete purpose |

Often the best move is **redesigning to reduce conflict**: separating public endpoints from operations needing live permission checks rather than choosing between "slow everything down" and "open access on PDP outages."

## 7. Record Decisions via Architecture Decision Records (ADRs)

An **Architecture Decision Record** is a brief, versioned, cross-linked record explaining an architectural choice. It replaces neither code, tests, nor threat models; its value lies in preserving **context and rationale** that quickly vanish after shipping.

An ADR should state **what was chosen**, and even more importantly **why** and **when it stops being suitable**. Especially in security systems, writing only "chose B because it's easy" fails future investigators when trust boundaries shift.

### 7.1. Minimum Elements of a Security ADR

| Field | Question it must answer |
| --- | --- |
| ID/title/status | What decision is this; is it proposed/accepted/superseded? |
| Context / scope | Which systems, environments, tenants, data classes, and actions are impacted? |
| Problem / drivers | What forced the decision; which qualities must be met? |
| Security invariants | What must never break, including during failures? |
| Assumptions & evidence | Which assumptions apply, confidence levels, and verification sources? |
| Constraints / dependencies | Which regulations and systems mandate compatibility? |
| Alternatives | Which viable options were seriously evaluated? |
| Decision & rationale | Why choose this option over the others? |
| Trade-offs | How do latency, complexity, privacy, blast radius, and availability shift? |
| Threats & mitigations | Attack paths and added/missing controls? |
| Residual risk & owner | Remaining risks, who holds authority to accept, and for how long? |
| Verification | Tests, fault injection, telemetry, release gates, and pass criteria? |
| Revisit triggers | Which changes invalidate assumptions or demand re-review? |
| Rollback/containment | If wrong, how are impacts contained and reverted safely? |

### 7.2. Copyable Short ADR Template

~~~markdown
# ADR-024: Checking Permissions at Data Export Execution Time

Status: PROPOSED
Owner: Invoice Platform
Security reviewer: AppSec
Review date: 2026-12-03
Scope: production / invoice-export

## Context
Workers process jobs asynchronously after enqueueing; user permissions can be revoked.

## Security invariants
- Never export another tenant's data.
- Never continue exporting under revoked permissions past effective cutoffs.
- Authority source failures never default to allow.

## Assumptions and evidence
- ASM-014: Workers have no public ingress.
  Evidence: network policy tests, must re-verify on topology changes.
- ASM-015: Permission source meets the revocation contract.
  Evidence: pending consistency/fault-injection tests.

## Alternatives
A. Trust JWT claims captured at enqueue time.
B. Check live permissions when the worker executes.
C. Issue per-job capabilities with bounded TTL and controlled revocation.

## Decision
Select B for sensitive exports; workers proceed only when the permission source
confirms current validity.

## Trade-offs
- Adds latency and availability dependency on the permission source.
- Avoids extending JWT lifetimes or permitting stale permission caches.
- On timeouts, jobs defer rather than exporting data.

## Verification
- Cross-tenant negative tests.
- Revocation post-enqueue prior to worker start.
- Network partitions and PDP timeouts; zero files created.
- Audits capture decision ID, policy digest, and entitlement revision.

## Residual risk / owner
- Longer job wait times when the permission source is unavailable.
- Owner: Invoice Platform; reassess post load and chaos testing.

## Revisit triggers
- Exports shift to offline processing.
- Entitlement model changes or new regions launch.
- Revocation SLA/contract changes.

## Rollback / containment
- Pause sensitive exports if permission source cannot be verified.
- Never revert to Option A if doing so re-opens revoked permissions.
~~~

This is an **illustrative template** with fictional IDs, dates, and statuses. In real projects, transition ADRs to **ACCEPTED** only once evidence passes and blockers clear under proper authority. Never stamp "approved" while skipping an `Evidence: pending` line on a mandatory invariant.

### 7.3. ADRs Are Immutable History, Not Rewritten Pasts

When environments evolve and old choices outlive their fit:

1. Preserve the old ADR to retain historical rationale.
2. Create a new ADR or revision with explicit **supersedes/superseded-by** links.
3. Record which assumptions proved false or expired, alongside fresh evidence.
4. Link migrations, tests, releases, and transition windows.
5. Notify owners of dependent components.

Editing old records without history leaves future incident responders unable to tell what teams knew at launch and on what basis risks were accepted.

## 8. Assumption Ledger: Tracking Living Assumptions

ADRs store single-decision rationale; an **assumption ledger** tracks assumptions shared across multiple ADRs, their owners, and re-verification schedules. One network topology assumption can simultaneously underpin gateways, workers, vaults, and auditing.

### 8.1. Example As-Code Format

~~~yaml
id: ASM-021
statement: >-
  In production, invoice-export-worker receives jobs exclusively
  from authenticated queues and exposes no public ingress.
scope:
  environment: production
  components:
    - invoice-export-worker
    - export-queue
status: VERIFY_REQUIRED
owner: platform-security
related_decisions:
  - ADR-024
evidence:
  - type: integration-test
    reference: "TEST-INGRESS-021"
    observed_at: "2026-11-29"
confidence: medium
impact_if_false: >-
  Attackers could invoke the worker or inject messages outside verified paths,
  bypassing gateway checks.
validate_by: >-
  Audit ingresses, broker ACLs, workload identities, and verify tests fail
  to publish messages from unauthorized principals.
review_on:
  - "network-topology-change"
  - "queue-acl-change"
  - "new-region-onboarding"
response_if_false: >-
  Block unauthorized ingress/messages, investigate execution paths,
  require worker identity and permission validation prior to processing.
~~~

The `status` field here reflects only an **example assumption's state**, unrelated to lesson metadata. Field names, enums, and governance tooling are up to your organization. Never treat `confidence: medium` as proof; inspect test boundaries and tested config versions.

### 8.2. Lifecycle of an Assumption

~~~text
Proposed -> Under validation -> Supported -> Monitored
                   |              |          |
                   v              v          v
                Rejected        Changed    Expired
                   |              |          |
                   +--------------+----------+
                                  |
                   Review ADR / block rollout /
                   add control / accept bounded risk
~~~

An assumption can be **supported** within a scope yet still require **monitoring** because environments continuously shift. No assumption tied to topology, operators, vendors, scale, or deployment configuration is ever "proven forever."

### 8.3. Tie Triggers to Technical Events, Not Just Calendar Dates

Example triggers:

- Opening public ingresses, private endpoints, new routes, or altering network ACLs.
- Adding vendors, dependencies, SDKs, or external identity providers.
- Changing policy cache TTLs, token lifetimes, revocation flows, or sessions.
- Deploying workloads to new geographic regions.
- Adding tenant tiers with altered resource-sharing models.
- Handling more sensitive data or expanding processing purposes.
- Incidents, near misses, relevant CVEs, or audit findings.
- Changing backup/restore capabilities, deletion workflows, or logging.
- New test results refuting documented assumptions.

Periodic calendar reviews help, yet **review-on-change** is critical for continuously evolving designs. An assumption claiming no public ingress must be checked when ingress changes, not next quarter.

## 9. Assess Risk and Uncertainty Responsibly

Many review debates drag on because one side calls a risk "low" while another calls it "high" without shared metrics. Use a transparent sequence:

1. Identify **assets and objectives** needing protection.
2. Describe the **concrete risk scenario** (attacker/condition → path → impact).
3. Record **attack paths and prerequisites**.
4. List **existing controls and proof they function**.
5. Rate **impact, likelihood/exposure, and uncertainty** per organizational criteria.
6. Record **residual risks**, owners, and required actions.
7. Choose acceptance, blocking, or further-testing thresholds.

### 9.1. Illustrative Risk Table

| Risk | Exploit conditions | Proposed controls | Unknowns | Actions |
| --- | --- | --- | --- | --- |
| Export after revocation | Worker uses stale JWT/permission cache | Execution-time permission check | Freshness of entitlement source on partition | Fault injection, block rollout if still allowing |
| Cross-tenant data leak | API filters by ID without tenant | Object authz + tenant-scoped queries + RLS where fitting | Can admin accounts bypass? | Test API/DB and IAM |
| Logs leak PII | Debug dumps raw requests | Structured logging + redaction | Do third-party SDKs log headers? | End-to-end log verification |
| Policy artifact tampered | Compromised registry or CI privileges | Digests, signing, CI least privilege, runtime verify | How effective is key revocation? | Rehearse key rotation/revocation |
| Provider outage | PDP unavailable in one region | Deny sensitive, degrade public | Rate of delayed sensitive tasks | Load/chaos tests, queue design |

### 9.2. Do Not Fabricate Precision Scores

A 1–5 matrix helps **rank relative priority** by internal convention, yet never claim "risk = 12, therefore safe" if numbers fail to capture likelihood, impact, and correlation. Two identical scores can represent wholly different realities: multi-tenant data leaks cannot be "offset" by shaving a few percent off latency.

When reliable quantitative data exists, cite measurement methodology and uncertainty bounds. For example, "P99 permission check adds 18 ms under benchmark X" requires build version, hardware, sample counts, distribution, and network conditions. Never cite illustrative numbers as real system evidence.

### 9.3. Assumption Sensitivity Analysis

Test decisions against invalidated-assumption scenarios:

| Assumption | While valid | When broken | Decision still valid? |
| --- | --- | --- | --- |
| Worker–PDP network always up | Online checks rarely error | Worker loses connectivity | Valid only if worker denies/defers safely |
| Single production region | Simple policy versioning | Region B added with lag | Must verify consistency and routing |
| No PII in events | Events broadcast broadly internally | New payload adds phone numbers | Re-review schemas, broker rights, and retention |
| SDK runs no postinstall scripts | Minimal unexpected build execution | Upgrade adds install script | Bound build privileges and review dependencies |
| Exports stay small | Synchronous handling viable | Multi-million-row reports | Need streaming, resource caps, execution checks |

**The more critical and unverified an assumption is, the stronger the compensating controls or pilot limits required.** Never wait until post-incident to ask "why did we believe that?"

## 10. Case Study: Choosing Export Authorization in a Multi-Region System

### 10.1. Context

A SaaS platform runs two production regions; customers receive distinct `invoice:read` and `invoice:export` rights. Exports enqueue for async workers. Ops wants lower PDP latency and partition resilience.

One engineer proposes: "Check the JWT once at the API on enqueue, then let the worker trust the job—no repeated AuthZ calls."

**Challenge:** `invoice:export` can be revoked immediately after enqueueing. Exports carry sensitive customer data, so queued jobs cannot act as timeless permission slips.

### 10.2. Input Assumptions

| ID | Statement | Evidence or gap |
| --- | --- | --- |
| ASM-031 | Gateway verifies tokens, audiences, and strips client identity headers | Pipeline tests exist; must check internal ingresses too |
| ASM-032 | Workers accept messages only from authorized producers | Broker ACLs configured; untested against retry message injection |
| ASM-033 | Entitlement source provides current revocation status per contract | Unproven during network partitions |
| ASM-034 | Tokens can remain valid after export permissions are revoked | Property of self-contained tokens; expiry ≠ revocation |
| ASM-035 | Exports write to tenant-scoped object storage | Must verify bucket policies and URL download paths |
| ASM-036 | Jobs can wait rather than generating files when permissions cannot be verified | Product owner approved waiting mode; live SLA untested |

ASM-033 is a **critical unverified point**. Never approve options requiring immediate revocation if the authority provides only eventual consistency without extra guardrails.

### 10.3. Comparing Options

**Option A — Check at enqueue:** low latency yet runs jobs under stale state. Viable only if policy explicitly allows enqueue-time permissions to carry forward under strict bounds; fails this example's requirements.

**Option B — Re-check at worker against current source:** adds dependency and latency; supports denying/deferring when unverifiable. Requires sufficient authority consistency and proximity to execution.

**Option C — Per-job capability with scope, expiry, and revocation:** supports high throughput yet adds complexity. If capabilities cannot be revoked on demand, stale windows persist; requires validity rules and detailed audits.

| Criterion | A: AuthZ at enqueue | B: AuthZ at worker | C: Per-job capability |
| --- | --- | --- | --- |
| Revocation post-enqueue | Unenforced on queued jobs | Enforced if authority and TOCTOU handled | Depends on capability revocation mechanics |
| Implementation complexity | Low | Medium | Higher |
| PDP/network failure | Worker keeps executing stale rights | Denies/defers sensitive actions | Depends on capability TTL and revocation state |
| Action-level audit | Must link stale decision to execution | Explicit execution-time decision | Must audit minting, consumption, and revocation |
| Approval criteria | Invariant permits enqueue-time validity | Prove freshness, scope, and fail-safe | Prove scope, expiry, anti-replay, and revocation |

### 10.4. Conditional Decision

**Choose B for sensitive exports**, subject to release blockers:

1. Worker PEP is unbypassable; worker authenticates producers and ignores `authorized=true` payload flags.
2. Subject, tenant, and resource derive from authoritative sources, not solely stale request parameters.
3. Permission source honors revocation-timing contracts; when unverifiable, workers **defer or deny**—never export.
4. Tenant isolation holds across data reads and storage permissions.
5. Job retries/replays re-check permissions and enforce idempotency.
6. Audits capture execution-time decisions, policy digests/epochs, and freshness states.
7. Partition, timeout, post-enqueue revocation, and partial-export tests pass.

**Acceptable trade-off:** some jobs wait longer when the permission source fails. **Unacceptable trade-off:** workers exporting revoked data simply for "better SLAs."

### 10.5. Post-Release Evidence and Triggers

| Item | Required evidence | Re-review trigger |
| --- | --- | --- |
| Worker enforcement | Negative tests and real-operation checks | Adding new worker types, queues, or export points |
| Revocation consistency | Multi-region fault injection and contract tests | Changing IdP, TTLs, caches, or permission sources |
| Latency/availability | P95/P99 benchmarks under valid load; deferred job counts | Exceeding approved SLO or major load spikes |
| Tenant boundaries | Cross-tenant tests and IAM/RLS reviews | Changing DB schemas, storage, or tenant models |
| Auditing | Decision logs, reason codes, policy digests, timestamps | Changing log pipelines or detecting gaps |

Failing tests or missing evidence on mandatory invariants must stay **BLOCKED/PENDING**, never flipped to unauthorized "accepted risk."

## 11. Case Study: Trade-Off Between Observability and Privacy

### 11.1. Initial Proposal

SRE encounters a rare bug in the order API and proposes logging **full request/response bodies for 180 days** to reproduce edge cases. Security worries tokens, phone numbers, addresses, delivery details, and business data will replicate into logging systems.

Framing it as "easy debugging vs. privacy" pushes teams toward extremes: log everything or nothing. Design reviews should **narrow the goal**: which error classes need investigating, which fields aid reproduction, when debug enables, who reads it, and what evidence can be gathered on demand during incidents?

### 11.2. Assumptions and Unknowns

- **ASM-041:** most bugs localize via request ID, error code, schema version, event type, and validation outputs without full bodies. *Verify via sample incidents.*
- **ASM-042:** central logging enforces least-privilege access and matching retention. *Verify across production and backups.*
- **ASM-043:** SDKs and middleware keep authorization headers, cookies, and PII out of exception messages. *Test with debug enabled, including failure paths.*
- **Unknown:** are there bug classes reproducible only with raw sensitive values, or do synthetic/anonymized equivalents suffice?
- **Constraint:** never log secrets by default, and retain no data unnecessary for purpose.

### 11.3. Comparing Options

| Option | Benefits | Risks/costs | Initial conclusion |
| --- | --- | --- | --- |
| A. Log full bodies by default | Rich data for reproduction | Replicates sensitive data, broad log access, heavy retention | Unsuitable without proven necessity and safeguards |
| B. Structured logs + trace ID + error codes | Minimal data, easy metrics and tracking | Needs schema discipline; occasionally lacks context | Should be the default |
| C. Approved, time-boxed, field-filtered verbose mode | Helps hard incidents | Higher process overhead, strict access needed | Supplement when evidence proves needed |
| D. Replay over synthetic/properly anonymized data | Keeps production data out of test zones | Misses some rare variants | Complements B/C; assess re-identification risk |

### 11.4. Decision and Verification Plan

**Select B as default**, supplemented by C under defined purposes and approvals. Record in the ADR:

1. Log schemas use **allowlists**; never serialize raw requests/headers.
2. `trace_id`, `operation`, `error_code`, `policy_version`, and `duration` stay within needed scope.
3. Debug fields are vetted and redacted **before leaving the service**, not merely masked in dashboards.
4. Log access, retention, backup copies, and export paths are restricted.
5. Debug mode requires tickets, scopes, TTLs, and audits, auto-expiring without permanent privilege changes.
6. Test dummy sensitive strings across every error path, confirming zero leakage into logs.

**Residual trade-off:** ultra-rare bugs might lack reproduction data if minimal telemetry falls short. Address that by measuring and improving structured telemetry, not hoarding raw requests indefinitely.

### 11.5. Re-Evaluation Triggers

If an incident proves uninvestigable via structured telemetry, teams may propose adding **specific fields** bound to purpose, time limits, access controls, and leak tests. Switching logging vendors triggers re-reviewing retention and access assumptions before routing traffic.

## 12. Case Study: Integration Speed vs. Dependency Trust

### 12.1. Scenario

A team needs to send customer notifications. A partner SDK supports rich features and fast setup, yet pulls transitive dependencies, install scripts, and reads env vars in CI. Alternatively, a narrow in-house adapter calls the API over the system's managed HTTP client.

Facts alone do not prove custom adapters are always safer than SDKs or vice versa. Decision records must evaluate concrete criteria:

| Criterion | Partner SDK | Narrow adapter |
| --- | --- | --- |
| Integration time | Potentially fast with prebuilt features | Must implement auth, retries, timeouts, quotas |
| Dependency surface | Direct/transitive deps and install hooks | Less third-party code, more maintenance duty |
| Build/runtime rights | Inspect scripts, network, credentials | Easier privilege isolation via narrow interface |
| Protocol updates | Upstream may maintain | Internal team tracks changes |
| Data protection | Verify what SDK telemetry emits | Easier payload allowlists, still requires tests |
| Verifiability | Requires inventory, provenance, SBOM | Requires security tests, code review, dep inventory |

### 12.2. Assumptions to Verify

1. SDK is maintained with proper artifact provenance/integrity from trusted sources.
2. SDK emits no customer data outside approved payloads.
3. Install scripts need no access to production secrets.
4. Narrow adapter enforces TLS, timeouts, retries, SSRF defenses, and data minimization.
5. Partner API maintains stable contracts or change handling.

**Decisions may isolate the SDK inside a low-privilege service**, or build an adapter when needs are narrow. Never skip reviews merely because "it's just adding a library."

### 12.3. Data Boundary Control

~~~text
Business Service -> Notification Port -> Integration Worker
                                             |
                                       allowlisted payload
                                             |
                                       restricted egress
                                             |
                                      Partner API / SDK
~~~

This boundary keeps SDK internals out of business services, letting the worker emit only notification-essential fields. Data-export privileges and secrets reside in a clearly owned component. If the vendor later swaps SDKs, re-review **dependency graphs, outbound fields, and runtime behavior**, not merely version bumps.

## 13. Manage Unknowns, Residual Risks, and Release Blockers

A good review does not force instant answers to every question. It clarifies **what is decided, what stays unknown, and what must resolve prior to deployment**.

### 13.1. Three Outcome Categories

| Conclusion | Meaning | Example |
| --- | --- | --- |
| **Accepted with evidence** | Design meets invariants; residual risks have valid owners and scope | Approved short cache on low-sensitivity public endpoint within bounds |
| **Conditional / pending** | Viable design with incomplete evidence or controls | Awaiting fault-injection test verifying worker denies on PDP timeout |
| **Blocked** | Violates mandatory invariants or lacks proper protection | Dropping object-level authz for latency, risking cross-tenant exposure |

**Pending is not accepted**, and "ticket filed" does not mean a control exists. Reviews must separate **merge permissions**, **staging deploy**, **production traffic enablement**, and **sensitive-tenant rollout**. Code may merge behind disabled flags while production enablement stays blocked pending verification.

### 13.2. Risk Acceptance Must Have Bounds

Where organizational processes allow accepting risk, records require:

- Concrete risk and consequence descriptions—never "might have an issue."
- Scope across data, actions, tenants, environments, and affected users.
- Existing compensating controls plus proof they function.
- Sign-off from someone holding **authority** per policy.
- Expiration and mandatory re-review conditions.
- Containment thresholds and trigger signals.
- Long-term remediation plan, owner, and deadline.
- Recognition of conditions **ineligible for acceptance** under regulations or mandatory policy.

**Approval does not erase a vulnerability.** If an option lets users read another tenant's data, writing "risk accepted" does not make the architecture safe. Mandatory fixes, feature limits, or launch halts may still apply.

### 13.3. Never Turn Mitigations into Unverified Promises

Sample action table:

| Issue | Proposed mitigation | Owner | Completion evidence | Gate |
| --- | --- | --- | --- | --- |
| Worker lacks permission checks | Add PEP checking live entitlements | Export Team | Revoke-after-enqueue test + audit | Block production |
| Admin tool storage rights unclear | Audit IAM and cross-tenant tests | Platform | Policy diff + test results | Block broad admin rights |
| Missing policy-drift telemetry | Version/digest metrics + runbook alerts | Security Ops | Stale-node drill | Mandatory pre-full-rollout |
| High public API latency | Cache non-sensitive data | API Team | Load tests and cache-key review | Controlled trial allowed |

**Gate** conditions must be enforced in release pipelines, not left purely on task boards.

### 13.4. Rollbacks Have Assumptions and Trade-Offs Too

Rolling back to a prior release may restore latency while resurrecting a patched authorization flaw. Thus `rollback_plan` must check:

1. Does the older release still satisfy mandatory invariants?
2. Which data/permissions changed, and is rollback compatible?
3. Do tokens/queues/caches hold new states incompatible with safe downgrades?
4. If rollback is unsafe, what **containment** limits impact (e.g., pause exports, read-only mode)?
5. Who can trigger rollbacks, and how is it audited?

Rollbacks must never default to "revert to previous version on error" if the previous version was disqualified for security flaws.

## 14. Keep Assumptions and Trade-Offs Alive Across the SDLC

A design doc read once does not yield lasting security. Tie assumptions and decisions to tests, CI/CD, change management, observability, and incident response.

### 14.1. Links from Decisions to Evidence

~~~text
Threat model / Trust boundary
             |
             v
         Assumption ID <------ Dependency / platform change
             |
             v
      ADR + security invariant
             |
             v
   Code / infrastructure control
             |
             v
      Test and deployment gate
             |
             v
   Runtime telemetry / incident review
             |
             +------> Revisit / supersede ADR
~~~

Links should pinpoint verifiable artifacts. For instance, **ADR-024 → ASM-033 → TEST-REVOCATION-041 → Release R13 → Alert AUTHZ-STALENESS** shows auditors which assumption a decision relies on and how releases verify it.

### 14.2. Automatable Checks

Not all claims automate easily, yet many assumptions turn into automated checks:

- Zero unapproved public ingress resources.
- Zero application roles permitted to bypass database isolation outside approved lists.
- Sensitive APIs and workers pass deny tests when principals/permissions are missing.
- Policy artifacts pin digests with trusted provenance.
- Dependency graphs add no high-risk packages unreviewed.
- Log pipelines emit zero secret fields outside allowlists.
- High-risk assumptions stay current on reviews and assigned owners.
- New ADRs link to tests and rollback/containment conditions.

A document linter can validate assumption structures:

~~~text
for each decision in architecture_decisions:
    assert decision.owner is not empty
    assert decision.security_invariants is not empty
    assert decision.alternatives contains at least 2 options

for each assumption referenced by accepted_decisions:
    assert assumption.owner is not empty
    assert assumption.validation is defined
    assert assumption.review_triggers are defined

for each blocker in security_release_gates:
    assert blocker.has_verified_resolution_before_enablement
~~~

This pseudocode describes governance rules—**not an existing tool or runnable script**. Structural linting prevents blank fields yet never proves technical soundness. Human reviewers and empirical evidence remain vital for major risks.

### 14.3. When Production Signals Contradict Assumptions

Suppose an assumption states "all sensitive requests go through the PDP," yet metrics show a worker group exporting data without a `decision_id`. Neither blame telemetry immediately nor declare a confirmed breach before investigating. Follow through:

1. Scope the processing path and blast radius.
2. Determine whether it is an instrumentation bug or an unguarded enforcement bypass.
3. If sensitive data bypass is suspected, contain per runbook.
4. Cross-check releases, configs, policies, and infra edits.
5. Fix controls, add regression tests, update assumptions/ADRs.
6. Record outcomes and residual risks.

Thus the assumption ledger becomes part of an **evolvable secure architecture**, not a doc disconnected from production.

## 15. Anti-Patterns When Recording Assumptions and Trade-Offs

| Anti-pattern | Why it causes trouble | Fix |
| --- | --- | --- |
| Unscoped **"Assume network is trusted"** | Ignores private links, admin routes, compromised workloads | Specify ingresses, environments, trust roots, and bypass tests |
| Recording assumptions as permanent facts | Nobody revisits when topology or policy changes | Track owners, evidence, observation dates, and triggers |
| Describing only the chosen option | Obscures why alternatives failed | Document ≥2 viable options, pros/cons, and rationale |
| "Security vs. performance" lacking invariants | Rationalizes dropping authz for latency | Define non-negotiable conditions upfront |
| Fabricated numeric risk scores | Implies false precision without data | Classify by impact/exposure/uncertainty with rationale |
| "We have TLS so we're safe" | TLS doesn't stop compromised services reading wrong objects | Check identity, action, resource, and trust boundaries |
| "Unit tests pass so decision is sound" | Tests miss retries, queues, production configs | Run integration, fault injection, and resource checks |
| "Allow on PDP failure to keep SLA" | Operational fault becomes privilege grant | Define degraded modes and deny sensitive actions |
| `risk accepted` without owner | Risks stay forgotten indefinitely | Authorized risk owner, scope, expiry, and compensating controls |
| "Always roll back to previous version" | May reopen patched security flaws | Check target-version invariants and containment |
| Asserting "all services run new policy" | Stale nodes/queues/offline workers retain old rules | Measure PEP digests/epochs, test propagation, gate weak nodes |
| Monitoring only HTTP 5xx during authz rollout | False allows return 200 OK | Measure semantic diffs, invariants, and real resource access |
| Assumptions missing owners and tests | Everyone assumes someone else checks | Ledger with explicit ownership and evidence |
| Reviews fixated on tool names | Misses attack paths and business rules | Start from assets, trust boundaries, actions, and threat models |
| Rewriting old ADRs on change | Destroys decision history and audit trails | Supersede with links and transition dates |

### 15.1. Difference Between "No Bugs Seen" and "Evidence Exists"

Zero past incidents never proves safety. Defenses must be judged by **what they are tested to block**:

~~~text
Weak argument:
"We've never seen a user read the wrong tenant, so the endpoint is safe."

Stronger argument:
"The endpoint enforces tenant-scoped queries + object-level authorization,
and tests sending Tenant B invoice IDs from a Tenant A user confirm zero
data returned on the tested build and topology."
~~~

Even stronger arguments have bounds: testing one endpoint does not prove workers, search indexes, or object storage share identical controls. Never extrapolate local proof into system-wide guarantees.

## 16. Running a Decision-Focused Design Review

Meeting success is not "everyone felt the design sounded fine," but producing **an actionable list of decisions, assumptions, evidence, blockers, and owners**.

### 16.1. Pre-Review Preparation

Proposers bring a compact package:

1. One-page overview of goals, scope, users, and data to protect.
2. Component diagrams, trust boundaries, entry points, and data flows.
3. Security invariants and known legal/policy requirements.
4. Viable options and the preferred choice.
5. Assumptions and evidence list, including unknowns.
6. Key threat scenarios, planned controls, and residual risks.
7. Test, observability, rollout, rollback, and review-trigger plans.

Conceptual reviews do not need every implementation detail, yet need enough depth for reviewers to spot bypasses and unsupported assumptions.

### 16.2. Roles to Involve

| Role | Contribution |
| --- | --- |
| Proposer/architecture owner | Explains goals, options, assumptions, and implementation ownership |
| Security reviewer | Probes threat models, trust boundaries, least privilege, and fail-safe behavior |
| Domain/data owner | Identifies sensitive data, business impact, and non-negotiable constraints |
| Platform/SRE | Evaluates partitioning, latency, caching, rollbacks, observability, and operability |
| Testing lead | Turns invariants into provable tests and release gates |
| Risk/compliance owner (when needed) | Validates scopes and authority for exceptions/risk acceptance |

Not every review needs every role; **attendance scales with assets and risk**. Changes widening data access or tenant boundaries warrant independent review and policy-aligned approvals.

### 16.3. Six-Step Review Sequence

1. **Align on goals and invariants:** "If we preserve only three properties, which three must never fail?"
2. **Walk data flows:** inspect each trust boundary, not just high-level boxes.
3. **Challenge assumptions:** "Why do we believe this? Which test falsifies it?"
4. **Compare options:** weigh trade-offs identically; eliminate invariant violators.
5. **Lock decisions/gates:** accepted, conditional, or blocked with explicit reasons.
6. **Assign owners and revisit schedules:** who supplies missing evidence, who gates release, what reopens the ADR.

### 16.4. Ten Questions That Surface Dangerous Assumptions

1. If a client modifies `tenant_id`, what stops the system from honoring it?
2. If requests bypass the gateway, what still blocks execution?
3. If permissions are revoked after enqueueing, what does the worker do?
4. If the policy engine is unreachable, which actions still run?
5. If one node holds an old policy, can attackers steer traffic to it?
6. If logs leak, what data inside is unnecessary for operations?
7. If a dependency/SDK update pulls an install-script package, who catches and approves it?
8. If backups restore, could deletions and revocations revert erroneously?
9. If rolling back to a prior release, which security guarantees disappear?
10. If an assumption owner leaves or switches teams, who inherits evidence and triggers?

When questions lack answers, write **unknown + owner + validation + deadline** instead of debating on gut feel.

### 16.5. Post-Review Minutes Must Be Actionable

A concise record:

~~~text
Review ID: DESIGN-REVIEW-057
Decision: CONDITIONAL
Scope: invoice-export / production

Selected option: Authorize again at worker execution
Mandatory invariants:
  - no cross-tenant export
  - no export with revoked privileges
  - no implicit allow on PDP failure

Open blockers:
  - TEST-REVOCATION-041: partition fault test not yet passed
  - TEST-IAM-022: verify export bucket scope

Risk owner: Invoice Platform
Security reviewer: AppSec
Release gate: production enablement blocked until tests pass
Revisit when:
  - identity provider or entitlement model changes
  - a new export worker or region is added
  - incident indicates policy or cache inconsistency
~~~

IDs above are fictional. Never stamp **ACCEPTED** merely because the meeting ended. Track **CONDITIONAL** items until verified by evidence and authorized sign-offs.

## 17. Practice Exercises

### Exercise A — Turn a Vague Assumption into a Testable Claim

A team writes in an ADR:

> "Because services call each other only over the internal network, service-to-service authentication isn't needed. We can add it later if required."

Tasks:

1. Rewrite the assumption specifying production scope, ingress paths, and workload identities.
2. List at least three ways it can break: new ingresses, compromised workloads, forged headers, or partner networks.
3. Identify relevant invariants and release-blocking conditions.
4. Propose at least two distinct protections (e.g., workload identity paired with service-level business authorization).
5. Build an assumption record with owner, evidence, confidence, and review triggers.

**Passing criteria:** never equate "internal" with "trusted"; include tests proving no bypass paths exist.

### Exercise B — ADR for a Fail-Closed Option

A system processes high-value transactions. The policy engine occasionally times out; ops proposes "allow on PDP timeout to protect SLAs."

Write an ADR covering:

- Availability objectives alongside integrity/authorization invariants.
- Three options: allow on timeout, deny/defer, use a verified, bounded-validity local check.
- Trade-off table across latency, risk, implementation, and operations.
- Assumptions regarding permission sources, caching, revocation, and clocks.
- Fault-injection and rollback plans.
- Which choices block vs. which can enter controlled trials.

**Hint:** consider separating public reads from sensitive transactions; never justify unauthorized permissions by cutting 5xx rates.

### Exercise C — Identify Re-Review Triggers

An order-processing ADR was accepted six months ago based on:

~~~text
ASM-1: Single production region.
ASM-2: Workers never access personal data.
ASM-3: Backups adhere to designed lifecycle.
ASM-4: No service gives partners direct database access.
~~~

Today four changes arrive: adding Region B, workers starting to process phone numbers, the backup vendor changing retention, and launching a new partner API.

Build a table mapping **assumption → change → affected trust boundary → needed evidence → blocking control → owner**. Identify which ADRs must be superseded and which regression tests must run before production.

### Exercise D — Evidence-Based Trade-Off Debate

A team wants to cut costs on three components: **online PDP**, **redaction service**, and **audit storage**. They propose:

- Checking tokens only at login, then trusting embedded token roles for 24 hours.
- Logging full payloads and masking in the UI.
- Shrinking audit retention to one day without assessing investigative needs.

Acting as reviewer:

1. Uncover assumptions and unknowns behind each proposal.
2. State affected invariants and data classes.
3. Propose cost-cutting alternatives that preserve essential controls.
4. Pick metrics/tests proving both cost reduction and intact invariants.
5. Write an `ACCEPTED`, `CONDITIONAL`, or `BLOCKED` outcome with rationale and gates.

### Exercise E — Re-Reading a Decision Post-Incident

An incident causes a worker to export the wrong tenant's files. The original ADR stated "messages are always produced by trusted APIs" yet lacked emitter verification, worker negative tests, and an assumption owner.

Build a **decision timeline**:

1. Which assumption was relied upon without proof?
2. Which attack path did the threat model miss?
3. Which conditions should have blocked rollout?
4. Which controls and audits would catch it early?
5. What must the new ADR and ledger replace to prevent recurrence?

**Passing criteria:** do not stop at "tell developers to be careful"; fix trust boundaries, enforcement, tests, and review processes.

## 18. Short Pre-Approval Design Review Checklist

### 18.1. Assumptions

- [ ] Every key assumption has a concrete statement, scope, and owner.
- [ ] Facts are separated from assumptions and unknowns, with evidence sources and timestamps.
- [ ] Assumptions were hunted across all trust boundaries and secondary paths.
- [ ] High-risk assumptions have tests, monitoring, or compensating controls.
- [ ] Triggers exist for changes in topology, policies, data, dependencies, regions, or permissions.
- [ ] No critical assumptions rest solely on "by experience."

### 18.2. Trade-Offs and Decisions

- [ ] Mandatory security invariants are written before comparing options.
- [ ] At least two viable options and explicit selection/rejection rationale exist.
- [ ] Performance, cost, or availability figures cite sources and measurement conditions.
- [ ] Untrusted inputs, missing data, timeouts, partitions, and stale caches are examined.
- [ ] Decisions uphold least privilege, secure defaults, and defense in depth.
- [ ] No bypasses or unverified permission openings are accepted solely to hit SLAs.
- [ ] Residual risks have owners, scopes, deadlines, and authorized sign-offs.

### 18.3. Execution and Lifecycle

- [ ] ADRs link to the assumption ledger, threat models, tests, and releases.
- [ ] Release-blocking conditions are separated from post-launch follow-ups.
- [ ] Plans exist to test bypass paths and verify effects on real resources.
- [ ] Minimal logging/auditing reconstructs decisions without leaking secrets.
- [ ] Rollbacks/containment never reopen patched flaws or revoked permissions.
- [ ] Metrics, alerts, and post-deployment re-review triggers are defined.
- [ ] Newer decisions supersede older ones without erasing history.

## 19. Summary

**Documenting assumptions and trade-offs** is not bureaucratic paperwork. It shifts teams from "we think this design is secure" to **"we know which conditions the design depends on, how we verified them, what we traded off, and how we will act when conditions change."**

In secure design, critical assumptions need **scope, evidence, owners, triggers, and failure plans**. Trade-offs must be weighed on equal terms **without trading away mandatory security invariants**. ADRs preserve decision rationale and rejected options; assumption ledgers track living conditions; tests, release gates, and telemetry turn documents into operable controls.

Before approving an architecture, ask three questions:

1. **Which assumption, if false, turns this decision into a vulnerability?**
2. **What evidence and controls detect or contain impact when assumptions break?**
3. **Does the chosen option still protect trust boundaries under faults, rollbacks, scale, and future changes?**

Where answers stay vague, the right design review conclusion is never guessing—it is **explicitly recording unknowns, adding verification, defining blocking gates, and assigning accountability** before exposing the system to higher risk.
