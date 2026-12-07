# Observing from Infrastructure to Services and User Experience

A server with plenty of free CPU does not guarantee customers can log in. An API returning HTTP 200 also does not guarantee the interface rendered the right result. Conversely, high CPU can simply be the normal consequence of a successful sales campaign.

To operate a system based on data, observability layers must be connected: running resources, processing services, related dependencies, and the outcome users actually receive. Datadog provides capabilities to collect and analyze data across multiple layers. In this module, the focus is on combining metrics, logs, APM traces, dashboards, and alerts, while keeping tag context consistent and controlling collection costs.

This lesson uses the order creation journey as an example to answer an overarching question: **From an abnormal symptom in one layer, how do you find the right data in the next layer?**

## 1. Learning objectives

After this lesson, you can:

- Distinguish resource status, service health, and user experience.
- Map a user journey across the relevant components.
- Select appropriate signals for each observability layer.
- Explain why one healthy layer is insufficient to conclude the whole journey is healthy.
- Correlate data by service, environment, version, and time.
- Identify instrumentation gaps and prioritize collection by investigative value.

You do not need to deploy a complete collection system yet. Basic knowledge of HTTP, backends, and databases is enough for the thought exercises in this lesson.

## 2. Three connected perspectives that do not replace each other

### Infrastructure: does the system have the resources and platform to run?

The infrastructure perspective covers servers, containers, networks, disks, and related platform resources. It helps detect limits or abnormal states such as memory exhaustion, near-full disks, container restarts, or resource contention.

Infrastructure signals generally answer "under what conditions is the component running?". They do not fully describe the functionality users are consuming.

### Services: how is work being processed?

The service perspective focuses on requests, operations, queues, errors, processing durations, and dependency calls. One service may run across many instances; one instance may also handle multiple types of work.

For example, the same backend fleet might serve product-read APIs very quickly while serving order-creation APIs very slowly. A fleet-wide average easily hides this difference.

### User experience: what is the actual outcome received?

The user experience perspective cares about task completion, wait times, and errors encountered by users. Data may come from client-side applications, active checks, or properly designed outcome events.

A page that loads HTML successfully yet fails in JavaScript so the checkout button does not work is still a failed experience. A successful backend request confirms only one part of the journey.

| Perspective | Typical questions | Example signals | What cannot be concluded from that layer alone |
| --- | --- | --- | --- |
| Infrastructure | Are resources under pressure? | CPU, memory, I/O, container status | Whether users can complete their tasks |
| Services | How are requests or jobs being processed? | Throughput, errors, latency, spans, queue depth | Total wait time and frontend errors |
| Experience | Are users achieving the desired outcome? | Frontend errors, interaction time, task outcome | Specific infrastructure component causing the issue |

## 3. Start with a concrete journey

"Observe the entire system" is too broad a goal for initial design. Pick a meaningful journey, such as a user placing an order.

```mermaid
flowchart LR
    U[User] --> F[Browser or app]
    F --> E[CDN / gateway]
    E --> O[order-api]
    O --> D[(Database)]
    O --> P[Payment service]
    O --> Q[Queue]
    Q --> W[Downstream worker]
```

Then clarify the desired outcomes:

- Users see the order creation result within an acceptable time.
- Orders are recorded exactly once per business design.
- If background processing exists, final completion status is updated accurately.
- When failures occur, the system returns appropriate feedback without leaving data in an ambiguous state.

The map should cover both synchronous and asynchronous processing. If the API only enqueues work onto a queue, API response time does not represent job completion time.

### Three success milestones can differ

```text
Milestone A: The API accepts the request.
Milestone B: The business job completes.
Milestone C: The user sees the right result on the interface.
```

For example, HTTP 202 may indicate only that the request was accepted for later processing. If dashboards track only Milestone A, the system can still appear healthy while the queue backs up and Milestone B drags on. If the interface fails to update the result, Milestone C can fail even though Milestone B succeeded.

Define these milestones clearly before selecting metrics or setting alerts.

## 4. Observing the infrastructure layer

Datadog can receive infrastructure data through the Agent and integrations suited to the environment. Specific collection methods depend on the deployment platform; not every metric is available immediately upon connecting a source.

### Select signals by limit type

