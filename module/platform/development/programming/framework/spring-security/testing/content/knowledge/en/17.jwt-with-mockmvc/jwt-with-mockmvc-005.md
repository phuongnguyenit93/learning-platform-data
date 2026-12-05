# Mocking JwtAuthenticationToken and Proper Principal Types

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson guides you through building `JwtAuthenticationToken` properly, understanding the principal type controllers receive, and choosing the right helper for your application's principal contract.

## 1. Why Does Principal Type Matter?

A resource server request can be authenticated with a JWT. In Spring Security's default configuration, after a token is accepted, the authentication is typically a `JwtAuthenticationToken` whose principal is a `Jwt` object.

This directly affects how controllers and services read identity:

- `@AuthenticationPrincipal Jwt jwt` receives the `Jwt` object.
- `Authentication authentication` receives the authentication object, typically `JwtAuthenticationToken` in the resource server JWT flow.
- `authentication.getPrincipal()` returns `Jwt` with this default authentication.
- `((JwtAuthenticationToken) authentication).getToken()` returns the `Jwt` attached to the authentication.
- `authentication.getName()` typically returns the `sub` subject, unless a converter configures a different principal name claim.

If a test uses `@WithMockUser` while the controller expects `@AuthenticationPrincipal Jwt`, the test supplies the wrong principal type. If the controller expects a custom principal like `PartnerPrincipal` while the test only uses the default `jwt()`, the test likewise fails to match the principal contract.

Lesson goals:

1. Understand the relationship between `Authentication`, `JwtAuthenticationToken`, and the `Jwt` principal.
2. Use `jwt()` to construct properly typed authentication for MockMvc.
3. Verify subject, token, claims, authorities, and principal name.
4. Construct `JwtAuthenticationToken` explicitly when full control over the authentication object is needed.
5. Handle cases where the application uses a custom principal or custom authentication.
6. Distinguish downstream principal tests from real converter/decoder tests.

## 2. Authentication, Principal, Credentials, and Authorities

In Spring Security, `Authentication` represents the authentication outcome and security details of a request. An authentication typically contains:

| Component | Meaning | With default JwtAuthenticationToken |
|---|---|---|
| `Authentication` | Authentication object stored in the security context | `JwtAuthenticationToken` |
| `principal` | Entity represented by the authentication | `Jwt` object |
| `credentials` | Credentials or credential object | `Jwt` token object in the token authentication abstraction |
| `authorities` | Permissions used by Spring Security | `GrantedAuthority` collection |
| `name` | Identifying name of the authentication | Usually derived from the JWT `sub` claim |
| `token` | OAuth2 token attached to the authentication | `Jwt` |

Diagram:

```mermaid
flowchart TD
    A["SecurityContext"] --> B["Authentication"]
    B --> C["JwtAuthenticationToken"]
    C --> D["principal: Jwt"]
    C --> E["credentials / token"]
    C --> F["GrantedAuthority collection"]
    D --> G["sub, iss, aud, tenant_id, scope..."]
```

Keep two questions separate:

- **Who is authenticated?** Inspect the principal, subject, or authentication name.
- **What is the principal allowed to do?** Inspect authorities and policies.

A JWT with `sub = partner-42` does not automatically grant permission to read reports. Conversely, having the `SCOPE_reports.read` authority does not tell you the tenant if no tenant claim is provided or checked by the policy.

## 3. jwt() Creates a Default JwtAuthenticationToken

`SecurityMockMvcRequestPostProcessors.jwt()` constructs a JWT authentication for a MockMvc request. Example:

```java
mvc.perform(get("/api/reports")
        .with(jwt()))
    .andExpect(status().isOk());
```

