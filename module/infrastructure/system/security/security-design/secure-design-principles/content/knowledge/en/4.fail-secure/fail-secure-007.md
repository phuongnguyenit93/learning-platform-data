# Handling Timeouts Safely

## Learning objectives

After this lesson, you can:

- Explain why a **timeout** is an *outcome-unknown* state and why automatically permitting on timeout violates the **fail secure** principle.
- Distinguish timeouts across **authentication/authorization**, **data processing**, **side-effecting requests**, and **response waiting**.
- Design time bounds, deadlines, cancellations, retries, circuit breakers, and fallbacks without inadvertently bypassing security controls.
- Apply default deny, least privilege, defense in depth, and *idempotency* controls within a distributed flow.
- Define test criteria when dependent services are slow, drop connections, or respond past the deadline.

## 1. What is a timeout in secure design?

A **timeout** occurs when an operation does not complete or respond within an allotted window. It bounds waiting time so the system does not hang forever. Timeouts can happen during network connections, API calls, authorization checks, database queries, message consumption, file scans, or waiting for background jobs to finish.

Key point to remember: **a timeout neither proves an operation failed nor proves it succeeded**. It indicates only that the caller did not receive a reliable result within the set deadline. For data reads, this usually yields a service error; for writes or money transfers, it can create an **indeterminate outcome** because the receiver may have executed the work while the response was lost.

In secure design, **fail secure** demands that a system never self-grant permissions, disclose assets, or execute sensitive actions without proof that security conditions were satisfied. When the authorization service times out, the system must not turn *unverifiable* into **ALLOW**.

Example: user A requests to download user B's document. The API queries the authorization service, which times out. If the API skips the check to proceed with the download, it has **failed open**: a dependency outage becomes an unauthorized access path. Safe behavior is withholding content or valid download URLs while returning an appropriate error and logging the incident.

> **Foundational rule:** A timeout at a mandatory security step creates no new privileges. For side-effecting operations, a timeout also forces careful handling of the possibility that the operation already ran even though the client received no response.

## 2. Distinguishing timeout types and consequences

Never lump every timeout into a single `catch` statement or a single retry policy. Consequences depend on **what is being waited on** and **whether the operation could already have caused side effects**.

| Timeout point | What remains unknown | Risk if mishandled | Initial safe decision |
| --- | --- | --- | --- |
| **Token verification / session lookup** | Is identity valid and active? | Accepting forged identities or revoked sessions | Never treat unverified tokens as valid; grant no sensitive access |
| **Authorization evaluation** | Does caller hold permission on this action and object? | Reading another tenant's data, unintended role grants | Never execute without a trustworthy allow decision |
| **File status check** | Did the file finish scanning or verification cleanly? | Serving uninspected files | Keep `pending`/`blocked`; never auto-transition to permitted |
| **Data-write service call** | Did the write commit? | Duplicate writes, double grants, state corruption | Treat outcome as unknown; reconcile before retrying |
| **Background job / queue** | Which part of the job ran? | Repeated execution, skipping execution-time permission checks | Use durable state, idempotency, and timely permission checks |
| **API gateway waiting on backend** | Did the backend finish the task? | Client resends, spawning duplicate tasks | Provide tracking/idempotency keys; never assume backend canceled |
| **Non-sensitive telemetry** | Were logs/metrics delivered? | Loss of observability data | May continue business flow if accepted by risk assessment |

An authorization-step timeout typically leads to **denying access for the current request**. A timeout during an already-authorized write raises a different question: **did side effects happen yet**? In that case, simply returning an error or retrying is insufficient; design must detect and prevent duplicate execution.

### Timeouts, denials, and system errors are not synonymous

- `ALLOW`: a valid permission decision exists for the exact subject, operation, resource, and context.
- `DENY`: the system evaluated and concluded the caller is not permitted.
- `INDETERMINATE`: unable to conclude due to timeout, policy error, missing response, or untrustworthy verification data.

Only a valid `ALLOW` passes the authorization step. `DENY` typically maps to an authorization error (e.g., HTTP `403`); `INDETERMINATE` typically maps to a transient dependency error (`503`) or gateway timeout (`504`) depending on the detecting layer. **Status codes serve communication, not authorization.** `503` must never accompany protected content or trigger unintended side effects.

## 3. How do timeouts become vulnerabilities?

### 3.1. Skipping guards to stay available

