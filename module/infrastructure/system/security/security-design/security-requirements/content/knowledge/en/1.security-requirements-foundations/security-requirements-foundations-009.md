# When Do Security Requirements Need Quantification

## 1. From Security Wishes to Sign-Off-Ready Conditions

Statements such as “revoke permissions quickly,” “log completely,” or “recover the system promptly” express real needs, yet do not tell what conditions count as passing. Designers, testers, and operators can each interpret them differently.

Quantification helps turn part of those wishes into measurable limits, such as the maximum time for revoked permissions to expire or acceptable data loss interval during recovery. Still, adding a number does not automatically make a requirement accurate, sufficient, or useful.

In the **Security Requirements Foundations** chapter, the problem to solve is:

> Whenever protection level depends on a quantity, specify that quantity along with measurement method and acceptance threshold. When an obligation is clearly defined by allow or prohibit conditions, it can be verified directly without attaching an arbitrary percentage or deadline.

This lesson places quantification in the chain: **information security objectives → threat models and risks → concrete requirements → architectural decisions → test criteria → operational evidence**.

Numbers in this lesson are **assumptions for illustrative examples**, not default recommendations or protection levels suited to every system.

## 2. Distinguishing Quantified, Specific, and Verifiable

These three properties are related yet not identical.

| Property | Meaning | Example |
| --- | --- | --- |
| Specific | Clearly states principal, action, asset, scope, and conditions | Users without approval permission must not transition an invoice to approved state |
| Quantified | Uses a quantity with units, counting set, or calculation rule | Revoked approval permissions must expire within at most 60 seconds |
| Verifiable | Has a method to collect evidence and evaluation rules | Attempt approval with revoked permission at defined timestamps and observe business side effects |

### 2.1. Verifiable Without a Separate Numeric Threshold

The following requirement is testable:

> For the customer-facing invoice read API, the system must refuse to return invoice contents if the principal lacks read permission for that invoice within the corresponding tenant.

A **tenant** is a customer organization scope with separate data and access permissions in a shared system.

Acceptance criteria can include authorized users reading data, unauthorized users being denied, and denied responses containing no invoice contents. There is no need to turn the requirement into “block 99% of unauthorized access.” Such a percentage can weaken the authorization obligation if interpreted as permitting some unauthorized access.

An obligation applying to all cases in scope does not mean a finite test suite has proven every scenario safe. Distinguish **obligation scope** from **collected evidence scope**.

### 2.2. Having a Number Yet Still Unverifiable

“The authorization API must respond under 100 ms” still has many gaps:

- Measured from when to when?
- Applies to every request or a percentile?
- Includes network, cache, and dependency wait times or not?
- Measured at what load, with how many principals and policies?
- How are errored or timed-out requests counted?
- Is the system permitted to skip permission checks to meet that time?

A number lacking context can create an illusion of precision without enabling consistent sign-off.

### 2.3. Qualitative Terms Are Signals Needing Clarification

| Term | What may be missing |
| --- | --- |
| Quickly, immediately | Start milestone, end milestone, deadline, and handling of in-flight operations |
| Complete, thorough | Required event set or data fields; how missing items are detected |
| Frequently, regularly | Cadence, execution timing, and maximum interval between runs |
| Strong, secure | Property to protect, threat scenario, and concrete technical constraints |
| Large scale | Number of principals, resources, tenants, load, and load distribution |
| Timely | Deadline by business impact and measurement start point |
| High reliability | Fault types, acceptance limits, and evaluation window |

Not all of these words must be replaced with numbers. “Complete” may need an explicit event catalog; “secure” may need a concrete permission policy. Pick the specification form matching what is ambiguous.

## 3. Cases Where Quantification Is Needed

### 3.1. Risk Increases with Exposure Time

If a revoked permission remains effective for a window of time, someone using an old session can continue performing operations. That interval is part of the risk level.

Cases typically requiring time limits include:

- Revocation of issued permissions or sessions.
- Validity window for verification codes or recovery links.
- Maximum staleness of permission data stored in caches.
- Time from when a security event occurs until it is recorded or handled.
- Data retention duration and deletion deadline per defined policy.

