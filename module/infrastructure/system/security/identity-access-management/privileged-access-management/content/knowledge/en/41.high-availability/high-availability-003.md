# Session Proxy Failover

## 1. Objectives and Scope

In a Privileged Access Management (PAM) system, the session proxy is the intermediary component that establishes and controls privileged access sessions to servers, databases, or management devices. The proxy may open the target connection using credentials retrieved from the vault, enforce session policies, record video or commands, and supply data for monitoring.

**Session proxy failover** is the process of transferring serving capability from a failed proxy to a healthy proxy. The goal is not merely reopening an SSH/RDP port. The system must continue accurately identifying the user, granted permissions, target account, and evidence of administrative activity.

After this lesson, learners can:

- Distinguish recovering the ability to open new sessions, reconnecting, and migrating a running session.
- Design load balancing, health checking, and revocation of the old proxy's serving authority.
- Identify which state needs to be shared and which sensitive data should not be copied indiscriminately.
- Handle gaps in session recording, JIT/JEA privileges, credentials, and commands with uncertain outcomes.
- Build failover test scenarios with concrete acceptance criteria.

This lesson presents general architecture and behavior. Actual session resumption capability, recovery time, and clustering mechanisms depend on product, version, protocol, and deployment; they must not be inferred solely from an "HA" label.

## 2. A Proxy Is a Control Point, Not Just a Forwarding Hop

A typical access path includes:

```mermaid
flowchart LR
    U[Administrator] --> E[Entry point or load balancer]
    E --> A[Session proxy A]
    E --> B[Session proxy B]
    A --> T[Target system]
    B --> T
    A --> P[Policy and authorization]
    B --> P
    A --> V[Vault]
    B --> V
    A --> R[Recording and audit store]
    B --> R
```

The diagram depicts logical relationships and does not require all components to share one network or one connection type.

The proxy usually holds both sides of a session:

1. The connection from the user to the proxy.
2. The connection from the proxy to the target system.

The target-side connection may use a privileged identity different from the user's login identity. Therefore, a recovered session must preserve the binding of "who used what privilege, on which target account, under which approval."

If proxy A stops abruptly, proxy B does not automatically possess A's sockets, encryption state, protocol buffers, authentication context, and session recording position. A healthy load balancer only proves there is a path for new connections; it does not prove old sessions were preserved.

### 2.1. Three Outcomes to Keep Separate

| Outcome | What Is Recovered | What Is Not Yet Proven |
|---|---|---|
| New session goes through proxy B | Users can create new connections when A fails | Running sessions on A remain intact |
| User reconnects through B | A new transport is created after authorization checks | Old transport was migrated or old operations did not run |
| Running session continues on B | Session state is transferred via a supported mechanism | All audit and revocation controls work properly if untested |

"The user got back in after 20 seconds" is a useful observation, but it must specify whether they opened a new session, reattached to a session on the target system, or continued the exact proxy-layer session.

### 2.2. Identifiers That Must Not Be Conflated

An operable model has at least the following identifiers:

- `access_request_id`: the access request or approval.
- `grant_id`: the issued execution grant, with scope and expiration.
- `logical_session_id`: the access activity tracked at the business level.
- `connection_id`: a specific connection instance through a proxy.
- `target_session_id`: the session managed by the target system, if identifiable.
- `recording_segment_id`: a recording segment produced by a single source.

A reconnection may stay linked to the old logical session yet must receive a new connection ID. Do not reuse identifiers simply to make reports look uninterrupted.

## 3. Understanding Protocol Boundaries Correctly

### 3.1. SSH

When an SSH proxy terminates both sides of a connection, losing the proxy usually terminates the transports held by the proxy. Another proxy cannot take over the SSH stream merely by sharing the same IP address or configuration.

On the target machine, an interactive shell may terminate when the connection closes, yet launched tasks may keep running depending on how processes were spawned and environment configuration. "Proxy died" must not be taken as proof that "all privileged commands stopped."

Session-persistence tools on the target machine can help users return to a workspace. However:

- That is session persistence on the target system, not automatic proxy transport migration.
- Returning access must still pass through PAM and undergo authorization checks.
- It must be determined which source records activity occurring during the disconnection window.
- Do not use this to create a direct administrative channel outside control.