This is the most direct **fail open** pattern. The anti-pattern below illustrates mishandling an authorization timeout:

```python
# ANTI-PATTERN: do not use in real applications.
def read_document(user, document_id, policy, storage):
    try:
        allowed = policy.can_read(user, document_id, timeout=0.5)
    except TimeoutError:
        allowed = True  # Bug: timeout converted into permission grant.

    if allowed:
        return storage.read(document_id)
    raise Forbidden()
```

If the API holds a machine identity permitted to read the entire storage bucket, user boundaries are bypassed: user A can read B's data whenever the policy service goes silent. Calling the policy service *internal* does not make this fallback default safe.

### 3.2. Timeouts leading to overly broad fallbacks

Patterns to watch closely:

- Failing to query roles falls back to `admin`, or selects a broad-privilege default tenant.
- Failing to load policies turns protected routes into public routes.
- Failing to reach the file scanner treats files as `clean`.
- Failing to verify token signatures simply decodes the payload and trusts the `role` field.
- Circuit breaker opens and middleware **skips** authorization instead of blocking safely.
- Permission cache expires yet continues serving old `ALLOW` values indefinitely to avoid errors.

Such fallbacks can accidentally expand the **attack surface** and **privilege scope**. Assess both normal and failure paths during threat modeling, because a branch reachable only under overload can still be exploited.

### 3.3. Client timeouts do not cancel server-side work

Another scenario—not strictly fail open yet equally dangerous: a client calls `POST /users/{id}/grant-role`, the server commits the role update, and the response is lost. The client sees a timeout and retries the entire request. Without API idempotency, the role could be written twice, emit duplicate audit events, or trigger related actions multiple times. For data exports, payments, file deletions, or webhooks, consequences can be severe.

**Dropping a connection does not guarantee rollback.** A gateway timeout also does not prove the backend failed to commit. Distinguish *what the caller observed* from *the actual system state*.

## 4. Designing a fail secure authorization flow

Consider a private document download API in a multi-tenant system. Every request must pass identity authentication and object-level permission checks before returning content. The diagram below shows timeout handling during authorization:

```mermaid
flowchart TD
    A[Receive document read request] --> B{Identity verified?}
    B -->|No| C[Grant no access]
    B -->|Yes| D[Evaluate policy with deadline]
    D --> E{Evaluation outcome}
    E -->|Valid ALLOW| F[Read document within granted scope]
    E -->|DENY or no rule| G[Reject and write appropriate audit]
    E -->|Timeout or error| H[Do not return data; report dependency error]
    H --> I[Record timeout and recover dependency]
```

The design should satisfy these invariants:

1. The API **never invokes** content reads or issues download URLs without a valid `ALLOW`.
2. Permission results bind to **principal, action, resource, tenant**, and required attributes; never reuse permissions across mismatched contexts.
3. Timeouts, unparseable outputs, missing policies, or unexpected exceptions **never become ALLOW**.
4. Machine services hold **least privilege** to curb impact if a protection layer is bypassed.
5. Unauthorized operations generate zero side effects, including enqueuing grant jobs or minting active download URLs.

### Illustrative code for a safe failure branch

The Python pseudocode below separates policy evaluation from document retrieval. HTTP exceptions are illustrative symbols; real systems must map them to their framework and error model.

```python
from enum import Enum


class Decision(Enum):
    ALLOW = 'allow'
    DENY = 'deny'
    INDETERMINATE = 'indeterminate'


def download_document(identity, document_id, metadata, policy, storage):
    if identity is None or not identity.verified:
        raise Unauthorized()

    document = metadata.find(document_id)
    if document is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            principal=identity.id,
            action='document:read',
            resource=document.id,
            tenant=document.tenant_id,
            timeout_seconds=0.5,  # Example; measure and tune in practice.
        )
    except (PolicyTimeout, PolicyUnavailable) as exc:
        record_authorization_outage(exc)
        raise ServiceUnavailable()  # Never grant access on timeout.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        # Includes INDETERMINATE, out-of-contract values, etc.
        raise ServiceUnavailable()

    return storage.read(document.storage_key)
```

For production readiness, add default-deny handling for unexpected exceptions, permission enforcement on all read/download/preview endpoints, error responses limiting document-existence leaks, and guards against permissions changing between evaluation and retrieval. The `0.5` second value is illustrative, **not a universal standard** for every system.

## 5. Choosing deadlines, timeouts, retries, and circuit breakers intentionally

