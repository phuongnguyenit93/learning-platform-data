# Template Variables by State and by Affected Group

A monitor tracking multiple queues can use the same notification template, yet it must name the right queue, region, and state for each alert. Content during Alert should help recipients start investigating; content during missing data should direct them to check telemetry; recovery content must accurately describe what condition changed.

Datadog supports variables and conditional blocks in notifications. Using them in a structured way gives messages relevant context and routing for the affected group. However, a variable without data can render empty, and a wrong conditional branch can cause content or recipients not to appear as expected.

This lesson uses a queue example in a learning environment. Names, values, and owners are hypothetical. Sample snippets focus on content and logic; no real notifications are sent in this lesson.

## 1. Separate Three Layers: Monitor Condition, Group Context, and Notification Template

| Layer | Role | Example |
|---|---|---|
| Monitor condition | Determines state from data | Average backlog exceeds a threshold |
| Alert group | Identifies the target the state refers to | A `region,queue` pair |
| Notification template | Turns state and context into content/recipients | Prints queue name, selects Alert section, adds steps |

Writing `{{#is_alert}}` in a message does not create an Alert threshold. Writing a queue name in a message also does not make the query group by queue automatically. For a template to be meaningful, the source configuration and grouping must be defined first.

Suppose the learning monitor has this contract:

```text
Metric: queue depth, unit is pending tasks.
Scope: lab environment.
Query grouping and notification grouping: region,queue.
Example group: region=ap-southeast-1, queue=payment.
Illustrative evaluated value: 850 tasks.
Illustrative Alert condition: greater than 500 over the selected window.
```

Tag and metric names must exist in the real source. Here, each notification is assumed to have a clear `region/queue` pair context. If notifications are aggregated into a broader scope, the template phrasing must also change.