Without customization, the helper builds a mock JWT with sensible test defaults and attaches the authentication to the request. To keep tests readable, explicitly specify the subject and claims needed:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());
```

With this post-processor:

- The created authentication is a JWT authentication.
- The default principal is a `Jwt` object.
- `sub` is usually the authentication name.
- Claims can be read by controllers via `@AuthenticationPrincipal Jwt`.
- Authorities are generated according to helper defaults unless overridden directly via `authorities(...)`.

`jwt()` does not produce a signed compact token and does not invoke `JwtDecoder`. It constructs authentication at the test boundary to exercise post-authentication processing.

## 4. Distinguishing Authentication from @AuthenticationPrincipal

A common mistake is confusing `JwtAuthenticationToken` with the principal injected into a controller.

Controller receiving the principal:

```java
@GetMapping("/api/me")
Profile me(@AuthenticationPrincipal Jwt jwt) {
    return new Profile(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"));
}
```

Controller receiving the authentication:

```java
@GetMapping("/api/me/details")
Profile me(Authentication authentication) {
    JwtAuthenticationToken jwtAuthentication =
        (JwtAuthenticationToken) authentication;

    Jwt jwt = jwtAuthentication.getToken();

    return new Profile(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"));
}
```

The two method signatures serve different purposes:

| Controller parameter | Injected value | Example with default JWT resource server |
|---|---|---|
| `@AuthenticationPrincipal Jwt jwt` | Principal object | `Jwt` |
| `Authentication authentication` | Current authentication | `JwtAuthenticationToken` |
| `Principal principal` | Current principal | Request-wrapped principal, typically the authentication |
| `@AuthenticationPrincipal CustomPrincipal p` | Principal if matching type | Only present if the app creates that principal type |

Do not declare `@AuthenticationPrincipal JwtAuthenticationToken` when the default authentication still has `Jwt` as its principal. That annotation resolves the principal, not the authentication object itself. If you want `JwtAuthenticationToken`, accept an `Authentication` parameter and check/cast its type, or read it from the security context via the appropriate mechanism.

### Catching Type Mismatches with errorOnInvalidType

When fail-fast behavior is desired, you can use `@AuthenticationPrincipal(errorOnInvalidType = true)`. If the actual principal is `Jwt` while the parameter asks for another class, Spring raises a type error instead of silently passing null. This is useful for catching principal configuration mismatches, though enable it only when the endpoint contract genuinely requires that specific type.

## 5. Verifying the Exact Principal Type in MockMvc

You can verify that the request actually carries a `JwtAuthenticationToken` with a `Jwt` principal via the request principal:

```java
@Test
void jwtHelperCreatesJwtAuthenticationWithJwtPrincipal()
        throws Exception {

    mvc.perform(get("/api/me")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("tenant_id", "acme"))))
        .andExpect(status().isOk())
        .andExpect(authenticated().withUsername("partner-42"))
        .andDo(result -> {
            Principal requestPrincipal =
                result.getRequest().getUserPrincipal();

            assertThat(requestPrincipal)
                .isInstanceOf(JwtAuthenticationToken.class);

            Authentication authentication =
                (Authentication) requestPrincipal;

            assertThat(authentication.getPrincipal())
                .isInstanceOf(Jwt.class);

            Jwt token = ((JwtAuthenticationToken) authentication)
                .getToken();

            assertThat(token.getSubject()).isEqualTo("partner-42");
            assertThat(token.getClaimAsString("tenant_id"))
                .isEqualTo("acme");
        });
}
```

This example assumes the request was authenticated via `jwt()` and the application uses Spring Security's request wrapper. In Servlet apps, `request.getUserPrincipal()` returns the request's authentication when the security request wrapper is applied.

You can also verify authorities:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(authenticated().withAuthorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")));
```

The authentication matcher inspects request state; the `andDo` block above verifies object types. Both assertions complement each other.

## 6. Reading Subject, Name, and Token

`JwtAuthenticationToken` provides useful methods:

- `getName()` returns the authentication name.
- `getPrincipal()` returns the principal object, defaulting to `Jwt`.
- `getToken()` returns the `Jwt`.
- `getAuthorities()` returns the collection of granted authorities.
- `isAuthenticated()` indicates whether the authentication is marked authenticated.

Example:

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme"))))
    .andDo(result -> {
        Authentication authentication =
            (Authentication) result.getRequest().getUserPrincipal();

        JwtAuthenticationToken jwtAuthentication =
            (JwtAuthenticationToken) authentication;

        assertThat(jwtAuthentication.isAuthenticated()).isTrue();
        assertThat(jwtAuthentication.getName()).isEqualTo("partner-42");
        assertThat(jwtAuthentication.getPrincipal()).isInstanceOf(Jwt.class);
        assertThat(jwtAuthentication.getToken().getSubject())
            .isEqualTo("partner-42");
    });
