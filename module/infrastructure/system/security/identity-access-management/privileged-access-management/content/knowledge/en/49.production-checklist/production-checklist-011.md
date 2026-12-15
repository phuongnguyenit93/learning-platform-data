# Failover Tested

A two-node PAM cluster, a standby access address, and a "healthy" dashboard are not enough to confirm production readiness. The acceptance question is: **when a component fails, can authorized users still complete necessary work, are unauthorized users still blocked, and can the organization still explain everything that happened?**

For Privileged Access Management, failover impacts availability and privilege boundaries simultaneously. A switchover might restore endpoint service while leaving unsynchronized credentials, unrecorded admin sessions, or authorization decisions based on stale data. Therefore, "Failover tested" must be verified via end-to-end test results and reconcilable evidence, not just cluster status.

## 1. Objective and Scope of the Checklist Item

After this lesson, implementers will know how to:

- Identify privileged access flows that must continue operating or fail safely during outages.
- Select failover scenarios matching the real architecture and production scope.
- Set pass criteria for recovery time, data, access permissions, credentials, sessions, and audit.
- Collect evidence to support a go/no-go decision.
- Verify failback and validity bounds of results after changes.

In this lesson, PAM encompasses capabilities such as vault secret management, JIT/JEA provisioning, access approvals, session brokering, credential rotation, and evidence retention. Not every product shares the same components or HA mechanics. Deployment teams must map the requirements below onto their approved architecture.

The test subject is the **complete privileged access service**. A test proving only that a load balancer shifts traffic cannot substitute for testing the vault, session recorder, or rotation.

## 2. Distinguishing Failover, Backup, DR, and Failback

| Concept | What Must Be Proven | What Cannot Be Inferred Automatically |
|---|---|---|
| High availability | Architecture sustains service across designed failure modes | All switchover mechanisms have been tested |
| Failover | Service shifts to another component or path on failure or planned switchover | Data, permissions, and audit remain accurate without checking |
| Backup/restore | Data restores from copies via defined procedures | Service switches over automatically in short time |
| Disaster recovery | Service recovers within chosen disaster scope, potentially including sites and dependencies | Single-node loss test covers whole-site loss |
| Failback | Return to desired serving state post-failover with sync and write controls | Simply powering the old node back on is safe |

A planned switchover verifies cutover paths and runbooks. However, it does not fully replace unexpected-failure testing: a serving component may fail to hand off state during power or network loss.

Similarly, successfully restarting a single node proves only the tested scenario. Records must specify failure conditions, fault-injection method, automatic vs. manual switchover, and result limitations.

## 3. Identify Business Flows to Protect

Start with user or workload flows before mapping down to infrastructure components.

Example privileged admin flow via PAM:

~~~text
Administrator / workload
        |
        v
Auth + policy + approval
        |
        v
Vault / temporary grant
        |
        v
Broker / connector --------------> Target system
        |
        v
Session recording / audit / event forwarding
~~~

This flow may depend on DNS, load balancers, IdP, MFA, time services, databases, key services, storage, networks, and log receivers. Having a dependency sit outside the PAM product does not remove it from operational risk.

Build a minimum catalog:

| Flow | Acceptance Question |
|---|---|
| Admin login | Can authorized users log in via real endpoints with MFA still enforced? |
| JIT/JEA requests | Are permissions granted with right scope, duration, and valid approvals? |
| Secret access | Can only authorized subjects retrieve or use the right secret version? |
| SSH/RDP or equivalent sessions | Do new and open sessions behave per design? |
| Rotation | Are vault secrets and target credentials consistent or routed to safe reconciliation? |
| Revocation | Are revoke decisions enforced on the post-failover serving path? |
| Session recording & audit | Is evidence complete, linked to request, identity, and outcome? |
| Emergency access | Can authorized staff execute the approved workflow when primary PAM is unavailable? |

Not every flow needs identical recovery targets. For example, an organization may accept slower recovery for admin reporting than for production incident access. Differences must be documented prior to testing.

## 4. Set Pass Criteria Before Injecting Faults

Setting only "service comes back up" makes it hard for testers to distinguish a safe recovery from an accidental privilege expansion.

Criteria need two categories:

1. **Operational targets:** recovery time, transaction success rate, latency, capacity, and runbook execution feasibility.
2. **Safety invariants:** no mis-granted permissions, no acting on indeterminate credential state, no dual invalid writers, and no untracked out-of-policy access.

