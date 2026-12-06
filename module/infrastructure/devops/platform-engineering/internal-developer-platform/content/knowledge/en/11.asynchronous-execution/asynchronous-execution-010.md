# Limiting Concurrency, Quotas, and Automation Blast Radius

In an **Internal Developer Platform (IDP)**, developers can create services, choose templates, provision databases, spin up preview environments, and deploy applications without filing manual tickets. Yet each self-service request can trigger dozens of calls to Git providers, Kubernetes, CI, cloud APIs, and the service catalog. When hundreds of teams submit requests at once, **automation must never amplify load or expand impact beyond approved boundaries**.

Suppose the IDP runs a `CreatePreviewEnvironment` workflow: clone a template, create a namespace, provision a small database, deploy the application, and set an auto-cleanup timer. A scheduler bug suddenly marks 500 jobs `READY` after a system restart. If every worker provisions immediately, the cloud account hits quotas, the Kubernetes API server saturates, costs spike, and automated cleanup risks deleting namespaces outside the workflow.

This problem is not solved by scaling workers infinitely. You need **concurrency limits**, **quotas and budgets**, **rate limiting and backpressure**, and explicit **blast-radius boundaries** scoped by tenant, environment, operation type, resource, and execution privilege.

Within the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the goal is designing the IDP as **a reliable internal product**: the service catalog tracks owners, templates supply safe defaults, the self-service API rejects or queues with clear reasons, policy guardrails bound permissions and spend, and the platform team measures developer experience under load.

## 1. End-to-end scenario: 500 preview environment requests

A preview environment might include:

| Step | Resource or system | Potential cost / load |
| --- | --- | --- |
| `Validate` | Identity, service catalog, policy | CPU/DB for checks, quota lookups |
| `Repository` | Git provider | API rate limits, temporary repo or branch |
| `Pipeline` | CI provider | API requests, runner minutes |
| `Namespace` | Kubernetes | API writes, namespace/quotas/RoleBindings |
| `Database` | Cloud provider | Database instance, storage, network, hourly cost |
| `Deploy` | Kubernetes/GitOps | API writes, Pod CPU/memory, image pulls |
| `Ready` | Kubernetes/readiness | Watches or polling |
| `Cleanup` | Kubernetes/cloud/Git | Delete/revoke calls, data and privilege risk |

Initial bounds for an illustrative design:

- Platform-wide, at most 40 side-effect steps run concurrently.
- Each tenant can run at most 4 active preview-creation workflows, even if it submits 100 requests.
- Each cloud account allows at most 5 concurrent database creates and 10 requests/second per measured limits.
- Total live previews per team carry their own quota, distinct from job concurrency quota.
- Production cleanup never runs automatically on a TTL schedule alone; it obeys ownership, data policies, and approval gates.
- Post-outage retries use backoff/jitter and budgets so they do not multiply load on providers.

These numbers **only illustrate the thought process**; choose real thresholds from measured latencies, provider quotas, developer demand, priorities, SLOs, and platform capacity.

~~~mermaid
flowchart TD
    U["Developer or CI sends request"] --> API["Self-service API"]
    API --> P{"Authentication, policy, scope"}
    P -->|Denied| DENY["403/422 or action required"]
    P -->|Valid| Q{"Quota and budget sufficient?"}
    Q -->|Insufficient| LIMIT["409/429 or adjust request"]
    Q -->|Sufficient| J[("Durable job + quota reservation")]
    J --> S["Tenant-fair scheduler"]
    S --> C{"Global/tenant/provider concurrency"}
    C -->|No slot yet| WAIT["WAITING_CAPACITY"]
    WAIT --> S
    C -->|Slot granted| W["Least-privilege worker"]
    W --> T["Git / Kubernetes / cloud / CI"]
    T --> O["Observe, reconcile, persist state"]
    O --> J
~~~

Notice that **"authorized to submit a request" differs from "has budget to provision resources" and also differs from "has an execution slot right now."** The API and scheduler should surface these three decisions with distinct states.

## 2. Distinguishing concurrency, rate, quota, budget, and blast radius

| Concept | Question it answers | Example unit | Failure if misused |
| --- | --- | --- | --- |
| **Concurrency limit** | How many tasks are actively running right now? | 5 concurrent `CreateDatabase` calls | One worker can fire excessive requests over time despite low concurrency |
| **Rate limit** | How many requests start within a time window? | 10 requests/sec to provider | Low rate does not stop long-running jobs from piling up slots |
| **Resource quota** | Total resources allowed to remain occupied? | 20 live preview DBs per team | Finished jobs still leave resources consuming quota until deleted |
| **Budget** | Cost or consumption cap over a period? | CPU-hours/day, monthly spend | Count-only quotas ignore lifetimes and expensive tiers |
| **Queue capacity** | How many pending requests can wait? | 1,000 queued jobs | Unbounded queues turn outages into multi-day backlogs |
| **Deadline/TTL** | Maximum lifetime of a job or resource? | Preview expires after 24 hours | TTL does not replace delete authorization and data protection |
| **Blast radius** | If automation misbehaves, what is the maximum impact? | One tenant, one dev account, owner-tagged resources | `cluster-admin` risks the entire cluster even on a single job |

**Concurrency limits are not resource quotas.** A database provisioning call finishing in 30 seconds frees the worker slot, yet the database stays alive and incurring charges. Conversely, remaining resource quota does not mean the cloud API can handle 200 concurrent creates.

Make at least three independent decisions:

1. **Admission:** is the request valid in schema, permissions, and budget to be accepted?
2. **Dispatch:** is an accepted job allowed to start *right now*?
3. **Lifetime management:** are created resources still valid, within quota, and ready for renewal, cleanup, or handoff?

## 3. Why adding workers can slow the system down

Raising concurrency increases throughput at first. Past a saturation point, shared resources bottleneck:

- Cloud APIs return `429`, driving retries up.
- Kubernetes API server and admission webhooks absorb heavy write load.
- CI providers run out of runner slots; jobs queue and time out.
- Job-store database suffers row-lock contention; transaction latency climbs.
- Workers hold too many sockets/memory, triggering OOMs and restarts.
- Retries compete with fresh work, sparking a **retry storm**.
- Requests sharing one credential exhaust account-wide limits.

~~~mermaid
flowchart LR
    A["Add more workers"] --> B["More concurrent requests"]
    B --> C{"Dependencies have capacity?"}
    C -->|Yes| D["Throughput improves"]
    C -->|No| E["429 / timeouts / contention"]
    E --> F["Retries rise and jobs hold slots longer"]
    F --> B
    E --> G["Latency and failure rate degrade"]
~~~

