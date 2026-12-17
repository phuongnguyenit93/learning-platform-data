# When Sharing Remains Necessary: Applying Least Common Mechanism Without Over-Isolating

**Least Common Mechanism** advises minimizing mechanisms that multiple principals or trust domains must share. Every shared component can become a **cross-impact channel**: data mixes, privileges get misused, resources are contended, or a single flaw undermines multiple parties simultaneously. Yet real systems still require shared services such as identity verification, policy management, databases, queues, monitoring, and operational infrastructure. **Sharing is not inherently wrong**; the real questions are *what is shared, who holds permissions over the shared part, how far failures propagate, and how to prove boundaries hold*.

In the **Secure Design Principles** module, **"When Sharing Remains Necessary"** tackles decisions harder than the slogan "just split everything": choosing when sharing is intentional, when compartmentalization is required, and how to combine **least privilege, secure defaults, defense in depth, fail secure, trust boundaries**, and **attack surface reduction** before deploying an architecture.

**Learning objective:** after this lesson, learners can explain why minimizing shared mechanisms does not forbid all sharing; map assets and cross-impact paths; evaluate shared, partitioned, or dedicated options; design shared mechanisms with permission, data, resource, and failure controls; build test criteria; and record verifiable architectural decisions.

## 1. Understanding Least Common Mechanism Properly

In classic information-protection design principles, **least common mechanism** aims to **minimize mechanisms depended upon jointly by multiple users or security domains**, because shared elements can become unintended interaction channels. A single cache, memory region, service key, counter, table, or queue can carry data or influence from one party to another.

Distinguish three questions:

1. **What is actually shared?** A library linked into separate processes differs from one shared process holding shared state, credentials, and write permissions.
2. **At which layer does sharing occur?** Sharing algorithms, build artifacts, control planes, data, identities, CPU, or credentials creates distinct risks.
3. **Which actor can affect whom?** Accidental user errors, malicious tenant inputs, compromised workers, and broad-privilege admins require different assumptions.

For example, two tenants using **one reviewed, up-to-date authentication library** can reduce policy divergence. Yet if both share **one mutable global `activeTenant` variable** or one DB superuser account, a state or privilege bug spills across tenant boundaries.

### Do Not Confuse with Similar-Sounding Principles

| Principle | Focus | Relation to Sharing Decisions |
| --- | --- | --- |
| **Least Common Mechanism** | Restrict unnecessary shared mechanisms across principals | Cuts cross-communication channels, correlated failures, and resource contention |
| **Least Privilege** | Each principal holds only permissions needed for its task | Shared components must not hold broad rights merely because they serve many callers |
| **Economy of Mechanism** | Design compact, understandable, verifiable mechanisms | One shared service with a clean contract may be easier to review than complex copies |
| **Compartmentalization / Isolation** | Divide assets and rights into protective compartments | Can separate data planes while sharing a control plane |
| **Defense in Depth** | Multiple purposeful protective layers | When sharing remains necessary, add independent limits at enforcement points |
| **Complete Mediation / Non-bypassability** | Every access path undergoes matching controls | Shared/legacy task paths cannot bypass authorization |

**The goal is not "never share anything."** Endless duplication multiplies configs, secrets, patch targets, failure points, and operational toil. Sound design finds the **smallest justified shared core**, isolates high-risk state and privileges, and provides evidence that shared parts do not break trust boundaries.

## 2. Why Is Sharing Sometimes Necessary?

In distributed systems, certain mechanisms are valuable precisely because they provide **consistency, coordination, or economies of scale**:

- **Identity and lifecycle:** services need a unified source of authentication, session policy, and credential revocation; uncontrolled duplication breeds orphaned accounts and inconsistent rules.
- **Security policy:** a well-managed rule source or policy engine prevents each service from inventing conflicting interpretations of roles and `Deny/Indeterminate`.
- **Expensive infrastructure:** databases, queue brokers, search clusters, GPUs, or observability platforms carry large fixed costs; sharing with proper partitioning/quotas may be vital for the product.
- **Coordination and operations:** tenant provisioning, patching, key management, and auditing often need a shared control plane to prevent configuration drift.
- **Standardized components:** sharing protocols, vetted libraries, or contract models cuts inconsistent implementations, provided data and state stay isolated.

Those benefits **do not prove** every layer of a shared service is safe. A **shared PDP** can be sound yet must block applying one tenant's policy to another; a **shared search cluster** may work yet must never return cross-tenant hits or aggregations; a **shared control plane** must bound operational blast radius.

### "Sharing Code" Differs from "Sharing State"

| Type of Sharing | Example | Primary Risk |
| --- | --- | --- |
| Sharing *specifications* | Same API schema, policy contract, pure-function library | Shared logic bugs/builds, without automatically sharing runtime data |
| Sharing *processes* | Same backend serving multiple tenants | Globals, heap, sessions, memory errors, runtime privileges |
| Sharing *data* | One DB with tables holding `tenant_id` | Unscoped queries, DB privileges, migrations, backups |
| Sharing *permissions* | One service account accessing all tenants | Compromised credential or service yields wide blast radius |
| Sharing *resources* | CPU, DB connection pool, queue, rate budget | Noisy neighbors, exhaustion, timing side channels |
| Sharing *orchestration* | CI/CD, IAM provisioning, control plane | One bad change impacts many compartments |

Thus, it is often best to **share contracts and orchestration while separating state, credentials, and quotas**, or share runtimes while isolating data through verified enforcement layers.

## 3. Mapping Trust Boundaries: Who Sits on Either Side of Shared Parts?

Consider a SaaS processing documents for tenants A and B, with a shared API, policy service, queue, workers, and object storage.

```mermaid
flowchart TD
    A["Tenant A / client"] --> API["Shared API: auth + scope"]
    B["Tenant B / client"] --> API
    API --> ID["Shared Identity / membership"]
    API --> PDP["Shared PDP: context-aware policy"]
    API --> J["Shared job registry / queue broker"]
    J --> WA["Worker A / isolated context"]
    J --> WB["Worker B / isolated context"]
    WA --> DA[("A's data and files")]
    WB --> DB[("B's data and files")]
    CTRL["Shared control plane"] --> API
    CTRL --> WA
    CTRL --> WB
```

This diagram shows **design intent**, not proof that worker A cannot call storage B. Reviewers must trace:

1. **Entry paths:** which clients can call APIs, enqueue jobs, or reach workers directly?
2. **Tenant context origin:** did the client pick the tenant, or was membership/delegation verified?
3. **Enforcement points:** which scopes do API, DB, storage, queue, and workers check?
4. **Effective permissions:** can identity/PDP/worker/control plane read, write, or edit policies of another tenant?
5. **Shared information channels:** can caches, logs, traces, search counts, timing, queue depth, errors, or resource metrics leak data?
6. **Failures and dependencies:** if shared Identity/PDP/queues fail, can tenant A take down B or push the system to default `Permit`?

What defines a real boundary is not how many boxes are drawn, but **which components must be trusted to uphold an invariant**, and **where a low-privilege entity can alter another's state or privileges**.

