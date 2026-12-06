# Calling via RestClient

## Learning objectives

After the lesson **“Calling via RestClient”** in the **“Custom introspector”** chapter, you will be able to:

- Explain why an **OAuth 2.0 Resource Server (RS)** uses a **custom OpaqueTokenIntrospector** to call an **Authorization Server (AS)** with Spring **RestClient** when receiving an **opaque access token**.
- Distinguish **RestClient**, **RestTemplate**, **WebClient**, **OpaqueTokenIntrospector**, **BearerTokenAuthenticationFilter**, and **Nimbus/SpringOpaqueTokenIntrospector** by responsibility.
- Build an **RFC 7662** HTTP **POST introspection** request with an `application/x-www-form-urlencoded` body containing `token`, and authenticate the RS caller to the AS using a registered mechanism.
- Configure **trusted URIs, HTTPS, TLS certificate/hostname validation, timeouts, redirect policies, and connection pooling** for the outbound HTTP client.
- Use `RestClient` to send forms properly, handle `application/json` responses, and distinguish `active:true` from `active:false` **as a Boolean type**.
- Map metadata from the AS into an **OAuth2AuthenticatedPrincipal** and `SCOPE_` authorities, while checking **audience, issuer, expiry, and token type** per contract.
- Distinguish **invalid/inactive tokens** from **HTTP 401 due to wrong RS credentials**, **HTTP 429/5xx**, timeouts, TLS errors, and malformed JSON; understand why **fail closed** is mandatory.
- Integrate the custom introspector with **Spring Boot + SecurityFilterChain** without reopening Basic/form/session authentication on business APIs.
- Design **cache TTL, revocation propagation, concurrency/retry budgets**, and protect raw access tokens, RS credentials, and metadata from logs/traces.
- Test `RestClient` with a mock HTTP client or AS stub, and use **MockMvc** to prove the full filter chain from Bearer header to policy.

> **Version and scope:** `RestClient` is a synchronous HTTP API introduced in **Spring Framework 6.1**, typically included in **Spring Boot 3.2+**. Examples illustrate the **Servlet / Spring MVC** stack, Spring Security 6.x, and a project-compatible Java version. Constructors/builders, HTTP adapters, and exception translation may differ across Spring Security versions: **cross-check Javadoc, BOM, and test code against your actual dependencies**. For **WebFlux**, use `ReactiveOpaqueTokenIntrospector` with WebClient/non-blocking HTTP instead of blocking RestClient on the event loop. `https://auth.example.test`, tokens, and credentials in this lesson are illustrative.

## 1. Why call RestClient when introspecting an opaque token?

An opaque access token is an AS-issued string from which an RS **cannot derive a trustworthy set of claims merely by decoding the string**. The Client presents the token when calling the API:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

The RS must verify the token per the AS–RS contract. A typical mechanism sends the raw token to **RFC 7662 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <CREDENTIAL_CUA_ORDERS_RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

The AS responds with metadata, for example:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

**RestClient** helps send the HTTP POST and deserialize JSON. However, it **does not inherently understand RFC 7662, OAuth token state, audience, or business policies** unless the application designs those steps.

### 1.1. Role of each component

| Component | Responsibility |
|---|---|
| **BearerTokenAuthenticationFilter** | Extracts the token from the request `Authorization: Bearer ...` per resolver configuration. |
| **OpaqueTokenIntrospector** | Contract for verifying an opaque token and returning a trusted principal or error. |
| **Custom RestClient-based introspector** | Uses RestClient to call the AS, analyzes `active` and metadata, and creates the principal. |
| **RestClient** | Synchronous HTTP client; serializes forms, sends requests, receives JSON/HTTP errors. |
| **Authorization Server** | Checks token state/grant, expiry/revocation, and scopes metadata by caller. |
| **SecurityFilterChain** | Binds endpoints to `SCOPE_` authorities and route policies. |
| **Domain service** | Checks subject/client permissions, tenant, object, and specific action. |

**An `active:true` result is not enough to automatically permit `GET /api/orders/123`.** The token must also be intended for the right API (audience), have sufficient scopes, not be expired, have a sender proof if bound, and have permission on order 123.

### 1.2. Full flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant I as Custom OpaqueTokenIntrospector
    participant HTTP as Spring RestClient
    participant AS as Authorization Server
    participant Store as AS Token State Store
    participant S as Order Service

    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>I: introspect(rawOpaqueToken)
    I->>HTTP: POST trusted /introspect + form token
    HTTP->>AS: TLS + RS caller authentication
    AS->>Store: Lookup token, expiry, revoke, grant
    Store-->>AS: Token state và claims được phép
    AS-->>HTTP: JSON active, scope, aud, exp...
    HTTP-->>I: Typed response hoặc HTTP/transport error
    I->>I: Kiểm tra active, aud, time, metadata contract
    I-->>RS: OAuth2AuthenticatedPrincipal hoặc exception
    RS->>RS: Kiểm tra SCOPE_ theo endpoint
    RS->>S: Kiểm tra subject/tenant/order ID
    S-->>RS: Đối tượng được phép
    RS-->>C: HTTP response theo policy
~~~

### 1.3. When is a custom introspector needed?

Not every API needs a hand-written HTTP client. **Spring Security** includes implementations supporting introspection per version, such as `NimbusOpaqueTokenIntrospector` and in some lines `SpringOpaqueTokenIntrospector`. Prefer using them out of the box.

Custom RestClient is useful when:

- The AS uses **caller authentication** or approved custom headers that are awkward to configure on the default implementation.
- Specific **timeouts, connection pool, proxy, TLS trust store, or redirect policies** are required.
- Strict **`aud`/issuer/token type validation** or metadata schema checks are needed.
- Custom metrics/circuit breakers/caching aligned with dedicated SLOs are required.
- **Invalid tokens** must be cleanly separated from **AS dependency outages**.
- The service uses a Spring Framework version with `RestClient`, yet needs custom HTTP wiring.

**Do not rewrite all of RFC 7662 just to change one field** if you can decorate a standard introspector with audience and scope validation policies. Every line of custom HTTP/token parsing code adds testing and security obligations.

## 2. What is RestClient and how does it differ from WebClient?

**RestClient** is a **fluent synchronous HTTP client** in Spring Framework 6.1. Conceptual example:

~~~java
RestClient restClient = RestClient.builder().build();

String response = restClient.get()
    .uri("https://service.example.test/ping")
    .retrieve()
    .body(String.class);
~~~

In OAuth practice, we use `post()`, `contentType(...)`, `body(form)`, `retrieve()`, and deserialize JSON.

| Client API | Model | Suitable for |
|---|---|---|
| **RestClient** | Synchronous/blocking, fluent. | Spring MVC Resource Servers needing HTTP introspection over a synchronous interface. |
| **RestTemplate** | Synchronous/blocking, traditional API. | Legacy or when existing implementations/frameworks already use it. |
| **WebClient** | Reactive/non-blocking. | Spring WebFlux, HTTP calls needing reactive composition. |
| **SpringOpaqueTokenIntrospector/Nimbus...** | Abstraction already implementing introspection. | Preferred when meeting the AS contract and needed customizations. |

**RestClient differs from RestTemplate in API, which does not mean RestClient automatically includes caching or retry-storm protection.** Choose the appropriate HTTP request factory/underlying client, timeouts, and pool.

### 2.1. Do not block the WebFlux event loop

This example implements:

~~~java
public OAuth2AuthenticatedPrincipal introspect(String token)
~~~

which is a **synchronous** call. WebFlux requires the corresponding `ReactiveOpaqueTokenIntrospector`/non-blocking HTTP branch; running blocking RestClient on the Reactor event loop causes **thread starvation** and degrades latency/throughput.

### 2.2. RestClient is not an authorization policy engine

`RestClient.retrieve().body(...)` may return valid JSON yet still miss a step:

~~~text
HTTP 200:
  {"active": true, "aud": ["payments-api"], "scope": "orders:read"}

RestClient:
  Deserialize JSON thành object.

orders-api:
  PHẢI từ chối vì aud không phải orders-api.
~~~

**Executing an HTTP request successfully does not mean authentication/authorization succeeded.**

## 3. Configuring the RFC 7662 introspection endpoint

### 3.1. Separate the AS endpoint from Client requests

Example URI:

~~~text
https://auth.example.test/oauth2/introspect
~~~

This URI must come from **trusted AS metadata/documentation**. RFC 7662 **does not mandate** a fixed path `/oauth2/introspect`.

Do not confuse with:

| URI | Used for |
|---|---|
| `https://auth.example.test` | Issuer identifier, not automatically the introspection endpoint. |
| `/oauth2/authorize` | Authorization endpoint for user authorization flows. |
| `/oauth2/token` | Token endpoint for Clients to request/refresh tokens. |
| **`/oauth2/introspect`** | Introspection endpoint for RSs to check tokens. |
| `/oauth2/revoke` | Token revocation requests, not introspection. |
| `/oauth2/jwks` | Public key discovery for JWT/JWS, does not replace opaque introspection. |

When an AS supports **RFC 8414 Authorization Server Metadata**, metadata may include `introspection_endpoint` and `introspection_endpoint_auth_methods_supported`. Still, use a trusted metadata source, verify the issuer, and protect against SSRF.

### 3.2. Do not construct URLs from tokens or user input

Wrong pattern:

~~~java
// ANTIPATTERN: tuyệt đối không dùng
String introspectionUrl = request.getHeader("X-Introspection-URL");
restClient.post().uri(introspectionUrl).body(form).retrieve();
~~~

An attacker can specify a host they control. The RS risks sending **raw access tokens and RS introspection credentials** to an untrusted endpoint.

**Correct:** The URI must come from controlled server-side configuration or an approved AS registry; if multi-tenant, select based on a verified tenant context.

### 3.3. TLS and redirects

- Use **HTTPS**, verifying **certificate chain and hostname**.
- Configure an appropriate trust store for internal CAs; **do not disable TLS verification**.
- Do not auto-follow **cross-host redirects** for POSTs containing raw tokens and caller credentials.
- If the AS moves endpoints, update the URI through a reviewed/config rollout; do not trust redirects to arbitrary hosts.
- Restrict egress to approved AS/proxies when possible.
- Do not embed credentials as `https://user:secret@host` or in query strings.
- Test that network proxies/service meshes do not log raw Authorization/form data.

