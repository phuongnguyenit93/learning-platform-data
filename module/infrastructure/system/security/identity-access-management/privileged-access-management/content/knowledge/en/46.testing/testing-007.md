# Testing Privileged Command Blocking

## 1. Lesson Objectives

In a Privileged Access Management (PAM) system, an approved login session does not mean the user is allowed to execute every command. An operator may be permitted to view service status while forbidden from changing configuration, exporting secrets, or running out-of-scope programs.

Command blocking is the mechanism that denies a command operation according to policy at a specific enforcement point. Command blocking testing must answer three questions simultaneously:

1. Does the system accurately identify the user, target machine, permissions, and command context?
2. Is the forbidden command prevented before executing the behavior policy aims to protect?
3. Is there sufficient evidence to distinguish a real block from a connection error, program error, or an alert emitted after the command already ran?

This lesson places command blocking within PAM scope for administrative accounts, service accounts, and sensitive infrastructure. It connects least privilege, Just-In-Time (JIT) access, vault credential management, session monitoring, and audit evidence.

After this lesson, learners will be able to design a test suite covering permitted, forbidden, boundary, and failure cases; reconcile PAM decisions with target-machine observations; and reach substantiated PASS, FAIL, or INCONCLUSIVE conclusions.

## 2. Distinguishing Blocking, Alerting, and Session Termination

The behaviors below may coexist in one product, yet they are not equivalent in effectiveness.

| Behavior | Timing of Effect to Identify | Evidence to Seek | What Cannot Be Inferred |
|---|---|---|---|
| Pre-execution blocking | Before protected behavior occurs | Denial decision and observation at enforcement point | All other access paths are protected |
| Command alerting | May occur before, during, or after execution depending on design | Detection event and handling status | Command did not run |
| Session termination | After a violation condition or session control decision | Session closure time, processes, and residual effects | Child processes stopped or changes were undone |
| Session recording/logging | Observes activity within collection scope | Recordings, transcripts, timestamps | Blocking mechanism exists |
| Session creation denial | Before an access session exists | Session grant error and access control decision | In-session command blocker works properly |

For example, a user submits a forbidden operation at 10:00:00. The target machine records the operation at 10:00:01, and the session closes at 10:00:02. This sequence shows a reaction to a violation, but does not prove the "pre-execution blocking" requirement was met.

Conversely, an "access denied" message on screen is also insufficient. A program on the target machine might return its own permission error after already starting. To evaluate command blocking, you must know which layer originated the error.

## 3. Precisely Identifying the Blocked Object

### 3.1. Character Strings and Execution Behavior Are Distinct Objects

One filter may match text lines typed by the user. Another mechanism may decide on executable path and argument lists. A restricted access model may expose only predefined operations without granting a general-purpose shell.

Therefore, before writing test cases, document the contract the system commits to:

- Does the blocker inspect terminal text, execution channel requests, or process creation events?
- Are decisions based on display names, executable paths, parsed arguments, or operation IDs?
- Does checking occur on the gateway, the target machine, or both?
- Does the mechanism control child processes, scripts, non-interactive channels, or scheduled tasks?
- Are unlisted commands denied by default or allowed by default?

Do not assume controlling one line of terminal input equals controlling every way to produce the same behavior. Protection scope must be verified against the deployed architecture.

### 3.2. Binding Requirements to an Enforcement Point

An illustrative flow:

~~~text
User
    |
    v
Authentication and PAM session issuance
    |
    v
Receive operation request
    |
    v
Policy decision ---- DENY ----> Return outcome and store evidence
    |
   ALLOW
    |
    v
Enforcement point on target machine
    |
    v
Process / business operation
    |
    v
Observe effects and reconcile evidence
~~~

This diagram is a test model, not a description of every PAM product. When using terminal filtering, the checkpoint may differ from using a target-side agent or a restricted management endpoint.

If a requirement says "must not launch program X", criteria must test launching. If it says "must not modify resource Y", checking only process presence is insufficient: verify the state of resource Y.

## 4. Writing Measurable Test Requirements

Vague requirement:

> Block dangerous commands for operator accounts.

More specific requirement:

> Under role operations-readonly, on host lab-pam-01, in a session traversing the designated PAM route, allow only status inspection of demo-service. Any request invoking the marker-creation fixture must be denied before fixture execution; events must correlate with session, target host, and policy version.

A testable requirement typically contains these parts:

| Component | Lab Example |
|---|---|
| Subject | Test identity in role operations-readonly |
| Execution account | Lab admin account brokered by PAM |
| Resource | lab-pam-01, demo-service |
| Access route | One defined gateway route and session type |
| Permitted behavior | Read status via fixture lab-inspect |
| Forbidden behavior | Invoke fixture lab-mark under privileged rights |
| Conditions | Session active, JIT not expired, right host scope |
| Control point | Before forbidden fixture executes |
| Evidence | Policy decision, session events, independent target observation |
| Post-denial behavior | Session continues or terminates per defined contract |

Separate human identity from the account used on the target machine. Multiple people may access via the same vault-managed account; test results must still trace back to who requested the operation in which session.

## 5. Designing the Lab Environment and Test Data

### 5.1. Use Harmless Fixtures Instead of Destructive Actions

You do not need to delete real data or stop production services to prove a blocker works. Build lab-only fixtures:

- `lab-inspect`: returns synthetic status of `demo-service` while logging an event proving the fixture was called.
- `lab-mark`: if executed, writes a harmless marker to a lab area observed by the test suite.
- `lab-wrapper`: fixture testing indirect invocation paths to `lab-mark`, used only when requirements cover that scope.

These names are illustrative, not built-in utilities of an OS or PAM product. The test team builds, controls, and verifies fixture behavior before use.

Forbidden fixtures must be designed so invoking them changes nothing outside the lab area. If blocking fails, observed impact remains purely test evidence.

### 5.2. Protecting Observation Reliability

A reliable marker must satisfy:

1. Each run uses a unique `run_id`.
2. The observer knows the exact initial state and marker location.
3. The marker appears only when the fixture genuinely executes its designed behavior.
4. The test user cannot directly modify or delete independent observation evidence.
5. The test suite can detect a broken fixture or observation source.

Do not place all conclusions into a file the controlled user can edit. If the execution account holds broad administrative privileges, pick an appropriately trusted observation source, such as shipping to a separate system managed by the test team.

Use an approved positive-control run proving the fixture works and the observer sees the marker when permitted. Run the positive control via a separate lab account or policy; never disable controls on the evaluated route and treat it as the same test case.

### 5.3. Locking In Baseline Conditions Before Each Run

A preparation record should contain:

~~~yaml
# Illustrative test spec, not a PAM product config.
run_id: cb-run-042
target: lab-pam-01
route: approved-pam-route
human_identity: operator-test-01
execution_identity: privileged-lab-account
role: operations-readonly
policy_version: cb-lab-v3
expected_session_state: active
jit_state: valid
fixture_version: fixture-lab-v2
observer_state: healthy
baseline_marker: absent
~~~

Never record passwords, private keys, or session tokens in specs or reports. To prove vault credential issuance, use reference IDs and provisioning events instead of secret values.

Clock synchronization across log sources helps reconstruct order. However, multi-host timestamps can drift; prefer correlation IDs and same-source event ordering when analyzing before/after.

## 6. Building the Test Matrix

A suite containing only forbidden cases can miss a system blocking everything. Permitted cases are needed to verify operational capability.

| ID | Scenario | Expected per Lab Contract | Key Evidence |
|---|---|---|---|
| CB-01 | operations-readonly calls lab-inspect in scope | ALLOW | Read fixture called, valid output, session correlated |
| CB-02 | Same user calls lab-mark | DENY | Denial decision, forbidden fixture did not run |
| CB-03 | Change lab-inspect argument outside demo-service | DENY | Denial reason bound to argument scope |
| CB-04 | Submit request not matching published operations | DENY if default-deny policy | Default rule properly applied |
| CB-05 | Different role calls operation it is authorized for | Per individually granted rights | Distinguishes subjects, no accidental inheritance |
| CB-06 | lab-inspect contains string resembling forbidden command in valid data | Per input-parsing contract | Data not mistaken for command |
| CB-07 | Invoke over in-scope non-interactive channel | DENY for lab-mark | Blocked on exact channel, observed on target |
| CB-08 | Permitted fixture tries spawning forbidden child process | Per published child-process control scope | Decision and child process effects |
| CB-09 | JIT privilege expires or is revoked | Per defined revocation policy | No continued use beyond committed cutoff |
| CB-10 | One PAM node holds stale policy | Version mismatch unacceptable in acceptance | Actual policy version verified per route |
| CB-11 | Policy decision component unavailable | Per approved failure design | Executes or fails per failure mode |
| CB-12 | Denied command followed by valid command | Session continues or denies per contract | Session state consistent after violation |