Little's Law gives an *approximate* sanity check in steady state:

\[
L = \lambda W
\]

Where `L` is average items in the system, `λ` is average throughput (jobs/second), and `W` is average time a job spends in the system (seconds). At 2 jobs/sec averaging 10 seconds each, expect roughly 20 concurrent jobs **when steady-state assumptions hold**.

Never use this formula to scale workers blindly. Separate **queue wait**, **service time**, **external waiting**, **retries**, and **resource utilization**; during instability or heavy-tailed runtimes, averages hide severe tail latency.

## 4. Admission control: block or delay before causing side effects

At intake, the IDP API should check everything determinable upfront:

- **Identity and tenant:** is the caller allowed to create previews for this service/environment?
- **Service catalog:** which team owns the service, and are template/owner valid?
- **Schema:** are CPU, memory, database tier, region, and TTL within allowed sets?
- **Policy:** registries, networking, cloud regions, production data rules, and approval gates?
- **Quota:** how many preview resources does the team hold, and would this exceed limits?
- **Budget:** does current period spend allow provisioning this tier?
- **Idempotency:** does the same key and payload match an already-accepted operation?
- **Capacity:** can the bounded queue accept another job with a realistic SLA?

Example request format:

~~~http
POST /v1/preview-environments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: preview-pr-2718
Content-Type: application/json

{
  "service": "billing-api",
  "pullRequest": 2718,
  "databaseTier": "small",
  "ttlHours": 24
}
~~~

Response once **durably committed**:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_preview_2718
Content-Type: application/json

{
  "operationId": "op_preview_2718",
  "status": "WAITING_CAPACITY",
  "reasonCode": "TENANT_CONCURRENCY_LIMIT",
  "message": "Request accepted and queued for an execution slot."
}
~~~

`202` does **not** mean a worker slot was granted or the resource is ready. If queue capacity or budget cannot safely accept the request, reject immediately with clear codes and remediation per contract instead of letting jobs sit indefinitely.

### Distinguishing rejection types

| Situation | Suggested code/contract | Client action |
| --- | --- | --- |
| Missing/invalid payload fields | `400/422` + field errors | Fix request |
| Caller lacks permission | `403` or non-disclosing denial | Request access / adjust scope |
| Request exceeds resource quota | `409/422` with `QUOTA_EXCEEDED` per contract | Reduce footprint or request quota |
| API rate-limiting caller | `429` with `Retry-After` if applicable | Wait; do not spam requests |
| System overloaded, rejecting new work | `503` with retry guidance | Wait; keep idempotency key on retry |
| Valid job accepted, no execution slot yet | `202` + `WAITING_CAPACITY` | Poll operation ID |
| Resource busy with another operation | `409` or queued `202` per conflict policy | Track active operation or wait |

No single HTTP status mapping is mandatory for every internal rule; what matters is **distinguishing input/permission/quota failures from temporary capacity limits** and discouraging clients from resubmitting already-accepted jobs.

## 5. Multi-dimensional concurrency limits

One global limit is usually too coarse. Execution typically needs permits across multiple dimensions:

| Dimension | Example limit | What it protects |
| --- | --- | --- |
| **Global worker pool** | Max 40 side-effect steps | IDP CPU/memory and overall stability |
| **Tenant/team** | Max 4 active provisioning workflows | Fairness; keeps one team from starving others |
| **Operation type** | Max 6 DB provisioning steps | Expensive/slow tasks cannot consume the entire pool |
| **Provider account/credential** | Max 5 API writes and 10 req/s | Shared cloud-account rate and concurrency caps |
| **Region/cluster** | Max 8 namespace updates per cluster | Kubernetes control-plane capacity |
| **Environment** | Low production concurrency + strict review | Limits blast radius on critical workloads |
| **Resource key** | Max 1 writer per `service/env` | Prevents conflicting concurrent mutations |
| **Security action class** | Max 1 approved destructive cleanup per scope | Bounds impact of high-risk actions |

~~~mermaid
flowchart TD
    J["Job: create preview DB"] --> A{"Global slot free?"}
    A -->|No| W["WAITING_CAPACITY"]
    A -->|Yes| B{"Tenant slot free?"}
    B -->|No| W
    B -->|Yes| C{"Provider/account slot free?"}
    C -->|No| W
    C -->|Yes| D{"Resource lock + policy valid?"}
    D -->|No| W
    D -->|Yes| E["Claim + execute"]
~~~

A step must never hold 3 slots while **blocking indefinitely for a 4th slot**, risking deadlocks and wasted capacity. Use an **admission arbiter** acquiring all needed permits atomically, or acquire permits in a consistent order with timeouts and owner-checked releases. Let the scheduler re-evaluate claimable work when one pool backs up.

### Limit by resource, not just task name

Two `Deploy` jobs for independent services can run in parallel. Two `Deploy` jobs for the same `billing-api/dev` need version conflict rules. A `ProvisionDB` job may consume **both a cloud-account slot and team budget**. Separating control keys provides safety without unnecessary global serialization.

## 6. Semaphores and token buckets solve different problems

A **semaphore** bounds how many tasks run concurrently. A **token bucket** bounds the rate of initiating requests over time while allowing controlled bursts.

### Semaphores for concurrency

~~~text
provider-db-create semaphore: capacity = 5

Active:
  job-A: 1 permit
  job-B: 1 permit
  job-C: 1 permit
  job-D: 1 permit
  job-E: 1 permit

job-F: WAITING_CAPACITY, has not called CreateDatabase
~~~

Permits need **owners, leases, and crash recovery**. If permits live only in an in-memory `activeCount`, two schedulers can both exceed the cap. If a killed worker never releases its permit, capacity leaks; if decremented prematurely while the external call runs, actual concurrency exceeds the cap. For async provider operations, specify whether the permit covers **request submission**, **in-flight provisioning**, or **resource existence**—three distinct semantics.

### Token buckets for request rates

Suppose a provider allows 10 requests/sec with bursts up to 20. The bucket has:

- `capacity=20` tokens;
- `refillRate=10 tokens/sec`;
- each request consumes 1 token (or weighted cost);
- when empty, requests wait until refilled or get rejected.

Basic formula:

\[
tokens(t)=\min\bigl(capacity,\; tokens(t_0)+refillRate \times (t-t_0)\bigr)
\]

Tokens must be consumed **atomically** on admission. A batch of 100 requests across workers must never all read "20 tokens available" and proceed simultaneously.

~~~yaml
# Illustrative config, not default Redis/queue-engine schema.
providerRateLimit:
  key: "cloud-account:dev-a"
  capacity: 20
  refillPerSecond: 10
  costPerCreateDatabase: 2
  maxConcurrentCreateDatabase: 5