**HTTPS authenticates the transport to the hostname**, yet if the AS hostname itself is configured to an attacker's host, HTTPS will still succeed. Therefore, protect the **integrity of the URI configuration**.

## 4. Introspection request: method, headers, and form

A typical RFC 7662 request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

### 4.1. `token` is required, `token_type_hint` is optional

- `token`: the raw token the RS needs to query; do not alter case or hash it before sending to the AS if the protocol expects the raw value.
- `token_type_hint=access_token`: hint for AS lookup, **not proof** that the token is an access token.
- The system may omit the hint depending on the AS contract. If sending the hint, **verify AS support properly** and do not rely on the hint to skip token type checks.

**Do not send tokens in the URL query**, as HTTP/access logs, referrers, and monitoring can record URLs. Use a **form body** over TLS.

### 4.2. Use the right `Content-Type`

`application/x-www-form-urlencoded` is not a JSON body:

~~~http
Content-Type: application/json

{"token":"rawOpaqueValue"}
~~~

The JSON request above may be a service's proprietary contract, but **is not RFC 7662's HTTP form**. If an AS mandates a custom protocol, verify it explicitly and do not mislabel it as RFC 7662.

In Spring, `LinkedMultiValueMap<String,String>` paired with `MediaType.APPLICATION_FORM_URLENCODED` lets the HTTP message converter properly encode `token` values containing characters like `+`, `/`, `=`, `&`.

### 4.3. Caller credentials differ from the token the Client sends to the API

There are **two hops and two credential types**:

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

orders-api -> AS introspection:
    Authorization: Basic <ORDERS_RS_CLIENT_ID_AND_SECRET>
    Form body: token=<OPAQUE_ACCESS_TOKEN>
~~~

**Basic on the RS→AS hop can be completely valid**, even though the business API on the Client→RS hop only accepts Bearer. Do not confuse the two responsibilities and do not take frontend Client secrets to configure the introspection caller.

### 4.4. Introspection caller authentication methods

| Method | Mechanism | When to use |
|---|---|---|
| `client_secret_basic` | RS sends Basic client credentials over HTTPS. | When the AS registration supports it. |
| `client_secret_post` | Credentials in form body if AS allows. | Prevent body logging; do not assume identical behavior to Basic. |
| `private_key_jwt` | RS signs a Client assertion. | Requires key management, assertion audience, exp/jti. |
| **mTLS** | RS presents a TLS Client certificate. | Requires proper TLS key/cert config and rotation. |
| Bearer caller credential | RS uses another token to be authorized to introspect. | Do not confuse with the access token being introspected. |

**Do not use methods arbitrarily at the same time**. Choose according to AS metadata/registration, protect the corresponding secret type, and verify the actual HTTP request matches.

## 5. Configuring RestClient with timeouts and trust boundaries

Merely writing:

~~~java
RestClient restClient = RestClient.create();
~~~

may work for basic HTTP, but is insufficient as a **production design** on a critical authentication path. Timeouts, pooling, proxies, TLS, redirects, and telemetry must be decided.

### 5.1. Simple timeout configuration example

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class IntrospectionHttpConfig {

    @Bean
    RestClient introspectionRestClient() {
        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();

        requestFactory.setConnectTimeout(2_000); // milliseconds
        requestFactory.setReadTimeout(3_000);    // milliseconds

        return RestClient.builder()
            .requestFactory(requestFactory)
            .build();
    }
}
~~~

This is an **illustrative configuration** for a simple HTTP request factory. Depending on version and infrastructure, check exact timeout APIs, DNS/TLS handshake timeouts, connection reuse, and proxy support.

### 5.2. Why is `SimpleClientHttpRequestFactory` not necessarily the production choice?

This class illustrates attaching timeouts, while high-traffic systems may need an underlying HTTP client offering:

- **Connection pooling** and limits on concurrent connections to the AS.
- Pool connection acquisition timeout.
- Custom TLS trust stores/mTLS when required by the AS.
- Tightly controlled redirect policies (especially cross-origin).
- Proxy support and HTTP telemetry redaction.
- Tested circuit breakers/concurrency limits.
- Observability for p50/p95/p99 and network errors.

**There is no single factory recipe for all Spring Boot deployments.** Choose the real client according to dependencies/traffic and verify behavior with integration tests.

### 5.3. Timeouts are both an availability and security decision

If the AS takes 10 seconds to respond, each RS request can tie up a thread, connection, and RAM. When many Clients retry, the RS easily hits **thread pool exhaustion**.

At minimum, establish:

| Limit | Role |
|---|---|
| Connect timeout | Do not wait too long for a network connection. |
| Read/response timeout | Do not wait indefinitely for the AS to return a response. |
| Pool acquisition timeout | Do not queue indefinitely when the pool is full. |
| Max connections/concurrency | Do not DDoS the AS back with too many RS requests. |
| Overall API deadline | Introspection must not exhaust the API's budget. |
| Retry budget + jitter | Avoid retry storms on AS 429/5xx. |

Example values of 2 seconds connect and 3 seconds read **are illustrative only**, not a good default SLO for every application. Real values must be chosen from latency budgets, measured p99, and AS capacity.

### 5.4. Do not send raw tokens when retrying to untrusted fallback endpoints

Some applications try to configure:

~~~text
primary AS down -> fallback to arbitrary URL from request
~~~

This is **credential exfiltration**. HA/failover must use **approved AS endpoints, TLS, and environment-appropriate caller credentials**, never changing hosts based on request data.

## 6. Sending POST with RestClient: form encoding and Basic authentication

Core Java example when the application already has a `RestClient`, `URI`, and RS caller credentials:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public final class IntrospectionHttpGateway {

    private final RestClient restClient;
    private final URI uri;
    private final String rsClientId;
    private final String rsClientSecret;

    public IntrospectionHttpGateway(
            RestClient restClient,
            URI trustedIntrospectionUri,
            String rsClientId,
            String rsClientSecret) {
        this.restClient = restClient;
        this.uri = trustedIntrospectionUri;
        this.rsClientId = rsClientId;
        this.rsClientSecret = rsClientSecret;
    }

    public Map<String, Object> call(String rawAccessToken) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("token", rawAccessToken);
        form.add("token_type_hint", "access_token");

        return restClient.post()
            .uri(uri)
            .headers(headers -> headers.setBasicAuth(rsClientId, rsClientSecret))
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .accept(MediaType.APPLICATION_JSON)
            .body(form)
            .retrieve()
            .body(new ParameterizedTypeReference<Map<String, Object>>() {});
    }
}
~~~

### 6.1. Why use `MultiValueMap` instead of string concatenation?

Dangerous code:

~~~java
String form = "token=" + rawAccessToken;
~~~

If the token contains `&`, `+`, or `=`, the form must be **properly encoded**; direct concatenation can alter the value or inject spurious parameters. `MultiValueMap` + Spring's form converter encodes per the Content-Type.

**Do not URL-encode the token manually before putting it into MultiValueMap**, as it can become **double-encoded**. Test tokens containing valid Bearer grammar characters, including `+`, `/`, `=`, and `.`.

### 6.2. What does `setBasicAuth` do?

`HttpHeaders.setBasicAuth(...)` constructs the Basic Authorization value using Spring's mechanism. **Base64 is only encoding**; it does not replace HTTPS and credential protection.

For Client IDs/secrets containing Unicode or special characters, **verify RFC 6749 and the AS contract regarding encoding**, avoiding assumptions that every AS accepts a Basic header built from raw Unicode identically. Test with test credentials containing `:`, `+`, Unicode, or characters needing encoding when the real system allows them.

### 6.3. Do not mix inbound and outbound Authorization

**Inbound** `Authorization: Bearer <raw token>` is handled by Spring's Bearer filter.

**Outbound** `Authorization: Basic <RS secret>` is **RestClient calling the AS**.

Do not forward the inbound Authorization header verbatim to the AS as caller authentication, and do not send RS Basic credentials back to the Client.

### 6.4. Default HTTP status handling of `retrieve()`

With Spring RestClient, `retrieve()` normally treats **4xx/5xx as HTTP errors**, rather than turning them into `{"active":false}` automatically. **HTTP 200** can carry `active:false` and requires body parsing.

An error introspection response:

~~~http
HTTP/1.1 401 Unauthorized

{"error":"invalid_client"}
~~~

must not be treated as “the user's access token was revoked”; it may mean the **RS caller credentials are invalid**.

### 6.5. Limitations of the gateway example

`IntrospectionHttpGateway.call()` only builds the request and parses JSON. It **does not yet**:

- Check `active` as a Boolean type.
- Check `aud`, scope, exp, issuer, token type.
- Separate dependency errors from invalid tokens.
- Build an **OAuth2AuthenticatedPrincipal**.
- Configure retries/caching/metrics and fail closed.
- Ensure the AS does not return out-of-contract metadata.

**Do not use the gateway alone as an API access-granting function**; an `OpaqueTokenIntrospector` layer is needed to perform subsequent validation.


## 7. Implementing a custom OpaqueTokenIntrospector using RestClient

**Goal:** Receive the token from Spring Security, call the AS via `IntrospectionHttpGateway` from section 6, and **only return a principal when the response satisfies the verification contract**. Separating the HTTP gateway from validation eases testing and prevents conflating token errors with network errors.

### 7.1. Two error classes to separate

- **BadOpaqueTokenException:** AS returned `active:false`, or the token is active yet unacceptable to this RS per audience/temporal policy.
- **IntrospectionDependencyException:** RS **does not have a trustworthy RFC 7662 response** due to AS HTTP 401 caller, 5xx, timeout, TLS, malformed JSON, etc.

Define a custom exception for dependency errors:

~~~java
package example.orders.security;