```

`getName()` is not always equal to an email or system username. By default, the name is taken from `sub`; if the application changes `principalClaimName` or uses a custom converter, test according to that configuration.

Do not use `getName()` as a tenant identifier if the tenant lives in a custom claim. Subject and tenant are separate attributes.

## 7. Creating Explicit Jwt Fixtures and JwtAuthenticationToken

Usually `jwt()` is enough. When you want explicit control over the authentication object or want to reuse a `Jwt` fixture, build the `Jwt` first:

```java
Jwt token = Jwt.withTokenValue("mock-token")
    .header("alg", "none")
    .subject("partner-42")
    .claim("tenant_id", "acme")
    .claim("scope", "reports.read")
    .issuedAt(Instant.parse("2026-11-25T08:00:00Z"))
    .expiresAt(Instant.parse("2026-11-25T09:00:00Z"))
    .build();
```

Build the authentication:

```java
List<GrantedAuthority> authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_reports.read"),
    new SimpleGrantedAuthority("TENANT_acme")
);

JwtAuthenticationToken authentication =
    new JwtAuthenticationToken(
        token,
        authorities,
        "partner-42");
```

Attach it to the request with `authentication(...)`:

```java
mvc.perform(get("/api/reports")
        .with(authentication(authentication)))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("partner-42"));
```

This lets you explicitly control:

- The `Jwt` object and its claims.
- The authority set.
- The authentication name.
- The exact authentication class.

The three-argument constructor of `JwtAuthenticationToken` accepts the `Jwt`, authorities, and name. Using another constructor defaults the name to the subject per the class's default behavior.

This is still mock authentication. `tokenValue("mock-token")` is not a signed compact token; the `alg = none` header is just test object metadata.

## 8. Comparing jwt() and authentication()

These two post-processors start from different points:

| Helper | What the helper does | When appropriate |
|---|---|---|
| `jwt()` | Builds a JWT authentication for the request from a JWT fixture | Testing default resource-server principals |
| `authentication(authentication)` | Attaches a test-provided `Authentication` object | Testing a specific authentication or custom principal |
| `user("an")` | Builds a username/password-style authentication | Policies independent of JWT principals |
| `@WithMockUser` | Sets the security context for a test method | Method security with simple users/authorities |

Example using `jwt()`:

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(jwt -> jwt.subject("partner-42"))))
    .andExpect(status().isOk());
```

Example attaching a pre-built `JwtAuthenticationToken`:

```java
JwtAuthenticationToken authentication =
    new JwtAuthenticationToken(
        token,
        List.of(new SimpleGrantedAuthority("SCOPE_reports.read")),
        "partner-42");

mvc.perform(get("/api/me")
        .with(authentication(authentication)))
    .andExpect(status().isOk());
```

Use `jwt()` when you want to describe a JWT fixture directly and let the helper construct the token authentication. Use `authentication()` when the test needs an exact pre-constructed authentication object or custom authentication.

Both skip parsing the Bearer header and verifying the token via a decoder. Neither replaces authentication integration tests.

## 9. How @AuthenticationPrincipal Receives Jwt

The `@AuthenticationPrincipal` annotation resolves the principal from the current authentication. With the default JWT resource server, the principal is `Jwt`:

```java
@GetMapping("/api/partner/profile")
PartnerProfile profile(@AuthenticationPrincipal Jwt jwt) {
    return new PartnerProfile(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"),
        jwt.getClaimAsString("partner_type"));
}
```

Test:

```java
mvc.perform(get("/api/partner/profile")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme")
            .claim("partner_type", "reseller"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").value("partner-42"))
    .andExpect(jsonPath("$.tenantId").value("acme"))
    .andExpect(jsonPath("$.partnerType").value("reseller"));
```

If a controller only needs the subject and a few claims, accepting `Jwt` directly expresses the contract clearly. Do not return all claims in responses; expose only permitted fields.

If a test uses `@WithMockUser` here, the default principal is not `Jwt`. Use `jwt()` or an authentication fixture with the matching principal type.

## 10. When the Application Uses a Custom Principal

Some applications prefer domain services not to depend directly on `Jwt`. Instead, the application converts the token into an internal principal:

```java
public record PartnerPrincipal(
        String partnerId,
        String tenantId) implements Principal {

    @Override
    public String getName() {
        return partnerId;
    }
}
```

A controller might accept:

```java
@GetMapping("/api/partner/profile")
PartnerProfile profile(
        @AuthenticationPrincipal PartnerPrincipal principal) {
    return new PartnerProfile(
        principal.partnerId(),
        principal.tenantId());
}
```

Key point: `jwt()` by default creates a `JwtAuthenticationToken` whose principal is `Jwt`. Merely adding `partnerId` or `tenant_id` claims does not automatically turn the principal into `PartnerPrincipal`.

If production really uses a custom authentication converter that produces `PartnerPrincipal`, tests must model that exact boundary. There are two options depending on your goal:

- Test downstream code receiving the principal by attaching an authentication with the matching principal type.
- Test the converter and production wiring using a real Bearer token through the decoder and converter.

### Testing Downstream Code with a Custom Principal

If a method/service only needs a `PartnerPrincipal` and does not need to prove the converter, construct an appropriate test authentication:

```java
PartnerPrincipal principal =
    new PartnerPrincipal("partner-42", "acme");

TestingAuthenticationToken authentication =
    new TestingAuthenticationToken(
        principal,
        null,
        List.of(new SimpleGrantedAuthority("SCOPE_reports.read")));

mvc.perform(get("/api/partner/profile")
        .with(authentication(authentication)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.partnerId").value("partner-42"))
    .andExpect(jsonPath("$.tenantId").value("acme"));
```

This is a test using `TestingAuthenticationToken` and a custom principal. It is not a `JwtAuthenticationToken` and does not prove the production JWT converter produces this principal. It simply isolates downstream code under the principal contract.

If the application requires the authentication to be a custom subclass of `JwtAuthenticationToken`, build that exact subclass/fixture instead of substituting `TestingAuthenticationToken`.

## 11. Testing a Custom Converter Produces the Proper Principal Type

Resource servers allow configuring a converter that transforms a `Jwt` into an authentication. The default converter produces a `JwtAuthenticationToken` with a `Jwt` principal. If the application has a custom converter returning another authentication, verify all of the following:

1. Input `Jwt` has the required claims.
2. The converter creates the expected principal type.
3. Authorities are mapped properly.
4. The security chain actually uses that converter.
5. Controllers/services receive the expected principal.

A converter unit test can inspect the output object:

```java
@Test
void converterCreatesPartnerPrincipal() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .subject("partner-42")
        .claim("tenant_id", "acme")
        .build();

    AbstractAuthenticationToken authentication =
        partnerJwtConverter.convert(jwt);

    assertThat(authentication.getPrincipal())
        .isInstanceOf(PartnerPrincipal.class);

    PartnerPrincipal principal =
        (PartnerPrincipal) authentication.getPrincipal();

    assertThat(principal.partnerId()).isEqualTo("partner-42");
    assertThat(principal.tenantId()).isEqualTo("acme");
}
```

This is a converter unit test. To verify the converter is wired into the resource server, run an integration test sending a real Bearer token through the decoder and verifying the request/controller receives the right principal type. A passing converter unit test does not prove the chain configuration actually uses that converter.

## 12. Principal and Authorities Are Independent Contracts

A properly typed principal can still lack authorities. An authentication with the right authorities can still carry the wrong principal type for the controller.

| Principal | Authorities | Outcome to verify |
|---|---|---|
| `Jwt` with right subject/tenant | `SCOPE_reports.read` | Allowed if policy requires the scope |
| `Jwt` with right subject/tenant | Only `SCOPE_orders.read` | Denied reading reports |
| `Jwt` with tenant `beta` | `SCOPE_reports.read` | Denied if the resource belongs to `acme` |
| Properly typed `PartnerPrincipal` | Sufficient authorities | Controller/domain code receives the right principal |
| Properly typed `PartnerPrincipal` | Missing authorities | Method/request policy denies |
| Wrong principal type | Authorities look sufficient | Not a valid test for a controller requiring a custom principal |

Separate assertions:

- Principal type and fields: verify class, subject, tenant.
- Authentication: verify class and authenticated state.
- Authorities: verify the granted permission list.
- Authorization: verify allow/deny.
- Business policy: verify owner/tenant/state and side effects.

Do not rely on a single `200` status to infer that all of the above are right.

## 13. Using @WebMvcTest and @SpringBootTest Within Scope

### MVC Slice

