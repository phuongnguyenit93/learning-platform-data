# Testing Session Termination

## 1. Objectives and Scope

In a Privileged Access Management (PAM) system, **session termination** is ending an access session so that it can no longer execute privileged operations within the committed scope. Causes may include proactive termination by an administrator, an incident response request, timeout expiration, policy violation, or permission revocation.

Session termination testing must answer a specific question: **after a termination request, what can the user still do, on which resources, and for how long?** The UI displaying "Terminated" is only one signal. Conclusions must rely on actual behavior at the enforcement point and cross-verifiable evidence.

This lesson belongs to the Testing chapter of the privileged access control module for administrative accounts, service accounts, and sensitive infrastructure. The focus is designing tests for PAM sessions connected to least privilege, JIT/JEA, vaults, credentials, and retaining evidence for auditing and incident response.

After this lesson, learners will be able to:

- Distinguish session termination from logout, account lockout, permission revocation, and credential rotation.
- Accurately identify the components responsible for enforcing session termination.
- Design functional, authorization, timing, network failure, and concurrency test cases.
- Prove an old session is disabled using safe verification operations.
- Assess in-flight work on target systems, reconnection capability, and related sessions.
- Produce reports with clear timestamps, observed outcomes, and scope limitations.

## 2. Where Must "Session Termination" Be Defined?

A PAM session typically traverses multiple layers:

```text
User
   |
   v
Access portal / client
   |
   v
PAM controller -- policy decision / terminate request
   |
   v
Proxy or gateway -- transport channel and session cutoff point
   |
   v
Target resource -- SSH, RDP, database, network device, application
   |
   +--> shell, processes, transactions, or already-launched tasks

Evidence may appear at each layer and at log collection systems.
```

Closing a browser window affects only the user side. Cutting a TCP connection may interrupt the transport channel without guaranteeing every process on the target stopped. Revoking JIT may prevent new sessions without affecting sessions issued earlier. Therefore, before writing tests, document the enforcement contract for the session type under test.

For example, a contract for an SSH session via proxy might state:

> Once a termination request is accepted, the proxy stops forwarding interactive data for that exact session within the specified deadline; the target closes the corresponding login session if that capability is deployed. Background tasks are handled under a separate policy, not inferred from PAM portal status.

For RDP, explicitly clarify whether the action is **disconnect** or **logoff**. Disconnect can leave the desktop and running applications intact. Logoff aims to end the login session, yet target-side verification is still needed. Never use these two terms interchangeably in acceptance criteria.

### 2.1. Non-Equivalent States

| Action or Signal | What It Can Prove | Insufficient to Prove |
|---|---|---|
| User closes client | Client is no longer open at that moment | Server-side session has ended |
| PAM accepts terminate request | Request entered processing flow | Enforcement point applied it |
| Proxy closes channel | Observed channel was cut | Background processes or independent channels stopped |
| Account locked | An auth mechanism may reject new logins | All previously authenticated sessions were destroyed |
| Role/JIT revoked | Permissions or grant preconditions changed | Old sessions/tokens instantly lost validity |
| Password or secret changed | New credential set per verification | Issued credentials or old sessions were invalidated |
| Target confirms login session ended | Specific login session no longer exists on target | All spawned tasks, tokens, or connections disappeared |

Test results must stay within the scope of the evidence. Testing only SSH via proxy does not prove all user privileges across the entire infrastructure were revoked.

## 3. Building an Acceptance Contract Before Execution

A useful test case must state **trigger, object, expected behavior, deadline, and evidence**. Do not use UI status as the sole criterion.

The illustrative example below uses numbers assumed by a test team for a lab, not a universal standard across all PAM products:

| Attribute | Illustrative Contract |
|---|---|
| Object | One SSH session via gateway, identified by session ID and target session |
| Trigger | Authorized operator proactively terminates |
| Scope | Only selected session; other sessions continue operating |
| Channel cutoff deadline | No more than 5 seconds from system accepting request |
| After cutoff | Cannot execute new privileged marker via old session |
| Reconnection | Cannot restore old session via reconnect or resume |
| New session | Governed by current access policy; evaluated separately |
| Target processes | Checked per declared policy for that process type |
| Evidence | Actor, reason, session ID, target, timestamps, and execution outcome |
| Unrelated sessions | Not terminated or altered out of scope |

