# Controlling Rule Order and Overlapping Match Conditions

An alert can satisfy multiple routing conditions at the same time. For instance, a payment service alert may simultaneously match a route for `team="payments"`, a route for `severity="page"`, and a general route for all production alerts. Without controlling route order and how multiple matching matchers are handled, notifications can go to the wrong receiver, bypass the owning team, or be sent repeatedly to multiple channels.

In **DEVOPS_ALERTING_STRATEGY**, routing must deliver alerts based on service health, SLOs, and user impact to the right on-call team. This lesson explains how Alertmanager traverses the route tree, how matchers combine, sibling route ordering, `continue` behavior, configuration inheritance, and how to build safe fallbacks. The focus is on detecting and resolving overlapping match conditions before deployment.

## 1. Distinguish Alert Rule Order from Routing Order

Two types of rules are frequently confused:

- **Prometheus alerting rule:** evaluates a PromQL expression and generates alert instances when the condition holds.
- **Alertmanager route:** receives alerts sent to Alertmanager, inspects labels, and selects the receiver, grouping policy, and notification behaviors.

Route order in Alertmanager determines which routing branch is evaluated first when multiple routes match. That order does not change PromQL calculations or alert rule priority inside Prometheus.

For example, two alert rules `HighErrorRate` and `HighLatency` may fire together. Alertmanager receives both and applies the route tree to each alert. If both carry `team="payments"` and `severity="page"`, they can enter the Payments team's route and be grouped together depending on `group_by`.

Do not try to resolve receiver conflicts by reordering alert rule declarations. Fix the route tree, matchers, or alert labels.

## 2. Route Tree Structure

Alertmanager uses a route tree. The root route receives all alerts and must have a default receiver. Child routes can add conditions to narrow alerts down to more specific receivers.

A route can contain:

- `receiver`: notification destination.
- `matchers`: set of label conditions to match.
- `routes`: child routes.
- `continue`: whether to keep evaluating sibling routes after this route matches.
- `group_by`, `group_wait`, `group_interval`, `repeat_interval`: grouping and timing policies; child routes can inherit or override parent settings.
- `active_time_intervals` and `mute_time_intervals`: restrict when a route is active or temporarily mute notifications.

High-level diagram:

~~~mermaid
flowchart TD
    A[Root route] --> B{Child route 1 matches?}
    B -- Yes --> C[Evaluate route 1 and its children]
    C --> D{continue enabled?}
    D -- No --> Z[Stop sibling search]
    D -- Yes --> E[Check next sibling route]
    B -- No --> E
    E --> F{Next route matches?}
    F -- Yes --> G[Evaluate matched route]
    F -- No --> H[Continue to next sibling]
    G --> I[Receiver and grouping policy]
    H --> J[No further match]
~~~

The root route is the default scope. An alert must match a parent route before it can enter that parent's child routes. Both the parent's and child's conditions take effect together; child routes narrow the match scope further.

## 3. Sibling Route Order Determines the Outcome

Alertmanager evaluates child routes in declaration order. When a child route matches, the default behavior is to stop evaluating subsequent sibling routes after it. If the matching route sets `continue: true`, Alertmanager keeps evaluating subsequent sibling routes.

Therefore, specific routes should be placed before general routes whenever a general route could match the same alert.

Example with two routes:

~~~yaml
routes:
  - receiver: all-production
    matchers:
      - environment="production"

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

An alert with `environment="production"`, `team="payments"`, and `severity="page"` matches the first route. Since `continue` defaults to `false`, the `payments-oncall` route behind it is never evaluated. The alert goes to `all-production`, even though the `payments` route looks more specific.

A better ordering:

~~~yaml
routes:
  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"

  - receiver: all-production
    matchers:
      - environment="production"
~~~

Now the payments alert matches the specialized route first and stops there. Other production alerts that do not match the payments route continue to be evaluated and can route to `all-production`.

Ordering does not automatically infer which route is "more specific." Alertmanager simply follows configuration order and `continue` behavior. Designers must order potentially overlapping routes according to operational intent.