| Resource or component | Signals to inspect | Investigative questions |
| --- | --- | --- |
| CPU | Usage level, CPU throttling signs where measurable by the environment | Is work starved of processing time? |
| Memory | Usage level, limits, out-of-memory errors, restarts | Is the app under pressure or being killed due to memory? |
| Disk and I/O | Free capacity, I/O latency, read/write activity | Is work waiting on storage? |
| Network | Traffic, errors, or collectible connection-drop indicators | Is there an issue along the communication path? |
| Container or process | Running state, restart count, ready instance count | Has serving capacity changed? |

These are question groups, not a mandatory checklist for every system. A service on a managed platform may lack access to all underlying host metrics. In that case, use the data the platform exposes and understand the visibility boundaries.

### Do not look only at fleet-wide averages

Suppose nine instances operate normally and one instance has memory near its limit. An average chart may look unremarkable, while users routed to that instance experience errors.

When a service exhibits abnormal behavior, slicing by instance, node, region, or an appropriate deployment dimension may be necessary. However, instance and pod names frequently change. Service health must be tracked at a more stable level, then infrastructure entities are used for detailed investigation.

### High resources must be read alongside service outcomes

High CPU during rising throughput, steady latency, and zero errors means something different from high CPU accompanied by rising latency and processing falling behind. Conversely, low CPU does not rule out waiting on networks, locks, or connections.

Infrastructure signals should be cross-checked against throughput, latency, and errors rather than used in isolation to judge impact.

## 5. Observing the service and dependency layer

At the service layer, the first questions are usually:

- How much work is entering and how much work is completing?
- How long does processing take?
- How much work fails according to the agreed definition?
- Which operation concentrates the time or errors?

### Slice by meaningful operations

Two routes in the same service can have distinct characteristics. A search API may call a search engine; an order-creation API may write to a database and call payments. Viewing only overall service latency can blur the two groups together.

Route names should represent a stable operation pattern, such as `/orders/{id}`, rather than creating a separate metric dimension for every URL containing an order ID. Specific normalization depends on instrumentation and collected data.

### Use APM traces to inspect instrumented operations

A trace can show a request moving from gateway to `order-api`, then calling the database and payment service. Spans represent instrumented operations with durations and relevant attributes.

```text
POST /orders
└─ order-api
   ├─ read cart state
   ├─ call payment service
   └─ write order
```

If the payment call segment is prolonged, that is where to inspect next. Cross-check against payment service data and communication conditions; do not immediately conclude the payment software itself is the cause.

Traces can also have gaps if instrumentation is missing or context was not propagated. A call absent from a trace does not prove it did not happen.

### Use logs to add event details

Traces show operation structure; logs can add error types, business state, or why a particular processing branch was chosen.

Illustrative example:

```json
{
  "timestamp": "2026-02-10T08:15:12Z",
  "env": "production",
  "service": "order-api",
  "version": "2.4.0",
  "level": "warn",
  "message": "Payment response exceeded the expected wait time",
  "dependency": "payment-api",
  "operation": "create_order"
}
```

This record shows the application logged a wait condition during the order-creation operation. It does not by itself tell whether the customer saw an error or whether the system retried successfully afterward. Read alongside request outcomes and business state.

### Do not overlook queues and background processing

If the API pushes work onto a queue, observe ingress rate, processing rate, pending job count, job age, and final outcomes to the extent measurable by the system.

A queue with few pending jobs is not necessarily healthy if workers have stopped receiving upstream input altogether. Similarly, a growing job count can be a normal short burst of load or a sign that workers cannot keep up. Read alongside real throughput and wait times.

## 6. Observing user experience

From the user's perspective, wait time can include many parts outside backend processing time:

```text
User action
→ client-side app processing
→ name resolution and connection setup when needed
→ request transmission
→ server-side component processing
→ response transmission
→ result processing and rendering
```

Segments can overlap or occur multiple times depending on the application. Do not arbitrarily sum numbers from different tools to infer a total duration if they measure different intervals.

### Data from real users

Real User Monitoring, commonly called RUM, collects data from actual activity on client-side applications when properly integrated. In Datadog, this capability group can support observing client-side performance and errors.

Example questions:

- Do users in a region experience slower load or interaction times?
- Does a new frontend version introduce more JavaScript errors?
- Which tasks are frequently abandoned before completion?

