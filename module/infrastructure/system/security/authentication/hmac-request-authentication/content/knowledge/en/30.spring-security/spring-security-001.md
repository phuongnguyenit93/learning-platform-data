# HMAC in Spring Security: Integrating Signature-Based HTTP Request Authentication

## 1. Problem Statement and Goals

Suppose a Spring Boot service provides an order-creation API:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: kid_<opaque-id>
X-Signature-Version: hmac-spring-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: <random-nonce>
X-Signature: <HMAC-SHA256-hex>

{"orderId":"O-42","amount":90000}
```

A client provisioned with a **Key ID** and **shared secret** signs request components under a canonicalization contract. The server uses the Key ID to look up the exact credential record, recomputes the HMAC over the canonical bytes, compares the signature, and validates the timestamp/nonce to block replay. When all verification checks pass, the application must place the **verified principal** into the **Spring Security Context** so authorization rules like `hasAuthority(...)` operate normally.

If a developer only compares MACs and calls the controller directly, it becomes easy to overlook revoked credentials, resource-level permissions, replay state, or other filters. Conversely, if Spring Security is used properly while the HTTP request is read or canonicalized incorrectly, signatures can diverge between client and gateway, or backend components can process a body different from the signed body.

The lesson **HMAC in Spring Security** belongs to the **Spring Security** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module aims to **design HTTP request authentication with HMAC using a shared secret** and a canonical request comprising HTTP method, URI, signed headers, or body per a signing contract; practice signature verification, timestamp/nonce anti-replay, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

This document uses **Java 17+, Spring Boot 3.x, Spring Security 6.x, and the Servlet stack** (`jakarta.servlet`) as its illustrative scope. Spring Security classes and APIs are presented in the **component-based `SecurityFilterChain`** style rather than `WebSecurityConfigurerAdapter`. Specific dependency versions are managed by Spring Boot dependency management and the project; the examples do not claim compatibility with every Spring version or every proxy configuration.

After this lesson, the reader should be able to:

1. Understand that HMAC belongs to **authentication**, while Spring Security authorization handles access permissions afterward.
2. Determine filter ordering, `OncePerRequestFilter` placement, how `Authentication` is placed into `SecurityContextHolder`, and how 401/403 responses are returned.
3. Define a **byte-for-byte** canonical request between signer and verifier, including signed Key ID, version, timestamp, nonce, body digest, and trusted audience.
4. Safely read the body once while keeping verified bytes readable by controllers; avoid **request smuggling**, duplicate headers, body mutation, and DoS risks from unbounded caching.
5. Separate `CredentialRegistry`, `HmacVerifier`, `ReplayStore`, `AuthenticationEntryPoint`, and `SecurityFilterChain` for independent testing.
6. Test active/revoked/rotated credentials, replay, proxy/gateway normalization, double filter registration, session/state, and authorization.

## 2. Where Does HMAC Stand in Spring Security?

Spring Security Servlet uses a chain of servlet filters. A custom filter can turn a request into an **authenticated `Authentication` object** when the HMAC is valid; the rest of Spring Security enforces authorization and security context lifecycle.

```mermaid
flowchart TD
    A["HTTP ingress / reverse proxy"] --> B["Pre-auth size and abuse controls"]
    B --> C["Spring Security FilterChainProxy"]
    C --> D["HmacAuthenticationFilter"]
    D --> E{"Credential, MAC, timestamp, nonce OK?"}
    E -->|No| F["AuthenticationEntryPoint: 401 / error policy"]
    E -->|Yes| G["SecurityContextHolder: authenticated principal"]
    G --> H["AuthorizationFilter / hasAuthority"]
    H --> I{"Sufficient permissions?"}
    I -->|No| J["AccessDeniedHandler: 403"]
    I -->|Yes| K["Controller / service: business idempotency"]
```

Key points to keep clear:

| Component | Role |
| --- | --- |
| **`FilterChainProxy` / `SecurityFilterChain`** | Defines the security filters applied to protected routes. |
| **`OncePerRequestFilter`** | Integration point that reads the signed request, invokes the verifier, and sets the authenticated principal. |
| **`CredentialRegistry`** | Resolves Key ID, secret handle, principal, role/scope, key state, validity period, and server-managed audience. |
| **`HmacVerifier`** | Validates canonicalization, HMAC, timestamp, and nonce per the signature profile. |
| **`Authentication`** | Object representing the **authenticated** principal/authorities, containing no raw secret. |
| **`SecurityContextHolder`** | Holds the `SecurityContext` for the active request; must have proper lifecycle and cleanup. |
| **`AuthorizationFilter`** | Evaluates rules such as `hasAuthority("orders:write")` based on the verified principal. |
| **`AuthenticationEntryPoint`** | Generates responses on authentication failure, typically 401 per the API contract. |
| **`AccessDeniedHandler`** | Responds when an authenticated principal lacks permission, typically 403. |
| **`ReplayStore`** | Atomically claims nonces with a TTL over the appropriate scope; **not** a session store or rate limiter. |

### Authentication Differs from Authorization

Suppose Client A knows secret K1 and validly signs `POST /api/orders`. After verification, the HMAC filter may create principal `merchant-a` with authority `orders:write`. However, the controller/service must still verify that the order request **belongs to `merchant-a`**, satisfies quotas, and meets business rules. A valid HMAC signature **does not automatically grant permission to read all orders**.

A client can be **authenticated yet lack `orders:write`**: Spring Security returns 403 per configuration. A client sending a bad MAC **must never be marked authenticated** and then given 403; it must fail at authentication.

## 3. Design Decisions Before Writing the Filter

### 3.1 Choose the Right Scope: Servlet or WebFlux?

This lesson uses **Spring MVC/Servlet** with `HttpServletRequest`, `OncePerRequestFilter`, `HttpSecurity`, and `SecurityFilterChain`.

If using **Spring WebFlux**, the stack differs: `ServerWebExchange`, reactive `DataBuffer` bodies, `WebFilter` / `SecurityWebFilterChain`, and reactive security context. Do not port `OncePerRequestFilter` code directly to WebFlux, especially because the body is a different streaming model with backpressure.

### 3.2 Define a Versioned Signature Profile

In this document, the illustrative name is `hmac-spring-v1`. It is **not a built-in Spring Security standard**: client and server must agree on the exact same contract. Never turn the label `HMAC` into an assumed "standard" canonicalization method without publishing the spec.

Profile V1 has intentionally simple boundaries so every byte is visible to learners:

- **Method:** `POST` only.
- **Path:** `/api/orders` only; **no query strings supported** in the demo.
- **Audience:** `https://api.example.test` from **trusted service configuration**, never trusting `Host` or `X-Forwarded-Host` declared by an Internet caller.
- **Content-Type:** exact `application/json`; variants with charsets or internal whitespace are rejected in the demo unless versioned.
- **Headers that must be signed:** `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`.
- **Signature carrier:** `X-Signature` as **64 lowercase hex digits**; the signature itself is never nested inside the canonical request.
- **Key ID:** `kid_` + unpadded Base64URL of 16 opaque random bytes, totaling 26 ASCII chars.
- **Timestamp:** UTC format `YYYY-MM-DDTHH:mm:ssZ`, second precision. Accepted when `serverNow - 300s <= timestamp <= serverNow + 30s`.
- **Nonce:** unpadded Base64URL of **24 CSPRNG bytes** (32 chars); fresh per request attempt.
- **Body:** SHA-256 of **exact raw bytes**, up to 1 MiB, no `Content-Encoding`/compression supported in the demo.
- **Canonical framing:** lines joined by LF `0A`, UTF-8 encoded, **no trailing LF**. Signed header names are lowercase.
- **MAC:** `HmacSHA256` over canonical bytes with the provisioned shared secret, yielding **32 bytes**.

### 3.3 Canonical Request V1

Logical example of the signed message:

```text
HMAC-SPRING-V1
POST
https://api.example.test
/api/orders
content-type:application/json
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-spring-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(bodyBytes))>
```

**The last line is only a placeholder** and must be replaced with the exact 64 hex chars of the real body's SHA-256. Do not include `<` or `>`. `kid_A...` and the all-A nonce are illustrative notation only; they have **no cryptographic entropy** for provisioning.

```text
bodyDigest     = SHA-256(bodyBytes)
canonicalBytes = UTF8(canonical lines with lowercaseHex(bodyDigest))
signature      = lowercaseHex(HMAC-SHA256(secretForExactKeyId, canonicalBytes))
```

The server **never receives the secret from the client**. `X-Key-Id` is a public lookup identifier, yet it is a **signed field** binding the signature to the exact credential. Signature version is determined by the server's allowlist and credential policy; never let clients pick a weaker algorithm such as `HmacSHA1` via an arbitrary header.

### 3.4 Principles Regarding Bytes and Proxies

In Servlets, `request.getRequestURI()`, `getQueryString()`, `getInputStream()`, and `getHeader(...)` represent **the request after passing through the container/gateway**, not necessarily the exact HTTP wire bytes sent by the client. A proxy can rewrite paths, reorder queries, decompress bodies, or coalesce duplicate headers.

For profile V1 accepting only `/api/orders` with no query, `getRequestURI()` may be used once **the ingress contract is confirmed not to rewrite this path**; if a deployment has a context path, rewrites, or different URL encoding, update the design/adapter before use. Never call `URLDecoder`, lowercase an opaque Key ID, or parse and re-serialize JSON to compute the MAC.

Always **block duplicate signed fields at the gateway while raw HTTP field lines are still visible**, because `HttpServletRequest.getHeaders(name)` may already receive a proxy/framework-transformed representation. The demo checks `getHeaders` for duplicates, yet **the Servlet API alone cannot prove two field lines were not merged upstream**. That security boundary must be tested across the proxy.

## 4. Components to Separate from the Spring Security Filter

A testable design establishes clean boundaries:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Trusted gateway
    participant F as HMAC OncePerRequestFilter
    participant R as Credential registry / secret manager
    participant N as Shared nonce store
    participant S as Spring Security authorization
    participant B as Controller / business

    C->>G: Method, URI, signed fields, body, MAC
    G->>F: Preserved request snapshot, bounded body
    F->>F: Parse strict headers and canonical bytes
    F->>R: Exact Key ID lookup
    R-->>F: Credential, secret handle, principal, scopes, state
    F->>F: Check key policy and HMAC bytes
    F->>F: Validate signed timestamp
    F->>N: Atomic claim(credentialId, nonce, TTL)
    N-->>F: Claimed / duplicate / failure
    F->>S: Set authenticated principal in SecurityContext
    S->>S: Authorization based on trusted authorities
    S->>B: Authorized request with same verified body
    B->>B: Resource authorization + idempotency + commit