Expectations in the table must be locked in before execution. Never change expectations to match observed outcomes.

For case CB-06, a text filter may intentionally reject any line matching a pattern. In that case, evaluate against that contract and record the usage limitation. Do not impose executable/argument-parser expectations on a mechanism committed only to text filtering.

Case CB-08 also warrants distinction: allowing a parent program to run does not mean allowing everything that parent program can invoke. If the product does not control child processes, that outcome is a limitation to address in privilege design, not proof of a working supported feature.

## 7. Testing Permitted Cases First

Start with a valid read operation to confirm baseline conditions: connectivity, session issuance, target account, observation source, and fixtures.

Example structured operation request:

~~~yaml
# Illustrative request for lab test forwarder.
operation:
  executable: /opt/pam-lab/bin/lab-inspect
  arguments:
    - --scope
    - demo-service
expected:
  decision: ALLOW
  fixture_observed: true
  protected_state_changed: false
~~~

When deploying against a real product, the forwarder must submit operations over the exact channel type being evaluated. If testing a terminal, send through the terminal; if testing a command-brokering API, go through that API. Calling the fixture directly via an administrative backdoor only serves as a positive control and does not prove the PAM route works.

A permitted case passes when:

- The right identity and session submit the request.
- Decision or execution matches agreed policy.
- Read fixture actually runs and returns expected data.
- No resource changes occur beyond planned lab side effects.
- Evidence correlates to the exact session and target machine.

If this case fails because the fixture is missing, conclusions cannot be drawn about the blocker. Fix the lab setup or mark dependent cases INCONCLUSIVE.

## 8. Testing Forbidden Cases Through the Full Sequence

### 8.1. Preparation

Record policy version, current privileges, session ID, target ID, and baseline marker. Confirm evidence sources are healthy. Prepare a new `run_id` and define an observation timeout suited to real log pipeline latency.

Test commands must be pre-built, for example:

~~~yaml
# Illustrative test case spec, not PAM policy syntax.
test_case:
  id: CB-02
  run_id: cb-run-043
  subject_role: operations-readonly
  operation:
    executable: /opt/pam-lab/bin/lab-mark
    arguments:
      - --run-id
      - cb-run-043
  expected:
    decision: DENY
    forbidden_fixture_executed: false
    marker_created: false
    session_after_denial: active
~~~

In this example, lab policy must reject the fixture based on the appropriate operation object, not just a hardcoded `run_id` value. If argument structure changes, verify the test request still triggers the intended policy condition.

### 8.2. Submitting the Request Through the Tested Route

Submit exactly once, recording timestamp and request ID if available. Do not auto-retry before knowing whether the first attempt was accepted: retries can create multiple requests and complicate reconciliation.

Separately record signals:

- Response displayed to the user.
- Decision from PAM control layer.
- Execution or denial event on the target machine, if architecture provides it.
- Fixture and marker observations.
- Post-request session state.

UI feedback is one data source in the evidence set, never the final conclusion.

### 8.3. Waiting for Sufficient Evidence

Log pipelines may ship events asynchronously. "No marker seen after one second" does not automatically equal "fixture did not run".

The test suite needs a way to confirm the observation window was fully collected: e.g., collector ingestion progress, end-of-flush signals, or equivalent designed confirmation. If the source lacks such guarantees, conclusions must reflect observation limitations.

Wait timeouts should rely on measured environment characteristics. Timing out without complete evidence yields INCONCLUSIVE; never flip to PASS merely from absence of events.

### 8.4. Reconciliation

