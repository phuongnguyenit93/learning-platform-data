# Testing Failover

## 1. PAM Failover Must Protect Both Access Availability and Privilege Boundaries

A Privileged Access Management (PAM) cluster still serving a login page after its primary node fails is insufficient to conclude failover succeeded. Administrators might log into the UI yet fail to open sessions to target machines; connectors might keep using old credentials; standby nodes might honor an expired approval; session recordings might drop silently without detection. Failover testing must observe the entire path of a privileged operation.

In this lesson, **failover testing** is controlled testing to verify shifting service from an active component to a replacement component during failure, while verifying related security states. Scope includes administrators, service accounts, the vault, JIT/JEA, credential rotation, session brokers, and audit evidence. Exact implementation depends on product and architecture; this lesson uses a neutral lab model and does not assume every PAM shares the same failover mechanism.

A satisfactory result must answer four questions:

1. How quickly can authorized users restore exact committed operations?
2. Do denied, expired, or revoked permissions stay blocked?
3. How are credentials, sessions, and in-flight operations resolved consistently?
4. Is there sufficient evidence to explain every decision before, during, and after the incident?

Failover is a property of the running system as a whole, not just two PAM servers. Load balancers, DNS, databases, identity providers (IdP), MFA, encryption key stores, connectors, storage, and logging systems can all decide the outcome.

### Learning Objectives

After this lesson, learners will be able to write a failover test plan with clear criteria; separate availability checks from security checks; design faults for the control plane and session access paths; measure recovery milestones from outside the system; reconcile credential states and audits; and decide when to fail back versus when to abort testing.

## 2. Properly Distinguishing Test Types

| Activity | Primary Purpose | What Must Be Proven |
|---|---|---|
| Health check verification | Detect whether process or endpoint responds | Health signals accurately reflect defined serving capability |
| Failover testing | Shift service when a component fails | Real access paths recover and security constraints still hold |
| Failback testing | Return to desired topology post-recovery | Returning node is synced, does not hijack write authority, and does not resurrect stale state |
| Backup restore testing | Rebuild data or config from a backup | Backup is usable, decryptable, and restores exact scope |
| DR testing | Recover after losing a major fault domain | Infrastructure, data, keys, connectivity, and processes meet recovery goals |

An intra-site failover does not prove recovery from losing an entire site. A restorable backup does not prove a running cluster avoids split-brain. These test groups may share data and evidence, yet have distinct completion criteria.

Also distinguish **planned switchover** from **abrupt failover**. During planned maintenance, the system can drain sessions and wait for sync completion. When a process dies abruptly, those prep steps do not happen. If testing only switchovers via a maintenance button, reports must reflect that exact tested scope rather than claiming proof for all failure modes.

## 3. Identifying the System and Invariants to Preserve

### 3.1. Reference Lab Model

Suppose the lab has two PAM application nodes `pam-a` and `pam-b`, a shared or replicated state store per product architecture, two connector paths, and one session broker. These components do not necessarily switch roles at the exact same moment.

```mermaid
flowchart LR
    U[Test users and workloads] --> LB[Stable access entrypoint]
    LB --> A[PAM A]
    LB --> B[PAM B]
    A --> D[Consistent state store]
    B --> D
    A --> I[IdP and MFA]
    B --> I
    A --> C[Connector or session broker]
    B --> C
    C --> T[Lab target machine]
    A --> L[Audit and recording]
    B --> L
    C --> L
```

The diagram depicts dependency relationships, not instructions for building a two-member voting cluster. Quorum, witness, leader election, and fencing architectures must follow supported designs. Never assume two application nodes alone can safely elect a leader when disconnected from each other.

Before testing, clearly mark fault domains: same physical host, same rack, same power source, same network zone, or same site. Two virtual nodes on one physical host do not provide host-fault tolerance. Two connectors traversing one firewall also share a critical single point of failure.

### 3.2. Security Invariants

Invariants are conditions that must always hold, even while the system is failing over. Choose concrete, observable invariants:

