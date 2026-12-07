# Sensitive Data Policy and Series Budgets by Measurement Group

Micrometer helps Java applications record metrics to observe performance and operational health. However, every combination of meter name and tags can create a separate time series in the monitoring system. If tags contain personally identifiable information, credentials, or continuously changing values, metrics both risk exposing data and can inflate cardinality unexpectedly.

Tag design therefore requires two companion policies: a data policy defining what kinds of information are permitted in tags; and a cardinality budget defining the maximum number of time series each measurement group is allowed to generate. Policies must be applied from instrumentation design onward, reinforced at `MeterRegistry`, and monitored in operations.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrate with Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning objectives

After this lesson, you will be able to:

- Identify sensitive data and data carrying high-cardinality risk in tags.
- Build allow-lists for tag keys and values by measurement group.
- Estimate time series counts from meter count, tag dimensions, histograms, and instance count.
- Allocate cardinality budgets across HTTP, database, cache, business, and platform resource groups.
- Use `MeterFilter` to cap total meters and tag value counts.
- Design review, testing, and ongoing budget-monitoring processes.

## 1. Why must tag data be governed?

Tags are key-value pairs attached to `Meter.Id`. They allow slicing measurements along analytically useful dimensions, such as HTTP method, route template, status class, channel, or connection pool name.

For example, the `http.server.requests` meter can be classified with tags:

- `method=GET`
- `uri=/orders/{id}`
- `status=2xx`

Every tag-value combination can create a separate time series. If a `userId` tag is added and each request has a different user ID, time series counts can grow with the number of users. If tag values contain emails or tokens, that information is also transmitted to the metrics backend, dashboards, storage, and any component with corresponding read access.

Two primary risks to control:

| Risk | Cause | Consequence |
| --- | --- | --- |
| Sensitive data exposure | Tags contain personal info, account identifiers, tokens, payment data, or request payloads | Data can appear in the metrics backend, dashboards, queries, backups, or ingestion pipelines |
| High cardinality | Tags have many values or multiple dimensions combined together | Increases memory, storage capacity, ingestion cost, query latency, and monitoring system load |

Metrics cannot be treated as a store for detailed business data. Metrics should describe aggregated application behavior. Information needed to trace a specific individual or request must be handled in logging or tracing systems with appropriate authorization, data filtering, and retention policies.

## 2. Classifying data before putting it into tags

Before adding a tag, identify the data source, sensitivity level, possible value set, and query purpose. You can use these three policy categories as a starting point:

| Data category | Examples | Policy for metric tags |
| --- | --- | --- |
| Finite operational values | HTTP method, status class, channel, processing outcome | May be permitted via allow-list and cardinality limits |
| Controlled internal data | Pool name, queue name, dependency name, internal region | Permitted only with an approved catalog, finite count, and no unnecessary architecture disclosure |
| Sensitive data or personal identifiers | Email, phone number, user ID, session ID, access token, API key, cookie, card number, address, request body | Do not put in metric names, tags, descriptions, or exemplars without appropriate safeguards and approvals |

Safety policies should be based on the nature of the data, not merely the key name. A key named `customer` might contain a customer ID; a key named `value` could inadvertently contain an email or token. Inspect both the data source and how values are produced.

### Values that should not become tags

Do not use the following values as tags:

- Personal or account identifiers: email, phone number, username, user ID, customer ID.
- Session or request identifiers: session ID, request ID, correlation ID, trace ID.
- Credentials: passwords, access tokens, refresh tokens, API keys, cookies, authorization headers.
- Payment or financial data: card numbers, bank accounts, personal transaction codes, or payment data that can identify a customer.
- Dynamic content: raw URLs with IDs, query strings, exception messages, parameterized SQL, payloads, or user-supplied input.
- Uncataloged free-form values: user-uploaded filenames, arbitrary tenant names, error strings, or dynamically generated class names.

Even if a value is hashed or encrypted, it can remain a stable identifier that can be correlated across systems and still produces high cardinality. Hashing an email or user ID does not make it a safe tag. Remove the identifying dimension or replace it with an approved aggregated group.

### Metrics should retain information at an aggregated level

Instead of attaching a user ID to a meter, count events by an approved group such as `channel=web`. Instead of attaching an exception message, classify errors into a small set such as `error_type=validation`, `dependency_timeout`, or `unknown`. Instead of using concrete URLs, use route templates supplied by the framework or router.

Grouping must take place before registering the meter. Do not wait for the exporter or dashboard to sanitize sensitive data after tags have been created.

## 3. Allow-lists for tag keys and tag values

