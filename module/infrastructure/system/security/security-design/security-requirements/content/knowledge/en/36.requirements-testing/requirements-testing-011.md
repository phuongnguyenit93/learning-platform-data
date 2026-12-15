# Logging testing

## 1. What must logging testing prove?

**Logging testing** checks how the system generates, transports, stores, protects, and provides logs according to defined requirements. For security requirements, the goal is not merely "a log line exists," but having accurate, sufficient, and usable evidence to detect, investigate, or verify behavior.

Seeing a log line appear does not yet answer:

- Is this an event that was required to be logged?
- Are the subject, tenant, object, and outcome accurate?
- Does the event reflect a completed transaction or merely an intermediate step?
- Can steps of the same flow be correlated?
- Does it expose passwords, tokens, or business data?
- Are events lost when a process or destination fails?
- Who can view, modify, delete, or alter logging configuration?
- Are logs retained and deleted within the right scope and deadline?

The traceability chain to maintain is:

> Versioned logging requirement → action to record → expected event → observation points → results and evidence.

This lesson uses a multi-tenant payment-record processing service as an example. All IDs, deadlines, test loads, and policies below are **hypothetical for learning purposes**, not default thresholds or obligations of a real standard.

### Distinguishing the purposes of different info types

| Type | Common purpose | What must be verified |
| --- | --- | --- |
| Audit log | Accountability for key actions and decisions | Subject, object, outcome, integrity, access scope |
| Application log | Diagnosing operations and errors | Right context, log level, no data leaks, no loss of needed info |
| Access log | Recording access at an ingress point | Source, route, outcome, and meaning limits of the record |
| Metric | Tracking counts, latency, or aggregate state | Measurement, labels, timing, and alerting mechanism |
| Trace | Correlating steps across a processing flow | Context propagated across components and permitted collected data |

An access log returning 200 does not by itself prove an export job completed. A metric counting total errors does not replace evidence of who changed permissions. Test cases must derive from each requirement's purpose.

## 2. Establishing requirements and an event catalog

Before writing tests, an event catalog and semantic definitions are needed. Phrases like "log all activities thoroughly" are insufficient to serve as an oracle.

### Hypothetical requirement set

| ID | Content used as baseline |
| --- | --- |
| LOG-COV-01@1 | Record authentication outcomes, access denials, permission changes, export requests, export outcomes, audit store accesses, and in-scope audit config changes |
| LOG-SCHEMA-02@1 | Each event has a stable logical ID, schema version, timestamp, source, subject if determinable, related tenant, action, object, outcome, and correlation ID |
| LOG-DATA-03@1 | Record only allowed fields; never log raw passwords, OTPs, tokens, secret keys, or payment record contents in in-scope logging sinks |
| LOG-DELIVERY-04@1 | Under normal conditions, events must be queryable in the central store within at most 60 seconds from occurrence; apply defined recovery mechanisms on failure |
| LOG-ACCESS-05@1 | Application identities must not modify or delete events stored centrally; readers view only granted scope; admin and config changes must leave traces |
| LOG-RETENTION-06@1 | Logs must remain queryable before reaching 30 days; complete deletion from in-scope stores within at most 35 days from event time, barring valid retention holds |
| LOG-MONITOR-07@1 | When unprocessed event age exceeds 120 seconds, an alert must reach the test monitoring sink within at most 60 seconds of meeting the condition, via a path not wholly dependent on the failing log store |

### Sample event catalog

| Event | When created | Meaning of outcome |
| --- | --- | --- |
| authn.result | When an authentication decision occurs | Success, failure, or rate-limited per contract |
| access.denied | When an audit-scoped action is denied | No permission granted to execute that action |
| privilege.changed | When a permission change is confirmed persisted successfully | Records actual change, not merely opening a screen |
| export.requested | When an export request is validly accepted | Request accepted; does not yet prove file completion |
| export.completed | When the file is durably saved and completion status confirmed | Export result ready per business definition |
| export.failed | When the job terminates unsuccessfully per contract | Do not record success merely because the initial request was accepted |
| audit.access | When performing recordable access to the audit store | Who accessed, which scope, allowed or denied |
| audit.config.changed | When audit configuration is validly changed | Changed value or version traceable, containing no secrets |

