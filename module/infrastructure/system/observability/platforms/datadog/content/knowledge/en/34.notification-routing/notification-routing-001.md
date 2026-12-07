# Designing Notifications with Impact, Evidence, and Next Steps

A monitor that detects the right condition yet sends a message saying "CPU high, check now" still leaves the on-call engineer to rediscover most of the context. They need to know which resource, which scope, what the data is saying, what the potential impact is, and which evidence to open first.

Good notifications shorten the path from "an alert fired" to "someone understands and is working on the right thing." In Datadog, the content can combine the monitor name, data variables, state-based conditions, and investigation links. The design should keep three parts clear: impact, evidence, and next steps.

This lesson guides writing notifications usable during on-call shifts, along with a template for an API HTTP 5xx spike. The example is purely content and design to be adapted; it does not create a monitor, change routing, or send messages to a real channel.

After this lesson, you will be able to:

- Write a title that states the condition and scope.
- Distinguish observed impact from impact that is still a hypothesis.
- Include the value, unit, window, and group in the evidence section.
- Choose a few purposeful first investigation steps.
- Use variables and conditional blocks so content fits the state.
- Create links that preserve the right context and timeframe.
- Verify notifications on the receiving channel and maintain the content alongside the monitor configuration.

## 1. Notifications Are an Operational Interface

Recipients often read notifications under time pressure. They may not be the monitor author, may not recall the service architecture, and may be viewing on a phone.

In the first few lines, they need to answer:

| Question | Information the notification should provide |
| --- | --- |
| What is being detected? | State, condition, or symptom |
| Where? | Specific service, environment, and group |
| What might be affected? | Related feature, users, or operational capacity |
| What is the evidence? | Evaluated value, threshold, unit, time window |
| What to do first? | A few ordered verification steps |
| Who is responsible? | Team or role taking ownership |
| Where to open? | Appropriate monitor, dashboard, Explorer, and runbook |

Not every notification needs the same number of lines. A user-impacting alert may need to describe the feature; a critical NO DATA alert needs to explain what observability is being lost.

