# High availability of PAM

**High availability (HA)** of Privileged Access Management (PAM) is the ability to sustain required privileged access functions when a component fails, within defined disruption limits. For PAM, availability must go hand in hand with authorization correctness, credential protection, and evidence retention. A system that keeps accepting connections while bypassing approvals or granting out-of-scope access cannot be considered to meet secure operational goals.

This lesson belongs to the **PAM Architecture** chapter, within the scope of protecting administrative accounts, service accounts, and sensitive infrastructure. Examples combine privilege inventory, least privilege, JIT/JEA, vaults, credential rotation, session monitoring, and evidence for auditing and incident response.

After this lesson, you can:

- Distinguish HA, data replication, backups, and disaster recovery (DR).
- Identify components and dependencies that can disrupt a PAM access flow.
- Explain quorum, split-brain, and coordination requirements during credential-handling failovers.
- Design behavior for active sessions, new requests, and in-flight jobs during failures.
- Set objectives and design verification scenarios for failover, data recovery, and privilege revocation.

## 1. Start from the business flows to sustain

PAM typically comprises multiple services with differing statefulness and criticality. Asking "is PAM HA yet?" is useful only after clarifying which functions must continue:

- Administrators log in, get approved, and open new sessions.
- Already-open SSH or RDP sessions keep operating within permitted bounds.
- Workloads retrieve credentials or obtain needed identities to connect to target services.
- Credentials are rotated and synchronized with target resources.
- Expired JIT privileges are revoked on time.
- Session recordings and policy logs are preserved and retrievable.
- Response teams can perform emergency access to recover infrastructure.

A standby proxy can allow opening new sessions after the primary proxy fails without preserving active sessions on the failed node. A standby vault may hold credential data yet fail to serve if decryption keys or authentication systems are unavailable. Therefore, HA evaluation must trace the entire path of each function.

### Example of separating requirements

For a production maintenance window, an organization might tolerate users reconnecting within a few minutes after a proxy node fails. However, it cannot tolerate losing attribution of who opened a session, silently dropping MFA requirements, or leaving temporary admin privileges active indefinitely.

These are three distinct requirements: work resumption time, access-control integrity, and traceability. HA architecture must address all three.

## 2. HA, replication, backup, and DR

| Concept | Purpose | Limitations to understand |
|---|---|---|
| HA | Reduce disruption from anticipated failures within design scope | Does not guarantee surviving every disaster or simultaneous failure |
| Replication | Maintain copies of data or state across nodes | Can replicate accidental deletions, bad edits, or corrupted data |
| Backup | Retain recovery points at specific times | Having a copy does not prove timely, accurate restoration is possible |
| DR | Restore service after incidents exceeding routine HA scope | Requires data, keys, infrastructure, recovery order, and access verification |
| Load balancing | Distribute connections or requests across nodes | Does not automatically solve state, quorum, or credential synchronization |

HA typically handles events like losing a node or an in-design fault domain. DR may cover losing an entire deployment region, widespread data corruption, or restoring from a clean point in time. Both scopes can overlap yet cannot replace one another.

A cluster with multiple live replicas still requires backups. A vault database backup alone may also be insufficient without decryption keys, integration configs, or recovery material required by the solution.

## 3. Setting targets per function and data type

### 3.1 SLO, RTO, and RPO

- **Availability SLO:** service quality target over a time period, e.g., percentage of valid session-launch requests completed within defined latency.
- **RTO (Recovery Time Objective):** maximum target disruption duration to restore a function in a defined failure scenario.
- **RPO (Recovery Point Objective):** acceptable time-bound data loss upon recovery.

If measured by time, a 99.95% SLO over a hypothetical 30-day month equals roughly 21.6 minutes of downtime. If measured by request count, compute by requests rather than converting directly to minutes. Publish measurement windows, inclusion rules, and any exceptions.

Requests properly denied by policy should not count as availability errors. Conversely, allowing an unauthorized request is not a successful service delivery; it is a control failure requiring separate measurement and handling.

