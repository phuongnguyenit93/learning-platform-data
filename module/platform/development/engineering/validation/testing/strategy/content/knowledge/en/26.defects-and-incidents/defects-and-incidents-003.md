# Defects and Incidents: Identifying Required Data for Reproduction and Impact Assessment

## 1. Why Collect Structured Data?

When a defect or incident is reported, descriptions such as "the app crashed," "orders aren't updating," or "some users can't log in" are insufficient for engineering teams to reproduce the issue and assess its scope. To understand what happened, the team needs data on initial conditions, actions, timestamps, versions, environments, involved identities, and observed results.

Structured data collection serves two related but distinct goals:

- **Reproduction:** identifying the conditions and action sequence sufficient to recreate the erroneous behavior, enabling hypothesis testing on the root cause.
- **Impact assessment:** determining who or which components are affected, over what time window, which data or transactions are impacted, and how severe the consequences are.

A dataset sufficient for reproduction may be insufficient to quantify impact. For example, a sample request can reproduce an authorization flaw, but assessing the incident requires knowing the endpoint, tenant, version, duration of exposure, and how many accounts or records were at risk of access.

In **VALIDATION_TESTING_STRATEGY**, defect and incident data must take the team from an initial report to a verifiable conclusion: which conditions produced the failure, what the expected behavior is, what the actual behavior was, what the impact scope is, and what evidence is still missing.

## 2. Distinguishing Reproduction Data from Impact Assessment Data

### 2.1. Data for Reproduction

Reproduction data focuses on a specific case or sequence of events:

- Application version and relevant configuration.
- Environment and dependencies.
- Safely substituted roles, permissions, and identities.
- Inputs, requests, events, or user actions.
- Initial state and data relationships.
- Timestamps, timezone, and event ordering.
- Expected result and actual result.
- Logs, traces, error codes, and correlation IDs.

The goal is to create a small, repeatable case for analysis.

### 2.2. Data for Impact Assessment

Impact assessment data focuses on scope and consequences:

- Affected versions, environments, and components.
- Start time, end time, or undetermined time window.
- Affected user groups, tenants, regions, or device types.
- Volume of involved requests, transactions, accounts, or records.
- Types of data corrupted, lost, duplicated, exposed, or inaccessible.
- Effects on revenue, operations, SLAs, security, or compliance.
- Mitigations already applied and remaining impact.
- Data confidence level and unknown gaps.

Impact assessment may require aggregate queries, filtered logs, metrics, or reports across multiple sources. Never extrapolate scope solely from a single reproduced instance.

### 2.3. Comparison Table

| Aspect | Reproduction | Impact Assessment |
| --- | --- | --- |
| Primary question | How do we recreate the defect? | Where does the defect reach and what are its consequences? |
| Data scope | A minimal case or sequence | Sets of users, requests, transactions, or resources |
| Core data | Inputs, state, order, version, and configuration | Time window, counts, reach, magnitude, and consequences |
| Methods | Controlled re-execution, test harness, safe replay | Querying, log/metric analysis, data reconciliation, owner verification |
| Outcome | Reproduction steps and defect evidence | Impact scope, severity, residual risk |

A solid process maintains links between both datasets. The reproduction case explains the mechanism; the impact data shows how extensively that mechanism affected the system or users.

## 3. Minimum Information Set for a Defect or Incident Report

### 3.1. Identifying the Event

Every report needs an identifier and concise description:

- Defect or incident ID.
- Symptom-stating title.
- Reporting person or system.
- Detection time and occurrence time if known.
- Environment where observed.
- Initial urgency level and handling status.
- Coordinating person or team.

Never use titles like "bug," "system error," or "broken." A good title states the component and behavior, e.g., "Booking API returns CONFIRMED status even though payment callback was rejected."

### 3.2. Version and Configuration

Record:

- Release, build number, commit SHA, or image tag.
- Client, browser, mobile app, or SDK version.
- Active database schema/migration version.
- Relevant feature flags and configuration.
- Dependency or provider versions if identifiable.
- Deployment time and most recent change history.

Do not assume all instances run the same version. In partial rollouts, you must know which instance or region handled the request if that affects the outcome.

### 3.3. Environment and Operating Conditions

Information may include:

- Local, CI, test, staging, or production.
- Region, zone, tenant, or namespace.
- Operating system, device, and browser.
- Network path, proxy, DNS, or VPN if relevant.
- Database, cache, queue, and dependent services.
- Background load, concurrency, and resources at failure time.
- Health/readiness status and active alerts.

