# Configuring Bounded Retries, Timeouts, and Backoff

In an **Internal Developer Platform (IDP)**, a developer can select a template, click **Create service**, request a database, or deploy a new version without manual operations tickets. These golden paths traverse multiple systems such as the service catalog, policy engine, Git provider, Kubernetes, and cloud APIs. Any of those systems can occasionally be slow, overloaded, or temporarily unresponsive.

If a worker stops immediately on a brief network glitch, users have to resubmit requests repeatedly. If a worker retries endlessly, the IDP wastes resources, puts extra pressure on target systems, leaves jobs stuck running forever, and even creates duplicate resources. Therefore **retries, timeouts, and backoff** must be designed together with provable, observable bounds.

This lesson belongs to the **Asynchronous Execution** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. The goal is designing the platform as **an internal product**: developers receive reliable golden paths, errors are clearly explained, access controls and policy guardrails are never bypassed during retries, and the platform team measures waiting times and retry impact on developer experience.

## 1. Three questions before adding a retry

Suppose a developer requests deploying a new image for `orders-api` to `dev`. A worker calls the registry to verify the digest, updates the Deployment, and watches the rollout. When a target API fails to respond, answer:

1. **Should it be retried?** Can the error recover on its own, or will the same request fail identically? Did the operation already create a side effect?
2. **If yes, when should it retry?** Give the dependency time to recover, honor `Retry-After`, cap concurrency, and avoid all workers retrying together.
3. **When should it stop?** Enforce per-attempt timeouts, max attempts, and an overall deadline; once limits expire, persist state and identify who owns the next action.

A retry is a **conditional operational decision**, not a `while True` loop in code.

### Key concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Attempt** | One execution try of a specific step | A single Kubernetes API call to patch an image |
| **Attempt timeout** | Maximum time allowed for one attempt | At most 10 seconds for the API call |
| **Backoff** | Waiting interval before the next attempt | 2 seconds, then 4 seconds, then 8 seconds |
| **Jitter** | Randomness added to spread out retry times | Pick a random delay within a range |
| **Max attempts** | Maximum tries, **including the first try** if defined by contract | `maxAttempts=5` = at most 1 initial try + 4 retries |
| **Step deadline** | Point by which a step must finish, including retry waits | Image verification must finish within 60 seconds |
| **Operation deadline** | Total budget for the entire business flow | Service onboarding automation capped at 30 minutes |
| **Queue visibility timeout / job lease** | Window during which a worker owns processing a message/job; governs redelivery | Worker must renew lease when running long |
| **Circuit breaker** | Temporarily halt calls to a severely failing dependency | Stop calling a registry returning widespread `503`s |
| **Retry budget** | Cap on retry volume per job, team, or dependency | Controlled maximum retry ratio |

**Key takeaway:** `request timeout`, `worker lease`, and `operation deadline` are three different time limits. An HTTP request timing out does not mean the worker stopped; a lease expiring does not cancel an in-flight side effect; an operation deadline expiring does not automatically roll back created resources.

## 2. Why immediate retries and infinite retries are dangerous

Consider an overloaded image registry. 200 jobs simultaneously receive `503`. If each job immediately retries 5 times, the registry gets hit by 1,000 extra requests in a very short window, prolonging the outage. This phenomenon is commonly called a **retry storm**. If many clients share identical fixed wait intervals, they wake up together at the exact same moment (**thundering herd**).

~~~mermaid
flowchart TD
    A["200 workers receive 503 simultaneously"] --> B{"Retry policy"}
    B -->|Immediate, unbounded retries| C["Request spike"]
    C --> D["Dependency stays overloaded longer"]
    D --> C
    B -->|Bounded + backoff + jitter| E["Calls spread out over time"]
    E --> F{"Dependency recovers before deadline?"}
    F -->|Yes| G["Worker retries and verifies outcome"]
    F -->|No| H["Stop automatically, persist error, alert appropriately"]
~~~

Excessive retries cause other problems too:

- **Tying up workers:** holding threads or connections while sleeping instead of returning capacity to the orchestrator.
- **Confusing UX:** the portal shows `RUNNING` for hours even though the system can no longer self-recover.
- **Blowing quotas:** repeated calls on rate-limited APIs hit limits harder, potentially affecting other tenants.
- **Error amplification:** a multi-step request where several SDK layers each auto-retry can multiply call volume dramatically.
- **Duplicate side effects:** if a write succeeded but the response was lost, blind retries can create duplicate databases, repositories, or environments.

The goal is not maximizing attempts, but **increasing recovery probability within a bounded budget of time and resources**.

## 3. Only retry errors that are recoverable and safe to repeat

A retry policy requires all of these conditions together:

\[
\operatorname{retryAllowed}
=
\operatorname{transientOrRecoverable}
\land
\operatorname{sideEffectSafe}
\land
\operatorname{budgetRemaining}
\land
\operatorname{policyStillAllows}
\]

Here `sideEffectSafe` means the operation is read-only, idempotent, or verified not to have applied previously. This is a **decision model**, not a substitute for per-dependency classification.

