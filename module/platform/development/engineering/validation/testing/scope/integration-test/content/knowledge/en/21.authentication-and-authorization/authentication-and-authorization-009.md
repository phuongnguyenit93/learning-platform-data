# Verifying Error Codes and Preventing Information Leaks Through Responses

> **Chapter:** Authentication and Authorization  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

## Learning Objectives

After completing this lesson, you can:

1. Properly distinguish **401 Unauthorized**, **403 Forbidden**, **404 Not Found**, and adjacent status codes based on **authentication**, **authorization**, resource existence concealment, and business contracts.
2. Design **safe error responses** with machine-readable error codes that never leak tokens, passwords, user info, table names, SQL, exception stack traces, or internal system details.
3. Explain the roles of **WWW-Authenticate**, Bearer tokens, **OAuth2 Resource Server**, signature/issuer/audience/expiration checks, scopes, and tenant ownership.
4. Design tests to catch **user enumeration**, **resource enumeration**, unintended response differences, timing leaks, and authorization gaps in nested queries or multi-tenant resources.
5. Use **JUnit Jupiter, Spring Security, Spring TestContext, MockMvc, and PostgreSQL Testcontainers** to test real tokens, real filter chains, real databases, and post-request state for permitted and rejected requests.
6. Distinguish **@WithMockUser/jwt()** tests from tests verifying **JWT signatures/claims**; avoid false positives caused by bypassing the authentication layer.
7. Build test matrices for error branches, standardize fixtures, cleanup, logs/traces, and run stably in CI without exposing secret data.

## 1. Why Are Error Codes and Response Bodies Part of Security?

Consider an Inventory Service API:

~~~http
GET /api/stocks/SKU-42
Authorization: Bearer eyJ...
~~~

Two accounts in **tenant-A** and **tenant-B** both have permission to view stock within their own tenant. `SKU-42` exists in `tenant-A`. If a `tenant-B` user calls the API for that SKU, what should the server return?

A careless implementation returns:

~~~json
{
  "error": "Access denied",
  "detail": "SKU-42 belongs to tenant-A, owner=user-1883"
}
~~~

Even though the system **did not return stock quantities**, the response leaked **SKU existence**, **owning tenant**, and **user ID**. An attacker can probe thousands of SKUs to map another tenant's catalog.

Another defect: a token expires and the server returns a raw stack trace:

~~~text
org.springframework.security.oauth2.jwt.JwtValidationException:
JWT expired at 2026-11-15T03:22:11Z
subject=admin@example.internal, kid=prod-key-2
at com.example.inventory.security.JwtVerifier...
~~~

This response reveals code structure, identities, operational details, and potentially secrets. **Returning the right HTTP status is necessary but insufficient**: **body, headers, timing, and differences across error branches** can all disclose information.

### 1.1. Three mandatory questions before writing tests

- **Who is calling?** Is the request authenticated, and is the token valid?
- **What may they do?** Do they hold the scope/role/rights on a resource in the right tenant?
- **What is the client permitted to learn from errors?** Should they know a resource exists? Should they learn whether an email account is registered?

Integration tests must simultaneously verify **access decisions**, **response contracts**, and **zero side effects** upon denial.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Security filter chain]
    B --> C{Valid token?}
    C -->|No| D[401 + safe public message]
    C -->|Yes| E{Permitted on endpoint?}
    E -->|No| F[403 per policy]
    E -->|Yes| G[Controller / Service]
    G --> H{Resource belongs to tenant?}
    H -->|No| I[Generic 404: do not disclose existence]
    H -->|Yes| J[(PostgreSQL)]
    J --> K[2xx or normalized business error]
~~~

This diagram shows **one illustrative policy**, not a rule that "every app must return 404 when a resource is out-of-tenant." Some APIs intentionally return 403 for known resources; what matters is that policy is **deliberate, consistent, and tested**.

## 2. 401, 403, 404: Three Meanings Easily Conflated

### 2.1. 401 Unauthorized actually requests authentication

Despite its historical name **Unauthorized**, HTTP **401** normally means the client **has not supplied valid authentication credentials** for a protected resource. Examples:

- Omitting the `Authorization` header when Bearer auth is required.
- Sending a JWT with an invalid signature.
- Sending an expired or not-yet-valid JWT.
- Sending a token whose issuer or audience mismatches the resource server.

Illustrative response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required",
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

Per HTTP authentication frameworks, a **401** response should carry **WWW-Authenticate** with a matching challenge. For OAuth2 Bearer, the challenge may carry **realm**, or **error="invalid_token"** when a token is invalid; yet **never send granular technical causes**, internal timestamps, claim values, or secrets.

### 2.2. 403 Forbidden: authenticated yet disallowed

A user has a valid JWT holding only **inventory.read** and calls an endpoint requiring **inventory.write**:

~~~http
POST /api/stocks/SKU-42/reserve
Authorization: Bearer <valid-read-only-token>
Content-Type: application/json

{"quantity": 2}
~~~

Illustrative outcome:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

In Bearer-token flows, insufficient scope can add **error="insufficient_scope"** to **WWW-Authenticate** per RFC 6750. Never dump all roles, sensitive scopes, or internal policy details into the body merely to "help clients debug."

### 2.3. 404 Not Found can conceal resource existence

In a multi-tenant API:

~~~text
Stock SKU-A exists in tenant-A.
Token from tenant-B holds scope inventory.read.
GET /api/stocks/SKU-A
~~~

When policy dictates **not confirming existence of another tenant's resource**, a generic 404 fits:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found",
  "code": "RESOURCE_NOT_FOUND"
}
~~~

When `tenant-B` requests a **genuinely non-existent** SKU, the response must show **no useful observable difference** from the `tenant-A` SKU case: same status, same error code, same public message, and no fields like **ownerTenant** or **exists=true**.

**404 does not replace 401.** On endpoints requiring authentication, requests **missing a token** should still get 401 before evaluating resources. Returning 404 for every anonymous request is a specialized policy, not a standard default.

### 2.4. Access decision table

| Condition | Typical chosen status | Illustrative public code | May data leak? |
|---|---:|---|---|
| Missing Bearer token | **401** | AUTHENTICATION_REQUIRED | No resource or claim disclosed |
| Corrupted signature / expired token | **401** | AUTHENTICATION_REQUIRED | No granular crypto cause disclosed |
| Valid JWT, missing scope | **403** | ACCESS_DENIED | No sensitive scopes/roles listed |
| Valid JWT, valid scope, other tenant | **404** per sample policy | RESOURCE_NOT_FOUND | No other-tenant resource disclosed |
| Valid JWT, valid scope, absent SKU | **404** | RESOURCE_NOT_FOUND | No internal tenant/ID disclosed |
| Valid JWT, matching scope and tenant | **200** | No error | Returns only permitted fields |

**Do not test only "403 differs from 401."** Verify **WWW-Authenticate**, body, caching headers, DB state, and cases exploitable for resource probing.

## 3. Other HTTP Status Codes Still Matter in AuthN/AuthZ Flows

| Status | Meaning in sample API | What to avoid |
|---|---|---|
| **400 Bad Request** | Malformed JSON, wrong input types, or validation failures | Echoing back sensitive submitted values |
| **401 Unauthorized** | Not validly authenticated | Returning 403 on mere missing credentials unintentionally |
| **403 Forbidden** | Not permitted for the operation | Listing internal policies/roles or owner data |
| **404 Not Found** | Absent resource or intentional existence concealment | Differing responses for absent vs. foreign resources |
| **405 Method Not Allowed** | HTTP method unsupported on route | Inconsistently mixing method errors with access control |
| **409 Conflict** | Business state, version, or idempotency conflict | Calling every conflict "access denied" |
| **415 Unsupported Media Type** | Unsupported `Content-Type` | Returning deserializer stack traces |
| **422 Unprocessable Content** | Syntactically valid yet semantically unprocessable per contract | Mixing 400/422 inconsistently across clients |
| **429 Too Many Requests** | Rate limit / anti-brute-force when used by policy | Revealing which accounts exist via rate-limit differences |
| **500 Internal Server Error** | Unexpected technical failure | Putting `SQLException`, JWT secrets, or stack traces in bodies |
| **502/503/504** | Gateway/dependency unavailable or timed out per topology | Telling clients "wrong database password" |

There is no single mandatory global status for every business validation failure. For instance, **quantity=0** can be **400** under Bean Validation while **insufficient stock** can be **409**. What matters is a **consistent contract** and testing at the exact layer producing each error.

### 3.1. 401 does not mean "resource does not exist"

With a valid token and a non-existent SKU, returning **401** simply because the DB query found no row is semantically wrong. Clients wrongly assume they must re-authenticate; retrying credentials will never fix it.

### 3.2. 403 does not substitute for all business errors

Only 1 unit remains in stock while an authorized user requests 2 units: return **409 OUT_OF_STOCK** or the matching business error, never **403 ACCESS_DENIED**. If everything returns 403, frontends cannot separate **missing permissions** from **resource conflicts**.

### 3.3. When 429 becomes an account-probing channel

If login returns 429 only for existing emails while absent emails always return 401, attackers can enumerate registered addresses. Rate-limiting policies should key on appropriate signals (IP, client, normalized identifier, risk context) **without turning HTTP responses into an identity oracle**.

### 3.4. Rate limiting is not authorization

An over-quota request may get **429**, which proves nothing about resource access rights. When authentication, authorization, and throttling coexist, **middleware order** determines which status fires first; test according to your threat model rather than assuming 429 always follows 403.

## 4. Standardizing Error Responses with Problem Details

### 4.1. Error contract for HTTP JSON APIs

RFC 9457 defines **Problem Details for HTTP APIs**, typically using media type **application/problem+json**. Standard fields include:

| Field | Role | Example |
|---|---|---|
| **type** | URI identifying problem type; defaults to **about:blank** | **about:blank** |
| **title** | Short, relatively stable summary | **Forbidden** |
| **status** | Matching HTTP status code | **403** |
| **detail** | Public explanation for this occurrence | **You are not allowed to perform this operation** |
| **instance** | Occurrence identifier; optional | **/api/stocks/SKU-42** (consider privacy) |
| **code** | Application-specific machine-readable extension | **ACCESS_DENIED** |
| **traceId** | Support/observability extension when permitted by policy | Random correlation ID, never a session token |

**code** is not mandatory in RFC 9457; it is an application extension contract. Published client error codes should remain **stable across wording changes** with clear schemas and documentation.

