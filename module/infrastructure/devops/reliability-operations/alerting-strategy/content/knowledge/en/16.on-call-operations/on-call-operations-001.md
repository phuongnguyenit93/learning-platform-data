# Defining Primary On-Call, Secondary On-Call, and Contact Points

An alert is only valuable when it reaches the person responsible for handling it at the time an incident occurs. If the on-call schedule is unclear, the primary responder is on leave without a handoff, the backup does not know when to step in, or contact numbers are outdated, an alert may fire accurately yet receive no response. Designing an on-call schedule is therefore part of the operational alerting strategy, not administrative work separate from engineering.

In DEVOPS_ALERTING_STRATEGY, the on-call schedule must tie service ownership to a verifiable contact chain: primary on-call, secondary on-call, incident coordinator or escalation tier, and working contact channels. The schedule must specify time zones, shift start and end times, holidays, shift-swap rules, acknowledgment expectations, and fallback procedures when someone cannot respond. The goal is to ensure every alert requiring human intervention has a clear destination and a backup path.

After this lesson, you will be able to:

- Distinguish the responsibilities of primary on-call and secondary on-call.
- Design an on-call schedule with continuous coverage across time zones and holidays.
- Build an escalation chain and define when to page the backup responder.
- Manage contact points by role, service, and shift.
- Organize shift handoffs and handle schedule changes.
- Connect Alertmanager to an on-call platform to route alerts to the active responder.
- Test the delivery path from a firing alert to the recipient and verify acknowledgment.
- Monitor on-call load, missed incidents, and contact information quality.

## 1. The On-Call Schedule as Part of Service Ownership

Every production service needs an owner accountable for its health, alerting, and recoverability. The on-call schedule translates that accountability into a specific person or role at any given point in time.

A useful on-call schedule must answer:

- Who receives the first page for this service right now?
- If that person does not respond, who is next?
- Who has authority to coordinate when an incident spans multiple services?
- Which channels are used for paging, phone calls, and status updates?
- Which service, environment, region, or service group does this schedule cover?
- When do shifts start, end, and hand off?
- Who covers when the scheduled responder is on leave, sick, or unreachable?
- How do we verify that the schedule and contact points are still working?

Never list only a generic team name like `platform-team` and assume alerts will find the right person on their own. There must be an active schedule or on-call group, an escalation policy, and a tested contact channel.

On-call schedules should be managed in an on-call platform or scheduling system with access controls. Alert rules only need to identify service and team routing; selecting the individual currently on duty should be handled dynamically by the on-call platform. This allows shift swaps without editing alert rules or redeploying Alertmanager.

## 2. Primary On-Call and Secondary On-Call

Primary and secondary are two distinct roles within the same shift.

| Role | Core Responsibilities | When to Engage |
|---|---|---|
| Primary on-call | Receive the first page, verify the alert, start mitigation, post status updates, and lead initial coordination | Immediately when an alert is routed to the schedule |
| Secondary on-call | Support the primary, take over if the primary cannot respond, bring additional expertise, or handle parallel workstreams | When requested by the primary, when the escalation policy triggers, or when the incident exceeds one person's capacity |
| Incident commander | Coordinate multi-team or high-impact incidents; assign roles and maintain update cadence | When severity or scope meets incident process activation criteria |
| Service owner / SME | Provide deep knowledge of the service, dependencies, and technical decisions | When the primary or incident commander needs domain expertise |
| Manager on-call | Assist with resource decisions, leadership communication, or organizational blockers | According to the organization's escalation policy |

The primary should not have to solve every problem alone. Their first responsibility is to confirm the alert, assess impact, start the runbook, and pull in the right support.

The secondary should not be just a name on a list. Define clearly when the secondary is paged automatically, when the primary should call them proactively, and what response is expected from the backup.

Two common models exist:

- **Primary first, secondary on escalation:** the secondary is paged only if the primary does not acknowledge within the target window or requests help. This model reduces how many people are woken up for minor incidents.
- **Primary and secondary simultaneously:** both are paged immediately for high-severity incidents or services requiring parallel response. This increases the likelihood of rapid response, though it increases on-call load.

