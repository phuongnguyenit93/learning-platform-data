# Collecting Redacted Evidence and Confirming Root Cause Through Testing

In the **INTEGRATION_API_REST** module, learners design REST APIs around resources, URIs, HTTP methods, and status codes, while building data contracts, pagination, caching, idempotency, OpenAPI specs, authentication, authorization, error handling, and tests using Java/Spring or equivalent stacks. When an API fails, all of these concepts must work together to answer two questions: **What actually happened?** and **Which test proves the root cause while preventing recurrence?**

This lesson belongs to the **Troubleshooting** chapter. Its focus is gathering sufficient evidence across client → gateway → application → dependencies while storing and sharing only redacted or minimized data, then verifying hypotheses through repeatable experiments. Examples use an order-management REST API with Spring Security, though the methodology applies equally to gateways, service meshes, and other frameworks.

## 1. Distinguishing Symptom, Evidence, Hypothesis, and Root Cause

An incident often begins with a report like: "A customer with permission to read orders gets `403` on `GET /v1/orders/{orderId}`." That statement does not yet identify the root cause.

| Concept | How to recognize it | Example |
| --- | --- | --- |
| **Symptom** | Externally observed system behavior | A request receives `403 Forbidden` |
| **Evidence** | Correlatable trace with timestamp and collection source | Trace shows authentication succeeded, then failed during authority check |
| **Hypothesis** | An explanation with a testable prediction | JWT has scope `orders.read`, while the security rule expects a different authority name |
| **Confirmed root cause** | Hypothesis matches traces and is separated from alternatives by tests | Same principal, resource, and policy: wrong rule returns `403`, fixed rule returns `200`; missing scope still returns `403` |
| **Recurrence prevention** | Tests/monitoring protecting the verified behavior | Valid-access and denied-access tests added to CI |

Never conclude "authentication bug" just from `401`, or "database bug" just from a slow query in a trace. HTTP codes describe **external behavior**; logs, traces, configs, and controlled tests distinguish internal mechanisms. Temporal correlation alone never proves causation.

### Sufficient-Evidence Rule

A well-grounded conclusion should answer:

1. Which request, in which environment and version, at what UTC time failed?
2. What did the REST/OpenAPI contract expect, and what actually occurred?
3. How did the gateway, auth/authz filters, controller, and dependencies process the request?
4. Does changing **one suspected variable** shift the outcome as predicted?
5. Are there control tests ruling out alternative explanations?
6. Is there proof the fix neither widens access nor breaks the API contract?

## 2. Workflow from Incident to Verifiable Conclusion

```mermaid
flowchart TD
    A["Record symptom and scope"] --> B["Collect minimal evidence"]
    B --> C["Redact sensitive data before storing/sharing"]
    C --> D["Correlate HTTP, logs, traces, metrics, and version"]
    D --> E["Form falsifiable hypotheses"]
    E --> F["Reproduce with synthetic fixture data"]
    F --> G{"Does the test isolate the cause?"}
    G -- "No" --> D
    G -- "Yes" --> H["Fix root cause and add regression tests"]
    H --> I["Verify behavior, security, and operations"]
    I --> J["Archive redacted incident report"]
```

Steps may run in parallel during live production mitigation, yet **raw sensitive data in logs must never be turned into shared artifacts**. Whenever evidence comes from live systems, apply access controls, retention limits, and organizational data policies from the moment of collection.

### Step 1 — Frame the Scope

Record explicitly:

- First occurrence and active error window in **UTC with timezone**; client and server clocks can skew.
- Environment (local, test, staging, production), region, service name, build/commit, config version, and OpenAPI contract version.
- Error rate, request types, affected client/resource count, and continuous vs. intermittent behavior.
- Expected outcome: e.g., "Valid JWT with scope `orders.read`, owning the order, must receive `200`."
- Observed outcome: status, stable error code, latency, relevant headers, and timestamps.

Never assume "all users are broken" from a single sample. For timeouts and retries, separate **no response received** from **server never executed**: a request may have committed even though the client timed out.

### Step 2 — Select and Bound Evidence Sources

