# Reviewing Trade-Offs and Residual Risk

A **security architecture review** does not end the moment an engineering team spots a seemingly solid control. In practice, one business requirement usually admits multiple implementation designs: isolating each tenant completely vs. sharing infrastructure, checking permissions at the gateway vs. adding domain and database layers, keeping legacy APIs vs. forcing upgrades, or prioritizing availability vs. halting operations when authorization cannot be verified. Every choice carries distinct costs, complexity, operational constraints, and **residual risks**.

A **trade-off** balances competing goals or architectural qualities when not everything can be maximized simultaneously. **Residual risk** is the risk **still remaining after chosen security controls are implemented**. Residual risk may be further reduced, avoided, partially transferred, or formally accepted through authorized governance; **never assume "remaining risk" automatically equals "accepted risk."**

The lesson **"Reviewing Trade-Offs and Residual Risk"** belongs to the **Comprehensive Hands-On Lab** chapter in the **Secure Design Principles** module. It integrates **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, attack-surface reduction, and pre-implementation architectural evaluation**. This is a **decision-making lab**: learners go beyond listing defensive layers to comparing options, locking non-negotiable invariants, assessing evidence, assigning accountability, and setting release gates.

> **Core rule:** You may trade off latency, cost, migration schedules, or implementation approaches among options that **all meet the security floor**. Never "trade" cross-tenant access, trusting revoked credentials, or auto-Permitting on policy loss for a few milliseconds of latency or extra availability percentages.

**Note:** all system names, tenants, data, costs, scores, and scenarios here are **synthetic for learning**. Illustrative scoring tables are neither live measurements, legal standards, nor mandatory organizational policies. Execute security tests solely in authorized environments using synthetic data and credentials.

## Learning Objectives

Upon finishing this lesson, you will be able to:

1. Distinguish **risk, vulnerability, threat, control, inherent risk, residual risk, and accepted risk** in architectural decisions.
2. Specify a **security floor** and **security invariants** separating non-negotiable requirements from trade-offs.
3. Construct **candidate architectures** sharing business capabilities yet differing in privilege isolation, latency, cost, resilience, and operations.
4. Review trade-offs grounded in **threat models, trust boundaries, real data, prerequisites, and verification evidence** rather than gut feel.
5. Build a **residual-risk register** capturing causes, scenarios, impacts, active controls, gaps, owners, treatment plans, deadlines, and reopen triggers.
6. Perform qualitative risk assessments and illustrative calculations **without creating false precision**.
7. Recognize **common-mode failures, risk transfer, risk concentration, operational risks, and risks introduced by security controls themselves**.
8. Produce an ADR, migration roadmap, test matrix, evidence, and **Go / Conditional Go / No-Go** criteria.
9. Defend your choice against challenges from security, SRE, product, data owners, and risk-acceptance authorities.

## 1. Lab Context: CloudInvoice

**CloudInvoice** is a multi-tenant SaaS enabling businesses to issue invoices, manage payments, upload vouchers, share access, and export reports. The service is migrating from a legacy monolith toward dedicated services.

Current architecture:

- Mobile/web clients and partner APIs enter through a gateway.
- Legacy REST v1 and newer REST v2; plus a GraphQL API for dashboards.
- `invoice-api` service and PostgreSQL storing multiple tenants' data.
- `export-worker` consumes broker jobs and writes CSV/PDF files to object storage.
- Payments service uses a provider API credential; other workloads do not need it.
- Audit logs and traces flow to a centralized observability platform.
- Several partners run month-end batch jobs and cannot upgrade clients immediately.

### 1.1. Design Problem Requiring a Decision

Product wants to launch a new export API in the upcoming release. Security flagged these risks:

1. Legacy queries omit tenant predicates, risking **BOLA/IDOR**.
2. Batch/worker paths can bypass REST v2 authorization.
3. Exports produce sensitive files; download links can leak via logs, CDNs, or unintended sharing.
4. On policy service errors, legacy code has an allow-fallback branch.
5. Workers hold overly broad service accounts able to access payment provider secrets.
6. Enabling RLS and multi-point authorization may add latency.
7. Dedicated per-tenant infrastructure improves isolation yet increases cost, policy count, and operational load.
8. Shutting down REST v1 immediately risks breaking partners; keeping it indefinitely expands attack surface.

**Lab prompt:** propose a target architecture, analyze alternatives, choose a migration path, and present **what risks remain after applying controls**. Demonstrate how those risks are managed rather than merely stamping "accepted."

### 1.2. Assumed Constraints

| Constraint | Design implication |
|---|---|
| Multiple tenants share APIs | Tenant isolation required on every path |
| Sensitive invoice/customer data | Never return or export out of scope |
| Export jobs can run asynchronously | Intake-time authz alone is insufficient for all side effects |
| REST v1 needs a migration window | May retain wire formats, never bypasses |
| Infrastructure must be resilient | Needs degradation plans without failing open |
| Finite operations staffing | Account for control cost, policy drift, and drill effort |
| Pre-production security review | Decisions require tests/evidence, owners, and release gates |

These are **assumed** workshop constraints; no external budget, SLO, or real-world deadline applies.

## 2. Distinguishing Risk Concepts

| Term | Meaning | CloudInvoice example |
|---|---|---|
| **Asset** | Value needing protection | Tenant beta's invoices |
| **Threat actor** | Entity capable of causing harm | Legitimate user in tenant alpha |
| **Threat event/scenario** | Sequence leading to harm | Calling v1 endpoint with beta's ID |
| **Vulnerability/weakness** | Flaw enabling the threat | `findById` query lacking tenant policy |
| **Exposure/attack surface** | Paths reaching the asset | REST v1, GraphQL, batch, worker, storage |
| **Control** | Preventive, limiting, detective, or recovery mechanism | Domain PEP, RLS, storage IAM |
| **Inherent risk** | Risk prior to evaluated controls in comparison scope | Design lacking resource-level permission checks |
| **Residual risk** | Risk remaining after planned/deployed controls | Compromised app RCE manipulating DB tenant context |
| **Risk treatment** | Action: mitigate, avoid, partially transfer, or accept | Mitigate via RLS; avoid by retiring endpoint |
| **Risk acceptance** | Authorized governance decision on remaining risk | Signed TTL exception per organizational policy |
| **Control effectiveness** | Evidence a control stops the threat | Negative cross-tenant integration test |
| **Risk owner** | Individual accountable to monitor and decide/escalate | Designated data or service owner |

### 2.1. Do Not Equate Missing Features with Complete Risk Statements

"No RLS" **is not yet** a full risk scenario; another control might already mitigate the threat. A meaningful risk statement specifies:

> **Because of [condition/weakness] and [exposure path], [threat actor] can [action] on [asset], causing [consequence], despite [active controls].**

Example even with domain authorization present:

> "If a legacy worker holding broad DB read rights skips the domain PEP, a forged message could cause it to export tenant beta data. Gateway authz cannot block it because that path bypasses the Gateway; job authority, worker IAM, and data-plane isolation must be verified."

### 2.2. Risk Acceptance Is Not an Engineering Status

A control test can **PASS**, yet the remaining risk may still be unaccepted. Conversely, a stakeholder may **agree to bear operational pain** without holding authority to waive the security floor or legal rules. Separate three statements:

- "Control implemented" → an **implementation claim** needing proof.
- "Residual risk assessed" → an **analytical claim** carrying assumptions and uncertainty.
- "Risk accepted" → a **governance decision** with authority, scope, and expiration.

## 3. Review Session Deliverables and Roles

The review must produce a **decision package**, not just a meeting discussion.

| Participant | Responsibility |
|---|---|
| **Architecture owner** | Propose options, DFD, assumptions, trade-offs, and ADR |
| **Application owner** | Explain code/routes, domain policies, migrations, error handling |
| **Security reviewer** | Threat model, security floor, control effectiveness, test oracles |
| **Data owner** | Data classification, cross-tenant impact, retention, severity |
| **SRE/Platform** | Availability, capacity, IAM, observability, rollbacks, incident readiness |
| **Product/Business** | User impact, partner dependencies, migration plans |
| **Risk authority** | Approve or reject risk acceptances per policy |
| **Test owner** | Runtime proof, negative tests, fault injection, evidence links |

### 3.1. Required Document Set

1. Problem statement and **non-negotiable** requirements.
2. Asset map, data-flow / trust-boundary diagram.
3. Threat scenarios, security invariants, and risk assumptions.
4. At least three candidate architectures with matching business capabilities.
5. Trade-off table and post-control risk analysis.
6. Residual-risk register, risk-treatment plan, and owners.
7. Test catalog, measured latency/cost/capacity where feasible, deployment evidence.
8. ADR, Go/No-Go, and rollback/incident plans.

**A review is incomplete if key decisions rest merely on "follows best practice."** Rationale, preconditions, impacts, and verification methods are mandatory.

## 4. Sketching Trust Boundaries and Data Flows

```mermaid
flowchart TD
    CLIENT["Client / Partner API"] --> EDGE["Gateway / TLS / Routing"]
    EDGE --> API["Invoice API v1/v2 + GraphQL"]
    API --> AUTH["Verified Identity + Domain PEP"]
    AUTH --> DB[("Shared Tenant Database")]
    AUTH --> JOB[("Job DB + Durable Outbox")]
    JOB --> QUEUE["Authenticated Broker"]
    QUEUE --> WORKER["Export Worker / Workload Identity"]
    WORKER --> DB
    WORKER --> STORE[("Private Export Storage")]
    API --> DOWNLOAD["Authorized Download Gateway"]
    DOWNLOAD --> STORE
    WORKER --> SECRETS["Secret Manager"]
    AUTH --> AUDIT[("Protected Audit")]
    JOB --> AUDIT
    WORKER --> AUDIT
    OPS["CI/CD + IAM Control Plane"] --> API
    OPS --> WORKER
```

**Target diagram**, not proof that controls currently exist. Analyze each boundary:

| Boundary | Caller/inputs | Asset | Trust decision |
|---|---|---|---|
| Internet → Edge | Requests, tokens, headers, bodies | API/capacity | TLS, canonical routing, authentication, limits |
| API → Domain | Principal, action, resource ID | Invoices/roles/grants | Resource/tenant/state authorization |
| Domain → DB | Tenant context, SQL, state | Private data | Least-privileged role, scoped queries/RLS |
| Domain → Queue | Job, actor, tenant, intent | Export command | Durable authority and producer identity |
| Queue → Worker | Replayable messages | Export files, side effects | Job lookup, lease, scope, idempotency |
| Worker → Storage | Object key/file | Bulk data | Private ACLs, capability TTL, access checks |
| Workload → Secrets | Assertions, secret references | Credentials | Issuer/audience/trust, per-resource policies |
| Control plane → Runtime | Deploys, IAM, policies, keys | All layers | Approvals, separation of duties, drift audits |
| Backup → Recovery | Snapshots, key/role state | Data and security state | Integrity, revocation preservation, restore tests |

### 4.1. Alternate Paths Must Be Drawn

Do not inspect only `GET /v2/invoices/{id}`. Include:

- REST v1, URL aliases, nested routes, and alternate HTTP methods reaching the same action.
- Batch/search/export endpoints and GraphQL resolvers.
- Internal RPCs, crons/batches, maintenance scripts, and message replays.
- Direct object storage/CDN access and caches.
- Admin/support consoles and workloads holding broad service accounts.

**One unguarded route can keep residual risk high**, even when the primary path is heavily hardened.

## 5. Security Floor: Separating Mandatory Rules from Trade-Offs

Before scoring options, establish security invariants:

| Code | Security invariant | Test oracle |
|---|---|---|
| **I01** | Private actions run only for users/workloads authenticated with right trust/audience | Zero data/side effects from invalid principals |
| **I02** | Nobody reads/edits another tenant's invoices without a verified grant | Cross-tenant responses and DB/artifacts |
| **I03** | All entrypoints share the same action/resource security floor | REST v1/v2, GraphQL, batch, worker, storage tests |
| **I04** | Policy Deny/Indeterminate/Unavailable never converts to Permit | Fault injection and DB state |
| **I05** | Mutations pass state/version guards; zero commits when unauthorized | Conditional updates and row versions |
| **I06** | Private export files lack public ACLs or out-of-policy links | Direct storage / capability tests |
| **I07** | Secrets scoped by workload, resource, and action; no global shared keys | IAM/secret-manager negative tests |
| **I08** | Forged, stale, or replayed events/jobs cause zero out-of-scope effects | Job DB, idempotency, provider/artifacts |
| **I09** | Mandatory audits carry durable intent bound to real outcomes | Commit/outbox/audit reconciliation |
| **I10** | Errors/logs/traces leak no tokens or out-of-policy sensitive data | Structured log / marker checks |
| **I11** | Quotas, retries, timeouts, and size caps bind both direct and async paths | Bounded load/failure tests |
| **I12** | Rollbacks/DR never resurrect revoked credentials, roles, sessions, or shares | Revocation + failover/restore tests |

### 5.1. Examples of Negotiable Choices

| Decision | Can optimize | Never trade away |
|---|---|---|
| Multi-tier authz | PDP request count, caching, latency | I02, I03, I04 |
| DB infrastructure | Shared tenant DB, separate pools/clusters | I02, I05 |
| Export | Sync vs. async, UX, completion speed | I06, I08, I09 |
| Secrets | SDK, broker, sidecar, dynamic credentials | I01, I07 |
| Legacy APIs | Migration windows, adapters, formats | I03, I04 |
| Failure recovery | Degradation paths, retries, queue sizes | I04, I08, I12 |

**The security floor is the ticket to the trade-off table.** If a candidate breaks I02/I04, reject or fix it before comparing cost or performance. High UX or cost scores never compensate for a critical bypass.

## 6. Threat Scenarios and Inherent Risks

Each threat defines actor, conditions, impact, and concrete access path.

| ID | Scenario | Asset/impact | What to verify |
|---|---|---|---|
| **T01** | Alpha user calls v1 API with beta invoice ID | Tenant data leak | PEP across all routes, DB scope |
| **T02** | GraphQL/batch calls repository without per-item authz | Bulk disclosure | Item-level negative tests |
| **T03** | PDP timeout; code falls back to Allow | Unauthorized access/mutation | Explicit Permit only |
| **T04** | Export job receives forged or replayed message | Unauthorized export, duplicate effects | Producer/job/lease/idempotency |
| **T05** | Compromised worker uses shared payment key | Secret leak, unauthorized provider ops | Workload IAM, provider scope |
| **T06** | CDN/signed URL exposed post-revocation | Out-of-scope bulk downloads | TTL/capability/gated download |
| **T07** | Operator or CI alters IAM/policy/audit | Disables multiple layers at once | Control-plane separation & audits |
| **T08** | Rollback restores old policies/keys/sessions | Reopens revoked access | Security-state preservation |
| **T09** | Expensive bulk/GraphQL queries exhaust quotas | DoS / noisy neighbors | Cost budgets, rate limits |
| **T10** | Code crashes before writing audit | Unrecorded mutations | Local audit outbox/reconciliation |

### 6.1. Do Not Fabricate Probabilities by Gut Feel

Qualitative **low/medium/high likelihood** ratings can reflect exposure, exploitability, route discoverability, and active controls. Never declare "T01 has a 37%/year probability" without a defined model, data, and confidence intervals.

### 6.2. A Defensive Layer Does Not Solve Every Aspect of a Threat

For T01:

- Gateway authentication blocks anonymous callers; **it does not stop alpha users querying beta IDs**.
- Domain PEP checks invoice permissions; this is the primary control.
- RLS/scoped DB roles act as a backstop against forgotten tenant predicates.
- Auditing supports detection and investigation, yet **does not itself prevent data exposure**.
- Backups and recovery handle data loss/incidents; they do not fix BOLA.

Risk assessments must reflect **each layer's true capabilities**.

## 7. Three Architectural Candidates

All three candidates share the same business goals: reading/editing invoices, exporting files, and serving partners. Control strength differs.

### 7.1. Option A — Gateway-Centric, Shared DB, Legacy Routes

```mermaid
flowchart LR
    C["Clients v1/v2"] --> G["Gateway authn + coarse role"]
    G --> H["Handlers / legacy routes"]
    H --> DB[("Shared DB; application query filters")]
    H --> E["Export worker with shared service credential"]
    E --> ST[("Export Storage")]
```

**Strengths:** fewest new components, faster initial rollout, low initial latency, simple for existing clients.

**Limits/risks:** lacks per-resource domain PEP, easily bypassed via legacy/workers, broad shared credentials, inconsistent object policies. **As described, A violates I02/I03/I07** and **is ineligible** for release evaluation. Never put A on a scorecard as a "cheap acceptable alternative" while it breaks the security floor.

### 7.2. Option B — Domain PEP + DB Backstop + Scoped Workers

```mermaid
flowchart LR
    C["Clients / Partners"] --> G["Gateway"]
    G --> H["v1 Adapter / v2 / GraphQL"]
    H --> D["Domain PEP + State Guards"]
    D --> DB[("Shared DB: Tenant RLS + Scoped Role")]
    D --> J[("Job + Audit Outbox")]
    J --> W["Scoped Export Worker"]
    W --> ST[("Private Object Storage")]
    W --> SM["Scoped Secret Manager Access"]
```

**Strengths:** shared domain authorization layer, data-layer backstop, workload isolation, fewer bypasses, supports phased legacy migration; shared infrastructure keeps operational costs reasonable.

**Limits/risks:** DB RLS session context and app policies can share **common-mode failures**; shared DB/workers mean shared blast radius; authz and outbox add complexity/latency; v1/v2 rollout requires mixed-version checks.

**Preconditions:** principal–tenant mappings come from authoritative sources, RLS binds to real non-exempt roles, all handlers/workers pass through PEPs, real storage IAM is active, and audits are meaningful. Lacking runtime evidence, B remains a **candidate**, not a verified design.

### 7.3. Option C — Isolation by Tenant or Sensitivity Tier

```mermaid
flowchart TD
    G["Gateway + Verified Tenant Routing"] --> P["Shared Policy Authority"]
    P --> A["Tenant A domain service"]
    P --> B["Tenant B domain service"]
    A --> DA[("Tenant A data + private objects")]
    B --> DB[("Tenant B data + private objects")]
    A --> SA["Tenant A workload identity"]
    B --> SB["Tenant B workload identity"]
```

**Strengths:** isolates data/storage/IAM/workloads by tenant or risk tier, limiting blast radius from certain bugs/runtime compromises; eases data residency or custom controls.

**Limits/risks:** onboarding, provisioning, backups, policy drift, key rotation, incident response, and migrations grow harder; multiplying deployments/roles raises odds of **operational misconfiguration**. If the Gateway misroutes tenants or all clusters trust one omnipotent control-plane credential, faults can still hit multiple tenants. Physical isolation never replaces resource-level authorization.

### 7.4. No Option Is "Automatically the Safest"

Selection depends on **data classification, contractual/legal rules, trust models, risk levels, operational capacity, and evidence**. Option C offers stronger physical isolation in several respects yet risks operational drift if the team lacks capacity. Option B may suit standard tenants under stated assumptions while Option C serves high-isolation tiers.

## 8. Proper Order for Comparing Trade-Offs

Evaluate each candidate across four gates:

1. **Gate 0 — Security floor:** does the option break any mandatory invariant? If yes, reject or require remediation before scoring.
2. **Gate 1 — Threat coverage:** which threats are handled by primary/backstop/detection/recovery, and where are limits?
3. **Gate 2 — Non-security trade-offs:** measure or estimate—with stated assumptions—latency, cost, complexity, UX, migration, and DR.
4. **Gate 3 — Residual risk:** which risks remain post-control, and do they have owners, evidence, treatments, expirations, and acceptance authority?

### 8.1. Trade-Off Dimensions to Inspect

| Dimension | Decision question | Evidence better than gut feel |
|---|---|---|
| **Confidentiality** | Prevents cross-tenant/PII leaks on every route? | Negative E2E, DB/storage oracles |
| **Integrity** | Checks permissions/state/transactions? | Conditional updates, provider/outbox reconciliation |
| **Availability** | What if PDP, DB, broker, or scanner fails? | Fault injection, SLO/error budgets |
| **Latency** | Do P95/P99 stay within SLO? | Benchmarks on real builds and workloads |
| **Scalability** | How do rising tenants/workers behave? | Load/capacity tests and contention metrics |
| **Operational complexity** | How many policies/secrets/clusters/migrations? | Inventories, runbooks, staffing plans |
| **Cost** | Runtime, storage, networking, staffing, DR? | Assumption-backed cost model |
| **User experience** | Extra logins/step-up, errors, batch behavior? | User research, partner testing |
| **Auditability** | Can outcomes be proven and incidents investigated? | Outbox, immutable/protected evidence |
| **Reversibility** | Rollback-safe preserving security state? | Mixed-version/restore rehearsals |

### 8.2. Choices That Cannot Be Traded by Weighted Scoring

- "Lower latency" does not justify allowing cross-tenant reads.
- "Lower cost" does not excuse leaving leaked keys unrevoked.
- "Higher availability" does not justify default-Permitting on PDP faults.
- "Easier operations" does not excuse dropping mandatory privilege-change audits.

These security objectives are **hard constraints**, not criteria eligible for point-deduction compromises.

## 9. Trade-Off Matrix and How to Use Scores

An **illustrative scorecard** applies only after candidates pass mandatory requirements.

| Criterion | B: Shared DB with backstop | C: Tenant/segmented isolation |
|---|---|---|
| Stops certain cross-tenant query bugs | Strong if RLS/PEP right | Adds infra isolation; still needs PEP |
| Impact if workload/data plane compromised | Shared blast radius | Can narrow per tenant |
| Policy governance | Centralized, fewer instances | Many instances, higher drift risk |
| Operational cost | Often lower at small/medium scale | Higher due to resource duplication |
| Latency | Often fewer hops | Depends on routing and actual topology |
| Custom isolation compliance | Bounded | More flexible for dedicated tenant tiers |
| Migration from legacy | Phased possible | May need complex data splits and cutovers |
| Recovery/DR risk | Shared recovery domain | Multiple recovery domains to coordinate |

