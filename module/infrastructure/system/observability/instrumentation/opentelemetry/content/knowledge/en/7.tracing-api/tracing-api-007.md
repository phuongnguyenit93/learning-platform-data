# Recording Attributes with Typed Keys

## Learning objectives

After this lesson, learners can:

- Explain the role of `AttributeKey<T>` and `Attributes` in OpenTelemetry Java.
- Choose the appropriate string, boolean, long, double, or array type for an attribute.
- Declare shared keys as typed constants.
- Record attributes on spans, span events, links, metric measurements, and log records.
- Design consistent attribute names, control cardinality, and avoid sensitive data.
- Test attribute types and values before exporting telemetry via OTLP.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. In a trace, attributes add information about requests, database operations, messages, or business logic so operators understand what happened.

An application might record `order.id` as a string in one service and as an integer in another service. The backend then receives two data types for the same attribute name, causing difficulty when filtering, querying, or aggregating. OpenTelemetry Java provides `AttributeKey<T>` to declare key names bound to a data type, keeping source code more consistent and catching certain errors at compile time.

## 1. Attribute and AttributeKey

An attribute is a key-value pair describing a characteristic of telemetry. Examples:

```text
http.request.method = "POST"
http.response.status_code = 201
app.order.is_priority = true
app.order.processing.duration = 0.245
```

In OpenTelemetry Java, `AttributeKey<T>` represents an attribute name together with a value type `T`. `T` tells the API the expected data type when writing values.

| Java type in AttributeKey | Attribute type | Example |
|---|---|---|
| `AttributeKey<String>` | String | `http.request.method = "POST"` |
| `AttributeKey<Boolean>` | Boolean | `app.order.is_priority = true` |
| `AttributeKey<Long>` | 64-bit Integer | `http.response.status_code = 201L` |
| `AttributeKey<Double>` | 64-bit Floating-point | `app.order.risk_score = 0.82` |
| `AttributeKey<List<String>>` | String array | `app.validation.rules = ["address", "sku"]` |
| `AttributeKey<List<Long>>` | 64-bit integer array | `app.retry.delays_ms = [100L, 250L]` |
| `AttributeKey<List<Boolean>>` | Boolean array | `app.validation.results = [true, false]` |
| `AttributeKey<List<Double>>` | Floating-point array | `app.sample.values = [0.1, 0.5]` |

OpenTelemetry attributes support scalar values and homogeneous arrays. Do not pass arbitrary objects, JPA entities, DTOs, nested maps, or exception objects directly as attribute values. Convert them into simple, meaningful values with clear types.

## 2. Declaring typed keys

Declare shared keys as `static final` so classes across the application reuse the same names and types.

```java
import io.opentelemetry.api.common.AttributeKey;

public final class OrderAttributes {
    private OrderAttributes() {}

    public static final AttributeKey<String> CHANNEL =
        AttributeKey.stringKey("app.order.channel");

    public static final AttributeKey<Long> ITEM_COUNT =
        AttributeKey.longKey("app.order.item_count");

    public static final AttributeKey<Boolean> PRIORITY =
        AttributeKey.booleanKey("app.order.is_priority");

    public static final AttributeKey<Double> RISK_SCORE =
        AttributeKey.doubleKey("app.order.risk_score");
}
```

Common factory methods include:

- `AttributeKey.stringKey(name)` creates a String key.
- `AttributeKey.booleanKey(name)` creates a Boolean key.
- `AttributeKey.longKey(name)` creates a 64-bit integer key.
- `AttributeKey.doubleKey(name)` creates a 64-bit floating-point key.
- `AttributeKey.stringArrayKey(name)`, `longArrayKey(name)`, `booleanArrayKey(name)`, and `doubleArrayKey(name)` create keys for homogeneous arrays.

Example using declared keys:

```java
span.setAttribute(OrderAttributes.CHANNEL, channel);
span.setAttribute(OrderAttributes.ITEM_COUNT, (long) items.size());
span.setAttribute(OrderAttributes.PRIORITY, priority);
span.setAttribute(OrderAttributes.RISK_SCORE, riskScore);
```

