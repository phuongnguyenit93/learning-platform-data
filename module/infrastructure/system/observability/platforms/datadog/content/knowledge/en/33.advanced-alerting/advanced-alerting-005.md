# Composite Monitors and Relationships Between Constituent Monitors

A high error rate across a few requests differs from a high error rate across thousands of requests. An unusual resource signal may need to be viewed alongside service impact before creating an urgent notification. When each condition has been clearly defined by a monitor, a Composite monitor lets you combine those results into a more specific operational condition.

The key point is that a composite uses **the status of constituent monitors**. It does not pull raw metrics itself, recompute business formulas, or prove causal relationships between constituents. Good composite design starts with each input's meaning, how groups match, and scenarios the combined condition could miss.

Services, thresholds, metrics, and IDs in this lesson are hypothetical for learning. This lesson does not create monitors or send real notifications in a Datadog account.

## 1. Model: Constituent Monitors Produce Status, Composite Combines Status

Suppose there are:

```text
Monitor A: checkout error rate exceeds threshold.
Monitor B: checkout traffic is large enough to apply the error-rate policy.
Monitor C: combines A and B.
```

The data relationship can be visualized as:

```mermaid
flowchart LR
    M[Checkout metrics] --> A[Monitor A: error rate]
    M --> B[Monitor B: traffic level]
    A -->|Group status| C[Composite C: a AND b]
    B -->|Group status| C
    A --> NA[Notification policy A]
    B --> NB[Notification policy B]
    C --> NC[Notification policy C]
```

