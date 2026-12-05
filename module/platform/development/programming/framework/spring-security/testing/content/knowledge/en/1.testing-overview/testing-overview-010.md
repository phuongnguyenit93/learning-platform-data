# Learning Path from Mock Users to End-to-End Integration Testing

## Learning Objectives

When starting with Spring Security testing, the quickest approach is usually creating a mock user with `@WithMockUser` or `jwt()` and verifying whether an endpoint allows or denies access. This is very useful, yet it proves only one part of the system: authorization decisions after an identity is already established.

A complete testing strategy needs to progress from small rules, through method security and HTTP, to credential/token verification, identity provider integration, and finally real user flows. Each layer differs in cost and observability.

After this lesson, you will be able to:

- Build an incremental testing path from unit tests to end-to-end (E2E) tests.
- Choose the right time to use `@WithMockUser`, `SecurityContext`, `MockMvc`, `WebTestClient`, and mock JWT/OAuth2/OIDC.
- Add real authentication tests with passwords, JWT decoders, or opaque-token introspection.
- Test identity provider (IdP) integration, sessions, cookies, redirects, and browsers when risk requires it.
- Decide which tests run on every commit, in integration pipelines, or prior to release.
- Avoid repeating every permission combination in expensive E2E tests when unit/integration tests already cover those rules well.

This lesson belongs to the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Roadmap Mindset: Increase Realism According to Risk

No single test type answers every question. Think of testing layers as a rising ladder:

~~~mermaid
flowchart TD
    U["1. Unit: policy / converter / validator"] --> M["2. Method security: Spring bean + mock principal"]
    M --> H["3. In-process HTTP: MockMvc / WebTestClient"]
    H --> A["4. Real authentication: password / JWT / introspection"]
    A --> I["5. Integration: IdP stub, database, broker, downstream"]
    I --> E["6. End-to-end: real server + real browser/client"]
~~~

At the lower layers, tests run fast, isolate causes, and cover many input combinations. At the higher layers, tests observe more components collaborating, yet setup cost, latency, and environment-related flakiness also rise.

| Layer | Primary Question | Typical Tools | Evidence |
| --- | --- | --- | --- |
| Unit | Is the rule or conversion correct? | JUnit, AssertJ, Mockito | Policy, converter, or validator returns the right result. |
| Method security | Does Spring block bean calls by principal? | Spring Test, `@WithMockUser`, `SecurityContext` | Proxy/interceptor allows or denies the method. |
| In-process HTTP | Are filters/WebFilters and the HTTP contract right? | `MockMvc`, `WebTestClient` | Status, body, headers, URL authorization, CSRF. |
| Real authentication | Are credentials/tokens actually verified? | HTTP Basic/form login, `JwtDecoder`, `OpaqueTokenIntrospector` | Invalid passwords/tokens are rejected; valid tokens build the right principal. |
| Integration | Does the app coordinate properly with IdPs and infra? | IdP stub/test realm, database, broker, WireMock/MockWebServer | Protocol, HTTP exchange, transactions, sessions, events. |
| E2E | Do users complete real flows securely? | Real server, browser automation or real HTTP client | Login, redirects, cookies, permissions, and cross-system actions. |

**Layer selection rule:** use the lowest layer where the mechanism under verification is still observable; add higher layers when risk lies in cross-component integration or external behavior.

## 2. Step 1 — Unit-Test Rules and Security Components

Start with rules that have clear inputs and outputs. For example, the approver must belong to the same tenant and the order must be pending review.

~~~java
record Order(String id, String tenantId, String status) {}

final class ApprovalPolicy {

    boolean canApprove(
            String tenantId,
            boolean hasApprovalAuthority,
            Order order) {
        return hasApprovalAuthority
            && order != null
            && tenantId.equals(order.tenantId())
            && "PENDING_REVIEW".equals(order.status());
    }
}
~~~

Test:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ApprovalPolicyTest {

    private final ApprovalPolicy policy = new ApprovalPolicy();
    private final Order pending = new Order(
        "ORD-42", "store-a", "PENDING_REVIEW");

    @Test
    void approverInSameTenantCanApprovePendingOrder() {
        assertThat(policy.canApprove("store-a", true, pending)).isTrue();
    }

    @Test
    void userWithoutApprovalAuthorityIsDenied() {
        assertThat(policy.canApprove("store-a", false, pending)).isFalse();
    }

    @Test
    void approverFromAnotherTenantIsDenied() {
        assertThat(policy.canApprove("store-b", true, pending)).isFalse();
    }

    @Test
    void alreadyApprovedOrderCannotBeApprovedAgain() {
        Order approved = new Order("ORD-42", "store-a", "APPROVED");
        assertThat(policy.canApprove("store-a", true, approved)).isFalse();
    }
}
~~~

