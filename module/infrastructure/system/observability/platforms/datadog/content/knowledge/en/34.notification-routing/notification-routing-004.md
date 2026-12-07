# Integrating Email, Slack, Microsoft Teams, and On-Call Tools

A Datadog monitor may detect a latency spike right on time, yet an incident still takes too long to resolve if notifications reach the wrong group, land in an unmonitored channel, or lack an accountable owner. Notification integrations must connect technical signals with someone able to take action.

This lesson belongs to the **Notification Routing** chapter, focusing on connecting email, Slack, Microsoft Teams, and on-call tools to Datadog monitors. The addresses, handles, services, and timelines below are hypothetical for the lab. The content guides hands-on steps for learners to perform within their assigned scope; the article does not connect accounts, install apps, edit monitors, create Pages, or send test notifications on its own.

## 1. Understand the Notification Path

You can picture the processing flow as follows:

```mermaid
flowchart LR
    A[Metric, log, or trace] --> B[Monitor evaluation]
    B --> C[Select recipients and content]
    C --> D[Integration delivers to destination]
    D --> E[Responsible responder receives and handles]
```

Each segment answers a different question:

| Segment to verify | Operational question |
|---|---|
| Signal → monitor | Does the query detect the right condition, service, and environment? |
| Monitor → recipient | Which handles does this transition render; do rules add recipients? |
| Recipient → integration | Does the handle map to the right account, tenant, channel, or paging service? |
| Integration → destination | Is there evidence the message appeared at the destination being checked? |
| Destination → responder | Who takes ownership, on what schedule, and what happens if unacknowledged? |

"A message appeared in Slack" is only one segment of the path. It does not prove the on-call responder is awake, has permission to open logs/APM, or has begun investigating. Similarly, a monitor in ALERT and an acknowledged Page are two states belonging to two distinct handling layers.

In the system observability module, notifications should direct recipients to the right dashboard, logs, and traces to verify hypotheses. You do not need to copy all telemetry into the message: clear scope and useful investigation links generally help responders start faster than a very long message.

## 2. Choose Each Channel's Role Before Configuring

There is no requirement for every monitor to send to all four destination types. Choose destinations based on what recipients need to do and the agreed response time.

| Destination | Suitable role in hypothetical design | What must be verified |
|---|---|---|
| Email | Tracking, preserving communication trails, or receiving items handled via inbox workflows | Shared inbox/mailing list still has owners and active readers |
| Slack | Fast collaboration in the channel used by the operations group | Right workspace, channel, members, and app |
| Microsoft Teams | Collaboration in the organization's team/channel | Right tenant, team, channel, and current integration path |
| On-call tool | Urgent assignment, schedule-based routing, and escalation when unacknowledged | Right team, schedule, escalation, and responder contact methods |

Self-constructed examples:

- Customer-impacting checkout errors: page the on-call team; chat serves as where the group follows the investigation together.
- Lab capacity nearly full without requiring after-hours response: notify the lab channel and responsible mailbox per group convention.
- Telemetry quality degradation: send to the team owning the collection pipeline, along with details about which source lost observability.

These are example assignments, not default product severity mappings. A shared inbox with a strict handling workflow can be a primary destination for one type of work; a crowded chat channel can still have nobody taking ownership.

When using multiple destinations, explicitly document who is the **primary responder**, who only needs awareness, and which channel records ownership acceptance. Avoid each side assuming the other will handle it.

## 3. Separate Handle Names from Real Destination Identities

A handle is the name Datadog uses to select a recipient. It does not prove the underlying endpoint is still accurate. A name like `lab-checkout` could be mapped by mistake to an old channel or a paging service owned by another team if configurations changed.

