# Sufficient Evidence for a Conclusion and What Remains Unobserved

## 1. How Far Does a Pass Result Go?

A tester runs a room-booking flow on staging: sends a booking request, the API returns 201, and the UI displays "Booked." The test is marked Pass. Later, users report that meetings never appear on Calendar Provider. Upon investigation, the team finds the API wrote the internal booking yet the sync event stayed stuck in a queue.

The initial test may well have Passed its test case expectation, yet concluding "the entire booking and calendar-sync workflow works properly" goes beyond what was observed. The tester checked the response and UI, never checking event status in the external system.

This is the issue of **evidence sufficiency**. A responsible conclusion must align with:

- The specific claim being made.
- Tested scope, conditions, and version.
- Quality and independence of evidence.
- What was observed versus what remained unobserved.
- Risks of generalizing beyond existing results.

In the **Evaluation Basis** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, this lesson teaches how to judge whether current evidence sufficiently supports a statement or decision. You will learn to separate facts, inferences, and hypotheses; spot observation gaps; combine multiple evidence sources; express confidence proportionally; and choose next checks.

After this lesson, you can:

1. Write clearly scoped claims and identify required evidence types.
2. Distinguish observation, evidence, inference, hypothesis, and conclusion.
3. Evaluate evidence by relevance, validity, reliability, completeness, independence, freshness, and traceability.
4. Spot what remains unobserved, even when tests Pass.
5. Understand why "seeing no bug" does not equal "having no bug."
6. Combine logs, metrics, traces, data, test results, and independent sources for cross-verification.
7. Assess representativeness of samples, environments, and execution conditions.
8. Present proportional conclusions, disclose limits, and propose follow-up evidence by risk.

**Running scenario (hypothetical learning example):** a meeting-room booking system comprising web UI, Booking API, database, message broker, Calendar Provider, and Notification Worker. All IDs, outcomes, and figures in this lesson are illustrative examples, not results from a real system.

## 2. Claim, Observation, Evidence, and Conclusion

### 2.1. A Claim Is a Statement Requiring Support

A **claim** is what you want to assert. Examples:

- Booking creation API returns responses conforming to contract.
- Confirmed bookings are stored persistently.
- No two Confirmed bookings overlap for the same room.
- Calendar Provider receives accurate events.
- System meets p95 target under the reference workload.
- Viewer users cannot cancel someone else's booking.

Broader claims demand broader, more diverse evidence. "API returns 201 for valid requests" is narrow. "The booking workflow always works properly" is very broad, spanning many roles, states, integrations, and failure conditions.

### 2.2. Observation Is What Is Directly Observed

An **observation** is something recorded at a specific point and moment:

- HTTP response returned status 201.
- UI displayed "Booked."
- Database query returned a booking ID.
- Queue holds an event with a specific ID.
- p95 metric in the measurement window was 1.8 seconds.
- Log recorded one timeout.

Observations require context: build, environment, timestamp, test data, account/role, and collection method. Without context, the exact same value can be misread.

### 2.3. Evidence Is Information Used to Support or Refute a Claim

**Evidence** is data, results, or records used to evaluate a claim. Evidence may include:

- Test results and assertions.
- Sanitized requests/responses.
- Logs, traces, and metrics.
- Before/after data states.
- Review reports or static analysis outputs.
- Audit records.
- Survey or user observation outputs gathered via defined methods.
- Environment, build, and configuration records.

An observation becomes useful evidence only when tied clearly to the claim, source, timestamp, and collection method.

### 2.4. Inference and Hypothesis

- **Inference:** an intermediate conclusion drawn from one or more observations using logic or a model.
- **Hypothesis:** a plausible explanation requiring further verification.
- **Conclusion:** final judgment within the scope of defined evidence and criteria.

Example:

| Type | Content |
| --- | --- |
| Observation | API returned 201 and bookingId BK-1001 |
| Observation | DB query read BK-1001 with status Confirmed |
| Observation | Calendar Provider lacked a matching event at time T |
| Inference | Internal booking write completed; external sync had not completed at T |
| Hypothesis | Worker may not have received the event, or provider call timed out |
| Bounded conclusion | Internal booking is confirmed; no evidence yet that Calendar synced at inspection time |

