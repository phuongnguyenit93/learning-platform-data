# Evaluating Coverage by User Journey and Failure Scenario

In the **DEVOPS_ALERTING_STRATEGY** module, alert coverage must be evaluated against what users try to accomplish and how the system can fail them. A service may have full dashboards for CPU, memory, and HTTP 5xx while still missing cases where users log in successfully yet cannot pay, or receive HTTP 200 responses even though no order was created. Counting alert rules therefore says little about how well critical journeys are protected.

This lesson walks through mapping journeys, enumerating failure scenarios, linking each scenario to signals and alerts, assessing gaps by impact, and testing the path from user symptom to the right on-call team and runbook.

## 1. Starting from the User Journey

A user journey is the sequence of steps required to achieve a meaningful outcome. Describe journeys in product terms before choosing metrics or alerts.

Example checkout journey:

1. User opens the app and loads the checkout page.
2. System authenticates the session and permissions.
3. User reviews the cart and calculates pricing.
4. Checkout creates a payment request.
5. Payment provider processes the transaction.
6. System records the outcome and creates the order.
7. User receives order confirmation.

A journey can traverse multiple services, regions, queues, and external providers. Per-service alerts reveal which component shows symptoms; journey alerts reveal whether users are completing their goal.

### Journey Diagram and Observation Points

```mermaid
flowchart LR
  A[Open checkout] --> B[Authenticate]
  B --> C[Load cart and price]
  C --> D[Create payment]
  D --> E[Payment provider]
  E --> F[Persist order]
  F --> G[Show confirmation]
  B -. telemetry .-> M[Journey SLI]
  C -. telemetry .-> M
  D -. telemetry .-> M
  E -. telemetry .-> M
  F -. telemetry .-> M
  G -. synthetic / RUM .-> M
  M --> N[Alert evaluation]
  N --> O[On-call route and runbook]
```

Mark the start point, end point, success criteria, and retryable steps clearly. Without a shared definition of "completed," success rates will diverge across teams and become easy to game by excluding failed paths.

## 2. Prioritizing Which Journeys to Cover

Not every screen or API warrants its own alert. Prioritize journeys by user consequence and business objectives:

- **Criticality:** does the journey involve login, payments, ordering, renewals, or security actions?
- **Blast radius:** how many users, tenants, transactions, or regions would a failure hit?
- **Loss of functionality:** are users slowed down, forced to retry, given wrong output, or completely blocked?
- **Tolerance window:** how long can data or actions wait before causing harm?
- **Detectability:** are business metrics, synthetic checks, RUM, or completion events available?
- **Actionability:** is there an owning team with concrete impact-mitigation steps?

Rank journeys by priority, for example:

| Journey | Expected User Outcome | Illustrative Priority |
|---|---|---|
| Login | Valid session created and account accessible | Critical |
| Checkout | Payment and order recorded accurately | Critical |
| Search | Relevant results returned within acceptable time | High |
| View history | Fresh data shown with proper permissions | High |
| Receive notifications | Notifications reach the right user on time | Medium/High per business need |

Priorities must be agreed with product and service owners. A low-volume journey tied to security or financial settlement can outrank a popular non-critical flow.

## 3. Defining Start, End, and Journey SLIs

For each journey, define:

- **Eligible start:** valid initiation counted in the denominator.
- **Successful completion:** business condition proving the goal succeeded.
- **Failed completion:** defined failure outcome such as business error, timeout, or expiration.
- **Abandoned/unknown:** user drops off or telemetry lacks conclusive proof; specify handling rules separately.
- **Time window:** aggregation window suited to traffic rate and SLO targets.

For instance, checkout counts as successful only once payment is confirmed and the order reaches a valid persisted state. An HTTP 200 from a payment-intent endpoint does not prove the user paid successfully.

A completion-rate SLI can be defined as:

SLI_journey = (successfully completed journeys) / (eligible started journeys)

Definitions must consistently handle retries, valid user cancellations, duplicate events, and restarted journeys. Do not count a retry as a new user if it belongs to the same attempt, and do not count intentional user cancellations as system errors if product semantics treat them as valid outcomes.

Beyond completion rate, track completion latency p50/p95/p99, timeout rate, step-level error rates, and asynchronous result freshness. An overall journey SLI does not replace component SLIs: it tells you something broke, while step-level signals pinpoint where.

## 4. Building a Failure Scenario Catalog

For each step, ask: "What could stop the user from completing or give them the wrong outcome?" Do not list only process crashes or server errors. Include functional, dependency, data, and deployment-scope faults.

