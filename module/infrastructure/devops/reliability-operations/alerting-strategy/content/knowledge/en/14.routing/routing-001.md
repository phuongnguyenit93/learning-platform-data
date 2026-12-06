# Designing a Routing Tree by Service, Team, and Environment

An alert is only useful when it reaches the right person, through the right channel, and with the appropriate level of response. If a production alert for checkout is sent to a staging channel, the on-call team may miss an incident. If every alert goes to a single shared receiver, recipients have to find the owner themselves. If an alert unexpectedly matches multiple route branches, it can generate duplicate notifications or be routed to a team that is not responsible.

In the DEVOPS_ALERTING_STRATEGY module, the Alertmanager routing tree connects labels on an alert to a receiver and notification policy. Good design starts from the service ownership model, environment separation, severity, and blast radius. Only then should you organize parent/child routes, matcher order, group labels, timing settings, and fallback paths.

This lesson focuses on how to design a routing tree that is easy to understand, has clear fallbacks, and can be tested using representative label sets. The goal is that when an alert fires, operators can determine why it went to that receiver and which team needs to act.

## 1. Routing Answers Who Receives the Alert

Prometheus evaluates rules and sends alerts to Alertmanager. Alertmanager uses labels to select a route, group alerts, apply inhibition or silences, and then deliver notifications to a receiver. Routing does not determine whether an alert is valid; it decides where the notification is sent after the alert has been created.

A simple processing flow:

~~~text
Prometheus alert rule
        |
        v
Alert labels
(service, team, environment, severity, region)
        |
        v
Alertmanager route tree
        |
        +--> select receiver
        +--> select group_by and send timing
        +--> apply inhibition / silence
        |
        v
Notification receiver
        |
        v
On-call / ticket / chat / email
~~~

The route tree needs to answer:

- Which environment does the alert belong to: production, staging, or development?
- Which service is alerting, and which team owns that service?
- Does the severity require a page, a ticket, or just a notification?
- Does the alert need to be split by region or failure domain?
- If no specific route matches, which default receiver will accept it?
- If the primary receiver fails, what fallback path or escalation mechanism exists?

Do not treat the default receiver as a dumping ground for every alert with an unknown owner and ignore it. It must have a person or process responsible for reviewing unmatched alerts; otherwise, the fallback just turns routing errors into an unattended queue.

## 2. Start from the Ownership Model and Response Policy

Before writing YAML, build a mapping table between service, environment, team, and response level. This is the operational contract that the route tree will enforce.

Example:

| Environment | Service / team | Severity | Receiver | Response |
|---|---|---|---|---|
| production | checkout / payments | page | payments-oncall | Wake on-call, acknowledge quickly |
| production | identity / identity | page | identity-oncall | Wake the Identity team |
| production | any service with an owner | warning | service-ticket | Create ticket or send to ops channel |
| staging | any service | page/warning | staging-chat | Notify in test channel |
| development | any service | any level | dev-notifications | Do not page production on-call |
| any environment | alert without valid owner | any level | routing-fallback | Review and fix metadata |

This table is only an example. Each organization needs to agree on a severity vocabulary, on-call hours, acknowledgement SLAs, escalation policies, and ticket destinations. A route is only accurate when actual labels and receiver lists are maintained alongside service ownership.

Determine who is responsible for each service before creating routes. If multiple services belong to the same team, they can share a receiver. If one service has multiple responsible teams by region or function, define an additional dimension that can distinguish the owner.

## 3. Standardize Labels as Input to the Route Tree

Alertmanager routes based on labels. Therefore, the label schema must be stable and consistently attached to alert instances.

A commonly useful set of labels:

| Label | Meaning | Example |
|---|---|---|
| service | Logical service generating the alert | checkout |
| team | Owning team code | payments |
| environment | Environment | production |
| severity | Response level | page, warning, info |
| region | Serving or deployment region | ap-southeast-1 |
| cluster | Infrastructure cluster | prod-asia-01 |
| route_group | Business flow | payment, login, search |

Example alert:

~~~yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
  region: ap-southeast-1
~~~

Use values from a finite, standardized set of conventions that do not change per deployment. Do not use pod UIDs, request IDs, emails, dynamic URLs, or arbitrary user values as routing labels.

Labels can come from PromQL query results, the `labels` section in an alert rule, and Prometheus external labels. Understand which source provides each value to avoid defining the same label in multiple places with different meanings. In particular, an alert rule can overwrite a label of the same name from the expression; inspect the actual output labels before wiring them into routes.

