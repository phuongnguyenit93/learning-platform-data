# Distinguishing Outside-In and Inside-Out Monitoring

A service can look healthy from the server side while still failing for users. CPU, memory, and process counts can all be normal while DNS fails to resolve, a TLS certificate expires, a network region becomes unreachable, or a transaction fails at the final step. Conversely, a server with high CPU does not necessarily impact users if load is still being handled within committed limits.

Therefore, signal design for `DEVOPS_ALERTING_STRATEGY` needs to combine two perspectives: **outside-in (black-box) monitoring** to verify whether the service actually meets consumer needs, and **inside-out (white-box) monitoring** to understand how internal components are behaving and why outcomes might degrade. These two perspectives complement each other, keeping alerts grounded in service health, SLOs, and user impact.

## Learning Outcomes

After this lesson, you will be able to:

- Explain the differences between outside-in and inside-out measurements, and between black-box and white-box monitoring.
- Choose appropriate outside-in checks for critical endpoints, protocols, and user journeys.
- Select internal signals from metrics, logs, and traces to observe traffic, errors, latency, saturation, and dependencies.
- Recognize the blind spots of each perspective and combine them to identify both impact and root cause.
- Design alerts based on external symptoms while using internal signals for diagnosis or early warning when clear actions exist.

## 1. Two measurement perspectives

### Outside-in monitoring: is the service meeting consumer expectations?

Outside-in monitoring observes the service through the interface that real users or consuming systems use. The probe sends requests to an entry point, executes an operation, or observes a transaction, then evaluates the received outcome. It does not need to know how many pods, processes, or servers back the service.

This perspective is commonly called **black-box monitoring** because measurements evaluate observable behavior without accessing the service's internal structure. Measurement points can sit on the Internet, in a corporate network, in another cloud region, or inside a specific consumer group's network. "Outside" means outside the observation boundary of the service being measured, not necessarily always a machine outside the company.

Examples of outside-in questions:

- Does DNS resolve the service domain name?
- Do TCP connections and TLS handshakes complete?
- Does the endpoint return the right result within an acceptable timeframe?
- Can users log in, search, or complete a test transaction?
- Is the service reachable from key geographic regions or networks?
- Can an internal consumer call the API along the exact path it uses in production?

Outside-in monitoring excels at answering **"are consumers receiving the expected outcome?"**. It is especially valuable for assessing end-to-end availability, latency, journey correctness, and issues at the DNS, CDN, gateway, firewall, network, or certificate layers.

### Inside-out monitoring: how are internal components operating?

Inside-out monitoring collects telemetry emitted by the application, runtime, platform, and dependencies. The observability system can see request counts processed, error ratios by route, time spent per step, queue lengths, database connection counts, CPU and memory usage, and worker state.

This perspective is commonly called **white-box monitoring** because measurements use information about internal structure and behavior. It answers questions such as:

- Which component is handling heavy request volume or generating errors?
- Is latency increasing in the application step, database, or a dependent service?
- Are workers stopped, resource-starved, or falling behind?
- Are connection pools, thread pools, queues, or caches nearing exhaustion?
- Are errors concentrated in a specific version, deployment region, tenant, or operation type?

Inside-out monitoring helps explain symptoms, detect risks before users notice, and isolate causes. However, a component reporting "healthy" on internal checks does not prove that the entire user journey works.

### Quick comparison

| Dimension | Outside-in / black-box | Inside-out / white-box |
|---|---|---|
| Observation point | From the user or consumer side | From the application, runtime, infrastructure, and dependencies |
| How it measures | Sends requests, runs test journeys, or captures real experiences | Collects metrics, logs, traces, and platform telemetry |
| Core question answered | Does the service respond accurately and on time? | What is happening inside and where? |
| Strengths | Confirms reachability and end-to-end outcomes | Detailed, well-segmented, supports investigation and early warning |
| Blind spots | Hard to pinpoint internal causes; synthetic journeys may not represent all users | Can miss network path issues or uninstrumented journeys; good internal metrics do not guarantee good UX |
| Examples | Multi-region login checks | API error ratio, DB query latency, CPU, and queues |

