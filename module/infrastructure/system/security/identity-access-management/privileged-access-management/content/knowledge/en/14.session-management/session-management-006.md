# Concurrent session control

**Concurrent session control** is the mechanism that limits and coordinates the number of access sessions existing simultaneously within a defined scope. In Privileged Access Management (PAM), that scope may be a user, target account, resource, operations group, or management domain.

This lesson belongs to the **Session management** chapter, within the scope of protecting administrative accounts, service accounts, and sensitive infrastructure. Concurrent session control must coordinate with entitlement inventory, least privilege, JIT/JEA, vaults, credential rotation, session monitoring, and evidence retention for auditing and incident response.

The goal is not merely preventing overload. An accurate limit can reduce multiple people operating simultaneously with one privileged account, help separate accountability, and restrict usage scope of a granted privilege. However, limits are meaningful only when the system defines the exact object being counted and enforces them across all access paths within design scope.

After this lesson, you can:

- Define logical sessions, quota scopes, and states that must still hold slots.
- Distinguish concurrency limits from rate limits, credential checkouts, and business locks.
- Describe session admission workflows with atomic reservation.
- Handle reconnects, lost heartbeats, orphaned sessions, and distributed failures.
- Design evidence, metrics, and limit verification scenarios.

## 1. First, define what counts as one session

A browser tab, TCP connection, SSH channel, and login session on a target host are not necessarily the same object.

| Object | Characteristics | Consequence when counting |
|---|---|---|
| PAM web session | User logged into admin portal | Can exist without any open privileged session |
| Logical access session | One usage of privileges with defined identity, resource, and account | Usually PAM's primary management unit |
| Transport connection | TCP or protocol connection between components | May change on reconnect or carry multiple channels |
| SSH channel | Shell, command execution, forwarding, or other channel | Multiple channels can share the same connection |
| OS session | Login state on target resource | Can persist after transport drops |
| Launched task | Background process, job, or ongoing change | Can continue after the access session ends |

A design must explicitly declare its counting unit. For example: "each user is allowed at most two privilege-holding logical access sessions, counting both connecting sessions and target sessions not yet confirmed closed".

Counting tabs is insufficient: users can open another client, or tabs close while backend sessions continue running. Counting connections can also be wrong when one connection opens multiple channels or a reconnect creates a new connection for the same logical session.

### SSH and RDP need distinct semantics

For SSH, determine which channels belong to a session and whether a forwarding channel retains access after the shell closes. If the goal is limiting access to resources, do not ignore an active channel merely because the terminal closed.

For RDP, disconnection can leave a Windows session in a disconnected state. When the user reconnects to that session, the system may resume one logical session or create a new one depending on implementation. Accurate correlation and permission checks are needed, rather than treating every reconnect as a new user or a free slot.

## 2. Distinguishing from adjacent controls

| Control | Question addressed | Limitation |
|---|---|---|
| Concurrent session limit | How many sessions simultaneously hold access capability? | Does not restrict actions within each session |
| Rate limit | How many requests are sent within a time interval? | Low request rates can still spawn many long-lived sessions |
| Idle timeout | How long may a silent session sit before handling? | Does not limit number of active sessions |
| Maximum session duration | How long may one session persist in total? | Multiple sessions can still overlap in time |
| Exclusive credential checkout | Who currently holds rights to retrieve or use a credential? | Checking in a credential does not prove target sessions closed |
| Business lock | Which task or resource must not be modified concurrently? | One person can run multiple tasks within one session |
| Target technical limit | How many connections can the target accept by config or capacity? | Does not replace PAM authorization and accountability policy |

A single-session limit does not create an application transaction lock. One session can spawn multiple processes or launch background tasks. If the requirement is preventing two conflicting configuration changes, an appropriate work coordination or resource locking mechanism is needed.

## 3. Selecting quota scopes by objective

### 3.1 Common scopes