public final class IntrospectionDependencyException
        extends RuntimeException {

    public IntrospectionDependencyException(String message) {
        super(message);
    }

    public IntrospectionDependencyException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This is an **illustrative application class**, not a built-in framework exception. Depending on the Spring Security version, a RuntimeException from an introspector **might not automatically become HTTP 503**; the application must design and test dedicated exception translation.

### 7.2. Implementation: strict active, exact audience, scope mapping

~~~java
package example.orders.security;

import java.time.Clock;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestClientException;

public final class RestClientOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final IntrospectionHttpGateway gateway;
    private final String expectedAudience;
    private final Clock clock;

    public RestClientOpaqueTokenIntrospector(
            IntrospectionHttpGateway gateway,
            String expectedAudience,
            Clock clock) {
        if (gateway == null || expectedAudience == null
                || expectedAudience.isBlank() || clock == null) {
            throw new IllegalArgumentException(
                "Introspection configuration is incomplete");
        }
        this.gateway = gateway;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        Map<String, Object> response;
        try {
            response = gateway.call(token);
        } catch (RestClientException ex) {
            throw new IntrospectionDependencyException(
                "Unable to verify token with Authorization Server", ex);
        }

        if (response == null) {
            throw new IntrospectionDependencyException(
                "Introspection response body is missing");
        }

        Object active = response.get("active");
        if (!(active instanceof Boolean)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection active field");
        }
        if (!((Boolean) active)) {
            throw new BadOpaqueTokenException("Access token is inactive");
        }

        if (!audienceMatches(response.get("aud"))) {
            throw new BadOpaqueTokenException(
                "Access token audience is not accepted");
        }

        checkExpirationIfPresent(response.get("exp"));

        Object rawScope = response.get("scope");
        if (rawScope != null && !(rawScope instanceof String)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection scope field");
        }

        String scopeText = rawScope instanceof String
                ? (String) rawScope : "";
        Collection<GrantedAuthority> authorities =
                scopeAuthorities(scopeText);

        String principalName = principalName(response);
        Map<String, Object> trustedAttributes = allowlistedAttributes(response);

        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName, trustedAttributes, authorities);
    }

    private boolean audienceMatches(Object value) {
        if (value instanceof String) {
            return expectedAudience.equals(value);
        }
        if (value instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) value;
            return !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        }
        return false;
    }

    private void checkExpirationIfPresent(Object value) {
        if (value == null) {
            return; // RFC 7662 exp là optional; AS vẫn xét active.
        }
        if (!(value instanceof Number)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection exp field");
        }
        Number number = (Number) value;
        long expSeconds = number.longValue();

        if (!Double.isFinite(number.doubleValue())
                || number.doubleValue() != (double) expSeconds) {
            throw new IntrospectionDependencyException(
                "Invalid introspection expiration timestamp");
        }
        if (expSeconds <= clock.instant().getEpochSecond()) {
            throw new BadOpaqueTokenException("Access token is expired");
        }
    }

    private Collection<GrantedAuthority> scopeAuthorities(String scopeText) {
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopeText.split(" ")) {
            if (!scope.isBlank()) {
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        return authorities;
    }

    private String principalName(Map<String, Object> response) {
        Object sub = response.get("sub");
        if (sub instanceof String && !((String) sub).isBlank()) {
            return (String) sub;
        }
        Object clientId = response.get("client_id");
        if (clientId instanceof String
                && !((String) clientId).isBlank()) {
            return (String) clientId;
        }
        throw new IntrospectionDependencyException(
            "Required identity metadata is missing");
    }

    private Map<String, Object> allowlistedAttributes(
            Map<String, Object> response) {
        Map<String, Object> attributes = new LinkedHashMap<>();
        for (String field : List.of(
                "sub", "client_id", "scope", "aud", "iss",
                "exp", "iat", "nbf", "token_type")) {
            Object value = response.get(field);
            if (value != null) {
                attributes.put(field, value);
            }
        }
        return attributes;
    }
}
~~~

### 7.3. Analyzing the security decisions in the code

1. Never returns a principal when the HTTP client errors or the AS has not verified the token.
2. `active` must be a **Boolean**; does not coerce `"true"` to true.
3. `active:false` is an **inactive token result**; an AS HTTP 401 is not proof the token was revoked.
4. Audience must **exact match** the expected audience configured at the RS; do not trust a Client's `X-Audience`.
5. `exp` when present must be a future timestamp; tokens may be revoked before exp so `active` must still be evaluated.
6. `scope` is a scope string per RFC 7662; the mapper creates `SCOPE_orders:read`, without adding `ROLE_ADMIN`.
7. Principal name uses `sub` or `client_id` in the demo; **user-grants and client credentials grants have different semantics**.
8. Retains only allowlisted attributes, minimizing unnecessary data in SecurityContext; retained attributes must still be protected from logs/traces.

### 7.4. Scope and points that must be extended

This is an **illustrative implementation**, not a full replacement for an AS token profile. Production must add if required by contract:

- Validate `iss`/AS trust, `nbf`, token type, and clock skew.
- DPoP/mTLS sender proofs when tokens are key/certificate-bound.
- Guards against oversized/deeply nested metadata, unknown claim types, and nested attributes.
- Scope catalog, authority mapping controls, and tenant/object business permissions.
- HTTP error handlers, breakers/caches/retries, metrics/alerting, and secret lifecycles.
- Verify code against real Spring/Jackson versions and AS integration tests.

**RFC 7662 does not require the AS to return `aud` or `exp` in every response.** In the example, a missing audience is rejected per **orders-api's own policy**. Without `exp`, the AS must still check active; if cached, a finite approved TTL is required.

### 7.5. Antipatterns to eliminate

Do not coerce active from strings:

~~~java
// ANTIPATTERN
boolean active = Boolean.parseBoolean(
    String.valueOf(response.get("active")));
~~~

Do not match audience by substring:

~~~java
// ANTIPATTERN: orders-api-staging cũng chứa orders-api
return response.get("aud").toString().contains("orders-api");
~~~

Do not match scope by substring:

~~~java
// ANTIPATTERN: payments:read cũng chứa read
if (scopeText.contains("read")) {
    grant("SCOPE_orders:read");
}
~~~

Check **exact types and values**, while letting route policy decide required scopes.

## 8. Wiring the custom introspector into Spring Boot

Sample configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: orders-api
~~~

`security.expected-audience` is an **application custom property**: Spring Boot does not automatically turn it into audience validation without checking code.

### 8.1. Wiring the gateway into the introspector bean

~~~java
import java.net.URI;
import java.time.Clock;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Configuration
public class OpaqueIntrospectionBeans {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Qualifier("introspectionRestClient") RestClient restClient,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsSecret,
            @Value("${security.expected-audience}")
            String expectedAudience) {

        IntrospectionHttpGateway gateway =
            new IntrospectionHttpGateway(
                restClient, URI.create(uri), rsClientId, rsSecret);

        return new RestClientOpaqueTokenIntrospector(
            gateway, expectedAudience, Clock.systemUTC());
    }
}
~~~

`IntrospectionHttpGateway` and `RestClientOpaqueTokenIntrospector` are **application classes** presented in this lesson, not built-in Spring Security APIs. The `introspectionRestClient` bean is defined in section 5; if there are multiple HTTP clients, **`@Qualifier` prevents picking the wrong client** with unsuitable logging/interceptors/credentials.

### 8.2. Validate the URI at startup

`URI.create(...)` **only parses the URI**; it does not guarantee a trusted host. In production, a policy like this is needed:

~~~text
uri.scheme == https
uri.host thuộc AS host allowlist
uri.userInfo == null
uri.fragment == null
uri.query không chứa secrets và không có query bất thường
uri.path được phê duyệt là introspection endpoint
~~~

Afterward, control network egress, TLS, redirects, DNS/proxies, and configuration integrity at runtime. Never build the URI from a Bearer token or Client HTTP header.

### 8.3. SecurityFilterChain using the right bean

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(csrf -> csrf.disable()) // Chỉ API thuần Bearer không dùng cookie
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders:cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)));
    return http.build();
}
~~~

This is an **illustrative filter chain**; do not add a duplicate chain overlapping routes if the project already has a security configuration. `csrf.disable()` is only appropriate when the API does not rely on credentials automatically sent by browsers like cookies/sessions.

### 8.4. Basic on the RS→AS hop differs from Basic on the Client→RS hop

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_TOKEN>
    HTTP Basic inbound đã disable trên business API.

orders-api RestClient -> AS:
    Authorization: Basic <ORDERS_RS_CREDENTIAL>
    Form: token=<OPAQUE_TOKEN>
~~~

`httpBasic().disable()` controls Spring Security's **inbound authentication**; it does not prohibit outbound RestClient from sending Basic when the AS uses `client_secret_basic`.

### 8.5. Avoid unintended bean/filter chain replacement

When declaring an `OpaqueTokenIntrospector` or `SecurityFilterChain` yourself, verify **actual auto-configuration**. If there are multiple introspector beans, use explicit qualifiers; if there are multiple chains, use matchers/ordering/fallbacks and test real routes.

**Do not assume `authenticated()` automatically checks scope/audience** if requests can be authenticated by another mechanism.


## 9. Verifying responses layer by layer, not just HTTP 200

`RestClient.retrieve()` can deserialize JSON, yet that JSON **is not itself an allow decision**. Distinguish the validity of the **HTTP response**, **token state**, and **authorization**.

### 9.1. Metadata checklist

| Field | Condition | What if wrong or missing? |
|---|---|---|
| `active` | Boolean `true` from a trusted AS. | `false` → inactive; missing/wrong type → schema error, grant no access. |
| `aud` | Matches current resource server per contract. | Wrong audience or missing evidence → reject. |
| `scope` | Scope string if AS returns it; map exact authorities. | Missing scope → do not add permissions yourself; protected route typically 403. |
| `exp` | Unix seconds when present; still in the future. | Expired → reject; wrong type → schema error. |
| `iss` | Trusted AS/issuer when contract requires checking this claim. | Do not take arbitrary issuer from Client. |
| `client_id` | Client issued the token per AS. | Do not confuse with RS caller client ID. |
| `sub` | Subject per grant/profile. | Domain policy must map identity and tenant properly. |
| `token_type` | Token type accepted by the API. | Do not use refresh tokens/authorization codes as access tokens. |
| `cnf` | Sender key binding if profile uses it. | Check mTLS/DPoP proof separately, not just read the field. |

**Not all fields besides `active` are mandatory in RFC 7662.** An RS is allowed to enforce a **stricter contract** with the AS and reject when fields needed for the application's audience/token type/identity boundaries are missing.

### 9.2. Valid active:false result

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

This is **not an HTTP error**, nor should it be retried just because the token is inactive. The AS may return `active:false` when the token does not exist, expired, was revoked, or the caller lacks permission to view metadata.

### 9.3. active:true result yet wrong audience

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

Orders-api **must reject**. Do not conclude the audience is right just because the scope matches the route name. Scope is an **action** permission; audience is the **target resource**.

### 9.4. active:true result yet missing scope

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