~~~json
{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

Avoid letting **instance** echo query strings carrying access tokens, user emails, or sensitive parameters; some frameworks populate request paths automatically—audit both URLs and reverse proxy logging.

### 4.2. Bodies must never dump `exception.toString()`

Unsafe example:

~~~java
@ExceptionHandler(Exception.class)
ResponseEntity<String> unsafe(Exception ex) {
    return ResponseEntity.status(500).body(ex.toString());
}
~~~

Exceptions can expose:

- SQL statements, table/column names, JDBC URLs.
- JWT contents, usernames/emails, request payloads.
- Internal addresses, hostnames, ports, cluster/namespace names.
- Class/package names, stack traces, library versions.
- Validation details echoing **rejectedValue** on sensitive fields.

Log technical failures to **server-side logs** with redaction and access control—never copy them verbatim into public response bodies.

### 4.3. Error codes are more stable than raw messages

A frontend can branch on:

~~~text
AUTHENTICATION_REQUIRED → prompt to sign in
ACCESS_DENIED           → show permission denied notice
RESOURCE_NOT_FOUND      → show not found screen
INVALID_REQUEST         → prompt to fix input
OUT_OF_STOCK            → choose a smaller quantity
INTERNAL_ERROR          → show safe retry prompt
~~~

Assert **status + code + security invariants** rather than matching full English prose unless exact wording is contracted. Localization can translate **detail** while **code** stays constant.

### 4.4. Headers can also leak or cache sensitive data

On responses carrying sensitive info or security errors, review:

- **Cache-Control: no-store** instructing caches not to store the response.
- **WWW-Authenticate** matching 401/Bearer challenges.
- **Content-Type: application/problem+json** when emitting Problem Details.
- **Set-Cookie**: never issue unintended tokens/cookies on error responses.
- **Access-Control-Allow-Origin/Allow-Credentials**: CORS must never combine **\*** with credentials improperly.
- **Location/Refresh/redirect target**: never echo open redirects or tokens in URLs.
- **X-Request-Id/traceparent**: correlation metadata free of credentials and PII.

**Cache-Control is defense-in-depth**, not an authorization substitute. A misconfigured CDN/proxy can still leak data if its cache key ignores tenant or `Authorization`.

## 5. Information-Leak Channels to Include in the Threat Model

### 5.1. Resource enumeration via status and body

An attacker guesses sequential SKUs:

~~~text
SKU-0001 → 404 RESOURCE_NOT_FOUND
SKU-0002 → 403 YOU_ARE_NOT_THE_OWNER
SKU-0003 → 404 RESOURCE_NOT_FOUND
~~~

The contrast between **403** and **404** reveals `SKU-0002` exists under another owner even without an owner ID in the body. When the policy is **conceal existence**, **forbidden resources** and **absent resources** must be indistinguishable in public outputs as far as practical.

In a consistent model, do not stop at returning 404 in the controller; **filter data queries by tenant too**. Running **findBySku(sku)** first and checking tenant in Java can introduce differences in timing, logs, or entity-loading errors. Filtering with **WHERE tenant_id = :tenant AND sku = :sku** sets a cleaner boundary.

### 5.2. User enumeration via login, registration, and password reset

These two responses form an identity oracle:

~~~json
{"code":"EMAIL_NOT_REGISTERED","detail":"No account for alice@example.com"}
~~~

~~~json
{"code":"WRONG_PASSWORD","detail":"Password does not match for alice@example.com"}
~~~

Testing millions of emails reveals registered accounts. On sensitive login endpoints, unify public messaging such as **"Invalid credentials"** for both unknown usernames and wrong passwords; on password-reset requests, return a uniform response like **"If the account exists, instructions will be sent."**

Never confuse **uniform responses** with permitting brute-force attacks: still enforce rate limiting, lockout/risk controls, auditing, and attack alerting—without letting those controls themselves reveal account existence.

### 5.3. Headers, redirects, cookies, and trace metadata

Look beyond JSON bodies:

- **Location: /users/actual-internal-id** leaks identities in redirects.
- **WWW-Authenticate** containing overly detailed JWT parser exceptions.
- **Set-Cookie** emitted on failed authentication unintentionally.
- **Retry-After** or rate-limit headers varying by whether an account exists.
- **X-Debug-Error**, **Server**, **X-Powered-By**, or stack-trace headers exposing stack/environment.
- Errors echoing **Authorization: Bearer ...** in bodies or header logs.

In integration tests, assert **both headers and bodies**; when gateways/proxies sit in front, also test through the **public ingress** rather than MockMvc alone.

### 5.4. Timing and response size

Even with identical status and body, **response latency** can differ significantly if the "user exists" branch runs a CPU-heavy password hash while the "absent user" branch returns immediately. Similarly, cross-tenant queries might trigger expensive joins absent on missing rows.

You cannot prove **zero timing leaks** with a single JUnit assertion like "time difference < 1 ms" on noisy CI runners. Instead:

1. Identify probeable resources and their sensitivity.
2. Eliminate obvious gaps, such as running a dummy password verification when a user does not exist per auth design.
3. Evaluate latency distributions across many samples in a controlled measurement environment.
4. Combine with rate limiting, anti-abuse, and anomaly alerting.
5. Never insert random delays as a substitute for sound design; adding **Thread.sleep** invites DoS and leaves statistical signals intact.

Functional integration tests verify **indistinguishable status/body/headers**, while rigorous timing evaluation belongs in a dedicated statistical workload suite.

### 5.5. Validation errors can expose `rejectedValue`

A response like:

~~~json
{
  "field": "password",
  "rejectedValue": "UserTypedSecret123!",
  "message": "Password is too short"
}
~~~

leaks the user's password. Similarly, access tokens, reset tokens, API keys, OTPs, or PII submitted in JSON can be echoed back by automatic validation formatters.

When reporting field errors, emit only **allowlisted field names** and **safe validation codes**—never echo rejected values or stack traces.

## 6. Sample Design: Multi-Tenant Inventory API with JWT Bearer

To test the entire integration path, build a Spring Boot app with:

- **GET /api/stocks/{sku}** to read stock levels.
- **POST /api/stocks/{sku}/reserve** to decrement stock.
- Spring Security OAuth2 Resource Server verifying **JWT Bearer** via **signatures and claim validators**.
- Method security enforcing **SCOPE_inventory.read** or **SCOPE_inventory.write**.
- Verified JWT **tenant_id** claim driving policy; every SQL query filters by tenant.
- PostgreSQL with **PRIMARY KEY (tenant_id, sku)** and **CHECK (available >= 0)**.
- Errors formatted as **application/problem+json** with safe **code** values and no owning tenant disclosed.
- JUnit / Spring TestContext / MockMvc running through the security filter chain against Testcontainers DB.

~~~mermaid
flowchart TD
    H[Client Bearer JWT] --> F[SecurityFilterChain]
    F --> V[JwtDecoder: signature / exp / iss / aud]
    V --> A[Scope + tenant policy]
    A --> C[Controller]
    C --> S[Inventory service @Transactional]
    S --> P[(PostgreSQL Testcontainers)]
    F -. 401 / 403 .-> E[Public Problem Details]
    S -. 404 / 409 .-> E
    E --> R[No tenant, SQL, token, or exception leaked]
~~~

### 6.1. API contract

| Request | Permission | Expected outcome |
|---|---|---|
| GET existing SKU in token's tenant | `inventory.read` | **200** with **sku/available**, no `ownerTenant` |
| GET without token | Any | **401**, `WWW-Authenticate` and generic Problem Details |
| GET with bad-signature/expired/wrong-audience token | Any | **401**, no token internals disclosed |
| GET valid token lacking `inventory.read` | No read | **403** |
| GET from `tenant-B` for `tenant-A` SKU | `inventory.read` | **404**, identical to absent SKU |
| GET genuinely non-existent SKU | `inventory.read` | **404**, identical public body |
| POST `quantity=2` with valid tenant/scope | `inventory.write` | **200** and DB decrements by 2 |
| POST missing `inventory.write` | Read only | **403**, zero DB mutation |
| POST `quantity=0` | `inventory.write` | **400 INVALID_REQUEST**, DB unchanged |
| POST quantity exceeding available | `inventory.write` | **409 OUT_OF_STOCK**, DB unchanged |

This is an illustrative policy for the tests below. If a real API uses 201/204 for commands or 422 for validation, update both contract and tests consistently rather than copying statuses blindly.

### 6.2. PostgreSQL schema via migration

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL
        CONSTRAINT chk_inventory_stock_nonnegative
        CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE INDEX idx_inventory_stock_sku
    ON inventory_stock(sku);
~~~

**PRIMARY KEY (tenant_id, sku)** lets multiple tenants share identical SKU strings. Any service query filtering only by `sku` without `tenant_id` risks reading the wrong tenant's stock. Tests must seed **two tenants sharing the same SKU** so missing tenant filters fail loudly.

**idx_inventory_stock_sku** is merely an example table-wide SKU index. In tenant-scoped APIs, the primary-key index leading with `tenant_id` already serves primary queries; a separate `sku` index adds write overhead and should only exist if real workloads need it. Indexes never replace authorization.

### 6.3. Public DTO omitting private fields

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

record StockResponse(String sku, int available) {}

record ReserveRequest(
    @Min(1) @Max(100) int quantity
) {}

class ResourceNotFoundException extends RuntimeException {
    ResourceNotFoundException() {
        super("Resource not found"); // Contains no owner/tenant ID.
    }
}

class InsufficientStockException extends RuntimeException {
    InsufficientStockException() {
        super("Insufficient stock");
    }
}
~~~

**Never return raw JPA entities or JDBC rows** containing tenant IDs, costs, audit columns, user IDs, or private metadata. The sample DTO exposes only **sku** and **available**. Even on HTTP 200 successes, authorization must bound response fields.

### 6.4. Service enforcing tenant authorization directly in SQL

~~~java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryService {
    private final JdbcTemplate jdbc;

    InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    StockResponse findStock(String tenantId, String sku) {
        List<StockResponse> rows = jdbc.query(
            """
            SELECT sku, available
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            (rs, index) -> new StockResponse(
                rs.getString("sku"),
                rs.getInt("available")
            ),
            tenantId, sku
        );
        return rows.stream().findFirst()
            .orElseThrow(ResourceNotFoundException::new);
    }

    @Transactional
    public StockResponse reserve(
            String tenantId, String sku, int quantity) {
        int affected = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            quantity, tenantId, sku, quantity
        );

        if (affected == 1) {
            return findStock(tenantId, sku);
        }

        // Intentionally scoped strictly to the verified tenant.
        Integer count = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenantId, sku
        );
        if (count == null || count == 0) {
            throw new ResourceNotFoundException();
        }
        throw new InsufficientStockException();
    }
}
~~~

**Correctness notes:**

1. **WHERE tenant_id = ? AND sku = ?** blocks cross-tenant reads and writes right inside the SQL statement. If `tenant-B` guesses `tenant-A`'s SKU, the service treats it identically to "not found."
2. **UPDATE ... AND available >= quantity** executes atomically on real PostgreSQL rather than relying on caches or separate Java checks to prevent negative stock.
3. If `UPDATE` matches zero rows, the follow-up `SELECT` distinguishes "SKU absent in tenant" from "insufficient stock." Under concurrency, state may change between statements, yet final stock remains protected by the conditional `UPDATE` and `CHECK` constraint.
4. **@Transactional** applies when invoked through the Spring proxy; never self-invoke within the same bean expecting transaction advice.
5. Never place `tenant_id` into error responses. Sensitive server-side messages must never be copied verbatim into HTTP bodies.

This sample simply decrements stock **without writing a reservation row or idempotency key**. Full reservation workflows require inserting a reservation, enforcing a `UNIQUE` business key, and writing outbox entries in the same transaction; authorization tests must still verify denied requests **cause zero side effects**.

## 7. Spring Security: Filter Chain, Bearer Tokens, and Scopes

### 7.1. What does OAuth2 Resource Server verify?

With **JWT Bearer**, the resource server does more than parse JSON and trust claims. It must:

1. Verify the **signature** with trusted keys and algorithms.
2. Validate **exp** (expiration), **nbf** (not before), and related timestamp policies.
3. Validate **iss** (issuer) and **aud** (audience) per resource server contract.
4. Map **scope/scp** into authorities rather than trusting client-supplied role headers.
5. Use **tenant_id** and **sub** only after token verification, ensuring claim origin aligns with identity-provider rules.
6. Enforce revocation/rotation policies where needed; a valid JWT signature does not guarantee the token wasn't revoked in every system.

**Common mistake:** Base64URL-decoding a JWT and reading **tenant_id** without checking its signature. Attackers can forge any tenant ID they want.

### 7.2. `SecurityFilterChain` for a stateless Bearer REST API

Example for Spring Boot 3.x / Spring Security 6.x:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            ObjectMapper objectMapper) throws Exception {

        http
            // Only for stateless APIs using Authorization: Bearer.
            // Never copy blindly to session/cookie websites.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
                .authenticationEntryPoint((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 401,
                        "Unauthorized",
                        "Authentication is required",
                        "AUTHENTICATION_REQUIRED"
                    );
                })
                .accessDeniedHandler((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\", error=\"insufficient_scope\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 403,
                        "Forbidden",
                        "You are not allowed to perform this operation",
                        "ACCESS_DENIED"
                    );
                })
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 401,
                        "Unauthorized",
                        "Authentication is required",
                        "AUTHENTICATION_REQUIRED"
                    );
                })
                .accessDeniedHandler((request, response, cause) -> {
                    writeSecurityProblem(
                        objectMapper, response, 403,
                        "Forbidden",
                        "You are not allowed to perform this operation",
                        "ACCESS_DENIED"
                    );
                })
            );

        return http.build();
    }

    private static void writeSecurityProblem(
            ObjectMapper mapper,
            HttpServletResponse response,
            int status,
            String title,
            String detail,
            String code) throws IOException {

        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.setCharacterEncoding("UTF-8");
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "about:blank");
        body.put("title", title);
        body.put("status", status);
        body.put("detail", detail);
        body.put("code", code);
        mapper.writeValue(response.getOutputStream(), body);
    }
}
~~~

**Configuration notes:**

- **@EnableMethodSecurity** activates annotations such as **@PreAuthorize**.
- **/api/** requires authentication; individual methods enforce scopes.
- A **JWT decoder bean** must be configured with environment-appropriate trusted issuer/JWK sets/keys; Section 9's test uses test-only RSA keys.
- **authenticationEntryPoint** returns a safe 401 when authentication fails.
- **accessDeniedHandler** returns 403 without leaking role or tenant internals.
- **Cache-Control: no-store** is applied to security errors directly inside the filter chain.

This example configures callbacks on both **oauth2ResourceServer** and **exceptionHandling** to illustrate both common security-exception routes. In production, **extract shared handler beans** to avoid duplication and verify which handler the filter chain invokes per matcher/version. Scope-driven 403s may include **insufficient_scope**, while another `AccessDeniedException` in the filter chain returns a similar body without that challenge; verify exact policy via tests.

**Important CSRF warning:** Disabling CSRF here applies only to APIs authenticating via `Authorization: Bearer` headers, not automatic browser session cookies. If the app uses cookies/sessions or ambient browser credentials, **never copy `csrf.disable()`**; enforce CSRF and test missing-CSRF rejections per architecture.

### 7.3. Filter authentication vs. method authorization

Flow:

~~~text
Invalid Bearer JWT
  → Security filter chain returns 401; controller never runs

Valid Bearer JWT lacking SCOPE_inventory.read
  → @PreAuthorize returns 403

Valid Bearer JWT with scope, SKU exists only in another tenant
  → Controller → service SQL WHERE tenant_id + sku finds nothing
  → ControllerAdvice returns safe 404
~~~

These are three separate failure points. A **@RestControllerAdvice** does not necessarily catch exceptions thrown before `DispatcherServlet`; consistent 401/403 bodies require configuring Spring Security's **AuthenticationEntryPoint** and **AccessDeniedHandler**.

## 8. Controller and `ControllerAdvice` Protecting Responses

### 8.1. Both scope and tenant must be verified

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/stocks")
class InventoryController {
    private final InventoryService service;

    InventoryController(InventoryService service) {
        this.service = service;
    }

    @PreAuthorize("hasAuthority('SCOPE_inventory.read')")
    @GetMapping("/{sku}")
    StockResponse get(
            @PathVariable String sku,
            @AuthenticationPrincipal Jwt jwt) {
        return service.findStock(tenantFrom(jwt), sku);
    }

    @PreAuthorize("hasAuthority('SCOPE_inventory.write')")
    @PostMapping("/{sku}/reserve")
    StockResponse reserve(
            @PathVariable String sku,
            @Valid @RequestBody ReserveRequest input,
            @AuthenticationPrincipal Jwt jwt) {
        return service.reserve(
            tenantFrom(jwt), sku, input.quantity()
        );
    }

    private String tenantFrom(Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            // Fail closed. Never read tenant from caller-supplied
            // headers/query params when JWT lacks a trusted tenant claim.
            throw new AccessDeniedException("Tenant claim required");
        }
        return tenantId;
    }
}
~~~

The controller extracts **tenant from the verified JWT**, never from a client-declared **X-Tenant-Id** header. The service filters by tenant right in SQL. A user holding **inventory.read** without `tenant_id` must be rejected—never falling back to "read all tenants."

**Do not expose `AccessDeniedException` messages:** the internal `"Tenant claim required"` string is for code/logs; the public error produced by the security handler remains generic **ACCESS_DENIED**.

### 8.2. Handling business errors with `ProblemDetail`

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorAdvice {

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(
            ResourceNotFoundException exception) {
        return problem(
            HttpStatus.NOT_FOUND,
            "Resource not found",
            "RESOURCE_NOT_FOUND"
        );
    }

    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            InsufficientStockException exception) {
        return problem(
            HttpStatus.CONFLICT,
            "Not enough stock",
            "OUT_OF_STOCK"
        );
    }

    @ExceptionHandler({
        MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class
    })
    ResponseEntity<ProblemDetail> invalidRequest(Exception exception) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Request is invalid",
            "INVALID_REQUEST"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String safeDetail, String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, safeDetail);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);

        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Here the advice handles only declared exceptions. **Never write a catch-all handler** that returns **exception.getMessage()** for arbitrary exceptions. Unexpected errors must be logged server-side and mapped to a safe **500** via centralized error handling; if a catch-all is added, make sure it never swallows **AccessDeniedException**, authentication errors, or specialized HTTP exceptions.

**@Valid** on the DTO guards `quantity` bounds in the **controller**, yet does not replace SQL constraints or service/domain checks when services are invoked directly. Tests must verify both `400` and **unchanged DB**.

### 8.3. Why never return raw internal field names?

A PostgreSQL error might read:

~~~text
ERROR: new row for relation "inventory_stock"
violates check constraint "chk_inventory_stock_nonnegative"
Detail: Failing row contains (tenant-A, SKU-42, -1).
~~~

That is valuable **inside controlled internal logs**, yet unsuitable for clients. Clients only need **409 OUT_OF_STOCK** when properly mapped, or **500 INTERNAL_ERROR** for unexpected failures.

**Never map every database exception to `OUT_OF_STOCK`.** Missing tables, bad JDBC credentials, or refused connections are not out-of-stock errors. Classify errors safely while preserving root causes in internal observability.

### 8.4. `ControllerAdvice` does not replace `SecurityFilterChain`

| Error origin | Appropriate mechanism | Example |
|---|---|---|
| Unauthenticated, invalid Bearer token | **AuthenticationEntryPoint** | 401 |
| Authenticated caller missing scope | **AccessDeniedHandler** | 403 |
| Service cannot find resource in tenant | **@RestControllerAdvice** | 404 |
| Bean Validation in controller | **@RestControllerAdvice** | 400 |
| Insufficient stock in service | **@RestControllerAdvice** | 409 |
| Unexpected infrastructure/JDBC failure | Safe error handler + server logs | 500/503 per classification |

Achieving a **single consistent Problem Details format** often requires coordinating all of these mechanisms, since the filter chain executes before MVC.

## 9. Testing Real JWTs Instead of Only Constructing Mock Authentication

### 9.1. Two test types answer two different questions

A typical Spring Security test uses:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_inventory.read")
        ))
);
~~~

**jwt()** here is a security request post-processor in **spring-security-test**. It constructs an `Authentication`/`Jwt` for the test request, which is helpful for authorization policies and controllers. However, it is **not proof that a tampered-signature JWT will be rejected by the decoder**. Likewise, **@WithMockUser** does not test verification of Bearer signatures, issuers, audiences, or TTLs.

To test the authentication layer, build **genuinely signed JWTs** with a test RSA key, send them in **Authorization: Bearer ...**, and let the Spring Security filter chain and real **JwtDecoder** process them.

### 9.2. Minimum token conditions to test

| Case | Signature | Issuer | Audience | Expiry | Scope | Expected |
|---|---|---|---|---|---|---|
| Valid token | Valid | Valid | Valid | Unexpired | `inventory.read` | Can GET in tenant |
| No token sent | None | — | — | — | — | 401 |
| Tampered token | Invalid | May match | May match | May match | Any | 401 |
| Expired token | Valid | Valid | Valid | Past `exp` | Any | 401 |
| Not-yet-valid token | Valid | Valid | Valid | Future `nbf` | Any | 401 |
| Wrong issuer | Valid | Wrong | Valid | Unexpired | Any | 401 |
| Wrong audience | Valid | Valid | Wrong | Unexpired | Any | 401 |
| Missing read scope | Valid | Valid | Valid | Unexpired | Write only | 403 on GET |
| Missing tenant claim | Valid | Valid | Valid | Unexpired | Read | 403 per policy |
| Other tenant | Valid | Valid | Valid | Unexpired | Read | 404 when resource in other tenant per policy |

If a resource server checks only **signature** without validating **issuer/audience** per contract, a valid token from another system can be accepted inappropriately. Tests must verify those validators are explicitly present.

### 9.3. Test JWT signing keys and real decoder

In a test profile, use an RSA key pair **existing only inside the test JVM**. Example using Nimbus JOSE + JWT with Spring Security OAuth2 JWT support:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationJwtKeys {

    @Bean
    KeyPair integrationKeyPair() throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair integrationKeyPair) {
        RSAKey rsa = new RSAKey.Builder(
                (RSAPublicKey) integrationKeyPair.getPublic())
            .privateKey(
                (RSAPrivateKey) integrationKeyPair.getPrivate()
            )
            .keyID("integration-key")
            .build();

        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(rsa))
        );
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair integrationKeyPair) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(
                (RSAPublicKey) integrationKeyPair.getPublic()
            )
            .build();

        OAuth2TokenValidator<Jwt> issuer =
            JwtValidators.createDefaultWithIssuer(
                "https://issuer.test.invalid"
            );

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("inventory-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Audience validation failed",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuer, audience
            )
        );
        return decoder;
    }
}
~~~

**Properties of this test config:**

- 2048-bit RSA key generated in tests, **never a production private key**.
- Decoder verifies **RS256 signatures** with the public key; tampered tokens fail.
- **JwtValidators.createDefaultWithIssuer(...)** pairs timestamp validation with issuer checks per Spring Security version.
- The second validator enforces **audience=inventory-api** required by this app.
- **issuer.test.invalid** is a synthetic test identifier, making no live Identity Provider calls.

**Limitation:** This test verifies crypto/claims **inside `JwtDecoder`**, without testing OIDC discovery, JWKS HTTP fetching, or key rotation from a live OpenID Provider. To test JWKS rotation or provider behavior, add integration tests against a real test issuer or JWKS stub. Never use test keys outside test environments.

### 9.4. Issuing valid tokens in JUnit tests

Helper example using an injected **JwtEncoder**:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

private String token(
        String tenant,
        String scope,
        String issuer,
        String audience,
        Instant expiresAt) {
    Instant now = Instant.now();
    // Keep issuedAt before expiresAt even in expired-token tests.
    Instant issued = expiresAt.isBefore(now)
        ? expiresAt.minusSeconds(300)
        : now.minusSeconds(60);

    JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject("integration-user")
        .issuedAt(issued)
        .expiresAt(expiresAt)
        .audience(List.of(audience))
        .claim("scope", scope);

    if (tenant != null) {
        claims.claim("tenant_id", tenant);
    }

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("integration-key")
        .build();

    return jwtEncoder.encode(
        JwtEncoderParameters.from(header, claims.build())
    ).getTokenValue();
}
~~~

This helper uses an injected **JwtEncoder**. When testing expired tokens, set **expiresAt far enough in the past** to exceed `JwtTimestampValidator`'s default clock skew; a 1–2 second expiry can still pass due to leeway. For **nbf**, call **notBefore(Instant...)** on `JwtClaimsSet` when testing not-yet-valid tokens.

### 9.5. Why never put real-account JWTs in fixtures?

Never store production JWTs, refresh tokens, private keys, client secrets, or real credentials in source code or test resources. CI artifacts, console logs, and screenshots are often retained long-term and shared broadly.

Instead, use:

- Test tokens signed with ephemeral keys.
- Synthetic secrets matching no real format to verify redaction.
- Isolated test users/tenants with purely synthetic data.
- Secret manager injection in CI when connecting to an external test provider.
- Never print generated JWTs in assertion messages or logs.

Proper tests must **never need any real user's secret data**.

## 10. JUnit Integration Test Through `SecurityFilterChain` → Service → PostgreSQL

### 10.1. Assumed test environment and dependencies

Example uses:

- **spring-boot-starter-web**, **spring-boot-starter-security**.
- **spring-boot-starter-oauth2-resource-server** with JWT decoder/encoder support.
- **spring-boot-starter-jdbc**, PostgreSQL JDBC driver.
- **spring-boot-starter-validation** so `@Valid`/`@Min`/`@Max` run.
- **spring-boot-starter-test**, **spring-security-test**, JUnit Jupiter.
- **Testcontainers PostgreSQL** with its JUnit extension.
- Flyway/Liquibase or migrations creating **inventory_stock**.

Never rely on H2 or mocked repositories when proving **SQL-level tenant authorization and zero side effects**. Never use Spring Security's **jwt()** post-processor in signature tests: send real **Authorization headers**.

### 10.2. Full-context test class

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(IntegrationJwtKeys.class)
class InventoryAuthorizationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    private static final String TENANT_A = "tenant-A";
    private static final String TENANT_B = "tenant-B";
    private static final String ISSUER =
        "https://issuer.test.invalid";
    private static final String AUDIENCE = "inventory-api";

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired JwtEncoder jwtEncoder;

    private final String sku =
        "SKU-IT-" + UUID.randomUUID();
    private final String privateSku =
        "PRIVATE-IT-" + UUID.randomUUID();

    @BeforeEach
    void seedIndependentFixtures() {
        // Two tenants share the same SKU with different stock levels.
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_A, sku, 3
        );
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_B, sku, 7
        );

        // Only tenant-A has privateSku, enabling enumeration tests.
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_A, privateSku, 4
        );
    }

    @AfterEach
    void cleanOnlyRowsOwnedByThisTest() {
        jdbc.update(
            "DELETE FROM inventory_stock WHERE sku IN (?, ?)",
            sku, privateSku
        );
    }

    private String signedToken(
            String tenant,
            String scope,
            String issuer,
            String audience,
            Instant expiry) {
        Instant now = Instant.now();
        Instant issued = expiry.isBefore(now)
            ? expiry.minusSeconds(300)
            : now.minusSeconds(60);
        JwtClaimsSet.Builder builder = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject("integration-user")
            .audience(List.of(audience))
            .issuedAt(issued)
            .expiresAt(expiry)
            .claim("scope", scope);

        if (tenant != null) {
            builder.claim("tenant_id", tenant);
        }

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
            .keyId("integration-key")
            .build();

        return jwtEncoder.encode(
            JwtEncoderParameters.from(header, builder.build())
        ).getTokenValue();
    }

    private String token(String tenant, String scope) {
        return signedToken(
            tenant, scope, ISSUER, AUDIENCE,
            Instant.now().plusSeconds(1800)
        );
    }

    private int available(String tenant, String selectedSku) {
        return jdbc.queryForObject(
            """
            SELECT available
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class,
            tenant, selectedSku
        );
    }

    private void assertPublicResponseDoesNotLeak(
            String body, String... forbidden) {
        for (String value : forbidden) {
            assertFalse(
                body.contains(value),
                "A public response leaked a forbidden value"
            );
        }
        assertFalse(body.contains("org.postgresql"));
        assertFalse(body.contains("jdbc:postgresql"));
        assertFalse(body.contains("stackTrace"));
        assertFalse(body.contains("SQLException"));
    }

    @Test
    void validReadTokenSeesOnlyOwnTenantStock() throws Exception {
        String a = token(TENANT_A, "inventory.read");

        mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + a)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value(sku))
            .andExpect(jsonPath("$.available").value(3))
            .andExpect(jsonPath("$.tenantId").doesNotExist());

        String b = token(TENANT_B, "inventory.read");

        mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + b)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value(sku))
            .andExpect(jsonPath("$.available").value(7))
            .andExpect(jsonPath("$.tenantId").doesNotExist());
    }

    @Test
    void missingBearerTokenIs401WithChallengeAndNoSecrets()
            throws Exception {
        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", privateSku)
            )
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")
            ))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")
            ))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
            ))
            .andExpect(jsonPath("$.status").value(401))
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            TENANT_A, TENANT_B, privateSku,
            "integration-user", "JwtValidationException"
        );
        assertEquals(4, available(TENANT_A, privateSku));
    }

    @Test
    void invalidSignatureIs401NotAParserStackTrace()
            throws Exception {
        String valid = token(TENANT_A, "inventory.read");
        String[] parts = valid.split("\\.");
        // Alter one character in the signature: payload stays intact,
        // yet signature verification fails.
        char head = parts[2].charAt(0);
        parts[2] = (head == 'A' ? "B" : "A")
            + parts[2].substring(1);
        String forged = String.join(".", parts);

        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + forged
                    )
            )
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            forged, "SignatureException", TENANT_A,
            "integration-user"
        );
    }

    @Test
    void expiredJwtIs401WithSafePublicMessage()
            throws Exception {
        // Set far enough in the past past default clock skew.
        String expired = signedToken(
            TENANT_A, "inventory.read", ISSUER,
            AUDIENCE, Instant.now().minusSeconds(600)
        );

        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + expired
                    )
            )
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            expired, "JwtValidationException", TENANT_A
        );
    }

    @Test
    void wrongIssuerOrAudienceIsRejected() throws Exception {
        String badIssuer = signedToken(
            TENANT_A, "inventory.read",
            "https://other-issuer.test.invalid",
            AUDIENCE,
            Instant.now().plusSeconds(1800)
        );
        String badAudience = signedToken(
            TENANT_A, "inventory.read", ISSUER,
            "another-service",
            Instant.now().plusSeconds(1800)
        );

        for (String candidate : List.of(
                badIssuer, badAudience)) {
            mvc.perform(
                    get("/api/stocks/{sku}", sku)
                        .header(
                            HttpHeaders.AUTHORIZATION,
                            "Bearer " + candidate
                        )
                )
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code")
                    .value("AUTHENTICATION_REQUIRED"));
        }
    }

    @Test
    void missingReadScopeIs403WithoutResourceDetails()
            throws Exception {
        String writeOnly = token(TENANT_A, "inventory.write");
        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", privateSku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + writeOnly
                    )
            )
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")
            ))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            privateSku, TENANT_A, writeOnly,
            "SCOPE_inventory.read"
        );
        assertEquals(4, available(TENANT_A, privateSku));
    }
}
~~~