If a value incompatible with the key's type is passed, the Java compiler typically catches the error. For example, `AttributeKey<Long>` will not accept a `String`. This reduces bugs caused by inconsistent key names and value types across multiple places.

### 2.1. Why use shared keys?

Declaring keys in one place helps:

- Avoid typos when repeating attribute names.
- Keep data types consistent across classes and services.
- Centralize documentation about the meaning of attributes.
- Make it easy to find where attributes are written, tested, and modified.
- Reduce the risk of the same key being used with different types.

You do not need one class holding every key in the system. You can organize them by domain such as `HttpAttributes`, `OrderAttributes`, `PaymentAttributes`, or by the module owning the attributes.

### 2.2. Data types do not replace semantic conventions

`AttributeKey<Long>` indicates that the value is a 64-bit integer; it does not prove the key name or value meaning conforms to semantic conventions. For instance, HTTP status codes must use the name and type defined by the applicable HTTP conventions version. Before declaring a standard key yourself, check whether instrumentation or semantic conventions already provide the corresponding attribute.

For application-specific attributes, use a custom namespace such as `app.order.channel` or `app.payment.provider`. Avoid inventing arbitrary names that collide with standard attributes while having different meanings.

## 3. Choosing the right data type

### 3.1. String

Use String for names, states, operation types, route templates, or categorical values with a clear set of choices.

```java
private static final AttributeKey<String> PAYMENT_METHOD =
    AttributeKey.stringKey("app.payment.method");

span.setAttribute(PAYMENT_METHOD, "card");
```

Do not use String for every value merely out of convenience. Attributes that represent numbers or booleans are easier to query and aggregate when recorded with the proper type.

### 3.2. Boolean

Use Boolean for true/false states, such as whether an order is prioritized or whether an operation was retried.

```java
private static final AttributeKey<Boolean> RETRIED =
    AttributeKey.booleanKey("app.request.retried");

span.setAttribute(RETRIED, retryCount > 0);
```

Avoid recording strings `"true"` or `"false"` when the attribute's meaning is boolean. Boolean allows backends to filter and display the data type properly.

### 3.3. Long

Use `long` for counts, sizes, attempt counts, or integer codes. A Java `int` can be widened to `long` when recording an attribute.

```java
private static final AttributeKey<Long> RETRY_COUNT =
    AttributeKey.longKey("app.request.retry_count");

span.setAttribute(RETRY_COUNT, (long) retryCount);
```

OTel integer attributes use 64-bit integers. If a domain uses large integers, keep the `long` type from the source rather than converting to String.

### 3.4. Double

Use `double` for scores, ratios, or floating-point measurements when the attribute describes a span/log. For measurements over time or quantities needing aggregation, consider using a metric instrument instead of only attaching an attribute.

```java
private static final AttributeKey<Double> FRAUD_SCORE =
    AttributeKey.doubleKey("app.payment.fraud_score");

span.setAttribute(FRAUD_SCORE, 0.82d);
```

Do not use `double` to represent monetary values requiring exact decimal precision. If you need to record monetary amounts, consider storing an integer in the smallest currency unit along with the currency code, e.g. `amount_minor=12500L` and `currency=VND`, with the unit convention clearly documented.

### 3.5. Array

Use arrays when an attribute genuinely represents a list of values of the same type, such as a list of validation codes or enabled feature flags.

```java
import java.util.List;
import io.opentelemetry.api.common.AttributeKey;

private static final AttributeKey<List<String>> VALIDATION_RULES =
    AttributeKey.stringArrayKey("app.validation.rules");

span.setAttribute(VALIDATION_RULES,
    List.of("address_present", "sku_valid", "stock_available"));
```

Lists should have bounded size and stable semantics. Do not record entire lists of user IDs, order IDs, or request payloads into array attributes. Prefer short lists of controlled categorical codes.

## 4. Attributes collection

