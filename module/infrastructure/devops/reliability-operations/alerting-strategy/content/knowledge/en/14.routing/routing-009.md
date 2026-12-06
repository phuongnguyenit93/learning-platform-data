# Testing Routing with Representative Label Sets

A routing tree can be syntactically valid and still send alerts to the wrong team. For example, a production alert for checkout might fall into the default receiver due to a missing `team` label; a staging alert might match a production branch due to a misplaced matcher; or a general route placed ahead of a specialized route might prevent an on-call branch from ever being chosen. These bugs often surface only during real incidents, right when responders need notifications delivered accurately and immediately.

In the DEVOPS_ALERTING_STRATEGY module, routing tests confirm that an alert's actual labels lead to the expected receiver and notification policy. Instead of reading YAML and guessing the outcome, operations teams must build representative label sets covering services, teams, environments, severities, and blast radius—testing normal cases alongside missing, malformed, and overlapping data.

This lesson covers preparing test cases, using `amtool` to test the route tree, verifying parent/child route behavior and `continue`, checking fallbacks, and adding end-to-end tests to ensure notifications actually reach the right people.

## 1. What Do Route Tests Protect?

Routing is the layer that dispatches alerts to receivers based on labels. A routing error can lead to several consequences:

- Production pages sent to a staging channel where nobody actively responds.
- Unowned alerts landing in an unmonitored default receiver.
- An alert matching a general route before a specialized route, bypassing the service-owning team.
- `continue: true` sending an alert to multiple unintended receivers.
- Wrong severity vocabulary turning a page into a ticket or vice versa.
- Missing `region` or `environment` causing alerts to group across the wrong scope.
- Child route grouping settings differing from expectations, splitting or over-merging notifications.

Testing must verify not just "can the YAML parse" but "where does an alert with a specific label set actually go." A syntactically valid route can still be operationally wrong if matchers fail to match, route order is off, or incoming metadata differs from assumptions.

## 2. Distinguish Config Checks, Route Tests, and Delivery Tests

Three separate verification layers are needed:

| Test layer | Question | Tool or approach |
|---|---|---|
| Configuration | Are YAML and Alertmanager structure valid? | `amtool check-config` |
| Route matching | Which receiver/branch does this label set match? | `amtool config routes test` |
| End-to-end delivery | Does the receiver actually receive and handle the notification? | Synthetic alert, test receiver, logs, and acknowledgement |

`amtool check-config` catches syntax errors and certain structural bugs like referencing an undeclared receiver. It does not prove matchers pick the right receiver for each alert type.

`amtool config routes test` evaluates the route tree against provided labels and reports the matching receiver per config. It does not send real notifications, verify webhook endpoints work, verify responders receive pages, or replace testing inhibition, silences, or receiver retries.

End-to-end testing requires sending a synthetic alert to a test environment or sandbox receiver, then confirming the notification arrives, formats properly, lands in the right channel, and can be acknowledged. Never run production test cases in a way that accidentally wakes the real on-call rotation.

## 3. Identify Actual Label Sets Before Writing Tests

Routes only see the labels present on the alert when Alertmanager receives it. Those labels can originate from:

- PromQL expression results, including labels retained after `sum by`, `max by`, or other aggregations.
- The `labels` block in the alert rule.
- Prometheus external labels added when sending alerts out.
- Labels added or normalized by intermediate components if your architecture uses them.

Therefore, test label sets must reflect the actual payload, not just the labels a rule author assumes exist.

Sample alert example:

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  team: payments
  environment: production
  severity: page
  region: ap-southeast-1
~~~

Before testing, confirm:

1. Does `alertname` match the actual rule name being emitted?
2. Are `service`, `team`, and `environment` attached to every alert needing routing?
3. Does `region` survive the PromQL aggregation?
4. Does the severity value belong to the vocabulary used by routes?
5. Do external labels supplement or conflict with rule labels?
6. Do label keys and values match casing, hyphens, and conventions?

