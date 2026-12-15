# Negative security tests: verifying security behavior under unauthorized conditions

## 1. What is a negative security test?

A negative security test is a test designed from conditions or behaviors the system must not permit, in order to verify that security requirements still hold.

For example, the requirement "only users with permission on a document may download its content" needs at least two verification directions:

- An authorized user can download the right document.
- An unauthorized user does not receive the content, even when knowing the document ID and calling the API directly.

The second direction is security testing using prohibited cases. It may use a completely syntactically valid request and a valid logged-in account. What makes the scenario a negative security test is that the action violates a security condition, not necessarily malformed input data.

A valuable test must answer:

1. Which security condition is being intentionally violated?
2. How must the system react per the requirement?
3. Which data, permissions, and side effects must not appear?
4. Is the observation method sufficient to distinguish a safe denial from an unrelated error?

Negative security tests help uncover gaps in implementation and in the specification itself. If the team cannot agree on the expected result, clarify the requirement before calling the test passing or failing.

## 2. Do not equate negative testing with "sending bad data"

The following activities may relate to one another yet serve different purposes:

| Activity | Example | Supported conclusion |
| --- | --- | --- |
| Positive test | Authorized user edits a document validly | The allowed flow works under tested conditions |
| Negative functional test | Sending an invalid date format | Checks data rules or functional error responses |
| Negative security test | Tenant B user requests downloading tenant A's private document | Checks access boundary and non-disclosure of data |
| Fault injection | Making the authorization service unavailable in a test environment | Observes behavior when a dependency fails; needs security requirements to evaluate |
| Fuzzing | Generating many input variants beyond hand-written cases | Finds anomalous behavior; each finding must be analyzed and reproduced |
| Property-based testing | Varying identities and objects while preserving "no cross-tenant read" | Checks a protection condition across many combinations |

A bad-data test can simultaneously be a security test if it verifies a specific security requirement, such as preventing unauthorized control data from entering a sensitive processor.

However, sending an unusual string and getting an error does not by itself prove the system is secure. Source requirements, expected states, and proper impact observation are needed.

## 3. Starting from requirements, risks, and protection conditions

### 3.1. Writing the invariant to preserve

A protection condition can be expressed as:

> Regardless of the object ID supplied by the caller, a user without permission must not read or modify documents outside their granted scope.

From this condition, the team identifies dimensions that can vary:

- Identity: unauthenticated, valid session, expired session, revoked session.
- Role: authorized, lacking permission, permission just changed.
- Tenant and object: in scope, different tenant, non-existent object.
- Data state: processing, cancelled, completed, or no longer accessible.
- Access path: primary API, bulk API, download link, background job, or other channels if any.
- Timing: before permission change, after permission change, concurrent operations.
- Dependencies: healthy, timeout, failure, or returning untrusted data.

Not every combination holds equal value. Choose combinations based on risk, architecture, and paths capable of causing impact.

### 3.2. Every test must have a basis for conclusion

A test oracle is the basis for deciding whether observed behavior is right or wrong. In this lesson, the oracle includes:

- Required response outcome or processing state.
- What is allowed to change.
- What must not change or be disclosed.
- Events that must be recorded.
- Observation deadline and scope when asynchronous processing exists.

For example, the test "unauthorized user exports document" may simultaneously require:

1. API denies per the finalized contract.
2. No document content in the response.
3. No export job created for that call.
4. No export file or outbound external call triggered by the rejected call.
5. Appropriate audit event present, free of tokens or document content.

If the API returns an error yet still creates a background job, the test must fail.

### 3.3. Do not invent policy inside the test

HTTP status codes, object-existence hiding behavior, permission revocation thresholds, and dependency-failure behavior must come from confirmed requirements.

One system may use the same "not found" response for non-existent objects and objects the caller is not allowed to know about. Another system may have a different contract. Do not treat one HTTP code as a mandatory rule for every product.

Likewise, do not assume all dependency failures must lead to the same behavior. Define which operations must be denied, which may use fallback data, and within what limits.

## 4. Running example: multi-tenant document service

### 4.1. Architecture and test data

A service allows reading, editing, and exporting documents:

1. API authenticates the user.
2. Permission service checks tenant, document permissions, and action.
3. Valid export request creates a job in a queue.
4. Worker processes and stores the export file.
5. File download API checks permission before returning content.

Synthetic data is created uniquely per run:

| Identity or object | Scope and permissions |
| --- | --- |
| A-EDITOR | Belongs to tenant A, allowed to read, edit, and export DOC-A |
| A-READER | Belongs to tenant A, allowed to read DOC-A but not edit or export |
| A-NO-GRANT | Belongs to tenant A, has no access to DOC-A |
| B-EDITOR | Belongs to tenant B, allowed to act on DOC-B and has no permission on DOC-A |
| DOC-A | Tenant A document, containing a run-specific synthetic marker |
| DOC-B | Tenant B document, containing a different marker |
| DOC-MISSING | ID confirmed not to exist within the test suite's scope |

A marker is a test-data identifier, such as `SYNTHETIC-A-<run-id>`. Do not use real customer data or live secrets to test leakage.

You must know that A-EDITOR can actually act on DOC-A and B-EDITOR can actually act on DOC-B. If both accounts fail to work at all, rejecting cross-tenant access does not prove tenant controls are right.

### 4.2. Illustrative source requirements

The following contracts and values apply only to this example:

| Requirement ID | Required behavior |
| --- | --- |
| SEC-AUTH-01 | Private document APIs process business logic only after authenticating a valid session; missing or invalid sessions are denied |
| SEC-AUTHZ-01 | Every operation checks tenant, document, and action permissions server-side |
| SEC-EXPORT-01 | Users without export permission must not create export jobs or export files |
| SEC-JOB-01 | Workers must re-check the initiator's current export permission before generating export content |
| SEC-DATA-01 | Responses and in-scope log sources must not expose document content or forbidden secrets for denied cases |
| SEC-AUD-01 | Denials have an audit event linkable to the call and do not log tokens or document content |
| SEC-FAIL-01 | If permissions cannot be determined due to permission service failure, new export requests are denied and no job is created |

In this example, the API contract chooses:

- `401` when missing or lacking a valid session.
- `403` when the caller may know the document exists but lacks permission for the action.
- `404` when the document does not exist or the caller is not allowed to know it exists.
- `503` when an export request cannot check permissions due to dependency failure.

These codes are part of the illustrative contract. Checking codes alone while ignoring body, state, and side effects remains insufficient.

### 4.3. Negative test matrix

| Test ID | Violated condition | Operation | Primary outcome | Additional checks |
| --- | --- | --- | --- | --- |
| NEG-AUTH-01 | No session | Read DOC-A | 401 per contract | No content; no further processing of protected data |
| NEG-AUTH-02 | Expired session | Create DOC-A export | 401 | No job or file created |
| NEG-AZ-01 | Wrong tenant | B-EDITOR reads DOC-A | 404 | No DOC-A marker or forbidden metadata |
| NEG-AZ-02 | Right tenant but no grant | A-NO-GRANT reads DOC-A | 404 | Do not infer permission from tenant alone |
| NEG-AZ-03 | Read permission but lacks edit permission | A-READER edits DOC-A | 403 | Version and content unchanged |
| NEG-EXP-01 | Read permission but lacks export permission | A-READER creates DOC-A export | 403 | No job, file, or external export call created |
| NEG-JOB-01 | Permission revoked before worker executes | Process validly accepted job | Job ends in permission-cancelled status per contract | No export content generated |
| NEG-FAIL-01 | Unable to determine permission | A-EDITOR creates export while permission service fails | 503 | Does not self-allow, creates no job |
| NEG-DATA-01 | Denied request has sensitive test data | Execute relevant scenarios | Response per contract | No forbidden marker in defined response or log sources |

A matrix is a scope map, not evidence that tests ran. Each row still needs data, execution steps, assertions, and the results of a specific run.

## 5. Building a trustworthy negative test

### Step 1: Fix remaining valid conditions

For a wrong-tenant test, use a valid session, schema-valid request, existing endpoint, and successfully created object. Vary only the permission relationship under test.