- **Per individual identity:** limits total sessions one person is using.
- **Per identity and resource:** prevents one person from opening unnecessary multiple sessions to the same machine.
- **Per target account:** limits multiple people simultaneously using one privileged account.
- **Per resource:** bounds impact or capacity on a machine or service.
- **Per group or management domain:** partitions capacity across teams and prevents one group from exhausting the service.
- **Per processing infrastructure:** limits sessions on proxies or recorders to maintain operability.

One session can consume quota across multiple scopes simultaneously. Admission decisions must satisfy all applicable limits, not just the first scope with room.

### 3.2 Multi-layer example

Suppose an illustrative policy specifies:

| Scope | Limit |
|---|---:|
| Per user | 2 logical sessions |
| Per user on one resource | 1 logical session |
| Per shared admin account at target | 1 logical session |
| Per resource | 3 logical sessions |

Lan already has a session on machine A using the shared maintenance account. Minh cannot open a second session using that same account even though Minh's personal quota still has room. Lan can open a session on machine B if remaining limits are satisfied, without exceeding her total of two sessions.

Another account on machine A may be used only if the requester actually holds permission for that account. Switching to another account should not become a way to bypass control intent.

Numbers above are illustrative only. Actual limits must reflect task, risk, observability, and system capacity.

### 3.3 Service accounts need tailored design

A service account may legitimately be used by multiple application instances. Mechanically applying a one-session human admin limit to every service connection can break applications.

Distinguish interactive administrative access from workload connections while inventorying parties sharing an account. When clearer accountability is needed, evaluate separating identities or credentials per workload rather than simply raising quota for one shared account.

## 4. Defining states that still consume quota

A session usually must reserve a slot before connecting to the target. Counting only sessions already marked active lets multiple requests pass checks concurrently while connections are being established.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> RESERVED: Authorized and quota reserved
    REQUESTED --> REJECTED: Conditions not met
    RESERVED --> CONNECTING: Starting connection
    CONNECTING --> ACTIVE: Session established
    CONNECTING --> RECONCILE: Connection outcome unknown
    CONNECTING --> CLOSED: Confirmed no target session remains
    ACTIVE --> DETACHED: Transport lost but session may remain
    DETACHED --> ACTIVE: Valid reconnect
    ACTIVE --> TERMINATING: Termination requested
    DETACHED --> TERMINATING: Handling lingering session
    TERMINATING --> CLOSED: Policy-level closure confirmed
    TERMINATING --> RECONCILE: Outcome unconfirmed
    RECONCILE --> CLOSED: Reconciliation and cleanup complete
    CLOSED --> [*]
