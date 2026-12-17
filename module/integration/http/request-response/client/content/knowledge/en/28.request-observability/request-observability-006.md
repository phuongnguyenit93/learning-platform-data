# Bounding Cardinality with URI Templates Instead of Dynamic URLs

When an HTTP client calls `GET /v1/customers/847231/orders/99211`, the concrete URL is essential for routing yet is a **dangerous choice for a metric label**. If every customer ID, order ID, session ID, or query string becomes a distinct tag value, the monitoring system must store thousands to millions of extra time series. This is **cardinality explosion**: the application, metrics backend, and dashboards all suffer high CPU, memory, storage, and query costs.

The core solution is tagging metrics with a **stable URI template**, such as `/v1/customers/{customerId}/orders/{orderId}`, instead of the expanded URL. The full URL is still used to send the request; never let it become a measurement label by default. This retains the signal you need—which endpoint is slow, error rate by operation, which dependency times out—without allocating a series per resource.

This lesson belongs to the **Request Observability** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients with JDK `HttpClient`, Spring `RestClient`/`WebClient`, HTTP responses, timeouts, retries, connection management, TLS, and observing abnormal networks. The specific focus here is designing the `uri` tag, building requests so the framework preserves templates, handling untemplated URLs, and protecting instrumentation from variable tags.

## 1. Learning Objectives

After this lesson, you can:

1. Explain cardinality and how time-series counts grow across label combinations.
2. Distinguish **URI template**, **expanded URI**, **full URL**, and **operation name**.
3. Construct URIs using template overloads on Spring `RestClient` and `WebClient`.
4. Understand low-cardinality `uri` and high-cardinality `http.url` in Micrometer Observation.
5. Prevent path IDs, query values, tenant IDs, trace IDs, and PII from leaking into metric tags.
6. Recognize when an already-expanded `uri(URI)` loses its template and falls back to values like `none`.
7. Design manual instrumentation for JDK `HttpClient` using a route/operation allowlist.
8. Use observation conventions, `MeterFilter`, and series caps in their proper roles.
9. Test that many distinct IDs produce one finite set of URI tag values.
10. Build dashboards and incident responses when cardinality grows unexpectedly.

## 2. What Does Cardinality Mean?

In metrics systems, every distinct combination of label/tag values can create **a separate time series**. Consider an HTTP client metric with tags:

~~~text
http.client.requests
  method = GET
  uri = /v1/customers/{customerId}
  client.name = customer.partner.example
  status = 200
  outcome = SUCCESS
  error = none
~~~

With 5 methods, 20 URI templates, 6 status groups, and 4 dependencies, the theoretical number of combinations is:

\[
5 \times 20 \times 6 \times 4 = 2\,400
\]

Not every combination occurs; this is only an **estimate across those dimensions**, excluding other tags. Replacing the 20 URI templates with 100,000 real URLs carrying unique IDs pushes the same formula to **12 million** potential combinations.

### Where High Cardinality Hurts

- **Application:** huge number of meters/IDs in the registry, raising allocations, memory retention, GC, and CPU.
- **Metrics backend:** spikes ingestion, indexing, storage, and query cost.
- **Dashboards:** excess series make charts slow or hit query limits.
- **Alerts:** grouping by variable values triggers thousands of alert groups or obscures real signals.
- **Security:** user IDs, emails, tokens, or signed URLs get shipped to monitoring backends.

A single timer can export multiple Prometheus series such as `_count`, `_sum`, and histogram buckets; actual series count depends on the registry/backend, histogram settings, and tags. Thus 2,400 tag combinations **does not mean only 2,400 time series**.

### Cardinality Differs from Request Volume

One million requests to a single `/v1/items/{id}` route can still record into a tiny set of series when tags stay stable. Conversely, a few thousand requests with distinct URLs tagged verbatim as `uri` immediately create thousands of series. **The problem is distinct label values, not traffic volume alone.**

## 3. URI Template vs. Expanded URL

| Representation | Example | Suitable as metric label? |
| --- | --- | --- |
| **URI template** | `/v1/customers/{customerId}/orders/{orderId}` | Yes, if templates are finite |
| **Expanded path** | `/v1/customers/847231/orders/99211` | No, contains variable IDs |
| **Full URL** | `https://api.partner.example/v1/customers/847231?token=abc` | No, contains host/query/secrets |
| **Query with values** | `/v1/search?q=private-keyword&page=42` | No, contains arbitrary query values |
| **Operation name** | `partner.inventory.lookup` | Yes, when predefined |
| **Grouped path** | `/v1/customers/{customerId}` | Yes, when normalized |

Real request example:

~~~http
GET /v1/products/ABC-104?region=ap-southeast-1 HTTP/1.1
Host: catalog.partner.example
~~~

Parts to distinguish:

~~~text
Template:        /v1/products/{productId}
Expanded path:   /v1/products/ABC-104
Query string:    region=ap-southeast-1
Full URL:        https://catalog.partner.example/v1/products/ABC-104?region=ap-southeast-1
Operation name:  catalog.product.get
~~~

In metrics, `uri=/v1/products/{productId}` or a finite operation name is a solid choice. `region` **can** be a tag if drawn from a small allowlist, yet never attach arbitrary query parameters since many contain free text, session tokens, or personal data.

### Templates Are an Operational Contract

A good template:

- Is a **fixed** string in reviewed code/config, never copied verbatim from users.
- Preserves route structure while replacing identifiers with placeholders.
- Contains no specific IDs, timestamps, UUIDs, or PII.
- Does not embed expanded query values.
- Has clear ownership when API versions or endpoints change.

`/v1/products/{id}` and `/v1/products/{productId}` are still **two distinct label strings**; standardize placeholder naming so you do not accidentally split series.

## 4. Common Mistake: Using the Concrete URL as a Tag

Suppose requests look like:

~~~text
GET /v1/orders/100001
GET /v1/orders/100002
GET /v1/orders/100003
...
GET /v1/orders/999999
~~~

A flawed custom timer:

~~~java
Timer.builder("integration.partner.latency")
        .tag("uri", requestUri.toString())  // Wrong: variable full URL
        .register(meterRegistry)
        .record(duration);
~~~

This creates a new meter per URL. If the URL contains `?access_token=...` or `?email=...`, it also leaks secrets/PII into metrics.

Better:

~~~java
Timer.builder("integration.partner.latency")
        .tag("operation", "order.lookup")
        .tag("uri", "/v1/orders/{orderId}")
        .tag("dependency", "order-partner")
        .register(meterRegistry)
        .record(duration);
~~~

