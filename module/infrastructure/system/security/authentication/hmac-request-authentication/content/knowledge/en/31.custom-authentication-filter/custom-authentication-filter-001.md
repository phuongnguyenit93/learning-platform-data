# When Is a Custom Filter Needed?

In a Spring Security application, a **custom authentication filter** is a component that participates in the HTTP processing chain before a request reaches a controller, typically to **identify an authentication mechanism, extract credentials from the request, verify them using a trusted service, and place an Authentication into the SecurityContext**. However, not every custom security mechanism requires writing a Servlet Filter from scratch.

This lesson belongs to the **Custom authentication filter** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The overall module covers authenticating HTTP requests with **HMAC using a shared secret**, canonical requests containing method/URI/headers and/or body per a signing contract, signature verification, timestamp/nonce anti-replay checks, key rotation, proxy/gateway testing, and the boundary between **authentication** and **authorization**.

> **Selection rule:** Only add a custom filter when processing is required **right at the HTTP security boundary** and built-in mechanisms cannot satisfy it cleanly. For **whole-request** HMAC—especially when you need to read raw body bytes, reject duplicate headers, select credentials by signed key ID, and enforce replay decisions ahead of the controller—a filter at the authentication position is usually appropriate. However, **HMAC primitives, key registries, canonicalizers, replay stores, and policies should not all be stuffed into `doFilterInternal`**. Prefer splitting them into independently testable services.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain filters in the **Servlet FilterChain** and **Spring Security FilterChainProxy**, and know where authentication sits relative to controllers/interceptors.
2. State **scenarios where a custom filter is unnecessary**, even when the system has custom security logic.
3. Distinguish `AuthenticationFilter` + `AuthenticationConverter` + `AuthenticationManager`/`AuthenticationProvider` from a hand-written `OncePerRequestFilter`.
4. Determine when HMAC request authentication needs access to method, original URI, signed headers, and raw body bytes **before handler execution**.
5. Propose clean responsibilities across filter, canonicalizer, verifier, credential registry, nonce store, and authorization policy.
6. Read an HMAC HTTP request and describe the complete authentication pipeline, from parsing to authenticated principal.
7. Recognize risks of **body consumption**, duplicate headers, proxy rewrites, filter ordering, request wrapping, and async/error dispatches.
8. Write a Java 17/Spring Security Servlet skeleton for a filter that delegates HMAC verification to a service.
9. Design exception/failure handling, security context lifecycle, and stateless session policy.
10. Test mandatory/optional HMAC enforcement per endpoint, cross-client/multi-tenant boundaries, and real-world failure modes.

## 2. What Problem Does a Filter Solve?

An HTTP request passes through multiple layers:

~~~mermaid
flowchart TD
    A[Client HTTP request] --> B[Proxy / gateway / servlet container]
    B --> C[Servlet FilterChain]
    C --> D[Spring Security FilterChainProxy]
    D --> E[SecurityContextHolderFilter and security filters]
    E --> F[Authentication mechanism: built-in or custom]
    F --> G[AuthorizationFilter and request policy]
    G --> H[DispatcherServlet / Spring MVC]
    H --> I[Controller / method security]
    I --> J[Business service and persistence]
~~~

A **Servlet Filter** sees the request/response at the web layer before the controller. Spring Security organizes an ordered set of filters applied through `FilterChainProxy`. An authentication filter typically:

- Checks whether the request belongs to the mechanism it owns.
- Extracts credentials and metadata according to the **protocol grammar**.
- Delegates verification to `AuthenticationManager`/`AuthenticationProvider` or a verifier service with clear responsibilities.
- On success, places a trusted `Authentication` into `SecurityContext` following Spring Security's lifecycle rules.
- On failure, stops the request and returns an appropriate response without forwarding to the business handler.
- When the request does not belong to its mechanism, **intentionally skips** so another filter chain or the current chain can handle it.

**A filter is not where every resource is authorized.** After authentication, `AuthorizationFilter`, method security, resource-level policies, and domain services still check whether the principal is allowed to perform the action.

### 2.1. Authentication and Authorization Are Different

Example of an HMAC generated with client A's secret:

~~~text
keyId      = client-a-k3
HMAC tag   = valid for request
principal  = client-a-service
tenant     = tenant-A
target URI = /v1/tenants/tenant-B/orders
~~~

It is possible for **authentication to PASS** for client A while **authorization DENIES** because A lacks permission on tenant B. A custom filter must never treat a valid signature as permission to bypass endpoints or grant roles from a self-declared `X-Role: admin` header.

### 2.2. A Filter Is Part of the Security Chain, Not a Generic "Run-First" Utility

If you write a `@Component` extending `OncePerRequestFilter`, Spring Boot may register it as a **global Servlet Filter**, distinct from adding it to the **Spring Security chain** via `http.addFilterBefore/After/At`. Double registration can cause the filter to run twice or at an unexpected position. You need a consistent registration strategy and real tests of the filter chain.

## 3. Cases Where You Should NOT Write a Custom Authentication Filter

Before creating a new filter, ask: "Does Spring Security already have a mechanism that fulfills this exact contract?"

| Need | Preferred Approach | Why Not Write a Custom Filter? |
| --- | --- | --- |
| Standard Bearer JWT | OAuth2 Resource Server / JWT support | Already handles token parsing, validation, and principal integration |
| Opaque OAuth2 access token | Resource Server opaque token introspection | Built-in support is cleaner than calling introspection manually in a filter |
| HTTP Basic | HTTP Basic support | Avoids manual parsing and callbacks |
| Form login | Form Login / framework authentication flow | Handles sessions/logins using standard framework mechanics |
| OAuth2/OIDC login | OAuth2 Client/Login support | Avoids reimplementing complex protocols |
| mTLS client certificate | TLS termination + Spring Security X.509/mTLS integration matching topology | Never read a caller-declared certificate header |
| Only tenant/resource policy needed | `AuthorizationManager`, method security, domain checks | That is **authorization**, not a new authentication scheme |
| Only adding audit/request correlation | Appropriate observability/interceptor/filter, not necessarily an authentication filter | No credentials to verify |
| Only validating JSON business fields | Bean Validation/controller/service | That is input validation, not request authentication |
| Only one Authentication conversion step | `AuthenticationConverter` + `AuthenticationProvider` | Can reuse `AuthenticationFilter` |
| Only wanting a different credential registry | Custom `AuthenticationProvider`/service | Credential lookup logic does not require changing the HTTP filter |

When a built-in mechanism satisfies the contract, writing a custom filter usually increases the risk of missing steps already handled by the framework: context lifecycle, auth exceptions, header parsing, request matching, session policy, and security events.

### 3.1. HMAC Is Not Equivalent to OAuth2

HMAC request signing can make sense for service-to-service or partner APIs under a custom protocol. If the requirement is simply authenticating an API with **OAuth2 Bearer JWT**, do not force HMAC and end up inventing key distribution and rotation yourself.

Conversely, if a partner contract specifies a **per-request signature over method, URI, headers, and body**, a plain OAuth2 Bearer token **does not fully replace per-request integrity binding**. Choose the mechanism according to the threat model and integration contract.

### 3.2. "Wanting a Custom 401 Response" Is Not Enough Reason

Changing error formats can be solved with an `AuthenticationEntryPoint` or `AuthenticationFailureHandler`. Adding claims from an internal source can be done in a converter/provider/user service. Merely wanting to return JSON `{"error":"UNAUTHORIZED"}` does not mean you should write a filter handling all authentication.

## 4. Decision Tree: Do You Really Need a Custom Filter?

~~~mermaid
flowchart TD
    A[Does the API need special authentication?] --> B{Is a standard Spring Security mechanism suitable?}
    B -- Yes --> C[Use standard mechanism + configure policy]
    B -- No --> D{Only need credential parser + provider?}
    D -- Yes --> E[AuthenticationFilter + AuthenticationConverter + Provider]
    D -- No --> F{Need special HTTP boundary manipulation?}
    F -- No --> G[Put logic in AuthenticationProvider/service]
    F -- Yes --> H[Custom OncePerRequestFilter or specialized filter]
    H --> I[Delegate HMAC, replay, registry to testable services]
    I --> J[Verify body replay, ordering, context, errors, gateway]
~~~

Progress from **standard mechanism → framework extension points → minimal custom filter**, rather than starting with a huge `doFilterInternal`.

### 4.1. When Is `AuthenticationFilter` Enough?

In Spring Security's Servlet model, `AuthenticationFilter` can combine:

- `RequestMatcher` deciding which requests require the mechanism.
- `AuthenticationConverter` converting the HTTP request into an **unauthenticated Authentication request** carrying credentials/metadata.
- `AuthenticationManager` / `AuthenticationProvider` performing verification.
- Authentication success/failure handlers per contract.
- `SecurityContextRepository`/context handling per framework configuration.

If your HMAC request can be safely represented by data the converter can read **without breaking body streaming**, this is usually easier to maintain than writing a full custom filter.

### 4.2. When Is `OncePerRequestFilter` Worth Considering?

When the protocol requires one or more of the following **and existing extension points cannot solve them cleanly in the real topology**:

- Capturing raw body bytes **before MVC deserialization** and forwarding a request wrapper whose body can be re-read.
- Checking multiple sources of signed metadata and rejecting header ambiguity **at the HTTP boundary**.
- Normalizing/forwarding trusted original URI semantics across a gateway rewrite with a complex signing contract.
- Making a single signed-request authentication decision ahead of all matching handlers, including streaming/large-body policies.
- Needing tight integration between the signature verifier, replay gate, and a custom authentication mechanism that cannot be cleanly expressed via converter/provider.
- Having admission/audit/blocking requirements before any downstream consumer reads or causes side effects.

