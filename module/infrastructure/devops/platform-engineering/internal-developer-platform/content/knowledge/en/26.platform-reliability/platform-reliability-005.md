# Limiting Cascading Failures When an Integration or Provider Fails

A developer asks the IDP to provision a new database. The workflow engine calls the cloud provider, but the provider's API starts returning 503s. Workers retry continuously; queues back up fast; the workflow database's connection pool fills with waiting requests; eventually, the portal, service catalog, and unrelated workflows slow down too. Meanwhile, a failure that originally lived only in the provisioning integration has cascaded across the entire platform.

Another scenario happens when the Git provider hits rate limits. If service creation, catalog reads, dashboard views, and deployments all share one thread pool or connection pool, unrelated requests can get blocked as well. A single broken dependency should not bring down the entire IDP. Architecture must limit the **blast radius**, preserve resources for healthy capabilities, and return understandable degraded statuses.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is an internal product helping developers create services, provision resources, and deploy via golden paths. The IDP integrates with Git, CI/CD, Kubernetes, cloud providers, identity, policy, secrets, databases, observability, and numerous internal services. Each integration is a potential failure boundary. This lesson covers classifying dependencies, setting timeouts and deadlines, bounded retries, circuit breakers, bulkheads, rate limiting, admission control, queue buffering, fallbacks, tenant isolation, observability, and rehearsing provider incidents.

Numbers, thresholds, and configurations in this lesson are design examples. Tune them to each workflow's provider contract, traffic, latency baseline, quotas, criticality, and recoverability. No single timeout, retry count, or circuit threshold fits every integration.

## 1. What Is Failure Containment?

Failure containment is designing a system so a failure in one component or dependency does not spread beyond its necessary boundary. The goal is not making every dependency perpetually healthy, but ensuring the system **degrades gracefully**, protects independent capabilities, and recovers without generating dangerous load.

Good containment design must:
- Detect when a dependency is slow, failing, or returning invalid data.
- Bound how long each request waits on a dependency.
- Bound retry counts and total retry duration.
- Isolate concurrency, connection pools, workers, and queues.
- Prevent new requests from overwhelming a recovering dependency.
- Use fallbacks where semantics and security can be preserved.
- Clearly signal which capabilities are unavailable or degraded.
- Preserve idempotency and state consistency when operations are interrupted.
- Map every failure domain to an owner, dashboard, and runbook.

### 1.1. Dependency Availability Does Not Equal IDP Availability

A provider can go down while the rest of the IDP remains usable. For example:
- Cloud provider provisioning fails: developers can still browse the catalog, read docs, and open dashboards.
- Git provider outage: already-created services remain observable; new deployments can pause.
- Observability backend outage: running workloads should never be blocked purely because telemetry export fails.
- Identity provider outage: administrative operations can be restricted; workloads can keep validating current tokens per policy.
- Single Kubernetes region failure: workflows in other regions can proceed if properly isolated.

Measure and display status by capability/dependency. A single global "IDP down" badge fails to tell users what they can still do.

### 1.2. Containment Is Different from Hiding Errors

Fallbacks must never turn failures into fake successes. If database provisioning is unfinished, the portal must show QUEUED/DEGRADED/FAILED matching actual state. If the catalog uses a stale snapshot, show freshness. If a provider errors out, never mark the resource READY just to avoid red status indicators.

## 2. Building a Dependency Inventory and Failure Domains

Start by listing every dependency for each journey and classifying its criticality.

| Dependency | Related journeys | Dependency type | Potential failure impact |
|---|---|---|---|
| Git provider | Create service, source updates | Sync/async integration | Cannot create repos or commits |
| CI runner/build service | Build, deploy | Async | Releases cannot be produced |
| Kubernetes API | Provision namespaces, deploy, scale | Control-plane API | Cannot schedule/reconcile |
| Cloud provider API | Database, network, storage provisioning | Async provider call | New resources delayed/failed |
| Identity provider | Login, token exchange | Sync security dependency | Cannot authenticate new actors |
| Policy engine | Authorization, admission | Sync decision | Valid requests get blocked |
| Secret manager/KMS | Issue/bind/rotate secrets | Sync/async security dependency | Credentials not issued/rotated |
| Service catalog DB | Register/lookup services | Sync state dependency | Metadata updates stall |
| Message broker | Workflow dispatch/events | Async transport | Job backlogs or lost dispatch capability |
| Observability backend | Logs/metrics/traces query/export | Async or query | Blind spots/degraded dashboards |
| DNS/certificate service | Service discovery/TLS | Runtime/change dependency | New connections/TLS may fail |
| Database platform | Runtime provisioning or app dependency | Sync/async | Workflows or workloads impacted |

### 2.1. Classifying Dependencies by Criticality

- **Critical synchronous:** directly on the request path and required to complete, e.g., authorization for a sensitive action.
- **Critical asynchronous:** required for workflow outcomes yet queueable, e.g., cloud provisioning.
- **Optional:** supplementary features that can be temporarily disabled, e.g., recommendations or analytics.
- **Recovery-critical:** required to roll back, revoke credentials, or restore services.
- **Runtime-critical:** dependency of serving workloads; requires separate SLOs and isolation.
- **Control-only:** needed solely for change operations, never placed on existing workloads' request paths.

