# Base URL, URI Variables, Default Headers, and Per-Target Configuration

## 1. From individual HTTP calls to a consistently configured client

In the **Spring RestClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, designing a reliable HTTP client is not just about calling the right `GET` or `POST`. When an application integrates with multiple external systems, each system typically has a different host, API version, authentication mechanism, required headers, timeout, connection limit, and error contract.

Suppose an order management application needs to call three systems:

| Target system | Illustrative Base URL | Convention | Distinct requirements |
| --- | --- | --- | --- |
| Catalog | `https://catalog.partner.example` | `/v1/items/{sku}` | Returns JSON; has application identification header |
| Billing | `https://billing.partner.example` | `/api/invoices/{id}` | Dedicated Bearer token; strict timeout |
| Shipping | `https://ship.partner.example` | `/v2/labels` | Requires idempotency key, handles `202 Accepted` |

If hosts and headers are scattered across dozens of methods:

~~~java
// Do not scatter endpoint configuration across individual methods:
restClient.get()
        .uri("https://catalog.partner.example/v1/items/" + sku)
        .header("X-Client", "integration-app")
        .retrieve()
        .body(String.class);
~~~

many problems arise: broken URI concatenation when data contains `/` or `?`; forgotten headers; accidentally copying Billing's token to Catalog; difficulty switching between staging and production; not knowing which HTTP instance uses which proxy, TLS, or timeout settings.

The solution is to treat **each target system as a configuration unit**, using `RestClient.Builder` to centralize stable values, and then passing per-call varying data via URI variables, query parameters, and request-specific headers.

### API scope

Examples use Java 17+ and **Spring Framework 6.1+** (`RestClient` was introduced in Spring 6.1); transport configuration code using Java 21 will be noted explicitly. Spring Boot applications typically receive an auto-configured `RestClient.Builder`, though the actual Spring/Boot version and request factory should still be checked. The material below uses common APIs in Spring 6.1/6.2; do not assume all newer Spring 7 features exist on older versions.

## 2. RestClient overview and request construction flow

`RestClient` is a synchronous HTTP client with a fluent API. It lets you declare the method, URI, headers, body, and response handling, while selecting a `ClientHttpRequestFactory` underneath to perform network I/O.

~~~mermaid
flowchart TD
    A["Per-target configuration"] --> B["RestClient.Builder"]
    B --> C["baseUrl / uriBuilderFactory"]
    B --> D["defaultHeader / interceptor"]
    B --> E["ClientHttpRequestFactory, timeout, proxy, TLS"]
    C --> F["Built RestClient"]
    D --> F
    E --> F
    F --> G["Request: method, URI variables, query, per-call headers"]
    G --> H["URI expansion and encoding"]
    H --> I["HTTP transport: DNS, TCP, TLS, connection"]
    I --> J["Response: status, headers, body"]
    J --> K["Error mapping and business outcome"]
~~~

Simple construction:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

String json = catalogClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .body(String.class);
~~~

Here:

1. `baseUrl(...)` defines the default origin for relative URIs.
2. `defaultHeader(...)` sets stable metadata for requests when that header has not been set by the caller.
3. `uri("/v1/items/{sku}", "SKU-17")` expands the URI template instead of doing arbitrary string concatenation.
4. `retrieve()` activates `RestClient`'s status/body handling mechanism.
5. `body(String.class)` retrieves the response body as a string; production code should bound payload size and decode per contract.

Once built, `RestClient` can be used across multiple threads. **The Builder is a configuration object**, and should not be shared and mutated concurrently across active requests. Create the client at startup, reuse it across calls, and let the component owning the transport manage connection lifecycles.

## 3. Base URL: a default origin, not a security boundary

### 3.1. Basic behavior

`baseUrl("https://catalog.partner.example")` allows requests to use relative URIs:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .build();

client.get()
        .uri("/v1/items/{sku}", "ABC-12")
        .retrieve()
        .toBodilessEntity();
~~~

The endpoint built by `RestClient` from the template in this example is `https://catalog.partner.example/v1/items/ABC-12`. Base URL avoids copying the host into every call and centralizes environment changes.

However, a request can supply an **absolute URI**:

~~~java
client.get()
        .uri("https://other.example.com/v1/health")
        .retrieve()
        .toBodilessEntity();
~~~

In the case above, `other.example.com` is **not replaced by the base URL**. Per the Spring API, the base URL is ignored when the request URI is already absolute. Therefore, **`baseUrl` is not a destination allowlist and does not prevent SSRF on its own**. If a URL can originate from a user, scheme, host, port, redirects, and target network addresses must be validated according to egress policy.

### 3.2. Base URLs with paths and slashes

An easily verifiable configuration pattern is putting only the **origin** in the base URL, and the full API path in each method:

~~~java
RestClient orders = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .build();