Collected data depends on the SDK, configuration, platform, sampling, necessary consent, and real client conditions. The observed dataset should not automatically be treated as fully representative of every user.

### Active checks

Synthetic monitoring runs predefined checks, such as calling an endpoint or simulating a journey under defined conditions.

It is useful for periodic checks from selected observation points, even when real user traffic is low. However, a passing script does not prove every browser, network, and account state has a good experience.

| Experience data source | Core value | Limits to keep in mind |
| --- | --- | --- |
| Real users | Reflects activity from collected sessions | Depends on coverage and data quality |
| Active checks | Reproducible scenarios under defined conditions | Tests only the designed scenarios and conditions |
| Backend metrics | Shows service-side processing | Does not fully cover client-side errors and timing |
| Business outcome events | Confirms milestones such as completed orders | Must define milestones properly and design reliable recording |

### Technical success vs. business success

A request returning HTTP 200 may contain the result "unable to create order." Conversely, a user might close the page right after the backend already created the order. Therefore, separate transport outcome, processing outcome, and user-observed outcome.

When constructing a success rate, explicitly document numerator and denominator. For example, "completed order creations divided by valid starts" differs from "HTTP 2xx count divided by total requests." The two ratios serve two different questions.

## 7. Connecting layers with shared context

A journey traversing multiple technologies needs attributes consistent enough to pivot across views.

### Stable context

Commonly useful attributes include:

```text
env:production
service:order-api
version:2.4.0
team:commerce
region:ap-southeast-1
```

The `env`, `service`, and `version` tag set helps identify environment, service, and version when attached consistently at relevant sources. Different services can have different versions. A frontend version `web-8.2` does not need to match a backend version `2.4.0`; what matters is knowing which component and release each value belongs to.

### Per-execution context

Request IDs or trace context can assist in linking events from the same execution. Automatic correlation depends on instrumentation, compatible formats, and collection policies.

For asynchronous tasks, design context propagation or use appropriate reference IDs. Do not assume an HTTP trace will automatically span work processed minutes later via a queue.

### Time context

When switching between sources, keep time ranges and time zones aligned. Also keep in mind that data may arrive late or source timestamps may be skewed.

A frontend event at 08:15 UTC should not be compared against backend logs in another local offset without explicit conversion. When sharing investigations, recording absolute time ranges helps others reproduce the view better.

### Topology context

Where a service runs and what it depends on can change with deployments or autoscaling. Dependency maps must be read in light of observed data and the relevant time range. A missing edge can result from missing data, not necessarily the absence of a dependency.

## 8. Two scenarios showing why multiple layers are needed

### Scenario A: infrastructure looks normal, yet users cannot create orders

After a frontend deployment, backend CPU, memory, and latency show no significant change. Yet order-creation request counts drop. Users report clicking the button and seeing no response.

A reasonable investigation flow:

1. Identify the frontend version, environment, and when reports began.
2. Check client-side error data and related actions if collected.
3. Compare task start counts against requests actually reaching the backend.
4. Check differences across client versions or environment cohorts with reliable data.
5. Verify after action that users can submit requests and complete tasks again.

Suppose a JavaScript error is found occurring before the request is sent. Then normal backend metrics make sense: requests never reached the backend. Alerts relying solely on backend error rates would struggle to detect this case.

Also check whether client-side collection itself failed. Absence of action events is insufficient to conclude no users are taking action.

### Scenario B: partial infrastructure issue degrades experience for a subset of requests

One node shows signs of slow I/O. Several service instances running on that node experience higher latency, while the cluster-wide average rises only slightly.

Investigation flow:

1. Determine the latency increase by service, route, and instance group.
2. Correlate slow instances with the shared node or resource during the incident window.
3. Cross-check traces, logs, and relevant I/O indicators.
4. Check user impact to determine handling priority.
5. After taking action per procedure, monitor both resources and service outcomes.

Time coincidence between slow I/O and higher latency is a clue. More evidence is needed to rule out alternative explanations such as heavier requests landing only on that group.

Both scenarios show that an investigation can start at any layer. The value lies in moving across layers while preserving scope and separating observations from hypotheses.

## 9. Designing dashboards from journeys to components