| Source | Useful data | What to keep out of shared bundles |
| --- | --- | --- |
| **HTTP client** | Method, route template, status, error code, timestamp, request ID, duration, control headers like `Retry-After` | `Authorization`, `Cookie`, access/refresh tokens, URLs with personal IDs, raw request/response bodies |
| **Gateway / load balancer** | Request ID, upstream service, gateway and upstream statuses, timings, retry count, policy decision | Raw URIs, identifying client IPs, auth headers, private mTLS details |
| **Application** | Trace/span ID, route template, normalized exception type, policy checks, build/config tags | Stack traces with input values, SQL bindings, serialized entities, raw JWT claims |
| **Dependencies** | Operation name, status, latency, error category, timeout/circuit-breaker timestamps | Third-party payloads, credentials, SQL queries with PII parameters |
| **Metrics** | RPS, error rate by route/status, p50/p95/p99, saturation, retry frequency | Metric labels with emails, user IDs, or order IDs that leak data and inflate cardinality |
| **System changes** | Deployments, feature flags, permission edits, schema, cache, and config diffs | Secrets inside config diffs or environment-variable dumps |

Start with a **narrow time window** and representative requests (failing and succeeding) before expanding. Bound size, time range, and record counts. Never enable full request-body or token debug logging in production just to "get enough data".

## 3. Redaction Must Happen Before Creating Shared Evidence

### 3.1. Prefer an Allowlist of Permitted Fields

The safest strategy is **building a fresh evidence record strictly from approved fields** (allowlist). Never dump full requests and rely solely on regexes to scrub secrets: sensitive values hide inside query strings, paths, nested JSON, custom headers, exception messages, and trace attributes.

| Data type | Recommended handling | Reason |
| --- | --- | --- |
| Bearer tokens, API keys, cookies, passwords, private keys, secrets | **Remove completely**; keep `credentialPresent=true/false` only if truly needed | Even expired tokens can leak claims or internal details |
| Emails, phone numbers, addresses, names, IPs, device IDs | Omit or replace with policy-compliant pseudonyms | Separates real users from diagnostic bundles |
| `/orders/ord-xyz` and PII query strings | Use route template `/orders/{orderId}`; keep query parameter names only if needed | URIs and queries are logged across many layers |
| Order/user/tenant IDs needed to correlate logs | Consistent **per-incident pseudonyms**, e.g., `order-A`, `principal-A` | Preserves relationships across requests without exposing real IDs |
| Request/response bodies | Omit by default; if needed, construct synthetic payloads preserving shape and types | Bodies may hold payment, profile, or user content |
| JWT claims / permissions | Keep only auth state and shareable authority/scope names | Allows rule verification without storing raw JWTs |
| SQL, cache keys, exceptions | Keep operation/error category; replace sensitive parameters with placeholders | Diagnoses technical faults without exposing data |

**Pseudonymization differs from full anonymization.** When correlating logs, use an access-restricted mapping table or keyed HMAC managed separately per incident. Avoid bare SHA-256 hashes of emails, phone numbers, or guessable values, which attackers can dictionary-attack. Never commit keys or mapping tables into tickets, logs, or repositories.

When original identifiers are strictly required for security investigations, view them only in access-restricted vaults under proper authorization. Shared collaboration bundles must remain redacted. Also check snapshots, exporters, trace backends, message queues, and alerting systems, since sensitive data gets copied across all of them.

### 3.2. Example Minimized HTTP Evidence Bundle

Hypothetical scenario: an authorized request to read an order returns `403`. The content below uses **illustrative data only**, not a real request copy:

```json
{
  "incidentId": "INC-DEMO-014",
  "capturedAtUtc": "2026-11-18T14:10:00Z",
  "environment": "staging",
  "service": "INTEGRATION_API_REST",
  "build": "demo-build-42",
  "method": "GET",
  "routePattern": "/v1/orders/{orderId}",
  "queryParameterNames": [],
  "principalRef": "principal-A",
  "resourceRef": "order-A",
  "requestId": "req-demo-001",
  "traceId": "trace-demo-001",
  "authentication": {
    "validated": true,
    "authorities": ["SCOPE_orders.read"],
    "tokenStored": false
  },
  "response": {
    "status": 403,
    "errorCode": "ACCESS_DENIED",
    "durationMs": 28
  },
  "requestBodyStored": false,
  "responseBodyStored": false,
  "redactionPolicyVersion": "v1"
}
```