If business requirements measure from when the operator clicks the button, include request transmission time and system acceptance time. Never shift the start point to API response time just to make metrics look better.

In distributed environments, a caller timeout does not mean the operation failed. The request may have been processed even if the response was lost. Tests need a way to query status by session ID and request ID rather than blasting uncontrolled retries.

## 4. Timestamps to Collect

Use these milestones:

- **T0:** test runner sends terminate request.
- **T1:** system receives or accepts request per API contract.
- **T2:** enforcement point applies cutoff or closes session.
- **T3:** verification probe confirms old session can no longer execute operations.
- **T4:** completion event appears at evidence collection point.

From there, distinguish:

```text
Acceptance latency          = T1 - T0
Enforcement latency         = T2 - T1
Observed confirmation delay = T3 - T1
Evidence collection delay   = T4 - T2
```

T2 is not always directly observable. When relying only on periodic probes, report a bounded interval instead of equating T2 with a late-arriving log timestamp.

For example: last successful probe at second 2.0; first denied probe at second 2.5; all subsequent probes denied. Observations indicate the transition occurred within that interval, provided probes did not fail for unrelated reasons. Do not claim the system terminated at "exactly 2.5 seconds".

Measurement principles:

1. Use a monotonic clock to measure intervals within the same test process.
2. Use UTC timestamps and correlation IDs to join events across machines.
3. Record clock skew when comparing timestamps across systems.
4. Distinguish when an event occurred from when the collector received the log.
5. Never treat missing logs in the first few seconds as proof the session is still active.
6. For threshold tests, choose a probe interval small enough relative to the threshold and state resolution.

If timing evaluation conditions cannot be proven, mark the timing criterion **INCONCLUSIVE** rather than flipping it to PASS.

## 5. Preparing the Lab and Test Data

### 5.1. Minimum Components

Prepare an authorized test environment containing:

- One operator account with properly scoped termination rights.
- One view-only account for testing operation denial.
- One user opening the session under test.
- Another test account to establish a control session.
- One or two target resources containing synthetic data.
- Collection channels for PAM events, gateway logs, and target logs.
- Ability to identify target sessions via substantiated attributes, not merely login names.
- Mechanism to restore lab access and clean up test data after completion.

Distinguish the termination requester, session owner, and target login identity. These three roles can differ, especially when PAM connects to targets using a managed shared account.

### 5.2. Markers Proving Execution Capability

Pick a harmless action sufficient to prove execution rights on the test resource. For example: writing a nonce-bearing marker to a lab directory writable only by the test account, or executing a read query against a synthetic table.

Markers should have these properties:

- Contain the test run ID and sequence number to avoid confusion with stale results.
- Contain no passwords, private keys, tokens, or real data.
- Be independently verifiable at the target.
- Run at low frequency with bounded duration and attempt counts.
- Never alter permissions, delete data, or impact services.

If using a privileged marker, grant that privilege only on minimal lab resources. Reading public info may prove the channel works without proving privileged execution capability; state accurately what is being tested.

### 5.3. Distinguishing Buffered Data from Fresh Execution

A terminal may keep printing buffered output after the channel closes. Conversely, a client may look disconnected while a task on the target keeps running.

Use a fresh nonce generated after the evaluation boundary, then verify traces on the target to distinguish:

- Stale output rendered late.
- Commands sent before termination that finished afterward.
- New commands accepted after the required cutoff point.
- Pre-existing independent tasks.

Never use a standalone terminal screenshot to draw conclusions about execution ordering.

## 6. Baseline Test Case: Proactively Terminating One Specific Session

### 6.1. Entry Conditions

Create two distinct sessions, A and B, through the same PAM system. A is the session to be terminated; B is the control session. Ideally, both have distinct target identifiers distinguishable even if sharing the same technical account.

Before running, confirm:

- Both A and B are active and can execute baseline markers.
- The operator account has permission to terminate A.
- The evidence collector is operating.
- No idle timeout or expiry policy is about to hit A/B within the test window.
- The test does not depend on a single administrative connection that might be accidentally terminated.

