# Adding Spans, Tags, Errors, and Events at Business Points

Automatic instrumentation can observe HTTP, databases, or supported libraries, yet usually does not know "cart validated," "decline decided," or "order persistence completed." Those milestones belong to application logic.

Custom spans, attributes, error statuses, and span events add context at business points. The goal is to help investigators understand what work is happening and what outcomes mean, while keeping traces readable and overhead appropriate.

This lesson uses a synthetic checkout flow as an example. APIs, tag/status/event mappings, and Datadog UI capabilities depend on tracer and version. The Java snippet uses the OpenTelemetry API to illustrate standard lifecycle; it requires a compatible implementation/integration path configured to send data to Datadog.

## 1. Selecting Blind Spots to Fill

Suppose an existing trace shows:

```text
POST /checkout: 900 ms
├─ Inventory HTTP call: 150 ms
├─ Payment HTTP call: 300 ms
└─ Database query: 80 ms
```

The child spans reveal several calls, yet do not explain internal business processing segments inside the request. Do not add/subtract all durations to conclude the remaining gap is CPU: spans can nest, overlap, or omit other wait sources.

A supplemental question might be:

```text
How long did the checkout decision and completion step take,
which processing flow did it follow, and with what outcome did it end?
```

A custom span should answer that question rather than merely wrapping the HTTP span under a duplicate layer that adds no information.

### Choose meaningful boundaries

Commonly useful boundaries:

- Evaluating a set of business conditions.
- Computing pricing or aggregating results.
- Executing a workflow step.
- Waiting on or interacting with an uninstrumented component.
- Running a background task with a clear unit of work.

There is no need to create a span for every getter, loop, or line of code. Too many tiny spans reduce readability and increase data volume without necessarily adding evidence.

## 2. How Spans, Tags, Errors, and Events Differ

| Element | Used to Describe | Example |
| --- | --- | --- |
| Span | An operation with start and end timestamps | `checkout.submit` |
| Tag/attribute | A property of the operation | `checkout.flow=standard` |
| Error status | Operation failed per observability contract | Failed to complete due to technical error |
| Span event | A milestone occurring during a span's lifecycle | `checkout.validation.completed` |
| Correlated log | Detailed message with appropriate context | Permitted diagnostic details |

Tags provide context, events mark timestamps, and spans represent active intervals. Events do not carry their own duration like child spans.

Standard APIs may use the term attribute; Datadog UI commonly refers to tags. Check how actual data is mapped so you search and analyze accurately.

## 3. Writing a Contract for a Custom Span

Design example:

| Item | Convention |
| --- | --- |
| Span name/operation | `checkout.submit`, a stable name |
| Start point | When business orchestration starts per contract |
| End point | When this synchronous operation produces an outcome |
| Parent | Valid current span of the request or task |
| Outcome | `approved`, `declined`, `technical_error` |
| Attributes | Purposefully categorized flow or method type |
| Events | A few useful milestones, not every item |
| Error | Defined for this operation, distinct from inner attempt errors |

A synchronous span ending does not automatically prove subsequent async processing finished. If a longer workflow needs measurement, design boundaries and work links per supported models.

### Span/resource names must be stable

Do not set:

```text
checkout.submit.order-<per-order-id>
```

as a new operation for every execution. Use a stable operation name and keep detailed identifiers in permitted attributes/signals only when genuinely needed.

Resource names in Datadog are determined per instrumentation rules. Do not assume an arbitrary attribute automatically updates resource; if a custom resource is needed, use a tracer-supported mechanism and verify it.

## 4. Keeping Relationships With the Existing Trace

Custom spans should normally inherit the current context of the ongoing operation rather than starting an unnecessary new trace.

```mermaid
flowchart TD
    H[HTTP request span] --> B[Custom span checkout.submit]
    B --> I[Existing inventory call span]
    B --> P[Existing payment call span]
    B --> D[Existing database span]
```

This is the expected structure when calls execute inside the custom span's context and automatic instrumentation is compatible. Actual output must be verified.

### 4.1. Creating a span and making it current are two steps

An API may create a span without making it current. Without activating the appropriate context, child calls may attach under another span or lack the intended relationship.

### 4.2. Closing scope differs from ending a span

Scope manages the current context. End/finish manages the span lifecycle. Use the library's proper mechanisms to restore prior context and end the span across all execution branches.

