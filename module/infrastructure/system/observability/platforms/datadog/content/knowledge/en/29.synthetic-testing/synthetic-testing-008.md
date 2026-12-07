# Schedules, retries, and alert trigger conditions

A failed Synthetic run is not enough by itself to conclude on-call must be paged immediately. The run may be retried, only one location may be failing, or the duration threshold may not yet be met. Conversely, an infrequent test can miss brief outages even if the dashboard shows no failures.

In Datadog, schedule configuration controls when sampling occurs; retries re-check a failure; alert conditions determine when the monitor changes state; notifications determine what information goes to whom. Proper design considers this entire chain alongside the service's incident detection goals.

## 1. Separate layers before tuning parameters

```mermaid
flowchart LR
    S[Schedule and active window] --> R[Execute test at locations]
    R --> A[Assertions and attempt result]
    A --> F[Fast retries if configured]
    F --> L[Location results and statuses]
    L --> M[Evaluate duration and location rules]
    M --> N[Alert, recovery, and notification]
```

A Synthetic test has an associated monitor created from the test configuration. Alert conditions and notification content should be managed in that context; you do not need a separate metric monitor just for basic test alerting. [Synthetic monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/).

| Concept | Question to answer |
|---|---|
| Assertion | What makes an attempt pass or fail? |
| Frequency | How often do we get a sampling opportunity? |
| Schedule window | During which hours/days is the test allowed to run? |
| Timeout | How long can an attempt or step wait at most before failing? |
| Fast retry | After a failure, should it re-check before finalizing evaluation? |
| Minimum failure duration | How long must the failure condition persist per rule before alerting? |
| Location condition | What scope of failing locations is required? |
| Renotification | If the issue persists, how should reminders be sent? |

Write the expected result first. A `/health` endpoint always returning 200 while checkout is broken keeps the test green if assertions do not measure the target functionality. Speeding up the schedule cannot fix an improperly scoped assertion.

## 2. Start from detection and response goals

Every test should state a goal such as:

```text
Observed flow: sandbox checkout
Impact to detect: users do not receive checkout confirmation
Scope: selected environment and location group
Desired detection time: defined by service team
Acceptable noise: should brief network blips wake on-call?
Owner and response channel: team responsible for the flow
Side effects: sandbox data and cleanup
```

Numbers in this article are design examples, not universal defaults for every application. A high-impact flow needing after-hours response will have a different policy from an internal reporting check during business hours.

Three trade-offs must be stated clearly:

- Running more frequently provides more detection opportunities but creates more runs, test load, and data.
- Retrying or waiting for persistent failures reduces some transient alerts but can delay notifications or mask a class of brief errors.
- Requiring many locations to fail reduces single-point noise but misses outages affecting only one region.

Do not use "reduce page count" as the sole objective. If a policy makes real errors vanish from reports while users still experience issues, preserve visibility into initial failures and re-evaluate goals.

## 3. Schedule is a sampling opportunity