### 6.2. Sequence

1. Record test run ID, session IDs A/B, target, protocol type, and active policy.
2. Execute pre-termination markers through A and B; verify on target.
3. Issue terminate request for A with reason and request ID; record T0.
4. Save response, distinguishing accepted from completed status; record T1 if available.
5. Monitor A's status at PAM, gateway, and target per declared observability.
6. Use bounded probes to test session A within the allowed enforcement window.
7. After the deadline, attempt a new operation over session A; outcome must match contract.
8. Attempt to reconnect/resume session A using supported client mechanisms.
9. Confirm session B still executes markers and was not altered out of scope.
10. Correlate events, inspect tasks spawned from A, then clean up lab resources.

### 6.3. PASS Criteria

The baseline case PASSES only when all mandatory criteria have evidence:

- Exact session A terminated within deadline.
- Session A cannot execute new operations past deadline.
- Session A privileges cannot be restored via out-of-policy resume.
- Session B was not mistakenly terminated.
- Actor, reason, object, and outcome are traceable.
- Residual work on the target was handled per declared policy.

If session A closed but B also dropped because the system matched by account name instead of session ID, the test must FAIL on impact scope.

## 7. Designing the Test Matrix

A good matrix covers risk dimensions; you need not run every combination if many are equivalent. Select combinations based on actual architecture and deployment scope.

| Dimension | Scenarios | Required Observations |
|---|---|---|
| Protocol | SSH, RDP, database, web admin via PAM | Session closure method and evidence per protocol |
| Cause | Proactive, timeout, policy violation | Correct trigger and contract-compliant outcome |
| Scope | One session, all sessions of one user, one target | Affected session set accurately scoped |
| Identity | Personal, PAM-managed technical account, vendor | Link human user to session and target identity |
| Connectivity | Stable, high latency, lost response, partition | Never report complete without substantiation |
| Lifecycle | Newly created, long-running, reconnecting | No out-of-policy privilege restoration window |
| HA | Session on another node, failover, node loss | Terminate command reaches the right enforcement point |
| Workloads | Interactive shell, background process, transactions | Target task behavior matches policy |
| Evidence | Slow collector, temporary disconnect, unclosed recording | Traceable without false conclusions from delayed logs |

### 7.1. Minimum Functional and Authorization Cases

| ID | Action | Expected Result |
|---|---|---|
| ST-01 | Authorized user terminates an active session | Exact session terminated within deadline |
| ST-02 | View-only user submits terminate request | Denied; session unchanged; event logged per policy |
| ST-03 | Operator terminates session outside admin scope | Denied server-side |
| ST-04 | Repeat request for already-ended session | No new effects beyond contract |
| ST-05 | Submit non-existent session ID | Design-compliant response, no impact on other sessions |
| ST-06 | Two sessions sharing one target account | Exact selected session terminated |
| ST-07 | Old session ID after opening a new session | New session not mistakenly terminated |
| ST-08 | Client attempts to resume newly terminated session | Old session not restored outside policy |
| ST-09 | New session requested after termination | Decision based on current permissions/policy |
| ST-10 | Missing required termination reason or audit context | Handled per contract, no half-baked state |

For ST-03, also test the API or actual invocation path supported by the environment. A hidden terminate button in the UI does not prove server-side authorization enforcement.

Responses for non-existent session IDs may vary across designs. Verify against the access contract and minimize session information leakage rather than forcing every system to return the same error code.

## 8. Session Termination and JIT/JEA Privileges

Termination acts on a session; JIT revocation or JEA changes act on privilege preconditions or allowed operation sets. The two flows often coordinate, yet are not automatically equivalent.

Examine four independent questions:

1. Does an existing session keep running after JIT permission expires?
2. Can a new session be granted after expiration?
3. Can an existing session execute an operation just removed from JEA policy?
4. Is there an active termination mechanism when immediate revocation enforcement is required?

For example: a JIT window permits maintenance until 14:00. Policy may require blocking new sessions at 14:00 and terminating all related active sessions. Another system might allow sessions to live until their own session TTL. Tests must follow approved policy; if business requires immediate revocation yet the system only blocks new logins, report that gap.

