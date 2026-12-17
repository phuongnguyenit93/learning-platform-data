# Adding Business Spans and Finding Traces by Meaningful Attributes

Default traces show which service called which service, how long a span took, and where an error occurred. However, when investigating a business workflow, having only the service name, HTTP route, and status code is often not enough. Operators need to know which test order that span is processing, whether it is at the payment authorization or inventory reservation step, which payment method is being used, and what the business outcome was.

Adding business spans means creating spans named after key business operations and attaching meaningful attributes that explain processing context. Once telemetry is sent via OTLP to Jaeger v2, operators can open a trace to view the timeline and search for traces using attributes supported by storage/query. This must be designed carefully: attributes must have stable meanings, must not contain secrets or unnecessary personal data, and must not introduce cardinality or indexing costs beyond operational capacity.

This exercise uses an order-placement flow consisting of checkout, inventory, and payment. The goal is to instrument business steps, send traces to Jaeger, find a test transaction using appropriate attributes, and trace slow or failing spans.

## 1. Exercise Objectives and Architecture

After completing this exercise, learners can:

- Distinguish between Resource attributes, Span attributes, and Span events.
- Choose stable span names and business attributes.
- Add manual spans using the OpenTelemetry API in Java.
- Preserve trace context across HTTP/gRPC calls.
- Send traces via OTLP to Jaeger v2.
- Search for traces by service, operation, and supported attributes.
- Open a trace to pinpoint a slow or failed business step.
- Control sensitive data and cardinality.

Illustrative model:

~~~text
Client
  |
  v
checkout-service
  |  span: checkout.submit
  |
  +----> inventory-service
  |        span: inventory.reserve
  |
  +----> payment-service
           span: payment.authorize
                 |
                 v
             Payment provider

Services export OTLP
          |
          v
   Jaeger v2 receiver
          |
     trace pipeline
          |
          v
     Trace storage
          |
          v
      Jaeger Query/UI
~~~

Each service creates its own spans while participating in a single distributed trace when context propagation works. Jaeger v2 ingests traces via OTLP according to the configured receiver. The storage backend and Query service are responsible for storing, searching, and returning traces; searchability of individual attributes depends on backend configuration, mapping/index settings, and deployment version.

## 2. Identifying Business Questions Before Adding Attributes

Do not add dozens of attributes simply because the SDK allows it. Start with the questions an on-call operator needs to answer:

- Which test order failed?
- Did the failure occur in checkout, inventory, or payment?
- Which payment method is experiencing high latency?
- Was the business outcome `accepted`, `declined`, or `inventory_unavailable`?
- Which service version produced the anomalous behavior?
- How many times did a request retry?
- Which downstream call took the majority of the time?

Each question needs a dedicated field or span with clear semantics. For instance, span names can be `checkout.submit`, `inventory.reserve`, and `payment.authorize`. Attributes can include `app.order.id`, `app.payment.method`, `app.inventory.result`, and `app.retry.count`.

Prioritize information that helps triage, locate, or explain behavior. Do not turn traces into copies of entire request/response payloads. Fields such as customer name, email, address, card number, access token, or full request bodies are generally unnecessary for trace investigation.

## 3. Distinguishing Resource Attributes, Span Attributes, and Events

The three data types have different scopes and lifecycles:

| Type | Scope | Examples | When to use |
|---|---|---|---|
| Resource attributes | Identifies the telemetry source, typically shared across many spans in a process/resource | `service.name`, `service.version`, `deployment.environment.name` | Distinguishing services, versions, and environments |
| Span attributes | Context of a specific operation | `app.order.id`, `app.payment.method`, `http.response.status_code` | Filtering or explaining a processing step |
| Span events | Point-in-time occurrence within a span | `payment.retry_scheduled`, `inventory.reservation_rejected` | Recording milestones with their own timestamp and attributes |

Resource attributes should not contain data specific to a single request. For example, an order ID is not a resource attribute because each request processes a different order.

Span attributes suit values describing an entire operation. Events suit milestones occurring inside an operation, such as a scheduled retry or a provider returning a specific outcome. Do not create a new span for every log line; choose spans for operations with measurable duration or clear responsibility boundaries, and choose events for instantaneous occurrences.

## 4. Designing Consistent Span Names and Attributes