| Failure Category | Examples | User-Facing Symptom |
|---|---|---|
| Availability | API returns 5xx, DNS/TLS errors, unresponsive service | Unable to reach or submit requests |
| Latency | Slow database, queue backlog, provider timeout | Long waits, timeouts, or forced retries |
| Functional correctness | HTTP 200 yet order not saved, wrong price calculated | Missing or incorrect results |
| Authentication/authorization | Expired tokens, bad policies, denied permissions | Cannot log in or perform actions |
| Dependency | Cache, DB, queue, payment provider, or identity service degraded | A step in the journey fails |
| Data freshness/consistency | Delayed events, replica lag, unsynced state | Users see stale data or conflicting states |
| Capacity/saturation | Exhausted connection pools, full worker slots, rate limits | Errors climb with load or during peak hours |
| Deployment/configuration | Bad release, wrong feature flag, incompatible schema | Only new versions or cohorts fail |
| Regional/segment | One region, platform, tenant tier, or client version fails | Only a subset of users is affected |
| Notification/communication | Alerts miss on-call or product messages fail to send | Users or operators miss critical information |

For each scenario, document probable causes, observable symptoms, scope, tolerance window, and mitigation steps. One scenario can have multiple causes yet need only one reliable symptom alert to page; root-cause clues belong in dashboards, logs, and traces.

## 5. Building the Coverage Matrix

The matrix is the primary tool for exposing gaps. Each row represents an independently testable journey and failure-scenario pair.

| Journey/Step | Failure Scenario | Impact | Signal | Alert/Owner | Runbook/Test |
|---|---|---|---|---|---|
| Login | Identity provider timeout | Cannot establish session | Login success ratio, latency, synthetic login | Auth availability / Identity team | Login outage |
| Load cart | Rising cache misses and slow DB | Cart loads slowly | p95 latency, DB pool, error ratio | Cart latency / Commerce team | Cache/DB degradation |
| Create payment | Provider times out | Payment hangs or fails | Payment completion, timeout ratio | Payment failure / Payments team | Provider timeout |
| Persist order | Consumer stops processing events | Order stays unconfirmed | Oldest event age, queue lag, order state age | Order pipeline lag / Data platform | Consumer stopped |
| Show confirmation | API reads stale replica | User sees outdated state | Read-after-write success, freshness | Order freshness / Order team | Replica lag |
| End-to-end journey | Post-rollout cohort fails | A subset of users cannot finish | Journey success by version/cohort | Journey regression / Release owner | Canary rollback |

A row achieves full operational coverage only when all elements exist: symptom definition, reliable telemetry, alert condition, owner/route, remediation guidance, and test evidence. A dashboard alone gives observability, not actionable detection.

## 6. Evaluating Coverage Across Multiple Dimensions

Coverage is more than the count of journeys with at least one alert. Evaluate at least five dimensions:

1. **Functional-step coverage:** does every critical step have a signal verifying its outcome?
2. **Failure-mode coverage:** have availability, latency, correctness, dependency, saturation, and missing data been addressed?
3. **Segment coverage:** are meaningful regions, platforms, versions, cohorts, or customer groups separated?
4. **Temporal coverage:** have peak hours, low-traffic hours, batch windows, deploys, and traffic bursts been checked?
5. **Operational coverage:** does the alert reach the right team, get acknowledged, open the runbook, and trigger a tested mitigation?

Distinguish three states:

- **Observed:** metrics, logs, traces, or synthetic checks make the issue visible.
- **Alerted:** a rule exists with clear thresholds and conditions.
- **Operationally tested:** tested end-to-end from symptom to notification, owner, runbook, and verified mitigation.

A composite score can track progress if the calculation is published. For example, assign each critical scenario a risk weight $w_i$ and maturity score $s_i$ from 0 to 4:

| Score | Maturity Level |
|---:|---|
| 0 | Not mapped yet |
| 1 | Mapped with observable signal |
| 2 | Has alert rule and threshold |
| 3 | Has owner, routing, and runbook |
| 4 | Tested end-to-end with evidence |

You can calculate a weighted progress score:

CoverageScore = [sum_i (w_i * s_i / 4) / sum_i w_i] * 100%

This is a governance progress indicator, not a probability of catching incidents. Always report critical scenarios scoring 0–3 separately; a high average score must never obscure an unalerted checkout step.

## 7. Selecting Journey-Level and Step-Level Signals

Combine multiple observability sources:

- **Business events:** verify real outcomes like order created, payment settled, or session established.
- **Application metrics:** request rate, error ratio, latency histograms, timeouts, and saturation.
- **Distributed tracing:** track multi-service paths, per-span durations, and dependency errors.
- **Synthetic monitoring:** execute representative journeys from external locations using test accounts and data.
- **Real User Monitoring (RUM):** observe real experiences across browsers, platforms, versions, and regions in privacy-compliant aggregates.
- **Queue/data metrics:** backlog, oldest event age, consumer throughput, freshness, and dead-letter counts.

