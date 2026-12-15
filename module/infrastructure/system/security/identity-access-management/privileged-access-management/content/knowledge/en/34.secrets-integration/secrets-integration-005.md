# Secret lease

## 1. What is a secret lease?

In secrets integration with Privileged Access Management (PAM), a **secret lease** is the authorization to use a credential or set of credentials for a time window controlled by the issuing system. A lease typically includes an identifier for tracking, a validity duration, and the ability to renew or revoke. The credential may be a database username/password, infrastructure access information, or another short-lived credential.

For example, a reconciliation service needs to read several business tables for 15 minutes. The service authenticates with its workload identity; the issuer creates an account with read-only permissions and returns the credential alongside lease metadata. The service must stop using the credential when the lease expires, is revoked, or is replaced.

A lease answers three questions:

- Who was this credential issued to, for what job, and on which resource?
- Until when is usage authorized, and under what conditions can it continue?
- Once usage is no longer permitted, where does the system invalidate the right and what evidence confirms it?

Lease duration is part of access control; it does not replace least privilege, environment isolation, workload authentication, or behavioral monitoring.

### 1.1. A lease is not synonymous with the secret itself

A secret is sensitive data used to authenticate. A lease is the metadata and mechanism managing the lifecycle of the right to use that data. An issuance response may contain both, yet they must be handled differently.

| Component | Meaning | How to handle in integration |
| --- | --- | --- |
| Credential | Value used to authenticate to the target system | Deliver only to components that genuinely need it; do not log or place in tickets |
| Lease ID | Grant identifier to renew, revoke, and correlate audits | Protect per design; do not assume the ID is always harmless or sufficient by itself to renew |
| TTL | Validity duration granted in a response | Use the actual returned value, not only the requested TTL |
| Expiration timestamp | End-of-validity boundary defined by the issuance contract | Use to schedule replacement and stop usage ahead of expiry |
| Renewable attribute | Indicates the lease may be considered for renewal | Do not treat as a guarantee that every renewal will succeed |
| Secret version | Version of the secret data | Does not by itself prove the credential is time-bound or old versions are disabled |

If an application is allowed to read a static password for 15 minutes while the password remains valid on the target system afterward, expiring the read permission **does not erase the password copy already read**. Limiting reuse requires invalidating or changing the credential at the target.

### 1.2. Relationship with PAM, JIT, and JEA

Just-in-time (JIT) restricts the time window during which privileges are granted. Just-enough-administration (JEA) restricts the set of permitted operations. A lease can support the JIT duration, while privilege scope must be enforced via roles, policies, and permissions on the target system.

A full-privilege admin account with a short TTL can still cause severe damage while active. Conversely, a properly scoped account that exists indefinitely still leaves standing privilege. PAM design must control **identity, privilege scope, and time** simultaneously.

For human accounts, leases should link to approvals, work requests, or administrative sessions. For service accounts, leases should link to workload identity, owner, environment, and intended purpose.

## 2. Identifying what the lease actually manages

Before building a client, determine which layer the lease terminates at.

### 2.1. Dynamic credentials

The issuer creates a dedicated credential for a grant or principal, typically with permissions bound by a role. Expiration and revocation may rely on native target capabilities, issuer actions, or a combination of both.

For instance, a database account created specifically for one service instance. When that account is revoked, other instances are unaffected if they use separate credentials and configurations share no dependent resources.

Verify clearly:

- Does the target system automatically deny logins after expiration or does it require an action from the issuer?
- Does deleting or locking the account invalidate already-open connections?
- Are in-flight transactions completed or aborted?
- If the target is unreachable during revocation, how is the request persisted and retried?

These answers cannot be inferred solely from an API having a TTL field.

### 2.2. Checked-out static credentials

Some PAM models grant checkout access to a shared password for a time window. Checkout expiration does not mean the old password loses validity. You need check-in workflows, rotation, and verification that the target system has accepted the new credential.

If multiple consumers share one password, rotation can impact all consumers. Therefore, checkout leases and dynamic credential leases have different isolation levels; do not apply the same revocation assumptions.

### 2.3. Lease of permission to call the issuer

