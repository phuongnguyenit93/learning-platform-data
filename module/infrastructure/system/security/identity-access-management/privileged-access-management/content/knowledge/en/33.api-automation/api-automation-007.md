# Rate limit PAM API

## 1. Objectives and scope

In a Privileged Access Management (PAM) system, APIs typically serve high-impact operations: creating privilege elevation requests, approving access, retrieving credentials from a vault, opening administrative sessions, rotating passwords, and revoking privileges. Automation calling too rapidly can slow down the entire privileged control chain, even when every request carries a valid token.

**PAM API rate limiting** is restricting the rate or volume of requests admitted within a defined scope. The goals are keeping the system stable, fairly distributing capacity, reducing abuse potential, and protecting priority operations such as privilege revocation. This is a supplementary control alongside authentication, authorization, least privilege, and auditing; remaining rate budget does not mean the caller is authorized to execute the operation.

After this lesson, learners will be able to:

- Distinguish rate limit, quota, concurrency limit, and timeout.
- Identify callers, resources, and operation classes requiring limits.
- Choose limiting mechanisms suited for bursts and sustained load.
- Design automation that responds properly to HTTP 429 and wait signals.
- Avoid issuing privileges or rotating credentials twice due to uncontrolled retries.
- Establish observability, testing, and evidence-based limit tuning procedures.

Endpoints, custom header names, configurations, and figures in this lesson are illustrative examples, not the contract of a specific PAM product. When integrating a product, use that system's API contract and rate limit policy.

## 2. Why does PAM need dedicated rate limiting?

### 2.1. One request can trigger multiple systems

A command to create an administrative session is not just a database write. It may involve MFA checks, policy checks, approval evaluation, secret retrieval, proxy initialization, opening a connection to the target host, and starting session recording. A rotate command may need to update credentials on the target host, verify login, and save a new version in the vault.

Therefore, load measured in requests/second does not fully reflect cost. Ten metadata read requests can be lighter than one rotate request for an account used by many applications.

### 2.2. Legitimate automation can still cause incidents

Common scenarios:

- A looping pipeline continuously creating access requests for the same deployment.
- Multiple replicas calling the vault simultaneously upon restart.
- An inventory job polling status account-by-account instead of paginating or using events.
- After PAM recovers, thousands of clients retrying immediately in unison.
- Automation credentials compromised; an attacker uses a valid token to accelerate secret retrieval or session creation.

Rate limits reduce the speed and impact of these situations, but do not replace intrusion detection. A token abused slowly remains dangerous. Combine narrow permissions, appropriate credential lifetimes, behavioral monitoring, and revocation capability.

### 2.3. Protecting privilege-termination flows

If an inventory-reading job exhausts PAM capacity, operators may fail to revoke suspicious sessions in time. Good design separates or reserves capacity for flows such as:

- Revoking JIT privileges and cancelling pending requests.
- Terminating privileged sessions.
- Disabling credentials or tokens suspected of exposure.
- Recording audit events and shipping evidence to storage.

These flows must still be authenticated and authorized. Processing priority does not mean unlimited public endpoints.

## 3. Distinguishing load control mechanisms

| Mechanism | Question addressed | Example in PAM |
|---|---|---|
| Rate limit | Within a time interval, how fast are requests admitted? | Automation may create at most a set number of access requests per second. |
| Quota | What is the total usage budget over a period? | Limit total daily inventory tasks for a tenant. |
| Concurrency limit | How many operations may run simultaneously? | Allow only a set number of rotate tasks active at once on a connector. |
| Timeout | How long may one call or task wait? | Stop waiting for a response after a set deadline. |
| Queue limit | How many jobs may be queued? | Reject enqueuing when the rotation queue is full. |

These mechanisms complement one another. If PAM admits two rotate tasks per second and each task takes 30 seconds, concurrent tasks can approach 60 in steady state. A two requests/second limit does not guarantee a connector can handle 60 running tasks.

A helpful estimation relationship in steady state is:

```text
average concurrent tasks ≈ task arrival rate × average processing time
```

This relationship is for initial capacity planning, not a guarantee during traffic spikes or abnormal processing times. For asynchronous tasks, account for tasks still running after the HTTP request creating the job has finished.