Collect only details useful to the investigation scope. Never include secrets, credentials, or sensitive information in reports.

### 3.4. Identity, Roles, and Permissions

For access-related or user-specific defects, you need:

- Actor type: user, admin, service account, worker, or external system.
- Roles, scopes, permissions, and tenant.
- Account, session, or token state at occurrence time.
- Relevant authentication method and authorization mechanism.
- Resources the actor attempted to access or modify.

Use approved reference IDs in reports instead of passwords, tokens, or direct personal identifiers. Never ask reporters to share credentials to reproduce a bug.

### 3.5. Inputs, Actions, and Initial State

Record:

- Request method, endpoint, non-sensitive headers, and sanitized payload.
- Event/message, schema, and relevant metadata.
- Form data or input parameters.
- Initial state of the object and related records.
- Order of operations or events.
- Timing, timezone, locale, or concurrency conditions.
- Expected result and actual result.

If input data is large, save a minimal sample or reference an access-controlled artifact. Never paste raw production datasets into tickets or chat.

## 4. Building a Reliable Timeline

### 4.1. Why Timelines Matter

Many defects appear only when events occur in a specific sequence or time window. For example:

- A callback arrives before order creation finishes.
- Two requests update the same record nearly simultaneously.
- A token expires midway through a sequence of operations.
- A worker receives an event after the state has already changed.
- A deployment occurs mid-flight between requests.

Timelines distinguish cause, order, and effect. Each milestone should include timestamp, timezone, source, and reference ID.

### 4.2. Milestones to Record

| Milestone | Required Data |
| --- | --- |
| Last known healthy state | Timestamp and verification source |
| Most recent change | Deploy, config, migration, feature flag, or dependency |
| First observed failure | Timestamp, actor, request/event ID |
| Steps leading to failure | Action sequence and state after each step |
| Alert time | Alert, dashboard, or user report |
| Mitigation time | Rollback, feature disable, traffic block, or workaround |
| Recovery time | Health check and evidence of normal behavior |
| Remaining impact | Backlogged transactions, data needing repair, or users needing support |

If the start time is unclear, record an estimated range and its basis. Do not fabricate precise timestamps from logs with only minute-level resolution.

### 4.3. Time Synchronization and Timezones

When combining logs across services:

- Prefer timestamps with timezone offsets or UTC.
- Note known clock skew.
- Distinguish when the client sent, server received, event published, and consumer processed.
- Do not compare timestamps across unsynchronized systems without stating limitations.
- Clarify whether a timestamp reflects occurrence time, log write time, or ingestion time.

For defects tied to deadlines, expirations, or business dates, capture both the canonical instant and display timezone if needed. Local datetimes can be ambiguous across DST transitions or when regions share data.

## 5. Collecting Logs, Traces, Metrics, and Technical Evidence

### 5.1. Logs

Logs help determine:

- Which component received the request or event.
- Which execution branch ran.
- Exceptions, error codes, or validation failures.
- Dependency details and retries.
- Before/after state if safely logged.

Include timestamp, severity, service name, version, and correlation ID. Logs lacking context or stating only "operation failed" are hard to use in investigations.

### 5.2. Distributed Traces

Traces connect spans across multiple services. For each relevant trace, record:

- Trace ID and span IDs.
- Service/version handling each span.
- Span durations and ordering.
- Error statuses and dependency calls.
- Sanitized request context.

Traces may be sampled, so not every request has a trace. Absence of a trace does not prove a request never happened. Check sampling policies and retention limits.

### 5.3. Metrics

Metrics provide an aggregate view:

- Request rate, error rate, and latency percentiles.
- Queue depth, consumer lag, and retry count.
- CPU, memory, connection pool, and saturation.
- Successful vs. failed transaction counts.
- Login rates, timeouts, or missed jobs.

Metrics pinpoint when and how broadly anomalies occur, though they rarely identify individual records or requests. Combine metrics with logs, traces, and business data as needed.

### 5.4. Client-Side Evidence

For UI or device bugs, you may need:

- Screenshots or short videos.
- Browser console output and sanitized network requests.
- Browser/device/OS versions.
- Viewport, locale, timezone, and accessibility settings.
- Exact actions immediately preceding the failure.
- UI state and displayed messages.

Captures need timestamps or related session IDs. Before sharing, strip personal data, tokens, payment info, and private content.

### 5.5. Cross-Referencing Multiple Sources