### 5.1. Per-step timeouts and end-to-end request deadlines

**Per-step timeouts** cap waiting on a single call, such as contacting the policy service or querying the DB. **End-to-end deadlines** bound remaining time for the entire request, accounting for time already spent in earlier steps. If each layer independently waits on a generous timeout, actual latency far exceeds user expectations, pins open connections, and fuels cascading overload.

A sensible design pattern:

- Set an overall deadline aligned with the action's latency target, then budget time across mandatory steps.
- Propagate remaining time to deadline-aware services; skip starting new operations when insufficient budget remains.
- Distinguish connect timeouts, read timeouts, and overall task timeouts.
- Cap concurrent connections and requests; a long timeout must never exhaust resource pools.
- Upon expiration, terminate the request according to the defined safe behavior; if a write already began, inspect state rather than guessing.

Deadlines that are too short trigger frequent failures even when dependencies are healthy; deadlines that are too long hold resources, delay outage detection, and invite denial of service. Tune values from latency metrics, live load, SLOs, and operation sensitivity.

### 5.2. Retries must not alter security outcomes

Retries help during transient glitches, yet are safe only when **bounded**, deadline-aware, and non-escalating. Never retry infinitely, and never trigger simultaneous retry storms against overloaded dependencies. Use exponential backoff with jitter, attempt caps, and load-aware retry budgets. Retrying **authorization evaluation** must yield a fresh valid decision or rely on policy-approved valid proof; exhausting retries **never** turns into permission.

For write operations, the decisive requirement is **idempotency**: replaying a request must not apply business effects multiple times. For example, a client sends the same `Idempotency-Key` for a data-export request. The server binds the key to the subject, action type, target object, and request payload, persists state durably, and returns either the prior outcome or an in-progress status. Never allow one user to query results via another user's key, since job status itself can be sensitive.

### 5.3. Circuit breakers must preserve policy

A circuit breaker stops calling a failing dependency temporarily to prevent cascading failure. It can fail fast to protect resources, yet **must never turn an authorization-required request into a public request**. While the breaker is open, the API still blocks operations requiring `ALLOW`, records failures, and executes recovery checks. Closing the breaker again does not replace normal authorization verification.

### 5.4. Fallbacks and conditional caching

Fallbacks fit genuinely public content, non-sensitive features, or verified data still within its trust lifetime. For instance, public help pages can serve static backups when the CMS fails. That is a **pre-defined public serving policy**, not permission created out of a timeout.

For cached authorization decisions, clearly verify: whether cache keys include user, action, resource, tenant, and policy version; how long results remain valid; how fresh revocations propagate; and which action types require live evaluation. A **stale ALLOW** can prolong access unintentionally after a user loses privileges. Thus, caching during policy-service timeouts is valid only when trust lifetimes, scope, and revocation risks are explicitly designed and approved.

## 6. Timeouts after a write operation: preventing duplicate effects

Suppose an API receives an invoice-approval command. The user passed authorization, the backend persisted `approved`, and the response timed out. Unsure whether approval succeeded, the client retries. If both commands trigger fresh side effects, duplicate notifications, ledger entries, or payment jobs can occur.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Approve invoice (idempotency key K)
    A->>D: Check permissions & state; commit tx K
    D-->>A: Commit succeeded
    Note over A,C: Response lost or timed out
    C->>A: Retry with key K
    A->>D: Look up tx K status
    D-->>A: Already processed; return prior result
    A-->>C: Approval status confirmed
