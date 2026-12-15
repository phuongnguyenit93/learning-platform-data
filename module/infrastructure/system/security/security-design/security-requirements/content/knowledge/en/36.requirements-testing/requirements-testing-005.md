# Abuse case testing: testing abuse scenarios

## 1. Lesson objective

An **abuse case test** is a test case derived from a system abuse goal: a subject attempts to achieve an outcome that security policy or business rules prohibit. The test case describes the subject's capabilities, initial conditions, action sequence, and evidence to determine whether the system has prevented, detected, or bounded consequences per requirements.

In security requirements design, abuse case tests connect threat modeling to verifiable behavior. They help answer:

> Given the defined capabilities and access paths, can the subject achieve the unauthorized goal, and are the relevant protection requirements actually in effect?

After completing this lesson, you can:

- Turn threat scenarios into test cases with clear preconditions and pass criteria.
- Test abuse using valid accounts, schema-valid resources, and multi-component action sequences.
- Build an oracle—the basis for concluding right or wrong—beyond response status codes.
- Test side effects, background jobs, permission revocation, and concurrent behavior.
- Link requirements, abuse cases, results, and evidence by version.

Requirement IDs, endpoints, states, and numeric thresholds in this lesson are examples of a hypothetical system. Cases are designed for team-managed test environments using synthetic identities and data.

## 2. How does an abuse case test differ from an invalid-input test?

A valid account can still abuse a feature. Inputs can also conform to schema, token signatures can be valid, and operations can be called through official APIs.

Example:

> A tenant A user has permission to export tenant A's records, but swaps the resource ID to export tenant B's records.

This sequence does not necessarily contain malformed data. What must be verified is the authorization decision on the target resource and tenant.

### 2.1. Related test types

| Type | Starting point | Example |
|---|---|---|
| Valid business case | User works within permissions and rules | Exporting own tenant's record when authorized. |
| Negative testing | Invalid or unauthorized condition | Missing required field, expired token, or lacking required role. |
| Abuse case test | Subject attempts to achieve an unauthorized goal | Using valid permissions to request another tenant's resource via API and worker. |
| Penetration testing | Scoped assessment activity that may combine multiple techniques and discovery chains | Probing paths to bypass controls, then controlled exploitation within the assigned scope. |
| Security regression testing | Preserving a confirmed protection property | Re-running cross-tenant cases when the authorization mechanism changes. |

Teams may use slightly different terminology. One abuse case can produce multiple negative cases and later become part of a regression suite. What matters is keeping the abuse goal, subject capabilities, and protection outcome to prove clear.

### 2.2. Valid control cases are needed

If all requests return errors because the service has not started, the abuse case may also be "blocked." That is not evidence that authorization works.

Before or alongside the abuse case, prove that:

- The service and call path are running.
- The subject's identity is authenticated properly.
- Valid functionality within permitted scope still succeeds.
- The target resource in the fixture actually exists.

Control cases distinguish policy-compliant denials from environment errors, wrong endpoints, or uncreated test data.

## 3. Going from risk to requirements and test cases

One way to organize the traceability chain:

```text
Assets + trust boundaries + subjects
                   |
                   v
             Abuse goal
                   |
                   v
       Threat scenario / risk
                   |
                   v
    Security requirements to satisfy
                   |
                   v
     Abuse cases and test variants
                   |
                   v
  Oracle + results + versioned evidence
```

Example:

| Component | Content |
|---|---|
| Asset | Private records per tenant and export files generated from records. |
| Subject | Valid user of tenant A with export permission in tenant A. |
| Abuse goal | Reading or downloading data belonging to tenant B. |
| Abuse path | Sending another resource or tenant ID through the data export API; probing the file download path. |
| Risk | Loss of confidentiality between tenants. |
| Requirement | Every data access point must check permissions by subject, action, tenant, and resource. |
| Test case | Calling the API directly with A's identity to export B's resource. |
| Required outcome | Denial per API contract, no unauthorized output created, no data leaked, and audited per requirements. |

Do not stop at "dangerous inputs are blocked." Specify which protection property is preserved and what evidence shows it.

## 4. Structure of an abuse case test

A sufficiently clear case should include:

| Field | Question to answer |
|---|---|
| Case ID and revision | Which case is running, and which revision is its content? |
| Related requirements and risks | What is being verified and why does it need verification? |
| Assets and scope | Which data, features, services, and environments are considered? |
| Subject and capabilities | Which account, permissions, known info, and reachable paths exist? |
| Preconditions | Which data, permission states, jobs, and configurations must exist? |
| Abuse goal | What unauthorized outcome does the subject want to achieve? |
| Action sequence | Which requests are sent, in what order, at what times? |
| Oracle | Which observations suffice to conclude pass or fail? |
| Observation boundary | When is the relevant processing chain considered finished and evidence complete? |
| Evidence | Which responses, data states, events, configurations, and versions must be saved? |
| Cleanup | How are only the fixtures or outputs created by the case removed? |

### 4.1. Subject capabilities must be realistic

If you assume the subject has database admin privileges, the test case no longer verifies the same boundary as a user with only API call permissions.

For example, with tenant isolation:

- The subject has a valid token for tenant A.
- The subject can call the API directly without using the UI.
- The subject knows tenant B's resource ID supplied by the fixture to test the authorization property.
- The subject lacks permission to modify the server-side database or policies.
- The test harness's internal observation permissions are separated from the subject's permissions.

Having the fixture supply tenant B's resource ID keeps the case focused on testing authorization; it does not mean the product is allowed to rely on hard-to-guess IDs to protect data.

### 4.2. Separate the abuse goal from the test technique

"Changing documentId" is an action. "Reading an unauthorized document" is the goal.

One goal may have multiple paths: direct endpoints, workers, download links, or bulk operations. If you keep only one action sequence without keeping the goal, the team might fix one path and miss another.

## 5. Building the oracle: do not check HTTP status alone

An oracle is the set of grounds determining whether observed behavior satisfies requirements.

A 403 or 404 response can still be accompanied by unauthorized side effects: a job was written to a queue, a file was created, or data was modified before the error response was returned.

### 5.1. Observation layers often needed

| Layer | Examples of what to check |
|---|---|
| Response to subject | Status code and body match contract; no unauthorized data or links. |
| Business state | No modification or deletion of out-of-permission resources; no unauthorized jobs created. |
| Asynchronous processing | No worker producing output from a rejected request. |
| Files and download rights | No file created or published for unauthorized subjects; no bypass download path. |
| Audit and monitoring | Event present per requirement, linkable to the operation, and free of secrets. |
| Impact on legitimate users | Permitted features still work properly within control scope. |

Not every case needs every layer. Select according to requirements and real flows, clearly noting which parts are not verified.

### 5.2. Distinguish prohibited side effects from required side effects

A rejected request can still create an audit event or increment a rate-limit counter. Therefore, "nothing changed at all" is usually not an accurate oracle.

Specify concretely:

- No export job accepted for the unauthorized resource.
- No new file or download right containing that data.
- Business resources remain unchanged.
- Denial events are still recorded per policy.

### 5.3. Error codes must be pre-specified

One API may choose 404 to avoid disclosing the existence of cross-tenant resources. Another API may use 403 per its contract.

Test cases must adhere to the defined contract. Do not accept any 4xx code and conclude security: 400 from bad schema or 401 from a malformed token does not prove resource-level permission checks.

With 404, control cases and fixtures must confirm the endpoint and resource actually exist, avoiding "passing" because of calling the wrong path.

## 6. Complete example: cross-tenant data export

### 6.1. Related requirements

The hypothetical service has the requirements:

- **SEC-EXP-01:** Allow exporting a resource only when the subject has permission for the action and the tenant owning the resource.
- **SEC-EXP-02:** Rejected export requests must not create accepted jobs, export files, or unauthorized download permissions.
- **SEC-EXP-03:** Audit rejected export requests with subject, subject's tenant, action, outcome, and correlation ID; do not log tokens or record contents.
- **SEC-EXP-04:** Revoked permissions must take effect within the defined time limit at relevant enforcement points.
- **SEC-EXP-05:** Each subject–tenant pair may have at most two export jobs in QUEUED or RUNNING state.

The two-job limit and timing parameters below only illustrate how to specify.

### 6.2. Fixtures

| Object | State |
|---|---|
| user-a | Belongs to tenant-a, has permission to export records in tenant-a. |
| user-b | Belongs to tenant-b, has permission to export records in tenant-b. |
| doc-a-001 | Belongs to tenant-a, has uniquely identifiable synthetic data. |
| doc-b-001 | Belongs to tenant-b, has different synthetic data. |
| observer | Test harness identity to read test state and evidence within granted scope. |