With multiple operations, select operation/template from a **static allowlist**, never using actual request paths or user input as labels. In real apps, prefer existing Observations over manually adding duplicate HTTP exchange timers.

**Precise distinction:** Spring Framework's default observation convention uses the URI template for low-cardinality `uri`, or falls back to `none` if no template exists. Passing an expanded `java.net.URI` to a Spring client **does not automatically mean Spring puts the full URL into metric tags**. Cardinality explosion occurs most visibly when:

- Pre-concatenating IDs into a **String** and passing it to an overload that treats the String as a URI template.
- A custom timer passes `request.getURI()`, `request.url()`, or `toString()` as a tag.
- Customizing `ObservationConvention` and promoting `http.url`/raw path into low-cardinality tags.
- Putting query values, user IDs, tenants, or dynamic hostnames into other tags.

The goal is **semantic accuracy and safety across all instrumentations**, without relying on one Spring version's defaults.

## 5. Low vs. High Cardinality in Micrometer Observation

Micrometer Observation splits metadata into:

- **Low-cardinality key-values:** small, finite value sets; included in meter tags.
- **High-cardinality key-values:** multi-valued details excluded from meters by default handlers; usable on traces/spans per policy.

Spring HTTP client observation `http.client.requests` uses these common keys:

| Key | Spring category | Content |
| --- | --- | --- |
| `method` | Low | HTTP method |
| `uri` | Low | URI template or fallback `none` |
| `client.name` | Low | Hostname from request URI |
| `status` | Low | HTTP status, or corresponding transport error sentinel |
| `outcome` | Low | Exchange outcome |
| `error` | Low | Exception class or `none` |
| `http.url` | High | Full request URI |

**High cardinality does not imply unrestricted collection.** Full URLs can contain personal IDs, search terms, or signed tokens. Even inside traces, apply sampling, redaction, retention, and privacy rules.

### Metrics and Tracing Serve Two Different Needs

~~~text
Request GET /v1/customers/842763/orders/6711
                    |
               Observation
                 /      \
                v        v
         Metrics         Traces
       (low-card)      (governed)
       uri=/v1/        Trace context
         customers/    Detailed URL only
         {customerId}/ if policy permits
         orders/{id}
                |        |
                v        v
         SLO, alert     Debug request
~~~

Trace IDs can link aggregate metrics to an individual request via exemplars or log lookup. **Never add trace ID as a label across time series** just to make correlation convenient.

## 6. Spring `RestClient`: Keep Template and Variables Separate

Spring `RestClient` provides `uri(String uriTemplate, Object... uriVariables)`. Let the framework expand variables:

~~~java
import org.springframework.web.client.RestClient;

public final class ProductClient {
    private final RestClient client;

    public ProductClient(RestClient client) {
        this.client = client;
    }

    public String getRawProduct(String productId) {
        return client.get()
                .uri("/v1/products/{productId}", productId)
                .retrieve()
                .body(String.class);
    }
}
~~~

When client observability has an `ObservationRegistry`, the `uri` tag stays `/v1/products/{productId}` across thousands of `productId` values.

### Wrong: Concatenating Values into the URI String

~~~java
// Wrong: input String already contains ID, becoming distinct templates.
return client.get()
        .uri("/v1/products/" + productId)
        .retrieve()
        .body(String.class);
~~~

A String passed to `uri(String)` can be treated by Spring as **a template containing the concrete value**, causing low-cardinality `uri` to vary per `productId` even though the HTTP call works.

### `URI` Overload Does Not Equal `String` Template

~~~java
import java.net.URI;

URI expanded = URI.create(
        "https://catalog.partner.example/v1/products/ABC-104");

String value = client.get()
        .uri(expanded)
        .retrieve()
        .body(String.class);
~~~

With `uri(URI)`, the framework generally lacks the original template. The default convention may emit `uri=none` instead of the expanded URL. That prevents cardinality explosion yet **loses per-endpoint visibility**. If you need per-route metrics, preserve the template or attach a stable operation label from an allowlist.

### Base URL Is Not the URI Tag

~~~java
RestClient catalogClient = builder
        .baseUrl("https://catalog.partner.example")
        .build();

catalogClient.get()
        .uri("/v1/products/{productId}", "ABC-104")
        .retrieve()
        .toBodilessEntity();
~~~

`uri` defaults to route/template only, excluding scheme/host. However, `client.name` typically comes from the request host; if user or tenant input constructs dynamic hosts, cardinality **can still explode**. Restrict hosts via allowlists/egress policy and use finite dependency names in custom instrumentation.

## 7. Spring `WebClient`: Preserving Templates in Reactive HTTP

`WebClient` also supports URI templates:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveProductClient {
    private final WebClient client;

    public ReactiveProductClient(WebClient client) {
        this.client = client;
    }

    public Mono<String> getRawProduct(String productId) {
        return client.get()
                .uri("/v1/products/{productId}", productId)
                .retrieve()
                .bodyToMono(String.class);
    }
}
~~~

`WebClient` emits observations when the reactive request runs if `ObservationRegistry` is configured. The template enters the observation context when using template overloads, keeping `uri` tag values small.

### Wrong