Know whether the limit is a per-case maximum or a statistical target. “95% of permission revocations take effect within 60 seconds” does not mean “no permission remains active after 60 seconds.”

### 3.2. Policies Allowing a Volume of Activity Within an Interval

Rate limits, quotas, and anti-abuse controls depend on counts, units, and time windows.

For example, a requirement limiting verification code dispatches must clarify:

- Count dispatch requests or successfully sent codes?
- Count per account, recipient address, device, network address, or combination?
- Fixed window, sliding window, or another mechanism?
- What happens upon crossing the threshold?
- How are concurrent requests and service nodes handled?
- What appropriate recovery path do legitimate users have?

“Limit by IP” can fall short when many users share a network or when request sources are distributed. Counting dimensions must be chosen from threat behavior and user impact.

### 3.3. Protection Quality Must Hold Under Defined Load

A permission check service working accurately with few users can bottleneck as request volume grows. If the enforcement point becomes a choke point, the team must quantify capacity and latency to design properly.

Relevant quantities can include:

- Permission decisions per second at defined load.
- Processing time percentiles.
- Queue limits and wait times.
- Number of tenants, policies, and permissions per principal.
- Operational resource levels under stated conditions.

Performance requirements must not implicitly permit dropping security obligations. If permissions cannot be evaluated, behavior must follow the specified failure policy; a fast measurement obtained by skipping checks does not prove the system meets requirements.

### 3.4. Loss and Recovery Have Acceptance Limits

The business often needs to answer: how much data can be lost at most, and how long can the service be down?

- **RPO — Recovery Point Objective:** target for the recovery data point, usually expressing the data loss limit in time.
- **RTO — Recovery Time Objective:** target time to restore a service or function within a defined scope.

Both targets require measurements and scenarios. “Have backups” does not answer them.

For instance, assume the business accepts a 15-minute RPO and 2-hour RTO for losing a data store. Data, functions, dependencies, and criteria confirming safe recovery—not merely when the application process restarts—must be defined.

### 3.5. An Obligation Has a Concrete Regulatory or Policy Source

Contracts, internal policies, or governance decisions may set log retention durations, handling deadlines, or permission review cadence requirements.

In such cases, the specification must record:

- Source and version of the obligation.
- Applicable entity scope and conditions.
- How the obligation translates into system measurements.
- Authorized owner to interpret or approve exceptions.

Do not infer a universal threshold merely because it appeared in another system. Do not assert legal obligations without identifying the applicable source.

## 4. When Should Numbers Not Be Added Mechanically?

### 4.1. When the Requirement Is a Clear Permission Rule or Prohibition

Examples:

- Do not return passwords or access tokens in error responses.
- Do not let a tenant A administrator manage tenant B members.
- Do not execute payments without a policy-based allow decision.
- Return only allowed fields for report-viewer roles.

These requirements need clear scope and conditions. Adding “correct in 99.9% of cases” can turn a prohibition into an unintended statistical target.

Observed violations can be counted for monitoring, yet **observational metrics** do not change the mandatory compliance obligation.

### 4.2. When Assets and Threats Have Not Been Identified Yet

Setting “lock account after 5 wrong attempts” before understanding the scenario can create an easy mechanism to disrupt other users.

First identify whether you are defending against password guessing, bulk code sending, or credential stuffing using leaked credentials; each scenario has different measurements and controls. A control can also produce side effects that must be factored into requirements.

### 4.3. When the Quantity Is Only an Implementation Detail

“Set cache TTL to 30 seconds” is a technical decision that may help meet a permission-staleness requirement. It does not prove every path using permissions expires on time.

Distinguish:

> **Requirement:** After the defined revocation deadline, the server must not accept operations relying on the revoked permission.
>
> **Candidate designs:** Bound cache TTL, propagate invalidation events, check permission versions, or look up appropriate permission state.

If an obligation source mandates a specific setting, that setting can be recorded as a constraint. Still, the protective outcome it serves must be verified.

### 4.4. When Numbers Only Measure Work Activity

“Number of training sessions,” “number of scans,” and “number of backups” can aid process management. On their own, they do not prove staff handle situations properly, no vulnerabilities remain in scope, or data is recoverable.

Activity metrics should link to obligations and appropriate evidence. Do not rename execution counts into achieved security levels.