Neither perspective completely replaces the other. A reliable design identifies which signals confirm impact and which signals help locate the cause.

## 2. Forms of outside-in monitoring

### Availability checks at connection and protocol layers

Basic checks can follow each layer:

1. **DNS:** does the domain name resolve to the expected address?
2. **TCP:** can a connection be established to the service port?
3. **TLS:** is the certificate valid, matching the hostname, and unexpired?
4. **HTTP or application protocol:** does the endpoint respond according to the contract?
5. **Content and semantics:** does the response contain the right data or status, rather than merely returning a success status code?

Each layer helps isolate a different failure mode. For example, a successful TCP connection followed by an HTTP 503 error indicates the network path to the port works, yet the service or gateway layer cannot serve requests. An HTTP 200 response is also not necessarily a success if the body reports a business error or stale data.

### Synthetic monitoring and journey testing

**Synthetic monitoring** proactively generates requests simulating a user operation on a schedule. Checks can call a single endpoint or walk through multiple journey steps.

For example, a synthetic check for a login service might:

1. Open the login page or call the login entry point.
2. Submit credentials for a dedicated test account.
3. Verify the system creates a valid session.
4. Access a protected resource.
5. Verify content and response time meet requirements.
6. End the session and clean up any generated test data.

A check that only calls `/health` can detect an unresponsive endpoint, but cannot confirm that users can log in. Synthetic journeys provide higher value when they verify the actual outcome you need to protect.

When designing synthetic checks:

- Select journeys representing critical functions and keep step counts manageable so results remain easy to interpret.
- Run from regions or networks representative of the user groups to protect.
- Use dedicated test accounts and test data; never create real transactions or alter customer data.
- Ensure operations are safely repeatable, include cleanup mechanisms, and bound generated load.
- Set timeouts, schedules, and confirmation counts aligned with SLOs; avoid excessive retries that mask failures or create extra load.
- Record the failing step, execution region, and timestamp so on-call can investigate.

Synthetic monitoring shows whether the system can complete a journey at check time. It does not fully represent all real devices, networks, accounts, or transactions, so corroborate it with real-user data.

### Real User Monitoring (RUM)

**Real User Monitoring** collects experience data from real user sessions, usually in the browser or client application. RUM can reveal page load times, interaction latency, client-side error rates, device types, app versions, and regional distributions.

RUM answers what real users are actually experiencing. It uncovers discrepancies that a handful of synthetic probes can miss, such as a specific browser version, mobile network, or user segment encountering errors.

RUM has several limitations:

- Data only appears when users are active; without traffic, it cannot confirm service availability.
- User traffic is not evenly distributed across regions or segments.
- Client data can be missing due to blockers, network drops, or collection configuration.
- Personal data, credentials, and sensitive content must be minimized in telemetry.

Synthetic monitoring and RUM complement each other: synthetic checks provide controlled samples that run even during low traffic; RUM reflects the real distribution of user experience.

## 3. Forms of inside-out monitoring

### Metrics: aggregatable trends and states

Metrics are structured numeric measurements over time. Common types include:

- **Counter:** monotonically increasing values, such as total requests, total errors, or total completed jobs (resets on process restart).
- **Gauge:** values that can go up or down, such as open connections, queue depth, or memory usage.
- **Histogram:** distributions of observations, such as request processing duration or payload size.
- **Summary:** quantile aggregations computed at the emitter; understand the limitations when aggregating across multiple instances.

Application metrics should reflect traffic, errors, and latency. Resource metrics help identify saturation:

| Category | Question | Example metrics |
|---|---|---|
| Traffic | How much work is passing through? | Requests/sec, jobs accepted, transactions started |
| Errors | How much work is failing? | Error count, error ratio, retries, timeouts |
| Latency | How fast or slow is work completing? | Processing duration histogram, p95/p99 percentiles |
| Saturation | Which resource or capacity is nearing its limit? | CPU, memory, thread pool, connection pool, queue depth |
| Dependencies | Are required services operating steadily? | DB query latency, cache hit rate, broker publish failures |