Never conclude from a single log when independent sources can verify it. For example, when evaluating payments:

- API response shows the request was accepted.
- Payment provider sandbox or transaction report shows provider-side outcome.
- Ledger/database shows financial side effects were recorded.
- Event log shows the callback was emitted and processed.

Sources may have different latencies or semantics. Document which source is the authoritative system of record for each state.

## 6. Reproducing Defects in a Controlled Manner

### 6.1. From Initial Report to Reproduction Steps

Turn the description into a structured scenario:

1. **Preconditions:** version, environment, actor, permissions, and data state.
2. **Actions:** ordered steps or requests.
3. **Concurrency/timing conditions:** if the bug depends on concurrency, delays, or deadlines.
4. **Expected result:** contract or invariant that must hold.
5. **Actual result:** what happened differently from expectations.
6. **Evidence:** logs, traces, IDs, and output data.

Example:

~~~text
Preconditions:
- Booking service build R42
- Two independent test customers
- One slot currently AVAILABLE
- Database and broker ready

Actions:
1. Send two booking requests nearly simultaneously for the same slot.
2. Wait for both requests to complete.
3. Read final state of the slot and bookings.

Expected:
- Only one booking is CONFIRMED.
- Slot is not allocated to two customers.

Observed:
- Both responses report success.
- Two bookings are CONFIRMED for the same slot.
- Both requests have distinct correlation IDs.
~~~

This scenario demonstrates the need for concurrency data and final state checks. Saving only one successful response would not prove the contention defect.

### 6.2. Minimizing the Reproduction Case

Once reproduced, trim unnecessary data and steps:

- Drop irrelevant fields.
- Use one actor or the minimum required records.
- Retain the exact version/config causing the failure.
- Preserve critical ordering and timing.
- Replace sensitive data with synthetic data carrying the same test characteristics.

The goal is the smallest case that still reproduces the bug. Minimal cases yield fast, clear, low-dependency regression tests.

### 6.3. When Defects Are Intermittent

For intermittent or race-condition defects:

- Record attempt counts and failure counts.
- Record concurrency, background load, and intervals between operations.
- Save seeds or event schedules if randomization is involved.
- Capture traces of both successful and failing runs for comparison.
- Check interference from other tests or shared data.
- Avoid raising timeouts or retries so high that they mask failure conditions.

Even if not yet reproduced, impact can still be assessed from telemetry and operational data. Track "not yet reproduced" and "impact undetermined" separately; they are not synonymous.

## 7. Assessing Scope and Impact Magnitude

### 7.1. Identifying Affected Entities

Assess across multiple dimensions:

- Users, accounts, tenants, or permission groups.
- Geographic regions, availability zones, or clusters.
- Application, API, SDK, or device versions.
- Features, endpoints, workflows, or transaction types.
- Data, records, or resources.
- Time window and occurrence frequency.
- Related dependencies or providers.

A bug occurring in one tenant can have a very different impact from one affecting all tenants. Rely on queries or evidence to scope impact rather than extrapolating from a single isolated report.

### 7.2. Quantifying Scale

Metrics to collect may include:

| Category | Example Metrics |
| --- | --- |
| Users | Number of affected accounts/tenants, users unable to complete tasks |
| Requests | Total requests, failed requests, error rate by endpoint |
| Transactions | Number of affected orders, payments, refunds, or bookings |
| Data | Number of lost, duplicated, mis-stated, or exposed records |
| Time | Outage duration, recovery time, backlog clearing latency |
| Operations | Failed jobs, queue backlog, retry counts |
| Financial | Value of held, failed, or reconciliation-needed transactions |

Include both absolute counts and denominators whenever possible. "500 errors" is hard to interpret without knowing whether total traffic was 600 or 5 million requests.

### 7.3. Assessing Functional and Non-Functional Impact

Do not merely count affected users. Examine:

- **Functional:** can users finish the task, or are states wrong?
- **Data:** is there loss, corruption, duplication, or inconsistency?
- **Security/privacy:** was data accessed or disclosed without authorization?
- **Performance/availability:** how did latency, error rates, downtime, and queue lag change?
- **Financial:** were there erroneous transactions, mischarges, or financial losses?
- **Compliance:** are notification, retention, or reporting duties triggered?
- **Reputation and operations:** were processes or customer support disrupted?

For security and privacy, evaluate both exposure risk and whether data was actually accessed. Lack of access evidence does not prove zero risk; clearly state what was observable.

### 7.4. Distinguishing Severity and Priority