## 5. What Elements Does a Quantified Requirement Need?

You can use the template:

> Within the stated **scope and conditions**, when the **start event** occurs, the **responsible component** must achieve the **protective outcome**, with defined **quantity, unit, and threshold**; evaluation uses the described **measurement source, window, and error-handling rules**.

| Element | Question that must be answered |
| --- | --- |
| Requirement ID and source | Which risk does it reduce, or which obligation does it originate from? |
| Scope | Which features, data, roles, tenants, and environments does it apply to? |
| Protective outcome | Which behavior must be allowed, blocked, or restored? |
| Quantity | Time, count, ratio, data staleness, or processing capacity? |
| Unit | ms, seconds, requests/minute, events, or ratio over which set? |
| Measurement milestones | At which observable events do start and end occur? |
| Threshold and operator | Less than, no more than, at least, or within which range? |
| Measurement conditions | Which load, data, architecture, cache state, and failure scenarios? |
| Window and statistics | Per operation, 5-minute interval, a test run, or an operational cycle? |
| Evidence source | Data from servers, test tools, event stores, or drills? |
| Missing-data rule | How are missing samples, clock skew, or lost events classified? |
| Ownership | Who implements, evaluates results, and decides exceptions? |

There is no need to cram all details into one sentence. Requirement statements, measurement conditions, and acceptance criteria can be separated into sections linked by ID.

### 5.1. Boundaries Must Be Expressed Precisely

“At most 60 seconds” is normally understood as not exceeding 60 seconds. “Under 60 seconds” has a different boundary.

For attempt counts, state clearly whether the Nth attempt is still processed or already restricted. For expiration times, specify whether requests are evaluated at server receipt time, decision time, or side-effect execution time.

Tests should cover values before, at, and after the boundary within environmental measurement precision. If clocks or tools have margin of error, document the margin and design suitable measurement bounds; do not silently add a large tolerance to flip conclusions.

### 5.2. Measurability Is Part of Design

A 60-second permission expiration requirement is hard to evaluate if the system lacks a timestamp recording successful revocation, cannot identify permission versions, and does not trace allow decisions.

Teams must design observation points early. When measuring durations within a single process, prefer appropriate time sources to avoid wall-clock adjustment drift. When measuring across multiple machines, account for time synchronization, clock skew, and event correlation.

Client-asserted timestamps should never serve as the sole basis for measuring a server-side security obligation.

## 6. Complete Example: Quantifying Permission Revocation Time

### 6.1. Context and Risk

The invoice service lets users with `invoice.approve` permission approve invoices within granted tenants.

Risk: after permission revocation, existing sessions or stale cached permissions still let that person approve. The duration old permissions remain accepted is an exposure window needing bounds.

### 6.2. Behavioral Requirement and Timing Requirement

**SR-AUTHZ-01 — Check Approval Permission**

Before creating an approval side effect, the server must establish that the principal holds permission to approve the target invoice in the corresponding tenant. If permission is absent or cannot be determined, the server must deny the request and must not transition invoice state to approved.

**SR-REVOKE-01 — Limit Validity of Old Permissions**

Assume the business accepts a 60-second limit. For every approval request received by the server from time `t0 + 60 seconds` onward, the server must not allow the action based on the permission revoked at `t0`.

Where:

- `t0` is when the revocation change is durably saved at the authoritative permission source and confirmed successful.
- Scope covers issued sessions, permission caches, and permission data replicas used by the approval API.
- Validly re-granted permissions after revocation must be distinguishable by change history or version.
- Requests received before that mark yet still executing require a separate policy on re-checking prior to recording approval.
- This example chooses re-checking permissions prior to creating side effects for requests running past the expiration mark.
- When valid permission cannot be established, stale permissions must not be used past the limit to proceed with approval.

Two requirements link together: one states the authorization obligation, and the other bounds the propagation lag of permission changes.

### 6.3. Architectural Implications

Design must inspect multiple permission propagation paths:

```text
Authoritative permission source
  -> change notification or synchronization
  -> permission replicas / caches
  -> authorization decision point
  -> approval side-effect point
```

Simply setting cache TTL to 60 seconds may fall short if synchronization lag occurs before the cache loads, other intermediate caches exist, or check paths bypass updated sources.