orders.get()
        .uri("/api/v2/orders/{id}", "ORD-8")
        .retrieve()
        .toBodilessEntity();
~~~

You can also place the `/api/v2` prefix directly inside the base URL. However, how paths and slashes are combined between the base URL and request templates must be tested, especially when changing `UriBuilderFactory`. Do not infer URI merging rules from `java.net.URI.resolve(...)` or arbitrary string concatenation; `RestClient` uses Spring's `UriBuilderFactory` mechanism.

| Design approach | Advantages | Caveats |
| --- | --- | --- |
| Base URL with scheme + authority only | Clear, easy to avoid `/` bugs; version lives in each API path | Paths must be updated if API version changes |
| Base URL with `/api/v2` prefix | Centralizes an upstream's API prefix | Test path merging and slashes across every method |
| Supplying absolute URI on each call | Fits cases where the URL is part of the contract | Ignores base URL; requires destination restrictions and token protection |
| Manual host/path string concatenation | Quick in small demos | Prone to encoding bugs, path traversal, and hard to switch environments |

For integration code with many endpoints, write **unit tests for final URIs** and avoid relying on subtle differences when the base path has or lacks a trailing slash.

### 3.3. Distinguishing `baseUrl` and `uriBuilderFactory`

The builder provides two configuration approaches:

- `baseUrl(String)` is a convenience shorthand for creating a `DefaultUriBuilderFactory` using the base URL.
- `uriBuilderFactory(UriBuilderFactory)` supplies a custom factory, e.g., when controlling the encoding mode or URI construction rules.

**These two options are not additive in the usual sense.** If `uriBuilderFactory(...)` is specified, the custom factory is used and configurations via `baseUrl(...)`/`defaultUriVariables(...)` shortcuts may be ignored. When configuring a custom factory, place the base URI and default variables on the factory itself if you want to retain those behaviors.

Example:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory(
                "https://catalog.partner.example");

uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient client = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

The encoding configuration here expresses the intent to **encode URI template values as data**; choosing an encoding mode must match the version/contract and be tested with special characters. Do not also call `baseUrl(...)` expecting it to override the address in the factory.

## 4. URI variables: data in paths is not URI syntax

### 4.1. Why use templates?

A real SKU may contain spaces, `+`, `/`, or Unicode characters. Error-prone pattern:

~~~java
// Wrong when sku is unencoded data containing reserved characters.
String url = "/v1/items/" + sku;
restClient.get().uri(url).retrieve().body(String.class);
~~~

For example, `sku = "A/B"` can be interpreted as two path segments. `sku = "A?B"` can alter how the parser interprets the query. If `sku` is a logical identifier, the variable's data must be encoded according to the endpoint's context.

A more accurate pattern is a URI template:

~~~java
String sku = "A/B";

String result = catalogClient.get()
        .uri("/v1/items/{sku}", sku)
        .retrieve()
        .body(String.class);
~~~

Spring expands `{sku}` according to the URI builder configuration. With `DefaultUriBuilderFactory` in the appropriate encoding mode, slashes inside variable data are encoded instead of inadvertently creating path hierarchy. **Do not pre-percent-encode values before passing them to an API that may encode them again**; that causes double encoding errors such as `%2F` becoming `%252F`.

### 4.2. Using positional or named variables

Common overloads:

~~~java
// Positional variables:
restClient.get()
        .uri("/v1/stores/{storeId}/items/{itemId}",
                "HCM-01", "SKU-17")
        .retrieve()
        .body(String.class);
~~~

With multiple variables, using a map by name helps avoid swapping positions:

~~~java
import java.util.Map;

Map<String, Object> vars = Map.of(
        "storeId", "HCM-01",
        "itemId", "SKU-17");

String json = restClient.get()
        .uri("/v1/stores/{storeId}/items/{itemId}", vars)
        .retrieve()
        .body(String.class);
~~~

Make sure template placeholder names match map keys. If the API accepts null or missing values, do not rely on `Map.of(...)` (which disallows nulls) to dictate semantics; the adapter should validate inputs and explicitly define behavior when an ID is absent.

### 4.3. `defaultUriVariables` for stable variables

If most endpoints use a variable with a fixed value, such as a client instance's region code, default variables can be configured:

~~~java
import java.util.Map;

RestClient regionalClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultUriVariables(Map.of("region", "vn-south"))
        .build();

String body = regionalClient.get()
        .uri("/v1/regions/{region}/stores/{storeId}",
                Map.of("storeId", "S-01"))
        .retrieve()
        .body(String.class);
~~~

Per-request variables can override default values by name. However, **do not put tenant/user IDs into default variables of a shared client** if those values vary across requests; fixed instance configuration can cause requests to use the wrong tenant.

`defaultUriVariables(...)` is also a shortcut tied to `DefaultUriBuilderFactory`. When using a custom `uriBuilderFactory(...)`, configure default variables on the corresponding factory if needed.