This record preserves everything needed to check **status**, **policy**, **route**, **cross-layer correlation**, and **deployment version**, without storing raw tokens, real resource IDs, or bodies. If scope names themselves are restricted internal metadata, replace them with policy labels like `required-permission-A` and keep the mapping in a restricted vault.

Error responses themselves should also be safe to share:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
X-Request-Id: req-demo-001

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_DENIED",
  "requestId": "req-demo-001"
}
```

RFC 9457 `application/problem+json` may include extensions like `code` and `requestId`, while omitting stack traces, JWTs, SQL, internal conditions, or resource existence when policy requires hiding it. In real projects, align field names with the published API contract.

### 3.3. Safe Logging in Java/Spring

Once Spring MVC matches an endpoint, `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` exposes the **route template** instead of the raw URI containing IDs. The snippet below shows an interceptor logging only minimal allowlisted fields:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
public class SafeHttpEvidenceInterceptor implements HandlerInterceptor {
    private static final Logger LOG =
            LoggerFactory.getLogger(SafeHttpEvidenceInterceptor.class);

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Object pattern =
                request.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        String route = pattern instanceof String
                ? (String) pattern
                : "<unmatched>";

        LOG.info("http method={} route={} status={}",
                request.getMethod(), route, response.getStatus());
    }
}
```

Register via `WebMvcConfigurer#addInterceptors`. The route pattern is available only after Spring matches a handler; requests rejected by security filters before MVC have no matched pattern, so the interceptor logs `<unmatched>` instead of falling back to the raw URL. With distributed tracing, include trace IDs from a **trusted** tracing context and control log access. Never log raw `request.getRequestURI()`, `getQueryString()`, `getHeader("Authorization")`, `getParameterMap()`, or request bodies.

In production, choosing interceptors, filters, or gateway instrumentation depends on the request path; verify coverage for failures **before the controller** too. Test redaction using recognizable canary secrets/PII to prove none appear in logs or trace systems.

### 3.4. Final Check Before Sharing

Before attaching to a ticket, issue, PR, or sharing across teams:

- Review text, attachments, screenshots, HAR files, trace exports, and filenames.
- Scan for credentials, PII, restricted internal hostnames, query strings, JWT claims, raw bodies, and value-laden stack traces.
- Verify **consistent** pseudonyms so the same entity keeps one label throughout the investigation.
- Document owner, access controls, storage location, retention/deletion deadline, and redaction policy version.
- Respect real security rules: "redacted" does not mean "safe to post publicly".

## 4. Correlating Evidence Along the Request Path

A REST request may traverse CDNs, reverse proxies, gateways, authentication filters, authorization rules, controllers, business services, databases, and queues. Order events by **request ID/trace ID**, using timestamps, parent–child spans, and upstream metadata to find where the failure occurred. Never join purely on timestamps, as machine clocks drift.

Example redacted timeline:

| Time (UTC, illustrative) | Component | Verifiable event |
| --- | --- | --- |
| 14:10:00.000 | API Gateway | Received `GET /v1/orders/{orderId}`, assigned `req-demo-001` |
| 14:10:00.010 | Resource server | JWT verified valid; raw token not stored |
| 14:10:00.017 | Authorization layer | Principal holds `SCOPE_orders.read`; active policy requires a different authority |
| 14:10:00.028 | API Gateway | Returned `403`; upstream status was also `403` |

This table is **synthetic illustrative data**, not a real incident finding. If the gateway reports `403` with no matching application span, inspect gateway/WAF first. If the app returns `200` while the gateway returns `502`, inspect upstream connectivity/forwarding. If `5xx` spikes after a schema change, correlate commits/configs with exception categories and dependency queries.

