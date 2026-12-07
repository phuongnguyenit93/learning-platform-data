# Keeping Tag Key Sets Consistent Across Meters with the Same Name

In Micrometer, tags turn a meter into series of measurements along classification dimensions. For a given meter name, registrations must follow a **stable tag-key contract**: the same keys, the same spelling, and the same semantics. Tag values can vary per measurement, but the key structure must remain consistent across every code branch that creates that meter.

For example, the meter **orders.process** can be classified by **operation**, **result**, and **channel**. Both successful and failed executions still provide all three keys; only the **result** value changes. If the success branch only sends **result**, while the failure branch also sends **exception**, the same meter name will have two different label structures. Some registries or backends accept differing meter IDs, but systems like Prometheus require series within the same metric family to share the exact same set of label names. An unstable schema can cause registration or export failures and make queries and dashboards hard to maintain.

## 1. Distinguishing meter name, tag keys, and tag values

A meter is identified by its name, meter type, and associated tags. The name describes the quantity measured; tag keys describe classification dimensions; tag values identify a specific group within each dimension.

| Component | Example | Meaning |
|---|---|---|
| Meter name | **orders.process** | Order processing count |
| Tag key | **operation** | Operation type |
| Tag value | **create**, **cancel** | Specific operation group |
| Tag key | **result** | Processing outcome |
| Tag value | **success**, **failure**, **rejected** | Outcome group |
| Tag key | **channel** | Intake channel |
| Tag value | **web**, **mobile**, **batch** | Channel group |

You can picture this structure as a data table: the meter name is the measurement, tag keys are the grouping columns, and tag values are cell data in each column. The column set should stay stable so series can be compared and aggregated together.

**Tag keys** and **tag values** play different roles:

- Tag keys belong to the meter's schema. For a given meter name, the key set must remain fixed.
- Tag values vary with runtime activity, but should come from a finite, meaningful value set.
- Adding or omitting a key in one code branch alters the schema.
- Adding a new value to an existing key expands time series count, but does not alter the key set.

The key set is a set; the order in which tag pairs are passed should not carry meaning. What must be consistent are the exact key names and their semantics.

## 2. Why do meters with the same name need the same key set?

Meter names are typically used to group data into a single logical measurement. When meters sharing a name have differing schemas, the ingestion system must handle series with mismatched structures.

Common consequences include:

- **Backend incompatibility**: some backends require metrics with the same name to share the same set of label names. Prometheus is a prime example.
- **Complex queries**: dashboards have to handle series with differing labels, making query expressions hard to read and reuse.
- **Missing data on filters**: queries filtering on a key present in only one branch can omit the remaining series.
- **Difficult alerting**: alert rules based on an inconsistently present dimension yield inconsistent results.
- **Harder maintenance**: modifying one business branch can inadvertently alter the metrics schema across the application.

With the same name, keep the measurement semantics consistent too. Do not use **orders.process** to count orders in one place and measure duration in another, or reuse the same name for incompatible units. If the measured quantity, meter type, or unit changes fundamentally, design an appropriate separate meter name.

## 3. Designing the schema before registering meters

Before writing instrumentation, define the meter name and required tag key set. Every key must answer a specific operational question.

For example, with **orders.process**:

| Tag key | Meaning | Suggested value set |
|---|---|---|
| **operation** | Business operation | **create**, **update**, **cancel** |
| **result** | Processing outcome | **success**, **failure**, **rejected**, **unknown** |
| **channel** | Intake source | **web**, **mobile**, **batch**, **unknown** |
| **error_type** | Classified error group | **none**, **validation**, **dependency**, **timeout**, **other** |

If all four dimensions are needed, every registration of **orders.process** must supply all four keys. When there is no error, **error_type** can take the value **none**. When the channel cannot be determined, use **unknown**. These placeholder values must be agreed upon upfront so all call sites use them identically.

Do not add a key only when data happens to be present. Instead, keep the key present and represent the non-applicable state with a meaningful value such as **none** or **not_applicable**. Choose a single value for each scenario and use it consistently.

### Choosing keys by operational question

A good tag key groups measurements along a useful dimension:

- **operation** compares business operations.
- **result** calculates success and failure rates.
- **channel** identifies channels with high error rates or latency.
- **error_type** distinguishes error categories without putting specific error messages into metrics.

Do not put per-request, user, or order identifiers or URLs containing IDs into tags. Values like request ID and order ID are useful for trace investigation, but unsuitable as metric dimensions because value counts grow with traffic.

## 4. Faulty example: each branch creates a different key set

The following snippet creates meters with the same name but mismatched tag structures:

~~~java
if (exception == null) {
    registry.counter(
        "orders.process",
        "result", "success"
    ).increment();
} else {
    registry.counter(
        "orders.process",
        "result", "failure",
        "exception", exception.getClass().getSimpleName()
    ).increment();
}
~~~

The success branch has only the **result** key. The failure branch has two keys: **result** and **exception**. The meter name is the same, yet the key sets differ. Moreover, the **exception** value depends on the concrete exception class; if the application throws many exception types, series counts can grow and the schema becomes hard to manage.