Notifications in Datadog support Markdown and variables, though rendering capabilities differ across receiving channels. Choose content readable even when a channel only supports basic formatting. [Datadog Notifications](https://docs.datadoghq.com/monitors/notify/)

## 2. Value Variables and Conditional Blocks Are Different

An interpolation variable inserts a value into the content:

```text
Queue: {{queue.name}}
Region: {{region.name}}
Evaluated value: {{value}}
```

A conditional block decides whether a section is displayed:

```text
{{#is_alert}}
This section is used when the notification context satisfies the Alert condition.
{{/is_alert}}
```

Syntax to remember:

- `{{...}}` interpolates a supported variable.
- `{{#...}}` opens a conditional block.
- `{{/...}}` closes that exact block.
- `{{^...}}` is the negated branch of a supported condition.

This syntax must follow Datadog's rules, not JavaScript or an arbitrary templating language. Do not write expressions like `if status == "Alert"` into a message expecting them to execute.

A common mistake is opening `{{#is_alert}}` and closing with `{{/is_warning}}`. When building long templates, keep each block short and indent consistently so open/close pairs are easy to spot.

## 3. Selecting Content by State or State Transition

Commonly used conditions:

| Condition | Purpose when authoring templates |
|---|---|
| `is_alert` | Section for Alert notifications |
| `is_warning` | Section for Warning level |
| `is_no_data` | Section when the monitor detects missing data per configuration |
| `is_recovery` | Section for recovery from a prior state |
| `is_alert_to_warning` | Section dedicated to transitioning from Alert down to Warning |
| `is_no_data_recovery` | Section dedicated to recovery from No Data |
| `is_renotify` | Section for a reminder notification |

Each condition must have an open/close pair and be used in contexts supported by Datadog. State blocks like Alert and Warning should stand separately; do not nest them as if a monitor were in both states simultaneously. [Conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 3.1. Basic template with distinct messages

The following example assumes `region` and `queue` exist in the group context and `value` suits a metric monitor. It does not yet define recipients:

```text
Scope: queue {{queue.name}} in {{region.name}}.

{{#is_alert}}
ALERT: Backlog breached the alert condition.
Evaluated value: {{value}} tasks.
Check consumer speed, incoming job rate, and dependency errors.
{{/is_alert}}

{{#is_warning}}
WARNING: Backlog is at a level requiring attention.
Monitor the trend and verify consumer processing capacity.
{{/is_warning}}

{{#is_no_data}}
NO DATA: Insufficient data per monitor logic.
Check metric source, group tags, and collection pipeline.
Do not infer that the queue is empty solely from missing data.
{{/is_no_data}}

{{#is_recovery}}
RECOVERY: This group has met the monitor's recovery condition.
Cross-check current data and remaining backlog before closing the investigation.
{{/is_recovery}}
```

The common header appears in contexts where the message is generated. Each block adds corresponding content. If groups are aggregated or a data field is absent in an event type, adjust the common section instead of letting it assert a single queue in every case.

### 3.2. Negating Alert does not mean Recovery

The following snippet says "not in Alert condition," not specifically "just recovered":

```text
{{^is_alert}}
Section for contexts that do not satisfy is_alert.
{{/is_alert}}
```

It can include other contexts where you did not intend to send a recovery message. Therefore, do not put "the incident has been resolved" inside the negated Alert branch just to have a simple else branch.

Choose specific recovery or state-transition conditions matching your goal. If you need to distinguish Alert down to Warning from OK, use the supported conditions and test each path.

### 3.3. Recovery from No Data needs distinct wording

A recovery from missing data indicates the monitor context left that state per configuration. It does not prove the root cause of an application error was fixed.

A dedicated section can be used in a corresponding message design:

```text
{{#is_no_data_recovery}}
Data for the monitor scope has returned to the recovery condition.
Check whether there is a gap requiring investigation or backfill.
{{/is_no_data_recovery}}
```

This is one option for handling that specific transition. If combining it with a general recovery block, verify which sections render together to avoid repetition or contradictory statements. Do not treat every snippet in this lesson as parts to paste together blindly.

## 4. Putting the Right Affected Group in the Title and Body

For multi alerts by tag, the common variable form is `{{key.name}}` for the configured grouping dimension. For example, a monitor grouped by `region` and `queue` can use `{{region.name}}` and `{{queue.name}}`. [Multi alert variables](https://docs.datadoghq.com/monitors/notify/variables/#multi-alert-variables)

Illustrative title:

```text
[lab] Queue {{queue.name}} backlog in {{region.name}}
```

For the hypothetical group `queue:payment,region:ap-southeast-1`, the context renders as:

```text
[lab] Queue payment backlog in ap-southeast-1
```

Avoid hardcoding a group name into a shared template. If the title always says "payment in ap-southeast-1" while the query tracks multiple queues, recipients may investigate the wrong scope.

### 4.1. Check the actual context, do not infer from tag names

Having a tag in the source or in monitor management metadata is not enough to confirm every notification has that variable in the way you expect. Use the variable selector provided by the editor and test on the exact group.

Monitor tags used for managing monitors differ from metric tags sent from the source. Adding an owning-team tag onto the monitor object does not automatically create a per-group data dimension. [Notification metadata and aggregation](https://docs.datadoghq.com/monitors/notify/)

Some monitor types also have dedicated metadata or variables. Do not guess variable names by concatenating strings from column names seen on a dashboard.

### 4.2. Aggregating notifications changes the wording

If a query groups by `region,queue` but only notifies by `region`, one alert may represent multiple queues. If simple alert is selected, it may represent multiple breaching groups.

In that case, write:

```text
One or more queues in this scope are breaching.
Open the monitor status page to see the affected groups.
```

instead of asserting a single queue. Datadog allows reducing the dimensions used to aggregate notifications on a grouped query; notification grouping must be checked alongside the message. [Alert aggregation in monitor configuration](https://docs.datadoghq.com/monitors/configuration/#set-alert-aggregation)

A variable displaying a list or an aggregated context does not replace the full list of targets to investigate. For aggregated notifications, a link to where groups can be inspected is usually more helpful than a title stuffed with hard-to-read values.

## 5. Matching Groups to Select Content Branches

Use match conditions when you want a section dedicated to a specific group value. Example:

```text
{{#is_exact_match "region.name" "ap-southeast-1"}}
Handling scope: ap-southeast-1 regional team.
{{else}}
Handling scope: verify team responsible for region {{region.name}}.
{{/is_exact_match}}
```

The first parameter is the name of the variable being compared, not a string wrapped in `{{...}}`. Do not rewrite it as `"{{region.name}}"` when the syntax expects `"region.name"`.

`is_match` searches for a substring; `is_exact_match` matches the exact value. Choose according to routing intent. [Matching in conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

For example, substring matching `prod` can match a name like `preprod`. If a policy applies only to the canonical value `prod`, an exact match is easier to verify. Do not use a broad match as a substitute for standardizing tag values.

### 5.1. Nesting attribute conditions inside a state block

A branch can be organized by state first and then by group:

```text
{{#is_alert}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
ALERT for ap-southeast-1: open the regional team's investigation procedure.
{{else}}
ALERT for region {{region.name}}: use the default intake procedure.
{{/is_exact_match}}
{{/is_alert}}
```

Here, only attribute conditions are nested inside a state block. Do not nest `is_warning` inside `is_alert` requiring both states to be true at once.

Each extra nesting level makes the template harder to read. If you need to branch across dozens of regions, teams, and severities, consider managing routing through a centralized mechanism instead of turning the message into a long program.

### 5.2. Distinguish missing values from unknown values

Two different situations:

- `region` is empty or absent from the context.
- `region` has a new value not yet in the routing list.

A fallback that only checks for emptiness does not protect against a new region. An `else` branch after a match condition can cover other values, provided you know it routes to the right default intake destination.

Datadog supports matching an empty string with `is_exact_match` to check for an empty or missing variable. Example fallback content:

```text
{{#is_exact_match "queue.name" ""}}
Queue name could not be determined in the notification context.
Open the monitor and check group by as well as groups reporting data.
{{else}}
Affected queue: {{queue.name}}.
{{/is_exact_match}}
```

This keeps the message readable, not a fix for missing tags at the source. After intake, you still need to find out why the variable had no value.

## 6. Placing Recipients in the Right Branch and Keeping the Recovery Path

Conditional content only truly controls recipients when notification handles are inside the right conditional scope or handled by the corresponding routing mechanism. A handle placed in the common section may be invoked on state transitions outside the branch you intended. [Block scope and notification handles](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

The template below illustrates **recipient placement**, where bracketed markers are manual placeholders, not Datadog syntax and not real recipients:

```text
{{#is_alert}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
Queue {{queue.name}} in {{region.name}} is in Alert.
[REGIONAL_TEAM_ALERT_HANDLE]
{{else}}
Queue/region needs intake via the default route.
[DEFAULT_ALERT_HANDLE]
{{/is_exact_match}}
{{/is_alert}}

{{#is_recovery}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
Monitor condition for queue {{queue.name}} has recovered.
[REGIONAL_TEAM_RECOVERY_HANDLE]
{{else}}
Monitor scope has transitioned to recovery; check groups and service status.
[DEFAULT_RECOVERY_HANDLE]
{{/is_exact_match}}
{{/is_recovery}}
```

When implementing a real template, replace markers with handles from confirmed recipients or integrations and test in an appropriate environment. A line naming a team in the message does not automatically become a notification handle.

### 6.1. Do not design only the Alert path

If Alert goes to the regional team while recovery only goes elsewhere, responders may not know the monitor has left the alert condition. Likewise, if Warning and No Data require different responses, explicitly define recipients and content for them.

You can draw up a policy table before writing the template:

| Context | Main content | Recipients to align on |
|---|---|---|
| Alert, known region | Target, value, investigation steps | Team owning the region |
| Alert, new or missing region | Scope insufficient to select specialized route | Default point of contact |
| Warning | Signal to watch and check | Assigned monitoring team |
| No Data | Check collection and scope | Team able to address telemetry loss |
| Recovery | Condition recovered and what to verify | Team tracking the alert lifecycle |
| Renotify | Unresolved state and next step | Agreed reminder route |

Do not assume whoever receives Alert should also receive every Warning or every missing-data event. That is an operational decision that must be reflected consistently in the template or routing policy.

### 6.2. A template does not create a destination

A string rendering into a channel name does not guarantee the channel is connected and authorized to receive messages. If building dynamic handles from tags, check canonical values, real integrations, and fallbacks. For this lesson, explicit branches by region make the logic clear before considering dynamic forms.

Do not use a tag set arbitrarily by multiple sources to construct destination names without validation. A typo or new value can prevent messages from reaching the expected place even though the variable still renders into a non-empty string.

### 6.3. Check the organization's Notification Rules as well

Datadog also has Notification Rules that route by tagsets and conditions. Multiple rules can match simultaneously; recipients from matching rules are merged and deduplicated by the product's mechanism. Therefore, reading markers/handles in the message alone is not enough to know everywhere a notification will be sent. [Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

If the organization uses centralized rules, keep responsibilities clear: the message provides context and actions, while rules decide routing per agreed policy. Avoid maintaining two separate assignment lists without knowing whether they complement or conflict with each other.

## 7. Dots in Keys and Variables from Facets

When a tag key contains a dot as part of the key name, use the bracket syntax supported by the documentation. For example, for the literal tag `team.owner`, if it is a valid grouping dimension:

```text
{{[team.owner].name}}
```

This differs from assuming every dot is a nested object access path. Use the names and syntax confirmed by the editor's variable selector.

For monitor types that support facets and are grouped by the facet `@payment.provider`, the illustrative form is:

```text
Provider: {{[@payment.provider].name}}
```

The `@` and brackets here belong to the dotted-facet syntax. Do not drop them just because on another screen the column name displays shorter. [Dotted tag keys and facet group by](https://docs.datadoghq.com/monitors/notify/variables/#multi-alert-variables)

If a group has multiple values for the same key, the rendered output may be a list instead of a single value. An exact match against a single name must be tested in that scenario; do not treat multi-value content as proof that the group has only one owner.

Do not add fast-changing IDs to `group by` solely to put them in the title. Request ID, trace ID, or session ID can create huge numbers of short-lived groups. Group by an actionable alert unit, then use investigation links or representative data when details are needed.

## 8. Data Variables Depend on Monitor Type and Available Sources

Some illustrative contexts:

| Data type | Usable variables depending on support and context | What to check |
|---|---|---|
| Metric query monitor | `{{value}}` | Actual unit and numeric scale |
| Logs monitor | `{{log.message}}`, `{{log.link}}` | Is there a matching record in the event? |
| Trace Analytics | `{{span.link}}` and supported attributes | Which span set does it point to? |
| Service check | `{{check_message}}` | Does the check send a message? |
| Composite | `{{a.value}}`, `{{a.status}}` | Which constituent does label `a` currently reference? |

Do not treat this table as a list of all supported variables. Pick from the documentation and editor of the real monitor type, then test the exact state transitions. [Variables by attribute, check, and composite](https://docs.datadoghq.com/monitors/notify/variables/)

### 8.1. Values must include units and interpretation

If `{{value}}` is `E/N`, then `0.05` is `5%`. Simply appending a `%` character after the variable will make the content look like `0.05%` unless the calculation multiplies by 100.

If the value is a window average, do not describe it as the latest point. If it is a log count, do not call it a request count unless the counting relationship has been verified. A variable displaying a number does not carry its business definition automatically.

### 8.2. Single-event data is not every affected target

A log message or trace link can help start an investigation, but it is not guaranteed to represent every error in the window. If a monitor aggregates many records, the message should state clearly that it is supporting data or an entry point to inspect the scope.

Do not copy the entire payload into the notification when only an error code and link are needed. This keeps the content readable and avoids distributing unnecessary fields to every channel.

### 8.3. Recovery and No Data may lack event data

Datadog documentation notes that recovery from a situation with no matching events does not have the same record data as during Alert. Appropriate group tags preserve context better than an attribute present only on matching logs. [Context when recovery lacks event data](https://docs.datadoghq.com/monitors/notify/variables/#attribute-and-tag-variables)

Therefore, avoid designing a recovery message that has only `{{log.message}}` or a link from an event that no longer exists at render time. Keep a summary sentence and a path back to the monitor; add conditional data only if availability has been tested.

## 9. Renotify Has Dedicated Content but Does Not Create the Reminder Schedule

`is_renotify` lets you write a section for reminders. This condition only controls the message part; reminder interval, which states renotify, and occurrence count are separate monitor settings.

Example content component:

```text
Scope: queue {{queue.name}} in {{region.name}}.

{{#is_renotify}}
REMINDER: Check current owner and progress on the monitor condition.
Cross-check fresh data before taking the next step in the runbook.
{{/is_renotify}}

{{^is_renotify}}
This is not a reminder per the is_renotify condition.
Read the corresponding state content for required actions.
{{/is_renotify}}
```

The negated renotify branch does not mean "first Alert." It can also appear in other non-reminder notifications, so do not attach an overly narrow meaning to it.

If you want to notify another team, place recipient logic according to agreed policy and test fallbacks. Rendering an "escalation" section does not create an escalation workflow in the receiving service.

Do not mix templates from multiple sections without checking block scopes. A common section may repeat on every delivery, while a conditional section only appears on a match. Decide which parts are always needed by readers and which belong to specific contexts.

## 10. Keep Messages Readable Across Channels

Use a structure with low layout dependency:

```text
State and scope.
Value, unit, and relevant window.
Impact or what needs verification.
First two to three steps.
Real monitor, dashboard, or runbook links.
```

Datadog notes that Markdown support varies across Slack, email, and other delivery methods. For example, tables or headings may not render the same way as in the editor. [Notification formatting](https://docs.datadoghq.com/monitors/notify/#constructing-effective-titles-and-messages)

Therefore, do not put critical unique information inside a multi-column table. A message must still be understandable if line breaks or formatting do not render as expected.

### 10.1. Variables and character escaping

Variable contents are HTML-encoded by default; triple braces give raw output when truly needed. Datadog documentation gives an example where URLs in check messages can be affected by encoded `&` characters. [Character escape](https://docs.datadoghq.com/monitors/notify/variables/#character-escape)

Syntax example:

```text
Default form: {{check_message}}
Raw form:     {{{check_message}}}
```

This is a content rendering option; it does not fix a missing variable or a URL with malformed query parameters. Do not switch every variable to triple braces out of habit. Check the output on a real channel and use only needed data whose origin is understood.

If using dynamic URLs, prefer the product's built-in contextual links when appropriate. Directly appending a tag to a URL does not guarantee a valid query parameter; spaces or special characters still need proper handling by the link builder.

## 11. Testing Against a Matrix of States and Groups

A template that works for one Alert group does not prove it works for Recovery, No Data, or a new region. Build a matrix before sending tests:

| State/context | Illustrative group | Content to check | Route to check |
|---|---|---|---|
| Alert | `ap-southeast-1/payment` | Queue/region name, value, next steps | Regional team branch |
| Alert | Another known region | Correct group name and appropriate handling | Corresponding or default branch |
| Alert | Undeclared region | Content does not assume wrong owner | Fallback has an intake owner |
| Alert | Missing queue in context | Message remains self-explanatory | Recipients not lost due to empty variable |
| Warning | Same queue | Does not use critical assertions | Agreed Warning route |
| Alert to Warning | Same queue | Distinguishes downgrade from fully OK | Onlookers receive right content |
| Recovery | Same queue | Recovery wording matches monitor condition | Continuous Alert/Recovery lifecycle |
| No Data | Source has no matching records | Does not treat empty value as healthy proof | Missing-data handling route |
| No Data recovery | Data returns | Does not depend on old log message | Right monitoring group |
| Renotify | Group still needing work | Reminder content not mistaken for new incident | Agreed reminder route |

The groups in the table are learning scenarios. Each monitor type has different available states and variables; test only states that are configured and supported by the product.

### 11.1. Check rendering first, then check delivery

First read the template and verify open/close pairs. Confirm group variables from the editor, exact match conditions, and the default branch.

If the UI has a preview, inspect the message alongside expected recipients for the current configuration. Do not conclude solely from seeing text in the editor that it will appear in every notification.

When practicing real delivery in an agreed environment, use `Test Notifications`, selecting the state transition and group when supported by the UI. `Run Test` sends to configured people and services; this is not just a content preview button. [Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

This lesson does not perform that send step. In a learning environment, prepare agreed test destinations and verify the exact rendered group instead of sending tests into an active production on-call route.

### 11.2. Verify the received result

Confirm individually:

- Does the title state the right scope?
- Did the right state section appear?
- Are there redundant, repeated, or contextually contradictory sentences?
- Does the value have the right unit and scale?
- Do links open the right scope and can recipients access them?
- Did it reach the right destinations, including extra ones from centralized rules?
- Did recovery and fallback arrive as designed?

Receiving a test notification does not prove the monitor will detect real incidents properly. It tests the render/delivery path under the test context; query, threshold, grouping, and real data remain separate evaluations.

When viewing test events in Datadog, distinguish the aggregate event from the detailed per-group context when checking tag variables. An aggregate summary does not necessarily contain the same content rendered for each individual group. [Events and variables in test notifications](https://docs.datadoghq.com/monitors/notify/#events)

## 12. Troubleshooting Templates That Do Not Behave as Expected

Move from context to content, then to recipients:

### Step 1: Confirm whether the real monitor had a state transition

Missing an Alert message might mean the monitor has not alerted or has no matching group, not necessarily a template issue. Check the state and evaluations for the right group first.

No Data must be detected by the monitor per configuration; adding an `is_no_data` block to the message does not enable missing-data reporting on its own. Renotify also needs its own reminder schedule configured.

### Step 2: Verify variable names and sources

Use the variable selector for that monitor type. Check `region.name` and `queue.name` in the right context, bracket syntax for dotted keys, and whether event variables have a source record.

If a variable is empty, do not randomly swap between `{{queue}}`, `{{queue.name}}`, and a guessed attribute. Identify which tag/facet/metadata is being supplied and why it is missing.

### Step 3: Check conditions and block pairs

Compare actual values with the comparison string, including spelling and normalization. `is_match` and `is_exact_match` have different semantics.

Check both empty variables and out-of-list values. A rendered non-empty string that matches no branch can still drop the recipient block if there is no fallback.

### Step 4: Check recipient scope

If a handle sits outside a block, it may receive more state transitions than intended. If it sits only inside Alert without a matching recovery path, recipients may only see the start.

Also read Notification Rules policies and related integrations. Message conditions are not the only place that can add recipients.

### Step 5: Check the delivery path

If content and expected recipients are right yet the channel receives nothing, check integration settings, recipients, mute/downtime, and delivery failure events. Datadog guides checking integration errors in Events Explorer when investigating missing notifications. [Troubleshooting notification issues](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#notification-issues)

Do not modify monitor conditions or tag names just to fix a receiving channel connection error when rendered context is already correct.

## 13. Practice Exercise: One Template for Multiple Groups

Use a learning monitor or configuration description with simulated data. There is no need to cause production incidents or send to real recipients to learn how to read template logic.

### 13.1. Define the group contract

Choose two stable dimensions, e.g., `region` and `queue`. Record groups with data, notification grouping, configured states, and variables supported by the editor.

If the actual monitor aggregates notifications only by `region`, adjust the goal to "one or more queues in region"; do not use a template asserting a single queue.

### 13.2. Write a minimal template

Start with a group-based title and the four sections Alert, Warning, No Data, Recovery as in section 3. Do not add complex assignment branches yet.

Fill in the expected rendered output for two different groups. Explain which values change by group and which sections change by state. If data is missing, state clearly what is unverified instead of manually filling in group names.

### 13.3. Add an exact match condition and fallback

Write a branch for a known region along with a default branch. Use text describing the owning team or markers as in the lesson to test the logic without sending yet.

Test at least three values: a known region, a new region, and an empty string. Confirm all have a defined intake path before adding real handles.

### 13.4. Test a recovery path and a missing variable

Use a recovery scenario lacking a log message or representative event value. The template must still answer which monitor/scope changed and what recipients need to check.

If choosing a specialized recovery block, determine whether it replaces or supplements the common block. Check all sections that could render together to avoid duplication or contradiction.

### 13.5. Record a short dossier

```text
Monitor type and goal:
Query/group by and notification grouping:
Variables used and their sources:
State blocks:
Group conditions:
Fallback for empty and unknown values:
Agreed recipients for Alert/Warning/Recovery/No Data:
Notification Rules or additional routing mechanisms:
Rendered results per scenario:
Test delivery results, if performed in the learning environment:
Limitations or unverified cases:
```

A good template lets someone else accurately explain which section appears, where each value comes from, and who needs to receive it in each context. Keeping state, group, and delivery path distinct keeps notifications clear as systems scale, when data is missing, or when a team takes on new scope.