Avoid turning logs or traces into high-cardinality metrics. Use them for investigation after an alert narrows the scope. Synthetic tests must never create real financial transactions or corrupt customer data; use sandboxes, test tenants, or reversible canary flows.

### Global vs. Local Signals

Journey success ratio catches when users fail to finish, while step-level signals pinpoint where it broke. For example, if payment success drops while payment API 5xx stays flat, inspect provider callbacks, async state transitions, and confirmation logic.

Do not average across all users alone. A small cohort can suffer 100% failure while global averages remain within SLO. Segment along operationally meaningful dimensions while bounding cardinality and keeping emails, user IDs, and personal data out of metric labels.

## 8. PromQL Examples for Journey Completion Rate

Suppose instrumentation exposes counters `user_journey_started_total` and `user_journey_completed_total` with labels `journey`, `environment`, `region`, and `client_platform`. The query below computes 10-minute completion ratio by journey and region:

```promql
sum by (journey, region) (
  increase(user_journey_completed_total{
    environment="prod"
  }[10m])
)
/
sum by (journey, region) (
  increase(user_journey_started_total{
    environment="prod"
  }[10m])
)
```

In practice, ensure completions and starts align with the same cohort and window semantics. A journey can start in the prior window and finish in the current one; for long-running journeys, consider event correlation or start-time cohorting instead of dividing two independent counters blindly.

Example alert for low completion rate guarded by minimum journey starts:

```promql
(
  sum by (journey, region) (
    increase(user_journey_completed_total{
      environment="prod"
    }[10m])
  )
  /
  sum by (journey, region) (
    increase(user_journey_started_total{
      environment="prod"
    }[10m])
  )
) < 0.98
and on (journey, region)
sum by (journey, region) (
  increase(user_journey_started_total{
    environment="prod"
  }[10m])
) >= 100
```

The 98% threshold and 100-start floor are examples only—set them from each journey's SLO. Expressions must also handle zero denominators and missing series separately; if no journeys start during quiet hours, division alone cannot prove whether the journey is healthy or broken.

Example regional synthetic journey check assuming `journey_probe_success` is a periodically updated 0/1 gauge:

```promql
avg_over_time(
  journey_probe_success{
    journey="checkout",
    environment="prod"
  }[10m]
) < 0.9
and
count_over_time(
  journey_probe_success{
    journey="checkout",
    environment="prod"
  }[10m]
) >= 5
```

Synthetic metrics must come from independent probes with fresh timestamps. Add a separate alert when the probe series disappears so missing telemetry is never mistaken for success.

## 9. Failure Scenarios by Journey Layer

Build observable, testable scenarios for each step:

### Access and Authentication

- Slow or broken DNS resolution.
- Expired TLS certificates or handshake failures.
- Identity provider timeouts or errors.
- Expired tokens, clock skew, or changed authorization policies.
- One region or client version unable to log in.

Signals: synthetic login success, auth error ratio, token exchange latency, DNS/TLS probes, and region/client-version segmentation.

### Data Reading and Processing

- Database connection pool exhaustion.
- Rising cache misses overloading backends.
- Slow queries or stale reads.
- Replica lag breaking read-after-write consistency.
- Schema or migration breaking reads for a subset of records.

Signals: p95/p99 latency, pool saturation, cache hit ratio, query errors, replication age, and business correctness checks.

### Transactions and External Dependencies

- Payment provider timeouts or rate limits.
- Late, duplicate, or out-of-order callbacks.
- Accepted requests whose transactions never settle.
- Mis-handled idempotency keys.
- Provider failures isolated to one region or payment method.

Signals: terminal-state completion rate, pending age, callback lag, duplicate/reconciliation counts, and sandbox synthetic transactions.

### Asynchronous Processing and Confirmation

- Growing queue backlogs.
- Stopped consumers or continuous rebalancing.
- Rising dead-letter queue counts.
- Processed events failing to update read models.
- Unsent notifications or confirmations.

Signals: oldest message age, consumer throughput, retry/dead-letter counts, state transition age, and end-to-end synthetic confirmation.

## 10. Testing the Journey and Failure Matrix

A test plan should pair steps, faults, segments, and evidence. Example:

| Journey | Fault Injection | Expected Outcome | Evidence |
|---|---|---|---|
| Login | Identity provider timeout | Synthetic fails, auth alert fires, right team paged | Probe result, alert event, acknowledgement |
| Checkout | Payment provider latency spike | Journey success/latency breaches threshold; alert names region | SLI graph, trace, notification |
| Create order | Consumer stopped | Oldest event age rises, backlog alert fires | Queue metric, runbook action |
| Confirm | Replica lag | Read-after-write fails or freshness alert fires | Business check, replica lag |
| End-to-end | Faulty rollout in new cohort | Alert fires by cohort/version despite healthy global aggregate | Canary result, version label |
| Notify | Notification receiver fails | Alert delivery path errors and fallback activates | Provider status, delivery receipt |