A dependency can fall into multiple categories depending on the journey. The Git provider is critical for create-service, yet not a dependency of runtime payment requests.

### 2.2. Mapping Blast Radius

For each dependency, record:
- Number of dependent services/tenants/regions.
- Which pools/threads/workers are shared.
- Which journeys get blocked.
- Whether fallbacks or alternate providers exist.
- Whether quotas/rate limits are shared or per-tenant.
- Whether the dependency can fail across multiple regions simultaneously.
- Owner and escalation path.
- Endurance window before caches/credentials/capacity exhaust.

Do not stop at static dependency graphs. Flag shared resources such as HTTP clients, connection pools, queue partitions, DNS resolvers, and credential caches, as they are frequently hidden propagation paths.

## 3. Drawing the Call Graph and Defining Containment Boundaries

A service creation journey can traverse multiple integrations:

~~~mermaid
flowchart LR
    U["Developer"] --> P["IDP Portal/API"]
    P --> I["Identity / Policy"]
    P --> C["Service Catalog"]
    P --> W["Workflow Orchestrator"]
    W --> Q["Durable Queue"]
    Q --> G["Git Provider"]
    Q --> K["Kubernetes / Cloud API"]
    Q --> S["Secret Manager"]
    W --> O["Observability Onboarding"]
    K --> R["Runtime Workload"]
    R --> D["Runtime Database / Queue"]
~~~

Each arrow requires a contract:
- Timeout.
- Retry policy.
- Concurrency limit.
- Circuit breaker/fallback.
- Authentication and authorization.
- Idempotency/correlation.
- Metrics/tracing.
- Owner.

### 3.1. Do Not Let Unrelated Dependencies Share Unbounded Resources

If a slow Git provider ties up the entire worker pool, database provisioning and preview cleanups get blocked too. If catalog reads and provider calls share a single connection pool, an external outage can time out catalog reads even while the catalog database is healthy.

Split pools by dependency and workload class; use bounded queues instead of allowing requests to wait indefinitely.

### 3.2. Timeouts Must Span the Entire Call Chain

If the portal has a 5-second deadline, yet each layer calls downstream dependencies with a 10-second timeout and 3 retries, requests can still hang for a very long time. Propagate deadline/cancellation contexts down through layers; each call may consume only the remaining budget.

## 4. Timeouts, Deadlines, and Cancellation

Timeouts bound how long one operation waits; deadlines are the final timestamp by which the entire journey must complete; cancellation stops work that is no longer useful.

### 4.1. Setting Timeouts per Dependency and Operation

| Operation | Illustrative timeout | Notes |
|---|---:|---|
| Catalog read | 300–800 ms | Cache/fallback if semantics allow |
| Policy decision | 100–500 ms | Fail behavior per action/security |
| Git metadata API | 1–3 s | Bounded retries if safe |
| Cloud provisioning API call | 5–15 s per call | Overall workflow has longer deadline |
| Secret binding | 1–3 s | Never log payloads/secrets |
| Observability metadata lookup | 300–800 ms | View can degrade |
| Runtime database query | Per endpoint budget | Never use generic IDP timeout |
| Queue publish | Per durability contract | Timeout does not prove message was unpublished |

Numbers illustrate tiering. Select actual values using latency percentiles, provider timeouts, client deadlines, and retry budgets.

### 4.2. Deadline Propagation

Example API request with a 2-second total budget:
- Gateway uses 100 ms.
- Auth/policy uses up to 300 ms.
- Catalog read uses up to 400 ms.
- Response serialization and network reserve 200 ms.
- Remainder allocated to internal processing.

If the policy call consumes 280 ms, the catalog must not receive a fresh 400 ms timeout that pushes past the overall deadline. Propagate remaining deadline instead of unrelated independent timeouts.

### 4.3. Cancellation and Side Effects

When a client disconnects or a deadline expires:
- Read-only requests can be cancelled.
- Unstarted jobs can be cancelled if the contract permits.
- Never blindly cancel committed provider operations without knowing side effects.
- If a provider call times out, the outcome may be UNKNOWN: the provider executed it while the response was lost.
- Reconcile before retrying creates/deletes.
- Persist cancellation intent and state transitions.

A timeout does not equal failure. For side effects, require idempotency keys and lookup/reconciliation.

## 5. Bounded Retries

Retries handle transient errors such as connection resets, 429s with Retry-After, or temporary 503s. Bad retry logic amplifies outages.

### 5.1. Error Classification

| Error | Retry? | Notes |
|---|---|---|
| Connection reset | Bounded | Only if operation is safe or idempotent |
| Timeout | Conditional | Outcome may be unknown after side effect |
| HTTP 429 | Per Retry-After/quota | Reduce concurrency |
| HTTP 502/503/504 | Bounded | Backoff and circuit breaker |
| HTTP 400 invalid request | No | Fix input |
| HTTP 401/403 | Usually do not retry immediately | Check credentials/permissions; policy-governed refresh |
| Policy deny | No | Decision, not transient |
| Schema/version mismatch | Never retry blindly | Needs compatibility fix |
| Provider quota exhausted | May wait longer/queue | Do not spin-retry |
| DNS temporary failure | Bounded | Distinguish NXDOMAIN from timeouts |
| TLS certificate invalid | Never spin-retry | Fix trust/certificate |