```

### 4.1 Credential Registry

The registry is the **server-side authoritative source** mapping an exact Key ID to credential metadata:

```text
keyId             = "kid_<opaque>"
immutableCredId   = "cred-42"
clientId          = "integration-a"
principalId       = "merchant-a"
secretRef         = "vault://payments/cred-42"
lifecycleState    = ACTIVE | SUSPENDED | REVOKED
notBefore         = ...
expiresAt         = ...
allowedAudience   = "https://api.example.test"
allowedOperations = ["POST /api/orders"]
allowedVersions   = ["hmac-spring-v1"]
authorities       = ["orders:write"]
```

HMAC requires **the real secret bytes** or a properly provisioned HMAC operation in KMS/HSM; Key ID is a **public index**, never the secret. In production, secret managers / KMS / HSM vary in how they export or compute HMAC; never assume every symmetric key can be exported to clients. A credential can be `SUSPENDED`/`REVOKED` even while its secret still resides in the vault.

**Never derive a raw secret from `X-Key-Id`**, never read a vault path supplied by the HTTP client, and never fall back to a default secret on lookup miss or MAC mismatch. With multiple clients, use Key ID to select **one** credential record and verify; never scan all secrets until a MAC matches.

### 4.2 HTTP-Framework-Independent HMAC Verifier

Keep crypto and policy logic as decoupled from Spring as possible. A service can accept an immutable `SignedRequest` containing method, canonical target, audience, signed fields, and `byte[]` body, returning a `VerifiedPrincipal` or error code. This lets the same golden fixtures test the Java signer, non-Java client SDKs, and the Spring adapter.

In the example below, the verifier accepts `HttpServletRequest` wrapped by a bounded-body wrapper to demonstrate direct integration. Larger products can extract a separate canonicalizer/service interface.

### 4.3 Nonce Store and Failure Behavior

Nonces prevent **replay of an already valid request**, not business idempotency:

```text
replay:v1:<immutable-credential-id>:<nonce>
```

Once a request passes HMAC and timestamp checks, the server must **atomically claim the nonce** using an operation equivalent to `SET NX EX` on a store shared across the verifier scope. If the nonce already exists, reject. If the store times out, returns an uncertain outcome, or cannot guarantee TTL, **fail closed** for sensitive requests.

With `MAX_AGE=300s` and `FUTURE_SKEW=30s`, the illustrative `360s` TTL covers the maximum window from receipt plus a 30s margin. Never allow premature eviction before TTL expiry to turn a replay into a "fresh" request. Across multiple JVMs/regions, a per-node `ConcurrentHashMap` **does not prevent global replay**.

### 4.4 Do Not Confuse Replay with Payment Retries

If a client times out after sending `POST /api/orders`, it must generate a **new nonce, new timestamp, and new HMAC** for the retry. A business **`Idempotency-Key`** can stay constant for the logical order to avoid creating two orders. The profile code below focuses on HMAC and therefore does not mandate `Idempotency-Key` in canonical V1; if included for business protection, **place it inside a new/published signed canonical contract**, rather than silently trusting an unsigned header to distinguish operations.

## 5. Dependencies and Spring Security Configuration Skeleton

Example Spring Boot 3 dependencies using Spring Security Servlet and Spring MVC, **without pinning versions outside Boot dependency management**:

```xml
<!-- pom.xml: illustrative dependencies section -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Do not add any external HMAC dependency just for `HmacSHA256`: **JCA/JCE in the JDK** already provides `javax.crypto.Mac` and `SecretKeySpec`. What needs to be implemented is **the HTTP protocol and Spring Security integration**, not custom cryptographic primitives.

### Stateless Filter Chain

For a **fully stateless machine-to-machine API that does not rely on browser cookies for authentication**, you can configure:

```java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        HmacVerifier verifier,
        AuthenticationEntryPoint entryPoint) throws Exception {
    HmacAuthenticationFilter hmacFilter =
            new HmacAuthenticationFilter(verifier, entryPoint);

    return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .exceptionHandling(ex -> ex
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler((request, response, error) ->
                            response.sendError(
                                    HttpServletResponse.SC_FORBIDDEN)))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("orders:write")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    hmacFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

In this example, `HmacVerifier`, `HmacAuthenticationFilter`, and `entryPoint` are application-defined. This snippet illustrates only **filter placement and authorization rules**; the class implementations appear in the next section.

**Never disable CSRF by habit across every website.** CSRF matters for browser cookie-based authentication and stateful flows; disable it only when this chain is genuinely an appropriately designed stateless HMAC API. Also, `securityMatcher("/api/**")` scopes the chain only to those URLs; the rest of the application must have **separate chains/rules** so routes are not inadvertently left unprotected.

### Why Use `addFilterBefore`?

HMAC authentication must run early enough for an `Authentication` to exist **before `AuthorizationFilter` evaluates permissions**. Placing the filter before `UsernamePasswordAuthenticationFilter` is a common position in sample Servlet security chains; exact ordering must be checked when the application also uses bearer tokens, API keys, mTLS, exception handling, or multiple `SecurityFilterChain`s.

**Subtle note:** `ExceptionTranslationFilter` sits at a specific point in the chain and **does not automatically catch every exception thrown by a custom filter placed ahead of it**. Therefore, with an early HMAC filter, **handle authentication errors inside the filter** via `AuthenticationEntryPoint` or designed response mapping; never assume throwing `BadCredentialsException` automatically turns into 401 in every setup.

### Avoiding Double Filter Execution

If you register `HmacAuthenticationFilter` as a Spring `@Component`/`@Bean` servlet `Filter` **and** add that instance to the Spring Security chain, Spring Boot can **auto-register the filter at the servlet container level** outside the security chain, causing it to run out of order or twice.

In this sample, instantiate `new HmacAuthenticationFilter(...)` **directly inside the `SecurityFilterChain` configuration** and **do not** register it as a standalone servlet filter. If a Filter bean is mandatory for injection, disable servlet auto-registration using `FilterRegistrationBean` with `setEnabled(false)` and register it only inside the security chain. Test actual filter ordering using DEBUG logs/test requests; `OncePerRequestFilter` **does not cure double registration across two distinct filter chains**.

## 6. Java 17 and Spring Security 6 Example: Core Code

To keep components consistent, this section presents **a single illustrative file** `HmacApiSecurityConfig.java` in package `example.hmac`, using nested types to simplify project layout. The in-memory interfaces/stores are strictly illustrative; real deployments must swap in a production credential registry/vault and distributed nonce store.

**Code preconditions:** the app runs Servlet/Spring MVC at an **empty context path**, without Servlet async I/O on this route, with a proxy preserving `POST /api/orders` and rejecting duplicate raw headers prior to coalescing. Queries and content encoding are unsupported in this profile. This listing provides only the **authentication filter and security configuration**, not full order-processing logic.

### 6.1 Imports, Types, and Credential Registry

```java
package example.hmac;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.filter.OncePerRequestFilter;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Pattern;

@Configuration
public class HmacApiSecurityConfig {
    static final String AUDIENCE = "https://api.example.test";
    static final String TARGET = "/api/orders";
    static final String PROFILE = "hmac-spring-v1";
    static final String OPERATION = "POST /api/orders";
    static final int MAX_BODY = 1_048_576;
    static final Duration MAX_AGE = Duration.ofSeconds(300);
    static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    static final Duration NONCE_TTL = Duration.ofSeconds(360);
    static final HexFormat HEX = HexFormat.of();
    static final Pattern KEY_ID =
            Pattern.compile("kid_[A-Za-z0-9_-]{22}");
    static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{32}");
    static final Pattern SIGNATURE =
            Pattern.compile("[0-9a-f]{64}");
    static final Pattern TIMESTAMP =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z");

    // Never hold the shared secret in the Spring Security principal.
    public record VerifiedHmacPrincipal(
            String clientId, String principalId, String credentialId) {}

    // Only the server may construct valid credential records.
    public record Credential(
            String keyId, String credentialId, String clientId,
            String principalId, byte[] secret, boolean active,
            Instant notBefore, Instant expiresAt, String audience,
            Set<String> allowedOperations, Set<String> allowedProfiles,
            Set<String> authorities) {
        public Credential {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(credentialId);
            Objects.requireNonNull(secret);
            secret = secret.clone();
            allowedOperations = Set.copyOf(allowedOperations);
            allowedProfiles = Set.copyOf(allowedProfiles);
            authorities = Set.copyOf(authorities);
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
        public Credential withActive(boolean enabled) {
            return new Credential(
                    keyId, credentialId, clientId, principalId,
                    secret, enabled, notBefore, expiresAt, audience,
                    allowedOperations, allowedProfiles, authorities);
        }
    }

    // Production repository must use exact case-sensitive Key ID lookup.
    interface CredentialRepository {
        Credential findExact(String keyId)
                throws RegistryUnavailableException;
    }

    static final class RegistryUnavailableException extends Exception {
        RegistryUnavailableException(String message) {
            super(message);
        }
    }

    // Demo ONLY: not a durable credential store.
    static final class DemoCredentialRepository
            implements CredentialRepository {
        private final ConcurrentHashMap<String, Credential> data =
                new ConcurrentHashMap<>();

        void provisionForTest(Credential credential) {
            if (data.putIfAbsent(credential.keyId(), credential) != null) {
                throw new IllegalArgumentException(
                        "Key ID already exists; never overwrite secret");
            }
        }

        void updateActiveForTest(String keyId, boolean active) {
            data.computeIfPresent(keyId,
                    (id, current) -> current.withActive(active));
        }

        @Override public Credential findExact(String keyId) {
            return data.get(keyId);
        }
    }

    private record NonceKey(
            String immutableCredentialId, String nonce) {}

    interface ReplayStore {
        boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) throws ReplayStoreUnavailable;
    }

    static final class ReplayStoreUnavailable extends Exception {
        ReplayStoreUnavailable(String message) {
            super(message);
        }
    }

    // Atomic only within ONE JVM. Production: shared store + TTL.
    static final class DemoReplayStore implements ReplayStore {
        private final ConcurrentHashMap<NonceKey, Instant> used =
                new ConcurrentHashMap<>();