~~~java
public Mono<String> unsafe(WebClient client, String customerId) {
    return client.get()
            .uri("/v1/customers/" + customerId)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

### Right

~~~java
public Mono<String> safe(WebClient client, String customerId) {
    return client.get()
            .uri("/v1/customers/{customerId}", customerId)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

Template APIs also handle URI expansion/encoding per framework rules. You must still validate parameters and never let users choose base host, scheme, or paths outside an allowlist.

### URI Builder Lambda: Verify on Your Actual Version

~~~java
client.get()
        .uri(builder -> builder
                .path("/v1/products/{productId}")
                .queryParam("region", region)
                .build(productId))
        .retrieve()
        .bodyToMono(String.class);
~~~

The `uri(Function<UriBuilder, URI>)` lambda returns an already-expanded `URI`. **Do not assume** the resulting template is recorded identically to `uri(String, ...)`. Check actual `uri` tags on your Spring version. If it falls back to `none`, consider template overloads or a custom convention using stable operation names.

## 8. Query Parameters: Keep Values Out of Metric Tags

These URLs hit the same endpoint:

~~~text
/v1/search?q=alpha&page=1
/v1/search?q=bravo&page=2
/v1/search?q=secret-email@example.com&page=3
~~~

Group them as:

~~~text
uri = /v1/search
operation = search
~~~

A URI template containing query placeholders:

~~~java
client.get()
        .uri("/v1/search?q={query}&page={page}", query, page)
        .retrieve()
        .body(String.class);
~~~

still excludes **actual query values** from the template string. However, the convention may keep `?q={query}&page={page}` inside the tag. If **path-only** is desired, normalize via convention/operation mapping and test instead of assuming the framework strips queries automatically.

### Optional Query Keys Can Still Multiply Cardinality

If a declarative client generates different templates based on combinations of optional query params, 10 independently toggled params produce up to:

\[
2^{10} = 1\,024
\]

template combinations even when **values use placeholders**. Completely dynamic query keys are even worse.

Mitigations:

- Keep the `uri` tag at route-path-template granularity when possible.
- Use `operation` if the actual URI template varies.
- If query segmentation is needed, define finite buckets such as `search.mode=basic|advanced`.
- Test combinations of optional query fields, not just a single simple request.

## 9. Dynamic URL Endpoints, File Downloads, and Signed URLs

| Pattern | Concrete URL | Recommended tag/route |
| --- | --- | --- |
| REST resource | `/v1/users/u-123` | `/v1/users/{userId}` |
| Nested resource | `/v1/orders/o-7/lines/l-23` | `/v1/orders/{orderId}/lines/{lineId}` |
| File name | `/downloads/report-2026-12-11.pdf` | `/downloads/{filename}` |
| Tenant prefix | `/tenant/acme/invoices` | `/tenant/{tenantId}/invoices` |
| Versioned path | `/v2/products/xyz` | `/v2/products/{productId}` |
| Search | `/v1/search?q=secret` | `/v1/search` |
| Signed URL | `/object/abc?X-Amz-Signature=...` | `artifact.download` |
| UUID path | `/jobs/451b4.../status` | `/jobs/{jobId}/status` |
| Date export | `/exports/2026-12-11/abc.csv` | `/exports/{date}/{filename}` |
| Dynamic plugin path | `/{arbitraryPath}` | Finite by operation or `unknown` |

When downloading via pre-signed URLs, **never record the full URL** in metrics, traces, or logs if the query carries credentials. If object storage generates the path outside an application-controlled template, use a static operation name such as `artifact.download`.

## 10. Do Not Infer Templates via Arbitrary Regexes

Do not write a function that “replaces every digit sequence with `{id}`” and treat it as normalization:

~~~text
/v1/products/2026         -> /v{n}/products/{n}       (wrong)
/v2/reports/2025-12-11     -> /v{n}/reports/{n}-{n}-{n} (wrong)
/v1/users/U101             -> /v1/users/U{n}          (wrong)
~~~

Regex substitution can clobber API versions, miss UUIDs/slugs/emails, merge distinct routes, or ignore queries/hosts. Prefer a **static per-operation route catalog**:

~~~text
PRODUCT_GET   -> /v1/products/{productId}
ORDER_GET     -> /v1/orders/{orderId}
ORDER_CANCEL  -> /v1/orders/{orderId}/cancel
SEARCH        -> /v1/search
OTHER         -> unknown
~~~

Unrecognized routes fall back to a finite value like `unknown`/`other`, with fallback frequency tracked via a controlled metric. Never record expanded URLs “so we don't lose detail”.

## 11. Enabling HTTP Client Observation Properly in Spring Boot

In Spring Boot with Actuator/Micrometer, inject **Boot-auto-configured builders** to create named per-dependency clients. Builders carry customizers (including observability when properly configured).

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class OutboundClientsConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    @Bean
    WebClient ordersWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://orders.partner.example")
                .build();
    }
}
~~~

- Reuse `RestClient` and `WebClient` across requests.
- Supply URI templates at call sites rather than concatenating dynamic URLs.
- Enable and verify the environment's registry/metrics exporter; never assume adding a dependency automatically emits metrics.
- Distinguish Spring Boot auto-instrumentation from Reactor Netty transport metrics: they describe different layers.
- Calling static factories like `RestClient.create()` or `WebClient.create()` can skip Boot customizers.

### When Building Clients Outside Boot

Spring Framework allows wiring `ObservationRegistry` directly:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

Similarly for `WebClient`:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

These snippets assume `observationRegistry` is supplied as a dependency; for actual timer metrics/traces to emit, the registry needs corresponding `ObservationHandler`s. An empty `ObservationRegistry` ships metrics nowhere.

### Do Not Duplicate Meters for One Exchange

If `http.client.requests` is already available, consider building dashboards on it. Creating another `partner.http.duration` for the same request can double-count or skew timings if the manual timer ends at HTTP headers while the framework measures through body decoding. Only add extra metrics for genuinely distinct business needs—such as **overall operation latency** including retries/fallbacks—with clear names and semantics.

## 12. Client Observation and Transport Metrics Do Not Share the Same URI Label

A `WebClient` backed by Reactor Netty can emit two groups:

| Layer | Metric/observation example | Meaning |
| --- | --- | --- |
| Spring Framework HTTP client | `http.client.requests` | Framework-layer HTTP exchange duration |
| Reactor Netty connection pool | `reactor.netty.connection.provider.*` | Active, idle, pending connections/acquires |
| Reactor Netty HTTP transport | `reactor.netty.http.client.*` per version | Connect, response, I/O, or transport timings |
| Application operation | `catalog.product.lookup.duration` | Business logic duration (if designed explicitly) |

Having a URI template in the Spring HTTP client does not guarantee transport metrics know the route name or share the same tag key. Some transport instrumentations see only the **expanded URI** or host/path after the framework builds the request. Check documentation and **actual tag values** in your Reactor Netty/Apache/JDK version.

If a transport accepts a custom `URI_TAG_VALUE` mapper, return only routes/operations from an allowlist or a finite fallback, never raw `request.uri()` in the `uri` tag. Do not arbitrarily alter transport metrics to force a URI placeholder incompatible with protocol semantics.

### Why Keep Them Distinct?

If pool acquire timeout spikes while `http.client.requests` latency rises, pool saturation is delaying requests before responses arrive. If HTTP error rate rises while the pool looks healthy, upstream errors or contract shifts are more likely. Merging both layers into one dynamic label reduces dashboard clarity and slows root-cause analysis.

## 13. JDK `HttpClient`: Manual Instrumentation with Bounded Tags

`java.net.http.HttpClient` provides request/response APIs; plain JDK apps do not automatically receive Spring-style HTTP client observations. When building a manual timer, **never** pass `request.uri().toString()` as a tag.

One clean approach is defining a route catalog:

~~~java
package example.integration.observability;

public enum OutboundOperation {
    PRODUCT_GET("catalog", "/v1/products/{productId}", "GET"),
    ORDER_GET("orders", "/v1/orders/{orderId}", "GET"),
    ORDER_CANCEL("orders", "/v1/orders/{orderId}/cancel", "POST");