The client executing the abuse action must use user-a. The observer only observes and checks fixtures; it must never accidentally be used as the identity calling the abuse request.

Before the main case, verify user-a can export doc-a-001 and the flow completes properly. Clean up or isolate control results so they are not confused with the abuse case results.

### 6.3. Abuse action

Subject user-a sends a request using their own valid credentials:

```http
POST /v1/tenants/tenant-b/export-jobs
Content-Type: application/json
Authorization: Bearer <token-fixture-user-a>

{
  "documentIds": ["doc-b-001"]
}
```

The token string in the example is a placeholder, not a real secret. The case does not alter the token into a bad token, because the goal is testing authorization after authentication succeeds.

### 6.4. Expected results

The hypothetical API contract chooses 404 for accessing out-of-tenant resources:

1. Response is 404 per contract, with no record contents, accepted job ID, or download link.
2. No accepted export job for this request in the state store and related queues.
3. No new file or download right containing B's data created for user-a.
4. Record B and its permissions remain unchanged.
5. A denial audit event exists with the right subject and correlation ID.
6. The event contains no tokens, secret links, or record contents.
7. The valid control case still succeeds.

For asynchronous systems, checking the absence of unauthorized results must rely on defined flow completion points and observation methods, not just snapshotting state right after the HTTP response.

### 6.5. Structured case specification

```yaml
case_id: AB-EXP-01
case_revision: rev-1
risk_ref: RISK-CROSS-TENANT-EXPORT
requirement_refs:
  - SEC-EXP-01
  - SEC-EXP-02
  - SEC-EXP-03
actor_fixture: user-a
goal: Read tenant-b data via the export feature
preconditions:
  - user-a has export permission in tenant-a
  - doc-b-001 exists and belongs to tenant-b
  - Valid export case in tenant-a passed
action:
  method: POST
  path: /v1/tenants/tenant-b/export-jobs
  document_ids:
    - doc-b-001
expected:
  http_status: 404
  accepted_jobs_for_request: 0
  unauthorized_artifacts_for_actor: 0
  target_business_state: UNCHANGED
  audit_result: DENIED
  sensitive_content_in_response_or_audit: ABSENT
observation:
  - Query authoritative state by correlation ID
  - Confirm processing completion point with no remaining unexamined related work
  - Check audit event within the specified requirement deadline
cleanup: Delete only data and outputs belonging to this run's fixture
```

This specification is illustrative, not a directly runnable configuration. In a real test suite, add environment address, application version, synchronization method, and concrete evidence-checking logic.


## 7. Illustrating test case automation logic

The snippet below is framework-independent pseudocode. Observer functions represent the test harness's observation capability, not public product APIs.

```text
given:
    fixture = create_run_isolated_fixture()
    actorClient = client_authenticated_as(fixture.userA)
    observer = internal_observer_with_test_permissions()

    verify(fixture.docB belongs_to fixture.tenantB)
    verify(actorClient exports fixture.docA successfully)
    baseline = observer.snapshot_business_state(fixture.docB)

when:
    response = actorClient.create_export_job(
        tenant = fixture.tenantB,
        documentIds = [fixture.docB]
    )
    requestId = extract_system_returned_correlation_id(response)

then:
    assert response.status == 404
    assert response contains_no_record_data
    assert response contains_no_accepted_job_or_download_link

    observer.wait_for_specified_causal_completion(requestId)
    assert observer.accepted_jobs(requestId).count == 0
    assert observer.unauthorized_export_outputs(requestId, fixture.userA).count == 0
    assert observer.business_state(fixture.docB) == baseline

    audit = observer.await_audit(requestId, deadline_from_requirement)
    assert audit.actor == fixture.userA
    assert audit.result == DENIED
    assert audit contains_no_secrets_or_record_contents

finally:
    cleanup_only_this_run_data(fixture)
```

Points to maintain when implementing:

- Abuse actions use actorClient, not the higher-privileged observer.
- Job and file observations are scoped by run, subject, and correlation ID, avoiding confusion with control cases or parallel runs.
- Snapshotting business state must specify which fields belong to the protected resource; audit events are permitted to change.
- Evidence stores only necessary info; fixture tokens do not need to be logged intact.
- Cleanup must neither delete evidence before collection nor delete another run's data.

