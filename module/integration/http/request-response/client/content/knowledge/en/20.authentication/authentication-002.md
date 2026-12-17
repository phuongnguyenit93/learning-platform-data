# API Keys via Headers and Secret Configuration Management

## 1. Lesson Objectives

In the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must do more than send the right URI, method, headers, and body; it must also prove its authorization to call the API without leaking credentials in logs, URLs, exceptions, retries, or redirects.

An **API key** is typically a secret string issued by the target system to an application, partner, or account. An illustrative API contract:

~~~http
GET /v1/items/SKU-17 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
X-API-Key: example-key-not-real
~~~

The string `example-key-not-real` is for documentation only and grants no access. Never put real API keys in articles, Git, source code, test snapshots, screenshots, or logs.

Objectives after this lesson:

1. Distinguish API keys, Bearer tokens, and other authentication mechanisms.
2. Send the key in the exact header specified by the upstream contract.
3. Manage secret sources by environment, dependency, tenant, and access permissions.
4. Build clients that share connections without mixing up keys across target systems.
5. Support key rotation, revocation, and cache control without logging secrets.
6. Test 401, 403, 429, redirects, timeouts, and abnormal network failures.
7. Emit operational metrics/logs without leaking credentials.

Examples use Java 17+, Spring Framework 6.1/6.2, and Spring Boot 3.x; the JDK HttpClient lifecycle snippets explicitly note where Java 21 is required.

## 2. What an API Key Is and Is Not

An API key may act as a **credential**: the server accepts the request if the key is valid. In some APIs, the key only identifies the client/quota tier while authentication additionally requires OAuth, mTLS, or request signing. Never assume every string labeled an API key is a complete authentication mechanism.

| Mechanism | Example transmission | Key difference |
| --- | --- | --- |
| API key | `X-API-Key: <key>` | Opaque string; scope/rotation depends on provider |
| Bearer token | `Authorization: Bearer <token>` | Usually carries audience, scope, expiry per protocol |
| HTTP Basic | `Authorization: Basic ...` | Base64-encoded username/password, not encryption |
| mTLS | Client certificate in TLS handshake | Manages private keys, truststores, and renewal |
| Signed request | HMAC or canonical request signature | Must protect signing key and prevent replay |

API keys usually identify an **application or partner account**, rather than automatically identifying an end user. For multi-tenant systems, keep business access controls separate instead of treating a shared key as sufficient proof for every action.

### 2.1. A key is reusable data

If knowing the key alone suffices to call the API, anyone who obtains it can send requests from another machine. Mitigations include minimal key scopes, quotas, IP/network restrictions if supported by the provider, supplementary mTLS, auditing, rotation, and revocation. No single control replaces protecting the key value itself.

## 3. Why Send It via a Header?

Whenever upstream accepts a header, do not place the API key in the query string or path.

~~~http
# Not recommended when the API offers an equivalent header:
GET /v1/items?api_key=example-key-not-real HTTP/1.1
Host: catalog.partner.example
~~~

~~~http
# Illustrative header contract:
GET /v1/items HTTP/1.1
Host: catalog.partner.example
X-API-Key: example-key-not-real
~~~

URLs can appear in reverse proxy access logs, APM, browser history, exception messages, copied links, and cache keys. Putting the key in a header reduces certain exposure surfaces, **but does not automatically make the header secret**: proxies, Feign FULL loggers, OkHttp logging interceptors, or WebClient filters can still log raw headers.

| Location | Risk | Recommendation |
| --- | --- | --- |
| Query/path | Raw URLs logged, traced, shared | Avoid when provider supports headers |
| HTTP header | Header logs, redirects, proxies | Follow contract, redact, and restrict redirects |
| Body | Body logs/payload archives; inapplicable to all methods | Use only if required by provider |
| Cookie | Session state/cookie jar can leak across tenants | Do not turn an API key into a cookie on your own |

Even when the key is in a header, you must still use HTTPS/TLS and verify certificates/hostnames. If TLS terminates at a reverse proxy, that proxy can see the key; keep it within the trust boundary and control logging.

## 4. Header Name and Value Must Follow the API Contract

There is no single standard API key header across all providers:

~~~http
X-API-Key: example-key-not-real
~~~

~~~http
Api-Key: example-key-not-real
~~~

~~~http
Authorization: ApiKey example-key-not-real
~~~

The last form is valid only if the provider documents the `ApiKey` scheme; do not change it to `Bearer` or add prefixes when the provider expects a raw opaque string.

Identify in the contract: header name, value prefix, key scope, host/environment, quota, expiry, rotation, responses for invalid key or missing permissions, and whether two keys overlap during transitions.

HTTP header names are case-insensitive per protocol, while key values are usually case-sensitive. Do not automatically lowercase or trim secret contents. For authentication headers, prefer replacing the value rather than unconditionally appending multiple headers with the same name.

~~~java
// Spring HttpHeaders: replaces the existing value.
headers.set("X-API-Key", apiKey);
~~~

~~~java
// OkHttp Request.Builder: replaces header by name.
requestBuilder.header("X-API-Key", apiKey);
~~~

A single layer should own authentication. If both a service method and an interceptor attach the key, requests may send duplicate headers or unintended overrides.