## 4. Decision Framework: Keep Shared, Partition, or Dedicate?

For each shared component, compare at least three options:

| Option | How It Operates | Suitable When | What Must Be Proven |
| --- | --- | --- | --- |
| **Controlled sharing** | Single service/cluster with tenant scoping, policy, quotas, observability | Sufficiently trusted workloads, high separation cost, controllable governance | Zero data/privilege leaks; resource quotas and fail-secure behavior hold |
| **Partitioned on shared infra** | Dedicated namespaces, schemas, queues, worker pools, buckets, or keys | State/traffic easily mix yet underlying infra can stay shared | Each partition holds real permissions, not just prefixes; admin paths controlled |
| **Dedicated / isolated** | Dedicated VM, DB, cloud account, cluster, or stack | High-risk data, adversarial workloads, contractual/compliance mandates | Shared control plane/CI/CD does not bypass boundaries; long-term operability |

### Six Criteria Before Choosing

1. **What is the impact of compromising one component?** Does one compromised worker see all customers?
2. **Can permissions be separated while keeping shared infrastructure?** E.g., separate DB/object-storage roles per worker.
3. **Can data and state mix?** Same process with globals; same cache with key collisions; same DB with overly broad SQL roles.
4. **Are there hard-to-eliminate cross-impact channels?** Queue starvation, shared CPU, timing, third-party quotas, memory exhaustion.
5. **Are defensive layers independent?** API and DB both trusting self-asserted `X-Tenant-Id` are not two independent defenses.
6. **What is total cost of ownership?** Hundreds of extra secrets, migrations, policies, and backups can increase deployment mistakes.

Base decisions on the **stated threat model and risk tolerance**, not slogans claiming sharing is always bad or splitting is always good.

## 5. Case: Sharing Identity Providers and Policy Decision Points

Multi-service organizations typically need a **unified source of identity and policy**. If every service mints tokens, stores passwords, or defines `admin` differently, duplication raises risk. Therefore, a shared **Identity Provider (IdP)** and **Policy Decision Point (PDP)** can be sensible choices.

However, "one shared IdP" should supply only **verified identity**; it never automatically grants access across all apps or tenants. Likewise, "one shared PDP" does not mean all objects share permissions. On every operation, evaluate **subject, tenant, action, resource, and context conditions**.

### Centralized Decision, Distributed Unbypassable Enforcement

| Component | Responsibility | Boundaries to Protect |
| --- | --- | --- |
| **Identity Provider** | Verify identity, session lifecycle, and credentials | Validate token issuer, audience, expiry; never trust self-asserted identities |
| **Membership service** | Confirm which tenants/workspaces an actor belongs to | Selecting a tenant never grants membership; handle revocations |
| **Shared PDP** | Return `Permit/Deny/Indeterminate` per contract | A's policy never applies implicitly to B; scope any decision caches fully |
| **PEP at API** | Reject requests lacking valid permissions | Close legacy/RPC bypass routes; never trust UI checks |
| **PEP at worker/data path** | Verify job and permissions at execution time | Queue messages are not authorization decisions; guard side effects |
| **Database/storage/IAM** | Constrain effective execution scope | An API or PDP bug cannot turn runtime into global admin |

**Sharing the decision engine** cuts logic drift, yet **enforcement points remain unbypassable**. Even a pristine PDP fails if workers can read the DB as superuser or object storage is public.

### Policy Contracts Must Be Explicit Even When Shared

```ts
type Decision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reason: string }
  | { kind: "indeterminate"; reason: string };

type AuthzInput = {
  subjectId: string;
  tenantId: string;
  action: "report.read" | "report.export";
  resourceId: string;
  classification: string;
};

// Pseudocode: accepts only AuthzInput built by verified backend.
async function evaluateAndRun(input: AuthzInput) {
  let decision: Decision;
  try {
    decision = await sharedPolicy.evaluateWithTimeout(input);
  } catch {
    return { status: "UNAVAILABLE", effectCreated: false };
  }

  if (!decision || decision.kind !== "permit") {
    return { status: "REJECTED", effectCreated: false };
  }

  // Only valid Permit branches may initiate sensitive tasks.
  return scopedJobs.create(input, decision.policyVersion);
}
```

**Never assume this code alone guarantees safety.** Remaining requirements: `AuthzInput` must come from trusted principal and tenant membership; resources must be queried within tenant scope; `scopedJobs` needs proper permissions and transactions; workers must not honor Permits forever; and `indeterminate` must be distinguished from `deny` in audits for remediation. Every sensitive operation needs an **unbypassable PEP along its execution path**.

### What Happens When the Shared PDP Fails?

This is a key reason to consider **availability isolation**. A shared PDP can become a bottleneck or correlated failure point. Threat-model-appropriate controls include:

- Measure and cap **per-tenant/service quotas**, blocking one tenant from exhausting PDP capacity.
- Deploy **replication, capacity planning, circuit breakers, and backpressure**; never fail open on sensitive actions.
- If caching decisions is accepted, enforce **tight scope, TTLs, policy versions, revocation rules**, and explicit outage handling.
- Separate public read traffic not requiring sensitive authz from transactions needing live decisions; avoid taking down the whole app needlessly.
- Inject IdP/PDP failures during testing, measuring impact on other tenants and final side-effect state.

**A shared decision point brings consistency yet is a critical TCB.** Harden and verify it rigorously, never assuming sharing alone makes management safe.

## 6. Sharing Identity, Secrets, Encryption Keys, and Lifecycle Orchestration

In practice, a **Key Management Service (KMS)** or secret store serves thousands of tenants. That does not require tenants to share **the same data keys**, the same `Decrypt` grants, or the same credentials.

### Sharing Granularity to Distinguish

| Design | Shared Part | Part to Separate or Constrain |
| --- | --- | --- |
| One KMS service across tenants | API, ops infrastructure, audit, policy orchestration | Keys/grants/encryption contexts; permissions to grant/decrypt/rotate |
| One IdP across organizations | Auth infrastructure and token signing service | Memberships, audiences, app scopes, tenant policies |
| One secret store | Storage and control plane | Secret paths, ACLs, workload identities, versions, rotation |
| One CI/CD platform | Build, release orchestration, audit | Signing keys, environment roles, approvals, prod deployment scope |

**Same KMS ≠ same key ≠ same decrypt rights.** A workload handling tenant A should hold **only permissions needed for A's data/keys**, or a verified context constraint. A service account holding `kms:Decrypt` on all keys undermines per-tenant keys if compromised.

### Cross-Tenant Provisioning Workflows

When a shared service creates a tenant, issues secrets, deletes keys, or updates tenant-to-resource mappings, enforce:

1. Authenticate the **principal/workflow** authorized to make the change.
2. Bind requests to a **specific tenant**, purpose, and scope.
3. Grant only **needed roles/actions**, favoring short-lived credentials where fitting.
4. Prevent regular principals from editing policies to widen their own reach.
5. Record trusted-origin audits tracing who granted and who used privileges.
6. Verify post-change state; never fall back to global keys or high-privilege accounts if a tenant key errors.