Never promote a hypothesis to root cause without verifying evidence.

### 2.5. Chain of Reasoning

~~~mermaid
flowchart TD
    A["Claim to evaluate"] --> B["Define scope and criteria"]
    B --> C["Collect observations"]
    C --> D["Check source and evidence quality"]
    D --> E["Compare with expected / oracle"]
    E --> F["Analyze inferences and gaps"]
    F --> G{"Sufficient evidence for claim in scope?"}
    G -- "Yes" --> H["Bounded conclusion"]
    G -- "Not yet" --> I["State unknowns and gather more evidence"]
    I --> C
~~~

A good conclusion tells readers which claim was evaluated and which evidence backs it.

## 3. Define Claims Before Gathering Evidence

### 3.1. Decompose Broad Claims into Testable Claims

Broad claim: "The booking feature works well."

Can be decomposed into:

1. Employee users have permission to create valid bookings.
2. API returns responses conforming to contract.
3. Bookings persist with the right state.
4. No two overlapping Confirmed bookings are created for the same room.
5. Calendar events are created per contract.
6. Notifications are sent or held in Pending properly per rules.
7. Unauthorized users cannot read or cancel out-of-scope bookings.
8. Booking flow meets performance targets under defined workload.

Each claim has distinct oracles, observation points, and boundaries. Splitting claims prevents using one screenshot to support unrelated assertions.

### 3.2. Write Conditional Claims

A test claim should specify:

- **Subject:** feature, service, data, or user group.
- **Behavior/property:** what needs verification.
- **Conditions:** build, environment, role, data, load.
- **Time scope:** single run, measurement window, or phase.
- **Criteria:** which source defines Pass/Fail.
- **Boundaries:** excluded conditions.

Example:

> On build RC-8 in staging, using an Employee account and available room ROOM-A, the booking creation API responds per API-BOOK-v2 and persists one Confirmed booking with a unique booking ID.

This claim can be backed by request/response logs and final DB queries. It says nothing about Calendar Provider, concurrency, or high load.

### 3.3. Use a Claim–Evidence Matrix

| Claim ID | Claim | Required Evidence | Uncovered Aspects |
| --- | --- | --- | --- |
| CL-01 | API responds per contract | Request/response, API version, schema validation | Persistence and side effects |
| CL-02 | Booking persists accurately | DB state, booking ID, status, audit | Calendar sync |
| CL-03 | No duplicate bookings | Concurrent run, final data, invariant | All production configs/loads |
| CL-04 | Calendar event created properly | Provider record, externalReference, trace | Provider behavior outside sandbox |
| CL-05 | p95 meets target | Load report, workload, window, percentile | Loads outside tested profile |

A claim–evidence matrix reveals which claims have evidence and which remain mere assumptions.

## 4. Attributes of Strong Evidence

### 4.1. Relevance

Evidence must directly support the claim.

For instance, a UI screenshot supports "UI displayed the message," yet cannot prove data committed in the database. Logs from another worker also fail to support a claim about the investigated request without a matching correlation ID.

### 4.2. Validity

Collection methods must measure what actually needs evaluation:

- Metrics are defined properly.
- Oracles rest on authoritative sources.
- Test data satisfies preconditions.
- Measurement points capture exact start/end boundaries.
- Tools and configurations fit the purpose.

For example, measuring health-endpoint latency is invalid if the claim concerns how fast users complete a booking transaction.

### 4.3. Reliability / Repeatability

Evidence needs methods stable enough for others to inspect or reproduce:

- Identical build and conditions yield explainable results.
- Timestamps and IDs are complete.
- Logs are untruncated and unaltered in meaning.
- Test procedures are documented.
- Measurement tools have adequate resolution.

A single result from an erratic environment must be interpreted cautiously.

### 4.4. Completeness

Evidence must cover essential parts of the claim. For instance, claiming "booking is synced" may require:

- Internal booking ID.
- External reference.
- Provider event ID.
- Sync status.
- Timestamp and contract version.

Without provider-side evidence, conclusions can only state the request was sent or accepted per response, depending on contract.

### 4.5. Independence

Multiple sources increase confidence only when they do not merely echo one underlying dataset or shared wrong assumption.

Example:

- UI reads status from the API.
- A UI screenshot and API response may reflect two views of the exact same data source.
- An independent database query and a Calendar Provider record supply distinct viewpoints.

Do not count screenshots or logs as independent pieces of evidence if they originate from a single event.

### 4.6. Freshness

Evidence must belong to the relevant build, version, environment, and timeframe. A load report from an old build does not support claims about a new build after connection-pool changes.

### 4.7. Traceability

Evidence should link back to:

- Test ID/run ID.
- Requirement/risk/claim ID.
- Build/commit.
- Environment/configuration.
- Test data and account.
- Timestamp and correlation ID.
- Related defects or decisions.

### 4.8. Integrity and Provenance

Know where evidence came from, who collected it, whether it was modified, and whether it remains intact. When redacting sensitive fields, note how sanitization was done. Never put tokens, passwords, or unnecessary personal data into tickets.

### 4.9. Evidence Quality Checklist Table

| Attribute | Verification Question |
| --- | --- |
| Relevance | Does the evidence directly support the claim? |
| Validity | Does the method measure the exact attribute under evaluation? |
| Reliability | Can results be re-checked or explained? |
| Completeness | Are any crucial steps, layers, data, or states missing? |
| Independence | Does the source genuinely contribute new information? |
| Freshness | Does it match the current build, version, and timeframe? |
| Traceability | Are IDs and links to test/run/requirement present? |
| Integrity | Are provenance and any transformations documented? |

## 5. Sufficiency Does Not Equal Quantity

### 5.1. Many Weak Artifacts Still Fall Short

Suppose you have:

- 12 screenshots all showing the UI displaying "Booked."
- 4 frontend logs all stating "booking success."
- 3 tests sending the same request on the same build.

If all rely solely on a 201 response without verifying persistence, they fail to prove the booking survived durably or synced externally.

Conversely, a single clear, direct artifact from the right measurement point supports a narrow claim well. A database query after transaction commit can prove a specific booking existed in Confirmed status at inspection time.

### 5.2. Evidence Sufficiency Depends on the Claim

| Claim | Evidence Sufficient for Narrow Scope | Missing Evidence for Broader Claim |
| --- | --- | --- |
| UI displays message | Screenshot/video and build | Persistence, side effects |
| API follows schema | Response validated against schema/version | Business logic and final data |
| Booking committed | Transaction result or authoritative readback | Durability across restart/restore |
| No duplicates created in run | Final run data with IDs and concurrency setup | All loads, all race conditions |
| p95 meets target under workload | Load report with right profile/window/metric | Other workloads or long-term production |
| Calendar synced | Verified provider-side event and mapping | Provider outage and retry scenarios |

### 5.3. Evidence for One Instance vs. Evidence for a General Rule

One passing run supports "this test case Passed on build X under conditions Y." It does not automatically support "the feature is always right."

Broadening a claim requires evidence across:

- Diverse data conditions and states.
- Key roles and paths.
- Representative environments.
- Appropriate repetition or sampling.
- High-impact failure modes.
- Unobserved risks.

## 6. What Remains Unobserved

### 6.1. Unobserved Does Not Mean Non-Existent

Tests can fail to observe:

- An untriggered code branch.
- An event stuck in a queue after API responds.
- A rare bug occurring only under simultaneous requests.
- Legacy data appearing only after migration.
- A permission applying only to another role or tenant.
- A dependency outage occurring outside test execution windows.
- A defect triggered only on untested browsers/devices.

Observing no failure never proves failure cannot occur.

### 6.2. Types of Observation Gaps

| Gap | Example | How to Fill |
| --- | --- | --- |
| Functional path | Never tested cancelling recurring series | Add test conditions and oracles |
| Data state | Never checked final record | Authorized query/data reconciliation |
| Integration | Never verified provider received event | Provider-side evidence or trace |
| Timing | Never tested timeout/retry | Controlled fault simulation |
| Concurrency | Tested only sequential requests | Concurrent tests |
| Environment | Tested only on Chrome | Expand browsers/devices per scope |
| Role/tenant | Tested only Tenant A Employee | Test relevant roles and tenants |
| Duration | Ran test for 2 minutes | Soak/endurance testing by risk |
| Recovery | Never restored backup | Restore drill |
| Observability | Lacked correlation IDs | Add tracing or alternative evidence |