## 5. Secret Lifecycle: Provisioning, Usage, Rotation, and Revocation

~~~mermaid
flowchart LR
    A["Provider issues key"] --> B["Store in secret store"]
    B --> C["Workload reads with least privilege"]
    C --> D["Client sends header to permitted origin"]
    D --> E["Observe status / quota / usage"]
    E --> F["Rotation: create new key"]
    F --> G["Update cache/deployment"]
    G --> H["Verify new version usage"]
    H --> I["Revoke old key"]
    I --> J["Audit and check for copies"]
~~~

| Step | Responsibility |
| --- | --- |
| Provision | Create key with right partner, scope, quota, and owner |
| Store | Encrypt at rest, enforce access control, and audit |
| Deliver | Workload identity authorized to read only the needed secret |
| Use | Send key only to allowed host/scheme/port |
| Rotate | Versioning, refresh policy, and overlap if upstream supports it |
| Revoke | Disable old or compromised keys |
| Audit | Track usage/rotation without exposing values |

Do not equate rotation with editing an environment variable. Running clients may still hold a default header captured at startup or cache the old key. A safe rotation verifies all instances have switched versions before revoking the old key when the provider supports overlap.

## 6. Where to Store API Keys and Specific Risks

| Source | Benefits | Limitations |
| --- | --- | --- |
| Secret manager / vault | Audit, RBAC, versioning, rotation integration | Depends on identity, network, and refresh/caching |
| Mounted secret file | Easy filesystem permissions and volume updates | Requires proper reload/watch in deployment |
| Environment variable | Convenient locally or in containers | Exposed via process inspection, dumps, CI diagnostics |
| Spring Environment property | Integrates cleanly with configuration | Plaintext sources can leak if unprotected |
| Kubernetes Secret | Workload integration | Base64 **is not encryption**; needs RBAC/encryption at rest |
| Hardcoded in Git/config file | Quick during experiments | **Never use real keys**: leaks via history and clones |
| CLI argument | Easy manual invocation | Visible in process lists and shell history |

In production, prefer a secret manager or platform injection mechanism with least-privilege identities, auditing, and rotation. A Catalog production key must never be accessible to a workload that only calls Billing staging.

### 6.1. Keep keys off visible surfaces

Commonly overlooked locations:

- Auto-generated `toString()` on `record ApiConfig(String apiKey)` or Lombok `@Data`.
- Spring Actuator `env`/`configprops` if exposure/masking is insufficient.
- HTTP request/response debug logging.
- Tracing spans containing headers, URI queries, or exception messages.
- Heap/crash dumps, build artifacts, CI logs, backup files.
- Test reports where failed assertions print real credentials.

If a DTO/config holds a key, prevent it from being logged or serialized by default. Use a secret wrapper with a redacted `toString`, restrict scope, and manage access rights. Immutable `String` cannot be reliably wiped from the heap; do not claim `char[]` guarantees zero copies because HTTP codecs can still allocate Strings/bytes.

### 6.2. Environment variables change only when the process receives the new value

~~~java
String apiKey = System.getenv("CATALOG_API_KEY");
if (apiKey == null || apiKey.isBlank()) {
    throw new IllegalStateException(
            "Catalog API key is not configured");
}
~~~

Never add `System.out.println(apiKey)` for debugging. Updating a Kubernetes Secret does not automatically update environment variables inside an already running process. If using env vars, rotation may require a rolling restart; for runtime refresh, use a dynamic provider or managed volume watcher.

## 7. Spring Boot: Separating Endpoint Metadata from Secrets

Illustrative configuration containing no real key:

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    api-key-header: X-API-Key
    api-key: ${CATALOG_API_KEY}
    connect-timeout: 3s
    request-timeout: 8s
~~~

`${CATALOG_API_KEY}` is a Spring placeholder, not the secret value. It is safe only when the backing value source is protected and never printed to logs. Fail fast if a placeholder is missing instead of sending a literal placeholder or empty string upstream.

### 7.1. Bind only non-secret metadata into a record with toString

~~~java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.catalog")
public record CatalogEndpointProperties(
        @NotBlank String baseUrl,
        @NotBlank String apiKeyHeader) {
}
~~~

The record omits the API key because a record's default `toString()` exposes all fields. Register it with `@EnableConfigurationProperties(CatalogEndpointProperties.class)` or property scanning. When using validation annotations, include the appropriate Spring Boot validation dependency.

The secret value can come from `integration.catalog.api-key` in the Environment, but the reading layer should be a separate abstraction. That lets you swap an env var for Vault/secret manager without modifying every HTTP gateway.

### 7.2. Provider interface

~~~java
public interface ApiKeyProvider {
    String currentKey();
}

public final class StaticApiKeyProvider implements ApiKeyProvider {
    private final String key;

    public StaticApiKeyProvider(String key) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException(
                    "API key is not configured");
        }
        this.key = key;
    }

    @Override
    public String currentKey() {
        return key;
    }
}
~~~

A static provider is suitable only when keys are updated via rolling restarts or equivalent lifecycles. It does not auto-refresh when a secret manager updates. Do not generate a `toString()` that exposes the `key` field. A production provider needs versioning, caching, expiry, and auditing, and must never silently return an empty key.