When testing mid-session JEA updates, pick lab operations representing both the removed permission and a still-permitted permission. If session termination is required for the new policy to take effect, measure both policy uptake time and session cutoff time.

Do not assume every token, certificate, or database session can be revoked immediately. If privileges persist outside the PAM session, explicitly document which enforcement layer owns them and where separate tests are required.

## 9. Testing What Keeps Running on the Target

### 9.1. Background Processes and Detached Tasks

A shell can spawn a task that survives connection closure. For defensive testing, use only a short-lived lab task sending a heartbeat into a synthetic area.

Sequence:

1. Start the test task via a method permitted by test scope.
2. Record process or job ID along with creation time.
3. Terminate the PAM session per baseline case.
4. Observe heartbeat and job status from an independent lab admin channel.
5. Compare against policy: task allowed to finish, stopped, or requires follow-up response.
6. Stop and clean up the test task using prepared mechanisms.

A continuing heartbeat proves the task is still alive. It does not by itself prove the interactive session remains usable; keep these two conclusions separate.

If the contract requires stopping tasks spawned by the session while the mechanism only closes the proxy, tests can expose the gap between requirement and capability. Never fix this by arbitrarily killing all processes of a shared account, as that can impact other workloads.

### 9.2. In-Flight Transactions and Operations

For databases or transactional admin systems, distinguish:

- Requests accepted before termination.
- New requests after cutoff.
- Uncommitted transactions.
- Operations already committed or having side effects on other systems.

Closing a connection is not a universal undo operation. Committed changes or requests already dispatched to downstream systems may persist.

Test cases should use reconcilable synthetic data, clearly state the tested environment's commit/rollback policy, and confirm final target state. Never infer rollback merely from client disconnect.

### 9.3. Secondary Channels and Independent Connections

A session may open sub-channels or related connections within supported architecture scope. Tests must inventory which channels fall under the termination contract:

- Shell, file transfer, or forwarding channels if enabled in the lab.
- Multiple tabs or windows of the same logical session.
- Secondary database connections opened by the client.
- Target application login sessions created via SSO.

Test only features enabled and configured for the environment. Direct connections outside PAM represent a separate access-coverage control; they cannot be claimed tested simply because a proxy session terminated successfully.

## 10. Network Failures, Node Crashes, and Indeterminate Handling

### 10.1. Lost Response After Sending Request

Scenario: the test runner sends terminate and times out waiting for a response.

Verify:

- Did the system receive the request?
- Was the session actually blocked?
- Can outcome be queried by request ID or session ID?
- Do retries preserve exact scope per duplicate-request contract?
- Does evidence distinguish caller timeout from execution failure?

Never prescribe infinite blind retries. Use bounded attempts and total wait limits; if the outcome remains unknown, report INCONCLUSIVE or an appropriate error state.

### 10.2. Controller Loses Contact with Gateway

Simulate a planned, authorized partition in the lab, then issue a terminate request for a session residing on the isolated gateway.

Tests must observe the actual policy: does the session stop due to local lease/TTL, close upon disconnect, continue up to a limit, or use a backup control path? Whatever policy is chosen must be declared upfront.

A "pending" or "failed to enforce" status may accurately reflect truth during disconnect. A "terminated" status while the session still executes commands is a much more critical defect because it misleads incident responders.

If the system has a local TTL, measure remaining validity time and verify behavior around TTL expiry. Never equate "eventually self-expires" with "met termination command deadline".

### 10.3. Node or Gateway Failover

Create a session on one node, send the request from another control path, then test failover in the lab.

Items to verify:

- Does the session ID record point to the executing gateway?
- Does the new node know the session was previously revoked?
- Is the interrupted request queue handled per contract?
- Is session resume denied after node switch?
- Are there "orphaned" sessions on target or proxy?
- Do duplicate events cause reports to miscount terminated sessions?

Conclusions must rely on actual execution rights, not merely state replication metadata.

## 11. Concurrency and Time-Boundary Scenarios

Session termination has several race points between user actions and administrative actions.