For timeouts, distinguish `connection timeout`, `read timeout`, gateway `504`, and app `500`—each has its own verification path. For caching, inspect `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, and `304` per contract; never put personal data into logged cache keys or mis-scoped shared caches.

## 5. Turning Evidence into Falsifiable Hypotheses

A concise hypothesis table prevents guessing:

| Hypothesis for `GET /v1/orders/{orderId}` returning `403` | Prediction if true | Distinguishing test |
| --- | --- | --- |
| **H1. Invalid/expired token** | Under standard resource server config, auth fails before authz, typically returning `401` | Test valid vs. expired test tokens in test env; inspect auth entry point |
| **H2. Authority name mismatches policy** | Token authenticates, principal holds `SCOPE_orders.read`, yet rule checks a different string | Keep principal and fixture fixed; change only the rule in test and compare status/policy logs |
| **H3. Resource outside principal/tenant** | With identical scope, someone else's resource is still denied | Test `own-order` vs. `foreign-order` per policy; verify `403`/`404` per contract |
| **H4. Gateway denied before app** | Rejected requests have no application span | Correlate gateway policy/status with app traces and routes |
| **H5. Mis-scoped cache response** | Failure tracks cache hits, user/context, or keys | Use isolated user/tenant fixtures, verify cache keys/`Cache-Control`, compare under controlled cache bypass |

**Never treat `403` as self-sufficient proof of H2.** Multiple rules can overlap, such as missing scope *and* wrong tenant; experiments must hold other variables constant. If an authority mapping bug is found, fix the authority name **while preserving resource ownership checks**. Removing authorization checks to turn `403` into `200` creates a security vulnerability.

In a hypothesis log, record **supporting evidence**, **contradicting evidence**, **next check**, and **outcome**. Disproved hypotheses are still valuable because they narrow the search space.

## 6. Reproducing Failures in a Controlled Environment

Effective order:

1. Build **synthetic** test fixtures for principal, tenant, resource, and permissions. Preserve structural relationships (ownership, scopes, policies) without copying production data.
2. Pin confounding variables: code/config versions, timezone, clock, seed data, network stubs, cache state, retry policies, and feature flags.
3. Write a failing test capturing expected behavior before fixing (whenever feasible).
4. Change only the suspected factor and re-run the exact same test to compare.
5. Add negative and boundary tests ensuring the fix neither widens access nor skews the contract.
6. Record before/after build/config versions and link results under the same case ID.

Never replay write requests carelessly into production. For `POST`/`PATCH`/`DELETE`, reproduce in an isolated environment using test doubles, clean rollbacks, or proper idempotency keys. Retries after timeouts can create duplicate transactions on non-idempotent endpoints; a test that "didn't time out" does not prove "no duplicates".

### Example: Confirming an Authority Mapping Bug in Spring Security

Suppose a service uses an OAuth2 JWT resource server. Spring Security's default converter typically maps scope `orders.read` to granted authority `SCOPE_orders.read`. If a rule checks `hasAuthority("orders.read")`, an otherwise valid authenticated request gets `403`.

The configuration below shows the **expected rule** for the order-read endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
            .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated()
    );
    http.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
    return http.build();
}
```

This is a minimal example of **authority naming**; controllers/services must still enforce ownership/tenant checks where needed. Projects using a custom `JwtGrantedAuthoritiesConverter` may apply a different prefix, so rules must match actual mappings. Also inspect overlapping method-security and gateway rules.

