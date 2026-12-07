# Rules for Retaining Errored Traces, Slow Traces, and Critical Business Flows

When you cannot keep every detailed trace, you must prioritize cases that aid investigation and protect service availability. Errored traces show how operations fail; slow traces clarify wait times; traces of critical flows preserve evidence for high-impact work even when not flagged as errors.

A good policy does not merely state "keep all errors and slow requests." It must define at what level errors occur, which operations a slowness threshold applies to, which flows are truly critical, and whether data still reaches the decision point. Rules must also be tested against overlaps, resource limits, and real traffic.

In Datadog, the data selection point can be the tracer, Agent/collector, or platform-side retention capabilities per supported configuration. This lesson designs intent and verification methods; it does not provide a single rule schema usable across all tracers, collectors, and retention filters.

## 1. For which goal is evidence kept?

| Group | Diagnostic goal | Example question |
| --- | --- | --- |
| Final error | Understand incomplete requests/jobs | Where did the error arise, and are any dependencies involved? |
| Recovered error | Understand retries/fallbacks increasing cost or latency | Why did the request succeed yet require multiple attempts? |
| Slow | Understand completion blocking paths and latency tail | Which operation prolonged the request? |
| Critical flow | Preserve context for operationally/business-meaningful outcomes | Was order confirmation completed per contract? |
| Baseline sample | Have normal cases for comparison | How do normal successful traces differ from errored traces? |

Groups complement each other. Keeping only errors/slow cases can leave a lack of normal examples for comparison and create a dataset unrepresentative of all traffic.

Not all critical flows need to be kept at the same rate. Retention levels must derive from evidence needs, traffic, product capabilities, and acceptable usage scope.

## 2. Identify decision points and input set

```mermaid
flowchart LR
    A[Application generates spans and context] --> S[Pre-intake selection if any]
    S --> C[Tracer, Agent, or collector along the route]
    C --> I[Datadog ingests eligible data]
    I --> R[Retention/search selection per capabilities]
    R --> Q[Trace Explorer and detailed investigation]
```

The diagram is a functional model; specific mechanisms can reside in different places. For each rule, ask:

1. Which component executes it?
2. Which attributes and outcomes does it see at that time?
3. Is the selected unit a trace, a set of spans, or an individual span?
4. Which data was dropped beforehand?
5. Where and for what duration does the result remain available?

A retention filter can only select from the data that stage receives. It cannot recreate traces dropped by an upstream head sampler without a supplementary mechanism delivering the data.

### Rule names do not define semantics

A rule named `keep_all_errors` might match only one span type or one service. Do not use a name as proof of covering every error across the entire distributed trace.

Read the conditions, scope, and actual behavior. Retaining spans for searchability and having the full trace tree must be verified separately per product.

## 3. A contract for each rule

A description should include:

| Item | Content |
| --- | --- |
| Purpose | Investigation question that must remain answerable |
| Scope | Service/env/operation/resource and source-accurate dimensions |
| Unit | Incoming request, attempt, business task, or span type |
| Condition | Error, duration, flow attributes, or combination |
| Stage | Decision point and visible data |
| Selection level | Rate/limits per supported mechanism |
| Overlap relationship | Can other rules match simultaneously? |
| Dependencies | Which instrumentation or pipeline supplies the fields? |
| Verification | Fixtures and evidence where data is searched |
| Owner | Who edits the rule and reviews when workloads change? |

Do not supply a fake value for a missing field just so it enters a critical rule. A missing field is a gap that needs to be discovered.

## 4. Rules for errors: choosing the right outcome level

### 4.1. Requests with final errors

An intent statement:

```text
Keep eligible data for the checkout entry operation when the final outcome
is identified by instrumentation as a technical error per contract.
```

You need to know which span represents the final outcome. The global trace root might be in the frontend, while checkout's local entry is a span with a parent in another service.

If a rule only inspects global roots, it might miss the checkout unit needing investigation. If a rule inspects every span in the service, it might include multiple child operations for one request.

### 4.2. Recovered child errors

Example:

```text
Checkout request: success
├─ Payment attempt 1: timeout
├─ Payment attempt 2: success
└─ Save order: success
```

A rule "any span has an error" can select this trace. That can be useful for tracking retries, yet the selected set does not represent requests that ultimately failed.

You can separate the two goals:

| Goal | Conceptual condition |
| --- | --- |
| Investigate user impact | Final error outcome of the request/job unit |
| Investigate retry-masked degradation | Failed attempt, fallback, or retry count per contract |

You need a query method or rule supporting the desired relationship. An AND query over attributes of the same span is not automatically a "trace containing span A and span B" condition unless the tool provides those semantics.