Do not end spans only on the success path. Exceptions or early returns must also pass through appropriate closing logic.

### 4.3. Do not share current span via a global variable

Multiple requests may run concurrently. A shared "latest span" variable can attach tags/events from one request onto another.

Pass context through mechanisms supported by the runtime/tracer, especially across thread pools or asynchronous work.

## 5. Java Example Using the OpenTelemetry API

Assumptions before using this snippet:

- The service has an appropriate tracing implementation initialized properly.
- The data path to Datadog has been verified.
- If combining Datadog tracer with the OpenTelemetry API, compatibility and bridge configuration are verified per version.
- No second SDK/exporter is added that emits duplicate spans alongside the active path.

Having only an API dependency does not guarantee searchable traces. An API without a compatible implementation may export nothing.

```java
import java.util.Locale;
import java.util.Objects;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutObservation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("learning-checkout-business");

    public enum Outcome {
        APPROVED,
        DECLINED
    }

    @FunctionalInterface
    public interface CheckoutAction {
        Outcome run() throws Exception;
    }

    public static Outcome observe(CheckoutAction action) throws Exception {
        Span span = TRACER.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.flow", "standard");
            span.addEvent("checkout.started");

            Outcome outcome = Objects.requireNonNull(action.run());

            span.setAttribute(
                "checkout.outcome",
                outcome.name().toLowerCase(Locale.ROOT)
            );
            span.addEvent("checkout.finished");
            return outcome;
        } catch (Exception error) {
            span.setAttribute("checkout.outcome", "technical_error");
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Checkout operation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

This wraps a synchronous operation. The callback must return a result once the unit of work finishes per contract. If the callback returns an in-flight future immediately, this wrapper ends too early; use corresponding async lifecycle hooks instead.

### 5.1. How to test with synthetic data

You can invoke the wrapper inside an instrumented lab request:

```java
CheckoutObservation.observe(
    () -> CheckoutObservation.Outcome.APPROVED
);
```

Business decline case:

```java
CheckoutObservation.observe(
    () -> CheckoutObservation.Outcome.DECLINED
);
```

Synthetic technical error case:

```java
CheckoutObservation.observe(() -> {
    throw new IllegalStateException("Synthetic checkout dependency failure");
});
```

The last snippet intentionally throws an exception. Test in a lab environment with appropriate request handling; do not inject arbitrary faults in production.

### 5.2. Code must not alter business outcomes

The wrapper returns the outcome and rethrows exceptions so calling logic handles them per contract. Do not swallow errors just to make traces look successful, and do not throw extra business errors just to make red spans.

Instrumentation must observe meaningful behavior without altering application decisions.

### 5.3. Inspect recorded exception contents

`recordException` may place error messages/stack traces and error metadata into telemetry depending on implementation. The example uses a synthetic exception containing no real data.

Before running on real inputs, inspect exception messages and capture/scrubbing policies. Do not assume every exception contains only safe strings; URLs, queries, or input data can appear inside them.

## 6. Distinguishing Declined From Technical Error

A business-declined payment and a technical timeout are two different outcomes.

| Scenario | Illustrative Outcome | Must Span Be Marked ERROR? |
| --- | --- | --- |
| Completed successfully | `approved` | No per example contract |
| Valid business rejection | `declined` | No in example; requires system policy |
| Incomplete due to technical fault | `technical_error` | Yes per example contract |
| Attempt failed then recovered | Final outcome depends on result | Read attempt span and parent span separately |

There is no universal rule that every non-approved outcome is a technical error. Equally, do not drop error flags on real faults just to lower displayed error rates.

### Record errors where they happen

A timed-out payment attempt may have an error child span. If a subsequent retry succeeds, the orchestration span may finish successfully per contract. Investigators need to see both retry cost and final outcome.

If the callback merely logs an error and returns `approved` even though the real operation failed, the wrapper cannot infer the truth on its own. Outcome definitions must be enforced in business logic.

### Record exception and set status have two meanings

In the example API, recording an exception adds error details while setting status marks operation state. Do not assume one API call always implies the other.

How Datadog maps status/error fields must be verified on real spans rather than relying solely on expected colors from sample code.

## 7. Choosing Tags With Investigative Value

Attributes that are commonly useful when clearly defined:

| Attribute | Question |
| --- | --- |
| `checkout.flow` | Which flow did the operation follow? |
| `checkout.outcome` | What was the final result of the unit of work? |
| Payment method group | Is behavior concentrated on one processing type? |
| Decline reason class | Is there a bounded business category to inspect? |
| Item count | Does work scale correlate with duration? |

Names outside the example should follow organization and tracer schemas. Do not attach every request field onto spans simply because the API permits it.

### 7.1. Bounded categories instead of free-form text

`decline_reason_class=validation` is easier to group than full error messages. Messages containing unique codes produce high cardinality and may expose unwanted data.

Keep authorized details in logs when needed, with proper correlation.

### 7.2. Granular identifiers are not default metric dimensions

An order ID or request ID may be needed to investigate a single case, yet does not need to become a tag on every span-generated metric.

Tracing, indexing, and metric cardinality each have separate management rules. An attribute existing on a span does not automatically mean it should serve as a grouping dimension in every downstream product.

### 7.3. Service/env/version have dedicated canonical sources

Do not override `service` or `env` per custom span with arbitrary values. Keep identities from deployment configuration via supported mechanisms.

If a custom span accidentally carries a different service name, the trace may appear to touch a new component even though the code runs inside the same application. Verify mappings before using the data on dashboards.

## 8. Using Span Events for Meaningful Milestones

Events fit selected milestones during an operation's lifecycle:

```text
checkout.validation.completed
checkout.inventory.reserved
checkout.persistence.completed
```

Record only when the milestone actually happened. Do not add a "persisted" event before persistence confirmation per contract.

### 8.1. Events do not replace child spans that have duration

If you need to know how long inventory reservation took, a properly bounded child span can be more useful than a single event.

Two start/end events provide timestamps, yet do not automatically provide all semantics, relationships, and analytics of a span. Choose the data type based on the question.

### 8.2. Bound the number of events

Do not emit one event per item in a large batch if the goal is only to record total item count. Traces can grow very large and implementations impose limits or truncation.

You can record item count along with a few key milestones. If per-item detail is needed, design a separate source or targeted scope purposefully.

### 8.3. Confirm export and display support

Tracers/APIs, exporters or bridges, intake, and UI each have support conditions. If an event does not appear, inspect the full pipeline and versions before replacing it with a timestamped tag on every request.

A span may render properly in Datadog while some event attributes do not display as expected. Document verified capabilities rather than assuming all fields are retained identically.

## 9. Custom Spans and Automatic Instrumentation

### 9.1. Avoid measuring the same operation twice

If the HTTP library already creates a span for a payment call, there is usually no need to add a custom span with the exact same boundaries and no added meaning. Business context can go on the orchestration span or another appropriate spot.

If adding a layer to represent an overall retry loop, make names and contracts explicit: the outer span covers the full retry process, and child spans represent individual attempts.

### 9.2. Do not mutate whichever span happens to be active

The active span might be an infrastructure call or a different child span than the business point you want to describe. Attaching a checkout outcome onto a database span merely because it was active can mislead readers.

Select the span that owns that semantics. When needed, create a custom span with dedicated boundaries and keep its reference safely scoped per the API.

### 9.3. Context inheritance must be verified

Inspect the resulting trace: does the custom span have the expected parent, do inner calls sit beneath it by design, and are there duplicate spans?

A structure that looks right on paper does not guarantee two instrumentation libraries coordinate as intended at runtime.

## 10. Handling Asynchronous Work and Retries

### 10.1. Do not finish a span before the work

If a submit method returns a future immediately, a synchronous span around submit measures only queueing/scheduling time, not the full task.

To measure async completion, hook end/error into completion callbacks per supported mechanisms, propagate context properly, and ensure the span ends once.

### 10.2. Context may outlive the call scope

Do not leave a request's scope open on a thread after the request returns to wait on unrelated work. That can give subsequent operations the wrong parent.

Use context propagation or span links/parenting per work semantics and support levels instead of manually passing a span object everywhere.

### 10.3. Retries must separate total from attempts

A design might look like:

```text
checkout.submit: orchestration outcome
└─ payment.authorize: payment process per contract
   ├─ attempt 1: error
   └─ attempt 2: succeeded