## 8. JDK HttpClient: Attaching the Key Per HttpRequest

`java.net.http.HttpClient` can reuse connections, while each request and key should be built per call:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogJdkGateway {
    private final HttpClient client;
    private final ApiKeyProvider keyProvider;

    public CatalogJdkGateway(
            HttpClient client, ApiKeyProvider keyProvider) {
        this.client = client;
        this.keyProvider = keyProvider;
    }

    public HttpResponse<String> health()
            throws java.io.IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://catalog.partner.example/health"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("X-API-Key", keyProvider.currentKey())
                .GET()
                .build();

        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Each request fetches the current key while reusing `HttpClient`. Never put the key into the URI or query. For path identifiers, use proper URI templates/encoding per contract rather than concatenating raw input into a URL.

### 8.1. Redirects and hostnames

When a keyed request receives a redirect to another host, do not assume the transport always protects credentials according to application policy. An easily testable choice is disabling automatic redirects:

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

If redirects must be followed, verify scheme, host/port, TLS, allowlist, and credential-forwarding policy on every follow-up. Never copy the key to a new domain merely because the old server returned a `Location` header.

`HttpClient` should live for the application or target lifecycle. In Java 21, the API supports `close()`/`shutdown()`; do not close the client after every request. For a BodyHandler that produces a stream, the caller must consume/close the response body according to ownership rules.

## 9. Spring RestClient: Using an Interceptor to Fetch Keys Per Request

If rotation is needed while the process runs, do not set `defaultHeader("X-API-Key", keyAtStartup)` and expect the client to update itself. A `ClientHttpRequestInterceptor` can read a snapshot from the secret provider before each outbound request.

~~~java
import java.net.URI;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

URI allowedOrigin = URI.create("https://catalog.partner.example");

ClientHttpRequestInterceptor apiKeyInterceptor =
        (request, body, execution) -> {
            if (!sameOrigin(request.getURI(), allowedOrigin)) {
                throw new IllegalStateException(
                        "Catalog target origin is not allowed");
            }

            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IllegalStateException(
                        "Catalog API key unavailable");
            }

            request.getHeaders().set("X-API-Key", key);
            return execution.execute(request, body);
        };

RestClient catalog = RestClient.builder()
        .baseUrl(allowedOrigin.toString())
        .requestInterceptor(apiKeyInterceptor)
        .build();
~~~

`keyProvider` is injected or initialized from a protected secret source. Origin-checking helper:

~~~java
static boolean sameOrigin(URI target, URI allowed) {
    return "https".equalsIgnoreCase(target.getScheme())
            && target.getHost() != null
            && target.getHost().equalsIgnoreCase(allowed.getHost())
            && target.getPort() == allowed.getPort()
            && target.getRawUserInfo() == null;
}
~~~

This example compares scheme/host/port explicitly; if standard ports are written explicitly, an appropriate port-normalization policy is needed. **Hostname matching alone is insufficient against SSRF/DNS rebinding.** Add egress network policies, TLS validation, proxy policies, and redirect controls.

### 9.1. Base URL is not a security barrier

`RestClient.baseUrl(...)` is only a base for relative URIs. An absolute URI can bypass the base URL:

~~~java
// Illustrating the risk if origin validation is missing:
catalog.get()
        .uri("https://untrusted.example/data")
        .retrieve()
        .body(String.class);
~~~

If the interceptor fails to block the target before adding the key, credentials can go to the wrong domain. Never let user input freely dictate an absolute URL on a keyed client.

### 9.2. Redirects at the transport layer

Some HTTP transports follow redirects below the interceptor layer, meaning the interceptor does not rerun for each follow-up. Therefore redirect policy must be configured on `ClientHttpRequestFactory`/underlying transport, not only in a request interceptor. With the JDK request factory, configure JDK HttpClient `Redirect.NEVER`. With Apache HC5, configure the corresponding redirect strategy.

Test with two HTTP test servers: server A returns 302 Location pointing to server B; server B must never see A's key.

### 9.3. When is defaultHeader still valid?

If rotation occurs solely via rolling restarts, `defaultHeader` populated at startup can be a deliberate choice. Once the key changes in the secret store, however, a singleton holding the old key will not refresh itself. Document clearly whether you use **deployment-based rotation** or **runtime rotation**, and do not mix the two.

## 10. WebClient: Reactive Secret Lookup and Filters

`ExchangeFilterFunction` allows attaching headers on reactive requests. When the secret provider has a non-blocking API, compose its publisher rather than performing blocking secret I/O on the event loop.

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

interface ReactiveApiKeyProvider {
    Mono<String> currentKey();
}

ExchangeFilterFunction apiKeyFilter = (request, next) ->
        provider.currentKey()
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Catalog API key unavailable")))
                .flatMap(key -> {
                    if (key.isBlank()) {
                        return Mono.error(
                                new IllegalStateException(
                                        "Catalog API key unavailable"));
                    }

                    requireAllowedCatalogTarget(request.url());

                    ClientRequest secured = ClientRequest.from(request)
                            .headers(h -> h.set("X-API-Key", key))
                            .build();

                    return next.exchange(secured);
                });
~~~