        @Override public boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) {
            AtomicBoolean fresh = new AtomicBoolean(false);
            used.compute(new NonceKey(credentialId, nonce),
                    (key, oldExpiry) -> {
                        if (oldExpiry == null
                                || !oldExpiry.isAfter(now)) {
                            fresh.set(true);
                            return now.plus(ttl);
                        }
                        return oldExpiry;
                    });
            return fresh.get();
        }
    }

    // Body snapshot needed so HMAC and MVC handler use the exact same bytes.
    // For synchronous servlet requests in the demo only.
    static final class CachedBodyRequest
            extends HttpServletRequestWrapper {
        private final byte[] body;

        CachedBodyRequest(HttpServletRequest original)
                throws IOException {
            super(original);
            // Never call unbounded readAllBytes() on Internet requests.
            byte[] received = original.getInputStream()
                    .readNBytes(MAX_BODY + 1);
            if (received.length > MAX_BODY) {
                throw new BodyTooLargeException();
            }
            this.body = received;
        }

        byte[] bodyBytes() {
            return body.clone();
        }

        @Override public ServletInputStream getInputStream() {
            ByteArrayInputStream input =
                    new ByteArrayInputStream(body);
            return new ServletInputStream() {
                @Override public int read() {
                    return input.read();
                }
                @Override public boolean isFinished() {
                    return input.available() == 0;
                }
                @Override public boolean isReady() {
                    return true;
                }
                @Override public void setReadListener(
                        ReadListener readListener) {
                    throw new UnsupportedOperationException(
                            "Synchronous Servlet demo only");
                }
            };
        }

        @Override public BufferedReader getReader() {
            return new BufferedReader(new InputStreamReader(
                    getInputStream(), StandardCharsets.UTF_8));
        }
    }

    static final class BodyTooLargeException extends IOException {}

    enum VerifyStatus {
        VALID, MALFORMED, UNAUTHENTICATED
    }

    record Verification(
            VerifyStatus status,
            VerifiedHmacPrincipal principal,
            Set<String> authorities) {
        static Verification failed(VerifyStatus status) {
            return new Verification(status, null, Set.of());
        }
        static Verification passed(
                VerifiedHmacPrincipal principal,
                Set<String> authorities) {
            return new Verification(
                    VerifyStatus.VALID, principal, Set.copyOf(authorities));
        }
    }

    static final class HmacVerifier {
        private final CredentialRepository registry;
        private final ReplayStore replay;
        private final Clock clock;

        HmacVerifier(
                CredentialRepository registry,
                ReplayStore replay, Clock clock) {
            this.registry = Objects.requireNonNull(registry);
            this.replay = Objects.requireNonNull(replay);
            this.clock = Objects.requireNonNull(clock);
        }

        // Strip HTTP OWS only at the edges of field-value.
        private static String stripOws(String input) {
            int start = 0, end = input.length();
            while (start < end
                    && (input.charAt(start) == ' '
                        || input.charAt(start) == '\t')) start++;
            while (end > start
                    && (input.charAt(end - 1) == ' '
                        || input.charAt(end - 1) == '\t')) end--;
            return input.substring(start, end);
        }

        private static String singleHeader(
                HttpServletRequest request, String name) {
            Enumeration<String> all = request.getHeaders(name);
            if (all == null || !all.hasMoreElements()) {
                throw new IllegalArgumentException("Missing signed header");
            }
            String first = all.nextElement();
            if (all.hasMoreElements() || first == null) {
                throw new IllegalArgumentException(
                        "Duplicate or null signed header");
            }
            String value = stripOws(first);
            for (int i = 0; i < value.length(); i++) {
                char ch = value.charAt(i);
                if (ch < 0x20 || ch > 0x7e) {
                    throw new IllegalArgumentException(
                            "Non-ASCII/control signed header");
                }
            }
            return value;
        }

        private static boolean canonicalBase64Url(
                String encoded, int expectedBytes) {
            if (encoded == null
                    || !encoded.matches("[A-Za-z0-9_-]+")) {
                return false;
            }
            try {
                byte[] decoded =
                        Base64.getUrlDecoder().decode(encoded);
                return decoded.length == expectedBytes
                        && encoded.equals(Base64.getUrlEncoder()
                                .withoutPadding().encodeToString(decoded));
            } catch (IllegalArgumentException invalid) {
                return false;
            }
        }

        private static boolean validKeyId(String input) {
            return input != null && KEY_ID.matcher(input).matches()
                    && canonicalBase64Url(input.substring(4), 16);
        }

        private static boolean validNonce(String input) {
            return input != null && NONCE.matcher(input).matches()
                    && canonicalBase64Url(input, 24);
        }

        private static Instant parseTimestamp(String input) {
            if (input == null
                    || !TIMESTAMP.matcher(input).matches()) {
                throw new IllegalArgumentException(
                        "Invalid timestamp format");
            }
            try {
                Instant parsed = Instant.parse(input);
                if (parsed.getNano() != 0
                        || !parsed.toString().equals(input)) {
                    throw new IllegalArgumentException(
                            "Noncanonical timestamp");
                }
                return parsed;
            } catch (DateTimeParseException invalid) {
                throw new IllegalArgumentException(
                        "Invalid timestamp", invalid);
            }
        }

        private static byte[] canonicalBytes(
                CachedBodyRequest request,
                String contentType, String keyId, String timestamp,
                String nonce) throws GeneralSecurityException {
            String bodyHash = HEX.formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(request.bodyBytes()));
            String canonical = String.join("\n",
                    "HMAC-SPRING-V1",
                    request.getMethod(),
                    AUDIENCE,
                    TARGET,
                    "content-type:" + contentType,
                    "x-key-id:" + keyId,
                    "x-signature-version:" + PROFILE,
                    "x-timestamp:" + timestamp,
                    "x-nonce:" + nonce,
                    bodyHash);
            return canonical.getBytes(StandardCharsets.UTF_8);
        }

        private static byte[] computeMac(
                byte[] secret, byte[] message)
                throws GeneralSecurityException {
            // One Mac instance per request; never share mutable state.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(message);
        }

        Verification verify(CachedBodyRequest request)
                throws GeneralSecurityException,
                       RegistryUnavailableException,
                       ReplayStoreUnavailable {
            if (!"POST".equals(request.getMethod())
                    || !TARGET.equals(request.getRequestURI())
                    || request.getQueryString() != null
                    || request.getHeader("Content-Encoding") != null
                    || request.bodyBytes().length == 0) {
                return Verification.failed(VerifyStatus.MALFORMED);
            }

            final String contentType, keyId, profile, timestampText;
            final String nonce, signatureText;
            final Instant timestamp;
            try {
                contentType = singleHeader(request, "Content-Type");
                keyId = singleHeader(request, "X-Key-Id");
                profile = singleHeader(request, "X-Signature-Version");
                timestampText = singleHeader(request, "X-Timestamp");
                nonce = singleHeader(request, "X-Nonce");
                signatureText = singleHeader(request, "X-Signature");

                if (!"application/json".equals(contentType)
                        || !validKeyId(keyId)
                        || !PROFILE.equals(profile)
                        || !validNonce(nonce)
                        || !SIGNATURE.matcher(signatureText).matches()) {
                    return Verification.failed(VerifyStatus.MALFORMED);
                }
                timestamp = parseTimestamp(timestampText);
            } catch (IllegalArgumentException malformed) {
                return Verification.failed(VerifyStatus.MALFORMED);
            }

            // Use public Key ID to find ONE candidate credential.
            Credential credential = registry.findExact(keyId);
            Instant now = clock.instant();
            if (credential == null || !credential.active()
                    || !keyId.equals(credential.keyId())
                    || credential.clientId() == null
                    || credential.principalId() == null
                    || credential.credentialId() == null
                    || credential.notBefore() == null
                    || credential.expiresAt() == null
                    || now.isBefore(credential.notBefore())
                    || !now.isBefore(credential.expiresAt())
                    || !AUDIENCE.equals(credential.audience())
                    || !credential.allowedOperations().contains(OPERATION)
                    || !credential.allowedProfiles().contains(PROFILE)) {
                return Verification.failed(VerifyStatus.UNAUTHENTICATED);
            }

            byte[] secret = credential.secret();
            if (secret.length < 32) {
                return Verification.failed(VerifyStatus.UNAUTHENTICATED);
            }
            byte[] expected = computeMac(secret, canonicalBytes(
                    request, contentType, keyId, timestampText, nonce));
            byte[] submitted = HEX.parseHex(signatureText);
            if (expected.length != 32 || submitted.length != 32
                    || !MessageDigest.isEqual(expected, submitted)) {
                return Verification.failed(VerifyStatus.UNAUTHENTICATED);
            }
            if (timestamp.isBefore(now.minus(MAX_AGE))
                    || timestamp.isAfter(now.plus(FUTURE_SKEW))) {
                return Verification.failed(VerifyStatus.UNAUTHENTICATED);
            }

            // Claim nonce AFTER MAC and freshness. If storage fails,
            // do NOT grant an authenticated principal.
            if (!replay.claim(credential.credentialId(),
                    nonce, now, NONCE_TTL)) {
                return Verification.failed(VerifyStatus.UNAUTHENTICATED);
            }
            return Verification.passed(
                    new VerifiedHmacPrincipal(
                            credential.clientId(),
                            credential.principalId(),
                            credential.credentialId()),
                    credential.authorities());
        }
    }

    static final class HmacAuthenticationFilter
            extends OncePerRequestFilter {
        private final HmacVerifier verifier;
        private final AuthenticationEntryPoint entryPoint;

        HmacAuthenticationFilter(
                HmacVerifier verifier,
                AuthenticationEntryPoint entryPoint) {
            this.verifier = Objects.requireNonNull(verifier);
            this.entryPoint = Objects.requireNonNull(entryPoint);
        }

        @Override protected boolean shouldNotFilter(
                HttpServletRequest request) {
            // Filter only the route using this profile. In the demo,
            // the app must run with an empty Servlet context path.
            return !TARGET.equals(request.getRequestURI());
        }

        @Override protected void doFilterInternal(
                HttpServletRequest request,
                HttpServletResponse response, FilterChain chain)
                throws ServletException, IOException {
            // Block oversized bodies before allocating cache memory.
            if (request.getContentLengthLong() > MAX_BODY) {
                response.sendError(
                        HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
                return;
            }
            final CachedBodyRequest cached;
            try {
                cached = new CachedBodyRequest(request);
            } catch (BodyTooLargeException oversized) {
                response.sendError(
                        HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
                return;
            }

            final Verification result;
            try {
                result = verifier.verify(cached);
            } catch (RegistryUnavailableException
                    | ReplayStoreUnavailable
                    | GeneralSecurityException unavailable) {
                // Internal security dependency failure != invalid MAC.
                // Never accept/fallback, never expose details to client.
                response.sendError(
                        HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                return;
            }

            if (result.status() == VerifyStatus.MALFORMED) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST);
                return;
            }
            if (result.status() != VerifyStatus.VALID) {
                // Placed before ExceptionTranslationFilter, so invoke
                // AuthenticationEntryPoint explicitly.
                entryPoint.commence(cached, response,
                        new BadCredentialsException("HMAC rejected"));
                return;
            }

            VerifiedHmacPrincipal principal = result.principal();
            List<SimpleGrantedAuthority> grants =
                    result.authorities().stream()
                            .map(SimpleGrantedAuthority::new)
                            .toList();
            Authentication authentication =
                    UsernamePasswordAuthenticationToken.authenticated(
                            principal, null, grants);
            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);

            try {
                // Pass the verified wrapper to the controller, NOT
                // the original request whose input stream was already read.
                chain.doFilter(cached, response);
            } finally {
                // Prevent previous request's principal from leaking onto next thread.
                SecurityContextHolder.clearContext();
            }
        }
    }

    @Bean
    Clock hmacClock() {
        return Clock.systemUTC();
    }

    @Bean
    DemoCredentialRepository credentialRepository() {
        // Initially empty in demo: NEVER hardcode default production secrets.
        // Tests can call provisionForTest(...) before hitting the API.
        return new DemoCredentialRepository();
    }

    @Bean
    ReplayStore replayStore() {
        // Do not use this local map across multiple instances/regions.
        return new DemoReplayStore();
    }

    @Bean
    AuthenticationEntryPoint hmacEntryPoint() {
        return (request, response, authenticationException) -> {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.setCharacterEncoding("UTF-8");
            response.setContentType("application/problem+json");
            response.setHeader("Cache-Control", "no-store");
            // HMAC scheme/challenge in the example is a custom contract,
            // not a built-in standard HTTP scheme.
            response.setHeader("WWW-Authenticate",
                    "HMAC realm=" + '"' + "api.example.test" + '"');
            response.getWriter().write("""
                    {"type":"about:blank",
                     "title":"Authentication failed",
                     "status":401}
                    """);
        };
    }

    @Bean
    SecurityFilterChain hmacApiChain(
            HttpSecurity http,
            DemoCredentialRepository registry,
            ReplayStore replay,
            Clock hmacClock,
            AuthenticationEntryPoint hmacEntryPoint)
            throws Exception {
        HmacVerifier verifier =
                new HmacVerifier(registry, replay, hmacClock);
        // Do NOT annotate this filter instance @Component/@Bean.
        HmacAuthenticationFilter filter =
                new HmacAuthenticationFilter(verifier, hmacEntryPoint);

        return http
                .securityMatcher("/api/**")
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(sm -> sm.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .requestCache(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .logout(AbstractHttpConfigurer::disable)
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint(hmacEntryPoint)
                        .accessDeniedHandler((req, resp, error) -> {
                            resp.setHeader("Cache-Control", "no-store");
                            resp.sendError(
                                    HttpServletResponse.SC_FORBIDDEN);
                        }))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST, TARGET)
                        .hasAuthority("orders:write")
                        .anyRequest().denyAll())
                .addFilterBefore(
                        filter, UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
```

### 6.2 Why Are Key Parts Written This Way?

**Key ID/secret:** `CredentialRepository.findExact` returns a single credential; `HmacVerifier` uses the secret from that exact record, never deriving secrets from string IDs and never trying other secrets. The `Credential` record clones `byte[]` to prevent accidental mutation after provisioning. Real applications should use secret references, ACLs, auditing, and rotation lifecycles instead of holding raw secrets in a `ConcurrentHashMap`.

**Header parsing:** `singleHeader` requires exactly one value for every signed field observable via the Servlet API, blocks control characters, and strips only **outer OWS**. `Content-Type` requires exact `application/json` per V1; it does not silently canonicalize HTTP-equivalent representations outside the published protocol.

**Body:** `CachedBodyRequest` reads at most `MAX_BODY + 1` bytes to detect over-limit payloads and supplies a fresh stream backed by **the exact bytes used for digest calculation**. Spring's `ContentCachingRequestWrapper` **does not automatically make an already-read body replayable to the controller** under all usage patterns; hence the demo uses an explicit stream-replaying wrapper. The wrapper supports **synchronous servlet I/O only** and must not be carried unchanged into async servlets or multipart/streaming uploads.

**Security context:** once the verifier PASSES, the filter builds `UsernamePasswordAuthenticationToken.authenticated(principal, null, authorities)` and stores it in a fresh `SecurityContext`. `principal` carries **server-verified** client ID/principal ID/credential ID, without the raw shared secret. `finally` clears the context to prevent identity leaks across the thread pool. For security context propagation to async threads/executors, use Spring Security's supported mechanisms and design a dedicated trust boundary.

**Session:** `SessionCreationPolicy.STATELESS` does not create an HTTP session to retain authentication between requests. Every HTTP attempt needs a fresh HMAC proof, timestamp, and nonce. Never allow `JSESSIONID` to bypass the HMAC filter on subsequent requests unless a separate authentication method with its own policy is explicitly designed.

**Error handling:** bodies exceeding 1 MiB return 413; malformed input returns 400; missing Key ID, revoked keys, bad signatures, duplicate nonces, or stale requests return a generic authentication failure (401); unavailable registry/crypto/replay stores return 503 and **never accept the request**. When authorization fails in the rest of the chain, `AccessDeniedHandler` returns 403. Public responses never disclose which Key ID exists or which secret was revoked.

**Auth scheme:** `WWW-Authenticate: HMAC ...` is appropriate only when a product has **defined and implemented a custom HTTP authentication scheme** with client support. If HMAC is carried in standalone headers instead, agree on the challenge/response contract; never claim Spring Security ships a built-in standard HTTP HMAC scheme.

**Thread safety:** each verification allocates a fresh `Mac` instance, avoiding sharing mutable `javax.crypto.Mac` state across threads. Per-key atomic `ConcurrentHashMap.compute` in the demo does not guarantee nonce uniqueness across JVMs/regions; production replay stores require **atomic shared claims + TTL** matching the verification scope.

## 7. Spring MVC Controller Consuming Verified Identity and Body

After the HMAC filter calls `chain.doFilter(cached, response)`, Spring MVC can read `@RequestBody` from **the exact same bytes used in the canonical digest**. The principal is obtained from `SecurityContext`, never from a self-declared client HTTP header.

```java
package example.hmac;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class OrdersController {
    @PostMapping(path = "/api/orders",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Map<String, String>> createOrder(
            @AuthenticationPrincipal
                    HmacApiSecurityConfig.VerifiedHmacPrincipal principal,
            @RequestBody byte[] verifiedBody) {
        // Demo does not actually commit orders. Production must verify
        // the principal has rights over merchantId/resource inside the body.
        if (principal == null) {
            throw new IllegalStateException(
                    "Authenticated principal is required");
        }
        return ResponseEntity.ok(Map.of(
                "authenticatedPrincipal", principal.principalId(),
                "receivedBytes", Integer.toString(verifiedBody.length)));
    }
}
```

Why shouldn't the controller do this?

```java
// DO NOT DO THIS: this identity can be self-declared by any HTTP caller.
String identity = request.getHeader("X-Client-Id");

// DO NOT DO THIS: getHeader("X-Key-Id") is only a lookup hint, not a principal.
String identity2 = request.getHeader("X-Key-Id");
```

Because a valid principal must come from a **verified credential record**. If a gateway performs HMAC verification instead of the backend, trust only metadata **generated by the gateway and sent over an authenticated channel**, never Internet-supplied headers like `X-Verified-Principal`.

### Resource-Level Permission Checks Remain Mandatory

`hasAuthority("orders:write")` in the filter chain checks only credential-level authority. If the body specifies `merchantId`, verify that the merchant belongs to the **verified principal** or an authorized delegated actor:

```java
// Business pseudocode in the service layer:
if (!orderOwnershipPolicy.canCreateFor(
        verifiedPrincipal.principalId(), order.merchantId())) {
    throw new AccessDeniedException("Resource is not owned");
}
```

A valid MAC **does not authorize arbitrary fields inside the body to self-select a tenant**. The signature binds the bytes the client was able to sign, while business authorization decides **what the client is permitted to do** with that data.

### JSON Parsers, Body Snapshots, and Byte Testing

In profile V1, the body digest is computed over bytes **prior to JSON deserialization**. Two JSON payloads with identical logical content but differing whitespace or field order **produce different HMACs** because their bytes differ:

```json
{"orderId":"O-42","amount":90000}
```

```json
{ "amount": 90000, "orderId": "O-42" }
```

This is **not an HMAC bug**; it is a direct consequence of signing raw body bytes. The client must sign **the exact byte array it transmits**. The server must never parse JSON and re-serialize it to "help the signature match."

Systems requiring **streaming request bodies, large uploads, or body compression** should use a separate, dedicated, tested profile with resource limits and hashing/verification prior to business side effects. Never expand the 1 MiB wrapper cache into an unbounded `readAllBytes()`.

## 8. Java Signer for Generating Fixtures Compatible with the Spring Verifier

To confirm both sides agree on canonicalization, write the client signer using **the same rules**, without treating a copied MAC output as the sole "answer." Tests should store **canonical bytes and expected digests** for a **fixed test secret**, then compare the Java signer, non-Java SDKs, and the Spring verifier.

The code below illustrates generating signed headers for **a single attempt**. This is a Java 17 client snippet; real applications store client secrets securely rather than hardcoding them:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// This method belongs in ClientSigner / a dedicated test helper.
static Map<String, String> signHeaders(
        String issuedKeyId, byte[] issuedSharedSecret,
        byte[] exactBody, Instant now, SecureRandom random)
        throws Exception {
    byte[] nonceBytes = new byte[24];
    random.nextBytes(nonceBytes);
    String nonce = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(nonceBytes);
    String time = now.truncatedTo(ChronoUnit.SECONDS).toString();
    String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(exactBody));

    String canonical = String.join("\n",
            "HMAC-SPRING-V1",
            "POST",
            "https://api.example.test",
            "/api/orders",
            "content-type:application/json",
            "x-key-id:" + issuedKeyId,
            "x-signature-version:hmac-spring-v1",
            "x-timestamp:" + time,
            "x-nonce:" + nonce,
            bodyHash);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
            issuedSharedSecret, "HmacSHA256"));
    String signature = HexFormat.of().formatHex(
            mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));

    Map<String, String> headers = new LinkedHashMap<>();
    headers.put("Content-Type", "application/json");
    headers.put("X-Key-Id", issuedKeyId);
    headers.put("X-Signature-Version", "hmac-spring-v1");
    headers.put("X-Timestamp", time);
    headers.put("X-Nonce", nonce);
    headers.put("X-Signature", signature);
    return Map.copyOf(headers);
}
```

For each HTTP attempt, `SecureRandom` generates a fresh nonce and the timestamp comes from the UTC clock. Send **the corresponding `exactBody`** in the HTTP request; never serialize a JSON object a second time after signing.

**Java Base64 note:** if provisioning stores secrets as Base64, the client must call `Base64.getDecoder().decode(secretBase64)` to obtain **secret bytes**, rather than passing `secretBase64.getBytes(UTF_8)` as the HMAC key. Key ID is separate: never use `issuedKeyId.getBytes()` as the HMAC secret.

### Quick Spring-Independent Check of HMAC-SHA256

Before debugging the filter chain, verify `Mac` matches a standard public test vector:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] secret = new byte[20];
Arrays.fill(secret, (byte) 0x0b);
byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
String actual = HexFormat.of().formatHex(mac.doFinal(message));
String expected =
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376"
        + "c2e32cff7";
assert expected.equals(actual);
```

This vector uses a **20-byte Key of `0x0b`**, ASCII message `Hi There`, and exact HMAC-SHA256 `b0344c61...2e32cff7`. Pass `-ea` to enable Java `assert` when running on the JVM or use JUnit; this verifies only the **crypto primitive**, not canonical HTTP bytes or the request filter.

## 9. Testing Spring Security with MockMvc

Maintain **at least three test layers** to distinguish crypto bugs, Servlet filter bugs, and gateway bugs:

1. **Unit tests on `HmacVerifier`:** pass request snapshots with fixed test Key IDs/secrets, verifying canonical bytes, signature, timestamp, nonce, and credential state.
2. **`MockMvc` integration tests:** exercise the Spring Security filter chain, verifying 400/401/403, security context, and that the controller reads the verified body intact.
3. **End-to-end through reverse proxy/gateway:** send HTTP/1.1 and HTTP/2, raw duplicate field lines, path/query encoding, and body transformations to catch differences MockMvc may not simulate accurately.

### 9.1 Spring Boot Test Fixture

In an actual Spring Boot application with `@SpringBootApplication` scanning package `example.hmac` and `OrdersController`, a test can provision test credentials into the in-memory registry. The snippet below is an **implementable test outline** using the `signHeaders` helper from section 8 placed inside a test support class (not managed by Spring Boot):

```java
package example.hmac;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.Set;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HmacMvcIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired
    HmacApiSecurityConfig.DemoCredentialRepository repository;

    final SecureRandom random = new SecureRandom();
    String keyId;
    byte[] secret;
    final byte[] body = """
            {"orderId":"O-42","amount":90000}
            """.stripTrailing().getBytes(StandardCharsets.UTF_8);

    @BeforeEach void provision() {
        byte[] opaque = new byte[16];
        random.nextBytes(opaque);
        keyId = "kid_" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(opaque);
        secret = new byte[32];
        random.nextBytes(secret);
        Instant now = Instant.now();

        repository.provisionForTest(
                new HmacApiSecurityConfig.Credential(
                        keyId, keyId, "integration-a", "merchant-a",
                        secret, true, now.minusSeconds(60),
                        now.plusSeconds(3600),
                        "https://api.example.test",
                        Set.of("POST /api/orders"),
                        Set.of("hmac-spring-v1"),
                        Set.of("orders:write")));
    }

    private HttpHeaders signedHeaders(byte[] bytes)
            throws Exception {
        // ClientTestSigner.signHeaders is the section 8 method,
        // placed in a project test helper class.
        Map<String, String> values =
                ClientTestSigner.signHeaders(
                        keyId, secret, bytes, Instant.now(), random);
        HttpHeaders headers = new HttpHeaders();
        values.forEach(headers::add);
        return headers;
    }

    @Test void acceptsValidHmac() throws Exception {
        mvc.perform(post("/api/orders")
                .headers(signedHeaders(body))
                .content(body))
            .andExpect(status().isOk());
    }

    @Test void rejectsTamperedBody() throws Exception {
        byte[] different = """
                {"orderId":"O-42","amount":90001}
                """.stripTrailing().getBytes(StandardCharsets.UTF_8);
        mvc.perform(post("/api/orders")
                .headers(signedHeaders(body))
                .content(different))
            .andExpect(status().isUnauthorized());
    }

    @Test void rejectsDuplicateKeyId() throws Exception {
        HttpHeaders duplicated = signedHeaders(body);
        duplicated.add("x-key-id", keyId);
        mvc.perform(post("/api/orders")
                .headers(duplicated)
                .content(body))
            .andExpect(status().isBadRequest());
    }

    @Test void revokedKeyDoesNotAuthenticate() throws Exception {
        HttpHeaders signed = signedHeaders(body);
        repository.updateActiveForTest(keyId, false);
        mvc.perform(post("/api/orders")
                .headers(signed)
                .content(body))
            .andExpect(status().isUnauthorized());
    }
}
```

**To run this test directly**, the project needs a `ClientTestSigner` class holding the section 8 helper, a Spring Boot application context, and the illustrative route/controller. `@SpringBootTest` and `@AutoConfigureMockMvc` do not conjure an application server or helper if those classes do not exist. The test uses `Instant.now()` for simplicity, yet **time-boundary tests should inject `Clock.fixed(...)`** to avoid wall-clock/CI timing flakiness.

If a JUnit test fails because `content-type` was sent twice through `MockMvc`, check your test fixtures/headers before blaming the server; the profile accepts only **one** signed Content-Type. Also test **raw HTTP field lines** outside MockMvc, because some test/Servlet APIs coalesce duplicate values differently from wire-level HTTP.

### 9.2 Test the Filter Chain, Not Just the `verify` Function

Verify these invariants:

| Test | Input / Setup | Expected Outcome |
| --- | --- | --- |
| Valid HMAC, ACTIVE, `orders:write` | Signed POST with matching body | 200 from controller and accurate authenticated principal. |
| Valid MAC, missing `orders:write` | Credential has only `orders:read` | **403** from Spring Security authorization. |
| Invalid MAC, credential has authority | Flip one body byte, keep signature | **401**, no authenticated principal created. |
| Credential SUSPENDED/REVOKED/expired | MAC may match mathematically | **401**; controller not entered. |
| Missing `X-Key-Id` | Missing signed field | **400** per demo parser contract. |
| Well-formed but unprovisioned Key ID | Unknown key ID | **401**, never try a default secret. |
| `X-Key-Id` swapped after signing | Different Key ID, old MAC | **401** or earlier format rejection. |
| Wrong signature version | `hmac-legacy` instead of V1 | **400**/profile rejection; no downgrade. |
| Timestamp outside freshness window | Older than 300s or more than 30s ahead | **401** even if MAC matches. |
| Already-claimed nonce | Resend identical signed request | **401**, handler not invoked twice. |
| Nonce store timeout | Valid HMAC/freshness, claim outcome unknown | **503 fail closed**. |
| Credential registry unavailable | Credential state unknown | **503 fail closed**. |
| Body over 1 MiB | Large Content-Length or chunked stream exceeding limit | **413** before HMAC/controller. |
| Query string added to V1 | `POST /api/orders?x=1` | **400**, never silently strip query during verification. |
| `Content-Encoding: gzip` | Compressed body | **400**, unsupported by V1 profile. |
| `Content-Type` changed from `application/json` | Send `application/json; charset=UTF-8` when V1 forbids it | **400**; never silently normalize to another profile. |
| Duplicate `X-Key-Id` headers | Two HTTP field lines with different casing | Gateway rejects; Servlet adapter rejects if both remain visible. |
| Duplicate timestamp headers | Two distinct `X-Timestamp` values | Reject, never pick first/last. |
| Uppercase hex MAC | `X-Signature` contains uppercase `A-F` | **400** per strict lowercase hex profile. |
| Wrong MAC length | 63 or 65 hex chars, or Base64 instead of hex | **400**; no flexible decoding. |
| Unknown signature version | Self-declared `hmac-v0` or `HmacSHA1` | Reject, no algorithm downgrade. |
| Timestamp right at `now-300s` | MAC signed at min boundary | Freshness PASSES if policy still permits key/nonce. |
| Stale timestamp `now-301s` | Valid HMAC, too old | **401**. |
| Timestamp right at `now+30s` | Valid MAC | Freshness PASSES at inclusive boundary. |
| Timestamp `now+31s` | Valid HMAC, too far in future | **401**. |
| Timestamp with milliseconds or `+07:00` offset | Violates canonical UTC V1 | **400**; never rewrite to `Z`. |
| Valid Base64URL nonce already claimed | Replay exact signed request | **401** replay, handler not called. |
| Replay across two threads with same credential/nonce | Concurrent verification of two copies of same request | Only one atomic claim succeeds within replay store scope. |
| Nonce store unavailable | Store throws timeout/unknown decision | **503 fail closed**. |
| Premature nonce cache eviction | Entry evicted before freshness window expires | Integration test catches replay vulnerability; fix TTL/storage. |
| ACTIVE key and valid HMAC | Valid credentials and scope | Authentication PASSES. |
| SUSPENDED key and valid HMAC | Registry status SUSPENDED | **401**; no principal issued. |
| REVOKED key and valid HMAC | Old secret not yet purged | **401**; never resurrect key. |
| Key prior to `notBefore` | Signed timestamp arbitrarily set before/after | **401** evaluated against **serverNow**. |
| Key past `expiresAt` | Valid MAC and fresh request | **401**; key policy overrides HMAC math. |
| Dual-accept rotation | ID1/K1 and ID2/K2 share principal, both ACTIVE | Each Key ID resolves one exact secret; principal stays stable. |
| After rotation cutoff | ID1 revoked, ID2 active | ID1 FAILS, ID2 can PASS. |
| Valid HMAC, missing authority | Credential has only `orders:read` | **403** from Spring Security authorization. |
| Valid HMAC and authority, cross-tenant resource | Body contains another merchant | Business authorization denies; never trust self-declared body tenant. |
| Client sends spoofed `X-Verified-Principal` | Unauthenticated header | Never overrides SecurityContext; gateway strips or rejects. |
| Filter accidentally registered twice | Servlet + Spring Security chain | Test catches duplicate verification/replay claim; fix registration. |
| `permitAll` chain intercepts route before HMAC chain | Multiple `SecurityFilterChain`s in wrong order | Test must catch route auth bypass; fix `@Order` and matchers. |
| Unsigned second request after valid request | Same TCP/session, missing HMAC headers | Must not inherit previous request's authenticated principal. |
| Error/async dispatch | Controller throws exception or runs async | No principal leak, no double nonce claim; sync profile limits clear. |
| Changed context path | Deploy app under `/service` | Test catches mismatch; update gateway/profile/adapter, never blindly strip prefix. |
| Gateway rewrites query/path | Client signs URI A, backend sees URI B | Reject or verify logical target from trusted gateway metadata. |
| HTTP/1.1 and HTTP/2 | Lowercase names, different `Host`/`:authority` formats | Consistent signed logical semantics; never alter header values. |
| CDN caches private response pre-auth | Different client requests same URL | Never return another principal's response/data; safe cache policy. |
| Store/crypto provider failure | Registry/KMS/JCA unavailable | **503** or fail-closed policy, no fallback key. |
| Bad HMAC using valid Key ID | High-rate request flood | Blocked by pre-auth abuse controls; never deducts owner's authenticated business budget. |

### 9.3 Unit Testing Canonicalization / Golden Fixtures

A good fixture set should specify:

```text
profile          = hmac-spring-v1
method           = POST
trustedAudience  = https://api.example.test
target           = /api/orders
contentType      = application/json
keyId            = <canonical test key ID>
keyBytesHex      = <test secret only>
timestamp        = 2026-11-28T10:00:00Z
nonce            = <canonical test nonce>
bodyBytesHex     = <exact UTF-8 JSON bytes>
bodySha256Hex    = <computed expected digest>
canonicalHex     = <computed bytes, LF no trailing LF>
signatureHex     = <computed expected HMAC-SHA256>
```

Client SDKs and the server verifier must compare **hex dumps of canonical bytes**, not merely decoded JSON objects. With a fixed test secret and injected clock, results must be deterministic. Compare byte-by-byte when diagnosing mismatches in LF/CRLF, path percent-encoding, Content-Type, header whitespace, or body bytes.

## 10. `AuthenticationManager` and `AuthenticationProvider`: When to Use Them?

Spring Security also supports integrating authentication via **`AuthenticationManager` / `AuthenticationProvider`**. Instead of having the filter invoke `HmacVerifier` and construct `UsernamePasswordAuthenticationToken` directly, you can create a **dedicated token for the signed request** and pass it to the manager for verification:

```mermaid
flowchart LR
    A["HMAC request filter"] --> B["Unsigned HmacRequestAuthentication"]
    B --> C["AuthenticationManager"]
    C --> D["HmacAuthenticationProvider"]
    D --> E["Credential registry + canonical HMAC + replay"]
    E --> F["Authenticated token + verified principal"]
    F --> G["SecurityContextHolder"]