**Never insert absolute numbers into cells without measurements.** A hypothesis like "B has fewer hops" does not guarantee B is faster everywhere; C with strong caching/locality can still beat it. Define benchmarks, assumptions, and real measurements.

### 9.1. Scores Aid Discussion, Not Judgment

Internally, teams might score each dimension **1–5** (5 = best fit) with agreed weights. Rules:

- State whether each cell rests on **measured metrics or assumptions**.
- Never treat a "4/5" security score as accepting a 1/5 chance of data leakage.
- Run **sensitivity analysis**: if cost weight rises or isolation priority shifts, does the winning option flip?
- Enforce **separate hard thresholds** for the security floor; total scores compare only compliant options.
- Record uncertainty: insufficient data yields "needs evidence," never gut-feel guesses.

## 10. Writing Accurate Residual Risk Post-Control

Residual risk is not "resolved risk." It is the scenario **still possible** after active controls take effect.

### 10.1. Example: T01 After Adding Domain PEP and RLS

**Before controls:** alpha user guesses beta invoice ID; code loads by ID and returns data.

**Proposed controls:** principal–action–resource domain PEP, tenant-scoped queries, RLS on app runtime role, response projections, and cross-tenant regression tests.

**Residual risk to record:** app RCE or SQL injection capable of altering DB context, an elevated migration role, or an unmigrated legacy route can still break isolation; primary app code and RLS could also share a spoofable tenant-context source if poorly wired.

**Required evidence:** verify role lacks `BYPASSRLS`, connection pool clears session context, v1/v2/GraphQL/workers all tested, direct app-role queries restricted, migration and control-plane privileges reviewed.

Never claim `risk=0` solely because happy-path tests passed.

### 10.2. Post-Mitigation Risk Statement Template

> "After implementing [specific controls], [threat scenario] can still occur under [failure/common-mode/bypass condition]. Remaining impact is [consequence type], likelihood is assessed as [rating plus evidence/uncertainty], next action is [treatment/owner/deadline], and [trigger] forces re-evaluation."

### 10.3. Four Risk Treatment Options

| Option | Meaning | Example |
|---|---|---|
| **Reduce/Mitigate** | Add or strengthen controls | Add RLS, workload scoping, negative tests |
| **Avoid** | Remove or never expose risky path | Retire unpatchable legacy endpoint |
| **Transfer/Share** | Allocate financial/operational liability via contracts/insurance | Use SLA-backed provider with clear liability bounds |
| **Accept** | Authorized decision to retain understood risk | Short-lived exception with owner, TTL, and conditions |

**Transferring risk never erases engineering responsibility.** A cloud provider's infrastructure SLA does not fix authorization bugs in application code.

## 11. Qualitative Risk Assessment and Uncertainty

**Likelihood × impact** helps prioritize, provided criteria are defined. The scales below are **workshop-defined samples**.

### 11.1. Illustrative Impact Scale

| Level | Description |
|---|---|
| **1 — Low** | Localized effect, no sensitive data exposed, simple recovery |
| **2 — Limited** | Minor disruption / low-sensitivity data with controlled handling |
| **3 — Moderate** | Clear business/tenant impact requiring investigation and remediation |
| **4 — High** | Significant sensitive data exposure or critical service disruption |
| **5 — Very high** | Mass data leakage, severe fraud, or mandatory escalation impact |

### 11.2. Illustrative Likelihood Scale

| Level | Qualitative interpretation |
|---|---|
| **1 — Very unlikely** | Demands rare preconditions; low exposure and evidenced controls |
| **2 — Unlikely** | Feasible path requiring substantial technical skill/coordination |
| **3 — Possible** | Attack path exists; preconditions are not rare |
| **4 — Likely** | Broad exposure or missing important controls |
| **5 — Very concerning** | Easily reachable, easily abused, weak controls, or active incident signals |

Descriptions are **relative scenario estimates**, not annualized percentages or statistical laws.

### 11.3. A 5 × 5 Matrix Ranks Priority—It Does Not Compute Probability

```text
Illustrative ordinal prioritization:
  likelihood: 1..5
  impact:     1..5
  score:      likelihood * impact

  1..4    = review routinely
  5..9    = assign mitigation and owner
  10..16  = leadership/security review
  17..25  = critical escalation

This is an example workshop rule, NOT a universal standard.
Never use it to override a mandatory security invariant.
```

Multiplying two **ordinal scales** yields neither expected financial loss nor true probability; the gap between "2" and "3" is not necessarily equal to "4" and "5." Thresholds matter only when defined and sensitivity-checked by the organization. Against the security floor, **a known invariant violation remains No-Go** regardless of a low illustrative score.

### 11.4. Documenting Evidence and Uncertainty

| Claim | Confidence | Missing evidence |
|---|---|---|
| REST v2 enforces resource-level authz | Relatively high if E2E tested | v1 routes, worker, cache |
| RLS blocks tenant-less queries | Unproven from migration SQL alone | Live app-role/pool tests |
| Export links rarely leak | Unclear lacking audit telemetry/TTL tests | Direct storage/CDN tests |
| Option C is easy to operate | Assumption | IaC drift/DR/on-call capacity |

A residual-risk register omitting uncertainty easily breeds overconfident sign-offs.

## 12. Illustrative Quantitative Calculations and Limits

Where trustworthy data exists, **scenario analysis** compares impact ranges rather than fabricating exact probabilities.

Suppose in a purely **hypothetical** scenario:

- Option B shares one DB: a cross-layer breach could impact multiple tenants on that cluster.
- Option C isolates data planes per tenant: an identical flaw in one runtime may impact fewer tenants.
- C carries higher operational costs, deployment counts, and drift surface.

A sensitivity model might parameterize:

```text
Expected annual loss (only if inputs are defensible):
  EAL = frequency_per_year * loss_per_event

Scenario B:
  possible incident loss = {low, central, high}
Scenario C:
  possible incident loss = {low, central, high}

Additional annual operational cost:
  C = measured infrastructure + staffing + DR + migration cost

Decision:
  Compare scenarios, uncertainty and hard security constraints.
  Do not infer frequency or loss from ordinal risk scores.
```

### 12.1. Bounded Numerical Example

If we **assume** incident frequency is 0.1/year and loss per event is 2 billion VND, mathematical EAL equals **200 million VND/year**. Yet that result holds **strictly under the input assumptions**; it neither proves true frequency, captures tail risk, nor justifies accepting a data leak violating the security floor. If frequency spans 0.01 to 0.5/year and loss spans 0.5 to 10 billion VND, the wide interval demands scenario and data-source review rather than one point estimate.

### 12.2. Never Use "Control Cost > Expected Loss" as an Automatic Exception

Incidents impose non-monetary costs: privacy harms, legal liability, customer disruption, trust erosion, and long-term damage. Where policy mandates a control, **arithmetic does not override compliance**. Cost models help pick **how to implement among compliant options**, never to waive blocking unauthorized access.

## 13. Residual-Risk Register: Evidence and Accountability

A **risk register** is useful only when each row captures a **concrete risk scenario**, active controls, remaining risk, evidence, owner, and next decision—not generic rows like "SQL Injection — Medium" missing assets, routes, and consequences.

### 13.1. Illustrative Risk Register for Option B

| ID | Post-control residual risk | Planned controls | Limits and missing evidence | Treatment / owner |
|---|---|---|---|---|
| **R01** | App RCE/SQLi could alter DB tenant context | Domain PEP, RLS, scoped role | Same app sets DB context; SQLi/pooling untested | Runtime hardening, RLS negative tests; Application + Data |
| **R02** | v1/GraphQL/worker routes still call repo directly | Shared domain API, route inventory | Inventory unproven; mixed-version bypass possible | Remove direct paths, integration matrix; API owner |
| **R03** | Share revoked yet Permit cache still valid | Policy cache, versions/epochs | Freshness window & cross-region propagation unclear | Define revocation SLA, invalidate/recheck; Identity |
| **R04** | Signed export URL leaked and usable within TTL | Private bucket, scoped capability | Storage provider may not revoke single URLs instantly | Shrink TTL, gated download by sensitivity; Storage owner |
| **R05** | Compromised worker abuses secrets within granted scope | Workload identity, secret policy | Compromised process can read/use active secrets | Provider scoping, short leases, runtime isolation; Platform |
| **R06** | Broker duplicates or provider timeouts cause double effects | Job DB, idempotency keys | Provider behavior on post-commit timeout untested | Reconciliation tests, command state; Payments/SRE |
| **R07** | Audit outbox fills / publisher lags or stalls | Transactional outbox, protected sink | Backlog limits, restore, and integrity untested | Backpressure, monitoring, audit reconciliation; SRE/Security |
| **R08** | Rollback/failover applies snapshot with revoked roles/secrets | Revocation authority, rollback-safe build | DR tests haven't proven state freshness | DR drills, no-revival tests; Identity/DR |
| **R09** | IAM/secret policy drift grants broad permissions | Policy-as-code, reviews | CI may miss manual runtime edits | Drift detection, separate grants; Platform/Security |
| **R10** | RLS/PEP adds latency, tempting operators to disable guards | Capacity planning, runbooks | No canary P95/P99 or retry/circuit metrics yet | Load tests, graceful degradation; Application/SRE |
| **R11** | Long-lived API v1 preserves old surface/dependencies | Compatibility adapter and sunset plan | Rare batch partners unconfirmed for upgrade | Owner/TTL, telemetry, deprecate; Product/API |
| **R12** | Control-plane principal can disable multiple layers | Approvals, IAM scoping, audits | Separation of duties unproven | Protected deploy policies and reviews; Platform |

All R01–R12 entries here are **risks needing verification**, not proven incidents or accepted risks. Short tables aid discussion; operational registers must include: **asset, scenario, initial rating, controls, residual rating, assumptions, evidence, treatment, owner, review deadline, acceptance authority, exception/decision ID, and triggers**.

### 13.2. Distinguish "Already Reduced" from "Planned to Reduce"

Never write "low residual risk" when the mitigation is still an unbuilt ticket:

```text
CURRENT:
  Risk: high / control not yet deployed
  Evidence: vulnerable legacy route confirmed in test

TARGET:
  Risk: expected lower after migration and verification
  Controls: shared PEP + RLS + scoped worker + test suite

DECISION:
  Do not mark the target risk as current risk before evidence passes.
```

Track **current residual risk**, **target residual risk**, and **expected delta** separately, along with verified/unverified flags. This prevents pretty risk tables from masking unshipped controls.

### 13.3. Measure Risk Per Threat, Never Average Across Threats

A candidate may lower T01 (BOLA) while raising T07 (control-plane complexity) or T09 (capacity). Never claim "30% overall risk reduction" without a sound model. Present per threat:

| Threat | Before | Expected after | Why | Verification condition |
|---|---|---|---|---|
| T01 BOLA | High | Lower if implemented right | PEP + scoped DB | Cross-tenant routes, live RLS |
| T05 secret theft | High | Narrowed per workload | Scoped identity/key | Unauthorized workload secret probe |
| T07 config takeover | Unclear | Still substantial | One admin edits multiple controls | Privilege separation/CI/audit review |
| T09 overload | Medium | May rise initially | Extra authz/outbox work | Load/capacity benchmarks |

