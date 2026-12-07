# Choosing Indicators Based on User Journeys

A service can return mostly successful requests, keep CPU steady, and trigger no infrastructure alerts while users still cannot place orders. The order-creation request received a response, but the downstream confirmation step failed; or the backend completed quickly, yet the UI failed to display the result. If an SLO only measures a convenient segment, the error budget only describes the quality of that segment.

Choosing an SLI based on a user journey starts with one specific question: **which user is trying to accomplish what task, and what outcome proves the system served them satisfactorily?** Only then do you choose metrics, logs, traces, or browser data to measure the answer in Datadog. Datadog likewise places questions about user interactions, journeys, and expectations at the beginning of its SLO design workflow. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

This lesson aims for a practical output: an SLI specification with a clear numerator, denominator, measurement point, and limitations. The metric names, time thresholds, numbers, and measurement contracts below are design examples; they are not built-in Datadog metrics or default target levels.

## 1. Start with What the User Needs to Accomplish

A journey is a sequence of interactions aimed at achieving an outcome. One journey may traverse multiple applications and services; one service may also participate in multiple journeys. Team boundaries or a list of microservices are not enough to define the boundary of an experience.

For example, in an e-commerce system:

| Initial Phrasing | Description Clear Enough to Start Choosing an SLI |
|---|---|
| Search system works | Buyer submits a valid query and receives properly structured results within an acceptable time |
| Cart API is healthy | Buyer adds an available item and sees the updated cart state |
| Checkout succeeds | Buyer submits a valid payment request and receives an accurate, clear conclusion for that request |
| Report export job runs | Operator requests a valid report export and can download a file with accurate contents before the publication deadline |
| Pipeline is not stalled | Report consumer receives data fresh enough for the decision they are making |

The statements in the right column still need details, but they already identify the actor, action, and outcome. "Servers are alive" does not answer those questions.