A `POST /api/orders/123/cancel` request requiring `orders:cancel` usually receives **403 insufficient_scope**. Do not assume `orders:read` implies `orders:cancel`; if a scope hierarchy exists, AS–RS must define an explicit policy.

### 9.5. active:true result yet different tenant

~~~text
Token:
    active=true
    aud=orders-api
    scope=orders:read
    sub=user-42
    tenant=tenant-a

Order 123:
    owner=user-99
    tenant=tenant-b

Result: DENY at business authorization.
~~~

`RestClient` and `OpaqueTokenIntrospector` do not inherently know order ownership. **Domain services must check subject, tenant, and object permissions** independently of scope.

### 9.6. Issuer and multi-AS

An API may trust multiple ASs by contract, yet must not pick an introspection URI from an `X-Issuer` header sent by the Client or by decoding an unverified opaque token string.

When using multi-AS:

- The AS/issuer registry must be managed server-side.
- Select the source based on authenticated route/tenant context.
- Each AS has its own **introspection URI, caller credentials, audience policy, and cache namespace**.
- Do not use an AS A principal under AS B's policy.
- Test tokens from a staging AS must not be accepted at a production RS.

### 9.7. Token type and sender binding

RFC 7662 includes metadata supporting token type, yet **`token_type_hint` in the request does not force the AS to trust the caller's word**. The RS must not accept a refresh token as an API access token just because the AS returns similar metadata.

If a token is **DPoP or mTLS** bound, RS policy must verify the actual proof/key binding. RestClient only helps the RS **receive metadata**; it does not prove the Bearer token presenter holds the DPoP key or mTLS certificate.

## 10. Handling RestClient statuses and exceptions

A major mistake is collapsing all errors into `BadOpaqueTokenException`, or conversely passing requests through to maintain availability.

### 10.1. Status matrix

| Response from AS or HTTP client | Evidence | Safe behavior |
|---|---|---|
| HTTP 200 + `active:true` valid schema | AS confirms token active. | Apply audience/scope/expiry/binding/object policy. |
| HTTP 200 + `active:false` | AS confirms token inactive for caller. | Reject, usually 401 invalid_token. |
| HTTP 200, JSON missing `active` | Invalid schema. | Do not grant principal; alert on contract. |
| HTTP 200, `active:"true"` | Wrong Boolean type. | Do not coerce; grant no access. |
| HTTP 200 returns HTML/login page | Wrong endpoint/redirect/schema. | Grant no access; check AS URI. |
| HTTP 400/401/403 from AS | Wrong caller auth, endpoint, or request. | Do not conclude token is inactive; fail closed. |
| HTTP 429/500/503 from AS | Rate limit/AS outage. | Budgeted retry if appropriate; do not fail open. |
| Connect/read timeout | AS has not provided a result. | Do not grant principal unless a valid trusted cache exists. |
| TLS/hostname validation error | Unable to verify AS channel. | Fail closed; do not disable TLS checks. |
| Oversized/abnormal response | Possible AS bug/compromise. | Bound parse/body size; keep claims out of logs. |

### 10.2. `RestClientResponseException` vs inactive result

An error HTTP status usually leads to an exception from `retrieve()`. They can be separated for monitoring:

~~~java
try {
    Map<String, Object> body = gateway.call(token);
    // Validate active/audience/scope ở lớp tiếp theo.
} catch (org.springframework.web.client.RestClientResponseException ex) {
    int asStatus = ex.getStatusCode().value();
    // Ghi METRIC theo HTTP status và dependency;
    // không log response body, token hay Basic credential.
    throw new IntrospectionDependencyException(
        "Authorization Server introspection HTTP failure", ex);
} catch (org.springframework.web.client.RestClientException ex) {
    throw new IntrospectionDependencyException(
        "Authorization Server introspection network failure", ex);
}
~~~

**This pattern replaces/expands the `try-catch` in section 7; do not duplicate both catch blocks together.** When API policy needs to distinguish 401 caller from 429/5xx, an internal error class enum can be kept, while avoiding sending sensitive response bodies to the Client.

### 10.3. Resource Server HTTP responses

A Bearer-only protected API may return:

**Inactive token or wrong audience:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Active token with right audience yet missing scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

**AS unavailable:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

**503 is an illustrative application policy**, not an automatic rule of Spring Security or RFC 7662. A custom `RuntimeException` might lead to 500 depending on filters/handlers. If 503 is needed, design **classification + exception translation** fitting your Spring Security version, with integration tests ensuring fail-closed behavior.

### 10.4. RS caller errors can trigger a refresh storm

If the AS just rotated the `orders-rs` secret while an RS pod still holds the old secret, the AS returns HTTP 401 for introspection even though user access tokens are still active. If the RS translates all such errors into `invalid_token`, thousands of Clients may refresh/re-login, further overloading the AS.

Requirements:

- Preserve an internal reason class **`rs_caller_auth_failure`**.
- Restore RS secret/mTLS registration under change control.
- Do not prompt Clients to refresh endlessly when the cause is a dependency.
- Stay fail closed until a fresh verification result or policy-valid cache exists.

### 10.5. Do not open access because a dependency failed

Never use:

~~~java
// ANTIPATTERN
catch (RestClientException ex) {
    return buildPrincipal("default-admin",
        List.of("SCOPE_orders:read", "SCOPE_orders:write"));
}
~~~

This creates **fail open**. A brief AS outage can turn into unrestricted permissions at the RS.

## 11. Introspection caching: trading freshness for performance

Every API request could trigger an introspection POST without caching. **RestClient does not automatically cache RFC 7662 results**; caching is an application/gateway decision that must be designed explicitly.

### 11.1. Positive caching and revocation

Suppose:

~~~text
10:00:00  RS dùng RestClient introspect token A -> active:true.
10:00:00  Cache positive metadata 30 giây.
10:00:05  AS revoke token A.
10:00:16  RS có thể vẫn dùng metadata positive cache cũ.
10:00:30  Cache hết hạn, RS gọi AS lại -> active:false.
~~~

In a simple model, the delay in noticing a revoked token could be nearly **25 seconds** from AS revocation, excluding AS replica lag, gateway caches, and in-flight requests.

**Do not claim immediate revocation if the RS still holds positive caches.** Measure the actual revocation propagation SLO from the AS revoke event until the RS stops accepting the token.

### 11.2. TTL bounded by exp

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(approvedMaxTTL, remainingLifetime)
~~~

If the AS does not return `exp`, caching still requires an approved finite TTL. Never keep `active:true` forever or extend past exp just because of an AS outage.

### 11.3. Cache keys without exposing raw tokens

A conceptual structure:

~~~text
namespace:
    trustedIssuerId
    introspectionCallerIdentity
    resourceServerId
    tenantContext
    tokenTypePolicy
    policyVersion

key:
    HMAC_SHA256(cacheKeySecret, encode(namespace, rawOpaqueToken))

value:
    trustedIntrospectionMetadata
    expirationTime
    capturedPolicyVersion
~~~

- **Do not use raw tokens** as keys shown in logs/metrics.
- HMAC secrets must be protected and rotated per policy.
- Key encoding must be unambiguous and prevent cache collisions/cross-namespace confusion.
- An AS may return different metadata per **introspection caller**; do not share orders-rs results with payments-rs if AS policies differ.
- Even on a cache hit, the RS must still check **current audience/scope/expiry/object policies**.

### 11.4. Negative caching

Caching `active:false` can reduce token guessing load, yet can also temporarily reject a new token if AS replicas lag. Set a separate negative TTL very carefully per threat model. **Do not cache AS timeouts/HTTP 401 caller errors as `active:false`**, because those are not inactive-token results.

### 11.5. Metadata cache vs object permission cache

An active token with `scope=orders:read` does not mean the user still has permission to view order 123 after tenant membership changes. Authorization decision caches must be bound to **subject/client, tenant, object ID, action, policy version, and lifetime**, with proper invalidation.

Do not use token caches in place of data permissions.

## 12. Reliability of RestClient on the authentication path

### 12.1. Cost model

~~~text
T_API ≈
  T_gateway
  + T_bearer_extraction
  + T_introspection_HTTP_or_cache
  + T_route_authorization
  + T_domain_authorization
  + T_business_database
~~~

If an introspection cache miss takes 30 ms while business logic takes only 8 ms, the verification step can dominate latency. These are illustrative numbers; measure AS p50/p95/p99 per region/service.

### 12.2. Budgeted retries

- Do not retry `active:false`: that is a valid result.
- For HTTP 429/5xx or certain network errors, retry **only within an overall deadline**, with backoff/jitter and a capped attempt count.
- Limit concurrency, connection pools, and request queues to the AS.
- Do not retry to arbitrary URLs supplied by the Client.
- Do not log raw `token` or Basic headers during retries.
- Single-flight/coalescing can be used for concurrent requests sharing the same token/context to reduce AS load; cache results must be protected.

### 12.3. Circuit breaker and fail closed

~~~mermaid
flowchart TD
    A["RS cần xác minh opaque token"] --> B{"Có trusted cache còn TTL?"}
    B -->|"Có"| C["Validate audience, scope, exp và domain policy"]
    B -->|"Không"| D{"Circuit breaker có cho phép HTTP?"}
    D -->|"Không"| X["Fail closed: dependency unavailable"]
    D -->|"Có"| E["RestClient POST trusted introspection endpoint"]
    E --> F{"Kết quả tin cậy?"}
    F -->|"active=true"| C
    F -->|"active=false"| I["401 invalid_token"]
    F -->|"timeout/401 caller/5xx/schema sai"| X
    C --> G{"Mọi chính sách đạt?"}
    G -->|"Có"| H["Cho phép business request"]
    G -->|"Không"| J["401/403/404 theo nguyên nhân"]
~~~

**AS failures must not trigger permitAll.** A valid unexpired cache can soften outage impact per policy, yet a stale cache past TTL is not fresh evidence.

### 12.4. Avoid excessively long synchronous timeouts

Total connect + read + retry duration must not exceed the API request budget. If N requests block concurrently inside RestClient, the servlet thread pool can be exhausted. At the infrastructure layer, monitor:

- Pending/active HTTP connections to the AS.
- RS thread usage.
- Introspection p95/p99.
- Request timeouts and circuit breaker state.
- 429/5xx from the AS.
- API 401 vs 403 vs 503 by reason class.

## 13. Protecting credentials and tracing in custom HTTP clients