### 3.2 Do not apply one RPO to all state types

| Data or state type | Consequence if lost or restored to older snapshot |
|---|---|
| Credentials in vault | May no longer match actual credentials on targets |
| Policies and approvals | May miss recent decisions or resurrect revoked privileges |
| Leases, JIT access, and revocation schedules | May leave privileges active longer than planned or lose track of pending tasks |
| Session metadata | Breaks correlation between individual identity, target account, and recording |
| Session recordings | Creates evidence gaps for administrative actions |
| Keys and cryptographic config | Data exists yet cannot be decrypted or verified |

An RPO of zero for one database does not mean all effects on target hosts, session recordings, and supporting services are preserved. In particular, changing a password on a target and saving the new version in the vault rarely sit inside one atomic transaction.

Target numbers must be chosen from business needs and validated against real architecture. Do not assign a product an RTO or RPO solely because the product carries an HA label.

## 4. Mapping components and dependencies

A reference architecture can be depicted as follows:

```mermaid
flowchart TB
    U[Administrator or workload] --> L[Access entry and load distribution]
    L --> C1[PAM API and control A]
    L --> C2[PAM API and control B]
    I[IdP and MFA] --> C1
    I --> C2
    C1 --> V[Vault cluster and state store]
    C2 --> V
    C1 --> P1[Session proxy A]
    C2 --> P2[Session proxy B]
    P1 --> T[Managed resources]
    P2 --> T
    R[Rotation and revocation orchestrator] --> V
    R --> T
    P1 --> E[Evidence store]
    P2 --> E
    C1 --> A[Audit and monitoring]
    C2 --> A
    V --> A
    R --> A
```

The diagram shows logical roles and does not prescribe node counts or specific clustering mechanisms of any product.

### Commonly overlooked dependencies

- DNS, routing, firewalls, and load balancers.
- IdP, MFA, and user/device attribute sources.
- Databases, message brokers, schedulers, and job-state stores.
- Key services such as KMS or HSM if used by the architecture.
- Time synchronization and certificate infrastructure.
- Capacity and network paths to session-recording, log, or backup stores.
- Service accounts used by proxies to connect, rotate credentials, or revoke privileges.
- Secrets management services required to boot or restart PAM itself.

Two PAM nodes sharing one power feed, one non-redundant storage array, or one network path can still fail together. Analyze **fault domains**: groups of components that can fail together from a common cause.

## 5. Choosing HA models by component type

### 5.1 Active-active for request-distributable layers

Multiple nodes serving concurrently can fit APIs, UIs, or independent proxies when supported by the architecture. Conditions to examine include:

- Whether authentication state and authorization decisions are shared or verified consistently.
- Whether requests moving across nodes require session affinity.
- How long connections live and how load balancers handle timeouts.
- When one node is lost, whether remaining nodes hold sufficient capacity.
- Whether rolling out new versions remains compatible with shared state.

A responsive web UI does not prove session launching or secret retrieval works. Health checks must reflect the exact request types a node handles.

### 5.2 Active-passive or single-writer for sensitive state

Some components may use primary and standby nodes, or multiple nodes where only one writer is allowed at a time. The goal is controlling state changes like updating credential versions, issuing leases, or executing rotation jobs.

Define:

- Failure-detection and role-promotion mechanisms.
- How the old node is proven incapable of writing or acting on targets.
- Data replication state required before promoting a new node.
- How clients discover the authoritative serving node after failover.
- How timed-out requests that might have succeeded are handled.

Simply pointing connections to another node does not create safe failover if both nodes can still execute credential-changing operations.

### 5.3 Do not infer clustering mechanics from role names

A vault may use consensus, primary-replica replication, or custom mechanics. Session proxies may not synchronize live session streams across nodes. Evidence stores may use storage backends with different properties from the primary database.