```

This diagram is a reference model, not mandatory states for every product.

### States to consider holding a slot

- Reserved and still authorized to establish a session.
- Connecting or authenticating.
- Active.
- Client disconnected while backend access may remain.
- Terminating without confirmed closure criteria.
- Unknown outcome under reconciliation while the session might still exist.

Only sessions closed per policy definition should release their slots. If only an unused reservation exists, it can be released after expiring once guaranteed no late requests can still instantiate a session from that reservation.

Closing a tab or receiving a client error does not prove no session remains at the proxy or target host.

## 5. Session admission and atomic reservation

### 5.1 Check-then-increment flaw

Suppose the limit is one session and the current counter is zero:

```text
Request A reads session count = 0 → sees slot available
Request B reads session count = 0 → sees slot available
Request A creates session
Request B creates session
Result: 2 sessions coexist despite limit of 1
```

This is a check-to-use gap. Eventually consistent counters or UI-only checks cannot prevent this.

### 5.2 Reference flow

1. Authenticate identity and normalize resource, account, and quota scopes.
2. Evaluate permissions, conditions, and request expiry.
3. Reserve slots via an atomic mechanism or equivalent ensuring applicable limits.
4. Issue session startup authorization bound to reservation, user, target, and expiry.
5. Connect through the designated proxy or enforcement component.
6. Confirm session established and associate with reservation.
7. Monitor lifecycle, close session, and release slot with verification.

If policy or privileges are revoked while waiting to connect, an appropriate check is needed before the session actually becomes usable. Never treat authorization checked much earlier as permanently valid.

### 5.3 Reserving across multiple scopes

For each scope, held slots plus the new demand must not exceed the limit. With multiple scopes, solutions may use transactions, centralized orchestration, or a well-designed reservation protocol.

If reserving step by step, avoid deadlocks, release prior holds when a later step fails, and never open a usable session before all conditions pass. Simply adding independent counters does not automatically yield a global guarantee.

### 5.4 Repeated requests and replay

Clients may retry after timeouts. A request identifier and proper idempotency avoid creating multiple reservations for one logical request.

Session startup capability must be scope-bound and protected against out-of-design replay. An old token must not open a session after a slot was released and another session was admitted.

## 6. Leases, heartbeats, and orphaned sessions

### 6.1 Heartbeats are signals, not closure proof

Lost heartbeats can stem from a closed client, network partition, failed proxy, or the control service missing events. Those causes carry different implications for whether the session remains alive.

If heartbeats come only from the browser, losing them does not prove the proxy-to-target connection stopped. Choose observation sources aligned with the exact capability the quota protects.

### 6.2 Lease expiration does not implicitly end target sessions

Leases can govern reservation or processing rights, yet database expiration does not automatically drop an existing connection in another component.

Releasing slots as soon as a lease expires while an old proxy keeps serving the session lets the system admit extra sessions and exceed limits. Using leases for strict limits requires expiry enforcement, fencing, or closure confirmation matching real architecture.

A target OS may not understand PAM orchestration tokens. Account for how proxies, agents, or network controls enforce termination of access capability rather than assuming tokens take effect everywhere.

### 6.3 Reconciling orphaned sessions

Processes may include:

- Cross-checking logical sessions against proxy connections and target state where supported.
- Identifying identity, account, expiration, and potentially still-running work.
- Closing or handling sessions per policy and granted authority.
- Recording outcomes along with observation limits.
- Releasing slots once defined conditions are met.

Where evidence is insufficient, keep needing-attention status and constrain new admissions proportionate to risk. Never delete session records merely to lower counters.

## 7. Reconnect and multiple access channels

### 7.1 Resuming the same session

A logical session can resume if the system confirms identity, still-valid permissions, and matching session state. Reconnecting must not reset maximum duration or extend approval windows.

If the actual mechanism spawns a new target session, handle it per published quota definitions. Do not merely keep the UI session ID unchanged to mask a new session.

### 7.2 Two clients attaching to one session

Some tools support session sharing or takeover. This is a distinct capability requiring policy: who may view, who may control, and to whom actions are attributed.

A limit of one logical session does not prevent two people from acting if session sharing is enabled. Manage participation rights and record per-person evidence rather than counting only one target connection.

### 7.3 Side channels

If SSH forwarding, file transfers, or auxiliary connections remain active, shell termination may fail the access-cessation goal. Policy must define allowed channels and when quotas release.

For RDP, clipboards, redirected drives, and other channels need separate policies. Session quotas do not constrain data flowing over those channels.

### 7.4 Paths bypassing PAM

Someone holding a password or key can connect directly if the target allows it. Proxy limits only govern traffic traversing the proxy.

Inventory accounts, control network paths and authentication, handle out-of-band credentials, and enforce corresponding monitoring. Independent emergency paths, if required, must be governed explicitly rather than assumed covered by standard counters.

## 8. Distributed control and availability

### 8.1 Do not count only locally on each proxy

If two proxies each allow one session for one account, the total can become two. Global quotas require a shared coordinator or an allocation design guaranteeing the aggregate limit.

Pre-allocating quota across regions may be an option if supported. Ensure allocations are never double-issued and can be reclaimed or transferred safely. Giving every node the full quota is not partitioning.

### 8.2 Loss of coordination or quorum

If available capacity or slot-issuing authority cannot be determined, defined behavior for new requests is required. For strict limits, admitting new sessions without basis can break the concurrency guarantee itself.

Already-running sessions can be handled by separate deadlines and conditions. Control failures need not force immediate termination of all sessions, yet must neither extend indefinitely nor issue extra slots from stale state.

### 8.3 Failover does not automatically migrate sessions

A standby proxy can accept new requests without inherently taking over SSH/RDP channels from a failed node. The system must know whether the old session is closed, alive, or unknown before applying reopen rules.

When an old worker or controller returns, late events must be checked against exact sessions and execution instances. Never let a stale close event release the slot of a newer session reusing a poor identifier.

## 9. Behavior when quota is exhausted

### 9.1 Informative rejection

Return reasons stating the granted scope reached its limit, with ways to view one's own sessions or request handling. Do not expose other people's identities or activities to every requester.

Reason codes and quota scopes should let operators distinguish authorization failures, exhausted slots, and coordinator service errors.

### 9.2 Queuing

If waiting is supported, bound queue length, wait time, per-subject requests, and fairness or priority rules. An unbounded queue can become an overload vector.

When dequeuing a request, re-verify permissions, conditions, and expiration. Waiting time must never extend approvals or let a revoked request open a session.

### 9.3 Evicting or dropping older sessions

Auto-killing older sessions to open new ones can disrupt ongoing changes. If supported, define who is authorized, selection criteria, warnings, evidence, and target behavior.

Never simply decrement counters and treat old sessions as ended. Termination must execute to policy-required assurance before re-issuing the corresponding slot.

### 9.4 Emergency exceptions

An exception can grant extra capacity or use a bounded reserve quota under controlled identity, justification, and duration. Document whether the exception alters active limits.

Never bypass all limits, approvals, or audits just because a request carries an emergency label. When the exception ends, handle lingering sessions per policy without assuming all state reverted to normal.

## 10. Reference configuration model

The example below expresses intent, not directly deployable syntax of a PAM product:

```yaml
concurrent_session_policy_model:
  policy_reference: production-maintenance-concurrency
  counting_unit: logical_privileged_session
  limits:
    per_requester: 2
    per_requester_and_asset: 1
    per_managed_shared_account: 1
    per_asset: 3
  capacity_holding_states:
    - reserved
    - connecting
    - active
    - detached_with_possible_target_session
    - terminating_not_confirmed
    - reconciliation_required
  admission:
    all_applicable_limits_required: true
    atomic_or_equivalent_reservation_required: true
    duplicate_request_protection_required: true
    validate_authorization_before_session_use: true
  lifecycle:
    reconnect_preserves_original_time_limit: true
    release_requires_defined_closure_evidence: true
    lease_expiry_alone_does_not_prove_target_closed: true
  exhaustion:
    default_action: reject
    privileged_override_requires_controlled_exception: true