## 5. Query parameters: separating data from `?`, `&`, and `=`

A search API needs to call:

~~~text
GET /v1/items?keyword=java%2Bhttp&state=ACTIVE&page=2
~~~

Here `keyword` has data `java+http`. If queries are concatenated manually, `+` or `&` may be interpreted unexpectedly by the server. Instead of:

~~~java
String uri = "/v1/items?keyword=" + userKeyword
        + "&state=" + state;
~~~

use the URI builder:

~~~java
import java.util.Map;

String keyword = "java+http";

String body = catalogClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("keyword", "{keyword}")
                .queryParam("state", "{state}")
                .queryParam("page", "{page}")
                .build(Map.of(
                        "keyword", keyword,
                        "state", "ACTIVE",
                        "page", 2)))
        .retrieve()
        .body(String.class);
~~~

Query variables are expanded according to URI builder rules; data values are not treated as delimiters inserted by the programmer. For reserved characters (`+`, `&`, `=`, `/`, `%`), test the actual URI on the Spring version in use and ensure the partner decodes consistently.

### 5.1. Multiple values and empty cases

An endpoint might expect `tag=java&tag=spring`:

~~~java
restClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("tag", "java", "spring")
                .build())
        .retrieve()
        .toBodilessEntity();
~~~

The API contract determines how arrays are represented. Do not assume `tag=java,spring`, `tag[]=java&tag[]=spring`, and multiple `tag` parameters are equivalent.

When a filter can be null, decide whether to **omit the query parameter entirely**, **send an empty value**, or **send a special keyword**. These three choices can carry different meanings. Do not blindly append `"null"` to the URL.

### 5.2. Are pre-built URIs re-encoded?

The `uri(String, ...)` overloads give Spring the opportunity to parse and encode via the URI builder; the `uri(URI)` overload accepts an already constructed `URI` object and does not apply the same template encoding pipeline. When using `uri(URI.create(...))` from raw input, the caller must ensure the value is valid, properly encoded, and does not point to an off-allowlist host.

Similarly, when a `uri(builder -> ...)` callback returns a `URI`, use the builder methods to construct and expand variables; do not mix the builder with already percent-encoded string concatenation to avoid double encoding.

## 6. Default headers and per-request headers: drawing a clear boundary

### 6.1. `defaultHeader` only takes effect when the request has not set that header

Example:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();
~~~

If a request does not specify `Accept`, `RestClient` uses the default value above. If a request requires XML and explicitly sets `Accept: application/xml`, the request-level header can override the default value for that header name.

~~~java
String xml = client.get()
        .uri("/v1/export")
        .accept(MediaType.APPLICATION_XML)
        .retrieve()
        .body(String.class);
~~~

Key point to remember: `defaultHeader(...)` is a **fallback**, not an un-overridable command. It keeps normal requests consistent while allowing special cases.

### 6.2. `defaultHeaders` for builder-level header sets

If you need to add, replace, or remove default headers when building the client:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .defaultHeaders(headers -> {
            headers.set("X-Deployment-Region", "vn-south");
            headers.remove("X-Legacy-Client");
        })
        .build();
~~~

This configuration runs when **building the client**. It is not an ideal place to read time-varying access tokens, fresh request IDs, or per-call tenant IDs.

**Do not set body-dependent headers as defaults** such as `Content-Type: application/json` for every request: `GET` typically has no body; some `POST` calls may need `application/x-www-form-urlencoded` or `multipart/form-data`. Let the request/converter layer choose the `Content-Type` matching the body and contract.

### 6.3. Headers that must be attached per call

The following values typically change with each request:

- `X-Correlation-ID`, trace ID, or request ID.
- Idempotency key for a logical operation.
- Expiring Bearer tokens, or tokens with varying scopes/audiences or identities.
- Tenant ID, user ID, or authorization context.
- Language header if language is a user preference.

Example:

~~~java
String result = client.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers -> {
            headers.set("X-Correlation-ID", correlationId);
            headers.set("Idempotency-Key", idempotencyKey);
        })
        .body(orderRequest)
        .retrieve()
        .body(String.class);
~~~

`correlationId`, `idempotencyKey`, and `orderRequest` are data for a single operation prepared by the application. If headers can originate from external input, validate length, character sets, and semantics; never copy raw strings containing CR/LF into headers. When retrying the same order creation operation, use the same idempotency key if supported and specified by the server.

### 6.4. Headers are multi-valued, not a simple map

`HttpHeaders` supports multiple values under the same name. Distinguish:

- `headers.add("X-Feature", "A")`: appends a value to the list.
- `headers.set("X-Feature", "B")`: replaces the list with a single value.
- `defaultHeader(...)`: configures a fallback value for the header name.