Do not use annotations like `summary` or `description` to test routes. Alertmanager route matchers operate on labels; annotation text plays no part in route selection.

## 4. Build a Route Tree as a Testing Example

Suppose the system has these policies:

- Checkout production pages go to `checkout-oncall`.
- Pages for other Payments services go to `payments-oncall`.
- Payments warnings go to `payments-ticket`.
- Staging alerts go to `staging-chat`.
- Alerts matching no specific branch are handled by fallback or the default production receiver per the tree.

Illustrative configuration:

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
            - 'service="checkout"'
            - 'severity="page"'
          receiver: checkout-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s

        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall
          group_by: ["alertname", "service", "region"]

        - matchers:
            - 'team="payments"'
            - 'severity="warning"'
          receiver: payments-ticket

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
      group_wait: 2m

    - matchers:
        - 'environment="development"'
      receiver: dev-notifications
~~~

The example assumes those receivers are declared under `receivers`. The root route has a fallback for alerts matching no child branch. The production branch has its own receiver; if no child route matches, alerts can still use the production route's receiver `production-default`.

Child route order inside the production branch matters. Checkout/page alerts match the specialized route first and stop evaluating subsequent sibling routes because `continue: true` is not set. Page alerts from other Payments services can match the second branch.

This config is illustrative test data, not a universal default policy. Substitute receivers and vocabularies based on actual ownership.

## 5. Build a Test Case Matrix Before Running Tools

A good matrix covers positive, negative, boundary, and overlapping cases. Do not test only the most common alert; test label sets that can arise from buggy instrumentation or new services too.

| ID | Key label set | Expected receiver | Purpose |
|---|---|---|---|
| R01 | production, checkout, payments, page | checkout-oncall | Specialized route for checkout |
| R02 | production, orders, payments, page | payments-oncall | General team route |
| R03 | production, checkout, payments, warning | payments-ticket | Warnings do not enter page receiver |
| R04 | staging, checkout, payments, page | staging-chat | Isolate staging from production on-call |
| R05 | development, identity, identity, warning | dev-notifications | Development routing |
| R06 | production, catalog, catalog-team, page | production-default or corresponding owner route | Fallback within production branch |
| R07 | production, checkout, missing team, page | checkout-oncall per service route in example | Verify service-specific route independent of team |
| R08 | missing environment, checkout, payments, page | routing-fallback | Incomplete environment metadata |
| R09 | production, new service, missing team, page | production-default | Do not guess owner |
| R10 | production, orders, payments, invalid severity | production-default | Invalid vocabulary must have a fallback |

Service, team, and receiver names are examples. For each test case, record the full actual labels; the "Key label set" column only summarizes the route-deciding dimensions.

Store the test matrix alongside the configuration or in the Alertmanager config repository so it can re-run on every route edit. Update test cases when adding services, changing owners, adding environments, or modifying the severity vocabulary.

## 6. Validate Configuration Before Testing Routes

Run the tool matching your deployed Alertmanager version:

~~~bash
amtool check-config alertmanager.yml
~~~

This command validates the configuration. If errors appear, fix them before running route tests. Common issues include:

- Invalid YAML indentation or wrong data types.
- Route referencing a non-existent receiver.
- Malformed matcher syntax.
- Invalid nested child route structure.
- Unparseable template or integration config.

Next, inspect the loaded route tree:

~~~bash
amtool config routes show --config.file=alertmanager.yml
~~~

This displays the parsed route structure, helpful for reviewing parent/child relationships and ordering—especially when configs are generated from templates or merged from multiple files.

Flags and output may differ across `amtool` versions. Use an `amtool` version compatible with your running Alertmanager and check `--help` when needed. Never treat a passing `check-config` as proof that routes are correct.

## 7. Run Route Tests with Representative Label Sets

Use `amtool config routes test` to verify which receiver is selected for a label set. Example:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=production severity=page region=ap-southeast-1
~~~