### 3.2. RDP

A desktop session may remain alive on the target machine after the user loses connectivity. A new RDP connection can sometimes reattach to that session if the target machine, identity, broker, and policy permit.

Verify separately:

- Is the user reattached to the exact old target session, or given a new session?
- Can proxy B prove current access authorization?
- Which information links recording segments before and after reconnection?
- Do tasks running on the desktop while the proxy was down still have audit evidence?

Do not promise reattach capability for every RDP architecture.

### 3.3. Databases and Other Management Interfaces

Losing the proxy can prevent the user side from receiving a response while the target side already received the statement. Transaction state and rollback/abort behavior depend on protocol, application, and server.

For example, an administrator sends a configuration change, and the proxy fails before returning the result. There are three possibilities:

1. The target system never received the operation.
2. The target system received it but did not finish.
3. The target system finished, but the response was lost.

Therefore, failover must not automatically resend all write operations. "No success observed" does not mean "not executed."

## 4. Defining the Recovery Contract Before Choosing Topology

For each session type, the operations team should document:

| Question | Example Answer Needed |
|---|---|
| When one proxy is lost, what happens to running sessions? | Disconnected; operation outcomes must be verified before reconnecting |
| When can new sessions open? | After entry point removes failed proxy and remaining proxy passes readiness |
| Can existing target sessions be reattached? | Only for tested RDP groups with still-valid grants |
| If session recording is lost, can sessions continue? | Per resource group policy; mandatory-recorded sessions must be blocked or stopped when unmet |
| Who can force-terminate old sessions? | Orchestrator and access-path isolation mechanism with verified privileges |
| How are JIT grants expiring during recovery handled? | Do not create new grants from expired old approvals |
| Can there be unobservable activity gaps? | Explicitly report in audit and route to procedural handling |

This contract is an input to design. If a resource group requires zero session loss and zero evidence loss, verify the product supports both conditions; merely adding proxies is not enough.

## 5. Topology and Load Distribution

### 5.1. Active–Passive

One proxy serves, while a standby proxy is ready to take over the role.

The advantage is relatively clear serving paths and ownership. However, the standby proxy must be tested regularly; a node receiving no traffic for months may have misconfigurations, expired certificates, or broken network paths nobody noticed.

Role transition must account for target system reachability and dependency health. "Process still running" is insufficient to assume serving authority.

### 5.2. Active–Active

Multiple proxies accept new sessions concurrently. A specific session typically remains bound to the node that established it.

When A fails, B can accept more new sessions but is not guaranteed to take over sessions running on A. Separate two concepts:

- The cluster has multiple serving nodes.
- A session can transfer state between nodes.

Active–active asserts only the first point unless backed by other evidence.

### 5.3. Session Affinity

Affinity or sticky routing sends related requests to the same proxy. This helps when control requests or sessions need node-local state.

Affinity is not an authorization mechanism, nor does it solve node loss. When a node is removed from the pool, clients must have a way to move to a healthy node. If routing cookies or tokens stay pinned to a dead node, the cluster may have spare capacity yet users still cannot get in.

Verify:

- Affinity expires or is bypassed when a node is unavailable.
- Tokens used to resume sessions are protected, bounded in lifetime, and bound to identity.
- The new proxy verifies authorization instead of trusting routing tokens.
- Load balancers only reroute new connections; open TCP streams must not be assumed to move along.

### 5.4. Capacity Reserve

Suppose peak load requires 120 concurrent sessions. Each proxy has been safely measured at 80 sessions with realistic session recording enabled.

Two proxies have a combined capacity of 160 sessions normally, but only 80 sessions remain when one node is lost. This cluster does not yet satisfy surviving a single-node loss at peak load.

Capacity reserve must also account for:

- CPU for encryption and protocol processing.
- Bidirectional bandwidth and recording upload paths.
- Memory, file descriptors, and connection limits.
- Session recording buffer capacity.
- Authentication, credential issuance, and authorization check bursts when many users reconnect simultaneously.
- Limits of the vault, orchestrator, and target systems.

Set clear admission limits. Controlled overload is better than admitting sessions and losing recordings or the ability to terminate sessions.

## 6. Failure Detection: Liveness, Readiness, and End-to-End Health