**Encryption at rest never replaces authorization on plaintext.** An unauthorized user calling an API backed by a shared KMS to decrypt B's file still leaks data; check permissions before using keys or returning data.

## 7. Sharing Databases and Caches When Separation Is Infeasible

Shared databases epitomize least common mechanism: centralized operations bring major gains, yet **every record and query passes through one component**. Distinguish three layers:

1. **Application authorization:** which actions and resources may the user access?
2. **Data access scope:** do queries accurately bound tenant/owner and state?
3. **Database privilege / isolation:** what can the runtime credential do if code has bugs or spoofed requests arrive?

### 7.1. Enforcing Scope Inside Queries

```sql
-- Example using two bound parameters, never string concatenation from request.
SELECT id, tenant_id, title, classification
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

Tenant-filtered queries are essential, yet **one SQL clause does not protect the whole system**. New routes can forget filters; shared DB accounts may hold broader grants; backups/search/exports can expose alternate paths. For shared tables, consider **Row-Level Security (RLS)** as a supplemental layer suited to your engine and threat model.

```sql
-- PostgreSQL: abbreviated teaching example, NOT a complete configuration.
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_report_select ON reports
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Mandatory conditions:**

- Tenant context must derive from **verified membership/identity**, scoped cleanly to transaction and connection lifetimes without leaking across pooled requests.
- PostgreSQL roles with `BYPASSRLS` or superuser skip RLS; `FORCE ROW LEVEL SECURITY` does not strip those powers. Audit owners, privileged views/functions, and effective runtime grants.
- A custom session setting like `app.tenant_id` **is not a security barrier** if untrusted actors can run arbitrary SQL under the same DB role and overwrite the setting. Defend against SQL injection, limit privileges, and adopt stronger boundaries when required by the threat model.
- Define policies with `WITH CHECK` for **INSERT/UPDATE/DELETE**, not `SELECT` alone.
- Backups, migrations, data warehouses, and ops tools often use distinct roles and must be controlled independently.

### 7.2. Sharing Caches Without Mixing Tenants or Permissions

```ts
// Insufficient: IDs may collide across tenants; key carries no scope.
const unsafeKey = (reportId: string) => `report:${reportId}`;

// Improved: verified context + resource.
const reportKey = (tenantId: string, reportId: string) =>
  `tenant:${tenantId}:report:${reportId}`;

// Permissions must bind subject, tenant, action, object, and
// decision-affecting attributes—or be re-evaluated.
const permissionKey = (
  tenantId: string, subjectId: string, action: string, resourceId: string
) => `authz:${tenantId}:${subjectId}:${action}:${resourceId}`;
```

**Key namespaces are not ACLs.** If a Redis client or service account can read/write all keys, prefixing `tenant:A` does not stop a compromised service from reading `tenant:B`. Restrict cache access rights, minimize sensitive cached payloads, and recognize when dedicated caches are needed.

Warning signs requiring review:

- **Stale decision caches:** user loses privileges while cached `Permit` keeps working indefinitely.
- **Cache poisoning / context mix-ups:** tenant A's result lands under a key readable by B.
- **CDN private responses:** keys fail to separate users/tenants, or wrong headers serve private data to others.
- **Search aggregations:** UI filters tenants while search indices expose B's totals/names.
- **DB connection pools:** transaction B accidentally reuses A's session context.

When a shared cache becomes hard to secure or leak risks are severe, **splitting cache instances/namespaces with real access enforcement**, or skipping caching on that path, beats piling on fragile patches.

## 8. Shared Queues and Workers: Share the Broker, Not Arbitrary Privileges

A shared message broker can serve tenants with unified protocols and retry flows. Yet a message carrying `tenantId=B` or `approved=true` **is only data**, not authorization proof. When workers hold DB credentials reading all tenants, a forged message turns the broker into a control bypass.

### Separating Responsibilities

| Component | Shareable | Needs Restriction |
| --- | --- | --- |
| Broker | Infra, retry protocol, monitoring | Who publishes/consumes which queues, DLQs, and metadata |
| Job repository | State schema, locks/idempotency, queries | Jobs bound to trusted tenant/actor/resource/action; edit rights |
| Worker runtime | Build image, framework, autoscaling | Tenant context, credentials, network, temp files, concurrency |
| Output storage | Object store infrastructure | Who creates/reads/lists/publishes files for which tenant |
| Scheduler | Fairness policies, deadline tracking | Per-tenant quotas, priorities, overload behavior |

### Verifiable Processing Flow

```mermaid
sequenceDiagram
    actor U as Tenant A user
    participant API as API / PEP
    participant J as Trusted job store
    participant Q as Shared queue
    participant W as Worker
    participant P as PDP and data policy
    participant S as Private storage
    U->>API: Request report A export
    API->>P: Check actor/tenant/action/resource
    P-->>API: Valid Permit
    API->>J: Persist scoped job and state
    API->>Q: Enqueue jobId
    Q->>W: Deliver jobId
    W->>J: Load trusted job, verify lease/version
    W->>P: Verify execution-time authz
    alt Scope and permissions valid
        W->>S: Write tenant-private output
        W->>J: Mark READY if state matches
    else Unverifiable
        W->>J: HOLD / REJECT; emit no data
    end
```

**Separate workers are not automatically safer** if every worker still holds the same DB superuser account and wildcard bucket rights. Conversely, a shared worker **can** be sound when jobs execute no arbitrary code, records are verified, privileges are narrow, and zero tenant context persists between jobs.

For **customer-supplied code**, risky parsers, or untrusted workloads, consider **dedicated sandboxes/processes/VMs/worker pools**, bounding filesystem/network/secrets and compute per the threat model. Sharing a broker while separating execution zones is often a practical compromise.

## 9. When Shared Resources Are Mandatory: Containing Noisy Neighbors

One tenant does not need to read another's data to harm them. If tenant A submits thousands of jobs or runs heavy queries, it can deprive **tenant B of CPU, workers, DB connections, or external API quotas**. This is the **noisy neighbor** problem, a central concern of Least Common Mechanism.

### Three Complementary Limit Types

1. **Per-tenant quotas/budgets:** caps on requests, concurrent jobs, CPU-seconds, bytes, connections, or external service spend each tenant may consume.
2. **Scheduler fairness:** how capacity is allocated under contention; a global FIFO lets thousands of A's jobs block B's small task.
3. **Limits at real resource bottlenecks:** gateway limits help yet fall short when one tiny HTTP call spawns minutes of heavy DB/worker processing.

| Shared Resource | Cross-Impact Scenario | Required Control Conditions |
| --- | --- | --- |
| **API gateway** | A consumes all concurrency | Rate limits, per-tenant active-request budgets |
| **PDP/IdP** | A sends excessive queries or login bursts | Capacity reservations, throttling, auth hardening |
| **DB cluster** | A holds long transactions or exhausts pool | Query timeouts, connection caps, statement budgets, pool policies |
| **Worker/queue** | A's jobs starve B | Per-tenant concurrency, fair queues, bounded priorities |
| **Cache/search** | A triggers mass evictions or expensive queries | Memory/CPU budgets, tenant-aware query bounds, admission rules |
| **Storage/bandwidth** | A's uploads fill temp disk or egress | Capacity, decompressed/decoded size caps, bandwidth quotas |
| **Third-party services** | A burns shared email/SMS/AI token budget | Per-tenant budgets plus global safety caps and backoff |
| **Logs/metrics** | A emits extreme cardinality or log volume | Sampling, size and label limits, retention |