```

You do not have to create all layers in every application. Pick useful boundaries and let existing instrumentation supply the appropriate spans.

## 11. Sampling and Downstream Data

Custom spans/tags/events do not guarantee the trace will be retained for search. Sampling, ingestion, retention, limits, and permissions still apply.

Do not use retained custom span counts as total checkout volume unless that dataset has verified completeness or appropriate statistical methodology. Business metrics require their own contracts and pipelines when measuring scale.

If generating metrics from spans, determine which dataset the rules inspect, whether they sit before or after data selection, and which attributes serve as tags. Changing an outcome or span name can alter metric inputs.

Keep units consistent if duration is emitted across multiple signals. A numeric milliseconds field in logs does not automatically match standard span duration units across all APIs.

## 12. Verification With Known Scenarios

| Scenario | What to Observe |
| --- | --- |
| Approved | Span has right parent, `approved` outcome, completion event, reasonable duration |
| Declined | `declined` outcome per contract, not misclassified as unintended technical error |
| Synthetic exception | Permitted error details, ERROR status, and span finished |
| Early return in logic | Span still finishes via lifecycle construct |
| Recovered retry | Failed attempt has context, final outcome not conflated |
| Async | Span boundaries match chosen submit or completion target |
| Field with unique ID | Excluded from operation/resource and unintended metric tags |
| Missing event | Verify library/export/intake support and data policies |

### End-to-end steps

1. Record `service`/`env`/`version`, tracer/API versions, and test timestamp.
2. Confirm the tracing implementation works before evaluating custom code.
3. Trigger a finite set of operations with known outcomes.
4. Check Agent/collector and sending paths as needed.
5. Open the fresh trace in Datadog and verify parent, operation/resource, tags, errors, and events.
6. Cross-check logs or request responses to confirm instrumentation did not alter behavior.
7. Document sampling limits, versions, and unverified details.

Not seeing one individual trace does not prove the code failed to run; equally, one successful trace does not verify every error branch works properly.

## 13. Monitoring Overhead and Quality

After expanding instrumentation, monitor spans per request, payload size, application CPU/RAM, export latency, and dropped data if any.

An overly broad span can be hard to localize; too many tiny spans create noise. Events and attributes also incur processing costs and limits rather than serving as an unlimited arbitrary data store.

Maintain ownership over span names, outcomes, and attribute catalogs. When refactoring code, check queries, span-based metrics, or monitors relying on those names/fields.

Changing semantics should not mean quietly changing a string in code and leaving historical readers confused. Record timestamps and change scope whenever operational conclusions are affected.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Adding API without a tracing implementation | No exported data | Confirm runtime and integration path |
| Creating span without managing scope | Child relationships not as intended | Use proper current-context mechanism |
| Ending span only on success path | Span never closes on errors | Proper `finally`/completion lifecycle |
| Using IDs in operation/resource | Fragmented names, rising cardinality | Stable names and details in appropriate attributes |
| Marking every declined branch as technical error | Skewed system reliability assessment | Clear outcome/error contract |
| Assuming `recordException` alone sets all states | Errors do not map as expected | Verify status and actual error fields |
| Async span ending at submit | Measures wrong boundary | Match chosen work lifecycle |
| Emitting event per item in large batch | Heavy, unreadable traces | Bounded milestones, meaningful aggregate counts |
| Recording full exceptions/inputs uninspected | Leaks unwanted data into traces | Schema/capture policies and synthetic fixtures |

## 15. Practice Exercise: Instrumenting a Business Point

In an authorized environment:

1. Pick one blind spot in an existing trace.
2. Write the span contract: name, boundaries, parent, and outcomes.
3. Choose an API/tracer compatible with your Datadog path.
4. Create the span with full scope and lifecycle handling.
5. Add a few bounded tags tied to clear investigative questions.
6. Add two genuinely meaningful event milestones or explain why a child span is needed instead.
7. Record technical errors in the right place, separated from business declines.
8. Test approved, declined, exception, and retry/async cases if in scope.
9. Inspect the new trace and cross-check application behavior along with data limits.
10. Document owner, prohibited attributes, and downstream dependents.

This lesson is complete when custom instrumentation clarifies a business question without changing outcome semantics or breaking trace relationships. Placing spans, tags, errors, and events at the right boundaries helps Datadog connect technical execution paths with actual application work for evidence-based investigation.
