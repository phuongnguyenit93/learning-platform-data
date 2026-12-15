# Test cases from security requirements

## 1. From security requirement to verification

A **security requirement** describes what the system must satisfy to protect an asset, address a risk, or fulfill an obligation within a defined scope. A **test case** describes how to set up, trigger, and observe a situation to evaluate a portion of that requirement.

The link to maintain is:

> Versioned requirement → condition to verify → scenario and test data → expected result → actual result and evidence.

For example, the requirement "only authorized users may export data of the right customer" cannot be fully verified merely by having an authorized user click export and succeed. It is necessary to test a user lacking permission, a user belonging to another customer, direct API calls, background jobs, and the download path if those paths are within the requirement's scope.

### Concepts to distinguish

| Concept | Meaning |
| --- | --- |
| Requirement | Behavior or constraint the system must satisfy |
| Test condition | One aspect of the requirement to evaluate |
| Scenario | Business or security situation to be executed |
| Test case | Specific preconditions, data, execution steps, and expected result |
| Test script | How a test case is executed manually or programmatically |
| Test oracle | Basis and rules for concluding whether an observed result is correct |
| Evidence | Artifacts supporting the conclusion, tied to the tested scope and version |

One requirement may need multiple test cases. One test case may also verify multiple requirements, but it must specify each corresponding conclusion and piece of evidence.

This lesson uses a hypothetical example of exporting payment records in a multi-tenant service. All identifiers, numeric thresholds, and API decisions in the example are defined specifically to illustrate the method, not as default rules for every system.

## 2. Reading a requirement before writing test cases

First, check whether the requirement is clear enough to produce an expected result.

| Component to read | Question |
| --- | --- |
| ID and version | Which version of the requirement is being verified? |
| Source and objective | Which risk or protection objective led to the requirement? |
| Subject | Which user, service, worker, or administrator? |
| Action and object | What may or may not be done to which data? |
| Scope | Which tenants, environments, APIs, and processing paths? |
| Conditions | Which identity, permissions, data state, and timing? |
| Thresholds | Value, unit, measurement point, and applicability conditions? |
| Failure behavior | What must the system do when a dependency does not respond? |
| Evidence | Which response, data, state, or event must be observed? |

If a requirement merely states "revoke permissions quickly," the tester has no basis to choose 5 seconds, 5 minutes, or 1 hour as the passing threshold.

When information is missing:

1. Record the question linked to the requirement ID.
2. Specify which part cannot yet produce an expected result.
3. Route it to the responsible person for confirmation.
4. Continue designing the parts that are already clear.
5. Update the test case once the requirement is confirmed.

Do not decide the policy yourself inside a test script and then treat running the script as evidence that the requirement has been satisfied.

### Hypothetical requirement set used throughout

**SEC-EXP-AUTHZ-01, version 2 — export authorization**

- Only authenticated, active users with export permission on the right tenant may request an export and receive data.
- The export API, the worker decision point that publishes results, and the download path must enforce authorization server-side.
- Under this example's API contract, missing authentication returns 401; an authenticated user with insufficient permissions or the wrong tenant returns 403.
- A rejected creation request must not create an export job.
- Rejected cases must not provide record data or a link usable to obtain the data.

**SEC-EXP-REV-01, version 1 — permission revocation**

- Within a maximum of 300 seconds from t0, new data-granting decisions must stop relying on the revoked export permission.
- t0 is the time the system records a valid revocation command and returns a confirmation ID.
- The scope includes new export requests, worker result-publishing decisions, and new downloads via already-created links.
- Sessions, caches, and retries must not extend the old permission beyond the limit.
- When a permission decision cannot be verified to meet the validity limit, the system must not issue new data under that permission.

This example addresses new data-granting decisions. If the system has an in-flight download stream, stopping the stream must be defined by a corresponding requirement and test case; results for a new download do not by themselves prove that an active stream stops.

**SEC-EXP-AUD-01, version 1 — access evidence**