`provider` has type `ReactiveApiKeyProvider`, and `requireAllowedCatalogTarget(URI)` is an application validation helper. The filter does not execute any network request until subscribed; never let an empty `Mono.empty()` from the secret provider turn into an unauthenticated HTTP call.

~~~java
WebClient catalog = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .filter(apiKeyFilter)
        .build();
~~~

If the secret manager only offers a blocking API, use an async wrapper on a bounded scheduler with a cached TTL; never perform blocking I/O directly on the Reactor event loop. Do not spawn detached background subscriptions via `subscribe()` inside the filter: caller cancellation must propagate to both the lookup and the request.

A logging filter running after the key-attaching filter will see the header. Redact at **every layer** rather than relying solely on filter ordering.

## 11. OkHttp: Attaching Keys via an Interceptor with Origin Policy

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;

OkHttpClient catalog = new OkHttpClient.Builder()
        .followRedirects(false)
        .addInterceptor(chain -> {
            Request original = chain.request();

            if (!original.url().isHttps()
                    || !"catalog.partner.example"
                            .equalsIgnoreCase(original.url().host())) {
                throw new IOException(
                        "Catalog target not allowed");
            }

            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IOException(
                        "Catalog API key unavailable");
            }

            Request secured = original.newBuilder()
                    .header("X-API-Key", key)
                    .build();

            return chain.proceed(secured);
        })
        .build();
~~~

This is an **application interceptor**: it runs per logical call and may not see every follow-up at the network layer. Redirects are disabled in the example to prevent accidentally sending the key to another domain. If redirects are required, configure an allowlist and test thoroughly.

~~~java
okhttp3.Request req = new okhttp3.Request.Builder()
        .url("https://catalog.partner.example/health")
        .get()
        .build();

try (okhttp3.Response response =
             catalog.newCall(req).execute()) {
    int status = response.code();
    // Do not log sensitive body or headers.
}
~~~

Reuse `OkHttpClient` over its lifecycle to benefit from connection pooling; close `Response` for every call. Never share a session cookie jar across tenants with distinct trust boundaries.

## 12. Spring Cloud OpenFeign: Per-Client Interceptor, Not Global

Feign supports `RequestInterceptor` to add headers to the request template:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class CatalogFeignConfiguration {
    @Bean
    RequestInterceptor catalogKeyInterceptor(
            ApiKeyProvider keyProvider) {
        return template -> {
            String key = keyProvider.currentKey();
            if (key == null || key.isBlank()) {
                throw new IllegalStateException(
                        "Catalog API key unavailable");
            }
            template.header("X-API-Key", key);
        };
    }
}
~~~

Attach the configuration to a specific Feign interface:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${integration.catalog.base-url}",
        configuration = CatalogFeignConfiguration.class)
public interface CatalogFeignClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

`ItemDto` is an illustrative DTO. Place `CatalogFeignConfiguration` outside the default component-scan package if you do not want the interceptor registered as a shared bean across other clients. With multiple `ApiKeyProvider` beans, use `@Qualifier` or explicitly keyed providers to avoid injecting Billing's key into Catalog.

`name` is not a mandatory hostname; when `url` is specified, Feign calls the target URL directly. If the URL is misconfigured, the key can still go to the wrong host unless validation/egress policies exist. Feign logging at `HEADERS`/`FULL` can expose secrets; check logging settings and redact.

## 13. Rotation: Atomic Snapshots, Versioning, and Grace Windows

When keys must be replaced while the application runs, the provider must avoid race conditions and manage expiry.

| Criterion | Static provider | Refreshable provider |
| --- | --- | --- |
| Key loading | At startup | By cache TTL, watcher, or refresh |
| Rotation | Rolling restart | Not necessarily a restart |
| Complexity | Low | Versioning, expiry, concurrency, fallback |
| Risk | Holds stale key until restart | Stale cache, refresh storm, outage |
| Best fit | Release-based rotation | Frequent or incident-driven rotation |

An immutable snapshot can be swapped atomically:

~~~java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

record KeySnapshot(String value, String version, Instant expiresAt) {
    KeySnapshot {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid snapshot");
        }
    }

    @Override
    public String toString() {
        return "KeySnapshot(value=[REDACTED])";
    }
}

final class RefreshableKeyProvider implements ApiKeyProvider {
    private final AtomicReference<KeySnapshot> current;

    RefreshableKeyProvider(KeySnapshot initial) {
        current = new AtomicReference<>(initial);
    }

    @Override
    public String currentKey() {
        KeySnapshot snapshot = current.get();
        if (!Instant.now().isBefore(snapshot.expiresAt())) {
            throw new IllegalStateException("API key expired");
        }
        return snapshot.value();
    }

    void install(KeySnapshot next) {
        current.set(next);
    }
}
~~~

This snippet illustrates atomic replacement and does **not** yet implement a secret manager, automatic refresh, or failover. `toString` blocks only one exposure surface; the value remains on the heap and can still be read by serializers or inspectors. Never log or serialize the snapshot.

### 13.1. Rotation workflow with overlap when supported by provider

1. Provision a new key with the right scope and quota.
2. Store the new key in the secret manager under a new version.
3. Let instances refresh or rolling-restart; observe new requests using the new version.
4. Check authentication failures, remaining traffic on the old key, and readiness.
5. Revoke the old key once safety conditions are satisfied.
6. Verify the old key is rejected; record audit metadata without storing the raw key.