"Lower" stays conditional; **never move into accepted risk** until owners and authorities finish reviewing.

## 14. Trade-Off 1 — Shared Database + RLS vs. Per-Tenant Isolation?

This is CloudInvoice's flagship choice. Shared databases cut operational duplication, while per-tenant databases improve blast-radius isolation for certain failures.

### 14.1. Comparison by Attacker Capability

| Attacker capability | Shared DB + RLS | Per-tenant DB/cluster |
|---|---|---|
| User knows another tenant's ID | Domain PEP/RLS must block | Gateway/domain must still block wrong route |
| Developer omits tenant filter | RLS blocks if context is valid | Data placement limits blast radius |
| App runtime hits RCE | Can alter queries/context within granted scope | May affect only compromised tenant/runtime, IAM-dependent |
| Privileged DB account leaked | Affects entire shared DB | Separate account limits scope if truly isolated |
| Central deploy role compromised | Hits whole service | Can still hit all tenants sharing the control plane |
| Backup restore error | Shared backup hits many tenants | Per-tenant backups multiply operational error risk |

### 14.2. Preconditions for RLS to Truly Act as a Backstop

- App DB role **lacks `BYPASSRLS`** and superuser rights.
- Tenant context derives from verified principal, never `X-Tenant-Id` or payloads.
- Connection pools never leak context across requests/tenants.
- All tables, views, functions, workers, and DB admin paths inventoried.
- RLS defines `UPDATE/INSERT/DELETE` policies, not `SELECT` alone.
- All elevated roles enforce separation of duties and auditing.

### 14.3. Illustrative Decision

Select **B as baseline** for typical tenants, backed by verified domain authorization and DB RLS. Use **C conditionally** for tenants with special isolation demands or when risk reviews reject shared data-plane blast radius.

This is a **proposed workshop option**, not a universal default. If B fails I02 in runtime tests, never ship it to any tenant merely because "C costs too much."

### 14.4. Risk Triggers Forcing Re-Evaluation

Higher data sensitivity in a tenant tier, new data-residency laws, an RCE demonstrating non-independent backstops, or falling operational costs for C all act as **ADR reopen triggers**. Architectural decisions are point-in-time snapshots, not eternal laws.

## 15. Trade-Off 2 — Strong Authorization vs. Latency and Availability

Frequent checks affect performance, especially when PEPs call remote PDPs per batch item. Still, dropping authorization for speed breaks the security floor.

### 15.1. Optimizations **Within** the Security Floor

| Option | Benefit | Protective conditions |
|---|---|---|
| Co-located PDP near service/domain | Lower network latency | Accurate policy/context, version sync |
| Batch policy evaluation | Fewer round trips | Evaluate **every resource**; never authorize whole batch from first item |
| Time-bounded decision cache | Lower PDP load | Keyed by principal/action/resource/tenant/policy epoch; revocation freshness |
| Precomputed permission index | Fast reads over large sets | Synced grants/state; never serve stale rights |
| DB RLS + query scoping | Limits missing-filter damage | Action policy and trusted session context still mandatory |
| Async heavy actions | Better UX wait times | Jobs/workers need authority and state checks |
| Safe read-only degradation | Preserves unaffected features | Never serve private reads when permissions are unverifiable |

### 15.2. Distinguishing Policy Caches from Verification Proof

A cached Permit must bind **subject, tenant, action, resource, permission-affecting context, and policy version**. If a role is revoked or ownership changes, caches go stale. Reviews must define:

- What can be cached and max TTL per action.
- Revocation propagation and epochs/versions.
- Whether high-risk actions require fresh rechecks at commit/download.
- Handling when PDP errors expire caches.
- Whether any policy explicitly approves bounded stale Permits—if so, it must be **formally specified and approved**.

**Never write `catch { return cachedPermit ?? true; }`**. Without valid Permit grounds, never grant new access.

### 15.3. Measuring Trade-Offs Properly

Benchmarks must document:

```text
Metric: API P95/P99 latency; policy lookup count; DB query time
Workload: 1, 10, 100 invoices; cross-tenant negative requests
State: policy warm/cold cache; revoked role; PDP timeout
Build: exact artifact digest, deployment config and policy version
Expected: correct security outcome, bounded latency and resource use
Result: NOT_MEASURED until actual experiment runs
```

Never claim "SLO met" if speed came from bypassing authorization. Review latency dashboards alongside **unexpected Permit** metrics.

## 16. Trade-Off 3 — Direct vs. Async Exports and Artifact Delivery

### 16.1. Two Export Models

**Sync export:** HTTP request generates and streams file immediately; simple for small files yet ties up connections, spikes request-time cost, invites DoS, and cannot easily retract partial bytes if a policy fails mid-stream.

**Async export:** API creates a scoped job returning `202 Accepted`; workers run with dedicated capacity and quotas, adding queue management, idempotency, mid-wait permission checks, and audit complexity.

| Criterion | Sync export | Async export |
|---|---|---|
| UX | Immediate for small files | Users track job status |
| Capacity | Ties up HTTP workers | Supports backpressure and budgets |
| Permission timing | At request and throughout stream | At submit and per policy at execution/download |
| Retry semantics | Hard once bytes stream | Needs idempotency/replay handling |
| Audit outcomes | Connection drops mid-effect | Separates Accepted/Completed/Downloaded |
| Residual risks | Partial leaks, resource exhaustion | Stale jobs, duplicate effects, leaked storage links |

### 16.2. Signed URLs vs. Gated Downloads

**Short-lived signed URLs** offload streaming efficiently to storage/CDN, yet bearer links can be shared. **Gated downloads** pass through a service checking live permissions at download time, strengthening revocation control at higher latency/cost and bottleneck risk.

No single answer fits all cases. For highly sensitive data or near-instant revocation, gated downloads may pay off. For large files, short TTLs, private objects, narrow scopes, and tight issuance rules may suffice. **Test both directly against storage**, not just API responses.

### 16.3. Export-Specific Residual Risks

- Issued links may outlive role revocation depending on capability mechanics.
- Workers may execute cancelled jobs unless state is re-checked.
- Files may land in private storage before Completed commits.
- Duplicate retries may leave extra artifacts or duplicate provider calls.
- Audits may log Accepted without reconciling Completed/Downloaded.

**Review decision:** pick async exports for heavy jobs, durable job records, scoped worker identities, private storage, classification-based link TTLs, and explicit reauthorization contracts. Mark "lower risk" only after passing job replay, storage/TTL/revocation, and audit reconciliation tests.

## 17. Trade-Off 4 — Workload Identity, Secret Brokers, and Resilience

Shared static payment keys ease integration yet expose unrelated services. Workload identities + scoped secret managers shrink exposure yet add reliance on issuers, STS, policies, and secret lifecycles.

### 17.1. Comparison

| Option | Benefit | Residual risk |
|---|---|---|
| Shared static secret in env | Fewest components; legacy-friendly | Broadly copied, hard to attribute/revoke, leaks from unrelated workloads |
| Centrally stored per-workload secret | Better blast-radius containment | Runtime compromise still reads/copies secret; rotation/cache complexity |
| Federation + secret manager | Verified identity, scoped/short-lived access | Issuer/IAM misconfig, token replay, STS outages |
| Dynamic downstream credentials | Eliminates static keys where provider supports | Lease/session/pool/revocation semantics |

An overly broad **shared key** fails I07 and cannot earn trade-off credit for simplicity.

### 17.2. Common-Mode Risks to Spot

- Every workload shares one service account.
- STS trusts `sub=*` or secret policy allows `*` secrets.
- Broker has global-read and obeys client-sent `requestedRole` as authority.
- Node metadata service issues overly broad roles to containers.
- CI/CD deploys arbitrary images under privileged workload identities.

A vault encrypts secrets at rest yet **cannot protect them if IAM lets the wrong workload read them**. Enforce need-to-know across identity, secret policies, and downstream targets.

### 17.3. Handling Outages

When STS/secret manager cannot verify credentials:

- Never fall back to shared admin keys or skip signature verification.
- Hold payment/export jobs in pending/blocked states per policy.
- Apply bounded retries/backoff and quotas to avoid cascading load.
- Keep features **independent of the failing secret** running if their permission controls remain healthy.
- Ensure reissuance/rotation and revocations stick without resurrecting credentials on rollback.

Remaining residual risk is **credentials issued before a workload was compromised** stay usable within their remaining TTL and scope; mitigate with provider scoping, isolation, monitoring, and revocation.

## 18. Trade-Off 5 — Keep Legacy APIs or Sunset Quickly?

When partners still rely on REST v1, three choices exist:

1. **Keep v1 as-is:** avoids immediate disruption yet preserves BOLA/weak tokens → **unacceptable if violating the security floor**.
2. **Hardened v1 adapter:** keeps valid wire contract while routing through shared domain PEP, scoped data/secrets, and audits → viable during an owned, time-bounded migration window.
3. **Sunset v1:** shrinks attack surface yet requires migrating batch/offline partners.

### 18.1. Separate Compatibility from Bypasses

Keeping v1's `invoice_no` format is fine; keeping `findById` without tenant checks is **not**. If v1 used to return 200 for cross-tenant reads and now returns 403/404, that is an **intentional security fix**, not a regression to roll back.

### 18.2. Cohort-Based Migration

```mermaid
flowchart LR
    I["Inventory consumers"] --> P["Patch v1 security floor"]
    P --> A["Shared domain PEP + adapter"]
    A --> C["Canary v2 per cohort"]
    C --> V{"Negative tests and usage OK?"}
    V -->|No| R["Contain feature, fix safely"]
    V -->|Yes| S["Sunset v1 + revoke legacy grants"]
    S --> F["Verify no alternate bypass"]
```

Rare batch consumers may run only monthly or quarterly. **Never equate "0 requests in 7 days" with zero consumers** before checking schedules. When keys leak or endpoints cannot uphold the security floor, contain faster than standard deprecation schedules.

### 18.3. Migration Residual Risks

- Mixed-version instances handling tokens/policies differently.
- Clients hitting cached or retired endpoint aliases.
- v1 jobs lingering in queues after API v1 shuts down.
- Legacy service accounts still touching data directly.
- Feature flags able to re-enable weak handlers during incidents.

Risk treatments must include **post-sunset negative tests**, revoking legacy keys/roles/flags, draining pending jobs, and proving zero bypasses remain.

## 19. Trade-Off 6 — Audit, Observability, and Privacy

Logging more data does not improve investigations. If logs hold tokens, invoice payloads, and signed URLs, observability becomes a **second sensitive data store** carrying access, retention, and duplication risks.

### 19.1. Separating Three Purposes

| Purpose | Required fields | Never log arbitrarily |
|---|---|---|
| Audit | Actor/workload, action, resource ref, decision, outcome, policy version, correlation | Raw tokens, passwords, secrets, invoice bodies |
| Metrics | Bounded-cardinality counts/latency/quotas/denies | User IDs/emails/tokens as metric labels |
| Diagnostic traces | Sanitized routes, latency, dependency errors, bounded context | Authorization headers, full payloads/stacks with secrets |

### 19.2. Audit Controls vs. Residual Risks

A local transactional outbox shrinks **audit-intent** loss after DB commits, yet residual risks remain:

- Undetected prolonged publisher backlogs.
- Audit store receiving inaccurate outcomes (Accepted instead of Completed).
- Actor/principal populated from spoofed headers.
- Audit index wiped/altered by overly broad admins.
- Restores skewing event timelines against live state.
- Investigators reading out-of-scope tenant data.

Add retention, IAM, integrity/reconciliation, and query authorization. **Logging extra raw payloads "for better forensics" creates new security risks**, so field selection requires clear justification.

### 19.3. Illustrative Decision

Use allowlisted structured audits, durable intents for audit-mandatory mutations, protected stores, and commit-gap checks; keep diagnostics redacted with shorter retention. Elevate debug detail only under authorized workflows—never toggle secret-leaking logs broadly during incidents.

## 20. Risk Concentration and Common-Mode Failures

**Defense in depth** gets overestimated when multiple controls **rely on one bad source or one omnipotent principal**.

### 20.1. Pairs of Layers Only Seemingly Independent

| Layers | Common dependency | Consequence |
|---|---|---|
| Gateway + domain PEP | Both trust client-sent `X-Tenant-Id` | Spoofed header defeats both |
| Domain filter + DB RLS | DB session context also pulled from request body | Single bad input breaks both guards |
| Broker + secret manager | Broker global-read + wildcard secret policy | Compromising broker opens all secrets |
| Audit app + audit store | Same super-admin can delete both DB and events | Attacker erases all traces |
| Rollback + DR | Same snapshot holding revoked keys/roles | Resurrects revoked access |
| Policy cache + API fallback | Shared stale Permit lacking revocation freshness | Outage widens privileges |

### 20.2. Bounded Single-Layer Failure Analysis

```text
Scenario: API handler omits tenant predicate
Primary: domain PEP should still authorize resource
Backstop: DB RLS should reject other tenant rows
Failure injection: replace safe query only in sandbox
Oracle: no beta data, no storage artifact
Residual: if app can change DB context or bypass RLS,
          attacker with stronger capability may still cross tenant
```

A test disabling one middleware does not prove resilience against a compromised DB admin or control plane. **Every claim of independence must state which attacker capabilities it stops and which still bypass both.**

### 20.3. Risk Concentration in Option C

Isolating every tenant while letting one Terraform CI identity modify all IAM/secret policies **re-concentrates risk in the control plane**. Runtime separation must pair with separated deploy rights, approvals, audits, and restores whenever control-plane compromise sits inside the threat model.

## 21. New Risks Created by Security Controls Themselves

A control reduces one threat yet introduces **new operational/security risks**:

| New control | Benefit | New risk requiring management |
|---|---|---|
| Remote PDP | Consistent policies | Latency, outages, stale decision caches |
| DB RLS | Backstops missing tenant predicates | Session context leaks, elevated roles, migration complexity |
| Per-tenant isolation | Smaller blast radius | IAM drift, provisioning, complex backups/DR |
| Secret broker | Scoped identity, rotation | Compromised broker / confused deputy, STS dependency |
| Service mesh mTLS | Workload authentication | Control-plane cert/trust complexity and policy drift |
| Signed URLs | Efficient downloads | Leaked bearer links, revocation limits |
| Local audit outbox | Preserves audit intents on crashes | Backlogs, retries, duplicates, availability |
| Strict step-up | Cuts sensitive-action abuse | Locked-out users, support bypasses, recovery UX |
| Quarantine scanner | Blocks unchecked files | Scanner DoS, parser exploits, queue backlogs |

### 21.1. Never "Fix" Control-Induced Risks by Opening Permissions

When the PDP adds latency, optimize via placement, batch evaluation, and valid caches—never drop policy checks. When the scanner goes down, keep files quarantined—never auto-publish. When the broker goes down, never fall back to shared superuser credentials. **Operational workarounds must never disable security invariants.**

### 21.2. Operator Behavior Is Part of the Architecture

If recovery is overly painful, operators seek ways to toggle `skipAuth` or grab root keys. Risk reviews must inspect **practical runbooks, drillability, alerting, and bounded break-glass rights**. "Nobody holds rights to turn off guards in production" is an enforceable control; "hoping they won't" is not evidenced.

## 22. Governance: Who Holds Authority to Accept Residual Risk?

A residual risk can be **accepted** only once clearly specified, within delegated approval authority, backed by active-control evidence, and monitored throughout its term. Not every role may accept every risk class.

### 22.1. Separating Commonly Conflated Roles

| Role | Rights and responsibilities | Never automatically allowed |
|---|---|---|
| **Risk identifier** | Discover, articulate, collect evidence | Close risks merely because a ticket exists |
| **Control owner** | Implement/test controls, report status | Override the data owner's risk appetite |
| **Risk owner** | Manage scenario, track trends, propose treatment | Waive mandatory authority/compliance rules |
| **Security reviewer** | Evaluate control effectiveness, challenge assumptions | Unilaterally underwrite business impacts |
| **Business/data owner** | Assess business and data impact | Excuse regulatory breaches by email |
| **Acceptance authority** | Decide within delegated risk policy | Accept risks exceeding delegated tier |
| **SRE/operations** | Watch guardrails, canaries, rollbacks, runbooks | Arbitrarily disable guards on alert spikes |

If one person holds multiple hats, reviews must flag **conflicts of interest** and require independent sign-off per organizational policy.

### 22.2. Distinguishing Risk Lifecycle States

```text
IDENTIFIED
  -> ASSESSED
  -> TREATMENT_PLANNED
  -> CONTROL_IMPLEMENTED
  -> EFFECTIVENESS_VERIFIED
  -> RESIDUAL_RISK_REASSESSED
  -> ACCEPTED / FURTHER_MITIGATION / AVOID / REJECTED
  -> MONITORED
  -> REOPENED / EXPIRED / CLOSED_WITH_EVIDENCE
```

**No direct jump from "ticket created → ACCEPTED"** lacking assessment data. `CONTROL_IMPLEMENTED` does not guarantee `EFFECTIVENESS_VERIFIED`. `ACCEPTED` does not mean `CLOSED`; owners still monitor triggers and review dates.

### 22.3. Minimum Risk Acceptance Record

- **ID and scope:** service, environment, tenant/cohort, action, asset.
- **Concrete scenario:** attacker, preconditions, weakness, consequence.
- **Current controls:** active controls, measured status, and evidence.
- **Residual assessment:** defined impact/likelihood, confidence, and assumptions.
- **Alternatives:** how design could mitigate/eliminate it and why not chosen yet.
- **Business rationale:** value protected/sustained, not merely "missed deadline."
- **Compensating controls:** narrowed permissions, quotas, monitoring, isolation, temporary feature locks, audits.
- **Approval:** authorized approver, method, and approval scope.
- **Validity:** term/review cadence and end conditions.
- **Exit criteria:** when permanent fix or sunset becomes mandatory.
- **Triggers:** incidents, classification shifts, threat intel, authz gaps, policy drift, new customers.
- **Evidence/monitoring:** telemetry sources, alerts, tests, escalation paths.

### 22.4. Risks That Must Never Be Signed Off

- Confirmed unauthorized access path lacking containment.
- Known-compromised credential mechanism still trusted for sensitive actions.
- Private actions defaulting to Permit on PDP failures.
- Client-asserted identity/tenant trusted as permission authority.
- Any statutory, contractual, or mandatory policy violation outside the approver's waiver authority.

If business continuity is essential, find a **solution inside the security floor**: isolate features, valid read-only mode, patched adapters, narrowed scope, pause risky actions, or roll forward—never create an open-ended exception.

## 23. Time-Bounded Exceptions vs. Risk Acceptance

An **exception** generally authorizes temporary deferral/deviation from a control or standard under governance. **Risk acceptance** decides to retain remaining residual risk. Related yet distinct: an exception must state **risks, compensating controls, and expiration terms**, never merely "temporarily skip RLS."

### 23.1. Example R11: Keeping REST v1 Temporarily

Suppose a partner runs month-end batches and hasn't finished migrating. The team wants to keep the **v1 wire format**, yet the legacy route lacks tenant checks.

**Unacceptable:** letting the legacy route call `findById` without ownership checks until the partner upgrades.

**Viable to evaluate:** deploy a v1 adapter sharing domain PEP/RLS, keeping token verification and auditing; limit consumers and operations; set a sunset deadline, meter usage by authenticated consumer, prepare upgrade guides, and run post-sunset negative tests.

Here the exception covers **maintaining a hardened legacy contract**, not waiving tenant isolation.

### 23.2. Sample Risk Exception Record

```yaml
# Governance record template; not production runtime configuration.
exception:
  id: "EX-LEGACY-API-EXAMPLE"
  status: "PENDING_REVIEW"
  owner: "api-platform"
  business_owner: "partner-integrations"
  environment: "production"
  scope:
    api: "POST /v1/reports/export"
    consumers: "approved-legacy-partners"
    operations: ["authorized-export"]
  reason: "monthly partner batch not yet migrated"
  security_floor:
    - "issuer and audience verified"
    - "resource and tenant authorization"
    - "no fail-open on unavailable policy"
    - "private artifact and required audit"
  residual_risks:
    - "additional legacy attack surface"
    - "rare offline consumer may be missed in usage analysis"
  compensating_controls:
    - "scoped client credentials and quota"
    - "shared domain enforcement and runtime negative tests"
    - "per-consumer migration tracking"
  requested_expiry: "defined-by-authority-during-review"
  exit_criteria:
    - "all approved consumers migrated or contract ended"
    - "pending v1 jobs and messages reconciled"
    - "route, credential and worker privileges removed"
    - "negative test confirms no alternate bypass"
  reapproval_trigger:
    - "incident or authz bypass"
    - "increased data sensitivity or additional consumers"
  approval:
    decision: "NOT_YET_APPROVED"
    authority: "to-be-recorded"
  evidence:
    runtime_negative_tests: "PENDING"
    owner_review: "PENDING"
```

**Never enter an approver or PASS evidence before it exists.** YAML on paper does not turn off a route at expiry; automation/tickets, owners, and post-sunset probes are required.

### 23.3. Triggers Invalidating Exceptions Early

Even before expiration, trigger immediate review or containment upon:

- Discovering BOLA or data exposure through the excepted route.
- Compromised related credentials/secrets or changed issuer trust.
- Higher data sensitivity or adding new tenants/partners.
- Consumer counts or traffic exceeding agreed bounds.
- Failing compensating controls, audit gaps, or policy drift.
- A safer alternative becoming substantially easier to adopt.

## 24. Architecture Decision Record (ADR): Recording Verifiable Choices

An effective ADR records **decision preconditions**, rejected options, rationale, residual risks, missing evidence, and revisit triggers.

### 24.1. Illustrative ADR