Designs must rely on each component's actual implementation capabilities. Do not invent voting nodes, witnesses, or promotion mechanisms unsupported by the system.

## 6. Quorum and preventing split-brain

**Split-brain** occurs when partitioned sides both act as authoritative, causing conflicting decisions or state mutations. In PAM, consequences can include two parties rotating the same account's password simultaneously, granting access from stale state, or recording conflicting outcomes for one job.

In a consensus model requiring a majority, a three-voter cluster needs at least two votes to proceed with quorum-dependent operations. If one node fails, the remaining two can maintain quorum provided other system assumptions hold.

### 6.1 Node count must match node placement

Suppose three nodes are placed with two in zone A and one in zone B:

- Losing zone B leaves two nodes in A, potentially retaining majority.
- Losing zone A leaves one node in B, losing majority.

This layout does not survive losing any arbitrary zone symmetrically. To tolerate losing any single fault domain, design voter counts, placement, and network latency to fit the supported model. Spanning multiple zones also fails to guarantee independence if zones share a critical dependency.

### 6.2 Restricting privileges of nodes losing authority

**Fencing** prevents an old node or worker from continuing operations after losing its role. Implementations may involve epochs, fencing tokens, worker orchestration, privilege revocation, or node isolation depending on the system.

Timed distributed locks do not solve all cases: a paused worker can wake up after lock expiry and continue old work. Target resources such as a host changing passwords may also not understand PAM fencing tokens. Coordination or isolation is needed so target mutations truly come only from the authoritative party.

During network partitions, writes or new grants may need to be rejected on the non-authoritative side to preserve consistency. Allowing writes on both sides merely to stay responsive can corrupt the very state protecting access.

## 7. HA for the vault and credentials

### 7.1 Availability of data and keys

Serving a secret requires multiple conditions simultaneously:

1. Credential data is readable.
2. Keys needed to decrypt or use the credential are available.
3. Requester identity is authenticated.
4. Policy permits the operation in current context.
5. Usage is logged per audit requirements.

Replicating vault data while overlooking startup, unsealing, or key-service connectivity can yield a standby cluster unusable after an outage. Recovery material must be protected and tested per solution mechanics; never store all data and recovery keys under a single admin account for convenience.

### 7.2 State skew during credential rotation

Consider a password change job:

```text
T0: Vault and target host both hold credential version v17.
T1: Worker successfully changes password on target host to v18.
T2: Worker or network fails before recording completion in PAM state.
T3: Another worker picks up the job without knowing step T1 succeeded.
```

If the new worker automatically uses v17, authentication may fail. If it immediately sets yet another password without reconciling, the system can drift further.

Rotation flows need job IDs, step states, credential versions, and handling for indeterminate outcomes. Upon taking over a job, the worker must determine desired and observed state via protected mechanisms before retrying or reconciling. Never log passwords to aid reconciliation.

**Idempotency** prevents repeated operations from causing unintended side effects, yet setting passwords on every target type is not natively idempotent. Design it at the workflow level and understand target capabilities. Never assume the vault and target host share an atomic transaction.

### 7.3 Service accounts and dependent applications

For service accounts, changing credentials can affect multiple applications and connection pools. PAM HA must pair with consumer update flows, service health checks, and handling for credential-version transitions.

If applications are permitted to use cached credentials during brief vault outages, define scope, lifetime, cache protection, and revocation conditions. Caching is not a universal fix for every secret: using revoked or expired credentials undermines JIT and rotation goals.

## 8. HA for session proxies and active sessions

### 8.1 Distinguish opening new sessions from keeping existing ones

A session proxy usually holds active connections and protocol state. If that node stops abruptly, another proxy cannot automatically take over live SSH or RDP streams.

Define behavior per real solution capabilities:

- Do sessions drop when the handling node fails?
- Do users reconnect via a new session or is resume supported?
- Which permissions, MFA, and approvals require re-checking?
- How are session IDs, old recordings, and new connections linked?
- What sessions, processes, or background tasks remain on the target host?