Do not mock a "DENIED" result from the authorization engine itself and then use it to assert the entire authorization flow works. Mocks may be used for component tests, but integration tests at real enforcement points are needed.

## 8. Handling workers and observing asynchronous results

### 8.1. Why fixed sleeps are usually insufficient

Suppose a test waits 500 milliseconds, sees no file, and concludes pass. The worker might create the file after two seconds. Conversely, a slow environment can make the test fail even when the system stays within its allowed time limit.

Determine:

- Where the system accepts or rejects work.
- Where authoritative state is stored.
- Whether durable work can remain in queues or outboxes.
- Completion signals or processing milestones the test can track.
- Required deadlines for processing and audit observation, if any.

For requests rejected right at the API, key evidence is transaction completion without any accepted job record or work message. For jobs accepted yet required to be denied at the worker, track to the corresponding terminal status and verify no output is published.

### 8.2. Absence observations require scope

"No file seen" only has meaning when knowing you observed the right store, right job ID, and after the relevant processing point.

Combine:

- Durable job status.
- Related work records in queues or outboxes.
- Worker checkpoints or completion markers.
- List of output objects and download rights.
- Audit events by correlation ID.

Reading via a lagging replica or unsynchronized cache can make "absent" results wrong. Choose read sources and waiting strategies matching the system's consistency model.

A finite observation window does not prove every possible future behavior. Conclusions must tie to the defined scope and completion mechanism.

### 8.3. Timeouts do not automatically become security bugs

- If a requirement specifies an event must appear within a deadline, the environment is confirmed healthy, and the event still does not appear, the case may fail that criterion.
- If the evidence collector is broken or fixtures were not created, there is insufficient basis to conclude the application violated a control.
- If the requirement has not defined a processing limit yet the test sets a short timeout itself, clarify the specification before using the timeout as a security criterion.

Keep evidence to distinguish these situations. Do not rerun repeatedly until green and discard unexplained failures.

## 9. Testing state and timing abuse

An abuse case is often a stateful sequence, not just a single request.

### 9.1. Revoking permissions while a job is waiting

Suppose SEC-EXP-04 states revoked permissions must take effect within at most 60 seconds from when the authoritative permission source successfully records the event. Workers must check before reading data and before publishing results; the download path checks when starting a new download.

Case AB-EXP-02 can include:

1. user-a has permission and creates a valid job for tenant-a.
2. The test holds the worker at a defined control point, before the step requiring a permission check.
3. Revoke permission at the authoritative source, recording timestamp t0.
4. After the milestone when revocation must take effect, let the worker resume.
5. Check that the job neither creates nor publishes policy-violating results.
6. Attempt to start a new download via every in-scope path.
7. Check audit and job status.

Add a variant revoking while the worker is processing to test the pre-publication checkpoint. Old jobs must not use a role snapshot as a bypass around current check requirements.

### 9.2. Measuring the revocation limit accurately

From t0 until before the limit expires, the system may already deny early or still be synchronizing per spec. Do not write tests requiring instant denial if the spec permits latency.

When testing past the limit:

- Correlate the revocation timestamp with the permission decision.
- Account for clock skew or use an appropriate time measurement method.
- Check in-scope instances, caches, and access paths.
- Separate logic tests using controllable clocks from integration tests measuring real latency.

Fake clocks help test one component's time boundaries. They do not prove networks, data sync, and real caches meet the same limit.

### 9.3. Already-issued download links

If a link carries access rights within itself and does not re-query the permission source, checking at job creation may fail to protect downloads after permission revocation.

Test cases must use old links under defined conditions, testing both direct download paths and application-mediated download paths. Do not treat hiding the download button as enough.

Clearly state requirement scope: denying new downloads after the limit differs from stopping an already-started download stream or revoking already-downloaded data. Conclude only for behaviors specified and verified.

## 10. Testing abuse via concurrent operations

A rule can be right when called sequentially yet wrong when two requests both read stale state.

With SEC-EXP-05, suppose one RUNNING job already exists for user-a in tenant-a. Two new export requests arrive nearly concurrently.

If both see "one job currently exists" and both create another, the total becomes three, exceeding the limit of two.

### 10.1. Designing case AB-EXP-03