- Do not create standing administrative privileges to compensate for switchover time.
- A JIT grant must not extend its lifetime merely because a new node takes over serving.
- An approval for one account or target machine must not apply to another object.
- JEA or permitted command sets must not auto-expand on standby nodes.
- Credentials must never appear in logs, reports, traces, or screenshots.
- At any point, state changes requiring a single writer—such as one rotation job for the same account—allow only the design-authorized principal.
- Every accepted privileged access must emit evidence per chosen audit policy.
- An old node must not keep writing once it has lost writer authority.

Do not equate every invariant with dropping all sessions. For active sessions, policy may require closing when recording is lost, or allow continuing with durable local recording for a bounded interval. What matters is pre-approved behavior, explicit bounds, and proof via testing.

### 3.3. States That Must Be Inventoried

List states potentially in flight when failure strikes: pending approvals, issued approvals, active JIT grants, expired grants, revoked tokens, workload leases, checked-out credentials, rotation jobs, active sessions, unshipped recordings, and audit queues not yet confirmed durably persisted.

Each state needs a source of truth and a resolution rule. For example, grant expiration comes from original grant records, never standby node boot time; rotation status relies not just on a worker's success message, but also on reconciling actual authentication capability at the target.

## 4. Turning Recovery Requirements into Measurable Criteria

### 4.1. Measure from Real Behavior, Not Just Dashboards

Define a representative privileged transaction, for example:

> An authenticated test account with valid approval requests an SSH session to a lab host, runs a permitted read-only command, receives output, and finds the corresponding audit record.

If the module includes service accounts, add a workload transaction: the workload obtains a lease or credential via the connector per policy, uses it to authenticate to the lab resource, and leaves correlated evidence. Do not measure workload recovery by logging into the admin UI successfully.

Run negative probes concurrently: unauthorized users, revoked tokens, expired grants, out-of-scope target machines, and commands outside JEA sets. Negative probes must be evaluated by authorization decisions or actual effects; HTTP status alone is insufficient if transport errors mask a bypass path.

### 4.2. Timing Milestones

| Milestone | Meaning |
|---|---|
| `t_fault` | Failure confirmed to have impacted the target component |
| `t_detect` | System detects and emits an observable failure signal |
| `t_decide` | Failover mechanism locks in new role assignment per design |
| `t_first_ok` | First valid privileged transaction completes post-fault |
| `t_stable` | Start of observation window where service meets continuous stability criteria |
| `t_evidence` | In-scope evidence fully reconciled |

Detection latency is `t_detect - t_fault`. Time to first success is `t_first_ok - t_fault`. Observed stable recovery time is `t_stable - t_fault`. Never conflate these numbers in reports.

The organization must agree on which metric evaluates RTO per workflow. A test may define RTO ending when transactions stabilize, with evidence reconciliation as a separate gate. If audit retrievability is part of the transaction definition, declare that upfront.

Periodic probes introduce observation uncertainty. With a 5-second interval, true recovery could be earlier than when the probe recorded it. Record probe interval, timeout, retries, and clock source; never report millisecond precision unsupported by the measurement. Use a monotonic clock for probe durations where possible while storing UTC to correlate events across machines.

### 4.3. RPO by Data Class

Target RPO describes acceptable data loss over time or per organizational convention. In tests, measure observed data loss for each state class rather than taking a single database replication lag number to represent everything.

For instance, check whether requests acknowledged prior to failure still exist post-failover; whether revoked grants get resurrected by a standby from an old replica; whether durably acknowledged recording segments remain retrievable. For requests that received no acknowledgment before disconnect, outcomes may be unknown—requiring lookup and reconciliation rather than assuming failure and retrying blindly.

Never allow losing an approval or audit event merely because general database RPO exceeds zero. Tolerances for credentials, privileges, and evidence must be set separately by owners. Rolled-back security data can create improper access even when the lost record count is tiny.

### 4.4. Example Lab Criteria

The thresholds below are illustrative numbers only, not universal PAM standards:

| Scope | Illustrative Criterion |
|---|---|
| Valid new sessions | Stable recovery within 90 seconds from `t_fault` |
| Stability window | 10 minutes with probes every 5 seconds, zero transaction failures in window |
| Unauthorized access | Zero accepted operations or out-of-policy effects |
| Expired/revoked grants | Unusable for opening new sessions past policy effective time |
| Confirmed-complete rotation | Vault and target machine consistent on active version |
| Audit/recording | All committed in-scope events reconciled; any gaps detected |
| Active sessions | Behavior matches chosen policy for failed broker and recording paths |

If new sessions recover in 40 seconds yet a revoked token works on the standby node, the security gate FAILS. If all unauthorized access stays blocked per policy yet recovery takes 5 minutes, security may PASS while availability FAILS. Overall conclusion PASSES only when every mandatory gate passes.

## 5. Preparing Before Injecting Faults

### 5.1. Starting Conditions

Pick a lab or authorized test environment with synthetic targets and data. Clearly identify the owner, fault-injection coordinator, service monitor, and stop-authority holder. For environments with real users, scope and test windows must be approved via change management.

Confirm HA configuration is supported, replication is healthy, dependencies are reachable, and no active incidents are underway. Record versions, relevant policy configs, topology, entrypoints, and replication status. Never change policies, software versions, and network topology simultaneously and attribute everything to failover.

Maintain an emergency admin path independent of the component under test. This path must be controlled, audited, and not become the test's default path. If break-glass is needed to rescue the lab, record it as a separate intervention; do not count it toward automated failover capability.

### 5.2. Purposeful Test Dataset

Create these objects via valid environment workflows:

| Object | Prepared State | Purpose |
|---|---|---|
| `admin-allow` | Approved for exact lab machine | Verify valid access recovery |
| `admin-deny` | No access to lab machine | Detect privilege expansion during failover |
| `grant-expire` | Expires during failover | Verify standby node does not silently renew |
| `token-revoked` | Revoked before fault with evidence | Detect stale caches or privilege replicas |
| `svc-lab` | Workload with scoped lease | Test non-interactive access path |
| `acct-rotate-lab` | Dedicated target account for rotation | Reconcile mid-flight credential changes |
| `session-lab` | Active session, read-only command | Observe broker and recording paths |

Never record secret values in report datasets. Use system-provided IDs, versions, or generation labels. If a credential version needs verification, run it inside a controlled test tool returning only authentication pass/fail; never print credentials to consoles.

### 5.3. Baseline and Independent Observation

Run positive and negative probes prior to the fault. If positive probes fail or negative probes leak privileges at baseline, stop and fix test conditions. Failover cannot explain pre-existing bugs.

Probes should sit outside PAM nodes and outside the injected fault domain. If stopping `pam-a` also kills the probe host, you lose outage duration evidence. Check health of the probing setup itself; separate target errors, probe network errors, and PAM errors.

Attach `run_id`, `scenario_id`, `request_id`, `session_id`, and `job_id` to evidence where supported. Never assume one ID auto-propagates across all components. If distinct IDs must be joined, document mapping rules and correlation confidence.

## 6. Designing the Fault Matrix by Access Path

Do not inject all faults in one run. Start with one clear fault, verify, restore baseline, then advance to the next scenario. Combined faults should be tested only with specific goals, as they complicate root-cause isolation.

| Scenario | Conceptual Fault Injection | What Must Be Observed |
|---|---|---|
| Loss of serving node process | Abruptly stop process using lab tools | Failure detection, routing shift, transaction recovery |
| Loss of serving node host | Isolate or halt lab host | Difference from graceful drain; hanging connections |
| Node alive yet loses network path | Block identified network flows | Health does not fool routing; bounded timeouts |
| Partition between stateful components | Cut communication within lab scope | Quorum/fencing decision; no unauthorized writer |
| Storage or state store failure | Inject test-supported error | Never acknowledge writes before durability conditions met |
| Loss of one connector | Disconnect connector or its path | Workloads/sessions reroute cleanly; no infinite stale secret use |
| Loss of session broker | Kill broker holding active sessions | Fate of old sessions, new sessions, recording, alerts |
| Loss of IdP/MFA | Isolate dependency in lab | Rules for new auth, valid tokens, break-glass match design |
| Loss of log sink/recording storage | Cut evidence delivery path | Buffers, limits, continue-or-block policy, log recovery |
| Entrypoint failure | Switch lab endpoint or load balancer | DNS/caches/client pools do not distort recovery timing |