When you need to construct multiple attributes together, OpenTelemetry Java provides `Attributes` as an immutable collection of key-value pairs.

```java
import io.opentelemetry.api.common.Attributes;

Attributes attributes = Attributes.builder()
    .put(OrderAttributes.CHANNEL, channel)
    .put(OrderAttributes.ITEM_COUNT, (long) items.size())
    .put(OrderAttributes.PRIORITY, priority)
    .build();
```

`Attributes.builder()` is where pairs are added or updated. `build()` produces the collection to attach to a span event, link, or an API accepting `Attributes`.

Example adding an event to a span:

```java
span.addEvent("order.validated", attributes);
```

An Attributes collection is useful when a group of attributes together describes an event or link. For a single attribute on a span, you can call `span.setAttribute(key, value)` directly.

### 4.1. Immutability and reuse

Once built, `Attributes` is an immutable collection. You can reuse a collection if the values are truly identical and contain no per-request varying data. Do not store an `Attributes` containing request IDs, user IDs, or request-specific values in a static variable shared across requests.

For array attributes, prefer immutable lists such as `List.of(...)` and do not mutate the list after recording. Never use a single mutable list shared across multiple requests.

### 4.2. Handling duplicate keys

Within one collection, avoid adding the same key multiple times with different values. If you need to update a value, create a new collection or determine the final value before building. Also avoid using the same key name with different data types across write sites.

## 5. Recording attributes on Spans, Events, and Links

### 5.1. Span attributes

A span describes a unit of work in a trace. Attributes add information that helps classify or diagnose the span.

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute(OrderAttributes.CHANNEL, channel);
    span.setAttribute(OrderAttributes.ITEM_COUNT, (long) items.size());
    orderService.create(items);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

The keys in the example are application-specific attributes. If a span describes HTTP, database, or messaging, prefer the corresponding semantic conventions instead of inventing replacements for standard fields.

### 5.2. Event attributes

An event marks a meaningful point in time during a span's lifecycle. For example, an order-processing span can record an `order.validated` event with attributes describing the validation result.

```java
private static final AttributeKey<String> VALIDATION_RESULT =
    AttributeKey.stringKey("app.order.validation_result");

Attributes validationAttributes = Attributes.builder()
    .put(OrderAttributes.ITEM_COUNT, (long) items.size())
    .put(VALIDATION_RESULT, "passed")
    .build();

span.addEvent("order.validated", validationAttributes);
```

Events should represent noteworthy milestones, not replace continuous log lines. Do not record full input payloads into events.

### 5.3. Link attributes

A span link represents a relationship between the current span and another span context without necessarily being a parent-child relationship. Link attributes can describe the reason or type of link.

```java
Attributes linkAttributes = Attributes.builder()
    .put(AttributeKey.stringKey("app.message.relation"), "batch_member")
    .build();

Span span = tracer.spanBuilder("orders.batch.process")
    .addLink(messageContext, linkAttributes)
    .startSpan();
```

The example assumes `messageContext` is a valid `SpanContext` extracted or stored from the message. Links are useful when a batch processes multiple messages or when asynchronous work has multiple input sources.

## 6. Attributes in Metrics and Logs

### 6.1. Metric measurement attributes

Metric attributes become dimensions for grouping and aggregating measurements. Therefore, pay close attention to cardinality.

```java
private static final AttributeKey<String> ORDER_CHANNEL =
    AttributeKey.stringKey("app.order.channel");

LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of successfully created orders")
    .setUnit("{order}")
    .build();

ordersCreated.add(1, Attributes.of(ORDER_CHANNEL, channel));
```

If `channel` only has a few values such as `web`, `mobile`, `store`, this dimension can be appropriate. Do not add `order.id` or `user.id` as metric attributes because each distinct value can create a new time series.

### 6.2. Log record attributes

Log records can carry attributes describing an event, such as payment type or result code. When using the OpenTelemetry Logs API, typed keys also help unify log structure.

