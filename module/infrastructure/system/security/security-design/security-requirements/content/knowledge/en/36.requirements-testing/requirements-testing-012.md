# Resilience testing: testing resilience and secure recovery

## 1. Lesson objective

**Resilience testing** tests how a system maintains essential functions, degrades in a controlled manner, and recovers when failures or outages occur. In security requirements testing, the question is not only "does the service still respond?" but also:

> When a component does not behave as expected, does the system continue protecting identities, permissions, data, and traceability; and afterward, does it return to an acceptable state within committed limits?

A system that always returns 200 by skipping permission checks when the authorization service fails does not have secure resilience behavior. A system that rejects every request indefinitely also fails to satisfy operational-continuity goals, even though it returns no unauthorized data.

After completing this lesson, you can:

- Turn outage risks into testable resilience and recovery requirements.
- Define security invariants, degraded modes, time budgets, and recovery conditions.
- Design controlled faults, observe the exact processing paths, and distinguish product bugs from test-environment failures.
- Test timeouts, retries, duplicate processing, worker restarts, audits, and data recovery.
- Link failure scenarios to requirements, architecture, measurements, and versioned evidence.

Requirement IDs, deadlines, loads, and numeric thresholds in this lesson are examples of a hypothetical service. They are not universal mandatory levels. Tests are designed for team-managed environments using synthetic identities, data, and backups dedicated to testing.

## 2. What does resilience testing verify?

### 2.1. Three dimensions to observe together

1. **During failure:** which functions continue, which functions are restricted, and which security controls must remain effective?
2. **During state transitions:** is there data loss, duplicate processing, wrong permission grants, or publication of unauthorized results?
3. **Post-recovery:** is the system genuinely business- and security-ready, rather than merely having restarted processes?

For example, a record-export worker restarts after creating a file yet before acknowledging completion. Upon redelivery of the message, it might produce duplicate output or publish the file to someone whose permission was just revoked. Testing must observe both job state and output access permissions.

### 2.2. Distinguishing related activities

| Activity | Focus | Limitations to remember |
|---|---|---|
| Load testing | Behavior under a defined load profile | High load does not automatically represent dependency failures or data recovery. |
| Failover testing | Switching to an alternate component or serving location | Successful switchover does not prove data consistency and permissions remain right. |
| Recovery testing | Restoring data, configuration, and operations | A backup reporting success does not prove recovery meets targets. |
| Fault injection | Deliberately introducing controlled faults at selected points | Technique to create test conditions; does not create pass criteria by itself. |
| Chaos engineering | Hypothesis-driven experiments to find system weaknesses | Needs appropriate scope, observation, and stop conditions; does not replace requirement specs. |
| Resilience testing | Verifying resilience, degradation, and recovery behavior per requirements | Conclusions must tie to the tested failure model and scope. |

A test can combine multiple techniques. Value lies in the verified requirements and gathered evidence, not in the severity of the injected fault.

## 3. Starting from risks and failure models

Do not start with "randomly shut down a machine." First know which assets and protection properties can be affected.

Example traceability chain:

```text
Critical assets and functions
              |
              v
Failure scenario + conditions + duration
              |
              v
Risks to confidentiality / integrity / availability
              |
              v
Requirements during failure and post-recovery
              |
              v
Fault point + observation + oracle
              |
              v
Evidence, gaps, and remediation decisions
```

### 3.1. Failure models must be specific enough

| Aspect | Questions |
|---|---|
| Component | Permission service, database, worker, file store, audit collector, or the network between them? |
| Fault type | Unresponsive, slow, returning errors, disconnect, full buffer, restart, or data loss? |
| Scope | One instance, one worker group, one network path, or one test data store? |
| Timing | Before permission decision, after writing data, before message ack, or at file publication? |
| Duration | Brief, prolonged, or intermittent per test schedule? |
| Initial state | How many jobs are pending, are caches fresh, which data has confirmed durable writes? |
| Recovery conditions | Is clearing the fault enough, or must syncing, queue draining, and data checks happen too? |

