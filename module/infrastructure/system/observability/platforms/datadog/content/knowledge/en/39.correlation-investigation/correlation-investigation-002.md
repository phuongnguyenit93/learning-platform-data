# Going from User Symptoms to the Affected Service

“I clicked place order and the screen just kept spinning” is an accurate description of the user experience, not yet a technical error name. The user could be waiting on browser processing, a network request, an API gateway, a business service, or a dependency. Starting by opening the dashboard of a familiar service easily causes investigators to miss the part of the path that actually has a problem.

The goal of this investigation step is to turn a user report into a chain of evidence: which action, during which time window, which request was involved, and which service was affected. In Datadog, you can connect RUM to APM, then use logs, metrics, and the dependency map to verify scope. Pointing out which service to investigate first does not mean root cause has been confirmed.

The running example is a shopping app `shop-web` calling `checkout-api`, which then calls `inventory-api` to reserve stock. All names, timestamps, and numbers below are constructed illustrations; they do not describe a real incident.

## 1. Define the Output of the Investigation Step

A result ready for handoff should answer:

| Question | Example verifiable output |
| --- | --- |
| What could the user not do? | Could not complete the order placement action on the checkout page |
| When and where? | Around 14:05–14:15, production environment, specific web version |
| What is the client-side evidence? | A view/session containing a failed or slow order-placement request |
| Which service is directly involved? | Request linked to the entry span of `checkout-api` |
| What is the known impact scope? | Order-placement requests in one version/region; not yet concluding system-wide |
| Where to investigate next? | Stock-reservation span and related logs in `inventory-api` |
| What remains unclear? | Not yet confirmed why the dependency processed slowly |

Distinguish three concepts:

- **User symptom:** what they see or the task they could not complete.
- **Affected service:** the service whose function, latency, or outcome was impacted in that flow.
- **Suspected origin:** the component suggested by current evidence as needing deeper investigation.

A failing dependency can make multiple upstream services slow at the same time. Conversely, an entry service can construct an invalid request causing a dependency to return a legitimate error. Keep both the call chain and business semantics intact before assigning responsibility.

## 2. Turn the Report into a Search Scope

From a brief report, record what is known and what is missing. You do not need to wait for every piece of information before checking existing data.

| Information | Why it helps | When unavailable |
| --- | --- | --- |
| Timestamp and timezone | Narrows down the incident window | Use an estimated range and record uncertainty |
| Page or screen | Narrows the user journey | Start from the described business feature |
| Action | Separates page-load errors from submission errors | Inspect actions around the reported time |
| Expected vs actual result | Defines what counts as failure | Avoid equating every HTTP 4xx with an incident |
| Device, browser, app version | Identifies affected cohort | Compare across collected attributes |
| Session, request ID, or support code if available | Finds a specific execution | Use time range and non-sensitive attributes |

Initial investigation ticket example:

```text
Report: clicked Place Order, waited about 10 seconds, then saw a retry message
Time range: 14:05–14:15, UTC+07:00
Application: shop-web
Environment: production
Page: /checkout
Unknown: browser, specific request, service returning error
```

Timezones must be normalized when cross-referencing. 14:10 UTC+07:00 corresponds to 07:10 UTC. A chart shifted by seven hours can look like there is no incident even though all data was ingested.

Open a window wide enough to cover before and after the reported time to spot the onset, then narrow it down. Do not open an entire month and pick a random error event just because it has a similar name. Keep the same time range when switching between RUM, APM, and logs; if you expand it, state why.

## 3. Start from the Observed Experience