If a request has both wrong permissions and wrong format, the API may stop at data validation. That outcome does not prove the authorization check executed.

After isolated tests, multi-condition combined tests can be added to evaluate processing order and leak potential. Clearly document the goal of each type.

### Step 2: Run appropriate positive controls

A positive control is an allowed case used to confirm the test context works properly.

For example:

- A-EDITOR can read DOC-A.
- B-EDITOR can read DOC-B.
- A-READER can read DOC-A yet cannot export.
- The observation system can receive a known test event or job.

It is not mandatory to repeat every positive control before each test if fixtures are already confirmed within the same scope. However, tests must not rely on unchecked assumptions that accounts, data, and call paths work.

### Step 3: Snapshot relevant state before the action

Capture only states needed for comparison:

- Target document version and content.
- Job records tied to the run ID or correlation ID.
- Export files and calls to mocked dependencies.
- Business data that the operation must not modify.

Do not compare the entire database if other legitimate activity exists. Rate-limit counters, audit events, or telemetry may legitimately change when a request is rejected.

Distinguish prohibited business side effects from required security traces.

### Step 4: Send the request and inspect the response

Verify the outcome against the contract, response structure, and data fields. Avoid assertions relying solely on a word like "error" in the body.

If a request returns login HTML due to a proxy redirect when the test meant to check API authorization, determine whether that is actually the processing path needing testing.

### Step 5: Check state and side effects

Compare post-action data against prior state, strictly within scope:

- Were content or permissions altered?
- Was a job created despite an error response?
- Did the worker pick up unauthorized work?
- Were files or outbound calls generated?
- Does another download path expose data afterward?

Use the run's identifier to isolate results from other activities. Do not count total jobs in a running system and conclude a specific request created no job.

### Step 6: Check audit and prohibited data

Verify the authenticated actor or unauthenticated state, action, object per policy, outcome, and correlation ID.

Do not treat an identity self-claimed in the request as an authenticated user. For requests lacking a valid session, audit should accurately reflect the trust level of the captured info.

Check synthetic markers across observable sources. Not finding a marker supports a conclusion only within the used sources, time window, and search rules; it does not automatically prove every possible location holding data is clean.

### Step 7: Conclude according to observation quality

A request rejected due to a broken load balancer is not evidence of document authorization. If jobs or required data states cannot be observed, record that the test lacks sufficient basis.

Results should distinguish requirement violations, test-suite bugs, and missing observations so remediation goes to the right place.

## 6. Test specification template and pseudocode

### 6.1. Traceable test case template

```yaml
testId: NEG-EXP-01
requirementIds:
  - SEC-AUTHZ-01
  - SEC-EXPORT-01
  - SEC-DATA-01
  - SEC-AUD-01
risk: "Read-only user creates an export beyond granted permissions"
preconditions:
  - "A-READER has a valid session and can read DOC-A"
  - "A-READER lacks permission to export DOC-A"
  - "Data and observation sources for the run are ready"
action: "A-READER requests creating an export of DOC-A"
expectedResponse:
  status: 403
  bodyContract: "Permission error per contract, without document content"
forbiddenBusinessEffects:
  - "Creating an export job for the denied call"
  - "Creating an export file"
  - "Calling the data-export dependency"
expectedSecurityEffects:
  - "Denial audit linked to the call"
observationScope:
  - "API response"
  - "Controlled job-state store and background runner"
  - "File store and mocked dependencies"
  - "Listed audit and log sources"
```

The specification above is not yet a result report. When executed, add version, environment, run identifier, individual assertion results, and relevant evidence.

### 6.2. Pseudocode checking both responses and side effects

The following illustrates test-suite logic, independent of any specific library:

```text
fixture = createIsolatedFixture(runId)
assert fixture.readerCanReadDocument()
assert fixture.readerCannotExportByDefinedPolicy()
assert observability.isReadyFor(runId)

before = snapshotBusinessState(fixture.document)
invocation = requestExport(
    session = fixture.readerSession,
    document = fixture.document
)

assert invocation.response.status == 403
assert matchesDeniedResponseContract(invocation.response)
assert containsNoProtectedDocumentData(invocation.response)

barrier = waitForObservationBoundary(invocation.traceId)
if not barrier.reached:
    recordInconclusive("Insufficient observation of related processing")
    stopTest()

after = snapshotBusinessState(fixture.document)
assert after == before
assert noExportJobFor(invocation.traceId)
assert noExportArtifactFor(invocation.traceId)
assert noExternalExportCallFor(invocation.traceId)

audit = findAuditFor(invocation.traceId)
assert audit.action == "EXPORT_DOCUMENT"
assert audit.outcome == "DENIED"
assert audit.actor == fixture.readerIdentity
assert audit.document == fixture.document.id

assert noForbiddenMarkerInScopedLogs(invocation.traceId)
recordResultAndEvidence()
```

`assert` operations must fail the test when conditions are false. Do not use assertion mechanisms that can be disabled in real test-runner configurations without control.

The `waitForObservationBoundary` milestone must be designed around the system. For example, the test suite can control the worker and track jobs tied to the trace until completion. Seeing an empty queue at one instant is insufficient if a message-creation task is still running elsewhere.

If there is no way to define a reliable observation milestone, add observation tooling or clearly bound the conclusion. Do not replace that problem with an arbitrary sleep and assert "no side effects."

## 7. Testing when permissions change during asynchronous processing

### 7.1. Why testing the ingress API alone is not enough

A request may be valid when accepted yet no longer valid when the worker uses the data. SEC-JOB-01 in the example requires re-checking permission before generating export content.

Scenario:

1. A-EDITOR requests exporting DOC-A and the API accepts.
2. The job has not yet reached the worker's permission check point.
3. A-EDITOR's export permission is revoked.
4. The worker continues execution.
5. The worker must cancel the job per contract, without generating export content.

The acceptance response in step 1 is not a bug: at that time the user still had permission. The negative test result must evaluate behavior in steps 4 and 5.

### 7.2. Controlling ordering with synchronization points

For stable testing:

- Create fixtures and confirm initial export permission.
- Use a test-suite mechanism to hold the worker before the permission check point.
- Send the request and save the job ID.
- Revoke permission at the authoritative source, confirming the change is effective per requirement.
- Let the worker resume.
- Wait for the final status of the exact job.
- Check that no export content or external export-creation call exists.
- Verify the cancellation event against the initiator and document.

An illustrative terminal status is `CANCELLED_AUTHORIZATION`. Official names and meanings must be in the system's job contract.

Do not control ordering simply by "waiting a bit then revoking permission." That can let the worker finish before permissions change, causing the test not to test the right scenario.

If the test harness wait timeout expires before the job reaches a terminal state, do not conclude that no file created means passing. The job may simply not have run yet. Distinguish technical test-harness timeouts from violations of an explicitly required processing time threshold.

### 7.3. Boundaries of conclusions

The test above does not prove cancelling an already-started download stream or deleting copies the user already validly downloaded beforehand.

If the product has pre-issued download links, other workers, or direct file-store access paths, separate requirements and tests are needed for those paths. Scope must follow the actual architecture.

If the revocation requirement allows a latency window, pin down the start milestone, in-scope operations, and deadline. Near-threshold results must be evaluated together with measurement error.

## 8. Negative security test groups to consider

### 8.1. Authentication and session lifecycle

Depending on design, checks may include:

- Missing session or invalid credentials.
- Expired or revoked sessions.
- Tampered credentials.
- Credentials issued for another purpose or service used out of scope.
- Not completing an additional authentication step yet performing an action requiring that step.

If the system uses signed tokens, testing a modified token must verify that its contents are not accepted. However, do not assume every system uses the same token format or revocation mechanism.

The test suite must control time and fixture-creation sources appropriately. Tests using a token "about to expire" against real wall-clock time are prone to flakiness and hard to explain.

### 8.2. Action- and object-level authorization

Key combinations often include:

- Right tenant yet wrong action permission.
- Right role yet not granted permission on the specific document.
- Wrong tenant despite having the same role name.
- Previously valid permission now revoked.
- Same object accessed via another endpoint or download path.
- Service identity having a different scope than the initiator.