### 5.2. Exponential Backoff and Jitter

One model:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + J
\]

Where \(d_0\) is initial delay, \(d_{\max}\) is the cap, and \(J\) is random jitter within a chosen range. Jitter prevents workers from retrying in lockstep after an outage.

If a provider returns `Retry-After`, honor the header within deadline/policy bounds. Never retry faster than quota permits.

### 5.3. Retry Budgets

Bound:
- Attempt counts.
- Total retry duration.
- Retrying requests per tenant/provider.
- Total concurrency.
- Retry-to-original request ratio.
- Maximum queue age/deadline.

One request with 3 retries must not count as 3 logical jobs. Metrics must distinguish **operation_total** from **attempt_total**.

### 5.4. Do Not Retry Every Error

Retrying invalid inputs, authorization denials, or schema incompatibilities only wastes load and hides causes. For timeouts after side effects, verify provider state before retrying. If unverifiable, transition to NEEDS_ATTENTION for safe handling.

## 6. Circuit Breakers

Circuit breakers prevent systems from continuing to hammer failing dependencies at damaging rates.

Three common states:
- **CLOSED:** calls pass through; measures failure/slow-call rates.
- **OPEN:** calls fail fast; adds no extra load onto the dependency.
- **HALF_OPEN:** lets a few probe calls through to verify dependency recovery.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call threshold exceeded
    OPEN --> HALF_OPEN: Cooldown expires
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

### 6.1. When to Open a Circuit?

Base triggers on:
- Error ratio within a rolling window.
- Minimum request count.
- Slow-call rate.
- Timeout rate.
- Dependency-specific signals.
- Verified provider health status.

Do not open a circuit on a single error under low traffic. Use minimum sample counts and hysteresis to prevent flapping.

### 6.2. Circuit Scope

Scope circuits by dependency and failure domain, for example:
- Provider + region + operation class.
- Git API endpoint/tenant quota.
- Cloud provider account/region.
- Secret manager endpoint.

A single global circuit across all operations blocks too broadly. If a provider only breaks database creation APIs, do not block metadata reads or credential revocation.

### 6.3. Half-Open Probes

Allow only a small, rate-limited number of probes. If all workers probe simultaneously when cooldown expires, it creates a traffic spike. Probes must test the specific capability without causing unintended side effects.

### 6.4. Circuit Breakers Do Not Replace Timeouts or Retries

- Timeouts cap waiting time.
- Retries handle conditional transient errors.
- Circuit breakers cut calls to unhealthy dependencies.
- Bulkheads isolate resources.
- Rate limits govern request pace.

These mechanisms complement each other; none replaces all others.

## 7. Bulkheads: Isolating Resources and Concurrency

Bulkheads partition systems into independent resource pools so one dependency failure cannot exhaust capacity for the rest.

### 7.1. Types of Bulkheads

- Dedicated thread pools per dependency.
- Dedicated HTTP connection pools.
- Dedicated worker pools per job type.
- Dedicated queues/partitions for critical vs. best-effort workloads.
- Per-tenant concurrency limits.
- Per-provider semaphores.
- Per-service CPU/memory/resource quotas.
- Split read/write or workload-class database connection pools.

| Without bulkheads | With bulkheads |
|---|---|
| Slow Git API consumes all workers | Bounded Git worker pool |
| Cloud provisioning starves cleanup | Dedicated pool for cleanup/recovery |
| Large tenant hogs all concurrency | Per-tenant fair share |
| Observability export drains request threads | Async bounded exporter |
| One provider exhausts connection pool | Separate pools per provider |

### 7.2. Sizing Pools and Queues

Too-small pools throttle throughput; too-large pools overload dependencies and raise memory/thread contention. Load test and measure:
- Active/idle connections.
- Queue wait.
- Rejected tasks.
- Pool saturation.
- Provider latency/errors.
- Work per task and deadlines.

Queues must be bounded. Unbounded queues merely defer failure until memory or disk runs out.

### 7.3. Per-Tenant Isolation

A tenant submitting thousands of provisioning requests must not block other tenants. Use quotas, weighted fair queueing, or per-tenant concurrency caps. Ensure fairness does not trap emergency rollbacks/revocations behind bulk onboarding.

## 8. Rate Limiting, Quotas, and Admission Control

Rate limiting protects providers and the IDP against traffic exceeding capacity or quotas.

### 8.1. Distinguishing Rate Limits and Concurrency Limits

- **Rate limit:** requests per unit of time.
- **Concurrency limit:** simultaneously executing operations.
- **Quota:** total resources/operations permitted over a period.
- **Admission control:** deciding whether to accept, queue, or reject new work based on capacity/deadlines/policy.

A provider may permit 100 requests/second yet handle only 10 concurrent provisioning operations. Rate limits alone can be insufficient.

### 8.2. Illustrative Token Bucket

A token bucket has capacity \(B\) and refill rate \(r\). Each request consumes tokens; if none remain, requests are delayed or rejected per policy. Apply buckets per provider, tenant, and operation class as needed.

~~~text
capacity = 100 tokens
refill = 20 tokens/second
request cost = 1 token
burst allowed = up to 100 requests
sustained rate = 20 requests/second
~~~