A client timeout also does not prove the server cancelled the operation. A client timeout can occur after the server already created a session or started rotation.

## 4. Identifying the right limit scope

### 4.1. Do not limit solely by IP address

IP addresses are useful at the system edge to shed unauthenticated traffic, but insufficient as a business identity:

- Multiple automations may share one NAT.
- One caller may egress through multiple IPs.
- IPs do not reveal tenant, service principal, or granted privilege type.
- IP-only limits can let one team's workload impact unrelated teams.

After authentication, limit keys should derive from server-verified context, such as tenant ID, service principal ID, and operation group. Never directly trust external self-asserted `X-Tenant` or `X-User` headers. If a gateway forwards identity downstream, that channel and header must be protected against spoofing.

### 4.2. Applying multi-layered limits

A request may traverse the following layers:

```text
edge traffic rate limiting
    → authentication and tenant/caller identification
    → authorization check
    → tenant and service principal limits
    → operation group or resource limits
    → concurrency limits and dependency health checks
    → execute operation, store outcome and evidence
```

This is an illustrative logical order. Real systems may add limits before authorization to protect the policy service, or merge some steps. Unauthorized requests must never bypass authorization merely because they passed a limiter.

Useful layers in PAM include:

- **System-wide or cluster:** protects overall capacity.
- **Tenant:** prevents one tenant from starving others.
- **Service principal:** distributes budget across automations within a tenant.
- **Operation group:** separates inventory reads, secret retrieval, session creation, and rotation.
- **Target resource:** avoids conflicting rotations or operations on the same account.
- **Connector or zone:** protects components with lower capacity than the API frontend.

A request can be denied when any layer runs out of budget. Response policies should help callers know how to wait without leaking sensitive details about other tenants.

### 4.3. Do not use tokens as the sole key

If each new access token receives a fresh budget, callers can increase throughput simply by repeatedly refreshing tokens. Primary keys should typically bind to stable workload identity and tenant. Token ID can be a secondary dimension to detect or isolate abuse.

Similarly, applying limits only per client ID while letting a team spawn unlimited client IDs lets the team's aggregate budget multiply unchecked. Enforce parent-level limits and govern automation identity lifecycles.

## 5. Common algorithms

### 5.1. Fixed window

Fixed window counts requests within a fixed interval, such as a calendar minute. It is easy to understand and stores little state.

Its drawback is the boundary effect: a caller can send nearly an entire budget at the end of one window and immediately send another full budget at the start of the next window. The system receives a large burst even though each window individually stayed within limits.

Fixed windows suit coarse budgets, but should not be assumed to smooth instantaneous load.

### 5.2. Sliding window

Sliding window evaluates traffic over a rolling interval relative to the present. It can store individual timestamps for exact counts or use sub-counters for approximation.

In exchange for reducing boundary effects come storage, compute, and synchronization costs. When using approximations, publish acceptable error margins or overage tolerance, especially for sensitive operations.

### 5.3. Token bucket

A token bucket has maximum capacity `B`, refill rate `r`, and current tokens `T`. Each request consumes a policy-defined number of tokens. When the bucket is full, idle time does not push tokens past `B`.

```text
T_new = min(B, T_old + r × elapsed_time)

if T_new >= request_cost:
    deduct tokens and admit
else:
    reject or require wait
```

For example, `B = 20`, `r = 5 tokens/second`, each request costs one token. A caller can send a burst of up to 20 requests when full, then sustain roughly 5 requests/second absent other limits. This is not a promise that every one-second window sees at most five requests.

If two tokens remain, a request needs five tokens, and the refill rate is five tokens/second, the minimum theoretical wait time is:

```text
(5 − 2) / 5 = 0.6 seconds
```

In practice, other requests may consume tokens while the caller waits. Thus a calculated wait time does not guarantee the next attempt will succeed.

### 5.4. Leaky bucket and queues

Leaky bucket is often used to smooth output at a relatively steady pace. When implemented with a queue, bound both queue length and wait time.