`@WebMvcTest` can verify that the controller receives the right principal type when the security configuration is loaded:

```java
@WebMvcTest(PartnerProfileController.class)
@Import(ApiSecurityConfiguration.class)
class PartnerProfileMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    PartnerProfileService service;

    @Test
    void jwtPrincipalIsInjected() throws Exception {
        when(service.profile("partner-42"))
            .thenReturn(new PartnerProfile("partner-42", "acme"));

        mvc.perform(get("/api/partner/profile")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.partnerId").value("partner-42"));

        verify(service).profile("partner-42");
    }
}
```

The example uses `@MockitoBean` on Spring Framework versions that support it; older projects can use the corresponding mock-bean annotation. Keep the filter chain real if request authorization is part of the goal. Do not use `addFilters = false`.

### Full Application Context

`@SpringBootTest` fits when you need controllers, services, method security, and related beans:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PartnerPrincipalIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void reportReaderUsesJwtPrincipalAndAuthority() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(jwt -> jwt
                        .subject("partner-42")
                        .claim("tenant_id", "acme"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }
}
```

A broader application context does not turn mock authentication into a real token. If you need to test Bearer parsing, signature, issuer, audience, or expiration, send a genuinely signed token through a decoder.

## 14. Common Mistakes with JwtAuthenticationToken and Principals

| Mistake | Why it is wrong | Correct approach |
|---|---|---|
| Using `@AuthenticationPrincipal JwtAuthenticationToken` | The default principal is `Jwt`, not the authentication | Accept `Jwt` or an `Authentication` parameter |
| Using `@WithMockUser` for a controller requiring `Jwt` | Default principal is not `Jwt` | Use `jwt()` |
| Adding custom claims and assuming the principal changes type | Claims remain inside the `Jwt` object | Use a custom converter/principal if production does |
| Asserting only the username | Does not prove principal class/claims | Assert type, token, claims, and authorities |
| Querying `SecurityContextHolder` after the request finishes | Context may already be cleared by request lifecycle | Assert inside the request or use matchers |
| Creating `new JwtAuthenticationToken` and concluding the decoder ran | Authentication was constructed directly | Send a real Bearer token through a decoder |
| Using `TestingAuthenticationToken` and calling it JWT authentication | That is a different `Authentication` class | Document it as a downstream principal contract test |
| Assigning authorities directly and concluding the converter works | Skips claim mapping | Test the converter and integration wiring |
| Mocking a service with `@PreAuthorize` | Interceptor does not run on mocks | Invoke the real bean via its Spring proxy |

## 15. Practice Exercise: Principals for a Multi-Tenant Partner API

An API has:

- `GET /api/partner/profile` returning subject and tenant.
- `GET /api/partner/reports` requiring `SCOPE_reports.read`.
- A policy allowing only principals belonging to the tenant owning the report.
- Default controllers accepting `@AuthenticationPrincipal Jwt`.
- Another module using a custom `PartnerPrincipal` produced by a converter.

Write tests to:

1. Use `jwt()` and verify the authentication is a `JwtAuthenticationToken`.
2. Verify `getPrincipal()` is a `Jwt` and `getToken()` holds the right subject/tenant.
3. Verify `@AuthenticationPrincipal Jwt` receives the expected object.
4. Verify `Authentication.getName()` matches `sub`.
5. Use `jwt().authorities(...)` with sufficient/insufficient scopes and test allow/deny.
6. Combine subject, tenant claims, and authorities to test tenant isolation.
7. Explicitly construct a `JwtAuthenticationToken` and attach it via `authentication(...)`.
8. Use `TestingAuthenticationToken` with `PartnerPrincipal` to test the downstream contract; note clearly that it is not a `JwtAuthenticationToken`.
9. Unit-test the custom converter producing the right `PartnerPrincipal` and authorities.
10. Integration-test a real Bearer token through the decoder/converter to prove production wiring.

For each test, note the principal type, authentication type, authorities, which layers execute for real, and what the test does not prove.

**Completion criteria:** You can distinguish the `Authentication` object from the principal inside it, construct a `JwtAuthenticationToken` with accurate subject/claims/authorities for MockMvc, and avoid type errors when controllers use `@AuthenticationPrincipal`. When an application uses a custom principal, you know how to isolate downstream code and separately test the converter and wiring with a real token.