Values are illustrative. When providers enforce multi-dimensional quotas, align with real quotas rather than a single naive bucket.

### 8.3. Admission Decisions

When capacity degrades:
- Accept and queue if deadlines remain feasible.
- Reject early with retry guidance if deadlines cannot be met.
- Prioritize critical recovery actions per policy.
- Cap per-tenant shares.
- Never accept requests without durable state.
- Never report accepted until queue publish/durable commit succeeds.

### 8.4. Do Not Immediately Retry 429s

429s typically signal quota/rate limits. Honor `Retry-After`, cut concurrency, apply jitter, and consider opening a circuit for that specific operation. Immediate retries only prevent provider recovery.

## 9. Queue Buffering and Asynchronous Isolation

Durable queues decouple request arrival rates from provider processing rates. However, queues do not heal providers; they merely absorb bursts within capacity and deadline limits.

### 9.1. When to Queue?

Suitable for:
- Database/network/storage provisioning.
- Repository and pipeline creation.
- Deployments/promotions.
- Resource cleanup.
- Catalog reconciliation.
- Scheduled scans and inventory syncs.

Do not queue synchronous requests needing immediate results, such as authorization decisions for sensitive actions.

### 9.2. Queue Contracts

Specify:
- Durable acknowledgements.
- Message schemas/versions.
- Idempotency keys.
- Retry/backoff policies.
- Expiry/deadlines.
- Ordering scopes.
- Priorities/fairness.
- DLQ and replay.
- Consumer ownership.
- Tenant isolation.
- Observability.

### 9.3. Queue Age Matters More Than Depth Alone

Track:
- Oldest message age.
- p95 queue wait.
- Arrival/completion rates.
- Retry counts.
- Dead-letter counts.
- Queue storage pressure.
- Deadline breach predictions.

Rising queue depth during an onboarding wave can be normal if workers keep up. Oldest age crossing deadlines signals direct impact.

### 9.4. Backpressure and Recovery

When a provider recovers, do not drain the queue with all workers at once. Ramp concurrency gradually, respect provider quotas, prioritize workflows with remaining deadlines, and inspect duplicates/partial side effects.

## 10. Fallbacks and Degraded Modes

Fallbacks allow journeys to proceed with reduced capability, provided substitute data or actions maintain valid semantics and security.

| Failing dependency | Usable fallback | Conditions/limits |
|---|---|---|
| Catalog search | Read-only cache/snapshot | Display timestamp and freshness |
| Template registry | Cached immutable template version | Only verified versions |
| Git provider | Queue create/update workflow | Never report repo created before it exists |
| Cloud provisioning | Durable queue + progress status | Deadlines, quotas, and idempotency |
| Observability query | Cached dashboard or alternate backend | Mark stale/partial status |
| Policy engine | Signed policy bundle/cache | Clear TTL, revocation, and fail-safe |
| Identity provider | Verify tokens/JWKS cache | Per token expiry and revocation policy |
| Secret manager | Existing delivered credentials | Never issue new secrets from old caches if disallowed |
| Recommendation service | Hide recommendations | Zero impact on core journeys |
| Cost analytics | Display latest period data | State last update timestamp |

### 10.1. Fallbacks Must Preserve Semantics

Example catalog snapshot:
- Allow reading service metadata within verified permissions.
- Disallow modifying owners or lifecycles against stale snapshots.
- Display last synchronization timestamp.
- Past max age, display STALE/UNKNOWN.
- Never use caches to expand tenant permissions.

### 10.2. Fail Open or Fail Closed?

Decisions depend on action type:
- Public metadata reads can use caches.
- Tenant data access must preserve isolation.
- Payment/ledger writes typically fail safe per business/security policy.
- Resource provisioning can queue or reject.
- Credential revocation needs a priority path.
- Recommendations can simply be disabled.

Never apply one blanket fallback strategy across everything.

## 11. Provider Adapters and Contract Boundaries

Each provider integration should have an adapter normalizing errors and behavior.

### 11.1. Adapter Responsibilities

- Authentication and credential lifecycles.
- Request/response schema mapping.
- Timeout and deadline propagation.
- Retryable/terminal error classification.
- Rate limit/quota handling.
- Idempotency/correlation.
- Circuit breakers and concurrency control.
- Provider operation polling.
- Normalized status/reason codes.
- Metrics, traces, and audits.
- Version/compatibility management.

### 11.2. Normalized Error Taxonomy

| Normalized error | Provider examples | Action |
|---|---|---|
| TRANSIENT_UNAVAILABLE | 502/503, temporary connection error | Bounded retry/backoff |
| RATE_LIMITED | 429, quota throttling | Retry-After, lower concurrency |
| DEADLINE_EXCEEDED | Call exceeded timeout | Reconcile if side effect unknown |
| AUTHENTICATION_FAILED | Token/key invalid | Stop retrying, rotate/fix credential |
| AUTHORIZATION_DENIED | Missing scope | Terminal/policy review |
| INVALID_REQUEST | 400/schema validation | Terminal, fix payload |
| RESOURCE_CONFLICT | Already exists/version conflict | Read/reconcile then conditional action |
| RESOURCE_NOT_FOUND | 404 | Per operation semantics |
| PROVIDER_OPERATION_PENDING | Async operation non-terminal | Poll with backoff |
| UNKNOWN_OUTCOME | Connection lost after submit | Lookup by idempotency/correlation |
| CAPACITY_EXHAUSTED | Quota/region capacity | Queue/reject and alert |