## 4. Matchers Inside a Route Combine with AND

Within a single route, all declared matchers must evaluate true for the route to match. Think of this as a logical AND across conditions.

Example:

~~~yaml
- receiver: payments-production-page
  matchers:
    - team="payments"
    - environment="production"
    - severity="page"
~~~

An alert only matches the route when it simultaneously has:

- `team` equal to `payments`.
- `environment` equal to `production`.
- `severity` equal to `page`.

If one condition is missing or different, the route does not match. To express alternatives, use a regex in one matcher or create separate routes aligned with your routing goal.

Common matcher operators:

| Operator | Meaning | Example |
|---|---|---|
| = | Label equals exact value | severity="page" |
| != | Label differs from value | environment!="staging" |
| =~ | Label value matches regex | severity=~"page|ticket" |
| !~ | Label value does not match regex | team!~"legacy|unknown" |

Alertmanager regex matchers are anchored to the entire string, equivalent to matching from start to end. For example, `team=~"pay|catalog"` matches the value `pay` or `catalog`, not an arbitrary string containing those words. You can write regexes explicitly with `^(pay|catalog)$` to make intent obvious to readers.

## 5. Missing Labels and Empty Values Can Match Unexpectedly

In Alertmanager, matchers evaluate a non-existent label as an empty value. Thus, the condition `team=""` can match an alert with no `team` label or with an empty `team` label.

Likewise, negative matchers such as `team!="payments"` or `team!~"payments"` can match alerts missing the `team` label, because the value is treated as empty and empty does not equal `payments`.

Example:

~~~yaml
- receiver: non-payments
  matchers:
    - team!="payments"
~~~

This route does not just catch teams other than payments; it can also catch alerts missing the `team` label altogether. If the intent is to accept only alerts that have a `team` other than `payments`, ensure the `team` label exists and is non-empty, for example:

~~~yaml
- receiver: non-payments
  matchers:
    - team=~".+"
    - team!="payments"
~~~

A dedicated route for missing metadata can be placed earlier:

~~~yaml
- receiver: metadata-triage
  matchers:
    - team=""
~~~

That way alerts missing `team` go to metadata handling rather than accidentally being treated as alerts belonging to another group of teams.

## 6. Identify Overlapping Match Conditions

Two routes overlap when at least one label set exists that can make both routes match. Overlap is not always wrong; the issue lies in what happens when multiple routes match.

Example:

| Route | Matchers | Can overlap with |
|---|---|---|
| Payments page | team="payments", severity="page" | Production, all-page |
| Production | environment="production" | Payments page, all-page |
| All page | severity="page" | Payments page, Production |
| Metadata missing | team="" | Routes using negative matchers on `team` |
| Non-staging | environment!="staging" | Most alerts missing `environment` or belonging to `production` |

One alert can satisfy all three routes simultaneously: payments page, production, and all-page. If all routes have `continue: false`, only the first matching route is processed. If the first route has `continue: true`, subsequent sibling routes continue to be evaluated.

Create an overlap check table before deploying. For each route, list representative label sets and decide which route must win, which only applies additionally, and which acts as fallback.

## 7. Order Specific Routes Before General Routes

An easily controllable order is typically:

1. Routes handling missing or invalid metadata.
2. Specialized routes by `team`/`service` and `severity`.
3. Environment or region routes if they have dedicated receivers.
4. General routes by `severity`.
5. Root receiver as the final fallback.

Example:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: metadata-triage
      matchers:
        - team=""
      continue: false

    - receiver: metadata-triage
      matchers:
        - severity=""

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"

    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"

    - receiver: catalog-oncall
      matchers:
        - team="catalog"
        - severity="page"

    - receiver: policy-validation
      matchers:
        - severity!~"^(page|ticket|info)$"

    - receiver: general-page
      matchers:
        - severity="page"

    - receiver: general-ticket
      matchers:
        - severity="ticket"
~~~