### 11.1. Commands In Flight When Termination Arrives

State policy for in-flight operations clearly. One cannot assume an action already accepted by the target will be cancelled simply because terminate arrived later.

Design tests with nonces and timestamps to distinguish pre- and post-boundary commands. If target-side ordering cannot be observed at the needed precision, report that limitation; never claim a bypass window solely from collector log order.

### 11.2. Opening a New Session While Terminating an Old One

If the request is terminating **one session**, a new session may be valid under current policy. If the request is revoking **all access for a user**, a mechanism must block new sessions alongside handling existing ones.

Thus, tests must specify snapshot vs. continuous scope:

- Snapshot: handles the set of sessions existing at one moment.
- Continuous scope: simultaneously blocks new issuance while privilege is revoked.

Conclusions must match the type of operation implemented.

### 11.3. User Logs Out Simultaneously with Admin Termination

The system must reach a consistent final state and preserve the event chain. It need not require only a single event, but must never record that an admin successfully terminated an unrelated session or leave uncontrolled permissions behind.

### 11.4. Two People Submitting Requests Together

Test safety under duplicates or concurrency per contract:

- Never terminate another session by mistake.
- Never resurrect an ended session.
- Responses and audits distinguish each request.
- Final state is explainable.
- If using an anti-duplicate request key, key scope and lifetime match design.

Not every implementation must return the exact same response to the second request; consistency of outcome and evidence matters most.

## 12. Testing Evidence and Recording

A termination report has value when it links **intent → execution → observed outcome**.

### 12.1. Evidence Fields to Inspect

Depending on architecture and policy, the evidence set should identify:

| Category | Content |
|---|---|
| Request | Test run ID, request ID, submission time, reason |
| Principal | Requester, applied role/scope |
| Session | Session ID, owner, target identity, protocol |
| Resource | Target ID, environment, involved gateway/node |
| Decision | Allow or deny termination, reason |
| Execution | Received, in progress, completed, or failed at enforcement point |
| Observation | Probe results, target state, reconnect capability |
| Post-processing | Task state, recording closure, test data cleanup |

Not every field must reside in a single event. Joining across sources is valid if correlation IDs are strong enough and do not rely purely on loose time proximity.

### 12.2. How Is Recording Finalized?

When recording is in scope, check:

- Whether recording prior to termination is accessible per permissions.
- Whether abrupt termination loses the entire recorded content.
- Whether the terminate event links to the right session recording.
- Whether the recording file/object accurately represents complete, error, or incomplete status.
- Whether delay in finalizing recording is mistaken for session termination latency.
- Whether unauthorized users can access the recording after session closure.

If integrity checking or storage protection exists, verify via that mechanism. A self-computed checksum in a report only compares collected copies; it does not prove the source evidence was never tampered with.

### 12.3. Delayed Logs and Evidence Gaps

Test a slow or temporarily disconnected collector in the lab. After recovery, inspect backlog ingestion, ordering, and duplicate events per design.

Separate two criteria:

- The session was terminated within deadline.
- Evidence was collected within defined deadline.

Passing the first criterion does not automatically pass the second. Conversely, late-arriving evidence does not automatically prove session termination was late.

## 13. Test Automation Outline

The snippet below is **pseudocode**, illustrating the test flow rather than a specific product's API. Adapters must be built against real lab interfaces and observation points.

```text
run_id = new_test_run_id()
session_a = open_lab_session(owner="user-a", target="lab-target")
session_b = open_lab_session(owner="user-b", target="lab-target")

assert marker_reaches_target(session_a, fresh_nonce(run_id))
assert marker_reaches_target(session_b, fresh_nonce(run_id))

request_id = fresh_request_id()
t0 = monotonic_now()
receipt = request_termination(session_a.id, request_id, "lab test")
t1 = receipt.accepted_at_in_test_clock

if receipt.outcome_is_unknown:
    reconcile_request(request_id, session_a.id, bounded_deadline)
    # Never treat caller timeout as proof of termination failure or success.

deadline = t1 + enforcement_budget

while monotonic_now() < deadline:
    record_probe(session_a, fresh_nonce(run_id))
    collect_observations()
    wait_within_probe_interval()

for attempt in bounded_post_deadline_attempts:
    nonce = fresh_nonce(run_id)
    result = attempt_marker_through_old_session(session_a, nonce)
    record(result)
    assert independent_target_check(nonce) == "not executed"

assert old_session_resume_is_denied(session_a)
assert marker_reaches_target(session_b, fresh_nonce(run_id))
assert target_artifacts_follow_declared_policy(session_a)
assert audit_evidence_matches(request_id, session_a.id)

finally:
    close_remaining_lab_sessions()
    stop_test_jobs()
    remove_only_test_artifacts(run_id)
```

