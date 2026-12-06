# Distinguishing Terminating Routes from Continue-Matching Routes

In Alertmanager, a single alert can match multiple routes in the routing tree. If the first matching route stops evaluating sibling routes, the alert only follows that branch. If the route is configured with `continue: true`, Alertmanager keeps evaluating subsequent sibling routes; the same alert can then be sent to multiple receivers. These two behaviors serve different purposes: stopping selects one primary handling path, while continuing fans out to additional groups that also need the alert.

Misunderstanding `continue` easily causes two kinds of errors. Setting `continue: false` on a route too early can prevent alerts from reaching a coordination team or escalation receiver. Setting `continue: true` too broadly can send one alert to many unnecessary receivers, generating duplicate notifications and increasing on-call load.

## Learning Objectives

After this lesson, learners can:

- Describe how Alertmanager traverses the route tree in order.
- Distinguish the default stop-after-match behavior from `continue: true`.
- Determine when an alert should go to one primary receiver and when it needs to fan out to multiple receivers.
- Order specific routes before general routes and design clear fallbacks.
- Understand inheritance relationships between parent and child routes.
- Test a route tree to detect alerts blocked prematurely, sent in duplicate, or falling into the default receiver unexpectedly.

## 1. How Does the Route Tree Work?

Alertmanager uses a route tree. The root route receives all alerts and typically defines a default receiver along with shared settings like `group_by`, `group_wait`, `group_interval`, and `repeat_interval`. Child routes can narrow alerts by labels such as `service`, `team`, `environment`, or `severity`.

Matchers within a single route are combined with logical AND: an alert must satisfy all matchers for the route to match. Sibling routes are evaluated in the order they appear in the configuration. When a child route matches, the default behavior is to stop evaluating subsequent sibling routes at the same level. If that route sets `continue: true`, Alertmanager continues checking sibling routes after it.

You can picture the basic flow as:

```text
Alert arrives at root route
       |
       v
Evaluate child routes in config order
       |
       v
Does route match all matchers?
       | No
       +----------------------> Evaluate next sibling route
       |
      Yes
       |
       v
Select matching route branch / evaluate its children
       |
       v
continue = true?
   | Yes                   | No (default)
   v                       v
Evaluate next sibling      Stop evaluating sibling
route                      routes at this level
```

The diagram illustrates the stop/continue rule between sibling routes. If a matching route has child routes, Alertmanager also evaluates the children of that branch; when no child route matches, the parent route's receiver is used per inherited configuration.

## 2. `continue: false` — Select One Appropriate Route and Stop

If `continue` is not declared, its default value is `false`. When a child route matches, Alertmanager does not evaluate subsequent sibling routes at the same level.

Example:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - severity="page"
      receiver: incident-coordination
```

For an alert with `service="checkout"` and `severity="page"`, the first route matches and routes the alert to `checkout-oncall`. Because the first route stops by default, the second route is not evaluated for this alert. A page alert from another service does not match the first route, so it proceeds to the second route and is sent to `incident-coordination`.

This is the right choice when the first route represents the primary handling path and there is no need to send the same alert to other sibling routes. For example, an alert is handed to the owning team and no other receiver needs a copy.

## 3. `continue: true` — Allow Matching Additional Sibling Routes

When a route matches and has `continue: true`, Alertmanager continues evaluating subsequent sibling routes at the same level. If the alert also matches a later route, that later route can send notifications to its corresponding receiver.

Example:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
      continue: true

    - matchers:
        - severity="page"
      receiver: incident-coordination

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

A checkout page alert matches the first route and is sent to `checkout-oncall`. Due to `continue: true`, Alertmanager checks the second route; since the alert also has `severity="page"`, it is sent to `incident-coordination`. The second route does not declare `continue`, so sibling evaluation stops there. A page alert from another service misses the first route but matches the second, so it only goes to `incident-coordination`.

This is an intentional fan-out pattern: the owning team receives the alert to remediate it, while incident coordination receives a notification for situational awareness. Use this only when both receivers have clear responsibilities and the notification content is useful to each group.

## 4. `continue` Only Controls Sibling Route Evaluation

`continue: true` does not mean:

- Re-running the PromQL query or re-evaluating the alert.
- Resending notifications on a `repeat_interval` cycle.
- Bypassing the matchers of subsequent routes.
- Automatically descending into every child route across other branches in the tree.
- Guaranteeing delivery to receivers; it only allows routing evaluation to keep checking sibling routes.

`continue` takes effect at the route level where it is declared. A child route inside a nested branch can have its own `continue` to control its own siblings. Do not infer that `continue: true` on a parent route automatically causes all child routes or routes at other levels to continue matching.

Nested route tree example:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
      receiver: checkout-default
      routes:
        - matchers:
            - severity="page"
          receiver: checkout-oncall
        - matchers:
            - severity="warning"
          receiver: checkout-ticket

    - matchers:
        - severity="page"
      receiver: incident-coordination
```