If upstream allows only one active key at a time, plan a cutover/maintenance window; never assume two keys are valid concurrently.

### 13.2. Secret manager outage

| Situation | Appropriate strategy |
| --- | --- |
| Secret store slow, cached key still valid | Use cache within policy-approved TTL |
| Key expired | Fail closed; do not send expired keys indefinitely |
| Emergency key revocation | Invalidate cache as quickly as possible |
| Hundreds of requests refreshing simultaneously | Single-flight refresh, TTL jitter |
| Provider returns invalid snapshot | Reject install, alert on incident |
| Missing key at startup | Fail fast/fail readiness; never send placeholder |

Never retry secret lookups indefinitely. The total deadline of a logical HTTP operation must account for secret retrieval, pool acquisition, network request, and backoff.

## 14. Isolation by Upstream, Environment, and Tenant

| Scope | Example | Requirement |
| --- | --- | --- |
| Catalog staging/production | Two different origins | Separate secret versions/permissions |
| Catalog/Billing | Two different partners | Never share keys or interceptors |
| Tenant A/B | Two keys for a multi-tenant API | Select key based on authenticated tenant |
| Read/write workloads | Two workloads with different scopes | Do not over-provision permissions |
| Payment operation | Idempotency key | Completely separate from auth API key |

A per-tenant abstraction:

~~~java
public interface TenantApiKeyProvider {
    String currentKeyFor(AuthorizedTenant tenant);
}
~~~

`AuthorizedTenant` must be an object verified by the application's auth layer, never a raw tenant ID string from untrusted input. When caching keys per tenant, enforce entry caps, TTL, eviction, and access checks. Never store the current tenant's key in a mutable field on a singleton HTTP client.

Transport instances can be shared when policies are compatible and cookies, headers, caches, and auth state cannot bleed across; if distinct mTLS identities or proxies are required, separate the transport/pool.

## 15. Distinguishing 401/403, 429, and Network Errors

No universal rule forces every provider to use 401 for bad keys and 403 for missing scopes. Always check the provider contract.

| Result | Category | Action |
| --- | --- | --- |
| HTTP 401 per contract = bad/expired key | AUTHENTICATION_FAILURE | Check config/rotation; bounded refresh |
| HTTP 403 per contract = insufficient permissions | AUTHORIZATION_FAILURE | Check scope; do not retry indefinitely |
| HTTP 429 | RATE_LIMIT | Honor Retry-After, deadline, and quota |
| HTTP 503 | UPSTREAM_HTTP_ERROR | Retry with backoff if safe |
| DNS/TCP/TLS error | TRANSPORT | Do not assign a fake HTTP status |
| HTTP 200 with invalid schema | DECODE/CONTRACT | Do not treat as auth error |
| Timeout after POST | UNKNOWN_REMOTE_OUTCOME | Reconcile or use idempotency |

Example classifying RestClient responses:

~~~java
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientResponseException;

public Item find(String sku) {
    try {
        return catalogClient.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(Item.class);
    } catch (HttpClientErrorException.Unauthorized ex) {
        throw new CatalogCredentialRejectedException();
    } catch (HttpClientErrorException.Forbidden ex) {
        throw new CatalogAccessDeniedException();
    } catch (RestClientResponseException ex) {
        throw new CatalogHttpFailure(
                ex.getStatusCode().value());
    }
}
~~~

These domain exceptions are application-defined types. Keep internal causes/metadata controlled, and **do not print raw response bodies/headers or exception messages** when the provider might echo credentials or PII. An HTTP status error is not equivalent to a TCP/TLS failure.

### 15.1. Can you retry after 401/403?

Only when the provider has a confirmed rotation/refresh flow and the request is safe should you consider a single bounded refresh. Never retry 401/403 endlessly, never swap keys to evade 429, and never “spray keys” to probe for a valid credential.

## 16. API Keys and Retry/Cancellation

Suppose the first attempt hits a connection reset; during backoff, the provider updates to key v2. The second attempt can pick up the new key if the interceptor/provider reads per attempt. However:

- API keys authenticate; **idempotency keys** identify side-effecting operations. The two are completely distinct.
- Preserve the same idempotency key across attempts of the same logical operation when upstream supports it.
- A POST timeout/cancel does not prove the server did not commit.
- Upload request bodies must be replayable; never resend a consumed `InputStream`.
- Retry policy considers error type, method, `Retry-After`, deadline, and quota.
- If the caller cancels during secret lookup or backoff, do not start a new HTTP attempt.
- Never let a secret provider call `subscribe()` to spawn unowned background work.

In observability, you may log an internal credential version if non-sensitive, but never log the key, a key prefix, or a raw hash as a fingerprint. One logical operation can span two credential versions mid-rotation; recording attempt numbers helps correlate without leaking secrets.

## 17. Logging, Tracing, and Diagnostics: Allowlist Redaction

The following layers can see the API key:

- Feign logger at `HEADERS` or `FULL` level.
- OkHttp logging interceptor at headers/body level.
- WebClient filters or Reactor Netty wiretap.
- RestClient/Apache HTTP debug logging.
- Reverse proxies, API gateways, or service meshes.
- Tracing span attributes and error reporters.
- Spring Actuator `env`/`configprops` if exposure/masking is misconfigured.
- Heap dumps, crash dumps, screenshots, CI artifacts.

