# Load Throttling, Timeouts, and Preventing Cascading Failures

An identity system can degrade very rapidly when incoming requests exceed processing capacity or when a dependency turns slow. Waiting requests hold resources; clients and proxies retry; multiple nodes open extra connections to the same database, LDAP, or IdP. Eventually, one localized fault can take down every flow together.

Load throttling controls how much work is admitted and how much runs concurrently. Timeouts bound how long resources are held. Retry policies decide when trying again makes sense and when repetition only adds load or breaks protocol semantics.

This lesson is part of the **HA and Performance** chapter, focusing on Keycloak, proxy layers, and OIDC/SAML integrated clients. The content applies across applications and infrastructure, independent of language or framework.

## 1. How a Cascading Failure Forms

Suppose LDAP starts responding slowly. Each LDAP login holds resources longer. Queues grow, proxies time out, applications retry. Meanwhile, original requests may still be waiting on LDAP.

```mermaid
flowchart LR
    SLOW[Slow dependency] --> HOLD[Requests hold resources longer]
    HOLD --> QUEUE[Queues grow]
    QUEUE --> TIMEOUT[Client or proxy times out]
    TIMEOUT --> RETRY[Retries generate extra requests]
    RETRY --> LOAD[Load on same dependency climbs]
    LOAD --> SLOW
    QUEUE --> OTHER[Other flows starved of resources]
```

Adding replicas at this moment can open even more connections and requests to LDAP, strengthening the feedback loop. Identify and cap the true bottleneck before treating scale-out as the fix.

The goal is not accepting every request at any cost. The goal is maintaining controlled behavior, protecting resources, and recovering once the root cause clears.

## 2. Distinguish Rate, Concurrency, and Queue Depth

| Limit | Controls | Illustrative Meaning |
|---|---|---|
| Request rate | Requests within a time interval | Restricts bursts or usage per client/source |
| Concurrent requests | Work executing simultaneously | Prevents too many tasks waiting on one dependency |
| Queue length | Admitted work not yet processed | Caps memory and potential wait time |
| Timeout | Wait/execution duration for a task or phase | Prevents holding resources too long |
| Connection pool | Connections to another tier | Bounds concurrency at database/LDAP/HTTP per supported mechanism |

A reasonable rate limit does not guarantee low concurrency if each request suddenly takes much longer. Conversely, a concurrency limit does not automatically guarantee fair treatment over time across callers.

Coordinate layers based on measured capacity rather than picking one global number for all request types.

## 3. Large Queues Can Hide Problems

A bounded queue can absorb short bursts, yet a huge queue merely delays rejection and inflates latency.

If a processing group finishes around 200 requests/second and 400 requests are waiting, that backlog alone represents roughly 2 seconds of work under a simple steady-state estimate—excluding processing time and tail variations.

If clients only wait shorter than total required time, many requests time out before processing. Work may still proceed and create side effects even after the caller gave up.

### Set Limits by Time Budget

Determine:

- Which bursts are meaningful to absorb.
- Maximum wait time still useful to clients.
- Memory/resources consumed by queued requests.
- How rejections occur when full and how clients respond.
- Whether the system can cancel work no longer needed.

Do not assume closing an external HTTP connection instantly cancels every downstream task or transaction. That depends on the execution layer and request stage.

## 4. Throttling at the Edge and Inside the Server

The edge layer can reject traffic before it consumes heavy Keycloak resources. The server can cap internal work using mechanisms provided by the version. Both layers must complement each other.

| Layer | Appropriate Controls to Evaluate |
|---|---|
| Public edge | Rate, request size, connections, permitted routes |
| Admin edge | Access sources, identities, separate limits suited to privileged ops |
| Keycloak HTTP/runtime | Processing/queue limits per version-supported options |
| Database/LDAP/HTTP pools | Total connections and dependency wait times |
| Client/application | Proper token reuse by design, bounded retries, staggered job schedules |

In versions offering corresponding options, Keycloak can provide settings like `http-max-queued-requests` to cap the HTTP queue. Verify scope, rejection behavior, and interaction with other limits in the exact version.