Google SRE distinguishes an **SLI specification**—the service outcome to evaluate—from an **SLI implementation**—the actual mechanism used to measure that outcome. One specification can have multiple implementations with different coverage. This is a useful way to avoid picking an indicator merely because it already exists on a dashboard. [Implementing SLOs](https://sre.google/workbook/implementing-slos/)

For instance, the specification "user sees the cart update within two seconds" differs from the implementation "count cart POST requests returning 2xx within two seconds." A backend measurement can only serve as a proxy when the team accepts the unobserved part of the experience, such as JavaScript errors after the API responds.

### Distinguishing Product Goals from Technical Reliability

A low purchase rate can stem from technical errors, pricing, lack of demand, user input mistakes, or users changing their minds. Using every page visit as the denominator and every completed transaction as the numerator measures conversion across both user behavior and system performance.

A technical SLI needs an outcome the system is responsible for delivering. For payment, "returning a valid conclusion and displaying it to the user" differs from "the bank approves the transaction." An accurate business rejection can be a satisfactory technical outcome. Conversely, showing a success message when no order was actually created is a failure even if the HTTP status is 200.

Conversion metrics can be placed alongside SLIs to investigate impact. You should not automatically treat every abandonment as a system error or automatically exclude every abandonment from measurement: first determine whether the user changed their mind, encountered an error, or waited too long.

## 2. Choose Which Journeys to Protect First

Start with a few journeys that have clear impact and clear ownership. For each journey, document:

- Affected users: shoppers, operations staff, or another system calling an API.
- Consequence of failure: unable to access the service, unable to confirm a transaction, or making decisions based on stale data.
- Frequency and timing: continuous, batched, or concentrated in a specific period.
- Observability of outcome: whether success, error, expiration signals, and step correlation exist.

Do not prioritize solely by traffic volume. A rarely used account-recovery journey can still be critical when users need to regain access. Conversely, a high-volume polling endpoint can overshadow a lower-volume order-confirmation journey.

For the "submit order and receive confirmation" journey, an initial map might look like:

```mermaid
flowchart LR
    A[User submits order] --> B[UI validates and sends request]
    B --> C[API receives]
    C --> D[Process and store order]
    D --> E[Return or update result]
    E --> F[User sees confirmation]
    D --> G[Send supplementary notification]
```

Before measuring, decide whether UI confirmation alone or also the supplementary notification marks the required completion. If email only supports later lookup, an email failure does not necessarily break the web confirmation journey. If the product promises to deliver a confirmation code by email for the user to continue, then email falls inside the boundary to protect. This boundary must follow product functionality, not which team owns the mail service.

## 3. Choose Quality Characteristics Matching the Outcome

A journey often needs more than one perspective, but there is no need to turn every metric into an SLO. Choose characteristics that can change how a user evaluates the outcome.

| Characteristic | Design Question | Example Journey SLI |
|---|---|---|
| Availability | Can the system deliver a valid result? | Order submissions with a valid conclusion divided by eligible submissions |
| Latency | Does the result arrive within an acceptable time? | Confirmations meeting the three-second limit divided by attempts under the chosen contract |
| Correctness | Does the result match the request and business data? | Exported files passing content validation divided by eligible export requests |
| Freshness | Has new data appeared in time for consumers? | Reads with data no older than two minutes divided by eligible reads |
| Durability | Can data confirmed as stored still be retrieved when needed? | Ratio of checked objects that remain retrievable and accurately verified within the defined scope |

Datadog groups SLI suggestions into request/response, storage, and pipeline services; correctness and freshness are especially relevant when usability depends on processed data. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

The examples in the table are starting points, not universal formulas. "Correct" needs a validation rule; "fresh" needs a reliable origin timestamp and data scope boundary; "stored" needs clarity on which step confirmed persistence. If no mechanism exists to evaluate correctness, document that as a measurement gap rather than substituting HTTP 200 and calling it correctness.

Traffic volume and resource utilization remain useful. Request counts show whether the denominator is large enough; queue depth, CPU, connection pools, and database latency help find root causes. However, an elevated CPU threshold does not by itself prove the journey failed. The relationship between resources and outcomes must be observed through data from the specific system.

## 4. Write a Measurement Contract Before Choosing Queries

A ratio is meaningful when readers know what one unit in the denominator represents. Eight questions can turn a journey name into a specification:

| Component | Decision Required |
|---|---|
| Scope | Which application, environment, access channel, and user group are counted? |
| Start | What signal shows an attempt started and is eligible? |
| End | What signal proves the result reached the right observation point? |
| Pass condition | What are the requirements for outcome, content, and time? |
| Fail condition | How are explicit errors, wrong results, and expirations classified? |
| Exclusions | Which cases fall outside the commitment, and for what specific reason? |
| Counting unit | One request, one logical attempt, one job, or one time interval? |
| Gaps | Which users or errors can the current mechanism not see? |

### One Attempt and Multiple Requests Are Two Different Units

Suppose the UI sends an action, the first request times out, and a library retries. The user finally receives a result after four seconds. You may observe two requests but only one user attempt.

- A per-request SLI reflects two network calls according to the request classification rule.
- A per-logical-attempt SLI reflects one final outcome, with duration measured from the initial start.
- The retry count is a signal explaining why the journey was slower or consumed more resources.

If the SLO protects user wait time, resetting the clock on retry loses the waiting that already occurred. If the SLO protects an API for integrators, measuring per request may be reasonable. The choice must be written in the contract, because both ratios can be arithmetically valid while answering two different questions.

To count by logical attempt, the system must identify attempts and deduplicate at the aggregation point. Correlation IDs can live in logs or investigation events. When emitting metrics, use stable groups such as journey name and outcome type; do not turn every attempt ID into a tag on a metric series.

### Expiration Is Also an Outcome That Must Be Recorded

If metrics are emitted only on successful responses, hung requests or crashed processes may never appear in the denominator. The ratio improves solely because the worst cases failed to emit a completion event.

One design option for the example is registering the attempt at the start point, then closing it exactly once when a result arrives, an error occurs, or the deadline is hit. There needs to be a mechanism to reconcile attempts that started but never closed; a success callback inside a single process does not solve the case where the process dies mid-flight. If a result arrives after the deadline, it may aid investigation or update business state, but it must not turn an expired attempt into an on-time attempt.

When computing over a time window, do not arbitrarily pair "starts in the window" with "completions in the window." An attempt that started before the window and finished inside it causes the two sets to mismatch. You can choose to count all outcomes classified at close time, or analyze a cohort of attempts started in the same interval and wait out the deadline. Whichever method you pick, specify the timing rule and measurement delay.

### Exclusions Must Be Based on the Meaning of the Commitment

Do not take an entire HTTP status range as the definition of "user error." Authentication failures from a broken token in a new release can return 4xx while still being a system incident. A request with bad input that is explained clearly and accurately may be fulfilling validation as designed.

For cancellations and abandonments, distinguish:

1. Users proactively withdrawing a request before the system is responsible for completing it.
2. Users leaving after waiting too long or hitting an error.
3. Insufficient signals to determine why it ended.

The third group is measurement uncertainty. It should not automatically be converted into success or excluded. The contract needs a consistent policy and a metric tracking unclassified attempts so the team knows how much actual activity the SLI covers.

## 5. Choose Numerator and Denominator to Answer the Right Question

For an event-based SLI, let:

```text
E = number of classified eligible attempts in the observed set
G = number of attempts meeting the good condition
B = number of attempts not meeting the good condition

E = G + B
SLI = G / E = G / (G + B)
```

One attempt cannot simultaneously belong to both G and B. At the same time, eligible attempts must have a path to one of the two groups under the measurement rules. Unclassified attempts must be tracked separately and handled per a published policy; they must not silently disappear from reports.

### Example: Same Data, Three Ways to Evaluate

Consider a set of 100,000 order-submission attempts that have reached a final outcome or passed the deadline. "Success" here means the system delivered a valid conclusion per contract; the fast threshold is three seconds. There are no pending attempts in this illustrative set.

| Final Outcome | Number of Attempts |
|---|---:|
| Successful within three seconds | 98,000 |
| Successful but over three seconds | 1,000 |
| Error, wrong outcome, or missed deadline | 1,000 |
| Total eligible | 100,000 |

From this come three ratios:

```text
Availability:
    99,000 / 100,000 = 99%

Fast, given success:
    98,000 / 99,000 ≈ 98.99%

Both successful and fast, across all eligible attempts:
    98,000 / 100,000 = 98%
```

The second ratio helps evaluate speed among successful attempts. It does not fully answer "how many user attempts were both successful and fast", because the 1,000 failures are excluded from the denominator. The third ratio answers that question directly. There is no rule forcing every latency SLI to use the same denominator; what matters is that the name, description, and calculation remain consistent.

Nor can you replace the ratio of attempts meeting the limit with average latency. Nine completions in one second and one taking 21 seconds average three seconds, yet only 90% met the three-second threshold. Percentiles help describe distributions; to count the ratio meeting a threshold, you need a mechanism to count observations on either side of the threshold, or classify events accordingly.

### Aggregating by Volume vs. Over Time

Suppose one minute has 10 attempts and 1 error; the next minute has 990 attempts and no errors. The good ratios of the two minutes are 90% and 100%.

```text
Average of two per-minute ratios:
    (90% + 100%) / 2 = 95%

Ratio over total attempts:
    (9 + 990) / (10 + 990) = 99.9%
```

If the contract measures by attempt, the value to use for the whole set is 99.9%. Averaging per-minute ratios gives equal weight to minutes with few users and minutes with many users. Conversely, if the contract intentionally evaluates whether each time interval passes or fails a condition, that is a time-based definition and must be named and calculated according to that definition.

## 6. Choose Observation Points and Document What Is Unseen

For the same journey, data from different locations can answer different questions:

| Measurement Point | Question It Can Answer | Limitation to Record in Specification |
|---|---|---|
| Metric at API or gateway | Did calls reaching this point return valid results quickly enough? | Cannot inherently know errors before the request arrived or whether the UI rendered the outcome |
| Business completion event | Did the command or job reach the right final state? | Needs correlation to start, handling of duplicates, and missing completions |
| RUM or client-side signals | Did users in the observed portion complete the action and see the result? | Depends on client instrumentation and ability to send telemetry |
| Synthetic test | Did the defined script succeed from test locations during scheduled runs? | Does not automatically represent all real-user devices, data, and paths |
| Detailed traces and logs | Which step was slow or failed, and what was the associated data? | Must understand collection scope before using found records as a denominator |

This table is a way to analyze measurement coverage. For example, you can pick the primary SLI on the client and use API metrics to break down causes; or start with an API SLI when end-of-journey measurement is not yet available, while naming it to reflect the "order submission at API" boundary.

Do not add denominators from RUM, API, and Synthetic into one combined total. One user action may appear in both RUM and API, while a Synthetic run is a scheduled check. They have different units, populations, and frequencies. Placing them side by side as complementary evidence is clearer than an aggregate ratio without consistent meaning.

## 7. Translating the Specification into Datadog Measurements

### Event-Based SLOs

A metric-based SLO fits when the contract counts passing and failing attempts. Datadog's current UI uses the **By Count** option, with good-events and bad-events queries; the SLI is good divided by good plus bad. Total-events queries still exist for legacy definitions, while creating a new definition with a total query uses the API. Therefore, read the exact field types shown rather than pasting a total formula into the bad box. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

Suppose the team designs a dedicated COUNT metric:

```text
learning.journey.attempts

env:prod
journey:submit_order
channel:web
result:fast_success | slow_success | failure
```

Each attempt increments only one outcome group, after final classification. The three `result` values are this example's convention; the application or aggregator must actually emit data following this convention. Datadog does not infer business state from metric names.

| SLI to Measure | Good Events | Bad Events |
|---|---|---|
| Has a valid conclusion | `fast_success` and `slow_success` | `failure` |
| Has a valid conclusion within three seconds | `fast_success` | `slow_success` and `failure` |
| Fast among successful attempts | `fast_success` | `slow_success` |

In the last row, failures are intentionally outside the indicator's population. The description must state that clearly, and there should be a separate availability SLI to see failures. In the first two rows, all three groups contribute to either good or bad.

Keep the same `env`, `journey`, `channel` filters and the same grouping across queries. If the numerator covers all of production while the bad part only covers one region, the calculation no longer describes the same population. Verify the actual tag names and values present in the metric before configuring.

Datadog requires queries of this kind to use COUNT, RATE, or percentile-enabled DISTRIBUTION metrics. With distributions, threshold queries can count values meeting a numeric condition, rather than using a p95 value directly as a good-event count. Verify the duration unit before setting the threshold. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

### Time-Based SLOs

If the question is "what fraction of time is the journey in a good state", a time-based SLO may be needed. A Time Slice SLO determines an interval's good status via a condition on a metric; a monitor-based SLO uses monitor status. Time Slice does not require an underlying monitor. These are two implementations distinct from counting every user attempt. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

For example, "percentage of minutes where the login script meets the defined condition" has a time denominator per configuration. It is not synonymous with "percentage of real login attempts that succeed." When choosing an SLO type, decide the commitment unit first, then select the corresponding UI representation.

### When Using RUM Operations or Journey Monitoring

RUM Operations provides operation count and operation duration metrics for building SLOs. They measure the instrumented operation lifecycle, so start, success, and failure still have to match the technical action to protect. Do not assume every step in a funnel already has a complete operation contract. [Operations Monitoring](https://docs.datadoghq.com/real_user_monitoring/operations_monitoring/)

When using Datadog's guided SLO formulas for RUM Operations, read the abandonment rules separately. Current guidance excludes abandonments from availability's bad events, whereas latency evaluates successful attempts and slow abandoned attempts under specific formulas. Thus, the name "latency SLO" does not guarantee the denominator matches the self-designed example in this lesson. Filters and the nanosecond unit of the duration metric must also follow that guidance. [Best Practices for Creating SLOs for RUM Operations](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-creating-slos-on-operations/)

If the organization uses Journey Monitoring, journey status can combine an SLO on a linked RUM operation with a Synthetic test suite uptime SLO. That composite status does not create a new success ratio over all user attempts. You still need to review the SLI and scope of each input. Product availability depends on the Datadog site and the organization's product entitlements. [Journey Status](https://docs.datadoghq.com/journey_monitoring/status/)

## 8. Grouping Data to See Real Impact

A global ratio can hide a small group that is completely broken. Suppose 99,000 attempts in region A all succeed, while 1,000 attempts in region B all fail. The overall ratio is 99%, yet region B users could not complete any action in the observed set.

Choose a few breakdown dimensions tied to how users use the service and how incidents are handled, such as:

- Environment, to separate production from testing activity.
- Journey or operation type, to avoid mixing search with order confirmation.
- Web/mobile channel, if deployment mechanisms and experiences differ.
- Serving region, if incidents often follow regional boundaries.

You do not need to create separate SLOs for every combination. You can start with a primary SLO and break down groups on a dashboard, then decide which groups need separate commitments. Low-volume groups need both count and ratio: one failure out of one attempt differs in impact scale from ten thousand failures out of ten thousand attempts, even though both have a 100% failure rate.

Keep tag value sets bounded and operationally meaningful. Putting `attempt_id` or order ID on a metric causes series cardinality to grow per attempt; keeping those in detailed signals to join logs and traces is more appropriate. For SLO metrics, the primary goal is counting by decision-making groups, not storing the identity of every event.

Also observe the health of the measurement itself:

```text
Recorded starts
Final classifications recorded
Pending attempts still within deadline
Attempts past deadline without classification
Duplicate results or results that cannot be linked to a start
```

These numbers are not by default the numerator/denominator of the SLO. They help detect instrumentation bugs. If attempt counts drop to zero while the product still has transactions, investigate the ingestion pipeline before concluding the service is completely stable. For a set with zero events, do not assign a 100% success rate just to fill an empty dashboard tile.

## 9. Complete Specification Template for a Journey

Below is an illustrative contract for "confirming order submission outcome on web." This block is a design document, not an Agent configuration file, API payload, or directly applicable SLO creation syntax.

```yaml
journey: submit_order
user: web_buyer
scope:
  env: prod
  channel: web
unit: logical_attempt
start: client_app_accepts_valid_submit_command
end: client_app_records_completion_of_conclusion_display
retry: same_attempt_does_not_restart_clock
fast_threshold_seconds: 3
classification_deadline_seconds: 30
valid_conclusion:
  - order_confirmed_with_consistent_state
  - business_rejection_with_contract_reason_code
result_classes:
  fast_success: valid_conclusion_within_3_seconds
  slow_success: valid_conclusion_after_3_seconds_not_exceeding_deadline
  failure: technical_error_or_wrong_conclusion_or_past_deadline
counting_time: final_classification_time
primary_sli: fast_success / (fast_success + slow_success + failure)
secondary_sli: (fast_success + slow_success) / all_classified_attempts
metric_dimensions:
  - env
  - journey
  - channel
  - serving_region
owner: team_owning_order_journey
```

Several decisions should accompany the block above:

**Responsibility boundaries.** The specification starts when the client app receives a valid submit command and ends when it records updating the conclusion in the UI. If metrics are only implemented at the API, the measurement does not reach this boundary; label it as an API proxy SLI or add client-side signals. Nor does a UI update event prove the user read or understood the message.

**Business rejections.** The set of valid conclusion codes must be agreed upon. Putting a system error into the business rejection list just to raise the SLI distorts the question being measured. Whether orders are accepted from a business standpoint should be tracked separately if conversion analysis is needed.

**Attempt closure policy.** Each attempt needs exactly one final classification. An event arriving late after the deadline must not add a success count for the same attempt. The counting component must handle retries of the telemetry delivery path itself, because re-sent records can also cause double counting.

**Observation gaps.** Errors may still occur before SDK initialization, network loss may prevent sending events, or a UI branch may omit an end event. Document how each gap is detected instead of claiming all attempts are covered simply because a metric exists.

**Investigation evidence.** Metrics show which group degraded; logs, traces, and detailed events help explain why. Signals should carry appropriate correlation keys so operators can go from an affected time range and group to representative attempts. There is no need to make every correlation key an SLO dimension.

## 10. Tying Thresholds and Targets to User Needs

The "three-second" threshold classifies an attempt as fast or slow. The "99.5% over a window" target evaluates what fraction of the observed set must pass. These are two distinct decisions:

```text
Good condition per attempt:
    Valid conclusion within at most 3 seconds.

Target over observed set:
    At least 99.5% of eligible attempts meet the good condition.
```

Both numbers above are illustrative. When choosing real values, discuss acceptable wait times with product owners, inspect measured distributions, and determine the consequences of exceeding the limit. A threshold relaxed just enough to keep the dashboard green while users still retry repeatedly defeats the purpose of an SLO.

The error budget also carries the unit of the chosen SLI. Over a fixed set of 100,000 attempts, a 99.5% target allows 500 non-good attempts. If the primary SLI in the example is 98%, non-good attempts equal 2,000; that comparison uses events, not minutes of downtime. To speak in terms of a time budget, you need a corresponding time-based SLI definition. When reporting an SLO over a rolling window, let the tool recalculate over the data actually in the window rather than keeping the denominator from a fixed example.

The SLO name should provide enough clarity for others to read it accurately: "Production web: confirm valid order submission within 3s" is clearer than "Checkout health." The description adds the counting unit, exclusions, owner, and links to evidence. Do not cram every contract detail into the name.

## 11. Workflow for Applying to a New Journey

**Step 1 — Write one sentence about the outcome.** Pick one journey, specifying the user and the outcome. Turn "job ran" into "requester obtains accurate report before the deadline"; turn "returns 200" into "UI receives a valid conclusion."

**Step 2 — Draw boundaries and end branches.** Record the start point, end point, errors, timeouts, and cancellations. For asynchronous jobs, separate "accepted" from "completed." An HTTP 202 confirming acceptance does not prove the report is ready to download.

**Step 3 — Lock in the unit and classification.** Decide whether to count requests or logical attempts, what good and bad mean, and whether retries share the same clock. Take concrete cases such as fast success, slow success, timeout, and wrong-outcome error and trace which bucket each increments. If two people classify differently, the contract is missing a decision.

**Step 4 — Choose the measurement source.** Check that the metric has the right type, tags, and units; check whether the measurement point covers the written boundary. If deriving metrics from logs or traces, know what data enters the counting source, what remains solely for investigation, and how missing telemetry is detected.

**Step 5 — Reconcile counts before using them for decisions.** Within permitted scope on a real system, use attempts with known outcomes to verify the recording pipeline. A successful attempt must not increment twice due to retries; an expired attempt must be classified per policy. Also inspect starts, closes, and unclassified counts to spot coverage discrepancies.

**Step 6 — Create the SLO and corresponding investigation path.** Choose event-based or time-based, set the target and window once the SLI definition is clear. Prepare a dashboard showing the SLI, volume, key groups, and ingestion quality signals. From a point of degradation, an operator must be able to navigate to relevant logs or traces to explain what happened.

**Step 7 — Review when the journey changes.** Adding an authentication step, switching to async processing, changing retry policies, or altering the end point can all change what the SLI means. Record the version and effective time of definition changes so before-and-after comparisons do not mistake a measurement change for a reliability improvement.

The output of this workflow is a contract that product, operations, and engineering teams can all read: what outcome is protected, who is in the denominator, how each case is counted, where the data lives, and who acts when the indicator degrades. Once that contract is clear, Datadog can display a ratio tied directly to operational decisions and the experience to protect.