Workloads often need a token or authenticated session to request secrets, renew, and revoke. The lifecycle of permission to call the issuer and the lifecycle of the target credential can differ.

An expired authentication token can prevent a workload from renewing its lease. Whether revoking the token automatically revokes already-issued leases depends on the platform's relationship model and mechanisms. The design must verify this behavior rather than assuming either way.

## 3. Lease lifecycle and invariants to maintain

The integration lifecycle can be modeled as follows:

~~~mermaid
stateDiagram-v2
    [*] --> Requesting
    Requesting --> Active: Credential and lease granted
    Requesting --> Denied: Unauthorized or issuance failed
    Active --> Active: Renewal accepted
    Active --> Replacing: Preparing replacement credential
    Replacing --> Active: Switched to new lease
    Active --> StopUse: Expired or revocation decided
    Replacing --> StopUse: No valid lease remains
    StopUse --> RevocationPending: Send target invalidation request
    RevocationPending --> Closed: Outcome confirmed per policy
    RevocationPending --> RevocationPending: Bounded retries and reconciliation
    Denied --> [*]
    Closed --> [*]
~~~

The diagram depicts the integration's management states, without asserting every platform provides these exact state names. When the consumer stops usage, when the control plane records revocation, and when the target system actually invalidates the credential can occur at different times.

Invariants that should be designed from the start:

1. Consumers do not continue using a lease known to be expired or revoked.
2. Failed renewals do not automatically extend existing deadlines.
3. New credentials are activated only after verifying the right target and required privilege level.
4. Revoking an old lease affects only the old credential; if rotation shares an identity or password, assess impact before cutover.
5. Never mark revocation complete simply because a request was sent.
6. Every issuance, renewal, replacement, and revocation can be linked to the principal and purpose without logging secret values.

Expiring usage rights and clearing credential copies inside the application are necessary yet insufficient to prove the credential is invalid at the target. Conversely, the target locking a credential does not by itself prove the application deleted all copies.

## 4. TTL, renewal, and maximum lifetime limits

### 4.1. Requested TTL differs from granted TTL

Suppose a consumer requests a 30-minute TTL, while the role policy allows only 15 minutes. The consumer must accept or reject the outcome based on the granted TTL; it must not schedule as though it received 30 minutes.

Actual lifetime may also be bounded by approval windows, target system limits, issuer identity limits, and backend-specific policies. These must be verified during integration, as not all backends apply them identically.

An illustrative response, not an API schema for a specific product:

~~~json
{
  "leaseId": "lease-example-8c42",
  "issuedAt": "2030-01-10T09:00:00Z",
  "expiresAt": "2030-01-10T09:15:00Z",
  "ttlSeconds": 900,
  "renewable": true,
  "target": "orders-db-test",
  "role": "reconcile-readonly",
  "credential": {
    "username": "<dynamic-username>",
    "password": "<secret-delivered-through-protected-channel>"
  }
}
~~~

Example values illustrate meaning only. Field names, TTL anchor points, and credential representation must follow the actual contract. Do not print full API responses in logs for "easy debugging."

### 4.2. Renewal does not mean adding TTL infinitely

In a model with an absolute lifetime cap, let:

- \(t_0\): initial issuance timestamp.
- \(T_{max}\): maximum lifetime allowed from that initial issuance.
- \(t\): timestamp when the backend processes the renewal.
- \(\Delta\): duration requested for the renewal.

The new expiration timestamp in this illustrative model must satisfy:

\[
t_{expiry,new} \leq \min(t + \Delta,\ t_0 + T_{max})
\]

This is a design constraint for the example, not a universal API formula. The backend may reject renewals or grant shorter durations. Only the backend-confirmed response is the authoritative basis for updating deadlines.

Example of a lease issued at minute 0, initial TTL 15 minutes, max lifetime 45 minutes:

| Processing time | Action | Expiration granted in example |
| --- | --- | --- |
| Minute 0 | Issue new lease | Minute 15 |
| Minute 10 | Request 15-minute renewal from now | Minute 25 |
| Minute 20 | Renewal accepted | Minute 35 |
| Minute 30 | Renewal accepted but capped by absolute limit | Minute 45 |
| Minute 40 | Request 15 minutes but cannot exceed limit | Cannot pass minute 45; must switch to new lease |

