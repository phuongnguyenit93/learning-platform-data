# Reviewing Routing When Organization or Ownership Changes

In **DEVOPS_ALERTING_STRATEGY**, routing ensures alerts reach the right accountable team and the right on-call responder. When an organization changes—teams merge or split, services transfer ownership, or on-call schedules change—stale routing configurations can send pages to a team that no longer exists, people without remediation permissions, or an unmonitored queue.

Reviewing routing requires examining the entire chain of responsibility: **service → owner → alert labels → route → receiver → on-call schedule/escalation → acknowledger**. Updating a team name in a single route is not enough if service ownership, alert labels, receivers, schedules, and access permissions still point to the old structure.

## 1. Why Can Organizational Changes Break Routing?

Routing typically depends on labels such as `service`, `team`, `severity`, `environment`, `region`, or `component`. Alertmanager uses those labels to pick routes and receivers; the on-call platform further maps receivers to schedules, individuals, supporting groups, and escalation rules.

An organizational change can snap any link in that chain:

- **Team rename:** alerts still carry `team="payments-old"`, while new routes only match `team="payments"`.
- **Team merge:** two groups that previously had separate rotations move onto one shared schedule, yet the old receiver remains behind unmonitored.
- **Team split:** one team responsible for several services splits into specialized squads; the shared route no longer distinguishes the right owner.
- **Service ownership transfer:** the service catalog or alert metadata still points to the old team.
- **On-call model changes:** schedules, timezones, primary/secondary, escalation targets, or ack deadlines change while routing still targets the old config.
- **Access permission changes:** the new team lacks access to dashboards, logs, runbooks, incident tools, or remediation actions.

Consequences can include unacknowledged pages, duplicate alerts going to both old and new teams, dead-end escalations, or a service left with no clear owner.

## 2. Map Ownership Before Editing Routes

Before modifying configs, inventory the affected services and current alert paths. For each service, identify:

| Field to review | Question |
|---|---|
| Service identity | Which service name / `service` label appears on production alerts? Are there aliases or legacy names? |
| Current owner | Which team currently operates the service and approves changes? |
| New owner | Which team or role assumes responsibility after the org change? |
| Alert labels | Do alerts consistently carry `team`, `service`, `severity`, and `environment`? |
| Route | Which route branch matches the alert? Do parent/child routes, matchers, or priority order affect it? |
| Receiver | Which email, chat, webhook, or pager integration receives notifications? |
| On-call schedule | Which schedule does the receiver map to? Are primary and secondary configured? |
| Escalation | If unacknowledged, who gets called next and after how long? |
| Runbook/access | Can the new team open dashboards, logs, traces, runbooks, and execute necessary actions? |
| Fallback | If no route matches or the receiver fails, who catches the alert? |

Create a clear handoff table:

| Service | Current owner | New owner | Current route/receiver | Target route/receiver | Effective time |
|---|---|---|---|---|---|
| checkout | commerce-old | commerce-platform | old-commerce-pager | commerce-platform-oncall | After new team confirms on-call readiness |
| identity | platform-core | identity | platform-core-pager | identity-oncall | Per handoff date |
| payment-worker | commerce-old | payments | old-commerce-pager | payments-oncall | After runbook and permissions handoff |

The names in this table are examples. Every row needs an accountable approver and test evidence before full cutover.

## 3. Standardize Labels as the Routing Contract

Labels are the interface between rule authors and the routing system. If every group uses different label names or team values, organizational changes require editing many places and errors are easily missed.

A baseline label set may include:

| Label | Meaning | Example |
|---|---|---|
| `service` | Service accountable for the symptom | `checkout`, `identity` |
| `team` | Current operational owner | `commerce-platform`, `identity` |
| `severity` | Level and type of response | `page`, `ticket`, `info` |
| `environment` | Environment | `production`, `staging` |
| `region` | Deployment region if separate routing is needed | `ap-southeast-1` |
| `component` | Specific component within the service | `api`, `worker`, `database-client` |

Conventions should state clearly:

- `team` holds the canonical owner identifier from a shared directory, not a free-form display name.
- Every production service has one primary owner responsible for accepting pages; secondary owners or platform support teams may assist.
- Alert rules must emit all required labels. If an owner cannot be determined, a fallback route must catch and clarify it rather than dropping it.
- Do not use volatile labels like `request_id`, `trace_id`, individual names, or timestamps for routing.
- Never put sensitive data or secrets into labels.

Example alert rule with owner attached:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHigh5xxRate
    expr: checkout:http_5xx_ratio:rate5m > 0.05
    for: 3m
    labels:
      service: checkout
      team: commerce-platform
      severity: page
      environment: production
    annotations:
      summary: "Checkout 5xx rate exceeded threshold"
      runbook_url: "https://runbooks.example.invalid/checkout"