If `Authorization` is accidentally `add`ed multiple times, servers/proxies may reject the request or behave unpredictably. For tokens, use `setBearerAuth(...)` or `set(HttpHeaders.AUTHORIZATION, ...)` in a trusted location.

Do not manually set `Host`, `Content-Length`, or connection framing headers with fixed strings; the request factory/HTTP transport is responsible for generating values matching the URI and body.

## 7. Authentication: do not freeze tokens inside a shared RestClient

Risky pattern:

~~~java
// The token will be fixed at client build time and may expire.
RestClient client = RestClient.builder()
        .baseUrl("https://billing.partner.example")
        .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + currentToken)
        .build();
~~~

If the token has an expiration, the client keeps using the stale value until rebuilt. Worse, if a single client instance is shared across multiple identities, a default header can leak session A's token when calling on behalf of session B.

### 7.1. Per-request auth when identity varies

~~~java
String json = billingClient.get()
        .uri("/api/invoices/{id}", invoiceId)
        .headers(h -> h.setBearerAuth(accessTokenForThisRequest))
        .retrieve()
        .body(String.class);
~~~

This is straightforward when the calling layer already has the right token for the request's destination and scope. Do not print tokens to logs and do not place them in URIs/queries.

### 7.2. Interceptor for refreshed service tokens

For server-to-server integrations where all requests through a client share the same **destination and audience**, a `ClientHttpRequestInterceptor` can fetch a fresh token from a provider on each request:

~~~java
import java.util.function.Supplier;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

Supplier<String> tokenSupplier = () -> tokenProvider.currentAccessToken();

ClientHttpRequestInterceptor authInterceptor =
        (request, body, execution) -> {
            String token = tokenSupplier.get();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        };

RestClient billingClient = RestClient.builder()
        .baseUrl("https://billing.partner.example")
        .requestInterceptor(authInterceptor)
        .defaultHeader(HttpHeaders.ACCEPT, "application/json")
        .build();
~~~

`tokenProvider` is an application-implemented component; the example only illustrates the integration point. The token provider must manage expiration, synchronized refresh, secret storage, and token-acquisition errors. Do not refresh indefinitely when the partner returns `401`.

**Redirect security:** the interceptor runs when building the request, but the transport may automatically follow redirects depending on the request factory. If redirected to a different host or downgraded from HTTPS to HTTP, credential forwarding policies must be tested on the real transport. A client attaching tokens should have an **origin allowlist and a restrictive redirect policy**; do not share it with untrusted URLs.

## 8. Dedicated configuration per target system

There should not be a singleton `RestClient` whose base URL constantly changes based on user parameters. Prefer one client per **compatible policy set**.

~~~mermaid
flowchart TD
    A["Integration application"] --> B["CatalogRestClient"]
    A --> C["BillingRestClient"]
    A --> D["ShippingRestClient"]
    B --> E["Catalog Base URL / JSON / catalog token"]
    C --> F["Billing Base URL / mTLS or OAuth / different timeout"]
    D --> G["Shipping Base URL / idempotency / 202 response"]
    E --> H["Transport/pool with clear owner"]
    F --> H
    G --> H
~~~

A configuration set typically includes:

| Component | Per-target example | Why not share blindly |
| --- | --- | --- |
| Base URL | Catalog, Billing, Shipping | Different hostnames, path prefixes, and environments |
| Stable URI variables | `region=vn-south` | Do not mix per-request varying tenants |
| Default headers | Client name, `Accept` | API versions and media types may differ |
| Auth provider | Token audience, API key, mTLS | A token is not necessarily valid on another system |
| Connect/response timeout | 2s/5s, 3s/15s | Depends on SLO and upstream processing time |
| Proxy, DNS, TLS | Corporate proxy, trust store, certs | Each partner has different network requirements |
| Connection pool | Limits, idle policy, eviction | Target systems have different quotas/latencies |
| Retry/redirect | Disable redirects, idempotent retry | Do not treat GET the same as transaction-creating POST |
| Error mapping | Partner-specific error codes | HTTP status alone is insufficient to understand business errors |
| Metrics | `dependency=catalog` | Supports separate SLO tracking and reconciliation |

Per-target configuration prevents "header contamination" and isolates incidents: Billing returning `429` does not mean Catalog needs the same retry policy.

### 8.1. Reading base URLs from deployment configuration

Example configuration structure:

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    client-name: integration-app
    connect-timeout: 3s
    request-timeout: 8s
  billing:
    base-url: https://billing.partner.example
    connect-timeout: 2s
    request-timeout: 5s
~~~

Actual values can be supplied by Spring Boot configuration properties or a secret/configuration service. Base URLs should be validated at startup: in production, accept only `https` with allowed hosts, valid ports, no user-info, and avoid accidental queries/fragments in the base URL.

**Do not put access tokens or passwords in public YAML**. Use a secret provider/vault or an appropriate secret management mechanism. For endpoints that vary by environment, adjust properties per profile rather than editing URL literals in every service method.

