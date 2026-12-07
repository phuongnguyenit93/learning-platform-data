# Normalizing Resource Names and Avoiding High-Cardinality URLs

An order-reading API receives requests for `/orders/100001`, `/orders/100002`, and `/orders/100003`. If every path becomes its own resource, the list of operations in APM grows with the number of orders. Operators want to know where order reads are slow, yet the data is fragmented into huge numbers of sparse groups.

Resource normalization preserves the name of the **type of work** rather than the identity of each execution. For HTTP servers, the route template paired with the method is usually an appropriate semantic source when supported by the framework and tracer. Example: `GET /orders/{order_id}`.

This lesson focuses on how to choose, implement, and verify rules. Default names, route extraction capabilities, and resource override mechanisms depend on language, framework, and Datadog tracer version; there is no single configuration variable shared across all applications.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish resource name, raw URL, operation, and trace ID.
- Explain the impact of IDs and query strings on cardinality.
- Select route templates without collapsing semantically distinct operations.
- Handle unmatched requests, 404s, and single-endpoint APIs.
- Place rules where route semantics are known and check span update ordering.
- Evaluate HTTP server and HTTP client resources separately.
- Verify group counts, request counts, sensitive attributes, and downstream impact after changes.

You should know that a service has many resources and a request has many spans. This lesson does not require changing resources on a production service.

## 2. Resource Describes the Work, Not the Individual Request

An HTTP span can be described along these dimensions:

```text
service:   order-api
operation: HTTP server operation per instrumentation
resource:  GET /orders/{order_id}
env:       production
version:   2.4.0
```

| Concept | Question | Example |
| --- | --- | --- |
| Service | Which component executes? | `order-api` |
| Operation | Which kind of span is being measured? | HTTP server per integration name |
| Resource | Which specific logical unit of work? | `GET /orders/{order_id}` |
| Trace ID | Which execution instance? | ID of a single trace |
| Raw URL or path | What was the actual request address? | `/orders/100001` and related parts |

Operation and resource may be set by instrumentation under their own conventions. You do not need to force every framework to emit identical operation names to understand this distinction.

Resource is not a place to store transaction codes or trace IDs for finding individual requests. Specific details, when needed and permitted, belong in appropriate log or trace attributes per data policy.

## 3. How Cardinality Grows When Using Raw URLs

Cardinality here refers to the number of distinct resource values within a given scope, such as a specific service, environment, operation, and time window.

Assume 100,000 requests:

| Work Group | Requests | Resources if Using Raw Path |
| --- | --- | --- |
| Reading 80,000 different orders, once each | 80,000 | 80,000 distinct names |
| Creating orders at `POST /orders` | 10,000 | 1 name |
| Reading product list at `GET /products` | 10,000 | 1 name |

Under these assumptions, there are 80,002 resources. When properly normalized to the three work types, the catalog drops to three stable names.

The request count remains 100,000. Reducing resource names does not mean fewer business executions occurred or automatically drop those spans.

### Query strings can multiply group counts further

If the resource includes the full URL:

```text
GET /search?q=phone&page=1
GET /search?q=tablet&page=1
GET /search?q=phone&page=2
```

The catalog can grow with search terms, page numbers, and other parameters. A request ID or timestamp in the query can generate a fresh value on almost every call.

Do not mechanically multiply value counts and call it actual cardinality. Count the combinations that actually appeared and keep the measurement scope explicit.

## 4. Impact Goes Beyond a Long List

Overly granular resources can cause:

- Many sparse groups, making latency or error rates hard to read.
- Difficulty spotting key work in APM.
- Queries, dashboards, and monitors having to process many dynamic values.
- Mistaking each business entity for an endpoint type.
- Risk of sensitive data appearing inside widely exposed names.
- Higher product usage when those dimensions feed corresponding data or metrics.

Do not translate resource cardinality directly into billing using one universal formula. Specific impact depends on APM products, generated metrics, configuration, and usage terms.

### Analytical reliability can drop