| Error/event | Auto-retry? | Reason and handling |
| --- | --- | --- |
| `429 Too Many Requests` from target API | **Usually yes** | Respect rate limits and `Retry-After`; reduce concurrency |
| `502/503` or brief disconnect on read-only API | **Usually yes** | Backoff + jitter, finite attempts and deadline |
| Brief Kubernetes API glitch reading Deployment status | **Usually yes** | Re-read once dependency recovers |
| `400/422` from invalid input | **No** | User fixes schema/values; repeating the same payload will not help |
| Image digest missing from verified registry | **No**, unless documented sync lag exists | Require selecting/pushing a valid artifact |
| `403` from policy blocking production deploy | **No** | Stop or wait for valid new approval |
| `403` from worker RBAC missing intended permission | **Do not keep retrying** | Platform team fixes worker/Role configuration |
| Timeout after database-creation call | **Cannot conclude yet** | Move to `VERIFYING`, inspect actual outcome before trying |
| Kubernetes rollout not Ready after successful patch | **Do not re-patch blindly** | Continue observing rollout within a separate deadline |
| Prolonged dependency outage after budget exhausted | **No** | End automatic retries, record error code, route to triage |

HTTP status is only a signal. The same `403` can be an intended business policy check or an execution-plane RBAC bug. The same `404` can be a missing artifact or read-after-write lag. An IDP should classify by **operation type, failure source, authorization context, provider contract, and side-effect certainty**.

Workers must recheck policy and approvals before every privileged side effect when a request may have waited. Prior request acceptance does not keep user permissions valid forever.

## 4. Designing layered timeouts from outside in

A self-service flow has multiple timeout layers. Without understanding boundaries, a platform team might configure 2-minute timeouts per layer and end up with a 20-minute job because multiple steps and SDKs retry independently.

~~~mermaid
flowchart LR
    A["Developer / CLI"] --> B["Intake API"]
    B --> C["Job store + queue"]
    C --> D["Worker"]
    D --> E["Kubernetes / Cloud API"]
    D --> F["Wait for rollout or Ready condition"]
    G["Operation deadline"] -. covers entire flow .-> B
    G -. covers entire flow .-> C
    G -. covers entire flow .-> D
    H["Step deadline"] -. constrains .-> D
    I["Attempt timeout"] -. constrains single call .-> E
~~~

| Layer | Configuration rule | Meaning on expiration |
| --- | --- | --- |
| **Intake HTTP API** | Short, enough to auth, validate, and commit job | Client gets error/timeout; must look up via idempotency key if commit status is unclear |
| **Queue wait budget** | Limit wait time before a worker picks up the job | May mark `EXPIRED` or reprioritize depending on job type |
| **Step deadline** | Covers attempts and backoff for a single step | Stop auto-retrying step; preserve completed work |
| **Attempt timeout** | Limits a single SDK/HTTP call or activity | Cancel local wait if supported; verify whether side effect may still be running |
| **Worker lease / broker visibility** | Sufficient for claim, renewed as needed; recovery on expiry | Another worker may take over; requires fencing/idempotency |
| **Operation deadline** | Covers the entire end-to-end flow meaningful to developers | Transition operation to timeout/failure or manual action; does not guarantee rollback |
| **External readiness deadline** | Limits waiting for a resource to reach `Ready` | Report `NOT_READY` with evidence; created resource side effects may still exist |

**Timing example:** the API returns `202 Accepted` after committing the job instead of waiting for a Deployment to become ready. The job might sit in the queue for 5 seconds, the worker patches the image in 3 seconds, and then waits up to 10 minutes for rollout. The HTTP intake timeout must never become the rollout timeout.

### Limits must be consistent

Each attempt timeout must be less than or equal to **the remaining step and operation budget**. Starting a 30-second attempt when only 4 seconds remain on the overall deadline breaks the timing contract.

Budget calculation example:

~~~text
operation_deadline_at = 09:15:00
step_deadline_at      = 09:12:00
now                   = 09:11:57

remaining_operation   = 183 seconds
remaining_step        = 3 seconds
configured_attempt    = 10 seconds

attempt_timeout       <= min(183, 3, 10) = 3 seconds
~~~

In production, reserve a reasonable buffer for committing state and handling cancellation; do not start a new attempt if remaining time is too short to complete safely. Local timeouts should use a **monotonic** clock within a process; durable deadlines are stored in UTC and must account for clock skew across hosts/DBs.

### Timeout does not guarantee stopping side effects

When a client stops waiting at 10 seconds, the cloud provider may still finish creating the database at 30 seconds. That is why a timed-out **write** step requires special handling: `UNKNOWN_OUTCOME` or `VERIFYING`, lookup by operation key/resource ID, and retrying only when proven safe.

## 5. Exponential backoff: capped spacing between retries

A common formula for the **`k`-th retry** after an attempt fails is:

\[
b_k=\min\left(b_{\max},\, b_0\cdot 2^{k-1}\right),\qquad k=1,2,\ldots
\]

Where:

- `b_0`: base wait before the first retry.
- `b_max`: cap so waits do not grow indefinitely.
- `k`: the **retry** index, not the 1-based attempt index of the whole job.