For this label set, the specialized checkout/page route in the example selects `checkout-oncall`.

Try another service on the same team:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=OrdersHighErrorRatio service=orders team=payments environment=production severity=page region=ap-southeast-1
~~~

Expected result is `payments-oncall`.

Try a warning:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=OrdersQueueAgeHigh service=orders team=payments environment=production severity=warning region=ap-southeast-1
~~~

Expected result is `payments-ticket`.

Try staging:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=staging severity=page region=ap-southeast-1
~~~

Expected result is `staging-chat`, not a production on-call receiver.

These commands illustrate passing labels as `key=value`. Compare actual results against your test matrix and live config. If output differs from expectations, inspect route order, parent route matchers, missing labels, and `continue`.

## 8. Test Parent Routes and Child Routes

A child route is evaluated only after the alert matches the parent route. Consequently, a child route with valid matchers nested under a non-matching parent will never be selected.

Example checkout route under a parent:

~~~yaml
routes:
  - matchers:
      - 'environment="production"'
    receiver: production-default
    routes:
      - matchers:
          - 'service="checkout"'
          - 'severity="page"'
        receiver: checkout-oncall
~~~

The label set `environment="staging"`, `service="checkout"`, `severity="page"` never enters the production branch. It must be handled by a staging route or appropriate fallback at another level.

When testing nested routes, verify at least:

- Parent matches, child matches.
- Parent matches, no child matches.
- Parent does not match even though child matchers appear to match.
- Two children both match.
- Specific child comes before general child.
- One child sets `continue: true`.

If an alert matches no child, the parent's receiver may be used. That is why you need a clear receiver at each level and should not assume every production alert will match a specific child route.

## 9. Test Route Order and `continue`

By default, Alertmanager stops evaluating sibling routes once it finds a match. If a route sets `continue: true`, the system keeps checking subsequent sibling routes at the same level. This can route one alert to multiple receivers.

Example:

~~~yaml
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

A production/page alert matches both routes. Removing `continue: true` from the first route stops the second route from being evaluated after the first matches.

Test cases must specify whether one receiver or multiple receivers are expected. If multiple receivers are expected, confirm that is intentional and receiving systems will not create duplicate incidents. If only one team should receive it, place the specialized route before the general route and avoid accidentally enabling `continue`.

Do not confuse `continue` with failover. It controls sibling route evaluation; it does not mean Alertmanager will try another receiver if the first webhook or integration errors out.

## 10. Test Missing, Empty, and Invalid Label Values

Missing data is a crucial part of the test matrix. In Alertmanager, matchers evaluate against alert labels; a non-existent label is treated as an empty value when matching. Thus, a matcher checking for an empty value can match a missing label too.

Example:

~~~yaml
- matchers:
    - 'team=""'
  receiver: metadata-error
~~~

This branch can catch alerts without `team` or with an empty `team`. Conversely, the matcher:

~~~yaml
- matchers:
    - 'team=~".+"'
  receiver: owned-service
~~~

requires `team` to contain at least one character. Regex matchers in Alertmanager are full-string anchored; `.+` does not match an empty value.

Test cases for:

- Missing `team`.
- `team=""`.
- Valid `team`.
- Misspelled `team`, such as `paymnets`.
- Missing `environment`.
- Empty `region` or a region code outside the vocabulary.
- `severity` outside `page`/`warning`/`info`.

The goal is ensuring alerts are not misrouted to a team merely due to missing metadata. Fallbacks must catch unmatched alerts and have someone review them. You can maintain a dedicated `metadata-error` route, but verify the matchers against real data.

## 11. Test Regex, Negative Matchers, and Exact Values

Matchers can use exact comparison or regexes. Test both cases expected to match and near-misses that must not match.

Example:

~~~yaml
- matchers:
    - 'service=~"checkout|orders"'
    - 'environment="production"'
  receiver: commerce-oncall
~~~