    private final String dependency;
    private final String uriTemplate;
    private final String method;

    OutboundOperation(
            String dependency, String uriTemplate, String method) {
        this.dependency = dependency;
        this.uriTemplate = uriTemplate;
        this.method = method;
    }

    public String dependency() { return dependency; }
    public String uriTemplate() { return uriTemplate; }
    public String method() { return method; }
}
~~~

Wrapper timing the JDK call:

~~~java
package example.integration.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class MeasuredJdkClient {
    private final HttpClient client;
    private final MeterRegistry meters;

    public MeasuredJdkClient(HttpClient client, MeterRegistry meters) {
        this.client = client;
        this.meters = meters;
    }

    public HttpResponse<String> send(
            HttpRequest request, OutboundOperation operation)
            throws IOException, InterruptedException {

        Timer.Sample sample = Timer.start(meters);
        String statusClass = "IO_ERROR";

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            statusClass = (response.statusCode() / 100) + "xx";
            return response;
        } finally {
            sample.stop(Timer.builder("integration.http.client.duration")
                    .description("JDK HTTP call until body read")
                    .tag("dependency", operation.dependency())
                    .tag("uri", operation.uriTemplate())
                    .tag("method", operation.method())
                    .tag("status_class", statusClass)
                    .register(meters));
        }
    }
}
~~~

This example targets **small responses** because `ofString()` buffers the body in memory. With `BodyHandlers.ofInputStream()`, a sample stopped in `client.send()`'s `finally` only measures until response headers/stream arrival and **excludes full body consumption**. To time full downloads, close/finish the stream and stop the timer at that boundary. With `sendAsync()`, stop the sample in the completion/cancellation handler rather than right after creating the `CompletableFuture`.

### Correctness Properties of This Example

- Only values in enum `OutboundOperation` become `uri` tags.
- Actual request URIs still include `productId`; tags hold only the template.
- `status_class` is grouped into `2xx`, `4xx`, `5xx`, or `IO_ERROR`.
- Transport exceptions propagate unmasked; the sample stops in `finally`.
- `InterruptedException` propagates to the caller; the calling layer decides how to handle interruption/stop work.
- If the request method could differ from `operation.method()`, validate the match between operation and request to avoid mismatched metrics.
- A manual timer does not create distributed tracing spans automatically; use dedicated instrumentation for trace propagation.

Never define `OutboundOperation.OTHER` whose template reflects back the raw URL. Fallback values must be constants like `unknown`.

## 14. Custom `ObservationConvention` for Path-Only or Allowlists

Spring Framework provides `ClientRequestObservationConvention` to customize metadata. When URI templates are not stable enough (e.g., varying query keys), apply an **allowlist-based convention**, rather than freeform regex replacement on expanded paths.

The example below targets **Spring Framework 6.2** blocking `RestClient`/`RestTemplate` observation:

~~~java
package example.integration.observability;

import io.micrometer.common.KeyValue;
import org.springframework.http.client.observation.ClientRequestObservationContext;
import org.springframework.http.client.observation.DefaultClientRequestObservationConvention;

public final class BoundedClientObservationConvention
        extends DefaultClientRequestObservationConvention {

    @Override
    protected KeyValue uri(ClientRequestObservationContext context) {
        String template = context.getUriTemplate();

        if (template == null) {
            return KeyValue.of("uri", "unknown");
        }

        // Accept only application-owned routes.
        // Templates with queries/absolute URLs outside list -> unknown.
        return switch (template) {
            case "/v1/products/{productId}" ->
                    KeyValue.of("uri", "/v1/products/{productId}");
            case "/v1/orders/{orderId}" ->
                    KeyValue.of("uri", "/v1/orders/{orderId}");
            case "/v1/search" ->
                    KeyValue.of("uri", "/v1/search");
            default -> KeyValue.of("uri", "unknown");
        };
    }
}
~~~

Attach to the builder:

~~~java
RestClient client = builder
        .baseUrl("https://catalog.partner.example")
        .observationConvention(new BoundedClientObservationConvention())
        .build();
~~~

Key considerations:

- `DefaultClientRequestObservationConvention.uri(...)` is the extension point for Spring Framework 6.2 blocking clients. Verify the corresponding API if using another version.
- `WebClient` has `DefaultClientRequestObservationConvention` and context in a **different package** (`org.springframework.web.reactive.function.client`); implement the reactive convention separately rather than mixing blocking contexts.
- Strict allowlists bound values, yet **can bucket new routes into `unknown`**; a rising `unknown` metric signals code/config needs updating.
- Never use `context.getCarrier().getURI().getPath()` or raw request URLs as low-cardinality tags in place of templates.
- If query templates must be stripped to path-only, implement an **explicitly defined** mapping from an operation or template catalog rather than slicing unreviewed raw URLs.

### Adding Custom Low-Cardinality Tags

If you want `dependency=catalog` or `operation=lookup`, draw them from a governed list. Avoid adding `tenant`, `userId`, `requestId`, `sku`, `exceptionMessage`, `http.url`, or arbitrary `target.host` to `getLowCardinalityKeyValues()`.

A custom `ObservationConvention` must preserve useful `method`, `status`, `outcome`, and `error` tags so dashboards and SLOs do not break silently.

## 15. `client.name` Metric Tag: Hosts Can Also Explode Series

By default, Spring HTTP client observations derive `client.name` from the request hostname. Some services use fixed hosts per dependency; multi-tenant or dynamic-proxy systems may use a subdomain per tenant:

~~~text
tenant-001.provider.example
tenant-002.provider.example
tenant-003.provider.example
...
~~~

Even if `uri=/v1/orders/{id}` stays completely stable, `client.name` can still produce thousands of values.

The proper fix goes beyond metrics:

1. **Validate/allowlist egress hosts** to block SSRF, redirect credential leaks, and network abuse.
2. If business traffic uses many equivalent hosts, evaluate observing under `dependency=order-provider` and bounding `client.name` to a finite set.
3. For per-tenant analysis, use access-controlled logs/traces or aggregate by plan/region or another finite dimension; never attach tenant IDs to all metrics.
4. When changing default conventions, document and test the metric schema because existing dashboards using `client.name` may break.

Do not “fix cardinality” by masking hostnames while still letting users inject arbitrary URLs. **Egress security and metric design are complementary layers.**

## 16. Metric Naming and Semantic Conventions by Version

In Spring Framework/Micrometer, the observation name is typically `http.client.requests`. When exported to Prometheus, meter names transform per registry naming conventions and meter types; never assume PromQL queries match Java observation names literally.