For RDP, losing connection can leave a Windows session disconnected. For SSH, a process detached from the terminal can keep running. Whether a user lost their connection and whether target-side tasks stopped are two separate issues.

### 8.2 Connection draining during maintenance

When performing planned proxy maintenance:

1. Stop routing new sessions to the draining node.
2. Monitor remaining active sessions and their expiration times.
3. Let sessions finish within permitted windows or terminate per agreed workflow.
4. Confirm recordings have transferred and no cleanup tasks remain pending.
5. Only then stop the node or replace versions.

Drain durations must account for actual session lifetimes. Remaining nodes must also carry enough capacity during maintenance; if a cluster routinely runs near saturation, adding a standby node may not suffice when one node leaves service.

### 8.3 Losing contact with PAM control

A proxy with an already-open session may hold enough state to continue if the control service fails. This is appropriate only with explicit policies on time bounds, continuation conditions, termination rights, and evidence capture.

If using pre-issued decisions or tokens, the proxy must verify scope and expiration and enforce end times with suitable mechanics. Never auto-extend indefinitely merely because the control plane is unreachable. Clock issues or delayed revocation info must also be factored into design.

## 9. HA for approvals, JIT, and privilege revocation

### 9.1 Retrying a request must not duplicate privileges

Clients may retry after timeouts because they do not know if the prior call succeeded. Provisioning flows need request IDs and duplicate detection to prevent granting multiple privileges, creating multiple temporary accounts, or extending lifetimes unintentionally.

Persisted state may include requester, resource, role, approval conditions, policy version, expiration timestamp, and execution status. On failover, the new node must see which grants exist and which tasks remain incomplete.

### 9.2 Revocation must not rely on volatile timers

If a scheduler holds timers only in memory, a restart can lose revocation jobs. For JIT access, use durable expiration storage and post-recovery reconciliation jobs.

Defense can be strengthened using target-enforced time-bound accounts, leases, or credentials where supported. However, credential expiry mainly bounds new authentications; do not assume it kills all authenticated sessions or running processes.

JEA rights or constrained endpoints must also be properly configured and available on targets. Control-layer HA does not replace actual action restrictions.

### 9.3 Restoring old data can resurrect old privileges

After restoring a backup, PAM state may lag behind target state. A revoked grant may reappear in restored data; an account created after the backup timestamp may exist on targets yet be missing from current inventory.

Before reopening normal provisioning flows, reconcile active grants, leases, temporary accounts, and credentials. Reconciliation methods depend on target query and control capabilities, yet must never be skipped merely because the database booted.

## 10. HA for monitoring and evidence stores

Access flows requiring session recording need both session-launch capability and recording preservation. During evidence-store interruptions, architectures may use protected local buffering if allowed by policy and solution.

Buffers require:

- Encryption, read access controls, and appropriate key protection.
- Capacity limits, saturation monitoring, and age tracking of unsent data.
- Mechanisms to detect duplicates, missing segments, or integrity errors on backfill.
- Explicit behavior when storage fills or outage exceeds allowed duration.
- Ability to link recording segments to sessions after node switches or reconnects.

If a proxy node is permanently lost before flushing data, recordings sitting only in its buffer may be lost. This must be part of evidence recovery objectives, unmasked by the vault's RPO.

Evidence stores need availability for both writes and reads. Testing playback, access controls, and decryption keys is part of recovery verification. Replication improves data durability yet does not stop unauthorized edits or deletions from propagating to replicas; apply appropriate integrity and retention protections.

## 11. Specifying behavior when dependencies fail

Do not apply a single "fail-open" or "fail-closed" label to all of PAM. Specify behavior per operation and state. A reference policy might look like:

| Failure or state | New requests | Existing sessions or jobs |
|---|---|---|
| IdP or MFA unresponsive | Never drop mandatory auth; accept only still-valid proofs if allowed by design | Handle per session lifetime and re-check policy |
| No quorum or no valid writer | Deny operations requiring authoritative state | Restrict mutating actions; continue or terminate sessions per separate policy |
| Vault cannot supply credential | Do not open sessions needing unretrievable credentials | Authenticated sessions may continue if other conditions still hold |
| Evidence store failing | Reject sessions requiring recording unless approved buffering exists | Buffer within limits or terminate per policy, explicitly logging gaps |
| Proxy failure | Route new requests to healthy proxies if capacity suffices | Handle disconnect, target state, and reconnection |
| Cannot revoke privileges | Do not mark job complete; may restrict further grants based on risk | Alert, assign owner, reconcile, and confirm revocation |
| Key service unavailable | Key-dependent actions may fail depending on architecture | Behavior depends on actual key usage and protection mechanics |

Policy must state who can alter behavior during incidents and what evidence must be retained. Never let failing over to a standby node silently widen access, skip approvals, or move credentials outside protection bounds.

## 12. Reference architecture for a production system

Suppose an organization needs PAM for Linux servers, Windows servers, and several service accounts. The illustrative goal is continuing to open sessions after one proxy fails without losing control of rotation and revocation jobs. This is a design exercise, not a capability guarantee of any product.

### 12.1 Component distribution

- The API layer runs multiple instances load-balanced behind a redundant entry point.
- The proxy pool holds at least enough capacity to handle load with one node down; nodes sit across appropriate fault domains.
- Vault and state stores use supported clustering. If majority consensus is required, voter placement matches failure scenarios to tolerate.
- Job orchestrators persist durable state, control executors, and run post-failover reconciliation.
- The evidence store has redundant ingestion; proxies hold policy-bounded buffers.
- Backups and recovery material are protected outside the failure domains they are meant to recover from.
- IdP, DNS, time sync, keys, and emergency admin paths are included in the same dependency analysis.

### 12.2 Operational requirements template

The example below expresses policy intent only, not directly deployable syntax:

```yaml
availability_objectives:
  new_privileged_sessions:
    tolerate_one_proxy_failure: true
    reauthorization_on_reconnect: according_to_policy
  active_sessions:
    transparent_migration_assumed: false
    maximum_lifetime_enforced_during_control_loss: true
  credential_rotation:
    durable_job_state_required: true
    single_authorized_executor_required: true
    reconcile_uncertain_outcome_before_retry: true
  temporary_access:
    durable_expiration_required: true
    verify_revocation_after_recovery: true
  evidence:
    recording_required_for_production: true
    bounded_protected_buffer_allowed: true
    reject_new_recorded_sessions_when_buffer_exhausted: true
```

When implementing, each attribute needs an owning component, observability, and verification tests. A config field in documentation does not prove the system enforces that requirement.

### 12.3 Single proxy failure during maintenance

An administrator is editing configuration via proxy A when A fails:

1. The system detects the node is ineligible for traffic and stops routing new sessions to A.
2. Sessions traversing A may drop. Monitoring flags abnormal termination and checks recording transfer status.
3. The user reconnects via B with policy-compliant re-checks of valid access, without automatically extending the maintenance window.
4. Operators check lingering sessions or processes on the target host to avoid duplicating in-flight commands.
5. The system reconciles temporary privileges, credentials, and related evidence segments.

Success does not necessarily mean the user sees zero interruption. It means meeting disruption targets, retaining access control, and being able to explain what happened during the outage.

## 13. Failover, DR, and failback planning

### 13.1 Failover within HA scope

A reference workflow includes:

1. Confirm failed component and impact scope; avoid promoting solely on an unreliable monitoring signal.
2. Confirm the party authorized to handle state and fence the old party from writing or acting on targets.
3. Check replication lag, keys, and dependencies of the promoted node.
4. Shift request traffic, credential checks, provisioning, and evidence logging appropriately.
5. Reconcile indeterminate requests, rotation jobs, pending revocations, and buffered recordings.
6. Record detection, failover, function recovery timestamps, and affected data.