Span names should describe the operation without containing dynamic data. Good examples:

- `checkout.submit`
- `inventory.reserve`
- `payment.authorize`
- `payment.capture`

Do not name spans like `checkout.order-847291` or `payment.authorize.user-123`. Dynamic names hinder operation aggregation and inflate the number of distinct values unnecessarily.

Attributes should use a dedicated namespace for business properties, such as `app.order.id` or `app.payment.method`. Avoid inconsistent naming across services like `orderId`, `order_id`, `id_order`, and `orderIdentifier` for the same concept.

A sample design table:

| Attribute | Type | Example | Purpose |
|---|---|---|---|
| `app.order.id` | string | `lab-order-1007` | Identifies a test transaction |
| `app.order.channel` | string | `web` | Distinguishes order channel |
| `app.payment.method` | string | `card` | Classifies payment method |
| `app.payment.result` | string | `approved` | Business outcome |
| `app.inventory.result` | string | `reserved` | Stock reservation outcome |
| `app.retry.count` | integer | `1` | Retry attempt count |
| `app.checkout.stage` | string | `payment` | Current processing stage |

The `app.*` names here are illustrative conventions for a custom domain, not standard OpenTelemetry semantic conventions. For HTTP, RPC, database, and messaging, prefer the corresponding semantic conventions; only add custom attributes for business details not yet standardized.

## 5. Setting Resource Attributes per Service

Resource attributes help viewers identify which service, version, and environment produced a span. Values should remain consistent across all spans emitted by the same process.

Example:

~~~text
service.name = checkout-service
service.version = 2.4.1
deployment.environment.name = staging
k8s.namespace.name = observability-lab
~~~

Each service should have its own `service.name`, and `service.version` should reflect the running build. The environment must be assigned consistently so staging traces are not confused with production traces.

In the Java OpenTelemetry SDK, `Resource` is typically attached to `SdkTracerProvider` or configured via OpenTelemetry auto-instrumentation/SDK setup. Specific configuration depends on how the application initializes the SDK. Do not attach order IDs or user IDs to `Resource` because those values change per request and corrupt resource identity semantics.

## 6. Adding Manual Spans in Java

Auto-instrumentation typically creates spans for HTTP server/client calls, databases, and frameworks. Manual spans add business context that automatic instrumentation cannot infer.

