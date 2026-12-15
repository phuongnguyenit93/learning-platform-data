# Testing Missing Scope: Verifying Access Tokens with Insufficient Permissions

## 1. Purpose of the Test

An access token can be valid in terms of signature, issuer, and expiration yet still lack sufficient permission to perform an operation. For instance, a token allowing someone to read orders does not implicitly allow cancelling orders. **Testing missing scope** verifies that the resource server properly rejects requests when a token lacks the required scope while still allowing requests that hold sufficient permissions.

Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this test bridges token authentication with API authorization. Learners need to understand who a token was issued for, by which issuer, for which audience, whether it is still valid, which scopes it contains, and how the target service maps those scopes into executable permissions. The scope of this lesson covers JWTs and opaque tokens, access tokens, OAuth 2.0/OIDC, resource server APIs, and token exchange scenarios where scopes are narrowed.

After this lesson, learners will be able to:

- Distinguish invalid tokens from valid tokens lacking permissions.
- Identify the required scopes for each endpoint and HTTP method.
- Write tests for tokens with missing scopes, wrong scopes, sufficient scopes, and narrowed scopes after exchange.
- Verify HTTP status codes, response headers per API contract, and absence of business execution upon rejection.
- Choose the right testing layer to verify claim mapping, token validation, and authorization decisions.

## 2. Where Does Scope Fit in Security Decisions?

Scope describes the extent of access granted by the authorization server to a client/token in a given context. The resource server applies its own policy to decide whether a scope permits a specific operation. For example:

| API | Required Scope | Permitted Action |
| --- | --- | --- |
| **GET /orders/{id}** | **orders.read** | Read an order |
| **GET /orders** | **orders.read** | List orders within allowed data boundaries |
| **POST /orders** | **orders.write** | Create an order |
| **POST /orders/{id}/cancel** | **orders.cancel** | Cancel an order |
| **GET /admin/audit** | **audit.read** | Read audit data restricted to authorized roles |

A scope name is only part of the policy. Having **orders.read** does not mean a user may read every order: the API may also check tenant, record owner, business state, or other attributes. Scope is also not automatically synonymous with user role. Roles usually describe standing within the system; scopes usually bound the permissions granted to a client/token for a resource or use case.

A token may carry different claims depending on the issuer and token type:

- JWT access tokens commonly carry scope information in the **scope** claim (a space-delimited string) or a claim like **scp** depending on provider conventions.
- Opaque access tokens do not let the resource server read claims directly from the token; the server typically checks via introspection or another trusted lookup mechanism. Introspection responses may return **active**, **scope**, **client_id**, **sub**, **aud**, **exp**, and optional metadata depending on support.
- ID tokens carry user authentication info for OIDC clients; never use an ID token instead of an access token to call resource APIs.

Do not assume every JWT uses the same claim name or every authorization server represents scopes identically. The resource server must explicitly configure how verified data is converted into internal authorities/permissions.

### 2.1 Distinguishing Authentication and Authorization

| Scenario | Question | Typical HTTP Result |
| --- | --- | --- |
| No access token sent | Has the request been authenticated? | **401 Unauthorized** |
| Token has bad signature, is expired, wrong issuer, or unusable | Is the token valid for the resource server? | **401 Unauthorized** |
| Valid token lacking required scope | Does the authenticated principal have permission to do this? | **403 Forbidden** |
| Sufficient scope, but principal does not own the resource | Does the data access policy allow it? | **403 Forbidden** or **404 Not Found** per resource-hiding policy |
| Valid token, sufficient scope, all other conditions satisfied | Is the operation allowed to proceed? | Success status per endpoint contract |

For Bearer tokens, RFC 6750 defines the **invalid_token** and **insufficient_scope** errors. When a token is valid yet lacks permission, the resource server usually returns **403** and may include the header:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.cancel"
Content-Type: application/json

{"error":"insufficient_scope"}
~~~

Actual headers and bodies depend on the protocol, framework, and API contract. Avoid returning internal policy details, lists of administrative permissions, or sensitive data just to explain why a request was denied. If the API intentionally conceals resource existence using **404**, tests must verify that exact declared policy.