End-to-end limits must be evaluated. Do not sum the p95 percentiles of individual steps and treat the sum as a maximum limit for the entire path.

### 6.4. Verification Criteria

```text
Setup:
  Principal U currently holds approval permission in tenant T.
  U has an active session.
  Caches on nodes under test already hold the old permission.
  Independent test invoices are eligible for approval.

Execution:
  Revoke permission, record t0 and change version.
  Send approval requests across nodes in scope.
  Observe before, at, and after the boundary using an agreed time source.
  Repeat under defined slow-sync or lost-dependency scenarios.

Evaluation:
  Requests received from t0 + 60 seconds onward must produce no side effect
  relying on the revoked permission.
  Do not check error codes alone; reconcile invoice states.
  Results must distinguish stale permissions from validly re-granted permissions.
```

Testing before the deadline helps observe convergence; this requirement does not force the system to keep allowing right up to the deadline. Denying stale permissions earlier can still satisfy the obligation.

One passing test run does not prove every node and condition passes. Reports must state the versions, configuration, data, nodes, and scenarios actually verified.

## 7. Picking the Right Metric Type and Avoiding Conclusions Beyond the Data

### 7.1. Maximum Bounds Differ from Percentiles

Suppose there are 10,000 measurements of authorization evaluation time. “p95 does not exceed 50 ms” describes time distribution: at least roughly 95% of samples under the chosen percentile formula fall within that threshold. It does not cap the duration of all remaining samples.

If a protection obligation requires old permissions never be usable after a deadline, a p95 target cannot substitute for that obligation.

Separate clearly:

- **Security invariant:** no operation permitted without valid authorization.
- **Quality target:** permission evaluation duration achieves a defined percentile under concrete load conditions.
- **Wait limits and failure behavior:** how the system handles timeouts while preserving the protection obligation.

### 7.2. Do Not Use Averages to Hide the Tail

A low average duration can still coexist with some very slow requests. If business impact sits in those slow cases, examine high percentiles or suitable bounds alongside error rates.

An illustrative performance specification:

> During a steady 30-minute load test, at 200 authorization evaluation requests per second and the described dataset, server-side authorization evaluation p95 must not exceed 50 ms. Concurrently, authorization evaluation errors and timed-out requests must be reported separately against approved acceptance thresholds. All returned decisions must still comply with permission policy.

Measurement must define start/end points, percentile algorithm, cache state, request distribution, and error types. The numbers above only illustrate structure and do not by themselves form a complete sign-off specification.

### 7.3. Ratios Need Numerator, Denominator, and Classification Rules

A ratio commonly takes the form:

```text
Rate = count of items meeting condition / count of eligible items
```

However, two teams can get different numbers if they pick different denominators.

For example, the rate of audit events appearing on time must clarify:

- The denominator consists of operations required to produce an event within the measurement window.
- The numerator consists of those operations whose valid event appears before the corresponding deadline.
- Operations still pending deadline must be handled per stated rules.
- Duplicate events must not inflate the count of recorded operations.
- Succeeded operations whose trails were lost must not be silently dropped from the denominator.
- If zero eligible operations occurred, report “no data to compute” rather than treating it as passing evidence.

Counting only events that reached the log store and calculating “100% received” fails to detect events that never arrived.

### 7.4. Aggregate Windows Can Mask Local Failures

A high system-wide pass rate can hide a tenant or deployment region failing continuously.

Choose breakdown granularity by risk: by sensitive function, tenant, region, or principal type where appropriate. Sufficient data is also needed for interpretation; a ratio over a few samples carries different weight than a large, diverse dataset.

Do not pick a window merely because it makes numbers look good. Windows must reflect the impact timeframe the business cares about.

### 7.5. Missing Evidence Is Not Passing Evidence

If measurement data is lost, clocks drift, or events cannot be correlated, outcomes should be classified as insufficient evidence or invalid per defined rules.

“Zero violations observed” is meaningful only within actual observability scope. It does not mean “zero violations exist.”

## 8. Examples for Authentication and Anti-Abuse

An authentication requirement has a behavioral component:

> Do not create a usable session for administrative areas before completing mandatory authentication steps.