Do not log all headers and filter afterward. **Log only explicitly permitted fields**:

~~~json
{
  "dependency": "catalog-provider",
  "operation": "findItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 200,
  "durationMillis": 84,
  "credentialKind": "API_KEY",
  "credentialVersion": "catalog-v7",
  "attempt": 1,
  "failureKind": null
}
~~~

`credentialVersion` is only non-secret version metadata. Never derive a version from a key prefix, substring, or raw hash; partial keys remain secret and hashes can be abused as fingerprints.

### 17.1. Header redaction policy

Headers to treat as sensitive depending on provider contract:

~~~text
Authorization
Proxy-Authorization
X-API-Key
Api-Key
X-Client-Secret
Cookie
Set-Cookie
~~~

Add any custom upstream header names accordingly. Redact values to `[REDACTED]` or omit them completely from logs. Never use raw URLs containing query tokens as metric labels, and avoid high-cardinality operation IDs in metric labels; keep those in access-controlled traces/logs with proper retention.

### 17.2. Diagnosing auth errors without the key

When HTTP 401/403 spikes, useful fields include dependency, allowed origin, credential version (if non-sensitive), last refresh timestamp, status, attempt, trace ID, and secret provider outcome. There is no need to print the key, expose full stack traces publicly, or log raw response bodies.

An auth failure after rotation can stem from wrong environment config, missing scope, slow secret store, unrefreshed process, or premature old-key revocation by the provider. Log metadata to distinguish causes rather than exposing credentials by turning on debug logging.

## 18. Threat Model: Where Can an API Key Go Wrong or Leak?

| Threat | Example | Countermeasure |
| --- | --- | --- |
| Secret in source/Git | Committing key to YAML | Secret manager, scanning, revoke on leak |
| CI/build artifacts | Runner printing env or `.env` | Mask logs, restrict artifacts and access |
| Proxy/access logs | Proxy logging raw headers | Redaction, access control, retention |
| Off-origin redirect | 302 to attacker host | Disable follow-redirects or allowlist |
| Absolute URI bypassing baseUrl | Caller passes arbitrary host | Origin validation before attaching key |
| DNS rebinding/SSRF | Valid host resolves to forbidden IP | Network egress controls and DNS policy |
| Token contamination | Billing key attached to Catalog | Per-client provider and interceptor |
| Multi-tenant leakage | Shared header/cookie context | Select key by authenticated tenant |
| Expired key still used | Static `defaultHeader` | Rotation/refresh or rolling restart |
| Secret provider outage | Client cannot fetch key | Policy-compliant TTL cache/fail-safe, budget, alert |
| Production TLS trust-all | Accepting spoofed certificates | Proper truststore/hostname verification |
| Header injection | Credential sourced from raw input | Trusted secret source, input validation |
| Logs with error body | Provider echoes request | Bounded diagnostics, allowlisted fields |

### 18.1. Three layers of origin control

1. **Application-level:** adapters accept only configured host/scheme/port.
2. **Transport-level:** TLS, proxy, and redirects configured per policy, never auto-forwarding keys across unfamiliar origins.
3. **Network-level:** egress policy blocks disallowed IPs/ranges/destinations even if DNS or input is abused.

Do not rely solely on a hostname string check in an interceptor. When URLs stem from user input or mutable config, enforce destination limits across multiple layers.

### 18.2. TLS and security headers

HTTPS is necessary but does not grant authorization by itself. Even if an API uses mTLS, API keys in HTTP headers must still be protected in logs and across their lifecycle. Never disable TLS certificate validation or hostname verification to “fix” handshake errors. When a corporate proxy terminates TLS, determine explicitly whether the proxy is authorized to see the credential.

## 19. Testing API Keys with MockRestServiceServer

Unit/integration-style tests must use **fake keys**. Never call production APIs or pull real secrets into test runners.

### 19.1. Correct key and update between two requests

Spring example with `MockRestServiceServer`:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogAuthTest {
    @Test
    void picksUpRotatedKeyOnNextRequest() {
        AtomicReference<String> key =
                new AtomicReference<>("fake-key-v1");

        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.test")
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set("X-API-Key", key.get());
                    return execution.execute(request, body);
                });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo("https://catalog.test/health"))
                .andExpect(header("X-API-Key", "fake-key-v1"))
                .andRespond(withSuccess());

        server.expect(requestTo("https://catalog.test/health"))
                .andExpect(header("X-API-Key", "fake-key-v2"))
                .andRespond(withSuccess());

        RestClient client = builder.build();

        client.get().uri("/health").retrieve().toBodilessEntity();

        key.set("fake-key-v2");

        client.get().uri("/health").retrieve().toBodilessEntity();

        server.verify();
    }
}
~~~

`bindTo(builder)` must happen **before** `builder.build()`. This test proves the interceptor reads a snapshot per request; it does not prove DNS, TLS, redirects, or real sockets behave as in production.

### 19.2. Key must not be placed in the URL

Using an HTTP test server, assert:

- The request target contains only path and query without the key.
- The request contains exactly one API key header per contract.
- No unintended `Authorization` header is present.
- Requests for Catalog and Billing never receive each other's credentials.
- The server returns 401 for an invalid fake key and the client classifies the error properly.
- Test logs do not contain `fake-key-v1` or `fake-key-v2` in disallowed places.

When the secret is blank/missing, assert **zero network requests occur**. A client that drops the header and sends an unauthenticated request fails the fail-fast requirement.

## 20. Testing Redirects, TLS, and Rotation with Real HTTP Test Servers

A test with two servers A and B:

1. A is the valid origin for which the client holds an API key.
2. B simulates a different origin and records every request.
3. A returns HTTP 302 Location pointing to B.
4. Client is configured not to follow redirects, or with an allowlist-only redirect policy.
5. Assert B never receives A's API key.
6. Check metrics/status and confirm no raw key appears in application/proxy logs.

Using `MockRestServiceServer` at the RestClient layer may bypass the transport and **cannot prove redirect behavior**. Test with the actual connector, such as Reactor Netty, Apache, JDK, or OkHttp, talking to test servers.

### 20.1. Recommended test matrix

| Test case | Expected |
| --- | --- |
| Key from valid secret provider | Header matches contract, no duplicate values |
| Null/blank key | Fails before HTTP exchange |
| Key rotated v1 → v2 | New requests use v2 per provider policy |
| Cached key expired | Does not send expired key |
| Temporary secret manager error | Policy-compliant TTL cache/fail-safe, alert raised |
| Emergency key revocation | Cache invalidated and old key no longer used |
| Two clients: Catalog/Billing | Keys never bleed across dependencies |
| Two tenants sharing transport | Each call receives only the authorized tenant's key |
| Staging/prod profiles | Correct environment host and credentials |
| Absolute URL outside base URL | Rejected before attaching key |
| Redirect to another origin | Header not leaked |
| Broken TLS certificate | TLS fails, no trust-all |
| HTTP 401/403 | Auth/permission error, no endless retry |
| HTTP 429 | Rate limit and Retry-After, no key switching to evade quota |
| HTTP 503 and DNS timeout | Upstream/transport error, not faked as 401 |
| Lost POST response | Idempotency and reconciliation, no blind retry |
| Feign/OkHttp debug logs | Secret redaction |
| Error body echoing request | No PII/secrets/raw body logged |
| Spring Actuator config/env | Key not exposed via management endpoints |
| Caller cancels during secret lookup | No late HTTP request initiated |

### 20.2. Testing multi-instance rotation

In a deployment with multiple pods/instances, updating the secret manager version does not mean all instances adopt it simultaneously. Test/canary:

- Controlled refresh or rolling restart.
- Each instance picks up the new version within a measurable window.
- Provider supports sufficient overlap if available.
- Traffic still using the old version drops to an acceptable level before revocation.
- On revocation, 401/403 rates do not spike abnormally.
- The old key genuinely loses all access.

You may use version metadata or permitted per-instance metrics, never raw keys or hashes/prefixes as labels.

## 21. Incident Response Process When an API Key Leaks

If a secret is found in Git, CI logs, screenshots, traces, or an HTTP response:

1. **Determine scope:** which dependency/environment/scope the key belongs to, its permissions, and since when it was exposed.
2. **Revoke or rotate:** follow the emergency runbook—do not merely delete the line containing the key.
3. **Update secret store:** issue a new version with least-privilege identity and permissions.
4. **Deploy/update workloads:** verify live requests actually use the new key.
5. **Inspect anomalous usage:** origin, timestamps, request volume, quota, cost, and auth status.
6. **Hunt down copies:** Git history, forks/clones, CI artifacts, logs, dumps, backups, and monitoring systems.
7. **Fix root cause:** scanners, redaction, origin policy, permission review, configuration fixes.
8. **Verify old key is dead:** check documentation and provider-permitted tests.
9. **File incident report:** include safe metadata only—never paste the real key into tickets/chats.

Removing a key from the latest commit does not purge it from Git history or existing clones. For an exposed key, **revocation is essential**, followed by artifact cleanup.

## 22. Comprehensive Exercise: Catalog, Billing, and Shipping

An application integrates with three systems:

- **Catalog:** `GET /v1/items/{sku}`, API key via `X-API-Key`, periodic rotation.
- **Billing:** `POST /v1/invoices`, dedicated `Api-Key` header, mTLS, and idempotency key.
- **Shipping:** `POST /v2/labels`, requires both an API key and a Bearer token, may return 202 or 429.

Design requirements:

1. Document credential contract, header name, prefix, scope, origin, and quota for each provider.
2. Store secrets in a secret manager, granting read access strictly to corresponding workloads.
3. Never hardcode keys in YAML/source/CI and never use production keys in tests.
4. Build separate RestClient/WebClient/Feign adapters per upstream; share connections while isolating credential providers.
5. Catalog uses a refreshable provider; test v1 → v2 without creating a new HTTP client per request.
6. Billing attaches mTLS and its own key; POST preserves the idempotency key across attempts per contract.
7. Shipping keeps the API key distinct from the Bearer token; never collapse them into one header.
8. Validate origins, block off-allowlist redirects and disallowed absolute URLs.
9. Simulate missing secrets, expired keys, provider outages, 401/403, 429/503, TLS/DNS errors, and timeouts.
10. Verify structured logs, metrics, traces, Actuator, and proxies contain no raw secrets.
11. Execute rotation across multiple instances, monitor, and revoke the old key.
12. Write a runbook for handling key leaks in Git or logs.