Key point to remember: **401 usually states that the request lacks valid authentication credentials; 403 usually states that the identity was authenticated but lacks sufficient permissions.** Never use an expired token to test missing scope, because the request will stop at authentication before scope policy is even evaluated.

## 3. Define the Scope Contract Before Writing Tests

First, build a permission table per endpoint. Clearly document which scopes are required, whether scopes combine via AND or OR, whether alternative scopes exist, and what additional data conditions apply.

For example, suppose an API enforces:

- **GET /reports**: requires **reports.read**.
- **POST /reports**: requires **reports.write**.
- **POST /reports/{id}/publish**: requires both **reports.write** and **reports.publish**.
- **GET /profile**: accepts either **profile.read** or **profile.admin**.

When two scopes are required simultaneously, a token holding only one must be rejected. When two scopes are alternatives, holding either one is accepted per policy. This is an easy place for tests to get wrong if the test author only looks at scope names without reading the authorization contract.

| Rule | Token | Expected Result |
| --- | --- | --- |
| Requires one scope | Has **reports.read** | Passes scope check |
| Requires one scope | Only has **reports.write** | Rejected |
| Requires both scopes | Has **reports.write** and **reports.publish** | Passes scope check |
| Requires both scopes | Only has **reports.write** | Rejected |
| Accepts either scope | Has **profile.read** | Passes scope check |
| Accepts either scope | Has **profile.admin** | Passes scope check |
| Accepts either scope | Only has **reports.read** | Rejected |

"Passing the scope check" does not automatically mean the request succeeds. Checks for tenant, ownership, resource state, rate limits, and business rules must still run.

## 4. Missing Scope Test Matrix

A balanced test suite needs both negative and positive cases. Negative tests prove missing permissions are rejected; positive tests prove the endpoint is not mistakenly locked out and scope mapping works properly.

| ID | Token/Request | Expected Result | What to Verify |
| --- | --- | --- | --- |
| MS-01 | No token | **401** | Authentication is mandatory |
| MS-02 | Expired token or invalid signature | **401** | Authentication failure classified properly, not confused with missing scope |
| MS-03 | Valid token, no scopes | **403** | Missing required permission |
| MS-04 | Valid token, only other scopes | **403** | Permissions not granted from similar-looking scopes |
| MS-05 | Token with exact required scope | Passes authorization | Positive test; business logic returns fixture result |
| MS-06 | Token with required scope plus extra scopes | Passes if policy allows | Extra scopes do not break valid permissions |
| MS-07 | Policy requires A and B, token has only A | **403** | AND rule is enforced |
| MS-08 | Policy accepts A or B, token has B | Passes authorization | OR rule is enforced |
| MS-09 | Token with right scope but wrong audience | **401** or auth failure per contract | Scope does not compensate for wrong audience |
| MS-10 | Token with right scope, subject does not own resource | **403/404** per policy | Scope does not bypass ownership checks |
| MS-11 | Token exchange yields narrower scopes than requested | Target API rejects operations needing dropped scope | **requested_scopes** and **granted_scopes** are distinguished |
| MS-12 | Scope claim has invalid format | Reject per policy | Do not infer permissions from malformed data |

For every rejected case, also verify:

1. Business controllers/services perform no data mutations.
2. Sensitive data is not returned in the response.
3. Audit/security events record the decision and safe reason code per system design.
4. Response does not leak tokens, signatures, secrets, or full private claims.
5. If the API commits to **WWW-Authenticate**, the header carries the proper error; if it does not commit to it, avoid asserting things outside the contract.

## 5. Request Examples for API Testing

Suppose endpoint **POST /orders/ORD-100/cancel** requires **orders.cancel**. The token values below are placeholders only; never use production tokens in tests or documentation.

**Case A — Token lacks the required scope**

~~~http
POST /orders/ORD-100/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_WITHOUT_ORDERS_CANCEL>
Content-Type: application/json

{"reason":"duplicate"}
~~~