Datadog uses the Monitor Name as the title and the Monitor Message as the body. Documentation recommends a name that reflects the signal and resource so recipients grasp the context quickly. [Notification Message Best Practices](https://docs.datadoghq.com/monitors/guide/notification-message-best-practices/)

## 2. From a Vague Notification to an Actionable One

### 2.1. An under-informative example

```text
API error high!!!
Check service.
```

The recipient does not yet know:

- Which API and which environment.
- Which group is failing.
- Whether "error" means HTTP 5xx, business errors, or error logs.
- Which rate, count, or unit was exceeded.
- The relevant time window.
- Whether users are affected or only a test environment.
- Which page to open to get started.

### 2.2. A structured example

```text
ALERT — invoice-api in prod, region ap-southeast-1

Impact:
HTTP 5xx requests are occurring in the invoice creation or lookup flow.
Need to confirm the affected endpoints and request volume.

Evidence:
The 5xx request rate for the evaluated group is 4.2% over a 5-minute window,
above the 2% threshold. Root cause is not yet determined.

First steps:
1. Open the monitor for the right region to confirm traffic and start time.
2. Inspect error traces/logs in the same scope to find the endpoint and error group.
3. Cross-check deployments or dependencies based on the evidence gathered.

Owning team: Billing Platform.
Links: Monitor | Dashboard | Error traces | HTTP 5xx Runbook.
```

The numbers and names in the example are hypothetical. The template shows how to separate facts from unproven conclusions.

### 2.3. A notification does not need to explain the entire architecture

The initial content only needs to point in the right direction. The full list of dependencies, detailed remediation commands, and rare branches belong in the runbook.

An overly long notification can push critical facts below the fold. When forced to choose, prioritize scope, impact, evidence, and first steps.

## 3. Writing Impact According to Level of Certainty

### 3.1. Distinguish facts from hypotheses

| Information type | Example |
| --- | --- |
| Observed | HTTP 5xx rate of `invoice-api` exceeded the threshold |
| Possible impact | A portion of invoice creation or lookup operations may fail |
| Needs confirmation | Affected endpoints, request volume, and customer segments |
| Cause hypothesis | Dependency failure, application change, or resource limit |
| Unknown | Root cause and final blast radius |

If a monitor only measures CPU, do not state with certainty "Customers cannot check out." Write "High CPU may increase processing time; check latency and errors to confirm impact."

If a monitor is based on a failed Synthetic journey, the notification should state which test journey failed from which location, then ask to confirm real user impact. It does not yet represent all users across all regions.

### 3.2. Name the related functionality

"Impact: service degraded" is usually too generic. Phrase it more specifically:

- Invoice creation requests may return 5xx.
- Reports may finish late because the oldest job has been waiting a long time.
- Users on the new version may encounter errors at the confirmation step.
- Database observability is missing data.
- Volume is at risk of hitting the reserve threshold within the forecast horizon.

Choose the level of description supported by the signal. Do not add affected customer counts or revenue numbers if the monitor does not provide that evidence.

### 3.3. Impact is the reason to act

A good impact statement helps recipients understand why the alert needs prioritization. It also helps distinguish levels:

| Condition type | Impact to clarify |
| --- | --- |
| Active request errors | Which feature has failing requests and in what scope |
| Early resource warning | Risk and lead time available to act |
| Missing data | What verification capability is currently lost |
| Recovery | Monitor rule has recovered; what else needs verification |

Do not use the same impact statement for ALERT and NO DATA when the two states have different meanings.

## 4. Evidence Must Be Sufficient to Verify

### 4.1. Minimum information set

An evidence section should include:

```text
Metric / signal:
Evaluated value:
Threshold and operator:
Unit:
Window or time condition:
Scope:
Group:
Relevant timestamps:
```

Example:

```text
Metric / signal: rate of completed HTTP requests with status 5xx.
Value: 4.2%.
Condition: > 2%.
Window: 5 minutes.
Scope: prod / invoice-api.
Group: region ap-southeast-1.
```

The latest point on a chart line is not always the value the monitor evaluates. The content should say "evaluated value" or describe the appropriate calculation, rather than calling every number an "instantaneous value."

### 4.2. Units are part of the meaning

The following pairs easily cause confusion:

| Displayed | What to check |
| --- | --- |
| 0.02 and 2% | Does the formula multiply by 100? |
| 0.5 s and 500 ms | Are the threshold and value on the same scale? |
| 20 GB and 20 GiB | Does conversion use 1,000 or 1,024? |
| 10 errors and 10 errors/min | Count or rate? |
| 95 and p95 | Value or percentile name? |

Do not append a `%` symbol to `{{value}}` just to make the message look nice. It must match the query output. A formula producing a ratio from 0 to 1 requires different phrasing than a formula already multiplied by 100.

### 4.3. Observed scope must be visible

In a multi alert monitor, recipients must know which group triggered. It could be a region, host, queue, database instance, or client/server pair.

A title with only the service and a body without the group forces recipients to open the monitor to identify the target to investigate. Put the stable group in the title or the first few lines.

### 4.4. Do not turn a single number into a certain story

If only the error rate is known, do not infer the number of failed requests without the corresponding total request count. If you know the number of error logs, do not call that the number of affected users.

For example, 100 error events could come from a few retried requests or many errors within the same session. Name the quantity accurately according to the query and use supplementary evidence to assess impact.

## 5. Next Steps: Few, Purposeful, and Branched

### 5.1. Each step should resolve an unknown

Instead of:

```text
1. Check logs.
2. Check dashboard.
3. Fix issue.
```

Write:

```text
1. Open the monitor for the right region to confirm the start time and request volume.
2. Open 5xx traces/logs in the same scope to find the dominant endpoint and error group.
3. If there was a deployment change near the start time, compare the version and
   error evidence against the runbook before choosing an action.
```

These steps state what to look at and which question they answer.

### 5.2. Separate verification from system changes

One symptom can have multiple causes. Do not use the same instruction "restart everything" for every slow-API alert.

The notification can state branches clearly:

| Observation | Next step |
| --- | --- |
| Errors concentrated in a new version | Compare changes and mitigation options per the runbook |
| Traces mainly waiting on database | Open DBM, check waits/blockers or related queries |
| Only one network path shows issues | Check source–destination and access path |
| Metric stopped reporting | Check the collection pipeline before concluding the workload is error-free |

System-changing actions belong in an appropriate procedure with eligibility conditions and verification steps. Notification text does not grant operational authorization by itself.

### 5.3. Runbooks handle the longer details

A useful runbook should include:

- How to confirm scope and impact.
- Common hypotheses along with distinguishing evidence.
- Conditions for choosing each action.
- Mitigation and rollback steps if an action does not work.
- How to confirm recovery.
- Owners and escalation path.

The notification only needs to link to the runbook section matching the symptom. A link to a general documentation homepage rarely helps the on-call engineer start quickly.

## 6. Using Datadog Variables to Keep Content Accurate

### 6.1. Value and threshold variables

Datadog supports variables such as `{{value}}`, `{{threshold}}`, `{{warn_threshold}}`, and recovery thresholds. Variables help reduce drift between numbers in the message and changed settings. [Notification Variables — Template Variables](https://docs.datadoghq.com/monitors/notify/variables/#template-variables)

However, static descriptions of units and windows still must be maintained. Using a few variables does not mean every detail of the query appears automatically.

For example, if a monitor changes from a five-minute window to a fifteen-minute window, the phrase "over a 5-minute window" must be updated alongside the configuration.

### 6.2. Group variables must exist in the monitor

With an appropriately grouped tag, syntax like `{{region.name}}` inserts the group value into the message. A facet or tag containing a dot may require bracket syntax according to the documentation.

The safest approach is to use the Add Variable list or message template variables of that specific monitor, then check the preview output. Do not assume that a management tag attached to a monitor is always equivalent to a data group variable.

In this lesson's example, the fixed service and environment are written statically; `region` is in the `group by`, so the region variable is used. For a monitor spanning multiple services, the query, variables, and routing must be adjusted accordingly.

### 6.3. Trigger timestamps are not message delivery times

The `first_triggered_at` and `last_triggered_at` variables reflect state transition timestamps under the monitor's rules. A renotification does not necessarily change `last_triggered_at`; `triggered_duration_sec` represents the duration of the currently triggered cycle in that context.

Therefore, do not label `last_triggered_at` as "time this message was sent" or treat `triggered_duration_sec` as always being exclusively the duration in ALERT. A group may have been in WARN before entering ALERT.

### 6.4. Variables depend on monitor type

Log, Trace Analytics, RUM, or Synthetics monitors have their own variables. Do not put `{{log.message}}` into every metric monitor and expect a sample log.

If detailed evidence is needed, use supported variables or Explorer links for that specific source, or links configured and tested separately. When a variable has no data, the message must still retain enough context for the on-call engineer to continue investigating.

## 7. Writing Content by State

### 7.1. Each state needs a purpose

| Branch | Purpose |
| --- | --- |
| ALERT | State the severe condition and impact confirmation steps |
| WARN | State the early signal and appropriate action |
| NO DATA | State what observability is missing and how to check data flow |
| ALERT → WARN | Severity decreased, but still in warning |
| Recovery | Record monitor recovery and ask to verify impact when needed |
| Renotify | Remind that the condition has not ended; add escalation or verification tasks |

Datadog provides corresponding conditional variables such as `is_alert`, `is_warning`, `is_no_data`, `is_recovery`, `is_alert_to_warning`, and `is_renotify`. Blocks must have matching open/close pairs, and state conditions must be written into appropriate branches. [Conditional Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 7.2. Do not assign error values to the NO DATA branch

A NO DATA message should not continue printing "Current rate is …" as if a fresh valid measurement existed.

Write instead:

```text
No matching data available to evaluate the rate per monitor policy.
Check the request metric, scope, timestamp, and collection pipeline.
Cannot conclude that the error rate is 0 or the service has recovered.
```

If missing data is normal behavior for the workload, the monitor rules and message content should reflect that.

### 7.3. Recovery does not always mean everything is fine

A recovering monitor may only mean the query condition is no longer met, or the state was handled according to the data policy.

The content should state what has been confirmed: "Monitor recorded a transition to recovery." Then, if the procedure requires, verify new requests, users, or the corresponding Synthetic journey.

ALERT → WARN should have its own sentence, because the warning state still requires monitoring.

### 7.4. Renotify adds what to do next

There is no need to repeat the entire runbook in the renotify section. You can add:

```text
This is a reminder for an unrecovered alert cycle.
Confirm who is handling it and update investigation findings.
If there is no owner yet, escalate per the runbook.
```

A reminder is not itself a new incident and does not prove nobody is working on it. The content should support coordination and avoid asserting handling status without data supporting it.

## 8. Complete Template for invoice-api

### 8.1. Example assumptions

- Monitor tracks the rate of completed HTTP requests with status 5xx.
- Query returns results on a 0–100 percentage scale.
- Fixed scope `env:prod` and `service:invoice-api`.
- Group by `region`.
- Five-minute window.
- Warning, alert, and missing-data policies are configured.
- Runbook, dashboard, and destinations below must be replaced with real configurations.

These assumptions are preconditions for using the template. If the query changes, the message must change as well.

### 8.2. Monitor name

```text
[prod] invoice-api — HTTP 5xx rate by region
```

The name describes the stable target and signal. State is conveyed via the notification or body branches, avoiding hardcoding "is ALERTing" into the name during recovery as well.

### 8.3. Message template

```text
{{#is_alert}}
**ALERT — invoice-api / prod / region {{region.name}}**

**Impact:** HTTP 5xx requests are occurring in the monitored scope.
Invoice creation or lookup operations may fail; confirm affected endpoints
and request volume.

**Evidence:** Evaluated rate is {{value}}%, exceeding the alert threshold of
{{threshold}}% over a 5-minute window.
Non-OK cycle started at: {{first_triggered_at}} (UTC).
Root cause is not yet determined.

**First steps:**
1. Open the monitor for the right region to check traffic and start time.
2. Open 5xx traces/logs in the same scope to find the endpoint and error group.
3. Cross-check deployment changes or dependencies using the evidence and runbook.
{{/is_alert}}

{{#is_warning}}
**WARN — invoice-api / prod / region {{region.name}}**

Evaluated rate {{value}}% exceeded the warning threshold {{warn_threshold}}%
over a 5-minute window.
Check trend, traffic, and error groups before choosing a response level.
{{/is_warning}}

{{#is_no_data}}
**NO DATA — invoice-api / prod / region {{region.name}}**

No matching data available to evaluate per monitor policy.
Check the request/5xx metric, region tag, timestamp, and collection pipeline.
Cannot conclude that the error rate is 0 or the service has recovered.
{{/is_no_data}}

{{#is_alert_to_warning}}
**Exited ALERT, still WARN — invoice-api / prod / region {{region.name}}**

Continue monitoring the warning condition and check for remaining impact.
Do not close the investigation just because it dropped below the alert level.
{{/is_alert_to_warning}}

{{#is_recovery}}
**Monitor recorded recovery — invoice-api / prod / region {{region.name}}**

Confirm new data is arriving and related requests/journeys have improved.
Record actions taken and any remaining follow-up work.
{{/is_recovery}}

{{#is_renotify}}
**Reminder for an unrecovered cycle.**
Triggered cycle duration: {{triggered_duration_sec}} seconds.
Confirm who is handling it; escalate per the runbook if no owner has taken it.
{{/is_renotify}}

**Owning team:** Billing Platform.
**Runbook:** https://runbooks.example.invalid/invoice-api/http-5xx
**Dashboard:** <DASHBOARD_URL_WITH_VERIFIED_SCOPE_AND_TIMEFRAME>

@slack-invoice-ops-example
```

The `example.invalid` domain and `invoice-ops-example` handle are illustrative placeholders, not configured systems or destinations. Replace them with valid URLs and recipients in an authorized test environment.

### 8.4. Why keep a common section outside conditional blocks?

The owning team, runbook, and shared destination still need to be visible across relevant state transitions. A handle placed only inside `is_alert` may fail to serve the warning, no-data, or recovery branches as intended.

If the organization manages recipients using Notification Rules, check the Recipient Summary to know the actual destinations. Do not infer from a team name line in the body that routing has been configured.

### 8.5. The template must be tested on the actual monitor

The region variable is only meaningful if grouping and data support it. First trigger, value, and threshold need to be reviewed in the appropriate state.

If there is not enough data to render a variable during recovery or NO DATA, the rest of the message must still help recipients locate the right monitor and scope. Do not rely entirely for identification on a field that only appears in error events.

## 9. Investigation Links Must Preserve Context

### 9.1. A clickable link is not enough

A link to Log Explorer that defaults to all services over the last hour still forces recipients to rebuild the query. A dashboard for the right service but the wrong region can also make them look at the wrong data.

For each link, make its purpose explicit:

| Link | Question the recipient needs to answer |
| --- | --- |
| Monitor | Why were this condition and state triggered? |
| Dashboard | What are the impact and trend for the exact scope? |
| Logs or traces | Which endpoint, error group, or span is involved? |
| Runbook | Which verification branch and action should be chosen? |
| Incident record | Who is working on it and what is already known? |

Prefer a few links with clear roles. A long list of generic links does not automatically create a better investigation path.

### 9.2. Choose event time or current time

There are two needs:

- View the context when the alert started or changed level.
- View the latest status while actively investigating.

A link pinned to the trigger timestamp is useful when reopening an older event. A live link is useful for viewing the ongoing situation. Both can be provided with clear labels.

For a renotification, `last_triggered_at` may still be the previous state-transition timestamp. Do not label a link anchored to this timestamp as "data from the latest reminder."

### 9.3. Example dashboard link anchored to trigger time

Suppose the dashboard is already scoped to `invoice-api/prod` and has a template variable named `region`. A URL template could be:

```text
https://app.datadoghq.com/dashboard/<DASHBOARD_ID>/<SLUG>?tpl_var_region={{urlencode "region.name"}}&from_ts={{eval "last_triggered_at_epoch-15*60*1000"}}&to_ts={{eval "last_triggered_at_epoch+5*60*1000"}}&live=false
```

Datadog supports arithmetic on template variables for timestamps and constructing dynamic links; epoch values in the example are in milliseconds. [Notification Variables — Dynamic Links](https://docs.datadoghq.com/monitors/notify/variables/#dynamic-links)

Before using:

1. Replace the site, ID, and slug with the URL from the real account.
2. Confirm the dashboard variable name is actually `region`.
3. Confirm the dashboard's `service` and `environment` scope.
4. Check that the `region` variable renders properly and the URL is encoded appropriately.
5. Click from a test notification and verify the filters and both timestamps.

The 15 minutes before and 5 minutes after window is only an investigation example. It does not automatically equal the evaluation window, especially when the monitor has an evaluation delay or when an incident drags on.

### 9.4. Detail source URLs

Some monitor types have dedicated Explorer links such as `log.link`, `span.link`, or `rum.link` for query-matching data. Not every monitor has all of these variables.

For complex URLs, start from a working page, copy the link, and replace parts one by one with appropriate variables. Inspect the rendered output instead of guessing all parameters.

If the target page lacks a dimension present in the source, explicitly state the mapping or limitation. Do not label it "same scope" if an important filter was silently dropped.

### 9.5. Runbooks must link to the exact section

For example, a runbook for `invoice-api` could have these sections:

```text
http-5xx:
- Confirm rate, traffic, and endpoint
- Check deployment/version
- Check dependencies
- Choose mitigation option
- Confirm recovery
```

The link from the notification should lead directly to this section, not just to a list of hundreds of team documents. The on-call engineer should not have to search using keywords the monitor author already knew.

## 10. Content Must Be Readable on Receiving Channels

### 10.1. Design for the preview

The title and first few lines need to convey:

```text
State / service / environment / group
Impact or missing observability
Key value and condition
```

If the first lines are only monitor history, long notes, or generic links, the preview does not help the on-call engineer make a decision.

Background information is still useful, but should be placed after the actionable facts or in the runbook.

### 10.2. Markdown differs across destinations

Datadog supports Markdown in messages, but rendering varies by channel. Slack supports basic formatting; Markdown headings and tables may render as plain text. Email also does not render tables the same way Markdown documentation does. [Notifications — Message Formatting](https://docs.datadoghq.com/monitors/notify/#constructing-effective-titles-and-messages)

Therefore, tables in this lesson are suitable for design analysis; actual messages should use short labels, bold text, short paragraphs, and simple lists.

Do not rely on a multi-column table for recipients to read values and thresholds on a phone.

### 10.3. Do not rely completely on snapshot images

Notifications may include queries, snapshots, or footer links depending on monitor type and configuration. Some percentile metrics do not generate snapshots in notifications. [Notifications — Additional Content](https://docs.datadoghq.com/monitors/notify/#toggle-additional-content)

The body still needs to describe the scope, condition, and main evidence. If the image does not appear or is collapsed, recipients must still know which link to open.

### 10.4. Names and priority levels must be consistent

If priority is configured by the organization in metadata or routing, avoid a contradictory static phrase like "Urgent P1" on every WARN and recovery.

A stable monitor name helps with searching and recognizing the same condition across multiple states. Branch content communicates the current response level.

There is no need to use multiple exclamation marks or all-caps paragraphs to convey priority. Facts and routing mechanisms should do that job.

## 11. Content and Routing Must Be Tested Together

### 11.1. Naming an owning team does not create a destination

The line "Owning team: Billing Platform" helps readers understand responsibility, but it does not automatically send messages to that team.

Datadog can add recipients directly or use Notification Rules based on the notification's tagset. Rules and recipients need to be configured and tested separately. [Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

Within the scope of this lesson, the goal is to ensure the message is designed for the people who actually receive it, rather than diving deep into creating every routing rule.

### 11.2. Check the Recipient Summary

A monitor can receive recipients from multiple rules. When multiple rules match, recipients are merged and deduplicated according to Datadog's mechanism.

Check the Recipient Summary and the scope of each branch or group. Do not just look for handles in the message and conclude those are all the people who will receive it.

### 11.3. Destinations by state must match the content

Design example:

| Branch | What readers need to understand | Routing to verify |
| --- | --- | --- |
| WARN | Early signal and how to monitor | Does the owning channel monitor it? |
| ALERT | What requires action and evidence | Is the right on-call responder paged? |
| NO DATA | Which signal is lost and who needs to check | Do app/collection owners receive it? |
| Recovery | What recovered per the monitor | Do alert recipients see the outcome? |
| Renotify | What needs confirmation or escalation | Does it send reminders purposefully? |

Do not place recovery recipients inside a branch that never renders. Also do not send "incident resolved" to a channel that only sees other alerts without the relevant context.

### 11.4. Missing variables can affect routing too

If a handle is built from a variable, an empty value can make the destination invalid. When choosing that approach, there must be a fallback and testing matching the design.

For a lesson template or a new monitor, a configured static recipient or a rule with a fallback is usually easier to verify than a handle string derived from multiple unstable variables.

Do not use a dynamic handle just because the syntax looks cleaner. You need to know which destination it will render into for each group.

## 12. Testing Notifications Before Use

### 12.1. Test content and data logic separately

There are two types of checks:

| Type | What it confirms |
| --- | --- |
| Query/evaluation check | Which data satisfies the condition, for which group and window |
| Test notification | Content, variables, recipients, and rendering on the delivery path |

A test notification does not by itself prove the error rate or monitor window will trigger accurately in production.

Conversely, a correct evaluation preview does not prove the receiving channel renders links and variables accurately.

### 12.2. Test each configured branch

Datadog provides Test Notifications for supported monitor types, letting you select state transitions and groups as supported by the configuration. Running a test sends to the configured people and services, so use destinations authorized for test environments. [Notifications — Test Notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

The test list should include:

- ALERT.
- WARN if present.
- NO DATA if present.
- Recovery.
- ALERT → WARN if used by the design.
- Renotify if enabled.
- A group with complete data.
- A case where variables might be missing.

Do not test only the happiest ALERT branch and assume all states have adequate content.

### 12.3. Read the actual message

On the receiving channel, check:

1. Does the title distinguish the monitor and scope?
2. Does the first line state the right state?
3. Do variables render, or are any empty or still placeholders?
4. Do value and threshold have the right units?
5. Does the group match the test case?
6. Do links preserve filters and timeframe?
7. Do recipients have permission to view the target pages?
8. Do the first steps lead to clear actions?
9. Do Recovery and NO DATA avoid overclaiming beyond the data?
10. Is there duplicated content or excessive length on mobile?

A link that opens the wrong scope without throwing an error is easily missed if you only check whether it is clickable.

### 12.4. Test with someone who did not write the monitor

Ask someone acting as the on-call engineer to read the message with no extra explanation. They should be able to state:

```text
What alert am I receiving?
What target needs inspection?
What evidence is already available?
What is still unknown?
Where will I open first and what will I check?
```

If they have to ask the author for the endpoint, region, or runbook, the notification is not yet self-contained enough.

## 13. Scenario: Improving a Misunderstood Notification

### 13.1. Initial content

```text
Database issue on invoice-api.
Restart service if needed.
```

In reality, the monitor only measures API HTTP 5xx. When alerted, the on-call engineer started looking for database failures before even knowing what error type was returned.

Two main issues:

- The message names a cause not confirmed by the monitor.
- Next steps are too vague and push toward making changes before having evidence.

### 13.2. Fixing based on available evidence

New content:

```text
HTTP 5xx increased on invoice-api/prod in the alerting region.
Requests are failing; confirm affected endpoints and impact level.

Open error traces/logs in the same scope to identify the error group.
If time is spent in the database or corresponding database errors appear,
open the DBM instance pointed to by the trace.
If concentrated on a new version, cross-check deployments per the runbook.
```

The notification still mentions the database as a conditional investigation branch. It does not assert the database is the cause right in the title.

### 13.3. New evidence shifts the investigation direction

The on-call engineer opens logs/traces and sees authentication errors from another dependency, only on a new version. The database still has data and shows no corresponding symptoms.

A message grounded in symptoms and evidence allows changing hypotheses quickly. A message that hardcodes a cause easily creates bias, causing the team to waste time on an unrelated layer.

### 13.4. Recovery notification is also fixed

Old content:

```text
All systems recovered.
```

New content:

```text
The HTTP 5xx rate monitor for this group has recovered.
Confirm new requests and related journeys have improved.
Record the version or mitigation action and any remaining work.
```

The new wording matches what the monitor actually knows. Closing the system-wide incident still depends on the impact verification procedure.

## 14. Notifications for Other Types of Evidence

### 14.1. Resources and capacity

A CPU or pool monitor should state the metric and associated risk:

```text
Pool utilization is high within the alerting workload scope.
Risk of increased wait time to acquire connections.
Check wait times and traces before choosing a capacity action.
```

Avoid claiming all requests are slow if there is no impact signal yet.

### 14.2. Forecast

A forecast message needs to state the horizon and relevant band edge:

```text
Forecast band may hit the reserve capacity threshold within the next three days.
Current value has not yet exceeded the threshold.
Check write rate, retention, resizing, and lead time needed to act.
```

Do not use "out of capacity" for a forecast alert. The forecast and current data must be separated.

### 14.3. Anomaly

An anomaly message needs to state the deviation direction, scope, and window:

```text
Traffic is below the expected band per anomaly configuration.
Confirm whether this is a legitimate demand drop, lost ingress path, or missing collection.
Cross-check Synthetics, gateway, and ingestion data.
```

An anomaly does not by itself prove an outage. An impact confirmation step is needed.

### 14.4. Synthetics

A synthetic message needs the test, location, and assertion or step:

```text
Login check journey failed at the relevant locations.
Open the failed step and run result; check retries and alert timing.
Verify user ingress paths and location status if results are missing.
```

If a test has no results, what needs investigation differs from when the test ran and an assertion failed.

### 14.5. NO DATA on a critical signal

Useful content:

```text
No data for the queue collector heartbeat per monitor policy.
Cannot currently use this signal to confirm queue health.
Check the sender source, configuration, and independent workload signals.
```

It tells you what verification capability is lost, instead of a generic "No data, check Datadog."

## 15. Maintaining Messages Alongside Monitors and Runbooks

### 15.1. Query changes require reviewing the message

The message needs updating when changing:

- The metric or error definition.
- The unit scale.
- The window or evaluation delay.
- Group by.
- Environment/service scope.
- Warning, recovery, or missing data settings.
- Source type, sampling, or relevant retention.
- Dashboard, runbook, or owner.

Threshold variables help partially, but they do not automatically fix statically written explanations.

### 15.2. Owners must remain able to act

A broken runbook link, a dashboard with no data, or an outdated team name all reduce the value of a notification.

Tie message reviews to service changes and feedback from on-call responders. There is no need to constantly tweak wording if the content is working well; prioritize places that cause confusion or slow down investigation.

### 15.3. Document the template rationale

A short maintenance note could include:

```text
Template used for the HTTP 5xx metric monitor on a percentage scale.
Service/env are fixed; region is the group variable.
The window described in the body must be changed alongside the query.
NO DATA does not print value because there is no valid measurement to interpret.
Runbook and routing are owned by Billing Platform.
```

This note helps future editors understand the conditions the template depends on.

### 15.4. Evaluate through real operational work

A good notification helps:

- On-call responders recognize the right scope.
- Open the needed evidence.
- Avoid being led toward an unsubstantiated cause.
- Identify first steps and collaborators.
- Distinguish new incidents, reminders, and recoveries.
- Hand off what is known and what is missing.

You can collect post-incident feedback on parts that required asking questions, broken links, or empty variables. Do not use message length or link count as the primary quality metric.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Title only lists metric name | Condition and resource are unclear | State symptom, service, and scope |
| Impact claims beyond the data | Leads to wrong prioritization or investigation | Separate observed, possible impact, and needs confirmation |
| Calling a hypothesis the root cause | Creates confirmation bias | Put causes into conditional check branches |
| Omitting units | Threshold comparison misread | Write scale matching the query |
| Writing value as instantaneous when it is a window aggregate | Misinterprets the situation | Describe evaluated value and window |
| Empty group | Unknown which resource to act on | Verify group variable and provide fallback identifier |
| NO DATA still prints current error rate | Creates false evidence | Write a dedicated missing-data branch |
| ALERT → WARN called "incident resolved" | Closes investigation prematurely | State that warning still persists |
| Recipients only inside `is_alert` | Misses other branches | Verify routing across all state transitions |
| Link uses current time for old events | Loses context | Provide event-anchored link and clear time label |
| Too many generic links | On-call engineer must guess the path | Keep links mapped to specific questions |
| Unconditional remediation commands | Changes unsuitable for the root cause | Move into a runbook with verification steps |
| Testing only ALERT | Remaining branches are empty or wrong | Test states, groups, and potentially missing variables |
| Message unchanged after query changes | Interpretation becomes inaccurate | Maintain configuration and content together |

## 17. Practice Exercises

### Part A: Rewrite a notification

Initial notification:

```text
Latency high.
Probably database.
Please fix ASAP.
```

Rewrite it with:

- Service, environment, and group.
- Where the latency metric is measured.
- Value, threshold, and window.
- Verifiable potential impact.
- Two or three purposeful first steps.
- Links and owning team.

Do not blame the database as the cause if only latency data is available.

### Part B: Design a branch table

For a monitor with warning, alert, and missing data, write the main statement for:

1. ALERT.
2. WARN.
3. NO DATA.
4. ALERT → WARN.
5. Recovery.
6. Renotify.

Each statement must accurately reflect what the state allows. Check that NO DATA does not assume `value` is zero and recovery does not assert all systems are healthy.

### Part C: Verify variables and units

A query returns `0.035`, threshold `0.02`. The message currently reads:

```text
Error rate {{value}}%, threshold {{threshold}}%.
```

Point out the issue. Write an expression using a 0–1 ratio or a verified percentage-scale design in the query/template.

The result `0.035` corresponds to 3.5%, not 0.035%. Appending a `%` sign does not convert the value.

### Part D: Check investigation links

Choose a dashboard link in a sandbox:

- Click from a test notification.
- Confirm environment, service, and group.
- Confirm both timestamps.
- Reopen after some time to see if the context remains accurate.
- Clearly note whether the link is event-anchored or live.

Do not mark it as passed simply because the page loaded.

### Part E: Hand off to another on-call responder

Give the message to someone who did not write the monitor. Ask them to state the condition, scope, evidence, unknowns, and next step.

Record any details they had to ask about. Fix missing or confusing parts, then verify on an authorized test receiving channel.

### Part F: Post-change verification

Suppose the monitor changes from five minutes to fifteen minutes and `group by` changes from `region` to `region/version`.

List the parts to update:

- Window description text.
- Group variables and title.
- Dashboard/Explorer links.
- Routing if group-dependent.
- Runbook.
- Notification branches that need retesting.

Do not assume editing the query automatically updates the entire message and links.

## 18. Self-Check Questions

1. Which questions do the three parts—impact, evidence, and next steps—serve?
2. When should you write "may affect" instead of asserting that impact has occurred?
3. Why should an unverified cause not be placed in the title?
4. What information must accompany `value` and `threshold`?
5. What conditions are required for a group variable to render properly?
6. Is `last_triggered_at` always the time a renotify was sent?
7. Why do NO DATA and recovery need dedicated wording?
8. How should ALERT → WARN be phrased?
9. What else needs checking for a link that opens successfully?
10. Does naming a team in the body automatically configure routing?
11. What does a test notification confirm, and what does it not confirm?
12. When a query changes, which parts of the message and runbook need review?

A useful notification helps recipients understand what is happening, know where the evidence is, and start a purposeful investigation step. That content should be tested across states, groups, and receiving channels, then maintained alongside the data and operational processes the monitor serves.
