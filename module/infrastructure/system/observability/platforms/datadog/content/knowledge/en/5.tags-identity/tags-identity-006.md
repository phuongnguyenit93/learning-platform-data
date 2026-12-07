# Identifying Service, Resource, Operation, and Deployment Version

An order-creation request may pass through an API, a data validation step, a payment call, and a database query. If every span is named "request", it is hard to tell which work is being measured. If each request creates a new service name based on the order ID, data becomes fragmented and difficult to use.

In Datadog APM, four dimensions must be distinguished: **service** identifies the service, **operation** describes the span's operation type, **resource** identifies the specific work or target operation at an appropriate level, and **version** identifies the version of the service emitting the data.

This lesson helps you build stable identification to connect metrics, logs, and traces, compare deployments, and investigate errors or latency. Exact operation and resource names depend on instrumentation; the values in this lesson are semantic examples, not a list of default names across all Datadog libraries.

## 1. Learning objectives

After this lesson, you can:

- Answer four distinct questions using service, operation, resource, and version.
- Choose a service name that stays stable across instances and deployments.
- Normalize resource to preserve meaning while avoiding per-request identifiers.
- Distinguish operation name from resource name and trace ID.
- Compare two versions over the same work scope.
- Identify the impact of renaming on dashboards, alerts, and historical data.

You should understand that a trace consists of multiple spans and that a request can cross multiple services. You do not need to modify production instrumentation to complete the exercise.

## 2. Four questions, four identification dimensions

| Dimension | Key question | Example | What not to use instead |
| --- | --- | --- | --- |
| Service | Which service is responsible for this operation? | `checkout-api` | Pod name or request ID |
| Operation | What type of operation is this per instrumentation? | `http.server.request`, `order.step` | Each full URL containing a transaction ID |
| Resource | Which logical work or target is the span handling? | `POST /orders`, `validate-order` | Per-customer unique identifier |
| Version | Which code or artifact of the service is running? | `2.4.0`, `git-a1b2c3d` | Creation timestamp of each request |

A span can be interpreted as follows:

```text
service:   checkout-api
operation: http.server.request
resource:  POST /orders
env:       production
version:   2.4.0
```

Corresponding reading: the checkout service version 2.4.0 in production is performing a server-side HTTP operation for the order-creation action.

Field names exposed in the API, SDK, and UI may vary. Operation typically relates to the span name; resource is a separate dimension. When switching between tools or tracing models, compare semantics rather than matching field names alone.

### "Resource" in APM differs from cloud resources in general

A virtual machine or bucket can also be called a resource in an infrastructure context. In this lesson, resource refers to the logical work or target name of a span in APM. It is not automatically the ID of a cloud resource.

## 3. Service: stable identity of a service

Service should help operators understand which component provides a capability or processes work. A useful service name usually stays stable across pod replacements, instance scaling, or new version deployments.

```text
Stable names:
checkout-api
checkout-worker
payment-api

Names prone to fragmentation:
checkout-pod-7f89c
checkout-2.4.0-instance-12
checkout-request-482791
```

Pods and instances can still be observed through separate metadata. You do not need to embed those identifiers into the service name to identify where it runs.

### Choosing service boundaries

Service names should reflect meaningful operational boundaries. Questions to help decide:

- Does the component have its own deployment lifecycle?
- Is there a clear owning team and service contract?
- Does its health need to be monitored separately?
- Can it have separate errors or latency that require investigation?

An API and a worker can be separated into two services if they have distinct roles and operations. A monolith does not necessarily have to turn every endpoint into a service; endpoints can be distinguished by resource.

Shared libraries also do not automatically become a service just because they appear in many stack traces. Dependency instrumentation may have its own span or service naming rules; read the model in use.

### Same service across multiple environments

A common way to organize is to keep the service name stable and distinguish environments via `env`:

```text
service:checkout-api env:staging
service:checkout-api env:production
```

This expresses the same logical identity across different environments. If an organization follows another convention, apply it consistently and know how to query it.

The same service name across two organizations does not create a shared dataset. Organization and site remain scopes to confirm before investigating.

## 4. Operation: span operation type

Operation describes the type of work the span represents according to instrumentation. It is usually broader than resource.

Semantic examples:

| Illustrative operation | Resources distinguishable inside |
| --- | --- |
| `http.server.request` | `GET /products`, `POST /orders` |
| `http.client.request` | Outbound calls normalized per supported mechanism |
| `db.query` | Normalized query patterns or query groups |
| `queue.consume` | Job or channel matching instrumentation |
| `order.step` | `validate-order`, `reserve-stock` |

These names do not have to match what your library emits. A servlet instrumentation may use a different name from another HTTP server instrumentation. What matters is understanding which span category operation represents.

### Operation is not a unique endpoint name

If all server-side HTTP requests share the same operation, resource can still distinguish individual routes. That lets you view the overall HTTP server or drill down into a specific piece of work.

Conversely, creating a new operation for every user ID or every request destroys stability. Those details belong in properly governed event data, not in an unbounded catalog of operations.

### Instrumentation can change naming

Upgrading a tracer, switching frameworks, or changing naming models can alter how operation is displayed. Before comparing data across such a change, verify whether span names and scopes remain equivalent.

A traffic drop graph on an old operation may result from a rename or instrumentation change rather than an actual drop in application traffic.

## 5. Resource: specific work at an aggregatable level

Resource helps answer "within this operation type, which work is failing or slow?". For HTTP, resource typically relates to the method and route normalized by instrumentation.

| Raw observed value | Desired logical resource | Reason |
| --- | --- | --- |
| `GET /orders/482791` | `GET /orders/{order_id}` | Group the same operation type |
| `GET /orders/913002` | `GET /orders/{order_id}` | Avoid splitting by individual order |
| `POST /orders` | `POST /orders` | Distinguish order creation from order reads |
| An email-sending task per transaction | `send-confirmation` | Track a stable job type |

The `{order_id}` form illustrates a route template. Actual instrumentation may use a different normalization syntax.

### Resource must preserve meaningful differences

Normalization does not mean collapsing everything into one name. If `POST /orders` and `GET /orders/{id}` behave differently, keeping them distinct helps accurately analyze errors and latency.

For background processing, resource can describe the job type. For database queries, normalization mechanisms can represent query templates rather than per-call literals. Inspect live data and the privacy protections of the mechanism in use.

### Avoid putting sensitive data into names

Do not use tokens, emails, card numbers, or sensitive query content as resource. Full URLs with query strings can contain unauthorized information.

Do not assume that because a library has a normalization feature, all sensitive data has been stripped. Inspect representative samples and processing rules before expanding collection.

### Resource is not a trace ID

Many requests share the same resource. Each trace has an ID to identify a single execution; spans also have their own IDs and parent-child relationships.

```text
Resource:
Groups work to compare multiple executions.

Trace ID:
Identifies a specific trace.

Span ID:
Identifies a specific operation within a trace.
```

Putting a trace ID into resource destroys the ability to aggregate by work type and causes name counts to grow very rapidly.

## 6. Version: identity of the running artifact

Version links data to a release or deployment artifact. The value should be stable for the same artifact and clear enough to trace back to the build source.

Examples:

```text
version:2.4.0
version:git-a1b2c3d
version:release-2026-02-10-01
```

An organization can pick an appropriate convention, but must know whether the same value truly represents the same code and artifact configuration. If an image tag is reused for different contents, looking at that tag alone may be insufficient to identify what is running.

### Version differs from deployment instance

One version can run on many pods. A deployment rollout can create many instances of the same artifact. Do not put pod names into version to distinguish instances.

If a specific rollout needs to be tracked separately, use properly governed deployment metadata. Separate that information from the code version to avoid merging two meanings into one key.

### Version must belong to the right service

A trace can pass through `checkout-api` version 2.4.0 and `payment-api` version 7.1.0. Do not propagate checkout's version into payment's version just because both spans belong to the same trace.

Semantic span examples:

| Service | Version | Illustrative operation | Illustrative resource |
| --- | --- | --- | --- |
| `checkout-api` | `2.4.0` | `http.server.request` | `POST /orders` |
| `checkout-api` | `2.4.0` | `order.step` | `validate-order` |
| `payment-api` | `7.1.0` | `http.server.request` | `POST /charges` |

Exact span representation depends on instrumentation. The table emphasizes that version is an attribute of the emitting service, not a global value across every component in a trace.

## 7. Configuring consistent identity sources