Suppose `b_0=2s`, `b_max=16s`, and at most **5 attempts including the initial try** (meaning up to 4 retries):

| Try | Wait before try (no jitter) | Cumulative wait |
| --- | ---: | ---: |
| Attempt 1 | 0 seconds | 0 seconds |
| Attempt 2 | 2 seconds | 2 seconds |
| Attempt 3 | 4 seconds | 6 seconds |
| Attempt 4 | 8 seconds | 14 seconds |
| Attempt 5 | 16 seconds | 30 seconds |

If each attempt has up to 10s timeout, the **configured sum** is 50s of execution + 30s of waiting = **80 seconds**, excluding queue wait or commit overhead. With `stepDeadline=60s`, the scheduler **must stop before exceeding the deadline**; never assume all 5 attempts will always run. These numbers illustrate the math, not a recommended config for every service.

### Fixed, linear, or exponential backoff?

| Strategy | Formula | Best suited for | Risk |
| --- | --- | --- | --- |
| No delay | 0 | Only ultra-brief, tightly controlled errors | Retry storm |
| Fixed interval | `b_k=b` | Lightweight polling with predictable load | Clients easily synchronize |
| Linear | `b_k=min(cap, k×b)` | Moderate spacing growth | Insufficient load reduction during long outages |
| **Exponential capped** | `min(cap,b×2^(k-1))` | Network errors, rate limits, overloaded services | Needs jitter, deadline, and cap |
| Server-directed | Based on `Retry-After` or rate-limit headers | Provider explicitly tells when to try next | Must parse/validate and stay within deadlines |

Exponential backoff does not replace an attempt cap. With `cap=16s` and no `maxAttempts` or deadline, the system can still retry every 16 seconds **forever**.

## 6. Jitter: keeping thousands of workers from waking up together

If 1,000 jobs fail at `09:00:00` and all wait exactly 2 seconds, they all call back together at `09:00:02`. **Jitter** randomizes wait durations so dependencies recover more smoothly.

Common options:

| Style | Delay formula given cap `b_k` | Characteristics |
| --- | --- | --- |
| No jitter | `delay=b_k` | Simple, prone to synchronization |
| **Full jitter** | `U(0,b_k)` | Strong dispersion, mean equals `b_k/2` |
| Equal jitter | `b_k/2 + U(0,b_k/2)` | Avoids ultra-short delays, less dispersion |
| Decorrelated jitter | Based on previous delay and randomness, capped | Can fit long retry chains; requires explicit formula |

`U(a,b)` is a uniformly distributed random value between `a` and `b`. With full jitter and `b_k=8s`, workers pick different times across 0–8 seconds. Note that full jitter does not **guarantee** zero collisions; it reduces synchronization.

### Combining with Retry-After

HTTP `Retry-After` can be **seconds** or an **HTTP date**. If the server asks to wait at least 20 seconds, full jitter `U(0,8)` must not fire earlier than that minimum. A practical strategy:

1. Parse and validate `Retry-After`; compute the provider's minimum wait time.
2. Compute internal backoff with jitter.
3. Schedule the retry **no earlier than** both the provider floor and the internal backoff.
4. Check quotas, concurrency, and overall deadline before scheduling.
5. If the earliest valid retry falls past the deadline, end auto-retries and transition state per policy.

You can add jitter **after** the provider's minimum time to avoid everyone firing right when the window reopens. Share rate limiters across workers using the same credential/token or tenant.

## 7. Configuring retry policies per IDP step type

Never apply one uniform policy across an entire service-creation golden path. Data reads, resource creation, and condition-wait steps fail differently.

~~~yaml
# Illustrative config, not standard syntax for any specific workflow engine.
workflow:
  operationDeadline: 30m
  maxConcurrentStepsPerTenant: 10

steps:
  - key: resolve_image
    operation: READ_IMAGE_METADATA
    attemptTimeout: 5s
    stepDeadline: 45s
    retry:
      maxAttempts: 5        # Includes initial try
      baseDelay: 2s
      maxDelay: 12s
      jitter: full
      retryableCodes:
        - REGISTRY_RATE_LIMITED
        - REGISTRY_UNAVAILABLE

  - key: ensure_repository
    operation: ENSURE_REPOSITORY
    attemptTimeout: 15s
    stepDeadline: 2m
    retry:
      maxAttempts: 3
      baseDelay: 3s
      maxDelay: 15s
      jitter: full
      retryableCodes:
        - GIT_PROVIDER_TEMPORARY_FAILURE
    idempotencyKeySource: jobId_and_stepKey
    verifyOutcomeAfterTimeout: true

  - key: await_deployment_ready
    operation: OBSERVE_DEPLOYMENT
    stepDeadline: 10m
    pollInterval: 10s
    pollJitter: true
    readinessCondition: DeploymentReady
~~~

This configuration highlights three points:

- **Reading image metadata** is safe to repeat; retry transient registry errors within a short window.
- **Ensuring repository existence** has side effects; use a stable identifier, reconcile after timeouts, and avoid blind `create` calls.
- **Awaiting Deployment Ready** is observing a condition over time, not re-patching the image every 10 seconds. Use watches/events instead of polling where appropriate.