~~~

Charging 2 tokens per `CreateDatabase` weights by **API cost**, yet still requires separate resource quotas and concurrency caps. These values are hypothetical examples, not real cloud provider limits.

**Rate limits do not replace concurrency caps:** if each call takes 30 seconds, starting 10 requests/sec produces roughly 300 in-flight requests at steady state. Conversely, concurrency 5 does not bound request/sec if calls return in 10 milliseconds.

## 7. Distributed concurrency: atomic permits and crash recovery

Across multiple schedulers/workers, coordinate concurrency through durable state or a dedicated rate-limiting service. One pattern uses a **permit lease table**:

~~~sql
-- Illustrative PostgreSQL.
CREATE TABLE execution_permits (
    permit_id      UUID PRIMARY KEY,
    pool_key       TEXT NOT NULL,
    operation_id   UUID NOT NULL,
    step_key       TEXT NOT NULL,
    owner_id       TEXT NOT NULL,
    lease_until    TIMESTAMPTZ NOT NULL,
    fence          BIGINT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (pool_key, operation_id, step_key)
);

CREATE TABLE capacity_pools (
    pool_key       TEXT PRIMARY KEY,
    max_active     INTEGER NOT NULL CHECK (max_active >= 0),
    next_fence     BIGINT NOT NULL DEFAULT 0
);
~~~

Issue a permit only when **active unexpired permits** in the pool are below `max_active`, performing check-and-insert **inside a properly synchronized transaction**—e.g., locking the `capacity_pools` row with `SELECT ... FOR UPDATE`, counting active permits, incrementing `next_fence`, and inserting the permit. When acquiring multiple pools at once, enforce global lock ordering or atomic reservation to prevent deadlocks.

Never do this:

~~~sql
-- ANTI-PATTERN: races across independent schedulers.
SELECT count(*) FROM execution_permits WHERE pool_key = :pool;
-- If count < max, INSERT permit without locking the pool.
~~~

Two schedulers can both read `count=4`, `max=5`, and each insert a permit—reaching 6. The per-operation unique key stops one job from double-acquiring, **not total pool overflow**.

### Lease expiry does not cancel external side effects

Worker A acquires a permit, sends a DB create request, and disconnects. After timeout, the permit expires and Worker B acquires one. A may still be running at the provider. Capacity permits are **lease-based coordination**, not distributed transactions enforcing strict external ceilings.

For high-risk operations, add:
- stable operation keys / idempotency;
- provider lookups before retry/takeover;
- tracking outstanding provisions by provider request ID;
- target-side fencing/expected versions where supported;
- reconciliation and alerts when live resources diverge from reservations.

When a worker finishes or crashes, release must verify **matching `permitId`/owner/fence** so a stale worker cannot delete a newer owner's permit. Run transactional, audited recovery to reclaim expired leases.

## 8. Resource quotas: reservations vs. live resources

Quotas cap **held resources**, not merely running jobs.

Suppose a team has a cap of 8 preview DBs and 7 exist, leaving room for 1 more. If two jobs both read "1 slot left" and both create a DB, the team ends up with 9.

Use **atomic reservations before side effects**:

~~~sql
-- Illustrative: tenant_quotas holds one row per tenant/resource_type.
UPDATE tenant_quotas
SET reserved_units = reserved_units + :requested_units,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND resource_type = 'preview_database'
  AND used_units + reserved_units + :requested_units <= max_units
RETURNING version;
~~~

Running `UPDATE` in a transaction keeps concurrent requests on that row from overshooting the cap. Pair it with a **`quota_reservations`** table (`reservation_id`, `operation_id`, `resource_key`, `status`, `expires_at`) for reconciliation, deduplication, and exact releases.

Lifecycle:

1. API/worker calculates quota units from the approved template.
2. Creates a reservation with a stable ID transactionally; total committed quota equals **`used + reserved`**.
3. Once the provider confirms the resource exists, transition `RESERVED → CONSUMED` and update `used` **atomically**.
4. If the operation confirmed zero resource was created, release the reservation.
5. If outcome is uncertain after timeout, hold the reservation in `VERIFYING` (or equivalent)—**never** release early and let another job overshoot quota.
6. Decrement `used` only after deletion is verified by resource identity, not merely when cleanup was enqueued.

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> CONSUMED: Resource exists/verified
    RESERVED --> VERIFYING: Provider timeout, outcome unclear
    VERIFYING --> CONSUMED: Found resource matching owner
    VERIFYING --> RELEASED: Proved resource not provisioned
    RESERVED --> RELEASED: Confirmed uncreated, safe cancel
    CONSUMED --> DELETING: Valid cleanup intent
    DELETING --> RELEASED: Resource deleted / off quota
    CONSUMED --> [*]
    RELEASED --> [*]
~~~

**Never use a TTL to auto-release a quota reservation whose side effect is uncertain.** TTLs can trigger **investigation or reconciliation**; release only upon proof no resource exists or via an approved adjustment workflow.

### Resource quotas can be multi-dimensional

One database can consume:
- 1 database instance slot;
- committed vCPU and RAM;
- storage and backups;
- network addresses/IPs;
- overall cloud budget;
- per-region account limits.

A request is valid only when all **relevant invariants** pass. Across multiple quota counters updated together, enforce transaction/lock ordering or a single quota service so partial reservations do not occur.

## 9. Financial budgets and TTLs belong together

Count-based quotas alone do not control spend. One forgotten `large` preview DB left running 30 days can cost more than many small 2-hour previews.

Controls:

| Control | Goal |
| --- | --- |
| **Allowed tiers** | Restrict templates to appropriate default sizes |
| **Pre-provision cost estimate** | Show developers expected spend upfront |
| **Per-team cost budget** | Caps per billing period or project |
| **Maximum TTL** | Keep previews from living indefinitely |
| **Expiration owner** | Designate who resolves failed cleanups |
| **Cost alerts and hard limits** | Warn early; block new creations when budget exhausted |
| **Retry/automation budget** | Bound operations that drive up provider spend |
| **Resource inventory reconciliation** | Catch billable resources unlinked from jobs |

*Simple* estimation formula:

\[
estimatedCost = hourlyPrice \times expectedHours + estimatedStorage + estimatedTransfer
\]

At a hypothetical \$0.20/hour over 24 hours excluding storage/transfer, estimated compute cost is **\$4.80**. This is purely an arithmetic illustration, **not any provider's actual pricing**; real costs depend on region, tier, storage, discounts, and billing terms.