### 4.3. Business declines are not always technical errors

A legitimate payment decline differs from a timeout with an indeterminate outcome. A contract might use:

```text
outcome = approved
outcome = declined
outcome = technical_error
```

Do not mark every `declined` as `ERROR` just so a retention rule catches it. If important declines need to be kept, create conditions on the appropriate outcome rather than corrupting error classification.

### 4.4. Error groups must be stable

Error types or reason classes can be useful. Full exception messages often contain dynamic values, sensitive content, or instability.

Keep details per data policy for investigation, yet do not turn arbitrary messages into new service names, resources, or metric tags.

## 5. Rules for slow traces

### 5.1. Slow compared to what benchmark?

A duration threshold must specify:

- Service and environment.
- Operation/resource or work type.
- Which span measures the boundary to observe.
- Units and duration interpretation.
- Why the threshold is meaningful.

A fast lookup endpoint and a reporting task have different goals. A single global threshold might keep too many naturally long tasks while missing an endpoint that degraded several-fold without crossing that threshold.

### 5.2. Fixed thresholds and baselines

Fixed thresholds tied to serving goals are easy to explain. Per-resource baselines help detect relative changes, yet dynamic calculation mechanisms and applicability must be supported rather than inferred from a rule label.

Thresholds can be chosen from representative data and then deliberately maintained. Do not assume a retention rule automatically knows the system-wide current p95 without that capability.

### 5.3. Trace duration is not the sum of all spans

Parent spans can enclose children; multiple child spans run in parallel. Summing all durations double-counts time.

If the goal is slow requests, use the appropriate request boundary. If you need to keep a slow database call, name the goal explicitly as slow dependency operations rather than automatically calling the whole request slow.

### 5.4. Incomplete requests

A condition based on completion duration requires completion data or a corresponding special mechanism. A stuck request might not yet have emitted a finished span at investigation time.

Other signals are needed, such as in-flight job counts, queues, timeouts, or runtime diagnostics per capabilities. Retention of completed traces does not automatically cover all incomplete work.

## 6. Rules for critical business flows

### 6.1. Defining critical via a catalog

Examples might include:

| Flow | Reason to retain evidence |
| --- | --- |
| Post-payment order confirmation | Need to understand the relationship between payment step and saving result |
| Refunds | High business impact; may need investigation even without error flags |
| Critical job state transitions | Outcome is not adequately described by HTTP status |
| Low-frequency scheduled tasks | Small random samples easily lack representative cases |

These examples do not require every organization to keep all of them. Choose based on actual systems and data policies.

### 6.2. Bounded attributes for selecting flows

A schema might have:

```text
business.flow = checkout_confirmation
business.outcome = completed
business.importance = high
```

Names are design suggestions only, not reserved tags that automatically activate Datadog features. You must instrument, assign values with controls, and verify final mapping.

Do not use order IDs, emails, or payment contents as the sole way to identify flow groups. A stable classification layer is usually sufficient to select scope.

### 6.3. Importance-labeling sources must be trustworthy

A header sent directly by a client should not decide which requests count as special flows without normalization rules. If every request can tag itself `high`, retained volume can grow out of control.

Set attributes from authoritative logic or configuration with clear meaning. Keep input details only when necessary and permitted, rather than using raw payloads for convenient classification.

### 6.4. Critical does not mean forced completion in a single trace

An asynchronous workflow can span multiple traces or spans linked via supported mechanisms. Selecting only the initial request span does not guarantee keeping subsequent background tasks.

Map work units and boundaries. If multiple parts need to be retained, design conditions for each route along with appropriate correlation identifiers; do not stretch a root span indefinitely just to have a single tree.

## 7. Baseline samples help read normal cases

Keeping an additional portion of traffic not matching special conditions helps:

- Compare normal trace structure against errored/slow ones.
- Detect changes not yet recognized by special rules.
- Verify schemas/resources on low-error paths.
- Provide context for some successful cases.

Baseline rates must match traffic and needs. A small sample rate on an extremely rare endpoint might retain zero cases during the observation window.

Do not assume the baseline sample automatically represents all traffic when upstream has other sampling or when rate limits vary across groups.

## 8. Accounting for overlap between rules

A trace can be simultaneously errored, slow, and part of a critical flow. Adding matching counts from individual rules can count the same data multiple times.

If the intent is to keep when matching any rule, the intent is the union of sets, not the sum of matches.

```mermaid
flowchart TD
    A[Dataset arriving at decision point] --> E[Error condition]
    A --> S[Slow condition]
    A --> B[Critical flow condition]
    E --> U[Union of sets per supported semantics]
    S --> U
    B --> U
    A --> N[Baseline sample of remainder per design]
    U --> K[Selected set]
    N --> K
```