RED is commonly used for request-handling services: **Rate**, **Errors**, and **Duration**. USE is commonly used for resources: **Utilization**, **Saturation**, and **Errors**. These frameworks help guide instrumentation questions; they do not by themselves determine alert thresholds or severities.

### Logs: events and contextual details

Logs record events occurring at a point in time. Structured logs allow filtering by service, operation, severity, version, region, request ID, or error code. They are useful when determining which branch a specific request took or why an operation failed.

Logs should not be the sole source for calculating all SLIs. High log volume, inconsistent formats, sampling, or dropped records can make counts inaccurate. Use metrics for continuous aggregation and logs for investigative context. Do not log passwords, tokens, secret keys, or unnecessary personal data.

### Traces: the path of a request across components

A distributed trace describes a single request or transaction across services as a tree of parent-child spans. Traces show how much time was spent at each step, which component called which, and where errors occurred.

For example, checkout might take 4 seconds. A trace shows 3.2 seconds spent calling the payment provider, 500 ms in the database, and the rest in the application. Looking only at total latency tells on-call there is a problem, not which step accounts for most of the time.

Traces must be sampled intentionally. If you keep only successful traces or sample at too low a rate, rare but severe errors may not be captured. Ensure trace context propagates across relevant calls and link traces with logs or metrics whenever possible.

### Platform and dependency telemetry

Internal signals also cover runtime and platform state:

- Restart counts, readiness/liveness states, and rollout history.
- CPU throttling, memory, disk I/O, disk space, and network errors.
- Active worker counts, queued jobs, oldest job age, and retry rates.
- Database connections, lock waits, slow queries, replication lag, and connection pools.
- Broker consumer lag, publish failures, partition imbalance, and dead-letter queues.

An internal health check typically confirms only a narrow set of conditions. Liveness may indicate the process still responds; readiness may indicate the instance can accept traffic by its local criteria. They do not by themselves prove an end-to-end transaction succeeds or all regions have access.

## 4. Strengths and blind spots to recognize

### When outside-in reports errors while inside-out looks normal

Common possibilities:

- DNS, CDN, WAF, load balancer, firewall, or TLS certificates failed on the path from a region.
- A subset of users, ISPs, devices, or client versions is impacted, masked by aggregate metrics.
- Synthetic probes take a different network path or use different accounts than real users.
- The application returns a technical success status while the business outcome is wrong or missing.
- Instrumentation sits behind a gateway layer and therefore misses requests that never reached the application.

In this situation, segment results by region, endpoint, client, and journey step. Check DNS, TLS, gateway, and RUM data. Do not dismiss outside-in measurements as wrong just because application CPU and error rates have not risen.

### When inside-out reports anomalies while outside-in remains healthy

Common possibilities:

- CPU or memory load is high, yet headroom remains and user latency stays within SLO.
- One instance failed, but traffic was load-balanced to healthy instances.
- Queue depth rose briefly while job age stayed within bounds.
- A metric has an incorrect label or denominator, or a scheduled batch job created periodic load.
- An incident is in an early stage, not yet impacting users, though it may escalate.

This is where internal signals can generate early warnings or tickets for the owning team. Only page when the signal predicts an outcome requiring immediate intervention, has well-understood thresholds, and has a concrete action.

### Combined interpretation table

| Outside-in | Inside-out | Interpretation and investigation direction |
|---|---|---|
| Bad | Bad | Likely a genuine service incident; use traces, logs, and metrics to isolate cause while confirming user scope |
| Bad | Normal | Inspect network path, DNS, TLS, gateway, client, region, and instrumentation blind spots |
| Good | Bad | Assess early risk, headroom, self-recovery capability, and trends; consider owned internal alerts |
| Good | Good | No signs of degradation at measurement time; continue monitoring and verify measurement coverage |