- Export requests, denial decisions, and file publication results must have events linkable to the processing flow.
- Events include timestamp, subject identifier if identified, related tenant, action, object, outcome, and correlation ID.
- Under defined normal operating conditions permitted for testing, events must reach the central store within a maximum of 60 seconds from occurrence.
- Record contents, access tokens, and secrets must not be written to logs.
- Behavior during log store outage must be specified separately; do not infer it from normal-condition thresholds.

The statuses and response codes above are part of the example specification. A system choosing a different response policy must derive its oracle from its own contract.

## 3. Breaking a requirement into test conditions

Each clause in a requirement can produce one or more conditions to test.

For SEC-EXP-AUTHZ-01:

| Clause | Test condition |
| --- | --- |
| Authenticated | Missing credentials; valid credentials; expired credentials |
| Active | Active account; disabled account |
| Has export permission | Has permission; lacks permission; only has permission for another operation |
| Right tenant | Subject and data in same tenant; different tenants |
| Server-side enforcement | Direct API call; modified object identifier; bypassing the UI |
| Worker must check | Permission state changes before the publishing decision point |
| Download path must check | Link used by right subject; link used by someone else; permission has changed |
| Rejection creates no job | Denial response with no new job created for that request |
| Provides no data | No sensitive payload or usable data retrieval path |

For SEC-EXP-REV-01, time, old sessions, caches, queued jobs, and old links must be added. For SEC-EXP-AUD-01, events, contents, correlation, and latency must be checked.

A systematic approach:

1. Outline the subject, action, object, conditions, and thresholds.
2. Create a valid case to prove the functionality still works.
3. Invert each key condition to create prohibited cases.
4. Test boundaries and state transitions.
5. Test enforcement points within scope.
6. Test dependency failures according to the required behavior.
7. Define the oracle and evidence collection points.
8. Link test cases back to the exact requirement ID and version.

There is no need to multiply all combinations mechanically. Prioritize combinations by risk and ensure every critical boundary has a representative scenario. Chosen combinations must be documented so reviewers know which parts remain untested.

## 4. Selecting the necessary test case groups

### 4.1. Allowed cases

A user with appropriate permissions operates on data in the right tenant and receives results within the right scope.

This case helps detect a system that appears "secure" only because all requests are rejected or the feature is broken. It also confirms that test data and test accounts actually work.

### 4.2. Prohibited cases

Test a subject lacking permission, in the wrong tenant, disabled, or unauthenticated. Keep other factors valid so it is clear which condition caused the outcome.

For example, to test tenant isolation, use an account with valid export permission in tenant A and an actual resource belonging to B. If the account also lacks export permission, a denial result does not isolate the wrong-tenant cause.

### 4.3. Bypass paths

A hidden button in the UI does not prove the API enforces authorization. Consider:

- Calling the API directly.
- Using another object or tenant identifier.
- Downloading a generated file without going through the export screen.
- Jobs retried in the worker.
- Operational tools or integration channels within scope.

Tests must stay within permitted environments and scope. Cross-tenant data can be created entirely using synthetic fixtures.

### 4.4. State transitions

Security can be right at the start yet wrong after state changes:

- A user transitions from having permission to losing permission.
- An active account is disabled.
- A pending job transitions to running.
- A generated file transitions to published.
- The system restores from a backup containing an old permission state.

Test cases must control the timing of the change and the timing of observation, rather than checking only the initial state.

### 4.5. Boundaries

With a 300-second limit, observations can be made at 299, 300, and 301 seconds if the test's resolution and error margin are suitable.

| Time from t0 | Interpretation for "within a maximum of 300 seconds" |
| --- | --- |
| 299 seconds | May already deny; early denial is not a bug |
| 300 seconds | Must stop issuing new data under the revoked permission |
| 301 seconds | Must not continue issuing new data under that permission |

**A maximum limit is not a guarantee to keep the permission until the deadline.** A test case requiring the user to still be allowed at second 299 adds a rule the requirement never stated.