The `env`, `service`, and `version` set forms a core foundation of unified service tagging in Datadog. For an application with a supported tracer or SDK, an example process configuration is:

```text
DD_ENV=production
DD_SERVICE=checkout-api
DD_VERSION=2.4.0
```

Variables must be supplied to the exact process. An application in a container needs the environment of that container; editing variables in a host terminal does not modify an already-running JVM.

Operation and resource names are usually determined by instrumentation from span type, route, library, or supported configuration. When customization is needed, use the exact tracer and framework mechanisms; do not apply one variable name or custom API across every language.

### One deployment source, multiple receivers

Service and version values may need to appear in:

- Application tracer or SDK configuration.
- Container or pod metadata via supported mechanisms.
- Logs or log source configuration.
- Application metrics when appropriate.
- Deployment records for timeline correlation.

Emit those values from a shared deployment source instead of typing them manually in each place. Also check tags on each data type; do not assume metadata at one layer covers every signal automatically.

### Logs with the same service do not automatically correlate per request

Matching service, env, and version narrows down the dataset. To jump from a log to the exact request trace, compatible trace context or IDs and retained trace data are also required.

Do not replace trace ID with service name or resource name. They operate at different identification levels.

## 8. One trace, multiple aggregation angles

Suppose a user calls `POST /orders`:

```text
Trace of an order creation
└─ checkout-api: POST /orders
   ├─ checkout-api: validate-order
   ├─ checkout-api: reserve-stock
   └─ payment-api: POST /charges
```

You can ask different questions:

| Group by | Question |
| --- | --- |
| Service | Which service shows errors or slowness? |
| Resource within service | Which work inside checkout is having issues? |
| Operation | Which span category is being analyzed? |
| Version | Does behavior differ across running releases? |
| Trace ID | Where did one specific execution go? |

Be aware of which set of spans is being counted. One request can produce multiple spans in the same service. Counting all spans and calling that incoming request count can double-count work operationally.

Similarly, do not sum all span durations to infer user wait time. Spans can be nested or run in parallel.

## 9. Comparing two versions meaningfully

Suppose after rollout, version 2.4.0 has a higher P95 than version 2.3.0. Before concluding the new version is slower due to new code, check whether the groups are comparable.

Keep explicit:

```text
Organization / site:
Environment:
Service:
Resource or work set:
Operation or span type:
Time range:
Traffic and deployment conditions:
Error and latency calculation method:
Data source used for comparison:
```

### Traffic differences can skew conclusions

If the canary receives a heavier set of requests, higher P95 may reflect workload differences. If one version has very few requests, error rates can fluctuate sharply from just a small number of events.

Inspect both counts and rates, split by appropriate resources, and cross-check deployment conditions. Do not average P95s and call that the service-wide P95.

### Sampled traces and aggregated statistics have different scopes

Retained traces are samples for investigation. Do not assume counting visible traces equals total service requests. Sampling and data policies can affect the observed set.

When using APM metrics or statistics, know how and over what scope they are generated and aggregated. When opening a trace, use it to understand specific mechanics and compare against aggregated data.

### Deployments coinciding in time are leads

Deployment markers help form hypotheses. They do not prove causation on their own. Cross-check resources, versions, dependencies, and concurrent changes.

If a rollback brings recovery, that adds evidence of mitigation effectiveness and association with the change. Detailed root cause may still require further analysis.

## 10. Cardinality and catalog stability

Service and operation generally need relatively stable value sets. Resource needs enough granularity to distinguish work while avoiding generating a value per entity or request. Version changes with releases, so it also needs conventions and an understanding of how it is used per data type.

| Dimension | Helpful design | Problematic design |
| --- | --- | --- |
| Service | One name for one logical service | One name per pod or per release |
| Operation | One operation type per instrumentation | One name per user |
| Resource | Route template or job type | URL containing transaction IDs and sensitive queries |
| Version | Traceable artifact identifier | Value changing on every call |

Cost impact depends on products and data. Do not apply a single formula across all APM, logs, and custom metrics. Still, an uncontrolled growing catalog usually makes searching, grouping, and operating harder.

In particular, if putting these dimensions into custom metrics, evaluate actual combination counts and query needs. An attribute being useful in traces does not mean it should be a tag on every metric.

## 11. Renaming is a data change

Renaming `checkout` to `checkout-api` can be a sound decision, but you must evaluate what depends on the old name:

- Dashboards and filters.
- Monitors and notifications.
- Incident runbooks.
- Automation or API queries.
- Links with logs, metrics, and deployment records.

Already-sent data typically retains the old identity per processing and retention scope. Do not assume editing configuration rewrites all history.

### Rename plan

1. Define the canonical name and reason for the change.
2. Inventory where the old name is emitted and queried.
3. Prepare how to view the transition period and update dependencies.
4. Roll out to the exact data sources.
5. Verify new data and alerts operate under the new name.
6. Record the cutover timestamp to explain historical charts.

Do not attach two conflicting service or env values hoping everything picks the right one automatically. Combination or precedence depends on the pipeline; a clear transition design is required.

Renaming operation and resource can also split comparison series. If changing instrumentation, check equivalence before and after the change.

## 12. Scenario: version put into service name

An application deploys as follows:

```text
Old release: service=checkout-2.3.0
New release: service=checkout-2.4.0
```

After every release, a new service appears. Dashboards selecting the old name stop seeing new traffic; monitors may alert on missing data; comparing runs requires stitching multiple services with custom rules.

An easier-to-operate design for this need:

```text
service=checkout-api
version=2.3.0
```

And:

```text
service=checkout-api
version=2.4.0
```

Keep `env` separate to distinguish environments. During transition, update queries depending on service name and record the rename timestamp.

Do not fix only the tracer while ignoring application logs or metrics. Those signals must also be reconciled so the same service does not carry two identities after deployment.

## 13. Scenario: every order creates a resource

An application records resource using actual URLs:

```text
GET /orders/100001
GET /orders/100002
GET /orders/100003
```

Operators want to know if reading orders is slow, yet data is split by individual order ID. If query strings contain sensitive information, resource names can also pose a data risk.

The design should aim for a stable pattern, for example:

```text
GET /orders/{order_id}
```

Order IDs should only be placed in detailed data when needed, permitted, and properly protected. Do not turn order IDs into metric tags to compensate for normalizing resource.

After the change, send a few lab requests with different IDs and verify they group under the intended pattern. Also confirm routes with distinct meanings remain separated.

## 14. Identification convention template

```text
Service:
- Functional scope and owner:
- Canonical name:
- How environments are distinguished:

Operation:
- Instrumentation source:
- Span types to track:
- Which names are decided by the library:

Resource:
- Normalization rules for HTTP / job / operation:
- Dynamic values that must be stripped:
- Sensitive information that must not be sent:

Version:
- Build or artifact source:
- How to trace from version back to the running build:
- How the same value is delivered to tracer, logs, and metadata:

Verification:
- Sample data:
- Dependent dashboards and monitors:
- Effective or rename timestamp:
```

This template is not a Datadog configuration. It aligns development and operations teams on a shared understanding before implementation.

## 15. Thinking practice exercise

A trace has the following spans:

```text
service=orders-pod-abc, version=unknown,
operation=GET /orders/123, resource=request-991

service=payment-api, version=2.4.0,
operation=http.server.request, resource=POST /charges
```

In reality, orders is running version 2.4.0 while payment is running version 7.1.0. Orders' version was mistakenly copied onto payment.

Propose:

1. A stable service name for the orders application.
2. How to distinguish operation and resource for the order-read action.
3. Where to store an execution identifier if individual investigation is genuinely needed.
4. The right version for each service and its source of supply.
5. The context set to hold constant when comparing the new build against the old build.
6. Which dashboards or monitors to inspect when renaming.
7. A small test to confirm resource no longer changes per order ID.

The exercise is complete when pod is separated from service, resource follows a work pattern, version matches each service, and per-request IDs are not turned into operation catalogs.

## 16. Self-check

1. What four questions do service, operation, resource, and version answer?
2. Why should service not change names per pod or per release?
3. Must operation names be identical across all instrumentations?
4. How do resource templates help analysis and data control?
5. How does trace ID differ from resource in identification level?
6. Why must one service's version not be applied to every span in a distributed trace?
7. What conditions must be kept constant when comparing latency between two versions?
8. How can renaming affect historical data and alerts?
9. Why is an attribute useful in traces not necessarily suitable as a tag for every metric?

Answer using a concrete request journey. Clear identification preserves accurate meaning in Datadog data across environments, instances, and deployments.