### 8.2. Java 21 example: configuring JDK HttpClient transport for an upstream

The following configuration snippet uses `JdkClientHttpRequestFactory` (Spring 6.1+) and Java 21 `java.net.http.HttpClient`. The goal is to clarify ownership of connections, timeouts, and redirects. `RestClient` is only the synchronous API on top; the transport executes TCP/TLS underneath.

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class CatalogHttpConfig {
    @Bean(destroyMethod = "close")
    java.net.http.HttpClient catalogTransport() {
        return java.net.http.HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(
                        java.net.http.HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient catalogRestClient(
            java.net.http.HttpClient catalogTransport) {

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(catalogTransport);

        // The JDK-based factory applies the timeout to the JDK HttpRequest.
        // It is not a timeout for the entire business retry chain.
        factory.setReadTimeout(Duration.ofSeconds(8));

        return RestClient.builder()
                .baseUrl("https://catalog.partner.example")
                .requestFactory(factory)
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

Notable points:

1. `catalogTransport()` is created once and owned by the Spring container; on Java 21, `HttpClient` has `close()` when the context closes.
2. `connectTimeout` applies to establishing a new connection, not every body read operation.
3. `JdkClientHttpRequestFactory.setReadTimeout(Duration)` configures a timeout based on the JDK's request mechanism; do not assume it behaves identically to socket read-idle timeouts on every transport.
4. `Redirect.NEVER` prevents the transport from following `Location` headers outside your control. If an API requires safe redirects, design an allowlist and test the specific policy.
5. `RestClient` reuses the request factory/transport across calls; do not create a new transport in every method.
6. In an application with multiple `java.net.http.HttpClient` beans, use `@Qualifier` to avoid injecting the wrong transport between two target systems.

**Spring Boot note:** if using an auto-configured `RestClient.Builder` from Boot, it may already contain request customizers, observations, and a default transport. Calling `RestClient.builder()` directly creates an independent builder that may bypass Boot customizations; pick an explicit model so you do not lose application telemetry or SSL configuration.

### 8.3. Keeping builder configuration independent across upstreams

A `RestClient.Builder` is **mutable**. If the same builder is modified for Catalog and then modified again for Billing, settings can accumulate and bleed between clients:

~~~java
// Easy to create overlapping configurations if you forget to swap headers/interceptors.
RestClient.Builder shared = RestClient.builder();

RestClient catalog = shared
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-System", "catalog")
        .build();

RestClient billing = shared
        .baseUrl("https://billing.partner.example")
        .defaultHeader("X-System", "billing")
        .build();
~~~

Better yet, create a separate builder per system or clone a safely configured shared builder when supported by the API version:

~~~java
RestClient.Builder common = RestClient.builder()
        .defaultHeader(HttpHeaders.ACCEPT, "application/json");

RestClient catalog = common.clone()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-System", "catalog")
        .build();

RestClient billing = common.clone()
        .baseUrl("https://billing.partner.example")
        .defaultHeader("X-System", "billing")
        .build();
~~~

Even when cloning, **do not share token providers, cookie stores, proxy auth, or stateful interceptors** between two upstreams unless intentional and verified. With Spring Boot, you can inject the prototype/preconfigured builder and apply configuration/cloning appropriate to the bean lifecycle.

## 9. An API adapter with layered URI templates and headers

Example of a Catalog adapter clearly separating **configuration** and **per-call data**:

~~~java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient catalogClient) {
        this.client = catalogClient;
    }

    public record Item(String sku, String name) {}

    public Item findItem(
            String sku, String correlationId, String locale) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        try {
            return client.get()
                    .uri(builder -> builder
                            .path("/v1/items/{sku}")
                            .queryParam("locale", "{locale}")
                            .build(Map.of(
                                    "sku", sku,
                                    "locale", locale)))
                    .accept(MediaType.APPLICATION_JSON)
                    .headers(headers -> headers.set(
                            "X-Correlation-ID", correlationId))
                    .retrieve()
                    .body(Item.class);

        } catch (RestClientResponseException ex) {
            // Has HTTP status: classify 404, 429, 5xx...
            // Do not log ex.getResponseBodyAsString() unconditionally.
            throw mapHttpError(ex);
        } catch (ResourceAccessException ex) {
            // Usually transport/timeout error, may not have a status.
            throw mapTransportError(ex);
        }
    }

    private RuntimeException mapHttpError(
            RestClientResponseException ex) {
        return new IllegalStateException(
                "Catalog HTTP status " + ex.getStatusCode().value(), ex);
    }

    private RuntimeException mapTransportError(
            ResourceAccessException ex) {
        return new IllegalStateException(
                "Catalog transport failure", ex);
    }
}
~~~

This is a minimal example showing where error mapping belongs, not a complete production exception design. A real system needs structured error codes, bounded error body reads, classification of timeout/TLS/DNS, cause/message protection during logging, and business outcome determination. If the API returns `404` to signify "product not found", the adapter can convert it to `Optional.empty()` per contract instead of treating every 404 as an infrastructure error.

### 9.1. Separating three configuration groups

| Group | Examples | Where it lives |
| --- | --- | --- |
| Stable per target | Base URL, shared `Accept`, client name, transport | `RestClient.Builder`, configuration bean |
| Varying per request | SKU, filters, correlation ID, idempotency key, language | `uri(...)`, `headers(...)`, `body(...)` |
| Decided by response | 404 mapping, 429/503 handling, JSON parsing, business status | Adapter/service error handling |

Separating these three groups keeps business methods concise yet transparent: changing the host or timeout does not alter DTO parsing logic; fixing URI construction does not silently alter tokens; error handling does not depend on concatenated URL strings.

## 10. Common mistakes when building URIs and default headers

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Wrong host called despite setting base URL | Request uses an absolute URI | Log safe scheme/host in request factory; test redirects |
| `404` due to wrong path | Base URL contains prefix, template has unexpected slash | Assert final URI with specific unit tests |
| Value `A/B` becomes two path segments | Raw string concatenation instead of template variable or mismatched encoding mode | Test reserved characters in path variables |
| Value `A+B` becomes `A B` on server | Query encoding/decoding conventions differ | Compare request target and server-side parsing |
| URI contains `%252F` | Double encoding `%2F` | Pass raw data into template; avoid encoding twice |
| Malformed URL with multiple `?`/`&` | String-concatenated queries | Use `uriBuilder.queryParam(...)` |
| Default `Accept` missing as expected | Request set its own `Accept` | Check fallback semantics of `defaultHeader` |
| Wrong `Content-Type` on upload POST | Set JSON default for all methods | Set per-body; let message converter choose multipart |
| Expired token keeps being used | Froze Authorization at build time | Use token supplier/interceptor or per-request header |
| Catalog header appears on Billing | Reused mutable builder or interceptor state | Isolate configuration per upstream |
| `RestClient` unexpectedly uses different proxy/SSL | Request factory chosen automatically or Boot customizer | Explicitly configure/observe transport |
| Request never hits total timeout | Only set connect timeout | Design request + caller deadline + retry budget |
| `401` after redirect | Credentials not forwarded per policy or different audience | Check `Location`, origin, and auth flow |
| Request ID changes across attempts of same operation | Generated ID in interceptor without clear scope | Separate logical operation ID and attempt ID |

Do not fix every URI bug by wrapping the whole URL in `URLEncoder`. `URLEncoder` is designed for `application/x-www-form-urlencoded` and can corrupt spaces and path/query delimiters. Use the URI builder in context and test the actual bytes/URI.

## 11. URIs, headers, and security when target systems vary

### 11.1. Base URL is not enough to prevent SSRF

If a method allows users to input a URL and calls:

~~~java
restClient.get()
        .uri(userSuppliedAbsoluteUrl)
        .retrieve()
        .body(String.class);
~~~

then the base URL can be bypassed. Risks include accessing internal services, infrastructure metadata endpoints, administrative paths, and URLs containing credentials.

Measures to combine:

1. Restrict to known endpoints/routes; do not accept unnecessary absolute URLs.
2. Validate scheme, hostname, port, path, and redirect policy against an allowlist.
3. Enforce egress/DNS/network policies to block internal addresses or disallowed destinations, even when DNS changes.
4. Do not forward Bearer tokens or cookies to other hosts outside the allowed audience.
5. Log route templates instead of raw URLs/queries containing user data.

Validating the hostname string before DNS resolution is **not sufficient** to stop techniques that change DNS addresses after the check. For external data that can control the destination, network-layer restrictions are usually required alongside application validation.

### 11.2. Sensitive headers and multi-tenancy

`Authorization`, cookies, `X-API-Key`, and tenant-supplied headers should not be defaulted for every request on a client shared across multiple identities. If a `RestClient` serves only **one fixed machine identity** with the same audience and scope, an auth interceptor may be appropriate; otherwise set headers per request, separate clients, or use a controlled auth context.

Do not use `defaultHeader("X-Tenant", currentTenant)` when `currentTenant` comes from a thread-local or the first request where the client was created. The client can be long-lived, run concurrently, and serve other tenants.

### 11.3. Proxies, TLS, and certificates

An HTTPS base URL does not automatically guarantee every request uses the desired environment's trust store/certificate configuration. `ClientHttpRequestFactory` and the underlying transport determine:

- DNS, proxy, and routing behavior.
- TLS trust store, hostname verification, and mTLS when applicable.
- Connect timeout, request/response timeout, and connection reuse.
- Redirect policy on `301/302/307/308`.

Do not "fix" certificate errors with a trust-all SSL context or by disabling hostname verification. Install the proper CA or mTLS certificate issued for the partner, and verify whether the proxy tunnels or terminates TLS.

## 12. Timeouts, retries, and transport lifecycle per upstream

A reliable HTTP client requires time bounds across multiple layers:

| Timeout/deadline | Applies to | Relation to RestClient configuration |
| --- | --- | --- |
| Connect timeout | Opening a new TCP connection | Set via transport, e.g., JDK `HttpClient.Builder.connectTimeout` |
| Request/response timeout | Time to execute/receive response per transport | E.g., `JdkClientHttpRequestFactory.setReadTimeout`; semantics vary across factories |
| Pool lease timeout | Waiting for an available connection in the pool | Configurable in Apache HttpClient 5 |
| Caller deadline | Total allowed time for the operation | Must include retries, backoff, and parsing/reconciliation if within budget |
| Retry policy | Attempt count and wait intervals | Does not appear automatically just by having `RestClient` |

Do not infer that every `setReadTimeout(Duration)` across different request factories has the same semantics. For instance, the JDK factory relates to `HttpRequest.timeout`, while an Apache HttpClient-based factory has its own response/socket timeout policies.

A `POST /payments` that times out after sending the body may already have been committed by the server. Correct base URLs and headers do not solve this; the client needs an idempotency key or a status-lookup API, and must not retry unconditionally. On `429` with `Retry-After`, evaluate the upstream policy, remaining deadline, and whether the body can be replayed.

**Ownership:** if the application creates a dedicated JDK/Apache transport per upstream, close the owned resources at shutdown; do not close the underlying client after every method call. With Spring Boot, identify which bean owns the pool and who is responsible for calling close/shutdown.

## 13. Testing RestClient configuration without a network

Spring provides `MockRestServiceServer` to verify the exact URI, HTTP method, headers, and response in unit/integration-style tests.

Example using `spring-test` and JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogRestClientTest {
    @Test
    void usesBaseUrlTemplateAndDefaultHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .defaultHeader(HttpHeaders.ACCEPT, "application/json");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                "https://catalog.partner.example/v1/items/SKU-17"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Client-Name", "integration-app"))
                .andExpect(header(HttpHeaders.ACCEPT, "application/json"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-17\"}",
                        MediaType.APPLICATION_JSON));

        RestClient client = builder.build();

        String json = client.get()
                .uri("/v1/items/{sku}", "SKU-17")
                .retrieve()
                .body(String.class);

        org.junit.jupiter.api.Assertions.assertTrue(
                json.contains("SKU-17"));
        server.verify();
    }
}
~~~