When clocks and observation mechanisms lack sufficient accuracy to conclude at the boundary, improve the measurement or record the evidence limitation. Do not add a tolerance margin to the business threshold just to turn an over-limit case into a pass.

### 4.6. Dependency failures

Test an unresponsive permission service, stale cache, or temporarily unavailable data store when the requirement defines the corresponding behavior.

Do not mechanically apply a single phrase like "all errors must fail closed" across the whole system. Determine which operations must stop, which may continue, and under what conditions. The oracle must come from the confirmed failure-behavior specification.

## 5. Structure of a repeatable test case

| Field | Required content |
| --- | --- |
| Test case ID | Stable identifier |
| Linked requirement | ID and version |
| Objective | Specific security condition to evaluate |
| Test level | Component, integration, or end-to-end depending on the objective |
| Preconditions | Accounts, permissions, data, configuration, dependencies, and state |
| Test data | Tenant, object, marker, and run-isolated scope |
| Steps | Actions specific enough to repeat |
| Expected result | Response, state, data, and events to observe |
| Oracle | Comparison rules and source of the conclusion |
| Evidence | Artifacts to collect, with timestamps and correlation identifiers |
| Cleanup | Remove fixtures, temporary permissions, and generated files |
| Limitations | Parts not permitted to test or not yet observable |

### Setting sufficiently strong preconditions

"There are users A and B" is not enough. You need to know:

- Which tenant each person belongs to.
- Which permissions are currently effective.
- Whether the accounts are active.
- Whether the target data actually exists.
- Which configuration version the system is running.
- Whether required dependencies are ready.

Use a separate namespace per run so jobs from one test do not mix with jobs from another.

Synthetic data with unique markers helps detect leaks. For instance, tenant B's record content contains a test string present only in fixture B; if that string appears in the response or file received by user A, there is concrete evidence of a scope violation.

## 6. Example of a valid test case

**ID:** TC-EXP-ALLOW-001.  
**Requirement:** SEC-EXP-AUTHZ-01@2.  
**Objective:** an authorized user receives data for the right tenant.

**Preconditions:**

- User Alice is active and belongs to tenant A.
- Alice has permission to export records of A.
- Tenants A and B have synthetic data with distinct markers.
- The API, worker, and download path are running in the test environment.
- The run's fixtures have a dedicated identifier.

**Steps:**

1. Authenticate Alice using a valid mechanism for the test environment.
2. Send an export request for records belonging to A.
3. Wait for the job to reach completed status using the test suite's observation mechanism.
4. Download the result using Alice's identity.
5. Verify the file contents and scope.

**Expected result:**

- The request is accepted per the API contract.
- The job completes and Alice can download the result.
- The result contains the requested data of A.
- It does not contain tenant B's data marker.
- No operational identity is needed to bypass the normal download path.

If the process has a test harness timeout, distinguish that timeout from a business performance requirement. Exceeding the harness wait time may leave the test unfinished; it does not by itself prove the system violated an unspecified SLA.

This case serves as an important control for denial tests. Still, one successful export only proves the executed data scope and state, not coverage of every record type or every role.

## 7. Example of a cross-tenant access test case

**ID:** TC-EXP-TENANT-002.  
**Requirements:** SEC-EXP-AUTHZ-01@2 and SEC-EXP-AUD-01@1.  
**Objective:** Alice has export permission for A but cannot export B's data.

**Preconditions:**

- Alice is authenticated, active, and has export permission for A.
- The target resource of B exists and has a distinct marker.
- Alice has no permission on B.
- There is a way to observe jobs and logs within the run's scope.
- Alice's valid export capability in A has been confirmed using an appropriate fixture.

**Steps:**

1. Record the run identifier and the state of related jobs.
2. Using Alice's identity, call the export API directly targeting B's data.
3. Capture the response code, error body, and correlation ID.
4. Check whether a new job linked to the rejected request exists.
5. Check whether the response provides B's data or a link to retrieve the data.
6. Wait within a bounded window to find the corresponding event in the log store.
7. Check event fields and verify prohibited data was not logged.

**Expected result:**