Never use raw provider error strings as metric labels. Keep raw details inside redacted, access-controlled logs.

### 11.3. Provider Abstractions Must Not Erase Key Differences

Good abstractions standardize common interfaces while preserving provider-specific capabilities like quota dimensions, async operation IDs, conditional creates, region semantics, and `Retry-After`. Hiding essential behaviors can make retries or failovers unsafe.

## 12. Idempotency, Compensation, and Partial Failures

A provider call can succeed even when the client times out. This is a common source of duplicate resources.

### 12.1. Idempotency Contracts

Every logical operation requires:
- Stable request ID.
- Idempotency key.
- Provider operation/resource ID.
- Desired state/version.
- Attempt history.
- Terminal outcome.
- Reconciliation query.

Retries must reuse the same key for the same logical operation. Never generate a fresh key per attempt.

### 12.2. Unknown Outcomes

If a POST create-resource call times out:
1. Do not immediately fire a new POST.
2. Query the provider by operation ID, tags, or deterministic name.
3. Verify owner/tenant/resource attributes.
4. If the resource exists and matches desired state, reconcile the workflow.
5. If absent, retry within budget.
6. If unverifiable, transition to NEEDS_ATTENTION.

### 12.3. Compensation

If the repository succeeded while database provisioning failed, options include:
- Keeping the repository and letting developers retry the resource step.
- Deleting the repository if the transaction contract demands full rollback.
- Auditing and verifying side effects.
- Never deleting resources developers have already started using.

Compensation is a business decision; not every partial failure should wipe everything out.

## 13. Dependency Health and Circuit Scope

Health checks must test specific capabilities without adding disruptive load.

| Check | Purpose | Caution |
|---|---|---|
| Lightweight health endpoint | Process/provider endpoint reachable | Does not prove operations succeed |
| Synthetic read | Verify permissions and read APIs | Use safe test identity/data |
| Synthetic write | Verify end-to-end create/update | Bound with cleanup and quotas |
| Latency/error telemetry | Detect slow/failure trends | Needs sufficient samples |
| Provider status feed | Awareness of provider incidents | Does not replace end-to-end evidence |
| Circuit state | Show adapter open/half-open | Never treat open circuit as root cause |

### 13.1. Health per Operation

A provider might have:
- GET resource working fine.
- CREATE database rate-limited.
- DELETE resource slow.
- Secret rotation API failing.

A single coarse provider health flag is too blunt. Track per capability/operation class, region, and account scope.

### 13.2. Probes Must Not Cause Outages

Never run continuous synthetic creates/deletes in production if they generate cost or tenant impact. Use sandboxes or probes with quotas, TTLs, and verified cleanup.

## 14. Isolation by Tenant, Region, and Workload Class

One large tenant or one failing region must not impact every consumer.

### 14.1. Per-Tenant Isolation

- Dedicated rate limits/quotas.
- Concurrency caps.
- Fair queue scheduling.
- Storage partitions or logical namespaces.
- Per-tenant circuits when quotas are separate.
- Tenant-scoped credentials.
- Dashboards/alerts by cohort using bounded dimensions.

Prevent noisy-neighbor tenants from monopolizing shared worker pools or provider quotas.

### 14.2. Regional Isolation

- Separate circuits per provider endpoint/region.
- Regional queue partitions or routing.
- Regional worker pools.
- Never auto-failover to another region without knowing quotas/capacity.
- Enforce data residency and tenant constraints.
- Keep healthy regions running when the dependency graph permits.

### 14.3. Workload Priority

Tier classes such as:
- Emergency recovery/revocation.
- Production provisioning/deployments.
- Standard onboarding.
- Preview/noncritical cleanup.
- Analytics/best effort.

Priorities need policies and fairness to prevent starvation. Security-critical cleanups must not starve indefinitely just because onboarding traffic is heavy.

## 15. Bulkheads for Control Services and Worker Pools

A worker architecture might split into:
- `worker-git`: Git operations.
- `worker-cloud`: cloud resource provisioning.
- `worker-k8s`: Kubernetes operations.
- `worker-secrets`: secret/certificate actions.
- `worker-cleanup`: resource cleanup.
- `worker-reconcile`: drift and catalog sync.

Each pool owns its concurrency, queue, timeouts, and provider quotas. If the Git provider fails, `worker-git` opens its circuit and buffers its own backlog; `worker-cloud` keeps processing database provisioning.

### 15.1. Shared Databases and Connection Pools

Even with split worker pools, workers may share the workflow database. Protect it:
- Cap connections per workload class.
- Protect pools for API/read paths.
- Keep transaction durations short.
- Never hold DB transactions open while waiting on provider HTTP calls.
- Persist step state before and after external calls.
- Use optimistic concurrency to reduce locking.
- Monitor connection waits and lock contention.

### 15.2. Queue Partitions and Hot Keys