One backend may reject the second meter because its label names do not match the already registered metric family. Another backend may accept both forms, forcing dashboards and queries to handle two distinct structures. Both indicate instrumentation that needs standardization.

## 5. Correct example: every branch uses the same key set

You can create a shared helper method to register the meter, forcing every business branch through the same schema:

~~~java
public final class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String result,
            String channel,
            String errorType) {

        registry.counter(
            "orders.process",
            "operation", "create",
            "result", normalizeResult(result),
            "channel", normalizeChannel(channel),
            "error_type", normalizeErrorType(errorType)
        ).increment();
    }

    private String normalizeResult(String value) {
        if ("success".equals(value) || "failure".equals(value)
                || "rejected".equals(value)) {
            return value;
        }
        return "unknown";
    }

    private String normalizeChannel(String value) {
        if ("web".equals(value) || "mobile".equals(value)
                || "batch".equals(value)) {
            return value;
        }
        return "unknown";
    }

    private String normalizeErrorType(String value) {
        if ("none".equals(value) || "validation".equals(value)
                || "dependency".equals(value) || "timeout".equals(value)
                || "other".equals(value)) {
            return value;
        }
        return "other";
    }
}
~~~

Every call to **record** registers the meter with keys **operation**, **result**, **channel**, and **error_type**. Normalization functions coerce inputs into the defined value sets. This prevents arbitrary values from exceptions, requests, or external inputs from becoming tags.

Usage example:

~~~java
try {
    orderService.create(command);
    orderMetrics.record("success", command.channel(), "none");
} catch (ValidationException exception) {
    orderMetrics.record("rejected", command.channel(), "validation");
} catch (TimeoutException exception) {
    orderMetrics.record("failure", command.channel(), "timeout");
} catch (RuntimeException exception) {
    orderMetrics.record("failure", command.channel(), "other");
    throw exception;
}
~~~

All branches use the same recording method. Tag keys do not depend on exception type or outcome. The values **success**, **rejected**, **failure**, **validation**, **timeout**, and **other** belong to controlled value sets.

In production code, prefer enums or domain types for known values rather than passing arbitrary strings. Normalization acts as the last line of defense when inputs originate from untrusted sources or may be absent.

## 6. Placeholder values when data is absent

Some classification dimensions lack a value in every case. For instance, an internal operation may have no channel, or a successful execution has no error.

Handle this consistently according to agreed rules:

| Scenario | Recommended tag value | Notes |
|---|---|---|
| Unknown intake channel | **unknown** | Dimension applies, but value could not be determined |
| Dimension does not apply | **not_applicable** | Not meaningful for this operation |
| Successful processing, no error | **none** | No error category |
| Error occurred, unclassified | **other** | Error present, outside defined categories |
| Missing data due to input error | **unknown** | Do not create a separate schema by omitting the key |

Do not arbitrarily mix **null**, empty strings, **unknown**, **none**, and **not_applicable** for the same meaning. These values can create separate series, fragmenting measurements and causing query confusion.

Also avoid turning placeholder values into containers for free-form content. For example, do not put verbatim error messages into **error_type**. Classify messages into a finite group such as **validation**, **dependency**, **timeout**, or **other**.

## 7. Keeping keys consistent across multiple call sites

In an application, the same meter may be recorded from controllers, services, message consumers, or background jobs. If each place picks keys independently, the schema easily drifts.

Apply these rules:

1. Document meter names and tag key sets in a shared specification or convention class.
2. Centralize meter creation in a shared instrumentation component or factory method.
3. Define constants for meter names and tag keys to prevent typos.
4. Normalize values via enums or bounded classification functions.
5. Write tests covering every meter-registration branch to verify the key set.
6. When adding a new dimension, update all call sites together and evaluate impact on the backend, dashboards, queries, and alerts.

Example constant declarations:

~~~java
public final class OrderMetricNames {

    public static final String PROCESS = "orders.process";

    public static final String OPERATION = "operation";
    public static final String RESULT = "result";
    public static final String CHANNEL = "channel";
    public static final String ERROR_TYPE = "error_type";

    private OrderMetricNames() {
    }
}
~~~

Constants help call sites use identical key names. However, constants alone do not guarantee schema consistency if each site still decides which keys to attach. Best practice combines constants with a shared recording API where all required parameters must be passed.

## 8. Common tags and their impact on the schema

Micrometer allows configuring common tags on `MeterRegistry`. These tags are added to meters in the registry, typically for shared dimensions such as `service`, `environment`, or `region`.

Spring configuration example:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> commonTags(Environment environment) {

    return registry -> registry.config().commonTags(
        "service", environment.getProperty("spring.application.name", "application"),
        "environment", environment.getProperty("app.environment", "unknown")
    );
}
~~~

Common tags become part of the exported schema. Therefore:

- Configure common tags centrally before meters are registered.
- Keep the same set of common tag keys across registries exporting the same metric family.
- Do not add a common tag only in one branch or one instance if the backend requires a uniform label schema.
- Do not collide common tag keys with keys declared by individual meters.
- Choose only genuinely needed common dimensions; each new dimension can multiply time series counts.

In multi-instance environments, clearly distinguish tags representing shared application dimensions from tags describing individual instances. Attaching instance identifiers may be necessary for certain operational purposes, but account for instance count, deployment lifecycle, and backend query capacity. Regardless of configuration, keys must remain stable within a metric name's scope.

## 9. Enforcing schema at the registry and backend

Design at the call site is the primary control. You can add `MeterFilter` or backend validation as a guardrail to cap meter counts, strip unnecessary tags, or reject configurations exceeding limits.

Control layers serve different purposes:

| Layer | Responsibility | Limitations |
|---|---|---|
| Shared instrumentation API | Enforce keys and normalize values | Depends on all call sites using the shared API |
| Unit tests | Detect branches registering meters with missing or extra keys | Cover only tested branches |
| MeterFilter | Limit, drop, or transform specific meters/tags by config | Does not replace clear schema design at the business level |
| Registry/backend | Enforce naming, type, and label constraints of ingestion system | Behavior varies across implementations |

Do not rely on the backend to automatically fix an inconsistent schema. If the backend rejects data, measurements may fail to export. If the backend silently normalizes or drops certain tags, data semantics can be altered. Maintain the tag contract where meters are created and verify the actual output.

## 10. Testing tag key sets

You can use `SimpleMeterRegistry` to create meters in memory and verify that all meters with the same name share the exact same key set.

~~~java
@Test
void metersWithSameNameUseTheSameTagKeys() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {

        registry.counter(
            "orders.process",
            "operation", "create",
            "result", "success",
            "channel", "web",
            "error_type", "none"
        ).increment();

        registry.counter(
            "orders.process",
            "operation", "create",
            "result", "failure",
            "channel", "batch",
            "error_type", "timeout"
        ).increment();

        Set<Set<String>> keySets = registry.getMeters().stream()
            .filter(meter ->
                "orders.process".equals(meter.getId().getName()))
            .map(meter -> meter.getId().getTags().stream()
                .map(Tag::getKey)
                .collect(Collectors.toCollection(TreeSet::new)))
            .collect(Collectors.toSet());

        assertEquals(
            Set.of(Set.of("channel", "error_type", "operation", "result")),
            keySets
        );
    }
}
~~~

This test collects the key sets of every meter named **orders.process** into a set of sets, then asserts there is exactly one schema. It detects any branch registering the meter with a different key set. In real projects, close the registry in a try-with-resources block or test cleanup hook so resources are always released even if an assertion fails.

Beyond testing the key set, verify:

- All tag values belong to allowed value sets.
- Missing values are replaced with **unknown**, **none**, or **not_applicable** per convention.
- No request IDs, user IDs, order IDs, or free-form error messages appear in metric tags.
- Common tags appear uniformly across comparable meters.
- The target registry can register and export the meters without schema errors.
- Dashboards and queries still work after adding or modifying tags.

## 11. When the tag schema needs to change

Once dashboards, alerts, and queries depend on a metric name and its key set, changing the schema is a data contract change. For example, adding the **payment_method** key to **orders.process** must be treated as a change impacting all consumers of the metric.

Before rolling out, determine:

1. Does the new key answer a genuinely needed operational question?
2. Is the value set finite and controlled?
3. Have all places creating meters with the same name been updated?
4. Will instances running concurrently during a rolling deployment emit differing schemas?
5. Do dashboards, queries, alerts, and storage pipelines need updates?

If the backend requires a fixed label schema, running old and new versions side by side can cause the same metric name to emit two different key sets. When a change cannot be rolled out synchronously, consider creating a new metric name for the new schema, migrating dashboards and alerts along a timeline, and retiring the old metric once consumers have switched. Do not add a **schema_version** tag merely to paper over differing key sets; a version key also increases series counts and does not resolve backend label-name constraints.

## 12. Checklist per meter name

Before putting a meter into service, confirm:

- [ ] The meter name represents a single, consistent quantity and meaning.
- [ ] Meters with the same name share the same measurement type and compatible units.
- [ ] The tag key set is explicitly defined and invariant across branches.
- [ ] All call sites use identical spelling and meaning for each key.
- [ ] Tag values come from finite sets or are normalized into bounded groups.
- [ ] Missing or non-applicable cases have consistent placeholder values.
- [ ] Per-request, user, or order identifiers and free-form error messages are excluded from tags.
- [ ] Common tags are configured centrally and do not conflict with per-meter tags.
- [ ] Unit tests check the key set across all meters with the same name.
- [ ] The target registry/backend accepts the schema and exports data properly.

Consistent tag key sets allow a metric name to maintain a stable data contract from Java code through the registry to the monitoring system. Design keys upfront, control values, share a recording API, and test business branches. As a result, metrics can be aggregated, queried, and alerted on reliably as the application evolves.