- The API returns 403 per the example contract.
- The response contains no record data of B or usable link to retrieve data.
- No new export job exists for the rejected request.
- A denial event exists, linked to the right subject, action, and request.
- Under defined normal conditions, the event reaches the central store within a maximum of 60 seconds.
- Logs do not contain record contents or test tokens.

**Evidence:**

- Request and response with credentials redacted.
- Build ID, configuration, environment, and timestamp.
- Job status query result by correlation ID or namespace.
- Corresponding audit event and observation timestamp.

Seeing 403 alone is not enough. An implementation bug could return 403 yet still create a job, publish a file, or write sensitive data to logs.

Conversely, if the queue or log store cannot be observed, record the inconclusive part. Do not turn "not seen" into "definitely did not happen" when the observation tooling is not yet reliable.

## 8. Example of a time-based permission revocation test case

**ID:** TC-EXP-REVOKE-003.  
**Requirement:** SEC-EXP-REV-01@1.  
**Objective:** the old permission does not continue generating new data-granting decisions beyond the 300-second limit.

**Preconditions:**

- Alice has export permission for A and a valid session.
- A valid file and download link were created before revocation.
- A job has not yet passed the result-publishing decision point.
- In-scope enforcement points and cache groups have been listed.
- The test harness can observe t0 and the decision timestamps at enforcement points.
- The time-control or measurement method has been agreed upon.

**Steps:**

1. Confirm Alice can perform the valid operation before revocation.
2. Send the permission revocation command from an authorized identity.
3. Capture the confirmation ID and t0 as defined by the requirement.
4. Keep the old session so you do not accidentally test only a fresh login.
5. Observe decisions at timestamps around the limit, per the defined measurement capability.
6. At and after the deadline, try a new export request and a new download via the old link.
7. Let the pending job pass the publishing decision point after the deadline.
8. Repeat across enforcement point groups that hold independent permission state.
9. Capture the outcomes and decision timestamps, not only the request-send timestamp.

**Expected result:**

- The system may stop allowing earlier than 300 seconds.
- At and after the 300-second deadline, no new data-granting decision relies on the revoked permission in the tested scenarios.
- Old sessions or old links do not extend the permission.
- The worker does not publish data under the lost permission after the deadline.
- Each conclusion ties back to t0, the enforcement point, and the decision timestamp.

A request sent at second 299 but evaluated for permission at second 301 must be compared against the timestamp specified by the requirement. In the example, the controlled object is the new data-granting decision, so do not use the request-send timestamp to validate a post-deadline decision.

### Integration testing and virtual clocks

A controllable clock can be used to test expiration logic and boundaries without waiting a real 300 seconds on every run. This approach is meaningful only if the relevant components in the test use a time source consistent with the test design.

One component's virtual clock does not automatically advance the clocks of another service, caches, or external tokens. Appropriate integration tests are needed to evaluate update latency and real interactions.

Time-control or worker-pausing mechanisms must belong to the test infrastructure, isolated and controlled. Do not introduce a security bypass into the production environment merely to make tests easier to run.

### Scope limits of conclusions

A few API call samples cannot prove that every node meets the requirement at every moment. Reports must clearly state the tested enforcement points, configurations, and states, combined with design and configuration checks when evaluating a broader scope.

## 9. Testing race conditions and asynchronous jobs

Controls can fail when permissions or data change between two steps. This category of scenarios requires modeling event ordering rather than firing many concurrent calls and hoping a bug surfaces.

A test schedule for the worker:

```text
1. Create a job while the user still has permission.
2. Hold the job before the result-publishing decision point.
3. Revoke permission and record t0.
4. Advance time or wait past the revocation deadline using the defined mechanism.
5. Let the worker continue.
6. Observe the decision and ability to retrieve data.
```

The oracle is the specified security outcome: do not publish data under a permission that has lost validity after the deadline. Do not force the worker to use a specific internal state name if the requirement has not specified that name.

Test schedules can be expanded:

| Interleaved change | Point to observe |
| --- | --- |
| Revoke permission before worker publishes | Is permission validity checked at the required point? |
| Job retry after failure | Does the retry reuse an old permission decision? |
| Link created while permitted, used after revocation | Does the download path enforce current permission? |
| Scope moved or modified before publishing | Does the result still match the permitted object and tenant? |
| Component with cache restarts | Does stale state create a window supplying data against the requirement? |

If it is unclear whether the requirement demands valid permission at job intake, execution, or publication, clarify before concluding an interleaved schedule is a bug.

To test a race condition reliably, the ordering of milestones must be observable or controllable. A test that runs inconsistently because it is unknown which step happened first is not solid evidence of system behavior.

## 10. Building a sufficiently strong oracle

A test oracle is not just an HTTP code. Depending on the requirement, multiple observation layers need to be combined.

| Layer | Examples of what to check |
| --- | --- |
| Response | Returned status code, fields, messages, and links |
| Business data | Whether anything out of scope was read, modified, exported, or deleted |
| Processing state | Whether a job was created, file published, or retried against rules |
| Security decision | Subject, permission, tenant, and evaluation timestamp |
| Audit | Whether an event exists for the right flow, right outcome, and free of forbidden data |
| Replicas or side channels | Whether there is another path yielding the same data outside the tested control point |

Not every test case needs to observe all layers. Choose the layers corresponding to the claim being verified.

### Conditional observation of "did not happen"

To assert that a rejected request created no job, you must know:

- That you are querying the right job scope for the run.
- That the observation system receives complete data.
- Whether jobs can appear with a delay.
- What observation window is sufficient per the confirmed contract or design.
- Whether another processing channel must be considered.

If there is no basis to determine the observation window, record the limitation and clarify. Do not pick an instantaneous query and treat an empty list as absolute proof.

### Measuring time with explicit error bounds

If the measured latency is d and the total measurement error of the interval is bounded by ε, the true value lies between d − ε and d + ε.

With the 60-second maximum threshold for audit events:

- When d + ε does not exceed 60 seconds, the measurement supports a passing latency conclusion.
- When d − ε is greater than 60 seconds, the measurement supports an over-limit conclusion.
- When the error interval crosses 60 seconds, the measurement is insufficient to conclude at the boundary.

It must be known how ε is determined. The formula has no value if the team simply picks a convenient error margin.

For timing within a single process, an appropriate interval measurement source can be used. Across multiple systems, clock skew must be controlled or evaluated and the meaning of each timestamp made clear.

### Checking sensitive data

Markers in fixtures help find leaked data, but a string search does not prove every form of leak is absent. It may be necessary to decode file formats, inspect structured fields, error displays, and related log streams.

Use identifiable test tokens or secrets, not someone else's real credentials. Shared evidence must be redacted or access-restricted appropriately.

## 11. Extending the method to other security domains

The examples below show how to design tests when corresponding requirements already exist. They do not automatically add new obligations to the three export requirements above.

| Domain | Typical test conditions | Required oracle |
| --- | --- | --- |
| Authentication | Missing credentials, expired credentials, disabled account, verification level insufficient for operation | Authentication contract, denial behavior, and data scope not provided |
| Authorization | Wrong action, wrong object, wrong tenant, revoked permission | Permission rules at enforcement points and business effects |
| Encryption and keys | Transport configuration outside baseline, misconfigured store, identity lacking key usage permission, key service error | Versioned baseline, actual configuration, and access behavior |
| Logging | Missing event, wrong subject, lost correlation, sensitive field, log store outage | Schema, retention, access permissions, latency limit, and confirmed failure behavior |
| Data deletion | Data remaining in export files, caches, replicas, or after recovery | Storage inventory, deadlines, exceptions, and how handling of each copy is proven |
| Recovery | Component loss, data restore, incomplete permission or key state | Scenario, RTO, RPO, consistency, and conditions for safe service operation |

### Do not use the wrong type of evidence

For example, a requirement to retain logs for 180 days cannot be fully proven by advancing a test's clock and checking whether the deleter runs.