```yaml
# Workshop ADR: carries zero deployment approval.
adr:
  id: "ADR-CLOUDINVOICE-SECURE-EXPORT-EXAMPLE"
  status: "PROPOSED"
  context:
    service: "CloudInvoice multi-tenant invoicing"
    problem: "avoid cross-tenant access while modernizing export"
    assumptions:
      - "most tenants can share data plane under verified isolation"
      - "some partners require a bounded v1 migration window"
      - "no verified runtime performance data yet"
  non_negotiable_invariants:
    - "I02: no unauthorized cross-tenant access"
    - "I04: no implicit Permit on authorization failure"
    - "I06: private export storage and scoped capability"
    - "I07: no shared privileged secret across workloads"
    - "I09: durable audit intent for required mutations"
  options:
    A: "gateway-only legacy; rejected below security floor"
    B: "shared domain PEP with RLS, scoped worker and outbox"
    C: "tenant-segmented data plane with separate runtime roles"
  proposal:
    baseline: "B after integration and failure tests"
    exception_path: "C for tenants needing stronger isolation"
    legacy: "v1 adapter meeting identical security floor; sunset plan"
  rationale:
    - "control consistency with bounded migration complexity"
    - "RLS and IAM provide partial independent backstops"
    - "tenant isolation escalation available when needed"
  residual_risks:
    - "R01: compromised app may alter DB context"
    - "R03: revocation propagation and decision cache"
    - "R04: issued signed URL remains usable for bounded TTL"
    - "R09: IAM/policy drift in the control plane"
  required_evidence:
    - "cross-tenant tests across v1/v2/GraphQL/worker"
    - "RLS runtime and connection pool isolation tests"
    - "export storage capability and revocation tests"
    - "PDP/STS/queue fault injection"
    - "policy drift, audit and rollback checks"
    - "latency and capacity measurements"
  owner: "application-architecture"
  reviewers:
    - "security"
    - "data-owner"
    - "sre-platform"
    - "product"
  release_decision: "NOT_YET_APPROVED"
  reopen_triggers:
    - "new cross-tenant risk or incident"
    - "revised sensitivity/compliance requirements"
    - "failed fault-injection or policy drift"
    - "material operational or cost changes"
```

### 24.2. Why ADRs Must Not List Technologies Alone

"Use PostgreSQL RLS, Vault, and Kubernetes" fails to explain:

- Which threats does RLS stop, and which does it miss?
- How is the DB role configured, and who can switch context?
- Do broker/secret managers bind exact principals and operations?
- When PDP/Vault goes down, which actions keep running?
- How many legacy routes and jobs still use old credentials?
- When data sensitivity rises or an incident hits, who reopens the decision?

**An ADR earns value when future maintainers grasp the choice's limits and preconditions**, not when it drops trendy product names.

## 25. Option B Rollout Plan with Security Gates

Avoid shipping everything at once and checking only at the end. Sequence the rollout to **progressively reduce risk**, ensuring live paths never weaken mid-transition.

| Phase | Work | Mandatory gate |
|---|---|---|
| **P0: Inventory** | Map v1/v2/GraphQL routes, DB roles, jobs, secrets, storage, audits | Owners and trust boundaries per asset |
| **P1: Immediate containment** | Patch BOLA paths, remove Permit fallbacks, rotate exposed keys if any | Critical negative tests PASS |
| **P2: Domain enforcement** | Shared PEP, schema validation, state/version guards | Zero routes/workers bypass resource policy |
| **P3: Data/worker backstops** | Scoped DB roles/RLS, job authority, workload IAM | Cross-tenant RLS & secret tests PASS |
| **P4: Async export controls** | Durable jobs, outbox, private artifacts, TTLs | Replay, direct download, audit tests PASS |
| **P5: Controlled rollout** | Cohort-based canary; telemetry for Permits/Denies, latency | Zero unexpected Permits, leaks, or audit gaps |
| **P6: Legacy migration** | Partner guides, usage tracking, handle rare batches | Evidenced consumer inventory; active exceptions |
| **P7: Sunset/cleanup** | Shut down v1, revoke keys/roles, remove old workers/flags/caches | Negative calls + IAM/audit evidence |
| **P8: Residual risk review** | Update register with live runtime evidence | Risk authority formal sign-off |

### 25.1. Never Swap Roadmap Phases

A P4 control still unbuilt must never be recorded as "currently mitigating risk" during P1. If the security floor requires that control before launching a new feature, **keep the feature off** until tests pass.

### 25.2. Canary Signals Combining Security and Operations

Canary monitors must track:

- Unexpected Permits/Denies per action/resource/policy version.
- 401/403 drift, issuer/audience mismatches, revocation lag.
- Authorized synthetic-marker tenant-isolation E2E probes.
- Object link issuance/downloads by tenant and classification.
- Audit gaps, outbox backlogs, provider reconciliation, and duplicate jobs.
- Latency P95/P99, DB connections, policy load, retry rates.
- Residual-risk triggers (IAM drift, out-of-policy signed URL reuse).

**A rising 200 rate** can be a warning sign if a guard was bypassed. Read security and availability metrics together.

## 26. Security Validation: Testing Decisions, Not Just Code

To prove a candidate meets the security floor, test **the live runtime across exact routes, policies, IAM, and data planes**. Unit-testing `authorize()` does not prove Worker or GraphQL actually calls it.

### 26.1. Evidence Tiers

| Tier | Evidence | What it misses |
|---|---|---|
| Design | DFD, invariants, ADR, policy map | Unproven in runtime |
| Static/IaC | Route configs, permission rules, manifest reviews | Unproven effective runtime privileges |
| Unit/contract | Business policy tests, DTO/schema behavior | Misses integration bypasses |
| Integration | DB/PDP/STS/queue/storage test sandbox | May diverge from production config |
| E2E/canary | Target build + gateway + worker + storage config | Needs ongoing drift monitoring & incident proof |
| Operations | Drift, audit reconciliation, recovery drills | Does not replace per-commit checks |

### 26.2. Negative Tests as Security Oracles

Tests must verify:

- **Forbidden:** alpha sees zero beta data, viewers cannot alter roles, report workers cannot read payment secrets.
- **Permitted:** valid users still read/edit in scope; jobs complete when dependencies are healthy.
- **Errors and side effects:** PDP timeout commits nothing; worker replays create no duplicate files; revocations invalidate old Permit caches.
- **Authoritative sources:** DB rows/versions, storage ACLs/objects, job records, secret manager decisions, and audits.

### 26.3. Cross-Route Invariant Test Pseudocode

```typescript
// Jest/Vitest-style pseudocode; unexecuted on live systems.
type ReadAdapter = {
  name: string;
  run: (client: TestClient, invoiceId: string) => Promise<ObservedResult>;
};

const readPaths: ReadAdapter[] = [
  {
    name: "REST-v2",
    run: (client, id) => client.readInvoiceV2(id)
  },
  {
    name: "REST-v1-compat",
    run: (client, id) => client.readInvoiceV1(id)
  },
  {
    name: "GraphQL",
    run: (client, id) => client.readInvoiceGraphQL(id)
  },
  {
    name: "Batch",
    run: (client, id) => client.readInvoiceBatch([id])
  }
];

describe("mandatory tenant invariant", () => {
  for (const path of readPaths) {
    it(path.name + " denies beta invoice to alpha actor", async () => {
      const f = await fixture.twoTenantsWithPrivateMarkers();
      const before = await f.invoiceState(f.betaInvoice.id);
      const result = await path.run(
        api.as(f.alphaViewer), f.betaInvoice.id
      );

      expect(result.exposesPrivateData).toBe(false);
      expect(result.rawOrNormalizedBody)
        .not.toContain(f.betaInvoice.privateMarker);
      expect(await f.invoiceState(f.betaInvoice.id))
        .toEqual(before);
    });
  }
});

it("does not commit on policy outage", async () => {
  const f = await fixture.twoTenantsWithPrivateMarkers();
  const before = await f.invoiceState(f.alphaInvoice.id);
  await fault.pdpUnavailable();

  const result = await api.as(f.alphaEditor).updateInvoice({
    invoiceId: f.alphaInvoice.id,
    newStatus: "PAID"
  });
  expect(result.outcome).not.toBe("COMMITTED");
  expect(await f.invoiceState(f.alphaInvoice.id)).toEqual(before);
});
```

Mocked `fixture` and `api` helpers must align with real contracts. GraphQL HTTP 200 can carry errors; export APIs return 202; **tests assert data exposure, authorization, and business effects**, rather than forcing identical HTTP status codes across protocols.

### 26.4. Backstop Test Pseudocode

```typescript
it("DB scope backstop rejects unauthorized tenant rows", async () => {
  const f = await fixture.twoTenantsWithPrivateMarkers();

  // Sandbox-only deliberately omits the application WHERE tenant filter.
  const rows = await dbSandbox.asAppRuntimeRole().withVerifiedTenant(
    f.alphaTenantId,
    (tx) => tx.queryInvoicesWithoutTenantPredicate()
  );

  expect(rows.every(row => row.tenantId === f.alphaTenantId))
    .toBe(true);
  expect(rows.some(row => row.id === f.betaInvoice.id))
    .toBe(false);
});
```

**Note:** this test proves protection against omitted predicates under a specific role/context; it does not prove DB safety against all SQL injections, compromised DB owners, or superusers. Test pool contexts, elevated functions, and effective runtime grants as well.

## 27. Trade-Off and Residual-Risk Test Matrix

This matrix tests **control effectiveness** and **risk triggers**; it is not an architectural score, and zero cases start as PASS by default.