This matcher accepts only `service` equal to `checkout` or `orders` in production. It should not match `checkout-worker` unless the regex includes it. Because regexes are full-string anchored, do not assume a substring match suffices.

For negative matchers like `!=` or `!~`, test both missing labels and populated labels. A negative condition can match more alerts than expected when a label is absent. Do not use a negative matcher as the sole boundary separating production from non-production without testing missing-label behavior.

Label values are generally case-sensitive. `environment="Production"` is not the same as `environment="production"`. Normalize at the alert source and test realistic values to avoid drift.

## 12. Test Fallbacks and Unowned Alerts

Fallback is the root or parent route receiver used when no child route matches. It is the safety net for new services, missing labels, or invalid vocabularies.

Test fallback using label sets like:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=UnknownServiceAlert service=unknown environment=production severity=page
~~~

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=MissingEnvironment service=checkout team=payments severity=page
~~~

Expected results depend on the route tree. In this lesson's example, the first alert may go to `production-default` because it matched the `production` parent without matching a child; the second matches neither the `production` nor `staging` parent, so it goes to `routing-fallback`.

Not every alert missing a child route must reach the root fallback. A parent route's receiver can act as a dedicated fallback for that environment or service group. When designing tests, record the expected receiver matching your exact route tree rather than assuming one universal fallback across all levels.

Monitor fallback alert volume in operations. A post-deploy spike may mean a label was renamed, a new team was omitted, or the severity vocabulary changed.

## 13. Test Multi-Dimensional Routes Simultaneously

A route often combines multiple matchers. Every matcher in the same route must evaluate true for the route to match. Testing each dimension in isolation can miss conflicts across conditions.

Example route:

~~~yaml
- matchers:
    - 'environment="production"'
    - 'team="payments"'
    - 'severity="page"'
    - 'region=~"ap-southeast-.*"'
  receiver: payments-asia-oncall
~~~

Tests should cover:

| Test | Environment | Team | Severity | Region | Expected outcome |
|---|---|---|---|---|---|
| A | production | payments | page | ap-southeast-1 | payments-asia-oncall |
| B | staging | payments | page | ap-southeast-1 | Does not match production route |
| C | production | identity | page | ap-southeast-1 | Does not match team |
| D | production | payments | warning | ap-southeast-1 | Does not match severity |
| E | production | payments | page | eu-west-1 | Does not match region regex |
| F | production | payments | page | missing region | Does not match regex requiring region |

Combinatorial testing reveals routes that are too broad or too narrow. If an alert must route by service before team, add a test where both service-specific and team-general match to confirm route order.

## 14. Test Receivers and Notifications Beyond Route Matching

Route tests only tell you which receiver the config selects. They do not prove the receiver works. An end-to-end test should use a test environment or test endpoint:

1. Use a synthetic alert with representative labels and a short validity window.
2. Send the alert to a test Alertmanager or staging instance.
3. Confirm the alert appears with expected labels.
4. Verify the route chose the right receiver.
5. Confirm the receiver receives the notification.
6. Inspect title, body, service, environment, severity, and runbook link.
7. Confirm acknowledgement or ticket creation happens in the right place.
8. Send the resolved state or terminate the test alert.
9. Confirm the receiver receives the resolved update per config.
10. Clean up test data per test-environment procedures.

Do not send test alerts to production on-call receivers without an approved plan and consent from the accountable owner. A test alert with `severity=page` can still wake an engineer if its route points to a production schedule.

If the receiver is a webhook, check status codes, retries, timeouts, and receiving system logs. If it is a chat or ticket integration, confirm the notification renders properly in the channel and does not create duplicates. Correct routing does not guarantee successful delivery.

## 15. Test Grouping and Timing After Routing Succeeds

Once the receiver is confirmed, verify the grouping policy applied by that route:

- Do alerts with the same `alertname`/`service`/`region` enter the same group as expected?
- Do alerts in different regions stay separate when `region` is in `group_by`?
- Does a child route override its parent's `group_by`?
- Does `group_wait` allow enough time to bundle alerts arriving close together?
- Does `group_interval` send updates when group membership changes?
- Does `repeat_interval` remind according to policy?