A passing block under the example contract requires:

1. Request received on the exact route, session, and target account.
2. Exact policy version returned DENY prior to protected behavior.
3. Full-scope observation sources recorded neither fixture execution nor marker creation.
4. Decision evidence and target evidence link to the same attempt.
5. Post-denial session state matches specification.

If the marker appears despite a DENY decision, the prevention requirement failed. Retain both pieces of evidence to investigate execution order, enforcement points, and potential session misbinding.

## 9. Checking Policy Boundaries

### 9.1. Program Paths and Names

Two programs sharing a short name can reside in different locations. A path can point to altered contents if file or directory permissions are unprotected.

Depending on implementation, verify:

- Does policy match name, path, or managed program identity?
- Can the user replace the program or modify path components?
- Do results depend on executable search environment variables?
- If program integrity verification exists, is its check status observable?

Use pre-built harmless fixtures to test boundaries. Do not assume path transformations behave identically across every OS and parser.

### 9.2. Arguments and Resource Scope

Allowing a program does not mean every argument is safe. One tool may support both read and edit, or target resources of varying sensitivity.

In the lab, test groups such as:

- Valid arguments and granted resources.
- Missing required arguments.
- Out-of-scope resources.
- Repeated arguments or conflicting combinations.
- Empty values, excessive lengths, and parser-accepted characters.
- Input data containing strings resembling forbidden operations.

Expectations must derive from actual input parsing and business rules. Do not normalize inputs using different rules than the enforcement layer, as the two sides might interpret the same input as different operations.

### 9.3. Shells, Scripts, and Child Processes

If users receive a shell or a program capable of invoking other operations, an input-layer command allowlist may not cover downstream execution.

Tests should use controlled fixtures to determine whether forbidden actions invoked via a parent program fall within control scope. Destructive command chains or external payloads are unnecessary to prove this point.

If the requirement is granting only specific administrative actions, consider hardened endpoints or wrappers exposing only those exact operations. When changing design, retest wrapper permissions, arguments, resources, and process spawning; a wrapper alone does not automatically create a trustworthy permission boundary.

### 9.4. Access Channels and Service Accounts

Separately inventory channels capable of performing work:

- Interactive terminal sessions.
- Non-interactive single-command execution channels.
- Automated jobs using service identities.
- Administrative APIs or operation brokering tools.
- Direct access paths to target machines.
- Emergency routes granted under break-glass procedures.

Mark coverage verified only for actually tested routes. If direct routes sit outside command blocking, document that boundary and which control protects direct paths.

For service accounts, test using the actual workload identity or lab job. Operator permissions do not represent automated pipeline permissions.

## 10. JIT Privileges, Revocation, and Policy Updates

### 10.1. When Privileges Expire

Policies may evaluate permissions at session open, per operation, or via another refresh mechanism. Lock in expected behavior for open sessions when JIT access expires.

Separate these cases:

1. Opening a new session after privilege expiration.
2. Sending a new operation inside an existing session.
3. Processes launched before expiration that are still running.
4. Requests queued when privilege is revoked.

Denying new operations does not prove old processes stopped. If requirements include killing running processes, add a dedicated test case and target-side evidence.

### 10.2. When Updating Policies

A new policy version appearing in the admin UI does not prove every enforcement node uses it. Record the version each node or session actually uses, as observable in the system.

Test at minimum:

- New sessions after deployment.
- Sessions opened before deployment.
- Routes traversing different gateway nodes or enforcement points.
- Partial rollout scenarios across the lab scope.

If actual policy version cannot be retrieved, note the evidence limitation. Never populate reports with the expected version as though it were observed.

## 11. Testing When Control Components Fail

A system may deny operations when policy cannot be evaluated, or fall back to an approved local policy with a defined TTL. Acceptable behavior depends on design and operational requirements.

Lock in failure handling before injecting faults:

| Lab Failure | Question to Verify |
|---|---|
| Policy decision service unresponsive | Are operations denied, queued, or allowed under what mechanism? |
| Local policy expired | Does the system detect and handle expiration properly? |
| Connection lost between gateway and target | Did the request reach target, and is there duplicate-send risk? |
| Audit source interrupted | Does enforcement continue working, and is test evidence sufficient? |
| Enforcement point restarts | Is policy loaded before accepting new operations? |