### 10.3. Significance of the integration test

**validReadTokenSeesOnlyOwnTenantStock** seeds the same SKU across two tenants with distinct stock counts. If a developer drops **tenant_id** from SQL, at least one assertion fails or the query returns multiple rows. This tests **real row-level authorization**, far stronger than checking whether **@PreAuthorize** exists.

**missingBearerToken...** confirms authentication failures stop at the **filter chain** with **WWW-Authenticate** and leak neither tenant nor resource. **invalidSignature...** proves the real JWT decoder checks signatures rather than merely parsing claims. **expiredJwt...** uses an offset far enough back to avoid clock-skew flakiness. **wrongIssuerOrAudience...** prevents accepting tokens validly signed for another system. **missingReadScope...** proves 403 authorization and unchanged DB.

Each test owns **isolated fixtures**, test-signed JWTs, and never pretends Redis or Kafka were tested. This suite requires a real Spring Boot app, SQL migrations, and matching dependencies; it is **not a standalone Java file** detached from the service, controller, and security beans shown earlier.

## 11. Testing Hidden Resources, Write Permissions, and Side Effects

### 11.1. Additional methods for `InventoryAuthorizationIT`

Place these tests **inside `InventoryAuthorizationIT` from Section 10**, sharing **mvc**, **jdbc**, **sku**, **privateSku**, **token(...)**, and **available(...)**. They supplement—not replace—the JWT suite above.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