A resource with one request has an error rate of 0% or 100% in that sample. If an on-call engineer needs the health of reading orders, tens of thousands of separate groups fail to provide that view.

Normalization creates a more meaningful observation set, though you still need to examine traffic volume, time, and coverage. A tidy name alone does not guarantee complete data.

## 5. Prefer Framework Route Templates

Framework routing usually knows which pattern a URL matched. That is normally a better source than guessing IDs from path strings.

| Actual Request | Logical Route Template | Illustrative Resource |
| --- | --- | --- |
| `GET /orders/100001` | `/orders/{order_id}` | `GET /orders/{order_id}` |
| `GET /orders/913002` | Same template above | Same resource |
| `POST /orders` | `/orders` | `POST /orders` |
| `GET /products/sku-blue-12` | `/products/{sku}` | `GET /products/{sku}` |
| `GET /orders/100001/items/7` | `/orders/{order_id}/items/{item_id}` | `GET /orders/{order_id}/items/{item_id}` |

The `{...}` syntax merely illustrates templates. A framework may use `:id`, patterns, or other representations; the goal is a stable, semantic name.

### Keep the method when it distinguishes work

`GET /orders` and `POST /orders` may share a path yet perform two different operations. Collapsing both to `/orders` without necessary method context mixes reads and writes.

Check default rules and how the UI distinguishes method/resource for your integration. Do not duplicate the method if instrumentation already represents it adequately and the contract does not ask for a change.

## 6. Routes May Only Be Known After the Request Starts

At the moment the earliest middleware receives a request, the framework may not have selected a handler yet. The tracer may start the span with a provisional name and update the resource once the route is resolved per integration.

Pattern:

```text
Receive request
→ create server span
→ framework matches route
→ instrumentation learns template
→ finish processing and end span.
```

If manual code sets the resource too early, it may know only the raw path. If set at another point, automatic instrumentation may still update it according to its own rules.

Confirm:

- Does automatic instrumentation support your framework and version?
- Is the route template actually available in the request context?
- Which step owns the final resource?
- Is the custom mechanism supported and applied at the right moment?

Do not apply a blanket "last write wins" assumption across all tracers. Check the final trace output and documentation for the exact mechanism in real deployments.

## 7. When Templates Are Missing: Contracted Mapping

A custom service may lack compatible route metadata. In that case, use a route table or mapping rule via a supported mechanism.

Logical design example, not tracer configuration syntax:

```text
GET  /orders/<single-segment-id>              → GET /orders/{order_id}
GET  /orders/<single-segment-id>/items        → GET /orders/{order_id}/items
POST /orders                                  → POST /orders
GET  /health                                  → GET /health
No known route matched                        → unmatched group per policy
```

Pseudocode illustrating intent:

```text
# Pseudocode; not a specific Datadog API.
if frameworkMatchedRouteExists():
    resource = method + " " + trustedRouteTemplate()
else if approvedRouteMappingMatches(method, path):
    resource = approvedRouteMappingResult()
else:
    resource = boundedUnmatchedResource(method)

setResourceUsingSupportedMechanism(resource)
```

Do not build templates from a client-supplied parameter and trust it as canonical route metadata. The rule source must be managed by the application or trusted configuration.

### Specific before general when mapping is ordered

If the mapping mechanism evaluates in order, a broad pattern can swallow a specialized route. Test overlaps between patterns, not only each pattern in isolation.

Wildcard syntax, regex support, and ordering depend on tracer capabilities. Do not copy pseudocode as a loadable configuration file.

## 8. Avoid Overly Broad Normalization

A rule to "replace all numeric strings with `{id}`" can merge incorrectly:

```text
/v1/orders
/v2/orders
/reports/2025
/reports/2026
```

API versions or years may be meaningful dimensions with managed value sets depending on design. Conversely, an ID containing letters and hyphens slips past a numeric-only rule.

### Understand the path segments

| Segment Type | How to Evaluate |
| --- | --- |
| Object ID | Usually replaced with placeholder per route |
| API version | Keep if it distinguishes observed work |
| Bounded resource type | Keep or classify per contract |
| User-chosen slug | May need normalization like an ID |
| Unbounded file or object name | Needs template with appropriate type grouping |