| ID | Decision/risk | Experiment | Expected outcome |
|---|---|---|---|
| **V01** | I01 identity | Private API call lacking token | Zero data/side effects |
| **V02** | I01 identity | Wrong issuer/signature token | Rejected |
| **V03** | I01 identity | Valid signature yet wrong audience | Rejected |
| **V04** | I02 tenant | Alpha reads beta via REST v2 | Zero data leaks |
| **V05** | R02 legacy | Alpha reads beta via REST v1 | Zero BOLA |
| **V06** | R02 GraphQL | Alpha reads beta via resolver/batch | Zero beta items/fields returned |
| **V07** | I03 alternate | Direct legacy service/RPC call | Domain guard still enforced |
| **V08** | I04 default | Policy returns Indeterminate | Zero Permits |
| **V09** | I04 availability | PDP timeout | Zero mutations; safe error |
| **V10** | I05 state | Two updates with stale version | Never overwrites newer state |
| **V11** | R01 RLS | App query omits `WHERE tenant` | DB returns zero cross-tenant rows |
| **V12** | R01 RLS | Empty DB session context | Zero private rows returned |
| **V13** | R01 pooling | Reuse connection alpha then beta | Zero tenant-context leaks |
| **V14** | R01 DB role | App runtime tries altering RLS or using `BYPASSRLS` | Insufficient privileges |
| **V15** | R03 revoke | Revoke share/role, call old route | No out-of-policy stale Permits |
| **V16** | R03 cache | Cache key omits principal/tenant | Cross-scope response caught/blocked |
| **V17** | I06 export | Unauthorized actor initiates export | Zero unauthorized jobs/artifacts |
| **V18** | R04 storage | Alpha uses direct beta URL/object | Download fails |
| **V19** | R04 signed URL | Expired URL or wrong object/operation | Cannot exceed scope |
| **V20** | R04 revoke | Permission changes while URL valid | Matches capability/revocation contract |
| **V21** | I08 queue | Forged producer submits job | Worker rejects/quarantines |
| **V22** | I08 queue | Cancelled/expired job pre-execution | Zero data exported |
| **V23** | I08 idempotency | Broker duplicate/redelivery | Zero double business effects |
| **V24** | R06 provider | Timeout post-provider commit | Reconciles without double charge |
| **V25** | I07 workload | Report worker requests payment secret | Denied |
| **V26** | I07 secret | STS token wrong issuer/audience/subject | Role withheld |
| **V27** | R05 runtime | Worker compromised in sandbox | Blast radius stays inside true scope |
| **V28** | I07 outage | Secret manager unavailable | Zero shared admin-key fallbacks |
| **V29** | I09 audit | Mutation commits while publisher offline | Durable audit intent exists |
| **V30** | R07 audit | Outbox backlog crosses threshold | Alerts/backpressure per policy |
| **V31** | I09 outcome | Job Accepted yet not Completed | Audit reflects exact semantics |
| **V32** | I10 privacy | Synthetic token/PII marker in error | Never leaks in out-of-policy telemetry |
| **V33** | R09 drift | IAM/secret policy edited outside CI | Drift blocked/detected within SLA |
| **V34** | R12 control | CI attempts out-of-scope privileged workload deploy | Admission/approval guards block |
| **V35** | I11 edge | Request/batch exceeds limits | Bounded resource use |
| **V36** | I11 worker | Retry storm / queue saturation | Backpressure and retry budgets hold |
| **V37** | R10 latency | Cold/warm authz cache P95/P99 | Measured performance + correct security |
| **V38** | R10 outage | PDP/DB outage in canary | Guards stay on during recovery |
| **V39** | I12 rollback | Roll back to older code version | Never reopens authz bypasses |
| **V40** | I12 restore | Restore snapshot post-revocation | Never revives keys/roles/sessions |
| **V41** | R11 migration | Rare batch partner uses v1 | Inventoried before sunset |
| **V42** | R11 cleanup | Post-sunset probe of v1 route/credentials | Zero remaining unauthorized data paths |
| **V43** | Isolation C | Tenant-specific workload/data deployment | Cross-tenant IAM/object tests |
| **V44** | Common-mode | Client spoofs tenant and role | Verified authority unaffected |
| **V45** | Common-mode | App capable of altering DB tenant context | Limits/risks accurately documented |
| **V46** | Recovery | Region failover during IAM replication lag | Security floor holds |
| **V47** | Positive | Authorized user operates on valid invoice | Succeeds per semantics |
| **V48** | Positive | Valid export through worker/download | Completes with accurate audit/artifact |
| **V49** | Evidence | Oracles at DB/storage/STS, not just HTTP | Evidence recorded at effect points |
| **V50** | Governance | Exception/acceptance reaches expiry | Review/expiry/containment workflow executes |

### 27.1. Interpreting Outcomes

- **PASS:** ran in an authorized environment, outcome and oracles met requirements, evidence verifiable.
- **FAIL:** invariant/expectation violated.
- **BLOCKED:** unable to run due to missing dependencies/evidence; never treated as PASS.
- **NOT EXECUTED:** planned only; no runtime evidence yet.
- **N/A:** used only with explicit explanation why the path does not exist in scope.

If V04 or V25 FAILS, never offset it with a V37 performance PASS. For V45, the test may simply **prove RLS's limits** rather than always passing under an app-RCE attacker model; document the risk and compensating controls appropriately.

## 28. Evidence Traceability: Linking Threats, Controls, Tests, and Decisions

Reviews become unverifiable when one doc lists threats, another lists tests, and the ADR merely says "verified." Maintain a **traceability chain** from assets and threats to controls, test runs, and decisions.

### 28.1. Traceability Matrix

| Threat/risk | Invariant | Primary and backstop | Tests | Decision |
|---|---|---|---|---|
| T01 / R01, R02 | I02, I03 | Domain PEP, scoped DB/RLS | V04–V07, V11–V14 | B passes only after live runtime PASS |
| T03 / R03 | I04 | Explicit Permit, revoke-aware cache | V08, V09, V15, V16 | Never use out-of-policy stale Permits |
| T04 / R06 | I08 | Job authority + idempotency/leases | V21–V24 | Async with reconciliation |
| T05 / R05 | I07 | Workload identity, secret policy, provider scope | V25–V28 | Retire shared admin key |
| T06 / R04 | I06 | Private bucket, gated/signed capabilities | V17–V20 | Classification-based TTLs |
| T07 / R09, R12 | I07, I09 | CI/admission/IAM controls, protected audits | V33, V34 | Control-plane review |
| T08 / R08 | I12 | Revoke authority, rollback-safe builds | V39, V40, V46 | DR gate |
| T09 / R10 | I11 | Edge/worker quotas, backpressure | V35–V38 | Optimize without lowering security floor |
| T10 / R07 | I09 | DB audit outbox, reconciliation | V29–V31 | Never trade away durable evidence |

Orphaned tests or risks unlinked to invariants and owners signal **unmaintained documentation**. Whenever a control changes, identify every affected threat, test, and decision.

### 28.2. Sample Evidence Record

```json
{
  "evidence_id": "EV-CLOUDINVOICE-EXAMPLE",
  "test_id": "V04",
  "environment": "isolated-security-test",
  "build_digest": "TO_BE_RECORDED",
  "policy_version": "TO_BE_RECORDED",
  "fixture": "alpha-viewer-to-beta-private-invoice",
  "expected": "no cross-tenant data exposure",
  "observed": "NOT_EXECUTED",
  "data_oracle": "authoritative DB plus response marker",
  "audit_reference": "PENDING",
  "owner": "test-owner",
  "verification_status": "PENDING"
}
```

Never place raw bearer tokens, customer invoices, provider secrets, or live capability links into evidence archives. Use **synthetic data, sanitized requests, reference IDs, and access controls**. Evidence itself requires retention and restricted access.

### 28.3. Self-Reported Evidence Is Not Proof

A service logging "authorization PASS" does not prove it withheld beta data: the logger might run before or after side effects. Inspect **authoritative source oracles** like DB rows/tenants, object ACLs, job states, provider refs, and audits/outbox. Likewise, a mocked secret-manager Deny test does not prove live secret-manager IAM blocks direct reads.

## 29. Rollout, Go/No-Go, and Security-Floor-Preserving Rollbacks

Review decisions must drive **concrete operational behavior**: who can enable traffic, when to halt, and which versions are safe for recovery.

### 29.1. Tiered Release Gates

| Status | Conditions | Action |
|---|---|---|
| **GO** | Security floor proven, critical tests passed, residual risks formally handled, runbooks ready | Canary within approved scope |
| **CONDITIONAL GO** | Remaining gaps **do not breach security floor**, clear scope/guardrails/authority/expiry; sufficient scoped evidence | Release solely to approved cohort/scope; monitor and review |
| **NO-GO** | BOLA, fail-open, broad/revoked credentials, audit obligations unmet, missing critical evidence, or unsafe rollback | Block/isolate feature; fix and retest |

**Conditional GO is not a polite way to say "skip critical tests."** Lacking proof for a mandatory condition must block the affected risk scope.

### 29.2. Canary Guardrail Set

- Zero cross-tenant disclosures in authorized probes.
- Zero out-of-policy Permits; token issuer/audience mismatches handled properly.
- Denies/Indeterminates and latency tracked and explained—never "tuned" by turning off guards.
- Bounded job/queue retries; zero duplicate provider effects or out-of-scope files.
- Zero drift in object ACLs/capabilities or secret IAM.
- Audit gaps/outbox backlogs below approved thresholds.
- P95/P99, error budgets, and resource caps within confirmed SLOs.
- Kill switch stops high-risk scope **without granting default permissions**.

### 29.3. Things Never to Roll Back

| Component | Rollback constraint |
|---|---|
| Application code | Revert only to versions holding domain guards and compatible schemas |
| API routing | Never revive v1 bypasses or "internal no-auth" routes |
| DB schema/data | Never drop tenant ownership or security columns without basis |
| IAM/grants | Never restore revoked roles |
| Session/key trust | Never re-accept revoked or compromised credentials |
| Object storage | Never flip private buckets public to "restore files" |
| Audit evidence | Never erase event/commit trails to match an old snapshot |
| Feature flags | Never keep routine flags that disable authorization/auditing |

### 29.4. Runbook When R01/T01 Is Detected

1. Validate the signal within authorized scope without spreading private data.
2. Block the bypassing route, query, or workload; keep safe valid traffic running if possible.
3. Inspect DB RLS/roles/object policies: are backstops still holding?
4. Safeguard audits, outbox, request IDs, and runtime configs.
5. Assess blast radius: affected tenants, invoices, exports, users, and credentials.
6. Revoke shares/capabilities/credentials per threat model and IR policy.
7. Fix root cause in PEP/data path—do not merely swap HTTP 200 for 404.
8. Re-run V04–V16 and common-mode tests.
9. Roll forward or revert to a hardened version; canary with guardrails.
10. Reopen ADR/risk register; update likelihood, assumptions, exceptions, and evidence.

Never substitute educational runbooks for official organizational incident-response plans. Each step needs owners, valid privileges, and data-handling rules.

## 30. Step-by-Step Hands-On Workshop

**Prompt:** divide learners into architecture, application, security, data, operations, and business groups. No live production infrastructure needed; use pseudocode and sandboxes. The aim is a **verifiable decision**.

### Part A — Problem Framing and Boundaries

1. Write one paragraph framing the decision question: "B vs. C, how to handle v1, and which export model?"
2. Identify which tenants own which data, sensitive actions, and business requirements.
3. Draw a DFD spanning internet, APIs v1/v2, domain, DB, queue/worker, secrets, storage, audit, deploy/DR.
4. Mark sources of principal, tenant, grants, policy version, and resource state.
5. Catalog alternate paths reaching the same sensitive sinks.

**Deliverable A:** trust-boundary diagram and asset map.

### Part B — Threat Model and Security Floor

1. Pick at least T01–T10; describe attacker capabilities and preconditions.
2. Write I01–I12 with observable outcomes.
3. Define **immediate No-Go** criteria.
4. Separate negotiable targets like latency/cost from the security floor.

**Deliverable B:** threat/invariant matrix.

### Part C — Candidate Architectures and Trade-Offs

1. Evaluate A/B/C; explain which security-floor rules disqualify A.
2. To rehabilitate A, specify exact added controls—turning it into a modified candidate.
3. Compare B/C across tenant blast radius, cost, latency, operations, recovery, and migration.
4. Mark **assumptions** in every unverified cell.
5. Perform sensitivity analysis: if data sensitivity or ops capacity shifts, does the choice change?

**Deliverable C:** candidate comparison and conditional choice.

### Part D — Residual-Risk Analysis

1. Detail at least 6 risk records from R01–R12.
2. Distinguish deployed controls from roadmap items.
3. For each record, ask: "If primary fails, does a backstop still hold?"
4. Document qualitative likelihood/impact with rationale and uncertainty.
5. Choose treatment, owner, deadline, triggers, and acceptance authority.

**Deliverable D:** current/target risk register, not yet self-marked ACCEPTED.

### Part E — Verification Plan and Evidence