In this example, alerts missing `team` enter `metadata-triage` first and do not continue to other routes. Payments page alerts go to `payments-oncall`. Page alerts for a team without a dedicated route go to `general-page`. Alerts with a severity outside the standardized set enter `policy-validation`; the negative matcher also matches missing severity, though the metadata route placed earlier handles that case separately.

The receivers in this example are illustrative names; they must be declared under `receivers` in an actual configuration. The root route `central-triage` remains the fallback if no child route matches.

## 8. When to Use `continue: true`

By default, a matching route ends evaluation of subsequent sibling routes. `continue: true` lets Alertmanager keep evaluating sibling routes after the matching route. This is how you create intentional fan-out when an alert must reach multiple receivers.

For example, every production alert needs an extra copy sent to an audit channel while still reaching the owning team:

~~~yaml
route:
  receiver: central-triage
  routes:
    - receiver: production-audit
      matchers:
        - environment="production"
      continue: true

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"
~~~

A Payments production page alert matches `production-audit`, then continues evaluating the payments route and reaches `payments-oncall`. A Payments staging page alert does not match the audit route, yet can still match the payments route.

Enable `continue: true` only with a clear multi-destination purpose such as audit, security oversight, or an incident coordination channel. If used unintentionally, one alert can spawn multiple notification groups or send multiple notifications to the same person.

Do not use `continue: true` to patch an incorrect route order. If only one final receiver is needed, place the specific route before the general route and keep the default stop behavior.

## 9. Parent Routes, Child Routes, and Configuration Inheritance

Child routes are evaluated only if the alert matched the parent route. Both parent and child conditions must hold. Attributes omitted on a child route are typically inherited from the parent route, including `receiver` and grouping/timing parameters.

Example:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
      receiver: production-triage
      routes:
        - matchers:
            - team="payments"
            - severity="page"
          receiver: payments-oncall
        - matchers:
            - team="catalog"
            - severity="page"
          receiver: catalog-oncall
~~~

An alert must have `environment="production"` to enter the production branch. Within that branch, payments page alerts go to `payments-oncall`; other production alerts can fall back to the parent receiver `production-triage` if no child route matches. Staging alerts do not enter the production branch and use the root route or another staging branch if declared.

When a child route does not declare `group_by` or timings, it uses inherited values. If the child needs distinct grouping, declare it explicitly. Read the configuration as a tree rather than inspecting a single route in isolation, because effective receivers and policies depend on parent levels too.

## 10. Prevent Broad Matchers from Swallowing Specialized Routes

A broad matcher such as `severity=~".+"` or `environment="production"` can match most alerts. Placed before a specialized route without `continue`, it will capture alerts before the specific route is ever checked.

Error-prone example:

~~~yaml
routes:
  - receiver: production-general
    matchers:
      - environment="production"

  - receiver: database-oncall
    matchers:
      - service="database"
      - severity="page"
~~~

A production database page alert will go to `production-general`, not `database-oncall`.

One fix is placing the database route first:

~~~yaml
routes:
  - receiver: database-oncall
    matchers:
      - service="database"
      - environment="production"
      - severity="page"

  - receiver: production-general
    matchers:
      - environment="production"
~~~

Or use `continue: true` on the general route if both the general and specialized notifications are genuinely required. Choose an explicit policy rather than letting accidental ordering dictate the receiver.

## 11. Control Routes by Severity and Owner

A route tree often combines several dimensions such as `team`, `service`, `severity`, `environment`, and `region`. Each dimension should have a purpose:

- `team`: identifies the owner.
- `severity`: determines response level.
- `environment`: separates production from staging/test.
- `region` or `cluster`: distinguishes infrastructure scope when separate actions are needed.
- `service`: distinguishes services when a team owns multiple systems.

Example routing by owner and severity:

~~~yaml
routes:
  - receiver: payments-page
    matchers:
      - team="payments"
      - severity="page"

  - receiver: payments-ticket
    matchers:
      - team="payments"
      - severity="ticket"

  - receiver: platform-page
    matchers:
      - severity="page"

  - receiver: platform-ticket
    matchers:
      - severity="ticket"