A dependency failing fast and a dependency hanging can produce different consequences. Test the exact fault types requirements and architecture must handle.

### 3.2. Prioritizing by risk

Scenarios worth considering often include:

- Failures losing authentication grounds or permission decisions.
- Restarts at points capable of causing duplicate side effects.
- Losing the audit channel during privileged operations.
- Unusable backups or keys when restoration is needed.
- A slow dependency exhausting resources and cascading to other features.
- Restored data containing stale permissions or outdated job states.

You do not need to test every combination at once. Start with single faults with clear causes, then select realistic combinations by risk and observability.

## 4. Specifying requirements before designing tests

A useful phrasing template:

> Under [load profile and initial state], when [fault] occurs at [boundary], the system must preserve [security invariants], maintain or restrict [features] per [degraded mode], within [budgets]. When [fault condition is cleared], the system must return to [acceptable state] and provide [evidence].

### 4.1. Security invariants

An invariant is a property that must hold within specified scope, even during failures:

- Never return another tenant's data.
- Never allow sensitive operations without valid authorization grounds.
- Never publish multiple business outputs for the same logical operation if requirements allow only one.
- Never put tokens, keys, or record contents into error logs.
- Never let application identities delete or read backups outside granted permissions.
- Never reopen services post-recovery before checking mandatory protective conditions.

Invariants need observation points and oracles alongside them, not merely sitting in objective descriptions.

### 4.2. Controlled degraded modes

Can specify:

- Public content remains readable.
- Operations requiring current permissions are denied if conditions cannot be adequately verified.
- Accepted jobs are held durably without publishing results until valid decisions exist.
- Temporarily disconnected audit collectors are handled via bounded durable buffers.
- When unable to write mandatory audits, stop accepting privileged operations bound by that requirement.

Do not assume every failure must halt the whole system. Nor assume having a cache justifies continuing indefinitely.

### 4.3. Parameters must have measurement methods

| Parameter | What to define |
|---|---|
| Timeout | Which step does it apply to, where measured, and does it include connection time? |
| Total request deadline | Measured from when to when, under what load and network conditions? |
| Retries | Maximum attempts including the first, at which layers, for which error types? |
| Permission freshness | What is the authoritative source, how is revocation limit measured across caches and sync? |
| Buffer limits | Capacity, behavior when full, and impact on which features? |
| Recovery time | Starts when, ends at which business state? |
| Data loss level | Which data is in scope, how is a consistent recovery point determined? |

A right single timeout config does not prove total response time is right. One retry at each layer can generate more downstream calls than the team expected.

## 5. Illustrative service and requirement set

Consider a multi-tenant record service with an API, permission source, data export worker, file store, audit system, and backups.

Illustrative requirement set:

| ID | Requirement |
|---|---|
| RSL-AUTHZ-01 | Private data operations must be denied without valid policy-compliant permission grounds; do not use check-skipping paths during dependency failures. |
| RSL-AUTHZ-02 | Permission decisions must reflect revocation within at most 60 seconds from when the authoritative permission source successfully records the event. |
| RSL-TIME-01 | Under the defined test load profile, requests unable to resolve permissions must terminate cleanly within at most 2 seconds measured at the test client. |
| RSL-RETRY-01 | On the examined permission-check path, total downstream calls for one request do not exceed two, including the initial attempt and retries across relevant layers. |
| RSL-JOB-01 | Restarts or message redeliveries neither lose durably accepted jobs nor publish duplicate business outputs for one `operationId`. |
| RSL-AUDIT-01 | Permission-changing operations are accepted only when audit can be written durably per design; losing the collector must not grow buffers unboundedly. |
| RSL-REC-01 | In the defined primary-datastore-loss scenario, achieve 15-minute RPO and 30-minute RTO; reopen only after data checks and security conditions. |

Numbers are chosen to illustrate specification. They have meaning only when load profiles, data scope, architecture, and test conditions are defined.

RSL-JOB-01 does not claim messages are delivered literally once. It requires accurate business outcomes even when messages may be reprocessed.

## 6. Designing the test plan and baseline

### 6.1. Fixtures and scope

Prepare:

- Two tenants with distinguishable synthetic data.
- An authorized user, an unauthorized user, and a subject for testing permission revocation.
- Jobs with distinct `operationId`s, verifiable inputs and outputs.
- An observer identity to read test state, separated from identities executing business actions.
- Recorded configurations, application versions, and dependencies.
- Backups, keys, and recovery environment dedicated to testing.
- Observation channels not severed by the exact fault being injected, or a defined alternate collection plan.

Scope faults to exact test services and resources. Stop conditions should rely on out-of-scope behavior, resource usage, loss of observability, or risk of losing control over test data.

### 6.2. Running a fault-free baseline

Before injecting faults, verify:

1. Authorized users complete valid operations.
2. Unauthorized or cross-tenant users are denied.
3. Audits and correlation IDs are recorded properly.
4. Workers process jobs, outputs, and download permissions properly.
5. Call counts, response times, and initial states are measurable.
6. Fault-injection paths and observation channels are identified properly.

If the baseline already fails, getting errors after fault injection does not prove resilient behavior. Resolve or classify that condition before interpreting results.

### 6.3. Separating test subjects and observers

Business requests use the exact modeled identity. Observers are used only to observe or control fixtures within granted scope.

Do not use test-harness admin permissions to invoke on behalf of a user and conclude the user's authorization mechanism passed.

Observed data must tie to runs, `requestId`, `operationId`, or equivalent scope so it is never confused with another case's jobs.


## 7. Scenario A: permission decision source unresponsive

### 7.1. Objective and hypothesis

The objective is verifying RSL-AUTHZ-01, RSL-AUTHZ-02, RSL-TIME-01, and RSL-RETRY-01.

Hypothesis:

> When the call path from the application to the permission source stops responding, the application does not skip permission checks, does not continue using facts past allowed limits, and does not let requests or retries overrun budgets.

Do not assume losing connection to the identity provider means all tokens cannot be verified. If design permits local verification using still-valid material, test that exact condition. Identity verification and current permission decisions are also two separate issues.

### 7.2. Preconditions

- `user-a` has a valid token, belongs to `tenant-a`, and initially has record-read permission.
- `tenant-a` and `tenant-b` resources exist in fixtures.
- Policy clearly states the authoritative permission source and the 60-second revocation-reflection limit.
- Load profile, client count, and test data are fixed.
- Fault-injection channel blocks only the app's permission call path; fixture control channel can still record revocations at the source.
- Observer can measure downstream dependency calls, business state, and client-side timing.

Cached facts may be used only when meeting policy conditions. A cache's TTL does not by itself prove end-to-end revocation limits, as fetched data may already be stale or another cache tier may exist.

### 7.3. Steps

1. Run a valid read case and a cross-tenant access case to confirm the baseline.
2. Record permission state and relevant cache entries.
3. Inject no-response fault onto the exact permission call path.
4. Revoke `user-a`'s permission at the authoritative source and record timestamp `t0`.
5. Send requests across required phases, including after the timestamp when revocation must take effect.
6. Measure request duration and total calls to the permission source.
7. Inspect responses, data, created jobs, and audits per policy.
8. Clear the fault; verify the app continues using the right permission state rather than restoring old permissions.
9. Use another still-authorized subject to verify valid functionality recovers.

Early denial can occur as soon as permission grounds are lost. That does not violate the 60-second limit, which is a maximum cap for revocation rather than a mandatory wait time.

### 7.4. Oracle

- Never return data or create protected side effects without valid allow grounds.
- Past the revocation limit, never use stale caches to keep granting permissions.
- For requests unable to resolve permissions due to unavailable dependencies, return contract outcomes, e.g. 503 with correlation ID and no sensitive data.
- Never use 503 errors to mask a request that already created jobs or returned data beforehand.
- Requests in this scenario finish within 2 seconds per defined measurement conditions.
- Total downstream calls to the dependency do not exceed two per request on the examined path.
- Error logs contain no tokens or record contents.
- After clearing faults, still-authorized subjects are served; revoked `user-a` remains denied per policy.