### 6.3. Maintaining an Unknowns List

Each unknown should capture:

- What is unknown.
- Affected claim/risk.
- Why it remained unobserved.
- Impact if assumption fails.
- How to collect evidence.
- Owner and review timing.
- Status: Open, Investigating, Accepted, or Resolved per process.

Example:

| Unknown ID | Unobserved Item | Affected Claim | Action |
| --- | --- | --- | --- |
| U-01 | Does Calendar Provider store event after timeout? | CL-04 | Check provider record and retries |
| U-02 | Do bookings survive database failover? | CL-02 | Failover test and data reconciliation |
| U-03 | Can Viewer in another tenant read booking? | CL-06 | Authorization/tenant isolation test |
| U-04 | How fast does queue drain backlog? | CL-07 | Measure drain rate and oldest message age |

## 7. "No Error Observed" Is Not "No Error Exists"

### 7.1. Interpret Negative Evidence Carefully

Suppose a tester runs 20 trials and sees no duplicate booking error. You can state:

> Across 20 runs under recorded configuration and data, no duplicate bookings were observed.

Avoid stating:

> The system cannot create duplicate bookings.

The second statement is an absolute claim far exceeding 20 trials' evidence.

### 7.2. Detection Capability Depends on Observability

A test can miss failures if:

- Assertions inspect only responses, not persisted data.
- Logs are missing or lack correlation IDs.
- Tests terminate before async processing finishes.
- Queries inspect only one tenant or partition.
- Metrics report averages, hiding p95/p99 tails.
- Tests fail to trigger race conditions.
- Cleanup erases evidence.

Thus, evaluate the **observability** of testing itself.

### 7.3. Distinguishing Absence of Evidence from Evidence of Absence

- **Absence of evidence:** no evidence yet showing the phenomenon occurred.
- **Evidence of absence:** sufficiently strong evidence within a defined scope showing the phenomenon did not occur or does not exist where inspected.

For example, a query confirming zero overlapping Confirmed bookings in a defined dataset proves the invariant at query time. It still does not prove race conditions cannot occur in future requests.

### 7.4. Negative Tests Need Oracles Too

"Sent bad request and saw no crash" is not enough. Expected outcomes may include:

- Request rejected with contract error code.
- No new booking created.
- No event emitted.
- Prior state left unaltered.
- Audit/security event logged per policy.

Check both responses and side effects to confirm proper rejection.

## 8. Representativeness of Samples and Test Conditions

### 8.1. Is Test Data Representative?

Test data should reflect critical categories and conditions:

- Typical and boundary values.
- Legacy and newly created data.
- Different roles/tenants.
- Time zones and locales.
- High-volume or richly linked data.
- Rare but high-impact states.
- Malformed or invalid inputs.

A dataset containing only single-day bookings fails to represent recurring series spanning months/years or different time zones.

### 8.2. Is the Environment Representative?

Compare:

- Runtime and service versions.
- Database/queue settings.
- Network latency and topology.
- Feature flags.
- Credentials/scopes.
- Dataset and volume.
- Provider sandbox versus production provider.
- Resource limits and scaling policies.

If staging uses a mock provider, tests verify how the SUT handles simulated responses without proving real integration.

### 8.3. Sampling and Run Counts

Run counts should fit the claim and risk level. No universal number fits all tests:

- Simple deterministic logic may need equivalence partitions and boundaries.
- Race conditions require multiple coordinated runs plus final-state evidence.
- Reliability/soak testing requires sufficient duration to observe time-dependent behavior.
- Usability requires representative user samples and tasks.
- Performance requires defined workloads, warm-up, measurement windows, and request mixes.

Never pick iteration counts solely to hit an attractive pass percentage.

### 8.4. Unrepresentative Samples Yield Wrong Conclusions

For example, 100 requests from one Employee account in one tenant cannot support claims that authorization works for Admin, Viewer, and other tenants. Large yet uniform samples remain unrepresentative.

## 9. Repeatability, Reproducibility, and Evidence Stability

### 9.1. Reproducibility

A result is reproducible when others can repeat the method under matching conditions and see why the result occurred.

Record:

- Build/commit and configuration.
- Test case/version and test basis.
- Preconditions, data, and account/role.
- Environment and dependency versions.
- Steps, workload, and timing.
- Random seeds or generated inputs if any.
- Expected, actual, and evidence.
- Tools and versions when they affect outcomes.

### 9.2. Repeatability vs. Reproducibility

Terminology varies by organization, yet commonly distinguishes:

- **Repeatability:** same person, setup/config, and method re-running yields consistent outcomes.
- **Reproducibility:** another person or environment can re-execute from clear records and reach equivalent evaluations within defined bounds.

A test runnable only on its author's laptop without reproducible instructions or environments produces weak, hard-to-verify evidence.

### 9.3. Flaky Tests Undermine Conclusions

If outcomes vary under identical conditions, investigate:

- Product race conditions.
- Test timing assumptions.
- Shared mutable data.
- Incomplete cleanup.
- Unstable external dependencies.
- Overloaded or resource-starved environments.
- Assertions relying on unguaranteed ordering.

Never auto-retry until Pass and discard failing runs. Keep complete history and assess whether flakiness itself reveals a product failure.

## 10. Combining Multiple Sources for Cross-Verification

### 10.1. Triangulation — Cross-Checking Multiple Angles

**Triangulation** combines multiple sources or methods to evaluate a single claim. Example for "booking is synced":

1. Booking API records booking ID.
2. Database holds Confirmed record.
3. Message Broker logs published event.
4. Notification/Calendar Worker shows processing trace.
5. Calendar Provider holds event with matching externalReference.

When sources agree on IDs, timestamps, and states, evidence is far stronger than inspecting API response alone.

### 10.2. Multiple Sources Do Not Automatically Mean Independence

Example:

- UI reads the same API response.
- Frontend log records that exact response.
- Screenshot captures UI right after response arrives.

These three artifacts may trace back to one data source. They prove UI rendering, not three independent verifications of persistence.

### 10.3. Evidence Chain Example

| Step | Source | What It Supports | What It Does Not Prove |
| --- | --- | --- | --- |
| Request | Client/network trace | Request was sent properly | Server committed |
| Response | API response | API responded per contract | Durable persistence |
| Persistence | DB record | Record existed at query time | Provider received event |
| Messaging | Broker/message log | Event published/acked per contract | Consumer processed it |
| Consumer | Worker trace | Worker processed event | Provider saved accurately |
| External state | Provider record | Event exists with valid mapping | All users saw event |

An evidence chain pinpoints where evidence stops. If a link is missing, narrow the claim accordingly.

### 10.4. Cross-Checking Requires Shared Keys

When correlating across sources, use meaningful identifiers:

- Request ID/correlation ID.
- Booking ID.
- Event ID/message ID.
- External reference.
- Properly sanitized or encoded Tenant ID.
- Timestamps and versions.

Matching logs solely by nearby timestamps risks conflating distinct transactions.

## 11. Assessing Certainty and Inference Strength

### 11.1. Use Language Matching Evidence Strength

| Phrasing Level | When Appropriate | Example |
| --- | --- | --- |
| Directly observed | Clear artifact from valid source | "Response for request R-14 was 201." |
| Supported in scope | Multiple fitting pieces of evidence, clear scope | "In run R-14, booking saved and read back successfully." |
| Indicative / plausible | Evidence suggests yet does not confirm | "Logs suggest worker may have timed out." |
| Insufficient evidence | Missing sources or conditions | "Cannot confirm Calendar Provider stored event yet." |
| Refuted in test conditions | Test yielded counterexample against clear oracle | "Two concurrent requests created two Confirmed bookings in this run." |

Avoid words like "guaranteed," "always," or "never" when methods cannot back absolute claims.

### 11.2. Do Not Assign Arbitrary Confidence Percentages

Labels like High/Medium/Low can help if criteria are defined. Writing "95% confident" without statistical models, sampling methods, and valid assumptions creates false precision.

When using confidence labels, explain:

- Oracle quality.
- Coverage of critical conditions.
- Representativeness of environment/data.
- Source independence.
- Repeatability.
- Remaining gaps and risks.

### 11.3. Evidence Supports a Claim, Not Everything Around It

A passing API response test does not prove:

- Database durability across failover.
- External provider synchronization.
- Correct authorization across all roles.
- Performance under all loads.
- Bug-free unexecuted branches.

Keep every conclusion anchored to its claim and scope.

## 12. Distinguishing Correlation, Causation, and Impact

### 12.1. Co-Occurring Events Do Not Prove Causation

For example, after deploying build RC-8, both error rate and queue lag rose. Queue lag may contribute to failing requests, yet both might also stem from an external dependency or traffic spike.

To determine causation, use:

- Exact timelines.
- Change/deployment records.
- Correlation IDs and traces.
- Controlled before/after comparisons where fitting.
- Per-dependency checks.
- Controlled reproduction or approved fault injection.
- Data-backed hypothesis verification.

### 12.2. Do Not Conclude Root Cause from One Symptom

| Observation | Plausible Hypotheses | Additional Evidence Needed |
| --- | --- | --- |
| API timeout | Slow DB, network, connection pool, or slow provider | Trace spans, DB metrics, network logs |
| Missing booking after failover | Replication lag or uncommitted transaction | Commit markers, replication logs, recovery points |
| Duplicate notification sent | Duplicate event or non-idempotent consumer | Message IDs, delivery counts, notification records |
| UI shows stale data | Stale cache or unrefreshed query | Cache key/TTL, API responses, DB state |

Reports should separate **observed symptoms**, **suspected causes**, and **confirmed root causes**.

### 12.3. Before/After Comparisons Require Variable Control

If build, data, environment, load, and configuration change simultaneously, attributing outcome to one factor is hard. Change one variable at a time when possible, or clearly disclose uncontrolled variables.

## 13. Evidence for Common Claim Categories

### 13.1. Functional Claims

Example: "Owners can cancel valid bookings."

Evidence should include:

- Requirements/acceptance criteria.
- Account/role and booking state.
- Request or UI action.
- Response.
- Final state.
- Relevant side effects like audit/calendar if in scope.

### 13.2. Data and Integrity Claims

Example: "Confirmed bookings are not lost after restart."

Evidence should include:

- Record ID and pre-restart state.
- Commit timestamp or transaction acknowledgment.
- Restart event and build/config.
- Post-restart query.
- Reconciliation of counts, keys, and invariants.
- Scope limits regarding replicas/backups if untested.

### 13.3. Performance Claims

Example: "Room-search API p95 is under 2 seconds at 50 VUs."

Evidence should record:

- Workload profile and concurrency.
- Warm-up and duration.
- Request mix and data.
- Environment/hardware.
- Percentile formula and sample count.
- Error rate, throughput, and resource metrics.
- Outliers, retries, and failed request handling.

Reporting average latency alone is insufficient when the claim uses p95.

### 13.4. Security Claims

Example: "Viewers cannot read private bookings."

Evidence should include:

- Threat/requirement or policy.
- Viewer account and tenant.
- Tested endpoints/resources.
- Responses and side effects.
- Cross-role/cross-tenant checks.
- Relevant audit/security logs.

A single 403 on one endpoint does not prove every endpoint is protected.

### 13.5. Usability / Accessibility Claims

Evidence may require:

- Representative scenarios and user cohorts.
- Devices/browsers and assistive technologies.
- Evaluation rubrics or criteria.
- Observed task completions, errors, and feedback.
- Participant counts and sample limits.
- Appropriate qualitative and quantitative data.

One internal reviewer saying "easy to use" cannot support claiming all users succeed at the task.

## 14. When to Gather More Evidence

### 14.1. Signs Evidence Is Insufficient

- Claim is broader than executed tests.
- Oracle is unapproved.
- Only one layer in a multi-system flow was observed.
- Data or environment is unrepresentative.
- Results are non-reproducible.
- Evidence sources depend on one another.
- Metrics mismatch claim definitions.
- Critical tests are Blocked/Not Run.
- Unexplained findings or failures remain.
- High-impact risks lack checks.

### 14.2. Pick Next Evidence by Information Value

Gathering more data arbitrarily is not always better. Pick checks offering the largest uncertainty reduction:

1. Which claim drives the decision?
2. Which gap leaves that claim unsupported?
3. Which check distinguishes competing hypotheses?
4. Which source is independent and trustworthy?
5. Can it run in a safe environment?
6. How would results alter the decision?