In PAM, an access request sitting in a queue too long may become invalid: ticket closed, approval expired, shift ended, or JIT deadline passed. Before executing, the server must re-check changeable conditions. Never treat enqueuing as permanent approval.

Algorithm names alone do not specify behavior. Confirm explicitly whether the system rejects immediately, delays, queues, or dispatches by priority.

## 6. Designing budgets by impact level

### 6.1. Separating operation groups

The table below shows hypothetical configurations for design discussion, not recommended direct settings:

| Operation group | Illustrative rate limit | Supplementary controls |
|---|---|---|
| Read inventory metadata | 5 req/sec/caller, burst 20 | Bounded pagination, expensive query controls. |
| Create access request | 1 req/sec/caller, burst 3 | Idempotency, pending request cap. |
| Retrieve secret | Dedicated budget per workload and policy | Per-secret permissions, audit, anomaly detection. |
| Create admin session | Dedicated budget per tenant | Concurrent session limits and proxy capacity. |
| Rotate credential | Enqueue limit and running job cap | Locking or serialization per target account. |
| Revoke privilege, terminate session | Controlled reserved capacity | Strict authorization, anti-duplication, audit, and alerting. |

Do not lump secret retrieval with metadata reads merely because both use `GET`. `GET` can still return highly sensitive data and carry heavy backend cost.

### 6.2. Weighted cost calculation

In some designs, each request consumes different numbers of tokens:

```text
read one small inventory page:  1 unit
create access request:          3 units
initialize privileged session:  5 units
enqueue a rotation:             8 units
```

Weights must be calibrated from operational data with clear rationale. A weighted bucket does not replace independent limits for critical groups. If inventory and revoke share one bucket, inventory can still starve revoke.

If a request's cost exceeds bucket capacity, the request can never be admitted. Catch such configuration errors before deployment.

### 6.3. Balancing fairness and utilization

Tenant budgets stop one tenant from exhausting the cluster, but do not ensure fair service across applications within a tenant. Consider adding per-caller budgets, task-type priorities, and queue limits.

Some environments permit borrowing idle capacity; others require hard isolation. Choices depend on load tolerance, SLAs, and risk per operation group. Any capacity borrowing must preserve global limits, remain observable, and be revocable.

## 7. Enforcing limits in distributed systems

### 7.1. Local counters can multiply limits

Suppose each API instance gives a caller 100 requests/minute. With four instances sharing no state, a caller spreading traffic can get nearly 400 requests/minute admitted. Configuring the same number on every instance does not create a cluster-wide limit.

Common options:

- Shared state store with atomic check-and-deduct operations.
- Pre-allocating portions of a global budget to each instance.
- Local limiters for fast protection combined with higher-level aggregate limiters.
- Key-based partitioning so each key has a consistent managing node.

Each option trades off latency, availability, synchronization cost, and potential overshoot.

### 7.2. Check and deduct must be consistent

The following pattern is unsafe under concurrent requests:

```text
read counter
if counter has remaining budget:
    admit request
    write new counter
```

Two requests can both observe remaining budget and both be admitted. Use atomic operations, transactions, or equivalents suited to the state store.

With multiple buckets, define consumption order clearly: deduct all on admission or let certain counters also count rejected requests. Counting rejected requests can deter abuse, but must not arise accidentally from partial multi-key updates.

### 7.3. Clocks, TTLs, and multi-region

For local limiters, monotonic clocks measure intervals without disruption from wall-clock adjustments. For shared state, use consistent time sources and calculation at enforcement points.

TTLs clean up inactive keys, but must not be set so short that buckets reset prematurely. Also bound total keys so callers cannot create unbounded state via arbitrary identity or resource inputs.

In multi-region deployments, replication lag can push admitted traffic past intended limits. Specify clearly whether limits are regional or global, allowed overshoot, and network-partition behavior. Never advertise a hard global limit if the implementation guarantees only an approximate bound.

### 7.4. When the limiter service fails

Decide behavior per operation group:

- New privilege issuance or secret retrieval may need controlled denial when budgets cannot be verified, depending on risk model.
- Less sensitive reads might use bounded local fallback budgets.
- Privilege revocation needs pre-designed paths with reserved capacity and matching authorization controls.