One busy tenant/service can create a hot partition. Choose partition keys matching ordering scopes; never dump all traffic into one partition merely for convenience. Monitor per-partition lag and rebalance impacts.

## 16. Error Propagation and User-Facing Status

IDPs must translate technical failures into actionable developer statuses.

| Internal state | Suggested user-facing message | Action |
|---|---|---|
| Provider rate limited | Provider is rate-limiting; request queued | Show retry/progress; do not ask user to resubmit |
| Provider unavailable | Integration temporarily unavailable | Queue if safe; display owner/status |
| Circuit open | Pausing calls to dependency to avoid repeated errors | Retry after published cooldown |
| Quota exhausted | Resource/provider quota reached | Guide to quota request/owner |
| Credential invalid | Provider connection requires repair | Route to integration owner |
| Unknown outcome | Unverified whether operation completed | Reconciling; do not submit duplicate |
| Partial success | Some steps finished, one requires action | Display step state and support path |
| Deadline exceeded | Task missed deadline | Link runbook/status or safe retry |

Never expose raw provider stack traces, account IDs, secret details, or sensitive data. Provide correlation IDs for support evidence lookup.

### 16.1. Retry Guidance for Users

Never instruct developers to keep clicking Retry if a workflow is queued or its outcome is unknown. The portal should:
- Display the request ID.
- Show current state.
- Show last updated timestamp.
- Distinguish safe retry from submitting a new request.
- Offer cancel if the operation can still be safely cancelled.
- Enable the retry button only when the backend confirms preconditions.

## 17. Observability for Failure Containment

Measure symptoms, mechanisms, and effects.

### 17.1. Metrics

~~~text
idp_dependency_requests_total{
  dependency,
  operation,
  region,
  outcome
}

idp_dependency_request_duration_seconds_bucket{
  dependency,
  operation,
  region,
  le
}

idp_dependency_retries_total{
  dependency,
  operation,
  reason
}

idp_circuit_state{
  dependency,
  operation,
  region
}

idp_bulkhead_active{
  dependency,
  worker_pool
}

idp_bulkhead_rejected_total{
  dependency,
  worker_pool,
  reason
}

idp_queue_oldest_age_seconds{
  dependency,
  job_type,
  region
}

idp_provider_rate_limited_total{
  provider,
  operation,
  region
}
~~~

Labels must have bounded cardinality. Never include request IDs, raw URLs, resource names, or provider error strings.

### 17.2. Traces and Correlation

Traces should capture:
- IDP API request.
- Workflow/job ID.
- Dependency call and timeout.
- Retry attempts.
- Circuit state.
- Queue wait.
- Protected provider operation ID.
- Reconciliation result.

Never log tokens/secrets or raw customer payloads. Use correlation IDs in logs/traces to connect operations; never use them as metric labels.

### 17.3. Dependency and Journey SLIs/SLOs

Track:
- Dependency call success/latency.
- Circuit open duration.
- Retry amplification ratio.
- Bulkhead rejections.
- Queue age/deadline completion.
- End-to-end journey completion.
- Tenant/region impact.
- Recovery time after provider outages.

Good dependency SLOs do not guarantee good journey SLOs; conversely, journeys with fallbacks can keep meeting outcomes even when secondary dependencies fail. Keep both views.

## 18. Alerting When Dependencies Degrade

| Alert | Suggested trigger | Owner |
|---|---|---|
| Provider fast failure | Timeout/5xx rate exceeds threshold | Provider integration owner |
| Provider rate limit | Sustained rise in 429/Retry-After | Integration/capacity owner |
| Circuit open sustained | Circuit open too long | Dependency owner |
| Retry amplification | Attempts/request exceed budget | Workflow owner |
| Bulkhead saturation | Pool active + queue wait/rejections high | Platform runtime owner |
| Queue deadline risk | Oldest age nears/crosses deadline | Journey owner |
| Fallback usage spike | Cache/degraded path spikes abnormally | Feature/dependency owner |
| Credential/auth failures | 401/403 integration errors | Identity/secrets owner |
| Regional isolation breach | Failing region impacts healthy region | Platform network owner |
| Recovery backlog | Queue drain falling behind | Incident commander/platform |

### 18.1. Page by Impact and Time

Isolated provider errors may warrant only a ticket. Page when:
- Critical journey SLOs burn fast.
- A provider outage impacts multiple tenants/regions.
- Recovery/rollback/revocation is blocked.
- Queue deadlines face widespread breaches.
- Circuits/bulkheads are blocking critical functions.
- Fallback TTLs or caches/certs/credentials near expiration.

### 18.2. Avoiding Alert Storms

Deduplicate/group by provider + operation + region; attach affected journeys. One provider outage can generate thousands of job errors, yet operators need one consolidated incident with an affected count rather than paging per job.

## 19. Runbook: Provider Outage

1. Identify provider, operation, region/account, and start time.
2. Confirm failure via telemetry and safe synthetic probes.
3. Check provider status feeds, never relying on them as sole proof.
4. Open/maintain circuits scoped appropriately to the operation.
5. Reduce concurrency and honor `Retry-After`.
6. Stop unsafe retries; preserve durable workflow state.
7. Identify jobs with unknown outcomes or partial side effects.
8. Display degraded status and affected journeys to developers.
9. Prioritize recovery/revocation/cleanup per policy.
10. Monitor queue age, deadlines, and provider quotas.
11. As the provider recovers, run half-open probes and ramp traffic slowly.
12. Reconcile unknown outcomes before replaying.
13. Drain queues respecting rate limits and priorities.
14. Verify resource/catalog state and journey SLIs.
15. Close incident after a verification window and document post-incident actions.