For instance, when unsure if Calendar Provider saved an event after timeout, taking more UI screenshots adds little value. Querying provider records by externalReference or checking provider-side traces holds much higher information value.

### 14.3. Stop When Sufficient for Scoped Decisions

"Sufficient evidence" does not mean collecting all conceivable data. Stop when:

- Claims are clearly bounded.
- Evidence quality fits the need.
- Material risks are evaluated.
- Remaining gaps are disclosed openly.
- Decision owners have enough information to act.
- Expected extra evidence would not materially change decisions or is weighed against cost/risk.

Stopping criteria must match severity. High-severity security or data-loss risks demand stronger evidence than minor visual polish.

## 15. Reporting Conclusions and Evidence Limits

### 15.1. Claim–Evidence Report Structure

A report should answer:

1. **Claim:** what is being evaluated?
2. **Scope:** which build, environment, roles, data, and timeframe?
3. **Test basis/oracle:** where do expected outcomes come from?
4. **Evidence:** which artifacts and results support it?
5. **Quality:** is evidence relevant, valid, independent, and current?
6. **Unknowns:** what remains unobserved or unverified?
7. **Conclusion:** to what extent is the claim supported?
8. **Risk/next action:** residual risks, next checks, and owner?

### 15.2. Bounded Conclusion Example

**Claim:** booking is persisted when creation API succeeds.

> On build RC-8 in staging, using an Employee account and request R-14, the API returned 201 per contract API-BOOK-v2. Querying the database after the response confirmed booking BK-1001 exists in Confirmed status. Evidence supports the claim that this booking persisted in the database at inspection time. Durability across database failover or restore was not tested, nor was Calendar Provider event receipt confirmed. Conclusions therefore do not extend to recovery resilience or external synchronization.

### 15.3. Insufficient Evidence Report Example

**Claim:** all confirmed bookings sync to Calendar Provider.

> In run R-22, 18/18 booking requests returned 201 and the UI displayed "Booked." The team has not yet collected provider-side records or verified event consumer processing. Current observations support only SUT responses and UI display; evidence is insufficient to conclude Calendar Provider stored all 18 events. Reconcile externalReference and provider event IDs per booking, and inspect queue backlog and retries.

### 15.4. Do Not Bury Limitations in Footnotes

Place limitations right alongside the related claim. Never tuck a vague "some limitations apply" at the bottom where readers might construe earlier conclusions as absolute.

## 16. Practice Exercise: Assessing Evidence for a Claim

### 16.1. Scenario

The team tests a Booking System build. Hypothetical outcomes:

- 20 valid booking requests all returned 201.
- UI displayed "Booked" for all 20.
- Database queries found 20 Confirmed bookings.
- Queue logs show 20 events published.
- Notification Worker processed 19 events.
- Calendar Provider sandbox holds 18 events.
- Two missing events may be awaiting retry; traces are incomplete to confirm.
- Tests used only one Employee account, one tenant, and one non-conflicting time slot.

**Tasks:**

1. Write at least three separate claims without lumping the whole flow into one sentence.
2. Categorize existing observations and evidence.
3. Which claims are well-supported? Which lack sufficient evidence?
4. Identify two evidence sources that may lack independence.
5. List what remained unobserved.
6. Propose three high-information-value follow-up evidence steps.
7. Write a bounded conclusion for "bookings are persisted."
8. Write an "insufficient evidence" conclusion for "all events synced."
9. List additional conditions to check before extending claims across all roles/tenants.

### 16.2. Suggested Analysis

| Claim | Evidence | Evaluation |
| --- | --- | --- |
| API responded successfully for 20 requests | 20 responses of 201 | Supported within run and recorded conditions |
| 20 bookings persisted Confirmed | DB holds 20 Confirmed records | Supported at query time; durability unproven |
| 20 events published | Queue log shows 20 publishes | Supported per log/broker semantics |
| Notification processed all 20 | Worker processed 19 | Refuted by current data or incomplete |
| Calendar holds all 20 events | Provider holds 18 | Unmet; 2 events missing |
| System works properly for all roles | Tested only Employee | Insufficient evidence |

### 16.3. Helpful Follow-Up Evidence