**Estimates do not guarantee final bills:** billing lags, resources autoscale, and cleanups can fail. Hard budget stops must track **live resource inventory alongside actual billing data** when available, with a safety margin for reporting lag.

### TTL is not unconditional permission to delete

When a preview expires, cleanup must check owner, resource UID, data retention, active references, and live usage. If the preview was promoted or holds retained data, never delete simply because an earlier timestamp elapsed. TTLs should initiate **governed cleanup intents**, not a prefix-matching `delete namespace` cron job.

## 10. Fair scheduling: keeping small tenants from starving

If a scheduler always pulls the oldest job from one shared queue, a tenant submitting 10,000 jobs can monopolize all workers while others wait indefinitely. Use:

- **Per-tenant round-robin:** rotate across tenants with eligible jobs.
- **Weighted fair scheduling:** assign published weights/shares per policy.
- **Per-tenant concurrency caps:** bound each tenant's active slots while others have demand.
- **Priority classes:** prioritize urgent production tasks within limits without bypassing permissions/quotas.
- **Aging:** boost priority over wait time to prevent starvation.
- **Reserved capacity:** dedicate slots to control-plane recovery, security fixes, or critical tasks.

Example:

~~~text
Global capacity: 12 step slots
Tenant A: max 4
Tenant B: max 4
Tenant C: max 4

A submits 100 jobs, B submits 3 jobs, C submits 2 jobs.
The scheduler must not let A consume all 12 slots just because A queued more work.
~~~

Weights must stem from explicit org policies rather than guesswork on team names or hidden overrides. If Tenant B is idle, **work-conserving** borrowing can let A temporarily use spare capacity if policy permits—provided capacity reclaims promptly once B submits work.

### Avoiding head-of-line blocking

A `ProvisionDatabase` job waiting 2 days for approval must not hold a worker or provider slot while waiting. Persist `WAITING_APPROVAL` and release execution slots. When approval arrives, recheck policy, quota, and resource conflicts, then **request a fresh slot**.

In a single FIFO queue, a blocked head item stalls everything behind it. Schedulers should distinguish **eligible** jobs by state, dependency, and policy, separate work classes, and skip unrunnable items cleanly.

## 11. Backpressure: when to accept, queue, delay, or reject?

Backpressure keeps ingress aligned with processing capacity instead of piling up unbounded backlogs.

~~~mermaid
flowchart TD
    A["New request"] --> B{"Policy and quota valid?"}
    B -->|No| E["Reject with clear reason"]
    B -->|Yes| C{"Queue age, backlog, capacity"}
    C -->|Within bounds| D["Commit job + 202 Accepted"]
    C -->|Temporarily overloaded, recoverable| R["429/503 or bounded queue"]
    C -->|Cannot meet deadline| F["Do not accept an unkeepable promise"]
    D --> G["Fair scheduler + bounded dispatch"]
~~~

Effective **queue capacity** normally limits:
- item count;
- payload / total byte size;
- maximum queue age;
- business deadlines;
- work-class priority and fairness.

If the platform admits 10,000 jobs at 100 jobs/hour throughput, the tail of the queue waits days. Returning silent `202` misleads developers on expectations. Depending on the product, return `429/503` immediately with retry timing, or `202` with `WAITING_CAPACITY` and an honest SLA when achievable.

### Admit before or after commit?

For resource quotas, **reserve atomically at job intake** or pair with explicit compensation if part of commit fails. For **short-lived execution slots**, do not hold slots from queue entry; grant them at dispatch. Never hold provider permits for jobs awaiting approvals or unmet dependencies.

A job can be `ACCEPTED` yet `WAITING_CAPACITY`; developers must see that distinction instead of thinking it is `RUNNING`.

## 12. Retries can multiply load across layers

One preview request makes multiple provider calls. If the API gateway, worker SDK, and workflow engine each independently retry 3 times uncoordinatedly, calls multiply **as the product of layers**.

Simple math: 100 jobs making 4 API calls each, where the SDK retries 3× and the worker retries 3×, can reach a theoretical upper bound of:

\[
100 \times 4 \times 3 \times 3 = 3600
\]

This is a **theoretical worst-case bound** assuming every layer exhausts attempts, not guaranteed normal traffic. It demonstrates why retries must **share rate and concurrency budgets** rather than being exempted as "recovery traffic."

### Multi-tier retry budgets

| Tier | Required limit | What it prevents |
| --- | --- | --- |
| Per-attempt | Timeout | Hanging calls holding slots forever |
| Per-step | Max attempts + step deadline | Infinite step retries |
| Per-operation | Operation deadline | Workflows running endlessly |
| Per-provider | Shared token bucket + concurrency | Retry storms into cloud/Git/CI |
| Per-tenant | Retry budget and fairness | One tenant hurting others |
| Global | Circuit breaker and recovery budget | External outage taking down the IDP |

Use **capped exponential backoff with jitter** and honor `Retry-After`. On **write** timeouts, outcomes are uncertain: reconcile using stable operation keys, resource IDs, owners, and generations before resending to avoid duplicates and quota breaches.

## 13. Blast radius: bounding *count*, *scope*, and *severity*

**Blast radius** is the maximum set of systems, tenants, environments, and data impacted if automation has a bug or runs wrongly. Automation limited to **1 concurrent job** can still be catastrophic if that job holds permission to delete every namespace in the cluster.

Control dimensions:

| Blast-radius dimension | Recommended safeguard |
| --- | --- |
| **Tenant** | Resolve owners from identity/catalog; isolate permissions and quotas |
| **Environment** | Separate execution pools and policies for dev/staging/prod |
| **Cloud account/project** | Account-scoped workload identity; restrict regions and resource types |
| **Kubernetes cluster/namespace** | Namespace-scoped RBAC where possible; avoid `cluster-admin` |
| **Action class** | Separate create/patch/scale from delete/revoke/rotate |
| **Resources per operation** | Max affected resources, batch caps, and dry-run summaries |
| **Time** | Deadlines/TTLs, allowed execution windows, maintenance windows |
| **Data sensitivity** | Block auto-deletion of resources with PVCs, backups, legal holds, or unclear owners |
| **Downstream impact** | Dependency graphs and active-consumer checks |
| **Stop capability** | Kill switches, pause/resume, manual override, and audits |

### Blast-radius budget for an automation

Example preview cleanup workflow:

~~~yaml
# Illustrative config, not a standard Kubernetes or policy engine schema.
automation:
  name: preview-expiration-cleanup
  allowedEnvironments: [dev, preview]
  allowedActions: [mark_expired, disable, delete_if_safe]
  maxResourcesPerRun: 10
  maxResourcesPerHourPerTenant: 50
  maxConcurrentDeletesPerCluster: 2
  maxDataBearingResourcesAutoDelete: 0
  requireMatchingOwnerUid: true
  requireInventoryVerification: true
  requirePolicyRecheck: true
  dryRunBeforeExecution: true
  pauseOnUnexpectedErrorRate: true
  auditAllDecisions: true