An allow-list explicitly specifies which keys are allowed and which values each key may take. This lets instrumentation authors know the boundaries before meters are created.

Example for an HTTP server:

| Tag key | Allowed values | Disallowed values |
| --- | --- | --- |
| `method` | GET, POST, PUT, PATCH, DELETE, OTHER | Arbitrary client-sent methods |
| `status` | 1xx, 2xx, 3xx, 4xx, 5xx | Unbounded non-standard error codes or status strings |
| `uri` | Route templates like `/orders/{id}`, `/health`, `/checkout` | Raw URLs, query strings, concrete IDs |
| `outcome` | SUCCESS, CLIENT_ERROR, SERVER_ERROR, UNKNOWN | Exception messages or response content |
| `exception` | A small approved error-class catalog, or NONE/OTHER | Stack traces, messages, unbounded custom class names |

Example for checkout business metrics:

| Tag key | Allowed values | Notes |
| --- | --- | --- |
| `channel` | web, mobile, partner, other | Channel source with finite set |
| `result` | success, rejected, failed, unknown | Do not use free-form failure reasons |
| `payment_method` | card, bank_transfer, wallet, other | Use method type only; no card details |
| `region` | Normalized region list | Do not use customer addresses or exact locations |

An allow-list requires an owner. When adding a new value, the requester must state the analytical purpose, maximum value count, and budget impact. Do not allow a tag to take arbitrary strings simply because the builder API accepts `String`.

### Normalizing input values

The example below coerces channel values into a finite set before using them as a tag:

```java
enum Channel {
    WEB, MOBILE, PARTNER, OTHER
}

static String metricChannel(String rawChannel) {
    if (rawChannel == null) {
        return Channel.OTHER.name().toLowerCase();
    }

    return switch (rawChannel.toLowerCase()) {
        case "web" -> "web";
        case "mobile" -> "mobile";
        case "partner" -> "partner";
        default -> "other";
    };
}
```

Instrumentation code receives only normalized values:

```java
Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .tag("channel", metricChannel(channel))
        .register(registry)
        .increment();
```

Do not put `rawChannel` into another tag for debugging purposes. If you need the original request value, record it through controlled logging or tracing mechanisms.

### Normalizing routes

For HTTP, the route tag should be a route template such as `/orders/{id}` instead of a concrete path like `/orders/839201`. Prefer obtaining the route pattern from the framework once the route is resolved. If no route template is available, map to a group such as `NOT_FOUND`, `UNMATCHED`, or `OTHER`.

Do not slice URL strings with a naive rule and assume sensitive data has been stripped. Query strings, dynamic segments, and encoded payloads can still contain personal information.

## 4. What is cardinality and how does it grow?

A meter's cardinality is the number of distinct identity combinations formed from the meter name and tag values. In a time-series system, each distinct label combination typically corresponds to a separate time series.

Suppose a meter has three tag dimensions:

- `method` has 5 values.
- `status` has 5 values.
- `uri` has 40 route templates.

The theoretical maximum label combinations is **5 × 5 × 40 = 1,000**.

Adding a `channel` tag with 4 values raises combinations to **5 × 5 × 40 × 4 = 4,000**.

A seemingly small new tag can multiply the time series count several times over. If a tag takes arbitrary values, combinations no longer have a clear bound.

### Estimating series per meter group

For a group of meters, you can estimate using the formula:

**S_group ≈ Σ(j=1..M) [(Π(i=1..n_j) C_j,i) × F_j]**

Where:

- **M** is the number of meter families in the group.
- **n_j** is the number of tag dimensions on the `j`-th meter family.
- **C_j,i** is the maximum allowed values for the `i`-th tag.
- **F_j** is the number of backend series each tag combination of that meter can generate.

This is a worst-case estimate; actual combinations may be lower if tag values do not all co-occur. For a simple `Counter` or `Gauge`, **F_j** is usually close to 1. For a classic histogram, each tag combination can emit multiple series such as buckets, sum, and count. With **B** buckets, the series count is typically at least around **B + 2**, excluding extra series depending on exporter or configuration. Summaries, percentiles, and other export formats follow their own rules, so inspect the actual backend format.

Total deployment scale also depends on instance count: **S_deployment ≈ S_per-instance × R**.

Where **R** is the number of independently scraped targets or instances. A service with 20,000 series per instance across 10 instances can produce roughly 200,000 series for the whole deployment, before counting other jobs or environments.

This formula is an estimation tool for budgeting. Actual series counts must be verified using exporter and backend data, since registries, histograms, percentiles, and naming conventions can change the final numbers.