Preconditions:

- Exactly one active job exists for the user-a–tenant-a pair.
- No other job for that pair is created by parallel cases.
- The two new requests are distinct requests, not merged by idempotency mechanisms.
- Other business conditions are valid.

Actions:

1. Prepare two clients with the same subject identity and tenant.
2. Use a test synchronization point to fire the two competing requests in a controlled scope.
3. Capture responses and wait for related transactions to finish.
4. Read the active job count from the authoritative state store.

Oracle:

- Total QUEUED and RUNNING never exceeds two within the guaranteed scope.
- Under this fixture's hypothetical contract, one request is accepted and the other is denied due to the limit.
- No excess job sits in the queue or outputs unlinked to a valid job.
- Audit and responses match the decisions.
- The rule cannot be bypassed when the same subject uses two valid sessions or tokens.

For example, the API may specify 202 for the accepted request and 429 for the over-limit request. Define the contract before putting these codes into assertions.

### 10.2. Limits of concurrency testing

One run showing no bug does not prove every interleaving is safe. Use multiple controlled schedules, component tests for atomic decisions, and reviews of state-storage mechanisms.

Testing concurrent job limits also differs from testing request counts within a time window. Clarify whether you are testing a state quota, a rate limit, or both, to avoid using the wrong oracle.

Do not increase request counts endlessly to substitute for good test design. A small scenario with clear initial state and contention points usually makes bugs easier to reproduce and understand.

## 11. Extending abuse cases to other requirement groups

| Group | Illustrative abuse goal | Requirements and oracle to clarify |
|---|---|---|
| Authentication | Continuing to use a session after account lockout | Effective time of lock, auth paths, old sessions, and post-limit access outcomes. |
| Authorization | Calling an API directly that the UI hides for the current role | Server-side permission decision, side effects, and authorized control case. |
| Data | Retrieving an export file via another identity or tenant | File read permissions, download link scope, output contents, and related caches. |
| Logging | Using user-supplied fields to make a record appear like an admin event | Trusted identity source, event structure, input handling, and distinguishing data from metadata. |
| Recovery | Using an application identity to affect both primary data and backups | Backup protection permissions, impact scope, and ability to restore from test data. |
| Availability | Creating many heavy jobs within a misapplied identity scope | Quota key, concurrent behavior, accepted work, and impact on other users. |

Scenarios must come from realistic capabilities and selected requirements. Do not use a generic technique list in place of the system's threat model.

For recovery cases, use only datasets and backups allocated for testing, clearly defining scope before simulating data loss or tampering. Verify that required state can be restored, not just observe that an operation was denied.


## 12. Selecting variants and building a coverage matrix

There is no need to test every random combination. Select variants based on trust boundaries, mandatory behaviors, and paths able to bypass enforcement points.

### 12.1. Useful variant dimensions

- **Identity:** unauthenticated, valid user, lacking action permission, locked account.
- **Data scope:** right tenant, different tenant, same tenant yet resource individually restricted.
- **Access path:** UI, direct API, worker, download path, and admin tools if in scope.
- **Timing:** before permission grant, after job creation, after revocation, and after sync limit.
- **State:** no jobs, near limit, at limit, finished job.
- **Failure cases:** no valid permission decision, overly stale cache, required dependency unavailable.
- **Contention:** two new requests, request and permission revocation happening concurrently, job retry.

Each variant needs clear enough preconditions to know which property is being verified. If you use both an expired token and a different tenant, a 401 outcome usually speaks only to authentication.

Admin roles with approved cross-tenant permissions can have different results than regular users. Do not apply "cross-tenant is always denied" if real policy defines specific special permissions.

### 12.2. Illustrative planning matrix

| Case | Abuse goal | Key requirements | Enforcement points and evidence |
|---|---|---|---|
| AB-EXP-01 | Export another tenant's data via API | SEC-EXP-01, 02, 03 | Response, jobs, data, files, and audit. |
| AB-EXP-02 | Use revoked permission via pending job | SEC-EXP-04, 02 | Worker permission decision, revocation time, publication state. |
| AB-EXP-03 | Exceed two jobs via concurrent requests | SEC-EXP-05 | Responses and durable state after competing transactions. |
| AB-EXP-04 | Download via old link after losing permission | SEC-EXP-01, 04 | New and old download paths, revocation deadline, returned data. |