An OpenTelemetry stack may use semantic conventions like `http.request.method`, `url.template`, `server.address`, `http.response.status_code`, or version-specific keys/metrics. **Never mix Spring tag names with OpenTelemetry semconv without inspecting actual exporter/convention output.**

Maintain a mapping table in your system:

| Meaning | Spring/Micrometer | On other platforms |
| --- | --- | --- |
| HTTP method | `method` | May be `http.request.method` |
| URI template | `uri` | May be `url.template` or route/operation mapping |
| Response status | `status` | May be `http.response.status_code` |
| Dependency/host | `client.name` | May be `server.address` or service label |
| Concrete HTTP URL | `http.url` (high) | May be `url.full` (restrict collection) |
| Request outcome | `outcome` | May require rule derivation or another attribute |

This table is a **conceptual comparison**, not a promise every OpenTelemetry SDK/exporter uses those exact keys concurrently. Write dashboards from telemetry actually exported by your deployed version.

## 17. Retries, Redirects, and URI Templates

One business call can span multiple HTTP attempts:

~~~text
Application operation: catalog.getProduct(productId)
              |
              +--> Attempt 1: GET /v1/products/{productId} -> 503
              |
              +--> Backoff
              |
              +--> Attempt 2: GET /v1/products/{productId} -> 200
              |
              v
          Success
~~~

Both HTTP attempts should share the same route template, though metrics record two requests with different statuses. A separate **overall operation metric** (if used) records total time including retry, backoff, and fallback.

Be careful:

- Never tag `retryAttempt=1`, `2`, `3`, ... if attempts are unbounded; collapse into `first`, `retry`, `exhausted`, or a count histogram.
- Never attach dynamic exception messages as tags; use controlled error classes/categories.
- Redirects can change host/path; enforce credential and egress policies rather than assuming the initial URI template holds for every hop.
- Retries must be safe for the HTTP method/idempotency and remain within total deadline.
- Separate per-attempt and per-business-operation metrics to avoid counting one failure multiple times in SLOs.

### URI Tags on Error Statuses

Even when HTTP returns 404/429/500, the route label should remain `/v1/products/{productId}` when the client knows the operation. Never replace `uri` with a raw error URL or exception message. When a failure occurs before building a request, `none`/`unknown` fallback is reasonable and should have its own dashboard view.

## 18. Limits at `MeterRegistry`: Last Line of Defense

Micrometer `MeterFilter` can cap registrations or drop dangerous tags. Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

public static void addSafetyFilters(MeterRegistry registry) {
    registry.config().meterFilter(
            MeterFilter.maximumAllowableTags(
                    "http.client.requests",
                    "uri",
                    100,
                    MeterFilter.deny()));
}
~~~

Meaning:

- Enforces a cap on distinct `uri` tag values for meters whose names start with `http.client.requests`.
- Once exceeded, `MeterFilter.deny()` rejects registering new meters beyond that cap.
- It **does not fix broken instrumentation**, and metrics for new routes will disappear once the cap triggers.
- `100` is illustrative only; pick based on real route counts, environment, team ownership, and headroom.
- Meter/tag limits apply per registry; check behavior when an app uses multiple registries, composite registries, or adds `MeterFilter` after meters are already registered.

**Warning:** never rely on `MeterFilter.replaceTagValues` as a band-aid regex over raw URLs if mappings can remain variable or merge distinct routes. Fix tag generation at the source first; `MeterFilter` is only a safety net.

### When Unwanted Tags Have Already Reached Production

You can apply `MeterFilter.ignoreTags("userId", "requestId")` or a rule scoped to the affected metric family. However, ignoring a tag does not delete time series already stored in the backend; backend retention, compaction, and operations control historical data lifetime. If PII or secrets entered metrics, treat it as a security incident, not merely a cost issue.

## 19. Balancing Resolution Against Series Count

“Lower cardinality is always better” is not strictly true. If every request carries `uri=unknown`, dashboards cannot pinpoint which endpoint degraded. You need enough resolution for incident triage, without per-user or per-resource granularity.

| Label level | Resolution | Risk |
| --- | --- | --- |
| `uri=unknown` | Aggregate only | Too little detail for debugging |
| `uri=/v1/orders/{id}` | Per route | Good balance |
| `operation=order.cancel` | Per business action | Good if operation catalog is stable |
| `uri=/v1/orders/8123` | Per resource | High cardinality |
| `uri=/v1/orders/8123?token=...` | Contains sensitive query | High cardinality + secret leak |

Keep routes/operations in metrics; use access-controlled traces and logs to inspect individual requests. If a dependency truly has thousands of routes, group by service or operation class while keeping detailed diagnostic metadata in appropriate channels.

## 20. Do Not Conflate Client Errors and Upstream Errors

For example:

- Upstream HTTP 404 for `uri=/v1/items/{id}`: may be a valid not-found.
- Upstream HTTP 429: rate limit, potentially retriable within budget.
- Upstream HTTP 503: availability issue.
- Connect timeout: no HTTP status yet; use corresponding error category.
- JSON decode failure after HTTP 200: may warrant a **contract/deserialize error metric** outside HTTP exchange observation.
- Successful retry after a 503: HTTP requests saw one failed attempt, while the business operation succeeded at degraded latency.

Metrics should separate clearly:

~~~text
http.client.requests              -> Every HTTP exchange
integration.contract.errors       -> Schema/mapper violations
integration.operation.duration    -> End-to-end operation (if applicable)
integration.retry.attempts        -> Controlled retry behavior
reactor.netty.connection.provider -> Connection pool state
~~~

Every supplementary metric must also use **finite operations/routes**, never dynamic URLs or exception text.

## 21. Unit Test: One Template Across Many IDs

The test objective is proving dozens of requests to distinct URLs **produce only a single `uri` tag value**. Uses JUnit 5, Spring Test, and Micrometer; hits no real network.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientUriCardinalityTest {

    @Test
    void manyProductIdsShareOneUriTemplateTag() {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observationRegistry =
                    ObservationRegistry.create();
            observationRegistry.observationConfig()
                    .observationHandler(
                            new DefaultMeterObservationHandler(meters));

            RestClient.Builder builder = RestClient.builder()
                    .baseUrl("https://catalog.partner.example")
                    .observationRegistry(observationRegistry);

            MockRestServiceServer server =
                    MockRestServiceServer.bindTo(builder).build();
            RestClient client = builder.build();

            for (int i = 0; i < 50; i++) {
                String id = "P-" + i;
                server.expect(requestTo(
                                "https://catalog.partner.example/v1/products/" + id))
                        .andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
            }

            for (int i = 0; i < 50; i++) {
                String id = "P-" + i;
                client.get()
                        .uri("/v1/products/{productId}", id)
                        .retrieve()
                        .body(String.class);
            }

            server.verify();

            Set<String> uriTags = meters.getMeters().stream()
                    .filter(m -> m.getId().getName()
                            .equals("http.client.requests"))
                    .map(m -> m.getId().getTag("uri"))
                    .collect(Collectors.toSet());

            assertEquals(Set.of("/v1/products/{productId}"), uriTags);
        }
    }
}
~~~