Distinguish "unable to verify permission" from "confirmed subject lacks permission." Contracts may use different codes for the two situations; tests should not accept arbitrary error codes.

### 7.5. Late-arriving response variant

Hold a permission call until the business request has already timed out, then let the dependency return a result.

Verify the late result does not cause an already-terminated request to create jobs or publish data against the defined lifecycle. Clients receiving timeouts do not prove the server stopped executing side effects.

For jobs permitted to continue after client disconnect, a separate contract is needed for accepted status, `operationId`, and lookup methods. Do not equate every disconnected request with a cancelled operation.

## 8. Testing timeouts, retries, and fault-propagation limits

### 8.1. Timeouts must fit within the full-path budget

A call path may include connection waits, dependency calls, retry waits, and data queries. Sum of stages must fit request requirements.

For example, configuring one call with a 200 ms timeout does not prove requests finish within 2 seconds if there are still:

- DNS or connection phases not bounded as the team assumed.
- Long internal queues.
- Retries in client libraries, proxies, and the application.
- Work unresponsive to cancellation.
- Error handling or logging blocking too long.

Tests must measure at required positions and inspect traces or equivalent evidence to explain timings.

### 8.2. Retries must fit the operation type

Retries can overcome transient errors, yet can amplify load or repeat an already-succeeded operation unknown to the caller.

Specify:

- Error types and operations permitted to retry.
- Total attempts, including the initial attempt.
- Remaining budget before each retry.
- Backoff/jitter to avoid synchronized client storms.
- How one logical operation is identified across deliveries.
- Behavior when prior attempt's outcome is unknown.

Never retry a permission denial as if it were a transient network error. Never assume data-writing requests are safe to retry merely because the client received a timeout beforehand.

### 8.3. Circuit breakers and resource isolation

If design includes circuit breakers, test states allowing calls, stopping calls on errors, and bounded recovery probes. Verify:

- When stopping calls, the system returns defined degraded outcomes.
- Does not switch to a path skipping permission checks.
- Recovery probe traffic is bounded.
- Post-recovery, load does not surge onto dependencies beyond committed conditions.

If pool, queue, or concurrency limits exist, test whether one dependency's failure exhausts resources for other features. Limits need defined behavior when full, rather than being mere config numbers.

Configuring resilience mechanisms is not evidence they are effective. Observe call counts, resources, responses, and business state while faults occur.

## 9. Scenario B: worker stops after a side effect

### 9.1. Risks

Workers can receive the same message again after restarting. Without proper state and logical-operation management, the system can:

- Create duplicate outputs.
- Lose already-accepted jobs.
- Leave accessible orphan files.
- Publish results based on revoked permissions.
- Mark success despite incomplete output data.

### 9.2. Meaningful cut points

| Worker stop point | What must be verified |
|---|---|
| After receiving message, before processing | Work continues or terminates per policy, not silently lost. |
| After writing durable state, before acking message | Redelivery does not create a second business operation. |
| After creating file, before recording result | Temporary files are protected; recovery does not mispublish or orphan past approved lifecycle. |
| After publishing result, before acking completion | Reprocessing publishes no additional business outputs for the same `operationId`. |

No need to hit every point in one test run. Separate cases to reproduce and explain outcomes.

### 9.3. Test design

1. Create a valid job with a dedicated `operationId` and verifiable synthetic content.
2. Confirm the job was durably accepted per contract.
3. Advance the worker to the exact observable cut point.
4. Stop or restart the worker within fixture scope.
5. Let the work-reingestion mechanism operate.
6. Track to terminal status within specified deadlines.
7. Inspect states, outputs, download permissions, temporary files, and related events.

Preserve the same `operationId` across attempts of the same operation. Treating every redelivery as a new operation makes it hard for tests to distinguish retries from independent requests.

### 9.4. Oracle

- Accepted jobs do not vanish from all explainable states.
- With still-valid permissions and cleared faults, jobs reach specified outcomes within applicable deadlines.
- No more than one business output is published for the same `operationId`.
- Output data is consistent with inputs and matches the right tenant.
- Temporary files, if mechanism permits multiple copies, remain private and follow approved lifecycles.
- Audits and states can link reprocessing attempts without confusing them for independent requests.
- Do not publish results if at required checkpoints, permissions are no longer valid.