## 5. Setting cardinality budgets by measurement group

Do not set a single global number for the entire system and let metric groups compete for it. Partition by observability domain and assign an owner to each group. The budgets below are merely illustrative examples for one service; adjust them according to routes, dependencies, histograms, instance counts, and backend capacity.

| Measurement group | Common dimensions | Series budget / instance (example) | Principles |
| --- | --- | ---: | --- |
| HTTP server | route, method, status class, outcome | 25,000 | Allow-listed route templates; no raw URLs |
| Database and connection pool | pool, operation, result | 5,000 | Pools and operations from config catalog |
| Cache | cache name, operation, result | 1,500 | Do not use cache keys or tenant IDs |
| Checkout business | channel, result, payment method | 1,000 | Finite enum values; no payment identifiers |
| Queue and worker | queue name, operation, result | 1,000 | Pre-configured queue names; no message IDs |
| JVM and process | area, state, pool | 3,000 | Leverage standard binders; avoid dynamic tags |
| External dependency | dependency, operation, result | 2,500 | Dependency is a registered service name |

Example budgets are not Micrometer defaults. Operations teams must define budgets based on observability goals, traffic levels, histogram configs, and backend costs. A group with few measurements but multi-bucket histograms can generate more series than a group with many simple Counters.

### Allocating budgets to individual tag dimensions

Within each group, specify the maximum expected values for each tag:

| Meter group | Tag key | Expected max values | Value source |
| --- | --- | ---: | --- |
| HTTP server | uri | 40 | Registered route templates |
| HTTP server | method | 6 | HTTP method allow-list |
| HTTP server | status | 5 | Status classes |
| HTTP server | outcome | 4 | Outcome enum |
| Checkout | channel | 4 | Channel enum |
| Checkout | result | 4 | Outcome enum |
| Checkout | payment_method | 4 | Method catalog |
| Database | pool | 8 | Configured pool names |
| Database | operation | 6 | SELECT, INSERT, UPDATE, DELETE, COMMIT, OTHER |

These caps help estimate the product of tag dimensions, but do not replace an overall series budget. Limiting each tag individually does not stop the product of multiple dimensions from growing large. For example, four tags with 20 values each can still yield up to **20^4 = 160,000** combinations for a single meter family.

### Allocating budgets with headroom

Do not consume the entire budget from day one. Leave headroom for new routes, new dependencies, and legitimate operational needs. You can establish:

- Target level: around 60–70% of budget.
- Warning threshold: around 80%.
- Blocking threshold: 100% of approved budget.

These percentages are governance guidelines, not technical constants. For groups that rarely change, thresholds can be tighter. For groups changing with releases, establish a process to update budgets prior to deployment.

## 6. Guardrails with MeterFilter

Micrometer provides `MeterFilter` to enforce policies when meters are registered into `MeterRegistry`. Filters can cap total meters and cap the number of values for a tag across a group of meter names.

### Limiting the number of values for a tag

The following example caps `uri` tag values for meters whose names start with `http.server.requests`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsPolicyConfiguration {

    @Bean
    MeterFilter httpUriCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                40,
                MeterFilter.deny()
        );
    }
}
```

Once distinct tag values exceed the cap, the final filter denies new meters over the threshold. This example protects the HTTP group against route templates spawning too many values. Meter names and tag keys must match the application's actual instrumentation; Spring Boot or other libraries may use different names and tags depending on version or configuration.

Separate limits can be applied to other groups:

```java
@Bean
MeterFilter checkoutChannelLimit() {
    return MeterFilter.maximumAllowableTags(
            "checkout",
            "channel",
            4,
            MeterFilter.deny()
    );
}