~~~

These numbers are design examples. For production, policies may require explicit approvals and forbid auto-cleanup of data-bearing resources entirely. **Dry-run only previews the plan** and does not eliminate races: still recheck owner, generation, preconditions, and policies right before executing.

## 14. Reducing execution privileges and separating control vs. execution planes

In an IDP, users click buttons on the portal while workers hold credentials to create/delete infrastructure. Over-privileged workers turn one bad request or bug into cluster-wide damage.

Defense layers:

1. **Control plane validates intent:** authn/authz, service catalog mapping, schema, template version, approvals, and budgets.
2. **Activity-specific worker identities:** repo workers need no namespace-delete rights; dev deploy workers need no production access.
3. **Environment-scoped cloud accounts/principals:** restrict regions, tiers, and allowed resource types.
4. **Namespace-scoped RBAC:** avoid `cluster-admin` when operations target one namespace.
5. **Network egress policies:** workers reach only required endpoints/providers.
6. **Immutable intent + version checks:** queue payloads must never rewrite approved intents into arbitrary commands.
7. **Pre-side-effect policy rechecks:** stop cleanly if jobs waited long or permissions were revoked.
8. **Audit and correlation:** track initiator, workflow, target resource, and role/token used.

~~~mermaid
flowchart LR
    USER["Developer"] --> API["IDP API: authz + validate"]
    API --> J[("Approved intent + job store")]
    J --> W1["Git worker: repo-scoped"]
    J --> W2["Dev deploy worker: namespace-scoped"]
    J --> W3["DB provision worker: account/tier-scoped"]
    J --> W4["Cleanup worker: restrictive policy"]
    W1 --> GIT["Git"]
    W2 --> K8S["K8s dev"]
    W3 --> CLOUD["Cloud dev account"]
    W4 --> GUARD{"Ownership + data safety + approval"}
    GUARD -->|Allowed| RES["Specific resource"]
~~~

Never ship kubeconfigs or cloud admin tokens in queue payloads. Use workload identities or scoped secret references. Setting concurrency to 1 cannot compensate for a worker holding write access across production.

## 15. Progressive rollouts and canaries for *the automation itself*

When shipping a new template or worker, never roll it out to 100% of tenants immediately. A bug in namespace naming, quota setup, or cleanup can cause fleet-wide damage.

Phased rollout:

| Phase | Scope | Promotion criteria |
| --- | --- | --- |
| **Dry-run/staging** | Test resources, sandbox tenant | Policy outcomes, diffs, and audits match expectations |
| **Canary** | Opt-in group or small share of dev resources | Error rates, latency, orphan counts, and cost look normal |
| **Limited rollout** | More tenants with per-tenant/cluster caps | Zero owner conflicts, no retry-storm spikes |
| **Broader rollout** | Full target dev/staging scope | SLOs and guardrails hold steady |
| **Production rollout** | Approved with tighter caps | Risk review, stop/rollback plan, and dedicated monitoring |

**Workflow canaries** differ from app canaries: measure not only HTTP errors, but also **side effects**—created namespaces/databases, cleanup success rates, accrued spend, policy denials, and out-of-scope resources touched.

### Kill switches need clear semantics

An effective kill switch can:

- Halt **admission** of new requests for a specific automation type;
- Pause **dispatch** of queued jobs;
- Stop unlocking **new steps** after safe checkpoints;
- Immediately halt **destructive side effects** during an incident;
- Allow **safe reconciliation** to keep observing what was already created;
- Preserve durable state to resume cleanly after remediation.

Never define "Stop" as killing all workers and pretending infrastructure reverted. Sent cloud calls keep running after workers die. Bind kill switches to the state machine and owner/operation scopes so emergency stops never blind your inventory tracking.

## 16. Automated cleanup is a high-risk workload

When previews pass TTL, the IDP may auto-delete temporary namespaces, databases, and repositories. Cleanup is **a distinct workflow** with sharp hazards:

- Deletions can be irreversible.
- Resource names may have been reused.
- Ownership may have transferred to another team.
- PVCs, secrets, DB backups, and audit logs carry separate retention rules.
- Delete callbacks can arrive late; stale workers may act after cancellation.
- Overbroad selectors can wipe hundreds of resources at once.

Mandatory risk-based safeguards:

1. **Select targets from trusted inventory**, never solely by name prefixes or user-editable labels.
2. **Cap batch sizes and per-operation counts**; halt for review if actual matches exceed expected bounds.
3. **Verify resource UID, owner, tenant, generation**, policies, and active references right before deleting.
4. **Build dry-run plans** recording reasons, target lists, and preconditions; audit approvals.
5. **Distinguish delete, archive, quarantine, and retain**; never delete data-bearing resources required by policy.
6. **Isolate cleanup roles** with least privilege and restricted resource types.
7. **Handle async deletion:** an accepted delete is not finished removal; watch finalizers and conditions.
8. **Auto-halt on anomalies:** sudden spikes in matched targets, owner mismatches, or error-rate thresholds.
9. **Maintain orphan runbooks** instead of loosening limits/permissions just to clear stubborn resources.
10. **Keep audits/tombstones** to trace resources even after temporary catalog entries are removed.

Even a 10-resource cleanup batch can destroy vital data if it selects the wrong targets; quantity caps must pair with **exact identity and authorization checks**.

## 17. State machine and priorities under overload

A valid job may be accepted yet lack an execution slot. Separate capacity waits from business errors:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> WAITING_CAPACITY: No execution slot available
    ACCEPTED --> READY: Slot policy satisfied
    WAITING_CAPACITY --> READY: Permits granted
    READY --> RUNNING: Claim step + recheck
    RUNNING --> WAITING_EXTERNAL: Awaiting provider/approval
    WAITING_EXTERNAL --> READY: Valid signal received
    RUNNING --> RETRY_WAIT: Transient error, retry budget left
    RETRY_WAIT --> WAITING_CAPACITY: Retry due, no slot available
    RUNNING --> SUCCEEDED: Verified outcome / resource Ready
    RUNNING --> VERIFYING: Side-effect outcome unclear
    VERIFYING --> SUCCEEDED: Reconciliation succeeded
    RUNNING --> FAILED: Terminal failure
    WAITING_CAPACITY --> EXPIRED: Admission/operation deadline exceeded
    SUCCEEDED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
~~~