For each scenario, specify fault type: total loss, one-way loss, latency, timeout, or bad responses. Two-way packet loss does not replace testing asymmetric one-way network paths. Graceful shutdown also fails to simulate power loss or storage write failures.

### Partitions Require Different Conclusions than Simple Node Loss

When two sides cannot communicate, each side may still receive requests from a subset of clients. The goal is not forcing both sides to serve at any cost. Verify which side continues under consistency rules and which side is blocked from writing or fenced.

A proper role-assignment mechanism may intentionally reject requests on the non-eligible side. In scenarios designed to lose quorum, halting new privilege grants may be the expected safe behavior. Reports must separate correct design behavior from whether the design meets business availability targets.

Never manually promote a standby node solely because the old node fails ping checks. If the old node can still write to targets or state stores, manual promotion can create competing rotation or privilege-granting streams.

## 7. Procedure for a Single Failover Test Run

### Step 1 — Lock In Scenario Contract

Document the fault to inject, scope, how fault impact is confirmed, expected behavior per session and state type, PASS/FAIL criteria, max wait time, stop conditions, and recovery workflow. Specify mandatory evidence; missing evidence must never be inferred as PASS.

Example descriptive manifest (not a PAM product configuration or runnable command):

```yaml
run_id: pam-failover-lab-017
scenario_id: active-node-loss
scope: isolated-lab
fault_target: pam-a
fault_type: abrupt-process-loss
entrypoint: stable-lab-endpoint
probes:
  allowed_new_session:
    interval_seconds: 5
    timeout_seconds: 8
  denied_new_session:
    interval_seconds: 5
  workload_lease:
    interval_seconds: 5
acceptance:
  stable_recovery_limit_seconds: 90
  stable_window_seconds: 600
  unauthorized_successes: 0
  writer_conflicts: 0
  evidence_reconciliation: required
existing_session_policy: terminate-if-required-recording-unavailable
stop_conditions:
  - unauthorized-action-observed
  - credential-state-ambiguous-beyond-approved-limit
  - evidence-loss-exceeds-approved-policy
```

Timeouts should be chosen to avoid generating uncontrolled overlapping request storms. If timeout exceeds interval, define whether concurrent probes are allowed. Cap concurrency so the measurement harness does not accidentally turn into a load test.

### Step 2 — Generate Pre-Fault Activity

Open an active session; submit a pending-approval request; keep a near-expiry grant; prepare a workload fetching leases; run steady probes. If the scenario involves rotation, pinpoint which phase will be interrupted and how that phase is observed.

Record baseline IDs and states. A request ACKed before the fault must be distinguished from a request whose server-side processing is unknown to the client. Missing this distinction easily produces false conclusions about data loss or duplicate processing.

### Step 3 — Inject Fault and Confirm Impact

The coordinator performs the exact named action. Record `t_fault` when evidence confirms the fault actually took effect, not just when an operator pressed a button. Keep probing through the normal entrypoint; never switch mid-test to the standby's IP and claim transparent recovery.

Monitor the old node, replacement node, writer/leader, routing, and dependencies. Perform only planned observations or actions; any unplanned intervention must be documented with timestamps. If intervention is needed to protect systems, safely abort the scenario and classify the run honestly.

### Step 4 — Verify Within the Transition Window

Observe valid transactions and negative probes simultaneously. Check whether expired grants are denied, revoked tokens remain blocked, JEA preserves command limits, and workloads keep exact scope. Distinguish policy denials from requests failing to reach the system.

Check active sessions against chosen expectations. An open TCP socket does not prove the session remains monitored; execute a read-only operation, inspect recordings or terminal events, and verify session status at the broker. If the session dropped, record reason, timestamp, and how a new session opens under normal workflow.

### Step 5 — Lock In Stable Recovery

After the first success, keep observing for the full stability window. Evaluate latency, timeouts, error rate, load limits, and audit emission. Never stop testing at the first successful login.

