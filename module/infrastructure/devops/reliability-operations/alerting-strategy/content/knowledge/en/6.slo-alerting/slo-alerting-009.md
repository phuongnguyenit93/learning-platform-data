# Handling Low-Traffic or Zero-Request Services

An API can receive zero requests for several minutes because customers are asleep, a region has few users, or a feature is invoked only on a schedule. In another scenario, requests disappear because a gateway stopped forwarding traffic, DNS failed, or the service can no longer serve requests. Both situations can send the traffic chart to zero, yet their operational meanings are completely different.

For services with request-based SLOs, low traffic creates an additional measurement challenge: with zero requests, there is no denominator to calculate a success ratio. You cannot conclude the service is at 100% simply because no errors were observed. Nor can you conclude the service is broken solely because traffic is absent. You must combine expected demand, independent health signals, active probing, and monitoring pipeline status.

Within **DEVOPS_ALERTING_STRATEGY**, this lesson explains how to design alerts for low-request or zero-request services so on-call engineers can distinguish normal quiet periods, real outages, and lost observability data.

## 1. Why Does Low Traffic Make Alerting Harder?

Many availability or request-quality SLIs are calculated as ratios:

\[
\text{Success ratio} =
\frac{\text{good requests}}{\text{total eligible requests}}
\]

\[
\text{Error ratio} =
\frac{\text{failed requests}}{\text{total eligible requests}}
\]

When total requests equal 0, division is undefined. There is no data to confirm whether requests succeeded or failed. A 0 in the denominator does not equal a 0% error ratio; it means zero observations occurred in that window.

Even with a few requests, ratios swing wildly. If one request out of one fails, the error ratio is 100%. If one request out of 10,000 fails, the ratio is 0.01%. The first ratio may reflect a real error without proving a widespread outage; the second may mask a severe problem if failures concentrate on one tenant or critical function.

Therefore, at low traffic, relying purely on percentages can produce both types of error:

- **False positives:** a single isolated failure pushes the ratio past threshold despite minimal impact and no recurrence.
- **False negatives:** large aggregate traffic hides the fact that an important partition, tenant, or endpoint has stopped receiving requests.

Alert design must consider sample counts, impact severity, expected demand, and independent evidence of serving capability.

## 2. Distinguishing Four Easily Confused States

No traffic, no errors, no data, and an unhealthy service are distinct states.

| State | Meaning | Evidence to Check |
|---|---|---|
| No real demand | Users or callers generated no requests during that span | Hourly patterns, business schedules, callers, and independent health signals |
| Unexpected zero traffic | Service normally receives requests, yet traffic vanished suddenly | Traffic at gateway, upstream, load balancer, DNS, and other regions |
| No observability data | No metric samples exist or queries return no results | Scrape status, exporter, ingestion, freshness, and query errors |
| Service unable to serve | Incoming requests or check tasks cannot complete | Synthetic probes, health checks, connection errors, logs, and transaction outcomes |

A system can enter multiple states simultaneously. For example, a service receives zero traffic because the gateway broke, while application metrics continue to be scraped normally. Or the service is actually healthy while the exporter loses connectivity, leaving dashboards blank. Clearly define which question each signal answers.

### Quick Triage Matrix

| Actual Traffic | Active Checks | Monitoring Data | Initial Interpretation |
|---|---|---|---|
| Low or 0, matching demand | Passing | Present and fresh | Likely a normal quiet period |
| 0, contrary to expected demand | Passing | Present and fresh | Check upstream, routing, or demand shifts |
| 0 | Failing | Present and fresh | Feature or ingress path is likely disrupted |
| Unknown | Unknown | Missing or query error | Cannot assess service health yet; investigate monitoring pipeline |
| Traffic present but failing to process | Failing or errors rising | Present and fresh | Assess impact, SLO, and need to page |

This matrix is an initial guide. A passing probe does not prove every tenant, region, or operation works. Select probes representing critical paths and verify scope whenever anomalies appear.

## 3. Identifying When Low Traffic Is Normal

There is no universal minimum traffic threshold across all services. An internal endpoint might be called only a few times daily; a public checkout API may need continuous activity. Before alerting on traffic drops, understand the demand pattern.

### Demand Characteristics

Examine:

- **Time cycles:** traffic varies by hour, day of week, seasonality, or business cycles.
- **User base:** whether the service serves all customers, a small tenant group, or an internal workflow.
- **Callers:** frontend, API gateway, cron, queue consumer, or a dependent service.
- **Operating schedule:** features used only during business hours or triggered only by events.
- **Business events:** releases, campaigns, billing cycles, or data cutoffs can raise or lower demand.

Traffic baselines should be built per service and appropriate scope. Comparing against the same hour on similar days is usually more helpful than one static threshold all day. However, do not rely blindly on historical baselines: a prolonged outage could teach the model that low traffic is normal.

### Distinguishing No Demand from Lost Ingress

If traffic drops to 0, check whether callers remain active. Is the gateway receiving requests? Are upstreams sending requests? Were there recent DNS, route, load balancer, or authentication config changes?

If the gateway receives zero requests while a synthetic probe hitting the service directly succeeds, the issue may sit at ingress or upstream. If both gateway probes and direct probes fail, the scope may lie within the service or its dependencies. Tests should target the exact paths real users rely on.

## 4. Designing SLIs and SLOs When Requests Are Absent

Request-based SLIs make sense only when eligible requests occur in the measurement window. When the denominator is 0, record a no-sample state instead of automatically assigning a 100% success ratio.

### Choosing Units Matched to the Service

- **Interactive API:** good requests over total eligible requests; optionally supplement with high-percentile latency.
- **Business transactions:** successfully completed transactions over total attempted transactions.
- **Queue workers:** tasks completed on time over tasks due or received.
- **Scheduled jobs:** runs completed on time over scheduled expected runs.
- **Content delivery services:** ratio of requests or active checks receiving valid content.

For workers or scheduled jobs, request rate is not a suitable SLI when no requests arrive during idle periods. Measure heartbeats, oldest task age, processing latency, completion ratios, and expected completion deadlines.

### Separating SLOs by Evidence Source

A service can use multiple complementary SLIs:

1. Real-traffic SLIs reflecting the experience of requests that actually occurred.
2. Synthetic SLIs testing a representative journey even without real users.
3. Data-pipeline SLIs confirming metrics are collected and queried on time.

These SLIs answer different questions. Do not merge them into one ratio if their denominators, frequencies, or meanings differ. Specify clearly which SLO protects user experience, which protects observability, and how each SLO is reported.

When using synthetic checks as an SLO data source, define probe frequency, test locations, success criteria, and how failures of the probing infrastructure itself are excluded. Probes too infrequent can miss brief outages; probes too frequent can create unnecessary load or cost.

## 5. Using Synthetic Checks During Low Traffic

Synthetic checks actively issue scheduled test requests to verify the service can handle a critical journey. They are especially valuable when:

- The service has very few users or uneven traffic.
- A feature must remain available even off-peak.
- You cannot wait for real requests to arrive before discovering the service is broken.
- You need to verify the full path including DNS, TLS, gateway, authentication, and dependencies.

A good probe reflects realistic behavior, uses sensible timeouts, and validates meaningful outcomes. Checking only HTTP 200 may miss cases where returned content is wrong or the transaction fails to complete.

For example, a checkout probe might:

1. Call a verification endpoint or use a safe test account.
2. Create a test transaction session in a test-designated environment or flow.
3. Confirm the service returns the right state and the business step completes.
4. Record latency, result code, and probe execution region.
5. Clean up test data if the workflow creates records.

Never allow test transactions to affect real customers or business metrics. If probes send requests into the same metrics as real users, label or isolate the flow so business SLIs stay accurate. Also protect probe credentials and monitor the health of the probing system itself.

### Avoiding False Alarms from a Single Probe

A probe can fail because the probe runner's network hit an issue. For critical alerts, require confirmation across consecutive attempts or multiple independent locations. However, requiring multiple locations to fail simultaneously can delay detecting a single-region outage. Choose logic matched to the user scope you protect:

- Probes from a single region can detect localized issues.
- Probes from multiple regions can confirm widespread outages.
- An independent probe targeting a core endpoint can trigger quickly if that capability goes down.

## 6. Combining Error Ratios with Minimum Request Volume

At low traffic, a high error ratio can stem from very few samples. You can require a minimum request count before paging on a ratio.

Illustrative example:

~~~text
PAGE when:
  error_ratio_5m > 2%
  AND
  request_count_5m >= 100
~~~