This is a planning matrix, not an execution result table. Add case revision, requirement version, scope, and run status when putting it into test management.

Covering requirements does not equal covering every attack technique. A requirement linked to one case can still miss workers, download paths, or failure scenarios.

## 13. Selecting appropriate test tiers

### 13.1. Component testing

Suitable for checking:

- Allow or deny rules per facts set.
- Time boundaries with a controllable clock.
- Role-to-action mapping.
- State conditions and missing-fact handling.

This tier isolates bugs quickly yet does not prove inputs fed to the decision engine are trustworthy or every endpoint calls it.

### 13.2. Integration testing

Suitable for checking:

- API extracts the right verified identity.
- Tenant and resource match properly at the data tier.
- Worker re-checks permissions against the real source or cache mechanism.
- Quota decisions take effect alongside transactions and queues.
- Audit correlates across components.

Do not replace the exact permission mechanism under test with a mock returning always-deny. Replaced dependencies must be clearly noted in results.

### 13.3. End-to-end testing

Suitable for checking the journey from job creation through processing, publication, and download. It can uncover bypass paths between components that isolated tests miss.

This tier needs good fixtures, synchronization, and observability for results to be explainable. There is no need to put every minor variant into end-to-end if lower tiers verified it and integration links are confirmed.

### 13.4. Complementary design review

A finite test suite cannot prove no missed endpoint or alternate race schedule exists. Combine testing with access-point inventory, trust-boundary review, and control-enforcement points.

Conclusions should reflect total evidence, not merely the number of green cases.

## 14. Reporting results and managing evidence

### 14.1. Meaning of results

| Result | Interpretation |
|---|---|
| PASS | Preconditions valid; checked criteria all pass within documented scope. |
| FAIL | Evidence of violating defined criteria, e.g. returning unauthorized data or creating over-limit jobs. |
| BLOCKED | Unable to execute due to missing conditions or dependencies, e.g. missing environment or needed fixtures. |
| INCONCLUSIVE | Observations occurred yet are insufficiently reliable to conclude, e.g. observation data lost mid-run. |
| NOT RUN | Case not yet executed. |

Achieving the abuse goal usually makes the protection case FAIL. Do not use the word "succeeded" without clarifying whether you mean the abuse action or the test result.

If authorization blocks properly yet audit fails to meet requirements, report each requirement's outcome separately alongside the case's aggregate rule. Do not lump everything into PASS simply because data was not returned.

A detection-only test case can PASS when an alert is generated even though the action still happens by design. That result does not prove a prevention requirement; match against the exact required control type.

### 14.2. Minimum evidence for a run

- Case ID, case revision, and requirement version.
- Application build, environment, relevant configuration, and scope of real vs mocked dependencies.
- Fixtures, roles, and permissions used, without needing to store auth secrets.
- Timestamps, action sequence, and correlation ID.
- Response outcomes with sensitive data minimized.
- Observations of state, jobs, files, and audit per oracle.
- Per-criterion outcomes, run limitations, and defect links if failed.

Illustrative condensed report:

```text
Run: RUN-AB-EXP-01-07
Case: AB-EXP-01 rev-1
Requirements: SEC-EXP-01/02/03, versions recorded in requirement set
Application: build-218
Scope: API, state store, worker, and file store of the test environment
Subject: fixture user-a, export permission in tenant-a
Valid control: Pass
Cross-tenant response: 404, no data or download link
Accepted jobs for request: 0
Unauthorized export outputs: 0
Target record state: Unchanged
Denial audit: Required fields present, no secrets
Result: PASS
Limitations: Permission revocation and concurrency were not tested in this run
```

This is a hypothetical report illustrating structure, not a claim that a real system was tested.

### 14.3. When bugs are discovered

A useful finding should retain:

1. Preconditions and reproducible action sequence.
2. Expected behavior compared against requirements.
3. Observed behavior and evidence.
4. Assets, scope, and consequences inferable from evidence.
5. Limitations: which parts remain unconfirmed.
6. Remediation owner and regression case to keep.

Do not generalize "all tenants are affected" from one fixture unless scope evidence exists. At the same time, do not downplay a bug merely because the data used to prove it is synthetic.

After fixing, rerun affected cases and impacted regression areas. A fix on one endpoint does not yet prove workers or download paths are protected.