### Required Metadata

Labels used for routing should have clear requirements regarding which are mandatory:

- Production alerts must have `environment`.
- Alerts requiring a page must have a valid `severity`.
- Team-owned alerts must have a `team` or a `service` that can map to an owner.
- Alerts requiring regional separation must have a valid `region` or `cluster`.
- Label values must belong to the agreed vocabulary.

If a label is missing, the specific route may not match. A fallback route will catch the alert, but operations still needs to detect the broken metadata and fix it at the source. Do not guess the team from the pod name or service name if there is no managed ownership table.

## 4. Understand the Alertmanager Route Tree Structure

A route configuration has one root route and may contain child routes. The root route is the starting point for all alerts, must have a default receiver, and must not set matchers to filter only a subset of alerts.

Minimal example:

~~~yaml
route:
  receiver: platform-fallback
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
~~~

Alerts are evaluated from the root down through child routes. A child route is only evaluated if its parent route matched. When a child route matches, Alertmanager continues descending into its own child routes if any exist. If no child route matches, the configuration of the current route applies.

Attributes such as `receiver`, `group_by`, `group_wait`, `group_interval`, and `repeat_interval` can be inherited from the parent route if the child route does not override them. Thus, the parent route can define a common policy while child routes only declare what differs.

A child route that does not declare a receiver uses the receiver inherited from its parent. This is useful when a branch only needs to change `group_by` or notification timing. However, to avoid misunderstandings, keep the tree shallow and explicitly state the receiver on branches that have distinct delivery policies.

## 5. Route Order and the Meaning of `continue`

Child route order is critical when matchers can overlap. By default, after a child route matches, Alertmanager stops evaluating subsequent sibling routes at the same level. If that route has `continue: true`, evaluation of sibling routes continues.

Place specific routes before general routes. For example, a dedicated route for checkout should come before a general production page route.

~~~yaml
route:
  receiver: platform-fallback
  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default
      routes:
        - matchers:
            - 'service="checkout"'
            - 'severity="page"'
          receiver: checkout-oncall

        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall

        - matchers:
            - 'severity="page"'
          receiver: platform-oncall
~~~

In the production branch, a checkout page alert matches the `checkout-oncall` route first. Because this route does not set `continue: true`, subsequent sibling routes are not evaluated for that alert. Other production page alerts can fall through to the general page route.

If an alert needs to be sent to multiple receivers, `continue` can be used intentionally:

~~~yaml
route:
  receiver: platform-fallback
  routes:
    - matchers:
        - 'environment="production"'
        - 'severity="page"'
      receiver: service-oncall
      continue: true

    - matchers:
        - 'environment="production"'
        - 'severity="page"'
      receiver: incident-coordination
~~~

In this example, a production/page alert can be sent to both `service-oncall` and `incident-coordination`. This intentionally creates multiple notifications; confirm that both receivers need the same alert and will not create two independent incidents. If you do not need to send to multiple places, do not enable `continue` just to "make sure" the alert is handled.

Do not use `continue` to compensate for a confusing route tree. Before adding it, clearly document which alerts need to traverse multiple branches, why multiple receivers are required, and how receiving systems will deduplicate them.

## 6. Design the Tree in Order of Environment, Team, and Severity

An easy-to-manage structure typically splits by environment first, then by owner/service, and finally by severity or handling type. Example:

~~~yaml
route:
  receiver: routing-fallback
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default
      routes:
        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s
          group_interval: 2m
          repeat_interval: 1h

        - matchers:
            - 'team="identity"'
            - 'severity="page"'
          receiver: identity-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s

        - matchers:
            - 'severity="warning"'
          receiver: production-tickets

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
      group_wait: 2m
      group_interval: 10m
      repeat_interval: 8h

    - matchers:
        - 'environment="development"'
      receiver: dev-notifications
~~~

This configuration reflects several decisions:

- The root route has a fallback receiver for alerts that do not match a specific branch.
- Production is separated from staging and development.
- Payments and Identity pages go to their respective on-call schedules.
- Production warnings go to the ticket receiver.
- Staging and development do not wake production on-call schedules.
- Checkout/Payments has its own grouping and notification timing policy.