```java
logger.logRecordBuilder()
    .setBody("Payment authorization completed")
    .setAttribute(AttributeKey.stringKey("app.payment.provider"), "bank-a")
    .setAttribute(AttributeKey.booleanKey("app.payment.approved"), true)
    .emit();
```

The example illustrates the Logs API; `logger` must be obtained from a configured OpenTelemetry LoggerProvider. If the application uses SLF4J/Logback and the Collector gathers stdout, use structured logging and appropriate mapping. Trace ID/span ID in MDC are context correlation; do not confuse them with Resource attributes.

### 6.3. Same meaning, multiple signals

An attribute like `app.order.channel` can appear on spans, metrics, and logs if there is a clear purpose. However, sharing the same name and type does not mean it must be recorded everywhere. Choose signals based on the question to answer:

- Span: what characteristics did a specific request or operation have?
- Metric: which dimensions are needed for grouping and aggregation?
- Log: what specific event happened and what details are needed for investigation?

## 7. Key names and semantic conventions

Attribute names should be stable, understandable, and consistent across services. For custom attributes, use an application or domain namespace to avoid collisions.

Examples:

| Key name | Type | Meaning |
|---|---|---|
| `app.order.channel` | String | Order creation channel. |
| `app.order.item_count` | Long | Number of items in the order. |
| `app.order.is_priority` | Boolean | Whether the order is prioritized. |
| `app.payment.risk_score` | Double | Risk score per application model. |
| `app.validation.rules` | Array of String | Applied validation rule codes. |

For standard attributes such as HTTP method, response status, database system, or messaging destination, use the right version of semantic conventions. Instrumentation libraries or semantic convention artifacts may provide typed key constants; class and package names depend on the artifact version.

Do not create multiple keys differing only in spelling, such as `order.channel`, `app.order.channel`, and `orderChannel` representing the same concept. Standardize on a single name and document its data type.

## 8. Cardinality and sensitive data

Data type alone does not determine whether an attribute is safe for metrics. A `Long` such as user ID can still have very high cardinality; a String such as HTTP method can have low cardinality.

| Attribute | Typical cardinality | Recommendation |
|---|---|---|
| HTTP method | Low | Suitable for spans and metrics. |
| Route template | Low to moderate if normalized | Use route template, avoid raw path. |
| Order channel | Low if finite value set | Can be used as a metric dimension. |
| HTTP status code | Low | Suitable per conventions. |
| Request ID | Very high | Do not use as a metric dimension; record on trace/log only when needed. |
| User ID | Very high and potentially sensitive | Avoid collecting or apply strict policies. |
| Email/token | Sensitive | Do not record in telemetry. |
| Exception message | Potentially very high and contains data | Do not use as a metric attribute; filter before recording to log/trace. |

Before recording an attribute, ask: is this value needed for investigation, does it have a bounded value set, does it contain sensitive data, and which signal does it belong to? Collector processors can filter data, but they do not replace source-level control.

## 9. Common data type mistakes

### 9.1. One key written with multiple types

For example, one service records `app.order.item_count` as `Long`, while another records the same key as String `"5"`. The backend may be unable to aggregate or query consistently. Define keys and types in a shared library or schema specification.

### 9.2. Using String for numbers or Booleans

Recording `"503"` instead of integer `503`, or `"false"` instead of Boolean `false`, reduces type-aware filtering and aggregation capabilities. Choose the type matching the field's semantics.

### 9.3. Using Double for numbers needing exact precision

Binary floating-point numbers may not accurately represent exact decimal values. For currency or values requiring exactness, use integers in the smallest unit or another clearly documented convention.

### 9.4. Recording arbitrary objects

Do not call `toString()` on a large DTO and put the entire string into an attribute. That creates hard-to-query payloads, risks leaking data, and inflates span size. Select a few meaningful fields and convert them into supported scalar/array types.

### 9.5. Heterogeneous arrays

An array attribute must contain elements of the same type. Do not mix String, Long, and Boolean in the same list. If you need to describe multiple types of information, use separate keys.

## 10. Testing Attributes in Java