Additional log-generating operations, such as the test suite itself querying the audit store, may generate new events. When counting events, filter by type, action, and correlation ID so they are not confused with the flow under test.

### Defining the example's failure conditions

LOG-DELIVERY-04 also has hypothetical recovery conditions:

- Test load does not exceed 100 logical events per second.
- Central collector goes unavailable for up to 10 minutes.
- Events durably accepted on the producer side must not be lost due to process failures and restarts within the scenario.
- After the collector recovers, backlog must drain within at most 300 seconds, even while normal load continues.
- Physical redelivery is allowed, yet event IDs must be preserved so logical queries do not count one event as multiple actions.
- For publishing export results, completion status and pending audit record must be durably persisted consistently before reporting completion.

Failure tests must state which components fail and which stores survive. These conditions are not claims of "zero log loss in every disaster."

## 3. Modeling the event pipeline

You must know where data travels to choose observation points and fault-injection points.

```mermaid
flowchart TD
    A[Action and business decision] --> B[Create event per schema]
    B --> C[Select fields and exclude prohibited data]
    C --> D[Outbox or durable buffer]
    D --> E[Sender process and retry mechanism]
    E --> F[Central ingestion endpoint]
    F --> G[Store and index]
    G --> H[Authorized querying]
    G --> I[Retention, archival, and deletion]
    D --> J[Backlog monitoring]
    J --> K[Independent alerting channel]
```

This is an illustrative model. A real system may have many sinks: console, local files, agents, dead-letter queues, archives, traces, and diagnostic tools.

If logs go to multiple sinks, checking only sanitized records in the central store is insufficient. Secrets may already sit in local files or buffers before a downstream pipeline filter redacts them.

When requirements permit using an outbox, verify consistent behavior between business state and pending events. Not every system must use the exact same technique; the oracle is the required durable outcome under the stated failure model.

### Observation points to identify

1. Actual business decision or state.
2. Event generated on the producer side.
3. Data in buffers or queues.
4. Event acknowledged by the ingestion endpoint.
5. Queryable record.
6. In-scope copies and secondary sinks.
7. Backlog metrics and alerting outcomes.

The expected event set should be derived from actions and business outcomes controlled by the test suite, not solely from line counts reported as emitted by the logger itself. If the logger drops both the event and its internal counter, matching numbers can still be wrong.

## 4. Designing event coverage

A matrix helps avoid testing only happy paths.

| Flow | Scenarios needed | Primary oracle |
| --- | --- | --- |
| Authentication | Success, wrong credentials, rate-limited | Audit outcome matches actual decision |
| Authorization | Allowed per request flow, denied, wrong tenant | Subject, object, and outcome are not swapped |
| Permission changes | Success, failure, rolled-back transaction | Do not record changed permissions when data did not commit |
| Data export | Accepted, completed, failed, retried | Distinguish accepted request from ready output |
| Audit access | Right permission, lacking permission, cross-tenant | Access control and corresponding evidence exist |
| Audit configuration | Changing log level, destination, retention, or filters | Authorized and change-traceable |
| Background processing | User-initiated jobs, system jobs | Distinguish initiator from executing service |

For workers, do not attribute all events to one system account and lose the initiator. Two distinct schema fields may be needed: requesting subject and executing identity.

Conversely, do not attribute a human subject to automated operations without a trusted source. A schema-permitted `null` may be truer than fabricating an identity just to populate a field.

If sampling exists, define which event groups may be sampled. A sampling policy for diagnostic logs does not automatically allow dropping audit events that requirements mandate recording completely.

## 5. Testing schema, contents, and trusted sources