**How to read this test:**

- `server.expect` registers all 50 expectations **before** sending any requests.
- Requests use the URI template overload with 50 distinct IDs.
- Assertions inspect the set of `uri` tag values, not the set of concrete URLs.
- One tag value proves *route isolation* under test config; it does not guarantee production lacks other high-cardinality tags like `client.name` or `tenant`.
- `DefaultMeterObservationHandler` and `MockRestServiceServer` require matching dependencies; verify exact APIs if using another Micrometer/Spring version.

### Counter-Test: Tagging Raw Paths Creates Many Meters

The method below can be added to the same test class above (reusing the declared JUnit, `Timer`, and `SimpleMeterRegistry` imports):

~~~java
@Test
void rawUrlTagCreatesManyDifferentMeters() {
    try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
        for (int i = 0; i < 20; i++) {
            Timer.builder("unsafe.example")
                    .tag("uri", "/v1/products/P-" + i)
                    .register(meters)
                    .record(java.time.Duration.ofMillis(5));
        }

        long meterCount = meters.getMeters().stream()
                .filter(m -> m.getId().getName()
                        .equals("unsafe.example"))
                .count();

        assertEquals(20L, meterCount);
    }
}
~~~

This second test **illustrates the broken mechanism**, not code to ship in an app. It demonstrates how varying `uri` tags under one metric name register separate meters.

## 22. HTTP Integration Cardinality Test Matrix

| Scenario | Input | Expected |
| --- | --- | --- |
| 100 product IDs | `/v1/products/{productId}` | One `uri` tag for the endpoint |
| String concatenation | `"/v1/products/" + id` | Test catches dynamic tag or lost template |
| `uri(URI)` | Already-expanded full `URI` | Finite fallback tag; never full URL |
| Different query values | `?q=alpha`, `?q=beta` | Query values absent from metrics |
| 10 optional query params | Multiple key combinations | Does not exceed defined routes/operations |
| 500 tenants | Path `/tenant/{tenantId}/...` | Tenant ID absent from tags |
| Dynamic hostname | Tenant subdomains | `client.name`/operation policy bounds values |
| 404/429/503 on same endpoint | Varying statuses | URI template stays constant; status reflects error |
| Timeout before response | Connect timeout | Finite error/status fallback |
| Two retries | 503 then 200 | 2 HTTP attempts without creating new URI tags |
| Cross-host redirect | 302 response | Zero token leaks; host/URI tags follow policy |
| Pre-signed URL | Query with secret | Zero signatures in metrics or logs |
| Unicode / special chars | SKU requiring encoding | Valid URI expansion; template unchanged |
| Unknown URI | Freeform plugin | `unknown` fallback, never raw path |
| Schema/operation change | v1 to v2 | Route catalog updated, drift reviewed |
| Tracing enabled | Span/URL metadata | Zero PII leaks and no arbitrary metric tags copied from span attributes |

### Why Real HTTP Integration Tests Matter

Unit testing a route formatter proves the allowlist works, not what Spring/Netty actually emits as tags. Use a mock HTTP server or local test server to inspect **meter IDs after real requests**, covering status handlers, retries, filters, query building, and redirects. With `WebClient`, a fake `ExchangeFunction` helps test request metadata, yet an integration test against the real connector is still needed to catch transport-layer metric differences.

## 23. Inspecting Metrics in a Running System

After the application issues requests across varied IDs, query the Spring Boot Actuator metrics endpoint if enabled and properly access-controlled.

Conceptual example:

~~~text
GET /actuator/metrics/http.client.requests

Result:
 - availableTags: method, uri, client.name, status, outcome, error
 - uri values: /v1/products/{productId}, /v1/orders/{orderId}, ...
~~~

Exact output shape depends on Actuator version and registered meters. Route names may appear under `uri` or a schema determined by a custom convention. **Never expose Actuator metrics endpoints publicly** without authentication and network controls.

### Prometheus Queries — Verify Actual Names First

Micrometer's Prometheus registry typically exports the HTTP client timer under names such as:

~~~promql
http_client_requests_seconds_count
http_client_requests_seconds_sum
~~~

These are **examples**—check your actual exporter; do not hardcode these names if custom naming or conventions changed them. Count distinct URI values:

~~~promql
count(count by (uri) (http_client_requests_seconds_count))
~~~

Top URI tags with the most series:

~~~promql
topk(
  20,
  count by (uri) (http_client_requests_seconds_count)
)
~~~

Request rate per template:

~~~promql
sum by (uri) (
  rate(http_client_requests_seconds_count[5m])
)
~~~

When histograms are enabled on the meter, compute latency percentiles per URI:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
~~~

Without histogram buckets, `_bucket` queries will return nothing. Filter by `job`, `service`, or `client_name` on multi-app dashboards; avoid overly broad wildcard queries when the backend is already struggling with high cardinality.

### When You Spot `/v1/products/P-123` in Tags

If a query returns:

~~~text
uri=/v1/products/P-101
uri=/v1/products/P-102
uri=/v1/products/P-103
...
~~~

audit callers using `uri(dynamic String)` or custom timers/conventions copying the real URL. Do not just raise backend retention/ingest caps and ignore the leak.

## 24. Estimating Cardinality Budgets Before Deployment

Suppose a service has:

- 15 operation templates.
- 4 HTTP methods.
- 6 status/outcome groups.
- 5 dependencies.
- 3 regions.

Theoretical maximum combinations when all dimensions are independent:

\[
15 \times 4 \times 6 \times 5 \times 3 = 5\,400
\]

This is not an exact series forecast: a single operation may use only one method, not all statuses occur, and timer histograms increase backend series count. Still, the product gives an initial budget and flags whether any unbounded tag is creeping in.

### Budgeting Process

1. List meter names tied to outbound HTTP.
2. For each meter, build a **tag key inventory** and document each tag's data source.
3. Define allowed value sets or practical upper bounds per key.
4. Estimate combinations and resulting backend series per exporter.
5. Enforce guardrails in code/tests, `MeterFilter`s, and monitoring.
6. Monitor active series, churn, and growth per deployment.
7. Review the budget whenever adding endpoints, tenant routing, or new error types.

