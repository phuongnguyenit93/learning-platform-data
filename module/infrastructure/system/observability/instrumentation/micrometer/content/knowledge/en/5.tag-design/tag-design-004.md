# Normalizing URI, Status, and Error Type into Controlled Value Sets

## Objective

An HTTP metric typically needs to show which endpoint a request hit, what status it finished with, and why it failed. This information helps operations teams identify slow endpoints, see which request groups have rising error rates, and pinpoint which downstream dependency is failing.

If raw URIs, status codes, or exception names from requests are put directly into tags without control, every new value can create another meter and time series. For example, URIs such as `/orders/10001`, `/orders/10002`, and `/orders/10003` actually belong to the same `/orders/{orderId}` endpoint. Recording each concrete URI grows metric data proportionally with order volume without providing corresponding operational insight.

Good tag design turns raw inputs into a small, stable, meaningful set of values. This lesson focuses on three common dimensions:

- **URI:** use route templates or an endpoint allow-list.
- **Status:** use HTTP status classes or a defined set of status codes.
- **Error type:** map exceptions and business errors into a finite taxonomy.

After this lesson, you will be able to design a tag set for HTTP metrics, write normalization functions, bound cardinality, integrate with Spring Boot Observation, and test values outside the allow-list.

## Why normalize tags?

Micrometer identifies a meter by its name and its dimensions/tags. Every combination of name and tag values can become a separate meter. When a tag accepts nearly unbounded input, the number of meters grows alongside real-world traffic data.

For example, a metric with three tags:

| Tag | Controlled value | Uncontrolled value |
|---|---|---|
| uri | /orders/{orderId} | /orders/10001 |
| status_class | 2xx, 4xx, 5xx | Arbitrary status string from request |
| error_type | timeout, validation, internal | Exception message or user-supplied error name |

One tag combination represents a group of requests sharing the same characteristics. Thanks to normalization, a dashboard can answer questions like "what is the p95 latency of the orders endpoint within the 5xx error group?" without creating a separate time series for every order.

Cardinality is the number of value combinations that can occur. You can estimate an upper bound by multiplying the value count of each tag. If a metric has 4 routes, 5 status classes, 5 error types, and 5 HTTP methods, there are at most:

\[
4 \times 5 \times 5 \times 5 = 500
\]

combinations per instance. Running 10 instances where the backend distinguishes each instance can yield up to roughly 5,000 time series. This is only an estimate for one metric; histograms can create additional series for each bucket and accompanying statistics.

Values such as user ID, request ID, trace ID, email, timestamp, full URL, or user-supplied input typically have high cardinality. If you need to look up a specific request or user, record that data in logs or traces. The Observation API supports marking high-cardinality metadata for use in traces/logs; such metadata should not become metric tags.

## Designing the URI tag

### Use URI templates instead of concrete URIs

Concrete URIs often contain dynamic data:

| Concrete URI | URI template |
|---|---|
| /orders/10001 | /orders/{orderId} |
| /orders/10002 | /orders/{orderId} |
| /customers/8f2a... | /customers/{customerId} |
| /products/42/reviews/7 | /products/{productId}/reviews/{reviewId} |

Requests on the same route should share the same tag value. The framework router usually knows which route matched and can supply the route template. Obtain the template from the framework after routing instead of assembling or rewriting the request URL yourself.

With Spring Boot, Actuator automatically instruments requests handled by Spring MVC and Spring WebFlux via the default `http.server.requests` metric. You can add tags using a bean extending `DefaultServerRequestObservationConvention`, or replace the entire tag set by implementing `ServerRequestObservationConvention`. Equivalent extension points also exist for WebFlux. Check the documentation for your exact Spring Boot version since packages and APIs can change across major versions.

If the framework does not supply a route template, use an allow-list of endpoints supported by the application. Do not take the raw request URI and replace a few substrings based on guesswork. A replacement rule missing edge cases can leak IDs, slugs, transaction codes, or sensitive data into metrics.