Never let limiter failures bypass authentication, approvals, or auditing. When rate-limit infrastructure is down, responses should reflect an appropriate service error; 429 is not necessarily right since the caller may not have exceeded any limit.

## 8. Response contract when limited

### 8.1. What does HTTP 429 say?

HTTP 429 typically indicates the server rejected the request because the caller or scope exceeded rate policies. It differs from:

- `401`: caller did not supply valid authentication per API contract.
- `403`: caller is not authorized to perform the operation.
- `503`: service temporarily unable to serve, such as general overload or dependency failure.

Do not turn every error into 429. Clients must distinguish waiting for budget from fixing credentials, requesting permissions, or handling service outages.

### 8.2. Returning actionable wait signals

Illustrative response:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3
X-Request-ID: req-example-714

{
  "code": "PAM_RATE_LIMITED",
  "requestId": "req-example-714",
  "retryable": true,
  "message": "Request not admitted; retry after the indicated delay."
}
```

In this example contract, the server confirms the request was not admitted for execution. Real systems must specify this explicitly; status code alone does not reveal all internal processing details.

`Retry-After` may express delay seconds or an HTTP-date timestamp. Clients should support formats documented by the API. When a valid value is present, never retry before the indicated wait; add jitter so multiple callers do not wake simultaneously. With absolute timestamps, clock skew can affect calculation.

Headers reporting remaining budget or reset time, if present, are observability hints per specific contract. Never treat a recently read remaining budget as reserved for your next call, since other callers can consume it immediately.

If budgets only replenish next period or usage contracts must change, clients should not keep retrying continuously. APIs should distinguish such cases via documentation and clear error codes.

### 8.3. Do not disclose sensitive data in errors

Responses should carry stable error codes and correlation IDs, avoiding tokens, secrets, unnecessary privileged account names, or other tenants' usage details. For secret-returning APIs, both errors and successes need caching policies suitable for sensitive data.

## 9. Building self-throttling automation clients

### 9.1. Limit before sending

A well-behaved client should have:

1. Local rate budgets to throttle requests at the source.
2. Limits on concurrent in-flight requests or jobs.
3. Bounded queues with explicit deadlines.
4. Backoff and jitter on transient rejections.
5. Maximum retry attempts and total wait budget.
6. Error reporting or escalation paths once retry budgets expire.

Server limits are the last line of defense, not the sole mechanism for clients to discover capacity by blasting requests until receiving 429.

If an automation scales to multiple replicas, giving every replica the same local budget multiplies aggregate rate by replica count. Use shared coordinators, budget splitting, or well-defined work partitioning.

### 9.2. Exponential backoff and jitter

A simple backoff formula for wait attempt `k`, starting at `k = 0`, is:

```text
backoff_cap(k) = min(max_cap, base_delay × 2^k)
random_jitter = random(0, backoff_cap(k))
```

When a valid `Retry-After` is present, one option is:

```text
wait_time = Retry-After + random_jitter
```

This is an illustrative policy: the caller waits at least as long as the server asked, plus jitter to avoid synchronization. Without a wait signal, use configured backoff. Never treat missing or malformed headers as permission to retry immediately.

Bound both attempt counts and overall deadline. If the server asks to wait longer than remaining time, stop or hand the task back to a scheduler; never shorten wait times below server guidance just to keep calling.

### 9.3. Pseudocode for one logical operation

The snippet below is flow-control pseudocode, not a vendor SDK. It assumes an API with a proper idempotency contract and that 429 confirms the operation was not admitted:

```text
execute_operation(operation, deadline):
    key = operation.persisted_idempotency_key
    payload = operation.fixed_payload

    for attempt from 1 to MAX_ATTEMPTS:
        if current_time >= deadline:
            return DEADLINE_EXCEEDED

        wait_for_local_limiter(until = deadline)
        acquire_concurrency_slot(until = deadline)

        try:
            response = send_request(
                payload = payload,
                idempotency_key = key,
                timeout = min(PER_ATTEMPT_TIMEOUT, remaining_deadline)
            )
        finally:
            release_concurrency_slot()

        if response is success:
            save_operation_id_or_result(response)
            return SUCCESS

        if timeout or connection_lost or uncertain_outcome_error:
            save_status(UNKNOWN)
            reconcile_by_key_or_operation_id()
            return reconciliation_result_or(NEEDS_RECONCILIATION)

        if response is not 429:
            return handle_non_rate_limit_error(response)

        if attempt == MAX_ATTEMPTS:
            return RETRY_BUDGET_EXHAUSTED

        delay = parse_retry_after(response)
        if delay is missing or invalid:
            delay = backoff_with_jitter(attempt)
        else:
            delay = delay + extra_jitter(attempt)

        if delay >= remaining_deadline:
            return DEFER_UNTIL_LATER

        sleep_without_holding_concurrency_slot(delay)

    return RETRY_BUDGET_EXHAUSTED