Do not treat an option name as a capacity formula. Values must come from load profiles, resources, and the system's latency budget.

### Do Not Accidentally Bypass the Edge

If workloads can call backends directly via another path, they can bypass external rate/concurrency limits. Protect backends and inventory internal, backup, and automation paths.

Likewise, never trust client IPs supplied in arbitrary headers. Proxies must determine/overwrite source data along a designed trust chain.

## 5. Choose Throttling Keys Without Side Effects

You may need to combine criteria such as source, realm, client, or flow group. Each criterion has limitations:

- Many users may share one IP due to NAT.
- A public client's Client ID is not a secret and does not prove sender identity.
- Attackers can vary usernames or parameters to generate huge key counts.
- A per-username limit can be abused to cause denial of service against victim accounts.
- Legitimate clients with bursts need separate evaluation.

Do not use metrics/rate-limit labels containing full tokens, passwords, or sensitive URLs. Also cap cardinality so arbitrary inputs cannot exhaust the limiter's memory.

Keycloak brute-force protection and rate limiting have related yet distinct goals. Credential-guessing controls do not replace resource protection for slow requests or machine-to-machine traffic.

## 6. Timeout Budgets Apply to a Request or Phase

An interactive login can span multiple requests and user MFA entry time. Do not use a single HTTP timeout to represent total user flow completion time.

For a specific server-to-server request, inspect the chain:

```text
Client -> Edge -> Keycloak -> Database / LDAP / IdP
```

If outer layers time out too soon while inner layers wait very long, users get errors while resources stay held. If every layer uses long timeouts, the system can pile up masses of slow requests.

An illustrative budget for one request type could be:

| Layer/Phase | Design Intent |
|---|---|
| Client | Wait long enough to receive outcome or controlled error |
| Edge | Lower than outer budget, yet sufficient for server response |
| Server processing | Leave time to return error/release resources |
| Dependency connect/read | Individually bounded, sum of steps fits within request budget |

This is a planning approach, not a claim that Keycloak has one global deadline option for every flow. Connect/read/pool-wait options and cancellation behavior must be verified per provider/version.

### Distinct Durations to Separate

- DNS lookup and connection establishment.
- TLS handshake.
- Waiting for a connection from a pool.
- Waiting for a response from a dependency.
- Processing/transaction execution time.
- Idle connection timeout and connection max lifetime.

Changing one timeout value does not necessarily affect every stage.

## 7. Retries Can Amplify Load Across Layers

Suppose the client, proxy, and a dependency-calling tier each allow up to three attempts per call from the tier above. When all trigger retries together, one initial request can generate up to:

```text
3 × 3 × 3 = 27 attempts at the bottom tier
```

This is the theoretical ceiling of the example, yet it shows why retries need coordination. Each layer thinks it only retries a little, while the dependency gets hammered.

### Design Principles

- Explicitly designate which layer owns retries for each error/operation type.
- Cap attempt counts, total duration, and aggregate retry load.
- Use backoff and random jitter so many clients do not retry simultaneously.
- Honor throttling signals like Retry-After when meaningful, within budget.
- Never retry authentication/authorization/configuration errors as if transient.
- Stop when remaining time is insufficient for a useful attempt.

Never log credentials or tokens on each retry. A high-load incident must not simultaneously create a secret leak.

## 8. OIDC Semantics Constrain Retries

Not every token request can be safely replayed.

| Scenario | How to Evaluate |
|---|---|
| Connection definitely failed before sending request | Can evaluate retry if budget remains and protocol permits |
| Response lost after request may have been processed | Outcome indeterminate; do not assume zero side effect |
| Authorization code exchange | Codes are usually single-use; repeating may be rejected |
| Refresh token with rotation | Prior attempt may have issued new token/consumed state; replay must follow policy |
| `invalid_client` | Inspect credentials/method/client; do not retry infinitely |
| `invalid_grant` | Investigate grant state, expiration, or prior use; do not blindly resend same data |
| `429` or `503` | Retry only when operation type and signals permit; apply backoff/budget |
| Proxy `502/504` errors | Does not prove the backend failed to process the request |