@Autowired ObjectMapper json;

@Test
void foreignResourceAndMissingResourceHaveSamePublicError()
        throws Exception {
    String tenantB = token(TENANT_B, "inventory.read");
    String absentSku = "ABSENT-IT-" + UUID.randomUUID();

    MvcResult foreign = mvc.perform(
            get("/api/stocks/{sku}", privateSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantB
                )
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    MvcResult absent = mvc.perform(
            get("/api/stocks/{sku}", absentSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantB
                )
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    JsonNode one = json.readTree(
        foreign.getResponse().getContentAsString()
    );
    JsonNode two = json.readTree(
        absent.getResponse().getContentAsString()
    );

    assertEquals(one.path("status"), two.path("status"));
    assertEquals(one.path("title"), two.path("title"));
    assertEquals(one.path("detail"), two.path("detail"));
    assertEquals(one.path("code"), two.path("code"));

    // Do not force "instance" equality when the framework may
    // auto-populate request URIs that differ between the two calls.
    assertPublicResponseDoesNotLeak(
        foreign.getResponse().getContentAsString(),
        TENANT_A, TENANT_B, "ownerTenant", "userId"
    );
    assertEquals(4, available(TENANT_A, privateSku));
}

@Test
void tokenWithoutTenantClaimIsDeniedBeforeDataAccess()
        throws Exception {
    String noTenant = token(null, "inventory.read");

    MvcResult result = mvc.perform(
            get("/api/stocks/{sku}", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + noTenant
                )
        )
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        "Tenant claim required", noTenant
    );
}

@Test
void readOnlyTokenCannotMutateStock() throws Exception {
    String readOnly = token(TENANT_A, "inventory.read");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + readOnly
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));

    assertEquals(3, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}

@Test
void anonymousPostCannotMutateStock() throws Exception {
    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isUnauthorized())
        .andExpect(jsonPath("$.code")
            .value("AUTHENTICATION_REQUIRED"));

    assertEquals(3, available(TENANT_A, sku));
}