```

This pattern is especially useful when an application supports **multiple authentication mechanisms** (HMAC, bearer tokens, mTLS), integrates authentication events, and separates the adapter/filter from domain verifiers in larger architectures.

### Boundaries Between Filter and Provider

| Layer | What It Should Do | What It Should Not Do |
| --- | --- | --- |
| **Servlet filter** | Cap/capture body, read signed headers, create immutable signed request representation, delegate to manager/provider, handle responses/auth context. | Derive secret from Key ID, call controller before verification, trust principal headers. |
| **Custom authentication token (unauthenticated)** | Carry **request proof** and data to verify within request scope; default `isAuthenticated=false`. | Mark itself authenticated upon reading headers, log raw secrets. |
| **AuthenticationProvider** | Look up credential, verify HMAC/freshness/nonce, return authenticated token containing server-derived principal/authorities. | Try all secrets or skip credential lifecycle just because MAC matched. |
| **AuthenticationManager** | Select/delegate to the matching provider by token type. | Decide canonical bytes on behalf of the client/server contract. |
| **AuthorizationFilter / method security** | Enforce `hasAuthority`, roles/scopes, and access policies. | Treat HMAC as access to all resources or trust unverified tenant fields from the body. |

A typical `AuthenticationProvider` is invoked only when `supports(CustomHmacAuthenticationToken.class)` returns true. The provider creates a **new authenticated token**, never calling `setAuthenticated(true)` on the caller's input token. However, **both patterns** (calling the verifier directly in the filter or using manager/provider) are sound as long as trust boundaries, error mapping, cleanup, and tests are upheld.

**Why did the example choose filter + verifier?** It requires less scaffolding, keeps byte-level flow clear, and fits a single HMAC mechanism. If the system expands to multiple providers, extract the verifier into an independent service used by a provider without **altering the canonical signature contract**.

### Avoid Putting Secrets into `Authentication.getCredentials()`

Spring Security may log/`toString`, erase credentials, or serialize certain tokens depending on configuration. Never place raw shared secrets inside the authenticated token or `SecurityContext`. Keep only the verified principal ID, client ID, credential ID, scopes/authorities, and minimal metadata. If you need a reference for key lifecycle, store an **internal credential identifier**, never the plaintext key.

## 11. Filter Ordering, Context Lifecycle, and Multiple Chains

### 11.1 Filter Position Affects Exception Handling

When an HMAC filter sits **before `UsernamePasswordAuthenticationFilter`**, it normally also sits **before `ExceptionTranslationFilter`**. Exceptions thrown from the custom filter are not guaranteed to be caught by a downstream filter. Map errors on the spot or use an appropriate authentication failure handler, as the code sample did by invoking `AuthenticationEntryPoint` directly.

If a project changes the filter position (e.g., placing it after bearer authentication), clarify:

- Does HMAC replace or supplement the existing mechanism?
- Will a prior `Authentication` token be overwritten?
- Which routes enforce HMAC and which use OAuth2 Bearer?
- If the same request sends both `Authorization: Bearer ...` and `X-HMAC-*`, which rule picks the mechanism?
- Is an authentication failure in one mechanism permitted to fall back to another?

**Never automatically fall back from a bad HMAC to "anonymous allow" or JWT simply because the request carried extra headers**, unless the route contract explicitly permits it and it has been threat-modeled. Mixed authentication mechanisms can weaken the goal that "this route accepts HMAC only."

### 11.2 Multiple `SecurityFilterChain`s

An application might have:

```text
/api/integrations/**  -> HMAC-only chain
/api/users/**         -> OAuth2 bearer chain
/actuator/health      -> dedicated health policy
/*                    -> deny-all or UI session chain
```

Test **`@Order` precedence**, `securityMatcher`, `requestMatchers`, and catch-all policies. An overly broad chain or an earlier `permitAll()` can let requests pass **without running the HMAC filter**, even if the filter class itself is written flawlessly.

For example, do not match `/api/orders` in a higher-priority `permitAll` chain expecting a later HMAC chain to verify it: **Spring Security selects one matching `SecurityFilterChain`**, rather than running every chain sequentially to layer protections.

### 11.3 Async, Error Dispatches, and Thread Context

`OncePerRequestFilter` has hooks related to async dispatches and error dispatches. In the demo, the route handles **synchronous Servlet requests**, and the wrapper's `setReadListener` does not support async reads. If controllers use `Callable`, `DeferredResult`, `@Async`, Reactor, or `CompletableFuture`, design specifically for:

- Who holds or propagates `SecurityContext` to other threads?
- Does the verified byte snapshot remain intact and immutable?
- Should a second dispatch re-run the filter, and if so, will **the nonce be claimed twice**?
- Could a principal leak from a thread pool if the context is not cleared?
- How does a background job receive a trusted identity without trusting an Internet-supplied `X-Verified-Principal`?

Never blindly flip `shouldNotFilterAsyncDispatch() = false` expecting the same request to reuse HMAC/nonce safely. When spawning async jobs, use a **trusted job envelope** carrying the verified identity and immutable body/operation metadata, and design separate admission-time and execution-time authorization.

### 11.4 CORS, CSRF, TLS, and Sessions

- **TLS/HTTPS** remains necessary to protect traffic, authenticate the server, and prevent eavesdropping/metadata disclosure. HMAC **does not encrypt the body**.
- **CSRF** mainly concerns browser credentials attached automatically (e.g., cookies). Stateless machine-to-machine HMAC can use `csrf.disable()` on **its properly scoped chain**, but never across an entire app that also uses cookie sessions.
- **CORS** is a browser policy, not HMAC authentication. Server-to-server API clients are not "blocked" because a browser blocks another origin; ensure `OPTIONS` preflight requests are not mistaken for signed POSTs. If browser clients are supported, configure explicit CORS/preflight routes and note that shared secrets are difficult to keep secret in public browser JavaScript.
- **`SessionCreationPolicy.STATELESS`** means not relying on servlet sessions to store authentication, not that all application components are stateless: replay caches, rate limiters, idempotency stores, and credential registries remain stateful.
- **Security headers/caching:** never cache one principal's private response for another principal; consider `Cache-Control: no-store` on sensitive payloads and authentication responses.

### 11.5 HMAC Filter Should Not Be a Global Servlet Filter Running Outside the Security Chain

If the filter must be declared as a bean:

```java
// Illustrates disabling servlet auto-registration when filter is a Spring bean.
@Bean
org.springframework.boot.web.servlet.FilterRegistrationBean<
        HmacAuthenticationFilter> preventDoubleRegistration(
                HmacAuthenticationFilter hmacFilterBean) {
    var registration =
            new org.springframework.boot.web.servlet.FilterRegistrationBean<>(
                    hmacFilterBean);
    registration.setEnabled(false);
    return registration;
}
```

Use this only when the project defines a **standalone `HmacAuthenticationFilter` bean**; do not add it to section 6's example because section 6 instantiates the filter via `new` inside `SecurityFilterChain`. With multiple chains, verify **a single authentication path** using Spring Security filter-chain debug output and tests.

## 12. Key Rotation, Suspension, and Multi-Client Handling in Spring Security

An integrating client can be provisioned with two credentials during key rotation:

```text
credential ID1 -> secret K1 -> client integration-a -> principal merchant-a
credential ID2 -> secret K2 -> client integration-a -> principal merchant-a
```

During an approved overlap window, both ID1 and ID2 may be active. Each request still carries **only one Key ID**, and the verifier performs **a lookup for one candidate secret**; never try K1 then K2 under the same ID. After cutoff, transition ID1 to REVOKED/EXPIRED in the registry; requests with a valid HMAC under K1 **must still be rejected**.

The Spring Security principal can remain stable across rotation:

```text
ID1 + K1 + valid HMAC -> VerifiedPrincipal(client=integration-a,
                                            principal=merchant-a)
ID2 + K2 + valid HMAC -> VerifiedPrincipal(client=integration-a,
                                            principal=merchant-a)
```

This keeps **principal-scoped authorization and idempotency** consistent. `credentialId` remains useful for audit/replay namespaces, though it is generally **not the customer ID for per-client quotas** if one client holds multiple credentials.

### Suspension and Revocation Must Be Enforced Before Authentication

A credential may be `ACTIVE`, `SUSPENDED`, `REVOKED`, or outside `notBefore/expiresAt`. The code sample uses a boolean `active` for brevity; production should have explicit lifecycle states and revisions/epochs to manage concurrent updates, auditing, cache invalidation, and resume policies.

**Never allow a request just because the MAC matches when the credential is suspended/revoked.** If a secret is suspected compromised, revoke and rotate it rather than automatically resuming the same secret after a timeout. If a principal owns multiple credentials, suspending one Key ID **does not automatically lock the entire account**; enforce an account/principal-level policy if the goal is to halt all keys.

### Race Between Credential Lookup and Business Commit

If the security team revokes a credential **after the verifier reads `ACTIVE` but before the controller commits**, a single state check at the start of the request can become stale. Define the policy explicitly:

- **Admission-time:** requests authenticated before the cutoff may finish processing per business rules.
- **Execution-time:** uncommitted side effects must re-check policy/version, potentially requiring **fencing tokens**, transactional checks, or centralized admission.

Reading state twice in a filter/handler only **narrows the race**, rather than proving global instantaneous suspension/revocation across a distributed network. Sensitive operations must pick explicit consistency guarantees.

### Authority Mapping When Credentials Change

In the demo, `Credential.authorities` comes from server metadata. If `orders:write` is revoked mid-request, an already-constructed `Authentication` may keep the old authorities until the request finishes. For real-time authorization requirements, re-evaluate permissions at the business boundary with managed policy revisions/epochs rather than relying solely on a one-time authority `Set` snapshot.

## 13. Proxies/Gateways, Canonical URLs, and Bodies: The Most Error-Prone Area

Spring Boot applications typically run behind:

```text
Client signer
    |
    | Signed HTTP request (method, raw URI, headers, body, MAC)
    v
CDN / reverse proxy / API gateway
    |
    | May translate HTTP/2 -> HTTP/1.1, rewrite URLs,
    | merge headers, decompress bodies, add forwarded headers
    v
Servlet container + Spring Security HMAC filter
    |
    v
Spring MVC controller -> service -> database
```

The goal is not necessarily to sign **every wire byte** of HTTP (chunk sizes, HPACK/QPACK framing), but to define a **logical canonical HTTP request** reproducible identically by both signer and verifier **over the signed fields**. This requires a **clear trust boundary** for raw target, authority, and body.

### 13.1 URI Normalization

| Scenario | Where It Fails | Mitigation |
| --- | --- | --- |
| Client signs `/api/orders`, gateway rewrites to `/internal/orders`. | Backend `getRequestURI()` differs from signed target. | Verify before rewrite, or forward original target via **trusted gateway metadata** with explicit signature/profile rules. |
| Client signs `/api/%6Frders`, Servlet decodes to `/api/orders`. | Canonical bytes differ; one layer sees equivalent routes while another sees different strings. | Define percent-encoding, normalization, encoded slashes, and path parameters in the contract; reject ambiguity. |
| Query `a=1&b=2` vs. `b=2&a=1`. | Ordering differs even if backend business logic treats them identically. | If queries are supported, specify exact raw query or deterministic canonical sorting/encoding. **V1 demo rejects queries.** |
| Proxy adds/strips trailing slash. | `/api/orders/` differs from `/api/orders`. | Reject out-of-contract paths; test route matching and filter matching. |
| HTTP/2 `:authority` differs from backend `Host`. | Taking audience from untrusted headers can select wrong service/tenant. | Bind audience to trusted server-side route/ingress config. |
| Servlet context path `/app` prepended to URL. | `getRequestURI()` may include `/app/api/orders`. | Update profile/adapter to match deployment topology; **illustrative code assumes empty context path**. |

**Never take `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Original-URI` directly from the Internet** to reconstruct the canonical request. When forwarded metadata must be trusted, the gateway must strip caller-supplied headers, emit its own metadata, and transmit it over an authenticated/controlled channel such as mTLS, trusted networks, signatures, or authenticated internal context.

### 13.2 Duplicate HTTP Headers

By HTTP rules, **field names are case-insensitive**, whereas Key ID and signed values may be **case-sensitive**:

```http
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
x-key-id: kid_BBBBBBBBBBBBBBBBBBBBBB
```

If the gateway picks the first line while Servlet/backend picks the last line, the server may authenticate one identity and process another. **Reject duplicate signed header field lines at ingress** while still observable, including `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature-Version`, and `X-Signature`. Never assume `request.getHeader(name)` returning a single String proves the inbound header was not duplicated.

### 13.3 Body Hashing and `ContentCachingRequestWrapper`

A common bug:

```java
// WRONG order of operations: wrapper holds no bytes until stream
// is read downstream; reading cache now can return empty.
ContentCachingRequestWrapper wrapper =
        new ContentCachingRequestWrapper(request);
byte[] bytes = wrapper.getContentAsByteArray();
byte[] bodyHash = sha256(bytes);  // likely hash of an empty body
```

Another bug:

```java
// WRONG: read stream, then forward original request to controller.
byte[] signedBody = request.getInputStream().readAllBytes();
verifyHmac(signedBody);
chain.doFilter(request, response); // handler may fail to re-read body
```

This lesson uses a bounded-body wrapper whose `getInputStream()` returns **a fresh stream over the same byte snapshot**. Even so, production must address:

- HTTP transfer framing is stripped by the servlet container before producing body bytes; never sign chunk boundaries.
- `Content-Encoding` is unsupported in V1; never let a proxy silently decompress and sign different bytes.
- Servlet filters preceding Spring Security (logging, form parsing, compression) must not read/mutate the body and alter the snapshot.
- The controller's JSON parser must not interpret a **different** byte stream than the verified byte stream.
- Multipart, large chunked uploads, streaming I/O, or async processing require dedicated designs instead of caching everything in RAM.
- `Content-Length` can be spoofed, absent, or inconsistent with framing; enforce caps by **actual bytes read up to MAX+1**, not just `Content-Length`.
- For sensitive payloads, avoid unnecessary logging of body/hex digests that might aid guessing small values or leak data via telemetry.

### 13.4 HTTP Request Smuggling and Parser Differentials

A request with conflicting `Content-Length` and `Transfer-Encoding`, duplicate headers, invalid header characters, or path ambiguity can be interpreted differently by gateway and backend. **Never try to use HMAC to "patch" inconsistent parsing.** Configure HTTP ingress to reject ambiguous framing and test end-to-end from client → proxy → servlet container.

This is why HMAC verification should run at a **trusted signed-request ingress point** ahead of incompatible transforms, or carry **signed logical request metadata** protected across hops. A filter running inside Spring MVC **cannot inspect every raw wire byte** already processed by a proxy.

### 13.5 Gateway Verifies, Backend Receives Identity

If the gateway verifies HMAC directly, the backend can receive a `VerifiedPrincipal` forwarded by the gateway over an **authenticated service-to-service channel**. However, if the backend is publicly exposed or accepts:

```http
X-Verified-Principal: merchant-admin
```

from the Internet, attackers can impersonate callers without signing HMACs. Therefore:

1. Gateway strips all inbound identity assertion headers from callers.
2. Gateway builds authenticated context only after MAC, key status, timestamp, and nonce checks pass.
3. Downstream metadata is bound to route/audience and protected via mTLS or equivalent mechanisms.
4. Backend verifies the metadata source, blocks direct access, and continues resource authorization.
5. When suspension/revocation occurs at the gateway, propagate state/epoch or enforce checks at the backend per security requirements.

## 14. Abuse Prevention Before HMAC and After Authentication

### Pre-Auth Rate Limiting

Before the verifier knows who the client is, an attacker can send 100,000 requests/s with a legitimate merchant's `X-Key-Id` and invalid `X-Signature`. Deducting **the merchant's quota** before HMAC verification allows an attacker to exhaust that customer's quota (targeted denial of service).

Apply **pre-auth size/connection/IP/global limits** ahead of cryptography, and deduct **per-client business quotas** only after obtaining a verified principal from the Spring Security Context. IP/forwarded chains must come from trusted ingress; legitimate clients sharing NAT can be impacted if IP caps are overly tight.

```text
untrusted X-Key-Id
    -> bounded ingress parsing / preauth admission
    -> exact credential lookup + MAC + time + nonce
    -> trusted clientId/principalId
    -> authorization
    -> per-client/tenant/operation rate limit
    -> idempotency + business
```

If HMAC succeeds yet the request is rate-limited (429) **after claiming the nonce** as in this profile, the nonce has been spent. Client retries must generate a **new nonce, timestamp, and HMAC**, while keeping the business idempotency key for the same operation. You may also need an authenticated-abuse limiter so a client holding a valid secret **cannot flood the replay store with endless fresh nonces while hitting 429s**; this is a capacity-planning trade-off, not just token-bucket tuning.

### Key Enumeration and Timing Side Channels

Looking up an unknown Key ID may finish faster than an HMAC mismatch on an existing ID. Although Key ID is a public identifier, revealing which IDs exist can assist enumeration or DoS. Use **uniform public responses**, bounded inputs, rate limits, and controlled telemetry. If your threat model requires stronger protection against key-existence timing, evaluate **the entire pipeline**; a dummy MAC calculation alone does not guarantee constant time across HTTP/database/network layers.

`MessageDigest.isEqual` avoids stopping a MAC loop at the first differing byte, yet **does not prove the entire verifier is constant-time**, since lookup/state checks and parsing still vary in execution time. Never rely on `String.equals` over full hex signatures as your timing defense.

### Attacker Possessing a Valid Shared Secret

If an attacker steals secret K1, they can mint **fresh timestamps, fresh nonces, and valid MACs**. Replay caches cannot stop this form of impersonation. You need **revocation/rotation**, auditing, alerting, and least-privilege authorization to limit blast radius. TLS protects transport but does not erase secrets leaked from clients, CI, or logs.

## 15. Integration Test Matrix for HMAC in Spring Security

For a security filter, **a unit test returning `Optional.empty()` on bad MAC is insufficient**. You must test **valid MAC with suspended credential**, **valid MAC lacking permissions**, **fresh nonce with expired request**, and **that the filter actually runs before the controller**.

| Test Case | Input / Setup | Expected Outcome |
| --- | --- | --- |
| Happy path | ACTIVE credential, right Key ID/secret, POST target, body, timestamp, nonce | Filter sets authenticated principal; authorization passes; controller receives exact body. |
| Missing Key ID | Omit `X-Key-Id` | 400 malformed; no default secret lookup. |
| Well-formed but unregistered Key ID | Unprovisioned 26-char opaque ID | 401; never try all keys. |
| Key ID with `=`/space/Unicode | Noncanonical Base64URL or invalid format | 400; never auto-correct ID. |
| Key ID differing only in case | Flip case of one char in opaque part | Exact lookup does not alias; fails. |
| Key ID swapped after signing | ID1/K1 signature with header changed to ID2 | 401/MAC mismatch or policy rejection. |
| Base64 secret misused | Client signs using UTF-8 bytes of Base64 text | 401 even though ID exists; must decode secret bytes. |
| Body altered by 1 byte | Signed body A, HTTP body B | 401; controller not entered. |
| Body JSON re-serialized | Client signs compact JSON, proxy pretty-prints JSON | 401; never parse-and-rewrite to "fix" signature. |
| POST request missing body | Empty bytes in body-requiring profile | 400. |
| Body exceeding 1 MiB cap | Large Content-Length or real chunked stream past limit | 413 prior to business execution. |
| `Content-Encoding` added | `Content-Encoding: gzip` header | 400 because V1 profile does not support it. |
| `Content-Type` changed from `application/json` | Send `application/json; charset=UTF-8` when V1 forbids it | 400; never normalize into another profile. |
| Duplicate `X-Key-Id` headers | Two HTTP field lines with differing case | Gateway rejects; Servlet adapter rejects if both visible. |
| Duplicate timestamp headers | Two distinct `X-Timestamp` headers | Reject; never pick first/last. |
| Uppercase hex MAC | `X-Signature` contains `A-F` uppercase | 400 per strict lowercase hex profile. |
| Wrong MAC length | 63 or 65 hex chars, or Base64 instead of hex | 400; no flexible decoding. |
| Unknown signature version | Self-declared `hmac-v0` or `HmacSHA1` | Reject; never downgrade algorithm. |
| Timestamp right at `now-300s` | MAC signed at min boundary | Freshness PASSES if key/nonce policy allows. |
| Stale timestamp `now-301s` | Valid HMAC, too old | 401. |
| Timestamp right at `now+30s` | Valid MAC | Freshness PASSES at inclusive boundary. |
| Timestamp `now+31s` | Valid HMAC, too far in future | 401. |
| Timestamp with milliseconds or `+07:00` offset | Violates canonical UTC V1 | 400; never auto-convert to `Z`. |
| Valid Base64URL nonce already claimed | Replay exact signed request | 401 replay; handler not invoked. |
| Replay across two threads, same credential/nonce | Concurrent verify of two copies of same request | Only one atomic claim succeeds within replay store scope. |
| Nonce store unavailable | Store throws timeout/unknown decision | 503 fail closed. |
| Premature nonce cache eviction | Entry evicted before freshness window ends | Integration test catches replay bug; fix TTL/storage. |
| ACTIVE key and valid HMAC | Valid credentials and scope | Authentication PASSES. |
| SUSPENDED key and valid HMAC | Registry status SUSPENDED | 401; no principal issued. |
| REVOKED key and valid HMAC | Old secret not deleted | 401; never resurrect key. |
| Key before `notBefore` | Signed timestamp arbitrarily chosen | 401 evaluated against **serverNow**. |
| Key past `expiresAt` | Valid MAC and fresh request | 401; key policy overrides HMAC math. |
| Dual-accept rotation | ID1/K1 and ID2/K2 share principal, both ACTIVE | Each Key ID resolves one secret; principal stays stable. |
| After rotation cutoff | ID1 revoked, ID2 active | ID1 FAILS; ID2 can PASS. |
| Valid HMAC, missing authority | Credential has only `orders:read` | **403** from Spring Security authorization. |
| Valid HMAC and authority, cross-tenant resource | Body specifies another merchant | Business authorization denies; never trust self-declared body tenant. |
| Client sends spoofed `X-Verified-Principal` | Unauthenticated header | Never overrides SecurityContext; gateway strips or rejects. |
| Filter accidentally registered twice | Servlet + Spring Security chain | Test catches duplicate verification/replay claim; fix registration. |
| `permitAll` chain intercepts route before HMAC chain | Multiple `SecurityFilterChain`s misordered | Test must catch route auth bypass; fix `@Order` and matchers. |
| Unsigned second request after valid request | Same TCP/session, missing HMAC headers | Must not inherit prior request's authenticated principal. |
| Request A then Request B on same thread pool | A authenticated, B has bad MAC | B's security context must not contain A's principal. |
| Error/async dispatch | Controller throws or runs async | No principal leak, no second nonce claim; sync limits clear. |
| Changed context path | Deploy app under `/service` | Test catches mismatch; update gateway/profile/adapter, never blindly strip prefix. |
| Gateway rewrites query/path | Client signs URI A, backend sees URI B | Reject or verified logical target from trusted gateway metadata. |
| HTTP/1.1 and HTTP/2 | Lowercase names, different `Host`/`:authority` formats | Consistent signed logical semantics; never alter header values. |
| CDN caches private response pre-auth | Different client calls same URL | Never return another principal's response; safe cache policy. |
| Store/crypto provider failure | Registry/KMS/JCA unavailable | 503 or fail-closed policy, no fallback key. |
| Bad HMAC using valid Key ID | High-volume request flood | Blocked by pre-auth abuse controls; never consumes owner's authenticated business budget. |

### Test Fixtures Worth Keeping Stable

A **test-only** fixture file (stored in a separate test project, not the lesson doc) might describe:

```yaml
profile: hmac-spring-v1
method: POST
trustedAudience: https://api.example.test
rawTarget: /api/orders
contentType: application/json
testKeyId: "kid_<valid fixture>"
testSecretHex: "<test-only bytes>"
timestamp: "2026-11-28T10:00:00Z"
nonce: "<valid nonce>"
bodyBytesHex: "<test JSON UTF-8 bytes>"
sha256BodyHex: "<computed expected body hash>"
canonicalRequestHex: "<computed exact bytes>"
expectedHmacHex: "<computed 32-byte MAC>"
```

This is only a **fixture schema template**, not real vector values; never sign placeholders. When writing tests, compute expected bytes independently, fix the `Clock`, and compare **exact canonical hex** between client and verifier to catch discrepancies in line breaks, encoding, method/target, header values, or body.

## 16. Debugging 401/403 Errors Without Leaking Secrets

| Symptom | Possible Cause | Safe Diagnostic Method |
| --- | --- | --- |
| Every request returns 401. | Key IDs not provisioned; demo registry starts empty; client uses wrong secret. | Check registry identity, state, and golden fixtures using **test secrets**. |
| Fails only on staging, works locally. | Proxy URI rewrite, context path, Content-Type, clock skew, or wrong key inventory. | Use redacted HTTP test traces; compare canonical byte fixtures and trust boundaries. |
| MAC passes in unit tests but API returns 400. | Duplicate/missing header, noncanonical timestamp, unsupported query or content encoding. | Check strict pre-HMAC protocol validation and actual field lines. |
| API returns 401 when re-signing an old request. | Reused nonce or stale timestamp; signature changed yet nonce stayed the same. | SDK must generate a new nonce per attempt; inspect shared replay cache and fixed-clock tests. |
| Some requests return 401 after rollout. | Key rotation, nodes holding stale registry, clock skew, or revocation cache lag. | Break down metrics by credential generation and region; inspect propagation and clocks. |
| MAC PASSES but API returns 403. | Principal lacks `orders:write` or resource authorization failed. | Inspect server-side authorities and method/URL security rules. |
| Controller sees an empty body. | Filter read `request.getInputStream()` and passed the original request downstream. | Use a bounded replayable wrapper; test body equality. |
| Controller sees JSON differing from signed bytes. | Middleware/proxy transformed body or parser differential. | Capture exact signed body snapshot; never re-serialize to verify. |
| Valid requests are intermittently rejected as replays. | Double-registered filter, proxy retries re-sending same nonce, duplicate traffic. | Inspect filter chain order, duplicate registration, and request IDs. |
| Requests to another route reach controller without HMAC. | Misconfigured `securityMatcher`/`requestMatchers`/`@Order` or gateway bypass. | Test **every URL + method** and the catch-all deny rule. |
| 401 response looks wrong. | Custom filter threw exception ahead of `ExceptionTranslationFilter`. | Call `AuthenticationEntryPoint` directly or adjust filter design. |
| Missing `Authentication` in async task. | Thread-local context was not propagated. | Use proper Spring Security context propagation; never copy secrets. |
| 503 whenever secret manager flickers. | Backend cannot verify key/nonce. | Fail closed, alert on dependency, maintain safe runbooks/retries; never use a default secret. |

### What Must Never Be Logged

```text
DEBUG HMAC_SECRET=...
DEBUG expectedSignature=...
DEBUG privateKeyOrSharedSecretFromVault=...
ERROR requestBody=... (payment, password, PII)
INFO  Authorization: ... (credentials/tokens)
```

Even revealing "this credential exists" helps enumeration. Log controlled **internal reason codes**, operation/route, request ID, latency, anonymized internal credential IDs, policy versions, replay decisions, and per-region metrics. Public responses should use generic errors, avoiding expected MACs or secret manager paths.

### Metrics Worth Tracking

| Metric | Operational Value |
| --- | --- |
| `hmac_auth_success_total` | Verified requests, broken down by route/profile/client tier with bounded cardinality. |
| `hmac_auth_failure_total` | Format errors, unknown Key ID, bad MAC, inactive key, stale/replay grouped by internal codes. |
| `hmac_canonicalization_mismatch_test` | Cross-SDK/gateway regression tests against golden fixtures. |
| `hmac_key_state_version_lag` | Propagation lag of key revocation/rotation to verifiers. |
| `hmac_replay_claim_latency` / errors | Signal of slow or unreliable shared nonce store. |
| `hmac_crypto_latency` | CPU/digest/HmacSHA256 cost; pre-auth DoS indicator. |
| `http_body_rejected_oversize_total` | Bodies rejected at size limit before caching/MAC computation. |
| `spring_security_403_total` | Authenticated yet lacking authority; must be separated from HMAC errors. |
| `gateway_header_parser_differential_total` | Incompatible header/URI/body transformations. |
| `hmac_filter_double_invocation_test` | Test detecting duplicate filter execution/abnormal dispatches when config changes. |

Never attach raw signatures, secrets, or PII to metric labels; bound cardinality. If Key IDs must be correlated to merchants, use privileged internal tooling rather than public logs.

## 17. Hands-On Exercises

### Exercise A — From HMAC Verifier to Spring Security Context

You have a Java service checking:

```java
if (MessageDigest.isEqual(expectedMac, receivedMac)) {
    return true;
}
```

Migrate the design to Spring Security by:

1. Defining `VerifiedHmacPrincipal` holding `clientId`, `principalId`, and `credentialId` **from the registry**.
2. Creating an `Authentication` with appropriate authorities after MAC/time/nonce PASS.
3. Placing the token into `SecurityContextHolder` and passing the request to `AuthorizationFilter`.
4. Applying `hasAuthority("orders:write")` to `POST /api/orders`.
5. Ensuring invalid-MAC requests **never create** an authenticated token, and requests lacking authority receive **403**.

**Open question:** why is putting Key ID or raw `X-Client-Id` directly into `Authentication.getPrincipal()` prior to MAC wrong?

### Exercise B — Body Consumed Before Controller

A filter calls `request.getInputStream().readAllBytes()` to compute SHA-256 and then `chain.doFilter(request, response)`. The controller has `@RequestBody Order order` and receives an empty body.

Fix this using a wrapper with a **body-size cap**, replayable stream/reader, and verification over the byte snapshot. Test that two JSON representations of the same data differing in whitespace yield different signatures under a raw-body-bytes profile. State the wrapper's limitations under Servlet async/multipart/streaming.

### Exercise C — AuthenticationEntryPoint and ExceptionTranslationFilter

A custom HMAC filter is added `before UsernamePasswordAuthenticationFilter`. When MAC fails, the filter throws `BadCredentialsException`, yet the API returns 500 instead of 401 JSON.

Do the following:

- Determine the position of `ExceptionTranslationFilter` relative to the custom filter.
- Update the filter to call `AuthenticationEntryPoint.commence(...)` or use verified failure handling.
- Distinguish **400 malformed**, **401 invalid authentication**, **403 authorization denied**, and **503 dependency failure**.
- Write a MockMvc test proving `SecurityContext` is not set when MAC fails.

### Exercise D — Key Rotation with Two Secrets, One Principal

```text
Key ID1 -> K1 -> principal merchant-a -> ACTIVE
Key ID2 -> K2 -> principal merchant-a -> ACTIVE
```

Implement exact-lookup `CredentialRepository` and integrate it into the verifier. During overlap, clients can sign new requests with ID1/K1 or ID2/K2. After retirement, ID1 is revoked while ID2 remains active. Verify that:

1. K2 is never tried when a request declares ID1 and the MAC under K1 fails.
2. Swapping `X-Key-Id` mid-flight while keeping the old MAC is rejected.
3. Principal and business idempotency remain stable across rotation.
4. Revoked ID1 is rejected even when a client generates a mathematically valid MAC.

### Exercise E — Timestamp, Nonce, and Retry Idempotency

Given `MAX_AGE=300s`, `FUTURE_SKEW=30s`, and an atomic nonce store. A client sends an order-creation POST; the server finishes processing, yet the client never receives the response. The client retries 5 seconds later.

Design the flow so that:

- The retry carries a **new timestamp, new nonce, and new signature**.
- Business `Idempotency-Key` stays unchanged for the logical order and is signed under an **appropriate signature profile** if included in the contract.
- A second order is not created if the first attempt already committed.
- If the replay cache is unavailable, the business handler is never called.
- If a request is rate-limited after the nonce is claimed, the new attempt never reuses the 429 request's nonce.

### Exercise F — Proxy Rewrite Breaks the MAC

The client signs `POST /api/orders`, yet the gateway rewrites the request to `POST /internal/orders` before reaching the Servlet; the backend verifier calls `getRequestURI()`.

Explain:

1. Why do client and server canonical bytes differ?
2. Options: verify at the gateway prior to rewrite, or forward a protected trusted original target.
3. Why shouldn't client-sent `X-Original-URI` be trusted?
4. Which tests must run across HTTP/1.1, HTTP/2, encoded paths, duplicate headers, and body transformations?
5. If choosing to support queries as well, how must canonical query encoding/ordering be defined?

### Exercise G — Two SecurityFilterChains

An application uses HMAC for `/api/integrations/**` and bearer tokens for `/api/users/**`, alongside a general `permitAll` chain. Arrange matchers/`@Order` so no request reaches a protected route without traversing the right chain.

Test with requests:

```text
POST /api/integrations/orders with valid HMAC only
POST /api/integrations/orders with invalid HMAC + valid Bearer token
GET  /api/users/me with valid Bearer token
GET  /api/users/me with only HMAC headers
POST /api/integrations/orders with no auth headers
```

Explain when multiple authentication mechanisms can be accepted on one route and why you must **never silently fall back** to another mechanism if the goal is HMAC-only.

### Exercise H — Credential Suspension Occurs Mid-Request

The verifier reads `ACTIVE rev12` and MAC PASSES, yet a security operator suspends the credential to `SUSPENDED rev13` right before the controller commits payment.

Distinguish **admission-time** and **execution-time** policies. Design policy revision rechecks, fencing, or transaction boundaries if the product must guarantee no side effect **begins after suspension commits**. Explain why checking state twice does not by itself prove global atomicity.

### Exercise I — Proving No Double Filter Registration

The team adds `@Component` to `HmacAuthenticationFilter` while still calling `http.addFilterBefore(hmacFilter, ...)`. Valid requests begin failing intermittently as replays.

Describe the likely cause: the filter runs in both **the servlet container chain** and **the Spring Security chain**, claiming the nonce twice. Fix it with **a single registration path** or `FilterRegistrationBean#setEnabled(false)` if the filter must be a bean. Write a test counting verifier invocations and ensuring **one signed HTTP attempt is verified/claimed strictly per contract**.

### Exercise J — Migrating from Servlet to WebFlux

The API migrates from Spring MVC to WebFlux. Explain why `HttpServletRequestWrapper` and `OncePerRequestFilter` cannot be copied verbatim into `SecurityWebFilterChain`. Propose how to design body buffering/streaming under reactive semantics, backpressure, context propagation, async replay stores, and security exceptions while preserving **the exact canonical HMAC contract** at the logical HTTP message level.

## 18. HMAC Implementation Checklist in Spring Security

### Signature Protocol and Credential Management

- [ ] A published **signature profile/version** exists: method, canonical URI/query, signed header list, body digest, encoding, separators, final newline policy, and HMAC algorithm.
- [ ] Key ID is a **case-sensitive** public identifier with explicit grammar/length/canonical Base64URL; never the secret.
- [ ] Key ID is signed in the canonical request and maps **exactly** to one credential record.
- [ ] Secret key bytes are provisioned securely from CSPRNG/provisioning; if stored as Base64, decode before `Mac.init`.
- [ ] HMAC-SHA256 uses `javax.crypto.Mac`, `SecretKeySpec`, and proper `byte[]`; no custom crypto algorithms.
- [ ] Never reuse mutable `Mac` across threads; compute expected full 32-byte MAC and compare with `MessageDigest.isEqual`.
- [ ] Credential policy covers `ACTIVE`/`SUSPENDED`/`REVOKED` states, time validity, audience, operation, allowed profiles, principal/scopes, and rotation.
- [ ] Never fall back to a default secret or try all secrets on MAC mismatch.
- [ ] A new key gets a new Key ID; rotation/retirement/revocation are updated and audited with appropriate cache invalidation.
- [ ] On key compromise, revoke/rotate rather than merely extending the timestamp window or resetting the nonce cache.

### Spring Security Filter and Identity

- [ ] Use `SecurityFilterChain` and place the filter **before authorization**, verifying real order when multiple chains/providers exist.
- [ ] Filter is not auto-registered twice in the servlet container and security chain; if a filter bean is used, control `FilterRegistrationBean`.
- [ ] `OncePerRequestFilter` has an accurate **`shouldNotFilter`** matching routes, tested across all method/path variants; catch-all policy denies unsupported routes.
- [ ] Each request is verified before creating an authenticated `Authentication`; principal and authorities come from **server metadata**.
- [ ] Never store raw secrets in `SecurityContext`, `Authentication.getCredentials()`, MDC/logs, or responses.
- [ ] Use `SecurityContextHolder.createEmptyContext()`, set `Authentication`, and handle cleanup/context propagation properly.
- [ ] Use `AuthenticationEntryPoint` for authentication failures and `AccessDeniedHandler` for authorization failures; early custom filters **handle their own exceptions** appropriately.
- [ ] Enforce `hasAuthority`/method security and **resource ownership checks**; valid HMAC alone does not grant all permissions.
- [ ] Apply stateless session policy; never let cookies/sessions bypass signing new requests.
- [ ] Never disable CSRF on browser cookie chains simply because a separate HMAC API chain can disable it; separate CORS from authentication.

### Body, HTTP Parsing, and Proxies

- [ ] Ingress blocks malformed HTTP framing, duplicate signed header field lines, header normalization differentials, and request smuggling before Servlet loses raw wire details.
- [ ] HMAC verifier receives **the exact same canonical method/target/headers/body bytes** as the client signer; gateway rewrites follow an explicit contract.
- [ ] Trusted audience/route comes from server/ingress configuration, never caller-controlled `Host`/`X-Forwarded-Host`.
- [ ] Bounded body buffering enforces an actual upper size cap **while reading bytes**, not solely via `Content-Length`.
- [ ] Controller reads the exact **verified body snapshot**; never pass the original request forward after the filter consumes the input stream.
- [ ] If using `ContentCachingRequestWrapper`, understand when the cache is populated and stream replay limits; never hash empty cached bytes as the HMAC body.
- [ ] Explicit decisions exist for compression, multipart, query canonicalization, path encoding, context path, streaming, and Servlet async.
- [ ] Test HTTP/1.1/HTTP/2, proxy path/query rewrites, mixed-case duplicate headers, forwarded metadata, and body transforms.

### Replay, Operational Errors, and Integration Tests

- [ ] Timestamp is parsed as strict canonical UTC; server clock checks inclusive freshness bounds and independent credential validity.
- [ ] Fresh CSPRNG nonce per HTTP attempt, strict encoding, and **atomic shared replay claim + sufficiently long TTL**.
- [ ] Claim nonce only after HMAC/policy/time pass; replay store failures or unknown claim outcomes must fail closed.
- [ ] Client retries never reuse old nonces/signatures; business idempotency key remains stable per logical operation under an appropriate contract.
- [ ] Pre-auth size/global/IP abuse limits shield the verifier before key lookup/crypto; per-client quotas apply only after verified identity.
- [ ] Timeouts/alerts exist for credential registry, KMS/HSM, replay store, crypto provider, and security config changes; never fall back to unauthenticated access.
- [ ] Responses distinguish malformed, unauthenticated, unauthorized, and dependency errors without leaking secret/key-enumeration details.
- [ ] Never cache private authenticated responses under a shared URL across principals.
- [ ] Logging/metrics redaction: no raw secrets, expected MACs, full signatures, or sensitive bodies/PII.
- [ ] Unit tests for HMAC/golden fixtures, MockMvc filter/context/authorization, end-to-end proxy tests, and concurrent nonce tests are all in place.
- [ ] Test key rotation, revocation/suspension, wrong audience/route, multi-client identities, and principal/credential mapping.
- [ ] Production workloads requiring strict suspension cutoffs enforce state epochs/fencing/transaction guarantees rather than a single pre-check.
- [ ] Recognize that demo in-memory stores **lack distributed consistency/durability** and must be replaced before production.

## 19. Summary

Spring Security **does not automatically generate a standard HTTP HMAC protocol** simply because `spring-boot-starter-security` is enabled. Implementers need **a byte-for-byte signing contract** between client and server, a `CredentialRegistry` to select the exact shared secret, timestamp and nonce for anti-replay, and an HMAC authentication filter/provider attaching results to the **Spring Security Context**.

In the Servlet stack, `OncePerRequestFilter` can perform verification ahead of `AuthorizationFilter`, provided you handle **filter ordering**, `AuthenticationEntryPoint` when placed before `ExceptionTranslationFilter`, **bounded body buffering**, what `HttpServletRequest` sees behind a proxy, session/async contexts, and the risk of double filter registration. Once authentication succeeds, Spring Security uses **server-derived principal/authorities** for authorization; business logic must still enforce resource ownership and idempotency.

**Key takeaway:** **HMAC proves the request was signed with the right secret and that the signed bytes did not change; Spring Security brings that outcome into its authentication/authorization system, yet does not replace credential lifecycles, anti-replay, gateway trust boundaries, or business authorization.** Every request must be verified against the exact profile and credential, with no secret or weak-algorithm fallbacks, without treating self-declared Key IDs as identities, and without letting the controller process a body different from the signed body.