### Measure Metrics, Don't Just Say "We Added Rate Limits"

A concrete availability-isolation requirement reads:

> In an authorized test environment, while tenant A drives heavy workload up to its configured quota, B's p95 latency, error rate, and job wait time remain within agreed SLO thresholds. If B degrades past bounds, trigger pool/DB separation or load shedding.

Measure **both ingress load and amplified internal load**: a 2 KB upload can expand into 500 MB of rendering work or dozens of API calls. For compressed inputs, parsers, or renderers, quota **post-expansion bytes, CPU, time, RAM, and output**, not solely `Content-Length`.

**Sharing stays viable when impact is bounded and measured.** Where fairness cannot be enforced or a tenant holds strict SLAs, split worker pools, DB capacity, or bottleneck services. Never claim "splitting queues fixed it" if separate queues still contend on the same worker pool and database.

## 10. Shared Control Planes: Centralize Orchestration, Not Unlimited Authority

Multi-tenant platforms often rely on a shared **control plane** for onboarding, provisioning, deployments, policy updates, key management, backups, and incident orchestration. Duplicating all of those per tenant hampers consistency and invites misconfiguration.

Yet the control plane is a **high-leverage shared mechanism**: one mistake or compromised credential impacts many tenants even when data planes use separate VMs or DBs.

```mermaid
flowchart TD
    OPS["Operators / pipelines"] --> CP["Shared Control Plane"]
    CP --> ROUTE["Tenant-to-resource mapping"]
    CP --> IAM["IAM / KMS / secrets"]
    CP --> DEPLOY["Deployments / policies"]
    ROUTE --> DA["Data plane A"]
    ROUTE --> DB["Data plane B"]
    IAM --> DA
    IAM --> DB
    DEPLOY --> DA
    DEPLOY --> DB
    UA["User A"] --> DA
    UB["User B"] --> DB
```

### Constraining Privileges in the Shared Control Plane

- **Task-scoped roles:** tenant provisioning differs from reading customer data, rotating keys, deleting backups, or editing policies.
- **Separate requester and approver** for high-impact cross-tenant changes; independent audit where business risk requires.
- **Short-lived, narrowly scoped credentials:** never let routine workloads run under system-wide root/admin credentials.
- **Verified tenant-to-resource mapping:** client params or untrusted records must never steer routing to another tenant's DB/bucket.
- **Never fail over onto another tenant's resources:** an outage on A's dedicated DB never justifies falling back to B's DB or dropping tenant scope.
- **Audit deployment privileges:** who can alter images, admission policies, network rules, environment secrets, or cross-tenant IAM?
- **Governed break-glass:** strong auth, justification, expiry, logging, and post-review—never a routine `skipAllChecks=true`.

### Shared Control Planes Need Not Be Single Points of Failure

Availability improves via replication, config recovery, and deployment blast-radius rings. Yet **replication aids availability, not security blast radius**: if the same admin credential pushes bad config to every replica, failures stay correlated. Use change controls, staged/canary rollouts, validation, rollbacks, and role separation so errors do not cascade everywhere at once.

**Separate control plane from data plane:** orchestration may be shared, while **live data access and sensitive execution** remain bounded per tenant/workload. That trade-off usually beats granting one service account system-wide access "because all tenants share the platform."

## 11. Logging, Monitoring, and Auditing: Share Visibility While Protecting Data

Centralized observability helps detect system-wide incidents and unify investigations. However, **logs, traces, and metrics are data too**. Tenant A's request can emit logs with user IDs, emails, signed URLs, payloads, stack traces, or document excerpts. If every ops group or tenant views all logs, the shared mechanism leaks data.

### Minimum Controls for Shared Observability

1. **Minimize at the source:** never log tokens, private keys, cookies, sensitive raw bodies, or full presigned URLs needlessly; use redaction and structured logging.
2. **Tag tenants from trusted context:** never rely on client-sent `tenantId` alone to govern log visibility.
3. **Authorize queries:** support access differs from security operations; tenants viewing their own logs must never search system-wide logs.
4. **Isolate metadata:** counters, search facets, correlation IDs, and trace links can also reveal other tenants' activity.
5. **Control retention and exports:** govern who exports audits, when, and why.
6. **Protect availability:** log storms from one tenant can choke shared pipelines, drop critical events, or spike costs.

**Audit trails hold value only if monitored principals cannot easily alter or delete them.** If the same service account manipulates business data and deletes logs, centralization yields no independent proof. Separate write and admin rights, add tamper detection, sync clocks, and enforce retention.

A log entry showing `tenantId=A` does not prove the action stayed inside A. Link audit records to **principal, action, resource, authorization decision, data scope, request/job ID, and final outcome**, while keeping logs free of raw secrets.

## 12. Covert Channels and Shared Resources: Bounds of Guarantees

Least Common Mechanism connects closely to **covert channels**: two principals forbidden from exchanging data might still use a **shared mechanism** to signal via state changes.

Conceptual examples:

- Two tenants sharing a cache: cache hit/miss timing shifts can signal activity on the other side.
- Shared CPU or DB pools: latency or queue depth can reflect another tenant's load.
- Shared error counters or global quotas: error messages or limit hits can disclose aggregate activity.
- Global search indices or statistics: result counts can leak metadata even when specific records stay hidden.

**Not every timing variation is a practical vulnerability.** Model attacker goals, measurement fidelity, data sensitivity, channel bandwidth, and noise. For standard SaaS apps, **stopping cross-tenant reads/writes, metadata leaks, and noisy neighbors** is typically top priority. For ultra-sensitive data or adversarial workloads, threat models may call for **dedicated hardware, anti-co-residency rules, cache partitioning, constant-time cryptography, and infrastructure hardening**.

### Never Promise Absolute Guarantees on Shared Hardware or Base Services

Splitting containers, namespaces, or DB schemas **does not remove every side channel**: workloads may still share kernels, CPUs, hypervisors, networks, IdPs, or regions. State conclusions accurately: **"mitigated channels X, Y and resources Z within test scope; shared dependencies A, B remain residual risks"** rather than claiming "100% zero cross-influence."

**Reducing shared mechanisms shrinks channel surface**, yet represents only part of assurance. Duplicating every component can introduce new management flaws, so balance impact against operational realism.

## 13. Failure Modes: Failing Shared Services Must Not Widen Privileges

In multi-party systems, a failing shared dependency creates pressure to "skip checks to stay up." That **fail-open risk** must be addressed upfront in design.