**Correct order:** attach `MockRestServiceServer.bindTo(builder)` before calling `builder.build()`, because the mock server replaces the request factory that the builder will use. This test verifies `RestClient`'s URI/headers/behavior at the client API level, but **does not prove that DNS, TLS, proxies, or socket timeouts** behave like production. Those require tests using a real HTTP test server and the exact production transport configuration.

### 13.1. Cases to test explicitly

| Test case | What to assert |
| --- | --- |
| Staging/production Base URL | Requests go to the configured host, no hardcoded host |
| Relative URI with path prefix | Final URI has the correct path whether base URL has a trailing `/` or not |
| Absolute URI passed in | Base URL is ignored; adapter has policy blocking invalid destinations |
| Path variable with `/`, `+`, spaces, Unicode | Values are encoded per contract |
| Query with `&`, `=`, `%` | Not split into unintended parameters |
| `defaultUriVariables` | Default used when not overridden; no tenant bleed |
| Custom `uriBuilderFactory` | Base URL/variables/encoding configured on the real factory |
| Default `Accept` | Present on normal requests |
| Per-request `Accept` | Overrides default as expected |
| Authorization token refresh | Two requests across a refresh boundary send the new token |
| `Content-Type` header | GET is not forced to JSON; form/multipart use proper media type |
| Two `RestClient`s for different upstreams | Headers, tokens, request factories do not leak across systems |
| `404`, `429`, `503` | Mapped to proper error types, not lumped into network errors |
| HTTP 200 with business error payload | Adapter does not equate 2xx with business success |
| Redirect to another host | Does not leak Authorization/token and does not bypass allowlist |
| Proxy/TLS/timeouts | Tested with real transport, simulating refused connections and slow responses |
| `POST` retry after timeout | Preserves idempotency, avoids duplicate side effects |