```

When ownership changes, the `team` value must be updated at the alert source or metadata pipeline under a single convention. Avoid leaving half the alerts using the old team name and half using the new name unless routes are explicitly designed to support a transition window.

## 4. Review the Route Tree and Matcher Order

In Alertmanager, the route tree starts at the root route. Child routes are checked in order; once a child route matches, whether evaluation continues to sibling routes depends on `continue`. By default, a matching route stops evaluating subsequent sibling routes. Therefore, a broad route placed early can prevent a specific route behind it from ever being used.

Example route by owner and severity:

```yaml
route:
  receiver: unowned-alerts
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
  - matchers:
    - team="commerce-platform"
    receiver: commerce-platform-default
    routes:
    - matchers:
      - severity="page"
      receiver: commerce-platform-oncall
    - matchers:
      - severity="ticket"
      receiver: commerce-platform-workqueue
  - matchers:
    - team="identity"
    receiver: identity-default
    routes:
    - matchers:
      - severity="page"
      receiver: identity-oncall
  - matchers:
    - severity="page"
    receiver: central-oncall-fallback
```

In this example, alerts belonging to `commerce-platform` are evaluated within that team's branch; `page` alerts go to the team's pager, while `ticket` alerts go to the work queue. Alerts with a `team` matching no specific branch fall through to the root-level fallback route. The fallback route catches missing labels, unregistered owners, or overlooked config gaps.

Points to verify during review:

- Are specific routes placed ahead of general routes at the same level?
- Do alerts carry the exact labels/values required by the matchers?
- Do child routes inherit `receiver`, `group_by`, and timings from parent routes as intended?
- Is `continue: true` needed to send an alert to multiple receivers? Enable only when fan-out is intentional; otherwise it can create duplicate pages.
- Is there a fallback route for alerts missing `team`, `service`, or `severity`?
- Do any routes still point to retired receivers, webhooks, or on-call schedules?

Do not fix a route merely by editing matchers without inspecting actual alert labels. A syntactically valid route can still match zero real alerts.

## 5. Update Receivers, Schedules, and Escalation Together

An accurate route pointing to an unmonitored receiver still causes lost alerts. During an ownership transfer, review all of these together:

1. **Receiver:** are the receiver name, endpoint, email group, chat channel, or pager integration still active?
2. **On-call schedule:** does the new schedule have accurate primary, secondary, holidays, and timezone?
3. **Escalation policy:** if primary does not ACK, who gets called next? Is the old team still left in the escalation chain?
4. **ACK/response targets:** do acknowledgement and response deadlines match the new policy and severity?
5. **Fallback channel:** if the webhook/pager fails, does a backup channel or central on-call receive it?
6. **Access:** does the new team have necessary permissions for dashboards, logs, traces, runbooks, deployments, and incident tools?

Do not delete old receivers or schedules until confirming no production alerts still route to them. Conversely, do not leave old receivers active indefinitely if the previous team is no longer accountable; set a transition end date and an approver.

## 6. Handle Different Types of Organizational Changes

### Team Rename

If only the display name changes, you can keep the technical `team` identifier unchanged and update the display name in the on-call system. That minimizes edits to alert rules and routes. If the technical identifier changes too, update producers, route matchers, receivers, and dashboards in sync before the effective date.

### Merging Two Teams

Determine which new team takes responsibility for each service rather than assuming every service from both former teams moves to one owner. You can use a shared receiver initially, but preserve service-level categorization so you know who owns each component.

### Splitting One Team into Multiple Teams

Partition service ownership first, then split routes. Never keep routing by the old team name expecting recipients to figure out which service belongs to which new squad. For unassigned services, use a fallback and a time-bound interim owner.

### Transferring a Service Between Teams

Hand off runbooks, dashboards, access permissions, dependency maps, on-call schedules, and active alerts. Run a confirmed test page with the receiving team before flipping production routing completely.

### Changing On-Call Providers or Platforms

Verify receiver mappings, webhook authentication, retries, rate limits, ACK status sync, resolved notifications, and escalation. An HTTP 2xx from an intermediate webhook does not guarantee a responder received the page; verify all the way to the end channel.

## 7. Cut Over Safely Using a Parallel Stage

For critical services, do not flip all routing in one shot without verification. Use a staged workflow:

1. **Prepare:** build inventory, confirm new owners, receivers, schedules, escalation, access, and effective date.
2. **Pre-configure:** add new receivers/routes and validate syntax without removing old paths yet.
3. **Test in staging:** emit representative alerts for each service/severity and verify recipients.
4. **Controlled shadow or dual delivery:** briefly send a copy to the new team or use a test receiver; mark it clearly as a test to avoid confusion with real incidents.
5. **Cut over production:** update owner labels/routes in small batches or service groups.
6. **Verify:** check notification delivery, ACK, escalation, and runbook access.
7. **Retire old paths:** remove legacy routes/receivers/schedules only after no alerts need forwarding and the new owner confirms takeover.
8. **Monitor post-cutover:** watch misroutes, unowned alerts, missed ACKs, and duplicate notifications over several on-call rotations.

If pages go to the wrong team or go unacknowledged, roll back the route to the verified path, keep any open incident active, and fix the mapping before trying again. Do not consider successful notification delivery sufficient on its own; confirm an accountable person accepted ownership.

## 8. Test the Routing Matrix

Create a test suite covering combinations of `service`, `team`, `severity`, and `environment`:

| Service/team label | Severity | Expected outcome |
|---|---|---|
| `checkout` / `commerce-platform` | `page` | Commerce Platform on-call receives page |
| `checkout` / `commerce-platform` | `ticket` | Commerce Platform work queue receives ticket |
| `identity` / `identity` | `page` | Identity on-call receives page |
| Production service with unregistered `team` | `page` | Central fallback receives and assigns owner |
| Alert missing `team` | `page` | Fallback receives; metric or report records missing metadata |
| Any production service | `info` | Appropriate informational channel, no after-hours paging |
| Staging service | `page` | Staging route or test channel, does not disturb production on-call |

For each test, verify:

- The actual route and receiver selected.
- Notification content shows accurate service, severity, environment, and runbook.
- The right on-call schedule receives the page in the current timezone.
- ACKs are recorded and escalation stops or proceeds per policy.
- On missed ACK, escalation moves to an active backup person/team.
- Resolved notifications go to the right receiver if enabled.
- No unintended duplicate pages occur due to `continue`, multiple routes, or dual delivery.

You can use test alerts with dedicated labels like `alertname="RoutingOwnershipTest"`, `environment="staging"`, and `severity="ticket"` to verify beforehand. For production, use announced, monitored drills rather than generating test alerts that might be mistaken for real outages.

## 9. Common Mistakes After Reorganization

| Mistake | Consequence | Fix |
|---|---|---|
| Renaming a receiver without updating routes | Alerts route to non-existent or unused receiver | Check receiver references and run config tests |
| New team has an on-call schedule without permissions | Responders can ACK yet cannot investigate or remediate | Verify dashboard, runbook, log, and operational permissions before cutover |
| Alerts still emit the old `team` | New routes fail to match; pages fall into fallback or get missed | Update label sources or support time-bound aliases |
| General route placed before specific route | Alerts get captured by the wrong branch | Put specific routes first and check `continue` semantics |
| No fallback for missing owners | Alerts fail to reach an accountable team | Create a monitored fallback receiver with handling SLAs |
| Deleting old schedule too early | Alerts still on old routes have no responder | Retire only after verifying zero remaining dependencies |
| Keeping both routes running indefinitely | Duplicate pages and unclear primary owner | Set an expiration date on dual delivery, confirm, then shut down old path |
| Escalation still pages people who switched teams | Wastes response time and creates noise | Audit the entire escalation chain, not just primary schedules |
| Using personal names in labels | Routing breaks on staff changes and increases cardinality | Route by team/service; let schedules manage individuals |

## 10. Monitor Routing Quality After Changes

In the first weeks following a reorganization or ownership transfer, monitor:

- **Misroute rate:** share of alerts sent to a team that does not own the service.
- **Unowned alert count:** number of alerts lacking an owner or hitting fallback.
- **No-ACK/escalation rate:** share of pages unacknowledged on time or forced to escalate.
- **Delivery failure:** failed notifications caused by receivers, webhooks, permissions, or integrations.
- **Duplicate page rate:** duplicate pages from parallel routes or unintentional fan-out.
- **Time to acknowledge:** duration from page send to valid ACK, broken down by service/team/severity.
- **Runbook access failure:** times a receiving team cannot access required docs or tools.

Review both live alerts and drill results. A routing rule can look right on paper yet fail in production because a label was dropped, a schedule was un-updated, or a receiver never reached end devices.

## 11. Routing Handoff Checklist

Before the effective date of the change:

- [ ] Inventoried services alongside old and new owners.
- [ ] Every production service has a clear primary and backup owner.
- [ ] Label conventions for `service`, `team`, `severity`, and `environment` are aligned.
- [ ] Alert sources are updated or covered by a time-bound transition alias plan.
- [ ] Specific routes, parent/child routes, and matcher order have been reviewed.
- [ ] Fallbacks exist for unknown owners/labels.
- [ ] New receivers, endpoints, and integrations have been tested.
- [ ] On-call schedules, primary/secondary, and escalation chains are updated.
- [ ] The new team has access to dashboards, runbooks, logs, traces, and incident tools.
- [ ] Tested page, ACK, escalation, resolved, and delivery failure paths.
- [ ] Dual delivery (if used) has a goal, owner, and end date.
- [ ] Legacy routing paths are removed only after the new owner confirms takeover.

After cutover, document the approver, effective timestamp, test results, and rollback plan. When ownership changes again, follow the same inventory and verification process rather than hot-patching individual routes without an ownership map.

Reviewing routing during organizational changes is about keeping an unbroken chain of accountability. When service owners, labels, routes, receivers, schedules, escalation, and access permissions are updated in lockstep, alerts continue reaching the right people, getting acknowledged, and enabling effective incident response throughout the transition.