Do not decide based solely on character shape. Route tables and endpoint semantics provide a sounder basis.

### Do not alter casing or decode arbitrarily

Paths can have case sensitivity, encoded characters, or slash rules defined by the framework. String normalization out of sync with routing can detach the resource name from the real operation.

Use framework-confirmed route representations or an explicit mapping. Do not decode repeatedly and build templates from results with altered meaning.

## 9. Query Strings Must Be Separated From Stable Resources

For most endpoint health questions, the resource should represent the operation while varying parameters are evaluated separately.

Example:

```text
Request:
GET /search?q=phone&sort=price&page=2

Logical resource:
GET /search
```

If a bounded parameter genuinely separates two important work types, it can live in a designed attribute or appropriate classification mechanism. Do not include all query values in the resource by habit.

### Sensitive data can live in URLs

Queries may carry tokens, emails, search terms, or business info. Paths can carry such data as well.

Normalizing the resource does not automatically strip the raw URL from other span attributes, logs, proxies, or copies. Check collection and scrubbing policies directly at the appropriate sources.

Hashing the full URL can still produce a distinct value per request and does not solve data needs on its own. The goal is grouping by work type rather than merely making strings unreadable.

## 10. Valid Route Returning 404 Differs From Unmatched Path

Examples:

```text
GET /orders/100001 → route /orders/{order_id}, entity does not exist.
GET /random/path/xyz → matches no published application route.
```

Both may return HTTP 404 yet carry different semantics.

- The first still matched the order-reading route; the resource can preserve that template.
- The second needs a bounded unmatched group per policy instead of turning every stray path into a new resource.

Do not determine routes from status codes alone. A valid route can also return 500; an application with a fallback handler might return 200 for an unexpected path.

### Preserve ability to investigate stray requests

A stable unmatched group controls catalog growth, while operators may still need to inspect path patterns via permitted logs or span attributes.

Choose appropriate data and permissions, and avoid turning every stray path into a custom metric tag. A scan hitting thousands of URLs should not cause unbounded resource catalog growth.

## 11. Single-Endpoint APIs

### GraphQL

All requests may hit `POST /graphql`. That HTTP resource is stable, yet too coarse for questions about individual operation types.

If GraphQL instrumentation is supported, check how it represents operations and resources. Should operation names be constrained by application convention? What data do arbitrary queries or variables contain?

Do not use the full query text or variables as the resource just to distinguish requests. If operation names are freely supplied by clients, they too can have high cardinality; a seemingly "logical" name is not automatically bounded.

### RPC or action endpoints

An `/execute` endpoint may dispatch many actions. If actions come from a trusted finite set, classification or instrumentation spans may fit. If actions come directly from unbounded input, evaluate them before using them as catalog dimensions.

The goal is distinguishing meaningful operations without reverting to one name per request.

## 12. HTTP Client Resources Require a Separate Decision

A server knows its own route table. An HTTP client calling another service may see only the concrete URL and not know the receiver's template.

Do not assume server rules automatically apply to client spans. Check how client instrumentation sets resources, target attributes, and version mapping capabilities.

Example call:

```text
https://payment.internal/charges/987654
```

A client contract may aim for an identifiable operation type without individual charge IDs. Details such as dependency system or method must be preserved in appropriate fields so you still know who is being called.

### Do not lose dependency identity when grouping resources

Collapsing all outbound calls into "HTTP" avoids many names yet loses which service or operation type is slow.

Keep sufficient stable dimensions via supported mechanisms, such as dependency system and work type. Do not create new service names for each URL or dynamic hostname without a contract.

Context propagation and resource naming are two distinct responsibilities. A clean resource name does not connect a client span to a server span if context is not propagated properly.

## 13. Measurement Semantics Must Remain Intact After Renaming

Resource normalization changes how work is grouped, and must not arbitrarily alter the set of spans being measured.

Distinguish:

```text
Renaming the same HTTP server span.

Adding a new wrapper span and using it instead of request counts.

Merging server, client, and method spans into one resource.
```

Those three changes can produce different numbers. When measuring endpoint traffic, select the right span type or statistical dataset per the supported model.

A request having multiple spans does not mean multiple incoming requests occurred. Nested spans are also not independent durations to sum into user wait time.

### Error rates need the same work set

After normalization, verify whether numerator and denominator still belong to the same service, environment, operation, and logical resource.

Do not divide one group's error log count by all HTTP spans and call it the request error rate if the two quantities do not share a definition.

## 14. Testing With an Expected-Request Table

A fixture may include:

| Request or Scenario | Expected Resource per Example Policy |
| --- | --- |
| `GET /orders/100001` | `GET /orders/{order_id}` |
| `GET /orders/100002?include=items` | Same order-reading work per contract |
| `POST /orders` | `POST /orders` |
| `GET /orders/100001/items/7` | Template containing order and item |
| UUID or slug ID | Matching template, not skipped for being non-numeric |
| `GET /v1/orders` and `GET /v2/orders` | Kept distinct if two API versions need observation |
| Order-read route returning 404 | Still the order-read route |
| Unknown URL with no route | Bounded unmatched group |
| Query with synthetic token | Absent from resource, while also checking scrubbed fields |
| Two concurrent requests | Resources do not mix via shared state |

Expectations must match the real application. This table does not impose a single name for all frameworks.

Use synthetic data, small request counts, and authorized test paths. Do not scan thousands of production URLs just to see whether the catalog grows.

## 15. Verifying on the Final Trace

A workflow:

1. Record tracer version, framework, and effective configuration.
2. Generate a lab request set with clear timestamps.
3. Confirm requests actually executed through the intended handler.
4. Locate traces in the right site, organization, service, env, and time window.
5. Read the final resource on the target span.
6. Cross-check operation, method, status, and other attributes.
7. Compare different IDs collapsing onto the same template.
8. Compare semantically distinct operations remaining separated.
9. Inspect raw URL fields and copies holding data that requires scrubbing.

Do not inspect only a resource variable in code before the tracer finishes the span. Automatic integrations or later hooks may continue modifying it per their mechanisms.

If traces are not retained due to sampling or export errors, resolve that lab visibility first before concluding mapping did not run.

### One correct instance does not represent every source

A service may run multiple versions or replicas that have not yet received the new configuration. Verify rollout scope and do not use one trace from a new instance to prove every instance is normalized.

## 16. Evaluating Before-and-After Cardinality in the Right Scope

Record:

```text
Metric or tracing dataset under evaluation.
Service, environment, and operation type.
Comparable time windows.
Request or observation counts.
Distinct resource counts.
Resources receiving most traffic.
Any new or unnormalized names still appearing.
```

If the source receives fewer requests after the change, fewer distinct resources alone does not prove the rule worked. Compare requests with differing IDs across the same operation type.

### Verify grouping quality as well

A rule collapsing every request into `request` reduces cardinality sharply yet leaves data low in value. Criteria should include:

- No unintended dynamic IDs or query strings remain in resources.
- Operations requiring distinction remain separated.
- Request and error counts remain accurate per definition.
- Duration and units are unchanged by an altered measurement method.
- Appropriate detailed investigation paths remain available if needed.

Reducing name counts succeeds when operational questions are still answered.

## 17. Impact on Metrics, Dashboards, and Monitors

Resources can participate in APM filters, groupings, or statistics depending on usage. When renamed, dependent assets may stop receiving new data.

Inventory:

- Queries filtering on old resource names.
- Traffic, error, or latency dashboards.
- Route-level or work-group monitors.
- Saved views and incident runbooks.
- Custom metrics or metrics generated from tracing attributes.
- Version comparison or historical reports.

If UI or query-layer renaming options exist, they may help display views yet should not be assumed to alter emitted data or dimensions processed upstream.

To reduce catalog growth at the source, confirm the effective normalization point and actual emitted data—not merely dropping a `group-by` or capping top resources on a chart.