**Acceptance criteria:** requests send the key in the right header to the right origin; secrets have owners, rotation, and revocation; zero leaks in logs/redirects; bounded auth error handling; POST retries enforce idempotency and clear business outcomes.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hardcoding real keys in Java/YAML | Git/build exposure, hard to rotate | Secret manager/controlled injection |
| Putting key in query/path | Exposed in access logs/tracing | Header per API contract |
| Using Bearer scheme when provider requires custom API key | Request rejected | Match exact name/value format |
| Global interceptor attaching one key | Sends key to wrong upstream | Per-client provider and origin policy |
| Treating `baseUrl` as a security boundary | Absolute URI can switch hosts | Validate origin and egress policy |
| Arbitrarily following redirects | Credentials can travel to another host | Disable/allowlist redirects |
| Calling `add` repeatedly for credentials | Duplicate headers | `set`/replace header |
| Using `defaultHeader` for runtime-rotated keys | Stale credentials | Dynamic provider or rolling restart |
| Blocking secret manager calls on event loop | Stalls WebFlux | Async secret API or bounded scheduler |
| Caching keys forever | Uses expired/revoked keys | TTL/refresh/invalidation |
| Treating Kubernetes Secret Base64 as encryption | Manifest/backup snooping | RBAC/encryption at rest/egress |
| Logging record containing key via `toString` | Leaks raw credentials | Avoid serialization; redacted wrapper |
| Enabling Feign FULL/OkHttp BODY logging | Logs all headers/bodies | Redaction and allowlisting |
| Continuously retrying 401/403 | Masks secret errors, adds load | Bounded refresh or fail/alert |
| Switching keys to bypass 429 | Violates governance/quotas | Backoff and quota policy |
| Retrying timed-out POSTs without idempotency | Duplicate transactions | Dedicated operation key and reconciliation |
| Only deleting key from repo after a leak | Old key remains valid | Revoke/rotate and purge copies |

## 24. Pre-Production Checklist

1. Do header names and value formats match the API contract and have tests?
2. Does each key have minimal scope, an owner, and an expiry/rotation policy?
3. Are keys stored in a secret manager or access-controlled source?
4. Have you verified no raw keys exist in Git, plaintext YAML, CI logs, builds, images, or dumps?
5. Does the HTTP transport enforce TLS/hostname validation, proxy, and mTLS per contract?
6. Are keys attached only to permitted origins with redirects controlled on the real transport?
7. Are credentials isolated per upstream, environment, and tenant?
8. Does the provider fail fast when a key is missing or blank?
9. For runtime rotation, are TTL, versioning, atomic swaps, and overlap/revocation policies in place?
10. During secret store outages, do you have valid TTL caching/fail-safe behavior and alerts?
11. Does secret I/O avoid blocking the event loop?
12. Are HTTP 401/403, 429, and DNS/TLS/timeouts classified separately?
13. Do POST retries enforce idempotency/reconciliation?
14. Are keys redacted across logging, tracing, Actuator, proxies, and exception messages?
15. Are there two-origin tests proving keys never travel to unfamiliar hosts?
16. Is multi-instance rotation tested along with old-key revocation?
17. Do you have a key-leak response runbook and emergency revocation access?

## 25. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, statuses, and authentication semantics.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, storage, access, rotation, and incident response.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, API security, credential transport, and logging.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient and request interception.
- [Spring WebFlux — WebClient filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): ExchangeFilterFunction and request filtering.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): Environment and configuration property binding.
- [JDK HttpClient API — Java 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): transport, redirect policy, and lifecycle.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/): application/network interceptors and follow-ups.
- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): named clients, RequestInterceptor, and configuration.

## 26. Key Takeaways

1. **An API key is a contract-defined credential**, not automatically synonymous with a Bearer token or user identity.
2. **Send keys in headers** when upstream supports them; keep them out of URLs/queries and never assume a header is safe if loggers record raw values.
3. **Store secrets in protected sources** with least-privilege read access; placeholders do not turn plaintext properties into a secret manager.
4. **One shared client, one properly scoped auth policy.** Never send Catalog keys to Billing or another tenant.
5. **Dynamic providers support runtime rotation**; `defaultHeader`/startup keys may keep using old versions.
6. **Restrict origins and redirects before attaching keys**; a base URL is not a security allowlist.
7. **Distinguish 401/403, 429, and network errors.** Never endlessly retry auth errors or swap keys to evade quotas.
8. **POST retries require idempotency** even after API key rotation; timeouts/cancellations do not prove the server did not commit.
9. **Redact at every layer:** application logs, client interceptors, proxies, tracing, Actuator, CI, and artifacts.
10. **Rotation and incident response are part of the design:** issue new keys, verify, revoke old keys, and audit.

When API keys are placed in the right header, sent only to authorized target systems, and managed as secrets with clear lifecycles, an HTTP client can leverage connection pooling, timeouts, retries, and observability while keeping credentials and business operations safe.