You can combine both models by severity. For example, P1 pages primary and secondary simultaneously; P2 pages primary first and escalates to secondary if unacknowledged. Rules must be documented so everyone knows whether they need to monitor alerts even before being paged directly.

## 3. Designing an On-Call Schedule with Continuous Coverage

An on-call schedule must cover the entire window during which the service requires support. Coverage planning must account for:

- 24-hour coverage versus after-hours-only coverage.
- Weekdays, weekends, and public holidays.
- Time zones of the on-call team and user regions.
- Handoff overlap between shifts.
- Periods when responders may be unavailable.
- Having enough qualified engineers to rotate without causing overload.

Example of a weekly on-call schedule:

| Time Window | Primary | Secondary | Escalation |
|---|---|---|---|
| Monday 09:00 to next Monday 09:00, Asia/Ho_Chi_Minh | Engineer A | Engineer B | Incident commander |
| Following week | Engineer B | Engineer C | Incident commander |
| Week after that | Engineer C | Engineer A | Incident commander |

This table only illustrates rotation structure. Real schedules must specify explicit timestamps and time zones, avoiding vague entries like "9 AM" without indicating which local time applies.

### Choosing Shift Length

Shifts that are too short increase handoff frequency and the risk of dropping context. Shifts that are too long cause fatigue, reduce focus, and strain personal life. The right length depends on rotation size, page frequency, service complexity, and labor regulations.

Key principles:

- Rotate enough people so no one is on call too frequently.
- Avoid scheduling one person for consecutive primary shifts without prior agreement and compensatory time off.
- Ensure both primary and secondary meet the minimum capability bar to handle incidents.
- Include a short overlap for handoff before the outgoing shift ends.
- Leave no coverage gaps between shifts when weeks or time zones change.
- Publish schedules early enough for team members to plan leave and work.

### Time Zones and Daylight Saving Time Transitions

Store schedules using named IANA time zones such as `Asia/Ho_Chi_Minh` or `America/Los_Angeles` rather than fixed UTC offsets if the team operates in regions with daylight saving time (DST). Fixed offsets can shift handoffs by an hour when local clocks change.

Schedule notifications should display both local time and UTC when teams span multiple regions. The scheduling system must handle clock transitions properly without introducing unintended gaps or overlapping shifts.

## 4. Shift Swaps, Leave, and Override Rules

An on-call schedule is only reliable when there is a formal change process. Anyone unable to cover a shift due to leave, illness, or personal emergencies needs a clear way to transfer responsibility.

Minimum rules:

1. The person requesting a swap submits it through the official scheduling system.
2. The replacement confirms acceptance of the shift.
3. The system updates the schedule and escalation targets.
4. The incoming primary and secondary verify their contact channels and access permissions.
5. The current responder hands off open incidents and recent changes.
6. Affected teams are notified if the change impacts support scope.

Do not just post in chat "I'm off, please cover for me" and assume responsibility has transferred. The official schedule and routing target must reflect who is actually on duty.

For holidays or periods when many team members are away, plan coverage in advance. If the rotation lacks enough engineers, management must decide which services need continuous support, add qualified responders, or adjust release and operational plans according to organizational policy.

## 5. Building an Escalation Chain

Escalation defines who is contacted next and under what conditions. It must distinguish between an unacknowledged page and an incident that needs additional expertise.

Example policy:

| Milestone | Condition | Action | Recipient |
|---|---|---|---|
| T0 | P1 alert firing | Page immediately | Primary and secondary |
| T+5 min | No acknowledgment | Call again via secondary channel | Primary and secondary |
| T+10 min | Still unacknowledged | Escalate | Manager on-call or incident commander |
| As needed | Primary acknowledged but needs expertise | Pull in support | Service SME / dependency owner |
| Scope grows | Multiple services or regions affected | Activate incident process | Incident commander and relevant teams |

These timings are examples only. Base actual thresholds on severity, SLOs, acceptable user-impact duration, and team capacity.

### Acknowledged Does Not Mean Resolved

Acknowledging an alert only confirms that someone has taken responsibility for investigating it. It does not prove that:

- The root cause has been found.
- User impact has ended.
- A workaround is working.
- The incident is closed.