"Good" from both perspectives does not guarantee everything is fine. Critical journeys may be missing, probes may run too infrequently, telemetry data may be dropped, or a user group may be excluded from measurement. Coverage and measurement quality must also be managed.

## 5. Combining both perspectives in alert design

### Start from the user outcome to protect

For each critical service, choose one or more journeys and define success conditions. From there, select SLIs and identify measurements that observe outcomes at the service boundary.

Example for a login API:

- Protected outcome: valid users establish a session and access a protected resource.
- Availability SLI: ratio of valid login attempts completing successfully.
- Latency SLI: ratio of valid login attempts completing within the time limit.
- Outside-in: synthetic login from key regions and RUM tracking client-side login duration.
- Inside-out: request rate, error rate per auth step, user store query latency, cache hit rate, connection counts, and login flow traces.

Outside-in confirms the journey works; inside-out explains which auth step, data store, or dependency is causing problems.

### Use external signals for symptoms, internal signals for diagnosis

A practical guideline:

- Service-level alerts should prioritize symptoms reflecting SLIs or journeys users care about.
- Internal alerts should point to actionable risks, such as queues exceeding maximum age, disk space nearing exhaustion, or connection pools near saturation.
- Dashboards and runbooks should place related signals side by side so on-call moves quickly from impact to cause.
- Do not create a paging alert for every internal metric. Weigh impact, trend, time remaining before hitting limits, and available actions.

If a major incident triggers multiple sub-signals simultaneously, grouping and inhibition can reduce duplicate notifications. For example, a "checkout SLI violated" alert can serve as the primary alert; per-instance latency or DB connection error alerts can be grouped by service as diagnostic context. Suppression rules must be designed carefully so independent incidents are never masked.

### Correlate data for fast investigation

Both perspectives combine well only when data can be correlated. Standardize a shared set of labels and identifiers, such as:

- `service`: service name per the operations catalog.
- `environment`: environment such as production or staging.
- `region`: deployment region or probe execution region.
- `operation`: journey, endpoint, or business operation.
- `version`: application version or release.
- `dependency`: relevant dependency when measuring outbound calls.
- `probe`: synthetic check name.
- `trace_id` or `request_id`: identifier to link logs and traces for a specific transaction.

Do not place user IDs, emails, tokens, or unbounded data into metric labels. High-cardinality labels increase storage costs and degrade query performance. Request or trace identifiers belong in access-controlled logs and traces.

## 6. Practical example: checkout service

Suppose an e-commerce platform has a checkout journey consisting of cart validation, inventory reservation, payment, and order persistence. The operations team deploys two groups of measurements.

**Outside-in:** a synthetic transaction runs from two geographic regions, hits the checkout entry point, uses a test account, creates a cancellable test order, and confirms the final state. RUM collects real-user checkout durations and client errors.

**Inside-out:** the application emits metrics for checkout counts by status, step durations, inventory and payment call errors, worker queue depth, and database connection pools; traces connect steps within a transaction; logs record error codes and request IDs.

Possible scenarios:

1. **Probe fails in one region, succeeds in another; app metrics are normal.** Investigate DNS, CDN, routing, or connectivity from that region. Segment RUM by region to check if real users are similarly affected.
2. **Both probes and RUM show slow checkout; traces show the payment call takes most of the time.** Service alerts reflect the latency SLI; traces help identify the payment dependency as the slow step.
3. **Queue depth increases while job age stays low; synchronous checkout still meets SLO.** Monitor the trend and consumption capacity; if no impact threatens yet, use a low-severity internal alert or dashboard visibility only.
4. **Checkout success ratio drops while HTTP 200 stays high.** Inspect business events and order states. The app might be returning success responses before transactions are properly persisted.
5. **CPU spikes on one instance and it restarts; probes still succeed via load balancing.** Check remaining capacity, healthy instance count, and fault tolerance. If redundancy is running low, internal alerts need action before SLIs degrade.

This example shows why you should not ask only "is the server running?". Ask "can users complete their transactions?", then use internal telemetry to find which step is degrading the outcome.