**"Needing the raw body" does not automatically force writing a custom filter:** a converter paired with an upstream request wrapper, or body-signing verification at the gateway, may still fit better. Decide based on request lifecycle and separation of responsibilities.

## 5. Per-Request HMAC as a Practical Example Requiring Filter Consideration

A request may look like:

~~~http
POST /signed-api/orders?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <base64url-hmac-sha256-tag>

{"orderId":"O42","amount":250000}
~~~

An **illustrative** canonical request (not a universal standard):

~~~text
HMAC-REQUEST-V1
POST
/signed-api/orders
dryRun=false
audience:orders-api
content-type:application/json
key-id:partner-a-k3
timestamp:1800000030
nonce:0123456789abcdef0123456789abcdef
body-sha256:<sha256-hex-of-actual-raw-body-bytes>
~~~

Assumptions for version V1:

1. Lines are joined with LF and UTF-8 encoded, with no trailing LF.
2. Method, raw path, canonical query, and mandatory signed headers follow an explicit contract.
3. Key ID, timestamp, and nonce are included in the signed bytes.
4. Body hash is **computed by the verifier from the actual received body bytes**, never trusting a client-supplied hash.
5. The server fetches the secret from a **trusted registry** by exact key ID.
6. The tag is the **full 32-byte HMAC-SHA256 output**, encoded in Base64URL without padding.
7. The HMAC input does not include the `X-Signature` tag itself.
8. Audience, algorithm, key status/expiry, and principal are governed by server-side policy.
9. Timestamp freshness and atomic nonce replay claiming are checked independently alongside the HMAC match.
10. The authenticated principal still requires authorization on action/tenant/resource.

If the controller reads `@RequestBody` before custom auth logic runs, the system could:

- Let business deserialization/execution run before authentication.
- Hash re-parsed/re-serialized JSON instead of the raw bytes sent by the signer.
- Miss canonical path/query/headers or sign differently than the proxy.
- Allow a client to create signed header/body inconsistencies undetected by the verifier.
- Receive duplicate/ambiguous content already normalized by the container.

Thus **per-request HMAC** typically requires verification at the security/web filter layer ahead of the controller. Still, **how the filter is structured** should favor appropriate framework extension points.

## 6. What Should the Filter Do and NOT Do?

| Responsibility | Appropriate Place | Notes |
| --- | --- | --- |
| Endpoint/protocol selection | Security chain matcher + filter matcher | Never run unexpectedly on form-login or actuator |
| Header extraction & strict parsing | Converter / HTTP adapter | Reject missing/duplicate/malformed |
| Body byte access | Boundary adapter/request wrapper | Ensure downstream re-reads exact bytes |
| Canonical request | Pure canonicalizer | Versioned with golden fixtures |
| Secret selection by key ID | Credential registry/verifier | No fallback, no key enumeration |
| Expected HMAC tag | Crypto verifier | Full tag, constant-time-ish comparison primitive |
| Timestamp/nonce policy | Replay/freshness service | Shared atomic store, fail closed |
| Key rotation/disabled/revoked | Trusted key policy | Never trust status from client |
| Principal and authorities | AuthenticationProvider / trusted result | Never take roles from untrusted headers |
| Placing Authentication in context | Security authentication integration | Follows chain lifecycle |
| Tenant/object authorization | AuthorizationManager, method/domain layer | Never bypass when MAC matches |
| Business idempotency | Domain persistence/transaction | Never use nonce as a substitute for idempotency |
| Auth errors and responses | AuthenticationEntryPoint/FailureHandler | Generic public errors, rich internal telemetry |
| Audit metrics | Structured logging/observability | Never log raw secrets/expected tags |

**The filter should be a thin adapter**, not a crypto service, replay store, JSON parser, policy engine, and business service combined into one class.

### 6.1. What If HMAC Is Only Needed on a Single Webhook Endpoint?

Use a narrow security chain or a filter/converter matching only the webhook route. Do not attach a custom HMAC filter across the entire application where it would block UI, health endpoints, session logins, or OAuth callbacks. A webhook receiver with a provider-specific signature also needs policies for timestamps/replay/body bytes and transport; use just enough framework adapter.

### 6.2. What If You Only Need to Check Tenant in the Request?

That is authorization. Once the principal is authenticated via Bearer/mTLS/HMAC, use `AuthorizationManager` or domain-level policy to check whether the principal may access the tenant. Writing a second authentication filter solely to check tenant blurs responsibilities and error handling.

## 7. Invariants Before Accepting a Custom Filter

An HMAC filter design is acceptable if it preserves these invariants:

1. **Requests outside the mechanism** do not have their context or body altered by the filter.
2. **Requests requiring HMAC** cannot bypass the filter via missing headers or sending another mechanism if the endpoint allows HMAC only.
3. **Exactly one canonical credential selector** is parsed from the request; duplicate `Authorization`/`X-Key-Id` must be rejected at the trust boundary.
4. **Client-declared Key ID is not the principal**; only the trusted key record after MAC verification may build the `Authentication`.
5. There is no default secret or trying all keys until a tag matches.
6. Signed method, target URI, and header/body semantics match the request executed by the handler.
7. The full HMAC tag is strictly decoded and compared; never accept prefix/truncated tags.
8. Timestamp and nonce are signed, and freshness policy is consistent with the clock.
9. Atomic nonce admission happens only after a valid MAC, against a shared store with sufficient TTL.
10. REVOKED keys, expired keys, wrong audiences, or denied tenants never execute business logic even if the tag matches.
11. No `SecurityContext` is created/retained when authentication fails.
12. Successful `Authentication` carries principal/authorities from a trusted source, never from caller-provided `X-Role`.
13. The filter does not accidentally execute twice due to registration both outside and inside Spring Security.
14. Async/error dispatches, gateway retries, and request body replay have explicit policies.
15. Monitoring/public errors never leak shared secrets, expected HMACs, full replayable signed requests, or out-of-scope key/tenant states.

## 8. Placing the Filter in the Right Spring Security Filter Chain

### 8.1. Servlet Filter Chain vs. Spring Security Chain

A Spring Boot application may look like:

~~~text
Servlet container
  -> ordinary servlet filters
  -> DelegatingFilterProxy
      -> FilterChainProxy
          -> selected SecurityFilterChain (first matching chain)
              -> security context lifecycle filter
              -> configured authentication filters
              -> exception translation / authorization filters
  -> DispatcherServlet
  -> Controller
~~~

The exact order and concrete components depend on configuration and Spring Security version; do not treat this diagram as an absolute ordering list of every filter.

`SecurityFilterChain` is selected via `RequestMatcher`. When multiple chains exist, the **first matching chain** is used. `/signed-api/**` endpoints requiring HMAC should have a clear chain, avoiding a higher-priority catch-all chain that accidentally skips HMAC.

### 8.2. Per-Endpoint Spring Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