Tests should verify name, type, and value—not merely check that a span exists.

### 10.1. Unit tests with an in-memory exporter

For manual instrumentation, you can use `InMemorySpanExporter` and testing SDK utilities to capture spans. After ending a span, check:

- The span has the right name and kind.
- Attribute keys appear with the right values.
- String, Boolean, Long, Double, and arrays preserve their expected types.
- Event/link attributes are attached in the right places.
- No key is written with a different type on another code branch.
- No unexpected sensitive data or high-cardinality values are present.

The exact method names for accessing data from the exporter/test API can vary by version; use an `opentelemetry-sdk-testing` version compatible with the project's SDK.

### 10.2. Testing metrics

Use a metric reader or exporter in tests to verify metric name, instrument type, unit, and data point attributes. Specifically check the number of dimension combinations when running with varied inputs.

### 10.3. Testing logs

If using the OpenTelemetry Logs SDK, check body, severity, timestamp, Resource, and typed attributes. If using structured logging via stdout, validate the JSON/log schema before the Collector ingests the data.

### 10.4. Cross-service compatibility testing

Send a request traversing at least two services and confirm shared attributes have the same name, type, and meaning. Check that dashboards or backend queries can filter on the same key without manual type casting.

## 11. Workflow for designing typed attributes

1. **Identify the observability question.** The attribute must help answer a question about a request, operation, or event.
2. **Check semantic conventions.** If a standard key already exists, use the convention's exact name and type.
3. **Choose a namespace for custom attributes.** For example `app.order.*` or `app.payment.*`.
4. **Choose the data type.** Use String, Boolean, Long, Double, or a homogeneous array matching the semantics.
5. **Declare shared `AttributeKey<T>` constants.** Place keys in the owning module and reuse them across instrumentation.
6. **Pick the right signal.** Do not put every detail into metrics; do not use spans instead of event logs.
7. **Evaluate cardinality and privacy.** Remove unnecessary IDs or sensitive data.
8. **Test emitted telemetry.** Verify key, type, value, Resource, scope, and backend schema.

## 12. Common misconceptions

- **`AttributeKey<T>` is just a name constant.** It also binds the name to an expected value type.
- **Right type means right semantic convention.** Type is only one part; name and meaning must still match conventions.
- **All numbers should be Double.** Counts and integer codes should use Long; floating-point measurements consider Double.
- **Long IDs are safe as metric dimensions because they are not Strings.** Cardinality depends on the number of distinct values, not the type.
- **An Attributes collection can be mutated after build.** `Attributes` is an immutable collection; create a new collection when different data is needed.
- **Arbitrary objects or maps can be placed in attributes.** Only supported scalar and array types are allowed; convert objects selectively into simple fields.
- **The same key can carry different types across services.** A unified schema across services is required for reliable querying.

## 13. Self-assessment checklist

- [ ] I can explain `AttributeKey<T>` and `Attributes`.
- [ ] I choose the right String, Boolean, Long, Double, or homogeneous array type.
- [ ] I declare shared keys as typed constants.
- [ ] I use semantic conventions for standard attributes.
- [ ] I use a dedicated namespace for custom business attributes.
- [ ] I record attributes in the right place on spans, events, links, metrics, or logs.
- [ ] I control cardinality and exclude sensitive data.
- [ ] I do not pass arbitrary objects or heterogeneous arrays.
- [ ] I test attribute names, types, and values.
- [ ] I verify services sharing a key use the same type and meaning.

## Conclusion

`AttributeKey<T>` lets Java applications bind an attribute name to an expected data type, while `Attributes` groups key-value pairs into a collection usable on span events, links, and other telemetry APIs. Using centrally declared typed keys reduces typos and type mismatches across classes. Still, data typing is only part of the design: names and semantics must follow semantic conventions, metric dimensions must keep appropriate cardinality, and sensitive data must be excluded. When attribute schemas are tested and shared consistently, traces, metrics, and logs become easier to query and correlate in Java/Spring Boot systems.