When testing headers/URIs, avoid printing real access tokens and sensitive data in assertion output. Use dummy fixtures, test tokens, and test server URLs.

## 14. Observing URIs and headers without leaking data

In logs/metrics, typically useful fields are:

| Field | Appropriate recording |
| --- | --- |
| Dependency | `catalog-partner`, `billing-partner`, `shipping-partner` |
| Operation | `getItem`, `createInvoice` |
| HTTP method | `GET`, `POST` |
| Route template | `/v1/items/{sku}`, not real IDs |
| HTTP status | `200`, `404`, `429`... if a response was received |
| Failure kind | `DNS`, `CONNECT`, `TLS`, `TIMEOUT`, `HTTP_STATUS`, `CONTRACT` |
| Attempt/deadline | Attempt number and time budget |
| Correlation ID | Validated, length-bounded ID |
| Elapsed | Total operation duration and per-attempt duration |

Do not log `Authorization`, `Cookie`, API keys, raw queries containing tokens, large request/response bodies, or dynamic hostnames containing user data. When using interceptors for logging, avoid reading the body stream solely to log it: doing so can consume the body, increase memory usage, and alter behavior.

Separate three levels of observability:

1. **Logical operation:** a single business action may call the API multiple times due to retries.
2. **HTTP exchange:** each request/response to the upstream, which may involve redirects or authentication challenges.
3. **Business outcome:** completed, in progress, rejected, or indeterminate.