Expectation: request is rejected per contract (**403** with Bearer **insufficient_scope** when applying RFC 6750); order state remains unchanged.

**Case B — Token has only read scope**

~~~http
POST /orders/ORD-100/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_WITH_ORDERS_READ>
Content-Type: application/json

{"reason":"duplicate"}
~~~

Expectation: rejected. **orders.read** must never be implicitly promoted to **orders.cancel**.

**Case C — Token has the exact scope**

~~~http
POST /orders/ORD-100/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_WITH_ORDERS_CANCEL>
Content-Type: application/json

{"reason":"duplicate"}
~~~

Expectation: passes scope check; final outcome depends on token still being valid, matching audience, subject having access to the order, and order-state rules.

When using **curl**, do not enable verbose mode or save headers containing tokens into shared logs. Obtain tokens from test fixtures or controlled test environments; never paste real bearer tokens into issues, chats, CI output, or screenshots.

## 6. Layer-by-Layer Testing

### 6.1 Unit Tests for Policy

Unit tests isolate the authorization decision function to verify AND/OR logic, scope mapping, and edge cases. Inputs should be normalized authority sets from the authentication component, not unverified JWT strings.

Illustrative logic example:

~~~java
import java.util.Set;

final class OrderPolicy {
    boolean canCancel(Set<String> authorities) {
        return authorities.contains("SCOPE_orders.cancel");
    }
}
~~~

Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class OrderPolicyTest {
    private final OrderPolicy policy = new OrderPolicy();

    @Test
    void deniesWhenCancelScopeIsMissing() {
        assertFalse(policy.canCancel(Set.of("SCOPE_orders.read")));
    }

    @Test
    void allowsWhenCancelScopeIsPresent() {
        assertTrue(policy.canCancel(Set.of("SCOPE_orders.cancel")));
    }

    @Test
    void doesNotInferCancelFromSimilarScopeName() {
        assertFalse(policy.canCancel(Set.of("SCOPE_orders.cancel.read")));
    }
}
~~~

This unit test checks only pure policy logic. It does not check HTTP status, JWT signature, issuer, audience, expiry, or introspection.

### 6.2 HTTP Integration Tests with Spring Security

With Spring Security Resource Server, an endpoint can require the authority **SCOPE_orders.cancel**. Illustrative configuration:

~~~java
http
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.POST, "/orders/*/cancel")
            .hasAuthority("SCOPE_orders.cancel")
        .requestMatchers(HttpMethod.GET, "/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().authenticated()
    )
    .oauth2ResourceServer(oauth2 -> oauth2.jwt());
~~~