### Do not include query strings in tags

The following URLs may all point to the same route:

~~~text
/search?q=micrometer&page=1
/search?q=java&page=2
/search?q=secret-token&page=1
~~~

The URI tag should be `/search`. Query strings can contain keywords, emails, tokens, or personal data; meanwhile, each query value can create a new metric series. If you need to analyze search parameters, measure them via defined buckets such as `query_type=product` or `page_bucket=1-5` after clearly establishing the need and bounding the values.

Do not use any of the following as a URI tag:

- Full URLs including scheme, host, path, and query string.
- Paths where variables have been substituted with real IDs, UUIDs, slugs, or transaction codes.
- Fragments after the `#` character.
- User-supplied path values that have not been mapped to a known route.

### Normalizing URIs with an allow-list

A simple normalization function can accept a route template and allow only the routes the application needs to track:

~~~java
public final class UriTagNormalizer {
    private UriTagNormalizer() {
    }

    public static String normalize(String routeTemplate) {
        if (routeTemplate == null) {
            return "UNMATCHED";
        }

        return switch (routeTemplate) {
            case "/orders" -> "/orders";
            case "/orders/{orderId}" -> "/orders/{orderId}";
            case "/payments" -> "/payments";
            case "/customers/{customerId}" -> "/customers/{customerId}";
            default -> "UNMATCHED";
        };
    }
}
~~~

Results:

| Input | Tag value |
|---|---|
| /orders | /orders |
| /orders/{orderId} | /orders/{orderId} |
| /orders/10001 | UNMATCHED |
| /orders/10001?expand=items | UNMATCHED |
| null | UNMATCHED |

This function intentionally accepts only route templates. If a concrete URI is passed in, it does not try to guess which ID to substitute; unrecognized values fall into a fixed group. In a real application, align the allow-list with the actual route templates defined in the router.

If you need to monitor every route in an application with many endpoints, ensure the router provides normalized templates and a fixed fallback mechanism. Never build tags by concatenating raw path strings.

## Designing the HTTP status tag

### Choosing between status code and status class

HTTP status codes fall within a finite numeric domain, typically 100 to 599. Thus, using codes like 200, 404, or 503 does not automatically result in unbounded cardinality. However, if the goal is an overview dashboard, status classes are usually sufficient and reduce dimensionality:

| Status class | Meaning | Examples |
|---|---|---|
| 1xx | Informational | 100, 101 |
| 2xx | Success | 200, 201, 204 |
| 3xx | Redirection | 301, 302, 304 |
| 4xx | Client error | 400, 401, 404, 429 |
| 5xx | Server error | 500, 502, 503 |
| other | Out-of-range or undetermined value | 0, 700 |

Choose based on the question to answer:

- Use status class when comparing success, redirect, client error, and server error rates.
- Use specific status codes when you need to distinguish cases like 401, 404, 429, or 503.
- You can keep both dimensions if they genuinely serve different queries, provided you calculate the total tag combinations.

Spring's HTTP conventions distinguish between `status` code and `outcome`. For instance, Spring Boot documentation describes 4xx outcomes as `CLIENT_ERROR` and 5xx as `SERVER_ERROR`; with Jersey, the `status` tag contains the HTTP code and `uri` contains the URI template when determined. Default tag details can depend on the integration and framework version. When using built-in metrics, inspect the actual emitted tags to avoid adding a redundant custom metric just to recount the same data.

### Status class normalization function

~~~java
public final class StatusTagNormalizer {
    private StatusTagNormalizer() {
    }

    public static String toStatusClass(int statusCode) {
        if (statusCode >= 100 && statusCode < 200) {
            return "1xx";
        }
        if (statusCode >= 200 && statusCode < 300) {
            return "2xx";
        }
        if (statusCode >= 300 && statusCode < 400) {
            return "3xx";
        }
        if (statusCode >= 400 && statusCode < 500) {
            return "4xx";
        }
        if (statusCode >= 500 && statusCode < 600) {
            return "5xx";
        }
        return "other";
    }
}
~~~