In production golden paths, an approval step may wait hours or days. Use a **durable timer/signal** and separate business deadline—never sleep a worker or poll at high frequency asking "is it approved yet?".

## 8. Scheduler persisting retry timestamps durably

In asynchronous systems, waiting for retry **should not** rely on `sleep` inside a worker occupying a slot. If the process restarts, in-memory timers vanish and the worker loses track of when to run next. Persist `nextRunAt` in the job/step store.

~~~mermaid
sequenceDiagram
    participant Worker as Worker
    participant DB as Job/step store
    participant Scheduler as Scheduler
    participant Queue as Queue / broker
    participant Target as Target system

    Queue->>Worker: StepReady(jobId, stepKey)
    Worker->>DB: Claim step with lease/fence
    Worker->>Target: Call operation with attempt timeout
    Target-->>Worker: 503 Service Unavailable
    Worker->>Worker: Classify failure + compute backoff
    Worker->>DB: Transaction: RETRY_WAIT + nextRunAt + outbox if needed
    Worker-->>Queue: Ack after durable persistence
    Scheduler->>DB: Find due RETRY_WAIT steps
    Scheduler->>DB: Conditionally transition READY + outbox
    DB-->>Queue: Outbox relay emits StepReady
    Queue->>Worker: May deliver duplicate messages too
    Worker->>DB: Conditionally claim from READY
~~~

Minimum per-step state to persist:

~~~json
{
  "jobId": "job_82e",
  "stepKey": "resolve_image",
  "status": "RETRY_WAIT",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRunAt": "2026-12-01T09:03:12Z",
  "stepDeadlineAt": "2026-12-01T09:03:40Z",
  "lastError": {
    "code": "REGISTRY_UNAVAILABLE",
    "category": "TRANSIENT",
    "source": "artifact_registry"
  },
  "correlationId": "corr_14b"
}
~~~

This is an example schema, not a mandatory contract. Also record state commit times, policy decisions, and attempt history for investigations. At `nextRunAt`, the scheduler conditionally transitions the step to `READY`. Queue signals may duplicate or drop; the job store decides which step is **actually** claimable.

If the broker supports delayed messages, you can use them to optimize wakeups. Still account for lost or duplicate messages and reconcile against the source of truth; do not store retry schedules exclusively in an ephemeral queue message when high durability is required.

### Worker leases differ from retry delays

A lease protects **ownership of one attempt**, whereas backoff defines **when to create the next attempt**. When an attempt runs long, the worker must renew its lease or split work into checkpoints. When transitioning to `RETRY_WAIT`, the worker releases its claim; the scheduler must not treat a step resting in backoff as still needing an active lease.

If a worker dies after a side effect but before committing, the lease expires and redelivery may occur. Use a **fencing token** to keep stale workers from updating the job store; target systems still need idempotency or version controls to avoid duplicate side effects.

## 9. Budgeted retry algorithm with authorization checks

A retry decision requires full context: step state, attempts started, deadlines, failure category, rate limits, and side-effect evidence. The pseudocode below shows these control points; `store`, `policy`, and `provider` are illustrative adapters:

~~~python
async def execute_step(message):
    claim = await store.claim_if_ready(message.job_id, message.step_key)
    if claim is None:
        return  # Duplicate message or job already transitioned.

    step = claim.step
    job = claim.job

    # Never treat a past policy decision as a permanent permit.
    if not await policy.still_authorized(job, step):
        await store.fail_if_fenced(
            claim, code="POLICY_DENIED", action="REQUEST_ACCESS"
        )
        return

    remaining = min(
        seconds_until(step.deadline_at),
        seconds_until(job.operation_deadline_at),
    )
    if remaining <= MIN_SAFE_ATTEMPT_WINDOW:
        await store.expire_if_fenced(claim, code="DEADLINE_EXCEEDED")
        return

    attempt_timeout = min(step.configured_attempt_timeout, remaining)
    try:
        result = await provider.ensure_effect(
            step.intent,
            operation_key=f"{job.id}:{step.key}",
            timeout=attempt_timeout,
        )
        await store.succeed_if_fenced(claim, result)
        return

    except AmbiguousWriteTimeout:
        # Cannot tell whether the side effect occurred.
        await store.mark_verifying_if_fenced(claim)
        return

    except DependencyError as exc:
        decision = classify_with_context(exc, step, job)

        if decision.kind != "TRANSIENT" or not step.retry_is_safe:
            await store.fail_if_fenced(claim, decision.safe_code)
            return

        if step.attempts_started >= step.max_attempts:
            await store.fail_if_fenced(
                claim, code="RETRY_ATTEMPTS_EXHAUSTED"
            )
            return

        delay = compute_capped_backoff_with_jitter(
            base=step.retry_base,
            cap=step.retry_cap,
            retry_index=step.attempts_started,
            retry_after=decision.retry_after,
        )
        if delay >= seconds_until(step.deadline_at):
            await store.expire_if_fenced(claim, code="RETRY_DEADLINE")
            return

        await store.schedule_retry_if_fenced(
            claim, next_run_at=utc_now() + delay,
            safe_code=decision.safe_code,
        )