After acknowledging, the responder must post a status update and begin the first steps in the runbook. If they cannot resolve it or need deeper expertise, they should call the secondary or appropriate owner immediately instead of waiting for the next escalation timer to expire.

### Capability-Based vs. Time-Based Escalation

There are two main reasons to escalate:

- **Time-based:** no one acknowledges or no progress occurs within the time limit.
- **Capability/scope-based:** the primary has acknowledged, but the incident requires different permissions or expertise—such as a database owner, security responder, or incident commander.

Do not wait for a timer to expire if you already know another team is needed. Conversely, do not page the entire escalation list over a minor warning alert. The policy must map severity and incident type to the right recipients.

## 6. Managing Contact Points

Contact points are the mechanisms the system or responders use to reach the right role. They may include:

- User accounts in the on-call platform.
- Phone numbers for voice or SMS pages.
- Mobile push notification apps registered to a device.
- Work email addresses.
- Dedicated on-call chat channels.
- Conference bridges or dial-in numbers for severe incidents.
- Contact details for service owners or managers on-call.
- Corresponding runbooks and dashboards.

A contact point is only useful when it is kept current, access-controlled, and tested periodically.

### Store Contact Points in the Right Place

Do not embed personal phone numbers or individual engineer email addresses into Prometheus labels, alert annotations, or configuration files committed to a repository. Instead:

- Use stable team or service names as routing labels.
- Route to a schedule or escalation policy in the on-call platform.
- Manage personal contact information in an authenticated, permission-controlled system.
- Use a secret store for integration keys or tokens.
- Restrict who can view or modify on-call schedules.
- Maintain audit logs for recipient and escalation policy changes.

For example, an alert only needs team labels:

    labels:
      service: checkout
      team: checkout-oncall
      severity: page
      environment: production

Alertmanager routes by `team` to a receiver integrated with the on-call platform. That platform determines the current primary and escalation steps. When shifts change, the schedule is updated in one place and the routing rules stay untouched.

### Verify Contact Data

Every engineer in the rotation should verify:

- Their on-call platform account is active.
- Their phone number and work email are accurate.
- Their mobile device is registered and push notifications are enabled.
- The app has notification permissions and is not blocked by battery-saver or focus modes outside policy.
- They can access the required VPN, dashboards, logs, runbooks, and deployment tools.
- Chat channels and bridges still exist, have owners, and grant proper access.

Do not store sensitive contact data in broadly accessible on-call documentation. Store only what is operationally necessary and restrict access appropriately.

## 7. Connecting Alertmanager to On-Call Schedules

Alertmanager typically routes alerts to a receiver or integration. On-call schedules and escalation policies usually live inside the on-call platform. Alertmanager should not manage rotating lists of individuals itself.

Example routing structure:

    route:
      receiver: default
      routes:
        - matchers:
            - 'team="checkout-oncall"'
          receiver: checkout-oncall

    receivers:
      - name: checkout-oncall
        pagerduty_configs:
          - routing_key_file: /etc/alertmanager/secrets/checkout-routing-key
            send_resolved: true

This is an illustrative integration example; exact field names and secret loading mechanisms must be verified against your Alertmanager version and provider. Never put real routing keys in YAML or commit them to a repository. Routing keys must be stored in a secret manager or equivalent secure mechanism.

On the on-call platform side, configure:

- A `checkout` primary schedule.
- A `checkout` secondary schedule or escalation target.
- Escalation policies per severity.
- Acknowledgment and repeat rules.
- A fallback person or role if nobody is scheduled.
- A fallback receiver if the primary integration fails.

Alertmanager sends the alert to the service integration; the on-call platform queries the active schedule and selects the recipient. This decouples detection logic from schedule management and lets personnel rotate without editing alert rules.

## 8. Shift Handoffs

Handoff is a high-risk moment for losing context. The incoming responder needs to know which incidents remain open, what changes were recently deployed, which alerts are silenced, and what needs monitoring.

A handoff note should include:

- Open incidents, their severity, and the incident commander.
- Alerts currently firing or recently resolved that still require monitoring.
- Confirmed impact and unknown scope.
- Actions taken, results, and any rollbacks performed.
- Active workarounds and remaining risks.
- When the next update is due.
- Active silences, who created them, why, and when they expire.
- Recent deployments, maintenance windows, or dependency changes that may have an effect.
- Links to dashboards, runbooks, logs, and incident timelines.
- People or teams contacted and their responses.