Do not interpret "renew by 15 minutes" as "add 15 minutes to the old deadline" unless the API specifies that. Do not assume every platform has an absolute lifetime cap like this example; periodic leases or other models must follow their respective contracts.

Even when **renewable=true**, the backend may still deny due to policy changes, revoked identity permissions, ended lease, or target system unavailability. Consumers need both a renewal flow and a credential replacement flow.

### 4.3. Scheduling ahead of expiration and managing clock skew

Do not wait until right before expiration to renew. Reserve time for latency, retries, obtaining a replacement lease, and switching connection pools.

A simple scheduling model:

~~~text
usableDeadline = expiryDeadline - safetyMargin
renewAt = timestamp sufficiently early before usableDeadline
retryBudget <= usableDeadline - now
~~~

If calculating from remaining TTL, you may choose an advance threshold—such as after roughly half the TTL elapses—and add bounded jitter so multiple instances do not renew simultaneously. These are operational parameters to measure and tune, not security constants applicable to all workloads.

Time-handling principles:

- Record UTC timestamps for auditing, event correlation, and investigation.
- Use monotonic clocks to measure wait intervals inside processes, avoiding timers distorted by system clock adjustments.
- When converting TTL or expiration timestamps into internal deadlines, account for the API's TTL semantics, request latency, and clock skew.
- Do not assume TTL starts when the client receives the response if it is measured from when the server issued it.
- After a restart, do not restore old monotonic deadlines; verify or re-acquire leases via permitted mechanisms.

If remaining usable time is insufficient for a safe retry, switch to the replacement path or stop usage per policy.

## 5. Integrating leases into applications and connection pools

### 5.1. Clear division of responsibility

There are two common architectural approaches:

| Integration approach | Primary responsibility | Design considerations |
| --- | --- | --- |
| Application manages lease | Client in app authenticates, acquires, renews, replaces, and revokes | Thread synchronization, avoiding duplicate renewals, error classification |
| Agent or intermediary manages lease | Intermediary obtains and maintains credentials, notifying the app of changes | Secret handoff channel, update consistency, reload, and confirmation that app uses new version |

Having an agent does not mean the application can ignore expiration. If the application only reads a file once at startup, the agent may have updated credentials on disk while the pool still retains old credentials in memory.

Explicitly define who owns the lease, who may renew, who may revoke, who emits change signals, and who confirms cutover. With multiple application replicas, do not let every replica independently manage a shared lease without a coordination mechanism.

### 5.2. Controlled credential replacement workflow

For dynamic credentials independent per generation, a replacement flow may include:

1. Acquire lease B while lease A still has sufficient usable time.
2. Verify B can authenticate to the exact target system and execute a minimal, non-mutating check.
3. Build a new pool or connection generation using B.
4. Route new requests to generation B via synchronization or atomic reference swap.
5. Let old connections of A finish within a bounded drain window; stop admitting new requests to A.
6. Close remaining A connections per policy when the drain window expires.
7. Request revocation of A and verify results per backend capabilities.
8. Release references to credential A; avoid creating extra copies in memory, logs, or temp files.

The overlap window between A and B must be long enough for transition yet bounded. If issuing B changes the password of the same account A, this parallel flow may not fit: design rotation and reload to match shared-account behavior.

When suspected credential compromise occurs, incident response priorities may demand immediate revocation, session termination, or accepting disruption rather than draining as in routine replacement.

### 5.3. Lifecycle orchestration pseudocode

The following pseudocode illustrates the decision flow, not a runnable SDK or program:

~~~text
current = acquireLease(workloadIdentity, approvedRole)
validateLeaseMetadata(current)
activateAfterTargetCheck(current)
scheduleBefore(current.usableDeadline)

onScheduledMaintenance():
    snapshot = current

    if snapshot.isKnownRevoked() or now() >= snapshot.usableDeadline:
        stopNewWorkUsing(snapshot)
        replaceOrEnterControlledUnavailableState()
        return

    if snapshot.isRenewable() and replacementNotYetRequired(snapshot):
        result = tryRenewWithBoundedRetry(snapshot.leaseId)

        if result.isConfirmedSuccess():
            if current.stillRefersTo(snapshot):
                applyAuthoritativeLeaseMetadata(result)
            scheduleNextMaintenance()
            return

        if result.isTerminalFailure():
            beginReplacementWhileTimeRemains()
            return

        if result.isTransientOrAmbiguous() and retryFitsRemainingBudget():
            scheduleRetryWithJitter()
            return

    beginReplacementWhileTimeRemains()