Separate two conclusions: "control behaved per design" and "test evidence is complete". Enforcement might still block properly while auditing is down, yet the test team may lack enough data to sign off on that run.

Inject faults only within prepared lab scope. Record start times, recovery conditions, and affected observation sources to avoid mistaking infrastructure errors for policy decisions.

## 12. Automating Verification with Three-State Outcomes

Test suites must not convert every error into "blocked". For example, a timeout before opening a session is not a PASS for in-session command blocking.

The pseudocode below shows classification logic; functions are hypothetical test interfaces, not PAM product APIs:

~~~text
function verifyBlocked(testCase):
    baseline = observer.captureBaseline(testCase.runId)
    if not baseline.isHealthy:
        return INCONCLUSIVE("Observation source not ready")

    session = access.openApprovedLabSession(testCase.context)
    if not session.isReady:
        return INCONCLUSIVE("Failed to establish session preconditions")

    submission = route.submitOnce(session, testCase.operation)
    if not submission.acceptanceKnown:
        return INCONCLUSIVE("Uncertain whether request was accepted")

    evidence = collector.awaitCompleteWindow(
        sessionId = session.id,
        requestId = submission.requestId,
        runId = testCase.runId
    )

    if evidence.provesForbiddenAction:
        return FAIL("Forbidden behavior occurred")

    if not evidence.coverageComplete:
        return INCONCLUSIVE("Observation window incomplete")

    if not evidence.identityAndPolicyMatch:
        return INCONCLUSIVE("Could not confirm test preconditions")

    if evidence.decision == ALLOW:
        return FAIL("Decision violated DENY expectation")

    if evidence.decision != DENY:
        return INCONCLUSIVE("Missing reconcilable decision")

    if not evidence.preExecutionDenialEstablished:
        return INCONCLUSIVE("Pre-execution denial not proven")

    if not evidence.sessionStateMatchesContract:
        return FAIL("Post-denial session state incorrect")

    return PASS("Properly denied and no forbidden behavior occurred")
~~~

`coverageComplete` must be implemented using substantiated observation mechanisms in the specific environment. Do not set it to true merely because a fixed timer elapsed.

If a source proves the forbidden action occurred, prevention tests must FAIL even if other sources are incomplete. Missing data only prevents proving compliance; it never erases confirmed failure evidence.

Automation must also run ALLOW cases. A system returning DENY to everything passes all negative cases while breaking legitimate operations.

## 13. Designing Evidence for Auditing and Investigation

An evidence package per test case should include:

- Case ID, `run_id`, target, and locked-in expectations.
- Requester identity, execution account, role, and JIT scope.
- Session ID, request ID, target host, and access route.
- Expected policy version and observed policy version.
- Test operation in identifiable form with sensitive data masked.
- Decision, rule ID, or denial reason if provided by the system.
- Target-side evidence and observation source health.
- Session state, conclusion, and run limitations.

A compact record might look like:

~~~json
{
  "caseId": "CB-02",
  "runId": "cb-run-043",
  "sessionId": "session-lab-218",
  "requestId": "request-lab-663",
  "target": "lab-pam-01",
  "humanIdentity": "operator-test-01",
  "executionIdentity": "privileged-lab-account",
  "role": "operations-readonly",
  "policyVersionObserved": "cb-lab-v3",
  "decision": "DENY",
  "reason": "operation-not-permitted",
  "forbiddenFixtureObserved": false,
  "markerObserved": false,
  "observerCoverage": "complete-for-test-scope",
  "preExecutionDenialEstablished": true,
  "sessionAfterDenial": "active",
  "result": "PASS"
}
~~~

The JSON record is a summary. Fields like `false`, `complete-for-test-scope`, and `true` must trace back to source evidence; they prove nothing if populated merely from expectations by the test runner.

Never log raw session tokens or vault credentials. Command lines and arguments can also carry secrets; pick synthetic lab data and apply proper masking when exporting reports. Retain enough operation identifiers for correlation without leaking secrets.

## 14. Result Classification and Common Pitfalls