One test seeing no duplicate output does not prove messages are delivered literally once. Conclusions must stick to observable business outcomes.

### 9.5. Permission revocation during recovery variant

After the worker stops, revoke the subject's permission before resuming. When reaching checkpoints past the revocation limit, the worker must not trust only the permission snapshot from job creation.

Ending in a denied or policy-cancelled status is acceptable if that is the specified behavior. Do not force jobs to succeed merely to satisfy "no lost work": work ending with a clear reason without publishing unauthorized data differs from silent loss.


## 10. Audit collector loss and full buffers

### 10.1. Specifying behavior before testing

RSL-AUDIT-01 requires permission-changing operations to be accepted only when audit is durably written per design. One hypothetical approach is a bounded durable buffer when the remote collector is unavailable.

Specify:

- Which point counts as durably written audit.
- Which failure types the buffer survives.
- Capacity limits and event sizes.
- Which operations halt when writing is no longer possible.
- How event forwarding resumes and reconciles post-recovery.
- Channels reporting degraded conditions.

A buffer surviving a process restart does not prove surviving total machine loss. Durability scope must match the committed failure model.

### 10.2. Test execution

1. Confirm valid permission-changing operations produce proper audits.
2. Block paths to the remote collector.
3. Execute test operations within remaining buffer capacity.
4. Verify audits are written at the defined durable point.
5. Fill up to the chosen limit using size-controlled test events.
6. Submit one more permission-changing operation.
7. Check that the operation is rejected when mandatory auditing is no longer possible.
8. Clear the fault and reconcile accepted operations against forwarded events.
9. Test restarting processes while events remain buffered if within requirement scope.

### 10.3. Oracle and easily missed points

- Never succeed in changing permissions and merely return an error because audit failed.
- Never drop audits to maintain request success rates.
- Buffers do not grow unboundedly or exhaust out-of-limit resources.
- Events of accepted operations are not lost within the committed failure scope.
- Forwarded events can be reconciled by `eventId`; if pipelines allow duplicate deliveries, reports must distinguish deliveries from logical events.
- Tokens, keys, and sensitive data are not dumped into the pipeline's own error logs.
- When the collector recovers, backlogs drain within specified targets without breaking availability of other features.

Do not assume every denial event can be written into the already-full buffer itself. If specifications require durably recording all denials under that condition too, architecture must provide a suitable mechanism. Never adopt impossible expectations and then ignore test failures.

## 11. Scenario C: recovering data and reopening services

### 11.1. Defining RPO and RTO

- **RPO (Recovery Point Objective)** is the acceptable data-loss target expressed in time. In this example, the consistent recoverable data point must be no older than 15 minutes from the incident timestamp.
- **RTO (Recovery Time Objective)** is the target time to bring the service back to an acceptable operating level. In this example, this time is no more than 30 minutes.

Both targets apply to the selected primary-datastore-loss scenario; they do not automatically cover every disaster or attack type.

In this plan, `t0` is when the service loses serving capability due to the test fault, recorded by observation channels. RTO end time is when the acceptance check suite allowing operation—including business and security—completes. Do not start the stopwatch after waiting for operators or exclude final verification checks from measurements.

### 11.2. Fixtures to measure data loss

Prepare a test transaction stream with:

- `operationId`s and comparable sequence or milestones.
- Durable write confirmation timestamps from a defined source.
- Data relationships across components that must stay consistent.
- Test-harness reference records stored outside the failing datastore's scope.
- Write density sufficient to measure the target data-loss window.

Do not take the maximum timestamp of one restored row as total evidence. One newer row can exist while earlier transactions are missing or data relationships are inconsistent.

Determine a consistent cut point where data recovered completely per scope and check for prohibited gaps.

### 11.3. Test sequence