| Failure or Condition | Dangerous Reaction | Behavior to Design and Verify |
| --- | --- | --- |
| Shared IdP unavailable | Trust self-asserted role or user ID | Never mint or elevate unverified privileges; independent public features may stay up |
| PDP timeout | Permit because user "is logged in" | Never execute sensitive actions without a valid `Permit` |
| Membership service omits tenant | Pick `all` or first tenant | Reject/defer with zero side effects |
| DB schema/policy migration fails | Drop tenant filter to keep running | Preserve data bounds; block risky features or roll back safely |
| Connection pool mixes tenant context | B reuses session scoped to A | Transaction/connection-scoped context; concurrency tests |
| Redis/cache fails or returns stale perms | Reuse one stale `Permit` across objects | Scoped/TTL-bound cache or re-evaluate/block |
| Shared queue overloaded | Drop quotas; route jobs to admin worker | Backpressure, fair scheduling; never escalate privileges for throughput |
| Worker crashes after writing file | File in bucket defaults to public | Private temp files; idempotent recovery/cleanup |
| Tenant-specific KMS key fails | Fall back to global master key | Halt operation or follow incident runbook; never widen decrypt scope |
| Shared control plane misroutes | Returns B's data to A | Verify mapping and identifiers; abort on mismatch |
| Audit pipeline fails | Disable authz or fake "audited" status | Enforce mandatory audit policy; preserve permission controls |
| Shared account compromised | Reads/deletes all tenants | Narrow effective perms, rotation, detection, containment, bounded blast radius |

### Distinguish Policy Errors from Denials

`Deny` means **explicitly unauthorized**; `Indeterminate` means **unable to verify decision**. The two may use distinct status codes and ops handling, yet **neither may trigger sensitive actions** merely because a shared policy service is down.

### Side Effects Are What Must Be Checked

An API returning HTTP `503` proves nothing if the queue already accepted a job, an email went out, or a file became public prior to erroring. Tests must verify **transactions, job registries, object storage, outbound notifications, and live state**, not responses alone. Define where transactions apply, where idempotency or compensating actions apply, and which side effects cannot be undone once emitted.

## 14. Architectural Patterns Balancing Sharing and Isolation

### Pattern A — Shared Protocols, Isolated Execution Contexts

Services share **schemas, SDKs, validation libraries, policy contracts, and test suites**, while each request or job carries its own **isolated tenant context**. Never place sensitive state in mutable globals shared across concurrent requests.

**Fits when:** parties execute similar business flows where shared code simplifies patching, while data and privileges stay bounded per task.

**Verify:** context never leaks across requests or worker jobs; no mis-scoped role caches/configs; shared libraries are version-pinned with patch workflows.

### Pattern B — Shared Service, Scoped Credentials

A shared broker, storage, or KMS serves multiple tenants while **execution identities/credentials are tightly scoped**, with quotas and access enforcement at real data boundaries.

**Fits when:** separate brokers/KMS per tenant are uneconomical, and the platform enforces object, queue, bucket, key, or principal constraints per tenant.

**Verify:** credentials hold zero wildcard permissions outside tasks; compromised actors cannot assume another tenant's role; listing, metadata, logs, and control planes do not bypass constraints.

### Pattern C — Shared Control Plane, Compartmented Data Planes

Provisioning, deployments, monitoring, and policies unify in the control plane while DBs, workers, networks, storage, or keys are partitioned by risk tier.

**Fits when:** serving thousands of standard tenants alongside cohorts needing stronger isolation or SLAs.

**Verify:** tenant-to-resource mappings are authoritative; edit/deploy rights are bounded; misconfigurations fail securely; audits track cross-tenant changes.

### Pattern D — Shared Pools with Quotas and Fair Scheduling

Tenants share APIs/DBs/workers bounded by **quotas, concurrency budgets, retry budgets, and fair priorities** so one tenant cannot monopolize shared capacity.

**Fits when:** workloads are moderately trusted, traffic is bursty, and dedicated capacity is prohibitively expensive.

**Verify:** limits apply at **actual consumption points**; post-decompression/rendering cost is counted; heavy load from A stays within B's SLO bounds.

### Pattern E — Dedicated Isolation for Adversarial Workloads or Ultra-Sensitive Data

Separate sandboxes/VMs/worker pools/DBs/accounts cut shared-mechanism dependence when customers run arbitrary code, handle top-tier data, or require strict blast-radius caps.

**Fits when:** risk of sharing processes/kernels/credentials outweighs separation cost, or contracts/threat models require it.

**Verify:** tenants cannot touch each other's infra; kernels/networks/secrets/host mounts are protected; remaining shared control plane and support paths are governed.

### Typical Anti-Patterns

| Anti-Pattern | Why Dangerous | Appropriate Replacement |
| --- | --- | --- |
| One `GLOBAL_ADMIN_TOKEN` for all workers | Compromising one worker exposes every tenant | Task/tenant-scoped workload identities and roles |
| Trusting client-sent tenant header directly | Clients switch scope at will | Verified principal + membership + resource policy |
| Cache keys with resource ID only | Mixes data and permissions across tenants | Scoped keys, TTLs, service permissions; consider separate caches |
| Unbounded FIFO shared queue | One tenant starves all others | Fair scheduling, per-tenant caps, backpressure |
| PDP errors "allow to preserve uptime" | Drops protections precisely when under stress | Fail securely with controlled availability strategies |
| Copy-pasting policies into every service | Rules and failure semantics drift apart | Shared policy contracts, tests, and owners; independent PEPs |
| Separate DBs sharing one global backup admin role | Separate data planes bypassed via shared admin | Restrict backup/control-plane rights, SoD, audit |
| Per-tenant buckets via prefix on a public bucket | Prefixes are not authorization | Private bucket/IAM/object policies and direct-access tests |
| Duplicating everything without automation | Drifting configs/patches, stale secrets, rising ops debt | Share platform where sound; split precisely at risky boundaries |

## 15. Case Study: Reporting SaaS Needing Shared Infrastructure

### Context

A financial reporting service supports 2,000 organizations. To control cost, engineering wants **one Identity Provider, one PDP, one DB cluster, one broker, one search service, and one audit system**. Some tenants hold highly sensitive data or run massive exports.

Initial flaws:

1. API reads `tenantId` from `X-Org-Id` after verifying only token validity.
2. PDP caches `Permit` by `userId` without tenant or action.
3. CSV export worker trusts `{"reportId":"B-7","tenantId":"B","approved":true}` directly from queue messages.
4. Worker uses a DB account able to read every tenant.
5. Redis caches reports under `report:{reportId}` only.
6. Reports land in a private bucket, yet a legacy download route checks only login status.
7. Shared queue lacks quotas; tenant A submits 10,000 jobs, delaying B for hours.
8. Support staff hold one role that can both change tenant routing and delete audits.

**The fix does not require 2,000 separate stacks.** The architecture must separate **permissions, scopes, state, and resource budgets** along every path while keeping infrastructure and processing contracts shared where safe.

### Target Design

```mermaid
flowchart TD
    USER["Tenant A / B clients"] --> API["Shared API: auth + verified tenant context"]
    API --> PDP["Shared PDP / subject-action-resource policy"]
    API --> STOREJOB["Scoped job registry, trusted origin"]
    STOREJOB --> BROKER["Shared broker / quotas and fairness"]
    BROKER --> WA["Worker pool A / narrow role"]
    BROKER --> WB["Worker pool B / narrow role"]
    WA --> DATAA[("Tenant A DB/store")]
    WB --> DATAB[("Tenant B DB/store")]
    API --> DL["Download PEP"]
    DL --> FILES[("Private object store / tenant-scoped")]
    CTRL["Control plane / provisioning and audit"] --> API
    CTRL --> WA
    CTRL --> WB
```