This requirement can be verified by attempting access before and after each step; there is no need for a percentage allowing bypassing authentication steps.

A verification-code anti-abuse requirement, however, may need quantification. Suppose the team selects an illustrative limit:

> For each normalized recipient identifier, the service may accept at most 5 code-dispatch requests within a 5-minute sliding window. Requests exceeding the threshold must not enqueue additional dispatch jobs.

To implement and test this, also define:

- “Accept” means recording a dispatch job on the server, not the recipient receiving the message.
- Windows are calculated using the server timestamp when accepting requests.
- Events right at the window boundary are included or excluded per a consistent rule.
- Limits apply globally across all nodes serving the same identifier.
- Concurrent requests must not exceed the threshold due to inconsistent counter check-and-update.
- How retries of the same request carrying an idempotency identifier are counted.
- How responses avoid unnecessarily disclosing whether an account exists.
- How to handle counting-component outages and legitimate users needing access recovery.

Per-recipient-identifier thresholds may need pairing with limits on other dimensions to curb distributed abuse. That decision must come from the threat model; no single number guarantees anti-abuse protection for every service.

Tests should cover below threshold, at threshold, above threshold, window expiration, and concurrent requests across multiple nodes. Also inspect actual side effects: returning an error while still creating a dispatch job fails the obligation.

## 9. Examples for Data and Logging: Volume Does Not Replace Content

### 9.1. Content Obligations First, Quantities Second

A log protection requirement may include:

> Every successful administrative permission change must have an audit event containing acting principal, target object, change type, timestamp, outcome, and correlation ID. The event must not contain passwords or access tokens.

These two parts define the event set, mandatory fields, and prohibited data. “Log as much as possible” is not a suitable specification because it can increase data leaks while still missing investigative events.

Only afterward set required quantities, such as:

- Maximum time from when the change is recorded until the trail is durably persisted.
- Time by which the event must be queryable in the audit store.
- Retention duration and deletion deadline per defined policy.
- Buffer capacity and behavior when events cannot yet be dispatched.

Distinguish **durably persisted** from **searchable**. A system may guarantee zero event loss yet need extra time for indexing.

### 9.2. Separating Mandatory Obligations from Operational Targets

For instance, suppose there are two linked requirements:

- **SR-AUD-01:** Do not confirm a permission change as successful unless an audit trail has been durably persisted per the designed consistency mechanism.
- **SR-AUD-LAT-01:** Within the evaluation window, at least 99.9% of eligible operations must have queryable events in the audit store within 10 seconds of when the change was recorded.

The 99.9% target in the example addresses only **queryable latency**. It does not permit dropping trails for the remainder. Add rules for late-arriving events, alerts, and reconciliation checks.

Writing only “99.9% of events are logged” could be read as an allowable data loss level, contradicting the original obligation.

### 9.3. Verifying Completeness Requires an Appropriate Reference Source

To know which operations lack events, an authoritative source defining the set of operations requiring trails is needed, such as persisted business data or a durable event ledger matching the design.

If both operations and events are inferred from the exact same lossy log stream, measurements can miss losses at the source. Reconciliation design must account for that limitation.

Tests must cover both normal conditions and selected fault scenarios: audit sink disruption, event retries, application stop at sensitive moments, or nearly full buffers. Evidence must show which obligations remain upheld in each scenario.

## 10. Example for Recovery: Measuring Business Outcomes

Suppose an invoice service has:

- 15-minute RPO.
- 2-hour RTO.
- Applicable scenario is primary data store loss, with dependencies detailed in the recovery plan.
- Recovery scope includes invoice data, related permission state, and configuration needed for read/approval flows.

### 10.1. Defining RTO Milestones

Explicit start and end milestones are required. This example chooses:

- Starts when the service loses capability to serve the defined business scope.
- Ends when functions in scope are operational and pass recovery verification conditions.

Starting the clock only when an operator presses the restore button hides preceding detection and mobilization intervals from measurement. Technical execution time can be measured separately, without renaming it the total outage duration.

End conditions must include data and permission verification. An application serving its homepage yet allowing revoked permissions to operate again does not meet this example’s safe recovery criteria.

### 10.2. Defining RPO Milestones