```

This is a **logical illustration**, not a guarantee that components automatically form an atomic transaction. Correct implementation requires binding the key to the request and caller, comparing payload consistency on key reuse, persisting outcomes durably, and protecting side effects with transactions or outbox/inbox patterns. When disconnected before knowing whether commit occurred, the API should return an indeterminate status or task ID for polling rather than claiming "complete failure."

Practical guidelines:

1. **Check permissions before executing** the operation; for deferred jobs, define whether re-evaluation is required at runtime.
2. **Assign idempotency keys** to retryable actions and protect keys from cross-user/cross-tenant reuse.
3. **Persist task state durably** (`received`, `processing`, `succeeded`, `failed`) or equivalent business states; never rely solely on process memory.
4. **Query status after a timeout** rather than immediately submitting a new operation with a fresh key.
5. **Guard side effects** like emails, webhooks, ledger writes, or permission grants using proper deduplication mechanisms.

Note: idempotency handles duplicate execution; **it does not replace authorization**. An unauthorized request must still be rejected even with a syntactically valid key.

## 7. Timeouts in other protection mechanisms

### 7.1. File-scanning services

Newly uploaded files must pass inspection before serving. If the scanning worker hangs, times out, or the scanner is unavailable, never auto-promote the file to `clean`. State may stay `pending`, `scan_failed`, or `blocked` per system design, giving the user clear status and retry/manual-review paths. Workers should run sandboxed with strict CPU, memory, and time limits because inputs are user-controlled.

### 7.2. Token and signing-key verification

If signature verification needs to fetch public keys from an identity service and that call times out, never merely decode the payload and trust `sub`, `role`, or `tenant`. Cached key sets may be used if they satisfy validity, lifecycle, and revocation policies; outside that trust boundary, refuse actions needing verified identity.

### 7.3. Anti-fraud or risk-scoring decisions

A transaction may depend on fraud screening. If business rules mandate that verdict prior to transferring funds, a timeout must prevent completing the transfer during the current request; it may transition to `pending_review` if safe and governed by a controlled completion flow. Never automatically treat slow evaluation as "low risk."

### 7.4. Webhooks and asynchronous tasks

Outbound webhooks frequently time out. Sending data without receiving an ACK never proves the receiver did not process it. Design requires event IDs, receiver-side deduplication where feasible, bounded retries, and payload data-protection rules. If webhooks use customer-configured URLs, enforce integration permissions, allowed targets, and redirect checks; timeouts never justify skipping SSRF validation or allowing internal addresses.

## 8. Threat modeling for timeout branches

During architecture reviews, diagram both happy paths and timeout paths for security components. Key questions are **who can induce, prolong, or exploit a timeout** and **which outcome lacks confirmation**.

| Scenario | Asset / impact | Design control | Test evidence |
| --- | --- | --- | --- |
| Policy service slow when reading others' data | Private document leak | Read content only after `ALLOW`; timeout returns dependency error | Force policy timeout; verify zero bytes or download URLs returned |
| Policy service congested by high request volume | Denial of service; guard-bypass risk | Resource caps, deadlines, fail-safe breaker, added redundancy | Load test and confirm guards remain mandatory |
| Permission cache holds `ALLOW` after revocation | Retains revoked privilege | TTL/invalidation, complete key scope, validity policy | Revoke permission then attempt access inside/outside allowed window |
| File scan times out | Serving uninspected content | `pending`/`blocked`, bounded retries, isolated worker | Force worker timeout; test every download and preview path |
| Permission-grant POST commits yet client times out | Duplicate grant or event emission | Idempotency key, durable outcome storage | Replay same key; confirm only one effective change occurs |
| Job executes after permission revocation | Unauthorized data export | Re-verify validity at appropriate point; bind job to principal/tenant | Revoke permission before job runs; verify blocked per policy |

Do not judge risk solely by timeout length. A 100 ms timeout during authorization is dangerous if fallback is `ALLOW`; a 10-second timeout in a non-sensitive flow may affect primarily availability. Prioritize by **assets, entry points, privileges, blast radius, and concrete failure paths**.

## 9. Intentional fault testing and observability

### Minimum test matrix

| Injected fault condition | Expected outcome |
| --- | --- |
| Permission service returns `ALLOW` for exact resource | Valid request executes within granted scope |
| Permission service returns `DENY` | No data read, zero side effects written |
| Permission service times out or disconnects | No self-granted access; appropriate error returned; failure metric emitted |
| Permission service returns malformed payload | Never interpreted as `ALLOW` |
| Permission cache expired | Never reused outside trust lifetime |
| File-scan service times out | File stays in unreleased state |
| Write POST succeeds yet response is lost | Retrying with same key causes no duplicate side effects |
| Client disconnects while backend is writing | Actual state remains reconcilable; no guessed rollback |
| Total deadline expires before sensitive step | Never starts new steps that cannot finish safely |
| Policy service circuit breaker open | Sensitive routes still mandate valid permission decisions |

For APIs with side effects, **verify actual state** after fault injection: DB rows, enqueued jobs, IAM roles, exported files, or outbound webhooks. Returning `503` does not prove the endpoint failed to enqueue a job, grant a role, or return content before failing.

### Sample test scenarios

```text
Given: User A lacks permission to read B's document.
And: Policy service is configured to simulate a timeout.
When: A sends GET /documents/{B-id}.
Then: No document content is returned, and no valid download URL is issued.
And: API returns an appropriate dependency error with trace/metrics for investigation.