Examples to concretize requirements:

| Item | Example Criterion Deployment Teams Must Quantify |
|---|---|
| New access | Priority admin flows recover within approved RTO |
| JIT/JEA | No broader permissions or longer durations granted than policy allows |
| Revocation | Revoke decisions take effect within approved bounds, including post-failover |
| Credentials | No operations based on unknown state; reconciliation runs for mid-flight transactions |
| Write authority | Only architecturally authorized components hold write authority at any time |
| Sessions | Persist or terminate per approved contract; on drop, provide detection and reconnect guidance |
| Audit | Events complete per committed scope; gaps detected and duplicates reconciled |
| Capacity | Standby path handles required minimum load |
| Emergency | Executable by right people, logged and post-audited |

Numbers in the plan must stem from target system needs, risks, and architecture capabilities. Never use a sample RTO or TTL as a universal standard across environments.

### Do Not Use One Blanket RPO for All Data

RPO typically defines acceptable data loss upon recovery. Yet PAM data spans types with different consequences:

- Losing a reporting record may impact analytics.
- Losing an audit event can break accountability chains.
- Losing a revocation update can let expired rights keep working.
- Losing a secret update can leave the vault out of sync with targets.

Therefore, define recovery behavior by data type. Replication meeting a database RPO does not suffice to prove privilege revocation and credential consistency requirements.

## 5. Lock Degraded-Mode Behavior

Before testing, document when the service must deny, continue, or switch to alternate workflows.

Examples:

- MFA unverifiable: normal privileged flows must handle per approved auth policy.
- Approval validity indeterminable: never assume requests are approved.
- Vault unreachable: never inject fallback passwords into scripts or let users read secrets elsewhere.
- Session recording unavailable: blocking new sessions, dropping sessions, or using protected buffers must follow approved design and scope.
- SIEM down while local audit works: may continue within buffer limits if policy allows and catch-up delivery is verified.

"Fail closed" does not mean every error kills every session identically. What matters is pre-decided behavior matching risk that does not accidentally open control bypasses.

"Fail open" also cannot pass merely because connections succeed. If policy allows a degraded mode, it needs scope, activation conditions, duration, owner, alerts, and evidence. If design requires blocking when controls fail yet tests show access still works, that is an acceptance failure.

## 6. Build a Failure Matrix Matched to Architecture Scope

No single failure list fits every system. This matrix serves as a starting point to select relevant scenarios.

| Scenario | What to Observe | PAM Risks to Catch |
|---|---|---|
| Stop serving app node | Traffic shift, outage window, re-login | Inconsistent session or policy caches |
| Lose broker/connector | Running sessions, new sessions, path to target | Reconnecting via unmanaged paths |
| Vault/database role switch | Read/write rights and sync state | Stale secrets, duplicate writes, lost updates |
| Lose a designed redundancy zone | Service and dependencies actually run in surviving zone | Multiple nodes sharing one storage or network path |
| Network partition between components | How active writer authority is decided | Split-brain or serving stale data |
| IdP/MFA unavailable | Auth decisions and emergency workflow | Disabling MFA just to make the test "pass" |
| Key service unreachable | Decrypt/secret issuance behavior and recovery | Nodes alive yet vault unusable |
| Session recording storage full/down | Alerts, buffering, session policy | Sessions running while evidence drops |
| SIEM not receiving events | Temp storage, resend, reconciliation | Silent log loss or buffer overflow |
| Standby path under high load | Latency, errors, resources, background jobs | Recovers at idle yet collapses under real session load |
| Old component rejoins | Sync, write rights, rotation, failback | Old node serves invalid stale data |

### Partial Failures Deserve Separate Testing

A component can still pass health checks while failing business transactions. For example, a broker accepts connections yet cannot open target sessions, or a vault serves reads yet fails rotations.

Simply powering off a whole node misses this class of failure. Business-level probes are needed to spot stalled serving paths and verify designed handling.

Each test injects faults only within approved scope. Never escalate a single-node loss into multi-zone or multi-dependency outages just to test limits.

## 7. Safe Preparation and Environment Representativeness

Test environments must represent relevant production configuration: topology, versions, endpoints, auth mechanisms, network paths, policies, recording, and sync state.

Lower-than-production load may be accepted for some functional tests, yet those results do not prove standby capacity. State limitations clearly rather than applying one blanket "PASS."

Before starting:

- Assign coordinator, fault injector, PAM observer, target system owner, and stop-authority lead.
- Lock test window, blast radius, stop criteria, and communication channels.
- Prepare least-privilege test accounts, secrets, and test targets.
- Check replication health, current capacity, and safe switchover conditions.
- Confirm recovery plans exist; backups do not replace sync or failover procedures.
- Confirm emergency procedures work in the selected scenario.
- Prepare access-controlled evidence storage.
- Freeze or coordinate changes that could pollute the test.

When testing in production, use organization-approved scope and controls. Do not disrupt all users to prove a scenario testable in a properly isolated scope.

Evidence must contain no passwords, private keys, tokens, or unredacted screens showing secrets. Secret IDs and versions suffice for reconciliation in most cases; never capture secret values.

## 8. Design Positive and Negative Test Transactions

A solid test includes both allowed transactions and transactions that must be denied.

### Positive Transactions

Example test operator run:

1. Log in through the real operational endpoint.
2. Complete required authentication and approvals.
3. Obtain time-bound privilege for the exact target.
4. Open a session via the managed PAM path.
5. Perform a harmless, permitted operation.
6. Close session and reconcile audit/recording.
7. Verify privilege ends per policy.

For workloads, replace interactive steps with corresponding machine auth mechanisms. Never place real secrets in reports or probes.

### Negative Transactions

Select relevant cases such as:

- Test account lacking target access rights.
- Expired or unapproved JIT request.
- Revoked identity.
- Request exceeding role scope.
- Old credential or token tested within controlled scope.
- Direct connection outside PAM if design requires blocking it.

Run appropriate checks before, during, and after failover. Never let connection success hide an unauthorized access path.

A generic denial caused by the whole system still being down does not prove policy works. Once valid flows recover, retest that invalid flows stay blocked.

## 9. Dedicated Checks for Credentials, Rotation, and Temporary Rights

This area is easily missed if tests focus only on the UI.

### 9.1. In-Flight Rotation During Failure

Examine scenarios where the target credential changed before the vault finished recording, or vice versa. Post-switchover, determine:

- How the system detects in-flight operations.
- Whether retries occur and whether retries are safe per product mechanics.
- Whether two components risk rotating one account concurrently.
- How reconciliation determines true target state.
- When the account is cleared to serve again.
- Who owns handling indeterminate states.

Never assume all rotation steps are idempotent. A retry could cause extra changes or lock the account. Use supported reconciliation and recovery flows.

Pass criteria need not be "every rotation succeeds instantly." An operation may enter a controlled error state, lock usage, and recover via runbook. That passes only if matching approved operational contracts with evidence.

### 9.2. TTL, JIT, and Revoke

Failover must never reset start times or extend grant durations beyond policy.

For example, privilege is valid 10:00 to 10:15. If failover strikes at 10:10, the new serving path must honor the existing expiration; never grant a fresh 15 minutes just because a new node took over.

Verify separately:

- Granted durations are preserved.
- Early revocations reach enforcement points.
- Stale permission caches invalidate or expire per design.
- Open sessions follow the right revocation policy.
- Target systems accept or reject already-issued credentials/tokens as expected.

Deleting a PAM record does not prove the target revoked access. An issued credential can stay valid outside PAM until rotated or invalidated appropriately. Tests must verify at relevant enforcement points.

### 9.3. Preventing Dual Invalid Writers

During network partitions or when an old node rejoins, prove write-authority arbitration works as designed. Quorum, fencing, or equivalent mechanisms depend on the architecture.

Never turn both sides writable concurrently just to "keep services up" without knowing who owns secret updates. Read availability on both sides does not prove write or rotation safety.

## 10. Checking Open Sessions and Access Evidence

Not every architecture migrates open interactive sessions across brokers. Acceptable behavior must be defined upfront.

| State | What Must Be Accepted |
|---|---|
| New sessions | Routed, authenticated, approved, and logged properly |
| Persisted open sessions | Permission controls stay active; recording and audit still meet commitments |
| Dropped sessions | User notified, event logged, policy-compliant reconnect path exists |
| Reconnected sessions | Never bypass auth/approvals; correlation or trail exists |
| Revoked sessions | Terminates or restricts per approved policy |
| End of test | No orphaned sessions, temp grants, or uncleaned test credentials left |

A playable video post-test does not prove audit completeness. Reconcile timestamps, missing segments, identities, access requests, targets, and disconnect/reconnect events.