If the application has RUM, select the right application and environment, then locate a matching session or view. RUM distinguishes session, view, action, error, and resource; events on the same page are linked to the view via `view.id`. Choose the right event type before searching with attributes specific to that type. [Search RUM events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

For the example, the path may look like:

```text
Reported session
  → View /checkout
    → Action Place Order
      → Resource POST /orders
        → Linked backend trace, if collected and correlated
```

This is a path for following evidence within the same journey, not a claim that every action automatically contains every error or request occurring near it. Inspect the timeline and actual data to confirm which action led to which request.

### 3.1. Find a Specific View or Session

An illustrative query when the application names the view `/checkout`:

```text
env:prod service:shop-web @view.name:"/checkout"
```

Replace environment and service names with actual values; the example uses `prod`, do not assume every organization names it that way. Select the View type to inspect the page, or open the associated session from a found event.

If a session ID was provided by support workflows, use it to find the exact journey rather than searching all users with personal information. If multiple sessions match, cross-check time, version, and behavior before choosing one as a sample.

### 3.2. Read the Timeline Before Jumping to the Backend

The RUM event side panel includes a Waterfall showing related events in the view. You can filter by time or attributes; resources can link to correlated backend traces. [RUM Events Side Panel](https://docs.datadoghq.com/real_user_monitoring/explorer/events/).

In the sample view, determine:

1. Did the user trigger the place-order action?
2. Was a corresponding request issued?
3. When did the request start and end, and what response was received?
4. Did any JavaScript error or browser activity occur before the request was sent?
5. After the response, did the UI advance to the next step or remain stuck?

Illustrative timeline:

| Relative time | Event | Initial meaning |
| --- | --- | --- |
| 0 ms | Action Place Order | User interacted |
| 60 ms | Start `POST /orders` | Request to inspect exists |
| 8,100 ms | Received HTTP 504 | Error response on the call path |
| 8,150 ms | Retry message displayed | Matches reported symptom |

This sequence identifies a candidate request. It does not yet tell whether the gateway timed out on its own, the stock-reservation service was slow, or networking between components had issues.

### 3.3. Branch Based on Frontend Evidence

| Observation | Reasonable next step | What not to conclude yet |
| --- | --- | --- |
| No request, JavaScript error before handler | Check frontend version and script errors | Backend definitely caused the error |
| Request present and HTTP 5xx | Open corresponding request/trace, locate response origin | Last service in diagram is root cause |
| Network request with no readable response | Check network, CORS, edge, and available backend data | Service never received the request |
| Request returned 2xx but UI still reports failure | Inspect payload, business outcome, and frontend handling | Transaction definitely succeeded because HTTP 200 |
| Delay before request started | Inspect browser processing and user journey | All that time is API latency |

RUM resources carry attributes such as method, URL/path, and status code for fetch/XHR requests. They help separate a business API from images, scripts, or analytics calls appearing in the same view. [RUM Browser Resource Data](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

## 4. From User Resource to Backend Service

Select the right business request before opening a trace. The checkout view might include inventory checks, order submission, analytics, and image loads. The slowest request on the whole page is not necessarily the one blocking order placement.

To find a group of order-placement requests in RUM, select the Resource type and use an illustrative query:

```text
env:prod service:shop-web @resource.method:POST @resource.url_path:"/orders"
```

You can add a status condition when looking for HTTP error requests:

```text
@resource.status_code:[500 TO 599]
```

Do not keep the 5xx filter if investigating HTTP 200 responses with business failures, or requests with no readable response. Filters are how you pose questions to the data; choosing the wrong condition can exclude the very events you need.

### 4.1. Conditions for RUM–APM Correlation

Datadog links frontend requests to backend traces via distributed tracing. For browsers, the backend must be instrumented, matching first-party URLs must be listed in `allowedTracingUrls`, and the corresponding trace must be ingested. Context propagation settings must match the backend. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

When a link exists, open the trace directly from the resource instead of hunting for a trace around that timestamp. A trace ID provides stronger correlation than two charts both spiking at 14:10. After opening it, still verify endpoint, time, and environment to ensure you are reading the intended request.

A public hostname like `api.shop.example` may point to a gateway serving many services. Do not mechanically treat the hostname as the backend service name. The actual service must be confirmed from spans, gateway routes, or a known routing source.

### 4.2. If There Is No Trace to Open

Not seeing a trace does not mean the request never reached the backend. Check each layer separately:

| Layer | Verification question |
| --- | --- |
| Search scope | Are application, env, time, and request right? |
| Browser instrumentation | Is the request a tracked type and is the URL properly configured? |
| Context propagation | Do gateways/proxies forward context using a mechanism the backend supports? |
| Backend instrumentation | Does the receiving service emit spans for that request? |
| Sampling and retention | Was the detailed data ingested and still retained? |

For cross-origin requests, tracing headers trigger CORS requirements; the server must allow those headers and handle preflight requests per configuration. Missing configuration here must be handled for specific origins rather than enabling tracing to all third parties to test. [RUM–APM Tracing Headers and CORS](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

If a trace ID is unavailable, you can search by a request ID from support workflows or gateway logs, then cross-check route, status, and timestamp. This is an alternative correlation path whose certainty must be documented; matching timestamps alone do not prove two records belong to the same request.

Do not raise system-wide collection rates immediately when a single trace is missing. Identify which layer is missing first; then, if additional collection is needed, choose a scope and duration suited to the investigation question.

## 5. Read the Trace to Identify Affected Services

Trace View lets you inspect a trace via flame graph, span list, waterfall, or map, along with span metadata. The header shows the root service/resource, trace ID, and duration; the span timeline lets you read the specific call path. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Illustrative flow:

```mermaid
flowchart LR
    U["User: Place Order"] --> W["shop-web"]
    W --> G["api-gateway"]
    G --> C["checkout-api"]
    C --> I["inventory-api"]
    I --> D["Stock reservation DB"]
```

This is the example's architecture diagram. An actual trace only confirms the components and relationships observed in the data; do not fill in missing spans by guessing from the diagram.

### 5.1. Distinguish Outbound Client Spans from the Receiving Service

A client span in `checkout-api` can measure the call to `inventory-api`. If the trace also includes a server span from `inventory-api`, evidence for the path and processing time on the receiving side is clearer. If only the client span exists, we know the caller waited or received an error calling the dependency, but not fully what happened inside the dependency.

Similarly, an SQL query span emitted by the application does not by itself prove the database process is instrumented. Read span kind, service/base service, and metadata instead of treating every row in a trace as an independent service with its own owner.

### 5.2. Read Timing Without Double-Counting

Spans are often nested. Constructed example for one request:

| Measured part | Illustrative duration | How to read |
| --- | --- | --- |
| Gateway entry span | 8,050 ms | Total handling interval at gateway |
| `checkout-api` entry span | 7,850 ms | Lies within gateway wait interval |
| Call from checkout to inventory | 7,700 ms | Part of checkout's time |
| Server span in `inventory-api` | 7,600 ms | Evidence the receiving service spent a long time |
| SQL client span in inventory | 7,400 ms | Part of inventory's time spent on database call |

Do not sum these durations to get total user time. They can overlap with one another. Also do not call 7,400 ms “database CPU time”; it is an interval measured on a client span, requiring deeper investigation to separate execution, waiting, networking, and other factors.

From this table we can state: `checkout-api` experienced latency along the stock-reservation call; `inventory-api` is a service showing high processing duration in the sample request. You can prioritize inspecting query activity in inventory, though it is not yet enough to claim the cause is a missing index, locking, or resource exhaustion.

### 5.3. Read Errors Layer by Layer

An HTTP 504 at the gateway only tells you one response along the ingress path; the downstream service may have returned an error, may still be running, or may have timed out at another boundary. When data is available, compare:

- Which span ended with an error and what message?
- Did parent spans wait for that call before finishing?
- Did the receiving service record the request and its own outcome?
- Were there retries causing one user action to generate multiple calls?
- Is the dependency error a system fault or an expected business response?

An out-of-stock case returning 409 by contract can be a valid business outcome, while a frontend bug failing to handle that response still leaves the user stuck. The service needing a behavior fix may differ from the one emitting the status code. Therefore, keep the user's expected outcome in mind throughout the investigation.

## 6. From a Sample Request to Service-Wide Scope

One trace confirms what happened to that request. To determine how widespread the issue is, open the relevant service and resource over the same time range, inspect requests, errors, and latency, and compare with an earlier period.

The Service Page summarizes service health, resources, dependencies, deployments, and related investigation areas. Use this as an evidence hub once a candidate service has been identified. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/).

For `checkout-api`, prioritize the actual resource serving `POST /orders`, not just aggregate charts across all endpoints. You can find related spans with an illustrative query:

```text
env:prod service:checkout-api resource_name:"POST /orders"
```

`resource_name` is a reserved attribute in Trace Explorer; other span attributes typically use the `@` prefix. Choose the resource value actually recorded in the data, as frameworks may name it differently from the example. [Trace Explorer Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

### 6.1. Avoid Being Masked by Aggregate Data

Suppose in the same window there are 10,000 requests across the entire service, but only 80 order-placement requests, of which 32 fail:

```text
Service-wide error rate: 32 / 10,000 = 0.32%
Order-placement error rate: 32 / 80 = 40%
```

Both numbers are accurate in the example. The service-wide number can mask a critical feature failing heavily. At the same time, 40% failed order-placement requests does not mean 40% of users were affected: a single user might retry multiple times.

When analyzing, specify whether the denominator is requests, sessions, observed users, or task attempts. Do not switch denominators between two charts and treat them as the same rate.

### 6.2. Compare Meaningful Slices

| Slice | Investigation question |
| --- | --- |
| Endpoint/resource | Only order placement or multiple features affected? |
| Backend version | Concentrated in a new deployment? |
| Region/zone | Only one zone or multiple? |
| Pod/host | Concentrated on a subset of instances? |
| Web version, browser, device | Tied to a frontend release or user environment? |
| Before vs during error window | Clear change right around the symptom time? |

Do not automatically carry a frontend version filter over to the backend. `shop-web` and `checkout-api` may have different release schedules. When switching products, keep time and environment, then confirm the target service/version from its own data.

APM trace metrics measure requests, errors, and latency using a calculation mechanism different from the set of spans retained for search. With OpenTelemetry, sampling upstream of metric generation can affect calculation scope. Therefore, do not use the count of found traces as a denominator representing all traffic without knowing the collection pipeline. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

## 7. Use Service Map to Expand in the Right Direction

Service Map displays services and dependency relationships observed from APM/RUM data. You can inspect a service to see upstream callers and downstream dependencies, then step along each dependency. The map also supports time ranges and environments. [Service Map](https://docs.datadoghq.com/tracing/services/services_map/).

In the example, start from `checkout-api` linked to the symptom, then check `inventory-api`. Do not find the brightest-colored node on the map and declare it the cause of the user report. Another node might have issues without being part of the order-placement request under review.

Two useful questions when expanding:

1. Which services call the same suspected dependency and show similar symptoms?
2. Is there a service on a related business path still operating normally to serve as a comparison group?

For example, both `checkout-api` and a cart-update flow call inventory. If both are slow on stock-reservation calls during the incident window, the scope may be broader than one checkout endpoint. If only checkout is slow while inventory calls from the other flow are normal, check differences in operation, payload, version, or data cohort.

An edge on the Service Map indicates an observed relationship; it does not prove every request from the caller uses that edge. When filters are active or instrumentation coverage is incomplete, the visible map does not replace a full architecture specification. Use it to choose the next check, then return to traces and metrics for the relevant scope.

## 8. Cross-Check Logs and Infrastructure Without Losing Context

Once you have a candidate service, look for supporting evidence in the same request or execution set. Logs can explain timeouts, retries, validation, or connection errors that a general span does not fully show.

Datadog supports logs–traces correlation via trace ID, span ID, along with `env`, `service`, and `version`. Values must be extracted into attributes through JSON or appropriate parsing. [Connect Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Prefer opening logs from a trace or span when correlation is present. If searching manually, start with service/env/time, then match trace ID or request ID. A “timeout” log near the error time belonging to a different request is only a hint.

Example of a record confirmed as related might read:

```text
service: inventory-api
env: prod
operation: reserve_stock
outcome: timeout
trace: same trace as the sample order-placement request
```

This is an evidence description, not a mandatory log schema or field names generated automatically by every app. Never manually inject a trace ID into an old log to make them look linked.

### 8.1. Keep Service Identity Consistent

Unified Service Tagging uses `env`, `service`, and `version` to connect and view data within the same scope. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

If traces use `inventory-api` while logs use an unrelated container name, investigators can miss data when switching products. When encountering gaps, check actual attributes before concluding logs do not exist.

Each service's version must still track that service's deployed release. Sharing the same tag key does not mean every service in a request must share the same version value.

### 8.2. Use Infrastructure Metrics as Supporting Evidence

Once the relevant instance or instance group is known, inspect signals aligned with the hypothesis: CPU, memory, restarts, network, connection pools, or queues that have telemetry. Pick the exact host/pod of the service in question over the same time window.

| Observation | Check suggested | What is not yet proven |
| --- | --- | --- |
| A pod restarted during the error window | Did the request route through that pod? | All users were impacted by that pod |
| CPU rose alongside latency | Which load or processing step increased? | CPU is the direct cause of all timeouts |
| Pool wait times high | Which operations require the pool? | Database is definitely out of resources |
| Multiple co-hosted services slowed down | Is there a shared resource contention? | Every service has its own code bug |

Do not start with every host in the system when a trace already points to a small subset. Likewise, do not dismiss a service just because CPU is low: I/O waits, locks, or dependencies can cause latency without high application CPU.

Traces and logs are sampled independently, so a log having a trace ID while the trace was not ingested or retained is an expected possibility. Note that limitation when reasoning rather than always assuming misconfiguration. [Note on Independent Sampling](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

## 9. When RUM Is Insufficient or the Session Cannot Be Found

A valid user report may still lack a corresponding session in the dataset being viewed. Instrumentation may be missing on that screen, wrong application selected, outside retention, or sampled/filtered out. Not finding a journey does not prove the user did not experience an error.

You can take alternative paths, with certainty explicitly noted:

| Available input | Approach |
| --- | --- |
| Application-issued request ID | Search logs/traces recording that ID, then cross-check endpoint and time |
| Timestamp and action URL | Inspect matching gateway and API resources in a narrow window |
| Synthetic test failing on the same journey | Use the test's request to identify candidate services; check real user data separately |
| Only a report “checkout is slow” | Start from the known flow entry point, inspect latency/errors by resource |
| Unknown backend entry point | Confirm routes/gateway or architecture map provided by the owning team |

A synthetic test reproducing an error strengthens evidence about the flow, but does not measure how many real users are affected. A passing test request also does not refute errors for user cohorts with different browsers, regions, or input data.

When you only have time and endpoint, reports should use accurate phrasing: “Within the same window, `POST /orders` on `checkout-api` saw increased errors; not yet directly linked to the reported session.” This is more useful and accurate than claiming you found the exact request without a linking ID.

If additional observation is needed, use a lab exercise or a controlled request to verify the correlation path. For actions with side effects like placing orders or payments, use appropriate test environments and test data; do not repeat production transactions just to capture a trace.

## 10. Conclude According to Evidence Level

After these steps, you may not yet know the root cause, yet still have enough information to select the service and team for next-step investigation. Record conclusions in distinct sections:

| Level | Example in the illustrative scenario |
| --- | --- |
| Direct observation | Order-placement RUM resource links to a trace with entry span `checkout-api` |
| Checked scope | Errors rose on order-placement resource, without similar rise on catalog-read endpoint |
| Observed dependency | Sample request calls `inventory-api`; inventory server span is prolonged |
| Priority hypothesis | Slowness in stock reservation may be causing checkout to wait and time out |
| Limitations | Internal slowness mechanism in inventory not yet confirmed; insufficient data to quantify users outside RUM sample |
| Next step | Investigate stock-reservation operation with corresponding traces, logs, and metrics |

### Example Handoff Note

```text
Symptom:
  Order placement waited long then prompted retry in shop-web, ~14:05–14:15 UTC+07.

Flow correlation evidence:
  View /checkout had POST /orders returning 504.
  Resource linked to checkout-api trace in env prod.

Affected services:
  checkout-api: order-placement requests show elevated latency and errors in selected scope.
  inventory-api: stock-reservation server span in sample trace shows high duration.

Current assessment:
  Prioritize investigating the stock-reservation path; not yet concluding the cause is in the database.

Evidence to attach in real work:
  RUM event/view link, sample trace, service/resource queries, and time window.

Missing pieces:
  Full user scope and internal cause of the stock-reservation operation.
```

Real IDs and links must be recorded when working on real data. Never fabricate values to make a record template look complete.

When identifying owners, use the service ownership metadata maintained by your organization. The team spotting the symptom on the frontend is not by default responsible for every downstream fault; the dependency owner also needs a concrete chain of evidence rather than just a screenshot of a slow chart.

## 11. Exercise: Three Similar Symptoms, Three Investigation Paths

In a practice environment with a frontend and at least one instrumented API, prepare three separate scenarios. Keep data, environment, and actions controlled to focus on following the evidence.

| Scenario | External symptom | Evidence to find | Appropriate initial conclusion |
| --- | --- | --- | --- |
| A: Script error before request | Button clicked but never completes | JavaScript error, no matching business request in inspected timeline | Prioritize frontend and relevant version |
| B: Slow dependency | Long wait then retry message | Slow resource, trace through entry service and dependency, corresponding wait | Entry service affected; dependency needs further investigation |
| C: 2xx response but UI fails to process data | UI remains stuck | Request completed, client-side result handling error or unmet business outcome | Cannot conclude API succeeded in business terms from status alone |

For each scenario:

1. Record the symptom in user terms and the time window.
2. Find a specific journey or request.
3. Document the correlation path from RUM to backend if available.
4. Identify the affected service and evidence level.
5. Inspect a set of similar requests alongside a normal comparison group.
6. Write a short conclusion with hypothesis, limitations, and next step.

Try adding a variant where the sample trace is not retained. Learners must switch to logs/request IDs or scoped service checks while lowering certainty on direct linkage. The goal is not always finding a single root cause, but picking the right investigation path and clearly stating what the data supports.

## 12. Exit Criteria for Service Identification

You can move to deep investigation once you have captured these outputs:

- Symptom described in terms of user action and actual result.
- Time, timezone, application/env, and initial scope clarified.
- Sample evidence found, or reason why it could not be directly linked to the report documented.
- Involved service/resource identified from data or a reliable routing source.
- Error scope checked on an appropriate slice, with clear denominator and comparison group.
- Affected service distinguished from suspected origin.
- Links, queries, owners to coordinate with, and next investigation questions recorded.

A solid investigation path preserves the link between user experience and technical executions. When moving from RUM to APM, logs, or metrics, the investigator always knows whether they are following the same evidence, expanding scope, or testing a new hypothesis.