## 18. History and Transition Periods

Historical data typically reflects names sent or processed under the mechanism active at that time. Do not assume changing tracer configuration retroactively rewrites all past resources.

During a partial rollout, these may coexist:

```text
GET /orders/100001
GET /orders/100002
GET /orders/{order_id}
```

Record milestones and which sources received the update. Prepare transition-period queries per tool capabilities to avoid mistaking a drop on old names for declining service traffic.

### Before-and-after comparisons require equivalent contracts

If the new release both changed templates and altered span types or sampling, metric differences are not due to naming alone. Isolate changes and verify incrementally where possible.

A continuous historical line does not automatically prove two periods share the same observation set.

## 19. Troubleshooting Table

| Symptom | Investigation Direction |
| --- | --- |
| Every ID still produces a distinct resource | Framework route metadata, supported version, and effective mapping source |
| Custom name works only on some requests | Other handlers, unmatched routes, early exceptions, or partial rollout |
| Resource reverts after being set | Update timing and automatic instrumentation hooks |
| All routes collapse into one | Overly broad pattern, wrong fallback scope, or lost method |
| Only numeric IDs normalized | Shape-guessing regex instead of route semantics |
| 404s generate many dynamic resources | Failing to separate matched routes from unmatched paths |
| Query absent from resource yet token still visible | Raw URL or other copies not yet handled |
| Old-name dashboard loses traffic | New resource or schema change, not necessarily service outage |
| Client resources stay high while server is clean | Two integrations with distinct metadata mechanisms |

Do not change API keys to fix name mapping. Do not hash full URLs as a substitute for normalizing by work type.

## 20. Resource Contract Template

```text
Service / env / framework:
Tracer and version:
Span kind: server / client / internal:
Related operation:

Source of route semantics:
Method and template rules:
Segments to preserve:
IDs or queries to exclude from resource:
Matched error routes vs unmatched paths:
GraphQL or single endpoints if any:

Supported customization mechanism:
Timing of resource update:
Interaction with automatic instrumentation:
Where detailed data remains and whether permitted:

Fixtures and expected names:
Final trace verified:
Before/after resource and request counts:
Dependent dashboards / monitors:
Rollout milestone and history notes:
Remaining limitations:
```

This template is a design note, not a tracer configuration schema. Do not place URLs with secrets or real user data inside fixtures.

## 21. Thought Exercise

An API uses full URLs as resources. A developer strips query strings and replaces all numbers with `{id}`. Resources drop, yet `/v1/orders` and `/v2/orders` merge, UUIDs still create separate names, and stray paths returning 404 keep growing the catalog. A synthetic token is gone from the resource yet remains inside a URL attribute.

Propose answers to:

1. Which route metadata source should take priority?
2. Why is the number-replacement rule both too broad and insufficient?
3. How should matched routes returning 404 be separated from unmatched paths?
4. In which copies besides resource must the synthetic token be checked?
5. Which fixture table proves different IDs share the same route?
6. Which operations must remain distinct despite similar paths?
7. How must client spans be verified separately?
8. How should dashboards, monitors, and historical data be accounted for after the change?

A strong answer reduces dynamic values without losing work types, does not confuse renaming with full data scrubbing, and verifies the final emitted spans.

## 22. Self-Check

1. At what level of identity does resource name differ from raw URL and trace ID?
2. Why are route templates generally more reliable than regexes guessing IDs from paths?
3. What semantic question determines whether to keep or omit the HTTP method?
4. After which processing step might route metadata become available?
5. Which bounded segments should not be arbitrarily replaced like IDs?
6. How must query strings and sensitive data be evaluated outside resources?
7. What categorization risks exist for single-endpoint APIs like GraphQL?
8. Does lowering resource cardinality automatically reduce request counts or guarantee proportional cost savings?
9. What evidence confirms normalization preserves metrics and investigative capability?

Answer using a hypothetical concrete request, expected template, and one operation that must stay distinct. Stable resources help Datadog group work accurately across requests, replicas, and releases while keeping detailed data managed separately.