~~~

**Implementation notes:**

- The pseudocode assumes `attempts_started` was incremented **atomically on claim**; the first retry index equals 1 after the first failed attempt. Keep this definition consistent across code, config, and metrics.
- `seconds_until` must handle durable timestamps and clock skew properly; recompute remaining budget after an attempt completes instead of reusing the pre-call value.
- Retry logic must enforce **the operation deadline**, a safety buffer for commits/cleanup, and cancellation state; the shortened example checks only part of this when scheduling.
- `provider.ensure_effect` is safe only if backed by real idempotency/reconciliation; a function name creates no guarantee.
- If `retry_after` exceeds the deadline, the scheduler must terminate or transition per contract rather than silently calling early.
- If the step was canceled, permissions were revoked, or policy changed, never run a new attempt even when the retry timer fires.

Never route `PolicyDenied` or schema errors into `DependencyError` just to reuse a retry loop. Classify by business meaning, error source, and actual outcome first, then apply budgets.

## 10. Layered retries: avoiding multiplicative call explosion

An IDP stack has multiple potential retry points: the CLI resending `POST`, API gateway retrying the backend, queue redelivering messages, worker retrying activities, HTTP SDK auto-retrying, and cloud providers retrying internally. If each layer independently allows 3 tries, downstream call volume can scale as the **product of attempts**—e.g., three layers × 3 = 27 calls—without coordination and boundaries.

~~~mermaid
flowchart LR
    A["Developer CLI"] --> B["API gateway"]
    B --> C["Job/API"]
    C --> D["Queue"]
    D --> E["Worker"]
    E --> F["SDK"]
    F --> G["Provider"]
    A -. retry POST .-> B
    B -. proxy retry .-> C
    D -. redelivery .-> E
    E -. step retry .-> F
    F -. SDK retry .-> G
~~~

Suggested boundaries:

| Layer | Appropriate rule |
| --- | --- |
| **CLI / portal → API** | Use `Idempotency-Key` and operation lookup; client retries lost requests without creating new jobs |
| **Gateway → API** | Tightly restrict retries, especially on mutating requests; preserve idempotency keys |
| **API → database/outbox** | Commit in one transaction; on uncertain commit, look up idempotency rather than assuming unreceived |
| **Broker → worker** | Allow redelivery with conditional worker claim; broker does not guarantee exactly-once side effects |
| **Worker → dependency** | Single owner for business retry policy and end-to-end deadlines; inspect default SDK retry settings |
| **Dependency/provider** | Honor quotas and backpressure signals; never assume provider rolled back on HTTP timeout |

Choose **one primary owner** for business retries—typically the job scheduler or workflow engine. SDKs should either perform only ultra-short retries counted inside the attempt budget, or disable auto-retries on duplicate-prone writes so the worker actively reconciles.

## 11. Idempotency and post-side-effect timeouts: a mandatory boundary

Suppose the IDP provisions a `dev` database for `orders-api`:

1. The worker sends `CreateDatabase`.
2. The cloud provider accepts the request and starts provisioning.
3. The connection times out before the worker receives `databaseId`.
4. The scheduler sees the timeout and prepares the next attempt.

If the retry generates a new random resource name, the IDP can create two databases. **A client timeout does not prove the write failed.** Create/modify/delete steps require a reconciliation path.

~~~mermaid
flowchart TD
    A["Send write command to provider"] --> B{"Definitive response received?"}
    B -->|Succeeded| S["Save resource ID, SUCCEEDED"]
    B -->|Confirmed input/policy error| F["Stop, record ACTION_REQUIRED/POLICY_DENIED"]
    B -->|Timeout or lost response| U["UNKNOWN_OUTCOME"]
    U --> Q["Lookup by operation key, resource ID, and owner"]
    Q --> V{"Evidence of outcome?"}
    V -->|Resource exists matching intent| S
    V -->|Absent and safe to retry| R["Retry with idempotency + budget"]
    V -->|Uncertain, deadline expired| O["NEEDS_PLATFORM_ACTION"]
    R --> A
~~~

Controls:

- **Stable operation key:** e.g., `jobId:stepKey` for the same intent. Never vary the key by attempt number.
- **Provider idempotency key:** use deduplicating APIs where supported; know their scope, TTL, and payload-immutability rules.
- **Deterministic identifiers and lookup:** derive names/tags from service ID; inspect to confirm owner, tenant, and target config.
- **Read-after-write and eventual consistency:** an immediate `404` after timeout does not always prove non-existence; follow the provider's contract.
- **Fencing/versioning:** workers with expired leases must not overwrite newer results; in Kubernetes use `resourceVersion`/field ownership or serialize by service/environment.
- **Human review on uncertainty:** if high-risk effects cannot be verified, halt automatic execution and escalate per runbook.

Retrying **read-only operations** carries less side-effect risk, yet still requires quotas and time caps so dependencies are not overwhelmed. Some "GET" calls also incur cost or audit trails downstream; never treat them as completely free.

## 12. Polling, readiness, and timeouts for terminal resource states