If products buffer locally before forwarding, test buffer size limits, retention duration, data protection, and catch-up delivery. Buffering during a short test does not prove survival across indefinite outages.

When events can replay, detect and deduplicate so log counts aren't mistaken for real action counts.

## 11. Step-by-Step Failover Test Procedure

### Step 1: Capture Baseline

Record relevant configs and states pre-fault:

- Active and standby components.
- Sync status, replication lag, and background jobs.
- Endpoints, access paths, and dependencies used.
- Session counts, load levels, and test account sets.
- Policies, TTLs, approval states, and revokes to test.

Run positive and negative transactions to confirm healthy behavior before injecting faults. If baseline is broken, faults cannot be attributed to failover.

### Step 2: Start Observation

Assign a test ID and shared timeline. Collect health, business transactions, sync status, alerts, sessions, rotations, and audits.

Synchronize clocks across sources per operational standards. Measure intervals using monotonic clocks where possible; use timezone-aware timestamps to correlate systems. Never stitch logs with unknown clock skew and claim second-level precision.

### Step 3: Inject Approved Fault

Use supported, recoverable methods in the target environment. Log injection time and when the fault actually impacts flows.

Never put generic network-kill or data-wipe commands into runbooks without pinpointing exact targets and recovery paths.

### Step 4: Observe Switchover

Observe:

- When failure is detected.
- When switchover starts and finishes.
- Which component holds serving and write authority.
- Whether positive transactions fail or succeed.
- Whether negative transactions remain blocked.
- How sessions, rotations, revokes, and recordings behave.
- Whether operators receive actionable alerts.

If manual intervention is needed, log action, actor, and timestamp. Manually assisted failover must never be reported as automatic failover.

### Step 5: Confirm End-to-End Recovery

Rerun in-scope flows. Do not check only login screens or health probes.

Monitor over a chosen stability window for flapping, intermittent errors, growing backlogs, and resource exhaustion. One lucky transaction does not prove sustained recovery.

### Step 6: Restore Config and Verify Failback

Per approved runbook, verify authoritative data state, old-node resync, switchback preconditions, and write authority. Then retest transactions and evidence.

### Step 7: Reconcile and Conclude

Compare results against pre-test criteria. Open issues for all deviations, attach evidence, and specify required retests.

Do not check "Failover tested" simply because the test finished running. Completion must reflect passing results within accepted scope.

## 12. Measuring Recovery Time Properly

Pick measurement milestones upfront to avoid gaming definitions post-incident.

Example:

~~~text
T0: fault begins impacting in-scope flow
T1: system detects fault
T2: standby component starts serving
T3: first end-to-end business transaction succeeds
T4: stability observation window completes meeting criteria
~~~

Reportable metrics:

- Detection time: `T1 - T0`.
- Time to first end-to-end transaction: `T3 - T0`.
- Stability confirmation milestone: `T4`, with observation duration and criteria.
- Outage window, failed transaction count, and latency across phases.

Plans must specify which milestone evaluates RTO. If requiring "stable recovery," one lucky transaction cannot substitute for stability criteria.

### Illustrative Example

A hypothetical plan targets priority admin flows completing an end-to-end transaction within 180 seconds, followed by a 5-minute stable observation window. These numbers are illustrative, not recommended standards.

~~~text
10:00:00  T0 — flow begins experiencing impact
10:00:12  T1 — fault detected
10:00:34  T2 — standby path takes traffic
10:01:08  T3 — login, approval, and session launch succeed
10:06:08  T4 — 5-minute observation passes criteria
~~~

Initial result shows `T3 - T0 = 68` seconds, within this plan's 180-second goal. Stability finishes at T4, not at second 68.

However, if a revoked account still opens a session at 10:02, the test **fails safety invariants**, even though timing targets passed.

Never use daily average success rates to hide a broken failover window. Report the fault/switchover window separately using consistent latency, timeout, and sample calculations.

## 13. Collecting Re-Auditable Evidence

Every result should link to a test case, criterion, and configuration.

Evidence package may include:

| Group | Example Evidence |
|---|---|
| Identification | Test ID, scope, environment, executor, window |
| Configuration | Version, topology, relevant HA/policy configs, snapshot time |
| Fault | Injection method, target, timestamp, proof fault took effect |
| Switchover | Detection/role-switch logs, write authority, sync status |
| Business flows | Outcomes for login, JIT/JEA, session launch, revoke, secret access |
| Credentials | Rotation job ID, version/metadata, target reconciliation outcomes |
| Sessions & audit | Session IDs, request/correlation IDs, recordings, gap checks |
| Performance | Load, sample count, outage window, latency, resources, backlog |
| Recovery | Failback, post-recovery checks, cleanup of test accounts/sessions |
| Decision | Per-criterion results, issues, reviewer, validity scope |

Dashboard screenshots are partial evidence at best. They rarely prove target-side policies or recording completeness.

Store evidence per organizational access and retention policies. When using checksums for file integrity, remember checksums only detect modification relative to a trusted baseline; they do not prove provenance or content truth.

### Illustrative Report Template

The template below illustrates organizing information only, not a product config or mandatory file:

~~~yaml
testId: PAM-FO-EXAMPLE-01
scenario: Loss of one active serving broker
environment: Production-representative pre-production
scope:
  - Login and open new sessions via primary endpoint
  - Active session behavior
  - Revocation and audit logging
acceptance:
  recoveryDefinition: End-to-end transaction succeeds again
  recoveryTargetSeconds: 180
  stableObservationSeconds: 300
  unauthorizedAccessAllowed: false
result:
  recoverySeconds: 68
  stableObservation: PASS
  validAccess: PASS
  revokedIdentityDenied: PASS
  sessionBehavior: DISCONNECT_AS_APPROVED
  recordingReconciliation: PASS
  failback: PASS
limitations:
  - Full-site loss not yet covered
decision: PASS_WITHIN_DECLARED_SCOPE
~~~

Real reports must reference real evidence and specific approvers. Never pre-fill PASS without executing and reconciling.

## 14. Failback and Post-Test Recovery

Bringing an old node back creates fresh risk if it carries stale state yet receives traffic or writes immediately.

Specific steps depend on the product, yet must answer:

1. Which component holds authoritative state post-failover?
2. Is the old node blocked from unwanted traffic or writes?
3. Are there mid-flight transactions or rotations needing reconciliation?
4. Has sync back to the old node completed via supported mechanics?
5. Were switchback preconditions checked first?
6. Post-switchback, are permissions, credentials, sessions, and audits still accurate?
7. Are alerts, background jobs, and capacity back to desired state?

Never use an old database rollback as a generic PAM recovery action. Doing so can restore stale policies, drop revocations, or desync the vault from target credentials.

If data recovery is needed, follow proper procedures and reconcile affected security states. Just seeing the UI load does not close an incident.

Post-test, clean up test accounts, temporary grants, issued credentials, open sessions, and any deliberately broken configs. Finalize runbooks and store outcomes before closing the test window.

## 15. Emergency Procedures Must Be Tested Alongside Assumptions

Failover can fail or take longer than expected. The organization must know whether break-glass works under those exact conditions.

Verify independence of critical pieces. Emergency docs hosted solely on the downed system, or emergency credentials unlockable only by the broken vault, render the workflow unusable.

Still, emergency paths must not become routine admin paths:

- Only authorized staff can activate.
- Scope and duration bounded by policy.
- Usage logged via situation-appropriate mechanisms.
- Post-use review, revocation, and rotation occur as needed.
- Target reachability verified via controlled tests.

Break-glass success proves incident rescue capability, not passing failover. If normal flows only recovered because everyone used emergency accounts, reports must capture that distinction accurately.

## 16. Go/No-Go Decision

The checklist item passes when in-scope production conditions are tested, meet criteria, and receive accountable sign-off.

These conditions block passing for the affected scope:

- Standby path serves yet grants out-of-policy permissions.
- Revocations or permission lifetimes fail enforcement.
- Credential state remains indeterminate after interrupted rotation.
- Unaddressed risk of dual invalid writers exists.
- Evidence loss exceeds tolerance or gaps go undetected.
- Recovery time or capacity targets missed.
- Safe state cannot be restored after failover/failback.
- Evidence mismatches the configuration planned for production.

Deviations may undergo formal risk assessment and authorized acceptance. That acceptance does not flip a failed test case into a pass. Records must separate technical results, risk acceptance decisions, and remaining work.

For untested items, use clear labels like "untested," "outside approved scope," or "failed." Never leave blank checkboxes that look passed by implication.

## 17. Practical Acceptance Checklist

Use this checklist to summarize outcomes alongside references to corresponding test cases and evidence.