Do not take status strings from headers, query parameters, or exception content. The tag value must be derived from the server-determined response status. For specific status codes, validate that the code falls within the valid HTTP range before recording.

### Distinguishing status and error

HTTP status describes the outcome of the HTTP exchange. Error type describes the technical or business cause category. These two pieces of information are related but not synonymous:

- A request returning 404 may be a valid result when a resource does not exist; it is not necessarily a system error.
- A request returning 503 usually indicates the service is unavailable, but the cause could be a timeout, unavailable dependency, or overload.
- A request returning 400 may be invalid input; it should not be lumped together with internal 500 errors.

Therefore, keeping two separate dimensions lets dashboards distinguish "which group the response belongs to" from "how the cause is categorized."

## Designing an error type taxonomy

### Why not use exception messages?

Exception messages often contain variable data:

~~~text
Order 10001 was not found
Order 10002 was not found
Connection to db-10.internal timed out after 3000ms
Invalid email alice@example.com
~~~

If messages are used as tags, every order ID, hostname, or email can create a new value. Messages can also contain sensitive data and change across library versions.

Exception class names are less variable than messages, yet they can still produce too many categories if the application uses many libraries or custom exceptions. For metrics, map exceptions into a small application-controlled taxonomy.

### Proposed taxonomy

A basic taxonomy might include:

| `error_type` value | Meaning | Example |
|---|---|---|
| none | No exception recorded | Request completed normally |
| validation | Invalid input data | Missing required field |
| not_found | Resource not found | Order does not exist |
| conflict | State or resource conflict | Duplicate order code |
| timeout | Wait time exceeded | Payment provider call timed out |
| dependency | Dependent service or system failed | Database unavailable |
| internal | Unclassified internal error | Unexpected exception |

The value set should fit the domain. You do not need to create every category if the application lacks those scenarios. What matters is that groups are clearly defined, stable across versions, and do not grow with each new exception.

### Mapping exceptions into the taxonomy

The example below illustrates mapping several Java exceptions to error categories. In a real project, prefer the application's domain exceptions and classify them at the error-handling layer:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeoutException;

public final class ErrorTagNormalizer {
    private ErrorTagNormalizer() {
    }

    public static String normalize(Throwable error) {
        if (error == null) {
            return "none";
        }
        // Only use this mapping if the application treats IllegalArgumentException as an input error.
        if (error instanceof IllegalArgumentException) {
            return "validation";
        }
        if (error instanceof TimeoutException) {
            return "timeout";
        }
        // Only classify IOException as a dependency error when it originates from I/O to a downstream system.
        if (error instanceof IOException) {
            return "dependency";
        }
        return "internal";
    }
}
~~~

This is a minimal example. In a real application, you can add mappings for business exceptions such as `ResourceNotFoundException` or `DuplicateOrderException`. Order the branches from most specific to most general so subclasses are classified properly.

Do not use `error.getMessage()`, stack traces, full class names containing dynamically generated data, or client-sent exception names as tags. If detailed investigation is needed, log the exception with a correlation ID or attach high-cardinality data to traces.

An exception handled inside a controller may no longer be visible at the outer instrumentation layer. In that case, pass the normalized error type from the exception handler or attach the information to the Observation context via the framework's extension points. Do not infer the exact error type solely from the HTTP status if that status can represent multiple causes.

## Combining the three dimensions in instrumentation

Once normalization functions are ready, the instrumentation layer can accept the route template, response status, exception, and request duration. Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public final class HttpRequestMetrics {
    private final MeterRegistry registry;

    public HttpRequestMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCompletedRequest(
            String routeTemplate,
            int statusCode,
            Throwable error,
            Duration elapsed) {

        Timer.builder("http.server.request.duration")
                .description("HTTP request processing duration")
                .tag("uri", UriTagNormalizer.normalize(routeTemplate))
                .tag("status_class", StatusTagNormalizer.toStatusClass(statusCode))
                .tag("error_type", ErrorTagNormalizer.normalize(error))
                .register(registry)
                .record(elapsed);
    }
}
~~~