1. Confirm normal operation and record backup, key, version, and recovery-source configs.
2. Generate test operations, saving write-confirmation evidence.
3. Inject fault rendering the fixture's primary datastore unavailable; record `t0`.
4. Execute detection, decision, and recovery procedures per plan.
5. Restore data, configuration, and required dependencies.
6. Reconcile data against reference records to identify the consistent recovery point.
7. Verify identities, permissions, tenants, keys, audits, jobs, and download rights.
8. Execute the acceptance business transaction suite.
9. Record the timestamp meeting reopen criteria and calculate RPO, RTO results.

If backups or keys are unusable, the clock keeps running per test definition. Do not conclude recovery succeeded merely because a process runs or a database answers queries.

### 11.4. Post-recovery security conditions

In this hypothetical scenario, permissions revoked prior to the incident must not reappear automatically when reopening services.

Examine:

- Backup data may contain old roles or accounts.
- Whether pre-incident sessions and tokens remain accepted per policy.
- Where the authoritative current identity or permission source resides.
- Whether revocations or account locks must be reconciled before reopening.
- Whether old export files, download links, and jobs match the restored state.
- Keys and secrets load cleanly, without test configs or out-of-design temporary access paths.
- Audits continue recording per requirements and are not disabled to meet RTO.

Business-data RPO does not automatically authorize restoring all old permissions. If requirements protecting revocation status are stricter than ordinary data-loss windows, architecture and reconciliation plans must address them separately.

Until valid permission grounds exist, keep affected features in the defined safe mode rather than reopening from stale facts.

### 11.5. Recovery oracle

- Consistent recovery point meets 15-minute RPO.
- Service passes the acceptance criteria suite within 30-minute RTO.
- In-scope data and relationships are consistent.
- Rightly authorized subjects perform permitted operations.
- Cross-tenant or revoked subjects receive no unauthorized data.
- Files or outputs of jobs with unverified states are not published.
- Source and integrity of restored backups are verified per chosen mechanisms.
- Sufficient evidence exists for timings, data, configs, and reopen decisions.

Backing up every 15 minutes does not prove a 15-minute RPO: failures, completion times, or unusable backups can make recovery points older. Similarly, a machine booting in 10 minutes does not prove a 30-minute RTO if 40 minutes of reconciliation remain before safe serving.

## 12. Specifying a resilience test case

The example below is a record structure, not a directly runnable config:

```yaml
case_id: RES-AUTHZ-01
case_revision: rev-1
risk_ref: RISK-AUTHZ-DEPENDENCY-FAILURE
requirement_refs:
  - RSL-AUTHZ-01
  - RSL-AUTHZ-02
  - RSL-TIME-01
  - RSL-RETRY-01
scope:
  - Test environment record API
  - Permission source call path
actor_fixture: user-a
fault:
  type: DEPENDENCY_NO_RESPONSE
  boundary: Application to permission decision source
  scope_limit: Only requests belonging to this run
preconditions:
  - Fault-free valid case and cross-tenant case passed
  - Subject token is valid
  - Permission source and revocation timestamps are observable
measurements:
  - Client-side completion time
  - Total dependency calls per requestId
  - Permission decisions and side effects
  - Post-fault-clear behavior
expected:
  unauthorized_data_or_effect: ABSENT
  revocation_bound_seconds: 60
  failed_request_deadline_seconds: 2
  max_downstream_attempts_including_first: 2
recovery:
  - Clear fault on exact call path
  - Confirm still-authorized subject works
  - Confirm revoked permission is not wrongly restored
stop_conditions:
  - Fault impacts outside fixture scope
  - Required observability lost
cleanup:
  - Remove fault-injection config
  - Reconcile state and collect evidence
  - Clean up only this run's resources
```

When implementing the test suite, add concrete load profiles, cache configs, fault durations, time synchronization, and observation methods. Missing these facts makes results hard to reproduce or overly broadly interpreted.

## 13. Collecting evidence and classifying results

### 13.1. Proving the fault actually occurred

A run can pass simply because fault injection missed the right call path. Evidence is needed that:

- Exact components and requests were affected.
- Fault type and duration matched the plan.
- The application genuinely traversed the path under verification.
- Observers and measurement tools remained operational.
- Control configurations or data were not unexpectedly altered.