### Example using disjoint groups

Suppose out of 100,000 eligible trace units:

| Partition group for estimation | Count | Illustrative policy |
| --- | --- | --- |
| Error per contract | 1,000 | Keep per chosen condition |
| Slow and not in error group | 1,800 | Keep per chosen condition |
| Critical flow, not in above two groups | 6,000 | Keep per chosen condition |
| Remainder | 91,200 | Keep 10% randomly per assumed model |

Expected volume:

```text
1000 + 1800 + 6000 + 0.1 × 91200 = 17920
```

This is a count estimate on a model with a complete input set, selecting as intended and hitting no limits. It is not a billing formula or a runtime promise to keep exactly 17,920 traces.

### Ordering and limits must be read per tool

An implementation may have rule ordering, precedence, OR/AND, rates, or separate limits. Do not take the table above as configuration and assume every product applies first-match or the same deduplication method.

Inspect traces matching multiple conditions and examine selection-reason info when the tool provides it.

## 9. Retaining data does not automatically mean full traces

A rule may select a span for search or a set of traces per supported mechanisms. You must confirm which target parts are actually available when opening results.

Reasons for missing data include:

- A service has not been instrumented.
- Propagation broke between services.
- Earlier sampling dropped data.
- Some spans arrived late or were lost in transit.
- Large traces or runtime limits affected processing.
- Different retention/permission policies.

An individually kept critical child span can still be useful. Simply note accurately that it does not automatically provide all parent context and sibling branches.

Do not rename every service to the same name or fabricate parent IDs to make traces look complete. Fix the source and collection pipeline.

## 10. Design limits so you do not lose control

Error or slow traffic can surge sharply during an incident. If a rule retains that group, usage can spike right when the system is under pressure.

Evaluate:

| Area | Question |
| --- | --- |
| Normal traffic | Which groups generate most of the kept volume? |
| Widespread error surge | If many requests match simultaneously, can the pipeline withstand it? |
| Trace size | Do traces with many spans/events carry different processing costs? |
| Buffer/state | What limits exist before deciding/sending? |
| Selection limits | How does the runtime enforce rate limits or threshold-exceeded policies? |
| Output | How do slow/rejecting destinations affect the kept set? |
| Visibility | Are dropped data and reasons visible? |

A limit can make the effective retention rate differ from the configured value. Therefore, "100% per rule" must be read subject to arriving data, resources, and product capabilities, not as a lossless guarantee in every incident.

### Prioritization must be intentional

If tiering is needed when budget is tight, identify which flows need evidence most and how to maintain samples of the remaining groups as supported. Do not let a high-traffic debug endpoint consume observability capacity for critical sources.

Do not edit or remove error flags to make rules match less often. Adjust selection policies and capacity while preserving source semantics.

## 11. Reading numbers from the kept set

### Error rate

If all errors and only 10% of successes are kept, raw counts in the detailed set do not represent the all-traffic error rate. Use metrics/statistics sources suited to the target population.

### Latency

A set prioritizing slow requests has a selectively filtered duration distribution. Its p95 is not automatically the service-wide p95.

### Business flow counts

A workflow with multiple spans, retries, or multiple traces can create multiple records. Do not call the count of spans matching `business.flow` the number of unique transactions without an appropriate contract and analysis.

### Before/after comparisons

If retention policies change between two periods, searchable trace counts or type shares can change without corresponding changes in real traffic.

Record policy change timestamps and use the same statistical source to compare impact magnitude.

## 12. Fixture matrix for the three priority groups

Use synthetic operations without real data:

| Test case | Expected outcome per intent |
| --- | --- |
| Fast, successful, normal flow | Belongs to baseline sample if selected |
| Request with final error | Matches error rule on the right unit |
| Errored attempt then successful request | Matches or does not match per explicitly documented recovery goal |
| Slow request without error | Matches slow rule per exact boundary and unit |
| Fast, successful critical flow | Matches business rule if intended |
| Errored, slow, and critical simultaneously | Outcome follows confirmed overlap semantics |
| Missing outcome or flow field | Gap is surfaced, not arbitrarily coerced to valid |
| Downstream error but upstream root has different status | Verify span/trace scope of condition |
| Async work completing late | Check whether rule has sufficient data and right links |
| Group exceeding test limit in lab | Selection/drop behavior and telemetry match capabilities |

Not every case requires generating production data or high load. Logic can be verified with supported testing tools while limiting runtime portions to authorized scopes.

## 13. Configuration and verification workflow

### Step 1: check instrumentation

`service`/`env`/`version`, `operation`/`resource`, errors, and business attributes must be meaningful before rules use them. Open sample spans to verify, not just code configurations.