### 6.1. Liveness

Liveness answers: is the process alive enough not to require a restart?

An HTTP endpoint returning 200 may only prove the web loop still responds. It does not prove the proxy can open SSH sessions, retrieve credentials, or write audit logs.

### 6.2. Readiness

Readiness answers: can the node accept requested new session types with full controls in place?

Checks may include:

- Valid configuration and policy version.
- Valid node identity and certificates.
- Reachability to target systems or corresponding connectors.
- Ability to verify grants and revocation status.
- Ability to retrieve credentials per policy.
- Ability to record or buffer within permitted bounds.
- Remaining capacity and headroom.

One failed dependency does not necessarily strip readiness across all resources on a node. For example, one failed connector might affect only that target group. Conversely, losing authorization verification may have to block all new sessions requiring online checks.

Readiness must reflect approved policy, not silently skip checks to keep the node green.

### 6.3. Testing from the User's Perspective

There should be a synthetic test passing through the exact entry point users use, reaching a test resource, and verifying audit trails. Test accounts must have least privilege and never use production administrative accounts purely for health checks.

Synthetic tests catch issues local health endpoints miss, such as:

- Load balancer selecting the wrong backend or port.
- Certificate valid at the node but mismatched hostname through the entry point.
- Proxy-to-target path blocked by a firewall.
- Session opens, yet recordings fail to reach the storage repository.
- Audit queries failing to correlate the user with the session.

### 6.4. Failure Detection Thresholds

Timeouts and failed-check counts must balance switchover speed against oscillation risk. One slow response does not necessarily mean a dead node.

Values must derive from measured latency and recovery objectives. If configured too sensitively, the cluster may flap nodes in and out of service, increasing dropped sessions. If too slow, many users keep being routed to a failing proxy.

Track false positives, state flip counts, and stabilization time after recovery.

## 7. Shared State and Session Ownership

### 7.1. State to Preserve

A logical model might store:

```yaml
logical_session:
  id: ps-lab-042
  access_request_id: ar-lab-018
  grant_id: grant-lab-018-v2
  principal_id: user-lab-07
  target_id: host-lab-03
  target_account_id: account-lab-admin
  protocol: ssh
  policy_version: policy-27
  grant_expires_at: "2030-01-01T10:20:00Z"
  owner_proxy: proxy-a
  ownership_epoch: 11
  lifecycle: ACTIVE
  recording_required: true
```

This is illustrative data, not a specific product's configuration. IDs contain no passwords, login tokens, or private keys.

Beyond the fields above, revocation status, recording segment info, resumability, uncertain operation status, and ownership transition history may be needed.

Do not store plaintext credentials in the shared state store merely because multiple proxies need access. The recovery proxy should obtain credential access via vault mechanisms and corresponding policies.

### 7.2. Syncing Metadata Does Not Equal Syncing Transport

A shared state store lets B know which sessions A held. It does not automatically provide:

- Protocol keys and state residing in A's memory.
- User-side and target-side sockets.
- Unflushed recording buffers.
- Final outcome of a recently sent command.
- Ability to resume a specific target session.

Design documents must state the scope of state replication and what cannot be recovered.

### 7.3. Leases and Epochs

A coordination mechanism can grant a lease to a session owner or role. Each ownership transfer increments an epoch.

For example:

- A holds epoch 11.
- A loses ability to renew the lease.
- The orchestrator establishes new ownership for B at epoch 12.
- Components supporting epoch checks reject operations from the old owner.

Leases need handling for expiration, clock skew/latency, and restarts. Never let a proxy keep accepting sessions indefinitely after losing the ability to prove serving authority.

However, **an epoch in a database does not by itself block an SSH/RDP connection that A already opened to a target machine.** Target machines ordinarily do not know PAM epochs.

Therefore, identify where fencing is actually enforced: product cluster mechanisms, gateways checking ownership, controlled node or network-path isolation, or tested target-session termination mechanisms. Do not describe a lease record as proof that the old owner has been disabled.

## 8. Split-Brain and Fencing

Split-brain occurs when multiple nodes simultaneously believe they hold authority to control the same role or session.