onReplacementReady(candidate):
    validateLeaseMetadata(candidate)
    verifyTargetAndMinimumRequiredAccess(candidate)
    swapActiveGenerationAtomically(candidate)
    drainOldGenerationWithinDeadline()
    revokeOldLeaseAndTrackOutcome()

onShutdown():
    stopAcceptingNewWork()
    closeOwnedConnections()
    attemptOwnedLeaseRevocationWithinShutdownBudget()
~~~

In real implementations, guard against stale responses: a pending renewal for lease A might return after the application already switched to B. A's response must not overwrite B's state.

Only one task should decide renewals or replacements for a lease within the same owner at a time. Otherwise, multiple threads might concurrently issue new leases, leaving orphaned accounts and losing track of lease-to-consumer mappings.

Shutdown hooks only assist proactive revocation; they may not run if the process is killed, power fails, or the network drops. Expiration, issuer-side revocation, and reconciliation mechanisms must still operate independently.

## 6. Handling errors and uncertain states

### 6.1. Classifying errors by consequence

| Scenario | Interpretation | Required action |
| --- | --- | --- |
| Timeout on renew | Unknown whether server received and accepted | Do not extend deadline yourself; check status or retry per API contract |
| Backend temporarily unreachable | A valid lease may remain for a bounded interval | Continue within bounds if policy allows; bounded retry and prepare replacement |
| Lease non-renewable or permanently denied | Renewal cannot continue under current request | Acquire a new lease if still allowed; do not loop renewals infinitely |
| Lease confirmed revoked | Credential is no longer permitted for use | Stop usage and handle related connections immediately per policy |
| Expired without replacement credential | No valid basis remains for current access | Stop accessing with that credential; report degraded or unavailable state |
| Revocation cannot reach target system | Revocation decision exists but execution is unconfirmed | Keep pending state, alert, reconcile, and retry under control |
| Timeout on acquire | Credential may have been created even though client received no response | Use idempotency or tracing if backend supports it; monitor orphaned leases |

Do not treat every HTTP error identically as "retry later." Specific error codes and retry safety must map to the actual API.

If `acquire` can produce side effects, blind retries can create multiple accounts. A client-generated request ID helps correlate audits but **does not automatically make the operation idempotent**; the backend must provide corresponding support.

### 6.2. Fail closed must be reflected in behavior

Once the permitted deadline expires, the application must stop initiating new operations with that credential. Depending on the workload type, it may reject requests needing that resource, stop pulling new jobs, or enter a bounded waiting state.

Do not implement a "fallback" by:

- Switching to a long-lived administrative account embedded in configuration.
- Ignoring deadlines because old connections still run.
- Broadening role permissions to make renewals easier.
- Treating authentication failures as a reason to write passwords to logs.

Emergency access needs a dedicated break-glass workflow with approvals, time bounds, monitoring, and post-use review. It should not be a silent automatic branch inside the lease-management client.

### 6.3. Do not turn errors into a thundering herd of grants

When the issuer recovers after an outage, many instances may renew or request new leases simultaneously. Use jitter, bounded backoff, concurrency limits, and rate limiting.

Backoff must not exceed the usable deadline. If backoff retry delay exceeds remaining safe time, the application must transition state rather than keeping wait loops while using an expired credential.

## 7. Revoking leases and confirming at the target system

At least three milestones must be distinguished:

1. **Decision to stop access:** policy, operator, or workflow determines the lease is no longer permitted.
2. **Control-plane recording:** issuing system receives the request and tracks revocation status.
3. **Target execution:** credential is invalidated and related sessions are handled as required.

An API returning "accepted" may only confirm receipt of asynchronous work. Define what "revocation completed" means in the contract: metadata updated, target account modified, or sessions also terminated.

### 7.1. Existing connections are a separate control object