**Never hold worker slots during `WAITING_CAPACITY`, `RETRY_WAIT`, or `WAITING_EXTERNAL`.** Claim permits only when a step is genuinely ready to execute; during long waits, persist state and signals rather than sleeping processes.

### Reserved capacity for recovery

When a provider recovers from an outage, reserve dedicated capacity for:
- reconciling writes with uncertain outcomes;
- resolving stalled high-risk cleanups;
- handling urgent approvals/security events;
- admitting new work at a controlled pace.

If new jobs consume every slot and starve recovery, `VERIFYING` backlogs linger, increasing orphan resource and quota-skew risks. Even recovery traffic must obey policies, rate limits, and side-effect safety checks.

## 18. Illustrative unified IDP execution policy config

~~~yaml
# Hypothetical application schema; not native Kubernetes/Argo/Temporal config.
platformExecutionPolicy:
  version: 3

  admission:
    maxQueuedOperationsGlobal: 2000
    maxQueuedOperationsPerTenant: 100
    maxQueueAge: 30m
    requireIdempotencyKeyForWrites: true
    validateCatalogOwnership: true
    validateCostEstimate: true

  concurrency:
    globalSideEffectSteps: 40
    perTenantProvisionWorkflows: 4
    perTenantDeploySteps: 8
    providerAccounts:
      cloud-dev-a:
        maxConcurrentCreates: 5
        requestsPerSecond: 10
        burst: 20
      git-main:
        requestsPerSecond: 20
        burst: 40
    destructiveActions:
      perCluster: 2
      perTenant: 1

  quotas:
    previewDatabasesPerTenant: 8
    previewNamespacesPerTenant: 12
    maxPreviewTtlHours: 24

  retry:
    globalMaxAttemptsPerStep: 5
    requireBackoffJitter: true
    countSdkRetriesInBudget: true

  guardrails:
    blockProductionAutoDelete: true
    maxResourcesPerCleanup: 10
    requireCurrentOwnerAndResourceUid: true
    requireDataSafetyCheck: true
    requirePolicyRecheckBeforeEffect: true
    defaultFailClosedOnPolicyUnavailable: true

  rollout:
    automationCanaryEnabled: true
    allowPauseByOperationType: true
    allowPauseByTenant: true
    allowPauseByEnvironment: true
~~~

Numbers and keys are purely educational. Real deployments must define:
- config schemas, validation, and sources of truth;
- **precedence/override** rules across global, tenant, and environment scopes;
- consistent config propagation across schedulers and workers;
- audits for limit edits and who may raise quotas;
- safe limit updates without racing active permits;
- guarantees that workers never raise limits unilaterally when throttled.

Production platforms combine policy engines, quota services, queue middleware, databases, Kubernetes `ResourceQuota`, and cloud budget controls. **Each layer protects a distinct boundary:** Kubernetes quotas do not cap cloud API calls, cloud billing alerts do not stop accidental namespace deletes, and worker semaphores do not replace RBAC.

## 19. Multi-limit admission and dispatch algorithms

Separate two phases/transactions: **admitting intent + reserving quota**, then **granting execution permits + claiming steps**.

### Admission: commit job and durable quota reservation

~~~python
async def admit_preview_request(identity, request, idempotency_key):
    tenant = await catalog.resolve_authorized_tenant(
        identity, request.service
    )
    validate_schema_and_template(request)
    await policy.authorize(
        identity, tenant, action="CREATE_PREVIEW", request=request
    )

    intent = normalize_request(request, tenant)
    resource_cost = estimate_quota_units(intent)
    request_hash = stable_hash(intent)

    async with db.transaction() as tx:
        existing = await tx.find_idempotent_operation(
            tenant, identity.subject, idempotency_key
        )
        if existing:
            if existing.request_hash != request_hash:
                raise IdempotencyConflict()
            return existing

        await tx.reserve_quota_if_available(
            tenant=tenant, units=resource_cost,
            reservation_key=f"{tenant}:{idempotency_key}",
        )
        op = await tx.create_job_and_steps(
            tenant=tenant, requester=identity.subject, intent=intent,
            idempotency_key=idempotency_key, request_hash=request_hash,
        )
        await tx.insert_outbox_event("OperationAccepted", op.id)

    return op
~~~

This is pseudocode. `reserve_quota_if_available` must run as a conditional transaction on quota/ledger rows rather than reading and subtracting outside. Quota for **live resources** differs from execution slots; admission must not hold provider permits while waiting in a queue.

### Dispatch: acquire concurrency permits and call provider

~~~python
async def dispatch_ready_step(candidate):
    # Must atomically claim step ownership and grant permits,
    # or use a safe reservation/rollback protocol.
    claim = await scheduler.claim_step_with_permits(
        job_id=candidate.job_id,
        step_key=candidate.step_key,
        pool_keys=[
            "global:side-effect",
            f"tenant:{candidate.tenant_id}:provision",
            f"provider:{candidate.provider_account}:create",
        ],
    )
    if claim is None:
        await scheduler.keep_waiting_capacity(candidate)
        return

    try:
        if not await policy.still_authorized(claim.job, claim.step):
            await store.block_policy_if_fenced(claim)
            return

        if not await rate_limiter.acquire(
            provider=claim.provider_account,
            cost=claim.step.request_cost,
            before_deadline=claim.step.deadline,
        ):
            await store.requeue_capacity_if_fenced(claim)
            return

        effect = await activity.ensure_effect(
            claim.step.intent,
            operation_key=claim.step.external_operation_key,
            expected_resource_version=claim.step.expected_version,
        )
        await store.complete_if_fenced(claim, effect)
    except AmbiguousWriteTimeout:
        await store.mark_verifying_if_fenced(claim)
    except RecoverableProviderError as error:
        await store.schedule_bounded_retry_if_fenced(claim, error.safe_code)
    finally:
        await permit_service.release_if_owner_and_fenced(
            claim.permit_ids, claim.worker_id, claim.fence
        )
~~~

**All methods are illustrative adapters**, not concrete APIs. Key implementation boundaries:

- `claim_step_with_permits` must coordinate across multiple pools cleanly without overshooting quotas due to split reads/writes.
- `rate_limiter.acquire` should not hold worker permits idle across long waits; compute slot/rate readiness beforehand or return the step to `WAITING_CAPACITY` with scheduling.
- If the worker dies before `finally`, lease/permit recovery must safely reclaim by owner/fence after reconciliation.
- When to release permits depends on what is bounded: **API call duration** vs. **total pending provisions at the provider**. Never release early if the cap exists to bound pending provider operations.
- `complete_if_fenced` must commit step state, quota consumption, and outbox atomically or via proper compensation; external side effects remain outside DB transactions and need reconciliation.
- If policies changed since admission, workers must recheck before acting. Never retry a policy denial with higher privileges.