### 13.2 Recovering from incidents beyond HA scope

DR may require restoring from backups or activating another environment. Reference order is restoring foundational infrastructure and access paths, keys or unsealing mechanics, compatible data and configs, then auth, control, proxy, and evidence services according to actual dependencies.

Before opening broad access, verify:

- Restored credentials match target hosts.
- Which privileges exist on targets yet are absent from restored data.
- Which approvals, tokens, or leases have expired or been revoked.
- Where gaps exist in recordings and audits.
- Which identities and keys must be replaced if affected by the incident's root cause.

If the cause was intrusion, cloning the old environment verbatim into standby can carry over unauthorized rights or tampered configs. Recovery points must be chosen using evidence of a trusted state.

### 13.3 Failback is not merely booting the old node

When an old node returns, it may hold stale data or queued jobs. Never return it to a writer role before resolving divergent state, resynchronizing via supported procedures, and preventing stale tasks from re-executing unintentionally.

Identify which system holds authoritative state, how nodes rejoin, and how target-side effects are reconciled. Failback needs its own plan with stop conditions and fallback to the healthy serving config if checks fail.

## 14. Break-glass and circular dependencies

A common architectural flaw is needing PAM to log into a host to fix PAM while PAM can no longer grant access. Another form is PAM needing secrets from the very service that cannot start in order to recover that service.

Emergency paths must break circular dependencies while remaining controlled:

- Define minimal identities, resources, and permissions per recovery purpose.
- Protect credentials or recovery material in ways usable when primary dependencies are down.
- Specify who may activate, trigger conditions, and independent recording where needed.
- Enforce time limits, action reconciliation, privilege revocation, and post-use credential rotation per policy.
- Test emergency access and controlled recovery before real incidents occur.

Break-glass supports recovery; include it in privilege inventories and audits like any other privileged path. An emergency credential never verified beforehand may fail when needed most.

## 15. Verifying through controlled fault injection

In an authorized lab or game-day environment, use the matrix below to validate. These are learning exercise suggestions, not test results of any real system.

| Scenario | What to verify |
|---|---|
| Stop one API instance | Valid requests reroute cleanly; no duplicate grants or lost audit links |
| Stop a proxy with active sessions | Clear visibility into dropped sessions, reconnect path, and target state |
| Partition the writer node from peers | Only the authoritative side continues consistency-sensitive operations |
| Stop worker mid-credential rotation | Ambiguous outcome detected; no blind retry mutations without reconciliation |
| Lose revocation scheduler | Expirations persist and expired privileges are found and handled post-recovery |
| Cut evidence store and fill buffer | No silent log drops; reject or terminate cleanly per policy |
| Lose IdP, MFA, or key service | Mandatory controls not bypassed; know which functions remain usable |
| Restore from backup | Compatible data, keys, and configs present; credentials and target rights reconciled |
| Reintroduce old node | No stale writer or stale jobs making unauthorized changes |
| Use break-glass path | Needed functions recovered with audit evidence and post-use revocation |

Each test needs start conditions, expected results, blast-radius limits, termination criteria, and collected evidence. Measure real business-function recovery time rather than merely process restart time.

### Useful operational metrics

- Success rate and latency of opening valid sessions, retrieving credentials, and completing approvals.
- Remaining capacity with one node down and sessions per proxy.
- Replication lag, quorum status, and age of queued jobs.
- Count of indeterminate rotations, credential mismatches, and overdue revocations.
- Buffer utilization, buffered data age, and missing or unplayable recording rate.
- Time to detect, failover, restore business functions, and complete reconciliation.
- Backup restoration test outcomes and health of dependencies needed for unsealing, auth, and evidence capture.

These metrics separate a cluster that merely responds to pings from a service that genuinely grants accurate rights, protects credentials, revokes on time, and retains evidence. PAM availability is proven by completing those flows under defined failure scenarios.