- Query queue/DLQ by event ID to locate the two missing events.
- Pull worker traces and retry history by correlation ID.
- Reconcile provider records by externalReference.
- Re-run with Viewer/Admin and other tenants per scope.
- Inspect final data and side effects after retries complete.

### 16.4. Self-Assessment Criteria

A strong response:

- Splits claims by layer and behavior.
- Separates observations from inferences.
- Does not treat 20 responses of 201 as proof of 20 provider events.
- Explicitly flags the two missing events and unknown status.
- Picks follow-up checks targeting exact gaps.
- Bounds conclusions with scope, build, conditions, and limitations.

## 17. Project Record Templates

### 17.1. Claim–Evidence Record

~~~text
Claim ID:
Claim statement:
Requirement / risk / decision:
Scope (build, environment, role, data, time):
Expected / oracle:
Evidence IDs and sources:
Direct observations:
Inference:
Hypotheses not yet verified:
Evidence quality (relevance, validity, reliability, independence, freshness):
Conclusion within scope:
Unknowns / limitations:
Next evidence / owner:
~~~

### 17.2. Observation Log

~~~text
Observation ID:
Timestamp / timezone:
Build / environment:
Test run / test case:
Account / role / tenant:
Input / initial state:
Observed value or event:
Source (API, UI, DB, log, metric, trace):
Correlation / entity ID:
Collection method:
Sanitization / transformation:
Evidence location:
~~~

### 17.3. Unknowns Register

~~~text
Unknown ID:
What is not observed or not known:
Affected claim / risk:
Why it matters:
Current assumptions:
Potential impact if assumption is wrong:
Evidence needed:
Owner:
Due date / review trigger:
Status:
~~~

### 17.4. Conclusion Summary

~~~text
Claim:
Scope and conditions:
Test basis / oracle:
Evidence supporting:
Evidence contradicting:
Unobserved areas:
Quality and independence of evidence:
Conclusion (supported / partially supported / not supported / inconclusive):
Residual risk:
Next action / owner:
Decision authority:
~~~

## 18. Common Mistakes When Assessing Evidence

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Claim broader than tested scope | Overreaching conclusions | Split claims and state conditions |
| Relying solely on 200/201 responses | Misses persistence and side effects | Verify final state across needed layers |
| Counting correlated logs as independent evidence | Overstates confidence | Trace origin and dependency links |
| Omitting build/version | Evidence inapplicable to current release | Bind evidence to build and contract version |
| Omitting unobserved areas | Readers assume full coverage | Maintain unknowns register and limitations |
| Treating no bug seen as no bug exists | Misses untriggered conditions | State trial counts, conditions, and untested domains |
| Using metrics misaligned with claim | Measures wrong property | Define SLIs, measurement points, and windows |
| Inferring causation from correlation | Misdirects investigation | Separate symptoms, hypotheses, and root causes |
| Assigning arbitrary percentage confidence | Creates false precision | Define rubrics and assessment grounds |
| Retrying until Pass and dropping Fails | Masks flakiness/failures | Keep full run history and investigate |
| Reporting conclusions without oracles | Cannot explain Pass/Fail | Link test basis and expected outcomes |
| Collecting excessive sensitive data in evidence | Creates security/privacy risks | Sanitize, apply least privilege, enforce retention |

## 19. Summary: Conclusions Are Only as Strong as Their Evidence Scope

Evidence sufficiency is not determined by artifact count or pass rate alone. It depends on **the claim under evaluation, test basis and oracle, source quality, condition representativeness, observability, and remaining gaps**.

Keep six principles in mind:

1. **Write clear claims:** specify subject, behavior, build, conditions, and scope.
2. **Separate facts from inferences:** record observations first, hypotheses after.
3. **Evaluate evidence quality:** relevant, valid, reliable, complete, independent, fresh, and traceable.
4. **Look for the unobserved:** passing tests prove nothing about unexecuted paths.
5. **Cross-check when needed:** combine independent sources and verify final state.
6. **Bound conclusions:** clearly state what is supported, what remains unknown, and next steps.

A strong test report does not manufacture false certainty. It shows readers **what was proven under which conditions, what remains inference, and what still goes unobserved**. That enables transparent, accountable quality decisions.