Not every "not done yet" is an error. When the IDP submits a Deployment update and Pods are not yet `Ready`, repeating the patch every few seconds can trigger unnecessary rollouts. Separate:

- **Submit timeout:** deadline to send configuration changes to Kubernetes/cloud.
- **Reconciliation/readiness timeout:** deadline waiting for the target system to reflect desired state.
- **Polling interval or event subscription:** frequency of status checks; with jitter, rate limits, and restart resumability.

Example reading Kubernetes conditions:

~~~python
async def wait_for_deployment_ready(
    deployment_ref, expected_generation, deadline_at
):
    while utc_now() < deadline_at:
        deployment = await kube.get_deployment(deployment_ref)

        observed = deployment.status.observed_generation
        ready = readiness_condition_is_true(deployment)
        if observed >= expected_generation and ready:
            return "READY"

        if condition_reports_permanent_failure(deployment):
            return "FAILED_WITH_REASON"

        await durable_scheduler.wait_or_reschedule(
            interval_seconds=10,
            jitter=True,
            deadline_at=deadline_at,
        )

    return "READINESS_DEADLINE_EXCEEDED"
~~~

This is **pseudocode**: `durable_scheduler.wait_or_reschedule` represents a resumable wait mechanism, not necessarily an in-process `await sleep`. `Ready` and `observedGeneration` must correspond to the desired configuration and application readiness policy. On deadline expiration, the worker can report `NOT_READY` or `DEGRADED` with diagnostic info; the Deployment may continue rolling out afterward.

Reliable watches/events can reduce polling; resyncs, timeouts, and missed-event recovery are still required.

## 13. Retry budgets, concurrency caps, and tenant fairness

Even `maxAttempts=5` per job creates heavy load when tens of thousands of jobs fail together. Enforce **system-wide** limits, not just per-job limits:

| Limit | Purpose | Illustrative example |
| --- | --- | --- |
| Per-job max attempts | Keep one job from retrying forever | Up to 5 attempts for image verification |
| Per-step deadline | Bound step processing time | 45 seconds for registry read step |
| Per-operation deadline | Keep onboarding from hanging indefinitely | 30 minutes for automated phase |
| Per-tenant concurrency | Keep one team from monopolizing workers | Max 10 concurrent steps per tenant |
| Per-provider request rate | Respect external API limits | Token bucket per cloud account |
| Error-group retry budget | Keep retries from dominating traffic | Cap retries as a fraction of original requests |
| Queue-age threshold | Spot jobs waiting too long | Alert when p95 queue wait breaches SLO |
| Circuit breaker | Protect a broadly failing dependency | Temporarily pause new registry attempts |

These numbers are illustrative only. Derive thresholds from provider capacity, SLOs, measured load, and developer commitments—never copy example values into production unmeasured.

### Circuit breakers and backpressure

When the registry returns widespread `503`s, a circuit breaker can temporarily block new calls. In **half-open** state, only a small probe volume tests recovery before fully reopening. Distinguish:

- **Job retry budget:** limits retries for one job.
- **Dependency rate limit/backpressure:** caps total traffic to a provider.
- **Circuit breaker:** prevents incident amplification, without immediately failing every queued job prematurely.

In multi-tenant IDPs, pair fair sharing with explainable priority classes. Emergency production deploys may take priority by policy, without bypassing quotas or infrastructure permissions.

## 14. Job state and developer experience during retries

A helpful UI tells developers **whether the job is self-healing, waiting on user action, or stopped automatically**. Never flash `FAILED` on every transient attempt failure while valid retries remain.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Verified outcome
    RUNNING --> RETRY_WAIT: Transient error, budget left
    RETRY_WAIT --> QUEUED: nextRunAt reached and authorized
    RUNNING --> VERIFYING: Timeout after side effect
    VERIFYING --> SUCCEEDED: Expected resource found
    VERIFYING --> RETRY_WAIT: Safe to retry
    RUNNING --> ACTION_REQUIRED: Invalid input
    RUNNING --> BLOCKED_POLICY: Missing permission/approval
    RUNNING --> NEEDS_PLATFORM_ACTION: Retries exhausted or platform defect
    RETRY_WAIT --> NEEDS_PLATFORM_ACTION: Deadline exceeded
    VERIFYING --> NEEDS_PLATFORM_ACTION: Unverifiable
    ACTION_REQUIRED --> FAILED: Close revision
    BLOCKED_POLICY --> FAILED: Expired or final denial
    NEEDS_PLATFORM_ACTION --> FAILED: Closed after triage
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Example status API response:

~~~json
{
  "operationId": "op_583e",
  "service": "orders-api",
  "environment": "dev",
  "status": "RETRY_WAIT",
  "step": "resolve_image",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRetryAt": "2026-12-01T09:03:12Z",
  "deadlineAt": "2026-12-01T09:03:40Z",
  "error": {
    "code": "REGISTRY_UNAVAILABLE",
    "category": "TRANSIENT",
    "message": "Registry is temporarily unavailable. The platform will retry automatically.",
    "userAction": "NONE"
  },
  "links": {
    "self": "/v1/operations/op_583e"
  }
}
~~~