- **Severity:** degree of consequence or harm caused by the defect.
- **Priority:** handling order based on urgency, risk, deadlines, and resources.

A high-severity defect may need immediate priority. A less severe defect blocking an upcoming release may receive elevated priority. Never use these values interchangeably.

### 7.5. Severity Assessment Framework

Example classification framework adaptable to organizational policy:

| Level | Reference Indicators | Response Direction |
| --- | --- | --- |
| Critical | Safety threat, broad sensitive data exposure, severe data loss, or core system outage | Trigger emergency incident workflow, containment, and cross-team coordination |
| High | Critical function disrupted or many users/transactions affected without viable workaround | Prioritize prompt resolution, scope impact, and mitigate |
| Medium | Function degraded within limited scope or feasible workaround exists | Schedule fix according to risk and release milestones |
| Low | Minor, rare impact; no data corruption or blocking of primary flows | Handle per backlog and policy |

Severity must rely on known impact and reasonable risk. If data is insufficient, record a provisional rating with assumptions and a re-review timestamp.

## 8. Assessing Confidence and Unknowns

### 8.1. Tying Conclusions to Evidence Quality

Every conclusion should state:

- Data source.
- Time window and query scope.
- Sample size and denominator.
- Filtering/calculation method.
- Telemetry or sampling limitations.
- Confidence level and assumptions.

Example: "At least 120 requests across 40 accounts were affected per gateway logs during 14:00–14:30 UTC; actual count may be higher because some requests lacked correlation IDs."

### 8.2. Distinguishing "Not Observed" from "Did Not Happen"

Missing logs, traces, or alerts can result from:

- Stopped collectors.
- Sampling dropping events.
- Expired retention.
- Log levels omitting the execution branch.
- Requests taking an uninstrumented path.
- Wrong query filters.

Therefore, "no error logs found" only describes the queried log source—it does not prove the event never occurred.

### 8.3. Using Estimated Ranges When Exact Counts Are Unavailable

If exact counts cannot be determined, report:

- Verified minimum count.
- Estimated range based on available sources.
- Technical maximum potentially affected within scope.
- Assumptions and reasons the range cannot yet be narrowed.

Never present estimates as exact figures. Update as new data emerges and preserve evaluation history.

## 9. Preserving Evidence and Protecting Sensitive Data

### 9.1. Preserving Evidence

During incident investigations, data can be overwritten, cleaned up, or expire. You must:

- Retain relevant artifacts per retention policy.
- Record hashes or checksums when integrity verification is needed.
- Preserve timestamps, sources, and collector identity.
- Document queries or report generation steps for repeatability.
- Restrict edit/delete permissions on evidence.
- Record all transformations performed on data copies.

If snapshots or exports from production are required, follow authorized procedures and extract only the minimum necessary scope.

### 9.2. Minimizing Sensitive Data

Never put into tickets, chat, or test files:

- Passwords, access tokens, private keys, or session cookies.
- Full payment card numbers or financial credentials.
- Unnecessary personal data.
- Private user content.
- Secrets inside headers or URLs.

Substitute dummy IDs, synthetic data, or sanitized values. If referencing real records is necessary, use internal identifiers with controlled access stored in approved systems.

### 9.3. Preserving Utility When Sanitizing Data

When replacing sensitive data, preserve defect-relevant characteristics:

- Data types and lengths.
- Foreign key relationships.
- Chronological ordering.
- Special characters or encodings triggering the bug.
- Distributions and boundary values.
- Corresponding roles and permissions.

Do not sanitize in ways that strip the failure condition. For instance, if a bug triggers only on names with combining Unicode characters, replacement data must preserve that Unicode property without using real names.

### 9.4. Access Control and Storage

- Grant access only to personnel needing it for investigation.
- Use approved storage channels.
- Encrypt in transit and at rest per environment requirements.
- Set retention limits and deletion procedures.
- Never copy sensitive data to personal machines or unauthorized test environments.
- Log access/exports if required by policy.

## 10. From Incident Data to Regression Tests and Re-evaluation

### 10.1. Turning Data into Test Cases

Once the cause is understood:

1. Select the minimal data fields required for the defect.
2. Create synthetic or sanitized data per approved rules.
3. Define initial state and action sequence.
4. Choose an oracle reflecting the violated contract or invariant.
5. Run the test on the defective version if feasible.
6. Confirm the test passes after the fix.
7. Link the defect, test, version, and evidence.