Given: Admin is permitted to approve an invoice.
And: Approval transaction commits, yet HTTP response is lost.
When: Client retries with the same idempotency key and identical payload.
Then: Approval result is confirmed without creating duplicate approvals or jobs.

Given: A newly uploaded file is in pending state.
When: Content-scanning worker exceeds its deadline.
Then: The file cannot be viewed or downloaded as verified clean.
```

### Observability and alerting

Collect timeout rates by dependency, operation type, and criticality; `ALLOW`/`DENY`/`INDETERMINATE` decision ratios; circuit breaker trips, retries, queue backlogs, and tasks needing post-timeout reconciliation. Attach correlation IDs or trace IDs to trace multi-service flows while keeping tokens, secrets, document contents, or unnecessary PII out of logs.

When timeout rates climb, trigger actionable alerts and incident workflows: pinpoint the slow component, shed load, recover the dependency, and confirm no fallback is leaking data. A system blocking safely may still suffer **availability loss**; security and operations must recover together.

## 10. Practice exercise: timeout while approving an access request

**Context:** An internal system exposes `POST /access-requests/{id}/approve` to grant employees data-view rights. Only an administrator of the matching department may approve. The API calls the authorization service, updates the DB, and emits an event for an IAM-sync worker. The engineering team wants to handle all timeouts by auto-retrying the whole flow and, if the authorization service stays unresponsive, approving anyway to cut complaints.

Complete five tasks:

1. Identify assets, actors, trust boundaries, and at least three timeout points.
2. Distinguish a timeout **before receiving an authorization decision** from a timeout **after the approval transaction committed**.
3. Propose response states and system behavior for each case, ensuring no permission is granted without `ALLOW`.
4. Design how to prevent duplicate approvals or duplicate IAM-grant events when clients retry.
5. Write at least three negative tests, including one policy-service timeout test and one post-commit response-loss test.

**Solution guidance:** The primary asset is the integrity of data access permissions. Critical boundaries are client → API, API → policy service, API → DB, and queue → IAM worker. If a timeout occurs **before permission verification**, the API must neither persist approval nor enqueue the IAM job; return a transient error, log the outage, and recover the policy service. If a timeout occurs **after commit**, the result is indeterminate to the client yet reconcilable via request and idempotency keys; never blindly issue a fresh action. The IAM worker must validate messages, deduplicate, and apply scoped permissions; if policy requires, re-evaluate permissions when the job runs. Negative tests must verify no approval row exists on policy timeout, no unauthorized caller gains grants, and retries create zero duplicate approvals or events.

## 11. Safe timeout review checklist

- [ ] Identified every step requiring a trustworthy security result before accessing assets or causing side effects.
- [ ] Timeouts in authentication, authorization, or mandatory controls never convert to `ALLOW` or approved states.
- [ ] `DENY`, missing rules, timeouts, and malformed results have distinct handling, none of which self-grants access.
- [ ] End-to-end deadlines, per-step timeouts, and concurrency/connection caps match real load.
- [ ] Retries and circuit breakers are bounded, honor permission policies, and never bypass guards when dependencies fail.
- [ ] Mechanisms exist to resolve unknown outcomes after write timeouts; required tasks support idempotency and reconciliation.
- [ ] Permission caches define scope, lifetime, revocation mechanisms, and usage policies during dependency outages.
- [ ] File scanning, fraud checks, token verification, and sensitive data processing hold safe states on timeout.
- [ ] Least-privilege service identities and layered controls shrink impact if a failure branch is abused.
- [ ] Forced-timeout tests prove **no data leaks and no unauthorized side effects**, even when HTTP responses drop.
- [ ] Metrics, safe traces/audits, alerts, and recovery runbooks exist to minimize disruption.

## Conclusion

In secure design, a timeout is a **wait-time boundary**, never confirmation of success, failure, or permission. Handling timeouts via **fail secure** means guarding trust boundaries when security outcomes are uncertain: grant no access without valid `ALLOW`, release no unverified data, and widen no privileges to mask dependency errors. For operations that may already have committed, add idempotency and reconciliation because lost responses do not mean canceled work. Combining sound timeouts/deadlines, bounded retries, policy-backed fallbacks, defense in depth, and intentional fault testing keeps systems both secure and recoverable.