During `VERIFYING`, the portal should say "Verifying outcome to prevent duplicate resources" and discourage resubmitting identical requests. For input errors, offer **Edit request**; for policy errors, show the approval path; for platform defects, show the correlation ID and investigation status.

An API should return `202 Accepted` only after work is durably recorded per contract. If the `POST` response itself is lost, the developer should have an idempotency key to look up/recover the original job. Status-read APIs must enforce tenant and resource authorization; knowing `operationId` alone is never sufficient.

### Clear status language

| Status | What developers need to see | Action |
| --- | --- | --- |
| `RUNNING` | Active step and start time | Monitor progress |
| `RETRY_WAIT` | Transient error, next retry time, attempt count and cap | Monitor; do not resubmit request |
| `VERIFYING` | Command sent, outcome uncertain | Wait for reconciliation; track job ID |
| `ACTION_REQUIRED` | Invalid fields and how to fix | Edit and submit an audited new revision |
| `BLOCKED_POLICY` | Unmet permission/approval criteria | Pick valid scope or request approval |
| `NEEDS_PLATFORM_ACTION` | Recovery budget exhausted or platform defect | Platform investigates per runbook |
| `SUCCEEDED` | Verified outcome, resulting resources/URLs | Use the service |

Never compute a completion percentage from retry attempts. "Attempt 4/5" does not mean "80% deployed."

## 15. Logging, metrics, and SLOs for tuning configuration

Observe retries from both **infrastructure capacity** and **developer experience** perspectives.

| Metric | Question answered | Watch out for |
| --- | --- | --- |
| `retry_attempts_total{dependency,reason}` | How heavily is each downstream system retried? | Sudden spikes can signal a retry storm |
| `retry_recovered_jobs_total` | How many jobs recovered via retries? | Measures actual retry value |
| `retry_exhausted_total{operation}` | How many jobs stopped after exhausting budget? | Evaluate config and dependency stability |
| `attempt_duration_seconds` | Does an attempt need a different timeout? | Compare p95/p99 to avoid premature cutoffs |
| `backoff_wait_seconds` | How long do users wait purely due to retry schedules? | Connects directly to time-to-first-deploy |
| `queue_wait_seconds` | Are workers scarce or is the scheduler bottlenecked? | Separate from execution duration |
| `deadline_exceeded_total{step}` | Which steps expire most often? | Inspect critical path and configured limits |
| `ambiguous_outcome_jobs` | How many jobs have uncertain side effects? | Assess idempotency safety |
| `dependency_rate_limited_total` | Which provider and tenant are hitting rate limits? | Need quotas/batching/backpressure |
| `time_to_ready_seconds` | How quickly do developers get a usable service? | Product metric, not just HTTP success |

Avoid putting `jobId`, user IDs, or high-cardinality values into metric labels. Keep those identifiers in access-controlled logs and traces. Traces should connect intake API, job, attempt, queue, provider calls, and reconciliation via `correlationId`—without recording tokens, kubeconfigs, or sensitive data.

### From data to timeout selection

If p99 for a read-only registry call is 3 seconds under normal load, setting a 500 ms timeout creates false timeouts and unnecessary retries. Conversely, a 5-minute timeout on a short call delays failure detection. Choose timeouts using **latency distributions, acceptable error rates, per-environment load, and outer deadlines**, and measure impact after rollout.

Evaluate at least three dimensions:

1. **Reliability:** how many jobs did retries save without causing secondary incidents?
2. **Latency:** how do backoff, queue wait, and timeouts affect developer wait time?
3. **Safety/cost:** did retries create duplicate resources, wasted API calls, or quota overruns?

An illustrative SLO might be: "95% of valid `dev` deploy requests reach `Ready` within 5 minutes when dependencies are healthy." This is not a universal default; set thresholds from user expectations and real measurements.

## 16. Scenarios to verify retry and timeout limits

Tests should inject dependency failures **right at timing boundaries** and verify durable state. Testing only "final retry succeeds" is insufficient.

| Scenario | Expected behavior |
| --- | --- |
| Registry returns `503` twice then succeeds | Worker retries with backoff, no new operation created, `SUCCEEDED` |
| 100 workers hit `429` simultaneously | Jitter and rate limits spread retries; no synchronized burst |
| Provider returns `Retry-After: 20` | No calls before minimum wait, unless deadline requires terminating |
| Malformed image input | Zero retries; highlights `image` field error |
| Production policy denied | Never retries to bypass permissions; shows valid approval path |
| DB creation API times out after creating DB | Reconciles before retrying; no second database created |
| Worker dies after saving `RETRY_WAIT` before ack | Redelivery does not trigger a new attempt before `nextRunAt` |
| Worker dies after side effect before saving `SUCCEEDED` | Next attempt detects valid side effect and records outcome |
| Worker loses lease; old worker reports late | Fence blocks stale state write; external side effect is guarded |
| Overall deadline has 2s left while attempt timeout is 30s | Does not start unsafe attempt or caps timeout to remaining budget |
| SDK auto-retries 3 times inside each worker attempt | Total calls measured/bounded; no accidental multiplication |
| Queue drops delayed message | Scheduler recovers from durable `nextRunAt` |
| `maxAttempts` exhausted while dependency still `503` | Stops, records `RETRY_EXHAUSTED`, routes to triage |
| Retry is due, but permissions were just revoked | Worker rechecks and denies without calling target system |
| Canceled while waiting in backoff | No new attempt enqueued; cancel state and existing resources reflected accurately |
| Provider persistently errors; circuit breaker opens | No retry storm; job moves to bounded wait/stop with alert |
| Replay/re-drive from dead-letter | Rechecks input, policy, idempotency, and fresh deadline before side effects |