~~~

The first two routes are specialized for payments. The latter two act as severity-based fallbacks for other teams. If `platform-page` were placed before `payments-page`, payments page alerts would be captured by the general route first. Order is thus part of routing policy and should be reviewed like code.

## 12. Fallbacks for Missing Labels and Unsupported Values

Not every alert arrives with complete labels. Metrics may lack metadata, older rules may be un-updated, or a new service may not be registered yet. Design clear fallbacks so alerts are neither misrouted nor lost in an unmonitored route.

A fallback policy might include:

| Situation | Suggested route | Action |
|---|---|---|
| Missing `team` | `metadata-triage` | Verify owner from catalog and fix metadata source |
| Missing `severity` | `metadata-triage` or `policy-validation` | Do not treat as low severity automatically |
| `team` has no dedicated receiver | Severity-based fallback route | Send to staffed central triage |
| `severity` outside directory | `policy-validation` | Investigate rule or standardize label |
| Matches no child route | Parent/root route receiver | Keep default intake path operational |

Alertmanager routes do not query the service catalog themselves. Verifying that a team exists, receivers are declared, and metadata is valid must happen in the configuration pipeline or a dispatcher. Fallback routes simply ensure alerts still have an intake path when specialized branches do not match.

## 13. Grouping and Routing Are Not the Same Job

An alert follows a single routing path by route match unless `continue` triggers fan-out across sibling routes. Grouping subsequently decides which alerts merge into the same notification group. The two concepts are related, not interchangeable.

| Mechanism | Question |
|---|---|
| Matchers and route order | Which receiver does the alert go to? |
| `continue` | After this route matches, keep evaluating sibling routes? |
| `group_by` | Which alerts get bundled into the same notification group? |
| `group_wait` | How long to wait before the first notification? |
| Deduplication | Should the same notification/state be re-sent? |
| Inhibition | Should a secondary alert's notification be suppressed by a source alert? |

If two different teams need the same alert, use intentional route fan-out or a dispatcher. Do not try to bundle alerts from two teams into one group and expect grouping to deliver to both receivers.

## 14. Process for Reviewing a Route Tree

Before deploying, review a route tree in sequence:

1. **Verify root receiver:** ensure every alert has a default destination.
2. **List child routes in order:** record matchers, receiver, parent, and `continue`.
3. **Find broad matchers:** identify routes by environment, severity, or regex that can catch many alerts.
4. **Find overlapping route pairs:** craft label sets that match multiple routes simultaneously.
5. **Determine the winning route:** decide which route must match first and whether fan-out is required.
6. **Check missing-label matchers:** test missing, empty, and invalid-value labels.
7. **Check inheritance:** confirm `receiver`, `group_by`, and timings across levels.
8. **Check fallbacks:** ensure unknown `team`/`severity` and missing-metadata alerts are not dropped.
9. **Check fan-out:** for `continue: true`, verify receivers get the exact expected notification count.
10. **Save test cases:** retain label sets, expected matched routes, and actual receivers as review evidence.

Every route change should have at least one test for the new route, one test for any potentially overlapping general route, and one test for fallback. When changing order, re-run tests for downstream routes because their behavior can change even when their matchers did not.

## 15. Test Routes with Configurations and Sample Alerts

Testing should happen at two layers:

- **Syntax check:** YAML is valid, referenced receivers are declared, and route fields are supported by the Alertmanager version.
- **Behavior check:** concrete label sets traverse the right route tree, receiver, grouping, and delivery count.

You can use `amtool check-config` to validate configuration. `amtool` versions supporting route testing can run `amtool config routes test` with sample label sets; check `--help` on your installed version to confirm syntax and options. Afterward, send test alerts in staging or to test receivers to verify endpoints and delivery too.

Example test label set:

~~~text
alertname=HighErrorRate
service=checkout
team=payments
environment=production
severity=page
region=ap-southeast-1
~~~