For instance, A can still talk to the target machine but cannot reach the orchestrator. B sees A miss heartbeats and receives the replacement role. If A continues accepting requests over another network path, both may perform privileged activities.

Consequences include:

- Two sessions using a single one-time-use grant.
- Revocation or session-termination policies reaching only one side.
- Credentials checked out or rotated in two conflicting flows.
- Audit having two sources each claiming sole ownership.
- A session continuing to work after operators believe it moved to B.

A valid design must answer:

1. Who decides ownership during a network partition?
2. Which component stops the old node from continuing to act?
3. How is fencing success known?
4. Can new sessions be accepted before verifying fencing?
5. If fencing is impossible, what is the safe state for that resource class?

Do not assume restarting A equals successful fencing. If the restart command never reaches A, or A reboots and rejoins with stale state, the risk remains.

For sessions where dual control is unacceptable, recovery procedures must wait for evidence of effective isolation or revocation. The cluster may choose reduced availability to uphold that safety condition.

## 9. Failover Sequence for a Reconnection

A controlled recovery flow might proceed as follows:

1. Observability detects A failed or no longer meets serving conditions.
2. The entry point stops routing new sessions to A.
3. The orchestrator marks affected sessions as interrupted or verifying, without assuming clean termination.
4. Fencing handles old serving authority as required by the session type.
5. The user reconnects through B via the official access path.
6. B verifies identity, revocation state, grant, JIT/JEA scope, and current expiration.
7. B determines reattach eligibility or creates a new session, while handling operations with uncertain outcomes.
8. B retrieves credentials under its own authority; it does not rely on secrets copied arbitrarily from A.
9. B creates a new connection ID and recording segment, linking them to prior history.
10. Only when mandatory conditions pass does B open or reattach the target connection.
11. The system verifies audit, recordings, and A's final state before closing the operational event.

Actual sequences vary by product, yet authorization conditions and evidence must never vanish between "switch proxy" and "let user in."

### 9.1. Do Not Extend JIT Grants via Failover

Suppose a JIT grant expires at 10:20. A fails at 10:19:50, and the user arrives at B at 10:20:10.

B must not treat "the old session started before 10:20" as sufficient grounds to create a new session after expiration. The system must enforce the defined contract: terminate, require a new grant, or apply approved session-continuation rules.

Permission to continue a running session and permission to open a new session may differ. Document this in policy rather than letting reconnect logic decide.

### 9.2. Do Not Expand JEA When Switching Proxies

If the old grant permitted only a restricted command set or role, B must enforce the same appropriate scope. Do not drop the user into a full shell account merely because command filters or JEA profiles on B are unconfigured.

Failover that succeeds in connectivity while expanding privileges is an access-control failure.

### 9.3. Revocation and Session Termination

If the user's access was revoked while A was down, B must recognize that before accepting reconnection. At the same time, verify what happens to any session still alive on the target machine.

States "new connections blocked," "termination requested," and "target session termination confirmed" must be reported separately. An unconfirmed termination command is insufficient to close the event.

## 10. Credentials and Dependencies When Switching Proxies

### 10.1. Per-Proxy Identity

Each proxy needs a machine or workload identity to communicate with the vault, policy service, and recording store. Proxy permissions must be scoped to its role.

Do not copy the same private key uncontrollably to every node merely to simplify failover. If a product requires a cluster-wide secret, manage it as part of product design: secure distribution, protection, rotation, and node-revocation testing.

### 10.2. Do Not Leave Old Credential Leases Uncontrolled

If A checked out a credential before failing, determine:

- How long is A's lease still valid?
- Is B allowed concurrent checkout?
- Does the vault support transferring or canceling a checkout?
- Who is responsible for checking in the credential when A cannot report completion?
- Does the target system still accept that credential after vault revocation?

Revoking secret-read access in the vault does not necessarily invalidate a credential already accepted by the target system. Likewise, changing a password does not guarantee disconnecting an already-authenticated session.

### 10.3. Selective Rotation

Do not bulk-rotate every credential simply because one proxy missed heartbeats. If multiple sessions or services share an account, such an action can widen the outage.

Base rotation decisions on compromise status, checkout policies, credential type, and known impact. Revoking short-lived tokens, short-lived certificates, or associated keys may be required; each type has distinct validity mechanics.