@Bean
MeterFilter databasePoolLimit() {
    return MeterFilter.maximumAllowableTags(
            "jdbc",
            "pool",
            8,
            MeterFilter.deny()
    );
}
```

These filters cap the value count of each key for the corresponding meter name prefix. Verify actual metric names and tag keys before shipping configurations to production.

### Limiting total meters in the registry

You can add a global cap to protect the registry from excessive meter creation:

```java
@Bean
MeterFilter registryMeterLimit() {
    return MeterFilter.maximumAllowableMetrics(5000);
}
```

This cap controls the number of registered meters in the registry. It does not equate to capping total time series at the backend. A `Timer` or histogram can export multiple series per `Meter.Id`. Therefore, combine meter limits, tag limits, and actual backend cardinality measurements.

### Understanding the limits of MeterFilter

`MeterFilter` is an additional guardrail, not a sensitive-data sanitization mechanism. If a tag contains an email, token, or user ID, a cardinality-limiting filter will not automatically strip or mask that value. The first batch of values can still be accepted and exported.

Some filters can drop or remap tags, yet you should not rely on them to handle sensitive data that is prohibited from collection. Remove or normalize data at the source before creating meters. Filters should only serve as a second line of defense to cap policy violations.

Also remember that filters run at meter registration time. Once a meter has been created, changing filters does not automatically update metadata on existing meters. Configure policies right when the registry is initialized.

## 7. Organizing policies in Spring Boot

In Spring Boot, `MeterFilter` beans can be auto-configured onto `MeterRegistry`. You can centralize policies in a single configuration class:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsPolicyConfiguration {

    @Bean
    MeterFilter httpUriCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                40,
                MeterFilter.deny()
        );
    }

    @Bean
    MeterFilter checkoutChannelLimit() {
        return MeterFilter.maximumAllowableTags(
                "checkout",
                "channel",
                4,
                MeterFilter.deny()
        );
    }

    @Bean
    MeterFilter registryMeterLimit() {
        return MeterFilter.maximumAllowableMetrics(5000);
    }
}
```

This is an illustrative example. Before using it, confirm that metric prefixes, tag keys, and value counts match the deployed Micrometer, Spring Boot, and instrumentation versions. Do not copy example thresholds verbatim into every environment.

If the application constructs its own registry, attach filters to the registry configuration before registering meters:

```java
registry.config()
        .meterFilter(MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                40,
                MeterFilter.deny()
        ));
```

Do not create a separate registry per request or per component just to enforce a budget. Components should share a registry managed by the application lifecycle so policies apply consistently.

## 8. Safe tag design per measurement group

### HTTP server

Recommended:

- `method`: HTTP method from allow-list.
- `uri`: route template, not concrete URL.
- `status`: status code or status class per consistent convention.
- `outcome`: normalized result.

Avoid:

- Raw URLs or query strings.
- User ID, session ID, request ID.
- Headers, cookies, or request bodies.
- Exception messages or stack traces.

### Database and connection pool

Use pre-configured pool names, normalized operations, and success/failure results. Do not put parameterized SQL, user-supplied schema names, connection IDs, or transaction IDs into tags.

If you need to distinguish statements, categorize by operation such as `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `OTHER`. Do not use verbatim SQL as a label.

### Cache

You can use cache name, operation, and result when the cache list is finitely configured. Do not use cache keys, user IDs, or tenant IDs as tags. Cache keys typically have massive volume and can contain sensitive business details.

### Queue and worker

You can use queue name, operation, and result if queue names come from configuration. Do not use message IDs, job IDs, payloads, user-uploaded filenames, or free-form error content.

### Checkout business domain

Use `channel`, `result`, and `payment_method` at the method-type level. Do not use card numbers, transaction IDs, customer IDs, emails, or payment tokens. When investigating a single transaction, use reference IDs inside business systems or secured tracing rather than turning them into metric labels.

### JVM and process

Prefer Micrometer's standard binders for recording memory, garbage collection, threads, and process metrics. Tags like `area`, `pool`, or `state` should have bounded value sets. Do not attach arbitrary thread names, user-created task names, or request IDs to system meters.

## 9. Testing data and cardinality policies

Tests should verify both input handling and meter registration results. Do not merely check that a Counter increments by one.

### Testing tag normalization

For the channel normalization function, verify:

- Valid values are preserved.
- Values outside the allow-list become `OTHER`.
- `null` or empty values do not throw errors and do not create new tags.
- Raw input data is not passed to the meter under a different key.

### Testing MeterFilter

You can use `SimpleMeterRegistry` to test tag caps. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MetricsCardinalityPolicyTest {

    @Test
    void deniesNewUriValuesAfterLimit() {
        var registry = new SimpleMeterRegistry();

        registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                        "http.server.requests",
                        "uri",
                        2,
                        MeterFilter.deny()
                )
        );

        Counter.builder("http.server.requests")
                .tag("uri", "/orders")
                .register(registry);

        Counter.builder("http.server.requests")
                .tag("uri", "/checkout")
                .register(registry);

        Counter.builder("http.server.requests")
                .tag("uri", "/customers")
                .register(registry);

        assertThat(registry.find("http.server.requests")
                .tag("uri", "/orders")
                .counter()).isNotNull();

        assertThat(registry.find("http.server.requests")
                .tag("uri", "/checkout")
                .counter()).isNotNull();

        assertThat(registry.find("http.server.requests")
                .tag("uri", "/customers")
                .counter()).isNull();
    }
}
```