This method is called after the request completes. The HTTP integration layer must pass the route template determined by the router, the final response status, and the handled/classified exception. Duration must be measured from processing start to completion according to the metric's definition.

Example recorded results:

| Route template | HTTP status | Exception | Recorded tags |
|---|---:|---|---|
| /orders/{orderId} | 200 | None | /orders/{orderId}, 2xx, none |
| /orders/{orderId} | 404 | None | /orders/{orderId}, 4xx, none |
| /payments | 503 | TimeoutException | /payments, 5xx, timeout |
| URI not matching allow-list | 500 | IOException | UNMATCHED, 5xx, dependency |

This metric is only a custom example to illustrate the taxonomy. If Spring Boot already provides `http.server.requests` with the necessary dimensions, prefer customizing the Observation convention of the existing metric. Only create a separate metric when it answers an additional question or has a clearly distinct meaning.

## Integrating with Spring Boot Observation

Spring Boot Actuator automatically instruments Spring MVC and Spring WebFlux requests via Micrometer Observation. The default metric is `http.server.requests`. You can add tags via `DefaultServerRequestObservationConvention` or replace the tag set via `ServerRequestObservationConvention`.

When normalizing tags:

1. Obtain the URI template from routing information, not the raw request URI.
2. Normalize the value against the route allow-list.
3. Obtain the status code from the final response and group into status classes if dashboards do not need individual codes.
4. Map exceptions into a small error taxonomy.
5. Preserve the standard tags used by dashboards, or change them deliberately and update accompanying dashboards and alerts.

Spring Boot may not record an exception already handled inside a controller as an exception tag on request metrics. If you need to observe errors converted into normal responses, the application must supply the exception information to the observation using request attributes or the convention appropriate for the framework version.

Do not add dynamic tags using `MeterFilter` based on request context. `MeterFilter` is designed to accept/deny meters, transform meter IDs, or configure statistics; extracting per-request dynamic data should happen in instrumentation or the Observation convention.

## Using MeterFilter as a fallback guardrail

Normalizing at the source is the primary measure. `MeterFilter` can add a cap to prevent an instrumentation bug from causing the meter count to grow excessively.

Example capping `uri` values for the custom metric:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

public final class MetricsRegistryConfiguration {
    private MetricsRegistryConfiguration() {
    }

    public static void applySafetyLimit(MeterRegistry registry) {
        registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                        "http.server.request.duration",
                        "uri",
                        20,
                        MeterFilter.deny()
                )
        );
    }
}
~~~

Install the filter during registry configuration, before the first meter is registered. This filter limits the number of `uri` tag values registered for metrics whose names start with `http.server.request.duration`. Once the limit is exceeded, new meters are denied registration. The filter does not automatically rewrite unknown URIs to `UNMATCHED`; therefore, do not treat it as a normalization function. If the filter triggers, new data may be dropped, so log or alert to locate and fix the cause in instrumentation.

Some Micrometer versions also include a High Cardinality Tags Detector to detect metric names with too many distinct meters. The detector is useful in testing and monitoring, though it is only a detection tool. It does not replace an allow-list and does not catch every case, such as random values concatenated into the metric name itself.

## Testing normalization rules

Test the following input groups:

- Valid routes are accepted with their exact template.
- Concrete URIs containing IDs or query strings fall back to the fallback group.
- Status codes in classes 1xx through 5xx are classified accurately.
- Status codes outside the valid range become `other`.
- Absent exception becomes `none`.
- Known exceptions map to the correct taxonomy value.
- Unknown exceptions become `internal`.

Unit test example for the normalization functions:

~~~java
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.util.concurrent.TimeoutException;

import static org.assertj.core.api.Assertions.assertThat;

