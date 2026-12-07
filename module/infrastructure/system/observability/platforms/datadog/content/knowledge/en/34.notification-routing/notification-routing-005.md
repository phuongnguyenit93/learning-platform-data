# Renotify, Escalation, and Limiting Repeated Notifications

An alert can remain in Alert for hours after the initial notification. Not reminding can allow important work to be forgotten; reminding too often can cause on-call responders to ignore even necessary updates. A good policy answers clearly: which states require reminders, after how long, how many times, and what recipients must do next.

In Datadog, renotify is the monitor's reminder mechanism. An escalation message can add content or routing destinations on reminders. If work needs to be routed by on-call schedules and acknowledgement deadlines, distinguish that from an On-Call system's escalation policy.

This lesson uses hypothetical examples in a learning environment. The timeframes and configuration values are not universal recommendations for every service. The lesson does not create on-call schedules, modify monitors, or send real notifications.

## 1. Distinguish Four Types of Notifications

| Type | What generates it? | Operational question |
|---|---|---|
| Initial notification | Monitor transitions into a notifiable state | Who needs to start handling this? |
| Renotify | Monitor stays in a selected state and meets the reminder interval | Does this still need attention or an update? |
| Recovery or severity change | State changes per monitor condition | What recovered or decreased in severity? |
| On-call workflow escalation | Intake rules, acknowledgement, and configured steps | If nobody has taken it yet, who does it go to next? |

Multiple consecutive messages do not by themselves prove a monitor is flapping. If a group stays in Alert and receives a message every 30 minutes, that may be renotify working as designed. Conversely, a group toggling OK/Alert repeatedly can generate many new initial notifications even with renotify turned off.

Therefore, before reducing noise, inspect the state history of that exact group. Do not just count messages in a channel and conclude you need to increase the reminder interval.

## 2. The Renotify Model in Datadog