Datadog uses `@notification` mentions in recipient configuration. Select recipients from UI autocomplete suggestions to verify configured handles; see [Notifications — Notification recipients](https://docs.datadoghq.com/monitors/notify/#notification-recipients).

Illustrative formats:

```text
Email:       @ops-lab@example.com
Slack:       @slack-lab-checkout
Teams:       @teams-lab-checkout
PagerDuty:   @pagerduty-lab-checkout
On-Call:     @oncall-lab-checkout
```

These lines illustrate syntax, not confirmation that those destinations exist. The email line requires a real authorized address; integration handles must be configured beforehand. Real Slack handles may include an account/workspace name; use the exact choice shown in your organization.

To manage mappings in the exercise, use a design table like this:

| Logical name | Expected destination | Confirmed owner | Purpose |
|---|---|---|---|
| `mail-checkout-lab` | Lab group mailbox | Checkout lab group | Tracking and receiving recovery |
| `chat-checkout-lab` | A chosen Slack workspace/channel or Microsoft Teams tenant/team/channel | Lab collaboration group | Shared investigation |
| `page-checkout-lab` | Lab paging team/schedule | Lab on-call schedule manager | Ownership intake and escalation |

The table contains no tokens or secret URLs. When referencing an endpoint, use the resource name and managed configuration location; do not paste credentials into monitor descriptions.

Two channels with the same name in two workspaces are not the same destination. Likewise, a Datadog Team, a Microsoft Teams team, and a PagerDuty service are three distinct object types even if their display names match.

## 4. Email: Verify the Mailbox and Accountable Readers

Datadog supports `@<EMAIL>` for recipients outside Datadog. Addresses belonging to Datadog users who have pending invitations or are disabled do not receive notifications; mail filters can also block messages. Check [Notifications — Email](https://docs.datadoghq.com/monitors/notify/#email).

A lab implementation approach:

1. Choose a mailbox or distribution list controlled by the lab group.
2. Verify the mailbox owner and who reads incoming mail per lab goals.
3. Add the recipient to the monitor or rule per the agreed design.
4. When permitted to send a test, check the target mailbox and save minimal outcome evidence.
5. Verify both the initial notification and the cycle-ending notification to monitor.

Do not confuse "address typed right" with "every team member received it." Mailing lists can change membership, block external senders, or distribute differently under org policies. If a message appears in the group mailbox yet misses an individual, check mail distribution paths; adjusting the monitor threshold will not fix that segment.

An email sent to someone also does not grant them permission to open monitors, dashboards, logs, or traces in Datadog. Learners should check access to investigation resources under appropriate permissions; do not make dashboards public just to fix an inaccessible link.

For email, prioritize titles containing service, environment, and problem; put the needed action at the top of the body. Individual names change across shifts and quickly make recipient settings stale. If a process already has a team and on-call schedule, use that process's assignment mechanism rather than guessing an on-call email address.

## 5. Slack: Connect the Workspace and Confirm the Channel

With the Datadog App for Slack, add the workspace in the integration and grant permissions per admin procedures. The receiving channel must appear in the integration tile. For private channels, invite the app to the channel; public channels can be added via the tile or by inviting the app. See [Slack — Setup](https://docs.datadoghq.com/integrations/slack/#setup).

Then pick the exact `@slack...` recipient from suggestions. Do not take a channel name seen in one workspace and assume it is the right handle in another workspace.

Suppose the lab design has a `Lab Operations` workspace and a `lab-checkout` channel. The implementer needs to answer:

- Is the connected workspace the intended organization?
- Is the app present in the channel, and does the channel appear in Datadog configuration?
- Can lab responders view the channel, including if it is private?
- Does the notification include enough service/environment context to avoid confusion with production?
- Do recipients know where to record that they have taken ownership?

During authorized testing, inspect the target channel directly rather than inferring delivery from the handle being saved. One person seeing the message on their machine does not prove all responders share the same Slack notification settings.

To keep investigations easy to follow, teams can agree to discuss under the parent alert message and note the responder at the top of the thread. Team working conventions should be documented clearly, especially when multiple groups read the same channel.

If using threading via monitor notification rules, Datadog supports grouping notifications per alert cycle, though this is best-effort; errors can cause messages to post separately. Do not rely on "message must be in a thread" as sole proof no alert occurred. Refer to [Slack — Threading notifications](https://docs.datadoghq.com/integrations/slack/#threading-notifications-in-slack).

## 6. Microsoft Teams: Use the Right Tenant, Team, and Channel

Datadog currently documents the tenant-based Datadog App: connect the tenant, add the app to the team, then create a handle selecting the team/channel. Recipients use `@teams-<HANDLE>`. Private/shared channel types have specific conditions that must be checked against the version in use. See [Microsoft Teams — Setup](https://docs.datadoghq.com/integrations/microsoft-teams/#setup).

Identity chain to document clearly in the lab:

```text
Datadog organization/site
→ connected Microsoft tenant
→ Microsoft Teams team
→ destination channel
→ notification handle
```

Having multiple channels with the same name is a realistic organizational scenario. Selecting the right tenant/team matters just as much as selecting the channel name. Before routing real alerts, channel owners should confirm the destination and who can view its content.

Microsoft confirmed that Office 365 Connectors, including connector-based Incoming Webhooks, retired in May 2026. Do not use old connector guides for new setups. The current webhook path uses Workflows; see [Microsoft Learn — Create Incoming Webhooks](https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook).

If using Microsoft Workflows Webhooks instead of the Datadog App, configure a compatible workflow and then create a handle in the Workflows section of the integration per [Datadog Microsoft Teams instructions](https://docs.datadoghq.com/integrations/microsoft-teams/#create-a-microsoft-workflows-webhook). Webhook URLs are sensitive information; do not place them inside messages or widely shared documents.

Do not assume Workflows and the Datadog App have the same interactive permissions, rendering capabilities, and management lifecycle. Choose one specific integration path for the lab, record which path is used, and verify delivery at the destination.

## 7. Managing Ownership of the Teams Workflows Path

A workflow may deliver fine on creation day yet stop working when the creator leaves the group or a connection expires. Microsoft notes that workflows belong to specific owners, not automatically to the Teams team/channel; co-owners can be added to maintain management. See [Microsoft Learn — Workflows limitations](https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook#limitations).

In the integration dossier, separate three responsibilities:

| Responsibility | What needs to be known |
|---|---|
| Business ownership of destination | Which group needs to receive notifications and handle the work? |
| Workflow/connection administration | Who can edit, restore permissions, or hand off the workflow? |
| Datadog configuration ownership | Who manages handles, monitors/rules, and verifies mappings? |

All three responsibilities may sit with the same group, yet none should be left blank just because "there is already a webhook URL." A stable handle name does not keep the underlying workflow alive on its own.

For the lab, record the workflow name, owner, and destination using non-secret references. When changing owners, connections, or channels, treat it as a delivery-path change needing re-verification. Do not wait until a major incident to discover the integration path depended on a deactivated account.

If two workflows send to the same channel during a transition, clearly document which serves production and which is under test. Turn off the old path only after proving the new path meets the transition plan and has a rollback option; avoid both paths creating impacts unknown to on-call responders.

## 8. PagerDuty: Map Monitors to the Right On-Call Service

PagerDuty is an example of an external paging tool. Per [Datadog — PagerDuty](https://docs.datadoghq.com/integrations/pagerduty/#setup), configure the service and integration key on the PagerDuty side, then add the corresponding service in the Datadog integration. Recipients take the form `@pagerduty-<serviceName>`; a service name is required—do not use `@pagerduty` alone.

Learning workflow in an authorized environment:

1. The paging administrator confirms the lab service and responsible team.
2. Someone authorized to configure integrations connects it using managed credentials.
3. Select the lab service handle from autocomplete suggestions in notification settings.
4. Verify schedules, responders, and escalation policies on the paging side per exercise goals.
5. When permitted to test, verify both trigger and recovery on the same lab scenario.

A PagerDuty service name is not automatically equivalent to `service:checkout` in telemetry. Telemetry tags support description and routing; integration handles select the service on the paging side. That relationship must be verified rather than relying on matching names.

Do not copy integration keys into messages, widely shared runbooks, or handoff screenshots. Notification recipients only need to know the issue and where to investigate; they generally do not need credentials connecting the two systems.

Datadog states a 1,024-character limit for notifications sent to PagerDuty, so descriptions can be truncated. Put identifying details and first actions at the top; keep long content in authorized investigation resources. Refer to [PagerDuty — Sending monitor alerts](https://docs.datadoghq.com/integrations/pagerduty/#sending-monitor-alerts-to-pagerduty).

Do not treat PagerDuty having created an incident as proof an on-call responder has acknowledged it. Read the corresponding status in the paging system and follow organizational procedures.

## 9. Datadog On-Call: From Owning Team to Active Responder

If the organization uses Datadog On-Call, Pages are sent to an onboarded team using `@oncall-<team-handle>`. For example, a lab team with handle `lab-checkout` uses `@oncall-lab-checkout`. See [On-Call — Trigger Pages from monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors).

A Datadog Team attached to a monitor to indicate ownership does not prove that team already has full On-Call configuration. Before expecting a Page as output, verify the team, schedule, routing, and escalation in the environment being used.

In On-Call, Pages have core states:

| Page state | Meaning to distinguish |
|---|---|
| Triggered | Waiting for someone to take ownership |
| Acknowledged | Responder has taken the work |
| Resolved | Page has been closed |

Compare [Pages — Lifecycle](https://docs.datadoghq.com/incident_response/on-call/pages/). Acknowledging a Page does not mean the metric returned to healthy thresholds; the monitor may stay in ALERT while the responder investigates. Closing a Page also belongs in the context of closure policies and does not replace verifying business requests.

On-Call escalation policies can target users, teams, or whoever is on-call per schedule and set escalation delays. See [Escalation Policies](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/). Self-constructed design examples:

| Lab scenario | Output to verify |
|---|---|
| Primary responder receives Page | Right person on shift and able to take ownership |
| Primary has not acknowledged | Agreed escalation path has a backup |
| Shift handoff mid-incident | Handoff procedure clearly shows who is responsible |
| Team has a schedule gap | Schedule manager is aware and has a mitigation plan |

Responders also need to verify notification preferences, contact methods, and device reachability. Phone/SMS availability depends on regional support; do not assume every number works. See [On-Call — Notification Preferences](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/).

If sending simultaneously to both PagerDuty and Datadog On-Call, clarify whether that is intentional, a migration test, or duplicate setup. Two systems can create two Pages/incidents and two escalation chains; adding a second destination does not create coordinated redundancy on its own.

## 10. Design the Full Trigger and Recovery Lifecycle

Initial integrations are often tested with a single ALERT notification. However, recipients also need to know when the condition ends and which paging object should be closed.

For both PagerDuty and Datadog On-Call, documentation requires the handle to appear in the recovery notification to auto-resolve the object triggered by the monitor. If the handle sits only inside the `is_alert` branch, auto-resolution will not trigger under that mechanism. See [PagerDuty — Severity mapping and recovery](https://docs.datadoghq.com/integrations/pagerduty/#severity-mapping-for-monitors-and-incidents) and [On-Call — Resolving Pages automatically](https://docs.datadoghq.com/incident_response/on-call/pages/#resolving-pages-automatically).

To design the lifecycle, build a table before writing the template:

| Hypothetical transition | Who needs to know | Outcome to verify |
|---|---|---|
| OK → ALERT | Primary handling team, investigation channel | Right destination and ownership intake mechanism |
| Prolonged ALERT / renotify | Per chosen policy | Not mistaken for a new incident if still the same issue |
| ALERT → OK | Destinations needing recovery, including appropriate paging handle | Notification includes handles and corresponding object updates properly |
| ALERT → WARNING, if monitor has warning | Per dedicated design for this transition | Do not assume identical to ALERT → OK |
| NO DATA, if notified | Team responsible for loss-of-observability goal | Content does not label missing telemetry a confirmed business error |

Monitor renotification and on-call tool escalation are two separate mechanisms. Do not configure them guessing every reminder behaves identically across integrations. Pick one lab scenario, record before/after states, and verify the behavior of the tool in use.

Monitor recovery reflects configured logic, whereas a business incident may need additional checks. When wrapping up handling, responders must know whether they are closing a notification, a Page, or a broader incident. Those objects do not always end at the same moment.

## 11. Example Message for a Lab ALERT → OK Flow

The example below is strictly for a lab monitor designed with an ALERT → OK cycle, without warning and without routing NO DATA to paging in this exercise. Pick **one** authorized paging destination; the snippet uses PagerDuty alongside Slack.

```text
{{#is_alert}}
[LAB] Checkout needs investigation
Service: checkout
Environment: lab
First action: open the monitor, check the lab dashboard, and
cross-check logs/traces in the same time window.
Primary handler group: checkout lab.
@slack-lab-checkout @pagerduty-lab-checkout
{{/is_alert}}

{{#is_alert_recovery}}
[LAB] Checkout monitor transitioned from ALERT to OK
Check paging object status and lab handling results.
@slack-lab-checkout @pagerduty-lab-checkout
{{/is_alert_recovery}}
```

The handles are hypothetical and must be replaced with real recipients configured and authorized for testing. `is_alert_recovery` describes ALERT → OK; monitors with other transitions need matching branches designed. Refer to [Notification Variables — Conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables).

If choosing Datadog On-Call instead of PagerDuty, replace the paging handle with the corresponding lab team handle **in both branches**. That swaps the paging choice for the example, not an instruction to send to both tools at once.

Before using the message on a multi-group monitor, replace static context lines with appropriate supported variables and check rendered values for each group. A variable absent in a group can leave the message missing details. Do not concatenate channel names or addresses from unvalidated tags and treat that as reliable routing.

Runbooks should guide symptom verification and finding evidence in metrics, logs, and traces before acting. An alert message should not prescribe risky actions like deleting data or bulk restarts before root-cause verification steps.

When reviewing a template, check whether handles sit inside branches that will actually render. Seeing a recipient name in the template source does not prove that recipient appears in real recoveries.

## 12. Combining Integrations with Monitor Notification Rules

Integrations define how to reach a destination; monitor notification rules define which notifications receive added recipients. Rules match on the notification tagset and support conditional recipients. See [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/).

In the lab, a scope can be designed like:

```text
service:checkout AND env:lab
```

This is an example scope condition, not the full rule setup. Learners must also pick recipients, state conditions, and verify the rule actually applies to the test notification.

A hypothetical design:

| Scope/condition | Expected destination |
|---|---|
| Checkout lab requiring monitoring | Selected lab channel |
| Checkout lab ALERT in paging exercise | Confirmed lab paging handle |
| Corresponding Checkout lab recovery | Destination handling the recovery lifecycle |
| Notifications outside lab | Must not enter the exercise's lab paging destination |

Check the Recipient Summary and matching rules, not just the message. Documentation notes that rules affect monitors created or updated after saving the rule; older monitors must have effectiveness verified. Dynamic routing is currently in Preview with setup prerequisites; do not assume every organization has it enabled.

When someone removes a handle from the message yet notifications still reach the channel, check rule-based recipient sources. Conversely, a team name attached for ownership is not enough to conclude all notifications automatically go to the right destination.

Monitor notification rules and On-Call Page routing rules are two different layers. On-Call routing is configured per team, evaluated top-down with a fallback; see [On-Call — Routing Rules](https://docs.datadoghq.com/incident_response/on-call/routing_rules/). Do not copy assumptions about ordering or syntax from one layer to the other.

A clear path needs to answer both: "which notifications select this team?" and "once at the team, who gets assigned the Page?"

## 13. Send Enough Context to Investigate While Controlling Data

A useful notification helps the responder identify the issue and next step. In the checkout lab example, the top section should answer:

- Which service and environment are affected?
- Which group or target needs investigation?
- Which state did the monitor transition to, and at what time?
- Is the symptom to verify errors, latency, or missing telemetry?
- Which team is primary owner, and which investigation resource should open first?

When linking to dashboards, logs, or APM, keep scope and timeframe aligned with the alert. Recipients must tell whether they are viewing the whole service, one endpoint, or one host. A link opening the right Datadog site yet the wrong environment can still derail the investigation.

Do not equate channel view permissions with source resource permissions. Two data groups require separate consideration:

| Content form | What to verify |
|---|---|
| Link to Datadog resource | Does the responder have permission to open the right resource and needed scope? |
| Data copied into message/card/email | Should everyone who can read the destination view that exact data? |

For example, a log containing a request payload copied into an email becomes a copy in the mail system. Restricting log permissions in Datadog later does not revoke that copy. For sensitive content, use minimized descriptions and link to access-controlled investigation views.

Tag names can also carry data unsuitable for wide channels. Keep necessary operational identifiers and avoid using customer emails, tokens, or full URLs with sensitive query strings as notification context. Do not include data solely because the template can render it.

To keep messages usable across destinations, place key facts in the opening lines, use simple formatting, and inspect how each channel renders it. Do not rely on color, snapshot images, or multi-column tables as the sole way to communicate severity.

## 14. Test Three Layers: Render, Delivery, and Response

A notification test should distinguish three outcomes, because each proves something different.

### Layer 1: Rendered content and recipients

Read the template, state conditions, scope/group, and rule-based recipient sources. For each transition to test, list expected recipients before sending. Check both destinations that must appear and destinations that must stay absent.

For instance, an `env:lab` test must be designed not to page production on-call. If a broad rule adds extra recipients, clarify that before assuming the template is isolated.

### Layer 2: Notification appears at the right destination

Datadog **Test Notifications → Run Test** sends for real to the listed people and services. The test creates an event titled `[TEST]`; choose a transition/group supported by the configuration. See [Notifications — Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications).

Send only when destinations, timing, and exercise participants are agreed upon. If the destination is paging, a test can trigger operational effects per the receiving system's configuration. The `[TEST]` label does not turn it into a preview-only action.

At the destination, cross-check:

| Evidence to record | Example valid lab result |
|---|---|
| Specific destination | Message sits in the exact mailbox, workspace/channel, or tenant/team/channel |
| Context | Service, environment, and group are neither empty nor wrong |
| State | Content accurately reflects the transition being tested |
| Paging object | Creates/closes the expected object for the exercise |
| Timing | Includes start timestamp and observed timestamp, with timezone |

Do not merely write "clicked Run Test." Record what was observed and what remains unverified. A message arriving in Slack does not prove Teams or PagerDuty received it, even if selected in the same setup.

### Layer 3: Responsible person can receive and handle it

For paging goals, verify the right on-call person receives it, has working contact methods, knows how to acknowledge, and has an agreed escalation path. For chat/email tracking goals, verify who reads and acts per the chosen workflow.

A notification test does not replace verifying that a query detects a real incident. Nor does it prove all escalations or shift handoffs work. Test scope must state clearly whether it checked content, delivery path, or the full intake workflow.

If not yet authorized to send to real destinations, you can still finish the design table and read configuration; record "delivery unverified," not "integration succeeded."

## 15. Troubleshooting Failures by Broken Segment

When a notification is missing, start from existing evidence and narrow down the uncertain segment. The table below describes investigation directions, not a single root cause for every failure.

| Symptom | Segment to check first | Distinguishing question |
|---|---|---|
| No ALERT on time | Signal and evaluation | Did the monitor actually detect the condition within scope? |
| ALERT occurred yet expected recipient missing | Template and rules | Did the handle render in that transition/group? |
| Email did not reach mailbox | Address and mail delivery path | Is the address/user valid; was mail blocked or filtered? |
| No message in Slack | Handle, workspace, and channel | Right workspace; are the app and channel configured? |
| No message in Teams | Tenant/team/channel and integration type | Using App, Workflows, or legacy connector; is the connection still active? |
| Paging went to wrong team | Handle mapping and paging-side setup | Which Service/Team actually received it; what schedule/routing is active? |
| Page exists yet on-call did not receive it | Contact methods and escalation | Who is being targeted; is there send/receive evidence at that layer? |
| Recovery posted in chat yet Page stays open | Recovery lifecycle | Was the paging handle in recovery, and does the target object match? |
| One person notified repeatedly | Notification sources and lifecycle | Are there multiple monitors, multiple integrations, renotify, or escalations? |
| Responder denied access clicking link | Investigation resource permissions | Do they have required permissions and are they in the right org/site? |

Do not change thresholds just to make a notification appear when the broken segment is in the integration. Similarly, typing a handle multiple times does not fix expired credentials.

When asking another team to check, provide monitor/group name, transition, time, handle name, and expected destination. Do not send credentials to prove you configured it. If evidence contains sensitive content, use a redacted version or authorized references.

Delayed notifications need two clear timestamps: when the monitor generated the relevant condition/notification and when it was observed at the destination. When a user opens an app may be later than when the message arrived; do not use two timestamps with different meanings to claim how slow an integration is.

## 16. Controlling Duplication and Channel Migrations

An alert sent to two destinations can be intentional: paging to assign work, chat to collaborate. Problems appear when unclear paths notify the same person multiple times or recovery closes only one side.

As a self-constructed example, a lab monitor sends directly to `@pagerduty-lab-checkout`, while another path also forwards the same scenario to the paging system. Before calling this redundancy, you need to know:

1. Do the two paths create the same object or two separate objects?
2. If only one path receives recovery, how is the other object handled?
3. Where does the on-call responder acknowledge, and how does the other group see ownership was taken?
4. Which path must keep working if one integration fails?
5. Who confirms migration completion and who manages the old configuration?

Do not assume an automatic fallback exists across email, Slack, Teams, and paging just because all four are connected. If a fallback is needed, design and verify that specific mechanism with its owner.

When migrating from an old channel or paging tool to a new one, use a reconcilable plan:

| Phase | Required evidence |
|---|---|
| Pre-migration | Old destination, recipient sources, open objects, and rollback configuration |
| Prepare new destination | Owner, view permissions, schedule/escalation if any, and right handle |
| Authorized test | Trigger/recovery and impact on lab participants |
| Switch routing | Defined small scope; know exact settings just changed |
| Completion | No unintended old recipients remain; someone owns maintenance |

Be especially careful with monitors currently in ALERT during routing changes. A trigger may have gone to the old system while future recovery only goes to the new destination. Agree on how to handle open objects; do not assume swapping a handle transfers history and state between two tools automatically.

Notification volume is also affected by groups, transitions, renotify, and escalations. You can use a destination-group listing to estimate responder load; this is not a Datadog billing or paging provider pricing formula. If estimating costs, rely on actual usage and contracts for the products used.

## 17. Practice Exercise: Connect a Lab Monitor to Chat and Paging

The goal is to explain a complete notification path. An organization does not have to install both Slack and Teams or run multiple on-call tools simultaneously.

### Step 1: choose two roles

Pick one collaboration destination: Slack **or** Microsoft Teams depending on the available environment. Pick one paging destination if authorized for the lab: Datadog On-Call **or** PagerDuty. Email can be used to practice receiving notifications via a group mailbox.

If only designing without permission to connect integrations, keep the exercise status as design and verifiable readable settings. Do not create integrations using personal accounts just to check a box.

### Step 2: write the mapping and goal

Use the following self-constructed values to describe it, then swap in real lab resources when authorized:

```text
Service: checkout
Environment: lab
Symptom: error/latency monitor needing lab investigation
Chat destination: a chosen lab channel
Paging destination: a lab paging team or service
Primary handler: checkout lab team
Destinations needing recovery: chosen chat and paging
Out of scope: production recipients
```

Record exact destination names and owners. Do not omit tenant/workspace just because only one channel named `lab-checkout` appears on the current screen.

### Step 3: build a matrix before testing

| Case | Expected outcome in exercise |
|---|---|
| Checkout lab ALERT | Reaches chosen lab chat and lab paging |
| Corresponding recovery | Reaches destinations needed to close lifecycle; verify paging object |
| An out-of-scope service | Does not enter routing dedicated to checkout lab |
| Same service, non-lab environment | Does not trigger lab paging via exercise rules |
| Responder has not acknowledged | Escalation behaves per design authorized for testing |
| App/workflow/handle changed | Check catches configuration needing re-verification |

Out-of-scope rows should be verified by reading configurations or appropriate mock data; there is no need to trigger production alerts. Perform sending, paging, or escalation actions only within the authorized exercise scope.

### Step 4: record results layer by layer

Separate the design table, render results, and destination delivery evidence. If only chat was verified, mark paging as unverified. If a Page was created yet responder receipt was not tested, do not mark the whole workflow as passed.

When failures occur, mark the segment needing investigation per earlier sections and fix the evidenced cause. After a change, retest affected parts, including recovery if recipients or templates changed.

A good exercise output lets the learner point out which monitor/group, which transition, which recipient source, which integration target resource, and who takes ownership. Listing four integration logos does not prove that.

## 18. Handoff Dossier and Integration Maintenance

Notification paths require upkeep after configuration day. Changes like channel renames, team restructurings, workflow owner changes, schedule edits, or credential rotations can invalidate old mappings.

You can use this short handoff template:

```text
Monitor/group goal and scope:
Datadog organization/site and environment:
Recipient sources: template, notification rule, or other settings:
Email: address/mailing list and owner:
Chat: workspace or tenant/team/channel; handle name:
Teams integration type if applicable: Datadog App or Workflows:
Paging: tool, service/Team, responsible schedule and escalation:
Routed transitions and recovery-receiving destinations:
Primary handler; where acknowledgement is recorded:
Investigation resources and required access permissions:
Test date, tested scope, and minimal evidence:
Unverified parts or remaining limitations:
Configuration owner; conditions requiring re-verification:
How open objects are handled during routing changes:
```

The dossier does not need tokens, integration keys, or webhook URLs. It needs enough detail for authorized staff to locate configurations and know who is responsible when notification paths change.

A complete integration connects three things: monitors detect the right scope, notifications reach the right destinations, and the right people receive the work. Testing triggers, recoveries, and intake workflows separately makes email, Slack, Microsoft Teams, and on-call tools a useful part of operations built on metrics, logs, and traces.