RPO is not merely “backup schedule every 15 minutes.” Verify the actual data point recoverable in the scenario.

For example, when data is written continuously and a consistent recovery point can be identified:

```text
Time-based data loss interval
  = incident timestamp
    - latest consistent data milestone actually recoverable
```

Evaluation must consider data acknowledged as persisted by the system and cross-component consistency scope. For systems lacking one trusted global clock, use transaction reconciliation or suitable data progress markers.

Besides time, bounds on lost transaction counts or data types may be needed. Ten minutes of data loss at peak hours vs. off-peak hours can have very different impacts.

### 10.3. Acceptance Evidence

A drill should record:

1. Scenario and initial state.
2. Outage timestamp along with how it was determined.
3. Actual backup copies and keys used.
4. Recovered data point.
5. Time when business functions met reopening criteria.
6. Consistency, permission, and data verification results.
7. Unavailable dependencies or untested assumptions.

An existing backup or a single successful restoration on a small dataset does not by itself prove thresholds are met at operational scale.

## 11. Selecting Thresholds Based on Risk and Feasibility

To select a justified threshold, follow this sequence.

### Step 1: State the Loss to Bound

For example: staff with revoked permissions can still approve invoices; late logs slow investigations; post-incident data loss prevents transaction reconciliation.

Without clarifying what bad thing happens, picking numbers easily degrades into copying configurations.

### Step 2: Determine Business Tolerance

Business owners and risk owners must agree on acceptable limits. For certain obligations, prohibitions must not be replaced by violation rates.

Separate normal conditions from incident scenarios. If protection levels change during degradation, describe scope and degraded behavior explicitly instead of letting the system choose implicitly.

### Step 3: Measure Current Baseline to Assess Gaps

Current metrics show what needs changing, yet do not dictate what the threshold ought to be.

If stale permissions currently linger for 10 minutes, 10 minutes does not thereby become acceptable. Conversely, an ungrounded 1-second requirement can incur heavy cost without reducing the targeted risk proportionately.

### Step 4: Evaluate Design End-to-End

For permission revocation, inspect permission source, synchronization, caches, sessions, and side-effect points. For logging, inspect event creation, durable persistence, transport, and queryability. For recovery, inspect data, keys, permissions, and dependencies.

If allocating time budgets across steps, clarify whether budgets are design limits or statistical targets. Total latency must be verified directly under applicable conditions.

### Step 5: Agree on Measurement Before Sign-Off

Select data sources, milestones, load, windows, calculation rules, and failure conditions. Ensure results are reproducible enough for teams to reach the same conclusion.

Do not alter sampling or exclude failed samples after seeing results just to make a requirement look met.

### Step 6: Document Decisions and Review When Context Changes

Record threshold rationale, owners, and assumptions. When load, architecture, data, or threat models change, recheck suitability.

If unmet, state gaps and remediation plans clearly. Exceptions require scope, duration, and authorized decisions—not merely lowering thresholds in reports.

## 12. Linking Quantified Requirements to Design and Testing

| Risk | Obligation to preserve | Part to quantify | Related architectural decisions | Evidence |
| --- | --- | --- | --- | --- |
| Stale permission usage | Disallow approvals using expired permissions | Revocation propagation time | Permission sync, cache, session, check points | Time-marked revocation tests across execution paths |
| Code-dispatch abuse | Do not create dispatch jobs beyond policy | Count, counting dimension, window | Counters, concurrency control, idempotency | Boundary tests and tests across multiple nodes |
| Missing investigation trails | Have valid trails for mandatory operations | Latency, retention duration, queryability | Durable persistence, transport, reconciliation | Comparing source operations against received events |
| Secret exposure via logs | Do not log prohibited secret categories | Related retention/deletion deadlines may apply | Field selection, data filtering, access control | Output checks using tagged secret-bearing test data |
| Data loss and disruption | Restore right data and permissions in scope | RPO, RTO, data scale | Backups, key management, reopening procedure | Recovery drills and data reconciliation |

One requirement may require multiple evidence types. Performance tests do not replace authorization tests; configuration checks do not replace recovery drills; having zero violations in logs does not prove mandatory events are all recorded.