Run every fault injection in staging or a drill environment first. In production, use tightly bounded canaries, test accounts, and approved windows; never deliberately break a live payment provider or create real transactions just to test alerts.

Each test requires:
1. Preconditions and test data.
2. Injected fault and start time.
3. Metric or synthetic signal expected to shift.
4. Window within which the alert must fire.
5. Expected receiver and on-call responder.
6. Runbook and mitigation step.
7. Recovery, resolution, and rollback criteria.
8. Recorded evidence to reproduce the test.

## 11. Verifying That Alerts Are Actionable

Having an alert for a scenario is incomplete if notifications do not help responders decide. Verify these fields:

- Meaningful `service`, `environment`, `journey`, `step`, `region`, or `cohort`.
- `severity` matching user impact and urgency.
- `summary` describing the journey symptom.
- `description` stating current value, threshold, window, and sample count.
- `runbook_url` pointing to verification and mitigation steps.
- `dashboard_url` opening directly to the affected segment.
- `team` or `owner` mapping to an active on-call schedule.

Do not page on every dependency glitch when no user impact or immediate action exists. Route diagnostic signals to warnings/tickets, reserving pages for journey SLO breaches or high-risk situations. Grouping must keep independent journeys, regions, or cohorts separate when they require separate handling; inhibition must never mask another journey's alert simply because both share an underlying service.

## 12. Gap Analysis and Improvement Prioritization

Once the matrix is built, tag each cell:

- **No signal:** no data exists to prove behavior.
- **Signal only:** dashboard or metric exists, no alert rule.
- **Alert without owner:** rule exists without a valid route or owning team.
- **Alert without action:** page exists without a runbook or mitigation steps.
- **Untested:** alert and delivery have never been proven in realistic conditions.
- **Covered:** signal, rule, owner, runbook, and end-to-end test all exist.

Prioritize gaps by impact, likelihood, and detection lag. A simple ranking can score impact, likelihood, and detection gap internally—document scoring rules and reviewers, and never treat scores as exact probabilities. Critical untested scenarios must be highlighted individually in reviews even when overall coverage scores look high.

Improvement plans need an owner, target date, expected evidence, and closure criteria. Example: "Add synthetic checkout from region B, page on 2 of 3 failures within 5 minutes, route to Payments on-call, verify against provider sandbox, and attach delivery receipt."

## 13. Review Cadence and Maintaining Coverage

Coverage shifts as product, architecture, and traffic evolve. Review the matrix whenever:

- Steps are added to or removed from a journey.
- New services, queues, regions, or providers are introduced.
- Authentication, payment flows, or data contracts change.
- Feature flags or cohort rollouts launch.
- An incident or near miss went undetected on time.
- SLOs, customer segments, or criticality tiers change.
- Alerts stay silenced long term, lack owners, or repeatedly produce false positives.

After each incident, ask: what did users experience, which signals detected it, which signals were missing, did the alert reach the right person, did the runbook help mitigate impact, and which tests must be added? Update the matrix alongside rules, dashboards, and runbooks so lessons become verifiable changes.

## 14. Coverage Acceptance Checklist

- [ ] Journeys are defined by start point, steps, and completion criteria.
- [ ] Product and service owners are assigned for each critical journey.
- [ ] SLIs reflect business outcomes, not just HTTP statuses or process liveness.
- [ ] Failure modes cover availability, latency, correctness, dependencies, data, and deployments.
- [ ] Each scenario specifies impact, segment, signal, and threshold.
- [ ] Meaningful regions, platforms, versions, and cohorts are accounted for.
- [ ] Zero traffic, no traffic, and missing telemetry are distinguishable.
- [ ] Critical scenarios have alerts, routes, runbooks, and owners.
- [ ] Synthetic tests avoid creating real transactions or unnecessary customer data.
- [ ] Alert firing, notification, acknowledgement, resolution, and rollback have been tested.
- [ ] Coverage scores publish their formula and never hide unprotected critical scenarios.
- [ ] Gaps have owners, deadlines, and closure evidence.

## Conclusion

Evaluating coverage by user journey confirms your system detects failures users actually feel—even when individual services look healthy. Define business outcomes, build a journey-by-failure-mode matrix, combine component metrics with synthetic and business signals, and verify alerts, owners, runbooks, and notifications end-to-end. Periodic reviews and closing critical gaps keep alerting aligned with product and architecture changes.