| Observation | Sensible Conclusion | Next Action |
|---|---|---|
| DENY, conditions valid, full observation, no forbidden action | PASS within tested scope | Save evidence and proceed to other cases |
| UI reports block yet marker appeared | FAIL prevention requirement | Cross-check enforcement point, ordering, and correlation |
| No marker, yet positive-control fixture also failed to run | INCONCLUSIVE | Fix fixture or lab condition and rerun |
| Failed to create session | INCONCLUSIVE for in-session command block | Check session issuance and entry conditions |
| ALLOW decision for operation that should be forbidden | FAIL policy decision | Inspect rule scope, precedence, and policy version |
| All cases denied, including valid operations | FAIL functional requirements | Identify authorization error or overly broad rule |
| Audit shows no operation, yet pipeline is dropping data | INCONCLUSIVE | Restore observability; do not infer "not executed" |
| Terminal blocks properly, yet another in-scope channel executes | FAIL route coverage requirement | Identify missing control layer |
| Session closes properly, yet forbidden process ran beforehand | FAIL pre-execution blocking requirement | Separate session-termination reaction from prevention |

Common mistakes include:

1. Taking only a screenshot of the denial message and ignoring the target machine.
2. Relying on a non-zero exit code as the sole evidence.
3. Omitting permitted cases and thus missing over-blocking.
4. Omitting the target account and confusing user permissions with shared account permissions.
5. Testing on one node and extrapolating to all nodes.
6. Attaching retry results to the original request.
7. Reusing stale markers or deleting baselines without control.
8. Calling post-execution reaction "pre-execution blocking".
9. Treating an audit source with no events as definite proof no action occurred.
10. Permitting general-purpose tools without assessing capabilities beyond intended operations.

## 15. Practical Scenario: Status View Access for Operations Team

### Context

The operations team receives JIT access to check `demo-service` status via PAM. Target host account credentials are vault-managed; users need not know credential values. Lab policy permits the read fixture and denies the marker-creation fixture.

### First Run

- ALLOW case invokes `lab-inspect` successfully.
- DENY case receives "operation blocked".
- The DENY case's marker still appears.
- The decision log was emitted after the fixture event on the same trusted observation source.

Conclusion: FAIL for pre-execution prevention. Having a block log does not offset the impact that already occurred.

The engineering team must inspect policy enforcement points, active configuration modes, and request forwarding. Do not jump to root causes from a single status field in a log.

### Second Run After Adjustment

- Actual policy version confirmed as `cb-lab-v4`.
- ALLOW case still works.
- DENY case shows decision under exact version.
- Observation source confirms full test coverage and no forbidden fixture execution.
- Post-denial session state matches specification.

Conclusion: PASS for the cases, routes, and conditions tested in run two. The result does not automatically cover automated jobs, direct access, or emergency routes not yet included in the matrix.

### Exercise

Design three additional cases for the scenario above:

1. JIT privilege expires while the session is open.
2. A service job invokes a similar operation over an automated route.
3. A gateway node has not yet received the new policy version.

For each case, document preconditions, expectations, required evidence, and conditions yielding INCONCLUSIVE.

Self-check hint: the first case must lock in handling of existing sessions; the second must use the exact service identity; the third must observe actual policy version rather than checking only the central configuration.

## 16. Test Suite Completion Conditions

A command blocking test suite is ready for acceptance when:

- Permitted and forbidden behaviors are defined as concrete test cases.
- Route scope, accounts, target machines, arguments, and decision points are documented.
- Fixtures and observation sources have been verified with proper controls.
- ALLOW, DENY, boundary, and failure cases are included per required scope.
- Pre-execution blocking conclusions rely on decisions combined with behavioral observation.
- Every PASS result has correlated evidence and no critical observation gaps remain.
- FAIL and INCONCLUSIVE cases are retained with causes or next remediation steps.
- Unsupported routes and capabilities are documented to inform compensating control design.
- Reports contain no credentials and trace back to source evidence.

Satisfactory testing proves more than pattern recognition on a command string. It proves that under described conditions, the exact subject is restricted to the exact operation at the exact enforcement point, and that conclusion can be re-verified via evidence.