class TagNormalizerTest {
    @Test
    void normalizesUriToKnownRouteTemplates() {
        assertThat(UriTagNormalizer.normalize("/orders/{orderId}"))
                .isEqualTo("/orders/{orderId}");
        assertThat(UriTagNormalizer.normalize("/orders/10001"))
                .isEqualTo("UNMATCHED");
        assertThat(UriTagNormalizer.normalize(null))
                .isEqualTo("UNMATCHED");
    }

    @Test
    void groupsHttpStatusCodes() {
        assertThat(StatusTagNormalizer.toStatusClass(201)).isEqualTo("2xx");
        assertThat(StatusTagNormalizer.toStatusClass(404)).isEqualTo("4xx");
        assertThat(StatusTagNormalizer.toStatusClass(503)).isEqualTo("5xx");
        assertThat(StatusTagNormalizer.toStatusClass(700)).isEqualTo("other");
    }

    @Test
    void mapsExceptionsToFiniteErrorTypes() {
        assertThat(ErrorTagNormalizer.normalize(null)).isEqualTo("none");
        assertThat(ErrorTagNormalizer.normalize(new TimeoutException()))
                .isEqualTo("timeout");
        assertThat(ErrorTagNormalizer.normalize(new IOException()))
                .isEqualTo("dependency");
        assertThat(ErrorTagNormalizer.normalize(new IllegalStateException()))
                .isEqualTo("internal");
    }
}
~~~

In addition to unit tests for normalization functions, verify actual meters in `SimpleMeterRegistry`:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeoutException;

import static org.assertj.core.api.Assertions.assertThat;

class HttpRequestMetricsTest {
    @Test
    void recordsOnlyNormalizedTagValues() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            HttpRequestMetrics metrics = new HttpRequestMetrics(registry);

            metrics.recordCompletedRequest(
                    "/orders/{orderId}",
                    503,
                    new TimeoutException(),
                    Duration.ofMillis(25)
            );

            Timer timer = registry.get("http.server.request.duration")
                    .tag("uri", "/orders/{orderId}")
                    .tag("status_class", "5xx")
                    .tag("error_type", "timeout")
                    .timer();

            assertThat(timer.count()).isEqualTo(1);
        } finally {
            registry.close();
        }
    }
}
~~~

An integration test can send multiple requests with different IDs and verify they all land on the same URI template. At the same time, send a few unrecognized routes and confirm only one fallback value appears. This tests cardinality against real router behavior, not just utility functions in isolation.

## Checklist before deploying tags to production

1. Each tag has a clear list of valid values or normalization rule.
2. URI is obtained from the route template; query strings and path variables do not appear in tags.
3. Status is taken from the final response; use status class if per-code analysis is unnecessary.
4. Error type is a finite business/technical taxonomy; do not use messages or stack traces.
5. Null, unknown, and out-of-allow-list values have a fixed fallback.
6. Tag combinations are estimated, including method, instance, environment, and histogram.
7. Custom metrics duplicating default HTTP metrics are not created without a distinct purpose.
8. Unit tests and integration tests cover both normal cases and abnormal inputs.
9. Alerts exist when `MeterFilter` denies meters or a detector detects sudden cardinality growth.
10. Dashboards and alerts use the exact tag names, taxonomy, and metric semantics.

## Conclusion

Designing URI, status, and error type tags should start from operational questions, followed by defining finite value sets. URIs should be route templates, statuses can be grouped into status classes, and exceptions should be mapped into a stable taxonomy. Normalizing in instrumentation or Observation conventions keeps cardinality bounded; `MeterFilter` and detectors help detect and block incidents caused by unexpected data. When rules are tested and aligned, metrics remain detailed enough for analysis while staying stable for dashboards, alerting, and long-term storage.

## References

- [Spring Boot - Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server metrics, Observation conventions, and tag customization.
- [Micrometer - High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): high-cardinality examples, URI templates, status grouping, Observation high-cardinality metadata, and limiting measures.
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): accepting/denying meters, transforming tags, and maximum allowable tags.
- [Micrometer - Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter identity by name and tags/dimensions.