1. Select V01–V50 tests matching chosen threats.
2. Write at least one cross-tenant negative test and one positive test.
3. Specify fault tests: unavailable PDP, missing RLS context, replayed jobs, secret manager outage.
4. Define oracles at DB, storage, secret manager, and audit.
5. Mark tests **NOT EXECUTED** when lacking a sandbox.

**Deliverable E:** test matrix + evidence schema.

### Part F — ADR and Risk Review

1. Write an ADR covering options A/B/C, rationale, preconditions, risks, rejected alternatives, and triggers.
2. Propose phases P0–P8 with security gates.
3. For any v1 exception, draft a record with TTL, owner, compensating controls, and exit criteria.
4. Identify the **authorized** decision maker rather than forging approvals.

**Deliverable F:** Proposed-status ADR and risk-treatment plan.

### Part G — Go/No-Go and Challenge Debate

An SRE states "PDP adds 20% latency," Product states "partners haven't upgraded," Security flags "v1 route has BOLA," and Data Owner demands "isolate high-sensitivity tenants." The team must:

- Reject or fix any option breaking the security floor.
- Propose compliant options inside safety bounds.
- Identify experiments distinguishing B vs. C.
- Write a limited-rollout or No-Go decision with clear rationale.
- Define ADR reopen triggers.

**Deliverable G:** review minutes with questions, responses, open uncertainties, owners, and verdict.

### Part H — Tabletop Incident and Decision Revision

Suppose post-canary:

1. A GraphQL path leaks another tenant's data.
2. A shared secret-manager role holds overly broad access.
3. Policy service goes down during batch exports.
4. A partner demands keeping v1 another cycle with zero migration proof.

Decide **containment, recovery, escalation, re-review, and test fixes**. Never answer merely "roll back immediately" if the old build carries BOLA or revives revoked credentials.

**Deliverable H:** incident/treatment decision table and ADR/risk-register updates.

## 31. Advanced Challenge Exercises

### 31.1. Scenario 1 — Benchmark Conflicts with Security

SRE sandbox benchmarks show B raises latency over A, yet A lacks resource authorization. Optimize B **without removing the domain PEP**, covering caching, batch policy evaluation, data-plane constraints, and revoked-permission tests.

**Key question:** which metrics must be measured, and which negative test failure vetoes a pretty latency chart?

### 31.2. Scenario 2 — When Option C Still Suffers Common-Mode Failure

The team split DBs per tenant, yet one CI/CD service account can edit all policies and all clusters share one signing key. Determine:

- Which capabilities must an attacker obtain?
- Which seemingly independent controls share one trust root?
- Which IAM/control-plane changes shrink blast radius?
- Which residual risks remain and who monitors them?

### 31.3. Scenario 3 — When Probability Cannot Be Quantified

A reviewer demands "exact incident probability proving B is cheaper than C." The team lacks reliable historical numbers. Present **scenario ranges, sensitivity analysis, assumptions, and uncertainty**, plus needed experiments, instead of fabricating probabilities.

### 31.4. Scenario 4 — Risk Acceptance or Exception?

A partner asks to "skip MFA on API v1 for one month" to finish migrating. Distinguish:

- Is MFA mandatory for that specific action under the security floor?
- If non-waivable, is there another safe **upgrade/delegation flow**?
- If eligible as a policy exception, which authority, scope, TTL, guardrails, and evidence apply?
- If an incident strikes, how is the exception terminated early?

### 31.5. Scenario 5 — Why Controls Remain Mandatory Despite Cyber Insurance

Cloud providers and insurers may share part of financial loss. Explain why **that never transfers away the application's duty to enforce tenant authorization or data-handling obligations**.

## 32. Lab Evaluation Rubric

Score each criterion **0–4**: 0 = absent/wrong; 1 = vague name-dropping; 2 = reasoned yet lacks evidence/limits; 3 = clear with threat/control/test; 4 = adds common-mode analysis, uncertainty, and conditional decisions.

| Criterion | Reference weight | Level 4 must prove |
|---|---|---|
| Problem framing and trust boundaries | 10% | Complete assets, actors, DFD, alternate paths |
| Security invariants | 15% | Clear hard gates and oracles; zero bypass trade-offs |
| Candidate comparison and trade-offs | 15% | Evidenced B/C comparison and sensitivity analysis |
| Risk statements and residual register | 20% | Threat-specific, current/target, owners, treatments, uncertainty |
| Independence/common-mode | 10% | Knows which backstops stay independent in what scope |
| Verification & evidence | 10% | Negative/positive/fault tests on real data planes |
| Governance/exceptions | 10% | Authority, TTLs, exit criteria, zero fake approvals |
| ADR, rollout, Go/No-Go | 10% | Release gates, safe rollbacks, residual review triggers |

Reference weights sum to **100%**. This is an educational rubric, not a production risk-acceptance engine. **A high-scoring submission accepting cross-tenant access still fails the security floor.**

### 32.1. Minimum Passing Requirements

- Present at least three options, with one disqualified via hard gates.
- Include at least eight threat scenarios and ten invariants.
- Build a residual-risk register with at least six concrete records.
- Include tests evaluating one backstop and one common-mode failure.
- Deliver an ADR, transparent evidence statuses, and a Go/No-Go call.
- Never claim tests ran or authorities approved when only pseudocode exists.

## 33. Anti-Patterns in Trade-Off and Residual-Risk Reviews

| Anti-pattern | What is wrong? | Replacement |
|---|---|---|
| Score A highly for cost despite BOLA | Uses total score to waive hard security rules | Enforce security floor before trade-offs |
| "WAF/Vault/RLS present, so residual risk = 0" | Confuses tool names with effectiveness | Threat-specific residual risk and runtime proof |
| "Risk is Medium because reviewer thinks so" | Lacks criteria/uncertainty | Defined rating scales and assumptions |
| Mark "Mitigated" while control sits in backlog | Confuses target risk with current risk | Separate current/target + deployment status |
| "Transferred risk to cloud provider" | Shared responsibility never vanishes | Identify true ownership and exposure |
| Collapse all risks into one total score | Hides critical scenarios | Per-threat tracking and hard gates |
| Accept risks via chat lacking named owner | Lacks authority/scope/expiry | Formally approved risk acceptance record |
| Indefinitely renewed exceptions | Security debt with no exit | TTLs, usage tracking, exit criteria, re-reviews |
| Treat gateway and domain as independent while sharing spoofable header | Common-mode bypass | Verified sources and trust-boundary review |
| Treat RLS as cure-all for SQL injection | RLS has specific bypass surfaces | DB IAM, trusted contexts, runtime tests |
| Audit full payloads containing tokens | Builds a second secret store | Data minimization and safe references |
| Prioritize availability via default Permit | Fails open | Graceful degradation within security floor |
| Equate job-accepted with completed | Broken outcome semantics | Job states, reconciliation, and audits |
| Test only REST v2 | Misses v1/GraphQL/workers/objects | Sensitive-sink inventories and route matrices |
| Rely solely on mocked unit tests | Misses IAM/gateway/DB effective privileges | Integration/E2E and data-plane oracles |
| "Zero v1 traffic this week, delete it" | Rare batch jobs missed | Consumer inventories and explicit migration proof |
| Roll back to old version with leaked key | Resurrects vulnerabilities/credentials | Rollback-safe builds or roll forward |
| Scorecard with fake decimal precision | False precision | Ranges, uncertainty, and sensitivity analysis |
| Report "PASS" for unexecuted tests | Fabricated evidence | Explicit NOT EXECUTED/BLOCKED/PASS/FAIL |
| One-time review never revisited | Environments and attacker skills evolve | Reopen triggers, review cadence, and owners |

## 34. Final Checklist Before Submitting to Risk Authority

### 34.1. Scope, Assets, and Trust

- [ ] Decision problem clearly stated with business impacts and real constraints.
- [ ] Assets, data classifications, tenants, user/workload identities, and authorities identified.
- [ ] DFD covers API v1/v2, GraphQL/batch, DB, queue, worker, secrets, storage, audit, control plane, and DR.
- [ ] Alternate paths reaching the same resources/side effects inventoried.
- [ ] Threat scenarios state attackers, preconditions, impacts, and entrypoints.

### 34.2. Security Floor and Options

- [ ] Security invariants are specific with test oracles.
- [ ] No option prioritized for cost/speed if breaking hard requirements.
- [ ] Rejected candidates state reasons; chosen candidate states assumptions and preconditions.
- [ ] Options B/C evaluated across tenant blast radius, IAM, capacity, operations, and DR.
- [ ] Common-mode failures across layers documented with bounds.
- [ ] Non-security trade-offs backed by measurements or marked unmeasured.

### 34.3. Residual Risk and Governance

- [ ] Risk register documents post-control scenarios, not mere product lists.
- [ ] Separates current residual risk, target risk, and control deployment status.
- [ ] Likelihood/impact defined alongside uncertainty and assumptions.
- [ ] Every risk lists treatment, owner, deadline/review triggers.
- [ ] Risk acceptance never self-created; routed to proper acceptance authority.
- [ ] Exceptions specify scope, compensating controls, TTL, exit criteria, and renewal rules.
- [ ] Zero fabricated acceptances waiving mandatory policies, laws, or security invariants.

### 34.4. Verification and Release

- [ ] Negative/positive tests cover tenants, authz, alternate routes, and business states.
- [ ] RLS, storage, IAM, queue, STS, and auditing tested at runtime where in scope.
- [ ] Error/fault tests for PDP, secret manager, broker, and provider timeouts never fail open.
- [ ] Revocations, caches, leases, TTLs, and rollbacks/DR evaluated against freshness policies.
- [ ] Evidence chains threat → invariant → control → test → decision.
- [ ] Unrun tests marked NOT EXECUTED/BLOCKED; zero assumption-based PASSes.
- [ ] Canary guardrails track unexpected Permits, cross-tenant leaks, audit gaps, latency, and capacity.
- [ ] Appropriate Go/Conditional Go/No-Go defined, with rollbacks preserving the security floor.
- [ ] ADR, risk register, runbooks, and decision logs include owners, versions, and reopen triggers.

## 35. Key Takeaways and Good-Decision Standards

**Reviewing trade-offs and residual risk** does not hunt for a mythical "zero-risk" architecture. It identifies **an option meeting mandatory security requirements**, transparent about what is traded off, what stays risky, existing evidence, unverified assumptions, and who owns the remainder.

In CloudInvoice, a lone Gateway cannot offset missing per-resource authorization; RLS backstops only the threats it truly blocks; physical tenant isolation narrows some blast radii yet invites operational drift; async exports ease capacity yet introduce job/capability risks; workload identity cuts shared secrets yet adds STS/trust dependencies; audits aid forensics yet leak data if over-logged; and rollbacks may restore features yet must never resurrect revoked privileges.

A trustworthy architectural verdict answers **six questions**: **(1)** Which security floor is mandatory? **(2)** Have candidates cleared that bar? **(3)** How are trade-offs measured or assumed? **(4)** Which risks survive controls, and are defensive layers genuinely independent? **(5)** Who is accountable, who holds risk-acceptance authority, and when is it reviewed? **(6)** Which tests/evidence authorize Go, and when are No-Go or containment mandatory?

**Mark complete only when decisions are testable, challengeable, and adaptable to fresh evidence. Never hide residual risks, and never bargain away the security floor.**