For a checkout page alert, the `service="checkout"` branch is selected and the child route `severity="page"` sends to `checkout-oncall`. That child route does not declare `continue`, so sibling evaluation inside the checkout branch stops after matching. At the same time, the parent route `service="checkout"` at the root level does not declare `continue` either, so after processing the checkout branch, Alertmanager does not evaluate the root-level sibling route `incident-coordination`. If the goal is to also notify coordination, `continue: true` must be placed on the root-level `checkout` parent route; `continue` on a child route only controls siblings inside the checkout branch.

## 5. Order Specific Routes Before General Routes

The route tree is evaluated in order. A general route placed first can match and stop before a specific route is ever reached.

Error-prone configuration example:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - severity="page"
      receiver: general-page

    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
```

A checkout page alert matches the first route `severity="page"`. Since `continue` defaults to `false`, the checkout-specific route behind it is never evaluated. The alert goes to `general-page` instead of the checkout team.

Place specific routes before general routes:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - severity="page"
      receiver: general-page
```

When fan-out is not needed, the checkout-specific route matches and stops; remaining page alerts go to the general route. This is usually a clearer and more testable pattern.

## 6. Use `continue: true` for Intentional Fan-Out

Fan-out is useful when an alert needs to reach multiple groups for distinct roles. Examples:

- The service-owning team receives it to investigate and remediate.
- The incident coordination group receives it to track major incidents.
- A compliance or business operations group receives an informational copy when an event falls within their remit.

Before enabling `continue: true`, answer:

1. Does the additional receiver have a specific action or responsibility?
2. Does it need every matching alert, or only certain severities/services?
3. Will the notification duplicate the primary receiver or a parent route?
4. Could a single shared receiver with internal routing be used instead of sending multiple independent copies?
5. How will you test and measure the resulting notification volume after fan-out?

Do not use `continue: true` just to "be sure every route gets tried." Every added route must have a clear purpose and recipient.

## 7. Parent Routes, Child Routes, and Inherited Values

Child routes generally inherit settings from their parent route unless overridden. Inheritable settings include `receiver`, grouping, and notification timers. A child route can override `receiver` or specific attributes to apply them to a distinct group of alerts.

Example:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
      receiver: checkout-oncall
      group_by: [alertname, service, environment, region]
      routes:
        - matchers:
            - severity="page"
          receiver: checkout-page
        - matchers:
            - severity="warning"
          receiver: checkout-ticket
```

The `checkout` route inherits timing settings from the root but overrides `receiver` and `group_by`. The severity routes inside inherit settings from the `checkout` route unless overridden further. When reading a route, trace back up to the parent to understand the effective configuration.

Do not look at a single route in isolation and assume the receiver or group settings are set directly on it. Inspect the entire branch from root to target route.

## 8. Fallback Receivers and General Routes

The root route should have a default receiver to handle alerts matching no child route. Fallbacks should not become the destination for alerts caused by miswritten specific routes.

A structure might look like:

```yaml
route:
  receiver: default-triage
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - service="search"
        - severity="page"
      receiver: search-oncall

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Monitor alerts entering the fallback. If many critical production alerts fall into `default-triage`, `service`/`severity` labels may be missing or specific routes may be undeclared. Fallbacks need an owner and regular review; never leave the default receiver as an unattended mailbox.

## 9. Avoid Duplicates and Uncontrolled Fan-Out

One alert can be routed to multiple receivers when routes have `continue: true`. This is fan-out, not a deduplication bug. Different receivers may need independent notifications; however, if two routes deliver to the same channel or the same group of people, notifications can duplicate.

To keep it under control:

- Diagram the route tree and record the final receiver(s) for each alert type.
- Identify which routes stop, which continue, and why.
- Check whether the same alert can reach the same receiver via multiple branches.
- Review `group_by` and group settings so notifications contain the right scope.
- Use inhibition for source-alert / secondary-symptom relationships when appropriate; do not use fan-out to simulate inhibition.
- Monitor notification counts by receiver and `alertname` after deployment.

Deduplication in Alertmanager manages repeated notifications for the same group/receiver based on state and send schedule. It does not automatically decide that two different receivers are duplicates, because each receiver can serve a distinct purpose.

## 10. Combined Example: Owning Team and Incident Coordination Receive Together

Suppose all page alerts must go to the service-owning team. Checkout page alerts must also go to the incident coordination group for tracking. Warning alerts only create tickets for the owning team.