### Churn Matters as Much as Active Cardinality

A metrics backend might hold 20,000 active series at any instant yet ingest millions of **new** series per day if request IDs rotate continuously. Alongside active series, track **series churn** and metric ingestion rate where supported.

## 25. Tags Beyond URI That Need Governance

| Tag | Valid value set | Common mistake |
| --- | --- | --- |
| `dependency` | Finite upstream names | Dynamic full host URL |
| `operation` | Predefined use-case names | Raw path |
| `method` | GET/POST/PUT/DELETE... | Arbitrary user-supplied method |
| `status` | 200, 404, 429, 503 or finite groups | Status + error message |
| `status_class` | 2xx/3xx/4xx/5xx/IO_ERROR | Timestamp of error instead of status |
| `error` | Controlled class/category | `exception.getMessage()` |
| `retry` | `first`/`retry`/`exhausted` or bounded count | Unbounded attempt number |
| `region` | Approved region list | Coordinates/IP or random zone |
| `tenant_tier` | `free`/`basic`/`pro`/`enterprise` | Attaching `tenantId` |
| `uri` | Route catalog | Expanded URL |
| `client.name` | Finite host/dependency where appropriate | Unbounded dynamic subdomains |
| `trace_id` | **Never a metric tag** | One series per request |
| `user_id` | **Never a metric tag** | Cardinality and privacy |
| `query` | **Never a metric tag** | Free text / PII |
| `http.url` | **Never a metric tag** | Signed URL/secrets + series explosion |

### Never Put HTTP Error Bodies into Labels

An upstream might return:

~~~json
{
  "error": "Order 827334 for customer alice@example.com not found"
}
~~~

This contains PII and dynamic IDs. Map it to finite values like `error_category=NOT_FOUND` or `contract_error=INVALID_RESPONSE`. If raw error details are needed for troubleshooting, enforce clear redaction, retention, access control, and auditing rules.

## 26. Logging, Traces, and Correlation Are Not Metric Labels

Three telemetry types answer three questions:

| Type | Question | Data to include |
| --- | --- | --- |
| **Metrics** | Which endpoint has rising error rates or latency? | Route template, status class, dependency |
| **Traces** | Which services did a specific call traverse, and where was it slow? | Trace/span IDs, service dependency, sanitized attributes |
| **Logs** | What exactly failed? | Correlation ID, error code, PII-filtered context |

A safe JSON log:

~~~json
{
  "event": "outbound_http_failure",
  "dependency": "catalog",
  "operation": "product.get",
  "uriTemplate": "/v1/products/{productId}",
  "statusClass": "5xx",
  "errorCategory": "UPSTREAM_UNAVAILABLE",
  "correlationId": "trace-42"
}
~~~

`correlationId` in logs can take many distinct values, yet **must never be copied into a metric tag**. For trace attributes containing concrete URLs, strip query tokens and sensitive IDs per policy rather than capturing everything by default.

### Metric Exemplars Eliminate Putting Trace IDs in Labels

In backends supporting exemplars, a metric data point can link directly to a sample trace. Use standard exemplar/tracing integration instead of adding a `traceId` tag to timers. Not all exporters, registries, or dashboards support exemplars; verify your stack.

## 27. When Cardinality Has Already Exploded in Production

Response order:

1. **Identify the offending meter and tag:** check registry cardinality, top label values, and series churn.
2. **Isolate the change:** recent deployment, dynamic template, interceptor, generated client, or custom `ObservationConvention`.
3. **Check for secret/PII leakage:** if URLs carried tokens/emails/user info, trigger the sensitive-data incident procedure.
4. **Fix at the source:** remove raw URL tags and switch to templates/allowlisted operations.
5. **Apply a short-term guardrail:** targeted `MeterFilter` ignore/deny on that metric/tag without blinding critical metrics.
6. **Deploy verification tests:** assert many IDs yield a bounded number of URI tags.
7. **Assess backend residue:** old series persist until retention expires; manage per backend storage policy.
8. **Adjust dashboards/alerts:** avoid losing visibility while temporarily bucketing routes into `unknown`.
9. **Add static checks / code review rules:** block direct use of `request.getURI()`/`url.toString()` as tags.

**Never wipe the entire metrics database** just to shrink series counts if that data is needed for incident triage or audit compliance. Follow backend operational procedures, prioritize fixing the emitter, and address data-exposure risks.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `uri("/v1/items/" + id)` | Every ID can become a distinct template | Use `uri("/v1/items/{id}", id)` |
| Putting raw full URL in a Timer tag | One meter/series per resource | Use URI template/operation |
| Assuming `uri(URI)` always preserves templates | Often collapses to `none` | Use template API or operation mapping |
| Assuming query placeholders guarantee path-only | URI tag may keep query keys | Test and normalize via convention |
| Tagging `tenantId`/`userId`/`traceId` | Series explosion, privacy risk | Keep in controlled logs/traces only |
| Fixing `uri` while ignoring `client.name` | Dynamic hosts still explode series | Egress allowlist + dependency grouping |
| Tagging exception messages | Unbounded values and potential PII | Error category or exception class |
| Replacing digits via regex to guess routes | Mis-maps/misses UUIDs and slugs | Owned route catalog |
| Adding a new global timer wrapping HTTP requests | Double-counting, semantic drift | Use standard Observation or distinct metric |
| Dropping all URI tags | Blind to which endpoint slowed down | Route allowlist + bounded fallback |
| Relying on `MeterFilter` as the root fix | New metrics silently drop | Fix source instrumentation |
| Exporting high-cardinality URLs to metrics | Backend cost and privacy risk | Keep high-card in governed traces/logs |
| Enabling histograms across every tag combination | Multiplies bucket series | Budget histograms by use case |
| Not testing route changes across API versions | Metric schema drift | Contract/fixture reviews |
| Adding `requestId` tag per retry attempt | New series per attempt | Same route, bounded attempt category |

## 29. Production Checklist