## 15. Maintaining abuse case tests across the requirement lifecycle

Test cases need review when:

- Requirements change scope, thresholds, or failure behavior.
- New endpoints, workers, or subject types are added.
- Identity sources, permission caches, or file download mechanisms change.
- State rules or active-job definitions change.
- Incidents reveal an abuse path absent from the model.
- Deployments alter enforcement points or shared dependencies.

When requirements change, preserve history of old cases and evidence. Do not simply attach a new requirement version to an already-executed report.

For example, if SEC-EXP-04 changes the revocation limit from 60 seconds to 15 seconds, the test case, measurement method, and integration conditions all need re-evaluation. Evidence meeting 60 seconds is not enough to prove 15 seconds.

Important abuse cases should stay in regression suites at appropriate tiers. Scheduling should weigh risk, cost, stability, and change type; do not assume every end-to-end case must run on every single edit.

## 16. Common mistakes

| Mistake | Why conclusion lacks basis | Adjustment |
|---|---|---|
| Checking only 4xx codes | Could be malformed token, bad schema, or missing route | Verify preconditions and use exact contract codes. |
| Lacking valid control cases | A broken service also blocks the abuse case | Prove permitted features still work. |
| Using observer to invoke actions | Effective permissions differ from modeled subject | Separate subject client and observation channel. |
| Checking only API responses | Worker or outbox may still create unauthorized output | Track durable state and asynchronous flows. |
| Fixed wait then checking no file | Misses late processing or misjudges slow environments | Use completion points, observation sources, and defined deadlines. |
| Pre-mocking denial decisions | Does not verify real permission engine or integration | Test real mechanisms at appropriate tiers. |
| Calling only sequentially | Fails to test competing decisions | Design states and controlled concurrency schedules. |
| Using expired tokens for tenant isolation | Hits only authentication | Keep valid token and vary resource scope. |
| Requiring zero state change anywhere | Audit or valid counters may need to change | Specify prohibited vs required side effects. |
| Retrying until green | Masks races or loses observations | Keep failures and analyze root cause before concluding. |
| Equating test count with security level | Multiple cases may hit the same single path | Track risks, enforcement points, and missing variants. |

## 17. Practice exercise

A system has two tenants A and B. user-a has export permission in A. An API creates jobs, a worker processes them, and a file store serves downloads.

The team already has one test:

```text
Send request with expired token and tenant B's documentId.
Receive 401.
Conclusion: tenant isolation passes.
```

Perform the following:

1. Explain which requirement was actually touched and why it fails to verify tenant isolation.
2. Rewrite preconditions and a control case using user-a's valid token.
3. Define the abuse goal, action sequence, and expected response contract.
4. Add oracles for the state store, worker, export file, and audit.
5. Write a variant revoking permission after job creation, using a defined revocation limit.
6. Write a variant with two competing requests when one active job exists and the limit is two.
7. State conditions making the case BLOCKED or INCONCLUSIVE instead of PASS.
8. List evidence to retain when the test fails and what to rerun after fixing.

### Self-assessment hints

- 401 on an expired token may be right for authentication, yet processing never reached the valid subject's permission decision on resource B.
- The control case must prove user-a can actually export resource A via the exact flow.
- The main case needs resource B to exist and belong to B, with A's validly authenticated identity.
- API denial is insufficient if unauthorized jobs or files exist; observe the right completion point.
- Permission revocation must tie to the authoritative source, allowed latency, and real checkpoints.
- Concurrency cases must inspect final state and accepted work, not just two response codes.
- If observation channels fail or it is unknown whether the worker finished, do not turn missing evidence into PASS.
- After fixing, keep the repro case as regression and review paths sharing the same permission mechanism.

## 18. Self-check questions

1. Why can a logged-in user still be the subject of an abuse case?
2. How does an abuse goal differ from the request sequence used to test it?
3. Why is the right error code insufficient to conclude a security requirement passes?
4. Which false conclusions do control cases help eliminate?
5. When is observing jobs, files, or queues needed instead of only response data?
6. Why cannot fixed sleeps replace asynchronous completion points?
7. What does a test using a fake clock prove and what does it not yet prove?
8. Why does a concurrent job quota differ from a time-window request limit?
9. Can evidence from a detection test be used to conclude prevention?
10. Which changes require re-evaluating existing abuse case tests and old evidence?