Datadog lets you choose the reminder interval, which states renotify among Alert/No Data/Warn, and a cap on reminder count. For instance, documentation gives an example where a limit of one occurrence produces one escalation message after the main notification. [Monitor Renotify](https://docs.datadoghq.com/monitors/notify/#renotify)

Three independent decisions:

```text
Reminder interval:  How long after the previous notification to consider reminding?
Applicable states:  Which of Alert, No Data, Warn are selected?
Reminder limit:     How many renotifications are allowed?
```

Renotify does not change metric conditions, recovery thresholds, or evaluation windows. If data is truly no longer breaching yet the monitor has not recovered, check evaluation and recovery logic; do not use reminder limits to make a state appear resolved.

### 2.1. A simple timeline

Suppose the same alert scope:

```text
Initial notification: 14:00.
Renotify interval: 30 minutes.
Renotify statuses: Alert only.
Renotify occurrences: 2.
```

In this illustrative model, state remains continuously Alert with no intervening state transitions, downtimes, or delivery errors:

| Expected mark | Notification type | Interpretation |
|---|---|---|
| 14:00 | Initial | Group enters a state needing attention |
| Around 14:30 | Reminder 1 | Still Alert and interval elapsed |
| Around 15:00 | Reminder 2 | Still Alert; this is the second reminder |
| Around 15:30 | No third reminder per limit | Reached reminder limit; does not prove the incident ended |

The table illustrates logical scheduling, not a guarantee of delivery timestamps down to the second. Evaluation timing, state transitions, delivery configuration, and receiving systems can affect observed times.

If the monitor recovers after Reminder 1 and before Reminder 2, do not expect another Alert renotify just because occurrences was set to 2. The limit is the maximum allowed reminders, not an obligation to send N messages regardless of state.

### 2.2. Occurrences exclude the initial notification

Over the same continuous progression as the example, two renotifications are **two additional messages** after the main notification. Do not read the value `2` as "at most two notifications total under all circumstances."

If a recovery also occurs, that is a separate notification event. If another group enters Alert, or the monitor recovers and then breaches again, that also is not simply folded into the count of the single-state timeline above.

This matters when setting notification load targets. A renotify limit is not a ceiling budget across all events, all groups, and all recipients of a monitor over its entire lifetime.

## 3. Configuration Fields via API

Commonly used fields:

| Field | Meaning |
|---|---|
| `renotify_interval` | Minutes after the prior notification to remind if unresolved |
| `renotify_statuses` | States permitted to renotify |
| `renotify_occurrences` | Number of renotifications at the chosen interval |
| `escalation_message` | Accompanying content on reminders per API configuration |

API documentation notes that setting an interval without selecting specific statuses defaults to including Alert and No Data. Therefore, check the saved list; do not assume enabling renotify applies only to critical alerts. [Renotify options in Monitors API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

An illustrative options snippet:

```json
{
  "options": {
    "renotify_interval": 30,
    "renotify_statuses": ["alert"],
    "renotify_occurrences": 2
  }
}
```

This is not a complete monitor creation payload. Query, thresholds, scope, message, and recipients must be defined separately; no API call is executed by the JSON snippet in this lesson.

If you want no reminders, choose the corresponding option in the real configuration and verify the saved value. Do not just delete the `is_renotify` block from the message and assume the reminder schedule is off.

### 3.1. Choose actionable states

Considerations:

- Alert: remind when a severe impact has still not met recovery conditions.
- No Data: remind if prolonged telemetry loss is an item needing separate attention.
- Warn: remind only if this level has an accountable owner and clear action.

Setting Warn to remind frequently when nobody acts next easily adds load without improving response. Conversely, omitting all No Data reminders can leave an important collection pipeline silent for a long time unnoticed. The decision must rest on the monitor's goal.

If state changes from Alert to Warn and Warn is not in the renotify list, do not use Alert-schedule expectations to predict subsequent messages. Inspect the severity-transition event, recipient policy, and current renotify settings.

### 3.2. Read saved settings instead of relying on the monitor name

A monitor named "Remind every 30 minutes" may have had its interval changed earlier. A message saying "remind only twice" also does not configure `renotify_occurrences`.

When checking, record all three fields and when they were configured. If using a configuration management tool, verify the result on the real monitor after changes; do not inspect only an unapplied JSON snippet.

## 4. Renotify Differs from Acknowledgement-Based Escalation

Monitor renotify relies on monitor state and reminder policy. A sentence in a message saying "someone is working on it" does not alter the metric or make the monitor reach recovery. How a receiving system records acknowledgement must also be understood per the actual integration.

Datadog On-Call escalation policies have recipient steps and timeouts to acknowledge a Page before moving to the next step. They can select individuals or on-call schedules at each step. This is a workflow mechanism distinct from merely adding an escalation message in a monitor. [On-Call Escalation Policies](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

| Need | Mechanism to design |
|---|---|
| Remind that a group is still in Alert | Monitor renotify |
| Add guidance when an alert drags on | Renotification/escalation message |
| Select who is on-call by time of day | On-Call configuration or integrated paging service |
| Escalate to next tier if unacknowledged | Escalation policy with intake rules |
| Suppress notifications during planned maintenance | Downtime/mute matching the right scope |
| Clear monitor breach | Evaluation and recovery conditions based on data |

If both the monitor and the On-Call system repeat notifications, responders can receive two layers of reminders. Clearly divide which layer handles state-based reminders and which handles finding an owner.

## 5. Write Escalation Messages to Add Useful Work

A good reminder does not merely copy "still failing." It must help recipients decide the next step:

- Confirm who owns the affected scope.
- Check fresh data and trend direction.
- Record mitigation steps already tried along with their outcomes.
- Move to another step in the runbook if conditions are met.
- Contact the next tier when procedures specify doing so.

Do not write an automatic remediation command like "restart all instances" solely because this is a reminder. Prolonged duration does not by itself prove a specific technical action is appropriate. Guidance must be grounded in evidence and service procedures.

Datadog recommends using the `{{#is_renotify}}` block in the main message to add reminder content. When using this approach, the main message is also included in the renotification, so add only supplemental information to avoid repeating all lengthy content. [How to configure escalation messages](https://docs.datadoghq.com/monitors/notify/#renotify)

### 5.1. Template adding reminder content to shared context

Suppose a multi alert is configured by `region,queue` and those variables exist in context:

```text
Scope: queue {{queue.name}} in {{region.name}}.

{{#is_alert}}
ALERT: Backlog is breaching monitor conditions.
Check consumer speed, incoming job rate, and dependency errors.
{{/is_alert}}

{{#is_no_data}}
NO DATA: Check metric source, scope, and group tags.
Do not treat missing data as proof the queue has no remaining work.
{{/is_no_data}}

{{#is_recovery}}
RECOVERY: This scope met the monitor's recovery condition.
Cross-check service impact and remaining backlog.
{{/is_recovery}}

{{#is_renotify}}
REMINDER:
- Confirm who is handling this.
- Update fresh data and actions taken so far.
- Use the next step in the runbook if conditions fit.
{{/is_renotify}}
```

The template focuses on content and has no real recipients yet. In an Alert renotification, the Alert section and reminder section can appear together by design; the reminder does not need to repeat the group name and all initial checks.

### 5.2. Separating normal content from reminder content

If you want two distinct parts, use the corresponding condition pair:

```text
Scope: queue {{queue.name}} in {{region.name}}.

{{^is_renotify}}
Notification from monitor state transition; inspect state and related data.
{{/is_renotify}}

{{#is_renotify}}
Reminder per monitor policy.
Verify handling progress and escalation conditions.
{{/is_renotify}}
```

Negating `is_renotify` does not mean "first Alert." It can include Recovery or other non-reminder contexts. Therefore, do not use the normal branch to assert with certainty that a new incident is starting.

If state-specific content is needed, use explicit state blocks in appropriate places and test rendered combinations. Do not nest Alert and Warning as if the monitor were in both states at once. [Conditional variables and is_renotify](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 5.3. Do not treat reminder data as a frozen snapshot of the initial alert

Attributes and tags in a reminder are populated from data available to the monitor at reminder time. Do not assume a log message or representative datum always matches the initial Alert. [Renotification data](https://docs.datadoghq.com/monitors/notify/#renotify)

Keep essential identifying details such as monitor, group, unit, and investigation entry points. If quoting event data, describe its role accurately: an investigation aid, not the full list of affected requests or targets.

Trigger time variables such as `last_triggered_at` reflect state transitions, not the timestamp of every reminder. Seeing the same value across multiple renotifications does not prove the system mistakenly resent the exact same event. [Triggered variables](https://docs.datadoghq.com/monitors/notify/variables/#triggered-variables)

## 6. Choose Consistent Reminder and Recovery Paths

Three common policies:

| Policy | When suitable | What must be verified |
|---|---|---|
| Remind the same team | Need to keep unfinished work in the team's view | Is the interval long enough to execute and assess one action step? |
| Remind an additional tier | Procedure specifies when extra support is needed | Do added responders have permissions, data, and clear actions? |
| Delegate tiers to On-Call system | Need schedules and step-based acknowledgement | Does it overlap/duplicate monitor renotify? |

If recipients are placed outside conditional blocks, they may receive deliveries beyond the branch you are focusing on. If placed inside `is_renotify`, they are included only under that condition and do not automatically become recovery recipients.

You can indicate placement using markers in a learning template:

```text
{{^is_renotify}}
Normal notification content matching the state.
[AGREED_NORMAL_NOTIFICATION_HANDLE]
{{/is_renotify}}

{{#is_renotify}}
Reminder content and next action to take.
[AGREED_REMINDER_ROUTE_HANDLE]
{{/is_renotify}}
```

Bracketed markers are placeholders for confirmed recipients, not Datadog syntax or real destinations. In actual implementation, replace them with handles from appropriate recipients/integrations and test delivery paths.

### 6.1. Who needs to know the monitor recovered?

Teams that received an alert need a way to close the information loop. However, do not assume the `is_recovery` block remembers which exact team received an earlier escalation.

If you add a team to every recovery, they may receive recoveries even when an issue resolved before the reminder mark and they never received an escalation. If the requirement is to notify only those who handled a specific Page, use the lifecycle and recipient tracking of the appropriate system.

Write the policy clearly:

```text
Initial recipient team:
Reminder recipient team:
Recovery recipient team:
Alert-to-Warning or No Data recipient team:
How active ownership is tracked:
```

Do not treat omitting recovery as a way to reduce message count. It can leave responders unaware the monitor changed state or continuing to investigate a condition that is no longer true.

### 6.2. Cross-check centralized rules and integrations

Organization Notification Rules can add recipients when tagsets and conditions match; multiple rules can match together. Read the actual routing path, not just handles inside the message. [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

If an event goes to multiple channels, verify which channel is informational and which records ownership intake. Depending on integrations and settings, reminder events may be handled within the same work lifecycle or separately; do not count notifications and assume that equals the count of new incidents.

## 7. Occurrences Limit Is Not a Total Notification Load Cap

Consider a simple load model: there are `G` independent alert streams actually sending notifications; each stream has one initial message and at most `N` reminders over the progression examined.

```text
Max initial + reminder events in model = G × (1 + N).
```

If 10 streams persist and each has two reminders, there are already 30 events under this model. If each event routes to two destinations, there can be 60 deliveries to destinations before counting recovery or reminders from receiving systems.

This is an estimate under the stated assumptions, not a guarantee that every Datadog group generates that exact message count. Reality also depends on grouping, state transitions, rules, downtimes, and grouping/threading at the receiving channel.

Things a renotify limit does not automatically stop:

- New groups entering Alert.
- Recoveries followed by new breaches.
- Warning, No Data, or recovery notifications per configuration.
- Multiple monitors reflecting a shared incident.
- Multiple recipients or multiple matching rules.
- Repeated notifications inside On-Call or another integration.

Therefore, evaluate load by group and delivery path. A monitor with hundreds of groups does not share the operational profile of a simple alert, even with the same `renotify_occurrences=2`.

## 8. Choose Interval and Count Based on Actionability

A reasonable interval considers:

1. Impact severity and required response time.
2. Time needed for the responder to complete the initial step.
3. Data frequency and monitor detection/recovery delay.
4. Whether another acknowledgement or escalation workflow already exists.
5. How many groups could Alert simultaneously when a shared dependency fails.

If an investigation step normally takes 15 minutes to yield results, reminding every minute may add no new information. If a critical flow must be picked up quickly, reminding only after many hours may also be unsuitable. Document the rationale instead of picking values out of habit.

An illustrative policy record:

```text
Scope: a learning monitor for payment backlog.
Remind on: Alert.
Trial interval: 30 minutes.
Trial count: 2.
Recipients: agreed route for the learning environment.
When reminder cap is reached: work retains an owner and is tracked on the handling record.
Recovery: notify per tested recovery logic.
```

The numbers are not operational standards. What matters is defining who retains ownership once the reminder limit is reached. Stopping renotify does not close the work, fix the data, or turn Alert into OK.

If nobody can take further action after one reminder, revisit the content and intake workflow. Increasing repeat counts indefinitely cannot replace a clear next step.

## 9. Reduce Noise at the Right Layer Instead of Just Raising Interval

Choose tools by root cause:

| Source of excessive messages | Where to look |
|---|---|
| Stays in Alert continuously yet reminds too often | Interval, occurrences, renotify content, and recipients |
| Toggles OK/Alert repeatedly around a boundary | Recovery threshold, window, and signal quality |
| Many groups affected at once | Notification grouping and handling scope |
| Multiple monitors covering the same goal | Role of each monitor and composite conditions |
| Multiple on-call layers repeating | Division between monitor renotify and On-Call escalation |
| Missing data causing long alerts | Collection source and No Data policy |
| Planned maintenance | Downtime matching proper scope and expiration |

Turning off renotify may cut messages without fixing flapping. Raising thresholds so monitors stop alerting can destroy detection coverage. Aggregating all groups solely for fewer messages can erase the actionable handling unit.

If using downtimes, distinguish muting notifications from data reaching recovery or a Page being acknowledged. Do not assume a mute action automatically finishes workflow steps in other systems.

For monitors that rarely report true issues or stay stuck in Alert, re-examine condition semantics, data sources, and actionability. Monitor Quality can help locate setups generating high alert volume or stuck in Alert, though choosing reminder policy still requires understanding the system. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

## 10. Testing Content and Testing the Reminder Schedule Are Two Separate Tasks

A test message can verify part of rendering and the delivery path. It does not prove the monitor actually reminds after the interval, stops at the right occurrences, or stops reminding on recovery.

### 10.1. Inspect settings and message first

Record a reference configuration summary:

```text
Monitor and environment:
Grouping or notification aggregation level:
Saved interval:
Saved statuses:
Saved occurrences:
How escalation message is added:
Normal recipients:
Reminder recipients:
Recovery recipients:
Related centralized rules or On-Call:
```

If both a separate `escalation_message` and an `is_renotify` block exist, verify what content is used in the real configuration. Do not maintain two conflicting messages and rely on an old memo to explain outcomes.

Read the common body, every state block, and the reminder block. A handle outside blocks may run across more deliveries; a template marker not yet replaced with a real handle is not a valid recipient.

### 10.2. Test Notifications can send for real

Datadog provides `Test Notifications` to choose supported contexts and send tests to configured people and services on the monitor. `Run Test` is an actual send step, not just a preview. [Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

This lesson does not perform sending. When practicing, use an agreed environment and test destinations. Verify the actual rendered group, title, message, and added recipients from rules.

Do not assume the test UI can simulate every timeline sequence. If a reminder or state-transition context cannot be tested directly in the UI, note the limitation and test via a controlled learning monitor progression.

### 10.3. Observe a real progression in the learning environment

To verify interval and cap, a learning monitor must actually stay in the target state long enough. Choose only intervals supported by the product with a test rationale; record saved values.

Track each notification with:

```text
Received time and timezone:
Monitor/group:
Event type: initial, reminder, severity change, Recovery, or test:
Current state:
Recipients:
Related rules or integrations:
Data and configuration at that moment:
```

If relying only on paper simulation, label it a logical schedule prediction, not measured output from Datadog.

### 10.4. Minimal test matrix

For the Alert-only renotify example, 30-minute interval, limit 2:

| Scenario | What to verify |
|---|---|
| Continuous prolonged Alert | Expected reminders occur; no extra reminder after cap for that progression |
| Recovery before first reminder | Does not still send an Alert reminder just to fulfill occurrences |
| Recovery after first reminder | Remainder of schedule is not treated as state-independent delivery |
| Transition to Warn not selected for renotify | Distinguish severity-change notification from Warn renotify |
| Transition to No Data not selected for renotify | Verify separate No Data policy and statuses list |
| Another group enters Alert | Separate new group's lifecycle from prior group's reminders |
| Stops after hitting occurrences yet still Alert | An owner and tracking path exist for unfinished work |
| On-Call involved | Do not confuse Page reminders/escalations with monitor timers |

A new progression or a state change can make schedule logic differ from the simple table in section 2. Do not copy timestamps predicted for a continuous single state across every complex state sequence.

## 11. Troubleshooting Unexpected Message Counts or Reminder Timing

### Step 1: Classify each event

Do not start by assuming "every message after the first is a renotify." Check title/context, state, group, and timestamp.

For example, one initial message, two reminders, and one Recovery yield four notifications in a simple model. That does not contradict occurrences equal to 2, because Recovery is not a third reminder.

Similarly, two different groups can produce two initial notifications. Looking only at near-identical text while ignoring group names makes it easy to misdiagnose duplicate sending.

### Step 2: Check all three saved renotify fields

Verify interval, statuses, and occurrences, along with when settings were edited. Especially check No Data if only Alert was expected; API documentation notes defaults can include No Data when interval is set without specifying statuses. [Renotify fields](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Without an active interval, adding a message block does not make reminders appear. While interval remains enabled, deleting the reminder block does not disable renotify.

### Step 3: Cross-check state and group history

Inspect the same scope: did the group recover and re-breach, change severity, lose data, or change `group by`? Windows and recovery thresholds can hold a state longer than looking at the latest data point suggests.

If a monitor should have recovered yet remains Alert, check evaluated data and recovery conditions first. That is a different issue from renotify firing on the wrong schedule.

### Step 4: Check places adding or repeating notifications

Check handles in the message, Notification Rules, secondary channels, and On-Call workflows. One notification can route to multiple places; a receiving system can also run its own reminder policy.

If messages in two channels share the same context, determine whether that is intentional routing or two configs targeting the same goal. Do not delete recipients or raise intervals wholesale before knowing the source.

### Step 5: Check delivery capability and mute windows

If received times differ from expectations, check downtimes, recipient conditions, and integration failures. Do not treat not receiving a message as proof the monitor reached recovery.

Datadog guides checking missing notifications and integration delivery failure events in Events Explorer. Those failures sit in the delivery path, not necessarily in the renotify timer. [Troubleshooting notification issues](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#notification-issues)

## 12. Practice Exercise: Design a Bounded Reminder Policy

Use a learning monitor or simulation. There is no need to cause production outages, alter real on-call routes, or send tests to uncoordinated recipients.

### 12.1. Write actionable goals

Choose a scenario, such as a queue backlog remaining high. Write clearly:

```text
Who needs to know the first time?
After how long is a useful reminder needed?
What must recipients do differently or update when reminded?
When should it escalate instead of repeating the same message?
Who retains ownership once the reminder limit expires?
```

If you cannot yet answer what the reminder calls for, refine the goal and content before picking the number of minutes.

### 12.2. Choose an illustrative configuration

Pick interval, statuses, and occurrences, then explain why. You can use 30 minutes / Alert only / 2 occurrences as a timing exercise, without treating it as a standard for real systems.

Draw a timeline for a continuous state. Then change the scenario to recover before the second reminder and point out which events remain valid.

### 12.3. Write a message with supplemental reminder content

Keep the common section short and put extra actions in `is_renotify`. Avoid copying the entire runbook twice.

If using group variables, fill in expected output for at least two groups. If using event variables, check that a reminder no longer shares the exact representative datum of the first message. Include a clear fallback for contexts insufficient to choose a specialized route.

### 12.4. Build a table of recipients and on-call workflow

Record recipients for normal, reminder, No Data, and Recovery notifications. If On-Call is involved, distinguish the monitor timer from the Page acknowledgement timeout.

Clearly mark parts that are still design intent, not yet configured or tested. Writing "escalate to on-call team" in a message does not create a real schedule or escalation policy.

### 12.5. Estimate notification load

Pick a number of streams/groups that could be impacted simultaneously. Estimate initial messages, reminders, and destination count, then add non-renotify events like Recovery or new breaches.

Explain what happens if a shared dependency multiplies alerting groups tenfold. Examine whether notification grouping and routes remain suitable, rather than keeping the exact same reminder count at every scale.

### 12.6. Record results and test limitations

```text
Goal of renotify:
Scope and notification grouping:
Chosen interval/statuses/occurrences:
Rationale for choices:
Escalation content and recipients:
Recovery policy:
Relationship to On-Call or other integrations:
Expected timeline:
Render/send/real-timing results, if tested:
Plan to retain ownership after reminder cap:
Unverified scenarios:
```

## 13. Confusions to Avoid

| Misconception | Correct understanding |
|---|---|
| Occurrences = 2 means at most two notifications total | It limits reminders within the applicable progression, excluding other event types |
| Having `is_renotify` automatically enables a schedule | Timer and statuses require separate configuration |
| Deleting the escalation message turns off reminders | Renotify options still must be inspected |
| No more reminders means recovered | It may simply have hit the limit or left selected statuses |
| Responder writing "investigating" makes metric OK | Handling responsibility and recovery conditions are two separate parts |
| Escalation message is an on-call schedule | It does not create schedules, responders, or acknowledgement steps |
| Every reminder is a new incident | Check monitor, group, and lifecycle in the receiving system |
| Increasing interval fixes all noise | Flapping, many groups, or multiple monitors must be fixed at the right layer |
| Non-renotify branch is always initial Alert | It can include other normal delivery contexts such as Recovery |

A good reminder policy has clear bounds, content that drives further action, and routes where ownership is understood. Renotify keeps attention on unresolved states; workflow escalation finds an owner; recovery closes the loop per monitor conditions. Separating these three roles cuts useless repetition without letting critical work drop off the radar.