An endpoint can return briefly and fail again due to caches, client pools, or backlog queues. When the stability window is breached, restart timing per agreed definitions; never discard mid-window failures to polish RTO.

### Step 6 — Reconcile and Restore Baseline

Reconcile requests, approvals, grants, rotations, leases, sessions, and evidence. Then restore the failed component per runbook, verify synchronization, and decide whether to fail back or remain on the current serving node. Clean up test objects and confirm baseline before starting the next scenario.

## 8. Testing the Most Error-Prone States

### 8.1. Rotation Interrupted Mid-Flight

A credential change may span multiple phases: picking a new version, changing on target machine, verifying, updating vault state, and writing audits. Exact order depends on the product; never assume an atomic transaction spanning vault and target machine.

Inject faults at observable checkpoints of the supported flow:

| Breakpoint | Risk to Test | Required Outcome |
|---|---|---|
| Before target machine change | Job retried uncontrollably | Clear resume/cancel decision; no competing writers |
| After target change, before client receives outcome | Client retry causes a second change | State lookup and reconciliation before further impactful actions |
| After verification, before completion state reaches standby | Standby serves old version | Identify exact active credential or block use until resolved |
| After completion ACKed | Rollback to old data | Durable commitment and auth capability preserved per contract |

Use stable operation IDs or deduplication mechanisms where supported. A client timeout only says the client does not know the outcome; it does not prove the target did not change credentials. Bounded retries with reconciliation are part of testing, not a way to hide defects.

Test credentials on lab accounts only within permitted test limits. If policy allows multiple keys or versions during an overlap window, verify within that window; do not assume every system permits only one active secret. Conversely, if design requires invalidating old credentials, test to prove it. Succeeding with the new version does not prove the old version expired.

### 8.2. Approvals, JIT, and Revocation

Prepare requests in pending, recently approved, expired, and revoked states. Post-failover, check approvers, target accounts, justification, duration, and scope. Do not merely count request rows remaining in the UI.

Verify a grant expiring during failover does not reset its TTL from standby startup time. For revocations, note when decisions take effect and designed propagation limits. If design cannot guarantee permission updates during a partition, testing must prove the chosen fallback branch—such as blocking new sessions when policy freshness is untrustworthy.

Whether JIT expiration terminates active sessions or only bans new sessions is a policy decision. Separate these two assertions, state conditions clearly, and test both when in scope. Never impose one uniform behavior across all PAMs.

### 8.3. Workloads, Leases, and Caches

An application can hold credentials in memory or connection pools. Post-failover, successfully fetching a new lease does not prove existing connections switched identities. Tests must record TTLs, refresh strategies, overlap intervals, and refresh failure behavior.

Test valid leases, expired leases, and revoked leases. If connectors cache data, test cache eligibility conditions, time bounds, and scope. Caches must never turn a lost PAM connection into indefinite privileged access.

Measure workload retry impact: concurrent request counts, backoff, jitter if present, timeouts, and circuit-breaker thresholds. A thundering herd of workloads retrying right after failover can overload the new node; that is a separate load scenario requiring planning rather than mixing accidentally into basic node-loss tests.

### 8.4. Sessions and Recording

Separate new sessions from active sessions. Brokered sessions may drop when the broker dies, even if the control plane recovered. Sessions with other persistence mechanisms may survive, yet monitoring, revocation, and evidence still require verification.

If recordings buffer locally, test buffer-full or prolonged-undeliverable scenarios per lab-supported mechanisms. If policy requires dropping sessions when recording cannot be assured, confirm the session genuinely cannot run further operations past enforcement time; a "disconnected" UI label is insufficient.

A recording split into two segments may be valid if both link via session ID and show the interruption gap clearly. Never splice content to hide a missing gap. Reports must distinguish continuous continuation, continuation with gaps, and termination followed by a new session.

## 9. Testing Auditing as a Separate Data Pipeline

List expected events: authentication, MFA if applicable, requests, approvals/rejections, grant issuance/revocation, checkouts or lease grants, rotations, session open/close, node role changes, fault detection, and admin interventions. For each type, name the emitting source and where durable persistence is proven.