A centralized sample event might look like:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-demo-run42-001",
  "eventTime": "2026-11-27T09:00:00.000Z",
  "ingestTime": "2026-11-27T09:00:02.000Z",
  "source": {
    "service": "export-service",
    "instance": "worker-demo-01"
  },
  "actorRef": "user-demo-07",
  "tenantId": "tenant-demo-A",
  "action": "export.completed",
  "targetRef": "export-demo-99",
  "outcome": "SUCCESS",
  "reasonCode": "COMPLETED",
  "correlationId": "flow-demo-run42"
}
```

This is synthetic data. `eventTime` is the event timestamp as defined by the source; `ingestTime` is recorded by ingestion. Having `ingestTime` does not yet mean the record is queryable.

### Checks to include

- Required fields exist and have right types.
- Values belong to schema-permitted sets.
- Events in the same flow preserve the correlation ID.
- Two distinct logical events do not share an `eventId`.
- Redeliveries of the same event preserve the logical ID.
- `actorRef`, `tenantId`, and `targetRef` match real context.
- Request data cannot overwrite trusted identification fields.
- Schema versions can be handled or quarantined per confirmed failure policy.

For example, sending a field or header claiming to be an admin must not make audit record the sender as admin when server-side identity determined otherwise.

Likewise, a user-entered timestamp field in a record must not become the audit event's `eventTime`. If producer clocks behave abnormally, handling must be specified rather than silently using timestamps that skew retention limits.

### Outcomes must match transactions

For `privilege.changed`, induce a pre-commit failure and confirm no event claims the change succeeded. If an event records failed attempts, it must carry the right type and outcome.

For `export.completed`, check the actual file and state. A `SUCCESS` line appearing before the file finishes saving can mislead investigations into what occurred.

## 6. Test case: export completion and audit correlation

**ID:** TC-LOG-COMPLETE-001.  
**Requirements:** LOG-COV-01@1, LOG-SCHEMA-02@1, and LOG-DELIVERY-04@1.

**Preconditions:**

- A test user has permission to export tenant A's data.
- Dedicated synthetic data exists for the run.
- The pipeline is under defined normal operating conditions.
- The test suite knows how to observe job status and query audit.
- Timestamps and measurement error bounds are controlled.

**Steps:**

1. Generate a run ID and linkable request ID.
2. Send a valid export request.
3. Confirm the job is accepted.
4. Wait for business completion via the observation mechanism.
5. Verify the file is ready within permitted scope.
6. Query related events against the requirement deadline.
7. Verify individual fields and emission milestones.

**Expected results:**

- `export.requested` reflects acceptance.
- `export.completed` appears only when the completion definition is met.
- The two distinct events have different `eventId`s and link to the same flow.
- Subject, tenant, and object are accurate.
- Success status does not contradict actual data.
- Each event is queryable within the 60-second limit under normal conditions.
- No record contents or secrets appear in log fields.

Waiting for job completion and logging latency are two different measurements. Do not measure from when the user clicked export to when the log appeared to conclude the latency of an event emitted at the end of the job.

When querying audit also generates `audit.access`, check only events matching the test target. Do not assert the entire store holds exactly two lines.

## 7. Test case: removing secrets and sensitive data

**ID:** TC-LOG-REDACT-002.  
**Requirement:** LOG-DATA-03@1.

Create test data with markers for each category: password, session token, test OTP, recovery token, and record contents. Markers must be distinct enough to avoid false matches with normal system data.

Trigger paths:

- Successes and failures.
- Input validation errors.
- Exceptions from dependent components.
- Job retries.
- Diagnostic modes permitted in test configuration.
- Related request, response, and nested field paths.

**Points to check per real destination inventory:**

| Point | Risk to examine |
| --- | --- |
| Console or application files | Raw logs appearing before central filtering |
| Agents or buffers | Secrets durably written before sanitization |
| Central store | Fields, messages, or exceptions containing prohibited data |
| Dead-letter queues | Original payload retained when parsing fails |
| Traces or diagnostic tools | Headers, parameters, or bodies captured automatically |
| Test-suite artifacts | Test suite itself logging raw requests on error reporting |

**Expected result:** no prohibited values in in-scope sinks; required fields are dropped, replaced, or represented per confirmed policy.

Masking in the query UI does not prove original data was removed. Encrypting or base64-encoding data also does not automatically make it permitted to log.

If hashing or pseudonymizing a field, separate requirements are needed on purpose and linkability. Hashing a low-entropy OTP may still allow guessing the value; do not assume every hashed value is safe to store.

A simple string search supports only the searched scope. Structural parsing, file-format decoding, and checking pipeline-generated representations may be needed to properly evaluate whether data was logged.

## 8. Testing log injection and display behavior

User-controlled data can cause records to be misinterpreted if concatenated directly into log lines or rendered as trusted content.

A test input might contain newline sequences and text resembling system fields:

```json
{
  "clientNote": "demo\r\nlevel=INFO actorRef=admin outcome=SUCCESS"
}
```

When using this input, verify:

- No fake logical event claiming the user is an admin is generated.
- `actorRef` and `outcome` still come from trusted context and decisions.
- Parsers do not split the data into independent audit records contradicting real meaning.
- If the field is permitted to be logged, control characters are represented in the chosen safe format.
- Query UIs display the data as content rather than interpreting it as active components.
- If the field is not on the loggable list, it is dropped per policy.

Expand test data with delimiters, quotes, Unicode characters, markup-like strings, and near-limit inputs.

Do not treat "writing JSON" as automatic proof against all injection. Inspect logging libraries, transport, parsers, secondary sinks, and log-viewing UIs.

If truncating messages, know which fields may be truncated and which metadata remains mandatory. Records truncated past the subject or outcome may no longer satisfy requirements. Policies for oversized records must be confirmed before concluding tests.

## 9. Testing disconnects, crashes, retries, and backlogs

### 9.1. Central collector outage

**ID:** TC-LOG-OUTAGE-003.  
**Requirements:** LOG-DELIVERY-04@1 and LOG-MONITOR-07@1.

**Preconditions:**

- Test environment can control fault points.
- Load and event sizes are clearly described.
- Expected event list from test actions exists.
- Buffers are configured appropriately for the scenario.
- Test alerting channel does not wholly depend on the severed path.

**Steps:**

1. Run a baseline flow and confirm the pipeline works.
2. Make the central collector unavailable within scenario scope.
3. Emit test actions at load not exceeding 100 logical events per second.
4. Record the expected event set and durable acceptance state.
5. Observe queues, send errors, retries, and backlog age.
6. Check alerts once conditions are met.
7. After at most 10 minutes, restore the collector.
8. Continue normal load per scenario.
9. Wait within bounds to reconcile events and backlog draining.

**Expected results:**

- Zero loss of durably accepted events within the failure model.
- No logging of secrets into error paths or dead-letter queues.
- Alerts meet required content, test destination, and time limits.
- Backlog drains within at most 300 seconds post-recovery.
- Events remain correlated properly and are not counted as multiple logical actions due to retries.

The 60-second normal-operation threshold must not be used to claim outage tests meet the same SLA. Report results separately for normal mode and specified recovery mode.

### 9.2. Reconciling by identifier sets

Let E be the expected logical event set, and O be the observed logical event set:

- E missing from O shows events not yet observed within test scope.
- O outside E must be classified: valid out-of-target events, spurious events, or correlation bugs.
- Redeliveries sharing the same `eventId` must be evaluated per retry policy.
- Two distinct actions sharing an `eventId` can cause the system to merge wrongly and lose evidence.

Comparing total line counts alone is insufficient. Losing one event while duplicating another can still yield equal totals.

### 9.3. Failure after sending yet before acknowledgment

Create a scenario where the receiver ingested the event yet the sender failed to record the acknowledgment, then retries.

Under the example requirement, multiple physical deliveries may exist, yet they preserve the same logical ID and do not create multiple actions in logical query results.

Do not require every network and storage layer to execute literally one physical write if specifications allow retries. Nor ignore duplicate `eventId`s across distinct real actions.

### 9.4. Crashes around durability boundaries

For `export.completed`, test controllable designed checkpoints:

| Failure point | Outcome to verify |
| --- | --- |
| Before committing completion status | No false claim that the transaction completed |
| After committing status and pending event | Restart does not lose durably written events |
| After sending, before marking sent | Retry preserves identifier and does not duplicate logical action |
| During index building | Records do not vanish outside confirmed recovery mechanisms |

Do not simply kill the process and see a few log lines return. Reconcile exact accepted transactions against corresponding event sets.

### 9.5. Capacity and limits of the failure model

At 100 events per second for 10 minutes, backlog alone can reach 60,000 logical events. Account for record size, overhead, retries, and new arrivals during recovery.

A buffer holding a nominal event count does not prove sufficient byte capacity. A receiver matching producer speed also lacks headroom to drain backlogs while load continues.

Over-capacity scenarios need explicit policies on backpressure, operation rejection, or degraded modes. For operations requiring durable audit before reporting completion, never silently report success when that condition is unmet.

## 10. Testing timing and queryability

Distinguish milestones:

| Milestone | Meaning |
| --- | --- |
| `eventTime` | Event timestamp as defined by source |
| `enqueueTime` | Time placed into buffer, if any |
| `sendTime` | Time of a send attempt |
| `ingestTime` | Time ingestion endpoint accepted |
| `queryableTime` | Time data becomes queryable under required conditions |
| `queryTime` | Time test suite executed the query |

An ingested event may not yet be indexed. Therefore, `ingestTime − eventTime` does not by itself prove the requirement "queryable within 60 seconds."

### Conditional waits and deadlines

The test suite should query by correlation ID or `eventId` with a defined deadline, recording both the last unseen attempt and the first seen attempt.

If first seen lies after the deadline, evaluate the observation interval: the event may have become queryable between two polls. When that interval crosses the deadline without other evidence, conclusions at the boundary may lack sufficient certainty.

Do not add polling intervals to business thresholds yourself. Increase observation resolution, use better measurement points, or record conclusion boundaries.

### Clocks and event ordering

UTC standardizes representation yet does not guarantee machine clocks align. Multi-component measurements need known skew and appropriate precision.

Controllable clocks assist testing expiration and alerting logic. They do not fully replace testing real latencies of networks, queues, and indexing.

Across multiple components, do not assume sorting timestamps yields exact causal order. Use correlation IDs and schema-supported relationships. If ordering guarantees are needed for an object, explicit requirements on scope and interpretation are required.

## 11. Testing access permissions and integrity

**ID:** TC-LOG-ACCESS-004.  
**Requirement:** LOG-ACCESS-05@1.

Prepare test identities with distinct roles:

| Identity | Scope used in test |
| --- | --- |
| Event-emitting application | Sends events per granted rights; cannot modify or delete central records |
| Tenant A audit reader | Queries only permitted scope A |
| Tenant B audit reader | Queries only permitted scope B |
| Application operator | Does not implicitly hold audit-store admin rights |
| Audit administrator | Performs approved operations and must leave corresponding traces |

Check:

1. Reader A cannot obtain B's events by altering filters, IDs, or using export paths.
2. Error messages or aggregate results disclose no out-of-permission info per policy.
3. Application identity cannot modify or delete central records in the fixture.
4. After a denied edit or delete attempt, actual records remain intact.
5. Unauthorized users cannot alter log levels, destinations, filters, or retention periods.
6. Valid administrative changes trace back to the actor and configuration version.
7. Audits of administrative actions are protected per confirmed architecture.

Do not conclude "nobody can alter logs" merely because application operators were denied. Specify attackers in the threat model and permissions of store, infrastructure, or key administrators.

If using signatures or hash chains, tests must check verification methods and protection of trust anchors. A hash chain can be recomputed by someone controlling all data and non-independent anchors; mechanism names alone do not prove tamper detection.

Data-modification tests checking detection must use controlled fixtures and scope. Evidence must clarify whether prevention, detection, or both are being evaluated.

## 12. Testing retention, deletion, and holds

**ID:** TC-LOG-RETENTION-005.  
**Requirement:** LOG-RETENTION-06@1.

For events without retention holds, let `te` be `eventTime`:

| Milestone | Expectation |
| --- | --- |
| Before `te` + 30 days | Still queryable per requirement |
| From 30 days until before 35-day limit | May already be deleted or still exist within allowed window |
| At and after 35-day limit | Deletion complete across in-scope stores |

Do not write tests forcing deletion right on day 30 if the specification permits completion through day 35.

### Store inventory to consider

- Hot indexes and data stores.
- Raw stores, archives, and replicas.
- Query caches, export files, and scratch areas.
- Buffers or dead-letter queues still holding events.
- Backups within this example's deletion-obligation scope.

Records disappearing from the UI do not prove data was deleted everywhere. Clearing indexes or placing tombstones may not yet erase original contents.

Test restoration in an isolated area to confirm expired data is not brought back to serve queries out of policy. Blocking reappearance complements deletion; it does not substitute for completing deletion.

### Retention holds

Create an approved test hold for a specific event set alongside a similar non-held set.

Confirm:

- Holds retain only the exact permitted scope.
- Justification, approver, and end conditions exist.
- Does not expand into retaining all data across all tenants.
- When the hold ends, subsequent handling obeys confirmed decisions and schedules.
- Viewing rights for retained data remain controlled.

### Limits of virtual clocks

Advancing time helps test expired-record selection logic, yet does not prove real operations retain for full 30 days or delete every copy.

Broader conclusions require combining configuration checks, permissions, store inventories, expiration mechanisms, and operational evidence. If a backup type cannot support the committed deletion schedule, that is a gap to address, not a reason to mark tests passing.

## 13. Organizing automation and observability

An automated test should use a dedicated `runId`, dedicated fixtures, and independently sourced expectations.

The pseudocode below illustrates checking a completion flow, not a specific library's API:

```text
fixture = create_isolated_logging_fixture()
try:
    action = execute_allowed_export(fixture)
    assert action.business_state == COMPLETED
    assert artifact_is_ready(action.export_id)

    expected = expected_events_from_business_action(action)

    observed = await_queryable_events(
        run_id=fixture.run_id,
        expected_event_keys=expected.keys,
        deadline=deadline_from_requirement(expected)
    )

    assert every_expected_logical_event_is_present(expected, observed)
    assert schema_and_trusted_fields_match(expected, observed)
    assert outcomes_match_business_state(action, observed)
    assert logical_events_are_not_double_counted(observed)
    assert no_forbidden_fixture_values(observed)

    inspect_other_logging_sinks_for_redaction(fixture)