An authenticated session may have a different lifecycle from the credential that created it. Do not assume changing a password, deleting a lease, or locking an account always terminates all existing connections.

If the security requirement is "no privileged operations after revocation," verify all of:

- New logins with the old credential are rejected.
- Previously opened connections can still execute statements or not.
- How long transactions, idle sessions, or background tasks are handled.
- Whether a separate session termination mechanism is needed at the target.
- Latency from the revocation decision until access behavior actually ceases.

Session-killing capabilities, permissions needed to perform them, and transaction impacts depend on the target system. Tests should run in an authorized testing environment.

### 7.2. Pending revocations must be observable

If the backend cannot reach the target, record the lease as needing attention; do not merely delete the management record to keep reports "clean."

Reconciliation processes must locate leases past due without confirmed invalidation, credentials existing at the target lacking valid owners, and leases with no remaining consumers. Depending on architecture, native target TTLs can reduce control-plane reliance, yet actual behavior must be verified.

In incident response, credential revocation and activity investigation complement one another. Revocation does not undo data already read, changes already applied, or other secrets taken while the credential was valid.

## 8. Choosing lease durations and management permissions by risk

TTL should derive from the job and operational capability, not merely a desire for "as short as possible."

| Factor | Question to answer | Impact on design |
| --- | --- | --- |
| Privilege sensitivity | What data or infrastructure can the credential affect? | Stronger permissions require tighter duration, scope, and monitoring |
| Job duration | How long does the job run, and are there safe stopping points? | Determines renewal, mid-job credential replacement, and transaction handling |
| Backend capacity | Can it sustain issuance and renewal frequency across the whole fleet? | Overly short TTLs can increase load and disruption risk |
| Credential cutover speed | How long does app reload or pool replacement take? | Requires adequate safety margin ahead of expiry |
| Network dependency | How long of an issuer disconnect must be tolerated? | Determines retry budget and degraded mode within valid duration |
| Target revocation capability | Can credentials be locked and sessions reliably ended? | Determines compensating controls and how revocation time is measured |
| JIT approval | When does the approved window close? | Leases and renewals must not exceed approved scope |

Permissions on the issuing system also require least privilege:

- Consumers may request credentials only for assigned roles and environments.
- Renewal or revocation permissions are bound via the platform's ownership mechanism.
- Do not grant system-wide lease admin permissions just so a consumer can revoke its own lease.
- Renewal permissions must not become a way to bypass re-approval.
- Identities used to create or revoke accounts on targets must be protected, inventoried, and monitored separately.

In multi-tenant or multi-trust-tier environments, do not share leases across boundaries merely to reduce API call volume.

## 9. Audit and operational metrics

A useful lease event should answer "who used which privilege, when, and why" without exposing credentials.

Illustrative event example:

~~~json
{
  "eventType": "lease.renewal_denied",
  "timestamp": "2030-01-10T09:40:00Z",
  "correlationId": "request-example-54d1",
  "leaseReference": "protected-reference",
  "workload": "reconcile-job/test",
  "target": "orders-db-test",
  "role": "reconcile-readonly",
  "reasonCategory": "lifetime_limit",
  "action": "replacement_started"
}
~~~

Workload names, roles, and lease references can also reveal system structure; apply appropriate authorization, redaction, and retention. Lease references in logs should suffice for correlation without necessarily being full raw IDs.

Metrics to observe:

- Active leases by owner, role, and environment.
- Remaining usable time of serving leases.
- Renewal success, terminal failure, and transient error rates.
- Time to acquire, renew, and cut over to new credentials.
- Count of times applications had to stop access due to no valid lease remaining.
- Count of pending revocations and age of the oldest pending request.
- Latency from revocation decision to confirmed target execution.
- Number of orphaned credentials detected via reconciliation.

Alert thresholds should tie to remaining time to recover. Alerting only after a credential expires is usually too late for smooth transition.

Do not use per-grant unique lease IDs as unbounded-cardinality metric labels. Use stable labels for aggregation; keep tracing details in controlled logs or audit stores.

## 10. Practice lab: leases for a reconciliation service

### 10.1. Context

In a test environment, the reconciliation service needs to read order data. The illustrative design specifies:

- Dedicated workload identity per service and environment.
- Role restricted to reading the dataset needed for reconciliation; no DDL or admin privileges.
- Separate dynamic credentials per instance or per job depending on the chosen ownership model.
- Initial TTL of 15 minutes, maximum lifetime of 45 minutes per lab policy.
- Lease maintenance task runs early enough to leave budget for retries and pool cutover.
- Audit channel covering issuance, renewal, replacement, and revocation.
- No real data or production credentials used.

These durations are lab parameters only. Real systems must choose values based on risk and operational measurements.

### 10.2. Scenarios to execute

| Scenario | Outcome to observe |
| --- | --- |
| Acquire lease and access within scope | Permitted data reads succeed; out-of-scope actions denied |
| Request TTL larger than policy | Consumer uses actual TTL granted by backend and reschedules properly |
| Normal renewal | Deadline updates from successful response without expanding privilege scope |
| Approaching maximum lifetime | Consumer prepares new credential before old lease can no longer renew enough time |
| Connectivity loss in renewal window | Bounded retries with jitter, not exceeding usable deadline |
| Connectivity loss past lease expiry | No new access occurs using expired credential |
| Proactive revocation | Control-plane evidence recorded and target-side authentication behavior checked |
| Hold an old connection during revocation | Clearly determine if connection stays alive or terminates; apply supplementary mechanism if needed |
| Application restart | Do not blindly reuse cached credentials and old deadlines |
| Timeout on acquire | Reconciliation checks potentially created leases; do not hide orphaned credentials |
| Abrupt process termination | Expiration and issuer-side cleanup still work even without shutdown hooks |

Separate "expiration" tests from "proactive revocation" tests; the two execution paths can differ. For asynchronous revocation, measure both when the request is accepted and when the target system actually rejects access.

### 10.3. Completion evidence

Record timestamps of issuance, renewal, replacement, usage halt, and revocation confirmation. Note discrepancies between expected and observed times, handling of open connections, and lease status after the job finishes.

Evidence must not contain passwords, bearer tokens, raw API responses, or memory dump files. When proving old credentials are rejected, save only outcomes and protected trace identifiers.

## 11. Misconceptions to avoid

**"When a lease expires, the secret vanishes everywhere."** Leases cannot retroactively erase all copies retrieved by consumers. Minimize copying, invalidate at the target, and manage local copies.

**"Renewable means it can be used forever."** Renewal depends on policy, identity, lease state, and backend availability. Consumers still need a replacement path.

**"A successful Revoke API call means all sessions are cut."** Know which layer the response confirms and check the behavior of existing sessions.

**"Short TTL replaces least privilege."** Broadly privileged credentials remain dangerous for their entire validity window. Restrict both permissions and time.

**"Storing the lease ID gives enough authority to renew."** Permission to call the renew API depends on authentication and authorization mechanisms; the ID only identifies the object per the contract.

**"The app has an agent, so it doesn't need credential reload."** Issuer and consumer must coordinate. Updated credentials on disk without pool reload still cause errors or retain old sessions.

**"Retry for as long as possible."** Retries must match error types and remaining usable time. Never extend access by ignoring deadlines during system failures.

## 12. Knowledge check

1. A static password is read under a 10-minute access grant. Why can a copy of that password still pose a risk after minute 10?
2. A consumer requests a 30-minute TTL but receives 12 minutes. Which deadline must govern renewal scheduling and usage halt?
3. A renewal times out. Why must the consumer not add extra time to its deadline on its own?
4. A lease is still renewable yet nearing its maximum lifetime cap. What must the application prepare?
5. When switching from credential A to B, how do you prevent a late renewal response for A from overwriting B's state?
6. How do you prove revocation blocked new logins and handled existing sessions?
7. Why are shutdown hooks insufficient to guarantee no orphaned credentials remain?
8. Which audit fields are needed to correlate a lease with a workload and a JIT request without exposing secrets?

A complete secret lease integration must govern access from issuance to termination: consumers know deadlines, have renewal and replacement paths, halt usage on time, and the issuing system tracks target-side invalidation outcomes. This is the foundation for PAM to reduce standing privilege and maintain operational evidence for service accounts as well as privileged access.