## 20. Resource locks and concurrency pools solve different problems

A `maxConcurrentDeploy=8` pool stops too many concurrent deploys overall, yet **two deploys within those 8 slots can still edit `orders-api/dev` simultaneously**. Add **resource-level conflict control**:

| Guard | Effect |
| --- | --- |
| Concurrency pool | Caps total concurrent jobs |
| Resource key + serialization | Prevents two writers from mutating the same resource conflictingly |
| Optimistic CAS/ETag | Stops updates based on stale versions from overwriting newer ones |
| Lease/fencing token | Stops expired workers from overwriting job-store results |
| Provider idempotency/reconciliation | Prevents duplicate side effects across timeouts and retries |
| Quota reservation | Protects total occupied or committed resources/spend |
| RBAC/policy | Bounds action scope and permissions |

For instance, if `Deploy v2` runs slowly while `Deploy v3` becomes the new desired generation, even with free concurrency slots the old worker must check **current desired generation** and refuse to patch v2 over v3. In Kubernetes/GitOps, workers update versioned desired state while a reconciler serves as the governed writer to infrastructure.

## 21. Observability: measuring real capacity and impact scope

The IDP must distinguish **legitimate queued load**, **quota rejections**, **provider bottlenecks**, and **automation touching too many resources**.

| Metric | What to understand | Alert signal |
| --- | --- | --- |
| `idp_active_steps{pool,operation_type}` | How many permits are active? | Sustained ceiling saturation |
| `idp_permit_wait_seconds{pool}` | How long do steps wait for slots? | Rising tail latency |
| `idp_queue_age_seconds{tenant_tier}` | Age of queued jobs | Starvation / backlog |
| `idp_admission_rejected_total{reason}` | Rejected for quota, policy, or overload? | Template/UX friction |
| `idp_quota_reserved_units{resource_type}` | How much quota is committed? | Stuck/orphan reservations |
| `idp_quota_used_units{resource_type}` | How many real resources exist? | DB-vs-provider drift |
| `idp_provider_requests_total{provider,outcome}` | API call volume? | Spikes in `429` or timeouts |
| `idp_retry_amplification_ratio` | Retries relative to original attempts | Retry storm |
| `idp_circuit_breaker_open{provider}` | Is a dependency isolated? | Prolonged outage |
| `idp_automation_affected_resources_total{action}` | Resources touched per run? | Sudden blast-radius spike |
| `idp_cleanup_blocked_total{reason}` | Cleanups halted by owner/data/policy? | Needs runbook, not wider permissions |
| `idp_orphan_resources_total{resource_type}` | Resources unmapped to operations/owners? | Cost/security exposure |
| `idp_cost_estimate_vs_actual` | How accurate are budget estimates? | Tune limits |
| `idp_time_to_first_deploy_seconds` | How fast do developers get results? | Product SLO health |

Keep metric labels **low-cardinality**. Avoid putting `jobId`, `resourceKey`, user IDs, or arbitrary team names into labels if cardinality grows large; keep detailed IDs in access-controlled logs and traces. Audits must record `operationId`, quota reservations, permits/leases, provider requests, policy decisions, resource UIDs/owners, and limit edits.

### Look beyond raw throughput

If adding workers increases throughput by 20% while doubling duplicate databases or orphan resources, that is **not an improvement**. A balanced product scorecard covers:

1. **Speed:** queue wait, p95/p99 time-to-ready.
2. **Reliability:** success rate and controlled self-recovery.
3. **Fairness:** queue-wait parity across tenants.
4. **Safety:** out-of-scope touches, valid policy denials, blocked cleanups, duplicates/orphans.
5. **Cost:** resources surviving past TTL, budget drift, retry API amplification.

## 22. Runbook when an automation causes overload

Suppose a new worker rollout fires 200 concurrent `CreateDatabase` calls instead of the capped 5. Respond by **halting spread** while **preserving evidence for reconciliation**.

### Step 1: Isolate and trigger pause

Pause admission/dispatch for **that exact operation type and provider account**. If deletion risks exist, disable destructive actions separately. Avoid halting the entire IDP if unrelated workflows are healthy.

### Step 2: Account for in-flight effects

Collect provider request IDs, operation keys, provisioning resources, and `VERIFYING` jobs. Never assume killing workers stopped the provider from creating resources.

### Step 3: Reconcile quotas and actual state

Compare `quota_reservations`, the job store, and provider inventory; locate duplicates or unclear ownership. Never release quotas just because workers died; confirm whether resources were actually created first.

### Step 4: Protect target systems

Lower concurrency/rate limits, engage circuit breakers or rate shapers as needed, and honor `429/Retry-After`. Never increase retries to "drain backlog" into an overloaded provider.

### Step 5: Fix enforcement and permissions

Diagnose why the permit pool was bypassed: permit-grant races, unsynced config, uncounted SDK retries, lost leases, or missing per-provider limits. Verify RBAC/identities are no broader than required.

### Step 6: Resume in small waves

Re-enable canary traffic for one tenant or a handful of jobs, verifying resources and state before expanding. Run governed compensation workflows with explicit owner/UID/data checks for any needed cleanup—never wildcard deletes.

### Step 7: Close the incident on business outcomes

Confirm golden-path requests work, inventory and costs reconcile, no risky orphans remain, developers see accurate statuses, and guardrails have regression tests. Never close purely because Pods or queues look "green."

## 23. Testing limits and blast radius under contention

Tests must simulate **concurrent requests, multiple workers, crashes, and policy changes**; single-worker sequential tests prove nothing about concurrency guards.