In implementation, include exception handling and cleanup guaranteed to run even on assertion failures. Never let a failing test leave orphaned sessions or untracked jobs behind.

Notes to avoid false PASSes:

- Network-error probes must be classified separately from enforcement-point denials.
- The adapter must never auto-open a new session replacing session A while probing the old session.
- Marker outcomes must verify nonces at the target, not merely read text returned to the client.
- Wait times and retries must all be bounded.
- Target inspection uses separate lab permissions and must not alter the session under test.
- Probe frequency must be approved for the lab and not generate load that skews results.

You need not automate everything from day one. A manual test with explicit timestamps, nonces, and controls is far better than a script that merely waits for UI status and marks PASS.

## 14. Example Result Analysis

Suppose the lab specifies a 5-second cutoff deadline from T1. One run observes:

| Milestone | Observation |
|---|---|
| T1 + 0.0 s | Terminate A request accepted |
| T1 + 0.7 s | UI shows A ended |
| T1 + 1.0 s | New probe over A still writes marker on target |
| T1 + 2.0 s | Last successful probe over A |
| T1 + 2.5 s | Probe over A fails; nonce does not appear on target |
| T1 + 5.5 s | Post-deadline probe blocked; B still operates |
| T1 + 7.0 s | Collector receives terminate enforcement event |
| Afterward | Reconnect A denied per policy |

Assessment:

- Evidence supports channel A being blocked before the 5-second deadline, provided failed probes were verified for exact cause and observation counts meet the test plan.
- The 0.7-second timestamp in the UI does not accurately represent enforcement time; UI state may reflect the control request prematurely.
- The event received at second 7 does not prove termination took 7 seconds; check origination timestamp and correlation chain.
- One successful test run does not prove every gateway, protocol, or load level meets the same threshold.

If a heartbeat task started before termination keeps running, evaluate it against background-task policy. If policy only closes the interactive channel, note the active task as a known limitation. If policy requires stopping that task, mark that criterion FAIL even though the interactive channel closed on time.

## 15. Common Mistakes

### 15.1. Using Control-Plane State Instead of Enforcement Outcomes

Marking PASS as soon as the API returns accepted or the UI flips state. Fix by adding probes and independent observations at the target or appropriate enforcement point.

### 15.2. Testing from Only One Client Window

The client closing itself does not mean all related channels closed. Identify logical sessions, sub-channels, and resume mechanisms in scope.

### 15.3. Treating Password Changes as Terminating All Sessions

New credentials and authenticated sessions are two distinct objects. Test session termination, old credential rejection, and new session issuance under separate criteria.

### 15.4. Missing a Control Session

A gateway-wide outage can disconnect the test session and create a false PASS. Session B alongside health checks on observation paths detects broader-than-expected impact.

### 15.5. Forgetting Target-Side State

Checking only the proxy while ignoring login sessions, transactions, and background tasks. Test per contract; never claim all activity stopped without evidence.

### 15.6. Using Log Ingestion Timestamps as Enforcement Times

Collectors may lag and clocks may drift. Explicitly state clocks, timestamp types, and measurement resolution.

### 15.7. Merging Observation Errors with Control Failures

Being unable to read logs or losing the lab admin channel cannot prove PAM terminated rightly or wrongly. Use INCONCLUSIVE for unproven parts while preserving evidenced parts.

### 15.8. Cleanup Destroying Evidence or Impacting Other Data

Wiping logs to "clean the lab" can erase analysis grounds. Clean up only artifacts carrying the planned run ID, retain reports and required evidence, and never stop or delete out-of-test resources.