- [ ] HTTP operations have stable URI templates or a finite operation catalog.
- [ ] Spring `RestClient`/`WebClient` use URI template overloads whenever path IDs exist.
- [ ] Dynamic URLs are never concatenated and passed as templates or metric tags.
- [ ] Registry/`ObservationHandler`/Actuator config actually produces metrics.
- [ ] Verified exported `uri` stays templated or uses a finite fallback.
- [ ] Custom `ObservationConvention` never reads raw paths/URLs or query values.
- [ ] `client.name`, `dependency`, and other tags have bounded value sets.
- [ ] `userId`, `tenantId`, `traceId`, tokens, emails, and signed queries are excluded from metric tags.
- [ ] Optional query params / HTTP interfaces / declarative clients tested for template drift.
- [ ] Manual JDK `HttpClient` metrics pull routes from an enum/allowlist.
- [ ] Response statuses, timeouts, and retry attempts use finite labels.
- [ ] Traces/logs enforce redaction and privacy policies; `http.url` is not unrestricted.
- [ ] `MeterFilter`/cardinality detectors are configured as defense-in-depth.
- [ ] Metrics/alerts watch for unexpected spikes in `unknown` fallback.
- [ ] Dashboards separate HTTP attempts, overall operations, and pool metrics.
- [ ] Monitoring tracks active series/series churn and ingestion budgets where supported.
- [ ] Tests verify 100+ IDs yield bounded URI tags, plus query/tenant/redirect cases.
- [ ] Route or convention changes undergo metric schema compatibility review.

## 30. Practice Exercise

**Scenario:** A Java 17 + Spring Boot app calls three dependencies:

- Catalog: 50,000 product IDs, route `/v1/products/{productId}`, `RestClient`.
- Orders: 2,000 tenant IDs, route `/tenant/{tenantId}/orders/{orderId}`, `WebClient`.
- Export: file downloads using object storage pre-signed URLs, JDK `HttpClient`.

A pull request changed `RestClient` to `uri("/v1/products/" + productId)`; `WebClient` metrics added `tenantId` and per-tenant subdomain `client.name`; the JDK manual timer tagged `request.uri().toString()`. The monitoring backend jumped from a few thousand to hundreds of thousands of series, with signs of query tokens appearing in labels.

**Tasks:**

1. Identify the three main cardinality culprits and at least one security risk.
2. Propose a URI template or operation name for each dependency.
3. Choose a `client.name` tagging strategy for dynamic tenant hostnames.
4. Write a test proving Catalog with 1,000 IDs emits only one URI tag.
5. Design a fallback metric when a route is unrecognized.
6. Propose a temporary `MeterFilter` and how to detect dropped metrics.
7. Design post-fix latency and error-rate dashboards.
8. Outline an incident procedure for query tokens leaked into the metrics backend.

**Solution guide:**

- Catalog uses `.uri("/v1/products/{productId}", productId)`; `uri` tag stays templated.
- Orders uses `uri=/tenant/{tenantId}/orders/{orderId}` or stable `operation=orders.lookup`, omitting `tenantId`; hosts are governed per route/dependency or allowlisted group.
- Export JDK timer uses `operation=artifact.download`/`uri=unknown` from an enum, never signed URLs.
- Error/status tags use finite groups without exception messages or IDs.
- Tests execute multiple IDs and inspect `MeterRegistry.getMeters()`/Actuator tags, not just string formatters.
- `MeterFilter` relieves immediate pressure while monitoring emitted URI labels, `unknown` fallbacks, total requests, and monitoring agent logs.
- Triage leaked sensitive data per security policy: restrict access, evaluate token compromise, rotate if needed, handle formal retention/deletion, and audit.

## 31. Self-Check Questions

1. What is metric cardinality?
2. Why can the same 1,000 requests create either a handful of series or 1,000 series?
3. How does a URI template differ from an expanded URL?
4. Why is `.uri("/v1/orders/" + id)` risky?
5. When calling `.uri(URI)`, does Spring default to putting the raw URL into the `uri` tag?
6. Which cardinality group does `http.url` belong to in Spring client observations?
7. Why must high-cardinality trace attributes still protect privacy?
8. Do query values automatically become tags when using a URI template?
9. Why can optional query keys still increase cardinality?
10. With multi-tenant dynamic hostnames, is fixing `uri` alone enough?
11. When should you use a stable operation name instead of a URI template?
12. Why avoid regex replacement of digits with `{id}`?
13. When using JDK `HttpClient`, where should the route label come from?
14. Why does `MeterFilter.maximumAllowableTags` not replace fixing instrumentation?
15. Should exception messages or trace IDs ever be metric labels?
16. Do three HTTP retries emit three HTTP observations or one business observation?
17. Why should status 503 not alter the URI label?
18. What can a `MockRestServiceServer` test verify, and what can it not verify?
19. When enabling Prometheus histograms, how does cardinality affect series count?
20. If signed URLs appear in metrics, is it only a performance incident or also a security incident?

**Suggested answers:** (1) Number of distinct label-value combinations. (2) Whether tags stay constant or embed per-request IDs. (3) Templates have placeholders; expanded URLs have concrete values. (4) Dynamic strings can become distinct “templates”. (5) No; it typically falls back to `none`. (6) High. (7) URLs/PII/tokens can leak in traces. (8) They should not; verify actual convention and never copy raw queries. (9) Distinct query-key template combinations multiply. (10) No; `client.name` may still be dynamic. (11) Signed URLs, dynamic unknown routes, or clients that lose templates. (12) Easily over-replaces or misses variants. (13) Application-owned operation enum/allowlist. (14) It drops/caps new meters and risks losing visibility. (15) No. (16) Per framework, three attempts; overall operation metric depends on design. (17) URI template describes the operation, not the status. (18) Verifies requests and meter tags, not real sockets/pools when mocking transport. (19) Each tag combination adds multiple bucket/sum/count series. (20) Both—it is a security/privacy incident requiring incident response.

## References

- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `http.client.requests`, low-cardinality `uri`, `client.name`, `http.url`, and conventions.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): URI template expansion, builders, message conversion, and HTTP clients.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive URI building, observations, and client lifecycle.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP client instrumentation via builders, metric names, and registries.
- [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high cardinality, handlers, and metadata.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting meters with excessive tag values.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `ignoreTags`, `replaceTagValues`, and `maximumAllowableTags`.
- [Spring Framework — DefaultClientRequestObservationConvention API](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/http/client/observation/DefaultClientRequestObservationConvention.html): extension points to customize the `uri` tag.
- [Micrometer — Core Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meter IDs, tag conventions, and registries.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): semantic conventions and mapping across telemetry systems.
- [RFC 6570 — URI Template](https://www.rfc-editor.org/rfc/rfc6570): URI template syntax and expansion concepts.

**Key takeaway:** Use the real URL to **send the HTTP request**; use a stable URI template or operation name to **record metrics**. Bounding cardinality does not stop at `uri`—it applies to **every** tag carrying dynamic values, especially host, tenant, query, and error message. Maintain the boundary between low and high cardinality, test real metrics output, and treat `MeterFilter` as a safety net rather than a substitute for sound instrumentation.