These parameters do not pick the receiver, yet they directly shape the notifications recipients see. A route with the right receiver but wrong `group_by` can still drop regional context or generate too many notifications.

Test both firing and resolved alerts. If a receiver is configured not to send resolved notifications, responders may not see recovery updates. Make sure that is an explicit policy choice rather than an unintended side effect of a template or receiver config.

## 16. Organize the Test Matrix in CI

To prevent route regressions, store the test matrix alongside the configuration repository. Every route tree change should run:

1. Parse and validate the config using a compatible `amtool` version.
2. Print the route tree to review parent/child structure and ordering.
3. Run every representative label set with `amtool config routes test`.
4. Compare actual receivers against expected receivers.
5. Run sandbox receiver tests when modifying integrations or templates.
6. Archive test logs and the Alertmanager/`amtool` versions used.

You can store test cases as a structured list in docs or in a pipeline script. If scripted, each case needs input labels and the expected receiver; the script must check exit codes and actual output rather than merely printing commands.

Do not write tests covering only one label set from the largest service. Include at least one case for each key route branch, each environment, each severity, fallbacks, and routes using `continue`.

When adding a new service or team, add corresponding test cases alongside the ownership change. This turns routing into a testable contract instead of a config reviewed only by eye.

## 17. Investigate When Test Results Differ from Expectations

If the wrong receiver is selected, inspect in order:

1. **Input labels:** did the test use the exact labels Alertmanager actually receives?
2. **Parent route:** did the alert match all matchers on the parent route?
3. **Matchers:** are keys/values, regexes, negative matchers, and empty values right?
4. **Route order:** is a general sibling route sitting ahead of a specialized route?
5. **`continue`:** did an earlier route stop sibling evaluation or allow it to proceed?
6. **Inherited receiver:** does the current route have its own receiver or inherit its parent's?
7. **External labels:** was a label added or altered before reaching Alertmanager?
8. **Tool version:** is `amtool` compatible with the Alertmanager version and config syntax?

If route tests pass yet notifications never arrive, switch to checking receivers, networking, credentials, retries, logs, and receiving system health. Do not edit matchers when the real problem is a broken webhook endpoint.

If previously passing test cases fail after a deploy, diff the route tree and labels before/after. Changes to label schemas, service ownership, or severity vocabularies can break multiple routes at once.

## 18. Pre-Deployment Routing Test Checklist

**Input Data**

- Do test labels reflect the real payload sent to Alertmanager?
- Have labels from PromQL, alert rules, and external labels been checked?
- Were missing, empty, misspelled, and new label values tested?
- Are annotations kept separate from routing labels?

**Tree Structure**

- Does the root route have a default receiver?
- Have parent and child matchers been verified?
- Are specialized routes placed before general routes?
- Has `continue` been tested with alerts matching multiple siblings?
- Are inherited receivers and fallbacks accurate at every level?

**Policy Scope**

- Are production, staging, and development properly separated?
- Do service, team, and severity reach the right receivers?
- Are `region` and `cluster` preserved when independent handling is required?
- Do grouping and notification timings suit each route?

**Delivery**

- Do test receivers receive notifications?
- Does message content render properly with runbooks/dashboards?
- Are acknowledgements or tickets recorded?
- Are firing/resolved transitions handled correctly?
- Do tests avoid waking production on-call schedules unintentionally?

**Maintenance**

- Is the test matrix stored alongside the config?
- Does CI use a compatible `amtool` version?
- Does every route and receiver have an owner?
- Are fallbacks and notification failures monitored?
- Is there a rollback plan if a new route misroutes?

Testing routing with representative label sets catches drift before real incidents occur. When input labels reflect real alerts, the matrix covers both expected paths and edge cases, and route tests are backed by delivery tests, operations teams can trust that alerts will reach the right team, environment, and response tier.