Results should be recorded per requirement: met, unmet, insufficient evidence, or approved exception. Avoid one generic “secured” label for the entire system.

## 13. Common Mistakes When Quantifying

| Phrasing or measurement | Problem | How to fix |
| --- | --- | --- |
| “Revoke immediately” | Lacks deadline and measurement milestone | Define revocation event, time limit, and in-flight handling |
| “Block 99% of unauthorized access” | May permit authorization policy violations | Keep denial obligation in scope; use ratios to describe evidence in proper role |
| “Average latency under 50 ms” | Can hide very slow requests | Pick suitable statistics, state load, and report error rates |
| “Good p95 means max time passes” | Confuses statistical target with universal bound | Specify each obligation type separately |
| “Met performance after excluding timeouts” | Drops failures from overall conclusion | Report errors, timeouts, and calculation rules in full |
| “Logged 100% of received logs” | Denominator misses events lost before receipt | Reconcile against operations required to emit events |
| “Zero samples, so 100% pass rate” | Lacks execution evidence | Report no data and add verification checks |
| “Backups every 15 minutes means 15-minute RPO” | Unverified whether copies actually work | Test restoration and determine recovered data point |
| “60-second cache means 60-second revocation” | Misses sync lag and other usage paths | Evaluate entire flow from revocation to side effects |
| “Zero observed violations means absolute safety” | Over-generalizes beyond observations | State limits of tested data, checks, and evaluated version |

## 14. Applied Exercises

### Exercise 1: Pick Which Part Needs Quantification

Consider these statements:

1. Users must not read another tenant’s data without permission.
2. Admin permissions must be revoked fast.
3. Do not put access tokens in logs.
4. Service must recover promptly after data store loss.
5. Logs must be thorough.

**Hints:**

1. Needs clear policy and access scope; do not add a percentage permitting violations.
2. Needs time limit, start/end milestones, and session/cache scope.
3. Needs token types and logging paths identified; do not turn a prohibition into a ratio.
4. Needs scenario, RTO, RPO, and safe recovery conditions.
5. First needs required event set and fields; then define latency, retention, or on-time query rate if business requires.

### Exercise 2: Add Conditions to a Number

Initial sentence:

> “Permission checks take at most 50 ms.”

Ask questions about measurement points, load, data distribution, cache, statistics, window, errors, and behavior when permissions cannot be evaluated.

A better phrasing will separate:

- Obligation always to have a valid permission decision before the operation.
- Latency target with concrete measurement conditions and calculation rules.
- Timeout and degradation rules.
- Evidence to evaluate both correctness and quality.

Simply changing the sentence to “p95 at most 50 ms” still leaves the remaining questions unanswered.

### Exercise 3: Spot the Wrong Denominator

A report states: “Today, 100% of events that reached the audit store were saved, so all permission change operations have trails.”

**Evaluation:** the conclusion overreaches the measurement. The report does not know how many operations were required to generate events and fails to detect events lost before reaching the store. An appropriate reference source, correlation IDs, and duplicate/missing rules are needed.

### Exercise 4: Identify Permissible Conclusions

A test shows 50 permission revocations all expired within 60 seconds on one node.

**Appropriate conclusion:** tested cases met the criteria under test conditions.

**Still needing verification:** other nodes, sync lag, old sessions, in-flight requests, error scenarios, and data representativeness. Do not immediately conclude all revocations under all conditions pass.

## 15. Questions Before Finalizing a Requirement

1. Are the protection obligation and threat scenario clear?
2. Does risk level depend on time, count, ratio, or scale?
3. Are numbers being added to a prohibition that is already verifiable?
4. Are quantity, unit, measurement milestones, and threshold operators agreed upon?
5. If using ratios, how are numerator, denominator, and missing data handled?
6. If using percentiles, are tails and errors reported in their proper roles?
7. Are load, data, fault conditions, and architectural scope representative of verification goals?
8. Is the threshold grounded in risk, business needs, or applicable obligations?
9. Can the design produce needed evidence while still protecting data?
10. Who is responsible if the requirement is unmet or context changes?

Quantification is useful when it clarifies the protection level to achieve and distinguishes passing from failing. A good specification preserves security obligations, picks the right quantities, explains thresholds, and ties measurements to real system conditions.