### 13.1. Information that must NEVER be logged verbatim

- `Authorization: Bearer <raw token>` header from the Client.
- `Authorization: Basic <RS credential>` header when RestClient calls the AS.
- Form body containing `token=<raw access token>` or caller secret if using post auth.
- DPoP proofs, private_key_jwt assertions, mTLS private keys.
- Introspection responses containing `sub`, `client_id`, audience, scope, tenant, or custom PII.
- Raw request/response dumps, exceptions containing headers/bodies, retry diagnostics.
- Log labels/cache keys/trace attributes containing tokens or secrets.

**An opaque token is still a replayable Bearer credential**; being unable to decode its payload does not make it safe to log.

### 13.2. Why does HTTP instrumentation need control?

Auto-instrumentation or custom interceptors can capture headers/bodies right at RestClient, **before** collector redaction. Source-level data minimization is primary; collector allowlists/redaction are a supplementary layer, not a substitute for source protection.

Example safer telemetry:

~~~json
{
  "event": "oauth2_introspection",
  "dependency": "authorization-server",
  "method": "POST",
  "route": "/oauth2/introspect",
  "outcome": "active",
  "latency_bucket": "10-50ms",
  "resource_server": "orders-api",
  "http_status": 200
}
~~~

These fields are an **illustrative custom schema**. Do not use raw tokens, subjects/emails, or caller secrets as metric labels.

### 13.3. Do not let HTTP error bodies leak into exception logs

A `RestClientResponseException` can retain the response body and HTTP details. If application logging automatically serializes the **entire exception object or request dump** and the AS returns sensitive info, telemetry can leak.

Instead log:

~~~text
introspection.outcome = dependency_error
introspection.http_status = 401
introspection.error_class = rs_caller_auth_failure
introspection.latency_bucket = 25-100ms
~~~

Do not log raw Basic headers, form tokens, full response bodies, or Principal attributes. If a trace ID is needed, use a credential-free correlation ID.

### 13.4. Protecting secrets across their lifecycle

- Secrets from a secret manager, not hardcoded in Java/YAML.
- Separate RS introspection credentials across production/staging/tenants where appropriate.
- Enable TLS/hostname validation and restrict egress permissions.
- Audit RS caller access at the AS; rate-limit introspection.
- Rotate credentials on schedule, canarying RS instances/regions.
- If a URI was misconfigured to point to an untrusted host: assess **credential exfiltration** and revoke/rotate by type.
- Do not paste raw tokens/secrets into tickets/chats or publishable test fixtures.


## 14. Unit/integration testing RestClient HTTP requests

A custom introspector building HTTP requests itself must be tested **separately from business authorization tests**. The goal is to verify the right protocol before considering `active`, audience, or scope.

### 14.1. Using MockRestServiceServer with RestClient.Builder

In Spring Framework versions supporting `MockRestServiceServer.bindTo(RestClient.Builder)`, RestClient HTTP requests can be intercepted without a real AS.

~~~java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class IntrospectionRestClientRequestTest {

    @Test
    void postsFormAndCallerBasicAuth() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        RestClient http = builder.build();

        URI uri = URI.create(
            "https://auth.example.test/oauth2/introspect");

        server.expect(requestTo(uri))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(HttpHeaders.AUTHORIZATION,
                startsWith("Basic ")))
            .andExpect(header(HttpHeaders.CONTENT_TYPE,
                containsString("application/x-www-form-urlencoded")))
            .andExpect(content().string(
                containsString("token=abc%2B1%2F2%3D")))
            .andRespond(withSuccess(
                "{\"active\":true,\"scope\":\"orders:read\","
                    + "\"aud\":[\"orders-api\"],"
                    + "\"client_id\":\"client-test\"}",
                MediaType.APPLICATION_JSON));

        IntrospectionHttpGateway gateway =
            new IntrospectionHttpGateway(
                http, uri, "orders-rs-test", "secret-test");

        Map<String, Object> result = gateway.call("abc+1/2=");

        assertEquals(Boolean.TRUE, result.get("active"));
        server.verify();
    }
}
~~~

**What is proven:**

- RestClient uses **POST** to the right URI.
- **Content-Type** header is form-urlencoded.
- Body contains the **form-encoded** token, specifically a token with `+`, `/`, `=`.
- RS sends Basic Authorization matching fake caller credentials.
- JSON is parsed into metadata with Boolean `active`.

**Limitations:** This test does not yet prove real HTTPS handshakes/certificate validation, does not prove production AS policy, and does not prove end-to-end `SecurityFilterChain`. If your Spring Test version has a different API, use the compatible binding method or a local HTTP stub.

### 14.2. Do not print Basic values into test reports

The test above checks that the header starts with `Basic ` instead of printing the whole header. When testing exact auth methods, use fake credentials and assert against values constructed in memory, but **do not log test credentials** or serialize requests into CI output.

### 14.3. Cases that must be tested for forms

| Test token | Risk | Assertion needed |
|---|---|---|
| `abc123` | Simple case. | Form `token=abc123`. |
| `abc+123` | `+` can be decoded as a space if encoded wrongly. | AS stub receives exact `abc+123`. |
| `abc/123` | `/` must pass accurately inside the field value. | Body encoded / AS decoded accurately. |
| `abc=123` | `=` can break hand-written split parsers. | AS receives token intact. |
| `abc.def_~-` | Characters common in Bearer grammar. | Token unchanged. |
| Token containing `&` when testing lower gateway (not standard Bearer grammar) | String concatenation can inject fake fields. | Converter handles encoding; real Bearer filter may reject syntax earlier. |

**Note:** Tokens passed from `BearerTokenResolver` must pass Bearer grammar; non-grammar tests apply to the **standalone HTTP gateway** to prove the form encoder does not dangerously concatenate strings, not implying Spring's Bearer filter must accept such tokens.

### 14.4. Testing HTTP and schema errors

Response test:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Expect the **custom introspector** not to return a principal.

AS 401 test:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Expect a **dependency failure**, not translated into a revoked token.

Wrong schema test:

~~~json
{"active": "true", "aud": ["orders-api"]}
~~~

Expect **no privileges granted** and telemetry reason class `invalid_introspection_schema`.

## 15. Testing OpaqueTokenIntrospector logic without the network

Even when the HTTP gateway works properly, audience/scope/time policies can still be wrong. Isolate unit tests for **validator logic** using a test-double gateway returning controlled Maps.

### 15.1. Minimum cases

| Input from test-double gateway | Expected |
|---|---|
| `active=true`, `aud="orders-api"`, scope `orders:read`, `sub=user-test` | Return principal with `SCOPE_orders:read`. |
| `active=true`, `aud=["orders-api"]` | Passes audience. |
| `active=false` | Do not return principal; inactive token. |
| `active="true"` | Schema error; do not coerce. |
| Missing `active` | Schema error; do not return principal. |
| `active=true`, `aud=["payments-api"]` | Wrong audience, reject. |
| `aud=["orders-api-staging"]` | No prefix match, reject. |
| Missing `aud` | Reject per policy. |
| `aud=42` | Reject malformed audience. |
| `scope="payments:read"` | Do not create `SCOPE_orders:read`. |
| `scope` is an object | Schema error, infer no privileges. |
| `exp` is a past timestamp | Reject expired. |
| Missing `exp` | Passes optional exp check, yet AS active must be valid; cache must have finite TTL. |
| Missing `sub` yet `client_id=worker-test` | Workload principal, does not become admin user. |
| Missing both `sub` and `client_id` | Reject per demo identity contract. |

### 15.2. Inject Clock to test expiration

Do not scatter `Instant.now()` across validation. Injecting `Clock` lets tests run:

~~~java
Clock fixedClock = Clock.fixed(
    java.time.Instant.parse("2030-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC);
~~~

Use timestamps derived from the test clock for `exp` and `iat` instead of hardcoding a Unix time that could become past when the lesson is run next year.

### 15.3. Do not assume validator tests are HTTP tests

A validator test using `Map.of("active", true, ...)` does not prove:

- The RS's Basic header is sent properly.
- The token body is properly form-encoded.
- TLS and redirect policies work.
- The URI points to the right AS endpoint.
- RestClient maps HTTP 401/5xx to the right error branch.
- The framework filter chain actually uses the custom bean.

Therefore, **two separate suites** are needed: unit policy and integration HTTP.

## 16. Testing the full Spring Security filter chain with an AS stub

Use WireMock, MockWebServer, or a local AS stub, configuring `introspection-uri` to the test port via property binding. Do not use a production AS or production secrets for testing.

### 16.1. Test diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc/HTTP integration test
    participant RS as Spring Security Resource Server
    participant I as Custom RestClientOpaqueTokenIntrospector
    participant AS as Stub Authorization Server

    T->>RS: GET /api/orders/123 + Bearer testTokenA
    RS->>I: introspect(testTokenA)
    I->>AS: POST /introspect + RS Basic test credential
    AS-->>I: active=true, aud=orders-api, scope=orders:read
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS-->>T: 200 nếu object fixture cho phép

    T->>RS: GET /api/orders/123 + Bearer testTokenB
    RS->>I: introspect(testTokenB)
    I->>AS: POST /introspect
    AS-->>I: active=false
    RS-->>T: 401 invalid_token

    T->>RS: GET /api/orders/123 + Bearer testTokenC
    RS->>I: introspect(testTokenC)
    I->>AS: POST /introspect
    AS-->>I: active=true, aud=payments-api
    RS-->>T: 401/deny wrong audience
~~~

### 16.2. Why is MockMvc `opaqueToken()` not enough?

Spring Security Test has helpers like:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

This helper typically **injects a mock Authentication** to check policies, **without necessarily running Bearer extraction, RestClient POST, or the real custom validator**. A PASS result **is not proof that the introspection URI, caller credentials, TLS, or audience checking are right**.

Integration tests must send real Bearer HTTP headers to the test server/filter chain **without injecting the `opaqueToken()` helper**.

### 16.3. Assertions needed

1. The AS stub actually receives `POST` at path `/oauth2/introspect`.
2. Form Content-Type and decoded `token` field match the raw value.
3. Basic caller auth matches test credentials.
4. AS `active:false` is distinguished from HTTP 401 caller.
5. Authentication/authorization succeeds only when audience/scope/exp pass.
6. Route/method match is accurate and the object fixture is authorized.
7. AS timeouts/5xx/malformed JSON **do not cause the API to allow requests**.
8. Basic/Digest sent to business APIs **are not introspected** on a Bearer-only chain.
9. No raw tokens/secrets in logs/traces.
10. Caching only reduces AS calls while within TTL and matching caller/issuer/policy.

### 16.4. Risks of an overly simple AS stub

A stub always returning `{"active":true}` regardless of token hides validation bugs. Map fake tokens to varied responses; test **wrong audience with a matching scope name**, wrong AS caller credentials, token revocation, and malformed metadata.

**Do not use a test response `active:true` missing audience** to claim the custom validator was tested if the policy code itself requires `aud`.

## 17. Comparing custom RestClient vs wrapping the standard introspector

If the requirement is simply checking audience on an already-working introspector, a **decorator is usually safer and requires less code**.

### 17.1. Full custom RestClient

~~~text
Bearer token
    -> custom OpaqueTokenIntrospector
    -> custom RestClient HTTP/form/client auth
    -> deserialize RFC7662 JSON
    -> validate active/aud/exp/scope
    -> principal
~~~

You own both HTTP and parsing logic, needing tests across many error paths.

### 17.2. Standard introspector delegate + policy decorator

~~~text
Bearer token
    -> AudienceCheckingIntrospector
    -> framework provided introspector
       (Nimbus/Spring implementation theo version)
    -> principal được framework xác minh
    -> check expected audience / extra policy
    -> principal
~~~

Conceptual example:

~~~java
OpaqueTokenIntrospector validatedDelegate = /* framework implementation */;

OpaqueTokenIntrospector withAudience = token -> {
    OAuth2AuthenticatedPrincipal principal =
        validatedDelegate.introspect(token);
    Object aud = principal.getAttribute("aud");

    boolean accepted = "orders-api".equals(aud)
        || (aud instanceof java.util.Collection<?>
            && ((java.util.Collection<?>) aud).contains("orders-api"));

    if (!accepted) {
        throw new BadOpaqueTokenException("Audience mismatch");
    }
    return principal;
};
~~~

This is illustrative code for **choosing a strategy**; production must inject expected audience and guard claim types, issuer, sender constraints, etc.

### 17.3. Selection table

| Requirement | Direction to consider |
|---|---|
| AS uses standard RFC7662, Basic caller auth, and only route scopes are needed | Standard Spring Security implementation if version-compatible. |
| Need to enforce audience or custom metadata with standard HTTP | Decorate standard introspector. |
| Need customized connection pool/TLS/timeouts | Check HTTP customization hooks of standard introspector first. |
| AS has special auth methods/headers/transport | Custom HTTP client/RestClient with strict tests. |
| Need dependency failure classification and custom metrics | Either wrapper or custom client depending on implementation. |
| WebFlux non-blocking | ReactiveOpaqueTokenIntrospector/WebClient, do not use blocking RestClient. |

**Do not choose custom just to see REST call code**. The goal is enforcing protocol and security boundaries with minimal failure points.

## 18. Case study: RestClient sends wrong Basic after secret rotation

### 18.1. Context

- AS: `https://auth.example.test`.
- RS: orders-api accepting Bearer tokens with `aud=orders-api`.
- RestClient calls `POST /oauth2/introspect`.
- Caller credential `orders-rs-secret-v1` is being rotated by the AS to v2.
- One group of RS pods uses the new credential, while the remaining group still uses v1.

### 18.2. Symptoms

- Users hold active opaque access tokens.
- Requests hitting new pods return 200 when scope/object match.
- Requests hitting old pods receive **HTTP 401 Unauthorized** from the AS during introspection.
- Clients receive 401/500/503 depending on RS exception handling; behavior is inconsistent across pods.

### 18.3. Proper classification

~~~text
AS HTTP 401 for introspection caller:
    RS credential is not accepted by AS.

NOT equivalent to:
    {"active": false} for the user's access token.
~~~

Do not tell all Clients to refresh tokens when the cause is stale RS credentials. Instead:

1. Identify pods/regions using secret v1 vs v2 without printing secret values.
2. Check AS registration and required Basic/mTLS method.
3. Canary one pod with active/inactive test tokens.
4. Roll out the new secret via the secret manager and approved restart/reload strategy.
5. Revoke the old credential per incident/rotation policy.
6. Monitor AS caller 401s, API errors, introspection p99, and cache freshness.
7. Do not pass unchecked tokens through to mask errors.

### 18.4. Lesson from the case study

`RestClient` only sends HTTP; the **RS credential lifecycle** must be designed separately, and error classification is a prerequisite to avoid **Client refresh storms**.


## 19. Case study: form encoding bug and mistaking the introspection endpoint

### 19.1. A token with a plus sign

Suppose the AS issues a test opaque token:

~~~text
AbC+12/3=
~~~

A developer concatenates the body manually:

~~~java
// ANTIPATTERN: không form-encode raw token
String body = "token=" + token;
~~~

Under form encoding, `+` can be decoded as a space. The AS receives `AbC 12/3=` instead of the original token and returns `active:false`, making the Client think the token expired.

**Fix:** `MultiValueMap` + `MediaType.APPLICATION_FORM_URLENCODED` and RestClient's message converter, never string concatenation; test that the AS stub receives the exact raw token **after form decoding**.

### 19.2. Mistaking the token endpoint

In deployment:

~~~text
Đúng:
    https://auth.example.test/oauth2/introspect

Sai:
    https://auth.example.test/oauth2/token
~~~

If `RestClient` sends form `token=...` to the token endpoint, the AS may return 400, 401, or a JSON token-grant error. **Do not turn that result into an inactive token**; alert on wrong endpoint/config. RFC 7662 does not mandate a fixed path: inspect AS metadata and contract.

### 19.3. Host redirect risk

If an HTTP client auto-follows `307 Temporary Redirect` from a trusted URI to another domain, the POST can carry the raw token and Basic credentials to an untrusted host. Uncontrolled redirect configuration can cause **credential exfiltration** even when the initial AS URI was right.

**Fix:** Reject unexpected redirects/cross-host redirects; update AS URIs through reviews and test actual HTTP clients/proxies.

### 19.4. Fixing properly does not mean dropping TLS

To “test quickly”, a developer might disable hostname verification or switch to HTTP. Production must not use this workaround: **the AS certificate and TLS connection are the boundary protecting raw Bearer tokens and RS credentials**.

In local tests an AS stub may use loopback HTTP with fake tokens/secrets; that is not guidance to send production credentials over plaintext.

## 20. RestClient introspection test matrix

The matrix aims to miss no bugs at any layer: **configuration → HTTP request → transport → AS response → principal/authorization → cache → security telemetry**.

| ID | Scenario | Expected outcome |
|---|---|---|
| **R01** | POST to right introspection URI. | AS stub receives right method/path. |
| **R02** | Calling issuer root URI instead of introspection. | Reject HTML/redirect/invalid schema. |
| **R03** | Calling token endpoint by mistake. | Do not parse token-grant response as active. |
| **R04** | Calling revocation endpoint by mistake. | Does not make token active; alert on wrong endpoint. |
| **R05** | URI from Client's `X-Introspection-URL` header. | Design rejects SSRF; sends no credentials. |
| **R06** | HTTPS cert wrong hostname. | TLS fails; do not bypass validation. |
| **R07** | AS redirects 302/307 to unfamiliar host. | Do not forward token/Basic credentials to that host. |
| **R08** | URI contains userinfo `user:secret@host`. | Reject config; do not embed secrets in URLs. |
| **R09** | URI has query containing token/secret. | Reject config per policy; keep secrets out of URLs. |
| **R10** | Proper form-urlencoded Content-Type. | AS receives form field `token`. |
| **R11** | JSON Content-Type while AS expects form. | Test catches protocol mismatch. |
| **R12** | Form has `token=abc+123` properly encoded. | AS receives intact token `abc+123`. |
| **R13** | Form has token containing `/`, `=`, `.`. | AS receives intact token after decoding. |
| **R14** | Developer double-encodes token. | Test detects AS receiving altered token. |
| **R15** | HTTP client concatenates raw `token=...` string. | Special-character tests FAIL, forcing converter usage. |
| **R16** | `token_type_hint=access_token`. | AS understands hint; hint not treated as validation. |
| **R17** | RS sends valid Basic caller auth. | AS stub verifies test credentials. |
| **R18** | Wrong RS client secret. | AS 401 caller → fail closed, dependency error. |
| **R19** | AS requires mTLS/private_key_jwt yet RS sends Basic. | Do not skip auth; fix method per AS contract. |
| **R20** | Basic header logged to HTTP debug log. | Redaction test; credentials must not appear. |
| **R21** | Form body token recorded in trace. | SDK/collector/exporter captures no raw tokens. |
| **R22** | HTTP 200 + Boolean `active:true`. | Proceed to audience/scope/expiry policy. |
| **R23** | HTTP 200 + `active:false`. | Inactive token, 401 invalid_token. |
| **R24** | HTTP 200 + `active:"true"`. | Reject malformed schema; do not coerce. |
| **R25** | HTTP 200 missing `active`. | Reject schema; grant no principal. |
| **R26** | HTTP 200 + `active:null`. | Reject schema. |
| **R27** | HTTP 204 no body. | No trusted metadata; fail closed. |
| **R28** | HTTP 200 yet HTML/login page. | Grant no principal; detect wrong endpoint. |
| **R29** | HTTP 200 malformed JSON. | Reject schema; alert on AS contract. |
| **R30** | Response has `aud="orders-api"`. | Passes exact audience check. |
| **R31** | Response has `aud=["orders-api"]`. | Passes exact audience check. |
| **R32** | Response has `aud=["payments-api"]`. | Orders-api rejects wrong audience. |
| **R33** | Response has `aud="orders-api-staging"`. | Reject; no prefix/substring matching. |
| **R34** | Response missing `aud` when policy requires it. | Reject or use equivalent trusted binding. |
| **R35** | Response has `aud` object/integer. | Reject malformed metadata. |
| **R36** | Response has multi-audience including orders-api. | Passes audience only if AS/policy permits; still check scope. |
| **R37** | Response scope `orders:read`. | Maps accurately to `SCOPE_orders:read`. |
| **R38** | Response scope `payments:read`. | Do not automatically map to orders:read. |
| **R39** | Response scope `orders:read:any`. | Does not match `orders:read` via substring. |
| **R40** | Response scope is an object instead of String. | Reject schema; grant no authorities. |
| **R41** | Response has no scope. | Principal lacks required scope; protected route 403. |
| **R42** | Response exp is in the past. | Do not accept token. |
| **R43** | Response exp is a String outside contract. | Reject schema or parse per reviewed contract, not arbitrarily. |
| **R44** | Response has no exp. | AS active still evaluated; cache must have finite TTL per policy. |
| **R45** | AS HTTP 401 caller auth. | Do not treat token as revoked; fail closed. |
| **R46** | AS HTTP 403 caller not allowed to introspect. | Grant no principal; alert on caller policy. |
| **R47** | AS HTTP 429 rate limit. | Budgeted retry if appropriate; do not fail open. |
| **R48** | AS HTTP 500/503. | Dependency error; fail closed when lacking valid cache. |
| **R49** | Connect timeout. | Do not hang indefinitely; fail closed. |
| **R50** | Read timeout. | Do not exceed API deadline; fail closed. |
| **R51** | Circuit breaker open, cache expired. | No permitAll. |
| **R52** | Positive cache lives past exp. | Reject after exp, even on cache hit. |
| **R53** | AS revokes token cached by RS. | Measure revoke SLO; block after TTL/invalidation. |
| **R54** | orders-rs cache used at payments-rs. | No cross-caller/issuer confusion. |
| **R55** | Token right aud/scope yet object belongs to another tenant. | Domain service rejects 403/404. |
| **R56** | DPoP-bound token without proof. | RS rejects per profile; no downgrade. |
| **R57** | mTLS-bound token with wrong cert. | RS rejects sender binding. |
| **R58** | Another filter chain accepts HTTP Basic on Bearer-only route. | Test catches bypass; fix policy. |
| **R59** | MockMvc `opaqueToken()` passes while RestClient URI is wrong. | AS-stub HTTP integration test must catch. |
| **R60** | RS caller secret rotates, one pod keeps old secret. | Pod fails closed, alert AS 401, roll out secret. |
| **R61** | Trace/metrics use raw token as label. | Blocked by policy/test; no high-cardinality secrets. |
| **R62** | RestClient HTTP response too large. | Bounded/fails parsing safely; no OOM. |
| **R63** | AS active:true yet missing `sub` and `client_id`. | Demo strict identity policy rejects. |
| **R64** | AS active:true for a token not intended for access-token API. | Token type policy rejects; do not accept refresh tokens. |

### 20.1. Testing error detection at boundaries

A `RestClient` test only needs to assert HTTP request/response; an `OpaqueTokenIntrospector` test needs to assert principal/exceptions; a `SecurityFilterChain` test needs to assert HTTP statuses and authorization.

| Test layer | Concrete evidence |
|---|---|
| HTTP gateway | URI, POST method, content type, Basic caller auth, form encoding, JSON/status. |
| Introspector validation | Boolean active, exact audience, exp, scope mapping, principal. |
| Spring Security filter | Bearer extraction, route authority, 401/403, no Basic bypass. |
| AS stub integration | Real HTTP to test endpoint and HTTP timeout/schema errors. |
| Gateway e2e | No duplicate-header/parser ambiguity, TLS/proxy consistency. |
| Security regression | Fail closed, no raw token logs, caching/revocation boundaries. |

### 20.2. Testing with fake tokens/secrets

Do not test with real production access tokens or RS secrets. With an AS stub, tokens can be any string the stub is configured to recognize, and test caller credentials must be separate from production credentials.

If testing against a real staging AS is needed, use only **least-privilege staging tokens** with short lifetimes and approval. Do not paste test tokens into bug reports/logs; even in staging, they may still be real Bearer credentials.

## 21. Runbook when custom RestClient introspection encounters incidents

### 21.1. Diagnostic table

| Symptom | Possible root cause | Remediation |
|---|---|---|
| Massive API 401s right after AS secret rotation. | Stale RS caller Basic secret / wrong registration. | Check secret version/AS caller auth, canary, and roll out. |
| Massive API 500/503s after deployment. | Wrong URI, TLS, timeout, custom exception mapping. | Verify endpoint, HTTP status, error class, and handler. |
| AS returns HTML/redirect. | Mistook issuer root/login endpoint. | Use introspection URI matching AS contract. |
| AS receives different token from raw value. | Form double-encoding, `+` sign corrupted. | Test MultiValueMap encoding via AS stub. |
| AS 200 active:false for all tokens. | Wrong AS/issuer/tenant, tokens revoked, AS replica lag. | Check state/issuer and token issuance; never permitAll. |
| One region fails 401 caller, others do not. | Config drift or stale secrets on pods. | Compare versions and credential distribution; rotate. |
| Wrong-audience tokens accepted. | Missing audience validator or mixed caller caches. | Enforce exact aud; test cross-resource tokens. |
| 403 despite valid token. | Wrong `SCOPE_` mapping, object/tenant permissions, new policy. | Cross-check AS response/route/domain policy. |
| p99 latency spikes. | AS RTT, connection pool, cache misses, retry storms. | Bounded timeouts, pool, SLO/cache TTL. |
| Revoked token still grants access. | Stale positive cache / AS replica lag. | Measure propagation SLO, invalidation/TTL. |
| Basic header/token exposed in APM. | RestClient interceptor/auto-instrumentation capture. | Block capture, assess revoke/rotate, audit copies. |
| Clients refresh/login continuously when AS is down. | Dependency errors mistranslated as invalid_token. | Fix exception classification/response contract. |
| DPoP/mTLS-bound token usable without proof. | RS only reads metadata without verifying sender binding. | Implement proof validation and regression tests. |

### 21.2. 12-step investigation and recovery

1. **Scope:** time window, RS pod/region, route, Client versions, recent rollouts.
2. **Read redacted metrics:** AS HTTP 401 caller, 429/5xx, timeouts, schema parse errors, API 401/403/503.
3. **Verify trusted URI:** RFC7662 endpoint, not confused with issuer root/token/revocation.
4. **Check TLS/DNS/egress:** cert/hostname, proxy, redirect policy, network to AS.
5. **Check form and caller auth:** POST method, content type, token encoding, RS credentials version, without printing secrets.
6. **Classify AS result:** `active:false` vs error HTTP statuses/timeouts.
7. **Check introspector bean:** custom bean actually used by filter chain, not replaced by default bean.
8. **Check policy:** audience, issuer, scope, exp, token type, sender binding, and object permissions.
9. **Check cache:** TTL, exp, caller/issuer isolation, revoke propagation.
10. **Maintain fail closed:** do not switch to permitAll or return fake principals when lacking evidence.
11. **Canary then roll out:** test one active token with right audience, one inactive, and one wrong audience; verify AS outage path.
12. **Postmortem:** audit config/secrets/traces, regression tests, runbook, incident notes, and owner.

### 21.3. If suspecting the URI was changed to an untrusted host

This may be a **credential exposure incident**, not just downtime:

- Block paths sending raw tokens/Basic caller credentials to that host.
- Determine when config changed and which pods used the wrong URI.
- Rotate/revoke potentially exposed RS introspection credentials.
- Assess access tokens sent to the unfamiliar host, checking if still active and revoking as needed.
- Inspect proxies, RestClient logs, tracing exporters, APM, queues, backups, and API replay.
- Do not paste raw tokens/secrets into tickets or alerts; use authorized correlation IDs.
- Restore the AS URI from an approved registry and canary-test before rollout.

### 21.4. Avoid “incident fixes” that weaken security

Do not:

- Disable TLS certificate verification.
- Switch AS calls to plaintext `http://`.
- Increase timeouts indefinitely or retry until the AS recovers.
- Remove audience validators to reduce 401s.
- Turn timeouts into `active:true` or generate default principals.
- Enable API Basic auth just to avoid Bearer HTTP 401s.
- Log raw tokens/AS Basic headers to debug faster.

Every workaround can turn an availability incident into **token theft, authentication confusion, or privilege escalation**.


## 22. Design and implementation checklist for RestClient introspector

### 22.1. Choosing the right abstraction and version

- [ ] Confirmed **Spring Framework 6.1+** or a version containing `RestClient`.
- [ ] Spring Security/Boot dependencies managed consistently via BOM/parent.
- [ ] Project uses **Servlet/MVC** when choosing blocking `OpaqueTokenIntrospector`; WebFlux has a separate reactive implementation.
- [ ] Evaluated whether standard introspectors satisfy requirements before writing custom HTTP/parsing.
- [ ] Custom bean is actually used by the Spring Security filter chain.
- [ ] No two `SecurityFilterChain`s have overlapping matchers and conflicting authentication configs.
- [ ] Not copying constructors/HTTP builders from another version while ignoring deprecations/security patches.
- [ ] Example code compiled and tested against **real dependencies** before production use.

### 22.2. RFC 7662 HTTP contract

- [ ] Introspection URI is an approved AS endpoint; not issuer root/token/JWKS/revoke endpoint.
- [ ] URI comes from server config/trusted registry, **not** Client headers/queries/token strings.
- [ ] Uses **HTTPS** only with TLS certificate and hostname verification.
- [ ] Cross-host redirects carrying credentials are blocked or handled per trust policy.
- [ ] HTTP method **POST**, without putting raw tokens in the URL query.
- [ ] Content-Type `application/x-www-form-urlencoded`.
- [ ] Form contains field **`token`** with the exact opaque access token value.
- [ ] `token_type_hint` optional, not used in place of token type validation.
- [ ] Form converter handles `+`, `/`, `=`, `&`, and special characters appropriately in context.
- [ ] Does not double-encode raw tokens or lowercase tokens.
- [ ] AS caller authentication matches registration: Basic/mTLS/private_key_jwt/... .
- [ ] Separate RS caller credentials, not mixed with Client secrets or refresh tokens.
- [ ] `Accept: application/json`, controlling schema and response body size.

### 22.3. Security validation

- [ ] `active` is Boolean true, not coerced from `"true"`.
- [ ] HTTP 200 `active:false` → inactive token, no automatic retries.
- [ ] HTTP 401 caller, 429/5xx/timeout → **unverifiable**, do not assume token inactive.
- [ ] Audience exact-matched with current RS; missing audience when contract requires → reject.
- [ ] Trusted issuer/AS source bound to endpoint/tenant.
- [ ] Scope mapped to exact `SCOPE_` authorities, no substrings.
- [ ] Expiration/nbf/token type per contract; cache does not exceed exp.
- [ ] Sender-constrained DPoP/mTLS tokens have real proof validation.
- [ ] User vs workload principals properly identified.
- [ ] Service layer checks subject, tenant, object, and action permissions.
- [ ] Does not generate default principals when AS errors; **fail closed**.
- [ ] Does not turn schema error or timeout branches into `active:true`.

### 22.4. Reliability, caching, and operations

- [ ] Finite connect/read/pool acquisition/request deadlines.
- [ ] Connection pool/concurrency limits matched to RS and AS load.
- [ ] Retries have backoff/jitter and bounded attempt counts/overall deadlines.
- [ ] Circuit breaker does not open access when AS is unavailable.
- [ ] Cache, if present, is an explicit decision with finite TTL bounded by exp.
- [ ] Cache key contains no loggable raw tokens; uses HMAC if appropriate.
- [ ] Cache isolates issuer, RS caller, tenant, token type, and policy context.
- [ ] Measured **revocation propagation SLO** end-to-end.
- [ ] Metrics separate active/inactive/unverifiable, AS caller errors, wrong audience.
- [ ] APM/logs/exceptions contain no Bearer tokens, Basic credentials, or introspection bodies.
- [ ] Process exists for rotating/revoking RS credentials, canarying, and auditing.
- [ ] URI config drift across pods/regions is detected.
- [ ] AS HA/failover uses only trusted endpoints, never arbitrary URLs.

### 22.5. Testing

- [ ] Test `RestClient` POST/path/header/form via MockRestServiceServer or HTTP stub.
- [ ] Test form `+`, `/`, `=` do not alter raw tokens.
- [ ] Test AS HTTP 401 caller, 429, 5xx, timeouts, TLS errors.
- [ ] Test AS 200 active:true/false, malformed JSON/missing active/wrong types.
- [ ] Unit test audience String/List/none/wrong/malformed and scope mapping.
- [ ] Test past exp, missing exp, fixed clock to avoid flakiness.
- [ ] MockMvc tests for route scopes and Basic/session bypass.
- [ ] Integration tests: Bearer header → custom bean → RestClient → AS stub → route.
- [ ] Test token with right scope yet different tenant/object is rejected.
- [ ] Test cache TTL/revocation and AS outage fail-closed behavior.
- [ ] Test DPoP/mTLS proofs if used.
- [ ] Test log/trace redaction; use no production credentials in tests.
- [ ] Regression tests when upgrading Spring Boot/Framework/Security versions.

## 23. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “RestClient is an OpaqueTokenIntrospector.” | RestClient is just an HTTP client; the introspector must also verify the token and build the principal. |
| “RestClient is newer so it includes safe caching and retries automatically.” | Timeouts/retries/caching must be configured and tested separately. |
| “HTTP 200 from introspection means the token is active.” | `active` is a Boolean in the body and may be false. |
| “`active:"true"` is the same as Boolean true.” | Violates RFC 7662 schema; do not coerce to grant access. |
| “AS HTTP 401 proves the Client's token was revoked.” | RS caller secret may be wrong; no token state conclusion. |
| “Basic on outbound AS call means business APIs must also enable Basic.” | Two different hops: Client→RS Bearer, RS→AS Basic caller auth. |
| “AS introspection automatically authorizes all APIs trusting the same issuer.” | Each RS must evaluate audience and scope separately. |
| “Scope orders:read proves the token is meant for orders-api.” | Scope and audience are two independent constraints. |
| “Missing aud means the token works for every API.” | Missing audience evidence must reject or use equivalent trusted binding. |
| “Having SCOPE_orders:read lets you read every order.” | Domain authorization must check object/tenant. |
| “JWT and opaque use two different HTTP schemes.” | Both can use Bearer; verification mechanisms differ. |
| “The token looks like it has three dots so no introspection is needed.” | The AS–RS contract chooses the mode, not string appearance. |
| “Form bodies can concatenate `token=` + rawToken.” | Must form-encode; `+`, `&`, `=` can alter the token. |
| “URL queries are safe because of HTTPS.” | Queries easily leak in proxies, logs, referrers, and monitoring. |
| “Using RestClient while disabling TLS fixes handshakes.” | Loses credential protection; fix trust store/certificates instead. |
| “Following redirects to any host is still safe.” | Risks sending tokens and Basic RS credentials to an attacker host. |
| “AS exception bodies are harmless to log.” | May contain credentials/metadata; must sanitize. |
| “When the AS times out, return a principal with read permissions to keep uptime.” | Fail open causes bypass; use valid unexpired trusted cache or fail closed. |
| “An active cache can be used forever when the AS is down.” | Cache TTL/exp are finite; revoke SLO forbids infinite staleness. |
| “Caching metadata by raw token works for every RS.” | Requires caller/issuer/tenant/policy isolation without exposing tokens in keys. |
| “Negative-cache HTTP 401/timeouts like active:false.” | HTTP errors are not RFC 7662 responses confirming inactive tokens. |
| “DPoP/mTLS only requires reading `cnf` in JSON.” | The RS must actually verify the sender proof/key binding. |
| “`MockMvc opaqueToken()` tests already ran RestClient.” | The helper can inject Authentication without making HTTP calls. |
| “Testing the HTTP gateway alone proves SecurityFilterChain is right.” | Integration tests of filter + AS stub and object rights are needed. |
| “Spring Boot automatically uses the custom bean even with multiple introspectors.” | Must check bean wiring, qualifiers, and chain selectors. |
| “Token errors and AS errors can return the same internal message.” | Distinct error classes are needed to prevent Client refresh storms. |
| “Changing the RS caller secret revokes all access tokens.” | RS introspection credentials and token lifecycles are separate states. |
| “Seeing API 200s increase means good resilience.” | If caused by permitAll during AS outages, that is a vulnerability. |

## 24. Self-check questions

1. Why can an opaque access token not be considered valid by the RS merely by checking it is a non-empty string?
2. How do `RestClient` and `OpaqueTokenIntrospector` differ in role?
3. Which Spring Framework line introduced RestClient, and is it better suited for Servlet or WebFlux?
4. When should you use a standard framework introspector instead of writing RestClient yourself?
5. What HTTP method and Content-Type does an RFC 7662 introspection request require?
6. Why is `token` a mandatory form field while `token_type_hint` is only a hint?
7. If a token contains a `+` sign, why does string-concatenated form building fail easily?
8. What errors do `LinkedMultiValueMap` and form message converters prevent?
9. Why must you not double-encode a token before putting it into MultiValueMap?
10. How do Basic caller credentials sent RS→AS differ from Bearer Client→RS?
11. Why does `httpBasic().disable()` on the inbound API not prevent outbound RestClient from using Basic?
12. With an AS requiring mTLS/private_key_jwt, can you only use `setBasicAuth`?
13. Why must the introspection URI come from trusted config rather than `X-Introspection-URL`?
14. Does HTTPS automatically make a URI pointing to an attacker host trustworthy?
15. Why are cross-host redirects especially dangerous with POST introspection?
16. Which timeout/connection-pool limits must be controlled when the AS is slow?
17. Why is HTTP 200 insufficient to verify a token is active?
18. When `active=false`, should you retry just because the token is inactive?
19. When `active="true"` as a string, how should the introspector handle it?
20. AS returns HTTP 401 due to expired RS credentials: can you conclude the user's token was revoked?
21. Why should `BadOpaqueTokenException` be distinguished from dependency exceptions?
22. Does a custom RuntimeException from an introspector automatically become HTTP 503 in every Spring version?
23. Why must `aud=payments-api` and `scope=orders:read` still be rejected by orders-api?
24. Distinguish scope, audience, issuer, subject, and object permissions.
25. If `aud` is missing, what other trustworthy resource evidence might an RS use?
26. Why is `scope.contains("read")` a dangerous authorization bug?
27. How do `SCOPE_orders:read` and `ROLE_ADMIN` differ?
28. Why does a principal created from `client_id` not automatically hold a user's permissions?
29. When the AS does not return `exp`, what policy must positive caches follow?
30. If the AS revokes a token 5 seconds after the RS caches active for 30 seconds, how long is the remaining lag risk in the simple example?
31. Why must the cache namespace contain issuer/RS caller/tenant/policy?
32. How do you avoid raw tokens appearing in cache keys or metric labels?
33. Why does a cached principal not guarantee a token stays active forever?
34. What proofs must a DPoP/mTLS-bound token verify beyond introspection `active:true`?
35. What does `MockRestServiceServer.bindTo(RestClient.Builder)` prove?
36. Why must form encoder tests include tokens with `+`, `/`, `=`?
37. Why is MockMvc `opaqueToken()` insufficient to test URIs and Basic caller authentication?
38. Design an AS stub with three tokens: active with right audience, inactive, and active with wrong audience.
39. When the AS returns HTTP 429/5xx, what bounds must retries have to avoid overload?
40. When the circuit breaker is open, why must requests not pass through if the cache TTL has expired?
41. How must an API with multiple ASs/tenants select the introspection URI to avoid SSRF?
42. If a URI was changed to an unfamiliar host in production, which credentials and copies must be assessed?
43. When rotating RS introspection credentials, which error classes and pod versions must be monitored?
44. Why should you not log all of `principal.getAttributes()` after introspection?
45. If a custom introspector is registered yet the filter chain uses the default bean, what test will catch it?
46. Why must both route scopes and business object permissions be tested?
47. In a system with inbound Basic enabled, what mistake makes a Bearer-required API accessible?
48. Write a minimal checklist for deploying new RestClient introspection without leaking tokens or failing open.

**Remember:** In a **custom OpaqueTokenIntrospector**, **Spring RestClient** is responsible for calling the **RFC 7662 introspection endpoint** via HTTP **POST form-urlencoded** with the raw opaque token and **dedicated RS caller credentials**. `RestClient` **does not conclude token validity by itself**: the application must verify **Boolean `active`**, audience, scope, expiry, token type, and object/tenant permissions, along with sender proofs when required by the profile. **AS returning `active:false` differs from AS timeout/HTTP 401 caller/5xx**; without a trusted result or valid unexpired cache, **fail closed**. URI config, TLS, timeouts, retries, cache/revocation SLOs, and telemetry redaction are non-negotiable parts. Test the full chain **HTTP gateway → custom introspector → Spring filter chain → AS stub** before going to production.

## References

- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html)
- [Spring Framework Reference — MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security / OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