This example is only a reference skeleton. If a service lacks a `team` label or has a severity outside the vocabulary, the alert will not match a specialized route and may go to an inherited receiver or fallback. Metadata checks are needed to keep those cases from being overlooked.

## 7. When to Route by Service vs. by Team?

Service and team are two different dimensions:

- Service identifies the system or function that has an SLI/SLO.
- Team identifies who is responsible for handling it.
- One team can own multiple services.
- One service can have multiple handling teams by region or component.

You can choose between two approaches:

**Route directly by team:** suitable when alerts always have a reliable `team` label and ownership is centrally managed. The route tree stays compact as the number of teams grows.

**Route by service:** suitable when you want to map service to owner inside Alertmanager or when a service has its own policy. However, the route tree can become long if you have to declare each service individually.

A hybrid model is often practical: use service-specific routes for critical exceptions, then use a general team route for the rest. For example, checkout needs a Payments receiver with `group_by` including `region`, while other services owned by Payments use a shared receiver.

Do not let `service` labels and `team` labels conflict. If `service=checkout` but `team=identity`, determine which route takes precedence and detect incorrect metadata. A specific service route placed before a general team route can handle exceptions, but tests are needed to prove it.

## 8. Separate Production and Non-Production Clearly

Environment usually determines the receiving channel and response level. A staging alert must never accidentally reach a production receiver just because it has `severity=page`. Conversely, a production alert missing `environment` must not silently go to a development channel.

Principles:

- Put the `environment` matcher on top-level branches.
- Define separate receivers for production, staging, and development.
- Have a fallback for missing or invalid environments.
- Never let a staging route inherit a production page receiver.
- Use a standard vocabulary such as `production`, `staging`, `development`.
- Inspect external labels and alert rule labels to avoid overwriting the environment value.

You can create a dedicated route for alerts missing `environment` if the system has a clear way to represent it. However, matchers on an empty value can also match a missing label; understand matcher semantics and test before applying. A more durable approach is to validate metadata at the source and maintain a dedicated dashboard/alert for alerts without an environment.

If environments run independent Alertmanager instances, infrastructure-level separation can serve as an additional safeguard. Even so, labels and routes still need to be consistent so notifications reach the right destination.

## 9. Choose Receivers and Design Fallbacks

A receiver is the configuration name for one or more notification integrations. Receiver names should reflect operational purpose, such as `payments-oncall`, `production-tickets`, `staging-chat`, or `routing-fallback`.

Example receiver declaration:

~~~yaml
receivers:
  - name: routing-fallback
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/routing-fallback-url
        send_resolved: true

  - name: payments-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/payments-oncall-url
        send_resolved: true

  - name: identity-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/identity-oncall-url
        send_resolved: true

  - name: production-tickets
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/production-ticket-url
        send_resolved: true

  - name: staging-chat
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/staging-chat-url
        send_resolved: true

  - name: dev-notifications
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/dev-notifications-url
        send_resolved: true
~~~

The URL file paths are examples only; verify the integrations and configuration fields supported by the running Alertmanager version. Do not commit webhook URLs, tokens, or credentials directly into the repository. Use a secret store, mounted secret files, or the platform's credential management mechanism.

The fallback receiver needs an owner and a review process. An alert landing in fallback may be due to a missing `team` label, a new service without a route yet, or a misspelled severity. Track the number of alerts hitting fallback and fix metadata/routes, rather than letting fallback become a permanent default destination for every type of alert.

## 10. Design `group_by` to Match the Receiver

Routing decides the receiver; grouping decides which alerts are combined into a notification group within the route. These two parts should be designed together.

Examples:

- On-call by service and region: `group_by` may include `alertname`, `service`, `region`.
- Ticket channel by service: `group_by` may include `alertname`, `service`, `environment`.
- Platform channel receiving multiple services: `group_by` may include `alertname`, `team`, or `cluster` if those dimensions help the recipient act.
- System-wide summary notification: only use broad keys when the template still clearly lists each service and scope.

Do not group by `pod`, container ID, or request ID if they create too many notifications. Conversely, omitting `region` when the on-call team needs regional failover can hide critical information.

Group labels must exist in the alert output. If PromQL has already aggregated away `region`, adding `region` to `group_by` cannot restore it. Check output labels before testing routes.

## 11. Tune Notification Timing by Response Level

Timing attributes are typically inherited from the parent route and can be overridden on child routes:

- `group_wait`: how long to wait before sending the first notification for a new group.
- `group_interval`: how long to wait before sending the next update notification when a group changes.
- `repeat_interval`: how long to wait before re-notifying if the group is still firing.

For example, production pages can use a short `group_wait` for fast notification; staging can wait longer to bundle multiple test alerts. However, these timers do not replace Prometheus `for`. Total latency also includes scrape interval, rule evaluation interval, Pending duration, `group_wait`, and receiver latency.

Do not set `repeat_interval` too short, causing the on-call person to receive repeated notifications with no new information. Do not set it too long either if a page is still firing and needs policy-based reminders. Choose timings based on severity, acknowledgement capability, and escalation mechanisms.

## 12. Route by Severity Without Losing Ownership

Severity usually determines the channel and response speed, while `team`/`service` determines who owns the problem. The route tree needs to combine both.

Example:

~~~yaml
routes:
  - matchers:
      - 'team="payments"'
      - 'severity="page"'
    receiver: payments-oncall

  - matchers:
      - 'team="payments"'
      - 'severity="warning"'
    receiver: payments-ticket

  - matchers:
      - 'team="payments"'
      - 'severity="info"'
    receiver: payments-chat
~~~

If an alert has `severity=page` but is missing `team`, it will not match the Payments branch. Fallback must catch it and help uncover the metadata error. Do not route every unowned page to an arbitrary on-call schedule.

Use a finite, validated severity vocabulary. For example: `page`, `warning`, `info`. Do not mix `critical`, `urgent`, `P1`, and `page` without a formal mapping. A misspelled severity label can send an alert to the default route or an inappropriate receiver.

## 13. Multi-Receiver Routing and Avoiding Duplicate Notifications

Some alerts need to reach both the owning team and an incident coordination group. You can use `continue` on the appropriate route or a receiver integration with multiple delivery configs. This decision needs to distinguish between:

- Sending the same alert to two channels of the same team.
- Sending to the owning team and an incident coordination group.
- Sending to on-call and creating a ticket simultaneously.
- Sending to a backup receiver when the primary receiver fails.

`continue: true` allows evaluation of sibling routes to continue after the current route matches. It is not a failover mechanism if the primary receiver fails. If two groups need the same alert, configure both routes explicitly and ensure the receivers handle intentional duplicate notifications. If you need a fallback when a receiver does not respond, use the escalation/notification policy of the receiving system or appropriate on-call platform.

Do not assume Alertmanager automatically switches to a sibling route when a webhook receiver errors. Routing is determined by labels and the route tree; retries and delivery errors are separate from route selection.

## 14. Active Schedules and Maintenance Windows

Alertmanager supports active time intervals and mute time intervals on routes in versions that provide this feature. They control when a route is allowed to send notifications or is temporarily muted; they do not change alert state and do not replace silences for a specific maintenance window.

Conceptual example:

~~~yaml
time_intervals:
  - name: business-hours
    time_intervals:
      - weekdays: ["monday:friday"]
        times:
          - start_time: "09:00"
            end_time: "17:00"
        location: "Asia/Ho_Chi_Minh"

route:
  receiver: production-tickets
  routes:
    - matchers:
        - 'severity="warning"'
      receiver: business-hours-ticket
      active_time_intervals:
        - business-hours
~~~

Time configurations must be checked against the Alertmanager version's schema and operational timezone. Do not put a business-hours schedule on critical pages if policy requires 24/7 on-call. When a route is inactive, understand how notifications are handled under your version and configuration semantics; do not use schedules to hide a page that requires immediate action.

For specific maintenance, a silence with explicit matchers and `endsAt` is usually more suitable than a recurring mute interval. Avoid creating overly broad mute schedules that suppress independent alerts.

## 15. Common Mistakes When Designing a Route Tree

| Mistake | Consequence | Remediation |
|---|---|---|
| Root route lacks a suitable receiver | Alerts have no default destination | Set an owned fallback receiver |
| Production and staging routes overlap | Alerts go to wrong channel or multiple destinations | Separate `environment` branches clearly |
| General route placed before specific route | Specialized branch is never evaluated | Place specific routes before catch-all routes |
| Unintentional use of `continue` | One alert traverses multiple receivers and creates duplicate notifications/incidents | Enable only when multiple destinations are required |
| Missing `team`/`service` label | Owner route fails to match | Standardize metadata and monitor fallback |
| Inconsistent severity vocabulary | Pages can fall into the default route | Use a standard value set and validate rules |
| Overly broad `group_by` | Unrelated situations get merged | Add `service`/`region`/`alertname` as needed |
| Overly granular `group_by` | Too many notifications | Remove `pod`/`instance` if no separate action exists |
| Treating `continue` as failover | Receiver fails without an alternative path | Use retry/escalation at receiver or on-call layer |
| Not testing the route tree | Valid syntax but wrong receiver selected | Test with representative label sets before rollout |