This unit test runs fast and shows which condition alters the decision. It does not yet prove Spring Security creates the right authorities, the service invokes the policy, or the endpoint is actually protected.

Other components also fit unit tests well:

- Converters mapping JWT claims such as `scope` or `roles` into `GrantedAuthority`.
- Validators checking issuer, audience, or custom claims.
- Ownership/tenant rules.
- Functions normalizing usernames, account statuses, or expiration policies.
- Custom authorization decision components such as `AuthorizationManager`.

Once unit tests cover numerous data cases, there is no need to multiply all of them into hundreds of HTTP tests. Pick representative cases to verify components are wired together properly.

## 3. Step 2 — Method Security with Mock Users

Once plain Java rules are right, check whether Spring enforces security annotations on the real bean.

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ApprovalService {

    @PreAuthorize("hasAuthority('orders:approve')")
    public String approve(String orderId) {
        return "approved:" + orderId;
    }
}
~~~

Enable method security in a Servlet application:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

The test obtains the bean from the Spring context and uses a mock principal:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest
class ApprovalMethodSecurityTest {

    @Autowired
    ApprovalService approvalService;

    @Test
    @WithMockUser(username = "mai", authorities = "orders:approve")
    void approverCanCallService() {
        assertThat(approvalService.approve("ORD-42"))
            .isEqualTo("approved:ORD-42");
    }