@Test
void authorizedPostMutatesOnlyItsOwnTenant() throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.sku").value(sku))
        .andExpect(jsonPath("$.available").value(1))
        .andExpect(jsonPath("$.tenantId").doesNotExist());

    assertEquals(1, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}

@Test
void foreignTenantCannotUseWriteScopeToChangePrivateSku()
        throws Exception {
    String tenantBWrite = token(TENANT_B, "inventory.write");
    MvcResult result = mvc.perform(
            post("/api/stocks/{sku}/reserve", privateSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantBWrite
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":1}")
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        TENANT_A, "tenant-A owns", "ownerTenant"
    );
    assertEquals(4, available(TENANT_A, privateSku));
}

@Test
void invalidQuantityReturns400WithoutEchoingInput()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":0}")
        )
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            containsString("no-store")
        ));

    assertEquals(3, available(TENANT_A, sku));
}

@Test
void malformedJsonDoesNotEchoSensitiveRejectedValue()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");
    String fakeSecret = "DONOT_ECHO_TEST_SECRET_739";

    MvcResult result = mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":\"" + fakeSecret + "\"}")
        )
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        fakeSecret, write, "HttpMessageNotReadableException"
    );
    assertEquals(3, available(TENANT_A, sku));
}

@Test
void outOfStockReturns409AndDoesNotWritePartialState()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":9}")
        )
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"))
        .andExpect(jsonPath("$.detail")
            .value("Not enough stock"));

    assertEquals(3, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}
~~~

### 11.2. Why not assert status alone?

**readOnlyTokenCannotMutateStock** checks **403 and unchanged PostgreSQL state**. If a controller returns 403 after the service already ran a write before checking permission, status-only tests miss the data corruption.

**foreignResourceAndMissingResourceHaveSamePublicError** verifies both branches share **status, title, detail, and code**. If one returned 403 and the other 404, clients could probe resources. Even if both return 404, a `detail` reading "tenant-A owns this row" still leaks existence.

**authorizedPostMutatesOnlyItsOwnTenant** proves scopes are insufficient; SQL still needs a tenant filter. If `UPDATE` matched only `sku`, matching SKUs in `tenant-A` and `tenant-B` could both be mutated erroneously.

**malformedJsonDoesNotEchoSensitiveRejectedValue** embeds an easily recognized marker into a wrong-type payload and asserts the response never echoes it. This **canary test** catches accidental leaks of exception messages or `rejectedValue` fields.

### 11.3. Do not require byte-for-byte identical bodies

If the framework embeds **instance** from the request path or a random **traceId**, two semantically identical errors differ in raw bytes without leaking resource existence. Assert the **meaningful distinguishing public fields** (published status/code/title/detail/metadata) while ensuring no out-of-contract sensitive fields appear.

Where the threat model requires stricter anti-enumeration, also evaluate **response length**, **differing headers**, **response timing**, and logging/access patterns; JSON subset assertions alone do not rule out all side channels.

### 11.4. Verifying zero side effects outside the database

In an architecture flowing:

~~~text
HTTP request
  → Spring Security
  → Controller/Service
  → PostgreSQL
  → Outbox → Kafka → Email/notifications
~~~

a request denied with **401/403/404 policy** must emit no business events or emails. Writing an outbox row **before** authorization leaves a row in PostgreSQL despite HTTP 403.

For this lesson's scope, Testcontainers PostgreSQL proves database state. When real workflows include Kafka or email, add **Kafka integration** or controlled test dependencies to verify zero message/outbox side effects on denial. **Never claim** a MockMvc 403 verified broker producers/consumers when none ran in the test.

## 12. Tricky JWT/Authorization Edge Cases Missed by Happy Paths

### 12.1. A tampered JWT is more than a malformed string

Distinguish at least three categories:

- **Malformed Bearer header/token**: missing parts, invalid characters, unparseable structure.
- **Valid-shaped JWT with bad signature**: header/payload parse cleanly, yet server rejects during verification.
- **Valid signature with invalid claims**: wrong issuer, audience, expiry, `nbf`, or token type.

Testing only `"not-a-jwt"` rejects at the parser without proving **signature verification**. Using **jwt()** skips both the parser and signature validator.

### 12.2. Testing `nbf` (not before)

A validly signed token with **exp** in the future yet **nbf** beyond current time must be rejected when the validator enforces `nbf`.

JWT-creation snippet:

~~~java
Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
    .issuer("https://issuer.test.invalid")
    .subject("integration-user")
    .audience(List.of("inventory-api"))
    .issuedAt(now)
    .notBefore(now.plusSeconds(600))
    .expiresAt(now.plusSeconds(3600))
    .claim("tenant_id", "tenant-A")
    .claim("scope", "inventory.read")
    .build();
~~~

When signed with the test RSA key and sent as a real Bearer token, expect **401** without exposing exact `nbf` timestamps or claims in the public error. Never test `nbf` at `now + 1 second` due to decoder clock skew; use a large offset for stability.

### 12.3. JWT algorithms and key rotation

JWT headers carry **alg** and often **kid**. Servers must never blindly trust client-declared algorithms or downgrade asymmetric verification to a weaker scheme just because the header requests it. Key selection must rely on **trusted JWK sets/keys** alongside configured resource-server algorithms.

Add tests matching your threat model:

- Token signed with another RSA key yet matching issuer/audience → 401.
- Token signed with an old private key after public key retirement per policy → 401 past the rotation window.
- Token with an unrecognized key ID → 401 per policy.
- JWT carrying another API's audience → 401.
- Token missing **tenant_id** or required scopes → denied per policy, never falling back to all data.

Section 9's example uses a fixed public key inside the test JVM, so it **does not test** JWKS rotation, IdP discovery, or network failures fetching public keys. Those require a real test issuer/JWK endpoint or a faithful HTTP stub with rotation and fault cases.

### 12.4. Scope is not role, and role is not resource ownership

A token carrying:

~~~json
{
  "sub": "user-123",
  "scope": "inventory.read inventory.write",
  "tenant_id": "tenant-B"
}
~~~

states only which scopes the caller holds in the issuer's context. It **does not** let that user supply `tenant-A` in a request header and query A's data.

Verification layers:

1. **Token validity**: signature, `iss`, `aud`, timestamps.
2. **Endpoint/operation permission**: scopes/roles.
3. **Resource ownership/attributes**: tenant, owner, state, business relationships.
4. **Field-level authorization**: sensitive entity attributes even when the row is readable.

A test using **@WithMockUser(roles="ADMIN")** alone skips tenant scoping, token validators, and DB query permissions. Keep it for unit/slice authorization, paired with full integration tests at the proper layers.

### 12.5. Requests carrying multiple conflicting credentials

If a request carries both a **Bearer token** and a cookie/session with a different identity, define explicitly **which authentication mechanism the route accepts**. Never let a filter authenticate one principal while a controller pulls tenant from someone else's header or cookie.

In this lesson's stateless API, session policy is **STATELESS**. In hybrid web-session + Bearer-API apps, split **multiple `SecurityFilterChain`s** by request matcher so CSRF, authentication entry points, and response formats match each endpoint group.

### 12.6. Does validation run before or after method security?

Spring MVC may **deserialize and validate request bodies before invocation enters the method-security proxy**. Thus a valid JWT lacking scope yet sending invalid JSON might get **400** from body parsing / Bean Validation before **@PreAuthorize** throws **403**, depending on configuration and flow.

That does not mean security filters were bypassed; however, **if policy requires hiding validation schemas from unauthorized callers**, **@PreAuthorize** alone on the method may be insufficient. Enforce authorization **in `SecurityFilterChain`/request authorization** prior to MVC binding, or design filters/policies accordingly.

Test a combined matrix:

| Credential | Request body | Test goal |
|---|---|---|
| No token | Valid body | 401, controller never writes DB |
| No token | Invalid JSON body | 401 if filter requires auth before MVC |
| Valid token, missing scope | Valid body | 403 |
| Valid token, missing scope | Invalid JSON body | Follows published **authz/validation ordering policy**; leaks no excess schema/PII |
| Valid token and scope | Invalid JSON body | `400 INVALID_REQUEST` |
| Valid token and scope | Valid body | 2xx or expected business error |

**Never assume** 403 always beats 400 in every Spring MVC setup merely because a method carries `@PreAuthorize`.

## 13. Preventing User Enumeration Across Login, Signup, and Password Reset

### 13.1. Login error contract

For username/password login, a safe policy typically uses:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Invalid credentials",
  "code": "INVALID_CREDENTIALS"
}
~~~

Identical public response for both:

- Non-existent user/email.
- Existing user with wrong password.

Never return **USER_NOT_FOUND** for absent emails and **WRONG_PASSWORD** for existing emails on public login endpoints when preventing user enumeration.

**Understand RFC/transport rules:** Customized login endpoints vary in challenges and statuses by flow and HTTP contract; cookie/form login failures work differently from protected Bearer APIs. Never apply **WWW-Authenticate: Bearer** blindly to every login type regardless of auth scheme.

### 13.2. Password reset: identical responses must not send identical emails

Example endpoint:

~~~http
POST /auth/password-reset/request
Content-Type: application/json

{"email":"alice@example.invalid"}
~~~

Public response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"message":"If the account exists, recovery instructions will be sent."}
~~~

For absent emails, return **202** with the same message—yet **never send real reset messages to non-existent addresses** or reveal existence via extra fields, redirects, timing, or SMTP errors.

### 13.3. An integration test against user enumeration

This is a **dedicated Identity Service test example**, not a method to drop into `InventoryAuthorizationIT` if the project lacks login/reset endpoints. It seeds a real test user in the **test database** alongside an absent email and exercises the HTTP/security stack:

~~~java
@Test
void loginDoesNotRevealWhetherAnEmailExists() throws Exception {
    // Fixture: one test account created with a password hash
    // in an isolated DB. Never use real passwords or emails.
    String known = "known-user@test.invalid";
    String unknown = "absent-user@test.invalid";
    String wrongPassword = "INTENTIONALLY_WRONG_PASSWORD";

    MvcResult knownResult = mvc.perform(
            post("/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of(
                    "email", known,
                    "password", wrongPassword
                )))
        )
        .andExpect(status().isUnauthorized())
        .andReturn();

    MvcResult absentResult = mvc.perform(
            post("/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of(
                    "email", unknown,
                    "password", wrongPassword
                )))
        )
        .andExpect(status().isUnauthorized())
        .andReturn();

    JsonNode a = json.readTree(
        knownResult.getResponse().getContentAsString()
    );
    JsonNode b = json.readTree(
        absentResult.getResponse().getContentAsString()
    );

    assertEquals(a.path("code"), b.path("code"));
    assertEquals(a.path("detail"), b.path("detail"));
    assertFalse(a.toString().contains(known));
    assertFalse(b.toString().contains(unknown));
}
~~~

Requires matching **MockMvc/Jackson/Map/assertions** imports and real Identity Service fixtures. Do not paste this into a service lacking **/auth/login** and treat failures as product bugs.

### 13.4. Test both password reset and registration

For password reset, test:

1. An existing test email and a non-existent email.
2. Both return identical status, body, and error metadata per contract.
3. Neither echoes the email, `userId`, or reset token in responses.
4. Reset tokens travel only over allowed channels; logs and CI artifacts contain zero tokens.
5. Rate-limit/risk rules do not expose large observable differences between the two cases.
6. Reset tokens enforce TTL, single-use, audience/purpose, and revocation policies; reusing tokens fails safely.