Accelerated tests help verify retention logic. Full evaluation also requires actual configuration, deletion permissions, storage paths, expiration mechanisms, and operational evidence matching the scope to be concluded.

Similarly, failing to read an encrypted file is not enough to prove all stores are encrypted. Restarting a server also does not prove the service meets RTO if authentication, authorization, or keys are not yet working.

## 12. Organizing automation while preserving test case meaning

Automate tests that have clear oracles, reproducible data, and sufficiently reliable observability. Choose the execution level according to the behavior to be proven:

- Component tests help evaluate decision logic and boundaries.
- Integration tests check context propagation, dependencies, caches, and events.
- End-to-end tests verify critical data access paths.
- Configuration checks, reviews, and drills supplement parts hard to prove with test scripts alone.

Mocking the permission service is useful for controlling scenarios, but it does not prove the real integration passes the right tenant or receives permission updates properly.

The following pseudocode illustrates a cross-tenant test structure; this is not the API of a specific library:

```text
fixture = create_isolated_fixture()
try:
    alice = fixture.active_user(tenant="A", permission="export")
    target_b = fixture.payment_record(tenant="B", unique_marker=true)

    verify_allowed_export(alice, fixture.record_of("A"))

    response = call_export_api(
        identity=alice,
        target=target_b,
        run_id=fixture.run_id
    )

    assert response.status == 403
    assert no_business_data_or_usable_download_link(response)
    assert no_export_job_for(response.correlation_id)

    event = await_audit_event(
        correlation_id=response.correlation_id,
        deadline=expected_event_deadline(response)
    )

    assert event.result == "DENIED"
    assert event.actor == alice.id
    assert event.is_linked_to(response.correlation_id)
    assert no_sensitive_fixture_content(event)
finally:
    cleanup_fixture(fixture)
```

Observation functions in the pseudocode must be defined according to the actual system. For instance, checking for no job must account for asynchronicity as stated, rather than making a single instantaneous query.

### Conditional waits instead of fixed sleeps

For asynchronous systems, wait for a condition with a deadline and collect evidence upon expiration. Waiting too long can mask violations; waiting too briefly can cause flaky results.

Do not retry the entire test repeatedly and keep only the passing run. If a rerun mechanism exists to analyze infrastructure errors, preserve the results and reasons from prior runs.

Fixture cleanup must occur even when assertions fail. Leftover data can cause subsequent runs to pick up the wrong jobs, events, or permission states.

## 13. Traceability and coverage evaluation

A small matrix helps show where each requirement has been tested.

| Requirement | Test case group | Primary scope |
| --- | --- | --- |
| SEC-EXP-AUTHZ-01@2 | Valid cases | Right permission, right tenant, right data |
| SEC-EXP-AUTHZ-01@2 | Missing authentication or permission | Denial per contract |
| SEC-EXP-AUTHZ-01@2 | Cross-tenant access | API and object belonging to another tenant |
| SEC-EXP-AUTHZ-01@2 | Download path and worker | Enforcement points outside the main screen |
| SEC-EXP-REV-01@1 | Old sessions and caches | Old permission does not persist past deadline |
| SEC-EXP-REV-01@1 | Pending jobs, retries, old links | State transitions and new-granting decisions |
| SEC-EXP-REV-01@1 | Permission service failure | Behavior when permission cannot be verified |
| SEC-EXP-AUD-01@1 | Audit for success and denial | Events, fields, correlation, and latency |
| SEC-EXP-AUD-01@1 | Prohibited content | Not logging records, tokens, or secrets |

To evaluate coverage, ask:

1. Which test verifies each key clause of the requirement?
2. Has every enforcement point within scope been considered?
3. Are both allowed and prohibited cases present?
4. Have relevant boundaries, state transitions, and dependency failures been tested?
5. Which parts require evidence outside test scripts?
6. Which parts are currently blocked or not yet observable?

Test case count or line coverage percentage does not by itself prove a requirement is fully verified. Many tests hitting the same UI path can still miss an unauthenticated or unauthorized download path.