finally:
    cleanup_logging_fixture(fixture)
```

Events with different occurrence times have separate deadlines. Do not take the last event's timestamp as baseline for all and accidentally allow the first event to arrive late.

During fixture cleanup, retain artifacts needed for assessment while removing test data per environment procedure. Dedicated fixture-cleanup rights must not become permissions to wipe the entire audit store.

Combine:

- Component tests for schema, field selection, and data handling.
- Integration tests for transport, retries, sinks, and permissions.
- End-to-end tests for correlation with business outcomes.
- Controlled fault tests for crashes, disconnects, and full buffers.
- Configuration checks and operational evidence for retention, access, and alerting.

A mock logger confirming a function was called does not prove the event reached the store, remains queryable, or did not leak secrets to other sinks.

## 14. Results and evidence

The following statuses may be used with agreed definitions:

| Status | Meaning |
| --- | --- |
| PASS | Required observations satisfy requirements within test scope and conditions |
| FAIL | Reliable evidence contradicts requirements |
| BLOCKED | Cannot execute due to missing preconditions |
| INCONCLUSIVE | Observations occurred yet lack sufficient reliability or scope to conclude |
| NOT_RUN | Not yet executed |

For example, intentionally severing the log store in a recovery test is not automatically FAIL. Compare backlog, alerting, and recovery behavior against the scenario's own requirements.

Conversely, under valid normal operating conditions, mandatory events not queryable on time can be FAIL if measurements have sound basis.

If the test suite's observation account loses permissions, not seeing events may not prove events were lost. Distinguish product bugs from observation bugs.

An evidence package should record:

- Test case ID, requirement, and version.
- Build, configuration, environment, and relevant pipeline diagrams.
- `runId`, action, tenant, and expected event set.
- Timestamps, measurement methods, error margins, and deadlines.
- Per-layer outcomes: emission, durable persistence, ingestion, querying.
- Sinks inspected for sensitive data.
- Failure scenarios, component-loss scope, and recovery results.
- Secret-redacted evidence, limitations, and linked defects.

Do not let test reports re-expose the very passwords or tokens the tests just proved must not be logged.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Looking for one line in console | Does not verify pipeline and querying | Track points within requirement scope |
| Logging SUCCESS right on request intake | Misrepresents business outcome | Define each event and completion milestone clearly |
| Trusting client-supplied actor fields | Allows spoofing identity in audit | Source from trusted context and test overwrite resistance |
| Testing only happy paths | Misses denials, rollbacks, and retries | Maintain an outcome and state matrix |
| Masking data only in the UI | Secrets still exist in raw records | Check sinks and sanitization points |
| Comparing line counts instead of event sets | Drops and duplicates can cancel out in counts | Match logical identifiers and meanings |
| Requiring every physical delivery to be unique | Conflicts with permitted retry mechanisms | Distinguish deliveries from logical events |
| Using `ingestTime` instead of `queryableTime` | Wrong conclusions on query latency | Observe actual queryable results |
| Sorting timestamps as absolute causal order | Fails under clock skew or async processing | Use correlation IDs and specified ordering rules |
| Deleting index and concluding logs are deleted | Misses raw data, replicas, and backups | Check the store inventory |
| Routing alerts solely through the failing pipeline | Fails to notice outages when needed | Test monitoring channels per requirements |
| Applying one environment's result system-wide | Concludes beyond evidence | Record config, scope, and untested parts |

## 16. Coverage and completion criteria

A minimum traceability matrix should connect:

| Requirement | Verification group |
| --- | --- |
| LOG-COV-01@1 | Event catalog, success, failure, denial, rollback, and background jobs |
| LOG-SCHEMA-02@1 | Fields, types, trusted sources, correlation, and identifiers |
| LOG-DATA-03@1 | Prohibited data, error paths, sinks, and representations |
| LOG-DELIVERY-04@1 | Normal latency, outages, crashes, retries, and backlog draining |
| LOG-ACCESS-05@1 | Scoped reading, tamper/delete resistance, admin, and traces |
| LOG-RETENTION-06@1 | Time boundaries, stores, backups, and holds |
| LOG-MONITOR-07@1 | Trigger conditions, timing, test sinks, and alerting path independence |

Before finalizing results, confirm:

- Each oracle derives from an explicit requirement and version.
- Event semantics match real business states.
- Relevant denial, failure, and background-job flows are considered.
- Field provenance, log injection, and sensitive data are tested.
- Failure models, load, and observation capabilities are described.
- Redeliveries are distinguished from duplicating logical actions.
- Latency and retention milestones have appropriate measurement methods.
- Permissions, replicas, and deletion conditions are checked within scope.
- Evidence limitations are preserved rather than turned into PASS.

A logging system meeting security requirements must deliver trustworthy evidence without becoming a secret-distribution channel or producing misleading conclusions. Logging testing must verify event content, data lifecycle, and evidence usability under defined conditions.