Test table:

| Label set / scenario | Expected route | Expected receiver |
|---|---|---|
| payments + production + page | payments-page | payments-oncall |
| payments + production + ticket | payments-ticket | payments-ticket |
| catalog + production + page | catalog-oncall | catalog-oncall |
| missing `team` + page | metadata-missing | metadata-triage |
| unknown `team` + page | general-page | platform-page |
| missing `severity` | metadata/policy fallback | metadata-triage |
| invalid `severity` | policy-validation | policy-triage |
| production + team payments + page when audit route has `continue: true` | production-audit then payments-page | audit receiver and payments-oncall |
| production + team payments + page when audit route lacks `continue` and comes first | production-general only | production-general |

In tests, record not just the final receiver, but every matched route when using `continue: true`. For each test case, confirm `group_by`, `group_wait`, and inherited properties behave as expected.

## 16. Runbook When an Alert Goes to the Wrong Receiver

When on-call reports an alert went to the wrong team or missed the expected receiver:

1. Capture the actual alert payload and record the entire label set.
2. Verify that `team`, `severity`, `environment`, `service`, and required labels exist.
3. Find the first route that can match in exact declaration order.
4. Check whether every matcher in that route evaluates true simultaneously.
5. Check whether the parent route matches so the alert can enter the child branch.
6. Check `continue`; determine whether subsequent routes were evaluated or stopped.
7. Check inherited or declared receiver on the matching route.
8. Check fallback routes and grouping/time interval configs.
9. Verify receiver endpoint, credentials, and delivery logs.
10. Fix the config through review, check syntax, and re-run the entire overlap test suite before deploying.

Do not tweak a single matcher just to force one sample alert into the right receiver if that change misroutes other label sets. Re-test the entire potentially overlapping group of conditions.

## 17. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| General route placed before specialized route | Specialized route never evaluated because `continue` defaults to `false` | Put specific routes before fallback |
| Assuming Alertmanager picks the most specific route automatically | Receiver depends on config order, not specificity | Review sibling route order explicitly |
| Enabling `continue: true` on a broad route unintentionally | One alert can hit many receivers | Enable only when fan-out is needed |
| Using negative matchers without checking missing labels | Alerts missing labels get caught by unexpected routes | Create a `metadata-missing` route and check label presence |
| Overly broad regex matchers | Catch many out-of-scope alerts | Use explicit value sets and tested regexes |
| Ignoring parent routes | Alerts cannot reach child routes even when child matchers match | Check the entire path from root to leaf |
| Using alert rule order to fix routing | Does not alter route tree behavior | Fix Alertmanager routes |
| No root fallback | Alerts matching no specific branch may miss triage | Declare a monitored root receiver |
| Not re-testing after reordering | Other routes get preempted or lose receivers | Re-run the full overlap test suite |

## 18. Pre-Deployment Route Tree Checklist

- [ ] Root receiver has an accountable owner and is operational.
- [ ] Child routes are ordered from specialized conditions to general fallbacks.
- [ ] All matchers inside a single route are understood as AND conditions.
- [ ] Regex matchers are tested for full-string matching behavior.
- [ ] Missing or empty label cases have been tested.
- [ ] Potentially overlapping route pairs have test label sets.
- [ ] `continue: true` is used only for intentional fan-out.
- [ ] Parent routes, child routes, and inherited configs are verified.
- [ ] Unknown `team`/`severity` and missing metadata have fallbacks.
- [ ] Grouping and routing are tested as two separate mechanisms.
- [ ] Prometheus alert rule order is distinguished from Alertmanager route order.
- [ ] Configuration validated with `amtool` or a compatible validator.
- [ ] Test alerts sent and actual receivers confirmed receiving expected notifications.

A reliable route tree has clear ordering, tight matchers, and a monitored fallback. By understanding default stop behavior, using `continue` intentionally, and testing overlapping label sets, alerts reach the right receiver without being dropped or duplicated unintentionally.