A proxy lacks full visibility into code/refresh token state. Therefore, never enable automatic retries on all POSTs to the token endpoint based solely on HTTP status codes.

For flows no longer safe to continue, applications may need to restart a login transaction in a supported way instead of repeatedly resending old tokens/codes.

## 9. Pseudocode for Retry Decisions

The pseudocode below illustrates intent on a caller controlling policy; it is not an internal Keycloak configuration:

```text
remaining_budget = request_deadline - now()

if operation_is_single_use_or_outcome_is_unknown:
    use_protocol_specific_recovery()
    stop

for each allowed_attempt:
    if remaining_budget_is_not_enough:
        stop_with_controlled_error()

    result = call_with_bounded_timeouts()

    if result.is_success:
        return result

    if not result.is_retryable_for_this_operation:
        stop_with_controlled_error()

    if shared_retry_budget_is_exhausted:
        stop_with_controlled_error()

    delay = bounded_backoff_with_jitter(result.retry_after)
    if delay_does_not_fit_deadline:
        stop_with_controlled_error()

    schedule_next_attempt(delay)
```

Deciding "retryable" must weigh both the error and the operation, not just a status-code list. Aggregate retries across multiple instances must also fit dependency capacity.

## 10. Prevent a Slow Dependency From Consuming All Resources

LDAP, IdP, database, and key stores can have differing capacities and reliability. Avoid letting one flow group hold all connections or worker capacity in the system.

Approaches to evaluate within supported capabilities:

- Cap concurrency/pools and wait times per connection group.
- Separate sync, import, and large admin schedules from peak hours.
- Limit load from specific clients or job groups at the right tier.
- Isolate workloads/deployments where requirements and data models permit.
- Temporarily reject new work when a dependency clearly cannot respond, per designed mechanisms and semantics.

Do not assume a separate admin route automatically creates dedicated CPU or pools inside Keycloak. If independent operability under overload is required, verify actual resources and dependency paths.

Also do not assume the server has a built-in universal "per-IdP circuit breaker." Implement only via product/platform-supported mechanisms and test protocol impacts.

## 11. Token Reuse and Schedule Staggering Reduce Legitimate Load

A service requesting a new access token for every API call creates unnecessary load. Where architecture permits, callers should reuse tokens within their valid lifetime and permissions, renewing/re-issuing on time.

Maintain:

- Never use tokens past acceptance conditions.
- Never share tokens across inappropriate permission boundaries.
- Never inflate lifespans arbitrarily just to cut requests.
- Never log tokens when cache/refresh fails.
- Coordinate so multiple workers do not refresh the same credential simultaneously if the mechanism requires.

Periodic jobs should use staggered schedules and jitter, avoiding all requesting tokens or syncing at the top of the minute/hour. When scaling out, account for cold-cache bursts and fresh pools.

## 12. Load Shedding Must Return Controlled Errors

When capacity to admit work runs out, rejecting early can protect in-flight requests and help recovery. Yet callers must understand the request was rejected rather than receiving a fake login success.

Define:

- Which layer rejects and which codes/errors are returned per protocol.
- Whether appropriate Retry-After headers are supplied.
- Whether clients retry, restart flows, or show messages.
- Whether logs/metrics distinguish overload from wrong credentials.
- Whether a request was partially processed.

Do not replace every JSON response from the token endpoint with a generic HTML error page if that causes clients to misparse errors. Proxies must preserve protocol contracts without leaking internal info.

### Degraded Functionality Must Preserve Authentication Correctness

When an IdP or introspection is unreachable, never treat tokens as valid automatically or bypass MFA. If a policy allows continued operation within a scope, it must rest on already-trusted state and an explicit security design.

APIs verifying JWTs locally can keep serving tokens still valid under current policy. That differs from extending `exp`, skipping issuer checks, or accepting unverified signatures.

## 13. Health Checks and Autoscaling Must Not Form Bad Feedback Loops

Liveness overly sensitive to database errors can restart all nodes together. Upon restart, they reopen pools, reload caches, and hit the failing dependency with extra load.