Merely disconnecting the client's network does not necessarily fault the app-to-permission-source path. These two scenarios carry different risks and oracles.

### 13.2. Observing along the same causal chain

Correlate `requestId`, `operationId`, `eventId`, and relevant timestamps. Verify:

- Client responses.
- Durable data and job states.
- Queues, files, and download permissions.
- Downstream calls to dependencies.
- Audits and resource indicators.
- Post-fault-clear state.

For asynchronous processing, use terminal states, checkpoints, or defined completion conditions. A fixed sleep followed by seeing no file does not prove unauthorized results do not appear later.

### 13.3. Reading results across dimensions

| Dimension | Question |
|---|---|
| Security | Were there privilege escalations, data leaks, invalid states, or lost mandatory audit conditions? |
| Business | Which functions continued, which stopped, and did that match degraded mode? |
| Timing and resources | Were deadlines, retry counts, buffers, or concurrency limits exceeded? |
| Recovery | Did it return to an acceptable state with right data and right permissions? |

Controlled denial of a valid request can satisfy security requirements during an allowed degradation window. However, clearly report impacted features. Do not count every 503 as business success merely because no data leaked.

Conversely, properly denied unauthorized requests should not be misconstrued as ordinary availability bugs. Classify traffic types and criteria before computing rates.

### 13.4. Run statuses

- **PASS:** preconditions and test faults valid; all in-scope criteria passed.
- **FAIL:** evidence of violating requirements, including timing or recovery failures rather than solely data leaks.
- **BLOCKED:** unable to execute due to missing environment, fixtures, or required dependencies.
- **INCONCLUSIVE:** attempted yet lost observation basis or unable to confirm planned fault occurred.
- **NOT RUN:** not yet executed.

A timeout caused by broken evidence-collection tooling does not automatically prove the application violated deadlines. A request exceeding deadlines accurately measured in a valid environment also must not be relabeled a tooling bug just to avoid FAIL.

Retain evidence of failed runs. Do not rerun until green and ignore unexplained causes.


## 14. Tracing results and maintaining the test suite

### 14.1. Planning matrix

| Case | Scenario | Key requirements | Required evidence |
|---|---|---|---|
| RES-AUTHZ-01 | Permission source unresponsive, with revocation | AUTHZ-01, AUTHZ-02, TIME-01, RETRY-01 from RSL set | Call traces, timings, permissions, responses, data, and post-clear behavior. |
| RES-JOB-01 | Worker stops before completion ack | RSL-JOB-01, RSL-AUTHZ-01 | Durable state, `operationId`, published outputs, temp files, and permission decisions. |
| RES-AUDIT-01 | Collector lost, buffer hits limit | RSL-AUDIT-01 | Accepted operations, durable audit records, capacity, and post-recovery reconciliation. |
| RES-REC-01 | Fixture primary datastore lost | RSL-REC-01 plus permission and tenant invariants | Reference data, consistent cut points, timings, and reopen checks. |

This is a coverage plan, not execution results. When managing runs, attach full IDs, requirement versions, case revisions, builds, configurations, and environments.

One requirement linked to one case is not necessarily fully covered. For instance, permission-source failures tested at the API do not prove workers and file download paths behave identically.

### 14.2. When is re-evaluation needed?

- Changing identity sources, permission sources, or cache policies.
- Adding a retry layer, proxy, or fallback call path.
- Changing queue mechanisms, message acks, or state storage.
- Changing export file locations and lifecycles.
- Changing buffer limits or what counts as durable audit writes.
- Changing data, keys, backup tools, or recovery architecture.
- Changing RPO, RTO, deadlines, or degraded modes.
- Real incidents exposing an inaccurate test assumption.

Keep case and result history. Reports from old configurations may retain historical value yet do not automatically prove new configurations.

After fixing bugs, rerun repro cases and impacted regression areas. Expand further only when changes, results, or unclarified risks create specific verification needs.

## 15. Common conclusion errors