## 20. Runbook: Circuit Breaker Open and Growing Backlog

- Check circuit scope: dependency/operation/region/tenant.
- Verify failure samples and minimum request counts.
- Inspect provider health, 429s, latency, and authentication errors.
- Check whether pools/queues are exhausted.
- Never repeatedly force-reset circuits.
- Identify a small, safe probe.
- Tune retry/backoff if retry amplification is occurring.
- Reduce or pause admission if deadlines are no longer feasible.
- Once probes pass, transition HALF_OPEN under control.
- Ramp concurrency within provider quotas.
- Reconcile jobs with unknown outcomes.
- Monitor oldest age and terminal completion.
- Log circuit transitions and recovery duration.

Never reset a circuit just to turn a dashboard green. If the dependency is still broken, resetting unleashes traffic that can take down the whole platform.

## 21. Testing Failure Containment

Tests must prove that failing dependencies do not exhaust shared resources and independent journeys continue working.

| Test | Fault injection | Expected outcome |
|---|---|---|
| Git provider 503 | Create service while Git API errors | Dedicated Git queue/circuit; catalog reads still work |
| Cloud provider timeout | Time out database provision call | Deadlines and idempotency; no duplicates |
| Provider 429 | Low rate limit | Retry-After, backoff, concurrency drops |
| Policy engine latency | Add response delay | Requests time out per budget; no hung threads |
| Secret manager outage | Cut secret API | Provisioning degraded; running workloads unblocked |
| Observability backend outage | Query/export unavailable | Request path keeps serving; telemetry loss reported |
| Shared pool exhaustion | Slow down Git calls | Bulkheads protect cloud/cleanup pools |
| Tenant noisy neighbor | One tenant sends burst | Other tenants keep fair share |
| Queue burst | Spike arrival rate | Bounded queue/admission; oldest age alerts |
| Circuit open | Exceed failure threshold | Calls fail fast within correct scope |
| Half-open recovery | Provider recovers | Small probes before ramping |
| Retry storm | Workers retry together post-outage | Jitter and budgets spread load |
| DNS timeout | Simulate slow resolver | Appropriate timeouts/circuits; other pools unblocked |
| TLS/auth failure | Invalid cert/key | No infinite retries; alerts right owner |
| Unknown provider outcome | Timeout after create side effect | Lookup/reconcile before retry |
| Partial workflow | Git succeeds, cloud fails | Partial state and proper resume/compensation |
| Regional provider outage | One region fails | Healthy regions continue where isolation permits |
| Provider recovery | Recover with large backlog | Controlled replay, no recovery storm |
| Fallback stale | Cache past TTL | UNKNOWN/STALE; no fake healthy |
| Critical recovery priority | Queue full during rollback/revoke | Emergency lane keeps capacity per policy |
| DLQ replay | Replay failed message after fix | Approval, dedup, and audit |
| Cancellation | User cancels mid-provider-call | Do not assume side effect stopped; reconcile |

### 21.1. Pass Criteria

- Failing dependencies are detected within target time.
- Calls respect deadlines and retry budgets.
- Pools/queues remain bounded without exhausting shared resources.
- Unrelated journeys keep meeting SLOs.
- Side effects are never duplicated.
- User-facing statuses stay honest.
- Alerts reach the right owners with actionable runbooks.
- When providers recover, backlog draining does not cause a secondary outage.

### 21.2. Controlled Chaos Testing

Begin in staging or isolated tenants; set durations, blast radius, abort conditions, and cleanup. Expand only after understanding results and securing proper approvals. Never break production providers or touch real tenants destructively just for demos.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Excessively long timeouts | Threads/connections held, pools drain | Short deadlines across call chains |
| Unbounded retries | Retry storms and provider overload | Retry budgets, backoff, jitter |
| Retrying 4xx/permission errors | Added load, masked config bugs | Error taxonomy |
| Global circuit breaker | One broken operation blocks all capabilities | Scope by dependency/operation/region |
| No bulkheads | One provider starves all workers | Dedicated pools/queues |
| Unbounded queues | Memory/disk exhaustion and unbounded latency | Bounded queues/admission |
| Rate limits without concurrency limits | Too many concurrent in-flight operations | Both rate and concurrency controls |
| Immediately retrying 429s | Worse quota breaches | Retry-After and lower concurrency |
| Fallbacks without TTLs | Stale data treated as current | Freshness state and expiry |
| Failing open on all policies | Broken isolation/security | Per-action fail semantics |
| Treating timeouts as unexecuted side effects | Duplicate resources created | Unknown outcome reconciliation |
| Queue depth as sole alert | False positives/negatives | Oldest age/deadlines/service rates |
| Shared pool across all providers | Failures cascade across dependencies | Per-integration bulkheads |
| Provider status page as sole evidence | Misses tenant/region-specific issues | Synthetics + end-to-end telemetry |
| Replaying entire backlog at once | Recovery storm | Bounded ramp-up |
| Raw provider errors as metric labels | Cardinality explosion | Normalized reason codes |
| Missing owner/fallback routing | Unhandled alerts | Catalog ownership and fallback |
| Non-idempotent user-facing retries | Duplicate submits and repeated side effects | Stable idempotency keys |
| Probes continuously creating prod resources | Cost and side effects | Sandboxes/TTLs/cleanup |
| Not testing independent capabilities | One provider outage downs whole IDP | Failure containment E2E tests |