    @Test
    @WithMockUser(username = "linh", authorities = "orders:read")
    void readerCannotCallService() {
        assertThatThrownBy(() -> approvalService.approve("ORD-42"))
            .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

At this layer, the test proves the method-security proxy/interceptor works with authorities in `SecurityContext`. It does not test HTTP matchers, CSRF, passwords, JWT signatures, or login protocols.

Remember:

- Call the Spring-managed bean, never `new ApprovalService()`.
- Test both an authorized principal and an unauthorized principal.
- Enable `@EnableMethodSecurity`.
- If internal calls occur via `this.method()`, test separately because self-calls can bypass the proxy.

For Reactive method security, enable `@EnableReactiveMethodSecurity`, set authentication in Reactor Context, and subscribe to the publisher with `StepVerifier`. Do not use the `ThreadLocal`-backed `SecurityContextHolder` as the principal source in Reactive code.

## 4. Step 3 — In-Process HTTP with Mock Principals

This is the layer to confirm requests traverse the filter chain or WebFilter chain, matching the right matcher, authorization, and handler.

### 4.1. Servlet with MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ApprovalHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "mai", authorities = "orders:approve")
    void approverCanPostApproval() throws Exception {
        mvc.perform(post("/api/orders/ORD-42/approve")
                .with(csrf()))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "linh", authorities = "orders:read")
    void readerIsForbidden() throws Exception {
        mvc.perform(post("/api/orders/ORD-42/approve")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousIsUnauthorized() throws Exception {
        mvc.perform(post("/api/orders/ORD-42/approve")
                .with(csrf()))
            .andExpect(status().isUnauthorized());
    }
}
~~~

This example assumes the application uses an HTTP Basic/resource-server style entry point returning `401` for anonymous callers and has CSRF enabled. With form login, anonymous requests may get a redirect; adjust assertions to match the real contract.

In POST authorization tests, a valid CSRF token is included on both requests. That ensures the unauthorized user is rejected at authorization rather than blocked earlier by the CSRF filter.

If building `MockMvc` manually via `MockMvcBuilders.webAppContextSetup(...)`, apply `springSecurity()`. With `@AutoConfigureMockMvc(addFilters = false)`, filters are disabled and the test no longer verifies filter-chain behavior.

### 4.2. Reactive with WebTestClient

With WebFlux, bind the client to the application context and apply the security configurer:

~~~java
@BeforeEach
void setUp() {
    client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
}
~~~

Testing mock principals:

~~~java
client.mutateWith(mockUser("mai")
        .authorities(new SimpleGrantedAuthority("orders:approve")))
    .mutateWith(csrf())
    .post().uri("/api/orders/ORD-42/approve")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockUser("linh")
        .authorities(new SimpleGrantedAuthority("orders:read")))
    .mutateWith(csrf())
    .post().uri("/api/orders/ORD-42/approve")
    .exchange()
    .expectStatus().isForbidden();
~~~

These examples test authorization decisions with mock authentication. If the client calls a server running on a real port, a mock principal in the test process is not transmitted over HTTP; real credentials/tokens must be sent.

### 4.3. Assertions Needed at the HTTP Layer

Do not assert only status codes. For sensitive endpoints, also verify:

- Response body and non-disclosure of restricted fields.
- Content type, cache headers, and security headers per contract.
- CSRF on state-changing requests.
- Database state and events/outbox when business mutations occur.
- Allowed, unauthorized, and anonymous cases.
- Same URL with different HTTP methods if policies differ.

At this layer, `jwt()`/`mockJwt()`, `opaqueToken()`/`mockOpaqueToken()`, and `oauth2Login()`/`oidcLogin()` are very useful for creating principals. However, they do not verify external tokens or protocols.

## 5. Step 4 — Verifying Real Credentials and Tokens

When the question is "does the server verify identity proof properly?", drop mock principals and send credentials/tokens through the real authentication mechanism.

### 5.1. Passwords or HTTP Basic

Example with Servlet and HTTP Basic configured:

~~~java
@Test
void validPasswordIsAccepted() throws Exception {
    mvc.perform(get("/api/me")
            .with(httpBasic("linh", "correct-test-password")))
        .andExpect(status().isOk());
}

@Test
void wrongPasswordIsRejected() throws Exception {
    mvc.perform(get("/api/me")
            .with(httpBasic("linh", "wrong-password")))
        .andExpect(status().isUnauthorized());
}
~~~

These requests travel through the HTTP Basic authentication filter/provider in the test context, provided the application has a matching user store, password encoder, and security configuration.

For form login, tests must submit a real login request through the login filter, retain the session/cookie, and assert post-login state. `@WithMockUser` cannot replace that test.

### 5.2. Signed JWTs and Real Bearer Tokens

A real JWT test sends the token in the header:

~~~java
@Test
void signedBearerTokenIsAcceptedByDecoder() throws Exception {
    String token = signedTokenFixture.validTokenWithOrdersRead();

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isOk());
}

@Test
void tokenSignedByUnknownKeyIsRejected() throws Exception {
    String token = signedTokenFixture.tokenSignedByAnotherKey();

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
~~~

The fixture generates a test-only key pair. The application's decoder trusts the corresponding public key. Additional tests should create tokens with valid signatures and individually invalid claims to test separately:

- Expired `exp` or future `nbf`.
- Untrusted `iss`.
- `aud` lacking the API's audience.
- Missing or mis-mapped scope/role claims.
- Unknown Key ID or untrusted signing key.

Mock `jwt()` tests authorization after a principal exists. A bearer header with a real decoder tests server-side token verification.

### 5.3. Opaque Tokens and Introspection

For opaque tokens, send a bearer token so `OpaqueTokenIntrospector` performs HTTP introspection. A local HTTP stub can return cases such as:

- `active: true` with the required scope.
- `active: true` missing the required scope.
- `active: false`.
- Introspection endpoint timeout or error response.
- Response missing required fields or malformed.

This test verifies that the resource server calls introspection and handles responses properly. It does not prove an external authorization server operates properly; testing a real provider requires a dedicated integration environment.

### 5.4. OAuth2 and OIDC Login

Use `oauth2Login()`/`oidcLogin()` to test post-login application logic. To verify the authorization code flow, callback, `state`, `nonce`, ID token signature, and UserInfo, test against an IdP stub or the IdP's test environment.

## 6. Step 5 — Integration Testing with IdPs and Dependent Systems

When multiple components must collaborate, set up controlled integration tests:

- The application's real resource server.
- An IdP stub or test realm.
- A test database.
- A message broker or outbox, if applicable.
- An HTTP mock server for downstream services.
- Dedicated test configuration for keys, issuer, audience, and client registration.

### 6.1. Example: JWT Integration with a Mock JWKS Endpoint

A JWKS stub can publish a test public key. The application is configured with an issuer/JWK Set URI pointing to the stub. The test signs a JWT with the matching private key and sends the bearer token over HTTP.

Recommended scenarios:

| Scenario | Token / JWKS | Expected |
| --- | --- | --- |
| Valid key | JWKS has matching public key; JWT signed with matching private key | Request is authenticated. |
| Invalid signature | JWT signed with another key | Rejected. |
| Unknown Key ID | Header `kid` absent from JWKS | Rejected. |
| Key rotation | JWKS publishes new key per scenario | Decoder caches/refreshes per configuration. |
| Wrong issuer | Valid signature, different `iss` | Rejected. |

The stub tests how the application fetches keys and handles network responses. It does not replace contracts or operational tests for a production IdP.

### 6.2. Testing the OAuth2/OIDC Authorization Code Flow

If the application uses browser login, an integration test can spin up a mock IdP with authorization, token, and JWKS/UserInfo endpoints. The test flow covers:

1. Accessing a page that requires login.
2. Confirming the app redirects to the authorization endpoint with the right client ID and redirect URI.
3. The IdP stub returns a callback with authorization code and state.
4. The app verifies state and exchanges the code for tokens.
5. The app verifies the ID token and retrieves user claims if needed.
6. Session/cookies are created per configuration.
7. Subsequent requests reuse the session and are authorized properly.

These steps observe collaboration across redirects, callbacks, token client, decoder, and session. They are essential where protocol bugs carry high risk; there is no need to run the entire flow for every permission variant if authorization decisions are already tested at lower layers.

### 6.3. Testing Side Effects Across Transactions

For sensitive operations, integration tests should observe:

- Database mutated when the request is allowed.
- Outbox/events created only when appropriate.
- Zero business events emitted when the request is denied.
- Downstream calls skipped for unauthorized users.
- Security audit events still recorded if required by policy.
- Retries produce no duplicate side effects.

Use a test database/broker or appropriate stubs. Do not mock every dependency if the goal is testing real transactions or serialization.

## 7. Step 6 — End-to-End with Real Server and Client

E2E tests exercise cross-application flows closest to real users. This is the highest-cost layer and is most susceptible to environment config, timing, network, and shared-data issues.

A browser E2E scenario for an OIDC application might be:

1. Open an admin page requiring login.
2. Browser redirects to the test IdP.
3. Log in with a test account holding the admin role.
4. IdP redirects back to the application callback.
5. App creates session/cookies with the right attributes.
6. Admin opens the report and sees permitted data.
7. Log out; the session is no longer accepted.
8. Log in as a regular user.
9. Regular user cannot open the admin report and receives no sensitive data.

With E2E, inspect both UI and responses/network when needed. For instance, browser automation can confirm a regular user sees an access-denied page, while API or database assertions still help confirm zero side effects occurred.

### 7.1. E2E Does Not Replace Lower Layers

If you have 20 roles and 30 endpoints, do not run all 600 combinations through a browser. Instead:

- Cover fine-grained rules and data combinations in unit tests.
- Cover annotations, URL authorization, and CSRF in method/HTTP tests.
- Cover token validation and key protocols in integration tests.
- Reserve a few critical flows for E2E: login, logout, sensitive resource access, tenant isolation, and one state-changing operation.

E2E answers "do the deployed components work together?", whereas lower-layer tests quickly pinpoint "which rule is broken?".

## 8. Phased Adoption Roadmap

You can roll out testing in this order in a Spring Security project:

| Phase | Tasks | Completion Criteria |
| --- | --- | --- |
| 1. Lock down policy | List subjects, actions, resources, roles/scopes, tenants, and state conditions. | Clear allow/deny matrix exists. |
| 2. Unit | Test policies, converters, validators, ownership. | Rules and edge cases covered. |
| 3. Method | Test Spring beans with mock principals. | `@PreAuthorize`/method security allows and denies properly. |
| 4. Mock HTTP | Test `MockMvc`/`WebTestClient`, matchers, CSRF, body, headers. | Filter/WebFilter chain is right and includes negative cases. |
| 5. Authentication | Test passwords, signed JWTs, or real introspection via server. | Bad credentials/tokens rejected; valid ones build right principal. |
| 6. Integration | Test IdP stub, JWKS, callbacks, sessions, DB/events. | Components collaborate per contract. |
| 7. E2E | Test browser/client against a real server. | Critical user flows operate securely. |

You do not have to finish every lower-layer test before writing your first E2E smoke test. However, before expanding E2E coverage, establish lower-layer tests so failures are localized quickly.

## 9. Decision Matrix: Which Test Type for Which Question?

| Question | Recommended Layer | Need a Mock Principal? |
| --- | --- | --- |
| Is the ownership policy right? | Unit | No Spring Security context needed. |
| Does the converter map scopes properly? | Converter unit | Construct a `Jwt` in memory. |
| Does `@PreAuthorize` guard the service? | Method security | Yes, via `@WithMockUser` or matching context. |
| Does the admin URL block regular users? | HTTP `MockMvc`/`WebTestClient` | Yes, via mock user. |
| Does CSRF block requests missing a token? | HTTP test | Can use mock user while varying CSRF token. |
| Is a wrong password rejected? | Authentication integration | No; submit password through real mechanism. |
| Is a badly signed JWT rejected? | Resource server integration | No; send an invalidly signed bearer token. |
| Is an inactive opaque token rejected? | Introspection integration | No; call introspection stub or test provider. |
| Are OIDC callback/state/nonce right? | Protocol integration/E2E | No; run flow with IdP stub/test. |
| Are cookies, redirects, and browser sessions right? | E2E | No; use real browser/client. |

## 10. Organizing Tests in CI/CD

A practical pipeline can split suites by speed and dependencies:

| Execution Group | Contents | Suggested Trigger |
| --- | --- | --- |
| Fast tests | Policy/converter/validator unit tests and lightweight method security. | Every commit or pull request. |
| Web security tests | `MockMvc`/`WebTestClient`, allow/deny, CSRF, response contract. | Every pull request. |
| Authentication integration | JWT decoder, introspection stub, password/provider, JWKS. | Pull request or integration pipeline. |
| System integration | IdP test realm, database/broker, callback/session. | Integration pipeline or pre-release. |
| E2E smoke | Login, logout, key access paths. | After deploying to test/staging and pre-release. |
| Extended E2E | High-risk browser/device/role combinations. | Scheduled or before major changes. |

To keep pipelines reliable:

- Use accounts, keys, and tokens dedicated strictly to testing.
- Never store production secrets in test fixtures.
- Isolate data per test or run ID.
- Clean up sessions, database state, and messages after tests.
- Never rely on test execution order.
- Log enough to diagnose failures without printing passwords, bearer tokens, or secrets.
- Distinguish test assertion failures from IdP/network infrastructure failures.
- Keep E2E tests few and high-value; never turn them into slow copies of unit tests.

## 11. Common Mistakes When Building the Roadmap

### 11.1. Using @WithMockUser for Everything

Mock users do not test login, passwords, JWT signatures, introspection, or OIDC protocols. Keep them for authorization and post-authentication logic; add real authentication tests where needed.

### 11.2. Pushing Every Combination to E2E

E2E tests are slow and hard to diagnose. Use unit and HTTP tests to cover role/scope/ownership combinations; focus E2E on critical cross-system flows.

### 11.3. Testing Only 200

An authorized user getting `200` does not prove unauthorized users are blocked. Every critical policy needs at least one allowed case and one denied case.

### 11.4. Failing to Distinguish Mock Tokens from Real Tokens

`jwt()`/`mockJwt()` sets up authentication. Sending a bearer header through a decoder is what verifies tokens. Likewise, distinguish mock opaque principals from HTTP introspection.

### 11.5. Not Checking Side Effects

A `403` status is not enough if the database mutated or a business event fired. Check state, outbox, and downstream calls according to your architecture.

### 11.6. Running E2E Against Unstable Environments

IdPs, networks, and browsers can fail for reasons unrelated to logic. Use stubs in integration tests for deterministic responses; keep a concise set of E2E smoke tests on a stable test environment to verify deployment config.

## 12. Comprehensive Hands-On Exercise

For an order-management API with user roles, `orders:approve` authority, and OIDC login, build the following roadmap:

1. Write unit tests for ownership, tenant, and order-status policies.
2. Enable method security and test the service with `@WithMockUser` as both approver and reader.
3. Use `MockMvc` to test the POST endpoint, CSRF, response body, and allow/deny side effects.
4. Use `WebTestClient` for equivalent checks if the application includes WebFlux.
5. Submit valid and invalid passwords through the real login mechanism in the test context.
6. Generate test JWTs signed with a test key; test signature, issuer, audience, expiration, and scopes through the decoder.
7. Use an introspection stub for opaque tokens if the application supports that token type.
8. Stand up a test/stub IdP to verify authorization code callback, state, nonce, ID token, and session.
9. Write E2E smoke tests for admin and regular user: login, resource access, logout, and permission checks.
10. Place each layer into a pipeline stage by speed and dependencies; document which test proves which mechanism.

**Completion criteria:** for every risk, you can explain which test layer covers it, whether the test uses a mock principal or real credentials/tokens, and why a higher layer is or is not needed.

## 13. Key Takeaways

A Spring Security testing roadmap should progress from small rules to integrated behavior: unit tests for policies/converters, method security with mock principals, HTTP tests with `MockMvc`/`WebTestClient`, real credential/token verification, IdP integration, and finally E2E on a real server/browser.

`@WithMockUser`, `jwt()`, `mockJwt()`, and OAuth2/OIDC utilities help verify decisions after authentication is established. They do not replace password checks, JWT signature verification, introspection, or login protocols. When evidence for those steps is needed, send credentials/tokens through real authentication mechanisms or run matching integration flows.

Not every scenario belongs at the highest layer. Let unit tests cover rich rule combinations, HTTP tests verify filters and contracts, integration tests verify cross-component communication, and E2E focus on high-risk user journeys. A solid roadmap makes clear **what has been verified, at which layer, and where supplemental evidence is still needed**.