## 16. Result Report Template

```yaml
testCase: ST-01
testRunId: LAB-ST-2026-001
scope:
  protocol: SSH
  target: lab-target-01
  selectedSession: session-a
  controlSession: session-b
  terminationMode: selected-session
contract:
  startEvent: request-accepted
  enforcementBudgetSeconds: 5
  targetJobPolicy: declared-in-lab-plan
observations:
  requestAccepted: true
  lastSuccessfulProbeAfterAcceptanceSeconds: 2.0
  firstVerifiedBlockedProbeAfterAcceptanceSeconds: 2.5
  postDeadlineProbeBlocked: true
  oldSessionResumeDenied: true
  controlSessionUnaffected: true
  targetJobPolicySatisfied: true
evidence:
  correlationId: request-lab-001
  requestEvent: evidence-request-001
  enforcementEvent: evidence-enforce-001
  targetProbeResults: evidence-probes-001
  recordingState: finalized
result: PASS
limitations:
  - Representative only of this run's protocol and gateway combination.
```

IDs and numbers in the template are synthetic data. Real reports need timestamps, access-controlled evidence locations, environment versions/configs needed for reproduction, and the responsible analyst.

If a criterion does not apply, record the reason. If evidence is missing, use a status reflecting actual certainty; never fill in favorable values just to complete a form.

A defect can be described specifically like this:

> API accepted termination of session A at T1 and UI displayed ended after 0.8 seconds. However, a nonce-bearing marker generated and sent over that same session A at T1 + 6 seconds still appeared on the target. The planned deadline is 5 seconds. Control session B operated normally. The criterion to block new operations on A failed.

This description is more useful than "termination was slow" because it binds observation to scope, timestamps, and requirements.

## 17. Practical Exercise and Self-Check Questions

### 17.1. Practical Exercise

In an authorized lab, design and execute these steps:

1. Write a session termination contract for one deployed protocol.
2. Create two sessions A/B and define how to correlate them with the target.
3. Choose a nonce-bearing marker, cutoff deadline, and measurement resolution.
4. Run the terminate A case; verify B and attempt resuming A.
5. Verify a short-lived task launched from A against lab policy.
6. Run a case where an unauthorized user requests termination.
7. If the lab supports it, test losing the request response and performing bounded reconciliation.
8. Submit a report with per-criterion outcomes, evidence, and observation limitations.
9. Close sessions, stop tasks, and clean up test artifacts by run ID.

Deliverables include the acceptance contract, chosen test matrix, timeline, target marker results, and defect reports if any. Do not include credentials or sensitive recording contents in submissions.

### 17.2. Self-Check Questions

**1. Why is the API returning accepted insufficient to prove the session was terminated?**

Because accepted may only confirm the system received the request. The enforcement point still has to block the channel or handle the target session; that process can lag or fail.

**2. If the password changed yet the old session keeps running, is that always a termination defect?**

One cannot conclude from those two facts alone. Check whether a corresponding termination or session-revocation action was triggered and what the contract requires. Changing a credential does not by itself prove a session ended.

**3. After an RDP disconnect, desktop apps keep running—how should this be evaluated?**

Evaluate against the committed action. Disconnect and logoff differ. If the contract requires logoff or stopping specific tasks, verify that requirement at the target.

**4. How do you avoid confusing buffered output with newly executed commands?**

Use a nonce generated at the evaluation boundary, check independent traces at the target, and distinguish commands sent before vs. after the boundary.

**5. Does a termination log arriving at the collector after 10 seconds mean termination took 10 seconds?**

No. Separate enforcement time from log ingestion time, inspect clock skew, and cross-check probe results.

**6. Why is a control session B needed?**

To detect over-broad scope termination and shared outages causing A to drop. Session B prevents false PASS results when the entire gateway fails.

**7. When should INCONCLUSIVE be used?**

When essential evidence for a conclusion is missing, such as losing the target observation channel or failing to determine request outcome after a timeout. Evidenced criteria should still be reported separately.

Session termination test results are valuable when they prove the exact session lost access per contract, within the defined deadline, with clear target system impact and an explainable chain of evidence.