A `202 Accepted` response from Shipping may represent an operation that was accepted but not yet completed. Persist the operation ID and track status per contract rather than immediately marking `COMPLETED` just because the request used the right base URL and headers.

## 15. Practical scenario: three clients for three partners

You are building an application integrating three services:

- **Catalog**: `GET /v1/items/{sku}` with query `locale`; `Accept: application/json`.
- **Billing**: `POST /api/invoices`; dedicated Bearer token and 5-second timeout; requires idempotency key.
- **Shipping**: `POST /v2/labels`; returns `202` with operation ID; uses mTLS and may return `429`.

Design requirements:

1. Define separate configurations for base URL, transport, timeouts, auth, and default headers per upstream.
2. Build `RestClient`s using independent or safely cloned builders, never concatenating host/path from arbitrary input.
3. For Catalog, pass `sku = "A/B"` via a path variable and `locale = "vi-VN"` via query builder; verify the URI is encoded properly.
4. For Billing, do not freeze the access token at build time; use an auth supplier or per-request header.
5. For Shipping, disallow automatic redirects outside authorized domains; verify mTLS certificates.
6. For `POST`s, keep the same idempotency key across attempts of a single operation if the API supports it; record an unknown outcome upon timeout after sending.
7. Write `MockRestServiceServer` tests for URIs/default headers/request overrides, plus integration tests against a fake HTTP server for socket errors, slow responses, and redirects.
8. Emit logs/metrics with dependency, operation, route template, status, and latency, without exposing tokens, sensitive SKUs, or raw request bodies.

**Success criteria:** clients generate proper host/path/query/headers; upstreams have isolated policies; URI variables and dynamic headers are handled safely; timeouts and errors are classified; HTTP status is never confused with business outcome.

## 16. Key takeaways

1. **Base URL** solves default origin identification for relative URIs; absolute URLs can bypass the base URL, so base URL is **not a security allowlist**.
2. **URI template variables** encode data in context. Do not concatenate raw input into paths/queries and do not manually percent-encode before the builder encodes.
3. **defaultUriVariables** fits stable values on a client, not tenant/user IDs that vary per request.
4. **defaultHeader** provides a fallback if a request omits that header; `defaultHeaders` allows adjusting the default set when building the client.
5. **Dynamic headers** like correlation IDs, bearer tokens, and idempotency keys must be attached per request or via a policy-driven provider/interceptor, never "freezing" sensitive values.
6. **One upstream, one compatible policy set**: base URL, auth, timeouts, TLS/proxy, pooling, retries, and error mapping must be clearly separated.
7. **Custom `uriBuilderFactory`** can override `baseUrl`/`defaultUriVariables` shortcuts; configure encoding and base URI on the actual factory and test the final URI.
8. **RestClient is a synchronous client**; the request factory determines I/O details. Timeout/redirect/SSL configurations must be verified with the real transport.
9. **MockRestServiceServer** is well suited for verifying URIs and headers, but DNS/TCP/TLS errors require testing with a real server/transport.
10. **Reliability does not stop at HTTP 2xx**: read the business contract, preserve idempotency on retries, and track indeterminate outcomes after timeouts.

Properly managing base URLs, URI variables, default headers, and per-target configurations makes Spring `RestClient` a maintainable, testable, and safer adapter layer when integrating multiple APIs across unstable network conditions.

## 17. References

- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): creating `RestClient`, builder configuration, URIs, responses, and request factories.
- [Spring Framework 6.2 — RestClient.Builder API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `baseUrl`, `defaultUriVariables`, `uriBuilderFactory`, `defaultHeader`.
- [Spring Framework 6.2 — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): factory using JDK HttpClient and timeout configuration.
- [Spring Framework — Testing client applications](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): `MockRestServiceServer` and real server testing.
- [Spring Framework — URI links and encoding](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html): URI templates, encoding modes, and URI builders.