For registration, a product may **deliberately** state "email already registered" for UX. That is a security/product tradeoff, not universally wrong in every context. When account existence is sensitive, choose non-disclosing responses or email-ownership verification workflows.

### 13.5. Stratify timing tests

Functional integration tests confirm:

- Identical status and body across both cases.
- Absence of `ownerId`, email, reset token, or internal exceptions.
- Proper, non-duplicate side effects.

Evaluating timing leakage requires a dedicated measurement suite with representative workloads, sufficient samples, and statistical analysis. Never put `assertTrue(durationDifference < 5ms)` on a shared CI runner and claim complete anti-enumeration immunity.

## 14. Commonly Overlooked Responses and Middleware

### 14.1. CSRF: 403 does not always mean missing permissions

A web app using session cookies may return **403 Forbidden** due to a missing/invalid CSRF token even when the user is logged in with the required role. Asserting only 403 leaves you unsure whether:

- **@PreAuthorize** blocked missing permission.
- **CsrfFilter** blocked the request.
- URL security policy denied it.
- Controller/service explicitly threw `AccessDeniedException`.

**Isolate via tests:** in cookie/session apps, send a validly authenticated request without CSRF, then attach a **valid CSRF token** to confirm real permissions run. In stateless Bearer APIs lacking browser-ambient cookies (like this lesson's sample), CSRF is disabled intentionally; never copy that config to session-authenticated apps.

Spring Security test post-processor example:

~~~java
mockMvc.perform(
    post("/web/settings")
        .with(user("integration-user"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"notifications\":true}")
);
~~~

This illustrates a form/session security test, **not a Bearer JWT test**. **user(...)** and **csrf()** come from `spring-security-test`; using them skips testing the actual login flow.

### 14.2. CORS preflight is not a business request

A browser may send:

~~~http
OPTIONS /api/stocks/SKU-42
Origin: https://app.example.invalid
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

CORS preflight may be handled before authentication per config. Never enforce "every OPTIONS missing Bearer must return 401" if browser frontends need valid preflights.

Tests should verify:

- Allowed vs. disallowed origins per policy.
- Exact **Access-Control-Allow-Origin** values without blindly reflecting every origin.
- Never pairing **Access-Control-Allow-Credentials: true** with wildcard origins improperly.
- Preflight executes zero service or database mutations.
- CORS responses leak no credentials or tenant data in headers.

**CORS is not authorization.** Non-browser clients send HTTP directly; service/security policies must still protect resources.

### 14.3. `Cache-Control` and shared caches

Even when 401/403/404 return generic bodies, proxies or CDNs can leak data if cache keys ignore user or tenant:

~~~text
GET /api/stocks/SKU-42 from tenant-A → 200 available=3
CDN caches by URL alone
Same URL GET from tenant-B → CDN serves tenant-A's cached response
~~~

That is a **cache isolation** defect that changing 403 to 404 on the backend cannot fix, because tenant-B's request may never reach the backend.

Policies to evaluate:

- **Cache-Control: private/no-store** on authenticated sensitive data.
- Never cache personalized responses in shared caches without strict cache-key/authorization partitioning.
- Reverse proxies/CDNs must not ignore `Authorization` on private content.
- Never cache sensitive error details outside policy.
- Cache invalidation and tenant changes must not leave stale reads accessible.

MockMvc integration tests inspect only backend responses, **never CDN behavior**. Test edge caching across the actual proxy/CDN topology of your test environment.

### 14.4. Redirects after login or logout

A login path may accept **returnUrl**:

~~~text
/auth/login?returnUrl=https://attacker.example.invalid/
~~~

If the server redirects to arbitrary URLs post-login—especially carrying credentials in query params—it creates **open redirect / token leakage** risks. Tests must enforce allowlisted redirect targets and keep access/refresh tokens out of URLs, `Referer` headers, and fragments inappropriately.

For server-rendered session apps, configure auth cookies with **HttpOnly, Secure, SameSite** matching HTTPS and cross-site flows. Assert **Set-Cookie** attributes in HTTP integration tests rather than checking only status 302.

### 14.5. `HEAD`, `OPTIONS`, unsupported methods, and shared error handlers

Do not ignore non-happy-path HTTP methods on sensitive endpoints:

- **HEAD** can emit headers differing from GET.
- **OPTIONS** involves CORS and supported methods.
- **PUT/PATCH/DELETE** rejections must enforce consistent security policies.
- 404 on unknown URLs, 405 on unsupported methods, and 401/403 in auth layers can trigger in different orders across filter/mapping layers.

Test several out-of-contract methods and verify no body or headers echo private data.

### 14.6. 401 Bearer challenges must follow protocol

RFC 6750 Bearer allows **WWW-Authenticate** parameters such as:

~~~http
WWW-Authenticate: Bearer realm="inventory"
~~~

or when applicable:

~~~http
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
~~~

or:

~~~http
WWW-Authenticate: Bearer realm="inventory", error="insufficient_scope"
~~~

This tells clients the protocol error class **without exposing internal data**. Servers following RFC 6750 strictly should emit appropriate challenges/error codes for **missing tokens, invalid tokens, and insufficient scopes**. Section 7's filter uses a generic challenge to avoid leaking crypto reasons; APIs with strict RFC 6750 contracts can emit standard **invalid_token** codes and test them—while still keeping exact tokens, signature failures, and key material out of `error_description`.

## 15. Dependency Failures and Exception Translation Must Not Leak Internals

### 15.1. PostgreSQL errors are not authorization errors

A database query can fail due to:

- Exhausted connection pool or unreachable PostgreSQL.
- Unrun SQL migrations; missing tables or columns.
- Violated check, unique, or foreign-key constraints.
- Lock timeouts, deadlocks, or serialization failures.
- Misconfigured database user permissions.

Never turn all JDBC errors into **404 RESOURCE_NOT_FOUND** just to "hide internals." That misleads clients into thinking resources do not exist and hides outages from monitoring.

Instead:

- Map **understood, controlled** business branches to 400/409/404 per contract.
- Normalize **unexpected** infrastructure or programming errors to generic **500** or **503** (when classified accurately).
- Keep stack traces, `SQLException`, `SQLState`, and table/host names strictly inside **redacted server-side telemetry**.
- Never guess whether a transaction rolled back or committed after a network failure; idempotency must protect retries.

### 15.2. Unsafe vs. safe examples

Unsafe:

~~~json
{
  "code": "DATABASE_ERROR",
  "detail": "Connection to jdbc:postgresql://10.0.7.3:5432/inventory failed for user admin",
  "sql": "SELECT * FROM inventory_stock WHERE tenant_id='tenant-A'",
  "stack": "org.postgresql.util.PSQLException..."
}
~~~

Safer public response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is temporarily unavailable",
  "code": "SERVICE_UNAVAILABLE"
}
~~~

**503** fits here only when the system classifies a dependency as temporarily unavailable. For SQL bugs or programming defects, **500** is more accurate. Never treat every **DataAccessException** as transient.

### 15.3. Error handling when the token issuer or JWKS endpoint is unavailable

For JWT resource servers fetching JWKs over the network, IdP/JWKS outages impact:

- **Cached public keys** may still verify certain tokens.
- Tokens with a new `kid` cannot verify while keys fail to load.
- Issuer discovery or JWK refresh may time out.
- Startup may fail or requests may return errors depending on configuration.

Never return internal JWKS URLs, DNS lookup stack traces, or pod names to clients. Also never **skip signature verification** or accept unverified claims "to keep the app running" when public keys cannot load.

Integration tests should stand up a **JWKS/test issuer endpoint** with key rotation and fault injection whenever this risk applies. Section 9's local RSA suite verifies decoder/claims yet **does not claim to test IdP outages or failover**.

### 15.4. Kafka, messaging, and response leakage

In async workflows:

~~~text
POST /api/reservations
  → authenticate + authorize
  → PostgreSQL transaction: reservation + outbox
  → commit
  → Kafka publish/consume asynchronously
~~~

A consumer might throw an exception containing event bodies, JWTs, or customer PII. Never propagate raw consumer exceptions back into HTTP responses or another user's status queries. Status queries must enforce **tenant/order ownership authorization**, not merely an unauthenticated guessable correlation/event ID.

Extended tests should verify:

- Denied mutations **create zero outbox events**.
- Authorized mutations create exactly one event intent within the transaction.
- Status queries leak no other-tenant payloads.
- Event retries leak no error details and cause no duplicate side effects.
- Logs/monitoring redact secrets while preserving correlation IDs for debugging.

When real Kafka verification is required, run a broker in Testcontainers rather than mocking an event sender and claiming full-flow integration.

### 15.5. External HTTP services can leak tokens via error forwarding

If Inventory calls a supplier API using its own Bearer token, never do:

~~~java
catch (WebClientResponseException ex) {
    throw new RuntimeException(ex.getResponseBodyAsString());
}
~~~

and bubble that message to the client. Downstream responses can contain other users' data, debug headers, token fragments, or untrusted text. Map them to **your own API's error codes**, log safely internally with correlation IDs, and enforce timeouts, retries, and circuit breakers.

**Never assume every downstream 401 becomes a client 401.** A 401 from the supplier service may mean **broken server-to-server credentials**, not a missing client Bearer token; the public response may be 502/503/500 per policy.

## 16. Error Semantics Vary by Protocol, While Anti-Leak Principles Stay Constant

### 16.1. REST/HTTP JSON

As illustrated throughout this lesson:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "about:blank",
  "status": 403,
  "title": "Forbidden",
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

HTTP statuses, headers, and Problem Details form part of the contract. Never pass sensitive details in path, `detail`, or extensions.

### 16.2. GraphQL

GraphQL operations may use HTTP **200** to carry execution results with **errors**, depending on the GraphQL-over-HTTP media type and transport contract. Example:

~~~json
{
  "data": {
    "stock": null
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["stock"],
      "extensions": {"code": "RESOURCE_NOT_FOUND"}
    }
  ]
}
~~~

Yet if an authorization filter rejects the request **before GraphQL execution**, HTTP may return **401/403** without GraphQL **data/errors** wrappers.

**GraphQL security tests** must:

- Distinguish HTTP transport status from GraphQL execution errors.
- Verify field-level authorization, nullable/non-null bubbling, and error paths.
- Never put tokens, `ownerTenant`, or nested exceptions into **extensions**.
- Confirm permitted fields contain no cross-tenant attributes.
- Never treat HTTP 200 as "error-free" without asserting **errors** is empty.

### 16.3. gRPC

In gRPC, equivalent conditions map to **gRPC status codes** rather than raw HTTP codes:

| HTTP/REST | Suggested gRPC status mapping | What to check |
|---|---|---|
| 401 Unauthorized | **UNAUTHENTICATED** | Credential metadata never logged or echoed |
| 403 Forbidden | **PERMISSION_DENIED** | No resource/tenant ownership leaked |
| 404 Not Found | **NOT_FOUND** | Consistent existence concealment |
| 400 Bad Request | **INVALID_ARGUMENT** | No secrets or `rejectedValue` echoed |
| 409 Conflict | **ALREADY_EXISTS** or **ABORTED/FAILED_PRECONDITION** per semantics | Retry/idempotency and final state |
| 503 Service Unavailable | **UNAVAILABLE** | No hostname/JDBC/credentials leaked |

Exact mappings depend on business semantics; gRPC separates **ALREADY_EXISTS**, **ABORTED**, and **FAILED_PRECONDITION** for different conflict types. Never collapse every error into **UNKNOWN**, losing safe contract semantics.