If rotation is required, track state in the vault, state on the target system, and still-active sessions separately.

### 10.4. Shared Dependencies Can Still Halt the Whole Cluster

Multiple proxies do not eliminate common points of failure at:

- Identity providers or MFA services.
- Policy service and grant store.
- Vault or certificate issuance service.
- DNS, load balancers, networks to target systems.
- Shared state stores.
- Recording stores, encryption keys, or key management services.

Verify actual dependency paths. B cannot restore access if every new connection still has to pass through a single component A.

## 11. Preserving Audit and Recording

### 11.1. Session Loss and Evidence Loss Are Separate Incidents

A user may reopen a session successfully while the tail of A's recording was never saved. Conversely, recordings may be intact while an in-flight operation still has an uncertain outcome.

Failover reports must address both explicitly. Do not infer "recording complete" solely because the new session has video.

### 11.2. Traceable Recording Segmentation

Include metadata linking segments before and after failover:

```yaml
recording_segment:
  id: rec-lab-042-b
  logical_session_id: ps-lab-042
  connection_id: conn-lab-042-b
  source_proxy: proxy-b
  ownership_epoch: 12
  previous_segment_id: rec-lab-042-a
  started_at: "2030-01-01T10:12:17Z"
  predecessor_state: INCOMPLETE
  recovery_reason: PROXY_UNAVAILABLE
```

`previous_segment_id` expresses a relationship; it does not assert the preceding chain is complete. If the exact lost interval is unknown, record an unknown state rather than setting lost duration to zero.

Audit data should capture:

- User identity and target account.
- Request, grant, session, and every involved connection.
- Serving proxy, policy version, and ownership-change events.
- Timestamps for detection, fencing, reconnection, and completion.
- Recording persistence status, gaps, and remediation actions.
- Outcomes of revocation, session termination, or uncertain-command verification.

### 11.3. Local Buffering

Buffering can reduce impact when the recording store is temporarily unreachable. Define:

- Capacity limits and maximum permitted buffering duration.
- Encryption and key protection.
- Confirmation that segments are durably persisted.
- Behavior when capacity runs out or a node fails.
- Resend ordering, deduplication, and integrity verification.
- Data recovery procedures when the node returns.

Recordings held only in memory are not durably persisted evidence. Recordings on A's disk may also be unavailable if A is completely lost along with its disk.

For resources requiring continuous recording, exhausting write or buffer capacity must lead to approved behavior, such as refusing new sessions or terminating sessions in a controlled manner. Do not fall back to unrecorded access just to keep the service "available."

### 11.4. Ordering and Duplicate Events

After recovery, events from A may arrive late or be retransmitted. Use stable event IDs, source IDs, and per-source or per-segment sequence numbers to detect duplicates.

Do not use wall-clock timestamps as sole proof of absolute ordering across nodes. Time synchronization aids correlation, yet identifiers, causal links, and coordination markers are still needed.

If segments have checksums or signatures, verify them per the corresponding storage mechanism. A checksum alone does not prove no segment is missing.

## 12. Retries and Operations with Uncertain Outcomes

Failover frequently triggers client retries. Control requests can be designed to be idempotent, yet commands inside a session do not thereby become idempotent.

For example, a session-creation API may use an `idempotency_key` to avoid creating two sessions when a response is lost. That key must be bound to the user, request, and appropriate payload; the same key with a different payload must be handled explicitly.

Conversely, operations like the following require verifying target state before re-running:

- Network configuration changes that could sever management access.
- Triggering a deployment.
- Creating accounts or assigning roles.
- Executing data-mutating commands.
- Rotating a service credential.

A workflow for uncertain outcomes includes:

1. Record the last known operation and level of evidence certainty.
2. Verify state via the target system or authoritative source.
3. Link verification results to the interrupted session.
4. Re-execute only when repetition is known safe or permitted by business procedure.

"Exactly once" cannot be inferred merely from an HA proxy cluster. That guarantee, if needed, must come from protocol and operation-specific handling.

## 13. Draining and Rejoining the Cluster

### 13.1. Draining for Planned Maintenance

To upgrade or maintain a proxy:

1. Stop accepting new sessions on the node.
2. Keep existing sessions if the node still satisfies all control conditions.
3. Monitor remaining sessions, drain deadline, and safe termination capability.
4. Flush recordings and verify data ingestion.
5. Revoke role or remove node from cluster via supported mechanisms.
6. Perform maintenance and verify readiness before accepting traffic again.

Do not sever running sessions just to finish deployment faster if the operational contract permits draining. Conversely, draining is no excuse to keep a node that has lost session control capability.

### 13.2. Old Node Returns

When A returns after B has taken over serving, A must not automatically reclaim all old privileges.

Before rejoining:

- Verify node identity, configuration, and appropriate versions.
- Synchronize ownership and revocation state.
- Do not reuse expired leases or tokens.
- Ship remaining old recordings via procedures with deduplication and integrity checks.
- Reconcile sessions lacking clear termination status.
- Pass health checks and receive a new role through the orchestrator.

Do not wipe old buffers before confirming required data recovery. Recording cleanup must follow retention policy, not an ad-hoc "clean the node" step.

### 13.3. Avoiding Failback Oscillation

Traffic need not move back to A the instant it comes online. Stabilization periods, dependency checks, session admission rate limiting, and error monitoring may be needed.

Failback is a separate operational change. Do not cause another interruption merely to return to the initial load distribution.

## 14. Measuring Recovery with the Right Metrics

Separate the milestones:

- `t0`: failure begins.
- `t1`: system detects failure.
- `t2`: entry point stops routing new sessions to the failed node.
- `t3`: recovery control conditions are satisfied.
- `t4`: first new session or reconnection succeeds.
- `t5`: audit and old session states are reconciled.

From these, detection time, backend removal time, and access recovery time can be measured. Time to `t5` reflects completion of evidence processing; it may exceed the time until users can get back in.

| Metric | Meaning |
|---|---|
| New-session success rate on single-node loss | Post-failure serving capability |
| Number of running sessions interrupted | Actual user impact |
| Reconnection time p95/p99 | Recovery experience, including slow tail |
| Count of operations with uncertain outcomes | Target reconciliation workload |
| Sessions with missing or lost recordings | Evidence preservation level |
| Revocation lag and unconfirmed terminated sessions | Control effectiveness after failure |
| Vault/policy error rate during reconnect spike | Pressure on dependencies |
| Fencing failures or conflicting ownership count | Split-brain risk |

RTO should bind to a concrete behavior, such as opening a new session to a test server group. Do not treat that RTO as a promise that no running sessions are dropped.

RPO for recordings is the amount of evidence that can be lost by design and fault domain. Do not infer zero RPO solely from having a central repository; unsent or unacknowledged buffered data must still be counted.

## 15. Illustrative Scenario

An operations team has two proxies A and B. An administrator is connected through A to modify configuration on a test server. The session requires command recording, and the JIT grant is valid until 10:20.

Observed timeline:

| Time | Event | Interpretation |
|---|---|---|
| 10:12:00 | User sends change command | Outcome cannot be concluded from client side alone |
| 10:12:02 | A loses connectivity to control plane, still reaches target | Network partition risk, not certainty that A stopped |
| 10:12:08 | Entry point stops selecting A | Guarantees only new-session routing through that entry point |
| 10:12:12 | A's isolation mechanism verified | Recovery condition met per test design |
| 10:12:17 | User connects to B, permissions rechecked | New connection and new segment created |
| 10:12:25 | Target configuration state verified | Basis for deciding not to re-run the command |
| 10:14:00 | Tail of A's recording reconciled | If data is missing, report gap instead of fabricating continuity |

Operational outcomes to record:

- Access restored via B.
- Old transport is not claimed to have migrated intact.
- Final command verified on target before any repeated action.
- User permissions re-evaluated and not expanded.
- Recording status reported independently of connection outcome.
- A rejoins only after ownership and backlog checks complete.

Timestamps are examples for one test, not default specifications or guarantees of a PAM system.

## 16. Design and Testing Lab

Execute in an authorized test environment using simulated accounts and data. The steps below form a test plan; the lesson does not claim they have already been executed.

### 16.1. Preparation

Set up two test proxies, an entry point, an SSH or RDP target resource, and an audit recording path. Configure a test user with limited privileges, a time-bounded grant, and explicit recording requirements.