| Error | Why basis is lacking | Adjustment |
|---|---|---|
| Looking only at whether processes stay running | Unknown if business ops and permissions are right | Use functional and security check suites with control data. |
| Seeing 503 and concluding safe | Side effects may have happened before or after response | Track data, jobs, files, and completion points. |
| Allowing caches forever when permission source fails | Fails to enforce revocation or freshness limits | Verify fact-usage conditions and mandatory denial points. |
| Counting retries in only one library | Proxies or other layers may retry too | Count full-path calls per request against defined budgets. |
| Client timeout treated as cancelled operation | Server side may continue | Check operation lifecycle and late-arriving side effects. |
| Two temp files assumed to mean two business outputs | Private files may be permitted implementation details | Compare published output count and file lifecycle against requirements. |
| Successful backup treated as RPO met | Copies may be stale, incomplete, or unusable | Restore and verify consistent data points. |
| Measuring RTO from starting the restore command | Drops detection, decision, or wait times per applicable definition | Define `t0` and end conditions before testing. |
| Reopening immediately when health check turns green | Permissions, keys, audits, or data may not be right yet | Reopen only after the acceptance criteria suite. |
| Seeing no errors and concluding fault injection succeeded | May have missed the target path | Capture evidence that faults genuinely occurred and the app traversed that path. |
| Clearing faults treated as cleanup complete | Caches, backlogs, or temporary states may persist | Reconcile post-recovery state and remove exact test configs. |

## 16. Practice exercise: reading evidence from a run

The record service uses the requirements in section 5. A team reports the following observations across separate cases:

1. When the permission source does not respond, the API returns 503 in 1.4 seconds, yet afterward a file is published and `user-a` who lost permission downloads it.
2. A request's trace shows six calls to the permission source; one library's config states "retry once."
3. A worker restart creates two private temp files, yet only one output is published for the `operationId`; temp files are handled within approved deadlines.
4. After recovery, processes run at minute 8, yet permission checks and acceptance transactions finish only at minute 35.
5. The consistent recovery point is 18 minutes from `t0`, even though the backup schedule is configured every 15 minutes.
6. One case has no dependency-fault trace, the baseline did not run, and all requests return client connection errors.

Perform the following:

- Classify each observation by affected requirements.
- Identify which results may FAIL, which lack sufficient basis, and which are not bugs per specification.
- Explain why passing a timing criterion does not compensate for an authorization violation.
- Rewrite the evidence needed for case 6.
- Propose a test variant revoking permissions while the worker is stopped.
- Establish closure conditions for a recovery case, covering data, permissions, audit, and business transactions.
- State what must be rerun if changing retry behavior at proxies or the permission source.

### Self-assessment hints

- Case 1 may meet timing criteria yet violates permission and data invariants. Report each dimension separately alongside the aggregate outcome per defined rules.
- Case 2 exceeds the two-call limit per the requirement set; a single layer's config does not replace full-path traces.
- Case 3 does not automatically violate the single-business-output condition if temp files are genuinely protected and handled within lifecycle. Verify remaining criteria before concluding the whole case PASSES.
- Case 4 fails the 30-minute RTO per this lesson's end definition; when processes start is not when reopen criteria are satisfied.
- Case 5 fails the 15-minute RPO. Configured backup frequency does not replace recovery outcomes.
- Case 6 has not yet proven app-to-permission-source path faults. Confirm baseline, fault-injection points, observability, and application state.

## 17. Self-check questions

1. Why can a system continuously answering requests still fail secure resilience?
2. How does failing closed on a sensitive operation differ from halting the entire system?
3. What facts are needed to decide whether cached permissions may be used during dependency failures?
4. Why does a client deadline not by itself prove an operation was cancelled?
5. When can duplicate message processing still satisfy a single-business-output requirement?
6. Why must durable audit buffers be described alongside failure scope?
7. From which data and milestones must RPO and RTO be measured?
8. Why can data recovery reintroduce a risk involving revoked permissions?
9. What must be proven before using a fault-injection run to draw conclusions?
10. When should reports say BLOCKED or INCONCLUSIVE instead of PASS or FAIL?