When a service exposes both HTTP REST and gRPC, test **equivalent authorization and privacy invariants** across both transports without forcing identical numeric codes.

### 16.4. WebSockets and subscriptions

In WebSockets or GraphQL subscriptions, authentication may happen at handshake or connection-init; authorization must be checked **both on subscribe and when dispatching events to a tenant**.

Never authenticate the connection once and broadcast every event to any client subscribed to a topic name:

~~~text
tenant-A client subscribes to stockUpdated(sku="SKU-42")
tenant-B client subscribes to stockUpdated(sku="SKU-42")
~~~

When SKUs are tenant-scoped identifiers, bind subscriptions to the verified identity/tenant and deliver only permitted events. Subscription errors must leak neither event payloads nor foreign resource lists.

## 17. Concurrency, TOCTOU, and Multi-Request Authorization

### 17.1. Controller checks do not replace SQL checks

Anti-pattern:

~~~java
Stock stock = repository.findBySku(sku); // Missing tenant filter.
if (!stock.ownerTenant().equals(currentTenant)) {
    throw new AccessDeniedException("Not allowed");
}
repository.updateAvailable(stock, quantity);
~~~

Problems:

- Loads another tenant's data into memory, increasing log/error leak risk.
- The update query itself may lack a tenant guard.
- Between check and write, state or ownership may change, creating **time-of-check to time-of-use** (TOCTOU).
- With first-level or Redis caching, checks may read stale state.

A safer approach uses **conditional SQL queries/UPDATEs including tenant/resource policy**, backed by DB constraints and transactions. Complex policies may require database row-level security or an authorization engine tested on real data paths.

### 17.2. Transactions on rejected requests

Suppose a mutation performs:

~~~text
BEGIN
  INSERT reservation
  UPDATE stock
  CHECK authorization
  ROLLBACK if disallowed
~~~

Checking permissions **after side effects** risks bugs whenever transactions fail to span everything or external side effects (Kafka/email/remote APIs) already ran. Enforce authorization **before** business actions where appropriate and repeat guards at data-access boundaries to close TOCTOU gaps.

**Never assume a JDBC rollback undoes a published Kafka message or outbound HTTP call.** When workflows need atomic intent, use transactional outbox + idempotency—and never let denied requests create outbox rows.

### 17.3. Two tenants sharing one SKU is an ultra-high-value fixture

With:

~~~text
tenant-A, sku="SKU-42", available=3
tenant-B, sku="SKU-42", available=7
~~~

a `tenant-A` token must read 3; a `tenant-B` token must read 7. If a developer accidentally edits SQL to:

~~~sql
SELECT sku, available
FROM inventory_stock
WHERE sku = ?;
~~~

tenant authorization disappears. Tests receive multiple rows or wrong quantities. A test seeding **only one tenant** stays green even with zero tenant filtering—so fixtures must intentionally include **control rows from another tenant**.

### 17.4. Testing concurrent requests without false positives

Scenario:

1. `tenant-A` and `tenant-B` both hold `SKU-42`.
2. Two `POST` requests with two valid tokens run near-simultaneously.
3. Each reserves a valid quantity in its own tenant.
4. Afterward, `available` for A and B updated independently without cross-contamination.

Use **two real HTTP requests/transactions** and a barrier to start concurrently. The key check is **accurately partitioned DB state**, not just both HTTP responses returning 200.

You can also run a rejected request concurrently with an authorized one to catch authorization cache races or unreset **ThreadLocal** identities. In async executors or Reactor flows, verify `SecurityContext`/tenant propagation explicitly; never assume contexts clear cleanly before the next task.

### 17.5. Authorization over mutable state

Suppose a resource may be edited in **DRAFT** yet not in **APPROVED**. Two concurrent requests arrive:

~~~text
Request A: checks status=DRAFT
Request B: transitions status=APPROVED and commits
Request A: still updates resource without version/guard
~~~

This involves both **business state authorization and concurrency control**. Use conditional `UPDATE`s, optimistic versioning, or locking, and test interleavings against final DB state to verify rules hold.

### 17.6. Never use random `Thread.sleep` to "prove" race safety

Proper concurrency tests:

- Seed data and two independent principals/tenants.
- Use **CountDownLatch/CyclicBarrier/Phaser** or hooks at appropriate transaction boundaries.
- Enforce finite timeouts and release workers in `finally`.
- Inspect statuses and error codes for both requests.
- Re-read the DB on an independent transaction/connection.
- Avoid asserting one arbitrary ordering when the contract allows multiple valid schedules.

Submitting two tasks concurrently and seeing no failure by luck is **one lucky schedule**, not proof of safety under all schedules. Combine DB invariants, transaction analysis, and controlled interleavings for confidence.

## 18. Organizing Suites, Fixtures, Observability, and CI

### 18.1. Test matrix by verification layer

| Test layer | Tools | What is verified | Insufficient to prove |
|---|---|---|---|
| **Unit/service** | JUnit + mocks | Policy rules and exception branches | `SecurityFilterChain`, JWT crypto, SQL |
| **Security slice** | `@WebMvcTest` + `spring-security-test` | Routing, method security, 401/403 with mock principals | Real JWT signatures and DB transactions |
| **Full HTTP component integration** | `@SpringBootTest` + MockMvc + PostgreSQL Testcontainers | Filter chain, JWT decoder, service, tenant-scoped SQL, error bodies, no writes | Reverse proxy/CDN/JWKS network/Kafka |
| **Auth-provider integration** | Test issuer/JWKS endpoint or test IdP | Discovery, rotation, outage behavior | All production identity policies |
| **Messaging integration** | Kafka + DB containers | Denied requests emit no events; permitted flows work | Frontend/CDN/browser behavior |
| **End-to-end security** | Client + gateway + IdP + service + DB | CORS/TLS/session/claims across topology | All timing/failover cases |
| **Performance/privacy assessment** | Load generator + metrics + analysis | Enumeration timing, rate limiting, latency | Absolute absence of all side channels |

Not every test must boot the entire stack, yet assertions on **JWT signatures, SQL tenant filters, and denied writes** must run against the real components they guard.

### 18.2. Independent fixtures for authorization tests

A solid fixture set provides:

~~~text
tenant-A / SKU-X / available=3
tenant-B / SKU-X / available=7
tenant-A / PRIVATE-X / available=4

token-A-read  : tenant-A, scope inventory.read
token-A-write : tenant-A, scope inventory.write
token-B-read  : tenant-B, scope inventory.read
token-B-write : tenant-B, scope inventory.write
token-invalid : expired / wrong issuer / wrong audience / tampered
~~~

This distinguishes:

- **403** due to missing scope rather than absent resource.
- **404** due to tenant ownership rather than invalid token.
- **200** with each tenant's exact data despite shared SKUs.
- **404** returning identical public errors for foreign/private vs. absent SKUs.
- **Denied POST** leaving DB untouched while authorized POST updates only its own row.

**Use unique per-test ID suffixes** so parallel runs never collide. Clean up only test-owned rows in FK order; never `TRUNCATE` entire tables in a shared PostgreSQL container.

### 18.3. Spring TestContext caching and container lifecycles

**Spring TestContext** reuses `ApplicationContext` across test classes with matching configurations. If a JWT signing key bean/decoder or `DataSource` binds to a PostgreSQL Testcontainers instance from a previous class's lifecycle, the cached context can hold:

- Another test's JWT public key.
- A JDBC URL pointing to a stopped container.
- A connection pool aimed at a stale schema.
- A `SecurityFilterChain` configured with unintended properties.

Align **context caching** with **container/test-key lifecycles**, or isolate contexts whenever configuration changes. **@DirtiesContext** evicts only the cached `ApplicationContext`; it never deletes database rows, Kafka messages, or test users.

Avoid pinning static test keys/issuers unnecessarily across CI jobs. Ephemeral keys are safer for test JWT signing and keep secrets out of source code.

### 18.4. Gradle/JUnit in pipelines

A project can organize:

~~~text
src/test/java/
  .../SecurityPolicyUnitTest.java
  .../InventoryWebSecuritySliceTest.java

src/integrationTest/java/
  .../InventoryAuthorizationIT.java
  .../AuthProviderJwksRotationIT.java
~~~

After configuring Gradle JVM Test Suites or an **integrationTest** source set/task, a reference CI command is:

~~~bash
./gradlew test integrationTest
~~~

Do not assume an **integrationTest** task exists in every project by default. When using a custom task, ensure CI/build gates invoke it, run JUnit Platform, and supply a Docker/container runtime for Testcontainers. Never set **ignoreFailures** on core security suites.

### 18.5. Never leak secrets into test reports or logs

Even when error responses are safe, a failing test assertion can print:

~~~text
expected token=eyJ... but response was ...
actual Authorization=Bearer eyJ...
~~~

leaking test tokens into artifacts. Even for test tokens, keep logs clean:

- Never print full JWTs or HTTP `Authorization` headers.
- Never print session cookies, reset tokens, API keys, OTPs, passwords, or private keys.
- When comparing tokens, use safe boolean/claim markers or deliberate test-only fingerprints.
- Mask sensitive headers and fields in request/response logging middleware.
- Restrict read access, retention, and artifact downloads for CI logs.

**Never use real production-account JWTs in test fixtures.**

### 18.6. Suppressing messages/stack traces at Spring Boot level

Spring Boot projects often configure:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
~~~

This is an **illustrative application config snippet**, not a file to create in this lesson. It reduces technical details in Spring Boot's default error responses where supported by your version.

Still:

- A custom `@ExceptionHandler` can still **print `exception.getMessage()`** and leak details.
- A downstream gateway or service can emit its own stack traces.
- Controller code can echo validation errors.
- `DEBUG`/`TRACE` logs can expose `Authorization` headers unless logging middleware redacts them.

Therefore, **default settings** are secondary defense; integration tests must still inspect real error responses and headers on critical paths.

### 18.7. Triage CI failures before changing code

| CI symptom | First suspect | Check |
|---|---|---|
| Missing token gets 403 instead of 401 | Different `SecurityFilterChain`/challenge | Request matcher, authentication entry point |
| Bad-signature token accepted | Test bypasses JWT decoder | Using `jwt()`/`@WithMockUser` instead of real Bearer? |
| Wrong audience gets 200 | Decoder missing audience validator | Check `JwtDecoder` validators and security config |
| Missing scope gets 200 | Method security disabled / bypassed proxy | `@EnableMethodSecurity`, authorities mapping |
| Tenant-B receives A's stock | SQL missing tenant filter, bad cache key | Query, DTO, and cache identity |
| Foreign SKU gets 403 while absent gets 404 | Inconsistent resource concealment policy | Error mapping and query ordering |
| 500 body contains SQL/JDBC URL | Handler returning raw exception | `@ControllerAdvice`, error attributes, proxies |
| Passes alone, suite gets connection refused | Cached context using stopped container | Testcontainers lifecycle and JDBC URL |
| `@Transactional` test misses DB updates | Test-managed tx/rollback/visibility | Transaction boundaries |
| 403 body differs on invalid JSON | Validation ran before method security | Filter vs. MVC validation ordering |
| Password reset differs for absent email | User enumeration | Login/reset response policy |
| CORS preflight gets unexpected 401 | CORS not configured ahead of auth | Filter chain / `CorsConfiguration` |
| CI logs contain Bearer tokens | Failure diagnostics / logging filters | Redaction and artifact retention |

Never fix everything by changing expected statuses or slapping on **@DirtiesContext**. First pinpoint whether the defect sits in **JWT verification, security filters, MVC binding, method auth, tenant SQL, transactions, or infrastructure**.