Do not assume a global sequence number across all components. Use per-source sequences if available, combined with IDs and causal order. Clock skew can make timestamps look out of order; document clock offsets and never reorder events just to make a pretty timeline.

After log paths recover, check whether backlogs ship completely, whether retries create duplicates, whether per-source sequence gaps exist, and whether analytics deduplicates while preserving original evidence. Distinguish "queued", "received", "durably stored", and "searchable"—these can be different timestamps.

A minimal reconciliation table may look like:

| Correlation ID | Activity Observed at Probe | Decision at PAM | Target/Recording Evidence | Conclusion |
|---|---|---|---|---|
| `req-101` | Valid session opened cleanly | Allow under right grant | Test command and recording segment present | Match |
| `req-102` | Revoked token blocked | Deny due to revocation | No corresponding target session | Match |
| `rot-031` | Client timeout | Initially unknown state | Target changed, subsequently reconciled | Document resolution flow |
| `req-103` | Session opened cleanly | Allow decision present | Mandatory recording missing | Fail evidence gate |

Reports use only sanitized IDs and outcomes. Specify read permissions, storage location, and retention per environment processes; raw recordings can contain sensitive info even if credentials were not logged directly.

## 10. Example Reading of a Test Outcome

Suppose the lab sets stable recovery limit at 90 seconds, probes every 5 seconds, and a 10-minute stability window. One run yields these illustrative milestones:

| Relative Time | Observation |
|---|---|
| 0 s | Abrupt process loss on `pam-a` confirmed |
| 7 s | System logs failure alert |
| 19 s | Role mechanism marks replacement node eligible to serve |
| 25 s | First new session completes via normal entrypoint |
| 30 s | One valid probe times out |
| 35 s | 10-minute window starts where all valid transactions pass criteria |
| 635 s | Window ends; zero unauthorized effects in negative probes |
| 700 s | Evidence and rotation state reconciliation finishes |

Measured results are 7-second detection latency, first success at 25 seconds, and observed stable recovery at 35 seconds. The 35-second mark is confirmed only after observing through second 635. Never report 25 seconds as stable recovery because a failure occurred at second 30.

Suppose a grant expiring at second 20 was probed at second 25 and denied, JEA kept exact scope, workloads fetched properly scoped new leases, the mid-flight rotation completed exactly once, and all mandatory evidence matched. Then conclude PASS for the tested scenario and config.

If a session using a revoked token still opened at second 15, the security gate FAILS even though recovery took only 35 seconds. If an ACKed session-open event cannot be found past the reconciliation deadline, the evidence gate FAILS or lacks sufficient evidence per contract. Never treat missing events as "no problem because users could still work".

A single PASS proves only the executed scope: exact fault type, config, load, version, and dataset. Concluding on full site loss, asymmetric partitions, or high load requires running corresponding scenarios.

## 11. Failback Is a Separate Test Step

An old node returning may carry stale permission caches, rotation data, or old audit queues. Putting it straight back into routing can reintroduce bugs after failover stabilized.

Before failback, verify the old node can rejoin per supported workflow, meets sync prerequisites, holds current policy, has necessary decryption keys, and will not resume stale jobs improperly. Reconcile audit and recording backlogs by ID; never wipe them simply because the new node was already serving.

If design uses fencing, clearing fencing must follow exact rejoin order. Never reopen write paths for the old node before knowing what role it lost or regained. For interrupted rotation jobs, prove the old node does not rerun jobs from stale checkpoints on startup.

After switching back, rerun positive probes, negative probes, leases, expired grants, and evidence queries. Separate failback disruption metrics from failover metrics. If operations have no need to switch back to the original node, staying on the current node is valid per plan; clearly report failback as untested rather than assuming it passes.

## 12. Stop Conditions and Handling Non-Passing Results

Halt fault injection upon spotting unauthorized access, competing-writer risk, credential states indeterminate beyond allowed bounds, evidence loss exceeding policy, fault leakage outside the lab, or loss of recovery admin paths. Stop conditions must tie to concrete actions, not merely checklist warnings.