A good route tree does not need many levels. Each level should represent a real decision: environment, owner, severity, or handling scope. If a route does not change the receiver, group policy, or send timing, consider whether it is necessary.

## 16. Test Routes with Representative Label Sets

Before deploying, create test cases for common scenarios and edge cases:

| Label set | Expected receiver | Reason |
|---|---|---|
| production, checkout, payments, page | payments-oncall | Payment service page |
| production, identity, identity, page | identity-oncall | Identity service page |
| production, checkout, payments, warning | production-tickets or payments-ticket per policy | Warnings do not need to wake a page |
| staging, checkout, payments, page | staging-chat | Do not send staging pages to production on-call |
| development, identity, identity, warning | dev-notifications | Development environment notifications |
| production, new service, valid team, page | Team receiver or fallback per design | Verify service without dedicated route |
| production, checkout, missing team, page | routing-fallback | Incomplete metadata |
| missing environment, severity page | routing-fallback | Do not guess environment |

Also test cases where multiple routes match to verify `continue`. If an alert must go to two receivers, tests should confirm both receive the notification and do not create unexpected incidents.

You can use the Alertmanager tool:

~~~bash
amtool check-config alertmanager.yml
amtool config routes show --config.file=alertmanager.yml
amtool config routes test --config.file=alertmanager.yml service=checkout team=payments environment=production severity=page
~~~

Verify syntax and flags against the deployed `amtool` version. Route tests should run against multiple label sets, not just a single sample alert. Verify the receiver, group labels, and inherited or overridden timings.

## 17. Roll Out and Monitor Routing Changes

A route tree change can affect many services simultaneously. Roll out step by step:

1. Document the current route tree, receivers, and timing policies.
2. Inventory the labels currently emitted by alert rules.
3. Build the ownership table and target receivers.
4. Write the new routes, set up fallbacks, and check for matcher overlap.
5. Run `amtool check-config` and route tests in staging.
6. Send test alerts to test receivers.
7. Deploy the configuration using the supported reload mechanism.
8. Monitor which receiver alerts reach, fallback counts, notification failures, and acknowledgements.
9. Expand by service or environment once results are verified.
10. Keep the previous configuration and a tested rollback procedure ready.

After rollout, monitor:

- Number of alerts entering fallback.
- Notification counts per receiver.
- Page alerts not acknowledged on time.
- Duplicate notifications caused by route overlap or `continue`.
- Staging/development alerts mistakenly hitting production receivers.
- Services without an owner or with an invalid `team` label.
- Time from firing to notification and acknowledgement.

If production alerts go to the wrong place, prioritize restoring a known-working route and inspect actual labels. Do not mass-edit alert rules just to make a new route match before understanding the metadata source.

## 18. Route Tree Review Checklist

Before accepting a configuration, confirm:

- Does the root route have a default receiver and no filtering matchers?
- Does each environment have an appropriate branch and receiver?
- Does service/team ownership have a canonical source and stay up to date?
- Does severity use a consistent vocabulary?
- Are specific routes placed before general routes?
- Is `continue` enabled only when multiple receivers are needed?
- Does the fallback have an owner and monitoring?
- Does `group_by` retain enough `service`/`region`/`alertname` without creating excessive cardinality?
- Are `group_wait`/`group_interval`/`repeat_interval` suited to the response level?
- Do active/mute schedules avoid hiding pages that need 24/7 response?
- Are receiver secrets managed outside public configuration files?
- Have the route tree and multiple label sets been tested?
- Have real notifications been tested and confirmed with the right team?
- Is there a rollback plan and a responsible owner after deployment?

The routing tree is the responsibility map of the alerting system. When environment, service, team, and severity are standardized; routes are ordered by specificity; fallbacks have an accountable recipient; and every branch is tested with realistic labels, alerts reach the right place with the right response level. That helps on-call engineers start acting faster, reduces misrouted notifications, and keeps ownership clear as the system scales.