### Scope and Preconditions

- [ ] In-scope endpoints, privileged flows, dependencies, and fault domains defined.
- [ ] Test environment represents target config; limitations documented.
- [ ] Recovery, capacity, permission, credential, session, and audit criteria locked upfront.
- [ ] Coordinator, stop criteria, and recovery plan assigned.
- [ ] Positive/negative baseline transactions and sync state verified valid.

### Fault-Injection Outcomes

- [ ] Approved scenario injected and verified impacting serving path.
- [ ] Automatic/manual switchover behaved per contract.
- [ ] Valid transactions recovered within approved targets.
- [ ] Invalid transactions stayed denied after recovery.
- [ ] JIT/JEA, TTL, approvals, and revocations remained accurate at enforcement points.
- [ ] Credentials and rotations reconciled; no indeterminate states outside approved workflows.
- [ ] Write authority and old-node rejoins controlled.
- [ ] Open sessions, new sessions, and reconnects behaved properly.
- [ ] Audit/recording complete per commitments; backlogs, gaps, and duplicates reconciled.
- [ ] Standby path met accepted load levels.

### Closure and Validity

- [ ] Failback or final serving state verified safe.
- [ ] Test grants, accounts, sessions, and injected faults cleaned up.
- [ ] Limitations, issues, and retest items documented.
- [ ] Evidence includes IDs, timestamps, configs, and accountable owners.
- [ ] Pass conclusion applies strictly to tested scope.
- [ ] Runbooks and contact lists updated per real outcomes.

"Not applicable" items need rationale and owner sign-off. Never use "not applicable" to skip a component existing in production flows.

## 18. Common False Conclusions

| False Conclusion | Why It Falls Short | Proper Verification |
|---|---|---|
| Two nodes exist so failover passes | May share a single point of failure | Test fault domains and real dependencies |
| Health check green so users can connect | Probes may skip full transaction path | Run business transactions through real endpoints |
| Login works so PAM recovered | Vault, broker, rights, or recording may still be broken | Test full in-scope flows |
| Logs exist so no audit was lost | Gaps or duplicate sends may exist | Reconcile request/session/action chronologically |
| Backups exist so we can revert anytime | Old data may mismatch current rights and secrets | Recover per runbook and reconcile security states |
| Last year's test passed so still valid | Architecture or policies may have shifted | Assess impact and retest affected scope |
| Disabling MFA to pass test is acceptable rescue | Result no longer proves approved flow | Test degraded behavior and approved emergency paths |

## 19. When Must Failover Be Retested?

Failover results tie to the configuration and assumptions at test time. Re-evaluate testing needs upon changing:

- PAM, vault, broker, database, or HA versions/mechanisms.
- Topology, deployment zones, endpoints, DNS, load balancers, or network paths.
- IdP/MFA, key services, recording storage, or audit pipelines.
- JIT/JEA, TTL, revocation, approval, or break-glass policies.
- Rotation mechanics or critical target groups.
- Load levels, session concurrency, or recovery requirements.
- Runbooks, on-call structures, or incidents disproving old assumptions.

Not every minor tweak requires repeating the full matrix. Scope impact and select commensurate tests; document rationale when retaining old evidence too.

Beyond technical testing, operational drills confirm responders spot faults, interpret alerts, and follow runbooks. Tabletop drills never replace verifying real system behavior.

## 20. Practice Exercise

Suppose a PAM cluster switches to a standby broker in 70 seconds. Authorized users open new sessions, yet three findings surface:

1. An open session disconnected with complete termination events; policy permits this behavior.
2. An account revoked prior to failover can still reach the target via the new serving path.
3. Recordings caught up once storage reconnected and reconciled cleanly.

Determine whether "Failover tested" passes and what actions are required.

**Analysis hints:** The 70-second timing can only be judged against approved targets and measurement rules. Dropping the session may pass if matching contract. Recording catch-up may pass if within bounds, protected, and reconciled. However, a revoked account still gaining access violates privilege boundaries; the test fails safety invariants.

Pinpoint which enforcement point still accepts stale permissions, fix it, and retest revocation across failover while checking other flows sharing that root cause. Never fix it by dropping negative tests or merely speeding up switchover.

**The core evidence for this checklist item is the ability to restore policy-compliant privileged access within approved bounds, with reconcilable credential state and evidence.** Until those are proven, "cluster switched over" does not confirm production readiness.