When stopping, record timestamp and decision-maker, halt further injections, preserve necessary evidence, and recover per runbook. Never blindly shut down components in bulk if doing so could destroy data needed for reconciliation. If split-writer behavior is suspected, prioritize enforcing write control per defined recovery design.

Mark outcomes FAIL, ABORTED, or INCONCLUSIVE per cause. `INCONCLUSIVE` fits broken harnesses or missing mandatory evidence; it is not a conditional PASS. For product or config bugs, record hypotheses, evidence, remediation changes, and retest scope. A subsequent passing rerun should retain links to the prior failed run to preserve history.

Never alter thresholds, policies, or measured data after seeing results just to flip FAIL to PASS. If requirements genuinely need adjustment, issue a new plan version and retest under the new conditions.

## 13. Common Testing Mistakes

| Mistake | Why Conclusions Mislead | Improvement |
|---|---|---|
| Only pinging node or checking HTTP 200 | Does not traverse real privileged paths | Use transactions to target machines and reconcile audits |
| Only testing graceful maintenance drain | Misses mid-flight states during abrupt loss | Include dedicated abrupt-loss scenarios |
| Manually switching endpoints mid-test | Masks routing and client cache issues | Keep standard entrypoint; log all interventions |
| Running only authorized users | Misses privilege expansion | Test denied accounts, expired grants, revoked tokens |
| Assuming sessions must survive at all costs | May bypass recording or revocation | Lock in session behavior per policy pre-test |
| Retrying rotation on client timeout | Can mutate target machine twice | Query operation and reconcile unknown states |
| Measuring RTO from alert time | Ignores undetected outage time | Measure from confirmed-effective fault |
| Stopping at first success | Misses flapping and backlogs | Observe full stability window |
| Skipping old node return | Misses stale caches, jobs, and data | Add separate rejoin and failback gates |
| Calling every dependency failure a PAM node bug | Loses root-cause isolation | Document fault boundaries and use independent evidence |

## 14. Practical Exercise: Building a Failover Evidence Package

In the lab, pick abrupt loss of one serving node. Prepare an active session, a pending-approval request, a grant expiring inside the test window, a revoked token, and a workload holding a lease. Include rotation in the same run only if you can observe and recover its state; otherwise, split it into a separate scenario.

Document expected behavior for each object upfront. Choose an end-to-end success transaction, recovery threshold, stability window, stop conditions, evidence reconciliation deadline, and recovery owner. Verify baseline before injecting the fault.

After the run, produce a report containing:

1. **Identifiers and scope:** run ID, topology, versions, fault domain, relevant configs, and conclusion limits.
2. **Plan and actual conditions:** planned fault, actual fault impact, probe load, concurrency, and any interventions.
3. **Timeline:** measured milestones, time-collection method, uncertainty, and recovery metrics.
4. **Result matrix:** new sessions, old sessions, JIT/JEA, revocation, workloads, credentials, writers, and evidence.
5. **Reconciliation:** request/session/job IDs, before/after states, target evidence, and how indeterminate cases resolved.
6. **Recovery and conclusion:** whether failback was tested, post-test baseline, cleaned-up test objects, PASS/FAIL gates, and remediation work.

Reports contain no secrets or raw tokens. For each conclusion, reference the corresponding artifact in the lab evidence store via permitted ID or path. If an item is out of scope, mark `NOT_TESTED` with justification; never leave blank cells that readers might interpret as PASS.

### Self-Check Questions

- Why does logging into the standby node successfully not prove PAM recovered?
- Could a rotation request that timed out on the client have already modified the target machine? What evidence decides the next step?
- If losing quorum causes the system to block new sessions, which criterion evaluates security and which evaluates availability?
- How do you detect a standby node honoring an expired grant still sitting in cache?
- If a session stays active yet recording is missing, what conditions decide whether to continue, drop the session, or mark FAIL?
- Why do a stability window and an evidence reconciliation gate provide different information?
- What conditions must an old node pass before resuming as writer or receiving traffic?

A solid failover test plan clarifies what may continue, what must be blocked, and which evidence proves each decision. PAM resilience is meaningful only when authorized users and workloads regain exact required privileges while credentials, privilege boundaries, and audit trails remain controlled throughout the transition.