## 7. Building a signal catalog and checking coverage

A signal catalog helps operations teams understand what question each measurement exists to answer. For each signal, document:

| Field | What to record |
|---|---|
| Signal name | Recognizable name tied to the service or journey |
| Perspective | Outside-in, RUM, or inside-out |
| Purpose | Operational question the signal answers |
| Source and location | Probe, client, application, runtime, platform, or dependency |
| Scope | Service, endpoint, operation, region, and environment |
| Frequency / window | Probe interval or metric aggregation method |
| Good condition | Expected outcome or value range considered normal |
| Owner | Team responsible when the signal becomes abnormal |
| Action | Dashboard, runbook, query, or investigation step |

After building the catalog, review these questions:

- Does every critical journey have at least one measurement confirming end-to-end outcomes?
- Are any important regions, networks, endpoints, or user groups unobserved?
- Are internal signals present for dependencies capable of breaking the journey?
- Can external alerts be linked to internal dashboards, logs, and traces?
- If probes stop running or the telemetry pipeline fails, will operations know the measurement itself has gone blind?
- Are test accounts, test data, and synthetic traffic managed safely?
- Do metrics have bounded labels and clear denominator definitions?

The health of the observability system itself must also be monitored. A probe that stops reporting can leave dashboards looking quiet while the service is failing. Distinguish "no errors observed" from "no data observed".

## 8. Template for a measurement plan

The YAML example below illustrates documenting both perspectives for a journey. It is a reference documentation template, not mandatory configuration for a specific monitoring tool.

```yaml
service: checkout
journey: place_order
protected_outcome: valid order is persisted exactly once

outside_in:
  - name: checkout_synthetic
    method: controlled test transaction
    vantage_points:
      - region-a
      - region-b
    assertions:
      - endpoint is reachable
      - test transaction reaches completed state
      - completion time stays within target
    owner: commerce-on-call
  - name: checkout_rum
    method: telemetry from real user sessions
    dimensions:
      - region
      - client_version
      - operation

inside_out:
  metrics:
    - checkout_requests_total
    - checkout_failures_total
    - checkout_duration_seconds
    - payment_dependency_duration_seconds
    - order_queue_oldest_job_age_seconds
  logs:
    fields:
      - service
      - operation
      - error_code
      - request_id
  traces:
    spans:
      - validate_cart
      - reserve_inventory
      - authorize_payment
      - persist_order

correlation:
  common_dimensions:
    - service
    - environment
    - region
    - version
    - operation
  runbook: runbook-checkout
```

When putting the template into practice, verify metric names, labels, regions, and owning teams against your organization's systems. Do not copy example names verbatim into production configs if they do not exist.

## 9. Hands-on exercise

Pick a critical service you can describe, such as login, payments, search, or data sync. Complete the exercise:

1. Write one sentence describing the outcome users need and a verifiable success condition.
2. Choose one outside-in measurement. Specify execution locations, protocol or journey, frequency, and assertions.
3. Choose three inside-out signals across metrics, logs, or traces. For each signal, write the investigative question it answers.
4. Describe one scenario where outside-in fails while inside-out may remain normal, and how to investigate.
5. Describe one scenario where inside-out is abnormal without affecting users yet, and the criteria for deciding whether to page.
6. Draft an alert payload containing the service, symptom, impact scope, owner, and links to dashboards or runbooks.

Self-check by having someone else read your measurement plan. Can they tell whether users are affected? Do they know which measurements confirm incidents and which signals help find root causes? Would they notice if a measurement lost data? If not, clarify the scope, success conditions, and telemetry correlation.

## Conclusion

Outside-in shows whether the service truly meets user and consumer needs. Inside-out shows how components process work and where degradation may originate. Use external measurements to confirm outcomes and blast radius; use internal telemetry to explain, detect early risks, and guide action. When both perspectives share service, journey, and operational identifiers, alerts become better grounded and on-call engineers move faster from detection to resolution.