Example MockMvc test checking the authorization layer:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderAuthorizationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void rejectsAuthenticatedTokenWithoutCancelScope() throws Exception {
        mockMvc.perform(post("/orders/ORD-100/cancel")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void allowsTokenWithCancelScopePastAuthorizationFilter() throws Exception {
        mockMvc.perform(post("/orders/ORD-100/cancel")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.cancel"))))
            .andExpect(status().isOk());
    }
}
~~~

This example must be adapted to the application's actual controllers, security configuration, and status codes. **jwt()** in Spring Security Test constructs a mock authentication for the request; it **does not verify JWT signature, issuer, audience, or expiry like the production decoder**. This test is suitable for verifying permissions at the HTTP layer. Separate tests are required for the JWT decoder and claim-to-authority converter.

If the endpoint returns **202**, **204**, or another business status, update the assertion to match the contract. Positive tests also need proper fixtures and mocked services to prove the request passed through the policy rather than accidentally bypassing the security filter chain.

### 6.3 Testing JWT Claim Mapping

For JWT access tokens, verify at minimum:

- Signature is verified using a trusted key and allowed algorithm.
- **iss** matches a trusted issuer.
- **aud** contains the resource server receiving the token.
- **exp** is still valid; check **nbf** if present.
- The scope claim is parsed according to the exact format committed by the issuer.
- The converter builds authorities only from verified tokens; never use data from unverified synthetic JWTs bypassing the decoder.

A common bug occurs when the authorization policy requires **SCOPE_orders.cancel**, yet the converter reads **scp** while the issuer emits **scope** (or vice versa). In that case, a permitted token is still denied by the API. Test the converter using JWT fixtures with valid test signatures and schema-compliant claims, alongside fixtures with missing claims, wrong types, or wrong issuer/audience. Do not disable signature checks in integration tests merely to speed up test runs.

### 6.4 Testing Opaque Tokens and Introspection

For opaque tokens, the resource server does not parse JWT claims itself. Tests must verify the introspection interaction and final decision:

| Mocked Introspection Response | Expectation |
| --- | --- |
| **active: true**, scope includes **orders.cancel**, valid audience | Passes scope check |
| **active: true**, only **orders.read** | Rejected for missing scope |
| **active: false** | Unauthenticated token, typically **401** |
| Introspection timeout/5xx | Handle per approved fail-closed/fail-open policy; safe default for sensitive APIs is denying access when verification fails |
| **active: true**, missing or wrong audience | Reject per validation policy |

If the resource server caches introspection responses, test both TTL and invalidation. A revoked token could continue being accepted during the cache window if the system lacks an update mechanism; this is a token lifecycle risk, not solely a scope-comparison bug.

### 6.5 End-to-End Testing Through the Authorization Server

End-to-end tests use test clients/users with varying privileges to obtain real tokens from a test authorization server. Confirm:

1. Client requests only permitted scopes.
2. Authorization server returns the granted scopes; never assume **granted = requested**.
3. Resource server validates the token and maps scopes per contract.
4. API rejects out-of-scope operations and allows in-scope operations.
5. Expired/revoked tokens are handled per caching/introspection design.

This layer catches configuration mismatches between issuer and resource server. It is slower than unit/integration tests, so run it selectively in pipelines or dedicated security test suites.

## 7. Testing Scope in Token Exchange

In OAuth 2.0 Token Exchange, a newly issued token may carry a narrower set of permissions than the source token or the scopes requested by the client. Tests must distinguish:

- **requested_scopes**: scopes requested by the client.
- **granted_scopes**: scopes actually granted by the authorization server.
- Scopes checked by the target resource server on the new token.

For example: **orders-api** requests a token exchange to call **inventory-api** with **inventory.read inventory.adjust**. Policy permits only **inventory.read**. If the authorization server issues a token containing only **inventory.read**, the inventory adjustment API must reject the call.

| Step | Test Data | Result |
| --- | --- | --- |
| Token exchange request | **inventory.read inventory.adjust** | Records requested scopes |
| STS policy | Allows only **inventory.read** | Does not grant adjustment permission |
| Exchange response/token | **inventory.read** | New token carries granted scopes |
| **GET /inventory** | Uses new token | Passes scope check |
| **POST /inventory/adjust** | Uses same new token | Rejected for missing **inventory.adjust** |

Do not infer from the source token that the new token holds identical scopes. Inspect claims/metadata of the new token or corresponding introspection response, verifying issuer and target audience. If the authorization server rejects the exchange, inspect the OAuth error response and audit decision; never fall back to calling the target resource API with the old token outside policy.

## 8. Checking Side Effects and Response Data

Checking only **403** is insufficient for state-changing endpoints. A bug can happen if a controller triggers side effects before checking permissions or an exception handler translates errors into another response. For every missing-scope case, verify:

- Database record state does not change.
- No business messages/events are published.
- No privileged downstream services are called.
- No files, payments, background jobs, or notifications are created.
- Response does not contain data belonging to the forbidden resource.

For example, an order-cancellation test should confirm the order status remains **PENDING**, **cancelOrder** is not invoked, and no **OrderCancelled** event is published when the token lacks scope. Use spies/mocks where appropriate or re-read state in an integration test backed by a test database.

Do not count only controller invocations: a controller might be entered before method security rejects the call, or security filters might reject beforehand. Pick observation points matching the actual architecture.

## 9. Common Testing Pitfalls

| Pitfall | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Using an expired token to test missing scope | Test stops at authentication and never reaches authorization | Use a valid token lacking the required scope |
| Testing only **403** without testing sufficient scope | API might reject every request | Add a positive control |
| Mocking authorities directly and concluding JWT mapping works | Skips claim converter/decoder | Test converter and JWT validation separately |
| Assuming every issuer uses the **scope** claim | Valid tokens may map incorrectly | Lock down the issuer/claim mapping contract |
| Testing only scope while skipping audience | Tokens meant for other APIs may be accepted | Add wrong-audience test cases |
| Using similar strings like **orders.cancelled** | May expose prefix/substring matching bugs | Test exact authorities; never use contains on untokenized strings |
| Not testing AND/OR | Multi-scope policies are easily misimplemented | Write cases missing each individual scope and cases holding the full set |
| Skipping side-effect checks | Data may still be modified despite an error response | Check database, events, and downstream calls |
| Using production tokens in CI | Risks credential exposure and hurts reproducibility | Use dedicated test issuer/keys and fixtures |
| Ignoring introspection cache | Revoked tokens can still be accepted | Test TTL, cache misses, timeouts, and invalidation |
| Allowing requests on introspection error without policy | Turns infrastructure errors into access grants | Define fail behavior explicitly; never grant access when unverified in sensitive flows |

## 10. Example Endpoint Test Plan

Assume **POST /payments/{id}/refund** requires **payments.refund**. Minimal plan:

| Test | Authentication | Scope | Audience | Ownership | Expectation |
| --- | --- | --- | --- | --- | --- |
| Refund success | Valid | Has **payments.refund** | **payments-api** | Valid owner | Allowed per business rules |
| Missing scope | Valid | Only **payments.read** | **payments-api** | Valid | **403**, no refund |
| No scope | Valid | None | **payments-api** | Valid | **403**, no refund |
| Expired token | Invalid | Has **payments.refund** | **payments-api** | Valid | **401**, no refund |
| Wrong audience | Valid signature | Has **payments.refund** | **orders-api** | Valid | Rejected at authentication/audience |
| Wrong owner | Valid | Has **payments.refund** | **payments-api** | Invalid | **403** or **404**, no refund |
| Introspection unavailable | Unverifiable | Undetermined | Unverified | Valid | Per policy; do not grant access while unverified |

When a test fails, reports should state the endpoint/method, fixture token type, expected/actual scopes, fixture issuer/audience, actual status/headers, observed side effects, and correlation ID. Never attach raw tokens or secrets.

## 11. Completion Checklist

- [ ] Required scopes are defined per endpoint and HTTP method.
- [ ] AND/OR combinations and alternative scopes are clearly specified.
- [ ] Tests cover valid tokens carrying no scopes.
- [ ] Tests cover tokens holding only different or similar-looking scopes.
- [ ] Positive controls exist with exact scopes.
- [ ] **401 invalid_token** and **403 insufficient_scope** are distinguished per API contract.
- [ ] Audience, issuer, expiry, and signature are checked at the proper layer.
- [ ] JWT claim mapping or opaque token introspection is tested.
- [ ] Granted scopes are verified after token exchange rather than inferred from source tokens.
- [ ] Rejected requests are confirmed to produce no side effects or privileged downstream calls.
- [ ] No production tokens/secrets appear in tests, logs, or CI artifacts.
- [ ] Introspection cache, timeouts, and errors are tested if the system uses opaque tokens.

## References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** defines scopes in OAuth requests/responses.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** Bearer token usage and **invalid_token**, **insufficient_scope** errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection endpoint and metadata such as **active**/**scope**.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange and scope bounds of issued tokens.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** JWT access token profile and related claims.
- **Spring Security Reference — OAuth 2.0 Resource Server / Testing:** configuring resource servers and testing JWT authentication in MockMvc.

A reliable missing-scope test proves both sides: tokens lacking permission are rejected before business logic causes side effects, while tokens holding the exact permissions pass authorization when other conditions are valid. This catches scope misconfigurations, broken claim mappings, and risks of granting permissions beyond intended boundaries.