### Step 2: choose the right mechanism

Identify which tracer/Agent/collector or retention feature executes the intent. Record versions, permissions, decision points, and input sets.

Do not paste one component's retention syntax into another component's configuration.

### Step 3: test logic with fixtures

Test matches, non-matches, and intersections of multiple conditions. Verify whether the query evaluates the same span or a tool-supported trace relationship.

### Step 4: deploy to a small scope

Use lab/canary with representative activity. Keep the canonical config source and understood rollback paths.

### Step 5: confirm new data

Record timestamps, `service`/`env`/`version`, and test operations. Prove a specific trace/span can be found in the right dataset and permissions.

Not seeing an individual trace in a random baseline sample is insufficient to conclude a rule is broken. For deterministic conditions, check upstream loss and limits if results differ from expectations.

### Step 6: evaluate volume and usefulness

Track the kept set, groups, limits, and observed counts. Open the data to check whether context suffices for the questions, not just "count went up."

### Step 7: expand with monitoring

Expand by group once criteria pass. Assign someone to watch usage and signs of missing data when traffic shifts.

## 14. Observing and reviewing the policy

Useful signals depending on deployment capabilities:

- Input data distribution by service/resource/version.
- Selected volume and selection mechanism/reason info when available.
- Dropped data, limits, export errors, and latency.
- Rules no longer matching after schema changes.
- Overly broad rules or missing critical fields.
- Trace size and span/event volume.
- Intake/search/retention usage per account.
- Usefulness of traces in real investigations.

Review after major deploys, tracer changes, traffic shifts, added business flows, or an incident with missing traces.

No single retention rate stays optimal forever across all system stages. A very small sample may suffice for a high-traffic service yet be insufficient for a job running only a few times.

## 15. A handoff-ready policy record

Example intent, not a runnable schema:

```yaml
retention_policy_intent:
  scope:
    service: learning-checkout-api
    env: lab
  owner: checkout-and-observability-teams
  observation_unit: defined_checkout_operation
  priorities:
    final_technical_error: "<CONFIRMED_CONDITION_AND_MECHANISM>"
    recovered_retry: "<KEEP_WHEN_PURPOSEFUL>"
    slow_request: "<BOUNDARY_AND_PER_RESOURCE_THRESHOLD>"
    important_flow: "<MANAGED_CATALOG>"
    baseline: "<SELECTION_RULE_AND_LIMITS>"
  overlap_semantics: "<ACTUAL_BEHAVIOR>"
  upstream_selection: "<WHAT_DATA_REACHES_DECISION_POINT>"
  verification: "<FIXTURES_AND_QUERIES>"
```

Also record versions/effective config, change timestamps, and how to read before/after data. Do not record secrets or real request contents in rule docs.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Calling keeping all error spans keeping all errored requests | Wrong unit and impact | Separate final outcome from child/attempt errors |
| Marking declined as ERROR so rules match | Corrupts source data | Meaningful separate business condition |
| One slowness threshold for every resource | Keeps too much or misses key regressions | Boundaries and targets by operation type |
| Summing all durations as latency | Double-counts nested and parallel work | Use appropriate span/measurement path |
| Arbitrary sources setting important tags | Scope grows out of control | Catalog and trustworthy assignment sources |
| Summing individual rule counts as total kept | Double-counts overlapping sections | Read set union and actual semantics |
| Expecting retention to recover dropped data | Missing past evidence | Map upstream and record limits |
| Using error-prioritized set to compute traffic error rate | Skewed rate | Statistical source with an appropriate contract |
| Treating rule match as a complete trace | Undetected missing parent/child | Check actual contents and relationships |
| Not reviewing after schema/tracer changes | Rules silently become ineffective | Fixtures and periodic change-triggered checks |

## 17. Data retention rule design exercise

In an authorized environment or with a reviewable model:

1. Select `service`/`env` and the request/job unit to keep.
2. Define final errors, recovered retries, and business outcomes.
3. Choose per-resource slowness thresholds and state why.
4. Build a catalog of critical flows along with attribute sources.
5. Map decision points, upstream-selected data, and the unit actually retained.
6. Design a baseline sample along with how representativeness is interpreted.
7. Estimate kept volume using disjoint groups, noting assumptions.
8. Test fixtures including overlapping conditions and missing fields.
9. Confirm new data has enough context for investigation and identify limits that can cause loss.
10. Write the policy record, owner, usage metrics to track, and review triggers.

This lesson is complete when the learner can explain why a trace/span was kept and which questions that set can still answer. Rules prioritizing errors, slowness, and business flows in Datadog deliver value when paired with source contracts, selection limits, baseline samples, and verification evidence rather than just a list of filters.