In Datadog, a composite can use up to 10 non-composite monitors; you cannot nest one composite inside another. Expressions use `&&`, `||`, `!`, and parentheses. [Composite Monitor](https://docs.datadoghq.com/monitors/types/composite/)

How to read the example:

```text
C = a && b
```

C reflects the combined condition only when input statuses satisfy the expression for matchable groups. A and B remain configurations with their own goals, windows, missing-data logic, and lifecycles.

This is not an ownership hierarchy where a parent manages all child objects. Operationally, C depends on A and B's meaning and health. If someone edits A's threshold, the question C answers can change even if `a && b` stays untouched.

## 2. Write Each Input's Contract Before Combining

A composite becomes hard to understand if constituents carry vague names like "latency monitor" or "traffic monitor." For every input, know what an alert-worthy status genuinely means.

| Attribute | Must specify |
|---|---|
| Question | Which condition does this monitor confirm? |
| Source and unit | Which metrics, logs, checks, or data; what value unit? |
| Scope | Which environment, service, region, and entities? |
| Grouping | Which tag combination corresponds to each status? |
| Timing | What are window, delay, new-group, and recovery settings? |
| Status | By what logic are Alert, Warn, or No Data produced? |
| Notification role | Does the input only support the composite or notify separately? |

Illustrative contract example:

```text
A — High checkout error rate
Scope: checkout-api/prod.
Grouping: service,region.
Main condition: request error rate exceeds 5% over a 5-minute window.
Warning not configured in this simple example.
Must verify: numerator, denominator, and error request tagging.

B — Checkout has sufficient traffic for this policy
Scope: checkout-api/prod.
Grouping: service,region, same identification as A.
Main condition: total requests exceed 100 over a 5-minute window.
Warning not configured in this simple example.
Role: sufficient-traffic gate, not an incident on its own.
```

What may seem counterintuitive is that B enters Alert when traffic is **high enough**. That encodes an input condition for the composite, not a claim that high traffic is an incident. B's name and description must clearly state this role so operators do not triage it by mistake.

Datadog documentation includes a use case combining an error-rate monitor with a hits-above-threshold monitor. Designs must still pick metrics, units, and thresholds matching the real application. [Composite Monitors for Error Rates](https://docs.datadoghq.com/monitors/guide/composite_use_cases/#error-rates)

Do not copy an illustrative metric name from docs and assume it exists in your account. Your system's APM operations, business metrics, or request sources may differ.

## 3. Understand Boolean Expressions When Inputs Are Only OK and Alert

First use a simplified model: monitors have valid data, match groups properly, and only consider OK/Alert. You can then build an expected truth table:

| A | B | a && b | a || b | a && !b |
|---|---|---|---|---|
| OK | OK | OK | OK | OK |
| Alert | OK | OK | Alert | Alert |
| OK | Alert | OK | Alert | OK |
| Alert | Alert | Alert | Alert | OK |

This table checks intent within a limited state set. It does not replace Datadog's rules for Warn and No Data.

### 3.1. AND: Requires Both Conditions

```text
 a && b
```

Example: high error rate **and** sufficient traffic. Useful when the second condition is a meaningful gate. However, every condition added to AND introduces another way an alert can be blocked if that condition is false, lacks data, or fails to match groups.

Before using it, write a scenario with a real incident where B is not satisfied. If that scenario needs detection, another signal or policy must guard it rather than relying solely on this composite.

### 3.2. OR: Either Condition Suffices

```text
 a || b
```

Example: at least one of two impact symptoms belongs in the same alert scope. This does not mean both symptoms share a root cause or need the exact same response.

If A and B demand completely different actions, merging them can make notifications confusing. Choose OR when recipients can tell which input triggered and have fitting steps for each.

### 3.3. NOT: Inverting Status Meaning Requires Care

```text
 a && !b
```

A learning example is "job-created signal present without a corresponding job-completed signal." However, composites do not correlate individual transactions or business IDs. If A sees creation of item X while B sees completion of Y, an aggregated condition does not prove X finished.

To track such a relationship, data and grouping must represent the exact unit to correlate. Related-sounding monitor names alone do not turn their statuses into per-job proof.

### 3.4. Use Parentheses to Clarify Intent

Compare:

```text
(a || b) && c

a || (b && c)
```

In the first expression, `c` is required for both `a` and `b` branches. In the second, `a` can satisfy the expression without `c` in the OK/Alert model.

Even if you know operator precedence rules, parentheses help future editors read intent correctly. Each branch should have a plain operational-language explanation.

## 4. Warn and No Data Make the Model Differ from Two-Valued Boolean Logic

Datadog treats Alert, Warn, and No Data as alert-worthy statuses; OK is not alert-worthy. When AND yields an alert-worthy result, it takes the less severe status; OR takes the more severe status. Severity order is Alert, Warn, No Data, OK. [Composite Status Computation Rules](https://docs.datadoghq.com/monitors/types/composite/#computing-trigger-conditions)

Two key examples:

| A | B | a && b | a || b |
|---|---|---|---|
| Alert | Warn | Warn | Alert |
| Warn | OK | OK | Warn |

Hence, `a && b` does not mean "both A and B must be at critical level." If an input has a warning threshold, it can enter the logic differently than in the OK/Alert-only design earlier.

In traffic-gate example B, adding a warning later can shift the region where the combined condition becomes alert-worthy. Anyone editing B must know it feeds a composite; do not treat adding a warning as a change affecting only B's private message.

### 4.1. Do Not Use `!` to Treat Missing Data as Healthy

Under composite rules, `!No Data` still yields No Data—it does not simply become OK or Alert. [NOT and No Data Status](https://docs.datadoghq.com/monitors/types/composite/#computing-trigger-conditions)

When investigating an expression with NOT, check both whether B is genuinely OK and whether B lacks data. "Seeing no alert from B" does not prove B confirmed the inverse condition.

Beyond constituent statuses, the composite's own No Data notification setting also affects maintained results. Design missing-data cases separately; do not force every state into a true/false table and assume the system is protected.
## 5. Group Matching: Same Tag Keys Do Not Guarantee Common Results

When combining multiple multi-alert monitors, a composite evaluates their common reporting sources. Sharing the same grouping dimension name without overlapping values can still trigger `Group Matching Error`; a valid expression does not guarantee the composite can evaluate results. [Common reporting sources](https://docs.datadoghq.com/monitors/types/composite/#common-reporting-sources)

Consider a new example:

```text
Hosts with data in A: api-01, api-02, api-03.
Hosts with data in B: api-03, api-04.
Common reporting host: api-03.
```

Do not expect C to evaluate every host in the union of both sets. `api-01` has a status in A yet has no counterpart in B here. Switching AND to OR does not magically turn a composite into an arbitrary outer join over all sources.

### 5.1. Overall Alert Status Is Not Enough to Match the Right Entity

Suppose A and B both group by `host`:

| Host | A: error rate | B: sufficient traffic |
|---|---|---|
| api-01 | Alert | OK |
| api-02 | OK | Alert |

At a glance, A has an Alert group and B also has an Alert group. Yet no host satisfies both conditions simultaneously in this table. With `a && b` intended per host, you cannot pair `api-01`'s bad status with `api-02` to conclude one host meets both.

When reading a composite, ask "For **which exact unit** are A and B both true?" rather than just "Are both monitors red?"

### 5.2. Keep Group Semantics Consistent

For checkout, if the goal is error rate and sufficient traffic per region, design both constituents with the same scope and identifier, such as `service,region`.

Do not pair a service-wide error rate with single-region traffic and interpret it as "that region is failing with enough traffic" if A's data did not confirm regional errors. That is a semantic flaw even if the platform allows combining statuses.

Datadog documentation notes matching compares tag values, not solely key names. Therefore, identical values belonging to two different concepts also require scrutiny. [Matching Group Values Across Different Key Names](https://docs.datadoghq.com/monitors/types/composite/#common-reporting-sources)

For example, a service name coincidentally matching a host name does not prove both represent the same operational unit. Keep tags consistent and inspect actual groups in the UI rather than relying on string coincidence.

### 5.3. When Dimensions Differ

A monitor grouped by `host,device` and a monitor grouped by `host` may describe a relationship combinable at host level. However, a monitor by `host,url` may carry a different object structure. Do not design matching as if a composite were a SQL engine able to pick arbitrary join keys.

Before saving, draft a small table of expected matched groups and check against groups actually reporting data. If the goal needs joins or math over raw series, consider designing an appropriate source monitor rather than forcing an unclear relation into a composite.

If all constituents are simple alerts, the composite has simple scope; if any constituent is a multi-alert, check the corresponding groups. [Composite Alert Types](https://docs.datadoghq.com/monitors/types/composite/#number-of-alerts)

Mixing simple and multi-alert monitors can be intentional—for instance, one global condition paired with individual targets. Interpret it accurately: a global condition does not become per-host, per-queue, or per-region proof.

## 6. Time Relationships: Simultaneous Status Does Not Mean Same Data

Each constituent evaluates independently per its own settings. When combining statuses, inspect the data intervals that generated them.

Suppose both are observed at 14:30 UTC+07:00:

| Constituent | Window | Evaluation delay | Illustrative data range |
|---|---|---|---|
| A | 5 minutes | 0 | 14:25–14:30 |
| B | 15 minutes | 10 minutes | 14:05–14:20 |

A and B both being alert-worthy at 14:30 does not prove both phenomena occurred over the same timestamps. The composite consumes input statuses; it does not re-align raw data from those two intervals.

This is a design consequence to evaluate, not a rule forcing all constituents to share identical windows. Different windows can still be right if B's role is confirming a sustained baseline condition. The description must state that explicitly.

Settings to compare:

- Each constituent's window and aggregation.
- Evaluation delay and source latency.
- New group delay for dynamic groups.
- Alert, Warn, and recovery conditions.
- Missing data, auto-resolve, and sparse data.

Monitors retain state across evaluations; a missing or skipped evaluation does not necessarily produce a fresh healthy state. [Monitor Status and Evaluations](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

For instance, A may remain Alert from a prior window while B newly turns Alert for a separate reason. Before concluding "both signals stem from the same incident," check both histories and source data. Boolean expressions do not replace causal investigation.

## 7. Design No Data as Its Own Operational Scenario

A constituent lacking data can indicate lost telemetry, wrong scope, a newly created group, or an event-only metric. Know which case is normal and which needs intervention.

For composites, the composite's No Data choice does not overwrite No Data settings on constituents. Documentation notes configuring both levels appropriately to receive missing-data alerts; when a composite evaluates to No Data yet is set not to notify on No Data, it may use the last known state. [Composite No Data Behavior](https://docs.datadoghq.com/monitors/guide/create-monitor-dependencies/#computing-trigger-conditions)

Thus, do not deduce:

```text
No No Data notification from C
→ A and B definitely have data
→ The condition is not occurring.
```

That inference chain can fail at both steps. Inspect constituent statuses, source data, and notification settings.

Minimum design matrix:

| Scenario | What to determine |
|---|---|
| A lacks data, B has data | What should C do; does lost error-rate signal need a separate alert? |
| A has data, B lacks data | Is the traffic gate blocking or leaving the result undefined? |
| Both lack data | Is there a path detecting collection loss or total service outage? |
| Group never seen in one constituent | Is this a coverage gap or a valid change? |
| Group previously reported then vanished | Were group lifecycle and retention checked? |

If a source loses tags, a monitor may stop tracking expected groups even while dashboards still display data another way. Editing the composite does not fix broken sources or tags. [Troubleshooting No Data and Missing Tags](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

## 8. Traffic Gates Reduce Noise Yet Also Create Blind Spots

Returning to the A/B example in Section 2, considering only inputs with valid OK/Alert states:

| Requests in window | Error requests | A: errors > 5% | B: > 100 requests | a && b |
|---:|---:|---|---|---|
| 200 | 20 | Alert | Alert | Alert |
| 2 | 1 | Alert | OK | OK |
| 200 | 2 | OK | Alert | OK |

Having 1/2 requests fail is 50%, yet does not pass the 100-request gate. That can be intentional to prevent unstable low-volume ratios from paging. Still, check whether low-request flows are truly low criticality.

Total disappearance of requests requires separate design. A denominator of 0 is not a normal 0% error rate, and B can stop meeting the sufficient-traffic gate. A composite of high error rate AND sufficient traffic does not guarantee catching a service receiving zero requests.

A signal suite can split roles:

```text
C: detect high error rate given sufficient traffic.
Another signal: detect traffic drops or loss when traffic ought to exist.
Another signal: detect lost telemetry or failing active probes.
```

Not every signal needs the same urgency level. Ensure questions blocked by the composite remain covered rather than assuming fewer notifications always mean a better outcome.

Also do not equate metric sample count with business request count. One gauge point can summarize many requests; counting metric points as a "sufficient requests" gate fails unless verified. Base B on the actual unit requiring protection.
## 9. Notifications and Downtimes Are Separate Configurations

Combining A/B into C does not automatically yield a suitable notification policy. Decide which monitor serves as a technical input signal and which should contact responders directly.

Datadog's composite introduction notes you can disable notifications on individual monitors after creating a composite to reduce redundant alerts. That is an intentional configuration choice, not a reason to mute every constituent by default. [Notifications of Constituent Monitors](https://www.datadoghq.com/blog/composite-monitors/)

Illustrative design:

| Monitor | Role | Policy to align |
|---|---|---|
| A: error rate | Produces input status, aids investigation | Does it need separate notifications outside condition C? |
| B: sufficient traffic | Gate check for C | Usually should not be named like a standalone incident |
| C: high errors & sufficient traffic | Combined actionable signal | Route to checkout responder team |
| Traffic-loss signal | Guards scenarios C can miss | Define active hours and real impact |

Do not alter recipients of A/B already relied upon by other workflows just because a new composite wants less noise. Check existing uses and align roles before rolling out operational changes.

### 9.1. Downtimes Do Not Automatically Propagate Across Constituent Links

A downtime on C only mutes C's notifications; a downtime on A does not automatically mute C. A still contributes its status to the combined condition. [Composites and Downtimes](https://docs.datadoghq.com/monitors/guide/create-monitor-dependencies/#composites-and-downtimes)

Therefore, document maintenance scope:

```text
If maintaining a dependency affecting A/B/C:
- Which monitors or groups are expected to change state?
- Which notifications need planned pausing?
- What are the downtime scope and duration?
- Post-maintenance, which statuses and data confirm health?
```

Do not deduce "A is muted so `a` is false." Muting governs notifications; composite expressions govern input statuses. Using mutes to stand in for logical conditions produces a broken operational model.

### 9.2. Notification Messages Should Point Back to Each Input

Composites can reference constituent values and statuses via variables like `{{a.value}}` and `{{a.status}}`. These variables show context at alert time and must be checked against real constituents. [Composite monitor variables](https://docs.datadoghq.com/monitors/notify/variables/#composite-monitor-variables)

Illustrative message template:

```text
Combined checkout condition requires attention.

A — Error rate:
Status {{a.status}}, value {{a.value}}.

B — Sufficient-traffic condition:
Status {{b.status}}, value {{b.value}}.

Verify the exact service/region group and each constituent's window.
Inspect error rate, request count, and ingestion health before concluding.
```

The template contains no fake recipients or links. In real configurations, add links to A/B, dashboards, and runbooks once available; include units and value meanings instead of letting recipients guess.

If using tags or facets in messages, verify variables are available for common groups and constituent sources. Do not assume every raw attribute of every monitor appears on every Alert or recovery event.

C's recovery message must also be accurate: **the combined condition is no longer met**. C can exit alert status because B fell below the traffic gate while A is still failing. That does not prove the error rate recovered or requests are succeeding.

## 10. Create a Re-Verifiable Configuration

In the Datadog UI, choose Composite monitor type, select the appropriate constituent monitors, and write the expression using the `a`, `b`, `c` labels assigned by the UI. Before saving, re-read label-to-monitor mappings and check any group-matching warnings.

A design record might be:

```text
Name C: High checkout errors under sufficient traffic.
A: verified error-rate monitor name/ID.
B: verified sufficient-traffic monitor name/ID.
Expression: a && b.
Expected grouping: service,region in production scope.
Missing-data conditions: recorded separately for A, B, and C.
Recovery meaning: combined condition no longer met, inspect each input.
Owner: team owning operational response.
```

Via API, composite queries reference monitor IDs rather than UI variables `a` and `b`. [Composite Query in the Monitors API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

The JSON snippet below illustrates structure only, using two hypothetical IDs; do not send it to a live account:

```json
{
  "name": "Learning composite: checkout error rate and traffic",
  "type": "composite",
  "query": "100001 && 100002",
  "message": "Check both constituent monitors and the matched reporting group."
}
```

IDs must belong to existing monitors verified for the intended purpose. A similar-looking name does not guarantee right scope or environment. API schema acceptance alone does not prove the logic and groups protect the right service.

There is no need to write the longest expression possible. With multiple branches, create a table explaining each branch and intentionally blocked cases. An expression the operations team cannot explain will be hard to maintain once a constituent's meaning shifts.

## 11. Manage Changes Across Reference Dependencies

Composites depend on constituent configurations. Review impacts on C whenever changing:

- Thresholds or added warnings on A/B.
- Scope or grouping tags.
- Windows, evaluation delays, or recovery conditions.
- Missing-data handling.
- Metric sources or numerator/denominator definitions.
- Replacing a monitor with a new one carrying a different ID.

For example, changing B from "over 100 requests in 5 minutes" to "over 100 requests in 1 minute" alters C's gating rule. `a && b` looks unchanged, yet the operational question changed significantly.

Therefore, keep a dependency inventory in your configuration management or operational records. When changing a constituent, look up composites referencing it and re-test key scenarios. That is dependency management practice, not a request to create nested composite layers.

If a constituent is deleted, do not assume C keeps protecting the system. Datadog Monitor Quality flags composites missing constituents; docs state composites referencing deleted monitors do not evaluate or notify normally. [Composites Missing Constituents in Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

Do not delete A/B as a way to stop C from alerting. When retiring a configuration, use explicit organizational change procedures and confirm affected protection coverage.

## 12. Investigating When C Behaves Unexpectedly

Trace from inputs to expression, then to notifications:

### Step 1: Identify the Exact Config Version

Record timestamp, time zone, expression, and label-to-constituent-ID mapping. If A/B was recently edited, separate pre- and post-change configurations.

### Step 2: Check Each Constituent in the Exact Group

Open A and B separately. Record Alert, Warn, No Data, or OK for the same unit to match. Do not use overall monitor status color in place of group status.

If a constituent has an odd value, check its own source data and evaluations. A composite does not fix denominator bugs, wrong units, or constituent thresholds.

### Step 3: Check Source Matching Capability

List current groups in A/B and identify which overlap. If none do, investigate tags, scope, or data sources before changing AND to OR.

Also check semantic match: do matching strings represent the same entity? When multiple dimensions exist, record the entire tuple rather than one prominent tag.

### Step 4: Apply Status and No Data Rules

Use the OK/Alert table only when inputs genuinely sit in those two states. With Warn or No Data, check composite rules plus missing-data settings; avoid forcing them into a convenient `false`.

### Step 5: Cross-Check Timing and History

Inspect windows, delays, prior states, and recovery rules. Two states appearing together onscreen do not necessarily originate from the same source window or single incident.

### Step 6: Check Notifications Separately

If C holds the right status, review recipients, message variables, downtimes/mutes, and notification policy. Check whether A/B still notify separately to explain duplicate messages.

Supported screens and graphs differ by monitor type; do not assume a composite offers the same source-data graphs as a metric monitor. When raw values need verification, inspect each constituent and its source. [Status Graph Restrictions](https://docs.datadoghq.com/monitors/status/graphs/)

## 13. Lab Exercise: One Composite, Multiple Scenarios to Verify

Use a learning environment or simulated state table. There is no need to break production, silence live alerts, or send tests to real on-call channels.

### 13.1. Prepare Two Constituents with Clear Contracts

Pick A and B such as the error-rate/sufficient-traffic example, or another meaningful pair. Record source, unit, scope, grouping, timing, statuses, and notification policy for each.

If simulating only, mark all statuses hypothetical. If using real learning-environment monitors, verify existing data before creating C; a brand-new monitor with no groups yet cannot prove matching works.

### 13.2. Draft an Expected Results Table Before Checking the UI

At minimum test:

| Scenario | Question to answer |
|---|---|
| A OK, B OK | Does the expression stay non-alerting as intended? |
| A Alert, B OK | Why is C blocked or satisfied by the expression? |
| A OK, B Alert | Is B a technical gate or an actionable incident? |
| A Alert, B Alert same group | Does C yield the expected result for that group? |
| A Alert, B Warn | Does the result match severity rules? |
| A No Data or B No Data | How does C handle it per config, and who catches signal loss? |
| A/B Alert in two different groups | Does any single group satisfy both conditions? |
| No common group sources | Is there a group-matching warning or inability to evaluate? |

Add a total traffic-loss case if B is a sufficient-requests gate. Explain which signal covers that scenario.

### 13.3. Create or Describe C and Cross-Check

In an agreed practice environment, choose A/B, write the expression, and inspect groups reporting data. Compare statuses against the expected table; note the reason if any row could not be tested.

Do not treat a successful test message as verification of composite logic. It does not prove A/B share groups, test Warn/No Data cases, or confirm real data shares scope.

### 13.4. Test Partial Recovery

Return one input to OK in simulation or via representative history. When C stops alerting, point out which input changed and what that means for the service.

With `a && b`, check the case where error rate stays high while traffic drops below the gate. Recovery messages must help readers recognize that situation rather than claiming everything is healthy.

### 13.5. Record a Decision Log

```text
Composite goal:
Verified constituents and IDs:
Meaning of Alert/Warn/No Data for each input:
Expression and branch-by-branch interpretation:
Scope and expected common groups:
Window/delay/recovery per constituent:
Intentionally blocked scenarios:
Blind spots and supplementary signals:
Notification and downtime policy at each level:
Test results and unverified limitations:
Owner of dependency relationships:
```

This lesson's goal is explaining which statuses C uses, for which entities, in which time context, and why notifications fire or stay silent. A good composite sharpens actionable conditions while keeping constituent relationships simple enough to investigate and maintain.