Document expected behavior for new sessions, running sessions, revocation, and recording loss. Prepare a way to observe target-machine state without opening an uncontrolled administrative bypass.

### 16.2. Test Matrix

| Injected Fault | What to Observe | Pass Criteria |
|---|---|---|
| Stop proxy A process | Old sessions, backend, new session opening | B serves with proper permissions; old sessions have clear status |
| A loses path to control plane while reaching target | Lease, fencing, target activity | No out-of-policy dual control |
| A loses path to recording store | Buffer, alerts, session behavior | Approved recording/buffering limits are not exceeded |
| Vault unresponsive during user reconnect | Retries and admission | No out-of-policy credentials or infinite retry loops |
| Grant expires before reaching B | Authorization decision | New session is not opened with expired grant |
| User revoked while A is down | New connections and old target session | Recovery blocked and termination confirmation level accurately logged |
| Reconnect surge load | B's capacity and dependencies | Load limiting works without bypassing mandatory controls |
| A returns after failover | Epoch, remaining recordings, readiness | Does not reclaim old ownership or create uncontrolled duplicate audit |

For each case, collect timestamps, relevant IDs, entry-point events, policy decisions, fencing outcomes, target system state, and recording status.

### 16.3. Testing Operations with Uncertain Outcomes

Choose a simulated operation with observable state on the target, such as creating a test marker with a unique ID. Inject failure after sending the operation but before the user side receives the response.

After switching through B:

1. Verify the marker on the target.
2. Record whether the operation executed, did not execute, or remains unknown.
3. Do not re-execute merely because the client reported an error.
4. Check linkage between the verification result and the pre-failover session.

### 16.4. Acceptance Evidence

A useful report requires actual results compared against the recovery contract, not just a screenshot of "proxy B green."

Example structure:

```text
Test case: partition-control-plane
Affected logical session: ps-lab-042
New connection: conn-lab-042-b
Old owner isolated: confirmed / failed / unknown
Grant revalidated: pass / fail
Target operation outcome: applied / not applied / unknown
Recording predecessor: complete / incomplete / unknown
New recording segment accepted: yes / no
Recovery objective met: yes / no
Outstanding actions: ...
```

Fill in results only after gathering evidence. Status `unknown` is actionable information, not a report defect to hide.

## 17. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Assuming a load balancer moves active sockets | False promise about session continuity | Verify by protocol and product mechanism |
| Checking only process or TCP port | Node takes traffic without being able to control sessions | Base readiness on permissions, recording, and target path |
| Using old grants to reconnect indefinitely | JIT privileges extended beyond approval | Check expiration, scope, and revocation at recovery time |
| Treating lease as fencing for all targets | Old proxy can still control target | Identify actual enforcement point and isolation evidence |
| Auto-repeating all commands on lost response | Privileged operations executed twice | Reconcile target state and handle idempotency at the right layer |
| Making only proxies redundant, ignoring vault and audit | Shared dependency outage takes down entire cluster | Inspect fault domains and shared dependencies |
| Marking "recording complete" before receiving tail segment | Hides evidence gaps | Track segments, storage acks, and incomplete status |
| Auto-failback as soon as A boots | Load oscillation, extra disruption | Verify stability and coordinate re-entry |
| Opening direct access bypasses to fix PAM outages | Loss of least privilege and monitoring | Use authorized emergency procedures with logging and post-review |

## 18. Self-Check Questions

1. Why do two active–active proxies not prove a running SSH session can migrate intact?
2. If A loses the control plane while still reaching the target machine, what step stops A from continuing actions after B assumes the role?
3. Under what conditions must a user reconnecting after JIT grant expiration be handled?
4. When a client receives no response for a mutating command, what evidence must be gathered before re-running it?
5. How is a recording segment on A's disk that has not reached the central store counted in RPO?
6. How do you distinguish "new sessions blocked" from "target session terminated"?
7. Why must a proxy's readiness evaluate recording and policy rather than checking only the port?
8. When A returns, what proves it does not reuse stale ownership?

Session proxy failover meets requirements when access is restored per the defined contract, privileged permissions remain controlled, and evidence status is reported honestly. Reopening a connection is only one part of that outcome.