```yaml
route:
  receiver: default-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
      continue: true

    - matchers:
        - severity="page"
      receiver: incident-coordination

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Expected outcomes:

| Alert | Receiving receiver(s) |
|---|---|
| checkout + page | `checkout-oncall` and `incident-coordination` |
| search + page | `incident-coordination` |
| checkout + warning | `service-ticket` |
| search + warning | `service-ticket` |
| alert matching no child route | `default-triage` |

This example assumes labels have standardized values and the receivers exist. If only checkout pages should go to two receivers, the configuration above meets that goal. If search pages should go only to `search-oncall`, add a search-specific route before the general page route and decide whether to fan out to incident coordination.

## 11. Testing the Route Tree

Do not just check that YAML is valid. Verify that each label combination reaches the right receiver and stops or continues at the right point.

A useful test matrix:

| Alert data | Expected outcome |
|---|---|
| checkout / production / page | `checkout-oncall`; plus coordination receiver if route has `continue` |
| checkout / production / warning | `checkout-ticket` or `service-ticket` per design |
| search / production / page | `search-oncall` or `general-page`, not caught by checkout route |
| checkout / staging / page | Staging receiver or staging fallback; does not automatically enter production route |
| service without dedicated route / page | `general-page` or default per policy |
| Missing `service` label | Expected fallback/route; must be observed and handled |

For each case, check:

1. Which matchers match and which do not?
2. Which route is selected first?
3. Is `continue` on that route `false` or `true`?
4. Which sibling routes are evaluated next?
5. Which final receiver(s) are selected, and how many notification groups are created?
6. Does the notification content include the proper service, severity, owner, and links?

Use Alertmanager config-checking tools, a staging environment, or test receivers. After deploying, monitor actual notifications to detect fallback leaks, overly broad fan-out, or duplicate alerts.

## 12. Common Mistakes

- **General route placed before specific route:** the first route matches and stops, keeping the service-specific route from ever being evaluated. Order specific routes first.
- **Omitting `continue` while expecting fan-out:** the first route stops by default. Set `continue: true` on the exact route that needs to continue.
- **Putting `continue: true` on an overly broad route:** many alerts hit a series of receivers. Tighten matchers and enable continue only for purposeful fan-out.
- **Interpreting `continue` as continuing across the whole tree:** the flag only controls evaluating sibling routes at that level. Inspect nested branches separately.
- **No default receiver:** alerts matching no child route may fail to reach a properly monitored destination. Define an owned fallback.
- **Ignoring inheritance from parent routes:** effective receiver or group settings differ from expectations. Read the full branch from root.
- **Multiple routes sending to the same receiver:** the same alert can generate duplicate notifications across branches. Check receivers and group behavior.
- **Using fan-out instead of inhibition:** secondary symptoms still fire despite a source alert. Use inhibition when causal/scope relationships are clear.
- **Not testing alerts with missing labels:** routes can drop into fallback or unexpected branches. Add edge cases to the test matrix.

## 13. Checklist Before Putting Routing into Production

- [ ] Root route has an actively monitored default receiver.
- [ ] Matchers on each route accurately reflect service, environment, severity, and owner.
- [ ] Specific routes are placed before general routes at the same level.
- [ ] Identified which routes stop by default and which require `continue: true`.
- [ ] Fan-out is intentional, with clear responsibilities on additional receivers.
- [ ] `continue` is placed at the right route level; nested branches have been reviewed.
- [ ] Receiver and group settings inherited from parent routes are understood.
- [ ] No broad route accidentally blocks specific routes behind it.
- [ ] No fan-out unintentionally sends the same alert to the same receiver via multiple branches.
- [ ] Tested page, warning, multiple services, multiple environments, and missing labels.
- [ ] Verified actual receivers, notification groups, and message content.
- [ ] Monitored alerts hitting fallback and notification volume by receiver.

### Practice Exercise

A route tree has the configuration:

```yaml
route:
  receiver: default
  routes:
    - matchers:
        - severity="page"
      receiver: general-oncall
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
    - matchers:
        - team="payments"
      receiver: payments-team
      continue: true
```

An incoming alert has labels `service="checkout"`, `severity="page"`, `team="payments"`.

Answer:

1. Which receiver does the alert reach with the current configuration?
2. Why is the checkout-specific route not evaluated?
3. If you want the alert to reach both `checkout-oncall` and `payments-team`, how must the order and `continue` be changed?
4. Does the alert need to be sent to `general-oncall`? Explain based on operational goals.

**Suggested answer:** Currently, the alert matches the first route `severity="page"`, goes to `general-oncall`, and stops because `continue` defaults to `false`. The checkout-specific and payments-team routes are not evaluated. To send to checkout and payments, place the checkout-specific route first and configure `continue: true`; the `payments-team` route behind it will then also be evaluated. You can remove the `general-page` route from this branch or place it later per policy; only include `general-oncall` if that group has a real notification role, avoiding unnecessary fan-out.

## Conclusion

Routes stop evaluating sibling routes by default after a match; `continue: true` allows the alert to continue matching subsequent sibling routes at the same level. Use stopping to select a primary handling path and continuing for intentional fan-out to groups that need the same alert. Place specific routes before general routes, understand configuration inheritance from parent routes, and keep an owned fallback. Finally, test each label combination to confirm alerts reach the right receiver without premature blocking or unintended duplicates.