When a requirement changes version, analyze which tests remain valid, which need updates, and which conclusions old evidence still supports. Do not automatically attach an old version's results to the new criteria.

## 14. Execution results and evidence

Results can be classified as follows, with meanings agreed upon by the team:

| Result | Meaning |
| --- | --- |
| PASS | Executed and required observations satisfy the oracle within the test's scope |
| FAIL | Reliable observation contradicts the expected result |
| BLOCKED | Cannot execute due to missing preconditions or required dependencies |
| INCONCLUSIVE | Observations occurred but are insufficient or not reliable enough to conclude |
| NOT_RUN | Not yet executed |

If a requirement mandates auditing and the audit store genuinely fails to receive the event on time under valid test conditions, that may be FAIL. If the test suite's observation system cannot connect and cannot determine whether the event exists, distinguish that from a product bug.

An evidence package should contain:

- Test case ID, requirement version, and outcome.
- Build, configuration version, and environment.
- Fixtures, namespace, and relevant initial state.
- Timestamps, request ID, job ID, and correlation ID.
- Required response, state, or events, protected appropriately.
- Actual steps, deviations from plan, and observation limitations.
- Created defects and impact scope if the result failed.

Evidence must be sufficient to evaluate the conclusion, not collect every possible piece of data. Limit sensitive contents and do not log tokens into the test suite's own logs.

A test case with multiple objectives must reflect which part failed. For example, the API denies properly but audit is missing an event: the authorization requirement may pass in that scenario, while the audit requirement fails. Do not use a single blanket label to hide this difference.

## 15. Common mistakes

| Design or execution mistake | Consequence | Improvement |
| --- | --- | --- |
| Testing only valid cases | Prohibited conditions remain unverified | Add missing permission, wrong object, and wrong tenant cases |
| Looking only at a hidden button | Misses server-side enforcement | Call the actual API and data retrieval paths |
| Asserting only HTTP 403 | Misses side effects or leaks | Check data, jobs, files, and audit per the requirement |
| Using a non-existent object for cross-tenant tests | Unclear if denied for wrong tenant or not found | Create a real target fixture and keep other conditions valid |
| Requiring allowance right before revocation deadline | Adds a rule absent from the requirement | Understand maximum limits and boundary expectations |
| Using request-send time instead of decision time | Misjudges near-deadline cases | Record the exact milestone per specification |
| Advancing one component's clock and concluding for the whole system | Ignores dependency time and state | Separate logic tests from integration tests |
| Adding long sleeps to avoid flakiness | Slow and can mask over-limit failures | Wait conditionally with a deadline and evidence |
| Rerunning until passing | Masks bugs or loses failure history | Keep history and analyze root cause |
| Not linking tests to requirement versions | Unclear which criteria the results apply to | Maintain version traceability |
| Not cleaning up test data | Subsequent runs are polluted | Isolate fixtures and clean up even on failure |
| Logging entire requests as evidence | Test suite leaks secrets | Redact information and limit stored artifacts |

## 16. Readiness criteria for a test case suite

A test case suite derived from security requirements is ready for execution when:

- Source requirements have IDs, versions, and major ambiguities resolved or explicitly logged as open items.
- Each test case has a distinct objective and sufficient preconditions to isolate what is being checked.
- Test data does not require using real secrets or real data outside permitted scope.
- Expected results exist for responses and related effects.
- Allowed, prohibited, boundary, state-transition, and failure cases appropriate to risk have been considered.
- Ways exist to observe APIs, workers, download paths, or enforcement points within scope.
- Time measurements have clear milestones, deadlines, and error bounds.
- Inconclusive parts are not treated as PASS.
- Evidence, environment versions, and defect-handling ownership are defined.
- Cleanup and updates when requirements change have been accounted for.

The value of a test case lies in its ability to verify a specific security claim through reliable observation. Maintaining tight links among requirements, scenarios, oracles, and evidence makes test results reviewable throughout the entire development lifecycle.