An operational dashboard should help viewers answer in order:

1. Are users experiencing impact?
2. Which service or operation shows abnormal signs?
3. What state are related dependencies and resources in?
4. Are there deployment or configuration changes to inspect?

Content can be organized as follows:

| Information group | Examples | Purpose |
| --- | --- | --- |
| Journey outcomes | Task completion rate, wait time for outcome | Determine impact |
| Services | Throughput, errors, latency by operation | Narrow scope |
| Dependencies | Call duration, errors, queues, pools | Check slowness or failure mechanisms |
| Infrastructure | Resources, restarts, serving capacity | Spot limits or abnormal states |
| Changes | Deployment markers, versions | Formulate change-related hypotheses |

Charts placed side by side need matching time scopes and filters. A production chart next to an all-environments chart can create an illusion of correlation even though they measure different activity sets.

You do not have to cram every detail onto one screen. Overview dashboards should orient responders; detailed data serves testing concrete hypotheses.

## 10. Alerts should reflect impact and actionability

Complementary alert groups can be designed:

- Outcome or experience alerts: failed tasks, sustained high latency.
- Component risk alerts: resources near limits or building queue backlogs.
- Observability quality alerts: critical sources stop sending data under defined conditions.

Thresholds, evaluation windows, and priorities must tie to service objectives. A scheduled batch system should not be interpreted like an API with continuous traffic.

Notifications must clearly state environment, service, expected impact, owning team, and initial check steps. If a resource alert has not yet demonstrated user impact, describe it as a risk to inspect rather than asserting a user-facing incident has occurred.

## 11. Choosing observability depth by value and cost

Multi-layer observability does not mean collecting all data at maximum granularity. A sensible prioritization order is:

1. Pick critical journeys and define outcomes to protect.
2. Have signals detecting degradation at the journey or service level.
3. Instrument key boundaries and operations for investigation.
4. Add structured logs for states difficult to explain with numbers alone.
5. Assess gaps through a simulated investigation drill.

Choices like sampling, log level, retention, and metric dimensionality determine what data remains available when incidents occur. Understand trade-offs before making changes.

Do not use per-user or per-transaction identifiers as tags on every metric. Dimensions with massive value counts can sharply expand combinations. For identifiers supporting detailed investigations, pick appropriate storage, restrict access, and avoid unnecessary sensitive data.

User-side data also must be designed in accordance with privacy requirements and organizational policies. Do not ship passwords, tokens, sensitive form contents, or personal data simply because they might be handy for debugging.

## 12. Exercise: map observability for a user journey

Choose one of these journeys: login, product search, order creation, or receiving a confirmation email.

Fill out the table below:

| Item | Your answer |
| --- | --- |
| User task | What is the user trying to accomplish? |
| Success milestones | How are acceptance, completed processing, and displayed result distinguished? |
| Traversed components | Which frontend, gateway, services, datastores, queues, and dependencies are involved? |
| Experience signals | Which data shows whether the task succeeded or was slow? |
| Service signals | Which metrics, logs, and spans assist investigation? |
| Infrastructure signals | Which resources or platforms need cross-checking? |
| Shared context | Which tags and timestamps must align? |
| Gaps | Are any parts uninstrumented or missing data? |
| Cost and data safety | What gets sampled/filtered, how long is it kept, and what sensitive info must be excluded? |

Then describe two scenarios:

- One case where resources look normal yet the journey fails.
- One case where resources show abnormal signs and user impact must be checked.

A satisfactory response gives each scenario a starting point, the next data to inspect, and recovery confirmation criteria. Avoid merely listing tool names without stating the questions they help answer.

## 13. Self-check

1. Why is HTTP 200 insufficient to confirm a user journey succeeded?
2. When requests never reach the backend, what perspectives are needed beyond backend APM?
3. Why must both acceptance time and completion time be tracked for work passing through a queue?
4. When one instance is slow while the service-wide average looks nearly normal, how should grouping be adjusted?
5. What prerequisites are needed to connect data across frontend, backend, and background processing?
6. Why does a dependency map missing an edge not prove components do not communicate?
7. How do you choose useful telemetry while keeping cost and sensitive data under control?

Answer using a concrete journey. State clearly what each signal proves, what it does not prove, and which layer's data should be checked next.