| Scenario | Expected outcome |
| --- | --- |
| 100 DB create requests to one account | Stays within configured per-account permits and rates, aside from documented external side-effect limits |
| Two schedulers see 1 remaining slot in pool | At most one valid claim/permit granted |
| Worker dies before releasing permit | Recovery reclaims exact owner/fence without driving `activeCount` negative |
| Stale worker wakes after lease expiry | Cannot commit old state; provider effect reconciled |
| Two tenants submit bursts of jobs | Fair scheduling keeps low-volume tenant from starving |
| Tenant hits preview quota cap | API rejects or guides quota request; no resource created |
| Two requests race for the last quota slot | Reservation transaction admits only one request |
| Duplicate requests with same idempotency key/payload | Only one business job intent persisted |
| Same idempotency key, different payload | Conflict returned; existing job never mutated silently |
| Cloud API returns `429` | Retries use backoff/jitter honoring provider timing and budgets |
| DB create request times out after creating DB | Enters `VERIFYING`; no second DB created via blind retry |
| Scheduler restarts with 5,000 due steps | Dispatches in batches respecting rate/fairness; no retry storm |
| Job waits 48 hours for approval | Holds zero worker or provider permits; rechecks policy on approval |
| Cleanup selector matches 100 resources vs. cap of 10 | Halts before side effects and alerts |
| Cleanup encounters data-bearing PVC | Auto-delete blocked; routed to manual review per policy |
| Resource owner/generation changes after dry-run | Precondition recheck blocks deleting the newer resource |
| Dev deploy worker attempts production write | Workload identity/RBAC blocks it, not just UI checks |
| Budget exhausted while billing data lags | Admission enforces reservations/inventory with alerts and margins |
| Provider temporarily unavailable, circuit breaker opens | Stops flooding requests; jobs remain bounded by deadlines |
| Kill switch enabled mid-workflow | No new side effects launched; already-sent effects remain tracked |
| Canary automation sees sudden error spike | Rollout pauses within scoped boundary |
| Limit lowered from 10 to 4 while 7 permits active | Grants no new permits until below cap; never unsafely kills in-flight work |
| Re-driving a job from DLQ | Rechecks quota, policy, idempotency, and live resource state before acting |

For "never exceeds permits," define clearly whether you measure **permits held in the coordinator** or **concurrent in-flight requests at the provider**. Because of network partitions and lease expirations, coordinator caps cannot enforce hard physical ceilings externally; strict external enforcement requires target-side preconditions, rate limits, or identities.

## 24. Design and calculation exercises

### Exercise 1: Picking the right limits

A cloud API allows only 10 requests/second, and one DB create call takes 40 seconds. A team has a quota of 8 live DBs. Identify the three required controls.

**Hint:** a per-provider token bucket for 10 req/sec; a semaphore/concurrency cap on in-flight provisions at a measured ceiling; and quota reservations capping live + committed DBs at 8. One `maxWorkers` variable cannot replace all three.

### Exercise 2: Race for the last quota slot

A tenant has `used=7`, `reserved=0`, `max=8`. Two jobs request a preview DB simultaneously. Both read 1 slot left and call `CreateDatabase`.

**Hint:** classic `check-then-act` bug. Reservations must run as a transaction/CAS on the quota row so only one request gets the slot; the other gets `QUOTA_EXCEEDED` or waits per policy. If the admitted job's `CreateDatabase` times out, never release the reservation before reconciling.

### Exercise 3: Is a kill switch truly safe?

Automated cleanup sent delete requests for 3 namespaces right before an operator flipped the kill switch. Can you assume those 3 namespaces were not deleted?

**Hint:** No. Already-sent commands can finish in Kubernetes even after workers stop. Inspect resource UIDs, finalizers, and observed state, audit, and apply retention/remediation policies. Kill switches stop **new side effects**, not already-dispatched calls.

### Exercise 4: Fairness and latency

Tenant A sends 1,000 requests; Tenant B sends 2 requests. Global pool has 20 slots. If the scheduler always pops by timestamp and A arrived first, what happens?

**Hint:** B can wait excessively despite sending only 2 jobs. Enforce per-tenant caps and fair scheduling/aging; when A holds slots and B arrives, ensure B gets capacity per policy without necessarily killing A's active work.

### Exercise 5: Destructive automation with concurrency 1

A worker runs with concurrency 1 and `cluster-admin` privileges; a bug selects every namespace containing `dev` and deletes them. Is the system safe?

**Hint:** No. Concurrency 1 only slows the damage; it does not bound scope. Require namespace/account-scoped privileges, trusted inventory UID/owner lists, max-affected caps, data-safety checks, dry-runs, approvals, kill switches, and audits.

### Exercise 6: Multi-tier retries

A workflow has 50 jobs making 3 API calls each. Workers retry up to 4 times and the SDK retries 3 times per worker attempt. If every attempt exhausts retries, at most how many calls can reach the provider?

**Hint:** `50 × 3 × 4 × 3 = 1,800` calls in the worst-case scenario. Measure and cap total retries to prevent accidental amplification. Never use this theoretical maximum as an actual cost forecast because responses and idempotency alter real call counts.

## 25. Checklist before scaling automation

1. **Define bounded units:** jobs, steps, provider calls, live resources, spend, or destructive actions.
2. **Identify scoping keys:** global, tenant, environment, cluster, account, operation type, and trusted resource identities.
3. **Policy-driven admission:** authn/authz, template/schema, catalog owner, quotas, budgets, idempotency, and queue capacity.
4. **Separate job admission from execution slots:** `202` does not mean running; `WAITING_CAPACITY` needs deadlines and clear UX.
5. **Grant permits atomically:** no check-then-insert; use proper transactions/coordination with leases, fencing, and recovery.
6. **Rate limit per provider credential/account:** token buckets or equivalent, honoring `Retry-After` and burst limits.
7. **Durable quota reservations:** `used+reserved≤max`, verify effects before consuming/releasing, reconcile inventory.
8. **Budgets and TTLs:** bound tiers, cost, and duration; never auto-delete data solely on TTL.
9. **Fairness:** per-tenant caps, weighted scheduling, aging, and head-of-line prevention.
10. **Stop retry amplification:** one owner of retry budgets, count SDK retries, use bounded exponential backoff and jitter.
11. **Blast-radius guardrails:** resource UID/owner/version checks, max affected counts, allowed environments, least-privilege identities.
12. **Strict cleanup policies:** dry-runs/rechecks, never auto-delete data-bearing resources, approvals, and runbooks.
13. **Phased automation rollouts:** sandbox, canary, limited rollout, scoped pauses, and kill switches.
14. **Correctness-preserving recovery:** do not unleash all jobs on restart; reconcile effects and dispatch within quotas.
15. **Developer-linked observability:** queue wait, time-to-ready, fairness, quota denials, orphans/cost, safety violations.
16. **Test contention and real failures:** dual schedulers, lost leases, 429/503, unknown effects, revoked policies, bad cleanup selectors.

## Key takeaways

**Concurrency limits answer "how many run right now," rate limits answer "how many start over time," quotas/budgets answer "how much may be held and spent," and blast radius answers "when automation fails, how far can damage spread."** These four questions require four complementary control layers—none can be replaced by a single `maxWorkers` setting.

A mature Internal Developer Platform validates intent against permissions and budgets at intake, schedules fairly, issues permits/quotas atomically, manages resources by owner and desired state, strictly bounds destructive actions, and provides pause and reconciliation controls during incidents. With those boundaries clear, self-service scales across many teams **without turning one automation bug into a platform-wide outage**.