Java example using the OpenTelemetry API:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public OrderResult submitOrder(Tracer tracer, Order order) {
    Span span = tracer.spanBuilder("checkout.submit").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.id", order.getLabId());
        span.setAttribute("app.order.channel", order.getChannel());
        span.setAttribute("app.checkout.stage", "started");

        OrderResult result = processOrder(order);

        span.setAttribute("app.checkout.result", result.getCode());
        span.setAttribute("app.checkout.stage", "completed");
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        span.setAttribute("app.checkout.result", "failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

This example assumes the application has an initialized `Tracer` and `Order` has the corresponding getters. Do not create a new `Tracer` per request; obtain `Tracer` from the application-lifecycle-managed `OpenTelemetry` instance.

Always end the span in `finally` so spans are not left open when exceptions occur. Close `Scope` via try-with-resources to restore the previous context. If catching an exception purely to record telemetry, rethrow or handle it according to business semantics; do not swallow errors just to make a trace look successful.

## 7. Recording Attributes with Proper Types and Timing

The OpenTelemetry API supports primitive types such as string, boolean, long, and double, as well as collection types supported by the API. Keep types stable across service versions.

Example:

~~~java
span.setAttribute("app.payment.method", "card");
span.setAttribute("app.payment.approved", true);
span.setAttribute("app.retry.count", 1L);
span.setAttribute("app.payment.amount", 42.50);
~~~

Do not convert a monetary amount to a string if numeric statistics or comparisons are needed elsewhere; however, also do not record real monetary amounts if traces do not need them. For sensitive business data, record currency, amount buckets, or classification results instead of full values.

Do not write the same key with different types across services. If `app.retry.count` is sometimes string `"1"` and sometimes integer `1`, backend mappings or query semantics may become inconsistent. Define an attribute schema and review changes as part of the instrumentation contract.

## 8. Using Span Events for Business Milestones

A span can last several hundred milliseconds or several seconds, during which multiple events may occur. Events record specific milestones without creating child spans for every minor step.

Example:

~~~java
span.addEvent("inventory.reservation_started");
span.addEvent("inventory.reservation_completed");
~~~

You can attach attributes to events if the API overload and SDK version support it. For example, a `payment.retry_scheduled` event can carry retry number and delay bucket. Avoid recording sensitive payloads in events because events are also persisted in traces.

Use a child span when a step has measurable duration, independent responsibility, or an external call worth analyzing. Use an event when you only need to mark a point in time during the current span's lifecycle.

## 9. Preserving Trace Context Across Services

For checkout, inventory, and payment to appear in the same trace, context must propagate across process boundaries. Over HTTP/gRPC, OpenTelemetry instrumentation typically injects and extracts W3C Trace Context via headers or metadata. With messaging, propagation must follow the message carrier and messaging instrumentation semantics.

If each service creates a new root span, Jaeger displays separate traces even though they handled the same order. You then lose visibility into the full critical path.

Verify:

- Does client instrumentation inject trace context?
- Does server instrumentation extract context?
- Does a gateway or proxy strip propagation headers?
- Do messaging producers/consumers pass context via message headers?
- Do custom executors/thread pools preserve context via SDK/context integration?
- Does any code unintentionally create spans using a root context?

Do not pass an order ID manually as a substitute for trace context. Order ID correlates business records; trace context links parent/child relationships between spans. The two identifiers solve different problems.

## 10. Practicing a Three-Service Order Placement Flow

Send a test request with a dedicated order ID, such as `lab-order-1007`. Flow:

1. `checkout.submit` receives the request and attaches `app.order.id`.
2. `inventory.reserve` calls the inventory service and records `app.inventory.result`.
3. `payment.authorize` calls the payment service and records `app.payment.method` and `app.payment.result`.
4. `checkout.submit` records the final result and ends the span.
5. Services export spans via OTLP to Jaeger v2.

A complete trace might look like:

~~~text
checkout.submit
  |-- inventory.reserve
  |     |-- database.reserve_stock
  |
  |-- payment.authorize
        |-- payment_provider.authorize
~~~

Child spans must maintain proper parent relationships. If the payment provider is an external dependency, a client span represents the outbound call; if there is an internal payment service, its server span links into the trace via propagated context.

Use the same `app.order.id` on relevant spans to locate the test transaction. However, only attach order IDs where genuinely needed; avoid spreading business data wider than the investigation scope requires.

## 11. Sending Traces via OTLP to Jaeger v2

Jaeger v2 can receive traces through the OTLP receiver enabled in its configuration. Applications can send OTLP gRPC or HTTP depending on the configured endpoint and protocol.

Verify:

- The OTLP receiver is enabled.
- Endpoint host/port match the deployment.
- Protocol (gRPC or HTTP) matches the SDK exporter.
- TLS/auth are properly configured if required by the endpoint.
- NetworkPolicy allows applications to reach the receiver.
- The traces pipeline connects the receiver to processors and the storage exporter.
- The storage backend is healthy and Query reads from the same backend.

Do not assume default ports or endpoint paths are identical across all Jaeger v2 distributions. Take values from the running config and Service. Client export success only confirms the receiver accepted the protocol request; you still need to check exporter/storage and query the trace back.

## 12. Searching by Service and Operation First

When starting an investigation, filter by service and time range before adding business attributes:

1. Open Jaeger Query/UI.
2. Select service `checkout-service`.
3. Select operation `checkout.submit`.
4. Pick a time range covering the `lab-order-1007` request.
5. Apply status/duration filters if targeting specific conditions.
6. Set a result limit sufficient to open sample traces.

Service/operation narrows the dataset and verifies basic instrumentation works. If no results appear, check Resource `service.name`, time range, sampling, and storage before suspecting business attributes.

UI fields, filter names, and query APIs may vary by Jaeger version/distribution. Use your deployed release's Query UI/API to verify tag syntax and value types.

## 13. Searching Traces by Business Attributes

Once you confirm traces exist, add filters for stored and search-indexed business attributes. For instance, search by `app.order.id` with value `lab-order-1007` if your storage/query deployment indexes and supports that key.

Workflow:

1. Select the right service and time range.
2. Add tag filter `app.order.id` with the fixture value.
3. If needed, add `app.payment.result` or `app.payment.method`.
4. Limit the number of results.
5. Open the trace and verify the trace ID and the span holding the attribute.
6. Inspect the timeline to pinpoint the slow or failing step.

Not every attribute visible in span details is searchable. Searchability depends on storage schema, mapping/index configuration, and the Query service. If a filter returns nothing, open a trace by ID or search by service/time first to confirm the attribute was actually recorded. Then verify whether the backend indexes that field and the query API supports that condition.

## 14. Analyzing the Located Trace

When opening the trace, do not just read total duration. Identify:

- Which root span represents the business request?
- Which service accounts for the largest share of time?
- Which child spans sit on the critical path?
- Are there gaps between parent and child caused by queueing or async processing?
- Is the failure in an internal service or an external dependency?
- Did retries increase total duration?
- What do business attributes tell you about the outcome at each step?
- Are all expected spans and context propagation intact?

For example, `payment.authorize` takes 1.8 seconds while `inventory.reserve` takes only 30 ms. If the child span `payment_provider.authorize` accounts for nearly all of that time, the team can focus on the provider or network rather than the checkout database.

A single trace is one sample of one request, not statistics across all traffic. Use metrics to spot trends and traces to explain specific requests.

## 15. Distinguishing Searchable Attributes from Display-Only Data

Some attributes are useful when viewing a trace but are not necessarily suitable for indexing. Classify them:

| Data group | Examples | Recommendation |
|---|---|---|
| Stable dimensions | `payment.method`, `order.channel`, `result` | May suit search/aggregation if supported by the backend |
| Transaction identifiers | `order.id`, `payment.reference` | Index only when there is a clear lookup need and cardinality has been evaluated |
| Personal data | `email`, `phone`, `address` | Do not record unless required and backed by proper processing grounds |
| Secrets | access token, card number, password | Never record on spans |
| Large dynamic data | raw URL, SQL parameters, request body | Avoid; use route templates or summarized info |

Searching traces by order ID can be very helpful when investigating a specific transaction, but order IDs typically have high cardinality. Indexing all order IDs across the entire retention window can substantially increase storage usage. You can selectively index an approved set of fields, rely on log correlation, or keep business IDs as unindexed attributes if they are only needed once a trace is opened.

## 16. Controlling Cardinality and Index Cost

Cardinality grows when an attribute takes many distinct values. Service names have low cardinality; order IDs or user IDs can have millions of unique values.

Before indexing an attribute, evaluate:

- Number of unique values per day.
- Number of spans containing the attribute.
- Trace retention period.
- Mapping/index and query costs.
- How often searches by this field are needed.
- Whether logs/metrics or trace ID lookups can serve instead.

Dimensions like `payment.method`, `order.channel`, `result`, and `environment` usually have finite, manageable value sets. `app.order.id` is high-cardinality; enable indexing only if your storage backend and workload have sufficient capacity and a concrete use case.

Do not put trace ID, span ID, request ID, session ID, or user ID into metric labels. Trace ID already uniquely identifies the trace; using it as a metric dimension creates massive cardinality.

## 17. Protecting Business and Tenant Data

Traces may be retained for a long time and accessed by multiple operational teams. Before adding attributes, classify data according to organizational policy.

Safe practices:

- Use synthetic IDs in labs.
- Do not record card numbers, tokens, passwords, or secrets.
- Do not record emails/phone numbers unless necessary.
- Use enums or buckets instead of detailed payloads.
- Restrict trace access by tenant/role.
- Apply appropriate retention.
- Mask or drop sensitive attributes at instrumentation or Collector processors.
- Verify debug logs and exporter output do not leak data.

In multi-tenant environments, tenant context must be verified via authentication/authorization. An application-supplied `app.tenant.id` span attribute does not by itself prove tenant access rights and must not replace trusted tenant context.

## 18. Troubleshooting When Attributes Do Not Appear in Search

When Jaeger does not find traces by `app.order.id`, check in order:

1. Verify the trace exists via service/time or trace ID.
2. Open the trace detail view and confirm the attribute is present on the expected span.
3. Check the exact key, including namespace and letter casing.
4. Confirm the data type is correct.
5. Check whether the attribute is on Resource or Span scope.
6. Verify storage mapping/index supports searching that field.
7. Check whether the Query API/UI supports that tag filter.
8. Account for refresh/index visibility and retention.
9. Verify tenant scope and query permissions.
10. Test with a low-cardinality indexed attribute to isolate configuration issues from data issues.

If an attribute is only on a span event, do not assume tag search can filter by event attributes. If an attribute is on Resource, verify whether the Query backend exposes resource attributes as search fields under the active schema.

## 19. Lab Exercise: Finding an Order with Slow Payment

Use the following test data:

| Component | Value |
|---|---|
| Service | `checkout-service` |
| Operation | `checkout.submit` |
| Order ID | `lab-order-1007` |
| Payment method | `card` |
| Payment result | `approved` or `declined` |
| Marker | `lab.run=jaeger-business-span` |

Steps:

1. Instrument `checkout.submit` and add `app.order.id` and `app.order.channel`.
2. Instrument `inventory.reserve` and add `app.inventory.result`.
3. Instrument `payment.authorize` and add `app.payment.method` and `app.payment.result`.
4. Add an event when a payment retry is scheduled.
5. Ensure HTTP/gRPC propagation preserves the same trace context.
6. Send a test request and record the UTC timestamp.
7. Wait for pipeline export/flush and storage indexing.
8. Search for service `checkout-service` and operation `checkout.submit`.
9. Add filter `app.order.id` if supported by backend/query.
10. Open the trace, inspect child spans, and identify the span with the longest duration.
11. Trigger a controlled failure run using a new order ID.
12. Search for the error trace by `app.payment.result` or status/error filter.
13. Compare the successful and failed traces to see how execution branches differ.

Expected outcome: learners locate the test trace, see checkout/inventory/payment spans in the same trace, determine the business outcome, and identify the step causing latency or failure. If searching by order ID does not work while trace ID lookup succeeds, note that as an index/query capability limitation rather than necessarily an instrumentation failure.

## 20. Lab Acceptance Checklist

- [ ] Resource attributes accurately identify service, version, and environment.
- [ ] Span names are stable and contain no dynamic IDs.
- [ ] Business spans carry required attributes.
- [ ] Events are used for appropriate point-in-time milestones.
- [ ] Trace context connects services into a single trace.
- [ ] The OTLP receiver ingests traces from the test workload.
- [ ] Jaeger Query retrieves traces by ID.
- [ ] Service/operation search returns expected results.
- [ ] Business attributes appear in span details.
- [ ] Attribute search filters work if supported by the backend.
- [ ] Both successful and error traces are inspected.
- [ ] No PII, credentials, or secrets appear in spans.
- [ ] Cardinality and index costs have been evaluated.
- [ ] Tenant authorization and retention are properly maintained.
- [ ] Results include trace IDs and timestamps for reproducibility.

## 21. Best Practices

- Design attributes starting from business questions and investigation use cases.
- Separate Resource attributes, Span attributes, and Span events.
- Use stable operation-based span names; never embed dynamic IDs in names.
- Prefer OpenTelemetry semantic conventions for HTTP, RPC, database, and messaging.
- Use a dedicated namespace for custom business attributes.
- Keep data types and key names consistent across services.
- Create manual spans for business boundaries with clear duration or responsibility.
- End spans in every execution branch and record exceptions/status per semantics.
- Ensure trace context propagation across HTTP, gRPC, and messaging.
- Index high-cardinality attributes only when justified and capacity-evaluated.
- Use trace ID/log correlation when searching across every business ID is unnecessary.
- Never record secrets, tokens, or unnecessary personal data.
- Verify search behavior against the actual Jaeger v2 distribution and storage backend.

## 22. Summary

Adding business spans helps traces explain which business step a request is executing and what its outcome was. Resource attributes describe the service/process, Span attributes describe a specific operation, and Span events mark occurrences along the timeline. When designed consistently, operators can combine service, operation, and business attributes to locate relevant traces and follow the critical path.

In Jaeger v2, ensure applications send telemetry via OTLP, trace context propagates across services, and Query/storage support the attributes used as filters. Not every field displayed in a span is indexed. In particular, high-cardinality business IDs and sensitive data must be governed before storing or indexing. The lab is complete when you can retrieve the test trace, verify business spans, and pinpoint slow/failing steps using meaningful data.