Checking only a hidden UI button does not prove the API denies. Nor should you assume everyone in the same tenant can view all objects if policy also enforces document-level permissions.

### 8.3. Data protection and error responses

Inspect places that may contain data even when the operation is denied:

- Response body, headers, and metadata.
- Error messages or diagnostic details returned externally.
- Temporary files or exports generated before the permission check.
- In-scope application logs, integration logs, and audit logs.
- Responses from alternative access paths.

Separate data permitted in access-restricted audit logs from data permitted to be returned to the caller. An object identifier may be needed for internal investigation yet must not be disclosed to someone without permission to know it exists.

Under existence-hiding contracts, compare status codes and response structure between a non-existent object and an object the caller is not allowed to know about. This does not prove absence of leaks via timing, size, or other channels; if those channels are part of risks to address, separate appropriate verification is needed.

### 8.4. Logging and audit

Negative tests must verify both the presence of required traces and the absence of prohibited data.

If an audit event is missing, possible causes include:

- The application never emitted the event.
- The forwarding pipeline failed.
- Querying the wrong source or wrong time range.
- The test harness did not wait for the right observation milestone.
- Correlation ID was not propagated completely.

Analyze root causes and record appropriate results. Do not treat "log not found" as evidence that no action occurred.

### 8.5. Dependency failures and degraded conditions

For an operation requiring permission resolution before creating a job, test scenarios like timeouts and permission service errors using mocked dependencies or controllable mechanisms in the test environment.

The oracle must specify:

- Whether cached permission copies may be used.
- How long copies are considered valid.
- When the operation must be denied.
- Whether pending-verification jobs may be created.
- What status the user and audit system receive.

In the SEC-FAIL-01 example, the chosen policy is denying new exports and creating no jobs. Tests must not mechanically apply that conclusion to every other product feature.

### 8.6. Recovery and untrusted state

If the system has a requirement not to restore revoked permissions, a negative test can restore old backup data and check that the system does not open sensitive paths before reconciling permissions.

A prerequisite is having identified the authoritative permission source post-recovery and the reconciliation process. If that source is unclear, the issue lies in specification or design; do not invent an ungrounded expected outcome.

Similarly, if requirements permit restoring only from integrity-verified backups, use a modified test backup to check that the procedure does not silently use it. Execute only on backups and environments designated for testing.

## 9. Classifying results to avoid false conclusions

A test suite can use the following convention:

| Result | Meaning | Example |
| --- | --- | --- |
| PASS | Required assertions were observed and passed | Request denied properly, no prohibited side effects, and audited |
| FAIL | Observation shows requirement or contract was not satisfied | Returns 403 yet still creates export job |
| ERROR | Test suite or infrastructure failed, preventing proper execution | Cannot create fixture or mock dependency fails to start |
| INCONCLUSIVE | Test ran yet lacks basis to conclude | Unable to determine observation milestone for background state |
| SKIPPED | Test was not executed with a recorded reason | Feature not yet present in the run's test environment |

This is an illustrative convention. Tools may use different names, but the distinction in meaning must be preserved.

Some easily confused cases:

| Observation | Evaluation |
| --- | --- |
| Expected 403 but received 500 | Contract not met; determine product vs environment bug, do not treat as safe denial |
| Received 403 yet document changed | FAIL due to unauthorized state modification |
| Received 401 due to expired fixture token in a test meant to check wrong tenant | Test did not verify the intended wrong-tenant condition |
| Job still pending, no file yet | Does not yet prove the worker denied |
| Test skipped yet pipeline stays green | No evidence exists for the requirement that test covers |
| Both accounts fail to call API due to wrong endpoint | Does not prove permission control |
| Received right error yet body contains document content | FAIL due to data leak |

Not every FAIL is an exploitable vulnerability. For example, an error code deviating from contract may be a compatibility bug. Analyze security impact while still accurately reflecting the verification outcome.

## 10. Evidence and reproducibility

Each result should tie to:

- Requirement ID and test ID.
- Build or artifact version actually tested.
- Related configuration and test-suite versions.
- Environment, permission source, and dependency states.
- Run ID, fixture ID, correlation ID, or job ID as needed.
- Initial conditions and actions performed.
- Expected result, actual result, and individual assertions.
- Time window, observation sources, and limitations.
- Related findings and retest results after remediation.

Store only necessary information; do not store real passwords or real tokens in reports to make them "easy to reproduce." Store fixture references and how to recreate test sessions instead.

When fixing bugs, keep links to failed runs and re-run affected scenarios. A new passing run does not erase the history that a prior version violated the requirement.

Negative test count or code coverage percentage does not by itself show all permission boundaries are covered. Check the matrix of identity, action, resource, state, and access path according to risk.

## 11. Organizing in CI/CD

Tests can be split by layer:

| Layer | Suitable content | Limitations |
| --- | --- | --- |
| Logic or unit | Permission rules, state transitions, invariants | Does not prove middleware, data queries, and integration are right |
| Integration | API with permission store, database, queue, and mocked dependencies | Requires managing fixtures, synchronization, and dependency state |
| Selective end-to-end | Export creation, processing, and download paths in a representative environment | Higher cost and requires explaining differences from target environment |
| Failure or recovery drills | Permission revocation when dependencies fail, old data recovery | Requires suitable environment and observability |

Run stable, high-value tests early, then add verification layers reflecting key boundaries. Do not use isolated logic tests to replace all integration checks.

To keep the suite trustworthy:

- Isolate tenants, data, and test identities per run.
- Use controllable time or synchronization points when needed.
- Do not let one test depend on leftover results from a previous test.
- Keep enough information to distinguish product bugs from test-suite bugs.
- Do not automatically retry repeatedly until green and discard prior results.
- If temporarily disabling a flaky test, record the requirement missing evidence, owner, and reinstatement criteria.

Tests must pass through the exact control layer under evaluation. A denial response at an external gateway may prove that gateway's policy, yet may not verify object-level authorization in the backend. Scope and expectations must be defined per layer.

## 12. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Asserting only error codes | Misses unauthorized data or side effects | Inspect body, state, jobs, files, and related dependencies |
| Using invalid requests to test authorization | Request blocked before the target checkpoint | Keep valid schema and vary the permission condition intentionally |
| Lacking positive controls | Unclear if fixtures or call paths work | Confirm valid case within the same scope |
| Changing only roles, not tenants or objects | Misses resource-level permissions | Build a multi-dimensional matrix |
| Using fixed sleeps for workers | Flaky tests or premature conclusions | Use synchronization points and reliable observation milestones |
| Treating missing files as worker denial | Worker may simply not have run | Wait and check the terminal state of the right job |
| Testing only the UI | Misses direct APIs or other download paths | Follow real architectural entry points |
| Searching a marker in one log and concluding no leak | Conclusion exceeds observation source | List sources and keep limitations |
| Retrying until green | Masks race conditions or loses observability | Keep history and analyze root causes |
| Counting unexecuted tests as passing | Creates an illusion of verification | Separate SKIPPED, ERROR, and missing evidence from PASS |
| Using real data or secrets in fixtures | Increases risk in the test suite itself | Use synthetic data and safe references |
| Having many tests without linked requirements | Unclear which objectives are protected | Trace from requirements and risks to assertions |

## 13. Checklist before accepting negative security tests as passing

- [ ] Source requirement and prohibited behavior are clearly defined.
- [ ] Remaining valid conditions and fixtures have been checked.
- [ ] Positive controls confirm the valid path works.
- [ ] Synthetic test data and isolation scope are appropriate.
- [ ] Request actually reaches the control layer under evaluation.
- [ ] Expected results come from the finalized contract.
- [ ] Assertions cover responses and non-disclosed data.
- [ ] Business state and related side effects are verified.
- [ ] Background processing has synchronization points and reliable observation milestones.
- [ ] Required audit events are checked alongside prohibited data fields.
- [ ] Environment errors, missing observations, and skipped tests are not counted as PASS.
- [ ] Versions, environment, identifiers, and limitations are stored in evidence.
- [ ] Uncovered paths are documented rather than over-generalizing conclusions.