This test demonstrates the filter denying new tag values after reaching the threshold. When applying to a project, verify the API and behavior of the Micrometer version in use. For total-meter limit filters, test both below-threshold and over-threshold scenarios separately.

Testing with `SimpleMeterRegistry` does not replace exporter testing. Also verify actual series counts at the endpoint or backend, especially for Timers, histograms, and registries with custom naming/conversion rules.

### Testing against sensitive data leakage

Create representative test inputs such as synthetic emails, fake tokens, user IDs, and URLs with query strings. Invoke the instrumentation and verify:

- Meter names contain no input data.
- Tag keys and values belong strictly to the allow-list.
- Descriptions contain no request content or identifying data.
- Exported metrics contain none of the synthetic sensitive strings.
- On invalid inputs, instrumentation uses the `OTHER` group or omits the tag dimension per policy.

Never use real customer data to test policies. Synthetic strings structured like real data can detect accidental leakage into tags.

## 10. Monitoring budgets in operations

Cardinality budgets must be monitored continuously because routes, dependencies, caches, tenants, and instrumentation can change across releases.

Monitor:

- Total active time series by job, service, and environment.
- Series count by metric group or prefix.
- Distinct value counts of critical tags such as `uri`, `pool`, `queue`, and `channel`.
- Rate of cardinality growth after each release.
- Number of meters denied by `MeterFilter`.
- Backend memory utilization and ingestion costs.

Where supported by the backend, build dashboards or alerts for budget consumption. If you only enforce limits in `MeterFilter` without observing denied meters, the application may silently lose metrics for new values. Have a mechanism to detect when filters block meters, such as internal metrics, controlled configuration logging, or deployment test checks.

A procedure when a budget is exceeded:

1. Identify the metric group and tag key driving the increase.
2. Check which route, dependency, or input data produced the new values.
3. Determine whether those values are genuinely needed for operational queries.
4. If needed, normalize or add them to the allow-list after evaluating the budget.
5. If not needed, remove the tag dimension or collapse values into `OTHER`.
6. Update tests and policy documentation before release.
7. Re-verify cardinality after deployment.

Do not raise limits merely to silence alerts. First understand the root cause and justify why the new values are necessary.

## 11. Tag change governance process

Each meter group needs an owner and a documented budget. When adding or modifying tags, reviews must answer:

| Review item | Required evidence |
| --- | --- |
| Purpose | Which query, dashboard, or alert requires the new dimension? |
| Data source | Does the tag come from an enum, route template, config, or free-form input? |
| Data classification | Does it contain personal data, secrets, or sensitive business information? |
| Cardinality | What is the max value count and product with other tags? |
| Scope | Does it apply to one meter family or the entire registry? |
| Export | Do histograms, percentiles, or exporters multiply the series count? |
| Testing | Are there tests for allow-lists, limit overflow, and sensitive data? |
| Owner | Who is accountable when the budget is exceeded? |

A new tag must have a concrete operational rationale. If you cannot point to the specific query or decision requiring that tag, do not add it.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting emails or user IDs in tags | Exposes personal data and causes high cardinality | Remove identifiers; keep only aggregated counts |
| Hashing user IDs for use as tags | Values can still be linked and counts remain high | Do not use hashed identifiers as tags |
| Using raw URLs as `uri` | Every resource ID creates a new series | Use route templates |
| Using exception messages as error tags | Error content may contain sensitive data and is unbounded | Map to a finite error category |
| Limiting only value counts per tag | The product across dimensions can still be huge | Estimate and monitor budgets by combinations |
| Limiting only total Meter count | Histograms can generate many series for one meter | Check series at the backend |
| Raising limits when meters get denied | Can mask flawed tag design | Investigate the source and purpose of new values |
| Testing only Counter names and counts | Misses data leaks or cardinality spikes | Test allow-lists, filters, and exported data |
| Configuring filters only after meters register | Existing meters may bypass the new policy | Configure filters before registering meters |

## Conclusion

Tags should contain only necessary analytical dimensions with clear data sources and controlled value sets. Personal data, credentials, request identifiers, and raw inputs do not belong in metric labels. Hashing or renaming those values does not eliminate privacy and cardinality risks.

Cardinality budgets must be calculated per measurement group, accounting for tag dimension products, meter families, histograms, and instance counts. `MeterFilter` provides registry-level guardrails; allow-lists and source normalization remain the primary defense. Combining reviews, testing, and backend monitoring preserves the observability value of metrics without incurring unexpected costs or data risks.