```

These fields must map to real system functions. In particular, the state list must match connection semantics and observability of each protocol.

If a new policy lowers limits below existing active sessions, choose handling: stop admitting new ones and wait for drain, conditional termination, or another approved plan. Never silently adjust counters to make current state appear compliant with new limits.

## 11. Coordinating with vault, JIT, JEA, and rotation

### 11.1 Exclusive checkout and exclusive session

An exclusive checkout can prevent others from retrieving credentials from the vault simultaneously. Yet someone who retrieved credentials earlier may still hold a copy or have a running session.

Conversely, returning a checkout does not prove the target session closed. If the goal is ensuring only one person uses an account at a time, coordinate credential retrieval rights, usage paths, session lifecycles, and direct access.

### 11.2 Post-session rotation

For managed accounts, post-use rotation can reduce the value of old password copies. Determine when no sessions or consumers still need the credential and what impact changing it has.

Do not let simultaneous close events from multiple sessions trigger multiple workers changing the same password concurrently. Coordinate at the account level, hold state, and handle target sync errors.

Rotation does not automatically close already authenticated sessions. Where orphaned sessions exist, rotating passwords and immediately releasing quota may fail the exclusive-access objective.

### 11.3 JIT and JEA

Having an open slot does not mean having permission to open a session. JIT, approvals, and time limits must be checked independently. Reconnect must also not become a way to retain privileges after the access window expires.

JEA or least privilege at the target bounds actions. Two narrowly scoped sessions carry different risk from one system-wide administrative session; quotas do not replace evaluating actual privileges.

## 12. Monitoring, evidence, and incident handling

### 12.1 Events to correlate

Include request ID, reservation, session, personal identity, target account, resource, applied policy, and relevant quota scopes. Log state transitions, admission/rejection decisions, reconnects, drops, reconciliations, and verified slot releases.

For rejections, evidence must identify which limit blocked it. For releases, know which closure criteria passed and which component confirmed it.

Do not log passwords, access tokens, or private keys in metadata. Permissions to view others' session lists and view content recordings must also remain distinct.

### 12.2 Useful metrics

- Held slots by scope and state.
- Requests blocked by privileges, quota, or lost coordination.
- Reservation age, connection time, and release latency.
- Detached, uncertain, or reconciliation-needed sessions.
- Queue wait times and capacity distribution across teams.
- Exceptions, exception duration, and sessions persisting past exception expiry.
- Divergence between control store, proxies, and target observations.

Logins per minute do not substitute for active privilege-holding sessions. A system with few requests can still hit quota due to long-lived or uncleaned sessions.

### 12.3 When limit breaches are detected

Determine whether multiple sessions truly exist or only duplicate records. Check policy scopes, access paths, reservations, and late events. Restrict new admissions as needed, then handle sessions per risk and authority.

Never delete records to lower displayed counts before knowing true state. When terminating suspected sessions, check target connections, reopen rights, and launched tasks.

## 13. Example and verification practice

An operations team uses a shared maintenance account on production hosts. Policy limits one session for that account and two total sessions per person.

Lan and Minh simultaneously send requests to two different proxies. The admission mechanism reserves slots under the same account scope; only one request is accepted. The other request is rejected or queued per policy, even though both people have approved work.

Later, the accepted user's browser disconnects. The backend session is not yet confirmed closed, so the slot remains held in a detached or reconciliation-needed state. If that person validly resumes the same session, the original duration persists. If a new session is required, the system handles the old session and quota per design before admitting another.

### Lab scenarios

In an authorized environment, use test accounts and synthetic data. These are educational prompts, not actual test results of any specific product.

| Scenario | What to verify |
|---|---|
| Two concurrent requests when one slot remains | Only permitted session count admitted, even via different proxies |
| Client resends same request after timeout | Does not create unintended multiple reservations or sessions |
| One session touches multiple quota scopes | All limits enforced, not just personal limit |
| Closing tab while backend session remains | Slot not released under false assumptions |
| Connection fails while unclear if target spawned session | Reconciliation occurs before freeing slot as idle |
| Valid reconnect | Correlates right session and does not auto-extend limits |
| Auxiliary SSH channel remains active | Quota lifecycle meets defined access objective |
| Lost heartbeat or network partition | Does not double-issue slots while old session may be running |
| Old controller sends stale event | Does not release or overwrite state of new session |
| Quota lowered while many sessions exist | Handling matches policy-change rules |
| Queued request waits past expiration | Does not open session with expired or revoked privileges |
| Using emergency exception | Scope, duration, evidence, and cleanup remain clear |

An operationally ready concurrent session control mechanism needs explainable counting units, scopes, admission rules, and release criteria. That capability must hold true across multiple clients, multiple proxies, connection drops, and privilege changes, while working alongside action limits and evidence on target systems.