An integration test with Spring Boot, JUnit 5, Spring Security Test, and MockMvc can lock down security boundaries. The snippet assumes fixture `order-owned` exists and belongs to `user-fixture`, loaded via your project's test setup:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {
    @Autowired MockMvc mockMvc;

    @Test
    void validReaderCanReadOwnOrder() throws Exception {
        mockMvc.perform(get("/v1/orders/order-owned")
                .with(jwt()
                    .jwt(token -> token.subject("user-fixture"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
                .andExpect(status().isOk());
    }

    @Test
    void authenticatedUserWithoutReadScopeIsForbidden() throws Exception {
        mockMvc.perform(get("/v1/orders/order-owned")
                .with(jwt()
                    .jwt(token -> token.subject("user-fixture"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders.write"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedRequestIsUnauthorized() throws Exception {
        mockMvc.perform(get("/v1/orders/order-owned"))
                .andExpect(status().isUnauthorized());
    }
}
```

If your API returns `404` to avoid revealing resource existence, assert `404` for **cross-owner** calls per contract and threat model—never assume every unauthorized read returns `403`. Returning `403` for missing scope and `401` for unauthenticated calls reflects typical resource server defaults; custom gateways/entry points may differ and must be verified against the real system.

**Limitation of `jwt()`:** Spring Security Test builds a mock authentication solely for testing authorization; it **does not** verify JWT signatures, issuer, audience, expiration, JWKS rotation, or gateway traversal. Cover those with dedicated integration/contract tests using a mock issuer or controlled test environment.

The verification sequence for H2 is: confirm valid behavior fails before the fix; verify the principal carries the expected authority; fix the mapping/rule; confirm valid calls pass; and confirm missing-scope and cross-tenant calls still fail. Seeing tests pass after a change without first proving they failed for the suspected reason gives low root-cause confidence.

## 7. Matching Test Types to Failure Mechanisms

| Suspected mechanism | Tests to add | Passing signal |
| --- | --- | --- |
| Route / HTTP method / status mapping | MVC/controller tests and OpenAPI contract tests | Right methods, `400/404/405/409`, and Problem Details match contract |
| AuthN / AuthZ | Mock-token security tests, real JWT validator tests in isolation, scope/tenant tests | `401`, `403`, `200`/`404` per policy; zero privilege escalation |
| Payload / validation | Boundary, schema, wrong content type, empty/oversized inputs | `400` or `415` with stable error codes; no sensitive inputs echoed |
| Idempotency / retries | Integration tests with same idempotency key, post-timeout retries, concurrent duplicates | Single business side effect; replays honor contract |
| Caching / pagination | Per-user/tenant cache key tests, ETag/`304`, cursors, stable sorting | Zero cross-tenant leaks; no off-contract skips/duplicates |
| Dependency / network timeouts | Tests with fake downstreams, controlled latency/fault injection | Bounded timeouts and retries; zero retry storms |
| Logging / redaction | Log tests containing recognizable fake secrets, PII, and URLs | Zero raw tokens or sensitive queries/bodies; route and trace IDs preserved |
| Performance / intermittent errors | Bounded load tests measuring p95/p99, concurrency, and resource pools | Error rate and latency stay within thresholds with no extra side effects |

For race conditions, "close timestamps" are insufficient—test genuine concurrency with barriers, data preconditions, and commit counts. For environment bugs, reproduce with production-like configs on synthetic test data. For API contract changes, test legacy clients, headers, statuses, and schemas rather than a single happy-path `200`.

## 8. Multi-Layer Fix Verification

After fixing, compare **before/after** using the exact same fixtures:

| Check | Before fix (illustrative) | Expected after fix |
| --- | --- | --- |
| Valid JWT, right scope, right owner | `403` | `200` with schema-valid response |
| Valid JWT, missing scope | `403` | **Still `403`** |
| Unauthenticated request | `401` | **Still `401`** |
| Right scope, different tenant's resource | Denied per policy | **Still denied**, zero data leaked |
| HTTP traces / logs | Shows `403` at authorization | Shows `200` trace with zero tokens/PII |
| Route metrics | Elevated `403` on valid calls | Error rate drops in scope; `5xx` unchanged |

A valid fix requires both **positive tests** (permitted calls succeed) and **negative tests** (forbidden calls fail). For production incidents, monitor a sufficient post-deploy/canary window: route/status error rates, latency, retry counts, anomalous calls, and log redaction. Never equate "test suite green" with "production root cause eliminated" when traffic and environments differ.

### Acceptance Criteria for a Root-Cause Conclusion

- Case ID and redacted evidence chain correlating HTTP → logs/traces → config/build.
- At least one alternative hypothesis documented along with the test that ruled it out.
- Pre-fix failing reproduction test or documented pre-fix failure conditions, yielding expected output post-fix on identical inputs.
- Boundary and negative tests preventing regressions and security flaws.
- Verification results from an appropriate environment with explicit scope limitations noted.
- Evidence bundle contains only allowlisted fields, stored with proper access control and retention.

## 9. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Attaching raw cURL/HAR containing Bearer tokens or cookies | Leaks credentials in tickets, chat, and PRs | Build redacted HTTP samples and use dummy tokens in tests |
| Logging raw paths/queries/bodies for "easy search" | Exposes IDs, emails, addresses, and user data | Log route templates and allowlisted fields only |
| Hashing emails/phones with bare SHA-256 | Vulnerable to dictionary reversal | Omit unless required; if linking is needed, use scoped keyed pseudonyms/HMAC |
| Changing multiple settings in one experiment | Cannot tell which change fixed it | Vary one factor at a time, snapshotting versions/configs |
| Writing only `200` happy-path tests | Risks silently granting access to unauthorized callers | Include `401`, `403`, and ownership/tenant checks |
| Mocking JWTs and claiming JWT validation works | Misses issuer/audience/signature/expiry/JWKS bugs | Run real integration tests on the auth validation path |
| Replaying production `POST`s after timeouts | Risks duplicate transactions | Use isolated environments, idempotency, and side-effect checks |
| Deleting logs immediately or keeping forever | Loses auditability or increases data exposure | Follow retention policies and store linked redacted reports |
| Equating correlation with causation | Fixes unrelated code while the bug returns | Use tests with falsifiable predictions |

## 10. Practice Exercise

**Scenario:** `GET /v1/orders/{orderId}` enforces two policy layers: scope `orders.read` and membership in the tenant owning the order. After a deployment, valid clients get `403`, while unauthenticated requests still get `401`.

1. Create a JSON evidence bundle like Section 3.2 for two requests: one failing, one succeeding on the old release. Keep route, status, trace ID, and version while excluding tokens, real IDs, and bodies.
2. Write at least three hypotheses with distinguishing predictions: scope mapping, ownership/tenant rules, and gateway policy. Specify which extra logs/traces are needed.
3. Build fixtures with `user-A` in `tenant-A`, `order-A` in `tenant-A`, and `order-B` in `tenant-B`—never copying real data.
4. Write tests proving `200` with right scope and tenant, `403` when missing scope, `401` when unauthenticated, and `403` or `404` across tenants per contract.
5. Introduce the mapping bug in a controlled test, confirm the `200` test flips to `403`, restore the valid rule, and re-run. Record before/after results.
6. Inject recognizable dummy token/email values in a logging test. Verify saved logs omit those values while retaining route templates and request IDs.
7. Write a short report covering symptom, redacted evidence, hypotheses, distinguishing tests, fix, regression outcomes, and unverified scope.

**Self-assessment criteria:** someone else can reproduce the results from synthetic fixtures, see why the root cause follows from the evidence, and read the full report without seeing any production tokens, PII, or payloads.

## 11. Reusable Investigation Report Template

```text
Incident: <case-id>
Service / Environment / Build: <service> / <env> / <version>
Window (UTC): <start> .. <end>
HTTP contract: <method> <route-template>, expected <status/schema>
Observed: <status/error-code/latency>, requestId <safe-id>, traceId <safe-id>
Impact: <scope and sample size; no direct identifiers>
Evidence: <redacted HTTP record>, <trace spans>, <metrics>, <config diff ref>
Hypotheses:
  H1: <prediction> -> <test> -> <result>
  H2: <prediction> -> <test> -> <result>
Confirmed cause: <mechanism + evidence, or still unconfirmed>
Change: <code/config change + version>
Verification: <before/after + positive/negative tests + environment>
Redaction: <policy/version, location/access, retention>
Open questions: <remaining uncertainty>
```

The essence of REST API troubleshooting is **capturing enough evidence to verify without hoarding unnecessary data**, and **backing every conclusion with tests that separate competing causes**. A fix is trustworthy only when it preserves HTTP contracts, security, retry/idempotency semantics, and post-deployment observability.