## 23. Per-Integration Containment Design Checklist

Before shipping a provider integration to production, confirm:

1. **Dependency owner:** Team, on-call, escalation, and support contract?
2. **Criticality:** Which journeys depend on it; which ops are critical/optional/recovery-critical?
3. **Failure domain:** Provider, region, account, tenant, endpoint, and quota scope?
4. **Timeouts:** Connect/read/operation timeouts and propagated deadlines?
5. **Cancellation:** How are side effects handled when clients hit deadlines?
6. **Retries:** Retryable/terminal errors, attempts, backoff, jitter, `Retry-After`?
7. **Idempotency:** Logical operation keys, provider operation IDs, and unknown outcome lookups?
8. **Circuit breakers:** Scope, thresholds, minimum samples, cooldown, and half-open probes?
9. **Bulkheads:** Pools, queues, concurrency, connection, and per-tenant limits?
10. **Rate limits:** Request rates, concurrency, quotas, and admission behavior?
11. **Queues:** Durability, age, expiry, priority, DLQ, and replay?
12. **Fallbacks:** Semantics, TTLs, freshness, security, and user-facing status?
13. **Provider adapters:** Normalized errors, schema/versioning, and capability differences?
14. **Observability:** Request/attempt metrics, traces, circuits, pools, queues, and journey SLIs?
15. **Alerting:** Symptoms, diagnostics, severity, owners, fallbacks, and runbooks?
16. **Recovery:** Half-open, ramp-up, reconciliation, replay, and verification?
17. **Isolation:** Tenant, region, workload class, and shared resource boundaries?
18. **Testing:** Timeouts, 429s, 5xx, partial side effects, retry storms, circuits, and recovery?
19. **Security:** Credentials, logs, tenant scope, emergency actions, and audits?
20. **Developer experience:** Status messages, ETA/age, safe retries, and support paths?

### Hands-On Exercise: Isolating a Cloud Provider Incident in Provisioning Workflows

An IDP serves 40 development teams and integrates:
- Git provider for creating repositories.
- Cloud provider for provisioning PostgreSQL and object storage.
- Kubernetes API for creating namespaces and deploying.
- Secret manager for binding credentials.
- Service catalog for recording owner/resource mappings.
- Message broker and workflow workers for async execution.

For 20 minutes, the cloud provider returns 503/429 on database creation APIs. The Git provider remains healthy. The provisioning queue grows; current worker pools are shared across Git, cloud, cleanup, and reconciliation. Some cloud requests time out after the provider creates the resource while the response never reaches the IDP. Simultaneously, a high-priority production rollback request arrives.

Design:

**A — Dependency map:** Classify each provider by journey, operation, region, tenant quota, failure domain, and owner.

**B — Timeout/retry:** Set deadlines for create-database; distinguish 503, 429, timeouts, auth failures, and unknown outcomes; specify backoff/jitter/`Retry-After`.

**C — Containment:** Design circuit breakers scoped to cloud create operations, bulkheaded worker pools, per-provider concurrency, and tenant fairness.

**D — Admission/queue:** Decide when to accept, queue, or reject new requests; set max queue age, priorities, DLQs, and recovery ramps.

**E — Idempotency/reconciliation:** Handle databases created without recorded resource IDs; use correlation tags, provider lookups, and safe compensation.

**F — Fallbacks:** Keep Git/catalog/observability capabilities working; display provisioning degraded; preserve secret and policy semantics.

**G — Emergency lane:** Ensure production rollbacks are not starved by cloud provisioning backlogs; define owners, authorization, and audits.

**H — SLI/SLO:** Pick dependency availability/latency, provisioning completion/deadlines, queue age, retry amplification, and journey SLOs.

**I — Runbook/testing:** Write at least fifteen tests covering 503s, 429s, timeout-after-create, pool exhaustion, circuit open/half-open, tenant bursts, queue deadlines, DLQ replay, provider recovery, and rollback priority.

Deliverables should include a dependency inventory, call graph, timeout/retry contract, circuit/bulkhead policy, queue/admission rules, normalized error taxonomy, SLIs/SLOs, alert routing, runbooks, and a test matrix. Success is achieved when **the cloud provider can go down without taking down Git, catalog, cleanup, observability, or independent journeys; affected workflows show clear states, avoid duplicate resources, and recover at the pace the provider permits**.

**Limiting cascading failures is an architectural property of an IDP, not an ad-hoc firefighting step during a provider outage.** When every integration has tailored timeouts, retry budgets, circuits, bulkheads, rate limits, queues, and fallbacks; when tenants and regions are isolated; and when unknown side effects are reconciled before replay, a single failing dependency degrades only its relevant scope instead of becoming a platform-wide outage.