### 18.8. Release gates and operations

For releases touching authentication or authorization, a solid gate includes:

1. Unit/slice tests for policies and error mappings.
2. Full integration tests for **401/403/404/200**, JWT validity, tenant SQL, and zero side effects.
3. Contract tests for public error codes and schemas.
4. Security tests for login/password-reset when present.
5. Multi-service JWKS/IdP and outbox/Kafka tests when relevant to risk.
6. Gateway/CDN/cookie/browser tests when changing security or transport configs.
7. Storing redacted reports and safe correlation IDs, blocking deployment on any cross-tenant or secret leak.

No single test proves "the app can never leak info under any circumstances"; the goal is a **well-scoped evidence matrix** strong enough to catch common security regressions and lower deployment risk.

## 19. Practice Exercises

### Exercise A — Build a 401, 403, 404 table for an endpoint

API:

~~~http
GET /api/accounts/{accountId}/transactions
Authorization: Bearer <jwt>
~~~

Conditions:

- Missing or invalid token.
- Valid token lacking scope **transactions.read**.
- Valid scope yet `accountId` belongs to another user.
- Valid scope and `accountId` does not exist.
- Valid scope and account belongs to caller.

Tasks:

1. Specify HTTP status and **code** for each case.
2. Identify which responses must include **WWW-Authenticate** and appropriate challenges.
3. Explain when to pick **404 instead of 403** to conceal account existence.
4. Write two tests comparing **forbidden-account** and **missing-account** public bodies and headers.
5. Query the DB afterward to prove zero unintended writes if the endpoint writes audit or outbox rows.

### Exercise B — Catching a missing tenant filter

Schema:

~~~sql
CREATE TABLE documents (
    tenant_id VARCHAR(80) NOT NULL,
    document_id VARCHAR(80) NOT NULL,
    title VARCHAR(200) NOT NULL,
    is_private BOOLEAN NOT NULL,
    PRIMARY KEY (tenant_id, document_id)
);
~~~

Developer wrote:

~~~java
documentRepository.findByDocumentId(documentId);
~~~

Tasks:

- Seed two tenants with the **same `documentId`** yet **different titles**.
- Write the proper tenant-filtered query.
- Write integration tests using real JWTs for `tenant-A` and `tenant-B`.
- Specify which fields must never be returned cross-tenant.
- Test `404` when a document exists only in `tenant-A` and `tenant-B` requests it.
- Explain why a unit test with only one tenant misses the bug.

### Exercise C — Eliminating SQL and JWT leaks from error responses

Suppose a developer returns:

~~~json
{
  "error": "Authorization failed",
  "message": "Expired JWT eyJ....; SQL SELECT * FROM users WHERE email='alice@corp.example'",
  "stack": "com.example.security.JwtValidationException..."
}
~~~

Tasks:

1. List every leaked sensitive data category.
2. Propose a safe Problem Details payload with code **AUTHENTICATION_REQUIRED**.
3. Create an expired test JWT and a synthetic secret marker; assert neither appears in body or headers.
4. Explain which diagnostic data belongs in server logs and how to redact it.
5. Name at least one non-JSON leak vector (headers, redirects, CDN caches, or test reports).

### Exercise D — How do JWT crypto tests differ from `SecurityMockMvc` tests?

Both tests pass:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-1")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_inventory.read")
        ))
);
~~~

and:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-1")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer " + signedTestJwt
        )
);
~~~

Explain:

- Which test uses a test-injected `Authentication`?
- Which test can traverse a real **JwtDecoder**?
- How must **invalid signature**, **expired**, **wrong issuer**, and **wrong audience** cases be added to prove verification?
- When should `@WithMockUser`/`jwt()` be used for fast CI feedback?
- Why must production JWTs and private signing keys never appear in fixtures?

### Exercise E — Prevent rejected requests from writing data

Inventory Service receives:

~~~http
POST /api/stocks/SKU-1/reserve
Authorization: Bearer <read-only-token>
Content-Type: application/json

{"quantity":2}
~~~

Design Given–When–Then:

~~~gherkin
Given tenant-A SKU-1 has available=3
And token holds only inventory.read
When sending POST reserve quantity=2
Then response is 403 ACCESS_DENIED
And PostgreSQL available remains 3
And zero new reservation/outbox events exist
And response leaks no tenant owner or SQL
~~~

Extend to **valid token missing `tenant_id`**, **`tenant-B` holding write scope**, and **tokenless request**. If Kafka is used, explain which tests need a real broker and the limits of mocking the event sender.

### Exercise F — User enumeration across login and password reset

A system returns:

~~~text
POST /login with absent email → 404 USER_NOT_FOUND
POST /login with existing email, wrong password → 401 BAD_PASSWORD
POST /password-reset with absent email → 400 ACCOUNT_UNKNOWN
POST /password-reset with existing email → 202 EMAIL_SENT
~~~

Analyze:

1. Which responses serve as an account-existence oracle?
2. Design safe error codes and messages for login.
3. Design public password-reset responses under a non-disclosing policy.
4. Describe risks if rate limiting or timing still differs across the two branches.
5. Write a JUnit/MockMvc test comparing public status, body, and headers.
6. Explain why putting **Thread.sleep(100)** in login code is not valid proof against timing leaks.

### Exercise G — CSRF and missing scope both return 403

A hybrid app serves:

~~~text
/web/settings   → session cookie + CSRF
/api/stocks     → stateless Bearer JWT
~~~

Design two **SecurityFilterChain** beans or routing policies. Test:

- Session-authenticated `POST /web/settings` without CSRF → rejected.
- Same request with valid CSRF and permission → succeeds.
- Bearer JWT with wrong issuer on `GET /api/stocks` → 401.
- Bearer JWT missing `inventory.read` → 403.
- Tokenless browser valid CORS preflight → matches CORS policy with zero DB writes.

Why can app-wide **csrf.disable()** be dangerous in cookie-using apps?

### Exercise H — Debugging a 500 leaking a JDBC URL

CI catches:

~~~http
HTTP/1.1 500 Internal Server Error

{"message":"jdbc:postgresql://db.prod.internal:5432/app: password authentication failed"}
~~~

Tasks:

1. Identify the layer likely generating the message.
2. Define a safe public response without turning DB auth errors into client auth 401.
3. Identify what server logs/traces must retain for root-cause diagnosis.
4. Add canary assertions verifying body/headers contain no **jdbc:**, **password**, hostnames, or stack traces.
5. Check whether any business writes committed or rolled back when the DB error happened mid-transaction.
6. Explain when **503** fits better than **500**.

### Exercise I — Testing across multiple protocols

A service exposes:

~~~text
REST GET /api/stocks/{sku}
GraphQL query stock(sku: ID!)
gRPC GetStock(sku)
~~~

Build a mapping table for missing credentials, missing permissions, and cross-tenant resources. State what tests must verify for:

- REST **WWW-Authenticate / Problem Details**.
- GraphQL **transport errors vs. execution `errors[]`**.
- gRPC **UNAUTHENTICATED / PERMISSION_DENIED / NOT_FOUND**.
- Row-level ownership on real PostgreSQL.

Do not force every transport to share identical numeric HTTP statuses, yet keep **authorization decisions and privacy policies consistent**.

## 20. Checklist for Reviewing Error Codes and Anti-Leak Controls

- [ ] Clearly separated **authentication** from **authorization**, checking 401 and 403 at the right layers.
- [ ] Bearer 401 returns appropriate **WWW-Authenticate**; bad tokens never leak crypto reasons, subjects, issuer keys, or raw JWTs.
- [ ] Insufficient-scope/role 403 returns safe public messages/codes without listing sensitive policies or roles.
- [ ] **404 resource-concealment** policy is explicitly defined and consistently applied.
- [ ] Foreign and absent resources return indistinguishable public codes, bodies, and headers.
- [ ] SQL queries and `UPDATE`s include **tenant/owner guards**, never checking permissions solely in controllers before scanning whole tables.
- [ ] Fixtures include **two tenants sharing the same business key** with distinct values to catch missing tenant filters.
- [ ] Tokens verify **signature, `exp`, `nbf`, `iss`, and `aud`** per contract.
- [ ] Scopes/roles come from verified identity, never from arbitrary client-sent headers.
- [ ] Tenant ID comes strictly from trusted claims/security context and fails closed if missing.
- [ ] Tests distinguish **jwt()/@WithMockUser** from genuinely signed Bearer tokens decoded through `SecurityFilterChain`.
- [ ] Tested invalid signature, expired token, wrong issuer, and wrong audience—not just malformed-string parser errors.
- [ ] OAuth2 resource server never disables validation when IdP/JWKS is unreachable.
- [ ] HTTP status, **application/problem+json**, **code**, headers, cache policies, and DB state are asserted per contract.
- [ ] Problem Details **status/type/title/detail** are clear; extension **code** values are stable and published.
- [ ] No stack traces, JDBC URLs, SQL, database names, hostnames, credentials, user IDs, or JWTs appear in responses.
- [ ] Validation errors never echo **rejectedValue** containing passwords, tokens, OTPs, API keys, or PII.
- [ ] Unexpected failures return generic 500/503 per classification, never conflated with 401/403/404/409.
- [ ] 400/409/422/429 are used consistently across business and transport contracts.
- [ ] Not all DB exceptions are collapsed into `RESOURCE_NOT_FOUND` or `OUT_OF_STOCK`.
- [ ] Rejected 401/403/404 requests **never alter PostgreSQL state**.
- [ ] When reservations/outbox/Kafka exist, denied requests emit zero external events or side effects.
- [ ] Authorization runs prior to business mutations and is reinforced at data boundaries to mitigate TOCTOU.
- [ ] Session-based web APIs enforce and test CSRF; **csrf.disable()** is never copied blindly.
- [ ] CORS preflight, allowed origins, and credentials are tested explicitly; CORS is never treated as authorization.
- [ ] `Cache-Control` and CDNs/proxies cannot leak responses across tenants or `Authorization` headers.
- [ ] Redirects, `Set-Cookie`, and session attributes expose neither access/refresh tokens nor open redirects.
- [ ] Login and password reset enforce anti-**user enumeration** response policies across status, body, and headers.
- [ ] Timing-leak immunity is never concluded solely from a short CI timing test.
- [ ] GraphQL/gRPC/WebSocket follow protocol-specific error semantics while preserving identity/tenant/privacy invariants.
- [ ] Spring TestContext caching and Testcontainers lifecycles never retain stale JDBC or key configurations.
- [ ] Fixtures use distinct IDs, clean up in FK order, and never truncate sibling tests' data.
- [ ] Test reports and logs never print JWTs, private keys, passwords, API keys, or secret canaries.
- [ ] CI runs real Gradle/JUnit suites against real PostgreSQL when verifying row-level security and transactions.
- [ ] Explicit matrix separates unit, slice, full integration, IdP, Kafka, and gateway tests without overclaiming coverage.

**Remember:** A secure API does more than **reject invalid requests**—it must **return the right error code, disclose only permitted information, and produce zero side effects on denial**. **401** signals unauthenticated or invalid credentials; **403** signals insufficient permissions; **404** can conceal resource existence per policy. Integration tests with **JUnit, Spring Security, Spring TestContext, MockMvc, and PostgreSQL Testcontainers** must assert **statuses, headers, Problem Details, real data, and absence of tenant/token/SQL leaks** together, maintaining a secure, CI-stable contract.