public class SignedApiSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain signedApiChain(
            HttpSecurity http,
            HmacAuthenticationFilter hmacFilter) throws Exception {

        http.securityMatcher("/signed-api/**");

        http.sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        http.authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated());

        // Disable CSRF only when truly a stateless, non-browser API
        // not using cookie/session credentials.
        http.csrf(csrf -> csrf.disable());

        http.addFilterBefore(
                hmacFilter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
~~~

This is an **illustrative Spring Security Servlet 6-style configuration**, not including all application beans. `HmacAuthenticationFilter` will be defined in a later section.

### 8.3. Correct Placement Is More Than One addFilterBefore Line

- Run after the security context management mechanism and before request authorization.
- If the filter throws `AuthenticationException` ahead of `ExceptionTranslationFilter`, do **not** assume the downstream filter catches it; handle failures in the filter or use `AuthenticationFilter`.
- Do not touch the body/context of requests outside HMAC endpoints.
- Do not leave gaps via a higher-priority catch-all chain ahead of the HMAC chain.
- Verify ordering on the **actual** filter chain and across all endpoint variants.

### 8.4. Avoiding Double Filter Registration

A Spring bean extending `OncePerRequestFilter` is sometimes **auto-registered** by Spring Boot in the Servlet container while you also add it to Spring Security via `http.addFilterBefore`. That can cause double execution or running outside the proper context.

If the filter is a Spring bean and should **only** live inside the security chain, you can disable ordinary servlet registration:

~~~java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;

@Bean
FilterRegistrationBean<HmacAuthenticationFilter> hmacRegistration(
        HmacAuthenticationFilter filter) {
    var registration = new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
~~~

Verify the actual bean/servlet registration topology. Do not disable a filter and then forget to attach it to the chain requiring authentication.

### 8.5. Multiple Mechanisms

An API may organize routes as:

~~~text
/signed-api/** -> HMAC required
/oauth-api/**  -> OAuth2 Resource Server Bearer
/login/**      -> Session/form login
/actuator/**   -> Health/admin policy
~~~

Never silently "try HMAC, fail, and fall back to Bearer" on an endpoint requiring per-request HMAC integrity. If multiple schemes are intentionally supported, define an explicit routing/selection policy and test for **cross-scheme confusion**.

## 9. Minimal Customization: AuthenticationFilter + Converter + Provider

If the problem is solely extracting HMAC metadata and verifying a custom credential type, consider leveraging `AuthenticationFilter` instead of writing the entire lifecycle manually.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[AuthenticationFilter]
    B --> C[AuthenticationConverter]
    C --> D[Unauthenticated HMAC Authentication]
    D --> E[AuthenticationManager]
    E --> F[AuthenticationProvider]
    F --> G[Key registry + HMAC and replay services]
    G --> H{Verified?}
    H -- Yes --> I[Trusted Authentication principal and authorities]
    H -- No --> J[Failure handler]
    I --> K[SecurityContext integration]
    K --> L[Authorization]
~~~

- `AuthenticationConverter` extracts credentials/metadata and creates an **unauthenticated Authentication token**.
- `AuthenticationManager` locates the matching provider.
- `AuthenticationProvider` uses the trusted registry/secret to verify and return the principal on success.
- `AuthenticationFilter` provides request matching, success/failure handlers, and security context integration.

### 9.1. An Unauthenticated Data Carrier

~~~java
public record PresentedHmacV1(
        String keyId,
        String timestampText,
        String nonceText,
        String signatureText,
        byte[] canonicalBytes) {

    public PresentedHmacV1 {
        canonicalBytes = canonicalBytes.clone();
    }

    @Override
    public byte[] canonicalBytes() {
        return canonicalBytes.clone();
    }
}
~~~

`canonicalBytes` must come from a **trusted HTTP canonicalizer**, not a client-sent `X-Canonical-Request` field. Do not put caller-supplied principals/roles into an authenticated token before checking the MAC.

### 9.2. A Converter Reading the Body Must Still Preserve the Body

If HMAC signs the raw body, the converter may have to read `ServletInputStream`. The framework **does not automatically rewind the body stream**. You must have a tested wrapper/filter so downstream reads the exact body bytes, or redesign the signing boundary.

If you only need a custom `AuthenticationProvider` within an existing HTTP mechanism, you do not need a custom Servlet Filter just to change key/permission lookup.

### 9.3. When Is OncePerRequestFilter Needed?

When HTTP boundary control is required that converter/provider cannot cleanly handle, such as:

- Reading raw body before MVC and **passing a body-replay wrapper** downstream.
- Enforcing strict header duplicates/HTTP sources and signing metadata at ingress.
- Binding original URI rewritten by a gateway through a trust contract.
- Enforcing an admission policy for signed requests ahead of any business consumer.
- Integrating a specialized HMAC mechanism whose request lifecycle lies outside `AuthenticationFilter`'s contract.

Still, **having a raw body does not automatically mandate a custom filter**: a dedicated body wrapper + `AuthenticationFilter` may fit better. Choose the approach with the least custom security code that meets the requirements.

## 10. Reading Raw Body Bytes Before the Controller

Per-request HMAC often signs the SHA-256 digest of the **raw HTTP body**. Two JSON payloads can carry identical logical data while having different bytes:

~~~json
{"amount":100,"currency":"VND"}
~~~

~~~json
{ "currency": "VND", "amount": 100 }
~~~

If the signing contract specifies raw bytes, these have **different SHA-256 digests**. The verifier must never deserialize JSON and re-serialize it to compute an expected tag in a way that happens to match one client SDK.

### 10.1. ServletInputStream Has a Lifecycle

Reading `request.getInputStream()` can consume the stream. If the filter reads the body and calls `filterChain.doFilter(request, response)` with the original request, a controller using `@RequestBody` may receive an empty body.

A proper boundary adapter must:

1. Limit request body size **before and during reading**, never allocating unbounded memory.
2. Hash/select canonical bytes using the exact raw representation received.
3. If buffered, **wrap the request** so downstream re-reads **the exact verified bytes**.
4. Ensure `getInputStream()`, `getReader()`, and async/non-blocking API semantics fit the Servlet stack.
5. Define policies for `Content-Encoding`, charset, chunked transfer, multipart, and streaming.
6. Avoid logging raw bodies containing sensitive data while debugging signatures.
7. Prevent `getParameterMap()` or other middleware from consuming a form body **before** verification.
8. Never trust a client-sent body-hash header unless the verifier recomputes it from the raw body.

### 10.2. ContentCachingRequestWrapper Does Not Automatically Rewind the Body

Spring's `ContentCachingRequestWrapper` caches the body **as** the stream/reader is consumed. It does not proactively read the entire body and does not allow downstream to automatically re-read the stream from the beginning after a filter has consumed it.

Incorrect assumption example:

~~~java
var wrapper = new ContentCachingRequestWrapper(request);
byte[] body = wrapper.getContentAsByteArray(); // May still be empty.
filterChain.doFilter(wrapper, response);
~~~

If nothing has read it yet, the content cache may still be empty. If the filter already consumed the body, downstream may not be able to re-read it via that wrapper. To let both HMAC and the controller read the body, use a properly designed and tested **body-replay wrapper** or verify at the gateway/another trust boundary.

### 10.3. Never Read Unboundedly with readAllBytes()

An HMAC filter that reads the whole body with unbounded `readAllBytes()` can turn the endpoint into a memory-exhaustion target. Example policy:

~~~text
maxSignedBodyBytes = 1 MiB
when too large = reject before business
buffered-body = bounded bytes with replay support
streaming-upload = separate signing contract
~~~

The 1 MiB cap is illustrative and must fit the API. Do not rely solely on client-declared `Content-Length`; enforce the actual byte count read. Limits can be placed at the gateway, container, and application, accounting for body compression/expansion.

### 10.4. Streaming and Large Uploads

If an endpoint accepts gigabyte payloads, buffering the entire body into the heap inside a filter is unacceptable. Design a streaming MAC/tee or gateway verification, signed chunk protocol, and appropriate upload session/metadata authorization.

Do not equate "a custom filter can read the request" with "a custom filter is appropriate for every payload." Mishandling async callbacks and non-blocking input can cause deadlocks or lost bytes.

## 11. Canonical Path/Headers Across a Reverse Proxy

Example:

~~~text
Client:  POST /public/v1/orders?x=1&y=2
Gateway: removes /public prefix
Backend: POST /v1/orders?x=1&y=2
~~~

If the client signs the public path while the backend only sees the internal path, HMAC will mismatch. Worse: if the gateway, verifier, and router interpret resource semantics differently, a valid tag could authorize an operation unintended by the signer.

### 11.1. Defining the Signing Boundary

Deliberate options:

- Verify **before gateway rewrite**, then forward authenticated principal/request context over an integrity-protected channel to the backend.
- Define a single canonical representation shared by client and backend, with explicit versioning.
- Have the gateway pass trusted original request metadata while the backend trusts only an authenticated proxy and strips caller-declared headers.

**Never** try public path, internal path, and decoded path sequentially until one tag matches. That kind of "compatibility fallback" introduces ambiguity and weakens signature binding.

### 11.2. Details That Must Be Tested

| Component | Potential Disagreement |
| --- | --- |
| HTTP method | GET/POST, method override |
| Path | Encoded slash, dot segments, trailing slash, prefix rewrite |
| Query | Ordering, duplicate keys, blank vs absent, percent-encoding |
| Host/authority | HTTP/1.1 Host vs HTTP/2 :authority, trusted forwarding |
| Header names | HTTP case-insensitive names; canonical lowercasing |
| Header values | Whitespace, repeated fields, parsing differences |
| Body | Raw bytes, content encoding, JSON reserialization |
| Message framing | Content-Length, Transfer-Encoding, HTTP/2 conversion |
| Retry | Gateway retry with same nonce to another verifier |
| Tenant target | Signed route tenant differs from actual business resource |

### 11.3. Duplicate Authentication Fields

~~~http
X-Key-Id: client-a-k3
x-key-id: client-b-k1
~~~

HTTP field names are **case-insensitive**. These are two occurrences of the same field. Reject ambiguity at trusted ingress. If a proxy has already merged or dropped occurrences, `HttpServletRequest.getHeaders()` at the backend **cannot recover the original raw request**. Therefore, Java parser unit tests do not replace raw HTTP tests at the gateway.

### 11.4. Do Not Use Self-Declared X-Forwarded-*

`X-Original-URI`, `X-Forwarded-Host`, and `X-Authenticated-Principal` can be forged by clients. Only use them if the gateway **strips/overwrites** client-supplied sources and forwards them across a protected trust boundary (mTLS, signed trusted context, or equivalent), with controls blocking direct backend access.

## 12. The Filter Must Be Independent from the Cryptographic Verification Service

A separation-of-responsibilities design:

~~~mermaid
flowchart TD
    A[HmacAuthenticationFilter] --> B[HmacHttpRequestAdapter]
    B --> C[Strict HTTP metadata and body replay]
    C --> D[HmacRequestVerificationService]
    D --> E[Canonicalizer V1]
    D --> F[Exact credential registry]
    D --> G[HmacSHA256 verifier]
    D --> H[Timestamp freshness checker]
    D --> I[Shared atomic nonce replay store]
    D --> J[Trusted principal / authorities]
    J --> K[Spring SecurityContext]
    K --> L[AuthorizationFilter and resource policy]
~~~

The **filter** knows about HTTP requests/responses, the filter chain, and Spring Security context. The **verifier service** knows the HMAC contract, key status, and replay. The **canonicalizer** is pure/independent of Servlet where possible. **Authorization** remains a separate step.

### 12.1. A Clean Service Interface

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.AuthenticationException;

public interface HmacHttpVerificationService {
    VerifiedSignedHttpRequest verify(HttpServletRequest request)
            throws AuthenticationException;
}
~~~

Result:

~~~java
import java.util.Collection;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.GrantedAuthority;

public record VerifiedSignedHttpRequest(
        HttpServletRequest downstreamRequest,
        HmacPrincipal principal,
        Collection<? extends GrantedAuthority> authorities) {}
~~~

And principal:

~~~java
public record HmacPrincipal(
        String principalId,
        String clientId,
        String credentialKeyId,
        String tenantId,
        String audience) {}
~~~

**Condition:** `downstreamRequest` must be **properly wrapped** so the handler re-reads the exact body bytes verified by the verifier. If no body is read, it can be the original request. `authorities` must come from trusted credential/policy, never directly from `X-Role`.

Do not allow external callers to invoke a method creating `VerifiedSignedHttpRequest` to bypass authentication; this is an illustrative interface/record for a **trusted internal code path**. In production, restrict who can instantiate the authenticated result via package boundaries, encapsulation, or the type system.

### 12.2. Do Not Wire Domain Services Directly into the Filter

Wrong dependencies:

~~~text
HmacAuthenticationFilter
  -> parse request JSON
  -> write order to database
  -> calculate HMAC
  -> create role from X-Role header
  -> update local nonce map
  -> call controller
~~~

Proper layering:

~~~text
Filter: endpoint/matcher, security context, authentication failure
HTTP adapter: strict signed metadata/body semantics
Verifier: key lookup, canonical request, MAC, freshness, nonce
Authorization: principal, tenant, action, resource
Business: order/payment, idempotency, transaction
~~~

Layer separation lets you unit-test the HMAC verifier without booting a Servlet container, and test filter ordering/body replay separately via MockMvc/integration tests.

## 13. Java 17: Thin OncePerRequestFilter Skeleton for HMAC

This is a **Spring Security Servlet** example using `jakarta.servlet` (Spring Boot 3 / Spring Security 6 style). It illustrates **when** a custom filter makes sense and which parts must be delegated. Services and beans must be supplied by the application; this is not a standalone runnable app.

### 13.1. Filter Owns HTTP/Security Context, Does Not Compute HMAC Directly

~~~java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private final HmacHttpVerificationService verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            HmacHttpVerificationService verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        final VerifiedSignedHttpRequest verified;

        // Only catch errors from the verification step here.
        // Downstream errors are handled by subsequent filters.
        try {
            verified = verifier.verify(request);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();

            // Never return key ID, secret, or expected MAC details.
            entryPoint.commence(
                    request, response,
                    new BadCredentialsException("Invalid HMAC request"));
            return;
        }

        if (verified == null
                || verified.downstreamRequest() == null
                || verified.principal() == null
                || verified.authorities() == null) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(
                    request, response,
                    new BadCredentialsException("Invalid HMAC request"));
            return;
        }

        // After MAC/key policy/freshness/replay success.
        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        verified.principal(),
                        null,
                        verified.authorities());

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            // Critical if verifier read the raw body:
            // use the request wrapper allowing downstream to re-read
            // the EXACT bytes verified by HMAC.
            chain.doFilter(verified.downstreamRequest(), response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

Notable properties:

- On the `/signed-api/**` chain, **requests missing HMAC must also fail**, rather than skipping to become anonymous and unexpectedly authorized by a loose rule.
- `verifier.verify` must actually verify credentials, canonical bytes, MAC, freshness, and nonce **before returning VerifiedSignedHttpRequest**.
- `Authentication` is built from a **trusted result**. Never use a token self-created by the caller.
- `finally` prevents context from lingering on the thread after the request; Spring Security also manages context lifecycle. Async flows require dedicated integration rather than treating one thread's clear as the complete solution.
- `AuthenticationEntryPoint` returns a generic public error. For registry/KMS/nonce store outages, the service can distinguish internal causes while still **never letting the request through**.
- The code **does not wrap `chain.doFilter` in a catch for AuthenticationException**, avoiding swallowing downstream auth errors and overriding subsequent filters' failure handling.

### 13.2. Do Not Arbitrarily Swallow All Exceptions

If the verifier hits an unexpected error (e.g., DB partition, illegal state, crypto provider issue), the request must **not proceed**. For example, catch `AuthenticationException` specifically and return a generic authentication failure; let other runtime errors propagate into a server error or be mapped by a policy-compliant security error handler, never **failing open**.

Wrong:

~~~java
try {
    verifyHmac(request);
} catch (Exception ignored) {
    // continue request to preserve availability
}
chain.doFilter(request, response); // Can admit unauthenticated requests!
~~~

A rigorous system should define internal outcomes `MALFORMED`, `UNKNOWN_KEY`, `BAD_MAC`, `STALE`, `REPLAY`, `LOOKUP_UNAVAILABLE`, `NONCE_STORE_UNAVAILABLE`. Public errors can stay generic to limit key enumeration.

### 13.3. EntryPoint and Filter Bean

A simple `AuthenticationEntryPoint` for an API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

@Bean
AuthenticationEntryPoint signedApiEntryPoint() {
    return new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);
}
~~~

An HMAC filter instance can be constructed with verifier/entry point via constructor injection. If it is a Spring bean, consider disabling auto servlet registration as in Section 8.4 to prevent two chains. Integration tests must confirm how many times the verifier is invoked per request.

### 13.4. When to Use Spring AuthenticationFilter Instead of This Skeleton?

If you do not need to forward a body wrapper, the converter can build a token safely, and the provider checks HMAC/replay, `AuthenticationFilter` generally requires less boilerplate and supports success/failure hooks and context lifecycle. This skeleton clarifies responsibilities, **not as a default recommendation to replace the framework**.

## 14. Verification Service Behind the Filter: A Strict Contract

A production `HmacHttpVerificationService` can be implemented in these steps:

~~~text
1. Check request is HMAC-required endpoint and size limits.
2. Reject ambiguous HTTP fields at trusted ingress.
3. Parse exactly one key ID, timestamp, nonce and signature.
4. Validate strict grammar/encoding and mandatory signed fields.
5. Read bounded raw body bytes; create replayable downstream request.
6. Build canonical bytes from received method/URI/headers/body.
7. Exact key ID lookup from trusted registry; no fallback.
8. Check key ACTIVE/RETIRING window, audience, algorithm and key status.
9. Compute expected HMAC using selected secret.
10. Strictly decode presented full-length tag; compare securely.
11. Validate signed timestamp against server clock.
12. Atomic claim nonce on shared replay authority, fail closed.
13. Create trusted principal and authorities from key record.
14. Return verified result and correctly wrapped request.
~~~

Depending on the threat model, key lookup/policy can happen before body buffering to mitigate DoS on unknown keys, provided it produces no side effects and does not misuse untrusted data. Never treat "keyId FOUND" as authentication success prior to MAC verification.

### 14.1. Strict Parser Does Not Trim/Normalize Key IDs

Example key ID grammar:

~~~text
[A-Za-z0-9_-]{1,64}
~~~

Wrong:
- Calling `trim()`/`toLowerCase()` before lookup when the protocol does not specify it.
- Percent-decoding `client%2Da` into an out-of-contract alias.
- Taking the first header if two `X-Key-Id` headers appear.
- Using a `LIKE` prefix query instead of an exact unique lookup.
- On an unknown key ID, trying a default secret or another client's secret.

### 14.2. Exact Header Occurrences in the Servlet Adapter

An illustrative helper:

~~~java
import java.util.Collections;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;

public final class SignedHeaderV1 {
    private SignedHeaderV1() {}

    public static String requireSingle(
            HttpServletRequest request, String headerName) {

        List<String> values = Collections.list(
                request.getHeaders(headerName));

        if (values.size() != 1 || values.get(0) == null
                || values.get(0).isEmpty()) {
            throw new BadCredentialsException(
                    "Invalid signed request");
        }

        return values.get(0);
    }
}
~~~

**Limitation:** The helper only sees occurrences that the Servlet container **still preserves**. If an upstream gateway already merged/dropped duplicates, only an ingress raw-HTTP policy can catch it. You must also validate syntax/length/CRLF and values containing commas if the protocol forbids combined fields, rather than treating `size==1` as sufficient security.

### 14.3. HMAC Primitive in Java 17

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256V1 {
    private HmacSha256V1() {}

    public static byte[] expected(
            byte[] trustedSecret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        if (trustedSecret == null || trustedSecret.length == 0
                || canonicalBytes == null) {
            throw new IllegalArgumentException("Invalid HMAC input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static boolean fullTagEquals(
            byte[] expected32, byte[] presented32) {
        return expected32 != null && expected32.length == 32
                && presented32 != null && presented32.length == 32
                && MessageDigest.isEqual(expected32, presented32);
    }
}
~~~

`MessageDigest.isEqual` is suitable for comparing full tag bytes instead of `String.equals` or prefix comparisons. However, it **does not make the entire key lookup/parser/cache constant-time**. Evaluate timing/enumeration under your threat model.

### 14.4. Base64URL Tags Must Be Strict

HMAC-SHA256 output is 32 bytes; Base64URL **without padding** has length 43 characters. A decoder should reject wrong length, padding, out-of-alphabet characters, non-canonical encodings, and tags shorter than 32 bytes.

~~~java
import java.util.Base64;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacTagCodecV1 {
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private HmacTagCodecV1() {}

    public static byte[] decode(String presented) {
        if (presented == null || !TAG.matcher(presented).matches()) {
            throw new BadCredentialsException("Invalid signature");
        }

        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(presented);
        } catch (IllegalArgumentException invalid) {
            throw new BadCredentialsException("Invalid signature");
        }

        if (tag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(tag).equals(presented)) {
            throw new BadCredentialsException("Invalid signature");
        }
        return tag;
    }
}
~~~

### 14.5. A Signature Does Not Replace Credential Lifecycle

When a secret is compromised, an attacker can sign new timestamps and nonces. Therefore `REVOKED` keys must be rejected **even when the tag is cryptographically valid**. `notBefore` is typically inclusive, `notAfter` exclusive; RETIRING keys may only verify within the policy-allowed overlap, with no fallback from a new key ID to an old secret.

### 14.6. Replay Gate

An illustrative key format:

~~~text
hmac-replay:v1:orders-api:partner-a-k3:0123456789abcdef0123456789abcdef
~~~

Claim via a shared atomic insert-if-absent operation, e.g., Redis `SET key value NX EX ttl` on primary. Never perform separate `GET` then `SET`. If the replay store is unavailable or the outcome is unknown, do not execute business logic. Redis primary atomicity **does not automatically guarantee durability across async replica failover**; test and choose an authority matching reliability requirements.

Timestamp and nonce are signed fields. With a max past age of 300 seconds, future skew of 30 seconds, and a 30-second margin, a conservative nonce retention bound is **360 seconds** from claim. Unique nonces prevent replay, but do not replace business-operation idempotency and do not stop an attacker with a stolen secret from signing new requests.

### 14.7. Prefer a Testable Verifier Service

The verifier service should not depend on a Servlet Filter to test HMAC known-answer vectors (RFC 4231), canonical request fixtures, key rotation matrices, timestamp edges, and atomic nonce semantics. Filter integration tests only need to prove the adapter calls the right service, handles context/failures, and forwards the body accurately.

## 15. JUnit 5: Testing Custom Filter Behavior

Filter tests differ from HMAC primitive tests: they must prove that **the verifier was called, bad requests are stopped before business logic, SecurityContext is set inside the chain, and context is cleared after the request**.

Examples use JUnit Jupiter, Spring Mock Servlet, and Mockito. Add appropriate dependencies/packages in a real project; this code supports STEP 4 practice and has not been compiled/run standalone.

### 15.1. Success: Principal Appears Inside the Chain

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

public final class HmacAuthenticationFilterTest {

    @AfterEach
    void clearContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void verifiedPrincipalAvailableOnlyInsideChain()
            throws Exception {
        var verifier = mock(HmacHttpVerificationService.class);
        var filter = new HmacAuthenticationFilter(
                verifier,
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED));

        var request = new MockHttpServletRequest(
                "POST", "/signed-api/orders");
        var response = new MockHttpServletResponse();

        var principal = new HmacPrincipal(
                "partner-a-service", "partner-A",
                "partner-a-k3", "tenant-A", "orders-api");

        when(verifier.verify(any(HttpServletRequest.class)))
                .thenReturn(new VerifiedSignedHttpRequest(
                        request, principal,
                        List.of(new SimpleGrantedAuthority(
                                "SCOPE_orders:create"))));

        var calls = new AtomicInteger();
        filter.doFilter(request, response, (req, res) -> {
            calls.incrementAndGet();

            var authentication = SecurityContextHolder
                    .getContext().getAuthentication();

            assertNotNull(authentication);
            assertTrue(authentication.isAuthenticated());
            assertEquals(principal, authentication.getPrincipal());
        });

        assertEquals(1, calls.get());
        verify(verifier, times(1)).verify(
                any(HttpServletRequest.class));

        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }
}
~~~

**Limitation:** A unit test only proves filter behavior for a single invocation. It does not prove the body wrapper works, the security chain matches the right endpoints, or the gateway does not rewrite URIs.

### 15.2. HMAC Failure: Business Must Not Be Called

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.concurrent.atomic.AtomicInteger;
import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

public final class HmacAuthenticationFailureTest {

    @Test
    void badSignatureDoesNotReachHandler() throws Exception {
        var verifier = mock(HmacHttpVerificationService.class);

        when(verifier.verify(any(HttpServletRequest.class)))
                .thenThrow(new BadCredentialsException("Internal bad MAC"));

        var filter = new HmacAuthenticationFilter(
                verifier,
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED));

        var request = new MockHttpServletRequest(
                "POST", "/signed-api/orders");
        var response = new MockHttpServletResponse();
        var handlerCalls = new AtomicInteger();

        filter.doFilter(request, response,
                (req, res) -> handlerCalls.incrementAndGet());

        assertEquals(0, handlerCalls.get());
        assertEquals(401, response.getStatus());
    }
}
~~~

The fake service here does not compute a MAC, so you still need **real** unit tests for the verifier, canonicalizer, registry, and replay store. A filter unit test only checks that if the verifier throws an error, the chain stops.

### 15.3. Other Filter Unit Test Cases

- `/signed-api/**` missing signed headers → fails, does not enter controller.
- Duplicate ID, invalid Base64URL, overly long timestamp → generic authentication failure.
- Registry unavailable or replay store UNKNOWN → fail closed.
- Successful request A followed by failed request B on the same thread → B does not inherit A's context.
- Downstream controller throws exception → context is cleared; filter does not misclassify controller error as bad MAC.
- Filter runs exactly once per request when configured inside Spring Security.
- Filter does not read the body of endpoints outside the HMAC chain.
- `VerifiedSignedHttpRequest` returns null/violates contract → fails, does not call handler.
- Trusted authorities come from registry, not from `X-Role`.

## 16. Integration Tests for the Real SecurityFilterChain

Beyond unit tests, use Spring Security Test, `MockMvc`, or a Servlet container to prove the **real security chain** is properly wired. Do not rely solely on `@WithMockUser`, as it can bypass the HMAC filter.

| Request | Expectation |
| --- | --- |
| POST `/signed-api/orders` without HMAC | 401, no business execution |
| POST malformed key ID | Rejected before lookup |
| POST wrong signature | Generic authentication failure |
| POST valid HMAC, fresh timestamp, new nonce | Authenticated; authorization still enforced |
| POST valid HMAC, wrong tenant | Authorization deny |
| POST valid HMAC, replayed nonce | Replay reject |
| POST Bearer-only on HMAC-required route | No bypass |
| GET `/oauth-api/me` valid Bearer | OAuth2 chain; HMAC not called |
| GET health endpoint | Follows dedicated health policy |
| POST empty body, max size, and max+1 | Correct digests/limits |
| Client A success followed by B failure on same thread | No context A leak |

### 16.1. Filter Ordering and Duplicate Registration

Test these cases:

1. A catch-all chain matches `/signed-api/**` ahead of the HMAC chain.
2. The filter is auto-registered in the Servlet container **and** added to the Spring Security chain.
3. The filter runs before security context lifecycle or after authorization.
4. Exceptions from an early filter are not handled properly by the failure handler.
5. The controller still runs on HMAC mismatch.
6. Another auth mechanism is used to bypass an HMAC-required endpoint.

Assert `verifierInvocationCount`, response status, and authenticated principal **inside the controller**, rather than mocking the whole security layer.

### 16.2. Body Replay Integration Test

~~~text
Client sends exact raw body bytes B.
Verifier computes SHA256(B) and matches HMAC.
Controller receives exact B.
Business handler executes once.
~~~

Test Unicode/whitespace JSON, empty body, max size/max+1, multipart/content encoding per contract, chunked transfer, and a pre-filter consuming the stream. Comparing only logical JSON objects does not prove raw bytes were preserved.

### 16.3. Gateway E2E Differs from MockMvc

`MockMvc` does not fully reproduce raw HTTP framing, duplicate fields merged by proxies, or HTTP/2 pseudo-headers. Send requests through a real ingress:

- Duplicate `Authorization`/`X-Key-Id` with differing cases are rejected.
- Host/authority and path prefix mappings align with the signing boundary.
- Body is not rewritten before verification outside the contract.
- Gateway retry with the same nonce N is not admitted twice across two pods.
- Backend cannot be bypassed by forging `X-Authenticated-Principal`.

## 17. Async/Error Dispatches and Retries

`OncePerRequestFilter` uses an already-filtered marker and dispatcher policy to prevent unintended repeated filtering; it does **not** guarantee exactly-once business execution across gateway retries.

### 17.1. Async Servlet

When the initial request thread and async dispatch differ:

- Evaluate `shouldNotFilterAsyncDispatch` and framework security context propagation.
- If verification runs again, the nonce may already be claimed and rejected as a replay.
- If it does not run again, pass the trusted principal safely to the async task.
- Long-running streams may require reauthorization if a tenant/key is revoked.
- Never retain mutable static/thread-local identity after the request.

The synchronous filter skeleton in Section 13 does not prove async support. **WebFlux** requires `SecurityWebFilterChain`/reactive `WebFilter`, not a Servlet `OncePerRequestFilter`.

### 17.2. Error Dispatch

Error handlers or `/error` may trigger another dispatcher. Re-verifying HMAC with the same nonce can mask the original error as a replay error. Test `DispatcherType.ERROR`, chain selection, and generic error responses.

### 17.3. A Gateway Retry Is a New Request

A gateway retry after timeout may hit a different verifier pod. If the first attempt claimed nonce N, retrying the exact same request must be rejected as a replay per contract. The client can sign a **new request with a fresh nonce**, keeping the operation ID and querying business status/idempotency store.

Never turn off replay protection to make retries automatically "pass."

### 17.4. Exactly-Once Business Semantics Is a Separate Responsibility

Two signed requests with different nonces but the same orderId can both pass HMAC/replay. The domain/database layer must enforce idempotency or unique operation constraints; queued workers processing after tenant revocation may need to revalidate policy before committing.

## 18. Multi-Client, Multi-Tenant, and Key Rotation

An HMAC endpoint may serve:

~~~text
Client A -> key A3 -> secret KA3 -> principal A -> tenant A
Client B -> key B1 -> secret KB1 -> principal B -> tenant B
~~~

If a request claims key A3 while the tag was produced with secret KB1, exact lookup of A3 must use KA3 and **reject**. Never try all secrets across tenants/clients until a tag matches.

### 18.1. Independent Revocation

~~~text
Credential A3: REVOKED
Credential B1: ACTIVE

A3 tag mathematically correct -> REJECT under key policy.
B1 tag valid + fresh nonce -> MAY AUTHENTICATE.
~~~

Distinct key IDs sharing identical secret bytes provide no cryptographic isolation. Each client/credential trust boundary needs an independent secret and corresponding permissions.

### 18.2. Tenant Revocation Despite Valid HMAC

~~~text
Credential A3: ACTIVE
HMAC(A3, request) = MATCH
Target tenant A: REVOKED
-> Authorization / tenant policy DENY.
~~~

The HMAC authentication filter may succeed, yet the request must not execute business logic. For queued workers, tenant policy may need rechecking before commit if required.

### 18.3. Rotation Overlap Is Not a Fallback

~~~text
A2 RETIRING until time T
A3 ACTIVE
~~~

When a request claims A2, use only secret A2 within the valid overlap. When claiming A3, use only secret A3. A mismatch never triggers "try A2" or "try newest key." For a compromised secret, emergency revocation may require immediate blocking instead of keeping the usual overlap.

### 18.4. Request-Scoped Identity

Do not use:

~~~java
static String currentClientId;
static String currentTenantId;
~~~

in applications serving concurrent requests. Use trusted per-request `SecurityContext`, cleanup, and framework context propagation. Reactive/async tasks need dedicated management so client B never reads principal A.

## 19. Failure Modes and Fail-Closed Behavior

| Failure | Safe Behavior |
| --- | --- |
| Missing HMAC on required route | Deny |
| Invalid header grammar/control bytes | Deny early |
| Duplicate Authorization/Key-ID | Deny ambiguity |
| Unknown key ID | Deny, no fallback |
| Registry timeout/partition | Fail closed |
| Secret manager unavailable | Fail closed |
| Credential revoked/expired/wrong audience | Deny even if MAC is valid |
| HMAC mismatch | Deny; do not try other secrets |
| Bad Base64URL or truncated tag | Deny |
| Timestamp stale/too far in future | Deny |
| Replayed nonce | Deny |
| Replay store UNKNOWN | Fail closed |
| Body too large | Reject before business logic |
| Body not replayed to controller | Never process as a verified payload |
| Tenant permission unavailable | Deny sensitive action |
| Downstream controller exception | Do not mask as bad MAC |
| Security context leaked | Fix lifecycle |
| Gateway signing path mismatch | Reject and fix signing boundary |
| Key cache stale ACTIVE after revoke | Enforce revocation guarantee |

### 19.1. Do Not Leak Expected Tag or Secret

Wrong:

~~~json
{
  "error": "MAC_MISMATCH",
  "keyId": "partner-a-k3",
  "expectedSignature": "...",
  "secretRef": "kms/internal/path"
}
~~~

Public errors should remain generic per API contract, while internal metrics/logs distinguish causes like `AUTH_KEY_UNKNOWN`, `AUTH_MAC_MISMATCH`, `AUTH_REPLAY`, `AUTH_STORE_UNAVAILABLE` with redacted fields.

### 19.2. Bad Signature vs. Dependency Outage

A bad tag is an authentication failure; a secret manager timeout is an infrastructure failure. Neither may invoke business logic, though HTTP status and retry behavior may differ per contract. Do not let gateways retry an outage endlessly and amplify load or create replay confusion.

### 19.3. Timing and Key Enumeration

An unknown key ID often rejects faster than a known key, potentially creating a key-existence timing oracle. `MessageDigest.isEqual` only helps compare tags; it does not make the entire key lookup/parser/cache constant-time. Apply error hygiene, pre-auth rate limits, key ID entropy, and monitoring per threat model.

### 19.4. Pre-Authentication DoS

Attackers may send huge bodies to force buffering, random IDs to trigger registry misses, malformed headers to burn parsing CPU, or floods against KMS/nonce store. Enforce ingress/body/header limits, bounded timeouts, bounded negative caches, coarse pre-auth rate limiting, and backpressure. Never use raw unknown key IDs as unbounded metric labels.

## 20. Observability, Auditing, and Incident Response

### 20.1. Internal Reason Codes

~~~text
HMAC_HEADER_INVALID
HMAC_KEY_ID_UNKNOWN
HMAC_CREDENTIAL_REVOKED
HMAC_ALGORITHM_NOT_ALLOWED
HMAC_CANONICALIZATION_REJECT
HMAC_BODY_TOO_LARGE
HMAC_TAG_MISMATCH
HMAC_TIMESTAMP_STALE
HMAC_NONCE_REPLAY
HMAC_NONCE_STORE_UNAVAILABLE
HMAC_REGISTRY_UNAVAILABLE
HMAC_AUTHENTICATION_ACCEPTED
AUTHZ_TENANT_DENIED
~~~

Never log **shared secrets, expected HMACs, raw Authorization headers, sensitive bodies, or full replayable signed requests**. Internal metadata may include correlation ID, trusted principal/tenant post-authentication, route/action, outcome, and latency, per retention/privacy policies.

### 20.2. Metrics Cardinality

Raw key IDs from unauthenticated callers can vary without bound. Metrics should aggregate by failure reason and use **trusted principal** on success; detailed identifiers belong only in access-controlled investigation logs if policy allows.

### 20.3. When a Secret Is Compromised

If a secret leaks, an attacker can forge new HMAC tags with fresh timestamps and nonces. The filter cannot distinguish a legitimate client from the attacker by tag alone. Procedure:

1. Revoke affected key IDs and verify all verifiers/gateways reject them within deadline.
2. Rotate to an independent secret, new key ID, and secure delivery.
3. Verify no caches/regions/direct backend routes still hold stale ACTIVE state.
4. Investigate accepted requests and business side effects during the exposure window.
5. Fix the leak vector in CI/logs/secret manager so it does not recur on the new key.
6. Never re-enable a compromised secret to fix downtime.
7. Maintain tenant/resource authorization and business idempotency.

### 20.4. Investigating an HMAC Bypass

When an unsigned request reaches a handler, inspect:

~~~text
Matched SecurityFilterChain and request matcher
Filter ordering and registration count
Header parser and gateway transform
Custom filter matcher and shouldNotFilter
Entry point/exception behavior
SecurityContext principal provenance
Authorization rule that allowed the action
Original path/body signing boundary
Direct backend / alternate ingress
~~~

A "filter ran" log from the Servlet container does not prove the request went through **the proper HMAC security chain**. It may have run before the chain without blocking, or another chain may have matched the route.

## 21. When Does a Custom Filter Make Things Worse?

A custom authentication filter is usually a poor choice if:

- Written solely to turn HTTP 401 into JSON.
- Reimplementing OAuth2/JWT flows where Spring Security already provides suitable support.
- Reading the request body without wrapping it for the controller.
- Using the authentication filter to solve tenant grants instead of authorization.
- Hardcoding secrets without key ID/rotation support.
- Trying multiple keys or canonicalizations until a tag matches.
- Creating an authenticated principal from unverified `X-Client-Id` or `X-Role`.
- Using a local nonce map across multiple pods.
- Handling retries by bypassing the nonce replay gate.
- Catching all exceptions and continuing business execution to "preserve availability."
- Registered twice in the container and Spring Security.
- Tested only with MockMvc and never across a real gateway/proxy.
- Using Servlet APIs inside a WebFlux/reactive application.
- Lacking an owner to maintain the code across framework/protocol upgrades.

### 21.1. Optimize for Requirements, Not Line Count

| Actual Requirement | Preferred Extension Point |
| --- | --- |
| New credential parsing | `AuthenticationConverter` |
| Custom key/secret verification | `AuthenticationProvider` or verifier service |
| Request matching for one mechanism | Security chain matcher, `AuthenticationFilter` |
| Tenant/resource authorization | `AuthorizationManager`, method/domain security |
| Custom 401/403 body | Entry point/failure handler/access denied handler |
| Request auditing | Appropriate observability/filter/interceptor |
| Stateless HTTP HMAC per-request body signing | Wrapper + framework mechanism or thin custom filter |
| Large streaming payload | Streaming contract/gateway design, not default in-memory filter |
| Reactive WebFlux | Reactive `SecurityWebFilterChain`/`WebFilter`, not Servlet filter |

### 21.2. Using a Custom Filter While Retaining Converter/Provider

You do not have to choose "purely built-in vs. write everything yourself." A specialized Servlet Filter can **only wrap the raw body / normalize trusted edge metadata**, while `AuthenticationFilter` and a provider verify the signed request. Or a custom HMAC filter can call `AuthenticationManager` and let the provider run the cryptography.

What matters is clearly defining **who owns credential parsing, crypto verification, nonce admission, SecurityContext, and authorization** so nothing runs twice, gets skipped, or alters trust assumptions.

## 22. Six Architectural Decision Scenarios

### Scenario A — REST API Already Using OAuth2 Bearer JWT

Requirement: Third parties access `GET /api/reports` using JWTs from a trusted issuer. Tokens carry scope/tenant claims verified by issuer, signature, expiry, and audience.

**Choice:** Use Spring Security OAuth2 Resource Server to validate scopes/audience and enforce tenant authorization. Do not write a new filter to parse `Authorization: Bearer ...` when the standard mechanism meets the requirement.

**Reason:** Avoids reimplementing key discovery/rotation, token validation, error handling, and SecurityContext lifecycle; reduces custom security code.

### Scenario B — Partner Webhook Signing Raw Body with HMAC

Requirement: Partners send `POST /webhooks/partner-a`, signing method, path, timestamp, nonce, and raw payload. The server must block replays, preserve the body unaltered for the webhook controller, and support key rotation.

**Choice:** An HMAC verification component at the security boundary makes sense. Start with `AuthenticationFilter` + converter/provider **if** body handling can be solved cleanly. If bounded body capture + downstream replay wrapping right at the Servlet edge is needed, use a **thin custom OncePerRequestFilter** and a separate verifier service.

**Test requirements:** Full tag, raw bytes, header duplicates, key rotation, timestamp/nonce, fail closed, proxy signing boundary, body replay, and downstream authorization.

### Scenario C — Valid HMAC Client Lacking Tenant B Access

Requirement: Request is validly signed under client A, but the path points to `/v1/tenants/tenant-B/orders`.

**Choice:** Authentication remains with the existing HMAC mechanism. Tenant access belongs to **authorization/domain policy**—no second authentication filter is needed. Deny if principal A lacks grants/object rights on tenant B.

**Reason:** A valid HMAC only proves ability to use key A. It does not prove tenant B granted access.

### Scenario D — Gateway-Terminated mTLS

Requirement: The gateway verifies the client certificate; the backend needs the trusted client identity.

**Choice:** Use mTLS/X.509 integration or a protected trusted gateway assertion, potentially with Spring Security's corresponding pre-auth mechanism. Never write a filter trusting any self-declared `X-Client-Cert` from the Internet.

**Conditions:** Gateway strips caller-supplied headers, authenticates the internal connection, blocks direct backend access, and supports certificate lifecycle/rotation.

### Scenario E — Only Per-Client Quotas Needed

Requirement: Each client has a different RPS limit.

**Choice:** Authentication establishes the trusted principal first, then the rate-limit/quota layer uses the principal or tenant policy. Do not create a new HMAC authentication filter just to count requests.

### Scenario F — Large Signed Payloads, Streaming Endpoint

Requirement: Large file uploads with HMAC integrity.

**Choice:** Design a streaming/gateway signing protocol and verify along the actual data flow. A custom filter buffering the entire body onto the heap before the controller is **not** the default solution.

## 23. Decision Matrix for Testing Whether a Custom Filter Is Needed

| Decision / Condition | Required Test or Evidence |
| --- | --- |
| Choosing JWT Bearer over custom | OAuth2 Resource Server verifies issuer/audience/expiry/scope |
| Choosing converter/provider over filter | Credential extraction, verification, errors, and context lifecycle work properly |
| Choosing OncePerRequestFilter | Genuine HTTP boundary need not cleanly solved by extension points |
| Choosing body wrapper | Verifier and controller read identical raw bytes; size limits enforced |
| Choosing dedicated security chain | HMAC-required routes cannot be bypassed via catch-all/Bearer |
| Filter ordering | Authentication occurs before authorization |
| Filter registration | One request never triggers verification twice |
| Unknown key | No fallback, generic reject |
| Key revoked | Valid MAC still rejected |
| Cross-client secret | Key A and secret B cannot impersonate A |
| Cross-tenant access | Valid HMAC A targeting unauthorized tenant B must be denied |
| Signed metadata | Key ID/timestamp/nonce are signed fields |
| Canonical method/path/query | Signed semantics match handler semantics |
| Header duplicates | Rejected at ingress even when HTTP header names differ in case |
| Body bytes | Never reserialize JSON and use a different digest |
| Body > limit | Rejected before large allocation/handler |
| Full HMAC tag | Strict Base64URL decode, 32-byte compare |
| Timestamp boundaries | Correct past age/future skew against server clock |
| Nonce store | Atomic admission across pods, sufficient TTL, fail closed |
| Gateway retries | Same nonce never double-admitted |
| Async/error dispatches | Never accidentally re-verify with same nonce or lose principal |
| Secret manager outage | Never use default or cached invalid secret |
| Stale cache after revoke | Never accept old key beyond revocation guarantee |
| Response errors | Never leak secret/expected tag/key state outside policy |
| Audit | Clear failure reason without storing replayable request |
| SecurityContext | Never leak principal across requests/threads |
| Authorization | Filter success never bypasses resource policy |
| WebFlux vs Servlet | Uses matching stack security integration |
| Streaming uploads | Dedicated architecture and acceptance criteria |

## 24. Hands-on Exercises

### Exercise 1 — Choosing the Extension Point

You have three APIs: (a) standard JWT Bearer, (b) HMAC signing the body under a custom contract, (c) valid Bearer token needing tenant permission checks. For each API, choose the suitable Spring Security mechanism and explain why a custom Servlet Filter is or is not needed.

### Exercise 2 — Using AuthenticationConverter/Provider Only

Write a converter that parses `keyId`, `timestamp`, `nonce`, and signature into an unauthenticated token. The provider calls a trusted HMAC verifier and returns an `Authentication` from the registry. Describe how to handle the raw body so the controller can still read the body after the converter finishes.

### Exercise 3 — Thin OncePerRequestFilter

Use the `HmacAuthenticationFilter` skeleton. Write a fake `HmacHttpVerificationService`. Assert that the filter sets the principal inside the chain, stops the chain when the verifier throws `BadCredentialsException`, and clears `SecurityContext` after the request.

### Exercise 4 — Preserving the Body

Create a POST with raw bytes `B`. The verifier computes the exact digest `SHA256(B)`; the controller must receive exact `B`. Test empty body, Unicode, JSON whitespace, max size/max+1, and a body already consumed by a pre-filter.

### Exercise 5 — Header Ambiguity

Send two `X-Key-Id` fields with different casing through a real gateway. Assert that ingress rejects before the backend picks a key. Test `Authorization` duplicates and `Content-Length`/`Transfer-Encoding` ambiguity if the environment supports raw requests.

### Exercise 6 — Cross-Client Secret

Register key A3/secret KA3 and B1/secret KB1. Send a request claiming A3 but HMAC-signed with KB1; the system must reject without trying KB1. Change A3 to REVOKED and send a valid tag under KA3; still reject.

### Exercise 7 — Timestamp/Nonce

Use `Clock.fixed` to test stale/future timestamps and duplicate nonces. Fire 50 concurrent requests with the same nonce across at least two verifier pods and one shared replay store. Verify at-most-one admission per the guarantee.

### Exercise 8 — Registry/Replay Outage

Simulate registry timeout or replay store UNKNOWN. Verify no authenticated principal is created, the controller is not called, and no side effects are written. Log a redacted reason code, and ensure the response contains no secret/expected tag.

### Exercise 9 — Filter Ordering

Create two `SecurityFilterChain`s: an HMAC chain on `/signed-api/**` and a Bearer chain on another route. Write tests proving the HMAC endpoint is not matched by a catch-all chain, the filter does not run twice, and Bearer-only requests cannot bypass HMAC.

### Exercise 10 — Proxy Rewrite

The client signs `/public/v1/orders` while the backend receives `/v1/orders`. Choose a signing boundary and test end-to-end through the gateway. Never try multiple path variants until one tag matches.

### Exercise 11 — Authorization After Authentication

Client A signs a valid request accessing tenant B's resource. The HMAC filter may establish principal A; authorization must deny B. Repeat with a trusted delegated grant to B to illustrate the separate policy layer.

### Exercise 12 — Async/Error Dispatches

Use Servlet async or streaming responses. Verify the filter does not claim the nonce twice on error/async dispatches, context propagates safely, and authorization is re-checked per tenant revocation policy.

### Exercise 13 — Code Review

Review a filter containing these bugs: unbounded `readAllBytes()`, parser using `getHeader` ignoring duplicates, default secret, `String.equals` for tags, local `HashSet` for nonces, catching `Exception` then calling `chain.doFilter`. List every threat and propose the proper extension point/service.

### Exercise 14 — Risk-Based Test Suite Design

Categorize tests into: pure crypto/canonical fixtures, verifier + fake stores, filter unit tests, MVC/security chain integration, gateway HTTP integration, multi-node failover, and incident rotation/revocation. Define at least one invariant per layer.

## 25. Checklist Before Choosing a Custom Authentication Filter

### 25.1. Architectural Decisions

- [ ] Clearly separated **authentication** from authorization, input validation, and auditing.
- [ ] Evaluated built-in Spring Security mechanisms (OAuth2/JWT, Basic, form login, X.509/mTLS).
- [ ] Evaluated `AuthenticationFilter` + `AuthenticationConverter` + `AuthenticationProvider`.
- [ ] Confirmed a specific **HTTP boundary** requirement (body/canonical URI/header parser/gateway) that simpler extension points cannot satisfy cleanly.
- [ ] If only a custom 401 response is needed, chose EntryPoint/FailureHandler instead of writing a full filter.
- [ ] If only tenant/resource permissions are needed, used authorization policy/domain service.
- [ ] If using WebFlux, chose a reactive filter chain instead of Servlet `OncePerRequestFilter`.
- [ ] Documented the signing boundary, trust boundaries, and proxy/gateway assumptions.
- [ ] Assigned owners for key registry, HMAC verifier, replay store, and incident response.
- [ ] Defined a test plan and maintainer for Spring Security version upgrades.

### 25.2. Spring Security Integration

- [ ] HMAC-required endpoints match the intended `SecurityFilterChain`.
- [ ] No catch-all chain bypasses the required HMAC chain.
- [ ] Authentication runs before authorization.
- [ ] Filter is not double auto-registered in the container and security chain.
- [ ] Filter runs exactly once per intended Servlet dispatch policy.
- [ ] Failure stops the filter chain and never forwards to the controller.
- [ ] Only a trusted authentication result creates `SecurityContext`.
- [ ] `SecurityContext` is cleaned up and never leaks across requests/threads.
- [ ] Exceptions in early filters are handled by an appropriate EntryPoint/FailureHandler.
- [ ] Downstream exceptions are not masked by the custom auth filter as "bad MAC."
- [ ] Stateless/session persistence policy is appropriate; HMAC identity is not accidentally saved to session contrary to design.
- [ ] CSRF policy is evaluated under the browser/cookie threat model, not disabled out of habit.
- [ ] Async/error dispatches and reactive/Servlet stacks honor their contracts.

### 25.3. HTTP/HMAC Protocol

- [ ] Exact key ID from request is strictly parsed, without out-of-contract trimming/lowercasing/aliasing.
- [ ] Duplicate `Authorization`/`X-Key-Id`/mandatory signed headers are rejected at trusted ingress.
- [ ] Canonical request version, LF/UTF-8, and method/path/query/header/body rules are explicit.
- [ ] Key ID, timestamp, nonce, and relevant audience/headers are signed.
- [ ] Server computes body digest from raw body bytes and verifier/body handler see identical bytes.
- [ ] Body buffering is bounded and replay wrapper works properly; large streams have a dedicated design.
- [ ] Proxy/gateway does not alter signed semantics outside the contract.
- [ ] Key registry uses exact match: one ID → one record/secret/version; no fallback.
- [ ] Algorithm and audience are server-side policy, not arbitrarily chosen from caller headers.
- [ ] Credential ACTIVE/RETIRING/REVOKED/expired states are properly enforced.
- [ ] Full 32-byte HMAC-SHA256 tag is strictly decoded and compared with an appropriate primitive.
- [ ] Timestamp freshness uses server clock with explicit past age/future skew bounds.
- [ ] Nonce replay claim is atomic on a shared authority with TTL covering the window.
- [ ] Replay store uncertainty, secret manager timeout, and registry outage all fail closed.
- [ ] Valid HMAC does not bypass tenant/resource authorization or business idempotency.

### 25.4. Testing, Observability, and Operations

- [ ] HMAC known-answer test vectors (e.g., RFC 4231) exist independently of production code.
- [ ] Golden canonical request bytes fixtures exist, including Unicode/URI/header/body cases.
- [ ] Unit tests cover converter, provider/verifier, and filter failure/success paths.
- [ ] Spring Security chain integration tests exist, not just `@WithMockUser`.
- [ ] Raw HTTP gateway tests cover duplicate fields, rewrites, and request smuggling ambiguity.
- [ ] Body replay tests cover raw bytes, empty/max/max+1, and streaming policy.
- [ ] Cross-client, tenant denial, key rotation/revocation, and clock/nonce tests exist.
- [ ] Concurrency/failover tests cover the shared replay authority and credential state cache.
- [ ] Tests cover async/error dispatches, multiple filter registrations, and unexpected errors.
- [ ] Public errors do not leak secrets, expected HMACs, key status, or full replayable requests.
- [ ] Logs/metrics do not accept unbounded raw key IDs as labels.
- [ ] Incident runbook covers emergency revocation, secret rotation, and checking all verifier paths.

## 26. Self-Check Questions

1. **What is a custom filter?** An application-implemented filter handling HTTP logic in the Servlet/Spring Security chain, typically for a non-default authentication mechanism.
2. **Does every API with custom business policy need a custom authentication filter?** No; many policies belong in authorization or domain services.
3. **If using standard Bearer JWT, what should be preferred?** Spring Security OAuth2 Resource Server instead of parsing JWTs in a new filter.
4. **If you only need to extract credentials from a custom header?** Consider `AuthenticationConverter` and a provider with `AuthenticationFilter`.
5. **If you only want to customize the 401 response?** `AuthenticationEntryPoint` or a failure handler.
6. **When is `OncePerRequestFilter` appropriate?** When there is a real HTTP boundary concern such as body replay or strict signed request handling not cleanly solved by extension points.
7. **Why must HMAC be verified before the controller?** Method/URI/headers/body must be verified before business logic relies on them or produces side effects.
8. **Can the controller re-read the body after a filter consumes the stream?** Not automatically; a body-replay wrapper or different architecture is required.
9. **Does `ContentCachingRequestWrapper` rewind the body automatically?** Not by default; it caches as the body is read and does not actively replay.
10. **Should you read all body bytes unboundedly?** No; enforce memory/size limits and use a streaming design for large uploads.
11. **Is Key ID already a principal?** No; it is only an untrusted selector for registry lookup.
12. **Does a valid HMAC grant access to every tenant?** No; authorization checks tenant/resource/action separately.
13. **Why must the key ID be signed?** To bind the credential selector into the canonical request and reduce identity confusion.
14. **On signature mismatch, should you try another secret?** No; an exact ID selects a single secret/version.
15. **Does a fresh nonce replace HMAC verification?** No, nonce is only a replay gate after MAC verification.
16. **Does nonce/timestamp block an attacker with a compromised secret from signing new requests?** No; you must revoke/rotate the credential and investigate.
17. **What should HMAC comparison use?** Strict full-tag decoding and a primitive like `MessageDigest.isEqual`.
18. **Does `MessageDigest.isEqual` make the entire verifier constant-time?** No; lookup/parser/error timing can still vary.
19. **Why not trust `X-Forwarded-Host` from the Internet?** It can be forged by the caller; only trusted gateway context across an integrity-protected boundary suffices.
20. **How do case-insensitive Servlet header names affect verification?** `X-Key-Id` and `x-key-id` are duplicate field names and ambiguity must be rejected.
21. **Why can a filter run twice?** Container registration and Spring Security chain registration coexist, or dispatch policy is unclear.
22. **Does `OncePerRequestFilter` guarantee exactly-once business execution?** No, retries, async dispatches, and new operations with different nonces still occur.
23. **What if an HMAC filter throws `AuthenticationException` before `ExceptionTranslationFilter`?** Handle failure at the right position rather than assuming a downstream filter will catch it.
24. **Should you catch `Exception` and continue the chain for availability?** No; that is failing open.
25. **Does WebFlux use Servlet `OncePerRequestFilter`?** No; it uses reactive security/`WebFilter`.
26. **Why is `@WithMockUser` insufficient?** It can bypass actual HMAC parsing/verification.
27. **Does `MockMvc` prove gateway rewrite or HTTP/2 semantics?** Not yet; end-to-end tests through the real ingress are needed.
28. **Is a pod-local nonce store sufficient?** Not if requests can reach multiple pods.
29. **Should the HMAC filter decide business idempotency?** No; the business layer handles operation IDs and durable transactions.
30. **What characterizes a trustworthy filter?** A thin HTTP adapter, explicit signing contract, testable verifier/services, proper context lifecycle, fail-closed behavior, separate authorization, and thorough boundary integration tests.

## 27. References and Further Reading

- **Spring Security Reference — Servlet Architecture and SecurityFilterChain.** How security filters are organized and matched against requests.
- **Spring Security Reference — Authentication Architecture.** `Authentication`, `AuthenticationManager`, `AuthenticationProvider`, and `SecurityContextHolder`.
- **Spring Security API — AuthenticationFilter, AuthenticationConverter, AuthenticationEntryPoint.** Framework extension points to consider before writing a custom filter.
- **Spring Framework API — OncePerRequestFilter and ContentCachingRequestWrapper.** Servlet dispatch semantics and limitations of request body caching.
- **Spring Security Reference — OAuth2 Resource Server and Servlet Authorization.** Built-in alternatives to custom authentication filters.
- **Spring Security Test / MockMvc Integration.** Testing security chains and authentication/authorization flows.
- **Java SE 17 — javax.crypto.Mac, SecretKeySpec, MessageDigest.isEqual, Clock, SecureRandom.** Java crypto and time primitives for HMAC.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Symmetric MAC construction.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Implementation-independent known-answer tests.
- **RFC 9110 — HTTP Semantics; RFC 9112 — HTTP/1.1; RFC 9113 — HTTP/2.** HTTP fields, framing, and gateway semantics.
- **RFC 3986 — URI Generic Syntax.** Path/query encoding and canonicalization design.
- **OWASP API Security, Authentication, and Secrets Management guidance.** Endpoint protection, credential lifecycle, least privilege, and logging.

## 28. Decision Summary

Choose a custom filter **only when** the application has a genuine requirement at the HTTP security boundary that built-in mechanisms and extension points do not address cleanly enough. For HMAC request authentication, needing to verify **canonical method/URI/headers/raw body** ahead of the controller and enforce **replay/key lifecycle** is a valid reason to place authentication in the security filter chain. Even then, the right extension point may be **AuthenticationFilter + converter/provider** paired with a body wrapper; you do not always need to write `OncePerRequestFilter` yourself.

If a custom filter is ultimately needed, keep it **thin**: identify endpoints, invoke the trusted verifier, populate SecurityContext after authentication, and halt the chain on failure. Independent layers handle canonicalization, HMAC, registry, freshness, nonces, and key rotation; authorization, tenant isolation, and business idempotency live in the policy and domain layers. Only once raw body handling, gateway rewrites, filter ordering, context cleanup, cross-client/tenant isolation, and failure modes are thoroughly tested does the filter genuinely strengthen protection instead of becoming a new weak link in HTTP request signing.