```

Key points to preserve in implementation:

- The idempotency key belongs to one logical operation; never generate a new key per retry.
- Payload stays constant per idempotency contract; changing requirements needs a new operation.
- Do not hold concurrency slots during backoff sleep if slots measure in-flight requests.
- Re-check deadlines after every wait and before sending.
- Do not infinitely retry 401 or 403. Token refresh, if supported, must also be bounded.
- 5xx or timeouts on state-changing operations require a reconciliation branch; the example above does not assume they are safe to blindly resend.
- Reconciliation polling tasks also need their own rate limits and backoff.

In real implementations, properly release response bodies and connections per HTTP library, handle job cancellation, validate TLS, and avoid forwarding credentials across untrusted redirects. Never log access tokens, secrets, or sensitive payloads while debugging retries.

## 10. Rate limits do not replace idempotency

### 10.1. Double privilege issuance on timeout

Consider this sequence:

```text
client sends privilege request
    → server creates access request successfully
    → response lost on network
    → client times out
    → client retries with a new key
    → server may create an additional access request
```

Rate limiting only lowers occurrence frequency; it does not make operations idempotent. Designs require a persistently stored logical operation ID on the client and server-side deduplication per API contract.

Servers must specify key scope, result retention duration, handling of same key with altered payload, and responses while an operation is still running. Keys must bind to tenant and caller properly to prevent cross-caller result access.

Do not label anything "exactly once" solely because an idempotency header exists. Verify behavior when processes crash between applying target effects and persisting outcomes.

### 10.2. Rotations with side effects outside PAM

If a password changed on the target host but the response back to PAM was lost, resending a new rotate command can desynchronize state or disrupt applications. When outcomes are unknown:

1. Use the saved operation ID or key to query status per supported API.
2. If still undetermined, route to an approved reconciliation flow.
3. Preserve evidence regarding account, connector, and attempt.
4. Create a new operation only once prior state handling is resolved.

Per-account locking avoids concurrent rotations, but does not automatically recover partially applied target states. Dedicated recovery procedures are needed.

## 11. Structuring automation to reduce PAM calls

### 11.1. Inventory and polling

- Use reasonable pagination sizes instead of requesting the entire inventory at once.
- Use delta/watermark endpoints, webhooks, or event feeds when supported by the API.
- Increase polling intervals when state is unchanged and enforce overall deadlines.
- Avoid multiple workers polling the same operation; use one tracker and distribute results internally.
- Stagger periodic jobs so they do not all fire simultaneously at the top of the hour.

Batch endpoints must also cap item counts and per-batch cost. Never let one request bundling tens of thousands of operations bypass request limits.

### 11.2. Secret retrieval and caching

Never add secret caching solely to avoid 429s while ignoring policy. Caches extend how long credentials exist outside vaults and delay revocation enforcement.

If leases, TTLs, or caches are permitted, explicitly define lifetimes, protected storage, invalidation capability, and lease-expiration handling. Never extend local TTLs beyond policy when PAM is rate-limited or unreachable.

Prefer short-lived credentials or workload identity federation when architecture supports it and requirements allow. Whichever mechanism is used, renewal and revocation traffic must still be factored into capacity plans.

### 11.3. Revocation and break-glass

Never create a limiter bypass via an arbitrary client header like `X-Emergency: true`. Emergency flows require pre-designed identity, permissions, trigger conditions, and dedicated evidence.

Reserved budgets for revoke or break-glass must remain bounded and observable. If any caller can claim high priority, prioritization loses meaning. After an emergency event, review access, close sessions, and rotate credentials when policy requires.

## 12. Observability and audit evidence

### 12.1. Metrics to collect

| Metric | Question to answer |
|---|---|
| Admitted vs. rate-limited requests by operation group | Which flows are limits affecting? |
| 429 rate and duration | Short burst or client continuously exceeding budget? |
| Client wait time and server queue wait | Is latency from processing or waiting for budget? |
| Active tasks per connector | Do request limits actually protect downstream systems? |
| Limiter errors, latency, and fallback activations | Are limit decisions still reliable? |
| Retry amplification | How many HTTP calls does one logical operation generate? |
| Privilege revocation latency and success rate | Do protective flows meet targets under load? |

Do not attach tokens, secrets, or arbitrary resource IDs as metric labels. That both leaks data and explodes time-series cardinality. Use controlled label sets; investigative details belong in properly protected logs.

### 12.2. Distinguishing request logs from operation audits

A request blocked before admission may never create a PAM operation. Technical logs should capture limiter decisions and correlation IDs; business audits capture grant creation, session opening, rotation, or revocation that actually occurred.

Useful fields can include:

- Timestamp, request ID, operation ID if applicable.
- Verified tenant and caller per data-protection rules.
- Operation group, limiter policy, and configuration version.
- Allow or deny decision; which budget scope triggered the limit.
- Retry count and terminal status of the logical operation.

Idempotency keys may require masking or hashing per policy; never dump raw keys into every log by default. Under heavy abusive traffic, protect log ingestion capacity with appropriate counters and alerts. Never silently drop mandatory business evidence just to shed load.

## 13. Selecting and tuning limits

No single requests/second figure fits every PAM system. Build policies through the following process:

1. **List business flows:** inventory, request creation, approval, credential retrieval, session creation, rotation, and revocation.
2. **Measure real costs:** latency, CPU, queries, connector load, session count, and audit volume.
3. **Identify legitimate peaks:** concurrent deployments, shift changes, scheduled rotations, post-outage recovery.
4. **Reserve headroom:** keep capacity for variance and defined protective flows.
5. **Layer multiple limits:** rate, burst, concurrency, queue depth, and deadlines.
6. **Test with realistic distributions:** multi-tenant, multi-replica, varying processing durations.
7. **Roll out gradually:** observe impact, adjust with records, and keep rollback plans.

Observe-only mode helps estimate denials, but provides no protection itself. Retain existing load controls during evaluation.

If a group repeatedly hits limits, first separate legitimate demand from retry loops, excessive polling, or credential abuse. Raising limits is justified only when downstream capacity and permission models remain sound.

## 14. Practical scenario in a test environment

### 14.1. Context

An internal platform runs three automations:

- `inventory-bot`: reads privileged account lists.
- `deployment-bot`: creates JIT access requests for pipelines.
- `incident-bot`: terminates sessions and revokes privileges during incidents.

All three bots have separate identities, separate permissions, and share the same egress infrastructure. The goal is verifying inventory does not starve grant issuance or revocation, and deployment retries do not create duplicate requests.

Practice only in authorized environments with test data and accounts. Never load-test using production admin accounts or secrets.

### 14.2. Preparation

- Set illustrative inventory config: token bucket `B = 20`, `r = 5/sec` per caller and tenant.
- Set small limits for pending access requests and concurrent requests.
- Provision a revocation path with reserved capacity, still checking `incident-bot` authorization.
- Enable metrics, request IDs, and audits as needed.
- Prepare operation IDs, mock tickets, and idempotency keys per logical operation.

### 14.3. Tests and observations required

| Test | Results to verify |
|---|---|
| Send a burst exceeding bucket capacity | Excess requests limited per policy; queue does not overflow. |
| Sustain high load after burst | Admission rate converges toward refill budget; client slows down. |
| Two callers behind same NAT | Caller budgets distinguished; edge layer works per design. |
| One caller swaps access token | Stable identity budget is not unintentionally reset. |
| Scale from one to multiple API instances | Aggregate limit holds within commitment or published error margin. |
| Multiple replicas retry after 429 | No synchronized retry wave forms; all replicas honor deadlines. |
| Timeout after server creates access request | Reconciles prior request; does not create another request with a new key. |
| Inventory continuously hits limits | Revocations still served within defined target. |
| Limiter or connector fails | Fallback behavior matches policy; authorization checks never skipped. |
| One massive batch | Blocked by size or cost limits, cannot bypass via single request. |

For timing tests, accept measurement tolerances of the chosen mechanism. Do not declare failure merely because one one-second window admitted more than five requests when using a burst-capable token bucket.

### 14.4. Evidence to retain

Save limiter configuration and version, test load description, start/end times, logical operation count, HTTP attempt count, 429 ratio, latency, concurrent task count, and revocation results. Link attempts of the same operation with appropriate IDs without putting tokens or secrets into reports.

Conclude testing by revoking test privileges, closing open sessions, and cleaning up credentials per environment policy.

## 15. Common design mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Limiting only by IP | Callers behind NAT affect each other; distributed identities bypass limits. | Combine edge limits with verified tenant/caller. |
| Same per-instance limit called global | Scale-out multiplies allowed request volume. | Use shared budgets or allocation with aggregate caps. |
| Retrying immediately on 429 | Amplifies load, prolongs throttling. | Respect wait signals, add jitter, and cap total retries. |
| Holding slots during backoff | Client queues fill with sleeping work. | Release request slots after each call, re-acquire on next try. |
| Generating new idempotency key per attempt | One logical operation causes multiple effects. | Persist and reuse keys per API contract. |
| Limiting only job-creation HTTP requests | Long tasks overload connectors. | Limit both running jobs and queue depth. |
| Sharing budget between inventory and revoke | Read load slows incident response. | Separate groups and reserve tested protective capacity. |
| Extending secret cache TTL when limited | Credentials persist beyond policy and delay revocation. | Obey leases/TTLs and handle expiration explicitly. |
| Trusting client tenant or emergency headers | Callers swap limit keys or priority. | Derive identity and permissions from verified context. |
| Letting limiter errors allow everything | Lose control exactly when system degrades. | Define failure modes per operation group. |

## 16. Knowledge self-check

**Q1. Why doesn't a 10 requests/second limit protect a rotation system?**

Because one request can spawn a long-running job. Running jobs, queues, target resources, and connector capacity must also be controlled alongside admission rate.

**Q2. Can a token bucket with refill rate 5 tokens/sec and capacity 20 admit 20 requests nearly simultaneously?**

Yes, when the bucket is full and each request costs one token, absent other limits. Refill rate describes sustained capacity; bucket capacity describes accumulated burst.

**Q3. A client has two seconds left before its deadline, but the server asks to wait five seconds. Should it wait two seconds and retry?**

No. The client should terminate the attempt or return work to a scheduler per policy. A short deadline does not justify retrying earlier than valid server wait guidance.

**Q4. Why does a timeout on a session-creating POST require reconciliation?**

Because the session may have been created even though the client missed the response. Use operation IDs, idempotency keys, or API-supported lookup mechanisms to verify outcomes and avoid duplicate sessions.

**Q5. Why test revoke while inventory is being rate-limited?**

To verify incident response flows have the capacity and execution path to meet targets under heavy load, rather than working only when the system is idle.

**Q6. Is a request admitted by the limiter qualified to retrieve secrets?**

No. The request must still pass authentication, authorization, policy conditions, and corresponding audit requirements.

## 17. Key takeaways

PAM API rate limiting must bind to verified identities, operation types, and capacity across the entire processing chain. Combining rate, burst, concurrency, queues, and deadlines controls real load better than a single requests/second figure.

Automation must self-throttle, understand 429, wait per API contract, and maintain finite retry budgets. For privilege issuance, session creation, or rotation, idempotency and outcome reconciliation are essential so retries do not create additional risk.

Policy quality is proven under load: tenants are served per commitment, connectors are not overloaded, privileges can be revoked on time, and audit evidence remains protected.