Example handoff template:

    Shift: 09:00–17:00, Asia/Ho_Chi_Minh
    Outgoing: Primary A
    Incoming: Primary B

    Open incidents:
    - INC-2048, SEV-2, Checkout latency
    - Impact: high p95 in region ap-southeast-1
    - Rolled back release 2026.12.01-rc2
    - p95 is decreasing; needs 15 more minutes of monitoring

    Next steps:
    - Verify error ratio and queue age
    - Update incident timeline at 17:30
    - Contact database owner if connection wait increases

    Silences:
    - None

    Dashboard / Runbook:
    - <dashboard-link>
    - <runbook-link>

Handoffs require acknowledgment from the incoming responder. If the incoming shift has not acknowledged or cannot be reached, the outgoing shift must trigger the policy fallback; never leave an open incident without an owner.

## 9. Preparing for an On-Call Shift

Responders need access and context prepared before their shift starts—do not wait until a page arrives to install apps or request permissions.

Pre-shift checklist:

- Confirm you are listed as primary or secondary on the official schedule.
- Check that the schedule shows the correct time zone and shift times.
- Test your device, network connection, and notification channels.
- Log in to the on-call platform and verify your contact numbers.
- Verify access to dashboards, logs, runbooks, and the incident platform.
- Read the shift handoff and list of open incidents.
- Know how to contact the secondary, incident commander, and service owner.
- Confirm backup coverage in case you lose connectivity.
- Check active maintenance windows and silences.

During the shift, keep contact channels ready, track open incidents, and document any actions that affect service state. You do not need to stare continuously at every dashboard if alerting and escalation work properly, but you must be able to access them quickly when paged.

## 10. Evaluating On-Call Load and Rotation Health

A schedule with enough names on paper is not necessarily sustainable. Look at page volume, wake-up frequency, non-actionable alerts, and workload distribution across team members.

Metrics to track:

- Pages per person per week or month.
- Percentage of after-hours pages.
- Repeated alerts for the same root cause.
- Percentage of pages acknowledged within target.
- Time from page to acknowledgment and to first action.
- Escalations triggered due to no response.
- Last-minute shift swaps or shifts without a secondary.
- Alerts lacking a clear runbook or owner.
- Failed deliveries due to broken contact info.

Use this data to improve alert quality, add automation, expand the qualified rotation, and adjust schedules. Never use low page count as the sole goal; a team may receive few pages simply because monitoring coverage is poor. Pair page counts with missed incidents, detection time, and user-reported impact.

### Preventing On-Call Fatigue

If someone is repeatedly woken up by noisy alerts, response quality degrades. Countermeasures include:

- Removing alerts that do not require immediate action from paging channels.
- Using properly scoped grouping and inhibition.
- Tuning thresholds, pending durations, and repeat intervals.
- Writing runbooks and automating repetitive remediation steps.
- Ensuring rest time after heavy incident shifts.
- Rotating fairly without burdening one individual with too many unrelated services.
- Assessing load before expanding a rotation's scope of responsibility.

If there are too few qualified engineers to maintain coverage, escalate that staffing risk to service owners and operations management rather than masking it with a schedule that lacks real backup.

## 11. End-to-End Contact Path Testing

Do not stop at verifying that an alert appears in Prometheus or Alertmanager. Verify the entire delivery path to the human recipient.

A periodic test should include:

1. Triggering a test alert in a non-production-impacting environment.
2. Confirming the alert carries the right `service`, `team`, `severity`, and `environment` labels.
3. Confirming Alertmanager selects the expected receiver.
4. Confirming the on-call platform resolves the active schedule correctly.
5. Verifying the primary receives push, SMS, or voice notifications per policy.
6. Confirming primary acknowledgment updates the incident state.
7. Simulating an unacknowledged primary to test secondary escalation.
8. Testing the next escalation tier if the secondary also does not respond.
9. Verifying resolved notifications arrive where expected if the integration supports them.
10. Recording timing at each hop and fixing delays or failures.

Test matrix:

| Scenario | Expected Result |
|---|---|
| Primary on shift | Primary receives page via primary channel |
| Primary does not acknowledge | Secondary is paged within target timeout |
| Primary on leave with approved swap | Replacement receives page |
| Nobody in schedule | Fallback receiver or manager on-call is paged |
| P1 alert | Primary and secondary notified per emergency policy |
| P2 alert | Primary paged first; secondary called only as needed |
| Push notification fails | Backup voice/SMS channel is attempted |
| Shift handoff across time zones | No coverage gap or misrouting |
| Receiver integration fails | Delivery failure alert fires and backup path activates |
| Alert resolves | Resolution status sent per config and understood in scope |

Testing must use test alerts, test schedules, or approved game days. Never send unscheduled fake pages to production rotations, as doing so wakes responders unnecessarily.

## 12. Runbook When the On-Call Responder Is Unreachable

If a page fails to deliver or goes unacknowledged, follow a clear procedure:

- Check whether the alert is firing and whether the route picked the right receiver.
- Check integration health and notification delivery logs.
- Try fallback contact channels per the escalation policy.
- Call the secondary or manager on-call.
- For severe incidents, open a bridge and reach the incident commander via the backup directory.
- Record timestamps, channels attempted, and outcomes.
- After the incident, fix the root cause: missing schedule coverage, wrong contact info, revoked permissions, or broken integration.

If the primary acknowledged but drops offline mid-incident, the secondary needs a way to take over the incident and access the timeline. Never rely on a single device or single channel.

## 13. Common Mistakes

- **Primary only, no backup.** One unavailable person leaves alerts unhandled.
- **Unclear secondary triggers.** Backups do not know when they are expected to join.
- **Schedules without time zones.** Shifts drift when teams span regions.
- **Swapping shifts in chat without updating the schedule.** The system still pages the old responder.
- **No handoff overlap.** Open incidents lose owners or context.
- **Hardcoding phone numbers into alert rules.** Personnel changes force config edits and risk exposing PII.
- **Not verifying contact points.** Push notifications are disabled, phone numbers are wrong, or accounts lost access.
- **Confusing acknowledged with resolved.** Someone claimed the alert, but no action or recovery evidence exists yet.
- **Time-only escalation.** An incident clearly needing another team waits out a timeout before anyone calls them.
- **Names on a schedule without capability.** The on-call engineer lacks permissions or does not know the runbook.
- **Not measuring on-call load.** Alert fatigue persists and shift distribution becomes unfair.
- **Testing only Alertmanager.** Reaching the receiver does not prove the notification reached the responder.

## 14. Self-Check

1. How do the responsibilities of primary on-call and secondary on-call differ?
2. When should primary and secondary be paged simultaneously?
3. Why should schedules use named time zones instead of fixed offsets?
4. Which systems and information must be updated during a shift swap?
5. How does `acknowledged` differ from `resolved`?
6. Why route by team/schedule instead of hardcoding individuals in alert rules?
7. What information belongs in a shift handoff?
8. How do you test the scenario where the primary does not respond?
9. Which metrics help evaluate on-call load and rotation health?
10. What should happen if a schedule has no active responder or the paging integration fails?

**Answer guide:** The primary handles initial intake and coordination; the secondary supports or takes over per the escalation policy. P1 may page both simultaneously when parallel response is required; lower severities can page primary first. Named time zones handle local schedules and daylight saving time accurately. Swaps must be confirmed in the scheduling system, update escalation targets, and include incident handoffs. Acknowledge only confirms ownership; resolved requires alert clearing conditions and recovery evidence per policy. Routing by team/schedule enables shift changes without modifying rules and protects contact data. Handoffs cover open incidents, impact, actions taken, risks, silences, contacts made, and next steps. Test non-response by simulating a missed acknowledgment and verifying the secondary is paged. Track page volume, after-hours pages, acknowledgment time, escalations, missed pages, and load distribution. When nobody is scheduled or an integration fails, use fallback receivers, secondary responders, the manager on-call, and backup contact procedures.

Primary on-call, secondary on-call, and contact points must be treated as a testable operational chain. When schedules provide continuous coverage, roles are clear, swaps are confirmed, contact data is protected, and escalation paths are rehearsed, alerts reach the right person at the right time so services can be restored promptly.