### Calculation exercise

A step has this configuration:

~~~yaml
attemptTimeout: 8s
maxAttempts: 4
retry:
  baseDelay: 3s
  multiplier: 2
  maxDelay: 12s
  jitter: none
stepDeadline: 35s
~~~

Assume **every attempt consumes the full 8 seconds** with zero overhead. Without a deadline, the schedule would be: attempt 1 (8s) → wait 3s → attempt 2 (8s) → wait 6s → attempt 3 (8s) → wait 12s → attempt 4 (8s), totaling `8×4+3+6+12=53s`.

However, the **35-second deadline** forces the scheduler to stop early. After attempt 3, `8+3+8+6+8=33s` has elapsed; only 2 seconds remain, not enough to wait 12 seconds and run attempt 4. The right behavior is **not scheduling the third retry** (attempt 4) and transitioning to an expired/budget-exhausted state. With jitter, exact timestamps shift, yet no attempt may violate the deadline.

## 17. Pre-production IDP checklist

1. **Define attempts precisely:** does `maxAttempts` include the first try? Does the counter increment on claim or on completion?
2. **Layer timeouts hierarchically:** HTTP acceptance, queue wait, attempt, step, readiness, and operation; keep inner layers within outer bounds.
3. **Retry only eligible failures:** classify by dependency, operation, and authorization; never retry schema or fixed policy errors.
4. **Cap backoff with jitter:** honor `Retry-After`, rate limits, and deadlines before scheduling.
5. **Persist `nextRunAt` durably:** scheduler recovers after crashes; duplicate messages do not fire retries early.
6. **Prevent duplicate side effects:** stable operation keys, provider idempotency, lookup/reconciliation, leases, and fencing.
7. **Apply system-wide bounds:** retry budgets, per-tenant concurrency, provider rate limits, and circuit breakers.
8. **Recheck policies before attempts:** permissions or approvals may change during queue/backoff waits.
9. **Define states and UX:** distinguish `RETRY_WAIT`, `VERIFYING`, `ACTION_REQUIRED`, `BLOCKED_POLICY`, and `NEEDS_PLATFORM_ACTION`.
10. **Assign ownership for terminal failures:** DLQ/runbooks, meaningful alerts, re-drive rules that never bypass validation.
11. **Track metrics and traces:** wait times, retry recovery rate, deadline exceeded, unknown outcomes, and time-to-ready impact.
12. **Test real faults:** 429/503, network loss after side effects, lost acks, worker restarts, revoked policies, queue delays, and duplicate deliveries.

## Self-assessment

**Question 1.** With `maxAttempts=5` (including the first try), at most how many retries can the worker run after the initial attempt?  
**Answer:** Four retries. Whether all four actually run depends on deadlines, cancellation, permissions, and safety checks.

**Question 2.** Why is exponential backoff capped at `16s` still insufficient to protect the system?  
**Answer:** Without `maxAttempts` or a deadline, a job can keep retrying every 16 seconds indefinitely. You also need jitter, quotas, rate limits, and stopping on non-retryable errors.

**Question 3.** A worker calls `CreateDatabase` and times out after sending the request. Should it retry immediately because the HTTP call failed?  
**Answer:** No. The side effect may have occurred. Enter `VERIFYING`, look up by stable key/owner, and retry only with idempotency guarantees or proof of safety.

**Question 4.** A provider returns `Retry-After: 30`, but only 12 seconds remain on the step deadline. What should happen?  
**Answer:** Do not call earlier than the provider allows. Because that time exceeds the deadline, stop auto-retrying or transition per business contract, recording the reason and next action.

**Question 5.** A developer sees `RETRY_WAIT` and clicks `Deploy` again thinking the job failed. What should the IDP do?  
**Answer:** The portal should clearly display the retry schedule and operation ID; repeated requests should carry a caller/payload-scoped `Idempotency-Key` returning the existing operation rather than spawning unintended duplicate deployments.

**Question 6.** Why can enabling default retries in both the SDK and the worker be dangerous?  
**Answer:** Each layer can multiply call counts. Establish a single total retry budget and one business-retry owner, bounding SDK retries and ensuring operation idempotency.

## Key takeaways

A reliable golden path is not a path that **"retries until it works."** The right design is: **retry only recoverable and safe errors, space retries with capped backoff and jitter, respect target rate limits, count every attempt against a finite budget, and stop with an actionable state when limits run out**. For uncertain write outcomes, reconcile before repeating. For changing permissions or policies, recheck before executing. When these rules are persisted durably and surfaced clearly in the portal, the IDP protects infrastructure while giving developers a predictable self-service experience.