This condition prevents paging on a single isolated sample. Yet it can miss a low-traffic service where a single failure already renders a core capability unusable. Thus, a minimum sample gate applies only to ratio alerts; separate alerts are needed for synthetic failures, critical absolute error counts, or lost service ingress.

The PromQL example below illustrates a 5xx ratio alert gated on at least 100 requests in a 5-minute window:

~~~promql
(
  sum by (service) (
    increase(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
~~~

This example illustrates the logic. Verify that metrics have complete series, `status` labels have accurate semantics, counters are properly initialized, and windows contain sufficient samples. If the denominator is 0 or queries return no series, a ratio comparison provides no proof that the service is healthy. Track data status separately.

Do not rely solely on a minimum sample threshold for every low-traffic case. You can combine:

- Error ratios when sample counts are sufficient.
- Absolute error counts when a specific number of failures causes impact.
- Synthetic checks for critical functionality.
- Zero-traffic alerts when demand is expected.
- Missing-data or query-error alerts to protect the pipeline.

## 7. Detecting Vanished Traffic When Demand Should Exist

A zero-traffic alert makes sense only when the service expects traffic during the evaluated window. That expectation can come from operating schedules, baselines, upstream input counts, or an upstream service.

Methods to identify expectations:

- Compare against historical traffic at the same hour on similar days.
- Use operating schedules so checks activate only when the service should run.
- Compare requests received by the gateway against requests processed by the application.
- Track events emitted by upstream producers against events received by consumers.
- Use heartbeats or periodic signals if the system must continuously emit liveness.

This simple PromQL example only checks that checkout's total request counter did not increase over 10 minutes:

~~~promql
sum(increase(http_requests_total{service="checkout"}[10m])) == 0
~~~

This condition detects zero increase only while the metric series exists and the query returns a result. If the metric vanishes completely, the expression may return no series and fail to fire. Likewise, do not page purely because the result is 0 if checkout legitimately receives no demand at that hour.

To detect missing data, use an independent check such as scrape status or exporter heartbeat:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

This expression detects zero matching samples over a 5-minute window. For multi-instance jobs, it fires only when the entire selected series set vanishes; add per-instance checks or expected target lists if losing individual instances must be detected.

## 8. Handling Zero Traffic by Workload Type

### Interactive APIs or Services

When users can call the service anytime, use synthetic probes to verify core endpoints. When real traffic is 0 while probes pass, check upstream callers or expected demand. When probes fail consistently, evaluate paging based on API criticality.

### Queue Workers

An empty queue with no new tasks can be normal. Never raise error alarms simply because a worker receives no requests or processes no tasks for a few minutes.

Better signals include:

- Queue depth.
- Age of the oldest task.
- Tasks received and completed.
- Time since last successful processing.
- Consumer heartbeat and broker connection status.

An empty queue, fresh heartbeat, and zero incoming tasks are usually normal. Growing queue depth, rising oldest-task age, and zero throughput signal a likely stuck worker. If the queue is empty while heartbeats disappear, check the consumer or control pipeline.

### Scheduled Jobs

Scheduled jobs do not emit continuous traffic. Alert when a scheduled run fails to start, fails to finish before its deadline, or misses its job heartbeat. Track last run timestamp, runtime duration, outcome status, and when the next run must complete.

### Event-Driven Services

A consumer can go silent when upstream stops emitting events. Reconcile events emitted upstream, received by the broker, processed by the consumer, and lag of the oldest event. If upstream emits zero events contrary to expectation, the fault may lie at the source rather than the consumer.

## 9. Multi-Signal Alert Configuration Example

Suppose checkout must serve continuously. The team wants to catch functional failures even during low-transaction hours while avoiding error-ratio alerts from small samples. Independent rules can be structured as follows:

~~~yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatioWithVolume
        expr: |
          (
            sum(increase(http_requests_total{service="checkout",status=~"5.."}[5m]))
            /
            sum(increase(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
          and
          sum(increase(http_requests_total{service="checkout"}[5m])) >= 100
        for: 2m
        labels:
          severity: page
          team: payments

      - alert: CheckoutSyntheticProbeFailed
        expr: probe_success{service="checkout"} == 0
        for: 1m
        labels:
          severity: page
          team: payments

      - alert: CheckoutScrapeMissing
        expr: absent_over_time(up{job="checkout"}[5m])
        for: 1m
        labels:
          severity: warning
          team: platform
~~~

This configuration is illustrative and must be adapted to actual labels and deployments. The first rule evaluates the ratio only with sufficient volume. The second rule actively verifies serving ability. The third rule catches one form of scrape data loss. In multi-instance or multi-region systems, partition and check absence per scope so one affected region is not missed.

Do not treat these three rules as mutually exclusive substitutes. A failing probe may be a network issue at the probe point; a missing scrape may be a telemetry issue; a high error ratio reflects real requests. When multiple signals fire together, they help isolate root cause and blast radius.

## 10. Runbook for Low or Zero Traffic

When a low-traffic or no-traffic alert fires, on-call engineers can investigate in order:

1. **Confirm the time window.** Is this an expected quiet period or outside operating schedule?
2. **Check data health.** Do metrics have recent samples? Do queries return zero, empty results, or errors? Are scrape targets still up?
3. **Compare points along the path.** Is the gateway receiving requests? Are upstreams sending them? Is the application processing them?
4. **Run synthetic checks.** Are key endpoints and journeys working from user regions?
5. **Check workload-specific signals.** Does the queue have backlog? Is a scheduled job overdue? Does the consumer have a heartbeat?
6. **Assess SLO and impact.** Are requests or tasks failing? Is the error budget burning? Which regions or tenants are affected?
7. **Choose action and route.** Open an incident, hand off to the owning team, check upstreams, or fix the observability pipeline based on evidence.
8. **Verify recovery.** Traffic or jobs resume, probes pass, fresh data is collected, and the SLI can be evaluated again.

Notifications should clearly indicate whether the alert reflects zero traffic, a failed probe, or missing data. Runbooks must link to traffic dashboards, target health, synthetic checks, queues, or job schedules.

## 11. Testing and Tuning Low-Traffic Alerts

Before enabling paging, verify these scenarios:

- Zero requests during quiet hours while synthetic checks still pass.
- Low traffic with one failed request.
- High traffic with error ratios breaching the SLO.
- Zero traffic while upstream continues sending requests.
- Gateway receives no requests while direct endpoint still works.
- Synthetic check fails from one region while passing in another.
- Request metrics vanish or scrapes fail.
- Worker has an empty queue and healthy heartbeat.
- Worker has growing backlog with zero throughput.
- Scheduled job misses its deadline.

Measure both false positives and false negatives. If minimum sample size is too high, errors in low-traffic services may go undetected. If minimum sample size is too low, a single test request can push the error ratio past threshold. If probes run too infrequently, short outages go missed. If probes run too often or from many regions, control load and cost.

After rollout, monitor zero-traffic alert counts, probe failure rates, detection latency, incidents discovered manually, and monitoring pipeline data-loss events. Review traffic expectations whenever business schedules, callers, architecture, or regional distribution change.

## 12. Self-Check Exercise

An internal API normally receives 5 to 20 requests per hour during business hours and almost none at night. The on-call team has three signals:

- Request rate over 10 minutes equals 0.
- Synthetic probe runs every minute and returns success.
- Target scrape has fresh samples and `up` status equals 1.

**Question 1:** Should this page because request rate is 0 at 2:00 AM?

**Answer:** No, if that hour is outside demand schedules and probes remain green. This is likely a normal quiet period.

**Question 2:** If at 10:00 AM request rate suddenly drops to 0 while the probe still passes, what should be checked?

**Answer:** Check upstreams, gateway, DNS, routes, and callers. The service may be healthy yet disconnected from real ingress traffic.

**Question 3:** If probes fail continuously while request metrics still have zero samples, should we wait for minimum sample volume?

**Answer:** No. Minimum sample gates only protect ratio alerts on real requests. Independent probes already prove the feature is down; act according to API criticality.

**Question 4:** If a worker has an empty queue and no new jobs while heartbeats keep updating, is that an incident?

**Answer:** Usually no. Verify whether upstreams are expected to enqueue jobs during that period. An empty queue with a healthy heartbeat can be normal state.

## Key Takeaways

Zero requests does not mean zero errors, nor does it mean the service is healthy. For request-based SLIs, a zero denominator means there are no observations to compute a ratio. Combine actual traffic with expected demand, minimum samples, synthetic checks, and independent health signals. For workers and scheduled jobs, use queue depth, heartbeats, deadlines, and completion status. Clearly distinguish no demand, lost service ingress, and lost monitoring data to alert the right people at the right time.