Readiness must reflect appropriate serving conditions, while liveness reflects designed restart conditions. Never treat both goals as identical checks just for configuration convenience.

Autoscaling also needs bounds:

- Maximum replicas must fit total dependency pools/quotas.
- Adding nodes does not resolve requests waiting on a saturated dependency.
- Starting many nodes creates additional bursts.
- Scale-down needs draining and handling in-flight requests.
- A latency spike is not always a sign of insufficient server CPU.

Observe errors, queues, and dependencies alongside CPU/memory before increasing concurrent load.

## 14. Signals and Metrics to Monitor

| Group | Useful Evidence |
|---|---|
| Edge | Rejection rate, open requests, timeouts, error codes by route group |
| Keycloak | Success rate/latency per flow, saturation, and queues if exposed |
| Database | Pool waits, connection counts, hold time, locks, and latency |
| LDAP/IdP | Operation rate, timeouts, rate limits, connections, and errors by type |
| Caller | Attempts per logical operation, total duration, and retry reasons |
| Recovery | Queue drain time, error return to baseline, and new flow success |

Separate a logical operation from attempt counts to expose retry amplification. Counting total requests alone can mistake retry surges for rising user demand.

Never put usernames, tokens, or sensitive request bodies into metric labels. Auditing must suffice for investigation without creating another credential store.

## 15. Testing Overload and Recovery

A test plan may include:

| Scenario | What Must Be Proven |
|---|---|
| Gradual ramp to limit | Clear rejection/queue behavior, no unbounded growth |
| Short burst | Absorbed or rejected per budget without crashing all flows |
| Slow LDAP/IdP | Retained resources bounded; unrelated flows stay within targets |
| Near-saturated database | Pools/retries do not spiral into a feedback loop |
| Lost token response | Callers do not arbitrarily replay codes/refresh tokens |
| Client abandons early | Understand how long downstream work persists |
| Dependency recovers | No retry storm; queues drain within bounds |
| Scale-out under overload | Total connections/quotas stay within design |
| Scale-down/rollout | Draining causes no abnormal retry spikes |
| Mass bad-credential requests | Throttled without unfairly locking out or harming valid users |

Execute on authorized environments and dependencies. For shared IdPs/LDAP, coordinate limits so tests never affect out-of-scope systems.

Measure correctness too: no bad logins accepted, no skipped token checks, no unauthorized state writes. Higher throughput has zero value if achieved by weakening authentication.

## 16. Classroom-Hour Cascading Failure Example

A platform sees thousands of users start logging in simultaneously. LDAP responds slowly, the proxy waits shorter than the LDAP timeout, and the application retries multiple times automatically.

Initial outcome:

- Many old requests remain waiting as new requests arrive.
- Queues grow and local flows slow down over shared resources.
- Autoscaling creates extra pools/connections to LDAP.
- When LDAP recovers, the simultaneous retry flood overloads it again.

Tested improvement plan:

- Align timeout budgets across real stages.
- Cap queues/concurrency via supported mechanisms.
- Eliminate multi-layer retries; add backoff/budgets at appropriate callers.
- Size total pools against max replicas and directory capacity.
- Stagger sync jobs and periodic token issuance.
- Test recovery, not only the moment rejections begin.

The team also tested single-use token flows to ensure proxy changes did not automatically replay POSTs when responses were lost.

## 17. Completion Criteria

A load-throttling and timeout design has sufficient operational basis when there is evidence that:

- Capacity and latency budgets are defined per representative flow.
- Rate, concurrency, queues, and pools have coordinated limits.
- Timeouts prevent layers from holding useless work beyond budget.
- Retries depend on error and operation semantics with total caps.
- A slow dependency cannot consume unbounded resources system-wide.
- Overload rejections preserve protocol contracts and security semantics.
- Probes/autoscaling do not trigger restart or retry storms.
- The system recovers to steady state after root causes clear.

Effective load throttling teaches Keycloak when to accept more work, when to reject, and when to retry. Keeping work within useful bounds ensures a single dependency fault does not escalate into an outage across the entire identity path.