Synthetic tests can run on a schedule, on-demand, or in CI/CD. For scheduled monitoring, frequency sets the sampling cadence; advanced scheduling can restrict that cadence to specific timeframes and timezones. [HTTP test execution modes](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#specify-test-frequency), [Synthetic scheduling fields](https://docs.datadoghq.com/api/latest/synthetics/get-a-test-configuration/).

Examples:

| Test | Illustrative schedule | Operational question |
|---|---|---|
| Core API | Every minute, 24/7 | Is availability lost on the checked path? |
| Browser checkout | Every 5 minutes, 24/7 | Does the sandbox journey still meet contract? |
| Internal reporting | During defined service hours | Is the flow usable during supported hours? |

Supported cadences also depend on test type and product configuration. Choose values from current UI/schemas; do not assume every test type shares the same frequency limits.

### Gaps between two runs

Suppose a test runs at 10:00 and 10:05. If an incident occurs only from 10:01 to 10:02, both runs can pass. That result only says the measured samples met the contract, not that every real user request during those 5 minutes succeeded.

With an even schedule and healthy runner cadence, an ongoing incident may still wait nearly one cycle before the next measurement opportunity. If workers are overloaded or the test is outside its active window, waiting can be longer. Do not turn "5-minute frequency" into a promise that "notifications always arrive within 5 minutes."

One way to break down total latency is:

```text
Time to notification ≈
  wait for a run with a detection opportunity
  + time for attempt/retries to complete
  + time to satisfy alert rule
  + result processing and notification delivery
```

This is a reasoning model for policy design, not a Datadog execution SLA. Components are subject to evaluation schedules, timestamps, and actual data conditions.

### Timezones and off-schedule periods

If a flow is monitored only during business hours, record an explicit timezone, such as `Asia/Ho_Chi_Minh`, alongside days/hours. Where regions observe daylight saving time, check timezone impacts on schedules; a clock displayed on a laptop is not automatically the clock used by the test.

No new results outside active windows are by design, not evidence that the flow is healthy. If the product serves 24/7 while the test only runs during office hours, document the unobserved gap and who holds responsibility after hours.

## 4. Retries re-check failures; they do not alter the contract

Fast retry re-runs a test after a failed attempt before finalizing the result used for overall test evaluation. Documentation notes that the final retry result feeds into total group evaluation; earlier attempts can still appear for investigation. [How retries affect monitor status](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/).

Count accurately:

```text
retry count = 0 → up to 1 attempt (initial run only)
retry count = 1 → up to 2 attempts (initial run plus one retry)
retry count = 2 → up to 3 attempts (initial run plus two retries)
```

Retries do not necessarily run to the maximum count once a retry passes. When reading run history, distinguish the initial attempt, fast retries, and the next scheduled run instead of treating every row as an independent cycle.

### Time units must be checked

In the Synthetic API, `tick_every` uses seconds, whereas `retry.interval` uses milliseconds. Monitor settings for `min_failure_duration` and renotification have their own units. Never enter the same number across fields assuming identical meanings. [Synthetic retry schema](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

A retry interval of 5,000 ms is 5 seconds. It does not mean the test is scheduled every 5 seconds, nor is it the request timeout.

### Distinguish three waiting layers

| Layer | Example | What to review when tuning |
|---|---|---|
| Step/attempt wait | Waiting for element or response up to timeout | Actual app state and attempt duration |
| Test-wide fast retry | Re-running flow on failure | Transient noise, side effects, and evaluation delay |
| Next scheduled run | Next measurement per frequency | Time coverage and resource load |

For browser tests, step element-wait timeouts or optional-step behavior are not equivalent to test-wide fast retries. A step waiting a long time can delay the failed result before retries even begin. [Browser step advanced options](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

If a test fails due to a mistargeted selector, adding retries just repeats the same error. If an account expired, retries do not fix credentials either. Only apply retries after the contract and execution conditions are sound.

## 5. Combine failure persistence with location scope

Two fields to distinguish in monitor configuration:

| Field | Meaning |
|---|---|
| `min_failure_duration` | Minimum duration of failure before alerting, in seconds |
| `min_location_failed` | Minimum number of locations simultaneously in failure state within the evaluation window |

These are duration and scope conditions, not a counter of failed rows. [Synthetic monitor API options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#synthetic-test-monitor-options).

For UI rules like failing for `X` minutes from any `n` of `N` locations, consider both error state over the window and location concurrency. Two failures at separate non-overlapping times do not prove two locations are failing simultaneously. [HTTP test alerting rule](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#alerting-rule).

Example test with three locations A, B, C:

| Choice | Design intent | Trade-off to accept |
|---|---|---|
| Any 1 of 3 | Care about outages in any monitored region | An issue at one measurement point can trigger the policy |
| Any 2 of 3 | Require broader scope evidence | Region-A-only errors may not satisfy global condition |
| All 3 | Alert only when scope covers all locations | One healthy region can keep the rule untriggered |

These rows describe scope-selection intent; the duration rule must still be evaluated alongside it. Do not treat a snapshot of a single screen as enough to reconstruct the full evaluation window.

### Location count does not guarantee independence

Two private workers serving the same location ID do not become two locations when counting `n`. Two differently named locations sharing a proxy, DNS, or failure domain can also suffer a single common cause.

If the goal is alerting specifically on an office network, do not let a single office location get drowned out by a policy requiring multiple managed regions to fail simultaneously. When scopes have different owners and impacts, split tests/monitors so each policy stays clear.

### Minimum duration is not consecutive failed runs

Suppose a test runs every 10 minutes with a 3-minute minimum failure duration. A failing state held while awaiting the next sample can satisfy the duration condition before the next scheduled run; never infer the system must observe three failed runs.

Alerting documentation includes examples showing alerts can trigger between two scheduled runs. To require additional confirmation checks, design appropriate frequency/retries and verify the timeline rather than raising minimum duration and assuming you required more failure counts. [Frequency and minimum duration](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-frequency-and-minimum-duration).

## 6. Read timelines with retries before estimating alert time

Documentation notes that the minimum-duration timer starts after the final fast retry failure when retries are enabled. Therefore, counting from the initial attempt failure usually produces overly optimistic (too early) alert estimates. [Fast retries and alert timing](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#fast-retries).

The model below uses one location to remove multi-region aggregation factors:

| Logical milestone | Event | Interpretation |
|---|---|---|
| `t0` | First scheduled attempt fails | Retries may still be running; do not assume alerted |
| `t1` | Final retry attempt fails | Final failure enters further evaluation |
| After `t1`, before `X` elapses | Minimum-duration rule not yet met | Test has failures, yet monitor may remain non-Alert |
| Once failure persistence reaches `X` | Other conditions still met | Monitor qualifies to transition to Alert on evaluation |
| Later | Failure rule no longer met | May recover per monitor state |

This table is a logical diagram, not an exact log of a live run. When investigating, separate scheduled time, start time, finish time, and when the result becomes ready for evaluation. Retry docs note the final-result timestamp aligns with the retry, not always the original scheduled timestamp. [Retry timestamps](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/#timestamps).

### Brief failures can disappear from aggregated outcomes

Suppose the first attempt fails and the retry passes. The outcome used for overall test evaluation may no longer show a final failure for that cycle. This may fit a noise-reduction goal, yet the initial failure remains valuable diagnostic data if users also hit brief glitches.

Keep two questions separate:

1. Should the policy page on-call for this class of error?
2. Should the team store and track the frequency of this error class?

The answers can differ. Use run history and application signals to assess intermittent issues instead of looking solely at notification counts.

### Avoid retries overlapping the next schedule unawares

If a test runs every minute while each attempt can take one minute plus long retry intervals, execution chains can overlap. That makes tying retries back to original runs difficult and spikes load, especially for browser journeys or low-capacity private workers.

Calculate a rough design upper bound:

```text
Worst-case retry chain length ≈
  sum of attempt runtimes
  + sum of wait intervals between retries
```

Compare against frequency and real bursts. This is not a scheduler simulator; it catches obviously incompatible configurations before rollout.

## 7. Run result, monitor state, and notification are three separate pieces of evidence

An investigation table should record all three layers:

```text
Attempt/run: pass or fail, assertion error, and metadata
Monitor: state and transition timestamp
Notification: routing, sent/received time, and channel
```

No chat message does not prove the test did not fail. The monitor may not have met the rule, may be muted, may lack recipients, or may have had no new state transition to trigger a message.

### Run type affects alert evaluation

Per current guidance:

| Run type | Evaluated for monitor alerting? |
|---|---|
| Scheduled | Yes |
| CI/CD-triggered | No |
| Manual while test is unpaused | Possibly, if it causes a state change |
| Manual while test is paused | No |

Verify run type before using a manual or CI run to prove scheduled monitor notifications were tested. [Run types evaluated for alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-runs-that-generate-alerts).

### Recovery reflects the monitor rule

Recovery does not require all historical failed rows to vanish or all locations to pass. It reflects that the alert condition is no longer satisfied in the corresponding evaluation. Therefore, inspect the timeline and policy when seeing a monitor recover while the results table still shows failures. [Alert and recovery behavior](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#alert-and-recovery-behavior).

In reports, separate run pass rate from monitor uptime. Browser results show global uptime based on alert conditions and location uptime affected by post-retry outcomes; dividing passing rows by total rows will not reproduce all those graphs. [Browser result uptime](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#test-activity).

### Missing data requires its own investigation branch

`NO DATA` is not a target response code. First verify whether the test is live, inside its schedule window, and has recent results; next check the execution venue and telemetry submission path.

For private locations, use worker health, `synthetics.pl.time_to_poll`, slots, and awaiting tests to detect execution delays. Monitoring runner health catches measurement-system problems before mislabeling them as application downtime. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/), [Private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

## 8. Active schedules, pausing, and downtime have different effects

During maintenance, decide clearly whether to halt measurements or merely silence notifications.

| Mechanism | Intended use | Side effect to document |
|---|---|---|
| Advanced scheduling | Run only during defined time windows | Intentional sampling gaps by design |
| Pause test | Stop scheduled test executions | No new scheduled results while paused |
| Monitor downtime/mute | Silence notifications for scope | Measurements may continue and record results |
| Synthetic Monitoring Scheduled Downtime | Temporarily halt test execution for maintenance | Reduces runs during pause, creating measurement gap |

Datadog distinguishes Synthetic Scheduled Downtime from monitor-level downtime: the Synthetics-specific feature halts test execution, whereas monitor downtime only mutes alerts. Pick the right feature and test scope when scheduling maintenance. [Synthetic Scheduled Downtime](https://docs.datadoghq.com/synthetics/platform/downtime/).

If you want to keep app evidence during deploys without expected paging, muting notifications may fit. If test journeys create disallowed side effects during maintenance, halting execution may be needed. Decide based on system goals rather than just the word "downtime" on a button.

Record start/end times, timezone, owner, and how to confirm tests resumed. A test forgotten in a paused state leaves a long blind spot while operations assumes it is still monitored.

Never pause or mute to inflate uptime figures without documenting time scope. Outside measured intervals, you cannot infer the app served all users well.

## 9. Illustrative configuration and unit verification

The fragment below shows part of a Synthetic test's `options`, not a complete test creation payload:

```json
{
  "options": {
    "tick_every": 60,
    "retry": {
      "count": 1,
      "interval": 5000
    },
    "min_failure_duration": 120,
    "min_location_failed": 1,
    "monitor_options": {
      "renotify_interval": 15,
      "renotify_occurrences": 2
    }
  }
}
```

Translate into a table before applying:

| Value | Interpretation |
|---|---|
| `tick_every: 60` | One-minute cadence within the test's active window |
| `retry.count: 1` | At most one retry beyond initial attempt |
| `retry.interval: 5000` | 5-second retry interval |
| `min_failure_duration: 120` | 120-second failure persistence condition |
| `min_location_failed: 1` | Minimum one failing location per rule |
| `renotify_interval: 15` | Remind every 15 minutes if renotify condition applies |
| `renotify_occurrences: 2` | Cap on configured renotifications |

Verify schemas and supported values for your test type. `min_failure_duration` is in seconds; renotify interval in Synthetic monitor options is in minutes. [Monitor duration options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#synthetic-test-monitor-options), [Synthetic monitor options schema](https://docs.datadoghq.com/api/latest/synthetics/get-a-browser-test/).

Do not assume this fragment can be sent directly to create a test: targets, assertions, locations, and other required fields are missing. When managing via code, read back the live config after changes to confirm which policy the test runs; never treat a sample file as proof of successful application.

## 10. Notifications and renotifications need clear owners

A useful alert tells recipients which contract failed, in which environment/scope, and where to start investigating. Name monitors by journey and impact, and keep tags like `env`, `service`, `team`, `journey` consistent to locate the right test on call.

Example notification text for lab checkout:

```text
Sandbox checkout is failing configured monitoring conditions.
Open the relevant run and check the first failing assertion and location.
Review failed/slow resources and backend traces if available.
Owner: storefront team.
Runbook: internal link for checkout flow.
```

This is proposed content, lacking notification handles yet. Pick configured recipients/integrations on the monitor and test real routing; writing an owner's name in text does not notify that owner.

You can use conditional variables to tailor messages for alert, recovery, or renotify, such as:

```text
{{#is_alert}}
Journey is failing contract. Inspect run and location scope.
{{/is_alert}}

{{#is_recovery}}
Alert rule is no longer met. Check recent results and recovered scope.
{{/is_recovery}}

{{#is_renotify}}
Issue remains in reminder state. Update investigation progress.
{{/is_renotify}}
```

Preview branches against current configuration and maintain consistent routing for alert/recovery, especially with paging integrations. This template illustrates content only; it does not replace setting recipients. [Synthetic monitor notifications](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/#tailor-monitor-notifications), [HTTP monitor message conditions](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#configure-the-test-monitor).

### Renotify does not re-run the test

Renotification reminds that the monitor remains in the chosen state after the configured interval. It is not a fast retry and adds no test sampling opportunities. You can cap reminder counts to fit escalation, then verify what recipients actually see. [Monitor renotification](https://docs.datadoghq.com/monitors/notify/#renotify).

A sample policy might page on-call on Alert and remind after 15 minutes if unresolved. Intervals must match response workflows; never pick an interval shorter than the team can act on just to increase alert volume.

Synthetic tests do not renotify by default per troubleshooting guides. If you add handles after a monitor has already transitioned state, the old transition's notification is not sent retroactively; verify on the next transition or suitable notification check. [Missing notifications](https://docs.datadoghq.com/synthetics/troubleshooting/#missing-notifications).

With template variables adding test/run/step metadata, pick fields for the right test type and avoid placing secrets or sensitive extracted payloads into messages. A failed assertion may include an actual value many recipients should not view.

## 11. Frequency and retries impact load, cost, and data

Estimate attempts before enabling large matrices. For a browser test running every 5 minutes across 3 locations and 2 browser/device combinations:

```text
Daily schedule = 24 × 60 / 5 = 288
Baseline attempts ≈ 288 × 3 × 2 = 1,728 per day
```

Allowing one retry where every initial attempt fails raises the example ceiling to roughly 3,456 attempts. Actuals depend on active windows, execution health, attempts passing before exhausting retries, manual/CI runs, and test structure.

This is an execution demand model, not a billing calculator. Check Synthetic usage/plans and your runner, network, and infrastructure costs when picking policies.

### System outages can spike workload at the worst moment

When the backend fails, many tests fail simultaneously and exhaust all retries. If private workers already run near slot capacity, increased load can delay polling, run tests late, and widen blind spots. Plan capacity for failure scenarios, not just fast happy-path baselines.

Monitor worker slots, awaiting tests, time-to-poll, CPU/memory, and actual durations. Raising concurrency without adequate resources can cause browsers to thrash for compute without shortening detection time.

### Retries can repeat side effects

A journey placing test orders, sending emails, or mutating data may succeed on the backend yet fail a UI check. A full-test retry then triggers a second transaction.

Design lab data to tolerate repeats and parallel runs:

- Test accounts and data have clear scopes isolated from real users.
- App-supported correlation/idempotency is used per exact contract.
- One run's cleanup does not delete another run's data.
- Stale data gets swept when tests halt before teardown.

Do not resolve alerts by retrying real actions that must not repeat. If side effects cannot be controlled, narrow the journey scope or provision a proper sandbox before enabling frequent schedules.

## 12. Isolate when alert behavior differs from expectations

| Symptom | Check first |
|---|---|
| Failed run exists but no Alert | Final retry, minimum duration, location rule, run type, and test state |
| Alert arrives later than expected | When error started vs schedule, attempt/step timeouts, retries, and evaluation |
| Single region fails without Alert | Does policy require multiple locations; does that region need its own test? |
| Many failed rows yet monitor does not trigger | Are rows from one retry chain or disjoint locations/timestamps? |
| Monitor recovered while failures still appear | Current global rule, timeframe, and historical rows viewed |
| Test stays green while users report brief glitches | Sampling interval, final retry result, and contract scope |
| Monitor Alerts with no message | Recipients, mute/downtime, transition, integration channel, and renotify |
| No new results | Live/paused, schedule/timezone, worker health, and result ingestion lag |
| Results hard to compare after config edits | Test version, edit timestamp, matrix, and test data |

A layered investigation workflow:

1. Select the test and timeframe, noting the active test version.
2. Read actual frequency, schedule window, retries, and alert conditions.
3. Identify initial/retry attempt chains, locations, and relevant run types.
4. Align monitor timeline with final-result timestamps.
5. Check notification routing and mute/renotify state independently of run results.
6. If the execution venue has issues, inspect runner health/capacity before editing app thresholds.

For browser tests, screenshots, resources, and errors clarify whether assertions failed due to UI/state or network. With APM integration, the linked request trace helps investigate the backend. A backend error proven by trace does not mean notification policy is properly configured; both need separate evidence.

Do not raise timeouts, retry counts, and minimum duration all at once. Adjust one factor with rationale, record timestamp/version, and observe impact; otherwise, it becomes hard to tell which setting masked or delayed failures.

## 13. Lab practice to verify policies

Use an authorized sandbox endpoint or journey, dummy credentials, and a lab notification channel. Never induce errors on services serving real users.

### A. Lock contract and baseline

For example, a lab API with stable expected status/body; a lab browser test with checkout outcome assertions. Start with one location to read timelines easily, then add locations later.

Record frequency, timeout, retry count/interval, minimum duration, and location rule. Use a supported set of values—such as the 1-minute, 1-retry, 5-second retry interval, and 120-second failure persistence fragment above—if appropriate for the lab.

Run a positive control to confirm the test passes when the contract holds. Record result ID and test version; if using manual runs, state clearly whether it verifies assertions only or also alert behavior per run type.

### B. Induce a controlled failure

A simple approach in an isolated lab test is setting an expected value to an intentionally wrong one. The app keeps working properly, while assertion failures verify monitor evaluation. Note explicitly that this is a test-config failure, not a real incident.

To verify scheduled alerts, the test needs scheduled runs inside an active window with lab policy and notifications ready. Observe initial attempt, final retry, and monitor timeline; never treat a manual run on a paused test as an equivalent check.

If the environment supports isolated API/latency fault simulation for lab accounts, you can also exercise that scenario to follow traces. Never generate load or modify shared systems outside lab scope just to turn monitors red.

### C. Compare brief and persistent failures

| Scenario to verify | What to record |
|---|---|
| First attempt fails, retry passes | Attempt chain and final result used |
| All attempts fail but duration rule not yet met | Monitor state during wait window |
| Failure continues and satisfies all rules | Alert transition and lab notification |
| Restore expected value/lab app | Recovery per rule and fresh results |
| One location fails, others pass | Behavior of chosen location rule |

Never mark a scenario observed solely because the configuration permits it. If the lab cannot simulate transient failures or lacks extra locations, note the evidence gap and defer that scenario to later verification.

### D. Verify maintenance and monitoring restoration

On an isolated lab test, compare monitor mute against your chosen execution-halting mechanism. Record presence/absence of scheduled results during the window, notifications, and when measurement resumes.

When finished, restore expected values, schedules, and desired states; clean up test data. Never leave intentionally wrong settings or temporary pauses behind after the lab.

### E. Save an evidence record

```text
Test / environment / owner:
Contract and assertions:
Test version / timeframe / timezone:
Locations and browser/device matrix:
Frequency, windows, and paused/live state:
Timeout / retry count / retry interval and units:
Minimum failure duration / location rule:
Initial attempt and final result IDs:
Observed alert/recovery transitions:
Notification recipients and delivery evidence:
Related mute/downtime/renotify settings:
Unverified scenarios and reasons:
Final state after cleanup:
```

## 14. Revisit policies when goals or workloads shift

A policy that made sense at launch may no longer fit after journeys lengthen, locations expand, or workloads move to different private workers. Revisit when alerts lag, brief errors are masked, retries climb, notifications miss owners, or scheduled results show gaps.

Keep decisions explainable: which contract the test measures, when it samples, which failures require action, and who acts. Combine Synthetic run history with RUM, logs, metrics, and traces to evaluate what is happening rather than tuning knobs just to cut alert counts.

This practice succeeds when learners separate each timing layer, predict directional impacts of changing frequency/retries/location rules, and use real timelines to explain why an alert did or did not fire. That evidence-backed explainability keeps alert policies reliable for operations while controlling collection load.