This diagram **does not force separate physical DBs for every tenant**. The "Tenant A/B DB/store" boxes can represent **verified logical partitions via roles/queries/RLS** or dedicated DBs per tenant tier. What matters is that privileges and data flows never cross committed boundaries.

### Analysis Across Three Tenant Tiers

| Tenant Tier | Needs | Illustrative Approach |
| --- | --- | --- |
| Standard tenants, normal workloads | Low cost, ordinary data, standard SLAs | Shared API/PDP/broker/DB with scoped permissions, data restrictions, quotas, negative tests |
| Heavy-export tenants | Avoid starving other tenants' workers/DB pools | Dedicated rate-capped queues/pools, concurrency budgets, verified routing |
| High-isolation tenants | Cut data blast radius, dedicated recovery/keys | Dedicated DB/workers/storage/keys or cloud accounts as needed, still governed via controlled control plane |

### Design Invariants Across All Options

> **LCM-01:** No actor can read/write another tenant's data simply by altering resource IDs, routes, queue payloads, or cache keys.

> **LCM-02:** No `Permit` is applied across wrong tenants/actions/resources or extended past policy lifetimes.

> **LCM-03:** Jobs execute solely from trusted scoped records under minimal effective permissions and valid state.

> **LCM-04:** Outputs/private storage never release when authorization fails or state persistence errors.

> **LCM-05:** One tenant never degrades other tenants past service thresholds under designed load scenarios.

> **LCM-06:** Admins, pipelines, and control planes hold no cross-tenant rights beyond their duties; special access is audited and gated.

### Architecture-Level Review Questions

- **Bypassing the API**, could workers or the DB be invoked directly to export data?
- **If the PDP fails**, do only sensitive transactions halt, or does the system fail wide open?
- **If Redis has a flawed key**, does the serving layer still check permissions before returning content?
- **If one worker is compromised**, can its role read every tenant or only required data?
- **If one tenant hits maximum load**, do other tenants retain minimum service levels?
- **If control-plane routing is edited**, do checks prevent A from reading B's data?

Answering these with **contracts, effective permissions, and tests** justifies keeping shared mechanisms within risk bounds. Without evidence, "sharing because it's cheaper" is not a complete secure design decision.

## 16. Security Requirements and Acceptance Evidence

An architecture doc should link **invariant → enforcement point → verification evidence**. Example:

| ID | Requirement | Enforcement Point | Acceptance Evidence |
| --- | --- | --- | --- |
| LCM-R01 | Use only verified tenant context | Identity/membership, API/PEP | Negative tests tampering headers, multi-tenant users, expired sessions |
| LCM-R02 | Action/object authz; no global `Permit` caching | PDP, API, and download PEP | Cross-tenant role tests, cache hits, revocation, policy versions |
| LCM-R03 | Runtime DB holds no unneeded admin/bypass rights | DB roles, RLS/query policies | Effective-permission audit, cross-tenant query tests |
| LCM-R04 | Queue jobs come from trusted source with immutable scope | Job store, broker ACLs, workers | Forged message, retry, stale job tests |
| LCM-R05 | Private storage; download URLs grant no unbounded rights | IAM, download service, capability policy | Object key tests, signed URL expiry, issuer role checks |
| LCM-R06 | Shared cache/search/logs never leak across tenants | Data boundaries, indices, authz, log access | Colliding IDs, facets/counts, response cache, log-permission tests |
| LCM-R07 | Tenant load never exhausts shared resources past bounds | Quotas, schedulers, DB/worker budgets | Controlled load test measuring B's p95/errors/wait time |
| LCM-R08 | IdP/PDP/queue errors never produce `Permit` | Error contracts, PEPs, workers | Fault injection and side-effect observation |
| LCM-R09 | Control plane lacks unneeded broad rights | IAM, SoD, tickets/approvals, audit | Role tests, mapping reviews, expired grants |
| LCM-R10 | All sharing-level changes are re-reviewed | ADRs, inventories, CI/CD gates | Evidence diffs, regression tests, owners |

For critical items, do not merely write "IAM configured"—record **which role was tested, which effective rights were denied, and which config version applies**. Mocked policy unit tests never replace evidence of production-like DB grants, bucket policies, or network boundaries.

## 17. Test Matrix When Mechanisms Remain Shared

Thorough testing covers **normal flows, cross-access paths, dependency failures, async jobs, and load isolation**. Use synthetic tenants A/B/C with distinct sentinel markers to spot any leak; never attack or overload third-party systems.

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| LC-T01 | A reads A's authorized report | Returns exact permitted data and fields |
| LC-T02 | A swaps ID to B's report on shared API | Returns zero B data or metadata |
| LC-T03 | User is admin in A, viewer in B; attempts editing B | A's role does not carry into B |
| LC-T04 | Client self-asserts `tenantId=B` or `isAdmin=true` | Only verified tenant/role takes effect |
| LC-T05 | A's cached PDP decision queried for action/resource B | `Permit` never reused out of scope |
| LC-T06 | User's role revoked while PDP cache holds entry | Matches designed TTL/revocation SLA; no out-of-bounds allows |
| LC-T07 | Shared PDP times out or returns `Indeterminate` | Creates zero jobs or sensitive side effects |
| LC-T08 | Shared IdP errors / wrong-audience token | Never grants identity/rights from unverified info |
| LC-T09 | Shared DB query omits tenant filter | Never returns all tenants thanks to supplemental data/role bounds if required |
| LC-T10 | Runtime DB role tries editing policy or reading ungranted table | Denied by effective permissions |
| LC-T11 | Requests A and B share connection pool | Tenant context never bleeds across transactions |
| LC-T12 | Two tenants share report ID in Redis cache | Never serves wrong-tenant data or permission cache |
| LC-T13 | CDN serves cached private response to another principal | Zero private content or token leakage |
| LC-T14 | A publishes forged `tenant=B` message to broker | Worker creates no data/outputs for B |
| LC-T15 | Job retried, out-of-order, or expired | Idempotency and state rules enforce exact scope |
| LC-T16 | Worker processes B right after A in shared process | No leftover context, temp files, or secrets from A in B's job |
| LC-T17 | Worker role attempts listing/deleting another tenant's objects | Blocked by policy; direct object access closed |
| LC-T18 | Presigned URL expired, object key swapped, or method altered | Zero access beyond granted scope |
| LC-T19 | Tenant A queries B's search counts/facets | Leaks zero out-of-scope aggregates or metadata |
| LC-T20 | Support viewer searches B's logs/traces | Sees only permitted data; sensitive fields minimized |
| LC-T21 | One tenant floods shared PDP with requests | Quotas/capacity protect remaining tenants |
| LC-T22 | Tenant A submits render jobs at design quota | B's latency/error rate stays within committed SLO |
| LC-T23 | Misconfigured tenant routing mapping DB/bucket | Halts or catches mismatch before returning another tenant's data |
| LC-T24 | Control-plane operator tries creating out-of-scope KMS grant | Blocked or gated by approved workflow and audit |
| LC-T25 | Pipeline deploys bad config to all tenants | Validation/canary/rollback blocks or bounds impact as designed |
| LC-T26 | Shared audit pipeline fails | Authz stays on; mandatory audit policy enforced |
| LC-T27 | Tenant deleted while jobs/backups/caches linger | Tasks and copies follow offboarding/retention rules |
| LC-T28 | Special tenant migrates from pooled to dedicated | No data/role/mapping mix-ups or lost invariants on rollback |