Do not convert entire production logs into fixtures. Include only necessary, safe, maintainable data in tests.

### 10.2. Checking Scope After the Fix

After fixing, do not run only the reproduction test:

- Run tests at the layer containing the root cause.
- Check neighboring branches and cases.
- Confirm affected data was repaired or reconciled if needed.
- Check that no backlogged transactions/jobs remain.
- Monitor post-deployment metrics and logs.
- Confirm workarounds or containment measures can be safely removed.

A passing regression test proves one scenario is handled; it does not automatically prove all data impacted during the incident has been restored.

## 11. End-to-End Example: Duplicate Payment Processing Incident

### 11.1. Symptom

Several orders recorded double payments after the provider sent duplicate callbacks. Customers reported two ledger entries for the same payment reference.

### 11.2. Data Needed for Reproduction

- Build IDs of the payment adapter and order service.
- Event type, sanitized payload, and dummy provider reference.
- Idempotency key and initial processing state.
- Timestamps of each callback receipt and processing order.
- Request correlation ID, event ID, and transaction ID.
- Consumer logs and before/after database state.
- Retry, timeout, and concurrency configuration.

The reproduction case can send the same callback twice—including once nearly concurrently—and inspect the ledger and order status.

### 11.3. Data Needed for Impact Assessment

- Start and end timestamps of duplicate callbacks.
- Number of payment references with more than one ledger entry.
- Number of involved orders and accounts.
- Total value recorded in duplicate.
- Deployed versions of adapter/consumer.
- Affected regions or queue partitions.
- Transactions already refunded/reconciled vs. still pending.
- Data sources used for counting and their limitations.

Affected transaction volume cannot be inferred from a single sample callback. Query the transaction range by provider reference, idempotency key, and time window.

### 11.4. Assessment and Actions

1. Identify cause: consumer failed to check idempotency before writing to ledger.
2. Assess severity by transaction value, account scope, and financial obligations.
3. Mitigate: block duplicate processing or safely pause the consumer per procedure.
4. Reconcile duplicate ledger entries and process per financial procedures.
5. Add regression tests for duplicate and concurrent callbacks.
6. Verify counts post-fix and monitor duplicate-callback metrics.

## 12. Defect/Incident Data Collection Template

~~~text
ID / Title:
Type: defect / incident / suspect
Reporter / Owner:
Detection time:
Occurrence time or estimated range:
Current status:

Symptom:
Expected result:
Actual result:
Steps or events leading to failure:

Version / Build / Commit:
Environment / Region / Tenant:
Feature flags / Configuration:
Dependencies and status:

Actor / Role / Scope:
Involved resources or objects:
Sanitized input / request / event:
Initial data state:
Timezone / Concurrency / Ordering:

Logs / Traces / Metrics:
Correlation ID / Request ID / Event ID:
Artifacts and storage location:

Impact scope:
- User groups / tenants:
- Versions / components:
- Time window:
- Request / transaction / record counts:
- Functional / data / financial / security consequences:

Severity:
Priority:
Confidence level and data limitations:
Mitigation measures:
Next investigation actions:
Related regression tests:
~~~

## 13. Checklist for Data Required to Reproduce and Assess Impact

- [ ] Report has ID, symptom-describing title, timestamp, and owner.
- [ ] Relevant version, build, commit, and configuration are recorded.
- [ ] Environment, region, tenant, and dependencies are identified.
- [ ] Actor, role, scope, and auth state are safely described.
- [ ] Inputs, requests, events, initial state, and operation order are saved.
- [ ] Timestamps include timezone and source; clock skew noted if relevant.
- [ ] Logs, traces, metrics, and client evidence carry matching correlation IDs.
- [ ] Expected results are separated from actual results.
- [ ] Minimal reproduction case retains failure-inducing conditions.
- [ ] Impact scope is assessed by users, tenants, components, versions, and time.
- [ ] Counts include denominators, sources, and clear limitations.
- [ ] Severity is distinguished from priority.
- [ ] Conclusions state confidence levels and unknowns.
- [ ] Evidence is preserved per policy with access controls.
- [ ] Sensitive data is stripped or substituted without losing failure properties.
- [ ] Regression tests and recovery/reconciliation actions are linked to the defect or incident.

Collecting the right data enables teams to reproduce defects without relying on memory or vague descriptions, while assessing impact with evidence instead of guesswork. When the reproduction case, impact scope, timeline, and data limits are documented distinctly, teams investigate faster, prioritize accurately, and build regression tests that guard the identified cause.