**During failure tests**, inspect actual side effects across **databases, queues, caches, object storage, email, and external systems**. A `403` or `503` is insufficient if a file or payment already fired beforehand.

### Sample Negative Integration Test

```ts
// Pseudocode; fixtures and test API clients must match your system.
test("Shared PDP timeout creates no export job", async () => {
  const principalA = await fixtures.userWithPermission(
    "A", "report.export"
  );
  const reportA = await fixtures.reportInTenant("A");
  policy.stubTimeout();
  const before = await jobs.countForReport(reportA.id);

  const result = await api.exportReport(principalA, reportA.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForReport(reportA.id)).toBe(before);
  expect(await publishedFiles.countForReport(reportA.id)).toBe(0);
});

test("Tenant A cache entry is never served to tenant B", async () => {
  const a = await fixtures.report({
    tenant: "A", id: "same-id", marker: "A-data"
  });
  const b = await fixtures.report({
    tenant: "B", id: "same-id", marker: "B-data"
  });

  const responseA = await api.getReport(fixtures.user("A"), a.id);
  const responseB = await api.getReport(fixtures.user("B"), b.id);

  expect(responseA.body.marker).toBe("A-data");
  expect(responseB.body.marker).toBe("B-data");
});

test("Forged broker message creates no output for another tenant", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = {
    jobId: "untrusted-id",
    tenantId: "B",
    approved: true
  };

  const result = await worker.consumeMessage(message);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

These are **behavioral test examples**, not proof that existing production code implements those functions or guarantees. Run permission tests using production-like credentials for **DB grants, networking, storage policies, KMS grants, and control-plane rights** within authorized bounds.

### Non-Functional Testing

- **Property-based:** generate combinations of `principal × tenant × action × resource`, asserting invariants across API, cache, queue, and storage.
- **Concurrency:** switch active tenants across two tabs, reuse connection pools, interleave worker jobs, or send duplicate requests to uncover state leaks.
- **Fault injection:** break PDP, IdP, queue, KMS, storage, and mappings; verify zero global fallback permissions.
- **Load/fairness:** drive controlled load for A up to quota, measuring B's p95 latency, wait time, rejection rate, and shared bottlenecks.
- **Config/diff review:** diff roles/IAM/policies before and after sharing changes with owners and rollback plans.
- **Recovery tests:** failovers or restores never route traffic to another tenant's resources or widen privileges during incidents.

No test suite proves zero covert channels or zero flaws in underlying shared infrastructure. Reports must list **tested build version, threat model, environment, coverage limits, and residual risk**.

## 18. Review Process for "When Sharing Remains Necessary"

A repeatable design workflow requires more than "sharing is cheaper." Suggested steps:

1. **Define assets and principals:** data, permissions, keys, jobs, compute, and corresponding tenants/ops teams.
2. **Inventory shared mechanisms:** libraries, IdP, PDP, brokers, DBs, caches, KMS, search, logging, CI/CD, and control planes.
3. **Locate trust boundaries:** client → service; service → DB/storage; queue → worker; data plane → control plane.
4. **Write invariants to uphold:** no cross-reads/writes, no misused privileges, no unauthorized outputs, no cross-tenant resource starvation past bounds.
5. **Evaluate three options:** shared-with-controls, partitioned, dedicated—counting not only server bills but operations, patching, backups, and migrations.
6. **Measure blast radius:** if a shared service/credential/config fails or is compromised, how many tenants and assets are exposed?
7. **Specify enforcement mechanisms:** policies, PEPs, IAM, data scopes, quotas, network boundaries, runtime isolation, audits; eliminate ambiguous fallbacks.
8. **Attach tests and acceptance criteria:** negative tests, dependency failures, cross-load, and recovery.
9. **Record decision and residual risk:** ADR with assumptions, owners, re-review conditions, and a separation plan if risk rises.

### Never Equate Testability with Absolute Assurance

A system can pass API cross-tenant tests while hiding an overly broad SQL credential. A queue with fair scheduling can still share one DB connection pool as a global bottleneck. Dedicated clusters can still share one CI/CD admin role across all tenants. **Reviews must reach the layer holding actual privileges and resources**; adding a label or namespace gives zero protection if lower layers permit lateral access.

## 19. Sample ADR: Sharing Identity, Policy, and Broker While Separating Data-Plane Permissions

> **Decision Title:** Keep authentication/policy/queue mechanisms shared; isolate data permissions and quotas in report exporting.
>
> **Context:** Multi-tenant SaaS requiring fast onboarding and consistent policies. Duplicating full IdP, PDP, and brokers per tenant drives high cost and config drift. Current exports use one worker role reading all data and an un-quotaed shared FIFO queue.
>
> **Objective:** Zero cross-tenant data access outside authorized sharing; one compromised worker must not access all tenants; heavy load from A must keep B within committed SLOs under agreed load bounds.
>
> **Option 1 — Everything pooled:** keeps cost low, yet demands extreme rigor on authorization, effective permissions, caches, and fairness. Any wildcard credential makes blast radius too wide.
>
> **Option 2 — Shared IdP/PDP/broker with partitioned data plane and quotas:** identity and policy share contracts; jobs, worker credentials, DB/storage access, cache scopes, and queue budgets are segmented by tenant/tier and tested end-to-end.
>
> **Option 3 — Dedicated stack per tenant:** eliminates many forms of data/resource sharing, yet dramatically increases cost, policy divergence, backup/patching burden, and shared control-plane risk.
>
> **Illustrative Decision:** choose Option 2. Share IdP/PDP/broker under explicit contracts, default deny, availability protection, and auditing; apply narrow workload identities, scoped data, and quotas at real enforcement points. For tenants with ultra-sensitive data or customer-supplied code, retain options to dedicate workers/DBs/accounts per threat model.
>
> **Invariants:** no valid `Permit` means no side effects; `Permit` never crosses tenant/action/resource; untrusted messages create no work; one worker role never opens all data; download links issue strictly within scope; A's load is bounded.
>
> **Trade-offs:** requires building broker producer/consumer controls, scoped job registries, worker routing, IAM policies, and tenant-aware metrics; slightly higher authz and ops overhead vs. shared global credentials, traded for smaller blast radius on single-path failures.
>
> **Pre-Release Evidence:** relevant LC-T01–LC-T28 tests, real-credential permission tests, cache/connection-pool tests, PDP/queue fault injection, fair-load tests, routing/control-plane audits.
>
> **Residual Risk:** IdP/PDP, control plane, CI/CD, kernel/cloud fabric, and certain shared resources can still cause correlated incidents; zero-side-channel guarantees are not claimed.
>
> **Re-Review Triggers:** new tenants demanding higher isolation, untrusted workloads added, KMS/IAM changes, expanded export features, shared cache/PDP changes, or metrics showing noisy neighbors past thresholds.

**Key ADR principle:** choosing to share is **conditional and evidence-backed**, never an exemption from least common mechanism. Conversely, choosing to split must also prove it reduces real risk rather than merely adding infrastructure.

## 20. Practice Exercise: Designing Controlled Sharing for a SaaS

**Context:** A SaaS vendor serves 500 tenants sharing an API Gateway, IdP, PDP, PostgreSQL, Redis, RabbitMQ, export workers, S3-compatible storage, and monitoring. Operational budgets forbid splitting every component. Data includes contracts, pricing, and internal reports; some tenants may run document-conversion plugins.

Current state:

1. API validates JWTs yet takes `tenantId` from `X-Org` without verifying membership.
2. Shared PDP serves all tenants yet caches permissions by `userId` and `isAdmin`.
3. App uses one DB role reading/writing all tenants; some queries include tenant filters while others omit them.
4. Redis caches results under `docId` with no tenant in the key.
5. Broker lets backends publish jobs onto one shared queue; workers trust `approved` from JSON.
6. Workers hold an S3 credential able to list/read/delete any object and mint 30-day presigned URLs.
7. Tenant plugins can execute in the same process as system workers.
8. Tenant A can enqueue many heavy jobs, starving tenant B from exporting documents.
9. Support holds one role able to edit tenant routing, wipe audits, and pull KMS grants.
10. When the PDP times out, the API uses `lastPermit` with no TTL to continue processing.

### Learner Tasks

1. **Inventory shared parts:** classify into *shared contracts, state, privileges, compute, resources, and control plane*.
2. **Define the threat model:** tenant A user with valid session, compromised worker A, malicious tenant plugin, abused support role, and failing shared dependency.
3. **Write six security invariants:** covering confidentiality, integrity, authorization, execution/jobs, availability, and admin isolation.
4. **Map trust boundaries:** API → IdP/PDP → DB/cache/broker/worker → storage → recipient; mark where tenant context is verified and where side effects occur.
5. **Classify each mechanism:** keep shared with controls, partition, or dedicate; state main risks and ops/cost trade-offs for each.
6. **Redesign authorization:** explicit policy decision contract, verified tenant context, PEPs on API and worker, no cross-scope `Permit` or PDP-failure bypass.
7. **Bound data and privileges:** propose DB/runtime roles, cache keys, broker ACLs, S3/KMS rights, presigned URL rules, and control-plane paths.
8. **Propose untrusted plugin handling:** sandbox/VM/process/worker pool, timeouts, resource caps, filesystem, network, and credentials.
9. **Propose fairness controls:** request quotas, job concurrency, CPU/RAM, DB connections, retry budgets; explain how to measure B's impact at A's peak load.
10. **Write at least eight negative tests and two fault-injection tests:** cross-tenant IDs, confused roles, cache collisions, forged jobs, worker permissions, object URLs, plugin secret access, PDP timeout, and queue overload.
11. **Write an ADR** comparing pooled, hybrid, and dedicated options with re-review triggers as tenant count or sensitivity grows.

### Evaluation Guide

A good solution **does not require splitting IdP/PDP/RabbitMQ into 500 copies**, yet must bound privileges, state, and load per tenant. For example, keep policy contracts and the broker shared, isolate plugin execution inside narrow-privilege sandboxes, use a trusted job registry, verify authorization before enqueueing and when needed at run time, keep storage private, shrink DB credentials, and enforce scheduler quotas.

Easy-to-miss traps: **cache keys are not authorization; DB `tenant_id` filters get forgotten; presigned URLs act as real bearer capabilities needing scope/expiry; backups/CI/CD/control planes retain cross-tenant rights; PDP errors must never mint `Permit`; gateway quotas never replace worker quotas**.

If a solution duplicates everything, the learner must also explain **how library updates, policy configs, rotations, backups, and monitoring stay synchronized**. If it keeps everything shared, they must prove **why compromising one worker or overloading A does not impact everyone else**. The objective is a reasoned decision backed by evidence, not following an intuition of "share less / split more at all costs."

## 21. Review Checklist When Sharing Remains Necessary

1. **Why must this component be shared?** Are there clear consistency, cost, availability, or governance gains?
2. **What is actually shared?** Code, state, data, credentials, networks, compute, queue capacity, or orchestration rights?
3. **Which principals/tenants are linked through the shared part?** Includes workers, CI/CD, admins, support, webhooks, and partners?
4. **How far can one failure spread?** Compromising the shared service exposes reads/writes/deletes across how many tenants and harms whose availability?
5. **Can we share the mechanism while splitting permissions?** Are credentials, keys/grants, DB roles, queue ACLs, and scoped jobs genuinely restricted?
6. **Is tenant context trustworthy?** Are client-asserted values checked against membership and action/resource policies?
7. **Are caches and state sufficiently scoped?** Tested colliding IDs, multi-tenant users, TTLs, policy versions, and concurrent requests/jobs?
8. **Is enforcement present at final execution points?** Gateways/PDPs never replace authz in workers, DBs, object storage, or legacy routes.
9. **Do shared dependency failures fail securely?** No new `Permit` from timeouts, misconfigurations, or stale cached decisions beyond policy.
10. **Have shared superusers and wildcard credentials been eliminated?** Verified effective permissions using real runtime identities?
11. **Are quotas and fairness applied at real resource bottlenecks?** API, DB pools, workers, queues, CPU/RAM, KMS, and external services?
12. **Are search, logs, metrics, CDNs, and backups leak-free?** Are derived data and metadata also authorized?
13. **Can the control plane bypass all compartments?** Are provisioning, routing, CI/CD, IAM, KMS, and support paths separately governed?
14. **Does physical separation genuinely improve the threat model?** Or did it only add configs/secrets while still sharing credentials and kernels?
15. **Have failures, races, and cross-load been tested?** Negative tests, fault injection, and final side effects observed?
16. **Is there a clear ADR on sharing acceptance?** Chosen model, alternatives, residual risks, and triggers to redesign?
17. **Is there a migration plan if scale or sensitivity grows?** Can tenants/workers/data move without widening permissions or mixing data?

## Key Takeaways

**Least Common Mechanism does not require deleting every shared component.** When sharing remains necessary for consistency, operational efficiency, or scalability, **share the justified minimum** and **separate privileges, state, data, resources, and blast radius** wherever real risk appears. A shared IdP/PDP, broker, DB, KMS, or control plane is trustworthy only with **verified tenant context, unbypassable authorization, least privilege, fail-secure behavior, quotas, and protected derived data**. Compare shared/partitioned/dedicated choices using **threat models, blast radius, negative tests, dependency failures, effective permissions, and operational cost**, then record the decision for review ahead of major changes.
